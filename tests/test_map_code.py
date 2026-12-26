"""Stage 2 of the matching decompilation: the code map.

The seeding rules, the switch tables and the classification are tested on
made-up bytes; the map of the cartridge itself is tested when its report
is present, since it needs the ROM, Luvdis and devkitARM and takes minutes.
"""

from __future__ import annotations

import json
import struct
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import map_code  # noqa: E402
import rebuild_rom as rebuild  # noqa: E402
import symbols  # noqa: E402

BASE = map_code.ROM_BASE


def halves(*words: int) -> bytes:
    return struct.pack(f"<{len(words)}H", *words)


def words(*values: int) -> bytes:
    return struct.pack(f"<{len(values)}I", *values)


def a_switch(guarded: bool) -> bytes:
    """``cmp r0, #2; bhi; lsls; ldr r1, =table; adds; ldr r0, [r0]; mov pc, r0``.

    The table at 0x24 has three cases and a fourth word that also looks
    like a code address; the guard is what says it is not a case.
    """
    guard = 0x2802 if guarded else 0x46C0          # cmp r0, #2 or a nop
    code = halves(0, 0, 0, 0, 0, 0, 0, 0,          # 0x00..0x0F
                  guard, 0xD806, 0x0080, 0x4902, 0x1840, 0x6800, 0x4687, 0)
    pool = words(BASE + 0x24)                      # 0x20: the table's address
    table = words(BASE + 0x40, BASE + 0x44, BASE + 0x48, BASE + 0x4C)
    rom = bytearray(code + pool + table)
    return bytes(rom + bytes(0x100 - len(rom)))


class TestTheSeeds(unittest.TestCase):

    def test_returns_and_branches_away(self):
        for word in (0x4770, 0x4700, 0xBD10, 0x4687, 0xE7FE):
            self.assertTrue(map_code.is_return(word), hex(word))
        for word in (0x2000, 0xB510, 0xD0FE):
            self.assertFalse(map_code.is_return(word), hex(word))

    def test_a_prologue_after_a_literal_pool_is_an_island(self):
        rom = (halves(0xB510, 0x2000, 0xBC10, 0xBC01, 0x4700, 0x0000)   # push .. bx r0, pad
               + words(0x030065D0)                                      # the literal pool
               + halves(0xB500, *[0x2000] * 20, 0xB5F0, 0x4770))       # push; long body; push
        flags = bytes(len(rom))
        islands = map_code.prologue_islands(rom, flags, [(0, len(rom))])
        # the push 40 bytes after the last return is inside a body, not an island
        self.assertEqual(islands, {0x00, 0x10})

    def test_known_code_is_not_searched_for_islands(self):
        rom = halves(0xB510, 0x4770, 0xB500, 0x4770)
        flags = bytes([1]) * len(rom)
        self.assertEqual(map_code.prologue_islands(rom, flags, [(0, len(rom))]), set())

    def test_a_table_entry_that_is_not_thumb_is_refused(self):
        rom = words(BASE + 0x41, BASE + 0x40)
        self.assertEqual(map_code.table_entries(rom, 0, 1), [0x40])
        with self.assertRaises(ValueError):
            map_code.table_entries(rom, 0, 2)


def a_bl(site: int, target: int) -> bytes:
    """The two halfwords of a Thumb ``bl`` from ``site`` to ``target``."""
    offset = target - (site + 4)
    return halves(0xF000 | (offset >> 12 & 0x7FF), 0xF800 | (offset >> 1 & 0x7FF))


