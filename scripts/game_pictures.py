r"""The game's pictures: as PNG files to edit, and as the bytes the sources include.

Five stores, each a file of ``src/data/`` that lists its pictures and includes their
bytes. Those are the game's and are not published.

==========  ====================  =====  =========================================
Folder      Source                Count  What
==========  ====================  =====  =========================================
``city``    ``city_pictures.s``     194  the four cities' walls, floors and skies,
                                         and their five palettes
``garage``  ``garage_pictures.s``     5  the same, of the garage
``world``   ``world_pictures.s``  1,009  the cars, their parts, the opponents, the
                                         traffic, the road's sprites
``menus``   ``menu_pictures.s``     226  the menus, and their sixteen palettes
``race``    ``race_pictures.s``     155  the race's display
==========  ====================  =====  =========================================

``prepare``
    Called by the identical build (``match_functions.py``): takes each picture
    out of the cartridge, writes it as a PNG, reads the PNG back and packs it
    again (``pack_lzss.py``), under ``build/pictures/``. The bytes come from
    the PNG alone, so the PNG holds all there is. This takes a minute, once:
    it is done again only when the cartridge or these scripts change.

``extract``
    Copies the PNG files to ``assets/pictures/`` (Git-ignored) to be edited.
    ``build_modified.py`` builds a cartridge from them. A file already there
    is kept unless ``--force`` is given.

A PNG has the size of its picture and 256 colours, the numbers of which are
the picture's bytes. **The colours are a way to see it.** The game chooses
them when it loads a car: its body (numbers 0 to 15) takes the paint's, its
metal and glass (16 to 31) the greys'; here the race's own are shown. An
edited file may keep those numbers or be saved in plain colours: then each
colour must be one of the palette's, and where two numbers have the same
colour, the one the picture had there is kept.

A menu's picture is shown with the palette of a screen that shows it, where one is
known, and a city's with the palette of the first city that has it. So is one of the
scenery's, and what no city places (the cars, the traffic) has the first city's: a race
loads its city's palette, number + 1, and none loads ``palette_00``. The palettes
themselves are ``palette_NN.pal``, in the format of Paint Shop Pro (red, green and blue
from 0 to 255); the cartridge has five bits a colour, so a value is rounded. A picture of
the race, and a few of the menus', is made of tiles of sixteen colours; its PNG has
sixteen. Three pictures of the menus (0027 to 0029) are in a format nobody reads and are
left as they are, without a PNG.

A city's wall is stored by columns, which is how the game draws it. A wall has
each different column once, after a list that says which one stands at each place: a
wall may have 256 different columns at most. The floors and the far views (0006 to 0009)
are in rows: a floor's PNG is what one sees from above. Five pictures are bands of colours for a
sky, and are ``.pal`` files. ``shading.bin`` is worked out from palette 0 (``shading``):
the number to draw for each colour at sixteen levels of light.

The end of a packed picture is missing from the cartridge (``pack_lzss.py``);
its last pixels, at the bottom right, are guessed here from the row above.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/game_pictures.py --rom $gbaRom [--output assets/pictures] [--force]
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import shutil
import struct
import sys
import zlib
from pathlib import Path
from typing import NamedTuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import nfs_lzss  # noqa: E402
import pack_lzss  # noqa: E402

LISTS = PROJECT_ROOT / "build" / "pictures"       # the files the sources include
MODIFIED = PROJECT_ROOT / "build" / "pictures_modified"
EDITED = PROJECT_ROOT / "assets" / "pictures"
ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"
STAMP = "made_from.txt"

ENTRY = 36                             # struct PictureEntry
PACKED, TILED = 0x40, 0x04             # its flags
WALL = 0x02                            # the same flags, of a city's
BAND, TILES, UNREAD = 6, 10, 11        # its format: colours; four bits a pixel; unknown
TILE, TILE_BYTES = 8, 32
BANK = 512                             # bytes of a palette
RACE_COLOURS = 0x659B84                # sRaceColours
GARAGE_COLOURS = 0x38AB44              # the garage's own bank
QUESTION_MARK = 1008                   # shown by the garage alone, in place of a locked car (src/game/garage.c)
PAINT, METAL, SHADES = 0xD0, 0xC0, 16  # where the game puts a car's two ramps
NEONS, NEON = (933, 934, 935), 0x90    # three pictures pasted after the ramps, and what is added to their numbers
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


SCENES, SCENE_BYTES, CITIES = 0x786A58, 0x68, 4     # sTrackScenes
POINT_BYTES, NODE_BYTES = 68, 48       # struct TrackPoint, struct TrackNode
LEVELS = 16                            # of light


class Store(NamedTuple):
    folder: str
    start: int
    end: int
    directory: int
    count: int
    palettes: int = 0                  # where, and how many
    palette_count: int = 0
    shading: int = 0                   # where its shading table is


STORES = (Store("city", 0x38BDF8, 0x659B84, 0x65A584, 194, RACE_COLOURS, 5, 0x65C0CC),
          Store("garage", 0x37A93C, 0x38AB44, 0x38AD44, 5, 0x38AB44, 1, 0x38ADF8),
          Store("world", 0x1F51A4, 0x35EA74, 0x35EA74, 1009),
          Store("menus", 0x150138, 0x1DE018, 0x1E0018, 226, 0x1DE018, 16),
          Store("race", 0x1E25F8, 0x1F2138, 0x1F2B38, 155))


class Picture(NamedTuple):
    number: int
    kind: str                          # packed, rows, tiles, unread; wall, band
    at: int
    end: int                           # where the next one's bytes begin
    width: int
    height: int

    @property
    def name(self) -> str:
        return f"{self.number:04d}"

    @property
    def packed(self) -> bool:
        return self.kind == "packed"


# --- The cartridge -----------------------------------------------------------

def kind_of(store: Store, flags: int, form: int) -> str:
    if form == BAND:
        return "band"
    if store.folder == "city" and flags & WALL:
        return "wall"
    if flags & PACKED:
        return "packed"
    if form == UNREAD:
        return "unread"
    return "tiles" if flags & TILED and form == TILES else "rows"


def read_directory(rom: bytes, store: Store) -> list[Picture]:
    if store.directory + store.count * ENTRY > len(rom):
        raise ValueError("the directory goes past the cartridge's end")
    rows = []
    for number in range(store.count):
        own, flags, offset, width, height, form = struct.unpack_from(
            "<HH4xIHH18xB", rom, store.directory + number * ENTRY)
        if own != number or not width or not height:
            raise ValueError(f"entry {number} is not a picture's: number {own}, {width} x {height}")
        kind = kind_of(store, flags, form)
        at = store.start + offset - (width if kind == "wall" else 0)       # its list first
        rows.append((number, kind, at, width, height))
    ends = [row[2] for row in rows[1:]] + [store.end]
    if any(end <= row[2] for row, end in zip(rows, ends)):
        raise ValueError("the pictures are not one after the other")
    return [Picture(number, kind, at, end, width, height)
            for (number, kind, at, width, height), end in zip(rows, ends)]


def untiled(tiles: bytes, width: int, height: int) -> bytes:
    """Tiles of 8 x 8, four bits a pixel, as rows of numbers."""
    if width % TILE or height % TILE or len(tiles) != width * height // 2:
        raise ValueError(f"{len(tiles)} bytes are not {width} x {height} in tiles")
    out = bytearray(width * height)
    for at, byte in enumerate(tiles):
        tile, place = divmod(at, TILE_BYTES)
        row = (tile // (width // TILE) * TILE + place // 4) * width
        x = tile % (width // TILE) * TILE + place % 4 * 2
        out[row + x], out[row + x + 1] = byte & 15, byte >> 4
    return bytes(out)


def tiled(pixels: bytes, width: int, height: int) -> bytes:
    """Rows of numbers below 16 as tiles."""
    if width % TILE or height % TILE or len(pixels) != width * height or max(pixels) > 15:
        raise ValueError(f"{len(pixels)} pixels are not {width} x {height} tiles of sixteen colours")
    return bytes(pixels[k] | pixels[k + 1] << 4
                 for top in range(0, height, TILE) for left in range(0, width, TILE)
                 for y in range(top, top + TILE)
                 for k in range(y * width + left, y * width + left + TILE, 2))


def turned(pixels: bytes, width: int, height: int) -> bytes:
    """Rows of ``width`` as columns of ``height``, one after the other."""
    if len(pixels) != width * height:
        raise ValueError(f"{len(pixels)} pixels are not {width} x {height}")
    return b"".join(pixels[x::width] for x in range(width))


def walled(pixels: bytes, width: int, height: int) -> bytes:
    """A wall: the column at each place, then each different column, in the order met."""
    columns = turned(pixels, width, height)
    numbers: dict[bytes, int] = {}
    places = [numbers.setdefault(columns[k:k + height], len(numbers)) for k in range(0, len(columns), height)]
    if len(numbers) > 256:
        raise ValueError(f"{len(numbers)} different columns, and a wall has 256 at most")
    return bytes(places) + b"".join(numbers)


def unwalled(stored: bytes, width: int, height: int) -> bytes:
    """A wall's pixels in rows."""
    places, columns = stored[:width], stored[width:]
    if len(places) < width or (max(places) + 1) * height > len(columns):
        raise ValueError("the wall's columns are cut short")
    return turned(b"".join(columns[v * height:(v + 1) * height] for v in places), height, width)


