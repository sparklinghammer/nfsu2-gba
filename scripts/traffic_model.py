"""The traffic of a race: where the vehicles appear, how they drive, and what a car gets when it meets one.

A library of ``simulate_race.py``. It follows ``src/game/traffic.c``, ``asm/traffic_run_vehicle.s`` and
``car_wall_hit.c`` in the game's own whole numbers, since a vehicle moves by them and not by the time gone: places
in 1/256ths of the plan's units, headings 4096 long. Only a car's speed and turning are in real units.
"""

from __future__ import annotations

import math
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import game_tracks as tracks  # noqa: E402
import player_model  # noqa: E402
import predict_car_motion as motion  # noqa: E402

NONE = tracks.NONE
ENTITY_BYTES, DRIVE_BYTES = 0xA4, 40
RANDOM_TABLE, BRANCH_CHANCES = 0x757538, 0x756D58   # sRandomTable, sBranchChances
LEVELS, LEVEL_WORDS = 0x78C190, 8           # sTrafficLevels: the cap, the reach, the reload, the aim's reach...
LANE_OFFSETS = (16, 0, 16)                  # sTrafficLaneOffsets: 3.2 m aside of its own way, or on the path
DRIVING, GONE, THROWN = 1, 2, 3
CAMERA_BACK, CAMERA_GAIN = 344, 210 / 256   # 4.3 m behind the car it follows; what it makes up of the gap a frame
HALF_SCREEN, SIGHT = 120 / 150, 9999        # aside for one ahead, and the furthest a thing is drawn: 125 m
SECTORS_DEEP = 40
RUNS = 2                                    # STATUS_RUN: a placement without it does nothing
NEW = 0
FROM_POINT, IN_LANE, ON_PATH = 0, 1, 2      # how a vehicle was made, and so how it drives
SPAWN_AHEAD, SPAWN, SPAWNS = 42, 45, (42, 45, 46)                 # the placements where vehicles appear
SLOTS, PLAYER_SPAWNS, FIRST_SPAWN, KINDS = 8, 4, 0x60, 7
SPEED = 5                                   # headings a frame: a metre, whatever the time the frame took
TURN_FRAMES, TURN_STEP = 8, 0x200
SPAWN_DISTANCE, CLEAR_DISTANCE = 0x18FFFFF, 0x8FFFF     # squared: 64 m from the player, 9.7 m from the others
FAR, THROWN_FAR = 0x2000, 1000              # squared, in 256 units: gone past 290 m, or 101 m once thrown
STEEP = 0x4000                              # a step of 80 cm in the ground ahead throws it
THROWN_LEAST, THROWN_MOST = 500, 2000
WALL_REACH, WALL_GAIN = 100, 19
HEIGHT_RANGE, NEAR = 0xFFFF, 0x800          # 3.2 m, and 9 m squared in steps of 20 cm
CENTRES, ENDS, REACH = 4000 ** 2, 1840 ** 2, 2600 ** 2
CAR_ENDS = (832, -576)
REACHES = {1: 0x1000, 3: 0x800}             # the bus and the fire engine are longer, and twice as heavy
BOUNCE_MOST, BOUNCE_LEAST = 22, 17


def part(value: int, by: int) -> int:
    """A division as the console makes it, towards zero."""
    return value // by if (value < 0) == (by < 0) else -(-value // by)


def word(value: int) -> int:
    """What 32 bits keep of a number: past 580 m the square of a distance turns negative, and reads as near."""
    return (value + 2 ** 31) % 2 ** 32 - 2 ** 31


def angle(dx: float, dz: float) -> int:
    return round(math.atan2(dx, dz) / motion.ANGLE)


class Dice:
    """The game's random numbers: 256 of them, read in turn."""

    def __init__(self, rom: bytes, at: int) -> None:
        self.values = struct.unpack_from("<256H", rom, RANDOM_TABLE)
        self.at = at

    def skip(self, count: int) -> None:
        self.at = (self.at + count) & 0xFF

    def draw(self) -> int:
        self.skip(1)
        return self.values[self.at]


def branch_chances(rom: bytes) -> tuple[int, ...]:
    """The roll a car must pass to take a shortcut, by the career's level."""
    return struct.unpack_from("<3I", rom, BRANCH_CHANCES)


