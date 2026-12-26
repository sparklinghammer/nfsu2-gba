"""The traffic in whole numbers, on the two squares and the car of test_player_model.py."""
import math
import struct
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import player_model  # noqa: E402
import test_player_model as made  # noqa: E402
import traffic_model  # noqa: E402
import vehicle_model as model  # noqa: E402

NONE = model.NONE
METRE = 20480                               # a metre in a place's 1/256ths
FRAME = {"rate": 21, "step": 28 * 30, "phase": 12, "free": (30, (0, 0))}


def cartridge() -> bytes:
    """Level 1: a cap of four, a reach of 1,300, a reload of 80 frames, a speed up to 6 each frame."""
    rom = bytearray(traffic_model.LEVELS + 0x100)
    struct.pack_into("<8i", rom, traffic_model.LEVELS + model.LEVEL_BYTES, 4, 1300, 80, 40, 200000, 1, 80, 120000)
    return bytes(rom)


ANGLES = SimpleNamespace(arc=lambda y, x: round(math.atan2(y, x) * 0x4000 / (2 * math.pi)),
                         sin=made.TABLES.sine, cos=made.TABLES.cosine)
# A path along x through both squares, 25 m apart, in whole units of the plan (an eightieth of a metre).
PATH = [{"x": 2000 * k, "z": 4000, "sector": 0 if k < 4 else 1} for k in range(1, 8)]


def kept(**more) -> dict:
    return {"level": 1, "cap": 4, "alive": 0, "timer": 1, "in_reach": 0, "vehicles": [None] * 8, "points": [],
            **more}


def made_traffic(**more) -> model.Traffic:
    traffic = model.Traffic(cartridge(), made.world(), ANGLES, PATH, [(0, len(PATH))], [], kept(**more))
    traffic.begin_frame(FRAME, lambda: 0, {})
    return traffic


def vehicle(x: float, z: float, vx: int, vz: int, **more) -> model.Vehicle:
    """Driving at a metre and a quarter a frame along its heading, in metres from the corner."""
    fields = {"number": 31, "x": round(x * METRE), "y": 0, "z": round(z * METRE), "vx": vx, "vz": vz, "speed": 6,
              "yaw": ANGLES.arc(vx, vz), "target": 0, "turning": 0, "state": model.DRIVING, "timer": 0, "age": 0,
              "segment": 0, "sector": 0, "model": 0, "seen": True, "lane_step": 1, "point": 1,
              "mode": model.FROM_PLAYER, "aim": [0, 0], "from_": [0, 0], "turn": [0, 0], "progress": 0, "left": 0,
              "lane": 0, **more}
    return model.Vehicle(**fields)


def moving_car(x: float, z: float, speed: int) -> player_model.PlayerCar:
    """Facing +z at ``speed`` in its body's units."""
    car = made.car(x, z)
    car.velocity = [0, 0, speed]
    car.momentum = player_model.scaled(car.velocity, car.mass)
    return car


class Shocks(unittest.TestCase):
    def test_a_car_meets_a_vehicle_coming_at_it(self) -> None:
        traffic = made_traffic()
        car = moving_car(50, 50, 0x8000)
        oncoming = vehicle(50, 52.5, 0, -4096)
        answer = traffic.bump_cars(oncoming, [car])
        self.assertEqual(answer, model.CHECKED | model.HIT)
        self.assertEqual((oncoming.state, oncoming.age), (model.THROWN, 0))
        self.assertTrue(car.flags & player_model.TOUCHED)
        self.assertLess(car.momentum[2], 0x8000 * car.mass >> 12)     # pushed back along z
        self.assertGreater(oncoming.vz, -4096 * 6)                   # and the vehicle slowed

    def test_nothing_when_they_part(self) -> None:
        traffic = made_traffic()
        car = moving_car(50, 50, -0x8000)
        leaving = vehicle(50, 52.5, 0, 4096)
        self.assertEqual(traffic.bump_cars(leaving, [car]), model.CHECKED)
        self.assertEqual(leaving.state, model.DRIVING)

    def test_a_car_far_away_is_not_even_checked(self) -> None:
        traffic = made_traffic()
        self.assertEqual(traffic.bump_cars(vehicle(50, 52.5, 0, -4096), [moving_car(0, 0, 0)]), 0)


