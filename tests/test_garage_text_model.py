"""The garage's texts over its renderer's page: which texts and pictures each panel draws, on a made-up cartridge."""
import struct
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import garage_text_model as model  # noqa: E402

PAGE = bytes(model.menus.WIDTH * model.menus.HEIGHT)
CAR, PRICE = 0x1234, 75


def cartridge() -> bytes:
    rom = bytearray(0x790000)
    for car in range(model.CAR_COUNT):            # car n: gate n, NFS for car 0
        struct.pack_into("<IHBB", rom, model.CAR_NAMES + model.CAR_BYTES * car, CAR + car, PRICE, car, car == 0)
    rom[model.LIST_CARS:model.LIST_CARS + model.CAR_COUNT] = bytes(range(model.CAR_COUNT))
    rom[model.NAMED_WHEN_LOCKED + 5] = 1                       # row 5 named even when locked
    rom[model.UNKNOWN_TEXT:model.UNKNOWN_TEXT + 5] = b"????\0"
    struct.pack_into("<13B", rom, model.GARAGE_MENUS, 2, 0, *bytes(10), 0xFF)      # the top menu: rows 0 and 1
    struct.pack_into("<IbBBBiI", rom, model.GARAGE_ROWS, 0x500, 3, 0, 0xFF, 0, 0, model.ROM + 0x1000)  # a body kit
    struct.pack_into("<IbBBBiI", rom, model.GARAGE_ROWS + 16, 0x501, 4, 1, 0xFF, 0, 0, model.ROM + 0x1000)
    struct.pack_into("<4I", rom, 0x1000, 0x600, 0x601, 0x602, 0x603)
    rom[model.STEPS + 4 * 3:model.STEPS + 4 * 3 + 4] = bytes((1, 1, 1, 1))
    rom[model.FIELD_HIGHEST + 3] = 4
    rom[model.LOOKS_FOR_SALE + model.SALE_BYTES * (1 * model.LOOKS_A_STEP + 3) + 7] = 9     # step 2's gate: 9
    return bytes(rom)


TABLES = SimpleNamespace(rom=cartridge(), fonts=SimpleNamespace(styles={model.menus.SMALL: None}))


def drawn(look: model.Look) -> list[tuple]:
    """The texts and pictures a page draws, in order."""
    calls: list[tuple] = []

    def say(page, text, x, y, colour=0, align=0, style=0):
        calls.append(("say", text, x, y, colour))

    with mock.patch.object(model.Page, "say", say), \
            mock.patch.object(model.Page, "resolve", lambda page, text: b"TEXT"), \
            mock.patch.object(model.Page, "put", lambda page, number, x, y: calls.append(("put", number, x, y))), \
            mock.patch.object(model.menus.Page, "hints", lambda page, flags: calls.append(("hints", flags))), \
            mock.patch.object(model.menus.results, "text_width", lambda fonts, style, text: 40):
        model.panel(TABLES, look, PAGE)
    return calls


def framed(look: model.Look) -> list[tuple]:
    """What Garage_DrawFrame draws after its two bands."""
    calls: list[tuple] = []
    with mock.patch.object(model.Page, "say", lambda page, text, x, y, *rest, **named: calls.append((text, x, y))), \
            mock.patch.object(model.Page, "resolve", lambda page, text: b"PTS"), \
            mock.patch.object(model.Page, "put", lambda page, number, x, y: calls.append(("put", number))), \
            mock.patch.object(model.menus.Page, "hints", lambda page, flags: calls.append(("hints", flags))):
        model.frame(TABLES, look, PAGE, bytes(range(256)) * 150)
    return calls


class Frame(unittest.TestCase):
    menus = model.menus

    def test_the_bands_copied_from_the_picture(self) -> None:
        picture = bytes(range(256)) * 150
        with mock.patch.object(model.Page, "say"), mock.patch.object(model.Page, "put"), \
                mock.patch.object(model.Page, "resolve", lambda page, text: b""), \
                mock.patch.object(model.menus.Page, "hints"):
            made = model.frame(TABLES, model.Look(model.MENU), PAGE, picture)
        width = self.menus.WIDTH
        self.assertEqual(made[:216], picture[:216])
        self.assertEqual(made[216:width], bytes(width - 216))                  # beyond the top band
        self.assertEqual(made[144 * width + 15:144 * width + 239], picture[144 * width + 15:144 * width + 239])
        self.assertEqual(made[159 * width:], bytes(width))                      # the last line kept
        with mock.patch.object(model.Page, "say") as say:
            self.assertEqual(model.frame(TABLES, model.Look(model.MENU), PAGE, picture, texts=False), made)
        say.assert_not_called()

    def test_the_hints_by_panel_and_by_what_is_owned(self) -> None:
        menus = self.menus
        self.assertEqual(framed(model.Look(model.LIST, row=2))[-1], ("hints", menus.PURCHASE))
        self.assertEqual(framed(model.Look(model.LIST, row=2, owned=4, car_progress=9))[-1],
                         ("hints", menus.BACK | menus.UPGRADE))
        self.assertEqual(framed(model.Look(model.LIST, row=3, owned=4, car_progress=9))[-1],
                         ("hints", menus.BACK | menus.PURCHASE))
        self.assertEqual(framed(model.Look(model.LIST, row=2, owned=4, car_progress=9, first_bought=True))[-1],
                         ("hints", menus.PURCHASE))
        self.assertEqual(framed(model.Look(model.UNUSED))[-1], ("hints", menus.ONLY_BACK))
        self.assertEqual(framed(model.Look(model.MENU))[-1], ("hints", menus.MENU_HINTS))

    def test_the_title_and_the_points(self) -> None:
        menus = self.menus
        calls = framed(model.Look(model.MENU, points=35, career_done=True))
        self.assertEqual(calls[:3], [("TEXT_GARAGE", 20, 3), (b"35 PTS", 208, 5), ("put", menus.PICTURE_DONE)])
        self.assertEqual(framed(model.Look(model.LOOKS))[0][0], "TEXT_VISUAL")
        self.assertEqual(framed(model.Look(model.LIST, link=True)),
                         [("TEXT_SELECT_CAR", 20, 3), ("hints", menus.MENU_HINTS)])

    def test_refused(self) -> None:
        for look, picture in ((model.Look(model.MENU), b"short"), (model.Look(4), PAGE),
                              (model.Look(model.LIST, row=18), PAGE)):
            with self.subTest(look=look), self.assertRaises(ValueError):
                with mock.patch.object(model.Page, "say"), mock.patch.object(model.Page, "put"), \
                        mock.patch.object(model.Page, "resolve", lambda page, text: b""):
                    model.frame(TABLES, look, PAGE, picture)


