#!/usr/bin/env python3
"""Build a standalone desktop app with PyInstaller.

Run this on the operating system you want to target: Windows builds a .exe,
macOS builds a .app, and Linux builds an executable. The result is written to
dist/.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "YouTube Transcript Extractor"


def main() -> int:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print(
            "PyInstaller is not installed.\n"
            "Install the build tools first:\n"
            "    python -m pip install -r requirements-build.txt"
        )
        return 1

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        NAME,
        "--add-data",
        f"{ROOT / 'assets'}{os.pathsep}assets",
        "--collect-all",
        "customtkinter",
        "--exclude-module",
        "setuptools",
        "--exclude-module",
        "pkg_resources",
        "--exclude-module",
        "distutils",
        "--exclude-module",
        "PIL.AvifImagePlugin",
        "--exclude-module",
        "PIL.WebPImagePlugin",
        "--exclude-module",
        "PIL.Jpeg2KImagePlugin",
        "--exclude-module",
        "PIL.ImageCms",
        "--exclude-module",
        "PIL.ImageShow",
        "--exclude-module",
        "PIL.ImageGrab",
        "--exclude-module",
        "PIL.ImageQt",
        "--distpath",
        str(ROOT / "dist"),
        "--workpath",
        str(ROOT / "build"),
        "--specpath",
        str(ROOT / "build"),
    ]

    if sys.platform == "win32":
        command += ["--icon", str(ROOT / "assets" / "icon.ico")]
    elif sys.platform == "darwin":
        icns = ROOT / "assets" / "icon.icns"
        if icns.exists():
            command += ["--icon", str(icns)]
        command += ["--osx-bundle-identifier", "com.youtubetranscript.extractor"]

    command.append(str(ROOT / "gui.py"))

    print("Building", NAME, "for", sys.platform, "...")
    result = subprocess.run(command, cwd=ROOT)
    if result.returncode == 0:
        print()
        print("Build complete. Look in:", ROOT / "dist")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
