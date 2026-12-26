r"""Which sectors, and so which entities, a race frame draws, worked out as the game's renderer does.

A frame goes through the plan from the sector the camera looks into. ``Render_ListBoxes`` lists the *boxes*, the
rectangles of the screen through which a sector is seen:

* the first is the whole window and the camera's sector (the one drawn for it, when it has one: ``drawn``);
* each box gives one for every open side of its sector seen through it (``Render_AddBoxes``), its left and right
  the side's ends on the screen kept within the box, five steps away from the first at most. A side with an end
  further ahead than 0x6000 units ends the walk of that sector, the sides after it not looked at;
* the first box whose sector has another inside (``inner``) gives one for it, the whole window wide;
* the list is walked as long as it holds twenty boxes or fewer;
* the boxes of a sector seen more than once are made one, from the leftmost to the rightmost.

``Render_DrawBoxes`` then draws them from the last to the first. A sector with a corner 0x6000 units ahead or more
is not drawn. One with no corner nearer than 0x200 has its entities drawn with it; the others have theirs drawn in
a second pass, over the whole picture, unless the side they are seen through carries the bit 0x800. A chain of
sectors is drawn sector by sector, and the sector seen through a floor or a ceiling (``through``) with the one it
belongs to.

An entity is looked at once a frame, with the first box of its sector that comes to its entities. One that does
not run every frame has its routine called there: that is how a *sleeping* spawn point makes a vehicle. If the
renderer may show it and it is ahead of the eye, then: a piece of the track (``FLAG_SECTOR``) nearer than 13,999
units is drawn as a box of its own, with the entities standing in it; any other, nearer than 9,999 units and not
wholly above or below the window, is *marked as drawn* (``FLAG_DRAWN``), whatever its place from left to right.

The next frame's opponents and vehicles read the mark: a car stuck out of sight is put back on the path sooner, a
thrown vehicle out of sight goes sooner, and only a marked one gets a ground record.

``probe_drawn_sectors.py`` compares this model with the game.
"""

from __future__ import annotations

import struct
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

import car_transform_model as car_transform  # noqa: E402
import race_camera_model as camera  # noqa: E402

NONE = 0xFFFF
RECIPROCALS, RECIPROCAL_COUNT = 0x75B738, 0x10000   # sReciprocals, 32,767 words: what follows may be read too
PLAIN_KINDS = 4                 # a box this many steps away still looks for others
MOST_BOXES = 20                 # the list is walked while it holds no more
MOST_IN_GROUP = 7               # the boxes of one sector that its group has room for
GROUP, GROUP_BYTES = 8, 0x12C0  # World.groups
GAME_BOXES = 64                 # World.boxes: 0x400 bytes
BOX_BYTES = 16
TOO_FAR, NEAR = 0x6000, 0x200   # a side or a corner ahead; a corner too near for the first pass
SIDE_ONE_PASS = 0x800           # a side's flag: what is seen through it is drawn in one pass
NODE_CHAIN, PLANE_HIDDEN = 0x08, 0x40
MERGED, ONE_PASS = 0x08, 0x80   # a box's flags
STATUS_IN_USE, STATUS_RUN, STATUS_SHOWN = 0x1, 0x2, 0x4
FLAG_DRAWN, FLAG_SECTOR = 0x04, 0x10
PORTAL_DEPTH, MARK_DEPTH = 13999, 9999
TYPE_TRIGGER, TRIGGER_NEAR, TRIGGER_HEIGHT = 16, 0x7FFF, 0x80   # what takes the view as the player comes by
STATUS_LIVE, FLAG_ALWAYS, RUNNING, ENDED = 0x7, 0x02, 1, (2, 4)
PAGE = 240, 160
RANDOM_TABLE = 0x757538                             # sRandomTable, read by Random_Next


def word(value: int) -> int:
    """A signed 32-bit word."""
    return (value + 0x80000000) % 0x100000000 - 0x80000000


def half(value: int) -> int:
    return (value + 0x8000) % 0x10000 - 0x8000


class View(NamedTuple):
    """What the camera hands the drawing (``race_camera_model.Screen``, and gRaceView's near and focal)."""

    matrix: tuple[int, ...]                     # nine words, in 16384ths
    at: tuple[int, int, int]                    # minus the eye's place, in units
    centre: tuple[int, int]
    window: tuple[int, int, int, int]           # left, top, right, bottom
    focal: int
    near: int = 64


