r"""The page a spoiler wears, and where it stands: its car's, at the car's anchor.

Section 8cz read in the entity walker that a record's second object -- a
spoiler -- is drawn "from the next texture slot", ``+0x88`` plus one, and
the ledger of section 8dq left the nineteen spoilers open because nobody
had read what such a slot holds. This reads it. (Model spec section 8dr.)

``the slot is a transform``
    ``+0x88`` indexes a table at the renderer context's ``+0xFC`` whose
    entries are 48 bytes: nine words of a rotation in 2.14 and three of a
    translation. The walker hands one entry to the mesh drawer per object.
    The page -- pixels, width, height -- is set once per record, before the
    loop over its objects: **a spoiler is drawn from its car's page.**

``the next transform is the car's, moved to an anchor``
    The car's own routine (``0x08131580``), when the record carries a
    second object, copies the car's 48 bytes into the entry after it and
    replaces the translation by the transform of one vector: (0, y, z),
    two halfwords of the car's record in the car table. Every car has its
    own anchor; the spoiler chosen changes nothing.

``--garage`` (EXP-0024)
    Plants a spoiler in a save, shows the car in the career garage and
    races it, and holds the entry after the car's against that model,
    integer for integer.

``--export DIR``
    Writes the nineteen spoilers as textured GLB -- each wearing a car's
    atlas, as the game draws it -- and every car with a spoiler standing at
    its anchor.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/export_spoilers.py --rom $gbaRom --static
    $gbaPython -I scripts/export_spoilers.py --rom $gbaRom `
        --export assets/native/models `
        --palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin
    $gbaPython -I scripts/export_spoilers.py --rom $gbaRom --garage `
        --work-dir $env:TEMP\nfsu2_exp0024 --output experiments/EXP-0024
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
import probe_object_pages as pages  # noqa: E402
import read_mesh_namers as namers  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256
ROM_BASE = 0x08000000

CARS = assets.CAR_COUNT
SPOILER_FIRST_OBJECT = namers.SPOILER_BASE + 1      # object 43 is spoiler 1
SPOILERS = namers.SPOILERS

# The car table as the game addresses it: one record of 0x4C bytes a car,
# from 0x7848A0. (The exporters' 0x784888 is the same table read 0x18 early.)
GAME_CAR_TABLE = 0x7848A0
CAR_RECORD = assets.CAR_RECORD
ANCHOR_Z_AT = 0x30                     # signed halfwords, model units
ANCHOR_Y_AT = 0x32

# The renderer context's transforms.
CONTEXT = 0x030000C0
TRANSFORMS_AT = 0xFC
TRANSFORM = 48                         # 12 words: 3 x 3 in 2.14, then a translation
ONE = 1 << 14
ENTITIES_AT = 0x3C
ENTITY = 164
RECORD_COUNTS_AT = 0xF8
SLOT_AT = 0x88
NO_SLOT = 0xFF
PLAYER_INDEX = 0x03000068

# The walker's loop over a record's objects: transform = table + 48 * slot.
WALKER_SLOT = 0x14AF48
WALKER_SLOT_WORDS = (0xE19230B0,       # ldrh r3, [r2, r0]     the object's slot
                     0xE59610FC,       # ldr  r1, [r6, #0xfc]  the table
                     0xE0833083,       # add  r3, r3, r3, lsl #1
                     0xE0811203,       # add  r1, r1, r3, lsl #4
                     0xE58D1084)       # str  r1, [sp, #0x84]  the drawer's argument
# The car's routine, where it stamps the entry after its own.
STAMP = (0x13181E, 0x131860,
         "362a7411a9cd165f89ddec8fd9124491d91f5198611b54888e2d280fb87a636a")
STAMP_NEXT_AT = 0x131598               # adds r0, #0x30: the entry after the car's
STAMP_COPY_AT = 0x13182E               # movs r2, #0x30: bytes copied
STAMP_Y_AT = 0x13183C                  # movs r3, #0x32 ; ldrsh r0, [r5, r3]
STAMP_Z_AT = 0x131842                  # movs r6, #0x30 ; ldrsh r0, [r5, r6]
# The vector transform it calls: out = (M . v >> 14) + t.
TRANSFORM_VECTOR = 0x1449B0

EXAMPLE_CAR = 2                        # the car whose atlas a lone spoiler is shown on
SAMPLES_IN_THE_GARAGE = 3
SAMPLES_IN_THE_RACE = 6
# (garage steps, spoiler planted): cars 0, 7, 6 and 14 with a career's progress of 127.
RUNS = ((0, 1), (1, 7), (2, 19), (3, 12))
RACE_PROGRESS = 127


def thumb_move_immediate(halfword: int) -> tuple[int, int]:
    """``movs rd, #imm`` -> (rd, imm); anything else is refused."""
    if halfword & 0xF800 != 0x2000:
        raise ValueError(f"0x{halfword:04X} is not movs rd, #imm")
    return halfword >> 8 & 7, halfword & 0xFF


