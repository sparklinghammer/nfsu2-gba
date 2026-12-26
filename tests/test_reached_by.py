"""reached_by.py: tables of routines, hidden calls and refusals on a synthetic image, and the two files' names."""

import struct
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "scripts"))

import function_index  # noqa: E402
import reached_by  # noqa: E402

BASE = reached_by.ROM_BASE


def bl(at: int, target: int) -> bytes:
    offset = target - at - 4
    return struct.pack("<2H", 0xF000 | offset >> 12 & 0x7FF, 0xF800 | offset >> 1 & 0x7FF)


def an_image() -> bytes:
    rom = bytearray(0x200)
    rom[0:4] = struct.pack("<I", 0xEA00002E)                    # b to 0xC0
    rom[0x100:0x104] = bl(0x100, 0x140)
    rom[0x110:0x114] = bl(0x110, 0x100)
    rom[0x124:0x128] = struct.pack("<I", BASE + 0x161)          # a literal, with the Thumb bit
    rom[0x180:0x18C] = struct.pack("<3I", BASE + 0x101, 0, BASE + 0x121)
    return bytes(rom)


STARTS = [(BASE + at, name) for at, name in ((0x100, "A"), (0x120, "B"), (0x140, "C"), (0x160, "D"), (0x170, "E"))]


class TestTheScan(unittest.TestCase):
    def test_a_table_is_read_without_its_empty_entries(self):
        rows = reached_by.table_rows(an_image(), dict(STARTS), {"sT": (BASE + 0x180, 3)})
        self.assertEqual(rows, [("sT", 0, "A"), ("sT", 2, "B")])

    def test_an_entry_that_is_no_function_is_refused(self):
        with self.assertRaisesRegex(ValueError, r"sT\[2\] holds 0x08000121"):
            reached_by.table_rows(an_image(), {BASE + 0x100: "A"}, {"sT": (BASE + 0x180, 3)})
        with self.assertRaisesRegex(ValueError, "past the end"):
            reached_by.table_rows(an_image(), dict(STARTS), {"sT": (BASE + 0x1F8, 3)})

    def test_calls_and_literals_give_their_function(self):
        users = reached_by.code_users(an_image(), dict(STARTS), STARTS, (BASE + 0x100, BASE + 0x180))
        self.assertEqual(users, {"A": set(), "B": set(), "C": {"A"}, "D": {"B"}, "E": set()})     # A's own call left out

    def test_the_header_gives_the_first_routine(self):
        self.assertEqual(reached_by.header_branch(an_image()), BASE + 0xC0)
        with self.assertRaisesRegex(ValueError, "is no branch"):
            reached_by.header_branch(bytes(8))


class TestTheIndexReadsIt(unittest.TestCase):
    def test_enumerations_name_the_cases(self):
        text = "enum\n{\n    ROW_A,\n    ROW_B\n};\nenum\n{\n    CASE_NONE = -1,\n    CASE_A,   /* one */\n    CASE_C = 4,\n    CASE_D\n};\n"
        self.assertEqual(function_index.enum_names(text, "CASE_"), {-1: "CASE_NONE", 0: "CASE_A", 4: "CASE_C", 5: "CASE_D"})
        with self.assertRaisesRegex(ValueError, "no enumeration of OTHER_"):
            function_index.enum_names(text, "OTHER_")

    def test_the_uses_are_added_and_a_stale_name_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "ghidra").mkdir()
            (root / "include").mkdir()
            (root / "include/entity.h").write_text("enum { TYPE_CAR, TYPE_TREE = 8 };", encoding="utf-8")
            tables, reached = root / function_index.TABLES_FILE, root / function_index.REACHED_FILE
            tables.write_text("table,index,function\nsEntityRoutines,7,A\nsEntityRoutines,8,A\n", encoding="utf-8")
            reached.write_text("function,by\nB,A C\nC,nothing\nD,header\n", encoding="utf-8")
            made = {name: function_index.Function(name, "a.c", "C") for name in "ABCD"}
            function_index.add_scan(root, made)
            self.assertEqual(function_index.callers(made["A"]), "`sEntityRoutines[7]`, `sEntityRoutines[TYPE_TREE]`")
            self.assertEqual(function_index.callers(made["B"]), "`A`, `C`")
            self.assertEqual(function_index.callers(made["C"]), "*nothing*")
            self.assertEqual(function_index.callers(made["D"]), "the cartridge's header")
            for path, text in ((tables, "table,index,function\nsEntityRoutines,7,Gone\n"), (reached, "function,by\nB,Gone\n")):
                path.write_text(text, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Gone is no function"):
                    function_index.add_scan(root, {name: function_index.Function(name, "a.c", "C") for name in "ABCD"})
            reached.write_text("function\nB\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "each row must have"):
                function_index.read_scan(root, function_index.REACHED_FILE, ["function", "by"])

    def test_every_function_has_a_user_or_is_said_to_have_none(self):
        found = function_index.build(PROJECT)
        silent = [f.name for f in found if f.address is not None and not function_index.callers(f)]
        self.assertEqual(silent, [], "rerun scripts/reached_by.py --write")


if __name__ == "__main__":
    unittest.main()
