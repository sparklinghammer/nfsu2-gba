r"""The front end's menu pages, drawn texel by texel as the game draws them.

Each frame of the front end (``FrontEnd_Run``) runs the screen's routine from ``sScreenRunners``, the screen left
while a change of screen waits for its fade, else the screen shown. A list screen's drawer copies the picture buffer
over the page shown (``ShownPage_CopyImage``): the background ``Picture_Decode`` unpacked for the screen, as the game
unpacks it. It then draws, in that order, the screen's title (a text at (20, 3), large, colour 0), its rows from
(36, 28), 18 lines apart, and the button hints right-aligned at (230, 146), small. A row is gold (8); the row under
the cursor is white (0) for five of every eight frames of ``gFrameCount`` (``MENU_BLINK_LIT``). The main menu also
draws the points ("10 PTS.") right-aligned at (208, 5) and a picture beside them, the car (32) or, once the career
is done, the star (151), texel 0 left out (``Picture_DrawWithFlags``).

``page`` gives the page a screen draws from what its drawer reads (a ``Look``); ``SCREENS`` names the screens it
knows, by their numbers in the screen table. The title drawn as a line (``titleAsLine``) is refused. Pure
functions, no emulator; ``probe_menu_pages.py`` compares them with the game's pages.

The career's screens draw more. UNDERGROUND CHALLENGE and CIRCUIT write each label large and right-aligned at
(84, y), a progress gauge at (88, y + 4) (picture 4, then picture 4 + n over it, n tenths full), its percentage
right-aligned at (212, y + 2) and, at 100, the star at (218, y) (``ChallengeMenu_DrawGauge``). The events list
(``EventsList_Draw``) writes the mode's title, the map of the track under the cursor turned by ``gFrameCount``
(``Map_DrawCircuit``: the menus' model 0x4C textured with the map's picture, drawn as the race's renderer draws a
model, ``entity_pixels_model.Scene.model``), the arrows when the mode has more than nine events, then nine events
small, 12 lines apart from (36, 28): those past the events done grey, the one under the cursor blinking, a won one
followed by a tick (picture 225).

EVENT INFO (``EventInfo_Draw``) and the random race (``RandomRace_Draw``) are one page: the title, the hints, YOUR CAR
at (16, 24) and the car's name in red after it, then at (108, y) labels right-aligned in white and from (112, y)
values in gold, 12 lines apart from y = 40: the event's kind (a circuit event's type and its LEVEL under it), its
name, then a line lower its direction, opponents, laps (not for a drag) and traffic. EVENT INFO reads them in
``sEventRecords`` for the event run (gCareerMode and gEventIndex, which its frame copies from the context's
gameMode and eventIndex only as the screen opens: back from a race, the context holds the race's mode), the random
race in the context.

The name entry (``NameEntry_Run``) draws its title (HOMETOWN with the context's ``keyboardMode``, else ENTER NAME)
and its hints (A alone while no profile is saved and no letter is typed) before it handles the button; then
``NameEntry_Frame`` draws the eight letters small and centred from (125, 24), ten pixels apart, through
``Text_DrawLine``, and the cursor's frame from (40, 40), sixteen pixels a key (picture 24), or around one of the
three wide keys of the last row, 53 pixels apart (picture 23), on both pages (``Pages_Blit2Picture``). A frame that
ends the entry (END with a letter typed, or B with none) draws neither.

PERFORMANCE (``Performance_Draw``) and a package group (``PackageGroup_Draw``) draw before their frame handles the
button. PERFORMANCE: the title, the points, the car's name in red at (36, 24), then eight of the ten groups of
``sPackageGroups`` from menuScroll, 12 lines apart from y = 40, each its name right-aligned at 108, its points
(groupPoints) right-aligned at 216 and "%" at 220; the arrows at (228, 40) and (228, 124), lit while the list goes
on that way. A package group: the group's name as the title, the points, the car at (26, 24), the group's name and
points at y = 36; then from y = 54, 20 lines apart, a row for each package and one for the mini-game's prize: the
name right-aligned at 113, a picture at (124, y - 2) (locked, 70, while the level's gate is past partsProgress or
the prize's mini-game is not played; else fitted, 67, or not, 68, the level shown in gKeptProfile against the
garage car's), the level at 128 and the level's name (the part's text plus the level; UNMODIFIED for 0) at 150.
Under the prize's row, COST 4 PTS. in red when the level shown under the cursor is open and its nibble not set; the
small arrows either side of that level. The gauges of both screens are sprites.

VIEW PROFILE (``ViewProfile_Draw``): large, four labels right-aligned at 148 and their values in gold at 156: the
profile's name, the cars owned out of 18, the events done out of 80, the career's percentage. PLAYER STATS
(``PlayerStats_Draw``): small, from menuScroll to menuEnd, 12 lines apart from y = 28, each label right-aligned at
124 and its value in gold at 132; the distance and the fastest speed in kilometres with gMetricUnits (times 0x1999,
shifted by 12), the speed's unit at 156; the ride style graded as it is drawn (``Car_GradeParts``) from the current
car's part levels.

The challenge's list (``ChallengeList_Draw``): the title BONUS, the arrows at (20, 28) and (20, 124), then, small,
12 lines apart from (36, 28), the rows from menuScroll to menuEnd of ten: each the kind of ``sEventKindTexts`` by
row % 4, a space and row / 4 + 1; gold while open (``EventSlotLocked``: the fifth or tenth event of a mode done), grey
while not; under the cursor blinking, or white when not open; a tick after a row whose mini-game is spent.

MULTIPLAYER (``LinkSetup_Draw``), drawn after its frame has followed the lobby: large, centred at 120, ACCEPT once
the host's session is open and the last exchange answered 0 (the hints then add SELECT), else CONNECTING....; below,
how many players are connected, or WAITING FOR PLAYERS.

The players ready, before a link race (``MultiplayerScreen_Draw``): MULTIPLAYER, then a row of 18 lines a player from
(36, 28), left empty until the player's record has the ready flag: the name large, and READY 112 further.

The link lost (``LinkError_Draw``): MULTIPLAYER, the advice to check the cable large and centred at 120 from y = 46,
16 lines a row, cut by ``Text_DrawLegalLine`` (``legal_rows``: 28 letters a row at most), and CONTINUE.

A race's pause (``pause``, no screen of the front end: ``PauseMenu_Draw``): PAUSED, then CONTINUE, QUIT and OPTIONS
large, 18 lines apart from (36, 28), the row under the cursor blinking, OPTIONS grey in a link game. In a link race
the console that did not pause shows PAUSED again at (36, 46), without hints (``Pause_DrawTitle``).

The track choice (``TrackChoice_Draw``): RACE NOW, the map of the track under the cursor from the mode's menu
(``sTrackMenus``, careerRace being 0), the arrows past nine tracks, then the tracks small, 12 lines apart from
(36, 28): gold while open (their gate of ``sTrackGates`` set in progressGates), grey while not, the cursor's row
blinking if open and white if not.

The custom race's settings (``CustomRace_Run``, ``MenuRows_Draw``): RACE NOW, then the generic menu's rows, each its
label large at (40, 39 + 18 i), blinking under the cursor, and its value in gold at 140, a number or its list's text.
The first frame sets the rows by mode before drawing (the direction always; the laps but for a drag and a lap
knock-out, which has the opponents; the traffic and the catch-up outside a link game for a circuit and a drag);
later frames draw the rows the context holds, the value changed by left and right only after the drawing.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from functools import lru_cache

import car_transform_model as turning
import entity_pixels_model as entities
import game_pictures
import game_text
import player_model
import results_page_model as results
import sector_pixels_model as sectors
from drawn_sectors_model import View

WIDTH, HEIGHT = results.WIDTH, results.HEIGHT
LARGE, SMALL = results.STYLE_LARGE, results.STYLE_SMALL
LEFT, CENTRE, RIGHT = results.LEFT, results.CENTRE, results.RIGHT
WHITE, GOLD, GREY = results.WHITE, results.GOLD, 48
SCREEN_TABLE, SCREEN_BYTES, SCREEN_COUNT = 0x78D014, 8, 42
LAST_STRING_ID = 0xFFFF                                     # a larger argument is a text's address
TITLE_X, TITLE_Y, MENU_X, MENU_Y, ROW_HEIGHT = 20, 3, 36, 28, 18
HINT_X, HINT_Y, POINTS_X, POINTS_Y, CAR_X, CAR_Y = 230, 146, 208, 5, 214, 3
PICTURE_CAR, PICTURE_DONE, PICTURE_UP, PICTURE_DOWN, PICTURE_UP_LIT, PICTURE_DOWN_LIT = 32, 151, 55, 56, 51, 52
ARROW_UP_Y, ARROW_DOWN_Y = 0x1C, 0x76
PICTURE_GAUGE, GAUGE_STEPS, PICTURE_TICK = 4, 10, 225
LABEL_X, GAUGE_X, PERCENT_X, DONE_X = 84, 88, 212, 218   # MENU_X - (12 - 60), MENU_X + 64 - 12, 224 - 12, DONE_X
EVENT_ROWS, EVENT_ROW_HEIGHT, LAST_ARROW_Y, ARROW_X = 9, 12, 124, 20
NO_EVENTS, CAREER_DRAG, CAREER_DRIFT, CAREER_LEVEL_1, CAREER_MODES, LEVELS = 0xFF, 0, 1, 2, 5, 3
MINI_GAME_SLOTS, CHALLENGE_ROWS = 10, 5
CHALLENGE_TEXTS, LEVEL_TEXTS, MODE_EVENTS = 0x78D4D0, 0x78D4E0, 0x77C2E4    # sChallengeModeTexts, sLevelTexts
EVENT_LISTS, TRACK_MENUS, MENU_BYTES, TRACK_MENU_COUNT = 0x77C2EE, 0x77C4EC, 82, 7   # sCareerEventLists, sTrackMenus
TRACKS, TRACK_BYTES, TRACK_MAP = 0x786618, 12, 8
# Map_DrawCircuit's model, drawn by Render_ModelEnd with the menus' world (gShownScreen) and screen (its page)
ROM = 0x08000000
MAP_MODEL, MAP_TILT, MAP_TURN_SHIFT, ANGLE_MASK, MAP_POSITION = 0x4C, 0x800, 4, 0x3FFF, 0x756CE0
MAP_CENTRE_X = 0xBE                                         # set by Map_DrawCircuit
MAP_CENTRE_Y, MAP_WINDOW, MAP_FOCAL = 0x50, (0, 24, 239, 141), 0x96   # the screen's, as the menus first set them
PICTURES, ASSET_STORE = 0x081E0018, 0x08150138              # sPictureDirectory, sAssetStore
RED = 24
CAR_NAMES, CAR_BYTES, CAR_COUNT = 0x78DE34, 8, 18                  # sCarMenuNames
EVENT_RECORDS, EVENT_BYTES, EVENT_COUNT = 0x78D9D4, 14, 80          # sEventRecords
DIRECTION_TEXTS, TRAFFIC_TEXTS = 0x78D4EC, 0x78D4F4
EVENT_DIRECTION, EVENT_LAPS, EVENT_TRAFFIC, EVENT_OPPONENTS, EVENT_TYPE = 1, 2, 3, 4, 5
EVENT_TYPES = {4: "TEXT_CIRCUIT", 8: "TEXT_TIMETRIAL", 16: "TEXT_LAP_KO"}  # a circuit event's
MODE_TEXTS = {0: "TEXT_CIRCUIT", 2: "TEXT_DRAG", 3: "TEXT_DRIFT", 4: "TEXT_LAP_KO", 5: "TEXT_TIMETRIAL",
              6: "TEXT_FREE_RUN"}                                   # the race modes; 1, the sprint, none
MODE_DRAG = 2
DETAILS_X, DETAILS_Y, LINE_HEIGHT, YOUR_CAR_X, YOUR_CAR_Y, CAR_GAP = 0x6C, 0x28, 12, 0x10, 0x18, 8
# The name entry: the letters typed, small and centred from (125, 24) ten pixels apart; the cursor's frame from
# (40, 40), sixteen pixels a key, around a key (24) or a wide key of the last row (23, 53 pixels apart)
NAME_LETTERS, NAME_X, NAME_Y, NAME_GAP = 8, 125, 24, 10
KEYS_X, KEYS_Y, KEY_SIZE, KEY_COLUMNS, LAST_KEY_ROW, WIDE_KEY = 40, 40, 16, 10, 4, 53
PICTURE_KEY_FRAME, PICTURE_WIDE_FRAME = 24, 23
# PERFORMANCE and a package group: sPackageGroups (twelve bytes: name, first part, packages a level, levels, a prize),
# sPartsForSale (twelve bytes: name, points, gate, profile field), sFieldMaxLevels, sPercentText; a car profile's
# packageLevels from +0xD, indexed by the field
PACKAGE_GROUPS, GROUP_BYTES, GROUP_COUNT, PARTS, PART_BYTES, PART_COUNT = 0x78E10C, 12, 10, 0x78E184, 12, 94
FIELD_MAX_LEVELS, FIELD_COUNT, PERCENT = 0x78E5EC, 38, 0x756CEC
PROFILE_BYTES, PACKAGE_LEVELS = 51, 0xD
PERFORMANCE_ROWS, PERFORMANCE_NAME_X, PERFORMANCE_CAR_X, PERFORMANCE_CAR_Y = 8, 108, 36, 0x18
GROUP_POINTS_X, PERCENT_X_AFTER, PERFORMANCE_ARROW_X, FIRST_ROW_Y, ROW_STEP = 216, 220, 228, 40, 12
PART_ROW_HEIGHT, PART_NAME_X, PART_PICTURE_X, PART_LEVEL_X, PART_WORD_X, PART_FIRST_Y = 20, 113, 124, 128, 150, 54
PART_CAR_X, PART_CAR_Y, PART_GROUP_X, PART_GROUP_Y, COST_X, COST_DOWN, LEVEL_COST = 26, 24, 106, 36, 136, 14, 4
ARROW_LEFT_X, ARROW_RIGHT_X, ARROW_TOP = 113, 140, 53
PICTURE_FITTED, PICTURE_NOT_FITTED, PICTURE_LOCKED = 67, 68, 70
PICTURE_SMALL_LEFT_LIT, PICTURE_SMALL_RIGHT_LIT, PICTURE_SMALL_LEFT, PICTURE_SMALL_RIGHT = 220, 221, 222, 223
PICTURE_LEFT_LIT, PICTURE_RIGHT_LIT, PICTURE_LEFT, PICTURE_RIGHT = 196, 197, 198, 199         # the large arrows
# VIEW PROFILE: labels right-aligned at 148, values left-aligned at 156 in gold, large; sSlashText, the cars and events
PROFILE_LABEL_X, PROFILE_VALUE_X, PROFILE_ROWS_Y = 148, 156, (28, 64, 82, 100)
SLASH, OWNED_OF, EVENTS_OF = 0x756D00, 18, 80
# PLAYER STATS: sStatTexts' nine labels right-aligned at 124, values at 132 and units at 156, small, from y = 28;
# the context's stats (ten u16), miles to kilometres by 0x1999 >> 12, sDoubleSpaceText, sKmText, sMilesText;
# Car_GradeParts: sPartLevelSteps (four bytes a slot) against the current car's partLevels (+1, eleven)
STAT_TEXTS, STAT_ROWS, STAT_COUNT = 0x78D51C, 9, 10
STAT_LABEL_X, STAT_VALUE_X, STAT_UNIT_X, STAT_FIRST_Y = 124, 132, 156, 28
MILES_TO_KM, DOUBLE_SPACE, KM_TEXT, MILES_TEXT = 0x1999, 0x756D04, 0x756D08, 0x756D0C
PART_LEVEL_STEPS, PART_SLOTS, PART_LEVELS, UNGRADED, GRADE_TOP, GRADE_ALL = 0x78E0DF, 11, 1, (6, 7), 3, 4
STAT_DRAWN = (0, 1, 2, 3, 4, 5, 6, 8)                     # the rows' counters; row 8 is the ride style
STYLE_WORDS = ("TEXT_UNIMPRESSIVE", "TEXT_DECENT", "TEXT_SWEET", "TEXT_IMPRESSIVE", "TEXT_OUTSTANDING")
# The challenge's list: sEventKindTexts (four text numbers) by row % 4, sSpaceText, the number row / 4 + 1; ten rows,
# nine shown, small, 12 lines apart from (36, 28); the arrows at (20, 28) and (20, 124)
EVENT_KINDS, SPACE, CHALLENGE_ROWS, CHALLENGE_SHOWN, CHALLENGE_ARROW_X = 0x78D894, 0x756CF0, 10, 9, 20
# MULTIPLAYER: centred at 120, large, colour 0, y = 28 + 36 and 28 + 54; gLinkStatus' flags (SERIAL_HOST,
# SERIAL_OPEN)
LINK_X, LINK_FIRST_DOWN, LINK_SECOND_DOWN, SERIAL_HOST, SERIAL_OPEN, LINK_PLAYERS = 120, 36, 54, 0x01, 0x08, 4
# The track choice: sTrackGates, twelve gate numbers a menu (indices into the context's progressGates)
TRACK_GATES, GATES_A_MENU, PROGRESS_GATES = 0x77C488, 12, 16
# The custom race's settings (MenuRows_Draw): the context's menu.rows (sixteen bytes a row: label, lowest, highest,
# shown, kind, isList, options), the label large at (40, 39 + 18 i), the value at 140; sCatchUpTexts
SETTING_X, SETTING_VALUE_X, SETTING_Y, SETTING_ROWS, CATCH_UP_TEXTS = 0x28, 0x28 + 0x64, 0x27, 18, 0x78D540
MODE_CIRCUIT, MODE_DRAG, MODE_DRIFT, MODE_LAP_KNOCKOUT, MODE_TIME_TRIAL, MODE_FREE_RUN = 0, 2, 3, 4, 5, 6
DIRECTION_ROW = ("TEXT_DIRECTION", 0, 1, 0, 4, True, ROM | DIRECTION_TEXTS)
LAPS_ROW = ("TEXT_NUM_LAPS", 1, 4, 1, 2, False, 0)
TRAFFIC_ROW = ("TEXT_TRAFFIC", 0, 2, 1, 3, True, ROM | TRAFFIC_TEXTS)
CATCH_UP_ROW = ("TEXT_CATCH_UP_UNUSED", 0, 1, 0, 5, True, ROM | CATCH_UP_TEXTS)
OPPONENTS_ROW = ("TEXT_OPPONENTS", 1, 3, 2, 1, False, 0)
MENU_MODELS = (0x08367858, 0x08368488, 0x0836C8B8, 0x083716E0, 0x08376508, 0x08379F74)
# World.models, points, indices, texIndices, texPoints, sizes as the menus' world has them
# FrontEnd_DrawHints' flags
ONLY_BACK, ONLY_CONTINUE, BACK, CONTINUE, SELECT, PURCHASE, UPGRADE, CANCEL, OK, EDIT_NAME = (
    1 << bit for bit in range(10))
MENU_HINTS = BACK | SELECT
# The drawers' rows: their tables of text numbers, the title's text and the hints.
MAIN_MENU, RACE_NOW, RACE_TYPE, OPTIONS, LANGUAGE, CREDITS, MINI_GAMES = 0, 1, 2, 6, 9, 10, 11
TRACK_CHOICE, CUSTOM_RACE = 3, 4
CHALLENGE_CHOICE, PROFILE, EDIT_LICENSE, MINI_GAME_PAUSE = 19, 24, 26, 40
CHALLENGE, CIRCUIT, EVENTS, EVENT_INFO, RANDOM_RACE = 15, 16, 17, 18, 41
NAME_ENTRY = 20
PERFORMANCE, PACKAGE_GROUP = 13, 14
VIEW_PROFILE, PLAYER_STATS = 25, 30
CHALLENGE_LIST = 39
LINK_SETUP, LOBBY, LINK_ERROR = 33, 34, 38
LINK_READY, READY_X, LINK_NAME_LETTERS = 2, 112, 8       # a record's ready flag; READY's place from the name's
LISTS = {RACE_NOW: (0x78D470, 2, "TEXT_RACENOW", MENU_HINTS),
         RACE_TYPE: (0x78D478, 6, "TEXT_RACENOW", MENU_HINTS),
         LANGUAGE: (0x78D4A0, 4, "TEXT_SELECT_LANGUAGE", MENU_HINTS),
         PROFILE: (0x78D4C0, 4, "TEXT_PROFILE", MENU_HINTS),
         EDIT_LICENSE: (0x78D94C, 3, "TEXT_EDIT_LICENSE", MENU_HINTS),
         CHALLENGE_CHOICE: (0x78D50C, 3, "TEXT_UCHALLENGE", SELECT),
         MINI_GAME_PAUSE: (0x78D500, 2, "TEXT_PAUSED", MENU_HINTS)}
OPTION_ROWS, MINI_GAME_ROWS, MINI_GAME_COUNT = 0x78D490, 0x78D4B0, 4
MAIN_ROWS, LINK_RACE_TYPES = 0x78D454, 2
ERROR_Y, LEGAL_ROW_LETTERS, LEGAL_ROW_HEIGHT, ERROR_ROWS = 46, 30, 16, 6     # Text_DrawLegalLine's rows
PAUSE_TEXTS, PAUSE_ROWS, PAUSE_ROW_OPTIONS, PAUSED_Y = 0x78D500, 3, 2, 46
PLACEHOLDER = 0x756CF4                                      # "Placeholder"
SCREENS = {MAIN_MENU: "main menu", **{number: name for number, name in (
    (RACE_NOW, "race now"), (RACE_TYPE, "race type"), (LANGUAGE, "language"), (CREDITS, "credits"),
    (PROFILE, "profile"), (EDIT_LICENSE, "edit license"), (CHALLENGE_CHOICE, "after event"), (OPTIONS, "options"),
    (MINI_GAMES, "mini-games"), (MINI_GAME_PAUSE, "mini-game pause"), (CHALLENGE, "challenge"),
    (CIRCUIT, "circuit"), (EVENTS, "events"), (EVENT_INFO, "event info"), (RANDOM_RACE, "random race"),
    (NAME_ENTRY, "name entry"), (PERFORMANCE, "performance"), (PACKAGE_GROUP, "package group"),
    (VIEW_PROFILE, "view profile"), (PLAYER_STATS, "player stats"),
    (CHALLENGE_LIST, "challenge list"), (LINK_SETUP, "link setup"), (TRACK_CHOICE, "track choice"),
    (CUSTOM_RACE, "custom race"), (LOBBY, "lobby"), (LINK_ERROR, "link error"))}}


@dataclass(frozen=True)
class Garage:
    """What PERFORMANCE and a package group read besides the list's: the context's groupPoints (ten), packageGroup,
    groupFirstPart, packageField, profileNibbles and partsProgress; gOnGroupPrize; gKeptProfile (the levels shown)
    and the garage car's profile (the levels fitted), 51 bytes each; and whether the screen opens this frame
    (screenStarted 0), when PackageGroup_Run sets the first part and the field before drawing."""
    points: tuple[int, ...] = (0,) * GROUP_COUNT
    group: int = 0
    first_part: int = 0
    field: int = 0
    nibbles: bytes = bytes(FIELD_COUNT)
    progress: int = 0
    on_prize: bool = False
    kept: bytes = bytes(PROFILE_BYTES)
    fitted: bytes = bytes(PROFILE_BYTES)
    opening: bool = False


@dataclass(frozen=True)
class Look:
    """What a list screen's drawer reads: the screen run, gLanguage, gFrameCount, gLinkMode and the context's
    menuCursor, menuScroll, menuEnd, titleAsLine, points, careerDone and miniGamesUnlocked; gRaceEnd; and the
    picture in gPictureBuffer, the one Picture_Decode unpacked last: the screen's own, but a mini-game's pause keeps
    the mini-game's. The career's screens also read the context's gameMode, eventsDone (one byte a mode),
    miniGamesSpent and careerRace; the events list's map turns by gFrameCount as Map_DrawCircuit reads it."""
    screen: int
    language: int = 0
    frame: int = 0
    link: int = 0
    cursor: int = 0
    scroll: int = 0
    end: int = 0
    title_as_line: bool = False
    points: int = 0
    career_done: bool = False
    clock: tuple[int, ...] = ()                         # gFrameCount as each text is drawn, when it was read
    unlocked: int = 0                                   # one bit a mini-game
    race_end: int = 0
    background: int | None = None                       # the picture in gPictureBuffer, when not the screen's
    mode: int = 0                                       # gameMode
    events_done: tuple[int, ...] = (0, 0, 0, 0, NO_EVENTS)
    spent: int = 0                                      # miniGamesSpent, one bit a mini-game
    career_race: int = 1
    map_frame: int | None = None                        # gFrameCount for the map; None: the title's
    car: int = 0                                        # gCurrentCar
    career_event: tuple[int, int] = (0, 0)              # gCareerMode and gEventIndex as EVENT INFO draws
    race: tuple[int, int, int, int, int] = (0, 0, 0, 0, 0)   # the context's eventIndex, raceDirection,
    #                                                     raceOpponents, raceLaps and raceTraffic (the random race)
    name: bytes = bytes(NAME_LETTERS)                   # the name entry's letters (nameTyped), once the frame ran
    keys: tuple[int, int] = (0, 0)                      # gState's cursorColumn and cursorRow, once the frame ran
    typed_before: int = 0                               # gState.step as the frame began: the letters typed
    saved: bool = False                                 # Profile_Exists: gSaveLoaderFlag
    hometown: bool = False                              # the context's keyboardMode
    name_done: bool = False                             # the frame ended the entry, before drawing the keyboard
    garage: Garage = Garage()                           # PERFORMANCE's and a package group's
    profile_name: bytes = b""                           # gProfileName
    owned: int = 0                                      # the context's ownedCars, one bit a car
    stats: tuple[int, ...] = (0,) * STAT_COUNT          # the context's stats
    metric: bool = False                                # gMetricUnits
    part_levels: bytes = bytes(PART_SLOTS)              # the current car's partLevels, graded for RIDE STYLE
    link_status: tuple[int, int, int] = (0, 0, 0)       # gLinkStatus' flags and playerCount, gLastExchange
    link_players: tuple[tuple[int, bytes], ...] = ()    # each player's record's flags, and its gPlayerNames
    progress_gates: bytes = bytes(PROGRESS_GATES)       # the context's progressGates
    menu_rows: tuple[tuple, ...] = ()                   # the generic menu's rows in use, before the frame
    opening: bool = False                               # screenStarted 0: the frame sets the rows before drawing
    map_screen: tuple[int, ...] = (MAP_CENTRE_Y, MAP_FOCAL, *MAP_WINDOW)   # centreY, focal and the window kept to:
    #                                                     the window is shared, and a race's or the garage's may
    #                                                     leave its right edge at 240


