"""function_index.py: a synthetic project read, malformed input refused, the page kept fresh."""

import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "scripts"))

import function_index  # noqa: E402

HEADER = "address,name,type,confidence,evidence\n"
A_FILE = '''/* rom:0x100..0x200 -- two functions. */
#include "a.h"

#define PAGE(name, text) \\
void name(void)          \\
{                        \\
    Screen_Draw(text);   \\
}

static inline s32 Twice(s32 value) { return value * 2; }

/* rom:0x100 -- the screen drawn, its brace '{' kept apart. Then more. */
void Screen_Draw(s32 text)
{
    if (text == '{')
        Kept_Run(Twice(text));
}

PAGE(Page_Draw, 3)

void sub_08000180(void)
{
}

s32 Old_Style(world, count)
    struct World *world;
    s32 count;
{
    return 0;
}
'''
KEPT = '''/* rom:0x200..0x210 -- what runs. Arguments: none.
 *
 * Kept in assembly. */

	.thumb
	.global Kept_Run
	.thumb_func
Kept_Run:
	ldr	r0, .LPool
	bx	lr
.LPool:	.4byte	Old_Style
	.4byte	Page_Draw
'''


def a_project(root: Path, rows: str = "") -> None:
    (root / "ghidra").mkdir()
    (root / "src" / "game" / "asm").mkdir(parents=True)
    (root / "docs").mkdir()
    (root / "ghidra" / "symbols.csv").write_text(
        HEADER + (rows or "0x08000100,Screen_Draw,thumb_func,candidate,x\n"
                          "0x08000140,Page_Draw,thumb_func,candidate,src/game/a.c: a page\n"
                          "0x08000190,Old_Style,thumb_func,candidate,x\n"
                          "0x08000200,Kept_Run,thumb_func,candidate,x\n"), encoding="utf-8")
    (root / "src" / "game" / "a.c").write_text(A_FILE, encoding="utf-8")
    (root / "src" / "game" / "asm" / "kept_run.s").write_text(KEPT, encoding="utf-8")


class TestFunctionIndex(unittest.TestCase):
    def read(self, rows: str = ""):
        with tempfile.TemporaryDirectory() as folder:
            a_project(Path(folder), rows)
            return function_index.build(Path(folder))

    def test_a_synthetic_project_is_indexed(self):
        found = self.read()
        by = {f.name: f for f in found}
        # the inline one has no code of its own; the macro's and the old-style one are found
        self.assertEqual(set(by), {"Screen_Draw", "Page_Draw", "sub_08000180", "Old_Style", "Kept_Run"})
        self.assertEqual(by["Screen_Draw"].role, "the screen drawn, its brace '{' kept apart")
        self.assertEqual(by["sub_08000180"].role, "does nothing")
        self.assertEqual(by["sub_08000180"].address, 0x08000180)
        self.assertEqual(by["Old_Style"].role, "answers 0")
        self.assertEqual(by["Page_Draw"].role, "a page")
        self.assertEqual(by["Kept_Run"].role, "what runs")
        self.assertEqual(by["Kept_Run"].language, "assembly, Thumb")
        self.assertEqual(by["Screen_Draw"].used_by, {"Page_Draw"})
        self.assertEqual(by["Kept_Run"].used_by, {"Screen_Draw"})
        # the word it loads is its own use; the word after it is not
        self.assertEqual(by["Kept_Run"].uses, {"Old_Style"})
        page = function_index.render(found)
        self.assertIn("[`Kept_Run`](../src/game/asm/kept_run.s)", page)
        self.assertLess(page.index("### [`game/a.c`]"), page.index("### [`game/asm/kept_run.s`]"))
        self.assertIn("used by: Screen_Draw", function_index.show(found, "Kept_Run"))
        with self.assertRaisesRegex(ValueError, "no function of src/ is called Nobody"):
            function_index.show(found, "Nobody")

    def test_a_packed_routine_stands_at_its_stream(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            a_project(root)
            (root / "src" / "packed").mkdir()
            (root / "src" / "packed.csv").write_text("source,stream,evidence\nsrc/packed/mix.s,sMix,x\n", encoding="utf-8")
            source = root / "src" / "packed" / "mix.s"
            source.write_text("/* rom:0x300..0x310 -- the mixer. More. */\n\t.global\tMix_Run\nMix_Run:\n\tbx\tlr\n",
                              encoding="utf-8")
            (root / "src" / "game" / "b.c").write_text("void sub_08000280(void)\n{\n    Unpack(sMix);\n}\n",
                                                       encoding="utf-8")
            mix = {f.name: f for f in function_index.build(root)}["Mix_Run"]
            self.assertEqual((mix.address, mix.language, mix.role), (0x08000300, "assembly, ARM, packed", "the mixer"))
            self.assertEqual(mix.used_by, {"sub_08000280"})
            source.write_text("/* no address */\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no rom:0x address"):
                function_index.build(root)

    def test_assembly_comments_and_directives(self):
        text = ("/* rom:0x200 -- two. */\n\t.thumb\n/* The first one. */\n\t.global A\nA:\n\tbl\tC\n"
                "\t.word\t1\t\t/* a value */\n\n\t.global B\nB:\n\tbx\tlr\n")
        known = {name: {"type": "arm_func"} for name in "AB"}
        first, second = function_index.functions_of_assembly(text, "src/a.s", known)
        self.assertEqual((first.role, second.role), ("The first one", ""))
        self.assertIn("C", first.uses)
        self.assertNotIn("B", first.uses)                # its .global line is not a use

    def test_a_malformed_address_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not 0x and eight digits"):
            self.read("8000100,Screen_Draw,thumb_func,candidate,x\n")

    def test_a_file_without_an_address_is_refused(self):
        with self.assertRaisesRegex(ValueError, "no function has an address"):
            function_index.by_file([function_index.Function("Lost", "src/game/b.c", "C")])

    def test_braces_that_never_close_are_refused(self):
        with self.assertRaisesRegex(ValueError, "never close"):
            function_index.functions_of_c("void A(void)\n{\n    if (1) {\n}\n", "a.c")

    def test_the_project_page_is_fresh(self):
        found = function_index.build(PROJECT)
        self.assertEqual((PROJECT / function_index.PAGE).read_text(encoding="utf-8"),
                         function_index.render(found, function_index.read_tables(PROJECT)), "rerun scripts/function_index.py --write")
        self.assertEqual([f.name for f in found if not f.role], [])
        # every function that symbols.csv names is written somewhere under src/
        self.assertEqual(set(function_index.read_symbols(PROJECT)) - {f.name for f in found}, set())


if __name__ == "__main__":
    unittest.main()
