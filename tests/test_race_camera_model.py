"""The race camera's model on a made-up world: the catch-up, the views, the nitrous, the walls, and what is refused."""
import math
import struct
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import player_model as pm  # noqa: E402
import race_camera_model as model  # noqa: E402

OFFSETS_Z = (0, -290, -300, -150, 200, -120)
OFFSETS_Y = (0, 0x1000, 0x2000, 0x3000, 0x4000, 0x5000)


def cartridge() -> bytes:
    rom = bytearray(model.VIEW_OFFSETS_Z + 4 * model.VIEWS)
    struct.pack_into("<6i", rom, model.VIEW_OFFSETS_X, *([0] * 6))
    struct.pack_into("<6i", rom, model.VIEW_OFFSETS_Z, *OFFSETS_Z)
    struct.pack_into("<6i", rom, model.VIEW_OFFSETS_Y, *OFFSETS_Y)
    return bytes(rom)


class Tables:
    @staticmethod
    def sine(angle: int) -> int:
        return round(math.sin(angle * math.tau / 0x4000) * 0x4000)

    @staticmethod
    def cosine(angle: int) -> int:
        return Tables.sine(angle + 0x1000)


class Angles:
    """Render_ArcTangent's convention: the angle of (x, z) from +z, x first."""
    @staticmethod
    def arc(x: int, z: int) -> int:
        return round(math.atan2(x, z) * 0x4000 / math.tau)


def a_wall(x: int, z: int, normal_x: int, normal_z: int) -> dict:
    return {"x": x, "z": z, "normal_x": normal_x, "normal_z": normal_z, "edge": model.NONE, "flags": pm.WALL,
            "wall_top": 0}


class World:
    """One sector, 5, holding every place, flat ground at 0x1000; its walls are given (none by default)."""
    tables = Tables()
    edges: list = []

    def __init__(self, walls: list[dict] | None = None, holds: bool = True) -> None:
        self.walls, self.holds = walls or [], holds

    def corners(self, number: int) -> list[dict]:
        return self.walls

    @staticmethod
    def flags_of(wall: dict) -> int:
        return wall["flags"]

    def find_near(self, number: int, x: int, z: int) -> int:
        return 5 if self.holds else model.NONE

    def ground(self, number: int, x: int, z: int) -> int:
        return 0x1000


def a_view(**fields) -> model.View:
    values = {"x": 0, "z": -300 << 8, "sector": 5, "height": 0, "heading": 0, "depth": 150, "move_x": 0,
              "move_z": 0, "mode": 2, "was_none": 0}
    return model.View(**(values | fields))


def a_player(**fields) -> model.Player:
    values = {"x": 0, "y": 0, "z": 0, "heading": 0, "sector": 5, "nitrous": 0, "velocity_x": 0, "velocity_z": 0}
    return model.Player(**(values | fields))


def run(view, player, world=None, phase=2, keys=0, option=0, events=None):
    return model.place(cartridge(), world or World(), Angles(), view, player, phase, keys, option, events)


class Chase(unittest.TestCase):
    def test_the_camera_makes_up_210_256ths_of_the_way_and_its_height_half(self) -> None:
        view = run(a_view(), a_player(z=100 << 8))
        target_z = (100 << 8) + (-300 << 8) + ((0x80 - 150) << 9)
        self.assertEqual((view.heading, view.move_x), (0, 0))
        self.assertEqual(view.move_z, (target_z - (-300 << 8)) * 210 >> 8)
        self.assertEqual((view.z, view.height, view.sector), ((-300 << 8) + view.move_z, 0x800, 5))

    def test_a_camera_far_from_the_car_is_put_on_it_first(self) -> None:
        events = Counter()
        view = run(a_view(x=5000 << 8, sector=9), a_player(sector=5), events=events)
        self.assertEqual(events["far"], 1)
        self.assertEqual(view.sector, 5)

    def test_a_frozen_race_leaves_the_camera_in_place(self) -> None:
        view = run(a_view(move_x=7), a_player(z=100 << 8), phase=model.RACE_FROZEN, keys=model.KEY_SELECT)
        self.assertEqual((view.x, view.z, view.move_x), (0, -300 << 8, 7))

    def test_select_turns_the_view_round(self) -> None:
        events = Counter()
        ahead = run(a_view(), a_player(z=100 << 8))
        behind = run(a_view(), a_player(z=100 << 8), keys=model.KEY_SELECT, events=events)
        self.assertEqual((events["look_back"], behind.heading), (1, ahead.heading + 0x2000))


