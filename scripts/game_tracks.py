r"""The game's cities and tracks: as tables to edit, and as the lists the C sources include.

The plans of the four cities and what each track adds to its city are the game's own and
are not published: ``src/data/city_plans.c`` and ``src/data/track_lists.c`` include them
from ``build/tracks/``, where the identical build (``match_functions.py``) writes them
from the cartridge. They go through the same CSV files one can edit.

``city0`` to ``city3``, and ``garage`` (the world behind the menus)
    ``sectors.csv``: a row a sector, a piece of the plan. ``walls.csv``: a row a
    corner, with the wall from it to the next corner; the rows of a sector follow each
    other, and ``sector`` says whose they are.

One folder a track and way, ``old_city``, ``old_city_reversed`` and so on
    ``placements.csv``: what stands on the track: the cars' places, the scenery, where
    the traffic appears. ``path.csv``: the points the opponents follow, by segment:
    segment 0 is the lap, the others are the shortcuts and the side roads. A point with a
    branch leaves for another segment's. ``gates.csv``: the lines across the path that
    count a car's progress.

**An empty cell is worked out**, so a file holds only what its authors chose:

- a wall: its sector across (the one with the same two corners), its normal, its other
  end's heights and texture places when they are the same;
- a sector: its number, its first corner and their count, a flat ground;
- a point of the path: its direction (to the next point, the last one's to the first),
  its distance from the segment's start, a shortcut's being stretched to
  the part of the lap it replaces, the sector under it;
- a gate: its point, its normal, the gate of the other list it stands for. The first list
  has the points of segment 0, the second the points of the way that takes every
  shortcut. An empty end is on the line through the point square to the path, half as
  far again as the first wall with the flag 0x1000 on its side (a drag's is 16,384 units
  away); a side without such a wall is refused, and its end must be written;
- a thing placed: its sector.

The cartridge's own rows that do not follow these rules have their value written; its
gates all follow them. A column
whose name begins with ``#`` is there to read, and is ignored. ``-`` is none (0xFFFF).
Lengths are whole units of the plan, and may have a fraction in ``placements.csv``;
heights grow downward.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/game_tracks.py --rom $gbaRom [--output assets/tracks] [--force]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import math
import shutil
import struct
import sys
from pathlib import Path
from typing import Callable, NamedTuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import fixed_tables  # noqa: E402

LISTS = PROJECT_ROOT / "build" / "tracks"         # the lists the sources include
EDITED = PROJECT_ROOT / "assets" / "tracks"
STAMP = "made_from.txt"
ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

NONE = 0xFFFF
ONE = 4096
END = 0x7FFFFFFF                                  # a gate's numbers after the last one
GATES = 256
GATE_ENDS = ("left_x", "left_z", "right_x", "right_z")
WALL = 0x1000                                     # a wall's flag: solid though a sector is across
SHARE = 256                                       # a crossing's fractions are in 1/256ths
DRAG_END = 4 * SHARE                              # a drag's gate ends: four of its vectors away
TURN = 16384                                      # a whole turn, in a path's directions
SINES = fixed_tables.sines()                      # the game's own table: half a turn, 16,384 for 1
CDCD = 0xCDCD                                     # what the authors' tool left in unset memory


class Column(NamedTuple):
    name: str                                     # in the CSV file
    field: str                                    # in the C structure
    at: int
    form: str                                     # struct's letter
    kind: str = "number"                          # number, hex, reference, share, type
    default: object = None                        # None: never empty; a number: that;
                                                  # a text: how it is worked out


OLD_NAMES = {"near_top": "next_top", "near_bottom": "next_bottom"}      # in files written before batch 702
SIZES = {"walls": 68, "sectors": 48, "placements": 164, "path": 24, "gates": 24}
COLUMNS = {
    "walls": [
        Column("x", "x", 0x00, "i"),
        Column("z", "z", 0x04, "i"),
        Column("wall_top", "wallHeight", 0x08, "h"),
        Column("wall_bottom", "wallBottom", 0x0A, "h"),
        Column("next_top", "nextHeight", 0x0C, "h", default="wall_top"),
        Column("next_bottom", "nextBottom", 0x0E, "h", default="wall_bottom"),
        Column("slope", "vA", 0x10, "i", default=0),
        Column("far_slope", "nextVA", 0x14, "i", default="slope"),
        Column("up_scale", "vB", 0x18, "i"),
        Column("far_up_scale", "nextVB", 0x1C, "i", default="up_scale"),
        Column("floor_u", "flatU", 0x20, "i"),
        Column("floor_v", "flatV", 0x24, "i"),
        Column("wall_u", "wallU", 0x28, "H", default=0),
        Column("edge", "edge", 0x2A, "H", "reference", NONE),
        Column("texture", "texture", 0x2C, "H"),
        Column("flags", "flags", 0x2E, "H", "hex"),
        Column("across", "across", 0x30, "H", "reference", "the sector with the same side"),
        Column("child", "child", 0x32, "H", "reference", "across"),
        Column("normal_x", "normal[0]", 0x34, "h", default="from the corners"),
        Column("normal_z", "normal[1]", 0x36, "h", default="from the corners"),
        Column("floor", "floor", 0x38, "h"),
        Column("ceiling", "ceiling", 0x3A, "h"),
        Column("steps", "unusedSteps[0]", 0x3C, "H", "hex", 0x0808),
        Column("more_steps", "unusedSteps[1]", 0x3E, "H", "hex", "steps"),
        Column("length", "length", 0x40, "H"),
        Column("unused_up", "unusedUp", 0x42, "H", default="up_scale / 64"),
    ],
    "sectors": [
        Column("first", "first", 0x00, "H", default="counted"),
        Column("count", "count", 0x02, "H", default="counted"),
        Column("ceiling", "ceiling", 0x04, "H"),
        Column("through", "across", 0x06, "H", "reference", NONE),
        Column("floor", "floor", 0x08, "H"),
        Column("plane", "plane", 0x0A, "H", "reference", NONE),
        Column("number", "sector", 0x0E, "H", default="its row"),
        Column("flags", "flags", 0x12, "B", "hex", 0),
        Column("normal_x", "normal[0]", 0x14, "h", default=0),
        Column("normal_y", "normal[1]", 0x16, "h", default=ONE),
        Column("normal_z", "normal[2]", 0x18, "h", default=0),
        Column("other_x", "otherNormal[0]", 0x1A, "h", default=0),
        Column("other_y", "otherNormal[1]", 0x1C, "h", default="normal_y"),
        Column("other_z", "otherNormal[2]", 0x1E, "h", default=0),
        Column("inner", "inner", 0x20, "H", "reference", NONE),
        Column("drawn", "drawn", 0x22, "H", "reference", NONE),
        Column("next", "next", 0x24, "h", "reference", -1),
        Column("height", "height", 0x26, "h", default=0),
        Column("middle_x", "middleX", 0x28, "i"),
        Column("middle_z", "middleZ", 0x2C, "i"),
    ],
    "placements": [
        Column("number", "number", 0x00, "H", default="its row"),
        Column("type", "type", 0x4E, "H", "type"),
        Column("x", "x", 0x0C, "i", "share"),
        Column("z", "z", 0x14, "i", "share"),
        Column("heading", "heading", 0x2C, "i", "share", 0),
        Column("mesh", "mesh", 0x36, "h"),
        Column("picture", "picture", 0x48, "H"),
        Column("status", "status", 0x08, "H", "hex"),
        Column("flags", "flags", 0x0A, "H", "hex"),
        Column("pair", "unusedPair[0]", 0x68, "H"),
        Column("other_pair", "unusedPair[1]", 0x6A, "H", default="pair"),
        Column("health", "health", 0x6C, "h", default=256),
        Column("other_health", "unusedHealth", 0x6E, "h", default="health"),
        Column("scale", "scale", 0x70, "H"),
        Column("segment", "segment", 0x72, "H", "reference", 0),
        Column("last_segment", "lastSegment", 0x74, "H", "reference", 0),
        Column("period", "period", 0x76, "H"),
        Column("sector", "sector", 0x78, "H", "reference", "the one it is in"),
        Column("partner", "partnerKey", 0x80, "H"),
    ],
    "path": [
        Column("x", "x", 0x00, "i"),
        Column("z", "z", 0x04, "i"),
        Column("branch_segment", "branchSegment", 0x0C, "H", "reference", NONE),
        Column("branch_step", "branchStep", 0x0E, "H", "reference", NONE),
        Column("direction", "direction", 0x0A, "H", default="to the next point"),
        Column("distance", "distance", 0x10, "i", default="from the segment's start"),
        Column("sector", "node", 0x14, "H", "reference", "the one it is in"),
    ],
    "gates": [
        Column("left_x", "x", 0x00, "i", default="toward the wall"),
        Column("left_z", "z", 0x04, "i", default="toward the wall"),
        Column("right_x", "end.x", 0x08, "i", default="toward the wall"),
        Column("right_z", "end.z", 0x0C, "i", default="toward the wall"),
        Column("normal_x", "normalX", 0x10, "h", default="the point's direction"),
        Column("normal_z", "normalZ", 0x12, "h", default="the point's direction"),
        Column("point", "point", 0x14, "H", default="the way's"),
        Column("stands_for", "link", 0x16, "H", "reference", "the way's"),
    ],
}
# Read from the CSV file, and not a field: a wall's sector, a point's segment.
OWNERS = {"walls": [Column("sector", "", 0, "H")], "path": [Column("segment", "", 0, "H")]}
TYPES = {0: "TYPE_PLAYER", 4: "TYPE_TRACK_PART", 12: "TYPE_TRACK_PART_B", 16: "TYPE_TRIGGER",
         28: "TYPE_FINISH_LINE", 29: "TYPE_CHECKPOINT", 40: "TYPE_SCENERY", 41: "TYPE_CAR_ON_PATH",
         42: "TYPE_SPAWN_AHEAD", 43: "TYPE_GARAGE_PLACE", 45: "TYPE_SPAWN"}


class City(NamedTuple):
    folder: str
    sectors: int
    sector_count: int
    walls: int
    wall_count: int


CITIES = (City("city0", 0x65D0CC, 578, 0x663D2C, 2503), City("city1", 0x68D608, 396, 0x692048, 1686),
          City("city2", 0x6AE020, 357, 0x6B2310, 1519), City("city3", 0x6CB68C, 241, 0x6CE3BC, 1002),
          City("garage", 0x6DEDF4, 3, 0x6DEE84, 12))
GARAGE_PLACEMENTS = 0x6DF1B4


class Track(NamedTuple):
    folder: str
    city: int
    placements: tuple[int, int]                   # where, how many
    segments: tuple[int, int]
    path: tuple[int, int]
    gates: int


# In the cartridge's order, with the city of each: one folder for a way, one for the other.
CIRCUITS = (("old_city", 0), ("financial", 0), ("main_street_drag", 0), ("citys_edge", 0), ("city_hall", 0),
            ("industrial_tour", 1), ("docks", 1), ("warehouse_drag", 1), ("docks_drift", 1),
            ("fairground", 2), ("stadium", 2), ("fairground_drag", 2), ("archway", 2),
            ("airport", 3), ("freeway", 3), ("freeway_drag", 3))
TRACK_CITIES = [(name + way, city) for name, city in CIRCUITS for way in ("", "_reversed")]
# In the order of sTracks.
GAME_ORDER = ("main_street_drag", "warehouse_drag", "fairground_drag", "freeway_drag", "old_city", "financial",
              "city_hall", "industrial_tour", "docks", "fairground", "stadium", "archway", "airport", "freeway",
              "citys_edge", "docks_drift")
FIRST_TRACK = 0x6DF258
FIRST_GATES = 0x70C7E8


def tracks_of(rom: bytes) -> list[Track]:
    """The tracks' lists, one after the other: eight counts, then what they count."""
    found, at = [], FIRST_TRACK
    for k, (folder, city) in enumerate(TRACK_CITIES):
        counts = struct.unpack_from("<8H", rom, at)
        if counts[:2] != (CITIES[city].sector_count, CITIES[city].wall_count):
            raise ValueError(f"{folder}: {counts[0]} sectors and {counts[1]} walls are not those of city {city}")
        placements = at + 16
        segments = placements + counts[2] * SIZES["placements"]
        path = segments + counts[4] * 8
        found.append(Track(folder, city, (placements, counts[2]), (segments, counts[4]),
                           (path, counts[5]), FIRST_GATES + k * GATES * SIZES["gates"]))
        at = path + counts[5] * SIZES["path"]
    if at != FIRST_GATES:
        raise ValueError(f"the tracks' lists end at 0x{at:06X}, not 0x{FIRST_GATES:06X}")
    return found