class CarsList(unittest.TestCase):
    def test_a_car_for_sale_its_name_price_labels_and_arrows(self) -> None:
        calls = drawn(model.Look(model.LIST, row=2, wait=-1, car_progress=10, frame=0x18, race_frames=8))
        self.assertEqual(calls[0], ("say", CAR + 2, 120, 24, 16))
        self.assertEqual(calls[1], ("say", b"TEXT " + str(PRICE).encode() + b" TEXT", 120, 40, model.RED))
        self.assertEqual([call[1] for call in calls[2:5]], ["TEXT_TOPSPEED", "TEXT_ACCELERATION", "TEXT_HANDLING"])
        self.assertEqual(calls[5:], [("put", 196, 80, 24), ("put", 197, 144, 24)])

    def test_a_locked_car_hidden_and_the_nfs_mark(self) -> None:
        hidden = drawn(model.Look(model.LIST, row=3, wait=0, car_progress=1))
        self.assertEqual(hidden[0][1:3], (b"????", 120))
        self.assertEqual(hidden[1][1], "TEXT_CAR_IS_LOCKED")
        self.assertFalse([call for call in hidden if call[0] == "put"])          # the wait is not below 0
        named = drawn(model.Look(model.LIST, row=0, wait=2, owned=1, frame=0x18))
        self.assertEqual([call[1] for call in named[:3]], [CAR, "TEXT_NFS", "TEXT_YOU_OWN_THIS_CAR"])

    def test_gate_99_opens_on_the_distance(self) -> None:
        car = model.Car(CAR, PRICE, model.GATE_BY_SCORE, False)
        self.assertEqual([model.lock_state(model.Look(0, distance=d), car, 0) for d in (499, 500)],
                         [model.LOCKED, model.AVAILABLE])

    def test_a_shoulder_held_draws_nothing(self) -> None:
        self.assertEqual(drawn(model.Look(model.LIST, row=2, held=model.SHOULDERS)), [])


class CarMenu(unittest.TestCase):
    def test_greyed_rows(self) -> None:
        calls = drawn(model.Look(model.MENU, row=16, cursor=1, frame=0))
        self.assertEqual([call[4] for call in calls], [model.RED, model.menus.GREY, model.menus.GOLD,
                                                       model.menus.GREY])

    def test_the_unused_panel_draws_nothing(self) -> None:
        self.assertEqual(drawn(model.Look(model.UNUSED, row=2, wait=-1)), [])


class Looks(unittest.TestCase):
    def test_the_rows_a_car_without_body_kit_cannot_change(self) -> None:
        calls = drawn(model.Look(model.LOOKS, current_car=4, cursor=1, frame=0x18))
        self.assertEqual(calls[1:3], [("say", 0x500, 8, 44, model.menus.GREY), ("say", 0x501, 8, 56, 0)])
        self.assertEqual(calls[-1], ("hints", model.menus.MENU_HINTS))

    def test_a_locked_level_tried(self) -> None:
        kept = bytearray(11)
        kept[3] = 2                                             # step 2, behind gate 9
        calls = drawn(model.Look(model.LOOKS, levels_shown=True, field=3, kept=bytes(kept), parts_progress=5))
        self.assertEqual(calls[1], ("put", model.PICTURE_LOCKED, 84, 114))
        self.assertEqual(calls[2:4], [("say", b"2", 88, 116, 0), ("say", 0x601, 100, 116, 0)])
        self.assertEqual(calls[4:6], [("put", 196, 70, 115), ("put", 197, 142, 115)])
        self.assertEqual(calls[6][1], "TEXT_PART_IS_LOCKED")

    def test_refused(self) -> None:
        for look in (model.Look(4), model.Look(model.LIST, row=18), model.Look(model.LOOKS, menu=3),
                     model.Look(model.LOOKS, cursor=2)):
            with self.subTest(look=look), self.assertRaises(ValueError):
                drawn(look)
        with self.assertRaises(model.Leaving):
            drawn(model.Look(model.LOOKS, pressed=model.BUTTON_B))
        with self.assertRaises(ValueError):
            model.panel(TABLES, model.Look(model.LIST), b"short")


if __name__ == "__main__":
    unittest.main()
