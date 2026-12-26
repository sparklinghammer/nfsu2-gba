r"""Stand the scenery in the scenes: landmarks and sprites, where the data puts them.

``export_world_objects.py`` names the landmarks and sprites and exports them
at the origin. This places them. A scenery placement -- a 164-byte race
record of type 40 -- turns out to carry everything needed:

``+0x0C``, ``+0x14``  the position, 256 times the sector vertices' own unit
``+0x78``             the SECTOR it stands in: 329 of 329 such records lie
                      inside the polygon of the sector they name, which is
                      also what gives the ground height
``+0x2C``             a 16.16 heading with 64 units to the turn -- the
                      integer part never exceeds 63, and one statue is
                      placed four times at 0, 16, 32 and 48
``+0x36``, ``+0x48``  the 1-based mesh number and the texture's asset id
``+0x80``             1024 on all 251 scenery records

The model-to-world scale is ONE raw unit per model unit, MEASURED IN THE
RUNNING GAME (model spec section 8cv, ``probe_landmark_scale.py``): a wall
of a known height is stood in a landmark's own plane, and the two heights
on screen are compared with no camera in the sum. The lion, 320 model units
tall, measures 309 raw units by a 448-unit wall and shares its top row with
a 320-unit one; the statue, 701 model units, measures 717 by an 896-unit
wall. Two landmarks, two tracks. A CAR was then sized without marking it
(section 8cw, ``probe_car_scale.py``): 72 raw units tall and 94 wide end-on
where the 36 car meshes are 57 to 70 and 87 to 114 model units, so one
holds for cars too.

~~The scale is FOUR raw units per model unit, and it rests on two static
measurements: the clock tower's footprint, 672 model units, times four is
2,688 against a sector 2,691 wide; and start-grid slots are most often 448
raw units apart, which a 100-unit-wide car fits at four and cannot at
eight.~~ Both were coincidences. At four the tower does not even fit the
triangle it was matched to, and only 2 of the 16 landmark placements keep
their footprint inside the sector they name; at one, 14 do. The third
support had already gone (section 8ct): ``+0x80`` reads 4.0 as 8.8, but
doubling it changes no lamp on screen -- and, section 8cv, no landmark.

A sprite's size is MEASURED IN THE RUNNING GAME (model spec section 8cu,
``probe_wall_ruler.py``): with every solid wall of the race scene made 896
raw units tall, the walls calibrate the camera frame by frame, and the
street lamp's card -- asset 1001, 64 by 128 texels -- comes out 641 raw
units tall, the median of 31 cards, the same from a camera 900 units up and
from one 100 units up. That is 5 raw units a texel, and the card is half as
wide as tall, so a texel is square. Two earlier values are withdrawn: 8 up,
argued from the lamp's mesh twin, and 12 across, measured on cards whose
foot was hidden behind a step. One sprite, applied to all ten.

THAT NUMBER HAS LOST ITS CONTROL (section 8cw). In a flattened scene, with
wall feet checked against a floor mask, the demo's camera is 64 raw units
up and the horizon on row 56.5 in every calibrated frame; section 8cu's own
fits put the horizon anywhere from row 30 to row 69 and the camera from
-408 to 1,082, and jump between two adjacent frames while the lamp's card
does not move. Its "two camera heights" were two families of a bad fit.
641 is not refuted -- the one sound reading of the same cards gives 512 to
768 -- but it is no longer a measurement with a control, and five raw
units a texel is kept as the middle of that bracket, not as a result.

AND IT IS NOT FIVE (section 8cx, ``probe_sprite_scale.py``). With a wall of
a known height stood in the card's own plane, the card read to a fraction
of a row through bit planes in its picture and the wall read by its top
across four heights, the rows drawn make the lamp 600 raw units tall -- 598
and 604 by two wall planes. The placement's ``+0x70`` sets it: at 512 the
same lamp is 252 tall, at 2400 it is 1,150, and a 64-row sprite at 1200 is
305 where a 128-row one is 597. A sprite texel is ``+0x70 / 256`` raw units,
a halfword in 8.8 fixed point (section 8cy; on a mesh placement the same
halfword moves nothing, and is not used here for one); each card is now
sized by its own placement. The game draws a card one screen row short of
its picture; a quad here shows the whole picture.

Each scene gets one GLB in the SAME frame as ``nfsu2_sceneN.glb``, so the
two overlay exactly; the floor is repeated here, untextured, only so the
file can be opened alone. A scene's scenery is the union over every track
laid out on it.

A mesh is turned by its heading less a quarter turn, as the game turns it
(``landmark_yaw``). Flagged in the output: a sprite always faces the camera,
and glTF has no billboard, so a card faces +Z.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/export_scene_scenery.py `
        --rom "baserom.gba" `
        --output assets/native/track --preview output/scenery_preview.png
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

# python -I implies -P: neither directory is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import export_world_objects as world_objects  # noqa: E402
import extract_assets as assets  # noqa: E402
import extract_models as models  # noqa: E402
import extract_track as track  # noqa: E402
import extract_world_textures as world  # noqa: E402
import render_model_sheet as sheet  # noqa: E402
from gba3dkit.glb import write_glb  # noqa: E402
from gba3dkit.glb_validate import validate_glb  # noqa: E402
from gba3dkit.ir import Material, Mesh, Node, Primitive, SceneAsset, Texture  # noqa: E402
from gba3dkit.png import write_rgba_png  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256
SCENE_UNIT = 256.0                  # raw units per GLB unit, as extract_track
PLACEMENT_UNIT = 256.0              # placement units per raw unit
# Raw units per model unit, MEASURED (section 8cv). It was 4.0 until then,
# on two static coincidences; every landmark exported before was four
# times too large.
MODEL_SCALE = 1.0
MODEL_SCALE_BEFORE_IT_WAS_MEASURED = 4.0
HEADING_TURN = 64.0                 # heading units in one full turn
# Raw units per sprite texel. ~~MEASURED (section 8cu): the lamp's card is
# 641 raw units tall over 128 texels~~, and half as wide as tall over 64.
# History, kept because each value was once exported: 16 across and 8 up
# (section 8cs, argued from the mesh twin); then 12 across (section 8ct,
# measured on cards whose foot was hidden); then ~~5 and 5~~ (section 8cu,
# a camera calibration whose control section 8cw withdrew).
#
# Section 8cx measured it with a wall in the card's own plane and found
# the field that sets it: a texel is the placement's +0x70 over 256 raw
# units -- a halfword, 8.8 fixed point (section 8cy). 1200, which 227 of the
# 235 sprite placements carry, is 4.6875; the other eight carry 512, which
# is 2. TEXEL_ACROSS and TEXEL_UP are the texel of the usual field, kept
# for callers; the exporter itself sizes each card by its own placement.
SIZE_FIELD_AT = 0x70
SIZE_FIELD_UNIT = 256.0
USUAL_SIZE_FIELD = 1200
TEXEL_ACROSS, TEXEL_UP = 4.6875, 4.6875
TEXEL_BEFORE_THE_FIELD_WAS_FOUND = 5.0
# The wall ruler's result for the lamp card: median, quartiles and count,
# and the two camera regimes it was read in -- (samples, median) each.
LAMP_CARD_RAW = 641
# ~~641~~ does not stand: with a wall in the card's plane the rows drawn
# make the lamp 600 raw units tall -- 598 and 604 by two wall planes
# (section 8cx) -- which is 128 texels at 1200 / 256.
LAMP_CARD_RAW_STANDS = False
LAMP_CARD_DRAWN_RAW = 600
LAMP_CARD_QUARTILES = (591, 666)
LAMP_CARD_SAMPLES = 31
LAMP_CARD_BY_CAMERA = {"high, 670..1008 raw": (10, 658),
                       "low, 35..425 raw": (21, 639)}
# ~~The control inside the measurement.~~ Withdrawn by section 8cw: the
# camera is 64 raw units up in every frame calibrated soundly, so neither
# regime above was a camera height. What the same cards give with that
# camera and the horizon on row 56.5 -- 24 rows tall, foot on row 59, half
# a row either way -- is this bracket, and 641 lies inside it.
LAMP_CARD_CONTROL_STANDS = False
LAMP_CARD_BOUNDS = (512, 768)
# The thirty-one whole cards, as (width, height) in screen pixels. The blitter
# writes two pixels a step and rounds the count up, so a card's true width
# lies between the measured one and two less.
LAMP_CARDS_WHOLE = (
    (6, 8), (6, 7), (6, 6), (6, 7), (6, 7), (6, 7), (10, 15), (8, 15),
    (8, 15), (8, 17), (10, 18), (10, 19), (10, 21), (10, 22), (14, 23),
    (14, 24), (18, 31), (16, 27), (14, 25), (14, 24), (12, 23), (14, 24),
    (14, 24), (14, 24), (14, 24), (12, 24), (12, 23), (12, 23), (14, 23),
    (14, 23), (14, 23))
# ~~The nineteen lamp cards behind section 8ct's 0.75~~ -- kept as the
# record of a biased measurement: these cards were cut off at the foot by
# portal steps standing in front of them, which made them look squatter.
LAMP_CARDS_ON_SCREEN = (
    (6, 7), (6, 7), (6, 6), (6, 6), (6, 7), (10, 11), (10, 12), (10, 12),
    (12, 14), (12, 15), (12, 16), (14, 17), (14, 17), (14, 18), (14, 17),
    (12, 15), (12, 14), (12, 15), (12, 16))
LAMP_CARDS_ON_SCREEN_WERE_CUT_AT_THE_FOOT = True
# And what the running game says about +0x80: doubling it on all 121 lamp
# placements left every one of those cards the same size.
SCALE_FIELD_DRIVES_THE_SPRITE = False
SECTOR_AT, HEADING_AT, SCALE_AT = 0x78, 0x2C, 0x80
NO_SECTOR = 0xFFFF


def same_object(placement: dict) -> tuple:
    """What two tracks' placements share when they put the same thing in the same place."""
    landmark = placement["mesh_number"] >= 2
    return (landmark, placement["mesh_number"], placement["asset"], placement["sector"], placement["x"], placement["z"],
            placement["heading_raw"] if landmark else placement.get("size_field", USUAL_SIZE_FIELD))