def picture_cities(rom: bytes) -> dict[int, int]:
    """The first city that places each picture of the store of cars and scenery; one that nothing places is left out."""
    at = next(column.at for column in COLUMNS["placements"] if column.name == "picture")
    found: dict[int, int] = {}
    for track in tracks_of(rom):
        start, count = track.placements
        for k in range(count):
            picture = struct.unpack_from("<H", rom, start + SIZES["placements"] * k + at)[0]
            found[picture] = min(track.city, found.get(picture, track.city))
    return found


# --- Records -------------------------------------------------------------------

def read_records(rom: bytes, kind: str, at: int, count: int) -> list[dict]:
    """The records of a list. Refused when a byte that no column has is not zero."""
    size = SIZES[kind]
    records = []
    for k in range(count):
        raw = rom[at + k * size:at + (k + 1) * size]
        if len(raw) != size:
            raise ValueError(f"{kind}: record {k} is cut short")
        left = bytearray(raw)
        record = {}
        for column in COLUMNS[kind]:
            record[column.name], = struct.unpack_from("<" + column.form, raw, column.at)
            struct.pack_into("<" + column.form, left, column.at, 0)
        if any(left):
            at_byte = next(i for i, byte in enumerate(left) if byte)
            raise ValueError(f"{kind}: record {k} has a byte at +0x{at_byte:02X} that no column has")
        records.append(record)
    return records


