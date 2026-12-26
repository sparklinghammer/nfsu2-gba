r"""Export the text the keyed string table does not reach.

``extract_strings.py`` dumps the 4,305 entries of the keyed table. The
7,961 bytes after its last string, ``rom:0x754F93``--``0x756EAC``, are text
that table does not name. This reads them by the code that does.
(Model spec section 8eg.)

``the drivers``
    A run of 13 pointers at ``rom:0x78B4A4``: twelve driver names -- one of
    them, ``NITRO``, is the keyed table's own string -- then
    ``INVALID LANGUAGE``. The code holds the run's first address.

``the credits``
    The routine at ``0x08109D80`` picks a list of lines and a list of page
    lengths by the language global ``0x030057B0``: 1 for French, 2 for
    Italian, anything else the English. A page length is a byte, a zero
    ends the list, and the lengths' sum is the list's line count. A line's
    first byte is its style -- ``'0'`` a name, ``'1'`` a heading; a line that
    starts with ``'x'`` is a legal line, drawn by another routine, with its
    style in the next byte. The printer takes that byte without looking at
    it, so a line that lacks the digit loses its first character.

``the nicknames``
    A run of 40 pointers at ``rom:0x78BF00``, copied into a name field by
    ``0x081124AA`` and its siblings.

``the end of the block``
    Is not text: constants the code loads, a table of IWRAM addresses, the
    identification strings of two Nintendo libraries, the EEPROM library's
    two device records, and 32 bytes of a half sine.

Everything is a static reading of one ROM. The routine that draws the
credits is read, not run.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/export_unkeyed_text.py --rom $gbaRom `
        --output reports/strings_unkeyed.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: neither directory is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import extract_strings as keyed  # noqa: E402
import read_picture_sites as sites  # noqa: E402

ROM_SHA256 = sites.ROM_SHA256
ROM_BASE = sites.ROM_BASE
BLOCK = (0x754F93, 0x756EAC)
LONGEST = 256                       # bytes a line of this block may hold

# The credits routine and the getter beside it, as read.
CREDITS = 0x109D80
GETTER = 0x109FF8
PINS = ((0x109D80, 0x109FEC,
         "f854fff73922b3629149a1e305f554e060dcf04d656163cf102005b2dda1dd3f"),
        (0x109FF8, 0x10A050,
         "6a573401cb88836b6528a3db91686c37710d3f0267c826bb09dac1ae4d9de60d"))
LANGUAGE = 0x030057B0
# The language global's value -> (page lengths, lines). Any other value takes
# the default arm, and German (3) is one of them.
CREDIT_ARMS = {1: ("French", 0x78BDC8, 0x78B880), 2: ("Italian", 0x78BE08, 0x78BB20)}
CREDIT_DEFAULT = ("English", 0x78BD88, 0x78B618)
# The printer's fourth arm and the getter's: entered when the routine's own
# copy of the language is 3, which the routine never sets.
FOURTH_ARM = 0x78BB1C
LEGAL = 0x78                        # 'x'
STYLES = {0x30: "name", 0x31: "heading"}

DRIVERS = 0x78B4A4
NICKNAMES = 0x78BF00
NICKNAME_COPIER = 0x1124AA
NAME_LONGEST = 24


def read_text(rom: bytes, at: int, longest: int = LONGEST) -> bytes:
    """The bytes from ``at`` up to its zero; refused when no zero comes."""
    if not 0 <= at < len(rom):
        raise ValueError(f"0x{at:X} is outside the image")
    end = rom.find(b"\x00", at, at + longest + 1)
    if end < 0:
        raise ValueError(f"the text at 0x{at:X} has no end within {longest} bytes")
    return rom[at:end]


def shown(raw: bytes) -> str:
    """A string as the game's Latin-1 font would show it."""
    return raw.decode("latin-1")


def word(rom: bytes, at: int) -> int:
    return struct.unpack_from("<I", rom, at)[0]


def pointer_run(rom: bytes, at: int, longest: int = NAME_LONGEST, most: int = 256) -> list[int]:
    """Words from ``at`` that point at a short printable string; where the run ends."""
    out = []
    while len(out) < most:
        target = word(rom, at + 4 * len(out)) - ROM_BASE
        if not 0 <= target < len(rom):
            break
        try:
            raw = read_text(rom, target, longest)
        except ValueError:
            break
        if not raw or any(c < 0x20 for c in raw):
            break
        out.append(target)
    if not out:
        raise ValueError(f"no pointer to a string at 0x{at:X}")
    return out


