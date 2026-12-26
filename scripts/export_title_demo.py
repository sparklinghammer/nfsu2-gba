r"""The title screen's demo: nine looks of one car, stored as rows of changes.

The map of section 8ds left one stretch that looked like art and that no
tool read: 38 KiB at ``rom:0x73C7E8`` that four car-menu routines point at.
It is not a set of pictures. It is a film: nine **frames**, each the texels
by which one car's 256 x 200 atlas changes from one look to the next, coded
row by row. Left alone at the title screen, the game dresses car 2 with
them, one after another, in a loop. (Model spec section 8du.)

``the code``
    A frame is 200 records, one a row: the row's number, a 16-bit length,
    then that many bytes. A row's bytes are (skip, count, count texels)
    repeated until 256 texels are passed. The routine at ``0x0810BE80``
    draws one row: it walks the records to the one numbered as asked and
    copies each run of texels into the staged atlas at its place.

``the looks``
    Applied in order to the car's atlas as staged, the frames give nine
    looks. Each is held against ``build_car_texture.dress_atlas``, the
    model of the part table: a vinyl, two more, then two front bumpers,
    two rear ones, a side skirt and a last vinyl.

``--title`` (EXP-0026)
    Boots the game, reaches the title and waits. Reads the staged atlas
    each time the game's own offset into the store moves on, and checks
    that what changed is the frame, the whole frame and nothing else.

``--export DIR``
    Writes each frame as a sparse picture, each look as an atlas, and the
    car wearing each look as a GLB.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/export_title_demo.py --rom $gbaRom --static
    $gbaPython -I scripts/export_title_demo.py --rom $gbaRom `
        --export assets/native/title_demo `
        --palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin
    $gbaPython -I scripts/export_title_demo.py --rom $gbaRom --title `
        --work-dir $env:TEMP\nfsu2_exp0026 --output experiments/EXP-0026
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: neither directory is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import build_car_texture as bct  # noqa: E402
import extract_assets as assets  # noqa: E402
import extract_models as models  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256
STORE = 0x73C7E8
WIDTH, ROWS = bct.ATLAS_WIDTH, bct.ATLAS_HEIGHT
RECORD_HEAD = 3                        # a row's number, then a 16-bit length
DEMO_CAR = 2
BASE_LO, BASE_HI = bct.DEFAULT_BASE_LO, bct.DEFAULT_BASE_HI

# The routine that draws one row of the current frame into the staged atlas.
ROW_DRAWER = (0x10BE80, 0x10BF2E,
              "bf6a16f2c8bfc259cb1ae4680e79e67af134e945c09603fda822c52c621f56e2")
# What the game keeps while it plays the film.
OFFSET_AT = 0x03006200                 # where the current frame starts in the store
CAR_AT = 0x030058F8
MODE_AT = 0x030058A0
ATLASES_AT = 0x03006174                # one staged atlas pointer a slot
PLAYER_INDEX = 0x03000068
MENU_WORLD = 13

# The look after each frame, as the part table's choices. Read off the
# frames by comparison with the model; ``looks_against_the_model`` says how
# well each holds.
LOOKS = (
    {"vinyl": 2},
    {"vinyl": 9},
    {"vinyl": 3},
    {"vinyl": 3, "front_bumper": 4},
    {"vinyl": 3, "front_bumper": 2},
    {"vinyl": 3, "front_bumper": 2, "rear_bumper": 2},
    {"vinyl": 3, "front_bumper": 2, "rear_bumper": 1},
    {"vinyl": 3, "front_bumper": 2, "rear_bumper": 1, "side_skirt": 2},
    {"vinyl": 6, "front_bumper": 2, "rear_bumper": 1, "side_skirt": 2},
)
# Two of the film's vinyls are the table's with their first piece -- the one
# on the bonnet -- somewhere else: vinyl choice -> how far it is moved.
MOVED_PIECES = {9: (3, -1), 3: (-18, 2)}

TITLE_FRAMES = 9000
TITLE_STEP = 6
TITLE_PRESS_UNTIL = 1500
TITLE_PRESS_EVERY = 360


def decode_row(data: bytes, width: int = WIDTH) -> dict[int, int]:
    """One row's texels by column: (skip, count, texels) until the row is passed.

    Refused unless the bytes end exactly where the row does: a row that
    stops short, or bytes left over, is not this code.
    """
    if width < 1:
        raise ValueError(f"a row of {width} texels")
    out: dict[int, int] = {}
    at, x = 0, 0
    while True:
        if at >= len(data):
            raise ValueError(f"the row's bytes end at column {x} of {width}")
        x += data[at]
        at += 1
        if x >= width:
            break
        if at >= len(data):
            raise ValueError(f"no count after the skip to column {x}")
        count = data[at]
        at += 1
        if at + count > len(data):
            raise ValueError(f"{count} texels asked for at column {x}, "
                             f"{len(data) - at} bytes left")
        if x + count > width:
            raise ValueError(f"{count} texels at column {x} run past the row")
        for k in range(count):
            out[x + k] = data[at + k]
        at += count
        x += count
        if x >= width:
            break
    if at != len(data):
        raise ValueError(f"{len(data) - at} bytes left after the row")
    return out


def read_frame(rom: bytes, at: int, rows: int = ROWS, width: int = WIDTH) -> dict:
    """One frame from ``at``: ``rows`` records numbered in order, each a row."""
    texels: dict[int, int] = {}
    start = at
    for row in range(rows):
        if at + RECORD_HEAD > len(rom):
            raise ValueError(f"row {row} starts past the image")
        number = rom[at]
        length = struct.unpack_from("<H", rom, at + 1)[0]
        if number != row % 256:
            raise ValueError(f"record at 0x{at:X} is numbered {number}, expected {row}")
        if at + RECORD_HEAD + length > len(rom):
            raise ValueError(f"row {row} runs past the image")
        for x, value in decode_row(rom[at + RECORD_HEAD:at + RECORD_HEAD + length],
                                   width).items():
            texels[row * width + x] = value
        at += RECORD_HEAD + length
    return {"start": start, "end": at, "texels": texels}


def read_frames(rom: bytes, start: int = STORE, rows: int = ROWS,
                width: int = WIDTH) -> list[dict]:
    """Every frame from ``start``, to the first bytes that are not one."""
    frames = []
    at = start
    while True:
        try:
            frame = read_frame(rom, at, rows, width)
        except ValueError:
            break
        frames.append(frame)
        at = frame["end"]
    if not frames:
        raise ValueError(f"no frame at 0x{start:X}")
    return frames


def row_drawer(rom: bytes) -> None:
    start, end, digest = ROW_DRAWER
    if hashlib.sha256(rom[start:end]).hexdigest() != digest:
        raise ValueError("the routine that draws a row is not the one read")


def apply(atlas: bytes, frame: dict) -> bytes:
    """An atlas with a frame's texels written over it."""
    out = bytearray(atlas)
    for at, value in frame["texels"].items():
        if at >= len(out):
            raise ValueError(f"texel {at} is outside an atlas of {len(out)} bytes")
        out[at] = value
    return bytes(out)