# --- What an empty cell is worth -----------------------------------------------

def toward_zero(value: int, by: int) -> int:
    if not by:
        return 0
    return abs(value) // abs(by) * (1 if (value < 0) == (by < 0) else -1)


def normal_of(ax: int, az: int, bx: int, bz: int) -> tuple[int, int]:
    """A wall's normal, 4096 long: its length is a whole number, and the division goes to zero."""
    dx, dz = bx - ax, bz - az
    length = math.isqrt(dx * dx + dz * dz)
    return toward_zero(dz * ONE, length), toward_zero(-dx * ONE, length)


def complete_city(sectors: list[dict], walls: list[dict]) -> None:
    """The empty cells (the absent keys) of a city's two lists filled in."""
    corners: list[list[dict]] = [[] for _ in sectors]
    for wall in walls:
        if wall["sector"] >= len(sectors):
            raise ValueError(f"a wall has sector {wall['sector']}, and there are {len(sectors)}")
        corners[wall["sector"]].append(wall)
    first = 0
    for number, (sector, mine) in enumerate(zip(sectors, corners)):
        for name, value in (("first", first), ("count", len(mine)), ("number", number), ("normal_y", ONE)):
            sector.setdefault(name, value)
        sector.setdefault("other_y", sector["normal_y"])
        first += len(mine)
    sides: dict[tuple, int] = {}
    for number, mine in enumerate(corners):
        for wall, after in zip(mine, mine[1:] + mine[:1]):
            sides.setdefault((wall["x"], wall["z"], after["x"], after["z"]), number)
    for mine in corners:
        for wall, after in zip(mine, mine[1:] + mine[:1]):
            nx, nz = normal_of(wall["x"], wall["z"], after["x"], after["z"])
            wall.setdefault("across", sides.get((after["x"], after["z"], wall["x"], wall["z"]), NONE))
            for name, value in (("child", wall["across"]), ("normal_x", nx), ("normal_z", nz),
                                ("next_top", wall["wall_top"]), ("next_bottom", wall["wall_bottom"]),
                                ("slope", 0), ("far_up_scale", wall["up_scale"]), ("steps", 0x0808),
                                ("unused_up", wall["up_scale"] >> 6 & 0xFFFF)):
                wall.setdefault(name, value)
            wall.setdefault("far_slope", wall["slope"])
            wall.setdefault("more_steps", wall["steps"])


