"""The opponents' model on made-up cars, gates and tables."""
import struct
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import opponent_model as model  # noqa: E402
import player_model  # noqa: E402

NONE = model.NONE


def car_bytes(number: int = 1, z: int = 0, sector: int = 3, lane: int = 2, laps: int = 1) -> tuple[bytes, bytes]:
    """A car's entity and state with only what the reading checks and a few fields set."""
    entity, block = bytearray(player_model.ENTITY_BYTES), bytearray(player_model.CAR_BYTES)
    struct.pack_into("<H", entity, 0x00, number)
    struct.pack_into("<3i", entity, 0x0C, 0x1000, 0, z)
    struct.pack_into("<H", entity, 0x4A, model.ENTITY_RUNNING)
    struct.pack_into("<H", entity, 0x08, 7)
    struct.pack_into("<H", entity, 0x78, sector)
    struct.pack_into("<2i", block, 0x0E0, 0x400, 0x4000)     # mass and its inverse
    struct.pack_into("<i", block, 0x1A0, -0x100)              # driveScale, read as unsigned by the game
    struct.pack_into("<h", block, 0x0D8, lane)
    struct.pack_into("<bbb", block, 0x0DC, 0, laps, laps)
    return bytes(entity), bytes(block)


class Reading(unittest.TestCase):
    def test_a_car_is_read_with_its_way_and_lap(self) -> None:
        car = model.Car.read(*car_bytes(number=2, z=0x5000, lane=4))
        self.assertEqual((car.number, car.place[2], car.lane, car.lapsLeft, car.sector), (2, 0x5000, 4, 1, 3))
        self.assertEqual(car.bodyDriveScale, -0x100)          # the product is shifted as a signed number
        self.assertEqual(len(car.wheels), 4)
        self.assertIn("contact", car.wheels[0])

    def test_a_cut_or_empty_car_is_refused(self) -> None:
        entity, block = car_bytes()
        with self.assertRaises(ValueError):
            model.Car.read(entity[:-1], block)
        with self.assertRaises(ValueError):
            model.Car.read(entity, bytes(len(block)))         # no mass
        with self.assertRaises(ValueError):
            model.Car.read(entity[:0x78] + b"\xff\xff" + entity[0x7A:], block)   # in no sector

    def test_a_drive_table_without_the_word_after_it_is_refused(self) -> None:
        frame = {"frames": 0, "rate": 21, "phase": 0, "mode": model.MODE_DRAG, "difficulty": 0}
        with self.assertRaises(ValueError):
            model.Race(b"", None, None, [], [], [], frame, 0, bytes(16 + 4 * model.LAST_SAMPLE))


