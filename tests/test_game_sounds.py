"""game_sounds.py: pieces and sounds both ways, and what is refused. No cartridge needed."""
import io
import struct
import sys
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import game_sounds as sounds  # noqa: E402

C4 = (0x18, 0x80 | 3)                             # C-4, instrument 3
TRACKS = ([(4, *C4), (60, *sounds.REST)], [(1, 0), (63, 45)], [(63, 0, 0), (1, 10, 15)])
PIECE = sounds.Piece(2, 0, 125, 6, [3, 4], [0, 1, 0], [[TRACKS, TRACKS], [TRACKS, TRACKS]])


class TestThePieces(unittest.TestCase):
    def test_bytes_there_and_back(self):
        content = sounds.write_piece(PIECE, sounds.empty_lists())
        self.assertEqual(sounds.read_piece(content, 0, len(content), "piece"), PIECE)
        self.assertEqual(struct.unpack_from("<5I", content, sounds.HEADER), (7, 7, 12, 19, 20))
        self.assertEqual(content[sounds.HEADER + 20:sounds.HEADER + 40],
                         bytes([4, *C4, 60, 0xFF, 0x80, 0, 1, 0, 63, 45, 0, 63, 0, 0, 1, 10, 15, 0]) + b"P")

    def test_the_lists_keep_what_was_before(self):
        lists = sounds.empty_lists()
        sounds.write_piece(PIECE._replace(instruments=[1, 2, 3, 9], order=[0, 1, 1, 0, 1]), lists)
        content = sounds.write_piece(PIECE._replace(instruments=[3], order=[0]), lists)
        self.assertEqual(content[sounds.AT_INSTRUMENTS:][:6], bytes([0, 3, 2, 3, 9, 0]))
        self.assertEqual(content[sounds.AT_ORDER:][:7], bytes([0, 255, 1, 0, 1, 255, 0]))

    def test_broken_bytes_are_refused(self):
        content = bytearray(sounds.write_piece(PIECE, sounds.empty_lists()))
        with self.assertRaisesRegex(ValueError, "pattern 1 is cut short"):
            sounds.read_piece(bytes(content), 0, sounds.HEADER + 80, "piece")
        with self.assertRaisesRegex(ValueError, "not a piece"):
            sounds.read_piece(bytes(content), 4, len(content), "piece")
        content[sounds.HEADER + 20] = 5
        with self.assertRaisesRegex(ValueError, "does not fill the 64 rows"):
            sounds.read_piece(bytes(content), 0, len(content), "piece")


class TestTheText(unittest.TestCase):
    def test_there_and_back(self):
        text = sounds.write_text(PIECE, 0)
        self.assertIn("\norder 0 1 0\n\npattern 0\n 0 | C-4:03 v00 000 | C-4:03 v00 000\n 1 | .      v45 .   |", text)
        self.assertIn("63 | .      .   A0F | .      .   A0F\n", text)
        self.assertEqual(sounds.read_text(text, "piece"), PIECE)

    def test_the_notes(self):
        for tag, value, shown in ((0x18, 0x83, "C-4:03"), (0x18, 0x03, "B-3:03"), (0x19, 0x03, "C#4:03"),
                                  (0x30, 0x03, "B-7:03"), (0xFF, 0x80, "===")):
            self.assertEqual(sounds.note_text(tag, value), shown)
            self.assertEqual(sounds.cells_of(shown, 0), (tag, value))

    def test_wrong_texts_are_refused(self):
        text = sounds.write_text(PIECE, 0)
        for old, new, fault in (("C-4:03", "H-4:03", "'H-4:03' is not a note"), ("C-4:03", "C-9:03", "is not a note"),
                                ("C-4:03", "C-4:05", "instrument 5 is played and not loaded"),
                                ("v45", "v66", "'v66' is not a volume"), ("A0F", "A/15", "is not an effect"),
                                (" 0 | C-4:03", " 0 | .     ", "row 0 has an empty cell in channel 0"),
                                (" 5 |", " 6 |", "line 15: row 6 is not in its place"),
                                ("order 0 1 0", "order 0 2", "a pattern that is not there"),
                                ("pattern 1", "pattern 2", "this should be pattern 1"),
                                ("tempo 125", "tempo fast", "line 3"), ("tempo 125", "tempo 1", "a tempo of 32 to 255"),
                                ("tempo 125\n", "", "there is no tempo"), ("channels 2", "channels 3", "3 channels"),
                                ("mode 0", "key 0", "'key 0' is not known"),
                                ("instruments 3 4", "instruments 4 3", "in order")):
            self.assertIn(old, text)
            with self.assertRaisesRegex(ValueError, fault):
                sounds.read_text(text.replace(old, new, 1), "piece")
        with self.assertRaisesRegex(ValueError, "pattern 1: 63 rows, not 64"):
            sounds.read_text(text[:text.rindex("63 |")], "piece")


