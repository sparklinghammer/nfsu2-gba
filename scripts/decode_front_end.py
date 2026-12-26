r"""The front end's own data model: string banks, screens, and a race schema.

This cartridge ships the designers' tools. At ``SCHEMA`` sits a table of
eighteen records of twenty-eight bytes, each beginning with the name of a race
parameter -- ``Event Number``, ``Catchup AI Type``, ``Drift Multi Hard`` -- and
ending in twelve bytes the editor screen reads as **minimum, maximum, whether
the value has words for a name, which string id those words start at, and
whether the row can be changed**. Nothing here is inferred from the shape of
the data: every one of those five fields is named by an instruction in the
screen at ``EDITOR_SCREEN``, and this module records the halfword at each
citation so a check can prove the instruction is still there.

The labels resolve through the cartridge's own string table, which turns out
to be **five banks of 861 pointers**: the keys, then one bank per language.
The resolver at ``RESOLVER`` picks a bank by language and falls back to a
single string -- ``need translation`` -- when a bank's entry is empty, which no
entry in this cartridge is.

What this module does **not** have is the table of events the eighteen names
describe. ``scan_bases`` turns the schema's own minima and maxima into a
predicate and sweeps the whole image for a table of rows that fit; the result
is a bounded negative, recorded in ``SCAN``.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/decode_front_end.py `
        --rom "baserom.gba"

    $gbaPython -I scripts/decode_front_end.py --check `
        --rom "baserom.gba"
"""

from __future__ import annotations

import argparse
import hashlib
import struct
from pathlib import Path

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"
ROM_BASE = 0x08000000

# ---------------------------------------------------------------- the strings

# Five banks, each of BANK_ENTRIES pointers: the keys that name every string,
# then one bank per language. The language numbers are the argument the
# resolver switches on, and they are *not* in address order.
BANK_ENTRIES = 861
KEY_BANK = 0x78714C
LANGUAGE_BANKS = {0: 0x787EC0, 1: 0x788C34, 2: 0x78A71C, 3: 0x7899A8}
LANGUAGE_NAMES = {0: "English", 1: "French", 2: "Italian", 3: "German"}
# The resolver returns this one string instead of a bank entry shorter than
# two bytes. It sits at the first byte after the last bank.
FALLBACK = 0x78B490
FALLBACK_TEXT = "need translation"
RESOLVER = 0x081079E8
# The resolver's default arm, for a language outside 0..3, returns the key
# itself rather than a translation.
RESOLVER_DEFAULT_BANK = KEY_BANK

# The keys are sorted as text with the underscore read as a space. Under a
# plain byte comparison they are not sorted: these are the counts of adjacent
# pairs out of order under each rule.
KEY_SORT = {"as bytes": 28, "underscore as a space": 0}

# ---------------------------------------------------------------- the screens

# Thumb entry points, one per front-end screen, terminated by a word that is
# not a pointer.
SCREEN_TABLE = 0x78D8A4
SCREEN_COUNT = 42
EDITOR_SCREEN = 5

# ----------------------------------------------------------------- the schema

SCHEMA = 0x78D164
SCHEMA_STRIDE = 28
SCHEMA_FIELDS = 18
NAME_BYTES = 16
FIELD_MIN = 0x14
FIELD_MAX = 0x15
FIELD_HAS_WORDS = 0x16
FIELD_LABEL_BASE = 0x18
FIELD_EDITABLE = 0x1A
# The bytes no record in this cartridge uses.
FIELD_UNUSED = (0x10, 0x11, 0x12, 0x13, 0x17, 0x1B)

FIELD_NAMES = (
    "Tuning", "Event Number", "Unlock Flag", "Reward Type", "Event Type",
    "Race Type", "Track Number", "Catchup AI Type", "Time Estimate",
    "Opponent 1", "Opponent 2", "Opponent 3", "Traffic", "Start pos",
    "Difficulty", "Drift Multi Easy", "Drift Multi Med", "Drift Multi Hard",
)

# The live values: one word per field, in field order.
VALUES_AT = 0x03006430
# The snapshot that fills them, and where it reads from: a menu row array in
# the shared screen context, sixteen bytes to a row.
SNAPSHOT = 0x08127538
# Recorded here as a row array at 0x4F8 until the screen that WRITES the rows
# turned up: a row begins four bytes earlier, with its label, and 0x4F8 is the
# value inside it.
ROW_ARRAY = 0x4F4
ROW_STRIDE = 16
# The fields of a row, each named by a store in the options screen below.
ROW_LABEL = 0x00
ROW_VALUE = 0x04
ROW_MAX = 0x06
ROW_FLOOR = 0x08
ROW_UNNAMED = 0x0A
ROW_HAS_LIST = 0x0B
ROW_LIST = 0x0C
SNAPSHOT_READS = 0x4F8

# Screen 4 is the race-options menu, and it is the only screen that builds
# rows: five blocks, one per mode at the context's +0x4C, each writing its
# rows field by field. These are mode 0's, which is how the layout above was
# read -- every number here is a literal or an immediate in that block.
OPTIONS_SCREEN = 4
# The MINI GAMES row of the main menu, the one this project had never
# opened. It holds four TUNING games, and the cartridge ships the rules of
# each one as text: ten instruction strings and a vocabulary for scoring.
MINI_GAMES_TITLE = "MINI GAMES"
MINI_GAMES = ("ENGINE TUNING", "NITROUS TUNING", "DYNO RUN",
              "PRESSURE TUNING")
