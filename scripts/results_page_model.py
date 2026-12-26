r"""The results screen's page, drawn texel by texel as the game draws it.

Each frame ``Results_DrawModePicture`` (``race_phase.c``) copies the background's picture over the hidden page
and draws its texts on it: the title, the summary or the menu (``gState.step``), the finish table or the drift's
score, and the buttons' hints. The next frame shows that page. A page is 240 by 160, a byte a texel, an index in
palette bank 6. A text's glyph is found by ``sGlyphIndex``, its texels are its picture's plus the caller's
colour, and index 0 is left undrawn (``include/engine_text.h``).

A message box (``message_box.c``) is drawn on the page already shown, over what it holds. The screen's fade
brings each colour up from black by 4 a frame, or takes it down.

``page`` gives a page from a ``Screen`` (what the drawers read), ``box`` puts a message box over it and
``faded`` gives the palette for a value of ``gScreenFade``.

A link race's results (``linked``: the context's ``linkResults``; ``gRaceMode`` keeps the race's own mode, the
link modes 8 to 11 being drawn as theirs) have one step: A leaves
them (``Results_TurnPage``). Their summary sorts the rows by their order and reads the player's own car
(``resultsCar``) in them. The player has lost when they quit (``RACE_QUIT``), when the car that ended the race
(``gEndingCar``, the first to finish) is theirs in a race lost by one (8 to 10), or someone else's otherwise. POSITION
is 1 unless lost or disqualified; TIME and FASTEST LAP TIME (not for a drag) the car's own, N/A when lost; then,
24 lines lower, QUIT, DISQUALIFIED, YOU HAVE WON or YOU LOST centred at 120. No finish table; a link sprint draws its
first frame alone. Pure functions, no emulator; ``probe_race_camera.py`` compares them with the game's pages.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from functools import lru_cache

import game_pictures
import game_text
import results_model

WIDTH, HEIGHT = 240, 160
BACKGROUND, PALETTES, BANK = 20, 0x1DE018, 6
FRAME, FRAME_WIDTH, FRAME_X, FRAME_Y = 0x22, 40, 4, 0x88
GLYPH_INDEX = 0x78E7D0
STYLE_LARGE, STYLE_SMALL = 2, 0x30                      # each its font's picture
STYLES = {STYLE_LARGE: 0x77BF84, STYLE_SMALL: 0x77BF9C}
LEFT, CENTRE, RIGHT = 0, 1, -1
WHITE, GOLD, RED = 0, 8, 24                             # the colours added to a glyph's texels
NO_GLYPH, GAP = 0xFF, ord("~")
TEXT_ORDER = ("english", "french", "italian", "german")       # gLanguage
CIRCUIT, SPRINT, DRAG, DRIFT, KNOCK_OUT, TIME_TRIAL, FREE_RUN = range(7)
MODE_NAMES = {CIRCUIT: "TEXT_CIRCUIT", DRAG: "TEXT_DRAG", DRIFT: "TEXT_DRIFT", KNOCK_OUT: "TEXT_LAP_KO",
              TIME_TRIAL: "TEXT_TIMETRIAL", FREE_RUN: "TEXT_FREE_RUN"}
QUIT, FAILED, TIMED_OUT, DISQUALIFIED = 7, 8, 9, 10
LINK_CIRCUIT, LINK_SPRINT, LINK_DRAG, LINK_KNOCK_OUT = 8, 9, 10, 11
LINK_MODES = {LINK_CIRCUIT: CIRCUIT, LINK_SPRINT: SPRINT, LINK_DRAG: DRAG, LINK_KNOCK_OUT: KNOCK_OUT}
MENU = ("TEXT_RESTART", "TEXT_NEWEVENT", "TEXT_QUIT", "TEXT_GARAGE")
LONGEST_TIME = 359999
BOX_X, BOX_Y, BOX_WIDTH, BOX_HEIGHT, BOX_FILL, BOX_FRAME, WRAP_WIDTH, LINE_HEIGHT = 20, 56, 190, 34, 21, 19, 182, 16
BUTTON_WIDTH, BUTTON_HEIGHT, BUTTON_Y = 24, 10, -17
OK_BUTTON, CONFIRM_BUTTONS = ((0, "TEXT_OK"),), ((40, "TEXT_NO"), (-40, "TEXT_YES"))
FADE_STEPS, FADE_RATE = 16, 4


@dataclass(frozen=True)
class Style:
    cell_width: int
    cell_height: int
    line_advance: int
    spacing: int
    widths: bytes
    drops: tuple[int, ...]
    cells: bytes


@dataclass(frozen=True)
class Tables:
    background: bytes
    frame: bytes                # a sprint's
    glyphs: bytes
    styles: dict[int, Style]
    texts: dict[str, dict[str, bytes]]
    rivals: tuple[bytes, ...]
    missing: bytes
    palette: tuple[int, ...]


@dataclass(frozen=True)
class Screen:
    """What the page's drawers read: gRaceMode, gState.step, gResultsCursor, gLanguage, the blink, gContext's
    careerRace, racePhase, resultsCar and knockOutFinish of that car, the results' rows, the number of cars, the
    profile's name, gRaceScore and the score it is compared with."""
    mode: int
    step: int = 0
    cursor: int = 0
    language: int = 0
    lit: bool = False
    career: bool = False
    race_phase: int = 4
    results_car: int = 0
    knock_out_finish: int = 0
    rows: dict | None = None
    cars: int = 1
    name: bytes = b""
    score: int = 0
    to_beat: int = 0
    linked: bool = False
    ending_car: int = 0                                 # gEndingCar, read by a link race's summary


