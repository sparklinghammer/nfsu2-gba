"""The opponents outside the console: from the race's state, every car a frame later, to the last unit.

A library of ``simulate_race.py``. ``player_model.py`` moves the player's car; this module moves the opponents and
then does what the race's frame does after every car has run. It follows the game's code step by step, in its own
whole numbers and with what 32 bits keep of them:

- ``Car_FollowPath`` (``src/game/track_walls.c``): the point of the path aimed at, the turn ahead, the lane;
- ``Car_DriveToAim`` (``src/game/asm/car_drive_to_aim.s``, whose C reading is
  ``docs/attempts/ai_drive_08104B80.c``): the brakes before a bend, the change of lane, the steering, the
  throttle, the catch-up (``catch_up.c``), the cars ahead (``ai_driver.c``), the drive on the rims, the tyres
  (``Car_ApplyWheelGrip``, ``car_physics.c``), the walls (``Car_BounceOffWalls``, ``car_wall_push.c``), the body
  moved (``Body_Step``) and laid on the ground, the cars after it (``Car_MeetFollowingCars``);
- the finish line (``FinishLine_Run``, ``car_checkpoint.c``), the lines crossed and the distance in the lap
  (``Car_UpdateLapProgress``, ``path_lines.c``) and the places (``Race_KeepCarPlace``, ``race_view.c``).

``Car.read(entity, block)`` takes any car of a race, the player's included, from its entity and its state;
``run_frame(race, cars, ...)`` moves them all on by a frame, in the order of the game: the player's car (by
``player_model.drive``), the opponents by the order of their entities, the finish line, then the laps and the
places of every car.

Four things the game does that a model in real units misses:

- the drive table has 21 samples, and ``Curve_Read`` reads the sample after the one it falls in. Over the last
  stretch that is the word after the table in the context: ``raceDistance``, the statistic of the distance the
  player has driven, which grows every frame. Past the top speed an opponent's drive then depends on how far the
  player has gone in their career;
- the drive on a rim is multiplied by ``driveScale``, which is unsigned, but the product is shifted as a signed
  number: past the top speed the drive is negative and slows the rims a little;
- the laps and places are brought up to date once every car has run, so an opponent's catch-up reads where the
  cars were a frame earlier; and the finish line runs after the opponents, so they see the player finish a frame
  late;
- the finish line puts every car of a sprint or a drag at the lap's last stage at each frame, whatever the lines
  crossed say.

An **emulator** observation, not a console one: see ``simulate_race.py``.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import player_model as pm  # noqa: E402
from player_model import added, cross, dot, less, part, scaled, square_root, times, word  # noqa: E402

NONE = pm.NONE

# An entity's state, and its status and flags (include/entity.h).
ENTITY_RUNNING, ENTITY_FINISHED, ENTITY_OUT, ENTITY_PLAYER = 1, 2, 4, 0x100
STATUS_SHOWN = 0x004                        # the renderer may draw it: only then does it meet the cars after it
FLAG_DRAWN = 0x04                           # in sight on this frame

# The race (include/race.h): the kinds that matter here.
MODE_CIRCUIT, MODE_SPRINT, MODE_DRAG, MODE_DRIFT, MODE_KNOCK_OUT, MODE_13 = 0, 1, 2, 3, 4, 13

# The way.
LANE_MIDDLE, LANES_LAST = 2, 4
MIN_AIM, MAX_AIM = 1600, 3200               # how far ahead the point aimed at is, in the plan's units
REACH = 0x57E40                             # a squared distance to the next point: then it is taken
WIDE_FRAMES = 100                           # before, the lanes are twice as far apart
QUARTER_TURN, ANGLE_MASK = 0x1000, 0x3FFF
STUCK_FRAMES, STUCK_HIDDEN = 250, 150       # put back on the path after them, or after the second out of sight
PUT_ABOVE = 0x1900                          # a car put back on the path: its body that far above the ground
AT_END = 2                                  # Car_FollowPath's answer at its segment's end

# The driving.
MOVING = 0x20000                            # an along speed over it counts as moving
SHARP, WIDE = 0x900, 0x400                  # the turns ahead that make it brake
RACE_LIMIT, WORLD_LIMIT = 0x1B0000, 0xB0000   # a sharp turn's speed in a race, and in the menus' world
LANE_FRAMES, STRAIGHT, BEND = 0x80, 0x7FF, 0xC00
STEER_MOST, STEER = 0x1000, 350
FULL_THROTTLE, CRAWL_THROTTLE, SLIP_THROTTLE = 0x9999, 0x2666, 0x4CCC
CRAWL, CRAWL_TURN, SLIP_MOST = 0x7FFF, 0x40000, 250000
ENGINE = 0x109A                             # the engine's turns for the rims' speed
TRACK_33, TRACK_33_SPEED = 0x21, 0x80000
DRAG_BRAKES = 0x100000                      # in a drag an opponent brakes only past this speed

# The catch-up (catch_up.c) and the cars ahead (ai_driver.c).
SCALES, GAINS, PUSHES = 0x786F90, 0x786F5C, 0x786F9C    # sCatchUpScales, sCatchUpSpeedGains, sCatchUpGains
DRAG_TABLES = 0x786FD8, 0x786FFC, 0x786FE4              # the same three of a drag race
LEVEL_MAX, LAP_BEHIND, ONE = 8, 0x4CCC, 0x4000
FIRST_FRAMES = 50                           # nobody is held back before
NEAR, AHEAD = 0x17F, 0x665                  # 4.8 m, and 36 degrees
BLOCKED, CROWDED = -0x100000, -0x40000      # the answers when a car is just in front
SAME_LANE = 0x20                            # lineFlags: the car followed is in its lane; also a lane to change

# The tyres and the body (car_physics.c, track_walls.c).
WHEEL_RAISE = 0x1590                        # how far an opponent's springs are always pressed
FRAME_RATE_TEST = 199                       # up to this gFramePhase the rims answer half as fast
GROUND_OFFSET, AIRBORNE = 0x1520, 0x1000
LEANS, LEANS_FAR = 0xF7F, 0xDFF
LAST_SAMPLE = 21                            # the drive table's samples; one more word is read after them

# The finish line and the laps.
LAP_STAGE, LAP_DONE, ON_LINE = 3, 2, 0x10
LOOKED_AT = 5                               # lines tested, from two ahead back
NO_NORMAL = 0x7FFFFFFF

# Where each field is, beyond what player_model.py reads: offset, and a struct format for the small ones.
CAR_WORDS = {"x": 0x008, "z": 0x00C, "unusedHeading": 0x010, "steerAngle": 0x0AC, "pathTurn": 0x0B0,
             "rank": 0x0C0, "lapDistance": 0x0C4, "bodyDriveScale": 0x1A0, "stuckFrames": 0x4C8,
             "lineDistance": 0x4D0}
CAR_SMALL = {"carHeading": (0x000, "q"), "rainDrift": (0x024, "q"), "lane": (0x0D8, "h"),
             "lineFlags": (0x0DC, "b"), "lapsLeft": (0x0DD, "b"), "lapsForPlace": (0x0DE, "b"),
             "laneTimer": (0x4F4, "H")}
WHEEL_MORE = {"contact": (0x0C, 3)}
ENTITY_SMALL = {"number": (0x00, "H"), "status": (0x08, "H"), "entityFlags": (0x0A, "H"),
                "velocityX": (0x18, "i"), "velocityZ": (0x20, "i"), "heading": (0x2C, "i"),
                "state": (0x4A, "H"), "segment": (0x72, "H"), "period": (0x76, "H"), "sector": (0x78, "H"),
                "step": (0x90, "h"), "point": (0x92, "h"), "timer": (0x94, "H"),
                "altLine": (0x9C, "h"), "forward": (0x9E, "h"), "line": (0xA0, "h")}

# What a car's state is compared by: its body and its rims.
BODY = ("place", "position", "velocity", "momentum", "angularMomentum", "orientation", "turn", "sector",
        "heading", "speed")


def byte(value: int) -> int:
    """A signed byte, as lineFlags is kept."""
    return (value + 128) % 256 - 128


class Car(pm.PlayerCar):
    """The fields of a car's entity and ``struct CarState`` that a race's frame reads and writes: those of
    ``player_model.PlayerCar`` and, beyond them, the way, the lap and the rank. ``turn`` is the body's quaternion;
    the path's turn ahead is ``pathTurn``; ``place`` is the entity's place and ``rank`` its place in the race.
    ``listed`` tells whether its entity is in its sector's list, from which the renderer draws."""

    listed = True

    @classmethod
    def read(cls, entity: bytes, block: bytes) -> Car:
        if len(entity) != pm.ENTITY_BYTES or len(block) != pm.CAR_BYTES:
            raise ValueError(f"a car is {pm.ENTITY_BYTES} and {pm.CAR_BYTES} bytes, not {len(entity)} and "
                             f"{len(block)}")

        def words(at: int, count: int) -> list[int]:
            return list(struct.unpack_from(f"<{count}i", block, at))

        def small(data: bytes, table: dict) -> dict:
            return {name: struct.unpack_from("<" + form, data, at)[0] for name, (at, form) in table.items()}

        fields: dict = {name: words(at, 1)[0] for name, at in (pm.CAR_FIELDS | CAR_WORDS).items()}
        fields |= {name: words(at, count) for name, (at, count) in pm.CAR_LISTS.items()}
        fields |= small(block, CAR_SMALL | pm.CAR_SMALL)
        fields["wheels"] = [
            {name: words(pm.WHEEL + pm.WHEEL_BYTES * number + at, 1)[0] for name, at in pm.WHEEL_FIELDS.items()}
            | {name: words(pm.WHEEL + pm.WHEEL_BYTES * number + at, count)
               for name, (at, count) in (pm.WHEEL_LISTS | WHEEL_MORE).items()}
            for number in range(pm.WHEELS)]
        fields |= small(entity, ENTITY_SMALL)
        fields |= {"place": list(struct.unpack_from("<3i", entity, 0x0C)), "model": entity[0x89], "wall": None}
        if fields["mass"] <= 0 or fields["inverseMass"] <= 0 or fields["sector"] == NONE:
            raise ValueError("no such car")
        return cls(fields)

    def body(self) -> tuple:
        """What the comparison with the game looks at: the body, and each rim's speed."""
        return tuple(str(getattr(self, name)) for name in BODY) + tuple(wheel["spin"] for wheel in self.wheels)