def looks_of_the_film(rom: bytes) -> list[bytes]:
    """The demo car's atlas after each frame, from the atlas as staged."""
    atlas = bct.dress_atlas(rom, DEMO_CAR, {}, BASE_LO, BASE_HI)[0]
    out = []
    for frame in read_frames(rom):
        atlas = apply(atlas, frame)
        out.append(atlas)
    return out


@contextlib.contextmanager
def moved_placement(car: int, pair: int, index: int, by: tuple[int, int]):
    """The part model with one placement of one pair moved, for a comparison."""
    original = bct.part_placements

    def shifted(rom: bytes, which_car: int, which_pair: int) -> list[dict]:
        places = original(rom, which_car, which_pair)
        if (which_car, which_pair) == (car, pair):
            if not 0 <= index < len(places):
                raise ValueError(f"pair {pair} has no placement {index}")
            places = [dict(p) for p in places]
            places[index]["x"] += by[0]
            places[index]["y"] += by[1]
        return places

    bct.part_placements = shifted
    try:
        yield
    finally:
        bct.part_placements = original


def looks_against_the_model(rom: bytes) -> list[dict]:
    """Each look of the film held against the part table's model of it."""
    out = []
    for step, (atlas, look) in enumerate(zip(looks_of_the_film(rom), LOOKS)):
        model = bct.dress_atlas(rom, DEMO_CAR, dict(look), BASE_LO, BASE_HI)[0]
        row = {"look": step, "parts": dict(look),
               "texels_unlike_the_model": sum(1 for a, b in zip(atlas, model) if a != b)}
        by = MOVED_PIECES.get(look.get("vinyl"))
        if by is not None:
            pair = bct.part_pair("vinyl", look["vinyl"])
            with moved_placement(DEMO_CAR, pair, 0, by):
                moved = bct.dress_atlas(rom, DEMO_CAR, dict(look), BASE_LO, BASE_HI)[0]
            row["piece_moved_by"] = list(by)
            row["with_the_piece_moved"] = sum(1 for a, b in zip(atlas, moved) if a != b)
        out.append(row)
    return out


