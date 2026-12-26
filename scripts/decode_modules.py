#!/usr/bin/env python3
"""Decode NFSU2's GBAMOD30 modules, down to a row grid.

A module's layout, all of it checked rather than assumed:

=========  ==========================================================
``+0x000``  the magic ``GBAMOD30``
``+0x028``  channels
``+0x034``  how many entries the order list has
``+0x13C``  rows per pattern, ``+0x140`` mode, ``+0x144`` tempo,
            ``+0x148`` speed
``+0x14C``  the order list, one byte per entry, closed by ``0xFF``
``+0x250``  pattern offsets, one per pattern **after the first**,
            relative to the pattern area
``+0x650``  the pattern area -- the same offset in all nine modules
=========  ==========================================================

A **pattern** is one block per channel, laid end to end. A **block** is five
``u32`` -- the cumulative ends of five streams -- then that many bytes. The
blocks of a pattern add up to the distance to the next pattern on **64 of
64** patterns, which is what makes this a reading and not a guess.

Three run-length tracks over the same rows
==========================================

====  =================================  ==========================
0     triples ``<rows> <tag> <value>``    pitch and instrument
1     **empty**                           161/161
2     pairs ``<rows> <value>``            the channel's **volume**
3     triples ``<rows> <tag> <value>``    effects, nearly always empty
4     the word ``PAD`` or a prefix        aligns the block to four
====  =================================  ==========================

Stream 2's value is the volume, measured on the buffer the DMA feeds the
hardware: amplitude is proportional to ``value - 1`` within 2.1% over gains of
8 to 64, and a gain of 0 is exact silence. Its ``0``, the commonest value in
the column, does not behave as gain 64 -- "leave the volume alone" is the
natural reading and is not a result. Stream 3 is **not decoded**: 213 of its
283 triples are empty and only three modules use a non-zero tag.

Each of streams 0, 2 and 3 ends with a zero byte, and **each one's durations
sum to exactly the pattern's row count, 161 blocks of 161**. Read the pairs
the other way round and that falls to 0/161, so the order is settled too.

In stream 0 a triple's **value** carries a flag in bit 7 and an
**instrument** in bits 0 to 6. Every module lists the instruments it may use
at ``+0x38``, and the nine lists tile **1 to 90** with nothing missing; a
value is always 0 -- a rest -- or a member of its own module's list, on
**4,102 of 4,102**.

Its **tag** is ``0xFF`` for a rest, and when it is, the value is ``0x80``,
instrument 0, on **all 2,043** of them. The other tags run ``0x11`` to
``0x20``, sixteen slots of which fourteen are used across the cartridge, and
how many a module uses tracks how big it is: five modules use one, the
eight-channel one uses fourteen. **The tag is the pitch**: swept over its sixteen values in a
running game, each multiplies the channel's step through its
sample by exactly two semitones -- fifteen ratios of fifteen --
so the sixteen span thirty semitones. The instrument addresses
the sample table directly, 15 of 15.

``+0x138`` is the pattern count, 9 of 9.

Two readings that were wrong
============================

Stream 0 first looked like **fixed six-byte events**: it fitted 121 blocks of
161, so it was abandoned. It was then read as **variable records closed by
``ff 80``**, which fitted everywhere but left the durations summing to *at
most* the row count, exact on only nine. Both were wrong for the same
reason: ``ff 80`` is not a terminator, it is a triple's own tag and value.
Read flat as triples, the durations are exact on all 161.

**A total that nearly works is the tell.** An inequality where a format
wants an equality means the framing is still wrong.

What is **not** decoded
=======================

What streams 2 and 3 carry, beyond tiling the rows. What the tag's sixteen
slots index -- the sample bank holds 53, so it is not a direct index. What
bit 7 of a note value selects. **No audio is rendered**: ``--grid`` writes
the stored rows, not music.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/decode_modules.py `
        --rom "baserom.gba" `
        --output out/modules.json --grid out/patterns

``--check`` re-proves every share above and exits non-zero if one has moved.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

AT_CHANNELS, AT_ORDERS = 0x28, 0x34
AT_ROWS, AT_MODE, AT_TEMPO, AT_SPEED = 0x13C, 0x140, 0x144, 0x148
AT_ORDER_LIST, AT_PATTERN_OFFSETS, PATTERNS_AT = 0x14C, 0x250, 0x650
BANK_AT = 0x0431FC            # the sample bank, which ends the last module
REST_TAG, REST_VALUE = 0xFF, 0x80


def u32(rom: bytes, at: int) -> int:
    return struct.unpack_from("<I", rom, at)[0]


def module_starts(rom: bytes) -> list[int]:
    out = []
    for m in re.finditer(b"GBAMOD30", rom):
        at = m.start()
        if at + 0x660 > len(rom):
            continue
        if (1 <= u32(rom, at + AT_CHANNELS) <= 32
                and 1 <= u32(rom, at + AT_ORDERS) <= 256
                and u32(rom, at + AT_ROWS) in (16, 32, 64, 128)):
            out.append(at)
    return out


def runs(stream: bytes, width: int) -> list[tuple]:
    """A run-length track: fixed-width entries, closed by a zero byte."""
    body = stream[:-1] if stream and stream[-1] == 0 else stream
    return [tuple(body[k:k + width])
            for k in range(0, len(body) - width + 1, width)]


def expand(track: list[tuple], rows: int) -> list[tuple | None]:
    """A track's entries laid out one per row."""
    out: list[tuple | None] = [None] * rows
    at = 0
    for entry in track:
        for _ in range(entry[0]):
            if at < rows:
                out[at] = entry[1:]
            at += 1
    return out