class Angles:
    """The angles of the renderer's routine the path's code calls by its index (Render_ArcTangent), and the
    engine's sines; 0x4000 a turn."""

    def __init__(self, rom: bytes, tables: pm.Tables) -> None:
        self.tables = tables
        self.reciprocals = struct.unpack_from("<32767i", rom, pm.RECIPROCALS)

    def arc(self, y: int, x: int) -> int:
        """The angle of (x, y): the routine of Math_ArcTangent, but for its division (Render_DivideLong8 by the
        table of reciprocals, the divisor kept from 1 to 0x7FFE)."""
        size = abs(y)
        total, base = (x + size, 0x6488) if x >= 0 else (size - x, 0x12D9A)
        total = 1 if total == 0 else min(total, 0x7FFE)
        ratio = word(((x - size if x >= 0 else x + size) * self.reciprocals[total]) >> 8) >> 1
        cube = word(word(ratio * ratio) >> 15) * ratio
        angle = base + (word(0x1920 * (word(cube) >> 15)) >> 15) - (word(0x7DA9 * ratio) >> 15)
        angle = word(0x1460 * angle) >> 16
        return -angle if y < 0 else angle

    def sin(self, angle: int) -> int:
        return self.tables.sine(angle)

    def cos(self, angle: int) -> int:
        return self.tables.sine(angle + QUARTER_TURN)


