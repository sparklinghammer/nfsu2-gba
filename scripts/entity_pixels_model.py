r"""The entities of a race frame drawn over its track, as the game's renderer draws them.

``sector_pixels_model.Painter`` draws the sky, the walls, the floors and the ceilings; ``Scene`` adds what stands in
the sectors, the way ``Render_DrawBox`` does it when ``World.routines`` is set:

* a box whose sector has no corner near the eye draws its entities with it, after the sector seen through it and
  before the walls kept for later; the others wait for a second pass, over the whole picture;
* ``Render_AddSectorEntities`` lists the entities of the box's sector, or of each sector of its chain, each once a
  frame (``gEntitiesAdded``), **from the farthest to the nearest**: an entity at least as far as the farthest so
  far goes first, any other before the first one no farther than it. The distance is the square of the one on the
  ground, over 256;
* ``Render_DrawEntities`` goes through the list. A piece of the track nearer than 13,999 units draws its own sector,
  in the same rectangle. Any other nearer than 9,999 units, ahead and not wholly above or below the rectangle, is
  drawn: as a **picture stretched** over its size on the screen (``Render_DrawScaledPicture``) when it has no model
  or stands further than 4,096, else as **one or two models** (``Render_ModelEnd``). An entity with the flag 1 is
  drawn over the whole width, and leaves the rectangle so;
* a picture covers two pixels a texel across, texel 0 left undrawn; far, a picture of the scenery takes the smaller
  one after it, a quarter of the size;
* a model's points are turned by its ground record's transform and projected; a polygon facing the eye is cut to
  the rectangle (``Render_ClipPolygon``, the left and right first, its bottom row kept) and drawn row by row, a
  texel a pixel, with no texel left undrawn (``Render_DrawSpan8``).

The game calls the routines of what sleeps as it lists them; ``Scene`` does not: it draws the entities as they are
once the frame is drawn. ``probe_sector_pixels.py`` compares the whole page with the game's.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from drawn_sectors_model import NONE, NODE_CHAIN, Box, View, half, word  # noqa: E402
from sector_pixels_model import Painter, Tables  # noqa: E402

ENTITY_BYTES, MODEL_BYTES, GROUND_BYTES = 0xA4, 40, 48
STATUS_SHOWN = 0x4
WHOLE_WIDTH, ALWAYS, OWN_TEXTURE, SECTOR, NO_SMALL = 0x01, 0x02, 0x08, 0x10, 0x40   # an entity's flags
PORTAL_DEPTH, DRAWN_DEPTH, FAR, MIDDLE, MODEL_FAR = 13999, 9999, 0x1000, 0x200, 0x6000
NO_GROUND = 0xFF
MODEL_TEXTURED = 1


class Things:
    """The world's tables the entities are drawn from (struct World)."""

    def __init__(self, read, entities: int, heads: int, assets: int, bank: int, grounds: int, models: int,
                 points: int, indices: int, tex_indices: int, tex_points: int, sizes: int,
                 whole: tuple[int, int]) -> None:
        self.read, self.entities_at, self.heads_at, self.assets_at, self.bank = read, entities, heads, assets, bank
        self.grounds_at, self.models_at, self.points_at, self.indices_at = grounds, models, points, indices
        self.tex_indices_at, self.tex_points_at, self.sizes_at, self.whole = tex_indices, tex_points, sizes, whole
        self._entities: dict[int, dict] = {}

    def entity(self, number: int) -> dict:
        if number not in self._entities:
            raw = self.read(self.entities_at + ENTITY_BYTES * number, ENTITY_BYTES)
            next_one, = struct.unpack_from("<H", raw, 2)
            status, flags, x, y, z = struct.unpack_from("<2H3i", raw, 8)
            self._entities[number] = {
                "number": number, "next": next_one, "status": status, "flags": flags, "x": x, "y": y, "z": z,
                "kind": struct.unpack_from("<h", raw, 0x36)[0], "time": struct.unpack_from("<H", raw, 0x44)[0],
                "frame": struct.unpack_from("<H", raw, 0x46)[0], "picture": struct.unpack_from("<H", raw, 0x48)[0],
                "second": struct.unpack_from("<h", raw, 0x64)[0], "scale": struct.unpack_from("<h", raw, 0x70)[0],
                "texture": struct.unpack_from("<I", raw, 0x84)[0], "ground": raw[0x88]}
        return self._entities[number]

    def head(self, sector: int) -> int:
        return struct.unpack("<H", self.read(self.heads_at + 2 * sector, 2))[0]

    def asset(self, number: int) -> tuple[int, ...]:
        """flags, offset, width, height, small width, small height, width as a shift."""
        raw = self.read(self.assets_at + 36 * number, 36)
        return (*struct.unpack_from("<2xH4xI2H", raw), *struct.unpack_from("<2H", raw, 0x1A), raw[0x1E])

    def ground(self, number: int) -> tuple[int, ...]:
        return struct.unpack("<12i", self.read(self.grounds_at + GROUND_BYTES * number, GROUND_BYTES))

    def model(self, number: int) -> tuple[int, ...]:
        """first point, index, texture point, texture index, size; flags, polygons, points."""
        raw = self.read(self.models_at + MODEL_BYTES * number, MODEL_BYTES)
        return (*struct.unpack_from("<3i", raw), *struct.unpack_from("<2i", raw, 0x18),
                *struct.unpack_from("<3H", raw, 0x20))