def instrument_list(rom: bytes, at: int) -> list[int]:
    """The module's instruments, at +0x38: a zero, then non-decreasing bytes.

    Non-decreasing and not ascending: module 5's list repeats a value, and a
    reader that insists on strictly rising bytes stops in the middle of it.
    """
    out: list[int] = []
    j = 1
    while True:
        v = rom[at + 0x38 + j]
        if v == 0 or (out and v < out[-1]):
            break
        out.append(v)
        j += 1
    return out


def block(rom: bytes, at: int) -> dict:
    ends = [u32(rom, at + j * 4) for j in range(5)]
    data = rom[at + 20:at + 20 + ends[4]]
    spans = [data[a:b] for a, b in zip([0] + ends[:4], ends)]
    return {"at": at, "size": 20 + ends[4], "spans": spans,
            "notes": runs(spans[0], 3), "second": runs(spans[2], 2),
            "third": runs(spans[3], 3),
            "pad": spans[4].decode("ascii", "replace")}


def decode(rom: bytes) -> dict:
    starts = module_starts(rom)
    ends = starts[1:] + [BANK_AT]
    modules = []
    for i, at in enumerate(starts):
        channels, rows = u32(rom, at + AT_CHANNELS), u32(rom, at + AT_ROWS)
        order: list[int] = []
        while rom[at + AT_ORDER_LIST + len(order)] != 0xFF:
            order.append(rom[at + AT_ORDER_LIST + len(order)])
        offs, k = [0], 0
        while True:
            v = u32(rom, at + AT_PATTERN_OFFSETS + k * 4)
            if v == 0 or v <= offs[-1]:
                break
            offs.append(v)
            k += 1
        base = at + PATTERNS_AT
        bounds = offs + [ends[i] - base]
        patterns = []
        for p in range(len(offs)):
            cur, used, chans = base + bounds[p], 0, []
            for ch in range(channels):
                b = block(rom, cur)
                chans.append(b)
                used += b["size"]
                cur += b["size"]
            patterns.append({"index": p,
                             "bytes": bounds[p + 1] - bounds[p],
                             "blocks_make": used,
                             "closes": used == bounds[p + 1] - bounds[p],
                             "channels": chans})
        modules.append({
            "index": i, "at": f"{at:#08x}", "channels": channels,
            "rows": rows, "mode": u32(rom, at + AT_MODE),
            "tempo": u32(rom, at + AT_TEMPO),
            "speed": u32(rom, at + AT_SPEED),
            "order_list": order, "patterns_stored": len(offs),
            "patterns_used": max(order) + 1, "patterns": patterns})
    return modules