def shortest_turn(start: int, end: int) -> int:
    """The turn that brings one angle to another, within half a turn (Angle_ShortestTurn)."""
    if start <= end < start + 0x2000 or end <= start < end + 0x2000:
        return end - start
    if end > start + 0x2000:
        return end - (start + 0x4000)
    if end > start - 0x2000:
        return 0
    return end + 0x4000 - start


def nearest(start: tuple[int, int], end: tuple[int, int], x: int, z: int) -> tuple[int, int]:
    """The point of the line through two points nearest a place, in 64 bits (Segment_NearestPoint)."""
    dx, dz = word(end[0] - start[0]), word(end[1] - start[1])
    along = word((x - start[0]) * dx + (z - start[1]) * dz)
    total = word((x - end[0]) * (start[0] - end[0]) + (z - end[1]) * (start[1] - end[1]) + along)
    if total == 0:
        return word(along * dx + start[0]), word(start[1] + dz * along)
    return word(part(dx * along, total) + start[0]), word(start[1] + part(dz * along, total))


def is_between(start: tuple[int, int], end: tuple[int, int], x: int, z: int) -> bool:
    """Whether a place lies in the circle on the line between two points (Path_IsBetween)."""
    middle = start[0] + end[0] >> 1, start[1] + end[1] >> 1
    dx, dz, rx, rz = x - middle[0], z - middle[1], start[0] - middle[0], start[1] - middle[1]
    return word(rx * rx + rz * rz) > word(dx * dx + dz * dz)


class Race:
    """What a frame of the opponents reads of the race: the cartridge, the world, the path and its gates, and the
    frame's own values. ``table`` is the context's drive table, its 21 samples and the word after them;
    ``takes(car, segment)`` says whether a car takes a shortcut (the game draws it)."""

    def __init__(self, rom: bytes, world: pm.World, angles: Angles, path: list[dict],
                 segments: list[tuple[int, int]], gates: list[dict], frame: dict, player: int,
                 table: bytes, group: int = 0, finish: int = 0,
                 takes: Callable[[Car, int], bool] = lambda car, segment: False, in_race: bool = True,
                 pull: int = 0) -> None:
        if len(table) < 16 + 4 * (LAST_SAMPLE + 1):
            raise ValueError("the drive table and the word after it are cut short")
        self.rom, self.world, self.angles = rom, world, angles
        self.path, self.segments, self.gates = path, segments, gates
        self.frames, self.rate, self.phase = frame["frames"], frame["rate"], frame["phase"]
        self.mode, self.difficulty = frame["mode"], frame["difficulty"]
        self.player, self.table, self.group, self.finish, self.takes = player, table, group, finish, takes
        self.running = True                     # RACE_RUNNING: the catch-up is 0 otherwise
        self.in_race, self.pull = in_race, pull  # gWorldIsRace (clear behind the menus) and gBodyPull
        self.cars: list[Car] = []

    def word(self, at: int) -> int:
        return struct.unpack_from("<i", self.rom, at)[0]

    @property
    def drag(self) -> bool:
        return self.mode == MODE_DRAG


# --- The way (Car_FollowPath) ---------------------------------------------------------------------------------

def put_on_path(race: Race, car: Car, point: dict) -> None:
    """A stuck car put at a point of the path, facing its way, and its body 0x19 units above the ground there
    (Entity_PutOnPath). Its speed and its orientation are kept: it drives off as it was going."""
    car.place[0], car.place[2] = point["x"] << 8, point["z"] << 8
    car.heading, car.sector = point["direction"], point["sector"]
    car.place[1] = race.world.ground(car.sector, point["x"], point["z"])
    car.position = [car.place[0], word(car.place[1] - PUT_ABOVE), car.place[2]]


