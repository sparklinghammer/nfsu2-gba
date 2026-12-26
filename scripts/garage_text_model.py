r"""The garage's texts, drawn texel by texel over the page its renderer leaves, as the game draws them.

Each frame of the garage (``Garage_Run``) ends with the room and the car drawn by the race's renderer
(``GarageScene_RunFrame``, worked out by ``sector_pixels_model.py`` and ``entity_pixels_model.py``), then the car's
panel (``Garage_DrawCarPanel``) and the arrows beside the car's name (``Garage_DrawArrows``) over them, on the same
page. ``panel`` gives that page from the page the renderer left and what the drawers read (a ``Look``).

By the context's ``garageMode``:

- 0, the cars' list: once the panel's wait (``garageWait``) is at most 2, the car's name small and centred at
  (120, 24), blinking white and green by ``gRaceFrames`` (``TITLE_BLINK``); "????" for a locked car whose row hides its
  name (``sCarRowNamedWhenLocked``); NFS large and green at (190, 112) for an NFS car while ``MENU_BLINK_LIT``. Then
  in red at (120, 40) the car's state: locked, owned, or "COST <price> PTS"; then TOPSPEED, ACCELERATION and HANDLING
  small and white at (60, 102), (60, 114) and (60, 126). In a link game the row's number in place of the name, at
  (120, 28), and no state.
- 1, a car's menu (outside a link game): the car's name in red at (8, 28), then VISUAL, PERFORMANCE and RETURN TO
  EVENT GRID from y = 46, 12 lines apart, the row under the cursor (``garageCursor``) blinking white and gold. VISUAL
  is grey off the cursor (white on it) for the list's last two rows, 16 and 17; the last row is grey outside a
  career race.
- 2, a panel nothing in the game sets: nothing.

With L or R held the frame ends before the car's panel and the arrows: the renderer's page is shown as it is.

The arrows (pictures 196 and 197, lit) are drawn on the cars' list only (``Garage_Run`` calls ``Garage_DrawArrows``
for ``PANEL_LIST``), while the wait is below 0: at 100 less and 124 plus half the width of the car's name ("????" while the context's ``trackAnimation3On`` is set; the link's car's
name in a link game), at y = 24.

Panel 3, the car's looks, draws its own menu (``CarMenu_Draw``, called by ``CarMenu_Run`` after the room and before it
reads the buttons): the car's name in red at (8, 28), then either the menu's rows (``sGarageMenus``, ``sGarageRows``)
small from (8, 44), 12 lines apart, the row under the cursor blinking white and gold and a row the car cannot change
(a body kit's row for the cars 4, 9 and 13) grey, white under the cursor; or, once a row's levels are shown, the
level tried (``gKeptProfile``) at y = 116: its option's name centred at 120 with its step's number 12 pixels before
it, a picture 16 pixels before it (locked while its look's gate is past the catalogue, fitted when the car has that
level, not fitted otherwise), the large arrows 30 pixels before and 2 after it, dark at either end, and under it
PART IS LOCKED or UPGRADE INSTALLED in red. Then the hints (BACK, SELECT). With a shoulder button held, the hints
alone. On its first frame (``screenStarted`` 0) the menu's first row and the field are set before the drawing. B on
the top menu leaves the looks: the garage's frame then runs the renderer again over the page and draws the car's menu;
such a frame is refused (``Leaving``).

The garage's frame (``Garage_DrawFrame``), drawn when the garage opens, when a panel changes and on the cars'
list when the panel's wait reaches 1, is drawn on both pages (``frame``): two bands of the picture in
``gPictureBuffer`` copied, (0, 0) 216 by 20 and (15, 144) 224 by 15 (``Pages_CopyImageRect``), then, with the
context's ``titleAsLine`` set, the title (GARAGE, VISUAL on the looks, SELECT CAR in a link game), the points with
the car or the star beside them (outside a link game) and the hints: BACK alone on panel 2; on the cars' list
PURCHASE, or once a car is owned and none bought without a profile (``gFirstCarBought``) BACK and UPGRADE for an
owned car, BACK and PURCHASE otherwise; BACK and SELECT elsewhere and in a link game.

Pure functions, no emulator; ``probe_garage_pixels.py --texts`` compares them with the game's pages.
"""

from __future__ import annotations

import dataclasses
import struct

import menu_page_model as menus