def thumb_add_immediate(halfword: int) -> tuple[int, int]:
    """``adds rd, #imm`` -> (rd, imm); anything else is refused."""
    if halfword & 0xF800 != 0x3000:
        raise ValueError(f"0x{halfword:04X} is not adds rd, #imm")
    return halfword >> 8 & 7, halfword & 0xFF


def walker_reading(rom: bytes) -> dict:
    """Where the walker finds an object's transform: the table and the stride."""
    words = struct.unpack_from(f"<{len(WALKER_SLOT_WORDS)}I", rom, WALKER_SLOT)
    if words != WALKER_SLOT_WORDS:
        raise ValueError("the walker's loop is not the one read")
    times_three = words[2] >> 7 & 0x1F          # r3 + (r3 << 1)
    shift = words[3] >> 7 & 0x1F
    return {"table_at_context": words[1] & 0xFFF,
            "stride": ((1 << times_three) + 1) << shift}


def stamp_reading(rom: bytes) -> dict:
    """What the car's routine writes into the entry after its own transform."""
    start, end, digest = STAMP
    if hashlib.sha256(rom[start:end]).hexdigest() != digest:
        raise ValueError("the routine that stamps the second transform is not the one read")

    def half(at: int) -> int:
        return struct.unpack_from("<H", rom, at)[0]

    return {"next_entry_is_bytes_on": thumb_add_immediate(half(STAMP_NEXT_AT))[1],
            "bytes_copied": thumb_move_immediate(half(STAMP_COPY_AT))[1],
            "y_at": thumb_move_immediate(half(STAMP_Y_AT))[1],
            "z_at": thumb_move_immediate(half(STAMP_Z_AT))[1],
            "x": 0}


def anchor(rom: bytes, car: int) -> tuple[int, int, int]:
    """Where a car carries its spoiler: (x, y, z) in the car's own model units."""
    if not 0 <= car < CARS:
        raise ValueError(f"car {car} outside 0..{CARS - 1}")
    record = GAME_CAR_TABLE + car * CAR_RECORD
    if record + CAR_RECORD > len(rom):
        raise ValueError("the car table is outside the image")
    z, y = struct.unpack_from("<2h", rom, record + ANCHOR_Z_AT)
    return 0, y, z


def anchors(rom: bytes) -> list[dict]:
    out = []
    for car in range(CARS):
        x, y, z = anchor(rom, car)
        out.append({"car": car, "native": [x, y, z], "exported": [x, -y, -z]})
    return out


def second_transform(car: tuple, vector: tuple) -> tuple:
    """The entry the routine writes after a car's: the car's, moved to a vector.

    ``0x081449B0``, in integers: each translation word is the car's plus
    the vector through the rotation, shifted down fourteen with the sign.
    """
    if len(car) != 12:
        raise ValueError(f"a transform is 12 words, got {len(car)}")
    if len(vector) != 3:
        raise ValueError(f"a vector is 3 words, got {len(vector)}")
    moved = [(sum(vector[r] * car[r * 3 + k] for r in range(3)) >> 14) + car[9 + k]
             for k in range(3)]
    return tuple(car[:9]) + tuple(moved)


