r"""The pixels of a track's walls, floors and ceilings, drawn as the game's renderer draws them.

``Render_DrawBoxes`` goes through the frame's boxes (``drawn_sectors_model.py``) from the last to the first, and
``Render_DrawBox`` draws a sector in the box's rectangle:

* ``Render_ViewSectorPoints`` turns the sector's points into the view; one 0x6000 units ahead or more, and the
  sector is not drawn;
* ``Render_ClipSectorWalls`` cuts each wall at the near depth, projects its ends and leaves the floor's polygon;
* ``Render_DrawSectorWalls`` hands the walls to ``Render_EmitWall``, which draws them column by column. A column is
  **two pixels wide**: its left pixel takes the texel of its left edge and its right pixel the one of its middle.
  The texel columns are found through a table of the texture's, and texel 0 is left undrawn only when both are 0;
* ``Render_BuildFlat`` cuts the floor's polygon to the box's left and right, and ``Render_DrawFlat`` draws the
  floor, then the ceiling, row by row, **a texel for two pixels**. A row longer than 32 texels has its place in the
  texture worked out again every 16 texels, a shorter one only at its ends;
* then the sector seen through it, and the walls kept for after it.

Every division goes through a table of reciprocals, entry n being 2^24 / (n + 1), so a division by n divides by
n + 1. All of it wraps at 32 bits as the console's registers do. A long row's last 16 texels are worked out to their
end even when fewer are left, which may lie past the horizon: the game then reads what is **before** its table, and
draws a few texels from elsewhere in the texture. So does the model.

The sky is drawn before (``sky``: ``Sky_DrawBand``), when one of the first boxes walked is a sector without a ceiling
(``sky_shown``). Its picture turns with the camera, one line short of its height, and what is above it and, down to
line 64, below it is cleared 32 bytes at a time.

``Painter`` draws over a page given to it: what no wall and no floor covers keeps what was there (the sky, or an
older frame). It draws no entity, as the game does with ``World.routines`` at 0; ``entity_pixels_model.Scene`` adds
them. The rectangle drawn in is the world's (``left``, ``right``, ``top``, ``bottom``): each box sets it, and an
entity drawn over the whole width leaves it so for the walls drawn after it. ``probe_sector_pixels.py`` compares the
page with the game's.
"""

from __future__ import annotations

import struct
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from drawn_sectors_model import (MERGED, MOST_BOXES, NEAR, NODE_CHAIN, NONE, ONE_PASS, PLANE_HIDDEN,  # noqa: E402
                                TOO_FAR)
from drawn_sectors_model import Box, View  # noqa: E402
from drawn_sectors_model import PLAIN_KINDS, half, word  # noqa: E402

RECIPROCALS, RECIPROCAL_LAST = 0x0875B738, 0x7FFE           # sReciprocals
NODE_BYTES, POINT_BYTES, EDGE_BYTES, PLANE_BYTES, ENTRY_BYTES, ANIMATION_BYTES = 48, 68, 32, 20, 36, 8
WALL_SOLID = 0x0001                                         # no wall is drawn there
REVERSED, LATER, BEHIND, START_CUT, END_CUT = 0x0002, 0x0002, 0x0004, 0x0008, 0x0010
HIDDEN, TWO_PLACES, TWO_SIDED = 0x0020, 0x0080, 0x2000      # TWO_PLACES: the wall has its v's at both ends
ENTITIES_HERE = ONE_PASS                                    # a box's flag: no corner of its sector is near
COLUMN_FAR = 0x6000                                         # a column this far ends its wall
LONG_ROW, SPAN = 32, 16                                     # texels
SPLIT = 17                                                  # an x in 1/65536ths of a pixel to a texel, two pixels

SKY_MIDDLE, SKY_LINES, SKY_LOWER = 80, 64, 12               # SKY_LOWER: lines down while a view is on
COPIED = 32                                                 # bytes copied or cleared at a time

Read = Callable[[int, int], bytes]


