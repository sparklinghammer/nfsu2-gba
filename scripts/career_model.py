r"""What a career race pays: ``Career_RecordResults`` and the routines it calls, on the results screen's first frame.

``Results_Run`` (``race_phase.c``) calls ``Career_RecordResults`` (``profile_flags.c``) once its fade is over, when
the race is a career event's (``careerRace``). It says whether the event was won (``Career_TestWin``: the race not
lost, and the player first by time, or a drift's score above the event's fixed record). Then, only when the event is
the next one to do of its mode (``gEventIndex == eventsDone[gCareerMode]``), a win pays 8 points, counts the event,
raises the two ladders by one step (``Career_AdvanceProgressA`` the parts and looks, ``Career_AdvanceProgressB`` the
cars), gives the event's gates and flags (``Event_GiveFlagRewards``), opens the next event and, when the second or
the third circuit level is finished, the fifth list; it counts a win in PLAYER STATS and saves. A loss only counts a
loss. An event already done changes nothing but ``raceWon``.

Before the results screen, ``MiniGames_Unlock`` (``career_results.c``) sends a first win of the fifth or the tenth
event of a list to a mini-game instead (``mini_game``); the results screen comes after it.

Last, a player who passes 500 miles in the race is told that the first car has opened (``distance_message``).

Every step shows a message box: the model gives them in order, each a tuple of text numbers (``include/text_ids.h``),
whose texts the game joins with spaces. Pure functions, no emulator; ``probe_race_camera.py`` (``career_apart``)
compares them with the game.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, replace

MODES, EVENTS, CARS, LOOKS, GATES = 5, 80, 18, 44, 16
NONE = 0xFF                                 # no event open, no gate, nothing opened
DRIFT, FIFTH, OPENERS = 1, 4, (2, 3)             # the list opened when one of the two others is finished
LOST_PHASES = (8, 9, 10)        # the car wrecked, the time run out, the disqualification
PARTS_STEPS = {30: 2, 60: 3}                # the steps that open a level of every performance package
GATE_MILES = 499
MINI_GAME_EVENTS = 5, 10                    # the events of a list, counted from 1, that lead to a mini-game
MINI_GAME_SCREENS = 31, 32, 37, 36          # the engine tuning, the nitrous (its rules first), the dyno, the pressure

EVENT_WON, EVENT_FAILED, COMPLETED, UNLOCKED = 0xB1, 0xAF, 0x68, 0x340
LIST_NAMES = (0x94, 0x9D, 0x59, 0x5A, 0x5B)     # DRAG EVENTS, DRIFT EVENTS, the three circuit levels
LOOK_LEVELS = {1: 0x26D, 2: 0x26E, 3: 0x26F, 4: 0x270}
PERFORMANCE, CAR_UNLOCKED, CAREER_COMPLETE, MILES_500 = 0x13A, 0x120, 0x1D2, 0x000

# The cartridge's tables (file offsets): sModeEvents, sCareerEventLists (82 bytes a list), sEventRecords (14 bytes
# an event), sLooksForSale (12), sCarMenuNames (8), sModeWinPoints, sFixedRecords.
MODE_EVENTS, EVENT_LISTS, EVENT_RECORDS = 0x77C2E4, 0x77C2EE, 0x78D9D4
LOOKS_FOR_SALE, CAR_NAMES, WIN_POINTS, FIXED_RECORDS = 0x78DEC4, 0x78DE34, 0x78E614, 0x77BA18


@dataclass(frozen=True)
class Tables:
    first_event: tuple[int, ...]            # each mode's first event of the eighty
    count: tuple[int, ...]
    points: tuple[int, ...]
    names: tuple[tuple[int, ...], ...]      # each mode's events' names
    rewards: tuple[tuple[int, ...], ...]    # an event's gate, level, second gate, level, flags
    looks: tuple[tuple[int, int, int], ...]     # name, gate, kind
    cars: tuple[tuple[int, int, int], ...]      # name, gate, whether an NFS car
    fixed: tuple[int, ...]                  # the score each drift event asks for


def read_tables(rom: bytes) -> Tables:
    """The tables the routines read, from the cartridge."""
    if len(rom) < EVENT_RECORDS + 14 * EVENTS or len(rom) < WIN_POINTS + MODES:
        raise ValueError("the cartridge is too short for the career's tables")
    modes = [struct.unpack_from("<2B", rom, MODE_EVENTS + 2 * mode) for mode in range(MODES)]
    if sum(count for _first, count in modes) != EVENTS:
        raise ValueError("the five lists do not make eighty events: not this cartridge")
    return Tables(
        tuple(first for first, _count in modes), tuple(count for _first, count in modes),
        tuple(rom[WIN_POINTS:WIN_POINTS + MODES]),
        tuple(tuple(struct.unpack_from("<H", rom, EVENT_LISTS + 82 * mode + 2 + 4 * event)[0] for event in range(count))
              for mode, (_first, count) in enumerate(modes)),
        tuple(tuple(rom[EVENT_RECORDS + 14 * event + 7:EVENT_RECORDS + 14 * event + 12]) for event in range(EVENTS)),
        tuple((struct.unpack_from("<I", rom, at)[0], rom[at + 7], rom[at + 9])
              for at in range(LOOKS_FOR_SALE, LOOKS_FOR_SALE + 12 * LOOKS, 12)),
        tuple((struct.unpack_from("<I", rom, at)[0], rom[at + 6], rom[at + 7])
              for at in range(CAR_NAMES, CAR_NAMES + 8 * CARS, 8)),
        struct.unpack_from(f"<{modes[DRIFT][1]}i", rom, FIXED_RECORDS))


@dataclass(frozen=True)
class Career:
    """The context's fields the routines read and write, and the wins and losses of PLAYER STATS."""
    points: int
    reward_flags: int
    gates: tuple[int, ...]
    parts_progress: int
    car_progress: int
    unlocked_look: int
    parts_step: int
    unlocked_car: int
    unlocked_mode: int
    unlocked_event: int
    last_flags: int
    events_done: tuple[int, ...]
    career_done: int
    won: int
    wins: int
    losses: int

    def __post_init__(self) -> None:
        if len(self.gates) != GATES or len(self.events_done) != MODES:
            raise ValueError("sixteen gates and five lists")


