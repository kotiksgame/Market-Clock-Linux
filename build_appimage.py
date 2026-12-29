#!/usr/bin/env python3
"""Собрать самодостаточный AppImage биржевых часов.

Берёт системные Python 3, PyGObject и GTK 3, кладёт их рядом с программой
и упаковывает через appimagetool. Пересобирать: python3 build_appimage.py
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import sysconfig
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
APPDIR = BUILD / "AppDir"
TOOLS = BUILD / "tools"
OUTPUT = ROOT / "MarketClock-x86_64.AppImage"
APPIMAGETOOL_URL = (
    "https://github.com/AppImage/appimagetool/releases/download/continuous/"
    "appimagetool-x86_64.AppImage"
)

HOST_LIB = Path("/usr/lib/x86_64-linux-gnu")
TYPELIBS = [
    "GLib-2.0.typelib",
    "GObject-2.0.typelib",
    "Gio-2.0.typelib",
    "GModule-2.0.typelib",
    "cairo-1.0.typelib",
    "GdkPixbuf-2.0.typelib",
    "Pango-1.0.typelib",
    "PangoCairo-1.0.typelib",
    "PangoFT2-1.0.typelib",
    "HarfBuzz-0.0.typelib",
    "freetype2-2.0.typelib",
    "Gdk-3.0.typelib",
    "GdkX11-3.0.typelib",
    "Gtk-3.0.typelib",
    "Atk-1.0.typelib",
    "fontconfig-2.0.typelib",
]
SCHEMAS = [
    "org.gtk.Settings.ColorChooser.gschema.xml",
    "org.gtk.Settings.Debug.gschema.xml",
    "org.gtk.Settings.EmojiChooser.gschema.xml",
    "org.gtk.Settings.FileChooser.gschema.xml",
    "org.gnome.desktop.interface.gschema.xml",
    "org.gnome.desktop.enums.xml",
]
SKIP_LIB_NAMES = {
    "libc.so.6",
    "libm.so.6",
    "libdl.so.2",
    "libpthread.so.0",
    "librt.so.1",
    "libresolv.so.2",
    "libutil.so.1",
    "ld-linux-x86-64.so.2",
}
PY_SKIP = {"test", "tests", "idlelib", "turtledemo", "ensurepip", "__pycache__"}


def run(cmd, **kwargs):
    print("+", " ".join(str(c) for c in cmd))
    subprocess.check_call(cmd, **kwargs)


def copy_file(src: Path, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() or dest.is_symlink():
        return
    shutil.copy2(src, dest, follow_symlinks=True)


def ldd_paths(binary: Path) -> list[Path]:
    try:
        out = subprocess.check_output(["ldd", str(binary)], text=True, stderr=subprocess.DEVNULL)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    found = []
    for line in out.splitlines():
        if "=>" not in line:
            continue
        parts = line.strip().split()
        try:
            target = parts[parts.index("=>") + 1]
        except (ValueError, IndexError):
            continue
        if target.startswith("/") and Path(target).exists():
            found.append(Path(target))
    return found


def bundle_shared_libs(seeds: list[Path], lib_dir: Path):
    seen = set()
    queue = list(seeds)
    while queue:
        src = queue.pop()
        name = src.name
        if name in seen or name in SKIP_LIB_NAMES:
            continue
        seen.add(name)
        copy_file(src, lib_dir / name)
        queue.extend(ldd_paths(src))
    print(f"shared libraries: {len(seen)}")


def ignore_python(_dir, names):
    return [name for name in names if name in PY_SKIP or name.endswith(".pyc")]


def write_icon(path: Path):
    import math
    import cairo

    size = 256
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surface)
    cr.scale(size / 64, size / 64)
    cr.set_source_rgb(0.09, 0.10, 0.12)
    cr.arc(32, 32, 30, 0, 2 * math.pi)
    cr.fill()

    def ang(hour):
        return -math.pi / 2 + (hour / 24) * 2 * math.pi

    cr.set_line_width(5)
    cr.set_line_cap(cairo.LINE_CAP_BUTT)
    cr.set_source_rgb(0.88, 0.48, 0.20)
    cr.arc(32, 32, 22, ang(21), ang(24))
    cr.stroke()
    cr.arc(32, 32, 22, ang(0), ang(6))
    cr.stroke()
    cr.set_source_rgb(0.30, 0.55, 1)
    cr.arc(32, 32, 22, ang(7), ang(16.5))
    cr.stroke()
    cr.set_source_rgb(0.13, 0.77, 0.37)
    cr.arc(32, 32, 22, ang(14.5), ang(21))
    cr.stroke()
    cr.set_source_rgb(0.95, 0.95, 0.96)
    cr.set_line_width(2)
    hand = ang(20.4)
    cr.move_to(32 - 4 * math.cos(hand), 32 - 4 * math.sin(hand))
    cr.line_to(32 + 18 * math.cos(hand), 32 + 18 * math.sin(hand))
    cr.stroke()
    path.parent.mkdir(parents=True, exist_ok=True)
    surface.write_to_png(str(path))


def download_appimagetool() -> Path:
    TOOLS.mkdir(parents=True, exist_ok=True)
    dest = TOOLS / "appimagetool-x86_64.AppImage"
    if not dest.exists() or dest.stat().st_size < 100_000:
        print(f"download {APPIMAGETOOL_URL}")
        urllib.request.urlretrieve(APPIMAGETOOL_URL, dest)
    dest.chmod(dest.stat().st_mode | stat.S_IEXEC)
    return dest


def build():
    if APPDIR.exists():
        shutil.rmtree(APPDIR)
    usr = APPDIR / "usr"
    lib = usr / "lib"
    bindir = usr / "bin"
    share = usr / "share"
    for path in (lib, bindir, share):
        path.mkdir(parents=True)

    py_exe = Path(sys.executable).resolve()
    py_tag = f"python{sys.version_info.major}.{sys.version_info.minor}"
    stdlib = Path(sysconfig.get_path("stdlib"))
    shutil.copy2(py_exe, bindir / "python3")
    os.chmod(bindir / "python3", 0o755)
    shutil.copytree(stdlib, lib / py_tag, symlinks=True, ignore=ignore_python)
    dist = lib / "python3" / "dist-packages"
    import cairo
    import gi

    shutil.copytree(Path(gi.__file__).resolve().parent, dist / "gi", symlinks=True)
    cairo_pkg = Path(cairo.__file__).resolve().parent
    if cairo_pkg.name == "cairo":
        shutil.copytree(cairo_pkg, dist / "cairo", symlinks=True)
    else:
        dist.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(cairo.__file__).resolve(), dist / Path(cairo.__file__).name)

    app = share / "market-clock"
    app.mkdir()
    shutil.copy2(ROOT / "market_clock.py", app / "market_clock.py")
    shutil.copy2(ROOT / "sessions.py", app / "sessions.py")
    shutil.copy2(ROOT / "platform_support.py", app / "platform_support.py")
    shutil.copy2(ROOT / "i18n.py", app / "i18n.py")
    shutil.copytree(ROOT / "fonts", app / "fonts")

    typelib_dir = lib / "girepository-1.0"
    typelib_dir.mkdir()
    for name in TYPELIBS:
        src = HOST_LIB / "girepository-1.0" / name
        if not src.exists():
            print("skip missing typelib", name)
            continue
        shutil.copy2(src, typelib_dir / name)

    pixbuf_src = HOST_LIB / "gdk-pixbuf-2.0"
    if pixbuf_src.exists():
        shutil.copytree(pixbuf_src, lib / "gdk-pixbuf-2.0", symlinks=True)
    gtk_src = HOST_LIB / "gtk-3.0"
    if gtk_src.exists():
        shutil.copytree(gtk_src, lib / "gtk-3.0", symlinks=True)

    shutil.copytree("/usr/share/themes/Adwaita", share / "themes" / "Adwaita", symlinks=True)
    icon_src = Path("/usr/share/icons/Adwaita")
    if icon_src.exists():
        shutil.copytree(icon_src, share / "icons" / "Adwaita", symlinks=True)
    hicolor = share / "icons" / "hicolor"
    hicolor.mkdir(parents=True)
    (hicolor / "index.theme").write_text(
        "[Icon Theme]\nName=Hicolor\nComment=Fallback\nDirectories=\n",
        encoding="utf-8",
    )

    zone = Path("/usr/share/zoneinfo")
    if zone.exists():
        shutil.copytree(zone, share / "zoneinfo", symlinks=True)

    schema_dir = share / "glib-2.0" / "schemas"
    schema_dir.mkdir(parents=True)
    host_schemas = Path("/usr/share/glib-2.0/schemas")
    for name in SCHEMAS:
        src = host_schemas / name
        if src.exists():
            shutil.copy2(src, schema_dir / name)
    run(["glib-compile-schemas", str(schema_dir)])

    gio_modules = lib / "gio" / "modules"
    gio_modules.mkdir(parents=True)
    (gio_modules / ".keep").write_text("", encoding="utf-8")

    seeds = [bindir / "python3"]
    for so in (dist / "gi").glob("*.so"):
        seeds.append(so)
    for so in (dist / "cairo").rglob("*.so"):
        seeds.append(so)
    for so in (lib / "python3.11" / "lib-dynload").glob("*.so"):
        seeds.append(so)
    seeds.append(HOST_LIB / "libgtk-3.so.0")
    for so in (lib / "gdk-pixbuf-2.0").rglob("*.so"):
        seeds.append(so)
    for so in (lib / "gtk-3.0").rglob("*.so"):
        seeds.append(so)
    bundle_shared_libs(seeds, lib)

    icon = APPDIR / "market-clock.png"
    write_icon(icon)
    shutil.copy2(icon, APPDIR / ".DirIcon")

    (APPDIR / "market-clock.desktop").write_text(
        """[Desktop Entry]