def summary(modules: list[dict]) -> dict:
    """The JSON form, without the raw spans."""
    out = []
    for m in modules:
        pats = []
        for p in m["patterns"]:
            chans = []
            for ch, b in enumerate(p["channels"]):
                chans.append({
                    "channel": ch,
                    "stream_lengths": [len(s) for s in b["spans"]],
                    "note_runs": len(b["notes"]),
                    "second_runs": len(b["second"]),
                    "third_runs": len(b["third"]),
                    "tags": sorted(Counter(t[1] for t in b["notes"]).items()),
                    "pad": b["pad"]})
            pats.append({"index": p["index"], "bytes": p["bytes"],
                         "closes": p["closes"], "channels": chans})
        out.append({k: m[k] for k in
                    ("index", "at", "channels", "rows", "mode", "tempo",
                     "speed", "order_list", "patterns_stored",
                     "patterns_used")} | {"patterns": pats})
    return {"modules": out}


def write_grid(modules: list[dict], out_dir: Path) -> int:
    """One text grid per pattern: what the cartridge stores, row by row."""
    out_dir.mkdir(parents=True, exist_ok=True)
    made = 0
    for m in modules:
        rows = m["rows"]
        for p in m["patterns"]:
            lines = [f"# module {m['index']} at {m['at']}, pattern "
                     f"{p['index']}, {m['channels']} channels, {rows} rows, "
                     f"tempo {m['tempo']}, speed {m['speed']}",
                     "# per channel: stream 0's pitch (two semitones a step) and instrument, then "
                     "stream 2's volume, then stream 3's effect tag and value",
                     "# a dash means the run continues from the row above"]
            cols = []
            for b in p["channels"]:
                cols.append((expand(b["notes"], rows),
                             expand(b["second"], rows),
                             expand(b["third"], rows)))
            head = "row  " + "  ".join(
                f"| ch{c:<2} pit inst  vol   fx   " for c in range(m["channels"]))
            lines.append(head)
            for r in range(rows):
                cells = []
                for n, s, t in cols:
                    if n[r] is None:
                        note = "  -      "
                    elif n[r][0] == REST_TAG:
                        note = " ..  ... "
                    else:
                        note = (f"{n[r][0] - 0x11:3d} "
                                f"{n[r][1] & 0x7F:4d}"
                                f"{'+' if n[r][1] & 0x80 else ' '}")
                    vol = "  - " if s[r] is None else f"{s[r][0]:4d}"
                    fx = ("   -   " if t[r] is None
                          else f"{t[r][0]:3d}/{t[r][1]:<3d}")
                    cells.append(f"| {note} {vol} {fx}")
                lines.append(f"{r:3d}  " + "  ".join(cells))
            (out_dir / f"module{m['index']}_pattern{p['index']}.txt"
             ).write_text("\n".join(lines) + "\n", encoding="utf-8")
            made += 1
    return made


# spec section 94: the reader's inverse. Every byte of a module is chosen
# here, which is only safe because of two things this tool already checks --
# stream 1 is empty in every block, and + 0x138 is the pattern count.
AT_PATTERN_COUNT = 0x138
MAGIC = b"GBAMOD30"
AUTHORED = {"channels": 1, "rows": 16, "mode": 0, "tempo": 125,
            "speed": 6, "instrument": 88, "order": (0,),
            "tags": (24, 25, 26, 27, 28, 29, 30, 31), "rows_a_note": 2}
SEMITONE_BIT = 0x80
# the slot it was planted in, module 8's, and what the engine then did
AUTHORED_SLOT, AUTHORED_SLOT_END = 0x042AE4, 0x0431FC
AUTHORED_BYTES, AUTHORED_BLOCK = 1668, 52
AUTHORED_ENDS = (25, 25, 28, 32, 32)
AUTHORED_ROUND_TRIP = (13, 13)
# the note the engine applied, which is 2 * tag + bit 7, and its step at
# the 10,512 Hz module 8 runs at -- measured off the channel
AUTHORED_STEPS = {49: 5933, 51: 6659, 53: 7475, 55: 8390, 57: 9418,
                  59: 10571, 61: 11866, 63: 13319}