def spoiler_patch(rom: bytes, width: int = 256, height: int = 200) -> dict:
    """The part of a car's atlas the nineteen spoilers' UV faces lie in, in texels."""
    objects = models.read_objects(rom)
    us, vs = [], []
    per_object = {}
    for index in range(SPOILER_FIRST_OBJECT, SPOILER_FIRST_OBJECT + SPOILERS):
        faces = pages.uv_faces(rom, objects[index])
        if not faces:
            raise ValueError(f"object {index} has no face with UV")
        mine_u = [u / pages.UV_ONE * width for face in faces for u, _ in face]
        mine_v = [v / pages.UV_ONE * height for face in faces for _, v in face]
        per_object[index] = [min(mine_u), min(mine_v), max(mine_u), max(mine_v)]
        us += mine_u
        vs += mine_v
    return {"box": [int(min(us)), int(min(vs)), int(max(us)) + 1, int(max(vs)) + 1],
            "per_object": per_object}


def static_report(rom: bytes) -> dict:
    return {"rom_sha256": hashlib.sha256(rom).hexdigest(),
            "walker": walker_reading(rom), "stamp": stamp_reading(rom),
            "anchors": anchors(rom), "patch": spoiler_patch(rom)["box"]}


# --- The running game (EXP-0024) ---------------------------------------------

def read_transforms(core, slot: int) -> tuple[tuple, tuple]:
    """The entry a slot names and the one after it, as the context holds them."""
    table = struct.unpack("<I", core.read(CONTEXT + TRANSFORMS_AT, 4))[0]
    raw = core.read(table + slot * TRANSFORM, 2 * TRANSFORM)
    return (struct.unpack_from("<12i", raw, 0), struct.unpack_from("<12i", raw, TRANSFORM))


def read_carriers(core) -> list[dict]:
    """Every record that carries a second object, with its two transforms."""
    context = core.read(CONTEXT, 0x100)
    base = struct.unpack_from("<I", context, ENTITIES_AT)[0]
    placed, pool = struct.unpack_from("<2H", context, RECORD_COUNTS_AT)
    blob = core.read(base, (placed + pool) * ENTITY)
    out = []
    for index in range(placed + pool):
        record = blob[index * ENTITY:(index + 1) * ENTITY]
        second = struct.unpack_from("<h", record, namers.SECOND_AT)[0]
        if not second:
            continue
        slot = record[SLOT_AT]
        row = {"record": index, "mesh_number": struct.unpack_from("<h", record, 0x36)[0],
               "second": second, "slot": slot, "car": record[0x89]}
        if slot != NO_SLOT:
            row["transform"], row["next"] = (list(t) for t in read_transforms(core, slot))
        out.append(row)
    return out


def judge(rom: bytes, row: dict, spoiler: int) -> dict:
    """One reading against the model: the object, the rotation, the place."""
    mine = row.get("transform")
    model = second_transform(tuple(mine), anchor(rom, row["car"])) if mine else None
    return {
        "second_is_the_spoiler": abs(row["second"]) == namers.SPOILER_BASE + spoiler,
        "has_a_slot": row["slot"] != NO_SLOT,
        "rotation_is_the_car_s": bool(mine) and row["next"][:9] == mine[:9],
        "next_is_the_model_s": bool(mine) and tuple(row["next"]) == model}


ANSWERS = ("second_is_the_spoiler", "has_a_slot", "rotation_is_the_car_s",
           "next_is_the_model_s")


