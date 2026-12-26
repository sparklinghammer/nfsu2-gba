r"""EXP-0003: tie each car mesh to the texture atlas the engine pairs it with.

The cartridge holds 18 car atlases (``build_car_texture.CAR_STREAMS``) and 18
car-shaped meshes, each stored as a hi/lo LOD pair. Nothing in the cartridge
points from one to the other: a search for the stream addresses as 32-bit
pointers, and for any array whose consecutive differences are the stream
spacing, both come back empty, so the pairing has to be observed at run time.

Three observations do it, and all are **positive** signals:

``timeline``
    Run the scripted walk into the attract race and sample EWRAM every N
    frames, asking which cartridge atlas is staged.

``garage``
    Drive to the garage's car-purchase screen, which renders one car at a time
    and names it on screen, and step through the list. Each step gives a
    screenshot carrying the car's name and the identity of the staged atlas.

``frame``
    Save an mGBA savestate at a scene and read the palette out of it. The
    libretro memory map exposes only EWRAM and IWRAM, so palette RAM and VRAM
    are reached through the savestate; their offsets are not assumed but
    PROVEN, by rebuilding the frame the core displayed from them and requiring
    an exact match on every pixel the saved page still holds. That palette is
    what turns stored bytes into the colours the player sees, and it is how the
    region at 0x37A93C was finally identified.

``backdrop``
    Measure where every backdrop texel lands on screen. Three patched runs
    replace the whole image with marker images -- column modulo 128, column
    divided by 128, then texel-within-column -- drawn from palette entries
    whose colour nothing else in the scene palette shares, so each displayed
    pixel names the stored byte it read. The result is a (u, v) for every
    pixel that reads the backdrop, which the same command then fits.

``objects``
    Zero one object's vertices in a patched copy and re-run to the same frame.
    Every object collapses onto the origin, so the one being drawn makes the
    frame change and every other leaves it byte-identical. That names the mesh
    on screen while the other two name its atlas.

Identifying a staged atlas is ramp-invariant. The engine rewrites every stored
value through two palette ramps whose bases vary with the car's paint, so the
staged bytes are a *relabelling* of the stored block. A relabelling preserves
which neighbouring texels share a value, so the match is made on that equality
pattern, as a plain substring search over RAM. It needs no knowledge of the
bases, and it finds the staging address rather than assuming one: the race
stages the atlas at 0x0201B000 and the garage at 0x02019720.

Write policy, as in EXP-0002: the source ROM is opened read-only, the patched
copies are written to a work directory that must sit OUTSIDE the project tree,
and only screenshots and JSON land in the project.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/probe_car_atlas_map.py timeline `
        --rom "baserom.gba" `
        --output experiments/EXP-0003 --frames 7200 --interval 600

    $gbaPython -I scripts/probe_car_atlas_map.py garage `
        --rom "baserom.gba" `
        --output experiments/EXP-0003 --steps 6

    $gbaPython -I scripts/probe_car_atlas_map.py objects `
        --rom "baserom.gba" `
        --work-dir $env:TEMP\nfsu2_exp0003 --output experiments/EXP-0003 `
        --scene garage --step 0 --objects 0-27,68-75
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# python -I implies -P: the script's own directory is not on sys.path.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import build_car_texture as car_texture  # noqa: E402
import extract_models as models  # noqa: E402
import nfs_lzss  # noqa: E402
import nfs_runtime  # noqa: E402
from gba3dkit.png import write_rgba_png  # noqa: E402

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

# Same scripted walk as EXP-0001 and EXP-0002, so all three are comparable.
# It skips the logos and the legal screen and lands in the attract race.
SCRIPT = [
    ("boot", None, 240),
    ("post_boot", "START", 180),
    ("menu_a1", "A", 150),
    ("menu_a2", "A", 150),
    ("menu_a3", "A", 180),
    ("menu_a4", "A", 240),
    ("menu_a5", "A", 300),
    ("gameplay_settle", None, 600),
]

# From the attract race to the garage's car-purchase screen: START leaves the
# demo for the title, START again starts a new profile, then the name entry is
# filled with one character and confirmed on the tick at the bottom right.
# Each step is (key, idle frames, hold frames); None means idle only.
GARAGE_WALK = [
    ("START", 300, 20),
    (None, 180, 0),
    ("START", 300, 20),
    (None, 600, 0),
    ("A", 60, 10),
    ("DOWN", 20, 10),
    ("DOWN", 20, 10),
    ("DOWN", 20, 10),
    ("DOWN", 20, 10),
    ("RIGHT", 20, 10),
    ("RIGHT", 20, 10),
    ("RIGHT", 20, 10),
    ("RIGHT", 20, 10),
    ("RIGHT", 20, 10),
    ("A", 300, 20),
    (None, 120, 0),
]
# One RIGHT moves to the next car offered in the garage.
GARAGE_NEXT = ("RIGHT", 120, 10)

# From the car-purchase screen to the screen the game labels VINYLS. The first
# three buy the car (the confirm box starts on NO, so RIGHT picks YES), then
# MAIN MENU -> GARAGE, UPGRADE, VISUAL, and VISUAL's fourth entry. Each step is
# (key, idle frames, hold frames).
VINYL_WALK = [
    ("A", 150, 10), ("RIGHT", 150, 10), ("A", 150, 10),       # buy this car
    ("DOWN", 150, 10), ("DOWN", 150, 10), ("DOWN", 150, 10),  # MAIN MENU -> GARAGE
    ("A", 150, 10), ("A", 150, 10), ("A", 150, 10),           # GARAGE, UPGRADE, VISUAL
    ("DOWN", 150, 10), ("DOWN", 150, 10), ("DOWN", 150, 10),  # VISUAL -> VINYLS
    ("A", 150, 10),
]
VINYL_NEXT = ("RIGHT", 150, 10)

# The same walk, stopping at VISUAL's THIRD entry instead of its fourth. The
# screen renders it PAINTS; it rewrites the car's colour ramp.
PAINT_WALK = VINYL_WALK[:9] + [("DOWN", 150, 10), ("DOWN", 150, 10), ("A", 150, 10)]

# VISUAL's FIRST entry is AERODYNAMICS, whose own menu lists the six part kinds
# in this order. Each is previewed on the car, so the object-collapse test can
# say which mesh a part is.
AERO_PARTS = ["FRONT_BUMPER", "REAR_BUMPER", "SIDE_SKIRT", "SPOILER",
              "HOOD_SCOOP", "ROOF_SCOOP"]

EWRAM_BASE = 0x02000000
EWRAM_SIZE = 0x40000
IWRAM_SIZE = 0x8000
# Sizes of the GBA regions an mGBA savestate carries, used to walk BACK from the
# EWRAM block -- which is located by searching for bytes read through the libretro
# map -- to palette RAM. Every offset derived this way is checked against the
# displayed frame before it is used.
SIZE_VRAM, SIZE_OAM, SIZE_PRAM = 0x18000, 0x400, 0x400
SCREEN_W, SCREEN_H = 240, 160
ATLAS_BYTES = car_texture.ATLAS_BYTES
# A window taken from the middle of the atlas, away from the empty margins,
# long enough that a false substring match is not credible.
PROBE_AT = 20000
PROBE_LEN = 2048


def cartridge_blocks(rom: bytes) -> list[bytes]:
    """The 18 atlases as stored, before the palette ramps are applied."""
    out = []
    for off in car_texture.CAR_STREAMS:
        payload, _ = nfs_lzss.decode(rom, off)
        out.append(payload[car_texture.ATLAS_SKIP:car_texture.ATLAS_SKIP + ATLAS_BYTES])
    return out


def eq_pattern(buf: bytes, off: int = 0, length: int | None = None) -> bytes:
    """Which neighbouring bytes are equal, as a 0/1 string. Relabel-invariant."""
    n = len(buf) - off if length is None else length
    return bytes(1 if buf[off + i] == buf[off + i + 1] else 0 for i in range(n - 1))


def locate_atlases(blocks: list[bytes], ram: bytes, base: int = EWRAM_BASE) -> list[dict]:
    """Every cartridge atlas staged in this RAM image, with its address."""
    pattern = eq_pattern(ram)
    found = []
    for index, block in enumerate(blocks):
        probe = eq_pattern(block, PROBE_AT, PROBE_LEN)
        pos = pattern.find(probe)
        while pos >= 0:
            found.append({
                "index": index,
                "stream_offset_hex": f"0x{car_texture.CAR_STREAMS[index]:07X}",
                "staged_at_hex": f"0x{base + pos - PROBE_AT:08X}",
            })
            pos = pattern.find(probe, pos + 1)
    return found


def staged_atlases(core, blocks: list[bytes]) -> list[dict]:
    ram = nfs_runtime.try_read(core, EWRAM_BASE, EWRAM_SIZE)
    if not ram:
        return []
    return locate_atlases(blocks, ram)


def walk_script(core, shots: Path | None, prefix: str) -> None:
    for label, key, idle in SCRIPT:
        if key:
            nfs_runtime.tap(core, key)
        nfs_runtime.run_frames(core, idle)
        if shots is not None:
            core.screenshot(str(shots / f"{prefix}_{label}.png"))


def walk_to_garage(core, steps: int = 0) -> None:
    """From the scripted walk's end to the garage, then `steps` cars along."""
    for key, idle, hold in GARAGE_WALK:
        if key:
            nfs_runtime.tap(core, key, hold=hold)
        nfs_runtime.run_frames(core, idle)
    key, idle, hold = GARAGE_NEXT
    for _ in range(steps):
        nfs_runtime.tap(core, key, hold=hold)
        nfs_runtime.run_frames(core, idle)