@dataclass(frozen=True)
class Tables:
    fonts: results.Tables
    names: tuple[str, ...]                                  # the texts' names by their numbers
    backgrounds: dict[int, bytes]                           # each packed page's, as Picture_Decode leaves it
    screen_pictures: tuple[int, ...]                        # each screen's background, in the screen table
    pictures: dict[int, tuple[int, bytes]]                  # width, texels
    rows: dict[int, tuple[int, ...]]                        # each list's text numbers
    main_rows: tuple[int, ...]
    placeholder: bytes
    options: tuple[int, ...]
    mini_games: tuple[int, ...]
    rom: bytes = b""
    challenge_texts: tuple[int, ...] = ()
    level_texts: tuple[int, ...] = ()
    mode_events: tuple[tuple[int, int], ...] = ()       # sModeEvents: each mode's first event and count
    event_lists: tuple[tuple[tuple[int, int], ...], ...] = ()   # each mode's events: name, track
    track_menus: tuple[tuple[tuple[int, int], ...], ...] = ()
    reciprocals: tuple[int, ...] = ()
    sines: tuple[int, ...] = ()
    car_names: tuple[int, ...] = ()
    event_records: tuple[bytes, ...] = ()
    direction_texts: tuple[int, ...] = ()
    traffic_texts: tuple[int, ...] = ()
    package_groups: tuple[tuple[int, int, int, int, int], ...] = ()   # name, first part, count, levels, prize
    parts: tuple[tuple[int, int, int], ...] = ()       # name, gate, profile field
    field_max: bytes = b""                             # sFieldMaxLevels
    percent: bytes = b"%"
    stat_texts: tuple[int, ...] = ()
    part_steps: tuple[tuple[int, int], ...] = ()       # sPartLevelSteps' first two bytes a slot
    words: dict[int, bytes] = field(default_factory=dict)   # sSlashText, sDoubleSpaceText, sKmText, sMilesText,
    #                                                         sSpaceText
    event_kinds: tuple[int, ...] = ()                  # sEventKindTexts
    track_gates: tuple[bytes, ...] = ()                # sTrackGates, a menu's twelve