def test_win(lost: bool, drift: bool, first: bool, score: int, record: int) -> bool:
    """Career_TestWin for a career event: ``record`` is the event's of ``sFixedRecords``."""
    if lost:
        return False
    return score > record if drift else first


def advance_parts(career: Career, tables: Tables) -> tuple[Career, list[tuple[int, ...]]]:
    """Career_AdvanceProgressA: a step more of the parts and looks; the first look that opens at it is told."""
    step, shown, look = (career.parts_progress + 1) & 0xFF, [], NONE
    for number, (name, gate, kind) in enumerate(tables.looks):
        if gate == step:
            shown.append((UNLOCKED, name) + ((LOOK_LEVELS[kind],) if kind in LOOK_LEVELS else ()))
            look = number
            break
    opened = PARTS_STEPS.get(step, NONE)
    if opened != NONE:
        shown.append((UNLOCKED, PERFORMANCE, LOOK_LEVELS[opened]))
    return replace(career, parts_progress=step, unlocked_look=look, parts_step=opened), shown


def advance_cars(career: Career, tables: Tables) -> tuple[Career, list[tuple[int, ...]]]:
    """Career_AdvanceProgressB: a step more of the cars. An NFS car has a fixed text and lets the search go on."""
    step, shown, car = (career.car_progress + 1) & 0xFF, [], NONE
    for number, (name, gate, nfs) in enumerate(tables.cars):
        if gate == step:
            car = number
            if not nfs:
                shown.append((UNLOCKED, name))
                break
            shown.append((CAR_UNLOCKED,))
    return replace(career, car_progress=step, unlocked_car=car), shown