def follow_path(race: Race, car: Car) -> int:
    """The point aimed at, the turn ahead and the steering angle, then the drive (Car_DriveToAim). Answers 2 at the
    end of the car's segment, else 1."""
    angles = race.angles
    first, count = race.segments[car.segment]
    step = car.step
    if car.state != ENTITY_FINISHED and car.stuckFrames > STUCK_HIDDEN:
        player = race.cars[race.player]
        if car.stuckFrames > STUCK_FRAMES or (not car.entityFlags & FLAG_DRAWN and player.step != step
                                              and player.step != step + 1):
            car.stuckFrames = 0
            put_on_path(race, car, race.path[first + step + 1])
    if car.state == ENTITY_FINISHED:
        step = count - 1
    at = first + step
    car.timer = (car.timer + 1) & 0xFFFF
    speed = min(MAX_AIM, max(MIN_AIM, (car.speed >> 8) + 16))
    start, end = race.path[at], race.path[at + 1]
    here = car.place[0] >> 8, car.place[2] >> 8
    near = nearest((start["x"], start["z"]), (end["x"], end["z"]), *here)
    dx, dz = end["x"] - near[0], end["z"] - near[1]
    distance = word(dx * dx + dz * dz)
    car.launch = square_root(distance)          # the player's launch frames; here the way to the next point
    if distance < REACH:
        step += 1
        point = race.path[at + 1]
        if point["branch_step"] != NONE and car.number != race.player:
            if point["branch_segment"] == 0 or car.rank != 0 and race.takes(car, point["branch_segment"]):
                car.step = step = point["branch_step"]
                car.segment = point["branch_segment"]
                car.lane = LANE_MIDDLE
                first, count = race.segments[car.segment]
                at = first + step               # and stepped on below: for a frame, a point further than its step
        if step >= count:
            car.step, car.timer = 0, car.period
            return AT_END
        car.step = step
        at += 1
        start, end = race.path[at], race.path[at + 1]
        near = nearest((start["x"], start["z"]), (end["x"], end["z"]), *here)
    dx, dz = end["x"] - start["x"], end["z"] - start["z"]
    angle = angles.arc(dz, dx)
    aim = [near[0] + (word(angles.cos(angle) * speed) >> 14), near[1] + (word(angles.sin(angle) * speed) >> 14)]
    after = race.path[at + 2] if step != count - 2 else race.path[first + 1]
    if not is_between((start["x"], start["z"]), (end["x"], end["z"]), *aim):
        # carried round onto the next line by the length it overshoots
        over = square_root(word((aim[0] - end["x"]) ** 2 + (aim[1] - end["z"]) ** 2))
        dx, dz = after["x"] - end["x"], after["z"] - end["z"]
        turn = angles.arc(dz, dx)
        aim = [end["x"] + (word(angles.cos(turn) * over) >> 14), (word(angles.sin(turn) * over) >> 14) + end["z"]]
        if not is_between((end["x"], end["z"]), (after["x"], after["z"]), *aim):
            aim = [after["x"], after["z"]]
    following = angles.arc(after["z"] - end["z"], after["x"] - end["x"])
    car.pathTurn = word(shortest_turn(angle, following) * 20) >> 4
    offset = (car.lane - LANE_MIDDLE) << (8 if race.frames < WIDE_FRAMES else 7)
    if offset:                                  # across the last line worked out: the overshoot's, if any
        across = angles.arc(-dx, dz)
        aim[0] += word(angles.cos(across) * offset) >> 14
        aim[1] += word(angles.sin(across) * offset) >> 14
    car.steerAngle = (-angles.arc(aim[1] - here[1], aim[0] - here[0]) + QUARTER_TURN) & ANGLE_MASK
    if race.in_race:
        drive_to_aim(race, car, race.rate)
    else:                                       # the menus' world: two passes of half a step
        drive_to_aim(race, car, race.rate * 2)
        drive_to_aim(race, car, race.rate * 2)
    return 1


# --- The driver -----------------------------------------------------------------------------------------------

def catch_up(race: Race, player: Car, car: Car, speed: int, gap: int) -> int:
    """Half the throttle, by the difficulty, then pushed on or held back by the places (CatchUp_ScaleSpeed). The
    row of the gains is not held to the table: the words after it are read. Out of a circuit and a drag (in a
    knock-out or a sprint), half the throttle, whatever the difficulty and the places."""
    if not race.running:
        return 0
    if race.mode not in (MODE_CIRCUIT, MODE_DRAG):
        return speed >> 1
    level = gap >> 12
    scales, gains, pushes = DRAG_TABLES if race.drag else (SCALES, GAINS, PUSHES)
    speed = part(word((speed >> 1) * race.word(scales + 4 * race.difficulty)), ONE)
    places = word(player.rank - car.rank)
    if places < 0:                              # the player is in front: the car is pushed on
        if player.lapsLeft == car.lapsLeft:
            band = word(gap - word(race.word(pushes + 4 * race.difficulty) * -places)) >> 10
            level = min(LEVEL_MAX, max(0, level - 2))
            gain = race.word(gains + 4 * band)
            speed = word(speed + part(word((word(gain * level) >> 8) * speed), ONE))
        elif player.lapsLeft < car.lapsLeft:
            speed = part(word(speed * LAP_BEHIND), ONE)
    elif race.frames > FIRST_FRAMES:
        if player.lapsLeft == car.lapsLeft:
            speed = word(speed - (word(speed * min(LEVEL_MAX, max(0, ~level))) >> 4))
        elif player.lapsLeft > car.lapsLeft:
            speed = part(speed, 2)
    return speed


def side_offset(race: Race, car: Car) -> int:
    """How far a car stands across the path, from the point it drives to (track_path.c's SideOffset)."""
    point = race.path[race.segments[car.segment][0] + car.point]
    dx, dz = (car.place[0] >> 8) - point["x"], (car.place[2] >> 8) - point["z"]
    across = point["direction"] - QUARTER_TURN
    return part(word(dx * race.angles.cos(across) + dz * race.angles.sin(across)), ONE)


def is_ahead(race: Race, other: Car, car: Car) -> bool:
    """Whether another car stands near and in front of this one (Car_IsNearAhead)."""
    dx, dz = word(other.place[0] - car.place[0]) >> 8, word(other.place[2] - car.place[2]) >> 8
    if abs(dx) > NEAR or abs(dz) > NEAR:
        return False
    return abs(shortest_turn(race.angles.arc(dz, -dx) - QUARTER_TURN, car.heading >> 8)) <= AHEAD


def cars_ahead(race: Race, car: Car, value: int, gap: int) -> int:
    """The drive, unless the car followed (the player's) or, in a drag, another opponent stands just in front
    (Opponent_CheckCarsAhead); it notes whether the car followed is in its lane."""
    followed = race.cars[race.player]
    if race.frames <= FIRST_FRAMES:
        return value
    if 0 <= gap + 49 <= 816 and car.lane == part(side_offset(race, followed) + 0x80, 0x100) + 2:
        car.lineFlags = byte(car.lineFlags | SAME_LANE)
    if is_ahead(race, followed, car):
        return BLOCKED
    if race.drag and any(car.number != other.number and is_ahead(race, other, car)
                         for other in race.cars[race.player + 1:]):
        return CROWDED
    return value


def drive_curve(table: bytes, x: int) -> int:
    """The context's drive table read at a speed (Curve_Read): over the last stretch the word after the table,
    raceDistance, is read as the next sample."""
    count, start, end = struct.unpack_from("<3i", table)
    samples = struct.unpack_from(f"<{count + 1}i", table, 16)
    step = part(end - start, count - 1)
    number = part(x - start, step)
    if number <= 0:
        return samples[0]
    if number >= count:
        return samples[count - 1]
    low = samples[number]
    return word(low + part(word(word(samples[number + 1] - low) * (x - number * step)), step))


