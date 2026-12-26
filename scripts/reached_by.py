r"""Who reaches the functions that no source names: the tables of routines, and the calls the sources hide.

``docs/NFSU2_FUNCTION_INDEX.md`` finds a function's users by reading ``src/``. Three kinds of use
are not written there, and this script reads them from the cartridge:

- a **table of routines** (``TABLES``): the program's states, the front end's screens, the
  underground mode's dialogs, the entity types, the view modes, the track groups. Written to
  ``ghidra/routine_tables.csv``, one row an entry;
- a **call the source does not name**: one a macro writes, or one the compiler adds (a division, a
  double, a call through a pointer). Written to ``ghidra/reached_by.csv``, with the function that
  holds the call or the address;
- the **header**, for the first routine;
- **nothing**: no Thumb ``bl``, no word of the code and no table points to the function. The same
  file says ``nothing``. An unused routine, as far as this scan can tell.

Run it again after naming a function; ``scripts/function_index.py`` then reads both files.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/reached_by.py --rom $gbaRom            # compare with the two files
    $gbaPython -I scripts/reached_by.py --rom $gbaRom --write    # write them

Refused: a table entry that is neither 0 nor a function of ``src/``.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import io
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import function_index  # noqa: E402

ROM_BASE = 0x08000000
CODE = (0x080FBE74, 0x08150138)
# each table's address and length; what its index means is in function_index.TABLE_CASES
TABLES = {"sStateOpeners": (0x08786C78, 26), "sStateRunners": (0x08786CE0, 26),
          "sEntityRoutines": (0x08786D48, 57), "sViewRoutines": (0x08786E2C, 8),
          "sTrackGroupRoutines": (0x08786EB4, 34), "sDialogRunners": (0x0878C0D8, 21),
          "sScreenRunners": (0x0878D8A4, 42)}


def table_rows(rom: bytes, names: dict[int, str], tables: dict[str, tuple[int, int]]) -> list[tuple[str, int, str]]:
    """Every entry of the tables that is not 0: ``(table, index, function)``."""
    rows = []
    for table, (address, length) in tables.items():
        for index in range(length):
            at = address - ROM_BASE + 4 * index
            if at + 4 > len(rom):
                raise ValueError(f"{table}[{index}] is past the end of the ROM")
            word = struct.unpack_from("<I", rom, at)[0]
            if word and word & ~1 not in names:
                raise ValueError(f"{table}[{index}] holds 0x{word:08X}, no function of src/")
            if word:
                rows.append((table, index, names[word & ~1]))
    return rows


def thumb_call(rom: bytes, at: int) -> int | None:
    """The target of the ``bl`` at an offset, None when there is none."""
    high, low = struct.unpack_from("<2H", rom, at)
    if high & 0xF800 != 0xF000 or low & 0xF800 != 0xF800:
        return None
    offset = (high & 0x7FF) << 12 | (low & 0x7FF) << 1
    return ROM_BASE + at + 4 + offset - (0x800000 if offset & 0x400000 else 0)


def header_branch(rom: bytes) -> int:
    """Where the header's first word, an ARM ``b``, sends the console."""
    word = struct.unpack_from("<I", rom, 0)[0]
    if word >> 24 != 0xEA:
        raise ValueError(f"the ROM's first word 0x{word:08X} is no branch")
    offset = word & 0xFFFFFF
    return ROM_BASE + 8 + 4 * (offset - (0x1000000 if offset & 0x800000 else 0))


def code_users(rom: bytes, wanted: dict[int, str], starts: list[tuple[int, str]],
               code: tuple[int, int]) -> dict[str, set[str]]:
    """The functions whose code calls a wanted one by ``bl`` or holds its address in a word."""
    users: dict[str, set[str]] = {name: set() for name in wanted.values()}
    for at in range(code[0] - ROM_BASE, min(code[1] - ROM_BASE, len(rom) - 3), 2):
        targets = [thumb_call(rom, at)]
        if at % 4 == 0:
            targets.append(struct.unpack_from("<I", rom, at)[0] & ~1)
        for target in targets:
            if target in wanted:
                owner = starts[bisect.bisect_right(starts, (ROM_BASE + at, "\uffff")) - 1][1]
                if owner != wanted[target]:
                    users[wanted[target]].add(owner)
    return users


def as_csv(header: tuple[str, ...], rows: list[tuple]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue()


def run(root: Path, rom: bytes) -> dict[str, str]:
    """The two files' text."""
    found = function_index.build(root, with_scan=False)
    starts = sorted((f.address, f.name) for f in found if f.address is not None)
    tables = table_rows(rom, {at: name for at, name in starts}, TABLES)
    in_tables = {name for _table, _index, name in tables}
    wanted = {f.address: f.name for f in found
              if f.address is not None and not f.used_by and f.name not in in_tables}
    users = code_users(rom, wanted, starts, CODE)
    entry = header_branch(rom)
    reached = [(name, function_index.HEADER if at == entry
                else " ".join(sorted(users[name])) or function_index.NOTHING)
               for at, name in sorted(wanted.items())]
    return {function_index.TABLES_FILE: as_csv(("table", "index", "function"), tables),
            function_index.REACHED_FILE: as_csv(("function", "by"), reached)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    stale = []
    for name, text in run(args.root, args.rom.read_bytes()).items():
        path = args.root / name
        if args.write:
            path.write_text(text, encoding="utf-8", newline="\n")
        elif not path.is_file() or path.read_text(encoding="utf-8") != text:
            stale.append(name)
        print(f"{name}: {len(text.splitlines()) - 1} rows{', stale' if name in stale else ''}")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
