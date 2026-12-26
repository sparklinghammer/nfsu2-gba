"""Stage 3 of the matching decompilation: the names file and how it reaches Luvdis."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import map_code  # noqa: E402
import symbols  # noqa: E402

HEADER = "address,name,type,confidence,evidence\n"


def a_file(*rows: str) -> str:
    return HEADER + "".join(row + "\n" for row in rows)


GOOD = a_file(
    "0x08109D80,Credits_Run,thumb_func,confirmed-within-scope,EXP-0038",
    "0x08141300,Div,thumb_func,confirmed-within-scope,swi 0x06",
    "0x0814E5B0,__divsi3,thumb_func,candidate,libgcc shape",
    "0x030057B0,gLanguage,data,candidate,the language byte",
)


class TestTheNamesFile(unittest.TestCase):

    def test_a_good_file_is_read_with_its_modules(self):
        names = symbols.parse_symbols(GOOD)
        self.assertEqual([s.name for s in names], ["Credits_Run", "Div", "__divsi3", "gLanguage"])
        self.assertEqual(symbols.modules(names), {"Credits": 1, "Library": 2})
        self.assertEqual(symbols.function_names(names),
                         {0x109D80: "Credits_Run", 0x141300: "Div", 0x14E5B0: "__divsi3"})

    def test_the_rules_of_the_contract_are_enforced(self):
        refused = {
            "a Thumb bit": "0x08109D81,Credits_Run,thumb_func,candidate,x",
            "lower-case hex": "0x08109d80,Credits_Run,thumb_func,candidate,x",
            "a short address": "0x8109D80,Credits_Run,thumb_func,candidate,x",
            "outside the cartridge": "0x03000400,Render_Draw,thumb_func,candidate,x",
            "no module": "0x08109D80,CreditsRun,thumb_func,candidate,x",
            "a generated name": "0x08109D80,sub_08109D80,thumb_func,candidate,x",
            "a case label": "0x08109D80,case_08109D80,thumb_func,candidate,x",
            "a bad global": "0x030057B0,language,data,candidate,x",
            "an unknown type": "0x08109D80,Credits_Run,c_func,candidate,x",
            "a word outside the contract": "0x08109D80,Credits_Run,thumb_func,probable,x",
            "confirmed without evidence": "0x08109D80,Credits_Run,thumb_func,confirmed-within-scope,",
        }
        for why, row in refused.items():
            with self.subTest(why), self.assertRaises(ValueError):
                symbols.parse_symbols(a_file(row))

    def test_a_wrong_header_or_a_repeat_is_refused(self):
        with self.assertRaises(ValueError):
            symbols.parse_symbols("address,name,type\n")
        with self.assertRaises(ValueError):
            symbols.parse_symbols(a_file("0x08109D80,Credits_Run,thumb_func,candidate,x",
                                         "0x08109D80,Credits_Open,thumb_func,candidate,x"))
        with self.assertRaises(ValueError):
            symbols.parse_symbols(a_file("0x08109D80,Credits_Run,thumb_func,candidate,x",
                                         "0x08109F98,Credits_Run,thumb_func,candidate,x"))

    def test_the_project_file_is_valid(self):
        names = symbols.read_symbols()
        self.assertGreater(len(names), 0)


MODULES = ("start,module,confidence,evidence\n"
           "0x08000000,header,confirmed-within-scope,the header\n"
           "0x080FBE74,main,candidate,a clean cut\n"
           "0x08150138,data_back,corroborated,the stores\n")


class TestTheModulesFile(unittest.TestCase):

    def test_a_good_file_gives_ranges_in_order(self):
        found = symbols.parse_modules(MODULES)
        self.assertEqual([m.name for m in found], ["header", "main", "data_back"])
        self.assertEqual(symbols.module_ranges(found, 0x08800000),
                         [("header", 0x08000000, 0x080FBE74),
                          ("main", 0x080FBE74, 0x08150138),
                          ("data_back", 0x08150138, 0x08800000)])

    def test_a_bad_modules_file_is_refused(self):
        lines = MODULES.splitlines()
        refused = {
            "not from the start": "\n".join([lines[0]] + lines[2:]),
            "out of order": "\n".join([lines[0], lines[1], lines[3], lines[2]]),
            "a name twice": "\n".join(lines + ["0x08160000,main,candidate,again"]),
            "a reserved name": "\n".join(lines + ["0x08160000,rom,candidate,x"]),
            "an upper-case name": "\n".join(lines + ["0x08160000,Engine,candidate,x"]),
            "no evidence": "\n".join(lines + ["0x08160000,engine,candidate,"]),
            "a bad header": "start,module\n0x08000000,header",
        }
        for why, text in refused.items():
            with self.subTest(why), self.assertRaises(ValueError):
                symbols.parse_modules(text)

    def test_the_project_file_is_valid(self):
        found = symbols.read_modules()
        self.assertEqual(found[0].name, "header")


RANGES = ("start,end,kind,confidence,evidence\n"
          "0x08141324,0x08141354,arm,corroborated,a routine behind a veneer\n"
          "0x08141414,0x08141428,data,candidate,five words\n")


class TestTheDeclaredRanges(unittest.TestCase):

    def test_a_good_file_is_read_in_order(self):
        found = symbols.parse_ranges(RANGES)
        self.assertEqual([(r.start, r.end, r.kind) for r in found],
                         [(0x08141324, 0x08141354, "arm"), (0x08141414, 0x08141428, "data")])

    def test_a_bad_ranges_file_is_refused(self):
        head = RANGES.splitlines()[0]
        refused = {
            "empty": "0x08141324,0x08141324,arm,candidate,x",
            "an unknown kind": "0x08141324,0x08141354,thumb,candidate,x",
            "ARM off a word": "0x08141326,0x08141354,arm,candidate,x",
            "outside the cartridge": "0x03000400,0x03000500,arm,candidate,x",
            "no evidence": "0x08141324,0x08141354,arm,candidate,",
            "lower-case hex": "0x0814132c,0x08141354,arm,candidate,x",
        }
        for why, row in refused.items():
            with self.subTest(why), self.assertRaises(ValueError):
                symbols.parse_ranges(head + "\n" + row + "\n")
        with self.assertRaises(ValueError):                      # overlapping
            symbols.parse_ranges(RANGES + "0x08141420,0x08141430,data,candidate,x\n")
        with self.assertRaises(ValueError):
            symbols.parse_ranges("start,end\n")

    def test_the_project_file_is_valid(self):
        self.assertGreater(len(symbols.read_ranges()), 0)


class TestTheLuvdisList(unittest.TestCase):

    def test_names_and_case_labels_reach_the_list(self):
        seeds = {"call target": {0x100, 0x200}, "switch case": {0x300}}
        labels = map_code.labels_for(seeds, {0x200: "Credits_Run"})
        self.assertEqual(labels, {0x300: "case_08000300", 0x200: "Credits_Run"})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "functions.cfg"
            self.assertEqual(map_code.write_luvdis_config(seeds, path, labels), 3)
            lines = path.read_text(encoding="ascii").splitlines()[1:]
        self.assertEqual(lines, ["thumb_func 0x08000100",
                                 "thumb_func 0x08000200 Credits_Run",
                                 "thumb_func 0x08000300 case_08000300"])

    def test_a_name_off_every_start_is_reported(self):
        names = {0x200: "Credits_Run", 0x400: "Credits_Open"}
        report = map_code.naming_report([], names, {"switch case": {0x200}},
                                        {0x08000200: ("Credits_Run", None)})
        self.assertEqual(report["names_not_at_a_start"], ["0x08000400"])
        self.assertEqual(report["names_on_switch_cases"], ["0x08000200"])


if __name__ == "__main__":
    unittest.main()
