r"""Extract the NFS Underground 2 (BNFE) vehicle model bank to GLB.

Format evidence is recorded in ``specs/NFSU2_MODEL_FORMAT.md``. In short, the
bank is five parallel arrays addressed by one object table whose records carry
cumulative counts; the cumulative-count invariants were checked against all 77
records and hold exactly, which is what pins the layout.

What this exports:
  * one GLB per object, positions and UV0, triangulated from native quads
  * a manifest recording native counts, bounding boxes, hashes and every face
    this tool had to drop

With --native-texture it also writes a second set of GLBs in which every car
mesh carries **its own** atlas, decoded from the cartridge. The pairing is not
guessed: the car table at ROM 0x784888 names, per car, a texture asset id and
the number of the mesh that wears it (see ``read_cars``), and three runtime
observations confirm it.

With --texture it instead writes GLBs carrying a **runtime** texture lifted
from a captured EWRAM staging buffer, which belongs to one car only.

What this does NOT do:
  * It does not texture the objects outside the car table — the body-kit parts,
    the props and the flat square. They have no atlas entry, so none is claimed
    for them and they export untextured with UVs preserved.
  * It applies no per-face material or colour. The array at 0x37A93C that had
    been read as a per-face attribute is not one, and it is not a table of
    shading ramps either: it is the garage backdrop panorama
    (``GARAGE_BACKDROP``), an 8bpp image stored column-major. This bank has no
    decoded per-face appearance field at all.
  * It does not place objects in a scene. No world transform is read.

The source ROM is opened read-only; all output goes under --output.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/extract_models.py `
        --rom "baserom.gba" `
        --output assets/native/models `
        --native-texture `
        --texture-palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

from gba3dkit.glb import write_glb  # noqa: E402
from gba3dkit.glb_validate import validate_glb  # noqa: E402
from gba3dkit.ir import Material, Mesh, Node, Primitive, SceneAsset, Texture  # noqa: E402

# The runtime car texture, as located by EXP-0002: a 128x128 page living inside
# an EWRAM staging buffer whose rows are 256 bytes apart. Sampling it with a
# 128-byte row stride produces visible horizontal striping, which is how the
# 256-byte stride was found.
RUNTIME_TEXTURE = {
    "width": 128,
    "height": 128,
    "row_stride": 256,
    "default_offset": 0x1E000,
    "ewram_base": 0x02000000,
}

# UV values run 0..32767, i.e. 0..1 after UV_DIVISOR, and they address the
# **whole** atlas that build_car_texture.py reconstructs — not a 128x128 window
# inside it. Rendering an object against both readings settles it: the full
# atlas puts the glass on the greenhouse, the lights on the bumpers and the
# painted arches on the real arches, while a 128-wide window smears body paint
# across the windows. The height is 200, not 192: see the correction in
# build_car_texture.py. Measured over the race car's own atlas, the corrected
# framing puts 96.9% of the painted texels inside the object's UV islands
# against 86.8% for the old 192-row crop.
NATIVE_TEXTURE = {
    "atlas_width": 256,
    "atlas_height": 200,
}

# The cartridge's car table, found by EXP-0003 at ROM 0x784888: 18 records of
# 0x4C bytes. Each names the car's texture asset id and, four times over, the
# number of its mesh in the vehicle bank. The number is **1-based**, so the
# object index is number - 1, and that object is the high-detail mesh of a
# hi/lo pair whose low-detail half sits at the next index.
#
# Three runtime observations confirm the reading, each by collapsing one
# object's vertices in a patched copy and seeing which one the renderer loses:
# the attract race draws object 4 with atlas 2, the garage's Nissan 240SX draws
# object 12 with atlas 6, and its Volkswagen Golf GTI draws object 68 with
# atlas 14. The table's own numbers for those cars are 5, 13 and 69.
CAR_TABLE = {
    "start": 0x784888,
    "record_size": 0x4C,
    "count": 18,
    "unlock_bit_at": 0x18,
    "asset_id_at": 0x20,
    "mesh_number_at": 0x24,
    "mesh_number_repeats": 4,
}

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

# The vehicle model bank. All five resource records at 0x786A58 (stride 0x68)
# carry these same pointers, so there is one shared bank, not five.
BANK = {
    "object_table_header": 0x367858,
    "object_table": 0x367878,
    "object_table_end": 0x368488,
    "vertices": 0x368488,
    "position_indices": 0x36C8B8,
    "uv_indices": 0x3716E0,
    "uv_data": 0x376508,
    "face_vertex_counts": 0x379F74,
    # Kept under its old name because callers and tests use the key. It is NOT
    # a per-face attribute: see GARAGE_BACKDROP below and the model spec §6.
    "unresolved_face_attribute": 0x37A93C,
    "garage_backdrop": 0x37A93C,
}

# What sits at 0x37A93C, settled by EXP-0003 parts two and three: the garage
# backdrop panorama. It begins immediately after the per-face index counts,
# which is the whole reason it was read as per-face data; rendering it 128
# bytes to a line then made it look like a table of shading ramps. Both
# readings are withdrawn.
#
#   * 128-byte period, 70.4% byte agreement at that period against 7% or less
#     at 32, 64, 96, 160 and 192 — the period is the image's HEIGHT, because
#     the store is column-major;
#   * writing a 64-value ramp into one 128-byte group puts that ramp on screen
#     as a two-pixel-wide vertical run whose values increase downward, and the
#     neighbouring group lands on the neighbouring screen column. A horizontal
#     row would have come out horizontal;
#   * a fill byte appears on screen as that palette index, so the bytes are
#     drawn texels, not an indirection;
#   * rendered transposed under the garage's own palette (captured from PRAM)
#     it is a concrete wall with a yellow-and-black hazard-stripe bracket,
#     repeated over two 256-column halves;
#   * the attract race never samples it, which is why overwriting the whole
#     region leaves every race frame byte-identical.
GARAGE_BACKDROP = {
    "start": 0x37A93C,
    "end": 0x38A93C,
    "column_bytes": 128,
    "columns": 512,
}

RECORD_SIZE = 40
VERTEX_STRIDE = 6          # s16 x, y, z
INDICES_PER_FACE = 4       # quads; a face slot always stores four indices
FACE_STRIDE = INDICES_PER_FACE * 2
UV_STRIDE = 4              # two u16

# UV values are u16 capped at 32767. Read as Q8.8 texel coordinates over a
# 128-pixel page, a texel is value/256 and the normalised coordinate is
# value/32768. The page width 128 is the one established in the texture spec.
UV_DIVISOR = 32768.0


def read_cars(rom: bytes) -> list[dict]:
    """Parse the car table: which mesh and which texture atlas go together."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_car_texture import asset_entry

    table = CAR_TABLE
    cars = []
    for index in range(table["count"]):
        base = table["start"] + index * table["record_size"]
        unlock = struct.unpack_from("<I", rom, base + table["unlock_bit_at"])[0]
        asset_id = struct.unpack_from("<H", rom, base + table["asset_id_at"])[0]
        numbers = struct.unpack_from(
            f"<{table['mesh_number_repeats']}H", rom, base + table["mesh_number_at"]
        )
        if len(set(numbers)) != 1:
            raise SystemExit(f"car {index}: mesh numbers disagree: {numbers}")
        entry = asset_entry(rom, asset_id)
        cars.append({
            "index": index,
            "record_offset": base,
            "unlock_bit": unlock,
            "asset_id": asset_id,
            "atlas_offset": entry["offset"],
            "atlas_size": [entry["width"], entry["height"]],
            "mesh_number": numbers[0],
            "object_hi": numbers[0] - 1,
            "object_lo": numbers[0],
        })
    return cars