class TestCallsToCodeWithoutAPush(unittest.TestCase):

    def setUp(self):
        rom = bytearray(0x200)
        flags = bytearray(0x200)
        for site, target in ((0x04, 0x40), (0x08, 0xC0), (0x0C, 0x100)):
            rom[site:site + 4] = a_bl(site, target)
            flags[site] = 1
        rom[0x100:0x102] = halves(map_code.BX_PC)
        self.rom, self.flags = bytes(rom), bytes(flags)

    def test_a_jump_inside_its_own_function_is_a_long_branch_not_a_start(self):
        found = map_code.pushless_call_targets(self.rom, self.flags, [0x00, 0x80], [(0, 0x200)])
        self.assertEqual(found["long branch"], {0x40: [0x04]})
        self.assertEqual(found["leaf"], {0xC0: [0x08]})
        self.assertEqual(found["arm veneer"], {0x100: [0x0C]})

    def test_a_call_luvdis_did_not_decode_is_ignored(self):
        found = map_code.pushless_call_targets(self.rom, bytes(0x200), [0x00, 0x80], [(0, 0x200)])
        self.assertEqual(found, {"long branch": {}, "arm veneer": {}, "leaf": {}})

    def test_a_prologue_starts_at_the_sub_sp_before_its_push(self):
        rom = halves(0x4770, 0xB081, 0xB510, 0x2000)
        self.assertEqual(map_code.prologue_start(rom, 4, 0), 2)
        self.assertEqual(map_code.prologue_start(rom, 4, 4), 4)     # the run starts at the push
        self.assertEqual(map_code.prologue_start(halves(0x4770, 0x0000, 0xB510), 4, 0), 4)


class TestCarving(unittest.TestCase):

    def test_a_range_is_taken_out_of_the_spans(self):
        spans = [(0, 100), (200, 300)]
        self.assertEqual(map_code.carve(spans, 20, 40), [(0, 20), (40, 100), (200, 300)])
        self.assertEqual(map_code.carve(spans, 0, 100), [(200, 300)])
        self.assertEqual(map_code.carve(spans, 90, 210), [(0, 90), (210, 300)])
        self.assertEqual(map_code.carve(spans, 120, 150), spans)


class TestTheSwitchTables(unittest.TestCase):

    def flags(self):
        flags = bytearray(0x100)
        flags[0x1C] = 1                             # the mov pc, r0 is known code
        return bytes(flags)

    def test_the_guard_bounds_the_table(self):
        rom = a_switch(guarded=True)
        self.assertEqual(map_code.case_count(rom, 0x1C), 3)
        tables = map_code.switch_tables(rom, self.flags(), [(0, 0x100)])
        self.assertEqual(tables, [(0x24, 0x30)])
        self.assertEqual(map_code.switch_cases(rom, tables), {0x40, 0x44, 0x48})

    def test_without_a_guard_the_table_ends_at_its_first_non_address(self):
        rom = a_switch(guarded=False)
        self.assertIsNone(map_code.case_count(rom, 0x1C))
        self.assertEqual(map_code.switch_tables(rom, self.flags(), [(0, 0x100)]),
                         [(0x24, 0x34)])

    def test_a_jump_that_is_not_known_code_is_ignored(self):
        rom = a_switch(guarded=True)
        self.assertEqual(map_code.switch_tables(rom, bytes(0x100), [(0, 0x100)]), [])


