r"""The race's camera, worked out frame by frame as ``Camera_PlaceView`` does, in the game's integers.

``Camera_PlaceView`` (``rom:0x0FF754``, ``src/game/asm/camera_place_view.s``; its C reading is
``docs/attempts/camera_frame_080FF754.c``) runs once a race frame, right after the entities
(``Race_RunFrame``), with the garage flag clear. For the view the player has, it

1. turns to view 2 behind the car when the CAMERA option is 0 and the view had been switched off, or to view 0
   when the option is 1 (``gCameraOption``, ``gViewWasNone``);
2. narrows the projection while the player's nitrous burns: the depth ``gRaceView.depth`` (150 at rest) is
   brought down by 4 a frame towards 150 less a 32nd of how far the car's velocity is from its heading's
   complement, and goes back up by 4 a frame otherwise;
3. puts the camera on the car when it is more than 1,024 units away (not in view 3);
4. takes the heading: the car's in view 0, otherwise the angle from the camera to the car;
5. turns the view's offset (``sViewOffsetsX``, ``sViewOffsetsZ``, pulled back by twice the depth's distance
   from 128) by that heading; in view 0 the camera is the car plus the offset, in the other views (not 3) it
   moves 210/256 of the way to that place each frame, pushed by the walls of its sector
   (``Sector_BounceOffWalls`` and ``Wall_BounceVelocity``, ``collisions.c``) unless the push points away from the
   car, and its sector is checked (``Render_FindSector``: lost, it takes the car's);
6. searches the sector 72 units ahead of the camera, from the one it stands in, then two steps away
   (``World_FindNestedSector``), else keeps its own;
7. eases the camera's height half way to the ground under the offset place (not in view 0 nor 4).

In a drag it also shakes the view (``shake``, with the random draw ``draws_after`` places); in view 7 the frame
runs ``View_SetUpOnFollowed`` instead (``follow``), and the view comes back through ``View_Switch``
(``stop_following``). Last it sets up what the drawing reads (``screen``, ``screen_on_followed``): the view's
transform, the horizon line, the window and the centre. The covered nodes' sounds are not worked out here. ``probe_race_camera.py`` compares this model with the game.
"""

from __future__ import annotations

import struct
from dataclasses import asdict, dataclass

VIEW_OFFSETS_X, VIEW_OFFSETS_Y, VIEW_OFFSETS_Z = 0x786E4C, 0x786E64, 0x786E7C
VIEWS = 6
DEPTH_REST, DEPTH_STEP = 150, 4
FAR = 0x100000                  # 1,024 units, squared
CATCH_UP = 210                  # 256ths of the way a frame
SEARCH_AHEAD = 72
RACE_FROZEN = 6                 # gRacePhase: the camera stays put, Select is cleared
KEY_SELECT = 0x004
WALL_PUSH = -18                 # Wall_BounceVelocity's strength, in 1024ths
NONE = 0xFFFF

# The player's car as the camera reads it: the entity's place, heading and sector, the state block's nitrous
# flag and body velocity.
ENTITY_PLACE, ENTITY_HEADING, ENTITY_SECTOR = 0x0C, 0x2C, 0x78
CAR_NITROUS, CAR_VELOCITY, CAR_ALONG = 0x4F1, 0x134, 0xB8
VIEW_ENTITY = 7                 # the view fixed on an entity (the ACTION CAM), placed by View_SetUpOnFollowed
VIEW_NONE, VIEW_BEHIND = 0, 2
# The globals a View is read from, each address and size.
GLOBALS = {"x": (0x03005860, 4), "z": (0x030000A0, 4), "sector": (0x030057C4, 2), "height": (0x03005948, 4),
           "heading": (0x03000214, 4), "depth": (0x0300009C, 4), "move_x": (0x030057A0, 4),
           "move_z": (0x030000AC, 4), "mode": (0x030057A8, 4), "was_none": (0x030059CC, 4)}


def word(value: int) -> int:
    """A signed 32-bit word."""
    return (value + 0x80000000) % 0x100000000 - 0x80000000


