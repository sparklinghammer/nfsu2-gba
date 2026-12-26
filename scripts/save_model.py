r"""The save's 504 bytes worked out from the profile in memory, and the profile a reading of them gives back.

``Save_Pack`` (``save_parse.c``) packs the profile into the image ``Save_Write`` sends to the EEPROM, and
``Save_Parse`` puts an image back into the profile when the console is switched on. Both are here as one list of
bit fields (``LAYOUT``), the places read from the C's structures: ``struct ProfileHeader`` (``global.h``), ``struct
SaveCar`` and ``struct SaveImage`` (``save_parse.c``) and ``struct RecordsBlock`` (``save_records.c``).

The image holds less than the profile:

- a time is kept in minutes and whole seconds, its hundredths dropped, and its minutes in two bits (the first four
  tracks' best laps, the fifteen drags) or three (the others);
- a drift's score, and a mini-game's best, is kept in 16 bits, the points in 10, the rewards' flags in 5;
- two of the ten counters of PLAYER STATS are not kept, and nothing of the underground mode is;
- a bit no field holds is 0, the heap's block being cleared, but for the header's three: the header is copied whole.

A career's race is saved twice (``after_race``). ``Results_Open`` saves as the results screen opens, once the records
are compared: the stats and the records are then the race's, the career still the one before. On the screen's first
frame ``Career_RecordResults`` saves again when the next event of a list is won, *before* it counts the win: the
image lacks that win until something else saves. A loss is counted and not saved.

Pure functions, no emulator; ``probe_saved_race.py`` compares them with the game's chip.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field, replace

import career_model
import results_model
import stats_model

IMAGE_BYTES, SUM_AT, SUM_KEY, BLOCK_BYTES = 504, 500, 0xBADDC0DE, 8
CARS, LOOKS, PACKAGES, NIBBLES, GATES = 18, 11, 38, 38, 16
MINUTE, SECOND = 6000, 100
STAT_WINS, STAT_LOSSES = 5, 6
# The counters kept, in the header's order (save_header.c): distance, collisions, nitrous, rubber, wins, losses,
# fastest speed and best jump. STAT_UNKNOWN_7 and STAT_RIDE_STYLE are not.
KEPT_STATS = (stats_model.STAT_DISTANCE, stats_model.STAT_COLLISIONS, stats_model.STAT_NITROUS,
              stats_model.STAT_RUBBER, STAT_WINS, STAT_LOSSES, stats_model.STAT_FASTEST, stats_model.STAT_BEST_JUMP)
DRIFT_SCORES = range(results_model.RECORDS_EVENTS + 15, results_model.RECORDS_EVENTS + 30)
# The bits a car's packages take, from its byte 6: (bit, width) by package level, in Save_Pack's order.
BONUSES = {7: 0, 3: 1, 11: 2, 15: 3, 18: 4, 22: 5, 26: 6, 30: 7}        # package level: bit of byte 9
FLAGS = {34: 0, 37: 1}                                                  # package level: bit of byte 14
EXTRAS = {32: 0, 33: 1, 35: 2, 36: 3}                                   # package level: pair of byte 13
LOOK_BITS = (4, 4, 3, 5, 5, 6, 6, 6, 3, 3, 3)
HEADER_AT, CARS_AT, CAR_BYTES, SETTINGS_AT, RECORDS_AT, BESTS_AT = 0, 0x40, 15, 0x14E, 0x158, 0x1EC
NEW_GATES = 0, 3, 6, 14         # Main Street's drag, the docks' drift, City Hall and Freeway
NEW_RECORDS_NEXT, NEW_RECORDS_EVENTS, NEW_PAINTS = 0x77BA54, 0x77BAC4, 0x77C73D     # file offsets


@dataclass(frozen=True)
class Profile:
    """What the save keeps, as the game holds it in memory."""
    loader_flag: int
    career_done: int
    parts_progress: int
    car_progress: int
    points: int
    owned_cars: int
    games_unlocked: int
    reward_flags: int
    games_spent: int
    career_started: int
    current_car: int
    music: int
    effects: int
    hud: int
    metric: int
    camera: int
    language: int
    action_cam: int
    race_music: int
    transmission: int
    spare: tuple[int, int]                  # the header's bits no field holds: bits 30-31 of byte 36, 7 of byte 41
    name: tuple[int, ...]
    nibbles: tuple[int, ...]
    gates: tuple[int, ...]
    stats: tuple[int, ...]
    events_done: tuple[int, ...]
    looks: tuple[tuple[int, ...], ...] = field(repr=False)
    packages: tuple[tuple[int, ...], ...] = field(repr=False)
    records: tuple[int, ...] = field(repr=False)
    bests: tuple[int, ...]                  # the engine, the nitrous, the dyno, the pressure

    def __post_init__(self) -> None:
        sizes = {"spare": 2, "name": 8, "nibbles": NIBBLES, "gates": GATES, "stats": stats_model.STAT_COUNT,
                 "events_done": career_model.MODES, "looks": CARS, "packages": CARS,
                 "records": results_model.RECORD_COUNT, "bests": 4}
        for name, size in sizes.items():
            if len(getattr(self, name)) != size:
                raise ValueError(f"{name}: {size} values")
        if any(len(car) != LOOKS for car in self.looks) or any(len(car) != PACKAGES for car in self.packages):
            raise ValueError(f"a car has {LOOKS} looks and {PACKAGES} package levels")
        if min(self.records) < 0:
            raise ValueError("a record is not negative")


Place = tuple[str, tuple[int, ...], int, int]               # the field, its indices, its first bit, its width


def package_bits() -> dict[int, tuple[int, int]]:
    """Each of a car's 38 package levels: its first bit in the car's fifteen bytes, and its width."""
    places, part = {}, 0
    for level in range(PACKAGES):
        if level in BONUSES:
            places[level] = 72 + BONUSES[level], 1
        elif level in FLAGS:
            places[level] = 112 + FLAGS[level], 1
        elif level in EXTRAS:
            places[level] = 104 + 2 * EXTRAS[level], 2
        else:
            places[level] = (48 if part < 12 else 56) + 2 * part, 2
            part += 1
    return places


def layout() -> list[Place]:
    """Every field of the image but the records' times and the sum."""
    places: list[Place] = [
        ("loader_flag", (), 0, 1), ("career_done", (), 1, 1), ("parts_progress", (), 2, 7), ("car_progress", (), 9, 7),
        ("points", (), 16, 10), ("owned_cars", (), 26, 18), ("games_unlocked", (), 44, 4), ("reward_flags", (), 48, 5),
        ("games_spent", (), 53, 10), ("career_started", (), 63, 1), ("spare", (0,), 318, 2), ("spare", (1,), 335, 1),
        ("gates", (15,), 464, 3), ("current_car", (), 467, 5)]
    places += [("name", (k,), 64 + 8 * k, 8) for k in range(8)]
    places += [("nibbles", (k,), 128 + 32 * (k // 8) + 28 - 4 * (k % 8), 4) for k in range(NIBBLES)]
    places += [("gates", (k,), (288 if k < 10 else 290) + 3 * k, 3) for k in range(15)]
    places += [("stats", (stat,), 336 + 16 * k, 16) for k, stat in enumerate(KEPT_STATS)]
    places += [("events_done", (k,), 472 + 8 * k, 8) for k in range(career_model.MODES)]
    for car in range(CARS):
        at = 8 * (CARS_AT + CAR_BYTES * car)
        for look, bits in enumerate(LOOK_BITS):
            places.append(("looks", (car, look), at + sum(LOOK_BITS[:look]), bits))
        places += [("packages", (car, level), at + bit, bits) for level, (bit, bits) in package_bits().items()]
    at = 8 * SETTINGS_AT
    places += [("music", (), at, 4), ("effects", (), at + 4, 4), ("hud", (), at + 8, 1), ("metric", (), at + 9, 1),
               ("camera", (), at + 10, 1), ("language", (), at + 11, 3), ("action_cam", (), at + 14, 1),
               ("race_music", (), at + 16, 8), ("transmission", (), at + 24, 8)]
    places += [("bests", (k,), 8 * (BESTS_AT + 2 * slot), 16) for slot, k in enumerate((0, 1, 2, 3))]
    at = 8 * RECORDS_AT
    places += [("records", (k,), at + 16 * k, 16) for k in range(results_model.RECORDS_SECOND)]
    places += [("records", (k,), at + 8 * 0x2E + 16 * n, 16) for n, k in enumerate(DRIFT_SCORES)]
    return places


def time_places() -> dict[int, tuple[int, int, int]]:
    """Each record kept as a time: the first bit of its minutes in the image, their width, and its seconds' bit."""
    second = results_model.RECORDS_SECOND
    minutes = {0: 222, 1: 254, 2: 286, 3: 318, 12: 320, 13: 323, 14: 326, 15: 329}
    minutes |= {k: 294 + 3 * (k - 4) for k in range(4, 10)} | {10: 312, 11: 315}
    seconds = {0: 268, 1: 274, 2: 280, 3: 288, 14: 256, 15: 262}
    seconds |= {k: 192 + 6 * (k - 4) for k in range(4, 9)} | {k: 224 + 6 * (k - 9) for k in range(9, 14)}
    places = {second + k: (minutes[k], 2 if k < 4 else 3, seconds[k]) for k in range(16)}
    events = results_model.RECORDS_EVENTS
    for k in range(15):
        places[events + k] = 336 + 2 * k, 2, 608 + 32 * (k // 5) + 6 * (k % 5)
    for k in range(50):
        places[events + 30 + k] = 704 + 32 * (k // 10) + 3 * (k % 10), 3, 864 + 32 * (k // 5) + 6 * (k % 5)
    return {slot: (8 * RECORDS_AT + at, width, 8 * RECORDS_AT + then) for slot, (at, width, then) in places.items()}


LAYOUT, TIMES = layout(), time_places()


def checksum(image: bytes) -> int:
    """The sum of the bytes before it, plus the key."""
    return (sum(image[:SUM_AT]) + SUM_KEY) & 0xFFFFFFFF


def valid(image: bytes) -> bool:
    """Whether ``Save_Load`` takes the image: its length and its sum."""
    return len(image) == IMAGE_BYTES and struct.unpack_from("<I", image, SUM_AT)[0] == checksum(image)


def pack(profile: Profile) -> bytes:
    """Save_Pack: the image of a profile, each value cut to its field's bits."""
    bits = 0
    for name, indices, at, width in LAYOUT:
        value = getattr(profile, name)
        for index in indices:
            value = value[index]
        if name == "camera":
            value = not value                       # kept the other way round
        bits |= (int(value) & (1 << width) - 1) << at
    for slot, (minutes, width, seconds) in TIMES.items():
        time = profile.records[slot]
        bits |= (time // MINUTE & (1 << width) - 1) << minutes
        bits |= time % MINUTE // SECOND << seconds
    image = bits.to_bytes(IMAGE_BYTES, "little")[:SUM_AT]
    return image + struct.pack("<I", checksum(image))


def unpack(image: bytes, unknown: int = 0) -> Profile:
    """Save_Parse: the profile an image gives back. A counter the image does not hold is ``unknown``, the game
    leaving the one in memory."""
    if not valid(image):
        raise ValueError("not a save: its length or its sum is wrong")
    bits = int.from_bytes(image, "little")
    single: dict[str, int] = {}
    many = {"spare": [0] * 2, "name": [0] * 8, "nibbles": [0] * NIBBLES, "gates": [0] * GATES,
            "stats": [unknown] * stats_model.STAT_COUNT, "events_done": [0] * career_model.MODES, "bests": [0] * 4,
            "records": [0] * results_model.RECORD_COUNT}
    cars = {"looks": [[0] * LOOKS for _ in range(CARS)], "packages": [[0] * PACKAGES for _ in range(CARS)]}
    for name, indices, at, width in LAYOUT:
        value = bits >> at & (1 << width) - 1
        if not indices:
            single[name] = int(not value) if name == "camera" else value
        elif len(indices) == 1:
            many[name][indices[0]] = value
        else:
            cars[name][indices[0]][indices[1]] = value
    for slot, (minutes, width, seconds) in TIMES.items():
        many["records"][slot] = ((bits >> minutes & (1 << width) - 1) * MINUTE + (bits >> seconds & 0x3F) * SECOND)
    return Profile(**single, **{name: tuple(values) for name, values in many.items()},
                   **{name: tuple(map(tuple, values)) for name, values in cars.items()})


def new_profile(rom: bytes, language: int = 0) -> Profile:
    """Profile_Reset and what ``Save_Load`` adds: the profile of a cartridge whose chip holds no save."""
    if len(rom) < NEW_PAINTS + CARS:
        raise ValueError("the cartridge is too short for the new profile's tables")
    records = ((0,) * results_model.RECORDS_SECOND + struct.unpack_from("<16i", rom, NEW_RECORDS_NEXT)
               + struct.unpack_from(f"<{career_model.EVENTS}i", rom, NEW_RECORDS_EVENTS))
    return Profile(
        loader_flag=0, career_done=0, parts_progress=0, car_progress=0, points=10, owned_cars=0, games_unlocked=1,
        reward_flags=0xF, games_spent=0, career_started=0, current_car=6, music=4, effects=8, hud=1,
        metric=int(language != 0), camera=0, language=language, action_cam=1, race_music=0, transmission=0,
        spare=(0, 0), name=(0,) * 8, nibbles=(0,) * NIBBLES,
        gates=tuple(int(gate in NEW_GATES) for gate in range(GATES)), stats=(0,) * stats_model.STAT_COUNT,
        events_done=(0, 0, 0, 0, career_model.NONE),
        looks=tuple(tuple(rom[NEW_PAINTS + car] if look == 6 else 0 for look in range(LOOKS)) for car in range(CARS)),
        packages=((0,) * PACKAGES,) * CARS, records=records, bests=(0,) * 4)


def after_race(profile: Profile, records: list[int], career: career_model.Career | None) -> list[bytes]:
    """The images saved once a race is over, in order: the results screen's as it opens, with the race's records,
    and, ``career`` being what a paid win leaves (``career_model.record_results``), the one it saves, its win not yet
    counted."""
    profile = replace(profile, records=tuple(records))
    images = [pack(profile)]
    if career is not None:
        images.append(pack(replace(
            profile, points=career.points, reward_flags=career.reward_flags, gates=career.gates,
            parts_progress=career.parts_progress, car_progress=career.car_progress, events_done=career.events_done,
            career_done=career.career_done)))
    return images


def half_written(before: bytes, after: bytes, read: bytes) -> bool:
    """Whether ``read`` is the chip while ``after`` is being written over ``before``: the first blocks of eight
    bytes the new ones, the others the old ones."""
    if not len(before) == len(after) == len(read) == IMAGE_BYTES:
        raise ValueError(f"an image is {IMAGE_BYTES} bytes")
    return any(read == after[:at] + before[at:] for at in range(0, IMAGE_BYTES + 1, BLOCK_BYTES))
