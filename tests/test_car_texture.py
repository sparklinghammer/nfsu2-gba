"""Tests for the cartridge-only car texture pipeline.

The pipeline is: LZSS-decode a car's stream, read the whole 51,200-byte payload
as 256 x 200, apply the palette bases the native routine at 0x147E54 applies.
The body must reproduce the captured staging buffer at EWRAM 0x0201ADF0
exactly; the wheel-arch rows are filled by the engine at run time and are
expected to differ.
"""

from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import build_car_texture as bct  # noqa: E402
import nfs_lzss  # noqa: E402

ROM_PATH = PROJECT_ROOT / "baserom.gba"
CAPTURE = PROJECT_ROOT / "experiments" / "EXP-0001" / "dumps" / "gameplay_settle.ewram.bin"


def rom_available() -> bool:
    return ROM_PATH.is_file()


class TestRampApplication(unittest.TestCase):
    def test_low_half_takes_base_lo(self):
        out = bct.apply_ramps(bytes(range(16)), 0xD0, 0xC0)
        self.assertEqual(out, bytes(range(0xD0, 0xE0)))

    def test_high_half_takes_base_hi_minus_sixteen(self):
        out = bct.apply_ramps(bytes(range(16, 32)), 0xD0, 0xC0)
        self.assertEqual(out, bytes(range(0xC0, 0xD0)))

    def test_values_above_thirty_one_pass_through(self):
        probe = bytes([0x20, 0x7F, 0xFF])
        self.assertEqual(bct.apply_ramps(probe, 0xD0, 0xC0), probe)

    def test_base_lo_is_the_paint_colour(self):
        # Changing base_lo recolours the body and leaves chrome alone.
        body = bytes([0x05])
        chrome = bytes([0x15])
        self.assertNotEqual(
            bct.apply_ramps(body, 0xD0, 0xC0), bct.apply_ramps(body, 0xA0, 0xC0)
        )
        self.assertEqual(
            bct.apply_ramps(chrome, 0xD0, 0xC0), bct.apply_ramps(chrome, 0xA0, 0xC0)
        )

    def test_atlas_geometry(self):
        self.assertEqual(bct.ATLAS_WIDTH, 256)
        self.assertEqual(bct.ATLAS_HEIGHT, 200)
        self.assertEqual(bct.ATLAS_BYTES, 51200)
        # The atlas is the whole decoded payload. The old reading skipped 0x210
        # bytes because the capture was compared at 0x0201B000 rather than at
        # 0x0201ADF0 where the decoder writes, which shifted every atlas two
        # rows down and sixteen texels across.
        self.assertEqual(bct.ATLAS_SKIP, 0)
        self.assertEqual(bct.ATLAS_EWRAM, 0x0201ADF0)