def wrap(index: int, points: int) -> int:
    """A point of a lap: the last two are the first ones again."""
    if index >= points - 2:
        index = 0
    return index + points - 2 if index < 0 else index


def read_vehicle(entity: bytes, drive: bytes | None) -> dict:
    """A vehicle as the model keeps it, from the game's entity and its drive block."""
    if len(entity) != ENTITY_BYTES or drive is not None and len(drive) != DRIVE_BYTES:
        raise ValueError("not an entity and a vehicle's drive")

    def field(at: int) -> int:
        return struct.unpack_from("<i", entity, at)[0]

    def half(at: int) -> int:
        return struct.unpack_from("<h", entity, at)[0]

    block = struct.unpack("<10i", drive) if drive else (0,) * 10
    return {"number": half(0), "x": field(0x0C), "y": field(0x10), "z": field(0x14), "vx": field(0x18),
            "vz": field(0x20), "speed": field(0x24), "yaw": half(0x32), "target": field(0x2C),
            "turning": field(0x38), "state": half(0x4A), "timer": half(0x52), "age": half(0x56),
            "segment": half(0x72), "sector": half(0x78) & 0xFFFF, "model": half(0x7C),
            "seen": bool(half(0x0A) & 4), "lane_step": half(0x9A), "point": half(0x9C), "mode": half(0x9E),
            "aim": list(block[0:2]), "from": list(block[2:4]), "turn": list(block[4:6]), "progress": block[6],
            "left": block[7], "lane": block[9]}


class Camera:
    """The race's camera (Camera_PlaceView) and the sectors it shows, in the plan's units. The walls that push it
    and the nitrous that brings it nearer are left out."""

    def __init__(self, world: player_model.World) -> None:
        self.world, self.at, self.shown = world, None, set()

    def look(self, car: dict, gain: float = 0) -> None:
        """It looks at the car from where it is, and what it then shows. With a gain it first makes up that much
        of the way to its place behind the car, its turn kept."""
        x, z = car["x"] / 256, car["z"] / 256
        if self.at is None:
            self.at = x - car["ahead"][0] * CAMERA_BACK, z - car["ahead"][1] * CAMERA_BACK
        dx, dz = x - self.at[0], z - self.at[1]
        length = math.hypot(dx, dz) or 1
        self.ahead = dx / length, dz / length
        self.at = tuple(place + (to - way * CAMERA_BACK - place) * gain
                        for place, to, way in zip(self.at, (x, z), self.ahead))
        self.sector = self.world.find_from(car["sector"], [int(self.at[0]) << 8, 0, int(self.at[1]) << 8])
        if self.sector == NONE:
            self.sector = car["sector"]
        self.shown = self.sectors()

    def from_eye(self, x: float, z: float) -> tuple[float, float]:
        """How far aside and ahead a place is."""
        dx, dz = x - self.at[0], z - self.at[1]
        return dx * self.ahead[1] - dz * self.ahead[0], dx * self.ahead[0] + dz * self.ahead[1]

    def sectors(self) -> set[int]:
        """The sectors seen: from the camera's own, through each open side that the sides before leave in view."""
        shown = set()

        def look(number: int, left: float, right: float, through: frozenset[int]) -> None:
            shown.add(number)
            inner = self.world.sectors[number]["inner"]
            if inner != NONE:
                shown.add(inner)
            corners = self.world.corners(number)
            for wall, end in zip(corners, corners[1:] + corners[:1]):
                beyond = wall["child"]
                if beyond == NONE or beyond in through or self.world.flags_of(wall) & player_model.WALL:
                    continue
                (ax, az), (bx, bz) = (self.from_eye(corner["x"], corner["z"]) for corner in (wall, end))
                if max(az, bz) <= 1 or min(az, bz) > SIGHT:
                    continue
                if az < 1:
                    ax, az = ax + (bx - ax) * (1 - az) / (bz - az), 1
                if bz < 1:
                    bx, bz = bx + (ax - bx) * (1 - bz) / (az - bz), 1
                low, high = sorted((ax / az, bx / bz))
                low, high = max(low, left), min(high, right)
                if low < high and len(through) < SECTORS_DEEP:
                    look(beyond, low, high, through | {beyond})

        look(self.sector, -HALF_SCREEN, HALF_SCREEN, frozenset((self.sector,)))
        return shown

    def sees(self, vehicle: dict) -> bool:
        """Whether a vehicle was drawn: it is in a sector shown and ahead, though it may be off the screen."""
        return vehicle["sector"] in self.shown and (
            0 < self.from_eye(vehicle["x"] / 256, vehicle["z"] / 256)[1] <= SIGHT)


