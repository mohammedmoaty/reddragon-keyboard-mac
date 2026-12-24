#!/usr/bin/env python3
# Copyright © 2026 Mo3ty. All rights reserved.
"""Builds RedDragon Keyboard.app for macOS 12 and later (Intel and Apple chips) on Linux.

  build.py DOWNLOADS OUT       see README.md for what DOWNLOADS holds

Layout: MacOS/K708 (launcher.c, both chips) starts the Python of this Mac's chip from Resources/<chip>/python with
Resources/app/k708_mac.py. Qt is one copy for both chips; Pillow and hidapi are one copy per chip.
"""
import plistlib, shutil, subprocess, sys, tarfile, zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
SHARED = ["k708ctl", "k708board", "k708keys", "k708map", "k708audio", "k708screen", "k708_i18n"]
QT = "QtCore", "QtGui", "QtWidgets", "QtDBus"           # QtDBus: QtGui needs it. QtSvg only for the icons
CHIPS = {"arm64": "aarch64", "x86_64": "x86_64"}
NAME = "RedDragon Keyboard"
INFO = {
    "CFBundleName": NAME, "CFBundleDisplayName": NAME, "CFBundleIdentifier": "com.mo3ty.k708",
    "CFBundleExecutable": "K708", "CFBundleIconFile": "K708", "CFBundlePackageType": "APPL", "CFBundleInfoDictionaryVersion": "6.0",
    "CFBundleShortVersionString": "1.2", "CFBundleVersion": "3", "LSMinimumSystemVersion": "12.0", "NSHighResolutionCapable": True,
    "NSRequiresAquaSystemAppearance": False, "LSApplicationCategoryType": "public.app-category.utilities", "LSAppNapIsDisabled": True,
    "CFBundleDevelopmentRegion": "ar", "CFBundleLocalizations": ["ar", "en"],
    "NSHumanReadableCopyright": "© 2026 All rights reserved By Mo3ty",
    "NSMicrophoneUsageDescription": "تستمع الإضاءة إلى الصوت لتتفاعل معه. The lights listen to the sound to follow it.",
}


def one(folder, pattern):
    found = sorted(folder.glob(pattern))
    if len(found) != 1:
        sys.exit(f"expected one {pattern} in {folder}, found {len(found)}")
    return found[0]


def unzip(wheel, to, want=lambda n: True):
    with zipfile.ZipFile(wheel) as z:
        for i in z.infolist():
            if not i.is_dir() and want(i.filename):
                f = Path(z.extract(i, to))
                if i.external_attr >> 16 & 0o170000 == 0o120000:            # a symbolic link
                    target = f.read_text()
                    f.unlink()
                    f.symlink_to(target)


def want_qt(name):
    p = name.split("/")
    if p[0] == "shiboken6":
        return p[-1].endswith((".py", ".so", ".dylib"))
    if p[0] != "PySide6" or "Headers" in p or name.endswith((".pyi", ".prl")):
        return False
    if p[1] == "Qt" and p[2] == "lib":
        return p[3].removesuffix(".framework") in (*QT, "QtSvg")
    if p[1] == "Qt" and p[2] == "plugins":
        return "/".join(p[3:]) in ("platforms/libqcocoa.dylib", "styles/libqmacstyle.dylib", "iconengines/libqsvgicon.dylib",
                                   "imageformats/libqsvg.dylib")
    if p[1] == "support":                               # PySide6 imports it while starting
        return name.endswith(".py")
    return len(p) == 2 and (p[1] in ("__init__.py", "_config.py", "_git_pyside_version.py") or p[1].startswith("libpyside6.")
                            or p[1].removesuffix(".abi3.so") in QT[:3])


def python(tar, to):
    """The interpreter's library and standard modules, without the parts this app can't use."""
    skip = ("test", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "site-packages", "pydoc_data")
    with tarfile.open(tar) as z:
        for m in z:
            p = Path(m.name).parts[1:]
            if p[:1] != ("lib",) or not (p[1:] == ("libpython3.12.dylib",) or p[1:2] == ("python3.12",)):
                continue
            if len(p) > 2 and (p[2] in skip or p[2].startswith("config-") or "__pycache__" in p or "_tkinter" in p[-1]):
                continue
            m.name = "/".join(p)
            z.extract(m, to, filter="data")


def main():
    down, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    tools = down / "tools"
    sign, zig = one(tools, "**/rcodesign"), [sys.executable, "-m", "ziglang"]
    app = out / f"{NAME}.app"
    if app.exists():
        shutil.rmtree(app)
    res = app / "Contents/Resources"
    code = res / "app"
    (app / "Contents/MacOS").mkdir(parents=True)
    code.mkdir(parents=True)
    (app / "Contents/Info.plist").write_bytes(plistlib.dumps(INFO))
    for f in [*(HERE.parent / f"{n}.py" for n in SHARED), *(HERE / f"{n}.py" for n in ("k708_mac", "k708hid", "k708mic"))]:
        shutil.copy(f, code)
    shutil.copytree(HERE / "icons", code / "icons")
    (code / "assets").mkdir()
    for f in ("icon.png", "redragon-logo.png"):
        shutil.copy(HERE.parent / "assets" / f, code / "assets")
    if (down / "on-keyboard.png").exists():
        shutil.copy(down / "on-keyboard.png", code / "assets")
    for f in ("LICENSE", "THIRD-PARTY.md"):
        shutil.copy(HERE.parent / f, res)
    from PIL import Image
    icon = Image.open(HERE.parent / "assets/icon.png").convert("RGBA").resize((1024, 1024), Image.Resampling.LANCZOS)
    icon.save(res / "K708.icns")

    both = res / "both"
    unzip(one(down, "[Pp]y[Ss]ide6_[Ee]ssentials*.whl"), both, want_qt)
    unzip(one(down, "shiboken6*.whl"), both, want_qt)
    unzip(one(down, "sounddevice*.whl"), both, lambda n: ".dist-info/" not in n and not n.endswith(".dll") and "/.github/" not in n)
    built = []
    for chip, target in CHIPS.items():
        python(one(down, f"cpython-3.12*{target}-apple-darwin*.tar.gz"), res / chip / "python")
        for name in ("pillow", "hidapi", "cffi"):
            unzip(one(down / chip, f"{name}*.whl"), res / chip / "site", lambda n: ".dist-info/" not in n and not n.endswith(".pyi"))
        built.append(out / f"launcher-{chip}")
        subprocess.run([*zig, "cc", "-target", f"{target}-macos.12.0", "-Os", "-Wall", "-Werror", "-o", built[-1], HERE / "launcher.c"], check=True)
    exe = app / "Contents/MacOS/K708"
    subprocess.run([sign, "macho-universal-create", "-o", exe, *built], check=True)
    exe.chmod(0o755)
    for f in [*built, *out.glob("launcher-*.pdb")]:
        f.unlink()
    subprocess.run([sign, "sign", app], check=True, stderr=subprocess.DEVNULL)      # no certificate: an "ad-hoc" signature


if __name__ == "__main__":
    main()