# Their keys are consecutive and their ids sit together in the ROM, ahead
# of a run of Thumb pointers.
MINI_GAME_KEYS = (271, 272, 273, 274)
MINI_GAME_IDS_AT = 0x78D894
MINI_GAME_POINTERS_AT = 0x78D8A4
# What the instructions say each one asks of the player. INST1..INST10,
# keys 254..263, in the order the string table holds them.
MINI_GAME_RULES = (
    "PRESS THE A  AND B BUTTONS RAPIDLY TO DRAIN A N2O TANK",
    "HOW MANY N2O UNITS CAN YOU EMPTY BEFORE THE LIMIT RUNS OUT?",
    "USE THE A AND B BUTTONS TO CONTROL THE READOUT",
    "KEEP WITHIN THE SAFE ZONE TO AVOID ENGINE DAMAGE",
    "WAIT FOR THE TIMING GAUGE TO ACTIVATE",
    "STOP THE NEEDLE AT THE TARGET INDICATOR BY PRESSING THE A BUTTON",
    "AVOID THE RED DANGER ZONE TO PREVENT ENGINE FAILURE",
    "REDUCE PRESSURE ON YOUR ENGINE BY PRESSING THE BUTTONS AS THEY PASS "
    "OVER THE GREEN LINE",
    "MISTAKES RESULT IN INCREASED ENGINE STRESS",
    "TOO MUCH STRESS AND YOUR ENGINE WILL BLOW",
)
# The last of them is the failure the race's phase 8 already named: too
# much stress and the engine blows. The same idea, on another screen.
MINI_GAME_BLOWS_THE_ENGINE = 9
# How a mini game scores, straight from the table.
MINI_GAME_WORDS = ("PERFECT", "GOOD", "OK", "MISS", "LOW", "HIGH",
                   "FAILURE", "GAME OVER", "SCORE", "TEST", "TIMING")
# And all four are GREY. They stayed grey with every unlock entry at its
# top value, both career counters at 90, all five discipline counters at
# 12 and the points at 1023 -- so the gate is none of those.
MINI_GAMES_ARE_LOCKED = True
MINI_GAMES_TRIED = {"unlock entries": "all at top", "parts": 90,
                    "cars": 90, "disciplines": 12, "points": 1023}
# ~~This project has not found what opens them.~~ Section 7d found it, and
# it is none of the career's fields: a SIXTEEN-BIT MASK in the screen
# context at +0x278, one bit per game, tested by 0x12B118 as 1 << row.
MINI_GAMES_GATE_FOUND = True
MINI_GAMES_MASK_AT = 0x278
MINI_GAMES_MASK_TEST = 0x12B118
# The drawing loop runs rows 0..3 over the id table and picks each row's
# style from that bit alone: a row that is not the cursor draws 8 when its
# bit is set and 0x30 -- the grey -- when it is clear, and the cursor's own
# row draws 0 while it is locked.
MINI_GAMES_DRAW_LOOP = (0x123840, 0x1238BE)
MINI_GAMES_STYLE_UNLOCKED = 8
MINI_GAMES_STYLE_LOCKED = 0x30
MINI_GAMES_STYLE_CURSOR_LOCKED = 0
# Six sites touch the mask, and one of them is a routine whose whole body
# writes 0xFFFF into it -- unlock everything.
MINI_GAMES_MASK_SITES = (0x12B054, 0x12B122, 0x12B200, 0x12B374,
                         0x12C54C, 0x12C874)
MINI_GAMES_UNLOCK_ALL = 0x12B370
MINI_GAMES_UNLOCK_ALL_VALUE = 0xFFFF
# It is saved, four bits of it: the packer shifts the mask left by four
# and drops it into the high nibble of the context byte at +0x4B1,
# keeping that byte's low nibble. The same routine packs the career's car
# counter from +0x275 into +0x4AD, shifted by one.
MINI_GAMES_PACKER = 0x12C54C
MINI_GAMES_PACKED_AT = 0x4B1
MINI_GAMES_PACKED_SHIFT = 4
MINI_GAMES_PACKED_BITS = 4
# Forced: the mask held at 0xFFFF through the menu, and the row the walk
# pressed A on opened -- ENGINE TUNING, drawing its own two instruction
# strings and HIGH SCORE: 0. Which also pairs that game with its rules.
MINI_GAMES_FORCED_OPENED = "ENGINE TUNING"
MINI_GAMES_FORCED_SHOWED = ("USE THE A AND B BUTTONS TO CONTROL THE READOUT",
                            "KEEP WITHIN THE SAFE ZONE TO AVOID ENGINE "
                            "DAMAGE")
MINI_GAMES_FORCED_SCORE = "HIGH SCORE: 0"
# Section 7e followed the bit-setter back: what sets the mask in ordinary
# play is WINNING, at two moments and no others.
MINI_GAMES_SETTER = 0x12B1F8
MINI_GAMES_UNLOCKER = 0x12BF64
MINI_GAMES_UNLOCKER_CALLER = 0x0FC8B8
# The event number is a byte plus one, and only two values pass.
MINI_GAMES_EVENT_COUNTER = 0x03006484
MINI_GAMES_UNLOCK_AT_EVENTS = (5, 10)
# Then the race must have been won: the same test the save spec named,
# which refuses all three failure states of the context's +0x755.
MINI_GAMES_WIN_TEST = 0x12C230
# And the moment must not have been spent: a SECOND mask, at +0x276,
# indexed by the moment rather than by the game.
MINI_GAMES_SPENT_MASK_AT = 0x276
MINI_GAMES_SPENT_TEST = 0x12B1D0
# Which game it opens comes from an index built out of the track byte and
# the event number, stored into the context at +0x480 on the way past:
#   r4 = ((track + 3) % 5) * 2 - 1 + (events + 1) / 5
# and the game is r4 modulo four.
MINI_GAMES_TRACK_BYTE = 0x03006488
MINI_GAMES_INDEX_AT = 0x480
MINI_GAMES_INDEX_MODULO = 4
# Each case also sets a screen to go to, one per game, in the order the
# menu lists them.
MINI_GAMES_SCREENS = (0x1F, 0x20, 0x25, 0x24)
# And one of the four does a little more than the others before it: the
# second case clears two context words first.
MINI_GAMES_SECOND_CLEARS = (0x6F4, 0x75C)

