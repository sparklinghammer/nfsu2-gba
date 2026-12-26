r"""Save files: the ``.sav`` an emulator keeps, written from a readable JSON file and read back into one.

The file is the EEPROM's 512 bytes. Its first 63 blocks of eight hold the image ``Save_Pack`` makes
(``save_model.pack``), each block's bytes the other way round; the last block is written by nothing in the
cartridge: here it is the 0xFF of an erased chip, and a file read may hold anything there.

The JSON file holds every value the save keeps, by the names of ``save_model.Profile``: the settings, the career, the
statistics (``STATS``), each car's looks (``LOOKS``) and its 38 package levels, and the records. A time is written
``minutes:seconds``, which is all the save keeps of it.

Nothing is cut silently. Refused are a value past its field, a name that is not known or is missing, a file whose
sum is wrong or that sets a bit no field holds, and what the game never gives (``most``): a car, a look, a language, a
volume, a music, a gate or a count of events past the last one. The game does not check those, and stops on some: a
car past 17, a vinyl past 42 in the garage. What is allowed is not all likely: a look may be on before the career
opens it, or be one that this car cannot wear.

``--new`` is the file the game makes on an erased chip, once ``--language`` is chosen on its first screen.

Usage (PowerShell), from this project's root::

    $gbaPython -I scripts/save_file.py --rom $gbaRom --new --json output/save/new.json --sav output/save/new.sav
    $gbaPython -I scripts/save_file.py --read output/save/new.sav --json output/save/mine.json
    $gbaPython -I scripts/save_file.py --write output/save/mine.json --sav output/save/mine.sav

``probe_save_file.py`` compares the files it writes with those the game saves.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import results_model  # noqa: E402
import save_model  # noqa: E402

FILE_BYTES = 512
ERASED = b"\xFF" * (FILE_BYTES - save_model.IMAGE_BYTES)
# The highest value the game gives a field that can hold more: the last car, language, volume, race music and gearbox.
MOST = {"current_car": 17, "language": 3, "music": 8, "effects": 8, "race_music": 7, "transmission": 1}
LOOK_MOST = (12, 12, 6, 19, 18, 42, 47, 47, 6, 6, 6)        # garage_menu.c: sGarageFieldMaxLevels, 47 for a paint
GATE_MOST, EVENTS = 5, (15, 15, 15, 20, 15)                 # GATE_TOP; the career's lists
NO_EVENTS = 4, 255                                          # the last list, not yet open
STATS = ("distance", "collisions", "nitrous", "rubber", "wins", "losses", "fastest", "best_jump")
LOOKS = ("front_bumper", "rear_bumper", "side_skirt", "spoiler", "rims", "vinyl", "paint", "tint", "hood_scoop",
         "roof_scoop", "neon")
BESTS = ("engine_tuning", "nitrous_tuning", "dyno_run", "pressure_tuning")
SIMPLE = tuple(part.name for part in dataclasses.fields(save_model.Profile)
               if part.name not in ("name", "stats", "looks", "packages", "records", "bests"))
LISTS = ("spare", "nibbles", "gates", "events_done")
RECORDS = {"drift_scores": (0, 12), "drag_times": (12, 16), "circuit_times": (16, 28),
           "events": (results_model.RECORDS_EVENTS, results_model.RECORD_COUNT)}
KEYS = {"name", *SIMPLE, "stats", "cars", "records", "bests"}


def file_order(data: bytes) -> bytes:
    """Each block of eight the other way round; its own inverse."""
    size = save_model.BLOCK_BYTES
    return b"".join(data[at:at + size][::-1] for at in range(0, len(data), size))


def to_file(image: bytes) -> bytes:
    """The file of an image."""
    if len(image) != save_model.IMAGE_BYTES:
        raise ValueError(f"an image is {save_model.IMAGE_BYTES} bytes")
    return file_order(image) + ERASED


def from_file(data: bytes) -> bytes:
    """The image a file holds; one the game would refuse is refused."""
    if len(data) != FILE_BYTES:
        raise ValueError(f"a save file is {FILE_BYTES} bytes, not {len(data)}")
    image = file_order(data[:save_model.IMAGE_BYTES])
    if not save_model.valid(image):
        raise ValueError("the sum is wrong: the game would make a new profile over this save")
    return image


def most(name: str, indices: tuple[int, ...], width: int) -> int:
    """The highest value the game gives a field; its bits' own when nothing says less."""
    if name == "looks":
        return LOOK_MOST[indices[1]]
    if name == "gates":
        return GATE_MOST
    if name == "events_done":
        return EVENTS[indices[0]]
    return MOST.get(name, (1 << width) - 1)


def check(profile: save_model.Profile) -> save_model.Profile:
    """The profile, when the save keeps all of it and the game gives each of its values."""
    kept = save_model.unpack(save_model.pack(profile))
    stats = tuple(value if place in save_model.KEPT_STATS else 0 for place, value in enumerate(profile.stats))
    lost = [part.name for part in dataclasses.fields(profile)
            if getattr(kept, part.name) != (stats if part.name == "stats" else getattr(profile, part.name))]
    if lost:
        raise ValueError(f"the save cannot hold these values: {', '.join(lost)}")
    for name, indices, _, width in save_model.LAYOUT:
        value = getattr(profile, name)
        for index in indices:
            value = value[index]
        highest = most(name, indices, width)
        if value > highest and not (name == "events_done" and (*indices, value) == NO_EVENTS):
            where = f" of car {indices[0]}, {LOOKS[indices[1]]}" if name == "looks" else ""
            raise ValueError(f"{name}{where}: {highest} at most, not {value}")
    return profile