def page_lengths(rom: bytes, at: int, most: int = 255) -> list[int]:
    """A credits page table: one byte a page, a zero after the last."""
    out = []
    while rom[at + len(out)] != 0:
        out.append(rom[at + len(out)])
        if len(out) > most:
            raise ValueError(f"the page table at 0x{at:X} has no end within {most} pages")
    if not out:
        raise ValueError(f"the page table at 0x{at:X} is empty")
    return out


def credit_line(raw: bytes) -> dict:
    """One line of the credits, read as the printer at 0x08109EE0 reads it."""
    if not raw:
        raise ValueError("an empty line has no style byte")
    legal = raw[0] == LEGAL
    if legal and len(raw) < 2:
        raise ValueError("a legal line ends after its 'x'")
    style = raw[1] if legal else raw[0]
    text = raw[2:] if legal else raw[1:]
    # the legal printer keeps the low four bits; the other subtracts '0'
    value = ((style & 0xF) << 4) if legal else ((style - 0x30) << 4) & 0xFFFFFFFF
    return {"legal": legal, "style": STYLES.get(style), "style_byte": style,
            "style_value": value, "text": shown(text),
            "slip": None if style in STYLES else
            f"the style byte is {chr(style)!r}: the printer takes it as the style and "
            f"the line is drawn without it"}


def credits(rom: bytes) -> dict:
    """Each language's credits, by page, with the arms that do not lead to one."""
    arms = [CREDIT_DEFAULT] + [CREDIT_ARMS[k] for k in sorted(CREDIT_ARMS)]
    out = {}
    for language, pages_at, lines_at in arms:
        pages = page_lengths(rom, pages_at)
        lines = []
        for k in range(sum(pages)):
            at = word(rom, lines_at + 4 * k) - ROM_BASE
            lines.append({"at": at, **credit_line(read_text(rom, at))})
        laid, first = [], 0
        for count in pages:
            laid.append(lines[first:first + count])
            first += count
        out[language] = {"pages_at": pages_at, "lines_at": lines_at,
                         "lines_end": lines_at + 4 * len(lines),
                         "pages": len(pages), "lines": len(lines), "laid": laid}
    # the lists sit end to end, with one word between French and Italian, and
    # the page tables follow the last
    english, french, italian = out["English"], out["French"], out["Italian"]
    if (english["lines_end"], french["lines_end"] + 4, italian["lines_end"]) != (
            french["lines_at"], italian["lines_at"], english["pages_at"]):
        raise ValueError("the three lists of lines are not end to end")
    if french["lines_end"] != FOURTH_ARM:
        raise ValueError("the fourth arm is not the word between French and Italian")
    fourth = word(rom, FOURTH_ARM) - ROM_BASE
    return {"by_language": out,
            "language_global": LANGUAGE,
            "routine": ROM_BASE + CREDITS,
            "german": "the language global's value 3 takes the default arm: the English list",
            "fourth_arm": {
                "at": FOURTH_ARM, "first_line_at": fourth,
                "first_line": shown(read_text(rom, fourth)),
                "reading": "the printer's arm and the getter's for a fourth list: one word "
                           "before the Italian list, so the Italian lines one place late, "
                           "after an empty one. The routine sets its copy of the language "
                           "only to 0, 1 or 2."}}


def references(rom: bytes, lo: int, hi: int) -> dict[int, list[int]]:
    """Every word of the image that points into ``lo``..``hi``."""
    out: dict[int, list[int]] = {}
    for at in range(0, len(rom) - 3, 4):
        target = word(rom, at) - ROM_BASE
        if lo <= target < hi:
            out.setdefault(target, []).append(at)
    return out


def literal_loaders(rom: bytes, value: int, bounds: tuple[int, int] = sites.CODE) -> list[int]:
    """Every ``ldr rN, [pc, #x]`` in the code that loads ``value``."""
    return [at for at in range(bounds[0], bounds[1], 2)
            if sites.literal(rom, at) == value]


def half_sine(length: int = 32, top: int = 255) -> bytes:
    """floor(top * sin(pi * k / length)) for k in 0..length-1."""
    return bytes(math.floor(top * math.sin(math.pi * k / length)) for k in range(length))


def keyed_characters(rom: bytes) -> set[int]:
    """The bytes above 0x7F that the keyed table's strings use."""
    used: set[int] = set()
    for at in set(keyed.read_pointers(rom)):
        used.update(c for c in read_text(rom, at, 1024) if c >= 0x80)
    return used