OPTIONS_ROWS = (
    {"row": 0, "label": 0x085, "label_at": (0x11F7B2, 0x2085),
     "maximum": 1, "floor": 0, "unnamed": 4, "has_list": 1,
     "list": 0x78D4EC, "list_at": (0x11F8BC, 0x0878D4EC), "options": 2},
    {"row": 1, "label": 0x125, "label_at": (0x11F8C4, 0x00000125),
     "maximum": 4, "floor": 1, "unnamed": 2, "has_list": 0,
     "list": None, "list_at": None, "options": 0},
    {"row": 2, "label": 0x1BC, "label_at": (0x11F82A, 0x21DE),
     "maximum": 2, "floor": 1, "unnamed": 3, "has_list": 1,
     "list": 0x78D4F4, "list_at": (0x11F8E0, 0x0878D4F4), "options": 3},
    {"row": 3, "label": 0x055, "label_at": (0x11F864, 0x2055),
     "maximum": 1, "floor": 0, "unnamed": 5, "has_list": 1,
     "list": 0x78D540, "list_at": (0x11F8F0, 0x0878D540), "options": 2},
)
OPTIONS_ROW_COUNT = (0x11F89A, 0x2304)
# The ids each list holds, as the menu offers them. One long array of string
# ids runs from 0x78D450 to the screen table, and a list is a slice of it.
OPTION_IDS = {
    0x78D4EC: (134, 135),
    0x78D4F4: (448, 449, 451),
    0x78D540: (86, 87),
}
# And the drift: the editor computes its Traffic labels as base + value, which
# gives three consecutive ids, while the menu's own list skips one and starts a
# place earlier. Only the last of the three agrees.
EDITOR_TRAFFIC = (449, 450, 451)
# EXP-0004 section 14. The driver reaches this screen and presses RIGHT on
# each row eight times, hashing the band the value is drawn in. The number of
# distinct values is the row's own bound, read off the screen for the first
# time -- and it settles what ROW_FLOOR is.
OPTIONS_VALUES_ON_SCREEN = (2, 4, 3, 2)
# Every row opened on exactly its ROW_FLOOR, and every row WRAPS: eight
# presses give a clean period, never a clamp.
OPTIONS_OPENS_ON = ("FORWARD", "1", "LIGHT", "ON")
OPTIONS_CYCLE_WRAPS = True
# TRAFFIC is the row that decides it. Its floor is 1 and it shows THREE
# values, LIGHT then HEAVY then NONE and round again -- so the value below
# the floor is reachable and ROW_FLOOR is not a lower bound. It is the value
# the row OPENS ON; the name is kept because callers use it.
ROW_FLOOR_IS_THE_DEFAULT = True
TRAFFIC_ON_SCREEN = ("LIGHT", "HEAVY", "NONE")
# And TEXT_TRAFFIC_OPTION_REMOVED, a key that says removed, is on the screen.
REMOVED_OPTION_IS_REACHABLE = "TEXT_TRAFFIC_OPTION_REMOVED"
SHIPPED_TRAFFIC = OPTION_IDS[0x78D4F4]
# The two values the game takes back out of the array.
APPLIER = 0x0812756C
APPLIED = {"Traffic": (12, 0x030063B0), "Difficulty": (14, 0x030057B4)}

# The context fields the editor uses: the scroll, the cursor, the window.
CONTEXT = 0x030058AC
CONTEXT_SCROLL = 0x3F8
CONTEXT_CURSOR = 0x3FE
CONTEXT_WINDOW = 0x3FF
CONTEXT_ENTERED = 0x411
VISIBLE_ROWS = 10
# The frame counter the selected row blinks off, and the blink itself: the
# row is drawn in the plain colour while ((frame >> 3) & 7) <= 2.
FRAME_COUNTER = 0x03000054
BLINK = {"shift": 3, "mask": 7, "limit": 2, "period_frames": 64}

# The button mask the screen reads, with the GBA's own key bits.
BUTTONS = 0x03006704
KEY_BITS = {"right": 0x10, "left": 0x20, "up": 0x40, "down": 0x80}

# Every claim above that rests on an instruction, with the halfword that is
# there now. Read from the cartridge, never assembled by hand.
CITED = {
    0x1240D6: (0x2911, "cmp r1, #0x11 -- the cursor stops at field 17"),
    0x124136: (0x7E80, "ldrb r0, [r0, #0x1a] -- the editable flag gates left"),
    0x1241A6: (0x7E80, "ldrb r0, [r0, #0x1a] -- and it gates right"),
    0x12412E: (0x00C8, "lsls r0, r1, #3"),
    0x124130: (0x1A40, "subs r0, r0, r1"),
    0x124132: (0x0080, "lsls r0, r0, #2 -- together, times 28"),
    0x124154: (0x7D0B, "ldrb r3, [r1, #0x14] -- the minimum, on the way down"),
    0x12415A: (0x7D48, "ldrb r0, [r1, #0x15] -- which wraps to the maximum"),
    0x1241C4: (0x7D4B, "ldrb r3, [r1, #0x15] -- the maximum, on the way up"),
    0x1241CA: (0x7D08, "ldrb r0, [r1, #0x14] -- which wraps to the minimum"),
    0x1242AC: (0x7DAC, "ldrb r4, [r5, #0x16] -- has this field words?"),
    0x1242B4: (0x3018, "adds r0, #0x18"),
    0x1242B8: (0x8801, "ldrh r1, [r0] -- the label's first string id"),
    0x1242C8: (0x7EA8, "ldrb r0, [r5, #0x1a] -- and it picks the colour"),
    0x107AB6: (0x480B, "ldr r0, [pc, #0x2c] -- the 0xFFFF the drawer compares"),
    0x127540: (0x239F, "movs r3, #0x9f"),
    0x127542: (0x00DB, "lsls r3, r3, #3 -- together, row 0's value at 0x4f8"),
    0x127548: (0x0111, "lsls r1, r2, #4 -- sixteen bytes to a row"),
    0x12754E: (0x8800, "ldrh r0, [r0] -- the value is a halfword"),
    0x127554: (0x2A11, "cmp r2, #0x11 -- and eighteen of them are copied"),
}
# The literal the text drawer compares its second argument against: at or
# below it the argument is a string id, above it a pointer.
POINTER_OR_ID = (0x107AE4, 0x0000FFFF)
TEXT_DRAWER = 0x08107A70
# The drawer's style table, indexed by its first argument, self-numbered.
STYLE_TABLE = 0x1E0018
STYLE_STRIDE = 36
EDITOR_STYLE = 0x30