def whole_pixels(stream: bytes, size: int) -> int:
    """How many pixels a stored stream gives by itself, its copies and bytes that are whole."""
    at, made = pack_lzss.HEADER, 0
    while at < len(stream):
        flags = stream[at]
        at += 1
        for bit in range(8):
            need = 2 if flags & 0x80 >> bit else 1
            if made >= size - 1 or at + need > len(stream):
                return made
            made += (stream[at] >> 4) + pack_lzss.SHORTEST if need == 2 else 1
            at += need
    return made


def read_pixels(rom: bytes, picture: Picture) -> bytes:
    """A picture's pixels, a packed one's lost end guessed."""
    size = picture.width * picture.height
    if picture.kind == "tiles":
        return untiled(rom[picture.at:picture.at + size // 2], picture.width, picture.height)
    if picture.kind == "wall":
        return unwalled(rom[picture.at:picture.end], picture.width, picture.height)
    if not picture.packed:
        return rom[picture.at:picture.at + size]
    stream = rom[picture.at:picture.end]
    known = whole_pixels(stream, size)
    pixels = nfs_lzss.decode(rom, picture.at)[0]
    if len(pixels) != size:
        raise ValueError(f"picture {picture.number} unpacks to {len(pixels)} bytes, not {size}")
    return pixels[:known] + pack_lzss.lost_pixels(pixels[:known], size, stream, picture.width)


def colours_at(rom: bytes, at: int, count: int = 256) -> list[tuple[int, int, int]]:
    if at + 2 * count > len(rom):
        raise ValueError("the colours are past the cartridge's end")
    return [tuple((value >> shift & 31) * 255 // 31 for shift in (0, 5, 10))
            for value in struct.unpack_from(f"<{count}H", rom, at)]


def cities_of(rom: bytes) -> dict[int, int]:
    """The first city that has each picture: on a point's wall, a ceiling, a floor or its sky."""
    word = struct.Struct("<H").unpack_from
    found: dict[int, int] = {}
    for city in range(CITIES):
        scene = SCENES + SCENE_BYTES * city
        points, nodes = (at - 0x08000000 for at in struct.unpack_from("<II", rom, scene + 0x14))
        used, node = {city + 2, city + 6}, nodes        # CITY in src/data/tracks.c
        last = 0
        while (first := word(rom, node)[0]) == last:    # a node's points follow the last one's
            last = first + word(rom, node + 2)[0]
            used |= {word(rom, node + 4)[0], word(rom, node + 8)[0]}
            node += NODE_BYTES
        used |= {word(rom, points + POINT_BYTES * k + 0x2C)[0] for k in range(last)}
        for number in used:
            found.setdefault(number, city)
    return found


def world_palettes(rom: bytes) -> list[int]:
    """Where the palette of each picture of the cars and the scenery is: that of the first city that places it, the
    garage's for the question mark, and the first city's for those no list places (the cars, the traffic, the props'
    sheet, some sprites)."""
    import game_tracks

    cities = game_tracks.picture_cities(rom)
    count = next(store.count for store in STORES if store.folder == "world")
    return [GARAGE_COLOURS if number == QUESTION_MARK else RACE_COLOURS + BANK * (cities.get(number, 0) + 1)
            for number in range(count)]


def car_pictures(rom: bytes) -> dict[int, str]:
    """How the car's set-up (src/game/car_setup.c) wears its pictures: on the two ramps, "ramps", for the sheets and
    the parts pasted on them; "neon"; "rim". The vinyls and what is no car's are left out. The cars seen from far and the
    empty squares, which no list of parts has, go by their numbers, all under 32."""
    import build_car_texture as cars

    found = dict.fromkeys(cars.CAR_ASSET_IDS, "ramps")
    for car in range(len(cars.CAR_ASSET_IDS)):
        for kind, part in cars.PARTS.items():
            if kind not in ("vinyl", "neons"):
                for choice in range(1, part["choices"] + 1):
                    found.update((place["asset_id"], "ramps") for place in cars.part_choice(rom, car, kind, choice))
    store = next(store for store in STORES if store.folder == "world")
    for picture in read_directory(rom, store):
        if picture.number not in found and max(read_shown(rom, picture)) < 2 * SHADES:
            found[picture.number] = "ramps"
    return found | dict.fromkeys(cars.RIM_ASSET_IDS, "rim") | dict.fromkeys(NEONS, "neon")


def colours_of(rom: bytes, store: Store, pictures: list[Picture]) -> list[list[tuple[int, int, int]]]:
    """The colours each picture is shown with."""
    if store.folder == "world":
        places = world_palettes(rom)
        uses, out = car_pictures(rom), []
        for picture in pictures:
            race, use = colours_at(rom, places[picture.number]), uses.get(picture.number)
            if use == "neon":
                race = race[NEON:NEON + 2 * SHADES] + race[2 * SHADES:]
            elif use:                           # a rim's numbers, 17 to 31, fall on the second ramp too
                race = race[PAINT:PAINT + SHADES] + race[METAL:METAL + SHADES] + race[2 * SHADES:]
            out.append(race)
        return out
    if store.folder in ("city", "garage"):
        cities = cities_of(rom) if store.folder == "city" else {}
        bank = 0 if store.folder == "garage" else 1    # a city's is its number + 1
        return [colours_at(rom, store.palettes + BANK * (bank + cities.get(p.number, 0))) for p in pictures]
    import export_screen_pictures as screens

    scene = screens.MENUS if store.folder == "menus" else screens.RACE
    plan = screens.colour_plan(rom, scene, screens.read_records(rom, scene))
    out = []
    for picture in pictures:
        at, row = plan[picture.number]["palette_at"], plan[picture.number]["row"]
        out.append(colours_at(rom, at + 32 * row, 16) if picture.kind == "tiles" else colours_at(rom, at))
    return out


def read_shown(rom: bytes, picture: Picture) -> bytes:
    """A picture's pixels without looking for a lost end."""
    if not picture.packed:
        return read_pixels(rom, picture)
    known = whole_pixels(rom[picture.at:picture.end], picture.width * picture.height)
    return nfs_lzss.decode(rom, picture.at)[0][:known]


def write_palette(colours: bytes) -> str:
    """A bank of the cartridge as a text file of Paint Shop Pro."""
    rows = colours_at(colours, 0, len(colours) // 2)
    return f"JASC-PAL\n0100\n{len(rows)}\n" + "".join("%d %d %d\n" % colour for colour in rows)


def read_palette(text: str, where: str, count: int = 256) -> bytes:
    """That file as a bank: five bits of red, then of green, then of blue."""
    lines = text.split("\n")
    rows = [line.split() for line in lines[3:] if line.strip()]
    if [line.strip() for line in lines[:3]] != ["JASC-PAL", "0100", str(count)] or len(rows) != count:
        raise ValueError(f"{where}: not a palette of {count} colours (JASC-PAL, 0100, {count}, then a line a colour)")
    out = bytearray()
    for number, row in enumerate(rows):
        if len(row) < 3 or not all(part.isdigit() and int(part) < 256 for part in row[:3]):
            raise ValueError(f"{where}: colour {number} is not three numbers from 0 to 255")
        red, green, blue = ((int(part) * 31 + 127) // 255 for part in row[:3])
        out += struct.pack("<H", red | green << 5 | blue << 10)
    return bytes(out)


def shading(palette: bytes) -> bytes:
    """The number to draw for each colour at each level of light, the darkest first.

    Level ``l`` multiplies a colour by 0.25 + l x 1.55 / 16, so the ninth leaves it alone.
    The number is that of the nearest colour, the first of equal ones, by the common
    "redmean" distance, taken here on values of five bits. Found on the cartridge's two
    tables: all their 8,192 numbers are given back."""
    colours = [(v & 31, v >> 5 & 31, v >> 10 & 31) for v in struct.unpack("<256H", palette)]
    known: dict[tuple[int, int, int], int] = {}

    def nearest(wanted: tuple[int, int, int]) -> int:
        def distance(number: int) -> int:
            red, green, blue = (a - b for a, b in zip(wanted, colours[number]))
            mean = (wanted[0] + colours[number][0]) // 2
            return ((512 + mean) * red * red >> 8) + 4 * green * green + ((768 - mean) * blue * blue >> 8)
        if wanted not in known:
            known[wanted] = min(range(256), key=distance)
        return known[wanted]
    return bytes(nearest(tuple(min(31, value * (80 + 31 * level) // 320) for value in colour))
                 for colour in colours for level in range(LEVELS))


# --- PNG ---------------------------------------------------------------------

def write_png(width: int, height: int, pixels: bytes, colours: list[tuple[int, int, int]]) -> bytes:
    """A PNG of 256 colours or fewer whose numbers are the pixels."""
    if len(pixels) != width * height or not 0 < len(colours) <= 256 or max(pixels) >= len(colours):
        raise ValueError(f"{len(pixels)} pixels and {len(colours)} colours for {width} x {height}")

    def chunk(kind: bytes, content: bytes) -> bytes:
        return (struct.pack(">I", len(content)) + kind + content
                + struct.pack(">I", zlib.crc32(kind + content)))
    rows = b"".join(b"\0" + pixels[y * width:(y + 1) * width] for y in range(height))
    return (PNG_SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0))
            + chunk(b"PLTE", b"".join(bytes(c) for c in colours))
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def unfilter(raw: bytes, stride: int, height: int, step: int) -> bytes:
    """The rows of a PNG, its filters undone."""
    if len(raw) != (stride + 1) * height:
        raise ValueError(f"{len(raw)} bytes of rows, not {(stride + 1) * height}")
    before, out = bytes(stride), bytearray()
    for y in range(height):
        kind = raw[y * (stride + 1)]
        row = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if kind > 4:
            raise ValueError(f"row {y} has the filter {kind}")
        if kind == 2:
            row = bytearray((a + b) & 255 for a, b in zip(row, before))
        elif kind:
            for x in range(stride):
                left = row[x - step] if x >= step else 0
                above, corner = before[x], before[x - step] if x >= step else 0
                if kind == 1:
                    guess = left
                elif kind == 3:
                    guess = (left + above) // 2
                else:
                    far = [abs(above - corner), abs(left - corner), abs(left + above - 2 * corner)]
                    guess = (left, above, corner)[far.index(min(far))]
                row[x] = (row[x] + guess) & 255
        out += row
        before = row
    return bytes(out)


def read_png(content: bytes, where: str) -> tuple[int, int, bytes | None, list[tuple[int, int, int]]]:
    """A PNG of eight bits: its size, its numbers (None for plain colours), and every pixel's colour or the palette."""
    if content[:8] != PNG_SIGNATURE:
        raise ValueError(f"{where}: not a PNG")
    at, chunks = 8, collections.defaultdict(bytes)
    while at + 12 <= len(content):
        length, kind = struct.unpack_from(">I4s", content, at)
        if at + 12 + length > len(content):
            break
        chunks[kind] += content[at + 8:at + 8 + length]
        at += 12 + length
    if len(chunks[b"IHDR"]) != 13 or b"IEND" not in chunks:
        raise ValueError(f"{where}: the PNG is cut short")
    width, height, depth, kind, _packing, _filter, interlaced = struct.unpack(">IIBBBBB", chunks[b"IHDR"])
    steps = {2: 3, 3: 1, 6: 4}
    if depth != 8 or kind not in steps or interlaced:
        raise ValueError(f"{where}: save it with 8 bits a channel, in 256 colours or in RGB, not interlaced")
    if not 0 < width <= 4096 or not 0 < height <= 4096:
        raise ValueError(f"{where}: {width} x {height}")
    try:
        raw = zlib.decompress(chunks[b"IDAT"])
        rows = unfilter(raw, width * steps[kind], height, steps[kind])
    except (zlib.error, ValueError) as fault:
        raise ValueError(f"{where}: {fault}") from None
    if kind == 3:
        table = chunks[b"PLTE"]
        colours = [tuple(table[k:k + 3]) for k in range(0, len(table) // 3 * 3, 3)]
        if rows and max(rows) >= len(colours):
            raise ValueError(f"{where}: a pixel has no colour")
        return width, height, rows, colours
    step = steps[kind]
    return width, height, None, [tuple(rows[k:k + 3]) for k in range(0, len(rows), step)]


def pixels_of(content: bytes, original: bytes, size: tuple[int, int], colours: list[tuple[int, int, int]],
              where: str) -> bytes:
    """An edited PNG's pixels as the game numbers them."""
    width, height, numbers, found = read_png(content, where)
    if (width, height) != size:
        raise ValueError(f"{where}: {width} x {height}, the game wants {size[0]} x {size[1]}")
    if numbers is not None:
        if found == colours:
            return numbers             # read_png has seen that each has a colour
        found = [found[number] for number in numbers]
    used = collections.Counter(original)
    choices = collections.defaultdict(list)
    for number, colour in enumerate(colours):
        choices[colour].append(number)
    best = {colour: max(many, key=lambda n: (used[n], -n)) for colour, many in choices.items()}
    out = bytearray()
    for k, colour in enumerate(found):
        if colour not in best:
            raise ValueError(f"{where}: the colour {colour} at {k % width}, {k // width} is not in its palette")
        out.append(original[k] if colours[original[k]] == colour else best[colour])
    return bytes(out)


# --- The files the sources include -------------------------------------------

def stamp(rom: bytes) -> str:
    """What the prepared files depend on."""
    parts = [hashlib.sha256(rom).hexdigest()]
    for source in (Path(__file__), Path(pack_lzss.__file__)):
        parts.append(hashlib.sha256(source.read_bytes().replace(b"\r\n", b"\n")).hexdigest())
    return "\n".join(parts) + "\n"


def prepare(rom: bytes, folder: Path = LISTS) -> None:
    """The cartridge's own pictures as PNG files, and each PNG's bytes as the store holds them."""
    made_from = stamp(rom)
    if (folder / STAMP).is_file() and (folder / STAMP).read_text(encoding="ascii") == made_from:
        return
    print("the pictures are taken out of the cartridge and packed again: a minute, once",
          file=sys.stderr)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / STAMP).unlink(missing_ok=True)
    for store in STORES:
        place = folder / store.folder
        place.mkdir(exist_ok=True)
        pictures = read_directory(rom, store)
        for picture, colours in zip(pictures, colours_of(rom, store, pictures)):
            stored = rom[picture.at:picture.end]
            if picture.kind == "band":
                save_palette(place / picture.name, stored)
            elif picture.kind == "unread":
                (place / f"{picture.name}.bin").write_bytes(stored)
            else:
                pixels = read_pixels(rom, picture)
                png = write_png(picture.width, picture.height, pixels, colours)
                (place / f"{picture.name}.png").write_bytes(png)
                again = pixels_of(png, pixels, (picture.width, picture.height), colours, picture.name)
                (place / f"{picture.name}.bin").write_bytes(as_stored(picture, again))
        for bank in range(store.palette_count):
            at = store.palettes + BANK * bank
            save_palette(place / f"palette_{bank:02d}", rom[at:at + BANK])
        if store.shading:
            (place / "shading.bin").write_bytes(shading((place / "palette_00.bin").read_bytes()))
    (folder / STAMP).write_text(made_from, encoding="ascii", newline="\n")


def save_palette(path: Path, colours: bytes) -> None:
    """Colours as a text file, and that file's bytes."""
    text = write_palette(colours)
    path.with_suffix(".pal").write_text(text, encoding="ascii", newline="\n")
    path.with_suffix(".bin").write_bytes(read_palette(text, path.name, len(colours) // 2))


def as_stored(picture: Picture, pixels: bytes, tight: bool = False) -> bytes:
    """A picture's bytes as its store holds them."""
    if picture.kind == "tiles":
        return tiled(pixels, picture.width, picture.height)
    if picture.packed:
        return pack_lzss.pack_tight(pixels) if tight else pack_lzss.pack_as_stored(pixels)
    if picture.kind == "wall":
        return walled(pixels, picture.width, picture.height)
    return pixels


def padded(content: bytes) -> bytes:
    return content + bytes(-len(content) % 4)


def prepare_edited(rom: bytes, edited: Path = EDITED, folder: Path = MODIFIED, source: Path = LISTS) -> list[str]:
    """The files for a modified cartridge: those of ``prepare``, the changed ones made anew.

    The pictures of a store share its room. When they do not fit, its packed
    pictures are packed as tightly as the format allows, which the authors'
    tool did not. Gives the names of the changed files."""
    prepare(rom, source)
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(source, folder)
    changed = []
    for store in STORES:
        changed += edit_store(rom, store, edited / store.folder, folder / store.folder, source / store.folder)
    return changed


def edit_store(rom: bytes, store: Store, edited: Path, folder: Path, source: Path) -> list[str]:
    names = {path.name for path in source.iterdir() if path.suffix in (".png", ".pal")}
    strangers = [path.name for path in sorted(edited.glob("*")) if path.name not in names]
    if strangers:
        raise ValueError(f"not a file of the game's {store.folder}: {strangers[0]}")
    changed, directory = [], read_directory(rom, store)
    for path in sorted(edited.glob("*.pal")):
        old = (source / f"{path.stem}.bin").read_bytes()
        new = read_palette(path.read_text(encoding="ascii"), path.name, len(old) // 2)
        if new != old:
            (folder / f"{path.stem}.bin").write_bytes(new)
            changed.append(f"{store.folder}/{path.stem}")
    if store.shading and f"{store.folder}/palette_00" in changed:
        (folder / "shading.bin").write_bytes(shading((folder / "palette_00.bin").read_bytes()))
    for picture in directory:
        path = edited / f"{picture.name}.png"
        if not path.is_file() or path.read_bytes() == (source / path.name).read_bytes():
            continue
        _width, _height, original, colours = read_png((source / path.name).read_bytes(), path.name)
        new = pixels_of(path.read_bytes(), original, (picture.width, picture.height), colours,
                        f"{store.folder}/{path.name}")
        if new != original:
            changed.append(f"{store.folder}/{picture.name}")
            try:
                stored = as_stored(picture, new, tight=True)
            except ValueError as error:
                raise ValueError(f"{store.folder}/{path.name}: {error}") from error
            (folder / f"{picture.name}.bin").write_bytes(stored)
    room = store.end - store.start

    def total() -> int:
        return sum(len(padded((folder / f"{p.name}.bin").read_bytes())) for p in directory)
    if changed and total() > room:
        for picture in directory:
            if picture.packed and f"{store.folder}/{picture.name}" not in changed:
                whole = read_png((source / f"{picture.name}.png").read_bytes(), picture.name)[2]
                (folder / f"{picture.name}.bin").write_bytes(as_stored(picture, whole, tight=True))
                if total() <= room:
                    break
    if total() > room:
        raise ValueError(f"the pictures of {store.folder} take {total() - room} bytes too many "
                         f"for their room of {room}")
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=EDITED)
    parser.add_argument("--force", action="store_true", help="overwrite files already there")
    args = parser.parse_args(argv)
    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    prepare(rom)
    written = kept = 0
    for path in sorted(LISTS.glob("*/*")):
        if path.suffix not in (".png", ".pal"):
            continue
        target = args.output / path.parent.name / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and not args.force:
            kept += 1
            continue
        shutil.copyfile(path, target)
        written += 1
    print(f"{written} files written to {args.output}, {kept} already there kept")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
