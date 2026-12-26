"""The wiki generator (scripts/build_wiki.py) on synthetic projects.

Every input is made up here: no ROM byte, no project file, no asset. One
nominal project is built and checked; each malformed input is refused with
WikiError, and a broken link fails the check.
"""

from __future__ import annotations

import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import build_wiki  # noqa: E402

PAGE = """<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><title>{title}</title></head>
<body><!-- wiki:nav -->
<!-- /wiki:nav -->
<main>{body}
<!-- wiki:auto footer -->
<!-- /wiki:auto footer -->
</main></body></html>
"""

LOG = """# log

## Stages

| Stage | Exit test | State |
|---|---|---|
| 0. Identity | it passes | **passed** |
| 5. Matching | identical | **started**: ~~one~~ two C files, **12 bytes of the image
come from C**: 3 functions, of 1,000 bytes of Thumb code, 1.20 % |

## Stage 5, first batch: made up (2026-01-01)

Nothing.
"""

STATUS = """# Status

## Identity

## Coverage

| Category | State | Count or scope | Evidence |
|---|---|---|---|
| models | `exported` | ~~old~~ Ten objects. More text. | x |
| engine-code | `located` | Some code. | y |

## Verified
"""

ENGINE = """# engine

| File | Range | Bytes | Functions | Subject |
|---|---|---:|---:|---|
| `alpha.c` | `0x08000100..0x08000140` | 64 | 2 | the `alpha` routines |
"""


def code_map(sources: list[dict] | None = None) -> dict:
    return {
        "rebuild": {"identical": True, "rebuilt_sha256": "ab" * 32, "rebuilt_size": 4000},
        "functions": 10,
        "seeds": {"switch case": 3},
        "kept_bytes": 15, "kept_functions": 2, "packed_bytes": 5,
        "data_bytes": 3500, "data_tables": 6, "left_to_listings": [],
        "naming": {"named_functions": 4},
        "bytes": {"thumb code": 1000, "data": 3000, "unknown in thumb ranges": 8},
        "modules": [{"module": "game", "start": "0x08000100", "end": "0x08000500", "functions": 10,
                     "named": 4, "bytes": {"thumb code": 1000}}],
        "c_sources": sources if sources is not None else [
            {"source": "src/game/alpha.c", "start": "0x08000100", "end": "0x08000140", "bytes": 64},
            {"source": "src/game/beta.c", "start": "0x08000140", "end": "0x08000150", "bytes": 16},
        ],
        "c_bytes": 80,
        "c_functions": 3,
    }


def wav_bytes(frames: int = 100, rate: int = 8000) -> bytes:
    data = bytes(frames)
    fmt = struct.pack("<HHIIHH", 1, 1, rate, rate, 1, 8)
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(data)) + data
    return b"RIFF" + struct.pack("<I", len(body)) + body


def page_bodies(lang: str) -> dict[str, str]:
    regen = "Régénérer" if lang == "fr" else "Regenerate"
    return {
        "index.html": '<!-- wiki:auto progress-summary -->\n<!-- /wiki:auto progress-summary -->\n'
                      '<!-- wiki:auto pages-index -->\n<!-- /wiki:auto pages-index -->\n'
                      f'<a href="moteur.html#fichiers">fichiers</a>\n<h2 id="regenerer">{regen}</h2>\n'
                      '<!-- wiki:auto audio-music -->\n<!-- /wiki:auto audio-music -->',
        "moteur.html": '<h2 id="fichiers">Fichiers</h2>\n<!-- wiki:auto cfiles -->\n<!-- /wiki:auto cfiles -->',
        "progression.html": "\n".join(f"<!-- wiki:auto {b} -->\n<!-- /wiki:auto {b} -->"
                                      for b in ("stages", "bytes", "modules", "c-files", "unassigned",
                                                "attempts", "coverage")),
    }


