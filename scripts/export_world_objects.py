r"""Name the model bank's non-car objects, pair them with textures, export GLB.

The bank holds 78 objects. Thirty-six are the cars' hi and lo meshes and
nineteen are spoilers; the other twenty-three had no decoded role. Drawing
them (``render_model_sheet.py``) says what they are, and three independent
routes then pair most of them with a texture in the asset directory:

``traffic``
    Objects 29..36 wear assets 744..751, IN ORDER -- eight raw 128 x 128
    atlases laid out like a car's, plan view over front, rear and side. The
    pairing is a prediction with a control: worn in order, all eight texture
    correctly (wheels on wheels, a ladder on the fire engine); shifted by
    one, all eight are wrong.

``landmarks``
    READ FROM THE CARTRIDGE. A race placement of type 40 carries a 1-based
    mesh number at ``+0x36`` and the texture's asset id at ``+0x48`` -- the
    same 1-based convention the car table uses. Four landmarks are named
    that way, and the pages agree with the shapes: the tower's page has the
    clock on it, the lion's has the lion.

``props``
    Objects 37..42 keep their UVs inside sub-rectangles of one page, and
    asset 932 is a sheet of small props. Worn from it, the box becomes a
    telephone kiosk and the stepped block a yellow works vehicle on large
    wheels, where three other
    pages give nonsense. This one is BY INSPECTION and says so.

``the code`` (section 8cz, ``read_mesh_namers.py``)
    What no table stores can still be written by an instruction. The traffic
    spawner's table at ROM ``0x78C210`` holds seven ``(asset, mesh number)``
    pairs, 744..750 with 30..36, so the "in order" pairing above is STORED
    for objects 29..35; object 36 is not in it and stays a pairing by
    render. And a car menu stores mesh number 78 beside asset 1008: object
    77, the question mark, wears asset 1008.

``the menus`` (section 8ff)
    Object 76, the flat square, is what the menus turn a track's map on:
    ``Map_DrawCircuit`` hands ``Picture_DrawTurned`` the map that the track's
    record names and model 0x4C. The maps are pictures of the menus'
    directory, not of this one. It wears here the first track's.

Objects 28, 63 and 66 are named by shape and left untextured: no placement
and no store to the mesh-number field names them, and inspection did not
settle a page. Section 8cr listed 76 and 77 with them; sections 8ff and 8cz
found theirs. Section 8dn (``probe_object_pages.py``) closes the other three:
the directory's 63 large assets each have an owner, so no page in it is
theirs, and they are exported untextured on purpose.

The ten assets stored with flag ``0x10`` are the world's SPRITES -- lamps,
pylons, poles, trees -- placed by the same records with mesh number 0. Index
0 is transparent, which the blitter's own ``cmp r1, #0`` says (model spec
section 8co). Each is exported as a card in PIXEL units: its world size is
not decoded, and a card that claimed one would be inventing it.

Colours are those a race loads: the cities' palettes are at ROM ``0x659B84``,
city N's at bank N + 1 (texture spec section 7). An object wears the palette of
the first city that places it; the traffic, which no table places, the first
city's. A race then writes two paints drawn at random over entries 0xA0 to
0xBF and the glass over 0xC0: the traffic's here are the palette's own.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/export_world_objects.py `
        --rom "baserom.gba" `
        --output assets/native/models
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: neither directory is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import extract_assets as assets  # noqa: E402
import extract_models as models  # noqa: E402
import read_mesh_namers as namers  # noqa: E402
import extract_world_textures as world  # noqa: E402
import game_pictures  # noqa: E402
from gba3dkit.glb import write_glb  # noqa: E402
from gba3dkit.glb_validate import validate_glb  # noqa: E402
from gba3dkit.ir import Material, Mesh, Node, Primitive, SceneAsset, Texture  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256
OBJECT_COUNT = 78

# What each non-car, non-spoiler object IS, from drawing it. A name here is a
# description of a shape, not a string found in the cartridge.
SHAPES = {
    28: "large vehicle, wedge-nosed, 15 faces",
    29: "ambulance",
    30: "bus",
    31: "saloon car",
    32: "fire engine",
    33: "hatchback",
    34: "delivery van",
    35: "pickup truck",
    36: "sport utility vehicle",
    37: "street lamp, two arms",
    38: "lamp post, lantern head",
    39: "street lamp, one arm",
    40: "telephone kiosk",
    41: "skip",
    42: "yellow works vehicle, large wheels",
    62: "clock tower",
    63: "skyscraper with a spire",
    64: "statue on a pedestal",
    65: "lion on a plinth",
    66: "fountain monument on a hexagonal base",
    67: "observation tower",
    76: "flat square plate",
    77: "question mark",
}
SPOILERS = range(43, 62)

TRAFFIC_FIRST_OBJECT, TRAFFIC_FIRST_ASSET, TRAFFIC_COUNT = 29, 744, 8
PROP_OBJECTS, PROP_SHEET = range(37, 43), 932
MAP_SQUARE = 0x4C                      # the object circuit_map.c draws a map on
TRACKS_AT, TRACK_BYTES, TRACK_MAP = 0x786618, 12, 8     # sTracks; the map's picture, 0 for none
PLACEMENT_TYPE_AT, PLACEMENT_MESH_AT = 0x4E, 0x36
PLACEMENT_SCENERY = 40
SPRITE_FLAG = 0x10


def role_of(index: int, cars: dict[int, dict]) -> dict:
    """Every object's role, with what the role rests on."""
    if not 0 <= index < OBJECT_COUNT:
        raise ValueError(f"object {index} is outside 0..{OBJECT_COUNT - 1}")
    if index in cars:
        car = cars[index]
        lod = "hi" if car["object_hi"] == index else "lo"
        return {"class": "car", "name": f"car {car['index']} ({lod})",
                "basis": "the cartridge's car table at 0x784888"}
    if index in SPOILERS:
        return {"class": "spoiler", "name": f"spoiler {index - 42}",
                "basis": "confirmed in the game: spoiler n is object 42 + n"}
    if index not in SHAPES:
        raise ValueError(f"object {index} is in no car record, is no spoiler "
                         "and has no named shape")
    shape = SHAPES[index]
    if TRAFFIC_FIRST_OBJECT <= index < TRAFFIC_FIRST_OBJECT + TRAFFIC_COUNT:
        klass = "traffic"
    elif index in PROP_OBJECTS:
        klass = "prop"
    elif 62 <= index <= 67:
        klass = "landmark"
    else:
        klass = "other"
    return {"class": klass, "name": shape,
            "basis": "shape, from rendering the mesh"}