class Views(unittest.TestCase):
    def test_option_1_puts_the_camera_on_the_bumper(self) -> None:
        view = run(a_view(), a_player(x=0x4000, heading=0x1000 << 8, sector=7), option=1)
        self.assertEqual((view.mode, view.was_none, view.heading), (0, 1, 0x1000))
        self.assertEqual((view.x, view.z, view.height), (0x4000 + ((0x80 - 150) << 9), 0, 0))

    def test_the_nitrous_narrows_the_view_by_4_a_frame(self) -> None:
        events = Counter()
        view = run(a_view(), a_player(nitrous=1, velocity_z=0x10000), events=events)
        self.assertEqual((view.depth, events["nitrous"]), (146, 1))
        self.assertEqual(run(a_view(depth=100), a_player()).depth, 104)

    def test_the_option_back_at_0_puts_the_camera_behind_the_car_first(self) -> None:
        events = Counter()
        view = run(a_view(x=900 << 8, z=0, mode=0, was_none=1), a_player(z=100 << 8), events=events)
        self.assertEqual((events["behind"], view.was_none), (1, 0))
        self.assertEqual(view, run(a_view(z=(100 - 300) << 8), a_player(z=100 << 8)))

    def test_view_3_stays_in_place_and_is_never_put_back_on_the_car(self) -> None:
        events = Counter()
        view = run(a_view(x=5000 << 8, mode=3), a_player(), events=events)
        self.assertEqual((view.x, view.z, events["far"]), (5000 << 8, -300 << 8, 0))
        self.assertEqual(view.heading, Angles.arc(-5000, 300))


def one_wall(z: int, normal_z: int) -> list[dict]:
    """A sector of three sides, one of them a wall along x at z, facing normal_z."""
    open_side = {"flags": 0}
    return [a_wall(-1000, z, 0, normal_z), a_wall(1000, z, 0, 0) | open_side, a_wall(0, -5000, 0, 0) | open_side]


class Walls(unittest.TestCase):
    def test_a_push_towards_the_car_is_kept(self) -> None:
        # the camera, ahead of its place, goes back along -z onto a wall behind it that faces +z
        events = Counter()
        free = run(a_view(z=-100 << 8), a_player())
        pushed = run(a_view(z=-100 << 8), a_player(), world=World(one_wall(-320, 0x1000)), events=events)
        self.assertEqual(events["wall"], 1)
        self.assertGreater(pushed.move_z, free.move_z)

    def test_a_push_away_from_the_car_is_dropped(self) -> None:
        # the car stands past a wall the camera runs into: the camera goes on through it
        events = Counter()
        free = run(a_view(z=-1000 << 8), a_player())
        pushed = run(a_view(z=-1000 << 8), a_player(), world=World(one_wall(-430, -0x1000)), events=events)
        self.assertEqual(events["wall_away"], 1)
        self.assertEqual(pushed, free)

    def test_the_wall_push_is_18_1024ths_of_the_move_into_it(self) -> None:
        move = [0, 0x1000]
        self.assertTrue(model.bounce_off_walls(World(one_wall(10, -0x1000)), 5, 0, 0, 0, move))
        dot = (-0x1000 * 0x1000) >> 6
        self.assertEqual(move, [0, 0x1000 + ((-0x1000 * (-18 * dot >> 10)) >> 12)])

    def test_a_low_wall_under_the_camera_does_not_push(self) -> None:
        low = one_wall(10, -0x1000)
        low[0]["flags"] = pm.WALL_LOW
        self.assertFalse(model.bounce_off_walls(World(low), 5, 0, 0, -1, [0, 0x1000]))
        self.assertTrue(model.bounce_off_walls(World(low), 5, 0, 0, 1, [0, 0x1000]))


class Lost(unittest.TestCase):
    def test_a_sector_ahead_found_nowhere_keeps_the_camera_s_own(self) -> None:
        events = Counter()
        world = World(holds=False)
        world.ways_out = lambda number: []
        view = run(a_view(sector=9), a_player(), world=world, events=events)
        self.assertEqual((view.sector, events["nested"], events["kept"], events["lost"]), (5, 1, 1, 1))

    def test_the_nested_search_looks_two_steps_away_only(self) -> None:
        world = World()
        world.ways_out = {1: [2], 2: [3], 3: []}.get
        world.holds = lambda number, x, z: number in (2, 3)
        world.stands_for = lambda number: number + 10
        self.assertEqual(model.find_nested(world, 1, 0, 0), 13)
        world.holds = lambda number, x, z: number == 2
        self.assertEqual(model.find_nested(world, 1, 0, 0), model.NONE)


