"""Подготовка шрифтов и путей для Linux, Windows и macOS.

Вызывать до импорта GTK: иначе Pango уже прочитает системный fontconfig
и не увидит вложенные DejaVu.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

VERSION = "1.2.0"


def resource_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def prepare_runtime() -> None:
    root = resource_root()
    fonts = root / "fonts"
    if not fonts.is_dir():
        return
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "market-clock"
    cache.mkdir(parents=True, exist_ok=True)
    conf = cache / "fonts.conf"
    includes = [
        "/etc/fonts/fonts.conf",
        "/opt/homebrew/etc/fonts/fonts.conf",
        "/usr/local/etc/fonts/fonts.conf",
    ]
    prefix = os.environ.get("GTK_PREFIX") or os.environ.get("MINGW_PREFIX")
    if prefix:
        includes.append(str(Path(prefix) / "etc" / "fonts" / "fonts.conf"))
    body = [
        '<?xml version="1.0"?>',
        '<!DOCTYPE fontconfig SYSTEM "fonts.dtd">',
        "<fontconfig>",
        f"  <dir>{fonts}</dir>",
    ]
    for item in includes:
        body.append(f'  <include ignore_missing="yes">{item}</include>')
    body.append("</fontconfig>\n")
    conf.write_text("\n".join(body), encoding="utf-8")
    os.environ["FONTCONFIG_FILE"] = str(conf)
    _register_os_fonts(fonts)


def _register_os_fonts(fonts: Path) -> None:
    files = sorted(fonts.glob("*.ttf"))
    if sys.platform == "win32":
        _register_windows(files)
    elif sys.platform == "darwin":
        _register_macos(files)


def _register_windows(files: list[Path]) -> None:
    import ctypes

    # FR_PRIVATE: шрифт виден только этому процессу.
    add = ctypes.windll.gdi32.AddFontResourceExW
    for path in files:
        add(str(path), 0x10, 0)


def _register_macos(files: list[Path]) -> None:
    import ctypes
    import ctypes.util

    cf_name = ctypes.util.find_library("CoreFoundation")
    ct_name = ctypes.util.find_library("CoreText")
    if not cf_name or not ct_name:
        return
    cf = ctypes.cdll.LoadLibrary(cf_name)
    ct = ctypes.cdll.LoadLibrary(ct_name)
    cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
    cf.CFURLCreateFromFileSystemRepresentation.argtypes = [
        ctypes.c_void_p,
        ctypes.c_char_p,
        ctypes.c_long,
        ctypes.c_bool,
    ]
    ct.CTFontManagerRegisterFontsForURL.restype = ctypes.c_bool
    ct.CTFontManagerRegisterFontsForURL.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_void_p,
    ]
    cf.CFRelease.argtypes = [ctypes.c_void_p]
    for path in files:
        raw = str(path).encode("utf-8")
        url = cf.CFURLCreateFromFileSystemRepresentation(None, raw, len(raw), False)
        if not url:
            continue
        # kCTFontManagerScopeProcess = 1
        ct.CTFontManagerRegisterFontsForURL(url, 1, None)
        cf.CFRelease(url)
