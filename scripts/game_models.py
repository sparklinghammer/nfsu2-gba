r"""Take the game's 78 models out as OBJ files, and make from them the lists the sources include.

The models are the game's and are not published, so ``src/data/models.c`` has only what
holds them. This script reads the five tables of the cartridge, writes a Wavefront OBJ file a
model, and makes from those files the rows of C. The cartridge's own files give its bytes
back (``prepare``); ``scripts/build_modified.py`` builds with those of ``assets/models/``
instead.

What a model is (``struct Model``, ``include/world.h``): points, places in its picture, and
polygons of three or four corners, each corner a point and a place. In a file:

- ``v x y z``, whole numbers, at most 128 a model. The game's y goes down and its z
  forwards: both are turned in the file, so a model stands up in an editor;
- ``vt u v``, from 0 to 1 across the picture, 32,768 steps. The game's v goes down;
- ``f 1/1 2/2 3/3 4/4``, a polygon, in the order the game draws them: it has no depth
  buffer, so the last one drawn covers the others. Only the side whose corners turn the
  right way is drawn.

A polygon has room for four corners in the tables, and the corners follow each other, so a
model with triangles has room left after its last one. The authors' tool left there what
its memory had; the ``# left`` lines at a file's end keep it, and without them it is zeros.

The models follow each other in the tables and their firsts are worked out, so a model may
grow if another shrinks: the totals cannot pass the cartridge's.

Models are numbered from 1, as an entity's ``mesh``; their names are those of
``include/model_numbers.h``. ``models.mtl`` gives each the picture it wears, from
``assets/pictures/`` (``scripts/game_pictures.py``).

Usage, from the project root (``$gbaPython``):

    $gbaPython -I scripts/game_models.py --rom $gbaRom [--output assets/models] [--force]

A file already there is kept, with its changes, unless ``--force`` is given.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import struct
import sys
from pathlib import Path
from typing import NamedTuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LISTS = PROJECT_ROOT / "build" / "models"
EDITED = PROJECT_ROOT / "assets" / "models"
NAMES = PROJECT_ROOT / "include" / "model_numbers.h"
STAMP = "made_from.txt"
MATERIALS = "models.mtl"
ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

COUNT = 78
FLAGS = 7                                         # every model's; bit 0, it wears a picture
UNIT = 32768                                      # the steps of a picture's width
CORNERS_MOST = 4
MOST_POINTS = 128                                 # gModelProjected's places

MODELS = 0x367858
POINTS = 0x368488
CORNERS = 0x36C8B8                                # each corner's point
TEX_CORNERS = 0x3716E0                            # and its place in the picture
TEX_POINTS = 0x376508
SIZES = 0x379F74                                  # each polygon's corners, 3 or 4


class Model(NamedTuple):
    points: list[tuple[int, ...]]                 # x, y, z
    places: list[tuple[int, ...]]                 # u, v
    polygons: list[tuple[tuple[int, int], ...]]   # (point, place) a corner
    left: tuple[tuple[int, ...], tuple[int, ...]]  # what is after the corners, in both tables


class Totals(NamedTuple):
    points: int
    places: int
    polygons: int


CARTRIDGE = Totals(2909, 3739, 2501)

# The picture each model wears (the numbers of assets/pictures/world/). The spoilers wear
# their car's: here the first one's.
PICTURES = {
    **{2 * car + 1 + far: picture for far in (0, 1)
       for car, picture in enumerate((2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 202, 204, 206, 208))},
    **{69 + 2 * car + far: 940 + car for car in range(4) for far in (0, 1)},
    **{30 + kind: 744 + kind for kind in range(8)},
    **{number: 932 for number in range(38, 44)},
    **{number: 2 for number in range(44, 63)},
    63: 936, 65: 937, 66: 939, 68: 938, 78: 1008,
}


def read_names(text: str) -> list[str]:
    """The models' names in order, from the enumeration of ``include/model_numbers.h``."""
    names = [name.lower() for name in re.findall(r"^    MODEL_(\w+),", text, re.M)]
    if len(names) != COUNT + 1 or names[0] != "none":
        raise ValueError(f"model_numbers.h: {len(names)} names, and there are {COUNT} models after MODEL_NONE")
    return names[1:]


def totals_of(models: list[Model]) -> Totals:
    return Totals(sum(len(m.points) for m in models), sum(len(m.places) for m in models),
                  sum(len(m.polygons) for m in models))


def room_left(polygons: list) -> int:
    return sum(CORNERS_MOST - len(polygon) for polygon in polygons)


# --- The cartridge -------------------------------------------------------------------

