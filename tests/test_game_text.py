"""game_text.py and build_modified.py on texts made here, with no cartridge."""

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_modified as modified  # noqa: E402
import game_text as text  # noqa: E402
import match_functions as match  # noqa: E402

NAMES = ["TEXT_A", "TEXT_B"]


def some_texts() -> dict:
    return {"languages": {language: {"TEXT_A": "ONE\nTWO", "TEXT_B": ' "\xc9" \\ '}
                          for language in text.LANGUAGES},
            "credits": {language: [["1Head", "0Name"], ["x0Legal"]] for language in text.CREDITS},
            "names": {group: [f"N{k}" for k in range(count)] for group, (_at, count) in text.NAMES.items()}}


class TestTheFiles(unittest.TestCase):
    def test_the_texts_come_back_the_same(self):
        texts = some_texts()
        self.assertEqual(text.texts_of(text.files_of(texts), NAMES), texts)

    def test_a_language_file_is_refused_when_malformed(self):
        for content, why in (("TEXT_A = x\n", "1 texts missing, the first TEXT_B"),
                             ("TEXT_A = x\nTEXT_A = y\n", "TEXT_A twice"),
                             ("TEXT_C = x\n", "known name"), ("nothing\n", "known name"),
                             ("TEXT_A = \u0416\n", "has no character"),
                             ("TEXT_A = a\\tb\n", "backslash")):
            with self.assertRaisesRegex(ValueError, why):
                text.parse_language(content, NAMES, "a.txt")

    def test_the_credits_are_refused_when_malformed(self):
        self.assertEqual(text.parse_credits("1A\n\n\n0B\n0C\n", "c.txt"), [["1A"], ["0B", "0C"]])
        for content, why in (("Name\n", "style"), ("", "0 pages"), ("0A\n\n" * 64, "64 pages")):
            with self.assertRaisesRegex(ValueError, why):
                text.parse_credits(content, "c.txt")

    def test_the_names_must_fill_their_groups(self):
        for content, why in (("A\n", "before its group"), ("[nobody]\nA\n", "no group"),
                             ("[opponents]\nA\n", "opponents has 1 names, not 12")):
            with self.assertRaisesRegex(ValueError, why):
                text.parse_names(content, "n.txt")

    def test_a_missing_file_is_named(self):
        files = text.files_of(some_texts())
        del files["german.txt"]
        with self.assertRaisesRegex(ValueError, "german.txt is missing"):
            text.texts_of(files, NAMES)


class TestTheCartridgeAndTheLists(unittest.TestCase):
    def test_a_table_is_read_and_a_wrong_address_refused(self):
        rom = struct.pack("<2I", text.ROM_BASE + 8, text.ROM_BASE + 11) + b"AB\0\xc9\0"
        self.assertEqual(text.read_table(rom, 0, 2), ["AB", "\xc9"])
        with self.assertRaisesRegex(ValueError, "past the cartridge"):
            text.read_table(rom, 8, 2)
        with self.assertRaisesRegex(ValueError, "outside the cartridge"):
            text.read_string(rom, 0x02000000)
        with self.assertRaisesRegex(ValueError, "no end"):
            text.read_string(b"AB", text.ROM_BASE)

    def test_a_string_is_written_for_the_compiler(self):
        self.assertEqual(text.literal('A"\\\n\xc91?'), '"A\\"\\\\\\n\\3111\\077"')

    def test_the_names_are_the_header_s(self):
        self.assertEqual(text.text_names("enum\n{\n TEXT_A, /* 0 */\n TEXT_B,\n TEXT_COUNT\n};"), NAMES)
        for header, why in (("", "no enumeration"), ("enum { TEXT_A = 3, TEXT_COUNT };", "plain list"),
                            ("enum { TEXT_A };", "TEXT_COUNT")):
            with self.assertRaisesRegex(ValueError, why):
                text.text_names(header)
        self.assertEqual(len(text.text_names(text.TEXT_IDS.read_text(encoding="utf-8"))), 861)

    def test_a_page_is_counted(self):
        lists = text.includes_of(some_texts())
        self.assertEqual(lists["credits_french_pages.inc"], "2,\n1,\n")
        self.assertIn('[TEXT_A] = "ONE\\nTWO",\n', lists["german.inc"])


class TestTheTablesAndTheirStrings(unittest.TestCase):
    LISTING = ("\t.globl\tsA\n.data\n\t.align\t2, 0\n\t.type\t sA,object\nsA:\n\t.word\t.LC0\n"
               "\t.section .rodata\n\t.align\t2, 0\n.LC0:\n\t.ascii\t\"X\\000\"\n\t.size\t sA,4\n")

    def test_they_are_cut_apart(self):
        self.assertTrue(match.holds_texts(self.LISTING))
        tables, strings = match.split_texts(self.LISTING, "t")
        self.assertIn("\t.word\t_text_t_0\n", tables)
        self.assertIn("\t.size\t sA,4\n", tables)
        self.assertIn("\t.globl\t_text_t_0\n_text_t_0:\n\t.ascii", strings)
        self.assertNotIn("sA", strings)

    def test_a_const_table_or_a_function_is_refused(self):
        for listing, why in ((self.LISTING.replace(".data", "\t.section .rodata"), "must not be const"),
                             (self.LISTING + "\t.thumb_func\n", "not functions"),
                             (self.LISTING + "\t.comm\tsB,4\n", "must have its contents")):
            with self.assertRaisesRegex(ValueError, why):
                match.split_texts(listing, "t")


class TestAModifiedCartridge(unittest.TestCase):
    def test_a_piece_is_filled_and_a_long_one_refused(self):
        self.assertEqual(modified.filled(b"AB", 4, "it"), b"AB\0\0")
        with self.assertRaisesRegex(ValueError, "it: 1 bytes too many for its 4"):
            modified.filled(b"ABCDE", 4, "it")

    def test_the_characters_the_fonts_lack_are_told(self):
        glyphs = bytearray(range(224)) + bytes([255]) * 32
        widths = bytearray([5]) * 224
        widths[ord("T")] = 0
        self.assertEqual(modified.undrawable(some_texts(), bytes(glyphs), bytes(widths)), ["T"])
        with self.assertRaisesRegex(ValueError, "not 256 and 224"):
            modified.undrawable(some_texts(), b"", b"")

    def test_the_changes_are_told_by_runs(self):
        before = bytes(9000)
        after = bytearray(before)
        after[4095] = after[4100] = after[8000] = 1
        self.assertEqual(modified.changed_runs(before, bytes(after)), [(4095, 4101), (8000, 8001)])

    def test_it_wants_an_identical_build_first(self):
        with self.assertRaisesRegex(ValueError, "not identical"):
            modified.data_sources({"rebuild": {"identical": False}, "c_sources": []})


if __name__ == "__main__":
    unittest.main()
