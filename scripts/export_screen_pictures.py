r"""The screens' pictures, one by one: 226 for the menus, 155 for the race.

The map of section 8ds found a store that is read and not exported: the
two screen directories, which ``extract_screen_layout.py`` draws into whole
screens and never writes singly. This writes each picture. (Model spec
section 8dt.)

``how a picture is stored``
    The record's storage byte (``+0x02``) says it. Bit ``0x04``: an OBJ
    picture, 8 x 8 tiles of four bits a pixel laid one after another --
    every item the sprite path draws names one of these. ``0x40``: an LZSS
    stream of the asset codec that decodes to width x height bytes, rows
    first. ``0x00``: those bytes as they are. The fourteen compressed
    pictures are all 240 x 160: the menus' backgrounds.

``whose colours``
    A picture stores palette indices; the colours come from elsewhere,
    and how sure they are differs by kind. The manifest says which:

    * an OBJ picture takes sixteen colours of the scene's object palette,
      the row its record names at ``+0x20``;
    * a background takes one of the sixteen 256-colour banks at
      ``rom:0x1DE018``. Which one is **not** in its record: the front end
      keeps a table of its 42 screens at ``rom:0x78D014`` -- background
      picture, bank -- the routines that open a program state pass both
      as constants (section 8dw), state 0 keeps its two logos and their
      banks in a table (section 8dy), and the boot showed four of these
      pairs before they were read (``--boot``);
    * a small 8-bit picture is drawn over whatever screen needs it and
      takes that screen's palette. Which screen that is, is read from the
      code (``read_picture_sites.py``, sections 8dv and 8dw): a picture
      drawn only where one bank is loaded -- or under several that give its
      texels the same colours -- has its colours. The others are shown
      through the bank most screens use, as a **presentation**.

``--export DIR``
    Writes every picture twice -- in colour, and as its stored indices in
    grey -- and a manifest with the storage, the palette and its basis.

``--boot`` (EXP-0025)
    Boots the game, presses on, and at every frame compares the bitmap
    with each background and the palette RAM with each bank: the pairs
    the running game shows.

``--walk`` (EXP-0027)
    Wanders the menus with a fixed list of presses and looks for each
    small picture in the bitmap, texel for texel, while the palette RAM is
    one of the banks: where a picture is seen, and under which bank.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/export_screen_pictures.py --rom $gbaRom --static
    $gbaPython -I scripts/export_screen_pictures.py --rom $gbaRom `
        --export assets/native/screen_pictures
    $gbaPython -I scripts/export_screen_pictures.py --rom $gbaRom --boot `
        --work-dir $env:TEMP\nfsu2_exp0025 --output experiments/EXP-0025
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: neither directory is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import extract_assets as assets  # noqa: E402
import extract_screen_layout as screens  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256
MENUS, RACE = 4, 0                     # the two scenes with a directory of their own
FOLDER = {MENUS: "menus", RACE: "race"}

FLAG_OBJ = 0x04                        # 4-bit tiles, the sprite path's pictures
FLAG_LZSS = assets.FLAG_LZSS
KNOWN_FLAGS = (0x00, 0x04, 0x14, 0x40)
TILE = 8
TILE_BYTES = 32                        # one 8 x 8 tile at four bits a pixel
SCREEN = (240, 160)

# The menus' sixteen palettes of 256 colours: scene 4's ``+0x04`` block.
BANKS = 0x1DE018
BANK_BYTES = 512
BANK_COUNT = 16
# The front end's table of screens: 42 records of four halfwords -- the
# background picture, its bank, and two words this tool does not read.
SCREEN_TABLE = 0x78D014
SCREEN_RECORD = 8
SCREEN_COUNT = 42
# Where the table is read: picture to 0x080FE0DC, bank shifted by nine and
# added to the banks' base, at 0x0811E0D4 to 0x0811E0FE.
SCREEN_TABLE_READER = (0x11E0D4, 0x11E102,
                       "a20def2a20e32be3bf0fe54b7d5f373cffaecd100078f95ddd94b200f6a15435")
BACKGROUND_DECODER = 0xFE0DC
# The pairs the boot shows that the table does not hold (EXP-0025).
SEEN_AT_THE_BOOT = {17: 3, 18: 4, 19: 5, 195: 15}
# Picture 20 is in neither. Its neighbours in the directory take banks 5
# and 7, and of the sixteen banks 6 leaves it smoothest. Section 8dw read
# the pair from the code -- the routine that opens program state 6 passes
# picture 20 and bank 6 -- so this is kept as what was inferred, and
# ``background_banks`` no longer rests on it.
INFERRED = {20: 6}
# Picture 65 is decoded by the race's set-up (0x081016EA), not by a menu.
RACE_BACKGROUND = 65
RACE_PALETTE = 0x659B84 + 512          # the first city's
PRESENTATION_BANK = 1                  # the bank 27 of the 42 screens load
# A small picture is tried in every bank the game is known to load when it
# has colours enough for the measure to mean something.
SMOOTH_LEAST_INDICES = 32
SMOOTH_LEAST_PIXELS = 1024
SMOOTH_MARGIN = 0.6                    # the best must beat the usual bank by this
KEY_COLOUR = 0x7C1F                    # entry 0 of every bank: the blitters' key

# Small pictures seen on screen with the palette RAM equal to a bank, that
# no call site names (EXP-0027): the four flags of the language screen.
SEEN_ON_SCREEN = {200: 15, 201: 15, 202: 15, 203: 15}
# Sections 8ei to 8ek (EXP-0034 to EXP-0036): seen whole in a program state,
# while the palette RAM was this bank: picture -> (state, bank, how the state
# was reached, the experiment).
# 34 on the results once the race mode was poked to 1; 45, 46 and 47, the
# copyright line state 18 draws by the language, under a planted language.
SEEN_IN_A_STATE = {
    34: (6, 6, "a drag race's results, the race mode poked to 1", "EXP-0034"),
    45: (18, 5, "a profile planted in French", "EXP-0034"),
    46: (18, 5, "a profile planted in German", "EXP-0034"),
    47: (18, 5, "a profile planted in Italian", "EXP-0034"),
    # section 8ej (EXP-0035): state 17 opened by a poke of its gate byte; 44
    # needed its sub-screen byte poked to 1 too, and was read at every fourth
    # frame of a still screen, not only when the screen changed
    38: (17, 1, "a drag race with state 17's gate byte poked to 8", "EXP-0035"),
    44: (17, 1, "a drag race with state 17's gate byte poked to 8 and its "
                "sub-screen byte poked to 1", "EXP-0035"),
    # section 8ek (EXP-0036): sub-screens 16 and 20 of state 17, entered by a
    # poke of the sub-screen byte, draw 39 and 40 at (18, 61) and (211, 61)
    39: (17, 1, "a drag race with state 17's gate byte poked to 8 and its "
                "sub-screen byte poked to 16, then 20", "EXP-0036"),
    40: (17, 1, "a drag race with state 17's gate byte poked to 8 and its "
                "sub-screen byte poked to 16, then 20", "EXP-0036"),
}
# The line under the first logo, by the language, English having none: Logos_Run
# (src/game/logos.c) draws them itself, by numbers of its own code that
# read_picture_sites.py does not follow, over stage 0's picture and in its bank.
# French has two (section 8fe).
LOGO_LINES = {41: "French", 224: "French", 43: "Italian", 42: "German"}
# The bound on a small picture no site names (sections 8ec and 8el): where it
# was looked for and not found.
UNNAMED_AND_UNSEEN = ("; no call site, table or inline offset names it, and it was not "
                      "seen in the walks and forced tour of EXP-0027 and EXP-0028, the "
                      "state routes of EXP-0034 to EXP-0036, or any of the 21 sub-screens "
                      "of states 16 and 17 (EXP-0037)")
# Why the code reading alone did not give a picture of SEEN_IN_A_STATE its state.
NOT_GIVEN_A_STATE = {
    45: "its site passes it through a branch the site reading does not follow",
    39: "its four sites are in routines that only state 17's table of sub-screen "
        "handlers (rom:0x78C0D8) reaches, a table the call graph does not follow",
    40: "its four sites are in routines that only state 17's table of sub-screen "
        "handlers (rom:0x78C0D8) reaches, a table the call graph does not follow",
}
# Small pictures found whole in the bitmap of a front-end screen while the
# palette RAM held a bank's colours at their own indices (EXP-0028, section
# 8dx): picture -> screen. The bank is that screen's in the screen table.
# Nine are in a run the code gives that screen; three no site was then
# known to name, and were seen on a screen entered by a poke -- section 8eb
# found their sites, behind a branch, so the code's reading now comes first.
SEEN_ON_A_SCREEN = {97: 28, 103: 23, 134: 23, 135: 23, 137: 23, 139: 23, 141: 23,
                    143: 23, 145: 23, 220: 14, 221: 14, 222: 14}
# Picture 165 was not seen whole: 6,842 of its 9,216 texels, of 91 indices,
# were in the bitmap of screen 28 -- it is a variant of the panel that
# screen shows. An inference, and marked so.
# ~~An inference~~ -- section 8eo: those texels were the screen's background.
# 165 is cut from background 153 (screen 28's), equal to it index for index
# on all but a few hundred texels, so it is in that background's palette.
SEEN_IN_PART = {165: (28, 6842)}
# picture -> (background picture, x, y) where it lies in that background
CUT_FROM_A_BACKGROUND = {165: (153, 48, 23)}
# Section 8eo: drawn under banks that colour it alike but for one texel, so no
# single palette is right; shown in the bank most of its screens agree with.
# picture -> (bank shown, the screens' banks, the texels whose colour differs)
ALMOST_ALIKE = {105: (13, (9, 12, 13, 14), 1)}


def cut_share(rom: bytes, records: list[dict], picture: int, background: int,
              x: int, y: int) -> tuple[int, int]:
    """How many of a picture's inked texels equal a background's at (x, y): (equal, inked)."""
    record, ground = records[picture], records[background]
    width, height = record["width"], record["height"]
    if not (0 <= x and 0 <= y and x + width <= ground["width"]
            and y + height <= ground["height"]):
        raise ValueError(f"picture {picture} does not fit background {background} at "
                         f"({x}, {y})")
    data, under = pixels(rom, record), pixels(rom, ground)
    equal = inked = 0
    for row in range(height):
        for column in range(width):
            value = data[row * width + column]
            if value:
                inked += 1
                equal += value == under[(y + row) * ground["width"] + x + column]
    return equal, inked
WALK_FRAMES = 24000
WALK_STEP = 30
WALK_PRESS_EVERY = 240
WALK_KEYS = ("A", "START", "DOWN", "A", "RIGHT", "A", "B", "DOWN", "DOWN", "A",
             "A", "B", "B", "UP", "A", "LEFT", "A", "START", "B", "B")
MATCH_LEAST_TEXELS = 24                # a picture with fewer is not looked for
MATCH_LEAST_INDICES = 3
MATCH_LEAST_RUN = 5

BOOT_FRAMES = 9000
BOOT_STEP = 12
BOOT_PRESS_EVERY = 360
BOOT_SAMPLE = 7                        # every seventh pixel of a frame is compared


def storage_of(flag: int, width: int, height: int) -> str:
    """How a record's pixels are stored, from its storage byte."""
    if flag not in KNOWN_FLAGS:
        raise ValueError(f"unknown storage byte 0x{flag:02X}")
    if flag & FLAG_LZSS:
        return "lzss rows"
    if flag & FLAG_OBJ:
        if width % TILE or height % TILE:
            return "stub"              # 2 x 2 records with the OBJ bit: nothing to tile
        return "tiles"
    return "rows"


