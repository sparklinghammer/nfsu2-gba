r"""EXP-0011: read the live entity records of a race with traffic.

Section 8da showed that the entity walker decides from the record in RAM, and
that one flag there made a rule read in section 8cz dead in the race. Traffic
was the family nobody had read alive. Three questions were open:

* do traffic records carry flag ``0x02``, "always near";
* which kinds are spawned, and is mesh number 37 ever one of them;
* what are the records with mesh numbers 90 and 91 while a race runs.

The race is ``MAIN STREET DRAG 1``: its event record asks for traffic level 1,
and the packed race byte at the game context's ``+0x4E`` reads 81 while it
runs. It is driven -- accelerator held, a gear taken whenever the rev gauge is
up -- because a car that crawls never comes within reach of a spawn point and
meets no traffic at all.

Every frame, every record of the entity array is read: type, flags, mesh
number, asset, size field, kind, transform slot, path. Nothing is written to
RAM and the cartridge image is not patched.

What the census shows, and what the code says about it:

* a traffic vehicle is type 54, and both branches of the spawner at
  ``0x0811959C`` store the CONSTANT 2 in its flags. So every vehicle is
  "always near": a full mesh out to the far clip, never the mesh after its
  own and never a card from the record after its atlas -- which for traffic
  would be the NEXT VEHICLE's mesh and the next vehicle's atlas;
* the kind is drawn below 7, so the mesh numbers are 30 to 36 and the assets
  744 to 750. Two races with two profiles show all seven; mesh number 37 is
  not spawned;
* the records with mesh number 90 or 91 are TRAFFIC SPAWN POINTS. Their
  types, 42 and 45, are dispatched through the table at ``rom:0x786D48`` to
  two routines that watch the player's distance and call the spawner; a
  vehicle appears on the first node of the path the point names at
  ``+0x72``. Both routines store ``0xFF`` in the point's transform slot, and
  the walker skips a mesh record whose slot is ``0xFF``: the number is never
  drawn. Nothing read here consumes it, so what 90 and 91 tell apart is
  still unknown.

Limits: one event on one track, an emulator, two profiles. The routines were
read at the instructions this file pins, not as whole functions. The flag
``0x04`` counts are what the walker left in the record at the end of a frame;
the instruction that clears it was not read.

EXP-0012, with ``--tracks``: the same census on every track group. Eleven
objects of the bank -- 28, 36 to 42, 63, 66 and 76 -- are named by no
placement and by no store read, and traffic had just shown that a record can
be built at run time. So: is one of their mesh numbers ever in a live
record? Two races a group:

* ``race``: the career's drag event, driven, SENT to the group. Its own
  group in the gate directory takes the other group's five pointers and its
  scene's record the other scene's. The car need not drive well: the
  records are loaded either way, and traffic is on;
* ``attract``: the race the title screen falls into, sent the same way. Its
  traffic cap is zero, so nothing is ever spawned there.

A frame counts only when RAM holds the intended group's first directory
pointer, which leaves out the few frames of a menu's own world.

EXP-0017, with ``--garage``: the career garage's car list, the one car
screen the menu census had entered without stepping through. A planted
save, the walk to the garage, RIGHT eighteen times, at three values of the
save's car progress. At each entry the menu world's one model record is
held against ``read_mesh_namers.garage_entries``: the question mark --
mesh number 78, asset 1008 -- wherever the car is locked and the entry
hides locked cars, the car's own mesh and atlas elsewhere.

EXP-0019, with ``--performance``: the garage's PERFORMANCE menu, the last
car screen not censused. The upgrade menu is opened on four cars -- the
two with a livery are not offered VISUAL -- and then each of the ten
PERFORMANCE categories is opened and every row of its page stepped. A
``ScreenObserver`` files every frame under the front end's screen byte
and counts frames where the entity array is in place apart from frames
where a record names a model: the menu keeps the garage's world and
empties its slot.

EXP-0020, with ``--spoiler-saves``: saves the menus cannot write. The car
set-up stores the profile's spoiler byte plus 42 as the second object
(``read_mesh_namers.SECOND_STORES``), the menu offers bytes 1 to 19, and
the save keeps five bits of the byte. ``with_spoiler_field`` sets the
field of every car in a planted career; the garage's record then carries
42 plus the value, sign aside, for 19, 21, 24 and 31 alike. Nothing
between the save and the record clamps it, so objects 63 and 66 -- two of
the eleven that nothing names -- are drawn by a save holding 21 or 24.

The static half says why the answer can be closed. The live array is the
track's placements, in order, then a POOL of 32 records; the allocator at
``0x080FEFC8`` walks only the pool; it is called from four places in the
whole code area, and no pointer to it is stored anywhere; three of the four
store mesh number 0 in the record they get and the fourth is the traffic
spawner. A record that names a mesh is therefore a placement, a placed slot
rewritten (the cars), or a traffic vehicle -- and that is what all 32 groups
show. None of the eleven numbers is ever live.

EXP-0013, with ``--menus``: the front end's own world. The gate directory
has a group in front of group 0 -- three sectors, ONE placement, a car slot --
and the menus keep it loaded. Twelve walks this project already had are run
with an observer on the function that steps them, so every frame of every
screen they cross is read: the new profile's car purchase, GARAGE > UPGRADE >
VISUAL down to VINYLS, PAINTS and the six AERODYNAMICS parts, the career's
garage, the career's menus down to an event, and the quick race.

It also reads what EXP-0012 first left out: the walker draws a SECOND object
for a record, the 0-based object index at ``+0x64``. A spoiler is that: the
preview counts 43, 44, 45 ... there while the mesh number stays the car's.
Every census here now reports models "by mesh number or as second object".
In the menus' world the slot holds a car and nothing else, the pool never
names a model, and none of the eleven objects appears either way.

Write policy: the source ROM is read-only; the copy the core loads goes to a
work directory OUTSIDE the project tree and is deleted after each race.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/probe_traffic_records.py `
        --rom "baserom.gba" `
        --work-dir $env:TEMP\nfsu2_exp0011 --output experiments/EXP-0011

    $gbaPython -I scripts/probe_traffic_records.py --rom <rom> --static

    $gbaPython -I scripts/probe_traffic_records.py --rom <rom> `
        --work-dir $env:TEMP\nfsu2_exp0012 --output experiments/EXP-0012 --tracks

    $gbaPython -I scripts/probe_traffic_records.py --rom <rom> `
        --work-dir $env:TEMP\nfsu2_exp0013 --output experiments/EXP-0013 --menus
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: none of these is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import extract_assets as assets  # noqa: E402
import read_mesh_namers as namers  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256
ROM_BASE = 0x08000000

# The record, beyond what read_mesh_namers already names.
ENTITY = 164
NEXT_AT, STATE_AT, PATH_AT, SLOT_AT, TIMER_AT = 0x04, 0x4A, 0x72, 0x88, 0xA0
X_AT, Z_AT = 0x0C, 0x14
MODE_AT = 0x9E                          # the spawner's third argument, kept
FLAG_DRAWN = 0x04
SLOT_NONE = 0xFF                        # the walker skips a mesh with it
MAX_RECORDS = 256                       # a bound; this event has 63

# The renderer's context, and the two tables the spawner walks.
CONTEXT = 0x030000C0
ENTITIES_AT, PATHS_AT, NODES_AT = 0x3C, 0x40, 0x44
RECORD_COUNTS_AT = 0xF8                 # two halfwords the dispatch adds
PATH_RECORD = 8                         # u16 nodes, u16, u32 first node
NODE_RECORD = 24                        # s32 x, s32 z, ...

# One handler per type: ldrh type ; lsls #2 ; add table ; ldr.
TYPE_HANDLERS = 0x786D48
TYPE_COUNT = 65
DISPATCH = {0xFF114: 0x480C, 0xFF124: 0x304E, 0xFF126: 0x8800,
            0xFF128: 0x0080, 0xFF12A: 0x4440, 0xFF12C: 0x6802}
DISPATCH_LITERAL = 0xFF148
THUNK = (0xB500, None, None, 0xBC02, 0x4708)   # push {lr} ; bl ; pop ; bx
HANDLER_SPAN = 0xD0

# The spawner: its entry, and the stores of both its branches.
SPAWNER = 0x11959C
SPAWNER_STORES = {
    # the branch a moving player triggers (third argument 1)
    0x1198A4: 0x4833, 0x1198A6: 0x80B0,          # 0xFFFF -> +0x04
    0x1198AC: 0x2002, 0x1198AE: 0x8170,          # 2 -> +0x0A, the flags
    0x1198DC: 0x314E, 0x1198DE: 0x2036, 0x1198E0: 0x8008,   # 54 -> +0x4E
    # the branch a spawn point triggers (third argument 0 or 2)
    0x1199CE: 0x4837, 0x1199D0: 0x80B0,
    0x1199D6: 0x2002, 0x1199D8: 0x8170,
    0x1199F4: 0x6820, 0x1199F6: 0x0200, 0x1199F8: 0x60F0,   # node x << 8
    0x119A00: 0x6860, 0x119A02: 0x0200, 0x119A04: 0x6170,   # node z << 8
    0x119A4E: 0x314E, 0x119A50: 0x2036, 0x119A52: 0x8008,
    0x119AFE: 0x8801, 0x119B02: 0x3372, 0x119B06: 0x8019,   # the path, kept
}
TRAFFIC_FLAGS, TRAFFIC_TYPE = 2, 54

# What a spawn point's handler does, as halfwords looked for in its body.
SLOT_STORE = (0x1C21, 0x3188, 0x20FF, 0x7008)   # 0xFF -> +0x88
CAP_TEST = (0x7801, 0x2900)                     # ldrb cap ; cmp #0
TRAFFIC_CAP, TRAFFIC_LIVE = 0x030063B0, 0x03006390
TRAFFIC_LEVEL, TRAFFIC_REACH, TRAFFIC_RELOAD = 0x03000078, 0x030063A8, 0x030063B4

# Two things the walker at 0x0814AA98 does that section 8cz did not list.
WALKER_EXTRAS = {
    0x14AAF4: 0xE1D750BA,   # ldrh r5, [r7, #0xa]      the flags
    0x14AAF8: 0xE3150001,   # tst r5, #1
    0x14AAFC: 0x0A00000B,   # beq: the window its caller handed it
    0x14AB04: 0xE1D635F8,   # ldrsh r3, [r6, #0x58]    } flag 1: the view's
    0x14AB08: 0xE1D645BA,   # ldrh r4, [r6, #0x5a]     } own left and right
    0x14AB38: 0xE1DC30F2,   # ldrsh r3, [ip, #2]       } else the caller's
    0x14AB4C: 0xE1DC30B4,   # ldrh r3, [ip, #4]        }
    0x14AE58: 0xE5D73088,   # ldrb r3, [r7, #0x88]     a mesh's transform slot
    0x14AE64: 0xE35300FF,   # cmp r3, #0xff
    0x14AE68: 0x0A000046,   # beq: next record, nothing drawn
}
FLAG_OWN_WINDOW = 0x01

# Four levels of eight words, set up at 0x08119284.
LEVELS = 0x78C190
LEVEL_COUNT, LEVEL_WORDS = 4, 8
LEVELS_LITERAL = 0x119354
LEVEL_FIELDS = ("cap", "reach_squared", "reload")

# EXP-0012: the same census on every track group. A race is sent to another
# group by giving its own group that group's five directory pointers and its
# scene that group's scene record; the first pointer, which the game keeps at
# 0x030000F8, says which track is loaded.
RACE_TRACK = 0                          # MAIN STREET DRAG 1's group, from RAM
ATTRACT_TRACK = 20                      # the attract race's (section 8cv)
TRACK_POINTER_IN_RAM = 0x030000F8
GROUP_BYTES = 4 * assets.GATE_GROUP
MODES = {"race": (RACE_TRACK, 1500), "attract": (ATTRACT_TRACK, 1200)}
# The array is the track's placements, then a pool. The allocator walks the
# pool only: from record [context + 0xF8], over [context + 0xFA] records, to
# the first whose +0x08 has bit 0 clear, and returns that record's number.
ALLOCATOR = 0xFEFC8
ALLOCATOR_WORDS = {
    0xFEFCC: 0x31F8, 0xFEFCE: 0x880A,   # ldrh r2, [context + 0xF8]
    0xFEFD0: 0x21A4, 0xFEFD2: 0x434A,   # * 164
    0xFEFD4: 0x6BC1, 0xFEFD6: 0x188A,   # + [context + 0x3C]
    0xFEFDA: 0x30FA, 0xFEFDC: 0x8800,   # ldrh r0, [context + 0xFA]
    0xFEFE6: 0x8911, 0xFEFEA: 0x4008,   # ldrh r1, [r2, #8] ; ands bit 0
    0xFEFF0: 0x8810,                    # ldrh r0, [r2]: its own number
    0xFEFF4: 0x32A4,                    # adds r2, #164
}
# Every call to it in the code, and the store to +0x36 that follows the
# three that are not the traffic spawner: a register section 8cz read as 0.
POOL_ALLOCATIONS = {0x1195AE: None, 0x12D864: 0x12D89A, 0x12F6EA: 0x12F72A,
                    0x12F9B8: 0x12F9FE}
CODE_END = 0x1F51A4                     # where the asset bank begins
POOL_RECORDS = 32                       # [context + 0xFA], on every track

# Mesh numbers no placement and no store read names: objects 28, 36 to 42,
# 63, 66 and 76 (section 8cz).
WANTED = (29, 37, 38, 39, 40, 41, 42, 43, 64, 67, 77)

# EXP-0013: the front end's own world. The gate directory has one group in
# front of group 0; the menus keep its first pointer at 0x030000F8.
MENU_GROUP = assets.GATE_DIRECTORY - GROUP_BYTES
MENU_POINTER = 0x086DF1B4
MENU_NEXTS = {"purchase": 20, "vinyls": 6, "paints": 4, "aero": 6}
NEWLINE = chr(10)

GAME_CONTEXT_PACKED = 0x4E              # laps, opponents, traffic
GAME_CONTEXT_POINTER = 0x030058AC
RACES = (1023, 100)                     # the profile's points seed the race
RACE_FRAMES = 2400
THROTTLE_FROM = 60
GAUGE_EVERY = 12

MEASURED = {
    # EXP-0013: twelve walks of the front end; frames in the menus' world.
    "menus": {
        "walks": {"purchase": 5078, "vinyls": 5496, "paints": 4986,
                  "aero0": 5156, "aero1": 5326, "aero2": 5496, "aero3": 5666,
                  "aero4": 5836, "aero5": 6006, "career-garage": 4770,
                  "career-event": 5028, "quick-race": 2751},
        "menu_frames": 61595,
        "menu_mesh_numbers": [1, 13, 69],       # the slot as placed; two cars
        "menu_second_objects": [43, 44, 45, 46, 47, 48],
        "walks_with_a_second_object": ["aero3"],    # AERODYNAMICS > SPOILER
        "models_in_the_pool": 0,
        "wanted_seen": [], "wanted_second_objects": [],
    },
    # EXP-0012: 32 groups, each raced once and left to the attract race once.
    "tracks": {
        "race": {
            "groups": 32, "frames": 41939, "fewest_frames": 294,
            "groups_under_1000_frames": [9, 11, 13, 28, 30],
            "mesh_numbers": [0, 1, 30, 31, 32, 33, 34, 35, 36, 63, 65, 66,
                             68, 71, 90, 91],
            "groups_with_traffic": 17, "spawns": 101,
            "traffic_record_frames": 61250, "traffic_flags": {2: 61250},
            "built_in_placed_slots": [(14, 1, 2), (41, 71, 764)],
            "built_in_the_pool": [(54, 30 + k, 744 + k) for k in range(7)],
            "placed_never_live": 0, "second_objects": [],
            "past_the_bank_record_frames": 231858, "marked_drawn": 0},
        "attract": {
            "groups": 32, "frames": 38400, "fewest_frames": 1200,
            "mesh_numbers": [0, 5, 23, 25, 63, 65, 66, 68, 69, 90, 91],
            "groups_with_traffic": 0, "spawns": 0,
            "built_in_placed_slots": [(41, 5, 6), (43, 23, 761),
                                      (43, 25, 762), (43, 69, 763)],
            "built_in_the_pool": [],
            "placed_never_live": 64,        # the two car-slot classes, rewritten
            "second_objects": [43],         # the attract car's spoiler
            "past_the_bank_record_frames": 211200, "marked_drawn": 0},
        "wanted_seen": [], "wanted_second_objects": [],
        "pool_records": 32,
    },
    "cartridge": {
        "spawn_point_types": {42: {"routine": 0x081194CC, "mode": 2},
                              45: {"routine": 0x081193FC, "mode": 0},
                              46: {"routine": 0x081193FC, "mode": 0}},
        "spawn_points": 168,
        "spawn_points_by_type": {42: 42, 45: 126},
        "spawn_points_by_mesh_number": {90: 22, 91: 146},
        "other_records_past_the_bank": {(4, 91): 1, (16, 91): 7},
        "tracks_with_none": [28, 29, 30, 31],
        "levels": [(0, 0, 0), (4, 1300, 80), (6, 1300, 50), (8, 1300, 30)],
    },
    "races": {
        1023: {"packed": 81, "level": 1, "cap": 4, "reach_squared": 2600,
               "reload": 80, "most_live": 4, "race_frames": 1769,
               "records": 63, "kinds_drawn_below": 7,
               "kinds": {0: 30, 1: 31, 2: 32, 4: 34, 5: 35},
               "traffic_record_frames": 4062, "traffic_flags": {2: 4062},
               "spawns": 9, "spawns_on_a_first_node": 9,
               "spawn_point_record_frames": 15921, "marked_drawn": 0,
               "slot_none": 15660},
        100: {"packed": 81, "level": 1, "cap": 4, "reach_squared": 2600,
              "reload": 80, "most_live": 4, "race_frames": 1464,
              "records": 63, "kinds_drawn_below": 7,
              "kinds": {0: 30, 1: 31, 3: 33, 4: 34, 6: 36},
              "traffic_record_frames": 3079, "traffic_flags": {2: 3079},
              "spawns": 7, "spawns_on_a_first_node": 7,
              "spawn_point_record_frames": 13176, "marked_drawn": 0,
              "slot_none": 12915},
    },
}


# ---------------------------------------------------------------- the code

def _halfword(rom: bytes, at: int) -> int:
    if not 0 <= at <= len(rom) - 2:
        raise ValueError(f"0x{at:06X} is outside the image")
    return struct.unpack_from("<H", rom, at)[0]


def _pinned(rom: bytes, words: dict, what: str) -> None:
    for at, want in words.items():
        got = _halfword(rom, at)
        if got != want:
            raise ValueError(f"{what}: 0x{got:04X} at 0x{at:06X}, "
                             f"not 0x{want:04X}")


def thumb_call(rom: bytes, at: int) -> int:
    """The address a Thumb ``bl`` at a ROM offset calls, or a refusal."""
    high, low = _halfword(rom, at), _halfword(rom, at + 2)
    if high & 0xF800 != 0xF000 or low & 0xF800 != 0xF800:
        raise ValueError(f"no bl at 0x{at:06X}")
    offset = (high & 0x7FF) << 12 | (low & 0x7FF) << 1
    if offset & 0x400000:
        offset -= 0x800000
    return ROM_BASE + at + 4 + offset


def type_handlers(rom: bytes) -> list[int]:
    """The routine each record type is updated by, from the dispatch table."""
    _pinned(rom, DISPATCH, "the type dispatch")
    literal = struct.unpack_from("<I", rom, DISPATCH_LITERAL)[0]
    if literal != ROM_BASE + TYPE_HANDLERS:
        raise ValueError(f"the dispatch loads 0x{literal:08X}, not the table")
    out = list(struct.unpack_from(f"<{TYPE_COUNT}I", rom, TYPE_HANDLERS))
    for kind, address in enumerate(out):
        if not (address & 1 and ROM_BASE < address < ROM_BASE + len(rom)):
            raise ValueError(f"type {kind}: 0x{address:08X} is not Thumb code")
    return [address & ~1 for address in out]


def thunk_target(rom: bytes, address: int) -> int | None:
    """Where ``push {lr} ; bl x ; pop {r1} ; bx r1`` goes; None if not one."""
    at = address - ROM_BASE
    words = [_halfword(rom, at + 2 * k) for k in range(len(THUNK))]
    if any(want is not None and got != want for got, want in zip(words, THUNK)):
        return None
    return thumb_call(rom, at + 2)


def spawn_call(rom: bytes, routine: int, span: int = HANDLER_SPAN) -> dict | None:
    """What a routine hands the spawner, if it calls it at all.

    Looked for: ``movs r2, #mode`` then ``bl spawner``; the test of the
    traffic cap; and ``0xFF`` stored in the record's transform slot.
    """
    at = routine - ROM_BASE
    words = [_halfword(rom, at + 2 * k) for k in range(span // 2)]

    def find(run: tuple) -> int | None:
        for k in range(len(words) - len(run) + 1):
            if tuple(words[k:k + len(run)]) == run:
                return k
        return None

    for k in range(1, len(words) - 1):
        if words[k] & 0xF800 != 0xF000 or words[k + 1] & 0xF800 != 0xF800:
            continue
        if thumb_call(rom, at + 2 * k) != ROM_BASE + SPAWNER:
            continue
        register, mode = namers.thumb_move(words[k - 1])
        if register != 2:
            raise ValueError("the spawner's third argument is not a constant")
        cap, slot = find(CAP_TEST), find(SLOT_STORE)
        if cap is None or slot is None:
            raise ValueError(f"0x{routine:08X} calls the spawner without "
                             "the cap test or the slot store")
        load = words[cap - 1]
        literal = ((at + 2 * (cap - 1) + 4) & ~3) + (load & 0xFF) * 4
        if (load & 0xF800 != 0x4800
                or struct.unpack_from("<I", rom, literal)[0] != TRAFFIC_CAP):
            raise ValueError("the cap is not read where the set-up stores it")
        return {"routine": routine, "mode": mode,
                "call_at": ROM_BASE + at + 2 * k,
                "slot_store_at": ROM_BASE + at + 2 * slot}
    return None


def spawn_point_types(rom: bytes) -> dict[int, dict]:
    """Record type -> the routine behind its thunk that calls the spawner."""
    out = {}
    for kind, handler in enumerate(type_handlers(rom)):
        target = thunk_target(rom, handler)
        if target is None:
            continue
        found = spawn_call(rom, target)
        if found:
            out[kind] = found
    if not out:
        raise ValueError("no record type reaches the spawner")
    return out


def spawner_stores(rom: bytes) -> dict:
    """What a new traffic record is given, from both branches' own stores."""
    _pinned(rom, SPAWNER_STORES, "the traffic spawner")
    table = namers.traffic_table(rom)
    return {"spawner": ROM_BASE + SPAWNER, "flags": TRAFFIC_FLAGS,
            "type": TRAFFIC_TYPE, "field": namers.TRAFFIC_SIZE_FIELD,
            "kinds": len(table),
            "mesh_numbers": [pair["mesh_number"] for pair in table],
            "assets": [pair["asset"] for pair in table]}


