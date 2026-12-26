"""The traffic's model, on a square road made up for it."""
import math
import struct
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import traffic_model as traffic  # noqa: E402

SIDE = 8000                                 # 100 m, in the plan's units
CORNERS = [(0, 0), (SIDE, 0), (SIDE, SIDE), (0, SIDE), (0, 0), (SIDE, 0)]
FRAME = {"phase": 10, "rate": 21, "step": 28 * 30}


def cartridge() -> bytes:
    """The tables the model reads: a random number is its own place, one level of traffic."""
    rom = bytearray(traffic.LEVELS + 0x100)
    struct.pack_into("<256H", rom, traffic.RANDOM_TABLE, *range(256))
    struct.pack_into("<3I", rom, traffic.BRANCH_CHANCES, 255, 192, 100)
    for level in range(4):
        struct.pack_into("<8I", rom, traffic.LEVELS + 32 * level, 4, 1300, 80, 40, 0, 80, 0, 0)
    return bytes(rom)


def road(placements: tuple = ()) -> SimpleNamespace:
    """A flat square of road, all in one sector without walls."""
    tables = SimpleNamespace(step=lambda rate: min(0xC00, 65536 // rate))
    exact = SimpleNamespace(tables=tables, sectors=[{"inner": traffic.NONE}], find_from=lambda sector, at: 0,
                            corners=lambda sector: [], flags_of=lambda wall: 0)
    return SimpleNamespace(world=lambda rom: exact, segments=[(0, 6), (0, 2)],
                           path=[{"x": x, "z": z, "sector": 0} for x, z in CORNERS], placements=list(placements),
                           ground=lambda sector, x, z: 0.0, find_from=lambda sector, x, z: 0,
                           corners_of=lambda sector: [])


def made(*placements: dict) -> traffic.Traffic:
    return traffic.Traffic(road(placements), cartridge(), 1, 4)


def car(x: float, z: float, **more) -> dict:
    """In metres, facing +x."""
    return traffic.read_car({"x": x, "y": 0.0, "z": z, "vx": 0.0, "vz": 0.0, "heading": math.pi / 2,
                             "turning": 0.0, "mass": 1365.0, "inertia": 2000.0, "segment": 0, "point": 0,
                             "sector": 0, **more})


def vehicle(one: traffic.Traffic, x: float, z: float, vx: int, **more) -> dict:
    found = one.vehicle(x=int(x * traffic.motion.METRE), z=int(z * traffic.motion.METRE), vx=vx, vz=0, sector=0,
                        mode=traffic.FROM_POINT, point=1, segment=0, aim=[SIDE, 0], model=0)
    one.add({**found, "state": traffic.DRIVING, **more})
    return one.slots[0]


class Appears(unittest.TestCase):
    def test_in_front_of_the_player(self):
        one = made()
        one.timer = 2
        player, dice = car(1.0, 0.0), traffic.Dice(cartridge(), 0)
        one.spawn_by_player(player, [], 10, dice)
        self.assertEqual(one.alive, 0)
        one.spawn_by_player(player, [], 10, dice)           # the draw is 1: along the path, 3.2 m aside
        self.assertEqual((one.alive, one.timer, dice.at), (1, 80, 1))
        found = one.slots[0]
        self.assertEqual((found["x"], found["z"], found["vx"], found["model"]), (SIDE << 8, -(256 << 8), 4096, 3))

    def test_not_among_the_cars(self):
        for where, alive in (((0, 0), 0), ((5 << 20, 0), 1), ((50000 << 8, 0), 0)):     # so far, it is near
            one = made()
            one.timer, one.free = 1, (9, where)
            one.spawn_by_player(car(1.0, 0.0), [car(1.0, 0.0)], 10, traffic.Dice(cartridge(), 0))
            self.assertEqual(one.alive, alive)

    def test_at_a_place_of_the_track(self):
        place = {"type": traffic.SPAWN, "x": 0, "z": 0, "segment": 1, "status": 3}
        one = made(place, {**place, "status": 1})
        self.assertEqual(len(one.points), 1)
        for _ in range(2):
            one.run_points(car(50.0, 0.0), 10)
        self.assertEqual((one.alive, one.in_reach, one.points[0]["timer"]), (1, True, 80))
        self.assertEqual(one.slots[0]["vx"], 2048)          # half as fast as one in its lane
        one.run_points(car(300.0, 0.0), 10)
        self.assertEqual(one.points[0]["timer"], 80)


class Drives(unittest.TestCase):
    def test_a_metre_a_frame(self):
        one = made()
        mine = vehicle(one, 0.0, 0.0, 4096)
        one.run(FRAME, car(0.0, 50.0), [])
        self.assertEqual((mine["x"], mine["z"]), (traffic.motion.METRE, 0))

    def test_to_the_next_point(self):
        one = made()
        mine = vehicle(one, 99.0, 0.0, 4096, mode=traffic.IN_LANE, lane_step=1, lane=1)
        one.run(FRAME, car(0.0, 50.0), [])
        self.assertEqual((mine["point"], mine["aim"], mine["left"]), (2, [SIDE, SIDE], traffic.TURN_FRAMES))
        for _ in range(traffic.TURN_FRAMES):
            one.run(FRAME, car(0.0, 50.0), [])
        self.assertEqual(mine["left"], 0)
        self.assertGreater(mine["vz"], 4090)

    def test_gone_when_far(self):
        one = made()
        vehicle(one, 0.0, 0.0, 4096)
        for _ in range(2):
            one.run(FRAME, car(0.0, 400.0), [])
        self.assertEqual((one.slots[0], one.alive), (None, 0))


class Shock(unittest.TestCase):
    def hit(self, dx: float, dz: float, vx: float, vz: float, **more) -> tuple[dict, dict]:
        one = made()
        mine = vehicle(one, 0.0, 50.0, 0, **more)
        other = car(dx, 50.0 + dz, vx=vx, vz=vz)
        one.run(FRAME, other, [other])
        return mine, other

    def test_the_car_is_stopped_and_the_vehicle_thrown(self):
        mine, other = self.hit(-2.5, 0.0, 30.0, 0.0)
        self.assertEqual((mine["state"], other["hits"]), (traffic.THROWN, 1))
        self.assertGreater(mine["vx"], 0)
        self.assertLess(other["vx"], 0)

    def test_a_shock_along_z_is_weaker(self):
        (along_x, _), (along_z, _) = self.hit(-2.5, 0.0, 30.0, 0.0), self.hit(0.0, -2.5, 0.0, 30.0)
        self.assertAlmostEqual(along_z["vz"] / along_x["vx"], 2 / 3, delta=0.02)

    def test_nothing_when_they_part(self):
        mine, other = self.hit(-2.5, 0.0, -30.0, 0.0)
        self.assertEqual((mine["state"], other["hits"]), (traffic.DRIVING, 0))

    def test_thrown_then_gone_once_out_of_sight(self):
        one = made()
        vehicle(one, 0.0, 50.0, 0, state=traffic.THROWN)
        for _ in range(25 + 2):                             # 20 an image, up to 500
            one.run(FRAME, car(20.0, 50.0), [])
        self.assertIsNone(one.slots[0])


def square(number: int, x: int, beyond: dict[int, int]) -> dict:
    """A sector 100 m wide from x on, with what is beyond each of its sides (0: z = 0, 1: the far x...)."""
    ends = [(x, 0), (x + SIDE, 0), (x + SIDE, SIDE), (x, SIDE)]
    return {"inner": traffic.NONE, "corners": [{"x": a, "z": b, "child": beyond.get(side, traffic.NONE)}
                                               for side, (a, b) in enumerate(ends)]}


class Camera(unittest.TestCase):
    """Three squares of 100 m in a row along x."""

    def setUp(self):
        sectors = [square(0, 0, {1: 1}), square(1, SIDE, {1: 2, 3: 0}), square(2, 2 * SIDE, {3: 1})]
        self.camera = traffic.Camera(SimpleNamespace(
            sectors=sectors, corners=lambda number: sectors[number]["corners"], flags_of=lambda wall: 0,
            find_from=lambda sector, at: sector))

    def look(self, x: float, heading: float, sector: int = 0) -> None:
        self.camera.look(car(x, 50.0, heading=heading, sector=sector))

    def sees(self, x: float, sector: int) -> bool:
        return self.camera.sees({"x": int(x * traffic.motion.METRE), "z": 50 * traffic.motion.METRE,
                                 "sector": sector})

    def test_nothing_before_it_looks(self):
        self.assertFalse(self.sees(50.0, 0))

    def test_through_the_open_sides_up_to_125_metres(self):
        self.look(90.0, math.pi / 2)
        self.assertEqual(self.camera.shown, {0, 1, 2})
        self.assertEqual([self.sees(x, number) for x, number in ((95.0, 0), (150.0, 1), (205.0, 2), (215.0, 2))],
                         [True, True, True, False])

    def test_a_side_too_far(self):
        self.look(50.0, math.pi / 2)                        # the third sector is 154 m away
        self.assertEqual(self.camera.shown, {0, 1})

    def test_not_behind(self):
        self.look(50.0, -math.pi / 2)
        self.assertEqual(self.camera.shown, {0})
        self.assertFalse(self.sees(60.0, 0))

    def test_it_comes_to_its_place_behind_the_car(self):
        self.look(50.0, math.pi / 2)
        for _ in range(8):
            self.camera.look(car(60.0, 50.0, heading=0.0), traffic.CAMERA_GAIN)
        self.assertAlmostEqual(self.camera.at[0], 60 * 80 - traffic.CAMERA_BACK, delta=1)


class Reads(unittest.TestCase):
    def test_the_dice_and_the_shortcuts(self):
        dice = traffic.Dice(cartridge(), 255)
        self.assertEqual([dice.draw(), dice.draw()], [0, 1])
        self.assertEqual(traffic.branch_chances(cartridge()), (255, 192, 100))

    def test_a_vehicle(self):
        entity = bytearray(traffic.ENTITY_BYTES)
        struct.pack_into("<i", entity, 0x0C, -5)
        struct.pack_into("<h", entity, 0x4A, 3)
        found = traffic.read_vehicle(bytes(entity), struct.pack("<10i", *range(10)))
        self.assertEqual((found["x"], found["state"], found["aim"], found["lane"]), (-5, 3, [0, 1], 9))

    def test_what_is_no_vehicle(self):
        with self.assertRaises(ValueError):
            traffic.read_vehicle(bytes(10), None)
        with self.assertRaises(ValueError):
            traffic.read_vehicle(bytes(traffic.ENTITY_BYTES), bytes(12))


if __name__ == "__main__":
    unittest.main()