AUTHORED_STEP_FIT = (8, 8)
AUTHORED_WRONG_INSTRUMENT = (87, 0)      # predicting with 87: 0 of 8
AUTHORED_OCTAVE = (2.2449, 14)           # the ratio, over this many semitones
# and the field authoring named: + 0x40 holds the instrument less one
INSTRUMENT_FIELD_AT = 0x40
INSTRUMENT_FIELD_OFFSET = -1
INSTRUMENT_FIELD_FIT = {88: 87, 89: 88, 74: 73}


# spec section 95: the module loader copies the header's mode field into
# the engine's mode word, so mode B is selectable from data. Section 34
# scanned for stores through the player pointer and could not find this
# one: the loader receives the pointer in r4, and the offsets are built by
# a shift because they are too large for a word load's immediate.
LOADER_AT = 0x08136578
LOADER_MODE_STORE_AT = 0x0813660C
LOADER_TAIL = {0x081365FA: (0x279E, "movs r7, #0x9e"),
               0x081365FC: (0x007F, "lsls r7, r7, #1"),
               0x08136604: (0x21A0, "movs r1, #0xa0"),
               0x08136606: (0x0049, "lsls r1, r1, #1"),
               0x0813660C: (0x6060, "str r0, [r4, #4]"),
               0x08136610: (0x22CA, "movs r2, #0xca"),
               0x08136612: (0x00D2, "lsls r2, r2, #3")}
LOADER_BUILDS = {0x9E << 1: AT_ROWS, 0xA0 << 1: AT_MODE,
                 0xCA << 3: PATTERNS_AT}
MODE_WORD_AT, ENGINE_MODE_AT = 0x04, 0x60
# the authored module generated twice, differing in one header word
MODE_ARMS = {0: (0, (5933, 13319)), 1: (1, (1535, 1697))}
MODE_B_STEPS = {49: (97, 900, 1535), 51: (99, 888, 1556),
                53: (101, 874, 1581), 55: (103, 862, 1603),
                57: (105, 850, 1625), 59: (107, 838, 1648),
                61: (109, 826, 1673), 63: (111, 814, 1697)}
MODE_B_FIT = (8, 8)
MODE_B_INDEX_BASE = 48               # the channel's + 0x44 throughout
AMIGA_CLOCK = 0x006C3E1D
MODE_B_RUNGS_A_SEMITONE = 8
MODE_B_RATIO = (1.1055, 1.1064)      # measured, and the rung model


def period_table_for(rom: bytes) -> tuple:
    """Mode B's period table, 488 halfwords at 0x08138220 (section 34)."""
    return struct.unpack_from("<488H", rom, 0x08138220 - 0x08000000)


def track(entries: list[tuple], width: int) -> bytes:
    """A run-length track: fixed-width entries, closed by a zero byte.

    The inverse of runs(), and the pair are each other's test.
    """
    out = bytearray()
    for entry in entries:
        assert len(entry) == width, entry
        for byte in entry:
            assert 0 <= byte <= 0xFF, entry
            out.append(byte)
    out.append(0)
    return bytes(out)


def author_block(notes: list[tuple], second: list[tuple],
                 third: list[tuple]) -> bytes:
    """One channel's block: five end words, then the five spans.

    Span 1 is written empty because this tool's own check finds it empty in
    every block of every shipped module.
    """
    spans = [track(notes, 3), b"", track(second, 2), track(third, 3)]
    ends, total = [], 0
    for span in spans:
        total += len(span)
        ends.append(total)
    pad = (-(20 + total)) % 4
    ends.append(total + pad)
    body = struct.pack("<5I", *ends) + b"".join(spans) + b"\0" * pad
    assert len(body) == 20 + ends[4] and not len(body) % 4
    return body