class Tables:
    """The addresses the renderer finds in the world (struct World), and what it reads there."""

    def __init__(self, read: Read, store: int, points: int, nodes: int, edges: int, planes: int, directory: int,
                 animations: int) -> None:
        self.read, self.store = read, store
        self.points_at, self.nodes_at, self.edges_at, self.planes_at = points, nodes, edges, planes
        self.directory_at, self.animations_at = directory, animations
        self._texels: dict[tuple[int, int], bytes] = {}
        self._entries: dict[int, tuple[int, int, int, int, int]] = {}
        self._nodes: dict[int, tuple] = {}

    def node(self, number: int) -> tuple:
        """first, count, ceiling, across, floor, plane, flags, next; and its points."""
        if number not in self._nodes:
            raw = self.read(self.nodes_at + NODE_BYTES * number, NODE_BYTES)
            first, count, ceiling, across, floor, plane = struct.unpack_from("<6H", raw)
            points = [struct.unpack("<2i4h6i4H2H2h2h2H2H", self.read(self.points_at + POINT_BYTES * (first + k),
                                                                     POINT_BYTES)) for k in range(count)]
            self._nodes[number] = (ceiling, across, floor, plane, raw[0x12], struct.unpack_from("<H", raw, 0x24)[0],
                                   points)
        return self._nodes[number]

    def edge(self, number: int) -> tuple[int, ...]:
        """x, z, ceiling, floor, top, bottom: what it adds to its point's; and its flags."""
        raw = self.read(self.edges_at + EDGE_BYTES * number, EDGE_BYTES)
        return *struct.unpack_from("<6h", raw), struct.unpack_from("<H", raw, 0x0E)[0]

    def plane(self, number: int) -> tuple[int, int, int]:
        """What it adds to the ceiling's height and to the floor's; its flags."""
        return struct.unpack_from("<2hH", self.read(self.planes_at + PLANE_BYTES * number, PLANE_BYTES), 4)

    def entry(self, number: int) -> tuple[int, int, int, int, int]:
        """A texture's animation, its columns' table, its texels, and its width and height as shifts."""
        if number not in self._entries:
            raw = self.read(self.directory_at + ENTRY_BYTES * number, ENTRY_BYTES)
            self._entries[number] = (*struct.unpack_from("<H2xII", raw), raw[0x1E], raw[0x1F])
        return self._entries[number]

    def animation(self, number: int) -> tuple[int, int, int]:
        """The frame shown, and how far the texture has slid."""
        return struct.unpack("<2xH2h", self.read(self.animations_at + ANIMATION_BYTES * number, ANIMATION_BYTES))

    def texels(self, offset: int, count: int) -> bytes:
        key = offset, count
        if key not in self._texels:
            self._texels[key] = self.read(self.store + offset, count)
        return self._texels[key]


# --- The sky ---

def sky_shown(tables: Tables, boxes: list[Box]) -> bool:
    """Whether a box the listing looks through has no ceiling (Render_AddBoxes writes World.skyShown)."""
    return any(box.kind <= PLAIN_KINDS and not tables.node(box.sector)[0] for box in boxes[:MOST_BOXES])


class Sky(NamedTuple):
    """What Sky_DrawBand works from."""

    picture: int                                # in the textures' directory
    offset: int                                 # the scene's
    heading: int                                # the camera's, in 16384ths of a turn
    shake: tuple[int, int]
    horizon: int
    view: bool                                  # a view is on (gViewMode)
    top: int
    bottom: int