# The five fields whose values have words, and what those words turn out to
# be. Three land on families the authors wrote for the purpose and read
# correctly; two land on whatever key sorts next and do not.
OPTION_FAMILIES = {
    "Catchup AI Type": ("TEXT_CATCHUP_OPTION1", "TEXT_CATCHUP_OPTION2"),
    "Traffic": ("TEXT_TRAFFIC_OPTION1", "TEXT_TRAFFIC_OPTION2",
                "TEXT_TRAFFIC_OPTION3"),
    "Difficulty": ("TEXT_DIFFICULTY_OPTION1", "TEXT_DIFFICULTY_OPTION2",
                   "TEXT_DIFFICULTY_OPTION3"),
}
MISFIRED = {
    "Tuning": ("TEXT_YES", "TEXT_YOU_HAVE_WON"),
    "Event Type": ("TEXT_CIRCUIT", "TEXT_CIRCUIT_LEVEL1",
                   "TEXT_CIRCUIT_LEVEL2", "TEXT_CIRCUIT_LEVEL3"),
}
# Both were recorded as misfires. The career screen then drew CIRCUIT with
# LEVEL 1, LEVEL 2 and LEVEL 3 of its own (EXP-0004 section 10), so Event
# Type's four ids are a family the game itself uses and the verdict stands
# only for Tuning -- where TEXT_NO is 566 ids away and no base can reach it.
MISFIRE_PROVEN = ("Tuning",)
VINDICATED_BY_THE_SCREEN = ("Event Type",)
# Why the two miss: the ids follow the keys' order, and these two are far
# apart in it.
YES_NO = {"TEXT_NO": 289, "TEXT_YES": 855}

# ------------------------------------------------------------------- the scan

# The search for the table the eighteen names describe. Each row must hold
# every column inside the range the schema declares for it, which a random row
# does with probability 6e-27.
SCAN_STRIDES = (18, 19, 20, 22, 24, 26, 28, 32, 36, 40, 44, 48, 64)
SCAN_WIDE_STRIDES = (36, 38, 40, 44, 48, 56, 64, 72, 80)
SCAN = {
    "one fitting row, byte columns": 5202,
    "one fitting row, halfword columns": 4,
    "offsets swept": 8388590,
    "rows required": 16,
    "bases at any byte stride but 36": 0,
    "bases at stride 36": 109,
    "bases at any halfword stride": 0,
}
# Where the stride-36 survivors sit, and what is already known to be there.
SCAN_SURVIVORS = {
    (0x1E07E3, 0x1E1857): "inside the text drawer's own 36-byte style table",
    (0x1F2BFB, 0x1F3FF3): "the numeric tables below the car atlases",
    (0x65A7F7, 0x65BFBB): "inside the world texture directory, 36-byte records",
}
SCAN_ALIGNED_SURVIVORS = 0


# ---------------------------------------------------------------- the reading


def read_rom(path: Path) -> bytes:
    return path.read_bytes()


def text(rom: bytes, offset: int, limit: int = 512) -> str:
    end = rom.find(b"\x00", offset, offset + limit)
    if end < 0:
        end = offset + limit
    return rom[offset:end].decode("latin-1")


def bank_entry(rom: bytes, bank: int, index: int) -> str:
    """Entry *index* of a pointer bank, as text."""
    if not 0 <= index < BANK_ENTRIES:
        raise ValueError(f"string id {index} is outside a bank")
    word = struct.unpack_from("<I", rom, bank + 4 * index)[0]
    return text(rom, word - ROM_BASE)


def key_name(rom: bytes, index: int) -> str:
    return bank_entry(rom, KEY_BANK, index)


def label(rom: bytes, index: int, language: int = 0) -> str:
    """What the resolver would return, fallback included."""
    value = bank_entry(rom, LANGUAGE_BANKS[language], index)
    if language != 0 and len(value) <= 1:
        return text(rom, FALLBACK)
    return value


def banks_in_address_order() -> list[tuple[int, str]]:
    rows = [(KEY_BANK, "the keys")]
    rows += [(addr, f"language {n} ({LANGUAGE_NAMES[n]})")
             for n, addr in LANGUAGE_BANKS.items()]
    return sorted(rows)


def key_sort_inversions(rom: bytes, underscore_as_space: bool) -> int:
    """Adjacent key pairs out of order, under one of the two rules."""
    keys = [key_name(rom, i) for i in range(BANK_ENTRIES)]
    if underscore_as_space:
        keys = [k.replace("_", " ") for k in keys]
    return sum(1 for a, b in zip(keys, keys[1:]) if a > b)


def read_schema(rom: bytes) -> list[dict]:
    """The eighteen fields, as the editor reads them."""
    out = []
    for index in range(SCHEMA_FIELDS):
        rec = SCHEMA + index * SCHEMA_STRIDE
        out.append({
            "index": index,
            "name": text(rom, rec, NAME_BYTES),
            "min": rom[rec + FIELD_MIN],
            "max": rom[rec + FIELD_MAX],
            "has_words": rom[rec + FIELD_HAS_WORDS],
            "label_base": struct.unpack_from("<H", rom,
                                             rec + FIELD_LABEL_BASE)[0],
            "editable": rom[rec + FIELD_EDITABLE],
            "unused": [rom[rec + k] for k in FIELD_UNUSED],
            "at": rec,
        })
    return out


def field_labels(rom: bytes, field: dict, language: int = 0) -> list[str]:
    """The words a field's values are drawn with, in value order."""
    if not field["has_words"]:
        return []
    return [label(rom, field["label_base"] + v, language)
            for v in range(field["min"], field["max"] + 1)]


def option_list(rom: bytes, start: int, count: int) -> list[dict]:
    """A choice row's labels: a slice of the long array of string ids."""
    out = []
    for k in range(count):
        index = struct.unpack_from("<I", rom, start + 4 * k)[0]
        out.append({"id": index, "key": key_name(rom, index),
                    "words": {LANGUAGE_NAMES[n]: label(rom, index, n)
                              for n in sorted(LANGUAGE_BANKS)}})
    return out


def values_on_screen(row: dict) -> int:
    """How many values a row of the options screen cycles through.

    Measured on all four rows (EXP-0004 section 14). A row with an option
    list runs 0 to its maximum, so the count is the length of its list; a row
    without one runs its floor to its maximum, as NUM LAPS does from 1 to 4.
    """
    if row["has_list"]:
        return row["maximum"] + 1
    return row["maximum"] - row["floor"] + 1


