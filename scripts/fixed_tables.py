"""What two assembly sources include and nobody edits: the sines and the header's logo.

``math_tables.s`` works its tables out by itself but for the sines, which the assembler
cannot: they are written here, under ``build/tables/``. ``cartridge_header.s`` needs the
logo every cartridge carries; it is Nintendo's, and is taken from the cartridge.

``match_functions.py`` calls ``prepare``. Nothing here is run by hand.
"""

from __future__ import annotations

import math
from pathlib import Path

LISTS = Path(__file__).resolve().parents[1] / "build" / "tables"

LOGO, LOGO_END = 0x04, 0xA0
SINES, ONE = 8192, 16384               # half a turn, and the number that stands for 1


def sines() -> list[int]:
    """16384 * sin over half a turn, cut to a whole."""
    return [int(ONE * math.sin(math.pi * i / SINES)) for i in range(SINES)]


def prepare(rom: bytes, folder: Path = LISTS) -> None:
    logo = rom[LOGO:LOGO_END]
    if len(logo) != LOGO_END - LOGO:
        raise ValueError("the cartridge is too short to have a header")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "logo.bin").write_bytes(logo)
    values = sines()
    (folder / "sines.inc").write_text(
        "".join("\t.hword\t" + ", ".join(map(str, values[at:at + 16])) + "\n" for at in range(0, SINES, 16)),
        encoding="ascii", newline="\n")