class TestTheClassification(unittest.TestCase):

    def test_every_byte_gets_one_class(self):
        size = 1024
        rom = bytearray(i % 251 for i in range(512)) + bytes(512)
        exec_flags = bytes([1] * 4 + [0] * (size - 4))
        word_flags = bytes([0] * 4 + [1] * 4 + [0] * (size - 8))
        ranges = {"thumb": [(0, 400)], "arm": [(400, 440)]}
        label = map_code.classify(bytes(rom), exec_flags, word_flags, ranges,
                                  [(440, 480, "a store")])
        self.assertEqual(map_code.totals(label), {
            "thumb code": 4, "literal or table words": 4, "arm code": 40, "data": 40,
            "padding": 512, "unknown in thumb ranges": 392, "unknown elsewhere": 32})
        self.assertEqual(map_code.class_runs(label, "unknown in thumb ranges"), [(8, 400)])

    def test_an_alignment_halfword_before_a_literal_pool_is_padding(self):
        rom = bytearray(range(1, 17))
        rom[6:8] = b"\x00\x00"                    # after Thumb code, before the pool at 8
        rom[14:16] = b"\xc0\x46"                  # a nop that the bytes after it do not follow
        exec_flags = bytes([1] * 6 + [0] * 10)
        word_flags = bytes([0] * 8 + [1] * 4 + [0] * 4)
        label = map_code.classify(bytes(rom), exec_flags, word_flags, {"thumb": [(0, 16)], "arm": []}, [])
        self.assertEqual(map_code.CLASSES[label[6]], "padding")
        self.assertEqual(map_code.CLASSES[label[7]], "padding")
        self.assertEqual(map_code.CLASSES[label[14]], "unknown in thumb ranges")

    def test_a_halfword_of_other_bytes_stays_unknown(self):
        rom = bytearray(range(1, 17))
        exec_flags = bytes([1] * 6 + [0] * 10)
        word_flags = bytes([0] * 8 + [1] * 4 + [0] * 4)
        label = map_code.classify(bytes(rom), exec_flags, word_flags, {"thumb": [(0, 16)], "arm": []}, [])
        self.assertEqual(map_code.class_runs(label, "unknown in thumb ranges")[-1], (6, 8))

    def test_zeros_that_fill_data_out_to_a_word_are_padding(self):
        rom = bytearray(b"ab\x00\x00cdefg\x00\x00\x00hijk")  # a string, two zeros, a word
        data = [(0, 2, "strings"), (4, 9, "strings"), (12, 16, "strings")]
        label = map_code.classify(bytes(rom), bytes(16), bytes(16), {"thumb": [], "arm": []}, data)
        self.assertEqual([map_code.CLASSES[c] for c in label[2:4]], ["padding"] * 2)
        self.assertEqual([map_code.CLASSES[c] for c in label[9:12]], ["padding"] * 3)

    def test_untraced_bytes_a_linked_source_emits_are_code(self):
        # batch 551: a dead b after a literal pool, and a bx r3 aligned
        # before ARM code, inside the ranges of linked sources
        rom = bytearray(16)
        rom[4:6] = b"\x11\xe0"                  # b
        rom[8:10], rom[10:12] = b"\x18\x47", b"\x00\x00"   # bx r3, then .align
        unknown = map_code.CLASSES.index("unknown in thumb ranges")
        label = bytearray([map_code.CLASSES.index("literal or table words")]) * 16
        label[4:6] = bytes([unknown]) * 2
        label[8:12] = bytes([unknown]) * 4
        label[12:16] = bytes([map_code.CLASSES.index("arm code")]) * 4
        runs = map_code.label_source_code(bytes(rom), label, [(0, 16)])
        self.assertEqual(runs, [(4, 6), (8, 10)])
        names = [map_code.CLASSES[c] for c in label]
        self.assertEqual(names[4:6], ["thumb code"] * 2)
        self.assertEqual(names[8:12], ["thumb code"] * 2 + ["padding"] * 2)

    def test_untraced_bytes_outside_every_source_stay_unknown(self):
        unknown = map_code.CLASSES.index("unknown in thumb ranges")
        label = bytearray([map_code.CLASSES.index("thumb code")]) * 16
        label[4:6] = bytes([unknown]) * 2
        self.assertEqual(map_code.label_source_code(bytes(16), label, [(8, 16)]), [])
        self.assertEqual(map_code.class_runs(label, "unknown in thumb ranges"), [(4, 6)])

    def test_a_zero_that_aligns_arm_code_after_data_is_padding(self):
        # batch 549: the veneer after the title film starts on a word
        rom = bytearray(b"abc\x00" + bytes(4) + b"efg\x00" + bytes(4))
        data = [(0, 3, "strings"), (8, 11, "strings")]
        arm = [(4, 8)]
        label = map_code.classify(bytes(rom), bytes(16), bytes(16), {"thumb": [], "arm": arm}, data)
        self.assertEqual(map_code.CLASSES[label[3]], "padding")
        # after the last data the zero ends at no word where data or ARM starts
        self.assertEqual(map_code.class_runs(label, "unknown elsewhere"), [(11, 16)])

    def test_a_zero_before_arm_code_without_data_before_it_stays_unknown(self):
        rom = bytearray(b"\x00\x00\x00\x00" + bytes(4))
        label = map_code.classify(bytes(rom), bytes(8), bytes(8), {"thumb": [], "arm": [(4, 8)]},
                                  [(0, 3, "strings")])
        self.assertEqual(map_code.CLASSES[label[3]], "padding")
        label = map_code.classify(bytes(rom), bytes(8), bytes(8), {"thumb": [], "arm": [(4, 8)]}, [])
        self.assertEqual(map_code.class_runs(label, "unknown elsewhere"), [(0, 4)])

    def test_zeros_not_ending_at_a_word_or_a_byte_set_stay_unknown(self):
        rom = bytearray(b"abc\x00\x00fgh\x07\x00\x00\x00mnop")
        data = [(0, 3, "strings"), (5, 8, "strings"), (12, 16, "strings")]
        label = map_code.classify(bytes(rom), bytes(16), bytes(16), {"thumb": [], "arm": []}, data)
        self.assertEqual(sorted(map_code.class_runs(label, "unknown elsewhere")), [(3, 5), (8, 12)])

    def test_a_function_that_falls_through_is_suspect(self):
        self.assertTrue(map_code.ends_cleanly(halves(0x2000, 0x4770), 4))
        self.assertTrue(map_code.ends_cleanly(halves(0x2000, 0xBD10), 4))
        self.assertFalse(map_code.ends_cleanly(halves(0x4770, 0x2000), 4))
        self.assertFalse(map_code.ends_cleanly(b"", 0))


