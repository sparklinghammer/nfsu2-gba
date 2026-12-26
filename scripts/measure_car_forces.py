r"""Measure the forces of the cars' physics on a race run in an emulator.

``include/car_state.h`` gives the units of the forces, worked out from the routines. This starts one of the
custom races (``measure_car_physics.py``), drives the player's car through a few stretches (at rest, full
throttle, brakes, then lifted into the air and let go) and compares what it did with what the units say:

- ``weight``: what the four springs carry at rest over the car's weight; 1 is expected;
- ``pull``: how fast the car let go gains speed, in metres a game second squared; ``gBodyPull`` / 20 is expected;
- ``friction``: the speed gained or lost over what the tyres' slip gives; 1 is expected;
- ``braking``: the speed lost a game second from 100 to 40 km/h, in metres a second squared.

The car is lifted by writing its height in the emulator's memory: nothing else is changed.

Usage (PowerShell), from this project's root::

    $gbaPython -I scripts/measure_car_forces.py --rom $gbaRom

An **emulator** observation, not a console one; one car, one track, straight stretches only.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import statistics
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure_car_physics as physics  # noqa: E402

BODY_PULL, FRAMES_IN_AIR = 0x03006138, 0x03006480
VELOCITY_A_METRE = 640                  # a velocity's steps in a metre a second
SPEED_UNIT = 5692                       # a speed's in a kilometre an hour
TURNING = 40                            # an angular velocity past which the car is not going straight
BODY, BODY_PLACE_Y = 0x0E0, 0x0EC
WHEEL, WHEEL_BYTES = 0x1A4, 0x94
LIFT = 2 * 3 * 20480                    # six metres; y points down
KEYS = ("stage", "rate", "pull", "air", "mass", "velocity", "turning", "speed", "wheels")


def read_forces(block: bytes) -> dict:
    """What this needs of a ``struct CarState``."""
    if len(block) != physics.CAR_BYTES:
        raise ValueError(f"a car's state is {physics.CAR_BYTES} bytes, not {len(block)}")

    def word(at: int) -> int:
        return struct.unpack_from("<i", block, at)[0]

    mass = word(BODY)
    if mass <= 0:
        raise ValueError(f"no such mass: {mass}")
    wheels = []
    for number in range(4):
        at = WHEEL + WHEEL_BYTES * number
        wheels.append({"depth": word(at + 0x1C) + word(WHEEL + 0x78) - word(at + 0x10),
                       "stiffness": word(at + 0x68), "slip": word(at + 0x7C), "grip": word(at + 0x80)})
    return {"mass": mass, "velocity": [word(0x134 + 4 * k) for k in range(3)], "turning": word(0x174),
            "speed": word(0x05C), "wheels": wheels}


def springs(frame: dict) -> int:
    """The push of the four springs, without the dampers'."""
    return sum(wheel["stiffness"] * wheel["depth"] >> 8 for wheel in frame["wheels"])


def weight(frame: dict) -> float:
    """The car's weight in the same unit (34.1 newtons)."""
    return frame["pull"] * frame["mass"] / 2048


def seconds(frame: dict) -> float:
    """The frame's step, in game seconds."""
    return min(physics.STEP_HIGHEST, 65536 // frame["rate"]) / 65536


def tyres(frame: dict) -> float:
    """The tyres' hold on the car: a sixteenth of each one's slip, up to its grip."""
    total = 0.0
    for wheel in frame["wheels"]:
        push = max(0, wheel["stiffness"] * wheel["depth"] >> 8)
        most = min(0x4000, wheel["grip"] * push >> 8)
        total += min(math.sqrt(wheel["slip"] * 256), most) / 16
    return total


def ahead(frame: dict) -> float:
    """The speed over the ground, in metres a second."""
    return math.hypot(frame["velocity"][0], frame["velocity"][2]) / VELOCITY_A_METRE


def gained(frames: list[dict], value) -> float:
    """What a value gains a game second from the first of the frames to the last."""
    return (value(frames[-1]) - value(frames[0])) / sum(seconds(frame) for frame in frames[1:])


def measure(frames: list[dict]) -> dict:
    """The four figures of a run."""
    for frame in frames:
        missing = [key for key in KEYS if key not in frame]
        if missing:
            raise ValueError("a frame lacks " + ", ".join(missing))
    stages = {name: [frame for frame in frames if frame["stage"] == name]
              for name in ("rest", "go", "brake", "drop")}
    for name, part in stages.items():
        if len(part) < 3:
            raise ValueError(f"a run needs three frames at least of {name}")
    falling = []
    for frame in stages["drop"]:
        if falling and frame["air"] <= falling[-1]["air"]:
            break
        if frame["air"] > 0:
            falling.append(frame)
    if len(falling) < 3:
        raise ValueError("the car was not seen falling")
    done = said = 0.0
    for name in ("go", "brake"):
        for before, now in zip(stages[name], stages[name][1:]):
            if max(abs(before["turning"]), abs(now["turning"])) > TURNING or now["speed"] > 80 * SPEED_UNIT:
                continue                    # past it the air takes its share
            done += abs(ahead(now) - ahead(before))
            said += tyres(now) * 102.4 / now["mass"] * seconds(now)
    braking = [frame for frame in stages["brake"] if 40 <= frame["speed"] / SPEED_UNIT <= 100]
    if not said or len(braking) < 3:
        raise ValueError("the car did not go straight, or did not brake")
    return {"frames": len(frames),
            "weight": statistics.median(springs(frame) / weight(frame) for frame in stages["rest"]),
            "pull": gained(falling, lambda frame: frame["velocity"][1] / VELOCITY_A_METRE),
            "friction": done / said,
            "braking": -gained(braking, ahead)}


def watch(rom: Path) -> list[dict]:
    """The player's car after each frame the game draws, over the stretches."""
    import drive_career

    core, runtime = physics.open_race(rom)
    frames: list[dict] = []
    last, opened = None, False

    def word(at: int) -> int:
        return struct.unpack("<I", core.read(at, 4))[0]

    def car() -> int:
        return word(word(physics.PLAYER_ENTITY) + 0x8C)

    def run(stage: str, video_frames: int, key: str = "", slower: int = -1, faster: int = 1 << 30) -> None:
        nonlocal last, opened
        for _ in range(video_frames):
            runtime.run_frames(core, 1, 1 << runtime.KEYS[key] if key else 0)
            phase, race = word(physics.FRAME_PHASE), word(physics.RACE_PHASE)
            opened = opened or race != physics.RACE_RUNNING
            if not opened or race != physics.RACE_RUNNING or phase == last:
                continue
            last = phase
            frame = read_forces(core.read(car(), physics.CAR_BYTES))
            frame.update(stage=stage, rate=word(physics.FRAME_RATE), pull=word(BODY_PULL),
                         air=word(FRAMES_IN_AIR))
            frames.append(frame)
            if frame["speed"] <= slower or frame["speed"] >= faster:
                return

    for _ in range(4000):
        if frames:
            break
        run("start", 1)
    run("rest", 60)
    run("go", 600, "A", faster=120 * SPEED_UNIT)
    run("brake", 500, "B", slower=5 * SPEED_UNIT)
    run("still", 200)
    at = car() + BODY_PLACE_Y
    drive_career.poke(core, at, drive_career.peek(core, at) - LIFT)
    run("drop", 120)
    physics.close_race(core)
    return frames


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--rom", type=Path, required=True)
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory() as folder:       # the core writes its save beside the ROM
        rom = Path(folder) / "race.gba"
        shutil.copyfile(args.rom, rom)
        print(json.dumps(measure(watch(rom)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
