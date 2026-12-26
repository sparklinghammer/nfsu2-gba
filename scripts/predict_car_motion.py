r"""Predict a car's motion, frame by frame, with a model in metres, kilograms and newtons.

``measure_car_forces.py`` checks the forces on a straight line. This checks them in the turns, the engine's
torque, the inertia and the opponents' cars: it records a race run in an emulator, works out from each frame
what the next one should be, in real units only, and compares. The model is a car's physics written without
the game's fixed-point numbers, so it is also where to start from for a port.

For the player's car and for the opponents', each figure is the slope of what the car did over what the model
says (1 is expected) and how well the two go together (1 at best), over the frames without a contact (``hits``
counts those left out because another car's blow shows in the turning alone):

- ``ahead`` and ``side``: the speed gained along the car and across it;
- ``yaw``: the turning gained, which needs the inertia;
- ``slip``: each tyre's slip, against the one the game keeps;
- ``engine`` (the player's only): the speed the rims gain from the engine while the car is lifted off the
  ground, through its gears, which needs the torque.

Usage (PowerShell), from this project's root::

    $gbaPython -I scripts/predict_car_motion.py --rom $gbaRom

An **emulator** observation, not a console one; one track, the player's starting car and three opponents.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure_car_forces as forces  # noqa: E402
import measure_car_physics as physics  # noqa: E402
from race_recorder import PLAYER, Race  # noqa: E402

METRE, VELOCITY, TURNING, INERTIA = 20480, 640, 128, 75     # the game's steps in a unit of each
FORCE = 102400 / 3000                       # the newtons in a force's unit, 34.13
STIFFNESS, DAMPING = 2731, 171              # the newtons in a spring's unit (a metre) and a damper's (a m/s)
ANGLE = 2 * math.pi / 0x4000
HOLD = {False: 640 / 16 * FORCE, True: 640 / 8 * FORCE}     # newtons a metre a second of slip; the opponents'
RIM_STEP = {False: 128 * VELOCITY, True: 256 * VELOCITY}    # a spin's steps in a metre a second
RIM_MASS = {False: 85.3, True: 170.7}       # what a rim answers a force as, in kilograms
TYRE_MOST = 0x400 * FORCE                   # the player's tyre holds no more: 35 kN
OPPONENT_LIMIT = 0x8000 / VELOCITY          # an opponent's slides past this slip: 51 m/s
OPPONENT_DEPTH = 0x1590 / METRE             # its springs are always pressed by 27 cm
START_FRAMES = 199                          # up to it an opponent's rims answer as twice as heavy
# What the air takes a frame, over the speed's square: a share of the way from the car's place to its centre of
# mass, read as a speed (6.4 m/s ahead), where the speed itself was surely meant.
AIR = 80 * 80 * 4 / (65536 * 64 * 4096) * 0.2 * METRE / VELOCITY
YAW_DAMPING = 0x800 / 4096 * 16 * 4096      # over the inertia: the share of the turning taken a frame
YAW_SAMPLES = (0, 955, 1910, 2867, 3276, 3686, 4096, 0, 0, 0, 0, 0, 0)  # sYawDampingSamples, over 0x2000
RPM = 0x109A / 2 ** 30 / 6                  # the engine's turns for the sum of the spins / 256 and the ratio
WAY_OUT = 1000                              # the most the engine's speed changes by in a frame
HIT = 1.0                                   # a turning gained in a frame no tyre gives: another car hit this one
KEYS = ("stage", "phase", "rate", "air", "player", "cars")


def read_body(block: bytes) -> dict:
    """A ``struct CarState`` in metres, seconds, kilograms and radians; the wheels' spins are left as they are."""
    if len(block) != physics.CAR_BYTES:
        raise ValueError(f"a car's state is {physics.CAR_BYTES} bytes, not {len(block)}")

    def word(at: int) -> int:
        return struct.unpack_from("<i", block, at)[0]

    def vector(at: int, steps: float) -> list[float]:
        return [word(at + 4 * k) / steps for k in range(3)]

    mass, inertia, gear = word(0x0E0), word(0x18C), word(0x058)
    if mass <= 0 or inertia <= 0 or not 0 <= gear < 8:
        raise ValueError("no such car")
    wheels = []
    for number in range(4):
        at = forces.WHEEL + forces.WHEEL_BYTES * number
        wheels.append({"contact": vector(at + 0x0C, METRE), "offset": vector(at + 0x18, METRE),
                       "place": vector(at + 0x48, METRE), "spin": word(at + 0x64),
                       "stiffness": word(at + 0x68) * STIFFNESS, "damping": word(at + 0x6C) * DAMPING,
                       "share": word(at + 0x70) / 4096, "radius": word(at + 0x78) / METRE,
                       "slip": math.sqrt(word(at + 0x7C) * 256 % 2 ** 32) / VELOCITY, "grip": word(at + 0x80)})
    return {"mass": mass / 3, "inertia": inertia / INERTIA, "steering": word(0x02C),
            "throttle": word(0x030) / 32768, "braking": word(0x034), "engine": word(0x054), "gear": gear,
            "velocity": vector(0x134, VELOCITY), "turning": vector(0x170, TURNING),
            "axes": [vector(0x140 + 12 * k, 4096) for k in range(3)], "wheels": wheels,
            "spins": word(0x3F4), "ratio": [word(0x420 + 4 * k) / 32768 for k in range(8)],
            "scale": word(0x440) / 32768, "range": word(0x46C), "engineBrake": word(0x470),
            "boost": word(0x478) / 4096, "curve": [word(0x47C + 4 * k) for k in range(10)],
            "flags": word(0x460)}


