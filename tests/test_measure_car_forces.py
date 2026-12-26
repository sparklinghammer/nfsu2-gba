"""The forces of the physics, measured on a made-up run."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import measure_car_forces as forces  # noqa: E402
import measure_car_physics as physics  # noqa: E402

RATE, PULL, MASS = 32, 1228, 4620
STEP = 65536 // RATE / 65536


def frame(stage: str, speed: float, air: int = 0, fall: float = 0, slip: float = 0) -> dict:
    """A car on four springs that carry its weight, at so many metres a second."""
    depth = int(PULL * MASS / 2048 / 4 * 4)         # a stiffness of 64, a quarter of the weight each
    wheel = {"depth": depth, "stiffness": 64, "slip": int((slip * 640) ** 2 / 256), "grip": 4096}
    return {"stage": stage, "rate": RATE, "pull": PULL, "air": air, "mass": MASS,
            "velocity": [int(speed * 640), int(fall * 640), 0], "turning": 0,
            "speed": int(speed * 3.6 * forces.SPEED_UNIT), "wheels": [dict(wheel) for _ in range(4)]}


def run() -> list[dict]:
    """At rest, gaining then losing what a slip of 5 m/s gives, and falling at 60 m/s2."""
    change = 4 * 5 * 640 / 16 * 102.4 / MASS * STEP
    frames = [frame("rest", 0) for _ in range(4)]
    frames += [frame("go", k * change, slip=5) for k in range(40)]
    frames += [frame("brake", 21 - k * change, slip=5) for k in range(30)]
    frames += [frame("drop", 0, air=k + 1, fall=60 * STEP * k) for k in range(6)]
    return frames + [frame("drop", 0)]


class Measure(unittest.TestCase):
    def test_a_run(self):
        found = forces.measure(run())
        self.assertAlmostEqual(found["weight"], 1, places=2)
        self.assertAlmostEqual(found["pull"], 60, places=1)
        self.assertAlmostEqual(found["friction"], 1, places=1)
        self.assertAlmostEqual(found["braking"], 4 * 5 * 640 / 16 * 102.4 / MASS, places=0)

    def test_a_tyre_holds_no_more_than_its_grip(self):
        push = 4 * (64 * frame("go", 0)["wheels"][0]["depth"] >> 8)
        self.assertAlmostEqual(forces.tyres(frame("go", 0, slip=60)), push, delta=8)

    def test_runs_that_say_nothing_are_refused(self):
        grounded = [dict(part, air=0) for part in run()]
        incomplete = run()
        del incomplete[3]["wheels"]
        for frames in ([], run()[:20], grounded, incomplete):
            with self.assertRaises(ValueError):
                forces.measure(frames)

    def test_a_car(self):
        block = bytearray(physics.CAR_BYTES)
        struct.pack_into("<i", block, 0x0E0, MASS)
        struct.pack_into("<i", block, 0x1A4 + 0x78, 0x2000)
        struct.pack_into("<i", block, 0x1A4 + 0x94 + 0x10, 0x1000)
        self.assertEqual(forces.read_forces(bytes(block))["wheels"][1]["depth"], 0x1000)

    def test_bytes_that_are_no_car_are_refused(self):
        for block in (bytes(12), bytes(physics.CAR_BYTES)):
            with self.assertRaises(ValueError):
                forces.read_forces(block)


if __name__ == "__main__":
    unittest.main()
