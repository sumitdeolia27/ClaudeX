"""Entry point PyInstaller freezes into ClaudeX-Studio.exe."""

import sys

from claudex_web.desktop import main

if __name__ == "__main__":
    sys.exit(main())
