"""The units of the physics, measured on a made-up run."""
import math
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import measure_car_physics as physics  # noqa: E402


def run(count: int = 20) -> list[dict]:
    """A car at 100 km/h in a gear of 5, on tyres of 0.3 m, 16 frames a second."""
    speed, rate = 569200, 25
    velocity = speed // 32
    turns = 100 / 3.6 / (2 * math.pi * 0.3) * 60
    frames = []
    for k in range(count):
        frames.append({"frame": k * physics.VIDEO_RATE / 16, "rate": rate, "speed": speed, "gear": 3,
                       "ratio": 5 * 32768, "engine": turns * 5, "velocity": [velocity, 0, 0],
                       "place": [k * velocity * 32 / rate, 0, 0], "distance": k * (speed >> 12)})
    return frames


class Measure(unittest.TestCase):
    def test_a_run(self):
        found = physics.measure(run())
        self.assertAlmostEqual(found["step"], 1, places=3)
        self.assertAlmostEqual(found["tyre"], 0.3, places=3)
        self.assertAlmostEqual(found["rate"], 25 / 16, places=3)
        self.assertAlmostEqual(found["distance"], 1, places=3)

    def test_runs_that_say_nothing_are_refused(self):
        slow = [dict(frame, speed=10) for frame in run()]
        incomplete = run()
        del incomplete[3]["rate"]
        for frames in ([], slow, incomplete):
            with self.assertRaises(ValueError):
                physics.measure(frames)

    def test_a_car(self):
        block = bytearray(physics.CAR_BYTES)
        struct.pack_into("<i", block, 0x058, 3)
        struct.pack_into("<i", block, 0x42C, 360160)
        self.assertEqual(physics.read_car(bytes(block))["ratio"], 360160)

    def test_bytes_that_are_no_car_are_refused(self):
        with self.assertRaises(ValueError):
            physics.read_car(bytes(12))
        block = bytearray(physics.CAR_BYTES)
        block[0x058] = 200
        with self.assertRaises(ValueError):
            physics.read_car(bytes(block))


if __name__ == "__main__":
    unittest.main()