def car_by_object(cars: list[dict]) -> dict[int, dict]:
    """Map every car-mesh object index, both LODs, to its car record."""
    out = {}
    for car in cars:
        out[car["object_hi"]] = car
        out[car["object_lo"]] = car
    return out


def read_objects(rom: bytes) -> list[dict]:
    """Parse the object table and verify its cumulative-count invariants."""
    start, end = BANK["object_table"], BANK["object_table_end"]
    count = (end - start) // RECORD_SIZE
    objects = []
    prev_v = prev_f = prev_c = 0
    for i in range(count):
        off = start + i * RECORD_SIZE
        flags, face_count, vertex_count, uv_count = struct.unpack_from("<4H", rom, off)
        v_cum, i_cum, c_cum, f_cum, v_cum2, f_cum2 = struct.unpack_from("<6I", rom, off + 8)
        checks = {
            "indices_are_four_per_face": i_cum == INDICES_PER_FACE * f_cum,
            "vertex_cumulative_mirrored": v_cum2 == v_cum,
            "face_cumulative_mirrored": f_cum2 == f_cum,
            "vertex_delta_matches_count": v_cum - prev_v == vertex_count,
            "face_delta_matches_count": f_cum - prev_f == face_count,
            "uv_delta_matches_count": c_cum - prev_c == uv_count,
        }
        objects.append(
            {
                "index": i,
                "record_offset": off,
                "flags": flags,
                "vertex_count": vertex_count,
                "face_count": face_count,
                "uv_count": uv_count,
                "vertex_start": v_cum - vertex_count,
                "face_start": f_cum - face_count,
                "uv_start": c_cum - uv_count,
                "invariants": checks,
            }
        )
        prev_v, prev_f, prev_c = v_cum, f_cum, c_cum

    # A 78th record sits in the last 8 bytes before the vertex array. Only its
    # four u16 counts survive — the vertex data overwrites where its cumulative
    # fields would be — so its starts come from the previous record. It fits the
    # leftover capacity of every array exactly (64 vertices, 60 faces, 162 UVs)
    # and parses to a closed mesh, which is what identifies it as real.
    tail = BANK["object_table_end"] - 8
    flags, face_count, vertex_count, uv_count = struct.unpack_from("<4H", rom, tail)
    if flags == objects[0]["flags"] and face_count and vertex_count:
        objects.append(
            {
                "index": len(objects),
                "record_offset": tail,
                "flags": flags,
                "vertex_count": vertex_count,
                "face_count": face_count,
                "uv_count": uv_count,
                "vertex_start": prev_v,
                "face_start": prev_f,
                "uv_start": prev_c,
                "invariants": {"truncated_record": True},
                "note": "counts only; cumulative fields are overwritten by the vertex array",
            }
        )
    return objects