def read_style(rom: bytes, number: int, pictures: list) -> Style:
    flags, transparent, spacing, width, height, advance, widths, drops = struct.unpack_from(
        "<xBBbhhh6x2I", rom, STYLES[number])
    if flags != 1 or transparent != 0:
        raise ValueError("a font without its transparent index 0")
    cells = game_pictures.read_pixels(rom, pictures[number])
    count = len(cells) // (width * height)
    widths, drops = widths - game_text.ROM_BASE, drops - game_text.ROM_BASE
    return Style(width, height, advance, spacing, rom[widths:widths + count],
                 struct.unpack_from(f"<{count}b", rom, drops), cells)


@lru_cache(maxsize=2)
def read_tables(rom: bytes) -> Tables:
    menus = next(store for store in game_pictures.STORES if store.folder == "menus")
    pictures = game_pictures.read_directory(rom, menus)
    # as the game unpacks it: its stream is cut short, and its last pixels come from the next picture's bytes
    background = game_pictures.nfs_lzss.decode(rom, pictures[BACKGROUND].at)[0]
    if len(background) != WIDTH * HEIGHT:
        raise ValueError("the background is not a page")
    names = game_text.text_names(game_text.TEXT_IDS.read_text(encoding="utf-8"))
    texts = {language: {name: text.encode(game_text.CODE_PAGE)
                        for name, text in zip(names, game_text.read_table(rom, at, len(names)))}
             for language, at in game_text.LANGUAGES.items()}
    at, count = game_text.NAMES["opponents"]
    end = rom.index(b"\0", MISSING)
    frame = pictures[FRAME]
    if frame.width != FRAME_WIDTH:
        raise ValueError("the sprint's picture has another width")
    return Tables(background, game_pictures.read_pixels(rom, frame), rom[GLYPH_INDEX:GLYPH_INDEX + 256],
                  {number: read_style(rom, number, pictures) for number in STYLES}, texts,
                  tuple(name.encode(game_text.CODE_PAGE) for name in game_text.read_table(rom, at, count)),
                  rom[MISSING:end], struct.unpack_from("<256H", rom, PALETTES + 0x200 * BANK))


MISSING = 0x78B490


def resolve(tables: Tables, language: int, name: str) -> bytes:
    """Text_ResolveString: a translation of one letter or none gives the "missing" text."""
    text = tables.texts[TEXT_ORDER[language]][name]
    return text if language == 0 or len(text) > 1 else tables.missing


# --- The drawers --------------------------------------------------------------

def text_width(tables: Tables, style: Style, text: bytes) -> int:
    """TextWidth: the glyphs' widths and the spacing after each."""
    total = 0
    for character in text:
        glyph = tables.glyphs[character]
        total += style.spacing + (0 if glyph == NO_GLYPH else style.widths[0 if character == GAP else glyph])
    return total


