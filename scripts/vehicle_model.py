"""The traffic in the game's own whole numbers, and what it gives the cars it meets.

A library of ``simulate_race.py``'s ``exact`` comparison, beside ``opponent_model.py``: where
``traffic_model.py`` meets cars kept in metres, this one meets the cars of ``opponent_model.py`` to the unit. It
follows, statement by statement:

- ``src/game/traffic.c``: the vehicles the player brings (Traffic_SpawnByPlayer), the spawn points
  (Traffic_RunSpawnPoint, Traffic_RunSpawnPointAhead) and the making of a vehicle (Traffic_Spawn);
- ``src/game/asm/traffic_run_vehicle.s``, through its C reading ``docs/attempts/traffic_vehicle_08119BA8.c``: a
  vehicle's frame, driving, new, thrown or gone (Traffic_RunVehicle);
- ``src/game/car_wall_hit.c``: a vehicle against every car (Entity_BumpCars) and the shock (Car_PushBody);
- ``src/game/body_walls.c`` (Body_BounceOffWalls) and ``src/game/traffic_sector.c`` (Traffic_FindSector).

The order is the game's. The player's routine brings a vehicle before the car moves; the spawn points and the
vehicles are entities after the cars, the points first since they are placements of the track and the vehicles
spare entities, so they run once every car has moved, before the laps and the places are kept.

Two things are given from outside, being what the model does not simulate:

- the entity the game finds free first and the place still written in it (Entity_Allocate): the dust and the
  thrown pieces share the pool;
- whether a thrown vehicle was drawn the frame before (the renderer's FLAG_DRAWN): one not drawn goes sooner.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import player_model as pm  # noqa: E402
import traffic_model as tm  # noqa: E402
from player_model import part, square_root, word  # noqa: E402

NONE = 0xFFFF
NEW, DRIVING, GONE, THROWN = 0, 1, 2, 3                  # STATE_*
FROM_POINT, FROM_PLAYER, FROM_POINT_FAST = 0, 1, 2       # how it was made, and so how it drives (MODE_*)
SPAWN_AHEAD = 42                                         # the spawn point whose vehicles drive the whole path
BASE_SPEED, TURN_FRAMES, TURN_STEP = 5, 8, 0x200
FAR, THROWN_FAR, STEEP = 0x2000, 1000, 0x4000
THROWN_LONGEST, THROWN_UNSEEN = 2000, 500
FLAG_DRAWN = 4
CHECKED, HIT = 1, 2                                      # Entity_BumpCars' answer
MAX_RATE = 0xC00
SHAPE_LONG, SHAPE_SHORT = 1, 3                           # the bus and the fire engine
LONG_REACH, SHORT_REACH = 0x1000, 0x800
HEIGHT_RANGE, NEAR = 0xFFFF, 0x800
CENTRES, ENDS, REACH = 0xF42400, 0x33A900, 0x672640      # 4,000, 1,840 and 2,600, squared
CAR_ENDS = (832, -576)                                   # sCarEnds
BOUNCE_FLOOR, BOUNCE_CEILING = -22, -17
WALL_BOUNCE = 19                                         # in 1/1024ths
LEVEL_BYTES = 32


def s16(value: int) -> int:
    """What a halfword keeps of a number, read back signed."""
    return (value + 0x8000) % 0x10000 - 0x8000


def u32(value: int) -> int:
    return value % 2 ** 32


class Vehicle:
    """A vehicle's entity and its drive block, by the names of ``traffic_model.read_vehicle``."""

    def __init__(self, **fields) -> None:
        self.__dict__.update(fields)

    @classmethod
    def read(cls, entity: bytes, drive: bytes | None) -> Vehicle:
        return cls.kept(tm.read_vehicle(entity, drive))

    @classmethod
    def kept(cls, fields: dict) -> Vehicle:
        """One from the fields ``read_vehicle`` gives; its turn's start is ``from_``."""
        fields = dict(fields)
        fields["from_"] = list(fields.pop("from"))
        return cls(**fields)

    def same_as(self, game: dict) -> bool:
        """Whether the game has it at the same place, heading and state."""
        return all(getattr(self, name) == game[name] for name in ("x", "y", "z", "yaw", "state"))