ROM = 0x08000000
CAR_NAMES, CAR_BYTES, CAR_COUNT = 0x78DE34, 8, 18                  # sCarMenuNames: name, price, gate, isNfsCar
LIST_CARS, NAMED_WHEN_LOCKED, UNKNOWN_TEXT = 0x78BEDC, 0x78BEEE, 0x756B78   # sGarageListCars, sCarRow..., "????"
GREEN, RED = 16, menus.RED
LIST, MENU, UNUSED, LOOKS = 0, 1, 2, 3                              # the PANEL_ values
LOCKED, OWNED, AVAILABLE = 1, 2, 3                                  # Car_GetLockState
GATE_BY_SCORE, GATE_DISTANCE = 99, 499
NAME_X, NAME_Y, STATE_Y, NFS_X, NFS_Y = 120, 24, 40, 190, 112
STAT_X, STAT_Y, STAT_STEP = 60, 102, 12
MENU_X, MENU_Y, MENU_ROWS_Y, MENU_STEP = 8, 28, 46, 12
ARROW_LEFT, ARROW_RIGHT, ARROW_LEFT_X, ARROW_RIGHT_X, ARROW_Y = 196, 197, 100, 124, 24
SPECIAL_ROWS = (16, 17)
GARAGE_MENUS, MENU_BYTES, GARAGE_ROWS, ROW_BYTES = 0x78D35C, 13, 0x78D384, 16      # sGarageMenus, sGarageRows
LOOKS_FOR_SALE, SALE_BYTES, LOOKS_A_STEP = 0x78DEC4, 12, 11                       # sLooksForSale: gate at +7
FIELD_HIGHEST, STEPS, NO_FIELD, NO_MENU = 0x78E0D4, 0x78E0DF, -1, -1             # sGarageFieldMaxLevels, steps
LOOKS_ROWS_Y, LOOK_Y, CENTRE_X, FIELD_PAINT, FIELD_LAST_OPTION = 44, 116, 120, 6, 47
NO_BODY_KIT = (4, 9, 13)
PICTURE_FITTED, PICTURE_NOT_FITTED, PICTURE_LOCKED = 67, 68, 70
BUTTON_B, SHOULDERS = 0x002, 0x300
LINK_CAR_TEXTS = 9                                                   # the link's car's name: string 9 + choice


@dataclasses.dataclass(frozen=True)
class Look:
    """What the car's panel and the arrows read, once the renderer has drawn."""

    mode: int                       # the context's garageMode
    row: int = 0                    # gCarListRow
    wait: int = -1                  # the context's garageWait
    cursor: int = 0                 # the context's garageCursor
    link: bool = False              # gLinkMode set
    career_race: bool = False       # the context's careerRace
    hidden: bool = False            # the context's trackAnimation3On: the question mark shown
    owned: int = 0                  # the context's ownedCars, a bit a car
    car_progress: int = 0           # the context's carProgress
    distance: int = 0               # the context's stats[STAT_DISTANCE]
    link_car: int = 0               # gLinkCarChoice
    language: int = 0
    frame: int = 0                  # gFrameCount: MENU_BLINK_LIT
    race_frames: int = 0            # gRaceFrames: TITLE_BLINK
    # the looks (panel 3)
    held: int = 0                   # gKeysHeld
    pressed: int = 0                # gKeysPressed
    started: bool = True            # the context's screenStarted
    menu: int = 0                   # the context's garageMenu
    first_row: int = 0              # the context's garageMenuFirstRow
    field: int = NO_FIELD           # the context's packageField, signed
    levels_shown: bool = False      # the context's levelsShown
    parts_progress: int = 0         # the context's partsProgress
    current_car: int = 0            # gCurrentCar
    kept: bytes = bytes(11)         # gKeptProfile.partLevels: the levels tried
    fitted: bytes = bytes(11)       # gCarProfiles[gGarageCar].partLevels
    # the garage's frame
    points: int = 0                 # the context's points
    career_done: bool = False       # the context's careerDone
    first_bought: bool = False      # gFirstCarBought


@dataclasses.dataclass(frozen=True)
class Car:
    name: int
    price: int
    gate: int
    nfs: bool


def cars(rom: bytes) -> tuple[Car, ...]:
    """sCarMenuNames."""
    return tuple(Car(*struct.unpack_from("<IHBB", rom, CAR_NAMES + CAR_BYTES * car)[:3],
                     bool(rom[CAR_NAMES + CAR_BYTES * car + 7])) for car in range(CAR_COUNT))


