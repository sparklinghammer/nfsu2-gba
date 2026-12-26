"""Tests for the front end's data model: text banks, screens, race schema.

The ROM-dependent tests skip themselves when the cartridge is not present, so
the suite stays runnable on a checkout without ROMs. What they assert is the
[text and events spec](../specs/NFSU2_TEXT_AND_EVENTS.md): the five string
banks, the resolver's arms, the eighteen-field schema and the instructions
that name each of its fields, the three option families that read correctly
and the two that do not, and the bounded negative of section 7.
"""

from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import decode_front_end as fe  # noqa: E402
import extract_strings  # noqa: E402

ROM_PATH = (PROJECT_ROOT / "baserom.gba")


def rom_available() -> bool:
    return ROM_PATH.is_file()


class TestRecordedShape(unittest.TestCase):
    """What the module says, before any ROM is opened."""

    def test_the_schema_is_eighteen_records_of_twenty_eight(self):
        self.assertEqual(fe.SCHEMA_FIELDS, 18)
        self.assertEqual(fe.SCHEMA_STRIDE, 28)
        self.assertEqual(len(fe.FIELD_NAMES), fe.SCHEMA_FIELDS)
        self.assertEqual(fe.NAME_BYTES + 12, fe.SCHEMA_STRIDE)

    def test_the_named_offsets_are_inside_the_record(self):
        for offset in (fe.FIELD_MIN, fe.FIELD_MAX, fe.FIELD_HAS_WORDS,
                       fe.FIELD_LABEL_BASE, fe.FIELD_EDITABLE):
            self.assertGreaterEqual(offset, fe.NAME_BYTES)
            self.assertLess(offset, fe.SCHEMA_STRIDE)

    def test_the_five_banks_are_one_contiguous_run(self):
        order = fe.banks_in_address_order()
        self.assertEqual(len(order), 1 + len(fe.LANGUAGE_BANKS))
        steps = {b - a for (a, _), (b, _) in zip(order, order[1:])}
        self.assertEqual(steps, {fe.BANK_ENTRIES * 4})

    def test_the_fallback_follows_the_last_bank(self):
        last = max(fe.LANGUAGE_BANKS.values()) + fe.BANK_ENTRIES * 4
        self.assertEqual(last, fe.FALLBACK)

    def test_the_languages_are_not_in_address_order(self):
        by_address = sorted(fe.LANGUAGE_BANKS.items(), key=lambda kv: kv[1])
        self.assertEqual([n for n, _ in by_address], [0, 1, 3, 2])

    def test_the_key_bits_are_the_hardware_ones(self):
        self.assertEqual(fe.KEY_BITS,
                         {"right": 0x10, "left": 0x20, "up": 0x40,
                          "down": 0x80})

    def test_the_string_dumper_names_the_same_four_languages(self):
        self.assertEqual(set(extract_strings.LANGUAGE_NAMES),
                         set(fe.LANGUAGE_NAMES))
        self.assertEqual(extract_strings.LANGUAGE_NAMES, fe.LANGUAGE_NAMES)
        self.assertEqual(extract_strings.LANGUAGE_ORDER, (0, 1, 3, 2))


@unittest.skipUnless(rom_available(), "ROM not present")
class TestTheCitedInstructions(unittest.TestCase):
    """Every field name rests on an instruction that is still there."""

    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()

    def test_each_citation_still_holds_its_halfword(self):
        for at, (halfword, said) in fe.CITED.items():
            here = struct.unpack_from("<H", self.rom, at)[0]
            self.assertEqual(here, halfword, f"{at:#08x}: {said}")

    def test_the_drawer_tells_a_pointer_from_an_id_at_ffff(self):
        at, value = fe.POINTER_OR_ID
        self.assertEqual(struct.unpack_from("<I", self.rom, at)[0], value)

    def test_the_stride_is_the_cartridge_s_own_arithmetic(self):
        # lsls r0, r1, #3 / subs r0, r0, r1 / lsls r0, r0, #2 is times 28
        self.assertEqual(((1 << 3) - 1) << 2, fe.SCHEMA_STRIDE)
        for at in (0x12412E, 0x124130, 0x124132):
            self.assertIn(at, fe.CITED)

    def test_two_independent_bounds_say_eighteen(self):
        cursor = struct.unpack_from("<H", self.rom, 0x1240D6)[0]
        snapshot = struct.unpack_from("<H", self.rom, 0x127554)[0]
        self.assertEqual(cursor & 0xFF, fe.SCHEMA_FIELDS - 1)
        self.assertEqual(snapshot & 0xFF, fe.SCHEMA_FIELDS - 1)
        self.assertNotEqual(cursor, snapshot)


