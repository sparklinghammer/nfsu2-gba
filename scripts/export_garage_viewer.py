r"""Write the files the wiki's garage viewer reads: the garage, the 18 cars and all their looks.

The viewer (``wiki/garage3d.js``) is a page opened from the disk: it cannot fetch, so its data are scripts, loaded by
a ``<script src>`` each. They hold the game's own pictures and models, so they are written in an ignored folder and
never published.

Usage, from the project root (``$gbaPython``):

    $gbaPython -I scripts/export_garage_viewer.py --rom $gbaRom [--output assets/native/garage_viewer]

A file
------
``common.js`` and ``car00.js`` to ``car17.js`` are one call each, on one line:

    Garage3D.receive("car06", {...});

The object is JSON. Its numbers and texts are in clear; its binary data are one block, ``data``: zlib (RFC 1950, what
``DecompressionStream("deflate")`` reads), then base64. ``bytes`` is the block's size once inflated, ``format`` this
description's number (``FORMAT``). The rest of the object points into the block, and all pointers count bytes:

- an array is ``{"at", "count", "type"}``: ``type`` is ``u8``, ``i8``, ``u16`` or ``i16``, little endian, ``count`` a
  number of values. ``at`` is a multiple of 4, so a typed array can be made on the block itself;
- a picture is ``[at, width, height, key]``: a byte a texel, rows from the top; ``key`` is the value not pasted;
- a model is ``{"points", "places", "sizes", "corners"}``, four arrays: x, y, z a point (y down, z to the nose); u, v a
  place, 32,768 for the picture's whole width or height; each polygon's count of corners, 3 or 4; then each corner's
  point and place, polygon after polygon. The polygons are in the order they are drawn: there is no depth buffer. One is
  drawn when, on the page and with its first three corners, (x2 - x0) * (y1 - y0) >= (x1 - x0) * (y2 - y0).

A text is ``{"en", "fr"}``, from the cartridge's own tables. Colours are BGR555 (red in the low five bits), but
``swatches``, which are ``#RRGGBB``.

common.js
---------
- ``scene``: the room's numbers (``SCENE`` below says what they are): floor, car's place, camera, window.
- ``palette`` (256 colours, the room's and the car's), ``paints`` (48 records of 16; colours 1 to 15 are entries 0xD1 to
  0xDF, and colour 12 is the tint of that number), ``neons`` (6 records of 5, entries 0x9B to 0x9F).
- ``glass``: the tint's rule. ``factor(a) = clamp(abs(sine(a) >> shift), least, most)``, the sine a truncated 16384th
  and a turn 0x4000; a channel is ``((c << 3) * factor) >> 8``. Entry 0xC0 takes the garage's angle (less the view's
  heading), entry 0xD0 that angle plus 0x1000.
- ``floor``: ``lit`` and ``dark``, the floor's two pictures.
- ``room``: the room's sectors in the order they are drawn, each the corners of its floor in turn: x, z, then u and v,
  16,384 for the floor's picture's whole width or height.
- ``cars``: the cars in the order of their numbers: ``name``, ``nfs``, ``livery``, ``price``, ``paint`` (a new
  profile's), ``wins`` (the career events that open it) or ``miles`` (the distance that must be passed), ``takes`` (the
  kinds the garage lets it change) and ``shows`` (those it wears if a save has them, though the garage refuses them).
- ``list``: the cars' numbers in the garage's order.
- ``kinds``: the eleven kinds of look, in the garage's order: ``id``, ``field`` (the place in the profile), ``menu``
  (``top``, ``aerodynamics`` or ``accessories``), ``name``, ``labels`` (a list a language, from level 0), ``wins`` (what
  opens each level), ``heading`` (the view's when the row is opened), ``swatches`` for a kind that is a colour (for the
  neons, of the levels from 1).
- ``pictures``: by number, those several cars wear: vinyls, scoops, neons, rims. ``rims``: the number of each level's.
- ``paste``: how the parts are pasted, in order. ``when`` is ``always``; ``outside``, on a texel neither 0 nor from
  ``low`` to ``high``; or ``inside``, on one from ``low`` to ``high``. ``add`` is added to the value. ``after_bases``
  parts wait for the bases. ``bases``: over the whole atlas, a value below 16 gains the first, one below 32 the second.
  ``rim``: only the rows and columns ``first`` to ``last`` are pasted, on anything, ``add`` added.
- ``spoilers``: 19 models, level 1 first; they wear their car's atlas.
- ``interface``: ``frame_top`` and ``frame_bottom``, the page's rows 0 to 21 and 141 to 159; ``icons``, by name, 0 not
  drawn; ``fonts``, ``large`` and ``small``: ``cells`` (``width`` x ``height`` texels a glyph, 0 not drawn), ``widths``,
  ``drops`` (rows to go down) and ``spacing``; ``glyphs``, the glyph of each cp1252 letter (255: none; glyph 0 is a
  space); ``colours``, what a text adds to its texels. In a hint, ``|`` is the button B and ``{`` the button A.
- ``texts``: the other texts of the screen, by their keys.

carNN.js
--------
``car``, ``atlas`` (a picture, 256 x 200), ``model``, ``wheels`` (the rim's two places), ``spoiler`` (x, y, z of the
spoiler from the car's place), ``livery`` and ``parts``: by kind, then by level from 1, the pastes ``[x, y, picture]``.
``pictures`` are the car's own; one not there is in ``common.js``. The neon's levels share one list: it is at level 1.

To make an atlas: copy the car's; paste the livery; paste the parts chosen by ``paste``; apply the bases; paste the
neon; paste the rim. A texel's address is ``(y + row) * 256 + x + column``: a paste past the right edge goes on in the
next row, and one past the last row is dropped.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import math
import re
import struct
import sys
import zlib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))         # python -I leaves it out

import build_car_texture as texture  # noqa: E402
import extract_assets as assets  # noqa: E402
import game_models  # noqa: E402
import game_text  # noqa: E402
import garage_text_model as garage  # noqa: E402
import menu_page_model as menus  # noqa: E402
import save_model  # noqa: E402
import sector_pixels_model as sectors  # noqa: E402

OUTPUT = PROJECT_ROOT / "assets" / "native" / "garage_viewer"
ROM_SHA256 = assets.ROM_SHA256
FORMAT = 2
CARS = assets.CAR_COUNT
KINDS = ("front_bumper", "rear_bumper", "side_skirt", "spoiler", "rim", "vinyl", "paint", "tint", "hood_scoop",
         "roof_scoop", "neon")                            # in the order of the profile's levels
KIT = ("front_bumper", "rear_bumper", "side_skirt")
LIVERY_SHOWS = ["spoiler", "rim", "paint", "tint"]        # what a save's look still changes on the livery cars
MENUS = ("top", "aerodynamics", "accessories")            # sGarageMenus
LANGUAGES = {"en": "english", "fr": "french"}
TYPES = {"u8": "B", "i8": "b", "u16": "H", "i16": "h"}
MOST_CORNERS_BYTE = 256                                   # a corner's point and place are bytes
LINE = re.compile(r'Garage3D\.receive\("(\w+)", (\{.*\})\);\n')

CAR_MODELS, CAR_MODEL_BYTES = 0x7848A0, 76                # sCarModels: its atlas, meshes and spoiler's place
CAR_ATLAS_AT, CAR_MESHES_AT, SPOILER_Z_AT = 8, 12, 0x30
SPOILER_MODEL, SPOILERS = 43, 19                          # level n is model 43 + n, from 1
GARAGE_PALETTE, FLOOR = 0x38AB44, 0x37A93C                # sMenuColours; the garage's pictures
ROOM_NODES, ROOM_POINTS, ROOM, FLOOR_TEXTURE = 0x6DEDF4, 0x6DEE84, 2, 3    # sMenuWorldNodes; the sector of the car
FLOOR_LIT, FLOOR_DARK, FLOOR_WIDTH, FLOOR_HEIGHT = 0x208, 0x8208, 128, 256
PAINTS, PAINT_COLOURS, NEONS = 48, 16, 6
PAINT_SWATCH, TINT_SWATCH, NEON_SWATCH = 4, 12, 2         # the colour of a record that shows it best
FRAME_PICTURE, FRAME_TOP, FRAME_BOTTOM = 65, (0, 22), (141, 160)
ICONS = {"car": 32, "fitted": 67, "not_fitted": 68, "locked": 70, "left": 196, "right": 197, "left_dark": 198,
         "right_dark": 199}
TEXTS = ("TEXT_GARAGE", "TEXT_VISUAL", "TEXT_AERODYNAMICS", "TEXT_ACCESSORIES", "TEXT_UNMODIFIED", "TEXT_NFS",
         "TEXT_UPGRADE_INSTALLED", "TEXT_PART_IS_LOCKED", "TEXT_CAR_IS_LOCKED", "TEXT_YOU_OWN_THIS_CAR", "TEXT_BACK",
         "TEXT_SELECT", "TEXT_UPGRADED", "TEXT_PURCHASE", "TEXT_PTS")

# The room, in the models' units (80 a metre), y down, z to the car's nose. Turns are 0x4000 long. Read in the sources
# and measured on mGBA. The camera is level and turns around the car's place plus ``pivot_ahead`` in z; its height above
# the floor is ``height``; the horizon is on the page's row ``horizon``, less (height - rest height) * 2/3: a shift of
# the picture, not a pitch. A point of depth D shows at X * focal / (D + 1) from the centre. The floor's texel is
# (|x| / texel, (z + half) / texel). In ``window``, x is where the floor ends and ``car_right`` where the car does: the
# floor's texels are two pixels wide, and its last pair passes the window by one.
SCENE = {
    "units_a_metre": 80, "turn": 0x4000,
    "page": [240, 160], "window": [0, 24, 240, 141], "car_right": 239, "ground_from": 22, "ground_index": 1,
    "floor": {"half": 384, "texel": 3, "pixels_across": 2},
    "car": [-1, 0, -49],
    "camera": {"pivot_ahead": 32, "distance": 272, "distances": [160, 384], "distance_step": 16,
               "height": 65, "heights": [41, 185], "height_step": 8, "horizon": 58, "horizon_shift": [2, 3],
               "centre": 120, "focal": 150, "focal_opening": 16, "focal_new_car": 70, "focal_step": 20, "near": 64,
               "turn_by_itself": 0x80, "turn_by_hand": 0x100, "wait": 128, "wait_level": 512,
               "refreshes_a_step": 4, "ease_shift": 3},
    "spoiler_first_past": 0x1000,       # shortest turn from the car's back: past it, the spoiler is drawn first
    "paint_fade_steps": 8,
}


# --- The files -----------------------------------------------------------------------

class Block:
    """The binary data of a file, and the pointers into it."""

    def __init__(self) -> None:
        self.data = bytearray()

    def put(self, raw: bytes) -> int:
        self.data += bytes(-len(self.data) % 4)
        self.data += raw
        return len(self.data) - len(raw)

    def array(self, values, kind: str) -> dict:
        values = list(values)
        try:
            raw = struct.pack(f"<{len(values)}{TYPES[kind]}", *values)
        except struct.error as error:
            raise ValueError(f"a value does not fit {kind}: {error}") from error
        return {"at": self.put(raw), "count": len(values), "type": kind}

    def picture(self, texels: bytes, width: int, height: int, key: int = 0) -> list[int]:
        if width < 1 or height < 1 or len(texels) != width * height:
            raise ValueError(f"a picture of {width} x {height} with {len(texels)} texels")
        return [self.put(bytes(texels)), width, height, key]

    def model(self, model: game_models.Model) -> dict:
        if max(len(model.points), len(model.places)) > MOST_CORNERS_BYTE:
            raise ValueError("a model of more than 256 points or places")
        for polygon in model.polygons:
            if len(polygon) not in (3, 4):
                raise ValueError(f"a polygon of {len(polygon)} corners")
            if any(not 0 <= point < len(model.points) or not 0 <= place < len(model.places)
                   for point, place in polygon):
                raise ValueError("a corner is out of the model")
        return {"points": self.array((v for point in model.points for v in point), "i16"),
                "places": self.array((v for place in model.places for v in place), "u16"),
                "sizes": self.array(map(len, model.polygons), "u8"),
                "corners": self.array((v for polygon in model.polygons for corner in polygon for v in corner), "u8")}


def write_file(name: str, record: dict, block: Block) -> str:
    """A file's text: the call that gives the page its record."""
    whole = {"format": FORMAT, **record, "bytes": len(block.data),
             "data": base64.b64encode(zlib.compress(bytes(block.data), 9)).decode("ascii")}
    return f'Garage3D.receive("{name}", {json.dumps(whole, separators=(",", ":"))});\n'