class Box:
    """A rectangle of the screen through which a sector is seen (struct ViewBox)."""

    __slots__ = ("sector", "left", "right", "top", "bottom", "flags", "kind", "parent")

    def __init__(self, sector: int, left: int, right: int, top: int, bottom: int, flags: int = 0, kind: int = 0,
                 parent: int | None = None) -> None:
        self.sector, self.left, self.right, self.top, self.bottom = sector, left, right, top, bottom
        self.flags, self.kind, self.parent = flags, kind, parent

    def listed(self) -> tuple[int, ...]:
        """What the list alone settles: the drawing sets ONE_PASS on some of its boxes."""
        return self.sector, self.left, self.right, self.top, self.bottom, self.flags & MERGED, self.kind


class Thing(NamedTuple):
    """An entity as the renderer looks at it."""

    number: int
    sector: int
    x: int                                      # in 256ths of a unit
    y: int
    z: int
    status: int
    flags: int
    picture: int
    mesh: int = 0

    @classmethod
    def read(cls, entity: bytes) -> Thing:
        if len(entity) < 0x7A:
            raise ValueError("an entity has 164 bytes")
        number, = struct.unpack_from("<H", entity)
        status, flags, x, y, z = struct.unpack_from("<2H3i", entity, 8)
        return cls(number, struct.unpack_from("<H", entity, 0x78)[0], x, y, z, status, flags,
                   struct.unpack_from("<H", entity, 0x48)[0], struct.unpack_from("<H", entity, 0x36)[0])


class Plan:
    """A city's sectors and their sides, as the drawing reads them, from a ``player_model.World``."""

    def __init__(self, rom: bytes, world) -> None:
        self.reciprocals = struct.unpack_from(f"<{RECIPROCAL_COUNT}i", rom, RECIPROCALS)
        # A plane's sector is hidden by the plane's flag, which is the sector's own: no track has one.
        self.sectors = [(sector["flags"], bool(sector["plane"] != NONE and sector["flags"] & PLANE_HIDDEN),
                         sector["drawn"], sector["inner"], sector["through"], sector["next"] & 0xFFFF,
                         [(side["x"], side["z"], side["across"], side["flags"] & SIDE_ONE_PASS)
                          for side in world.corners(number)])
                        for number, sector in enumerate(world.sectors)]
        if any(number != NONE and number >= len(self.sectors)
               for sector in self.sectors for number in (*sector[2:6], *(side[2] for side in sector[6]))):
            raise ValueError("a sector names another that the plan does not have")

    def chain(self, number: int) -> list[int]:
        """The sectors of a chain, from the one that holds it."""
        found, at = [], self.sectors[number][5]
        while at != NONE:
            if at in found:
                raise ValueError(f"sector {number}: its chain comes back on itself")
            found.append(at)
            at = self.sectors[at][5]
        return found


# --- The boxes --------------------------------------------------------------------------------

def sides_seen(plan: Plan, view: View, box: Box, first: bool) -> list[Box]:
    """The boxes seen through a box, one a side at most (Render_AddBoxes)."""
    m0, m2, m6, m8 = view.matrix[0], view.matrix[2], view.matrix[6], view.matrix[8]
    (tx, _ty, tz), near, focal, centre = view.at, view.near, view.focal, view.centre[0]
    found, sides = [], plan.sectors[box.sector][6]
    seen = [(word((x + tx) * m0 + (z + tz) * m6) >> 14, word((x + tx) * m2 + (z + tz) * m8) >> 14)
            for x, z, _across, _flag in sides]

    def part(value: int, by: int) -> int:
        """The value over ``by`` and one more, by the table (Render_DivideLong24)."""
        return word(value) * plan.reciprocals[by] >> 24

    for k, (_x, _z, across, one_pass) in enumerate(sides):
        if across == NONE:
            continue
        (px0, depth0), (px1, depth1) = seen[k], seen[k + 1 - len(sides)]
        if depth0 > TOO_FAR or depth1 > TOO_FAR:
            break
        if depth0 < near and depth1 < near:
            continue
        cut_left = cut_right = False
        if depth0 < near:
            px0, depth0, cut_left = px0 + part((near - depth0) * (px1 - px0), depth1 - depth0), near, True
        elif depth1 < near:
            px1, depth1, cut_right = px1 - part((near - depth1) * (px1 - px0), depth0 - depth1), near, True
        x0 = centre + (word((word(plan.reciprocals[depth0] * focal) >> 7) * (px0 >> 1)) >> 16)
        x1 = centre + (word((word(plan.reciprocals[depth1] * focal) >> 7) * (px1 >> 1)) >> 16)
        if first and x0 > x1:
            x0, x1 = x1, x0
        if x0 >= x1 or x1 < box.left & 0xFFFF or x0 >= box.right & 0xFFFF:
            continue
        left, top, right, bottom = view.window
        found.append(Box(across, left if cut_left else max(x0, box.left), right if cut_right else min(x1, box.right),
                         top, bottom, ONE_PASS if one_pass else box.flags & ONE_PASS, box.kind + 1))
    return found


