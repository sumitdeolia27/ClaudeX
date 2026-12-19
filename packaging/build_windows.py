"""Build ClaudeX-Studio.exe, the downloadable desktop app (Windows).

    python packaging/build_windows.py

Makes a build-only virtualenv in build/venv, installs PyInstaller there (the
app itself still has zero dependencies), and writes dist/ClaudeX-Studio.exe.

Only these files go into the app: the claudex and claudex_web packages,
claudex_web/static, config/ and .env.example. Never .env, runs/ or .cache/.
"""

from __future__ import annotations

import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
VENV = BUILD / "venv"
DIST = ROOT / "dist"
NAME = "ClaudeX-Studio"


def venv_python() -> Path:
    return VENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def run(*argv: str | Path) -> None:
    print("  >", " ".join(str(a) for a in argv), flush=True)
    subprocess.run([str(a) for a in argv], check=True, cwd=ROOT)


def main() -> int:
    if not venv_python().exists():
        print("creating build virtualenv ...")
        venv.EnvBuilder(with_pip=True).create(VENV)
    run(venv_python(), "-m", "pip", "install", "--quiet", "--upgrade", "pip", "pyinstaller")

    sep = ";" if sys.platform == "win32" else ":"
    data = [
        (ROOT / "claudex_web" / "static", "claudex_web/static"),
        (ROOT / "config", "config"),
        (ROOT / ".env.example", "."),
    ]
    args: list[str | Path] = [
        venv_python(), "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--console",
        "--name", NAME,
        "--distpath", DIST,
        "--workpath", BUILD / "pyinstaller",
        "--specpath", BUILD,
        "--paths", ROOT,
        "--collect-submodules", "claudex",
        "--collect-submodules", "claudex_web",
    ]
    icon = ROOT / "packaging" / "claudex.ico"
    if icon.exists():
        args += ["--icon", icon]
    for src, dest in data:
        args += ["--add-data", f"{src}{sep}{dest}"]
    args.append(ROOT / "packaging" / "studio_entry.py")
    run(*args)

    exe = DIST / (NAME + (".exe" if sys.platform == "win32" else ""))
    size = exe.stat().st_size / 1e6
    print(f"\nbuilt {exe}  ({size:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
