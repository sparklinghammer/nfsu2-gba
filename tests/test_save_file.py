"""Synthetic checks of the save files (``save_file``): what is written, read again and refused."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import re
import struct
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import decode_save  # noqa: E402
import save_file as files  # noqa: E402
import save_model as model  # noqa: E402


def cartridge() -> bytes:
    rom = bytearray(model.NEW_PAINTS + model.CARS)
    struct.pack_into("<16i", rom, model.NEW_RECORDS_NEXT, *[23900] * 4, *[47900] * 12)
    struct.pack_into("<80i", rom, model.NEW_RECORDS_EVENTS, *[23900] * 15, *[0] * 15, *[47900] * 50)
    rom[model.NEW_PAINTS:] = bytes(range(model.CARS))
    return bytes(rom)


NEW = model.new_profile(cartridge())
FULL = replace(NEW, loader_flag=1, name=tuple(b"A\xe9 B\0\0\0\0"), stats=(500, 180, 3, 4, 5, 6, 7, 0, 90, 0),
               points=1023, records=(65535, *NEW.records[1:12], 6100, *NEW.records[13:]),
               bests=(1, 2, 3, 4))


def sealed(image: bytes) -> bytes:
    """The file of an image whose sum is put right."""
    body = image[:model.SUM_AT]
    return files.to_file(body + struct.pack("<I", model.checksum(body + bytes(4))))


def source(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


class Sources(unittest.TestCase):
    """The names and the bounds, against the C."""

    def test_the_looks_are_the_enumeration(self) -> None:
        body = source("include/global.h")
        names = re.findall(r"LOOK_(\w+),", body[body.index("    LOOK_FRONT_BUMPER,"):body.index("    LOOK_COUNT\n")])
        self.assertEqual([name.lower() for name in names], list(files.LOOKS))

    def test_the_statistics_are_the_counters(self) -> None:
        numbers = dict(re.findall(r"#define STAT_(\w+) +(\d+)", source("include/global.h")))
        self.assertEqual([int(numbers[name.upper()]) for name in files.STATS], list(model.KEPT_STATS))

    def test_the_best_scores_are_the_games(self) -> None:
        body = source("src/game/save_parse.c")
        kept = re.findall(r"image->(best\d+) = gContext->([\w.]+);", body)
        self.assertEqual([re.sub(r"menu\.|\.best|Best", "", name).replace("Run", "_run").replace("Tuning", "_tuning")
                          for _, name in kept], list(files.BESTS))
        order = re.findall(r"u16 (best\d+);", body)
        self.assertEqual(order, [name for name, _ in kept])

    def test_the_looks_go_as_far_as_the_garage(self) -> None:
        table = re.search(r"sGarageFieldMaxLevels\[11\] =\s*\{([^}]*)\}", source("src/data/part_groups.c"))[1]
        garage = [int(word) for word in re.findall(r"\d+", table)]
        last = int(re.search(r"FIELD_LAST_OPTION +(\d+)", source("src/game/garage_menu.c"))[1])
        self.assertEqual(list(files.LOOK_MOST), garage[:6] + [last, last] + garage[8:])

    def test_the_gates_and_the_events(self) -> None:
        self.assertIn(f"#define GATE_TOP {files.GATE_MOST} ", source("include/career.h"))
        firsts = (*files.results_model.FIRST_EVENTS, 80)
        self.assertEqual(files.EVENTS, tuple(end - first for first, end in zip(firsts, firsts[1:])))
        self.assertEqual(files.MOST["current_car"], model.CARS - 1)
        self.assertIn("Random_Next() % 7", source("src/game/race_open.c"))
        self.assertIn("SETTING(ROW_TRANSMISSION).maximum = 1;", source("src/game/profile_screens.c"))
        self.assertRegex(source("src/game/audio_screen.c"), f"VOLUME_TOP +{files.MOST['music']}\n")


class Files(unittest.TestCase):
    def test_a_file_is_the_image_turned_by_blocks_then_an_erased_block(self) -> None:
        image = model.pack(FULL)
        data = files.to_file(image)
        self.assertEqual(len(data), 512)
        self.assertEqual(data[:8], image[7::-1])
        self.assertEqual(data[496:504], image[503:495:-1])
        self.assertEqual(data[504:], b"\xFF" * 8)
        self.assertEqual(data[:504], decode_save.file_order(image))
        self.assertEqual(files.from_file(data), image)

    def test_a_file_the_game_would_not_take_is_refused(self) -> None:
        data = files.to_file(model.pack(FULL))
        for wrong in (data[:504], data + b"\0", b"\xFF" * 512, data[:9] + bytes([data[9] ^ 1]) + data[10:]):
            with self.assertRaises(ValueError):
                files.read(wrong)
        with self.assertRaises(ValueError):
            files.to_file(data)

    def test_the_readable_file_gives_the_same_file_back(self) -> None:
        for profile in (NEW, FULL):
            data = files.to_file(model.pack(profile))
            told = json.loads(json.dumps(files.read(data)))
            self.assertEqual(files.write(told), data)
            self.assertEqual(files.from_text(told), profile)

    def test_what_the_readable_file_says(self) -> None:
        told = files.to_text(FULL)
        self.assertEqual(told["name"], "A\xe9 B")
        self.assertEqual(told["stats"], {"distance": 500, "collisions": 3, "nitrous": 4, "rubber": 5, "wins": 6,
                                         "losses": 7, "fastest": 180, "best_jump": 90})
        self.assertEqual(told["records"]["drift_scores"][0], 65535)
        self.assertEqual(told["records"]["drag_times"], ["1:01", "3:59", "3:59", "3:59"])
        self.assertEqual([len(told["records"][name]) for name in files.RECORDS], [12, 4, 12, 80])
        self.assertEqual(told["records"]["events"][14:16] + told["records"]["events"][29:31], ["3:59", 0, 0, "7:59"])
        self.assertEqual(told["cars"][5]["looks"]["paint"], 5)

    def test_the_last_block_is_not_looked_at_when_reading(self) -> None:
        data = files.to_file(model.pack(FULL))
        self.assertEqual(files.read(data[:504] + bytes(8)), files.read(data))

    def test_a_bit_no_field_holds_is_refused(self) -> None:
        image = bytearray(model.pack(FULL))
        image[0x152] = 1
        with self.assertRaisesRegex(ValueError, "no field"):
            files.read(sealed(bytes(image)))
        image = bytearray(model.pack(FULL))
        image[model.RECORDS_AT + 0x18] |= 0x3F                     # sixty-three seconds
        with self.assertRaisesRegex(ValueError, "59 seconds"):
            files.read(sealed(bytes(image)))


class Refusals(unittest.TestCase):
    def refuse(self, words: str, **changes: object) -> None:
        with self.assertRaisesRegex(ValueError, words):
            files.write(files.to_text(NEW) | changes)

    def test_a_value_past_its_field(self) -> None:
        self.refuse("points", points=1024)
        self.refuse("nibbles", nibbles=[16] + [0] * 37)
        self.refuse("points", points=-1)
        self.refuse("points", points=True)
        self.refuse("points", points="10")
        self.refuse("gates", gates=[0] * 15)
        self.refuse("gates", gates=5)
        self.refuse("camera", camera=2)

    def test_what_the_game_never_gives(self) -> None:
        for name, highest in files.MOST.items():
            files.write(files.to_text(NEW) | {name: highest})
            self.refuse(f"{name}: {highest} at most", **{name: highest + 1})
        files.write(files.to_text(NEW) | {"gates": [5] * 16, "events_done": [15, 15, 15, 20, 15]})
        self.refuse("gates: 5 at most", gates=[0] * 15 + [6])
        self.refuse("events_done: 20 at most", events_done=[0, 0, 0, 21, 255])
        self.refuse("events_done: 15 at most", events_done=[255, 0, 0, 0, 255])

    def test_a_look_no_menu_offers(self) -> None:
        cars = files.to_text(NEW)["cars"]
        for name, highest in zip(files.LOOKS, files.LOOK_MOST):
            changed = copy.deepcopy(cars)
            changed[17]["looks"][name] = highest
            files.write(files.to_text(NEW) | {"cars": changed})
            changed[17]["looks"][name] = highest + 1
            self.refuse(f"car 17, {name}: {highest} at most", cars=changed)

    def test_a_read_file_past_them(self) -> None:
        with self.assertRaisesRegex(ValueError, "current_car"):
            files.read(files.to_file(model.pack(replace(NEW, current_car=18))))

    def test_a_name(self) -> None:
        self.refuse("name", name="NINE LONG")
        self.refuse("name", name="\u0416")
        self.refuse("name", name=5)

    def test_a_statistic_past_its_field(self) -> None:
        self.refuse("stats", stats=files.to_text(NEW)["stats"] | {"wins": 65536})
        self.refuse("stats", stats=files.to_text(NEW)["stats"] | {"draws": 1})
        with self.assertRaisesRegex(ValueError, "stats"):
            files.check(replace(NEW, stats=(65536, *NEW.stats[1:])))

    def test_a_time(self) -> None:
        records = files.to_text(NEW)["records"]
        for wrong in ("4:00", "0:60", "1:5", 100, "8:00"):              # a drag's minutes have two bits
            self.refuse("records|time", records=records | {"drag_times": [wrong, "0:00", "0:00", "0:00"]})
        self.refuse("4 values", records=records | {"drag_times": ["0:00"]})
        self.refuse("events", records=records | {"events": ["0:10"] * 80})

    def test_a_key_missing_or_not_known(self) -> None:
        told = files.to_text(NEW)
        self.refuse("not known: \\['speed'\\]", speed=1)
        del told["points"]
        with self.assertRaisesRegex(ValueError, "missing: \\['points'\\]"):
            files.from_text(told)
        with self.assertRaises(ValueError):
            files.from_text([])

    def test_the_cars(self) -> None:
        cars = files.to_text(NEW)["cars"]
        self.refuse("looks", cars=cars[:17])
        self.refuse("cars: a list", cars={})
        spoiled = copy.deepcopy(cars)
        spoiled[3]["looks"]["rims"] = 32                                # past its five bits
        self.refuse("looks", cars=spoiled)
        spoiled = copy.deepcopy(cars)
        spoiled[3]["packages"][3] = 2                                   # a bonus has one bit
        self.refuse("packages", cars=spoiled)
        del spoiled[3]["looks"]
        self.refuse("a car", cars=spoiled)


class Command(unittest.TestCase):
    def run_main(self, *words: object) -> tuple[int, str]:
        told = io.StringIO()
        with contextlib.redirect_stdout(told), contextlib.redirect_stderr(told):
            code = files.main([str(word) for word in words])
        return code, told.getvalue()

    def test_new_read_and_write(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "rom").write_bytes(cartridge())
            first, second, text = folder / "one/new.sav", folder / "again.sav", folder / "one/new.json"
            self.assertEqual(self.run_main("--new", "--rom", folder / "rom", "--sav", first)[0], 0)
            self.assertEqual(self.run_main("--read", first, "--json", text)[0], 0)
            self.assertEqual(self.run_main("--write", text, "--sav", second)[0], 0)
            self.assertEqual(first.read_bytes(), files.to_file(model.pack(NEW)))
            self.assertEqual(second.read_bytes(), first.read_bytes())
            self.assertEqual(self.run_main("--new", "--rom", folder / "rom", "--language", 2, "--sav", first)[0], 0)
            chosen = files.read(first.read_bytes())                 # the units stay those of the English profile
            self.assertEqual((chosen["language"], chosen["metric"]), (2, 0))
            self.assertEqual(self.run_main("--new", "--rom", folder / "rom", "--language", 4, "--sav", first)[0], 1)

    def test_a_refusal_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "bad.sav").write_bytes(b"\xFF" * 512)
            code, told = self.run_main("--read", folder / "bad.sav", "--json", folder / "out.json")
            self.assertEqual(code, 1)
            self.assertIn("refused: the sum is wrong", told)
            (folder / "bad.json").write_text("{", encoding="utf-8")
            self.assertEqual(self.run_main("--write", folder / "bad.json", "--sav", folder / "out.sav")[0], 1)
            self.assertEqual(sorted(path.name for path in folder.iterdir()), ["bad.json", "bad.sav"])


if __name__ == "__main__":
    unittest.main()
