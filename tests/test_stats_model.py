"""Synthetic checks of the race's counters (``stats_model``)."""

from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import stats_model as model  # noqa: E402

NONE = (0, 0, 0, 0)
ZEROS = [0] * model.STAT_COUNT


class Counters(unittest.TestCase):
    def test_distance_fastest_and_rubber(self) -> None:
        counters, stats = model.drive((0xFFFF00, 0, 63, 0), ZEROS, 0x10000 * 0x10, [300000] * 4, drift=False)
        self.assertEqual(counters, (0x1000000, 0, 64, 0x100000))
        self.assertEqual((stats[model.STAT_DISTANCE], stats[model.STAT_FASTEST], stats[model.STAT_RUBBER]),
                         (0x100, 0x100000 // 0x2393, 1))
        counters, _ = model.drive(counters, stats, 0x1000, [0x22552] * 4, drift=False)
        self.assertEqual(counters[2:], (64, 0x100000))        # slower, and under the slip limit
        self.assertEqual(model.drive(counters, stats, 0x1000, [0x22552] * 4, drift=True)[0][2], 65)

    def test_a_link_race_drives_no_distance(self) -> None:
        self.assertEqual(model.drive(NONE, ZEROS, 0x100000, [0] * 4, False, linked=True)[0][0], 0)

    def test_the_nitrous_burns_by_the_frame_rate(self) -> None:
        used = model.nitrous_used(0x200, 60)
        self.assertEqual(used, (0x200 << 8) // (((600 // ((60 << 6) // 28)) << 16) // 0x1500))
        counters, stats = model.burn((0, 0xFFFF, 0, 0), ZEROS, True, 0x200, 60)
        self.assertEqual((counters[1], stats[model.STAT_NITROUS]), (0xFFFF + used, (0xFFFF + used) >> 16))
        self.assertEqual(model.burn(NONE, ZEROS, False, 0x200, 60), (NONE, ZEROS))

    def test_the_best_jump_is_kept_on_landing(self) -> None:
        stats = model.land(ZEROS, 10)
        self.assertEqual(stats[model.STAT_BEST_JUMP], 160)
        self.assertEqual(model.land(stats, 6)[model.STAT_BEST_JUMP], 160)
        self.assertEqual(model.land(ZEROS, 4)[model.STAT_BEST_JUMP], 0)
        self.assertEqual(model.land(ZEROS, 10, menu_world=True)[model.STAT_BEST_JUMP], 0)

    def test_the_slips_of_a_car_block(self) -> None:
        block = bytearray(0x4F8)
        for k in range(4):
            struct.pack_into("<i", block, model.CAR_WHEELS + model.WHEEL_BYTES * k + model.WHEEL_SLIP, k + 1)
        self.assertEqual(model.slips(bytes(block)), [1, 2, 3, 4])


class Refused(unittest.TestCase):
    def test_a_short_block_three_wheels_and_no_frame_rate_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            model.slips(bytes(0x200))
        with self.assertRaises(ValueError):
            model.drive(NONE, ZEROS, 0, [0] * 3, False)
        with self.assertRaises(ValueError):
            model.nitrous_used(0x200, 0)


if __name__ == "__main__":
    unittest.main()
