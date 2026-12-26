"""The player's car, on a square made up for it and with made-up tables."""
import copy
import math
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import player_model as model  # noqa: E402

NONE = model.NONE
SIDE, PULL, RATE = 8000, 1228, 21           # 100 m; the race's gravity; 21 frames a game second
A, B, RIGHT, LEFT = 1, 2, 0x10, 0x20


def cartridge() -> bytes:
    rom = bytearray(model.BUTTON_TESTS + 0x200)
    sines = (round(16384 * math.sin(k * math.pi / 8192)) for k in range(8192))
    struct.pack_into("<8192h", rom, model.SINES, *sines)
    struct.pack_into("<8193i", rom, model.RECIPROCALS, *((1 << 24) // (k + 1) for k in range(8193)))
    handling = {"gears": 4, "driveFactor": 0x8000, "idleSpeed": 900, "drag": 4, "yawDamping": 0x800}
    for name, value in handling.items():
        struct.pack_into("<i", rom, model.HANDLING + model.HANDLING_FIELDS[name], value)
    samples = model.HANDLING + 0x1000
    struct.pack_into("<8i", rom, samples, *range(0, 8 * 512, 512))
    struct.pack_into("<4i", rom, model.YAW_DAMPING, 7, 0, 0x1800, samples + 0x08000000)
    struct.pack_into("<8i", rom, samples + 0x40, *[0x1000] * 8)
    struct.pack_into("<4i", rom, model.REAR_GRIP, 7, 0, 0x1800, samples + 0x08000040)
    for row in (0, 1, model.DRAG_ROWS, model.DRAG_ROWS + 1):
        tests = [(A, A, 0, 0), (B, B, 0, 0), (0x20, 0x20, 0, 0), (0x10, 0x10, 0, 0), (0, 0, 0x200, 0x200),
                 (0, 0, 0x100, 0x100), (0x82, 0x82, 0, 0), (0x41, 0x41, 0, 0)]
        for number, test in enumerate(tests):
            struct.pack_into("<4H", rom, model.BUTTON_TESTS + 64 * row + 8 * number, *test)
    return bytes(rom)


TABLES = model.Tables(cartridge())


def wall(x: int, z: int, normal: tuple[int, int], **more: int) -> dict:
    return {"x": x, "z": z, "wall_top": -200, "flags": model.WALL, "child": NONE, "edge": NONE, "floor": 0,
            "normal_x": normal[0], "normal_z": normal[1], **more}


def square(left: int, side: int = SIDE) -> list[dict]:
    """Closed all round; its sides look towards -x, +z, +x and -z, their normals inside."""
    return [wall(left, 0, (4096, 0)), wall(left, side, (0, -4096)), wall(left + side, side, (-4096, 0)),
            wall(left + side, 0, (0, 4096))]


def sector(first: int, **more: int) -> dict:
    return {"first": first, "count": 4, "floor": 1, "inner": NONE, "flags": 0, "height": 0, "plane": NONE,
            "normal_x": 0, "normal_y": 4096, "normal_z": 0, **more}


def world(**more: int) -> model.World:
    """Two squares side by side, open to each other."""
    first, second = square(0), square(SIDE)
    first[2].update(flags=0, child=1)
    second[0].update(flags=0, child=0)
    return model.World(TABLES, [sector(0, **more), sector(4)], [*first, *second])


def car(x: float = 50.0, z: float = 50.0, **more) -> model.PlayerCar:
    """In metres, at rest and facing +z, in first gear."""
    block = bytearray(model.CAR_BYTES)

    def put(at: int, *values: int) -> None:
        struct.pack_into(f"<{len(values)}i", block, at, *values)

    place = [round(x * 20480), 0, round(z * 20480)]
    for name, value in {"gear": model.FIRST, "driveScale": 0x8000, "revBoost": 0x1000, "curveRange": 8000,
                        "upshiftSpeed": 7000, "shiftSpeed": 6000, "engineSpeed": 900, "mass": 4096,
                        "inverseMass": 4096,
                        "inertia": 150000, "inverseInertia": 112}.items():
        put(model.CAR_FIELDS[name], value)
    put(model.CAR_LISTS["position"][0], place[0], -4300, place[2])
    put(model.CAR_LISTS["turn"][0], 0, 0, 0, 4096)
    put(model.CAR_LISTS["orientation"][0], 4096, 0, 0, 0, 4096, 0, 0, 0, 4096)
    put(model.CAR_LISTS["ratio"][0], -100000, 0, 110000, 70000, 50000, 40000, 30000, 25000)
    put(model.CAR_LISTS["curve"][0], *[3000] * 10)
    for number, (side, ahead) in enumerate(((15000, 26000), (-15000, 26000), (15000, -26000), (-15000, -26000))):
        at = model.WHEEL + model.WHEEL_BYTES * number
        for name, value in {"stiffness": 160, "damping": 60, "driveShare": 4096, "brakeForce": 20000,
                            "radius": 8192, "sideGripBase": 4096}.items():
            put(at + model.WHEEL_FIELDS[name], value)
        put(at + model.WHEEL_LISTS["place"][0], side, 0, ahead)
    entity = bytearray(model.ENTITY_BYTES)
    struct.pack_into("<3i", entity, 0x0C, *place)
    found = model.PlayerCar.read(bytes(entity), bytes(block))
    vars(found).update(more)
    return found


def run(one: model.PlayerCar, frames: int, buttons: int, where: model.World | None = None,
        gearbox: int = 0) -> None:
    for _ in range(frames):
        model.drive(where or world(), one, buttons, gearbox, RATE, PULL)


class Numbers(unittest.TestCase):
    def test_the_consoles_arithmetic(self):
        self.assertEqual(model.word(2 ** 31), -2 ** 31)
        self.assertEqual((model.part(-7, 2), model.part(7, -2), model.part(-8, -2)), (-3, -3, 4))
        self.assertEqual(model.times(-1, 1), -1)                    # cut downwards
        self.assertEqual(model.square_root(0), 1)
        self.assertEqual(TABLES.reciprocal(0x8000), TABLES.reciprocals[0x1000] >> 3)
        self.assertEqual(TABLES.reciprocal(-64), -TABLES.reciprocal(64))
        for angle in (0, 1000, 5000, -3000, -8000):
            found = model.arc_tangent(round(10000 * math.sin(angle * math.pi / 8192)),
                                      round(10000 * math.cos(angle * math.pi / 8192)))
            self.assertLess(abs(found - angle), 30)

    def test_a_curve_jumps_at_its_second_sample(self):
        self.assertEqual(model.read_samples(TABLES.yaw_damping, 1023), 0)
        self.assertEqual(model.read_samples(TABLES.yaw_damping, 1024), 512)
        self.assertEqual(model.read_samples(TABLES.yaw_damping, 9999), 6 * 512)


class Torque(unittest.TestCase):
    def test_a_speed_under_zero_reads_the_words_before_the_curve(self):
        one = car(curve=[3000] * 9 + [0], revBoost=1000, shiftSpeed=200, launch=5, centre=[7, 8, 9])
        self.assertEqual(one.torque_at(4500), 3000)
        self.assertEqual(one.torque_at(-500), 3000)                 # cut towards zero: still the first sample
        self.assertEqual(one.torque_at(-1000), 1000)                # 1000 a sample
        self.assertEqual(one.torque_at(-1500), 0)
        self.assertEqual([one.sample(number) for number in (-2, -8, -9, -11)], [200, 5, 9, 7])

    def test_too_far_under_zero_is_refused(self):
        with self.assertRaises(IndexError):
            car().sample(-12)


class Ground(unittest.TestCase):
    def test_the_sector_of_a_place(self):
        one = world()
        self.assertEqual(one.find_near(0, 100, 100), 0)
        self.assertEqual(one.find_near(0, SIDE + 100, 100), 1)
        self.assertEqual(one.find_near(0, -100, 100), NONE)
        self.assertEqual(one.find_from(1, [100 << 8, 0, 100 << 8]), 0)

    def test_a_slope(self):
        one = world(normal_x=-409, normal_y=4076)
        self.assertAlmostEqual(one.ground(0, 1000, 0) / 256, 100, delta=1)

    def test_a_raised_floor(self):
        walls = square(0, 2000)
        for corner, edge in zip(walls, (0, 0, 1, 1)):
            corner["edge"] = edge
        moved = {"floors": {0: 0, 1: -256}, "walls": {}, "open": (1,), "closed": ()}
        one = model.World(TABLES, [sector(0, plane=0)], walls, moved)
        self.assertAlmostEqual(one.ground(0, 2000, 100) / 256, -256, delta=3)
        self.assertFalse(one.flags_of(walls[2]) & model.WALL)


class Drives(unittest.TestCase):
    def test_at_rest(self):
        one = car()
        run(one, 60, 0)
        self.assertEqual((one.place[0], one.place[2], one.speed), (50 * 20480, 50 * 20480, 0))
        self.assertEqual(one.gear, model.FIRST)

    def test_it_goes_where_it_is_steered(self):
        straight, left, right = car(z=20.0), car(z=20.0), car(z=20.0)
        for one, keys in ((straight, A), (left, A | LEFT), (right, A | RIGHT)):
            run(one, 40, keys)
        self.assertGreater(straight.place[2], 21 * 20480)
        self.assertLess(left.place[0], straight.place[0])
        self.assertGreater(right.place[0], straight.place[0])
        self.assertEqual((left.steering, right.steering), (-11 * 0xC800, 11 * 0xC800))

    def test_the_automatic_box_reverses(self):
        one = car()
        run(one, 30, B)
        self.assertEqual(one.gear, model.REVERSE)
        self.assertLess(one.place[2], 50 * 20480)
        run(one, 60, A)
        self.assertEqual(one.gear, model.FIRST)

    def test_gears_by_hand(self):
        one = car()
        for buttons in (0x100, 0x100, 0, 0x100, 0, 0x200):          # held, it changes once
            run(one, 1, buttons, gearbox=1)
        self.assertEqual(one.gear, model.FIRST + 1)

    def test_the_nitrous(self):
        plain, fast = (car(z=20.0, nitrousLeft=left, nitrousDrain=800, nitrousPower=0x1D00)
                       for left in (0, 0x50000))
        for one in (plain, fast):
            run(one, 20, 0x41)
        self.assertEqual((plain.nitrous, fast.nitrous), (0, 1))
        self.assertGreater(fast.speed, plain.speed)
        self.assertLess(fast.nitrousLeft, 0x50000)

    def test_a_drift_has_no_nitrous(self):
        one = car(z=20.0, nitrousLeft=0x50000, nitrousDrain=800, nitrousPower=0x1D00)
        for _ in range(20):
            model.drive(world(), one, 0x41, 0, RATE, PULL, drift=True)
        self.assertEqual((one.nitrous, one.nitrousLeft), (0, 0x50000))

    def test_a_finished_car_is_let_go_and_braked(self):
        held, left = car(z=20.0), car(z=20.0)
        for one in (held, left):
            run(one, 30, A | RIGHT)
        steering = left.steering
        for _ in range(10):
            model.drive(world(), held, A | RIGHT, 0, RATE, PULL)
            model.drive(world(), left, A | RIGHT, 0, RATE, PULL, exiting=True)
        self.assertEqual((left.steering, left.braking, left.lastButtons), (steering, 1, A | RIGHT))
        self.assertLess(left.speed, held.speed)

    def test_the_rubber_of_a_drift(self):
        one = car()
        for wheel in one.wheels:
            wheel["slip"] = 200000
        self.assertEqual((one.smokes(), one.smokes(model.DRIFT_SMOKING)), (False, True))


def lanes(**more) -> model.Drag:
    """Lanes across x, 3.2 m apart, the ninth (8) at 50 m; the car drives towards +z."""
    memory = bytearray(model.LANE_BYTES)
    struct.pack_into("<16i", memory, 0, *(4000 + (lane - 8) * 256 for lane in range(16)))
    for at, value in ((model.BASE, 0), (model.OTHER, 2), (model.SIDE, 1), (model.AHEAD, 0)):
        struct.pack_into("<i", memory, at, value)
    found = model.Drag.read(bytes(memory), lambda one: 8)
    vars(found).update(more)
    return found


def drag_run(one: model.PlayerCar, frames: int, buttons: int, drag: model.Drag, gearbox: int = 0) -> None:
    for _ in range(frames):
        model.drive(world(), one, buttons, gearbox, RATE, PULL, (), drag)


class Drag(unittest.TestCase):
    def test_a_lane_to_the_left(self):
        one, drag = car(z=10.0, targetLane=8, laneReached=8), lanes()
        drag_run(one, 1, A | LEFT, drag)
        self.assertEqual((one.targetLane, one.laneReached, one.steering), (7, 8, -model.PUSH_BACK))
        drag_run(one, 1, A | LEFT, drag)                            # not before the lane is reached
        self.assertEqual(one.targetLane, 7)
        drag_run(one, 60, A, drag)
        self.assertEqual((one.targetLane, one.laneReached, one.steering), (7, 7, 0))
        self.assertLess(abs((one.position[0] >> 8) - drag.positions[7]), model.IN_LANE)
        self.assertGreater(one.place[2], 10 * 20480)

    def test_in_the_air_it_takes_the_nearest(self):
        one = car(targetLane=3, laneReached=3)
        steering = model.steer_to_lane(one, lanes(air=1), LEFT)
        self.assertEqual((steering, one.targetLane, one.laneReached), (0, 8, 3))

    def test_a_shift_judged(self):
        good, early, held = (car(gear=3, engineSpeed=revs, throttle=throttle)
                             for revs, throttle in ((6100, 0), (4000, 0), (6100, 0x2000)))
        self.assertEqual([model.shift_hint(one, 4, 1) for one in (good, early, held)], [1, 0, -1])
        self.assertEqual(model.shift_hint(held, 4, 0), 1)           # the automatic box does not mind the throttle
        self.assertEqual(model.shift_hint(car(gear=model.NEUTRAL), 4, 1), 0)

    def test_gears_in_a_drag(self):
        one = car(engineSpeed=6000, shiftSpeed=6000)
        drag_run(one, 1, 0x100, lanes())
        self.assertEqual((one.gear, one.driveScale, one.driveTimer), (model.FIRST + 1, 0x8000, 0))
        up, down = (lambda test: test == model.GEAR_UP), (lambda test: test == model.GEAR_DOWN)
        good, held = car(engineSpeed=6100), car(engineSpeed=6100, throttle=0x2000)
        for one in (good, held):
            model.shift_by_hand(one, 4, 1, lanes(), up)
        self.assertEqual((good.gear, good.driveScale, good.driveTimer), (model.FIRST + 1, 0xC000, 300))
        self.assertEqual((held.gear, held.driveScale, held.driveTimer), (model.FIRST, 0xCCC, 150))
        top = car(gear=4)
        model.shift_by_hand(top, 4, 1, lanes(), up)                 # no gear above the top one
        model.shift_by_hand(good, 4, 1, lanes(results=True), down)  # once the results show, it stays
        self.assertEqual((top.gear, good.gear), (4, model.FIRST + 1))


class Shocks(unittest.TestCase):
    def test_a_wall_sends_it_back(self):
        one = car(x=98.5, velocity=[6400, 0, 0], momentum=[6400, 0, 0])
        there = world()
        there.walls[2].update(flags=model.WALL, child=NONE)
        one.orientation, one.turn = [0, 0, -4096, 0, 4096, 0, 4096, 0, 0], [0, 2896, 0, 2896]
        hits = [model.drive(there, one, 0, 0, RATE, PULL) for _ in range(4)]
        self.assertTrue(any(hits))
        self.assertLess(one.velocity[0], 0)
        self.assertLess(one.place[0], 100 * 20480)

    def test_two_cars(self):
        one, other, far = car(velocity=[0, 0, 12800]), car(z=53.0), car(z=80.0)
        model.meet_cars(one, [other, far], TABLES.step(RATE))
        self.assertLess(one.velocity[2], 0)                         # they part faster than they met
        self.assertGreater(other.velocity[2], 12800)
        self.assertTrue(one.flags & other.flags & model.TOUCHED)
        self.assertEqual(vars(far), vars(car(z=80.0)))

    def test_cars_that_part(self):
        one, other = car(velocity=[0, 0, -12800]), car(z=53.0)
        kept = copy.deepcopy(vars(one))
        model.meet_cars(one, [other], TABLES.step(RATE))
        self.assertEqual(vars(one), kept)


class Refused(unittest.TestCase):
    def test_what_is_not_a_car(self):
        with self.assertRaises(ValueError):
            model.PlayerCar.read(bytes(model.ENTITY_BYTES), bytes(100))
        with self.assertRaises(ValueError):                         # no mass
            model.PlayerCar.read(bytes(model.ENTITY_BYTES), bytes(model.CAR_BYTES))

    def test_what_are_no_lanes(self):
        with self.assertRaises(ValueError):
            model.Drag.read(bytes(model.LANE_BYTES - 4), lambda one: 0)
        with self.assertRaises(ValueError):                         # neither axis set apart
            model.Drag.read(bytes(model.LANE_BYTES), lambda one: 0)
        with self.assertRaises(ValueError):
            model.steer_to_lane(car(targetLane=16), lanes(), 0)


if __name__ == "__main__":
    unittest.main()
