"""Where the tools of the build are looked for."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import tool_paths  # noqa: E402

CLEAN = {name: value for name, value in os.environ.items() if not name.startswith("NFSU2_") and name != "DEVKITARM"}


class ToolPaths(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def place(self, tool, **variables):
        with mock.patch.dict(os.environ, {**CLEAN, **variables}, clear=True), \
                mock.patch.object(tool_paths.shutil, "which", lambda name: None):
            return tool_paths.place_of(tool, self.root)

    def test_the_first_place_that_names_a_tool_wins(self):
        self.assertEqual(self.place("agbcc"), self.root / "tools" / "agbcc_build")
        (self.root / "tools.json").write_text(json.dumps({"agbcc": "D:/compilers"}), encoding="utf-8")
        self.assertEqual(self.place("agbcc"), Path("D:/compilers"))
        self.assertEqual(self.place("agbcc", NFSU2_AGBCC="E:/mine"), Path("E:/mine"))
        self.assertEqual(self.place("luvdis"), self.root / "tools" / "luvdis")

    def test_the_assembler_is_taken_from_devkitarm_when_nothing_names_it(self):
        (self.root / "kit" / "bin").mkdir(parents=True)
        self.assertEqual(self.place("binutils", DEVKITARM=str(self.root / "kit")), self.root / "kit" / "bin")
        self.assertEqual(self.place("binutils", DEVKITARM=str(self.root / "gone")),
                         self.root / "tools" / "devkitARM" / "bin")
        (self.root / "tools" / "devkitARM" / "bin").mkdir(parents=True)
        self.assertEqual(self.place("binutils", DEVKITARM=str(self.root / "kit")),
                         self.root / "tools" / "devkitARM" / "bin")

    def test_the_path_of_devkitpros_own_shell_leads_to_its_folder(self):
        (self.root / "devkitPro" / "devkitARM" / "bin").mkdir(parents=True)
        with mock.patch.object(tool_paths, "INSTALLED", self.root / "devkitPro"):
            self.assertEqual(self.place("binutils", DEVKITARM="/opt/no-such-place/devkitARM"),
                             self.root / "devkitPro" / "devkitARM" / "bin")
            self.assertEqual(self.place("binutils"), self.root / "tools" / "devkitARM" / "bin")

    def test_a_wrong_settings_file_is_refused(self):
        for text in ('{"agbc": "D:/x"}', '["agbcc"]', '{"agbcc": 3}', '{'):
            (self.root / "tools.json").write_text(text, encoding="utf-8")
            with self.subTest(text), self.assertRaises(ValueError):
                self.place("agbcc")


if __name__ == "__main__":
    unittest.main()