@unittest.skipUnless(rom_available(), f"ROM not present at {ROM_PATH}")
class TestAgainstRom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()
        cls.atlas, cls.info = bct.build(cls.rom, bct.DEFAULT_BASE_LO, bct.DEFAULT_BASE_HI)

    def test_atlas_size_and_alphabet(self):
        self.assertEqual(len(self.atlas), bct.ATLAS_BYTES)
        self.assertGreaterEqual(min(self.atlas), 0xC0)
        self.assertLessEqual(max(self.atlas), 0xDF)

    def test_stream_extent(self):
        self.assertEqual(self.info["stream_offset_hex"], "0x01FB3B4")
        self.assertEqual(self.info["stream_end_hex"], "0x01FE196")
        self.assertEqual(self.info["decoded_bytes"], 51200)

    @unittest.skipUnless(CAPTURE.is_file(), "EXP-0001 capture not present")
    def test_upper_rows_reproduce_the_capture_exactly(self):
        staged = bct.ATLAS_EWRAM - 0x02000000
        captured = CAPTURE.read_bytes()[staged:staged + bct.ATLAS_BYTES]
        cut = bct.ATLAS_WIDTH * bct.WHEEL_ROWS.start
        self.assertEqual(self.atlas[:cut], captured[:cut])

    @unittest.skipUnless(CAPTURE.is_file(), "EXP-0001 capture not present")
    def test_wheel_rows_are_the_only_difference(self):
        staged = bct.ATLAS_EWRAM - 0x02000000
        captured = CAPTURE.read_bytes()[staged:staged + bct.ATLAS_BYTES]
        differing = [i for i, (a, b) in enumerate(zip(self.atlas, captured)) if a != b]
        self.assertTrue(differing, "expected the runtime rims to differ")
        self.assertTrue(all(i // bct.ATLAS_WIDTH in bct.WHEEL_ROWS for i in differing))



class TestAtlasGeometry(unittest.TestCase):
    """The correction EXP-0003 made: the atlas is the whole payload, 256 x 200."""

    def test_atlas_is_the_whole_payload(self):
        self.assertEqual(bct.ATLAS_SKIP, 0)
        self.assertEqual(bct.ATLAS_WIDTH, 256)
        self.assertEqual(bct.ATLAS_HEIGHT, 200)
        self.assertEqual(bct.ATLAS_BYTES, 51200)

    def test_wheel_rows_sit_inside_the_atlas(self):
        self.assertLessEqual(bct.WHEEL_ROWS.stop, bct.ATLAS_HEIGHT)


class TestCatalogues(unittest.TestCase):
    """The 18 car atlases and 9 rim designs found by the stream census.

    Nine was the census's count, not the cartridge's: the part table names
    nineteen rims, and the ten the census missed end on texels decoded from
    the next asset (section 8df, TestTheRimsOnTheCartridge below).
    """

    def test_stream_lists_are_distinct_and_sorted_by_group(self):
        self.assertEqual(len(bct.CAR_STREAMS), 18)
        self.assertEqual(len(set(bct.CAR_STREAMS)), 18)
        self.assertEqual(len(bct.RIM_STREAMS), 9)
        self.assertEqual(len(set(bct.RIM_STREAMS)), 9)
        self.assertIn(bct.STREAM_OFFSET, bct.CAR_STREAMS)

    def test_one_asset_id_per_car(self):
        self.assertEqual(len(bct.CAR_ASSET_IDS), len(bct.CAR_STREAMS))
        self.assertEqual(len(set(bct.CAR_ASSET_IDS)), len(bct.CAR_ASSET_IDS))

    def test_all_stream_offsets_are_four_aligned(self):
        for off in bct.CAR_STREAMS + bct.RIM_STREAMS:
            self.assertEqual(off % 4, 0, hex(off))


@unittest.skipUnless(rom_available(), f"ROM not present at {ROM_PATH}")
class TestCataloguesAgainstRom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()

    def test_every_car_stream_decodes_to_one_atlas(self):
        import nfs_lzss
        for off in bct.CAR_STREAMS:
            payload, consumed = nfs_lzss.decode(self.rom, off)
            self.assertEqual(len(payload), 51200, hex(off))
            self.assertLess(consumed, len(payload), hex(off))
            # Every texel is a ramp index 0..31, except for a few bytes in the
            # final row where the last LZSS token overruns the image.
            block = payload[bct.ATLAS_SKIP:bct.ATLAS_SKIP + bct.ATLAS_BYTES]
            body = block[:bct.ATLAS_WIDTH * (bct.ATLAS_HEIGHT - 1)]
            self.assertLessEqual(max(body), 0x1F, hex(off))

    def test_asset_directory_resolves_to_the_car_streams(self):
        # The stream list began as a census of 51,200-byte payloads. The
        # cartridge's own asset directory now has to reproduce it exactly.
        for index, asset_id in enumerate(bct.CAR_ASSET_IDS):
            entry = bct.asset_entry(self.rom, asset_id)
            self.assertEqual(entry["offset"], bct.CAR_STREAMS[index], f"car {index}")
            self.assertEqual([entry["width"], entry["height"]],
                             [bct.ATLAS_WIDTH, bct.ATLAS_HEIGHT], f"car {index}")

    def test_asset_directory_record_carries_its_own_id(self):
        for asset_id in (1, 2, 20, 202, 940, 1008):
            self.assertEqual(bct.asset_entry(self.rom, asset_id)["id"], asset_id)

    def test_asset_ids_outside_the_table_are_refused(self):
        for bad in (0, -1, bct.ASSET_TABLE["count"] + 1):
            with self.assertRaises(ValueError):
                bct.asset_entry(self.rom, bad)

    def test_car_atlases_are_all_different(self):
        import nfs_lzss
        seen = {nfs_lzss.decode(self.rom, off)[0] for off in bct.CAR_STREAMS}
        self.assertEqual(len(seen), len(bct.CAR_STREAMS))

    def test_every_rim_stream_is_forty_by_forty(self):
        import nfs_lzss
        for off in bct.RIM_STREAMS:
            payload, _ = nfs_lzss.decode(self.rom, off)
            self.assertEqual(len(payload), bct.RIM_SIZE * bct.RIM_SIZE, hex(off))
            # Rim indices carry the same +0x10 ramp offset as the atlas.
            self.assertLessEqual(max(payload), 0x1F, hex(off))

    def test_rim_designs_are_all_different(self):
        import nfs_lzss
        seen = {nfs_lzss.decode(self.rom, off)[0] for off in bct.RIM_STREAMS}
        self.assertEqual(len(seen), len(bct.RIM_STREAMS))

    def test_wheel_arches_are_empty_in_every_car_atlas(self):
        # The cartridge stores arches empty; the engine composites a rim there.
        import nfs_lzss
        from collections import Counter
        for off in bct.CAR_STREAMS[:6]:
            payload, _ = nfs_lzss.decode(self.rom, off)
            block = payload[bct.ATLAS_SKIP:bct.ATLAS_SKIP + bct.ATLAS_BYTES]
            strip = block[bct.ATLAS_WIDTH * bct.WHEEL_ROWS.start:]
            top = Counter(strip).most_common(1)[0][1]
            self.assertGreater(top / len(strip), 0.15, hex(off))


def sine_for_tests() -> tuple:
    """A half-turn sine table of the engine's shape, computed."""
    import math
    return tuple(round(bct.SINE_ONE * math.sin(math.pi * k / 0x2000))
                 for k in range(0x2000))


def part_rom(count=2, first=100, places=((30, 161, 154), (183, 161, 154)),
             size=(40, 40), car=0, choice=0) -> bytes:
    """A blank image holding one rim pair, its placements and their records."""
    table, where, assets = bct.PART_TABLE, bct.PLACEMENTS, bct.ASSET_TABLE
    rom = bytearray(table["start"] + table["cars"] * table["record_size"])
    at = (table["start"] + car * table["record_size"]
          + (table["first_rim_pair"] + choice) * 4)
    struct.pack_into("<2H", rom, at, count, first)
    for k, (x, y, asset) in enumerate(places):
        struct.pack_into("<4h", rom, where["start"] + (first + k) * where["record_size"],
                         x, y, asset, 0)
        base = assets["start"] + (asset - 1) * assets["record_size"]
        struct.pack_into("<H", rom, base + assets["id_at"], asset)
        struct.pack_into("<I", rom, base + assets["offset_at"], 0x1000)
        struct.pack_into("<2H", rom, base + assets["size_at"], *size)
    return bytes(rom)


class TestTheRimBlit(unittest.TestCase):
    """Section 8df: the rim is drawn into the atlas, turned, by a rule."""

    WHEELS = [(10, 20), (100, 50)]

    def setUp(self):
        self.atlas = bytes(bct.ATLAS_BYTES)
        # every texel its own value, none of them the blitter's "nothing"
        self.rim = bytes(1 + (k % 251) for k in range(bct.RIM_SIZE * bct.RIM_SIZE))

    def texel(self, atlas, wheel, i, j):
        x, y = self.WHEELS[wheel]
        return atlas[(y + 5 + j) * bct.ATLAS_WIDTH + x + 5 + i]

    def test_staging_keys_one_value_and_lifts_the_rest(self):
        self.assertEqual(bct.stage_rim(bytes([0x10, 0x11, 0x18, 0x1F])),
                         bytes([0x00, 0xC1, 0xC8, 0xCF]))
        # a texel borrowed from the next asset is staged like any other
        self.assertEqual(bct.stage_rim(bytes([0x00, 0x06, 0x7F, 0xF0])),
                         bytes([0xB0, 0xB6, 0x2F, 0xA0]))

    def test_an_unturned_rim_is_the_middle_thirty_by_thirty(self):
        got, outside = bct.composite_rims(self.atlas, self.rim, self.WHEELS)
        self.assertEqual(outside, 0)
        for wheel in (0, 1):
            for i, j in ((0, 0), (29, 0), (0, 29), (29, 29), (14, 15)):
                self.assertEqual(self.texel(got, wheel, i, j),
                                 self.rim[(5 + j) * 40 + 5 + i], (wheel, i, j))
        # two squares of 900 texels and nothing else
        self.assertEqual(sum(1 for v in got if v), 1800)

    def test_a_staged_zero_leaves_the_atlas_alone(self):
        atlas = bytes([0x55]) * bct.ATLAS_BYTES
        rim = bytearray(self.rim)
        rim[(5 + 3) * 40 + 5 + 7] = 0
        got, _ = bct.composite_rims(atlas, bytes(rim), self.WHEELS)
        self.assertEqual(self.texel(got, 0, 7, 3), 0x55)
        self.assertEqual(self.texel(got, 1, 7, 3), 0x55)
        self.assertNotEqual(self.texel(got, 0, 8, 3), 0x55)

    def test_a_quarter_turn_samples_the_rim_turned(self):
        got, outside = bct.composite_rims(self.atlas, self.rim, self.WHEELS,
                                          bct.TURN // 4, sine_for_tests())
        self.assertEqual(outside, 0)
        # the walk along a row of the square goes DOWN the rim, and the
        # square's first row is the rim's column 35: one past the middle
        # thirty, which is how the routine's rounding falls.
        for i, j in ((0, 0), (29, 0), (0, 29), (12, 7)):
            self.assertEqual(self.texel(got, 0, i, j),
                             self.rim[(5 + i) * 40 + 35 - j], (i, j))
        # a whole turn is no turn
        whole, _ = bct.composite_rims(self.atlas, self.rim, self.WHEELS, bct.TURN)
        plain, _ = bct.composite_rims(self.atlas, self.rim, self.WHEELS)
        self.assertEqual(whole, plain)

    def test_a_turned_corner_reads_outside_the_rim(self):
        eighth = bct.TURN // 8
        bare, outside = bct.composite_rims(self.atlas, self.rim, self.WHEELS,
                                           eighth, sine_for_tests())
        self.assertGreater(outside, 0)
        self.assertLessEqual(outside, 8)
        heap = (bytes([0xFE]) * 128, bytes([0xFE]) * 128)
        with_heap, again = bct.composite_rims(self.atlas, self.rim, self.WHEELS,
                                              eighth, sine_for_tests(), heap)
        self.assertEqual(again, outside)
        # without the bytes around the block those texels draw nothing ...
        self.assertEqual(bare.count(0xFE), 0)
        # ... with them, each lands at both wheels
        self.assertEqual(with_heap.count(0xFE), 2 * outside)

    def test_what_cannot_be_drawn_is_refused(self):
        with self.assertRaises(ValueError):
            bct.composite_rims(self.atlas, self.rim[:-1], self.WHEELS)
        with self.assertRaises(ValueError):
            bct.composite_rims(self.atlas[:-1], self.rim, self.WHEELS)
        with self.assertRaises(ValueError):
            bct.composite_rims(self.atlas, self.rim, self.WHEELS[:1])
        with self.assertRaises(ValueError):          # the square leaves the atlas
            bct.composite_rims(self.atlas, self.rim, [(10, 20), (230, 50)])
        with self.assertRaises(ValueError):
            bct.composite_rims(self.atlas, self.rim, [(10, 170), (100, 50)])
        with self.assertRaises(ValueError):          # turned, and no table
            bct.composite_rims(self.atlas, self.rim, self.WHEELS, 1)

    def test_a_sine_table_is_refused_where_there_is_none(self):
        blank = bytes(bct.SINE_TABLE["start"] + 2 * bct.SINE_TABLE["entries"])
        with self.assertRaises(ValueError):
            bct.sine_table(blank)


class TestThePartTable(unittest.TestCase):
    """Section 8df: which rim, and where the two wheels are."""

    def test_a_rim_choice_names_an_asset_and_two_wheels(self):
        got = bct.rim_placement(part_rom(car=3, choice=7), 3, 7)
        self.assertEqual(got["asset_id"], 154)
        self.assertEqual(got["wheels"], [(30, 161), (183, 161)])
        self.assertEqual(got["placement"], 100)
        self.assertEqual(got["offset"], bct.ASSET_TABLE["data_base"] + 0x1000)

    def test_a_pair_is_read_where_the_routine_reads_it(self):
        # 0x782BB8 + 416 * car + 4 * choice, as the literal in the code says
        table = bct.PART_TABLE
        self.assertEqual(table["start"] + table["first_rim_pair"] * 4, 0x782BB8)
        self.assertEqual(table["record_size"], 416)
        self.assertEqual(bct.PLACEMENTS["start"]
                         + bct.PLACEMENTS["count"] * bct.PLACEMENTS["record_size"],
                         table["start"])

    def test_what_the_rim_routine_could_not_draw_is_refused(self):
        three = ((30, 161, 154), (183, 161, 154), (5, 5, 154))
        for rom in (
            part_rom(count=3, places=three),                          # not two wheels
            part_rom(places=((30, 161, 154), (183, 161, 155))),       # two assets
            part_rom(places=((-1, -1, 154), (183, 161, 154))),        # no place
            part_rom(size=(32, 32)),                                  # not a rim
            part_rom(first=bct.PLACEMENTS["count"] - 1),              # past the table
        ):
            with self.assertRaises(ValueError):
                bct.rim_placement(rom, 0, 0)

    def test_a_car_or_a_choice_outside_the_table_is_refused(self):
        rom = part_rom()
        for car, choice in ((18, 0), (-1, 0), (0, 19), (0, -1)):
            with self.assertRaises(ValueError):
                bct.rim_placement(rom, car, choice)
        with self.assertRaises(ValueError):
            bct.part_placements(rom, 0, bct.PART_TABLE["pairs"])

    def test_rims_for_a_model_need_a_car(self):
        import extract_models
        with self.assertRaises(ValueError):
            extract_models.load_native_texture(b"", Path("no-palette"), 0xD0, 0xC0,
                                               None, rims=True)


class FakeCore:
    """Memory for the probe's reader: a few words at chosen addresses."""

    def __init__(self):
        self.memory = {}

    def poke(self, address: int, data: bytes) -> None:
        for k, value in enumerate(data):
            self.memory[address + k] = value

    def read(self, address: int, length: int) -> bytes:
        if address >> 24 not in (2, 3):
            raise ValueError(hex(address))
        return bytes(self.memory.get(address + k, 0) for k in range(length))


class TestTheRimProbe(unittest.TestCase):
    """Section 8df: the arithmetic of scripts/probe_rim_blit.py."""

    @classmethod
    def setUpClass(cls):
        import probe_rim_blit
        cls.p = probe_rim_blit

    def test_the_squares_are_the_only_texels_the_blit_can_write(self):
        wheels = [(30, 161), (183, 161)]
        inside = self.p.squares(wheels)
        self.assertEqual(len(inside), 1800)
        self.assertEqual(min(inside), 166 * 256 + 35)
        self.assertEqual(max(inside), 195 * 256 + 183 + 34)
        rim = bytes([7]) * 1600
        got, _ = bct.composite_rims(bytes(bct.ATLAS_BYTES), rim, wheels)
        self.assertEqual({i for i, v in enumerate(got) if v}, inside)

    def test_a_change_is_the_blit_or_it_is_named(self):
        inside = {10, 11}
        before = bytes(20)
        drawn = bytes([0] * 10 + [5, 5] + [0] * 8)
        self.assertEqual(self.p.classify(before, drawn, drawn, inside), "exact")
        elsewhere = bytearray(drawn)
        elsewhere[3] = 9
        self.assertEqual(self.p.classify(before, bytes(elsewhere), drawn, inside), "rim")
        wrong = bytearray(drawn)
        wrong[11] = 6
        self.assertEqual(self.p.classify(before, bytes(wrong), drawn, inside), "other")
        with self.assertRaises(ValueError):
            self.p.classify(before, before, drawn, inside)

    def test_a_call_is_read_and_a_word_that_is_not_one_refused(self):
        rom = bytearray(0x200)
        struct.pack_into("<2H", rom, 0x100, 0xF000, 0xF810)   # BL +0x20
        self.assertEqual(self.p.thumb_call(bytes(rom), 0x100), 0x08000124)
        struct.pack_into("<2H", rom, 0x100, 0xF7FF, 0xFFFE)   # BL to itself
        self.assertEqual(self.p.thumb_call(bytes(rom), 0x100), 0x08000100)
        with self.assertRaises(ValueError):
            self.p.thumb_call(bytes(rom), 0x104)

    def car_in_memory(self, angle: int, choice: int) -> FakeCore:
        p = self.p
        core = FakeCore()
        entities, atlas, car, rim, profiles = (0x02010000, 0x02018000, 0x02030000,
                                               0x02031000, 0x02002000)
        core.poke(p.CONTEXT + p.ENTITIES_AT, struct.pack("<I", entities))
        core.poke(p.PLAYER_INDEX, struct.pack("<I", 2))
        entity = entities + 2 * p.ENTITY
        core.poke(entity + p.ENTITY_ATLAS, struct.pack("<I", atlas))
        core.poke(entity + p.ENTITY_CAR, struct.pack("<I", car))
        core.poke(entity + p.ENTITY_CAR_INDEX, bytes([11]))
        core.poke(car + p.CAR_RIM, struct.pack("<I", rim))
        core.poke(car + p.CAR_ANGLE, struct.pack("<i", angle))
        core.poke(p.PROFILES, struct.pack("<I", profiles))
        core.poke(p.PROFILE_INDEX, struct.pack("<I", 1))
        core.poke(profiles + p.PROFILE_BYTES + p.PROFILE_RIM,
                  struct.pack("b", choice))
        core.poke(p.RACE_MODE, struct.pack("<I", 13))
        core.poke(rim - 1, bytes([0xAA, 0x21]))
        core.poke(rim + 1600, bytes([0xBB]))
        return core

    def test_the_reader_takes_the_car_from_memory(self):
        now = self.p.Reader(self.car_in_memory(0x12345, 4), b"").state()
        self.assertEqual((now["car"], now["choice"], now["mode"]), (11, 4, 13))
        self.assertEqual(now["angle"], 0x123)
        self.assertEqual(now["rim"][0], 0x21)
        self.assertEqual((now["around"][0][-1], now["around"][1][0]), (0xAA, 0xBB))
        self.assertEqual(len(now["atlas"]), bct.ATLAS_BYTES)
        # the angle is a signed word shifted right, not divided
        back = self.p.Reader(self.car_in_memory(-256, -1), b"").state()
        self.assertEqual((back["angle"], back["choice"]), (-1, -1))
        back = self.p.Reader(self.car_in_memory(-1, 0), b"").state()
        self.assertEqual(back["angle"], -1)

    def test_no_car_is_no_state(self):
        self.assertIsNone(self.p.Reader(FakeCore(), b"").state())
        core = self.car_in_memory(0, 0)
        core.poke(0x02030000 + self.p.CAR_RIM, struct.pack("<I", 0))
        self.assertIsNone(self.p.Reader(core, b"").state())

    def test_periods_add_up(self):
        def period(frames, blits, ender, one):
            return {"settled": {
                        "squares_are_one_blit_over_the_cartridge_at_this_angle": one},
                    "frames": frames, "changes_that_are_the_blit": blits,
                    "changes_reading_outside_the_rim": 1,
                    "most_texels_read_outside": blits,
                    "changes_where_heap_bytes_reached_the_atlas": 0,
                    "distinct_angles": frames,
                    "ended_by": {"kind": ender} if ender else None}
        got = self.p.summarise([
            period(10, 3, self.p.ENDERS["rim"], True),
            period(40, 9, self.p.NO_CAR, False),
            period(5, 1, None, False),
        ])
        self.assertEqual(got["periods"], 3)
        self.assertEqual(got["frames_in_them"], 55)
        self.assertEqual(got["changes_that_are_the_blit_and_nothing_else"], 13)
        self.assertEqual(got["changes_that_ended_a_period"],
                         {self.p.ENDERS["rim"]: 1})
        self.assertEqual(got["most_texels_read_outside"], 9)
        self.assertEqual(got["periods_settled_as_one_blit_over_the_cartridge"], 1)
        self.assertEqual(got["longest_periods"][0]["frames"], 40)
        self.assertEqual(self.p.summarise([])["periods"], 0)


@unittest.skipUnless(rom_available(), f"ROM not present at {ROM_PATH}")
class TestTheRimsOnTheCartridge(unittest.TestCase):
    """Section 8df, against the ROM."""

    @classmethod
    def setUpClass(cls):
        import probe_rim_blit
        cls.p = probe_rim_blit
        cls.rom = ROM_PATH.read_bytes()

    def test_nineteen_rims_and_the_census_had_found_nine(self):
        got = self.p.rim_census(self.rom)
        self.assertEqual(got["rim_assets"], list(range(154, 173)))
        self.assertEqual(got["distinct_designs"], 19)
        self.assertEqual(got["in_the_first_census"], 9)
        # what kept ten of them out: texels decoded from the next asset
        self.assertEqual(got["values_staged_outside_the_ramp"], [0, 6, 64, 127, 240])
        self.assertEqual(len(got["cars"]), 18)
        self.assertEqual(got["cars"][2]["wheels"], [[30, 161], [183, 161]])
        self.assertEqual(got["cars"][2]["rows_drawn"],
                         [bct.WHEEL_ROWS.start, bct.WHEEL_ROWS.stop - 1])
        self.assertEqual(sorted({c["rows_drawn"][0] for c in got["cars"]}),
                         [165, 166, 168])

    def test_every_wheel_square_sits_on_an_empty_arch(self):
        # 36 discs of radius 12 about the squares' centres: in the stored
        # atlases every texel of every one is 0x11, the arch's filling.
        for car in range(18):
            raw, _ = nfs_lzss.decode(self.rom, bct.CAR_STREAMS[car])
            for x, y in bct.rim_placement(self.rom, car)["wheels"]:
                cx, cy = x + 20, y + 20
                disc = {raw[r * 256 + c]
                        for r in range(cy - 12, cy + 12)
                        for c in range(cx - 12, cx + 12)
                        if (r - cy + 0.5) ** 2 + (c - cx + 0.5) ** 2 <= 144}
                self.assertEqual(disc, {0x11}, (car, x, y))

    def test_the_part_table_is_whole_but_for_one_slip(self):
        got = self.p.part_table(self.rom)
        self.assertEqual(got["placements"], 3168)
        self.assertEqual((got["cars"], got["pairs_a_car"]), (18, 104))
        self.assertEqual(got["placements_named_by_no_pair"], [2231])
        self.assertEqual(got["placements_named_twice"], [2024])
        self.assertEqual(got["placements_with_a_place_in_the_atlas"], 2734)

    def test_the_rim_routines_are_the_ones_read(self):
        got = self.p.routines(self.rom)
        self.assertEqual(sorted(got), ["blitter", "draw", "gate", "set_up",
                                       "stage", "veneer"])
        self.assertEqual(got["draw"]["start_hex"], "0x08104054")

    def test_another_rim_routine_is_refused(self):
        for at in (0x1042A2, 0x14D9A8, 0x147E38, 0x1042D8):
            other = bytearray(self.rom)
            other[at] ^= 1
            with self.assertRaises(ValueError):
                self.p.routines(bytes(other))

    def test_a_rim_changes_the_two_squares_and_nothing_else(self):
        plain, _ = bct.build(self.rom, 0xD0, 0xC0, bct.CAR_STREAMS[2])
        dressed, info = bct.rim_atlas(self.rom, 2, 0xD0, 0xC0)
        inside = self.p.squares(bct.rim_placement(self.rom, 2)["wheels"])
        changed = {i for i, (a, b) in enumerate(zip(plain, dressed)) if a != b}
        self.assertTrue(changed <= inside)
        self.assertEqual(len(changed), 1290)
        self.assertEqual(info["rim"]["texels_changed"], 1290)
        self.assertEqual(info["rim"]["texels_read_outside_the_rim"], 0)
        # every texel written is on the grey ramp
        self.assertTrue(all(0xC1 <= dressed[i] <= 0xCF for i in changed))

    def test_every_car_and_every_rim_can_be_drawn(self):
        seen = set()
        for car in (0, 5, 10, 17):
            for choice in (0, 9, 18):
                dressed, info = bct.rim_atlas(self.rom, car, 0xD0, 0xC0, choice)
                self.assertEqual(info["rim"]["asset_id"], 154 + choice)
                seen.add(dressed)
        self.assertEqual(len(seen), 12)
        with self.assertRaises(ValueError):
            bct.rim_atlas(self.rom, 18, 0xD0, 0xC0)
        with self.assertRaises(ValueError):
            bct.rim_atlas(self.rom, 0, 0xD0, 0xC0, 19)

    @unittest.skipUnless(CAPTURE.is_file() and CAPTURE.with_name(
        "gameplay_settle.iwram.bin").is_file(), "capture not present")
    def test_a_captured_atlas_is_one_blit_and_what_earlier_angles_left(self):
        got = self.p.capture_report(self.rom, CAPTURE.with_name("gameplay_settle"))
        self.assertEqual((got["car"], got["rim_asset"]), (2, 154))
        self.assertTrue(got["rim_block_is_the_staged_asset"])
        self.assertEqual(got["bytes_unlike_the_cartridge"], 1356)
        # one blit at the captured angle explains all but 84 bytes, every
        # one of them inside the squares; unturned it explains far fewer
        self.assertEqual(got["bytes_unlike_one_blit_at_the_captured_angle"], 84)
        self.assertEqual(got["of_them_outside_the_two_squares"], 0)
        self.assertEqual(got["bytes_unlike_one_blit_unturned"], 1140)

    @unittest.skipUnless(CAPTURE.with_name("gameplay_settle.palette.bin").is_file(),
                         "palette not present")
    def test_a_model_s_texture_can_wear_the_rim(self):
        import extract_models
        palette = CAPTURE.with_name("gameplay_settle.palette.bin")
        car = extract_models.read_cars(self.rom)[2]
        plain = extract_models.load_native_texture(self.rom, palette, 0xD0, 0xC0, car)
        dressed = extract_models.load_native_texture(self.rom, palette, 0xD0, 0xC0,
                                                     car, rims=True)
        self.assertFalse(plain.extras["rims"]["drawn"])
        self.assertEqual(dressed.extras["rims"]["asset_id"], 154)
        self.assertEqual(dressed.extras["rims"]["wheels"], [[30, 161], [183, 161]])
        inside = self.p.squares([(30, 161), (183, 161)])
        changed = {i // 4 for i, (a, b) in enumerate(zip(plain.rgba, dressed.rgba))
                   if a != b}
        self.assertTrue(changed and changed <= inside)


def paste_rom(images: dict) -> bytes:
    """A blank image with raw directory records: id -> (class, width, rows)."""
    import extract_assets
    rom = bytearray(extract_assets.DIRECTORY
                    + extract_assets.RECORD_COUNT * extract_assets.RECORD_SIZE)
    at = 0x100
    for asset, (klass, width, rows) in images.items():
        base = extract_assets.DIRECTORY + asset * extract_assets.RECORD_SIZE
        struct.pack_into("<H", rom, base, asset)
        struct.pack_into("<IHH", rom, base + 8, at, width, len(rows) // width)
        rom[base + 0x20] = klass
        rom[extract_assets.DATA_BASE + at:extract_assets.DATA_BASE + at + len(rows)] = rows
        at += len(rows) + 16
    return bytes(rom)


class TestThePartPastes(unittest.TestCase):
    """Section 8dg: the three rules the car set-up draws a part by."""

    ROM = paste_rom({
        200: (0, 4, bytes([1, 0, 3, 4, 5, 6, 0, 8])),
        201: (14, 2, bytes([0xE0, 0xE5, 0xE7, 0xE0])),
        202: (15, 2, bytes([0xF0, 0xF3, 0x00, 0xE0])),
    })

    @staticmethod
    def at(x, y):
        return y * bct.ATLAS_WIDTH + x

    def place(self, asset, x=10, y=5):
        return [{"placement": 0, "x": x, "y": y, "asset_id": asset, "spare": 0}]

    def test_a_paste_writes_every_texel_but_the_key(self):
        atlas = bytes([9]) * bct.ATLAS_BYTES
        got, past = bct.paste_placements(atlas, self.ROM, self.place(200), "paste")
        self.assertEqual(past, 0)
        self.assertEqual(got[self.at(10, 5):self.at(14, 5)], bytes([1, 9, 3, 4]))
        self.assertEqual(got[self.at(10, 6):self.at(14, 6)], bytes([5, 6, 9, 8]))
        self.assertEqual(sum(1 for v in got if v != 9), 6)

    def test_a_vinyl_s_key_is_its_ramp_s_first_entry(self):
        atlas = bytes([9]) * bct.ATLAS_BYTES
        low, _ = bct.paste_placements(atlas, self.ROM, self.place(201), "paste")
        self.assertEqual(low[self.at(10, 5):self.at(12, 5)], bytes([9, 0xE5]))
        self.assertEqual(low[self.at(10, 6):self.at(12, 6)], bytes([0xE7, 9]))
        high, _ = bct.paste_placements(atlas, self.ROM, self.place(202), "paste")
        # on the high ramp 0xF0 is the key; 0 and 0xE0 are texels like any other
        self.assertEqual(high[self.at(10, 5):self.at(12, 5)], bytes([9, 0xF3]))
        self.assertEqual(high[self.at(10, 6):self.at(12, 6)], bytes([0x00, 0xE0]))

    def test_sparing_leaves_glass_chrome_and_nothing_alone(self):
        atlas = bytearray([5]) * bct.ATLAS_BYTES
        atlas[self.at(10, 5)] = 0x00          # nothing there
        atlas[self.at(12, 5)] = 0x10          # the grey ramp's first
        atlas[self.at(13, 5)] = 0x1F          # and its last
        atlas[self.at(10, 6)] = 0x0F          # paint's last shade
        got, _ = bct.paste_placements(bytes(atlas), self.ROM, self.place(200), "spare",
                                      (0x10, 0x1F))
        self.assertEqual(got[self.at(10, 5):self.at(14, 5)],
                         bytes([0x00, 5, 0x10, 0x1F]))
        self.assertEqual(got[self.at(10, 6):self.at(14, 6)], bytes([5, 6, 5, 8]))
        # the hood scoop spares one shade more
        wide, _ = bct.paste_placements(bytes(atlas), self.ROM, self.place(200), "spare",
                                       (0x0F, 0x1F))
        self.assertEqual(wide[self.at(10, 6)], 0x0F)

    def test_only_draws_where_the_atlas_is_in_range_and_adds(self):
        atlas = bytearray([0xC2]) * bct.ATLAS_BYTES
        atlas[self.at(10, 5)] = 0xC1
        atlas[self.at(11, 5)] = 0xC1          # under a key texel: stays
        atlas[self.at(13, 6)] = 0xC1
        got, _ = bct.paste_placements(bytes(atlas), self.ROM, self.place(200), "only",
                                      (0xC1, 0xC1), 0x90)
        self.assertEqual(got[self.at(10, 5)], 0x91)
        self.assertEqual(got[self.at(11, 5)], 0xC1)
        self.assertEqual(got[self.at(13, 6)], 0x98)
        self.assertEqual(sum(1 for a, b in zip(atlas, got) if a != b), 2)

    def test_a_placement_nowhere_draws_nothing(self):
        atlas = bytes([9]) * bct.ATLAS_BYTES
        got, past = bct.paste_placements(atlas, self.ROM, self.place(200, -1, -1), "paste")
        self.assertEqual((got, past), (atlas, 0))

    def test_what_runs_past_the_atlas_is_counted_not_drawn(self):
        atlas = bytes([9]) * bct.ATLAS_BYTES
        got, past = bct.paste_placements(atlas, self.ROM, self.place(200, 10, 199), "paste")
        self.assertEqual(got[self.at(10, 199):self.at(14, 199)], bytes([1, 9, 3, 4]))
        self.assertEqual(past, 3)             # the second row's three texels

    def test_what_is_not_a_rule_is_refused(self):
        atlas = bytes(bct.ATLAS_BYTES)
        with self.assertRaises(ValueError):
            bct.paste_placements(atlas, self.ROM, self.place(200), "blend")
        with self.assertRaises(ValueError):          # no range
            bct.paste_placements(atlas, self.ROM, self.place(200), "spare")
        with self.assertRaises(ValueError):          # a place that is no place
            bct.paste_placements(atlas, self.ROM, self.place(200, 10, -3), "paste")
        with self.assertRaises(ValueError):          # an asset outside the directory
            bct.paste_placements(atlas, self.ROM, self.place(5000), "paste")


class TestThePartKinds(unittest.TestCase):
    """Section 8dg: one profile byte, one range of pairs, one rule a kind."""

    def test_the_kinds_and_the_rims_cover_the_record_once(self):
        pairs = []
        for kind, part in bct.PARTS.items():
            # the neons' six colours draw one pair (section 8dh)
            pairs += sorted({bct.part_pair(kind, choice)
                             for choice in range(1, part["choices"] + 1)})
        first = bct.PART_TABLE["first_rim_pair"]
        pairs += range(first, first + bct.PART_TABLE["rim_choices"])
        self.assertEqual(sorted(pairs), list(range(bct.PART_TABLE["pairs"])))

    def test_each_kind_has_its_own_profile_byte(self):
        told = [part["profile_byte"] for part in bct.PARTS.values()]
        told += [bct.PROFILE_SPOILER, bct.PROFILE_RIM]
        self.assertEqual(sorted(told), [1, 2, 3, 4, 5, 6, 9, 10, 11])
        self.assertEqual(len(set(told)), len(told))

    def test_only_the_neons_come_after_the_ramps(self):
        late = [kind for kind, part in bct.PARTS.items() if part.get("after_ramps")]
        self.assertEqual(late, ["neons"])
        # and their range is a staged value, where every other one is a stored one
        self.assertEqual(bct.PARTS["neons"]["range"], (0xC1, 0xC1))
        self.assertEqual(bct.PARTS["vinyl"]["range"], (0x10, 0x1F))
        self.assertEqual(bct.PARTS["hood_scoop"]["range"], (0x0F, 0x1F))

    def test_a_choice_is_one_based_and_zero_is_unmodified(self):
        rom = part_rom(car=3, choice=0, first=100)       # reuse: writes pair 36
        table = bct.PART_TABLE
        at = table["start"] + 3 * table["record_size"] + (62 + 4) * 4
        blob = bytearray(rom)
        struct.pack_into("<2H", blob, at, 2, 100)        # vinyl choice 5 -> pair 66
        got = bct.part_choice(bytes(blob), 3, "vinyl", 5)
        self.assertEqual([(p["x"], p["y"]) for p in got], [(30, 161), (183, 161)])
        self.assertEqual(bct.part_choice(bytes(blob), 3, "vinyl", 0), [])

    def test_a_kind_or_a_choice_that_does_not_exist_is_refused(self):
        rom = part_rom()
        for kind, choice in (("wing", 1), ("vinyl", 43), ("vinyl", -1), ("neons", 7),
                             ("front_bumper", 13)):
            with self.assertRaises(ValueError):
                bct.part_choice(rom, 1, kind, choice)

    def test_dressing_refuses_before_it_reads(self):
        with self.assertRaises(ValueError):
            bct.dress_atlas(b"", 18)
        with self.assertRaises(ValueError):
            bct.dress_atlas(b"", 1, {"wing": 1})

    def test_parts_on_the_command_line(self):
        import extract_models
        self.assertIsNone(extract_models.parse_parts(None))
        self.assertEqual(extract_models.parse_parts(""), {})
        self.assertEqual(extract_models.parse_parts("vinyl=1, front_bumper=3"),
                         {"vinyl": 1, "front_bumper": 3})
        for bad in ("vinyl", "vinyl=x", "=3"):
            with self.assertRaises(ValueError):
                extract_models.parse_parts(bad)

    def test_tiles_of_one_size_make_a_sheet(self):
        red, blue = bytes([255, 0, 0, 255]) * 6, bytes([0, 0, 255, 255]) * 6
        width, height, sheet = bct.tile_sheet([red, blue, red], 3, 2, 2, gap=1)
        self.assertEqual((width, height), (7, 5))
        self.assertEqual(sheet[0:4], bytes([255, 0, 0, 255]))
        self.assertEqual(sheet[4 * 4:4 * 5], bytes([0, 0, 255, 255]))
        self.assertEqual(sheet[4 * 3:4 * 4], bytes(4))             # the gap
        self.assertEqual(sheet[4 * (3 * 7):4 * (3 * 7) + 4], bytes([255, 0, 0, 255]))
        with self.assertRaises(ValueError):
            bct.tile_sheet([red, blue[:-4]], 3, 2, 2)
        with self.assertRaises(ValueError):
            bct.tile_sheet([], 3, 2, 2)


class TestThePartProbe(unittest.TestCase):
    """Section 8dg: the arithmetic of scripts/probe_part_table.py."""

    @classmethod
    def setUpClass(cls):
        import probe_part_table
        cls.p = probe_part_table

    def test_the_walks_aim_at_every_kind_and_two_cars(self):
        walks = self.p.default_walks()
        aimed = {kind for walk in walks for kind in walk["parts"]}
        self.assertEqual(aimed, set(bct.PARTS))
        self.assertEqual({walk["garage_steps"] for walk in walks}, {0, 1})
        self.assertEqual(sorted({walk["rim"] for walk in walks}), [0, 1, 2, 7, 18])
        for walk in walks:
            for kind, choice in walk["parts"].items():
                self.assertLessEqual(choice, bct.PARTS[kind]["choices"])
        # the spoiler is walked to, and aims at nothing in the atlas
        spoiler = [w for w in walks if w["menu"] == "aero"
                   and w["entry"] == self.p.AERO.index("spoiler")]
        self.assertEqual([w["parts"] for w in spoiler], [{}])

    def test_a_staged_car_is_read_or_there_is_none(self):
        core = FakeCore()
        self.assertIsNone(self.p.staged(core))           # no atlas pointer
        core.poke(self.p.PLAYER_INDEX, struct.pack("<I", 1))
        core.poke(self.p.SLOT_CARS + 1, struct.pack("b", 14))
        core.poke(self.p.STAGED_ATLAS, struct.pack("<I", 0x02019510))
        core.poke(self.p.LIVERY_WORD, struct.pack("<I", 14))
        core.poke(0x02019510, bytes([7, 8]))
        now = self.p.staged(core)
        self.assertEqual((now["car"], now["livery_word"]), (14, 14))
        self.assertEqual(now["atlas"][:3], bytes([7, 8, 0]))
        self.assertIsNone(now["rim_block"])              # no car structure here
        core.poke(self.p.SLOT_CARS + 1, struct.pack("b", -1))
        self.assertIsNone(self.p.staged(core))

    def test_the_walks_add_up(self):
        def entry(car, away, outside, rim):
            return {"car": car, "bytes_unlike_the_model": away,
                    "bytes_unlike_the_stored_atlas_outside_the_wheels": outside,
                    "rim_asset_staged": rim}
        got = self.p.summarise([entry(14, 0, 1270, 154), entry(14, 0, 0, 155),
                                entry(1, 3, 99, None), {"staged": None}])
        self.assertEqual(got["walks"], 4)
        self.assertEqual(got["walks_that_staged_a_car"], 3)
        self.assertEqual(got["walks_the_model_reproduces_to_the_byte"], 2)
        self.assertEqual(got["walks_that_changed_the_atlas_outside_the_wheels"], 2)
        self.assertEqual(got["cars"], [1, 14])
        self.assertEqual(got["rim_assets_staged"], [154, 155])


@unittest.skipUnless(rom_available(), f"ROM not present at {ROM_PATH}")
class TestThePartTableOnTheCartridge(unittest.TestCase):
    """Section 8dg, against the ROM."""

    @classmethod
    def setUpClass(cls):
        import probe_part_table
        import probe_rim_blit
        cls.p = probe_part_table
        cls.r = probe_rim_blit
        cls.rom = ROM_PATH.read_bytes()

    def outside(self, car, parts, **kw):
        """Bytes a dressing changes outside the wheel squares."""
        plain, _ = bct.dress_atlas(self.rom, car, {}, rim=None, livery=False)
        dressed, info = bct.dress_atlas(self.rom, car, parts, rim=None, **kw)
        inside = self.r.squares(bct.rim_placement(self.rom, car)["wheels"])
        return sum(1 for i, (a, b) in enumerate(zip(plain, dressed))
                   if a != b and i not in inside), info

    def test_the_part_routines_are_the_ones_read(self):
        got = self.p.routines(self.rom)
        self.assertEqual(sorted(got), ["only", "paste", "set_up", "spare"])
        self.assertEqual(got["set_up"]["bytes"], 1696)

    def test_another_part_routine_is_refused(self):
        # a byte of each routine, a base, and a profile byte's number
        for at in (0x103A08, 0x1479FC, 0x147C0E, 0x147D1C, 0x1038C8, 0x10397E):
            other = bytearray(self.rom)
            other[at] ^= 1
            with self.assertRaises(ValueError):
                self.p.routines(bytes(other))

    def test_what_the_table_holds_kind_by_kind(self):
        got = self.p.table_census(self.rom)
        kinds = got["kinds"]
        self.assertEqual(kinds["vinyl"]["distinct_assets"], 69)
        self.assertEqual(kinds["vinyl"]["asset_classes"], [14, 15])
        self.assertEqual(kinds["vinyl"]["placements_nowhere"], 0)
        self.assertEqual(kinds["neons"]["distinct_assets"], 3)
        self.assertEqual(kinds["hood_scoop"]["distinct_assets"], 6)
        self.assertEqual(kinds["roof_scoop"]["distinct_assets"], 6)
        # bumpers and skirts are drawn per car: an asset each
        self.assertEqual(kinds["front_bumper"]["distinct_assets"],
                         kinds["front_bumper"]["placements_in_an_atlas"])
        self.assertEqual(kinds["front_bumper"]["placements_nowhere"], 72)
        self.assertEqual(got["liveries"]["0"]["assets"], [34, 35])
        self.assertEqual(got["liveries"]["7"]["assets"], [466])
        for car in ("0", "7"):
            self.assertEqual(got["liveries"][car]["placements_elsewhere_in_its_row"], 0)

    def test_seventy_two_vinyls_and_every_one_is_named(self):
        got = self.p.table_census(self.rom)
        self.assertEqual(got["vinyl_class_records"], 76)
        self.assertEqual(got["vinyls_of_the_first_census"], 66)
        self.assertEqual(got["vinyls_stored_raw"], [173, 179, 180, 904, 921, 929])
        self.assertEqual(got["vinyls_named_by_a_choice"], 69)
        self.assertEqual(got["vinyls_named_by_a_livery"], [34, 35, 466])
        self.assertEqual(got["vinyl_class_records_that_are_no_vinyl"],
                         [348, 349, 350, 932])
        self.assertEqual(got["vinyls_named_by_nothing"], [])
        names = bct.vinyl_names(self.rom)
        self.assertEqual(len(names), 72)
        self.assertEqual(names[173], ["vinyl 1"])
        self.assertEqual(names[34], ["car 0 livery"])

    def test_an_undressed_atlas_is_the_stored_one(self):
        plain, info = bct.dress_atlas(self.rom, 2, {}, rim=None)
        stored, _ = bct.build(self.rom, 0xD0, 0xC0, bct.CAR_STREAMS[2])
        self.assertEqual(plain, stored)
        self.assertEqual(info["drawn"], [])
        with_rim, _ = bct.dress_atlas(self.rom, 2)
        rimmed, _ = bct.rim_atlas(self.rom, 2, 0xD0, 0xC0)
        self.assertEqual(with_rim, rimmed)

    def test_each_kind_changes_what_the_garage_showed(self):
        # car 14, the garage's second car: the byte counts EXP-0015 read in
        # the staged atlas, outside the wheels, each reproduced to the byte
        for parts, expected in (({"front_bumper": 1}, 1270), ({"front_bumper": 2}, 1444),
                                ({"rear_bumper": 1}, 1964), ({"side_skirt": 1}, 2797),
                                ({"hood_scoop": 1}, 621), ({"roof_scoop": 1}, 539),
                                ({"vinyl": 1}, 2560), ({"vinyl": 2}, 2024),
                                ({"vinyl": 4}, 3108), ({"vinyl": 42}, 1276),
                                ({"neons": 1}, 1244)):
            changed, info = self.outside(14, parts)
            self.assertEqual(changed, expected, parts)
            self.assertEqual(len(info["drawn"]), 1)

    def test_a_vinyl_goes_on_paint_only(self):
        payload, _ = nfs_lzss.decode(self.rom, bct.CAR_STREAMS[14])
        plain, _ = bct.dress_atlas(self.rom, 14, {}, rim=None)
        dressed, _ = bct.dress_atlas(self.rom, 14, {"vinyl": 1}, rim=None)
        under = {payload[i] for i, (a, b) in enumerate(zip(plain, dressed)) if a != b}
        self.assertTrue(under <= set(range(0x01, 0x10)), sorted(under))

    def test_the_neons_are_drawn_where_the_atlas_was_one_value(self):
        plain, _ = bct.dress_atlas(self.rom, 14, {}, rim=None)
        dressed, info = bct.dress_atlas(self.rom, 14, {"neons": 1}, rim=None)
        changed = [i for i, (a, b) in enumerate(zip(plain, dressed)) if a != b]
        self.assertEqual({plain[i] for i in changed}, {0xC1})
        self.assertEqual({dressed[i] for i in changed}, {0x9B, 0x9C, 0x9D, 0x9E, 0x9F})
        # one strip sits on the atlas's last rows and runs past its end
        self.assertGreater(info["texels_past_the_atlas"], 0)

    def test_parts_are_drawn_in_the_set_up_s_order(self):
        _, info = bct.dress_atlas(self.rom, 14, {"neons": 1, "roof_scoop": 2, "vinyl": 3,
                                                  "front_bumper": 4}, rim=None)
        self.assertEqual([d["kind"] for d in info["drawn"]],
                         ["front_bumper", "vinyl", "roof_scoop", "neons"])
        self.assertEqual([d["pair"] for d in info["drawn"]], [3, 64, 56, 61])

    def test_two_cars_take_no_parts_and_wear_a_livery(self):
        changed, info = self.outside(0, {})
        self.assertEqual(changed, 1703)       # what EXP-0014's drag race could not explain
        self.assertEqual(info["drawn"], [{"kind": "livery", "pair": 0}])
        changed, info = self.outside(7, {})
        self.assertGreater(changed, 0)
        self.assertEqual([d["pair"] for d in info["drawn"]], [24, 25])
        changed, _ = self.outside(0, {}, livery=False)
        self.assertEqual(changed, 0)
        with self.assertRaises(ValueError):
            bct.dress_atlas(self.rom, 0, {"vinyl": 1})
        with self.assertRaises(ValueError):
            bct.dress_atlas(self.rom, 7, {"front_bumper": 1})

    def test_the_report_names_every_choice_of_every_car(self):
        got = bct.part_table_report(self.rom)
        self.assertEqual(len(got["cars"]), 18)
        self.assertEqual([c["car"] for c in got["cars"] if not c["takes_parts"]], [0, 7])
        car = got["cars"][14]
        self.assertEqual({k: len(v) for k, v in car["parts"].items()},
                         {k: p["choices"] for k, p in bct.PARTS.items()})
        self.assertEqual(car["parts"]["front_bumper"][0][0],
                         {"x": 207, "y": 22, "asset_id": 294})
        self.assertEqual(got["kinds"]["vinyl"]["pairs"], [62, 103])
        self.assertEqual(got["rims"]["pairs"], [36, 54])

    @unittest.skipUnless(CAPTURE.with_name("gameplay_settle.palette.bin").is_file(),
                         "palette not present")
    def test_a_model_s_texture_can_wear_parts(self):
        import extract_models
        palette = CAPTURE.with_name("gameplay_settle.palette.bin")
        cars = extract_models.read_cars(self.rom)
        dressed = extract_models.load_native_texture(
            self.rom, palette, 0xD0, 0xC0, cars[14], rims=True, parts={"vinyl": 1})
        self.assertEqual([d["kind"] for d in dressed.extras["parts"]], ["vinyl"])
        self.assertEqual(dressed.extras["rims"]["asset_id"], 154)
        plain = extract_models.load_native_texture(self.rom, palette, 0xD0, 0xC0,
                                                   cars[14], rims=True)
        changed = sum(1 for i in range(0, len(plain.rgba), 4)
                      if plain.rgba[i:i + 4] != dressed.rgba[i:i + 4])
        # 2,560 outside the wheels; a few more show through the rim's gaps
        self.assertTrue(2000 < changed <= 2600, changed)
        # car 0 is given the same parts and wears its livery instead
        livery = extract_models.load_native_texture(
            self.rom, palette, 0xD0, 0xC0, cars[0], parts={"vinyl": 1})
        self.assertEqual([d["kind"] for d in livery.extras["parts"]], ["livery"])


def colour_rom(track_key=0x0D10, bank_change=None, neon_change=None) -> bytes:
    """A blank image with a garage palette, five track banks and six neons."""
    table, neon = bct.VINYL_PALETTE, bct.NEON_TABLE
    rom = bytearray(table["track_palette"] + table["track_banks"] * table["bank_bytes"])
    colours = [0x0100 + k for k in range(table["entries"])]
    first = 2 * table["first_entry"]
    struct.pack_into(f"<{table['entries']}H", rom, table["garage_palette"] + first, *colours)
    for bank in range(table["track_banks"]):
        other = list(colours)
        other[0] = track_key                              # a key may differ
        if bank_change and bank_change[0] == bank:
            other[bank_change[1]] = bank_change[2]
        struct.pack_into(f"<{table['entries']}H", rom,
                         table["track_palette"] + bank * table["bank_bytes"] + first, *other)
    for k in range(neon["count"]):
        record = [neon["filler"]] * neon["first_halfword"] + [0x0200 + 16 * k + s
                                                              for s in range(5)]
        if neon_change and neon_change[0] == k:
            record[neon_change[1]] = neon_change[2]
        struct.pack_into("<16H", rom, neon["start"] + k * neon["record_size"], *record)
    return bytes(rom)


class TestTheColours(unittest.TestCase):
    """Section 8dh: a vinyl's colours and the neons', from the cartridge."""

    def test_the_vinyl_colours_are_the_garage_palette_s(self):
        got = bct.vinyl_palette(colour_rom())
        self.assertEqual(got, [0x0100 + k for k in range(32)])
        # a key may differ from one palette to another: it is never drawn
        self.assertEqual(bct.vinyl_palette(colour_rom(track_key=0x7FFF)), got)

    def test_palettes_that_disagree_on_a_colour_are_refused(self):
        with self.assertRaises(ValueError):
            bct.vinyl_palette(colour_rom(bank_change=(3, 5, 0x0001)))
        with self.assertRaises(ValueError):          # the high ramp too
            bct.vinyl_palette(colour_rom(bank_change=(0, 31, 0x0001)))
        with self.assertRaises(ValueError):          # no palette there at all
            bct.vinyl_palette(bytes(0x1000))
        blob = bytearray(colour_rom())               # not a colour
        struct.pack_into("<H", blob, bct.VINYL_PALETTE["garage_palette"] + 2 * 0xE5, 0x8123)
        with self.assertRaises(ValueError):
            bct.vinyl_palette(bytes(blob))

    def test_six_neon_colours_of_five_shades(self):
        got = bct.neon_ramps(colour_rom())
        self.assertEqual([n["colour"] for n in got], [1, 2, 3, 4, 5, 6])
        self.assertEqual(got[0]["shades"], [0x0200, 0x0201, 0x0202, 0x0203, 0x0204])
        self.assertEqual(got[5]["shades"][0], 0x0250)
        self.assertEqual(got[2]["name_key"], "TEXT_UGNEON3")
        self.assertEqual(got[1]["record_offset"], 0x1F2958)

    def test_what_is_not_a_neon_record_is_refused(self):
        with self.assertRaises(ValueError):          # the filler is not there
            bct.neon_ramps(colour_rom(neon_change=(4, 3, 0x1234)))
        with self.assertRaises(ValueError):          # a shade that is no colour
            bct.neon_ramps(colour_rom(neon_change=(0, 12, 0x8000)))
        with self.assertRaises(ValueError):
            bct.neon_ramps(bytes(0x1000))

    def test_a_palette_takes_the_cartridge_s_entries(self):
        rom = colour_rom()
        grey = [(9, 9, 9, 255)] * 256
        plain = bct.with_cartridge_colours(grey, rom)
        self.assertEqual(plain[0xE1], bct.bgr555_rgba(0x0101))
        self.assertEqual(plain[0xFF], bct.bgr555_rgba(0x011F))
        self.assertEqual(plain[0x9A], (9, 9, 9, 255))          # not theirs
        self.assertEqual(plain[0xDF], (9, 9, 9, 255))
        # no neons: five zeros, as the game leaves them
        self.assertEqual(plain[0x9B:0xA0], [(0, 0, 0, 255)] * 5)
        lit = bct.with_cartridge_colours(grey, rom, 2)
        self.assertEqual(lit[0x9B:0xA0],
                         [bct.bgr555_rgba(0x0210 + s) for s in range(5)])
        self.assertEqual(grey[0xE1], (9, 9, 9, 255))            # a copy, not the list
        with self.assertRaises(ValueError):
            bct.with_cartridge_colours(grey, rom, 7)
        with self.assertRaises(ValueError):
            bct.with_cartridge_colours(grey[:255], rom)

    def test_every_neon_colour_draws_the_same_pair(self):
        self.assertEqual({bct.part_pair("neons", c) for c in range(1, 7)}, {61})
        self.assertEqual(bct.part_pair("vinyl", 5), 66)
        self.assertEqual(bct.part_pair("front_bumper", 12), 11)
        for kind, choice in (("neons", 0), ("neons", 7), ("vinyl", 43)):
            with self.assertRaises(ValueError):
                bct.part_pair(kind, choice)

    def test_the_colour_readings_add_up(self):
        import probe_part_table as p

        def reading(screen, step, unlike, byte, record, zero, tint=("0x4DC5", "0x4DC5")):
            return {"screen": screen, "step": step,
                    "vinyl_entries_unlike_the_cartridge": unlike, "neon_byte": byte,
                    "neon_record_shown": record, "neon_entries_are_zero": zero,
                    "tint_entries_bgr555": list(tint)}
        got = p.summarise_colours([
            reading("vinyls", 0, [], 0, 1, False),
            reading("vinyls", 1, ["0xE3"], 0, None, True),
            reading("neons", 1, [], 1, 1, False),
            reading("neons", 2, [], 2, 3, False),               # the wrong record
            reading("tints", 1, [], 0, None, True, ("0x1671", "0x1671")),
            reading("tints", 2, [], 0, None, True, ("0x14B3", "0x0001")),
        ])
        self.assertEqual(got["readings"], 6)
        self.assertEqual(got["readings_with_the_cartridge_s_vinyl_colours"], 5)
        self.assertEqual(got["neon_steps_where_the_record_is_the_byte_s"], 1)
        self.assertEqual(got["readings_without_neons"], 4)
        self.assertEqual(got["of_them_with_five_zeros"], 3)
        self.assertEqual(got["of_them_before_any_press"], 1)
        self.assertEqual(got["tint_steps_where_both_entries_agree"], 1)
        self.assertEqual(got["tint_colours_seen"], ["0x0001", "0x1671"])

    def test_a_captured_palette_is_held_against_the_cartridge(self):
        import tempfile
        import probe_part_table as p
        rom = colour_rom()
        entries = [0] * 256
        entries[0xE0:0x100] = [0x0100 + k for k in range(32)]
        entries[0xE0] = 0x7777                                  # another key
        entries[0x9B:0xA0] = [0x0220 + s for s in range(5)]     # neon colour 3
        with tempfile.TemporaryDirectory() as folder:
            good = Path(folder) / "palette.bin"
            good.write_bytes(struct.pack("<256H", *entries))
            got = p.capture_colours(rom, good)
            self.assertEqual(got["vinyl_entries_unlike_the_cartridge"], ["0xE0"])
            self.assertEqual(got["neon_record_it_holds"], 3)
            short = Path(folder) / "short.bin"
            short.write_bytes(bytes(100))
            with self.assertRaises(SystemExit):
                p.capture_colours(rom, short)


@unittest.skipUnless(rom_available(), f"ROM not present at {ROM_PATH}")
class TestTheColoursOnTheCartridge(unittest.TestCase):
    """Section 8dh, against the ROM."""

    @classmethod
    def setUpClass(cls):
        import probe_part_table
        cls.p = probe_part_table
        cls.rom = ROM_PATH.read_bytes()

    def test_thirty_colours_in_six_palettes_that_differ_by_a_key(self):
        got = self.p.colour_census(self.rom)
        self.assertEqual(got["palettes_holding_them"], 6)
        self.assertEqual(got["entries_that_differ_between_palettes"], ["0xE0"])
        self.assertEqual(got["distinct_vinyl_colours"], 30)
        self.assertEqual(got["vinyl_colours_bgr555"][1], "0x0F9A")
        self.assertEqual(got["vinyl_colours_bgr555"][31], "0x20E8")

    def test_six_neons_after_the_paints_and_then_filler(self):
        got = self.p.colour_census(self.rom)
        self.assertEqual(len(got["neon_colours"]), 6)
        self.assertEqual(got["neon_colours"][0]["shades_bgr555"],
                         ["0x0120", "0x0240", "0x0B22", "0x2BCA", "0x5FF7"])
        self.assertTrue(got["record_after_the_neons_is_filler"])
        # the table begins where the 48 paints end
        paints = bct.PAINT_TABLE
        self.assertEqual(paints["start"] + paints["count"] * paints["record_size"],
                         bct.NEON_TABLE["start"])
        # five shades, each brighter than the last
        for neon in bct.neon_ramps(self.rom):
            light = [(v & 31) + ((v >> 5) & 31) + ((v >> 10) & 31) for v in neon["shades"]]
            self.assertEqual(light, sorted(light), neon["colour"])
        names = __import__("extract_strings").string_table(self.rom)["strings"]
        self.assertEqual(names["TEXT_UGNEON6"]["value"], "NEONS 6")
        self.assertNotIn("TEXT_UGNEON7", names)

    def test_the_colour_routines_are_the_ones_read(self):
        got = self.p.colour_routines(self.rom)
        self.assertEqual(sorted(got), ["car_colours", "neon_byte"])
        for at in (0x104390, 0x102EA2, self.p.NEON_LITERAL):
            other = bytearray(self.rom)
            other[at] ^= 1
            with self.assertRaises(ValueError):
                self.p.colour_routines(bytes(other))

    def test_every_neon_colour_is_the_same_atlas(self):
        one, _ = bct.dress_atlas(self.rom, 14, {"neons": 1}, rim=None)
        for colour in (2, 6):
            other, info = bct.dress_atlas(self.rom, 14, {"neons": colour}, rim=None)
            self.assertEqual(other, one)
            self.assertEqual(info["drawn"], [{"kind": "neons", "choice": colour,
                                              "pair": 61}])
        with self.assertRaises(ValueError):
            bct.dress_atlas(self.rom, 14, {"neons": 7})

    @unittest.skipUnless(CAPTURE.with_name("gameplay_settle.palette.bin").is_file(),
                         "palette not present")
    def test_a_race_s_palette_already_held_these_colours(self):
        palette_file = CAPTURE.with_name("gameplay_settle.palette.bin")
        got = self.p.capture_colours(self.rom, palette_file)
        # which is why the vinyls exported before this section keep their look
        self.assertEqual(got["vinyl_entries_unlike_the_cartridge"], ["0xE0"])
        self.assertEqual(got["neon_record_it_holds"], 1)
        captured = bct.load_palette(palette_file)
        ours = bct.with_cartridge_colours(captured, self.rom, 1)
        self.assertEqual([k for k in range(256) if ours[k] != captured[k]], [0xE0])


def tint_rom(colour=0x2207) -> bytes:
    """colour_rom with a sine table and 48 paint records whose halfword 12 is set."""
    blob = bytearray(colour_rom())
    table = bct.SINE_TABLE
    blob.extend(bytes(table["start"] + 2 * table["entries"] - len(blob)))
    struct.pack_into(f"<{table['entries']}h", blob, table["start"], *sine_for_tests())
    paints = bct.PAINT_TABLE
    for record in range(paints["count"]):
        struct.pack_into("<H", blob, paints["start"] + record * paints["record_size"]
                         + 2 * bct.TINT["halfword"], colour + record)
    return bytes(blob)


class TestTheTint(unittest.TestCase):
    """Section 8dj: the glass is one colour, scaled by where the car points."""

    def test_a_sine_becomes_a_brightness_between_two_bounds(self):
        self.assertEqual(bct.tint_factor(16384), 28)        # 32, held at the top
        self.assertEqual(bct.tint_factor(0), 16)            # 0, held at the bottom
        self.assertEqual(bct.tint_factor(11585), 22)        # an eighth of a turn
        # the shift is arithmetic: a negative sine rounds away from zero
        self.assertEqual(bct.tint_factor(-11585), 23)
        self.assertEqual(bct.tint_factor(-1), 16)
        self.assertEqual(bct.tint_factor(-16384), 28)

    def test_one_colour_two_entries_sine_and_cosine(self):
        rom = tint_rom(0x2207)                 # red 7, green 16, blue 8
        sine = bct.sine_table(rom)
        # heading 0: sine 0, cosine 1 -- 0xC0 at the lower bound, 0xD0 at the upper
        low, high = bct.tint_colours(rom, 0, 0, sine)
        self.assertEqual(low, (7 * 8 * 16 >> 8) | (16 * 8 * 16 >> 8) << 5
                         | (8 * 8 * 16 >> 8) << 10)
        self.assertEqual(high, (7 * 8 * 28 >> 8) | (16 * 8 * 28 >> 8) << 5
                         | (8 * 8 * 28 >> 8) << 10)
        # a quarter turn on, they change places
        self.assertEqual(bct.tint_colours(rom, 0, bct.TURN // 4, sine), (high, low))
        # the tint's number picks the record
        self.assertEqual(bct.tint_source(rom, 5), 0x2207 + 5)
        self.assertNotEqual(bct.tint_colours(rom, 5, 0, sine), (low, high))

    def test_a_tint_that_is_no_paint_is_refused(self):
        rom = tint_rom()
        for tint in (-1, bct.PAINT_TABLE["count"]):
            with self.assertRaises(ValueError):
                bct.tint_source(rom, tint)
            with self.assertRaises(ValueError):
                bct.tint_colours(rom, tint, 0, bct.sine_table(rom))

    def test_a_palette_takes_a_tint_at_two_entries_only(self):
        rom = tint_rom()
        grey = [(9, 9, 9, 255)] * 256
        plain = bct.with_cartridge_colours(grey, rom)
        tinted = bct.with_cartridge_colours(grey, rom, tint=3, angle=0)
        self.assertEqual([k for k in range(256) if plain[k] != tinted[k]], [0xC0, 0xD0])
        low, high = bct.tint_colours(rom, 3, 0, bct.sine_table(rom))
        self.assertEqual((tinted[0xC0], tinted[0xD0]),
                         (bct.bgr555_rgba(low), bct.bgr555_rgba(high)))
        self.assertEqual(plain[0xC0], (9, 9, 9, 255))       # no tint asked: untouched
        with self.assertRaises(ValueError):
            bct.with_cartridge_colours(grey, rom, tint=48)

    def test_the_tint_readings_add_up(self):
        import probe_part_table as p

        def reading(step, tint, same, ok, angle=10247, slot=None):
            pair = ["0x1671", "0x1671"] if same else ["0x1671", "0x14B3"]
            return {"step": step, "tint": tint, "slot_tint": tint if slot is None else slot,
                    "view_angle": angle, "entries_bgr555": pair, "as_the_rule_says": ok}
        got = p.summarise_tints([reading(0, 0, True, True), reading(1, 1, True, True),
                                 reading(2, 2, False, False), reading(3, 2, True, True)])
        self.assertEqual(got["readings"], 4)
        self.assertEqual(got["readings_as_the_rule_says"], 3)
        self.assertEqual(got["tints_seen"], 3)
        self.assertEqual(got["first_and_last_tint"], [0, 2])
        self.assertTrue(got["the_list_steps_by_one_and_stops"])
        self.assertEqual(got["readings_where_both_entries_agree"], 3)
        self.assertTrue(got["slot_byte_follows"])
        skipped = p.summarise_tints([reading(0, 0, True, True), reading(1, 2, True, True)])
        self.assertFalse(skipped["the_list_steps_by_one_and_stops"])
        other = p.summarise_tints([reading(0, 0, True, True, slot=5)])
        self.assertFalse(other["slot_byte_follows"])


@unittest.skipUnless(rom_available(), f"ROM not present at {ROM_PATH}")
class TestTheTintOnTheCartridge(unittest.TestCase):
    """Section 8dj, against the ROM."""

    @classmethod
    def setUpClass(cls):
        import probe_part_table
        cls.p = probe_part_table
        cls.rom = ROM_PATH.read_bytes()
        cls.sine = bct.sine_table(cls.rom)

    def test_the_tint_routine_is_the_one_read(self):
        got = self.p.tint_routine(self.rom)
        self.assertEqual((got["tints"], got["source_halfword"], got["profile_byte"]),
                         (48, 12, 8))
        self.assertEqual(got["factor_bounds"], [16, 28])
        for at in (0x100312, self.p.TINT_TABLE_LITERAL, self.p.TINT_PROFILE_READ):
            other = bytearray(self.rom)
            other[at] ^= 1
            with self.assertRaises(ValueError):
                self.p.tint_routine(bytes(other))

    def test_the_garage_s_tints_as_they_were_read(self):
        # EXP-0018: the ACCESSORIES screens hold this angle, and palette RAM
        # held these colours, in both entries, for the first seven tints
        seen = [0x4DC5, 0x1671, 0x14B3, 0x1553, 0x166C, 0x4CB1, 0x2665]
        for tint, colour in enumerate(seen):
            self.assertEqual(bct.tint_colours(self.rom, tint, bct.GARAGE_TINT_ANGLE,
                                              self.sine), (colour, colour), tint)
        self.assertEqual(bct.tint_colours(self.rom, 47, bct.GARAGE_TINT_ANGLE, self.sine),
                         (0x31E7, 0x31E7))
        # both factors are 23 there: the angle is in the third quadrant
        self.assertEqual(bct.tint_factor(bct._sine(self.sine, bct.GARAGE_TINT_ANGLE)), 23)

    def test_untinted_glass_at_a_quarter_turn_is_what_another_screen_held(self):
        # the VINYLS screen held 5E27 and 3544 in the two entries: tint 0 with
        # the factors at their two bounds, the sine at its top
        self.assertEqual(bct.tint_colours(self.rom, 0, bct.TURN // 4, self.sine),
                         (0x5E27, 0x3544))
        self.assertEqual(bct.tint_source(self.rom, 0), 0x6E88)

    def test_a_tint_is_not_its_paint_s_first_halfword(self):
        paints = bct.paint_ramps(self.rom)
        for tint in range(len(paints)):
            self.assertEqual(bct.tint_source(self.rom, tint), paints[tint]["shades"][11])
        self.assertNotEqual(bct.tint_source(self.rom, 1), paints[1]["leading_halfword"])

    @unittest.skipUnless(CAPTURE.with_name("gameplay_settle.palette.bin").is_file(),
                         "palette not present")
    def test_a_model_s_texture_can_wear_a_tint(self):
        import extract_models
        palette = CAPTURE.with_name("gameplay_settle.palette.bin")
        car = extract_models.read_cars(self.rom)[14]
        plain = extract_models.load_native_texture(self.rom, palette, 0xD0, 0xC0, car,
                                                   parts={})
        tinted = extract_models.load_native_texture(self.rom, palette, 0xD0, 0xC0, car,
                                                    parts={"tint": 2})
        self.assertEqual(tinted.extras["parts"], [])          # a tint is no paste
        atlas, _ = bct.dress_atlas(self.rom, 14, {}, rim=None)
        changed = {i // 4 for i, (a, b) in enumerate(zip(plain.rgba, tinted.rgba))
                   if a != b}
        self.assertTrue(changed)
        self.assertTrue({atlas[i] for i in changed} <= {0xC0, 0xD0})


class TestBackdropConstants(unittest.TestCase):
    def test_image_geometry(self):
        self.assertEqual(bct.GARAGE_BACKDROP["start"], 0x37A93C)
        self.assertEqual(bct.GARAGE_BACKDROP["end"], 0x38A93C)
        self.assertEqual(bct.GARAGE_BACKDROP["column_bytes"], 128)
        self.assertEqual(bct.GARAGE_BACKDROP["columns"], 512)

    def test_the_columns_tile_the_region_exactly(self):
        t = bct.GARAGE_BACKDROP
        self.assertEqual(t["start"] + t["columns"] * t["column_bytes"], t["end"])


@unittest.skipUnless(rom_available(), f"ROM not present at {ROM_PATH}")
class TestBackdropAgainstRom(unittest.TestCase):
    """0x37A93C is the garage backdrop panorama.

    It was read first as a per-face attribute array, then as a table of
    shading ramps. Both are withdrawn: EXP-0003 part three writes a ramp into
    one 128-byte group and finds it on screen as a vertical run, which makes
    the group a texel COLUMN and the 128-byte period the image's height.
    """

    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()
        cls.columns = bct.garage_backdrop(cls.rom)

    def test_column_count_and_height(self):
        self.assertEqual(len(self.columns), 512)
        self.assertTrue(all(len(c) == 128 for c in self.columns))

    def test_the_period_is_the_column_height(self):
        # 128 must dominate every other candidate period. Under the old
        # reading this said "the rows are 128 wide"; it says the same bytes
        # are 128 TALL, which is why neighbouring groups are so alike.
        a = bct.GARAGE_BACKDROP["start"]
        b = bct.GARAGE_BACKDROP["end"]

        def agree(p):
            return sum(1 for i in range(a, b - p) if self.rom[i] == self.rom[i + p]) / (b - a - p)

        self.assertGreater(agree(128), 0.6)
        for p in (32, 64, 96, 160, 192):
            self.assertLess(agree(p), 0.2, f"period {p}")

    def test_columns_start_and_end_on_one_index(self):
        # The top and the bottom of the panorama are both unlit, so a column
        # closes on the index it opened with. Read as rows this had looked
        # like a ramp traversed cyclically.
        closed = sum(1 for c in self.columns if c[0] == c[-1])
        self.assertGreater(closed, 400)

    def test_each_column_draws_on_a_small_alphabet(self):
        # A floor photograph quantised to a shared 256-colour palette: 107
        # indices over the whole image, under 17 in any one column.
        per_column = [len(set(c)) for c in self.columns]
        self.assertLess(sum(per_column) / len(per_column), 20)
        alphabet = {v for c in self.columns for v in c}
        for v in (0x68, 0x98, 0x63, 0x97, 0x8C):
            self.assertIn(v, alphabet)

    def test_the_panorama_is_two_similar_halves(self):
        same = sum(1 for k in range(256) if self.columns[k] == self.columns[k + 256])
        self.assertGreater(same, 100, "the two 256-column halves repeat the same ground")

    def test_neighbouring_columns_are_alike(self):
        # Adjacent columns of a photograph differ far less than columns picked
        # at random from it; a table of independent ramps need not.
        def dist(i, j):
            return sum(a != b for a, b in zip(self.columns[i], self.columns[j]))

        near = sum(dist(k, k + 1) for k in range(0, 255)) / 255
        far = sum(dist(k, k + 97) for k in range(0, 255)) / 255
        self.assertLess(near, far * 0.75, f"adjacent {near:.1f} vs distant {far:.1f}")

    def test_the_first_column_the_garage_draws(self):
        # EXP-0003 part two bisected the region to group 8 with the game
        # running and read that as "the surface samples row 8". Part three
        # shows what group 8 really is: the first texel COLUMN of the
        # backdrop that is not clipped off the right edge of the screen.
        column = self.columns[8]
        runs = [column[0]]
        for v in column[1:]:
            if v != runs[-1]:
                runs.append(v)
        self.assertGreater(len(runs), 8, "a dithered floor alternates between neighbours")
        self.assertEqual(column[0], column[-1], "top and bottom of the panorama are both unlit")
        self.assertLess(sum(a != b for a, b in zip(column, self.columns[9])), 64,
                        "column 9 is the same ground one texel along")


class TestDecalConstants(unittest.TestCase):
    def test_the_two_ramp_bases(self):
        self.assertEqual(bct.DECAL_RAMP_BASES, (0xE0, 0xF0))
        self.assertEqual(bct.DECAL_SHADES, 16)

    def test_the_ramps_do_not_overlap_the_body_ramps(self):
        # The car body is based at 0xC0; a vinyl ramp must start above it.
        for base in bct.DECAL_RAMP_BASES:
            self.assertGreaterEqual(base, 0xE0)
            self.assertLessEqual(base + bct.DECAL_SHADES, 0x100)

    def test_shade_zero_is_written_transparent(self):
        palette = [(1, 2, 3, 255)] * 256
        rgba = bct.decal_rgba(bytes([0xE0, 0xE1]), 0xE0, palette)
        self.assertEqual(rgba[3], 0)        # shade 0 -> alpha 0
        self.assertEqual(rgba[7], 255)      # shade 1 -> opaque
        self.assertEqual(rgba[4:7], bytes((1, 2, 3)))

    def test_rgba_is_four_bytes_per_texel(self):
        palette = [(0, 0, 0, 255)] * 256
        self.assertEqual(len(bct.decal_rgba(bytes([0xF0] * 7), 0xF0, palette)), 28)


@unittest.skipUnless(rom_available(), f"ROM not present at {ROM_PATH}")
class TestDecalsAgainstRom(unittest.TestCase):
    """The vinyls, found by their encoding rather than by a list of ids."""

    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()
        cls.decals = bct.decal_assets(cls.rom)

    def test_how_many_and_on_which_ramp(self):
        self.assertEqual(len(self.decals), 66)
        low = sum(1 for d in self.decals if d["ramp_base"] == 0xE0)
        self.assertEqual((low, len(self.decals) - low), (40, 26))

    def test_no_vinyl_mixes_the_two_ramps(self):
        # decal_assets picks one base per asset; this re-checks it on the body.
        for d in self.decals:
            payload, _ = nfs_lzss.decode(self.rom, d["offset"])
            body = payload[:d["width"] * (d["height"] - 1)]
            self.assertTrue(all(d["ramp_base"] <= v < d["ramp_base"] + 16 for v in body),
                            d["id"])

    def test_every_one_is_mostly_empty(self):
        # Shade 0 is the empty area; a vinyl is a shape on a blank field.
        for d in self.decals:
            share = d["shade_counts"][0] / max(1, sum(d["shade_counts"]))
            self.assertGreater(share, 0.3, d["id"])

    def test_the_overrun_is_confined_to_the_final_row(self):
        # Accepted on this basis, so it is asserted rather than assumed.
        self.assertTrue(all(d["overrun_bytes"] <= d["width"] for d in self.decals))

    def test_the_three_observed_in_the_game_are_present(self):
        # EXP-0003 part five matched these in EWRAM on the VINYLS screen.
        found = {d["id"]: d for d in self.decals}
        for asset_id, offset, ramp in ((174, 0x022D55C, 0xE0), (177, 0x022DDC0, 0xE0),
                                       (183, 0x022F24C, 0xF0)):
            self.assertIn(asset_id, found)
            self.assertEqual(found[asset_id]["offset"], offset)
            self.assertEqual(found[asset_id]["ramp_base"], ramp)


class TestPaintTable(unittest.TestCase):
    def test_geometry(self):
        # Corrected: six records sit before the address this was first bounded
        # at, and 48 is what makes the ramps and the names match one to one.
        t = bct.PAINT_TABLE
        self.assertEqual(t["start"], 0x1F2338)
        self.assertEqual(t["record_size"], 0x20)
        self.assertEqual(t["count"], 48)
        self.assertEqual(t["shades"], 15)

    def test_the_ramp_sits_above_the_fixed_base(self):
        # base_lo is the constant 0xD0; the paint fills the fifteen entries
        # above it, and leaves the entry at the base alone.
        self.assertEqual(bct.DEFAULT_BASE_LO, 0xD0)
        self.assertEqual(bct.PAINT_TABLE["first_shade_entry"], bct.DEFAULT_BASE_LO + 1)
        last = bct.PAINT_TABLE["first_shade_entry"] + bct.PAINT_TABLE["shades"] - 1
        self.assertEqual(last, 223)

    def test_a_record_is_one_leading_halfword_plus_the_shades(self):
        t = bct.PAINT_TABLE
        self.assertEqual(t["record_size"], 2 * (1 + t["shades"]) + 0)


@unittest.skipUnless(rom_available(), f"ROM not present at {ROM_PATH}")
class TestPaintRampsAgainstRom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()
        cls.ramps = bct.paint_ramps(cls.rom)

    def test_how_many_and_how_wide(self):
        self.assertEqual(len(self.ramps), 48)
        self.assertTrue(all(len(r["shades"]) == 15 for r in self.ramps))

    def test_every_value_is_a_bgr555_colour(self):
        for r in self.ramps:
            for v in r["shades"] + [r["leading_halfword"]]:
                self.assertLess(v, 0x8000, r["index"])

    def test_every_ramp_runs_from_light_to_dark(self):
        def lum(v):
            return (v & 31) + ((v >> 5) & 31) + ((v >> 10) & 31)
        for r in self.ramps:
            vals = [lum(v) for v in r["shades"]]
            rises = sum(1 for a, b in zip(vals, vals[1:]) if b > a)
            self.assertLessEqual(rises, 1, r["index"])
            self.assertGreater(vals[0] - vals[-1], 15, r["index"])

    def test_the_three_matched_in_the_game(self):
        # EXP-0003 part six: PAINTS steps 0, 2, 4 matched records 6, 8, 10 --
        # the screen opens on the car's installed paint, not on record 0.
        for index, offset in ((6, 0x01F23F8), (8, 0x01F2438), (10, 0x01F2478)):
            self.assertEqual(self.ramps[index]["record_offset"], offset)


class TestPaintNames(unittest.TestCase):
    def test_the_key_template_numbers_from_one(self):
        t = bct.PAINT_TABLE
        self.assertEqual(t["name_key"].format(n=1), "TEXT_UGBODY_PAINTS1")
        self.assertEqual(t["count"], 48)
        self.assertEqual(t["start"], 0x1F2338)
        self.assertEqual(t["start"] + t["count"] * t["record_size"], 0x1F2938)


@unittest.skipUnless(rom_available(), f"ROM not present at {ROM_PATH}")
class TestStringTableAgainstRom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import extract_strings
        cls.mod = extract_strings
        cls.rom = ROM_PATH.read_bytes()
        cls.table = extract_strings.string_table(cls.rom)

    def test_the_key_offset_is_measured_and_is_the_key_count(self):
        self.assertEqual(self.table["keys"], 861)
        self.assertEqual(self.table["key_offset"], self.table["keys"])
        self.assertEqual(self.table["entries"], 4305)

    def test_a_key_that_names_its_own_value(self):
        self.assertEqual(self.table["strings"]["TEXT_ACCELERATION"]["value"], "ACCELERATION")

    def test_there_are_as_many_paint_names_as_records(self):
        names = self.mod.paint_names(self.rom)
        self.assertEqual(len(names), bct.PAINT_TABLE["count"])
        self.assertTrue(all(n for n in names))

    def test_the_three_matched_in_the_game(self):
        # EXP-0003 part six: PAINTS steps 0, 2, 4 were records 6, 8, 10.
        names = self.mod.paint_names(self.rom)
        self.assertEqual(names[6], "Green Blue")
        self.assertEqual(names[8], "Blue")
        self.assertEqual(names[10], "Slate Blue")

    def test_every_record_is_named(self):
        ramps = bct.paint_ramps(self.rom)
        names = self.mod.paint_names(self.rom)
        for r in ramps:
            self.assertEqual(r["name_key"], f"TEXT_UGBODY_PAINTS{r['index'] + 1}")
            self.assertIn(r["name_key"], self.table["strings"])
            self.assertEqual(self.table["strings"][r["name_key"]]["value"], names[r["index"]])


@unittest.skipUnless(rom_available(), f"ROM not present at {ROM_PATH}")
class TestCarNamesFromTheStringTable(unittest.TestCase):
    """Car k carries TEXT_CARNAME<k+1> -- the same numbering as the paints."""

    @classmethod
    def setUpClass(cls):
        import extract_strings
        cls.rom = ROM_PATH.read_bytes()
        cls.names = extract_strings.car_names(cls.rom)

    def test_one_name_per_car(self):
        self.assertEqual(len(self.names), 18)
        self.assertTrue(all(n for n in self.names))

    def test_the_two_observed_in_the_garage(self):
        # EXP-0003 read these captions off the screen before the string table
        # was known, so they are an independent check on the +1 numbering.
        self.assertEqual(self.names[6], "Nissan 240SX")
        self.assertEqual(self.names[14], "Volkswagen Golf GTI")

    def test_thirteen_distinct_names(self):
        # The count this project had already measured from the string pool.
        self.assertEqual(len(set(self.names)), 13)

    def test_the_family_helper_is_one_based(self):
        import extract_strings
        self.assertEqual(extract_strings.numbered_family(self.rom, "TEXT_CARNAME"), self.names)


class TestTheRaceLooks(unittest.TestCase):
    """Section 8dm: a planted look, judged."""

    @classmethod
    def setUpClass(cls):
        import probe_part_table
        cls.p = probe_part_table
        cls.look = dict(probe_part_table.A_CHOICE_OF_EACH)

    def seen(self, **changes) -> dict:
        base = {"car": 6, "record": dict(self.look), "second_object": 46,
                "paint_in_the_palette": 20, "neon_in_the_palette": 4,
                "bytes_unlike_the_model": 0, "glass_as_the_rule_gives": True}
        base.update(changes)
        return base

    def test_a_reading_that_is_the_save_s(self):
        got = self.p.judge_look(self.look, self.seen())
        self.assertEqual(len(got), 5)
        self.assertEqual(set(got.values()), {True})
        # the sign of the second object is its drawing order, not the object
        self.assertTrue(self.p.judge_look(self.look, self.seen(second_object=-46))
                        ["second_object_is_the_spoiler"])

    def test_each_answer_can_be_no(self):
        cases = {"record_is_the_save_s": {"record": dict(self.look, vinyl=8)},
                 "second_object_is_the_spoiler": {"second_object": 47},
                 "paint_is_the_save_s": {"paint_in_the_palette": None},
                 "neon_is_the_save_s": {"neon_in_the_palette": 0},
                 "atlas_is_the_model_s": {"bytes_unlike_the_model": 3}}
        for answer, change in cases.items():
            got = self.p.judge_look(self.look, self.seen(**change))
            self.assertFalse(got[answer], answer)
            self.assertEqual(sum(got.values()), 4, answer)

    def test_no_spoiler_is_no_second_object(self):
        look = dict(self.look, spoiler=0)
        answer = "second_object_is_the_spoiler"
        self.assertTrue(self.p.judge_look(look, self.seen(record=look, second_object=0))
                        [answer])
        self.assertFalse(self.p.judge_look(look, self.seen(record=look, second_object=42))
                         [answer])

    def test_a_livery_car_takes_no_parts(self):
        self.assertEqual(self.p.look_parts(0, self.look), {})
        self.assertEqual(self.p.look_parts(7, self.look), {})
        got = self.p.look_parts(6, dict(self.look, vinyl=0))
        self.assertEqual(set(got), set(bct.PARTS) - {"vinyl"})
        for not_a_part in ("spoiler", "rim", "paint", "tint"):
            self.assertNotIn(not_a_part, got)

    def test_the_looks_fit_the_save_and_the_menus(self):
        import decode_save as sv
        for _label, _steps, look in self.p.RACE_LOOKS:
            self.assertEqual(set(look), {name for name, _ in sv.CAR_LOOK_FIELDS})
            packed = sv.set_car_look(bytes(sv.CAR_BYTES), look)
            self.assertEqual(sv.car_look(packed), look)
            for kind, part in bct.PARTS.items():
                self.assertLessEqual(look[kind], part["choices"])
            self.assertLess(look["rim"], len(bct.RIM_ASSET_IDS))
            self.assertLess(look["paint"], bct.PAINT_TABLE["count"])
        last = self.p.THE_LAST_OF_EACH
        self.assertEqual((last["spoiler"], last["rim"], last["vinyl"]), (19, 18, 42))

    def test_two_records_with_the_same_shades(self):
        self.assertEqual(self.p.pick([3, 7], 7), 7)
        self.assertEqual(self.p.pick([3, 7], 5), 3)
        self.assertIsNone(self.p.pick([], 5))

    def test_the_runs_add_up(self):
        good = dict(self.seen(), **{answer: True for answer in self.p.LOOK_ANSWERS})
        bad = dict(good, car=0, second_object=-46, atlas_is_the_model_s=False)
        runs = [{"garage": good, "race": [good, good, None]},
                {"garage": None, "race": [bad]}]
        got = self.p.summarise_race_looks(runs)
        self.assertEqual((got["runs"], got["cars_raced"]), (2, [0, 6]))
        self.assertEqual((got["garage"]["readings"], got["garage"]["with_a_car_staged"]),
                         (2, 1))
        self.assertEqual((got["race"]["readings"], got["race"]["with_a_car_staged"]),
                         (4, 3))
        self.assertEqual((got["race"]["atlas_is_the_model_s"],
                          got["race"]["record_is_the_save_s"]), (2, 3))
        self.assertEqual(got["second_objects_in_the_race"], [-46, 46])
        self.assertEqual(got["livery_cars_with_a_second_object"], [0])


if __name__ == "__main__":
    unittest.main()