def static_report(rom: bytes, with_the_model: bool = True) -> dict:
    row_drawer(rom)
    frames = read_frames(rom)
    report = {
        "rom_sha256": hashlib.sha256(rom).hexdigest(),
        "store": [STORE, frames[-1]["end"]],
        "frames": [{"frame": k, "offset": f["start"] - STORE,
                    "bytes": f["end"] - f["start"], "texels": len(f["texels"])}
                   for k, f in enumerate(frames)],
        "length": frames[-1]["end"] - STORE}
    if with_the_model:
        report["looks"] = looks_against_the_model(rom)
    return report


# --- The running game (EXP-0026) ---------------------------------------------

def wheel_texels(rom: bytes, car: int = DEMO_CAR) -> set[int]:
    """The atlas texels of a car's two wheel squares, which the game redraws.

    The rim routine draws a turned rim into each 40 x 40 placement as the
    wheels turn (section 8df), over whatever a frame wrote there, so those
    texels are left out when a frame is held against the atlas.
    """
    out = set()
    for x0, y0 in bct.rim_placement(rom, car)["wheels"]:
        for y in range(y0, min(y0 + bct.RIM_SIZE, ROWS)):
            for x in range(x0, min(x0 + bct.RIM_SIZE, WIDTH)):
                out.add(y * WIDTH + x)
    return out


def judge_step(before: bytes, after: bytes, frame: dict, wheels: set[int]) -> dict:
    """What changed on the atlas while a frame was drawn, against the frame.

    Both answers leave the wheel squares out, and say how much was there.
    """
    if len(before) != len(after):
        raise ValueError(f"atlases of {len(before)} and {len(after)} bytes")
    changed = {k for k, (a, b) in enumerate(zip(before, after)) if a != b}
    texels = frame["texels"]
    return {
        "texels_of_the_frame": len(texels),
        "of_them_in_a_wheel_square": len(set(texels) & wheels),
        "all_on_the_atlas_after": all(after[at] == value for at, value in texels.items()
                                      if at not in wheels),
        "changed": len(changed),
        "changed_in_a_wheel_square": len(changed & wheels),
        "changed_outside_the_frame": len(changed - set(texels) - wheels)}


def title_demo(rom: bytes, work: Path, frames_to_run: int = TITLE_FRAMES) -> dict:
    """EXP-0026: wait at the title, and hold each frame against the staged atlas."""
    import nfs_runtime as rt

    frames = read_frames(rom)
    starts = [f["start"] - STORE for f in frames] + [frames[-1]["end"] - STORE]
    image = work / "bnfe_title.gba"
    image.write_bytes(rom)

    def word(core, at: int) -> int:
        return struct.unpack("<I", core.read(at, 4))[0]

    steps, seen = [], []
    wheels = wheel_texels(rom)
    try:
        core, _digest = rt.open_core(image, ROM_SHA256)
        last_offset, held = None, None
        in_the_film = False              # the held atlas was read inside the film
        for n in range(0, frames_to_run, TITLE_STEP):
            rt.run_frames(core, TITLE_STEP)
            if n < TITLE_PRESS_UNTIL and n % TITLE_PRESS_EVERY == TITLE_PRESS_EVERY - TITLE_STEP:
                rt.tap(core, "A")
            offset = word(core, OFFSET_AT)
            pointer = word(core, ATLASES_AT + 4 * word(core, PLAYER_INDEX))
            if offset == last_offset or not pointer:
                continue
            atlas = core.read(pointer, WIDTH * ROWS)
            seen.append({"frame": n + TITLE_STEP, "offset": offset,
                         "car": word(core, CAR_AT), "mode": core.read(MODE_AT, 1)[0]})
            if (held is not None and in_the_film and last_offset in starts[:-1]
                    and offset == starts[starts.index(last_offset) + 1]):
                k = starts.index(last_offset)
                steps.append({"frame_of_the_film": k, "seen_at": n + TITLE_STEP,
                              "car": seen[-1]["car"], "mode": seen[-1]["mode"],
                              **judge_step(held, atlas, frames[k], wheels)})
            # an atlas read at an offset the film has just moved to is a
            # state of the film; the first one, read at the boot, is not
            in_the_film = last_offset in starts and offset in starts
            last_offset, held = offset, atlas
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
    finally:
        for left in work.glob("bnfe_title.*"):
            left.unlink(missing_ok=True)
    return {"what_was_written": "nothing: a boot, presses of A up to the title, then none",
            "frames_run": frames_to_run, "offsets_seen": seen, "steps": steps,
            "summary": summarise(steps)}