def list_boxes(plan: Plan, view: View, sector: int, merged: int = GAME_BOXES) -> list[Box]:
    """The frame's boxes from the camera's sector (Render_ListBoxes, then Render_MergeBoxes, or only its first
    ``merged`` boxes)."""
    if not 0 <= sector < len(plan.sectors):
        raise ValueError(f"there is no sector {sector}")
    left, top, right, bottom = view.window
    shown = plan.sectors[sector][2]
    boxes = [Box(shown if shown != NONE else sector, left, right, top, bottom, parent=0)]
    groups = bytearray(GROUP_BYTES)             # World.groups: a count and seven boxes a sector
    inside, at = False, 0
    while at < len(boxes) <= MOST_BOXES:
        box = boxes[at]
        if box.kind <= PLAIN_KINDS:
            for seen in sides_seen(plan, view, box, at == 0):
                group = GROUP * seen.sector
                groups[group] += 1
                if groups[group] <= MOST_IN_GROUP:
                    groups[group + groups[group]] = len(boxes)
                boxes.append(seen)
        inner = plan.sectors[box.sector][3]
        if not inside and inner != NONE:
            boxes.append(Box(inner, left, right, box.top, box.bottom, 0, box.kind, box.sector))
            inside = True
        at += 1
    for box in boxes[:merged]:
        group, count = GROUP * box.sector, groups[GROUP * box.sector]
        if box.flags & MERGED or count < 2:
            continue
        # Seen more than seven times, the game reads on into the next sector's group.
        together = [boxes[number] for number in groups[group + 1:group + 1 + count]]
        for other in together[1:]:
            other.flags |= MERGED
        together[0].left = min(other.left for other in together)
        together[0].right = max(other.right for other in together)
    return boxes


def read_boxes(raw: bytes, count: int) -> list[Box]:
    """The boxes the game keeps (World.boxes, World.boxCount)."""
    if not 0 <= count <= GAME_BOXES or len(raw) < BOX_BYTES * count:
        raise ValueError(f"{count} boxes do not fit in {len(raw)} bytes")
    return [Box(sector, left, right, top, bottom, flags, kind, parent) for
            sector, left, right, top, bottom, flags, kind, parent
            in struct.iter_unpack("<H4h3H", raw[:BOX_BYTES * count])]


# --- The drawing --------------------------------------------------------------------------------