class Texels:
    """Bytes read by address, a block at a time."""

    def __init__(self, read, at: int, size: int) -> None:
        self.read, self.at = read, at
        try:
            self.block = read(at, size)
        except ValueError:
            self.block = b""

    def __getitem__(self, address: int) -> int:
        offset = address - self.at
        if 0 <= offset < len(self.block):
            return self.block[offset]
        return self.read(address & 0xFFFFFFFF, 1)[0]


class Scene(Painter):
    """A frame's track and entities over ``page``."""

    def __init__(self, tables: Tables, things: Things, view: View, page: bytearray, pitch: int = 240) -> None:
        super().__init__(tables, view, page, pitch)
        self.things = things
        self.added: set[int] = set()
        self.first, self.farthest = NONE, -1
        self.order: dict[int, int] = {}            # nextDrawn
        self.distance: dict[int, int] = {}
        self.counts.update(pictures=0, models=0, polygons=0, portals=0)

    def drawing_entities(self) -> bool:
        return True

    # --- The list ---

    def entities(self, sector: int, box: Box) -> None:
        self.first, self.farthest, things = NONE, -1, self.things
        if self.tables.node(sector)[4] & NODE_CHAIN:
            following = self.tables.node(sector)[5]
            while following != NONE:
                if (head := things.head(following)) != NONE:
                    self.add(head)
                following = self.tables.node(following)[5]
        elif (head := things.head(sector)) != NONE:
            self.add(head)
        self.draw_list(box)

    def add(self, number: int) -> None:
        """Render_AddEntities."""
        matrix, (tx, _ty, tz) = self.view.matrix, self.view.at
        while number != NONE:
            thing = self.things.entity(number)
            if number not in self.added:
                self.added.add(number)
                if thing["picture"] and thing["status"] & STATUS_SHOWN:
                    x, z = tx + (thing["x"] >> 8), tz + (thing["z"] >> 8)
                    across = word(x * matrix[0] + z * matrix[6]) >> 14
                    depth = word(x * matrix[2] + z * matrix[8]) >> 14
                    distance = self.distance[number] = word(across * across + depth * depth) >> 8
                    if depth > 0:
                        self.insert(number, distance)
            number = thing["next"]

    def insert(self, number: int, distance: int) -> None:
        if distance >= self.farthest:
            self.farthest, self.order[number], self.first = distance, self.first, number
            return
        previous = self.first
        following = self.order[previous]
        while following != NONE:
            if self.distance[following] <= distance:
                break
            previous, following = following, self.order[following]
        self.order[number], self.order[previous] = following, number

    # --- The drawing ---

    def draw_list(self, box: Box) -> None:
        """Render_DrawEntities."""
        number = self.first
        while number != NONE:
            self.draw_one(self.things.entity(number), box)
            number = self.order[number]

    def draw_one(self, thing: dict, box: Box) -> None:
        view, things, by = self.view, self.things, self.by
        if thing["flags"] & WHOLE_WIDTH:
            self.left, self.right = things.whole
        else:
            self.left, self.right = box.left & 0xFFFF, box.right & 0xFFFF
        matrix, (tx, ty, tz) = view.matrix, view.at
        x, z = tx + (thing["x"] >> 8), tz + (thing["z"] >> 8)
        across = word(x * matrix[0] + z * matrix[6]) >> 14
        depth = word(x * matrix[2] + z * matrix[8]) >> 14
        height = word(ty + (thing["y"] >> 8))
        if thing["flags"] & SECTOR:
            if depth & 0xFFFFFFFF <= PORTAL_DEPTH:
                self.counts["portals"] += 1
                self.box(thing["kind"], Box(thing["kind"], self.left, self.right, self.top, self.bottom, 0, 0,
                                            NONE))
            return
        if depth & 0xFFFFFFFF > DRAWN_DEPTH:
            return
        scale = word(by[depth] * view.focal) >> 8
        size = word(scale << 9) >> 16
        y = view.centre[1] + (word(scale * height) >> 16)
        if not self.top - size < y < self.bottom + size:
            return
        lod = 0 if thing["flags"] & ALWAYS else depth
        asset, kind = thing["picture"], thing["kind"]
        if kind and lod > FAR:
            if thing["flags"] & NO_SMALL:
                lod = MIDDLE
            else:
                asset += 1
        asset += thing["frame"] + (thing["time"] >> 8)
        entry = things.asset(asset)
        if thing["flags"] & OWN_TEXTURE:
            texture = thing["texture"]
            if lod > FAR:
                before = things.asset(asset - 1)
                texture = word(texture + before[2] * before[3]) & 0xFFFFFFFF
        else:
            texture = things.bank + entry[1]
        if lod > FAR or not kind:
            self.picture(thing, entry, asset, texture, across, depth, height)
        else:
            self.models(thing, entry, texture, kind + (lod >= MIDDLE))

    def picture(self, thing: dict, entry: tuple, asset: int, texture: int, across: int, depth: int,
                height: int) -> None:
        """Its picture over its size on the screen."""
        view, things = self.view, self.things
        width, tall = entry[2], entry[3]
        half_width, full = thing["scale"] * width, thing["scale"] * tall
        scale = word(self.by[depth] * view.focal) >> 8
        centre_x, centre_y = view.centre
        left = centre_x + (word((across - (half_width >> 9)) * scale) >> 16)
        right = centre_x + (word((across + (half_width >> 9)) * scale) >> 16)
        top = centre_y + (word((height - ((full >> 9) << 1)) * scale) >> 16)
        bottom = centre_y + (word(height * scale) >> 16)
        if entry[4] or entry[5]:
            width, tall = entry[4], entry[5]
        if depth >= FAR and not thing["kind"] and not entry[0] & 0x10:
            entry = things.asset(asset + 1)
            width, tall, texture = width >> 2, tall >> 2, things.bank + entry[1]
        self.counts["pictures"] += 1
        self.stretch((left, top, right, bottom), width, tall, entry[6], entry[3], texture)

    def stretch(self, rect: tuple[int, int, int, int], width: int, tall: int, shift: int, rows: int,
                texture: int) -> None:
        """Render_DrawScaledPicture: a part of a texture, from its corner, over the rectangle; texel 0 undrawn."""
        left, top, right, bottom = rect
        across, down = right - left, bottom - top
        if not across or not down:
            return
        step_u = word((self.anywhere(across) >> 8) * width << 1)
        step_v = word((self.anywhere(down) >> 8) * tall)
        u, v = 0, 0
        if top < self.top:
            cut = self.top - top
            if bottom < self.top:
                return
            v = word(v + (self.anywhere(down if down else 1) >> 8) * tall * cut)
            top, down = self.top, down - cut
        if bottom >= self.bottom:
            if top >= self.bottom:
                return
            down -= bottom - self.bottom
        if left < self.left:
            if not across or right < self.left:
                return
            cut = self.left - left
            u = word(u + (self.anywhere(across) >> 8) * (cut * width))
            left, across = self.left, across - cut
        if right >= self.right:
            if left >= self.right:
                return
            across -= right - self.right
        across = (across >> 1) + 1
        if down <= 0 or across <= 0:
            return
        texels = Texels(self.things.read, texture, rows << shift)
        page, pitch = self.page, self.pitch
        to = top * (pitch >> 1) * 2 + (left >> 1) * 2
        for _ in range(down):
            row, at = texture + ((v >> 16) << shift), u
            v = word(v + step_v)
            for column in range(to, to + 2 * across, 2):
                texel = texels[row + ((at & 0xFFFFFFFF) >> 16)]
                if texel:
                    page[column] = page[column + 1] = texel
                at = word(at + step_u)
            to += pitch

    # --- The models ---

    def models(self, thing: dict, entry: tuple, texture: int, kind: int) -> None:
        ground = thing["ground"]
        if ground == NO_GROUND:
            return
        second = thing["second"]
        if second < 0:
            pairs = [(-second, ground + 1), (kind - 1, ground)]
        elif second:
            pairs = [(kind - 1, ground), (second, ground + 1)]
        else:
            pairs = [(kind - 1, ground)]
        for model, part in pairs:
            self.model(model, part, entry, texture)

    def model(self, number: int, part: int, entry: tuple, texture: int) -> None:
        """Render_ModelBegin and Render_ModelEnd."""
        things, by, view = self.things, self.by, self.view
        first_point, first_index, first_tex, first_tex_index, first_size, flags, polygons, count = \
            things.model(number)
        m0, m1, m2, m3, m4, m5, m6, m7, m8, t0, t1, t2 = things.ground(part)
        centre_x, centre_y = view.centre
        raw = things.read(things.points_at + 6 * first_point, 6 * count) if count else b""
        projected = []
        for x, y, z in struct.iter_unpack("<3h", raw):
            depth = word(t2 + (word(x * m2 + y * m5 + z * m8) >> 14))
            if depth & 0xFFFFFFFF > MODEL_FAR:
                return
            scale = word(by[depth] * view.focal) >> 8
            projected.append((half(centre_x + (word(scale * word(t0 + (word(x * m0 + y * m3 + z * m6) >> 14))) >> 16)),
                              half(centre_y + (word(scale * word(t1 + (word(x * m1 + y * m4 + z * m7) >> 14))) >> 16))))
        self.counts["models"] += 1
        sizes = things.read(things.sizes_at + first_size, polygons)
        corners = sum(sizes)
        indices = struct.unpack(f"<{corners}H", things.read(things.indices_at + 2 * first_index, 2 * corners))
        tex_indices = struct.unpack(f"<{corners}H", things.read(things.tex_indices_at + 2 * first_tex_index,
                                                                2 * corners))
        if flags & MODEL_TEXTURED and not things.tex_points_at:
            return
        tex_at = things.tex_points_at + (4 * first_tex if flags & MODEL_TEXTURED else 0)
        texels = Texels(things.read, texture, entry[3] << entry[6])
        at = 0
        for size in sizes:
            own = indices[at:at + size]
            (x0, y0), (x1, y1), (x2, y2) = (projected[k] for k in own[:3])
            if word((x2 - x0) * (y1 - y0) - (x1 - x0) * (y2 - y0)) >= 0:
                corners_uv = [struct.unpack("<2H", things.read(tex_at + 4 * k, 4)) for k in tex_indices[at:at + size]]
                self.polygon([(*projected[k], *uv) for k, uv in zip(own, corners_uv)], entry, texels)
            at += size

    def polygon(self, corners: list[tuple[int, int, int, int]], entry: tuple, texels: Texels) -> None:
        """Render_DrawTexturedPolygon: x, y, u and v at each corner."""
        left, top, right, bottom = self.left, self.top, self.right, self.bottom
        out_x = out_y = False
        inside_x = inside_y = 0
        for x, y, _u, _v in corners:
            if x >= right or x < left:
                out_x = True
            else:
                inside_x += 1
            if y >= bottom or y < top:
                out_y = True
            else:
                inside_y += 1
        if not inside_x or not inside_y:
            return
        if out_x:
            corners = clip(corners, left, right, False, self.anywhere)
        if out_y and corners:
            corners = clip(corners, top, bottom, True, self.anywhere)
        if not corners:
            return
        self.counts["polygons"] += 1
        shift, height = entry[6], entry[3]
        ys = [corner[1] for corner in corners]
        first = ys.index(min(ys))
        row = min(ys)
        edges = [len(corners)]
        by = self.by

        def side(at: int, step: int):
            """Render_NextRightEdge (down the list) or Render_NextLeftEdge (up it)."""
            top_y = corners[at][1]
            while True:
                previous, at = at, (at + step) % len(corners)
                edges[0] -= 1
                if edges[0] < 0:
                    return None
                rows = corners[at][1] - top_y
                if rows < 0:
                    return None
                if rows > 0:
                    break
            inverse = by[rows] >> 8
            start, end = corners[previous], corners[at]
            u = (start[2] << shift) >> 7
            v = start[3] * height >> 7
            return (word(start[0] << 16), u, v, word((end[0] - start[0]) * inverse),
                    word(((end[2] << shift >> 7) - u) * inverse) >> 16,
                    word(((end[3] * height >> 7) - v) * inverse) >> 16, rows, at)

        right_rows = left_rows = 0
        right_at = left_at = first
        rx = ru = rv = rdx = rdu = rdv = lx = lu = lv = ldx = ldu = ldv = 0
        while True:
            right_rows -= 1
            if right_rows <= 0:
                found = side(right_at, -1)
                if found is None:
                    return
                rx, ru, rv, rdx, rdu, rdv, right_rows, right_at = found
            left_rows -= 1
            if left_rows <= 0:
                found = side(left_at, 1)
                if found is None:
                    return
                lx, lu, lv, ldx, ldu, ldv, left_rows, left_at = found
            if rx > lx:
                start = lx >> 16
                count = (word(rx + 0xFFFF) >> 16) - start
                if count:
                    inverse = by[count] >> 8
                    self.texel_span(row * self.pitch + start, count, lu, lv, word((ru - lu) * inverse) >> 16,
                              word((rv - lv) * inverse) >> 16, texels, shift)
            rx, ru, rv = word(rx + rdx), word(ru + rdu), word(rv + rdv)
            lx, lu, lv = word(lx + ldx), word(lu + ldu), word(lv + ldv)
            row += 1

    def texel_span(self, to: int, count: int, u: int, v: int, du: int, dv: int, texels: Texels, shift: int) -> None:
        """Render_DrawSpan8: the texels one a byte, the address stepped by whole texels and the fractions' carries."""
        address = texels.at + ((v >> 8) << shift) + (u >> 8)
        u_part, v_part = (u & 0xFF) << 24, (v & 0xFF) << 24
        u_step, v_step = (du & 0xFF) << 24, (dv & 0xFF) << 24
        whole, line, page = (du >> 8) + ((dv >> 8) << shift), 1 << shift, self.page
        self.counts["spans"] = self.counts.get("spans", 0) + 1
        for at in range(to, to + count):
            if 0 <= at < len(page):
                page[at] = texels[address]
            u_part += u_step
            address += whole + (u_part >> 32)
            u_part &= 0xFFFFFFFF
            v_part += v_step
            address += line * (v_part >> 32)
            v_part &= 0xFFFFFFFF