def change_lane(race: Race, car: Car) -> None:
    """Every 128 frames of straight driving, a lane up or down; in a drag not one another opponent has."""
    car.laneTimer = (car.laneTimer + 1) & 0xFFFF
    if car.laneTimer > LANE_FRAMES:
        car.lineFlags = byte(car.lineFlags | SAME_LANE)
    if not car.lineFlags & SAME_LANE:
        return
    lane = car.lane + (1 if race.frames & 1 else -1)
    lane = 3 if lane > LANES_LAST else 1 if lane < 0 else lane
    if race.drag and any(car.number != other.number and lane == other.lane
                         for other in race.cars[race.player + 1:]):
        lane = car.lane
    car.lane = lane
    car.lineFlags = byte(car.lineFlags & ~SAME_LANE)
    car.laneTimer = race.frames & 7


def brake_for_bend(car: Car, in_race: bool = True) -> None:
    """Before a sharp turn of the path, the momentum cut and the lamps lit, when the car is too fast for it."""
    ahead = abs(car.pathTurn)
    value = 0x10000 - car.launch
    if ahead > SHARP:
        value = word((value + (RACE_LIMIT if in_race else WORLD_LIMIT) - (ahead << 7)) * 14) >> 3
        cut, shift = (ahead >> 2) + 0x80, 2
    else:
        bend = abs(word(car.pathTurn * 3 << 6)) - 0x122BE0
        value = word((value - bend) * 17) >> 3
        cut, shift = (ahead >> 6) + 0x40, 3
    if value < car.speed:
        car.momentum = less(car.momentum, scaled(car.momentum, cut))
        car.braking = car.speed - value >> shift


def drive_rims(car: Car, power: int, brake: int, in_race: bool = True) -> None:
    """The drive on each rim, then the brake. The product by driveScale is shifted as a signed number; behind the
    menus the drive is sixteen times weaker."""
    shift = 8 if in_race else 12
    for wheel in car.wheels:
        gain = word((word((power >> 8) * (wheel["driveShare"] >> 4)) >> shift) * car.bodyDriveScale) >> 8
        wheel["spin"] = word(wheel["spin"] + gain)
        if brake > 0:
            if wheel["spin"] >= 0:
                wheel["spin"] = max(0, word(wheel["spin"] - (brake << 2)))
            else:
                wheel["spin"] = min(0, word(wheel["spin"] + (brake << 2)))


# --- The body -------------------------------------------------------------------------------------------------

def body_cross(a: list[int], b: list[int]) -> list[int]:
    """car_physics.c's own cross product."""
    return [word(times(a[1], b[2]) - times(b[1], a[2])), word(times(a[2], b[0]) - times(b[2], a[0])),
            word(times(a[0], b[1]) - times(b[0], a[1]))]


def apply_wheel_grip(race: Race, car: Car, step: int) -> None:
    """The tyres of wheels 0 and 2, in the middle of the axles, their springs taken as pressed by 27 cm; the first
    steered (Car_ApplyWheelGrip)."""
    tables, body = race.world.tables, car.orientation
    shift = 2 if race.phase <= FRAME_RATE_TEST else 1
    cosine, sine = tables.cosine(car.steering >> 9) >> 2, -tables.sine(car.steering >> 9) >> 2
    axis = [word(body[k] * cosine + body[6 + k] * sine) >> 12 for k in range(3)]
    car.spinSum = 0
    for number in (0, 2):
        wheel = car.wheels[number]
        wheel["slip"] = 0
        wheel["place"][0] = 0
        where = wheel["place"]
        wheel["offset"] = [word(times(body[k], where[0]) + times(body[3 + k], where[1])
                                + times(body[6 + k], where[2])) for k in range(3)]
        contact = list(wheel["offset"])
        contact[1] = word(contact[1] + car.wheels[0]["radius"] - WHEEL_RAISE)
        wheel["contact"] = contact
        point = added(car.velocity, body_cross(contact, car.angularVelocity))
        load = max(0, word((word(wheel["stiffness"] * WHEEL_RAISE) >> 8) + (word(point[1] * wheel["damping"]) >> 8)))
        force = [0, 0, 0]
        slip = [word(point[0] + times(wheel["spin"] >> 8, axis[2])), word(point[2] + times(-axis[0],
                                                                                          wheel["spin"] >> 8))]
        squared = word(slip[0] * slip[0] + slip[1] * slip[1])
        if squared:
            wheel["slip"] = squared >> 8
            limit = min(word(load * wheel["gripFactor"]) >> 6, 0x8000)
            if squared > word(limit * limit):
                scale = tables.reciprocal(square_root(squared))
                force[0], force[2] = (times(times(value, scale), -(limit >> 4)) for value in slip)
            else:
                force[0], force[2] = (word(-value << 4) >> 7 for value in slip)
            turn = word(times(axis[2], force[0]) + times(-axis[0], force[2]))
            wheel["spin"] = word(wheel["spin"] + (word(turn * step) >> shift))
        force = scaled(force, step)
        car.momentum = added(car.momentum, force)
        car.angularMomentum = less(car.angularMomentum, body_cross(contact, force))
        car.spinSum = word(car.spinSum + wheel["spin"])
        axis = body[0:3]
    car.update_velocities()


