r"""EXP-0014: how the game puts the rims in a car's atlas.

The cartridge stores every car atlas with empty wheel arches, and a captured
atlas has wheels in them. Section 8de stopped at the second decode of the
car set-up. This probe reads what follows, and checks the reading against a
running game one change of the atlas at a time.

What the code says (model spec section 8df):

* the rim set-up at ``0x0810421C`` takes the car's index from its entity
  record (``+0x89``) and the rim choice from the profile (byte 5 of a
  51-byte record), reads the pair at ``0x782BB8 + 416 * car + 4 * choice``,
  and from it a placement of the table at ``0x77C828``: the wheel's x and y
  in the atlas and the rim's asset id. It decodes that asset into a block of
  its own, kept in the car's structure at ``+0xA4``, and stages it with the
  routine at ``0x08147E2C``: a texel of ``0x10`` becomes 0, every other
  texel has ``0xB0`` added;
* the draw routine at ``0x08104054`` is then called -- and called again by
  the race whenever the wheel has turned. It takes the wheel's angle from
  the car's structure (``+0xA8``, shifted right by 8), and hands the ARM
  blitter at ``0x0814D8D4`` the 30 x 30 square five texels inside the
  placement, a 2 x 2 matrix of 4 * cosine and 4 * sine in 16.16, and the
  offset from the first wheel to the second. The blitter samples the staged
  rim about its centre, skips texels of 0, and writes every other texel
  twice: once at each wheel;
* both routines return at once when ``0x0810EE4C`` says so: a race mode of
  8 to 12 at ``0x030058A0``.

What a running race shows (EXP-0014): when the car is staged its atlas is
the cartridge's plus one such blit, to the byte; from there 109 changes of
the atlas in a row, over 828 frames and 228 angles, are each that blit at
the angle read on the same frame, applied to the atlas of the frame before,
and nothing else -- 166 over the whole race. Later another writer paints a
vinyl into the same atlas; those changes are counted apart and kept. A drag
race draws the rim once and never turns it. Nothing here writes to RAM and
the cartridge image is not patched.

Limits: one car in one race, an emulator. A turned square reaches up to
three texels past the rim's 1,600 bytes at its corners; the probe reads the
heap around the block to reproduce them, and an export has no such bytes.
The atlas is therefore a palimpsest -- each angle is drawn over what earlier
angles left -- and one blit does not reproduce a captured atlas to the byte.

Usage, from the project's root (the work directory must be outside it):

    $gbaPython -I scripts/probe_rim_blit.py --rom $gbaRom --static
    $gbaPython -I scripts/probe_rim_blit.py --rom $gbaRom `
        --work-dir $env:TEMP\nfsu2_rims --output experiments/EXP-0014
    $gbaPython -I scripts/probe_rim_blit.py --rom $gbaRom --static `
        --capture experiments/EXP-0001/dumps/gameplay_settle
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_car_texture as bct  # noqa: E402
import nfs_lzss  # noqa: E402

ROM_SHA256 = bct.ROM_SHA256

# The routines this reading rests on, each pinned whole: first byte, end,
# SHA-256 of the bytes between, literal pool included.
ROUTINES = {
    "set_up": (0x10421C, 0x1042E0,
               "0676cf6b2e4e6c155384f06c91eeefd53ca5d778ef073ba0d48bbf982944bde5"),
    "draw": (0x104054, 0x10421C,
             "70dace6c5e9bab965bd39c920d60f203a3a1a7b5c1db2ecfb839d3d3cc497d8e"),
    "stage": (0x147E2C, 0x147E52,
              "59ea95d5ddbd2184b76f5f95520b7813715c4650c064210260009a3c8ce54f00"),
    "veneer": (0x142C48, 0x142C84,
               "5a60ec755aa5cf9d667573d71e2310ca0a59ae7ff09c3d4a877ea39f41173ebe"),
    "blitter": (0x14D8D4, 0x14D9F0,
                "d8311e4f95056964124f71f0fe8dbf631c85e0f90121cfb3a84e87fef0a2535e"),
    "gate": (0x10EE4C, 0x10EE70,
             "4798f7cf5d24b61d811570ae6b4468c2f7399d1018ee89f80bb223d80048084b"),
}

# Calls inside them: where the BL sits -> what it must reach.
CALLS = {
    0x10422A: 0x0810EE4C,   # set-up asks the gate
    0x104296: 0x08144CC8,   # allocates width * height of the rim's record
    0x1042A2: 0x0814752C,   # decodes the rim into the block
    0x1042B2: 0x08147E2C,   # stages it
    0x1042BA: 0x08104054,   # draws it once
    0x104072: 0x0810EE4C,   # draw asks the gate too
    0x1041EC: 0x08142C48,   # draw hands over to the blitter's veneer
}

# Literals the two routines load: where the word sits -> its value.
LITERALS = {
    0x1042D8: 0x08782BB8,   # set-up: the rim pairs of car 0
    0x1042DC: 0x0877C828,   # set-up: the placements
    0x10420C: 0x08782BB8,   # draw: the same pairs
    0x104210: 0x0877C828,   # draw: the same placements
    0x104214: 0x0814D8D4,   # draw: the blitter, as an offset into the copied code
    0x10EE68: 0x030058A0,   # gate: the race mode
}

CONTEXT = 0x030000C0
ENTITIES_AT = 0x3C
ENTITY = 0xA4
PLAYER_INDEX = 0x03000068
ENTITY_CAR_INDEX = 0x89
ENTITY_ATLAS = 0x84
ENTITY_CAR = 0x8C
CAR_RIM = 0xA4
CAR_ANGLE = 0xA8
PROFILES = 0x03005544
PROFILE_INDEX = 0x03005880
PROFILE_BYTES = 51
PROFILE_RIM = 5
RACE_MODE = 0x030058A0
NO_RIM_MODES = range(8, 13)
HEAP_MARGIN = 128           # bytes read on each side of the rim block
FRAMES = 1500               # watched after the walk to the race
DRAG_FRAMES = 300
TAP_HOLD = 6                # nfs_runtime.tap, spelt out so each frame is read
TAP_RELEASE = 10
NO_CAR = "no car"
ENDERS = {
    "rim": "the squares are the blit; something else wrote too",
    "other": "the squares are not the blit",
}


def thumb_call(rom: bytes, at: int) -> int:
    """The address a Thumb BL at ROM offset ``at`` reaches."""
    high, low = struct.unpack_from("<2H", rom, at)
    if high & 0xF800 != 0xF000 or low & 0xF800 != 0xF800:
        raise ValueError(f"no BL at 0x{at:06X}")
    offset = ((high & 0x7FF) << 12) | ((low & 0x7FF) << 1)
    if offset & 0x400000:
        offset -= 0x800000
    return 0x08000000 + at + 4 + offset


def routines(rom: bytes) -> dict:
    """Refuse a cartridge whose rim routines are not the ones read."""
    found = {}
    for name, (start, end, digest) in ROUTINES.items():
        got = hashlib.sha256(rom[start:end]).hexdigest()
        if got != digest:
            raise ValueError(f"the {name} routine at 0x{start:06X} is not the one read")
        found[name] = {"start_hex": f"0x{0x08000000 + start:08X}", "bytes": end - start}
    for at, target in CALLS.items():
        got = thumb_call(rom, at)
        if got != target:
            raise ValueError(f"the call at 0x{at:06X} reaches 0x{got:08X}, "
                             f"not 0x{target:08X}")
    for at, value in LITERALS.items():
        got = struct.unpack_from("<I", rom, at)[0]
        if got != value:
            raise ValueError(f"the literal at 0x{at:06X} is 0x{got:08X}, "
                             f"not 0x{value:08X}")
    return found


def part_table(rom: bytes) -> dict:
    """The shape of the part table and of the placements it names."""
    table, places = bct.PART_TABLE, bct.PLACEMENTS
    if places["start"] + places["count"] * places["record_size"] != table["start"]:
        raise ValueError("the placements do not end where the part table begins")
    named = Counter()
    counts = Counter()
    for car in range(table["cars"]):
        for pair in range(table["pairs"]):
            at = table["start"] + car * table["record_size"] + pair * 4
            count, first = struct.unpack_from("<2H", rom, at)
            if first + count > places["count"]:
                raise ValueError(f"car {car} pair {pair} names a placement past the table")
            counts[count] += 1
            for index in range(first, first + count):
                named[index] += 1
    if max(named) != places["count"] - 1:
        raise ValueError("the pairs do not reach the last placement")
    in_atlas = 0
    for index in range(places["count"]):
        x = struct.unpack_from("<h", rom, places["start"] + index * places["record_size"])[0]
        in_atlas += x >= 0
    return {
        "placements_hex": f"0x{places['start']:07X}",
        "placements": places["count"],
        "placements_with_a_place_in_the_atlas": in_atlas,
        "part_table_hex": f"0x{table['start']:07X}",
        "cars": table["cars"],
        "pairs_a_car": table["pairs"],
        "placements_named_once": sum(1 for n in named.values() if n == 1),
        "placements_named_twice": sorted(i for i, n in named.items() if n > 1),
        "placements_named_by_no_pair": [i for i in range(places["count"])
                                        if i not in named],
        "pairs_by_count": {str(k): v for k, v in sorted(counts.items())},
    }


def rim_census(rom: bytes) -> dict:
    """Every car, every rim choice: the asset and the two wheel squares."""
    cars = []
    assets = set()
    for car in range(bct.PART_TABLE["cars"]):
        wheels = set()
        chosen = []
        for choice in range(bct.PART_TABLE["rim_choices"]):
            place = bct.rim_placement(rom, car, choice)
            wheels.add(tuple(place["wheels"]))
            chosen.append(place["asset_id"])
        if len(wheels) != 1:
            raise ValueError(f"car {car}: the rim choices do not share one pair of wheels")
        if chosen != bct.RIM_ASSET_IDS:
            raise ValueError(f"car {car}: rim assets {chosen}")
        assets.update(chosen)
        first, second = next(iter(wheels))
        inset = bct.RIM_SIZE >> 3
        cars.append({"car": car, "wheels": [list(first), list(second)],
                     "rows_drawn": [first[1] + inset,
                                    first[1] + bct.RIM_SIZE - inset - 1]})
    designs = {}
    for asset_id in sorted(assets):
        entry = bct.asset_entry(rom, asset_id)
        payload, _ = nfs_lzss.decode(rom, entry["offset"])
        designs[asset_id] = bytes(payload)
    return {
        "rim_assets": sorted(assets),
        "distinct_designs": len(set(designs.values())),
        "in_the_first_census": sum(
            1 for a in assets if bct.asset_entry(rom, a)["offset"] in bct.RIM_STREAMS),
        "values_staged_outside_the_ramp": sorted(
            {v for payload in designs.values() for v in payload
             if not bct.RIM_KEY <= v <= 0x1F}),
        "cars": cars,
    }


def static_report(rom: bytes) -> dict:
    """Everything this probe says without running the game."""
    return {
        "routines": routines(rom),
        "no_rim_in_race_modes": [NO_RIM_MODES.start, NO_RIM_MODES.stop - 1],
        "part_table": part_table(rom),
        "rims": rim_census(rom),
    }


def squares(wheels) -> set[int]:
    """The atlas offsets the blit can write: both 30 x 30 squares."""
    inset = bct.RIM_SIZE >> 3
    side = bct.RIM_SIZE - 2 * inset
    found = set()
    for x, y in wheels:
        for row in range(y + inset, y + inset + side):
            start = row * bct.ATLAS_WIDTH + x + inset
            found.update(range(start, start + side))
    return found


def differing(a: bytes, b: bytes) -> list[int]:
    return [i for i, (p, q) in enumerate(zip(a, b)) if p != q]


def classify(before: bytes, after: bytes, drawn: bytes, inside: set[int]) -> str:
    """One change of the atlas against the blit that should explain it.

    ``exact``: the whole atlas is the blit. ``rim``: the two squares are, and
    something else wrote elsewhere. ``other``: the squares are not the blit.
    """
    if after == before:
        raise ValueError("no change to classify")
    if after == drawn:
        return "exact"
    if any(i in inside for i in differing(after, drawn)):
        return "other"
    return "rim"


class Reader:
    """The player's car in a running core, read without writing anything."""

    def __init__(self, core, rom: bytes):
        self.core = core
        self.rom = rom

    def word(self, address: int) -> int:
        return struct.unpack("<I", self.core.read(address, 4))[0]

    def state(self) -> dict | None:
        try:
            entity = (self.word(CONTEXT + ENTITIES_AT)
                      + ENTITY * self.word(PLAYER_INDEX))
            if not 0x02000000 <= entity < 0x02040000 - ENTITY:
                return None
            atlas = self.word(entity + ENTITY_ATLAS)
            car = self.word(entity + ENTITY_CAR)
            if not (0x02000000 <= atlas <= 0x02040000 - bct.ATLAS_BYTES
                    and 0x02000000 <= car < 0x02040000 - 0x100):
                return None
            rim = self.word(car + CAR_RIM)
            size = bct.RIM_SIZE * bct.RIM_SIZE
            if not (0x02000000 + HEAP_MARGIN <= rim
                    <= 0x02040000 - size - HEAP_MARGIN):
                return None
            profile = self.core.read(
                self.word(PROFILES) + PROFILE_BYTES * self.word(PROFILE_INDEX),
                PROFILE_BYTES)
            return {
                "car": self.core.read(entity + ENTITY_CAR_INDEX, 1)[0],
                "choice": struct.unpack_from("b", profile, PROFILE_RIM)[0],
                "angle": struct.unpack("<i", self.core.read(car + CAR_ANGLE, 4))[0] >> 8,
                "mode": self.word(RACE_MODE),
                "atlas": self.core.read(atlas, bct.ATLAS_BYTES),
                "rim": self.core.read(rim, size),
                "around": (self.core.read(rim - HEAP_MARGIN, HEAP_MARGIN),
                           self.core.read(rim + size, HEAP_MARGIN)),
            }
        except ValueError:
            return None