def face_lengths(rom: bytes, obj: dict) -> list[int]:
    """Per-face index count from the array at 0x379F74: 3 or 4."""
    base = BANK["face_vertex_counts"] + obj["face_start"]
    out = []
    for k in range(obj["face_count"]):
        n = rom[base + k]
        out.append(n if n in (3, 4) else INDICES_PER_FACE)
    return out


FROM_CORNER_0, FROM_CORNER_1 = ((0, 1, 2), (0, 2, 3)), ((1, 2, 3), (1, 3, 0))


def _cross(u, v):
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _agreement(points, split) -> float:
    """How far the two triangles of a split face the same way: 1 on a plane, below 0 when they fold back."""
    one, two = (_cross(_sub(points[b], points[a]), _sub(points[c], points[a])) for a, b, c in split)
    lengths = math.sqrt(sum(v * v for v in one)) * math.sqrt(sum(v * v for v in two))
    return sum(v * w for v, w in zip(one, two)) / lengths if lengths else 0.0


def triangulate_quad(points):
    """Split a native quad into two triangles, in the game's own order of corners.

    The game fills a quad row by row between its two sides, and draws it when
    its first three corners turn counter-clockwise on the screen
    (``Render_ModelEnd``). The corners' order is therefore the game's, never
    ours to change; only the diagonal is to be chosen, and it shows where the
    quad is not flat. The one from corner 0 serves unless its two triangles
    fold back on each other (a reflex corner, or a quad crossed on itself), or
    turn by more than 60 degrees where the other diagonal turns no more. What
    is left between a pair of triangles and the game's rows is measured in the
    model spec, section 8ff.

    Returns two triples of indices into ``points``. A quad with two corners
    together is a triangle, and its other half has no area: the caller drops
    it. One that comes back to a point (``a b c b`` or ``a b a c``) has none:
    the game fills nothing between its two sides, but where that point is the
    highest on the screen.
    """
    a, b, c, d = (tuple(point) for point in points)
    if a == c or b == d:
        return []
    if len({a, b, c, d}) < 4:
        return list(FROM_CORNER_0)
    first, other = _agreement(points, FROM_CORNER_0), _agreement(points, FROM_CORNER_1)
    return list(FROM_CORNER_1 if first < 0 or first < 0.5 and other >= first else FROM_CORNER_0)


