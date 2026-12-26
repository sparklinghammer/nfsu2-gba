r"""EXP-0010: put the entity walker's far rule on screen.

Section 8cz read four rules out of the walker at ``0x0814AA98`` and saw none
of them run. The second says that a record with a mesh, further than
``0x1000`` and without flag ``0x40``, is not a mesh any more: it is a sprite
read from the directory record AFTER its own. This makes that rule run, on
one record, and measures where it starts and stops.

The scene is a race the player does not drive. ``MAIN STREET DRAG 1`` has
one opponent and a straight road; with no throttle the camera stands still
and the opponent leaves along the view axis. Its record is entity 1.

What the record carries decides everything, so it is read first:

* in a RACE the opponent carries flag ``0x02``, "always near". The walker
  zeroes the depth it chooses by, so the car is a mesh at every distance and
  the record after its atlas is never read. Filling that record changes no
  pixel of 700 frames;
* in the attract DEMO the opponents carry no flag at all, and the rule would
  apply -- but in 2,400 frames none of them is ever in front of the camera
  between ``0x1000`` and the far clip. That was read from their positions
  and checked by filling the record after the third one's atlas: no pixel.

So the rule is forced. One halfword of RAM is rewritten once -- flag ``0x02``
cleared on the opponent's record -- and the run is repeated with the record
after its atlas filled with one index, then another. Pixels that differ
between the two fills are the card, and nothing else.

Two ways of choosing the depth:

1. the opponent drives away by itself. The card is there from the first
   game tick past 4,096 to the last one within 9,999, read one tick late
   because the frame shown was drawn before the record moved again;
2. during the countdown nothing moves, so the record's position is written
   to stand at a chosen depth, to the right of the countdown's digits, and
   held for 16 frames. That
   removes the tick: 4,096 has no card and 4,097 has one; 9,999 has one and
   10,000 has none; and a car without flag ``0x02`` is the low-detail mesh
   from 512, not from 511.

The far clip is not arbitrary: ``0x0875B738`` is a table of 10,000
reciprocals, ``2**24 // (depth + 1)``, and the walker indexes it by depth.

What the card is drawn from is the finding that matters for the assets. For
a car out of the car table the record after the atlas is a 16 x 16 picture
of a car from behind, and the size field every car carries, 1600, makes it
100 raw units a side -- a car's width. For an opponent the record after its
atlas is the NEXT OPPONENT'S ATLAS, 128 x 100, and the same field makes it a
card 800 by 624: this is what the forced run shows, and it is why the race
gives opponents flag ``0x02``.

A record with flag ``0x08`` does not read the bank: its pixels come from the
pointer at ``+0x84``, and the far card from that pointer plus the atlas's
width times its height. The ``own-data`` part lends the player's pointer to
the opponent and fills the 256 bytes after the staged atlas: the card is
then 6 pixels wide where the arithmetic puts it. In this race those 256
bytes are zero before the fill: nothing has staged a far picture there in a
single-player race.

The ``demo`` part is the bounded negative above: the attract race twice,
with the record after the last opponent's atlas filled.

Write policy: the source ROM is read-only; the patched copies go to a work
directory OUTSIDE the project tree and are deleted after each run. RAM is
written through the core's own memory maps, and only where the text above
says so.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/probe_far_rule.py `
        --rom "baserom.gba" `
        --work-dir $env:TEMP\nfsu2_exp0010 --output experiments/EXP-0010 `
        --parts drive held own-data demo
"""

from __future__ import annotations

import argparse
import ctypes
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
from gba3dkit.png import write_rgba_png  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256
SCREEN_W, SCREEN_H = 240, 160

# The renderer's context (section 8am) and what the walker takes from it.
CONTEXT = 0x030000C0
BANK_AT, DIRECTORY_AT, ENTITIES_AT = 0x04, 0x24, 0x3C
VIEW_AT, CAMERA_AT = 0x50, 0x54
VIEW_BYTES, CAMERA_BYTES = 0x20, 0x30
ENTITY = 164
X_AT, Y_AT, Z_AT, DATA_AT = 0x0C, 0x10, 0x14, 0x84
FLAG_DRAWN, FLAG_OWN_DATA = 0x04, 0x08

