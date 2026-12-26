r"""Build the NFS Underground 2 car texture atlases from the cartridge alone.

This reproduces the native pipeline end to end, so an atlas is a **native**
asset rather than something lifted from a runtime capture:

  1. LZSS-decode a car's stream (../../scripts/nfs_lzss.py), giving 51,200
     bytes of values 0-31.
  2. Read the whole payload as a 256 x 200 8bpp image. 256 x 200 is exactly
     51,200, and it is what the cartridge's own asset descriptor says: the
     1,008-record table at ROM 0x35EA84 carries each asset's offset, width and
     height, and all 18 car atlases are entered there as 256 x 200.
  3. Apply the palette bases exactly as the routine at ROM 0x147E54 does, in
     place over the block:
         v <= 0x0F        ->  v + base_lo
         0x10 <= v <= 0x1F ->  v - 0x10 + base_hi
         v > 0x1F          ->  unchanged
     For the captured race the bases are 0xD0 (the red body ramp) and 0xC0
     (the grey/chrome ramp). base_lo is the car's paint colour, so changing it
     is how the engine recolours a car.

**Correction (EXP-0003).** This tool previously skipped 0x210 bytes and read
256 x 192, because the staged copy was compared at EWRAM 0x0201B000 while the
decoder actually writes from 0x0201ADF0. 0x210 is 528 bytes, which is two rows
plus sixteen texels, so every atlas came out shifted two rows down and sixteen
texels across; the side view's nose wrapped onto the opposite edge. The skip is
now zero and the height 200. The byte-level agreement with the capture is
unchanged — it is the same memory — but the framing, and therefore the UV
mapping, was wrong.

Accuracy against the captured staging buffer at 0x0201ADF0: the body reproduces
exactly, and the differing bytes sit in the wheel-arch strip near the bottom.
That strip is not a defect: the cartridge stores the car's lower body with
**empty wheel arches**, and the engine composites the chosen rims into the
atlas at run time. So the atlas this tool builds is the complete cartridge
asset, wheels excluded.

**The rims (model spec section 8df).** The compositing is read and modelled:
rim_placement names a car's rim and its two wheel squares from the part table
at 0x782B28, stage_rim is the staging rule of ROM 0x147E2C, and
composite_rims is the turning blit of ROM 0x104054, checked change for change
against a running race (scripts/probe_rim_blit.py). --rims exports the 19
designs and, under with_rims/, every car's atlas with its stock rim in place.

The source ROM is opened read-only; all output goes under --output.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/build_car_texture.py `
        --rom "baserom.gba" `
        --palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin `
        --output assets/native/car_texture
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# python -I implies -P, so the script's own directory is NOT on sys.path:
# a sibling module has to be added explicitly.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import nfs_lzss  # noqa: E402
from gba3dkit.png import write_rgba_png  # noqa: E402

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

STREAM_OFFSET = 0x1FB3B4

# Every 51,200-byte LZSS stream in the cartridge. A census of all 0x10-marker
# offsets found exactly these, all 4-aligned, all with distinct payloads whose
# values are 0..31. EXP-0003 then found the cartridge's own car table, which
# names one of these per car through an asset id, so the list is no longer a
# census result alone: CAR_ASSET_IDS resolves to exactly these 18 offsets
# through the asset directory, in this order, and the tests assert it.
CAR_STREAMS = [
    0x1F51AC, 0x1F8620, 0x1FB3B4, 0x1FE204, 0x2013BC, 0x2044D4,
    0x206D18, 0x2096F0, 0x20C42C, 0x20F11C, 0x233C24, 0x236538,
    0x239080, 0x23B9A8, 0x3301D8, 0x332940, 0x335418, 0x337B60,
]

# The asset id each car record carries, in car order. Resolving these through
# ASSET_TABLE reproduces CAR_STREAMS.
CAR_ASSET_IDS = [
    2, 4, 6, 8, 10, 12, 14, 16, 18, 20,
    202, 204, 206, 208,
    940, 941, 942, 943,
]

# Nine 1,600-byte streams decoding to 40x40 8bpp discs: the alloy wheel
# catalogue. Their indices are offset by 0x10, so a rim texel is
# value - 0x10 within a ramp, the same convention as the atlas.
RIM_STREAMS = [
    0x22A17C, 0x22A9C8, 0x22ABEC, 0x22AE10, 0x22B414,
    0x22BC1C, 0x22BDFC, 0x22C208, 0x22C428,
]
RIM_SIZE = 40
# The atlas is the whole decoded payload: 256 x 200 is exactly 51,200 bytes and
# is what the asset descriptor table records. Kept at zero rather than removed
# because callers slice with it.
ATLAS_SKIP = 0
ATLAS_WIDTH = 256
ATLAS_HEIGHT = 200
ATLAS_BYTES = ATLAS_WIDTH * ATLAS_HEIGHT

# Where the native decoder writes the atlas, established in the texture spec.
ATLAS_EWRAM = 0x0201ADF0

# The cartridge's own asset directory: 1,008 records of 36 bytes, each holding
# an asset's offset (relative to DATA_BASE), its width and its height. Record i
# describes asset id i + 1. This is what settles the 256 x 200 geometry, and it
# is how a car record's asset id resolves to a stream.
ASSET_TABLE = {
    "start": 0x35EA84,
    "record_size": 36,
    "count": 1008,
    "data_base": 0x1F51A4,
    "offset_at": 28,
    "size_at": 32,
    "id_at": 20,
}

# Palette ramp bases, as passed to the routine at ROM 0x147E54 in the captured
# race. base_lo is the body colour.
DEFAULT_BASE_LO = 0xD0
DEFAULT_BASE_HI = 0xC0

# The wheel-arch strip, in the corrected 200-row framing: the rows that differ
# between this tool's output and the captured staging buffer, measured, not
# assumed. The cartridge leaves the arches empty here and the engine blits the
# selected rims in at run time.
WHEEL_ROWS = range(166, 196)

# --- The rims, as the game puts them in the atlas (model spec section 8df) ---
#
# The directory holds NINETEEN rim designs, assets 154..172, each 40 x 40.
# RIM_STREAMS above lists the nine a census of clean streams found: the other
# ten end, like every stream of this bank, on a few pixels decoded from the
# next asset, and those carry values the census refused.
RIM_ASSET_IDS = list(range(154, 173))

# Staging, the routine at ROM 0x147E2C as the rim set-up at 0x10421C calls it:
# a texel equal to RIM_KEY becomes 0, the blitter's "draw nothing"; every
# other texel has RIM_BASE added, which lands 0x11..0x1F on palette entries
# 0xC1..0xCF, the grey ramp the atlas's own second ramp uses.
RIM_KEY = 0x10
RIM_BASE = 0xB0

# What a car's parts put in its atlas. PLACEMENTS is 3,168 records of
# (s16 x, s16 y, s16 asset id, s16 0); x = -1 means "nothing in the atlas".
# PART_TABLE follows it at once: per car, 104 pairs of (u16 count, u16 first
# placement). Pairs 36..54 are the 19 rim choices, two placements each -- the
# two wheels of the side view. The rim routines address them directly, at
# 0x782BB8 + 416 * car + 4 * choice.
PLACEMENTS = {"start": 0x77C828, "record_size": 8, "count": 3168}
PART_TABLE = {
    "start": 0x782B28,
    "record_size": 416,
    "cars": 18,
    "pairs": 104,
    "first_rim_pair": 36,
    "rim_choices": 19,
}

# The engine's sine table: 0x2000 signed halfwords over half a turn, 0x4000
# for 1.0. A full turn is TURN angle units; cosine is sine a quarter on.
SINE_TABLE = {"start": 0x757738, "entries": 0x2000}
TURN = 0x4000
SINE_ONE = 0x4000


# The garage backdrop panorama, settled by EXP-0003 part three. It sits
# immediately after the vehicle bank's per-face index counts, which is why it
# was first read as a parallel per-face array, and then -- once rendered 128
# bytes to a line -- as a table of shading ramps. It is neither: it is an 8bpp
# image, 512 texel columns of 128 texels, stored COLUMN-MAJOR, which the garage
# draws as vertical spans. Writing a ramp into one 128-byte group puts that
# ramp on screen as a vertical run, top to bottom, and the neighbouring group
# lands on the neighbouring screen column.
GARAGE_BACKDROP = {
    "start": 0x37A93C,
    "end": 0x38A93C,
    "column_bytes": 128,     # one stored group = one texel column, top to bottom
    "columns": 512,
}


def garage_backdrop(rom: bytes) -> list[bytes]:
    """The backdrop's texel columns, as stored palette indices."""
    t = GARAGE_BACKDROP
    return [rom[t["start"] + k * t["column_bytes"]: t["start"] + (k + 1) * t["column_bytes"]]
            for k in range(t["columns"])]