def heading_degrees(raw: int) -> float:
    """A 16.16 heading with 64 units to the turn, in degrees."""
    return (raw / 65536.0) * 360.0 / HEADING_TURN


def inside(x: float, z: float, corners: list[tuple[float, float]]) -> bool:
    """Even-odd point-in-polygon, on the ground plane."""
    hit = False
    n = len(corners)
    for i in range(n):
        x1, z1 = corners[i]
        x2, z2 = corners[(i + 1) % n]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            hit = not hit
    return hit


def sprite_texel(field: int) -> float:
    """Raw units one sprite texel covers, for a placement's size field."""
    if field <= 0:
        raise ValueError(f"a size field of {field} sizes nothing")
    return field / SIZE_FIELD_UNIT


def read_scenery(rom: bytes) -> list[dict]:
    """Every type-40 placement, with the scene its track is laid out on."""
    out = []
    for group in range(assets.TRACKS):
        header = track.track_header(rom, group)
        scene = track.track_scene(rom, header)
        table = struct.unpack_from(
            "<I", rom,
            assets.GATE_DIRECTORY + 4 * (group * assets.GATE_GROUP))[0] - 0x08000000
        for k in range(header["placements"]):
            at = table + k * assets.PLACEMENT_SIZE
            if struct.unpack_from(
                    "<H", rom, at + world_objects.PLACEMENT_TYPE_AT)[0] \
                    != world_objects.PLACEMENT_SCENERY:
                continue
            out.append({
                "track": group, "scene": scene, "index": k,
                "x": struct.unpack_from("<i", rom, at + 0x0C)[0] / PLACEMENT_UNIT,
                "z": struct.unpack_from("<i", rom, at + 0x14)[0] / PLACEMENT_UNIT,
                "heading_raw": struct.unpack_from("<i", rom, at + HEADING_AT)[0],
                "mesh_number": struct.unpack_from(
                    "<H", rom, at + world_objects.PLACEMENT_MESH_AT)[0],
                "asset": struct.unpack_from(
                    "<H", rom, at + assets.PLACEMENT_ASSET_AT)[0],
                "sector": struct.unpack_from("<H", rom, at + SECTOR_AT)[0],
                "scale_raw": struct.unpack_from("<H", rom, at + SCALE_AT)[0],
                "size_field": struct.unpack_from(
                    "<H", rom, at + SIZE_FIELD_AT)[0],
            })
    return out


