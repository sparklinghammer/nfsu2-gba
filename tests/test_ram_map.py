"""ram_map.py: a synthetic project read, malformed rows refused, the page kept fresh."""

import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "scripts"))

import ram_map  # noqa: E402

HEADER = "address,name,type,confidence,evidence\n"


def a_project(root: Path, rows: str) -> None:
    (root / "ghidra").mkdir()
    (root / "src" / "game").mkdir(parents=True)
    (root / "ghidra" / "symbols.csv").write_text(HEADER + rows, encoding="utf-8")
    (root / "src" / "game" / "a.c").write_text(
        "extern struct Pages gPages;                 /* the two pages */\n"
        "extern u16 *gColours;                       /* the colours, wrapped\n"
        "                                               onto a second line */\n"
        "extern u8 gTable[4];\n", encoding="utf-8")
    (root / "src" / "game" / "b.c").write_text("extern struct Other gPages;\n", encoding="utf-8")


class TestRamMap(unittest.TestCase):
    def test_a_synthetic_project_is_mapped(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            a_project(root, "0x03000010,gColours,data,candidate,x: the colours\n"
                            "0x03000000,gPages,data,corroborated,y: the pages\n"
                            "0x03006000,gTable,data,candidate,z: a table\n"
                            "0x08001000,Code_Run,thumb_func,candidate,not RAM\n"
                            "0x03006100,gLonely,data,candidate,w: only in the csv\n")
            found = ram_map.build(root)
            rows = {r["name"]: r for r in found["rows"]}
            self.assertEqual([r["name"] for r in found["rows"]], ["gPages", "gColours", "gTable", "gLonely"])
            self.assertEqual(rows["gPages"]["room"], 0x10)
            # the renderer's copy bounds the room of the last name before it
            self.assertEqual(rows["gColours"]["room"], ram_map.RENDERER[0] - 0x03000010)
            self.assertEqual(rows["gPages"]["types"], ["struct Other", "struct Pages"])
            self.assertEqual(rows["gPages"]["files"], 2)
            self.assertEqual(rows["gPages"]["comments"], ["the two pages"])
            self.assertEqual(rows["gColours"]["types"], ["u16 *"])
            self.assertEqual(rows["gColours"]["comments"], ["the colours, wrapped onto a second line"])
            self.assertEqual(rows["gTable"]["types"], ["u8[4]"])
            self.assertIsNone(rows["gLonely"]["room"])
            self.assertEqual(found["undeclared"], ["gLonely"])
            page = ram_map.render(found)
            self.assertIn("| `0x03000000` | `gPages` | 0x10 |", page)
            self.assertIn("Names no C file declares: 1 (`gLonely`).", page)

    def test_a_malformed_or_doubly_named_row_is_refused(self):
        for rows, message in (("3000000,gX,data,c,e\n", "not 0x and eight digits"),
                              ("0x03000000,9bad,data,c,e\n", "no usable name"),
                              ("0x03000000,gA,data,c,e\n0x03000000,gB,data,c,e\n", "both gA and gB")):
            with tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                a_project(root, rows)
                with self.assertRaisesRegex(ValueError, message):
                    ram_map.build(root)

    def test_a_structure_is_listed_by_its_offsets(self):
        text = ("struct Thing\n{\n"
                "    u8 laps:4;          /* +0x04E, bits 0-3 */\n"
                "    u8 unknown_04F;     /* +0x04F */\n"
                "    s32 best[2];        /* +0x050: the best,\n"
                "                           wrapped */\n"
                "    s32 silent;\n"
                "};\n")
        rows = ram_map.layout(text, "Thing")
        self.assertEqual([(r["offset"], r["bits"], r["name"], r["type"], r["comment"]) for r in rows],
                         [(0x4E, "bits 0-3", "laps", "u8", ""), (0x50, "", "best", "s32[2]", "the best, wrapped")])

    def test_a_structure_absent_or_out_of_order_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not declared"):
            ram_map.layout("struct Other\n{\n};\n", "Thing")
        with self.assertRaisesRegex(ValueError, "comes after"):
            ram_map.layout("struct Thing\n{\n    u8 a;   /* +0x08 */\n    u8 b;   /* +0x04 */\n};\n", "Thing")
        with self.assertRaisesRegex(ValueError, "no field says"):
            ram_map.layout("struct Thing\n{\n    u8 a;\n};\n", "Thing")

    def test_the_committed_page_is_fresh(self):
        page = (PROJECT / ram_map.PAGE).read_text(encoding="utf-8")
        fresh = (ram_map.render(ram_map.build(PROJECT)) + "\n"
                 + ram_map.render_layouts(ram_map.layouts(PROJECT)))
        self.assertEqual(page, fresh)


if __name__ == "__main__":
    unittest.main()