def bounce_off_walls(world: pm.World, car: Car, x: int, z: int, y: int) -> bool:
    """The walls of the car's sector, met at a place three times its heading ahead (Car_BounceOffWalls)."""
    corners = world.corners(car.sector)
    car.wall, hit = None, False
    for number, end in enumerate(corners):
        wall = corners[number - 1]
        flags = world.flags_of(wall)
        top = wall["wall_top"] + (world.edges[wall["edge"]]["wall_top"] if wall["edge"] != NONE else 0)
        if flags & pm.WALL_LOW and y > top:
            flags |= pm.WALL
        if not flags & pm.WALL or pm.wall_distance(wall, x, z) > pm.WALL_REACH or pm.past_its_end(wall, end, x, z):
            continue
        if flags & pm.WALL_LOW:
            car.wall = wall
        hit |= pm.bounce(car, (wall["normal_x"], wall["normal_z"]))
    return hit


def ground_normal(world: pm.World, number: int) -> list[int]:
    """The ground's normal under a car: its sector's plane's or its own (Sector_GetGroundNormal)."""
    sector = world.sectors[number]
    if sector["plane"] != NONE:
        return list(world.planes[sector["plane"]])
    return [sector["normal_x"], sector["normal_y"], sector["normal_z"]]


def normalized(vector: list[int], tables: pm.Tables) -> list[int]:
    """A vector made one long (Vector_Normalize)."""
    length = square_root(word(sum(value * value for value in vector)))
    if not length:
        return vector
    inverse = tables.reciprocal(length)
    return [times(inverse, vector[0]), times(inverse, vector[1]), times(vector[2], inverse)]


def quaternion_of(m: list[int], tables: pm.Tables) -> list[int]:
    """A rotation's quaternion from its matrix (Quat_FromMatrix): x, y, z, w."""
    trace = word(m[0] + m[4] + m[8] + 0x1000)
    if trace > 64:
        root = square_root(word(trace << 6)) << 3
        inverse = tables.reciprocal(root) >> 1
        return [times(m[7] - m[5], inverse), times(m[2] - m[6], inverse), times(m[3] - m[1], inverse), root >> 1]
    if m[0] > m[4] and m[0] > m[8]:
        big, terms = 0, ((m[3] + m[1], 1), (m[2] + m[6], 2), (m[7] - m[5], 3))
        size = square_root(word(0x1000 + m[0] - m[4] - m[8])) << 6
    elif m[4] > m[8]:
        big, terms = 1, ((m[3] + m[1], 0), (m[7] + m[5], 2), (m[2] - m[6], 3))
        size = square_root(word(0x1000 + m[4] - m[0] - m[8])) << 6
    else:
        big, terms = 2, ((m[2] + m[6], 0), (m[7] + m[5], 1), (m[3] - m[1], 3))
        size = square_root(word(0x1000 + m[8] - m[0] - m[4])) << 6
    found = [0, 0, 0, 0]
    found[big] = size >> 1
    inverse = tables.reciprocal(size) >> 1 if size else size
    for value, at in terms:
        found[at] = times(value, inverse)
    return found


def lay_on_ground(race: Race, car: Car, flying: bool) -> None:
    """The body put back on the ground and turned to its slope, its quaternion rebuilt from it."""
    world, tables, body = race.world, race.world.tables, car.orientation
    if not flying:
        car.position[1] = word(world.ground(car.sector, car.position[0] >> 8, car.position[2] >> 8) - GROUND_OFFSET)
    car.angularMomentum[0] = car.angularMomentum[2] = 0
    up = ground_normal(world, car.sector)
    if up[1] < 0:
        up = [-value for value in up]
    if up[1] == 0:
        up[1] = 0x1000
    body[3:6] = up
    body[0:3] = normalized(cross(body[3:6], body[6:9]), tables)
    body[6:9] = cross(body[0:3], body[3:6])
    car.turn = quaternion_of(body, tables)