@unittest.skipUnless(rom_available(), "ROM not present")
class TestTheStringBanks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()

    def test_the_fallback_is_the_authors_placeholder(self):
        self.assertEqual(fe.text(self.rom, fe.FALLBACK), fe.FALLBACK_TEXT)

    def test_no_entry_is_short_enough_to_reach_it(self):
        short = 0
        for bank in fe.LANGUAGE_BANKS.values():
            for index in range(fe.BANK_ENTRIES):
                if len(fe.bank_entry(self.rom, bank, index)) <= 1:
                    short += 1
        self.assertEqual(short, 0)

    def test_the_keys_sort_with_the_underscore_as_a_space(self):
        self.assertEqual(fe.key_sort_inversions(self.rom, True), 0)
        self.assertEqual(fe.key_sort_inversions(self.rom, False),
                         fe.KEY_SORT["as bytes"])

    def test_each_bank_holds_the_language_it_is_recorded_as(self):
        # one word per language, picked for having no cognate in the others
        seen = {n: fe.bank_entry(self.rom, b, 451)
                for n, b in fe.LANGUAGE_BANKS.items()}
        self.assertEqual(seen[0], "HEAVY")
        self.assertEqual(seen[1], "CHARGE")
        self.assertEqual(seen[2], "ELEVATO")
        self.assertEqual(seen[3], "SCHWER")

    def test_a_language_id_outside_the_four_would_show_the_key(self):
        self.assertEqual(fe.RESOLVER_DEFAULT_BANK, fe.KEY_BANK)
        self.assertTrue(fe.key_name(self.rom, 451).startswith("TEXT_"))

    def test_the_string_dumper_derives_the_same_banks(self):
        derived = extract_strings.language_banks(self.rom)
        self.assertEqual(derived, fe.LANGUAGE_BANKS)


@unittest.skipUnless(rom_available(), "ROM not present")
class TestTheScreenTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()
        cls.screens = fe.screen_table(cls.rom)

    def test_forty_two_thumb_entry_points(self):
        self.assertEqual(len(self.screens), fe.SCREEN_COUNT)
        for word in self.screens:
            self.assertEqual(word & 1, 1)
            self.assertLess(word - fe.ROM_BASE, len(self.rom))

    def test_the_table_ends_on_something_that_is_not_a_pointer(self):
        after = struct.unpack_from(
            "<I", self.rom, fe.SCREEN_TABLE + 4 * fe.SCREEN_COUNT)[0]
        self.assertNotEqual(after >> 24, 0x08)

    def test_screen_five_is_the_editor_that_reads_the_schema(self):
        entry = self.screens[fe.EDITOR_SCREEN] & ~1
        self.assertLess(entry - fe.ROM_BASE, 0x124118)
        # and the schema's address is a literal in that screen's code
        window = self.rom[entry - fe.ROM_BASE:0x1242F0]
        self.assertIn(struct.pack("<I", fe.ROM_BASE + fe.SCHEMA), window)