RECIPROCALS = 0x75B738                 # 2**24 // (depth + 1), one word each
RECIPROCAL_COUNT = 10000
FAR_CLIP = RECIPROCAL_COUNT - 1        # 0x270F: the table's last index
# The words this file's reading rests on, beside read_mesh_namers.WALKER.
FAR_PATH = {
    0x14AAE8: 0xE596203C,   # ldr r2, [r6, #0x3c]      the entity records
    0x14AC30: 0xE3A03C27,   # mov r3, #0x2700          }
    0x14AC34: 0xE283300F,   # add r3, r3, #0xf         } 9,999
    0x14AC38: 0xE15C0003,   # cmp ip, r3
    0x14AC3C: 0x8A0000D1,   # bhi: past the table, not drawn
    0x14AC40: 0xE59F120C,   # ldr r1, [pc, #0x20c]     the reciprocals
    0x14AE54: 0x0875B738,   # the word that loads
    0x14AC8C: 0xE5961024,   # ldr r1, [r6, #0x24]      the directory
    0x14ACC8: 0xE1D734B6,   # ldrh r3, [r7, #0x46]     }
    0x14ACCC: 0xE1D724B4,   # ldrh r2, [r7, #0x44]     } frame = +0x46
    0x14ACDC: 0xE0833422,   # add r3, r3, r2, lsr #8   }  + (+0x44 >> 8)
    0x14ACE0: 0xE0833183,   # add r3, r3, r3, lsl #3   } records further
    0x14ACE4: 0xE0844103,   # add r4, r4, r3, lsl #2   }
    0x14ACD0: 0xE3150008,   # tst r5, #8
    0x14ACE8: 0x0A000007,   # beq: no flag 8, read the bank
    0x14ACEC: 0xE5971084,   # ldr r1, [r7, #0x84]      its own pixels
    0x14ACF4: 0xE35C0A01,   # cmp ip, #0x1000
    0x14ACF8: 0xC15421B8,   # ldrhgt r2, [r4, #-0x18]  the atlas's width
    0x14ACFC: 0xC15431B6,   # ldrhgt r3, [r4, #-0x16]  the atlas's height
    0x14AD00: 0xC0211293,   # mlagt r1, r3, r2, r1     far: skip the atlas
    0x14AD0C: 0xE5962004,   # ldr r2, [r6, #4]         the bank
    0x14AD10: 0xE5943008,   # ldr r3, [r4, #8]         the record's offset
    # A sprite with no mesh, from 0x1000, whose page lacks flag 0x10: the
    # next record, at a quarter of the width and height. Read, not seen.
    0x14ADCC: 0xE3520A01,   # cmp r2, #0x1000
    0x14ADD0: 0xBA00000B,   # blt
    0x14ADD4: 0xE3550000,   # cmp r5, #0               no mesh number
    0x14ADDC: 0xE1D430B2,   # ldrh r3, [r4, #2]        the page's flags
    0x14ADE0: 0xE3130010,   # tst r3, #0x10
    0x14ADE8: 0xE2844024,   # add r4, r4, #0x24
    0x14ADF0: 0xE1A09149,   # asr sb, sb, #2
    0x14ADF8: 0xE1A0A14A,   # asr sl, sl, #2
}
FAR_SPRITE_PAGE_FLAG = 0x10
FAR_SPRITE_SHIFT = 2

CAR_FIELD = 1600                       # +0x70 on every car record seen
FAR_CAR = (16, 16)                     # the picture after a car-table atlas
OPPONENT_ATLAS = (128, 100)

# The standing race.
OPPONENT = 1                           # its record; the player's is 0
HELD_DEPTHS = (511, 512, 4096, 4097, 9999, 10000)
OWN_DATA_DEPTHS = (4096, 4097, 9999, 10000)
HELD_BEARING = (35, 100)               # side over depth: right of the digits
HOLD_FROM, HOLD_FRAMES = 60, 16        # inside the countdown, which is still
SETTLED = 8                            # frames of a hold that are counted
DRIVE_FRAMES = 700
SCOUT_FRAMES = 240                     # enough to read the opponent's record
PARTS = ("drive", "held", "own-data", "demo")
DEMO_FRAMES = 2400
DEMO_OPPONENTS = (1, 2, 3)             # their records in the attract race

# What the runs returned. Boxes are (left, right, top, bottom), inclusive.
MEASURED = {
    # The standing race's opponent, flag 0x04 (drawn this frame) left out.
    "race_opponent": {"flags": 0x22, "type": 41, "asset": 764,
                      "mesh_number": 71, "field": 1600},
    # Asset 765 filled, the opponent's flag left alone.
    "flag_intact": {"frames": 700, "frames_changed_by_fill": 0,
                    "deepest_drawn": 9994,
                    "held_frames": 156, "held_frames_changed_by_fill": 0},
    # Flag 0x02 cleared, nothing held: logged depths of the last tick
    # without a card, the first and last with one, and the next without.
    "drive_away": {"ram_writes": 1, "ticks_with_a_card": 55,
                   "ticks_between_far_and_clip": 55,
                   "logged_depths": (4172, 4266, 10041, 10159)},
    # Flag 0x02 cleared, held: frames with a card among the last SETTLED.
    "held": {
        511: {"masked_frames": 0},
        512: {"masked_frames": 0},
        4096: {"masked_frames": 0},
        4097: {"masked_frames": 8, "pixels": 704,
               "box": (156, 187, 61, 82), "predicted_box": (157, 187, 61, 83)},
        9999: {"masked_frames": 8, "pixels": 140,
               "box": (166, 179, 71, 80), "predicted_box": (166, 178, 71, 81)},
        10000: {"masked_frames": 0},
    },
    # Flag cleared against flag intact, the cartridge untouched.
    "low_detail": {"frames_identical_before": 60,
                   511: {"frames_differing": 0},
                   512: {"frames_differing": 14, "box": (151, 192, 97, 123)}},
    # The opponent lent the player's pointer, asset and flag 0x08.
    "own_data": {
        "bytes_nonzero_after_the_atlas": 0,
        4096: {"masked_frames": 0},
        4097: {"masked_frames": 8, "pixels": 18,
               "box": (170, 175, 80, 82), "predicted_box": (170, 174, 80, 83)},
        9999: {"masked_frames": 8, "pixels": 8,
               "box": (170, 173, 79, 80), "predicted_box": (171, 173, 79, 81)},
        10000: {"masked_frames": 0},
    },
    # The attract race: (record, flags, type, asset, field) of its opponents.
    "demo": {"frames": 2400,
             "opponents": ((1, 0, 43, 761, 1600), (2, 0, 43, 762, 1600),
                           (3, 0, 43, 763, 1600)),
             "filled_record": 764, "runs_follow_the_same_path": True,
             "opponent_frames_between_far_and_clip": 435,
             "of_which_a_card_would_reach_the_screen": 0,
             "frames_changed_by_fill": 0},
}