def watch(rom: bytes, image: Path, mode: str, frames: int) -> dict:
    """Run one race and hold every change of the atlas against the blit.

    ``attract`` is the race the title screen's first choices lead to, which
    drives itself; ``drag`` is the career's first drag event, accelerator
    held.

    Staging takes several frames -- the atlas alone is 51,200 bytes of LZSS
    -- so a count starts on the frame the car is settled: its rim block
    holds the staged asset, a rim is in the squares, and nothing outside
    them moved since the frame before. From there every change of the atlas
    must be the blit and nothing else. A change that is not ends the period
    and is kept with it; so does a frame with no car. The next settled frame
    starts another period.
    """
    import nfs_runtime as rt

    sine = bct.sine_table(rom)
    if mode == "attract":
        import probe_car_atlas_map as probe

        # The whole walk is watched, one frame at a time, so that the frame
        # on which the atlas is staged is among those read.
        core, _ = rt.open_core(image, "")
        schedule = []
        for _label, key, idle in probe.SCRIPT[:-1]:
            if key:
                schedule += [1 << rt.KEYS[key]] * TAP_HOLD + [0] * TAP_RELEASE
            schedule += [0] * idle
        schedule += [0] * frames
    elif mode == "drag":
        import drive_front_end as front
        import probe_far_rule as far

        core = far.standing_race(image)
        schedule = [1 << rt.KEYS[front.THROTTLE]] * frames
    else:
        raise ValueError(f"mode {mode!r} is neither attract nor drag")
    reader = Reader(core, rom)
    modes = Counter()
    stored_atlases: dict[int, bytes] = {}
    staged_rims: dict[int, bytes] = {}
    report = {"mode": mode, "frames": 0}
    periods = []
    count = None                 # the period being counted, once settled
    previous = None

    def close(ended_by=None):
        nonlocal count
        if count is not None:
            count["distinct_angles"] = len(count.pop("angles"))
            count["ended_by"] = ended_by
            periods.append(count)
        count = None

    for frame, keys in enumerate(schedule):
        rt.run_frames(core, 1, keys)
        report["frames"] += 1
        now = reader.state()
        place = None
        if now is not None:
            try:
                place = bct.rim_placement(rom, now["car"], now["choice"])
            except ValueError:
                place = None
        if place is None:
            close({"frame": frame, "kind": NO_CAR})
            previous = None
            continue
        inside = squares(place["wheels"])
        if now["car"] not in stored_atlases:
            stored_atlases[now["car"]], _ = bct.build(
                rom, bct.DEFAULT_BASE_LO, bct.DEFAULT_BASE_HI,
                bct.CAR_STREAMS[now["car"]])
        if place["asset_id"] not in staged_rims:
            payload, _ = nfs_lzss.decode(rom, place["offset"])
            staged_rims[place["asset_id"]] = bct.stage_rim(
                payload[:bct.RIM_SIZE * bct.RIM_SIZE])
        stored = stored_atlases[now["car"]]
        if count is None:
            away = differing(now["atlas"], stored)
            still = previous is not None and all(
                i in inside for i in differing(now["atlas"], previous["atlas"]))
            if (now["rim"] == staged_rims[place["asset_id"]] and still
                    and any(i in inside for i in away)):
                one, _ = bct.composite_rims(stored, now["rim"], place["wheels"],
                                            now["angle"], sine, now["around"])
                count = {
                    "settled": {
                        "frame": frame,
                        "car": now["car"],
                        "rim_choice": now["choice"],
                        "rim_asset": place["asset_id"],
                        "race_mode": now["mode"],
                        "atlas_bytes_unlike_the_cartridge": len(away),
                        "of_them_outside_the_two_squares":
                            sum(1 for i in away if i not in inside),
                        "squares_are_one_blit_over_the_cartridge_at_this_angle":
                            all(now["atlas"][i] == one[i] for i in inside),
                    },
                    "frames": 0, "changes_that_are_the_blit": 0, "angles": set(),
                    "changes_reading_outside_the_rim": 0,
                    "most_texels_read_outside": 0,
                    "changes_where_heap_bytes_reached_the_atlas": 0,
                }
            previous = now
            continue
        count["frames"] += 1
        count["angles"].add(now["angle"])
        modes[now["mode"]] += 1
        if now["atlas"] != previous["atlas"]:
            drawn, outside = bct.composite_rims(
                previous["atlas"], now["rim"], place["wheels"], now["angle"],
                sine, now["around"])
            kind = classify(previous["atlas"], now["atlas"], drawn, inside)
            if kind == "exact":
                count["changes_that_are_the_blit"] += 1
                if outside:
                    count["changes_reading_outside_the_rim"] += 1
                    count["most_texels_read_outside"] = max(
                        count["most_texels_read_outside"], outside)
                    bare, _ = bct.composite_rims(
                        previous["atlas"], now["rim"], place["wheels"],
                        now["angle"], sine)
                    count["changes_where_heap_bytes_reached_the_atlas"] += bare != drawn
            else:
                away = differing(now["atlas"], drawn)
                close({
                    "frame": frame,
                    "kind": ENDERS[kind],
                    "bytes": len(away),
                    "rows": [min(away) // bct.ATLAS_WIDTH,
                             max(away) // bct.ATLAS_WIDTH],
                    "values_written": sorted({now["atlas"][i] for i in away})[:16],
                })
        previous = now
    close()
    core.lib.retro_unload_game()
    core.lib.retro_deinit()
    report.update(summarise(periods))
    report["race_modes"] = {str(k): v for k, v in sorted(modes.items())}
    return report


def summarise(periods: list[dict]) -> dict:
    """The totals of a race's settled periods."""
    enders = Counter(p["ended_by"]["kind"] for p in periods if p["ended_by"])
    return {
        "periods": len(periods),
        "frames_in_them": sum(p["frames"] for p in periods),
        "changes_that_are_the_blit_and_nothing_else":
            sum(p["changes_that_are_the_blit"] for p in periods),
        "changes_that_ended_a_period": {k: v for k, v in sorted(enders.items())
                                        if k != NO_CAR},
        "changes_reading_outside_the_rim":
            sum(p["changes_reading_outside_the_rim"] for p in periods),
        "most_texels_read_outside":
            max((p["most_texels_read_outside"] for p in periods), default=0),
        "changes_where_heap_bytes_reached_the_atlas":
            sum(p["changes_where_heap_bytes_reached_the_atlas"] for p in periods),
        "periods_settled_as_one_blit_over_the_cartridge": sum(
            1 for p in periods
            if p["settled"]["squares_are_one_blit_over_the_cartridge_at_this_angle"]),
        "distinct_angles_in_the_longest": max(
            (p["distinct_angles"] for p in periods), default=0),
        "first_periods": periods[:4],
        "longest_periods": sorted(periods, key=lambda p: -p["frames"])[:3],
    }


def capture_report(rom: bytes, prefix: Path) -> dict:
    """A memory capture against one blit at the angle it holds.

    ``prefix`` names two dumps, ``<prefix>.ewram.bin`` and
    ``<prefix>.iwram.bin``. One blit over the stored atlas is not expected to
    reproduce the capture to the byte: what earlier angles drew is still
    there wherever the current angle draws nothing.
    """
    ewram = Path(f"{prefix}.ewram.bin").read_bytes()
    iwram = Path(f"{prefix}.iwram.bin").read_bytes()

    def read(address: int, length: int) -> bytes:
        region, base = (ewram, 0x02000000) if address >> 24 == 2 else (iwram, 0x03000000)
        if address >> 24 not in (2, 3) or address - base + length > len(region):
            raise ValueError(f"0x{address:08X} is not in the capture")
        return region[address - base:address - base + length]

    class Dump:
        pass

    dump = Dump()
    dump.read = read
    now = Reader(dump, rom).state()
    if now is None:
        raise SystemExit(f"no player car with a rim in {prefix}")
    place = bct.rim_placement(rom, now["car"], now["choice"])
    inside = squares(place["wheels"])
    stored, _ = bct.build(rom, bct.DEFAULT_BASE_LO, bct.DEFAULT_BASE_HI,
                          bct.CAR_STREAMS[now["car"]])
    payload, _ = nfs_lzss.decode(rom, place["offset"])
    drawn, outside = bct.composite_rims(stored, now["rim"], place["wheels"],
                                        now["angle"], bct.sine_table(rom),
                                        now["around"])
    unturned, _ = bct.composite_rims(stored, now["rim"], place["wheels"])
    left = differing(now["atlas"], drawn)
    return {
        "capture": str(prefix),
        "car": now["car"],
        "rim_choice": now["choice"],
        "rim_asset": place["asset_id"],
        "angle": now["angle"],
        "race_mode": now["mode"],
        "rim_block_is_the_staged_asset":
            now["rim"] == bct.stage_rim(payload[:len(now["rim"])]),
        "bytes_unlike_the_cartridge": len(differing(now["atlas"], stored)),
        "bytes_unlike_one_blit_at_the_captured_angle": len(left),
        "of_them_outside_the_two_squares": sum(1 for i in left if i not in inside),
        "bytes_unlike_one_blit_unturned": len(differing(now["atlas"], unturned)),
        "texels_read_outside_the_rim": outside,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--static", action="store_true",
                        help="read the cartridge only; no emulator")
    parser.add_argument("--capture", type=Path, default=None,
                        help="prefix of an .ewram.bin/.iwram.bin pair to hold "
                             "against one blit")
    parser.add_argument("--work-dir")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--frames", type=int, default=FRAMES)
    parser.add_argument("--modes", nargs="*", default=["attract", "drag"],
                        choices=["attract", "drag"])
    args = parser.parse_args(argv)

    rom = Path(args.rom).read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch.\n  expected {ROM_SHA256}\n  actual   {digest}")
    report = {"rom_sha256": digest, "cartridge": static_report(rom)}
    if args.capture:
        report["capture"] = capture_report(rom, args.capture)
    if args.static:
        print(json.dumps(report, indent=2))
        return 0
    if not args.work_dir or not args.output:
        parser.error("--work-dir and --output are needed unless --static")

    import probe_car_atlas_map as probe

    work = probe.resolve_work_dir(args.work_dir)
    image = work / "nfsu2_rims.gba"
    report["races"] = []
    try:
        for mode in args.modes:
            shutil.copyfile(args.rom, image)
            frames = args.frames if mode == "attract" else min(args.frames, DRAG_FRAMES)
            found = watch(rom, image, mode, frames)
            report["races"].append(found)
            print(f"{mode}: {found['periods']} settled periods, "
                  f"{found['changes_that_are_the_blit_and_nothing_else']} changes "
                  f"that are the blit and nothing else")
    finally:
        for leftover in work.glob("nfsu2_rims.*"):
            leftover.unlink()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "rim_blit.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("wrote", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
