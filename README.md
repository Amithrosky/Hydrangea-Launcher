# Hydrangea Launcher

A fast, zero-dependency Minecraft launcher written in pure Python, featuring a TGUI inspired interface, Offline authentication, Modrinth integration, and more.

---

## Features (Described by Gemini)

- **Zero External Dependencies**: Runs on standard Python 3 (`tkinter`, `urllib`, `ssl`, `zipfile`, `tarfile`, `socket`, `xml.etree.ElementTree`). No `pip install` required.
- **The Line (`>`) Command Bar**: Control the entire launcher with natural verb commands (`launch`, `show`, `install`, `find`, `set`, `split`, `verify`, `backup`) and live autocomplete. Clicking any UI button echoes its corresponding command so you can learn the keyboard flow effortlessly.
- **11 Built-in Workspace Sheets**:
  - `00 home` — Clock, active instance/account overview, and quick actions
  - `01 versions` — Vanilla releases, snapshots, historical builds, Fabric, Quilt, Forge, NeoForge, and OptiFine `.jar`
  - `02 mods` — Modrinth v2 search (mods, modpacks, resource packs, shaders, data packs), `.mrpack` importer, and local `.disabled` toggle
  - `03 instances` — Isolated game directories and one-click ZIP backups
  - `04 accounts` — Offline profiles, Microsoft OAuth2 (Device Code), Yggdrasil / Ely.by (`authlib-injector`), and pure-Python skin preview/upload
  - `05 servers` — Binary NBT `servers.dat` editor, live TCP Server List Ping (latency, players, MOTD), and direct connect
  - `06 files` — Instance file browser with inline text/config preview
  - `07 monitor` — Live process table, color-coded kernel/game logs, and crash diagnostics
  - `08 settings` — Java, memory, display resolution, themes, version filters, and storage
  - `09 tour` — 7-step interactive onboarding
  - `10 help` — Verb grammar and shortcut reference
- **Automatic Java Provisioning**: Detects existing JDKs/JREs across system paths or downloads Adoptium Temurin (Java 8, 17, or 21) directly into `~/.Hydrangea/runtime`.
- **Multi-Threaded SHA-1 Downloads**: Concurrent asset/library fetching with atomic `.part` downloads and full integrity verification (`verify`).
- **Dual Themes**: Switch live between **Dark** (`#0B0B0C` / `#C8FF00`) and **Light** (`#F3F3EE` / `#72A600`).

---

## Requirements

- **Python 3.9+** with **Tkinter** enabled (included by default on Windows and macOS; on Debian/Ubuntu Linux, install `python3-tk` if missing).
- **Internet connection** for downloading Minecraft versions, Modrinth content, or Java runtimes.

---

## Installation & Usage 

Clone or download `Hydrangea launcher.py` with the additional files and run it directly:

```bash
python3 "Hydrangea launcher.py"
```

### CLI Options

| Flag | Description | Default |
| :--- | :--- | :--- |
| `--portable` | Store all launcher data in `./.Hydrangea` next to the script | Off |
| `--root <path>` | Use a custom data directory | `~/.Hydrangea` |
| `--theme <dark\|light>` | Override the UI theme on startup | Saved setting (`dark`) |
| `--launch <instance>` | Immediately launch the specified instance after startup | None |

---

## Command Reference ("The Line"), (Described by Gemini)

Press `Ctrl+K` or `/` anywhere to focus **The Line**.

| Command | Action |
| :--- | :--- |
| `launch [instance] [--server ip]` | Verify files and launch Minecraft (optionally direct-connecting to a server) |
| `show <sheet>` | Open `home`, `versions`, `mods`, `instances`, `accounts`, `servers`, `files`, `monitor`, `settings`, `tour`, or `help` |
| `install <mc_ver>` | Install a Vanilla Minecraft version |
| `install <loader> [mc_ver]` | Install `fabric`, `quilt`, `forge`, or `neoforge` |
| `install java <8\|17\|21>` | Download and configure Adoptium Temurin JRE/JDK |
| `install mod <slug>` | Install a Modrinth project and its required dependencies |
| `find <query>` | Search Modrinth and open the Catalog sheet |
| `new instance <name> [ver]` | Create a new isolated instance |
| `login offline <username>` | Create or switch to an offline profile |
| `set <key> <value>` | Update settings (`appearance.theme`, `game.ram`, `game.resolution`, `java.path`, `instance`, `account`, etc.) |
| `split [sheet]` / `unsplit` | View two sheets side-by-side (e.g., `split monitor`) |
| `verify` | Run SHA-1 integrity verification on the active version |
| `backup [instance]` | Create a ZIP backup in `backups/` |
| `kill` / `clear` / `close` / `quit` | Terminate game / clear log buffer / close sheet / exit launcher |

### Keyboard Shortcuts (Described by Gemini)

| Shortcut | Action |
| :--- | :--- |
| `Ctrl+K` or `/` | Focus The Line command bar |
| `Tab` | Autocomplete current command suggestion |
| `Up` / `Down` | Navigate autocomplete suggestions |
| `Ctrl+Tab` | Cycle through workspace sheets |
| `Escape` | Dismiss autocomplete, exit split view, or return to Home |

---

## Data Directory Layout (Described by Gemini)

By default, Hydrangea stores everything cleanly under `~/.Hydrangea` (or `./.Hydrangea` in `--portable` mode):

```text
~/.Hydrangea/
├── config.json          # Global launcher, Java, display, and theme settings
├── accounts.json        # Saved Offline, Microsoft, and Yggdrasil profiles
├── instances.json       # Instance metadata and loader bindings
├── versions/            # Version JSONs, client JARs, and extracted natives
├── libraries/           # Maven-structured Java libraries
├── assets/              # Asset indexes, objects, and legacy virtual resources
├── instances/<name>/    # Isolated mods/, saves/, config/, resourcepacks/, servers.dat
├── runtime/             # Managed Adoptium Temurin Java installations
├── skins/               # Cached and local 64x64 skin PNGs
├── backups/             # Timestamped instance ZIP archives
└── cache/               # Manifests, .mrpack downloads, and authlib-injector.jar
```

---

## Authentication Notes 

- **Offline Mode**: Works out of the box with deterministic `OfflinePlayer:` UUIDs.
- **Microsoft Account**: Uses OAuth2 Device Code Flow. Configure your Azure Application Client ID in **Settings → Auth** or via `set auth.ms_client_id <client_id>`.
- **Yggdrasil / Ely.by**: Automatically downloads `authlib-injector.jar` and attaches it via `-javaagent` at launch.