def read_records(rom: bytes, scene: int) -> list[dict]:
    """The scene's picture records, each with its storage."""
    if scene not in FOLDER:
        raise ValueError(f"scene {scene} has no screen directory of its own")
    desc = screens.descriptor(rom, scene)
    out = []
    for k, pic in enumerate(screens.pictures(rom, desc)):
        at = desc["directory"] + k * screens.DIR_RECORD
        if pic["index"] != k:
            raise ValueError(f"scene {scene}: record {k} numbers itself {pic['index']}")
        flag = rom[at + 2]
        out.append({"scene": scene, "index": k, "flag": flag,
                    "storage": storage_of(flag, pic["width"], pic["height"]),
                    "width": pic["width"], "height": pic["height"],
                    "data_at": pic["data_at"], "class": pic["palette_bank"],
                    "depth_byte": pic["depth_divisor"]})
    return out


def untile(data: bytes, width: int, height: int) -> bytes:
    """Four-bit tiles laid one after another, as rows of palette indices."""
    if width % TILE or height % TILE or not width or not height:
        raise ValueError(f"{width} x {height} is not a whole number of tiles")
    cols, rows = width // TILE, height // TILE
    if len(data) != cols * rows * TILE_BYTES:
        raise ValueError(f"{len(data)} bytes are not {cols * rows} tiles")
    out = bytearray(width * height)
    for tile in range(cols * rows):
        x0, y0 = (tile % cols) * TILE, (tile // cols) * TILE
        for y in range(TILE):
            for x in range(TILE):
                byte = data[tile * TILE_BYTES + y * 4 + x // 2]
                out[(y0 + y) * width + x0 + x] = byte >> 4 if x & 1 else byte & 0x0F
    return bytes(out)


def pixels(rom: bytes, record: dict) -> bytes:
    """A picture's width x height palette indices, rows first."""
    size = record["width"] * record["height"]
    at = record["data_at"]
    if record["storage"] == "lzss rows":
        import nfs_lzss

        payload, _used = nfs_lzss.decode(rom, at)
        if len(payload) != size:
            raise ValueError(f"picture {record['index']}: the stream decodes to "
                             f"{len(payload)} bytes, declared {size}")
        return bytes(payload)
    if record["storage"] == "tiles":
        count = size // (TILE * TILE) * TILE_BYTES
        if at + count > len(rom):
            raise ValueError(f"picture {record['index']} runs past the image")
        return untile(rom[at:at + count], record["width"], record["height"])
    if at + size > len(rom):
        raise ValueError(f"picture {record['index']} runs past the image")
    return rom[at:at + size]


def screen_table(rom: bytes, pictures: int) -> list[dict]:
    """The front end's 42 screens: which background each shows, in which bank."""
    start, end, digest = SCREEN_TABLE_READER
    if hashlib.sha256(rom[start:end]).hexdigest() != digest:
        raise ValueError("the routine that reads the screen table is not the one read")
    out = []
    for screen in range(SCREEN_COUNT):
        picture, bank, word4, word6 = struct.unpack_from(
            "<4H", rom, SCREEN_TABLE + screen * SCREEN_RECORD)
        if picture >= pictures:
            raise ValueError(f"screen {screen} names picture {picture} of {pictures}")
        if bank >= BANK_COUNT:
            raise ValueError(f"screen {screen} names bank {bank} of {BANK_COUNT}")
        out.append({"screen": screen, "picture": picture, "bank": bank,
                    "word_4": word4, "word_6": word6})
    return out


def background_banks(rom: bytes, records: list[dict]) -> dict[int, dict]:
    """Each menu background's bank, with what the pairing rests on."""
    table = screen_table(rom, len(records))
    out: dict[int, dict] = {}
    for row in table:
        known = out.setdefault(row["picture"], {
            "bank": row["bank"], "screens": [],
            "basis": "the front end's screen table at ROM 0x78D014"})
        if known["bank"] != row["bank"]:
            raise ValueError(f"picture {row['picture']} is shown in banks "
                             f"{known['bank']} and {row['bank']}")
        known["screens"].append(row["screen"])
    for opening in _read_sites(rom)["openings"]:
        if opening["picture"] is None or opening["bank"] is None:
            continue                     # the front end's own: the table above
        known = out.setdefault(opening["picture"], {
            "bank": opening["bank"], "screens": [],
            "basis": "read from the code: the routine that opens a program state "
                     "decodes it and loads this bank (section 8dw)"})
        if known["bank"] != opening["bank"]:
            raise ValueError(f"picture {opening['picture']} is opened in banks "
                             f"{known['bank']} and {opening['bank']}")
        known.setdefault("openings", []).append(opening["site"])
    import read_state_changes as changes

    for picture, bank in changes.logo_table(rom):
        known = out.setdefault(picture, {
            "bank": bank, "screens": [],
            "basis": "read from the code: program state 0 shows it from its table of "
                     "logos, the picture at ROM 0x786C60 and its bank at 0x786C6C "
                     "(section 8dy)"})
        if known["bank"] != bank:
            raise ValueError(f"logo {picture} is shown in banks {known['bank']} and {bank}")
    for picture, bank in SEEN_AT_THE_BOOT.items():
        if picture not in out:
            out[picture] = {"bank": bank, "screens": [],
                            "basis": "seen at the boot: the bitmap is this picture "
                                     "and the palette RAM this bank (EXP-0025)"}
        elif out[picture]["bank"] != bank:
            raise ValueError(f"picture {picture} was seen in bank {bank} and is read "
                             f"in bank {out[picture]['bank']}")
        else:
            out[picture]["basis"] += "; seen at the boot under the same bank (EXP-0025)"
    for picture, bank in INFERRED.items():
        if picture not in out:
            out[picture] = {"bank": bank, "screens": [],
                            "basis": "INFERRED: its neighbours take the banks on "
                                     "either side, and this bank leaves it "
                                     "smoothest; not read and not seen"}
        else:
            out[picture]["basis"] += (
                "; section 8dt had inferred this bank" if out[picture]["bank"] == bank
                else f"; section 8dt had inferred bank {bank}, wrongly")
    return out


@functools.lru_cache(maxsize=2)
def _read_sites(rom: bytes) -> dict:
    """``read_picture_sites.read_sites``, once an image: several readers need it."""
    import read_picture_sites as sites

    return sites.read_sites(rom)


def palette(rom: bytes, at: int) -> list[tuple[int, int, int]]:
    """256 colours of BGR555 as RGB; refused when a halfword has bit 15 set."""
    if at < 0 or at + BANK_BYTES > len(rom):
        raise ValueError(f"no palette at 0x{at:X}")
    out = []
    for value in struct.unpack_from("<256H", rom, at):
        if value & 0x8000:
            raise ValueError(f"0x{value:04X} at 0x{at:X} is not a BGR555 colour")
        out.append(((value & 31) * 255 // 31, (value >> 5 & 31) * 255 // 31,
                    (value >> 10 & 31) * 255 // 31))
    return out


def smoothness(indices: bytes, width: int, height: int, colours: list) -> float | None:
    """How smooth a picture is through a palette: neighbours over strangers.

    The mean colour distance between touching pixels, over the mean
    distance between two pixels drawn at random. Under the right palette a
    drawn picture's neighbours are alike and the ratio is small; under a
    wrong one they are as far apart as strangers. None when the palette
    gives the picture one colour.
    """
    if width < 2 or height < 2 or len(indices) != width * height:
        raise ValueError(f"{len(indices)} indices are not a picture of {width} x {height}")

    def far(a: int, b: int) -> int:
        return sum(abs(colours[a][k] - colours[b][k]) for k in range(3))

    pairs: dict[tuple[int, int], int] = {}
    for y in range(height):
        row = indices[y * width:(y + 1) * width]
        for pair in zip(row, row[1:]):
            pairs[pair] = pairs.get(pair, 0) + 1
    for x in range(width):
        column = indices[x::width]
        for pair in zip(column, column[1:]):
            pairs[pair] = pairs.get(pair, 0) + 1
    counts: dict[int, int] = {}
    for value in indices:
        counts[value] = counts.get(value, 0) + 1
    total = len(indices)
    strangers = sum(n * m * far(a, b) for a, n in counts.items()
                    for b, m in counts.items()) / (total * total)
    if strangers <= 0:
        return None
    return (sum(n * far(a, b) for (a, b), n in pairs.items())
            / sum(pairs.values()) / strangers)


def loaded_banks(rom: bytes, records: list[dict]) -> list[int]:
    """The banks the game is known to load: the table's and the boot's."""
    return sorted({found["bank"] for found in background_banks(rom, records).values()
                   if not found["basis"].startswith("INFERRED")})


def smoothest_bank(rom: bytes, record: dict, banks: list[int]) -> int | None:
    """The loaded bank a small picture is clearly smoothest in, if there is one."""
    data = pixels(rom, record)
    if (len(set(data)) < SMOOTH_LEAST_INDICES or len(data) < SMOOTH_LEAST_PIXELS
            or record["width"] < 2 or record["height"] < 2):
        return None
    scores = {}
    for bank in banks:
        found = smoothness(data, record["width"], record["height"],
                           palette(rom, BANKS + bank * BANK_BYTES))
        if found is not None:
            scores[bank] = found
    usual = scores.get(PRESENTATION_BANK)
    if not scores:
        return None
    best = min(scores, key=lambda bank: (scores[bank], bank))
    if best == PRESENTATION_BANK or usual is None or scores[best] < SMOOTH_MARGIN * usual:
        return best
    return None


def smoothness_control(rom: bytes) -> dict:
    """The measure on the backgrounds whose bank is known: how often it is right."""
    records = read_records(rom, MENUS)
    known = {k: v for k, v in background_banks(rom, records).items()
             if not v["basis"].startswith("INFERRED")}
    banks = loaded_banks(rom, records)
    right = []
    for k, found in sorted(known.items()):
        record = records[k]
        data = pixels(rom, record)
        scores = {bank: smoothness(data, record["width"], record["height"],
                                   palette(rom, BANKS + bank * BANK_BYTES))
                  for bank in banks}
        scores = {bank: s for bank, s in scores.items() if s is not None}
        best = min(scores, key=lambda bank: (scores[bank], bank))
        if best == found["bank"]:
            right.append(k)
    return {"backgrounds_with_a_known_bank": len(known), "found_by_the_measure": len(right),
            "missed": sorted(set(known) - set(right))}


def unused_entries(rom: bytes, record: dict, bank: int) -> int:
    """How many of a picture's palette indices a bank leaves at the key colour.

    Entry 0 of every bank is the key. Thirteen of the sixteen banks hold
    the same colour at a few other entries: ones nothing drawn under that
    bank uses. None of the small pictures whose bank is sure uses one, so
    a small picture that does is not drawn under that bank (section 8dw).
    """
    if not 0 <= bank < BANK_COUNT:
        raise ValueError(f"bank {bank} of {BANK_COUNT}")
    if BANKS + (bank + 1) * BANK_BYTES > len(rom):
        raise ValueError(f"bank {bank} runs past the image")
    colours = struct.unpack_from("<256H", rom, BANKS + bank * BANK_BYTES)
    return sum(1 for value in set(pixels(rom, record)) - {0}
               if colours[value] == KEY_COLOUR)


def unused_entry_control(rom: bytes, records: list[dict], plan: dict[int, dict]) -> dict:
    """The rule above on every picture whose bank is sure, and on the readings."""
    small = [k for k, how in plan.items() if how["sure"] and how.get("bank") is not None
             and records[k]["storage"] == "rows"]
    full = [k for k, how in plan.items() if how["sure"] and how.get("bank") is not None
            and records[k]["storage"] == "lzss rows"]
    uses = lambda k: unused_entries(rom, records[k], plan[k]["bank"])
    return {"small_pictures_with_a_sure_bank": len(small),
            "of_them_using_an_unused_entry": [k for k in small if uses(k)],
            "backgrounds_with_a_sure_bank": len(full),
            "of_them_using_an_unused_entry_too": [k for k in full if uses(k)],
            "pictures_in_a_state_s_bank": {
                str(k): uses(k) for k, how in sorted(plan.items())
                if how["basis"].startswith("STATE")}}


def banks_from_the_code(rom: bytes, records: list[dict]) -> dict[int, dict]:
    """For each menu picture a site reaches: its screens and states, its banks, a verdict."""
    import read_picture_sites as sites

    sizes = [(r["width"], r["height"]) for r in records]
    found = _read_sites(rom)
    reached = sites.picture_screens(found["sites"], sizes)
    bank_of = {row["screen"]: row["bank"] for row in screen_table(rom, len(records))}
    palettes = {bank: struct.unpack_from("<256H", rom, BANKS + bank * BANK_BYTES)
                for bank in range(BANK_COUNT)}
    out = {}
    for picture, slot in reached.items():
        record = records[picture]
        if record["storage"] != "rows":
            continue
        used = set(pixels(rom, record)) - {0}
        out[picture] = {**slot, **sites.bank_verdict(
            slot["screens"], bank_of, used, palettes, tuple(slot["states"]),
            found["state_banks"])}
    return out


def colour_plan(rom: bytes, scene: int, records: list[dict]) -> dict[int, dict]:
    """For each picture: the palette it is shown through, and why."""
    desc = screens.descriptor(rom, scene)
    drawn = banks_from_the_code(rom, records) if scene == MENUS else {}
    backgrounds = background_banks(rom, records) if scene == MENUS else {}
    of_screen = ({row["screen"]: row["bank"] for row in screen_table(rom, len(records))}
                 if scene == MENUS else {})
    banks = loaded_banks(rom, records) if scene == MENUS else []
    # section 8eh: the variable each run adds to its base, read from the code
    if scene == MENUS:
        import read_run_variables
        run_read = read_run_variables.variable_of(rom)
    else:
        run_read = {}
    plan = {}
    for record in records:
        k = record["index"]
        if record["storage"] == "tiles":
            row = record["class"] & 0x0F
            plan[k] = {"palette_at": desc["palette"], "row": row, "transparent_zero": True,
                       "basis": "the scene's object palette, the row the record names "
                                "at +0x20 (held at run time, extract_screen_layout)",
                       "sure": True}
        elif scene == MENUS and k in backgrounds:
            found = backgrounds[k]
            plan[k] = {"palette_at": BANKS + found["bank"] * BANK_BYTES, "row": None,
                       "bank": found["bank"], "screens": found["screens"],
                       "transparent_zero": False, "basis": found["basis"],
                       "sure": not found["basis"].startswith("INFERRED")}
        elif scene == MENUS and k == RACE_BACKGROUND:
            plan[k] = {"palette_at": RACE_PALETTE, "row": None, "transparent_zero": False,
                       "basis": "PRESENTATION: decoded by the race's set-up, drawn in "
                                "the palette of the city raced; shown in the first one's",
                       "sure": False}
        elif scene == MENUS and drawn.get(k, {}).get("verdict") in (
                "one bank", "same colours in its banks"):
            found = drawn[k]
            bank = found["banks"][0]
            by_run = found["how"] == ["run"]
            who = " and ".join(
                part for part in (
                    f"screens {found['screens']}" if found["screens"] else "",
                    f"program states {found['states']}" if found["states"] else "") if part)
            where = (f"{who} load bank {bank}" if found["verdict"] == "one bank" else
                     f"{who} load banks {found['banks']}, which give its texels the "
                     "same colours")
            named = ("a table the site indexes names it" if "table" in found["how"]
                     else "a call site names it")
            seen = SEEN_ON_SCREEN.get(k) == bank
            if seen:
                where += "; seen on screen under the same bank (EXP-0027)"
            in_state = SEEN_IN_A_STATE.get(k)
            if in_state and in_state[0] in found["states"] and in_state[1] == bank:
                seen = True
                where += (f"; seen whole in state {in_state[0]} under the same bank, "
                          f"reached by {in_state[2]} ({in_state[3]})")
                if unused_entries(rom, record, bank):
                    # section 8dw read these as proof of another bank; the
                    # sighting says they are shown at the key colour
                    where += (f"; {unused_entries(rom, record, bank)} of its entries are "
                              "left at the key colour by that bank, and show so")
            # a state's bank is the one it opens under, not proof of the one
            # it draws under: sure only when the picture was also seen
            by_state = bool(found.get("by_states")) and not seen
            # a run is a reading of the directory; a picture of one, seen whole
            # on a screen the run gives it and under one of its banks, is read
            # and seen (EXP-0028)
            on = SEEN_ON_A_SCREEN.get(k)
            run_seen = (by_run and on in found["screens"]
                        and of_screen.get(on) in found["banks"])
            read_run = by_run and k in run_read
            if read_run:
                where += f"; the run's variable read: {run_read[k]} (section 8eh)"
            if run_seen:
                where += f"; found whole on screen {on} under its bank (EXP-0028)"
            if by_state and unused_entries(rom, record, bank):
                where += (f"; but it uses {unused_entries(rom, record, bank)} entries "
                          "that bank leaves unused: not the bank it is drawn under")
            plan[k] = {"palette_at": BANKS + bank * BANK_BYTES, "row": None, "bank": bank,
                       "screens": found["screens"], "states": found["states"],
                       "transparent_zero": True,
                       "basis": ("read from the code and seen: in the run a call "
                                 "site draws from an earlier picture; " if run_seen else
                                 "read from the code: in the run a call site draws "
                                 "from an earlier picture, by a variable read; "
                                 if read_run else
                                 "RUN: in the run a call site draws from an earlier "
                                 "picture; " if by_run else
                                 "STATE: drawn only from a program state's routines, "
                                 "shown in the bank that state opens under; "
                                 if by_state else
                                 f"read from the code: {named}; ") + where,
                       "sure": (not by_run or run_seen or read_run) and not by_state}
        elif scene == MENUS and k in LOGO_LINES:
            import read_state_changes as changes

            shown, bank = changes.logo_table(rom)[0]
            plan[k] = {"palette_at": BANKS + bank * BANK_BYTES, "row": None, "bank": bank,
                       "states": [0], "transparent_zero": True,
                       "basis": f"read from the code: Logos_Run draws it in {LOGO_LINES[k]} "
                                f"over the first logo, picture {shown}, in that stage's bank; "
                                "seen on screen in that language, and in no other "
                                "(section 8fe)",
                       "sure": True}
        elif scene == MENUS and k in SEEN_ON_SCREEN:
            bank = SEEN_ON_SCREEN[k]
            plan[k] = {"palette_at": BANKS + bank * BANK_BYTES, "row": None, "bank": bank,
                       "transparent_zero": True,
                       "basis": "seen on screen: found in the bitmap, texel for texel, "
                                "while the palette RAM is this bank (EXP-0027)",
                       "sure": True}
        elif scene == MENUS and k in SEEN_IN_A_STATE:
            state, bank, how, experiment = SEEN_IN_A_STATE[k]
            plan[k] = {"palette_at": BANKS + bank * BANK_BYTES, "row": None, "bank": bank,
                       "states": [state], "transparent_zero": True,
                       "basis": f"seen in a state: found whole in the bitmap of state "
                                f"{state}, reached by {how}, while the palette RAM was "
                                f"this bank ({experiment}); {NOT_GIVEN_A_STATE[k]}",
                       "sure": True}
        elif scene == MENUS and k in SEEN_ON_A_SCREEN:
            on = SEEN_ON_A_SCREEN[k]
            bank = of_screen[on]
            plan[k] = {"palette_at": BANKS + bank * BANK_BYTES, "row": None, "bank": bank,
                       "screens": [on], "transparent_zero": True,
                       "basis": f"seen on screen: found whole in the bitmap of screen {on}, "
                                "entered by a poke, while the palette RAM held this "
                                "bank's colours at its indices (EXP-0028); no site found "
                                "names it",
                       "sure": True}
        elif scene == MENUS and k in CUT_FROM_A_BACKGROUND:
            ground, x, y = CUT_FROM_A_BACKGROUND[k]
            equal, inked = cut_share(rom, records, k, ground, x, y)
            shows = [row for row in screen_table(rom, len(records))
                     if row["picture"] == ground]
            bank = shows[0]["bank"]
            plan[k] = {"palette_at": BANKS + bank * BANK_BYTES, "row": None, "bank": bank,
                       "screens": [row["screen"] for row in shows], "transparent_zero": True,
                       "basis": f"read from its background: {equal:,} of its {inked:,} "
                                f"texels equal background {ground}'s at ({x}, {y}), index "
                                f"for index, and screen {shows[0]['screen']} shows that "
                                f"background under bank {bank}; no site names it, and "
                                "EXP-0028's partial sighting was the background (section "
                                "8eo)",
                       "sure": True}
        elif scene == MENUS and k in ALMOST_ALIKE:
            bank, banks, differ = ALMOST_ALIKE[k]
            plan[k] = {"palette_at": BANKS + bank * BANK_BYTES, "row": None, "bank": bank,
                       "screens": drawn.get(k, {}).get("screens"), "transparent_zero": True,
                       "basis": f"PRESENTATION by design: its screens load banks "
                                f"{list(banks)}, which colour all of it alike but {differ} "
                                "texel; shown in the bank most of them agree with "
                                "(section 8eo)",
                       "sure": False}
        elif scene == MENUS and k in SEEN_IN_PART:
            on, texels = SEEN_IN_PART[k]
            bank = of_screen[on]
            plan[k] = {"palette_at": BANKS + bank * BANK_BYTES, "row": None, "bank": bank,
                       "transparent_zero": True,
                       "basis": f"INFERRED: {texels:,} of its texels were in the bitmap of "
                                f"screen {on} (EXP-0028) -- a variant of the panel that "
                                "screen shows, not seen whole; shown in that screen's bank",
                       "sure": False}
        elif scene == MENUS:
            smooth = smoothest_bank(rom, record, banks) if record["storage"] == "rows" else None
            bank = PRESENTATION_BANK if smooth is None else smooth
            plan[k] = {"palette_at": BANKS + bank * BANK_BYTES, "row": None, "bank": bank,
                       "transparent_zero": True,
                       "basis": "PRESENTATION: an 8-bit picture takes the palette of "
                                "the screen it is drawn on; shown in "
                                + ("the bank most screens load" if smooth is None else
                                   "the loaded bank that leaves it clearly smoothest")
                                + (UNNAMED_AND_UNSEEN if record["storage"] == "rows"
                                   and k not in drawn else ""),
                       "sure": False}
        else:
            plan[k] = {"palette_at": desc["palette"], "row": None, "transparent_zero": True,
                       "basis": "PRESENTATION: an 8-bit picture of the race's screens, "
                                "shown in the first 256 colours of the scene's block; "
                                "nothing in the cartridge names it and a race does not "
                                "show it (section 8ef, EXP-0032)",
                       "sure": False}
    return plan


def rgba(indices: bytes, colours: list, row: int | None, transparent_zero: bool) -> bytes:
    """Palette indices as RGBA, through a whole palette or one row of sixteen."""
    out = bytearray()
    for value in indices:
        if row is not None:
            if value > 15:
                raise ValueError(f"index {value} in a sixteen-colour picture")
            r, g, b = colours[row * 16 + value]
        else:
            r, g, b = colours[value]
        out += bytes((r, g, b, 0 if transparent_zero and not value else 255))
    return bytes(out)


def static_report(rom: bytes) -> dict:
    out = {"rom_sha256": hashlib.sha256(rom).hexdigest(), "scenes": {}}
    for scene in (MENUS, RACE):
        records = read_records(rom, scene)
        plan = colour_plan(rom, scene, records)
        by_storage: dict[str, int] = {}
        for record in records:
            by_storage[record["storage"]] = by_storage.get(record["storage"], 0) + 1
        out["scenes"][FOLDER[scene]] = {
            "pictures": len(records), "by_storage": by_storage,
            "colours_sure": sum(1 for p in plan.values() if p["sure"]),
            "colours_by_a_run": sum(1 for p in plan.values()
                                    if p["basis"].startswith("RUN")),
            "colours_by_a_state": sum(1 for p in plan.values()
                                      if p["basis"].startswith("STATE")),
            "colours_a_presentation": sum(1 for p in plan.values()
                                          if p["basis"].startswith(("PRESENTATION",
                                                                    "INFERRED")))}
    menus = read_records(rom, MENUS)
    out["unused_entry_control"] = unused_entry_control(
        rom, menus, colour_plan(rom, MENUS, menus))
    out["backgrounds"] = {str(k): {"bank": v["bank"], "screens": v["screens"],
                                   "basis": v["basis"]}
                          for k, v in sorted(background_banks(rom, menus).items())}
    out["screen_table"] = screen_table(rom, len(menus))
    out["smoothness_control"] = smoothness_control(rom)
    out["key_colour_is_entry_0_of_every_bank"] = all(
        struct.unpack_from("<H", rom, BANKS + bank * BANK_BYTES)[0] == KEY_COLOUR
        for bank in range(BANK_COUNT))
    return out


def export(rom: bytes, out_dir: Path) -> dict:
    """Every picture of both directories, in colour and as indices, with a manifest."""
    from gba3dkit.png import write_rgba_png

    manifest = {"rom_sha256": hashlib.sha256(rom).hexdigest(),
                "what": "the pictures of the two screen directories, one file each",
                "indices": "the stored palette indices as grey: lossless, no claim "
                           "about colour",
                "scenes": {}}
    import read_picture_sites as sites

    maps = sites.track_maps(rom)
    for scene in (MENUS, RACE):
        records = read_records(rom, scene)
        plan = colour_plan(rom, scene, records)
        folder = out_dir / FOLDER[scene]
        (folder / "indices").mkdir(parents=True, exist_ok=True)
        rows = []
        for record in records:
            k = record["index"]
            width, height = record["width"], record["height"]
            data = pixels(rom, record)
            how = plan[k]
            name = f"picture{k:03d}_{width}x{height}.png"
            write_rgba_png(str(folder / name), width, height,
                           rgba(data, palette(rom, how["palette_at"]), how["row"],
                                how["transparent_zero"]))
            write_rgba_png(str(folder / "indices" / name), width, height,
                           b"".join(bytes((v, v, v, 255)) for v in data))
            rows.append({
                "index": k, "file": name, "size": [width, height],
                "storage": record["storage"], "storage_byte_hex": f"0x{record['flag']:02X}",
                "rom_offset_hex": f"0x{record['data_at']:07X}",
                "class_byte": record["class"],
                "distinct_indices": len(set(data)),
                "sha256_of_the_indices": hashlib.sha256(data).hexdigest(),
                "palette_rom_offset_hex": f"0x{how['palette_at']:07X}",
                "palette_row": how["row"], "bank": how.get("bank"),
                "screens": how.get("screens"), "states": how.get("states"),
                # the track table's +0x08 names it: the circuit's map (section 8dw)
                "map_of_tracks": maps.get(k) if scene == MENUS else None,
                "colours_sure": how["sure"], "colours_basis": how["basis"]})
        manifest["scenes"][FOLDER[scene]] = {
            "scene": scene, "pictures": len(rows),
            "colours_sure": sum(1 for r in rows if r["colours_sure"]),
            "rows": rows}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "screen_pictures_manifest.json").write_text(
        json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n")
    return manifest


# --- The running game (EXP-0025, EXP-0027) -----------------------------------

def longest_run(indices: bytes, width: int, height: int) -> tuple[int, int, int] | None:
    """The longest run of non-zero texels in a picture: (row, column, length)."""
    if width < 1 or height < 1 or len(indices) != width * height:
        raise ValueError(f"{len(indices)} indices are not a picture of {width} x {height}")
    best = None
    for y in range(height):
        x = 0
        while x < width:
            if not indices[y * width + x]:
                x += 1
                continue
            end = x
            while end < width and indices[y * width + end]:
                end += 1
            if best is None or end - x > best[2]:
                best = (y, x, end - x)
            x = end
    return best


def find_picture(bitmap: bytes, screen: tuple[int, int], indices: bytes,
                 width: int, height: int) -> tuple[int, int] | None:
    """Where a picture lies in a bitmap, every non-zero texel equal; None if nowhere.

    Index 0 is the key and matches anything. The search goes by the
    picture's longest run of texels and checks the rest only where that run
    is found.
    """
    across, down = screen
    if len(bitmap) != across * down:
        raise ValueError(f"{len(bitmap)} bytes are not a bitmap of {across} x {down}")
    run = longest_run(indices, width, height)
    if run is None or width > across or height > down:
        return None
    row, column, length = run
    pattern = indices[row * width + column:row * width + column + length]
    for y in range(row, down - (height - row) + 1):
        line = bitmap[y * across:(y + 1) * across]
        at = line.find(pattern)
        while at >= 0:
            x0, y0 = at - column, y - row
            if 0 <= x0 and x0 + width <= across and all(
                    not want or want == got
                    for yy in range(height)
                    for want, got in zip(
                        indices[yy * width:(yy + 1) * width],
                        bitmap[(y0 + yy) * across + x0:(y0 + yy) * across + x0 + width])):
                return x0, y0
            at = line.find(pattern, at + 1)
    return None


def searchable(rom: bytes, records: list[dict]) -> dict[int, tuple]:
    """The small pictures with texels enough to be looked for: index -> (indices, w, h)."""
    out = {}
    for record in records:
        if record["storage"] != "rows":
            continue
        data = pixels(rom, record)
        inked = [v for v in data if v]
        run = longest_run(data, record["width"], record["height"])
        if (len(inked) >= MATCH_LEAST_TEXELS and len(set(inked)) >= MATCH_LEAST_INDICES
                and run is not None and run[2] >= MATCH_LEAST_RUN):
            out[record["index"]] = (data, record["width"], record["height"])
    return out


def walk(rom: bytes, work: Path, frames: int = WALK_FRAMES) -> dict:
    """EXP-0027: wander the menus and look for each small picture on screen."""
    import nfs_runtime as rt

    records = read_records(rom, MENUS)
    wanted = searchable(rom, records)
    banks = {b: rom[BANKS + b * BANK_BYTES:BANKS + (b + 1) * BANK_BYTES]
             for b in range(BANK_COUNT)}
    plan = colour_plan(rom, MENUS, records)
    image = work / "bnfe_walk.gba"
    image.write_bytes(rom)
    seen: dict[tuple[int, int], int] = {}
    by_bank: dict[int, int] = {}
    last = None
    try:
        core, _digest = rt.open_core(image, ROM_SHA256)
        for n in range(0, frames, WALK_STEP):
            rt.run_frames(core, WALK_STEP)
            if n % WALK_PRESS_EVERY == WALK_PRESS_EVERY - WALK_STEP:
                rt.tap(core, WALK_KEYS[(n // WALK_PRESS_EVERY) % len(WALK_KEYS)])
            control = struct.unpack("<H", core.read(0x04000000, 2))[0]
            if control & 7 != 4:
                continue
            ram = core.read(0x05000000, BANK_BYTES)
            bank = next((b for b, data in banks.items() if data == ram), None)
            if bank is None:
                continue
            page = 0x0600A000 if control & 0x10 else 0x06000000
            bitmap = bytes(core.read(page, SCREEN[0] * SCREEN[1]))
            if (bank, bitmap) == last:
                continue
            last = (bank, bitmap)
            by_bank[bank] = by_bank.get(bank, 0) + 1
            for picture, (data, width, height) in wanted.items():
                if find_picture(bitmap, SCREEN, data, width, height) is not None:
                    seen[(picture, bank)] = seen.get((picture, bank), 0) + 1
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
    finally:
        for left in work.glob("bnfe_walk.*"):
            left.unlink(missing_ok=True)
    rows = []
    for (picture, bank), count in sorted(seen.items()):
        how = plan[picture]
        rows.append({"picture": picture, "bank": bank, "bitmaps": count,
                     "plan_s_bank": how.get("bank"), "plan_s_basis": how["basis"],
                     "among_the_banks_the_code_gives": (
                         None if "screens" not in how else
                         bank in {row["bank"] for row in screen_table(rom, len(records))
                                  if row["screen"] in how["screens"]})})
    return {"what_was_written": "nothing: a boot and a fixed list of presses",
            "frames": frames, "pictures_looked_for": len(wanted),
            "distinct_bitmaps_by_bank": by_bank, "seen": rows}



def pairs_seen(frames: list[dict]) -> list[dict]:
    """The (picture, bank) pairs a walk shows, each with how well it was seen.

    A frame counts for a pair when all 256 entries of the palette RAM are
    the bank's; the share is the part of the sampled bitmap that is the
    picture's own bytes -- less than one where the game draws over it.
    """
    out: dict[tuple[int, int], dict] = {}
    for frame in frames:
        if frame["picture"] is None or frame["bank"] is None:
            continue
        key = (frame["picture"], frame["bank"])
        slot = out.setdefault(key, {"picture": key[0], "bank": key[1],
                                    "first_frame": frame["frame"], "frames": 0,
                                    "best_share": 0.0})
        slot["frames"] += 1
        slot["best_share"] = max(slot["best_share"], frame["share"])
    return sorted(out.values(), key=lambda row: row["first_frame"])


def boot(rom: bytes, work: Path, frames: int = BOOT_FRAMES) -> dict:
    """EXP-0025: boot, press on, and match every frame to a background and a bank."""
    import nfs_runtime as rt

    records = read_records(rom, MENUS)
    full = {r["index"]: pixels(rom, r) for r in records if r["storage"] == "lzss rows"}
    banks = {b: rom[BANKS + b * BANK_BYTES:BANKS + (b + 1) * BANK_BYTES]
             for b in range(BANK_COUNT)}
    image = work / "bnfe_screens.gba"
    image.write_bytes(rom)
    seen = []
    try:
        core, _digest = rt.open_core(image, ROM_SHA256)
        for n in range(0, frames, BOOT_STEP):
            rt.run_frames(core, BOOT_STEP)
            if n % BOOT_PRESS_EVERY == BOOT_PRESS_EVERY - BOOT_STEP:
                rt.tap(core, "START" if (n // BOOT_PRESS_EVERY) % 2 else "A")
            control = struct.unpack("<H", core.read(0x04000000, 2))[0]
            if control & 7 != 4:
                continue
            page = 0x0600A000 if control & 0x10 else 0x06000000
            bitmap = core.read(page, SCREEN[0] * SCREEN[1])[::BOOT_SAMPLE]
            ram = core.read(0x05000000, BANK_BYTES)
            share, picture = max(
                (sum(1 for a, b in zip(bitmap, data[::BOOT_SAMPLE]) if a == b)
                 / len(bitmap), k) for k, data in full.items())
            bank = next((b for b, data in banks.items() if data == ram), None)
            seen.append({"frame": n + BOOT_STEP,
                         "picture": picture if share > 0.5 else None,
                         "share": round(share, 4), "bank": bank})
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
    finally:
        for left in work.glob("bnfe_screens.*"):
            left.unlink(missing_ok=True)
    pairs = pairs_seen(seen)
    known = background_banks(rom, records)
    for row in pairs:
        row["agrees_with_the_plan"] = (row["picture"] in known
                                       and known[row["picture"]]["bank"] == row["bank"])
    return {"what_was_written": "nothing: a boot with presses of A and START",
            "frames": frames, "frames_in_mode_4": len(seen), "pairs": pairs}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--static", action="store_true",
                        help="read the cartridge only and print the summary")
    parser.add_argument("--export", type=Path, help="write menus/ and race/ under here")
    parser.add_argument("--boot", action="store_true",
                        help="EXP-0025: the pairs of background and bank the boot shows")
    parser.add_argument("--walk", action="store_true",
                        help="EXP-0027: look for the small pictures on the menus' screens")
    parser.add_argument("--work-dir")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    report = static_report(rom)
    for name, scene in report["scenes"].items():
        print(f"{name}: {scene['pictures']} pictures, {scene['by_storage']}; colours sure "
              f"for {scene['colours_sure']}, by a run for {scene['colours_by_a_run']}, "
              f"by a state for {scene['colours_by_a_state']}, "
              f"a presentation for {scene['colours_a_presentation']}")
    print("backgrounds -> bank:", ", ".join(
        f"{k}:{v['bank']}" for k, v in report["backgrounds"].items()))
    unused = report["unused_entry_control"]
    print(f"of {unused['small_pictures_with_a_sure_bank']} small pictures with a sure bank, "
          f"{len(unused['of_them_using_an_unused_entry'])} use an entry their bank leaves "
          f"unused; of those in a state's bank: {unused['pictures_in_a_state_s_bank']}")
    control = report["smoothness_control"]
    print(f"the smoothness measure finds the bank of {control['found_by_the_measure']} of "
          f"{control['backgrounds_with_a_known_bank']} backgrounds; misses {control['missed']}")
    if args.export:
        manifest = export(rom, args.export)
        print("wrote", sum(s["pictures"] for s in manifest["scenes"].values()),
              "pictures twice, and", args.export / "screen_pictures_manifest.json")
    if args.boot:
        if not args.work_dir:
            raise SystemExit("--boot needs --work-dir, outside the project tree")
        work = Path(args.work_dir).resolve()
        if PROJECT_ROOT in work.parents or work == PROJECT_ROOT:
            raise SystemExit("the work directory holds ROM copies: keep it outside the project")
        work.mkdir(parents=True, exist_ok=True)
        found = boot(rom, work)
        report["exp_0025"] = found
        for row in found["pairs"]:
            print(f"seen: picture {row['picture']} in bank {row['bank']}, "
                  f"{row['frames']} samples from frame {row['first_frame']}, best share "
                  f"{row['best_share']:.2f}, plan agrees: {row['agrees_with_the_plan']}")
    if args.walk:
        if not args.work_dir:
            raise SystemExit("--walk needs --work-dir, outside the project tree")
        work = Path(args.work_dir).resolve()
        if PROJECT_ROOT in work.parents or work == PROJECT_ROOT:
            raise SystemExit("the work directory holds ROM copies: keep it outside the project")
        work.mkdir(parents=True, exist_ok=True)
        found = walk(rom, work)
        report["exp_0027"] = found
        print(f"walk: {found['pictures_looked_for']} pictures looked for in bitmaps under "
              f"banks {found['distinct_bitmaps_by_bank']}")
        for row in found["seen"]:
            print(f"seen: picture {row['picture']} under bank {row['bank']} in "
                  f"{row['bitmaps']} bitmaps; the plan gives bank {row['plan_s_bank']}")
    if args.output:
        target = args.output
        if args.walk:
            target.mkdir(parents=True, exist_ok=True)
            target = target / "pictures_on_screen.json"
        elif args.boot:
            target.mkdir(parents=True, exist_ok=True)
            target = target / "screen_backgrounds.json"
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8",
                          newline="\n")
        print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