class TestTheSounds(unittest.TestCase):
    def test_wav_there_and_back(self):
        sound = sounds.Sound(bytes([0, 127, 128, 255]), 10512)
        content = sounds.write_wav(sound)
        self.assertEqual(content[-4:], bytes([128, 255, 0, 127]))
        self.assertEqual(sounds.read_wav(content, "a.wav"), sound)

    def test_sixteen_bits_and_stereo(self):
        def made(channels: int, width: int) -> bytes:
            stream = io.BytesIO()
            with wave.open(stream, "wb") as out:
                out.setparams((channels, width, 8000, 0, "NONE", ""))
                out.writeframes(struct.pack("<6h", 0, 256, -256, 32767, -32768, 255))
            return stream.getvalue()
        self.assertEqual(sounds.read_wav(made(1, 2), "a.wav"), sounds.Sound(bytes([0, 1, 255, 127, 128, 0]), 8000))
        with self.assertRaisesRegex(ValueError, "a sound is mono"):
            sounds.read_wav(made(2, 2), "a.wav")
        with self.assertRaisesRegex(ValueError, "cannot be read"):
            sounds.read_wav(b"RIFF", "a.wav")

    def test_the_rate_of_c4(self):
        self.assertEqual(sounds.rate_of(4, 112), 11082)            # instrument 24, measured (audio spec, 14)
        self.assertEqual(sounds.rate_of(16, 112), 22163)

    def test_tables(self):
        columns = ["number", "loop_start", "loop_end"]
        rows = [{"number": 0, "loop_start": 1, "loop_end": 9}]
        self.assertEqual(sounds.read_table(sounds.write_table(rows), "t", columns, range(1)), rows)
        for text, fault in (("number,loop\n0,1\n", "its columns are"), ("number,loop_start,loop_end\n0,1,x\n", "whole"),
                            ("number,loop_start,loop_end\n1,1,1\n", "0 to 0, in order"),
                            ("number,loop_start,loop_end\n0,1,70000\n", "0 to 65,535")):
            with self.assertRaisesRegex(ValueError, fault):
                sounds.read_table(text, "t", columns, range(1))

    def test_a_loop_ends_so_far_from_its_start(self):
        sound = sounds.Sound(bytes(8), 7000)
        row = {"number": 2, "loop_start": 5, "loop_end": 3}
        self.assertEqual(sounds.effect_line(row, 40, sound), "\teffect\t40, 8, 7000, 5, 3\n")
        with self.assertRaisesRegex(ValueError, "effect 2's loop is out of its 8 samples"):
            sounds.effect_line(row | {"loop_end": 4}, 40, sound)

    def test_too_much_is_refused(self):
        self.assertEqual(sounds.fitted(b"ab", 4, "effects"), b"ab\0\0")
        with self.assertRaisesRegex(ValueError, "the effects have 5 samples together, and there is room for 4"):
            sounds.fitted(b"abcde", 4, "effects")


if __name__ == "__main__":
    unittest.main()