def make_project(root: Path) -> Path:
    (root / "wiki" / "en").mkdir(parents=True)
    (root / "src" / "game").mkdir(parents=True)
    (root / "docs" / "attempts").mkdir(parents=True)
    (root / "output").mkdir()

    def both(fr: str, en: str) -> dict[str, str]:
        return {"fr": fr, "en": en}

    registry = {
        "schema": build_wiki.SCHEMA,
        "languages": ["fr", "en"],
        "title": both("Wiki de test", "Test wiki"),
        "statuses": {s: both(s + "-fr", s + "-en") for s in build_wiki.STATUSES},
        "music_labels": {"fr": {"0": "le module <code>0</code>"}, "en": {"0": "module <code>0</code>"}},
        "sections": [{"id": "a", "title": both("Accueil", "Home")}, {"id": "m", "title": both("Moteur", "Engine")},
                     {"id": "d", "title": both("Décomp", "Decomp")}],
        "pages": [
            {"file": "index.html", "section": "a", "status": "redige", "c_files": [],
             "title": both("Accueil", "Home"), "summary": both("ici", "here")},
            {"file": "moteur.html", "section": "m", "status": "partiel", "c_files": ["alpha.c"],
             "title": both("Moteur", "Engine"), "summary": both("le moteur", "the engine")},
            {"file": "progression.html", "section": "d", "status": "genere", "c_files": [],
             "title": both("Progression", "Progress"), "summary": both("chiffres", "figures")},
        ],
    }
    (root / "wiki" / "wiki.json").write_text(json.dumps(registry), encoding="utf-8")
    (root / "wiki" / "media.js").write_text("// put in every page, with the menu\n", encoding="utf-8")
    for lang, folder in (("fr", root / "wiki"), ("en", root / "wiki" / "en")):
        for name, body in page_bodies(lang).items():
            (folder / name).write_text(PAGE.format(lang=lang, title=name, body=body), encoding="utf-8")
    (root / "src" / "game" / "alpha.c").write_text("/* rom:0x000100..0x000140 -- the alpha routines. */\n", encoding="utf-8")
    (root / "src" / "game" / "beta.c").write_text("/* The beta helper, read. More. */\n", encoding="utf-8")
    (root / "src" / "game" / "gamma.c").write_text("/* Not in the map yet. */\n", encoding="utf-8")
    (root / "docs" / "attempts" / "alpha_08000200.c").write_text("/* NOT MATCHED. An attempt. Kept. */\n", encoding="utf-8")
    (root / "docs" / "NFSU2_DECOMPILATION.md").write_text(LOG, encoding="utf-8")
    (root / "docs" / "NFSU2_ENGINE.md").write_text(ENGINE, encoding="utf-8")
    (root / "STATUS.md").write_text(STATUS, encoding="utf-8")
    (root / "ghidra").mkdir()
    (root / "ghidra" / "modules.csv").write_text("start,module\n", encoding="utf-8")
    (root / "output" / "code_map.json").write_text(json.dumps(code_map()), encoding="utf-8")
    renders = root / "out" / "audio" / "renders"
    renders.mkdir(parents=True)
    (renders / "module0.wav").write_bytes(wav_bytes())
    return root


class BuildTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_project(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def read(self, name: str) -> str:
        return (self.root / "wiki" / name).read_text(encoding="utf-8")

    def test_nominal_build_fills_blocks_and_is_idempotent(self) -> None:
        written, warnings = build_wiki.build(self.root)
        self.assertEqual(sorted(written), sorted(["index.html", "moteur.html", "progression.html",
                                                  "en/index.html", "en/moteur.html", "en/progression.html"]))
        moteur = self.read("moteur.html")
        self.assertIn('aria-current="page"', moteur)
        self.assertIn("0x08000100..0x08000140", moteur)
        self.assertIn("<code>alpha</code> routines", moteur)
        self.assertNotIn("beta.c", moteur)
        progression = self.read("progression.html")
        self.assertIn("pas encore dans la carte", progression)      # gamma.c
        self.assertIn("à rattacher", progression)                   # beta.c, gamma.c
        self.assertIn("The beta helper, read", progression)         # subject from the header
        self.assertNotIn("one", progression.split("Test de sortie")[1].split("</table>")[0])
        self.assertIn("alpha_08000200.c", progression)
        self.assertIn("exporté", progression)
        index = self.read("index.html")
        self.assertIn("80,00 %", index)                              # 80 of 80 + 15 + 5 bytes of code
        self.assertIn("<b>3</b>fonctions en C, sur 5", index)
        self.assertIn("<b>2</b>fonctions en assembleur commenté", index)
        self.assertIn("les 400 restants sont des zéros", index)
        self.assertNotIn("bytes of the image", progression)            # no figure of a past batch
        self.assertIn("<strong>commencée</strong></td>", progression)
        self.assertIn("le module <code>0</code>", index)
        self.assertIn("module0.wav", index)
        self.assertTrue(any("beta.c" in w and "gamma.c" in w for w in warnings))
        again, _ = build_wiki.build(self.root)
        self.assertEqual(again, [])

    def test_check_passes_then_finds_a_broken_link(self) -> None:
        build_wiki.build(self.root)
        report = build_wiki.check(self.root, strict=True)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["media_checked"]["wav"], 1)
        page = self.root / "wiki" / "moteur.html"
        page.write_text(page.read_text(encoding="utf-8").replace(
            "<main>", '<main><a href="absent.html">x</a><a href="index.html#nulle-part">y</a>'), encoding="utf-8")
        errors = build_wiki.check(self.root)["errors"]
        self.assertTrue(any("absent.html does not exist" in e for e in errors))
        self.assertTrue(any("nulle-part" in e for e in errors))

    def test_a_named_function_cited_by_its_address_is_an_error(self) -> None:
        build_wiki.build(self.root)
        (self.root / "ghidra").mkdir(exist_ok=True)
        (self.root / "ghidra" / "symbols.csv").write_text(
            "address,name,type,confidence,evidence\n0x08109D80,Credits_Run,thumb_func,candidate,x\n", encoding="utf-8")
        page = self.root / "wiki" / "moteur.html"
        text = page.read_text(encoding="utf-8")
        page.write_text(text.replace("<main>", "<main><code>sub_08109D84</code>"), encoding="utf-8")
        self.assertEqual(build_wiki.check(self.root)["errors"], [])
        page.write_text(text.replace("<main>", "<main><code>sub_08109d80</code>"), encoding="utf-8")
        errors = build_wiki.check(self.root)["errors"]
        self.assertEqual(errors, ["moteur.html: sub_08109d80 is named Credits_Run"])

    def test_missing_media_is_a_warning_unless_strict(self) -> None:
        build_wiki.build(self.root)
        (self.root / "out" / "audio" / "renders" / "module0.wav").unlink()
        self.assertEqual(build_wiki.check(self.root)["errors"], [])
        self.assertTrue(build_wiki.check(self.root)["media_missing"])
        self.assertTrue(build_wiki.check(self.root, strict=True)["errors"])

    def test_unreachable_page_is_an_error(self) -> None:
        build_wiki.build(self.root)
        (self.root / "wiki" / "orphan.html").write_text("<p>seule</p>", encoding="utf-8")
        self.assertTrue(any("orphan.html: not reachable" in e for e in build_wiki.check(self.root)["errors"]))

    def test_corrupt_wav_fails_the_check(self) -> None:
        build_wiki.build(self.root)
        (self.root / "out" / "audio" / "renders" / "module0.wav").write_bytes(b"RIFF\0\0\0\0WAVEjunk")
        self.assertTrue(any("module0.wav" in e for e in build_wiki.check(self.root)["errors"]))


class RefusalTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_project(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def refuse(self, pattern: str) -> None:
        with self.assertRaisesRegex(build_wiki.WikiError, pattern):
            build_wiki.build(self.root)

    def test_code_map_without_c_sources_is_refused(self) -> None:
        data = code_map()
        del data["c_sources"]
        (self.root / "output" / "code_map.json").write_text(json.dumps(data), encoding="utf-8")
        self.refuse("c_sources")

    def test_reversed_c_range_is_refused(self) -> None:
        bad = [{"source": "src/game/alpha.c", "start": "0x08000140", "end": "0x08000100", "bytes": 64}]
        (self.root / "output" / "code_map.json").write_text(json.dumps(code_map(bad)), encoding="utf-8")
        self.refuse("range")

    def test_non_hex_address_is_refused(self) -> None:
        bad = [{"source": "src/game/alpha.c", "start": "0xZZ", "end": "0x08000100", "bytes": 64}]
        (self.root / "output" / "code_map.json").write_text(json.dumps(code_map(bad)), encoding="utf-8")
        self.refuse("hexadecimal")

    def test_counts_that_do_not_fit_are_refused(self) -> None:
        data = code_map()
        data["data_bytes"] = 9000                                      # more than the image holds
        (self.root / "output" / "code_map.json").write_text(json.dumps(data), encoding="utf-8")
        self.refuse("do not fit")

    def test_bytes_left_to_the_listings_are_said(self) -> None:
        data = code_map()
        data["left_to_listings"] = [[16, 12], [64, 8]]
        (self.root / "output" / "code_map.json").write_text(json.dumps(data), encoding="utf-8")
        build_wiki.build(self.root)
        index = (self.root / "wiki" / "index.html").read_text(encoding="utf-8")
        self.assertIn("20 octets ne viennent encore que des listings", index)
        self.assertNotIn("zéros", index)

    def test_unclosed_marker_is_refused(self) -> None:
        page = self.root / "wiki" / "moteur.html"
        page.write_text(page.read_text(encoding="utf-8").replace("<!-- /wiki:auto cfiles -->", ""), encoding="utf-8")
        self.refuse("do not pair up")

    def test_unknown_block_is_refused(self) -> None:
        page = self.root / "wiki" / "moteur.html"
        page.write_text(page.read_text(encoding="utf-8").replace("auto cfiles", "auto nonsense"), encoding="utf-8")
        self.refuse("unknown generated block")

    def test_page_without_nav_is_refused(self) -> None:
        page = self.root / "wiki" / "moteur.html"
        page.write_text(page.read_text(encoding="utf-8").replace("<!-- wiki:nav -->\n<!-- /wiki:nav -->", ""),
                        encoding="utf-8")
        self.refuse("no <!-- wiki:nav -->")

    def test_c_file_on_two_pages_is_refused(self) -> None:
        path = self.root / "wiki" / "wiki.json"
        reg = json.loads(path.read_text(encoding="utf-8"))
        reg["pages"][2]["c_files"] = ["alpha.c"]
        path.write_text(json.dumps(reg), encoding="utf-8")
        self.refuse("given to both")

    def test_bad_status_and_schema_are_refused(self) -> None:
        path = self.root / "wiki" / "wiki.json"
        reg = json.loads(path.read_text(encoding="utf-8"))
        reg["pages"][1]["status"] = "fini"
        path.write_text(json.dumps(reg), encoding="utf-8")
        self.refuse("status")
        reg["pages"][1]["status"] = "partiel"
        reg["schema"] = "other"
        path.write_text(json.dumps(reg), encoding="utf-8")
        self.refuse("schema")

    def test_missing_stage_table_is_refused(self) -> None:
        (self.root / "docs" / "NFSU2_DECOMPILATION.md").write_text("# log\n\nNo table.\n", encoding="utf-8")
        self.refuse("Stages")

    def test_malformed_manifest_is_refused(self) -> None:
        (self.root / "output" / "effects.json").write_text(json.dumps({"records": [{"no_id": 1}]}), encoding="utf-8")
        page = self.root / "wiki" / "moteur.html"
        page.write_text(page.read_text(encoding="utf-8").replace(
            "<main>", "<main><!-- wiki:auto audio-effects -->\n<!-- /wiki:auto audio-effects -->"), encoding="utf-8")
        self.refuse("malformed input")


class LanguageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_project(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_english_pages_get_english_blocks_and_deeper_links(self) -> None:
        build_wiki.build(self.root)
        en = (self.root / "wiki" / "en" / "progression.html").read_text(encoding="utf-8")
        self.assertIn("not in the map yet", en)
        self.assertIn("Exit test", en)
        self.assertIn('href="../../src/game/alpha.c"', en)
        self.assertIn('href="../progression.html" hreflang="fr"', en)          # the switch back
        self.assertIn('<strong aria-current="true" lang="en">English</strong>', en)
        self.assertIn("Progress", en)
        self.assertNotIn("pas encore dans la carte", en)
        index = (self.root / "wiki" / "en" / "index.html").read_text(encoding="utf-8")
        self.assertIn("80.00 %", index)
        self.assertIn("6 tables, 3,500 bytes", index)
        self.assertIn("<strong>started</strong></td>", en)
        self.assertIn('src="../../out/audio/renders/module0.wav"', index)
        self.assertIn("module <code>0</code>", index)
        fr = (self.root / "wiki" / "progression.html").read_text(encoding="utf-8")
        self.assertIn('href="en/progression.html" hreflang="en"', fr)
        self.assertIn('href="../src/game/alpha.c"', fr)
        self.assertEqual(build_wiki.check(self.root, strict=True)["errors"], [])

    def test_a_c_file_outside_src_game_links_to_its_own_folder(self) -> None:
        (self.root / "src" / "libgcc").mkdir()
        (self.root / "src" / "libgcc" / "dp_bit.c").write_text("/* rom:0x000150..0x000160 -- soft doubles. */\n",
                                                               encoding="utf-8")
        sources = code_map()["c_sources"] + [
            {"source": "src/libgcc/dp_bit.c", "start": "0x08000150", "end": "0x08000160", "bytes": 16}]
        (self.root / "output" / "code_map.json").write_text(json.dumps(code_map(sources)), encoding="utf-8")
        build_wiki.build(self.root)
        fr = (self.root / "wiki" / "progression.html").read_text(encoding="utf-8")
        self.assertIn('href="../src/libgcc/dp_bit.c"', fr)
        self.assertNotIn("src/game/dp_bit.c", fr)
        self.assertEqual(build_wiki.check(self.root, strict=True)["errors"], [])

    def test_a_function_kept_in_assembly_stands_beside_its_reading(self) -> None:
        (self.root / "src" / "game" / "asm").mkdir(parents=True)
        (self.root / "src" / "game" / "asm" / "alpha.s").write_text(
            "/* rom:0x000200..0x000210 -- alpha. Its C: docs/attempts/alpha_08000200.c. */\n", encoding="utf-8")
        sources = code_map()["c_sources"] + [
            {"source": "src/game/asm/alpha.s", "start": "0x08000200", "end": "0x08000210", "bytes": 16, "kept": True}]
        (self.root / "output" / "code_map.json").write_text(json.dumps(code_map(sources)), encoding="utf-8")
        build_wiki.build(self.root)
        fr = (self.root / "wiki" / "progression.html").read_text(encoding="utf-8")
        self.assertEqual(fr.count('href="../src/game/asm/alpha.s"'), 1)      # beside the attempt, not among the C
        self.assertEqual(build_wiki.check(self.root, strict=True)["errors"], [])

    def test_missing_english_page_is_refused(self) -> None:
        (self.root / "wiki" / "en" / "moteur.html").unlink()
        with self.assertRaisesRegex(build_wiki.WikiError, "missing"):
            build_wiki.build(self.root)

    def test_wrong_html_lang_is_refused(self) -> None:
        page = self.root / "wiki" / "en" / "moteur.html"
        page.write_text(page.read_text(encoding="utf-8").replace('lang="en"', 'lang="fr"'), encoding="utf-8")
        with self.assertRaisesRegex(build_wiki.WikiError, "html lang"):
            build_wiki.build(self.root)

    def test_page_without_english_title_is_refused(self) -> None:
        path = self.root / "wiki" / "wiki.json"
        reg = json.loads(path.read_text(encoding="utf-8"))
        del reg["pages"][1]["title"]["en"]
        path.write_text(json.dumps(reg), encoding="utf-8")
        with self.assertRaisesRegex(build_wiki.WikiError, "title"):
            build_wiki.build(self.root)

    def test_unknown_language_is_refused(self) -> None:
        path = self.root / "wiki" / "wiki.json"
        reg = json.loads(path.read_text(encoding="utf-8"))
        reg["languages"] = ["fr", "xx"]
        path.write_text(json.dumps(reg), encoding="utf-8")
        with self.assertRaisesRegex(build_wiki.WikiError, "languages"):
            build_wiki.build(self.root)


class HelperTest(unittest.TestCase):
    def test_markdown_cell(self) -> None:
        self.assertEqual(build_wiki.md_inline("~~old~~ **new** `x<y>`"), "<strong>new</strong> <code>x&lt;y&gt;</code>")

    def test_wav_and_png_headers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "a.wav"
            wav.write_bytes(wav_bytes(frames=8000, rate=8000))
            self.assertEqual(build_wiki.wav_info(wav), (1, 8000, 8, 1.0))
            png = Path(tmp) / "a.png"
            png.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 240, 160) + bytes(9))
            self.assertEqual(build_wiki.png_size(png), (240, 160))
            png.write_bytes(b"GIF89a" + bytes(30))
            with self.assertRaises(build_wiki.WikiError):
                build_wiki.png_size(png)


if __name__ == "__main__":
    unittest.main()
