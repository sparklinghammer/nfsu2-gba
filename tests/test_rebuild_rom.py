"""Stage 1 of the matching decompilation: the rebuild and its comparison.

The comparison and the linker script are tested on made-up bytes; the
rebuild itself is tested when its report is present, since it needs the
ROM, Luvdis and devkitARM and takes minutes.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import rebuild_rom as rebuild  # noqa: E402


class TestTheComparison(unittest.TestCase):

    def test_the_first_difference(self):
        self.assertIsNone(rebuild.first_difference(b"abcd", b"abcd"))
        self.assertEqual(rebuild.first_difference(b"abcd", b"abXd"), 2)
        # a shorter or longer image differs where the shorter one ends
        self.assertEqual(rebuild.first_difference(b"abcd", b"ab"), 2)
        self.assertEqual(rebuild.first_difference(b"ab", b"abcd"), 2)

    def test_an_image_that_is_not_the_cartridge_is_not_identical(self):
        report = rebuild.compare(b"original", b"rebuilt!")
        self.assertFalse(report["identical"])
        self.assertEqual(report["first_difference"], 0)
        self.assertEqual(report["rebuilt_sha256"], hashlib.sha256(b"rebuilt!").hexdigest())

    def test_the_linker_script_places_the_text_at_the_cartridge(self):
        script = rebuild.linker_script()
        self.assertIn(". = 0x08000000;", script)
        self.assertIn(".text : { *(.text) }", script)

    def test_the_top_level_file_includes_the_modules_in_order(self):
        text = rebuild.top_level(["header", "main", "data_back"])
        self.assertEqual(text.splitlines()[1:], ['.include "macros.inc"', '.include "header.s"',
                                                 '.include "main.s"', '.include "data_back.s"'])

    def test_a_called_arm_routine_linked_nowhere_gets_its_address(self):
        arm = {"Render_DrawBox": 0x0814B150, "Render_FillWords": 0x0814D9F8, "Render_Sine": 0x0814D114}
        wanted = {"Render_DrawBox", "Render_FillWords", "gEntitiesAdded"}
        defined = {"Render_FillWords", "Render_Sine"}
        self.assertEqual(rebuild.arm_targets(wanted, defined, arm), {"Render_DrawBox": 0x0814B150})

    def test_no_arm_routine_is_given_when_none_is_wanted(self):
        self.assertEqual(rebuild.arm_targets(set(), set(), {"Render_DrawBox": 0x0814B150}), {})

    def test_a_unit_after_an_object_sets_thumb_before_its_modules(self):
        text = rebuild.unit_text(["data_front"], first=False, shared=["_08000806"])
        lines = text.splitlines()
        self.assertEqual(lines[0], ".thumb")
        self.assertLess(lines.index(".thumb"), lines.index('.include "data_front.s"'))
        self.assertIn(".global _08000806", lines)

    def test_the_first_unit_sets_no_mode(self):
        text = rebuild.unit_text(["header", "crt0"], first=True)
        self.assertNotIn(".thumb", text.splitlines())
        self.assertEqual(text, rebuild.top_level(["header", "crt0"]))

    def test_the_macros_can_be_included_twice(self):
        text = rebuild.guarded_macros(".macro m\n.endm")
        self.assertTrue(text.startswith(".ifndef NFSU2_LUVDIS_MACROS\n"))
        self.assertTrue(text.rstrip().endswith(".endif"))

    def test_outside_calls_are_found_in_every_module(self):
        with tempfile.TemporaryDirectory() as folder:
            top = Path(folder) / "rom.s"
            top.write_text(rebuild.top_level(["a", "b"]), encoding="ascii")
            (Path(folder) / "a.s").write_text("\tbl _08001000\n", encoding="ascii")
            (Path(folder) / "b.s").write_text("\tbl _07F45D20\n", encoding="ascii")
            self.assertEqual(rebuild.outside_calls(rebuild.assembly_text(top)), [0x07F45D20])

    def test_outside_calls_named_by_c_objects_are_found(self):
        names = {"sub_07F45D20", "sub_0812C26C", "gUnknown_03007F00", "__muldi3"}
        self.assertEqual(rebuild.outside_c_calls(names), [0x07F45D20])

    def test_names_inside_the_cartridge_or_malformed_are_not_outside(self):
        self.assertEqual(rebuild.outside_c_calls({"sub_08000000", "sub_09FFFFFE", "sub_7F45D20",
                                                  "sub_07f45d20", "Sub_07F45D20"}), [])

    def test_an_outside_target_gets_both_labels(self):
        text = rebuild.outside_assembly([0x07F45D20])
        self.assertIn(".section .outside_07F45D20", text)
        self.assertIn("_07F45D20:", text)
        self.assertIn("sub_07F45D20:", text)
        self.assertEqual(text.count(".thumb_func"), 2)

    MODULES = [("header", 0x08000000, 0x08000100), ("game", 0x08000100, 0x08000400),
               ("runtime", 0x08000400, 0x08000800)]

    def test_c_files_cut_their_module_and_set_the_link_order(self):
        sources = [{"start": 0x08000200, "end": 0x08000240, "stem": "b", "object": "b.o"},
                   {"start": 0x08000100, "end": 0x08000140, "stem": "a", "object": "a.o"},
                   {"start": 0x080003C0, "end": 0x08000400, "stem": "c", "object": "c.o"}]
        starts, units = rebuild.plan_units(self.MODULES, sources)
        self.assertEqual(starts, {0x08000000: "header", 0x08000100: "src_a",
                                  0x08000140: "game_2", 0x08000200: "src_b",
                                  0x08000240: "game_3", 0x080003C0: "src_c",
                                  0x08000400: "runtime"})
        self.assertEqual(units, [("asm", ["header"]), ("obj", "a.o"), ("asm", ["game_2"]),
                                 ("obj", "b.o"), ("asm", ["game_3"]), ("obj", "c.o"),
                                 ("asm", ["runtime"])])

    def test_without_c_files_there_is_one_unit(self):
        starts, units = rebuild.plan_units(self.MODULES, [])
        self.assertEqual(units, [("asm", ["header", "game", "runtime"])])

    def test_a_c_file_across_two_modules_is_refused(self):
        with self.assertRaises(ValueError):
            rebuild.plan_units(self.MODULES, [{"start": 0x080003F0, "end": 0x08000410,
                                               "stem": "x", "object": "x.o"}])

    def test_the_linker_script_orders_objects_and_places_globals(self):
        script = rebuild.linker_script(rebuild.ROM_BASE, [], ["F:/b/unit_0.o", "F:/b/a.o"],
                                       {"gContext": 0x030058AC})
        self.assertIn("gContext = 0x030058AC;", script)
        self.assertIn('.text : { "F:/b/unit_0.o"(.text) "F:/b/a.o"(.text) }', script)

    def test_an_object_bss_is_placed_at_its_address(self):
        script = rebuild.linker_script(rebuild.ROM_BASE, [], ["F:/b/unit_0.o", "F:/b/dp_bit.o"], {},
                                       [("F:/b/dp_bit.o", ".bss", 0x03000010),
                                        ("F:/b/divdi3.o", ".rodata", 0x0877B734)])
        self.assertIn('.placed_03000010 0x03000010 (NOLOAD) : { "F:/b/dp_bit.o"(.bss) "F:/b/dp_bit.o"(COMMON) }',
                      script)
        self.assertIn('.placed_0877B734 0x0877B734 (NOLOAD) : { "F:/b/divdi3.o"(.rodata) }', script)

    def test_the_overlap_check_is_lifted_only_for_read_only_data_inside_the_image(self):
        self.assertEqual(rebuild.overlap_option([("a.o", ".bss", 0x03000010)]), [])
        self.assertEqual(rebuild.overlap_option([("a.o", ".bss", 0x03000010), ("b.o", ".rodata", 0x0877B734)]),
                         ["--no-check-sections"])
        self.assertEqual(rebuild.overlap_option([]), [])
        self.assertNotIn(".bss", rebuild.linker_script(rebuild.ROM_BASE, [], ["F:/b/a.o"], {}))

    def test_the_linker_response_quotes_paths_with_forward_slashes(self):
        text = rebuild.linker_response(["F:\\My Files\\b\\unit_0.o", "F:/b/a.o"])
        self.assertEqual(text, '"F:/My Files/b/unit_0.o"\n"F:/b/a.o"\n')

    def test_generated_data_names_carry_their_address(self):
        names = {"gUnknown_087FFF00", "gContext", "_08118D60", "sub_0812B854"}
        self.assertEqual(rebuild.generated_data(names), {"gUnknown_087FFF00": 0x087FFF00})

    def test_a_missing_luvdis_tree_is_refused(self):
        with self.assertRaises(FileNotFoundError):
            rebuild._import_luvdis(PROJECT_ROOT / "no_such_luvdis")


class TestTheRebuild(unittest.TestCase):

    def test_the_rebuilt_image_is_the_cartridge(self):
        report_path = rebuild.BUILD / "rebuild_report.json"
        if not report_path.exists():
            self.skipTest("the rebuild has not been run here")
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertTrue(report["identical"])
        self.assertEqual(report["rebuilt_sha256"], rebuild.ROM_SHA256)


if __name__ == "__main__":
    unittest.main()
