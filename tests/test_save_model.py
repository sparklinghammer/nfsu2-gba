"""Synthetic checks of the save's image (``save_model``), its places compared with the C's structures."""

from __future__ import annotations

import re
import struct
import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import career_model  # noqa: E402
import save_model as model  # noqa: E402

LONG, SHORT = 47900, 23900


def cartridge() -> bytes:
    rom = bytearray(model.NEW_PAINTS + model.CARS)
    struct.pack_into("<16i", rom, model.NEW_RECORDS_NEXT, *[SHORT] * 4, *[LONG] * 12)
    struct.pack_into("<80i", rom, model.NEW_RECORDS_EVENTS, *[SHORT] * 15, *[0] * 15, *[LONG] * 50)
    rom[model.NEW_PAINTS:] = bytes(range(model.CARS))
    return bytes(rom)


NEW = model.new_profile(cartridge())


def bit_fields(source: str, name: str) -> dict[str, tuple[int, int]]:
    """A structure's bit fields read from its C: the first bit and the width, its u16 arrays aligned."""
    body = source[source.index(f"struct {name}\n"):]
    body = re.sub(r"/\*.*?\*/", "", body[:body.index("__attribute__")], flags=re.S)
    bit, fields = 0, {}
    for field, width, array, count in re.findall(r"u\d+ (?:(\w+):(\d+)|(\w+)\[(\d+)\]);", body):
        if array:
            bit = (bit + 15) // 16 * 16 + 16 * int(count)
        else:
            fields[field] = bit, int(width)
            bit += int(width)
    return fields


class Places(unittest.TestCase):
    def test_the_records_times_are_the_structures(self) -> None:
        fields = bit_fields((ROOT / "src/game/save_records.c").read_text(encoding="utf-8"), "RecordsBlock")
        found = {}
        for slot, (minutes, width, seconds) in model.TIMES.items():
            name = f"second{slot - 12}" if slot < 28 else f"event{slot - 28}"
            found[f"{name}Minutes"] = minutes - 8 * model.RECORDS_AT, width
            found[f"{name}Seconds"] = seconds - 8 * model.RECORDS_AT, 6
        self.assertEqual(found, {name: at for name, at in fields.items() if not name.startswith("unused")})

    def test_a_cars_places_are_the_structures(self) -> None:
        source = (ROOT / "src/game/save_parse.c").read_text(encoding="utf-8")
        fields = bit_fields(source, "SaveCar")
        levels = {int(level): name for name, level in
                  re.findall(r"car->(\w+) = gCarProfiles\[i\]\.packageLevels\[(\d+)\];", source)}
        self.assertEqual(model.package_bits(), {level: fields[name] for level, name in levels.items()})

    def test_no_bit_is_held_twice(self) -> None:
        bits = [bit for _name, _indices, at, width in model.LAYOUT for bit in range(at, at + width)]
        for minutes, width, seconds in model.TIMES.values():
            bits += [*range(minutes, minutes + width), *range(seconds, seconds + 6)]
        self.assertEqual(len(bits), len(set(bits)))
        self.assertLess(max(bits), 8 * model.SUM_AT)


class Image(unittest.TestCase):
    def test_a_new_profile_comes_back(self) -> None:
        image = model.pack(NEW)
        self.assertEqual(len(image), 504)
        self.assertTrue(model.valid(image))
        self.assertEqual(model.unpack(image), NEW)

    def test_the_hundredths_the_fifth_minute_and_the_wide_values_are_lost(self) -> None:
        records = list(NEW.records)
        records[0], records[12], records[17], records[28] = 70000, 24150, 4567, 5999
        back = model.unpack(model.pack(replace(NEW, records=tuple(records), points=1028)))
        self.assertEqual([back.records[k] for k in (0, 12, 17, 28)], [70000 - 65536, 100, 4500, 5900])
        self.assertEqual(back.points, 4)

    def test_two_counters_are_not_kept(self) -> None:
        back = model.unpack(model.pack(replace(NEW, stats=tuple(range(1, 11)))))
        self.assertEqual(back.stats, (1, 2, 3, 4, 5, 6, 7, 0, 9, 0))

    def test_damaged_images_are_refused(self) -> None:
        image = bytearray(model.pack(NEW))
        with self.assertRaises(ValueError):
            model.unpack(bytes(image[:-1]))
        image[3] ^= 1
        with self.assertRaises(ValueError):
            model.unpack(bytes(image))
        with self.assertRaises(ValueError):
            model.new_profile(b"\0" * 100)
        with self.assertRaises(ValueError):
            replace(NEW, gates=(0,))
        with self.assertRaises(ValueError):
            replace(NEW, records=(-1,) * 108)


class AfterRace(unittest.TestCase):
    def test_a_paid_win_is_saved_without_itself(self) -> None:
        paid = career_model.Career(18, 0xF, NEW.gates, 1, 1, 0, 0, 0, 0, 0, 0, (1, 0, 0, 0, 255), 0, 1, 1, 0)
        opened, won = model.after_race(NEW, [300] * 108, paid)
        self.assertEqual((model.unpack(opened).points, model.unpack(won).points), (10, 18))
        self.assertEqual(model.unpack(won).events_done, (1, 0, 0, 0, 255))
        self.assertEqual(model.unpack(won).stats[model.STAT_WINS], 0)
        self.assertEqual(len(model.after_race(NEW, list(NEW.records), None)), 1)

    def test_a_chip_being_written(self) -> None:
        old, new = bytes(504), b"\1" * 504
        self.assertTrue(model.half_written(old, new, new[:16] + old[16:]))
        self.assertFalse(model.half_written(old, new, new[:12] + old[12:]))
        self.assertFalse(model.half_written(old, new, old[:16] + new[16:]))
        with self.assertRaises(ValueError):
            model.half_written(old, new, b"")


if __name__ == "__main__":
    unittest.main()