def sector_check(placements: list[dict], polys: dict[int, list]) -> dict:
    """How many placements lie inside the sector their record names."""
    named = inside_count = 0
    for p in placements:
        sectors = polys.get(p["scene"], [])
        if p["sector"] == NO_SECTOR or p["sector"] >= len(sectors):
            continue
        edges = sectors[p["sector"]].get("edges")
        if not edges:
            continue
        named += 1
        if inside(p["x"], p["z"], [(e["x"], e["z"]) for e in edges]):
            inside_count += 1
    return {"placements_naming_a_sector": named, "inside_it": inside_count}


def ground_height(sector: dict, x: float, z: float) -> float:
    """The sector's floor where the object stands, raw: on the plane through its first corner that the sector's own
    slope gives, as the game stands it (Ground_GetHeight, src/game/track_ground.c). ~~Its corners' mean~~: the same
    on a flat floor only."""
    first, (across, up, ahead) = sector["edges"][0], sector.get("matrix_q12", (0, 4096, 0))[:3]
    along = (math.floor(x) - first["x"]) * across + (math.floor(z) - first["z"]) * ahead
    one_up = (1 << 24) // (abs(up or 1) + 1) * (-1 if up < 0 else 1)        # sReciprocals, whole numbers as the game's
    return first["floor"] + sector.get("y", 0) + (along * -one_up >> 16) / 256


