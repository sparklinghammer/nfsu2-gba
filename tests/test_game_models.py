"""game_models.py: the tables, the OBJ files both ways, and what is refused. No cartridge needed."""
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import game_models as models  # noqa: E402

# A roof: two triangles and a square.
ROOF = models.Model([(0, -10, 0), (10, 0, 0), (-10, 0, 0), (10, 0, 20), (-10, 0, 20)],
                    [(0, 0), (32767, 0), (32767, 32767), (0, 16384)],
                    [((0, 0), (1, 1), (2, 2)), ((1, 0), (3, 1), (4, 2), (2, 3)), ((0, 0), (4, 1), (3, 2))],
                    ((7, 0), (0, 0)))


def cartridge(models_of: list) -> bytes:
    """The five tables of a cartridge with these models, as the authors' tool made them."""
    rom = bytearray(models.SIZES + 4096)
    points = places = polygons = 0
    for number, model in enumerate(models_of):
        corners = 4 * polygons
        here = models.totals_of([model])
        struct.pack_into("<8i4H", rom, models.MODELS + 40 * number, points, corners, places, polygons, points, polygons,
                         corners, polygons, 7, here.polygons, here.points, here.places)
        for k, point in enumerate(model.points):
            struct.pack_into("<3h", rom, models.POINTS + 6 * (points + k), *point)
        for k, place in enumerate(model.places):
            struct.pack_into("<2H", rom, models.TEX_POINTS + 4 * (places + k), *place)
        for table, k in ((models.CORNERS, 0), (models.TEX_CORNERS, 1)):
            values = [corner[k] for polygon in model.polygons for corner in polygon] + list(model.left[k])
            struct.pack_into(f"<{len(values)}H", rom, table + 2 * corners, *values)
        for k, polygon in enumerate(model.polygons):
            rom[models.SIZES + polygons + k] = len(polygon)
        points, places, polygons = points + here.points, places + here.places, polygons + here.polygons
    return bytes(rom)


class TestTheCartridge(unittest.TestCase):
    def test_models_come_back(self):
        self.assertEqual(models.read_models(cartridge([ROOF] * 78)), [ROOF] * 78)

    def test_a_row_that_does_not_follow_is_refused(self):
        rom = bytearray(cartridge([ROOF] * 78))
        rom[models.MODELS + 40] += 1
        with self.assertRaisesRegex(ValueError, "model 2: its row is"):
            models.read_models(bytes(rom))

    def test_bad_corners_are_refused(self):
        rom = bytearray(cartridge([ROOF] * 78))
        rom[models.SIZES] = 5
        with self.assertRaisesRegex(ValueError, "neither three nor four"):
            models.read_models(bytes(rom))
        rom[models.SIZES] = 3
        rom[models.CORNERS] = 5
        with self.assertRaisesRegex(ValueError, "out of the model"):
            models.read_models(bytes(rom))


class TestTheObjFiles(unittest.TestCase):
    def test_there_and_back(self):
        text = models.write_obj(ROOF, "roof", 1)
        self.assertIn("v 0 10 0\n", text)                       # the game's y goes down
        self.assertIn("vt 0 0.5\n", text)
        self.assertIn("# left corners 7 0\n", text)
        self.assertNotIn("left places", text)
        self.assertEqual(models.read_obj(text, "roof"), ROOF)

    def test_an_editor_s_file(self):
        text = "\n".join(["g roof", "v 0.2 10.000001 -0.0", "v 10 0 0", "v -10 0 0", "vn 0 1 0", "vt 0.000000 1.000000",
                          "vt 1.000000 1.000000", "vt 0.499985 0.000000", "s off", "f -3/-3/1 2/2/1 3/3/1"])
        model = models.read_obj(text, "roof")
        self.assertEqual(model.points, [(0, -10, 0), (10, 0, 0), (-10, 0, 0)])
        self.assertEqual(model.places, [(0, 0), (32767, 0), (16384, 32767)])
        self.assertEqual((model.polygons, model.left), ([((0, 0), (1, 1), (2, 2))], ((0,), (0,))))

    def test_wrong_files_are_refused(self):
        start = "v 0 0 0\nv 1 0 0\nv 0 1 0\nvt 0 0\n"
        for end, fault in (("f 1/1 2/1 4/1", "no such point"), ("f 1 2 3", "a corner is a point and a place"),
                           ("f 1//1 2//1 3//1", "a corner is a point and a place"), ("f 1/1 2/1", "not 2"),
                           ("f 1/1 2/1 3/1 1/1 2/1", "not 5"), ("", "no polygon"), ("v 0 x 0", "line 5: 'v 0 x 0'"),
                           ("v 40000 0 0\nf 1/1 2/1 3/1", "point 4 is too far"),
                           ("vt 1.5 0\nf 1/1 2/1 3/1", "place in the picture 2 is too far"),
                           ("v 0 0 0\n" * 126 + "f 1/1 2/1 3/1", "129 points, and the game has room for 128")):
            with self.assertRaisesRegex(ValueError, fault):
                models.read_obj(start + end, "roof")


class TestTheLists(unittest.TestCase):
    def test_firsts_follow_and_the_rest_is_zeros(self):
        files = models.includes_of([ROOF, ROOF], ["roof", "roof_far"])
        self.assertIn("/* 2, roof_far */\n    MODEL(5, 4, 3, 5, 4, 3),\n", files["models/models.inc"])
        self.assertIn("    0, 1, 2,\n    1, 3, 4, 2,\n    0, 4, 3,\n    7, 0,\n", files["models/corners.inc"])
        for name, length in (("points", 3 * 2909), ("corners", 4 * 2501), ("tex_points", 2 * 3739), ("sizes", 2501)):
            rows = [row for row in files[f"models/{name}.inc"].splitlines() if "/*" not in row]
            self.assertEqual(sum(row.count(",") + row.count("}") - 2 * row.count("},") + row.count("},")
                                 for row in rows), length, name)

    def test_too_much_is_refused(self):
        with self.assertRaisesRegex(ValueError, "2910 points together, and there is room for 2909"):
            models.includes_of([ROOF] * 582, ["roof"] * 582)

    def test_the_names(self):
        names = models.read_names(models.NAMES.read_text(encoding="utf-8"))
        self.assertEqual((names[0], names[28], names[43], names[77]),
                         ("car_0", "wedge_vehicle", "spoiler_1", "question_mark"))
        self.assertEqual([names[n - 1] for n in (63, 66, 69)], ["clock_tower", "lion", "car_14"])
        with self.assertRaisesRegex(ValueError, "2 names"):
            models.read_names("    MODEL_NONE,\n    MODEL_CAR_0,\n")


if __name__ == "__main__":
    unittest.main()