Type=Application
Name=Биржевые часы
GenericName=Торговые сессии
Comment=Суточный циферблат мировых бирж
Exec=market-clock
Icon=market-clock
Categories=Office;Finance;
Terminal=false
StartupNotify=true
""",
        encoding="utf-8",
    )

    (APPDIR / "AppRun").write_text(
        """#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
export LD_LIBRARY_PATH="$HERE/usr/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export GI_TYPELIB_PATH="$HERE/usr/lib/girepository-1.0"
export GDK_PIXBUF_MODULEDIR="$HERE/usr/lib/gdk-pixbuf-2.0/2.10.0/loaders"
export GTK_PATH="$HERE/usr/lib/gtk-3.0"
export GIO_MODULE_DIR="$HERE/usr/lib/gio/modules"
export XDG_DATA_DIRS="$HERE/usr/share${XDG_DATA_DIRS:+:$XDG_DATA_DIRS}"
export GSETTINGS_SCHEMA_DIR="$HERE/usr/share/glib-2.0/schemas"
export TZDIR="$HERE/usr/share/zoneinfo"
export GTK_THEME="${GTK_THEME:-Adwaita:dark}"
export PYTHONNOUSERSITE=1
export PYTHONPATH="$HERE/usr/lib/python3/dist-packages${PYTHONPATH:+:$PYTHONPATH}"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/market-clock"
mkdir -p "$CACHE"
if [ ! -s "$CACHE/loaders.cache" ]; then
  "$HERE/usr/lib/gdk-pixbuf-2.0/gdk-pixbuf-query-loaders" > "$CACHE/loaders.cache" 2>/dev/null || true
fi
if [ -s "$CACHE/loaders.cache" ]; then
  export GDK_PIXBUF_MODULE_FILE="$CACHE/loaders.cache"
fi
exec "$HERE/usr/bin/python3" "$HERE/usr/share/market-clock/market_clock.py" "$@"
""",
        encoding="utf-8",
    )
    os.chmod(APPDIR / "AppRun", 0o755)

    tool = download_appimagetool()
    if OUTPUT.exists():
        OUTPUT.unlink()
    env = os.environ.copy()
    env["ARCH"] = "x86_64"
    env["APPIMAGE_EXTRACT_AND_RUN"] = "1"
    run([str(tool), str(APPDIR), str(OUTPUT)], env=env)
    OUTPUT.chmod(0o755)
    size = OUTPUT.stat().st_size / (1024 * 1024)
    print(f"wrote {OUTPUT} ({size:.1f} MiB)")


if __name__ == "__main__":
    try:
        build()
    except Exception as exc:
        print(f"build failed: {exc}", file=sys.stderr)
        raise
