r"""Measure the units of the cars' physics on a race run in an emulator.

The routines give the physics' arithmetic, not its units. This starts one of the custom races
(``drive_front_end.py``), holds the accelerator, reads the player's car after each frame the game draws and
compares what it did with what ``include/car_state.h`` says:

- ``step``: the distance moved over the velocity times the frame's two steps (``Body_Step``); 1 is expected;
- ``rate``: ``gFrameRate`` over the frames really drawn a second; 25500 / 16384 = 1.556 is expected, the
  timer's ticks being 16384 a second (``game_frame.c``);
- ``tyre``: the radius, in metres, of the tyre that links the engine's turns to the speed shown;
- ``distance``: what the statistics add over the speed / 4096 of each frame; 1 is expected.

Usage (PowerShell), from this project's root::

    $gbaPython -I scripts/measure_car_physics.py --rom $gbaRom

An **emulator** observation, not a console one; one car, one track, no turn taken.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import math
import shutil
import statistics
import struct
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

VIDEO_RATE = 16777216 / 280896      # the console's frames a second
PLAYER_ENTITY, CONTEXT, RACE_PHASE, FRAME_PHASE, FRAME_RATE = (
    0x03005554, 0x030058AC, 0x03000058, 0x030057D8, 0x03005814)
RACE_RUNNING = 2
CAR_BYTES = 0x4F8
FIRST_FORWARD = 2                   # the gear
FAST = 300000                       # a speed past which the wheels no longer spin
STEP_HIGHEST = 0xC00
KEYS = ("frame", "rate", "place", "velocity", "speed", "engine", "gear", "ratio", "distance")


def read_car(block: bytes) -> dict:
    """What this needs of a ``struct CarState``."""
    if len(block) != CAR_BYTES:
        raise ValueError(f"a car's state is {CAR_BYTES} bytes, not {len(block)}")

    def word(at: int) -> int:
        return struct.unpack_from("<i", block, at)[0]

    gear = word(0x058)
    if not 0 <= gear < 8:
        raise ValueError(f"no such gear: {gear}")
    return {"place": [word(0x0E8 + 4 * k) for k in range(3)],
            "velocity": [word(0x134 + 4 * k) for k in range(3)],
            "speed": word(0x05C), "engine": word(0x054), "gear": gear, "ratio": word(0x420 + 4 * gear)}


def measure(frames: list[dict], speed_unit: int = 5692) -> dict:
    """The four figures of a run, each the median over its frames."""
    for frame in frames:
        missing = [key for key in KEYS if key not in frame]
        if missing:
            raise ValueError("a frame lacks " + ", ".join(missing))
    if len(frames) < 3:
        raise ValueError("a run needs three frames at least")
    steps, tyres = [], []
    for before, now in zip(frames, frames[1:]):
        moved = math.dist(before["place"], now["place"])
        velocity = math.hypot(*now["velocity"])
        if now["speed"] <= FAST or now["gear"] < FIRST_FORWARD or velocity == 0:
            continue
        step = min(STEP_HIGHEST, 65536 / now["rate"])
        steps.append(moved / (velocity * step * 2 / 4096))
        metres = now["speed"] / speed_unit / 3.6
        turns = now["engine"] / (now["ratio"] / 32768) / 60
        tyres.append(metres / (turns * 2 * math.pi))
    if not steps:
        raise ValueError("the car never went fast in a forward gear")
    seconds = (frames[-1]["frame"] - frames[0]["frame"]) / VIDEO_RATE
    drawn = (len(frames) - 1) / seconds
    added = sum(frame["speed"] >> 12 for frame in frames[1:])
    return {"frames": len(frames), "drawn": drawn, "step": statistics.median(steps),
            "rate": statistics.fmean(frame["rate"] for frame in frames) / drawn,
            "tyre": statistics.median(tyres),
            "distance": (frames[-1]["distance"] - frames[0]["distance"]) / added}


def open_race(rom: Path):
    """A core that runs the cartridge, left as one of the custom races is started, and the helpers."""
    import drive_front_end as front
    import decode_save as save
    import nfs_runtime as runtime
    import probe_car_atlas_map as garage

    image = front.plant(("w1", "w7", "h3", "bonus"), range(13))
    core, _ = runtime.open_core(rom, front.ROM_SHA256)
    lib = core.lib
    lib.retro_get_memory_data.restype = ctypes.c_void_p
    lib.retro_get_memory_data.argtypes = [ctypes.c_uint]
    lib.retro_get_memory_size.restype = ctypes.c_size_t
    lib.retro_get_memory_size.argtypes = [ctypes.c_uint]
    runtime.run_frames(core, 1)
    size = lib.retro_get_memory_size(front.SAVE_RAM)
    planted = bytearray(b"\xff" * size)
    planted[:save.IMAGE_BYTES] = save.file_order(image)
    ctypes.memmove(lib.retro_get_memory_data(front.SAVE_RAM), bytes(planted), size)
    garage.walk_script(core, None, "physics")
    for key, idle, hold in garage.GARAGE_WALK:
        if key:
            runtime.tap(core, key, hold=hold)
        runtime.run_frames(core, idle)

    with tempfile.TemporaryDirectory() as shots:
        if not front.Driver(core, runtime, Path(shots)).to_options(0, 1):
            raise RuntimeError("the race's options were not reached")
        runtime.tap(core, "A")
    return core, runtime


def close_race(core) -> None:
    core.lib.retro_unload_game()
    core.lib.retro_deinit()


def watch(rom: Path, video_frames: int) -> list[dict]:
    """The player's car after each frame the game draws, the accelerator held."""
    core, runtime = open_race(rom)

    def word(at: int) -> int:
        return struct.unpack("<I", core.read(at, 4))[0]

    frames, last, opened = [], None, False
    for number in range(video_frames):
        runtime.run_frames(core, 1, 1 << runtime.KEYS["A"])
        phase, race = word(FRAME_PHASE), word(RACE_PHASE)
        opened = opened or race != RACE_RUNNING     # the menu's world leaves the phase at RACE_RUNNING
        if not opened or race != RACE_RUNNING or phase == last:
            continue
        last = phase
        frame = read_car(core.read(word(word(PLAYER_ENTITY) + 0x8C), CAR_BYTES))
        frame.update(frame=number, rate=word(FRAME_RATE), distance=word(word(CONTEXT) + 0x2F0))
        frames.append(frame)
    close_race(core)
    return frames


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--frames", type=int, default=1200, help="video frames watched (default: 1200)")
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory() as folder:       # the core writes its save beside the ROM
        rom = Path(folder) / "race.gba"
        shutil.copyfile(args.rom, rom)
        print(json.dumps(measure(watch(rom, args.frames)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
