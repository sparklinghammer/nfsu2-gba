"""The player's car's transform on made-up cars: flat, sloped, skipped, and what is refused."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import car_transform_model as model  # noqa: E402

IDENTITY = (0x4000, 0, 0, 0, 0x4000, 0, 0, 0, 0x4000, 0, 0, 0)


class Tables:
    @staticmethod
    def sine(angle: int) -> int:
        return round(math.sin(angle * math.tau / 0x4000) * 0x4000)

    @staticmethod
    def cosine(angle: int) -> int:
        return Tables.sine(angle + 0x1000)


def a_car(**fields) -> model.Car:
    values = {"x": 0, "y": 0, "z": 0, "heading": 0, "tilt_x": 0, "tilt_z": 0, "ground_heights": (0, 0, 0, 0),
              "orientation": (0x1000, 0, 0, 0, 0x1000, 0, 0, 0, 0x1000)}
    return model.Car(**(values | fields))


class Flat(unittest.TestCase):
    def test_a_flat_car_seen_straight_is_the_identity_at_its_place(self) -> None:
        record, tilt = model.build(Tables(), a_car(x=5 << 8, y=-3 << 8, z=7 << 8), IDENTITY, 2, False, 9)
        self.assertEqual(record[:9], (0x4000, 0, 0, 0, 0x4000, 0, 0, 0, 0x4000))
        self.assertEqual((record[9:], tilt), ((5, -3, 7), 0))

    def test_the_view_s_place_moves_the_car_s(self) -> None:
        view = IDENTITY[:9] + (10, 20, 30)
        record, _tilt = model.build(Tables(), a_car(x=5 << 8), view, 2, False, 0)
        self.assertEqual(record[9:], (15, 20, 30))


class Sloped(unittest.TestCase):
    def test_a_car_higher_at_the_front_tips_its_along_axis_and_the_horizon(self) -> None:
        heights = (0x8000, 0x8000, 0, 0)        # the front corners (0, 1) higher
        record, tilt = model.build(Tables(), a_car(ground_heights=heights), IDENTITY, 0, False, 0)
        self.assertGreater(record[7], 0)
        self.assertEqual(model.horizon(record, 0, 99), (record[7] * -128) >> 14)
        self.assertEqual(tilt, 0)

    def test_a_car_higher_on_one_side_sets_the_player_tilt_in_views_0_and_1_only(self) -> None:
        heights = (0x200, 0, 0x200, 0)
        _record, tilt = model.build(Tables(), a_car(ground_heights=heights, tilt_z=0x200), IDENTITY, 1, False, 0)
        self.assertEqual(tilt, (0x400 >> 4) - 1)
        _record, tilt = model.build(Tables(), a_car(ground_heights=heights), IDENTITY, 2, False, 7)
        self.assertEqual(tilt, 0)

    def test_the_player_tilt_is_kept_within_128(self) -> None:
        heights = (0x10000, 0, 0x10000, 0)
        _record, tilt = model.build(Tables(), a_car(ground_heights=heights), IDENTITY, 0, False, 0)
        self.assertEqual(tilt, 128)

    def test_outside_views_0_and_1_the_horizon_is_left(self) -> None:
        self.assertEqual(model.horizon(IDENTITY, 2, 33), 33)


class Skipped(unittest.TestCase):
    def test_while_grounding_is_skipped_the_body_s_orientation_is_taken_and_the_tilt_left(self) -> None:
        orientation = (0, 0, 0x1000, 0, 0x1000, 0, -0x1000, 0, 0)
        record, tilt = model.build(Tables(), a_car(orientation=orientation), IDENTITY, 0, True, 5)
        self.assertEqual(record[:9], tuple(value << 2 for value in orientation))
        self.assertEqual(tilt, 5)


class Refused(unittest.TestCase):
    def test_a_short_view_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            model.build(Tables(), a_car(), IDENTITY[:9], 0, False, 0)

    def test_a_short_car_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            model.Car.read(b"\0" * 0x30, b"\0" * 0x100)


if __name__ == "__main__":
    unittest.main()
