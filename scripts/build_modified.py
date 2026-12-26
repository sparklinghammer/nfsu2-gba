r"""Build a cartridge with changed tables or texts.

The identical build (``map_code.py``) only takes a source that gives the
cartridge's own bytes: a changed table is left out there, and the listing keeps
its place. This script is for changes. It compiles every file of ``src/data/``
as it is now, with the texts of ``assets/text/``, the pictures of
``assets/pictures/``, the cities and tracks of ``assets/tracks/``, the models of
``assets/models/`` the sounds of ``assets/sounds/`` and the title's film of ``assets/film/``
when those folders exist
(``game_text.py``, ``game_pictures.py``, ``game_tracks.py``, ``game_models.py``,
``game_sounds.py`` and ``title_film.py`` write them), and puts each in its place of the cartridge's
image, which the last identical build has shown to be the sources' own.

Nothing may move: the rest of the image holds addresses as plain numbers. So a
table keeps its size, and the texts of a file, taken together, must fit where
the cartridge's were: shorten one to lengthen another. What they leave is
filled with zeros. A text that is the same twice in a file is stored once.
The pictures share their store the same way. A city keeps its numbers of sectors
and walls, and a track those of its placements, segments and points. The models share their tables, and
the instruments theirs; a piece of music keeps to its own.

Run ``map_code.py`` first. The result is ``build/nfsu2_modified.gba``; it holds
the game and must not be published.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/build_modified.py --rom $gbaRom [--text assets/text] [--pictures assets/pictures]
        [--tracks assets/tracks] [--models assets/models]
        [--sounds assets/sounds] [--film assets/film]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import game_models  # noqa: E402
import game_pictures  # noqa: E402
import game_sounds  # noqa: E402
import game_text  # noqa: E402
import game_tracks  # noqa: E402
import title_film  # noqa: E402
import match_functions as match  # noqa: E402
import rebuild_rom as rebuild  # noqa: E402
import symbols as names_file  # noqa: E402

CODE_MAP = PROJECT_ROOT / "output" / "code_map.json"
CHARACTERS = 256
GLYPHS = 224
NO_GLYPH = 0xFF


def undrawable(texts: dict, glyphs: bytes, widths: bytes) -> list[str]:
    """The characters of the texts that the game's fonts do not have: no glyph, or one of no width."""
    if len(glyphs) != CHARACTERS or len(widths) != GLYPHS:
        raise ValueError(f"the fonts' tables have {len(glyphs)} and {len(widths)} bytes, "
                         f"not {CHARACTERS} and {GLYPHS}")
    every = [text for found in texts["languages"].values() for text in found.values()]
    every += [line[1:] for pages in texts["credits"].values() for page in pages for line in page]
    every += [name for found in texts["names"].values() for name in found]
    bytes_used = set("".join(every).encode(game_text.CODE_PAGE)) - {10}
    return sorted(bytes([b]).decode(game_text.CODE_PAGE) for b in bytes_used
                  if glyphs[b] == NO_GLYPH or not widths[glyphs[b]])


def filled(content: bytes, size: int, what: str) -> bytes:
    """A piece of the image brought to its size with zeros; refused when it is too long."""
    if len(content) > size:
        raise ValueError(f"{what}: {len(content) - size} bytes too many for its {size}")
    return content + bytes(size - len(content))


def changed_runs(original: bytes, modified: bytes) -> list[tuple[int, int]]:
    """The runs of bytes that differ, two less than 16 bytes apart taken as one."""
    runs: list[list[int]] = []
    for block in range(0, len(original), 4096):
        if original[block:block + 4096] == modified[block:block + 4096]:
            continue
        for at in range(block, min(block + 4096, len(original))):
            if original[at] != modified[at]:
                if runs and at - runs[-1][1] < 16:
                    runs[-1][1] = at + 1
                else:
                    runs.append([at, at + 1])
    return [(lo, hi) for lo, hi in runs]


def data_sources(code_map: dict) -> list[dict]:
    """The pieces of the image the files of ``src/data/`` fill, from the last build's map."""
    if not code_map.get("rebuild", {}).get("identical"):
        raise ValueError("the last build was not identical: run map_code.py first")
    # the constants of a code file count as data too, and are not rebuilt here
    return [s for s in code_map["c_sources"] if s.get("data") and s["source"].startswith("src/data/")]