def read_placements(rom: bytes) -> list[dict]:
    """The 876 race placements, with the fields that name a mesh and an asset."""
    out = []
    for group in range(assets.TRACKS):
        table = struct.unpack_from(
            "<I", rom, assets.GATE_DIRECTORY + 4 * (group * assets.GATE_GROUP))[0]
        header = struct.unpack_from(
            "<I", rom,
            assets.GATE_DIRECTORY + 4 * (group * assets.GATE_GROUP + 3))[0]
        table -= 0x08000000
        header -= 0x08000000
        count = struct.unpack_from("<8H", rom, header)[2]
        for k in range(count):
            at = table + k * assets.PLACEMENT_SIZE
            out.append({
                "track": group, "index": k,
                "type": struct.unpack_from("<H", rom, at + PLACEMENT_TYPE_AT)[0],
                "mesh_number": struct.unpack_from(
                    "<H", rom, at + PLACEMENT_MESH_AT)[0],
                "asset": struct.unpack_from(
                    "<H", rom, at + assets.PLACEMENT_ASSET_AT)[0],
                "x": struct.unpack_from("<i", rom, at + 0x0C)[0] / 65536.0,
                "z": struct.unpack_from("<i", rom, at + 0x14)[0] / 65536.0,
            })
    return out


def landmark_pairs(placements: list[dict]) -> dict[int, int]:
    """object index -> asset id, as scenery placements name them.

    A mesh number is 1-based, like the car table's. Mesh number 1 with asset
    2 is car 0 and its own atlas, which is the same convention showing itself
    on a record nobody would dispute; it is left out here because the car
    table already owns it.
    """
    pairs: dict[int, int] = {}
    for p in placements:
        if p["type"] != PLACEMENT_SCENERY or p["mesh_number"] < 2:
            continue
        obj = p["mesh_number"] - 1
        if obj >= OBJECT_COUNT:
            continue
        known = pairs.setdefault(obj, p["asset"])
        if known != p["asset"]:
            raise ValueError(f"object {obj} is placed with assets {known} "
                             f"and {p['asset']}")
    return pairs