def the_tail(rom: bytes, start: int, end: int) -> dict:
    """What follows the last text: named by its look, not by a reading of its users."""
    data = rom[start:end]
    sine = half_sine()
    at = data.rfind(sine)
    words = [word(rom, a) for a in range(start, end - 3, 4)]
    return {
        "start": start, "end": end,
        "library_ids": [{"at": start + m.start(), "text": m.group().decode()}
                        for m in re.finditer(rb"[A-Za-z][A-Za-z0-9_]{7,}", data)],
        "iwram_words": sum(1 for w in words if 0x03000000 <= w < 0x03008000),
        "half_sine": None if at < 0 else {
            "at": start + at, "bytes": len(sine),
            "law": "floor(255 * sin(pi * k / 32)), k = 0..31"},
        "eeprom_records": [{"at": a, "bytes": word(rom, a), "address_bits": word(rom, a + 8)}
                           for a in (word(rom, p) - ROM_BASE for p in
                                     (end - 0x38, end - 0x34))
                           if start <= a < end],
    }


# Section 8eq: what a credits line's style value does. The glyph drawer
# 0x081468CC writes each texel as the glyph's value plus its fifth argument
# (``ldr r6, [sp, #0x2C]; adds r2, r2, r6`` and ``adds r3, r3, r6``); the line
# printer passes the style down to it. The legal printer 0x0812CB10 calls the
# line drawer with a style of 0 and never reads its own style argument.
GLYPH_DRAWER_ADDS = (0x146944, 0x1469BC)       # ldr r6, [sp, #0x2c], then adds
LEGAL_PRINTER = (0x12CB10, 0x12CCF0)
LEGAL_STYLE_SLOT = 0xC0                        # [sp, #0xC0] in the legal printer


def style_reading(rom: bytes) -> dict:
    """The style value as the drawers use it; refused when the code is not the one read."""
    for at in GLYPH_DRAWER_ADDS:
        load, add = sites.half(rom, at), sites.half(rom, at + 2)
        # ldr r6, [sp, #0x2C]; adds rD, rN, r6 (r6 in bits 6-8)
        if load != 0x9E0B or add & 0xFFC0 != 0x1980:
            raise ValueError(f"0x{ROM_BASE + at:08X} is not the glyph drawer's add of the style")
    lo, hi = LEGAL_PRINTER
    reads = [ROM_BASE + at for at in range(lo, hi, 2)
             if sites.half(rom, at) & 0xF800 == 0x9800
             and (sites.half(rom, at) & 0xFF) * 4 == LEGAL_STYLE_SLOT]
    return {"glyph_texel": "the glyph's value plus the style",
            "line_styles": {"name": 0x00, "heading": 0x10},
            "legal_printer_reads_its_style": bool(reads)}


def extents(rom: bytes) -> list[tuple[int, int, str]]:
    """What the cartridge map counts: the pointer runs, the page tables, and
    every text before the block's tail that a word of the image reaches."""
    lo, hi = BLOCK
    told = credits(rom)
    by = told["by_language"]
    out = [(DRIVERS, DRIVERS + 4 * len(pointer_run(rom, DRIVERS)), "the drivers' pointers"),
           (NICKNAMES, NICKNAMES + 4 * len(pointer_run(rom, NICKNAMES)),
            "the nicknames' pointers"),
           (by["English"]["lines_at"], by["Italian"]["lines_end"],
            "the credits' lines, three languages and the fourth arm's word")]
    for row in by.values():
        out.append((row["pages_at"], row["pages_at"] + row["pages"] + 1,
                    "a credits page table"))
    for target in sorted(references(rom, lo, tail_start(rom, told))):
        out.append((target, target + len(read_text(rom, target)) + 1, "a string"))
    return out


def tail_start(rom: bytes, told: dict | None = None) -> int:
    """The first word after the last text a table reaches."""
    told = told or credits(rom)
    reached = pointer_run(rom, DRIVERS) + pointer_run(rom, NICKNAMES) + [
        x["at"] for row in told["by_language"].values() for x in sum(row["laid"], [])]
    last = max(t for t in reached if BLOCK[0] <= t < BLOCK[1])
    return (last + len(read_text(rom, last)) + 1 + 3) & ~3