def draw_dropped(tables: Tables, style: Style, page: bytearray, width: int, at: int, text: bytes, colour: int) -> int:
    """Text_DrawDropped: the text's glyphs from ``at`` rightward; where the next would go."""
    for character in text:
        glyph = tables.glyphs[character]
        advance = 0
        if glyph != NO_GLYPH and character == GAP:
            advance = style.widths[0]
        elif glyph != NO_GLYPH:
            advance = style.widths[glyph]
            if glyph not in (0, GAP):                   # the glyph's own number at GAP's draws nothing
                start = at + style.drops[glyph] * width
                cell = glyph * style.cell_width * style.cell_height
                for row in range(style.cell_height):
                    for column in range(advance):
                        texel = style.cells[cell + row * style.cell_width + column]
                        if texel:
                            page[start + row * width + column] = (texel + colour) & 0xFF
        at += advance + style.spacing
    return at


def draw_text(tables: Tables, page: bytearray, number: int, text: bytes, x: int, y: int, align: int, colour: int,
              width: int = WIDTH) -> None:
    """Text_Draw: from x, centred on it, or ending at it."""
    style = tables.styles[number]
    at = y * width + x
    if align == CENTRE:
        at -= text_width(tables, style, text) >> 1
    elif align == RIGHT:
        at -= text_width(tables, style, text)
    draw_dropped(tables, style, page, width, at, text, colour)


def draw_wrapped(tables: Tables, page: bytearray, width: int, style: Style, text: bytes, x: int, y: int,
                 max_width: int, max_lines: int, colour: int) -> None:
    """Text_WrapIntoPage: a word that would pass ``max_width`` starts a new line, as does a newline."""
    line = at = y * width + x
    across = lines = place = 0
    while True:
        if text[place:place + 1] == b"\n":
            place, across, lines = place + 1, 0, lines + 1
            line = at = line + style.line_advance * width
            if lines >= max_lines:
                return
        if place >= len(text):
            return
        end = place
        while end < len(text) and text[end] not in b" \n":
            end += 1
        if across + text_width(tables, style, text[place:end]) > max_width:
            across, lines = 0, lines + 1
            line = at = line + style.line_advance * width
            if lines >= max_lines:
                return
        if text[end:end + 1] == b" ":
            end += 1
        after = draw_dropped(tables, style, page, width, at, text[place:end], colour)
        across, at, place = across + after - at, after, end


def draw_line(page: bytearray, width: int, colour: int, x0: int, y0: int, x1: int, y1: int) -> None:
    """BytePage_DrawLine along an axis: the end is not drawn."""
    if x0 != x1 and y0 != y1:
        raise ValueError("a window's lines follow its sides")
    step_x, step_y = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
    for number in range(max(abs(x1 - x0), abs(y1 - y0))):
        page[(y0 + number * step_y) * width + x0 + number * step_x] = colour


