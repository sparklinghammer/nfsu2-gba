r"""A race's results as the cars leave them: ``Race_GatherResults`` and the wins and losses it leads to.

When ``Race_RunFrame`` answers 0 (``main_loop.c``, ``MAIN_RUN_RACE``) and the race is not lost (``RACE_UNWON``:
phases 7 to 10), ``Race_GatherResults`` (``race_results.c``) fills ``gRaceResults`` (``0x03005820``, ``struct
CarResults``) from each racing car: a car past its line (state ``ENTITY_FINISHED``, or ``ENTITY_OUT`` of a lap
knock-out) gives its ``result`` in hundredths (``frames * 100 / 60``) as its first time and its ``bestLap`` as its
second; in a lap knock-out the first is its ``lapsLeft``; a car still racing first has its time forecast over the
whole race (``RaceTime_ForecastWhole``, ``race_time.c``): what it has run of ``gRaceLaps`` laps of the lap's
length, the time so far scaled to the rest (in 64 bits, at most ``0x57E3F`` frames), its best lap the forecast
over the laps when better or none yet. Each row's car is its index. Then, outside a link race, while another car
has the player's first time, the player's is one less. ``Results_SortColumn`` and ``Results_CopyCars`` follow,
and the results screens sort the copy (``gResultsCopy``) again and again as they draw it.

The main loop then counts, for a race outside the career and the free run, a win (``Career_TestWin``: not lost,
and first by time, or the drift's own test) or a loss in PLAYER STATS; a lost race is a loss.

Pure functions, no emulator; ``probe_race_camera.py`` (``results_apart``) compares them with the game.
"""

from __future__ import annotations

from dataclasses import dataclass

ENTITY_FINISHED, ENTITY_OUT = 2, 4
LONGEST = 0x57E3F


def s32(value: int) -> int:
    return ((value + (1 << 31)) % (1 << 32)) - (1 << 31)


def hundredths(frames: int) -> int:
    """Time_ToHundredths: frames in hundredths of a second, the product kept in 32 bits and divided as C does
    (a best lap of 0x7FFFFFFF, none, wraps)."""
    value = s32(s32(frames) * 100)
    return int(value / 60)


@dataclass(frozen=True)
class Car:
    state: int
    laps_left: int
    lap_distance: int
    best_lap: int
    lap_start: int
    result: int


def forecast_whole(car: Car, lap: int, laps: int, time: int) -> Car:
    """RaceTime_ForecastWhole: the car's result and best lap forecast from what it has run at ``time``."""
    if lap <= 0 or laps <= 0:
        raise ValueError("a lap's length and the laps are positive")
    whole = lap * laps
    run = lap * (laps - car.laps_left) + car.lap_distance
    left = whole - run if whole - run > 0 else 1
    run = run if run > 0 else 1
    estimate = int(left * time / run) + time
    estimate = ((estimate + (1 << 63)) % (1 << 64)) - (1 << 63)          # s64
    if not 0 <= estimate - 1 <= LONGEST - 1:
        estimate = LONGEST
    best = int(estimate / laps) & 0xFFFFFFFF
    best_lap = best if best < car.best_lap or car.best_lap == 0 else car.best_lap
    return Car(car.state, car.laps_left, car.lap_distance, best_lap, car.lap_start, estimate)


def gather(cars: list[Car], lap: int, laps: int, race_frames: int, knock_out: bool, results_car: int,
           linked: bool = False) -> tuple[list[int], list[int]]:
    """Race_GatherResults: each car's first and second times (or laps left)."""
    if not 1 <= len(cars) <= 4 or not 0 <= results_car < len(cars):
        raise ValueError("one to four cars, the results' car among them")
    first, second = [], []
    for car in cars:
        if car.state in (ENTITY_FINISHED, ENTITY_OUT) or knock_out:
            first.append(car.laps_left if knock_out else hundredths(car.result))
        else:
            car = forecast_whole(car, lap, laps, race_frames)
            first.append(hundredths(car.result))
        second.append(hundredths(car.best_lap))
    if not linked:
        again = True
        while again:
            again = False
            for number in range(len(cars)):
                if number != results_car and first[number] == first[results_car]:
                    first[results_car] = first[number] - 1
                    again = True
                    break
    return first, second


def first_by_time(first: list[int], results_car: int) -> bool:
    """Whether the player's first time is the lowest (the win test outside a drift)."""
    return all(first[results_car] < time for number, time in enumerate(first) if number != results_car)


SORT_FIRST, SORT_SECOND, SORT_POINTS, SORT_MIXED, SORT_SECOND_TOO, SORT_ORDER = 0x02, 0x04, 0x08, 0x10, 0x20, 0x40
COLUMNS = ("drivenCars", "cars", "points", "order", "second", "first")
SIGNED = {"points": "b", "second": "i", "first": "i"}
SWAP_ORDER = ("second", "drivenCars", "cars", "points", "first", "order")


def unpack(block: bytes) -> dict[str, list[int]]:
    """A ``struct CarResults`` (48 bytes) as its six columns of four."""
    if len(block) != 48:
        raise ValueError("a block of results is 48 bytes")
    import struct
    rows = {}
    for at, name in zip((0, 4, 8, 12, 16, 32), COLUMNS):
        kind = SIGNED.get(name, "B")
        rows[name] = list(struct.unpack_from(f"<4{kind}", block, at))
    return rows


def separate_places(rows: dict[str, list[int]], cars: int) -> None:
    """Results_SeparatePlaces: while two rows share a first time, the later one is moved one on."""
    moved = True
    while moved:
        moved = False
        for i in range(cars - 1):
            for j in range(i + 1, cars):
                if rows["first"][i] == rows["first"][j]:
                    rows["first"][j] = s32(rows["first"][i] + 1)
                    moved = True