def read_models(rom: bytes) -> list[Model]:
    models = []
    points = places = polygons = 0
    for number in range(COUNT):
        corners = CORNERS_MOST * polygons
        row = struct.unpack_from("<8i4H", rom, MODELS + 40 * number)
        expected = (points, corners, places, polygons, points, polygons, corners, polygons, FLAGS)
        if row[:9] != expected:
            raise ValueError(f"model {number + 1}: its row is {row[:9]}, and the models before it make {expected}")
        polygon_count, point_count, place_count = row[9:]
        sizes = rom[SIZES + polygons:SIZES + polygons + polygon_count]
        if set(sizes) - {3, 4}:
            raise ValueError(f"model {number + 1}: a polygon of neither three nor four corners")
        total, at, made = CORNERS_MOST * polygon_count, 0, []
        of_points = struct.unpack_from(f"<{total}H", rom, CORNERS + 2 * corners)
        of_places = struct.unpack_from(f"<{total}H", rom, TEX_CORNERS + 2 * corners)
        used = sum(sizes)
        if max(of_points[:used]) >= point_count or max(of_places[:used]) >= place_count:
            raise ValueError(f"model {number + 1}: a corner is out of the model")
        for size in sizes:
            made.append(tuple(zip(of_points[at:at + size], of_places[at:at + size])))
            at += size
        models.append(Model([struct.unpack_from("<3h", rom, POINTS + 6 * (points + k)) for k in range(point_count)],
                            [struct.unpack_from("<2H", rom, TEX_POINTS + 4 * (places + k))
                             for k in range(place_count)], made, (of_points[used:], of_places[used:])))
        points, places, polygons = points + point_count, places + place_count, polygons + polygon_count
    return models


# --- The OBJ files -------------------------------------------------------------------

LEFT = ("corners", "places")


def file_name(number: int, name: str) -> str:
    return f"{number:02}_{name}.obj"


def write_obj(model: Model, name: str, number: int) -> str:
    def share(value: int) -> str:
        return f"{value / UNIT:.15f}".rstrip("0").rstrip(".")

    lines = [f"mtllib {MATERIALS}", f"o {name}"]
    lines += [f"v {x} {-y} {-z}" for x, y, z in model.points]
    lines += [f"vt {share(u)} {share(UNIT - v)}" for u, v in model.places]
    if number in PICTURES:
        lines.append(f"usemtl picture_{PICTURES[number]:04}")
    lines += ["f " + " ".join(f"{point + 1}/{place + 1}" for point, place in polygon) for polygon in model.polygons]
    lines += [f"# left {what}" + "".join(f" {value}" for value in values)
              for what, values in zip(LEFT, model.left) if any(values)]
    return "\n".join(lines) + "\n"


def write_materials() -> str:
    return "".join(f"newmtl picture_{number:04}\nKd 1 1 1\nmap_Kd ../pictures/world/{number:04}.png\n\n"
                   for number in sorted(set(PICTURES.values())))


def read_obj(text: str, where: str) -> Model:
    """A model from an OBJ file, the cartridge's or an editor's: normals, groups and
    materials are passed over."""
    points: list[tuple[int, ...]] = []
    places: list[tuple[int, ...]] = []
    polygons = []
    left = {}
    for number, line in enumerate(text.replace("\\\n", " ").splitlines(), 1):
        kind, *cells = line.split("#")[0].split() or [""]
        if line.startswith("# left "):
            kind, *cells = line.split()[1:]
        here = f"{where}, line {number}"
        try:
            if kind == "v":
                x, y, z = (round(float(cell)) for cell in cells[:3])
                points.append((x, -y, -z))
            elif kind == "vt":
                u, v = (round(float(cell) * UNIT) for cell in cells[:2])
                # The last step is 32,767: the right and bottom edges of a picture.
                places.append((min(u, UNIT - 1) if u <= UNIT else u, min(UNIT - v, UNIT - 1) if v >= 0 else UNIT - v))
            elif kind == "f":
                corners = []
                for cell in cells:
                    point, place = (int(part) for part in cell.split("/")[:2])
                    corners.append((point - 1 if point > 0 else len(points) + point,
                                    place - 1 if place > 0 else len(places) + place))
                polygons.append((here, tuple(corners)))
            elif kind == "left":
                left[cells[0]] = tuple(int(cell) for cell in cells[1:])
        except ValueError:
            raise ValueError(f"{here}: '{line.strip()}' cannot be read; a corner is a point and a place "
                             "in the picture, as 1/1") from None
    for what, values, low, high in (("point", points, -32768, 32767), ("place in the picture", places, 0, UNIT - 1)):
        for k, value in enumerate(values, 1):
            if not all(low <= part <= high for part in value):
                raise ValueError(f"{where}: {what} {k} is too far")
    for here, corners in polygons:
        if len(corners) not in (3, 4):
            raise ValueError(f"{here}: a polygon has three or four corners, not {len(corners)}")
        if not all(0 <= point < len(points) and 0 <= place < len(places) for point, place in corners):
            raise ValueError(f"{here}: there is no such point or place before it")
    if not polygons:
        raise ValueError(f"{where}: there is no polygon")
    if len(points) > MOST_POINTS:
        raise ValueError(f"{where}: {len(points)} points, and the game has room for {MOST_POINTS}")
    made = [corners for _here, corners in polygons]
    nothing = (0,) * room_left(made)              # also what a file with other polygons has
    kept = [left.get(what, nothing) for what in LEFT]
    return Model(points, places, made, tuple(values if len(values) == len(nothing) else nothing for values in kept))