def lock_state(look: Look, car: Car, number: int) -> int:
    """Car_GetLockState: locked below its gate (gate 99 by the distance driven), else owned or for sale."""
    gate_open = look.distance > GATE_DISTANCE if car.gate == GATE_BY_SCORE else car.gate <= look.car_progress
    if not gate_open:
        return LOCKED
    return OWNED if look.owned >> number & 1 else AVAILABLE


class Leaving(ValueError):
    """A frame that leaves the looks: the renderer runs a second time, over the texts."""


class Page(menus.Page):
    """The page the renderer left, and the menus' ways to draw on it."""

    def __init__(self, tables: menus.Tables, look: Look, base: bytes) -> None:
        if len(base) != menus.WIDTH * menus.HEIGHT:
            raise ValueError("not a page")
        if not 0 <= look.language < 4:
            raise ValueError("no such language")
        self.tables = tables
        self.look = menus.Look(0, language=look.language, frame=look.frame)
        self.made = bytearray(base)
        self.said = 0


def lit(count: int) -> bool:
    return menus.lit(count)


def panel(tables: menus.Tables, look: Look, base: bytes) -> bytes:
    """The page once the car's panel and the arrows are drawn over the renderer's."""
    rom = tables.rom
    if not 0 <= look.mode <= LOOKS:
        raise ValueError("a panel not worked out")
    if not 0 <= look.row < CAR_COUNT:
        raise ValueError("no such row of the cars' list")
    page, records = Page(tables, look, base), cars(rom)
    number = look.row if look.link else rom[LIST_CARS + look.row]          # CarAtRow
    if number >= CAR_COUNT:
        raise ValueError("no such car")
    car, title_blink = records[number], ((look.race_frames >> 3) & 1) << 4
    unknown = rom[UNKNOWN_TEXT:rom.index(b"\0", UNKNOWN_TEXT)]
    if look.mode == LOOKS:
        looks(page, look, records)
        return bytes(page.made)
    if look.held & SHOULDERS:                            # ... and before the car's panel
        return bytes(page.made)
    if look.mode == LIST and not look.link:
        if look.wait <= 2:
            state = lock_state(look, car, number)
            if state == LOCKED and rom[NAMED_WHEN_LOCKED + look.row] == 0:
                page.say(unknown, NAME_X, NAME_Y, title_blink, menus.results.CENTRE, menus.SMALL)
            else:
                page.say(car.name, NAME_X, NAME_Y, title_blink, menus.results.CENTRE, menus.SMALL)
                if car.nfs and lit(look.frame):
                    page.say("TEXT_NFS", NFS_X, NFS_Y, GREEN, menus.results.CENTRE, menus.LARGE)
        state = lock_state(look, car, number)
        if state == LOCKED:
            text: int | str | bytes = "TEXT_CAR_IS_LOCKED"
        elif state == OWNED:
            text = "TEXT_YOU_OWN_THIS_CAR"
        else:
            text = page.resolve("TEXT_COST") + b" " + str(car.price).encode() + b" " + page.resolve("TEXT_PTS")
        page.say(text, NAME_X, STATE_Y, RED, menus.results.CENTRE, menus.SMALL)
        stats(page)
    elif look.mode == LIST:
        page.say(str(look.row).encode(), NAME_X, NAME_Y + 4, title_blink, menus.results.CENTRE, menus.SMALL)
        stats(page)
    elif look.mode == MENU and not look.link:
        page.say(car.name, MENU_X, MENU_Y, RED, menus.LEFT, menus.SMALL)

        def colour(row: int) -> int:
            return (menus.WHITE if lit(look.frame) else menus.GOLD) if look.cursor == row else menus.GOLD

        if look.row in SPECIAL_ROWS:
            visual = menus.GREY if look.cursor != 0 else menus.WHITE
        else:
            visual = colour(0)
        page.say("TEXT_VISUAL", MENU_X, MENU_ROWS_Y, visual, menus.LEFT, menus.SMALL)
        page.say("TEXT_PERFORMANCE", MENU_X, MENU_ROWS_Y + MENU_STEP, colour(1), menus.LEFT, menus.SMALL)
        page.say("TEXT_RETURNTOEVENTGRID", MENU_X, MENU_ROWS_Y + 2 * MENU_STEP,
                 colour(2) if look.career_race else menus.GREY, menus.LEFT, menus.SMALL)
    if look.mode == LIST:
        arrows(page, look, records, unknown)
    return bytes(page.made)


FRAME_RECTS = ((0, 0, 216, 20), (15, 144, 224, 15))                # Garage_DrawFrame's: x, y, width, height


