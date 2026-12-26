"""pack_lz77.py and the packed sources: the rules of the stream, refusals, the cartridge's two mixers."""

import sys
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "scripts"))

import match_functions as match  # noqa: E402
import pack_lz77  # noqa: E402


def unpack(stream: bytes) -> bytes:
    """What the BIOS does with a stream."""
    size, at, out = int.from_bytes(stream[1:4], "little"), 4, bytearray()
    while len(out) < size:
        flags = stream[at]
        at += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if flags & 0x80 >> bit:
                word = int.from_bytes(stream[at:at + 2], "big")
                at += 2
                for _ in range((word >> 12) + 3):
                    out.append(out[-(word & 0xFFF) - 1])
            else:
                out.append(stream[at])
                at += 1
    return bytes(out)


class TestPacking(unittest.TestCase):
    def test_a_stream_gives_its_bytes_back(self):
        data = bytes(range(40)) + b"abcdefgh" * 9 + bytes(30) + bytes(range(20, 40))
        stream = pack_lz77.pack(data)
        self.assertEqual(stream[:4], bytes([0x10, len(data), 0, 0]))
        self.assertEqual(len(stream) % 4, 0)
        self.assertEqual(unpack(stream), data)

    def test_the_longest_copy_then_the_nearest(self):
        data = b"abcdWXYZ....abcd1234abcd"
        self.assertEqual(pack_lz77.longest_copy(data, 20), (4, 8))
        self.assertEqual(pack_lz77.longest_copy(data, 12), (4, 12))

    def test_no_copy_from_less_than_eight_bytes_back(self):
        self.assertEqual(pack_lz77.pack(bytes(8)), bytes([0x10, 8, 0, 0, 0]) + bytes(8) + bytes(3))
        self.assertEqual(pack_lz77.longest_copy(bytes(11), 8), (3, 8))

    def test_nothing_to_pack_is_refused(self):
        with self.assertRaisesRegex(ValueError, "0 bytes do not fit"):
            pack_lz77.pack(b"")


class TestThePackedSources(unittest.TestCase):
    def test_malformed_tables_are_refused(self):
        head = match.PACKED_HEADER + "\n"
        self.assertEqual(match.parse_packed(head + "src/a.s,sA,why\n"), {"src/a.s": "sA"})
        for text, fault in (("source,stream\n", "first line"), (head + "src/a.c,sA,why\n", "malformed"),
                            (head + "src/a.s,s A,why\n", "malformed"), (head + "src/a.s,sA,\n", "malformed"),
                            (head + "src/a.s,sA,x\nsrc/a.s,sB,x\n", "twice")):
            with self.assertRaisesRegex(ValueError, fault):
                match.parse_packed(text)

    def test_every_packed_source_is_in_the_table(self):
        rows = match.parse_packed(match.PACKED_FILE.read_text(encoding="utf-8"))
        files = {p.relative_to(PROJECT).as_posix() for p in (PROJECT / "src" / "packed").glob("*.s")}
        self.assertEqual(set(rows), files)
        self.assertEqual(match.stream_of(PROJECT / "src" / "packed" / "mixer_one_channel.s"), "sMixer0Code")
        self.assertIsNone(match.stream_of(PROJECT / "src" / "game" / "sound_arm.s"))


if __name__ == "__main__":
    unittest.main()