# --- The lists the C source includes -------------------------------------------------

def numbers(values: tuple[int, ...] | list[int]) -> str:
    """Numbers as rows of C, sixteen a row."""
    return "".join("    " + " ".join(f"{value}," for value in values[k:k + 16]) + "\n"
                   for k in range(0, len(values), 16))


def includes_of(models: list[Model], names: list[str]) -> dict[str, str]:
    """The six lists by file name, each as long as the cartridge's."""
    totals = totals_of(models)
    for what, mine, most in zip(("points", "places in the pictures", "polygons"), totals, CARTRIDGE):
        if mine > most:
            raise ValueError(f"the models have {mine} {what} together, and there is room for {most}")
    files = {name: [] for name in ("models", "points", "corners", "tex_corners", "tex_points", "sizes")}
    points = places = polygons = 0
    for number, (model, name) in enumerate(zip(models, names), 1):
        title = f"    /* {number}, {name} */\n"
        here = totals_of([model])
        files["models"].append(
            f"{title}    MODEL({points}, {places}, {polygons}, "
            f"{here.points}, {here.places}, {here.polygons}),\n")
        files["points"].append(title + "".join(f"    {x}, {y}, {z},\n" for x, y, z in model.points))
        files["tex_points"].append(title + "".join(f"    {{ {u}, {v} }},\n" for u, v in model.places))
        for k, file in enumerate(("corners", "tex_corners")):
            files[file].append(title + "".join("    " + " ".join(f"{corner[k]}," for corner in polygon) + "\n"
                                               for polygon in model.polygons) + numbers(model.left[k]))
        files["sizes"].append(title + numbers([len(polygon) for polygon in model.polygons]))
        points, places, polygons = points + here.points, places + here.places, polygons + here.polygons
    for file, row, left in (("points", "    0, 0, 0,\n", CARTRIDGE.points - points),
                            ("tex_points", "    { 0, 0 },\n", CARTRIDGE.places - places),
                            ("corners", "    0,\n", CORNERS_MOST * (CARTRIDGE.polygons - polygons)),
                            ("tex_corners", "    0,\n", CORNERS_MOST * (CARTRIDGE.polygons - polygons)),
                            ("sizes", "    0,\n", CARTRIDGE.polygons - polygons)):
        files[file].append(row * left)
    return {f"models/{name}.inc": "".join(parts) for name, parts in files.items()}


def write_files(files: dict[str, str], folder: Path) -> None:
    for name, content in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="ascii", newline="\n")


def stamp(rom: bytes) -> str:
    """What the lists come from: the cartridge, this script and the names."""
    return hashlib.sha256(hashlib.sha256(rom).digest() + Path(__file__).read_bytes()
                          + NAMES.read_bytes()).hexdigest() + "\n"


def prepare(rom: bytes, folder: Path = LISTS) -> None:
    """The cartridge's own lists, through the OBJ files; made once for a cartridge and a script."""
    made_from = stamp(rom)
    if (folder / STAMP).is_file() and (folder / STAMP).read_text(encoding="ascii") == made_from:
        return
    shutil.rmtree(folder, ignore_errors=True)
    names = read_names(NAMES.read_text(encoding="utf-8"))
    files = {file_name(number, name): write_obj(model, name, number)
             for number, (model, name) in enumerate(zip(read_models(rom), names), 1)}
    write_files({**files, MATERIALS: write_materials()}, folder)
    write_files(includes_of([read_obj(text, name) for name, text in files.items()], names), folder)
    (folder / STAMP).write_text(made_from, encoding="ascii", newline="\n")


def prepare_edited(rom: bytes, edited: Path = EDITED, folder: Path = LISTS) -> list[str]:
    """The lists of a modified cartridge put in their place; gives the files that were changed.

    Their stamp is taken away, so the next ``prepare`` brings the cartridge's own back."""
    prepare(rom, folder)
    names = read_names(NAMES.read_text(encoding="utf-8"))
    changed, models = [], []
    for number, name in enumerate(names, 1):
        file = file_name(number, name)
        model = read_obj((folder / file).read_text(encoding="ascii"), file)
        if (edited / file).is_file():
            mine = read_obj((edited / file).read_text(encoding="utf-8-sig"), file)
            if mine != model:
                changed.append(file)
                model = mine
        models.append(model)
    if changed:
        lists = includes_of(models, names)
        (folder / STAMP).unlink()
        write_files(lists, folder)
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
    args.output.mkdir(parents=True, exist_ok=True)
    kept = wrote = 0
    for source in sorted([*LISTS.glob("*.obj"), LISTS / MATERIALS]):
        path = args.output / source.name
        if path.exists() and not args.force:
            kept += 1
            continue
        shutil.copyfile(source, path)
        wrote += 1
    print(f"{wrote} files written to {args.output}, {kept} kept")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