class Traffic:
    """The vehicles of a race, by slot."""

    def __init__(self, track, rom: bytes, level: int, cap: int, drag: bool = False) -> None:
        self.track, self.path, self.segments = track, track.path, track.segments
        row = struct.unpack_from(f"<{LEVEL_WORDS}I", rom, LEVELS + 4 * LEVEL_WORDS * min(level, 3))
        _cap, self.reach, self.reload, self.aim_reach, _near, self.speed_up, _range, _top = row
        self.drag = drag                            # the player then brings no vehicle
        self.reach <<= drag                         # Traffic_SetUpLevels: a drag doubles it
        world = track.world(rom)
        self.cap, self.tables, self.camera = cap, world.tables, Camera(world)
        self.slots: list[dict | None] = [None] * SLOTS
        self.alive, self.timer, self.in_reach = 0, FIRST_SPAWN, False
        self.points = [{"type": thing["type"], "x": thing["x"] >> 8, "z": thing["z"] >> 8,
                        "segment": thing["segment"], "state": NEW, "timer": 0}
                       for thing in track.placements if thing["type"] in SPAWNS and thing["status"] & RUNS]
        self.free = SLOTS, (0, 0)                   # the first entity free, and where what it was last stood

    def load(self, kept: dict, player: dict) -> None:
        """Start again from the game's own state, and the car the camera follows."""
        self.slots = [dict(vehicle) if vehicle else None for vehicle in kept["vehicles"]]
        self.alive, self.timer, self.in_reach = kept["alive"], kept["timer"], bool(kept["in_reach"])
        for point, (state, timer) in zip(self.points, kept["points"]):
            point["state"], point["timer"] = state, timer
        self.camera.at = kept.get("camera")
        self.camera.look(player)

    # --- where they appear

    def add(self, vehicle: dict) -> None:
        self.slots[self.slots.index(None)] = vehicle
        self.alive += 1

    def number(self) -> int:
        """The entity a new vehicle takes. The dust and the thrown pieces share them, and are not simulated: the
        first one free is told from outside."""
        used = {vehicle["number"] for vehicle in self.slots if vehicle}
        return next(number for number in range(self.free[0], self.free[0] + SLOTS + 1) if number not in used)

    def vehicle(self, **more) -> dict:
        made = {"number": self.number(), "y": 0, "speed": 1, "turning": 0, "state": NEW, "timer": 0, "age": 0,
                "lane_step": 0, "lane": 0, "from": [0, 0], "progress": 0, "left": 0, **more}
        made["yaw"] = made["target"] = angle(made["vx"], made["vz"])
        made["turn"] = [made["vx"], made["vz"]]
        return made

    def spawn_by_player(self, player: dict, cars: list[dict], phase: int, dice: Dice) -> None:
        """A vehicle every so many frames, 64 m ahead or behind, while fewer than four are out."""
        if self.drag:
            return
        if self.in_reach:
            self.in_reach = False
            return
        if not self.cap or self.alive >= PLAYER_SPAWNS:
            return
        self.timer = self.timer - 1 & 0xFF
        if self.timer:
            return
        self.timer = self.reload
        first, count = self.segments[player["segment"]]
        start = player["point"]
        point = wrap(start + 1, count)
        one, two = self.path[first + start], self.path[first + point]
        direction = 1
        if (two["x"] - one["x"]) * math.sin(player["heading"]) + (two["z"] - one["z"]) * math.cos(
                player["heading"]) <= 0:
            direction, one, two, point = -1, two, one, start
        step, lane = (1, 0) if dice.draw() & 1 else (-1, 2)
        x, z = player["x"], player["z"]             # in 256ths
        while (two["x"] - (x >> 8)) ** 2 + (two["z"] - (z >> 8)) ** 2 <= SPAWN_DISTANCE:
            one, point = two, wrap(point + direction, count)
            two = self.path[first + point]
        stale = self.free[1]            # the cars are looked for where the entity was, not where it goes
        at = ((two["x"] - (x >> 8)) << 8) + x, ((two["z"] - (z >> 8)) << 8) + z
        taken = [(stale, (car["x"], car["z"])) for car in cars]
        taken += [(at, (other["x"], other["z"])) for other in self.slots if other]
        blocked = any(word((b[0] - a[0] >> 8) ** 2 + (b[1] - a[1] >> 8) ** 2) <= CLEAR_DISTANCE for a, b in taken)
        if blocked:
            return
        sector = two["sector"]
        if step != direction:
            one, two, point = two, one, wrap(point - direction, count)
        dx, dz = two["x"] - one["x"], two["z"] - one["z"]
        length = math.isqrt(dx * dx + dz * dz)
        vx, vz = part(dx << 12, length), part(dz << 12, length)
        aside = vz * LANE_OFFSETS[lane], vx * LANE_OFFSETS[lane]
        self.add(self.vehicle(x=at[0] + aside[0], z=at[1] - aside[1], vx=vx, vz=vz, mode=IN_LANE,
                              point=point, segment=player["segment"], sector=sector, lane=lane, lane_step=step,
                              aim=[two["x"] + (aside[0] >> 8), two["z"] - (aside[1] >> 8)], model=phase % KINDS))

    def run_points(self, player: dict, phase: int) -> None:
        """The places of the track where vehicles appear, within 115 m of the player."""
        for point in self.points:
            if not self.cap or self.alive >= self.cap:
                continue
            if point["state"] == NEW:
                point["state"] = DRIVING
                continue
            dx, dz = (player["x"] >> 8) - point["x"] >> 8, (player["z"] >> 8) - point["z"] >> 8
            if dx * dx + dz * dz >= self.reach:
                continue
            self.in_reach = True
            point["timer"] -= 1
            if point["timer"] > 0:
                continue
            point["timer"] = self.reload
            first, _count = self.segments[point["segment"]]
            one, two = self.path[first], self.path[first + 1]
            dx, dz = two["x"] - one["x"], two["z"] - one["z"]
            length = math.isqrt(dx * dx + dz * dz)
            fast = point["type"] == SPAWN_AHEAD
            size = 12 if fast else 11
            self.add(self.vehicle(x=one["x"] << 8, z=one["z"] << 8, vx=part(dx << size, length),
                                  vz=part(dz << size, length), mode=ON_PATH if fast else FROM_POINT, point=1,
                                  segment=point["segment"], sector=one["sector"], aim=[two["x"], two["z"]],
                                  model=phase % KINDS))

    # --- how they drive

    def run(self, frame: dict, player: dict, cars: list[dict]) -> None:
        """A frame of each, in the order of their entities. The cars' speed and turning change when they meet."""
        for vehicle in filter(None, self.slots):    # as the frame before drew them
            if vehicle["state"] == THROWN:
                vehicle["seen"] = self.camera.sees(vehicle)
        for vehicle in sorted((vehicle for vehicle in self.slots if vehicle), key=lambda one: one["number"]):
            self.step(vehicle, frame, player, cars)
        self.camera.look(player, CAMERA_GAIN)

    def step(self, vehicle: dict, frame: dict, player: dict, cars: list[dict]) -> None:
        state = vehicle["state"]
        if state == NEW:
            vehicle["state"] = DRIVING
            vehicle["y"] = self.height(vehicle["sector"], vehicle["x"], vehicle["z"])
        elif state == GONE:
            self.slots[next(k for k, one in enumerate(self.slots) if one is vehicle)] = None
            self.alive -= 1
        else:
            (self.drive if state == DRIVING else self.slide)(vehicle, frame, player, cars)

    def is_far(self, vehicle: dict, player: dict, limit: int) -> bool:
        dx = (player["x"] >> 8) - (vehicle["x"] >> 8) >> 8
        dz = (player["z"] >> 8) - (vehicle["z"] >> 8) >> 8
        return dx * dx + dz * dz > limit

    def drive(self, vehicle: dict, frame: dict, player: dict, cars: list[dict]) -> None:
        speed = vehicle["speed"] = SPEED
        vehicle["timer"] += 1
        if vehicle["timer"] >= self.speed_up:       # meant to speed up by steps: it is set back each frame
            speed = vehicle["speed"] = SPEED + 1
            vehicle["timer"] = 0
        if self.is_far(vehicle, player, FAR):
            vehicle["state"] = GONE
            return
        first, count = self.segments[vehicle["segment"]]
        point = self.path[first + vehicle["point"]]
        if vehicle["left"]:
            vehicle["progress"] += TURN_STEP
            vehicle["left"] -= 1
            vehicle["vx"], vehicle["vz"] = (start + (turn * vehicle["progress"] >> 12)
                                            for start, turn in zip(vehicle["from"], vehicle["turn"]))
            vehicle["yaw"] = vehicle["target"] = angle(vehicle["vx"], vehicle["vz"])
            if not vehicle["left"]:
                dx, dz = vehicle["aim"][0] - (vehicle["x"] >> 8), vehicle["aim"][1] - (vehicle["z"] >> 8)
                length = math.isqrt(dx * dx + dz * dz) or 1
                vehicle["vx"], vehicle["vz"] = part(dx << 12, length), part(dz << 12, length)
        vehicle["x"] += vehicle["vx"] * speed
        vehicle["z"] += vehicle["vz"] * speed
        if vehicle["turning"]:
            vehicle["yaw"] += vehicle["turning"]
            vehicle["turning"] >>= 1
            if not vehicle["turning"]:
                vehicle["speed"], vehicle["timer"] = 1, 0
        elif vehicle["yaw"] != vehicle["target"]:
            gap = vehicle["yaw"] - vehicle["target"]
            vehicle["yaw"] += gap >> 1 if gap < 0 else -(gap >> 1)

        mode = vehicle["mode"]
        aim = vehicle["aim"] if mode == IN_LANE else (point["x"], point["z"])
        dx, dz = (aim[0] << 8) - vehicle["x"] >> 8, (aim[1] << 8) - vehicle["z"] >> 8
        if dx * dx + dz * dz >> 8 < self.aim_reach * speed:
            self.next_point(vehicle, point, first, count)

        self.ground(vehicle)
        if mode == IN_LANE and self.is_step_ahead(vehicle):
            vehicle["state"] = THROWN
        self.bump(vehicle, frame, cars)

    def next_point(self, vehicle: dict, point: dict, first: int, count: int) -> None:
        """The place aimed at is near: the next one, and a turn of eight frames towards it."""
        if vehicle["mode"] == FROM_POINT:
            vehicle["state"] = GONE
            return
        if vehicle["mode"] == ON_PATH:
            number = vehicle["point"] + 1
            if number >= count:
                vehicle["state"] = GONE
                return
            to = self.path[first + number]
            dx, dz = to["x"] - point["x"], to["z"] - point["z"]
            length = math.isqrt(dx * dx + dz * dz) or 1
            vehicle["aim"] = [to["x"], to["z"]]
        else:
            number = wrap(vehicle["point"] + vehicle["lane_step"], count)
            to = self.path[first + number]
            dx, dz = to["x"] - point["x"], to["z"] - point["z"]
            length = math.isqrt(dx * dx + dz * dz) or 1
            aside = LANE_OFFSETS[vehicle["lane"]]
            vehicle["aim"] = [to["x"] + (part(dz << 12, length) * aside >> 8),
                              to["z"] - (part(dx << 12, length) * aside >> 8)]
            dx, dz = vehicle["aim"][0] - point["x"], vehicle["aim"][1] - point["z"]
        vehicle["point"] = number
        vehicle["from"] = [vehicle["vx"], vehicle["vz"]]
        vehicle["turn"] = [part(dx << 12, length) - vehicle["vx"], part(dz << 12, length) - vehicle["vz"]]
        vehicle["progress"], vehicle["left"] = 0, TURN_FRAMES

    def height(self, sector: int, x: int, z: int) -> int:
        return int(self.track.ground(sector, x / motion.METRE, z / motion.METRE) * motion.METRE)

    def ground(self, vehicle: dict) -> None:
        found = self.track.find_from(vehicle["sector"], vehicle["x"] / motion.METRE, vehicle["z"] / motion.METRE)
        vehicle["sector"] = vehicle["sector"] if found == NONE else found
        vehicle["y"] = self.height(vehicle["sector"], vehicle["x"], vehicle["z"])

    def is_step_ahead(self, vehicle: dict) -> bool:
        """Whether the ground 25.6 m ahead breaks: the floors of two sectors, 1.6 m apart, more than 80 cm
        away from each other."""
        x, z = vehicle["x"] + (vehicle["vx"] << 7), vehicle["z"] + (vehicle["vz"] << 7)
        near = self.track.find_from(vehicle["sector"], x / motion.METRE, z / motion.METRE)
        if near == NONE:
            return False
        further = x + (vehicle["vx"] >> 5 << 8), z + (vehicle["vz"] >> 5 << 8)
        far = self.track.find_from(near, further[0] / motion.METRE, further[1] / motion.METRE)
        return far != NONE and abs(self.height(near, *further) - self.height(far, x, z)) > STEEP

    # --- once a car has thrown it

    def slide(self, vehicle: dict, frame: dict, player: dict, cars: list[dict]) -> None:
        vehicle["age"] += part(600, part(frame["step"], 28))
        if vehicle["age"] > THROWN_MOST or vehicle["age"] > THROWN_LEAST and not vehicle.get("seen", True):
            vehicle["state"] = GONE
            return
        if self.is_far(vehicle, player, THROWN_FAR):
            vehicle["state"] = GONE
            return
        if abs(vehicle["vx"]) > 1 or abs(vehicle["vz"]) > 1:
            self.bounce(vehicle)
        vehicle["x"] += vehicle["vx"]
        vehicle["z"] += vehicle["vz"]
        for name in ("vx", "vz"):
            vehicle[name] -= vehicle[name] >> 5
            if vehicle[name] == -1:
                vehicle[name] = 0
        if vehicle["turning"]:
            vehicle["yaw"] += vehicle["turning"]
            vehicle["turning"] -= vehicle["turning"] >> 4
            if abs(vehicle["turning"]) <= 15:
                vehicle["turning"] = 0
        self.ground(vehicle)
        self.bump(vehicle, frame, cars)

    def bounce(self, vehicle: dict) -> None:
        """The walls of its sector push it back (Body_BounceOffWalls)."""
        x, z = vehicle["x"] >> 8, vehicle["z"] >> 8
        corners = self.track.corners_of(vehicle["sector"])
        for number in range(-1, len(corners) - 1):
            wall, end = corners[number], corners[number + 1]
            if wall["edge"] != NONE or not wall["flags"] & 0x1000:
                continue
            nx, nz = wall["normal_x"], wall["normal_z"]
            dx, dz = x - wall["x"], z - wall["z"]
            if nx * dx + nz * dz >> 12 > WALL_REACH:
                continue
            ex, ez = end["x"] - wall["x"], end["z"] - wall["z"]
            if dx * ex + dz * ez < 0:
                if dx * dx + dz * dz > WALL_REACH ** 2:
                    continue
            elif (dx - ex) * ex + (dz - ez) * ez > 0 and (dx - ex) ** 2 + (dz - ez) ** 2 > WALL_REACH ** 2:
                continue
            into = (nx * vehicle["vx"] >> 6) + (nz * vehicle["vz"] >> 6)
            if into < 0:
                push = -into * WALL_GAIN >> 10
                vehicle["vx"] += nx * push >> 12
                vehicle["vz"] += nz * push >> 12

    # --- the cars it meets

    def bump(self, vehicle: dict, frame: dict, cars: list[dict]) -> None:
        """Every car it touches (Entity_BumpCars): the shock throws it."""
        rate = self.tables.step(frame["rate"])
        touched = False                             # never cleared: after one touched, each near one is pushed
        for car in cars:
            dx, dz = vehicle["x"] - car["x"] >> 12, vehicle["z"] - car["z"] >> 12
            if abs(vehicle["y"] - car["y"]) > HEIGHT_RANGE or dx * dx + dz * dz > NEAR:
                continue
            touched = touched or self.touches(vehicle, car, rate)
            if touched and push_car(car, vehicle, rate):
                vehicle["state"], vehicle["age"] = THROWN, 0

    def touches(self, vehicle: dict, car: dict, rate: int) -> bool:
        speed = 1 if vehicle["state"] == THROWN else vehicle["speed"]
        ahead = car["ahead"]
        start = (vehicle["x"] >> 4) - (car["x"] >> 4), (vehicle["z"] >> 4) - (car["z"] >> 4)
        move = ((vehicle["vx"] * speed >> 4) - (car["vx"] * rate >> 15),
                (vehicle["vz"] * speed >> 4) - (car["vz"] * rate >> 15))
        yaw = vehicle["yaw"] * motion.ANGLE
        way = math.sin(yaw), math.cos(yaw)
        if vehicle["model"] in REACHES:
            reach = REACHES[vehicle["model"]]
            return any(closing(start[0] + way[0] * far, start[1] + way[1] * far, move, REACH)
                       for far in (0, reach))
        return closing(*start, move, CENTRES) and any(
            closing(*(start[k] + way[k] * mine - ahead[k] * its for k in (0, 1)), move, ENDS)
            for mine in CAR_ENDS for its in CAR_ENDS)


