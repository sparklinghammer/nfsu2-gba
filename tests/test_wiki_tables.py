"""The wiki's tables read from the C sources (scripts/wiki_tables.py).

The parsers work on texts made up here, good and bad; then each block is drawn from the project's own sources, in
both languages, with the same number of rows.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "scripts"))

import wiki_tables  # noqa: E402

TABLE = """
const Routine sRoutines[] = {
    [STATE_ONE] = One_Open,
    [STATE_TWO] = (Routine)Two_Open,
};
"""


class Parsers(unittest.TestCase):
    def test_rows_lose_their_casts(self):
        self.assertEqual(wiki_tables.named_rows(TABLE, "sRoutines"),
                         {"STATE_ONE": "One_Open", "STATE_TWO": "Two_Open"})

    def test_a_body_keeps_its_inner_braces(self):
        self.assertEqual(wiki_tables.body("int sPairs[2][2] = {{1, 2}, {3, 4}};", "sPairs"), "{1, 2}, {3, 4}")

    def test_an_enumeration_counts_on_from_a_given_number(self):
        text = "enum Other { A, B };\nenum Kind { KIND_A, /* first */ KIND_B = 7, KIND_C };"
        self.assertEqual(wiki_tables.enumeration(text, "KIND_"), {"KIND_A": 0, "KIND_B": 7, "KIND_C": 8})

    def test_what_is_not_as_expected_is_refused(self):
        for call in (lambda: wiki_tables.body(TABLE, "sMissing"),
                     lambda: wiki_tables.body("int sOpen[] = {1, {2}", "sOpen"),
                     lambda: wiki_tables.named_rows("int sPlain[] = {1, 2};", "sPlain"),
                     lambda: wiki_tables.enumeration("enum { A, B };", "KIND_"),
                     lambda: wiki_tables.role({"KNOWN": ("su", "known")}, "NEW", "fr")):
            with self.assertRaises(wiki_tables.TableError):
                call()


class Blocks(unittest.TestCase):
    def test_every_block_has_the_same_rows_in_both_languages(self):
        for name in wiki_tables.BLOCKS:
            with self.subTest(block=name):
                french, english = (wiki_tables.render(PROJECT, lang, name) for lang in ("fr", "en"))
                self.assertGreater(french.count("<tr>"), 3)
                self.assertEqual(french.count("<tr>"), english.count("<tr>"))
                self.assertEqual(french.count("<td"), english.count("<td"))
                self.assertNotEqual(french, english)

    def test_the_tables_have_what_the_game_has(self):
        def rows(name: str) -> int:
            return wiki_tables.render(PROJECT, "en", name).count("<tr>") - 1

        self.assertEqual(rows("table-cars"), 18)
        self.assertEqual(rows("table-tracks"), 16)


if __name__ == "__main__":
    unittest.main()