def walker_extras(rom: bytes) -> dict:
    """The slot the walker skips a mesh for, and the flag that widens its window."""
    for at, want in WALKER_EXTRAS.items():
        if not 0 <= at <= len(rom) - 4:
            raise ValueError(f"0x{at:06X} is outside the image")
        got = struct.unpack_from("<I", rom, at)[0]
        if got != want:
            raise ValueError(f"the walker: 0x{got:08X} at 0x{at:06X}, "
                             f"not 0x{want:08X}")
    return {"skipped_slot": SLOT_NONE, "slot_at": SLOT_AT,
            "own_window_flag": FLAG_OWN_WINDOW}


def parse_levels(raw: bytes) -> list[dict]:
    """The traffic levels: how many at once, how near, how often."""
    if len(raw) != LEVEL_COUNT * LEVEL_WORDS * 4:
        raise ValueError(f"{len(raw)} bytes is not {LEVEL_COUNT} levels")
    out = []
    for level in range(LEVEL_COUNT):
        words = struct.unpack_from(f"<{LEVEL_WORDS}i", raw, level * LEVEL_WORDS * 4)
        if not 0 <= words[0] <= 24 or min(words) < 0:
            raise ValueError(f"level {level}: {words} is not a traffic level")
        row = dict(zip(LEVEL_FIELDS, words))
        row["unread"] = list(words[len(LEVEL_FIELDS):])
        out.append(row)
    if out[0]["cap"] != 0:
        raise ValueError("level 0 is not the level without traffic")
    return out