def scene_frame(x: float, floor: float, z: float) -> tuple[float, float, float]:
    """Raw world units to the scene GLB's frame -- extract_track's own."""
    return (x / SCENE_UNIT, -floor / SCENE_UNIT, -z / SCENE_UNIT)


def landmark_yaw(heading: float) -> float:
    """The turn of a landmark's mesh about glTF's up axis, in degrees, for its placement's heading.

    The game keeps an object's yaw at a quarter turn less its heading (Entity_RunSideways, src/game/car_entity.c) and
    turns the mesh about its own axis, which goes down: the other way round, seen from glTF's. ~~The heading itself~~:
    every landmark was a quarter turn off."""
    return (heading - 90.0) % 360.0


def yaw_quaternion(degrees: float) -> tuple[float, float, float, float]:
    half = math.radians(degrees) / 2.0
    return (0.0, math.sin(half), 0.0, math.cos(half))


def build_scene(rom: bytes, scene_index: int, sectors: list[dict],
                placements: list[dict], directory: list[dict],
                objects: list[dict], palette, digest: str,
                floor_context: bool = True) -> tuple:
    """One scene's scenery as a SceneAsset, and what went into it.

    ``floor_context`` adds an untextured copy of the floor so the file can
    be opened alone; export_maps.py turns it off and supplies the real,
    textured circuit instead.
    """
    textures, materials, meshes, nodes = [], [], [], []
    floor_pos, floor_idx = [], []
    for sector in (sectors if floor_context else []):
        edges = sector.get("edges")
        if not edges or len(edges) < 3:
            continue
        base = len(floor_pos)
        for e in edges:
            floor_pos.append(scene_frame(e["x"], e["floor"], e["z"]))
        for a, b, c in track.flat_triangles([(e["x"], e["z"]) for e in edges]):
            floor_idx.extend([base + a, base + c, base + b])
    if floor_context:
        materials.append(Material(name="nfsu2_floor_context",
                                  double_sided=False, unlit=True))
        meshes.append(Mesh(name="floor_context", primitives=[
            Primitive(positions=floor_pos, indices=floor_idx, material=0)]))
        nodes.append(Node(name="floor_context", mesh=0))

    mesh_of: dict[tuple, int] = {}

    def textured(record: dict, transparent: bool) -> int:
        pixels = assets.read_pixels(rom, record)
        textures.append(Texture(
            name=f"nfsu2_asset{record['id']:04d}", width=record["width"],
            height=record["height"],
            rgba=world_objects.rgba_of(pixels, palette, transparent),
            extras={"asset_id": record["id"],
                    "rom_offset_hex": f"0x{record['offset']:07X}"}))
        materials.append(Material(
            name=f"nfsu2_asset{record['id']:04d}",
            base_color_texture=len(textures) - 1,
            alpha_mode="MASK" if transparent else "OPAQUE",
            double_sided=transparent, unlit=True))
        return len(materials) - 1

    # A scene is the union of its tracks, and each track lays its scenery out
    # again: the forward and reverse routes put the same lion 560 raw units
    # apart. Every object stands where its own track puts it, under a node for
    # the tracks that put it exactly there; hiding the others' leaves a race's.
    placed: list[dict] = []
    done: set[tuple] = set()
    tracks_of: dict[tuple, list[int]] = {}
    for p in placements:
        if p["scene"] == scene_index and p["track"] not in tracks_of.setdefault(same_object(p), []):
            tracks_of[same_object(p)].append(p["track"])
    under: list[tuple[int, ...]] = []            # of each node, the tracks that put it there
    for p in placements:
        if p["scene"] != scene_index:
            continue
        if p["sector"] == NO_SECTOR or p["sector"] >= len(sectors):
            continue
        sector = sectors[p["sector"]]
        if not sector.get("edges"):
            continue
        tracks = tuple(tracks_of[same_object(p)])
        if p["track"] != tracks[0] or same_object(p) in done:
            continue
        done.add(same_object(p))
        if not 0 <= p["asset"] < len(directory):
            continue
        record = directory[p["asset"]]
        floor = ground_height(sector, p["x"], p["z"])
        position = scene_frame(p["x"], floor, p["z"])
        if p["mesh_number"] >= 2:
            obj = p["mesh_number"] - 1
            if obj >= len(objects):
                continue
            kind, mesh_key = "landmark", ("mesh", obj, p["asset"])
            if mesh_key not in mesh_of:
                built = models.build_object(rom, objects[obj], flip=True)
                unit = MODEL_SCALE / SCENE_UNIT
                meshes.append(Mesh(name=f"object{obj:03d}", primitives=[
                    Primitive(positions=[(x * unit, y * unit, z * unit)
                                         for x, y, z in built["positions"]],
                              indices=built["triangles"],
                              texcoords0=built["uvs"],
                              material=textured(record, False))]))
                mesh_of[mesh_key] = len(meshes) - 1
            degrees = heading_degrees(p["heading_raw"])
            turned = landmark_yaw(degrees)
            nodes.append(Node(
                name=f"object{obj:03d}_track{p['track']}_{p['index']}",
                mesh=mesh_of[mesh_key], translation=position,
                rotation=yaw_quaternion(turned),
                extras={"sector": p["sector"], "heading_degrees": degrees}))
        elif p["mesh_number"] == 0 and record["flag"] == world_objects.SPRITE_FLAG:
            field = p.get("size_field", USUAL_SIZE_FIELD)
            if field <= 0:
                continue              # a field that sizes nothing
            kind, mesh_key = "sprite", ("sprite", p["asset"], field)
            if mesh_key not in mesh_of:
                texel = sprite_texel(field)
                half = record["width"] * texel / SCENE_UNIT / 2
                top = record["height"] * texel / SCENE_UNIT
                name = f"sprite{record['id']:04d}" + (
                    "" if field == USUAL_SIZE_FIELD else f"_field{field}")
                meshes.append(Mesh(name=name, primitives=[
                    Primitive(positions=[(-half, 0.0, 0.0), (half, 0.0, 0.0),
                                         (half, top, 0.0), (-half, top, 0.0)],
                              indices=[0, 1, 2, 0, 2, 3],
                              texcoords0=[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0),
                                          (0.0, 0.0)],
                              material=textured(record, True))]))
                mesh_of[mesh_key] = len(meshes) - 1
            nodes.append(Node(
                name=f"sprite{record['id']:04d}_track{p['track']}_{p['index']}",
                mesh=mesh_of[mesh_key], translation=position,
                extras={"sector": p["sector"], "size_field": field}))
        else:
            continue                  # a car slot, or an asset with no card
        item = {"kind": kind, "asset": p["asset"],
                "object": p["mesh_number"] - 1 if kind == "landmark" else None,
                "tracks": list(tracks),
                "sector": p["sector"],
                "position": [round(v, 4) for v in position],
                "heading_degrees": (heading_degrees(p["heading_raw"])
                                    if kind == "landmark" else None),
                "size_field": (p.get("size_field", USUAL_SIZE_FIELD)
                               if kind == "sprite" else None)}
        placed.append(item)
        under.append(tracks)

    loose = len(nodes) - len(under)                 # the floor, when there is one
    nodes += [Node(name=f"{track.group_name(tracks)}_scenery", extras={"tracks": list(tracks)},
                   children=[loose + k for k, own in enumerate(under) if own == tracks])
              for tracks in sorted(set(under))]
    asset = SceneAsset(
        name=f"nfsu2_scene{scene_index}_scenery", textures=textures,
        materials=materials, meshes=meshes, nodes=nodes,
        roots=list(range(loose)) + list(range(len(nodes) - len(set(under)), len(nodes))),
        extras={"source_rom_sha256": digest,
                "frame": "the same as nfsu2_sceneN.glb: raw world units / 256, "
                         "(x, -y, -z)",
                "model_scale": "1 raw unit per model unit, measured in the "
                               "running game on two landmarks against a wall "
                               "in their own plane (section 8cv)",
                "sprite_scale": "a texel is the placement's +0x70 over "
                                "256 raw units, square -- 4.6875 for the "
                                "usual 1200 -- measured in the running game "
                                "with a wall in the card's plane (section "
                                "8cx)",
                "heading": "a mesh is turned by its placement's heading less "
                           "a quarter turn, as the game turns it",
                "limits": "sprites face +Z, where the game turns them to the "
                          "camera"})
    return asset, placed


