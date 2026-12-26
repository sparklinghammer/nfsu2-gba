"""game_pictures.py and pack_lzss.py on pictures made here, with no cartridge."""

import random
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT.parent / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import game_pictures as pictures  # noqa: E402
import nfs_lzss  # noqa: E402
import pack_lzss as pack  # noqa: E402
from test_nfsu2_textures import ROM_PATH, rom_available  # noqa: E402

COLOURS = [(k, k, 255 - k) for k in range(255)] + [(0, 0, 255)]        # 255 looks like 0


def some_pixels(size: int, seed: int = 1) -> bytes:
    """Runs and repeats, as a picture has."""
    chance, out = random.Random(seed), bytearray()
    while len(out) < size:
        if out and chance.random() < 0.6:
            back = chance.randrange(1, min(len(out), 700) + 1)
            for _ in range(chance.randrange(3, 40)):
                out.append(out[-back])
        else:
            out += bytes([chance.randrange(16)]) * chance.randrange(1, 4)
    return bytes(out[:size])


def png(width: int, height: int, kind: int, rows: bytes, depth: int = 8) -> bytes:
    def chunk(name: bytes, content: bytes) -> bytes:
        return struct.pack(">I", len(content)) + name + content + struct.pack(">I", zlib.crc32(name + content))
    return (pictures.PNG_SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, kind, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class TestThePacker(unittest.TestCase):
    def test_what_is_packed_is_unpacked_the_same(self):
        for size in (1, 2, 17, 18, 19, 500, 9000):
            pixels = some_pixels(size)
            for packed in (pack.pack(pixels), pack.pack_tight(pixels)):
                self.assertEqual(nfs_lzss.decode(packed), (pixels, len(packed)))

    def test_the_tight_one_is_never_longer(self):
        pixels = some_pixels(6000, 3)
        self.assertLess(len(pack.pack_tight(pixels)), len(pack.pack(pixels)))

    def test_the_longest_copy_is_taken_and_written_as_the_engine_reads_it(self):
        # three bytes, then seven more from three back: flags 0001, length 7 - 3, distance 3 - 1
        self.assertEqual(pack.pack(b"abcabcabca"), bytes([0x10, 10, 0, 0, 0x10]) + b"abc" + bytes([0x40, 2]))

    def test_the_stored_end_is_cut(self):
        pixels = some_pixels(700)
        stored = pack.pack_as_stored(pixels)
        self.assertEqual(len(stored) % 4, 0)
        self.assertTrue(pack.pack(pixels).startswith(stored[:-4]))

    def test_the_lost_pixels_give_the_stream_back(self):
        for seed in range(12):
            pixels = some_pixels(40 * 30, seed)
            stored = pack.pack_as_stored(pixels)
            known = pictures.whole_pixels(stored, len(pixels))
            self.assertLess(known, len(pixels))
            found = pixels[:known] + pack.lost_pixels(pixels[:known], len(pixels), stored, 40)
            self.assertEqual((len(found), pack.pack_as_stored(found)), (len(pixels), stored))

    def test_what_cannot_be_packed_is_refused(self):
        with self.assertRaisesRegex(ValueError, "cannot be packed"):
            pack.pack(b"")
        with self.assertRaisesRegex(ValueError, "two pixels"):
            pack.pack_as_stored(b"a")
        with self.assertRaisesRegex(ValueError, "nothing to look for"):
            pack.lost_pixels(bytes(40), 40, b"", 8)
        with self.assertRaisesRegex(ValueError, "no ending found"):
            pack.lost_pixels(bytes(40), 48, b"\x10\x30\0\0", 8)


class TestThePng(unittest.TestCase):
    def read(self, content: bytes, original: bytes) -> bytes:
        return pictures.pixels_of(content, original, (4, 2), COLOURS, "a.png")

    def test_the_numbers_come_back(self):
        pixels = bytes([0, 1, 2, 255, 4, 5, 6, 7])
        self.assertEqual(self.read(pictures.write_png(4, 2, pixels, COLOURS), bytes(8)), pixels)

    def test_plain_colours_find_their_numbers(self):
        original = bytes([255, 0, 9, 9, 9, 9, 9, 255])
        rows = b"".join(b"\0" + b"".join(bytes((*COLOURS[v], 255)) for v in row)
                        for row in (b"\xff\x00\x09\x03", b"\x09\x09\xff\xff"))
        # where the picture had 255 it stays; elsewhere the number it has most
        self.assertEqual(self.read(png(4, 2, 6, rows), original), bytes([255, 0, 9, 3, 9, 9, 255, 255]))

    def test_the_filters_are_undone(self):
        rows = b"\x01\x05\x01\x01\x01" + b"\x02\x01\x00\x00\x00"
        self.assertEqual(pictures.unfilter(rows, 4, 2, 1), bytes([5, 6, 7, 8, 6, 6, 7, 8]))
        self.assertEqual(pictures.unfilter(b"\0\x0a\x14\x03\x01\x01", 2, 2, 1), bytes([10, 20, 6, 14]))
        self.assertEqual(pictures.unfilter(b"\0\x0a\x14\x04\x01\x01", 2, 2, 1), bytes([10, 20, 11, 21]))

    def test_a_wrong_file_is_refused(self):
        good = pictures.write_png(4, 2, bytes(8), COLOURS)
        pink = b"".join(b"\0" + bytes((255, 0, 255)) * 4 for _ in range(2))
        for content, why in ((b"GIF89a", "not a PNG"), (good[:60], "cut short"),
                             (pictures.write_png(2, 4, bytes(8), COLOURS), "the game wants 4 x 2"),
                             (png(4, 2, 2, pink), "not in its palette"), (png(4, 2, 2, pink[:9]), "bytes of rows"),
                             (png(4, 2, 0, b"\0\0\0\0\0" * 2), "256 colours or in RGB"),
                             (png(4, 2, 2, b"\x09" + pink[1:]), "filter 9")):
            with self.assertRaisesRegex(ValueError, why):
                self.read(content, bytes(8))


class TestTheWorldsPalettes(unittest.TestCase):
    def test_each_picture_has_the_palette_of_where_it_is_shown(self):
        with mock.patch("game_tracks.picture_cities", return_value={5: 2, 9: 0}):
            places = pictures.world_palettes(b"")
        self.assertEqual([places[k] for k in (4, 5, 9, 1007, 1008)], [0x659D84, 0x65A184, 0x659D84, 0x659D84, 0x38AB44])
        self.assertEqual(len(places), 1009)


@unittest.skipUnless(rom_available(), "needs the cartridge")
class TestTheCarsPictures(unittest.TestCase):
    def test_each_is_worn_as_the_set_up_wears_it(self):
        rom = ROM_PATH.read_bytes()
        store = next(store for store in pictures.STORES if store.folder == "world")
        uses, entries = pictures.car_pictures(rom), pictures.read_directory(rom, store)
        self.assertEqual({use: list(uses.values()).count(use) for use in ("ramps", "rim", "neon")},
                         {"ramps": 870, "rim": 19, "neon": 3})
        neon, rim, sheet = pictures.colours_of(rom, store, [entries[number] for number in (933, 154, 2)])
        race = pictures.colours_at(rom, 0x659D84)
        self.assertEqual((neon[11:16], rim[17:32], sheet[:32]), (race[0x9B:0xA0], race[0xC1:0xD0],
                                                                 race[0xD0:0xE0] + race[0xC0:0xD0]))


class TestTheTiles(unittest.TestCase):
    def test_tiles_and_rows_go_both_ways(self):
        stored = bytes(range(64))                      # two tiles side by side
        rows = pictures.untiled(stored, 16, 8)
        # byte 1 is 0x01: the third pixel is 1, the fourth 0; the second tile begins at x = 8
        self.assertEqual(rows[:10], bytes([0, 0, 1, 0, 2, 0, 3, 0, 0, 2]))
        self.assertEqual(pictures.tiled(rows, 16, 8), stored)

    def test_what_is_not_tiles_is_refused(self):
        for action in (lambda: pictures.untiled(bytes(32), 8, 7), lambda: pictures.untiled(bytes(31), 8, 8),
                       lambda: pictures.tiled(bytes([16]) * 64, 8, 8), lambda: pictures.tiled(bytes(60), 8, 8)):
            with self.assertRaisesRegex(ValueError, "are not 8 x"):
                action()


class TestTheWalls(unittest.TestCase):
    ROWS = b"abab" + b"cdcc"                           # columns ac, bd, ac, bc

    def test_a_column_is_kept_once(self):
        stored = pictures.walled(self.ROWS, 4, 2)
        self.assertEqual(stored, bytes([0, 1, 0, 2]) + b"acbdbc")
        self.assertEqual(pictures.unwalled(stored, 4, 2), self.ROWS)

    def test_only_a_city_s_wall_is_by_columns(self):
        city, garage = pictures.STORES[:2]
        self.assertEqual([pictures.kind_of(city, flags, 5) for flags in (2, 0x12, 0, 0x10)],
                         ["wall", "wall", "rows", "rows"])
        self.assertEqual(pictures.kind_of(garage, 0, 5), "rows")
        floor = pictures.Picture(10, "rows", 4, 12, 4, 2)
        self.assertEqual(pictures.read_pixels(b"...." + self.ROWS, floor), self.ROWS)
        self.assertEqual(pictures.as_stored(floor, self.ROWS), self.ROWS)

    def test_rows_and_columns(self):
        self.assertEqual(pictures.turned(b"abcdef", 3, 2), b"adbecf")
        self.assertEqual(pictures.turned(b"adbecf", 2, 3), b"abcdef")

    def test_a_wrong_wall_is_refused(self):
        with self.assertRaisesRegex(ValueError, "cut short"):
            pictures.unwalled(bytes([0, 3]) + b"acbd", 2, 2)
        with self.assertRaisesRegex(ValueError, "are not 4 x 2"):
            pictures.walled(b"abc", 4, 2)
        many = b"".join(bytes([k & 255]) for k in range(512)) + b"".join(bytes([k >> 8]) for k in range(512))
        with self.assertRaisesRegex(ValueError, "512 different columns"):
            pictures.walled(many, 512, 2)


class TestTheLight(unittest.TestCase):
    def test_greys_grow_with_the_light(self):
        # 32 greys, then the last one again: the first of two equal colours is taken
        bank = struct.pack("<256H", *(min(k, 31) * 0x421 for k in range(256)))
        table = pictures.shading(bank)
        self.assertEqual(len(table), 4096)
        self.assertEqual(table[16 * 20:16 * 21], bytes([5, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 31, 31]))
        self.assertEqual(table[16 * 200 + 8], 31)

    def test_a_palette_cut_short_is_refused(self):
        with self.assertRaises(struct.error):
            pictures.shading(bytes(510))


class TestThePalettes(unittest.TestCase):
    def test_every_colour_comes_back(self):
        for first in range(0, 0x8000, 256):
            bank = struct.pack("<256H", *range(first, first + 256))
            self.assertEqual(pictures.read_palette(pictures.write_palette(bank), "a.pal"), bank)

    def test_a_wrong_palette_is_refused(self):
        good = pictures.write_palette(bytes(512))
        for text, why in (("RIFF", "not a palette"), (good[:-6], "not a palette"),
                          (good.replace("0 0 0", "0 0 300", 1), "colour 0 is not"),
                          (good.replace("0 0 0", "0 0", 1), "colour 0 is not")):
            with self.assertRaisesRegex(ValueError, why):
                pictures.read_palette(text, "a.pal")


class TestAChangedStore(unittest.TestCase):
    """A store of two pictures, in folders made here."""

    def setUp(self):
        self.held = tempfile.TemporaryDirectory()
        self.addCleanup(self.held.cleanup)
        self.source, self.edited, self.folder = (Path(self.held.name) / n for n in ("source", "edited", "new"))
        for place in (self.source, self.edited, self.folder):
            place.mkdir()
        self.packed = some_pixels(64 * 32, 9)
        first = pack.pack_as_stored(self.packed)
        directory = len(first) + 4
        self.store = pictures.Store("menus", 0, directory, directory, 2)
        entry = "<HH4xIHH18xB1x"
        self.rom = (first + bytes([5]) * 4
                    + struct.pack(entry, 0, pictures.PACKED, 0, 64, 32, 5)
                    + struct.pack(entry, 1, 0, len(first), 2, 2, 5))
        for name, width, height, pixels, content in (("0000", 64, 32, self.packed, first), ("0001", 2, 2, b"\5" * 4, b"\5" * 4)):
            (self.source / f"{name}.png").write_bytes(pictures.write_png(width, height, pixels, COLOURS))
            for place in (self.source, self.folder):
                (place / f"{name}.bin").write_bytes(content)

    def edit(self) -> list[str]:
        return pictures.edit_store(self.rom, self.store, self.edited, self.folder, self.source)

    def test_a_changed_picture_is_taken(self):
        (self.edited / "0001.png").write_bytes(pictures.write_png(2, 2, bytes([1, 2, 3, 4]), COLOURS))
        (self.edited / "0000.png").write_bytes((self.source / "0000.png").read_bytes())
        self.assertEqual(self.edit(), ["menus/0001"])
        self.assertEqual((self.folder / "0001.bin").read_bytes(), bytes([1, 2, 3, 4]))

    def test_too_much_and_strangers_are_refused(self):
        noise = random.Random(4).randbytes(64 * 32)
        (self.edited / "0000.png").write_bytes(pictures.write_png(64, 32, noise, COLOURS))
        with self.assertRaisesRegex(ValueError, "bytes too many"):
            self.edit()
        (self.edited / "0002.png").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "not a file of the game's menus: 0002.png"):
            self.edit()


