"""results_page_model: the results screen's page on a made font, without the cartridge."""

import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import results_page_model as model  # noqa: E402

NAMES = ("EVENTRESULTS", "EVENT", "POSITION", "TIME2", "FASTEST_LAP_TIME", "NA", "FINISH", "NAME", "TIME", "FAILED",
         "TIMED_OUT", "DISQUALIFIED", "KNOCKED_OUT", "EVENT_FAILED", "MINI_SCORE", "SCORE_TO_BEAT", "RESTART",
         "NEWEVENT", "QUIT", "GARAGE", "BACK", "CONTINUE", "OK", "YES", "NO", "CIRCUIT", "DRAG", "DRIFT", "LAP_KO",
         "TIMETRIAL", "FREE_RUN", "YOU_HAVE_WON", "YOU_LOST")


def tables() -> model.Tables:
    """A font whose glyph of a character is its code: 2 by 2 cells, 2 wide, of the texels 1 and 0."""
    cells = b"\0" * 4 + b"\1\0\0\1" * 223
    style = model.Style(2, 2, 2, 0, bytes([2]) * 224, (0,) * 224, cells)
    texts = {f"TEXT_{name}": name.encode() for name in NAMES}
    glyphs = bytes(code if 32 < code < 224 else 0 if code == 32 else 0xFF for code in range(256))
    return model.Tables(bytes([5]) * (240 * 160), bytes([9]) * (40 * 22), glyphs, {2: style, 0x30: style},
                        {language: dict(texts, TEXT_TIME="X" .encode()) if language == "french" else texts
                         for language in model.TEXT_ORDER}, (b"ONE", b"TWO", b"THREE"), b"??", (0x7FFF,) * 256)


def rows(*first: int) -> dict:
    times = list(first) + [0] * (4 - len(first))
    return {"cars": [0, 1, 2, 3], "first": times, "second": list(times), "points": [0] * 4, "order": [0, 1, 2, 3],
            "drivenCars": [0] * 4}