def closing(x: float, z: float, move: tuple[int, int], limit: int) -> bool:
    """Whether a point that moves comes within a distance, squared, of the middle."""
    ex, ez = x + move[0], z + move[1]
    if x * move[0] + z * move[1] > 0:
        return False
    if ex * move[0] + ez * move[1] < 0:
        return ex * ex + ez * ez < limit
    length = move[0] ** 2 + move[1] ** 2
    return bool(length) and (x * move[1] - z * move[0]) ** 2 / length < limit


def push_car(car: dict, vehicle: dict, rate: int) -> bool:
    """What a car and a vehicle give each other (Car_PushBody), when they close. The car gets a push that does not
    look at its mass, and a turning; the vehicle, the same push, halved for the long ones."""
    long = vehicle["model"] in REACHES
    dx, dz = car["x"] - vehicle["x"] >> 2, car["z"] - vehicle["z"] >> 2
    length = math.isqrt(dx * dx + dz * dz) or 1
    nx, nz = (part(value << 14, length) >> 8 for value in (dx, dz))
    middle = car["x"] + vehicle["x"] >> 1, car["z"] + vehicle["z"] >> 1
    thrown = vehicle["state"] == THROWN
    speed = 1 if thrown else vehicle["speed"]
    closing_x = (car["vx"] * rate >> 11) - vehicle["vx"] * speed
    # The game scales the car's speed along x only: the product for z is put in the height's place and lost. So a
    # shock along z is up to a third weaker than the same one along x.
    closing_z = car["vz"] - vehicle["vz"] * speed
    along = (nx * closing_x >> 6) + (nz * closing_z >> 6)
    if along >= 0:
        return False
    bounce = min(-BOUNCE_LEAST, max(-BOUNCE_MOST, -(along + 0x3000 >> 11) - 17))
    impulse = bounce * along >> 4
    push = nx * impulse >> 6, nz * impulse >> 6
    vehicle["vx"] *= speed
    vehicle["vz"] *= speed
    vehicle["vx"] -= part(push[0] >> long, speed)
    vehicle["vz"] -= part(push[1] >> long, speed)
    ox, oz = middle[0] - vehicle["x"], middle[1] - vehicle["z"]
    vehicle["turning"] += oz * push[0] - ox * push[1] >> long + 13
    for name, value in zip(("vx", "vz"), push):
        car[name] += round(value * 4096 / (3 * car["mass"]))
    arm = middle[0] - car["x"], middle[1] - car["z"]
    turn = arm[1] * (push[0] >> 8) - arm[0] * (push[1] >> 8)
    car["turning"] -= turn * 4096 / (motion.INERTIA * motion.TURNING * car["inertia"])
    car["pushes"].append((push, turn))
    car["hits"] += 1
    return True


def read_car(car: dict) -> dict:
    """What the traffic looks at in a car of the simulation: its place and speed in the game's steps."""
    return {**{name: round(car[name] * motion.METRE) for name in ("x", "y", "z")},
            "vx": round(car["vx"] * motion.VELOCITY), "vz": round(car["vz"] * motion.VELOCITY),
            "ahead": (math.sin(car["heading"]), math.cos(car["heading"])), "heading": car["heading"],
            "turning": car["turning"], "mass": car["mass"], "inertia": car["inertia"], "segment": car["segment"],
            "sector": car["sector"], "point": car["point"], "hits": 0, "pushes": []}
