"""Tests for the NFSU2 texture carver and the shared NFS runtime helpers.

The ROM-dependent tests skip themselves when the cartridge is not present, so
the suite stays runnable on a checkout without ROMs.
"""

from __future__ import annotations

import hashlib
import struct
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
COLLECTION_SCRIPTS = PROJECT_ROOT.parent / "scripts"
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
sys.path.insert(0, str(COLLECTION_SCRIPTS))

import extract_textures  # noqa: E402
import nfs_runtime  # noqa: E402

ROM_PATH = PROJECT_ROOT / "baserom.gba"


def rom_available() -> bool:
    return ROM_PATH.is_file()


class TestPageGeometry(unittest.TestCase):
    def test_page_is_16kib(self):
        self.assertEqual(extract_textures.PAGE_WIDTH, 128)
        self.assertEqual(extract_textures.PAGE_HEIGHT, 128)
        self.assertEqual(extract_textures.PAGE_BYTES, 16384)

    def test_banks_are_page_aligned_and_ordered(self):
        for bank in extract_textures.BANKS:
            self.assertLess(bank["start"], bank["end"])
            span = bank["end"] - bank["start"]
            self.assertEqual(span % extract_textures.PAGE_BYTES, 0, bank["name"])

    def test_banks_do_not_overlap(self):
        ranges = sorted((b["start"], b["end"]) for b in extract_textures.BANKS)
        for (_, prev_end), (next_start, _) in zip(ranges, ranges[1:]):
            self.assertLessEqual(prev_end, next_start)


class TestFlatPageRejection(unittest.TestCase):
    def test_uniform_page_is_flat(self):
        self.assertTrue(extract_textures.page_is_flat(b"\x00" * 16384, 16))

    def test_varied_page_is_not_flat(self):
        page = bytes(range(256)) * 64
        self.assertFalse(extract_textures.page_is_flat(page, 16))

    def test_threshold_is_respected(self):
        page = bytes(range(8)) * 2048
        self.assertTrue(extract_textures.page_is_flat(page, 16))
        self.assertFalse(extract_textures.page_is_flat(page, 8))


class TestPaletteLoading(unittest.TestCase):
    def test_bgr555_decoding(self):
        # 0x7C1F = R31 G0 B31 magenta; 0x001F = pure red; 0x7FFF = white.
        raw = struct.pack("<3H", 0x7C1F, 0x001F, 0x7FFF) + b"\x00" * (512 - 6)
        path = Path(self.enterContext(__import__("tempfile").TemporaryDirectory())) / "pal.bin"
        path.write_bytes(raw)
        palette = nfs_runtime_palette = extract_textures.load_palette(path)
        self.assertEqual(len(palette), 256)
        self.assertEqual(palette[0], (255, 0, 255, 255))
        self.assertEqual(palette[1], (255, 0, 0, 255))
        self.assertEqual(palette[2], (255, 255, 255, 255))
        self.assertEqual(nfs_runtime_palette[3], (0, 0, 0, 255))

    def test_short_palette_is_rejected(self):
        path = Path(self.enterContext(__import__("tempfile").TemporaryDirectory())) / "short.bin"
        path.write_bytes(b"\x00" * 16)
        with self.assertRaises(SystemExit):
            extract_textures.load_palette(path)


class TestDispcntDecoding(unittest.TestCase):
    def test_observed_gameplay_values(self):
        front = nfs_runtime.decode_dispcnt(0x1F44)
        back = nfs_runtime.decode_dispcnt(0x1F54)
        self.assertEqual(front["bg_mode"], 4)
        self.assertEqual(back["bg_mode"], 4)
        # The page flip is the whole point of the EXP-0001 finding.
        self.assertEqual(front["display_frame"], 0)
        self.assertEqual(back["display_frame"], 1)
        self.assertFalse(front["forced_blank"])
        self.assertTrue(front["bg2"])

    def test_mode_bits_are_the_low_three(self):
        for mode in range(8):
            self.assertEqual(nfs_runtime.decode_dispcnt(mode)["bg_mode"], mode)


@unittest.skipUnless(rom_available(), f"ROM not present at {ROM_PATH}")
class TestAgainstRom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = ROM_PATH.read_bytes()

    def test_rom_identity(self):
        self.assertEqual(len(self.rom), 8 * 1024 * 1024)
        self.assertEqual(hashlib.sha256(self.rom).hexdigest(), extract_textures.ROM_SHA256)
        self.assertEqual(self.rom[0xA0:0xA6], b"NFSUG2")
        self.assertEqual(self.rom[0xAC:0xB0], b"BNFE")

    def test_banks_lie_inside_the_rom(self):
        for bank in extract_textures.BANKS:
            self.assertLessEqual(bank["end"], len(self.rom), bank["name"])

    def test_vehicle_pages_stay_inside_palette_ramps(self):
        # Section 3.3 of the texture spec: vehicle texels are ramp positions.
        for offset in (0x2B0000, 0x2B4000):
            page = self.rom[offset : offset + extract_textures.PAGE_BYTES]
            self.assertGreaterEqual(min(page), 160, hex(offset))
            self.assertLessEqual(max(page), 223, hex(offset))

    def test_world_pages_use_the_whole_palette(self):
        page = self.rom[0x508000 : 0x508000 + extract_textures.PAGE_BYTES]
        self.assertGreater(len(set(page)), 100)

    def test_credits_name_the_developer(self):
        self.assertIn(b"Pocketeers", self.rom)
        self.assertIn(b"Mat Hopwood", self.rom)
        self.assertIn(b"Allister Brimble", self.rom)

    def test_rom_tail_is_zero_padding(self):
        self.assertEqual(self.rom[0x790000:], b"\x00" * (len(self.rom) - 0x790000))

    def test_no_mp2k_signature(self):
        # Negative result recorded in the ROM map: the audio driver is not m4a.
        self.assertNotIn(b"Smsh", self.rom)


if __name__ == "__main__":
    unittest.main()