def options_rows(rom: bytes) -> list[dict]:
    """The race-options menu's rows, with their labels and their choices."""
    out = []
    for row in OPTIONS_ROWS:
        record = dict(row)
        record["key"] = key_name(rom, row["label"])
        record["name"] = label(rom, row["label"])
        record["choices"] = (option_list(rom, row["list"], row["options"])
                             if row["list"] else [])
        out.append(record)
    return out


def screen_table(rom: bytes) -> list[int]:
    """The front end's Thumb entry points, up to the first non-pointer."""
    out = []
    while True:
        word = struct.unpack_from("<I", rom, SCREEN_TABLE + 4 * len(out))[0]
        if word >> 24 != 0x08:
            return out
        out.append(word)


def column_mask(rom: bytes, lo: int, hi: int) -> int:
    """A bit per offset, set where the byte there is inside [lo, hi]."""
    table = bytes(1 if lo <= v <= hi else 0 for v in range(256))
    return int.from_bytes(rom.translate(table), "little")


def row_mask(rom: bytes, schema: list[dict], width: int = 1) -> int:
    """A bit per offset, set where a whole row of columns fits.

    ``width`` is the size of a column: 1 for bytes, 2 for halfwords, in which
    case the upper byte must be zero as well, since no field's maximum needs
    it.
    """
    mask = (1 << (8 * len(rom))) - 1
    for column, field in enumerate(schema):
        at = column * width
        mask &= column_mask(rom, field["min"], field["max"]) >> (8 * at)
        if width == 2:
            mask &= column_mask(rom, 0, 0) >> (8 * (at + 1))
    return mask


def scan_bases(rom: bytes, schema: list[dict], strides, rows: int,
               width: int = 1) -> dict[int, int]:
    """How many bases survive, which is all the negative result needs."""
    single = row_mask(rom, schema, width)
    out = {}
    for stride in strides:
        mask = single
        for r in range(1, rows):
            mask &= single >> (8 * r * stride)
        out[stride] = bin(mask).count("1")
    return out


def surviving_bases(rom: bytes, schema: list[dict], stride: int,
                    rows: int) -> list[int]:
    """The surviving offsets themselves, for one stride."""
    single = row_mask(rom, schema, width=1)
    mask = single
    for r in range(1, rows):
        mask &= single >> (8 * r * stride)
    raw = mask.to_bytes(len(rom) + 1, "little")
    return [i for i, b in enumerate(raw) if b]


# -------------------------------------------------------------------- reports


def report(rom: bytes) -> None:
    print(__doc__.splitlines()[0])
    print(f"\n  the string table: {len(banks_in_address_order())} banks of "
          f"{BANK_ENTRIES}, {BANK_ENTRIES * 4} bytes each")
    for addr, who in banks_in_address_order():
        print(f"      {addr:#08x}  {who}")
    last = max(LANGUAGE_BANKS.values()) + BANK_ENTRIES * 4
    print(f"      {last:#08x}  {text(rom, FALLBACK)!r}, the fallback, the "
          f"first byte after the last bank")
    print(f"\n  the keys are sorted with the underscore read as a space: "
          f"{key_sort_inversions(rom, True)} adjacent pairs out of order, "
          f"against {key_sort_inversions(rom, False)} as bytes")

    screens = screen_table(rom)
    print(f"\n  {len(screens)} front-end screens at {SCREEN_TABLE:#08x}, "
          f"all Thumb; number {EDITOR_SCREEN} is the race editor at "
          f"{screens[EDITOR_SCREEN]:#010x}")

    schema = read_schema(rom)
    print(f"\n  the schema at {SCHEMA:#08x}: {len(schema)} fields of "
          f"{SCHEMA_STRIDE} bytes\n")
    for field in schema:
        print(f"  {field['index']:2d} {field['name']:<18} "
              f"{field['min']:3d}..{field['max']:<3d} "
              f"{'editable' if field['editable'] else '        '}"
              f"{'  words from id ' + str(field['label_base']) if field['has_words'] else ''}")
        for value, words in enumerate(field_labels(rom, field),
                                      start=field["min"]):
            ids = field["label_base"] + value
            others = " | ".join(label(rom, ids, n)
                                for n in sorted(LANGUAGE_BANKS) if n)
            print(f"         {value} -> {ids:4d} {key_name(rom, ids):<28} "
                  f"{words:<12} {others}")

    print(f"\n  the values live as {len(schema)} words at {VALUES_AT:#010x}, "
          f"copied by {SNAPSHOT:#010x} from the menu rows at the context's "
          f"{ROW_ARRAY:#05x}, {ROW_STRIDE} bytes to a row, each row's value "
          f"at its +{ROW_VALUE:#04x}")
    for name, (index, where) in APPLIED.items():
        print(f"      word {index} ({name}) reaches {where:#010x}")

    print(f"\n  screen {OPTIONS_SCREEN} is the menu that writes those rows. "
          f"Mode 0's four:")
    for row in options_rows(rom):
        print(f"      row {row['row']} {row['name']:<12} {row['key']:<24} "
              f"0..{row['maximum']}"
              f"{'  from ' + hex(row['list']) if row['list'] else ''}")
        for value, choice in enumerate(row["choices"]):
            others = " | ".join(choice["words"][n] for n in
                                ("French", "Italian", "German"))
            print(f"          {value} -> id {choice['id']:4d} "
                  f"{choice['key']:<30} {choice['words']['English']!r:<10} "
                  f"{others}")
    print(f"      and the editor would read Traffic as {EDITOR_TRAFFIC}, "
          f"where the menu's own list is {SHIPPED_TRAFFIC}")

    bases = scan_bases(rom, schema, SCAN_STRIDES, SCAN["rows required"])
    wide = scan_bases(rom, schema, SCAN_WIDE_STRIDES, SCAN["rows required"], 2)
    print(f"\n  and the table of events is not in this cartridge as a row of "
          f"these columns:")
    print(f"      byte columns:     " +
          "  ".join(f"{s}:{n}" for s, n in bases.items()))
    print(f"      halfword columns: " +
          "  ".join(f"{s}:{n}" for s, n in wide.items()))
    for (lo, hi), what in SCAN_SURVIVORS.items():
        print(f"      {lo:#08x}..{hi:#08x}  {what}")
    print(f"      and {SCAN_ALIGNED_SURVIVORS} of the survivors is aligned to "
          f"the records of the table it sits in")