def sort_column(rows: dict[str, list[int]], cars: int, column: int, largest_first: bool) -> dict[str, list[int]]:
    """Results_SortColumn: the places separated, then an exchange sort trying every pair (i, j) both ways, the
    rows swapped whole (Results_SwapRows) when row j is the smaller (``largest_first``) or the larger: the
    largest or the smallest first."""
    return sort_steps(rows, cars, column, largest_first)[-1]


def sort_steps(rows: dict[str, list[int]], cars: int, column: int,
               largest_first: bool) -> list[dict[str, list[int]]]:
    """The copy as Results_SortColumn leaves it after separating the places, and after each row of each column
    a swap writes (Results_SwapRows: second, drivenCars, cars, points, first, order, each row j then row i): what
    a reading made while the sort runs can find."""
    if not 1 <= cars <= 4:
        raise ValueError("one to four cars")
    rows = {name: list(values) for name, values in rows.items()}
    separate_places(rows, cars)
    steps = [{name: list(values) for name, values in rows.items()}]
    if largest_first:
        name = {SORT_SECOND: "second", SORT_SECOND_TOO: "second", SORT_FIRST: "first", SORT_POINTS: "points",
                SORT_MIXED: "points", SORT_ORDER: "order"}.get(column)
    else:
        name = {SORT_SECOND: "second", SORT_SECOND_TOO: "second", SORT_FIRST: "first", SORT_MIXED: "first",
                SORT_POINTS: "points", SORT_ORDER: "order"}.get(column)
    if name is None:
        return steps
    for i in range(cars):
        for j in range(cars):
            a, b = rows[name][j], rows[name][i]
            if (a < b) if largest_first else (a > b):
                for moved in SWAP_ORDER:                    # Results_SwapRows(j, i): row j, then row i
                    values = rows[moved]
                    kept = values[j]
                    values[j] = values[i]
                    steps.append({name: list(values) for name, values in rows.items()})
                    values[i] = kept
                    steps.append({name: list(values) for name, values in rows.items()})
    return steps


def copy_cars(results: dict[str, list[int]], copy: dict[str, list[int]], cars: int) -> dict[str, list[int]]:
    """Results_CopyCars: each car's row of the results over the copy, its points left as they were."""
    copy = {name: list(values) for name, values in copy.items()}
    for name in ("drivenCars", "first", "second", "cars", "order"):
        copy[name][:cars] = results[name][:cars]
    return copy


# gRecords: 108 words, the drifts' best scores by circuit, the best times by track, then a record an event.
RECORDS_SECOND, RECORDS_EVENTS, RECORD_COUNT = 12, 28, 108
CIRCUIT_SLOTS = (0, 2, 1, 3, 12, 11, 4, 5, 9, 6, 8, 10, 13, 7, 15, 14)      # sCircuitRecordSlots
FIRST_EVENTS = (0, 15, 30, 45, 65)                                          # sModeEvents, by career mode
RECORD_MUSIC = 8


@dataclass(frozen=True)
class Run:
    """What Results_CheckRecords reads of the race: its kind, its place in the tables, the player's figures."""
    drift: bool
    knock_out: bool
    career: bool                # gContext->careerRace
    event: int                  # gContext->eventIndex, the circuit's row in the drifts' scores
    circuit: int                # gCircuitRecord, from 1, two a track
    career_mode: int            # gCareerMode
    career_event: int           # gEventIndex
    score: int                  # gRaceScore
    first: int                  # the player's times in the copy sorted by order, in hundredths
    second: int
    player_row: int             # Results_FindPlayerRow: its row by first time
    knock_out_finish: int       # gContext->knockOutFinish of the player, in frames
    won: bool                   # Career_TestWin


def record_slots(run: Run) -> list[int]:
    """The words of gRecords the race is compared with, in the order it is."""
    if run.drift:
        slots = [] if run.career else [run.event]
    else:
        if not 1 <= run.circuit <= 2 * len(CIRCUIT_SLOTS):
            raise ValueError(f"there is no circuit record {run.circuit}")
        slots = [CIRCUIT_SLOTS[(run.circuit - 1) >> 1] + RECORDS_SECOND]
    if run.career:
        if not 0 <= run.career_mode < len(FIRST_EVENTS):
            raise ValueError(f"there is no career mode {run.career_mode}")
        slots.append(FIRST_EVENTS[run.career_mode] + run.career_event + RECORDS_EVENTS)
    return slots


def check_records(records: list[int], run: Run) -> tuple[list[int], bool]:
    """Results_CheckRecords: the records after the race and whether one is beaten (music 8 is then asked for).

    A drift's score must be above its record; any other race's best lap (``second``) must be under the track's,
    in a lap knock-out only when the player is first. In a career event the event's record is then compared with
    the score or the race's time: in a lap knock-out the time the player finished at, if the race is won."""
    if len(records) != RECORD_COUNT:
        raise ValueError(f"{RECORD_COUNT} records")
    records, beaten = list(records), False
    for slot in record_slots(run):
        if run.drift:
            value, better = run.score, run.score > records[slot]
        elif slot < RECORDS_EVENTS:
            value = run.second
            better = (not run.knock_out or run.player_row == 0) and value < records[slot]
        else:
            value = hundredths(run.knock_out_finish) if run.knock_out else run.first
            better = (not run.knock_out or run.won) and value < records[slot]
        if better:
            records[slot], beaten = value, True
    return records, beaten