# --- The script that plays the film (section 8er) -----------------------------
#
# 0x0810C358 interprets a byte script at rom:0x78BE48 with its counter at
# 0x03006204, through a table of 13 handlers at rom:0x10C3B8. A command that
# has not finished returns, and is run again on the next call; one that has
# moves the counter on and the next command runs at once.
SCRIPT = 0x78BE48
SCRIPT_PC_AT = 0x03006204
SCRIPT_CLOCK_AT = 0x030057D8           # what "wait" counts
SCRIPT_MOST = 256
# opcode -> (length, name, what it does)
SCRIPT_COMMANDS = {
    0: (2, "wait", "until the clock at 0x030057D8 has moved on by n since the last mark"),
    1: (3, "turn to", "the heading 0x030061F4 moves by 2 a call towards n (mod 100), "
                      "down when the second byte is 0, up otherwise"),
    2: (2, "heading", "set the heading to n"),
    3: (2, "distance", "set the distance 0x030061F8 to 500 n"),
    4: (2, "zoom to", "move the distance towards 500 n by 500 a call"),
    5: (2, "tilt", "set the tilt 0x0300609C from n"),
    6: (2, "tilt to", "move the tilt towards n's value by 0x800 a call"),
    7: (3, "zoom and tilt to", "both moves at once; done when both are"),
    8: (3, "film", "apply the next frame of the film: for a part of kind 0 or 1 (the "
                   "bumpers) all its rows in one call, otherwise ten rows a call from "
                   "the middle out; the two bytes name the part (kind, choice)"),
    9: (2, "paint", "set the car's paint record (0x030000B4) and redress it (0x0810293C)"),
    10: (2, "tint", "set the window tint (0x03005590) and redress the car (0x0810293C)"),
    11: (1, "end", "the script stops (0x030061D4 = 1)"),
    12: (1, "end", "the script stops (0x030061D4 = 1)"),
}
FILM_ROWS_A_CALL = 10
# Section 8es: what commands 9 and 10 set. The paint word (probe_opponent_dress)
# and the window tint (section 8dj); a paint record's fifteen shades go to
# palette entries 209-223 (build_car_texture.PAINT_TABLE).
PAINT_AT = 0x030000B4
TINT_AT = 0x03005590
PAINT_ENTRIES = (209, 224)
FILM_KINDS_AT_ONCE = (0, 1)            # bumpers: the whole frame in one call


def read_script(rom: bytes, at: int = SCRIPT, most: int = SCRIPT_MOST) -> list[dict]:
    """The script as commands, up to its end; refused on an unknown opcode or no end."""
    out, pc = [], 0
    while pc < most:
        op = rom[at + pc]
        if op not in SCRIPT_COMMANDS:
            raise ValueError(f"opcode {op} at +{pc} is not one of the interpreter's")
        length, name, _what = SCRIPT_COMMANDS[op]
        out.append({"at": pc, "op": op, "name": name,
                    "args": list(rom[at + pc + 1:at + pc + length])})
        if name == "end":
            return out
        pc += length
    raise ValueError(f"no end within {most} bytes")