class Drawing:
    """One frame drawn: ``marked``, the entities marked as drawn; ``called``, the sleeping ones whose routine
    the renderer calls, in its order; ``drawn``, the sectors drawn."""

    def __init__(self, plan: Plan, view: View, boxes: list[Box], things: Iterable[Thing],
                 call: Callable[[int], None] | None = None) -> None:
        """``call`` is given each sleeping entity's number as the renderer comes to it."""
        self.plan, self.view, self.call = plan, view, call
        self.heads: dict[int, list[Thing]] = {}
        for thing in things:
            self.heads.setdefault(thing.sector, []).append(thing)
        self.marked: set[int] = set()
        self.called: list[int] = []
        self.drawn: set[int] = set()
        self.looked_at: list[int] = []          # in the order it comes to them
        flags = [box.flags for box in boxes]
        for number in range(len(boxes) - 1, -1, -1):
            if not flags[number] & MERGED:
                flags[number] = self.draw(boxes[number].sector, boxes[number], flags[number])
        for number in range(len(boxes) - 1, -1, -1):
            if not flags[number] & (MERGED | ONE_PASS) and not self.plan.sectors[boxes[number].sector][1]:
                self.entities(boxes[number].sector, boxes[number])

    def draw(self, sector: int, box: Box, flags: int) -> int:
        """A box in the first pass (Render_DrawBox); the box's flags after it."""
        kind, hidden, _drawn, _inner, through, _next, sides = self.plan.sectors[sector]
        if hidden:
            return flags
        if kind & NODE_CHAIN:
            for link in self.plan.chain(sector):
                flags = self.draw(link, box, flags)
            return flags
        m2, m8, (tx, _ty, tz) = self.view.matrix[2], self.view.matrix[8], self.view.at
        depths = [word((x + tx) * m2 + (z + tz) * m8) >> 14 for x, z, _across, _flag in sides]
        if max(depths) >= TOO_FAR:
            return flags
        if min(depths) >= NEAR:
            flags |= ONE_PASS
        self.drawn.add(sector)
        if through != NONE:
            self.draw(through, box, 0)
        if flags & ONE_PASS:
            self.entities(sector, box)
        return flags

    def entities(self, sector: int, box: Box) -> None:
        """The entities of a sector, or of its chain (Render_AddSectorEntities, then Render_DrawEntities)."""
        listed = []
        for at in self.plan.chain(sector) if self.plan.sectors[sector][0] & NODE_CHAIN else (sector,):
            for thing in self.heads.get(at, ()):
                if thing.number in self.looked_at:
                    continue
                self.looked_at.append(thing.number)
                if thing.picture == 0:
                    continue
                if thing.status & (STATUS_RUN | STATUS_IN_USE) == STATUS_IN_USE:
                    self.called.append(thing.number)
                    if self.call:
                        self.call(thing.number)
                if thing.status & STATUS_SHOWN and (depth := self.depth(thing)) > 0:
                    listed.append((thing, depth))
        for thing, depth in listed:
            if thing.flags & FLAG_SECTOR:
                if depth <= PORTAL_DEPTH:
                    self.draw(thing.mesh, box, 0)
            elif depth <= MARK_DEPTH and self.in_height(thing, depth, box):
                self.marked.add(thing.number)

    def depth(self, thing: Thing) -> int:
        matrix, at = self.view.matrix, self.view.at
        return word(((thing.x >> 8) + at[0]) * matrix[2] + ((thing.z >> 8) + at[2]) * matrix[8]) >> 14

    def in_height(self, thing: Thing, depth: int, box: Box) -> bool:
        scale = word(self.plan.reciprocals[depth] * self.view.focal) >> 8
        size = word(scale << 9) >> 16
        y = self.view.centre[1] + (word(scale * ((thing.y >> 8) + self.view.at[1])) >> 16)
        return box.top - size < y < box.bottom + size


def draw(plan: Plan, view: View, sector: int, things: Iterable[Thing],
         call: Callable[[int], None] | None = None) -> Drawing:
    """A frame, from the camera's sector."""
    return Drawing(plan, view, list_boxes(plan, view, sector), things, call)


# --- A race ------------------------------------------------------------------------------------

