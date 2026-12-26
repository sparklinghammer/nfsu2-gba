r"""The race's counters behind PLAYER STATS: distance, fastest speed, nitrous used, rubber burnt and best jump.

The context keeps four running sums (``gContext``, ``+0x2F0``): ``raceDistance``, ``raceNitrous``, ``raceRubber``
and ``raceFastest``, set from the stats (``+0x75E``, ten ``u16``) when the player's car is set up
(``player_car.c``), so that the stats go on from one race to the next. Each racing frame:

- ``PlayerCar_Drive`` (``player_car_drive.s``, line 461 of its C): outside a link race, ``raceDistance`` grows by
  the car's ``speed >> 12`` and DISTANCE DRIVEN is its top half; and in every race, FASTEST SPEED keeps the highest
  ``speed`` and shows it over 0x2393, a mile an hour (the set-up reads it back at 0x163C, a kilometre an hour, so a
  later race can lower it); RUBBER BURNT counts the frames whose four wheels' mean squared slip is above 250000
  (0x22551 in a drift), over 64;
- ``Nitrous_Burn`` (``nitrous.c``) adds, while the nitrous burns, its drain times 256 over the frame rate's share
  (``600 / ((gFrameRate << 6) / 28)``, shifted 16 and over 0x1500) to ``raceNitrous``; NITROUS USED is its top
  half;
- ``Car_RunPhysics`` (``car_frame.c``) keeps in BEST JUMP the longest time in the air, ``gFramesInAir << 4``,
  when a car lands after more than four frames, outside the menus' world.

None of them asks whose car it drives: over the link both cars add to the same counters
(``probe_link_race.compare_stats``).

NUMBER OF COLLISIONS (``car_bump.c``, ``car_wall_hit.c``) counts contacts and is not worked out here. Pure
functions, no emulator; ``probe_race_camera.py`` (``stats_apart``) compares them with the game.
"""

from __future__ import annotations

import struct

STAT_DISTANCE, STAT_FASTEST, STAT_COLLISIONS, STAT_NITROUS, STAT_RUBBER = 0, 1, 2, 3, 4
STAT_BEST_JUMP, STAT_COUNT = 8, 10
FASTEST_UNIT, SLIP_LIMIT, DRIFT_SLIP_LIMIT, LANDING_FRAMES = 0x2393, 250000, 0x22551, 4
CAR_SPEED, CAR_WHEELS, WHEEL_BYTES, WHEEL_SLIP = 0x5C, 0x1A4, 0x94, 0x7C
CAR_NITROUS_DRAIN, CAR_NITROUS = 0x4EC, 0x4F1


def u16(value: int) -> int:
    return value & 0xFFFF


def drive(counters: tuple[int, int, int, int], stats: list[int], speed: int, slips: list[int], drift: bool,
          linked: bool = False) -> tuple[tuple[int, int, int, int], list[int]]:
    """PlayerCar_Drive's part: the counters (distance, nitrous, rubber, fastest) and the stats after a frame."""
    if len(slips) != 4 or len(stats) != STAT_COUNT:
        raise ValueError("four wheels and ten stats")
    distance, nitrous, rubber, fastest = counters
    stats = list(stats)
    if not linked:
        distance = (distance + (speed >> 12)) & 0xFFFFFFFF
        stats[STAT_DISTANCE] = u16(distance >> 16)
    if speed > fastest:
        fastest = speed
        stats[STAT_FASTEST] = u16(speed // FASTEST_UNIT)
    if sum(slips) >> 2 > (DRIFT_SLIP_LIMIT if drift else SLIP_LIMIT):
        rubber += 1
        stats[STAT_RUBBER] = u16(rubber >> 6)
    return (distance, nitrous, rubber, fastest), stats


def nitrous_used(drain: int, frame_rate: int) -> int:
    """What a frame of burning nitrous adds to raceNitrous."""
    if not 1 <= frame_rate <= 262:
        raise ValueError("a frame rate of 1 to 262")
    rate = 600 // ((frame_rate << 6) // 28)
    return (drain << 8) // ((rate << 16) // 0x1500)


def burn(counters: tuple[int, int, int, int], stats: list[int], burning: bool, drain: int, frame_rate: int
         ) -> tuple[tuple[int, int, int, int], list[int]]:
    """Nitrous_Burn's part: raceNitrous and NITROUS USED after a frame."""
    if not burning:
        return counters, stats
    distance, nitrous, rubber, fastest = counters
    nitrous = (nitrous + nitrous_used(drain, frame_rate)) & 0xFFFFFFFF
    stats = list(stats)
    stats[STAT_NITROUS] = u16(nitrous >> 16)
    return (distance, nitrous, rubber, fastest), stats


def land(stats: list[int], air: int, menu_world: bool = False) -> list[int]:
    """BEST JUMP once the car lands after ``air`` frames in the air."""
    stats = list(stats)
    if air > LANDING_FRAMES and not menu_world and stats[STAT_BEST_JUMP] < air << 4:
        stats[STAT_BEST_JUMP] = u16(air << 4)
    return stats


def slips(block: bytes) -> list[int]:
    """The four wheels' squared slips from a car's block."""
    if len(block) < CAR_WHEELS + 4 * WHEEL_BYTES:
        raise ValueError("a whole car block")
    return [struct.unpack_from("<i", block, CAR_WHEELS + WHEEL_BYTES * k + WHEEL_SLIP)[0] for k in range(4)]