def script_timing(rom: bytes, work: Path, frames_to_run: int = TITLE_FRAMES) -> dict:
    """EXP-0039: the title left to run, the script's counter and clock read every frame."""
    import nfs_runtime as rt

    image = work / "bnfe_script.gba"
    image.write_bytes(rom)
    changes, last = [], None
    try:
        core, _digest = rt.open_core(image, ROM_SHA256)
        for n in range(frames_to_run):
            rt.run_frames(core, 1)
            if n < TITLE_PRESS_UNTIL and n % TITLE_PRESS_EVERY == TITLE_PRESS_EVERY - 1:
                rt.tap(core, "A")
            pc = struct.unpack("<i", core.read(SCRIPT_PC_AT, 4))[0]
            if pc != last:
                body = bytes(core.read(0x05000000 + 2 * PAINT_ENTRIES[0],
                                       2 * (PAINT_ENTRIES[1] - PAINT_ENTRIES[0])))
                changes.append({"frame": n + 1, "pc": pc,
                                "clock": struct.unpack("<i", core.read(SCRIPT_CLOCK_AT, 4))[0],
                                "offset": struct.unpack("<I", core.read(OFFSET_AT, 4))[0],
                                "paint": struct.unpack("<i", core.read(PAINT_AT, 4))[0],
                                "tint": struct.unpack("<i", core.read(TINT_AT, 4))[0],
                                "body_shades": list(struct.unpack(f"<{len(body) // 2}H", body))})
                last = pc
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
    finally:
        for left in work.glob("bnfe_script.*"):
            left.unlink(missing_ok=True)
    return {"what_was_written": "nothing: a boot, presses of A up to the title, then none",
            "frames_run": frames_to_run, "pc_changes": changes}


def summarise(steps: list[dict]) -> dict:
    return {
        "steps_read": len(steps),
        "frames_of_the_film_seen": sorted({s["frame_of_the_film"] for s in steps}),
        "every_texel_of_the_frame_on_the_atlas": sum(
            1 for s in steps if s["all_on_the_atlas_after"]),
        "nothing_changed_outside_the_frame": sum(
            1 for s in steps if not s["changed_outside_the_frame"]),
        "on_the_demo_car": sum(1 for s in steps if s["car"] == DEMO_CAR),
        "in_the_menus_world": sum(1 for s in steps if s["mode"] == MENU_WORLD)}


# --- The export ----------------------------------------------------------------

