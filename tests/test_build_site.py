"""``build_site``: a small repository made a site, and what is refused."""
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import build_site  # noqa: E402

PAGE = """<!doctype html>
<html lang="en"><head><title>Cars</title></head>
<body><h1 id="top">Cars</h1>
<p class="intro">Eighteen <strong>cars</strong> &amp; their parts.</p>
<a href="fr/index.html#top">fr</a> <a href="../src/car.c">source</a> <a href="../src/">sources</a>
<img src="screenshots/race.png" alt="a race">
<figure><a href="../assets/car.png"><img src="../assets/car.png" alt="a car"></a></figure>
<audio controls src="../out/horn.wav"></audio>
<div class="g3d" data-files="../assets/garage/"><p>No</p></div>
<script src="garage3d.js" defer></script>
</body></html>
"""
FRENCH = '<html lang="fr"><h1 id="top">Voitures</h1>\n<a href="../index.html">en</a> <a href="../README.md">?</a></html>'


class Site(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name, text in {"wiki/index.html": PAGE, "wiki/fr/index.html": FRENCH, "wiki/README.md": "how",
                           "wiki/screenshots/race.png": "png", "src/car.c": "int a;", "README.md": "r"}.items():
            self.put(name, text)

    def put(self, name: str, text: str) -> None:
        (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        (self.root / name).write_text(text, encoding="utf-8", newline="\n")

    def run_it(self, *options: str) -> tuple[int, str]:
        out = StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            code = build_site.main(["--source", str(self.root), *options])
        return code, out.getvalue()

    def test_the_site_stands_alone_and_holds_nothing_of_the_game(self) -> None:
        self.put("assets/car.png", "the game's")
        self.assertEqual(self.run_it()[0], 0, self.run_it()[1])
        page = (self.root / "site/index.html").read_text(encoding="utf-8")
        self.assertIn(f'href="{build_site.REPOSITORY}/blob/main/src/car.c"', page)
        self.assertIn(f'href="{build_site.REPOSITORY}/tree/main/src"', page)
        self.assertIn('<img src="screenshots/race.png" alt="a race">', page)
        self.assertIn('<figure><span class="absent" role="img" aria-label="a car (from the cartridge)">', page)
        self.assertIn("<em>from the cartridge</em>", page)
        self.assertIn('content="Eighteen cars &amp; their parts."', page)
        self.assertEqual(page.count('class="notice"'), 1)
        self.assertNotIn("../", page)
        self.assertNotIn("garage", page)
        self.assertIn('<link rel="icon"', page)
        self.assertIn("/blob/main/wiki/README.md", (self.root / "site/fr/index.html").read_text(encoding="utf-8"))
        self.assertFalse((self.root / "site/media").exists())
        self.assertFalse((self.root / "site/README.md").exists())

    def test_a_link_that_leads_nowhere_is_refused(self) -> None:
        for wrong in ('<a href="../src/gone.c">x</a>', '<a href="gone.html">x</a>', '<a href="fr/index.html#no">x</a>',
                      '<img src="screenshots/gone.png" alt="">'):
            self.put("wiki/index.html", PAGE + wrong)
            code, said = self.run_it()
            self.assertEqual(code, 1, wrong)
            self.assertRegex(said, "gone|#no")
        self.assertFalse((self.root / "site").exists())

    def test_the_files_of_others_are_left_alone(self) -> None:
        self.put("site/mine.txt", "mine")
        code, said = self.run_it()
        self.assertEqual((code, "mine.txt" in said), (1, True), said)
        (self.root / "site/mine.txt").unlink()
        self.assertEqual([self.run_it()[0], self.run_it()[0]], [0, 0])      # twice: its own files are replaced
        (self.root / "wiki/screenshots/race.png").unlink()
        self.put("wiki/index.html", PAGE.replace('<img src="screenshots/race.png" alt="a race">', ""))
        self.assertEqual(self.run_it()[0], 0)
        self.assertFalse((self.root / "site/screenshots/race.png").exists())


if __name__ == "__main__":
    unittest.main()