def build_object(rom: bytes, obj: dict, flip: bool) -> dict:
    """Decode one object into positions, uvs and triangles."""
    nv, nf, nuv = obj["vertex_count"], obj["face_count"], obj["uv_count"]
    v_base = BANK["vertices"] + obj["vertex_start"] * VERTEX_STRIDE
    positions = []
    for k in range(nv):
        x, y, z = struct.unpack_from("<3h", rom, v_base + k * VERTEX_STRIDE)
        # Native Y grows downward. Negating Y and Z puts the model Y-up while
        # keeping the coordinate system right-handed. This is a presentation
        # choice, not a recovered field.
        positions.append((float(x), float(-y), float(-z)) if flip else (float(x), float(y), float(z)))

    uv_base = BANK["uv_data"] + obj["uv_start"] * UV_STRIDE
    uvs = []
    for k in range(nuv):
        u, v = struct.unpack_from("<2H", rom, uv_base + k * UV_STRIDE)
        uvs.append((u / UV_DIVISOR, v / UV_DIVISOR))

    # The index streams are PACKED, not fixed 8-byte slots: each face consumes
    # as many u16 as the count array says, and the unused tail of the object's
    # slot region is padding. Parsing at a fixed stride misaligns everything
    # after an object's first 3-index face, which is what fragmented the meshes:
    # it leaves 79 position and 33 UV indices out of range and drops the median
    # share of two-face edges from 79.3% to 42.2%.
    lengths = face_lengths(rom, obj)
    pi_base = BANK["position_indices"] + obj["face_start"] * FACE_STRIDE
    ui_base = BANK["uv_indices"] + obj["face_start"] * FACE_STRIDE
    pi_cursor = pi_base
    ui_cursor = ui_base

    # glTF needs one attribute set per vertex, so build a combined vertex list
    # keyed by (position index, uv index). Native indexing is preserved in the
    # manifest instead of being flattened away silently.
    combined: dict[tuple[int, int], int] = {}
    out_positions: list[tuple[float, float, float]] = []
    out_uvs: list[tuple[float, float]] = []
    triangles: list[int] = []
    dropped_position = 0
    dropped_uv = 0
    degenerate = 0

    for f in range(nf):
        n = lengths[f]
        pidx = struct.unpack_from(f"<{n}H", rom, pi_cursor)
        uidx = struct.unpack_from(f"<{n}H", rom, ui_cursor)
        pi_cursor += 2 * n
        ui_cursor += 2 * n
        if any(p >= nv for p in pidx):
            dropped_position += 1
            continue
        if any(u >= nuv for u in uidx):
            dropped_uv += 1
            continue
        corners = []
        for p, u in zip(pidx, uidx):
            key = (p, u)
            slot = combined.get(key)
            if slot is None:
                slot = len(out_positions)
                combined[key] = slot
                out_positions.append(positions[p])
                out_uvs.append(uvs[u])
            corners.append(slot)
        # A native quad whose corners repeat is the engine's way of storing a
        # triangle; emit only the non-degenerate half rather than guessing.
        emitted = 0
        if len(corners) == 3:
            tris = [(0, 1, 2)]
        else:
            tris = triangulate_quad([out_positions[s] for s in corners])
        for tri in tris:
            picked = tuple(corners[i] for i in tri)
            if len({out_positions[p] for p in picked}) == 3:
                # The game's order is glTF's: a face is seen from the side its
                # corners turn counter-clockwise, and (x, -y, -z) is a half
                # turn, which changes no sense of rotation. The triangles were
                # reversed here until lot 716, so every file was inside out.
                triangles.extend(picked)
                emitted += 1
        if emitted == 0:
            degenerate += 1

    return {
        "positions": out_positions,
        "uvs": out_uvs,
        "triangles": triangles,
        "dropped_faces_position_index": dropped_position,
        "dropped_faces_uv_index": dropped_uv,
        "fully_degenerate_faces": degenerate,
        "native_positions": positions,
    }


def load_runtime_texture(dump: Path, palette_path: Path, offset: int, stride: int) -> Texture:
    """Lift the 128x128 car page out of a captured EWRAM staging buffer."""
    # Reuse the texture tool's BGR555 reader rather than defining a second one.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from extract_textures import load_palette

    data = Path(dump).read_bytes()
    palette = load_palette(palette_path)
    w, h = RUNTIME_TEXTURE["width"], RUNTIME_TEXTURE["height"]
    needed = offset + (h - 1) * stride + w
    if needed > len(data):
        raise SystemExit(f"texture window runs past the end of {dump} (needs {needed} bytes)")
    rgba = bytearray()
    for y in range(h):
        row = offset + y * stride
        for x in range(w):
            rgba.extend(palette[data[row + x]])
    return Texture(
        name="nfsu2_runtime_car_page",
        width=w,
        height=h,
        rgba=bytes(rgba),
        extras={
            "provenance": "runtime: captured EWRAM staging buffer, not cartridge bytes",
            "source_dump": str(dump),
            "ewram_address": f"0x{RUNTIME_TEXTURE['ewram_base'] + offset:08X}",
            "row_stride": stride,
            "belongs_to": "the single car loaded in that capture",
        },
    )


