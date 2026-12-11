from __future__ import annotations
import argparse
import sys
from pathlib import Path

from hydrangea.app import HydrangeaApp
from hydrangea.config import ConfigManager
from hydrangea.logger import HydrangeaLogger


# ===========================================================================
# 14. ENTRY POINT
# ===========================================================================

def main() -> int:
    parser = argparse.ArgumentParser(prog="Hydrangea", description="Hydrangea Launcher — Lumen OS UI")
    parser.add_argument("--portable", action="store_true", help="Store data in ./.Hydrangea next to script")
    parser.add_argument("--root", type=str, default=None, help="Custom data directory (default: ~/.Hydrangea)")
    parser.add_argument("--theme", choices=["dark", "light"], default=None, help="Override theme")
    parser.add_argument("--launch", type=str, default=None, help="Immediately launch an instance")
    args = parser.parse_args()

    if args.root:
        root_dir = Path(args.root).expanduser().resolve()
    elif args.portable:
        root_dir = Path(__file__).resolve().parent / ".Hydrangea"
    else:
        root_dir = Path.home() / ".Hydrangea"

    logger = HydrangeaLogger()
    config = ConfigManager(root_dir, logger)
    if args.theme:
        config.set_setting("theme", args.theme)

    app = HydrangeaApp(config, logger, auto_launch=args.launch)
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