def drive_to_aim(race: Race, car: Car, rate: int) -> None:
    """A driven car's frame (Car_DriveToAim), in its order: the heading and the speed, the brakes before a bend
    and the change of lane, the steering and the throttle, the catch-up and the cars ahead, the rims, the
    sector, the tyres or the fall, a lean turned back, the walls, the body moved and laid on the ground, the
    cars after it. Behind the menus (``race.in_race`` false) the body runs on the player's four wheels, pulled by
    gBodyPull, and is not laid on the ground."""
    world, tables = race.world, race.world.tables
    player = race.cars[race.player]
    sector = car.sector
    step = tables.step(rate)
    car.x, car.z = car.place[0], car.place[2]
    car.unusedHeading = car.heading
    car.carHeading = pm.arc_tangent(car.orientation[6] >> 4, car.orientation[8] >> 4)
    car.heading = word(car.carHeading << 8)
    car.braking = 0
    angle = (car.heading >> 8) + (0x4000 if car.heading >> 8 < 0 else 0) & ANGLE_MASK
    car.carHeading = part(word(car.heading << 7), 2608)
    gone = car.state == ENTITY_FINISHED
    if gone:
        car.velocityX = word(car.velocityX * 250) >> 8
        car.velocityZ = word(car.velocityZ * 250) >> 8
        car.lane = car.number
    along = word(dot(car.velocity, car.orientation[6:9]) << 5)
    car.speed = abs(along)
    turn = shortest_turn(angle, car.steerAngle)
    coast = False
    if abs(along) > MOVING:
        if 0x10000 - car.launch > 0:
            if abs(car.pathTurn) > WIDE:
                brake_for_bend(car, race.in_race)
            if not gone and abs(turn) <= STRAIGHT:
                if race.mode != MODE_13:
                    change_lane(race, car)
                coast = True
            if abs(car.pathTurn) > BEND and not gone and not race.drag:
                car.lane = LANE_MIDDLE
        car.stuckFrames = car.stuckFrames + 1 if car.flags & pm.AT_WALL else 0
    else:
        car.stuckFrames += 1
        coast = True
    car.steering = max(-STEER_MOST, min(STEER_MOST, turn)) * STEER
    coast = coast or car.braking == 0
    if gone:
        car.steering = car.rainDrift = 0
        coast, car.braking = False, 1
    car.wheelAngle = word(car.wheelAngle + along)
    car.throttle = 0
    if coast:
        car.throttle = FULL_THROTTLE
        if car.speed <= CRAWL and abs(car.steering) > CRAWL_TURN:
            car.throttle = CRAWL_THROTTLE
        if word(car.wheels[2]["slip"] + car.wheels[3]["slip"]) >> 1 > SLIP_MOST:
            car.throttle = SLIP_THROTTLE
    gap = word(player.lapDistance - car.lapDistance)
    drive = cars_ahead(race, car, catch_up(race, player, car, car.throttle, gap), gap)
    if drive >= 0:
        curve = drive_curve(race.table, word((car.spinSum >> 8) * ENGINE) >> 8)
        if race.group == TRACK_33 and car.speed > TRACK_33_SPEED:
            drive = 0
        power, brake = word(drive * (curve >> 15)), car.braking
    else:
        power, brake = 0, (-drive if not race.drag or car.speed > DRAG_BRAKES else 0)
    drive_rims(car, power, brake, race.in_race)
    found = world.find_from(car.sector, car.place)
    car.sector = sector if found == NONE else found
    flying = False
    if not race.in_race:
        car.momentum[1] = word(car.momentum[1] + (word((word(race.pull * car.mass) >> 12) * step) >> 11))
        pm.run_physics(world, car, step)
    elif word(world.ground(car.sector, car.position[0] >> 8, car.position[2] >> 8) - car.position[1]
              - GROUND_OFFSET) > AIRBORNE:
        flying = True
        car.momentum[1] = word(car.momentum[1] + (word((word(car.mass * 9 << 7) >> 12) * step) >> 11))
    else:
        apply_wheel_grip(race, car, step)
        car.momentum[1] = 0
    pm.right_itself(car)
    car.flags = 0
    bounce_off_walls(world, car, word(car.place[0] + car.orientation[6] * 3) >> 8,
                     word(car.place[2] + car.orientation[8] * 3) >> 8, car.place[1] >> 8)
    before = car.place
    pm.move_body(tables, car, step * 2)
    if race.in_race:
        lay_on_ground(race, car, flying)
    pm.settle_place(world, car, before, sector)
    if car.status & STATUS_SHOWN:
        pm.meet_cars(car, following(race.cars, car), step)


def following(cars: list[Car], car: Car) -> list[Car]:
    """The cars after this one in the entities that it may meet (Car_MeetFollowingCars)."""
    return [other for other in cars[cars.index(car) + 1:]
            if other.state == ENTITY_RUNNING or other.state == ENTITY_FINISHED and other.status & STATUS_SHOWN
            or other.state >= ENTITY_PLAYER]


# --- After every car: the finish line, the laps, the places ---------------------------------------------------

def finish_line(race: Race, cars: list[Car], sector: int) -> None:
    """A lap done for each car that comes onto the line's sector at the lap's last stage (FinishLine_Run); in a
    drag and a sprint every car is put at that stage first. ``race.finish`` is the line's distance in the lap."""
    for car in cars:
        if car.state in (ENTITY_FINISHED, ENTITY_OUT):
            continue
        flags = car.lineFlags & 0xFF
        if race.drag or race.mode == MODE_SPRINT:
            flags = flags & ~LAP_STAGE | LAP_DONE
        if car.sector == sector:
            if not flags & ON_LINE:
                car.lineDistance = car.lapDistance
            flags |= ON_LINE
            if flags & LAP_STAGE == LAP_DONE:
                car.lapsLeft -= 1
                car.lapsForPlace = car.lapsLeft
                if car.lapsLeft <= 0:
                    car.lapsLeft, car.state = 0, ENTITY_FINISHED
                else:
                    car.step = car.point = car.lapDistance = 0
            flags &= ~LAP_STAGE
        elif flags & ON_LINE:
            if car.lapDistance > race.finish >= car.lineDistance:     # it left the line ahead of it
                car.lapsForPlace = car.lapsLeft
            flags &= ~ON_LINE
        car.lineFlags = byte(flags)
    if race.mode == MODE_KNOCK_OUT:
        knock_out(race, cars)


def knock_out(race: Race, cars: list[Car]) -> None:
    """The last car out, once no other has as many laps left: its race is over, and an opponent's entity is taken
    away. The last one running is put out too, which ends the race it has won."""
    running = [car for car in cars if car.state not in (ENTITY_FINISHED, ENTITY_OUT)]
    most = max((car.lapsLeft for car in running), default=0)
    last = [car for car in running if car.lapsLeft == most]
    if most <= 0 or len(last) != 1:
        return
    last[0].state = ENTITY_FINISHED
    if last[0].number != race.player:
        last[0].status = last[0].entityFlags = 0


def line_crossed(gate: dict, x0: int, z0: int, x1: int, z1: int) -> bool:
    """Whether a move crosses a gate between its ends, by less than 256 times the move (Path_IsLineCrossed)."""
    nx, nz, lx, lz = gate["normal_x"], gate["normal_z"], gate["left_x"], gate["left_z"]
    if nx == NO_NORMAL:
        return False
    ex, ez = gate["right_x"], gate["right_z"]
    if (word(nz * (x0 - lx) - nx * (z0 - lz)) <= 0) == (word((x0 - ex) * nz - (z0 - ez) * nx) <= 0) and \
            (word(nz * (x1 - lx) - (z1 - lz) * nx) <= 0) == (word((x1 - ex) * nz - (z1 - ez) * nx) <= 0):
        return False                            # both ends beyond the same end of the gate
    ahead = word(nx * (x0 - lx) + nz * (z0 - lz))
    if (ahead <= 0) == (word(nx * (x1 - lx) + (z1 - lz) * nz) <= 0):
        return False                            # both on the same side
    move = word(-nx * (x1 - x0) + -nz * (z1 - z0)) >> 8
    return move != 0 and part(ahead, move) % 2 ** 32 <= 255