def frame(tables: menus.Tables, look: Look, base: bytes, picture: bytes, texts: bool = True) -> bytes:
    """Garage_DrawFrame, over the page given: its bands of the picture held, then (``texts``) the title, the points
    and the hints."""
    if len(picture) != menus.WIDTH * menus.HEIGHT:
        raise ValueError("not a picture")
    if not 0 <= look.mode <= LOOKS:
        raise ValueError("a panel not worked out")
    page = Page(tables, look, base)
    for x, y, width, height in FRAME_RECTS:                         # Pages_CopyImageRect, on both pages
        for line in range(y, y + height):
            at = line * menus.WIDTH + x
            page.made[at:at + width] = picture[at:at + width]
    if not texts:
        return bytes(page.made)
    if look.link:
        page.say("TEXT_SELECT_CAR", menus.TITLE_X, menus.TITLE_Y)
        page.hints(menus.MENU_HINTS)
        return bytes(page.made)
    page.say("TEXT_VISUAL" if look.mode == LOOKS else "TEXT_GARAGE", menus.TITLE_X, menus.TITLE_Y)
    page.say(str(look.points).encode() + b" " + page.resolve("TEXT_PTS"), menus.POINTS_X, menus.POINTS_Y,
             align=menus.RIGHT, style=menus.SMALL)
    page.put(menus.PICTURE_DONE if look.career_done else menus.PICTURE_CAR, menus.CAR_X, menus.CAR_Y)
    if look.mode == UNUSED:
        page.hints(menus.ONLY_BACK)
    elif look.mode == LIST:
        if not 0 <= look.row < CAR_COUNT:
            raise ValueError("no such row of the cars' list")
        number = tables.rom[LIST_CARS + look.row]                    # CarAtRow
        if look.owned and not look.first_bought:
            owned = lock_state(look, cars(tables.rom)[number], number) == OWNED
            page.hints(menus.BACK | (menus.UPGRADE if owned else menus.PURCHASE))
        else:
            page.hints(menus.PURCHASE)
    else:
        page.hints(menus.MENU_HINTS)
    return bytes(page.made)


def menu_rows(rom: bytes, menu: int) -> tuple[int, int, int]:
    """sGarageMenus: the count of rows, the first row's index, the parent menu."""
    if not 0 <= menu < 3:
        raise ValueError("no such garage menu")
    at = GARAGE_MENUS + MENU_BYTES * menu
    return rom[at], rom[at + 1], struct.unpack_from("<b", rom, at + 12)[0]


def garage_row(rom: bytes, row: int) -> tuple[int, int, int, int]:
    """sGarageRows: the name, the field (signed), fitsAnyCar and the options' address."""
    if not 0 <= row < 13:
        raise ValueError("no such garage row")
    name, field, fits, _submenu, _shared, _angle, options = struct.unpack_from("<IbBBBiI", rom,
                                                                                 GARAGE_ROWS + ROW_BYTES * row)
    return name, field, fits, options


def find_step(rom: bytes, field: int, value: int) -> int:
    """Steps_FindStep: the 1-based step the value falls in, 0 for 0 and past the fourth."""
    if value == 0:
        return 0
    for step in range(4):
        size = rom[STEPS + 4 * field + step]
        if value < size + 1:
            return step + 1
        value -= size
    return 0


def looks(page: Page, look: Look, records: tuple[Car, ...]) -> None:
    """CarMenu_Run's drawing (CarMenu_Draw); a frame where B leaves the top menu is refused."""
    rom = page.tables.rom
    count, first, parent = menu_rows(rom, look.menu)
    if not look.started:                                 # the first frame sets the menu up before drawing
        look = dataclasses.replace(look, first_row=first, field=garage_row(rom, first + look.cursor)[1],
                                   levels_shown=False, wait=-1)
    if not 0 <= look.cursor < count:
        raise ValueError("a cursor past the menu's rows")
    shoulders = bool(look.held & SHOULDERS)
    if not shoulders:
        page.say(records[look.current_car].name, MENU_X, MENU_Y, RED, menus.LEFT, menus.SMALL)
        fixed_car = look.current_car in NO_BODY_KIT
        if not look.levels_shown:
            for row in range(count):
                _name, field, fits, _options = garage_row(rom, look.first_row + row)
                fixed = fixed_car and not fits and field > NO_FIELD
                if row == look.cursor:
                    colour = menus.WHITE if fixed or lit(look.frame) else menus.GOLD
                else:
                    colour = menus.GREY if fixed else menus.GOLD
                page.say(garage_row(rom, look.first_row + row)[0], MENU_X, LOOKS_ROWS_Y + MENU_STEP * row, colour,
                         menus.LEFT, menus.SMALL)
        else:
            level_shown(page, look)
    page.hints(menus.MENU_HINTS)
    if look.pressed & BUTTON_B and not shoulders and not look.levels_shown and parent == NO_MENU:
        raise Leaving("B leaves the looks: the room is drawn again over the page")