class TestTheDirectory(unittest.TestCase):
    def test_a_wrong_directory_is_refused(self):
        with self.assertRaisesRegex(ValueError, "past the cartridge"):
            pictures.read_directory(bytes(100), pictures.STORES[0])
        with self.assertRaisesRegex(ValueError, "entry 0 is not a picture's"):
            pictures.read_directory(bytes(pictures.ENTRY), pictures.Store("menus", 0, 4, 0, 1))
        entry = struct.pack("<HH4xIHH18xB1x", 0, 0, 0, 2, 2, 5)
        with self.assertRaisesRegex(ValueError, "one after the other"):
            pictures.read_directory(entry, pictures.Store("menus", 0, 0, 0, 1))

    def test_the_prepared_files_are_made_once(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / pictures.STAMP).write_text(pictures.stamp(b"a cartridge"), encoding="ascii", newline="\n")
            pictures.prepare(b"a cartridge", folder)
            self.assertEqual([p.name for p in folder.iterdir()], [pictures.STAMP])
            with self.assertRaises(ValueError):          # another cartridge: done again, and refused
                pictures.prepare(b"another", folder)

    def test_the_sources_list_every_picture_once(self):
        for store, name in zip(pictures.STORES, ("src/data/city_pictures.s", "src/data/garage_pictures.s",
                                                 "src/data/world_pictures.s", "src/data/menu_pictures.s",
                                                 "include/race_picture_list.inc")):
            rows = [line.split()[1].rstrip(",") for line in (ROOT / name).read_text(encoding="ascii").splitlines()
                    if line.startswith(("\tpacked\t", "\tplain\t", "\tsprite\t", "\ttiles\t", "\teffect\t",
                                        "\tunread\t", "\tpage\t", "\twall\t", "\tband\t"))]
            self.assertEqual(rows, [f"{k:04d}" for k in range(store.count)], name)


if __name__ == "__main__":
    unittest.main()
