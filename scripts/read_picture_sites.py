r"""Which screen draws which picture of the menus: the call sites, read.

Section 8dt exported the menus' 196 small 8-bit pictures through a palette
that was a choice, because such a picture takes the bank of the screen that
draws it and nobody had read which screen that is. This reads it from the
code. (Model spec section 8dv.)

``the helpers``
    Thirty-odd routines hold the address of the menus' picture directory
    and index it by one of their arguments times 36. They are how code
    draws a picture; the argument is the picture's number.

``the sites``
    Every call of a helper, with the number it passes. Walking back from
    the call: a ``movs`` or a literal is a **constant**; a constant added
    to something loaded is a **base** -- the first of a run the site draws
    from; anything else is **computed**.

``the screens``
    A site belongs to a function, and a function to every front-end screen
    whose handler reaches it by calls. The screen's bank is in the screen
    table (section 8dt). A picture drawn only where one bank is loaded has
    that bank; one drawn under several is still settled when its texels'
    colours are the same in all of them.

``the runs``
    A site that adds a variable to a base reaches the pictures after the
    base. Which ones is the variable's business, not read here: a picture
    is taken to belong to a base's run when every record from the base to
    it has the base's size. That is a reading of the directory, marked as
    such.

``the numbers that pass through data`` (section 8dw)
    Half the pictures were named by no call. Their numbers are not in
    instructions:

    * a **table site** adds a word of a table to a constant, or loads the
      number from a record -- five of them, each read by hand and pinned
      to the code it was read from (``TABLE_SITES``);
    * an **inline site** adds a constant record offset, a picture's number
      times 36, to the directory's address, with no helper called;
    * an **opening** decodes a background and loads its palette: the
      picture and the bank are both arguments of one call.

``a constant a branch skips`` (section 8eb)
    ``movs r1, #A ; cmp ; beq over ; movs r1, #B ; over: bl helper``: the
    walk-back meets B first and stops, and A -- what the call passes when
    the branch is taken -- was never read. Such a site names both. Four
    sites have it, all in the two routines that draw the arrows of
    screens 12 and 14, and A is picture 220, 221, 222 or 223.

``a number a function forwards`` (section 8ec)
    A site whose number is "computed" may only be passing on the enclosing
    function's own argument: the register is copied from r0 to r3 at the
    entry and not otherwise written. Then the constant is at that
    function's callers, and ``relays`` reads it there. One site in the
    cartridge does this -- a helper handing its own picture to another --
    and it names no picture its callers do not already name.

``the program's states``
    Above the 42 screens the program has 26 states, each a routine that
    opens it and one that runs it, in two tables read with one index. A
    state whose opening routine reaches one opening with a constant bank
    opens under that bank. A picture drawn only from its routines is given
    it as a **reading**, not a law: the state may load another palette
    before it draws, and one of the two states that could be checked by
    eye does.

``the functions``
    A function starts where something calls it *or points at it*: a word
    of the image that is a Thumb pointer to code saving its return
    address. Without the second half a routine reached only through a
    table was read as the tail of the function before it, and its sites
    handed to that function's screens. A function that holds the address
    of a table of such pointers is taken to reach every routine in it.

Everything is a static reading of one ROM; ``export_screen_pictures.py
--boot`` looks for the pictures in the running game.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/read_picture_sites.py --rom $gbaRom `
        --output output/picture_sites.json
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: neither directory is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import extract_assets as assets  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256
ROM_BASE = 0x08000000
CODE = (0x0FBE74, 0x149060)            # the Thumb code (section 8ds)
DIRECTORY_POINTER = 0x081E0018         # the menus' picture directory
SCREEN_HANDLERS = 0x78D8A4             # 42 Thumb entry points
SCREENS = 42
# ``bx rN`` veneers the compiler calls through: address -> register.
VENEERS = {0x14E140 + 4 * k: k for k in range(5)} | {0x14E15C + 4 * k: 7 + k
                                                    for k in range(8)}
ASCII_ZERO = 0x30                      # see ``argument``: digits drawn from a string
HELPER_PROLOGUE = 24                   # instructions searched for the index
WALK_BACK = 30                         # instructions searched for an argument
RECORD = 36                            # one picture's record in the directory
INLINE_AHEAD = 4                       # instructions searched for a record offset

# The palette banks (section 8dt): sixteen of 512 bytes.
BANKS = 0x1DE018
BANK_BYTES = 512
BANK_COUNT = 16

# The program's states (section 8dw): two tables of Thumb entry points read
# with the byte at 0x03006080 -- what opens a state, and what runs it. Each
# is given with the instruction that loads its address.
STATE_OPENERS = 0x786C78
STATE_RUNNERS = 0x786CE0
STATES = 26
STATE_READERS = ((0x0FDF64, STATE_OPENERS), (0x0FDF9C, STATE_RUNNERS))

# The routines that open a screen: they point the context at the menus'
# directory, load a whole palette and decode a background. ``picture`` is
# the argument register holding the background's number; the bank is an
# argument too, or fixed in the routine.
OPENERS = {
    0x0FD2F0: {"picture": 1, "bank_register": 2,
               "pin": (0x0FD2F0, 0x0FD36E,
                       "6f78bbbc62e6b1f8815329a2d87c902898965f2c71897e4a3f0171aec269777f")},
    0x0FD3F4: {"picture": 1, "bank": 1,
               "pin": (0x0FD3F4, 0x0FD464,
                       "990efad51313116d3d7e26b02be03dbe888a9cd1482acb6f64d0ca2bdcb806fa")},
}
# One routine does the same with both written in it: it passes a bank's
# address to the palette loader, then adds a record offset to the directory.
INLINE_OPENINGS = (
    {"function": 0x0FDFC4, "palette_load": 0x0FDFC6, "site": 0x0FDFD2,
     "pin": (0x0FDFC4, 0x0FDFF2,
             "8e0a0218a0f39646f8832929a5e418bbae09ed265efaae947e20636a4982db1b")},
)

# The track table (section 8ab): a record's +0x08 is the picture of its
# circuit's map (section 8dw).
TRACK_TABLE = 0x786618
TRACK_RECORD = 12
TRACK_RECORDS = 34

# The sites whose picture number comes out of data. Each was read by hand;
# ``pins`` are the instructions the reading rests on. A picture is
# ``base`` + a value + one of ``plus``; the values are ``count`` items of
# ``width`` bytes, ``stride`` apart from ``table`` + ``field``, or given
# outright when the code bounds them itself.
TABLE_SITES = (
    {"site": 0x11A900,
     "pins": ((0x11A874, 0x11A904,
               "e5881af8db7ac351aefdd18e103a38c0c54b98d5c1c5861f17284cf1ce4926de"),),
     "base": 0x6B, "table": 0x78C9A4, "count": 9, "width": 4, "stride": 4,
     "reading": "0x6B plus a word of the nine at ROM 0x78C9A4, indexed by a "
                "difference of two heights clamped to 0..8"},
    {"site": 0x11A9DA,
     "pins": ((0x11A912, 0x11A9DE,
               "3af5f06802619b7d77bbf8d3eae04b892efcdaa3242b8b8c7b3fb5ca9f324d24"),),
     "base": 0x75, "table": 0x78C9C8, "count": 9, "width": 4, "stride": 4,
     "reading": "0x75 plus a word of the nine at ROM 0x78C9C8, indexed the "
                "same way"},
    {"site": 0x11C314,
     "pins": ((0x11C2E0, 0x11C31E,
               "d350cf14b35f4b11b9188f63a4d7a5da0b951219de897109b413c00e5a106a4e"),),
     "base": 0xA8, "plus": (0, 2), "table": 0x78CA68, "count": 3, "width": 4, "stride": 4,
     "reading": "0xA8 plus a word of the three at ROM 0x78CA68, plus 0 or 2"},
    {"site": 0x11CEEE,
     "pins": ((0x11CE98, 0x11CEF2,
               "18ea2fab97be6fba864aef0e35cd95b15931ebc54ca75bb680445bfeb580d4a8"),
              (0x11D3F0, 0x11D43E,
               "3402e6963b742130361dab5c11aa06ee83f939dd7ba7a4613a4119bab54db6cf")),
     "base": 0xBB, "plus": (0, 4), "values": (0, 1, 2, 3),
     "reading": "0xBB or 0xBF plus a slot's value, which both writers of the "
                "slot mask with 3"},
    {"site": 0x11F218,
     "pins": ((0x11F1BC, 0x11F21C,
               "e231ae6570d02fdca20d1e66e22dc0c705b1bdb0ec2ad972130cdb05b0161fa4"),),
     "base": 0, "table": TRACK_TABLE, "field": 8, "count": TRACK_RECORDS, "width": 2,
     "stride": TRACK_RECORD, "skip_zero": True,
     "reading": "the halfword at +0x08 of a record of the track table, ROM "
                "0x786618; zero draws nothing"},
)
SKIPPED_TABLES = (STATE_OPENERS, STATE_RUNNERS, SCREEN_HANDLERS)
TABLE_LEAST = 2                        # function pointers in a row that make a table
TABLE_MOST = 64                        # words read from one


def half(rom: bytes, at: int) -> int:
    return struct.unpack_from("<H", rom, at)[0]


def bl_target(rom: bytes, at: int) -> int | None:
    """Where the Thumb ``bl`` at ``at`` goes, or None when it is not one."""
    if at + 4 > len(rom):
        return None
    high, low = half(rom, at), half(rom, at + 2)
    if high & 0xF800 != 0xF000 or low & 0xF800 != 0xF800:
        return None
    offset = (high & 0x7FF) << 12 | (low & 0x7FF) << 1
    if offset & 0x400000:
        offset -= 0x800000
    return at + 4 + offset


def literal(rom: bytes, at: int) -> int | None:
    """The word a ``ldr rN, [pc, #x]`` at ``at`` loads, or None."""
    word = half(rom, at)
    if word & 0xF800 != 0x4800:
        return None
    return struct.unpack_from("<I", rom, ((at + 4) & ~3) + (word & 0xFF) * 4)[0]


def indexing_argument(rom: bytes, start: int) -> int | None:
    """Which argument register a routine multiplies by 36, if it does so early.

    Follows copies of r0..r3 through the prologue to the three instructions
    ``lsls a, b, #3 ; adds a, a, b ; lsls a, a, #2``. None when they are
    not there or ``b`` is not an argument.
    """
    alias = {0: 0, 1: 1, 2: 2, 3: 3}
    for k in range(HELPER_PROLOGUE):
        at = start + 2 * k
        word = half(rom, at)
        if word & 0xFFC0 == 0x1C00:                      # adds rd, rs, #0
            rd, rs = word & 7, word >> 3 & 7
            alias[rd] = alias.get(rs) if rs in alias else None
            if alias[rd] is None:
                alias.pop(rd)
            continue
        if word & 0xFF00 == 0x4600:                      # mov rd, rs
            rd = word & 7 | word >> 4 & 8
            rs = word >> 3 & 0xF
            if rs in alias:
                alias[rd] = alias[rs]
            else:
                alias.pop(rd, None)
            continue
        if word & 0xF800 == 0x0000 and word >> 6 & 0x1F == 3:   # lsls a, b, #3
            a, b = word & 7, word >> 3 & 7
            add, shift = half(rom, at + 2), half(rom, at + 4)
            if (add == 0x1800 | b << 6 | a << 3 | a
                    and shift == 0x0000 | 2 << 6 | a << 3 | a):
                return alias.get(b)
        if bl_target(rom, at) is not None:
            return None
    return None


def helpers(rom: bytes, bounds: tuple[int, int] = CODE) -> dict[int, int]:
    """The routines that index the menus' directory: start -> argument register."""
    lo, hi = bounds
    out = {}
    for at in range(lo, hi, 2):
        if literal(rom, at) != DIRECTORY_POINTER:
            continue
        start = at
        while start > lo and half(rom, start) & 0xFF00 != 0xB500:
            start -= 2
        if start in out:
            continue
        register = indexing_argument(rom, start)
        if register is not None:
            out[start] = register
    if not out:
        raise ValueError("no routine indexes the menus' picture directory")
    return out


def call_edges(rom: bytes, bounds: tuple[int, int] = CODE) -> list[tuple[int, int]]:
    """Every call in the code: (site, target), through veneers too."""
    lo, hi = bounds
    out = []
    for at in range(lo, hi, 2):
        target = bl_target(rom, at)
        if target is None:
            continue
        if lo <= target < hi:
            out.append((at, target))
        elif target in VENEERS:
            register = VENEERS[target]
            for back in range(2, 40, 2):
                word = half(rom, at - back)
                if word & 0xF800 == 0x4800 and word >> 8 & 7 == register:
                    held = literal(rom, at - back)
                    if held & 1 and lo <= (held & ~1) - ROM_BASE < hi:
                        out.append((at, (held & ~1) - ROM_BASE))
                    break
    return out


def argument(rom: bytes, site: int, register: int, floor: int = CODE[0]) -> dict:
    """What a call passes in one register: a constant, a base, or computed."""
    if not 0 <= register <= 7:
        raise ValueError(f"r{register} is not a low register")
    added = 0
    at = site - 2
    for _ in range(WALK_BACK):
        if at < floor:
            break
        if bl_target(rom, at - 2) is not None or bl_target(rom, at) is not None:
            break                                        # a call wrote the register
        word = half(rom, at)
        if word & 0xF800 == 0x2000 and word >> 8 & 7 == register:   # movs r, #imm
            return {"kind": "constant", "value": (word & 0xFF) + added}
        if word & 0xF800 == 0x4800 and word >> 8 & 7 == register:   # ldr r, =literal
            return {"kind": "constant", "value": literal(rom, at) + added}
        if word & 0xF800 == 0x3000 and word >> 8 & 7 == register:   # adds r, #imm
            added += word & 0xFF
        elif word & 0xFE00 == 0x1C00 and word & 7 == register:      # adds r, s, #imm3
            added += word >> 6 & 7
            if added:
                return {"kind": "base", "value": added}
            return {"kind": "computed"}
        elif word & 0xF800 == 0x0000 and word & 7 == register and word >> 6 & 0x1F:
            return {"kind": "computed"}                  # a shift: not a base
        elif _writes(word, register):
            if not added:
                return {"kind": "computed"}
            if added == ASCII_ZERO and word & 0xF800 == 0x7800:
                # a character of a string of digits, plus 0x30: the string is
                # NUL-terminated, so a digit is its ASCII code
                return {"kind": "base", "value": 2 * ASCII_ZERO, "digits": True}
            return {"kind": "base", "value": added}
        at -= 2
    return {"kind": "computed"}


SKIP_BACK = 6                          # instructions searched for the first constant


def skipped_constant(rom: bytes, site: int, register: int,
                     floor: int = CODE[0]) -> int | None:
    """The constant a conditional branch skips on its way to a call, if any.

    Walking back from the call to the ``movs`` that sets the register, as
    ``argument`` does: when the instruction before that ``movs`` is a
    conditional branch whose target is the instruction after it, the
    branch jumps over the ``movs``, and a ``movs`` of the same register a
    few instructions earlier is what the call gets when it is taken.
    """
    if not 0 <= register <= 7:
        raise ValueError(f"r{register} is not a low register")
    at = site - 2
    for _ in range(WALK_BACK):
        if at - 2 < floor:
            return None
        if bl_target(rom, at - 2) is not None or bl_target(rom, at) is not None:
            return None
        word = half(rom, at)
        if word & 0xF800 == 0x2000 and word >> 8 & 7 == register:
            branch = half(rom, at - 2)
            if branch & 0xF000 != 0xD000 or branch >> 8 & 0xF >= 0xE:
                return None                              # not a conditional branch
            offset = branch & 0xFF
            if offset & 0x80:
                offset -= 0x100
            if at - 2 + 4 + 2 * offset != at + 2:
                return None                              # it does not skip this movs
            for back in range(2, SKIP_BACK + 1):
                earlier = half(rom, at - 2 * back)
                if earlier & 0xF800 == 0x2000 and earlier >> 8 & 7 == register:
                    return earlier & 0xFF
                if _writes(earlier, register) or bl_target(rom, at - 2 * back - 2) is not None:
                    return None
            return None
        if _writes(word, register):
            return None
        at -= 2
    return None


def forwarded_argument(rom: bytes, site: int, register: int, start: int) -> int | None:
    """The argument register a call's value comes from unchanged, or None.

    Walks back from the call to the function's first instruction. A copy
    (``adds rD, rS, #0`` or ``mov rD, rS``) follows the value to its source;
    any other write of it, or a call while it sits in r0 to r3, ends the
    walk with None. Reaching the start with the value in r0 to r3 answers
    that register. The walk is straight-line: branches are not followed.
    """
    if not 0 <= register <= 7:
        raise ValueError(f"r{register} is not a low register")
    if not start <= site:
        raise ValueError(f"0x{site:X} is before its function 0x{start:X}")
    at = site - 2
    while at >= start:
        if bl_target(rom, at - 2) is not None:
            if register <= 3:
                return None                              # a call took it
            at -= 4
            continue
        word = half(rom, at)
        if word & 0xFFC0 == 0x1C00 and word & 7 == register:     # adds rD, rS, #0
            register = word >> 3 & 7
        elif word & 0xFF00 == 0x4600 and (word & 7 | word >> 4 & 8) == register:  # mov
            source = word >> 3 & 0xF
            if source > 7:
                return None
            register = source
        elif _writes(word, register) or (
                word & 0xF800 in (0x2000, 0x3000, 0x3800, 0x4800, 0xA000, 0xA800)
                and word >> 8 & 7 == register):          # movs, adds/subs #imm8, ldr =, add pc/sp
            return None
        at -= 2
    return register if register <= 3 else None


def relays(rom: bytes, sites: list[dict], edges: list[tuple[int, int]],
           starts: list[int], helpers_found: dict[int, int]) -> list[dict]:
    """The computed sites that forward their function's argument, read at its callers."""
    named = {site["value"] for site in sites if site["kind"] == "constant"}
    out = []
    for site in sites:
        if site["kind"] != "computed" or site.get("helper") not in helpers_found:
            continue
        entry = forwarded_argument(rom, site["site"], helpers_found[site["helper"]],
                                   site["function"])
        if entry is None:
            continue
        callers = []
        for caller, target in edges:
            if target == site["function"]:
                callers.append({"site": caller, **argument(rom, caller, entry)})
        values = sorted({c["value"] for c in callers if c["kind"] == "constant"})
        out.append({"site": site["site"], "function": site["function"],
                    "argument": entry, "callers": len(callers),
                    "constants_at_the_callers": values,
                    "pictures_no_other_site_names": [v for v in values if v not in named]})
    return out


def references_to_records(rom: bytes, directory: int, blob: int, records: list[dict],
                           wanted: list[int], bounds: tuple[int, int] = CODE) -> dict:
    """Every way the cartridge could name some records of a directory (section 8ef).

    A word anywhere in the image that points at a wanted record or at its
    pixel data; and, in the code, a constant added to a register just
    loaded with the directory's address, or a field read through it past
    the first record, that lands on a wanted record.
    """
    lo, hi = bounds
    targets = {}
    for picture in wanted:
        if not 0 <= picture < len(records):
            raise ValueError(f"record {picture} of {len(records)}")
        targets[ROM_BASE + directory + RECORD * picture] = ("record", picture)
        targets[ROM_BASE + records[picture]["data_at"]] = ("pixels", picture)
    words = []
    for at in range(0, len(rom) - 3, 4):
        found = targets.get(struct.unpack_from("<I", rom, at)[0])
        if found:
            words.append({"at": at, "names": found[0], "picture": found[1]})
    offsets = []
    for at in range(lo, hi, 2):
        if literal(rom, at) != ROM_BASE + directory:
            continue
        register = half(rom, at) >> 8 & 7
        for k in range(1, INLINE_AHEAD * 8):
            word = half(rom, at + 2 * k)
            added = None
            if word & 0xF800 == 0x3000 and word >> 8 & 7 == register:
                added = word & 0xFF
            elif word & 0xF800 == 0x6800 and word >> 3 & 7 == register:
                added = (word >> 6 & 0x1F) * 4
            if added is not None and added // RECORD in wanted and added >= RECORD:
                offsets.append({"at": at + 2 * k, "picture": added // RECORD})
            if bl_target(rom, at + 2 * k) is not None:
                break
    return {"words": words, "offsets": offsets}


def _writes(word: int, register: int) -> bool:
    """Whether a Thumb instruction's destination is one low register."""
    top = word & 0xF800
    if top in (0x6800, 0x7800, 0x8800, 0x5800, 0x9800, 0x1800, 0x0800, 0x1000):
        return word & 7 == register if top != 0x9800 else word >> 8 & 7 == register
    if word & 0xFE00 in (0x5A00, 0x5C00, 0x5E00, 0x5600, 0x1A00):
        return word & 7 == register
    if word & 0xFC00 == 0x4000:                          # the ALU group
        return word & 7 == register
    if word & 0xFF00 == 0x4600:
        return (word & 7 | word >> 4 & 8) == register
    return False


def function_starts(rom: bytes, edges: list[tuple[int, int]]) -> list[int]:
    """Every called address that opens with ``push {.., lr}``, and the handlers.

    A literal pool can read as a ``bl``; its "target" is then anywhere. A
    routine that calls anything saves its return address first, so a target
    that does not is either a leaf -- which holds no call and owns no site
    -- or not a routine at all, and neither may split the function it
    falls in.

    A routine reached only through a table is a function too: every address
    a word of the image points at as such code is a start (section 8dw).
    """
    starts = {target for _site, target in edges if half(rom, target) & 0xFF00 == 0xB500}
    return sorted(starts | set(screen_handlers(rom)) | pointed_starts(rom))


def pointed_starts(rom: bytes, bounds: tuple[int, int] = CODE) -> set[int]:
    """Every address a word of the image points at as Thumb code saving its return."""
    lo, hi = bounds
    out = set()
    whole = len(rom) // 4
    for word in set(struct.unpack_from(f"<{whole}I", rom, 0)):
        target = (word & ~1) - ROM_BASE
        if word & 1 and lo <= target < hi and half(rom, target) & 0xFF00 == 0xB500:
            out.add(target)
    return out


def screen_handlers(rom: bytes) -> list[int]:
    out = []
    for screen in range(SCREENS):
        word = struct.unpack_from("<I", rom, SCREEN_HANDLERS + 4 * screen)[0]
        if not word & 1 or not CODE[0] <= (word & ~1) - ROM_BASE < CODE[1]:
            raise ValueError(f"screen {screen}'s handler is 0x{word:08X}")
        out.append((word & ~1) - ROM_BASE)
    return out


def owner(starts: list[int], at: int) -> int:
    """The function an address is in: the last start at or before it."""
    k = bisect.bisect_right(starts, at) - 1
    if k < 0:
        raise ValueError(f"0x{at:X} is before every function")
    return starts[k]


def reach(graph: dict[int, set[int]], start: int) -> set[int]:
    """Every function a function reaches by calls."""
    seen, stack = {start}, [start]
    while stack:
        for target in graph.get(stack.pop(), ()):
            if target not in seen:
                seen.add(target)
                stack.append(target)
    return seen


def pinned(rom: bytes, pins: tuple, what: str) -> None:
    """Refuse an image whose code is not the code a reading was made from."""
    for start, end, digest in pins:
        if hashlib.sha256(rom[start:end]).hexdigest() != digest:
            raise ValueError(f"the code at 0x{start:X} is not the code {what} was read from")


def pointer_tables(rom: bytes, starts: list[int], skip: tuple = SKIPPED_TABLES,
                   bounds: tuple[int, int] = CODE) -> dict[int, dict]:
    """Tables of function pointers some function holds the address of.

    A literal that points outside the code at ``TABLE_LEAST`` or more words
    which are Thumb pointers to function starts, zeros between them allowed.
    The tables that define a context -- the states' two and the screens' --
    are skipped: following them would give every screen to every other.
    """
    lo, hi = bounds
    known = set(starts)
    out: dict[int, dict] = {}
    for at in range(lo, hi, 2):
        held = literal(rom, at)
        if held is None or held & 3:
            continue
        table = held - ROM_BASE
        if not 0 <= table <= len(rom) - 4 or lo <= table < hi or table in skip:
            continue
        entries = []
        for k in range(TABLE_MOST):
            if table + 4 * k + 4 > len(rom):
                break
            word = struct.unpack_from("<I", rom, table + 4 * k)[0]
            if word & 1 and (word & ~1) - ROM_BASE in known:
                entries.append((word & ~1) - ROM_BASE)
            elif word:
                break
        if len(entries) >= TABLE_LEAST:
            out.setdefault(table, {"entries": entries, "held_by": set()})[
                "held_by"].add(owner(starts, at))
    return out


def call_graph(rom: bytes, edges: list[tuple[int, int]], starts: list[int]) -> dict:
    """Which functions a function reaches: by calls, and through tables it holds."""
    graph: dict[int, set[int]] = {}
    for site, target in edges:
        graph.setdefault(owner(starts, site), set()).add(target)
    for table in pointer_tables(rom, starts).values():
        for holder in table["held_by"]:
            graph.setdefault(holder, set()).update(table["entries"])
    return graph


def program_states(rom: bytes, openers: int = STATE_OPENERS, runners: int = STATE_RUNNERS,
                   count: int = STATES, readers: tuple = STATE_READERS,
                   bounds: tuple[int, int] = CODE) -> list[dict]:
    """The program's states: the routine that opens each and the one that runs it."""
    for at, table in readers:
        if literal(rom, at) != ROM_BASE + table:
            raise ValueError(f"0x{at:X} does not load the state table at 0x{table:X}")
    out = []
    for state in range(count):
        row: dict = {"state": state}
        for name, table in (("open", openers), ("run", runners)):
            word = struct.unpack_from("<I", rom, table + 4 * state)[0]
            if word and (not word & 1
                         or not bounds[0] <= (word & ~1) - ROM_BASE < bounds[1]):
                raise ValueError(f"state {state}'s {name} routine is 0x{word:08X}")
            row[name] = (word & ~1) - ROM_BASE if word else None
        out.append(row)
    return out


def inline_sites(rom: bytes, bounds: tuple[int, int] = CODE) -> list[dict]:
    """Loads of the directory's address that add a constant record offset to it.

    ``ldr rD, =directory`` and, within a few instructions, ``adds rD, rD,
    rK`` with ``rK`` a constant just built, or ``adds rD, #imm``: a multiple
    of 36 is a picture named with no helper called. An offset of zero is a
    helper's own use and is not one.
    """
    lo, hi = bounds
    out = []
    for at in range(lo, hi, 2):
        if literal(rom, at) != DIRECTORY_POINTER:
            continue
        register = half(rom, at) >> 8 & 7
        known: dict[int, int] = {}
        offset = None
        for k in range(1, INLINE_AHEAD + 1):
            here = at + 2 * k
            word = half(rom, here)
            if word & 0xF800 == 0x4800 and word >> 8 & 7 != register:      # ldr rK, =literal
                known[word >> 8 & 7] = literal(rom, here)
            elif word & 0xF800 == 0x2000 and word >> 8 & 7 != register:    # movs rK, #imm
                known[word >> 8 & 7] = word & 0xFF
            elif (word & 0xF800 == 0x0000 and word >> 6 & 0x1F
                  and word & 7 == word >> 3 & 7 and word & 7 in known):    # lsls rK, rK, #n
                known[word & 7] <<= word >> 6 & 0x1F
            elif word & 0xFE00 == 0x1800 and word & 7 == register:         # adds rD, a, b
                a, b = word >> 3 & 7, word >> 6 & 7
                if register in (a, b):
                    offset = known.get(b if a == register else a)
                break
            elif word & 0xF800 == 0x3000 and word >> 8 & 7 == register:    # adds rD, #imm
                offset = word & 0xFF
                break
            else:
                break
        if offset and offset % RECORD == 0:
            out.append({"site": at, "kind": "constant", "value": offset // RECORD,
                        "inline": True})
    return out


def table_pictures(rom: bytes, entry: dict) -> list[int]:
    """The pictures one table site can draw, from the table as the image holds it."""
    pinned(rom, entry["pins"], f"the site at 0x{entry['site']:X}")
    if "values" in entry:
        values = list(entry["values"])
    else:
        width = entry["width"]
        if width not in (2, 4):
            raise ValueError(f"a table of {width}-byte items is not read")
        values = []
        for k in range(entry["count"]):
            at = entry["table"] + entry.get("field", 0) + k * entry["stride"]
            if at < 0 or at + width > len(rom):
                raise ValueError(f"the table at 0x{entry['table']:X} runs past the image")
            values.append(struct.unpack_from("<H" if width == 2 else "<I", rom, at)[0])
    if entry.get("skip_zero"):
        values = [value for value in values if value]
    return sorted({entry["base"] + value + more
                   for value in values for more in entry.get("plus", (0,))})


def track_maps(rom: bytes, table: int = TRACK_TABLE, records: int = TRACK_RECORDS) -> dict:
    """Each circuit map's picture, and the tracks it is the map of.

    Record g + 1 of the track table is track g of the gate directory
    (section 8ab); its +0x08 is the picture, zero when it has none.
    """
    out: dict[int, list[int]] = {}
    for record in range(records):
        at = table + record * TRACK_RECORD + 8
        if at < 0 or at + 2 > len(rom):
            raise ValueError(f"the track table at 0x{table:X} runs past the image")
        picture = struct.unpack_from("<H", rom, at)[0]
        if picture:
            out.setdefault(picture, []).append(record - 1)
    return out


def openings(rom: bytes, edges: list[tuple[int, int]], starts: list[int]) -> list[dict]:
    """Every place a background is decoded with its palette: its picture, its bank."""
    for start, how in OPENERS.items():
        pinned(rom, (how["pin"],), f"the opener at 0x{start:X}")
    out = []
    for site, target in edges:
        how = OPENERS.get(target)
        if how is None:
            continue
        picture = argument(rom, site, how["picture"])
        bank = ({"kind": "constant", "value": how["bank"]} if "bank" in how
                else argument(rom, site, how["bank_register"]))
        out.append({"site": site, "opener": target, "function": owner(starts, site),
                    "picture": picture["value"] if picture["kind"] == "constant" else None,
                    "bank": bank["value"] if bank["kind"] == "constant" else None})
    named = {row["site"]: row["value"] for row in inline_sites(rom)}
    for inline in INLINE_OPENINGS:
        pinned(rom, (inline["pin"],), f"the opening at 0x{inline['function']:X}")
        held = literal(rom, inline["palette_load"])
        bank, rest = divmod((held or 0) - ROM_BASE - BANKS, BANK_BYTES)
        if held is None or rest or not 0 <= bank < BANK_COUNT:
            raise ValueError(f"0x{inline['palette_load']:X} does not load a bank's address")
        if inline["site"] not in named:
            raise ValueError(f"0x{inline['site']:X} names no picture")
        out.append({"site": inline["site"], "opener": None, "function": inline["function"],
                    "picture": named[inline["site"]], "bank": bank})
    return sorted(out, key=lambda row: row["site"])


def state_banks(states: list[dict], opened: list[dict], graph: dict) -> dict[int, int]:
    """The bank each state runs under: the one its opening routine opens with.

    A state whose opening routine reaches no opening, an opening whose bank
    is not a constant, or two banks, has none here.
    """
    out = {}
    for row in states:
        if row["open"] is None:
            continue
        functions = reach(graph, row["open"])
        banks = {opening["bank"] for opening in opened if opening["function"] in functions}
        if len(banks) == 1 and None not in banks:
            out[row["state"]] = banks.pop()
    return out


def read_sites(rom: bytes) -> dict:
    """Every place a picture is named, with the screens and states that reach it."""
    found = helpers(rom)
    edges = call_edges(rom)
    states = program_states(rom)
    # a state's routine is an entry point even when it is a leaf and saves nothing
    starts = sorted(set(function_starts(rom, edges))
                    | {row[name] for row in states for name in ("open", "run")
                       if row[name] is not None})
    graph = call_graph(rom, edges, starts)
    reached = [reach(graph, handler) for handler in screen_handlers(rom)]
    within = {row["state"]: (reach(graph, row["open"]) if row["open"] is not None else set())
              | (reach(graph, row["run"]) if row["run"] is not None else set())
              for row in states}
    opened = openings(rom, edges, starts)

    def where(function: int) -> dict:
        return {"function": function,
                "screens": [k for k, functions in enumerate(reached) if function in functions],
                "states": [k for k, functions in within.items() if function in functions]}

    tables = {entry["site"]: entry for entry in TABLE_SITES}
    sites = []
    for site, target in edges:
        if target not in found and site not in tables:
            continue
        row = {"site": site, "helper": target, **where(owner(starts, site))}
        if site in tables:
            entry = tables.pop(site)
            row.update(kind="table", pictures=table_pictures(rom, entry),
                       reading=entry["reading"])
        else:
            row.update(argument(rom, site, found[target]))
            if row["kind"] == "constant":
                other = skipped_constant(rom, site, found[target])
                if other is not None:
                    sites.append({**row, "value": other, "skipped": True})
        sites.append(row)
    if tables:
        raise ValueError("no call at table site(s) "
                         + ", ".join(f"0x{site:X}" for site in sorted(tables)))
    for row in inline_sites(rom):
        sites.append({"site": row["site"], "helper": None,
                      **where(owner(starts, row["site"])), "kind": "constant",
                      "value": row["value"], "inline": True})
    sites.sort(key=lambda row: row["site"])
    return {"helpers": found, "functions": len(starts), "sites": sites,
            "relays": relays(rom, sites, edges, starts, found),
            "states": states, "openings": opened,
            "state_banks": state_banks(states, opened, graph)}


def run_from(sizes: list[tuple[int, int]], base: int, picture: int) -> bool:
    """Whether every record from ``base`` to ``picture`` has the base's size."""
    if not 0 <= base <= picture < len(sizes):
        return False
    return all(sizes[k] == sizes[base] for k in range(base, picture + 1))


def picture_screens(sites: list[dict], sizes: list[tuple[int, int]]) -> dict[int, dict]:
    """For each picture a site reaches: the screens, the states, and how.

    A constant names its picture. A base names its run. A picture is also
    taken into the run of a constant when a base site exists for the same
    number -- and not otherwise: a lone constant draws one picture. A table
    site names the pictures its table holds (section 8dw).
    """
    out: dict[int, dict] = {}

    def add(picture: int, site: dict, how: str) -> None:
        slot = out.setdefault(picture, {"screens": set(), "states": set(), "sites": 0,
                                        "how": set()})
        slot["screens"].update(site["screens"])
        slot["states"].update(site.get("states", ()))
        slot["sites"] += 1
        slot["how"].add(how)

    for site in sites:
        if site["kind"] == "constant" and 0 <= site["value"] < len(sizes):
            add(site["value"], site, "constant")
        elif site["kind"] == "base" and 0 <= site["value"] < len(sizes):
            base = site["value"]
            add(base, site, "base")
            picture = base + 1
            while run_from(sizes, base, picture):
                add(picture, site, "run")
                picture += 1
        elif site["kind"] == "table":
            for picture in site["pictures"]:
                if 0 <= picture < len(sizes):
                    add(picture, site, "table")
    return {picture: {"screens": sorted(slot["screens"]), "states": sorted(slot["states"]),
                      "sites": slot["sites"], "how": sorted(slot["how"])}
            for picture, slot in sorted(out.items())}


def bank_verdict(screens: list[int], bank_of: dict[int, int], used: set[int],
                 palettes: dict[int, tuple], states: tuple = (),
                 state_bank: dict[int, int] | None = None) -> dict:
    """What the screens and states that draw a picture say about its palette.

    A state counts when its bank is known; one that has none says nothing.
    ``by_states`` marks a verdict no screen contributes to. A screen's bank
    is the one the front end loads for it; a state's is only the one its
    opening routine loads, and the state may load another before it draws
    -- picture 34, drawn in state 6, does not join the background that
    state opens under its bank. Such a verdict is a reading to check.
    """
    of_screens = {bank_of[screen] for screen in screens}
    of_states = {state_bank[state] for state in states if state in (state_bank or {})}
    banks = sorted(of_screens | of_states)
    if not banks:
        return {"verdict": "no screen", "banks": []}
    more = {"by_states": True} if not of_screens else {}
    if len(banks) == 1:
        return {"verdict": "one bank", "banks": banks, **more}
    same = all(len({palettes[bank][index] for bank in banks}) == 1 for index in used)
    return {"verdict": "same colours in its banks" if same else "banks differ",
            "banks": banks, **more}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    found = read_sites(rom)
    kinds: dict[str, int] = {}
    for site in found["sites"]:
        kinds[site["kind"]] = kinds.get(site["kind"], 0) + 1
    unreached = sum(1 for site in found["sites"] if not site["screens"])
    nowhere = sum(1 for site in found["sites"] if not site["screens"] and not site["states"])
    print(f"{len(found['helpers'])} helpers, {len(found['sites'])} sites: {kinds}; "
          f"{unreached} in functions no screen's handler reaches, {nowhere} of them "
          "in none a state reaches either")
    print(f"{len(found['states'])} states; a bank read for "
          f"{dict(sorted(found['state_banks'].items()))}")
    for opening in found["openings"]:
        print(f"  opening at 0x{opening['site']:X}: picture {opening['picture']}, "
              f"bank {opening['bank']}")
    for site in found["sites"]:
        if site["kind"] == "table":
            print(f"  table site 0x{site['site']:X}: pictures {site['pictures']}; "
                  f"screens {site['screens']}")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8",
                               newline="\n")
        print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
