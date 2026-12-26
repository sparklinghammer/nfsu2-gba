"""Synthetic checks of a race's results (``results_model``)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import results_model as model  # noqa: E402


def finished(result: int, best: int) -> model.Car:
    return model.Car(model.ENTITY_FINISHED, 0, 0, best, 0, result)


class Results(unittest.TestCase):
    def test_finished_cars_give_their_times_in_hundredths(self) -> None:
        cars = [finished(2706, 2706), finished(2181, 2181)]
        self.assertEqual(model.gather(cars, 1000, 1, 2749, False, 0), ([4510, 3635], [4510, 3635]))

    def test_a_car_still_racing_is_forecast(self) -> None:
        racing = model.Car(256, 1, 500, 0, 0, 0)                   # half of its one lap, at frame 600
        forecast = model.forecast_whole(racing, 1000, 1, 600)
        self.assertEqual((forecast.result, forecast.best_lap), (1200, 1200))
        first, _ = model.gather([finished(900, 900), racing], 1000, 1, 600, False, 0)
        self.assertEqual(first, [1500, 2000])
        self.assertEqual(model.forecast_whole(model.Car(256, 1, 0, 0, 0, 0), 1000, 1, 10 ** 6).result, model.LONGEST)

    def test_the_players_tie_is_broken_and_the_win_tested(self) -> None:
        first, _ = model.gather([finished(600, 600), finished(600, 600)], 1000, 1, 600, False, 0)
        self.assertEqual(first, [999, 1000])
        self.assertTrue(model.first_by_time(first, 0))
        self.assertFalse(model.first_by_time(first, 1))

    def test_no_best_lap_wraps_in_32_bits(self) -> None:
        self.assertEqual(model.hundredths(0x7FFFFFFF), int(model.s32(0x7FFFFFFF * 100) / 60))
        self.assertEqual(model.hundredths(-60), -100)

    def test_a_lap_knock_out_keeps_the_laps_left(self) -> None:
        cars = [model.Car(model.ENTITY_OUT, 2, 0, 600, 0, 0), finished(1200, 600)]
        self.assertEqual(model.gather(cars, 1000, 3, 1200, True, 1)[0], [2, 0])


def block(first: list[int]) -> dict[str, list[int]]:
    return {"drivenCars": [17, 7, 5, 10], "cars": [0, 1, 2, 3], "points": [0, 0, 0, 0], "order": [0, 1, 2, 3],
            "second": list(first), "first": list(first)}


class Sorted(unittest.TestCase):
    def test_the_rows_move_whole_and_the_places_are_separated(self) -> None:
        rows = model.sort_column(block([2901, 5531, 5121, 5531]), 4, model.SORT_FIRST, False)
        self.assertEqual(rows["first"], [2901, 5121, 5531, 5532])
        self.assertEqual(rows["cars"], [0, 2, 1, 3])
        self.assertEqual(model.sort_column(rows, 4, model.SORT_ORDER, True)["cars"], [3, 2, 1, 0])

    def test_a_sort_read_while_it_runs(self) -> None:
        steps = model.sort_steps(block([2901, 5531, 5051, 5121]), 4, model.SORT_FIRST, False)
        self.assertEqual(steps[1]["second"][:2], [2901, 2901])     # row 1 written, row 0 not yet
        halfway = steps[2]                                   # the second column moved, the others not yet
        self.assertEqual((halfway["second"][:2], halfway["first"][:2]), ([5531, 2901], [2901, 5531]))
        self.assertEqual(len(steps) % (2 * len(model.SWAP_ORDER)), 1)
        self.assertEqual(steps[-1]["first"], [2901, 5051, 5121, 5531])

    def test_a_copy_keeps_its_points(self) -> None:
        copy = block([0, 0, 0, 0]) | {"points": [4, 3, 2, 1]}
        self.assertEqual(model.copy_cars(block([5, 6, 7, 8]), copy, 4)["points"], [4, 3, 2, 1])
        self.assertEqual(model.copy_cars(block([5, 6, 7, 8]), copy, 4)["first"], [5, 6, 7, 8])

    def test_a_block_unpacks_into_its_columns(self) -> None:
        raw = bytes(range(16)) + (-1).to_bytes(4, "little", signed=True) * 4 + (7).to_bytes(4, "little") * 4
        rows = model.unpack(raw)
        self.assertEqual((rows["order"], rows["second"], rows["first"]), ([12, 13, 14, 15], [-1] * 4, [7] * 4))


def run(**changes) -> model.Run:
    return model.Run(**({"drift": False, "knock_out": False, "career": False, "event": 2, "circuit": 9,
                         "career_mode": 3, "career_event": 7, "score": 0, "first": 4000, "second": 2000,
                         "player_row": 0, "knock_out_finish": 600, "won": True} | changes))


class Records(unittest.TestCase):
    def beaten(self, record: int, **changes) -> dict[int, int]:
        after, beaten = model.check_records([record] * model.RECORD_COUNT, run(**changes))
        found = {slot: value for slot, value in enumerate(after) if value != record}
        self.assertEqual(beaten, bool(found))
        return found

    def test_a_best_lap_under_the_tracks_record(self) -> None:
        self.assertEqual(self.beaten(5000), {24: 2000})             # circuit 9: slot 12 of the second table
        self.assertEqual(self.beaten(2000), {})                     # an equal time does not beat it

    def test_an_event_has_its_own_record(self) -> None:
        self.assertEqual(self.beaten(5000, career=True), {24: 2000, 28 + 45 + 7: 4000})
        self.assertEqual(self.beaten(3000, career=True), {24: 2000})

    def test_a_drift_beats_by_its_score(self) -> None:
        self.assertEqual(self.beaten(5000, drift=True, score=6000), {2: 6000})
        self.assertEqual(self.beaten(5000, drift=True, score=5000), {})
        self.assertEqual(self.beaten(5000, drift=True, score=6000, career=True, career_mode=1), {28 + 15 + 7: 6000})

    def test_a_lap_knock_out_must_be_won(self) -> None:
        self.assertEqual(self.beaten(5000, knock_out=True, career=True), {24: 2000, 80: 1000})
        self.assertEqual(self.beaten(5000, knock_out=True, career=True, player_row=1, won=False), {})


class Refused(unittest.TestCase):
    def test_records_out_of_their_tables_are_refused(self) -> None:
        for records, changes in (([0] * 107, {}), ([0] * 108, {"circuit": 33}),
                                 ([0] * 108, {"career": True, "career_mode": 5})):
            with self.assertRaises(ValueError):
                model.check_records(records, run(**changes))

    def test_no_cars_a_stray_player_and_no_lap_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            model.gather([], 1000, 1, 600, False, 0)
        with self.assertRaises(ValueError):
            model.gather([finished(1, 1)], 1000, 1, 600, False, 2)
        with self.assertRaises(ValueError):
            model.forecast_whole(model.Car(256, 1, 0, 0, 0, 0), 0, 1, 600)
        with self.assertRaises(ValueError):
            model.unpack(bytes(47))
        with self.assertRaises(ValueError):
            model.sort_column(block([1, 2, 3, 4]), 5, model.SORT_FIRST, True)


if __name__ == "__main__":
    unittest.main()