@lru_cache(maxsize=2)
def read_tables(rom: bytes) -> Tables:
    fonts = results.read_tables(rom)
    names = game_text.text_names(game_text.TEXT_IDS.read_text(encoding="utf-8"))
    menus = next(store for store in game_pictures.STORES if store.folder == "menus")
    pictures = game_pictures.read_directory(rom, menus)
    screens = tuple(struct.unpack_from("<H", rom, SCREEN_TABLE + SCREEN_BYTES * screen)[0]
                    for screen in range(SCREEN_COUNT))
    backgrounds = {}
    for number, entry in enumerate(pictures):
        if entry.packed and (entry.width, entry.height) == (WIDTH, HEIGHT):
            made = game_pictures.nfs_lzss.decode(rom, entry.at)[0]
            if len(made) != WIDTH * HEIGHT:
                raise ValueError("a packed page unpacks to another size")
            backgrounds[number] = made
    if not set(screens) <= set(backgrounds):
        raise ValueError("a screen's background is not a packed page: the buffer would keep an older picture")
    kept = {number: (pictures[number].width, game_pictures.read_pixels(rom, pictures[number]))
            for number in (PICTURE_CAR, PICTURE_DONE, PICTURE_UP, PICTURE_DOWN, PICTURE_UP_LIT, PICTURE_DOWN_LIT,
                           PICTURE_TICK, PICTURE_KEY_FRAME, PICTURE_WIDE_FRAME, PICTURE_FITTED,
                           PICTURE_NOT_FITTED, PICTURE_LOCKED, *range(PICTURE_SMALL_LEFT_LIT, PICTURE_SMALL_RIGHT + 1),
                           *range(PICTURE_LEFT_LIT, PICTURE_RIGHT + 1),
                           *range(PICTURE_GAUGE, PICTURE_GAUGE + GAUGE_STEPS + 1))}
    rows = {screen: struct.unpack_from(f"<{count}I", rom, at) for screen, (at, count, _title, _hints) in LISTS.items()}
    main = struct.unpack_from("<7I", rom, MAIN_ROWS)
    placeholder = rom[PLACEHOLDER:rom.index(b"\0", PLACEHOLDER)]

    def menu(at: int) -> tuple[tuple[int, int], ...]:
        count = struct.unpack_from("<H", rom, at)[0]
        if count > 20:
            raise ValueError("a menu of more than twenty rows")
        return tuple(struct.iter_unpack("<2H", rom[at + 2:at + 2 + 4 * count]))

    modes = struct.unpack_from(f"<{2 * CAREER_MODES}B", rom, MODE_EVENTS)
    return Tables(fonts, tuple(names), backgrounds, screens, kept, rows, main, placeholder,
                  struct.unpack_from("<4I", rom, OPTION_ROWS),
                  struct.unpack_from(f"<{MINI_GAME_COUNT}I", rom, MINI_GAME_ROWS), rom,
                  struct.unpack_from("<3I", rom, CHALLENGE_TEXTS), struct.unpack_from(f"<{LEVELS}I", rom, LEVEL_TEXTS),
                  tuple(zip(modes[::2], modes[1::2])),
                  tuple(menu(EVENT_LISTS + MENU_BYTES * mode) for mode in range(CAREER_MODES)),
                  tuple(menu(TRACK_MENUS + MENU_BYTES * mode) for mode in range(TRACK_MENU_COUNT)),
                  struct.unpack_from("<32768i", rom, sectors.RECIPROCALS - ROM),
                  struct.unpack_from(f"<{player_model.HALF_TURN}h", rom, player_model.SINES),
                  tuple(struct.unpack_from("<I", rom, CAR_NAMES + CAR_BYTES * car)[0] for car in range(CAR_COUNT)),
                  tuple(rom[EVENT_RECORDS + EVENT_BYTES * event:][:EVENT_BYTES] for event in range(EVENT_COUNT)),
                  struct.unpack_from("<2I", rom, DIRECTION_TEXTS), struct.unpack_from("<3I", rom, TRAFFIC_TEXTS),
                  tuple(struct.unpack_from("<IHBBB", rom, PACKAGE_GROUPS + GROUP_BYTES * group)
                        for group in range(GROUP_COUNT)),
                  tuple((name, gate, field) for name, gate, field in (
                      struct.unpack_from("<I2xxBB", rom, PARTS + PART_BYTES * part) for part in range(PART_COUNT))),
                  rom[FIELD_MAX_LEVELS:FIELD_MAX_LEVELS + FIELD_COUNT], rom[PERCENT:rom.index(b"\0", PERCENT)],
                  struct.unpack_from(f"<{STAT_ROWS}I", rom, STAT_TEXTS),
                  tuple(struct.unpack_from("<2b", rom, PART_LEVEL_STEPS + 4 * slot) for slot in range(PART_SLOTS)),
                  {at: rom[at:rom.index(b"\0", at)] for at in (SLASH, DOUBLE_SPACE, KM_TEXT, MILES_TEXT, SPACE)},
                  struct.unpack_from("<4I", rom, EVENT_KINDS),
                  tuple(rom[TRACK_GATES + GATES_A_MENU * menu:][:GATES_A_MENU] for menu in range(TRACK_MENU_COUNT)))