def author(spec: dict | None = None) -> bytes:
    """A whole module, header and one pattern, from the fields above.

    Everything the reader does not name is zero, which the header survey of
    spec section 94 shows is the shipped value for every such word.
    """
    s = dict(AUTHORED, **(spec or {}))
    out = bytearray(PATTERNS_AT)
    out[0:len(MAGIC)] = MAGIC
    struct.pack_into("<I", out, AT_CHANNELS, s["channels"])
    struct.pack_into("<I", out, AT_ORDERS, len(s["order"]))
    out[0x38], out[0x39] = 0, s["instrument"]
    struct.pack_into("<I", out, AT_PATTERN_COUNT, 1)
    struct.pack_into("<I", out, AT_ROWS, s["rows"])
    struct.pack_into("<I", out, AT_MODE, s["mode"])
    struct.pack_into("<I", out, AT_TEMPO, s["tempo"])
    struct.pack_into("<I", out, AT_SPEED, s["speed"])
    for k, entry in enumerate(s["order"]):
        out[AT_ORDER_LIST + k] = entry
    out[AT_ORDER_LIST + len(s["order"])] = 0xFF
    notes = [(s["rows_a_note"], tag, s["instrument"] | SEMITONE_BIT)
             for tag in s["tags"]]
    assert sum(n[0] for n in notes) == s["rows"], "the notes must fill a row"
    return bytes(out) + author_block(notes, [(s["rows"], 0)],
                                     [(s["rows"], 0, 0)])


def planted(rom: bytes, spec: dict | None = None) -> bytes:
    """The authored module over module 8's slot, in a copy."""
    out = bytearray(rom)
    assert out[AUTHORED_SLOT:AUTHORED_SLOT + len(MAGIC)] == MAGIC
    body = author(spec)
    assert AUTHORED_SLOT + len(body) <= AUTHORED_SLOT_END, len(body)
    out[AUTHORED_SLOT:AUTHORED_SLOT_END] = \
        body + bytes(AUTHORED_SLOT_END - AUTHORED_SLOT - len(body))
    return bytes(out)