def wrap(value: int, count: int) -> int:
    """An index brought into 0 .. count - 1."""
    return value % count


def distance_along(start: dict, end: dict, car: Car) -> int:
    """The distance in the lap between two gates' points, from how far the second still is: the squares keep 32
    bits, and overflow between points far apart (a drag's first and last)."""
    x, z = car.place[0] >> 8, car.place[2] >> 8
    length = word((word((start["x"] - end["x"]) ** 2) >> 8) + (word((start["z"] - end["z"]) ** 2) >> 8)) or 1
    left = word((word((end["x"] - x) ** 2) >> 8) + (word((end["z"] - z) ** 2) >> 8))
    left = 0 if left < 0 else min(left, length)
    span = end["distance"] - start["distance"]
    return word(start["distance"] + part(word(span * (length - left >> 8)), (length >> 8) or 1))


def set_stage(car: Car, old: int, now: int, count: int) -> None:
    """The lap's stage: 1 past the first lines, 2 near the last ones once it was 1."""
    stage = car.lineFlags & LAP_STAGE
    if old <= 2 < now:
        stage = 1 if now < count - 4 else 2 if stage == 1 else stage
    elif old < count - 4 <= now and stage == 1:
        stage = 2
    car.lineFlags = byte(car.lineFlags & ~LAP_STAGE | stage)


def cross_lines(race: Race, car: Car, base: int, count: int, name: str, linked: bool) -> bool:
    """The lines of one set crossed by the car's move this frame, from two ahead back; whether one is linked to
    the other set."""
    gates, old = race.gates, getattr(car, name)
    prev, now = (car.x >> 8, car.z >> 8), (car.place[0] >> 8, car.place[2] >> 8)
    line = wrap(old + 2, count)
    for _ in range(LOOKED_AT):
        gate = gates[base + line]
        if line_crossed(gate, *prev, *now):
            setattr(car, name, line)
            if gate["stands_for"] != NONE:
                if base:
                    car.line = gate["stands_for"]
                else:
                    car.altLine, linked = gate["stands_for"] - race.segments[0][1], True
            if not base or not linked:
                car.forward = int(line > old or line == 0 and old == count - 1)
            if not base and car.line == 0:
                car.lapsForPlace += -1 if old == count - 1 else 1 if old == 1 else 0
        line = wrap(line - 1, count)
    set_stage(car, old, getattr(car, name), count)
    line = getattr(car, name)
    if car.forward:
        start, end = gates[base + line], gates[base + line + 1]
    else:
        start = gates[base + count] if line == 0 and not race.drag else gates[base + line]
        end = gates[base + wrap(line - 1, count)]
    distance = distance_along(race.path[start["point"]], race.path[end["point"]], car)
    car.lapDistance = distance if not base else max(car.lapDistance, distance)
    return linked


def update_lap(race: Race, car: Car) -> None:
    """The lines a car crossed this frame, its stage and its distance in the lap, the larger of the two sets'
    (Car_UpdateLapProgress). Out of a drag the sets' last two lines are left out."""
    if not car.status:
        return
    first = race.segments[0][1]
    trim = 0 if race.drag else 2
    linked = cross_lines(race, car, 0, first - trim, "line", False)
    if len(race.gates) - first - trim > 0:
        cross_lines(race, car, first, len(race.gates) - first - trim, "altLine", linked)


def keep_places(race: Race, cars: list[Car]) -> None:
    """Each car's place (Race_KeepCarPlace): in a drag by how far along z it is, the way round by the track's
    group; elsewhere by laps, then distance in the lap."""
    for car in cars:
        if not car.status:
            continue
        if race.drag:
            odd = race.group & 1
            car.rank = 1 if odd else len(cars)
            for other in cars:
                if other is not car and other.status and car.place[2] < other.place[2]:
                    car.rank += 1 if odd else -1
        else:
            car.rank = 1 + sum(other is not car and bool(other.status) and (
                car.lapsForPlace > other.lapsForPlace or car.lapsForPlace == other.lapsForPlace
                and car.lapDistance < other.lapDistance) for other in cars)


# --- A frame of the race --------------------------------------------------------------------------------------

def run_frame(race: Race, cars: list[Car], line: int, drive_player: Callable[[Car, list[Car]], None],
              traffic=None) -> None:
    """Every car moved on by a frame, in the game's order. ``drive_player(car, following)`` moves the player's car
    (player_model.drive, or a recording); ``line`` is the finish line's sector. ``traffic`` is a
    ``vehicle_model.Traffic``, ready for the frame: the player's routine brings a vehicle before the car moves,
    and the spawn points and the vehicles, entities after the cars and the line, run once they have moved."""
    race.cars = cars
    player = cars[race.player]
    player.x, player.z = player.place[0], player.place[2]      # RacingCar_Run
    if traffic:
        traffic.spawn_by_player(player, cars)
    drive_player(player, following(cars, player))
    for car in cars:
        if car is not player and car.status and car.state in (ENTITY_RUNNING, ENTITY_FINISHED):
            # At the end of its segment a finished car is taken out of its sector's list (Car_RunOnPath) for good:
            # it is drawn no more, but the cars still meet it.
            car.listed = follow_path(race, car) != AT_END
    finish_line(race, cars, line)
    if traffic:
        traffic.run_points(player)
        traffic.run(cars, player)
    end_frame(race, cars)


def end_frame(race: Race, cars: list[Car]) -> None:
    """What Race_RunFrame does once the entities have run: each car's laps, then the places. An emulator's state
    is read before it, in the middle of the frame."""
    for car in cars:
        update_lap(race, car)
    keep_places(race, cars)