def traffic_levels(rom: bytes) -> list[dict]:
    literal = struct.unpack_from("<I", rom, LEVELS_LITERAL)[0]
    if literal != ROM_BASE + LEVELS:
        raise ValueError(f"the set-up loads 0x{literal:08X}, not the levels")
    return parse_levels(rom[LEVELS:LEVELS + LEVEL_COUNT * LEVEL_WORDS * 4])


def placements(rom: bytes):
    """Every placement record of the 32 track groups: (group, bytes)."""
    for group in range(assets.TRACKS):
        table, header = (struct.unpack_from(
            "<I", rom, assets.GATE_DIRECTORY + 4 * (group * assets.GATE_GROUP + k)
        )[0] - ROM_BASE for k in (0, 3))
        count = struct.unpack_from("<8H", rom, header)[2]
        for k in range(count):
            at = table + k * assets.PLACEMENT_SIZE
            yield group, rom[at:at + assets.PLACEMENT_SIZE]


def census_placements(records, point_types) -> dict:
    """Spawn points among placements, and what else is numbered past the bank."""
    by_type, by_number, others = Counter(), Counter(), Counter()
    groups, paths_twice = Counter(), 0
    seen_paths = set()
    for group, record in records:
        if len(record) != ENTITY:
            raise ValueError(f"a placement of {len(record)} bytes")
        kind = struct.unpack_from("<H", record, namers.TYPE_AT)[0]
        flags = struct.unpack_from("<H", record, namers.FLAGS_AT)[0]
        number = struct.unpack_from("<h", record, namers.MESH_AT)[0]
        if kind in point_types:
            by_type[kind] += 1
            by_number[number] += 1
            groups[group] += 1
            path = (group, struct.unpack_from("<H", record, PATH_AT)[0])
            paths_twice += path in seen_paths
            seen_paths.add(path)
        elif number > namers.OBJECT_COUNT and not flags & namers.FLAG_SECTOR:
            others[(kind, number)] += 1
    return {"spawn_points": sum(by_type.values()),
            "by_type": dict(sorted(by_type.items())),
            "by_mesh_number": dict(sorted(by_number.items())),
            "by_group": dict(sorted(groups.items())),
            "paths_named_twice": paths_twice,
            "other_records_past_the_bank": dict(sorted(others.items()))}


def static_report(rom: bytes) -> dict:
    points = spawn_point_types(rom)
    found = census_placements(placements(rom), points)
    return {"type_handlers_at": ROM_BASE + TYPE_HANDLERS,
            "spawn_point_types": points, "spawner": spawner_stores(rom),
            "walker": walker_extras(rom), "pool": pool_allocations(rom),
            "menu_world": menu_world(rom),
            "levels": traffic_levels(rom), "placements": found,
            "tracks_with_none": [g for g in range(assets.TRACKS)
                                 if g not in found["by_group"]]}


# ------------------------------------------------------------- the records

def read_record(record: bytes) -> dict:
    """The fields of one live entity record this census looks at."""
    if len(record) != ENTITY:
        raise ValueError(f"an entity record is {ENTITY} bytes, not {len(record)}")
    word = lambda fmt, at: struct.unpack_from(fmt, record, at)[0]  # noqa: E731
    return {"type": word("<H", namers.TYPE_AT), "flags": word("<H", namers.FLAGS_AT),
            "mesh_number": word("<h", namers.MESH_AT),
            "asset": word("<H", namers.ASSET_AT),
            "field": word("<h", namers.SIZE_AT), "kind": word("<h", namers.KIND_AT),
            "slot": record[SLOT_AT], "path": word("<H", PATH_AT),
            "mode": word("<H", MODE_AT),
            "second": word("<h", namers.SECOND_AT),
            "x": word("<i", X_AT), "z": word("<i", Z_AT)}


class Census:
    """What the records of one race were, frame by frame."""

    def __init__(self, point_types) -> None:
        self.point_types = set(point_types)
        self.frames = 0
        self.classes: dict[tuple, dict] = {}
        self.kinds: Counter = Counter()
        self.traffic_flags: Counter = Counter()
        self.spawns: list[dict] = []
        self.points: dict[int, dict] = {}
        self.seconds: Counter = Counter()
        self._was: dict[int, tuple] = {}

    def add(self, frame: int, records: list[dict], first_node=None) -> None:
        """One frame. ``first_node(path)`` gives a path's first node."""
        self.frames += 1
        for index, r in enumerate(records):
            if r["type"] == TRAFFIC_TYPE:
                self.kinds[(r["kind"], r["mesh_number"], r["asset"], r["field"])] += 1
                self.traffic_flags[r["flags"] & ~FLAG_DRAWN] += 1
                now = (r["type"], r["kind"], r["path"])
                if self._was.get(index) != now:
                    node = first_node(r["path"]) if first_node else None
                    self.spawns.append({
                        "frame": frame, "record": index, "kind": r["kind"],
                        "path": r["path"], "mode": r["mode"],
                        "at": [r["x"], r["z"]],
                        "on_first_node": (node is not None and
                                          (r["x"], r["z"]) == (node[0] << 8, node[1] << 8)),
                        "points_on_path": sorted(
                            i for i, p in enumerate(records)
                            if p["type"] in self.point_types
                            and p["path"] == r["path"])})
                self._was[index] = now
            else:
                self._was[index] = (r["type"],)
            if r["type"] in self.point_types:
                point = self.points.setdefault(index, {
                    "type": r["type"], "mesh_number": r["mesh_number"],
                    "path": r["path"], "frames": 0, "slot_none": 0, "drawn": 0})
                point["frames"] += 1
                point["slot_none"] += r["slot"] == SLOT_NONE
                point["drawn"] += bool(r["flags"] & FLAG_DRAWN)
            if r["second"] and not r["flags"] & namers.FLAG_SECTOR:
                self.seconds[(r["type"], r["mesh_number"], r["second"])] += 1
            if r["mesh_number"] == 0 and r["asset"] == 0:
                continue
            key = (r["type"], r["flags"] & ~FLAG_DRAWN, r["mesh_number"], r["asset"])
            entry = self.classes.setdefault(key, {"frames": 0, "drawn": 0,
                                                  "records": set()})
            entry["frames"] += 1
            entry["drawn"] += bool(r["flags"] & FLAG_DRAWN)
            entry["records"].add(index)

    def report(self) -> dict:
        return {
            "frames": self.frames,
            "classes": [
                {"type": k[0], "flags": k[1], "mesh_number": k[2], "asset": k[3],
                 "record_frames": v["frames"], "marked_drawn": v["drawn"],
                 "records": sorted(v["records"])}
                for k, v in sorted(self.classes.items())],
            "traffic": {
                "record_frames": sum(self.kinds.values()),
                "flags": {str(k): v for k, v in sorted(self.traffic_flags.items())},
                "kinds": [{"kind": k[0], "mesh_number": k[1], "asset": k[2],
                           "field": k[3], "record_frames": v}
                          for k, v in sorted(self.kinds.items())],
                "spawns": self.spawns,
                "spawns_on_a_first_node": sum(s["on_first_node"] for s in self.spawns),
                "spawns_with_a_point_on_the_path": sum(
                    bool(s["points_on_path"]) for s in self.spawns)},
            "spawn_points": [dict(record=i, **p) for i, p in sorted(self.points.items())],
            "second_objects": [
                {"type": k[0], "mesh_number": k[1], "second": k[2],
                 "record_frames": v} for k, v in sorted(self.seconds.items())],
        }