def export(rom: bytes, out_dir: Path, palette_path: Path) -> dict:
    """Nine frames, nine looks, and the car wearing each look as a GLB."""
    from extract_textures import load_palette
    from gba3dkit.glb import write_glb
    from gba3dkit.glb_validate import validate_glb
    from gba3dkit.ir import Material, Mesh, Node, Primitive, SceneAsset, Texture
    from gba3dkit.png import write_rgba_png

    palette = load_palette(palette_path)
    frames = read_frames(rom)
    looks = looks_of_the_film(rom)
    held = looks_against_the_model(rom)
    car = models.read_cars(rom)[DEMO_CAR]
    built = models.build_object(rom, models.read_objects(rom)[car["object_hi"]], flip=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for k, (frame, look) in enumerate(zip(frames, looks)):
        sparse = bytearray(WIDTH * ROWS * 4)
        for at, value in frame["texels"].items():
            sparse[at * 4:at * 4 + 4] = bytes(palette[value][:3]) + b"\xff"
        write_rgba_png(str(out_dir / f"frame{k}.png"), WIDTH, ROWS, bytes(sparse))
        rgba = b"".join(bytes(palette[value]) for value in look)
        write_rgba_png(str(out_dir / f"look{k}.png"), WIDTH, ROWS, rgba)
        name = f"car{DEMO_CAR:02d}_look{k}"
        scene = SceneAsset(
            name=name,
            textures=[Texture(name=f"nfsu2_title_demo_look{k}", width=WIDTH, height=ROWS,
                              rgba=rgba, extras={"frames_applied": k + 1})],
            materials=[Material(name="nfsu2_car", base_color_texture=0,
                                double_sided=False, unlit=True)],
            meshes=[Mesh(name=name, primitives=[Primitive(
                positions=built["positions"], indices=built["triangles"],
                texcoords0=built["uvs"], material=0)])],
            nodes=[Node(name=name, mesh=0)], roots=[0],
            extras={"source_rom_sha256": hashlib.sha256(rom).hexdigest(),
                    "car": DEMO_CAR, "object": car["object_hi"], "look": k,
                    "parts": dict(LOOKS[k]),
                    "texels_unlike_the_part_model": held[k]["texels_unlike_the_model"]})
        scene.validate()
        path = out_dir / f"{name}.glb"
        write_glb(path, scene)
        check = validate_glb(path.read_bytes())
        rows.append({"look": k, "frame": f"frame{k}.png", "atlas": f"look{k}.png",
                     "glb": path.name, "structural_validation_ok": check.valid,
                     "structural_errors": check.errors,
                     "frame_offset": frame["start"] - STORE,
                     "frame_texels": len(frame["texels"]), **held[k]})
    manifest = {
        "rom_sha256": hashlib.sha256(rom).hexdigest(),
        "what": "the title screen's demo: nine frames of changes to car 2's atlas, "
                "the atlas after each, and the car wearing it",
        "geometry_and_texels": "read from the cartridge; the frames are applied to the "
                               "atlas as the part model stages it, stock rim drawn",
        "colours": "the race palette of one capture, as the other car exports: a "
                   "presentation -- the demo plays in the menus' own palette",
        "looks": rows}
    (out_dir / "title_demo_manifest.json").write_text(
        json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--static", action="store_true",
                        help="read the cartridge only and print the summary")
    parser.add_argument("--export", type=Path, help="write frames, looks and GLB here")
    parser.add_argument("--palette", type=Path, help="512-byte BGR555 palette")
    parser.add_argument("--title", action="store_true",
                        help="EXP-0026: wait at the title and hold each frame against "
                             "the staged atlas")
    parser.add_argument("--script-timing", action="store_true",
                        help="EXP-0039: the script's counter and clock read every frame "
                             "of the title (section 8er)")
    parser.add_argument("--work-dir")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    report = static_report(rom)
    print(f"store 0x{report['store'][0]:X}-0x{report['store'][1]:X}, "
          f"{len(report['frames'])} frames, {report['length']} bytes")
    for frame, look in zip(report["frames"], report["looks"]):
        moved = look.get("with_the_piece_moved")
        print(f"  frame {frame['frame']} at +0x{frame['offset']:04X}: {frame['texels']:5d} "
              f"texels -> {look['parts']}; unlike the model on "
              f"{look['texels_unlike_the_model']}"
              + (f" ({moved} with the piece moved)" if moved is not None else ""))
    if args.export:
        if not args.palette:
            raise SystemExit("--export needs --palette")
        manifest = export(rom, args.export, args.palette)
        bad = [row["glb"] for row in manifest["looks"] if not row["structural_validation_ok"]]
        print(f"wrote {len(manifest['looks'])} frames, looks and GLB; "
              f"{len(bad)} structurally invalid")
        if bad:
            return 1
    if args.title:
        if not args.work_dir:
            raise SystemExit("--title needs --work-dir, outside the project tree")
        work = Path(args.work_dir).resolve()
        if PROJECT_ROOT in work.parents or work == PROJECT_ROOT:
            raise SystemExit("the work directory holds ROM copies: keep it outside the project")
        work.mkdir(parents=True, exist_ok=True)
        found = title_demo(rom, work)
        report["exp_0026"] = found
        print("title:", ", ".join(f"{k} {v}" for k, v in found["summary"].items()))
    report["script"] = read_script(rom)
    print(f"script at 0x{SCRIPT:X}: {len(report['script'])} commands, "
          f"{sum(1 for c in report['script'] if c['name'] == 'film')} of them film")
    if args.script_timing:
        if not args.work_dir:
            raise SystemExit("--script-timing needs --work-dir, outside the project tree")
        work = Path(args.work_dir).resolve()
        if PROJECT_ROOT in work.parents or work == PROJECT_ROOT:
            raise SystemExit("the work directory holds ROM copies: keep it outside the project")
        work.mkdir(parents=True, exist_ok=True)
        report["exp_0039"] = script_timing(rom, work)
        print(f"script counter changed {len(report['exp_0039']['pc_changes'])} times")
    if args.output:
        target = args.output
        if args.title:
            target.mkdir(parents=True, exist_ok=True)
            target = target / "title_demo.json"
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8",
                          newline="\n")
        print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