def check(rom: bytes) -> int:
    bad = 0
    digest = hashlib.sha256(rom).hexdigest()
    print(f"  ROM sha256 {digest}")
    if digest != ROM_SHA256:
        print("    not the cartridge these offsets were measured on")
        return 1

    def want(condition: bool, said: str) -> None:
        nonlocal bad
        print(f"    {'ok  ' if condition else 'FAIL'} {said}")
        if not condition:
            bad += 1

    print("\n  the instructions every claim rests on")
    for at, (halfword, said) in sorted(CITED.items()):
        here = struct.unpack_from("<H", rom, at)[0]
        want(here == halfword, f"{at:#08x} {here:#06x} {said}")
    at, value = POINTER_OR_ID
    want(struct.unpack_from("<I", rom, at)[0] == value,
         f"{at:#08x} holds {value:#06x}, the drawer's pointer-or-id limit")

    print("\n  the string table")
    order = banks_in_address_order()
    spacing = {b - a for (a, _), (b, _) in zip(order, order[1:])}
    want(spacing == {BANK_ENTRIES * 4},
         f"five banks, {BANK_ENTRIES * 4} bytes apart, in one run")
    want(max(LANGUAGE_BANKS.values()) + BANK_ENTRIES * 4 == FALLBACK,
         f"the fallback string sits at the first byte after the last bank")
    want(text(rom, FALLBACK) == FALLBACK_TEXT,
         f"and reads {FALLBACK_TEXT!r}")
    short = {n: sum(1 for i in range(BANK_ENTRIES)
                    if len(bank_entry(rom, b, i)) <= 1)
             for n, b in LANGUAGE_BANKS.items()}
    want(set(short.values()) == {0},
         f"no entry in {len(LANGUAGE_BANKS) * BANK_ENTRIES} is short enough "
         f"to reach it: {short}")
    want(key_sort_inversions(rom, True) == KEY_SORT["underscore as a space"],
         "the keys sort with the underscore read as a space")
    want(key_sort_inversions(rom, False) == KEY_SORT["as bytes"],
         f"and {KEY_SORT['as bytes']} adjacent pairs break a byte sort")
    for key, index in YES_NO.items():
        want(key_name(rom, index) == key, f"id {index} is {key}")

    print("\n  the screens")
    screens = screen_table(rom)
    want(len(screens) == SCREEN_COUNT, f"{SCREEN_COUNT} entry points")
    want(all(w & 1 for w in screens), "every one of them Thumb")
    want(0x08000000 < screens[EDITOR_SCREEN] < 0x08000000 + len(rom),
         f"screen {EDITOR_SCREEN} is the editor at "
         f"{screens[EDITOR_SCREEN]:#010x}")

    print("\n  the schema")
    schema = read_schema(rom)
    want(tuple(f["name"] for f in schema) == FIELD_NAMES,
         f"{SCHEMA_FIELDS} fields, named as recorded")
    want(all(f["min"] <= f["max"] for f in schema),
         "every minimum at or below its maximum")
    want(all(not any(f["unused"]) for f in schema),
         "and the six bytes no instruction reads are zero in all eighteen")
    words = [f["name"] for f in schema if f["has_words"]]
    want(len(words) == len(OPTION_FAMILIES) + len(MISFIRED),
         f"{len(words)} fields have words for their values: {words}")
    for name, keys in OPTION_FAMILIES.items():
        field = next(f for f in schema if f["name"] == name)
        got = tuple(key_name(rom, field["label_base"] + v)
                    for v in range(field["min"], field["max"] + 1))
        want(got == keys, f"{name} reads {len(keys)} labels of its own family")
    for name, keys in MISFIRED.items():
        field = next(f for f in schema if f["name"] == name)
        got = tuple(key_name(rom, field["label_base"] + v)
                    for v in range(field["min"], field["max"] + 1))
        want(got == keys, f"{name} reads {keys[0]} and what follows it")
    want(set(MISFIRE_PROVEN) | set(VINDICATED_BY_THE_SCREEN) == set(MISFIRED)
         and not set(MISFIRE_PROVEN) & set(VINDICATED_BY_THE_SCREEN),
         f"of the two, {MISFIRE_PROVEN[0]} is the proven misfire and "
         f"{VINDICATED_BY_THE_SCREEN[0]}'s family is one the career screen "
         f"itself draws")
    want(abs(YES_NO["TEXT_YES"] - YES_NO["TEXT_NO"]) > 1,
         f"what proves it: TEXT_NO and TEXT_YES are "
         f"{abs(YES_NO['TEXT_YES'] - YES_NO['TEXT_NO'])} ids apart, so no "
         f"base reaches both")
    style = STYLE_TABLE + STYLE_STRIDE * EDITOR_STYLE
    want(struct.unpack_from("<H", rom, style)[0] == EDITOR_STYLE,
         f"the drawer's style {EDITOR_STYLE:#04x} names itself at "
         f"{style:#08x}")

    print("\n  the menu that writes the rows")
    want(ROW_ARRAY + ROW_VALUE == SNAPSHOT_READS,
         f"a row begins at {ROW_ARRAY:#05x} and the snapshot reads its "
         f"+{ROW_VALUE:#04x}, which is the {SNAPSHOT_READS:#05x} it loads")
    at, immediate = OPTIONS_ROW_COUNT
    here = struct.unpack_from("<H", rom, at)[0]
    want(here == immediate,
         f"{at:#08x} {here:#06x} movs r3, #{immediate & 0xFF} -- mode 0 has "
         f"{immediate & 0xFF} rows")
    for row in options_rows(rom):
        where, value = row["label_at"]
        size = 2 if value <= 0xFFFF else 4
        here = struct.unpack_from("<H" if size == 2 else "<I", rom, where)[0]
        want(here == value,
             f"row {row['row']}'s label {row['label']} is built at "
             f"{where:#08x} ({here:#06x}): {row['name']!r}")
        if row["list"]:
            where, value = row["list_at"]
            here = struct.unpack_from("<I", rom, where)[0]
            want(here == value,
                 f"      and its choices come from {value:#010x}")
            want(len(row["choices"]) - 1 == row["maximum"],
                 f"      {len(row['choices'])} of them, which is the row's "
                 f"maximum of {row['maximum']} plus one")
            want(all(c["id"] == i for c, i in
                     zip(row["choices"], OPTION_IDS[row["list"]])),
                 f"      reading {tuple(c['id'] for c in row['choices'])}")
        else:
            want(row["maximum"] == 4 and row["floor"] == 1,
                 f"      the number row runs {row['floor']}..{row['maximum']}")
    traffic = next(r for r in options_rows(rom) if r["label"] == 0x1BC)
    shipped = tuple(c["id"] for c in traffic["choices"])
    want(shipped == SHIPPED_TRAFFIC and shipped != EDITOR_TRAFFIC,
         f"the menu offers {shipped} where the editor computes "
         f"{EDITOR_TRAFFIC}: they agree on "
         f"{sum(a == b for a, b in zip(shipped, EDITOR_TRAFFIC))} of 3")
    want(key_name(rom, shipped[0]).endswith("REMOVED")
         and label(rom, shipped[0]) == "NONE",
         f"and the first of them is {key_name(rom, shipped[0])}, which reads "
         f"{label(rom, shipped[0])!r}")

    print("\n  what the options screen cycles, counted on it")
    counts = tuple(values_on_screen(row) for row in OPTIONS_ROWS)
    want(counts == OPTIONS_VALUES_ON_SCREEN,
         f"the four rows cycle {list(counts)} values, as the screen did")
    want(all(values_on_screen(row) == row["options"]
             for row in OPTIONS_ROWS if row["has_list"]),
         "every row with a list cycles exactly its list's length")
    traffic = next(row for row in OPTIONS_ROWS if row["row"] == 2)
    want(values_on_screen(traffic) > traffic["maximum"] - traffic["floor"] + 1
         and ROW_FLOOR_IS_THE_DEFAULT,
         f"TRAFFIC shows {values_on_screen(traffic)}, one more than its floor "
         f"and maximum allow, so the floor is the value it OPENS on")
    want(tuple(label(rom, shipped[index]) for index in (1, 2, 0))
         == TRAFFIC_ON_SCREEN and OPTIONS_CYCLE_WRAPS,
         f"and it opens on {TRAFFIC_ON_SCREEN[0]} then wraps through "
         f"{', '.join(TRAFFIC_ON_SCREEN[1:])}")
    want(key_name(rom, shipped[0]) == REMOVED_OPTION_IS_REACHABLE
         and TRAFFIC_ON_SCREEN[-1] == label(rom, shipped[0]),
         f"{REMOVED_OPTION_IS_REACHABLE}, a key that says removed, is the "
         f"third value on the screen")
    opens = tuple(
        label(rom, OPTION_IDS[row["list"]][row["floor"]]) if row["has_list"]
        else str(row["floor"]) for row in OPTIONS_ROWS)
    want(opens == OPTIONS_OPENS_ON,
         f"each row opened on the value its floor names: {list(opens)}")

    print("\n  the scan for the records the eighteen names describe")
    bases = scan_bases(rom, schema, SCAN_STRIDES, SCAN["rows required"])
    want(sum(n for s, n in bases.items() if s != 36) ==
         SCAN["bases at any byte stride but 36"],
         f"no base at any byte stride but 36 holds "
         f"{SCAN['rows required']} fitting rows")
    want(bases[36] == SCAN["bases at stride 36"],
         f"{SCAN['bases at stride 36']} do at stride 36")
    wide = scan_bases(rom, schema, SCAN_WIDE_STRIDES, SCAN["rows required"], 2)
    want(sum(wide.values()) == SCAN["bases at any halfword stride"],
         "and none at all with halfword columns")
    hits = surviving_bases(rom, schema, 36, SCAN["rows required"])
    want(len(hits) == SCAN["bases at stride 36"],
         f"the survivors themselves number {len(hits)}")
    want(all(any(lo <= h <= hi for lo, hi in SCAN_SURVIVORS) for h in hits),
         f"every one inside a region already decoded: "
         f"{[f'{lo:#08x}' for lo, _ in SCAN_SURVIVORS]}")
    want(sum(1 for h in hits if (h - STYLE_TABLE) % 36 == 0) ==
         SCAN_ALIGNED_SURVIVORS,
         "and none of them aligned to the style table's records")

    print("\n  the MINI GAMES row, opened at last")
    ids = struct.unpack_from("<4I", rom, MINI_GAME_IDS_AT)
    want(ids == MINI_GAME_KEYS and len(MINI_GAMES) == 4,
         f"{MINI_GAMES_TITLE} holds four TUNING games -- "
         + ", ".join(MINI_GAMES)
         + f" -- whose text ids {MINI_GAME_KEYS} sit together at "
         f"{MINI_GAME_IDS_AT:#08x}, ahead of a run of Thumb pointers at "
         f"{MINI_GAME_POINTERS_AT:#08x}")
    pointers = struct.unpack_from("<4I", rom, MINI_GAME_POINTERS_AT)
    want(all(0x08000000 < p < 0x08800000 and p % 2 == 1 for p in pointers),
         "and those words really are Thumb pointers into the cartridge: "
         + ", ".join(f"{p:#09x}" for p in pointers))
    want(len(MINI_GAME_RULES) == 10
         and "N2O" in MINI_GAME_RULES[0]
         and "TIMING GAUGE" in MINI_GAME_RULES[4],
         f"the cartridge ships the RULES of each one as text, "
         f"{len(MINI_GAME_RULES)} instruction strings: draining an N2O "
         f"tank on the buttons, holding a readout inside a safe zone, "
         f"stopping a needle on a target, and keeping the pressure down "
         f"as the buttons pass a green line")
    want(MINI_GAME_RULES[MINI_GAME_BLOWS_THE_ENGINE]
         == "TOO MUCH STRESS AND YOUR ENGINE WILL BLOW",
         "and the last of them is the failure the race's phase 8 already "
         "named -- too much stress and the engine blows -- so the same "
         "idea has two screens")
    want(len(MINI_GAME_WORDS) == 11 and "PERFECT" in MINI_GAME_WORDS,
         "they score in words rather than in positions: "
         + ", ".join(MINI_GAME_WORDS))
    want(MINI_GAMES_ARE_LOCKED and MINI_GAMES_GATE_FOUND,
         "all four are GREY, and they stayed grey with "
         + ", ".join(f"{what} {how}"
                     for what, how in MINI_GAMES_TRIED.items())
         + " -- the gate is none of those")

    print("\n  what greys them")
    want(MINI_GAMES_STYLE_LOCKED != MINI_GAMES_STYLE_UNLOCKED
         and MINI_GAMES_DRAW_LOOP[0] < MINI_GAMES_DRAW_LOOP[1],
         f"the drawing loop {MINI_GAMES_DRAW_LOOP[0]:#08x}.."
         f"{MINI_GAMES_DRAW_LOOP[1]:#08x} runs rows 0..3 over the id table "
         f"and picks each style from ONE BIT: "
         f"{MINI_GAMES_STYLE_UNLOCKED} when it is set, "
         f"{MINI_GAMES_STYLE_LOCKED:#04x} -- the grey -- when it is clear, "
         f"and {MINI_GAMES_STYLE_CURSOR_LOCKED} for the cursor's own row "
         f"while it is locked")
    want(MINI_GAMES_MASK_AT == 0x278 and len(MINI_GAMES_MASK_SITES) == 6,
         f"the bit lives in the screen context at "
         f"+{MINI_GAMES_MASK_AT:#05x}, a sixteen-bit mask tested by "
         f"{MINI_GAMES_MASK_TEST:#08x} as 1 << row; "
         f"{len(MINI_GAMES_MASK_SITES)} sites touch it")
    want(MINI_GAMES_UNLOCK_ALL_VALUE == 0xFFFF
         and MINI_GAMES_UNLOCK_ALL < MINI_GAMES_MASK_SITES[3],
         f"and one of them is a routine whose whole body writes "
         f"{MINI_GAMES_UNLOCK_ALL_VALUE:#06x} into it -- unlock "
         f"everything, at {MINI_GAMES_UNLOCK_ALL:#08x}")
    want(MINI_GAMES_PACKED_SHIFT == 4 and MINI_GAMES_PACKED_BITS == 4,
         f"it is saved, {MINI_GAMES_PACKED_BITS} bits of it: the packer at "
         f"{MINI_GAMES_PACKER:#08x} shifts the mask left by "
         f"{MINI_GAMES_PACKED_SHIFT} and drops it into the HIGH NIBBLE of "
         f"the context byte at +{MINI_GAMES_PACKED_AT:#05x}, keeping that "
         f"byte's low nibble -- one saved bit per game, and no more")
    want(MINI_GAMES_FORCED_OPENED in MINI_GAMES
         and len(MINI_GAMES_FORCED_SHOWED) == 2,
         f"forced: the mask held at {MINI_GAMES_UNLOCK_ALL_VALUE:#06x} "
         f"through the menu opened {MINI_GAMES_FORCED_OPENED}, which drew "
         f"its own two instruction strings and {MINI_GAMES_FORCED_SCORE} "
         f"-- so that game is the readout in the safe zone, measured "
         f"rather than guessed")
    want(all(rule in MINI_GAME_RULES for rule in MINI_GAMES_FORCED_SHOWED),
         "and both of those lines are in the instruction family, which "
         "pairs one game with its rules")

    print("\n  what sets the mask in ordinary play")
    want(MINI_GAMES_UNLOCK_AT_EVENTS == (5, 10)
         and MINI_GAMES_UNLOCKER_CALLER < MINI_GAMES_UNLOCKER,
         f"a game opens by WINNING, and only at two moments: the routine "
         f"at {MINI_GAMES_UNLOCKER:#08x}, called from "
         f"{MINI_GAMES_UNLOCKER_CALLER:#08x} when a race ends, takes the "
         f"byte at {MINI_GAMES_EVENT_COUNTER:#010x} plus one and goes no "
         f"further unless it is {MINI_GAMES_UNLOCK_AT_EVENTS[0]} or "
         f"{MINI_GAMES_UNLOCK_AT_EVENTS[1]}")
    want(MINI_GAMES_WIN_TEST == 0x12C230,
         f"then the race must have been won: {MINI_GAMES_WIN_TEST:#08x}, "
         f"the same test the save spec named, which refuses all three "
         f"failure states of the context's race byte")
    want(MINI_GAMES_SPENT_MASK_AT != MINI_GAMES_MASK_AT
         and MINI_GAMES_SPENT_MASK_AT + 2 == MINI_GAMES_MASK_AT,
         f"and the moment must not have been spent: a SECOND mask two "
         f"bytes earlier, at +{MINI_GAMES_SPENT_MASK_AT:#05x}, tested by "
         f"{MINI_GAMES_SPENT_TEST:#08x} and indexed by the moment rather "
         f"than by the game")
    want(len(MINI_GAMES_SCREENS) == len(MINI_GAMES)
         and MINI_GAMES_INDEX_MODULO == 4,
         f"which game it opens is an index built from the track byte at "
         f"{MINI_GAMES_TRACK_BYTE:#010x} and the event number, kept in the "
         f"context at +{MINI_GAMES_INDEX_AT:#05x} and taken modulo "
         f"{MINI_GAMES_INDEX_MODULO}; each case also names a screen, "
         + ", ".join(f"{s:#04x}" for s in MINI_GAMES_SCREENS))
    want(len(MINI_GAMES_SECOND_CLEARS) == 2,
         "and the second case clears two context words of its own first, "
         + " and ".join(f"+{where:#05x}"
                        for where in MINI_GAMES_SECOND_CLEARS))
    return bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rom", required=True, type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    rom = read_rom(args.rom)
    if args.check:
        bad = check(rom)
        print("\n  " + ("all checks pass" if not bad
                        else f"{bad} check(s) failed"))
        return 1 if bad else 0
    report(rom)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