def give_rewards(career: Career, reward: tuple[int, ...]) -> Career:
    """Event_GiveFlagRewards: the gate raised to the event's level, never lowered, and the flags. As the cartridge
    has it, the second reward is compared with, and written to, the first one's gate."""
    gate, level, second, second_level, flags = reward
    gates = list(career.gates)
    if gate != NONE:
        gates[gate] = max(gates[gate], level)
    if second != NONE:
        if gate == NONE:
            raise ValueError("a second reward without a first writes outside the gates")
        gates[gate] = max(gates[gate], second_level)
    return replace(career, gates=tuple(gates), last_flags=flags, reward_flags=career.reward_flags | flags)


def record_results(career: Career, tables: Tables, mode: int, event: int, number: int,
                   won: bool) -> tuple[Career, list[tuple[int, ...]]]:
    """Career_RecordResults: the career after the race, and the messages shown, in order. ``mode`` is
    ``gCareerMode``, ``event`` ``gEventIndex`` and ``number`` ``gEventNumber``."""
    if not 0 <= mode < MODES or not 0 <= event < tables.count[mode] or not 0 <= number < EVENTS:
        raise ValueError("no such event")
    shown: list[tuple[int, ...]] = [(EVENT_WON if won else EVENT_FAILED,)]
    career = replace(career, won=int(won))
    if event != career.events_done[mode]:
        return career, shown                        # already done: neither counted nor paid
    if not won:
        return replace(career, losses=(career.losses + 1) & 0xFFFF), shown
    done = list(career.events_done)
    done[mode] += 1
    if done[mode] == tables.count[mode]:
        shown.append((COMPLETED, LIST_NAMES[mode]))
    career = replace(career, points=career.points + tables.points[mode])
    career, told = advance_parts(career, tables)
    shown += told
    career, told = advance_cars(career, tables)
    shown += told
    career = give_rewards(career, tables.rewards[number])
    opened = NONE, -1
    if done[FIFTH] == NONE and any(done[each] == tables.count[each] for each in OPENERS):
        done[FIFTH] = 0
        opened = FIFTH, 0
        shown.append((UNLOCKED, tables.names[FIFTH][0]))
    if done[mode] < tables.count[mode]:
        opened = mode, event + 1
        shown.append((UNLOCKED, tables.names[mode][event + 1]))
    over = career.career_done
    if not over and done == list(tables.count):
        over = 1
        shown.append((CAREER_COMPLETE,))
    return replace(career, events_done=tuple(done), unlocked_mode=opened[0], unlocked_event=opened[1],
                   career_done=over, wins=(career.wins + 1) & 0xFFFF), shown


def mini_game(mode: int, event: int, won: bool, spent: int) -> tuple[int, int | None]:
    """MiniGames_Unlock: the mini-game's number kept in the context for this event (two a list), and the screen it
    opens, or None for the results. ``spent`` has a bit a mini-game already played. The number is worked out for
    every event, as the game does: it means something for the fifth and the tenth only."""
    if not 0 <= mode < MODES or event < 0:
        raise ValueError("no such event")
    game = (mode + 3) % MODES * 2 + (event + 1) // 5 - 1
    if event + 1 not in MINI_GAME_EVENTS or not won or spent >> game & 1:
        return game, None
    return game, MINI_GAME_SCREENS[game % len(MINI_GAME_SCREENS)]


def distance_message(miles_before: int, miles: int, linked: bool, tables: Tables) -> list[tuple[int, ...]]:
    """Results_Run: 500 miles passed in this race, the first car of the menu opened."""
    if miles_before <= GATE_MILES < miles and not linked:
        return [(MILES_500, UNLOCKED, tables.cars[0][0])]
    return []
