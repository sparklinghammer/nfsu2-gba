r"""The film of the title screen: as nine PNG files to edit, and as the bytes the source includes.

Left alone, the title screen shows car 2 changing its looks: vinyls, bumpers, a skirt. Each
of the nine changes is a frame of this film, which is painted over the car's sheet of
pictures (``title_effects.c``; ``title_script.c`` says when). A frame holds only what
changes, so ``frame_0.png`` to ``frame_8.png`` are mostly empty: **number 0, shown in pink, is
"leave this pixel as it is"**. The sheet is 256 pixels by 200, and
``assets/pictures/world`` has it whole.

In the cartridge a frame is 200 rows. A row is its number (1 byte), its length (2 bytes),
then pairs until the row is full: how many pixels to leave, how many to paint and their
numbers. The authors' tool never counted above 128.

``prepare`` is called by the identical build (``match_functions.py``) and ``prepare_edited``
by ``build_modified.py``. The frames share the film's room.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/title_film.py --rom $gbaRom [--output assets/film] [--force]
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import game_pictures  # noqa: E402

LISTS = PROJECT_ROOT / "build" / "film"           # the files the sources include
EDITED = PROJECT_ROOT / "assets" / "film"

FILM, FILM_BYTES = 0x73C7E8, 38199                # sTitleFilm
FRAMES, WIDTH, ROWS = 9, 256, 200
RUN_MOST = 128
LEAVE, PINK = 0, (255, 0, 255)
TITLE_CITY = 2                                    # that of track 21, the first of sTitleTracks (title_effects.c)


def read_row(content: bytes, where: str) -> bytes:
    """A row's pixels, 0 where the film leaves the picture alone."""
    pixels, at = bytearray(), 0
    while len(pixels) < WIDTH:
        if at >= len(content):
            raise ValueError(f"{where} stops before its end")
        pixels += bytes(content[at])
        at += 1
        if len(pixels) < WIDTH:
            if at >= len(content):
                raise ValueError(f"{where} stops before its end")
            count = content[at]
            pixels += content[at + 1:at + 1 + count]
            at += 1 + count
    if len(pixels) != WIDTH or at != len(content):
        raise ValueError(f"{where} does not end with its {WIDTH} pixels")
    return bytes(pixels)


def write_row(pixels: bytes) -> bytes:
    """The pairs of a row, as the authors' tool wrote them."""
    out, x = bytearray(), 0
    while x < WIDTH:
        start = x
        while x < min(WIDTH, start + RUN_MOST) and pixels[x] == LEAVE:
            x += 1
        out.append(x - start)
        if x < WIDTH:
            start = x
            while x < min(WIDTH, start + RUN_MOST) and pixels[x] != LEAVE:
                x += 1
            out.append(x - start)
            out += pixels[start:x]
    return bytes(out)


def read_film(content: bytes) -> list[bytes]:
    """Each frame's pixels."""
    frames, at = [], 0
    for frame in range(FRAMES):
        pixels = bytearray()
        for row in range(ROWS):
            where = f"frame {frame}, row {row}"
            if at + 3 > len(content):
                raise ValueError(f"{where} is missing")
            number, length = struct.unpack_from("<BH", content, at)
            if number != row:
                raise ValueError(f"{where} has the number {number}")
            pixels += read_row(content[at + 3:at + 3 + length], where)
            at += 3 + length
        frames.append(bytes(pixels))
    if at != len(content):
        raise ValueError(f"{len(content) - at} bytes follow the last frame")
    return frames


def write_frame(pixels: bytes) -> bytes:
    out = bytearray()
    for row in range(ROWS):
        pairs = write_row(pixels[WIDTH * row:WIDTH * (row + 1)])
        out += struct.pack("<BH", row, len(pairs)) + pairs
    return bytes(out)


def colours_shown(rom: bytes) -> list[tuple[int, int, int]]:
    """The colours of the title's city, and pink for what is left alone."""
    at = game_pictures.RACE_COLOURS + game_pictures.BANK * (TITLE_CITY + 1)
    return [PINK, *game_pictures.colours_at(rom, at)[1:]]


def prepare(rom: bytes, folder: Path = LISTS) -> None:
    """The cartridge's frames as PNG files, and the film made again from those."""
    folder.mkdir(parents=True, exist_ok=True)
    colours, film = colours_shown(rom), b""
    for number, pixels in enumerate(read_film(rom[FILM:FILM + FILM_BYTES])):
        png = game_pictures.write_png(WIDTH, ROWS, pixels, colours)
        (folder / f"frame_{number}.png").write_bytes(png)
        film += write_frame(game_pictures.pixels_of(png, pixels, (WIDTH, ROWS), colours, f"frame {number}"))
    (folder / "film.bin").write_bytes(film)


def prepare_edited(rom: bytes, edited: Path = EDITED, folder: Path = LISTS) -> list[str]:
    """The film with the edited frames in place of the cartridge's. Gives the changed files' names."""
    prepare(rom, folder)
    names = [f"frame_{number}.png" for number in range(FRAMES)]
    strangers = [path.name for path in sorted(edited.glob("*")) if path.name not in names]
    if strangers:
        raise ValueError(f"not a frame of the film: {strangers[0]}")
    changed, film, colours = [], b"", colours_shown(rom)
    for name, pixels in zip(names, read_film(rom[FILM:FILM + FILM_BYTES])):
        if (edited / name).is_file():
            new = game_pictures.pixels_of((edited / name).read_bytes(), pixels, (WIDTH, ROWS), colours, name)
            if new != pixels:
                changed.append(name)
                pixels = new
        film += write_frame(pixels)
    if len(film) > FILM_BYTES:
        raise ValueError(f"the film takes {len(film) - FILM_BYTES} bytes too many for its room of {FILM_BYTES}")
    if changed:
        (folder / "film.bin").write_bytes(film)
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=EDITED)
    parser.add_argument("--force", action="store_true", help="overwrite files already there")
    args = parser.parse_args(argv)
    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != game_pictures.ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    prepare(rom)
    args.output.mkdir(parents=True, exist_ok=True)
    written = kept = 0
    for number in range(FRAMES):
        target = args.output / f"frame_{number}.png"
        if target.exists() and not args.force:
            kept += 1
            continue
        shutil.copyfile(LISTS / target.name, target)
        written += 1
    print(f"{written} files written to {args.output}, {kept} already there kept")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