class Page:
    """The page shown, and the drawers' ways to draw on it."""

    def __init__(self, tables: Tables, look: Look) -> None:
        if not 0 <= look.language < 4:
            raise ValueError("no such language")
        if look.title_as_line:
            raise ValueError("a title drawn as a line is not worked out")
        self.tables, self.look = tables, look
        picture = tables.screen_pictures[look.screen] if look.background is None else look.background
        self.made = bytearray(tables.backgrounds[picture])               # ShownPage_CopyImage(gPictureBuffer)
        self.said = 0

    def now(self) -> int:
        """gFrameCount as the next text is drawn: the screen's drawing outlasts a video frame, and the interrupt
        moves the count on between two rows. Without a clock, the count read before the frame."""
        return self.look.clock[self.said] if self.said < len(self.look.clock) else self.look.frame

    def resolve(self, text: int | str) -> bytes:
        """Text_ResolveString."""
        if isinstance(text, int):
            if text > LAST_STRING_ID:
                raise ValueError("a text given by its address")
            text = self.tables.names[text]
        return results.resolve(self.tables.fonts, self.look.language, text)

    def say(self, text: int | str | bytes, x: int, y: int, colour: int = WHITE, align: int = LEFT,
            style: int = LARGE) -> None:
        """Text_DrawStyled."""
        self.said += 1
        results.draw_text(self.tables.fonts, self.made, style, text if isinstance(text, bytes) else self.resolve(text),
                          x, y, align, colour)

    def line(self, text: bytes, x: int, y: int, colour: int = WHITE, align: int = LEFT, style: int = LARGE) -> None:
        """Text_DrawLine, under Text_DrawStyled: the hook does not see it."""
        results.draw_text(self.tables.fonts, self.made, style, text, x, y, align, colour)

    def width(self, text: int | str, style: int = SMALL) -> int:
        """Text_Width of a text resolved."""
        return results.text_width(self.tables.fonts, self.tables.fonts.styles[style], self.resolve(text))

    def put(self, number: int, x: int, y: int) -> None:
        """Picture_DrawWithFlags: texel 0 is left out."""
        width, texels = self.tables.pictures[number]
        for at, texel in enumerate(texels):
            if texel:
                self.made[(y + at // width) * WIDTH + x + at % width] = texel

    def colour(self, row: int) -> int:
        """ROW_COLOUR: the row under the cursor blinks."""
        return (WHITE if lit(self.now()) else GOLD) if row == self.look.cursor else GOLD

    def hints(self, flags: int) -> None:
        """FrontEnd_DrawHints."""
        text = b""
        if flags & ONLY_BACK:
            text = b"| { " + self.resolve("TEXT_BACK")
        elif flags & ONLY_CONTINUE:
            text = b"| { " + self.resolve("TEXT_CONTINUE")
        else:
            if flags & BACK:
                text += b"| " + self.resolve("TEXT_BACK")
            elif flags & CANCEL:
                text += b"| " + self.resolve("TEXT_CANCEL")
            for flag, name in ((CONTINUE, "TEXT_CONTINUE"), (SELECT, "TEXT_SELECT"), (PURCHASE, "TEXT_PURCHASE"),
                               (UPGRADE, "TEXT_UPGRADED"), (OK, "TEXT_OK"), (EDIT_NAME, "TEXT_EDIT_NAME")):
                if flags & flag:
                    text += b"  { " + self.resolve(name)
                    break
        self.say(text, HINT_X, HINT_Y, align=RIGHT, style=SMALL)


def lit(count: int) -> bool:
    """MENU_BLINK_LIT: lit for five of every eight runs of eight frames."""
    return ((count >> 3) & 7) > 2


# --- The drawers, under the game's names ---------------------------------------

def draw_main_menu(page: Page) -> None:
    """MainMenu_Draw: the rows from menuScroll to menuEnd; its arrows are drawn only for more rows, never asked."""
    look = page.look
    page.say("TEXT_MAIN_MENU", TITLE_X, TITLE_Y)
    draw_points(page)
    for line, row in enumerate(range(look.scroll, look.end)):
        colour = (WHITE if lit(page.now()) else GOLD) if look.cursor + look.scroll == row else GOLD
        page.say(page.tables.main_rows[row], MENU_X, MENU_Y + ROW_HEIGHT * line, colour)
    page.hints(SELECT)


def draw_points(page: Page) -> None:
    """FrontEnd_DrawPoints."""
    page.say(str(page.look.points).encode() + b" " + page.resolve("TEXT_PTS"), POINTS_X, POINTS_Y, align=RIGHT,
             style=SMALL)
    page.put(PICTURE_DONE if page.look.career_done else PICTURE_CAR, CAR_X, CAR_Y)


def draw_list(page: Page) -> None:
    """RaceNow_Draw, RaceType_Draw (two rows in a link session), SelectLanguage_Draw, ProfileMenu_Draw,
    EditLicense_Draw, ChallengeChoice_Draw and TwoRows_Draw (a mini-game's pause): a title, rows from a table,
    hints."""
    screen = page.look.screen
    _at, count, title, hints = LISTS[screen]
    if screen == RACE_TYPE and page.look.link:
        count = LINK_RACE_TYPES
    page.say(title, TITLE_X, TITLE_Y)
    for row in range(count):
        page.say(page.tables.rows[screen][row], MENU_X, MENU_Y + ROW_HEIGHT * row, page.colour(row))
    page.hints(hints)


def draw_credits(page: Page) -> None:
    """CreditsMenu_Draw: CREDITS over a placeholder line."""
    page.say("TEXT_CREDITS", TITLE_X, TITLE_Y)
    page.say(page.tables.placeholder, MENU_X, MENU_Y)
    page.hints(ONLY_BACK)


def draw_options(page: Page) -> None:
    """OptionsMenu_Draw, outside a race's pause (gRaceEnd 0): AUDIO, SETTINGS, LANGUAGE, CREDITS and DELETE
    PROFILE."""
    if page.look.race_end:
        raise ValueError("the options of a race's pause are not worked out")
    page.say("TEXT_OPTIONS", TITLE_X, TITLE_Y)
    for row, text in enumerate((*page.tables.options, "TEXT_DELPROFILE")):
        page.say(text, MENU_X, MENU_Y + ROW_HEIGHT * row, page.colour(row))
    page.hints(MENU_HINTS)


def draw_mini_games(page: Page) -> None:
    """MiniGames_Draw: a locked game grey, and white without blinking under the cursor."""
    page.say("TEXT_MINIGAMES", TITLE_X, TITLE_Y)
    for row, text in enumerate(page.tables.mini_games):
        open_ = page.look.unlocked >> row & 1
        if row == page.look.cursor:
            colour = page.colour(row) if open_ else WHITE
        else:
            colour = GOLD if open_ else GREY
        page.say(text, MENU_X, MENU_Y + ROW_HEIGHT * row, colour)
    page.hints(MENU_HINTS)


class Sines:
    """Math_Sin and Math_Cos over the cartridge's half-turn table."""

    def __init__(self, sines: tuple[int, ...]) -> None:
        self.sines = sines

    def sine(self, angle: int) -> int:
        at = angle & (player_model.FULL_TURN - 1)
        half = player_model.HALF_TURN
        return self.sines[at] if at < half else -self.sines[at - half]

    def cosine(self, angle: int) -> int:
        return self.sine(angle + player_model.FULL_TURN // 4)


class MapThings(entities.Things):
    """The menus' world as Render_ModelEnd reads it, the model's rotation given whole (Picture_DrawTurned)."""

    def __init__(self, read, transform: tuple[int, ...]) -> None:
        super().__init__(read, 0, 0, PICTURES, ASSET_STORE, 0, *MENU_MODELS, (0, 0))
        self.transform = transform

    def ground(self, number: int) -> tuple[int, ...]:
        return self.transform


class MapScene(entities.Scene):
    """Render_ModelEnd over the page, kept to the menus' screen: no sectors, only the model's polygons."""

    def __init__(self, tables: Tables, page: bytearray, transform: tuple[int, ...], screen: tuple[int, ...]) -> None:
        rom = tables.rom

        def read(at: int, count: int) -> bytes:
            found = rom[at - ROM:at - ROM + count] if at >= ROM else b""
            if len(found) != count:
                raise ValueError(f"the map reads outside the cartridge at 0x{at:08X}")
            return found

        self.tables, self.page, self.pitch = type("Read", (), {"read": staticmethod(read)})(), page, WIDTH
        centre_y, focal, *window = screen
        self.view = View((), (0, 0, 0), (MAP_CENTRE_X, centre_y), tuple(window), focal)
        self.left, self.top, self.right, self.bottom = window
        self.by, self.things = tables.reciprocals, MapThings(read, transform)
        self.counts = {"models": 0, "polygons": 0}


def draw_map(page: Page) -> None:
    """Map_DrawCircuit: the track under the cursor (the career's list of the mode, else the mode's track menu),
    its map turned by gFrameCount over a tilt of 0x800, at sMapPosition; nothing for a track without a map."""
    look, tables = page.look, page.tables
    rows = (tables.event_lists if look.career_race else tables.track_menus)[look.mode]
    track = rows[look.scroll + look.cursor][1]
    picture = struct.unpack_from("<H", tables.rom, TRACKS + TRACK_BYTES * track + TRACK_MAP)[0]
    if not picture:
        return
    frame = look.map_frame if look.map_frame is not None else page.look.clock[0] if page.look.clock else look.frame
    sines = Sines(tables.sines)
    turn = turning.multiply(turning.turn_y(sines, (frame << MAP_TURN_SHIFT) & ANGLE_MASK),
                            turning.turn_x(sines, MAP_TILT))
    transform = (*turn, *struct.unpack_from("<3i", tables.rom, MAP_POSITION))
    scene = MapScene(tables, page.made, transform, look.map_screen)
    entry = scene.things.asset(picture)
    scene.model(MAP_MODEL, 0, entry, ASSET_STORE + entry[1])


def gauge(page: Page, x: int, y: int, which: int) -> int:
    """ChallengeMenu_DrawGauge: the picture of 0 to 10 steps and the percentage it keeps (percentDone); 6 the
    mini-games, one step for each spent, 0 the circuit's three levels, else mode which - 1."""
    look, modes = page.look, page.tables.mode_events
    if which == 6:
        steps = bin(look.spent & (1 << MINI_GAME_SLOTS) - 1).count("1")
        percent = steps * 10
    else:
        if which == 0:
            total = sum(modes[mode][1] for mode in range(CAREER_LEVEL_1, CAREER_LEVEL_1 + LEVELS))
            done = sum(look.events_done[mode] for mode in range(CAREER_LEVEL_1, CAREER_LEVEL_1 + LEVELS)
                       if look.events_done[mode] != NO_EVENTS)
        else:
            total = modes[which - 1][1]
            done = 0 if look.events_done[which - 1] == NO_EVENTS else look.events_done[which - 1]
        percent = 300 // total * done // 3
        steps = percent // 10
    page.put(PICTURE_GAUGE, x, y)
    page.put(PICTURE_GAUGE + steps, x, y)
    return percent


def draw_progress(page: Page, label: int, row: int, y: int, which: int) -> None:
    """A row of UNDERGROUND CHALLENGE or CIRCUIT: its label, its gauge, its percentage and, at 100, the star."""
    page.say(label, LABEL_X, y, page.colour(row), RIGHT)
    percent = gauge(page, GAUGE_X, y + 4, which)
    page.say(str(percent).encode() + b"%", PERCENT_X, y + 2, WHITE, RIGHT, SMALL)
    if percent == 100:
        page.put(PICTURE_DONE, DONE_X, y)


def draw_challenge(page: Page) -> None:
    """ChallengeMenu_Draw: CIRCUIT, DRAG and DRIFT with their gauges (0, 1 and 2), BONUS with the mini-games'
    (6), GARAGE."""
    page.say("TEXT_UCHALLENGE", TITLE_X, TITLE_Y)
    y = MENU_Y
    for row, label in enumerate(page.tables.challenge_texts):
        draw_progress(page, label, row, y, row)
        y += ROW_HEIGHT
    draw_progress(page, "TEXT_BONUS", 3, y, 6)
    page.say("TEXT_GARAGE", LABEL_X, y + ROW_HEIGHT, page.colour(4), RIGHT)
    page.hints(MENU_HINTS)


def draw_circuit(page: Page) -> None:
    """CircuitMenu_Draw: LEVEL 1 to 3, each with its mode's gauge (3 to 5: modes 2 to 4)."""
    page.say("TEXT_CIRCUIT", TITLE_X, TITLE_Y)
    for row, label in enumerate(page.tables.level_texts):
        draw_progress(page, label, row, MENU_Y + ROW_HEIGHT * row, row + 3)
    page.hints(MENU_HINTS)


def draw_events(page: Page) -> None:
    """EventsList_Draw: the mode's events from menuScroll to menuEnd, the map, the arrows past nine events."""
    look, tables = page.look, page.tables
    if not 0 <= look.mode < CAREER_MODES:
        raise ValueError("no such career mode")
    if look.mode > CAREER_DRIFT:
        page.say(tables.level_texts[look.mode - CAREER_LEVEL_1], TITLE_X, TITLE_Y)
    else:
        page.say("TEXT_DRAG" if look.mode == CAREER_DRAG else "TEXT_DRIFT", TITLE_X, TITLE_Y)
    draw_map(page)
    events, done = tables.event_lists[look.mode], look.events_done[look.mode]
    if len(events) > EVENT_ROWS:
        page.put(PICTURE_UP_LIT if look.scroll > 0 else PICTURE_UP, ARROW_X, MENU_Y)
        page.put(PICTURE_DOWN_LIT if look.end < len(events) else PICTURE_DOWN, ARROW_X, LAST_ARROW_Y)
    y = MENU_Y
    for row in range(look.scroll, look.end):
        locked = row > done or done == NO_EVENTS
        if look.cursor + look.scroll == row:
            colour = WHITE if locked else (WHITE if lit(page.now()) else GOLD)
        else:
            colour = GREY if locked else GOLD
        page.say(events[row][0], MENU_X, y, colour, LEFT, SMALL)
        if row < done and done != NO_EVENTS:
            page.put(PICTURE_TICK, page.width(events[row][0]) + MENU_X + 4, y)
        y += EVENT_ROW_HEIGHT
    page.hints(MENU_HINTS)


def draw_details(page: Page) -> None:
    """EventInfo_Draw and RandomRace_Draw: what the race will be, a label and its value a line."""
    look, tables = page.look, page.tables
    info = look.screen == EVENT_INFO
    page.say("TEXT_EVENTINFO" if info else "TEXT_RANDOMRACE", TITLE_X, TITLE_Y)
    page.hints(MENU_HINTS)
    page.say("TEXT_YOUR_CAR", YOUR_CAR_X, YOUR_CAR_Y, WHITE, LEFT, SMALL)
    if not 0 <= look.car < CAR_COUNT:
        raise ValueError("no such car")
    page.say(tables.car_names[look.car], page.width("TEXT_YOUR_CAR") + YOUR_CAR_X + CAR_GAP, YOUR_CAR_Y, RED,
             LEFT, SMALL)
    x, y = DETAILS_X, DETAILS_Y
    page.say("TEXT_EVENT", x - 4, y, WHITE, RIGHT, SMALL)

    def value(text: int | str | bytes, at: int) -> None:
        page.say(text, x + 4, at, GOLD, LEFT, SMALL)

    if info:
        mode, index = look.career_event
        if not 0 <= mode < CAREER_MODES or not 0 <= index < len(tables.event_lists[mode]):
            raise ValueError("no such career event")
        record = tables.event_records[tables.mode_events[mode][0] + index]
        if mode == CAREER_DRAG:
            value("TEXT_DRAG", y)
        elif mode == CAREER_DRIFT:
            value("TEXT_DRIFT", y)
        else:
            if record[EVENT_TYPE] in EVENT_TYPES:
                value(EVENT_TYPES[record[EVENT_TYPE]], y)
            y += LINE_HEIGHT
            value(tables.level_texts[mode - CAREER_LEVEL_1], y)
        name = tables.event_lists[mode][index][0]
        direction, opponents, laps, traffic = (record[at] for at in (EVENT_DIRECTION, EVENT_OPPONENTS, EVENT_LAPS,
                                                                     EVENT_TRAFFIC))
        drag = mode == CAREER_DRAG
    else:
        index, direction, opponents, laps, traffic = look.race
        if not 0 <= look.mode < TRACK_MENU_COUNT or not 0 <= index < len(tables.track_menus[look.mode]):
            raise ValueError("no such race")
        if look.mode in MODE_TEXTS:
            value(MODE_TEXTS[look.mode], y)
        name = tables.track_menus[look.mode][index][0]
        drag = look.mode == MODE_DRAG
    y += LINE_HEIGHT
    value(name, y)
    y += 2 * LINE_HEIGHT
    page.say("TEXT_DIRECTION", x - 4, y, WHITE, RIGHT, SMALL)
    value(tables.direction_texts[direction], y)
    y += LINE_HEIGHT
    page.say("TEXT_OPPONENTS", x - 4, y, WHITE, RIGHT, SMALL)
    value(str(opponents).encode(), y)
    y += LINE_HEIGHT
    if not drag:
        page.say("TEXT_NUM_LAPS", x - 4, y, WHITE, RIGHT, SMALL)
        value(str(laps).encode(), y)
        y += LINE_HEIGHT
    page.say("TEXT_TRAFFIC", x - 4, y, WHITE, RIGHT, SMALL)
    value(tables.traffic_texts[traffic], y)


def draw_name_entry(page: Page) -> None:
    """NameEntry_Run: the title (HOMETOWN with keyboardMode, else ENTER NAME) and the hints (A alone while no
    profile is saved and no letter typed), from what the frame began with; then NameEntry_Frame, which handles the
    button first: the eight letters and the cursor's frame as it leaves them, none when the entry ended."""
    look = page.look
    page.say("TEXT_HOMETOWN" if look.hometown else "TEXT_ENTER_NAME", TITLE_X, TITLE_Y)
    page.hints(SELECT if not look.saved and look.typed_before == 0 else MENU_HINTS)
    if look.name_done:
        return
    column, row = look.keys
    if len(look.name) != NAME_LETTERS or not (0 <= column < KEY_COLUMNS and 0 <= row <= LAST_KEY_ROW):
        raise ValueError("no such name or key")
    for number, letter in enumerate(look.name):
        page.line(bytes([letter]) if letter else b"", NAME_X + NAME_GAP * number, NAME_Y, WHITE, results.CENTRE,
                  SMALL)
    if row == LAST_KEY_ROW:
        wide = 0 if column <= 2 else 1 if column <= 6 else 2
        page.put(PICTURE_WIDE_FRAME, KEYS_X + WIDE_KEY * wide, KEYS_Y + KEY_SIZE * row)
    else:
        page.put(PICTURE_KEY_FRAME, KEYS_X + KEY_SIZE * column, KEYS_Y + KEY_SIZE * row)


def draw_performance(page: Page) -> None:
    """Performance_Draw: the car's name in red, then the groups from menuScroll to menuEnd, each its name, its points
    and "%", the row under the cursor blinking; the arrows, lit while the list goes on that way. Its gauges are
    sprites."""
    look, tables = page.look, page.tables
    if not 0 <= look.car < CAR_COUNT or not 0 <= look.scroll <= look.end <= GROUP_COUNT:
        raise ValueError("no such car or rows")
    page.say("TEXT_PERFORMANCE", TITLE_X, TITLE_Y)
    draw_points(page)
    page.say(tables.car_names[look.car], PERFORMANCE_CAR_X, PERFORMANCE_CAR_Y, RED, LEFT, SMALL)
    y = FIRST_ROW_Y
    for group in range(look.scroll, look.end):
        colour = (WHITE if lit(page.now()) else GOLD) if look.cursor + look.scroll == group else GOLD
        page.say(tables.package_groups[group][0], PERFORMANCE_NAME_X, y, colour, RIGHT, SMALL)
        page.say(str(look.garage.points[group]).encode(), GROUP_POINTS_X, y, colour, RIGHT, SMALL)
        page.say(tables.percent, PERCENT_X_AFTER, y, colour, LEFT, SMALL)
        y += ROW_STEP
    page.put(PICTURE_UP_LIT if look.scroll > 0 else PICTURE_UP, PERFORMANCE_ARROW_X, FIRST_ROW_Y)
    page.put(PICTURE_DOWN_LIT if look.end < GROUP_COUNT else PICTURE_DOWN, PERFORMANCE_ARROW_X, LAST_ARROW_Y)
    page.hints(MENU_HINTS)


def draw_package_group(page: Page) -> None:
    """PackageGroup_Draw: the group's name and the car's points in it; a row for each package and one for the
    mini-game's prize: its name, a picture (locked while its level's gate is not open, or the prize's mini-game not
    played; else fitted or not, the level shown against the garage car's), the level and the level's name; under the
    cursor's row the cost (COST 4 PTS.) when its level is open and not yet paid for; the arrows either side of the
    level under the cursor. PackageGroup_Run sets the first part and the field before the first frame's drawing.
    Its gauges are sprites."""
    look, tables, garage = page.look, page.tables, page.look.garage
    if not 0 <= garage.group < GROUP_COUNT or not 0 <= look.car < CAR_COUNT:
        raise ValueError("no such group or car")
    name, first, count, levels, _prize = tables.package_groups[garage.group]
    if not garage.opening:
        first = garage.first_part
    prize = first + count * levels
    if not (prize < PART_COUNT and 0 <= look.cursor <= count):
        raise ValueError("no such part or row")
    field = tables.parts[first + look.cursor][2] if garage.opening else garage.field
    on_prize = garage.on_prize and not garage.opening
    if not 0 <= field < FIELD_COUNT:
        raise ValueError("no such field")

    def level(profile: bytes, at: int) -> int:
        return profile[PACKAGE_LEVELS + at]

    def is_open(part: int) -> bool:
        return tables.parts[part][1] <= garage.progress
    spent = bool(look.spent >> garage.group & 1)
    page.say(name, TITLE_X, TITLE_Y)
    draw_points(page)
    page.say(tables.car_names[look.car], PART_CAR_X, PART_CAR_Y, RED, LEFT, SMALL)
    page.say(name, PART_GROUP_X, PART_GROUP_Y, WHITE, RIGHT, SMALL)
    page.say(str(garage.points[garage.group]).encode(), GROUP_POINTS_X, PART_GROUP_Y, WHITE, RIGHT, SMALL)
    page.say(tables.percent, PERCENT_X_AFTER, PART_GROUP_Y, WHITE, LEFT, SMALL)
    y = PART_FIRST_Y
    for row in range(count + 1):
        colour = page.colour(row)
        part_name, _gate, part_field = tables.parts[first + row if row < count else prize]
        page.say(part_name, PART_NAME_X, y, colour, RIGHT, SMALL)
        before = level(garage.kept, part_field)
        if row < count:
            locked = before and not is_open(first + (before - 1) * count + row)
        else:
            locked = before and not spent
        if locked:
            picture = PICTURE_LOCKED
        else:
            picture = PICTURE_FITTED if before == level(garage.fitted, part_field) else PICTURE_NOT_FITTED
        page.put(picture, PART_PICTURE_X, y - 2)
        page.say(str(before).encode(), PART_LEVEL_X, y, colour, LEFT, SMALL)
        page.say("TEXT_UNMODIFIED" if before == 0 else part_name + before, PART_WORD_X, y, colour, LEFT, SMALL)
        if row < count:
            y += PART_ROW_HEIGHT
    shown = level(garage.kept, field)
    if shown:
        cost_open = spent if on_prize else is_open(first + (shown - 1) * count + look.cursor)
        if cost_open and not garage.nibbles[field] >> (shown - 1) & 1:
            text = page.resolve("TEXT_COST") + b" " + str(LEVEL_COST).encode() + b" " + page.resolve("TEXT_PTS")
            page.say(text, COST_X, y + COST_DOWN, RED, LEFT, SMALL)
    arrow_y = look.cursor * PART_ROW_HEIGHT + ARROW_TOP + 2
    page.put(PICTURE_SMALL_LEFT if shown == 0 else PICTURE_SMALL_LEFT_LIT, ARROW_LEFT_X, arrow_y)
    page.put(PICTURE_SMALL_RIGHT if shown == tables.field_max[field] else PICTURE_SMALL_RIGHT_LIT, ARROW_RIGHT_X,
             arrow_y)
    page.hints(MENU_HINTS)


def draw_view_profile(page: Page) -> None:
    """ViewProfile_Draw: the name, the cars owned out of 18, the events done out of 80 and the career's percentage,
    each label right-aligned at 148 and its value in gold at 156, large."""
    look, words = page.look, page.tables.words
    done = sum(count for count in look.events_done if count != NO_EVENTS)
    values = (look.profile_name, str(bin(look.owned & (1 << CAR_COUNT) - 1).count("1")).encode() + words[SLASH]
              + str(OWNED_OF).encode(), str(done).encode() + words[SLASH] + str(EVENTS_OF).encode(),
              str(done * 100 // EVENTS_OF).encode() + page.tables.percent)
    page.say("TEXT_VIEW_PROFILE", TITLE_X, TITLE_Y)
    for label, value, y in zip(("TEXT_NAMEC", "TEXT_CARS_OWNED", "TEXT_EVENTS_COMPLETE", "TEXT_PER_GAME_COMPLETE"),
                               values, PROFILE_ROWS_Y):
        page.say(label, PROFILE_LABEL_X, y, WHITE, RIGHT, LARGE)
        page.say(value, PROFILE_VALUE_X, y, GOLD, LEFT, LARGE)
    page.hints(BACK | EDIT_NAME)


def grade_parts(tables: Tables, levels: bytes) -> int:
    """Car_GradeParts: each graded slot 0 to 3 against its two steps; 4 when all nine are at 3."""
    best = top = 0
    for slot, (first, second) in enumerate(tables.part_steps):
        if slot in UNGRADED:
            continue
        level = int.from_bytes(levels[slot:slot + 1], "little", signed=True)
        grade = GRADE_TOP if level > first + second else 2 if level > first else 1 if level > 0 else 0
        top += grade == GRADE_TOP
        best = max(best, grade)
    return GRADE_ALL if top == PART_SLOTS - len(UNGRADED) else best


def draw_player_stats(page: Page) -> None:
    """PlayerStats_Draw: the statistics from menuScroll to menuEnd, 12 lines apart from y = 28, each its label
    right-aligned at 124 and its value in gold at 132: the distance and the fastest speed in miles or kilometres,
    the speed's unit at 156; the ride style (Car_GradeParts, worked out as it is drawn) as a word."""
    look, tables = page.look, page.tables
    if not 0 <= look.scroll <= look.end <= STAT_ROWS or len(look.stats) != STAT_COUNT:
        raise ValueError("no such rows")
    page.say("TEXT_PLAYER_STATS", TITLE_X, TITLE_Y)
    y = STAT_FIRST_Y
    for row in range(look.scroll, look.end):
        page.say(tables.stat_texts[row], STAT_LABEL_X, y, WHITE, RIGHT, SMALL)
        if row == STAT_ROWS - 1:
            page.say(STYLE_WORDS[grade_parts(tables, look.part_levels)], STAT_VALUE_X, y, GOLD, LEFT, SMALL)
        else:
            value = look.stats[STAT_DRAWN[row]]
            if row < 2 and look.metric:
                value = value * MILES_TO_KM >> 12
            text = str(value).encode()
            if row == 0:
                text += tables.words[DOUBLE_SPACE] + tables.words[KM_TEXT if look.metric else MILES_TEXT]
            page.say(text, STAT_VALUE_X, y, GOLD, LEFT, SMALL)
            if row == 1:
                page.say("TEXT_UNITS_KPH" if look.metric else "TEXT_UNITS_MPH", STAT_UNIT_X, y, GOLD, LEFT, SMALL)
        y += ROW_STEP
    page.hints(BACK)


def event_slot_locked(look: Look, row: int) -> bool:
    """EventSlotLocked: row n is the mode ((n + 4) % 10) / 2's fifth or tenth event, by its parity."""
    slot = (row + 4) % 10
    done = look.events_done[slot // 2]
    done = 0 if done == NO_EVENTS else done
    return done < (10 if slot & 1 else 5)


def draw_challenge_list(page: Page) -> None:
    """ChallengeList_Draw: the title BONUS and the arrows, then the rows from menuScroll to menuEnd, each its kind and
    number: gold if open, grey if not; under the cursor blinking if open, white if not; a tick after a row whose
    mini-game is spent."""
    look, tables = page.look, page.tables
    if not 0 <= look.scroll <= look.end <= CHALLENGE_ROWS:
        raise ValueError("no such rows")
    page.say("TEXT_BONUS", TITLE_X, TITLE_Y)
    page.put(PICTURE_UP_LIT if look.scroll > 0 else PICTURE_UP, CHALLENGE_ARROW_X, MENU_Y)
    page.put(PICTURE_DOWN_LIT if look.end <= CHALLENGE_SHOWN else PICTURE_DOWN, CHALLENGE_ARROW_X, LAST_ARROW_Y)
    y = MENU_Y
    for row in range(look.scroll, look.end):
        locked = event_slot_locked(look, row)
        if look.cursor + look.scroll == row:
            colour = WHITE if locked else (WHITE if lit(page.now()) else GOLD)
        else:
            colour = GREY if locked else GOLD
        text = page.resolve(tables.event_kinds[row % 4]) + tables.words[SPACE] + str(row // 4 + 1).encode()
        page.say(text, MENU_X, y, colour, LEFT, SMALL)
        if look.spent >> row & 1:
            width = results.text_width(tables.fonts, tables.fonts.styles[SMALL], text)
            page.put(PICTURE_TICK, MENU_X + width + 4, y)
        y += ROW_STEP
    page.hints(MENU_HINTS)


def draw_link_setup(page: Page) -> None:
    """LinkSetup_Draw: ACCEPT once the host's session is open and the last exchange answered 0 (then the hints add
    SELECT), CONNECTING.... before; then how many players are connected, or WAITING FOR PLAYERS with none."""
    flags, count, last = page.look.link_status
    if not 0 <= count <= LINK_PLAYERS:
        raise ValueError("no such player count")
    host = last == 0 and flags & SERIAL_OPEN and flags & SERIAL_HOST
    page.say("TEXT_MULTIPLAYER", TITLE_X, TITLE_Y)
    page.say("TEXT_ACCEPT" if host else "TEXT_CONNECTING", LINK_X, MENU_Y + LINK_FIRST_DOWN, WHITE, results.CENTRE)
    players = page.tables.names.index("TEXT_PLAYERS_CONNECTED1") - 1 + count if count else "TEXT_WAITING_FOR_PLAYERS"
    page.say(players, LINK_X, MENU_Y + LINK_SECOND_DOWN, WHITE, results.CENTRE)
    page.hints(BACK | SELECT if host else BACK)


def legal_rows(text: bytes) -> list[bytes]:
    """Text_DrawLegalLine's rows: words put in a row of 28 letters at most, one longer than a row cut by a hyphen."""
    rows, row, at, start = [], b"", 0, 0
    text += b"\0"
    while text[at]:
        word = at
        while text[at] not in b" \0":
            at += 1
        row += text[word:at + 1]                                # the space or the end with it
        at += bool(text[at])
        if len(row) >= LEGAL_ROW_LETTERS:
            if word > start:
                rows.append(row[:-1].rpartition(b" ")[0])
                at = word
            else:
                cut = row[:-1] if row[-1:] in (b" ", b"\0") else row
                rows.append(cut[:LEGAL_ROW_LETTERS] + (b"-" if len(cut) > LEGAL_ROW_LETTERS else b""))
                at = start + LEGAL_ROW_LETTERS
                at += text[at:at + 1] == b" "
            row, start = b"", at
    return [*rows, row.split(b"\0")[0]]


def draw_link_error(page: Page) -> None:
    """LinkError_Draw: the advice to check the cable, centred, by rows."""
    page.say("TEXT_MULTIPLAYER", TITLE_X, TITLE_Y)
    for number, row in enumerate(legal_rows(page.resolve("TEXT_COMMS_ERROR"))[:ERROR_ROWS]):
        page.line(row, WIDTH // 2, ERROR_Y + LEGAL_ROW_HEIGHT * number, align=CENTRE)
    page.hints(CONTINUE)


def draw_lobby(page: Page) -> None:
    """MultiplayerScreen_Draw: each ready player's name and READY, in the player's own row."""
    look = page.look
    count = look.link_status[1]
    if not 0 <= count <= LINK_PLAYERS or len(look.link_players) < count:
        raise ValueError("no such player count")
    page.say("TEXT_MULTIPLAYER", TITLE_X, TITLE_Y)
    for row, (flags, name) in enumerate(look.link_players[:count]):
        if flags & LINK_READY:
            y = MENU_Y + ROW_HEIGHT * row
            page.say(name[:LINK_NAME_LETTERS].split(b"\0")[0], MENU_X, y, WHITE)
            page.say("TEXT_READY", MENU_X + READY_X, y, WHITE)
    page.hints(BACK)


def draw_track_choice(page: Page) -> None:
    """TrackChoice_Draw: RACE NOW, the map of the track under the cursor (the mode's menu: careerRace is 0), the
    arrows past nine tracks, then the tracks from menuScroll to menuEnd: gold while open (its gate in progressGates),
    grey while not; under the cursor blinking if open, white if not."""
    look, tables = page.look, page.tables
    if not 0 <= look.mode < TRACK_MENU_COUNT or look.career_race:
        raise ValueError("no such track menu")
    tracks = tables.track_menus[look.mode]
    if not 0 <= look.scroll <= look.end <= len(tracks) or not 0 <= look.scroll + look.cursor < len(tracks):
        raise ValueError("no such rows")
    page.say("TEXT_RACENOW", TITLE_X, TITLE_Y)
    draw_map(page)
    if len(tracks) > EVENT_ROWS:
        page.put(PICTURE_UP_LIT if look.scroll > 0 else PICTURE_UP, ARROW_X, MENU_Y)
        page.put(PICTURE_DOWN_LIT if look.end < len(tracks) else PICTURE_DOWN, ARROW_X, LAST_ARROW_Y)
    y = MENU_Y
    for row in range(look.scroll, look.end):
        gate = tables.track_gates[look.mode][row]
        open_ = gate < PROGRESS_GATES and look.progress_gates[gate]
        if look.cursor + look.scroll == row:
            colour = (WHITE if lit(page.now()) else GOLD) if open_ else WHITE
        else:
            colour = GOLD if open_ else GREY
        page.say(tracks[row][0], MENU_X, y, colour, LEFT, SMALL)
        y += EVENT_ROW_HEIGHT
    page.hints(MENU_HINTS)


def setting_rows(mode: int, link: bool) -> tuple[tuple, ...]:
    """CustomRace_Run's first frame: the rows by mode, the traffic and the catch-up only outside a link game."""
    alone = not link
    if mode == MODE_CIRCUIT:
        return (DIRECTION_ROW, LAPS_ROW) + ((TRAFFIC_ROW, CATCH_UP_ROW) if alone else ())
    if mode == MODE_DRAG:
        return (DIRECTION_ROW,) + ((TRAFFIC_ROW, CATCH_UP_ROW) if alone else ())
    if mode == MODE_DRIFT:
        return DIRECTION_ROW, LAPS_ROW
    if mode == MODE_LAP_KNOCKOUT:
        return DIRECTION_ROW, OPPONENTS_ROW, TRAFFIC_ROW, CATCH_UP_ROW
    if mode in (MODE_TIME_TRIAL, MODE_FREE_RUN):
        return DIRECTION_ROW, LAPS_ROW, TRAFFIC_ROW
    raise ValueError("a mode with no settings")


def draw_custom_race(page: Page) -> None:
    """MenuRows_Draw for the custom race: RACE NOW, then each row its label (blinking under the cursor) and its
    value in gold, a number or the text its list gives; the rows are the first frame's when the screen opens."""
    look, rom = page.look, page.tables.rom
    rows = setting_rows(look.mode, bool(look.link)) if look.opening else look.menu_rows
    if not 0 < len(rows) <= SETTING_ROWS:
        raise ValueError("no such rows")
    page.say("TEXT_RACENOW", TITLE_X, TITLE_Y)
    y = SETTING_Y
    for row, (label, _lowest, _highest, shown, _kind, is_list, options) in enumerate(rows):
        page.say(label, SETTING_X, y, page.colour(row))
        if is_list:
            if not ROM <= options < ROM + len(rom):
                raise ValueError("a list's texts out of the cartridge")
            value = struct.unpack_from("<I", rom, options - ROM + 4 * shown)[0]
        else:
            value = str(shown).encode()
        page.say(value, SETTING_VALUE_X, y, GOLD)
        y += ROW_HEIGHT
    page.hints(MENU_HINTS)


DRAWERS = {MAIN_MENU: draw_main_menu, EVENT_INFO: draw_details, RANDOM_RACE: draw_details,
           CREDITS: draw_credits, OPTIONS: draw_options, MINI_GAMES: draw_mini_games,
           CHALLENGE: draw_challenge, CIRCUIT: draw_circuit, EVENTS: draw_events, NAME_ENTRY: draw_name_entry,
           PERFORMANCE: draw_performance, PACKAGE_GROUP: draw_package_group,
           VIEW_PROFILE: draw_view_profile, PLAYER_STATS: draw_player_stats, CHALLENGE_LIST: draw_challenge_list,
           LINK_SETUP: draw_link_setup, LOBBY: draw_lobby, LINK_ERROR: draw_link_error, TRACK_CHOICE: draw_track_choice,
           CUSTOM_RACE: draw_custom_race,
           **{screen: draw_list for screen in LISTS}}


def pause(tables: Tables, look: Look, paused_here: bool = True) -> bytes:
    """A race's pause, over the picture ``look.background`` names: PauseMenu_Draw, or Pause_DrawTitle on a console
    another one paused."""
    if look.background not in tables.backgrounds:
        raise ValueError("a pause names its picture")
    made = Page(tables, look)
    made.say("TEXT_PAUSED", TITLE_X, TITLE_Y)
    if not paused_here:
        made.say("TEXT_PAUSED", MENU_X, PAUSED_Y, WHITE)
        return bytes(made.made)
    for row, text in enumerate(struct.unpack_from(f"<{PAUSE_ROWS}I", tables.rom, PAUSE_TEXTS)):
        colour = GREY if look.link and row == PAUSE_ROW_OPTIONS else made.colour(row)
        made.say(text, MENU_X, MENU_Y + ROW_HEIGHT * row, colour)
    made.hints(MENU_HINTS)
    return bytes(made.made)


def page(tables: Tables, look: Look) -> bytes:
    """The page a screen's drawer leaves."""
    if look.screen not in DRAWERS:
        raise ValueError("a screen not worked out")
    made = Page(tables, look)
    DRAWERS[look.screen](made)
    if look.clock and len(look.clock) != made.said:
        raise ValueError(f"{len(look.clock)} texts drawn by the game, {made.said} by the model")
    return bytes(made.made)