def load_native_texture(
    rom: bytes, palette_path: Path, base_lo: int, base_hi: int, car: dict | None = None,
    rims: bool = False, parts: dict | None = None,
) -> Texture:
    """Build one car's atlas from the cartridge, with no runtime capture involved.

    Without ``car`` this builds the stream that build_car_texture defaults to.
    With one, it builds the atlas the cartridge's car table pairs with that
    car's mesh, which is what makes a per-object texture correct rather than a
    single page applied to everything.

    ``rims`` draws the car's stock rim into the two wheel squares, by the
    rule the game's own routine follows (model spec section 8df), wheels
    unturned. The stored atlas has empty arches; a race never shows it so.
    Cars 0 and 7 get their livery with it, which the set-up pastes when they
    are the player's.

    ``parts`` maps a kind of build_car_texture.PARTS to a choice and draws
    it as the car set-up does (section 8dg). Cars 0 and 7 take no parts:
    given any, they wear the fixed livery their row of the table holds.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_car_texture import (CAR_STREAMS, LIVERY, build, dress_atlas, rim_atlas,
                                   with_cartridge_colours)
    from extract_textures import load_palette

    rim = None
    drawn = []
    tint = None
    if car is None:
        if rims or parts:
            raise ValueError("rims and parts need a car: their places are per car")
        atlas, info = build(rom, base_lo, base_hi)
    elif parts is not None:
        if CAR_STREAMS[car["index"]] != car["atlas_offset"]:
            raise ValueError(f"car {car['index']} is not the car of its atlas stream")
        parts = dict(parts)
        tint = parts.pop("tint", None)          # a palette matter, not a paste
        atlas, dressed = dress_atlas(
            rom, car["index"], {} if car["index"] in LIVERY else parts,
            base_lo, base_hi, rim=0 if rims else None)
        _plain, info = build(rom, base_lo, base_hi, car["atlas_offset"])
        rim = dressed["rim"]
        drawn = dressed["drawn"]
    elif rims:
        if CAR_STREAMS[car["index"]] != car["atlas_offset"]:
            raise ValueError(f"car {car['index']} is not the car of its atlas stream")
        atlas, info = rim_atlas(rom, car["index"], base_lo, base_hi)
        rim = info["rim"]
        if car["index"] in LIVERY:
            atlas, dressed = dress_atlas(rom, car["index"], {}, base_lo, base_hi)
            drawn = dressed["drawn"]
    else:
        atlas, info = build(rom, base_lo, base_hi, car["atlas_offset"])
    palette = load_palette(palette_path)
    if parts is not None:
        # vinyls and neons have colours of their own in the cartridge (8dh)
        palette = with_cartridge_colours(
            [tuple(entry) for entry in palette], rom,
            None if car["index"] in LIVERY else parts.get("neons"), tint)
    spec = NATIVE_TEXTURE
    rgba = bytearray()
    for index in atlas:
        rgba.extend(palette[index])
    return Texture(
        name=f"nfsu2_car{car['index']:02d}_atlas" if car else "nfsu2_car_atlas",
        width=spec["atlas_width"],
        height=spec["atlas_height"],
        rgba=bytes(rgba),
        extras={
            "provenance": "native: LZSS-decoded from the cartridge, then palette bases applied",
            "stream": info["stream_offset_hex"],
            "car_index": car["index"] if car else None,
            "asset_id": car["asset_id"] if car else None,
            "paired_by": "the cartridge car table at 0x784888" if car else "default stream",
            "uv_mapping": f"UV 0..1 addresses the whole {spec['atlas_width']}x{spec['atlas_height']} atlas",
            "base_lo": base_lo,
            "base_hi": base_hi,
            "rims": (
                {"drawn": True, "choice": rim["choice"], "asset_id": rim["asset_id"],
                 "wheels": rim.get("wheels"), "angle": rim["angle"],
                 "rule": "the 30x30 square five texels inside each wheel placement, "
                         "sampled from the staged 40x40 rim; ROM 0x104054"}
                if rim else {"drawn": False}
            ),
            "parts": drawn,
            "limit": (
                "base_lo is the paint colour from the captured race, not a resolved per-car value; "
                + ("the rim is the stock choice, unturned: in a race the game redraws it at the wheel's angle"
                   if rim else
                   "the wheel arches are empty because the engine composites rims at run time")
            ),
        },
    )


def parse_parts(spec: str | None) -> dict | None:
    """``vinyl=1,front_bumper=3`` as a mapping; None when nothing was asked."""
    if spec is None:
        return None
    parts = {}
    for item in spec.split(","):
        if not item.strip():
            continue
        kind, sep, value = item.partition("=")
        if not sep or not kind.strip() or not value.strip().isdigit():
            raise ValueError(f"a part is kind=choice, not {item!r}")
        parts[kind.strip()] = int(value)
    return parts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--no-glb", action="store_true", help="write the manifest only")
    parser.add_argument(
        "--no-flip",
        action="store_true",
        help="keep raw native axes instead of the Y-up export convention",
    )
    parser.add_argument(
        "--native-texture",
        action="store_true",
        help="build the car page from the cartridge instead of a runtime capture "
        "(needs --texture-palette and --texture-objects)",
    )
    parser.add_argument("--texture", type=Path, default=None, help="captured EWRAM dump holding the staged car page")
    parser.add_argument("--texture-palette", type=Path, default=None, help="512-byte BGR555 palette captured with it")
    parser.add_argument(
        "--texture-offset",
        type=lambda s: int(s, 0),
        default=RUNTIME_TEXTURE["default_offset"],
        help="byte offset of the page inside the dump (default 0x1E000)",
    )
    parser.add_argument(
        "--texture-stride",
        type=int,
        default=RUNTIME_TEXTURE["row_stride"],
        help="bytes per row in the staging buffer (default 256)",
    )
    parser.add_argument(
        "--texture-objects",
        default="",
        help="comma-separated object indices to also export textured. Required with "
        "--texture: the captured page belongs to one car, so applying it to every "
        "object would be wrong. Optional with --native-texture, which otherwise "
        "textures every object the car table names, each with its own atlas.",
    )
    parser.add_argument(
        "--rims",
        action="store_true",
        help="with --native-texture: draw each car's stock rim into its atlas, as "
        "the game does (wheels unturned)",
    )
    parser.add_argument(
        "--parts",
        default=None,
        help="with --native-texture: part choices drawn into every car's atlas as "
        "the game's set-up does, e.g. vinyl=1,front_bumper=3 (kinds: front_bumper, "
        "rear_bumper, side_skirt, hood_scoop, roof_scoop, vinyl, neons; and tint=N "
        "for the window tint, a palette colour). Cars 0 and 7 take no part and "
        "wear their own livery instead.",
    )
    parser.add_argument("--base-lo", type=lambda s: int(s, 0), default=0xD0,
                        help="palette ramp base for the body colour (default 0xD0)")
    parser.add_argument("--base-hi", type=lambda s: int(s, 0), default=0xC0,
                        help="palette ramp base for the chrome/grey ramp (default 0xC0)")
    args = parser.parse_args(argv)

    rom = Path(args.rom).read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch.\n  expected {ROM_SHA256}\n  actual   {digest}")

    cars = read_cars(rom)
    by_object = car_by_object(cars)

    runtime_texture = None
    native_textures: dict[int, Texture] = {}
    textured_objects: set[int] = set()
    if args.native_texture:
        if not args.texture_palette:
            raise SystemExit("--native-texture needs --texture-palette")
        # Each car mesh gets the atlas its own car record names. Objects outside
        # the car table have no atlas and stay untextured.
        textured_objects = set(by_object)
        if args.texture_objects:
            textured_objects &= {int(v) for v in args.texture_objects.split(",") if v.strip()}
        for car in cars:
            if car["object_hi"] in textured_objects or car["object_lo"] in textured_objects:
                native_textures[car["index"]] = load_native_texture(
                    rom, args.texture_palette, args.base_lo, args.base_hi, car,
                    rims=args.rims, parts=parse_parts(args.parts),
                )
    elif args.texture:
        if not args.texture_palette:
            raise SystemExit("--texture needs --texture-palette")
        if not args.texture_objects:
            raise SystemExit(
                "--texture needs --texture-objects: the captured page is one car's, "
                "so it must not be applied to every object"
            )
        textured_objects = {int(v) for v in args.texture_objects.split(",") if v.strip()}
        runtime_texture = load_runtime_texture(
            args.texture, args.texture_palette, args.texture_offset, args.texture_stride
        )

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    objects = read_objects(rom)
    failures = [o for o in objects if not all(o["invariants"].values())]
    print(f"object table: {len(objects)} records, invariant failures: {len(failures)}")
    if failures:
        print("  WARNING: the layout assumption does not hold for every record")

    manifest = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "bank": {k: f"0x{v:07X}" for k, v in BANK.items()},
        "record_size": RECORD_SIZE,
        "face_indices": "packed, 3 or 4 per face from the count array at 0x379F74",
        "axis_convention": "native" if args.no_flip else (
            "(x, -y, -z): Y up, right-handed; triangles in the game's own order, front faces counter-clockwise"),
        "uv_reading": (
            f"two u16 normalised by 32768; UV 0..1 addresses the whole "
            f"{NATIVE_TEXTURE['atlas_width']}x{NATIVE_TEXTURE['atlas_height']} atlas"
        ),
        "car_table": {
            "address_hex": f"0x{CAR_TABLE['start']:07X}",
            "record_size": CAR_TABLE["record_size"],
            "count": CAR_TABLE["count"],
            "note": "mesh numbers are 1-based; object_hi = number - 1 and object_lo = number",
            "cars": [
                {
                    "index": c["index"],
                    "asset_id": c["asset_id"],
                    "atlas_offset_hex": f"0x{c['atlas_offset']:07X}",
                    "atlas_size": c["atlas_size"],
                    "objects": [c["object_hi"], c["object_lo"]],
                    "unlock_bit_hex": f"0x{c['unlock_bit']:X}",
                }
                for c in cars
            ],
        },
        "limits": [
            "0x379F74 is the per-face index count. 0x37A93C is NOT a per-face array "
            "and not a shade-ramp table: it is the garage backdrop panorama, 512 texel "
            "columns of 128 stored column-major, so this bank carries no decoded "
            "per-face appearance field.",
            "No world placement is read; objects are exported at the origin.",
            "The car table covers 36 of the objects. The rest — body-kit parts, "
            "props and the flat square — have no entry, so no atlas is claimed for them.",
            "Faces whose indices fall outside their object's own counts are dropped and counted.",
        ],
        "object_table_invariant_failures": len(failures),
        "texture": (
            {
                "provenance": "native (cartridge)" if args.native_texture else "runtime capture",
                "applied_to_objects": sorted(textured_objects),
                "per_object_atlas": bool(args.native_texture),
                "source_dump": None if args.native_texture else str(args.texture),
                "offset_hex": None if args.native_texture else f"0x{args.texture_offset:X}",
                "row_stride": None if args.native_texture else args.texture_stride,
                "size": (
                    [NATIVE_TEXTURE["atlas_width"], NATIVE_TEXTURE["atlas_height"]]
                    if args.native_texture
                    else [RUNTIME_TEXTURE["width"], RUNTIME_TEXTURE["height"]]
                ),
                "base_lo": args.base_lo if args.native_texture else None,
                "base_hi": args.base_hi if args.native_texture else None,
            }
            if (runtime_texture is not None or native_textures)
            else None
        ),
        "objects": [],
    }

    total_tris = 0
    total_dropped = 0
    for obj in objects:
        built = build_object(rom, obj, flip=not args.no_flip)
        tris = len(built["triangles"]) // 3
        total_tris += tris
        total_dropped += built["dropped_faces_position_index"] + built["dropped_faces_uv_index"]

        xs = [p[0] for p in built["native_positions"]]
        ys = [p[1] for p in built["native_positions"]]
        zs = [p[2] for p in built["native_positions"]]

        entry = {
            "index": obj["index"],
            "record_offset_hex": f"0x{obj['record_offset']:07X}",
            "flags": obj["flags"],
            "native": {
                "vertex_count": obj["vertex_count"],
                "face_count": obj["face_count"],
                "uv_count": obj["uv_count"],
                "vertex_start": obj["vertex_start"],
                "face_start": obj["face_start"],
                "uv_start": obj["uv_start"],
                "bbox_min": [min(xs), min(ys), min(zs)] if xs else None,
                "bbox_max": [max(xs), max(ys), max(zs)] if xs else None,
            },
            "exported": {
                "vertex_count": len(built["positions"]),
                "triangle_count": tris,
                "dropped_faces_position_index": built["dropped_faces_position_index"],
                "dropped_faces_uv_index": built["dropped_faces_uv_index"],
                "fully_degenerate_faces": built["fully_degenerate_faces"],
            },
            "invariants_ok": all(obj["invariants"].values()),
            "car": (
                {
                    "index": by_object[obj["index"]]["index"],
                    "lod": "hi" if by_object[obj["index"]]["object_hi"] == obj["index"] else "lo",
                    "asset_id": by_object[obj["index"]]["asset_id"],
                    "atlas_offset_hex": f"0x{by_object[obj['index']]['atlas_offset']:07X}",
                }
                if obj["index"] in by_object
                else None
            ),
            "glb": None,
        }

        if not args.no_glb and tris:
            name = f"vehicle_obj{obj['index']:03d}"
            primitive = Primitive(
                positions=built["positions"],
                indices=built["triangles"],
                texcoords0=built["uvs"],
                material=0,
            )
            asset = SceneAsset(
                name=name,
                materials=[Material(name="nfsu2_untextured", double_sided=False, unlit=True)],
                meshes=[Mesh(name=name, primitives=[primitive])],
                nodes=[Node(name=name, mesh=0)],
                roots=[0],
                extras={
                    "source_rom_sha256": digest,
                    "native_vertex_start": obj["vertex_start"],
                    "native_face_start": obj["face_start"],
                    "texture_unresolved": True,
                },
            )
            asset.validate()
            path = out_dir / f"{name}.glb"
            write_glb(path, asset)
            blob = path.read_bytes()
            report = validate_glb(blob)
            entry["glb"] = {
                "file": path.name,
                "sha256": hashlib.sha256(blob).hexdigest(),
                "structural_validation_ok": report.valid,
                "structural_errors": report.errors,
                "structural_warnings": report.warnings,
            }

            car = by_object.get(obj["index"])
            texture = (
                native_textures.get(car["index"]) if (args.native_texture and car) else runtime_texture
            )
            if texture is not None and obj["index"] in textured_objects:
                tex_dir = out_dir / ("native_textured" if args.native_texture else "runtime_textured")
                tex_dir.mkdir(parents=True, exist_ok=True)
                tex_name = f"{name}_{'native' if args.native_texture else 'runtime'}_tex"
                tex_asset = SceneAsset(
                    name=tex_name,
                    textures=[texture],
                    materials=[
                        Material(
                            name="nfsu2_runtime_car",
                            base_color_texture=0,
                            double_sided=False,
                            unlit=True,
                        )
                    ],
                    meshes=[
                        Mesh(
                            name=tex_name,
                            primitives=[
                                Primitive(
                                    positions=built["positions"],
                                    indices=built["triangles"],
                                    texcoords0=built["uvs"],
                                    material=0,
                                )
                            ],
                        )
                    ],
                    nodes=[Node(name=tex_name, mesh=0)],
                    roots=[0],
                    extras={
                        "source_rom_sha256": digest,
                        "texture_provenance": ("native: decoded from the cartridge"
                                               if args.native_texture
                                               else "runtime capture, not cartridge bytes"),
                        "texture_belongs_to": (
                            f"car {car['index']} (asset id {car['asset_id']}), paired with this "
                            "mesh by the cartridge car table at 0x784888"
                            if (args.native_texture and car)
                            else "the single car loaded in that capture"
                        ),
                    },
                )
                tex_asset.validate()
                tex_path = tex_dir / f"{tex_name}.glb"
                write_glb(tex_path, tex_asset)
                tex_blob = tex_path.read_bytes()
                tex_report = validate_glb(tex_blob)
                entry["textured_glb"] = {
                    "file": f"{tex_dir.name}/{tex_path.name}",
                    "sha256": hashlib.sha256(tex_blob).hexdigest(),
                    "structural_validation_ok": tex_report.valid,
                    "structural_errors": tex_report.errors,
                }

        manifest["objects"].append(entry)

    manifest_path = out_dir / "models_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    bad_glb = [o for o in manifest["objects"] if o["glb"] and not o["glb"]["structural_validation_ok"]]
    print(f"exported {sum(1 for o in manifest['objects'] if o['glb'])} GLB files, "
          f"{total_tris} triangles, {total_dropped} faces dropped")
    print(f"GLB structural validation failures: {len(bad_glb)}")
    print("wrote", manifest_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
