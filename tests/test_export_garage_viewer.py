"""The garage viewer's files: what is packed reads back the same, and what is not whole is refused. No cartridge."""
import json
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import export_garage_viewer as viewer  # noqa: E402
import game_models  # noqa: E402

# A triangle and a square of four points, the square drawn last.
POINTS = [(-10, 0, 5), (10, 0, 5), (10, -300, 5), (-10, -300, 5)]
PLACES = [(0, 0), (32767, 0), (32767, 32767)]
POLYGONS = [((0, 0), (1, 1), (2, 2)), ((0, 0), (1, 1), (2, 2), (3, 0))]


def model(points=None, places=None, polygons=None) -> game_models.Model:
    return game_models.Model(points or POINTS, places or PLACES, polygons or POLYGONS, ((), ()))


def array(block: bytes, where: dict) -> list[int]:
    return list(struct.unpack_from(f"<{where['count']}{viewer.TYPES[where['type']]}", block, where["at"]))


def a_file() -> str:
    block = viewer.Block()
    return viewer.write_file("car03", {"picture": block.picture(bytes(range(6)), 3, 2, 0xE0)}, block)


class Packing(unittest.TestCase):
    def test_a_file_reads_back(self):
        block = viewer.Block()
        record = {"car": 3, "picture": block.picture(bytes((1, 2, 0xE0)), 3, 1, 0xE0),
                  "colours": block.array((0, 0x7FFF), "u16"), "model": block.model(model()), "name": "É\""}
        text = viewer.write_file("car03", record, block)
        self.assertTrue(text.startswith('Garage3D.receive("car03", {') and text.endswith("});\n"))
        self.assertTrue(text.isascii())
        name, read, data = viewer.read_file(text)
        self.assertEqual((name, read["car"], read["name"], read["bytes"]), ("car03", 3, "É\"", len(data)))
        at, width, height, key = read["picture"]
        self.assertEqual((data[at:at + width * height], key), (bytes((1, 2, 0xE0)), 0xE0))
        self.assertEqual(read["colours"]["at"] % 4, 0)                  # three texels were before it
        self.assertEqual(array(data, read["colours"]), [0, 0x7FFF])
        packed = {part: array(data, where) for part, where in read["model"].items()}
        self.assertEqual(packed["points"], [value for point in POINTS for value in point])
        self.assertEqual(packed["places"], [value for place in PLACES for value in place])
        self.assertEqual(packed["sizes"], [3, 4])                       # in the order they are drawn
        self.assertEqual(packed["corners"], [0, 0, 1, 1, 2, 2, 0, 0, 1, 1, 2, 2, 3, 0])

    def test_places_outside_are_nothing(self):
        found = [{"x": -1, "y": -1, "asset_id": 5}, {"x": 7, "y": 9, "asset_id": 6}]
        self.assertEqual(viewer.pastes(found), [[7, 9, 6]])

    def test_the_rules_of_the_parts(self):
        rules = {rule["kind"]: rule for rule in viewer.paste_rules()}
        self.assertEqual([rules["vinyl"][key] for key in ("when", "low", "high")], ["outside", 0x10, 0x1F])
        self.assertEqual((rules["neon"]["add"], rules["neon"]["after_bases"]), (0x90, True))
        self.assertLessEqual(set(rules), set(viewer.KINDS))


def room(chain: tuple[int, ...], flags: int = 8, height: int = 0) -> viewer.sectors.Tables:
    """Three sectors, the last the chain's holder; ``chain``: what follows each. Two corners each, enough to be read."""
    memory = bytearray()
    for number, following in enumerate(chain):
        held = number == viewer.ROOM
        node = bytearray(viewer.sectors.NODE_BYTES)
        struct.pack_into("<6H", node, 0, 2 * number, 2, 0, 0xFFFF, viewer.FLOOR_TEXTURE, 0xFFFF)
        node[0x12] = flags if held else 0
        struct.pack_into("<H", node, 0x24, following)
        memory += node
    points = len(memory)
    for corner in range(2 * len(chain)):
        memory += struct.pack("<2i4h6i4H2H2h2h2H2H", corner, -corner, *[0] * 8, 10 * corner, 20 * corner, *[0] * 8,
                              height, *[0] * 5)
    return viewer.sectors.Tables(lambda at, count: bytes(memory[at:at + count]), 0, points, 0, 0, 0, 0, 0)


class Room(unittest.TestCase):
    def test_the_floors_in_the_chain_s_order(self):
        self.assertEqual(viewer.room_of(room((0xFFFF, 0, 1))),
                         [[[2, -2, 20, 40], [3, -3, 30, 60]], [[0, 0, 0, 0], [1, -1, 10, 20]]])

    def test_another_room_is_refused(self):
        for tables, said in ((room((0xFFFF, 0, 1), flags=0), "no chain"), (room((1, 0, 1)), "no end"),
                             (room((0xFFFF, 0, 1), height=-5), "not a level floor")):
            with self.subTest(said), self.assertRaisesRegex(ValueError, said):
                viewer.room_of(tables)


class Refusals(unittest.TestCase):
    def test_a_picture_of_another_size(self):
        with self.assertRaisesRegex(ValueError, "3 x 2 with 5 texels"):
            viewer.Block().picture(bytes(5), 3, 2)

    def test_a_value_too_large(self):
        with self.assertRaisesRegex(ValueError, "does not fit u8"):
            viewer.Block().array((1, 256), "u8")

    def test_a_malformed_model(self):
        with self.assertRaisesRegex(ValueError, "out of the model"):
            viewer.Block().model(model(polygons=[((0, 0), (1, 1), (4, 2))]))
        with self.assertRaisesRegex(ValueError, "2 corners"):
            viewer.Block().model(model(polygons=[((0, 0), (1, 1))]))
        with self.assertRaisesRegex(ValueError, "more than 256"):
            viewer.Block().model(model(points=[(0, 0, 0)] * 257))

    def test_a_malformed_file(self):
        text = a_file()
        record = json.loads(viewer.LINE.fullmatch(text)[2])

        def with_(**changes) -> str:
            return f'Garage3D.receive("car03", {json.dumps({**record, **changes})});\n'

        for broken in (text[:-10], text.replace("receive", "send"), with_(format=99), with_(bytes=5),
                       with_(data=record["data"][:-8]), with_(data="%")):
            with self.subTest(broken[-40:]), self.assertRaises(ValueError):
                viewer.read_file(broken)


if __name__ == "__main__":
    unittest.main()
