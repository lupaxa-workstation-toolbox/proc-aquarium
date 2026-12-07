"""Dock icon and name for the macOS app."""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

APP_NAME = "Proc Aquarium"
BUNDLE_ID = "com.lupaxa.proc-aquarium"
ICON = Path(__file__).resolve().parent / "assets" / "icon.png"
_ICON_SIZES = (
    (16, "icon_16x16.png"),
    (32, "icon_16x16@2x.png"),
    (32, "icon_32x32.png"),
    (64, "icon_32x32@2x.png"),
    (128, "icon_128x128.png"),
    (256, "icon_128x128@2x.png"),
    (256, "icon_256x256.png"),
    (512, "icon_256x256@2x.png"),
    (512, "icon_512x512.png"),
    (1024, "icon_512x512@2x.png"),
)


def bundled() -> bool:
    """Return whether this process is already the Proc Aquarium app."""
    if os.environ.get("PROC_AQUARIUM_BUNDLED") == "1":
        return True
    return ".app/Contents/MacOS/" in Path(sys.executable).resolve().as_posix()


def adopt() -> None:
    """Relaunch inside an app bundle so the Dock shows Proc Aquarium, not Python."""
    if sys.platform != "darwin" or bundled() or not ICON.is_file():
        return
    try:
        executable = _ensure_bundle()
    except (OSError, subprocess.CalledProcessError):
        return
    os.environ["PROC_AQUARIUM_BUNDLED"] = "1"
    os.environ["PYTHONHOME"] = sys.base_prefix
    os.environ["PYTHONPATH"] = os.pathsep.join(entry for entry in sys.path if entry)
    script = os.path.abspath(sys.argv[0])
    try:
        os.execv(executable, [str(executable), script, *sys.argv[1:]])  # noqa: S606
    except OSError:
        return


def prepare() -> None:
    """Name the process before pygame starts. This must not create the application object."""
    objc = _objc(appkit=False)
    if objc is not None:
        _name_bundle(objc)


def show() -> None:
    """Restore the rounded fish tile after pygame, then bring the window forward."""
    objc = _objc(appkit=True)
    if objc is None:
        return
    app = _application(objc)
    if app is not None:
        _send(objc, ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p], app, "setApplicationIconImage:", None)
    _activate(objc)


def _ensure_bundle() -> str:
    root = Path.home() / "Library/Caches/lupaxa-proc-aquarium" / "Proc Aquarium.app"
    macos = root / "Contents/MacOS"
    resources = root / "Contents/Resources"
    executable = macos / "Proc Aquarium"
    icon = resources / "icon.icns"
    source = Path(sys.executable).resolve()
    stamp = f"fullbleed-1\n{source}\n{source.stat().st_mtime_ns}\n{source.stat().st_size}\n{ICON.stat().st_mtime_ns}\n{ICON.stat().st_size}\n"
    stamp_path = resources / "build-stamp.txt"
    if not executable.is_file() or not icon.is_file() or not stamp_path.is_file() or stamp_path.read_text(encoding="utf-8") != stamp:
        if root.exists():
            shutil.rmtree(root)
        macos.mkdir(parents=True)
        resources.mkdir(parents=True)
        shutil.copy2(source, executable)
        executable.chmod(0o755)
        _write_icns(icon)
        stamp_path.write_text(stamp, encoding="utf-8")
    (root / "Contents/Info.plist").write_text(_plist(), encoding="utf-8")
    _sign(root)
    return str(executable)


def _sign(root: Path) -> None:
    subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", str(root)], check=False, capture_output=True)  # noqa: S603


def _write_icns(destination: Path) -> None:
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    warnings.filterwarnings("ignore", message=r"pkg_resources is deprecated", category=UserWarning)
    import pygame

    pygame.init()
    picture = pygame.image.load(ICON)
    with tempfile.TemporaryDirectory() as temp:
        iconset = Path(temp) / "icon.iconset"
        iconset.mkdir()
        for pixels, name in _ICON_SIZES:
            scaled = pygame.transform.smoothscale(picture, (pixels, pixels))
            flat = pygame.Surface((pixels, pixels))
            flat.fill((24, 92, 128))
            flat.blit(scaled, (0, 0))
            pygame.image.save(flat, iconset / name)
        subprocess.run(["/usr/bin/iconutil", "-c", "icns", str(iconset), "-o", str(destination)], check=True, capture_output=True)  # noqa: S603
    pygame.quit()


def _plist() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>
  <string>{APP_NAME}</string>
  <key>CFBundleDisplayName</key>
  <string>{APP_NAME}</string>
  <key>CFBundleIdentifier</key>
  <string>{BUNDLE_ID}</string>
  <key>CFBundleExecutable</key>
  <string>{APP_NAME}</string>
  <key>CFBundleIconFile</key>
  <string>icon</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>NSHighResolutionCapable</key>
  <true/>
</dict>
</plist>
"""


def _objc(appkit: bool) -> ctypes.CDLL | None:
    if sys.platform != "darwin":
        return None
    try:
        objc = ctypes.cdll.LoadLibrary("/usr/lib/libobjc.A.dylib")
        ctypes.cdll.LoadLibrary("/System/Library/Frameworks/Foundation.framework/Foundation")
        if appkit:
            ctypes.cdll.LoadLibrary("/System/Library/Frameworks/AppKit.framework/AppKit")
    except OSError:
        return None
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.objc_getClass.argtypes = [ctypes.c_char_p]
    objc.sel_registerName.restype = ctypes.c_void_p
    objc.sel_registerName.argtypes = [ctypes.c_char_p]
    return objc


def _send(objc: ctypes.CDLL, restype: type, argtypes: list[type], receiver: int | None, selector: str, *args: object) -> int | None:
    if not receiver:
        return None
    func = ctypes.CFUNCTYPE(restype, *argtypes)(("objc_msgSend", objc))
    result: int | None = func(receiver, objc.sel_registerName(selector.encode()), *args)
    return result


def _string(objc: ctypes.CDLL, text: str) -> int | None:
    factory = objc.objc_getClass(b"NSString")
    return _send(objc, ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p], factory, "stringWithUTF8String:", text.encode())


def _name_bundle(objc: ctypes.CDLL) -> None:
    bundle = _send(objc, ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p], objc.objc_getClass(b"NSBundle"), "mainBundle")
    info = _send(objc, ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p], bundle, "localizedInfoDictionary")
    if not info:
        info = _send(objc, ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p], bundle, "infoDictionary")
    name = _string(objc, APP_NAME)
    if not info or not name:
        return
    setter = objc.sel_registerName(b"setObject:forKey:")
    answers = _send(objc, ctypes.c_bool, [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p], info, "respondsToSelector:", setter)
    if not answers:
        return
    for key in ("CFBundleName", "CFBundleDisplayName"):
        label = _string(objc, key)
        _send(objc, ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p], info, "setObject:forKey:", name, label)
    process = _send(objc, ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p], objc.objc_getClass(b"NSProcessInfo"), "processInfo")
    _send(objc, ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p], process, "setProcessName:", name)


def _activate(objc: ctypes.CDLL) -> None:
    app = _application(objc)
    if not app:
        return
    _send(objc, ctypes.c_bool, [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long], app, "setActivationPolicy:", 0)
    _send(objc, ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_bool], app, "activateIgnoringOtherApps:", True)


def _application(objc: ctypes.CDLL) -> int | None:
    return _send(objc, ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p], objc.objc_getClass(b"NSApplication"), "sharedApplication")