def clip(corners: list[tuple[int, int, int, int]], low: int, high: int, down: bool, inverse) -> list[tuple]:
    """A pass of Render_ClipPolygon: each edge cut to the band (Render_ClipEdge), the points kept as halfwords."""
    kept = []
    for k, start in enumerate(corners):
        end = corners[(k + 1) % len(corners)]
        cut = cut_edge(low, high, start, end, down, inverse)
        if cut is None:
            continue
        one, two, end_cut = cut
        kept.append(one)
        if end_cut:
            kept.append(two)
    return kept


def cut_edge(low: int, high: int, start: tuple, end: tuple, down: bool, inverse):
    """Render_ClipEdge: the edge's ends moved onto the band's bounds; None when it lies beyond one."""
    def order(point):
        x, y, u, v = point
        return (y, x, v, u) if down else (x, y, u, v)

    (a0, b0, c0, d0), (a1, b1, c1, d1) = order(start), order(end)
    if a0 < low or a0 > high:
        if a0 < low and a1 < low or a0 > high and a1 > high:
            return None
        length, cut, a0 = (a1 - a0, low - a0, low) if a0 < low else (a0 - a1, a0 - high, high)
        part = word(cut * (inverse(length) >> 8))
        b0, c0, d0 = (word(one + (word(word(two - one) * part) >> 16)) for one, two in ((b0, b1), (c0, c1), (d0, d1)))
    end_cut = a1 < low or a1 > high
    if end_cut:
        length, cut, a1 = (a0 - a1, low - a1, low) if a1 < low else (a1 - a0, a1 - high, high)
        part = word(cut * (inverse(length) >> 8))
        b1, c1, d1 = (word(two + (word(word(one - two) * part) >> 16)) for one, two in ((b0, b1), (c0, c1), (d0, d1)))

    def back(a, b, c, d):
        x, y, u, v = (b, a, d, c) if down else (a, b, c, d)
        return half(x), half(y), u & 0xFFFF, v & 0xFFFF

    return back(a0, b0, c0, d0), back(a1, b1, c1, d1), end_cut