class Arithmetic(unittest.TestCase):
    def test_the_shortest_turn_stays_within_half_a_turn(self) -> None:
        self.assertEqual(model.shortest_turn(0x100, 0x300), 0x200)
        self.assertEqual(model.shortest_turn(0x100, 0x3F00), -0x200)
        self.assertEqual(model.shortest_turn(0x3F00, 0x100), 0x200)

    def test_the_drive_curve_reads_the_word_after_its_samples(self) -> None:
        samples = list(range(0, 21 * 100, 100))
        table = struct.pack("<4i", 21, 0, 2000, 0) + struct.pack("<21i", *samples) + struct.pack("<i", 100000)
        self.assertEqual(model.drive_curve(table, 0), 0)
        self.assertEqual(model.drive_curve(table, 150), 150)
        # 2000 / 20 = 100 a sample: at 2050 the last stretch runs from the 21st sample to the word after
        self.assertEqual(model.drive_curve(table, 2050), 2000 + (100000 - 2000) // 2)

    def test_the_nearest_point_of_a_line(self) -> None:
        self.assertEqual(model.nearest((0, 0), (100, 0), 40, 30), (40, 0))

    def test_behind_the_menus_the_rims_are_driven_sixteen_times_weaker(self) -> None:
        raced, shown = model.Car.read(*car_bytes()), model.Car.read(*car_bytes())
        for car in (raced, shown):
            car.bodyDriveScale = 0x100
            for wheel in car.wheels:
                wheel["driveShare"], wheel["spin"] = 0x400, 0
        model.drive_rims(raced, 0x100000, 0)
        model.drive_rims(shown, 0x100000, 0, in_race=False)
        self.assertEqual(raced.wheels[0]["spin"], 0x400)
        self.assertEqual(shown.wheels[0]["spin"], 0x40)

    def test_behind_the_menus_a_sharp_bend_is_taken_slower(self) -> None:
        raced, shown = model.Car.read(*car_bytes()), model.Car.read(*car_bytes())
        for car in (raced, shown):
            car.pathTurn, car.launch, car.speed, car.momentum = model.SHARP + 0x100, 0x10000, 0x100000, [0, 0, 0]
        model.brake_for_bend(raced)
        model.brake_for_bend(shown, in_race=False)
        self.assertEqual(raced.braking, 0)                     # under the race's limit: no brake
        self.assertGreater(shown.braking, 0)


class CatchUp(unittest.TestCase):
    def test_only_a_circuit_and_a_drag_have_one(self) -> None:
        player, car = (model.Car.read(*car_bytes(number)) for number in (0, 1))
        player.rank, car.rank = 1, 2
        rom = bytearray(0x800000)
        struct.pack_into("<4i", rom, model.SCALES, *[0x2000] * 4)
        frame = {"frames": 100, "rate": 21, "phase": 300, "difficulty": 1}
        table = bytes(16 + 4 * (model.LAST_SAMPLE + 1))
        told = [model.catch_up(model.Race(bytes(rom), None, None, [], [], [], {**frame, "mode": mode}, 0, table),
                               player, car, 1000, 0) for mode in (0, model.MODE_SPRINT, model.MODE_KNOCK_OUT)]
        self.assertEqual(told, [250, 500, 500])


class Shortcut(unittest.TestCase):
    """A straight path, and a second segment along x that its second point opens."""

    def follow(self, taken: bool) -> model.Car:
        def point(x: int, z: int, segment: int = NONE, step: int = NONE) -> dict:
            return {"x": x, "z": z, "branch_segment": segment, "branch_step": step, "direction": 0, "sector": 0}

        path = [point(0, 0), point(0, 1000, 1, 0), *(point(0, 9000 * k) for k in (1, 2)),
                point(0, 1000), point(5000, 1000), point(5000, 9000), point(9000, 9000), point(18000, 9000)]
        frame = {"frames": 200, "rate": 21, "phase": 300, "mode": model.MODE_DRIFT, "difficulty": 0}
        race = model.Race(b"", None, mock.Mock(**{"arc.side_effect": lambda dz, dx: self.arcs.append((dz, dx)) or 0,
                                                  "cos.return_value": 0x4000, "sin.return_value": 0}),
                          path, [(0, 4), (4, 5)], [], frame, 0, bytes(16 + 4 * (model.LAST_SAMPLE + 1)),
                          takes=lambda car, segment: taken)
        self.arcs: list[tuple[int, int]] = []
        car = model.Car.read(*car_bytes(1, z=990 << 8))
        car.rank = 2
        with mock.patch.object(model, "drive_to_aim"):
            model.follow_path(race, car)
        return car

    def test_taking_it_aims_a_point_further_for_a_frame(self) -> None:
        car = self.follow(True)
        self.assertEqual((car.segment, car.step), (1, 0))
        self.assertEqual(self.arcs[0], (8000, 0))             # along its second line, not the first (0, 5000)

    def test_leaving_it_goes_on_to_the_next_point(self) -> None:
        car = self.follow(False)
        self.assertEqual((car.segment, car.step), (0, 1))
        self.assertEqual(self.arcs[0], (8000, 0))


class AfterTheCars(unittest.TestCase):
    def race(self, mode: int, group: int = 0) -> model.Race:
        frame = {"frames": 100, "rate": 21, "phase": 300, "mode": mode, "difficulty": 0}
        return model.Race(b"", None, None, [], [], [], frame, 0, bytes(16 + 4 * (model.LAST_SAMPLE + 1)), group)

    def test_a_drag_finishes_the_car_on_the_line_whatever_its_stage(self) -> None:
        cars = [model.Car.read(*car_bytes(number, sector=3 if number == 1 else 4)) for number in range(3)]
        model.finish_line(self.race(model.MODE_DRAG), cars, 3)
        self.assertEqual([car.state for car in cars], [1, model.ENTITY_FINISHED, 1])
        self.assertEqual([car.lineFlags & 3 for car in cars], [2, 0, 2])     # off the line, kept at the stage
        self.assertEqual(cars[1].lineFlags & model.ON_LINE, model.ON_LINE)

    def test_a_circuit_counts_a_lap_only_at_its_last_stage(self) -> None:
        cars = [model.Car.read(*car_bytes(0, laps=2))]
        model.finish_line(self.race(0), cars, 3)
        self.assertEqual(cars[0].lapsLeft, 2)
        cars[0].lineFlags = model.LAP_DONE
        model.finish_line(self.race(0), cars, 3)
        self.assertEqual((cars[0].lapsLeft, cars[0].state, cars[0].step), (1, model.ENTITY_RUNNING, 0))

    def test_a_sprint_finishes_the_car_on_the_line_whatever_its_stage(self) -> None:
        cars = [model.Car.read(*car_bytes(0, laps=1))]
        cars[0].lineFlags = 1
        model.finish_line(self.race(model.MODE_SPRINT), cars, 3)
        self.assertEqual(cars[0].state, model.ENTITY_FINISHED)

    def test_a_knock_out_puts_out_the_last_car(self) -> None:
        cars = [model.Car.read(*car_bytes(number, sector=4, laps=laps)) for number, laps in enumerate((2, 3, 2))]
        race = self.race(model.MODE_KNOCK_OUT)
        model.finish_line(race, cars, 3)
        self.assertEqual([(car.state, car.status) for car in cars], [(1, 7), (model.ENTITY_FINISHED, 0), (1, 7)])
        model.finish_line(race, cars, 3)                      # two are level: nobody goes
        self.assertEqual([car.state for car in cars], [1, model.ENTITY_FINISHED, 1])
        cars[0].lapsLeft = 3                                  # the player, whose car stays there
        model.finish_line(race, cars, 3)
        self.assertEqual((cars[0].state, cars[0].status), (model.ENTITY_FINISHED, 7))

    def test_a_circuit_keeps_the_last_car(self) -> None:
        cars = [model.Car.read(*car_bytes(number, sector=4, laps=2 + number)) for number in range(2)]
        model.finish_line(self.race(0), cars, 3)
        self.assertEqual([car.state for car in cars], [1, 1])

    def test_drag_places_go_by_z_the_way_the_group_runs(self) -> None:
        cars = [model.Car.read(*car_bytes(number, z=z)) for number, z in enumerate((0x100, 0x300, 0x200))]
        model.keep_places(self.race(model.MODE_DRAG, group=1), cars)
        self.assertEqual([car.rank for car in cars], [3, 1, 2])
        model.keep_places(self.race(model.MODE_DRAG, group=2), cars)
        self.assertEqual([car.rank for car in cars], [1, 3, 2])

    def test_a_crossed_gate(self) -> None:
        gate = {"normal_x": 0, "normal_z": 4096, "left_x": -100, "left_z": 50, "right_x": 100, "right_z": 50}
        self.assertTrue(model.line_crossed(gate, 0, 40, 0, 60))
        self.assertFalse(model.line_crossed(gate, 0, 10, 0, 30))
        self.assertFalse(model.line_crossed(dict(gate, normal_x=model.NO_NORMAL), 0, 40, 0, 60))


if __name__ == "__main__":
    unittest.main()