class Shake(unittest.TestCase):
    def test_a_drag_shakes_the_view_by_the_speed_times_a_draw(self) -> None:
        player = a_player(along=40 << 15)
        self.assertEqual(model.shake(player, 0x7FFF), ((0x7FFF - 0x3FFF) * 40 * 3) >> 20)
        self.assertEqual(model.shake(player, 0), (-0x3FFF * 40 * 3) >> 20)
        self.assertEqual(model.shake(player, 0), -2)        # rounded down, as the shift does
        self.assertEqual(model.shake(a_player(along=(1 << 15) - 1), 0), 0)

    def test_burning_rubber_puts_eight_draws_after_the_camera_s(self) -> None:
        self.assertEqual((model.draws_after(1), model.draws_after(0), model.draws_after(-5)), (8, 0, 0))

    def test_any_other_race_does_not_shake(self) -> None:
        self.assertEqual(model.shake(a_player(along=40 << 15), None), 0)


class Followed(unittest.TestCase):
    def test_view_7_stands_on_the_entity_and_looks_at_the_car_from_where_it_was(self) -> None:
        view = model.follow(World(), Angles(), a_view(depth=120, move_x=9), a_player(x=300 << 8, z=-300 << 8),
                            model.Followed(x=1000 << 8, z=50 << 8, sector=8))
        self.assertEqual((view.x, view.z, view.sector, view.height), (1000 << 8, 50 << 8, 8, 0x1000))
        self.assertEqual((view.heading, view.depth, view.move_x), (Angles.arc(300, 0), 150, 9))

    def test_leaving_it_with_the_option_at_0_puts_the_camera_behind_the_car(self) -> None:
        view = model.stop_following(cartridge(), World(), a_view(x=1, z=2, mode=7), a_player(z=100 << 8), 0)
        self.assertEqual((view.mode, view.was_none, view.x, view.z), (2, 0, 0, (100 - 300) << 8))

    def test_leaving_it_with_the_option_at_1_turns_to_the_bumper_without_moving(self) -> None:
        view = model.stop_following(cartridge(), World(), a_view(x=1, z=2, mode=7), a_player(), 1)
        self.assertEqual((view.mode, view.was_none, view.x, view.z), (0, 1, 1, 2))

    def test_an_option_neither_0_nor_1_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            model.stop_following(cartridge(), World(), a_view(mode=7), a_player(), 2)


class Screen(unittest.TestCase):
    def test_the_view_turns_back_by_the_heading_and_stands_at_minus_the_eye(self) -> None:
        made = model.screen(cartridge(), World(), a_view(x=1000 << 8, z=-50 << 8, heading=0x1000),
                            a_player(y=-200 << 8), 30, 0, (240, 160), 2)
        self.assertEqual(made.matrix, model.turned(World(), 0x3000))
        self.assertEqual((made.x, made.y, made.z), (-1000, -(-200 + 16) - 0x20, 50))
        self.assertEqual((made.horizon, made.window, made.centre), (0, (0, 0, 240, 159), (122, 81)))

    def test_view_0_keeps_the_horizon_within_64_lines_and_lowers_the_centre_by_8(self) -> None:
        low = model.screen(cartridge(), World(), a_view(mode=0), a_player(), 100, 0, (240, 160), 0)
        high = model.screen(cartridge(), World(), a_view(mode=0), a_player(), -100, 0, (240, 160), 0)
        self.assertEqual((low.horizon, low.centre), (64, (120, 79 + 64 + 8)))
        self.assertEqual((high.horizon, high.centre), (-64, (120, 79 - 64 + 8)))

    def test_on_an_entity_its_x_is_negated_before_the_shift_and_its_z_after(self) -> None:
        view = a_view(heading=0x800, height=0x500, mode=7)
        made = model.screen_on_followed(World(), view, model.Followed(x=384, z=384, sector=1), 0x40, 100, 0,
                                        (240, 160))
        self.assertEqual((made.x, made.y, made.z), (-2, (-0x500 >> 8) + 0x40, -1))
        self.assertEqual((made.horizon, made.centre), (100, (120, 79 + 100 + 8)))


class Refused(unittest.TestCase):
    def test_a_view_outside_the_six_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            run(a_view(mode=7), a_player())


    def test_a_short_car_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            model.Player.read(b"\0" * 8, b"\0" * 8)


if __name__ == "__main__":
    unittest.main()
