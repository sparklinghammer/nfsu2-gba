"""title_film.py and fixed_tables.py: the film both ways, and what is refused. No cartridge needed."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import fixed_tables  # noqa: E402
import game_pictures  # noqa: E402
import title_film as film  # noqa: E402

EMPTY = bytes(film.WIDTH)


def cartridge(frames: list[bytes]) -> bytes:
    """A cartridge with a film and the race's colours, all different."""
    content = bytearray(film.FILM + film.FILM_BYTES)
    colours = b"".join(struct.pack("<H", number) for number in range(256))
    at = game_pictures.RACE_COLOURS + game_pictures.BANK * (film.TITLE_CITY + 1)
    content[at:at + len(colours)] = colours
    made = b"".join(map(film.write_frame, frames))
    content[film.FILM:film.FILM + len(made)] = made
    return bytes(content)


class TestTheRows(unittest.TestCase):
    def test_there_and_back(self):
        pixels = bytes([0, 0, 7, 8]) + bytes(film.WIDTH - 5) + bytes([9])
        content = film.write_row(pixels)
        self.assertEqual(content, bytes([2, 2, 7, 8, 128, 0, 123, 1, 9]))
        self.assertEqual(film.read_row(content, "row"), pixels)

    def test_an_empty_row_and_a_full_one(self):
        self.assertEqual(film.write_row(EMPTY), bytes([128, 0, 128]))
        full = bytes([5]) * film.WIDTH
        self.assertEqual(film.write_row(full), bytes([0, 128]) + full[:128] + bytes([0, 128]) + full[:128])
        self.assertEqual(film.read_row(film.write_row(full), "row"), full)

    def test_broken_rows_are_refused(self):
        for content, fault in ((bytes([128, 0]), "stops before its end"), (bytes([10]), "stops before its end"),
                               (bytes([128, 0, 129]), "does not end with its 256 pixels"),
                               (bytes([128, 0, 128, 1]), "does not end with")):
            with self.assertRaisesRegex(ValueError, f"frame 1, row 2 {fault}"):
                film.read_row(content, "frame 1, row 2")


class TestTheFilm(unittest.TestCase):
    def setUp(self):
        self.frames = [bytes([0, number + 1]) * (film.WIDTH * film.ROWS // 2) if number == 4
                       else EMPTY * film.ROWS for number in range(film.FRAMES)]

    def test_there_and_back(self):
        content = b"".join(map(film.write_frame, self.frames))
        self.assertEqual(film.read_film(content), self.frames)
        for broken, fault in ((content[1:], "frame 0, row 0 has the number"), (content + b"\0", "1 bytes follow"),
                              (content[:-6], "frame 8, row 199 is missing")):
            with self.assertRaisesRegex(ValueError, fault):
                film.read_film(broken)

    def test_an_edited_frame(self):
        frames = [EMPTY * film.ROWS] * film.FRAMES
        rows = film.read_film(b"".join(map(film.write_frame, frames)))
        self.assertEqual(rows, frames)
        original, room = film.FILM_BYTES, len(b"".join(map(film.write_frame, frames)))
        film.FILM_BYTES = room
        self.addCleanup(setattr, film, "FILM_BYTES", original)
        rom = cartridge(frames)
        with tempfile.TemporaryDirectory() as folder:
            lists, edited = Path(folder, "lists"), Path(folder, "edited")
            film.prepare(rom, lists)
            self.assertEqual((lists / "film.bin").read_bytes(), rom[film.FILM:film.FILM + room])
            edited.mkdir()
            self.assertEqual(film.prepare_edited(rom, edited, lists), [])
            painted = bytes(film.WIDTH * film.ROWS - 1) + bytes([3])
            png = game_pictures.write_png(film.WIDTH, film.ROWS, painted, film.colours_shown(rom))
            (edited / "frame_2.png").write_bytes(png)
            with self.assertRaisesRegex(ValueError, "the film takes 2 bytes too many"):
                film.prepare_edited(rom, edited, lists)
            (edited / "frame_9.png").write_bytes(png)
            with self.assertRaisesRegex(ValueError, "not a frame of the film: frame_9.png"):
                film.prepare_edited(rom, edited, lists)


class TestTheFixedTables(unittest.TestCase):
    def test_sines(self):
        values = fixed_tables.sines()
        self.assertEqual((len(values), values[0], values[4096], values[1], values[8191]), (8192, 0, 16384, 6, 6))

    def test_logo(self):
        with tempfile.TemporaryDirectory() as folder:
            fixed_tables.prepare(bytes(range(192)), Path(folder))
            self.assertEqual(Path(folder, "logo.bin").read_bytes(), bytes(range(4, 160)))
            self.assertTrue(Path(folder, "sines.inc").read_text().startswith("\t.hword\t0, 6, 12, 18, "))
            with self.assertRaisesRegex(ValueError, "too short"):
                fixed_tables.prepare(bytes(100), Path(folder))


if __name__ == "__main__":
    unittest.main()
