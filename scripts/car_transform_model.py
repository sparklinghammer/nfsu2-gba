r"""The player's car's transform for the frame, and the horizon it sets, worked out as the game does.

``Entity_TransformFromCorners`` (``src/game/car_transform.c``) runs for the player's car right
after the camera (``Race_RunFrame``): it takes a ground record, puts the car's four corners on the ground and calls
``Car_BuildTransform`` (``src/game/entity_ground.c``) with ``across`` 0x40 and ``along`` 0x7F. That builds the
car's rotation:

* while gSkipGrounding is set, its body's orientation (``body.orientation``, nine words in 4096ths) times 4;
* otherwise two axes from the slopes of its four ground heights (``groundHeight``): across, ``(across, the height
  difference >> 9, 0)``, and along, ``(0, the height difference >> 9, along)``, each brought to length 1
  (``Vector_Normalize14``), and their cross product, negated, for the third; the three turned by its tilts
  (``Matrix_TurnZ`` by ``tiltZ >> 8`` followed by ``Matrix_TurnX`` by ``tiltX >> 8``) and by its heading. For
  the player's car gPlayerTilt is set on the way: the slope across less ``tiltZ >> 9``, within 128 either way,
  in views 0 and 1, and 0 otherwise.

The rotation followed by the view's (``Matrix_MultiplyInto``) is the record's; its place is the car's moved by the
view's and turned by the view's first and third columns. In views 0 and 1, gHorizonLine is then the record's
``m[7]`` times -128 over 2**14: the horizon the next frame's camera reads (``race_camera_model.screen``).

The smoke the car throws while it burns rubber (``Piece_Throw``) is ``pieces_model``'s; the spoiler's second record
is ``ground_records_model``'s. ``probe_race_camera.py`` compares this model with the game.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

import vehicle_model

ACROSS, ALONG = 0x40, 0x7F          # Entity_TransformFromCorners' arguments
TILT_LIMIT = 128                    # gPlayerTilt kept within 128 either way
HORIZON_SCALE = -128                # gHorizonLine = m[7] * -128 >> 14
VIEW_INSIDE = 1                     # views 0 and 1 are seen from the car

# The car's state block: tiltX, tiltZ, groundHeight[4], body.orientation (nine words).
CAR_TILT_X, CAR_TILT_Z, CAR_GROUND_HEIGHTS, CAR_ORIENTATION = 0x38, 0x3C, 0x64, 0x140
ENTITY_PLACE, ENTITY_HEADING = 0x0C, 0x2C


def word(value: int) -> int:
    return (value + 0x80000000) % 0x100000000 - 0x80000000


def times(a: int, b: int) -> int:
    """A product as the processor keeps it: 32 bits."""
    return word(a * b)


@dataclass
class Car:
    """What Car_BuildTransform reads of the player's car."""

    x: int
    y: int
    z: int
    heading: int
    tilt_x: int
    tilt_z: int
    ground_heights: tuple[int, int, int, int]
    orientation: tuple[int, ...]

    @classmethod
    def read(cls, entity: bytes, block: bytes) -> Car:
        if len(entity) < ENTITY_HEADING + 4 or len(block) < CAR_ORIENTATION + 36:
            raise ValueError("an entity and a car state block, whole")
        x, y, z = struct.unpack_from("<3i", entity, ENTITY_PLACE)
        return cls(x, y, z, struct.unpack_from("<i", entity, ENTITY_HEADING)[0],
                   *struct.unpack_from("<2i", block, CAR_TILT_X), struct.unpack_from("<4i", block, CAR_GROUND_HEIGHTS),
                   struct.unpack_from("<9i", block, CAR_ORIENTATION))


def turn_x(tables, angle: int) -> list[int]:
    sine, cosine = tables.sine(angle), tables.cosine(angle)
    return [0x4000, 0, 0, 0, cosine, sine, 0, -sine, cosine]


def turn_y(tables, angle: int) -> list[int]:
    sine, cosine = tables.sine(angle), tables.cosine(angle)
    return [cosine, 0, -sine, 0, 0x4000, 0, sine, 0, cosine]