def walk_to_aero(core, part: int = 0, steps: int = 0) -> None:
    """From the purchase screen to AERODYNAMICS > `part`, `steps` designs in."""
    for key, idle, hold in VINYL_WALK[:9]:
        nfs_runtime.tap(core, key, hold=hold)
        nfs_runtime.run_frames(core, idle)
    nfs_runtime.tap(core, "A", hold=10)          # AERODYNAMICS
    nfs_runtime.run_frames(core, 150)
    for _ in range(part):
        nfs_runtime.tap(core, "DOWN", hold=10)
        nfs_runtime.run_frames(core, 150)
    nfs_runtime.tap(core, "A", hold=10)
    nfs_runtime.run_frames(core, 150)
    for _ in range(steps):
        nfs_runtime.tap(core, "RIGHT", hold=10)
        nfs_runtime.run_frames(core, 150)


def walk_to_paints(core, steps: int = 0) -> None:
    """From the garage's purchase screen to PAINTS, `steps` colours in."""
    for key, idle, hold in PAINT_WALK:
        nfs_runtime.tap(core, key, hold=hold)
        nfs_runtime.run_frames(core, idle)
    key, idle, hold = VINYL_NEXT
    for _ in range(steps):
        nfs_runtime.tap(core, key, hold=hold)
        nfs_runtime.run_frames(core, idle)


def cmd_paints(args) -> int:
    """Capture the palette on PAINTS and match it to the cartridge table."""
    digest = nfs_runtime.verify_rom(args.rom, ROM_SHA256)
    work = resolve_work_dir(args.work_dir)
    rom = Path(args.rom).read_bytes()
    out_dir = Path(args.output)
    shots = out_dir / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    table = car_texture.PAINT_TABLE
    ramps = car_texture.paint_ramps(rom)
    first = table["first_shade_entry"]
    last = first + table["shades"]

    core, _ = nfs_runtime.open_core(args.rom, ROM_SHA256, args.core)
    walk_script(core, None, "paints")
    walk_to_garage(core, 0)
    walk_to_paints(core, args.step)
    png = shots / f"paints_step{args.step:02d}.png"
    core.screenshot(str(png))
    state = work / "paints.state"
    core.save(str(state))
    shown = shown_frame(core)
    ram = nfs_runtime.try_read(core, EWRAM_BASE, EWRAM_SIZE)
    core.lib.retro_unload_game()
    core.lib.retro_deinit()
    blob = state.read_bytes()
    regions = locate_state_regions(blob, ram)
    proof = rebuild_frame(blob, regions, shown)
    palette = [struct.unpack_from("<H", blob, regions["pram"] + 2 * i)[0] for i in range(256)]
    state.unlink(missing_ok=True)

    live = palette[first:last]
    match = next((p["index"] for p in ramps if p["shades"] == live), None)
    try:
        import extract_strings
        names = extract_strings.paint_names(rom)
    except BaseException as exc:
        print(f"  paint names unavailable ({type(exc).__name__}: {exc})")
        names = []
    name = names[match] if match is not None and match < len(names) else None
    report = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "screen": "VISUAL > PAINTS",
        "colour_steps_past_the_first": args.step,
        "savestate_layout_proof": proof,
        "screenshot": png.name,
        "palette_entries_read": [first, last - 1],
        "live_ramp_bgr555": [f"0x{v:04X}" for v in live],
        "matches_table_record": match,
        "name": name,
        "name_key": None if match is None else table["name_key"].format(n=match + 1),
        "matches_record_hex": None if match is None
        else f"0x{table['start'] + match * table['record_size']:07X}",
        "base_hi_ramp_192_207_bgr555": [f"0x{palette[i]:04X}" for i in range(192, 208)],
        "palette_bgr555": [f"0x{c:04X}" for c in palette],
        "limit": "one scripted path; the table is read as 42 descending ramps and the name "
                 "pool is not tied to it.",
    }
    path = out_dir / f"paints_step{args.step:02d}.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"  savestate layout {'EXACT' if proof['exact'] else 'PARTIAL'}; "
          f"palette {first}-{last - 1} "
          + (f"matches paint record {match} at "
             f"0x{table['start'] + match * table['record_size']:07X}"
             + (f" ({name})" if name else "")
             if match is not None else "matches NO record in the table"))
    print("wrote", path)
    return 0


def walk_to_vinyls(core, steps: int = 0) -> None:
    """From the garage's purchase screen to the VINYLS screen, `steps` designs in."""
    for key, idle, hold in VINYL_WALK:
        nfs_runtime.tap(core, key, hold=hold)
        nfs_runtime.run_frames(core, idle)
    key, idle, hold = VINYL_NEXT
    for _ in range(steps):
        nfs_runtime.tap(core, key, hold=hold)
        nfs_runtime.run_frames(core, idle)


def cmd_vinyls(args) -> int:
    """Reach the screen the game calls VINYLS and name the assets staged there.

    The vinyls are recognised in RAM the same way the car atlases are: by the
    equality pattern of neighbouring texels, which survives the palette ramp
    the engine applies, so no assumption about bases or staging address is
    needed.
    """
    digest = nfs_runtime.verify_rom(args.rom, ROM_SHA256)
    work = resolve_work_dir(args.work_dir)
    rom = Path(args.rom).read_bytes()
    out_dir = Path(args.output)
    shots = out_dir / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)

    decals = car_texture.decal_assets(rom)
    blocks = []
    for entry in decals:
        payload, _ = nfs_lzss.decode(rom, entry["offset"])
        body = payload[:entry["width"] * (entry["height"] - 1)]
        blocks.append((entry, body))
    print(f"{len(blocks)} vinyls in the cartridge to look for")

    core, _ = nfs_runtime.open_core(args.rom, ROM_SHA256, args.core)
    walk_script(core, None, "vinyls")
    walk_to_garage(core, 0)
    walk_to_vinyls(core, args.step)
    png = shots / f"vinyls_step{args.step:02d}.png"
    core.screenshot(str(png))
    state = work / "vinyls.state"
    core.save(str(state))
    shown = shown_frame(core)
    ram = nfs_runtime.try_read(core, EWRAM_BASE, EWRAM_SIZE)
    core.lib.retro_unload_game()
    core.lib.retro_deinit()
    if not ram:
        raise SystemExit("the core does not expose EWRAM")
    blob = state.read_bytes()
    regions = locate_state_regions(blob, ram)
    proof = rebuild_frame(blob, regions, shown)
    palette = [struct.unpack_from("<H", blob, regions["pram"] + 2 * i)[0] for i in range(256)]
    state.unlink(missing_ok=True)

    pattern = eq_pattern(ram)
    staged = []
    for entry, body in blocks:
        if len(body) < PROBE_LEN + 64:
            continue
        at = min(PROBE_AT, len(body) - PROBE_LEN - 1)
        pos = pattern.find(eq_pattern(body, at, PROBE_LEN))
        if pos >= 0:
            staged.append({"asset_id": entry["id"],
                           "offset_hex": f"0x{entry['offset']:07X}",
                           "width": entry["width"], "height": entry["height"],
                           "ramp_base_hex": f"0x{entry['ramp_base']:02X}",
                           "staged_at_hex": f"0x{EWRAM_BASE + pos - at:08X}"})
    (out_dir / f"palette_vinyls{args.step:02d}.bin").write_bytes(
        b"".join(struct.pack("<H", c) for c in palette))
    report = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "screen": "VISUAL > VINYLS",
        "design_steps_past_the_first": args.step,
        "savestate_layout_proof": proof,
        "screenshot": png.name,
        "vinyls_in_the_cartridge": len(blocks),
        "staged_now": staged,
        "palette_bgr555": [f"0x{c:04X}" for c in palette],
        "limit": "a vinyl the engine has not staged at this moment is simply absent; "
                 "this names what is in RAM on one screen.",
    }
    path = out_dir / f"vinyls_step{args.step:02d}.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"  savestate layout {'EXACT' if proof['exact'] else 'PARTIAL'}; "
          f"{len(staged)} vinyl(s) staged in EWRAM")
    for v in staged:
        print(f"    asset {v['asset_id']} {v['offset_hex']} "
              f"{v['width']}x{v['height']} ramp {v['ramp_base_hex']} at {v['staged_at_hex']}")
    print("wrote", path)
    return 0


def parse_ranges(specs: list[str]) -> list[dict]:
    """START:END:FILL triples in hex, as used to overwrite a field and look."""
    out = []
    for spec in specs:
        parts = spec.split(":")
        if len(parts) != 3:
            raise SystemExit(f"--range wants START:END:FILL in hex, got {spec!r}")
        start, end, fill = (int(p, 16) for p in parts)
        if start >= end or not 0 <= fill <= 0xFF:
            raise SystemExit(f"--range invalid: {spec!r}")
        out.append({"start": start, "end": end, "fill": fill})
    return out