def texture_pairs(rom: bytes, placements: list[dict]) -> dict[int, dict]:
    """Every non-car pairing this script will export, with its evidence."""
    pairs: dict[int, dict] = {}
    for k in range(TRAFFIC_COUNT):
        pairs[TRAFFIC_FIRST_OBJECT + k] = {
            "asset": TRAFFIC_FIRST_ASSET + k,
            "basis": "order, confirmed by render with a control: in order "
                     "8 of 8 texture correctly, shifted by one 0 of 8; the "
                     "traffic spawner's table does not hold this one"}
    for row in namers.traffic_table(rom):
        known = pairs.get(row["object"])
        if known is None or known["asset"] != row["asset"]:
            raise ValueError(
                f"the traffic table gives object {row['object']} asset "
                f"{row['asset']}, which the order does not")
        pairs[row["object"]] = {
            "asset": row["asset"],
            "basis": "read from the cartridge: the traffic spawner's table "
                     f"at ROM 0x{namers.TRAFFIC_TABLE:X} pairs this asset "
                     "with the mesh number; the order and its render "
                     "control agree"}
    for obj, asset in sorted(landmark_pairs(placements).items()):
        pairs[obj] = {
            "asset": asset,
            "basis": "read from the cartridge: scenery placements carry the "
                     "1-based mesh number at +0x36 and this asset at +0x48"}
    for obj in PROP_OBJECTS:
        pairs[obj] = {
            "asset": PROP_SHEET,
            "basis": "inspection only: worn from this sheet the props are "
                     "recognisable, and three other pages give nonsense"}
    mark = namers.question_mark(rom)
    pairs[mark["object"]] = {
        "asset": mark["asset"],
        "basis": "read from the code: the car menu at "
                 f"0x{namers.ROM_BASE + namers.QUESTION_MARK_AT:08X} stores "
                 "this mesh number to +0x36 and this asset to +0x48"}
    return pairs


def first_map(rom: bytes) -> dict:
    """The map of the first track that has one, in the menus' directory: its size, its pixels, its colours."""
    maps = (struct.unpack_from("<H", rom, TRACKS_AT + TRACK_BYTES * track + TRACK_MAP)[0]
            for track in range(assets.TRACKS))
    track, number = next((track, number) for track, number in enumerate(maps) if number)
    store = next(store for store in game_pictures.STORES if store.folder == "menus")
    picture = game_pictures.read_directory(rom, store)[number]
    return {"track": track, "picture": picture, "pixels": game_pictures.read_pixels(rom, picture),
            "palette": game_pictures.colours_of(rom, store, [picture])[0]}


def rgba_of(pixels: bytes, palette, transparent_zero: bool) -> bytes:
    out = bytearray()
    for value in pixels:
        r, g, b = palette[value][:3]
        out += bytes((r, g, b, 0 if (transparent_zero and value == 0) else 255))
    return bytes(out)