def cross(a: list[float], b: list[float]) -> list[float]:
    return [a[1] * b[2] - b[1] * a[2], a[2] * b[0] - b[2] * a[0], a[0] * b[1] - b[0] * a[1]]


def turned(vector: list[float], axes: list[list[float]]) -> list[float]:
    """A vector of the car's own, in the world."""
    return [sum(vector[k] * axes[k][i] for k in range(3)) for i in range(3)]


def step_of(frame: dict) -> float:
    """The frame's step, in game seconds."""
    return min(physics.STEP_HIGHEST, 65536 // frame["rate"]) / 65536


def tyre(wheel: dict, point: list[float], across: list[float], load: float, seconds: float, opponent: bool,
         rim_mass: float) -> dict:
    """A tyre's force on the car, its slip and its rim's speed before that force.

    The rim's speed is known after the force only: the one before is the one that leads to it. A tyre pushes
    against its slip, by HOLD up to its grip."""
    after = wheel["spin"] / RIM_STEP[opponent]
    hold = HOLD[opponent]
    slides = opponent and wheel["slip"] > min(load / FORCE * wheel["grip"] / 64 / VELOCITY, OPPONENT_LIMIT)
    most = OPPONENT_LIMIT * hold / 2 if opponent else min(load * wheel["grip"] / 4096, TYRE_MOST)

    def push(rim: float) -> tuple[float, float, float]:
        x, z = point[0] + rim * across[2], point[2] - rim * across[0]
        slip = math.hypot(x, z)
        if slip == 0:
            return 0.0, 0.0, 0.0
        force = most if slides else slip * hold if opponent else min(slip * hold, most)
        return -x / slip * force, -z / slip * force, slip

    low, high = after - 100, after + 100
    for _ in range(50):
        rim = (low + high) / 2
        x, z, _slip = push(rim)
        if rim + (across[2] * x - across[0] * z) * seconds / rim_mass < after:
            low = rim
        else:
            high = rim
    x, z, slip = push(rim)
    return {"x": x, "z": z, "slip": slip, "rim": rim}


def predict(before: dict, now: dict, frame: dict, opponent: bool = False) -> dict:
    """What a car gains in a frame, worked out from the one before. From the new frame come what the driver
    does, the rims' speeds and, for the player's car, where its wheels touch."""
    seconds = step_of(frame)
    axes, velocity, turning = before["axes"], before["velocity"], before["turning"]
    angle = (now["steering"] >> (9 if opponent or now["gear"] == 0 else 8)) * ANGLE
    steered = turned([math.cos(angle), 0, -math.sin(angle)], axes)
    heavy = RIM_MASS[opponent] * (2 if opponent and frame["phase"] <= START_FRAMES else 1)
    x = z = torque = 0.0
    tyres = []
    for number in (0, 2) if opponent else range(4):
        wheel = now["wheels"][number]
        if wheel["slip"] == 0:
            continue                        # off the ground
        if opponent:
            arm = turned([0, wheel["place"][1], wheel["place"][2]], axes)
            arm[1] += wheel["radius"] - OPPONENT_DEPTH
            depth = OPPONENT_DEPTH
        else:
            arm = wheel["contact"]
            depth = wheel["offset"][1] + wheel["radius"] - wheel["contact"][1]
        point = [a + b for a, b in zip(velocity, cross(arm, turning))]
        load = wheel["stiffness"] * depth + wheel["damping"] * point[1] / (2 if opponent else 1)
        held = tyre(wheel, point, steered if number < 2 else axes[0], max(0.0, load), seconds, opponent, heavy)
        held["known"] = wheel["slip"]
        tyres.append(held)
        x += held["x"]
        z += held["z"]
        torque -= arm[2] * held["x"] - arm[0] * held["z"]
    gained = [x / before["mass"] * seconds, z / before["mass"] * seconds]
    yaw = torque / before["inertia"] * seconds
    if not opponent:
        air = AIR * sum(v * v for v in velocity)
        gained = [gained[0] - axes[2][0] * air, gained[1] - axes[2][2] * air]
        yaw -= turning[1] * yaw_damping(before)
    return {"velocity": gained, "yaw": yaw, "tyres": tyres}


def yaw_damping(car: dict) -> float:
    """The share of its turning the game takes off the player's car in a frame: only while it
    turns away from where it goes, past 15 degrees."""
    velocity, ahead = car["velocity"], car["axes"][2]
    drift = math.atan2(velocity[0], velocity[2]) - math.atan2(ahead[0], ahead[2])
    drift = (drift + math.pi) % (2 * math.pi) - math.pi
    if drift * car["turning"][1] <= 0:
        return 0.0
    at = abs(drift) / ANGLE / (0x2000 / 12)
    if not 1 <= at < len(YAW_SAMPLES) - 1:
        return 0.0                          # the curve's first stretch, 15 degrees, reads as its first sample
    low = int(at)
    sample = YAW_SAMPLES[low] + (YAW_SAMPLES[low + 1] - YAW_SAMPLES[low]) * (at - low)
    return YAW_DAMPING * sample / 4096 / (car["inertia"] * INERTIA)


def engine_gain(before: dict, now: dict) -> float:
    """The speed, in metres a second, the engine gives each rim in a frame (asm/player_car_drive.s)."""
    ratio = before["ratio"][before["gear"]]
    torque = read_curve(now) * now["boost"] * (0.5 if now["engine"] == now["range"] else 1)
    drive = now["throttle"] * torque * ratio * 32768 * 0.9 * now["scale"]
    drive += (0 if now["gear"] == 1 else -1 if now["gear"] else 1) * now["engineBrake"] * now["engine"]
    drive /= 1024
    out = (before["spins"] >> 8) * ratio * 32768 * RPM - before["engine"]
    if out > WAY_OUT:
        drive -= (out - WAY_OUT) * ratio * 32768 / 16 / 512
    elif out < -WAY_OUT:
        drive += (WAY_OUT - out) * ratio * 32768 / 16 / 512     # not -WAY_OUT - out: 2000 turns more
    return drive * now["wheels"][0]["share"] / RIM_STEP[False]


def read_curve(car: dict) -> float:
    """The engine's torque at its speed, in newton metres or so (car_curves.c)."""
    step = car["range"] >> 3
    place = car["engine"] // step
    if place > 8:
        return 0.0
    low, high = car["curve"][place], car["curve"][place + 1]
    return low + (high - low) * (car["engine"] - place * step) / step


def agreement(pairs: list[tuple[float, float]]) -> dict:
    """The slope of the second values over the first, and how well they go together."""
    said, both, done = (sum(a * a for a, _ in pairs), sum(a * b for a, b in pairs), sum(b * b for _, b in pairs))
    if len(pairs) < 3 or not said or not done:
        raise ValueError("too few frames that say something")
    return {"slope": both / said, "fit": both / math.sqrt(said * done)}


def compare(frames: list[dict]) -> dict:
    """The figures of a run, for the player's car and for the opponents' together."""
    for frame in frames:
        missing = [key for key in KEYS if key not in frame]
        if missing:
            raise ValueError("a frame lacks " + ", ".join(missing))
    found = {False: {}, True: {}}
    count, hits = {False: 0, True: 0}, {False: 0, True: 0}

    def note(opponent: bool, name: str, said: float, done: float) -> None:
        found[opponent].setdefault(name, []).append((said, done))

    for last, frame in zip(frames, frames[1:]):
        if last["phase"] + 1 != frame["phase"]:
            continue
        for number, (before, now) in enumerate(zip(last["cars"], frame["cars"])):
            opponent = number != frame["player"]
            if before["flags"] or now["flags"] or opponent and now["braking"]:
                continue                    # a contact, or an opponent that brakes: its speed is cut directly
            if not opponent and frame["air"]:
                if now["throttle"] > 0 and not now["braking"]:
                    note(False, "engine", engine_gain(before, now),
                         (now["wheels"][0]["spin"] - before["wheels"][0]["spin"]) / RIM_STEP[False])
                continue
            if math.hypot(*before["velocity"]) < 1:
                continue
            said = predict(before, now, frame, opponent)
            if abs(now["turning"][1] - before["turning"][1] - said["yaw"]) > HIT:
                hits[opponent] += 1
                continue
            done = [now["velocity"][k] - before["velocity"][k] for k in (0, 2)]
            count[opponent] += 1
            for name, axis in (("ahead", before["axes"][2]), ("side", before["axes"][0])):
                note(opponent, name, said["velocity"][0] * axis[0] + said["velocity"][1] * axis[2],
                     done[0] * axis[0] + done[1] * axis[2])
            note(opponent, "yaw", said["yaw"], now["turning"][1] - before["turning"][1])
            for held in said["tyres"]:
                note(opponent, "slip", held["slip"], held["known"])
    if not count[False] or not count[True]:
        raise ValueError("a run needs the player's car and an opponent's, moving")
    return {name: {"frames": count[opponent], "hits": hits[opponent],
                   **{figure: agreement(pairs) for figure, pairs in found[opponent].items()}}
            for name, opponent in (("player", False), ("opponents", True))}


# The stretches of the run: the video frames each lasts, the keys held, the speed (km/h) that ends it.
STRETCHES = (
    ("rest", 30, "", None), ("go", 400, "A", 60), ("left", 60, "A LEFT", None), ("right", 60, "A RIGHT", None),
    ("go", 200, "A", None), ("left", 50, "LEFT", None), ("right", 50, "RIGHT", None), ("go", 600, "A", 110),
    ("left", 60, "B LEFT", None), ("right", 60, "B RIGHT", None), ("stop", 200, "", None), ("go", 300, "A", 30),
)
HIGH = 30 * METRE                           # the car is then lifted by this, its throttle open


def watch(rom: Path, idle: int) -> list[dict]:
    """Every car after each frame the game draws, over the stretches above."""
    def state(race: Race) -> dict:
        return {"cars": [read_body(race.car(number)) for number in range(race.cars())]}

    with Race(rom, state) as race:
        race.start()
        for stage, video_frames, keys, speed in STRETCHES:
            race.run(stage, video_frames, keys, speed and (
                lambda done: math.hypot(*done["cars"][done["player"]]["velocity"]) * 3.6 > speed))
        at = race.car_at(race.word(PLAYER)) + forces.BODY_PLACE_Y
        race.poke(at, race.word(at) - HIGH)
        race.run("air", 60, "A")
        race.run("idle", idle)
        return race.frames


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--idle", type=int, default=1200,
                        help="video frames left to the opponents at the end (default: 1200)")
    args = parser.parse_args(argv)
    with tempfile.TemporaryDirectory() as folder:       # the core writes its save beside the ROM
        rom = Path(folder) / "race.gba"
        shutil.copyfile(args.rom, rom)
        print(json.dumps(compare(watch(rom, args.idle)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
