"""The player's car outside the console: from its state and the buttons held, its state a frame later.

A library of ``simulate_race.py``. It follows ``asm/player_car_drive.s``, ``car_frame.c``, ``car_wall_push.c``,
``gearbox.c``, ``nitrous.c`` and ``body_math.c`` step by step, in the game's own whole numbers and with what 32
bits keep of them, so a frame comes out as the console makes it, to the last unit. The names are those of
``include/car_state.h``, which gives the units.

``PlayerCar.read(entity, block)`` takes a car from a race's memory; ``drive(car, buttons, ...)`` moves it on by a
frame. A circuit, or a drag given its lanes (``Drag``, after ``ai_lanes.c`` and ``ai_steer.c``): there left and
right change lane, and the gears are changed by hand, the shift up judged (``shift_hint.c``). Or a drift: no
nitrous, rubber burnt from a lower slip. Nothing is one car's own: the handling record and the parts are read from
the state, so any of the eighteen cars, tuned or not.
"""

from __future__ import annotations

import math
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import game_tracks as tracks  # noqa: E402

ENTITY_BYTES, CAR_BYTES, HANDLING_BYTES = 0xA4, 0x4F8, 332
NONE = tracks.NONE

# The tables of the cartridge.
SINES, RECIPROCALS, HANDLING = 0x757738, 0x75B738, 0x784EC0     # sSineTable, sReciprocals, sCarHandling
YAW_DAMPING, REAR_GRIP, BUTTON_TESTS = 0x787100, 0x78713C, 0x78C238     # the two curves, sBitTests
HALF_TURN, FULL_TURN, RECIPROCAL_MOST = 0x2000, 0x4000, 0x2000
HANDLING_FIELDS = {"gears": 0x54, "driveFactor": 0x58, "idleSpeed": 0x68, "drag": 0x11C, "yawDamping": 0x148}
TESTS = 8                                   # a row of sBitTests, one a transmission
ACCELERATE, BRAKE, GEAR_DOWN, GEAR_UP, HANDBRAKE, NITROUS = 0, 1, 4, 5, 6, 7
KEY_RIGHT, KEY_LEFT = 0x10, 0x20

# The world.
WALL, WALL_LOW, OWN_GROUND = 0x1000, 0x4000, 0x20
WALL_REACH, CORNER_REACH, END_REACH = 100, 9999, 9999

# The car.
REVERSE, NEUTRAL, FIRST = 0, 1, 2
DRAG_ROWS = 3                               # in a drag the button tests are those three rows further on
AUTOMATIC = 0
STEP_MOST = 0xC00
STEER_STEP, STEER_MOST = 0xC800, 0x80000
THROTTLE_STEP, THROTTLE_MOST = 0x2000, 0x9999
CRAWLING = 0x2FFF                           # under it the brake engages reverse and the accelerator first
REV_STEP = 1000                             # the most the engine's speed changes by in a frame
LAUNCH_FRAMES, LAUNCH_SPEED, LAUNCH_REVS, LAUNCH_GRIP = 15, 0x800, 0x1387, 0x80
BOOST, NO_BOOST, BOOST_FALL, HALF_REVS = 0x1800, 0x1000, 0x80, 0x12B
SHIFT_DELAY = 5
ENGINE = 0x109A                             # the turns of the engine for the rims' speeds and the gear's ratio
STILL = 0x9F
SMOKING, DRIFT_SMOKING = 250000, 0x22551
TOUCHED, WALL_LEFT, WALL_RIGHT, FIND_LANE, AT_WALL = 0x01, 0x02, 0x04, 0x08, 0x10     # CAR_*
DEEP, GRIP_MOST, BUMP, SLOW = 0x8000, 0x4000, 0x3000, 0x1FFFF
HALVINGS = 6                                # of a move that loses the sector
HEIGHT_RANGE, NEAR = 0xFFFF, 0x300          # 3.2 m, and 5.5 m squared in steps of 20 cm
CENTRES, ENDS = 0xF42400, 0x33A900          # 15.6 m and 7.2 m over 16, squared
CAR_ENDS = (832, -576)                      # from the place, 65 cm ahead and 45 cm behind, over 16 (sCarEnds)
SHOCK_SPEED, SHOCK_PUSH = 0x1555, 0x3072
BOUNCE_MOST, BOUNCE_LEAST = 21, 17

# Where each field is: (offset, how many words); a name alone is a number, not a list.
CAR_FIELDS = {
    "steering": 0x02C, "throttle": 0x030, "braking": 0x034, "engineSpeed": 0x054, "gear": 0x058, "speed": 0x05C,
    "wheelAngle": 0x0A8, "shiftDelay": 0x0B4, "along": 0x0B8, "spinSum": 0x3F4, "driveScale": 0x440,
    "driveTimer": 0x444, "launch": 0x45C, "flags": 0x460, "upshiftSpeed": 0x464, "curveRange": 0x46C,
    "engineBrake": 0x470, "shiftSpeed": 0x474, "revBoost": 0x478, "laneReached": 0x4D8, "targetLane": 0x4DC,
    "nitrousLeft": 0x4E8, "unusedDownshiftSpeed": 0x468,
    "mass": 0x0E0, "inverseMass": 0x0E4, "inertia": 0x18C, "inverseInertia": 0x190}
CAR_LISTS = {
    "position": (0x0E8, 3), "turn": (0x100, 4), "momentum": (0x110, 3), "angularMomentum": (0x128, 3),
    "velocity": (0x134, 3), "orientation": (0x140, 9), "angularVelocity": (0x170, 3), "ratio": (0x420, 8),
    "centre": (0x450, 3), "curve": (0x47C, 10)}
BEFORE_CURVE = ("revBoost", "shiftSpeed", "engineBrake", "curveRange", "unusedDownshiftSpeed", "upshiftSpeed",
                "flags", "launch")          # the words in front of the curve, the nearest first
CAR_SMALL = {"lastButtons": (0x4C6, "H"), "nitrousDrain": (0x4EC, "H"), "nitrousPower": (0x4EE, "H"),
             "nitrous": (0x4F1, "B")}
WHEELS, WHEEL, WHEEL_BYTES = 4, 0x1A4, 0x94
WHEEL_FIELDS = {"spin": 0x64, "stiffness": 0x68, "damping": 0x6C, "driveShare": 0x70, "brakeForce": 0x74,
                "radius": 0x78, "slip": 0x7C, "gripFactor": 0x80, "sideGripBase": 0x84, "node": 0x90}
WHEEL_LISTS = {"offset": (0x18, 3), "place": (0x48, 3)}


# --- The console's arithmetic -----------------------------------------------------