def level_shown(page: Page, look: Look) -> None:
    """The level tried, with its option, its picture, its arrows and its line."""
    rom, field = page.tables.rom, look.field
    if not 0 <= field < 11:
        raise ValueError("a level shown without a field")
    _name, _field, _fits, options = garage_row(rom, look.first_row + look.cursor)
    shown, fitted = struct.unpack_from("<b", look.kept, field)[0], struct.unpack_from("<b", look.fitted, field)[0]
    paint = field - FIELD_PAINT in (0, 1)
    before = shown & 0xFF
    bought = find_step(rom, field, before)

    def option(index: int) -> int:
        at = options - ROM + 4 * index
        if not 0 <= at < len(rom) - 4:
            raise ValueError("an option out of the cartridge")
        return struct.unpack_from("<I", rom, at)[0]

    if paint:
        text: int | str = option(before)
    elif before == 0:
        text = "TEXT_UNMODIFIED"
    else:
        text = option(before - 1)
    small = page.tables.fonts.styles[menus.SMALL]
    width = menus.results.text_width(page.tables.fonts, small, page.resolve(text))
    x, y = CENTRE_X - (width >> 1), LOOK_Y

    def gate_open(step: int) -> bool:
        return rom[LOOKS_FOR_SALE + SALE_BYTES * (step * LOOKS_A_STEP + field) + 7] <= look.parts_progress

    if not gate_open(bought - 1) and bought:
        page.put(PICTURE_LOCKED, x - 16, y - 2)
    elif fitted == shown:
        page.put(PICTURE_FITTED, x - 16, y - 2)
    else:
        page.put(PICTURE_NOT_FITTED, x - 16, y - 2)
    number = bought + 1 if paint and bought == 0 else bought
    page.say(str(number).encode(), x - 12, y, menus.WHITE, menus.LEFT, menus.SMALL)
    page.say(text, x, y, menus.WHITE, menus.LEFT, menus.SMALL)
    right = x + width + 2
    page.put(menus.PICTURE_LEFT if shown == 0 else menus.PICTURE_LEFT_LIT, x - 30, y - 1)
    last = rom[FIELD_HIGHEST + field] if not paint else FIELD_LAST_OPTION
    page.put(menus.PICTURE_RIGHT if shown == last else menus.PICTURE_RIGHT_LIT, right, y - 1)
    if bought == 0:
        if fitted == shown and paint:
            page.say("TEXT_UPGRADE_INSTALLED", CENTRE_X, y + 12, RED, menus.results.CENTRE, menus.SMALL)
    elif not gate_open(bought - 1):
        page.say("TEXT_PART_IS_LOCKED", CENTRE_X, y + 12, RED, menus.results.CENTRE, menus.SMALL)
    elif fitted == shown:
        page.say("TEXT_UPGRADE_INSTALLED", CENTRE_X, y + 12, RED, menus.results.CENTRE, menus.SMALL)


def stats(page: Page) -> None:
    """The three labels of the cars' list's gauges."""
    for at, name in enumerate(("TEXT_TOPSPEED", "TEXT_ACCELERATION", "TEXT_HANDLING")):
        page.say(name, STAT_X, STAT_Y + STAT_STEP * at, menus.WHITE, menus.LEFT, menus.SMALL)


def arrows(page: Page, look: Look, records: tuple[Car, ...], unknown: bytes) -> None:
    """Garage_DrawArrows: around the car's name, while the wait is below 0."""
    if look.wait >= 0:
        return
    small = page.tables.fonts.styles[menus.SMALL]
    if look.link:
        name = page.resolve(LINK_CAR_TEXTS + look.link_car)
    elif look.hidden:
        name = unknown
    else:
        name = page.resolve(records[page.tables.rom[LIST_CARS + look.row]].name)
    width = menus.results.text_width(page.tables.fonts, small, name)
    page.put(ARROW_LEFT, (-width >> 1) + ARROW_LEFT_X, ARROW_Y)
    page.put(ARROW_RIGHT, (width >> 1) + ARROW_RIGHT_X, ARROW_Y)