# Where a car's own pixels are staged (section 8de). The set-up takes the
# directory record of the car's atlas, allocates WIDTH * HEIGHT bytes, decodes
# that one record into them and runs the two paint ramps over the same count.
# The pointer it keeps at 0x03006174 is what the record's +0x84 is given.
STAGING = {
    0x1035D8: 0x6A79,   # ldr r1, [r7, #0x24]       the directory
    0x1035DA: 0x1809,   # adds r1, r1, r0           + asset * 36
    0x1035DE: 0x8989,   # ldrh r1, [r1, #0xc]       its width
    0x1035E2: 0x89D8,   # ldrh r0, [r3, #0xe]       its height
    0x1035E6: 0x4342,   # muls r2, r0, r2
    0x1035E8: 0x9206,   # str r2, [sp, #0x18]       width * height
    0x1035FA: 0x9806,   # ldr r0, [sp, #0x18]
    0x1035FC: 0xF041, 0x1035FE: 0xFB64,   # bl allocate
    0x103600: 0x4682,   # mov sl, r0                the block
    0x103602: 0x6020,   # str r0, [r4]              kept at 0x03006174
    0x103604: 0x6878,   # ldr r0, [r7, #4]          the bank
    0x103608: 0x6891,   # ldr r1, [r2, #8]          + the record's offset
    0x10360C: 0x4651,   # mov r1, sl
    0x10360E: 0xF043, 0x103610: 0xFF8D,   # bl decode
    0x103B4A: 0x4650,   # mov r0, sl
    0x103B4C: 0x9906,   # ldr r1, [sp, #0x18]       the same count
    0x103B4E: 0x23C0,   # movs r3, #0xc0            the second ramp's base
    0x103B50: 0xF044, 0x103B52: 0xF980,   # bl the ramps
}
STAGING_CALLS = {0x1035FC: 0x08144CC8, 0x10360E: 0x0814752C,
                 0x103B50: 0x08147E54}
STAGED_POINTER = 0x03006174
STAGED_POINTER_LITERAL = 0x103688


def staging(rom: bytes) -> dict:
    """What the car set-up stages for a record with flag ``0x08``.

    One allocation of the atlas's width times its height, one decode, one
    pass of the ramps over that count: nothing is placed after the atlas.
    The walker's far path for such a record reads ``+0x84`` plus that same
    product -- the first byte PAST the block.
    """
    for at, want in STAGING.items():
        if at + 2 > len(rom):
            raise ValueError(f"0x{at:06X} is outside the image")
        got = struct.unpack_from("<H", rom, at)[0]
        if got != want:
            raise ValueError(f"the car set-up: 0x{got:04X} at 0x{at:06X}, "
                             f"not 0x{want:04X}")
    for at, target in STAGING_CALLS.items():
        high, low = struct.unpack_from("<2H", rom, at)
        offset = (high & 0x7FF) << 12 | (low & 0x7FF) << 1
        if offset & 0x400000:
            offset -= 0x800000
        if 0x08000000 + at + 4 + offset != target:
            raise ValueError(f"the call at 0x{at:06X} does not reach "
                             f"0x{target:08X}")
    if struct.unpack_from("<I", rom, STAGED_POINTER_LITERAL)[0] != STAGED_POINTER:
        raise ValueError("the block's pointer is not kept where expected")
    return {"allocates": "width * height of the atlas's record",
            "allocator": STAGING_CALLS[0x1035FC],
            "decoder": STAGING_CALLS[0x10360E],
            "ramps": STAGING_CALLS[0x103B50],
            "ramps_run_over": "the same width * height",
            "second_ramp_base": 0xC0,
            "pointer_kept_at": STAGED_POINTER,
            "bytes_staged_after_the_atlas": 0}


def far_path(rom: bytes) -> dict:
    """The far clip, the table and flag 8's source, or a refusal.

    Every word in ``FAR_PATH`` must be the cartridge's: the rules below are
    readings of those instructions and of nothing else.
    """
    namers.walker_rules(rom)
    for at, word in FAR_PATH.items():
        if at + 4 > len(rom):
            raise ValueError(f"the ROM ends before {at:#x}")
        got = struct.unpack_from("<I", rom, at)[0]
        if got != word:
            raise ValueError(f"{at:#x} holds {got:#010x}, not {word:#010x}")
    clip = (namers.arm_immediate(FAR_PATH[0x14AC30])
            + namers.arm_immediate(FAR_PATH[0x14AC34]))
    table = FAR_PATH[0x14AE54] - namers.ROM_BASE
    return {"far_clip": clip, "reciprocals": table,
            "own_data_flag": namers.arm_immediate(FAR_PATH[0x14ACD0]),
            "own_data_at": FAR_PATH[0x14ACEC] & 0xFFF,
            "far_sprite_page_flag": namers.arm_immediate(FAR_PATH[0x14ADE0]),
            "far_sprite_shift": (FAR_PATH[0x14ADF0] >> 7) & 0x1F}


def reciprocal(rom: bytes, depth: int) -> int:
    """The table's word for a depth the walker would draw."""
    if not 0 <= depth <= FAR_CLIP:
        raise ValueError(f"depth {depth} is outside the table")
    return struct.unpack_from("<I", rom, RECIPROCALS + 4 * depth)[0]


def reciprocal_law(depth: int) -> int:
    """What every one of the table's 10,000 words equals."""
    if not 0 <= depth <= FAR_CLIP:
        raise ValueError(f"depth {depth} is outside the table")
    return (1 << 24) // (depth + 1)


def _camera(matrix: bytes) -> tuple:
    if len(matrix) < CAMERA_BYTES:
        raise ValueError("a camera block is 0x30 bytes")
    return struct.unpack_from("<12i", matrix)