def write_time(value: int) -> str:
    minutes, rest = divmod(value, save_model.MINUTE)
    return f"{minutes}:{rest // save_model.SECOND:02}"


def read_time(text: object) -> int:
    match = re.fullmatch(r"([0-7]):([0-5][0-9])", text) if isinstance(text, str) else None
    if match is None:
        raise ValueError(f"a time is minutes:seconds, 7:59 at most, not {text!r}")
    return int(match[1]) * save_model.MINUTE + int(match[2]) * save_model.SECOND


def to_text(profile: save_model.Profile) -> dict:
    """The JSON file's content."""
    records = [write_time(value) if slot in save_model.TIMES else value for slot, value in enumerate(profile.records)]
    return {
        "name": bytes(profile.name).decode("latin-1").rstrip("\0"),
        **{name: list(value) if name in LISTS else value
           for name, value in ((name, getattr(profile, name)) for name in SIMPLE)},
        "stats": {name: profile.stats[place] for name, place in zip(STATS, save_model.KEPT_STATS)},
        "bests": dict(zip(BESTS, profile.bests)),
        "records": {name: records[first:end] for name, (first, end) in RECORDS.items()},
        "cars": [{"looks": dict(zip(LOOKS, looks)), "packages": list(packages)}
                 for looks, packages in zip(profile.looks, profile.packages)]}


def whole(value: object, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{where}: a whole number, not {value!r}")
    return value


def numbers(value: object, where: str) -> tuple[int, ...]:
    if not isinstance(value, list):
        raise ValueError(f"{where}: a list")
    return tuple(whole(one, where) for one in value)


def named(value: object, names: tuple[str, ...], where: str) -> tuple:
    """A table's values in the order of ``names``, each there once and no other."""
    if not isinstance(value, dict) or set(value) != set(names):
        raise ValueError(f"{where}: exactly {', '.join(names)}")
    return tuple(value[name] for name in names)


def from_text(told: object) -> save_model.Profile:
    """The profile a JSON file's content gives."""
    if not isinstance(told, dict) or set(told) != KEYS:
        given = set(told) if isinstance(told, dict) else set()
        raise ValueError(f"missing: {sorted(KEYS - given)}; not known: {sorted(given - KEYS)}")
    if not isinstance(told["name"], str) or any(ord(letter) > 0xFF for letter in told["name"]):
        raise ValueError("name: eight letters at most, each of one byte")
    stats = [0] * save_model.stats_model.STAT_COUNT
    for place, value in zip(save_model.KEPT_STATS, named(told["stats"], STATS, "stats")):
        stats[place] = whole(value, "stats")
    records: list[int] = []
    for name, group in zip(RECORDS, named(told["records"], tuple(RECORDS), "records")):
        first, end = RECORDS[name]
        if not isinstance(group, list) or len(group) != end - first:
            raise ValueError(f"records, {name}: {end - first} values")
        records += [read_time(value) if slot in save_model.TIMES else whole(value, f"records, {name}")
                    for slot, value in enumerate(group, first)]
    if not isinstance(told["cars"], list):
        raise ValueError("cars: a list")
    cars = [named(car, ("looks", "packages"), "a car") for car in told["cars"]]
    return check(save_model.Profile(
        **{name: numbers(told[name], name) if name in LISTS else whole(told[name], name) for name in SIMPLE},
        name=tuple(told["name"].encode("latin-1").ljust(8, b"\0")), stats=tuple(stats), records=tuple(records),
        bests=numbers(list(named(told["bests"], BESTS, "bests")), "bests"),
        looks=tuple(numbers(list(named(looks, LOOKS, "looks")), "looks") for looks, _ in cars),
        packages=tuple(numbers(packages, "packages") for _, packages in cars)))


def new(rom: bytes, language: int = 0) -> save_model.Profile:
    """The profile of an erased chip, once the language is chosen: it is made before, in English, miles and all."""
    return check(dataclasses.replace(save_model.new_profile(rom), language=language))


def write(told: object) -> bytes:
    """The save file of a JSON file's content."""
    return to_file(save_model.pack(from_text(told)))


def read(data: bytes) -> dict:
    """The JSON file's content of a save file; written again it gives the same 504 bytes, or this refuses."""
    image = from_file(data)
    profile = save_model.unpack(image)
    if save_model.pack(profile) != image:
        raise ValueError("the save sets a bit that no field holds, or a time past 59 seconds")
    return to_text(check(profile))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--new", action="store_true", help="the profile the game makes on an erased chip")
    source.add_argument("--read", type=Path, metavar="SAV")
    source.add_argument("--write", type=Path, metavar="JSON")
    parser.add_argument("--rom", type=Path, help="the cartridge, for --new")
    parser.add_argument("--language", type=int, default=0, help="for --new: 0 English, 1 French, 2 Italian, 3 German")
    parser.add_argument("--json", type=Path, help="where to write the readable file")
    parser.add_argument("--sav", type=Path, help="where to write the save file")
    args = parser.parse_args(argv)
    if args.json is None and args.sav is None:
        parser.error("say where to write: --json, --sav or both")
    try:
        if args.new:
            if args.rom is None:
                parser.error("--new reads the cartridge: give --rom")
            told = to_text(new(args.rom.read_bytes(), args.language))
        else:
            told = (read(args.read.read_bytes()) if args.read
                    else json.loads(args.write.read_text(encoding="utf-8")))
        data = write(told)
    except ValueError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 1
    for path, content in ((args.json, (json.dumps(told, indent=1) + "\n").encode()), (args.sav, data)):
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            print(f"{path}: {len(content)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