def build(rom: bytes) -> dict:
    """The block, every string in it, who reaches each, and what is not text."""
    sites.pinned(rom, PINS, "the credits reading")
    lo, hi = BLOCK
    drivers = pointer_run(rom, DRIVERS)
    nicknames = pointer_run(rom, NICKNAMES)
    told = credits(rom)
    tables = {"drivers": (DRIVERS, drivers), "nicknames": (NICKNAMES, nicknames)}
    for language, row in told["by_language"].items():
        tables[f"credits, {language}"] = (row["lines_at"], [x["at"] for x in
                                                              sum(row["laid"], [])])
    tables["credits, the fourth arm"] = (FOURTH_ARM, [told["fourth_arm"]["first_line_at"]])
    in_tables = {}
    for name, (at, targets) in tables.items():
        for k, target in enumerate(targets):
            in_tables.setdefault(at + 4 * k, name)
    pointed = references(rom, lo, hi)
    strings = []
    for target in sorted(pointed):
        raw = read_text(rom, target)
        sites_of = pointed[target]
        kinds = sorted({in_tables.get(s) or ("the code's literals" if sites.CODE[0] <= s <
                                             sites.CODE[1] else "elsewhere")
                        for s in sites_of})
        strings.append({"at": target, "bytes": len(raw), "text": shown(raw),
                        "printable": all(c >= 0x20 for c in raw),
                        "from": kinds, "words": sites_of})
    # after the last text a table reaches: the code's constants
    tail_at = tail_start(rom, told)
    covered = bytearray(hi - lo)
    for row in strings:
        for k in range(row["at"], row["at"] + row["bytes"] + 1):
            covered[k - lo] = 1
    unreached = []
    k = 0
    while k < hi - lo:
        if covered[k] or rom[lo + k] == 0:
            k += 1
            continue
        start = k
        while k < hi - lo and not covered[k] and rom[lo + k] != 0:
            k += 1
        unreached.append({"at": lo + start, "bytes": k - start,
                          "in_the_tail": lo + start >= tail_at})
    font = keyed_characters(rom)
    used = {c for row in strings if row["at"] < tail_at for c in row["text"].encode(
        "latin-1") if c >= 0x80}
    edges = sites.call_edges(rom)
    callers = {f"0x{ROM_BASE + target:08X}": {
        "calls": [ROM_BASE + s for s, t in edges if t == target],
        "words": [a for a in range(0, len(rom) - 3, 4) if word(rom, a) == ROM_BASE + target + 1]}
        for target in (CREDITS, GETTER)}
    runners = [(a - sites.STATE_RUNNERS) // 4 for a in callers[f"0x{ROM_BASE + CREDITS:08X}"]
               ["words"] if 0 <= a - sites.STATE_RUNNERS < 4 * 26 and a % 4 == 0]
    told["state"] = runners[0] if len(runners) == 1 else None
    return {
        "rom_sha256": hashlib.sha256(rom).hexdigest(),
        "block": {"start": lo, "end": hi, "bytes": hi - lo, "text_end": tail_at},
        "drivers": {"at": DRIVERS, "loaded_by": [ROM_BASE + s for s in
                                                 literal_loaders(rom, ROM_BASE + DRIVERS)],
                    "names": [{"at": t, "text": shown(read_text(rom, t)),
                               "in_the_block": lo <= t < hi} for t in drivers]},
        "nicknames": {"at": NICKNAMES, "copied_by": ROM_BASE + NICKNAME_COPIER,
                      "loaded_by": [ROM_BASE + s for s in
                                    literal_loaders(rom, ROM_BASE + NICKNAMES)],
                      "names": [shown(read_text(rom, t)) for t in nicknames]},
        "credits": told,
        "callers": callers,
        "slips": [{"language": language, "at": x["at"], "text": x["text"], "slip": x["slip"]}
                  for language, row in told["by_language"].items()
                  for x in sum(row["laid"], []) if x["slip"]],
        "strings": strings,
        "unreached": unreached,
        "characters": {"above_0x7f": sorted(used),
                       "not_in_the_keyed_text": sorted(used - font)},
        "tail": the_tail(rom, tail_at, hi),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    found = build(rom)
    block = found["block"]
    print(f"block 0x{block['start']:X}..0x{block['end']:X}: text to 0x{block['text_end']:X}")
    print(f"drivers: {[n['text'] for n in found['drivers']['names']]}")
    for language, row in found["credits"]["by_language"].items():
        print(f"credits, {language}: {row['pages']} pages, {row['lines']} lines")
    print(f"nicknames: {len(found['nicknames']['names'])}")
    print(f"strings pointed at: {len(found['strings'])}; unreached runs: "
          f"{len(found['unreached'])} ({sum(1 for u in found['unreached'] if not u['in_the_tail'])}"
          f" before the tail)")
    for slip in found["slips"]:
        print(f"  slip, {slip['language']} 0x{slip['at']:X}: {slip['text'][:40]!r}")
    print(f"characters not in the keyed text: {found['characters']['not_in_the_keyed_text']}")
    tail = found["tail"]
    print(f"tail: {[i['text'] for i in tail['library_ids']]}, {tail['iwram_words']} IWRAM "
          f"words, half sine at {tail['half_sine'] and hex(tail['half_sine']['at'])}")
    print(f"callers: {found['callers']}")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(found, indent=1, ensure_ascii=False) + "\n",
                               encoding="utf-8", newline="\n")
        print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
