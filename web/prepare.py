#!/usr/bin/env python3
"""Prepares Neverball's data for the web build (web/CMakeLists.txt): the game's data folder, with every level set,
ball and course, and the maps compiled, as Neverball's packages have them.

    web/prepare.py DATA OUTPUT --po PO --mapc MAPC --node NODE --cache CACHE

DATA is the game's data folder, OUTPUT where its copy goes, which the web build preloads at /data. MAPC is mapc
built for Node (mapc.js), run with NODE. The maps are compiled to .sol files next to them, and the maps themselves
left out, as are the images' and models' sources (as Neverball's packages leave them out: mk/package.mk). The
compiled maps are kept in CACHE, and compiled again only when mapc, or the data, change. The translations in PO (the
game's po folder) are compiled with msgfmt to OUTPUT/locale, where the web build looks for them. OUTPUT is redone
whenever this script, mapc, the data or the translations change; when it's done, OUTPUT/.stamp is rewritten, which
relinks the web build.
"""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LEFT_OUT = ("*.map", "*.xcf", "*.wings", "screenshot.png", ".DS_Store")


def files(folder):
    return sorted(p for p in folder.rglob("*") if p.is_file())


def version(data, po, mapc):
    """What the data is made from: this script, mapc (its .js and .wasm), and the data's files and the translations
    (by name, size and modification time)."""
    h = hashlib.sha256(Path(__file__).read_bytes())
    for path in (mapc, mapc.with_suffix(".wasm")):
        h.update(path.read_bytes())
    for path in [*files(data), *sorted(po.glob("*.po"))]:
        st = path.stat()
        name = path.name if path.parent == po else path.relative_to(data)
        h.update(f"{name}\0{st.st_size}\0{st.st_mtime_ns}\n".encode())
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("data", type=Path, help="the game's data folder")
    parser.add_argument("output", type=Path, help="where to put the data")
    parser.add_argument("--po", type=Path, required=True, help="the game's translations (its po folder)")
    parser.add_argument("--mapc", type=Path, required=True, help="mapc built for Node (mapc.js)")
    parser.add_argument("--node", required=True, help="Node")
    parser.add_argument("--cache", type=Path, required=True, help="where to keep the compiled maps")
    args = parser.parse_args()
    data, output, po, mapc = args.data.resolve(), args.output.resolve(), args.po.resolve(), args.mapc.resolve()
    if not shutil.which("msgfmt"):
        sys.exit("Not found: msgfmt (gettext), for the translations")

    current = version(data, po, mapc)
    stamp = output / ".stamp"
    if stamp.exists() and stamp.read_text() == current:
        print(f"{output} is up to date")
        return
    print(f"Preparing the data in {output}", flush=True)
    shutil.rmtree(output, ignore_errors=True)
    shutil.copytree(data, output, ignore=shutil.ignore_patterns(*LEFT_OUT))

    # The maps, compiled where they are in the data (mapc writes the .sol next to the .map, and looks for the
    # textures and models it needs in the data). A compiled map is kept by the map's contents and what it's compiled
    # with: mapc, and the rest of the data.
    maps = [p for p in files(data) if p.suffix == ".map" and not p.name.endswith(".autosave.map")]
    common = hashlib.sha256(b"".join(p.read_bytes() for p in (mapc, mapc.with_suffix(".wasm"))))
    others = hashlib.sha256()
    for path in files(data):
        if path.suffix != ".map":
            st = path.stat()
            others.update(f"{path.relative_to(data)}\0{st.st_size}\0{st.st_mtime_ns}\n".encode())
    args.cache.mkdir(parents=True, exist_ok=True)

    def compile_map(source):
        relative = source.relative_to(data)
        key = hashlib.sha256(source.read_bytes() + str(relative).encode()
                             + common.digest() + others.digest()).hexdigest()[:24]
        cached = args.cache / f"{key}.sol"
        sol = (output / relative).with_suffix(".sol")
        if not cached.exists():
            work = output / relative   # the map, in the copy, so that mapc writes the .sol there
            shutil.copy(source, work)
            result = subprocess.run([args.node, str(mapc), str(work), str(output)], capture_output=True, text=True)
            work.unlink()
            if result.returncode or not sol.exists():
                sys.exit(f"mapc failed on {relative}:\n{result.stdout}{result.stderr}")
            shutil.copy(sol, cached)
        else:
            shutil.copy(cached, sol)
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        list(pool.map(compile_map, maps))
    print(f"{len(maps)} maps", flush=True)

    # The translations, where gettext looks for them: locale/LANG/LC_MESSAGES/neverball.mo (po/Makefile)
    languages = sorted(po.glob("*.po"))
    for source in languages:
        mo = output / "locale" / source.stem / "LC_MESSAGES" / "neverball.mo"
        mo.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["msgfmt", "-o", str(mo), str(source)], check=True)
    print(f"{len(languages)} translations", flush=True)
    stamp.write_text(current)


if __name__ == "__main__":
    main()