def garage_and_race(rom: bytes, work: Path, runs=RUNS) -> dict:
    """EXP-0024: plant a spoiler, show the car in the garage, race it, read both."""
    import nfs_runtime as rt
    import probe_far_rule as far
    import probe_traffic_records as traffic

    bits = namers.save_spoiler_bits(rom)
    image = work / "bnfe_spoiler_place.gba"
    done = []
    for steps, spoiler in runs:
        image.write_bytes(rom)
        seen = {"garage": [], "race": []}

        def sample(core, where, count, every):
            for _ in range(count):
                rt.run_frames(core, every)
                for row in read_carriers(core):
                    seen[where].append({**row, **judge(rom, row, spoiler)})

        try:
            core = far.standing_race(
                image, cars=RACE_PROGRESS,
                doctor=lambda save, value=spoiler: traffic.with_spoiler_field(
                    save, value, bits),
                garage_steps=steps,
                in_the_garage=lambda core: sample(core, "garage", SAMPLES_IN_THE_GARAGE, 7))
            rt.run_frames(core, 120)
            sample(core, "race", SAMPLES_IN_THE_RACE, 23)
            core.lib.retro_unload_game()
            core.lib.retro_deinit()
        finally:
            for left in work.glob("bnfe_spoiler_place.*"):
                left.unlink(missing_ok=True)
        done.append({"garage_steps": steps, "spoiler": spoiler, **seen})
    return {"what_was_written": "a save with the spoiler field of every car set; "
                                "no RAM was written",
            "runs": done, "summary": summarise(done)}


def summarise(runs: list[dict]) -> dict:
    """The totals of the runs, the garage and the race apart."""
    def tally(where: str) -> dict:
        rows = [row for run in runs for row in run[where]]
        out = {"readings": len(rows), "cars": sorted({row["car"] for row in rows})}
        for answer in ANSWERS:
            out[answer] = sum(1 for row in rows if row[answer])
        return out

    return {"runs": len(runs), "spoilers": sorted({run["spoiler"] for run in runs}),
            "garage": tally("garage"), "race": tally("race")}


MARK = 0xFF                            # the index written over the atlas
MARK_SETTLE = 120                      # frames of the race before the first poke
MARK_FRAMES = 12                       # frames the atlas is held marked
ATLAS_AT = 0x84                        # the record's staged atlas
ATLAS_WIDTH = 256
ATLAS_ROWS_MARKED = 166                # above the wheels, which the race redraws
SCREEN_WIDTH = 240
MARK_WALKS = ((True, "none"), (True, "patch"), (True, "rest"),
              (False, "none"), (False, "patch"))