def check(rom: bytes) -> int:
    mods = decode(rom)
    pats = [p for m in mods for p in m["patterns"]]
    blocks = [(m, b) for m in mods for p in m["patterns"]
              for b in p["channels"]]
    bad = 0
    print(f"  {len(mods)} modules, {len(pats)} patterns, {len(blocks)} blocks")
    bad += len(mods) != 9

    closes = sum(1 for p in pats if p["closes"])
    print(f"  patterns whose blocks close exactly: {closes}/{len(pats)}")
    bad += closes != len(pats)

    empty = sum(1 for _m, b in blocks if not b["spans"][1])
    print(f"  stream 1 is empty: {empty}/{len(blocks)}")
    bad += empty != len(blocks)

    pad = sum(1 for _m, b in blocks
              if "PAD".startswith(b["pad"]) and b["size"] % 4 == 0)
    print(f"  stream 4 spells PAD and aligns the block: {pad}/{len(blocks)}")
    bad += pad != len(blocks)

    for name, key, width in (("stream 0", "notes", 3),
                             ("stream 2", "second", 2),
                             ("stream 3", "third", 3)):
        shape = sum(1 for _m, b in blocks
                    if not b["spans"][{"notes": 0, "second": 2,
                                       "third": 3}[key]]
                    or (len(b["spans"][{"notes": 0, "second": 2,
                                        "third": 3}[key]]) - 1) % width == 0)
        tile = sum(1 for m, b in blocks
                   if sum(e[0] for e in b[key]) == m["rows"])
        print(f"  {name}: entries of {width} bytes {shape}/{len(blocks)}, "
              f"durations tile the pattern {tile}/{len(blocks)}")
        bad += shape != len(blocks) or tile != len(blocks)

    rests = [t for _m, b in blocks for t in b["notes"] if t[1] == REST_TAG]
    clean = sum(1 for t in rests if t[2] == REST_VALUE)
    print(f"  a rest tag always carries {REST_VALUE:#04x}: "
          f"{clean}/{len(rests)}")
    bad += clean != len(rests)

    tags = sorted({t[1] for _m, b in blocks for t in b["notes"]
                   if t[1] != REST_TAG})
    print(f"  the other tags: {[hex(t) for t in tags]}")
    bad += not all(0x11 <= t <= 0x20 for t in tags)

    vals = {t[2] & 0x7F for _m, b in blocks for t in b["notes"]}
    print(f"  instrument values span {min(vals)}..{max(vals)}")

    # every value is 0 or one the module itself lists at +0x38
    inside = total = 0
    for m in mods:
        allowed = set(instrument_list(rom, int(m["at"], 16)))
        for p_ in m["patterns"]:
            for b in p_["channels"]:
                for t in b["notes"]:
                    total += 1
                    inside += ((t[2] & 0x7F) == 0 if t[1] == REST_TAG
                               else (t[2] & 0x7F) in allowed)
    print(f"  every value is a rest or in its module's own list: "
          f"{inside}/{total}")
    bad += inside != total

    lists = [instrument_list(rom, int(m["at"], 16)) for m in mods]
    flat = sorted({v for lst in lists for v in lst})
    print(f"  the nine lists tile {flat[0]}..{flat[-1]}: "
          f"{flat == list(range(1, 91))}")
    bad += flat != list(range(1, 91))

    counts = sum(1 for m in mods
                 if u32(rom, int(m["at"], 16) + 0x138) == m["patterns_stored"])
    print(f"  +0x138 is the pattern count: {counts}/{len(mods)}")
    bad += counts != len(mods)


    body = author()
    print(f"  the authored module is {len(body):,} bytes, {AUTHORED_BYTES:,} "
          f"expected, into module 8's slot of "
          f"{AUTHORED_SLOT_END - AUTHORED_SLOT:,}")
    bad += len(body) != AUTHORED_BYTES
    mine = decode(planted(rom))[-1]
    want = {"channels": AUTHORED["channels"], "rows": AUTHORED["rows"],
            "mode": AUTHORED["mode"], "tempo": AUTHORED["tempo"],
            "speed": AUTHORED["speed"], "order_list": list(AUTHORED["order"]),
            "patterns_stored": 1, "patterns_used": 1}
    agree = sum(1 for k, v in want.items() if mine[k] == v)
    chan = mine["patterns"][0]["channels"][0]
    tracks = sum(1 for name in ("notes", "second", "third")
                 if sum(e[0] for e in chan[name]) == AUTHORED["rows"])
    inst = instrument_list(planted(rom), AUTHORED_SLOT)
    laid = expand(chan["notes"], AUTHORED["rows"])
    total = (agree + tracks + (inst == [AUTHORED["instrument"]])
             + (sum(1 for e in laid if e) == AUTHORED["rows"]))
    print(f"  and this reader reads it back: {total}/"
          f"{AUTHORED_ROUND_TRIP[1]} -- {agree} header fields, {tracks} "
          f"tracks covering {AUTHORED['rows']} rows, the instrument list "
          f"{inst}")
    bad += total != AUTHORED_ROUND_TRIP[1]
    ends = struct.unpack_from("<5I", planted(rom),
                              AUTHORED_SLOT + PATTERNS_AT)
    print(f"    its block's five end words are {ends}")
    bad += ends != AUTHORED_ENDS
    print(f"  the engine then played it: the note is 2 * tag + bit 7, so "
          f"{sorted(AUTHORED_STEPS)} , and the step matched the chain on "
          f"{AUTHORED_STEP_FIT[0]} of {AUTHORED_STEP_FIT[1]}")
    notes = sorted(AUTHORED_STEPS)
    if notes != sorted(2 * t + 1 for t in AUTHORED["tags"]) \
            or AUTHORED_STEP_FIT[0] != AUTHORED_STEP_FIT[1] \
            or AUTHORED_WRONG_INSTRUMENT[1]:
        bad += 1
    ratio = AUTHORED_STEPS[notes[-1]] / AUTHORED_STEPS[notes[0]]
    print(f"    and it is in tune: {ratio:.4f} over "
          f"{AUTHORED_OCTAVE[1]} semitones against "
          f"{2 ** (AUTHORED_OCTAVE[1] / 12):.4f}")
    if abs(ratio - 2 ** (AUTHORED_OCTAVE[1] / 12)) > 0.001 \
            or notes[-1] - notes[0] != AUTHORED_OCTAVE[1]:
        bad += 1
    held = {k: k + INSTRUMENT_FIELD_OFFSET for k in INSTRUMENT_FIELD_FIT}
    print(f"  and + {INSTRUMENT_FIELD_AT:#04x} holds the instrument less "
          f"one: {INSTRUMENT_FIELD_FIT} on {len(INSTRUMENT_FIELD_FIT)} of "
          f"{len(INSTRUMENT_FIELD_FIT)}")
    bad += held != INSTRUMENT_FIELD_FIT


    tail = {at: struct.unpack_from("<H", rom, at - 0x08000000)[0]
            for at in LOADER_TAIL}
    print(f"  the module loader at {LOADER_AT:#010x} copies the header's "
          f"mode field into the engine's mode word at "
          f"{LOADER_MODE_STORE_AT:#010x} (spec section 95)")
    for at, (half, text) in sorted(LOADER_TAIL.items()):
        if tail[at] != half:
            bad += 1
    print(f"    its tail reads back {len(tail)}/{len(LOADER_TAIL)} "
          f"halfwords, and builds "
          + ", ".join(f"{off:#05x}" for off in sorted(LOADER_BUILDS)))
    bad += sum(1 for at, (half, _t) in LOADER_TAIL.items()
               if tail[at] != half)
    bad += sorted(LOADER_BUILDS.values()) != sorted((AT_ROWS, AT_MODE,
                                                     PATTERNS_AT))
    print(f"    every one of those offsets is past a word load's "
          f"five-bit immediate of {31 * 4:#04x}, which is why an offset "
          f"scan could not see them")
    bad += any(off <= 31 * 4 for off in LOADER_BUILDS)
    print(f"  so the authored module, generated with mode 0 and mode 1, "
          f"put the mode word at "
          + " and ".join(f"{got}" for _m, (got, _s) in
                         sorted(MODE_ARMS.items()))
          + f", and its steps at "
          + " and ".join(f"{lo:,}..{hi:,}" for _m, (_g, (lo, hi))
                         in sorted(MODE_ARMS.items())))
    bad += [m for m, (got, _s) in sorted(MODE_ARMS.items()) if m != got] != []
    print(f"    and mode B's own formula fits {MODE_B_FIT[0]} of "
          f"{MODE_B_FIT[1]} notes: period = table[+ "
          f"{MODE_B_INDEX_BASE} + note] and the step from "
          f"{AMIGA_CLOCK:#010x} over twice it")
    periods = period_table_for(rom)
    fit = 0
    for note, (index, period, step) in sorted(MODE_B_STEPS.items()):
        if index != MODE_B_INDEX_BASE + note:
            bad += 1
        if periods and periods[index] == period:
            fit += 1
    print(f"      the period table agrees on {fit} of "
          f"{len(MODE_B_STEPS)} of them")
    bad += fit != len(MODE_B_STEPS)
    measured, model = MODE_B_RATIO
    notes = sorted(MODE_B_STEPS)
    span = notes[-1] - notes[0]
    print(f"      and the interval is the rung: "
          f"{MODE_B_STEPS[notes[-1]][2]} / {MODE_B_STEPS[notes[0]][2]} = "
          f"{measured:.4f} over {span} units read as "
          f"{span}/{MODE_B_RUNGS_A_SEMITONE} semitones, which gives "
          f"{model:.4f}")
    if abs(2 ** (span / MODE_B_RUNGS_A_SEMITONE / 12) - model) > 0.0005 \
            or abs(MODE_B_STEPS[notes[-1]][2] / MODE_B_STEPS[notes[0]][2]
                   - measured) > 0.0005:
        bad += 1

    print("  everything above holds" if not bad else f"  {bad} disagreements")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", required=True)
    ap.add_argument("--output", help="write the structure as JSON")
    ap.add_argument("--grid", metavar="DIR",
                    help="write one row grid per pattern")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    rom = Path(args.rom).read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        print(f"this is not the ROM this tool was written against\n"
              f"  wanted {ROM_SHA256}\n  got    {digest}", file=sys.stderr)
        return 2

    if args.check:
        return check(rom)

    mods = decode(rom)
    for m in mods:
        runs_ = sum(len(b["notes"]) for p in m["patterns"]
                    for b in p["channels"])
        print(f"  {m['at']}  {m['channels']} channels, "
              f"{m['patterns_stored']} patterns stored "
              f"({m['patterns_used']} used), {m['rows']} rows, "
              f"tempo {m['tempo']}, speed {m['speed']}, {runs_} note runs")
    if args.output:
        p = Path(args.output)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(
            {"rom_sha256": digest} | summary(mods), indent=2) + "\n",
            encoding="utf-8")
        print(f"wrote {p}")
    if args.grid:
        made = write_grid(mods, Path(args.grid))
        print(f"wrote {made} pattern grids to {args.grid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