def turn_z(tables, angle: int) -> list[int]:
    sine, cosine = tables.sine(angle), tables.cosine(angle)
    return [cosine, sine, 0, -sine, cosine, 0, 0, 0, 0x4000]


def multiply(matrix: list[int], by: list[int]) -> list[int]:
    """``matrix`` followed by ``by`` (the engine's Multiply): each row of ``matrix`` turned by ``by``."""
    out = []
    for row in range(3):
        x, y, z = matrix[3 * row:3 * row + 3]
        for column in range(3):
            out.append(word(times(x, by[column]) + times(y, by[3 + column]) + times(z, by[6 + column])) >> 14)
    return out


def cross(a: list[int], b: list[int]) -> list[int]:
    """Vector_Cross: whole products, kept to 32 bits (not player_model.cross, whose products are FX_MUL's)."""
    return [word(times(a[1], b[2]) - times(a[2], b[1])), word(times(a[2], b[0]) - times(a[0], b[2])),
            word(times(a[0], b[1]) - times(a[1], b[0]))]


def rotate(matrix: list[int], vector: list[int]) -> list[int]:
    """Matrix_RotateVector: the vector turned only."""
    x, y, z = vector
    return [word(times(matrix[column], x) + times(matrix[3 + column], y) + times(matrix[6 + column], z)) >> 14
            for column in range(3)]


def rotation(tables, car: Car, player: bool, view_mode: int, skip_grounding: bool,
             player_tilt: int) -> tuple[list[int], int]:
    """The car's rotation (nine words) and gPlayerTilt after it (``player_tilt`` is its value before)."""
    if skip_grounding:
        return [word(value << 2) for value in car.orientation], player_tilt
    heights = car.ground_heights
    x = vehicle_model.normalized([ACROSS, word((heights[3] - heights[2]) + (heights[1] - heights[0])) >> 9, 0])
    z = vehicle_model.normalized([0, word((heights[0] - heights[2]) + (heights[1] - heights[3])) >> 9, ALONG])
    y = cross(x, z)
    if player:
        if view_mode <= VIEW_INSIDE:
            player_tilt = word((heights[2] - heights[3]) + (heights[0] - heights[1])) >> 4
            player_tilt -= car.tilt_z >> 9
            player_tilt = max(-TILT_LIMIT, min(TILT_LIMIT, player_tilt))
        else:
            player_tilt = 0
    y = [-(value >> 14) for value in y]
    tilts = multiply(turn_z(tables, car.tilt_z >> 8), turn_x(tables, car.tilt_x >> 8))
    heading = turn_y(tables, car.heading >> 8)
    x, y, z = (rotate(heading, rotate(tilts, axis)) for axis in (x, y, z))
    return [*x, *y, *z], player_tilt


def build(tables, car: Car, view: tuple[int, ...], view_mode: int, skip_grounding: bool,
          player_tilt: int) -> tuple[tuple[int, ...], int]:
    """The player's car's ground record (nine words and a place, as ``struct Transform``) and gPlayerTilt."""
    if len(view) != 12:
        raise ValueError("the view's transform has twelve words")
    body, player_tilt = rotation(tables, car, True, view_mode, skip_grounding, player_tilt)
    matrix = multiply(body, list(view[:9]))
    place_x = word((car.x >> 8) + view[9])
    place_y = word((car.y >> 8) + view[10])
    place_z = word((car.z >> 8) + view[11])
    x = word(times(view[0], place_x) + times(view[6], place_z)) >> 14
    z = word(times(view[2], place_x) + times(view[8], place_z)) >> 14
    return (*matrix, x, place_y, z), player_tilt


def horizon(record: tuple[int, ...], view_mode: int, before: int) -> int:
    """gHorizonLine after the player's car's transform: its ``m[7]`` times -128 over 2**14 in views 0 and 1,
    otherwise left as it was."""
    if view_mode > VIEW_INSIDE:
        return before
    return word(record[7] * HORIZON_SCALE) >> 14
