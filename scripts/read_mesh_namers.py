r"""Read from the cartridge's CODE which mesh wears which page, and how it is drawn.

Section 8cr paired objects with pages three ways and left five bare: 28, 63,
66, 76 and 77. Its strongest route read a pairing from the placement table;
its weakest ones were a render. A pairing that no table stores can still be
in the cartridge: something has to WRITE the mesh number into the record the
renderer walks, and that something is code. This reads it.

A race entity is a 164-byte record. Its ``+0x36`` is a 1-based mesh number
and its ``+0x48`` an asset id (section 8cr). Between ROM ``0x0F0000`` and
``0x144000`` exactly nine Thumb instructions of the form
``strh rd, [rb, #0x36]`` store a halfword there, and each one's source is
read (``MESH_STORES``). That form is not the only one: section 8do's sweep
finds five more stores in the race set-up, which keeps record + 0x0A in a
register (``MESH_STORES_SWEPT``, ``mesh_number_stores``). All five write a
mesh number of the car table or of the opponent table, so what follows
stands:

``the traffic table`` -- ROM ``0x78C210``
    Seven ``(asset, mesh number)`` pairs: assets 744..750 with mesh numbers
    30..36, objects 29..35. The spawner at ``0x08119B22`` indexes it with a
    kind below a count that ``0x08119320`` sets to the constant 7, and writes
    the asset to ``+0x48``, the mesh number to ``+0x36``, the kind to
    ``+0x7C`` and 512 to the size field ``+0x70``. Section 8cr's "in order"
    pairing is therefore STORED for seven of its eight vehicles. Object 36
    with asset 751 is not in the table and stays a pairing by render.

``the question mark`` -- ``0x0810DE16``
    ``movs r0, #78`` stored to ``+0x36`` and ``0xFC << 2 = 1008`` stored to
    ``+0x48``: object 77 wears asset 1008. The routine is a car menu's: it
    takes this branch when ``0x0812B734`` returns 1 for the entry's car and
    the entry's byte at ROM ``0x78BEEE`` is zero, and names a car otherwise.
    Section 8di reads the rest: 1 is "locked" -- a byte per car at ROM
    ``0x78DE34`` against the save's car progress -- the menu is the career
    garage's car list, and ``garage_entries`` predicts each of its 18
    entries. Seen in the running game, 57 entries of 57.

``the car and opponent tables`` -- ROM ``0x784888`` and ``0x77C750``
    Car meshes only.

The other four stores write zero or copy another record. So no store found
names mesh number 29, 64, 67 or 77, and no placement does either: objects
28, 63, 66 and 76 are named by nothing this reads. Nor are object 36 and the
six props 37..42, which section 8cr textured by order and by inspection: the
lamps the tracks place are sprites, not these meshes. That is a negative
with bounds -- one instruction form in one address range, and the 876
placements -- not a proof that the game never draws them.

Section 8dl closes the other field that can name an object, the second
object at ``+0x64``. A Thumb ``strh`` cannot carry that offset, so the store
goes through a register that was moved first; ``stores_at_offset`` follows
that arithmetic over the whole Thumb code and finds eleven halfword stores.
Ten are on entity records (``SECOND_STORES``): seven write zero, one negates
the field, and two -- the car set-up's -- write the profile's spoiler byte
plus 42 when the byte is not zero. The eleventh is the module player's. The renderer's
ARM code reads the field once and never stores it, and all 877 placements
hold zero there. So the only second objects the game can ask for are 42 plus
a spoiler byte, and the menu offers bytes 1 to 19: objects 43 to 61. None of
the eleven is among them (``unnamed_objects_verdict``). A save keeps five
bits of the byte (``save_spoiler_bits``), so a save the menu cannot write
can ask for objects up to 73; 63 and 66 are among those, and EXP-0020
(``probe_traffic_records.py --spoiler-saves``) sees the game draw them. The
other nine -- 28, 36 to 42 and 76 -- no placement, no store and no save
reaches. Seventeen word stores land on the same offset of other structures;
they are listed with what each is, read by context.

The renderer's WALKER, ARM code at ``0x0814AAE4``, is read as well, because
it says what a mesh number and a size field DO (``WALKER`` holds the words;
``walker_rules`` refuses a ROM where they differ):

* flag 2 of ``+0x0A`` zeroes the depth used for the two choices below;
* mesh number 0, or a depth over ``0x1000``, draws a SPRITE; a mesh further
  than that is drawn from the NEXT directory record unless flag ``0x40``;
* otherwise a MESH, and from depth ``0x200`` on it is mesh number + 1 --
  the car's hi/lo pair, as code;
* ``+0x64`` is a second object, 0-based, drawn with it: the spoiler;
* a sprite's card is ``field * width >> 9`` raw units each side of its
  position and twice ``field * height >> 9`` tall, the field being the
  SIGNED halfword at ``+0x70``. That is section 8cx's law, a texel of
  field / 256 raw units, read rather than measured;
* the mesh branch never reads the field, which is section 8cy's negative.

Everything here is a static reading of this one ROM. Nothing was seen in
the running game by this script.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/read_mesh_namers.py `
        --rom "baserom.gba" `
        --output output/mesh_namers.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: the script directory is not on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import extract_assets as assets  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256
ROM_BASE = 0x08000000
OBJECT_COUNT = 78

MESH_AT, ASSET_AT, SECOND_AT, SIZE_AT, KIND_AT = 0x36, 0x48, 0x64, 0x70, 0x7C
FLAGS_AT, TYPE_AT = 0x0A, 0x4E
FLAG_ALWAYS_NEAR, FLAG_SECTOR, FLAG_KEEP_MESH = 0x02, 0x10, 0x40

# The traffic spawner's table and the three places that tie it down.
TRAFFIC_TABLE = 0x78C210
TRAFFIC_PAIR = 4                       # u16 asset, u16 mesh number
TRAFFIC_KINDS_AT = 0x119320            # movs r0, #kinds ; str r0, [r1]
TRAFFIC_KINDS_VARIABLE = 0x030063AC
TRAFFIC_TABLE_LITERAL = 0x119B60       # the word the spawner loads
TRAFFIC_SPAWNER = 0x119B22
TRAFFIC_SIZE_FIELD = 512               # movs r0, #0x80 ; lsls r0, r0, #2

# The car menu's question mark: seven Thumb halfwords.
QUESTION_MARK_AT = 0x10DE16
QUESTION_MARK_HALFWORDS = 7
QUESTION_MARK = {"object": 77, "asset": 1008}

# The opponent table: asset, mesh number and four more halfwords a record.
# Eighteen records carry assets 752..769 in order; the nineteenth breaks the
# run, which is where the count comes from.
OPPONENT_TABLE = 0x77C750
OPPONENT_RECORD = 12
OPPONENT_COUNT = 18

# Every Thumb "strh rd, [rb, #0x36]" between these bounds, and what it stores.
STORE_SCAN = (0x0F0000, 0x144000)
MESH_STORES = {
    0x102778: "the opponent table at ROM 0x77C750, field +2",
    0x103FDC: "the car table at ROM 0x784888, a mesh-number repeat",
    0x104030: "the opponent table at ROM 0x77C750, field +2",
    0x10DE18: "the immediate 78, beside asset 1008",
    0x119B36: "the traffic table at ROM 0x78C210",
    0x12D89A: "zero",
    0x12F72A: "zero",
    0x12F9FE: "zero",
    0x130E68: "a copy of another record's field",
}

# The walker's instructions this reading rests on: ROM offset -> ARM word.
WALKER = {
    0x14AAE4: 0xE08C310C,   # add r3, ip, ip, lsl #2   } the record is
    0x14AAEC: 0xE08C3183,   # add r3, ip, r3, lsl #3   } index * 164
    0x14AAF0: 0xE0827103,   # add r7, r2, r3, lsl #2   }
    0x14AC88: 0xE1D734B8,   # ldrh r3, [r7, #0x48]     the asset
    0x14AC90: 0xE3150002,   # tst r5, #2
    0x14AC98: 0x13A0C000,   # movne ip, #0             flag 2: depth 0
    0x14AC9C: 0xE1D703F6,   # ldrsh r0, [r7, #0x36]    the mesh number
    0x14ACB0: 0xE3500000,   # cmp r0, #0
    0x14ACB4: 0x135C0A01,   # cmpne ip, #0x1000
    0x14ACB8: 0xDA000002,   # ble: no mesh, or near enough
    0x14ACBC: 0xE3150040,   # tst r5, #0x40
    0x14ACC0: 0x13A0CC02,   # movne ip, #0x200         flag 0x40: stay a mesh
    0x14ACC4: 0x02844024,   # addeq r4, r4, #0x24      else the next asset
    0x14ACD8: 0xE1D707F0,   # ldrsh r0, [r7, #0x70]    the size field, signed
    0x14AD38: 0xE1D490BC,   # ldrh sb, [r4, #0xc]      the page's width
    0x14AD3C: 0xE0010990,   # mul r1, r0, sb
    0x14AD50: 0xE1D4A0BE,   # ldrh sl, [r4, #0xe]      the page's height
    0x14AD54: 0xE0030A90,   # mul r3, r0, sl
    0x14AD5C: 0xE04CE4C1,   # sub lr, ip, r1, asr #9   left edge
    0x14AD68: 0xE08C84C1,   # add r8, ip, r1, asr #9   right edge
    0x14AD74: 0xE1A034C3,   # asr r3, r3, #9
    0x14AD78: 0xE0401083,   # sub r1, r0, r3, lsl #1   top edge
    0x14AE5C: 0xE35C0C02,   # cmp ip, #0x200
    0x14AE60: 0xA2855001,   # addge r5, r5, #1         the low-detail mesh
    0x14AE6C: 0xE1D726F4,   # ldrsh r2, [r7, #0x64]    the second object
    0x14AF68: 0xE596307C,   # ldr r3, [r6, #0x7c]      the object table
    0x14AF6C: 0xE0822102,   # add r2, r2, r2, lsl #2   } object * 40
    0x14AF70: 0xE0833182,   # add r3, r3, r2, lsl #3   }
}
LOD_DEPTH, SPRITE_DEPTH, CARD_SHIFT = 0x200, 0x1000, 9

# What section 8cr could not pair, and what this leaves.
BARE_BEFORE = (28, 63, 66, 76, 77)
BARE_AFTER = (28, 63, 66, 76)
# Non-car, non-spoiler objects no placement and no store read here names.
NAMED_BY_NOTHING = (28, 36, 37, 38, 39, 40, 41, 42, 63, 66, 76)


def arm_immediate(word: int) -> int:
    """The value of an ARM data-processing immediate operand."""
    if not word & 0x02000000:
        raise ValueError(f"0x{word:08X} has no immediate operand")
    rotate = (word >> 8 & 0xF) * 2
    value = word & 0xFF
    return (value >> rotate | value << (32 - rotate)) & 0xFFFFFFFF


def walker_rules(rom: bytes) -> dict:
    """The walker's thresholds, decoded from the words -- or a refusal."""
    for at, expected in WALKER.items():
        if at + 4 > len(rom):
            raise ValueError(f"0x{at:06X} is past the end of the ROM")
        found = struct.unpack_from("<I", rom, at)[0]
        if found != expected:
            raise ValueError(f"0x{at:06X} holds 0x{found:08X}, not the "
                             f"walker's 0x{expected:08X}")
    shift = WALKER[0x14AD74] >> 7 & 0x1F
    for at in (0x14AD5C, 0x14AD68):
        if WALKER[at] >> 7 & 0x1F != shift:
            raise ValueError("the card's two edges shift differently")
    return {
        "always_near_flag": arm_immediate(WALKER[0x14AC90]),
        "keep_mesh_flag": arm_immediate(WALKER[0x14ACBC]),
        "sprite_depth": arm_immediate(WALKER[0x14ACB4]),
        "lod_depth": arm_immediate(WALKER[0x14AE5C]),
        "next_asset_step": arm_immediate(WALKER[0x14ACC4]) // assets.RECORD_SIZE,
        "card_shift": shift,
    }