def draw_preview(rom: bytes, sectors: list[dict], placed: list[dict],
                 directory: list[dict], objects: list[dict], palette,
                 centre: dict, path: Path, size: int = 520,
                 reach: float = 60.0) -> int:
    """A three-quarter view of the neighbourhood of one placed object."""
    pixels = [sheet.BACKGROUND] * (size * size)
    depth = [-1e30] * (size * size)
    cx, cy, cz = centre["position"]
    yaw, pitch = math.radians(35.0), math.radians(28.0)
    scale = size / (2.2 * reach)

    def project(point):
        x, y, z = sheet.rotate((point[0] - cx, point[1] - cy, point[2] - cz),
                               yaw, pitch)
        return (x * scale + size / 2, size * 0.62 - y * scale, z)

    drawn = 0
    for sector in sectors:
        edges = sector.get("edges")
        if not edges or len(edges) < 3:
            continue
        corners = [scene_frame(e["x"], e["floor"], e["z"]) for e in edges]
        if all(abs(c[0] - cx) > reach or abs(c[2] - cz) > reach
               for c in corners):
            continue
        shade = 92 + (sector["index"] * 37) % 46
        pts = [project(c) for c in corners]
        for j in range(1, len(pts) - 1):
            drawn += sheet.draw_triangle(pixels, depth, size, pts[0], pts[j],
                                         pts[j + 1], (shade, shade, shade + 10))

    for item in placed:
        px, py, pz = item["position"]
        if abs(px - cx) > reach or abs(pz - cz) > reach:
            continue
        record = directory[item["asset"]]
        tex = assets.read_pixels(rom, record)
        w, h = record["width"], record["height"]

        def sampler(ta, tb, tc, cut):
            def colour(w0, w1, w2):
                u = w0 * ta[0] + w1 * tb[0] + w2 * tc[0]
                v = w0 * ta[1] + w1 * tb[1] + w2 * tc[1]
                index = tex[min(h - 1, max(0, int(v * h))) * w
                            + min(w - 1, max(0, int(u * w)))]
                if cut and index == 0:
                    return None
                return palette[index][:3]
            return colour

        if item["kind"] == "landmark":
            built = models.build_object(rom, objects[item["object"]], flip=True)
            unit = MODEL_SCALE / SCENE_UNIT
            turn = math.radians(landmark_yaw(item["heading_degrees"]))
            ct, st = math.cos(turn), math.sin(turn)
            world_pts = []
            for x, y, z in built["positions"]:
                x, y, z = x * unit, y * unit, z * unit
                world_pts.append((px + x * ct + z * st, py + y,
                                  pz - x * st + z * ct))
            pts = [project(p) for p in world_pts]
            tris, uvs = built["triangles"], built["uvs"]
            for i in range(0, len(tris) - 2, 3):
                a, b, c = tris[i:i + 3]
                drawn += sheet.draw_triangle(
                    pixels, depth, size, pts[a], pts[b], pts[c],
                    sampler(uvs[a], uvs[b], uvs[c], False))
        else:
            texel = sprite_texel(item.get("size_field") or USUAL_SIZE_FIELD)
            half = w * texel / SCENE_UNIT / 2
            top = h * texel / SCENE_UNIT
            # Turned to the viewer for the picture, as the game turns them.
            rx, rz = math.cos(yaw), math.sin(yaw)
            quad = [(px - half * rx, py, pz + half * rz),
                    (px + half * rx, py, pz - half * rz),
                    (px + half * rx, py + top, pz - half * rz),
                    (px - half * rx, py + top, pz + half * rz)]
            pts = [project(p) for p in quad]
            uv = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
            for a, b, c in ((0, 1, 2), (0, 2, 3)):
                drawn += sheet.draw_triangle(
                    pixels, depth, size, pts[a], pts[b], pts[c],
                    sampler(uv[a], uv[b], uv[c], True))

    rgba = bytearray()
    for r, g, b in pixels:
        rgba += bytes((r, g, b, 255))
    path.parent.mkdir(parents=True, exist_ok=True)
    write_rgba_png(str(path), size, size, bytes(rgba))
    return drawn


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--preview", type=Path, default=None,
                        help="draw the neighbourhood of the first landmark")
    parser.add_argument("--preview-object", type=int, default=62)
    parser.add_argument("--preview-asset", type=int, default=None,
                        help="centre on the first placement of this asset "
                             "instead of on a landmark")
    parser.add_argument("--preview-reach", type=float, default=60.0)
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch: {digest}")

    directory = assets.read_directory(rom)
    objects = models.read_objects(rom)
    scenes = track.scene_pointers(rom)
    polys = {s["scene"]: track.read_scene(rom, s) for s in scenes}
    placements = read_scenery(rom)
    check = sector_check(placements, polys)
    print(f"scenery placements: {len(placements)}; "
          f"{check['inside_it']} of {check['placements_naming_a_sector']} "
          "inside the sector they name", flush=True)

    args.output.mkdir(parents=True, exist_ok=True)
    blocks = world.scene_blocks(rom)
    report = []
    preview_done = False
    for scene in scenes:
        n = scene["scene"]
        palette = world.palette(rom, blocks[n]["palette_at"], world.race_bank(n))
        asset, placed = build_scene(rom, n, polys[n], placements, directory,
                                    objects, palette, digest)
        asset.validate()
        path = args.output / f"nfsu2_scene{n}_scenery.glb"
        write_glb(path, asset)
        blob = path.read_bytes()
        valid = validate_glb(blob)
        kinds = {}
        for item in placed:
            kinds[item["kind"]] = kinds.get(item["kind"], 0) + 1
        print(f"scene {n}: {kinds or 'no scenery'} -> {path.name}, "
              f"valid {valid.valid}", flush=True)
        report.append({"scene": n, "file": path.name,
                       "sha256": hashlib.sha256(blob).hexdigest(),
                       "structural_validation_ok": valid.valid,
                       "structural_errors": valid.errors,
                       "placed": kinds, "items": placed})
        if args.preview and not preview_done:
            if args.preview_asset is not None:
                centre = next((i for i in placed
                               if i["asset"] == args.preview_asset), None)
            else:
                centre = next((i for i in placed
                               if i["object"] == args.preview_object), None)
            if centre:
                drawn = draw_preview(rom, polys[n], placed, directory,
                                     objects, palette, centre, args.preview,
                                     reach=args.preview_reach)
                print(f"preview: {args.preview} ({drawn} pixels)", flush=True)
                preview_done = True

    manifest = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "sector_check": check,
        "model_scale_raw_per_model_unit": MODEL_SCALE,
        "sprite_texel_raw": [TEXEL_ACROSS, TEXEL_UP],
        "sprite_texel_rule": "placement +0x70 / 256 raw units a texel; "
                             "sprite_texel_raw is that for 1200",
        "heading_units_per_turn": HEADING_TURN,
        "scenes": report,
        "limits": [
            "The model scale is measured on two landmarks, the lion and "
            "the statue, and on a car (section 8cw); no traffic vehicle.",
            "The sprite scale is the placement's +0x70 over 256 raw units "
            "a texel (section 8cx), read off six measurements good to 1 to "
            "3 percent and since read out of the walker's code as well "
            "(section 8cz: field * size >> 9, each side); the game draws "
            "each card one screen row short, which a GLB quad does not.",
            "A landmark is turned by its placement's heading less a quarter turn (model spec, section 8fg).",
            "Sprites face +Z; the game turns them to the camera.",
            "Colours are those of the scene's own bank, which its races load (texture spec, section 7).",
            "A scene's scenery is the union over the tracks laid out on it: the node tracks_12_13_scenery holds what "
            "tracks 12 and 13 both put there.",
            "A placement that names no sector is left out, as in the game, which never draws it.",
        ],
    }
    path = args.output / "scenery_manifest.json"
    path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print("wrote", path)
    return 0 if all(r["structural_validation_ok"] for r in report) else 1


if __name__ == "__main__":
    sys.exit(main())