def walker_view(matrix: bytes, x: int, z: int) -> tuple[int, int]:
    """(depth, side) of a position, by the walker's own arithmetic.

    ``x`` and ``z`` are the record's 24.8 words. The camera block holds the
    two rows the walker multiplies by at ``+0x00/+0x18`` and ``+0x08/+0x20``
    and its own position, negated, at ``+0x24`` and ``+0x2C``.
    """
    m = _camera(matrix)
    dx, dz = m[9] + (x >> 8), m[11] + (z >> 8)
    return (m[2] * dx + m[8] * dz) >> 14, (m[0] * dx + m[6] * dz) >> 14


def place(matrix: bytes, depth: int, side: int, reach: int = 3) -> tuple[int, int]:
    """A position the walker reads back at exactly this depth.

    The side is met as nearly as whole raw units allow. A camera whose two
    rows are parallel has no such position and is refused.
    """
    m = _camera(matrix)
    a, b, c, d = m[0], m[6], m[2], m[8]
    det = a * d - b * c
    if det == 0:
        raise ValueError("the camera's rows are parallel")
    want_s, want_d = (side + 0.5) * 16384, (depth + 0.5) * 16384
    fx = (want_s * d - b * want_d) / det
    fz = (a * want_d - c * want_s) / det
    best = None
    for ex in range(-reach, reach + 1):
        for ez in range(-reach, reach + 1):
            dx, dz = round(fx) + ex, round(fz) + ez
            if (c * dx + d * dz) >> 14 != depth:
                continue
            miss = abs(((a * dx + b * dz) >> 14) - side)
            if best is None or miss < best[0]:
                best = (miss, dx, dz)
    if best is None:
        raise ValueError(f"no whole position stands at depth {depth}")
    return (best[1] - m[9]) << 8, (best[2] - m[11]) << 8


def card_box(recip: int, view: bytes, height_term: int, side: int,
             field: int, width: int, height: int) -> tuple[int, int, int, int]:
    """Where the walker puts a card: (left, right, top, bottom) in pixels.

    ``view`` is the block at the context's ``+0x50``: the screen's centre as
    two signed halfwords at ``+0x08`` and ``+0x0A`` and the scale at
    ``+0x1C``. ``height_term`` is the camera block's ``+0x28`` plus the
    record's ``+0x10 >> 8``. The edges are what the walker hands the
    blitter; the blitter's own rounding moves a drawn edge by a pixel.
    """
    if len(view) < VIEW_BYTES:
        raise ValueError("a view block is 0x20 bytes")
    centre_x, centre_y = struct.unpack_from("<2h", view, 8)
    scale = (recip * struct.unpack_from("<i", view, 0x1C)[0]) >> 8
    half, tall = namers.card(field, width, height)
    half //= 2
    return (centre_x + ((scale * (side - half)) >> 16),
            centre_x + ((scale * (side + half)) >> 16),
            centre_y + ((scale * (height_term - tall)) >> 16),
            centre_y + ((scale * height_term) >> 16))


def far_source(directory: list[dict], asset: int, flags: int = 0,
               frame: int = 0) -> dict:
    """The record a far mesh's card is read from, and where its pixels are.

    Flag ``0x40`` keeps the mesh and flag ``0x02`` keeps it near, so neither
    has a far source. Flag ``0x08`` reads the record's own pointer, past an
    atlas the size of the record BEFORE the one drawn.
    """
    if flags & (namers.FLAG_ALWAYS_NEAR | namers.FLAG_KEEP_MESH):
        raise ValueError(f"flags {flags:#x} never reach the far card")
    index = asset + 1 + frame
    if not 0 < index < len(directory):
        raise ValueError(f"record {index} is outside the directory")
    record, before = directory[index], directory[index - 1]
    out = {"record": index, "width": record["width"],
           "height": record["height"], "lzss": record["flag"] == assets.FLAG_LZSS}
    if flags & FLAG_OWN_DATA:
        out["pixels"] = "own"
        out["skip"] = before["width"] * before["height"]
    else:
        out["pixels"] = "bank"
        out["offset"] = record["offset"]
    return out


def fill_asset(rom: bytes, asset: int, index: int) -> bytes:
    """The cartridge with one RAW page filled with one palette index."""
    directory = assets.read_directory(rom)
    if not 0 <= asset < len(directory):
        raise ValueError(f"no asset {asset}")
    if not 0 <= index <= 0xFF:
        raise ValueError(f"{index} is not a palette index")
    record = directory[asset]
    if record["flag"] == assets.FLAG_LZSS:
        raise ValueError(f"asset {asset} is an LZSS stream; filling its "
                         f"bytes would not fill its pixels")
    size = record["width"] * record["height"]
    at = record["offset"]                # already a ROM offset
    if at + size > len(rom):
        raise ValueError(f"asset {asset} runs past the ROM")
    out = bytearray(rom)
    out[at:at + size] = bytes([index]) * size
    return bytes(out)