def write_and_check(path: Path, asset: SceneAsset) -> dict:
    asset.validate()
    write_glb(path, asset)
    blob = path.read_bytes()
    report = validate_glb(blob)
    return {"file": f"{path.parent.name}/{path.name}",
            "sha256": hashlib.sha256(blob).hexdigest(),
            "structural_validation_ok": report.valid,
            "structural_errors": report.errors}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--bank", type=int, default=None,
                        help="one palette bank for all; by default each object has that of the first "
                             "city that places it, what none places the first city's, the question mark the garage's")
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch: {digest}")

    directory = assets.read_directory(rom)
    objects = models.read_objects(rom)
    cars = models.car_by_object(models.read_cars(rom))
    placements = read_placements(rom)
    pairs = texture_pairs(rom, placements)
    places = game_pictures.world_palettes(rom)

    def colours_of(asset: int) -> tuple[list, str]:
        """The palette an asset is shown with, and what it rests on."""
        at = places[asset] if args.bank is None else game_pictures.RACE_COLOURS + game_pictures.BANK * args.bank
        return world.palette(rom, at), (
            f"the 256 colours at ROM 0x{at:X}: " + (
                "the garage's" if at == game_pictures.GARAGE_COLOURS else
                f"bank {(at - game_pictures.RACE_COLOURS) // game_pictures.BANK} of the cities', city N's being N + 1; "
                "a race writes the cars' paints and glass over entries 0xA0 to 0xC0 and 0xD0 to 0xDF, "
                "the player's neon over 0x9B to 0x9F"))

    out_dir = args.output
    textured_dir = out_dir / "world_textured"
    sprite_dir = out_dir / "sprites"
    textured_dir.mkdir(parents=True, exist_ok=True)
    sprite_dir.mkdir(parents=True, exist_ok=True)

    entries = []
    for obj in objects:
        index = obj["index"]
        entry = {"index": index, "role": role_of(index, cars),
                 "texture": None, "glb": None}
        pair = pairs.get(index)
        page = None
        if pair is not None:
            record = directory[pair["asset"]]
            pixels = assets.read_pixels(rom, record)
            palette, palette_note = colours_of(record["id"])
            page = f"nfsu2_asset{record['id']:04d}"
        elif index == MAP_SQUARE:
            shown = first_map(rom)
            picture, pixels, palette = shown["picture"], shown["pixels"], shown["palette"]
            record = {"id": picture.number, "width": picture.width, "height": picture.height,
                      "offset": picture.at, "storage": picture.kind}
            palette_note = "the menus' own, by the screen that shows the picture"
            page = f"nfsu2_menu_picture{picture.number:04d}"
            pair = {"basis": f"read from the code: Map_DrawCircuit turns a track's map on this model; "
                             f"the map of track {shown['track']}, a picture of the menus' directory"}
        if page is not None:
            built = models.build_object(rom, obj, flip=True)
            name = f"vehicle_obj{index:03d}_world_tex"
            texture = Texture(
                name=page,
                width=record["width"], height=record["height"],
                rgba=rgba_of(pixels, palette, False),
                extras={"asset_id": record["id"],
                        "rom_offset_hex": f"0x{record['offset']:07X}",
                        "storage": record["storage"],
                        "palette": palette_note})
            asset = SceneAsset(
                name=name, textures=[texture],
                materials=[Material(name="nfsu2_world_object",
                                    base_color_texture=0, double_sided=False,
                                    unlit=True)],
                meshes=[Mesh(name=name, primitives=[Primitive(
                    positions=built["positions"], indices=built["triangles"],
                    texcoords0=built["uvs"], material=0)])],
                nodes=[Node(name=name, mesh=0)], roots=[0],
                extras={"source_rom_sha256": digest,
                        "role": entry["role"]["name"],
                        "pairing_basis": pair["basis"],
                        "uv_mapping": "UV 0..1 addresses the whole page"})
            entry["texture"] = {"asset": record["id"],
                                "size": [record["width"], record["height"]],
                                "basis": pair["basis"]}
            entry["glb"] = write_and_check(textured_dir / f"{name}.glb", asset)
        entries.append(entry)

    sprites = []
    for record in directory:
        if record["flag"] != SPRITE_FLAG:
            continue
        pixels = assets.read_pixels(rom, record)
        palette, palette_note = colours_of(record["id"])
        w, h = record["width"], record["height"]
        name = f"sprite_asset{record['id']:04d}"
        # A card in PIXEL units, standing on the ground line, facing +Z.
        positions = [(-w / 2, 0.0, 0.0), (w / 2, 0.0, 0.0),
                     (w / 2, float(h), 0.0), (-w / 2, float(h), 0.0)]
        uvs = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
        texture = Texture(name=f"nfsu2_asset{record['id']:04d}", width=w,
                          height=h, rgba=rgba_of(pixels, palette, True),
                          extras={"asset_id": record["id"],
                                  "rom_offset_hex": f"0x{record['offset']:07X}",
                                  "palette": palette_note,
                                  "transparency": "index 0, per the blitter"})
        asset = SceneAsset(
            name=name, textures=[texture],
            materials=[Material(name="nfsu2_sprite", base_color_texture=0,
                                alpha_mode="MASK", double_sided=True,
                                unlit=True)],
            meshes=[Mesh(name=name, primitives=[Primitive(
                positions=positions, indices=[0, 1, 2, 0, 2, 3],
                texcoords0=uvs, material=0)])],
            nodes=[Node(name=name, mesh=0)], roots=[0],
            extras={"source_rom_sha256": digest,
                    "units": "PIXELS: the sprite's world size is not decoded",
                    "placed": sum(1 for p in placements
                                  if p["asset"] == record["id"])})
        placed = [{"track": p["track"], "x": p["x"], "z": p["z"]}
                  for p in placements if p["asset"] == record["id"]]
        sprites.append({"asset": record["id"], "size": [w, h],
                        "rom_offset_hex": f"0x{record['offset']:07X}",
                        "placements": len(placed), "placed_at": placed,
                        "glb": write_and_check(sprite_dir / f"{name}.glb",
                                               asset)})

    by_class: dict[str, int] = {}
    for entry in entries:
        by_class[entry["role"]["class"]] = by_class.get(
            entry["role"]["class"], 0) + 1
    landmarks_placed = [p for p in placements
                        if p["type"] == PLACEMENT_SCENERY
                        and 2 <= p["mesh_number"] <= OBJECT_COUNT]
    manifest = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "palette": "each object's is in its GLB file: the bank of the first city that places it, the "
                   "garage's for the question mark, the first city's for the others"
                   if args.bank is None else f"bank {args.bank} for all",
        "objects_by_class": by_class,
        "textured_here": sum(1 for e in entries if e["glb"]),
        "untextured_non_car": [e["index"] for e in entries
                               if e["role"]["class"] not in ("car", "spoiler")
                               and not e["glb"]],
        "landmark_placements": [
            {"track": p["track"], "object": p["mesh_number"] - 1,
             "asset": p["asset"], "x": p["x"], "z": p["z"]}
            for p in landmarks_placed],
        "objects": entries,
        "sprites": sprites,
        "limits": [
            "A shape name describes a rendered mesh; no string in the "
            "cartridge names these objects.",
            "The traffic's paints are the palette's own: a race draws two others at random.",
            "Sprite cards are in pixel units; no world size is decoded.",
            "Objects 28, 63 and 66 are named and left untextured: no "
            "placement and no store to the mesh-number field read by "
            "read_mesh_namers.py names them.",
            "Object 36 and the props 37..42 are textured, and nothing read "
            "names them either: their pages rest on order and inspection.",
        ],
    }
    path = out_dir / "world_objects_manifest.json"
    path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    bad = [e for e in entries if e["glb"]
           and not e["glb"]["structural_validation_ok"]]
    bad += [s for s in sprites if not s["glb"]["structural_validation_ok"]]
    print(f"objects by class: {by_class}")
    print(f"textured GLB: {manifest['textured_here']}; sprite cards: "
          f"{len(sprites)}; invalid: {len(bad)}")
    print("wrote", path)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
