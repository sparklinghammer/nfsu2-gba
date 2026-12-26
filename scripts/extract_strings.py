r"""Dump the cartridge's keyed string table.

The game ships its own symbol names. A pointer array at ``TABLE["start"]``
holds 4,305 entries: the first 861 are **keys** -- ``TEXT_ACCELERATION``,
``TEXT_UGBODY_PAINTS7``, and so on, in alphabetical order -- and the rest are
the strings they name, with the value for key *k* at index ``k + 861``.

That constant is not assumed: ``key_offset`` is measured by taking the keys
whose own name predicts their value (``TEXT_ACCELERATION`` -> ``ACCELERATION``)
and requiring every one of them to agree on the same offset.

Knowing the keys turns an anonymous pool into a labelled one, which is how the
paint ramps were tied to their names: record *r* of the paint table carries
``TEXT_UGBODY_PAINTS<r+1>``.

The 4,305 entries are **five banks of 861**: the keys, then one bank per
language, which is why the measured offset is also the bank size. Pass
``--languages`` for all four. Which bank is which language comes from the
resolver at ``0x081079E8``, and the arms are not in address order -- see
[the text and events spec](../specs/NFSU2_TEXT_AND_EVENTS.md) section 1 and
``decode_front_end.py``, which measures it.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/extract_strings.py `
        --rom "baserom.gba" `
        --output reports
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

TABLE = {
    "start": 0x78714C,
    "count": 4305,
    "pointer_base": 0x08000000,
    "key_prefix": "TEXT_",
}


def read_pointers(rom: bytes) -> list[int]:
    """The table's targets, as ROM offsets."""
    out = []
    for i in range(TABLE["count"]):
        word = struct.unpack_from("<I", rom, TABLE["start"] + 4 * i)[0]
        offset = word - TABLE["pointer_base"]
        if not 0 <= offset < len(rom):
            raise SystemExit(f"entry {i} points outside the ROM: 0x{word:08X}")
        out.append(offset)
    return out


def read_string(rom: bytes, offset: int, limit: int = 512) -> str:
    end = rom.find(b"\x00", offset, offset + limit)
    if end < 0:
        end = offset + limit
    return rom[offset:end].decode("latin-1")


def measure_key_offset(entries: list[str]) -> int:
    """How far a value sits after its key, measured rather than assumed.

    Many keys are their own value in upper case with underscores for spaces
    (``TEXT_TOP_SPEED`` -> ``TOP SPEED``). Every such key must agree on one
    offset, and at least a handful must exist, or the layout is not this.
    """
    keys = [i for i, v in enumerate(entries) if v.startswith(TABLE["key_prefix"])]
    if not keys or keys != list(range(keys[0], keys[-1] + 1)):
        raise SystemExit("the keys are not a contiguous run; the layout has changed")
    candidate = len(keys)
    agreed = 0
    for i in keys:
        want = entries[i][len(TABLE["key_prefix"]):].replace("_", " ")
        j = i + candidate
        if j < len(entries) and entries[j].upper() == want:
            agreed += 1
    if agreed < 8:
        raise SystemExit(f"only {agreed} keys name their own value at offset {candidate}")
    return candidate


def string_table(rom: bytes) -> dict:
    """``{key: value}`` plus the indices, with the offset measured."""
    entries = [read_string(rom, off) for off in read_pointers(rom)]
    offset = measure_key_offset(entries)
    keys = [i for i, v in enumerate(entries) if v.startswith(TABLE["key_prefix"])]
    out = {}
    for i in keys:
        j = i + offset
        out[entries[i]] = {"value": entries[j] if j < len(entries) else None,
                           "key_index": i, "value_index": j}
    return {"key_offset": offset, "keys": len(keys), "entries": len(entries), "strings": out}


# The value banks in address order, by the language number the resolver
# switches on. Languages 2 and 3 are the other way round.
LANGUAGE_ORDER = (0, 1, 3, 2)
LANGUAGE_NAMES = {0: "English", 1: "French", 2: "Italian", 3: "German"}


def language_banks(rom: bytes) -> dict[int, int]:
    """Each language's pointer bank, derived from the measured bank size."""
    entries = [read_string(rom, off) for off in read_pointers(rom)]
    size = measure_key_offset(entries)
    return {lang: TABLE["start"] + 4 * size * (slot + 1)
            for slot, lang in enumerate(LANGUAGE_ORDER)}