def sky(tables: Tables, now: Sky, pitch: int = 240) -> list[tuple[int, bytes]]:
    """The runs of bytes the sky writes in the page, in order, with their place (Sky_DrawBand)."""
    raw = tables.read(tables.directory_at + ENTRY_BYTES * now.picture, ENTRY_BYTES)
    offset, width, height = struct.unpack_from("<I2H", raw, 8)
    if not width or not height:
        raise ValueError(f"picture {now.picture} is no sky")
    runs: list[tuple[int, bytes]] = []

    def clear(line: int, lines: int) -> None:
        if lines > 0:
            runs.append((line * pitch, bytes(lines * pitch // COPIED * COPIED)))

    top, bottom = now.top, now.bottom
    first = now.horizon + SKY_MIDDLE - height + now.offset + now.shake[1] + (SKY_LOWER if now.view else 0)
    if not top - height < first < bottom:
        clear(0, SKY_LINES)
        return runs
    across = (width * (now.heading & 0x3FFF) * 4 >> 14) % width - now.shake[0]
    source, rows, y = offset, height - 1, first
    if y < top:
        source, rows, y = source + (width >> 1) * 2 * (top - y), rows - (top - y), top
    elif y > bottom - height:
        rows -= y - (bottom - height)
    source += (across >> 1) * 2
    for line in range(rows):
        runs.append(((y + line) * pitch, tables.read(tables.store + source + (width >> 1) * 2 * line,
                                                     (pitch // COPIED + 1) * COPIED)))
    clear(top, first - top)
    clear(first + height - 1, SKY_LINES - first - height)
    return runs


class Wall:
    """A wall as the clipping leaves it (struct ProjectedWall)."""

    __slots__ = ("x", "next_x", "depth", "next_depth", "top", "next_top", "bottom", "next_bottom", "u", "next_u",
                 "a", "b", "next_a", "next_b", "flags")

    def __init__(self) -> None:
        for name in self.__slots__:
            setattr(self, name, 0)


class Painter:
    """A frame's sectors drawn over ``page``, two bytes a halfword as in the video memory."""

    def __init__(self, tables: Tables, view: View, page: bytearray, pitch: int = 240) -> None:
        if pitch <= 0 or pitch & 1 or len(page) % pitch:
            raise ValueError(f"a page of {len(page)} bytes has no rows of {pitch}")
        self.tables, self.view, self.page, self.pitch = tables, view, page, pitch
        self.walls: list[Wall] = []             # kept from a sector to the next, as World.projected is
        self.counts = {"walls": 0, "columns": 0, "floors": 0, "ceilings": 0, "rows": 0}
        self.left, self.top, self.right, self.bottom = (value & 0xFFFF for value in view.window)
        raw = tables.read(RECIPROCALS, 4 * 0x8000)
        self.by = struct.unpack("<32768i", raw)

    def draw(self, boxes: Iterable[Box]) -> None:
        """The boxes from the last to the first, then again for the entities of those that wait for a second pass
        (Render_DrawBoxes)."""
        boxes = [Box(box.sector, box.left, box.right, box.top, box.bottom, box.flags, box.kind, box.parent)
                 for box in boxes]               # the drawing sets flags in them
        for box in reversed(boxes):
            if not box.flags & MERGED:
                self.box(box.sector, box)
        if not self.drawing_entities():
            return
        for box in reversed(boxes):
            if not box.flags & (MERGED | ONE_PASS) and not self.hidden(box.sector):
                self.window(box)
                self.entities(box.sector, box)

    def drawing_entities(self) -> bool:
        """Whether the entities are drawn: not here (World.routines at 0)."""
        return False

    def entities(self, sector: int, box: Box) -> None:
        """The entities of the sector seen through the box (Render_AddSectorEntities and Render_DrawEntities)."""

    def window(self, box: Box) -> None:
        self.left, self.right, self.top, self.bottom = (value & 0xFFFF for value in
                                                        (box.left, box.right, box.top, box.bottom))

    def hidden(self, sector: int) -> bool:
        plane = self.tables.node(sector)[3]
        return plane != NONE and bool(self.tables.plane(plane)[2] & PLANE_HIDDEN)

    # --- The sums ---

    def over(self, value: int, by: int, shift: int) -> int:
        """value / (by + 1) through a long product (Render_DivideLong24, 16 and 8)."""
        return word(value * self.by[by] >> shift)

    def anywhere(self, at: int) -> int:
        """The table's entry, or what the cartridge has before or after the table."""
        if 0 <= at < len(self.by):
            return self.by[at]
        return struct.unpack("<i", self.tables.read(RECIPROCALS + 4 * at, 4))[0]

    def inverse(self, value: int) -> int:
        """1 / (value + 1) in 2^24ths, past the table's end too (Render_Reciprocal)."""
        return self.by[value >> 1] >> 1 if value > RECIPROCAL_LAST else self.by[value]

    # --- A sector ---

    def box(self, sector: int, box: Box) -> None:
        """Render_DrawBox's first pass."""
        ceiling, across, floor, plane, flags, following, points = self.tables.node(sector)
        raised = 0, 0
        if plane != NONE:
            *raised, flags = self.tables.plane(plane)
            if flags & PLANE_HIDDEN:
                return
        self.window(box)
        if flags & NODE_CHAIN:
            while following != NONE:
                self.box(following, box)
                following = self.tables.node(following)[5]
            return
        edges = [None if point[13] == NONE else self.tables.edge(point[13]) for point in points]
        seen = self.see(points, edges)
        if not seen:
            return
        if seen == 2:
            box.flags |= ENTITIES_HERE
        polygon = self.clip(points, edges, raised, floor, ceiling)
        later = self.sector_walls(points, edges, 0) & 0xFF
        if floor or ceiling:
            kept = self.cut(polygon)
            if floor:
                self.flat(kept, floor, False)
                self.counts["floors"] += 1
            if ceiling:
                self.flat([(x, over, over, w, u, v) for x, _y, over, w, u, v in kept], ceiling, True)
                self.counts["ceilings"] += 1
        if across != NONE:
            kept, box.flags = box.flags, 0
            self.box(across, box)
            box.flags = kept
        if box.flags & ENTITIES_HERE and self.drawing_entities():
            self.entities(sector, box)
        if later:
            self.sector_walls(points, edges, later)

    def see(self, points: list[tuple], edges: list) -> int:
        """The points in the view (Render_ViewSectorPoints): 0 when one is too far, 1 when one is near the eye, else
        2. The walls done before it are then this sector's already."""
        matrix, (tx, ty, tz), near = self.view.matrix, self.view.at, False
        while len(self.walls) < len(points):
            self.walls.append(Wall())
        for wall, point, edge in zip(self.walls, points, edges):
            x, z, top, bottom = point[0] + tx, point[1] + tz, ty, ty
            if edge:
                x, z, top, bottom = x + edge[0], z + edge[1], top + edge[4], bottom + edge[5]
            depth = word(x * matrix[2] + z * matrix[8]) >> 14
            wall.x = half(word(x * matrix[0] + z * matrix[6]) >> 14)
            wall.top, wall.next_top = half(point[2] + top), half(point[4] + top)
            wall.bottom, wall.next_bottom = half(point[3] + bottom), half(point[5] + bottom)
            if depth >= TOO_FAR:
                return 0
            near |= depth < NEAR
            wall.depth = half(depth)
        for k in range(len(points)):
            wall, before = self.walls[k], self.walls[(k or len(points)) - 1]
            before.next_x, before.next_depth = wall.x, wall.depth
        return 1 if near else 2

    def clip(self, points: list[tuple], edges: list, raised, floor: int, ceiling: int) -> list[tuple]:
        """The walls cut at the near depth and projected; the floor's polygon, its points as x, y, the ceiling's
        y, the depth's inverse, u and v (Render_ClipSectorWalls)."""
        tables, view, by = self.tables, self.view, self.by
        near, focal, (centre_x, centre_y) = view.near, view.focal, view.centre
        over_base, under_base = view.at[1] + raised[0], view.at[1] + raised[1]
        _animation, _columns, _offset, u_shift, v_shift = tables.entry(floor or ceiling)
        polygon = []
        for k, point in enumerate(points):
            wall, after, edge = self.walls[k], points[(k + 1) % len(points)], edges[k]
            after_edge = edges[(k + 1) % len(points)]
            animation, _columns, _offset, width, _height = tables.entry(point[14])
            _frame, slid_u, slid_v = tables.animation(animation)
            flags, length = point[15], point[24]
            under, under_next = point[20] + under_base, after[20] + under_base
            over, over_next = point[21] + over_base, after[21] + over_base
            if edge:
                under, over = under + edge[3], over + edge[2]
            if after_edge:
                under_next, over_next = under_next + after_edge[3], over_next + after_edge[2]
            u, v = (slid_u >> 1) + (point[12] << 7), slid_v >> 1
            far_u = word(u + (length << width - 1))
            wall.u, wall.next_u = (far_u, u) if flags & REVERSED else (u, far_u)
            wall.a, wall.next_a, wall.b, wall.next_b = (word(value + v) for value in point[6:10])
            flat_u, flat_v, flat_u_next, flat_v_next = point[10], point[11], after[10], after[11]
            depth, next_depth, hidden = wall.depth, wall.next_depth, False
            if depth < near:
                if next_depth < near:
                    hidden = True
                else:
                    part = by[next_depth - depth] * (near - depth) & 0xFFFFFFFF
                    self.shorten(wall, True, part, flags)
                    flags |= START_CUT
                    under, over, flat_u, flat_v = (
                        word(start + (word(end - start) * part >> 24)) for start, end in
                        ((under, under_next), (over, over_next), (flat_u, flat_u_next), (flat_v, flat_v_next)))
                    wall.depth = near
            elif next_depth < near:
                part = by[depth - next_depth] * (near - next_depth) & 0xFFFFFFFF
                self.shorten(wall, False, part, flags)
                flags |= END_CUT
                under_next, over_next, flat_u_next, flat_v_next = (
                    word(end - (word(end - start) * part >> 24)) for start, end in
                    ((under, under_next), (over, over_next), (flat_u, flat_u_next), (flat_v, flat_v_next)))
                wall.next_depth = near
            if hidden:
                wall.flags = flags | HIDDEN | BEHIND
                continue
            scale, next_scale = word(by[wall.depth] * focal) >> 7, word(by[wall.next_depth] * focal) >> 7
            wall.x = half(centre_x + (word((wall.x >> 1) * scale) >> 16))
            wall.next_x = half(centre_x + (word((wall.next_x >> 1) * next_scale) >> 16))
            if floor or ceiling:
                ends = [(wall.next_x, under_next, over_next, flat_u_next, flat_v_next, wall.next_depth, next_scale)]
                if flags & START_CUT:
                    ends.insert(0, (wall.x, under, over, flat_u, flat_v, wall.depth, scale))
                for x, low, high, at_u, at_v, depth, size in ends:
                    polygon.append((x, centre_y + (word((low >> 1) * size) >> 16),
                                    centre_y + (word((high >> 1) * size) >> 16), by[depth],
                                    self.over(word(at_u << u_shift) >> 7, depth, 8),
                                    self.over(word(at_v << v_shift) >> 7, depth, 8)))
            if flags & TWO_SIDED and wall.next_x < wall.x:
                flags |= LATER
            if flags & LATER:
                wall.x, wall.next_x = wall.next_x, wall.x
            if wall.next_x <= wall.x or wall.next_x < self.left or wall.x >= self.right:
                flags |= BEHIND
            else:
                wall.top, wall.next_top, wall.bottom, wall.next_bottom = (
                    half(centre_y + (word((height >> 1) * size) >> 16)) for height, size in
                    ((wall.top, scale), (wall.next_top, next_scale), (wall.bottom, scale),
                     (wall.next_bottom, next_scale)))
            wall.flags = flags
        return polygon

    @staticmethod
    def shorten(wall: Wall, at_start: bool, part: int, flags: int) -> None:
        """One end of a wall moved along it by ``part`` 2^24ths (Render_ClipSegment)."""
        names = [("x", half), ("top", half), ("bottom", half), ("u", word)]
        if flags & TWO_PLACES:
            names += [("a", word), ("b", word)]
        for name, kept in names:
            start, end = getattr(wall, name), getattr(wall, "next_" + name)
            by = word(word(end - start) * part >> 24)
            if at_start:
                setattr(wall, name, kept(start + by))
            else:
                setattr(wall, "next_" + name, kept(end - by))

    # --- The walls ---

    def sector_walls(self, points: list[tuple], edges: list, mask: int) -> int:
        """The walls that are not for later, or with ``mask`` those it names (Render_DrawSectorWalls)."""
        later, tables, top, bottom = 0, self.tables, self.top, self.bottom
        for k, point in enumerate(points):
            wall, left = self.walls[k], len(points) - k
            if (edges[k][6] if edges[k] else point[15]) & WALL_SOLID:
                continue
            if mask:
                if not mask >> left & 1:
                    continue
            elif wall.flags & BEHIND:
                continue
            elif wall.flags & LATER:
                later |= 1 << left
                continue
            if wall.top < bottom or wall.next_top < bottom or wall.bottom >= top or wall.next_bottom >= top:
                animation = tables.entry(point[14])[0]
                if animation:
                    self.wall(wall, point[15], point[14] + tables.animation(animation)[0])
        return later

    def wall(self, wall: Wall, flags: int, texture: int) -> None:
        """A wall column by column (Render_EmitWall)."""
        left, right = wall.x >> 1, wall.next_x + 1 >> 1
        count = right - left
        if count <= 1:
            return
        _animation, columns_at, offset, width, height = self.tables.entry(texture)
        by, over, page, pitch = self.by, self.over, self.page, self.pitch
        ends = (wall.depth, wall.u, wall.top, wall.bottom), (wall.next_depth, wall.next_u, wall.next_top,
                                                             wall.next_bottom)
        (d0, u, low, high), (d1, u_end, low_end, high_end) = reversed(ends) if wall.flags & LATER else ends
        low, high = low << 14, high << 14
        u = over(u, d0, 8)
        du = over(over(u_end, d1, 8) - u, count, 24)
        two = flags & TWO_PLACES
        a = b = da = db = 0
        if two:
            a, b = over(wall.a, d0, 8), over(wall.b, d0, 8)
            da = over(over(wall.next_a, d1, 8) - a, count, 24)
            db = over(over(wall.next_b, d1, 8) - b, count, 24)
        inverse, inverse_end = word(by[d0] << 8), word(by[d1] << 8)
        di = over(word(inverse_end - inverse), count, 24)
        dlow, dhigh = over((low_end << 14) - low, count, 24), over((high_end << 14) - high, count, 24)
        edge = self.left >> 1
        if left < edge:
            if right < edge:
                return
            cut = edge - left
            u, inverse, low, high = word(u + cut * du), word(inverse + cut * di), low + cut * dlow, high + cut * dhigh
            a, b, left, count = word(a + cut * da), word(b + cut * db), edge, right - edge
        edge = self.right >> 1
        if right > edge:
            if left > edge:
                return
            count = edge - left
        if count <= 1:
            return
        self.counts["walls"] += 1
        top, bottom, mask, turn = self.top, self.bottom, (1 << height) - 1, (1 << width) - 1
        columns = self.tables.texels(columns_at, 1 << width)
        texels = self.tables.texels(offset, 256 << height)
        for x in range(2 * left, 2 * (left + count), 2):
            index = inverse >> 12
            if not 0 <= index < COLUMN_FAR:
                return
            row = low >> 14
            rows = (high + 0x3FFF >> 14) - row
            if rows > 0:
                at = by[index]
                near_line = columns[(word(at * (u >> 4)) >> 23) & turn] << height
                far_line = columns[(word(self.anywhere(inverse + (di >> 1) >> 12) * (word(u + (du >> 1)) >> 4)) >> 23)
                                   & turn] << height
                if two:
                    v = word(at * (a >> 4)) >> 8
                    step = over(word((word(b * at) >> 12) - v), rows, 24)
                else:
                    v, step = wall.a << 8, over(wall.b, rows, 16)
                if low < top << 14:
                    v += step * (top - row)
                    rows -= top - row
                    row = top
                if high >= bottom << 14:
                    rows -= 1 + (high >> 14) - bottom
                to = row * pitch + x
                for _ in range(rows):
                    place = v >> 15 & mask
                    one, two_th = texels[near_line + place], texels[far_line + place]
                    if one or two_th:
                        page[to], page[to + 1] = one, two_th
                    to += pitch
                    v += step
                self.counts["columns"] += rows > 0
            inverse, u, low, high = word(inverse + di), word(u + du), low + dlow, high + dhigh
            a, b = word(a + da), word(b + db)

    # --- The floors and ceilings ---

    def cut(self, polygon: list[tuple]) -> list[tuple]:
        """The polygon cut to the box's left and right (Render_BuildFlat)."""
        left, right, kept = self.left, self.right, []

        def moved(one: tuple, two: tuple, bound: int) -> tuple:
            """The first end moved on to the bound, towards the second."""
            part = word(self.inverse(abs(two[0] - one[0])) * abs(bound - one[0]))
            return bound, *(word(a + (word(b - a) * part >> 24)) for a, b in zip(one[1:], two[1:]))

        for k, end in enumerate(polygon):
            start = polygon[k - 1]
            if start[0] < left and end[0] < left or start[0] > right and end[0] > right:
                continue
            if not left <= start[0] <= right:
                start = moved(start, end, left if start[0] < left else right)
            kept.append(start)
            if not left <= end[0] <= right:
                kept.append(moved(end, start, left if end[0] < left else right))
        return kept

    def flat(self, points: list[tuple], texture: int, ceiling: bool) -> None:
        """A floor or a ceiling, from its highest point down (Render_DrawFlat)."""
        if not points:
            return
        top, bottom, heights = self.top, self.bottom, [point[1] for point in points]
        first, last = min(heights), max(heights)
        if first == last or last <= top or first >= bottom:
            return
        animation = self.tables.entry(texture)[0]
        frame, slid_u, slid_v = self.tables.animation(animation)
        _animation, _columns, offset, width, height = self.tables.entry(texture + frame)
        self.texture = self.tables.texels(offset, 1 << width + height)
        self.u_mask, self.v_mask = (1 << width + 15) - 1, (1 << height) - 1 << width
        self.v_shift, self.slid = 15 - width, (slid_u << 7, slid_v << 7)
        edges, by = [len(points)], self.by

        def side(at: int, step: int) -> tuple[list[int], list[int], int, int, int] | None:
            """The next edge of a side that goes down (Render_NextFlatEdge): x, u, v and the depth's inverse, their
            steps a row, its rows, its last point and its first row."""
            if points[at][1] >= bottom:
                return None
            while True:
                start, at = points[at], (at + step) % len(points)
                edges[0] -= 1
                if edges[0] < 0:
                    return None
                end = points[at]
                rows = 0 if end[1] < top else end[1] - start[1]
                if rows > 0:
                    break
            steps = [word((end[0] - start[0]) * (by[rows] >> 8)),
                     *(self.over(word(end[n] - start[n]), rows, 24) for n in (4, 5, 3))]
            values, y = [word(start[0] << 16), start[4], start[5], start[3]], start[1]
            if y < top:
                values = [word(value + change * (top - y)) for value, change in zip(values, steps)]
                rows, y = rows - (top - y), top
            return values, steps, rows, at, y

        at = heights.index(first)
        left_at = right_at = at
        left_rows = right_rows = 0
        left = right = left_steps = right_steps = [0] * 4
        y = first
        while True:
            left_rows -= 1
            if left_rows <= 0:
                found = side(left_at, 1 if ceiling else -1)
                if found is None:
                    return
                left, left_steps, left_rows, left_at, y = found
            right_rows -= 1
            if right_rows <= 0:
                found = side(right_at, -1 if ceiling else 1)
                if found is None:
                    return
                right, right_steps, right_rows, right_at, y = found
            start = left[0] >> SPLIT
            count = (word(right[0] + (1 << SPLIT) - 1) >> SPLIT) - start
            if count > 0:
                self.counts["rows"] += 1
                self.row(y * self.pitch + 2 * start, count, left, right)
            left = [word(value + change) for value, change in zip(left, left_steps)]
            right = [word(value + change) for value, change in zip(right, right_steps)]
            y += 1
            if y >= bottom:
                return

    def row(self, to: int, count: int, left: list[int], right: list[int]) -> None:
        """A row between its two ends (Render_DrawFlat's body, Render_DrawFloorRow)."""
        by, (_x, u, v, inverse), (_x, u_end, v_end, inverse_end) = self.by, left, right
        scale, (slid_u, slid_v) = by[count] >> 8, self.slid
        if count <= LONG_ROW:
            depth, far = self.anywhere(inverse >> 4), self.anywhere(inverse_end >> 4)
            start_u, start_v = word((u >> 8) * depth) >> 4, word((v >> 8) * depth) >> 4
            step_u = word((word((word((u_end >> 8) * far) >> 4) - start_u) >> 8) * scale) >> 8
            step_v = word((word((word((v_end >> 8) * far) >> 4) - start_v) >> 8) * scale) >> 8
            self.span(to, count, start_u + slid_u, start_v + slid_v, step_u, step_v)
            return
        change = word(word(inverse_end - inverse) * scale >> 12)
        du = word((word(u_end - u) >> 8) * scale) >> 4
        dv = word((word(v_end - v) >> 8) * scale) >> 4
        depth = self.anywhere(inverse >> 4)
        at_u, at_v = word((u >> 8) * depth) >> 4, word((v >> 8) * depth) >> 4
        while count > 0:
            inverse, u, v = word(inverse + change), word(u + du), word(v + dv)
            depth, old_u, old_v = self.anywhere(inverse >> 4), at_u, at_v
            at_u, at_v = word((u >> 8) * depth) >> 4, word((v >> 8) * depth) >> 4
            self.span(to, min(count, SPAN), old_u + slid_u, old_v + slid_v, word(at_u - old_u) >> 4,
                      word(at_v - old_v) >> 4)
            to += 2 * SPAN
            count -= SPAN

    def span(self, to: int, count: int, u: int, v: int, du: int, dv: int) -> None:
        """Texels evenly apart (Render_DrawFlatSpan). A byte written in video memory covers its halfword."""
        page, texture, u_mask, v_mask, shift = self.page, self.texture, self.u_mask, self.v_mask, self.v_shift
        for to in range(to, to + 2 * count, 2):
            page[to] = page[to + 1] = texture[(v >> shift & v_mask) + ((u & u_mask) >> 15)]
            u += du
            v += dv