class Plan:
    """A city's sectors, to find which one a place is in and how far its walls are."""

    def __init__(self, sectors: list[dict], walls: list[dict]):
        self.sectors = []
        self.walls = []
        self.solid = []
        for sector in sectors:
            mine = walls[sector["first"]:sector["first"] + sector["count"]]
            self.sectors.append([(w["x"], w["z"], w["normal_x"], w["normal_z"]) for w in mine])
            sides = [(w, (w["x"], w["z"], after["x"], after["z"])) for w, after in zip(mine, mine[1:] + mine[:1])]
            self.walls += [side for w, side in sides if w["across"] == NONE or w["flags"] & WALL]
            self.solid += [side for w, side in sides if w["flags"] & WALL]

    def sector_at(self, x: float, z: float) -> int:
        """The first sector that holds a place, its border counted in; ``NONE`` outside."""
        for number, sides in enumerate(self.sectors):
            if all((x - wx) * nx + (z - wz) * nz >= -1 for wx, wz, nx, nz in sides):
                return number
        return NONE

    def wall_ahead(self, x: int, z: int, dx: int, dz: int) -> float | None:
        """How far the first wall is along a direction 4096 long; None when there is none."""
        nearest = None
        for ax, az, bx, bz in self.walls:
            ex, ez = bx - ax, bz - az
            across = dx * ez - dz * ex
            if not across:
                continue
            along = ((ax - x) * ez - (az - z) * ex) / across
            if along < 0 or nearest is not None and along >= nearest:
                continue
            if 0 <= ((ax - x) * dz - (az - z) * dx) / across <= 1:
                nearest = along
        return None if nearest is None else nearest * ONE

    def line_across(self, x: int, z: int, dx: int, dz: int) -> tuple[int, int]:
        """How far the first solid wall is each way along a line, in 1/256ths of (dx, dz): behind,
        then ahead; 0 when there is none (never so on the cartridge's laps).

        Whole numbers, and one divisor for two quotients: the share along the wall, and the
        distance. The share's test is the game's own, ``Path_IsLineCrossed`` (path_lines.c).
        The divisor loses its last eight bits first, downward, so a wall nearly along the line is
        misplaced, by 1.2 % at most on the cartridge; its distances show it, its shares do not
        and are read as the game's. The quotients go toward zero: a wall is met a little before
        its first corner, never at its second, and one less than 1/256th away is not met."""
        behind = ahead = 0
        for ax, az, bx, bz in self.solid:
            ex, ez = bx - ax, bz - az
            divisor = (ex * dz - ez * dx) >> 8
            if not divisor or not 0 <= toward_zero((az - z) * dx - (ax - x) * dz, divisor) < SHARE:
                continue
            along = toward_zero((az - z) * ex - (ax - x) * ez, divisor)
            if along < 0 and (not behind or along > behind):
                behind = along
            elif along > 0 and (not ahead or along < ahead):
                ahead = along
        return -behind, ahead


def direction_of(dx: int, dz: int) -> int:
    """A path's direction: a whole turn is 16,384, from +x toward +z."""
    return int(math.atan2(dz, dx) * (TURN / 2) / 3.141593) & 0xFFFF


def segments_of(path: list[dict]) -> list[tuple[int, int]]:
    """Each segment's first point and its count."""
    found: list[tuple[int, int]] = []
    for k, point in enumerate(path):
        if point["segment"] == len(found):
            found.append((k, 1))
        elif found and point["segment"] == len(found) - 1:
            found[-1] = found[-1][0], found[-1][1] + 1
        else:
            raise ValueError(f"path, row {k + 1}: segment {point['segment']} cannot come after "
                             f"segment {len(found) - 1}")
    return found


def lap_part(path: list[dict], segment: int, segments: list[tuple[int, int]]) -> tuple[int, int] | None:
    """The points of the lap whose distances a shortcut's first and last points have: the one
    before it is taken, and as many after the return as the shortcut has after it."""
    first, count = segments[segment]
    lap = path[:segments[0][1]]
    taken = [k for k, p in enumerate(lap) if p["branch_segment"] == segment and p["branch_step"] != NONE]
    back = [k for k in range(first, first + count) if path[k]["branch_segment"] == 0 and path[k]["branch_step"] != NONE]
    if segment == 0 or not taken or not back:
        return None
    start, end = taken[0] - 1, path[back[-1]]["branch_step"] + first + count - 1 - back[-1]
    return (start, end) if 0 <= start < end < len(lap) else None


