"""Synthetic checks of what a career race pays (``career_model``)."""

from __future__ import annotations

import struct
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import career_model as model  # noqa: E402

NO_REWARD = (model.NONE, 0, model.NONE, 0, 0)
TABLES = model.Tables(
    (0, 15, 30, 45, 65), (15, 15, 15, 20, 15), (8,) * 5,
    tuple(tuple(1000 * (mode + 1) + event for event in range(count))
          for mode, count in enumerate((15, 15, 15, 20, 15))),
    (NO_REWARD,) * 80, ((700, 4, 2),) + ((701, 99, 1),) * 43,
    ((800, 3, 1), (801, 3, 0), (802, 3, 0)) + ((803, 99, 0),) * 15, (5000,) * 15)
START = model.Career(10, 0xF, (0,) * 16, 0, 0, 0, 0, 0, 0, 0, 0, (0, 0, 0, 0, model.NONE), 0, 0, 0, 0)


class Outcome(unittest.TestCase):
    def test_the_first_event_won(self) -> None:
        after, shown = model.record_results(START, TABLES, 0, 0, 0, True)
        self.assertEqual((after.points, after.events_done[0], after.wins, after.won), (18, 1, 1, 1))
        self.assertEqual((after.parts_progress, after.car_progress), (1, 1))
        self.assertEqual((after.unlocked_mode, after.unlocked_event), (0, 1))
        self.assertEqual(shown, [(model.EVENT_WON,), (model.UNLOCKED, 1001)])

    def test_a_loss_only_counts_a_loss(self) -> None:
        after, shown = model.record_results(START, TABLES, 0, 0, 0, False)
        self.assertEqual(after, replace(START, losses=1))
        self.assertEqual(shown, [(model.EVENT_FAILED,)])

    def test_an_event_already_done_counts_nothing(self) -> None:
        start = replace(START, events_done=(6, 0, 0, 0, 0))
        self.assertEqual(model.record_results(start, TABLES, 0, 2, 2, True)[0], replace(start, won=1))
        self.assertEqual(model.record_results(start, TABLES, 0, 2, 2, False)[0], start)

    def test_a_finished_level_opens_the_fifth_list(self) -> None:
        start = replace(START, events_done=(0, 0, 14, 0, model.NONE))
        after, shown = model.record_results(start, TABLES, 2, 14, 44, True)
        self.assertEqual(after.events_done, (0, 0, 15, 0, 0))
        self.assertEqual((after.unlocked_mode, after.unlocked_event), (4, 0))
        self.assertEqual(shown[1:], [(model.COMPLETED, model.LIST_NAMES[2]), (model.UNLOCKED, 5000)])
        drags = replace(START, events_done=(14, 0, 0, 0, model.NONE))
        after, _shown = model.record_results(drags, TABLES, 0, 14, 14, True)
        self.assertEqual((after.events_done[4], after.unlocked_mode, after.unlocked_event), (model.NONE, 0xFF, -1))

    def test_the_last_event_of_all(self) -> None:
        start = replace(START, events_done=(15, 15, 15, 20, 14))
        after, shown = model.record_results(start, TABLES, 4, 14, 79, True)
        self.assertEqual((after.career_done, shown[-1]), (1, (model.CAREER_COMPLETE,)))
        _after, shown = model.record_results(replace(start, career_done=1), TABLES, 4, 14, 79, True)
        self.assertNotIn((model.CAREER_COMPLETE,), shown)

    def test_no_such_event(self) -> None:
        for mode, event, number in ((5, 0, 0), (0, 15, 15), (0, 0, 80)):
            with self.assertRaises(ValueError):
                model.record_results(START, TABLES, mode, event, number, True)
        with self.assertRaises(ValueError):
            replace(START, events_done=(0, 0, 0))