@unittest.skipUnless(rom_available(), "ROM not present")
class TestTheSchema(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()
        cls.schema = fe.read_schema(cls.rom)

    def test_the_eighteen_names(self):
        self.assertEqual(tuple(f["name"] for f in self.schema),
                         fe.FIELD_NAMES)

    def test_every_range_is_a_range(self):
        for field in self.schema:
            self.assertLessEqual(field["min"], field["max"], field["name"])

    def test_the_bytes_no_instruction_reads_are_zero(self):
        for field in self.schema:
            self.assertEqual(field["unused"], [0] * len(fe.FIELD_UNUSED),
                             field["name"])

    def test_the_drift_multipliers_are_the_only_fields_starting_at_one(self):
        ones = [f["name"] for f in self.schema if f["min"] == 1]
        self.assertEqual(ones, ["Drift Multi Easy", "Drift Multi Med",
                                "Drift Multi Hard"])

    def test_eight_rows_can_be_changed_and_ten_cannot(self):
        editable = [f["name"] for f in self.schema if f["editable"]]
        self.assertEqual(len(editable), 8)
        self.assertEqual(len(self.schema) - len(editable), 10)
        for locked in ("Event Number", "Unlock Flag", "Reward Type",
                       "Track Number", "Opponent 1", "Time Estimate"):
            self.assertNotIn(locked, editable)

    def test_only_fields_with_words_carry_a_label_base(self):
        for field in self.schema:
            if field["has_words"]:
                self.assertGreater(field["label_base"], 0, field["name"])
            else:
                self.assertEqual(field["label_base"], 0, field["name"])


@unittest.skipUnless(rom_available(), "ROM not present")
class TestTheLabels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()
        cls.schema = fe.read_schema(cls.rom)

    def field(self, name):
        return next(f for f in self.schema if f["name"] == name)

    def test_three_families_read_their_own_field_s_name(self):
        labels = 0
        for name, keys in fe.OPTION_FAMILIES.items():
            field = self.field(name)
            got = tuple(fe.key_name(self.rom, field["label_base"] + v)
                        for v in range(field["min"], field["max"] + 1))
            self.assertEqual(got, keys)
            stem = name.split()[0].upper().replace("-", "")
            for key in keys:
                self.assertIn(stem, key)
            labels += len(keys)
        self.assertEqual(labels, 8)

    def test_each_of_those_labels_exists_in_all_four_languages(self):
        for name in fe.OPTION_FAMILIES:
            field = self.field(name)
            for value in range(field["min"], field["max"] + 1):
                for language in fe.LANGUAGE_BANKS:
                    words = fe.label(self.rom, field["label_base"] + value,
                                     language)
                    self.assertGreater(len(words), 1)
                    self.assertNotEqual(words, fe.FALLBACK_TEXT)

    def test_two_fields_land_on_whatever_sorts_next(self):
        for name, keys in fe.MISFIRED.items():
            field = self.field(name)
            got = tuple(fe.key_name(self.rom, field["label_base"] + v)
                        for v in range(field["min"], field["max"] + 1))
            self.assertEqual(got, keys)

    def test_only_one_of_the_two_is_a_proven_misfire(self):
        self.assertEqual(set(fe.MISFIRE_PROVEN)
                         | set(fe.VINDICATED_BY_THE_SCREEN),
                         set(fe.MISFIRED))
        self.assertFalse(set(fe.MISFIRE_PROVEN)
                         & set(fe.VINDICATED_BY_THE_SCREEN))
        self.assertEqual(fe.MISFIRE_PROVEN, ("Tuning",))
        # and what proves it is the distance between the two keys
        spread = abs(fe.YES_NO["TEXT_YES"] - fe.YES_NO["TEXT_NO"])
        self.assertGreater(spread, 1)

    def test_the_vindicated_family_is_consecutive(self):
        for name in fe.VINDICATED_BY_THE_SCREEN:
            field = self.field(name)
            ids = [field["label_base"] + v
                   for v in range(field["min"], field["max"] + 1)]
            self.assertEqual(ids, list(range(ids[0], ids[0] + len(ids))))

    def test_yes_and_no_are_too_far_apart_for_any_base(self):
        for key, index in fe.YES_NO.items():
            self.assertEqual(fe.key_name(self.rom, index), key)
        spread = abs(fe.YES_NO["TEXT_YES"] - fe.YES_NO["TEXT_NO"])
        self.assertGreater(spread, 1)
        tuning = self.field("Tuning")
        self.assertEqual(tuning["max"] - tuning["min"], 1)
        self.assertNotEqual(tuning["label_base"] + 1, fe.YES_NO["TEXT_NO"])


@unittest.skipUnless(rom_available(), "ROM not present")
class TestTheMenuRow(unittest.TestCase):
    """Section 7b: the record the options menu writes, and the drift."""

    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()
        cls.rows = fe.options_rows(cls.rom)

    def test_the_row_starts_four_bytes_before_the_value(self):
        self.assertEqual(fe.ROW_ARRAY + fe.ROW_VALUE, fe.SNAPSHOT_READS)
        self.assertEqual(fe.ROW_LABEL, 0)
        self.assertLess(fe.ROW_LIST, fe.ROW_STRIDE)

    def test_mode_zero_writes_four_rows(self):
        at, immediate = fe.OPTIONS_ROW_COUNT
        self.assertEqual(struct.unpack_from("<H", self.rom, at)[0], immediate)
        self.assertEqual(immediate & 0xFF, len(self.rows))

    def test_each_label_is_built_where_recorded(self):
        for row in self.rows:
            at, value = row["label_at"]
            width = "<H" if value <= 0xFFFF else "<I"
            self.assertEqual(struct.unpack_from(width, self.rom, at)[0],
                             value, f"row {row['row']}")

    def test_the_maximum_is_one_less_than_its_list(self):
        listed = 0
        for row in self.rows:
            if not row["list"]:
                continue
            listed += 1
            self.assertEqual(len(row["choices"]) - 1, row["maximum"],
                             row["name"])
        self.assertEqual(listed, 3)

    def test_the_only_row_without_a_list_is_the_number(self):
        plain = [r for r in self.rows if not r["has_list"]]
        self.assertEqual(len(plain), 1)
        self.assertEqual(plain[0]["name"], "NUM LAPS")
        self.assertEqual((plain[0]["floor"], plain[0]["maximum"]), (1, 4))

    def test_the_rows_are_the_menu_the_player_sees(self):
        self.assertEqual([r["name"] for r in self.rows],
                         ["DIRECTION", "NUM LAPS", "TRAFFIC", "CATCH UP"])
        direction = self.rows[0]
        self.assertEqual([c["words"]["English"] for c in direction["choices"]],
                         ["FORWARD", "REVERSE"])

    def test_the_menu_and_the_editor_disagree_about_traffic(self):
        traffic = next(r for r in self.rows if r["name"] == "TRAFFIC")
        shipped = tuple(c["id"] for c in traffic["choices"])
        self.assertEqual(shipped, fe.SHIPPED_TRAFFIC)
        self.assertNotEqual(shipped, fe.EDITOR_TRAFFIC)
        agree = sum(a == b for a, b in zip(shipped, fe.EDITOR_TRAFFIC))
        self.assertEqual(agree, 1)
        # and the id the menu adds is the one whose key records a removal
        self.assertTrue(fe.key_name(self.rom, shipped[0]).endswith("REMOVED"))
        self.assertEqual(fe.label(self.rom, shipped[0]), "NONE")

    def test_a_key_that_says_unused_is_in_use(self):
        catch_up = next(r for r in self.rows if r["name"] == "CATCH UP")
        self.assertIn("UNUSED", catch_up["key"])

    def test_every_choice_has_words_in_all_four_languages(self):
        for row in self.rows:
            for choice in row["choices"]:
                for language in fe.LANGUAGE_NAMES.values():
                    words = choice["words"][language]
                    self.assertGreater(len(words), 1)
                    self.assertNotEqual(words, fe.FALLBACK_TEXT)


@unittest.skipUnless(rom_available(), "ROM not present")
class TestTheRecordsAreNotInTheCartridge(unittest.TestCase):
    """Section 7: the schema's own ranges as a search predicate."""

    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()
        cls.schema = fe.read_schema(cls.rom)

    def test_the_predicate_is_narrow(self):
        single = fe.row_mask(self.rom, self.schema)
        self.assertEqual(bin(single).count("1"),
                         fe.SCAN["one fitting row, byte columns"])
        wide = fe.row_mask(self.rom, self.schema, width=2)
        self.assertEqual(bin(wide).count("1"),
                         fe.SCAN["one fitting row, halfword columns"])

    def test_no_byte_stride_but_thirty_six_survives(self):
        bases = fe.scan_bases(self.rom, self.schema, fe.SCAN_STRIDES,
                              fe.SCAN["rows required"])
        self.assertEqual(sum(n for s, n in bases.items() if s != 36), 0)
        self.assertEqual(bases[36], fe.SCAN["bases at stride 36"])

    def test_no_halfword_stride_survives_at_all(self):
        bases = fe.scan_bases(self.rom, self.schema, fe.SCAN_WIDE_STRIDES,
                              fe.SCAN["rows required"], width=2)
        self.assertEqual(sum(bases.values()), 0)

    def test_every_survivor_is_an_unaligned_window_in_a_known_table(self):
        hits = fe.surviving_bases(self.rom, self.schema, 36,
                                  fe.SCAN["rows required"])
        self.assertEqual(len(hits), fe.SCAN["bases at stride 36"])
        for hit in hits:
            self.assertTrue(any(lo <= hit <= hi
                                for lo, hi in fe.SCAN_SURVIVORS), hex(hit))
            self.assertNotEqual((hit - fe.STYLE_TABLE) % fe.STYLE_STRIDE, 0)

    def test_the_style_table_the_survivors_sit_in_is_self_numbered(self):
        for style in (0, 1, 2, fe.EDITOR_STYLE):
            at = fe.STYLE_TABLE + fe.STYLE_STRIDE * style
            self.assertEqual(struct.unpack_from("<H", self.rom, at)[0], style)


@unittest.skipUnless(rom_available(), "ROM not present")
class TestTheToolAgreesWithItself(unittest.TestCase):
    def test_check_passes(self):
        rom = ROM_PATH.read_bytes()
        self.assertEqual(fe.check(rom), 0)


if __name__ == "__main__":
    unittest.main()
