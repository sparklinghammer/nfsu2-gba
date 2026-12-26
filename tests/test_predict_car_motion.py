"""The physics' model in real units, checked on cars made up for it."""
import math
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import measure_car_physics as physics  # noqa: E402
import predict_car_motion as motion  # noqa: E402

RATE, STEP = 32, 1 / 32
MASS, INERTIA = 1500.0, 3000.0


def car(ahead: float, rim: float, opponent: bool = False, side: float = 0) -> dict:
    """A car along z, its rims before the tyres' push at so many metres a second."""
    wheel = {"contact": [0, 0.3, 0], "offset": [0, 0.1, 0], "place": [0, 0, 0], "stiffness": 100000.0,
             "damping": 0.0, "share": 1.0, "radius": 0.4, "slip": abs(ahead - rim) or 0.001, "grip": 4096,
             "spin": int(rim * motion.RIM_STEP[opponent])}
    return {"mass": MASS, "inertia": INERTIA, "steering": 0, "throttle": 0.0, "braking": 0, "engine": 4000,
            "gear": 2, "velocity": [side, 0, ahead], "turning": [0, 0, 0],
            "axes": [[1, 0, 0], [0, 1, 0], [0, 0, 1]], "wheels": [dict(wheel) for _ in range(4)], "spins": 0,
            "ratio": [-17.0, 0, 16.0, 11.0, 8.0, 6.0, 5.0, 4.0], "scale": 1.0, "range": 8000,
            "engineBrake": 0, "boost": 1.0, "curve": [500] * 10, "flags": 0}


def pushed(ahead: float, rim: float, opponent: bool = False) -> tuple[dict, dict, float]:
    """The same car a frame later: its rims have given what the tyres took. And the force of a tyre."""
    force = (rim - ahead) * motion.HOLD[opponent]
    before, now = car(ahead, rim, opponent), car(ahead, rim, opponent)
    for wheel in now["wheels"]:
        wheel["spin"] = int((rim - force * STEP / motion.RIM_MASS[opponent]) * motion.RIM_STEP[opponent])
    return before, now, force


def frame(phase: int = 300, cars: list | None = None, air: int = 0) -> dict:
    return {"stage": "go", "phase": phase, "rate": RATE, "air": air, "player": 0, "cars": cars or []}


class Model(unittest.TestCase):
    def test_four_tyres_pull_the_player_and_two_an_opponent(self):
        for opponent, tyres in ((False, 4), (True, 2)):
            before, now, force = pushed(20, 25, opponent)
            said = motion.predict(before, now, frame(), opponent)
            air = 0 if opponent else motion.AIR * 400
            self.assertAlmostEqual(said["velocity"][1], tyres * force / MASS * STEP - air, places=3)
            self.assertAlmostEqual(said["tyres"][0]["slip"], 5, places=2)
            self.assertAlmostEqual(said["yaw"], 0, places=6)

    def test_a_side_slip_at_the_front_turns_the_car(self):
        before, now = car(20, 20, side=2), car(20, 20, side=2)
        for wheel in now["wheels"][:2]:
            wheel.update(contact=[0, 0.3, 1.0], slip=2.0)
        for wheel in now["wheels"][2:]:
            wheel["slip"] = 0                       # in the air
        said = motion.predict(before, now, frame())
        force = 2 * 2 * motion.HOLD[False]
        self.assertAlmostEqual(said["velocity"][0], -force / MASS * STEP, places=2)
        self.assertAlmostEqual(abs(said["yaw"]), force / INERTIA * STEP, places=3)

    def test_the_turning_is_only_damped_past_fifteen_degrees(self):
        def drifting(degrees: float, turning: float) -> float:
            angle = math.radians(degrees)
            state = car(0, 0)
            state.update(velocity=[20 * math.sin(angle), 0, 20 * math.cos(angle)], turning=[0, turning, 0])
            return motion.yaw_damping(state)

        self.assertEqual(drifting(14, 1), 0)
        self.assertEqual(drifting(40, -1), 0)
        self.assertGreater(drifting(40, 1), drifting(16, 1))
        self.assertGreater(drifting(16, 1), 0)

    def test_the_engine(self):
        state = car(0, 0)
        state.update(throttle=1.0, spins=int(4000 / (16 * 32768 * motion.RPM)) << 8)
        gain = motion.engine_gain(state, state)
        self.assertAlmostEqual(gain, 500 * 16 * 32768 * 0.9 / 1024 / motion.RIM_STEP[False], places=3)
        slower = dict(state, engine=5500)           # 1,500 turns too many for the wheels
        kick = motion.engine_gain(slower, dict(state)) - gain
        self.assertAlmostEqual(kick, 2500 * 16 * 32768 / 16 / 512 / motion.RIM_STEP[False], places=2)


