#!/usr/bin/env python3
"""Собрать Windows или macOS-пакет биржевых часов.

Windows: MSYS2 MinGW GTK 3, результат dist/MarketClock-windows-x64.zip
macOS: Homebrew GTK 3, результат dist/MarketClock-macos-<arch>.zip
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
BUILD = ROOT / "build" / "desktop"
GTK_RUNTIME = ROOT / "build" / "gtk-runtime"
VERSION = "1.2.0"


def run(cmd, **kwargs):
    print("+", " ".join(str(c) for c in cmd))
    subprocess.check_call(cmd, **kwargs)


def prefix() -> Path:
    if sys.platform == "win32":
        raw = os.environ.get("MINGW_PREFIX")
        if not raw:
            raise SystemExit("Нужен MSYS2 MinGW: переменная MINGW_PREFIX пуста")
        return Path(raw)
    brew = shutil.which("brew")
    if not brew:
        raise SystemExit("Нужен Homebrew")
    return Path(subprocess.check_output([brew, "--prefix"], text=True).strip())


def copy_file(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        shutil.copy2(src, dest)


def windows_deps(dll: Path, bindir: Path) -> list[Path]:
    try:
        out = subprocess.check_output(["objdump", "-p", str(dll)], text=True, stderr=subprocess.DEVNULL)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    found = []
    for line in out.splitlines():
        line = line.strip()
        if not line.startswith("DLL Name:"):
            continue
        name = line.split(":", 1)[1].strip()
        candidate = bindir / name
        if candidate.exists():
            found.append(candidate)
    return found


def mac_deps(dylib: Path, libdir: Path) -> list[Path]:
    try:
        out = subprocess.check_output(["otool", "-L", str(dylib)], text=True, stderr=subprocess.DEVNULL)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    found = []
    for line in out.splitlines()[1:]:
        raw = line.strip().split(" ", 1)[0]
        if not raw or raw.startswith("@"):
            name = Path(raw).name
            candidate = libdir / name
            if candidate.exists():
                found.append(candidate)
            continue
        path = Path(raw)
        if path.exists() and (str(path).startswith("/opt/") or str(path).startswith("/usr/local/")):
            found.append(path)
    return found


def bundle_closure(seeds: list[Path], dest: Path, walker, search: Path) -> None:
    seen = set()
    queue = list(seeds)
    while queue:
        src = queue.pop()
        if src.name in seen or not src.exists():
            continue
        seen.add(src.name)
        copy_file(src, dest / src.name)
        queue.extend(walker(src, search))
    print(f"native libraries: {len(seen)}")


def copy_gtk(gtk_root: Path, pref: Path) -> None:
    if sys.platform == "win32":
        bindir = pref / "bin"
        seeds = [bindir / "libgtk-3-0.dll", bindir / "libgdk-3-0.dll"]
        query = bindir / "gdk-pixbuf-query-loaders.exe"
        if query.exists():
            seeds.append(query)
        bundle_closure(seeds, gtk_root / "bin", windows_deps, bindir)
        typelib_src = pref / "lib" / "girepository-1.0"
        pixbuf_src = pref / "lib" / "gdk-pixbuf-2.0"
    else:
        libdir = pref / "lib"
        seeds = [libdir / "libgtk-3.0.dylib", libdir / "libgdk-3.0.dylib"]
        query = libdir / "gdk-pixbuf-2.0" / "gdk-pixbuf-query-loaders"
        bundle_closure([p for p in seeds if p.exists()], gtk_root / "lib", mac_deps, libdir)
        if query.exists():
            copy_file(query, gtk_root / "lib" / "gdk-pixbuf-2.0" / "gdk-pixbuf-query-loaders")
            os.chmod(gtk_root / "lib" / "gdk-pixbuf-2.0" / "gdk-pixbuf-query-loaders", 0o755)
        typelib_src = libdir / "girepository-1.0"
        pixbuf_src = libdir / "gdk-pixbuf-2.0"

    if typelib_src.is_dir():
        shutil.copytree(typelib_src, gtk_root / "lib" / "girepository-1.0", dirs_exist_ok=True)
    if pixbuf_src.is_dir():
        shutil.copytree(pixbuf_src, gtk_root / "lib" / "gdk-pixbuf-2.0", dirs_exist_ok=True)
    schemas = pref / "share" / "glib-2.0" / "schemas"
    if schemas.is_dir():
        dest = gtk_root / "share" / "glib-2.0" / "schemas"
        dest.mkdir(parents=True, exist_ok=True)
        for item in schemas.iterdir():
            if item.is_file():
                shutil.copy2(item, dest / item.name)
        compiler = shutil.which("glib-compile-schemas")
        if compiler:
            run([compiler, str(dest)])


def pyinstaller() -> Path:
    if BUILD.exists():
        shutil.rmtree(BUILD)
    DIST.mkdir(parents=True, exist_ok=True)
    name = "MarketClock"
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        name,
        "--distpath",
        str(DIST),
        "--workpath",
        str(BUILD),
        "--specpath",
        str(BUILD),
        "--paths",
        str(ROOT),
        "--add-data",
        f"{ROOT / 'sessions.py'}{os.pathsep}.",
        "--add-data",
        f"{ROOT / 'platform_support.py'}{os.pathsep}.",
        "--add-data",
        f"{ROOT / 'market_clock.py'}{os.pathsep}.",
        "--add-data",
        f"{ROOT / 'i18n.py'}{os.pathsep}.",
        "--add-data",
        f"{ROOT / 'fonts'}{os.pathsep}fonts",
        "--hidden-import",
        "gi",
        "--hidden-import",
        "cairo",
        "--collect-all",
        "gi",
        "--collect-all",
        "cairo",
        str(ROOT / "packaging" / "launch.py"),
    ]
    run(cmd, cwd=ROOT)
    if sys.platform == "darwin":
        return DIST / f"{name}.app"
    return DIST / name


def place_gtk(bundle: Path, gtk_src: Path) -> Path:
    if sys.platform == "darwin":
        target = bundle / "Contents" / "MacOS" / "gtk"
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(gtk_src, target)
        macos = bundle / "Contents" / "MacOS"
        binary = macos / "MarketClock"
        wrapped = macos / "MarketClock-bin"
        if binary.exists() and not wrapped.exists():
            binary.rename(wrapped)
        wrapper = macos / "MarketClock"
        wrapper.write_text(
            """#!/bin/sh