def drawn(mesh_number: int, depth: int, flags: int = 0) -> dict:
    """What the walker draws for one entity at one depth.

    ``depth`` is in raw world units. Returns the kind, and either the object
    index or the step to add to the asset id.
    """
    if not -0x8000 <= mesh_number <= 0x7FFF:
        raise ValueError(f"mesh number {mesh_number} is not a signed halfword")
    if depth < 0:
        raise ValueError(f"depth {depth} is behind the camera")
    if not 0 <= flags <= 0xFFFF:
        raise ValueError(f"flags 0x{flags:X} are not a halfword")
    if flags & FLAG_SECTOR:
        raise ValueError("flag 0x10 makes +0x36 a sector, not a mesh number")
    chosen = 0 if flags & FLAG_ALWAYS_NEAR else depth
    step = 0
    if mesh_number != 0 and chosen > SPRITE_DEPTH:
        if flags & FLAG_KEEP_MESH:
            chosen = LOD_DEPTH
        else:
            step = 1
    if mesh_number == 0 or chosen > SPRITE_DEPTH:
        return {"kind": "sprite", "asset_step": step}
    number = mesh_number + 1 if chosen >= LOD_DEPTH else mesh_number
    return {"kind": "mesh", "object": number - 1}


def card(field: int, width: int, height: int) -> tuple[int, int]:
    """A sprite's card in raw units, with the walker's own arithmetic."""
    if not 0 < field <= 0x7FFF:
        raise ValueError(f"size field {field} is not a positive signed "
                         "halfword")
    if width <= 0 or height <= 0:
        raise ValueError(f"an empty page, {width} x {height}")
    return (2 * (field * width >> CARD_SHIFT),
            2 * (field * height >> CARD_SHIFT))


