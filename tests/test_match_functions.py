"""Stage 4 of the matching decompilation: placing and comparing compiled functions.

The object reading, the linker files and the comparison are tested on
made-up input; the compiled functions themselves are tested when the
report is present, since they need agbcc, devkitARM and the ROM.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import match_functions as match  # noqa: E402
import symbols  # noqa: E402

KNOWN = {s.name: s for s in symbols.parse_symbols(
    "address,name,type,confidence,evidence\n"
    "0x030058AC,gContext,data,candidate,x\n"
    "0x0810BC10,Race_TestStateEight,thumb_func,candidate,x\n"
    "0x0814D9F8,Render_FillWords,arm_func,candidate,x\n")}


class TestTheOptionsOfOneFile(unittest.TestCase):

    HEADER = "source,flags,evidence\n"

    def test_a_row_gives_the_file_its_options(self):
        found = match.parse_flags(self.HEADER + "src/a.c,-finline-functions -fno-builtin,why, in words\n")
        self.assertEqual(found, {"src/a.c": ["-finline-functions", "-fno-builtin"]})

    def test_an_optimisation_level_is_accepted_after_the_common_options(self):
        found = match.parse_flags(self.HEADER + "src/a.c,-O0,the link library is built without optimisation\n")
        self.assertEqual(found, {"src/a.c": ["-O0"]})

    def test_an_option_that_is_not_dash_f_or_a_level_is_refused(self):
        for flags in ("-O9", "-Os", "-O", "-mthumb", "finline", ""):
            with self.assertRaises(ValueError, msg=flags):
                match.parse_flags(self.HEADER + f"src/a.c,{flags},why\n")

    def test_an_arm_row_needs_a_level_and_keeps_its_own_options(self):
        found = match.parse_flags(self.HEADER + "src/a.c,-marm -O2 -fomit-frame-pointer,ARM code\n")
        self.assertEqual(found, {"src/a.c": ["-marm", "-O2", "-fomit-frame-pointer"]})
        with self.assertRaises(ValueError):
            match.parse_flags(self.HEADER + "src/a.c,-marm,ARM code without a level\n")

    def test_an_arm_row_may_ask_for_interworking(self):
        found = match.parse_flags(self.HEADER + "src/a.c,-marm -O2 -fomit-frame-pointer -mthumb-interwork,ARM\n")
        self.assertEqual(found, {"src/a.c": ["-marm", "-O2", "-fomit-frame-pointer", "-mthumb-interwork"]})

    def test_interworking_in_a_thumb_row_is_refused(self):
        with self.assertRaises(ValueError):
            match.parse_flags(self.HEADER + "src/a.c,-O2 -mthumb-interwork,Thumb has it already\n")

    def test_the_sky_interrupt_is_built_as_arm_without_the_thumb_options(self):
        flags = match.flags_for(PROJECT_ROOT / "src/game/sky_interrupt.c")
        self.assertEqual(flags, ["-marm", "-O2", "-fomit-frame-pointer"])
        self.assertTrue(match.is_arm(PROJECT_ROOT / "src/game/sky_interrupt.c"))
        self.assertFalse(match.is_arm(PROJECT_ROOT / "src/game/link_serial.c"))

    def test_a_file_listed_twice_or_without_evidence_is_refused(self):
        with self.assertRaises(ValueError):
            match.parse_flags(self.HEADER + "src/a.c,-fno-builtin,why\nsrc/a.c,-fno-builtin,why\n")
        with self.assertRaises(ValueError):
            match.parse_flags(self.HEADER + "src/a.c,-fno-builtin\n")
        with self.assertRaises(ValueError):
            match.parse_flags("src/a.c,-fno-builtin,why\n")

    def test_the_project_file_names_existing_sources(self):
        for source in match.read_flags():
            self.assertTrue((PROJECT_ROOT / source).is_file(), source)

    def test_an_old_agbcc_row_needs_a_level_and_keeps_its_own_options(self):
        found = match.parse_flags(self.HEADER + "src/a.c,old_agbcc -O2 -fno-builtin,agbcc's library\n")
        self.assertEqual(found, {"src/a.c": ["old_agbcc", "-O2", "-fno-builtin"]})
        for flags in ("old_agbcc", "old_agbcc -fno-builtin", "old_agbcc -marm -O2", "old-agbcc -O2"):
            with self.assertRaises(ValueError, msg=flags):
                match.parse_flags(self.HEADER + f"src/a.c,{flags},why\n")

    def test_sources_kept_in_assembly_are_found_beside_the_c(self):
        sources = [p.relative_to(PROJECT_ROOT).as_posix() for p in match.source_files()]
        self.assertIn("src/libgcc/divsi3.s", sources)
        self.assertIn("src/game/util.c", sources)
        self.assertEqual(sources, sorted(sources))

    def test_the_library_files_are_built_by_old_agbcc_without_the_game_options(self):
        self.assertEqual(match.flags_for(PROJECT_ROOT / "src/libgcc/dp_bit.c"), ["old_agbcc", "-O2"])
        self.assertEqual(match.flags_for(PROJECT_ROOT / "src/libc/memcpy.c"),
                         ["old_agbcc", "-O2", "-fno-builtin"])
        self.assertFalse(match.is_arm(PROJECT_ROOT / "src/libgcc/dp_bit.c"))


class TestTheSectionsOfOneFile(unittest.TestCase):

    HEADER = "source,section,address,evidence\n"

    def test_a_row_places_the_file_bss(self):
        found = match.parse_sections(self.HEADER + "src/a.c,.bss,0x03000010,the literal, in words\n")
        self.assertEqual(found, {"src/a.c": {".bss": 0x03000010}})

    def test_a_row_places_read_only_data_in_the_cartridge(self):
        found = match.parse_sections(self.HEADER + "src/a.c,.rodata,0x0877B734,a static const table\n"
                                                   "src/a.c,.bss,0x03000010,a static\n")
        self.assertEqual(found, {"src/a.c": {".rodata": 0x0877B734, ".bss": 0x03000010}})
        script, _labels = match.link_files([], KNOWN, 0x0814E17C, found["src/a.c"])
        self.assertIn(".rodata 0x0877B734 (NOLOAD) : { *(.rodata) }", script)

    def test_malformed_rows_are_refused(self):
        for row in ("src/a.c,.data,0x03000010,why",          # .data is not placed
                    "src/a.c,.rodata,0x03000010,why",        # read-only data lives in the cartridge
                    "src/a.c,.bss,0x08000010,why",           # not work RAM
                    "src/a.c,.bss,0x3000010,why",            # not eight digits
                    "src/a.c,.bss,0x03000010,",              # no evidence
                    "src/a.c,.bss,0x03000010,why\nsrc/a.c,.bss,0x03000020,why"):
            with self.assertRaises(ValueError, msg=row):
                match.parse_sections(self.HEADER + row + "\n")
        with self.assertRaises(ValueError):
            match.parse_sections("src/a.c,.bss,0x03000010,why\n")

    def test_the_project_file_names_existing_sources(self):
        found = match.read_sections()
        self.assertEqual(found["src/libgcc/dp_bit.c"], {".bss": 0x03000010})
        for source in found:
            self.assertTrue((PROJECT_ROOT / source).is_file(), source)

    def test_writable_data_must_be_placed(self):
        listing = ("Idx Name          Size      VMA       LMA       File off  Algn\n"
                   "  0 .text         00000d9c  00000000  00000000  00000034  2**2\n"
                   "  1 .data         00000000  00000000  00000000  00000dd0  2**0\n"
                   "  2 .bss          00000014  00000000  00000000  00000dd0  2**2\n"
                   "  3 .rodata       00000030  00000000  00000000  00000dd0  2**2\n")
        sizes = match.parse_section_sizes(listing)
        self.assertEqual(sizes, {".text": 0xD9C, ".data": 0, ".bss": 0x14, ".rodata": 0x30})
        self.assertEqual(match.unplaced_data(sizes, {}), [".bss"])
        self.assertEqual(match.unplaced_data(sizes, {".bss": 0x03000010}), [])


class TestReadingTheObject(unittest.TestCase):

    def test_functions_and_undefined_names_are_read(self):
        listing = ("         U gContext\n"
                   "00000000 00000028 T Profile_ClearNibbles\n"
                   "00000028 00000004 t local_helper\n"
                   "         U sub_0812C26C\n")
        defined, undefined = match.parse_nm(listing)
        self.assertEqual(defined, {"Profile_ClearNibbles": (0, 0x28), "local_helper": (0x28, 4)})
        self.assertEqual(undefined, ["gContext", "sub_0812C26C"])


class TestPlacing(unittest.TestCase):

    def test_named_and_generated_symbols_have_addresses(self):
        self.assertEqual(match.address_of("gContext", KNOWN), (0x030058AC, "data"))
        self.assertEqual(match.address_of("sub_0812C26C", KNOWN), (0x0812C26C, "thumb_func"))
        self.assertEqual(match.address_of("gUnknown_03007F00", KNOWN), (0x03007F00, "data"))

    def test_a_symbol_named_nowhere_is_refused(self):
        with self.assertRaises(ValueError):
            match.address_of("Race_DoSomething", KNOWN)

    def test_data_is_absolute_and_functions_are_thumb_labels(self):
        script, labels = match.link_files(["gContext", "Race_TestStateEight"], KNOWN, 0x0812C230)
        self.assertIn("gContext = 0x030058AC;", script)
        self.assertIn(".text 0x0812C230 : { *(.text) }", script)
        self.assertIn(".callee_Race_TestStateEight 0x0810BC10 (NOLOAD)", script)
        self.assertIn("\t.thumb_func\nRace_TestStateEight:", labels)
        self.assertNotIn("gContext:", labels)

    def test_an_arm_callee_gets_an_arm_label(self):
        script, labels = match.link_files(["Render_FillWords", "Race_TestStateEight"], KNOWN, 0x0814D4D4)
        self.assertIn(".callee_Render_FillWords 0x0814D9F8 (NOLOAD)", script)
        arm = labels[labels.index(".callee_Render_FillWords"):]
        self.assertIn("\t.arm\n", arm.split("Render_FillWords:")[0])
        self.assertNotIn(".thumb_func\nRender_FillWords:", labels)
        self.assertIn("\t.thumb_func\nRace_TestStateEight:", labels)

    def test_a_generated_callee_stays_thumb(self):
        _script, labels = match.link_files(["sub_0812C26C"], KNOWN, 0x0812C230)
        self.assertIn("\t.thumb\n\t.global sub_0812C26C\n\t.thumb_func\nsub_0812C26C:", labels)

    def test_a_placed_bss_goes_to_its_address_without_bytes(self):
        script, _labels = match.link_files([], KNOWN, 0x0814E91C, {".bss": 0x03000010})
        self.assertIn(".bss 0x03000010 (NOLOAD) : { *(.bss) *(COMMON) }", script)
        script, _labels = match.link_files([], KNOWN, 0x0814E91C)
        self.assertNotIn(".bss", script)


class TestAFileAsARange(unittest.TestCase):

    def test_contiguous_functions_give_one_base(self):
        defined = {"sub_08000100": (0, 0x20), "sub_08000120": (0x20, 0x10)}
        self.assertEqual(match.object_base(defined, KNOWN), 0x08000100)

    def test_functions_with_a_gap_between_them_are_refused(self):
        defined = {"sub_08000100": (0, 0x20), "sub_08000140": (0x20, 0x10)}
        with self.assertRaises(ValueError):
            match.object_base(defined, KNOWN)

    def test_static_functions_follow_the_others_and_need_no_name(self):
        listing = ("00000000 00000148 T __pack_d\n"
                   "00000220 0000026c t _fpadd_parts\n"
                   "00000000 t .gcc2_compiled.\n")
        self.assertEqual(match.parse_locals(listing), {"_fpadd_parts"})
        defined = {"sub_08000100": (0, 0x20), "_fpadd_parts": (0x20, 0x10)}
        self.assertEqual(match.object_base(defined, KNOWN, {"_fpadd_parts"}), 0x08000100)
        with self.assertRaises(ValueError):            # unnamed and not known to be static
            match.object_base(defined, KNOWN)
        with self.assertRaises(ValueError):            # nothing global to place the object by
            match.object_base({"_fpadd_parts": (0, 0x10)}, KNOWN, {"_fpadd_parts"})

    def test_each_function_lands_at_the_base_plus_its_offset(self):
        defined = {"sub_08000120": (0x20, 0x10), "sub_08000100": (0, 0x20)}
        self.assertEqual(match.function_starts(defined, 0x08000100), [0x08000100, 0x08000120])


class TestAFunctionKeptInAssembly(unittest.TestCase):

    def test_its_folder_tells_it_from_the_authors_assembly(self):
        self.assertTrue(match.is_kept(match.SOURCES / "game" / "asm" / "a.s"))
        self.assertFalse(match.is_kept(match.SOURCES / "game" / "sound_arm.s"))

    def test_arm_is_told_by_the_type_its_names_have(self):
        known = {"A": symbols.Symbol(0x08000100, "A", "arm_func", "candidate", "x"),
                 "B": symbols.Symbol(0x08000200, "B", "thumb_func", "candidate", "x")}
        self.assertTrue(match.is_arm_assembly(Path("a.s"), {"A": (0, 4)}, known))
        self.assertFalse(match.is_arm_assembly(Path("a.s"), {"A": (0, 4), "B": (4, 4)}, known))
        self.assertFalse(match.is_arm_assembly(Path("a.c"), {"A": (0, 4)}, known))
        self.assertFalse(match.is_arm_assembly(Path("a.s"), {"C": (0, 4)}, known))      # no such name


class TestTheConstantsOfACodeFile(unittest.TestCase):
    def test_only_the_constants_are_kept(self):
        listing = ("\t.code 16\n\t.globl\tsTag\n\t.section .rodata\n\t.align\t2, 0\nsTag:\n\t.ascii\t\"A\\000\"\n"
                   "\t.size\t sTag,2\n.text\n\t.thumb_func\nF:\n\tbx\tlr\n\t.section .rodata\n"
                   "\t.align\t2, 0\n.LC0:\n\t.word\tgA\n.text\n\t.word\tgB\n")
        self.assertEqual(match.constants_of(listing),
                         "\t.text\n\t.align\t2, 0\nsTag:\n\t.ascii\t\"A\\000\"\n"
                         "\t.align\t2, 0\n.LC0:\n\t.word\tgA\n\t.align\t2, 0\n")

    def test_a_file_without_any(self):
        self.assertEqual(match.constants_of(".text\nF:\n\tbx\tlr\n"), "\t.text\n\t.align\t2, 0\n")


class TestTheTablesInC(unittest.TestCase):
    def test_the_constants_go_to_text(self):
        listing = "\t.globl\tsA\n\t.section .rodata\n\t.align\t2, 0\nsA:\n\t.word\t0x1\n"
        self.assertEqual(match.data_assembly(listing, "a.c"), listing.replace(".section .rodata", ".text"))

    def test_a_function_or_a_variable_is_refused(self):
        for listing, why in (("\t.thumb_func\nF:\n", "not functions"),
                             ("\t.data\nsA:\n\t.word\t0x1\n", "must be const"),
                             ("\t.comm\tsA,4\n", "must be const")):
            with self.assertRaisesRegex(ValueError, why):
                match.data_assembly(listing, "a.c")

    def test_only_the_data_folder_holds_tables(self):
        self.assertTrue(match.is_data(match.DATA / "sound_steps.c"))
        self.assertFalse(match.is_data(match.SOURCES / "game" / "sound_step.c"))


class TestComparing(unittest.TestCase):

    def test_identical_and_different_bytes(self):
        rom = bytes(0x20) + b"\x70\x47\x00\x00"
        same = match.compare_function("F_Run", 0x08000020, b"\x70\x47\x00\x00", rom)
        self.assertTrue(same["identical"])
        other = match.compare_function("F_Run", 0x08000020, b"\x70\x47\x01\x00", rom)
        self.assertFalse(other["identical"])
        self.assertEqual(other["first_difference"], "0x08000022")


class TestTheMatchedFunctions(unittest.TestCase):

    def test_every_function_in_src_is_identical(self):
        report_path = PROJECT_ROOT / "output" / "matches.json"
        if not report_path.exists():
            self.skipTest("match_functions.py has not been run here")
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(report["matched"], 3)
        self.assertTrue(all(f.get("identical") for f in report["functions"]))
        self.assertTrue(all(f["identical"] for f in report["files"]))
        self.assertIn("-fprologue-bugfix", report["compiler"])


if __name__ == "__main__":
    unittest.main()