class Race:
    """A race's camera and drawing, frame after frame, from the cars and the vehicles of the models alone: the
    camera is the race's (``race_camera_model``), begun from what the game keeps at the first frame (``kept``: the
    fields of ``race_camera_model.View``, the settings ``camera_option`` and ``action_cam``, and gHorizonLine).

    ``marked`` holds the numbers of the entities the last drawing marked; ``horizon`` is gHorizonLine after the
    frame. In the view from the car itself (the CAMERA option at 1) the car's transform, built after the camera, sets
    the horizon the next frame's camera lowers the picture by (``car_transform_model``)."""

    def __init__(self, rom: bytes, world, angles, placements: list[dict], kept: dict, drag: bool = False) -> None:
        self.option, self.action_cam = kept["camera_option"], kept["action_cam"]
        if self.option not in (0, 1):
            raise ValueError(f"the CAMERA option is 0 or 1, not {self.option}")
        self.horizon = kept["horizon"]
        self.rom, self.world, self.angles, self.drag = rom, world, angles, drag
        self.plan, self.view = Plan(rom, world), camera.View.of(kept)
        self.draws = struct.unpack_from("<256H", rom, RANDOM_TABLE)
        self.placed = [Thing(number, thing["sector"], thing["x"], 0, thing["z"], thing["status"], thing["flags"],
                             thing["picture"], thing["mesh"]) for number, thing in enumerate(placements)
                       if thing["flags"] & FLAG_SECTOR or not thing["status"] & STATUS_RUN]
        self.triggers = [thing for thing in placements if thing["type"] == TYPE_TRIGGER]
        self.followed: dict | None = None
        self.marked: set[int] = set()
        self.drawing: Drawing | None = None

    def things(self, cars: list, vehicles: Iterable) -> list[Thing]:
        """What stands in the sectors: the opponents, the vehicles, the pieces of the track and what sleeps."""
        return [Thing(car.number, car.sector, *car.place, car.status, 0, 1) for car in cars if car.listed] + [
            Thing(vehicle.number, vehicle.sector, vehicle.x, vehicle.y, vehicle.z, STATUS_LIVE, FLAG_ALWAYS, 1)
            for vehicle in vehicles if vehicle] + self.placed

    def take_view(self, player) -> None:
        """The view an entity beside the track takes and gives back (Trigger_RunProximity)."""
        if not self.action_cam or player.state in ENDED:
            return
        for trigger in self.triggers:
            dx, dz = ((trigger[name] >> 12) - (place >> 12) for name, place in zip("xz", player.place[::2]))
            if word(dx * dx + dz * dz) <= TRIGGER_NEAR:
                if self.view.mode != camera.VIEW_ENTITY:
                    self.followed, self.view.mode = trigger, camera.VIEW_ENTITY
            elif self.followed is trigger and self.view.mode == camera.VIEW_ENTITY:
                self.followed = None
                self.view = camera.stop_following(self.rom, self.world, self.view, self.seen(player), self.option)

    @staticmethod
    def seen(player) -> camera.Player:
        return camera.Player(*player.place, player.heading, player.sector, player.nitrous, player.velocity[0],
                             player.velocity[2], player.along)

    def look(self, player, race_phase: int, keys: int, random: int, smokes: int) -> View:
        """The frame's camera, once the cars have moved. ``random`` is the frame's last random number's index and
        ``smokes`` gContext->burningRubber: in a drag the camera's draw shakes the picture."""
        self.take_view(player)
        seen = self.seen(player)
        if self.followed:
            spot = camera.Followed(self.followed["x"], self.followed["z"], self.followed["sector"])
            self.view = camera.follow(self.world, self.angles, self.view, seen, spot)
            screen = camera.screen_on_followed(self.world, self.view, spot, TRIGGER_HEIGHT, self.horizon, 0, PAGE)
        else:
            self.view = camera.place(self.rom, self.world, self.angles, self.view, seen, race_phase, keys, self.option)
            screen = self.screen(seen, random, smokes)
        body = [word(value << 2) for value in player.orientation]       # gSkipGrounding is set in a race
        self.horizon = car_transform.horizon(car_transform.multiply(body, list(screen.matrix)), self.view.mode,
                                             screen.horizon)
        return View(screen.matrix, (screen.x, screen.y, screen.z), screen.centre, screen.window, self.view.depth)

    def screen(self, seen: camera.Player, random: int, smokes: int) -> camera.Screen:
        draw = self.draws[(random - camera.draws_after(smokes)) & 0xFF] if self.drag else None
        return camera.screen(self.rom, self.world, self.view, seen, self.horizon, 0, PAGE, camera.shake(seen, draw))

    def first(self, cars: list, player: int, vehicles: Iterable, random: int, smokes: int) -> None:
        """The first frame's drawing, from the camera the game keeps then."""
        screen = self.screen(self.seen(cars[player]), random, smokes)
        view = View(screen.matrix, (screen.x, screen.y, screen.z), screen.centre, screen.window, self.view.depth)
        self.draw(view, cars, vehicles)

    def draw(self, view: View, cars: list, vehicles: Iterable, call: Callable[[int], None] | None = None) -> None:
        self.drawing = draw(self.plan, view, self.view.sector, self.things(cars, vehicles), call)
        self.marked = self.drawing.marked
