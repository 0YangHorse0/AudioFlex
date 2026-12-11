"""Builds AudioFlex with PyInstaller for the current OS and packs it for release.

    python packaging/build.py    # → dist/AudioFlex-<os>.(zip|dmg|tar.gz)

Output: Windows → a zip with AudioFlex.exe; macOS → a .dmg with AudioFlex.app;
Linux → a tar.gz with the AudioFlex folder and an install script.
"""
from __future__ import annotations

import platform
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "packaging"
DIST = ROOT / "dist"
NAME = "AudioFlex"

# Qt and other modules AudioFlex never uses. PyInstaller would otherwise drag some of them in.
EXCLUDES = [
    "tkinter", "matplotlib", "IPython", "pytest", "OpenGL", "pyqtgraph.opengl", "pyqtgraph.examples",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick", "PySide6.QtWebChannel",
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.Qt3DCore", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtGraphs", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "PySide6.QtDesigner", "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtLocation",
    "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtSensors",
    "PySide6.QtSerialPort", "PySide6.QtRemoteObjects", "PySide6.QtScxml", "PySide6.QtTextToSpeech",
    "PySide6.QtHelp", "PySide6.QtNetworkAuth", "PySide6.QtSpatialAudio", "PySide6.QtHttpServer",
]


def version() -> str:
    for line in (ROOT / "pyproject.toml").read_text().splitlines():
        if line.startswith("version"):
            return line.split("=")[1].strip().strip('"')
    return "0.0.0"


def run_pyinstaller() -> None:
    sep = ";" if sys.platform == "win32" else ":"
    args = [
        sys.executable, "-m", "PyInstaller", str(PKG / "launcher.py"),
        "--name", NAME, "--windowed", "--noconfirm", "--clean",
        "--distpath", str(DIST), "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build"),
        "--icon", str(PKG / "icon.png"),
        "--add-data", f"{ROOT / 'app' / 'gui' / 'assets'}{sep}app/gui/assets",
        "--collect-data", "pyloudnorm",
        "--collect-submodules", "pyqtgraph.graphicsItems",
        "--osx-bundle-identifier", "io.github.audioflex",
    ]
    for m in EXCLUDES:
        args += ["--exclude-module", m]
    subprocess.run(args, check=True, cwd=ROOT)


def package() -> Path:
    v = version()
    if sys.platform == "win32":
        out = DIST / f"{NAME}-Windows-x64"
        shutil.make_archive(str(out), "zip", DIST, NAME)
        return out.with_suffix(".zip")
    if sys.platform == "darwin":
        arch = "AppleSilicon" if platform.machine() == "arm64" else "Intel"
        app = DIST / f"{NAME}.app"
        plist = app / "Contents" / "Info.plist"
        _set_plist(plist, {"CFBundleShortVersionString": v, "CFBundleVersion": v,
                           "NSHighResolutionCapable": True, "LSMinimumSystemVersion": "11.0"})
        stage = DIST / "dmg"
        shutil.rmtree(stage, ignore_errors=True)
        stage.mkdir()
        subprocess.run(["cp", "-R", str(app), str(stage)], check=True)
        (stage / "Applications").symlink_to("/Applications")
        dmg = DIST / f"{NAME}-macOS-{arch}.dmg"
        dmg.unlink(missing_ok=True)
        subprocess.run(["hdiutil", "create", "-volname", NAME, "-srcfolder", str(stage), "-ov",
                        "-format", "UDZO", str(dmg)], check=True)
        return dmg
    folder = DIST / NAME
    shutil.copy(PKG / "linux" / "install.sh", folder / "install.sh")
    shutil.copy(PKG / "icon.png", folder / "audioflex.png")
    out = DIST / f"{NAME}-Linux-x86_64.tar.gz"
    with tarfile.open(out, "w:gz") as tar:
        tar.add(folder, arcname=NAME)
    return out


def _set_plist(path: Path, values: dict) -> None:
    import plistlib
    data = plistlib.loads(path.read_bytes())
    data.update(values)
    path.write_bytes(plistlib.dumps(data))


if __name__ == "__main__":
    run_pyinstaller()
    print("Built:", package())