def read_file(text: str) -> tuple[str, dict, bytes]:
    """A file's name, record and inflated block; anything else than a whole file is refused."""
    match = LINE.fullmatch(text)
    if not match:
        raise ValueError("not a call of Garage3D.receive")
    record = json.loads(match[2])
    if record.get("format") != FORMAT:
        raise ValueError(f"format {record.get('format')}, not {FORMAT}")
    try:
        block = zlib.decompress(base64.b64decode(record["data"], validate=True))
    except (KeyError, binascii.Error, zlib.error) as error:
        raise ValueError(f"{match[1]}: its data do not unpack") from error
    if len(block) != record.get("bytes"):
        raise ValueError(f"{match[1]}: {len(block)} bytes, not {record.get('bytes')}")
    return match[1], record, block


# --- What the cartridge says ---------------------------------------------------------

def rgb(colour: int) -> str:
    return "#%02X%02X%02X" % texture.bgr555_rgba(colour)[:3]


def check_glass(rom: bytes) -> None:
    """The page works its sines out: they must be the cartridge's."""
    for at, value in enumerate(texture.sine_table(rom)):
        if math.trunc(texture.SINE_ONE * math.sin(math.pi * at / 0x2000)) != value:
            raise ValueError(f"the sine of {at} is not the page's")