def word(value: int) -> int:
    """What 32 bits keep of a number."""
    return (value + 2 ** 31) % 2 ** 32 - 2 ** 31


def part(value: int, by: int) -> int:
    """A division as the console makes it, towards zero."""
    return value // by if (value < 0) == (by < 0) else -(-value // by)


def times(a: int, b: int) -> int:
    """A product of two numbers of twelve bits of fraction (FX_MUL)."""
    return word(a * b) >> 12


def square_root(value: int) -> int:
    """The whole square root, at least 1 (Math_SquareRoot)."""
    return math.isqrt(value % 2 ** 32) or 1


def scaled(vector: list[int], by: int) -> list[int]:
    return [times(value, by) for value in vector]


def added(a: list[int], b: list[int]) -> list[int]:
    return [word(x + y) for x, y in zip(a, b)]


def less(a: list[int], b: list[int]) -> list[int]:
    return [word(x - y) for x, y in zip(a, b)]


def dot(a: list[int], b: list[int]) -> int:
    return word(sum(times(x, y) for x, y in zip(a, b)))


def cross(a: list[int], b: list[int]) -> list[int]:
    return [word(times(a[1], b[2]) - times(b[1], a[2])), word(times(a[2], b[0]) - times(b[2], a[0])),
            word(times(a[0], b[1]) - times(b[0], a[1]))]


def turned(vector: list[int], matrix: list[int]) -> list[int]:
    """A vector of the car's own, in the world (Math_MulVectorMatrix)."""
    return [word(sum(times(matrix[3 * row + column], vector[row]) for row in range(3))) for column in range(3)]


def arc_tangent(y: int, x: int) -> int:
    """The angle of (x, y), 0x4000 a turn, by a cubic (Math_ArcTangent)."""
    size = abs(y)
    if x >= 0:
        ratio, angle = part(word((x - size) * 0x8001), (x + size) or 1), 0x6488
    else:
        ratio, angle = part(word((x + size) * 0x8001), (size - x) or 1), 0x12D9A
    cube = word((word(ratio * ratio) >> 15) * ratio) >> 15
    angle += (word(cube * 0x1920) >> 15) - (word(0x7DA9 * ratio) >> 15)
    angle = word(0x1460 * angle) >> 16
    return -angle if y < 0 else angle