class SpawnPoint:
    """A placement where vehicles appear: type 42 makes them drive the whole path, 45 and 46 half as fast."""

    def __init__(self, thing: dict, state: int, timer: int, number: int = NONE) -> None:
        self.number = number                                     # its entity's, the placement's row
        self.kind = FROM_POINT_FAST if thing["type"] == SPAWN_AHEAD else FROM_POINT
        self.x, self.z, self.segment = thing["x"], thing["z"], thing["segment"]
        self.state, self.timer = state, timer


class Traffic:
    """The vehicles of a race in their slots (gTrafficRecords), the spawn points and the counters, from the
    game's own state at a frame (``simulate_race.read_traffic``)."""

    def __init__(self, rom: bytes, world: pm.World, angles, path: list[dict], segments: list[tuple[int, int]],
                 placements: list[dict], kept: dict, drag: bool = False) -> None:
        level = kept["level"] if kept["level"] <= 4 else 3       # Traffic_SetUpLevels; 4 reads past the table
        row = struct.unpack_from("<8i", rom, tm.LEVELS + LEVEL_BYTES * level)
        _cap, self.reach, self.reload, self.aim_reach, _unused, self.speed_up, self.top, self.distance = row
        self.drag = drag
        self.reach <<= drag                                      # a drag doubles the reach of the spawn points
        self.cap = kept["cap"]                                   # gRaceTraffic: 0 in a drift
        self.world, self.angles, self.path, self.segments = world, angles, path, segments
        spawns = [thing for thing in placements if thing["type"] in tm.SPAWNS]
        things = [thing for thing in spawns if thing["status"] & tm.RUNS]
        if len(things) != len(kept["points"]):
            raise ValueError("the spawn points kept are not the track's")
        self.points = [SpawnPoint(thing, state, timer) for thing, (state, timer) in zip(things, kept["points"])]
        # A point without the running bit is run by the renderer alone, when it comes to its sector.
        asleep = [(number, thing) for number, thing in enumerate(placements)
                  if thing["type"] in tm.SPAWNS and not thing["status"] & tm.RUNS]
        self.asleep = {number: SpawnPoint(thing, state, timer, number)
                       for (number, thing), (state, timer) in zip(asleep, kept.get("asleep", []))}
        self.slots = [Vehicle.kept(vehicle) if vehicle else None for vehicle in kept["vehicles"]]
        self.alive, self.timer, self.in_reach = kept["alive"], kept["timer"], bool(kept["in_reach"])
        self.left_behind: dict[int, tuple[int, int]] = {}     # the turning and age a gone vehicle leaves
        self.frame: dict = {}

    def begin_frame(self, frame: dict, draw: Callable[[], int], drawn: dict[int, bool]) -> None:
        """What a frame gives from outside: its rate and step, the frame counter, the random number the player's
        vehicle draws, the entity free first, and which vehicles the renderer drew the frame before."""
        self.frame = {"second_free": frame.get("second_free"), "rate": frame["rate"], "step": frame["step"],
                      "phase": frame["phase"], "free": frame["free"], "draw": draw}
        for vehicle in filter(None, self.slots):
            vehicle.seen = drawn.get(vehicle.number, vehicle.seen)

    # --- The sector and the ground -------------------------------------------------------------------------

    def find_sector(self, last: int, x: int, z: int) -> int:
        """The sector holding a place: the last one, or the first beside it across a side that is open or a
        wall without a texture; one without a floor of its own answers its inner one (Traffic_FindSector)."""
        world = self.world
        if world.holds(last, x, z):
            return last
        for corner in world.corners(last):
            wall = 0 if corner["edge"] != NONE else corner["flags"] & pm.WALL
            if corner["child"] != NONE and (not wall or corner["texture"] == 0) and \
                    world.holds(corner["child"], x, z):
                return world.stands_for(corner["child"])
        return NONE

    def settle(self, vehicle: Vehicle) -> None:
        """Its sector found again from its place, kept when none holds it, and its height on that ground."""
        found = self.find_sector(vehicle.sector, vehicle.x >> 8, vehicle.z >> 8)
        if found != NONE:
            vehicle.sector = found
        vehicle.y = self.world.ground(vehicle.sector, vehicle.x >> 8, vehicle.z >> 8)

    # --- Where they appear ---------------------------------------------------------------------------------

    def spawn_by_player(self, player: pm.PlayerCar, cars: list) -> None:
        """A vehicle every ``reload`` frames while fewer than four are out, unless a spawn point was in reach
        the frame before (Traffic_SpawnByPlayer). The player's car does not call it in a drag."""
        if self.drag:
            return
        if self.in_reach:
            self.in_reach = False
            return
        if not self.cap or self.alive >= tm.PLAYER_SPAWNS:
            return
        self.timer = self.timer - 1 & 0xFF
        if self.timer:
            return
        if self.spawn(player, FROM_PLAYER, cars) is not None:
            self.alive += 1
        self.timer = self.reload & 0xFF

    def run_points(self, player: pm.PlayerCar) -> None:
        """Each spawn point, in the order of the placements: within reach of the player and under the cap, a
        vehicle every ``reload`` frames (Traffic_RunSpawnPoint)."""
        for point in self.points:
            self.run_point(point, player)

    def run_point(self, point: SpawnPoint, player: pm.PlayerCar) -> None:
        if not self.cap or self.alive >= self.cap:
            return
        if point.state == 1:
            dx = (player.place[0] >> 8) - (point.x >> 8) >> 8
            dz = (player.place[2] >> 8) - (point.z >> 8) >> 8
            if u32(dx * dx + dz * dz) >= self.reach:
                return
            self.in_reach = True
            point.timer = s16(point.timer - 1)
            if point.timer > 0:
                return
            if self.spawn(point, point.kind, []) is not None:
                self.alive += 1
            point.timer = self.reload
        elif point.state == 0:
            point.state, point.timer = 1, 0

    def come_to(self, number: int, player: pm.PlayerCar) -> None:
        """The renderer comes to a sleeping entity as it draws the frame (Render_AddEntities;
        ``drawn_sectors_model.py`` tells which): a spawn point is run."""
        if number in self.asleep:
            self.run_point(self.asleep[number], player)

    def free_entity(self) -> tuple[int, tuple[int, int], tuple[int, int]]:
        """The entity Entity_Allocate gives, the place still written in it and the turning and the age it keeps:
        the first free one as the game had it, or, once that is taken this frame, the second one; a
        recording without the second gives the next one no vehicle holds. The turning and age are the game's when
        the recording has them, else those a vehicle of the model left there."""
        number, place, *kept = self.frame["free"]
        used = {vehicle.number for vehicle in self.slots if vehicle}
        if number in used and self.frame.get("second_free"):
            number, place, *kept = self.frame["second_free"]
        if number in used:
            number = next(other for other in range(number, number + tm.SLOTS + 1) if other not in used)
            place, kept = (0, 0), []
        return number, tuple(place), tuple(kept[0]) if kept else self.left_behind.get(number, (0, 0))

    def spawn(self, source, kind: int, cars: list) -> Vehicle | None:
        """A vehicle made by the player's car or a spawn point (Traffic_Spawn), and put in the first slot free;
        ``None`` when it is not made."""
        number, stale, (turning, age) = self.free_entity()
        if number == NONE or not self.cap:
            return None
        first, count = self.segments[source.segment]
        # Its turning and its age are not set: they are what the entity's last user left. A vehicle made where
        # a thrown one went keeps on turning, by a unit a frame for ever when that was to the left.
        vehicle = Vehicle(number=number, state=NEW, speed=1, timer=0, age=age, turning=turning, lane=0,
                          lane_step=0, progress=0, seen=True)
        if kind == FROM_PLAYER:
            if not self.from_player(vehicle, source, cars, first, count, stale):
                return None
        else:
            self.from_point(vehicle, source, kind, first)
        vehicle.mode, vehicle.segment = kind, source.segment
        vehicle.model = u32(self.frame["phase"]) % tm.KINDS
        vehicle.left, vehicle.flags = 0, 0
        vehicle.from_, vehicle.turn = [0, 0], [vehicle.vx, vehicle.vz]
        self.slots[self.slots.index(None)] = vehicle
        return vehicle

    def from_player(self, vehicle: Vehicle, source: pm.PlayerCar, cars: list, first: int, count: int,
                    stale: tuple[int, int]) -> bool:
        """64 m along the path from the player's point, the way its car faces, in a lane drawn at random; not
        made when a car or another vehicle is within 9.7 m. The player's point is never brought up to date in
        a race: the walk always starts at the path's first point."""
        path = self.path
        start = source.point
        here = path[first + start]
        point = tm.wrap(start + 1, count)
        to = path[first + point]
        dot = word((to["x"] - here["x"]) * source.orientation[6] + source.orientation[8] * (to["z"] - here["z"]))
        direction = 1
        if dot <= 0:
            direction, here, to, point = -1, to, here, start
        if self.frame["draw"]() & FROM_PLAYER:
            vehicle.lane_step, lane = 1, 0
        else:
            vehicle.lane_step, lane = -1, 2
        x, z = source.place[0] >> 8, source.place[2] >> 8
        dx, wz = to["x"] - x, to["z"] - z
        while word(dx * dx + wz * wz) <= tm.SPAWN_DISTANCE:
            here, point = to, tm.wrap(point + direction, count)
            to = path[first + point]
            dx, wz = to["x"] - x, to["z"] - z
        # The cars are looked for around the entity's old place, which is only then set: and the last car of
        # the race is left out, the loop counting the opponents from the first entity.
        for car in cars[:len(cars) - 1]:
            ox, oz = car.place[0] - stale[0] >> 8, car.place[2] - stale[1] >> 8
            if word(ox * ox + oz * oz) <= tm.CLEAR_DISTANCE:
                return False
        vehicle.x, vehicle.z = word((dx << 8) + source.place[0]), word((wz << 8) + source.place[2])
        for other in self.slots:
            if other:
                ox, oz = other.x - vehicle.x >> 8, other.z - vehicle.z >> 8
                if word(ox * ox + oz * oz) <= tm.CLEAR_DISTANCE:
                    return False
        vehicle.sector = to["sector"]
        if vehicle.lane_step != direction:
            here, to, point = to, here, tm.wrap(point - direction, count)
        vehicle.point, vehicle.y = point, source.place[1]
        dx, dz = to["x"] - here["x"], to["z"] - here["z"]
        length = square_root(word(dx * dx + dz * dz))
        vehicle.yaw = vehicle.target = s16(self.angles.arc(dx, dz))
        vehicle.vx, vehicle.vz = part(word(dx << 12), length), part(word(dz << 12), length)
        across = word(vehicle.vx * tm.LANE_OFFSETS[lane]), word(vehicle.vz * tm.LANE_OFFSETS[lane])
        vehicle.x, vehicle.z = word(vehicle.x + across[1]), word(vehicle.z - across[0])
        vehicle.aim = [to["x"] + (across[1] >> 8), to["z"] - (across[0] >> 8)]
        vehicle.lane = lane
        return True

    def from_point(self, vehicle: Vehicle, source: SpawnPoint, kind: int, first: int) -> None:
        """At the first point of the point's own path, towards the second: at half speed for type 45 and 46."""
        here, to = self.path[first], self.path[first + 1]
        vehicle.point, vehicle.sector = 1, here["sector"]
        vehicle.x, vehicle.z, vehicle.y = here["x"] << 8, here["z"] << 8, 0
        dx, dz = to["x"] - here["x"], to["z"] - here["z"]
        length = square_root(word(dx * dx + dz * dz))
        vehicle.yaw = vehicle.target = s16(self.angles.arc(dx, dz))
        size = 12 if kind == FROM_POINT_FAST else 11
        vehicle.vx, vehicle.vz = part(word(dx << size), length), part(word(dz << size), length)
        vehicle.aim = [to["x"], to["z"]]

    # --- A frame of each ----------------------------------------------------------------------------------

    def run(self, cars: list, player: pm.PlayerCar) -> None:
        """Every vehicle, in the order of their entities, a frame on (Traffic_RunVehicle)."""
        for vehicle in sorted(filter(None, self.slots), key=lambda one: one.number):
            if not self.cap:
                return
            if vehicle.state == DRIVING:
                self.drive(vehicle, cars, player)
            elif vehicle.state == NEW:
                vehicle.y = self.world.ground(vehicle.sector, vehicle.x >> 8, vehicle.z >> 8)
                vehicle.state = DRIVING
            elif vehicle.state == THROWN:
                self.slide(vehicle, cars, player)
            elif vehicle.state == GONE:
                self.slots[self.slots.index(vehicle)] = None
                self.alive -= 1
                self.left_behind[vehicle.number] = vehicle.turning, vehicle.age

    def is_far(self, vehicle: Vehicle, player: pm.PlayerCar, limit: int) -> bool:
        dx = (player.place[0] >> 8) - (vehicle.x >> 8) >> 8
        dz = (player.place[2] >> 8) - (vehicle.z >> 8) >> 8
        return abs(word(dx * dx + dz * dz)) > limit

    def near_aim(self, vehicle: Vehicle, aim: tuple[int, int], speed: int) -> bool:
        dx, dz = word((aim[0] << 8) - vehicle.x) >> 8, word((aim[1] << 8) - vehicle.z) >> 8
        return u32(word(dx * dx + dz * dz) >> 8) < u32(self.aim_reach * speed)

    def drive(self, vehicle: Vehicle, cars: list, player: pm.PlayerCar) -> None:
        vehicle.speed = BASE_SPEED
        vehicle.timer = vehicle.timer + 1 & 0xFFFF
        if vehicle.timer >= self.speed_up:
            if u32(vehicle.speed) < u32(self.top):
                vehicle.speed += 1
            vehicle.timer = 0
        speed = vehicle.speed
        if self.is_far(vehicle, player, FAR):
            vehicle.state = GONE
            return
        first, count = self.segments[vehicle.segment]
        point = self.path[first + vehicle.point]
        if vehicle.left:
            self.turn_on(vehicle)
        vehicle.x, vehicle.z = word(vehicle.x + word(vehicle.vx * speed)), word(vehicle.z + word(vehicle.vz * speed))
        if vehicle.turning:
            vehicle.yaw = s16(vehicle.yaw + vehicle.turning)
            vehicle.turning >>= 1               # a turn to the left never ends: -1 halved stays -1
            if not vehicle.turning:
                vehicle.speed, vehicle.timer = 1, 0
        elif vehicle.yaw != vehicle.target:
            gap = vehicle.yaw - vehicle.target
            vehicle.yaw = s16(vehicle.yaw + (gap >> 1) if gap < 0 else vehicle.yaw - (gap >> 1))
        if vehicle.mode == FROM_PLAYER:
            if self.near_aim(vehicle, vehicle.aim, speed):
                self.next_in_lane(vehicle, point, first, count)
        elif vehicle.mode == FROM_POINT_FAST:
            if self.near_aim(vehicle, (point["x"], point["z"]), speed):
                self.next_on_path(vehicle, point, first, count)
        elif self.near_aim(vehicle, (point["x"], point["z"]), speed):
            vehicle.state = GONE                # its frame still runs to the end
        self.settle(vehicle)
        if vehicle.mode == FROM_PLAYER and self.steep_ahead(vehicle):
            vehicle.state = THROWN
        self.bump_cars(vehicle, cars)

    def turn_on(self, vehicle: Vehicle) -> None:
        """A frame of the eight-frame turn to the point aimed at; at its end, straight at that point."""
        vehicle.progress = word(vehicle.progress + TURN_STEP)
        vehicle.left -= 1
        vehicle.vx = word(vehicle.from_[0] + (word(vehicle.turn[0] * vehicle.progress) >> 12))
        vehicle.vz = word(vehicle.from_[1] + (word(vehicle.progress * vehicle.turn[1]) >> 12))
        vehicle.yaw = s16(self.angles.arc(vehicle.vx, vehicle.vz))
        vehicle.target = vehicle.yaw
        if not vehicle.left:
            dx, dz = vehicle.aim[0] - (vehicle.x >> 8), vehicle.aim[1] - (vehicle.z >> 8)
            length = square_root(word(dx * dx + dz * dz))
            vehicle.vx, vehicle.vz = part(word(dx << 12), length), part(word(dz << 12), length)

    def next_in_lane(self, vehicle: Vehicle, here: dict, first: int, count: int) -> None:
        number = tm.wrap(vehicle.point + vehicle.lane_step, count)
        to = self.path[first + number]
        vehicle.point = number
        dx, dz = to["x"] - here["x"], to["z"] - here["z"]
        length = square_root(word(dx * dx + dz * dz))
        unit_x, unit_z = part(word(dx << 12), length), part(word(dz << 12), length)
        offset = tm.LANE_OFFSETS[vehicle.lane]
        vehicle.aim = [to["x"] + (word(unit_z * offset) >> 8), to["z"] - (word(offset * unit_x) >> 8)]
        dx, dz = vehicle.aim[0] - here["x"], vehicle.aim[1] - here["z"]
        self.start_turn(vehicle, part(word(dx << 12), length), part(word(dz << 12), length))

    def next_on_path(self, vehicle: Vehicle, here: dict, first: int, count: int) -> None:
        number = vehicle.point + 1
        if number >= count:
            vehicle.state = vehicle.mode        # FROM_POINT_FAST is GONE's number
            return
        to = self.path[first + number]
        vehicle.point = number
        dx, dz = to["x"] - here["x"], to["z"] - here["z"]
        length = square_root(word(dx * dx + dz * dz))
        vehicle.aim = [to["x"], to["z"]]
        self.start_turn(vehicle, part(word(dx << 12), length), part(word(dz << 12), length))

    def start_turn(self, vehicle: Vehicle, unit_x: int, unit_z: int) -> None:
        vehicle.from_ = [vehicle.vx, vehicle.vz]
        vehicle.turn = [word(unit_x - vehicle.vx), word(unit_z - vehicle.vz)]
        vehicle.progress, vehicle.left = 0, TURN_FRAMES

    def steep_ahead(self, vehicle: Vehicle) -> bool:
        """Whether the ground breaks 25.6 m ahead: two sectors 1.6 m apart whose floors are more than 80 cm
        from each other."""
        x = word(vehicle.x + (vehicle.vx << 7)) >> 8
        z = word(vehicle.z + (vehicle.vz << 7)) >> 8
        near = self.find_sector(vehicle.sector, x, z)
        if near == NONE:
            return False
        x, z = x + (vehicle.vx >> 5), z + (vehicle.vz >> 5)
        far = self.find_sector(near, x, z)
        if far == NONE:
            return False
        near_height = self.world.ground(near, x, z)
        x, z = x - (vehicle.vx >> 5), z - (vehicle.vz >> 5)
        far_height = self.world.ground(far, x, z)
        return abs(word(near_height - far_height)) > STEEP

    def slide(self, vehicle: Vehicle, cars: list, player: pm.PlayerCar) -> None:
        """A frame of a thrown vehicle: it ages, slides, spins and bounces off the walls, and goes after 2,000,
        or after 500 when it was not drawn, or once 101 m from the player."""
        vehicle.age = vehicle.age + part(600, part(self.frame["step"], 28)) & 0xFFFF
        if vehicle.age > THROWN_UNSEEN and (vehicle.age > THROWN_LONGEST or not vehicle.seen):
            vehicle.state = GONE
            return
        if self.is_far(vehicle, player, THROWN_FAR):
            vehicle.state = GONE
            return
        if abs(vehicle.vx) > 1 or abs(vehicle.vz) > 1:
            self.bounce_off_walls(vehicle)
        vehicle.x, vehicle.z = word(vehicle.x + vehicle.vx), word(vehicle.z + vehicle.vz)
        vehicle.vx -= vehicle.vx >> 5
        if vehicle.vx == -1:
            vehicle.vx = 0
        vehicle.vz -= vehicle.vz >> 5
        if vehicle.vz == -1:
            vehicle.vz = 0
        if vehicle.turning:
            vehicle.yaw = s16(vehicle.yaw + vehicle.turning)
            vehicle.turning -= vehicle.turning >> 4
            if abs(vehicle.turning) <= 15:
                vehicle.turning = 0
        self.settle(vehicle)
        self.bump_cars(vehicle, cars)

    def bounce_off_walls(self, vehicle: Vehicle) -> None:
        """The walls of its sector within a metre push it back by a fiftieth (Body_BounceOffWalls)."""
        x, z = vehicle.x >> 8, vehicle.z >> 8
        corners = self.world.corners(vehicle.sector)
        wall = corners[-1]
        for point in corners:
            if wall["edge"] == NONE and wall["flags"] & pm.WALL and \
                    word(wall["normal_x"] * (x - wall["x"]) + wall["normal_z"] * (z - wall["z"])) >> 12 \
                    <= pm.WALL_REACH:
                dx, dz = x - wall["x"], z - wall["z"]
                px, pz = point["x"], point["z"]
                if word(dx * (px - wall["x"]) + (pz - wall["z"]) * dz) < 0:
                    far = word(dx * dx + dz * dz) > pm.END_REACH
                else:
                    far = word((x - px) * (wall["x"] - px) + (z - pz) * (wall["z"] - pz)) < 0 and \
                        word((x - px) * (x - px) + (z - pz) * (z - pz)) > pm.END_REACH
                if not far:
                    nx, nz = wall["normal_x"], wall["normal_z"]
                    along = word((word(nx * vehicle.vx) >> 6) + (word(nz * vehicle.vz) >> 6))
                    if along < 0:
                        impulse = word(along * -WALL_BOUNCE) >> 10
                        vehicle.vx = word(vehicle.vx + (word(nx * impulse) >> 12))
                        vehicle.vz = word(vehicle.vz + (word(impulse * nz) >> 12))
            wall = point

    # --- The cars it meets --------------------------------------------------------------------------------

    def step(self) -> int:
        """The frame's step for the cars' moves, at most 0xC00 (Math_Reciprocal of gFrameRate << 8)."""
        return min(MAX_RATE, self.world.tables.reciprocal(self.frame["rate"] << 8))

    def bump_cars(self, vehicle: Vehicle, cars: list) -> int:
        """Every car against the vehicle over the frame (Entity_BumpCars): bit 0 of the answer for a car within
        ``distance``, bit 1 for one it met, which throws it. As between two cars the contact is never cleared:
        once one car is touched each near one after it is pushed. A bus or a fire engine is tested by its centre
        and a point ahead, and that test replaces the contact instead of adding to it."""
        rate = self.step()
        result, reach, touched = 0, 0, False
        thrown = vehicle.state == THROWN
        move = (vehicle.vx >> 4, vehicle.vz >> 4) if thrown else \
            (word(vehicle.vx * vehicle.speed) >> 4, word(vehicle.vz * vehicle.speed) >> 4)
        for car in cars:
            dx, dz = word(vehicle.x - car.place[0]) >> 12, word(vehicle.z - car.place[2]) >> 12
            distance = u32(dx * dx + dz * dz)
            if distance > u32(self.distance):
                continue
            result |= CHECKED
            if abs(word(vehicle.y - car.place[1])) > HEIGHT_RANGE or word(distance) > NEAR:
                continue
            if vehicle.model in (SHAPE_LONG, SHAPE_SHORT):
                shift, reach = 1, LONG_REACH if vehicle.model == SHAPE_LONG else SHORT_REACH
            else:
                shift = 0
            start = vehicle.x >> 4, vehicle.z >> 4
            end = start[0] + move[0], start[1] + move[1]
            other_start = car.place[0] >> 4, car.place[2] >> 4
            other_end = ((word(car.velocity[0] * rate) >> 15) + other_start[0],
                         (word(car.velocity[2] * rate) >> 15) + other_start[1])
            sine, cosine = self.angles.sin(vehicle.yaw), self.angles.cos(vehicle.yaw)
            if not reach:
                if approach(start, end, other_start, other_end, CENTRES):
                    for mine in CAR_ENDS:
                        ahead = word(sine * mine) >> 14, word(cosine * mine) >> 14
                        for its in CAR_ENDS:
                            back = (word(car.orientation[6] * its) >> 12, word(car.orientation[8] * its) >> 12)
                            touched |= approach(
                                (start[0] + ahead[0], start[1] + ahead[1]), (end[0] + ahead[0], end[1] + ahead[1]),
                                (other_start[0] + back[0], other_start[1] + back[1]),
                                (other_end[0] + back[0], other_end[1] + back[1]), ENDS)
            else:
                touched = approach(start, end, other_start, other_end, REACH)
                ahead = word(sine * reach) >> 14, word(cosine * reach) >> 14
                touched |= approach((start[0] + ahead[0], start[1] + ahead[1]),
                                    (end[0] + ahead[0], end[1] + ahead[1]), other_start, other_end, REACH)
            if touched and push_car(self, car, vehicle, shift):
                car.flags |= pm.TOUCHED
                vehicle.state, vehicle.age = THROWN, 0
                result |= HIT
        return result