class Making(unittest.TestCase):
    def test_the_player_brings_one_64_m_ahead_in_a_lane(self) -> None:
        traffic = made_traffic()
        player = made.car(25, 50)
        player.orientation = [0, 0, -4096, 0, 4096, 0, 4096, 0, 0]          # facing +x, along the path
        player.segment, player.point = 0, 0
        traffic.spawn_by_player(player, [player])
        made_one = next(filter(None, traffic.slots))
        self.assertEqual((made_one.number, made_one.state, made_one.mode), (30, model.NEW, model.FROM_PLAYER))
        self.assertGreater(made_one.x - player.place[0], 64 * METRE)
        self.assertEqual((traffic.alive, traffic.timer), (1, 80))

    def test_none_where_a_car_stands_at_the_entitys_old_place(self) -> None:
        traffic = made_traffic()
        traffic.frame["free"] = (30, (made.car(10, 10).place[0], made.car(10, 10).place[2]))
        player, other = made.car(25, 50), made.car(10, 10)
        player.orientation = [0, 0, -4096, 0, 4096, 0, 4096, 0, 0]
        player.segment, player.point = 0, 0
        traffic.spawn_by_player(player, [player, other, made.car(90, 90)])
        self.assertEqual((traffic.slots, traffic.alive), ([None] * 8, 0))

    def test_a_vehicle_made_where_one_went_keeps_its_turning(self) -> None:
        gone = vars(vehicle(50, 50, 4096, 0, state=model.GONE, turning=-59))
        gone["from"] = gone.pop("from_")                            # as simulate_race.read_traffic keeps it
        traffic = made_traffic(vehicles=[gone] + [None] * 7)
        traffic.run([], made.car(50, 50))
        self.assertEqual(traffic.left_behind, {31: (-59, 0)})
        traffic.frame["free"] = (31, (0, 0))
        player = made.car(25, 50)
        player.orientation = [0, 0, -4096, 0, 4096, 0, 4096, 0, 0]
        player.segment, player.point = 0, 0
        traffic.spawn_by_player(player, [player])
        again = traffic.slots[0]
        self.assertEqual((again.number, again.turning), (31, -59))
        again.state = model.DRIVING
        for _ in range(12):
            traffic.drive(again, [], player)
        self.assertEqual(again.turning, -1)                         # halved, a turn to the left never ends


    def test_two_made_in_one_frame_take_the_first_two_free(self) -> None:
        traffic = made_traffic()
        traffic.frame["second_free"] = (42, (0, 0), (21, 738))
        point = model.SpawnPoint({"type": 42, "x": 0, "z": 0, "segment": 0}, 1, 0)
        for number, turning, age in ((30, 0, 0), (42, 21, 738)):
            vehicle_made = traffic.spawn(point, point.kind, [])
            self.assertEqual((vehicle_made.number, vehicle_made.turning, vehicle_made.age), (number, turning, age))


class Asleep(unittest.TestCase):
    def points(self, timer: int) -> model.Traffic:
        things = [{"type": 42, "status": 1, "x": 25 * METRE, "z": 50 * METRE, "segment": 0}]
        traffic = model.Traffic(cartridge(), made.world(), ANGLES, PATH, [(0, len(PATH))], things,
                                kept(asleep=[(1, timer)]))
        traffic.begin_frame(FRAME, lambda: 0, {})
        return traffic

    def test_a_point_without_the_running_bit_waits_for_the_renderer(self) -> None:
        traffic = self.points(1)
        traffic.run_points(made.car(25, 50))
        traffic.come_to(1, made.car(25, 50))                        # another sleeping entity: not a point
        self.assertEqual((traffic.alive, traffic.in_reach, traffic.asleep[0].timer), (0, False, 1))

    def test_drawn_it_makes_its_vehicle(self) -> None:
        traffic = self.points(1)
        traffic.come_to(0, made.car(25, 50))
        self.assertEqual((traffic.alive, traffic.in_reach, traffic.asleep[0].timer), (1, True, 80))
        self.assertEqual(traffic.slots[0].state, model.NEW)         # made after the vehicles have run


class Reach(unittest.TestCase):
    def test_a_drag_doubles_the_reach_of_the_spawn_points(self) -> None:
        made_here = (cartridge(), made.world(), ANGLES, PATH, [(0, len(PATH))], [], kept())
        self.assertEqual([model.Traffic(*made_here, drag=drag).reach for drag in (False, True)], [1300, 2600])

    def test_the_player_brings_no_vehicle_in_a_drag(self) -> None:
        traffic = made_traffic(timer=5)
        traffic.spawn_by_player(None, [])
        self.assertEqual(traffic.timer, 4)
        traffic.drag = True
        traffic.spawn_by_player(None, [])
        self.assertEqual(traffic.timer, 4)


class Refusals(unittest.TestCase):
    def test_spawn_points_that_are_not_the_tracks_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            model.Traffic(cartridge(), made.world(), ANGLES, PATH, [(0, len(PATH))], [], kept(points=[(1, 0)]))

    def test_a_cut_vehicle_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            model.Vehicle.read(bytes(traffic_model.ENTITY_BYTES - 1), bytes(traffic_model.DRIVE_BYTES))


class Sectors(unittest.TestCase):
    def test_across_an_open_side_but_not_a_textured_wall(self) -> None:
        traffic = made_traffic()
        self.assertEqual(traffic.find_sector(0, 9000, 4000), 1)
        closed = made_traffic()
        closed.world.walls[2].update(flags=player_model.WALL, texture=3)
        self.assertEqual(closed.find_sector(0, 9000, 4000), NONE)
        closed.world.walls[2].update(texture=0)                     # a wall without a texture lets it through
        self.assertEqual(closed.find_sector(0, 9000, 4000), 1)


if __name__ == "__main__":
    unittest.main()