def mask(a: bytes, b: bytes) -> tuple[int, tuple | None]:
    """How many pixels differ between two frames, and the box they span."""
    if len(a) != len(b) or len(a) != SCREEN_W * SCREEN_H * 2:
        raise ValueError("two frames of 240 x 160 halfwords are needed")
    if a == b:
        return 0, None
    hit = [i // 2 for i in range(0, len(a), 2) if a[i:i + 2] != b[i:i + 2]]
    columns = [i % SCREEN_W for i in hit]
    rows = [i // SCREEN_W for i in hit]
    return len(hit), (min(columns), max(columns), min(rows), max(rows))


def far_car_pictures(rom: bytes) -> dict[int, int]:
    """Car-table atlas -> the 16 x 16 record after it.

    Not every 256 x 200 page has one: the rule needs the NEXT record to be
    the picture, and this lists the atlases for which it is.
    """
    directory = assets.read_directory(rom)
    out = {}
    for record in directory[:-1]:
        after = directory[record["id"] + 1]
        if ((record["width"], record["height"]) == (256, 200)
                and (after["width"], after["height"]) == FAR_CAR):
            out[record["id"]] = after["id"]
    return out


# ---------------------------------------------------------------- the runs

def _write(core, address: int, data: bytes) -> None:
    for start, (pointer, length) in core.maps.items():
        if start <= address and address + len(data) <= start + length:
            ctypes.memmove(pointer + address - start, data, len(data))
            return
    raise ValueError(f"no memory map holds {address:#010x}")


def _live(core) -> tuple | None:
    context = core.read(CONTEXT, 0x100)
    base, view, camera = (struct.unpack_from("<I", context, at)[0]
                          for at in (ENTITIES_AT, VIEW_AT, CAMERA_AT))
    if not (0x02000000 <= base < 0x02040000 and 0x03000000 <= view < 0x03008000
            and 0x03000000 <= camera < 0x03008000):
        return None
    return base, core.read(view, VIEW_BYTES), core.read(camera, CAMERA_BYTES)


GARAGE_NEXT_CAR = ("RIGHT", 150, 10)    # one entry on in the career garage's list


def standing_race(image: Path, points: int = 1023, cars: int = 8, doctor=None,
                  garage_steps: int | None = None, in_the_garage=None,
                  before_the_start=None):
    """MAIN STREET DRAG 1 on this cartridge, started and left alone.

    The profile's points seed the race: another value, another race. With
    ``garage_steps`` the career garage is visited first and its list stepped
    that many entries on -- the car shown when the garage is left is the car
    raced -- and ``in_the_garage``, when given, is called with the core
    there. ``cars`` and ``doctor`` are ``career_top``'s. ``before_the_start``
    is called with the core on the event's own screen, before the press that
    loads the race: the place to change what the set-up will read.
    """
    import decode_save as sv
    import drive_career as career
    import drive_front_end as front
    import nfs_runtime as rt
    import probe_car_atlas_map as garage

    core, driver = career_top(image, points, cars, doctor)
    if garage_steps is not None:
        career.walk(driver, rt, core, career.TO_THE_GARAGE)
        rt.run_frames(core, 60)
        for _ in range(garage_steps):
            key, idle, hold = GARAGE_NEXT_CAR
            rt.tap(core, key, hold=hold)
            rt.run_frames(core, idle)
        if in_the_garage is not None:
            in_the_garage(core)
        for _ in range(8):
            if driver.depth() <= 0:
                break
            driver.tap("B", "out")
        for _ in range(8):
            driver.tap("UP", "top")
    career.walk(driver, rt, core, career.TO_THE_DRAG_LIST[:-1])
    picked = career.to_event(driver, career.Watch(core, rt), 0)
    if picked["selected"] != 0:
        raise SystemExit(f"the event list did not reach the first event: {picked}")
    driver.tap("A", "open_event")
    rt.run_frames(core, 170)
    if before_the_start is not None:
        before_the_start(core)
    driver.tap("A", "start")
    rt.run_frames(core, 170)
    rt.tap(core, "A")                  # the drag race's instruction screen
    return core


def career_top(image: Path, points: int = 1023, cars: int = 8, doctor=None):
    """A planted career at the top of its main menu: the core and a driver.

    ``cars`` is the save's car progress, which is what unlocks cars; the
    profile owns every car either way. ``doctor``, when given, takes the save
    image and returns the one to plant -- the same length, its checksum
    redone -- for a save the game's own menus would not write.
    """
    import decode_save as sv
    import drive_career as career
    import drive_front_end as front
    import nfs_runtime as rt
    import probe_car_atlas_map as garage

    save = career.profile(10, cars, points=points)
    if doctor is not None:
        planted = doctor(save)
        if len(planted) != len(save) or sv.stored_checksum(planted) != sv.checksum(planted):
            raise ValueError("a doctored save must keep its length and its checksum")
        save = planted
    core, _ = rt.open_core(image, "")
    lib = core.lib
    lib.retro_get_memory_data.restype = ctypes.c_void_p
    lib.retro_get_memory_data.argtypes = [ctypes.c_uint]
    lib.retro_get_memory_size.restype = ctypes.c_size_t
    lib.retro_get_memory_size.argtypes = [ctypes.c_uint]
    rt.run_frames(core, 1)
    size = lib.retro_get_memory_size(0)
    buffer = bytearray(b"\xff" * size)
    buffer[:sv.IMAGE_BYTES] = sv.file_order(save)
    ctypes.memmove(lib.retro_get_memory_data(0), bytes(buffer), size)
    garage.walk_script(core, None, "far")
    for key, idle, hold in garage.GARAGE_WALK:
        if key:
            rt.tap(core, key, hold=hold)
        rt.run_frames(core, idle)
    driver = front.Driver(core, rt, None)
    for _ in range(8):
        if driver.depth() <= 0:
            break
        driver.tap("B", "out")
    for _ in range(8):
        driver.tap("UP", "top")
    return core, driver


def capture(image: Path, frames: int, clear: int = 0, holds: tuple = (),
            own_data: bool = False, own_fill: int | None = None) -> dict:
    """One standing race: every frame shown, and the opponent's record.

    ``clear`` is a mask of flag bits taken off the opponent's record;
    ``holds`` are depths it is stood at, 16 frames each, during the
    countdown; ``own_data`` lends it the player's pixel pointer and asset.
    """
    import nfs_runtime as rt
    import probe_car_atlas_map as probe

    core = standing_race(image)
    out = {"frames": {}, "samples": {}, "writes": 0, "staged_after": None,
           "placed": {}}
    still = None                       # the countdown's camera, read once
    for n in range(frames):
        live = _live(core)
        if live:
            base, _view, camera = live
            at = base + OPPONENT * ENTITY
            record = core.read(at, ENTITY)
            flags = struct.unpack_from("<H", record, namers.FLAGS_AT)[0]
            if struct.unpack_from("<h", record, namers.MESH_AT)[0] > 0:
                if clear and flags & clear:
                    _write(core, at + namers.FLAGS_AT,
                           struct.pack("<H", flags & ~clear))
                    out["writes"] += 1
                if own_data and n >= HOLD_FROM - 4:
                    player = core.read(base, ENTITY)
                    pointer = struct.unpack_from("<I", player, DATA_AT)[0]
                    asset = struct.unpack_from("<H", player, namers.ASSET_AT)[0]
                    if n == HOLD_FROM - 4:
                        out["staged_after"] = core.read(
                            pointer + 256 * 200, 256)
                        if own_fill is not None:
                            _write(core, pointer + 256 * 200,
                                   bytes([own_fill]) * 256)
                    _write(core, at + namers.FLAGS_AT, struct.pack(
                        "<H", (flags | FLAG_OWN_DATA) & ~namers.FLAG_ALWAYS_NEAR))
                    _write(core, at + namers.ASSET_AT, struct.pack("<H", asset))
                    _write(core, at + DATA_AT, struct.pack("<I", pointer))
                step = (n - HOLD_FROM) // HOLD_FRAMES
                if holds and n >= HOLD_FROM and step < len(holds):
                    # The camera block is not the countdown's own on every
                    # frame, so the positions come from one reading of it.
                    still = still or camera
                    if step not in out["placed"]:
                        out["placed"][step] = place(
                            still, holds[step],
                            holds[step] * HELD_BEARING[0] // HELD_BEARING[1])
                    x, z = out["placed"][step]
                    _write(core, at + X_AT, struct.pack("<i", x))
                    _write(core, at + Z_AT, struct.pack("<i", z))
        rt.run_frames(core, 1)
        live = _live(core)
        if live:
            base, view, camera = live
            record = core.read(base + OPPONENT * ENTITY, ENTITY)
            x, y, z = struct.unpack_from("<3i", record, X_AT)
            depth, side = walker_view(camera, x, z)
            out["samples"][n] = {
                "flags": struct.unpack_from("<H", record, namers.FLAGS_AT)[0],
                "type": struct.unpack_from("<H", record, namers.TYPE_AT)[0],
                "mesh_number": struct.unpack_from("<h", record, namers.MESH_AT)[0],
                "asset": struct.unpack_from("<H", record, namers.ASSET_AT)[0],
                "field": struct.unpack_from("<h", record, namers.SIZE_AT)[0],
                "depth": depth, "side": side, "x": x, "z": z,
                "height_term": struct.unpack_from("<i", camera, 0x28)[0] + (y >> 8),
                "view": view.hex()}
        out["frames"][n] = struct.pack(
            f"<{SCREEN_W * SCREEN_H}H", *probe.shown_frame(core))
    core.lib.retro_unload_game()
    core.lib.retro_deinit()
    return out


def capture_demo(image: Path, frames: int) -> dict:
    """The attract race: every frame shown, packed, and its three opponents."""
    import zlib

    import nfs_runtime as rt
    import probe_car_atlas_map as probe

    core, _ = rt.open_core(image, "")
    for _label, key, idle in probe.SCRIPT[:-1]:
        if key:
            rt.tap(core, key)
        rt.run_frames(core, idle)
    out = {"frames": [], "samples": []}
    for n in range(frames):
        rt.run_frames(core, 1)
        live = _live(core)
        if live:
            base, _view, camera = live
            for index in DEMO_OPPONENTS:
                record = core.read(base + index * ENTITY, ENTITY)
                x, _y, z = struct.unpack_from("<3i", record, X_AT)
                depth, side = walker_view(camera, x, z)
                out["samples"].append({
                    "frame": n, "record": index, "depth": depth, "side": side,
                    "flags": struct.unpack_from("<H", record, namers.FLAGS_AT)[0],
                    "type": struct.unpack_from("<H", record, namers.TYPE_AT)[0],
                    "asset": struct.unpack_from("<H", record, namers.ASSET_AT)[0],
                    "field": struct.unpack_from("<h", record, namers.SIZE_AT)[0]})
        out["frames"].append(zlib.compress(struct.pack(
            f"<{SCREEN_W * SCREEN_H}H", *probe.shown_frame(core)), 1))
    core.lib.retro_unload_game()
    core.lib.retro_deinit()
    return out


def columns_on_screen(rom: bytes, scale: int, sample: dict, width: int) -> bool:
    """Whether a far card of this record would reach any screen column."""
    if not namers.SPRITE_DEPTH < sample["depth"] <= FAR_CLIP:
        return False
    zoom = (reciprocal(rom, sample["depth"]) * scale) >> 8
    half = (sample["field"] * width) >> namers.CARD_SHIFT
    left = SCREEN_W // 2 + ((zoom * (sample["side"] - half)) >> 16)
    right = SCREEN_W // 2 + ((zoom * (sample["side"] + half)) >> 16)
    return right >= 0 and left < SCREEN_W


def by_tick(a: dict, b: dict) -> list[dict]:
    """The card between two fills, one row per value the depth took."""
    out: list[dict] = []
    for n in sorted(a["frames"]):
        sample = a["samples"].get(n)
        if sample is None:
            continue
        count, box = mask(a["frames"][n], b["frames"][n])
        if out and out[-1]["depth"] == sample["depth"]:
            out[-1]["frames"] += 1
            out[-1]["masked"] += count > 0
            out[-1]["pixels"] = max(out[-1]["pixels"], count)
        else:
            out.append({"depth": sample["depth"], "first_frame": n,
                        "frames": 1, "masked": int(count > 0),
                        "pixels": count})
    return out


def by_hold(rom: bytes, a: dict, b: dict, holds: tuple, size: tuple) -> list[dict]:
    """The card between two fills at each held depth, and where it should be."""
    out = []
    for step, depth in enumerate(holds):
        first = HOLD_FROM + step * HOLD_FRAMES
        window = range(first + HOLD_FRAMES - SETTLED, first + HOLD_FRAMES)
        held = all((a["samples"][n]["x"], a["samples"][n]["z"])
                   == tuple(a["placed"][step]) for n in window)
        steady = [n for n in window if a["samples"][n]["depth"] == depth]
        got = [mask(a["frames"][n], b["frames"][n]) for n in window]
        boxes = Counter(box for count, box in got if count)
        row = {"depth": depth, "position_held": held,
               "settled_frames": SETTLED,
               "frames_the_camera_reads_that_depth": len(steady),
               "masked_frames": sum(1 for count, _ in got if count),
               "pixels": max(count for count, _ in got),
               "box": list(boxes.most_common(1)[0][0]) if boxes else None}
        if depth <= FAR_CLIP and steady:
            sample = a["samples"][steady[0]]
            row["predicted_box"] = list(card_box(
                reciprocal(rom, depth), bytes.fromhex(sample["view"]),
                sample["height_term"], sample["side"], sample["field"], *size))
        out.append(row)
    return out


def frame_rgba(frame: bytes, box: tuple, zoom: int) -> tuple[int, int, bytes]:
    left, right, top, bottom = box
    pixels = struct.unpack(f"<{SCREEN_W * SCREEN_H}H", frame)
    width, height = (right - left + 1) * zoom, (bottom - top + 1) * zoom
    out = bytearray()
    for y in range(height):
        for x in range(width):
            p = pixels[(top + y // zoom) * SCREEN_W + left + x // zoom]
            out += bytes(((p >> 11) * 255 // 31, ((p >> 5) & 63) * 255 // 63,
                          (p & 31) * 255 // 31, 255))
    return width, height, bytes(out)


def main(argv: list[str] | None = None) -> int:
    import probe_car_atlas_map as probe

    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--parts", nargs="+", choices=PARTS,
                        default=list(PARTS[:2]),
                        help="which runs to make; a report already in "
                             "--output keeps the parts not run again")
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch: {digest}")
    rules = far_path(rom)
    work = probe.resolve_work_dir(args.work_dir)
    args.output.mkdir(parents=True, exist_ok=True)
    directory = assets.read_directory(rom)

    def run(tag, data, frames, **how):
        image = work / f"bnfe_far_{tag}.gba"
        image.write_bytes(data)
        print("running", tag, flush=True)
        try:
            return capture(image, frames, **how)
        finally:
            for left in work.glob(f"bnfe_far_{tag}.*"):
                left.unlink(missing_ok=True)

    parts = set(args.parts)
    plain = run("plain", rom, DRIVE_FRAMES if "drive" in parts else SCOUT_FRAMES)
    seen = [s for s in plain["samples"].values() if s["mesh_number"] > 0]
    opponent = Counter((s["flags"] & ~FLAG_DRAWN, s["type"], s["asset"],
                        s["mesh_number"], s["field"]) for s in seen)
    (flags, kind, asset, number, field), _ = opponent.most_common(1)[0]
    source = far_source(directory, asset)
    after = source["record"]
    fills = [fill_asset(rom, after, index) for index in (1, 2)]
    report = {"rom_sha256": digest, "rules": rules,
              "opponent": {"flags": flags, "type": kind, "asset": asset,
                           "mesh_number": number, "field": field,
                           "records_seen": {str(k): v for k, v in opponent.items()}},
              "far_source": source,
              "card_raw_units": list(namers.card(
                  field, source["width"], source["height"]))}

    if "drive" in parts:
        near = run("fill1", fills[0], DRIVE_FRAMES)
        report["flag_intact"] = {
            "frames": DRIVE_FRAMES,
            "frames_changed_by_fill": sum(
                1 for n in plain["frames"] if plain["frames"][n] != near["frames"][n]),
            "deepest_drawn": max(s["depth"] for s in seen if s["flags"] & FLAG_DRAWN)}

        away = [run(f"away{k}", fills[k], DRIVE_FRAMES, clear=namers.FLAG_ALWAYS_NEAR)
                for k in (0, 1)]
        ticks = [t for t in by_tick(*away) if t["depth"] > 0]
        masked = [t for t in ticks if t["masked"]]
        report["drive_away"] = {
            "ram_writes": away[0]["writes"],
            "ticks_with_a_card": len(masked),
            "ticks_between_far_and_clip": sum(
                1 for t in ticks
                if namers.SPRITE_DEPTH < t["depth"] <= FAR_CLIP),
            "first": masked[0] if masked else None,
            "last": masked[-1] if masked else None,
            "tick_before_first": ticks[ticks.index(masked[0]) - 1] if masked else None,
            "tick_after_last": (ticks[ticks.index(masked[-1]) + 1]
                                if masked and masked[-1] is not ticks[-1] else None)}

    if "held" in parts:
        held = {tag: run(tag, data, HOLD_FROM + HOLD_FRAMES * len(HELD_DEPTHS) + 8,
                         clear=flag, holds=HELD_DEPTHS)
                for tag, data, flag in (
                    ("held_plain", rom, 0),
                    ("held_fill1_flagged", fills[0], 0),
                    ("held_clear", rom, namers.FLAG_ALWAYS_NEAR),
                    ("held_clear_fill1", fills[0], namers.FLAG_ALWAYS_NEAR),
                    ("held_clear_fill2", fills[1], namers.FLAG_ALWAYS_NEAR))}
        size = (source["width"], source["height"])
        report["held"] = by_hold(rom, held["held_clear_fill1"],
                                 held["held_clear_fill2"], HELD_DEPTHS, size)
        last = HOLD_FROM + HOLD_FRAMES * len(HELD_DEPTHS)
        report["held_flag_intact"] = {
            "frames": last, "frames_changed_by_fill": sum(
                1 for n in range(last) if held["held_plain"]["frames"][n]
                != held["held_fill1_flagged"]["frames"][n])}
        # The low-detail mesh: the two runs are frame-locked only until they
        # first differ, so only the first two holds are read.
        detail = []
        for step, depth in enumerate(HELD_DEPTHS[:2]):
            first = HOLD_FROM + step * HOLD_FRAMES
            got = [mask(held["held_plain"]["frames"][n], held["held_clear"]["frames"][n])
                   for n in range(first, first + HOLD_FRAMES)]
            boxes = Counter(box for count, box in got if count)
            detail.append({"depth": depth, "frames": HOLD_FRAMES,
                           "frames_differing": sum(1 for count, _ in got if count),
                           "box": list(boxes.most_common(1)[0][0]) if boxes else None})
        report["low_detail"] = {
            "frames_identical_before": sum(
                1 for n in range(HOLD_FROM) if held["held_plain"]["frames"][n]
                == held["held_clear"]["frames"][n]),
            "holds": detail}

        shown = HOLD_FROM + HOLD_FRAMES * HELD_DEPTHS.index(4097) + HOLD_FRAMES - 1
        before = HOLD_FROM + HOLD_FRAMES * HELD_DEPTHS.index(4096) + HOLD_FRAMES - 1
        card = report["held"][HELD_DEPTHS.index(4097)]["predicted_box"]
        centre = ((card[0] + card[1]) // 2, (card[2] + card[3]) // 2)
        box = (max(0, centre[0] - 40), min(SCREEN_W - 1, centre[0] + 39),
               max(0, centre[1] - 24), min(SCREEN_H - 1, centre[1] + 23))
        tiles = [frame_rgba(held[tag]["frames"][n], box, 4)
                 for tag, n in (("held_clear_fill1", before),
                                ("held_clear_fill1", shown),
                                ("held_clear", shown))]
        width = sum(t[0] for t in tiles) + 8 * (len(tiles) - 1)
        height = tiles[0][1]
        sheet = bytearray(b"\x20\x20\x20\xff" * (width * height))
        left = 0
        for w, h, data in tiles:
            for y in range(h):
                sheet[(y * width + left) * 4:(y * width + left + w) * 4] = \
                    data[y * w * 4:(y + 1) * w * 4]
            left += w + 8
        write_rgba_png(args.output / "far_card.png", width, height, bytes(sheet))
        report["sheet"] = {"file": "far_card.png", "screen_box": list(box),
                           "zoom": 4, "tiles": ["4096, filled", "4097, filled",
                                                "4097, the cartridge's own page"]}

    if "own-data" in parts:
        own = [run(f"own{index}", rom,
                   HOLD_FROM + HOLD_FRAMES * len(OWN_DATA_DEPTHS) + 8,
                   holds=OWN_DATA_DEPTHS, own_data=True, own_fill=index)
               for index in (1, 2)]
        staged = own[0]["staged_after"]
        rows = by_hold(rom, own[0], own[1], OWN_DATA_DEPTHS, FAR_CAR)
        report["own_data"] = {
            "bytes_after_the_staged_atlas_nonzero":
                sum(1 for value in staged if value) if staged else None,
            "holds": rows}

    if "demo" in parts:
        def run_demo(tag, data):
            image = work / f"bnfe_far_{tag}.gba"
            image.write_bytes(data)
            print("running", tag, flush=True)
            try:
                return capture_demo(image, DEMO_FRAMES)
            finally:
                for left in work.glob(f"bnfe_far_{tag}.*"):
                    left.unlink(missing_ok=True)

        first = run_demo("demo_scout", rom)
        last = [s for s in first["samples"] if s["record"] == DEMO_OPPONENTS[-1]]
        own = sorted({s["asset"] for s in first["samples"]})
        # The record after the LAST opponent's atlas is nobody's own page,
        # so filling it marks a far card and no mesh.
        after_last = far_source(directory, last[0]["asset"])
        if after_last["record"] in own:
            raise SystemExit("the record to fill is an opponent's own atlas")
        pair = [run_demo(f"demo{index}", fill_asset(rom, after_last["record"], index))
                for index in (1, 2)]
        scale = struct.unpack_from(
            "<i", bytes.fromhex(plain["samples"][HOLD_FROM]["view"]), 0x1C)[0]
        far = [s for s in first["samples"]
               if namers.SPRITE_DEPTH < s["depth"] <= FAR_CLIP]
        report["demo"] = {
            "frames": DEMO_FRAMES,
            "opponents": sorted({(s["record"], s["flags"] & ~FLAG_DRAWN, s["type"],
                                  s["asset"], s["field"])
                                 for s in first["samples"]}),
            "filled_record": after_last["record"],
            "runs_follow_the_same_path": pair[0]["samples"] == pair[1]["samples"],
            "opponent_frames_between_far_and_clip": len(far),
            "of_which_a_card_would_reach_the_screen": sum(
                1 for s in far if columns_on_screen(
                    rom, scale, s, after_last["width"])),
            "frames_changed_by_fill": sum(
                1 for a, b in zip(pair[0]["frames"], pair[1]["frames"]) if a != b)}

    path = args.output / "far_rule.json"
    if path.is_file():
        kept = json.loads(path.read_text(encoding="utf-8"))
        if kept.get("rom_sha256") == digest:
            report = {**kept, **report}
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in report if k != "rules"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