def race(image: Path, points: int, frames: int, point_types) -> dict:
    """Drive MAIN STREET DRAG 1 once and read every record, every frame."""
    import drive_career as career
    import drive_front_end as front
    import nfs_runtime as rt
    import probe_far_rule as far

    core = far.standing_race(image, points)
    driver = front.Driver(core, rt, None)
    watch = career.Watch(core, rt)
    throttle = 1 << rt.KEYS[front.THROTTLE]
    gear = 1 << rt.KEYS[front.SHIFT]
    census = Census(point_types)
    seen = {"packed": Counter(), "level": Counter(), "cap": Counter(),
            "reach_squared": Counter(), "reload": Counter(), "live": Counter(),
            "kinds": Counter(), "records": Counter()}
    keys = throttle
    for n in range(frames):
        if n > THROTTLE_FROM and n % GAUGE_EVERY == 0:
            pixels, width, _ = driver.frame("gauge")
            keys = throttle
            if (driver.is_race(pixels, width)
                    and driver.gauge_fill(pixels, width) >= front.SHIFT_AT):
                keys |= gear
        rt.run_frames(core, 1, keys if n > THROTTLE_FROM else 0)
        context = core.read(CONTEXT, 0x100)
        base, paths, nodes = (struct.unpack_from("<I", context, at)[0]
                              for at in (ENTITIES_AT, PATHS_AT, NODES_AT))
        if not 0x02000000 <= base < 0x02040000:
            continue
        count = sum(struct.unpack_from("<2H", context, RECORD_COUNTS_AT))
        if not 0 < count <= MAX_RECORDS:
            continue
        blob = core.read(base, count * ENTITY)
        records = [read_record(blob[i * ENTITY:(i + 1) * ENTITY])
                   for i in range(count)]

        def first_node(path: int):
            _count, _pad, first = struct.unpack(
                "<HHI", core.read(paths + PATH_RECORD * path, PATH_RECORD))
            return struct.unpack("<2i", core.read(nodes + NODE_RECORD * first, 8))

        census.add(n, records, first_node)
        if any(r["mesh_number"] > 0 and r["type"] == 0 for r in records[:1]):
            seen["packed"][watch.byte(GAME_CONTEXT_PACKED)] += 1
            seen["cap"][core.read(TRAFFIC_CAP, 1)[0]] += 1
            seen["live"][core.read(TRAFFIC_LIVE, 1)[0]] += 1
            seen["records"][count] += 1
            for name, at in (("level", TRAFFIC_LEVEL), ("reach_squared", TRAFFIC_REACH),
                             ("reload", TRAFFIC_RELOAD),
                             ("kinds", namers.TRAFFIC_KINDS_VARIABLE)):
                seen[name][struct.unpack("<I", core.read(at, 4))[0]] += 1
    core.lib.retro_unload_game()
    core.lib.retro_deinit()
    out = census.report()
    out["points"] = points
    out["race_frames"] = sum(seen["packed"].values())
    out["globals"] = {name: {str(k): v for k, v in sorted(count.items())}
                      for name, count in seen.items()}
    return out


# ------------------------------------------------------- every track group