class Steps(unittest.TestCase):
    def test_a_look_and_the_performance_steps(self) -> None:
        after, shown = model.advance_parts(replace(START, parts_progress=3), TABLES)
        self.assertEqual((after.unlocked_look, shown), (0, [(model.UNLOCKED, 700, 0x26E)]))
        after, shown = model.advance_parts(replace(START, parts_progress=29), TABLES)
        self.assertEqual((after.unlocked_look, after.parts_step), (model.NONE, 2))
        self.assertEqual(shown, [(model.UNLOCKED, model.PERFORMANCE, 0x26E)])
        self.assertEqual(model.advance_parts(replace(START, parts_progress=59), TABLES)[0].parts_step, 3)

    def test_an_nfs_car_lets_the_search_go_on(self) -> None:
        after, shown = model.advance_cars(replace(START, car_progress=2), TABLES)
        self.assertEqual((after.unlocked_car, shown), (1, [(model.CAR_UNLOCKED,), (model.UNLOCKED, 801)]))

    def test_gates_are_never_lowered(self) -> None:
        start = replace(START, gates=(3,) * 16)
        self.assertEqual(model.give_rewards(start, (5, 2, model.NONE, 0, 16)).gates, (3,) * 16)
        after = model.give_rewards(start, (5, 4, 7, 6, 16))        # the second goes to the first one's gate
        self.assertEqual((after.gates[5], after.gates[7], after.reward_flags, after.last_flags), (6, 3, 0x1F, 16))
        with self.assertRaises(ValueError):
            model.give_rewards(start, (model.NONE, 0, 7, 6, 0))

    def test_the_mini_games(self) -> None:
        self.assertEqual(model.mini_game(0, 4, True, 0), (6, 37))
        self.assertEqual(model.mini_game(2, 9, True, 0), (1, 32))
        self.assertEqual(model.mini_game(0, 4, True, 1 << 6), (6, None))
        self.assertEqual(model.mini_game(0, 4, False, 0), (6, None))
        self.assertIsNone(model.mini_game(0, 5, True, 0)[1])
        with self.assertRaises(ValueError):
            model.mini_game(5, 4, True, 0)

    def test_the_win(self) -> None:
        self.assertFalse(model.test_win(True, False, True, 0, 0))
        self.assertTrue(model.test_win(False, False, True, 0, 0))
        self.assertFalse(model.test_win(False, True, True, 5000, 5000))        # a drift must beat it
        self.assertTrue(model.test_win(False, True, False, 5001, 5000))

    def test_five_hundred_miles(self) -> None:
        self.assertEqual(model.distance_message(499, 500, False, TABLES), [(model.MILES_500, model.UNLOCKED, 800)])
        for before, miles, linked in ((500, 501, False), (498, 499, False), (499, 500, True)):
            self.assertEqual(model.distance_message(before, miles, linked, TABLES), [])


class Cartridge(unittest.TestCase):
    def test_tables(self) -> None:
        rom = bytearray(0x78F000)
        for mode, pair in enumerate(((0, 15), (15, 15), (30, 15), (45, 20), (65, 15))):
            struct.pack_into("<2B", rom, model.MODE_EVENTS + 2 * mode, *pair)
        struct.pack_into("<H", rom, model.EVENT_LISTS + 82 * 3 + 2 + 4 * 19, 0x123)
        rom[model.EVENT_RECORDS + 14 * 33 + 7:model.EVENT_RECORDS + 14 * 33 + 12] = bytes((7, 2, 255, 0, 16))
        struct.pack_into("<I3xB", rom, model.CAR_NAMES + 8, 0x77, 1)
        struct.pack_into("<i", rom, model.FIXED_RECORDS + 4 * 14, 35000)
        tables = model.read_tables(bytes(rom))
        self.assertEqual((tables.names[3][19], tables.fixed[14]), (0x123, 35000))
        self.assertEqual(tables.rewards[33], (7, 2, 255, 0, 16))
        self.assertEqual((tables.cars[1], len(tables.fixed)), ((0x77, 0, 1), 15))

    def test_another_cartridge(self) -> None:
        with self.assertRaises(ValueError):
            model.read_tables(bytes(0x1000))
        with self.assertRaises(ValueError):
            model.read_tables(bytes(0x78F000))


if __name__ == "__main__":
    unittest.main()