@dataclass
class View:
    """What the routine keeps from frame to frame: ``x``, ``z`` gCameraX and gCameraZ (1/256ths), ``sector``
    gCameraSector, ``height`` gCameraHeight, ``heading`` gViewHeading.y, ``depth`` gRaceView.depth, ``move_x`` and
    ``move_z`` gCameraMoveX and gCameraMoveZ, ``mode`` gViewMode and ``was_none`` gViewWasNone."""

    x: int
    z: int
    sector: int
    height: int
    heading: int
    depth: int
    move_x: int
    move_z: int
    mode: int
    was_none: int

    @classmethod
    def of(cls, values: dict) -> View:
        return cls(**{name: values[name] for name in cls.__dataclass_fields__})

    def values(self) -> dict:
        return asdict(self)


@dataclass
class Player:
    """The player's car as the camera reads it."""

    x: int
    y: int
    z: int
    heading: int
    sector: int
    nitrous: int
    velocity_x: int
    velocity_z: int
    along: int = 0

    @classmethod
    def read(cls, entity: bytes, block: bytes) -> Player:
        if len(entity) < ENTITY_SECTOR + 2 or len(block) < CAR_NITROUS + 1:
            raise ValueError("an entity and a car state block, whole")
        x, y, z = struct.unpack_from("<3i", entity, ENTITY_PLACE)
        velocity = struct.unpack_from("<3i", block, CAR_VELOCITY)
        return cls(x, y, z, struct.unpack_from("<i", entity, ENTITY_HEADING)[0],
                   struct.unpack_from("<H", entity, ENTITY_SECTOR)[0], block[CAR_NITROUS], velocity[0], velocity[2],
                   struct.unpack_from("<i", block, CAR_ALONG)[0])


def offsets(rom: bytes) -> tuple[tuple[int, ...], tuple[int, ...], tuple[int, ...]]:
    """sViewOffsetsX, sViewOffsetsY and sViewOffsetsZ, six views each."""
    return tuple(struct.unpack_from(f"<{VIEWS}i", rom, at) for at in (VIEW_OFFSETS_X, VIEW_OFFSETS_Y, VIEW_OFFSETS_Z))


def turn(world, angle: int, x: int, z: int) -> tuple[int, int]:
    """A vector turned about y (Matrix_TurnY, then Math_TransformVector or Matrix_RotateVector)."""
    sine, cosine = world.tables.sine(angle), world.tables.cosine(angle)
    return word(cosine * x + sine * z) >> 14, word(-sine * x + cosine * z) >> 14


def bounce_off_walls(world, sector: int, x: int, z: int, height: int, move: list[int]) -> bool:
    """The camera's move pushed back by each wall of its sector it runs into within reach
    (Sector_BounceOffWalls with Wall_BounceVelocity); whether any did."""
    import player_model as pm
    corners = world.corners(sector)
    bounced = False
    for number, end in enumerate(corners):
        wall = corners[number - 1]
        flags = world.flags_of(wall)
        top = wall["wall_top"] + (world.edges[wall["edge"]]["wall_top"] if wall["edge"] != NONE else 0)
        if flags & pm.WALL_LOW and height > top:
            flags |= pm.WALL
        if not flags & pm.WALL or pm.wall_distance(wall, x, z) > pm.WALL_REACH or pm.past_its_end(wall, end, x, z):
            continue
        normal_x, normal_z = wall["normal_x"], wall["normal_z"]
        dot = word((word(normal_x * move[0]) >> 6) + (word(normal_z * move[1]) >> 6))
        if dot < 0:
            scale = word(WALL_PUSH * dot) >> 10
            move[0] = word(move[0] + (word(normal_x * scale) >> 12))
            move[1] = word(move[1] + (word(scale * normal_z) >> 12))
            bounced = True
    return bounced


def find_sector(world, sector: int, x: int, z: int) -> int:
    """Render_FindSector from a sector, for a place in whole units."""
    return world.find_near(sector, x, z)