def calls_to(rom: bytes, target: int, end: int = CODE_END) -> list[int]:
    """The ROM offsets of every Thumb ``bl`` that reaches a ROM offset."""
    if not 0 < end <= len(rom) - 2:
        raise ValueError(f"0x{end:X} is outside the image")
    out = []
    words = struct.unpack_from(f"<{end // 2 + 1}H", rom, 0)
    for k in range(end // 2):
        high, low = words[k], words[k + 1]
        if high & 0xF800 != 0xF000 or low & 0xF800 != 0xF800:
            continue
        offset = (high & 0x7FF) << 12 | (low & 0x7FF) << 1
        if offset & 0x400000:
            offset -= 0x800000
        if 2 * k + 4 + offset == target:
            out.append(2 * k)
    return out


def pool_allocations(rom: bytes) -> dict:
    """Who can build a record at run time, and with which mesh number.

    The allocator is checked at the words that make it walk the pool; its
    callers are every ``bl`` to it below the asset bank; and each caller but
    the traffic spawner is followed by ``strh rX, [rY, #0x36]``.
    """
    _pinned(rom, ALLOCATOR_WORDS, "the record allocator")
    if struct.pack("<I", ROM_BASE + ALLOCATOR + 1) in rom:
        raise ValueError("a pointer to the allocator is stored somewhere: "
                         "it may be called through a table")
    callers = calls_to(rom, ALLOCATOR)
    if callers != sorted(POOL_ALLOCATIONS):
        raise ValueError("the allocator is called from "
                         f"{[hex(c) for c in callers]}")
    if not SPAWNER <= callers[0] < SPAWNER + 0x60C:
        raise ValueError("the first caller is not the traffic spawner")
    for site, store in POOL_ALLOCATIONS.items():
        if store is None:
            continue
        word = _halfword(rom, store)
        if word & 0xFFC0 != 0x86C0 or not site < store < site + 0x60:
            raise ValueError(f"0x{word:04X} at 0x{store:06X} does not store "
                             "a mesh number")
    return {"allocator": ROM_BASE + ALLOCATOR,
            "pool_from_at": RECORD_COUNTS_AT, "pool_size_at": RECORD_COUNTS_AT + 2,
            "callers": [ROM_BASE + c for c in callers],
            "traffic_spawner_call": ROM_BASE + callers[0],
            "zero_mesh_number_stores": [ROM_BASE + s for s in
                                        POOL_ALLOCATIONS.values() if s]}

def send_track(rom: bytes, target: int, source: int) -> tuple[bytes, int]:
    """A copy of the image on which ``target``'s race runs ``source``'s track.

    Two tables are touched and nothing else, as ``probe_landmark_scale`` does
    for the attract race: ``target``'s group in the gate directory takes
    ``source``'s five pointers, and the record of ``target``'s scene in the
    scene table takes the record of ``source``'s scene. Returns the copy and
    the scene now loaded.
    """
    import extract_track as track

    for group in (target, source):
        if not 0 <= group < assets.TRACKS:
            raise ValueError(f"track group {group} is outside "
                             f"0..{assets.TRACKS - 1}")
    scenes = [track.track_scene(rom, track.track_header(rom, group))
              for group in (target, source)]
    if min(scenes) < 0:
        raise ValueError(f"groups {target} and {source} name scenes {scenes}")
    out = bytearray(rom)
    to = assets.GATE_DIRECTORY + target * GROUP_BYTES
    at = assets.GATE_DIRECTORY + source * GROUP_BYTES
    out[to:to + GROUP_BYTES] = rom[at:at + GROUP_BYTES]
    table = track.SCENE_TABLE
    size = table["record_size"]
    to = table["start"] + scenes[0] * size
    at = table["start"] + scenes[1] * size
    out[to:to + size] = rom[at:at + size]
    return bytes(out), scenes[1]


def track_pointer(rom: bytes, group: int) -> int:
    """The first directory pointer of a group: what RAM holds while it runs."""
    if not 0 <= group < assets.TRACKS:
        raise ValueError(f"track group {group} is outside 0..{assets.TRACKS - 1}")
    return struct.unpack_from(
        "<I", rom, assets.GATE_DIRECTORY + group * GROUP_BYTES)[0]


def placed_classes(records) -> set[tuple]:
    """(type, mesh number, asset) of the placements that name a mesh number.

    A record with the sector flag holds a sector in that column and is left
    out, here and in ``compare_classes``. So is a record with neither a mesh
    number nor an asset, which the census does not class either.
    """
    out = set()
    for record in records:
        if len(record) != ENTITY:
            raise ValueError(f"a placement of {len(record)} bytes")
        flags = struct.unpack_from("<H", record, namers.FLAGS_AT)[0]
        if flags & namers.FLAG_SECTOR:
            continue
        key = (struct.unpack_from("<H", record, namers.TYPE_AT)[0],
               struct.unpack_from("<h", record, namers.MESH_AT)[0],
               struct.unpack_from("<H", record, namers.ASSET_AT)[0])
        if key[1:] != (0, 0):
            out.add(key)
    return out


def compare_classes(live: list[dict], placed: set[tuple],
                    wanted=WANTED, seconds=()) -> dict:
    """What a race's live classes add to the track's own placements.

    ``live`` is ``Census.report()["classes"]``. A class is "built" when no
    placement of the track has its type, mesh number and asset: something
    wrote that record after the table was copied. ``seconds`` is the
    report's ``second_objects``: the walker draws ``+0x64`` as an object too,
    0-based, so a wanted object is looked for there as well.
    """
    seen = {}
    for row in live:
        if row["flags"] & namers.FLAG_SECTOR:
            continue
        key = (row["type"], row["mesh_number"], row["asset"])
        entry = seen.setdefault(key, [0, set()])
        entry[0] += row["record_frames"]
        entry[1].update(row["records"])
    numbers = sorted({key[1] for key in seen})
    objects = sorted({abs(row["second"]) for row in seconds})
    return {"mesh_numbers": numbers,
            "second_objects": objects,
            "wanted_second_objects": [n for n in objects if n + 1 in wanted],
            "built": [{"type": k[0], "mesh_number": k[1], "asset": k[2],
                       "record_frames": v[0], "records": sorted(v[1])}
                      for k, v in sorted(seen.items()) if k not in placed],
            "placed_and_live": sum(1 for k in seen if k in placed),
            "placed_never_live": sorted(placed - set(seen)),
            "wanted_seen": [n for n in numbers if n in wanted]}


def track_census(image: Path, mode: str, frames: int, point_types,
                 pointer: int) -> dict:
    """One race on the image as it is: every record, every frame.

    ``mode`` is ``race`` -- the career's drag event, driven -- or ``attract``,
    the race the title screen falls into, which drives itself. ``pointer`` is
    the directory pointer RAM must hold for the frame to count.
    """
    import drive_front_end as front
    import nfs_runtime as rt
    import probe_car_atlas_map as probe
    import probe_far_rule as far

    if mode == "race":
        core = far.standing_race(image)
        driver = front.Driver(core, rt, None)
        throttle = 1 << rt.KEYS[front.THROTTLE]
        gear = 1 << rt.KEYS[front.SHIFT]
    elif mode == "attract":
        core, _ = rt.open_core(image, "")
        for _label, key, idle in probe.SCRIPT[:-1]:
            if key:
                rt.tap(core, key)
            rt.run_frames(core, idle)
        driver = None
    else:
        raise ValueError(f"mode {mode!r} is neither race nor attract")
    census = Census(point_types)
    seen = {"cap": Counter(), "live": Counter(), "placed": Counter(),
            "pool": Counter()}
    other_track = 0
    keys = throttle if driver else 0
    for n in range(frames):
        if driver and n > THROTTLE_FROM and n % GAUGE_EVERY == 0:
            pixels, width, _ = driver.frame("gauge")
            keys = throttle
            if (driver.is_race(pixels, width)
                    and driver.gauge_fill(pixels, width) >= front.SHIFT_AT):
                keys |= gear
        rt.run_frames(core, 1, keys if n > THROTTLE_FROM else 0)
        context = core.read(CONTEXT, 0x100)
        base = struct.unpack_from("<I", context, ENTITIES_AT)[0]
        placed, pool = struct.unpack_from("<2H", context, RECORD_COUNTS_AT)
        count = placed + pool
        if not (0x02000000 <= base < 0x02040000 and 0 < count <= MAX_RECORDS):
            continue
        if struct.unpack("<I", core.read(TRACK_POINTER_IN_RAM, 4))[0] != pointer:
            other_track += 1            # a menu's own world, or the wrong track
            continue
        blob = core.read(base, count * ENTITY)
        census.add(n, [read_record(blob[i * ENTITY:(i + 1) * ENTITY])
                       for i in range(count)])
        seen["cap"][core.read(TRAFFIC_CAP, 1)[0]] += 1
        seen["live"][core.read(TRAFFIC_LIVE, 1)[0]] += 1
        seen["placed"][placed] += 1
        seen["pool"][pool] += 1
    core.lib.retro_unload_game()
    core.lib.retro_deinit()
    got = census.report()
    return {"mode": mode, "frames": got["frames"],
            "frames_on_another_track": other_track,
            "placed_records": sorted(seen["placed"]),
            "pool_records": sorted(seen["pool"]),
            "cap": {str(k): v for k, v in sorted(seen["cap"].items())},
            "most_live": max(seen["live"], default=0),
            "classes": got["classes"],
            "traffic_kinds": sorted({row["kind"] for row in got["traffic"]["kinds"]}),
            "traffic_flags": got["traffic"]["flags"],
            "second_object_rows": got["second_objects"],
            "spawns": len(got["traffic"]["spawns"])}


def summarise_tracks(rows: list[dict]) -> dict:
    """Over every group and mode: what was live, what was built, what was not."""
    out = {}
    for mode in sorted({row["mode"] for row in rows}):
        mine = [row for row in rows if row["mode"] == mode]
        built = Counter()
        in_pool: set[tuple] = set()
        past: dict[tuple, list[int]] = {}
        for row in mine:
            for cls in row["built"]:
                key = (cls["type"], cls["mesh_number"], cls["asset"])
                built[key] += 1
                if any(index >= row.get("placements", 0)
                       for index in cls.get("records", [])):
                    in_pool.add(key)
            for cls in row.get("classes", []):
                if (cls["mesh_number"] > namers.OBJECT_COUNT
                        and not cls["flags"] & namers.FLAG_SECTOR):
                    entry = past.setdefault((cls["type"], cls["mesh_number"]),
                                            [0, 0])
                    entry[0] += cls["record_frames"]
                    entry[1] += cls["marked_drawn"]
        out[mode] = {
            "groups": len(mine),
            "groups_with_records": sum(1 for row in mine if row["frames"]),
            "fewest_frames": min((row["frames"] for row in mine), default=0),
            "frames": sum(row["frames"] for row in mine),
            "mesh_numbers": sorted({n for row in mine for n in row["mesh_numbers"]}),
            "wanted_seen": sorted({n for row in mine for n in row["wanted_seen"]}),
            "second_objects": sorted({n for row in mine
                                      for n in row.get("second_objects", [])}),
            "wanted_second_objects": sorted({
                n for row in mine for n in row.get("wanted_second_objects", [])}),
            "groups_with_traffic": sorted(row["group"] for row in mine
                                          if row["spawns"]),
            "traffic_kinds": sorted({k for row in mine for k in row["traffic_kinds"]}),
            "traffic_flags": sorted({k for row in mine for k in row["traffic_flags"]}),
            "built": [{"type": k[0], "mesh_number": k[1], "asset": k[2],
                       "groups": v, "in_the_pool": k in in_pool}
                      for k, v in sorted(built.items())],
            "array_is_placements_then_pool": all(
                row.get("placed_records") == [row.get("placements")]
                and row.get("pool_records") == [POOL_RECORDS]
                for row in mine if row["frames"]),
            "past_the_bank": [{"type": k[0], "mesh_number": k[1],
                               "record_frames": v[0], "marked_drawn": v[1]}
                              for k, v in sorted(past.items())],
            "placed_never_live": sum(len(row["placed_never_live"]) for row in mine)}
    return out


def census_all_tracks(rom: bytes, work: Path, groups, modes, point_types) -> dict:
    by_group: dict[int, list[bytes]] = {}
    for group, record in placements(rom):
        by_group.setdefault(group, []).append(record)
    rows = []
    for mode in modes:
        target, frames = MODES[mode]
        for source in groups:
            data, scene = send_track(rom, target, source)
            image = work / f"bnfe_track_{mode}_{source}.gba"
            image.write_bytes(data)
            try:
                got = track_census(image, mode, frames, point_types,
                                   track_pointer(rom, source))
            finally:
                for left in work.glob(f"bnfe_track_{mode}_{source}.*"):
                    left.unlink(missing_ok=True)
            got.update(group=source, scene=scene,
                       placements=len(by_group.get(source, [])))
            got.update(compare_classes(
                got["classes"], placed_classes(by_group.get(source, [])),
                seconds=got["second_object_rows"]))
            rows.append(got)
            print(f"  {mode:7} group {source:2} scene {scene}: "
                  f"{got['frames']:4} frames, {got['spawns']:2} spawns, "
                  f"numbers {got['mesh_numbers']}, built "
                  f"{[(b['type'], b['mesh_number'], b['asset']) for b in got['built']]}"
                  f"{' WANTED ' + str(got['wanted_seen']) if got['wanted_seen'] else ''}",
                  flush=True)
    return {"wanted": list(WANTED), "rows": rows, "summary": summarise_tracks(rows)}


# ------------------------------------------------------ the front end's world

def menu_world(rom: bytes) -> dict:
    """The group in front of group 0: the world the menus stand a car in."""
    if not 0 <= MENU_GROUP <= len(rom) - GROUP_BYTES:
        raise ValueError("the gate directory is outside the image")
    pointers = struct.unpack_from("<5I", rom, MENU_GROUP)
    table, header_at = pointers[0] - ROM_BASE, pointers[3] - ROM_BASE
    if not (0 < table < len(rom) and 0 < header_at <= len(rom) - 16):
        raise ValueError(f"no group in front of group 0: {pointers}")
    header = struct.unpack_from("<8H", rom, header_at)
    count = header[2]
    if not 0 < count <= 64 or table + count * ENTITY > len(rom):
        raise ValueError(f"the group declares {count} placements")
    records = [read_record(rom[table + k * ENTITY:table + (k + 1) * ENTITY])
               for k in range(count)]
    return {"group_at": ROM_BASE + MENU_GROUP, "pointer": pointers[0],
            "null_pointers": [k for k, value in enumerate(pointers) if not value],
            "sectors": header[0], "boundary_edges": header[1],
            "placements": [{key: r[key] for key in
                            ("type", "flags", "mesh_number", "asset", "field")}
                           for r in records]}


def models_in(records: list[dict], placed: int) -> list[tuple]:
    """Every model a frame's records name: by mesh number or as second object.

    One tuple a record: where it lives (``slot`` among the placements,
    ``pool`` after them), its type, mesh number, asset and second object.
    The second object is the walker's ``+0x64``: an object index, 0-based,
    drawn with the first, before it when negative. Sector records are left
    out, and so is a record that names neither.
    """
    if not 0 <= placed <= len(records):
        raise ValueError(f"{placed} placements in {len(records)} records")
    out = []
    for index, r in enumerate(records):
        if r["flags"] & namers.FLAG_SECTOR:
            continue
        if r["mesh_number"] or r["second"]:
            out.append(("slot" if index < placed else "pool", r["type"],
                        r["mesh_number"], r["asset"], r["second"]))
    return out


class Observer:
    """Reads the world after every frame a walk runs, whoever runs it.

    The walks of this project all step the core through
    ``nfs_runtime.run_frames``; while ``watch`` is open that function runs one
    frame at a time and hands each to ``see``. Nothing is written.
    """

    def __init__(self) -> None:
        self.walk = ""
        self.rows: dict[str, dict] = {}

    def add(self, pointer: int | None, records: list[dict], placed: int) -> None:
        """One frame: the track pointer, or None when no world is loaded."""
        row = self.rows.setdefault(self.walk, {"frames": 0, "worlds": Counter(),
                                               "models": {}})
        row["frames"] += 1
        row["worlds"][pointer] += 1
        if pointer is None:
            return
        drawn = {index for index, r in enumerate(records)
                 if r["flags"] & FLAG_DRAWN}
        for index, r in enumerate(records):
            for key in models_in([r], 1 if index < placed else 0):
                entry = row["models"].setdefault((pointer,) + key, [0, 0])
                entry[0] += 1
                entry[1] += index in drawn

    def see(self, core) -> None:
        context = core.read(CONTEXT, 0x100)
        base = struct.unpack_from("<I", context, ENTITIES_AT)[0]
        placed, pool = struct.unpack_from("<2H", context, RECORD_COUNTS_AT)
        count = placed + pool
        if not (0x02000000 <= base < 0x02040000 and 0 < count <= MAX_RECORDS):
            self.add(None, [], 0)
            return
        pointer = struct.unpack("<I", core.read(TRACK_POINTER_IN_RAM, 4))[0]
        blob = core.read(base, count * ENTITY)
        self.add(pointer, [read_record(blob[i * ENTITY:(i + 1) * ENTITY])
                           for i in range(count)], placed)

    def watch(self, runtime):
        import contextlib

        @contextlib.contextmanager
        def patched():
            real = runtime.run_frames

            def one_at_a_time(core, count, keys=0):
                for _ in range(count):
                    real(core, 1, keys)
                    self.see(core)

            runtime.run_frames = one_at_a_time
            try:
                yield self
            finally:
                runtime.run_frames = real
        return patched()

    def report(self, menu_pointer: int = MENU_POINTER, wanted=WANTED) -> dict:
        walks = []
        numbers, seconds = set(), set()
        for name, row in self.rows.items():
            models = [{"world": "menu" if k[0] == menu_pointer else f"0x{k[0]:08X}",
                       "where": k[1], "type": k[2], "mesh_number": k[3],
                       "asset": k[4], "second": k[5],
                       "frames": v[0], "marked_drawn": v[1]}
                      for k, v in sorted(row["models"].items())]
            for model in models:
                if model["world"] == "menu":
                    numbers.add(model["mesh_number"])
                    seconds.add(abs(model["second"]))
            walks.append({
                "walk": name, "frames": row["frames"],
                "menu_frames": row["worlds"].get(menu_pointer, 0),
                "frames_without_a_world": row["worlds"].get(None, 0),
                "other_worlds": {f"0x{k:08X}": v for k, v in row["worlds"].items()
                                 if k not in (None, menu_pointer)},
                "models": models})
        numbers.discard(0)
        seconds.discard(0)
        return {"walks": walks,
                "menu_frames": sum(w["menu_frames"] for w in walks),
                "menu_mesh_numbers": sorted(numbers),
                "menu_second_objects": sorted(seconds),
                "menu_models_in_the_pool": sum(
                    1 for w in walks for m in w["models"]
                    if m["world"] == "menu" and m["where"] == "pool"),
                "wanted_seen": sorted(n for n in numbers if n in wanted),
                "wanted_second_objects": sorted(n for n in seconds
                                                if n + 1 in wanted)}


def menu_walks(names=None) -> dict:
    """The walks of the front end this project already has, by name.

    Each takes the image's path and an observer, runs to its end and closes
    the core. ``purchase`` is the new profile's car-purchase screen and the
    cars it offers; ``vinyls`` and ``paints`` buy the car and go through
    GARAGE, UPGRADE and VISUAL; ``aero0`` to ``aero5`` open the six
    AERODYNAMICS part kinds; ``career-garage`` is the career's own garage on
    a planted save; ``career-event`` is the career's menus down to the drag
    event's start; ``quick-race`` is the quick race from its mode list into
    a race.
    """
    import drive_career as career
    import drive_front_end as front
    import nfs_runtime as rt
    import probe_car_atlas_map as probe
    import probe_far_rule as far

    def fresh(image):
        core, _ = rt.open_core(image, "")
        for _label, key, idle in probe.SCRIPT[:-1]:
            if key:
                rt.tap(core, key)
            rt.run_frames(core, idle)
        for key, idle, hold in probe.GARAGE_WALK:
            if key:
                rt.tap(core, key, hold=hold)
            rt.run_frames(core, idle)
        return core

    def close(core):
        core.lib.retro_unload_game()
        core.lib.retro_deinit()

    def nexts(core, step, count):
        key, idle, hold = step
        for _ in range(count):
            rt.tap(core, key, hold=hold)
            rt.run_frames(core, idle)

    def purchase(image):
        core = fresh(image)
        nexts(core, probe.GARAGE_NEXT, MENU_NEXTS["purchase"])
        close(core)

    def visual(walk, count):
        def run(image):
            core = fresh(image)
            for key, idle, hold in walk:
                rt.tap(core, key, hold=hold)
                rt.run_frames(core, idle)
            nexts(core, probe.VINYL_NEXT, count)
            close(core)
        return run

    def aero(part):
        def run(image):
            core = fresh(image)
            probe.walk_to_aero(core, part, MENU_NEXTS["aero"])
            close(core)
        return run

    def career_garage(image):
        import decode_save as save
        career.race(image, 10, 8, 1023, None, 0, True, save.OWNS_A_CAR_MILES)

    def career_event(image):
        core = far.standing_race(image)
        rt.run_frames(core, 60)
        close(core)

    def quick_race(image):
        front.run(image, 0, ["w0", "w6"], (), None, race=1)

    walks = {"purchase": purchase,
             "vinyls": visual(probe.VINYL_WALK, MENU_NEXTS["vinyls"]),
             "paints": visual(probe.PAINT_WALK, MENU_NEXTS["paints"]),
             **{f"aero{part}": aero(part) for part in range(len(probe.AERO_PARTS))},
             "career-garage": career_garage, "career-event": career_event,
             "quick-race": quick_race}
    if names:
        unknown = [name for name in names if name not in walks]
        if unknown:
            raise ValueError(f"no walk named {unknown}; there are {sorted(walks)}")
        walks = {name: walks[name] for name in names}
    return walks


def census_menus(rom: bytes, work: Path, names=None) -> dict:
    import nfs_runtime as rt

    observer = Observer()
    for name, walk in menu_walks(names).items():
        image = work / f"bnfe_menu_{name}.gba"
        image.write_bytes(rom)
        observer.walk = name
        print("walking", name, flush=True)
        try:
            with observer.watch(rt):
                walk(image)
        finally:
            for left in work.glob(f"bnfe_menu_{name}.*"):
                left.unlink(missing_ok=True)
    return observer.report()


GARAGE_NEXT = ("RIGHT", 150, 10)   # the next entry of the career garage's list
GARAGE_PROGRESS = (8, 60, 127)     # the car progress planted, one walk each
GARAGE_FLAG_OWN_PIXELS = 0x08      # a car's record has it; the question mark's not


def expected_garage_model(rom: bytes, entry: dict) -> tuple[int, int]:
    """The mesh number and asset an entry of the car list should hold."""
    import extract_models

    if entry["question_mark"]:
        mark = namers.question_mark(rom)
        return mark["mesh_number"], mark["asset"]
    car = extract_models.read_cars(rom)[entry["car"]]
    return car["object_hi"] + 1, car["asset_id"]


def garage_cars(rom: bytes, work: Path, progress: int, points: int = 1023) -> dict:
    """EXP-0017: the career garage's car list, read at each of its 18 entries.

    A planted career, the walk to the garage, then RIGHT eighteen times. At
    each entry the one model record of the menu's world is read and held
    against ``read_mesh_namers.garage_entries`` for the progress planted;
    every frame of the walk goes through an ``Observer`` as well.
    """
    import drive_career as career
    import nfs_runtime as rt
    import probe_far_rule as far

    image = work / "bnfe_garage.gba"
    image.write_bytes(rom)
    entries = namers.garage_entries(rom, progress, points)
    observer = Observer()
    observer.walk = f"career-cars-{progress}"
    steps = []
    try:
        with observer.watch(rt):
            core, driver = far.career_top(image, points, progress)
            career.walk(driver, rt, core, career.TO_THE_GARAGE)
            game = struct.unpack("<I", core.read(GAME_CONTEXT_POINTER, 4))[0]
            read_progress = core.read(game + namers.CONTEXT_PROGRESS, 1)[0]
            first = None
            for step in range(namers.GARAGE_ENTRIES + 1):
                if step:
                    key, idle, hold = GARAGE_NEXT
                    rt.tap(core, key, hold=hold)
                    rt.run_frames(core, idle)
                context = core.read(CONTEXT, 0x100)
                base = struct.unpack_from("<I", context, ENTITIES_AT)[0]
                placed, pool = struct.unpack_from("<2H", context, RECORD_COUNTS_AT)
                blob = core.read(base, (placed + pool) * ENTITY)
                records = [read_record(blob[i * ENTITY:(i + 1) * ENTITY])
                           for i in range(placed + pool)]
                models = [r for r in records if r["mesh_number"] or r["second"]]
                if len(models) != 1:
                    raise SystemExit(f"step {step}: {len(models)} model records")
                model = models[0]
                if first is None:
                    # the list opens on the profile's own car: find its entry
                    first = next(e["entry"] for e in entries
                                 if expected_garage_model(rom, e)
                                 == (model["mesh_number"], model["asset"]))
                entry = entries[(first + step) % namers.GARAGE_ENTRIES]
                want = expected_garage_model(rom, entry)
                steps.append({
                    "step": step, "entry": entry["entry"], "car": entry["car"],
                    "lock": entry["lock"], "unlocked": entry["unlocked"],
                    "question_mark_expected": entry["question_mark"],
                    "screen": core.read(namers.SCREEN_BYTE, 1)[0],
                    "mesh_number": model["mesh_number"], "asset": model["asset"],
                    "flags": model["flags"], "second": model["second"],
                    "as_expected": (model["mesh_number"], model["asset"]) == want,
                    "own_pixels": bool(model["flags"] & GARAGE_FLAG_OWN_PIXELS),
                })
            core.lib.retro_unload_game()
            core.lib.retro_deinit()
    finally:
        for left in work.glob("bnfe_garage.*"):
            left.unlink(missing_ok=True)
    return {"progress_planted": progress, "progress_read": read_progress,
            "points": points, "steps": steps,
            "summary": summarise_garage(steps),
            "census": observer.report()}


def summarise_garage(steps: list[dict]) -> dict:
    """The totals of one walk through the car list."""
    marks = [s for s in steps[:-1] if s["mesh_number"] == namers.QUESTION_MARK["object"] + 1]
    return {
        "entries_read": len(steps),
        "entries_as_expected": sum(1 for s in steps if s["as_expected"]),
        "the_list_comes_back_to_its_first_entry":
            len(steps) > 1 and steps[0]["entry"] == steps[-1]["entry"]
            and (steps[0]["mesh_number"], steps[0]["asset"])
            == (steps[-1]["mesh_number"], steps[-1]["asset"]),
        "question_marks": len(marks),
        "cars_behind_them": [s["car"] for s in marks],
        "question_marks_with_their_own_pixels": sum(1 for s in marks if s["own_pixels"]),
        "cars_shown": sum(1 for s in steps[:-1]
                          if s["mesh_number"] != namers.QUESTION_MARK["object"] + 1),
        "locked_cars_shown_as_cars": [s["car"] for s in steps[:-1]
                                      if not s["unlocked"] and not s["question_mark_expected"]],
        "screens": sorted({s["screen"] for s in steps}),
    }


# --- EXP-0019: the garage's PERFORMANCE menu (model spec section 8dk) -------
#
# The ten categories of the PERFORMANCE list, in order, as read off the
# screen; each opens a page of three or four parts with their choices.
PERFORMANCE_CATEGORIES = ("EXHAUST", "ENGINE", "DRIVETRAIN", "CHASSIS",
                          "RIMS & TIRES", "TURBO", "SUSPENSION", "BRAKES",
                          "CONTROLS", "NITROUS")
PERFORMANCE_PARTS = 4              # rows stepped on a category's page
PERFORMANCE_CHOICES = 3            # presses of RIGHT on each row
MENU_STEP = 150                    # frames left after a key
UPGRADE_CARS = 4                   # cars of the list whose upgrade menu is opened


class ScreenObserver(Observer):
    """An observer that also files every frame under the front end's screen."""

    def __init__(self) -> None:
        super().__init__()
        self.screens: dict[int, dict] = {}

    def see(self, core) -> None:
        super().see(core)
        screen = core.read(namers.SCREEN_BYTE, 1)[0]
        row = self.screens.setdefault(screen, {"frames": 0, "frames_with_records": 0,
                                               "models": Counter()})
        row["frames"] += 1
        context = core.read(CONTEXT, 0x100)
        base = struct.unpack_from("<I", context, ENTITIES_AT)[0]
        placed, pool = struct.unpack_from("<2H", context, RECORD_COUNTS_AT)
        count = placed + pool
        if not (0x02000000 <= base < 0x02040000 and 0 < count <= MAX_RECORDS):
            return
        row["frames_with_records"] += 1
        blob = core.read(base, count * ENTITY)
        for index in range(count):
            record = read_record(blob[index * ENTITY:(index + 1) * ENTITY])
            if record["mesh_number"] or record["second"]:
                row["models"][(record["mesh_number"], record["asset"],
                               record["second"])] += 1

    def screens_report(self) -> dict:
        return {str(screen): {
                    "frames": row["frames"],
                    "frames_with_records": row["frames_with_records"],
                    "models": [{"mesh_number": k[0], "asset": k[1], "second": k[2],
                                "frames": n} for k, n in sorted(row["models"].items())]}
                for screen, row in sorted(self.screens.items())}


def performance_census(rom: bytes, work: Path, progress: int = 127,
                       points: int = 1023) -> dict:
    """EXP-0019: the upgrade menu of four cars, then every PERFORMANCE page.

    A planted career that has every car open. For the first four cars of the
    garage's list the upgrade menu is opened and its first usable entry
    taken: VISUAL keeps the garage's screen, PERFORMANCE is another screen.
    Then, for the profile's own car, each of the ten PERFORMANCE categories
    is opened and every row of its page stepped through its choices. Every
    frame is filed under the screen it was drawn on.
    """
    import drive_career as career
    import extract_models
    import nfs_runtime as rt
    import probe_far_rule as far
    import probe_part_table as part_table

    image = work / "bnfe_performance.gba"
    image.write_bytes(rom)
    observer = ScreenObserver()
    observer.walk = "performance"
    cars = extract_models.read_cars(rom)
    by_model = {(car["object_hi"] + 1, car["asset_id"]): car["index"] for car in cars}

    def press(core, *keys):
        for key in keys:
            rt.tap(core, key, hold=10)
            rt.run_frames(core, MENU_STEP)

    def screen(core):
        return core.read(namers.SCREEN_BYTE, 1)[0]

    upgrades, pages = [], []
    try:
        with observer.watch(rt):
            core, driver = far.career_top(image, points, progress)
            career.walk(driver, rt, core, career.TO_THE_GARAGE)
            for step in range(UPGRADE_CARS):
                if step:
                    press(core, "RIGHT")
                staged = part_table.staged(core)
                context = core.read(CONTEXT, 0x100)
                base = struct.unpack_from("<I", context, ENTITIES_AT)[0]
                placed, pool = struct.unpack_from("<2H", context, RECORD_COUNTS_AT)
                blob = core.read(base, (placed + pool) * ENTITY)
                models = [(r["mesh_number"], r["asset"]) for r in
                          (read_record(blob[i * ENTITY:(i + 1) * ENTITY])
                           for i in range(placed + pool)) if r["mesh_number"]]
                car = by_model.get(models[0]) if len(models) == 1 else None
                unlike = None
                if staged is not None and car is not None and staged["car"] == car:
                    import build_car_texture
                    model, _ = build_car_texture.dress_atlas(rom, car, {}, rim=0)
                    unlike = sum(1 for a, b in zip(staged["atlas"], model) if a != b)
                press(core, "A", "A")
                reached = screen(core)
                press(core, "B", "B")
                upgrades.append({
                    "step": step, "car": car,
                    "has_a_livery": car in __import__("build_car_texture").LIVERY,
                    "atlas_bytes_unlike_the_model": unlike,
                    "screen_after_the_first_usable_entry": reached,
                    "that_entry": ("PERFORMANCE" if reached == namers.PERFORMANCE_SCREEN
                                   else "VISUAL" if reached == namers.GARAGE_SCREEN
                                   else "?"),
                    "back_on_the_list": screen(core) == namers.GARAGE_SCREEN,
                })
            # back to the profile's own car, whose VISUAL is not offered
            press(core, *["LEFT"] * (UPGRADE_CARS - 1))
            press(core, "A", "A")
            entered = screen(core)
            for name in PERFORMANCE_CATEGORIES:
                press(core, "A")
                on_page = screen(core)
                for _row in range(PERFORMANCE_PARTS):
                    press(core, *["RIGHT"] * PERFORMANCE_CHOICES)
                    press(core, "DOWN")
                press(core, "B")
                pages.append({"category": name, "screen_on_its_page": on_page,
                              "screen_back_on_the_list": screen(core)})
                press(core, "DOWN")
            core.lib.retro_unload_game()
            core.lib.retro_deinit()
    finally:
        for left in work.glob("bnfe_performance.*"):
            left.unlink(missing_ok=True)
    screens = observer.screens_report()
    return {"progress_planted": progress, "points": points,
            "upgrade_menus": upgrades,
            "screen_on_entering_performance": entered,
            "pages": pages,
            "screens": screens,
            "summary": summarise_performance(upgrades, pages, screens),
            "census": observer.report()}


def summarise_performance(upgrades: list[dict], pages: list[dict],
                          screens: dict) -> dict:
    """The totals of the PERFORMANCE walk."""
    performance = screens.get(str(namers.PERFORMANCE_SCREEN),
                              {"frames": 0, "frames_with_records": 0, "models": []})
    wanted = set(WANTED)
    return {
        "cars_whose_upgrade_menu_was_opened": [u["car"] for u in upgrades],
        "livery_cars_sent_to_performance": [
            u["car"] for u in upgrades
            if u["has_a_livery"] and u["that_entry"] == "PERFORMANCE"],
        "other_cars_sent_to_visual": [
            u["car"] for u in upgrades
            if not u["has_a_livery"] and u["that_entry"] == "VISUAL"],
        "garage_atlases_that_are_the_model": sum(
            1 for u in upgrades if u["atlas_bytes_unlike_the_model"] == 0),
        "categories_opened": len(pages),
        "pages_on_the_performance_screen": sum(
            1 for p in pages if p["screen_on_its_page"] == namers.PERFORMANCE_SCREEN
            and p["screen_back_on_the_list"] == namers.PERFORMANCE_SCREEN),
        "performance_frames": performance["frames"],
        "performance_frames_with_records": performance["frames_with_records"],
        "models_on_the_performance_screen": len(performance["models"]),
        "wanted_mesh_numbers_on_any_screen": sorted(
            {m["mesh_number"] for row in screens.values() for m in row["models"]}
            & wanted),
        "second_objects_by_screen": {
            screen: sorted({abs(m["second"]) for m in row["models"]} - {0})
            for screen, row in screens.items()
            if any(m["second"] for m in row["models"])},
    }


# --- EXP-0020: a save whose spoiler the menu cannot write (model spec 8dl) ---
#
# The car set-up stores "the profile's spoiler byte + 42" as the second
# object, and the menu offers bytes 1 to 19. The save keeps five bits of the
# byte, so a save can hold up to 31. Does anything between the save and the
# record clamp it? These are planted and the garage's record read.
SPOILER_SAVES = (0, 19, 21, 24, 31)    # none, the menu's last, objects 63, 66, the top
SPOILER_SAVE_ENTRIES = 4               # garage entries read for each save
PROFILE_POINTER = 0x03005544           # the 51-byte records, one a car
PROFILE_INDEX = 0x03005880
PROFILE_BYTES = 51


def with_spoiler_field(save: bytes, value: int, bits: int = 5) -> bytes:
    """A save image with every car's spoiler field set and the checksum redone.

    The field is the top ``bits`` bits of each car's packed byte 1; the bits
    under it belong to the side skirt and are kept.
    """
    import decode_save as sv

    if len(save) != sv.IMAGE_BYTES:
        raise ValueError(f"a save image is {sv.IMAGE_BYTES} bytes, not {len(save)}")
    if not 1 <= bits <= 7:
        raise ValueError(f"a field of {bits} bits does not share a byte")
    if not 0 <= value < 1 << bits:
        raise ValueError(f"{bits} bits hold 0..{(1 << bits) - 1}, not {value}")
    image = bytearray(save)
    shift = 8 - bits
    for car in range(sv.CARS):
        at = sv.CARS_AT + car * sv.CAR_BYTES + namers.SAVE_SPOILER_PACKED_BYTE
        image[at] = image[at] & ((1 << shift) - 1) | value << shift
    struct.pack_into("<I", image, sv.CHECKSUM_AT, sv.checksum(bytes(image)))
    return bytes(image)


def spoiler_saves(rom: bytes, work: Path, values=SPOILER_SAVES,
                  progress: int = 127, points: int = 1023) -> dict:
    """EXP-0020: plant each spoiler value in a save and read the garage's car.

    For each value: a career whose every car carries it, the walk to the
    garage, and at the first entries of the list the profile's byte as the
    loader left it and the one model record of the menu's world.
    """
    import drive_career as career
    import nfs_runtime as rt
    import probe_far_rule as far

    bits = namers.save_spoiler_bits(rom)
    image = work / "bnfe_spoiler.gba"
    saves = []
    for value in values:
        image.write_bytes(rom)
        entries = []
        try:
            core, driver = far.career_top(
                image, points, progress,
                doctor=lambda save, value=value: with_spoiler_field(save, value, bits))
            career.walk(driver, rt, core, career.TO_THE_GARAGE)
            for step in range(SPOILER_SAVE_ENTRIES):
                if step:
                    key, idle, hold = GARAGE_NEXT
                    rt.tap(core, key, hold=hold)
                    rt.run_frames(core, idle)
                context = core.read(CONTEXT, 0x100)
                base = struct.unpack_from("<I", context, ENTITIES_AT)[0]
                placed, pool = struct.unpack_from("<2H", context, RECORD_COUNTS_AT)
                blob = core.read(base, (placed + pool) * ENTITY)
                records = [read_record(blob[i * ENTITY:(i + 1) * ENTITY])
                           for i in range(placed + pool)]
                models = [r for r in records if r["mesh_number"] or r["second"]]
                if len(models) != 1:
                    raise SystemExit(f"value {value}, step {step}: "
                                     f"{len(models)} model records")
                profiles, car = (struct.unpack("<I", core.read(at, 4))[0]
                                 for at in (PROFILE_POINTER, PROFILE_INDEX))
                byte = core.read(profiles + PROFILE_BYTES * car
                                 + namers.PROFILE_SPOILER, 1)[0]
                entries.append({
                    "step": step, "screen": core.read(namers.SCREEN_BYTE, 1)[0],
                    "car": car, "profile_byte": byte,
                    "mesh_number": models[0]["mesh_number"],
                    "asset": models[0]["asset"], "second": models[0]["second"]})
            core.lib.retro_unload_game()
            core.lib.retro_deinit()
        finally:
            for left in work.glob("bnfe_spoiler.*"):
                left.unlink(missing_ok=True)
        saves.append({"value": value, "entries": entries})
    return {"bits_the_save_keeps": bits, "progress": progress, "points": points,
            "saves": saves, "summary": summarise_spoiler_saves(saves)}


def summarise_spoiler_saves(saves: list[dict]) -> dict:
    """What the planted saves show: the byte as loaded, and the object it names."""
    wanted = {number - 1 for number in WANTED}
    entries = [(save["value"], entry) for save in saves for entry in save["entries"]]
    seen = sorted({abs(entry["second"]) for _, entry in entries} - {0})
    return {
        "values_planted": [save["value"] for save in saves],
        "entries_read": len(entries),
        "entries_on_the_garage_screen": sum(
            1 for _, entry in entries if entry["screen"] == namers.GARAGE_SCREEN),
        "entries_whose_byte_is_the_value_planted": sum(
            1 for value, entry in entries if entry["profile_byte"] == value),
        "entries_whose_second_object_is_the_byte_plus_42": sum(
            1 for value, entry in entries
            if abs(entry["second"]) == (namers.SPOILER_BASE + value if value else 0)),
        "second_objects_seen": seen,
        "past_the_menu_s_last_spoiler": [
            n for n in seen if n > namers.SPOILER_BASE + namers.SPOILERS],
        "of_the_objects_named_by_nothing": sorted(set(seen) & wanted),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--work-dir")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--static", action="store_true",
                        help="read the cartridge only; no emulator")
    parser.add_argument("--races", nargs="+", type=int, default=list(RACES),
                        help="the points planted in the profile, one race each")
    parser.add_argument("--frames", type=int, default=RACE_FRAMES)
    parser.add_argument("--tracks", nargs="*", type=int, default=None,
                        help="EXP-0012 instead: the census on these track "
                             "groups, all 32 when none is named")
    parser.add_argument("--modes", nargs="+", choices=sorted(MODES),
                        default=sorted(MODES, reverse=True))
    parser.add_argument("--menus", nargs="*", default=None,
                        help="EXP-0013 instead: the front end's world during "
                             "these walks, all of them when none is named")
    parser.add_argument("--garage", nargs="*", type=int, default=None,
                        help="EXP-0017 instead: the career garage's car list at "
                             "these car-progress values, three of them when none "
                             "is named")
    parser.add_argument("--performance", action="store_true",
                        help="EXP-0019 instead: the garage's upgrade menu on four "
                             "cars and every page of PERFORMANCE")
    parser.add_argument("--spoiler-saves", nargs="*", type=int, default=None,
                        help="EXP-0020 instead: saves whose spoiler field holds "
                             "these values, five of them when none is named")
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch: {digest}")
    report = {"rom_sha256": digest, "cartridge": static_report(rom)}
    static = report["cartridge"]
    print("spawn point types:", {
        kind: f"0x{found['routine']:08X} mode {found['mode']}"
        for kind, found in static["spawn_point_types"].items()})
    print("a new vehicle: type", static["spawner"]["type"], "flags",
          static["spawner"]["flags"], "mesh numbers", static["spawner"]["mesh_numbers"])
    print("levels (cap, reach squared, reload):",
          [tuple(row[name] for name in LEVEL_FIELDS) for row in static["levels"]])
    print("placements:", static["placements"]["spawn_points"], "spawn points",
          static["placements"]["by_type"], static["placements"]["by_mesh_number"],
          "| others past the bank", static["placements"]["other_records_past_the_bank"],
          "| tracks with none", static["tracks_with_none"])
    if args.static:
        return 0
    if not args.work_dir or not args.output:
        parser.error("--work-dir and --output are needed unless --static")

    import probe_car_atlas_map as probe

    work = probe.resolve_work_dir(args.work_dir)
    args.output.mkdir(parents=True, exist_ok=True)

    def plain(value):
        if isinstance(value, dict):
            return {str(k): plain(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [plain(v) for v in value]
        return value

    if args.spoiler_saves is not None:
        found = spoiler_saves(rom, work, tuple(args.spoiler_saves) or SPOILER_SAVES)
        for save in found["saves"]:
            print(f"  spoiler field {save['value']:2}: second objects",
                  [entry["second"] for entry in save["entries"]])
        print("  ", found["summary"])
        target = args.output / "spoiler_saves.json"
        target.write_text(json.dumps(plain(
            {"rom_sha256": digest,
             "verdict": namers.unnamed_objects_verdict(rom, namers.NAMED_BY_NOTHING),
             **found}), indent=1) + NEWLINE, encoding="utf-8")
        print("wrote", target)
        return 0

    if args.performance:
        found = performance_census(rom, work)
        print("  ", found["summary"])
        target = args.output / "performance.json"
        target.write_text(json.dumps(plain(
            {"rom_sha256": digest,
             "screen_handlers": [f"0x{h:08X}" for h in namers.screen_handlers(rom)],
             **found}), indent=1) + NEWLINE, encoding="utf-8")
        print("wrote", target)
        return 0

    if args.garage is not None:
        walks = []
        for progress in args.garage or list(GARAGE_PROGRESS):
            found = garage_cars(rom, work, progress)
            walks.append(found)
            total = found["summary"]
            print(f"  progress {progress:3}: {total['entries_as_expected']} of "
                  f"{total['entries_read']} entries as expected; question marks "
                  f"for cars {total['cars_behind_them']}")
        target = args.output / "garage_cars.json"
        target.write_text(json.dumps(plain(
            {"rom_sha256": digest,
             "locks": namers.car_locks(rom),
             "order": list(rom[namers.GARAGE_ORDER:
                               namers.GARAGE_ORDER + namers.GARAGE_ENTRIES]),
             "shown_when_locked": list(rom[namers.GARAGE_SHOWN:
                                           namers.GARAGE_SHOWN + namers.GARAGE_ENTRIES]),
             "walks": walks}), indent=1) + NEWLINE, encoding="utf-8")
        print("wrote", target)
        return 0

    if args.menus is not None:
        found = census_menus(rom, work, args.menus or None)
        for walk in found["walks"]:
            print(f"  {walk['walk']:14} {walk['frames']:5} frames, "
                  f"{walk['menu_frames']:5} in the menu world; models",
                  sorted({(m["where"], m["type"], m["mesh_number"], m["asset"],
                           m["second"]) for m in walk["models"]
                          if m["world"] == "menu"}))
        print(f"menu world: {found['menu_frames']} frames; mesh numbers "
              f"{found['menu_mesh_numbers']}; second objects "
              f"{found['menu_second_objects']}; models in the pool "
              f"{found['menu_models_in_the_pool']}; wanted seen "
              f"{found['wanted_seen']}, as second object "
              f"{found['wanted_second_objects']}")
        target = args.output / "menu_census.json"
        target.write_text(json.dumps(plain(
            {"rom_sha256": digest, "menu_world": static["menu_world"],
             **found}), indent=1) + NEWLINE, encoding="utf-8")
        print("wrote", target)
        return 0

    if args.tracks is not None:
        groups = args.tracks or list(range(assets.TRACKS))
        found = census_all_tracks(rom, work, groups, args.modes,
                                  static["spawn_point_types"])
        for mode, total in found["summary"].items():
            print(f"{mode}: {total['groups_with_records']} of {total['groups']} "
                  f"groups, {total['frames']} frames, at least "
                  f"{total['fewest_frames']} a group; mesh numbers "
                  f"{total['mesh_numbers']}; wanted seen {total['wanted_seen']}; "
                  f"second objects {total['second_objects']}, wanted among "
                  f"them {total['wanted_second_objects']}; "
                  f"traffic in {len(total['groups_with_traffic'])} groups, "
                  f"kinds {total['traffic_kinds']}, flags {total['traffic_flags']}")
            print("  built at run time:", [
                (b["type"], b["mesh_number"], b["asset"], b["groups"],
                 "pool" if b["in_the_pool"] else "placed slot")
                for b in total["built"]])
            print("  array is placements then a pool of", POOL_RECORDS, ":",
                  total["array_is_placements_then_pool"],
                  "| past the bank:", [
                      (p["type"], p["mesh_number"], p["record_frames"],
                       p["marked_drawn"]) for p in total["past_the_bank"]],
                  "| placed, never live:", total["placed_never_live"])
        target = args.output / "track_census.json"
        target.write_text(json.dumps(plain(
            {"rom_sha256": digest, **found}), indent=1) + "\n", encoding="utf-8")
        print("wrote", target)
        return 0
    report["races"] = []
    kinds = Counter()
    for points in args.races:
        image = work / f"bnfe_traffic_{points}.gba"
        image.write_bytes(rom)
        print("racing with", points, "points", flush=True)
        try:
            got = race(image, points, args.frames, static["spawn_point_types"])
        finally:
            for left in work.glob(f"bnfe_traffic_{points}.*"):
                left.unlink(missing_ok=True)
        report["races"].append(got)
        traffic = got["traffic"]
        for row in traffic["kinds"]:
            kinds[(row["kind"], row["mesh_number"], row["asset"])] += row["record_frames"]
        print(f"  {got['race_frames']} frames of race; traffic record-frames "
              f"{traffic['record_frames']}, flags {traffic['flags']}; "
              f"{len(traffic['spawns'])} spawns, "
              f"{traffic['spawns_on_a_first_node']} on a first node, "
              f"{traffic['spawns_with_a_point_on_the_path']} with a point on the path")
        print("  kinds:", [(r["kind"], r["mesh_number"], r["asset"])
                           for r in traffic["kinds"]])
        print("  spawn points marked drawn:",
              sum(p["drawn"] for p in got["spawn_points"]), "of",
              sum(p["frames"] for p in got["spawn_points"]), "record-frames;",
              "slot 0xFF on", sum(p["slot_none"] for p in got["spawn_points"]))
        print("  globals:", got["globals"])
    report["kinds_over_all_races"] = [
        {"kind": k[0], "mesh_number": k[1], "asset": k[2], "record_frames": v}
        for k, v in sorted(kinds.items())]
    print("kinds over all races:", sorted(k[0] for k in kinds),
          "mesh numbers", sorted(k[1] for k in kinds))

    target = args.output / "traffic_records.json"
    target.write_text(json.dumps(plain(report), indent=1) + "\n", encoding="utf-8")
    print("wrote", target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