def complete_path(path: list[dict], plan: Plan) -> None:
    segments = segments_of(path)
    for segment, (first, count) in enumerate(segments):
        run, start, room, length = 0.0, 0, 1, 1
        part = lap_part(path, segment, segments)
        if part:                                  # stretched to the lap's, once cut to a whole
            start = path[part[0]]["distance"]
            whole = int(sum(math.hypot(b["x"] - a["x"], b["z"] - a["z"])
                            for a, b in zip(path[first:first + count - 1], path[first + 1:first + count])))
            if whole:
                room, length = path[part[1]]["distance"] - start, whole
        for k in range(first, first + count):
            point, after = path[k], path[k + 1 if k < first + count - 1 else first]
            dx, dz = after["x"] - point["x"], after["z"] - point["z"]
            point.setdefault("direction", direction_of(dx, dz))
            point.setdefault("distance", start + int(run) * room // length)
            if "sector" not in point:
                point["sector"] = plan.sector_at(point["x"], point["z"])
            run += math.hypot(dx, dz)


def route_of(path: list[dict]) -> tuple[list[int], dict[int, int]]:
    """The gates' points, the lap's then those of the way by the shortcuts; and which gate
    of one list stands for which of the other, where the two ways part and meet."""
    segments = segments_of(path)
    points, links = list(range(segments[0][1])), {}
    segment, at, taken = 0, 0, set()
    while at < sum(segments[segment]):
        point = path[at]
        if point["branch_step"] == NONE or at in taken:
            points.append(at)
            at += 1
            continue
        taken.add(at)
        if segment == 0:
            links[at] = len(points)
        segment = point["branch_segment"]
        if segment >= len(segments) or point["branch_step"] >= segments[segment][1]:
            raise ValueError(f"path, row {at + 1}: there is no point {point['branch_step']} in segment {segment}")
        at = segments[segment][0] + point["branch_step"]
        if segment == 0:
            links[len(points)] = at
            links[at] = len(points)
    return points, links


def heading(direction: int) -> tuple[int, int]:
    """A direction as a vector 16,384 long: the game's cosine and sine, brought to that length
    as its ``Vector_Normalize14`` does (engine_turn.c): their own is a whole number, and the
    divisions go to zero."""
    def sine(angle: int) -> int:
        half, at = divmod(angle % TURN, len(SINES))
        return -SINES[at] if half else SINES[at]

    c, s = sine(direction + TURN // 4), sine(direction)
    length = math.isqrt(c * c + s * s)
    return toward_zero(c * 4 * ONE, length), toward_zero(s * 4 * ONE, length)


def gate_ends(point: dict, normal: tuple[int, int] | None, plan: Plan, drag: bool) -> dict[str, int]:
    """A gate's two ends, on the line that goes to the right of the path: as far as the first
    solid wall and half as far again, or a drag's fixed distance; a side without a wall is
    left out. A written normal turns the line."""
    c, s = heading(point["direction"])
    dx, dz = (normal[1], -normal[0]) if normal else (s >> 2, -c >> 2)    # not -(c >> 2): one apart
    ends = {}
    if drag:
        left = right = DRAG_END
    else:
        left, right = (far + far // 2 for far in plan.line_across(point["x"], point["z"], dx, dz))
    for side, far in (("left", -left), ("right", right)):
        if far:
            ends[f"{side}_x"] = point["x"] + (far * dx >> 8)
            ends[f"{side}_z"] = point["z"] + (far * dz >> 8)
    return ends


def complete_gates(gates: list[dict], path: list[dict], plan: Plan, drag: bool = False) -> None:
    points, links = route_of(path)
    if len(gates) != len(points) or len(gates) > GATES - 1:
        raise ValueError(f"gates: {len(gates)} rows, and the path makes {len(points)}")
    for k, gate in enumerate(gates):
        gate.setdefault("point", points[k])
        if gate["point"] >= len(path):
            raise ValueError(f"gates, row {k + 1}: the path has no point {gate['point']}")
        point = path[gate["point"]]
        own = tuple(part >> 2 for part in heading(point["direction"]))
        gate.setdefault("normal_x", own[0])
        gate.setdefault("normal_z", own[1])
        gate.setdefault("stands_for", links.get(k, NONE))
        if any(name not in gate for name in GATE_ENDS):
            normal = (gate["normal_x"], gate["normal_z"])
            for name, value in gate_ends(point, None if normal == own else normal, plan, drag).items():
                gate.setdefault(name, value)
            for name in GATE_ENDS:
                if name not in gate:
                    raise ValueError(f"gates, row {k + 1}: no solid wall to the {name[:-2]} of "
                                     f"({point['x']}, {point['z']}): write that end")


def filled_gates(tracks: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """Each track's 256 places: its gates, then the mark of the end to the last place.

    The mark is the four numbers of the ends only. The other four are what the authors' tool
    had there: it used one block of memory for every track, in the order of the game's list
    of them, so a place keeps the gate of the last track that had one there."""
    unset = {"normal_x": CDCD - 65536, "normal_z": CDCD - 65536, "point": CDCD, "stands_for": CDCD}
    block = [dict(unset) for _ in range(GATES)]
    filled = {}
    for folder in (name + way for name in GAME_ORDER for way in ("", "_reversed")):
        for k, gate in enumerate(tracks[folder]):
            block[k] = {name: gate[name] for name in unset}
        filled[folder] = [*tracks[folder], *({"left_x": END, "left_z": END, "right_x": END, "right_z": END, **left}
                                             for left in block[len(tracks[folder]):])]
    return filled


def complete_placements(placements: list[dict], plan: Plan) -> None:
    for number, thing in enumerate(placements):
        if "sector" not in thing:
            thing["sector"] = plan.sector_at(thing["x"] / 256, thing["z"] / 256)
        for name, value in (("number", number), ("other_pair", thing["pair"]),
                            ("other_health", thing.get("health", 256))):
            thing.setdefault(name, value)


# --- The CSV files ---------------------------------------------------------------

def written(value: int, column: Column) -> str:
    if column.kind == "reference" and value in (NONE, -1):
        return "-"
    if column.kind == "hex":
        return f"0x{value:X}"
    if column.kind == "type" and value in TYPES:
        return TYPES[value]
    if column.kind == "share":
        return f"{value / 256:.8f}".rstrip("0").rstrip(".")
    return str(value)


def read_value(text: str, column: Column, where: str) -> int:
    """A cell's number. Refused when it is not one, or does not fit the field."""
    try:
        if column.kind == "reference" and text == "-":
            value = -1 if column.form == "h" else NONE
        elif column.kind == "type" and text in TYPES.values():
            value = next(number for number, name in TYPES.items() if name == text)
        elif column.kind == "share":
            value = int(float(text) * 256)
            if value != float(text) * 256:
                raise ValueError("finer than a 256th")
        else:
            value = int(text, 0)
        struct.pack("<" + column.form, value)
    except (ValueError, OverflowError, struct.error):
        raise ValueError(f"{where}: {column.name} cannot be {text!r}") from None
    return value


def csv_file(kind: str, records: list[dict], notes: list[dict]) -> str:
    """A list as a CSV file; a key that a record lacks is an empty cell."""
    columns = OWNERS.get(kind, []) + COLUMNS[kind]
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["#" + name for name in notes[0]] + [c.name for c in columns])
    for record, note in zip(records, notes):
        writer.writerow(list(note.values())
                        + [written(record[c.name], c) if c.name in record else "" for c in columns])
    return out.getvalue()


def parse_csv(kind: str, content: str, source: str) -> list[dict]:
    """The records of a CSV file. An empty cell gives the column's number, or no key when it
    is to be worked out."""
    rows = list(csv.reader(io.StringIO(content)))
    if not rows:
        raise ValueError(f"{source} is empty")
    known = {c.name: c for c in OWNERS.get(kind, []) + COLUMNS[kind]}
    header = [OLD_NAMES.get(name.strip(), name.strip()) for name in rows[0]]
    for name in header:
        if not name.startswith("#") and (name not in known or header.count(name) > 1):
            raise ValueError(f"{source}: the column {name!r} is not known, or there twice")
    records = []
    for number, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        where = f"{source}, line {number}"
        if len(row) != len(header):
            raise ValueError(f"{where}: {len(row)} cells, not {len(header)}")
        cells = {name: cell.strip() for name, cell in zip(header, row)}
        record = {}
        for column in known.values():
            text = cells.get(column.name, "")
            if text:
                record[column.name] = read_value(text, column, where)
            elif column.default is None:
                raise ValueError(f"{where}: {column.name} is empty")
            elif isinstance(column.default, int):
                record[column.name] = column.default
        records.append(record)
    if not records:
        raise ValueError(f"{source} has no row")
    return records


def without(kind: str, records: list[dict], complete: Callable[[list[dict]], None]) -> list[dict]:
    """The records without what comes back the same when it is worked out."""
    worked = [c.name for c in COLUMNS[kind] if isinstance(c.default, str)]
    plain = {c.name: c.default for c in COLUMNS[kind] if isinstance(c.default, int)}
    bare = [{name: value for name, value in record.items() if name not in worked} for record in records]
    for _ in range(len(worked) + 1):
        trial = [dict(record) for record in bare]
        complete(trial)
        wrong: dict[int, str] = {}
        for k, (mine, theirs) in enumerate(zip(trial, records)):
            name = next((name for name in worked if mine[name] != theirs[name]), None)
            if name:                              # one at a time: the next cells may follow it
                wrong[k] = name
        if not wrong:
            return [{name: value for name, value in record.items() if plain.get(name) != value or name not in plain}
                    for record in bare]
        for k, name in wrong.items():
            bare[k][name] = records[k][name]
    raise ValueError(f"{kind}: the worked out cells do not settle")


# --- A folder's files ----------------------------------------------------------------

def read_plan(rom: bytes, city: City) -> tuple[list[dict], list[dict]]:
    sectors = read_records(rom, "sectors", city.sectors, city.sector_count)
    walls = read_records(rom, "walls", city.walls, city.wall_count)
    owners = [number for number, sector in enumerate(sectors) for _ in range(sector["count"])]
    if len(owners) != len(walls):
        raise ValueError(f"{city.folder}: the sectors have {len(owners)} corners, not {len(walls)}")
    for wall, owner in zip(walls, owners):
        wall["sector"] = owner
    return sectors, walls


def city_files(sectors: list[dict], walls: list[dict]) -> dict[str, str]:
    bare_walls = without("walls", walls, lambda trial: complete_city([dict(s) for s in sectors], trial))
    bare_sectors = without("sectors", sectors, lambda trial: complete_city(trial, [dict(w) for w in walls]))
    return {"sectors.csv": csv_file("sectors", bare_sectors, [{"sector": k} for k in range(len(sectors))]),
            "walls.csv": csv_file("walls", bare_walls, [{"wall": k} for k in range(len(walls))])}


def read_city(files: dict[str, str], folder: str) -> tuple[list[dict], list[dict]]:
    sectors = parse_csv("sectors", files["sectors.csv"], f"{folder}/sectors.csv")
    walls = parse_csv("walls", files["walls.csv"], f"{folder}/walls.csv")
    owners = [wall["sector"] for wall in walls]
    if owners != sorted(owners) or sorted(set(owners)) != list(range(len(sectors))):
        raise ValueError(f"{folder}/walls.csv: the walls must follow the order of the {len(sectors)} sectors, "
                         "and each must have some")
    complete_city(sectors, walls)
    return sectors, walls


def read_track_records(rom: bytes, track: Track) -> dict[str, list[dict]]:
    """A track's lists, its gates up to the last."""
    path = read_records(rom, "path", *track.path)
    for number in range(track.segments[1]):
        count, flags, first = struct.unpack_from("<HHi", rom, track.segments[0] + 8 * number)
        if flags or any("segment" in point for point in path[first:first + count]):
            raise ValueError(f"{track.folder}: segment {number} has flags, or shares its points")
        for point in path[first:first + count]:
            point["segment"] = number
    gates = read_records(rom, "gates", track.gates, GATES)
    count = next((k for k, gate in enumerate(gates) if gate["left_x"] == END), GATES)
    if count != len(route_of(path)[0]):
        raise ValueError(f"{track.folder}: {count} gates, and its path makes {len(route_of(path)[0])}")
    return {"placements": read_records(rom, "placements", *track.placements), "path": path, "gates": gates[:count]}


def bare_gates(gates: list[dict], path: list[dict], plan: Plan, drag: bool = False) -> list[dict]:
    """``without`` for the gates, whose ends are long to look for: an end has both its cells or none."""
    worked: list[dict] = [{} for _ in gates]
    complete_gates(worked, path, plan, drag)
    ends = [{name: gate[name] for name in ("normal_x", "normal_z", "point")} for gate in gates]
    complete_gates(ends, path, plan, drag)        # an end follows the normal that is written
    bare = []
    for gate, mine, end in zip(gates, worked, ends):
        kept = {name: value for name, value in gate.items()
                if (end if name.startswith(("left", "right")) else mine)[name] != value}
        for side in ("left", "right"):
            if {f"{side}_x", f"{side}_z"} & set(kept):
                kept.update({name: gate[name] for name in (f"{side}_x", f"{side}_z")})
        bare.append(kept)
    return bare


def is_drag(folder: str) -> bool:
    return "_drag" in folder


def track_files(lists: dict[str, list[dict]], plan: Plan, drag: bool) -> dict[str, str]:
    placements, path, gates = (lists[kind] for kind in ("placements", "path", "gates"))
    bare = {"placements": without("placements", placements, lambda t: complete_placements(t, plan)),
            "path": without("path", path, lambda t: complete_path(t, plan)),
            "gates": bare_gates(gates, path, plan, drag)}
    notes = {"placements": [{"number": k} for k in range(len(placements))],
             "path": [{"point": k} for k in range(len(path))],
             "gates": [{"gate": k, "of_point": gate["point"]} for k, gate in enumerate(gates)]}
    return {f"{kind}.csv": csv_file(kind, bare[kind], notes[kind]) for kind in bare}


def read_track(files: dict[str, str], folder: str, plan: Plan) -> dict[str, list[dict]]:
    lists = {kind: parse_csv(kind, files[f"{kind}.csv"], f"{folder}/{kind}.csv")
             for kind in ("placements", "path", "gates")}
    try:
        complete_placements(lists["placements"], plan)
        complete_path(lists["path"], plan)
        complete_gates(lists["gates"], lists["path"], plan, is_drag(folder))
    except ValueError as fault:
        raise ValueError(f"{folder}: {fault}") from None
    return lists


def files_of(rom: bytes) -> dict[str, dict[str, str]]:
    """The cartridge's CSV files, by folder."""
    folders, plans = {}, []
    for city in CITIES:
        sectors, walls = read_plan(rom, city)
        folders[city.folder] = city_files(sectors, walls)
        plans.append(Plan(sectors, walls))
    thing = read_records(rom, "placements", GARAGE_PLACEMENTS, 1)
    folders["garage"]["placements.csv"] = csv_file(
        "placements", without("placements", thing, lambda t: complete_placements(t, plans[-1])), [{"number": 0}])
    for track in tracks_of(rom):
        folders[track.folder] = track_files(read_track_records(rom, track), plans[track.city], is_drag(track.folder))
    return folders


# --- The lists the C sources include -------------------------------------------------

def include_list(kind: str, records: list[dict]) -> str:
    """A list as rows of C: the fields that are not zero, by name."""
    fields: dict[str, list[Column]] = {}          # the columns of an array or a pair together
    for column in COLUMNS[kind]:
        fields.setdefault(column.field.replace("[", ".").partition(".")[0], []).append(column)

    def shown(value: int, column: Column) -> str:
        if column.kind == "type":
            return TYPES.get(value, str(value))
        return f"0x{value:X}" if column.kind == "hex" or value == NONE else str(value)

    rows = []
    for record in records:
        cells = []
        for field, columns in fields.items():
            values = [record[column.name] for column in columns]
            if any(values):
                text = ", ".join(shown(value, column) for value, column in zip(values, columns))
                cells.append(f".{field} = " + (f"{{ {text} }}" if len(columns) > 1 else text))
        rows.append("    { " + ", ".join(cells or ["0"]) + " },\n")
    return "".join(rows)


def includes_of(read: Callable[[str], dict[str, str]]) -> dict[str, str]:
    """Every list by its file's name, from the CSV files that ``read`` gives for a folder."""
    lists, plans = {}, []
    for city in CITIES:
        sectors, walls = read_city(read(city.folder), city.folder)
        plans.append(Plan(sectors, walls))
        lists[f"{city.folder}/sectors.inc"] = include_list("sectors", sectors)
        lists[f"{city.folder}/walls.inc"] = include_list("walls", walls)
    placements = parse_csv("placements", read("garage")["placements.csv"], "garage/placements.csv")
    complete_placements(placements, plans[-1])
    lists["garage/placements.inc"] = include_list("placements", placements)
    gates = {}
    for folder, city in TRACK_CITIES:
        found = read_track(read(folder), folder, plans[city])
        segments = segments_of(found["path"])
        lists[f"{folder}/placements.inc"] = include_list("placements", found["placements"])
        lists[f"{folder}/path.inc"] = include_list("path", found["path"])
        gates[folder] = found["gates"]
        lists[f"{folder}/segments.inc"] = "".join(f"    {{ .points = {count}, .firstPoint = {first} }},\n"
                                                  for first, count in segments)
        lists[f"{folder}/counts.inc"] = (f"    [COUNT_PLACEMENTS] = {len(found['placements'])},\n"
                                         f"    [COUNT_SEGMENTS] = {len(segments)},\n"
                                         f"    [COUNT_PATH_POINTS] = {len(found['path'])},\n")
    lists.update({f"{folder}/gates.inc": include_list("gates", every)
                  for folder, every in filled_gates(gates).items()})
    return lists


def write_lists(lists: dict[str, str], folder: Path) -> None:
    for name, content in lists.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="ascii", newline="\n")


def stamp(rom: bytes) -> str:
    """What the lists come from: the cartridge and this script."""
    return hashlib.sha256(hashlib.sha256(rom).digest() + Path(__file__).read_bytes()).hexdigest() + "\n"


def prepare(rom: bytes, folder: Path = LISTS) -> None:
    """The cartridge's own lists, through the CSV files; made once for a cartridge and a script."""
    made_from = stamp(rom)
    if (folder / STAMP).is_file() and (folder / STAMP).read_text(encoding="ascii") == made_from:
        return
    print("the tracks are taken out of the cartridge: ten seconds, once", file=sys.stderr)
    shutil.rmtree(folder, ignore_errors=True)
    folders = files_of(rom)
    write_lists({f"{name}/{file}": content for name, files in folders.items()
                 for file, content in files.items()}, folder)
    write_lists(includes_of(folders.__getitem__), folder)
    (folder / STAMP).write_text(made_from, encoding="ascii", newline="\n")


def prepare_edited(rom: bytes, edited: Path = EDITED, folder: Path = LISTS) -> list[str]:
    """The lists of a modified cartridge put in their place; gives the files that were changed.

    Their stamp is taken away, so the next ``prepare`` brings the cartridge's own back."""
    prepare(rom, folder)
    own = {path.relative_to(folder).as_posix(): path.read_text(encoding="ascii")
           for path in folder.glob("*/*.csv")}
    files = dict(own)
    for name in own:
        if (edited / name).is_file():
            files[name] = (edited / name).read_text(encoding="utf-8-sig")
    changed = sorted(name for name in own if files[name] != own[name])
    if changed:
        lists = includes_of(lambda place: {name.partition("/")[2]: content for name, content in files.items()
                                           if name.startswith(place + "/")})
        (folder / STAMP).unlink()
        write_lists(lists, folder)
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
    kept = wrote = 0
    for source in sorted(LISTS.glob("*/*.csv")):
        path = args.output / source.parent.name / source.name
        if path.exists() and not args.force:
            kept += 1
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, path)
        wrote += 1
    print(f"{wrote} files written to {args.output}, {kept} kept")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