# The vinyls the game sells, found by walking the asset directory rather than
# by a hard-coded list. Each one is an 8bpp image whose every texel sits in a
# SINGLE 16-entry palette ramp based at 0xE0 or 0xF0 -- the same shade-within-a-
# ramp encoding the car body uses at 0xC0, one ramp lower -- with shade 0 as
# the empty area. No vinyl mixes the two ramps.
DECAL_RAMP_BASES = (0xE0, 0xF0)
DECAL_SHADES = 16
DECAL_MIN_PIXELS = 256


def decal_assets(rom: bytes) -> list[dict]:
    """Directory entries that carry a vinyl, with the ramp each one uses.

    The test is the encoding, not the id: an entry qualifies when it decodes to
    exactly the width and height the directory declares and every texel falls
    in one ramp. That way the list is derived from the cartridge and a wrong
    guess shows up as a missing or extra entry rather than silently.
    """
    out = []
    for asset_id in range(1, ASSET_TABLE["count"] + 1):
        try:
            entry = asset_entry(rom, asset_id)
        except ValueError:
            continue
        pixels = entry["width"] * entry["height"]
        if pixels < DECAL_MIN_PIXELS or not 0 < entry["offset"] < len(rom):
            continue
        try:
            payload, consumed = nfs_lzss.decode(rom, entry["offset"])
        except Exception:
            continue
        if len(payload) != pixels:
            continue
        data = payload[:pixels]
        # The decoder overruns by a few bytes at the very end, exactly as it
        # does on the car atlas, so the final row is excluded from the test and
        # counted separately rather than disqualifying the asset.
        body = data[:entry["width"] * (entry["height"] - 1)] or data
        for base in DECAL_RAMP_BASES:
            if all(base <= v < base + DECAL_SHADES for v in body):
                counts = [0] * DECAL_SHADES
                for v in body:
                    counts[v - base] += 1
                strays = sum(1 for v in data[len(body):]
                             if not base <= v < base + DECAL_SHADES)
                out.append({**entry, "ramp_base": base, "compressed_bytes": consumed,
                            "shade_counts": counts, "overrun_bytes": strays})
                break
    return out


def decal_rgba(data: bytes, base: int, palette: list[bytes]) -> bytes:
    """RGBA for a vinyl: shade 0 is the empty area and is written transparent."""
    buf = bytearray()
    for v in data:
        shade = v - base
        buf.extend(bytes((0, 0, 0, 0)) if shade == 0 else bytes(palette[v][:3]) + bytes([255]))
    return bytes(buf)


# The paints the game sells, under the menu entry the screen renders as PAINTS
# (the ROM string is at 0x74B034). Picking one rewrites palette entries 209-223
# -- the fifteen shades above DEFAULT_BASE_LO -- and nothing else: entry 208 and
# the whole DEFAULT_BASE_HI ramp at 192-207 stay put. So a car's paint is not a
# base index to be discovered per car; the base is fixed and the ramp loaded
# into it is chosen from this table.
PAINT_TABLE = {
    "start": 0x1F2338,
    "record_size": 0x20,
    "count": 48,
    "shades": 15,
    "first_shade_entry": 209,
    "name_key": "TEXT_UGBODY_PAINTS{n}",   # record r carries suffix r + 1
}


def paint_ramps(rom: bytes) -> list[dict]:
    """Every paint's fifteen BGR555 shades, plus the halfword that precedes them.

    Each record is sixteen halfwords. The last fifteen are what the engine
    writes into palette entries 209-223, checked against a runtime capture.
    The first is a mid-tone of the same hue that is NOT written there; what
    reads it is undecoded, so it is carried rather than dropped.
    """
    table = PAINT_TABLE
    out = []
    for index in range(table["count"]):
        base = table["start"] + index * table["record_size"]
        values = [struct.unpack_from("<H", rom, base + 2 * i)[0] for i in range(16)]
        out.append({"index": index, "record_offset": base,
                    "name_key": table["name_key"].format(n=index + 1),
                    "leading_halfword": values[0], "shades": values[1:]})
    return out


# The far picture: the 16 x 16 image the entity walker draws for a car further
# than 0x1000 (model spec sections 8da and 8de). Fourteen directory records
# hold it and all fourteen are the same 112 bytes, so there is ONE picture,
# and what tells a car's from another's is the paint loaded at base_lo.
FAR_ZOOM = 8
FAR_SHEET_ZOOM = 4
FAR_SHEET_COLUMNS = 7
FAR_SHEET_GAP = 4