class TestCallsOutsideTheCartridge(unittest.TestCase):

    ASSEMBLY = "\tbl _07F45D20\n\tbl sub_08001000\n\tbl _08001234\n"

    def test_only_targets_outside_the_image_are_given(self):
        self.assertEqual(rebuild.outside_calls(self.ASSEMBLY), [0x07F45D20])
        self.assertEqual(rebuild.outside_calls("\tbl _08001234\n"), [])

    def test_each_outside_target_is_a_thumb_function_at_its_address(self):
        assembly = rebuild.outside_assembly([0x07F45D20])
        self.assertIn(".thumb_func\n_07F45D20:", assembly)
        script = rebuild.linker_script(rebuild.ROM_BASE, [0x07F45D20])
        self.assertIn(".outside_07F45D20 0x07F45D20 (NOLOAD)", script)
        self.assertIn(".text : { *(.text) }", script)


class TestTheFunctionsWrittenInC(unittest.TestCase):

    FILE = {"source": "src/a.c", "start": BASE + 0x100, "end": BASE + 0x140}

    def test_the_functions_of_a_matched_file_are_seeds(self):
        source = dict(self.FILE, functions=[BASE + 0x100, BASE + 0x12C])
        self.assertEqual(map_code.c_function_seeds([source]), {0x100, 0x12C})

    def test_a_file_without_functions_gives_none(self):
        self.assertEqual(map_code.c_function_seeds([dict(self.FILE, functions=[])]), set())

    def test_a_function_outside_its_file_is_refused(self):
        source = dict(self.FILE, functions=[BASE + 0x140])
        with self.assertRaises(ValueError):
            map_code.c_function_seeds([source])

    def test_an_arm_file_gives_no_thumb_seed(self):
        self.assertEqual(map_code.c_function_seeds([dict(self.FILE, arm=True)]), set())


class TestWhatNoSourceGives(unittest.TestCase):
    def test_the_gaps_that_are_not_zeros(self):
        rom = bytes([1, 1, 0, 0, 2, 2, 3, 3, 0, 0])
        rows = [{"start": 0x08000004, "end": 0x08000006}, {"start": 0x08000000, "end": 0x08000002}]
        self.assertEqual(map_code.left_to_listings(rom, rows), [[6, 10]])
        self.assertEqual(map_code.left_to_listings(rom, rows + [{"start": 0x08000006, "end": 0x08000008}]), [])
        self.assertEqual(map_code.left_to_listings(rom, []), [[0, 10]])