def find_nested(world, sector: int, x: int, z: int) -> int:
    """World_FindNestedSector: the sector two steps away, across sides that are not walls, holding a place (the
    one standing for it, where it has one); the sector's own neighbours are not looked at."""
    for near in world.ways_out(sector):
        for far in world.ways_out(near):
            if world.holds(far, x, z):
                return world.stands_for(far)
    return NONE


def shake(player: Player, draw: int | None) -> int:
    """gViewShake's two halves, the same: in a drag the speed along the heading (in 128ths of a unit) times a
    random draw (``Random_Next``, from -0x3FFF to 0x4000) times 3, over 2**20; 0 in any other race. In a drag
    the draw is the frame's last but ``draws_after``."""
    if draw is None:
        return 0
    jolt = ((draw - 0x3FFF) * (player.along >> 15) * 3) >> 20
    return (jolt + 0x8000) % 0x10000 - 0x8000


def draws_after(burning_rubber: int) -> int:
    """The random draws of a drag's frame after the camera's: none, but while the player's car burns rubber
    (gContext->burningRubber above 0) ``Car_BuildTransform``, building its transform after the camera
    (``Entity_TransformFromCorners``), throws two pieces of smoke (``Piece_Throw``), four draws each."""
    return 8 if burning_rubber > 0 else 0


@dataclass
class Followed:
    """The entity the view is fixed on, as Camera_FollowEntity keeps it: gFollowedX, gFollowedZ, gFollowedSector."""

    x: int
    z: int
    sector: int


def follow(world, angles, view: View, player: Player, followed: Followed) -> View:
    """View_SetUpOnFollowed (``view_follow.c``), view 7: the heading from where the camera was to the player's
    car, then the camera on the entity, at the ground's height there, in its sector; the depth back to 150. The
    move, the view and gViewWasNone are left; gViewShake too (not written)."""
    view = View(**view.values())
    view.depth = DEPTH_REST
    view.heading = angles.arc((player.x >> 8) - (view.x >> 8), (player.z >> 8) - (view.z >> 8))
    view.height = world.ground(followed.sector, followed.x >> 8, followed.z >> 8)
    view.x, view.z, view.sector = followed.x, followed.z, followed.sector
    return view


def stop_following(rom: bytes, world, view: View, player: Player, camera_option: int) -> View:
    """The view taken back when the car leaves the entity followed (``entity_triggers.c``, during the entities'
    turn, before the camera): with the option at 0, view 0 then ``View_Switch``, which turns it to view 2 and puts
    the camera at once behind the car (its offset turned by the car's heading); with the option at 1, view 2 then
    ``View_Switch``, which turns it to view 0 with gViewWasNone at 1 (the camera is not moved)."""
    view = View(**view.values())
    if camera_option == 0:
        offsets_x, _offsets_y, offsets_z = offsets(rom)
        view.was_none, view.mode = 0, VIEW_BEHIND
        at_x, at_z = turn(world, player.heading >> 8, offsets_x[VIEW_BEHIND] << 8, offsets_z[VIEW_BEHIND] << 8)
        view.x, view.z = word(player.x + at_x), word(player.z + at_z)
    elif camera_option == 1:
        view.was_none, view.mode = 1, VIEW_NONE
    else:
        raise ValueError(f"the CAMERA option is 0 or 1, not {camera_option}")
    return view


@dataclass
class Screen:
    """What the camera hands the drawing: the view's transform (``gViewWindow``: ``matrix``, nine words in
    16384ths, and ``x``, ``y``, ``z``, minus the eye's place in units), gHorizonLine (``horizon``), the race's
    window (``window``, gRaceWindow: left, top, right, bottom) and the drawing's centre (``centre``,
    gRaceView.centreX and centreY)."""

    matrix: tuple[int, ...]
    x: int
    y: int
    z: int
    horizon: int
    window: tuple[int, int, int, int]
    centre: tuple[int, int]

    def values(self) -> dict:
        return asdict(self)


HORIZON_LIMIT = 0x40            # gHorizonLine kept within 64 lines either way
EYE_RAISE = 16                  # the eye above the car's place, before the view's own height
HORIZON_DROP = 8                # the centre lowered in view 0 and on an entity followed