def bgr555_rgba(value: int) -> tuple[int, int, int, int]:
    return ((value & 31) * 255 // 31, ((value >> 5) & 31) * 255 // 31,
            ((value >> 10) & 31) * 255 // 31, 255)


def painted(palette: list, shades: list[int]) -> list:
    """The palette with one paint loaded: entries 209-223 take its shades."""
    table = PAINT_TABLE
    if len(palette) != 256 or len(shades) != table["shades"]:
        raise ValueError(f"a palette is 256 entries and a paint {table['shades']} "
                         f"shades; got {len(palette)} and {len(shades)}")
    out = list(palette)
    for k, value in enumerate(shades):
        out[table["first_shade_entry"] + k] = bgr555_rgba(value)
    return out


def far_rgba(pixels: bytes, own: int, palette: list,
             base_lo: int = DEFAULT_BASE_LO,
             base_hi: int = DEFAULT_BASE_HI) -> bytes:
    """RGBA for the far picture, through the two ramps its car's atlas uses.

    ``own`` is how many of the pixels the picture's own stream holds; the
    rest are decoded from the next asset's first bytes and are written
    transparent rather than coloured. A value outside the two ramps among
    the picture's own pixels is refused: it would mean another palette.
    """
    if not 0 < own <= len(pixels):
        raise ValueError(f"{own} own pixels in an image of {len(pixels)}")
    stray = sorted({v for v in pixels[:own] if v > 0x1F})
    if stray:
        raise ValueError(f"indices {stray} are in neither of the car's ramps")
    ramped = apply_ramps(pixels[:own], base_lo, base_hi)
    out = bytearray()
    for value in ramped:
        out += bytes(palette[value])
    out += bytes(4) * (len(pixels) - own)
    return bytes(out)


def zoomed(rgba: bytes, width: int, height: int, zoom: int) -> bytes:
    """Nearest-neighbour enlargement, for looking at a 16 x 16 image."""
    out = bytearray()
    for y in range(height):
        row = bytearray()
        for x in range(width):
            row += rgba[4 * (y * width + x):4 * (y * width + x) + 4] * zoom
        out += row * zoom
    return bytes(out)


def far_sheet(tiles: list[bytes], size: int, columns: int = FAR_SHEET_COLUMNS,
              gap: int = FAR_SHEET_GAP) -> tuple[int, int, bytes]:
    """Square RGBA tiles laid out in rows, transparent between them."""
    if not tiles or any(len(tile) != 4 * size * size for tile in tiles):
        raise ValueError("every tile must be size x size RGBA")
    rows = -(-len(tiles) // columns)
    width = columns * size + (columns - 1) * gap
    height = rows * size + (rows - 1) * gap
    sheet = bytearray(4 * width * height)
    for k, tile in enumerate(tiles):
        left, top = (k % columns) * (size + gap), (k // columns) * (size + gap)
        for y in range(size):
            at = 4 * ((top + y) * width + left)
            sheet[at:at + 4 * size] = tile[4 * y * size:4 * (y + 1) * size]
    return width, height, bytes(sheet)


def asset_entry(rom: bytes, asset_id: int) -> dict:
    """One record of the cartridge asset directory, resolved to a ROM offset."""
    table = ASSET_TABLE
    if not 1 <= asset_id <= table["count"]:
        raise ValueError(f"asset id {asset_id} outside 1..{table['count']}")
    base = table["start"] + (asset_id - 1) * table["record_size"]
    stored_id = struct.unpack_from("<H", rom, base + table["id_at"])[0]
    if stored_id != asset_id:
        raise ValueError(f"asset record {asset_id} carries id {stored_id}")
    relative = struct.unpack_from("<I", rom, base + table["offset_at"])[0]
    width, height = struct.unpack_from("<2H", rom, base + table["size_at"])
    return {
        "id": asset_id,
        "record_offset": base,
        "offset": relative + table["data_base"],
        "width": width,
        "height": height,
    }


def apply_ramps(block: bytes, base_lo: int, base_hi: int) -> bytes:
    out = bytearray(len(block))
    for i, v in enumerate(block):
        if v <= 0x0F:
            out[i] = (v + base_lo) & 0xFF
        elif v <= 0x1F:
            out[i] = (v - 0x10 + base_hi) & 0xFF
        else:
            out[i] = v
    return bytes(out)


def part_placements(rom: bytes, car: int, pair: int) -> list[dict]:
    """The atlas placements one part choice of one car names."""
    table = PART_TABLE
    if not 0 <= car < table["cars"]:
        raise ValueError(f"car {car} outside 0..{table['cars'] - 1}")
    if not 0 <= pair < table["pairs"]:
        raise ValueError(f"pair {pair} outside 0..{table['pairs'] - 1}")
    at = table["start"] + car * table["record_size"] + pair * 4
    count, first = struct.unpack_from("<2H", rom, at)
    if first + count > PLACEMENTS["count"]:
        raise ValueError(f"car {car} pair {pair} names placements {first}..{first + count - 1}, "
                         f"past the table's {PLACEMENTS['count']}")
    found = []
    for index in range(first, first + count):
        x, y, asset_id, spare = struct.unpack_from(
            "<4h", rom, PLACEMENTS["start"] + index * PLACEMENTS["record_size"])
        found.append({"placement": index, "x": x, "y": y, "asset_id": asset_id,
                      "spare": spare})
    return found


def rim_placement(rom: bytes, car: int, choice: int = 0) -> dict:
    """Which rim a car's choice names, and where its two wheels sit.

    Refuses anything the rim routine at 0x104054 could not draw as read: a
    choice that does not name two placements of one 40 x 40 asset.
    """
    if not 0 <= choice < PART_TABLE["rim_choices"]:
        raise ValueError(f"rim choice {choice} outside 0..{PART_TABLE['rim_choices'] - 1}")
    found = part_placements(rom, car, PART_TABLE["first_rim_pair"] + choice)
    if len(found) != 2:
        raise ValueError(f"car {car} rim {choice}: {len(found)} placements, not 2")
    first, second = found
    if first["asset_id"] != second["asset_id"]:
        raise ValueError(f"car {car} rim {choice}: the wheels name assets "
                         f"{first['asset_id']} and {second['asset_id']}")
    if first["x"] < 0 or second["x"] < 0:
        raise ValueError(f"car {car} rim {choice}: a wheel has no place in the atlas")
    entry = asset_entry(rom, first["asset_id"])
    if (entry["width"], entry["height"]) != (RIM_SIZE, RIM_SIZE):
        raise ValueError(f"asset {entry['id']} is {entry['width']} x {entry['height']}, "
                         f"not a {RIM_SIZE} x {RIM_SIZE} rim")
    return {
        "car": car,
        "choice": choice,
        "asset_id": entry["id"],
        "offset": entry["offset"],
        "placement": first["placement"],
        "wheels": [(first["x"], first["y"]), (second["x"], second["y"])],
    }


def stage_rim(payload: bytes) -> bytes:
    """A decoded rim as the set-up leaves it in memory (ROM 0x147E2C)."""
    return bytes(0 if v == RIM_KEY else (v + RIM_BASE) & 0xFF for v in payload)


def sine_table(rom: bytes) -> tuple[int, ...]:
    """The engine's half-turn sine table."""
    table = SINE_TABLE
    values = struct.unpack_from(f"<{table['entries']}h", rom, table["start"])
    if values[0] != 0 or values[table["entries"] // 2] != SINE_ONE:
        raise ValueError("no sine table at 0x%X" % table["start"])
    return values


def _sine(table, angle: int) -> int:
    angle &= TURN - 1
    if angle < TURN // 2:
        return table[angle]
    return -table[angle - TURN // 2]


def composite_rims(atlas: bytes, rim: bytes, wheels, angle: int = 0, sine=None,
                   around: tuple[bytes, bytes] | None = None) -> tuple[bytes, int]:
    """Draw a staged rim on both wheels, as the routine at ROM 0x104054 does.

    The game does not paste the 40 x 40 image. It draws, at each wheel, the
    30 x 30 square five texels inside the placement, sampling the rim through
    a rotation about its centre at one texel per texel (16.16 steps of
    4 * cosine and 4 * sine); a staged texel of 0 leaves the atlas alone.
    One walk writes both wheels: the second is the first plus a fixed offset.

    ``angle`` is in the engine's units, TURN to a turn. At 0 no table is
    needed. A turned square reaches up to three texels past the rim's own
    1,600 bytes at its corners; the game reads whatever the heap holds there.
    ``around`` is (bytes before, bytes after) for a caller that has them;
    without it those texels draw nothing. Returns the atlas and the number of
    texels read outside the rim.
    """
    size = RIM_SIZE
    if len(rim) != size * size:
        raise ValueError(f"a rim is {size * size} bytes, not {len(rim)}")
    if len(atlas) != ATLAS_BYTES:
        raise ValueError(f"an atlas is {ATLAS_BYTES} bytes, not {len(atlas)}")
    if len(wheels) != 2:
        raise ValueError("a car's side view has two wheels")
    (x, y), (x2, y2) = wheels
    inset = size >> 3
    for wx, wy in wheels:
        if not (0 <= wx + inset and wx + size - inset <= ATLAS_WIDTH
                and 0 <= wy + inset and wy + size - inset <= ATLAS_HEIGHT):
            raise ValueError(f"wheel at ({wx}, {wy}) does not fit the atlas")
    if angle % TURN == 0:
        cos, sin, cos_back, sin_back = SINE_ONE, 0, SINE_ONE, 0
    else:
        if sine is None:
            raise ValueError("a turned rim needs the sine table")
        cos, sin = _sine(sine, angle + TURN // 4), _sine(sine, angle)
        cos_back, sin_back = _sine(sine, -angle + TURN // 4), _sine(sine, -angle)
    du_dx, dv_dx, du_dy, dv_dy = cos * 4, sin * 4, -sin * 4, cos * 4
    reach = (inset - (size - inset)) * 2          # -60: minus half the square, times 4
    u_row = reach * cos_back + reach * sin_back
    v_row = reach * -sin_back + reach * cos_back
    second = (y2 - y) * ATLAS_WIDTH + (x2 - x)
    centre = (size >> 1) * size + (size >> 1)
    before, after = around if around else (b"", b"")
    out = bytearray(atlas)
    outside = 0
    side = size - 2 * inset
    for row in range(side):
        u, v = u_row, v_row
        at = (y + inset + row) * ATLAS_WIDTH + x + inset
        for _ in range(side):
            texel = centre + (v >> 16) * size + (u >> 16)
            if 0 <= texel < len(rim):
                value = rim[texel]
            else:
                outside += 1
                if texel < 0 and -texel <= len(before):
                    value = before[texel]
                elif texel >= len(rim) and texel - len(rim) < len(after):
                    value = after[texel - len(rim)]
                else:
                    value = 0
            if value:
                out[at + second] = value
                out[at] = value
            at += 1
            u += du_dx
            v += dv_dx
        u_row += du_dy
        v_row += dv_dy
    return bytes(out), outside


def rim_atlas(rom: bytes, car: int, base_lo: int, base_hi: int, choice: int = 0,
              angle: int = 0) -> tuple[bytes, dict]:
    """One car's atlas with one rim choice drawn in, from the cartridge alone."""
    if not 0 <= car < len(CAR_STREAMS):
        raise ValueError(f"car {car} outside 0..{len(CAR_STREAMS) - 1}")
    atlas, info = build(rom, base_lo, base_hi, CAR_STREAMS[car])
    place = rim_placement(rom, car, choice)
    payload, _ = nfs_lzss.decode(rom, place["offset"])
    rim = stage_rim(payload[:RIM_SIZE * RIM_SIZE])
    sine = sine_table(rom) if angle % TURN else None
    drawn, outside = composite_rims(atlas, rim, place["wheels"], angle, sine)
    info["rim"] = {
        "choice": choice,
        "asset_id": place["asset_id"],
        "offset_hex": f"0x{place['offset']:07X}",
        "wheels": [list(w) for w in place["wheels"]],
        "angle": angle,
        "texels_changed": sum(1 for a, b in zip(atlas, drawn) if a != b),
        "texels_read_outside_the_rim": outside,
    }
    return drawn, info


# --- The rest of the part table (model spec section 8dg) -------------------
#
# The car set-up at ROM 0x10355C reads one byte of the 51-byte profile per
# kind of part and draws the placements of one pair, in this order, into the
# atlas as decoded -- BEFORE the ramps -- then runs the ramps, then draws the
# neons. A byte of 0 is "unmodified"; choice c is pair first_pair + c - 1.
# Each kind was matched in the garage against the atlas the game stages
# (EXP-0015): the menu's name is the key here.
#
# rule "paste": every texel but the key is written (ROM 0x14793C).
# rule "spare": likewise, but a texel of the atlas that is 0, or inside
#               ``range``, is left alone (ROM 0x147B44) -- a vinyl goes on
#               paint, shades 0x01..0x0F, and not on glass or chrome.
# rule "only":  written only where the atlas is inside ``range``, with
#               ``add`` added (ROM 0x147C54).
PARTS = {
    "front_bumper": {"profile_byte": 1, "first_pair": 0, "choices": 12, "rule": "paste"},
    "rear_bumper": {"profile_byte": 2, "first_pair": 12, "choices": 12, "rule": "paste"},
    "side_skirt": {"profile_byte": 3, "first_pair": 24, "choices": 6, "rule": "paste"},
    "hood_scoop": {"profile_byte": 9, "first_pair": 30, "choices": 6, "rule": "spare",
                   "range": (0x0F, 0x1F)},
    "vinyl": {"profile_byte": 6, "first_pair": 62, "choices": 42, "rule": "spare",
              "range": (0x10, 0x1F)},
    "roof_scoop": {"profile_byte": 10, "first_pair": 55, "choices": 6, "rule": "paste"},
    # The neons' byte is their COLOUR, 1 to 6 (section 8dh): every colour
    # draws the same pair, and the colour is five palette entries.
    "neons": {"profile_byte": 11, "first_pair": 61, "choices": 6, "one_pair": True,
              "rule": "only", "range": (0xC1, 0xC1), "add": 0x90, "after_ramps": True},
}

# --- The colours of the vinyls and of the neons (model spec section 8dh) ---
#
# A vinyl has no ramp of its own. Its texels are palette entries 0xE0..0xFF
# -- 0xE1..0xEF and 0xF1..0xFF once the two keys are set aside -- and those
# thirty colours are simply part of every scene's palette: the garage's at
# 0x38AB44 and each of the five banks the tracks share at 0x659B84 hold the
# same thirty. So a vinyl looks the same everywhere and needs no capture.
VINYL_PALETTE = {
    "garage_palette": 0x38AB44,
    "track_palette": 0x659B84,
    "track_banks": 5,
    "bank_bytes": 0x200,
    "first_entry": 0xE0,
    "entries": 32,
    "keys": (0xE0, 0xF0),
}

# The neons' colours follow the 48 paints in the same array of 32-byte
# records: six records, of which halfwords 11..15 are written to palette
# entries 0x9B..0x9F -- the values the neon strips hold in the atlas. The
# routine at ROM 0x1042E0 loads record (colour - 1), and writes five zeros
# when the car has no neons. The first eleven halfwords are filler.
NEON_TABLE = {
    "start": 0x1F2938,
    "record_size": 0x20,
    "count": 6,
    "first_halfword": 11,
    "shades": 5,
    "first_entry": 0x9B,
    "filler": 0x7C1F,
    "name_key": "TEXT_UGNEON{n}",          # NEONS 1 .. NEONS 6
}


# --- The window tint (model spec section 8dj) ------------------------------
#
# The glass of a car is two palette entries: 0xC0, what the stored value
# 0x10 shows, and 0xD0, what the stored value 0 shows. The routine at ROM
# 0x100290 rewrites both whenever it runs: it takes ONE colour -- halfword 12
# of the paint record the tint names, so there are as many tints as paints
# and tint 0, "untinted", is the glass of record 0 -- and scales it by a
# factor out of 32 that follows an angle: |sine| for 0xC0, |cosine| for
# 0xD0, each shifted right by TINT["shift"] and held between the two bounds.
# The glass glints as the car turns. The angle is the car's heading in one
# call and the view's in the two others.
TINT = {
    "halfword": 12,
    "entries": (0xC0, 0xD0),
    "shift": 9,
    "factor_min": 0x10,
    "factor_max": 0x1C,
    "profile_byte": 8,
}
# The angle the garage's ACCESSORIES screens hold while a tint is previewed,
# as EXP-0018 read it: both entries get factor 23 there. An observation, used
# as this export's default; not a constant of the cartridge.
GARAGE_TINT_ANGLE = 10247


def tint_source(rom: bytes, tint: int) -> int:
    """The one BGR555 colour a tint is made from."""
    table = PAINT_TABLE
    if not 0 <= tint < table["count"]:
        raise ValueError(f"tint {tint} outside 0..{table['count'] - 1}")
    return struct.unpack_from(
        "<H", rom, table["start"] + tint * table["record_size"] + 2 * TINT["halfword"])[0]


def tint_factor(sine_value: int) -> int:
    """A sine as the table holds it, turned into a brightness out of 32."""
    factor = abs(sine_value >> TINT["shift"])       # the shift is arithmetic
    return max(TINT["factor_min"], min(TINT["factor_max"], factor))


def tint_colours(rom: bytes, tint: int, angle: int, sine) -> tuple[int, int]:
    """Palette entries 0xC0 and 0xD0 for a tint at an angle, BGR555."""
    colour = tint_source(rom, tint)
    channels = [((colour >> shift) & 31) << 3 for shift in (0, 5, 10)]
    out = []
    for quarter in (0, TURN // 4):
        factor = tint_factor(_sine(sine, angle + quarter))
        red, green, blue = (channel * factor >> 8 for channel in channels)
        out.append(red | green << 5 | blue << 10)
    return out[0], out[1]


def part_pair(kind: str, choice: int) -> int:
    """The pair of a car's record that one choice of one kind draws."""
    part = PARTS[kind]
    if not 1 <= choice <= part["choices"]:
        raise ValueError(f"{kind} choice {choice} outside 1..{part['choices']}")
    return part["first_pair"] + (0 if part.get("one_pair") else choice - 1)


def vinyl_palette(rom: bytes) -> list[int]:
    """Palette entries 0xE0..0xFF as the cartridge stores them, BGR555.

    Refuses a cartridge whose scene palettes do not agree on the thirty
    colours a vinyl can show: then there would be no one answer.
    """
    table = VINYL_PALETTE
    span = 2 * table["entries"]
    first = 2 * table["first_entry"]
    at = table["garage_palette"] + first
    if at + span > len(rom):
        raise ValueError("no garage palette at 0x%X" % table["garage_palette"])
    garage = list(struct.unpack_from(f"<{table['entries']}H", rom, at))
    shown = [k for k in range(table["entries"])
             if table["first_entry"] + k not in table["keys"]]
    for bank in range(table["track_banks"]):
        at = table["track_palette"] + bank * table["bank_bytes"] + first
        if at + span > len(rom):
            raise ValueError("no track palette at 0x%X" % table["track_palette"])
        other = struct.unpack_from(f"<{table['entries']}H", rom, at)
        if any(other[k] != garage[k] for k in shown):
            raise ValueError(f"track palette bank {bank} holds other vinyl colours")
    if any(value & 0x8000 for value in garage):
        raise ValueError("the vinyl entries are not BGR555 colours")
    return garage


def neon_ramps(rom: bytes) -> list[dict]:
    """The six neon colours: five BGR555 shades each, darkest first."""
    table = NEON_TABLE
    out = []
    for index in range(table["count"]):
        base = table["start"] + index * table["record_size"]
        if base + table["record_size"] > len(rom):
            raise ValueError("no neon record at 0x%X" % base)
        values = struct.unpack_from("<16H", rom, base)
        if any(v != table["filler"] for v in values[:table["first_halfword"]]):
            raise ValueError(f"neon record {index} at 0x{base:X} is not a neon record")
        shades = list(values[table["first_halfword"]:
                             table["first_halfword"] + table["shades"]])
        if any(v & 0x8000 for v in shades):
            raise ValueError(f"neon record {index} holds no colours")
        out.append({"index": index, "colour": index + 1, "record_offset": base,
                    "name_key": table["name_key"].format(n=index + 1),
                    "shades": shades})
    return out


def with_cartridge_colours(palette: list, rom: bytes, neons: int | None = None,
                           tint: int | None = None,
                           angle: int = GARAGE_TINT_ANGLE) -> list:
    """A copy of an RGBA palette with the vinyls' and the neons' own entries.

    ``neons`` is the neon colour, 1 to 6; with None or 0 the five entries are
    black, as the game leaves them for a car without neons. ``tint`` is the
    window tint, 0 for untinted glass; with None the two glass entries are
    left as the palette has them.
    """
    out = list(palette)
    if len(out) != 256:
        raise ValueError(f"a palette has 256 entries, not {len(out)}")
    table = VINYL_PALETTE
    for k, value in enumerate(vinyl_palette(rom)):
        out[table["first_entry"] + k] = bgr555_rgba(value)
    shades = [0] * NEON_TABLE["shades"]
    if neons:
        ramps = neon_ramps(rom)
        if not 1 <= neons <= len(ramps):
            raise ValueError(f"neon colour {neons} outside 1..{len(ramps)}")
        shades = ramps[neons - 1]["shades"]
    for k, value in enumerate(shades):
        out[NEON_TABLE["first_entry"] + k] = bgr555_rgba(value)
    if tint is not None:
        for entry, value in zip(TINT["entries"],
                                tint_colours(rom, tint, angle, sine_table(rom))):
            out[entry] = bgr555_rgba(value)
    return out
# Profile bytes the same set-up reads for what is not a paste: the spoiler is
# a mesh (object 42 + byte), the rim is drawn turned (0-based choice).
PROFILE_SPOILER = 4
PROFILE_RIM = 5

# The class byte of a directory record names a vinyl's ramp, and the key the
# paste skips: the ramp's first entry, "nothing here".
VINYL_KEYS = {14: 0xE0, 15: 0xF0}

# Two cars take no parts. Their rows of the part table hold one fixed livery
# each, and the set-up draws it instead of reading the profile: car 0 pair 0
# (assets 34 and 35), car 7 pairs 24 and 25 (asset 466, twice).
LIVERY = {0: (0,), 7: (24, 25)}


def directory_record(rom: bytes, asset_id: int) -> dict:
    """A directory record with its class byte, by the exporter's own reader."""
    import extract_assets

    if not 0 < asset_id < extract_assets.RECORD_COUNT:
        raise ValueError(f"asset id {asset_id} outside the directory")
    at = extract_assets.DIRECTORY + asset_id * extract_assets.RECORD_SIZE
    return extract_assets.parse_record(rom[at:at + extract_assets.RECORD_SIZE], asset_id)


def part_choice(rom: bytes, car: int, kind: str, choice: int) -> list[dict]:
    """The placements one choice of one kind of part draws; none for choice 0."""
    if kind not in PARTS:
        raise ValueError(f"unknown part kind {kind!r}; known: {', '.join(PARTS)}")
    part = PARTS[kind]
    if not 0 <= choice <= part["choices"]:
        raise ValueError(f"{kind} choice {choice} outside 0..{part['choices']}")
    if choice == 0:
        return []
    return part_placements(rom, car, part_pair(kind, choice))


def paste_placements(atlas: bytes, rom: bytes, placements: list[dict], rule: str,
                     span: tuple[int, int] | None = None, add: int = 0) -> tuple[bytes, int]:
    """Draw placements into an atlas by one of the set-up's three rules.

    Returns the atlas and the number of texels that fell past its end: the
    game computes one address and walks on, so a strip placed on the last
    rows runs into the heap after the block. Those are not drawn here.
    """
    import extract_assets

    if rule not in ("paste", "spare", "only"):
        raise ValueError(f"unknown rule {rule!r}")
    if rule != "paste" and span is None:
        raise ValueError(f"rule {rule!r} needs a range")
    out = bytearray(atlas)
    past = 0
    for place in placements:
        if place["x"] == -1:
            continue
        record = directory_record(rom, place["asset_id"])
        pixels = extract_assets.read_pixels(rom, record)
        key = VINYL_KEYS.get(record["class_byte"], 0)
        width = record["width"]
        if place["x"] < 0 or place["y"] < 0:
            raise ValueError(f"placement {place['placement']} is at "
                             f"({place['x']}, {place['y']})")
        for row in range(record["height"]):
            at = (place["y"] + row) * ATLAS_WIDTH + place["x"]
            for value in pixels[row * width:(row + 1) * width]:
                if value != key:
                    if at >= len(out):
                        past += 1
                    else:
                        under = out[at]
                        if rule == "paste":
                            out[at] = (value + add) & 0xFF
                        elif rule == "spare":
                            if under != 0 and not span[0] <= under <= span[1]:
                                out[at] = (value + add) & 0xFF
                        elif span[0] <= under <= span[1]:
                            out[at] = (value + add) & 0xFF
                at += 1
    return bytes(out), past


def dress_atlas(rom: bytes, car: int, parts: dict[str, int] | None = None,
                base_lo: int = DEFAULT_BASE_LO, base_hi: int = DEFAULT_BASE_HI,
                rim: int | None = 0, angle: int = 0,
                livery: bool = True) -> tuple[bytes, dict]:
    """One car's atlas as the set-up stages it for a set of part choices.

    ``parts`` maps a kind of PARTS to its choice, 1-based as the profile holds
    it. ``rim`` is the 0-based rim choice, or None for empty arches. Cars 0
    and 7 take no parts: asking for one is refused, and ``livery`` says
    whether their fixed livery is drawn.
    """
    if not 0 <= car < len(CAR_STREAMS):
        raise ValueError(f"car {car} outside 0..{len(CAR_STREAMS) - 1}")
    parts = dict(parts or {})
    for kind in parts:
        if kind not in PARTS:
            raise ValueError(f"unknown part kind {kind!r}; known: {', '.join(PARTS)}")
    payload, _ = nfs_lzss.decode(rom, CAR_STREAMS[car])
    atlas = bytes(payload[:ATLAS_BYTES])
    if len(atlas) != ATLAS_BYTES:
        raise ValueError(f"car {car}: stream too short for an atlas")
    drawn, past = [], 0
    if car in LIVERY:
        if any(parts.values()):
            raise ValueError(f"car {car} takes no parts: its row holds a fixed livery")
        if livery:
            for pair in LIVERY[car]:
                atlas, n = paste_placements(atlas, rom, part_placements(rom, car, pair),
                                            "paste")
                past += n
                drawn.append({"kind": "livery", "pair": pair})
    else:
        for kind, part in PARTS.items():
            choice = parts.get(kind, 0)
            if part.get("after_ramps") or not choice:
                continue
            atlas, n = paste_placements(atlas, rom, part_choice(rom, car, kind, choice),
                                        part["rule"], part.get("range"), part.get("add", 0))
            past += n
            drawn.append({"kind": kind, "choice": choice,
                          "pair": part_pair(kind, choice)})
    atlas = apply_ramps(atlas, base_lo, base_hi)
    if car not in LIVERY:
        for kind, part in PARTS.items():
            choice = parts.get(kind, 0)
            if part.get("after_ramps") and choice:
                atlas, n = paste_placements(atlas, rom, part_choice(rom, car, kind, choice),
                                            part["rule"], part.get("range"),
                                            part.get("add", 0))
                past += n
                drawn.append({"kind": kind, "choice": choice,
                              "pair": part_pair(kind, choice)})
    info = {"car": car, "drawn": drawn, "texels_past_the_atlas": past,
            "base_lo": base_lo, "base_hi": base_hi, "rim": None}
    if rim is not None:
        place = rim_placement(rom, car, rim)
        payload, _ = nfs_lzss.decode(rom, place["offset"])
        sine = sine_table(rom) if angle % TURN else None
        atlas, outside = composite_rims(atlas, stage_rim(payload[:RIM_SIZE * RIM_SIZE]),
                                        place["wheels"], angle, sine)
        info["rim"] = {"choice": rim, "asset_id": place["asset_id"],
                       "wheels": [list(w) for w in place["wheels"]], "angle": angle,
                       "texels_read_outside_the_rim": outside}
    return atlas, info


def part_table_report(rom: bytes) -> dict:
    """The whole part table, kind by kind: what each choice names."""
    cars = []
    for car in range(PART_TABLE["cars"]):
        if car in LIVERY:
            cars.append({"car": car, "takes_parts": False, "livery": [
                {"pair": pair, "placements": [
                    {"x": p["x"], "y": p["y"], "asset_id": p["asset_id"]}
                    for p in part_placements(rom, car, pair)]}
                for pair in LIVERY[car]]})
            continue
        kinds = {}
        for kind, part in PARTS.items():
            kinds[kind] = [
                [{"x": p["x"], "y": p["y"], "asset_id": p["asset_id"]}
                 for p in part_choice(rom, car, kind, choice)]
                for choice in range(1, part["choices"] + 1)]
        place = rim_placement(rom, car)
        cars.append({"car": car, "takes_parts": True, "wheels": [list(w) for w in place["wheels"]],
                     "parts": kinds})
    return {
        "placements_hex": f"0x{PLACEMENTS['start']:07X}",
        "part_table_hex": f"0x{PART_TABLE['start']:07X}",
        "kinds": {kind: {"profile_byte": part["profile_byte"],
                         "pairs": [part_pair(kind, 1), part_pair(kind, part["choices"])],
                         "choices": part["choices"], "rule": part["rule"],
                         "range_hex": ([f"0x{v:02X}" for v in part["range"]]
                                       if "range" in part else None),
                         "after_the_ramps": bool(part.get("after_ramps"))}
                  for kind, part in PARTS.items()},
        "rims": {"profile_byte": PROFILE_RIM,
                 "pairs": [PART_TABLE["first_rim_pair"],
                           PART_TABLE["first_rim_pair"] + PART_TABLE["rim_choices"] - 1],
                 "choices": PART_TABLE["rim_choices"], "zero_based": True},
        "spoiler": {"profile_byte": PROFILE_SPOILER,
                    "note": "a mesh, not a paste: object 42 + the byte"},
        "cars": cars,
    }


def vinyl_names(rom: bytes) -> dict[int, list[str]]:
    """Asset id -> what names it: the vinyl choices, or a car's livery."""
    named: dict[int, list[str]] = {}
    part = PARTS["vinyl"]
    reference = next(car for car in range(PART_TABLE["cars"]) if car not in LIVERY)
    for choice in range(1, part["choices"] + 1):
        for place in part_choice(rom, reference, "vinyl", choice):
            named.setdefault(place["asset_id"], []).append(f"vinyl {choice}")
    for car, pairs in LIVERY.items():
        for pair in pairs:
            for place in part_placements(rom, car, pair):
                label = f"car {car} livery"
                if label not in named.setdefault(place["asset_id"], []):
                    named[place["asset_id"]].append(label)
    return named


def raw_vinyl_assets(rom: bytes) -> list[dict]:
    """The vinyls the first census could not see: stored raw, not as LZSS.

    ``decal_assets`` decodes a stream and tests its texels; a vinyl stored
    raw never reaches the test. The directory's class byte names the ramp, so
    these are the raw records of class 14 or 15 whose every texel sits in it.
    """
    import extract_assets

    out = []
    for record in extract_assets.read_directory(rom)[1:]:
        base = VINYL_KEYS.get(record["class_byte"])
        if base is None or record["storage"] != "raw":
            continue
        if record["width"] * record["height"] < DECAL_MIN_PIXELS:
            continue
        data = extract_assets.read_pixels(rom, record)
        if not all(base <= v < base + DECAL_SHADES for v in data):
            continue
        counts = [0] * DECAL_SHADES
        for v in data:
            counts[v - base] += 1
        out.append({"id": record["id"], "offset": record["offset"],
                    "width": record["width"], "height": record["height"],
                    "ramp_base": base, "compressed_bytes": None,
                    "shade_counts": counts, "overrun_bytes": 0, "storage": "raw"})
    return out


def tile_sheet(tiles: list[bytes], width: int, height: int, columns: int,
               gap: int = FAR_SHEET_GAP) -> tuple[int, int, bytes]:
    """RGBA tiles of one size laid out in rows, transparent between them."""
    if not tiles or any(len(tile) != 4 * width * height for tile in tiles):
        raise ValueError("every tile must be width x height RGBA")
    rows = -(-len(tiles) // columns)
    full_w = columns * width + (columns - 1) * gap
    full_h = rows * height + (rows - 1) * gap
    sheet = bytearray(4 * full_w * full_h)
    for k, tile in enumerate(tiles):
        left, top = (k % columns) * (width + gap), (k // columns) * (height + gap)
        for y in range(height):
            at = 4 * ((top + y) * full_w + left)
            sheet[at:at + 4 * width] = tile[4 * y * width:4 * (y + 1) * width]
    return full_w, full_h, bytes(sheet)


def build(rom: bytes, base_lo: int, base_hi: int, stream_offset: int = STREAM_OFFSET) -> tuple[bytes, dict]:
    payload, consumed = nfs_lzss.decode(rom, stream_offset)
    block = payload[ATLAS_SKIP:ATLAS_SKIP + ATLAS_BYTES]
    if len(block) != ATLAS_BYTES:
        raise SystemExit(f"stream too short for a {ATLAS_WIDTH}x{ATLAS_HEIGHT} atlas")
    atlas = apply_ramps(block, base_lo, base_hi)
    info = {
        "stream_offset_hex": f"0x{stream_offset:07X}",
        "stream_end_hex": f"0x{stream_offset + consumed:07X}",
        "compressed_bytes": consumed,
        "decoded_bytes": len(payload),
        "atlas_skip_hex": f"0x{ATLAS_SKIP:X}",
        "width": ATLAS_WIDTH,
        "height": ATLAS_HEIGHT,
        "base_lo": base_lo,
        "base_hi": base_hi,
    }
    return atlas, info


def load_palette(path: Path) -> list[tuple[int, int, int, int]]:
    raw = Path(path).read_bytes()
    if len(raw) < 512:
        raise SystemExit(f"palette shorter than 512 bytes: {path}")
    palette = []
    for i in range(256):
        v = struct.unpack_from("<H", raw, i * 2)[0]
        palette.append((
            (v & 31) * 255 // 31,
            ((v >> 5) & 31) * 255 // 31,
            ((v >> 10) & 31) * 255 // 31,
            255,
        ))
    return palette


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--palette", type=Path, default=None, help="512-byte BGR555 palette for the PNG")
    parser.add_argument("--base-lo", type=lambda s: int(s, 0), default=DEFAULT_BASE_LO)
    parser.add_argument("--base-hi", type=lambda s: int(s, 0), default=DEFAULT_BASE_HI)
    parser.add_argument("--compare", type=Path, default=None, help="EWRAM capture to score against")
    parser.add_argument("--all-cars", action="store_true", help="export every car atlas in CAR_STREAMS")
    parser.add_argument("--rims", action="store_true", help="export the 40x40 wheel catalogue")
    parser.add_argument("--paints", action="store_true",
                        help="export the 42 paint ramps as one swatch image")
    parser.add_argument("--decals", action="store_true",
                        help="export the vinyls the asset directory carries, as RGBA PNGs")
    parser.add_argument("--decal-palette", type=Path, default=None,
                        help="palette for the vinyl PNGs; the screen that shows them was not "
                             "reached, so any palette here is a stand-in")
    parser.add_argument("--far", action="store_true",
                        help="export the cars' far picture, 16x16, in the palette "
                             "given and in each paint of the cartridge")
    parser.add_argument("--parts", action="store_true",
                        help="export the part table and, for one car, its atlas with "
                             "each bumper, skirt, scoop, neon and vinyl choice drawn in")
    parser.add_argument("--parts-car", type=int, default=2,
                        help="the car of the --parts sheets (default 2; cars 0 and 7 "
                             "take no parts)")
    parser.add_argument("--backdrop", action="store_true",
                        help="export the garage backdrop panorama at 0x37A93C as a 512x128 image")
    parser.add_argument("--backdrop-palette", type=Path, default=None,
                        help="palette for the backdrop PNG; it belongs to the garage, not the race")
    args = parser.parse_args(argv)

    rom = Path(args.rom).read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch.\n  expected {ROM_SHA256}\n  actual   {digest}")

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    atlas, info = build(rom, args.base_lo, args.base_hi)
    raw_path = out_dir / "car_atlas_indices.bin"
    raw_path.write_bytes(atlas)
    info["indices_file"] = raw_path.name
    info["indices_sha256"] = hashlib.sha256(atlas).hexdigest()
    print(f"atlas {ATLAS_WIDTH}x{ATLAS_HEIGHT} built from ROM {info['stream_offset_hex']}"
          f"-{info['stream_end_hex']}")

    if args.palette and args.palette.is_file():
        palette = load_palette(args.palette)
        buf = bytearray()
        for v in atlas:
            buf.extend(palette[v])
        png = out_dir / "car_atlas.png"
        write_rgba_png(str(png), ATLAS_WIDTH, ATLAS_HEIGHT, bytes(buf))
        info["png_file"] = png.name
        info["png_palette_source"] = str(args.palette)
        print("wrote", png)

    if args.compare and args.compare.is_file():
        staged = ATLAS_EWRAM - 0x02000000
        captured = args.compare.read_bytes()[staged:staged + ATLAS_BYTES]
        same = sum(1 for a, b in zip(atlas, captured) if a == b)
        upper = ATLAS_WIDTH * WHEEL_ROWS.start
        same_upper = sum(1 for a, b in zip(atlas[:upper], captured[:upper]) if a == b)
        info["comparison"] = {
            "source": str(args.compare),
            "staged_at_hex": f"0x{ATLAS_EWRAM:08X}",
            "matching_bytes": same,
            "total": ATLAS_BYTES,
            "percent": round(same * 100.0 / ATLAS_BYTES, 2),
            "upper_rows_percent": round(same_upper * 100.0 / upper, 2),
            "note": f"rows {WHEEL_ROWS.start}-{WHEEL_ROWS.stop - 1} hold the wheel arches; "
                    "the engine composites the chosen rims there at run time",
        }
        print(f"vs capture: {same}/{ATLAS_BYTES} ({same*100.0/ATLAS_BYTES:.2f}%); "
              f"rows 0-{WHEEL_ROWS.start - 1} only: {same_upper*100.0/upper:.2f}%")

    if args.all_cars and args.palette and args.palette.is_file():
        palette = load_palette(args.palette)
        cars = []
        for car_index, off in enumerate(CAR_STREAMS):
            payload, consumed = nfs_lzss.decode(rom, off)
            block = payload[ATLAS_SKIP:ATLAS_SKIP + ATLAS_BYTES]
            tex = apply_ramps(block, args.base_lo, args.base_hi)
            buf = bytearray()
            for v in tex:
                buf.extend(palette[v])
            name = f"car{car_index:02d}_atlas_{off:07X}.png"
            write_rgba_png(str(out_dir / name), ATLAS_WIDTH, ATLAS_HEIGHT, bytes(buf))
            entry = asset_entry(rom, CAR_ASSET_IDS[car_index])
            cars.append({"car_index": car_index, "asset_id": CAR_ASSET_IDS[car_index],
                         "offset_hex": f"0x{off:07X}", "compressed_bytes": consumed,
                         "declared_size": [entry["width"], entry["height"]],
                         "file": name, "sha256": hashlib.sha256(tex).hexdigest()})
        info["car_atlases"] = cars
        print(f"exported {len(cars)} car atlases")

    if args.rims and args.palette and args.palette.is_file():
        import extract_assets

        palette = load_palette(args.palette)
        ends = extract_assets.slot_ends(extract_assets.read_directory(rom))
        rims = []
        for choice, asset_id in enumerate(RIM_ASSET_IDS):
            entry = asset_entry(rom, asset_id)
            off = entry["offset"]
            payload, consumed = nfs_lzss.decode(rom, off)
            if len(payload) != RIM_SIZE * RIM_SIZE:
                raise SystemExit(f"rim asset {asset_id} decodes to {len(payload)} bytes")
            own = extract_assets.own_pixels(rom, off, ends[asset_id])
            staged = stage_rim(payload)
            buf = bytearray()
            for at, v in enumerate(staged):
                # The stream's last texels are decoded from the next asset
                # (section 8de): staged like the rest by the game, but not
                # the rim's, and written transparent here with the key.
                buf.extend(palette[v] if v and at < own else (0, 0, 0, 0))
            name = f"rim_{off:07X}.png"
            write_rgba_png(str(out_dir / name), RIM_SIZE, RIM_SIZE, bytes(buf))
            rims.append({"choice": choice, "asset_id": asset_id,
                         "offset_hex": f"0x{off:07X}", "compressed_bytes": consumed,
                         "own_pixels": own,
                         "in_the_first_census": off in RIM_STREAMS,
                         "file": name, "sha256": hashlib.sha256(payload).hexdigest()})
        info["rims"] = rims
        print(f"exported {len(rims)} rim designs")

        # The atlases as a race shows them: each car with its stock rims drawn
        # in by the game's own rule, wheels unturned. Kept apart from the
        # cartridge's atlases above, which stay the stored asset.
        rim_dir = out_dir / "with_rims"
        rim_dir.mkdir(parents=True, exist_ok=True)
        dressed = []
        for car_index in range(len(CAR_STREAMS)):
            tex, rim_info = rim_atlas(rom, car_index, args.base_lo, args.base_hi)
            buf = bytearray()
            for v in tex:
                buf.extend(palette[v])
            name = f"car{car_index:02d}_atlas_rim00.png"
            write_rgba_png(str(rim_dir / name), ATLAS_WIDTH, ATLAS_HEIGHT, bytes(buf))
            dressed.append({"car_index": car_index, **rim_info["rim"],
                            "file": f"with_rims/{name}",
                            "sha256": hashlib.sha256(tex).hexdigest()})
        sheet_car = 2                    # the car of the captured race
        place = rim_placement(rom, sheet_car)
        (x, y), _ = place["wheels"]
        inset, zoom = RIM_SIZE >> 3, 4
        side = RIM_SIZE - 2 * inset
        tiles = []
        for choice in range(PART_TABLE["rim_choices"]):
            tex, _ = rim_atlas(rom, sheet_car, args.base_lo, args.base_hi, choice)
            tile = bytearray()
            for row in range(y + inset, y + inset + side):
                for v in tex[row * ATLAS_WIDTH + x + inset:row * ATLAS_WIDTH + x + inset + side]:
                    tile.extend(palette[v])
            tiles.append(zoomed(bytes(tile), side, side, zoom))
        width, height, sheet = far_sheet(tiles, side * zoom)
        write_rgba_png(str(rim_dir / "rim_choices.png"), width, height, sheet)
        info["atlases_with_rims"] = {
            "rule": "the 30 x 30 square five texels inside each wheel placement, "
                    "sampled from the staged 40 x 40 rim about its centre; staged 0 "
                    "leaves the atlas alone (ROM 0x104054, section 8df)",
            "choice": 0,
            "angle": 0,
            "cars": dressed,
            "sheet": {"file": "with_rims/rim_choices.png", "car_index": sheet_car,
                      "note": f"the left wheel square of car {sheet_car} with each of "
                              f"the {PART_TABLE['rim_choices']} choices, x{zoom}, "
                              f"{FAR_SHEET_COLUMNS} a row"},
            "limit": "choice 0 and angle 0 are this export's: in a race the square "
                     "is redrawn turned every time the wheel angle changes, over "
                     "what earlier angles left; the drag events draw no rim at all",
        }
        print(f"exported {len(dressed)} atlases with their stock rims")

    if args.paints:
        paints = paint_ramps(rom)
        # The names live in the cartridge's own keyed string table; without it
        # the ramps still export, so the failure is reported, not swallowed.
        try:
            import extract_strings
            names = extract_strings.paint_names(rom)
        except BaseException as exc:            # SystemExit included
            print(f"  paint names unavailable ({type(exc).__name__}: {exc})")
            names = []
        cell = 12
        shades = PAINT_TABLE["shades"]
        width, height = shades * cell, len(paints) * cell
        buf = bytearray()
        for row in range(height):
            entry = paints[row // cell]
            for col in range(width):
                v = entry["shades"][col // cell]
                buf.extend(bytes(((v & 31) * 255 // 31, (((v >> 5) & 31) * 2) * 255 // 63,
                                  ((v >> 10) & 31) * 255 // 31)) + bytes([255]))
        write_rgba_png(str(out_dir / "paints.png"), width, height, bytes(buf))
        info["paints"] = {
            "count": len(paints),
            "table_hex": f"0x{PAINT_TABLE['start']:07X}",
            "record_size": PAINT_TABLE["record_size"],
            "writes_palette_entries": [PAINT_TABLE["first_shade_entry"],
                                       PAINT_TABLE["first_shade_entry"] + shades - 1],
            "file": "paints.png",
            "note": "one row per paint, fifteen shades left to right; the base at "
                    "0xD0 is fixed and only the ramp loaded into it changes",
            "named_from": "TEXT_UGBODY_PAINTS<record+1> in the cartridge string table; "
                          "the keys sort as text, so they must be ordered numerically",
            "limit": "48 records read as descending ramps, matching the 48 names; five were "
                     "checked against the running game",
            "ramps": [{"index": p["index"], "record_hex": f"0x{p['record_offset']:07X}",
                       "name_key": p["name_key"], "name": names[p["index"]] if names else None,
                       "leading_halfword_hex": f"0x{p['leading_halfword']:04X}",
                       "shades_bgr555": [f"0x{v:04X}" for v in p["shades"]]} for p in paints],
        }
        print(f"exported {len(paints)} paint ramps")

    decal_palette = args.decal_palette or args.palette
    if args.decals:
        # A vinyl's colours are the cartridge's (section 8dh): entries
        # 0xE0-0xFF of every scene palette. A palette file is no longer
        # needed, and what it holds there is overridden.
        palette = (load_palette(decal_palette)
                   if decal_palette and decal_palette.is_file()
                   else [(0, 0, 0, 255)] * 256)
        palette = with_cartridge_colours(palette, rom)
        # The first census read LZSS streams only; six vinyls are stored raw
        # and are added here, found by the directory's class byte (8dg).
        decals = sorted(decal_assets(rom) + raw_vinyl_assets(rom),
                        key=lambda entry: entry["id"])
        named = vinyl_names(rom)
        decal_dir = out_dir / "decals"
        decal_dir.mkdir(parents=True, exist_ok=True)
        entries = []
        for entry in decals:
            if entry.get("storage") == "raw":
                rows = entry["height"]
                data = rom[entry["offset"]:entry["offset"] + entry["width"] * rows]
            else:
                rows = entry["height"] - 1
                payload, _ = nfs_lzss.decode(rom, entry["offset"])
                data = payload[:entry["width"] * rows]
            name = f"decal_{entry['id']:04d}_{entry['offset']:07X}.png"
            write_rgba_png(str(decal_dir / name), entry["width"], rows,
                           decal_rgba(data, entry["ramp_base"], palette))
            counts = entry["shade_counts"]
            entries.append({
                "asset_id": entry["id"],
                "offset_hex": f"0x{entry['offset']:07X}",
                "storage": entry.get("storage", "lzss"),
                "compressed_bytes": entry["compressed_bytes"],
                "width": entry["width"], "height": entry["height"],
                "ramp_base_hex": f"0x{entry['ramp_base']:02X}",
                "shades_used": sum(1 for c in counts if c),
                "empty_share": round(counts[0] / max(1, sum(counts)), 4),
                "final_row_overrun_bytes": entry["overrun_bytes"],
                "named_by": named.get(entry["id"], []),
                "file": f"decals/{name}",
            })
        low = sum(1 for e in decals if e["ramp_base"] == 0xE0)
        info["decals"] = {
            "count": len(entries),
            "stored_raw": sum(1 for e in entries if e["storage"] == "raw"),
            "named_by_a_vinyl_choice": sum(
                1 for e in entries if any(n.startswith("vinyl") for n in e["named_by"])),
            "named_by_a_livery": sum(
                1 for e in entries if any("livery" in n for n in e["named_by"])),
            "named_by_nothing": [e["asset_id"] for e in entries if not e["named_by"]],
            "encoding": "one byte per texel, ramp_base + shade, shade 0 = empty; "
                        "no vinyl mixes the two ramps",
            "ramp_bases_hex": [f"0x{b:02X}" for b in DECAL_RAMP_BASES],
            "on_the_low_ramp": low,
            "on_the_high_ramp": len(entries) - low,
            "palette_source": "the cartridge: entries 0xE0-0xFF of the scene palette at "
                              f"0x{VINYL_PALETTE['garage_palette']:07X}, the same thirty "
                              "colours in every scene palette",
            "colours_bgr555": [f"0x{v:04X}" for v in vinyl_palette(rom)],
            "limit": "the two keys, entries 0xE0 and 0xF0, are never drawn; 0xE0 is the "
                     "one entry that differs between the garage's palette and a track's",
            "assets": entries,
        }
        print(f"exported {len(entries)} vinyls ({low} on the 0xE0 ramp, "
              f"{len(entries) - low} on 0xF0)")

    if args.parts and args.palette and args.palette.is_file():
        base_palette = load_palette(args.palette)
        palette = with_cartridge_colours(base_palette, rom)
        part_dir = out_dir / "with_parts"
        part_dir.mkdir(parents=True, exist_ok=True)
        report = part_table_report(rom)
        (part_dir / "part_table.json").write_text(
            json.dumps({"rom": {"path": str(args.rom), "sha256": digest}, **report},
                       indent=2) + "\n", encoding="utf-8")
        car = args.parts_car

        def tile(parts: dict) -> bytes:
            parts = dict(parts)
            tint = parts.pop("tint", None)
            tex, _ = dress_atlas(rom, car, parts, args.base_lo, args.base_hi)
            colours = with_cartridge_colours(base_palette, rom, parts.get("neons"), tint)
            buf = bytearray()
            for v in tex:
                buf.extend(colours[v])
            return bytes(buf)

        sheets = {}
        aero = [(kind, choice) for kind in ("front_bumper", "rear_bumper", "side_skirt",
                                            "hood_scoop", "roof_scoop")
                for choice in range(1, PARTS[kind]["choices"] + 1)]
        aero.append(("neons", 1))
        for name, wanted, columns in (
            ("parts", aero, 6),
            ("vinyls", [("vinyl", c) for c in range(1, PARTS["vinyl"]["choices"] + 1)], 6),
            ("neons", [("neons", c) for c in range(1, PARTS["neons"]["choices"] + 1)], 6),
            ("tints", [("tint", t) for t in range(PAINT_TABLE["count"])], 8),
        ):
            width, height, sheet = tile_sheet(
                [tile({kind: choice}) for kind, choice in wanted],
                ATLAS_WIDTH, ATLAS_HEIGHT, columns)
            file = f"car{car:02d}_{name}.png"
            write_rgba_png(str(part_dir / file), width, height, sheet)
            sheets[name] = {"file": f"with_parts/{file}", "columns": columns,
                            "tiles": [f"{kind} {choice}" for kind, choice in wanted]}
        info["atlases_with_parts"] = {
            "table": "with_parts/part_table.json",
            "car_index": car,
            "sheets": sheets,
            "rule": "each tile is the car's atlas with ONE choice drawn in by the "
                    "set-up's own rule, and the stock rim, unturned (section 8dg)",
            "colours": "vinyls through the cartridge's entries 0xE0-0xFF, neons "
                       "through the neon table's record for their colour "
                       "(section 8dh); the rest through the palette passed",
            "tints": {
                "rule": "palette entries 0xC0 and 0xD0 = halfword 12 of the paint "
                        "record of the tint's number, times a factor out of 32 that "
                        "follows an angle (ROM 0x100290, section 8dj)",
                "angle": GARAGE_TINT_ANGLE,
                "angle_note": "the angle the garage's ACCESSORIES screens were read "
                              "to hold; both entries get factor 23 there. In a race "
                              "the two entries move with the car and the view.",
                "sources_bgr555": [f"0x{tint_source(rom, t):04X}"
                                   for t in range(PAINT_TABLE["count"])],
            },
            "neon_colours": [{"colour": n["colour"], "name_key": n["name_key"],
                              "record_hex": f"0x{n['record_offset']:07X}",
                              "shades_bgr555": [f"0x{v:04X}" for v in n["shades"]]}
                             for n in neon_ramps(rom)],
        }
        print(f"exported the part table and {len(aero)} + "
              f"{PARTS['vinyl']['choices']} dressed atlases of car {car}")

    backdrop_palette = args.backdrop_palette or args.palette
    if args.backdrop and backdrop_palette and backdrop_palette.is_file():
        palette = load_palette(backdrop_palette)
        columns = garage_backdrop(rom)
        height = GARAGE_BACKDROP["column_bytes"]
        buf = bytearray()
        for y in range(height):               # stored column-major, written row-major
            for column in columns:
                buf.extend(palette[column[y]])
        name = "garage_backdrop.png"
        write_rgba_png(str(out_dir / name), len(columns), height, bytes(buf))
        alphabet = sorted({v for column in columns for v in column})
        info["garage_backdrop"] = {
            "address_hex": f"0x{GARAGE_BACKDROP['start']:07X}",
            "end_hex": f"0x{GARAGE_BACKDROP['end']:07X}",
            "columns": len(columns),
            "column_bytes": height,
            "storage": "column-major: one 128-byte group is one texel column, top to bottom",
            "distinct_columns": len({bytes(c) for c in columns}),
            "palette_indices_used": [f"0x{v:02X}" for v in alphabet],
            "file": name,
            "note": "drawn only in the garage; the attract race never samples it. "
                    "See experiments/EXP-0003 part three.",
            "palette_source": str(backdrop_palette),
            "limit": "the colours are those of the captured garage palette; the engine may "
                     "stage a different one on another garage screen",
        }
        print(f"exported the garage backdrop: {len(columns)}x{height}, "
              f"{len({bytes(c) for c in columns})} distinct columns")

    if args.far and args.palette and args.palette.is_file():
        import extract_assets

        palette = load_palette(args.palette)
        picture = extract_assets.far_car_picture(rom)
        side, own = picture["width"], picture["own_pixels"]
        plain = far_rgba(picture["pixels"], own, palette, args.base_lo, args.base_hi)
        write_rgba_png(str(out_dir / "far_car.png"), side, side, plain)
        write_rgba_png(str(out_dir / f"far_car_x{FAR_ZOOM}.png"), side * FAR_ZOOM,
                       side * FAR_ZOOM, zoomed(plain, side, side, FAR_ZOOM))
        paints = paint_ramps(rom)
        tiles = [zoomed(plain, side, side, FAR_SHEET_ZOOM)]
        for paint in paints:
            tiles.append(zoomed(
                far_rgba(picture["pixels"], own, painted(palette, paint["shades"]),
                         args.base_lo, args.base_hi), side, side, FAR_SHEET_ZOOM))
        width, height, sheet = far_sheet(tiles, side * FAR_SHEET_ZOOM)
        write_rgba_png(str(out_dir / "far_car_paints.png"), width, height, sheet)
        info["far_car"] = {
            "assets": picture["assets"],
            "one_stream": f"{len(picture['assets'])} directory records, the same "
                          f"{picture['slot_bytes']} bytes each",
            "size": [side, side],
            "own_pixels": own,
            "pixels_from_the_next_asset": side * side - own,
            "indices": picture["indices"],
            "rows_with_ink": picture["rows_with_ink"],
            "base_lo": args.base_lo, "base_hi": args.base_hi,
            "files": ["far_car.png", f"far_car_x{FAR_ZOOM}.png",
                      "far_car_paints.png"],
            "sheet": f"tile 0 is the palette given, then the {len(paints)} paints "
                     f"of the cartridge in table order, {FAR_SHEET_COLUMNS} a row, "
                     f"x{FAR_SHEET_ZOOM}",
            "palette_source": str(args.palette),
            "limit": "coloured as its car's atlas is: the ramps and the palette "
                     "are the atlas's, and no far picture was seen on screen. "
                     "Whether the blitter treats any index as transparent is "
                     "not known; only the pixels the stream does not hold are "
                     "written transparent here.",
        }
        (out_dir / "far_car_manifest.json").write_text(
            json.dumps({"rom": {"path": str(args.rom), "sha256": digest},
                        "far_car": info["far_car"]}, indent=2), encoding="utf-8")
        print(f"exported the far picture: {own} of {side * side} pixels its own, "
              f"{len(paints)} paints")

    info["limits"] = [
        f"Rows {WHEEL_ROWS.start}-{WHEEL_ROWS.stop - 1} are the wheel arches, left empty in the "
        "cartridge and filled with the selected rims at run time.",
        "base_lo is the car's paint colour; the value here is the one from the captured race, not a resolved per-car table.",
        "The stored atlas has no rim. --rims also writes with_rims/: each car with its "
        "stock rim drawn in by the rule of ROM 0x104054, wheels unturned (section 8df).",
    ]
    manifest = {"rom": {"path": str(args.rom), "sha256": digest}, "atlas": info}
    path = out_dir / "car_texture_manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("wrote", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