class Compare(unittest.TestCase):
    def run_of(self, count: int) -> list[dict]:
        """Pairs of frames: cars that slide a little, then what the model makes of them."""
        frames = []
        for number in range(count):
            first, second = [], []
            for opponent in (False, True):
                before, now, _force = pushed(20, 21 + number, opponent)
                before["velocity"][0] = now["velocity"][0] = number % 4
                for k, wheel in enumerate(now["wheels"]):
                    wheel.update(contact=[0, 0.3, 1.0 if k < 2 else -1.5], place=[0, 0, 1.0 if k < 2 else -1.5])
                said = motion.predict(before, now, frame(), opponent)
                for held, wheel in zip(said["tyres"], now["wheels"][::2 if opponent else 1]):
                    wheel["slip"] = held["slip"]
                now["velocity"] = [number % 4 + said["velocity"][0], 0, 20 + said["velocity"][1]]
                now["turning"] = [0, said["yaw"], 0]
                first.append(before)
                second.append(now)
            frames += [frame(300 + 3 * number, first), frame(301 + 3 * number, second)]
        return frames

    def test_a_run(self):
        frames = self.run_of(8)
        frames[3]["cars"][1]["turning"][1] += 3             # an opponent hit by another car
        found = motion.compare(frames)
        self.assertEqual((found["player"]["frames"], found["player"]["hits"]), (8, 0))
        self.assertEqual((found["opponents"]["frames"], found["opponents"]["hits"]), (7, 1))
        for name in ("player", "opponents"):
            for figure in ("ahead", "side", "yaw", "slip"):
                self.assertAlmostEqual(found[name][figure]["slope"], 1, places=3)

    def test_a_run_that_says_nothing_is_refused(self):
        still = [frame(300 + k, [car(0, 0), car(0, 0)]) for k in range(5)]
        incomplete = self.run_of(8)
        del incomplete[2]["cars"]
        for frames in ([], still, incomplete, self.run_of(1)):
            with self.assertRaises(ValueError):
                motion.compare(frames)

    def test_the_slope(self):
        found = motion.agreement([(1, 2), (2, 4), (3, 6)])
        self.assertAlmostEqual(found["slope"], 2)
        self.assertAlmostEqual(found["fit"], 1)


class Body(unittest.TestCase):
    def test_a_car(self):
        block = bytearray(physics.CAR_BYTES)
        for at, value in ((0x0E0, 4500), (0x18C, 75 * 3000), (0x134, 640), (0x174, 128), (0x1A4 + 0x68, 2)):
            struct.pack_into("<i", block, at, value)
        read = motion.read_body(bytes(block))
        self.assertEqual((read["mass"], read["inertia"]), (1500, 3000))
        self.assertEqual((read["velocity"][0], read["turning"][1]), (1, 1))
        self.assertEqual(read["wheels"][0]["stiffness"], 2 * motion.STIFFNESS)

    def test_bytes_that_are_no_car_are_refused(self):
        for block in (bytes(12), bytes(physics.CAR_BYTES)):
            with self.assertRaises(ValueError):
                motion.read_body(block)


if __name__ == "__main__":
    unittest.main()