class Text(unittest.TestCase):
    def test_width_and_place(self):
        made, page = tables(), bytearray(240 * 160)
        self.assertEqual(model.text_width(made, made.styles[2], b"AB\x01~"), 6)     # no glyph: nothing; a gap
        model.draw_text(made, page, 2, b"AB", 10, 1, model.RIGHT, 8)
        self.assertEqual([at for at, texel in enumerate(page) if texel], [246, 248, 487, 489])
        self.assertEqual(page[246], 9)                                              # the texel and the colour

    def test_wrapped(self):
        made, page = tables(), bytearray(240 * 160)
        model.draw_wrapped(made, page, 240, made.styles[2], b"AA BB", 0, 0, 6, 2, 0)
        self.assertEqual({at // 240 for at, texel in enumerate(page) if texel}, {0, 1, 2, 3})
        page = bytearray(240 * 160)
        model.draw_wrapped(made, page, 240, made.styles[2], b"AA BB", 0, 0, 6, 1, 0)
        self.assertEqual({at // 240 for at, texel in enumerate(page) if texel}, {0, 1})

    def test_times(self):
        self.assertEqual(model.format_time(6199, 0), b"01:01")
        self.assertEqual(model.format_time(-400000, 2), b"59:59")
        self.assertEqual(model.format_time(6199, 1), b"01'01\"")

    def test_missing_translation(self):
        self.assertEqual(model.resolve(tables(), 1, "TEXT_TIME"), b"??")


class Page(unittest.TestCase):
    def test_same_row_for_every_order(self):
        made = tables()
        screen = model.Screen(model.CIRCUIT, rows=rows(300, 200, 100), cars=3, name=b"ME")
        sorted_rows = {"cars": [2, 1, 0, 3], "first": [100, 200, 300, 0], "second": [100, 200, 300, 0],
                       "points": [0] * 4, "order": [2, 1, 0, 3], "drivenCars": [0] * 4}
        again = model.Screen(model.CIRCUIT, rows=sorted_rows, cars=3, name=b"ME")
        self.assertEqual(model.page(made, screen), model.page(made, again))

    def test_the_cursor_blinks_in_the_menu_only(self):
        made = tables()
        menu = [model.page(made, model.Screen(model.CIRCUIT, 1, 2, lit=lit, rows=rows(1), name=b"ME"))
                for lit in (False, True)]
        lines = {at // 240 for at in range(240 * 160) if menu[0][at] != menu[1][at]}
        self.assertEqual(lines, {48, 49})                       # the third line
        summary = [model.page(made, model.Screen(model.CIRCUIT, 0, 2, lit=lit, rows=rows(1), name=b"ME"))
                   for lit in (False, True)]
        self.assertEqual(*summary)

    def test_other_page_holds_the_names(self):
        made = tables()
        page = model.page(made, model.Screen(model.DRAG, rows=rows(1, 2), cars=2, name=b"ME"), other=True)
        self.assertEqual({at // 240 for at, texel in enumerate(page) if texel != 5}, {88, 89, 100, 101})
        self.assertEqual(min(at % 240 for at, texel in enumerate(page) if texel != 5), 92)

    def test_lost_and_knocked_out(self):
        made = tables()
        lost = [model.page(made, model.Screen(model.KNOCK_OUT, race_phase=phase, rows=rows(2, 1), cars=2, name=b"ME"))
                for phase in (4, 8)]
        red = [sum(texel == 1 + model.RED for texel in page) for page in lost]
        self.assertEqual(red, [2 * len(b"KNOCKED_OUT"), 2 * len(b"FAILED")])

    def test_sprint_has_its_picture(self):
        page = model.page(tables(), model.Screen(model.SPRINT, rows=rows(1), name=b"ME"))
        self.assertEqual((page[136 * 240 + 4], page[157 * 240 + 43], page[158 * 240 + 4]), (9, 9, 5))

    def test_refused(self):
        made = tables()
        for screen in (model.Screen(model.CIRCUIT, 1, linked=True, rows=rows(1)), model.Screen(8, rows=rows(1)),
                       model.Screen(model.DRAG, linked=True, rows=rows(1), results_car=1),
                       model.Screen(model.SPRINT, 1, rows=rows(1)), model.Screen(model.DRIFT, 3, rows=rows(1)),
                       model.Screen(model.CIRCUIT, cars=5, rows=rows(1))):
            with self.assertRaises(ValueError):
                model.page(made, screen)


class Linked(unittest.TestCase):
    """A link race's summary: the player's own car, won or lost by the car that ended the race."""

    def said(self, screen: model.Screen) -> list[tuple]:
        calls = []
        with mock.patch.object(model, "draw_text", lambda tables, page, style, text, x, y, align, colour:
                               calls.append((text, x, y, colour))):
            model.page(tables(), screen)
        return calls

    def test_won_and_lost(self):
        won = self.said(model.Screen(model.DRAG, linked=True, rows=rows(11356, 8700), cars=2, results_car=1,
                                     ending_car=1, race_phase=2))
        self.assertEqual([text for text, *_ in won[1:]],
                         [b"EVENT", b"DRAG", b"POSITION", b"1", b"TIME2", b"01:27", b"YOU_HAVE_WON", b"  { CONTINUE"])
        self.assertEqual(won[-2][1:3], (120, 84))                   # 24 lines under the last, centred
        lost = self.said(model.Screen(model.DRAG, linked=True, rows=rows(11356, 8700), cars=2, results_car=0,
                                      ending_car=1, race_phase=2))
        self.assertEqual([lost[k][0] for k in (4, 6, 7)], [b"NA", b"NA", b"YOU_LOST"])

    def test_the_link_modes_a_quit_and_a_wreck(self):
        quit = self.said(model.Screen(model.LINK_CIRCUIT, linked=True, rows=rows(100), race_phase=model.QUIT))
        self.assertEqual([text for text, *_ in quit[1:]], [b"EVENT", b"CIRCUIT", b"POSITION", b"NA", b"TIME2", b"NA",
                                                           b"FASTEST_LAP_TIME", b"NA", b"QUIT", b"  { CONTINUE"])
        wrecked = self.said(model.Screen(model.CIRCUIT, linked=True, rows=rows(100, 200), cars=2, results_car=0,
                                         ending_car=1, race_phase=model.FAILED))
        self.assertEqual(wrecked[4][0], b"1")                       # the other car was wrecked: won
        sprint = self.said(model.Screen(model.LINK_SPRINT, linked=True, rows=rows(100)))
        self.assertEqual([text for text, *_ in sprint], [b"EVENTRESULTS", b"  { CONTINUE"])


class Box(unittest.TestCase):
    def test_one_line_and_two(self):
        made, under = tables(), bytes(240 * 160)
        one = model.box(made, under, b"A", 0)
        self.assertEqual({at // 240 for at, texel in enumerate(one) if texel}, set(range(56, 90)))
        two = model.box(made, under, b"A" * 60 + b" " + b"B" * 35, 0)
        self.assertEqual({at // 240 for at, texel in enumerate(two) if texel}, set(range(48, 98)))
        self.assertEqual((one[56 * 240 + 20], one[57 * 240 + 21]), (model.BOX_FRAME, model.BOX_FILL))

    def test_the_selected_button(self):
        made, under = tables(), bytes(240 * 160)
        no, yes = (model.box(made, under, b"A", 0, True, selected) for selected in (0, 1))
        self.assertNotEqual(no, yes)
        row = (56 + 34 - 17 - 2) * 240 + 20
        self.assertEqual((no[row + 40], no[row + 150], yes[row + 40], yes[row + 150]),
                         (model.GOLD, model.BOX_FILL, model.BOX_FILL, model.GOLD))

    def test_refused(self):
        with self.assertRaises(ValueError):
            model.box(tables(), b"", b"A", 0)
        with self.assertRaises(ValueError):
            model.draw_line(bytearray(16), 4, 1, 0, 0, 2, 2)


class Fade(unittest.TestCase):
    def test_up_and_down(self):
        self.assertEqual(model.faded((0x7FFF, 3), 16), (0, 0))
        self.assertEqual(model.faded((0x7FFF, 3), 14), (4 | 4 << 5 | 4 << 10, 3))
        self.assertEqual(model.faded((0x7FFF, 3), 0), (0x7FFF, 3))
        self.assertEqual(model.faded((0x7FFF, 3), -14), (27 | 27 << 5 | 27 << 10, 0))
        with self.assertRaises(ValueError):
            model.faded((0,), 18)


if __name__ == "__main__":
    unittest.main()