def turned(world, angle: int) -> tuple[int, ...]:
    """Matrix_TurnY's nine words."""
    sine, cosine = world.tables.sine(angle), world.tables.cosine(angle)
    return (cosine, 0, -sine, 0, 0x4000, 0, sine, 0, cosine)


def screen(rom: bytes, world, view: View, player: Player, horizon: int, horizon_shift: int, page: tuple[int, int],
           jolt: int) -> Screen:
    """The end of ``Camera_PlaceView`` in a race (the garage flag clear), once ``place`` has run: the transform
    turned back by the heading and set at minus the camera's place, the eye 16 above the car's height and the
    view's own (``sViewOffsetsY``, in 256ths); gHorizonLine (``horizon``, as the last frame left it: the player's
    car's transform sets it after the camera in views 0 and 1) cleared outside view 0 and kept within 64; the
    window the whole page (``page``, gDrawPages' width and height), less its last line; the centre the page's
    middle, lowered by the horizon (and gHorizonShift, 0 in a race) and by 8 more in view 0, both shaken by
    ``jolt`` (``shake``)."""
    _offsets_x, offsets_y, _offsets_z = offsets(rom)
    width, height = page
    if view.mode != 0:
        horizon = 0
    horizon = max(-HORIZON_LIMIT, min(HORIZON_LIMIT, horizon))
    window = (0, 0, width, height - 1)
    centre_y = ((window[3] - window[1]) >> 1) + ((horizon_shift >> 8) + horizon)
    if view.mode == 0:
        centre_y += HORIZON_DROP
    return Screen(turned(world, -view.heading & 0x3FFF), -(view.x >> 8),
                  -((player.y >> 8) + EYE_RAISE) - (offsets_y[view.mode] >> 8), -(view.z >> 8), horizon, window,
                  (s16((width >> 1) + jolt), s16(centre_y + jolt)))


def screen_on_followed(world, view: View, followed: Followed, view_height: int, horizon: int, horizon_shift: int,
                       page: tuple[int, int]) -> Screen:
    """View_SetUpOnFollowed's end, view 7 (``view`` as ``follow`` left it): the transform turned back by the
    heading and set at minus the entity's place (its x negated before the shift, its z after), the eye
    gViewHeight (``view_height``) above the ground; the horizon left as it was, not kept within 64; the window
    the whole page less its last line; the centre the page's middle, lowered by the horizon and by 8, not
    shaken."""
    width, height = page
    window = (0, 0, width, height - 1)
    centre_y = ((window[3] - window[1]) >> 1) + ((horizon_shift >> 8) + horizon) + HORIZON_DROP
    return Screen(turned(world, -view.heading), -followed.x >> 8, (-view.height >> 8) + view_height,
                  -(followed.z >> 8), horizon, window, (s16(width >> 1), s16(centre_y)))


def s16(value: int) -> int:
    return (value + 0x8000) % 0x10000 - 0x8000