DIR="$(cd "$(dirname "$0")" && pwd)"
export DYLD_LIBRARY_PATH="$DIR/gtk/lib${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
export GI_TYPELIB_PATH="$DIR/gtk/lib/girepository-1.0"
export XDG_DATA_DIRS="$DIR/gtk/share${XDG_DATA_DIRS:+:$XDG_DATA_DIRS}"
export GSETTINGS_SCHEMA_DIR="$DIR/gtk/share/glib-2.0/schemas"
export GTK_THEME="${GTK_THEME:-Adwaita:dark}"
exec "$DIR/MarketClock-bin" "$@"
""",
            encoding="utf-8",
        )
        wrapper.chmod(0o755)
        plist = bundle / "Contents" / "Info.plist"
        if plist.exists():
            text = plist.read_text(encoding="utf-8")
            text = text.replace(
                "<key>CFBundleName</key>",
                "<key>CFBundleDisplayName</key>\n  <string>Биржевые часы</string>\n  <key>CFBundleName</key>",
                1,
            )
            plist.write_text(text, encoding="utf-8")
        return bundle
    target = bundle / "gtk"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(gtk_src, target)
    return bundle


def zip_dir(src: Path, dest: Path) -> None:
    if dest.exists():
        dest.unlink()
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in src.rglob("*"):
            zf.write(path, path.relative_to(src.parent))
    print(f"wrote {dest}")


def main() -> None:
    if sys.platform not in {"win32", "darwin"}:
        raise SystemExit("Этот сборщик только для Windows и macOS")
    pref = prefix()
    gtk_src = GTK_RUNTIME
    if gtk_src.exists():
        shutil.rmtree(gtk_src)
    copy_gtk(gtk_src, pref)
    bundle = pyinstaller()
    place_gtk(bundle, gtk_src)
    arch = platform.machine().lower()
    if sys.platform == "win32":
        zip_dir(bundle, DIST / f"MarketClock-{VERSION}-windows-x64.zip")
    else:
        zip_dir(bundle, DIST / f"MarketClock-{VERSION}-macos-{arch}.zip")


if __name__ == "__main__":
    main()