def parse_pairs(raw: bytes, count: int, stride: int) -> list[dict]:
    """``count`` records that begin with an asset and a mesh number."""
    if count <= 0 or stride < TRAFFIC_PAIR:
        raise ValueError(f"{count} records of {stride} bytes is no table")
    if len(raw) != count * stride:
        raise ValueError(f"{count} records of {stride} bytes are "
                         f"{count * stride} bytes, got {len(raw)}")
    out = []
    for k in range(count):
        asset, number = struct.unpack_from("<2H", raw, k * stride)
        if asset >= assets.RECORD_COUNT:
            raise ValueError(f"record {k} names asset {asset}, past the "
                             f"directory's {assets.RECORD_COUNT}")
        if not 1 <= number <= OBJECT_COUNT:
            raise ValueError(f"record {k} names mesh number {number}, "
                             f"outside 1..{OBJECT_COUNT}")
        out.append({"asset": asset, "mesh_number": number,
                    "object": number - 1})
    return out


def thumb_move(halfword: int) -> tuple[int, int]:
    """``movs rd, #imm`` -> (rd, imm), or a refusal."""
    if halfword & 0xF800 != 0x2000:
        raise ValueError(f"0x{halfword:04X} is not movs rd, #imm")
    return halfword >> 8 & 7, halfword & 0xFF


def traffic_kinds(rom: bytes) -> int:
    """The number of traffic kinds, from the instruction that sets it."""
    register, kinds = thumb_move(struct.unpack_from(
        "<H", rom, TRAFFIC_KINDS_AT)[0])
    load = struct.unpack_from("<H", rom, TRAFFIC_KINDS_AT - 2)[0]
    store = struct.unpack_from("<H", rom, TRAFFIC_KINDS_AT + 2)[0]
    if load & 0xF800 != 0x4800:
        raise ValueError("no literal load before the traffic count")
    pointer = load >> 8 & 7
    literal = ((TRAFFIC_KINDS_AT - 2 + 4) & ~3) + (load & 0xFF) * 4
    if struct.unpack_from("<I", rom, literal)[0] != TRAFFIC_KINDS_VARIABLE:
        raise ValueError("the count is not stored where the spawner reads it")
    if store != 0x6000 | pointer << 3 | register:
        raise ValueError(f"0x{store:04X} does not store the traffic count")
    return kinds


def traffic_table(rom: bytes) -> list[dict]:
    """The spawner's pairs, as many as the count it draws a kind from."""
    literal = struct.unpack_from("<I", rom, TRAFFIC_TABLE_LITERAL)[0]
    if literal != ROM_BASE + TRAFFIC_TABLE:
        raise ValueError(f"the spawner loads 0x{literal:08X}, not the table")
    kinds = traffic_kinds(rom)
    return parse_pairs(rom[TRAFFIC_TABLE:TRAFFIC_TABLE + kinds * TRAFFIC_PAIR],
                       kinds, TRAFFIC_PAIR)


def opponent_table(rom: bytes) -> list[dict]:
    return parse_pairs(
        rom[OPPONENT_TABLE:OPPONENT_TABLE + OPPONENT_COUNT * OPPONENT_RECORD],
        OPPONENT_COUNT, OPPONENT_RECORD)