def approach(start: tuple[int, int], end: tuple[int, int], other_start: tuple[int, int],
             other_end: tuple[int, int], limit: int) -> bool:
    """Whether two points that move over a step come within a squared distance (car_wall_hit.c's Approach)."""
    return pm.closes_in((other_start[0] - start[0], other_start[1] - start[1]),
                        (other_end[0] - end[0], other_end[1] - end[1]), limit)


def normalized(vector: list[int]) -> list[int]:
    """A vector of words brought to the length 1 in 1.14 (Vector_Normalize14)."""
    length = square_root(word(sum(value * value for value in vector)))
    return [part(word(value << 14), length) for value in vector]


def push_car(traffic: Traffic, car: pm.PlayerCar, vehicle: Vehicle, shift: int) -> bool:
    """The shock between a car and a vehicle at their midpoint, along the way from the vehicle to the car
    (Car_PushBody). The vehicle is pushed back, halved for a bus or a fire engine, and turned; the car gets the
    same push in its momentum and a turn. Whether they closed.

    The game scales the car's speed along x only: the product for z is written in the height's place and lost,
    so a shock along z is up to a third weaker than the same along x."""
    rate = traffic.step()
    way = normalized([car.place[0] - vehicle.x >> 2, 0, car.place[2] - vehicle.z >> 2])
    nx, nz = way[0] >> 8, way[2] >> 8
    middle = car.place[0] + vehicle.x >> 1, car.place[2] + vehicle.z >> 1
    car_arm = word(middle[0] - car.place[0]), word(middle[1] - car.place[2])
    vehicle_arm = word(middle[0] - vehicle.x), word(middle[1] - vehicle.z)
    thrown = vehicle.state == THROWN
    moving = (vehicle.vx, vehicle.vz) if thrown else \
        (word(vehicle.vx * vehicle.speed), word(vehicle.vz * vehicle.speed))
    closing_x = word((word(car.velocity[0] * rate) >> 11) - moving[0])
    closing_z = word(car.velocity[2] - moving[1])
    along = word((word(nx * closing_x) >> 6) + (word(nz * closing_z) >> 6))
    if along >= 0:
        return False
    bounce = min(BOUNCE_CEILING, max(BOUNCE_FLOOR, -(word(along + 0x3000) >> 11) - 17))
    if not thrown:
        vehicle.vx, vehicle.vz = moving
    impulse = word(bounce * along) >> 4
    push = word(nx * impulse) >> 6, word(nz * impulse) >> 6
    if thrown:
        vehicle.vx, vehicle.vz = word(vehicle.vx - (push[0] >> shift)), word(vehicle.vz - (push[1] >> shift))
    else:
        vehicle.vx = word(vehicle.vx - part(push[0] >> shift, vehicle.speed))
        vehicle.vz = word(vehicle.vz - part(push[1] >> shift, vehicle.speed))
    turn = word(vehicle_arm[1] * push[0] - vehicle_arm[0] * push[1])
    vehicle.turning = word(vehicle.turning + (turn >> shift + 13))
    car.momentum[0] = word(car.momentum[0] + push[0])
    car.momentum[2] = word(car.momentum[2] + push[1])
    small = push[0] >> 8, push[1] >> 8
    car.angularMomentum[1] = word(car.angularMomentum[1] - word(car_arm[1] * small[0] - car_arm[0] * small[1]))
    car.update_velocities()
    car.struck("vehicle", impulse)
    return True