def check_reciprocals(rom: bytes) -> None:
    """The page works out the renderer's table of divisions too."""
    at, count = sectors.RECIPROCALS - garage.ROM, sectors.RECIPROCAL_LAST + 1
    if struct.unpack_from(f"<{count}i", rom, at) != tuple((1 << 24) // (value + 1) for value in range(count)):
        raise ValueError("the renderer's table of divisions is not the page's")


def room_of(tables: sectors.Tables) -> list[list[list[int]]]:
    """The floors of the room, a chain of sectors, as the renderer goes through it."""
    following, made = tables.node(ROOM)[5], []
    if not tables.node(ROOM)[4] & sectors.NODE_CHAIN:
        raise ValueError("the room is no chain of sectors")
    while following != sectors.NONE:
        if len(made) == ROOM:
            raise ValueError("the room's chain has no end")
        ceiling, _across, floor, plane, _flags, following, points = tables.node(following)
        if ceiling or plane != sectors.NONE or floor != FLOOR_TEXTURE or any(point[20] for point in points):
            raise ValueError("a sector of the room is not a level floor alone")
        made.append([[point[0], point[1], point[10], point[11]] for point in points])
    return made


class Cartridge:
    """The cartridge with its tables read."""

    def __init__(self, rom: bytes) -> None:
        self.rom = rom
        self.tables = menus.read_tables(rom)
        self.directory = assets.read_directory(rom)
        self.models = game_models.read_models(rom)

    def text(self, name: int | str) -> dict[str, str]:
        key = self.tables.names[name] if isinstance(name, int) else name
        return {short: self.tables.fonts.texts[language][key].decode(game_text.CODE_PAGE)
                for short, language in LANGUAGES.items()}

    def picture(self, block: Block, number: int, key: int | None = None) -> list[int]:
        record = self.directory[number]
        if key is None:
            key = texture.VINYL_KEYS.get(record["class_byte"], 0)
        return block.picture(assets.read_pixels(self.rom, record), record["width"], record["height"], key)

    def takes(self, car: int, kind: str) -> bool:
        """Whether the garage lets a car change a kind (garage_menu.c)."""
        return car not in texture.LIVERY and not (car in garage.NO_BODY_KIT and kind in KIT)


def pastes(placements: list[dict]) -> list[list[int]]:
    """Placements as the page reads them; one at x = -1 is nothing."""
    return [[place["x"], place["y"], place["asset_id"]] for place in placements if place["x"] != -1]


def car_parts(rom: bytes, car: int) -> tuple[list, dict[str, list]]:
    """A car's livery, and its parts by kind and level."""
    if car in texture.LIVERY:
        return [paste for pair in texture.LIVERY[car]
                for paste in pastes(texture.part_placements(rom, car, pair))], {}
    parts = {}
    for name, part in texture.PARTS.items():
        levels = 1 if part.get("one_pair") else part["choices"]
        made = [pastes(texture.part_choice(rom, car, name, level)) for level in range(1, levels + 1)]
        if any(made):
            parts["neon" if name == "neons" else name] = made
    return [], parts


def wheels_of(rom: bytes, car: int) -> list[list[int]]:
    """The rim's two places: the same for every rim, and the rims in the order of RIM_ASSET_IDS."""
    found = [texture.rim_placement(rom, car, choice) for choice in range(len(texture.RIM_ASSET_IDS))]
    if [place["asset_id"] for place in found] != texture.RIM_ASSET_IDS:
        raise ValueError(f"car {car}: its rims are other pictures")
    if any(place["wheels"] != found[0]["wheels"] for place in found):
        raise ValueError(f"car {car}: its wheels move with the rim")
    return [list(place) for place in found[0]["wheels"]]


def gate_of_level(rom: bytes, field: int, level: int) -> int:
    """The career events that open a level of a look; level 0 is open."""
    step = garage.find_step(rom, field, level)
    if level and not step:
        raise ValueError(f"field {field} has no level {level}")
    return rom[garage.LOOKS_FOR_SALE + garage.SALE_BYTES * ((step - 1) * garage.LOOKS_A_STEP + field) + 7] \
        if step else 0


def kinds_of(cartridge: Cartridge) -> list[dict]:
    """The rows of the garage's menus that change a look, in their order."""
    rom, made = cartridge.rom, []
    menu_of = {}
    for number, menu in enumerate(MENUS):
        count, first, _parent = garage.menu_rows(rom, number)
        menu_of.update({row: menu for row in range(first, first + count)})
    for row, menu in sorted(menu_of.items()):
        name, field, fits, options = garage.garage_row(rom, row)
        if field == garage.NO_FIELD:
            continue
        kind = KINDS[field]
        if bool(fits) == (kind in KIT):
            raise ValueError(f"{kind}: the garage has another rule for the cars without a body kit")
        colour = kind in ("paint", "tint")
        last = garage.FIELD_LAST_OPTION if colour else rom[garage.FIELD_HIGHEST + field]
        shown = struct.unpack_from(f"<{last + colour}I", rom, options - garage.ROM)
        names = [cartridge.text(text) for text in (shown if colour else ("TEXT_UNMODIFIED", *shown))]
        heading = struct.unpack_from("<i", rom, garage.GARAGE_ROWS + garage.ROW_BYTES * row + 8)[0]
        made.append({"id": kind, "field": field, "menu": menu, "name": cartridge.text(name),
                     "labels": {language: [text[language] for text in names] for language in LANGUAGES},
                     "wins": [gate_of_level(rom, field, level) for level in range(last + 1)], "heading": heading})
    if sorted(kind["field"] for kind in made) != list(range(len(KINDS))):
        raise ValueError("the garage's rows do not cover the profile's looks")
    return made


def cars_of(cartridge: Cartridge) -> list[dict]:
    """What the interface says of each car."""
    made = []
    for number, car in enumerate(garage.cars(cartridge.rom)):
        gate = {"miles": garage.GATE_DISTANCE} if car.gate == garage.GATE_BY_SCORE else {"wins": car.gate}
        livery = number in texture.LIVERY
        made.append({"name": cartridge.text(car.name), "nfs": car.nfs, "livery": livery, "price": car.price,
                     "paint": cartridge.rom[save_model.NEW_PAINTS + number], **gate,
                     "takes": [kind for kind in KINDS if cartridge.takes(number, kind)],
                     "shows": LIVERY_SHOWS if livery else []})
    return made


def paste_rules() -> list[dict]:
    """The set-up's rules, from the script that redraws it."""
    whens = {"paste": "always", "spare": "outside", "only": "inside"}
    made = []
    for name, part in texture.PARTS.items():
        rule = {"kind": "neon" if name == "neons" else name, "when": whens[part["rule"]], "add": part.get("add", 0),
                "after_bases": bool(part.get("after_ramps"))}
        if "range" in part:
            rule["low"], rule["high"] = part["range"]
        made.append(rule)
    return made


def interface_of(cartridge: Cartridge, block: Block) -> dict:
    """The screen's frame, icons and fonts."""
    tables, width = cartridge.tables, menus.WIDTH
    page = tables.backgrounds[FRAME_PICTURE]

    def band(rows: tuple[int, int]) -> list[int]:
        return block.picture(page[rows[0] * width:rows[1] * width], width, rows[1] - rows[0])

    def icon(number: int) -> list[int]:
        across, texels = tables.pictures[number]
        return block.picture(texels, across, len(texels) // across)

    def font(number: int) -> dict:
        style = tables.fonts.styles[number]
        return {"width": style.cell_width, "height": style.cell_height, "spacing": style.spacing,
                "widths": block.array(style.widths, "u8"), "drops": block.array(style.drops, "i8"),
                "cells": block.array(style.cells, "u8")}

    return {"frame_top": band(FRAME_TOP), "frame_bottom": band(FRAME_BOTTOM),
            "icons": {name: icon(number) for name, number in ICONS.items()},
            "glyphs": block.array(tables.fonts.glyphs, "u8"),
            "fonts": {"large": font(menus.LARGE), "small": font(menus.SMALL)},
            "colours": {"white": menus.WHITE, "gold": menus.GOLD, "green": garage.GREEN, "red": menus.RED,
                        "grey": menus.GREY}}


def make_files(rom: bytes) -> dict[str, str]:
    """Every file by its name, its text."""
    check_glass(rom)
    check_reciprocals(rom)
    cartridge = Cartridge(rom)
    parts = [car_parts(rom, car) for car in range(CARS)]
    wearers: dict[int, set[int]] = {}
    for car, (livery, kinds) in enumerate(parts):
        for paste in [*livery, *(paste for levels in kinds.values() for level in levels for paste in level)]:
            wearers.setdefault(paste[2], set()).add(car)

    files = {}
    car_of_atlas = assets.car_atlas_ids(rom)
    for car, (livery, kinds) in enumerate(parts):
        block, at = Block(), CAR_MODELS + CAR_MODEL_BYTES * car
        picture = struct.unpack_from("<H", rom, at + CAR_ATLAS_AT)[0]
        atlas = cartridge.picture(block, picture)
        if atlas[1:3] != [texture.ATLAS_WIDTH, texture.ATLAS_HEIGHT]:
            raise ValueError(f"car {car}: an atlas of {atlas[1]} x {atlas[2]}")
        meshes = struct.unpack_from("<4H", rom, at + CAR_MESHES_AT)
        if len(set(meshes)) != 1 or car_of_atlas.get(picture) != car:
            raise ValueError(f"car {car}: its row is not the one read")
        z, y = struct.unpack_from("<2h", rom, at + SPOILER_Z_AT)
        own = sorted(number for number, cars in wearers.items() if cars == {car})
        name = f"car{car:02d}"
        files[f"{name}.js"] = write_file(name, {
            "car": car, "atlas": atlas, "model": block.model(cartridge.models[meshes[0] - 1]),
            "wheels": wheels_of(rom, car), "spoiler": [0, y, z], "livery": livery, "parts": kinds,
            "pictures": {str(number): cartridge.picture(block, number) for number in own}}, block)

    block = Block()
    shared = sorted(number for number, cars in wearers.items() if len(cars) > 1)
    paints = struct.unpack_from(f"<{PAINTS * PAINT_COLOURS}H", rom, texture.PAINT_TABLE["start"])
    neons = [ramp["shades"] for ramp in texture.neon_ramps(rom)]
    kinds = kinds_of(cartridge)
    swatches = {"paint": [rgb(paints[PAINT_COLOURS * paint + PAINT_SWATCH]) for paint in range(PAINTS)],
                "tint": [rgb(paints[PAINT_COLOURS * tint + TINT_SWATCH]) for tint in range(PAINTS)],
                "neon": [rgb(shades[NEON_SWATCH]) for shades in neons]}
    for kind in kinds:
        if kind["id"] in swatches:
            kind["swatches"] = swatches[kind["id"]]
    pictures = {str(number): cartridge.picture(block, number) for number in shared}
    pictures.update({str(number): cartridge.picture(block, number, texture.RIM_KEY)
                     for number in texture.RIM_ASSET_IDS})
    floors = {name: block.picture(rom[FLOOR + at:FLOOR + at + FLOOR_WIDTH * FLOOR_HEIGHT], FLOOR_WIDTH, FLOOR_HEIGHT)
              for name, at in (("lit", FLOOR_LIT), ("dark", FLOOR_DARK))}
    room = sectors.Tables(lambda at, count: rom[at:at + count], 0, ROOM_POINTS, ROOM_NODES, 0, 0, 0, 0)
    rows = garage.LIST_CARS
    files["common.js"] = write_file("common", {
        "scene": SCENE,
        "palette": block.array(struct.unpack_from("<256H", rom, GARAGE_PALETTE), "u16"),
        "paints": block.array(paints, "u16"),
        "neons": block.array((shade for shades in neons for shade in shades), "u16"),
        "glass": {"shift": texture.TINT["shift"], "least": texture.TINT["factor_min"],
                  "most": texture.TINT["factor_max"], "colour": texture.TINT["halfword"],
                  "entries": list(texture.TINT["entries"])},
        "floor": floors, "room": room_of(room),
        "cars": cars_of(cartridge), "list": list(rom[rows:rows + CARS]), "kinds": kinds,
        "pictures": pictures, "rims": texture.RIM_ASSET_IDS, "paste": paste_rules(),
        "bases": [texture.DEFAULT_BASE_LO, texture.DEFAULT_BASE_HI - 0x10],
        "rim": {"first": 5, "last": 34, "add": texture.RIM_BASE},
        "spoilers": [block.model(cartridge.models[SPOILER_MODEL + level - 1]) for level in range(1, SPOILERS + 1)],
        "interface": interface_of(cartridge, block), "texts": {key: cartridge.text(key) for key in TEXTS}}, block)
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args(argv)
    rom = args.rom.read_bytes()
    if hashlib.sha256(rom).hexdigest() != ROM_SHA256:
        parser.error("not the cartridge this script reads: another SHA-256")
    files = make_files(rom)
    args.output.mkdir(parents=True, exist_ok=True)
    total = 0
    for name, text in sorted(files.items()):
        path = args.output / name
        path.write_text(text, encoding="ascii", newline="\n")
        _name, record, _block = read_file(path.read_text(encoding="ascii"))
        total += len(text)
        print(f"{name}: {len(text):,} bytes, {record['bytes']:,} once inflated")
    print(f"{len(files)} files, {total:,} bytes, in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
