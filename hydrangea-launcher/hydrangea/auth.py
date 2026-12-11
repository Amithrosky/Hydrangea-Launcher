from __future__ import annotations
import json
import shutil
import time
import urllib.parse
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from hydrangea.config import Account, ConfigManager, offline_uuid
from hydrangea.constants import AUTHLIB_INJECTOR_META
from hydrangea.logger import HydrangeaLogger
from hydrangea.utils.net import download_file, http_get_json, http_post_json, http_request


# ===========================================================================
# 6. AUTHENTICATION & SKIN
# ===========================================================================

class AuthManager:
    def __init__(self, config: ConfigManager, logger: HydrangeaLogger) -> None:
        self.config = config
        self.logger = logger

    def login_offline(self, username: str) -> Account:
        clean = username.strip()
        if not clean or len(clean) > 16:
            raise ValueError("Username must be 1-16 characters")
        aid = f"offline_{clean.lower()}"
        acc = Account(aid, "offline", clean, offline_uuid(clean), access_token="0")
        self.config.accounts[aid] = acc
        self.config.settings["active_account"] = aid
        self.config.save()
        self.logger.log("auth", "INFO", f"Switched to offline account '{clean}'")
        return acc

    def login_yggdrasil(self, auth_server: str, username: str, password: str) -> Account:
        base = auth_server.strip().rstrip("/")
        if not base.startswith("http"):
            base = "https://" + base
        auth_url = f"{base}/authserver/authenticate" if "/authserver" not in base else f"{base}/authenticate"
        resp = http_post_json(
            auth_url,
            {
                "agent": {"name": "Minecraft", "version": 1},
                "username": username,
                "password": password,
                "clientToken": uuid.uuid4().hex,
                "requestUser": True,
            },
        )
        prof = resp.get("selectedProfile") or (resp.get("availableProfiles") or [None])[0]
        if not prof:
            raise RuntimeError("No character profile returned by auth server")
        raw_id = prof["id"].replace("-", "")
        acc = Account(
            id=f"ygg_{prof['name'].lower()}_{raw_id[:6]}",
            type="yggdrasil",
            username=prof["name"],
            uuid=str(uuid.UUID(raw_id)),
            access_token=resp["accessToken"],
            auth_server=base,
        )
        self.config.accounts[acc.id] = acc
        self.config.settings["active_account"] = acc.id
        self.config.save()
        self.logger.log("auth", "KERNEL", f"Yggdrasil login OK: {acc.username}")
        return acc

    def ensure_authlib_injector(self) -> Path:
        dest = self.config.cache_dir / "authlib-injector.jar"
        if dest.is_file() and dest.stat().st_size > 10000:
            return dest
        meta = http_get_json(AUTHLIB_INJECTOR_META)
        return download_file(meta["download_url"], dest)

    def start_microsoft_device_code(self, client_id: str) -> Dict[str, Any]:
        cid = client_id.strip()
        if not cid:
            raise ValueError("Configure an Azure Client ID first (Settings -> Auth or 'set auth.ms_client_id <id>')")
        body = urllib.parse.urlencode({"client_id": cid, "scope": "XboxLive.signin offline_access"}).encode("utf-8")
        raw = http_request(
            "https://login.microsoftonline.com/consumers/oauth2/v2.0/devicecode",
            "POST", data=body, headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        return json.loads(raw.decode("utf-8"))

    def poll_microsoft_device_code(
        self, client_id: str, device_code: str, interval: int = 5,
        status_cb: Optional[Callable[[str], None]] = None,
    ) -> Account:
        deadline = time.monotonic() + 180
        ms_tokens: Optional[Dict[str, Any]] = None
        while time.monotonic() < deadline:
            body = urllib.parse.urlencode({
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": client_id.strip(),
                "device_code": device_code,
            }).encode("utf-8")
            try:
                raw = http_request(
                    "https://login.microsoftonline.com/consumers/oauth2/v2.0/token",
                    "POST", data=body, headers={"Content-Type": "application/x-www-form-urlencoded"}, retries=0,
                )
                ms_tokens = json.loads(raw.decode("utf-8"))
                break
            except RuntimeError as exc:
                if "authorization_pending" in str(exc):
                    time.sleep(interval)
                elif "slow_down" in str(exc):
                    interval += 5
                    time.sleep(interval)
                else:
                    raise
        if not ms_tokens:
            raise TimeoutError("Microsoft device code authentication timed out")

        if status_cb:
            status_cb("Xbox Live auth...")
        xbl = http_post_json(
            "https://user.auth.xboxlive.com/user/authenticate",
            {
                "Properties": {"AuthMethod": "RPS", "SiteName": "user.auth.xboxlive.com", "RpsTicket": f"d={ms_tokens['access_token']}"},
                "RelyingParty": "http://auth.xboxlive.com",
                "TokenType": "JWT",
            },
        )
        uhs = xbl["DisplayClaims"]["xui"][0]["uhs"]
        if status_cb:
            status_cb("XSTS auth...")
        xsts = http_post_json(
            "https://xsts.auth.xboxlive.com/xsts/authorize",
            {"Properties": {"SandboxId": "RETAIL", "UserTokens": [xbl["Token"]]}, "RelyingParty": "rp://api.minecraftservices.com/", "TokenType": "JWT"},
        )
        if status_cb:
            status_cb("Minecraft Services token...")
        mc_auth = http_post_json(
            "https://api.minecraftservices.com/authentication/login_with_xbox",
            {"identityToken": f"XBL3.0 x={uhs};{xsts['Token']}"},
        )
        mc_tok = mc_auth["access_token"]
        prof = http_get_json("https://api.minecraftservices.com/minecraft/profile", headers={"Authorization": f"Bearer {mc_tok}"})
        aid = f"ms_{prof['id'][:12]}"
        skin_local = ""
        if prof.get("skins"):
            s_url = next((s for s in prof["skins"] if s.get("state") == "ACTIVE"), prof["skins"][0]).get("url")
            if s_url:
                try:
                    dst = self.config.skins_dir / f"{aid}.png"
                    download_file(s_url, dst)
                    skin_local = str(dst)
                except Exception:
                    pass
        acc = Account(
            id=aid, type="microsoft", username=prof["name"], uuid=str(uuid.UUID(prof["id"])),
            access_token=mc_tok, refresh_token=ms_tokens.get("refresh_token", ""),
            skin_path=skin_local, expires_at=time.time() + int(mc_auth.get("expires_in", 86400)),
        )
        self.config.accounts[aid] = acc
        self.config.settings["active_account"] = aid
        self.config.save()
        self.logger.log("auth", "KERNEL", f"Microsoft login OK: {acc.username}")
        return acc

    def set_local_skin(self, account: Account, png_file: Path) -> Path:
        dst = self.config.skins_dir / f"{account.id}.png"
        shutil.copy2(png_file, dst)
        account.skin_path = str(dst)
        self.config.save()
        self.logger.log("auth", "INFO", f"Updated skin preview for {account.username}")
        return dst

    def upload_mojang_skin(self, account: Account, png_file: Path, variant: str = "classic") -> None:
        if account.type != "microsoft":
            raise RuntimeError("Mojang skin upload requires a Microsoft account")
        boundary = f"----Hydrangea{uuid.uuid4().hex}"
        body = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"variant\"\r\n\r\n{variant}\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{png_file.name}\"\r\nContent-Type: image/png\r\n\r\n"
        ).encode() + png_file.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        http_request(
            "https://api.minecraftservices.com/minecraft/profile/skins", "POST", data=body,
            headers={"Authorization": f"Bearer {account.access_token}", "Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        self.set_local_skin(account, png_file)