def immediate_pair(code: bytes) -> dict:
    """Decode the seven halfwords that name a mesh and an asset outright.

    ``movs ra, #mesh`` / ``strh ra, [rb, #0x36]`` / ``adds rc, rb, #0`` /
    ``adds rc, #0x48`` / ``movs rd, #n`` / ``lsls rd, rd, #s`` /
    ``strh rd, [rc]``. Anything else is refused.
    """
    if len(code) != 2 * QUESTION_MARK_HALFWORDS:
        raise ValueError(f"the sequence is {2 * QUESTION_MARK_HALFWORDS} "
                         f"bytes, got {len(code)}")
    h = struct.unpack("<7H", code)
    ra, mesh = thumb_move(h[0])
    if h[1] & 0xFFC0 != 0x8000 | (MESH_AT // 2) << 6 or h[1] & 7 != ra:
        raise ValueError("the mesh number is not stored to +0x36")
    rb = h[1] >> 3 & 7
    if h[2] & 0xFFC0 != 0x1C00 or h[2] >> 3 & 7 != rb:
        raise ValueError("the record's address is not copied")
    rc = h[2] & 7
    if h[3] != 0x3000 | rc << 8 | ASSET_AT:
        raise ValueError("the copy is not advanced to +0x48")
    rd, value = thumb_move(h[4])
    if h[5] & 0xF800 != 0x0000 or h[5] & 7 != rd or h[5] >> 3 & 7 != rd:
        raise ValueError("the asset's immediate is not shifted in place")
    asset = value << (h[5] >> 6 & 0x1F)
    if h[6] != 0x8000 | rc << 3 | rd:
        raise ValueError("the asset is not stored through the copy")
    if not 1 <= mesh <= OBJECT_COUNT:
        raise ValueError(f"mesh number {mesh} is outside 1..{OBJECT_COUNT}")
    if asset >= assets.RECORD_COUNT:
        raise ValueError(f"asset {asset} is past the directory")
    return {"mesh_number": mesh, "object": mesh - 1, "asset": asset}


def question_mark(rom: bytes) -> dict:
    return immediate_pair(
        rom[QUESTION_MARK_AT:QUESTION_MARK_AT + 2 * QUESTION_MARK_HALFWORDS])


# --- When the question mark is drawn (model spec section 8di) --------------
#
# The career garage's car list is screen 13 of the front end: handler
# 0x0810DEDC, entry 13 of the table at ROM 0x786CE0 that the byte at
# 0x03006080 indexes. It shows 18 entries in the order of GARAGE_ORDER; for
# each it asks 0x0812B734 what state the car is in, and draws the question
# mark instead of the car when the state is "locked" AND the entry's byte in
# GARAGE_SHOWN is zero.
GARAGE_ORDER = 0x78BEDC            # 18 bytes: the car of each entry
GARAGE_SHOWN = 0x78BEEE            # 18 bytes: 1 = a locked car is still shown
GARAGE_ENTRIES = 18
CAR_LOCKS = 0x78DE34               # 8 bytes a car; +6 is what unlocks it
CAR_LOCK_SIZE = 8
CAR_LOCK_AT = 6
LOCK_BY_POINTS = 0x63              # this value: unlocked by points, not progress
LOCK_POINTS_MORE_THAN = 0x1F3      # ... when the context's +0x75E exceeds 499
LOCK_STATE_ROUTINE = 0x12B734      # 1 locked, 2 owned, 3 unlocked and not owned
LOCK_TEST_ROUTINE = 0x12B184
# The four literals of the two routines: where the word sits -> its value.
LOCK_LITERALS = {
    0x12B750: 0x0878DE34,          # the lock table
    0x12B1A4: 0x0000075E,          # the context's points
    0x12B1A8: 0x000001F3,          # 499
    0x12B1CC: 0x00000275,          # the context's car progress
}
SCREEN_HANDLERS = 0x786CE0
GARAGE_SCREEN = 13
GARAGE_HANDLER = 0x0810DEDD
SCREEN_BYTE = 0x03006080
CONTEXT_PROGRESS = 0x275           # in the game context at 0x030058AC
CONTEXT_POINTS = 0x75E
CAR_COUNT = 18


SCREEN_COUNT = 21
PERFORMANCE_SCREEN = 19            # the garage's PERFORMANCE list and its pages
CODE_END = 0x081F51A4              # where the code stops and the asset bank begins


def screen_handlers(rom: bytes) -> list[int]:
    """The front end's handler for each of its 21 screens; 0 where it has none.

    The table the byte at 0x03006080 indexes. Several screens share one
    routine: the main menu, the PERFORMANCE list and the event grid are all
    handled by 0x0811E020, a routine for screens made of text and bars.
    """
    handlers = list(struct.unpack_from(f"<{SCREEN_COUNT}I", rom, SCREEN_HANDLERS))
    for screen, handler in enumerate(handlers):
        if handler and not (0x08000000 < handler < CODE_END and handler & 1):
            raise ValueError(f"screen {screen}: 0x{handler:08X} is not a Thumb routine")
    if handlers[GARAGE_SCREEN] != GARAGE_HANDLER:
        raise ValueError(f"screen {GARAGE_SCREEN} is handled at "
                         f"0x{handlers[GARAGE_SCREEN]:08X}")
    return handlers


def car_locks(rom: bytes) -> list[int]:
    """What unlocks each of the 18 cars: a progress count, or LOCK_BY_POINTS."""
    for at, value in LOCK_LITERALS.items():
        got = struct.unpack_from("<I", rom, at)[0]
        if got != value:
            raise ValueError(f"the literal at 0x{at:06X} is 0x{got:08X}, "
                             f"not 0x{value:08X}")
    return [rom[CAR_LOCKS + car * CAR_LOCK_SIZE + CAR_LOCK_AT]
            for car in range(CAR_COUNT)]


def car_is_unlocked(lock: int, progress: int, points: int) -> bool:
    """The test of ROM 0x12B184, on a lock value and the two counters."""
    if lock == LOCK_BY_POINTS:
        return points > LOCK_POINTS_MORE_THAN
    return lock <= progress


def garage_entries(rom: bytes, progress: int, points: int) -> list[dict]:
    """The 18 entries of the career garage's car list, as they would show.

    ``question_mark`` is True where the game draws object 77 instead of the
    car: the car is locked and the entry does not show locked cars.
    """
    handler = struct.unpack_from("<I", rom, SCREEN_HANDLERS + 4 * GARAGE_SCREEN)[0]
    if handler != GARAGE_HANDLER:
        raise ValueError(f"screen {GARAGE_SCREEN} is handled at 0x{handler:08X}")
    order = list(rom[GARAGE_ORDER:GARAGE_ORDER + GARAGE_ENTRIES])
    if sorted(order) != list(range(CAR_COUNT)):
        raise ValueError("the garage's order is not the 18 cars once each")
    shown = list(rom[GARAGE_SHOWN:GARAGE_SHOWN + GARAGE_ENTRIES])
    if any(flag not in (0, 1) for flag in shown):
        raise ValueError("the garage's second table is not a table of flags")
    locks = car_locks(rom)
    out = []
    for entry, car in enumerate(order):
        unlocked = car_is_unlocked(locks[car], progress, points)
        out.append({"entry": entry, "car": car, "lock": locks[car],
                    "unlocked": unlocked, "shown_when_locked": bool(shown[entry]),
                    "question_mark": not unlocked and not shown[entry]})
    return out


def stores_to_mesh_field(rom: bytes, bounds: tuple[int, int] = STORE_SCAN) -> list[int]:
    """Every Thumb ``strh rd, [rb, #0x36]`` in the bounds, by its bit pattern."""
    start, end = bounds
    if not 0 <= start < end <= len(rom) or start & 1:
        raise ValueError(f"bounds 0x{start:X}..0x{end:X} do not fit the ROM")
    pattern = 0x8000 | (MESH_AT // 2) << 6
    return [at for at in range(start, end - 1, 2)
            if struct.unpack_from("<H", rom, at)[0] & 0xFFC0 == pattern]


def placement_mesh_numbers(rom: bytes) -> dict[int, int]:
    """Mesh number -> count, over placements whose ``+0x36`` IS a mesh number.

    Flag ``0x10`` makes the column a sector, so those records are left out.
    Numbers past the bank are kept: types 16, 42 and 45 carry 90 and 91, and
    hiding them would hide that they are not understood. Since section 8db
    the 42s and 45s are: traffic spawn points, which the walker never draws
    (``probe_traffic_records.py``). The 16s are proximity triggers, never
    drawn either (section 8dc). What tells 90 from 91 is still not known.
    """
    out: dict[int, int] = {}
    for group in range(assets.TRACKS):
        table, header = (struct.unpack_from(
            "<I", rom, assets.GATE_DIRECTORY + 4 * (group * assets.GATE_GROUP + k)
        )[0] - ROM_BASE for k in (0, 3))
        count = struct.unpack_from("<8H", rom, header)[2]
        for k in range(count):
            at = table + k * assets.PLACEMENT_SIZE
            if struct.unpack_from("<H", rom, at + FLAGS_AT)[0] & FLAG_SECTOR:
                continue
            number = struct.unpack_from("<h", rom, at + MESH_AT)[0]
            out[number] = out.get(number, 0) + 1
    return out


def named_objects(rom: bytes) -> dict[int, str]:
    """Object -> what names it, for every object some record or store names.

    A number names object number - 1. The low-detail mesh the walker reaches
    by adding one, and the spoilers ``+0x64`` reaches, are not listed: they
    are named by a rule, not by a record.
    """
    out: dict[int, str] = {}
    for number in placement_mesh_numbers(rom):
        if 1 <= number <= OBJECT_COUNT:
            out.setdefault(number - 1, "a placement")
    for at in range(assets.CAR_TABLE + 0x24, assets.CAR_TABLE
                    + assets.CAR_COUNT * assets.CAR_RECORD, assets.CAR_RECORD):
        for number in struct.unpack_from("<4H", rom, at):
            if 1 <= number <= OBJECT_COUNT:
                out.setdefault(number - 1, "the car table")
    for row in opponent_table(rom):
        out.setdefault(row["object"], "the opponent table")
    for row in traffic_table(rom):
        out.setdefault(row["object"], "the traffic table")
    out.setdefault(question_mark(rom)["object"], "the car menu's code")
    return out


# --- Who can write the second object (model spec section 8dl) --------------
#
# The walker reads a record's +0x64 with one ARM ``ldrsh``. A Thumb ``strh``
# cannot carry that offset -- its immediate stops at 62 -- so a store reaches
# the field through a register that holds "something + k" first. The scan
# below follows that arithmetic: for every register it keeps an offset from
# whatever the register last pointed at, and reports each store whose
# effective offset is the field's.
SECOND_SCAN = (0x0F0000, 0x149060)     # the Thumb code up to the renderer's ARM
ARM_CODE = (0x149060, 0x14E15C)        # the code the game copies to IWRAM
WALKER_READS_SECOND = 0x14AE6C         # ldrsh r2, [r7, #0x64]
SPOILER_BASE = 42                      # the car set-up adds it to the profile's byte
SPOILERS = 19                          # the menu's SPOILER 1 .. SPOILER 19
# The save keeps fewer bits of that byte than the record: the loader's three
# instructions, ldrb r0, [r4, #1] ; lsrs r0, r0, #3 ; strb r0, [r1, #4].
SAVE_SPOILER_UNPACK = 0x10F4A2
SAVE_SPOILER_PACKED_BYTE = 1           # of a car's fifteen packed bytes
PROFILE_SPOILER = 4                    # of the 51-byte record the loader fills
# Every halfword store the scan finds on the field, read one by one.
SECOND_STORES = {
    0x10277E: "zero: the set-up of the car the title screen's race drives",
    0x103DE8: "the profile's spoiler byte plus 42, when the byte is not zero",
    0x103FFE: "the profile's spoiler byte plus 42, when the byte is not zero",
    0x104016: "that byte, when it is zero",
    0x10401E: "zero",
    0x10DDD8: "zero: the career garage's car list",
    0x10DE28: "zero: beside the question mark's mesh number and asset",
    0x12F04E: "zero",
    0x131B00: "its own value negated: the sign says which of the two is drawn first",
    0x13366A: "zero: beside a transform slot of 0xFF",
}
# One more halfword store lands on +0x64 of a record that is no entity: the
# music player's, filling a channel from a pattern's cell.
SECOND_STORES_ELSEWHERE = {
    0x137D24: "the module player's channel record: nine bits of a pattern cell",
}
# A word store at the same offset would write the field too, with the halfword
# after it. Each one found is a 32-bit quantity of some other structure, or a
# zero -- read by its context, not proven by following its base pointer.
SECOND_OFFSET_WORD_STORES = {
    0x0F6982: "not code: a table the sweep decodes as instructions",
    0x100A1E: "the renderer context's +0x64: a buffer the allocator returns",
    0x100B62: "zero, once that buffer is freed",
    0x101816: "zero, once that buffer is freed",
    0x1051BA: "a 32-bit sum damped toward zero, beside words at +0x70 and +0x74",
    0x1051C8: "the same sum, a step nearer zero",
    0x1051D8: "the same sum, a step nearer zero",
    0x1051E0: "the same sum, stopped at zero",
    0x106710: "a 32-bit sum damped toward zero, beside words at +0x70 and +0x74",
    0x106720: "the same sum, a step nearer zero",
    0x10672C: "the same sum, a step nearer zero",
    0x106732: "the same sum, stopped at zero",
    0x111618: "a 32-bit weighted sum, beside its twin at +0x60",
    0x12A24E: "a 32-bit sum of products: the field plus a fixed-point term",
    0x12A892: "a 32-bit sum of products: the field plus a fixed-point term",
    0x13152E: "a 32-bit sum: the field plus a quotient",
    0x1415CC: "not code: a table the sweep decodes as instructions",
}
LITERAL_HIGH_HALVES = (0x0000, 0x0200, 0x0300, 0x0800)
MENU_GROUP = -1                        # the group in front of group 0: the menus' world


def _is_bl(rom: bytes, at: int) -> bool:
    high, low = struct.unpack_from("<2H", rom, at)
    return high & 0xF800 == 0xF000 and low & 0xF800 == 0xF800


def _branch_targets(rom: bytes, start: int, end: int) -> set[int]:
    found = set()
    at = start
    while at < end - 1:
        if at < end - 3 and _is_bl(rom, at):
            at += 4
            continue
        word = struct.unpack_from("<H", rom, at)[0]
        if word & 0xF000 == 0xD000 and (word >> 8) & 0xF < 0xE:
            offset = word & 0xFF
            found.add(at + 4 + 2 * (offset - 0x100 if offset & 0x80 else offset))
        elif word & 0xF800 == 0xE000:
            offset = word & 0x7FF
            found.add(at + 4 + 2 * (offset - 0x800 if offset & 0x400 else offset))
        at += 2
    return found


def stores_at_offset(rom: bytes, offset: int = SECOND_AT,
                     bounds: tuple[int, int] = SECOND_SCAN,
                     forget_at_a_jump: bool = True) -> list[dict]:
    """Every Thumb store in the bounds whose effective offset is ``offset``.

    A linear sweep that keeps, per register, an offset from the register's
    last base: ``adds``/``subs`` by an immediate, ``adds`` of a register
    holding a constant, and copies through low and high registers move it;
    anything else that writes a register gives it a new base. A ``bl``
    forgets r0 to r3; ``push {.., lr}`` forgets everything; after ``bx``,
    ``b`` or ``pop {.., pc}`` the sweep resumes on the next branch target or
    function entry, so that a literal pool is not read as code.

    What r0 to r3 hold where the sweep resumes is not known: the code there
    is reached from somewhere else. ``forget_at_a_jump`` forgets them, and
    then misses a base register set before a loop that an unconditional
    ``b`` runs through -- the race set-up keeps record + 0x0A in r3 that way
    (section 8do). With it False they are kept as the code above left them.
    Neither is right everywhere; ``swept_stores`` takes both.

    Returns ``{"at", "width", "register"}`` for each store, widths 1, 2 or 4;
    a word store whose two halfwords form an address or a small constant on a
    four-byte boundary is a literal, and is left out. What the sweep cannot
    see: a pointer computed in one function and stored through in another,
    and whole-record copies.
    """
    start, end = bounds
    if not 0 <= start < end <= len(rom) or start & 1 or end & 1:
        raise ValueError(f"bounds 0x{start:X}..0x{end:X} do not fit the ROM")
    if not 0 < offset < 0x400:
        raise ValueError(f"offset 0x{offset:X} is not a field offset")
    known = _branch_targets(rom, start, end)
    base = list(range(16))
    delta = [0] * 16
    const: list[int | None] = [None] * 16
    counter = [16]
    found = []

    def fresh(register: int) -> None:
        counter[0] += 1
        base[register], delta[register], const[register] = counter[0], 0, None

    def copy(to: int, source: int, extra: int = 0, keep: bool = True) -> None:
        base[to], delta[to] = base[source], delta[source] + extra
        const[to] = const[source] if keep and not extra else None

    def skip_pool(at: int) -> int:
        while at < end - 1 and at not in known and not (
                struct.unpack_from("<H", rom, at)[0] & 0xFF00 == 0xB500):
            at += 2
        if forget_at_a_jump:
            for register in range(4):
                fresh(register)
        return at

    def store(at: int, width: int, effective: int, register: int) -> None:
        if not effective <= offset < effective + width:
            return
        if width == 4 and at % 4 == 0 and at + 3 < len(rom) and struct.unpack_from(
                "<H", rom, at + 2)[0] in LITERAL_HIGH_HALVES:
            return
        found.append({"at": at, "width": width, "register": register})

    at = start
    while at < end - 1:
        word = struct.unpack_from("<H", rom, at)[0]
        if word & 0xFF00 == 0xB500:                           # push {.., lr}
            for register in range(16):
                fresh(register)
        if at < end - 3 and _is_bl(rom, at):
            for register in (0, 1, 2, 3, 12, 14):
                fresh(register)
            at += 4
            continue
        top = word >> 11
        if top in (0, 1, 2):                                  # shifts by immediate
            rd, rs = word & 7, (word >> 3) & 7
            if top == 0 and not (word >> 6) & 31:
                copy(rd, rs)
            else:
                fresh(rd)
        elif top == 3:                                        # add/sub, register or imm3
            rd, rs, rn = word & 7, (word >> 3) & 7, (word >> 6) & 7
            if word & 0x400:
                copy(rd, rs, -rn if word & 0x200 else rn, keep=False)
            elif not word & 0x200 and const[rn] is not None:
                copy(rd, rs, const[rn], keep=False)
            elif not word & 0x200 and const[rs] is not None:
                copy(rd, rn, const[rs], keep=False)
            else:
                fresh(rd)
        elif top == 4:                                        # movs rd, #imm8
            rd = (word >> 8) & 7
            fresh(rd)
            const[rd] = word & 0xFF
        elif top == 6:                                        # adds rd, #imm8
            rd = (word >> 8) & 7
            delta[rd] += word & 0xFF
            if const[rd] is not None:
                const[rd] += word & 0xFF
        elif top == 7:                                        # subs rd, #imm8
            rd = (word >> 8) & 7
            delta[rd] -= word & 0xFF
            const[rd] = None
        elif word & 0xFC00 == 0x4000:                         # register ALU
            if (word >> 6) & 0xF not in (8, 10, 11):          # tst, cmp, cmn write nothing
                fresh(word & 7)
        elif word & 0xFF00 == 0x4600:                         # mov with high registers
            copy((word & 7) | ((word >> 4) & 8), (word >> 3) & 0xF)
        elif word & 0xFF00 == 0x4400:                         # add with high registers
            rd, rs = (word & 7) | ((word >> 4) & 8), (word >> 3) & 0xF
            if const[rs] is not None:
                delta[rd] += const[rs]
                const[rd] = None
            elif const[rd] is not None:
                copy(rd, rs, const[rd], keep=False)
            else:
                fresh(rd)
        elif top == 9 or top == 0x13 or word & 0xF000 == 0xA000:   # ldr pc/sp, add pc/sp
            fresh((word >> 8) & 7)
        elif word & 0xF000 == 0x5000:                         # register-offset access
            kind, rm, rb, rd = (word >> 9) & 7, (word >> 6) & 7, (word >> 3) & 7, word & 7
            if kind in (0, 1, 2):
                if const[rm] is not None:
                    store(at, (4, 2, 1)[kind], delta[rb] + const[rm], rd)
                elif const[rb] is not None:
                    store(at, (4, 2, 1)[kind], delta[rm] + const[rb], rd)
            else:
                fresh(rd)
        elif word & 0xE000 == 0x6000 or word & 0xF000 == 0x8000:   # immediate-offset access
            if word & 0xF000 == 0x8000:
                width, immediate = 2, ((word >> 6) & 31) * 2
            elif word & 0x1000:
                width, immediate = 1, (word >> 6) & 31
            else:
                width, immediate = 4, ((word >> 6) & 31) * 4
            rb, rd = (word >> 3) & 7, word & 7
            if word & 0x800:
                fresh(rd)
            else:
                store(at, width, delta[rb] + immediate, rd)
        elif word & 0xFE00 == 0xBC00:                         # pop
            for register in range(8):
                if word & (1 << register):
                    fresh(register)
            if word & 0x100:
                at = skip_pool(at + 2)
                continue
        elif word & 0xF000 == 0xC000:                         # stmia / ldmia
            if word & 0x800:
                for register in range(8):
                    if word & (1 << register):
                        fresh(register)
            fresh((word >> 8) & 7)
        elif word & 0xFF80 == 0x4700 or word & 0xF800 == 0xE000:   # bx, b
            at = skip_pool(at + 2)
            continue
        at += 2
    return found


def arm_accesses_at(rom: bytes, offset: int = SECOND_AT,
                    bounds: tuple[int, int] = ARM_CODE) -> list[dict]:
    """ARM loads and stores at ``[rn, #offset]`` in the renderer, rn not sp or pc."""
    start, end = bounds
    if not 0 <= start < end <= len(rom) or start & 3 or end & 3:
        raise ValueError(f"bounds 0x{start:X}..0x{end:X} do not fit the ROM")
    found = []
    for at in range(start, end, 4):
        word = struct.unpack_from("<I", rom, at)[0]
        if word >> 28 == 0xF:
            continue
        rn = (word >> 16) & 0xF
        if rn in (13, 15):
            continue
        if word & 0x0E400090 == 0x00400090 and word & 0x60:    # halfword and signed forms
            immediate = ((word >> 4) & 0xF0) | (word & 0xF)
            kinds = {1: "h", 2: "sb", 3: "sh"}
            name = ("ldr" if word & 0x100000 else "str") + kinds[(word >> 5) & 3]
        elif word & 0x0E000000 == 0x04000000:                  # word and byte forms
            immediate = word & 0xFFF
            name = ("ldr" if word & 0x100000 else "str") + ("b" if word & 0x400000 else "")
        else:
            continue
        if not word & 0x01000000 or not word & 0x00800000:     # pre-indexed, added
            continue
        if immediate == offset:
            found.append({"at": at, "access": name, "register": rn,
                          "store": not word & 0x100000})
    return found


def swept_stores(rom: bytes, offset: int,
                 bounds: tuple[int, int] = SECOND_SCAN) -> list[dict]:
    """The stores at an effective offset under either reading of a jump."""
    found = {}
    for forget in (True, False):
        for store in stores_at_offset(rom, offset, bounds, forget):
            found.setdefault((store["at"], store["width"]), store)
    return [found[key] for key in sorted(found)]


# The mesh number again, by the sweep (section 8do). The nine stores of
# MESH_STORES are one instruction form, "strh rd, [rb, #0x36]". The sweep
# finds eight of them and twelve more: five in the race set-up, which keeps
# record + 0x0A in r3 and stores at #0x2C, and seven on other structures.
MESH_STORES_SWEPT = {
    0x103D08: "the opponent table, field +2: the player's slot when the race lends a car",
    0x103D64: "the opponent table, field +2: a slot of that race",
    0x103DCA: "the car table, a mesh number of the car's record",
    0x103E20: "the opponent table, field +2: a slot of that race",
    0x103E4C: "the opponent table, field +2: an opponent of an ordinary race",
}
MESH_OFFSET_ELSEWHERE = {
    0x10843C: "a 16-byte cell of a row of digits: a pointer stepped by 0x10",
    0x10858E: "a 16-byte cell of a row of digits: a pointer stepped by 0x10",
    0x10865A: "a 16-byte cell of a row of digits: a pointer stepped by 0x10",
    0x108790: "a 16-byte cell of a row of digits: a pointer stepped by 0x10",
    0x108C88: "a 16-byte cell of a row of digits: a pointer stepped by 0x10",
    0x108F4A: "a 16-byte cell of a row of digits: a pointer stepped by 0x10",
    0x10E9B6: "a menu's record: a pointer stepped by 0x20",
}
MESH_STORE_THE_SWEEP_MISSES = 0x130E68     # its base comes from another record


def mesh_number_stores(rom: bytes) -> dict:
    """Every halfword store at an effective ``+0x36``, direct or through a base.

    Refuses a cartridge where the sweep finds a store that was not read.
    """
    direct = stores_to_mesh_field(rom)
    if sorted(direct) != sorted(MESH_STORES):
        raise ValueError("the direct stores to +0x36 are not the ones read")
    swept = sorted(s["at"] for s in swept_stores(rom, MESH_AT) if s["width"] == 2)
    expected = sorted((set(MESH_STORES) - {MESH_STORE_THE_SWEEP_MISSES})
                      | set(MESH_STORES_SWEPT) | set(MESH_OFFSET_ELSEWHERE))
    if swept != expected:
        raise ValueError("the swept stores to +0x36 are not the ones read: "
                         f"{[hex(a) for a in sorted(set(swept) ^ set(expected))]}")
    return {
        "direct": {f"0x{at:06X}": text for at, text in sorted(MESH_STORES.items())},
        "through_a_moved_base": {
            f"0x{at:06X}": text for at, text in sorted(MESH_STORES_SWEPT.items())},
        "on_another_structure": {
            f"0x{at:06X}": text for at, text in sorted(MESH_OFFSET_ELSEWHERE.items())},
        "found_by_the_direct_form_only": f"0x{MESH_STORE_THE_SWEEP_MISSES:06X}",
        "values_a_store_to_a_record_can_write": [
            "0", "a mesh number of the car table", "field +2 of the opponent table",
            "one of the traffic table's seven", "78", "another record's"],
    }


def second_object_stores(rom: bytes) -> dict:
    """Every way the code read here can write a record's second object.

    Refuses a cartridge whose halfword stores on the field are not the ones
    read: a new store is a writer nobody has looked at. The sweep is taken
    under both readings of a jump (``swept_stores``).
    """
    stores = swept_stores(rom, SECOND_AT)
    halfword = sorted(s["at"] for s in stores if s["width"] == 2)
    expected = sorted(list(SECOND_STORES) + list(SECOND_STORES_ELSEWHERE))
    if halfword != expected:
        unread = sorted(set(halfword) - set(expected))
        gone = sorted(set(expected) - set(halfword))
        raise ValueError("the halfword stores at +0x64 are not the ones read: "
                         f"unread {[hex(a) for a in unread]}, "
                         f"missing {[hex(a) for a in gone]}")
    words = sorted(s["at"] for s in stores if s["width"] == 4)
    if words != sorted(SECOND_OFFSET_WORD_STORES):
        unread = sorted(set(words) ^ set(SECOND_OFFSET_WORD_STORES))
        raise ValueError("the word stores at +0x64 are not the ones read: "
                         f"{[hex(a) for a in unread]}")
    arm = arm_accesses_at(rom)
    walker = [a for a in arm if a["at"] == WALKER_READS_SECOND]
    if len(walker) != 1 or walker[0]["access"] != "ldrsh":
        raise ValueError("the walker does not read the second object where it was read")
    return {
        "scanned": [f"0x{b:06X}" for b in SECOND_SCAN],
        "halfword_stores": {f"0x{at:06X}": SECOND_STORES[at] for at in sorted(SECOND_STORES)},
        "halfword_stores_on_another_record": {
            f"0x{at:06X}": text for at, text in sorted(SECOND_STORES_ELSEWHERE.items())},
        "word_stores_at_that_offset": {
            f"0x{at:06X}": text for at, text in sorted(SECOND_OFFSET_WORD_STORES.items())},
        "byte_stores_at_that_offset": [f"0x{s['at']:06X}" for s in stores
                                       if s["width"] == 1],
        "arm_stores_at_that_offset": [f"0x{a['at']:06X}" for a in arm if a["store"]],
        "arm_halfword_reads": [f"0x{a['at']:06X}" for a in arm
                               if a["access"] in ("ldrh", "ldrsh")],
        "values_a_store_can_write": [
            "0",
            f"the profile's spoiler byte + {SPOILER_BASE}, when the byte is not 0",
            "the field's own value, negated",
        ],
    }


def placements_with_a_second_object(rom: bytes) -> dict:
    """The field over every placement of the cartridge: what a record starts with.

    The 32 track groups and the one in front of them, the world the menus
    stand a car in (section 8dd).
    """
    values: dict[int, int] = {}
    count = 0
    for group in range(MENU_GROUP, assets.TRACKS):
        table, header = (struct.unpack_from(
            "<I", rom, assets.GATE_DIRECTORY + 4 * (group * assets.GATE_GROUP + k)
        )[0] - ROM_BASE for k in (0, 3))
        declared = struct.unpack_from("<8H", rom, header)[2]
        if not 0 <= table <= len(rom) - declared * assets.PLACEMENT_SIZE:
            raise ValueError(f"group {group} places {declared} records outside the ROM")
        for index in range(declared):
            at = table + index * assets.PLACEMENT_SIZE
            value = struct.unpack_from("<h", rom, at + SECOND_AT)[0]
            values[value] = values.get(value, 0) + 1
            count += 1
    return {"placements": count,
            "values": {str(k): v for k, v in sorted(values.items())},
            "with_a_second_object": count - values.get(0, 0)}


def spoiler_byte_for(object_index: int) -> int:
    """The profile byte that would make the car set-up name this object."""
    return object_index - SPOILER_BASE


def save_spoiler_bits(rom: bytes) -> int:
    """How many bits a save keeps of the spoiler byte: the loader's own shift.

    The loader takes a car's packed byte 1, shifts it right and stores what
    is left, unsigned, in the record's byte 4. Refuses a ROM whose loader
    does not do that where it was read.
    """
    if not 0 <= SAVE_SPOILER_UNPACK <= len(rom) - 6:
        raise ValueError("the save loader is outside the image")
    load, shift, store = struct.unpack_from("<3H", rom, SAVE_SPOILER_UNPACK)
    if (load != 0x7800 | SAVE_SPOILER_PACKED_BYTE << 6 | 4 << 3
            or store != 0x7000 | PROFILE_SPOILER << 6 | 1 << 3
            or shift & 0xF83F != 0x0800):
        raise ValueError("the save loader does not unpack the spoiler byte "
                         "where it was read")
    return 8 - ((shift >> 6) & 31)


def unnamed_objects_verdict(rom: bytes, unnamed: tuple[int, ...]) -> dict:
    """For each object nothing names: every way it could be drawn, and why not.

    An object is drawn as a record's mesh (number = index + 1, at +0x36) or as
    its second object (index, at +0x64). The first is closed by the placements
    and the stores of section 8cz; the second by the stores above, which leave
    one door: a spoiler byte the menu does not offer. A save keeps
    ``save_spoiler_bits`` bits of that byte, so a save the menu cannot write
    can still ask for some of them; EXP-0020 plants such saves.
    """
    placed = placement_mesh_numbers(rom)
    stores = second_object_stores(rom)
    seconds = placements_with_a_second_object(rom)
    named = named_objects(rom)
    top = (1 << save_spoiler_bits(rom)) - 1
    verdict = {}
    for index in unnamed:
        byte = spoiler_byte_for(index)
        verdict[str(index)] = {
            "mesh_number": index + 1,
            "placements_naming_it": placed.get(index + 1, 0),
            "named_by_a_store_or_a_table": named.get(index),
            "spoiler_byte_that_would_name_it": byte,
            "a_byte_the_menu_offers": 1 <= byte <= SPOILERS,
            "a_byte_a_save_can_hold": 1 <= byte <= top,
        }

    def shipped(index: int) -> bool:
        return bool(placed.get(index + 1, 0) or named.get(index) is not None
                    or 1 <= spoiler_byte_for(index) <= SPOILERS)

    def doctored(index: int) -> bool:
        return not shipped(index) and 1 <= spoiler_byte_for(index) <= top

    return {"objects": verdict,
            "placements_with_a_second_object": seconds["with_a_second_object"],
            "halfword_stores_read": len(stores["halfword_stores"]),
            "second_objects_the_menu_can_ask_for": [SPOILER_BASE + 1,
                                                    SPOILER_BASE + SPOILERS],
            "second_objects_a_save_can_ask_for": [SPOILER_BASE + 1, SPOILER_BASE + top],
            "drawn_by_the_game_as_shipped": [i for i in unnamed if shipped(i)],
            "drawn_only_from_a_save_the_menu_cannot_write": [
                i for i in unnamed if doctored(i)],
            "drawn_by_nothing_read": [
                i for i in unnamed if not shipped(i) and not doctored(i)]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch: {digest}")

    stores = stores_to_mesh_field(rom)
    unexplained = sorted(set(stores) ^ set(MESH_STORES))
    named = named_objects(rom)
    report = {
        "rom_sha256": digest,
        "traffic_kinds": traffic_kinds(rom),
        "traffic_table": traffic_table(rom),
        "question_mark": question_mark(rom),
        "opponent_table": opponent_table(rom),
        "stores_to_mesh_field": [
            {"rom": f"0x{at:06X}", "source": MESH_STORES.get(at, "NOT READ")}
            for at in stores],
        "stores_scanned": [f"0x{b:06X}" for b in STORE_SCAN],
        "stores_not_accounted_for": [f"0x{at:06X}" for at in unexplained],
        "placement_mesh_numbers": {
            str(k): v for k, v in sorted(placement_mesh_numbers(rom).items())},
        "walker": walker_rules(rom),
        "named_objects": {str(k): v for k, v in sorted(named.items())},
        "mesh_number_stores_by_sweep": mesh_number_stores(rom),
        "second_object_stores": second_object_stores(rom),
        "placements_second_object": placements_with_a_second_object(rom),
        "objects_named_by_nothing": unnamed_objects_verdict(rom, NAMED_BY_NOTHING),
        "limits": [
            "A static reading of one ROM; nothing here was seen running.",
            "The store scan to +0x36 covers one Thumb instruction form in one "
            "range.",
            "The scan to +0x64 follows a register through one function, in "
            "address order: a pointer computed in one function and stored "
            "through in another is not seen, nor is a whole-record copy.",
            "The word stores at +0x64 are read by context; their base "
            "pointers were not followed back to an allocation.",
            "The menu's 19 spoilers are its names counted; the routine that "
            "steps the profile's byte was not read.",
            "A mesh the walker reaches by a rule (number + 1, +0x64) is not "
            "listed as named.",
        ],
    }
    text = json.dumps(report, indent=1)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
        print("wrote", args.output)
    print(f"traffic: {report['traffic_kinds']} kinds, "
          f"{[(r['asset'], r['object']) for r in report['traffic_table']]}")
    print(f"question mark: {report['question_mark']}")
    print(f"stores to +0x36: {len(stores)}, not accounted for: "
          f"{len(unexplained)}")
    print(f"walker: {report['walker']}")
    print(f"objects named: {len(named)}")
    second = report["second_object_stores"]
    verdict = report["objects_named_by_nothing"]
    print(f"stores to +0x64: {len(second['halfword_stores'])} halfword on entity "
          f"records, {len(second['halfword_stores_on_another_record'])} elsewhere, "
          f"{len(second['word_stores_at_that_offset'])} word stores read by context, "
          f"{len(second['arm_stores_at_that_offset'])} in the ARM renderer")
    print(f"placements with a second object: "
          f"{report['placements_second_object']['with_a_second_object']} of "
          f"{report['placements_second_object']['placements']}")
    print(f"of {len(verdict['objects'])} objects named by nothing, drawn by the "
          f"game as shipped: {verdict['drawn_by_the_game_as_shipped']}; only from "
          f"a save the menu cannot write: "
          f"{verdict['drawn_only_from_a_save_the_menu_cannot_write']}; by nothing "
          f"read: {verdict['drawn_by_nothing_read']}")
    return 0 if not unexplained else 1


if __name__ == "__main__":
    sys.exit(main())