def changed(before: list[int], after: list[int], width: int) -> dict:
    """The pixels two frames differ by: how many, and the box they lie in."""
    if len(before) != len(after):
        raise ValueError(f"frames of {len(before)} and {len(after)} pixels")
    if width < 1 or len(before) % width:
        raise ValueError(f"{len(before)} pixels are not rows of {width}")
    at = [k for k, (a, b) in enumerate(zip(before, after)) if a != b]
    if not at:
        return {"pixels": 0, "box": None, "at": []}
    xs, ys = [k % width for k in at], [k // width for k in at]
    return {"pixels": len(at), "box": [min(xs), min(ys), max(xs) + 1, max(ys) + 1],
            "at": at}


def mark_the_patch(rom: bytes, work: Path, spoiler: int = 19, steps: int = 2) -> dict:
    """EXP-0024, on screen: mark the staged atlas and see which pixels change.

    Five standing races from the same garage entry, read at the same frame:
    with the spoiler -- untouched, the patch marked, everything but the
    patch marked -- and without one -- untouched, the patch marked. The core
    is deterministic and the race is left alone, so two walks of one save
    differ only by the poke. If a spoiler is drawn from its car's page: the
    patch moves pixels only when there is a spoiler, and never a pixel the
    rest of the atlas moves.
    """
    import nfs_runtime as rt
    import probe_car_atlas_map as probe
    import probe_far_rule as far
    import probe_traffic_records as traffic

    bits = namers.save_spoiler_bits(rom)
    x0, y0, x1, y1 = spoiler_patch(rom)["box"]
    image = work / "bnfe_spoiler_mark.gba"
    frames = {}
    for with_one, mode in MARK_WALKS:
        value = spoiler if with_one else 0
        image.write_bytes(rom)
        try:
            core = far.standing_race(
                image, cars=RACE_PROGRESS, garage_steps=steps,
                doctor=lambda save, value=value: traffic.with_spoiler_field(
                    save, value, bits))
            rt.run_frames(core, MARK_SETTLE)
            for _ in range(MARK_FRAMES):
                player = struct.unpack("<I", core.read(PLAYER_INDEX, 4))[0]
                base = struct.unpack("<I", core.read(CONTEXT + ENTITIES_AT, 4))[0]
                record = core.read(base + player * ENTITY, ENTITY)
                second = struct.unpack_from("<h", record, namers.SECOND_AT)[0]
                if bool(second) != with_one:
                    raise SystemExit(f"the player's second object is {second}")
                atlas = struct.unpack_from("<I", record, ATLAS_AT)[0]
                if not atlas:
                    raise SystemExit("the player's car has no staged atlas")
                if mode == "patch":
                    for y in range(y0, y1):
                        far._write(core, atlas + y * ATLAS_WIDTH + x0,
                                   bytes([MARK]) * (x1 - x0))
                elif mode == "rest":
                    kept = [core.read(atlas + y * ATLAS_WIDTH + x0, x1 - x0)
                            for y in range(y0, y1)]
                    far._write(core, atlas, bytes([MARK]) * (ATLAS_WIDTH * ATLAS_ROWS_MARKED))
                    for y, row in zip(range(y0, y1), kept):
                        far._write(core, atlas + y * ATLAS_WIDTH + x0, row)
                rt.run_frames(core, 1)
            frames[(with_one, mode)] = probe.shown_frame(core)
            core.lib.retro_unload_game()
            core.lib.retro_deinit()
        finally:
            for left in work.glob("bnfe_spoiler_mark.*"):
                left.unlink(missing_ok=True)
    patch = changed(frames[(True, "none")], frames[(True, "patch")], SCREEN_WIDTH)
    rest = changed(frames[(True, "none")], frames[(True, "rest")], SCREEN_WIDTH)
    bare = changed(frames[(False, "none")], frames[(False, "patch")], SCREEN_WIDTH)
    both = len(set(patch.pop("at")) & set(rest.pop("at")))
    bare.pop("at")
    return {
        "what_was_written": f"RAM pokes, each for {MARK_FRAMES} frames of a standing race: "
                            f"index 0x{MARK:02X} over texels [{x0}, {y0}, {x1}, {y1}) of "
                            "the player's staged atlas (the patch), or over its rows 0 "
                            f"to {ATLAS_ROWS_MARKED - 1} but for those texels (the rest)",
        "garage_steps": steps, "spoiler": spoiler,
        "with_the_spoiler": {"patch": patch, "rest": rest, "pixels_both_change": both},
        "without_a_spoiler": {"patch": bare}}


# --- The export ----------------------------------------------------------------

def spoiler_object(spoiler: int) -> int:
    if not 1 <= spoiler <= SPOILERS:
        raise ValueError(f"spoiler {spoiler} outside 1..{SPOILERS}")
    return namers.SPOILER_BASE + spoiler


def spoiler_for(car: int) -> int:
    """The spoiler a car is shown with: an exporter's choice, every one used."""
    return 1 + car % SPOILERS


def build_scene(rom: bytes, texture, car: dict | None, spoiler: int, name: str):
    """A spoiler alone, or on its car at the car's anchor, wearing the car's atlas."""
    from gba3dkit.ir import Material, Mesh, Node, Primitive, SceneAsset

    objects = models.read_objects(rom)

    def mesh_of(index: int, label: str):
        built = models.build_object(rom, objects[index], flip=True)
        return Mesh(name=label, primitives=[Primitive(
            positions=built["positions"], indices=built["triangles"],
            texcoords0=built["uvs"], material=0)])

    part = spoiler_object(spoiler)
    meshes, nodes = [], []
    extras = {"source_rom_sha256": hashlib.sha256(rom).hexdigest(),
              "spoiler": spoiler, "spoiler_object": part,
              "page": "the car's own atlas: the walker sets one page a record "
                      "and draws both objects from it"}
    if car is not None:
        x, y, z = anchor(rom, car["index"])
        meshes.append(mesh_of(car["object_hi"], f"car{car['index']:02d}"))
        nodes.append(Node(name=f"car{car['index']:02d}", mesh=0))
        meshes.append(mesh_of(part, f"spoiler{spoiler:02d}"))
        # the export's axes are (x, -y, -z), so the anchor is too
        nodes.append(Node(name=f"spoiler{spoiler:02d}", mesh=1,
                          translation=(float(x), float(-y), float(-z))))
        extras.update(car=car["index"], car_object=car["object_hi"],
                      anchor_native=[x, y, z],
                      anchor_read_from=f"ROM 0x{GAME_CAR_TABLE + car['index'] * CAR_RECORD + ANCHOR_Z_AT:X}",
                      spoiler_chosen_by="the exporter: any of the nineteen stands "
                                        "at the same anchor")
    else:
        meshes.append(mesh_of(part, f"spoiler{spoiler:02d}"))
        nodes.append(Node(name=f"spoiler{spoiler:02d}", mesh=0))
    scene = SceneAsset(
        name=name, textures=[texture],
        materials=[Material(name="nfsu2_car", base_color_texture=0,
                            double_sided=False, unlit=True)],
        meshes=meshes, nodes=nodes, roots=list(range(len(nodes))), extras=extras)
    scene.validate()
    return scene


def export(rom: bytes, out_dir: Path, palette: Path, base_lo: int = 0xD0,
           base_hi: int = 0xC0, example_car: int = EXAMPLE_CAR) -> dict:
    """Nineteen spoilers, and eighteen cars each with one, as textured GLB."""
    from gba3dkit.glb import write_glb
    from gba3dkit.glb_validate import validate_glb

    cars = models.read_cars(rom)
    if not 0 <= example_car < len(cars):
        raise ValueError(f"car {example_car} outside 0..{len(cars) - 1}")
    textures = {car["index"]: models.load_native_texture(
        rom, palette, base_lo, base_hi, car, rims=True) for car in cars}

    def write(folder: str, name: str, scene) -> dict:
        path = out_dir / folder / f"{name}.glb"
        path.parent.mkdir(parents=True, exist_ok=True)
        write_glb(path, scene)
        blob = path.read_bytes()
        check = validate_glb(blob)
        return {"glb": f"{folder}/{path.name}", "sha256": hashlib.sha256(blob).hexdigest(),
                "structural_validation_ok": check.valid, "structural_errors": check.errors}

    alone, mounted = [], []
    for spoiler in range(1, SPOILERS + 1):
        name = f"spoiler{spoiler:02d}_obj{spoiler_object(spoiler):03d}"
        scene = build_scene(rom, textures[example_car], None, spoiler, name)
        alone.append({"spoiler": spoiler, "object": spoiler_object(spoiler),
                      "atlas_of_car": example_car, **write("spoilers", name, scene)})
    for car in cars:
        spoiler = spoiler_for(car["index"])
        name = f"car{car['index']:02d}_obj{car['object_hi']:03d}_spoiler{spoiler:02d}"
        scene = build_scene(rom, textures[car["index"]], car, spoiler, name)
        mounted.append({"car": car["index"], "object": car["object_hi"],
                        "spoiler": spoiler, "anchor_native": list(anchor(rom, car["index"])),
                        **write("cars_with_spoiler", name, scene)})
    manifest = {
        "rom_sha256": hashlib.sha256(rom).hexdigest(),
        "what": "the nineteen spoilers wearing a car's atlas, and each car with "
                "one spoiler standing at the car's anchor",
        "page": "read from the code: the walker sets one page a record and draws "
                "both of its objects from it, so a spoiler wears its car's atlas",
        "place": "read from the code and held in the running game: the entry after "
                 "the car's transform is the car's, translated by (0, y, z) of the "
                 "car table",
        "colours": {"status": "the same as the textured cars: the race palette of one "
                              "capture, body row 0xD0",
                    "lone_spoilers_shown_on_the_atlas_of_car": example_car},
        "choice": "which spoiler a car is shown with is the exporter's "
                  "(1 + car modulo 19); every car takes all nineteen",
        "patch_texels": spoiler_patch(rom)["box"],
        "spoilers": alone, "cars_with_spoiler": mounted}
    (out_dir / "spoilers").mkdir(parents=True, exist_ok=True)
    (out_dir / "spoilers" / "spoilers_manifest.json").write_text(
        json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n")
    return manifest


def draw_sheet(rom: bytes, palette: Path, path: Path, size: int = 200) -> None:
    """A contact sheet for looking: every car with its spoiler, from behind."""
    import render_model_sheet as sheet
    from gba3dkit.png import write_rgba_png

    cars = models.read_cars(rom)
    tiles = []
    for car in cars:
        texture = models.load_native_texture(rom, palette, 0xD0, 0xC0, car, rims=True)
        spoiler = spoiler_for(car["index"])
        scene = build_scene(rom, texture, car, spoiler, "sheet")
        tile = sheet.render_asset(scene, size, yaw=2.5, pitch=0.45)
        sheet.stamp_number(tile, size, car["index"])
        tiles.append(tile)
    width, height, rgba = sheet.build_sheet(tiles, size, 6)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_rgba_png(str(path), width, height, rgba)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--static", action="store_true",
                        help="read the cartridge only and print the summary")
    parser.add_argument("--export", type=Path,
                        help="write spoilers/ and cars_with_spoiler/ under this directory")
    parser.add_argument("--palette", type=Path, help="512-byte BGR555 palette for the GLB")
    parser.add_argument("--sheet", type=Path, help="draw every car with its spoiler")
    parser.add_argument("--garage", action="store_true",
                        help="EXP-0024: plant a spoiler, read the two transforms in "
                             "the garage and in a race")
    parser.add_argument("--work-dir")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    report = static_report(rom)
    print(f"transforms: context +0x{report['walker']['table_at_context']:X}, "
          f"{report['walker']['stride']} bytes each")
    stamp = report["stamp"]
    print(f"second transform: the car's {stamp['bytes_copied']} bytes copied "
          f"{stamp['next_entry_is_bytes_on']} on, moved to (0, record+0x{stamp['y_at']:X}, "
          f"record+0x{stamp['z_at']:X})")
    print("anchors (x, y, z), native:",
          ", ".join(f"{row['car']}:{tuple(row['native'])}" for row in report["anchors"]))
    print(f"the spoilers' UV faces lie in texels {report['patch']} of a 256 x 200 atlas")
    if args.export or args.sheet:
        if not args.palette:
            raise SystemExit("--export and --sheet need --palette")
    if args.export:
        manifest = export(rom, args.export, args.palette)
        bad = [row["glb"] for row in manifest["spoilers"] + manifest["cars_with_spoiler"]
               if not row["structural_validation_ok"]]
        print(f"wrote {len(manifest['spoilers'])} spoilers and "
              f"{len(manifest['cars_with_spoiler'])} cars with one; "
              f"{len(bad)} structurally invalid")
        if bad:
            return 1
    if args.sheet:
        draw_sheet(rom, args.palette, args.sheet)
        print(f"wrote {args.sheet}")
    if args.garage:
        if not args.work_dir:
            raise SystemExit("--garage needs --work-dir, outside the project tree")
        work = Path(args.work_dir).resolve()
        if PROJECT_ROOT in work.parents or work == PROJECT_ROOT:
            raise SystemExit("the work directory holds ROM copies: keep it outside the project")
        work.mkdir(parents=True, exist_ok=True)
        found = garage_and_race(rom, work)
        report["exp_0024"] = found
        for where in ("garage", "race"):
            tally = found["summary"][where]
            print(f"{where}: {tally['readings']} readings, cars {tally['cars']}; "
                  + ", ".join(f"{a} {tally[a]}" for a in ANSWERS))
        marked = mark_the_patch(rom, work)
        report["exp_0024_mark"] = marked
        seen = marked["with_the_spoiler"]
        print(f"patch marked, with the spoiler: {seen['patch']['pixels']} pixels change, "
              f"box {seen['patch']['box']}; rest marked: {seen['rest']['pixels']}; "
              f"both: {seen['pixels_both_change']}")
        print(f"patch marked, without a spoiler: "
              f"{marked['without_a_spoiler']['patch']['pixels']} pixels change")
    if args.output:
        target = args.output
        if args.garage:
            target.mkdir(parents=True, exist_ok=True)
            target = target / "spoiler_transform.json"
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