def format_time(time: int, language: int) -> bytes:
    """Time_FormatMinutes: minutes and seconds. In French the results' drawers put ' over the colon and " over the
    text's end: the text goes on with what the buffer held, a zero in every page read."""
    seconds = min(abs(time), LONGEST_TIME) // 100
    return (b"%02d'%02d\"" if language == 1 else b"%02d:%02d") % (seconds // 60, seconds % 60)


# --- The page -----------------------------------------------------------------

def page(tables: Tables, screen: Screen, other: bool = False) -> bytes:
    """Results_DrawModePicture: the whole page; or, for ``other``, what it draws on the page it does not hide too:
    the drivers' names alone (Text_DrawLine)."""
    if screen.linked:
        return linked_page(tables, screen, other)
    if screen.mode not in (*MODE_NAMES, SPRINT):
        raise ValueError("no such mode")
    last_step = 0 if screen.mode == SPRINT else 2
    if not (0 <= screen.step <= last_step and 1 <= screen.cars <= 4 and 0 <= screen.language < 4):
        raise ValueError("no such page")
    made = bytearray(tables.background)
    rows = (results_model.sort_column(screen.rows, screen.cars, results_model.SORT_FIRST, False)
            if screen.rows is not None else None)

    def say(text: str | bytes, x: int, y: int, align: int = LEFT, colour: int = WHITE,
            style: int = STYLE_SMALL, both: bool = False) -> None:
        if other and not both:
            return
        draw_text(tables, made, style, resolve(tables, screen.language, text) if isinstance(text, str) else text,
                  x, y, align, colour)

    say("TEXT_EVENTRESULTS", 20, 3, style=STYLE_LARGE)
    if screen.mode == SPRINT:                           # one page, and a picture over both pages
        draw_finish_table(tables, screen, rows, say)
        for row in range(len(tables.frame) // FRAME_WIDTH):
            start = (FRAME_Y + row) * WIDTH + FRAME_X
            made[start:start + FRAME_WIDTH] = tables.frame[row * FRAME_WIDTH:(row + 1) * FRAME_WIDTH]
    elif screen.step == 0:
        draw_summary(screen, rows, say)
    else:
        draw_menu(screen, say)
    if screen.mode == DRIFT:
        draw_drift_score(screen, say)
    elif screen.mode != SPRINT:
        draw_finish_table(tables, screen, rows, say)
    hints = b"" if screen.step == 0 else b"| " + resolve(tables, screen.language, "TEXT_BACK")
    say(hints + b"  { " + resolve(tables, screen.language, "TEXT_CONTINUE"), 230, 146, RIGHT)
    return bytes(made)


def linked_page(tables: Tables, screen: Screen, other: bool) -> bytes:
    """Results_DrawModePicture after a link race: the title, the summary (a sprint: its first frame), the hint."""
    mode = LINK_MODES.get(screen.mode, screen.mode)
    if mode not in (*MODE_NAMES, SPRINT) or screen.step != 0 or not 0 <= screen.language < 4:
        raise ValueError("no such page")
    if not (1 <= screen.cars <= 4 and 0 <= screen.results_car < screen.cars and 0 <= screen.ending_car < 4):
        raise ValueError("no such car")
    made = bytearray(tables.background)

    def say(text: str | bytes, x: int, y: int, align: int = LEFT, colour: int = WHITE,
            style: int = STYLE_SMALL) -> None:
        if not other:
            draw_text(tables, made, style, resolve(tables, screen.language, text) if isinstance(text, str) else text,
                      x, y, align, colour)

    say("TEXT_EVENTRESULTS", 20, 3, style=STYLE_LARGE)
    if mode == SPRINT:
        for row in range(len(tables.frame) // FRAME_WIDTH):
            start = (FRAME_Y + row) * WIDTH + FRAME_X
            made[start:start + FRAME_WIDTH] = tables.frame[row * FRAME_WIDTH:(row + 1) * FRAME_WIDTH]
    else:
        draw_link_summary(screen, mode, say)
    say(b"  { " + resolve(tables, screen.language, "TEXT_CONTINUE"), 230, 146, RIGHT)
    return bytes(made)


def link_lost(screen: Screen) -> bool:
    """Results_DrawSummary's lost, after a link race."""
    if screen.race_phase == QUIT:
        return True
    if FAILED <= screen.race_phase <= DISQUALIFIED:
        return screen.ending_car == screen.results_car
    return screen.ending_car != screen.results_car


def draw_link_summary(screen: Screen, mode: int, say) -> None:
    """Results_DrawSummary's link branch: the rows by their order, the player's own car read in them."""
    rows = results_model.sort_column(screen.rows, screen.cars, results_model.SORT_ORDER, False)
    lost, car, y = link_lost(screen), screen.results_car, 24
    time = format_time(results_model.hundredths(screen.knock_out_finish) if mode == KNOCK_OUT else rows["first"][car],
                       screen.language)
    lines = [("TEXT_EVENT", MODE_NAMES[mode]),
             ("TEXT_POSITION", b"1" if not lost and screen.race_phase != DISQUALIFIED else "TEXT_NA"),
             ("TEXT_TIME2", "TEXT_NA" if lost else time)]
    if mode != DRAG:
        lines.append(("TEXT_FASTEST_LAP_TIME", "TEXT_NA" if lost or screen.race_phase == DISQUALIFIED
                      else format_time(rows["second"][car], screen.language)))
    for label, value in lines:
        say(label, 134, y, RIGHT)
        say(value, 138, y, LEFT, GOLD)
        y += 12
    ending = ("TEXT_QUIT" if screen.race_phase == QUIT else "TEXT_DISQUALIFIED" if screen.race_phase == DISQUALIFIED
              else "TEXT_YOU_LOST" if lost else "TEXT_YOU_HAVE_WON")
    say(ending, 120, y + 24, CENTRE)


def player_row(screen: Screen, rows: dict) -> int:
    cars = rows["cars"]
    return cars.index(screen.results_car) if screen.results_car in cars else 0


def first_time(screen: Screen, rows: dict, row: int) -> bytes:
    """A row's time; in a lap knock-out, the player's own count of frames."""
    time = results_model.hundredths(screen.knock_out_finish) if screen.mode == KNOCK_OUT else rows["first"][row]
    return format_time(time, screen.language)


def draw_summary(screen: Screen, rows: dict, say) -> None:
    """Results_DrawSummary: the event, the player's position, time and fastest lap, N/A where there is none."""
    row, y = player_row(screen, rows), 24
    lost = FAILED <= screen.race_phase <= DISQUALIFIED
    untimed = screen.mode == DRIFT or lost or screen.mode == KNOCK_OUT and row != 0
    lines = [("TEXT_EVENT", MODE_NAMES[screen.mode]),
             ("TEXT_POSITION", "TEXT_NA" if screen.mode == DRIFT or lost else b"%d" % (row + 1)),
             ("TEXT_TIME2", "TEXT_NA" if untimed else first_time(screen, rows, row))]
    if screen.mode != DRAG:
        lines.append(("TEXT_FASTEST_LAP_TIME",
                      "TEXT_NA" if untimed else format_time(rows["second"][row], screen.language)))
    for label, value in lines:
        say(label, 134, y, RIGHT)
        say(value, 138, y, LEFT, GOLD)
        y += 12


def draw_menu(screen: Screen, say) -> None:
    """ResultsMenu_Draw: three lines, a fourth in a career event; the cursor's blinks."""
    for number, name in enumerate(MENU[:4 if screen.career else 3]):
        say(name, 48, 24 + 12 * number, LEFT, WHITE if number == screen.cursor and screen.lit else GOLD)


def draw_finish_table(tables: Tables, screen: Screen, rows: dict, say) -> None:
    """Results_DrawFinishTable: the way the race was lost, or a row a car by its first time."""
    ends = {FAILED: "TEXT_FAILED", TIMED_OUT: "TEXT_TIMED_OUT", DISQUALIFIED: "TEXT_DISQUALIFIED"}
    knocked_out = screen.mode == KNOCK_OUT and player_row(screen, rows) != 0
    if screen.race_phase in ends or knocked_out:
        say(ends.get(screen.race_phase, "TEXT_KNOCKED_OUT"), 120, 76, CENTRE, RED)
        return
    for name, x in (("TEXT_FINISH", 48), ("TEXT_NAME", 92), ("TEXT_TIME", 180)):
        say(name, x, 76)
    for row in range(screen.cars):
        y, car = 88 + 12 * row, rows["cars"][row]
        say(b"%d" % (row + 1), 48, y)
        say(screen.name if car == 0 else tables.rivals[car - 1], 92, y, LEFT, GOLD, both=True)
        if screen.mode == KNOCK_OUT and row != 0:
            say("TEXT_NA", 180, y, LEFT, GOLD)
        else:
            say(first_time(screen, rows, row), 180, y, LEFT, GOLD)


def draw_drift_score(screen: Screen, say) -> None:
    """Results_DrawDriftScore: the score and the one to beat, or the way the drift was lost."""
    if screen.race_phase in (TIMED_OUT, DISQUALIFIED):
        say("TEXT_TIMED_OUT" if screen.race_phase == TIMED_OUT else "TEXT_EVENT_FAILED", 120, 76, CENTRE, RED)
        return
    for name, value, y in (("TEXT_MINI_SCORE", screen.score, 84), ("TEXT_SCORE_TO_BEAT", screen.to_beat, 96)):
        say(name, 134, y, RIGHT)
        say(b"%d" % value, 138, y, LEFT, GOLD)


# --- A message box over it, and the fade --------------------------------------

def box(tables: Tables, under: bytes, text: str | bytes, language: int, confirm: bool = False,
        selected: int = 0, more: str | None = None, fill: int = BOX_FILL, frame: int = BOX_FRAME) -> bytes:
    """MessageBox_Show, or MessageBox_Confirm: the window drawn (MessageBox_Draw) over the page. ``more`` is a
    second line, under the text. The window is filled by words: when its size is not a multiple of four, its last two
    texels keep what the memory held: zeros, each time it was read."""
    if len(under) != WIDTH * HEIGHT:
        raise ValueError("a page is 240 by 160")
    style = tables.styles[STYLE_SMALL]
    said = resolve(tables, language, text) if isinstance(text, str) else text
    across = text_width(tables, style, said)
    lines = across // WRAP_WIDTH + 1
    height, width = BOX_HEIGHT + LINE_HEIGHT * (lines - 1), BOX_WIDTH
    if more is not None:
        height += style.cell_height + (2 if confirm else 8)
    size = width * height
    made = bytearray([fill]) * (size & ~3) + bytes(size & 3)
    x = BOX_X - 16 if lines > 1 else (width // 2 - (across & 0xFF) // 2) & 0xFF
    draw_wrapped(tables, made, width, style, said, x, 1, width - 8, lines, GOLD)
    if more is not None:
        draw_text(tables, made, STYLE_SMALL, resolve(tables, language, more), width >> 1, 3 + style.cell_height, CENTRE,
                  GOLD, width)
    for number, (place, name) in enumerate(CONFIRM_BUTTONS if confirm else OK_BUTTON):
        draw_button(tables, made, width, height, place, resolve(tables, language, name), number == selected,
                    frame)
    right, bottom, under_title = width - 1, height - 1, (lines - 1) * LINE_HEIGHT + style.cell_height
    under_title += 0 if more is None else 2 + style.cell_height
    for line in ((0, 0, right, 0), (right, 0, right, bottom), (0, bottom, right, bottom), (0, 0, 0, bottom),
                 (0, under_title, right, under_title)):
        draw_line(made, width, frame, *line)
    page_made, top = bytearray(under), BOX_Y - 8 * (lines - 1)
    for row in range(height):
        start = (top + row) * WIDTH + BOX_X
        page_made[start:start + width] = made[row * width:(row + 1) * width]
    return bytes(page_made)


def draw_button(tables: Tables, made: bytearray, width: int, height: int, place: int, text: bytes,
                selected: bool, frame: int = BOX_FRAME) -> None:
    """MessageBox_DrawButton: a frame, a second one round it and a white text when it is selected."""
    x = width + place if place < 0 else place or width // 2
    y = height + BUTTON_Y
    frames = [(frame, x - BUTTON_WIDTH // 2, y - 1, x + BUTTON_WIDTH // 2, y + BUTTON_HEIGHT + 3)]
    if selected:
        frames.append((GOLD, frames[0][1] - 1, y - 2, frames[0][3] + 1, y + BUTTON_HEIGHT + 4))
    for colour, left, top, right, bottom in frames:
        for line in ((left, top, right, top), (right, top, right, bottom), (right, bottom, left, bottom),
                     (left, bottom, left, top)):
            draw_line(made, width, colour, *line)
    draw_text(tables, made, STYLE_SMALL, text, x, y, CENTRE, WHITE if selected else GOLD, width)


def faded(palette: tuple[int, ...], fade: int) -> tuple[int, ...]:
    """The palette while ``gScreenFade`` goes to 0 by 2 a frame: up from black (above 0), 4 of 31 more a frame, or
    down from its colours (below 0)."""
    if not -FADE_STEPS <= fade <= FADE_STEPS:
        raise ValueError("a fade runs from 16, or from -16")
    steps = (FADE_STEPS - abs(fade)) // 2 if fade else 8

    def part(value: int) -> int:
        return max(value - FADE_RATE * steps, 0) if fade < 0 else min(value, FADE_RATE * steps)
    return tuple(part(c & 31) | part(c >> 5 & 31) << 5 | part(c >> 10 & 31) << 10 for c in palette)