def parse_checkers(specs: list[str]) -> list[dict]:
    """BASE:WIDTH:HEIGHT:CELL:A:B in hex: a checkerboard over one texture page.

    A fill says whether a page is read; a checkerboard says *how* it is read.
    The cells arrive on the surface at the size and the orientation the mapping
    gives them, so one frame shows the texel scale, which way each axis runs and
    how many times the page repeats across a polygon -- none of which a constant
    fill can show. This is the ruler of the marker-image method, cut coarse
    enough to be countable by eye.
    """
    out = []
    for spec in specs:
        parts = spec.split(":")
        if len(parts) != 6:
            raise SystemExit(
                f"--checker wants BASE:WIDTH:HEIGHT:CELL:A:B in hex, got {spec!r}")
        base, width, height, cell, a, b = (int(p, 16) for p in parts)
        if width <= 0 or height <= 0 or cell <= 0:
            raise SystemExit(f"--checker invalid: {spec!r}")
        if not (0 <= a <= 0xFF and 0 <= b <= 0xFF):
            raise SystemExit(f"--checker colours must be bytes: {spec!r}")
        data = bytearray(width * height)
        for row in range(height):
            for col in range(width):
                data[row * width + col] = a if ((col // cell) + (row // cell)) % 2 else b
        out.append({"start": base, "data": bytes(data)})
    return out


def parse_stripes(specs: list[str]) -> list[dict]:
    """BASE:WIDTH:HEIGHT:PERIOD:AXIS:MARK:GROUND in hex: ruled lines on a page.

    AXIS 0 rules the columns, AXIS 1 the rules the rows. Counting the lines that
    cross one polygon gives the number of texels the polygon spans along that
    axis, which is what settles how many texels a texture coordinate counts.
    """
    out = []
    for spec in specs:
        parts = spec.split(":")
        if len(parts) != 7:
            raise SystemExit(
                f"--stripes wants BASE:WIDTH:HEIGHT:PERIOD:AXIS:MARK:GROUND in hex, "
                f"got {spec!r}")
        base, width, height, period, axis, mark, ground = (int(p, 16) for p in parts)
        if width <= 0 or height <= 0 or period <= 0 or axis not in (0, 1):
            raise SystemExit(f"--stripes invalid: {spec!r}")
        if not (0 <= mark <= 0xFF and 0 <= ground <= 0xFF):
            raise SystemExit(f"--stripes colours must be bytes: {spec!r}")
        data = bytearray(bytes([ground]) * (width * height))
        for row in range(height):
            for col in range(width):
                k = col if axis == 0 else row
                if k % period == 0:
                    data[row * width + col] = mark
        out.append({"start": base, "data": bytes(data)})
    return out


def parse_bitplanes(specs: list[str]) -> list[dict]:
    """BASE:WIDTH:HEIGHT:ORDER:AXIS:BIT in hex, then MARK:GROUND: one bit of a ramp.

    A checkerboard measures a rate by how many cells a surface crosses, and
    that count stops rising once a cell is near one screen pixel -- below about
    three pixels per cell it reads low and keeps reading lower. A ramp has no
    such floor, because it is read at a POINT: the colour of one pixel names
    the texel that pixel sampled, and nothing about its neighbours matters.

    A full ramp would need as many distinguishable colours as the page has
    texels. This writes the ramp one **bit plane** at a time instead, so two
    colours are enough and each run contributes one bit of the coordinate at
    every pixel. Seven runs name the texel exactly on a 128-texel page. The
    cost is runs; the gain is that the aliasing which defeats a counted ruler
    cannot touch a value read at a point.

    ORDER 0 stores the page row by row, as a floor page is stored; ORDER 1
    stores it column by column, as a WALL page is -- see the texture spec
    section 3f. Getting this wrong transposes the ramp, so the field that
    drives one direction appears to drive the other.

    AXIS 0 numbers the columns, AXIS 1 the rows.
    """
    out = []
    for spec in specs:
        parts = spec.split(":")
        if len(parts) != 8:
            raise SystemExit(
                f"--bitplane wants BASE:WIDTH:HEIGHT:ORDER:AXIS:BIT:MARK:GROUND in "
                f"hex, got {spec!r}")
        base, width, height, order, axis, bit, mark, ground = (int(q, 16) for q in parts)
        if width <= 0 or height <= 0 or order not in (0, 1) or axis not in (0, 1):
            raise SystemExit(f"--bitplane invalid: {spec!r}")
        if bit > 15 or not (0 <= mark <= 0xFF and 0 <= ground <= 0xFF):
            raise SystemExit(f"--bitplane bit must be under 16 and colours bytes: {spec!r}")
        data = bytearray(width * height)
        for row in range(height):
            for col in range(width):
                k = col if axis == 0 else row
                at = row * width + col if order == 0 else col * height + row
                data[at] = mark if (k >> bit) & 1 else ground
        out.append({"start": base, "data": bytes(data)})
    return out


def parse_fields(specs: list[str]) -> list[dict]:
    """BASE:STRIDE:COUNT:OFFSET:LENGTH:FILL in hex: one field of every record.

    A range answers "does this block matter"; a strided field answers "does
    this *column* matter", which is the question a record layout poses. Zeroing
    one offset in all 1519 records of a vertex array and photographing the same
    frame says whether the renderer reads those bytes at all.
    """
    out = []
    for spec in specs:
        parts = spec.split(":")
        if len(parts) != 6:
            raise SystemExit(
                f"--field wants BASE:STRIDE:COUNT:OFFSET:LENGTH:FILL in hex, got {spec!r}")
        base, stride, count, offset, length, fill = (int(p, 16) for p in parts)
        if stride <= 0 or count <= 0 or length <= 0 or offset + length > stride:
            raise SystemExit(f"--field invalid: {spec!r}")
        if not 0 <= fill <= 0xFF:
            raise SystemExit(f"--field fill must be a byte: {spec!r}")
        for k in range(count):
            start = base + k * stride + offset
            out.append({"start": start, "end": start + length, "fill": fill})
    return out


def parse_objects(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def resolve_work_dir(path) -> Path:
    """A scratch directory, which must sit outside the project tree."""
    work = Path(path).resolve()
    try:
        work.relative_to(PROJECT_ROOT.resolve())
    except ValueError:
        work.mkdir(parents=True, exist_ok=True)
        return work
    raise SystemExit(f"--work-dir must be outside the project tree; {work} is inside {PROJECT_ROOT}")


def locate_state_regions(blob: bytes, ewram: bytes) -> dict:
    """Where palette RAM and VRAM sit in an mGBA savestate, found not assumed.

    EWRAM is located by searching the blob for bytes read through the libretro
    memory map; the other regions follow it backwards in the order mGBA
    serialises them. The result is a hypothesis, which ``rebuild_frame`` checks.
    """
    pos = blob.find(ewram[:4096])
    if pos < 0:
        raise SystemExit("EWRAM not found in the savestate; the layout has changed")
    vram = pos - IWRAM_SIZE - SIZE_VRAM
    return {"ewram": pos, "iwram": pos - IWRAM_SIZE, "vram": vram,
            "oam": vram - SIZE_OAM, "pram": vram - SIZE_OAM - SIZE_PRAM}


def shown_frame(core) -> list[int]:
    """The frame the core actually displayed, as RGB565 halfwords."""
    data, w, h, pitch, fmt = core.video
    if fmt != 2:
        raise SystemExit(f"expected the core's RGB565 output, got pixel format {fmt}")
    return [struct.unpack_from("<H", data, y * pitch + x * 2)[0]
            for y in range(h) for x in range(w)]


def palette_565(blob: bytes, pram: int) -> list[int]:
    """The 256 background palette entries, converted the way the core converts."""
    out = []
    for i in range(256):
        c = struct.unpack_from("<H", blob, pram + 2 * i)[0]
        # BGR555 -> RGB565: red and blue keep five bits, green gains one.
        out.append(((c & 31) << 11) | ((((c >> 5) & 31) * 2) << 5) | ((c >> 10) & 31))
    return out


def rebuild_frame(blob: bytes, regions: dict, shown: list[int]) -> dict:
    """Score the located regions by rebuilding the displayed frame from them.

    Only the scanlines the saved page still agrees with are scored: mGBA saves
    after the frame the core displayed, by which time the engine has begun
    drawing the next one into that page, so the viewport legitimately differs.
    Which scanlines those are is decided relabel-invariantly; the colours must
    then match exactly, so a palette one entry off scores far below 100%.
    """
    pal = palette_565(blob, regions["pram"])
    fb = blob[regions["vram"]:regions["vram"] + SCREEN_W * SCREEN_H]
    stable, hits, total = [], 0, 0
    for y in range(SCREEN_H):
        base = y * SCREEN_W
        a = bytes(1 if shown[base + i] == shown[base + i + 1] else 0 for i in range(SCREEN_W - 1))
        b = bytes(1 if fb[base + i] == fb[base + i + 1] else 0 for i in range(SCREEN_W - 1))
        if a != b:
            continue
        stable.append(y)
        for x in range(SCREEN_W):
            total += 1
            hits += pal[fb[base + x]] == shown[base + x]
    return {"scanlines_scored": len(stable), "pixels_scored": total,
            "pixels_rebuilt": hits, "exact": total > 0 and hits == total}


def cmd_frame(args) -> int:
    """Capture a scene's palette and framebuffer, proving the savestate layout."""
    digest = nfs_runtime.verify_rom(args.rom, ROM_SHA256)
    work = resolve_work_dir(args.work_dir)
    out_dir = Path(args.output)
    shots = out_dir / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    scene = f"{args.scene}{args.step if args.scene == 'garage' else args.at}"

    core, _ = nfs_runtime.open_core(args.rom, ROM_SHA256, args.core)
    walk_script(core, None, "frame")
    if args.scene == "garage":
        walk_to_garage(core, args.step)
    elif args.at:
        nfs_runtime.run_frames(core, args.at)
    png = shots / f"frame_{scene}.png"
    core.screenshot(str(png))
    state = work / "frame.state"
    core.save(str(state))
    shown = shown_frame(core)
    ewram = nfs_runtime.try_read(core, EWRAM_BASE, EWRAM_SIZE)
    core.lib.retro_unload_game()
    core.lib.retro_deinit()
    if not ewram:
        raise SystemExit("the core does not expose EWRAM; the savestate cannot be anchored")

    blob = state.read_bytes()
    regions = locate_state_regions(blob, ewram)
    proof = rebuild_frame(blob, regions, shown)
    palette = [struct.unpack_from("<H", blob, regions["pram"] + 2 * i)[0] for i in range(256)]
    indices = blob[regions["vram"]:regions["vram"] + SCREEN_W * SCREEN_H]
    state.unlink(missing_ok=True)

    (out_dir / f"palette_{scene}.bin").write_bytes(b"".join(struct.pack("<H", c) for c in palette))
    (out_dir / f"indices_{scene}.bin").write_bytes(indices)
    report = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "scene": args.scene,
        "garage_step": args.step if args.scene == "garage" else None,
        "savestate_bytes": len(blob),
        "regions_hex": {k: f"0x{v:X}" for k, v in regions.items()},
        "layout_proof": proof,
        "screenshot": png.name,
        "palette_bgr555": [f"0x{c:04X}" for c in palette],
        "distinct_indices_on_screen": len(set(indices)),
        "limit": "the saved page holds the next frame's partial render over the viewport; "
                 "only the scanlines it still agrees with are scored, and the index map "
                 "covers that page rather than the displayed one.",
    }
    path = out_dir / f"frame_{scene}.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    verdict = "EXACT" if proof["exact"] else "PARTIAL -- do not trust these offsets"
    print(f"savestate {len(blob)} bytes; pram 0x{regions['pram']:X}, vram 0x{regions['vram']:X}")
    print(f"  rebuild of the displayed frame: {proof['pixels_rebuilt']}/{proof['pixels_scored']}"
          f" pixels over {proof['scanlines_scored']} scanlines -- {verdict}")
    print("wrote", path)
    return 0


def marker_indices(palette: list[int], count: int = 128) -> list[int]:
    """Palette entries whose displayed colour nothing else in the palette shares.

    A marker is only readable if its colour is unique, because the only thing
    the capture returns is the colour the core put on screen. Entry 0 is left
    out: it is the backdrop colour and appears wherever nothing was drawn.
    """
    groups: dict[int, list[int]] = {}
    for i, c in enumerate(palette):
        groups.setdefault(c, []).append(i)
    unique = sorted(i for g in groups.values() if len(g) == 1 for i in g if i)
    if len(unique) < count:
        raise SystemExit(f"only {len(unique)} palette entries have a colour of their own; "
                         f"{count} are needed")
    return unique[:count]


def fit_plane(points: list[tuple], y0: float) -> tuple | None:
    """Least-squares (u, v) = c0 + (c1 x + c2) / (y - y0), a plane under perspective.

    A plane whose vanishing line is the screen row y0 maps exactly this way.
    Scanning y0 outside the data's own rows keeps the system well conditioned,
    which a general homography fit is not when the horizon falls inside the
    measured band.
    """
    def solve(a, b):
        n = len(b)
        m = [row[:] + [b[i]] for i, row in enumerate(a)]
        for col in range(n):
            p = max(range(col, n), key=lambda r: abs(m[r][col]))
            if abs(m[p][col]) < 1e-9:
                return None
            m[col], m[p] = m[p], m[col]
            for r in range(n):
                if r == col:
                    continue
                f = m[r][col] / m[col][col]
                for c in range(col, n + 1):
                    m[r][c] -= f * m[col][c]
        return [m[i][n] / m[i][i] for i in range(n)]

    def lsq(rows, rhs, n):
        ata = [[0.0] * n for _ in range(n)]
        atb = [0.0] * n
        for row, val in zip(rows, rhs):
            for i in range(n):
                atb[i] += row[i] * val
                for j in range(n):
                    ata[i][j] += row[i] * row[j]
        return solve(ata, atb)

    rows = [[1.0, x / (y - y0), 1.0 / (y - y0)] for x, y, _, _ in points]
    cu = lsq(rows, [u for _, _, u, _ in points], 3)
    cv = lsq(rows, [v for *_, v in points], 3)
    if cu is None or cv is None:
        return None
    return cu, cv


def plane_error(points: list[tuple], y0: float, cu, cv) -> dict:
    du, dv = [], []
    for x, y, u, v in points:
        t = 1.0 / (y - y0)
        du.append(abs(cu[0] + cu[1] * x * t + cu[2] * t - u))
        dv.append(abs(cv[0] + cv[1] * x * t + cv[2] * t - v))
    inliers = sum(1 for a, b in zip(du, dv) if a <= 1.5 and b <= 1.5)
    return {"pixels": len(points), "mean_du": sum(du) / len(du), "mean_dv": sum(dv) / len(dv),
            "max": max(max(du), max(dv)), "inliers_within_1_5_texels": inliers}


def fit_affine(points: list[tuple]) -> dict:
    """The same pixels under an affine map, for contrast.

    An affine map is what a polygon rasteriser that interpolates texture
    coordinates linearly in screen space produces. If the measured mapping is
    perspective-correct, this fit is visibly worse.
    """
    def lsq3(rhs):
        ata = [[0.0] * 3 for _ in range(3)]
        atb = [0.0] * 3
        for (x, y, _, _), val in zip(points, rhs):
            row = [1.0, x, y]
            for i in range(3):
                atb[i] += row[i] * val
                for j in range(3):
                    ata[i][j] += row[i] * row[j]
        n = 3
        m = [ata[i][:] + [atb[i]] for i in range(n)]
        for col in range(n):
            p = max(range(col, n), key=lambda r: abs(m[r][col]))
            m[col], m[p] = m[p], m[col]
            for r in range(n):
                if r == col:
                    continue
                f = m[r][col] / m[col][col]
                for c in range(col, n + 1):
                    m[r][c] -= f * m[col][c]
        return [m[i][n] / m[i][i] for i in range(n)]

    au = lsq3([u for _, _, u, _ in points])
    av = lsq3([v for *_, v in points])
    du = [abs(au[0] + au[1] * x + au[2] * y - u) for x, y, u, _ in points]
    dv = [abs(av[0] + av[1] * x + av[2] * y - v) for x, y, _, v in points]
    return {"mean_du": sum(du) / len(du), "mean_dv": sum(dv) / len(dv)}


def texel_row(V: float, m: float, height: int) -> float:
    """The measured addressing law: reflect at the near edge, wrap at the far one.

        v = (m + |V - m|) mod height

    Both halves are measured, not assumed. The reflection is settled by marking
    a stripe of texture rows and finding it twice on screen; the wrap by the
    fact that rows below the mirror row are read at all -- a reflection about
    row m can never produce a value below m -- and that they appear on the
    screen row immediately beyond the end of the column.
    """
    return (m + abs(V - m)) % height


def texel_error(predicted: float, measured: float, height: int) -> float:
    """Distance on a cyclic coordinate, so a wrap is not counted as a huge miss."""
    d = (predicted - measured + height / 2) % height - height / 2
    return abs(d)


def fit_folded_v(points: list[tuple], y0: float, start, mirror_from=-8.0,
                 mirror_to=40.0, step=0.05, rounds=8, height=128) -> tuple:
    """Fit v = m + |V - m| with V a plane under perspective, scanning the mirror m.

    Part of the backdrop's footprint reverses v while u carries on along the
    same plane. Two readings fit that: one plane whose v is mirrored at a
    texture row m, or two independent planes. This fits the first, which costs
    four parameters against six, so the comparison is fair rather than a free
    gain in flexibility.

    The inner loop is the obvious alternation: with m fixed, unfold each
    measurement onto the branch the current estimate puts it on, refit the
    plane linearly, repeat.
    """
    def basis(x, y):
        t = 1.0 / (y - y0)
        return [1.0, x * t, t]

    def solve(a, b):
        n = len(b)
        mm = [row[:] + [b[i]] for i, row in enumerate(a)]
        for col in range(n):
            p = max(range(col, n), key=lambda r: abs(mm[r][col]))
            if abs(mm[p][col]) < 1e-12:
                return None
            mm[col], mm[p] = mm[p], mm[col]
            for r in range(n):
                if r == col:
                    continue
                f = mm[r][col] / mm[col][col]
                for c in range(col, n + 1):
                    mm[r][c] -= f * mm[col][c]
        return [mm[i][n] / mm[i][i] for i in range(n)]

    def lsq(rows, rhs):
        ata = [[0.0] * 3 for _ in range(3)]
        atb = [0.0] * 3
        for row, val in zip(rows, rhs):
            for i in range(3):
                atb[i] += row[i] * val
                for j in range(3):
                    ata[i][j] += row[i] * row[j]
        return solve(ata, atb)

    best = None
    m = mirror_from
    while m <= mirror_to:
        c = list(start)
        for _ in range(rounds):
            rows, rhs = [], []
            for x, y, _, v in points:
                b = basis(x, y)
                V = c[0] * b[0] + c[1] * b[1] + c[2] * b[2]
                rows.append(b)
                rhs.append(v if V >= m else 2 * m - v)
            nc = lsq(rows, rhs)
            if nc is None:
                break
            c = nc
        else:
            err, within, direct = 0.0, 0, 0
            for x, y, _, v in points:
                b = basis(x, y)
                V = c[0] * b[0] + c[1] * b[1] + c[2] * b[2]
                e = texel_error(texel_row(V, m, height), v, height)
                err += e
                within += e <= 1.5
                direct += V >= m
            err /= len(points)
            if best is None or err < best[0]:
                best = (err, m, c, within, direct)
        m += step
    return best


def fold_band(x: float, cv, y0: float, lo: float, hi: float) -> tuple:
    """Screen rows where V(x, y) passes through [lo, hi] -- a predicted band."""
    ys = []
    for t in (lo, hi):
        d = t - cv[0]
        if d == 0:
            return (float("inf"), float("inf"))
        ys.append(y0 + (cv[1] * x + cv[2]) / d)
    return min(ys), max(ys)


def step_profile(points: list[tuple], y0: float, cu, cv, m: float, height: int,
                 tol: float = 1.5) -> dict:
    """Residuals grouped by how far the mapping moves for one screen pixel.

    Near a vanishing line one screen pixel can step many texels, and a model
    that is right to a fraction of a step then misses by several texels while
    being geometrically correct. Grouping this way separates "another surface"
    from "the end of this measurement's resolution": a second surface misses
    everywhere, resolution misses only where the step is large.
    """
    def model(x, y):
        t = 1.0 / (y - y0)
        return (cu[0] + cu[1] * x * t + cu[2] * t, cv[0] + cv[1] * x * t + cv[2] * t)

    bands = [(0.0, 1.0), (1.0, 2.0), (2.0, 4.0), (4.0, 8.0), (8.0, float("inf"))]
    counts = [[0, 0] for _ in bands]
    fractions = []
    for x, y, u, v in points:
        pu, pv = model(x, y)
        ux, vx = model(x + 1, y)
        uy, vy = model(x, y + 1)
        stp = max(abs(ux - pu), abs(uy - pu), abs(vx - pv), abs(vy - pv))
        res = max(abs(pu - u), texel_error(texel_row(pv, m, height), v, height))
        for n, (lo, hi) in enumerate(bands):
            if lo <= stp < hi:
                counts[n][0] += 1
                counts[n][1] += res > tol
                break
        if stp > 0.05:
            fractions.append(res / stp)
    fractions.sort()
    return {
        "bands": [{"texels_per_screen_pixel": [lo, None if hi == float("inf") else hi],
                   "pixels": c[0], "beyond_tolerance": c[1]}
                  for (lo, hi), c in zip(bands, counts)],
        "residual_as_a_fraction_of_one_step": {
            "median": fractions[len(fractions) // 2] if fractions else None,
            "p90": fractions[int(0.9 * len(fractions))] if fractions else None,
            "within_one_step": sum(1 for q in fractions if q <= 1.0),
            "measured_on": len(fractions),
        },
    }


def cmd_backdrop(args) -> int:
    """Measure, then fit, where each backdrop texel lands on screen."""
    digest = nfs_runtime.verify_rom(args.rom, ROM_SHA256)
    work = resolve_work_dir(args.work_dir)
    out_dir = Path(args.output)
    shots = out_dir / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    table = car_texture.GARAGE_BACKDROP
    start_addr, height, columns = table["start"], table["column_bytes"], table["columns"]
    scene = f"garage{args.step}"

    def capture(image: Path, tag: str):
        core, _ = nfs_runtime.open_core(image, ROM_SHA256 if image == Path(args.rom) else "",
                                        args.core)
        walk_script(core, None, tag)
        walk_to_garage(core, args.step)
        state = work / f"{tag}.state"
        core.save(str(state))
        frame = shown_frame(core)
        ewram = nfs_runtime.try_read(core, EWRAM_BASE, EWRAM_SIZE)
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
        blob = state.read_bytes()
        state.unlink(missing_ok=True)
        return frame, blob, ewram

    base, blob, ewram = capture(Path(args.rom), "backdrop_base")
    if not ewram:
        raise SystemExit("the core does not expose EWRAM; the palette cannot be anchored")
    regions = locate_state_regions(blob, ewram)
    proof = rebuild_frame(blob, regions, base)
    if not proof["exact"]:
        raise SystemExit(f"the savestate layout did not check out ({proof}); refusing to "
                         "name palette entries from it")
    palette = palette_565(blob, regions["pram"])
    marks = marker_indices(palette)
    value_of = {palette[m]: n for n, m in enumerate(marks)}

    rom = Path(args.rom).read_bytes()
    frames = {}
    for tag, pick in (("u0", lambda c, v: c % 128),
                      ("u1", lambda c, v: c // 128),
                      ("v", lambda c, v: v)):
        patched = bytearray(rom)
        for c in range(columns):
            off = start_addr + c * height
            patched[off:off + height] = bytes(marks[pick(c, v)] for v in range(height))
        image = work / f"bnfe_backdrop_{tag}.gba"
        image.write_bytes(bytes(patched))
        frames[tag], _, _ = capture(image, f"backdrop_{tag}")
        image.unlink(missing_ok=True)

    pixels = {}
    for i in range(SCREEN_W * SCREEN_H):
        # A pixel that never moved is not reading the backdrop: static interface
        # art can sit on a marker colour by chance in all three runs.
        if all(frames[k][i] == base[i] for k in ("u0", "u1", "v")):
            continue
        digits = [value_of.get(frames[k][i]) for k in ("u0", "u1", "v")]
        if any(d is None for d in digits):
            continue
        u = digits[1] * 128 + digits[0]
        if u < columns:
            pixels[i] = (u, digits[2])
    if not pixels:
        raise SystemExit("no pixel on this screen reads the backdrop")

    points = [(i % SCREEN_W, i // SCREEN_W, u, v) for i, (u, v) in pixels.items()]
    # The footprint can hold more than one surface. The seed box picks pixels
    # believed to lie on just one of them; everything else is then scored
    # against the plane fitted to it, so a second surface shows up as outliers
    # rather than being averaged into a map that fits neither.
    seed = [p for p in points
            if p[1] >= args.seed_row and args.seed_x_from <= p[0] <= args.seed_x_to]
    if len(seed) < 200:
        raise SystemExit(f"only {len(seed)} pixels in the seed box; widen it")
    best = None
    y0 = args.horizon_from
    while y0 <= args.horizon_to:
        fit = fit_plane(seed, y0)
        if fit:
            err = plane_error(seed, y0, *fit)
            if best is None or err["mean_du"] + err["mean_dv"] < best[0]:
                best = (err["mean_du"] + err["mean_dv"], y0, fit)
        y0 += 0.25
    if best is None:
        raise SystemExit("no plane could be fitted; widen --horizon-from/--horizon-to")
    _, y0, (cu, cv) = best
    seed_err = plane_error(seed, y0, cu, cv)
    inliers = [p for p in points
               if abs(cu[0] + cu[1] * p[0] / (p[1] - y0) + cu[2] / (p[1] - y0) - p[2]) <= 1.5
               and abs(cv[0] + cv[1] * p[0] / (p[1] - y0) + cv[2] / (p[1] - y0) - p[3]) <= 1.5]

    # The footprint's other part reverses v while staying on this plane in u.
    # Fit the folded reading on exactly those pixels, so the mirror constant is
    # measured rather than assumed.
    on_plane = [p for p in points
                if abs(cu[0] + cu[1] * p[0] / (p[1] - y0) + cu[2] / (p[1] - y0) - p[2]) <= 1.5]
    fold = None
    if len(on_plane) > 500:
        fold = fit_folded_v(on_plane, y0, cv)

    # Where the reflected coordinate runs past the end of the column, the two
    # candidate laws disagree by about the column's whole height, so those
    # pixels alone decide between a wrap and a second reflection.
    far_edge = None
    if fold:
        mf, cvf = fold[1], fold[2]
        rows_past = []
        for x, y, _, v in on_plane:
            t = 1.0 / (y - y0)
            W = mf + abs(cvf[0] + cvf[1] * x * t + cvf[2] * t - mf)
            if W > height - 1.5:
                rows_past.append((x, y, v, W))
        if rows_past:
            wrap_err = [abs(W - height - v) for _, _, v, W in rows_past]
            refl_err = [abs(2 * (height - 1) - W - v) for _, _, v, W in rows_past]
            far_edge = {
                "pixels_past_the_end_of_the_column": len(rows_past),
                "wrap_mean_dv": sum(wrap_err) / len(wrap_err),
                "second_reflection_mean_dv": sum(refl_err) / len(refl_err),
                "samples": [{"x": x, "y": y, "measured_v": v, "reflected_coordinate": round(W, 2)}
                            for x, y, v, W in sorted(rows_past, key=lambda r: r[3])[:8]],
            }

    profile = None
    if fold:
        profile = step_profile(points, y0, cu, fold[2], fold[1], height)

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    report = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "scene": "garage",
        "garage_step": args.step,
        "method": "three marker images; each displayed pixel names the stored byte it read",
        "savestate_layout_proof": proof,
        "pixels_reading_the_backdrop": len(points),
        "screen_pixels": SCREEN_W * SCREEN_H,
        "footprint": {"x": [min(xs), max(xs)], "y": [min(ys), max(ys)]},
        "texels_used": {"u": [min(p[2] for p in points), max(p[2] for p in points)],
                       "v": [min(p[3] for p in points), max(p[3] for p in points)]},
        "dominant_plane": {
            "seed_box": {"rows_at_or_below": args.seed_row,
                         "x": [args.seed_x_from, args.seed_x_to], "pixels": len(seed)},
            "vanishing_row_y0": y0,
            "u": {"c0": cu[0], "c1_x": cu[1], "c2": cu[2]},
            "v": {"c0": cv[0], "c1_x": cv[1], "c2": cv[2]},
            "form": "u = c0 + (c1_x * x + c2) / (y - y0); same for v",
            "error_on_seed": seed_err,
            "inliers_over_whole_footprint": len(inliers),
            "affine_on_the_same_pixels": fit_affine(seed),
        },
        "folded_v": None if fold is None else {
            "model": "v = (m + |V - m|) mod column_bytes, "
                     "with V = c0 + (c1_x * x + c2) / (y - y0)",
            "far_edge": far_edge,
            "step_profile": profile,
            "mirror_texture_row": fold[1],
            "V": {"c0": fold[2][0], "c1_x": fold[2][1], "c2": fold[2][2]},
            "pixels": len(on_plane),
            "mean_dv": fold[0],
            "within_1_5_texels": fold[3],
            "on_the_direct_branch": fold[4],
            "on_the_mirrored_branch": len(on_plane) - fold[4],
            "parameters": 4,
            "note": "two independent planes would fit the same split with 6 parameters; "
                    "compare before preferring them",
        },
        "limit": "one garage screen. The fit covers the surface that dominates it; pixels "
                 "outside the inlier set read the same image through a different mapping.",
    }
    # The footprint, so the claim can be looked at rather than only read: the
    # baseline frame with everything that does NOT read the backdrop dimmed.
    buf = bytearray()
    for i in range(SCREEN_W * SCREEN_H):
        c = (((base[i] >> 11) & 31) * 255 // 31, ((base[i] >> 5) & 63) * 255 // 63,
             (base[i] & 31) * 255 // 31)
        buf.extend(bytes(c if i in pixels else tuple(v // 5 for v in c)) + bytes([255]))
    png = shots / f"backdrop_footprint_{scene}.png"
    write_rgba_png(str(png), SCREEN_W, SCREEN_H, bytes(buf))
    report["footprint_image"] = png.name

    # The same pixels coloured by the texel they read, so the perspective is
    # visible: bands that crowd together as the surface recedes.
    for name, sel, span in (("u", 0, columns), ("v", 1, height)):
        buf = bytearray()
        for i in range(SCREEN_W * SCREEN_H):
            if i in pixels:
                t = pixels[i][sel] / span
                buf.extend(bytes((int(255 * min(1.0, 2 * t)),
                                  int(255 * (1 - abs(2 * t - 1))),
                                  int(255 * max(0.0, 1 - 2 * t)))) + bytes([255]))
            else:
                buf.extend(bytes([16, 16, 20, 255]))
        field = shots / f"backdrop_field_{name}_{scene}.png"
        write_rgba_png(str(field), SCREEN_W, SCREEN_H, bytes(buf))
        report[f"field_{name}_image"] = field.name

    if fold:
        # The signed u residual. A surface tessellated into quads, each with its
        # own interpolation, leaves straight edges and flat interiors here; one
        # surface at its resolution limit leaves a smooth field.
        buf = bytearray()
        for i in range(SCREEN_W * SCREEN_H):
            if i in pixels:
                x, y = i % SCREEN_W, i // SCREEN_W
                t = 1.0 / (y - y0)
                r = cu[0] + cu[1] * x * t + cu[2] * t - pixels[i][0]
                q = max(-1.0, min(1.0, r / 6.0))
                buf.extend(bytes((min(255, int(255 * max(0.0, q)) + 40), 40,
                                  min(255, int(255 * max(0.0, -q)) + 40))) + bytes([255]))
            else:
                buf.extend(bytes([16, 16, 20, 255]))
        res_png = shots / f"backdrop_residual_{scene}.png"
        write_rgba_png(str(res_png), SCREEN_W, SCREEN_H, bytes(buf))
        report["residual_image"] = res_png.name

    if args.verify_edge:
        # Mark the column's last rows in one colour and its first rows in
        # another, in the same run. A reflection about row m can never produce
        # a value below m, so a single pixel showing the first rows settles it
        # -- and if the coordinate wraps, those pixels sit on the screen row
        # immediately beyond the ones showing the last rows.
        k = args.edge_rows
        end_mark, start_mark = marks[0], marks[64]
        patched = bytearray(rom)
        for c in range(columns):
            off = start_addr + c * height
            for v in range(height - k, height):
                patched[off + v] = end_mark
            for v in range(k):
                patched[off + v] = start_mark
        image = work / "bnfe_backdrop_edge.gba"
        image.write_bytes(bytes(patched))
        marked, _, _ = capture(image, "backdrop_edge")
        image.unlink(missing_ok=True)
        end_c, start_c = palette[end_mark], palette[start_mark]
        end_px = {i for i in range(SCREEN_W * SCREEN_H)
                  if marked[i] == end_c and base[i] != end_c}
        start_px = {i for i in range(SCREEN_W * SCREEN_H)
                    if marked[i] == start_c and base[i] != start_c}
        adjacent = apart = 0
        for x in {i % SCREEN_W for i in start_px}:
            ends = [i // SCREEN_W for i in end_px if i % SCREEN_W == x]
            starts = [i // SCREEN_W for i in start_px if i % SCREEN_W == x]
            if ends and starts:
                if abs(min(starts) - min(ends)) <= 2 or abs(max(starts) - max(ends)) <= 2:
                    adjacent += 1
                else:
                    apart += 1
        report["folded_v"]["edge_check"] = {
            "rows_marked": {"end_of_column": [height - k, height - 1], "start_of_column": [0, k - 1]},
            "pixels_showing_the_end_of_the_column": len(end_px),
            "pixels_showing_the_start_of_the_column": len(start_px),
            "screen_columns_where_the_two_bands_touch": adjacent,
            "screen_columns_where_they_do_not": apart,
            "reading": "a reflection about the mirror row cannot produce a row below it, so "
                       "any pixel showing the start of the column means the far edge wraps",
        }
        print(f"  edge check: rows {height - k}-{height - 1} and rows 0-{k - 1} marked; "
              f"{len(end_px)} pixels show the end of the column, {len(start_px)} the start, "
              f"and the two bands touch in {adjacent} screen columns ({apart} not)")
        buf = bytearray()
        for i in range(SCREEN_W * SCREEN_H):
            c = (((base[i] >> 11) & 31) * 255 // 31, ((base[i] >> 5) & 63) * 255 // 63,
                 (base[i] & 31) * 255 // 31)
            if i in end_px:
                c = (90, 200, 255)
            elif i in start_px:
                c = (255, 80, 200)
            else:
                c = tuple(v // 4 for v in c)
            buf.extend(bytes(c) + bytes([255]))
        edge_png = shots / f"backdrop_column_edge_{scene}.png"
        write_rgba_png(str(edge_png), SCREEN_W, SCREEN_H, bytes(buf))
        report["folded_v"]["edge_check"]["image"] = edge_png.name
        print(f"    wrote {edge_png.name}: blue the end of the column, pink its start")

    path = out_dir / f"backdrop_projection_{scene}.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out_dir / f"backdrop_texels_{scene}.json").write_text(json.dumps(
        {"screen_width": SCREEN_W, "pixels": {str(k): list(v) for k, v in pixels.items()}}))
    print(f"{len(points)} of {SCREEN_W * SCREEN_H} pixels read the backdrop; "
          f"u {min(p[2] for p in points)}-{max(p[2] for p in points)}, "
          f"v {min(p[3] for p in points)}-{max(p[3] for p in points)}")
    print(f"  plane: vanishing row y0 = {y0:.2f}; mean |du| {seed_err['mean_du']:.3f}, "
          f"mean |dv| {seed_err['mean_dv']:.3f}, worst {seed_err['max']:.2f} texels")
    print(f"  affine over the same pixels: mean |du| "
          f"{report['dominant_plane']['affine_on_the_same_pixels']['mean_du']:.2f}, "
          f"mean |dv| {report['dominant_plane']['affine_on_the_same_pixels']['mean_dv']:.2f}")
    print(f"  inliers over the whole footprint: {len(inliers)} of {len(points)}")
    if fold:
        print(f"  folded v: mirror at texture row {fold[1]:.2f}; mean |dv| {fold[0]:.3f} over "
              f"{len(on_plane)} pixels on this plane in u, {fold[3]} within 1.5 texels "
              f"({fold[4]} direct, {len(on_plane) - fold[4]} mirrored)")
        if far_edge:
            print(f"  far edge: {far_edge['pixels_past_the_end_of_the_column']} pixels run past "
                  f"the end of the column; wrap misses by "
                  f"{far_edge['wrap_mean_dv']:.2f} texels, a second reflection by "
                  f"{far_edge['second_reflection_mean_dv']:.2f}")
        else:
            print("  far edge: no pixel on this plane reaches the end of the column here")
        if profile:
            print("  residual against the mapping's own step:")
            for b in profile["bands"]:
                lo, hi = b["texels_per_screen_pixel"]
                if b["pixels"]:
                    print(f"    {lo:4.0f}-{hi if hi else 999:>4} texels/pixel: {b['pixels']:5d} "
                          f"pixels, {b['beyond_tolerance']:5d} beyond tolerance "
                          f"({100 * b['beyond_tolerance'] / b['pixels']:5.1f}%)")
            fr = profile["residual_as_a_fraction_of_one_step"]
            print(f"    residual is {fr['median']:.2f} of one step at the median, "
                  f"{fr['p90']:.2f} at the 90th percentile; "
                  f"{100 * fr['within_one_step'] / fr['measured_on']:.1f}% within one step")
    if args.verify_fold and fold:
        # Predict, then check. Mark a stripe of texture rows and ask the folded
        # model, fitted before this run, which pixels should change: those whose
        # V lands in the stripe (the direct branch) and those whose 2m - V does
        # (the mirrored one). If only the direct set changes, there is no
        # mirror and the far part of the footprint is a different surface.
        lo, hi = args.fold_stripe, args.fold_stripe + 5
        m, cvf = fold[1], fold[2]
        patched = bytearray(rom)
        for c in range(columns):
            off = start_addr + c * height
            patched[off + lo:off + hi] = bytes([marks[0]]) * (hi - lo)
        image = work / "bnfe_backdrop_fold.gba"
        image.write_bytes(bytes(patched))
        marked, _, _ = capture(image, "backdrop_fold")
        image.unlink(missing_ok=True)

        want_direct, want_mirror, got = set(), set(), set()
        for i in pixels:
            x, y = i % SCREEN_W, i // SCREEN_W
            t = 1.0 / (y - y0)
            V = cvf[0] + cvf[1] * x * t + cvf[2] * t
            if V >= m:
                if lo <= V < hi:
                    want_direct.add(i)
            elif lo <= 2 * m - V < hi:
                want_mirror.add(i)
        for i in range(SCREEN_W * SCREEN_H):
            if marked[i] != base[i]:
                got.add(i)
        hit_d = len(want_direct & got)
        hit_m = len(want_mirror & got)
        unexplained = len(got - want_direct - want_mirror)
        report["folded_v"]["verification"] = {
            "texture_rows_marked": [lo, hi - 1],
            "predicted_direct": len(want_direct), "of_those_changed": hit_d,
            "predicted_mirrored": len(want_mirror), "of_those_changed_too": hit_m,
            "changed_but_not_predicted": unexplained,
            "changed_total": len(got),
            "note": "the mirrored set is the test: it is predicted by a model fitted "
                    "on the other branch, before this run",
        }
        print(f"  fold check: texture rows {lo}-{hi - 1} marked, {len(got)} pixels changed")
        print(f"    predicted on the direct branch   {len(want_direct):5d}, changed {hit_d:5d}"
              + (f" ({100 * hit_d / len(want_direct):.0f}%)" if want_direct else ""))
        print(f"    predicted on the mirrored branch {len(want_mirror):5d}, changed {hit_m:5d}"
              + (f" ({100 * hit_m / len(want_mirror):.0f}%)" if want_mirror else ""))
        print(f"    changed without being predicted  {unexplained:5d}")

        # The two bands, drawn: the direct copy of the marked stripe and the
        # mirrored one, over the frame dimmed to a backdrop.
        buf = bytearray()
        for i in range(SCREEN_W * SCREEN_H):
            c = (((base[i] >> 11) & 31) * 255 // 31, ((base[i] >> 5) & 63) * 255 // 63,
                 (base[i] & 31) * 255 // 31)
            if i in got and i in want_direct:
                c = (90, 230, 120)
            elif i in got and i in want_mirror:
                c = (255, 120, 60)
            elif i in got:
                c = (240, 240, 240)
            else:
                c = tuple(v // 4 for v in c)
            buf.extend(bytes(c) + bytes([255]))
        fold_png = shots / f"backdrop_fold_{scene}.png"
        write_rgba_png(str(fold_png), SCREEN_W, SCREEN_H, bytes(buf))
        report["folded_v"]["verification"]["image"] = fold_png.name
        print(f"    wrote {fold_png.name}: green the direct band, orange the mirrored one")
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("wrote", path)
    return 0


def cmd_timeline(args) -> int:
    digest = nfs_runtime.verify_rom(args.rom, ROM_SHA256)
    rom = Path(args.rom).read_bytes()
    blocks = cartridge_blocks(rom)
    out_dir = Path(args.output)
    shots = out_dir / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)

    core, _ = nfs_runtime.open_core(args.rom, ROM_SHA256, args.core)
    walk_script(core, shots, "timeline")
    samples = []
    for k in range(args.frames // args.interval + 1):
        frame = k * args.interval
        if k:
            nfs_runtime.run_frames(core, args.interval)
        png = shots / f"timeline_f{frame:05d}.png"
        core.screenshot(str(png))
        found = staged_atlases(core, blocks)
        samples.append({"frame_after_settle": frame, "screenshot": png.name,
                        "staged_atlases": found})
        label = ", ".join(f"atlas {f['index']} {f['stream_offset_hex']} @{f['staged_at_hex']}"
                          for f in found) or "none staged"
        print(f"  +{frame:5d} frames: {label}", flush=True)
    core.lib.retro_unload_game()
    core.lib.retro_deinit()

    report = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "method": "relabel-invariant substring match of the atlas equality pattern over EWRAM",
        "script": [{"tag": t, "key": k, "idle_frames": f} for t, k, f in SCRIPT],
        "samples": samples,
    }
    path = out_dir / "atlas_timeline.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("wrote", path)
    return 0


def cmd_garage(args) -> int:
    digest = nfs_runtime.verify_rom(args.rom, ROM_SHA256)
    rom = Path(args.rom).read_bytes()
    blocks = cartridge_blocks(rom)
    out_dir = Path(args.output)
    shots = out_dir / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)

    core, _ = nfs_runtime.open_core(args.rom, ROM_SHA256, args.core)
    walk_script(core, None, "garage")
    walk_to_garage(core, 0)
    entries = []
    for step in range(args.steps + 1):
        if step:
            key, idle, hold = GARAGE_NEXT
            nfs_runtime.tap(core, key, hold=hold)
            nfs_runtime.run_frames(core, idle)
        png = shots / f"garage_step{step:02d}.png"
        core.screenshot(str(png))
        found = staged_atlases(core, blocks)
        entries.append({"step": step, "screenshot": png.name, "staged_atlases": found})
        label = ", ".join(f"atlas {f['index']} {f['stream_offset_hex']}" for f in found) or "none"
        print(f"  garage step {step:2d}: {label}  ({png.name})", flush=True)
    core.lib.retro_unload_game()
    core.lib.retro_deinit()

    report = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "note": "the car's name is printed on each screenshot by the game itself",
        "garage_walk": [{"key": k, "idle_frames": i, "hold_frames": h} for k, i, h in GARAGE_WALK],
        "entries": entries,
    }
    path = out_dir / "garage_atlases.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("wrote", path)
    return 0


def cmd_objects(args) -> int:
    digest = nfs_runtime.verify_rom(args.rom, ROM_SHA256)
    rom = Path(args.rom).read_bytes()
    blocks = cartridge_blocks(rom)
    objects = models.read_objects(rom)
    work = resolve_work_dir(args.work_dir)
    out_dir = Path(args.output)
    shots = out_dir / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    scene = (f"aero_{AERO_PARTS[args.part].lower()}{args.step}" if args.scene == "aero"
             else f"{args.scene}{args.step if args.scene == 'garage' else args.at}")

    def frame_at(image: Path, tag: str, want_atlases: bool = False):
        expected = ROM_SHA256 if Path(image) == Path(args.rom) else ""
        core, _ = nfs_runtime.open_core(image, expected, args.core)
        walk_script(core, None, tag)
        if args.scene == "aero":
            walk_to_garage(core, 0)
            walk_to_aero(core, args.part, args.step)
        elif args.scene == "garage":
            walk_to_garage(core, args.step)
        elif args.at:
            nfs_runtime.run_frames(core, args.at)
        png = shots / f"{tag}.png"
        core.screenshot(str(png))
        found = staged_atlases(core, blocks) if want_atlases else []
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
        return png.read_bytes(), found

    baseline, staged = frame_at(Path(args.rom), f"objects_{scene}_baseline", want_atlases=True)
    base_sha = hashlib.sha256(baseline).hexdigest()
    label = ", ".join(f"atlas {f['index']} {f['stream_offset_hex']}" for f in staged) or "none"
    print(f"baseline {scene}: staged {label}", flush=True)

    drawn, results = [], []
    for index in parse_objects(args.objects):
        obj = objects[index]
        start = models.BANK["vertices"] + obj["vertex_start"] * models.VERTEX_STRIDE
        end = start + obj["vertex_count"] * models.VERTEX_STRIDE
        patched = bytearray(rom)
        patched[start:end] = bytes(end - start)
        image = work / f"bnfe_obj{index:02d}.gba"
        image.write_bytes(bytes(patched))
        shot, _ = frame_at(image, f"objects_{scene}_obj{index:02d}")
        changed = hashlib.sha256(shot).hexdigest() != base_sha
        if changed:
            drawn.append(index)
        results.append({"object": index, "vertex_range_hex": [f"0x{start:07X}", f"0x{end:07X}"],
                        "frame_changed": changed})
        print(f"  object {index:3d}: {'DRAWN' if changed else 'not drawn'}", flush=True)
        image.unlink(missing_ok=True)
        if changed and args.stop_on_first:
            break

    report = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "write_policy": "source ROM read-only; patched copies outside the project tree, deleted after use",
        "scene": args.scene,
        "aero_part": AERO_PARTS[args.part] if args.scene == "aero" else None,
        "step": args.step,
        "garage_step": args.step if args.scene == "garage" else None,
        "frames_after_settle": args.at if args.scene == "race" else None,
        "staged_atlases": staged,
        "baseline_sha256": base_sha,
        "objects_drawn": drawn,
        "objects_tested": [r["object"] for r in results],
        "results": results,
    }
    # The object selection goes in the name: two sweeps of the same scene with
    # different --objects are different experiments, and one must not quietly
    # overwrite the other's evidence.
    selection = args.objects.replace(",", "_").replace("-", "to")
    path = out_dir / f"objects_drawn_{scene}_{selection}.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("drawn:", drawn)
    print("wrote", path)
    return 0


def cmd_patch(args) -> int:
    """Overwrite arbitrary ROM ranges in a copy and photograph the same frame.

    EXP-0002 does this for the attract race. The garage is a better place to
    read a change off: it holds one car still, large, in the middle of the
    screen, so a shading or colour change is legible instead of being a
    handful of pixels on a moving car.
    """
    digest = nfs_runtime.verify_rom(args.rom, ROM_SHA256)
    rom = Path(args.rom).read_bytes()
    ranges = parse_ranges(args.range) + parse_fields(args.field)
    blobs = (parse_checkers(args.checker) + parse_stripes(args.stripes)
             + parse_bitplanes(args.bitplane))
    if not ranges and not blobs:
        raise SystemExit("give at least one --range, --field, --checker, "
                         "--stripes or --bitplane")
    work = resolve_work_dir(args.work_dir)
    out_dir = Path(args.output)
    shots = out_dir / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)

    def frame_at(image: Path, tag: str) -> Path:
        expected = ROM_SHA256 if Path(image) == Path(args.rom) else ""
        core, _ = nfs_runtime.open_core(image, expected, args.core)
        walk_script(core, None, tag)
        if args.scene == "garage":
            walk_to_garage(core, args.step)
        elif args.at:
            nfs_runtime.run_frames(core, args.at)
        png = shots / f"{tag}.png"
        core.screenshot(str(png))
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
        return png

    scene = f"{args.scene}{args.step if args.scene == 'garage' else args.at}"
    base_png = frame_at(Path(args.rom), f"patch_{scene}_baseline")
    base_sha = hashlib.sha256(base_png.read_bytes()).hexdigest()

    patched = bytearray(rom)
    for r in ranges:
        if r["end"] > len(patched):
            raise SystemExit(f"range 0x{r['start']:X}-0x{r['end']:X} runs past the end of the ROM")
        patched[r["start"]:r["end"]] = bytes([r["fill"]]) * (r["end"] - r["start"])
    for b in blobs:
        end = b["start"] + len(b["data"])
        if end > len(patched):
            raise SystemExit(f"page 0x{b['start']:X}-0x{end:X} runs past the end of the ROM")
        patched[b["start"]:end] = b["data"]
    image = work / f"bnfe_{args.tag}.gba"
    image.write_bytes(bytes(patched))
    png = frame_at(image, f"patch_{scene}_{args.tag}")
    sha = hashlib.sha256(png.read_bytes()).hexdigest()
    image.unlink(missing_ok=True)
    changed = sha != base_sha
    print(f"{args.tag}: frame {'CHANGED' if changed else 'identical'} ({png.name})", flush=True)

    report_path = out_dir / f"patch_{scene}_{args.tag}.json"
    report_path.write_text(json.dumps({
        "rom": {"path": str(args.rom), "sha256": digest},
        "write_policy": "source ROM read-only; patched copy outside the project tree, deleted after use",
        "scene": args.scene,
        "garage_step": args.step if args.scene == "garage" else None,
        "fields": args.field,
        "checkers": args.checker,
        "stripes": args.stripes,
        "bitplanes": args.bitplane,
        "written_bytes": (sum(r["end"] - r["start"] for r in ranges)
                          + sum(len(b["data"]) for b in blobs)),
        # A --field spec expands to one range per record, so the list is summarised
        # rather than written out in full.
        "ranges": [{"start_hex": f"0x{r['start']:07X}", "end_hex": f"0x{r['end']:07X}",
                    "fill": r["fill"]} for r in ranges[:64]],
        "ranges_omitted": max(0, len(ranges) - 64),
        "baseline_screenshot": base_png.name,
        "patched_screenshot": png.name,
        "frame_changed": changed,
    }, indent=2), encoding="utf-8")
    print("wrote", report_path)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)

    t = sub.add_parser("timeline", help="which atlas is staged, sampled over the attract race")
    t.add_argument("--rom", required=True, type=Path)
    t.add_argument("--output", required=True, type=Path)
    t.add_argument("--core", type=Path, default=None)
    t.add_argument("--frames", type=int, default=7200)
    t.add_argument("--interval", type=int, default=600)
    t.set_defaults(func=cmd_timeline)

    g = sub.add_parser("garage", help="step through the garage list, naming each car's atlas")
    g.add_argument("--rom", required=True, type=Path)
    g.add_argument("--output", required=True, type=Path)
    g.add_argument("--core", type=Path, default=None)
    g.add_argument("--steps", type=int, default=4, help="RIGHT presses past the first car")
    g.set_defaults(func=cmd_garage)

    o = sub.add_parser("objects", help="which object is drawn, by zeroing one at a time")
    o.add_argument("--rom", required=True, type=Path)
    o.add_argument("--work-dir", required=True, type=Path, help="scratch dir OUTSIDE the project")
    o.add_argument("--output", required=True, type=Path)
    o.add_argument("--core", type=Path, default=None)
    o.add_argument("--scene", choices=("race", "garage", "aero"), default="race")
    o.add_argument("--part", type=int, default=3,
                   help="aero: 0 front bumper, 1 rear bumper, 2 side skirt, 3 spoiler, "
                        "4 hood scoop, 5 roof scoop")
    o.add_argument("--at", type=int, default=0, help="race: extra frames past the scripted walk")
    o.add_argument("--step", type=int, default=0, help="garage: RIGHT presses past the first car")
    o.add_argument("--objects", default="0-27,68-75")
    o.add_argument("--stop-on-first", action="store_true", help="stop at the first object that is drawn")
    o.set_defaults(func=cmd_objects)

    f = sub.add_parser("frame", help="capture a scene's palette and framebuffer from a savestate")
    f.add_argument("--rom", required=True, type=Path)
    f.add_argument("--work-dir", required=True, type=Path, help="scratch dir OUTSIDE the project")
    f.add_argument("--output", required=True, type=Path)
    f.add_argument("--core", type=Path, default=None)
    f.add_argument("--scene", choices=("race", "garage"), default="garage")
    f.add_argument("--at", type=int, default=0, help="race: extra frames past the scripted walk")
    f.add_argument("--step", type=int, default=0, help="garage: RIGHT presses past the first car")
    f.set_defaults(func=cmd_frame)

    b = sub.add_parser("backdrop", help="measure where each backdrop texel lands on screen")
    b.add_argument("--rom", required=True, type=Path)
    b.add_argument("--work-dir", required=True, type=Path, help="scratch dir OUTSIDE the project")
    b.add_argument("--output", required=True, type=Path)
    b.add_argument("--core", type=Path, default=None)
    b.add_argument("--step", type=int, default=0, help="RIGHT presses past the first car")
    b.add_argument("--seed-row", type=int, default=100,
                   help="fit the plane on screen rows at or below this one")
    b.add_argument("--seed-x-from", type=int, default=0,
                   help="and on screen columns at or right of this one")
    b.add_argument("--seed-x-to", type=int, default=239,
                   help="and at or left of this one; use these to stay on one surface")
    b.add_argument("--horizon-from", type=float, default=20.0)
    b.add_argument("--horizon-to", type=float, default=95.0)
    b.add_argument("--verify-fold", action="store_true",
                   help="one extra run: mark a stripe of texture rows and check that both "
                        "bands the folded fit predicts actually appear")
    b.add_argument("--fold-stripe", type=int, default=20,
                   help="first texture row of the stripe --verify-fold marks")
    b.add_argument("--verify-edge", action="store_true",
                   help="one extra run: mark both ends of the texel column and see whether "
                        "the far edge wraps or reflects a second time")
    b.add_argument("--edge-rows", type=int, default=7,
                   help="how many rows at each end --verify-edge marks")
    b.set_defaults(func=cmd_backdrop)

    v = sub.add_parser("vinyls", help="reach the VINYLS screen and name the assets staged")
    v.add_argument("--rom", required=True, type=Path)
    v.add_argument("--work-dir", required=True, type=Path, help="scratch dir OUTSIDE the project")
    v.add_argument("--output", required=True, type=Path)
    v.add_argument("--core", type=Path, default=None)
    v.add_argument("--step", type=int, default=0, help="RIGHT presses past the first design")
    v.set_defaults(func=cmd_vinyls)

    w = sub.add_parser("paints", help="capture the PAINTS screen and match the cartridge table")
    w.add_argument("--rom", required=True, type=Path)
    w.add_argument("--work-dir", required=True, type=Path, help="scratch dir OUTSIDE the project")
    w.add_argument("--output", required=True, type=Path)
    w.add_argument("--core", type=Path, default=None)
    w.add_argument("--step", type=int, default=0, help="RIGHT presses past the first colour")
    w.set_defaults(func=cmd_paints)

    q = sub.add_parser("patch", help="overwrite ROM ranges in a copy and photograph the same frame")
    q.add_argument("--rom", required=True, type=Path)
    q.add_argument("--work-dir", required=True, type=Path, help="scratch dir OUTSIDE the project")
    q.add_argument("--output", required=True, type=Path)
    q.add_argument("--core", type=Path, default=None)
    q.add_argument("--scene", choices=("race", "garage"), default="garage")
    q.add_argument("--at", type=int, default=0, help="race: extra frames past the scripted walk")
    q.add_argument("--step", type=int, default=0, help="garage: RIGHT presses past the first car")
    q.add_argument("--range", action="append", default=[],
                   help="START:END:FILL in hex, repeatable")
    q.add_argument("--field", action="append", default=[],
                   help="BASE:STRIDE:COUNT:OFFSET:LENGTH:FILL in hex, repeatable: "
                        "one field of every record of an array")
    q.add_argument("--checker", action="append", default=[],
                   help="BASE:WIDTH:HEIGHT:CELL:A:B in hex, repeatable: replace a "
                        "texture page with a checkerboard, to read the mapping's "
                        "scale and orientation off the screen")
    q.add_argument("--stripes", action="append", default=[],
                   help="BASE:WIDTH:HEIGHT:PERIOD:AXIS:MARK:GROUND in hex, repeatable: "
                        "rule one texture page every PERIOD texels along AXIS "
                        "(0 columns, 1 rows)")
    q.add_argument("--bitplane", action="append", default=[],
                   help="BASE:WIDTH:HEIGHT:ORDER:AXIS:BIT:MARK:GROUND in hex, "
                        "repeatable: one bit plane of a ramp over a texture page, "
                        "so the texel a pixel sampled can be read at that pixel "
                        "instead of counted between pixels. ORDER 1 is a wall "
                        "page's column-major storage")
    q.add_argument("--tag", default="patched", help="name for this run's screenshot and report")
    q.set_defaults(func=cmd_patch)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