def place(rom: bytes, world, angles, view: View, player: Player, race_phase: int, keys_held: int,
          camera_option: int, events=None) -> View:
    """One frame of the race's camera. ``world`` is a ``player_model.World``; ``angles`` gives ``arc`` as
    ``Render_ArcTangent`` (``opponent_model.Angles``). ``events``, a ``collections.Counter`` when given, counts
    the branches taken: ``behind`` (the switch back to view 2), ``look_back``, ``nitrous``, ``far``, ``wall`` (a push kept), ``wall_away`` (a push
    dropped), ``lost`` (the camera's sector lost, the car's taken), ``nested`` (the sector ahead looked for two
    steps away) and ``kept`` (not found there either: the camera's own kept)."""
    def count(name: str) -> None:
        if events is not None:
            events[name] += 1

    import opponent_model as om
    view = View(**view.values())
    offsets_x, _offsets_y, offsets_z = offsets(rom)
    if race_phase == RACE_FROZEN:
        keys_held &= ~KEY_SELECT
    look_back = bool(keys_held & KEY_SELECT)
    if look_back:
        count("look_back")
    if camera_option == 0 and view.was_none:
        # Camera_PlaceBehindCar, written out: view 2, the camera at its offset behind the followed car (the
        # player's), turned by the car's heading, without the depth's pull
        count("behind")
        view.was_none, view.mode = 0, 2
        at_x, at_z = turn(world, player.heading >> 8, offsets_x[2] << 8, offsets_z[2] << 8)
        view.x, view.z = word(player.x + at_x), word(player.z + at_z)
    elif camera_option == 1:
        view.was_none, view.mode = 1, 0
    if not 0 <= view.mode < VIEWS:
        raise ValueError(f"view {view.mode} is not one of the race's six")

    if player.nitrous:
        count("nitrous")
        heading = player.heading >> 8
        off = abs(om.shortest_turn(heading, angles.arc(player.velocity_x >> 8, player.velocity_z >> 8)))
        aim = max(0, (0x800 - off) >> 5)
        aim = DEPTH_REST - aim
        view.depth = view.depth - DEPTH_STEP if view.depth > aim else aim
    elif view.depth < DEPTH_REST:
        view.depth += DEPTH_STEP
    else:
        view.depth = DEPTH_REST

    if view.mode != 3:
        gap_x, gap_z = (player.x >> 8) - (view.x >> 8), (player.z >> 8) - (view.z >> 8)
        if word(gap_x * gap_x + gap_z * gap_z) > FAR:
            view.x, view.z, view.sector = player.x, player.z, player.sector
            count("far")

    cam_x, cam_z = view.x >> 8, view.z >> 8
    px, pz = player.x >> 8, player.z >> 8
    view.heading = player.heading >> 8 if view.mode == 0 else angles.arc(px - cam_x, pz - cam_z)
    pull = word((0x80 - view.depth) << 9)
    if look_back:
        view.heading += 0x2000
        offset_x, offset_z = -offsets_x[view.mode] << 8, word(pull - (offsets_z[view.mode] << 8))
    else:
        offset_x, offset_z = offsets_x[view.mode] << 8, word((offsets_z[view.mode] << 8) + pull)
    at_x, at_z = turn(world, view.heading, offset_x, offset_z)
    cam_x, cam_z = cam_x + (at_x >> 8), cam_z + (at_z >> 8)

    if view.mode == 0:
        view.x, view.z, view.sector = word(player.x + at_x), word(player.z + at_z), player.sector
    elif view.mode != 3 and race_phase != RACE_FROZEN:
        dx = word(word(player.x + at_x - view.x) * CATCH_UP) >> 8
        dz = word(word(player.z + at_z - view.z) * CATCH_UP) >> 8
        move = [dx, dz]
        if bounce_off_walls(world, view.sector, word(view.x + move[0]) >> 8, word(view.z + dz) >> 8,
                            view.height >> 8, move):
            push_x, push_z = word(move[0] - dx), word(move[1] - dz)
            if word(push_x * (word(player.x - view.x) >> 8) + push_z * (word(player.z - view.z) >> 8)) > 0:
                dx, dz = move
                count("wall")
            else:
                count("wall_away")
        view.move_x, view.move_z = dx, dz
        view.x, view.z = word(view.x + dx), word(view.z + dz)
        if find_sector(world, view.sector, view.x >> 8, view.z >> 8) == NONE:
            view.sector = player.sector
            count("lost")

    ahead_x, ahead_z = turn(world, view.heading, 0, SEARCH_AHEAD)
    search_x, search_z = (view.x >> 8) + ahead_x, (view.z >> 8) + ahead_z
    sector = find_sector(world, view.sector, search_x, search_z)
    if sector == NONE:
        count("nested")
        sector = find_nested(world, view.sector, search_x, search_z)
        if sector == NONE:
            count("kept")
            sector = view.sector
    if view.mode not in (0, 4):
        ground = world.ground(view.sector, cam_x, cam_z)
        view.height = word(view.height + (word(ground - view.height) >> 1))
    view.sector = sector
    return view
