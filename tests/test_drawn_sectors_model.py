"""The renderer's boxes and marks, on a row of square rooms made up for it."""
import struct
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import drawn_sectors_model as model  # noqa: E402

NONE = model.NONE
SIDE = 4000                                 # a room's, in whole units
VIEW = model.View((0x4000, 0, 0, 0, 0x4000, 0, 0, 0, 0x4000), (-2000, -100, -1000), (120, 79), (0, 0, 240, 159), 150)


def cartridge() -> bytes:
    """The table of reciprocals: entry n is 2^24 / (n + 1)."""
    table = [2 ** 24 // (n + 1) for n in range(model.RECIPROCAL_COUNT)]
    return bytes(model.RECIPROCALS) + struct.pack(f"<{len(table)}i", *table)


ROM = cartridge()


def world(rooms: int = 3, flag: int = 0, **more: dict) -> SimpleNamespace:
    """Rooms one behind the other along z, each open on the next; ``more`` changes a room: ``r1={...}``."""
    sectors, sides = [], []
    for number in range(rooms):
        near, far = SIDE * number, SIDE * (number + 1)
        before, after = number - 1 if number else NONE, number + 1 if number + 1 < rooms else NONE
        # seen from inside, each side goes from left to right
        for x, z, across in ((0, far, after), (SIDE, far, NONE), (SIDE, near, before), (0, near, NONE)):
            sides.append({"x": x, "z": z, "across": across, "flags": flag if across == after else 0})
        sectors.append({"first": 4 * number, "count": 4, "flags": 0, "plane": NONE, "drawn": NONE, "inner": NONE,
                        "through": NONE, "next": -1} | more.get(f"r{number}", {}))
    return SimpleNamespace(sectors=sectors, corners=lambda number: sides[4 * number:4 * number + 4])


def thing(number: int, sector: int, z: int, **more) -> model.Thing:
    return model.Thing(number, sector, 2000 << 8, 100 << 8, z << 8, **{"status": 7, "flags": 0, "picture": 1} | more)


class Boxes(unittest.TestCase):
    def test_each_open_side_gives_a_box(self) -> None:
        boxes = model.list_boxes(model.Plan(ROM, world()), VIEW, 0)
        self.assertEqual([(box.sector, box.kind) for box in boxes[:2]], [(0, 0), (1, 1)])
        self.assertIn(2, [box.sector for box in boxes])
        first, second = boxes[0], boxes[1]
        self.assertEqual((first.left, first.right, first.bottom), (0, 240, 159))
        # the far side, 3,000 units ahead and 2,000 either way: 150 * 2000 / 3000 from the centre
        self.assertTrue(abs(second.left - 20) <= 1 and abs(second.right - 220) <= 1, (second.left, second.right))

    def test_a_side_too_far_ends_the_walk(self) -> None:
        view = VIEW._replace(at=(-2000, -100, 0x6000))
        self.assertEqual(len(model.list_boxes(model.Plan(ROM, world()), view, 0)), 1)

    def test_the_boxes_of_one_sector_are_made_one(self) -> None:
        plan = model.Plan(ROM, world())
        # the second room seen through both halves of the first one's far side
        flags, hidden, drawn, inner, through, link, sides = plan.sectors[0]
        plan.sectors[0] = (flags, hidden, drawn, inner, through, link,
                           [sides[0], (2000, SIDE, 1, 0), *sides[1:]])
        apart, made_one = (model.list_boxes(plan, VIEW, 0, merged) for merged in (0, model.GAME_BOXES))
        pair = [number for number, box in enumerate(apart) if box.sector == 1]
        self.assertGreaterEqual(len(pair), 2)
        self.assertEqual(made_one[pair[0]].right, max(apart[number].right for number in pair))
        self.assertTrue(all(made_one[number].flags & model.MERGED for number in pair[1:]))

    def test_a_sector_seen_nine_times(self) -> None:
        """Its group holds seven boxes: the count and the first box of the next sector's are read after them."""
        plan = model.Plan(ROM, world())
        flags, hidden, drawn, inner, through, link, sides = plan.sectors[0]
        plan.sectors[0] = (flags, hidden, drawn, inner, through, link,
                           [(400 * k, SIDE, 1, 0) for k in range(9)] + [(3600, SIDE, NONE, 0)] + sides[1:])
        plan.sectors[1] = (*plan.sectors[1][:6], [])
        boxes = model.list_boxes(plan, VIEW, 0)
        self.assertEqual([box.sector for box in boxes], [0] + [1] * 9)
        self.assertEqual([bool(box.flags & model.MERGED) for box in boxes], [True] + [False] + [True] * 6 + [False] * 2)
        self.assertEqual(boxes[1].right, 240)                   # the first box of all, number 0, is taken in

    def test_the_sector_drawn_for_another(self) -> None:
        self.assertEqual(model.list_boxes(model.Plan(ROM, world(r0={"drawn": 2})), VIEW, 0)[0].sector, 2)

    def test_boxes_read(self) -> None:
        raw = struct.pack("<H4h3H", 7, -1, 240, 0, 159, 8, 2, 0)
        self.assertEqual(model.read_boxes(raw, 1)[0].listed(), (7, -1, 240, 0, 159, 8, 2))

    def test_what_is_not_a_plan_or_a_list(self) -> None:
        for call in (lambda: model.Plan(ROM, world(r1={"through": 9})), lambda: model.read_boxes(bytes(16), 2),
                     lambda: model.list_boxes(model.Plan(ROM, world()), VIEW, 3), lambda: model.Thing.read(bytes(8)),
                     lambda: model.Plan(ROM, world(r1={"next": 1, "flags": 8})).chain(1)):
            with self.assertRaises(ValueError):
                call()


class Marks(unittest.TestCase):
    def marks(self, *things: model.Thing, sector: int = 0, **more) -> model.Drawing:
        return model.draw(model.Plan(ROM, world(**more)), VIEW, sector, things)

    def test_what_is_ahead_in_a_sector_seen(self) -> None:
        drawn = self.marks(thing(5, 0, 2000), thing(6, 1, 6000), thing(7, 0, 500), thing(8, 2, 8000, picture=0))
        self.assertEqual(drawn.marked, {5, 6})      # 7 is behind the eye, 8 has no picture
        self.assertEqual(drawn.drawn, {0, 1, 2})

    def test_nine_thousand_nine_hundred_and_ninety_nine_units(self) -> None:
        drawn = self.marks(thing(5, 2, 10999), thing(6, 2, 11000))
        self.assertEqual(drawn.marked, {5})

    def test_out_of_the_windows_height(self) -> None:
        high = model.Thing(5, 0, 2000 << 8, -5000 << 8, 2000 << 8, 7, 0, 1)
        self.assertEqual(self.marks(high, thing(6, 0, 2000, status=1)).marked, set())

    def test_a_piece_of_the_track_brings_what_stands_in_it(self) -> None:
        piece = thing(9, 0, 2000, flags=model.FLAG_SECTOR, mesh=2)
        drawn = self.marks(piece, thing(5, 2, 9000), rooms=3, r0={"plane": NONE})
        self.assertEqual(drawn.marked, {5})
        far = self.marks(thing(9, 0, 2000, flags=model.FLAG_SECTOR, mesh=2, status=3), thing(5, 1, 6000))
        self.assertEqual(far.marked, {5})

    def test_a_chain_is_drawn_sector_by_sector(self) -> None:
        chain = {"r1": {"flags": model.NODE_CHAIN, "next": 2}}
        drawn = self.marks(thing(5, 2, 9000), thing(6, 1, 6000), **chain)
        self.assertEqual((drawn.marked, 1 in drawn.drawn), ({5}, False))

    def test_a_sleeping_entity_is_called_as_the_renderer_comes(self) -> None:
        called: list[int] = []
        model.draw(model.Plan(ROM, world()), VIEW, 0, [thing(4, 1, 6000, status=1), thing(5, 1, 6000, status=3)],
                   called.append)
        self.assertEqual(called, [4])


class Followed(unittest.TestCase):
    """What takes the view beside the track."""

    def race(self, **kept) -> model.Race:
        started = {"x": 0, "z": 0, "sector": 0, "height": 0, "heading": 0, "depth": 150, "move_x": 0, "move_z": 0,
                   "mode": 2, "was_none": 0, "camera_option": 0, "action_cam": 1, "horizon": 0} | kept
        trigger = {"type": 16, "x": 0, "z": 0, "sector": 0, "status": 3, "flags": 0, "picture": 1, "mesh": 0}
        return model.Race(ROM, world(), None, [trigger], started)

    def test_it_takes_the_view_within_181_units(self) -> None:
        for along, mode in ((181, 7), (182, 2)):
            race = self.race()
            race.take_view(SimpleNamespace(state=1, place=[along << 12, 0, 0]))
            self.assertEqual(race.view.mode, mode)

    def test_neither_once_the_car_has_finished_nor_without_the_option(self) -> None:
        near = [0, 0, 0]
        for race, state in ((self.race(), 2), (self.race(action_cam=0), 1)):
            race.take_view(SimpleNamespace(state=state, place=near))
            self.assertEqual(race.view.mode, 2)

    def test_a_car_out_of_its_sectors_list_is_not_drawn(self) -> None:
        cars = [SimpleNamespace(number=number, sector=0, place=[0, 0, 0], status=7, listed=number != 2)
                for number in range(4)]
        self.assertEqual([one.number for one in self.race().things(cars, [])], [0, 1, 3])

    def test_seen_from_the_car_its_slope_sets_the_next_horizon(self) -> None:
        sine = 1000                                             # in 4096ths, the car's nose against the ground
        player = SimpleNamespace(state=1, place=[0, 9 << 20, 0], heading=0, sector=0, nitrous=0, velocity=[0, 0, 0],
                                 along=0, orientation=[4096, 0, 0, 0, 3972, sine, 0, -sine, 3972])
        for mode, after in ((0, sine * 4 * 128 >> 14), (2, 0)):
            race, seen = self.race(camera_option=1, action_cam=0, mode=mode), []

            def screen(_rom, _world, _view, _player, horizon, _shift, _page, _jolt) -> model.camera.Screen:
                seen.append(horizon)
                return model.camera.Screen(VIEW.matrix, 0, 0, 0, horizon, VIEW.window, (120, 79 + horizon))

            with mock.patch.object(model.camera, "place", lambda *given: given[3]), \
                    mock.patch.object(model.camera, "screen", screen):
                first, second = (race.look(player, 1, 0, 0, 0) for _ in range(2))
            self.assertEqual((seen, race.horizon), ([0, after], after))
            self.assertEqual((first.centre[1], second.centre[1]), (79, 79 + after))

    def test_an_option_that_is_none_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            self.race(camera_option=2)


if __name__ == "__main__":
    unittest.main()