def build(rom: bytes, text_folder: Path, output: Path, picture_folder: Path = game_pictures.EDITED,
          track_folder: Path = game_tracks.EDITED, model_folder: Path = game_models.EDITED,
          sound_folder: Path = game_sounds.EDITED, film_folder: Path = title_film.EDITED) -> dict:
    pieces = data_sources(json.loads(CODE_MAP.read_text(encoding="utf-8")))
    known = {s.name: s for s in names_file.read_symbols()}
    names = game_text.text_names(game_text.TEXT_IDS.read_text(encoding="utf-8"))
    edited = text_folder.is_dir()
    texts = (game_text.texts_of(game_text.read_files(text_folder), names) if edited
             else game_text.read_texts(rom, names))
    index, widths = (known[name].address - rebuild.ROM_BASE for name in ("sGlyphIndex", "sLargeWidths"))
    fonts = rom[index:index + CHARACTERS], rom[widths:widths + GLYPHS]
    # the cartridge's own texts use a few such characters, which the game passes over
    cartridge = undrawable(game_text.read_texts(rom, names), *fonts)
    new = [c for c in undrawable(texts, *fonts) if c not in cartridge]
    if new:
        raise ValueError(f"the game's fonts have no {' '.join(new)}")
    changed = game_pictures.prepare_edited(rom, picture_folder)
    game_text.write_includes(texts)
    changed += game_tracks.prepare_edited(rom, track_folder)
    changed += game_models.prepare_edited(rom, model_folder)
    changed += game_sounds.prepare_edited(rom, sound_folder)
    changed += title_film.prepare_edited(rom, film_folder)
    lists, game_pictures.LISTS = game_pictures.LISTS, game_pictures.MODIFIED
    image = bytearray(rom)
    try:
        for source in sorted({p["source"] for p in pieces}):
            path = PROJECT_ROOT / source
            objects = match.data_objects(path)
            starts = match.data_addresses(path, objects, known)
            labels = match.text_labels(objects, starts)
            for obj, start in zip(objects, starts):
                _defined, undefined = match.object_symbols(obj)
                linked = match.placed_bytes(obj, undefined, {**known, **labels}, start)
                piece = next((p for p in pieces if int(p["start"], 16) == start), None)
                if piece is None:
                    raise ValueError(f"{source}: nothing of it was at 0x{start:08X} in the last build")
                size = piece["bytes"]
                if obj == objects[0] and len(linked) != size:
                    raise ValueError(f"{source}: its tables take {len(linked)} bytes, not {size}")
                image[start - rebuild.ROM_BASE:start - rebuild.ROM_BASE + size] = \
                    filled(linked, size, f"{source}, the texts")
    finally:
        game_pictures.LISTS = lists
        game_tracks.prepare(rom)
        game_models.prepare(rom)
        game_sounds.prepare(rom)
        title_film.prepare(rom)
        game_text.prepare(rom)         # the lists left as the identical build wants them
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(image)
    runs = changed_runs(rom, bytes(image))
    return {"image": str(output), "sha256": hashlib.sha256(image).hexdigest(),
            "texts": str(text_folder) if edited else "the cartridge's",
            "changed_files": changed,
            "changed_bytes": sum(a != b for a, b in zip(rom, image)) if runs else 0,
            "changed_runs": [[f"0x{rebuild.ROM_BASE + lo:08X}", hi - lo] for lo, hi in runs[:40]]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--text", type=Path, default=game_text.EDITED)
    parser.add_argument("--pictures", type=Path, default=game_pictures.EDITED)
    parser.add_argument("--tracks", type=Path, default=game_tracks.EDITED)
    parser.add_argument("--models", type=Path, default=game_models.EDITED)
    parser.add_argument("--sounds", type=Path, default=game_sounds.EDITED)
    parser.add_argument("--film", type=Path, default=title_film.EDITED)
    parser.add_argument("--output", type=Path, default=rebuild.BUILD / "nfsu2_modified.gba")
    args = parser.parse_args(argv)
    rom = rebuild._read_rom(args.rom)
    try:
        report = build(rom, args.text, args.output, args.pictures, args.tracks, args.models, args.sounds,
                       args.film)
    except ValueError as fault:
        raise SystemExit(f"not built: {fault}") from None
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
