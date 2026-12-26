"""The command that writes the wiki's pictures, sounds and models (scripts/export_media.py)."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT / "scripts")]
import export_media as media  # noqa: E402
import extract_audio_samples as samples  # noqa: E402
import game_sounds as bank  # noqa: E402


class ExportMedia(unittest.TestCase):
    def test_every_step_runs_a_script_of_the_project(self):
        for step, lines in media.STEPS.items():
            for script, *_ in lines:
                with self.subTest(step, script=script):
                    self.assertTrue((PROJECT / "scripts" / script).is_file())

    def test_the_folders_are_taken_from_the_root(self):
        root = Path("D:/else")
        line = media.command_of(["x.py", "--output", "assets/native/maps", "--scene", "4", "--palette", media.PALETTE],
                                Path("D:/game.gba"), root)
        self.assertEqual(line[2:], ["--rom", str(Path("D:/game.gba")), "--output", str(root / "assets/native/maps"),
                                    "--scene", "4", "--palette", str(root / media.PALETTE)])

    def test_steps_are_chosen_by_name(self):
        self.assertEqual(list(media.chosen(["music"])), [f"music {n}" for n in range(9)])
        self.assertEqual(list(media.chosen(["maps", "music 3"])), ["music 3", "maps"])
        self.assertIs(media.chosen([]), media.STEPS)
        with self.assertRaisesRegex(ValueError, "mapps"):
            media.chosen(["maps", "mapps"])

    def test_another_cartridge_is_refused_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as folder:
            rom = Path(folder) / "other.gba"
            rom.write_bytes(bytes(1000))
            with contextlib.redirect_stderr(io.StringIO()) as said:
                self.assertEqual(media.main(["--rom", str(rom), "--into", str(Path(folder) / "into")]), 2)
            self.assertIn("BNFE", said.getvalue())
            self.assertFalse((Path(folder) / "into").exists())

    def test_a_step_that_fails_is_named(self):
        done = mock.Mock(returncode=3, stderr="no such table", stdout="")
        with mock.patch.object(media.subprocess, "run", return_value=done):
            self.assertEqual(media.run_step([["python", "scripts/maps.py"]]), "maps.py ended with 3: no such table")


class SampleTable(unittest.TestCase):
    """The table of samples as extract_audio_samples.py works it out, with no emulator."""

    def cartridge(self, spare: int = 0) -> bytes:
        rom = bytearray(bank.END)
        others = bank.INSTRUMENT_COUNT - 3
        whole, more = divmod(bank.END - bank.INSTRUMENTS - bank.INSTRUMENT_ROOM - 160 - spare, others)
        lengths = [100, 0, 60] + [whole + (number < more) for number in range(others)]
        for number, length in enumerate(lengths):
            record = bytearray(bank.INSTRUMENT_RECORD.size)
            fields = bank.INSTRUMENT_RECORD.unpack(record)
            bank.INSTRUMENT_RECORD.pack_into(record, 0, length, *fields[1:])
            at = bank.INSTRUMENTS + len(record) * number
            rom[at:at + len(record)] = record
        return bytes(rom)

    def test_a_sample_follows_the_one_before_and_an_empty_one_has_no_place(self):
        slots, first = samples.cartridge_slots(self.cartridge()), bank.INSTRUMENTS + bank.INSTRUMENT_ROOM
        self.assertEqual(slots[:4], [bank.INSTRUMENTS, first, None, first + 100])
        self.assertEqual(len(slots), bank.INSTRUMENT_COUNT + 1)

    def test_samples_that_do_not_end_where_the_code_starts_are_refused(self):
        with self.assertRaises(SystemExit):
            samples.cartridge_slots(self.cartridge(spare=4))


if __name__ == "__main__":
    unittest.main()