class TestTheCartridgeMap(unittest.TestCase):

    def test_the_map_covers_the_image_and_the_rebuild_holds(self):
        report_path = PROJECT_ROOT / "output" / "code_map.json"
        if not report_path.exists():
            self.skipTest("the code map has not been run here")
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertTrue(report["rebuild"]["identical"])
        self.assertTrue(report["stable"])
        self.assertEqual(sum(report["bytes"].values()), 8 * 1024 * 1024)
        self.assertEqual(report["suspect_boundaries"], 0)
        self.assertEqual(report["naming"]["names_not_at_a_start"], [])
        self.assertEqual(report["naming"]["names_on_switch_cases"], [])
        # the ARM and data declared in ghidra/ranges.csv are out of the Thumb ranges
        thumb = report["declared_ranges"]["thumb"]
        for row in symbols.read_ranges():
            lo, hi = row.start - map_code.ROM_BASE, row.end - map_code.ROM_BASE
            self.assertFalse(any(a < hi and lo < b for a, b in thumb), hex(row.start))
        # every bl target without a push is accounted for
        self.assertEqual(report["pushless_targets_left"], [])
        for branch in report["long_branches"]:
            self.assertLess(branch["function"], branch["target"])
        # the C files are linked into the image, and none was left out
        self.assertEqual(report["c_sources_left_out"], [])
        self.assertEqual(report["left_to_listings"], [])
        self.assertEqual(report["c_bytes"] + report["kept_bytes"] + report["packed_bytes"]
                         + report["data_bytes"],
                         sum(s["bytes"] for s in report["c_sources"]))
        # every Thumb function written in C is a function of the map (ARM ones are declared ranges)
        self.assertEqual(report["seeds"]["c source"],
                         report["c_functions"] - report["c_arm_functions"]
                         + report["kept_functions"] - report["kept_arm_functions"])
        self.assertGreater(report["c_functions"], 0)
        # the ARM block ends where libgcc's Thumb thunks begin
        arm = report["declared_ranges"]["arm"]
        self.assertIn(0x14E140, [hi for lo, hi in arm])
        # since NFSU2 batch 548 the last ARM range is the unused veneer after
        # the title film (model spec 8ey): bx pc and nop, then an ARM b,
        # declared whole like the renderer since Luvdis cannot read bx pc
        self.assertEqual(arm[-1], [0x745D20, 0x745D28])
        # batch 551: the last untraced Thumb bytes are the sources' own output
        self.assertEqual(report["untraced_source_code"],
                         [["0x08133B14", 2], ["0x08134084", 2], ["0x081414EC", 2]])
        self.assertEqual(report["bytes"]["unknown in thumb ranges"], 0)
        modules = report["modules"]
        self.assertEqual(modules[0]["start"], "0x08000000")
        self.assertEqual(modules[-1]["end"], "0x08800000")
        for before, after in zip(modules, modules[1:]):
            self.assertEqual(before["end"], after["start"])
        self.assertEqual(sum(sum(m["bytes"].values()) for m in modules), 8 * 1024 * 1024)

    def test_each_module_counts_its_own_functions(self):
        found = symbols.parse_modules("start,module,confidence,evidence\n"
                                      "0x08000000,low,candidate,x\n"
                                      "0x08000010,high,candidate,x\n")
        label = bytearray(map_code.CLASSES.index("thumb code") for _ in range(32))
        report = map_code.module_report(found, label, {0x08000000: 0, 0x08000014: 0,
                                                       0x08000018: 0}, {0x14: "High_Run"})
        self.assertEqual([(m["module"], m["functions"], m["named"]) for m in report],
                         [("low", 1, 0), ("high", 2, 1)])
        self.assertEqual(report[1]["bytes"]["thumb code"], 16)


if __name__ == "__main__":
    unittest.main()