class Tables:
    """What the car's driving reads in the cartridge."""

    def __init__(self, rom: bytes) -> None:
        self.rom = rom
        self.sines = struct.unpack_from(f"<{HALF_TURN}h", rom, SINES)
        self.reciprocals = struct.unpack_from(f"<{RECIPROCAL_MOST + 1}i", rom, RECIPROCALS)
        self.yaw_damping, self.rear_grip = self.read_curve(YAW_DAMPING), self.read_curve(REAR_GRIP)

    def read_curve(self, at: int) -> tuple[int, int, int, tuple[int, ...]]:
        count, start, end, samples = struct.unpack_from("<4i", self.rom, at)
        # one sample past the last is read too: the game's test lets it
        return count, start, end, struct.unpack_from(f"<{count + 1}i", self.rom, samples - 0x08000000)

    def sine(self, angle: int) -> int:
        at = angle & (FULL_TURN - 1)
        return self.sines[at] if at < HALF_TURN else -self.sines[at - HALF_TURN]

    def cosine(self, angle: int) -> int:
        return self.sine(angle + FULL_TURN // 4)

    def reciprocal(self, value: int) -> int:
        """About 2^24 / value (Math_Reciprocal)."""
        size, shift = abs(value), 1
        while size > RECIPROCAL_MOST:
            size >>= 1
            shift += 1
        found = self.reciprocals[size >> 1] >> shift
        return -found if value < 0 else found

    def step(self, rate: int) -> int:
        """A frame's step, in 1/65536ths of the game's second, from gFrameRate."""
        return min(STEP_MOST, self.reciprocal(rate << 8))

    def handling(self, model: int) -> dict[str, int]:
        at = HANDLING + HANDLING_BYTES * model
        return {name: struct.unpack_from("<i", self.rom, at + offset)[0]
                for name, offset in HANDLING_FIELDS.items()}

    def held(self, transmission: int, test: int, buttons: int, pressed: int) -> bool:
        """Whether the buttons mean this control (BitTests_Match)."""
        mask, value, new, new_value = struct.unpack_from("<4H", self.rom,
                                                         BUTTON_TESTS + 8 * (TESTS * transmission + test))
        return buttons & mask == value and pressed & new == new_value


def read_samples(curve: tuple, x: int) -> int:
    """A curve read between two samples (Curve_Read)."""
    count, start, end, samples = curve
    step = part(end - start, count - 1)
    number = part(x - start, step)
    if number <= 0:
        return samples[0]
    if number >= count:
        return samples[count - 1]
    low = samples[number]
    return word(low + part(word((samples[number + 1] - low) * (x - number * step)), step))


# --- The world --------------------------------------------------------------------

class World:
    """A track's sectors and walls in the game's numbers. ``platforms`` are the moving parts of two districts."""

    def __init__(self, tables: Tables, sectors: list[dict], walls: list[dict],
                 platforms: dict | None = None) -> None:
        self.tables, self.sectors, self.walls = tables, sectors, walls
        self.edges = {wall["edge"]: {"floor": 0, "wall_top": 0, "flags": wall["flags"]}
                      for wall in walls if wall["edge"] != NONE}
        if platforms:
            self.set_platforms(platforms)
        self.planes = {sector["plane"]: self.floor_normal(number) for number, sector in enumerate(sectors)
                       if sector["plane"] != NONE}

    def set_platforms(self, platforms: dict) -> None:
        for edge, floor in platforms["floors"].items():
            self.edges[edge]["floor"] = floor
        for edge, top in platforms["walls"].items():
            self.edges[edge]["wall_top"] = top
        for edge in platforms["open"]:
            self.edges[edge]["flags"] &= ~(WALL | WALL_LOW)
        for edge in platforms["closed"]:
            self.edges[edge]["flags"] |= WALL

    def corners(self, number: int) -> list[dict]:
        sector = self.sectors[number]
        return self.walls[sector["first"]:sector["first"] + sector["count"]]

    def floor_normal(self, number: int) -> list[int]:
        """The slope of a floor raised by its corners (Sector_ComputeFloorNormal)."""
        corners = self.corners(number)

        def height(corner: dict) -> int:
            return corner["floor"] + (self.edges[corner["edge"]]["floor"] if corner["edge"] != NONE else 0)

        def normal(a: dict, b: dict, c: dict) -> list[int]:
            first = b["x"] - a["x"], height(b) - height(a), b["z"] - a["z"]
            last = c["x"] - a["x"], height(c) - height(a), c["z"] - a["z"]
            way = [(word(first[j] * last[k]) >> 9) - (word(first[k] * last[j]) >> 9)
                   for j, k in ((1, 2), (2, 0), (0, 1))]
            length = square_root(sum(value * value for value in way))
            return [part(word(value << 12), length) for value in way]

        found = normal(corners[0], corners[1], corners[-1])
        if len(corners) == 4:
            found = [a + b >> 1 for a, b in zip(found, normal(corners[2], corners[3], corners[1]))]
        return found

    def flags_of(self, wall: dict) -> int:
        return self.edges[wall["edge"]]["flags"] if wall["edge"] != NONE else wall["flags"]

    def holds(self, number: int, x: int, z: int) -> bool:
        """Whether a place, in whole units, is inside a sector (Render_PointInPolygon)."""
        corners = self.corners(number)
        before = corners[-1]
        for corner in corners:
            if word((x - before["x"]) * (corner["z"] - before["z"])
                    - (corner["x"] - before["x"]) * (z - before["z"])) < 0:
                return False
            before = corner
        return True

    def ways_out(self, number: int) -> list[int]:
        """The sectors across the open sides."""
        return [corner["child"] for corner in self.corners(number)
                if corner["child"] != NONE and not self.flags_of(corner) & WALL]

    def stands_for(self, number: int) -> int:
        sector = self.sectors[number]
        return sector["inner"] if not sector["floor"] and sector["inner"] != NONE else number

    def find_near(self, number: int, x: int, z: int) -> int:
        """The sector of a place: this one or one beside it (Render_FindSector)."""
        if self.holds(number, x, z):
            return number
        return next((self.stands_for(near) for near in self.ways_out(number) if self.holds(near, x, z)), NONE)

    def find_from(self, number: int, place: list[int]) -> int:
        """The same for a car's place, up to two sectors away (World_FindSectorFrom)."""
        x, z = place[0] >> 8, place[2] >> 8
        found = self.find_near(number, x, z)
        if found != NONE:
            return found
        return next((self.stands_for(far) for near in self.ways_out(number) for far in self.ways_out(near)
                     if self.holds(far, x, z)), NONE)

    def floor_of(self, number: int) -> dict:
        """The sector the ground is read from (Sector_GetGroundNode)."""
        sector = self.sectors[number]
        if not sector["floor"] and not sector["flags"] & OWN_GROUND and sector["inner"] != NONE:
            return self.sectors[sector["inner"]]
        return sector

    def ground(self, number: int, x: int, z: int) -> int:
        """The ground's height, in 1/256ths, under a place in whole units (Ground_GetHeight)."""
        sector = self.floor_of(number)
        corner = self.walls[sector["first"]]
        base = corner["floor"] + sector["height"]
        slope = [sector["normal_x"], sector["normal_y"], sector["normal_z"]]
        if sector["plane"] != NONE:
            slope = self.planes[sector["plane"]]
            base += self.edges[corner["edge"]]["floor"] if corner["edge"] != NONE else 0
        up = slope[1] or 1
        inverse = self.tables.reciprocals[abs(up)]
        fall = word((x - corner["x"]) * slope[0] + (z - corner["z"]) * slope[2])
        return word((fall * (inverse if up < 0 else -inverse) >> 16) + (base << 8))


# --- The car ------------------------------------------------------------------------

class PlayerCar:
    """The fields of ``struct CarState`` and of the car's entity that its driving reads and writes."""

    def __init__(self, fields: dict) -> None:
        self.__dict__.update(fields)

    @classmethod
    def read(cls, entity: bytes, block: bytes) -> PlayerCar:
        if len(entity) != ENTITY_BYTES or len(block) != CAR_BYTES:
            raise ValueError(f"a car is {ENTITY_BYTES} and {CAR_BYTES} bytes, not {len(entity)} and {len(block)}")

        def words(at: int, count: int) -> list[int]:
            return list(struct.unpack_from(f"<{count}i", block, at))

        fields: dict = {name: words(at, 1)[0] for name, at in CAR_FIELDS.items()}
        fields |= {name: words(at, count) for name, (at, count) in CAR_LISTS.items()}
        fields |= {name: struct.unpack_from("<" + form, block, at)[0] for name, (at, form) in CAR_SMALL.items()}
        fields["wheels"] = [
            {name: words(WHEEL + WHEEL_BYTES * number + at, 1)[0] for name, at in WHEEL_FIELDS.items()}
            | {name: words(WHEEL + WHEEL_BYTES * number + at, n) for name, (at, n) in WHEEL_LISTS.items()}
            for number in range(WHEELS)]
        fields |= {"place": list(struct.unpack_from("<3i", entity, 0x0C)), "model": entity[0x89],
                   "heading": struct.unpack_from("<i", entity, 0x2C)[0],
                   "sector": struct.unpack_from("<H", entity, 0x78)[0], "wall": None,
                   "segment": struct.unpack_from("<H", entity, 0x72)[0],
                   "point": struct.unpack_from("<h", entity, 0x92)[0]}
        if fields["mass"] <= 0 or not 0 <= fields["gear"] < 8 or fields["curveRange"] < 8:
            raise ValueError("no such car")
        return cls(fields)

    def smokes(self, limit: int = SMOKING) -> bool:
        """Whether its tyres slip by 12.5 m/s or so: they then burn rubber, and raise the dust. A drift has a
        lower limit, ``DRIFT_SMOKING``, some 9.4 m/s."""
        return sum(wheel["slip"] for wheel in self.wheels) >> 2 > limit

    def struck(self, by: str, how: int) -> None:
        """Told of what the car meets in a frame, in the game's order: "ground" with the wheels that touch it, "car"
        and "vehicle" with the shock's impulse, "wall" with whether one pushed it back. Nothing here; the sounds'
        model listens (race_sound_model.py)."""

    def update_velocities(self) -> None:
        self.velocity = scaled(self.momentum, self.inverseMass)
        self.angularVelocity = scaled(self.angularMomentum, self.inverseInertia)

    def torque_at(self, revs: int) -> int:
        """The engine's torque at a speed (Car_ReadCurve). Wheels that turn backwards, the car thrown back by a shock,
        give the gearbox a speed under zero: the words in front of the curve are then read as its samples."""
        step = self.curveRange >> 3
        number = part(revs, step)
        if number > 8:
            return 0
        low = self.sample(number)
        return word(low + part(word((self.sample(number + 1) - low) * (revs - number * step)), step))

    def sample(self, number: int) -> int:
        if number >= 0:
            return self.curve[number]
        if number < -len(BEFORE_CURVE):
            return self.centre[len(BEFORE_CURVE) + number]
        return getattr(self, BEFORE_CURVE[-1 - number])

    def revs_in(self, ratio: int) -> int:
        """The engine's speed that goes with the rims' in a gear."""
        return part(word(word((self.spinSum >> 8) * ENGINE) * ratio >> 30), 6)


def burn_nitrous(car: PlayerCar, rate: int) -> None:
    """A frame of it (Nitrous_Burn)."""
    if car.nitrous:
        share = part(part(600, part(rate << 6, 28)) << 16, 0x1500)
        car.nitrousLeft = max(0, car.nitrousLeft - part(car.nitrousDrain << 8, share))


def steer(car: PlayerCar, buttons: int) -> None:
    if buttons & KEY_LEFT:
        car.steering = min(car.steering, 0)
        car.steering -= STEER_STEP if car.steering > -STEER_MOST else 0
    elif buttons & KEY_RIGHT:
        car.steering = max(car.steering, 0)
        car.steering += STEER_STEP if car.steering < STEER_MOST else 0
    else:
        car.steering = 0


# --- A drag --------------------------------------------------------------------

LANE_TABLE = 0x78707C                       # sLanePositions: sixteen offsets across the path, in the plan's units
DRAG_LANES, IN_LANE, PUSH_BACK = 16, 128, 0x6400
LANE_MEMORY, LANE_BYTES = 0x030060F0, 0x84  # from gLanePositions to gOtherLaneBase
AHEAD, BASE, SIDE, OTHER = 0x4C, 0x6C, 0x70, 0x80   # their places from it
FRAMES_IN_AIR, SCREEN_RESULTS = 0x03006480, 0xB
SHIFT_NEAR = 199                            # how near the shifting point a shift up is good
GOOD_SHIFT, BAD_SHIFT = (0xC000, 300), (0xCCC, 150)     # the drive's scale, and for how many frames


@dataclass
class Drag:
    """A drag's lanes as Car_FindLanes leaves them at the start: where each of the sixteen lies across the axis the
    car drives along (``positions``), which axis is across (``base``, 0 or 2) and which along (``other``), the
    side's sign and the heading straight ahead; ``nearest`` gives the lane nearest to a car, from its offset
    across the path. ``air`` is gFramesInAir as the frame finds it, ``results`` whether the race shows its results:
    a gear is then no longer changed."""
    positions: list[int]
    base: int
    other: int
    side: int
    ahead: int
    nearest: Callable[[PlayerCar], int]
    air: int = 0
    results: bool = False

    @classmethod
    def read(cls, memory: bytes, nearest: Callable[[PlayerCar], int]) -> Drag:
        """From the bytes of the console's memory at LANE_MEMORY."""
        if len(memory) != LANE_BYTES:
            raise ValueError(f"the lanes are {LANE_BYTES} bytes, not {len(memory)}")
        base, other, side, ahead = (struct.unpack_from("<i", memory, at)[0] for at in (BASE, OTHER, SIDE, AHEAD))
        if {base, other} != {0, 2} or side not in (1, -1):
            raise ValueError("no drag's lanes")
        return cls(list(struct.unpack_from(f"<{DRAG_LANES}i", memory)), base, other, side, ahead, nearest)


def nearest_lane(offsets: tuple[int, ...], offset: int) -> int:
    """The lane whose offset is nearest; the first of two as near (ai_steer.c's NearestLane)."""
    return min(range(len(offsets)), key=lambda lane: (abs(word(offsets[lane] - offset)), lane))


def lane_distance(car: PlayerCar, drag: Drag) -> int:
    if not 0 <= car.targetLane < DRAG_LANES:
        raise ValueError(f"lane {car.targetLane} is outside the table")
    return word(drag.side * (car.position[drag.base] >> 8) - drag.positions[car.targetLane])


def steer_to_lane(car: PlayerCar, drag: Drag, buttons: int) -> int:
    """The car pushed towards its lane and turned straight ahead; left and right choose the lane (Car_SteerToLane).
    Answers what is added to the steering."""
    push, across, momentum = drag.side * 3 << 10, car.velocity, car.momentum
    if drag.air:
        car.targetLane = drag.nearest(car)
        return 0
    if car.flags & FIND_LANE and abs(across[drag.base]) <= 0x7FF:
        car.targetLane = drag.nearest(car)
        car.flags &= ~FIND_LANE
    if car.flags & TOUCHED:
        car.flags |= FIND_LANE
    if abs(across[drag.other]) <= 0x7FFF:
        push = push * abs(across[drag.other]) >> 15
    if car.flags & (WALL_LEFT | WALL_RIGHT):
        momentum[0] = word(momentum[0] - (momentum[0] >> 2))
        momentum[2] = word(momentum[2] - (momentum[2] >> 2))
        car.targetLane += drag.side if car.flags & WALL_LEFT else 0
        car.targetLane -= drag.side if car.flags & WALL_RIGHT else 0
    if abs(lane_distance(car, drag)) < IN_LANE:
        car.laneReached = car.targetLane
    if buttons & KEY_LEFT:
        car.targetLane -= car.targetLane >= car.laneReached and car.targetLane != 0
    elif buttons & KEY_RIGHT:
        car.targetLane += car.targetLane <= car.laneReached and car.targetLane < DRAG_LANES - 1
    distance, result = lane_distance(car, drag), 0
    if abs(distance) > IN_LANE:
        sign = 1 if distance > 0 else -1
        if car.steering * sign > 0:
            car.steering = 0
        if car.steering * sign > -0x800:
            result = -sign * PUSH_BACK
        momentum[drag.base] = word(momentum[drag.base] - sign * push)
        momentum[0] = word(momentum[0] - (momentum[0] >> 7))
        momentum[2] = word(momentum[2] - (momentum[2] >> 7))
    else:
        car.steering = 0
        momentum[drag.base] = word(momentum[drag.base] - (momentum[drag.base] >> 2))
    turn = word((car.heading >> 8) - drag.ahead)
    turn += FULL_TURN if turn < -HALF_TURN else -FULL_TURN if turn > HALF_TURN else 0
    if turn:
        car.angularMomentum[1] = word(car.angularMomentum[1] + (turn << 2))
    return result


def shift_hint(car: PlayerCar, gears: int, transmission: int) -> int:
    """How a shift up into this gear is judged (Car_GetShiftHint): -1 too soon, the throttle held with a manual
    box; 1 near the shifting point; 0 otherwise, and in first or past the top gear."""
    if car.gear <= NEUTRAL or car.gear > gears:
        return 0
    if transmission and car.throttle:
        return -1
    return int(abs(word(car.engineSpeed - car.shiftSpeed)) <= SHIFT_NEAR)


def set_gear(car: PlayerCar, gear: int, drag: Drag) -> None:
    if not drag.results:
        car.gear = gear


def shift_by_hand(car: PlayerCar, gears: int, transmission: int, drag: Drag, does: Callable[[int], bool]) -> None:
    """A drag's gears: down at once, up judged, with the drive's scale it earns."""
    if does(GEAR_DOWN):
        set_gear(car, max(REVERSE, car.gear - 1), drag)
    if does(GEAR_UP) and car.gear + 1 <= gears:
        gear = car.gear + 1
        set_gear(car, gear, drag)
        shift = shift_hint(car, gears, transmission)
        if shift == -1:
            car.driveScale, car.driveTimer = BAD_SHIFT
            set_gear(car, gear - 1, drag)
        elif shift == 1:
            car.driveScale, car.driveTimer = GOOD_SHIFT


def press_pedals(car: PlayerCar, automatic: bool, accelerates: bool, brakes: bool) -> None:
    """The throttle, the brakes and, with the automatic box, the choice between reverse and first."""
    crawls = abs(car.along) <= CRAWLING
    if automatic and car.gear == REVERSE:
        if accelerates:
            car.gear = FIRST if crawls else car.gear
            car.braking = 1
        car.throttle = car.throttle + THROTTLE_STEP if brakes and not car.braking else 0
        return
    if automatic and brakes and crawls and not accelerates:
        car.gear = REVERSE
    car.braking = int(brakes)
    car.throttle = car.throttle + THROTTLE_STEP if accelerates else 0


def slide(tables: Tables, car: PlayerCar, yaw_damping: int) -> None:
    """The car's heading against the way it goes: its turning damped, its rear tyres' grip lowered."""
    ahead = car.orientation[6:]
    slip = arc_tangent(car.velocity[0], car.velocity[2]) - arc_tangent(ahead[0], ahead[2])
    slip += -FULL_TURN if slip > HALF_TURN else FULL_TURN if slip < -HALF_TURN else 0
    yaw = car.angularVelocity[1] << 4
    if word(slip * yaw) > 0:
        damping = word(read_samples(tables.yaw_damping, abs(slip)) * (word(yaw_damping * yaw) >> 12)) >> 12
        car.angularMomentum[1] = word(car.angularMomentum[1] - damping)
    grip = read_samples(tables.rear_grip, word(abs(slip) * 0x733 + abs(yaw) * 0x8CD) >> 12)
    grip = (grip - 0x1000 >> 1) + 0x1000
    for wheel in car.wheels[:2]:
        wheel["gripFactor"] = wheel["sideGripBase"]
    for wheel in car.wheels[2:]:
        wheel["gripFactor"] = word(car.wheels[2]["sideGripBase"] * grip) >> 12


def prepare_launch(car: PlayerCar, speed: int) -> None:
    """What the engine's speed in neutral gives once in gear: tyres that slip, or half as much force again."""
    if car.gear == NEUTRAL:
        car.launch = LAUNCH_FRAMES if car.engineSpeed == car.curveRange else 0
        if not car.launch:
            half = abs((car.curveRange >> 1) - car.engineSpeed) <= HALF_REVS
            car.revBoost = BOOST if half else NO_BOOST
    elif car.launch:
        if speed > LAUNCH_SPEED or car.engineSpeed <= LAUNCH_REVS:
            car.launch = 0
        else:
            car.launch -= 1
            for wheel in car.wheels:
                wheel["gripFactor"] = LAUNCH_GRIP


def run_engine(car: PlayerCar, handling: dict[str, int], ratio: int) -> int:
    """The engine's speed, then its force on the wheels."""
    car.throttle = min(car.throttle, THROTTLE_MOST)
    rise = car.revs_in(ratio) - car.engineSpeed if ratio else (car.throttle << 1) - 300
    given_back = 0
    if rise > REV_STEP:
        given_back = word((rise - REV_STEP) * (-ratio >> 4)) >> 9
    elif rise < -REV_STEP:                      # 1000 - rise: 2000 turns more than what is over
        given_back = -(word((REV_STEP - rise) * (-ratio >> 4)) >> 9)
    car.engineSpeed += max(-REV_STEP, min(REV_STEP, rise))
    car.engineSpeed = max(min(car.engineSpeed, car.curveRange), handling["idleSpeed"])
    car.revBoost -= BOOST_FALL if car.revBoost > NO_BOOST else 0
    torque = word(car.torque_at(car.engineSpeed) * car.revBoost)
    torque >>= 13 if car.engineSpeed == car.curveRange else 12
    if car.nitrous:
        torque = word(torque * car.nitrousPower) >> 12
    force = (word(car.throttle * torque) * ratio >> 15) * handling["driveFactor"] >> 15
    force = word(force * car.driveScale >> 15)
    brake = word(car.engineBrake * car.engineSpeed)
    force = word(force - brake if car.gear > NEUTRAL else force + brake if car.gear <= REVERSE else force)
    return word((force >> 10) + given_back)


def slowed(spin: int, by: int) -> int:
    """A rim's speed brought nearer to nothing."""
    return max(0, spin - by) if spin >= 0 else min(0, spin + by)


def turn_wheels(car: PlayerCar, force: int, handbrake: bool) -> None:
    if handbrake:
        for wheel in car.wheels[2:]:
            wheel["spin"] = slowed(wheel["spin"], wheel["brakeForce"] << 2)
    for wheel in car.wheels:
        wheel["spin"] = word(wheel["spin"] + (word((wheel["driveShare"] >> 4) * force) >> 8))
        if car.braking:
            wheel["spin"] = slowed(wheel["spin"], wheel["brakeForce"])


def run_wheel(world: World, car: PlayerCar, wheel: dict, across: list[int], step: int) -> int:
    """A wheel on its ground: what it pushes, holds and turns the body by. Its depth in the ground."""
    radius = car.wheels[0]["radius"]            # the first wheel's for the four, as the cartridge has it
    wheel["slip"] = 0
    offset = wheel["offset"] = turned(wheel["place"], car.orientation)
    x, z = car.position[0] + offset[0] >> 8, car.position[2] + offset[2] >> 8
    under = world.find_near(car.sector, x, z)
    wheel["node"] = car.sector if under == NONE else under
    depth = car.position[1] + offset[1] + radius - world.ground(wheel["node"], x, z)
    if depth > DEEP:
        wheel["node"] = car.sector
        depth = car.position[1] + offset[1] + radius - world.ground(car.sector, x, z)
    if depth <= 0:
        return depth
    contact = [offset[0], offset[1] + radius - depth, offset[2]]
    if "contact" in wheel:                      # kept by a car read with its contacts (opponent_model.Car)
        wheel["contact"] = contact
    velocity = added(car.velocity, cross(contact, car.angularVelocity))
    floor = world.floor_of(wheel["node"])
    normal = [floor["normal_x"], floor["normal_y"], floor["normal_z"]]
    if normal[1] < 0:
        normal = [-value for value in normal]
    normal[1] = normal[1] or 0x1000
    damping = wheel["damping"] - (0 if velocity[1] > 0 else 10)
    push = max(0, word((word(wheel["stiffness"] * depth) >> 8) + (word(damping * dot(velocity, normal)) >> 7)))
    force = [0, -push, 0]
    rim = wheel["spin"] >> 7
    slip = [velocity[0] + times(rim, across[2]), velocity[2] + times(-across[0], rim)]
    squared = word(slip[0] * slip[0] + slip[1] * slip[1])
    if squared:
        wheel["slip"] = squared >> 8
        grip = min(GRIP_MOST, word(wheel["gripFactor"] * push) >> 8)
        if squared > grip * grip:
            inverse = world.tables.reciprocal(square_root(squared))
            force[0], force[2] = (times(times(value, inverse), -(grip >> 4)) for value in slip)
        else:
            force[0], force[2] = (-value >> 4 for value in slip)
        held = times(across[2], force[0]) + times(-across[0], force[2])
        wheel["spin"] = word(wheel["spin"] + (word(held * step) >> 1))
    force = scaled(force, step)
    car.momentum = added(car.momentum, force)
    car.angularMomentum = less(car.angularMomentum, cross(contact, force))
    return depth


def run_physics(world: World, car: PlayerCar, step: int) -> None:
    """The four wheels on the track (Car_RunPhysics)."""
    ground = world.ground(car.sector, car.position[0] >> 8, car.position[2] >> 8)
    if car.position[1] - ground > 0x800 and car.velocity[1] > 0:
        car.momentum[1] = word(car.momentum[1] - car.velocity[1])
        car.velocity[1] = times(car.momentum[1], car.inverseMass)
    body = car.orientation
    angle = car.steering >> (9 if car.gear == REVERSE else 8)
    cosine, sine = world.tables.cosine(angle) >> 2, -world.tables.sine(angle) >> 2
    steered = [word(body[k] * cosine + body[6 + k] * sine) >> 12 for k in range(3)]
    car.spinSum = 0
    depths = []
    for number, wheel in enumerate(car.wheels):
        depths.append(run_wheel(world, car, wheel, steered if number < 2 else body[:3], step))
        car.spinSum = word(car.spinSum + wheel["spin"])
    car.update_velocities()
    car.struck("ground", sum(depth > 0 for depth in depths))
    if max(depths) - min(depths) > BUMP and car.speed <= SLOW:
        car.wall = car.wall or wall_ahead(world, car)
        if car.wall:
            car.momentum[0] = word(car.momentum[0] + (car.wall["normal_x"] >> 2))
            car.momentum[2] = word(car.momentum[2] + (car.wall["normal_z"] >> 2))


def right_itself(car: PlayerCar) -> None:
    """A car that leans too far is turned back."""
    up = car.orientation[3:6]
    if up[1] <= 0xF7F:
        way = cross(up, [0, -0x1000, 0])
        back = times(dot(way, car.angularMomentum), 0x1100) - (0x4000 if up[1] <= 0xDFF else 0)
        car.angularMomentum = added(car.angularMomentum, scaled(way, -back))


def sides_under_wheels(world: World, car: PlayerCar) -> list[tuple[list[dict], int]]:
    """The sectors under the wheels that are not the car's, and the side each has against it."""
    seen, found = [car.sector, 0, 0, 0, 0], []
    for wheel in car.wheels:
        at = next(k for k, number in enumerate(seen) if number in (0, wheel["node"]))
        if seen[at]:                            # a 0 ends the list, and is taken for sector 0 too
            continue
        seen[at] = wheel["node"]
        corners = world.corners(wheel["node"])
        side = next((k for k, corner in enumerate(corners) if corner["child"] == car.sector), None)
        if side is not None:
            found.append((corners, side))
    return found


def wall_distance(wall: dict, x: int, z: int) -> int:
    return word(wall["normal_x"] * (x - wall["x"]) + wall["normal_z"] * (z - wall["z"])) >> 12


def three_ahead(car: PlayerCar) -> tuple[int, int]:
    return tuple(car.place[k] + 3 * car.orientation[6 + k] >> 8 for k in (0, 2))


def wall_ahead(world: World, car: PlayerCar) -> dict | None:
    """The low wall a wheel has climbed (Car_FindWallAhead)."""
    x, z = three_ahead(car)
    for corners, side in sides_under_wheels(world, car):
        if world.flags_of(corners[side]) & WALL_LOW and wall_distance(corners[side], x, z) <= WALL_REACH:
            return corners[side]
    return None


def bounce(car: PlayerCar, normal: tuple[int, int]) -> bool:
    """The car pushed back along a wall's normal, when it goes into it (Car_BounceAtPoint): whether it did."""
    arm = [word(car.place[axis] + value * 4 - car.position[axis]) for axis, value in zip((0, 2), normal)]
    turning = car.angularMomentum[1] >> 4
    velocity = [word((word(-arm[1] * turning) >> 14) + car.velocity[0]),
                word((word(arm[0] * turning) >> 14) + car.velocity[2])]
    along = sum(word(n * v) >> 6 for n, v in zip(normal, velocity))
    if along >= 0:
        return False
    factor = max(-25, min(-16, word(-word(along * 418 + 0x19D10000)) >> 24))
    impulse = word(along * factor) >> 10
    push = [times(value, impulse) for value in normal]
    car.flags |= AT_WALL
    if abs(normal[1]) <= 0x7FF:
        car.flags |= WALL_LEFT if normal[0] > 0 else WALL_RIGHT
    car.momentum[0] = word(car.momentum[0] + push[0])
    car.momentum[2] = word(car.momentum[2] + push[1])
    car.angularMomentum[1] = word(car.angularMomentum[1] + (word(arm[1] * push[0] - arm[0] * push[1]) >> 12))
    car.update_velocities()
    return True


def past_its_end(wall: dict, end: dict, x: int, z: int) -> bool:
    """Whether a place is beside the stretch of a wall and not near one of its ends."""
    for here, there in ((wall, end), (end, wall)):
        dx, dz = x - here["x"], z - here["z"]
        if dx * (there["x"] - here["x"]) + dz * (there["z"] - here["z"]) < 0:
            return dx * dx + dz * dz > END_REACH
    return False


def hit_walls(world: World, car: PlayerCar) -> bool:
    """The walls of the car's sector, then the corners of those under its wheels (Car_HitWalls): whether one
    pushed it back, which in a drift loses the points."""
    x, z = three_ahead(car)
    corners = world.corners(car.sector)
    car.wall, hit = None, False
    for number, end in enumerate(corners):
        wall = corners[number - 1]
        flags = world.flags_of(wall)
        top = wall["wall_top"] + (world.edges[wall["edge"]]["wall_top"] if wall["edge"] != NONE else 0)
        if not flags & WALL and not (flags & WALL_LOW and car.place[1] >> 8 > top):
            continue
        if wall_distance(wall, x, z) > WALL_REACH or past_its_end(wall, end, x, z):
            continue
        if flags & WALL_LOW:
            car.wall = wall
        hit |= bounce(car, (wall["normal_x"], wall["normal_z"]))
    for corners, side in sides_under_wheels(world, car):
        after = (side + 1) % len(corners)
        for stretch, corner in ((side - 1, side), (after, after)):
            if not world.flags_of(corners[stretch]) & WALL:
                continue
            dx, dz = (car.place[0] >> 8) - corners[corner]["x"], (car.place[2] >> 8) - corners[corner]["z"]
            if dx * dx + dz * dz <= CORNER_REACH:
                distance = square_root(dx * dx + dz * dz)
                hit |= bounce(car, (part(dx << 12, distance), part(dz << 12, distance)))
    return hit


def closes_in(start: tuple[int, int], end: tuple[int, int], limit: int) -> bool:
    """Whether two points come within a squared distance in a step: the way from one to the other as it starts
    and as it ends."""
    move = end[0] - start[0], end[1] - start[1]
    if word(start[0] * move[0] + start[1] * move[1]) > 0:
        return False                            # moving apart
    along = word(end[0] * move[0] + end[1] * move[1])
    if along >= 0:
        squared = word(move[0] * move[0] + move[1] * move[1])
        if not squared:
            return False
        length = square_root(squared)
        back = part(along, length)
        end = end[0] - part(word(back * move[0]), length), end[1] - part(word(back * move[1]), length)
    return word(end[0] * end[0] + end[1] * end[1]) < limit


def paths_cross(car: PlayerCar, other: PlayerCar, step: int) -> bool:
    """Whether the car and another touch in a step: their middles, then each end of one and each of the other."""
    starts = [(body.place[0] >> 4, body.place[2] >> 4) for body in (car, other)]
    ends = [tuple((word(body.velocity[axis] * step) >> 16) + at for axis, at in zip((0, 2), start))
            for body, start in zip((car, other), starts)]
    start, end = ((b[0] - a[0], b[1] - a[1]) for a, b in (starts, ends))
    if not closes_in(start, end, CENTRES):
        return False
    arms = [[(times(body.orientation[6], far), times(body.orientation[8], far)) for far in CAR_ENDS]
            for body in (car, other)]
    ways = [(theirs[0] - mine[0], theirs[1] - mine[1]) for mine in arms[0] for theirs in arms[1]]
    return any(closes_in((start[0] + way[0], start[1] + way[1]), (end[0] + way[0], end[1] + way[1]), ENDS)
               for way in ways)


def shock(car: PlayerCar, other: PlayerCar) -> None:
    """What the car and another give each other when they close (Car_Collide)."""
    way = [other.place[axis] - car.place[axis] >> 2 for axis in (0, 2)]
    length = square_root(way[0] * way[0] + way[1] * way[1])
    normal = [part(word(value << 14), length) >> 8 for value in way]
    middle = [car.place[axis] + other.place[axis] >> 1 for axis in (0, 2)]
    arms, speeds = [], []
    for body in (other, car):
        arm = [middle[0] - body.position[0], middle[1] - body.position[2]]
        arms.append(arm)
        # the turning counts for a hundredth of what it should; seen with the arm first, its sign is as here
        turning = word(arm[1] * -body.angularVelocity[1]) >> 14, word(arm[0] * body.angularVelocity[1]) >> 14
        speeds.append([turn + (word(body.velocity[axis] * SHOCK_SPEED) >> 8)
                       for turn, axis in zip(turning, (0, 2))])
    along = sum(word(n * (a - b)) >> 6 for n, a, b in zip(normal, *speeds))
    if along >= 0:
        return
    factor = max(-BOUNCE_MOST, min(-BOUNCE_LEAST, -(along + 0x20000 >> 15) - 17))
    impulse = word(factor * along) >> 4
    push = [word((word(impulse * n) >> 6 + 4) * SHOCK_PUSH) >> 14 for n in normal]
    cut = [value >> 24 for value in push]       # to its sign: one towards + turns neither car
    for body, arm, sign in zip((other, car), arms, (1, -1)):
        body.velocity[0] = word(body.velocity[0] + sign * push[0])
        body.velocity[2] = word(body.velocity[2] + sign * push[1])
        body.angularMomentum[1] = word(body.angularMomentum[1] - sign * (arm[1] * cut[0] - arm[0] * cut[1]))
        body.momentum = scaled(body.velocity, body.mass)
        body.flags |= TOUCHED
        body.struck("car", impulse)


def meet_cars(car: PlayerCar, others: list[PlayerCar], step: int) -> None:
    """The cars after this one (Car_MeetFollowingCars). Once one is touched, every near one after it is too."""
    touched = False
    for other in others:
        dx, dz = (car.place[axis] - other.place[axis] >> 12 for axis in (0, 2))
        if abs(car.place[1] - other.place[1]) > HEIGHT_RANGE or dx * dx + dz * dz > NEAR:
            continue
        touched = touched or paths_cross(car, other, step)
        if touched:
            shock(car, other)


def take_push(car: PlayerCar, push: tuple[int, int], turn: int) -> None:
    """What a vehicle gives the car once it has moved (Car_PushBody)."""
    car.momentum[0] = word(car.momentum[0] + push[0])
    car.momentum[2] = word(car.momentum[2] + push[1])
    car.angularMomentum[1] = word(car.angularMomentum[1] - turn)
    car.update_velocities()
    car.flags |= TOUCHED


def move_body(tables: Tables, car: PlayerCar, step: int) -> None:
    """The body moved on by a step, and turned (Body_Step)."""
    car.position = added(car.position, scaled(car.velocity, step))
    bx, by, bz = (value >> 1 for value in car.angularVelocity)
    ax, ay, az, aw = car.turn
    spin = [times(aw, bx) + times(ax, 0) + times(ay, bz) - times(az, by),
            times(aw, by) + times(ay, 0) + times(az, bx) - times(ax, bz),
            times(aw, bz) + times(az, 0) + times(ax, by) - times(ay, bx),
            times(aw, 0) - times(ax, bx) - times(ay, by) - times(az, bz)]
    turn = added(car.turn, scaled(spin, step))
    length = square_root(sum(times(value, value) for value in turn) << 12)
    x, y, z, w = car.turn = scaled(turn, tables.reciprocals[length >> 1] >> 1)
    xx, xy, xz = (times(x, 2 * value) for value in (x, y, z))
    yy, yz, zz = times(y, 2 * y), times(y, 2 * z), times(z, 2 * z)
    wx, wy, wz = (times(w, 2 * value) for value in (x, y, z))
    car.orientation = [0x1000 - (yy + zz), xy - wz, xz + wy, xy + wz, 0x1000 - (xx + zz), yz - wx,
                       xz - wy, yz + wx, 0x1000 - (xx + yy)]
    car.update_velocities()


def settle_place(world: World, car: PlayerCar, before: list[int], sector: int) -> list[int]:
    """The car's own place from its body's. A move that leaves the track, or falls on another sector more than
    1.6 m below, is halved until it does not. The way from the place to the body's centre is given back."""
    from_body = turned([0, *car.centre[1:]], car.orientation)
    car.place = less(car.position, from_body)
    car.sector = world.find_from(car.sector, car.place)
    if car.sector != NONE:
        if car.sector == sector:
            return from_body
        ground = world.ground(car.sector, car.position[0] >> 8, car.position[2] >> 8)
        if word(car.position[1] - ground) <= DEEP:
            return from_body
    lost = car.sector == NONE
    move = less(car.place, before)
    for _ in range(HALVINGS):
        if car.sector != NONE if lost else car.sector == sector:
            break
        move = scaled(move, 0x800)
        car.place = added(move, before)
        car.sector = world.find_from(sector, car.place)
    car.position = added(car.place, from_body)
    if car.sector == NONE:
        car.sector = sector
    return from_body


def shift_gears(car: PlayerCar, gears: int) -> None:
    """The automatic box (Gearbox_Shift)."""
    if car.shiftDelay > 0 or car.launch and car.gear != NEUTRAL:
        return
    if car.gear == NEUTRAL or car.gear != REVERSE and car.engineSpeed >= car.upshiftSpeed and car.gear < gears:
        car.gear += 1
    elif car.gear > FIRST:
        lower, ratio = car.ratio[car.gear - 1], car.ratio[car.gear]
        if word(car.torque_at(car.engineSpeed) * ratio) < word(car.torque_at(car.revs_in(lower)) * lower):
            car.gear -= 1
    car.shiftDelay = SHIFT_DELAY


def drive(world: World, car: PlayerCar, buttons: int, transmission: int, rate: int, pull: int,
          others: list[PlayerCar] = (), drag: Drag | None = None, drift: bool = False,
          exiting: bool = False) -> bool:
    """A frame of the player's car (PlayerCar_Drive). ``rate`` is gFrameRate, ``pull`` gBodyPull; ``others`` are
    the cars it may meet, which get their part of the shock; ``drag`` the lanes of a drag race; a drift has no
    nitrous. ``exiting``: gExitCode is set (the race is being left, once the car has finished), so the steering
    and the pedals are left alone, the car brakes and the rest of the frame reads KEY_LEFT for the buttons. Whether
    a wall pushed the car back."""
    tables, handling = world.tables, world.tables.handling(car.model)
    sector, automatic = car.sector, transmission == AUTOMATIC and not drag
    row = transmission + DRAG_ROWS if drag else transmission
    burn_nitrous(car, rate)
    pressed, car.lastButtons = buttons & ~car.lastButtons, buttons
    car.shiftDelay -= 1
    step = tables.step(rate)
    ratio, car.braking = car.ratio[car.gear], 0
    car.driveTimer -= rate
    if car.driveTimer < 0:
        car.driveScale, car.driveTimer = 0x8000, 0
    if exiting:
        buttons, car.braking = KEY_LEFT, 1          # the buttons held are still the ones kept and pressed
    elif drag:
        push = steer_to_lane(car, drag, buttons)     # it may clear the steering, read after it
        car.steering = word(car.steering + push)
    else:
        steer(car, buttons)

    def does(test: int) -> bool:
        return tables.held(row, test, buttons, pressed)

    car.along = word(dot(car.velocity, car.orientation[6:]) << 5)
    car.speed = abs(car.along)
    if not exiting:
        press_pedals(car, automatic, does(ACCELERATE), does(BRAKE))
    if not drift:
        car.nitrous = int(does(NITROUS) and car.nitrousLeft > 1 and car.gear > NEUTRAL)
    slide(tables, car, handling["yawDamping"])
    speed = square_root(sum(value * value for value in car.velocity))
    prepare_launch(car, speed)
    turn_wheels(car, run_engine(car, handling, ratio), does(HANDBRAKE))

    found = world.find_from(car.sector, car.place)
    car.sector = sector if found == NONE else found
    car.momentum[1] = word(car.momentum[1] + (word((word(pull * car.mass) >> 12) * step) >> 11))
    run_physics(world, car, step)
    right_itself(car)
    meet_cars(car, others, step)
    if speed <= STILL and not car.flags & TOUCHED and not does(ACCELERATE) and not does(BRAKE):
        car.velocity, car.momentum = [0] * 3, [0] * 3
        car.angularMomentum, car.angularVelocity = [0] * 3, [0] * 3
        for wheel in car.wheels:
            wheel["spin"] = 0
    car.flags &= FIND_LANE
    hit = hit_walls(world, car)
    car.struck("wall", hit)
    before = car.place
    move_body(tables, car, step)
    move_body(tables, car, step)
    from_body = settle_place(world, car, before, sector)
    slow = speed >> 3
    air = word((word(slow * slow) >> 16) * handling["drag"]) >> 6
    car.velocity = less(car.velocity, scaled(from_body, air))
    car.momentum = scaled(car.velocity, car.mass)
    car.wheelAngle = word(car.wheelAngle + car.along)
    car.heading = arc_tangent(car.orientation[6] >> 4, car.orientation[8] >> 4) << 8
    if drag:
        shift_by_hand(car, handling["gears"], transmission, drag, does)
    elif automatic:
        if car.gear != REVERSE:
            shift_gears(car, handling["gears"])
    elif does(GEAR_DOWN):
        car.gear = max(REVERSE, car.gear - 1)
    elif does(GEAR_UP):
        car.gear = min(handling["gears"], car.gear + 1)
    return hit
