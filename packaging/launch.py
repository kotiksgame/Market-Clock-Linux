"""Точка входа собранного приложения: пути GTK, затем сами часы."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _base() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _prepare() -> None:
    base = _base()
    gtk = base / "gtk"
    if not gtk.is_dir():
        return
    lib = gtk / "lib"
    bindir = gtk / "bin"
    os.environ["GI_TYPELIB_PATH"] = str(lib / "girepository-1.0")
    loaders = lib / "gdk-pixbuf-2.0" / "2.10.0" / "loaders"
    if loaders.is_dir():
        os.environ["GDK_PIXBUF_MODULEDIR"] = str(loaders)
    os.environ["XDG_DATA_DIRS"] = str(gtk / "share")
    schemas = gtk / "share" / "glib-2.0" / "schemas"
    if schemas.is_dir():
        os.environ["GSETTINGS_SCHEMA_DIR"] = str(schemas)
    os.environ["GTK_THEME"] = os.environ.get("GTK_THEME", "Adwaita:dark")
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "market-clock"
    cache.mkdir(parents=True, exist_ok=True)
    query = None
    for candidate in (
        bindir / "gdk-pixbuf-query-loaders.exe",
        bindir / "gdk-pixbuf-query-loaders",
        lib / "gdk-pixbuf-2.0" / "gdk-pixbuf-query-loaders",
    ):
        if candidate.exists():
            query = candidate
            break
    loaders_cache = cache / "loaders.cache"
    if query is not None and not loaders_cache.exists():
        import subprocess

        env = os.environ.copy()
        try:
            text = subprocess.check_output([str(query)], env=env, text=True, stderr=subprocess.DEVNULL)
            loaders_cache.write_text(text, encoding="utf-8")
        except (OSError, subprocess.CalledProcessError):
            pass
    if loaders_cache.exists():
        os.environ["GDK_PIXBUF_MODULE_FILE"] = str(loaders_cache)
    if sys.platform == "win32":
        os.environ["PATH"] = str(bindir) + os.pathsep + os.environ.get("PATH", "")
        if hasattr(os, "add_dll_directory") and bindir.is_dir():
            os.add_dll_directory(str(bindir))
    elif sys.platform == "darwin":
        # Оболочка .app уже выставляет DYLD_LIBRARY_PATH до старта процесса.
        os.environ.setdefault("DYLD_LIBRARY_PATH", str(lib))


def main() -> None:
    _prepare()
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    import market_clock

    market_clock.main()


if __name__ == "__main__":
    main()