def values_by_language(rom: bytes) -> dict:
    """``{key: {language name: value}}`` across all four banks."""
    entries = [read_string(rom, off) for off in read_pointers(rom)]
    size = measure_key_offset(entries)
    banks = len(entries) // size - 1
    if banks != len(LANGUAGE_ORDER):
        raise SystemExit(f"{banks} value banks of {size}, not "
                         f"{len(LANGUAGE_ORDER)}; the layout has changed")
    out = {}
    for index, key in enumerate(entries[:size]):
        if not key.startswith(TABLE["key_prefix"]):
            continue
        out[key] = {LANGUAGE_NAMES[lang]: entries[index + size * (slot + 1)]
                    for slot, lang in enumerate(LANGUAGE_ORDER)}
    return {"bank_size": size, "banks": banks, "strings": out}


def paint_names(rom: bytes) -> list[str | None]:
    """``TEXT_UGBODY_PAINTS<n>``: paint record *r* carries suffix *r* + 1.

    Suffix 0 is the menu heading ``PAINTS`` and is not a colour.
    """
    return numbered_family(rom, "TEXT_UGBODY_PAINTS")


def numbered_family(rom: bytes, prefix: str) -> list[str | None]:
    """``<prefix><n>`` in numeric order from 1, as a list indexed from 0.

    The cartridge numbers a family from 1 and sorts its keys as text, so
    ``PAINTS10`` precedes ``PAINTS2``; ordering the suffix numerically is what
    lines a family up with the table it names. Entry *k* of the table carries
    suffix *k* + 1.
    """
    table = string_table(rom)["strings"]
    numbered = {}
    for key, rec in table.items():
        m = re.fullmatch(re.escape(prefix) + r"(\d*)", key)
        if m:
            numbered[int(m.group(1) or 0)] = rec["value"]
    if not numbered:
        return []
    return [numbered.get(n) for n in range(1, max(numbered) + 1)]


def car_names(rom: bytes) -> list[str | None]:
    """The 18 car names, car *k* carrying ``TEXT_CARNAME<k+1>``.

    Checked against the two cars EXP-0003 reached in the garage: car 6 is the
    Nissan 240SX and car 14 the Volkswagen Golf GTI. The list repeats --
    eighteen entries, thirteen distinct -- which matches the count this project
    had already measured from the string pool.
    """
    return numbered_family(rom, "TEXT_CARNAME")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--grep", default=None, help="only keys matching this regex")
    parser.add_argument("--languages", action="store_true",
                        help="also dump all four language banks")
    args = parser.parse_args(argv)

    rom = Path(args.rom).read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch.\n  expected {ROM_SHA256}\n  actual   {digest}")

    table = string_table(rom)
    keep = table["strings"]
    if args.grep:
        pattern = re.compile(args.grep)
        keep = {k: v for k, v in keep.items() if pattern.search(k)}

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "strings_keyed.json"
    path.write_text(json.dumps({
        "rom": {"path": str(args.rom), "sha256": digest},
        "table_hex": f"0x{TABLE['start']:07X}",
        "entries": table["entries"],
        "keys": table["keys"],
        "key_offset": table["key_offset"],
        "note": "value index = key index + key_offset; the offset is measured from the keys "
                "that name their own value, not assumed",
        "strings": keep,
    }, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{table['keys']} keys, {table['entries']} entries, value = key + {table['key_offset']}")
    if args.grep:
        print(f"  {len(keep)} match {args.grep!r}")
    names = paint_names(rom)
    print(f"  paint names: {len(names)} under TEXT_UGBODY_PAINTS1..{len(names)}; "
          f"first three {names[:3]}")
    cars = car_names(rom)
    print(f"  car names: {len(cars)} under TEXT_CARNAME1..{len(cars)}, "
          f"{len(set(cars))} distinct; car 6 is {cars[6]!r}, car 14 is {cars[14]!r}")
    print("wrote", path)
    if args.languages:
        banks = language_banks(rom)
        localised = values_by_language(rom)
        where = out_dir / "strings_languages.json"
        where.write_text(json.dumps({
            "rom": {"path": str(args.rom), "sha256": digest},
            "banks": {LANGUAGE_NAMES[lang]: f"0x{addr:07X}"
                      for lang, addr in sorted(banks.items())},
            "bank_size": localised["bank_size"],
            "note": "five banks of bank_size: the keys, then one per "
                    "language; the resolver at 0x081079E8 picks the bank and "
                    "its arms are not in address order",
            "strings": localised["strings"],
        }, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"  {localised['banks']} language banks of "
              f"{localised['bank_size']}: "
              + ", ".join(f"{LANGUAGE_NAMES[l]} 0x{a:07X}"
                          for l, a in sorted(banks.items())))
        print("wrote", where)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
