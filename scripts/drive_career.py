"""Win one career event in an emulator, and watch what the win pays.

The save spec's section 5w read the reward out of instructions: an event won
adds eight points, raises the discipline's own counter and raises both
seven-bit career counters by one, each announcing what that unlocked. This
drives the game to `MAIN STREET DRAG 1` -- one lap, ONE opponent, the most
winnable event in the game -- wins it, and reports the context and the save
on either side of the win, so the reading can be checked rather than
believed.

Two things make the run work, and both were learned the hard way:

- **The throttle alone loses.** Holding `A` redlines the engine on the line,
  the car never moves and the results read `POSITION: N/A`. The rev gauge has
  to be read every chunk and `R` pressed when it is up, which is what
  `drive_front_end.hold_a_race` already does.
- **The win is fragile, and the profile decides it.** The same inputs win
  with the points planted at 1023 and lose with them at 100, because the
  header seeds the race. Treat a loss as a loss, not as a refutation.

With `--garage` it opens the career's GARAGE instead of racing, which is how
the five-hundred-mile car was named.

    python scripts/drive_career.py --rom <rom> --parts 10 --cars 8
    python scripts/drive_career.py --rom <rom> --garage --miles 500
    python scripts/drive_career.py --check
"""
from __future__ import annotations

import argparse
import ctypes
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import decode_save as sv  # noqa: E402
import drive_front_end as dr  # noqa: E402

# Where the career lives, counted in menu rows from the main menu. Each entry
# is how many times to press DOWN before A.
TO_THE_DRAG_LIST = (1, 0, 1, 0)
# The last of those is how far down the event list to go, so a later event of
# the same discipline can be raced by replacing it.
EVENT_ROW = 3
# The circuit lists sit behind one more screen -- the three levels -- so
# reaching CIRCUIT LEVEL 1's events is a different walk.
TO_CIRCUIT_LEVEL_1 = (1, 0, 0, 0)
# Each discipline keeps its own counter, so a run that wants a circuit event
# open has to plant more than the drag one.
DISCIPLINE_COUNTERS = 5
# An event's lock is NOT the discipline counter: planting byte 59 at 3 still
# drew EVENT IS LOCKED. It is the sixteen three-bit entries the career's
# reward code raises, so a run that wants a later event plants them all at
# their top value.
UNLOCK_ENTRIES_AT = 36
UNLOCK_ENTRIES = 16
UNLOCK_ENTRY_BITS = 3
UNLOCK_ENTRY_TOP = 5
# What the lock actually reads, at 0x124BD6: the selected event is the list's
# window plus the cursor's row, and it is locked when that is GREATER than
# the discipline's own counter -- the counter indexed by the halfword at
# +0x04C, which is not the same index the reward uses.
LIST_WINDOW_IN_RAM = 0x3FA
LIST_ROW_IN_RAM = 0x3F8
LIST_DISCIPLINE_IN_RAM = 0x04C
LOCK_TEST = 0x124BF4
# The global the event record's +13 is copied into, and the value the
# quick-race path leaves there when no event set one.
OPPONENT_B_GLOBAL = 0x03006150
OPPONENT_B_UNSET = -1
# The other one, which takes the record's +12 PLUS SIXTEEN. Its other
# writers leave 112 on the quick-race path and 256 somewhere else, and the
# career's own values land between 80 and 136.
OPPONENT_A_GLOBAL = 0x03006164
OPPONENT_A_DEFAULT = 112
# The race-flag word, which lives in the context rather than in a global:
# the save's five bits unpack into it, an event's +11 ORs a fixed bit and
# its +6 ORs one of two at random.
RACE_FLAGS_IN_RAM = 0x260
RACE_FLAGS_SAVED_BITS = 5
# The race's own parameters, packed by the setup at 0x12B8DE out of the
# event record: one byte holds the laps in its low four bits, the opponents
# in the next two and the traffic in the top two, and the direction is bit 7
# of the byte five below it.
RACE_PACKED_IN_RAM = 0x04E
RACE_LAPS_BITS = (0, 4)
RACE_OPPONENTS_BITS = (4, 2)
RACE_TRAFFIC_BITS = (6, 2)
RACE_DIRECTION_IN_RAM = 0x049
RACE_DIRECTION_BIT = 7
# The gate that chooses where the race's TIME LIMIT comes from: set, the
# limit is the per-event word at 0x877B8D8 indexed by the global event
# number; clear, it is the 24-entry table at 0x877B878 indexed by the byte
# at +0x04A, multiplied by a global.
RACE_LIMIT_GATE_IN_RAM = 0x248
RACE_LIMIT_BY_EVENT = 0x77B8D8
RACE_LIMIT_OTHERWISE = 0x77B878
RACE_LIMIT_SELECTOR_IN_RAM = 0x04A
# Predicted from the event table BEFORE the races, then measured at the
# first gameplay frame. Each row is the event, what its record says -- laps,
# opponents, traffic, direction -- and the two bytes that were then read out
# of the context.
RACE_PACKED_SEEN = ((0, 1, 1, 1, 0, 81, 0x00),
                    (3, 1, 2, 1, 1, 97, 0x80))


def packed_race(laps: int, opponents: int, traffic: int) -> int:
    """What the setup should leave in that byte, from an event's record."""
    return ((laps & 0xF)
            | ((opponents & 3) << RACE_OPPONENTS_BITS[0])
            | ((traffic & 3) << RACE_TRAFFIC_BITS[0]))
# A tap on this list moves the cursor TWO rows, not one -- the key repeat
# fires inside the hold. Counting presses selects the wrong event, so the
# row is read out of RAM after every press instead.
LIST_ROWS_PER_TAP = 2
LIST_PRESS_LIMIT = 40
TO_THE_GARAGE = (1, 0, 4)
# One more A on the event info starts the race.
START_THE_RACE = 1
# The first event of the DRAG list, which the event table gives as one lap
# against one opponent -- the shortest race the career offers.
EVENT = "MAIN STREET DRAG 1"
EVENT_OPPONENTS = 1
EVENT_LAPS = 1
# The race's own state byte, found by what the win test reads. Section 5w
# mis-stated this before a run corrected it: 8, 9 and 10 are the three
# FAILURE states -- 0x810BC10, 0x810BC30 and 0x810BC50 each test one, and
# 0x12C230 returns "not won" for all three. A race that is won settles at 4.
RACE_PHASE_GLOBAL = 0x03000058   # the race's own phase machine
# Sampled every chunk through one career drag race, recorded whenever it
# changed: (frame, phase).
RACE_PHASE_SEEN = ((12, 2), (36, 0), (60, 11), (192, 2), (2844, 4))
# The countdown of the audio spec's section 101 accepts phase 1 or 11, and
# this run spent frames 60..192 in ELEVEN -- which is where its 3, 2 and 1
# were captured, at 108, 120 and 156. The routine's last step writes 2
# itself, at 0x102D9A, so the countdown ends the phase it runs in.
RACE_PHASE_COUNTDOWN = 11
RACE_PHASE_COUNTDOWN_ENDS_AT = 0x102D9A
RACE_PHASE_AFTER_COUNTDOWN = 2
RACE_PHASE_RESULTS = 4
# Read rather than seen: the time limit writes 9 when a race runs long.
RACE_PHASE_OUT_OF_TIME = 9
# Section 5ai samples the phase once per FRAME instead of once per chunk, so
# a phase shorter than a chunk would show. This is how far past the race's
# start it reads, and which frames' pictures it keeps -- the countdown's
# digits fall on the first four.
TRACE_FRAMES = 264
TRACE_SHOTS = (108, 120, 132, 156, 192, 204)
# And phase ONE exists. Read every frame, the same scripted race gives this,
# where the chunk sampler gave only (12, 2), (36, 0), (60, 11), (192, 2):
RACE_PHASE_TRACED = ((1, 2), (24, 0), (50, 11), (54, 1), (55, 11), (179, 2))
# It lasts a SINGLE FRAME, at 54, inside the countdown's stretch of 11 --
# which is why a sampler that looks once every twelve frames missed it, and
# why the countdown's guard accepts 1 as well as 11: the phase dips to 1
# under the countdown's feet. Two runs put the dip on the same frame.
RACE_PHASE_ONE_AT = 54
RACE_PHASE_ONE_FRAMES = 1
# The two samplings of the same scripted race disagree by about one chunk on
# every transition. Taking a picture does not advance the core -- screenshot
# reads the last video buffer -- so nothing here explains the drift, and
# only the traced numbers are used for order and duration.
RACE_PHASE_SAMPLERS_DRIFT = True
# Statically, 1 and 11 come from ONE routine reached two ways. 0x0FF384
# takes a flag: non-zero writes 5 to a companion global and 1 to the phase,
# zero writes 4 and leaves the phase alone -- so its caller at 0x100E6C,
# which passes zero, writes 11 itself four bytes later.
RACE_PHASE_WRITES_ONE = (0x0FF3C8, 0x104A26)
RACE_PHASE_WRITES_ELEVEN = (0x100E74, 0x104A78)
RACE_PHASE_RESTART_ROUTINE = 0x0FF384
# (call site, the flag it passes); the last is a thunk that forwards its own.
RACE_PHASE_RESTART_CALLERS = ((0x100E6C, 0), (0x10136C, 1),
                              (0x10168E, 1), (0x101C98, None))
RACE_PHASE_COMPANION_GLOBAL = 0x030057A8
# What the companion holds beside each phase: 5 with 1, 2 with 11.
RACE_PHASE_COMPANION_SEEN = ((1, 5), (11, 2))
# The other pair, 0x104A26 and 0x104A78, brackets a seven-iteration loop in
# 0x10497C whose body (0x1043A8 and two maths helpers) waits for nothing.
RACE_PHASE_BRACKET_ROUTINE = 0x10497C
RACE_PHASE_BRACKET_ITERATIONS = 7
# Held: 1 written into the global before every frame of the window where the
# control showed 11. The countdown ran anyway -- the same four digits on the
# same four frames -- so its guard really is indifferent between 1 and 11.
RACE_PHASE_HELD_VALUE = 1
RACE_PHASE_HELD_WINDOW = (55, 178)
RACE_PHASE_HELD_WRITES = 124
RACE_PHASE_HELD_DIGITS = ((108, "3"), (120, "2"), (132, "2"), (156, "1"))
RACE_PHASE_CONTROL_DIGITS = RACE_PHASE_HELD_DIGITS
# It is not inert, though. The handover to 2 came five frames late, and the
# position readout drew 1/2 through the countdown where the control drew
# 2/2 -- so something other than the countdown reads the phase. By frame
# 204 the two runs were indistinguishable again.
RACE_PHASE_HELD_HANDOVER = 184
RACE_PHASE_CONTROL_HANDOVER = 179
RACE_PHASE_HELD_SIDE_EFFECTS = ("the handover to 2 came five frames late",
                                "the position readout drew 1/2, not 2/2")
RACE_PHASE_HELD_SETTLED_BY = 204
# Section 5aj: phase ZERO. Three routines write it, each as its first act --
# at most twenty bytes past its own prologue, before anything else -- so 0
# means AN ENTRY ROUTINE IS RUNNING. Two of them go on to reach the restart
# with its flag set, which leaves 1; the first reaches it with the flag
# clear and writes 11 itself.
RACE_PHASE_ZERO_WRITERS = (0x100BF0, 0x1011BA, 0x101488)
RACE_PHASE_ZERO_PROLOGUES = (0x100BDC, 0x1011AC, 0x101474)
RACE_PHASE_ZERO_WITHIN = 0x14
RACE_PHASE_ENTRY_ENDS = {0x100BDC: 11, 0x1011AC: 1, 0x101474: 1}
# A fourth global goes with it: 1 from the first two entries, 0 from the
# third. Nothing here says what it selects.
RACE_PHASE_ENTRY_COMPANION = 0x03006158
RACE_PHASE_ENTRY_COMPANION_SEEN = (1, 1, 0)
# Measured: 0 held from frame 24 to 49, twenty-six frames of one routine's
# own running time. The screen is dark for longer than that -- read off the
# video buffer's visible pixels, not by eye -- so the phase sits INSIDE the
# load rather than bounding it: dark two frames before 0 begins, and still
# dark for nine frames after 11 has replaced it.
RACE_PHASE_ZERO_AT = 24
RACE_PHASE_ZERO_FRAMES = 26
RACE_PHASE_DARK = (22, 58)
# Three traces of the same scripted race gave the same five frame numbers.
RACE_PHASE_TRACED_RUNS = 3
# And the rule that makes all of this readable: a frame-boundary sampler
# sees only the LAST write of each frame. Twenty-six frames of 0 means a
# routine that really runs that long; one frame of 1 means a routine that
# began and ended inside a single frame, with 1 as its last word on the
# subject -- which is why no 0 appears beside the dip at 54.
RACE_PHASE_SAMPLER_SEES_LAST_WRITE = True
# Anything smaller than this in a hold is an offset into the screen context
# rather than an address of its own; the map uses the same bound.
CONTEXT_BOUND = 0x1000
# The clock's elapsed counter, converted with * 100 / 60 before every
# comparison. Forcing it is how a threshold is reached without waiting.
RACE_ELAPSED_GLOBAL = 0x030059C8
# Section 5ak: 7, 8 and 10 -- and a unification that came with them.
# THE RACE STATE IS THE PHASE. The byte at +0x755 that the win test reads
# is the phase global copied into the context, at three sites; the first
# refuses to copy 7 or 10, the other two copy whatever is there and then
# branch on 7. So the win test's three refusals ARE phase values.
RACE_STATE_IS_THE_PHASE = True
RACE_STATE_COPIES = (0x0FC750, 0x0FC87A, 0x0FC8C6)
RACE_STATE_COPY_SKIPS = (7, 10)
# 8, 9 and 10 are one family: each writes 0xC000 to 0x030000A8 beside the
# phase, and each is one of the win test's three refusals.
RACE_PHASE_ENDINGS = (8, 9, 10)
RACE_PHASE_ENDING_GLOBAL = 0x030000A8
RACE_PHASE_ENDING_VALUE = 0xC000
# What decides which: a bank of one-line predicates on a MODE global, one
# per mode, each returning 1 or 0. These are the ones read.
RACE_MODE_GLOBAL = 0x030058A0
# Section 5al read the bank whole: nine predicates, 0x10ED70 to 0x10EE24,
# covering every value from 0 to 13 with no gap. Five of them accept two.
RACE_MODE_TESTS = {0x10ED70: (0, 8), 0x10ED88: (1, 9), 0x10EDA0: (2, 10),
                   0x10EDB8: (3,), 0x10EDCC: (4, 11), 0x10EDE4: (5,),
                   0x10EDF8: (6,), 0x10EE0C: (7, 12), 0x10EE24: (13,)}
RACE_MODE_BOUND = 14
# The global itself: 31 pool words, 26 reads, 5 writes, and only ONE of
# the writes is an immediate -- 13, at 0x1011DA. The rest come from data.
RACE_MODE_POOLS = 31
RACE_MODE_READS = 26
RACE_MODE_WRITES = 5
RACE_MODE_ONLY_IMMEDIATE = (0x1011DA, 13)
# Two sources: the context's halfword at +0x4C, copied straight in, and
# the HIGH NIBBLE of byte +2 of a record.
RACE_MODE_FROM_CONTEXT = (0x1123AC, 0x11F642)
RACE_MODE_CONTEXT_AT = 0x4C
RACE_MODE_FROM_NIBBLE = 0x1270AA
# ~~The fifth writer, 0x113F14, has not been read here.~~ Section 5as read
# it: it is a THIRD copy of the context's +0x4C, and it derives a second
# global from the low nibble of +0x4E, the packed laps field, beside it.
RACE_MODE_WRITER_UNREAD = 0x113F14
RACE_MODE_WRITER_FIFTH_IS_A_COPY = True
RACE_MODE_LAPS_GLOBAL = 0x030058A4
RACE_MODE_LAPS_FROM = 0x4E
# So all five are accounted for, and they are only three kinds: three
# copies of the context slot, one record nibble, one immediate.
RACE_MODE_WRITER_KINDS = {"context copy": 3, "record nibble": 1,
                          "immediate 13": 1}
# Watched, one trace per discipline: the mode holds 13 until a race is set
# up, and then holds the race's own value for the whole race.
RACE_MODE_FRONT_END = 13
# (the list's discipline as the event list reported it, the mode seen)
RACE_MODE_SEEN = ((0, 2), (1, 3), (2, 5))
# Two further routes reached no race at all -- the list ran out of rows --
# so two of the five disciplines are unmeasured.
RACE_MODE_ROUTES_THAT_MISSED = ("1,0,3,0", "1,0,4,0")
# And +0x4C is one slot with two meanings in turn: the list's discipline
# index while browsing (0, 1, 2), the race's mode once the race is built
# (2, 3, 5). The same trap +0x3FB sprang in section 5ag.
RACE_MODE_SLOT_IS_SHARED = True
# 9 is the event's own limit, and its routine runs only in mode 5 -- which
# is why a career drag never reaches it however long it runs. Forced: the
# clock's counter held at 10000 with the mode held at 5, and 9 arrived.
RACE_PHASE_NINE_GATE = 0x10EDE4
RACE_PHASE_NINE_FORCED = (10000, 203)
# 10 is the clock's own ceiling and needs no mode at all: the drawing
# routine compares the same converted time against 0xEA60 -- 60000
# hundredths, ten minutes. Forced with the counter alone at 40000.
RACE_PHASE_TEN_CEILING = 0xEA60
RACE_PHASE_TEN_FORCED = (40000, 203)
RACE_PHASE_TEN_NEEDS_NO_MODE = True
# And the control that makes both mean something: the counter at 10000
# WITHOUT the mode fired neither -- too small for the ceiling, and the
# limit's routine was not running.
RACE_PHASE_NEITHER_FORCED = 10000
# 8 wants mode 2 or 10 AND a counter at +0x4E4 of the race structure to
# pass 0x6FFFF, where it is clamped. The counter is a field of a structure
# this harness does not resolve, so 8 stays unreached.
RACE_PHASE_EIGHT_GATE = 0x10EDA0
RACE_PHASE_EIGHT_COUNTER_AT = 0x4E4
RACE_PHASE_EIGHT_CEILING = 0x6FFFF
RACE_PHASE_EIGHT_FORCED_FRAMES = 981
# ~~8 stays unreached.~~ Section 5am reached it by DRIVING, with nothing
# forced: the throttle held and the gears never changed, the counter
# climbs about 266 a frame and meets its clamp at frame 1805.
RACE_PHASE_EIGHT_REACHED = True
RACE_PHASE_EIGHT_AT = 1805
# The structure was found by behaviour, not by address: every word in RAM
# that could be a pointer, read at +0x4E4 early and late, left exactly one
# whose field had only climbed. This boot put it here; the search is the
# reproducible part, not the number.
RACE_PHASE_EIGHT_BASE_SEEN = 0x02028058
RACE_PHASE_EIGHT_CANDIDATES = 102
RACE_PHASE_EIGHT_GREW = 1
# (frame, the counter) through the last seconds. The clamp and the phase
# land on the SAME frame, which is the whole claim.
RACE_PHASE_EIGHT_COUNTER_SEEN = ((1798, 457828), (1802, 458726),
                                 (1805, 458751))
# What the screen says: at 1800 nothing, at 1810 a wrecked car under a red
# cross, still there at 1950, and the clock stopped at 0:27.
RACE_PHASE_EIGHT_SHOWS_FROM = 1810
RACE_PHASE_EIGHT_CLOCK_STOPS_AT = "0:27"
RACE_PHASE_EIGHT_IS = "the engine blown"
# And why the earlier runs missed it: 1,400 frames was about four hundred
# short of the clamp. The negative was a budget, not a property.
RACE_PHASE_EIGHT_MISSED_BY = 1400
# ~~Holding the mode at 2 for 981 frames of a drag race was not enough.~~
# It was not a test at all: section 5al measured a drag race running in
# mode 2 already, so those 981 writes changed nothing. 8's mode is the
# drag's own, and the only condition still untested is the counter.
RACE_PHASE_EIGHT_HOLD_WAS_A_NO_OP = True
RACE_PHASE_EIGHT_IS_THE_DRAGS_MODE = True
# 7 is not an ending at all. Six sites write it, and five of them do the
# same thing beside it: a screen id into the context at +0x414 and a call
# to one shared routine. It is the phase of LEAVING THE RACE FOR A SCREEN,
# which is also why the first state copy refuses to pass it on.
RACE_PHASE_SEVEN_WRITERS = (0x10244A, 0x10EB4C, 0x10EC74, 0x10ECBA,
                            0x125612, 0x12564C)
RACE_PHASE_SEVEN_SCREEN_AT = 0x414
RACE_PHASE_SEVEN_CALLS = 0x81268EC
RACE_PHASE_SEVEN_SCREENS = (0x26, 0x00, 0x0F, 0x13)
# ~~Read, not watched: no run here has been driven out of a race.~~
# Section 5an drove out of one. START opens the pause menu -- CONTINUE,
# QUIT, OPTIONS -- DOWN takes QUIT, A raises "QUIT: ARE YOU SURE?" with NO
# selected, RIGHT takes YES, and A confirms. The phase becomes 7 on that
# very frame, five frames before the screen blanks.
RACE_PHASE_SEVEN_REACHED = True
RACE_PHASE_SEVEN_AT = 1000
RACE_PHASE_SEVEN_HOW = (("START", 600), ("DOWN", 700), ("A", 800),
                        ("RIGHT", 900), ("A", 1000))
RACE_PHASE_SEVEN_DARK = (1005, 1026)
RACE_PHASE_SEVEN_LANDS_ON = "UNDERGROUND CHALLENGE"
RACE_PHASE_SEVEN_IS = "quitting the race from the pause menu"
# Pausing alone is not it: the pause menu was up at frame 650 with the
# phase still 2.
RACE_PHASE_SEVEN_PAUSE_ALONE = 2
# And neither is the failed race's results screen: A there RETRIES, which
# shows as a whole second race rather than a screen change.
RACE_RESULTS_A_RETRIES = ((3019, 0), (3046, 11), (3049, 1), (3050, 11),
                          (3172, 2))
RACE_RESULTS_SAYS = "EVENT FAILED"
# The trap that cost two runs: the throttle IS the A button, so while it
# is held no menu ever sees a fresh press and every A is swallowed.
THROTTLE_IS_THE_A_BUTTON = True
# Where quitting lands, which also names the career's five rows -- and
# with them the modes measured in section 5al.
DISCIPLINE_MENU_ROWS = ("CIRCUIT", "DRAG", "DRIFT", "BONUS", "GARAGE")
RACE_MODE_NAMED = {5: "CIRCUIT", 2: "DRAG", 3: "DRIFT"}
# So the two routes that reached no race were the last two rows: BONUS,
# which has no event open on a fresh profile, and GARAGE, which is not a
# race at all. The misses were the menu, not the harness.
RACE_MODE_ROWS_THAT_MISSED = ("BONUS", "GARAGE")
# Section 5ao went after the high halves of the five pairs. The front end
# first: the main menu's six rows, and what RACE NOW offers under them.
MAIN_MENU_ROWS = ("RACE NOW", "GO UNDERGROUND", "MINI GAMES", "GARAGE",
                  "PROFILE", "MULTIPLAYER")
RACE_NOW_ROWS = ("RANDOM RACE", "CUSTOM RACE")
CAREER_MENU_ROW = 1
# Two more modes watched, both from RACE NOW: its random race drew a
# drift, and its custom race opened a four-car single-lap race in mode 0.
RACE_MODE_SEEN_QUICK = ((("RACE NOW", "RANDOM RACE"), 3),
                        (("RACE NOW", "CUSTOM RACE"), 0))
# And the quick race's limit gate reads 0, which is section 5ae's own
# reading of that byte seen from the other side.
RACE_QUICK_LIMIT_GATE = 0
# Where the nibble writer takes its value: byte 2 of a request record in
# RAM, its high nibble. Byte 0's low six bits go to 0x03005520 and index
# a ROM table at 0x08786618.
RACE_REQUEST_RECORD = 0x03006530
RACE_REQUEST_MODE_AT = 2
RACE_REQUEST_TABLE = 0x08786618
# MULTIPLAYER is the obvious candidate for the high halves -- five low
# modes, five high ones, one link-cable row -- and one core cannot get
# there: the screen stops at CONNECTING / WAITING FOR PLAYERS with the
# mode still at the front end's 13.
MULTIPLAYER_STOPS_AT = "CONNECTING... WAITING FOR PLAYERS"
MULTIPLAYER_MODE_STAYS = 13
# So the pair was tested by force instead. The career drag's own halfword
# at +0x4C was held at 10 -- 2 plus 8, with the neighbouring packed byte
# preserved by writing the whole word as 0x0051000A -- and the mode took
# it: 13 at frame 1, 10 at frame 3, exactly as the drag takes 2.
RACE_MODE_HIGH_FORCED = (0x4C, 0x0051000A, 10)
RACE_MODE_HIGH_TAKEN_AT = 3
# A race-shaped sequence then ran, but a shorter one and without the
# one-frame dip: the load was 7 frames instead of 37 and the countdown
# 26..137 instead of 50..179.
RACE_MODE_HIGH_PHASES = ((1, 2), (24, 0), (26, 11), (137, 2))
RACE_MODE_HIGH_DARK = (22, 28)
# And the screen drew an incoherent scene. So the guard accepts the high
# twin while the career's setup does not prepare it: the pairing is
# supported as code structure, NOT as a playable mode.
RACE_MODE_HIGH_DREW_NOTHING = True
RACE_MODE_HIGH_IS_PLAYABLE = False
# Section 5ap lifted the bound section 5ao recorded. The libretro core this
# file drives has NO serial support: its wrapper source carries no mention
# of lockstep, link, sio or multiplayer, so nothing here can ever connect
# two instances -- and loading the same DLL twice would share its globals.
LIBRETRO_HAS_NO_SERIAL = True
LIBRETRO_WRAPPER = "tools/mgba/libretro.c"
# The standalone build does have it, in one process: its multiplayer
# windows are extra windows wired by the lockstep SIO driver.
STANDALONE_MGBA = "tools/mgba/app/mGBA-0.10.5-win64/mGBA.exe"
STANDALONE_STRINGS = ("Lockstep", "New multiplayer window",
                      "QGBA::MultiplayerController")
# Driven by scripts/link_mgba.ps1 and confirmed by the emulator itself:
# two visible windows, ONE process id, and these titles.
LINKED_WINDOW_TITLES = ("Joueur 1 of 2", "Joueur 2 of 2")
LINKED_PROCESSES = 1
LINKED_WINDOWS = 2
# Each player saves separately, beside the ROM COPY the script opens -- the
# cartridge itself is never opened and gains no files.
LINKED_SAVES = ("linked.sav", "linked.sa2")
# What a linked session can do that this harness cannot: each window has its
# own scripting console, and the build exposes these calls plus a socket
# library, so memory can be read per player over one port each.
LINKED_SCRIPTING = ("read8", "read16", "read32", "write32", "setKeys",
                    "getKeys", "runFrame", "keysRead")
# What it cannot do: the windows run free, so the frame-by-frame reading
# every section since 5ai relies on is not available inside a link.
LINKED_IS_FRAME_ACCURATE = False
# Section 5aq drove both instances to the game's own multiplayer screen,
# and they connected. The walk, and what each screen said:
LINKED_HANDSHAKE = ("CONNECTING.... WAITING FOR PLAYERS",
                    "CONNECTING.... 2 PLAYERS READY",
                    "ACCEPT 2 PLAYERS READY")
# One side gets ACCEPT and the other only BACK; which side is which
# follows the window, not the player number.
LINKED_ACCEPT_IS_ONE_SIDED = True
# Then: a car each, a discipline, a track, and a race with both cars in it.
LINKED_SETUP = ("SELECT CAR", "RACE NOW", "track list")
# The link offers TWO disciplines, not the career's five.
LINKED_DISCIPLINES = ("CIRCUIT", "DRAG")
LINKED_TRACKS = ("CITY HALL", "INDUSTRIAL TOUR", "FAIRGROUND", "FREEWAY",
                 "STADIUM", "DOCKS", "THE ARCHWAY", "FINANCIAL DISTRICT",
                 "OLD CITY")
# The race ran on both windows at once: POS 1/2 against POS 2/2, one lap,
# the same clock on both.
LINKED_RACE_POSITIONS = ("POS 1/2", "POS 2/2")
# And the measurement this whole bridge was built for, read through the
# scripting console of the window titled Joueur 1 of 2, mid-race:
LINKED_MODE_SEEN = 0
LINKED_PHASE_SEEN = 2
LINKED_CONTEXT_4C_SEEN = 0
# Which REFUSES the obvious reading of section 5al's pairs. A linked race
# does not take its discipline's value plus eight: it takes 0, the same
# value a single-player CUSTOM RACE takes. The high halves 8..12 are still
# unobserved, and the link is not where they live -- at least not for this
# race type.
LINKED_MODE_IS_A_HIGH_ONE = False
LINKED_MODE_MATCHES_CUSTOM_RACE = True
# Section 5ar ran the link's other discipline and read BOTH players.
# A linked drag has four strips of its own, against the circuit's nine,
# and one option screen the circuit does not show.
LINKED_DRAG_TRACKS = ("MAIN STREET", "FAIRGROUND", "WAREHOUSE", "FREEWAY")
LINKED_DRAG_OPTION = ("DIRECTION", "FORWARD")
# Read mid-race, host first, then the other window: (mode, phase, +0x4C).
LINKED_DRAG_READ = ((2, 2, 2), (2, 2, 0))
LINKED_DRAG_DIRECTION_BYTE = 0
# The mode agrees on both sides and it is the CAREER DRAG'S OWN VALUE, so
# the link does not shift a discipline's mode at all. With the circuit's 0
# beside it, both of the link's disciplines now say the same thing and the
# pairing hypothesis is dead for the link.
LINKED_DRAG_MODE_IS_THE_CAREERS = True
# But the slot the mode is copied from does NOT agree: +0x4C holds the
# mode on the host and zero on the other player, so the guest's mode came
# from somewhere else -- the record's nibble, or never from that slot.
LINKED_CONTEXT_SLOT_DISAGREES = True
# Section 5as went after the guest's own writer and did NOT catch it, but
# narrowed it to two candidates and no more: with all five writers read,
# the guest's mode is either the record nibble at 0x1270AA or a context
# copy taken while +0x4C still held it and cleared afterwards.
LINKED_GUEST_WRITER_CANDIDATES = (0x1270AA, "a context copy, then cleared")
LINKED_GUEST_WRITER_FOUND = False
# Why it was not caught: a debugger watchpoint stops that instance, the
# other side times out to WAITING FOR PLAYERS, and the link DOES NOT
# RECOVER -- backing out and re-entering left both sides waiting, and only
# restarting the emulator brought it back.
LINKED_WATCHPOINT_BREAKS_THE_LINK = True
LINKED_WATCHPOINT_RECOVERS = False
# Two things that did help, and are worth keeping:
# the profiles live in the working directory, so pointing -Work at a
# folder that already has linked.sav and linked.sa2 skips the name entry
# and the car purchase on both sides;
LINKED_WORK_DIR_KEEPS_PROFILES = True
# and the attract loop reclaims an idle window within seconds, which is
# what makes a two-window walk fragile: each side idles while the other
# is being driven, and a key sent to a window in attract mode is lost.
LINKED_ATTRACT_RECLAIMS_IDLE = True
RACE_STATE_IN_RAM = 0x755
RACE_STATE_FAILED = (8, 9, 10)
RACE_STATE_WON_SEEN = 4
# What one win paid, measured. The points are a WORD in the context and a
# ten-bit field in the save, so a reward can overflow: 1023 + 8 read back as
# 1031 live and as 7 once the header was packed.
REWARD_SEEN = 8
POINTS_BEFORE_SEEN = 1023
POINTS_AFTER_SEEN = 1031
POINTS_PACKED_SEEN = 7
# The bytes the save took on the win, every one of them predicted by the
# routines section 5w read.
WRITTEN_ON_A_WIN = (0, 1, 2, 3, 36, 42, 44, 54, 59, 500)
WRITTEN_MEANS = {
    0: "the two seven-bit career counters, 10 -> 11 and 8 -> 9",
    1: "the same halfword's top byte",
    2: "the ten-bit points field, which WRAPPED to 7",
    3: "the same field's top bits",
    36: "a three-bit unlock entry, 1 -> 2",
    42: "DISTANCE DRIVEN, 500 -> 502",
    44: "NUMBER OF COLLISIONS",
    54: "FASTEST SPEED, 156 MPH",
    59: "the DRAG discipline's own counter, 0 -> 1",
    500: "the checksum",
}
# The two announcements, in the order the code calls the two routines.
ANNOUNCED = (("UNLOCKED: FRONT BUMPER LEVEL 1", 11, "the looks table"),
             ("UNLOCKED: Toyota Celica", 9, "the car ladder"))
# And with the first counter planted at 29 instead of 10, the same win drew
# the message the gate's own step predicts.
ANNOUNCED_AT_THIRTY = "UNLOCKED: PERFORMANCE LEVEL 2"
# The five-hundred-mile car, named on screen with a control.
MILES_CAR = "Nissan Skyline"
MILES_CAR_RECORD = 0
MILES_CAR_LOCKED = ("????", "CAR IS LOCKED")
MILES_CAR_OWNED = "YOU OWN THIS CAR"
# The run that won, kept so a later one can be compared against it.
WINNING_RUN = {"parts": 10, "cars": 8, "points": 1023,
               "shift_at": 112, "shifts": 112, "frames": 2784}
# And a loss is cheap to cause: the same inputs with the points at 100 lost
# at every shift threshold tried.
LOSING_POINTS = 100
LOSING_THRESHOLDS = (100, 112, 120, 128)


def profile(parts: int, cars: int, points: int = 1023,
            miles: int = sv.OWNS_A_CAR_MILES, done: int = 0,
            open_them: bool = False) -> bytes:
    """A save that owns a car, opens the career and carries both counters."""
    image = bytearray(dr.plant(groups=["w0", "w6"]))
    bits = int.from_bytes(bytes(image[:8]), "little")
    bits |= points << 16
    bits |= 0x3FFFF << 26
    image[:8] = bits.to_bytes(8, "little")
    struct.pack_into("<H", image, sv.OWNS_A_CAR_AT, miles)
    for discipline in range(DISCIPLINE_COUNTERS):
        image[sv.DISCIPLINE_PROGRESS_AT + discipline] = done
    if open_them:
        full = sum(UNLOCK_ENTRY_TOP << (UNLOCK_ENTRY_BITS * n)
                   for n in range(UNLOCK_ENTRIES))
        width = UNLOCK_ENTRIES * UNLOCK_ENTRY_BITS // 8
        image[UNLOCK_ENTRIES_AT:UNLOCK_ENTRIES_AT + width] =             full.to_bytes(width, "little")
    image = bytearray(sv.set_progress(bytes(image), parts, cars))
    struct.pack_into("<I", image, sv.CHECKSUM_AT, sv.checksum(bytes(image)))
    return bytes(image)


class Watch:
    """The handful of context bytes a win is supposed to move."""

    def __init__(self, core, runtime):
        self.core = core
        self.runtime = runtime
        self.base = struct.unpack(
            "<I", core.read(dr.CONTEXT_POINTER, 4))[0]

    def byte(self, at: int) -> int | None:
        got = self.runtime.try_read(self.core, self.base + at, 1)
        return got[0] if got else None

    def word(self, at: int) -> int | None:
        got = self.runtime.try_read(self.core, self.base + at, 4)
        return struct.unpack("<I", got)[0] if got else None

    def read(self) -> dict:
        got = self.runtime.try_read(
            self.core, self.base + sv.DISCIPLINE_PROGRESS_IN_RAM,
            sv.DISCIPLINES)
        half = self.runtime.try_read(
            self.core, self.base + LIST_DISCIPLINE_IN_RAM, 2)
        return {"points": self.word(sv.CATALOGUE_POINTS_IN_RAM),
                "list_discipline":
                    struct.unpack("<H", half)[0] if half else None,
                "window": self.byte(LIST_WINDOW_IN_RAM),
                "row": self.byte(LIST_ROW_IN_RAM),
                "parts_progress": self.byte(sv.PROGRESS_A_IN_RAM),
                "car_progress": self.byte(sv.PROGRESS_B_IN_RAM),
                "state": self.byte(RACE_STATE_IN_RAM),
                "disciplines": list(got) if got else None}


def walk(driver, runtime, core, rows, shots_tag: str = "step") -> list:
    """Press DOWN then A once per entry, reporting where each lands."""
    out = []
    for number, downs in enumerate(rows):
        for _ in range(downs):
            driver.tap("DOWN", f"down{number}")
        driver.tap("A", f"{shots_tag}{number}")
        runtime.run_frames(core, 170)
        _, _, name = driver.frame(f"{shots_tag}{number}")
        out.append({"step": number, "downs": downs,
                    "depth": driver.depth(), "shot": name})
    return out


def poke(core, address: int, value: int) -> None:
    """Write one word into the core's own memory, through its maps.

    The libretro descriptors hand out raw host pointers, so a write is a
    memmove into the right one. This exists for ONE purpose: holding a
    single global at a chosen value across a race, so that the race differs
    in that value and in nothing else.
    """
    data = struct.pack("<i", value)
    for start, (pointer, length) in core.maps.items():
        if start <= address and address + len(data) <= start + length:
            ctypes.memmove(pointer + address - start, data, len(data))
            return
    raise ValueError(f"no memory map holds {address:#010x}")


def peek(core, address: int) -> int:
    """The signed word at an address, which is how the game reads this one."""
    return struct.unpack("<i", core.read(address, 4))[0]


def to_event(driver, watch, want: int) -> dict:
    """Press DOWN until the list's own selection is the event asked for."""
    seen = []
    for press in range(LIST_PRESS_LIMIT):
        here = watch.byte(LIST_WINDOW_IN_RAM) + watch.byte(LIST_ROW_IN_RAM)
        seen.append(here)
        if here == want:
            return {"selected": here, "presses": press, "seen": seen}
        driver.tap("DOWN" if here < want else "UP", f"pick{press}")
    return {"selected": seen[-1], "presses": LIST_PRESS_LIMIT, "seen": seen}


def check() -> int:
    """The offline half: what the run measured, against what 5w predicted."""
    bad = 0

    def want(condition: bool, said: str) -> None:
        nonlocal bad
        print(f"    {'ok  ' if condition else 'FAIL'} {said}")
        bad += not condition

    print("  the event, and what a win paid")
    want(EVENT_OPPONENTS == 1 and EVENT_LAPS == 1,
         f"{EVENT} is {EVENT_LAPS} lap against {EVENT_OPPONENTS} opponent, "
         f"the shortest race the career offers")
    want(POINTS_AFTER_SEEN - POINTS_BEFORE_SEEN == sv.REWARD_PER_EVENT
         == REWARD_SEEN,
         f"the points went {POINTS_BEFORE_SEEN} -> {POINTS_AFTER_SEEN} in "
         f"the context: {REWARD_SEEN}, the byte the reward table holds")
    want(POINTS_PACKED_SEEN == POINTS_AFTER_SEEN & ((1 << sv.POINTS_BITS) - 1),
         f"and {POINTS_AFTER_SEEN} does not fit {sv.POINTS_BITS} bits, so "
         f"the packed field took {POINTS_PACKED_SEEN}: a reward can wrap")
    want(set(WRITTEN_ON_A_WIN) == set(WRITTEN_MEANS),
         f"the save took {len(WRITTEN_ON_A_WIN)} bytes, each one named")
    want(0 in WRITTEN_ON_A_WIN and 1 in WRITTEN_ON_A_WIN,
         "the header's first halfword, which is where 5w put both counters")
    want(sv.DISCIPLINE_PROGRESS_AT in WRITTEN_ON_A_WIN,
         f"and byte {sv.DISCIPLINE_PROGRESS_AT}, which 5w called the first "
         f"discipline's own counter")

    print("\n  the announcements")
    for said, value, whose in ANNOUNCED:
        want(said.startswith("UNLOCKED:"),
             f"{said} -- {whose} at {value}")
    want(ANNOUNCED_AT_THIRTY.endswith("LEVEL 2")
         and sv.PERFORMANCE_LEVEL_2_AT == sv.CATALOGUE_GATE_STEP,
         f"and with the counter planted at {sv.PERFORMANCE_LEVEL_2_AT - 1} "
         f"the same win drew {ANNOUNCED_AT_THIRTY}, which is "
         f"(2 - 1) * {sv.CATALOGUE_GATE_STEP}")

    print("\n  the race's packed parameters")
    for event, laps, opponents, traffic, way, packed, byte in \
            RACE_PACKED_SEEN:
        want(packed == packed_race(laps, opponents, traffic)
             and byte == (way << RACE_DIRECTION_BIT),
             f"event {event}: the table says {laps} lap, {opponents} "
             f"opponents, traffic {traffic}, direction {way}, so "
             f"+{RACE_PACKED_IN_RAM:#05x} must be {packed} and "
             f"+{RACE_DIRECTION_IN_RAM:#05x} {byte:#04x} -- and in the "
             f"emulator it was")
    want(len({row[5] for row in RACE_PACKED_SEEN}) == 2
         and len({row[6] for row in RACE_PACKED_SEEN}) == 2,
         "two events, two different bytes and two different direction "
         "bits: a control, not one reading taken twice")

    print("\n  the race's phase machine")
    series = [phase for _, phase in RACE_PHASE_SEEN]
    want(series == [2, 0, 11, 2, 4],
         "one career drag race went "
         + " -> ".join(str(phase) for phase in series)
         + " at frames "
         + ", ".join(str(frame) for frame, _ in RACE_PHASE_SEEN))
    want(RACE_PHASE_COUNTDOWN in series
         and series[series.index(RACE_PHASE_COUNTDOWN) + 1]
         == RACE_PHASE_AFTER_COUNTDOWN,
         f"the countdown's digits fell inside phase "
         f"{RACE_PHASE_COUNTDOWN}, and its last step writes "
         f"{RACE_PHASE_AFTER_COUNTDOWN} itself at "
         f"{RACE_PHASE_COUNTDOWN_ENDS_AT:#08x} -- so the countdown ends the "
         f"phase it runs in")
    want(series[-1] == RACE_PHASE_RESULTS
         and RACE_PHASE_OUT_OF_TIME not in series,
         f"the race ended on phase {RACE_PHASE_RESULTS}, and "
         f"{RACE_PHASE_OUT_OF_TIME} -- what the time limit writes -- was "
         f"never reached, which is right for a race that finished")

    print("\n  phase 1, and what it shares with 11")
    traced = [phase for _, phase in RACE_PHASE_TRACED]
    at = traced.index(1)
    want(1 in traced and traced[at - 1] == traced[at + 1] == 11
         and RACE_PHASE_TRACED[at + 1][0] - RACE_PHASE_TRACED[at][0]
         == RACE_PHASE_ONE_FRAMES,
         f"read every frame, the race dips to 1 for exactly "
         f"{RACE_PHASE_ONE_FRAMES} frame, at {RACE_PHASE_ONE_AT}, with 11 "
         f"on both sides -- so the chunk sampler had one chance in "
         f"{dr.SHIFT_SAMPLE} of catching it and missed")
    flags = dict(call for call in RACE_PHASE_RESTART_CALLERS
                 if call[1] is not None)
    want(len(RACE_PHASE_WRITES_ONE) == len(RACE_PHASE_WRITES_ELEVEN) == 2
         and set(flags.values()) == {0, 1}
         and RACE_PHASE_WRITES_ELEVEN[0] - min(flags) == 8,
         f"1 and 11 are one routine reached two ways: "
         f"{RACE_PHASE_RESTART_ROUTINE:#08x} writes 1 when its flag is set "
         f"and nothing when it is clear, and the caller that passes zero, "
         f"{min(flags):#08x}, writes 11 itself eight bytes later")
    want(RACE_PHASE_BRACKET_ROUTINE < RACE_PHASE_WRITES_ONE[1]
         < RACE_PHASE_WRITES_ELEVEN[1]
         and dict(RACE_PHASE_COMPANION_SEEN) == {1: 5, 11: 2},
         f"the other pair brackets a {RACE_PHASE_BRACKET_ITERATIONS}-pass "
         f"loop in {RACE_PHASE_BRACKET_ROUTINE:#08x}, and the companion "
         f"global {RACE_PHASE_COMPANION_GLOBAL:#010x} moves with the phase: "
         f"5 beside 1, 2 beside 11")
    want(RACE_PHASE_HELD_DIGITS == RACE_PHASE_CONTROL_DIGITS
         and RACE_PHASE_HELD_WRITES
         == RACE_PHASE_HELD_WINDOW[1] - RACE_PHASE_HELD_WINDOW[0] + 1,
         f"held at {RACE_PHASE_HELD_VALUE} through frames "
         f"{RACE_PHASE_HELD_WINDOW[0]}..{RACE_PHASE_HELD_WINDOW[1]} -- "
         f"{RACE_PHASE_HELD_WRITES} writes, one per frame -- the countdown "
         f"still drew "
         + ", ".join(f"{digit} at {frame}"
                     for frame, digit in RACE_PHASE_HELD_DIGITS)
         + ", exactly as the control did")
    want(RACE_PHASE_HELD_HANDOVER > RACE_PHASE_CONTROL_HANDOVER
         and len(RACE_PHASE_HELD_SIDE_EFFECTS) == 2
         and RACE_PHASE_HELD_SETTLED_BY > RACE_PHASE_HELD_HANDOVER,
         "the phase is not inert, though: "
         + "; ".join(RACE_PHASE_HELD_SIDE_EFFECTS)
         + f" -- and the two runs were indistinguishable again by frame "
         f"{RACE_PHASE_HELD_SETTLED_BY}")

    print("\n  phase 0, the entry routines")
    want(all(0 < write - prologue <= RACE_PHASE_ZERO_WITHIN
             for write, prologue in zip(RACE_PHASE_ZERO_WRITERS,
                                        RACE_PHASE_ZERO_PROLOGUES)),
         f"all {len(RACE_PHASE_ZERO_WRITERS)} writers of 0 sit within "
         f"{RACE_PHASE_ZERO_WITHIN} bytes of their own prologue -- it is "
         f"what each routine does first, so 0 means an entry routine is "
         f"running")
    want(set(RACE_PHASE_ENTRY_ENDS) == set(RACE_PHASE_ZERO_PROLOGUES)
         and sorted(set(RACE_PHASE_ENTRY_ENDS.values())) == [1, 11],
         "and each of them ends somewhere named: "
         + ", ".join(f"{at:#08x} in {ends}"
                     for at, ends in sorted(RACE_PHASE_ENTRY_ENDS.items()))
         + " -- so 0 opens what 1 and 11 close")
    first, last = RACE_PHASE_DARK
    want(first < RACE_PHASE_ZERO_AT
         and RACE_PHASE_ZERO_AT + RACE_PHASE_ZERO_FRAMES - 1 < last,
         f"the screen is dark from frame {first} to {last}, read off the "
         f"video buffer's visible pixels, and 0 runs {RACE_PHASE_ZERO_AT}.."
         f"{RACE_PHASE_ZERO_AT + RACE_PHASE_ZERO_FRAMES - 1} -- strictly "
         f"inside it, so the phase is the middle of the load and not its "
         f"edges")
    want(RACE_PHASE_SAMPLER_SEES_LAST_WRITE
         and RACE_PHASE_TRACED_RUNS == 3,
         f"{RACE_PHASE_TRACED_RUNS} traces of the same scripted race gave "
         f"the same five frame numbers; and a frame-boundary sampler shows "
         f"only each frame's last write, which is why the dip to 1 carries "
         f"no 0 beside it")

    print("\n  7, 8 and 10, and what the state byte really is")
    want(RACE_STATE_IS_THE_PHASE and len(RACE_STATE_COPIES) == 3
         and set(RACE_STATE_COPY_SKIPS) == {7, 10}
         and set(RACE_PHASE_ENDINGS) == set(RACE_STATE_FAILED),
         f"the byte at {RACE_STATE_IN_RAM:#05x} the win test reads is the "
         f"phase COPIED, at {len(RACE_STATE_COPIES)} sites, the first "
         f"refusing {RACE_STATE_COPY_SKIPS} -- so its three refusals "
         f"{RACE_STATE_FAILED} are phase values, not a machine of their own")
    want(RACE_PHASE_ENDING_VALUE == 0xC000
         and len(RACE_PHASE_ENDINGS) == 3,
         f"and {RACE_PHASE_ENDINGS} are one family: each writes "
         f"{RACE_PHASE_ENDING_VALUE:#06x} to "
         f"{RACE_PHASE_ENDING_GLOBAL:#010x} beside the phase")
    want(RACE_PHASE_NINE_GATE in RACE_MODE_TESTS
         and RACE_MODE_TESTS[RACE_PHASE_NINE_GATE] == (5,)
         and RACE_PHASE_NINE_FORCED[0] < RACE_PHASE_TEN_FORCED[0],
         f"9 is the event's own limit and its routine runs only in mode "
         f"{RACE_MODE_TESTS[RACE_PHASE_NINE_GATE][0]}, tested at "
         f"{RACE_PHASE_NINE_GATE:#08x}: with the clock held at "
         f"{RACE_PHASE_NINE_FORCED[0]} AND the mode held, 9 arrived at "
         f"frame {RACE_PHASE_NINE_FORCED[1]}")
    want(RACE_PHASE_TEN_NEEDS_NO_MODE
         and RACE_PHASE_TEN_CEILING == 0xEA60,
         f"10 is the clock's own ceiling, {RACE_PHASE_TEN_CEILING:#07x} "
         f"hundredths -- ten minutes -- and needs no mode: the clock held "
         f"at {RACE_PHASE_TEN_FORCED[0]} alone brought it at frame "
         f"{RACE_PHASE_TEN_FORCED[1]}")
    want(RACE_PHASE_NEITHER_FORCED == RACE_PHASE_NINE_FORCED[0]
         and RACE_PHASE_NEITHER_FORCED < RACE_PHASE_TEN_FORCED[0],
         f"and the control: {RACE_PHASE_NEITHER_FORCED} without the mode "
         f"fired neither -- too small for the ceiling, and the limit's "
         f"routine was not running")
    want(RACE_MODE_TESTS[RACE_PHASE_EIGHT_GATE] == (2, 10)
         and RACE_PHASE_EIGHT_REACHED,
         f"8 wants mode {RACE_MODE_TESTS[RACE_PHASE_EIGHT_GATE]} AND a "
         f"counter at +{RACE_PHASE_EIGHT_COUNTER_AT:#05x} of the race "
         f"structure past {RACE_PHASE_EIGHT_CEILING:#07x}; both readings "
         f"held, and section 5am drove to it rather than forcing it")
    want(len(RACE_PHASE_SEVEN_WRITERS) == 6
         and RACE_PHASE_SEVEN_REACHED,
         f"7 is no ending: its {len(RACE_PHASE_SEVEN_WRITERS)} sites write "
         f"a screen id into the context at "
         f"+{RACE_PHASE_SEVEN_SCREEN_AT:#05x} and call "
         f"{RACE_PHASE_SEVEN_CALLS:#09x} -- leaving the race for a screen, "
         f"which is why the first state copy refuses to pass it on")

    print("\n  leaving the race, phase 7 watched")
    want(RACE_PHASE_SEVEN_AT == RACE_PHASE_SEVEN_HOW[-1][1]
         and RACE_PHASE_SEVEN_HOW[-1][0] == "A",
         "7 arrived on the frame the confirmation was taken, after "
         + ", ".join(f"{key} at {frame}"
                     for key, frame in RACE_PHASE_SEVEN_HOW)
         + f" -- {RACE_PHASE_SEVEN_IS}")
    want(RACE_PHASE_SEVEN_DARK[0] > RACE_PHASE_SEVEN_AT,
         f"and it came {RACE_PHASE_SEVEN_DARK[0] - RACE_PHASE_SEVEN_AT} "
         f"frames BEFORE the screen blanked, which is the right order for "
         f"a phase that asks for a screen rather than reporting one; it "
         f"landed on {RACE_PHASE_SEVEN_LANDS_ON}")
    want(RACE_PHASE_SEVEN_PAUSE_ALONE == RACE_PHASE_AFTER_COUNTDOWN
         and RACE_RESULTS_A_RETRIES[0][1] == 0,
         f"two controls say what 7 is not: the pause menu was up with the "
         f"phase still {RACE_PHASE_SEVEN_PAUSE_ALONE}, and A on the "
         f"{RACE_RESULTS_SAYS} screen RETRIED -- a whole second race, "
         + " -> ".join(str(phase) for _, phase in RACE_RESULTS_A_RETRIES)
         + " -- not a way out")
    want(THROTTLE_IS_THE_A_BUTTON
         and dr.THROTTLE == "A",
         "and the trap that cost two runs: the throttle IS the A button, "
         "so while it is held no menu sees a fresh press and every "
         "confirmation is swallowed")
    want(len(DISCIPLINE_MENU_ROWS) == DISCIPLINE_COUNTERS
         and set(RACE_MODE_NAMED.values()) < set(DISCIPLINE_MENU_ROWS),
         "quitting lands on the career's five rows, "
         + ", ".join(DISCIPLINE_MENU_ROWS)
         + ", which names the modes of section 5al: "
         + ", ".join(f"{mode} is {what}"
                     for mode, what in sorted(RACE_MODE_NAMED.items()))
         + f", and the two routes that reached no race were "
         + " and ".join(RACE_MODE_ROWS_THAT_MISSED))

    print("\n  the modes above seven")
    want(len(MAIN_MENU_ROWS) == 6
         and MAIN_MENU_ROWS[CAREER_MENU_ROW] == "GO UNDERGROUND"
         and MAIN_MENU_ROWS[-1] == "MULTIPLAYER",
         "the main menu's rows are "
         + ", ".join(MAIN_MENU_ROWS)
         + f"; every race driven so far came from row {CAREER_MENU_ROW}")
    want(dict(RACE_MODE_SEEN_QUICK)[("RACE NOW", "CUSTOM RACE")] == 0
         and RACE_QUICK_LIMIT_GATE == 0,
         "RACE NOW adds two modes: "
         + ", ".join(f"{where[1]} is {mode}"
                     for where, mode in RACE_MODE_SEEN_QUICK)
         + f", and its limit gate reads {RACE_QUICK_LIMIT_GATE} -- section "
         f"5ae's quick race, seen from the other side")
    want(MULTIPLAYER_MODE_STAYS == RACE_MODE_FRONT_END,
         f"MULTIPLAYER is the candidate for the five high halves and one "
         f"core cannot reach it: the screen stops at "
         f"{MULTIPLAYER_STOPS_AT} with the mode still "
         f"{MULTIPLAYER_MODE_STAYS}")
    at, word, mode = RACE_MODE_HIGH_FORCED
    want(mode == dict(RACE_MODE_SEEN)[0] + 8
         and word & 0xFFFF == mode
         and RACE_MODE_HIGH_TAKEN_AT < 5,
         f"so the pair was forced instead: the drag's own halfword at "
         f"+{at:#05x} held at {mode} -- {dict(RACE_MODE_SEEN)[0]} plus "
         f"eight, written as the whole word {word:#010x} to spare the "
         f"packed byte beside it -- and the mode took it at frame "
         f"{RACE_MODE_HIGH_TAKEN_AT}")
    want(RACE_MODE_HIGH_DREW_NOTHING and not RACE_MODE_HIGH_IS_PLAYABLE
         and RACE_MODE_HIGH_DARK[1] - RACE_MODE_HIGH_DARK[0]
         < RACE_PHASE_DARK[1] - RACE_PHASE_DARK[0],
         "a race-shaped sequence ran -- "
         + " -> ".join(str(phase) for _, phase in RACE_MODE_HIGH_PHASES)
         + f", on a load of {RACE_MODE_HIGH_DARK[1] - RACE_MODE_HIGH_DARK[0]}"
         f" frames against the drag's "
         f"{RACE_PHASE_DARK[1] - RACE_PHASE_DARK[0]}, and with no "
         f"one-frame dip -- but the screen drew nothing coherent, so the "
         f"pairing is supported as code structure and not as a playable "
         f"mode")

    print("\n  two linked instances")
    want(LIBRETRO_HAS_NO_SERIAL and len(STANDALONE_STRINGS) == 3,
         f"the core this file drives has no serial support at all -- "
         f"{LIBRETRO_WRAPPER} mentions none of it -- while the standalone "
         f"build carries {', '.join(STANDALONE_STRINGS)}")
    want(LINKED_PROCESSES == 1 and LINKED_WINDOWS == 2
         and all("of 2" in title for title in LINKED_WINDOW_TITLES),
         f"so the link is IN ONE PROCESS: {LINKED_WINDOWS} windows, "
         f"{LINKED_PROCESSES} process, and the emulator titles them "
         + " and ".join(LINKED_WINDOW_TITLES))
    want(len(LINKED_SAVES) == 2 and LINKED_SAVES[0] != LINKED_SAVES[1],
         f"each player saves separately, {' and '.join(LINKED_SAVES)}, "
         f"beside the ROM COPY the script opens -- the cartridge is never "
         f"opened and gains no files")
    want(not LINKED_IS_FRAME_ACCURATE
         and "read32" in LINKED_SCRIPTING,
         f"a linked session can read memory per player through its own "
         f"scripting console ({len(LINKED_SCRIPTING)} calls plus sockets) "
         f"but the windows run free, so it is for observing states this "
         f"harness cannot enter, not for frame-indexed claims")

    print("\n  the game's own link, driven")
    want(len(LINKED_HANDSHAKE) == 3
         and "WAITING" in LINKED_HANDSHAKE[0]
         and "2 PLAYERS READY" in LINKED_HANDSHAKE[1],
         "both instances reached the game's multiplayer screen and it "
         "connected them: "
         + " then ".join(f"'{what}'" for what in LINKED_HANDSHAKE))
    want(len(LINKED_DISCIPLINES) == 2
         and set(LINKED_DISCIPLINES) < set(DISCIPLINE_MENU_ROWS)
         and len(LINKED_TRACKS) == 9,
         f"the link offers {len(LINKED_DISCIPLINES)} disciplines, "
         + " and ".join(LINKED_DISCIPLINES)
         + f", against the career's {DISCIPLINE_COUNTERS} rows, and "
         f"{len(LINKED_TRACKS)} tracks from {LINKED_TRACKS[0]} to "
         f"{LINKED_TRACKS[-1]}")
    want(LINKED_RACE_POSITIONS == ("POS 1/2", "POS 2/2"),
         "and a race ran on both windows at once, "
         + " against ".join(LINKED_RACE_POSITIONS))
    want(LINKED_MODE_SEEN == 0
         and LINKED_PHASE_SEEN == RACE_PHASE_AFTER_COUNTDOWN
         and LINKED_CONTEXT_4C_SEEN == LINKED_MODE_SEEN,
         f"read through the scripting console mid-race: mode "
         f"{LINKED_MODE_SEEN}, phase {LINKED_PHASE_SEEN}, context "
         f"+{RACE_MODE_CONTEXT_AT:#05x} {LINKED_CONTEXT_4C_SEEN} -- the "
         f"phase is the racing one, and the mode came from the same slot "
         f"as ever")
    want(not LINKED_MODE_IS_A_HIGH_ONE
         and LINKED_MODE_MATCHES_CUSTOM_RACE
         and LINKED_MODE_SEEN
         == dict(RACE_MODE_SEEN_QUICK)[("RACE NOW", "CUSTOM RACE")],
         f"which REFUSES the obvious reading of the pairs: a linked race "
         f"does not take its discipline plus eight, it takes "
         f"{LINKED_MODE_SEEN} -- the value a single-player CUSTOM RACE "
         f"takes. The high halves are still unobserved, and the link is "
         f"not where they live, at least not for this race type")

    print("\n  a drag over the link, both sides read")
    want(len(LINKED_DRAG_TRACKS) == 4
         and len(LINKED_TRACKS) == 9
         and LINKED_DRAG_OPTION == ("DIRECTION", "FORWARD"),
         f"the link's drag has {len(LINKED_DRAG_TRACKS)} strips of its "
         f"own -- " + ", ".join(LINKED_DRAG_TRACKS)
         + f" -- against the circuit's {len(LINKED_TRACKS)}, and one "
         f"option screen the circuit never shows: "
         + " / ".join(LINKED_DRAG_OPTION))
    host, guest = LINKED_DRAG_READ
    want(host[0] == guest[0] == dict(RACE_MODE_SEEN)[0]
         and host[1] == guest[1] == RACE_PHASE_AFTER_COUNTDOWN,
         f"read mid-race on BOTH sides: mode {host[0]} and phase "
         f"{host[1]} on each -- and {host[0]} is the career drag's own "
         f"value, so the link does not shift a discipline's mode")
    want(LINKED_DRAG_MODE_IS_THE_CAREERS
         and LINKED_MODE_SEEN != host[0],
         f"with the circuit's {LINKED_MODE_SEEN} beside it, both of the "
         f"link's disciplines agree: the pairing is dead for the link, "
         f"and what the link really changes is that its circuit behaves "
         f"like a quick race rather than the career's mode "
         f"{dict(RACE_MODE_SEEN)[2]} one, which is the mode that carries "
         f"the per-event time limit")
    want(LINKED_CONTEXT_SLOT_DISAGREES
         and host[2] == host[0] and guest[2] == 0,
         f"and one thing does NOT agree: +{RACE_MODE_CONTEXT_AT:#05x} "
         f"holds {host[2]} on the host and {guest[2]} on the other "
         f"player, so the guest's mode did not come from that slot")

    print("\n  the guest's writer, narrowed but not caught")
    want(RACE_MODE_WRITER_FIFTH_IS_A_COPY
         and sum(RACE_MODE_WRITER_KINDS.values()) == RACE_MODE_WRITES
         and RACE_MODE_WRITER_KINDS["context copy"] == 3,
         f"the fifth writer {RACE_MODE_WRITER_UNREAD:#08x} is a THIRD copy "
         f"of +{RACE_MODE_CONTEXT_AT:#05x}, and takes "
         f"{RACE_MODE_LAPS_GLOBAL:#010x} from the low nibble of "
         f"+{RACE_MODE_LAPS_FROM:#05x} beside it -- so all "
         f"{RACE_MODE_WRITES} writers are read and they are only "
         + ", ".join(f"{count} {kind}"
                     for kind, count in RACE_MODE_WRITER_KINDS.items()))
    want(not LINKED_GUEST_WRITER_FOUND
         and len(LINKED_GUEST_WRITER_CANDIDATES) == 2,
         f"which leaves the guest's mode -- its +{RACE_MODE_CONTEXT_AT:#05x}"
         f" held 0 while the global held "
         f"{LINKED_DRAG_READ[1][0]} -- with exactly two possible sources, "
         f"the record nibble at {LINKED_GUEST_WRITER_CANDIDATES[0]:#08x} or "
         f"{LINKED_GUEST_WRITER_CANDIDATES[1]}; this run settled neither")
    want(LINKED_WATCHPOINT_BREAKS_THE_LINK
         and not LINKED_WATCHPOINT_RECOVERS,
         "and it says why: a debugger watchpoint stops that instance, the "
         "other side times out to WAITING FOR PLAYERS, and the link does "
         "not recover -- backing out and re-entering left both waiting, "
         "and only restarting the emulator brought it back")
    want(LINKED_WORK_DIR_KEEPS_PROFILES and LINKED_ATTRACT_RECLAIMS_IDLE,
         "two things for the next attempt: pointing --Work at a folder "
         "that already holds the two saves skips the name entry and the "
         "car purchase on both sides, and the attract loop reclaims an "
         "idle window within seconds, which is what makes a two-window "
         "walk fragile")

    print("\n  the counter at +0x4E4, and phase 8 at last")
    counter = RACE_PHASE_EIGHT_COUNTER_SEEN
    want(RACE_PHASE_EIGHT_REACHED
         and counter[-1][1] == RACE_PHASE_EIGHT_CEILING
         and counter[-1][0] == RACE_PHASE_EIGHT_AT,
         f"the counter met its clamp {RACE_PHASE_EIGHT_CEILING:#07x} and "
         f"the phase became 8 on the SAME frame, "
         f"{RACE_PHASE_EIGHT_AT} -- "
         + ", ".join(f"{value} at {frame}" for frame, value in counter))
    want(all(b[1] > a[1] for a, b in zip(counter, counter[1:])),
         "and it only ever climbed, which is what found it: of "
         f"{RACE_PHASE_EIGHT_CANDIDATES} words in RAM that could be a "
         f"pointer, exactly {RACE_PHASE_EIGHT_GREW} had a field at "
         f"+{RACE_PHASE_EIGHT_COUNTER_AT:#05x} that had only risen")
    want(RACE_PHASE_EIGHT_SHOWS_FROM > RACE_PHASE_EIGHT_AT
         and RACE_PHASE_EIGHT_IS == "the engine blown",
         f"the screen agrees: nothing at 1800, a wrecked car under a red "
         f"cross from {RACE_PHASE_EIGHT_SHOWS_FROM}, and the clock stopped "
         f"at {RACE_PHASE_EIGHT_CLOCK_STOPS_AT} -- so 8 is "
         f"{RACE_PHASE_EIGHT_IS}, with the throttle held and the gears "
         f"never changed")
    want(RACE_PHASE_EIGHT_MISSED_BY < RACE_PHASE_EIGHT_AT
         and RACE_PHASE_EIGHT_HOLD_WAS_A_NO_OP,
         f"and nothing was forced to get it: the earlier runs stopped at "
         f"{RACE_PHASE_EIGHT_MISSED_BY} frames, about four hundred short "
         f"of the clamp, so that negative was a budget and not a property")

    print("\n  the race modes")
    covered = sorted(value for values in RACE_MODE_TESTS.values()
                     for value in values)
    want(covered == list(range(RACE_MODE_BOUND))
         and len(RACE_MODE_TESTS) == 9,
         f"{len(RACE_MODE_TESTS)} one-line predicates cover every mode "
         f"from 0 to {RACE_MODE_BOUND - 1} with no gap and no repeat, "
         f"{len([v for v in RACE_MODE_TESTS.values() if len(v) == 2])} of "
         f"them accepting two")
    want(RACE_MODE_WRITES == 5
         and RACE_MODE_ONLY_IMMEDIATE[1] == RACE_MODE_FRONT_END,
         f"the global has {RACE_MODE_POOLS} pool words, "
         f"{RACE_MODE_READS} readers and {RACE_MODE_WRITES} writers, of "
         f"which exactly one stores an immediate: "
         f"{RACE_MODE_ONLY_IMMEDIATE[1]} at "
         f"{RACE_MODE_ONLY_IMMEDIATE[0]:#08x}, which is what the front end "
         f"holds -- every race's mode comes from data instead")
    want(len(RACE_MODE_FROM_CONTEXT) == 2
         and RACE_MODE_CONTEXT_AT == LIST_DISCIPLINE_IN_RAM
         and RACE_MODE_SLOT_IS_SHARED,
         f"two writers copy the context's halfword at "
         f"+{RACE_MODE_CONTEXT_AT:#05x} straight in and one takes the high "
         f"nibble of a record's third byte; and that offset is the event "
         f"list's discipline slot, so it means the list's index while "
         f"browsing and the race's mode once the race is built")
    want(dict(RACE_MODE_SEEN) == {0: 2, 1: 3, 2: 5}
         and len(RACE_MODE_ROUTES_THAT_MISSED) == 2,
         "watched through three disciplines, the list's index and the "
         "mode were "
         + ", ".join(f"{a} -> {b}" for a, b in RACE_MODE_SEEN)
         + f"; {len(RACE_MODE_ROUTES_THAT_MISSED)} further routes reached "
         f"no race, so two disciplines are unmeasured")
    want(RACE_MODE_TESTS[RACE_PHASE_NINE_GATE] == (5,)
         and dict(RACE_MODE_SEEN)[2] == 5,
         "which settles section 5ak's oddity: the mode that gates the "
         "per-event time limit is the CIRCUIT's, so a drag can never time "
         "out and the drag column of the limit table is never applied")
    want(RACE_PHASE_EIGHT_HOLD_WAS_A_NO_OP
         and RACE_PHASE_EIGHT_IS_THE_DRAGS_MODE
         and dict(RACE_MODE_SEEN)[0] in RACE_MODE_TESTS[
             RACE_PHASE_EIGHT_GATE],
         f"and corrects it: a drag race already runs in mode "
         f"{dict(RACE_MODE_SEEN)[0]}, so holding that mode for "
         f"{RACE_PHASE_EIGHT_FORCED_FRAMES} frames tested nothing -- 8 is "
         f"the drag's own ending, and only its counter is untested")

    print("\n  the race state, corrected")
    want(len(RACE_STATE_FAILED) == 3
         and RACE_STATE_WON_SEEN not in RACE_STATE_FAILED,
         f"{RACE_STATE_FAILED} are the three states the win test refuses; a "
         f"won race settled at {RACE_STATE_WON_SEEN}")

    print("\n  the five-hundred-mile car")
    want(MILES_CAR_RECORD == 0 and MILES_CAR_OWNED != MILES_CAR_LOCKED[1],
         f"record {MILES_CAR_RECORD} of the ladder drew {MILES_CAR} and "
         f"{MILES_CAR_OWNED} with the miles planted, and "
         f"{MILES_CAR_LOCKED[0]} / {MILES_CAR_LOCKED[1]} without them")

    print("\n  how fragile the win is")
    want(WINNING_RUN["shift_at"] == dr.SHIFT_AT
         and WINNING_RUN["points"] != LOSING_POINTS,
         f"the winning run shifted at {WINNING_RUN['shift_at']} and took "
         f"{WINNING_RUN['frames']} frames with {WINNING_RUN['shifts']} "
         f"shifts; with the points at {LOSING_POINTS} the same inputs lost "
         f"at all {len(LOSING_THRESHOLDS)} thresholds tried")
    print("\n  all checks pass" if not bad else f"\n  {bad} failed")
    return bad


def lit_pixels(video) -> bool:
    """True when any visible pixel of the frame is not black.

    `video` is (data, width, height, pitch, format) as the libretro core
    handed it over. Rows are `pitch` bytes apart and only the first
    width * bytes-per-pixel of each are the picture; the rest is whatever
    was in the buffer, so it must not be looked at.
    """
    data, width, height, pitch, fmt = video
    wide = 4 if fmt == 1 else 2
    row = width * wide
    return any(any(data[y * pitch:y * pitch + row]) for y in range(height))


def held_global(hold: tuple, base: int | None = None) -> tuple:
    """Normalise a hold into (address, value, first, last).

    Three fields mean the phase global itself, which is what section 5ai
    held; four name any global, which is how the clock's own counter is
    pushed past a threshold without waiting for the clock. An address
    below the context's size is taken as an offset INTO the context and
    resolved against `base`, since the context moves and a gate byte has
    no fixed address.
    """
    if len(hold) == 3:
        return (RACE_PHASE_GLOBAL, *hold)
    if len(hold) != 4:
        raise ValueError("a hold is value:first:last "
                         "or address:value:first:last")
    address, value, first, last = hold
    if address < CONTEXT_BOUND:
        if base is None:
            raise ValueError("a context offset needs the context's base")
        address += base
    return (address, value, first, last)


IWRAM = (0x03000000, 0x8000)
EWRAM = (0x02000000, 0x40000)


def pointers(runtime, core) -> list[int]:
    """Every word in IWRAM that looks like a pointer into RAM.

    A structure the code only ever reaches through an argument has no
    address of its own to search for. What it does have is a pointer to it
    somewhere in the small RAM, so the search starts from every word that
    could be one.
    """
    found = set()
    for where, size in (IWRAM, EWRAM):
        block = runtime.try_read(core, where, size)
        if block is None:
            continue
        for at in range(0, len(block) - 3, 4):
            value = struct.unpack_from("<I", block, at)[0]
            if value % 4:
                continue
            for base, extent in (IWRAM, EWRAM):
                if base <= value < base + extent:
                    found.add(value)
                    break
    return sorted(found)


def field_of(runtime, core, bases: list[int], offset: int) -> dict:
    """Read one field of every candidate, skipping what cannot be read."""
    out = {}
    for base in bases:
        word = runtime.try_read(core, base + offset, 4)
        if word is not None:
            out[base] = struct.unpack("<I", word)[0]
    return out


def phase_trace(driver, runtime, core, frames: int,
                hold: list | tuple | None = None,
                shots: tuple = TRACE_SHOTS,
                watch: list | None = None,
                find: int | None = None,
                find_at: tuple = (200, 0),
                press: list | None = None,
                throttle_until: int | None = None) -> dict:
    """Read the race's phase once per frame from the moment it starts.

    The ordinary run samples every SHIFT_SAMPLE frames, so a phase that
    lasts less than a chunk cannot appear in it. This reads the global after
    every single frame instead, which turns "1 was never seen" into a
    bounded negative with a denominator.

    `hold` is (value, first, last): the value is written into the phase
    global before every frame of that window. That is what makes the
    countdown's guard testable -- it accepts 1 as well as 11, so holding 1
    across the window where the control showed 11 either leaves the digits
    alone or does not.
    """
    held = 1 << runtime.KEYS[dr.THROTTLE]
    # One hold or several: holding two globals at once is what isolates a
    # threshold from the other threshold that would fire first.
    base = struct.unpack("<I", core.read(dr.CONTEXT_POINTER, 4))[0]
    where = [held_global(one, base) for one in (hold or ())]
    # Any other global can be followed the same way, change by change: an
    # address of its own, or a small number meaning a context offset.
    watched = [(address if address >= CONTEXT_BOUND else address + base)
               for address in (watch or ())]
    beside: dict[int, list] = {address: [] for address in watched}
    series: list[tuple[int, int]] = []
    lit: list[tuple[int, bool]] = []
    kept: list[str] = []
    forced = 0
    early: dict = {}
    for frame in range(frames):
        for address, value, first, last in where:
            if first <= frame <= last:
                poke(core, address, value)
                forced += 1
        # The throttle IS the A button, so holding it for ever means no
        # menu ever sees a fresh press. Letting it go is what makes the
        # presses below real edges.
        keys = held if (throttle_until is None
                        or frame + 1 <= throttle_until) else 0
        for key, first, last in (press or ()):
            if first <= frame + 1 <= last:
                keys |= 1 << runtime.KEYS[key]
        runtime.run_frames(core, 1, keys)
        word = runtime.try_read(core, RACE_PHASE_GLOBAL, 4)
        here = None if word is None else struct.unpack("<I", word)[0]
        if here is not None and (not series or series[-1][1] != here):
            series.append((frame + 1, here))
        for address in watched:
            word = runtime.try_read(core, address, 4)
            if word is None:
                continue
            value = struct.unpack("<I", word)[0]
            if not beside[address] or beside[address][-1][1] != value:
                beside[address].append((frame + 1, value))
        # Whether the screen is lit at all, straight off the video buffer:
        # cheaper than a screenshot, and it needs no eye. A frame is dark
        # when every byte of it is zero, which is what a load looks like.
        # Only the VISIBLE pixels count: each row is `pitch` bytes wide and
        # the padding past `width` is not cleared, so testing the whole
        # buffer calls every frame lit.
        shown = bool(core.video) and lit_pixels(core.video)
        if not lit or lit[-1][1] != shown:
            lit.append((frame + 1, shown))
        if find is not None and frame + 1 == find_at[0]:
            candidates = pointers(runtime, core)
            early = field_of(runtime, core, candidates, find)
        if frame + 1 in shots:
            _, _, name = driver.frame(f"trace{frame + 1:04d}")
            kept.append(name)
    grew = []
    if find is not None and early:
        late = field_of(runtime, core, list(early), find)
        # A counter that only climbs: kept when it rose and stayed within
        # its clamp. Everything else in RAM is noise against that.
        grew = sorted(
            (base, early[base], late[base]) for base in late
            if late[base] > early[base] and late[base] <= 0xFFFFFF)
    return {"trace": True, "frames": frames, "series": series,
            "find": None if find is None else {
                "offset": find, "candidates": len(early),
                "grew": [[f"{base:#010x}", was, now]
                         for base, was, now in grew]},
            "lit": lit, "kept": kept, "forced": forced, "held": where,
            "beside": {f"{address:#010x}": changes
                       for address, changes in beside.items()},
            "values": sorted({value for _, value in series})}


def race(rom: Path, parts: int, cars: int, points: int, shots: Path | None,
         chunks: int, garage_only: bool, miles: int, event: int = 0,
         done: int | None = None, force_b: int | None = None,
         force_a: int | None = None, force_flags: int | None = None,
         route: tuple | None = None, trace: int | None = None,
         hold_phase: list | tuple | None = None,
         trace_shots: tuple = TRACE_SHOTS,
         watch_globals: list | None = None,
         find: int | None = None,
         press: list | None = None,
         throttle_until: int | None = None) -> dict:
    import nfs_runtime as rt
    import probe_car_atlas_map as garage

    image = profile(parts, cars, points, miles,
                    event if done is None else done, event > 0)
    core, _ = rt.open_core(rom, dr.ROM_SHA256)
    lib = core.lib
    lib.retro_get_memory_data.restype = ctypes.c_void_p
    lib.retro_get_memory_data.argtypes = [ctypes.c_uint]
    lib.retro_get_memory_size.restype = ctypes.c_size_t
    lib.retro_get_memory_size.argtypes = [ctypes.c_uint]
    rt.run_frames(core, 1)
    size = lib.retro_get_memory_size(0)
    pointer = lib.retro_get_memory_data(0)
    buffer = bytearray(b"\xff" * size)
    buffer[:sv.IMAGE_BYTES] = sv.file_order(image)
    ctypes.memmove(pointer, bytes(buffer), size)

    def read_save() -> bytes:
        return sv.file_order(bytes((ctypes.c_ubyte * size).from_address(
            pointer))[:sv.IMAGE_BYTES])

    garage.walk_script(core, None, "career")
    for key, idle, hold in garage.GARAGE_WALK:
        if key:
            rt.tap(core, key, hold=hold)
        rt.run_frames(core, idle)
    driver = dr.Driver(core, rt, shots)
    for _ in range(8):
        if driver.depth() <= 0:
            break
        driver.tap("B", "out")
    for _ in range(8):
        driver.tap("UP", "top")

    if garage_only:
        steps = walk(driver, rt, core, TO_THE_GARAGE, "garage")
        _, _, name = driver.frame("car")
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
        return {"garage": True, "miles": miles, "steps": steps, "shot": name}

    steps = walk(driver, rt, core, route or TO_THE_DRAG_LIST[:-1])
    watch = Watch(core, rt)
    picked = to_event(driver, watch, event)
    print(f"  at the event list: {watch.read()}, picked {picked}")
    driver.tap("A", "open_event")
    rt.run_frames(core, 170)
    _, _, name = driver.frame("event_info")
    print(f"  the event's own screen: {name}, depth {driver.depth()}")
    for number in range(START_THE_RACE):
        driver.tap("A", f"start{number}")
        rt.run_frames(core, 170)
    before_live = watch.read()
    before = read_save()

    if trace:
        # Not `hold`: the garage walk above binds that name to a key's hold
        # time, and a parameter of that name would be gone by here.
        # Not `watch`: that name is the Watch instance a few lines up, the
        # same trap `hold` sprang in section 5ai.
        out = phase_trace(driver, rt, core, trace, hold_phase, trace_shots,
                          watch_globals, find, press=press,
                          throttle_until=throttle_until)
        out["event"] = event
        out["picked"] = picked
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
        return out

    held = 1 << rt.KEYS[dr.THROTTLE]
    gear = 1 << rt.KEYS[dr.SHIFT]
    frames = shifts = last_racing = 0
    raced = False
    states = []
    phases = []
    forced = {"value": force_b, "writes": 0, "natural": None, "held": None,
              "value_a": force_a, "natural_a": None, "held_a": None,
              "value_flags": force_flags, "held_flags": None,
              "packed_race": None, "direction_byte": None,
              "limit_gate": None, "limit_selector": None}
    for _ in range(chunks):
        # The setup has written the record's +13 into the global by now and
        # 0x12D248 has not read it yet, so forcing it on every frame of the
        # load is what makes this one value, and nothing else, differ.
        if not raced:
            if force_b is not None:
                poke(core, OPPONENT_B_GLOBAL, force_b)
            if force_a is not None:
                poke(core, OPPONENT_A_GLOBAL, force_a)
            if force_flags is not None:
                poke(core, watch.base + RACE_FLAGS_IN_RAM, force_flags)
            forced["writes"] += force_b is not None or force_a is not None
        pixels, width, _ = driver.frame(f"race{frames:06d}")
        racing = driver.is_race(pixels, width)
        if racing and raced is False:
            forced["held"] = peek(core, OPPONENT_B_GLOBAL)
            forced["held_a"] = peek(core, OPPONENT_A_GLOBAL)
            forced["held_flags"] = peek(core, watch.base + RACE_FLAGS_IN_RAM)
            forced["packed_race"] = watch.byte(RACE_PACKED_IN_RAM)
            forced["limit_gate"] = watch.byte(RACE_LIMIT_GATE_IN_RAM)
            forced["limit_selector"] = watch.byte(
                RACE_LIMIT_SELECTOR_IN_RAM)
            forced["direction_byte"] = watch.byte(RACE_DIRECTION_IN_RAM)
        raced = raced or racing
        keys = held
        if racing and driver.gauge_fill(pixels, width) >= dr.SHIFT_AT:
            keys |= gear
            shifts += 1
        rt.run_frames(core, dr.SHIFT_SAMPLE, keys)
        frames += dr.SHIFT_SAMPLE
        state = watch.byte(RACE_STATE_IN_RAM)
        if state is not None:
            states.append(state)
        word = rt.try_read(core, RACE_PHASE_GLOBAL, 4)
        if word is not None:
            here = struct.unpack("<I", word)[0]
            if not phases or phases[-1][1] != here:
                phases.append((frames, here))
        if racing:
            last_racing = frames
        elif raced and frames - last_racing > 8 * dr.SHIFT_SAMPLE:
            break

    rt.run_frames(core, 200)
    driver.frame("results")
    shown = []
    for number in range(3):
        rt.run_frames(core, 240)
        _, _, name = driver.frame(f"message{number}")
        shown.append(name)
        driver.tap("A", f"past{number}")
    after_live = watch.read()
    packed = None
    for press in range(10):
        driver.tap("A" if press % 2 == 0 else "B", f"settle{press}")
        rt.run_frames(core, 150)
        here = sv.progress(read_save())
        if here != sv.progress(before):
            packed = {"press": press, "progress": here}
            break
    now = read_save()
    core.lib.retro_unload_game()
    core.lib.retro_deinit()
    return {"garage": False, "event": event, "picked": picked,
            "forced": forced,
            "steps": steps,
            "frames": frames,
            "shifts": shifts, "raced": raced, "states": states[-12:],
            "phases": phases,
            "before": before_live, "after": after_live, "packed": packed,
            "messages": shown,
            "progress": [sv.progress(before), sv.progress(now)],
            "written": [i for i in range(sv.IMAGE_BYTES)
                        if now[i] != before[i]],
            "values": {i: [before[i], now[i]]
                       for i in range(sv.IMAGE_BYTES) if now[i] != before[i]},
            "checksum": sv.verify(now)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rom", type=Path)
    ap.add_argument("--parts", type=int, default=10,
                    help="the first career counter to plant")
    ap.add_argument("--cars", type=int, default=8,
                    help="the second one")
    ap.add_argument("--points", type=int, default=1023,
                    help="the points to plant; 1023 is what won")
    ap.add_argument("--miles", type=int, default=sv.OWNS_A_CAR_MILES)
    ap.add_argument("--chunks", type=int, default=400)
    ap.add_argument("--event", type=int, default=0,
                    help="how far down the DRAG list to go")
    ap.add_argument("--route",
                    help="how many DOWN presses before each A on the way to "
                         "an event list; the default reaches DRAG, and "
                         "1,0,0,0 reaches CIRCUIT LEVEL 1")
    ap.add_argument("--force-flags", type=int, dest="force_flags",
                    help="hold the race-flag word at this value")
    ap.add_argument("--force-a", type=int, dest="force_a",
                    help="hold the other race global at this value, the one "
                         "the record's +12 feeds plus sixteen")
    ap.add_argument("--force-b", type=int, dest="force_b",
                    help="hold the opponent global at this value through the "
                         "load, so the race differs in it and nothing else")
    ap.add_argument("--done", type=int,
                    help="plant the discipline's own counter; defaults to "
                         "--event, which is what the reward guard wants")
    ap.add_argument("--garage", action="store_true",
                    help="open the career's GARAGE instead of racing")
    ap.add_argument("--trace", type=int, nargs="?", const=TRACE_FRAMES,
                    help="instead of racing, read the phase once per frame "
                         "for this many frames from the race's start")
    ap.add_argument("--hold", action="append",
                    help="value:first:last -- write that value into the "
                         "phase global before every frame of that window, "
                         "which is how the countdown's guard is tested; "
                         "address:value:first:last holds any global, which "
                         "is how a threshold is reached without waiting")
    ap.add_argument("--watch", action="append",
                    help="follow another global through the trace, change "
                         "by change; an address below the context's size "
                         "is an offset into it")
    ap.add_argument("--press", action="append",
                    help="KEY:first:last -- hold that key over those frames "
                         "of the trace, which is how a race is left for a "
                         "screen without stopping the per-frame reading")
    ap.add_argument("--throttle-until", dest="throttle_until", type=int,
                    help="let the throttle go after this frame; it is the A button, so a menu sees no fresh press while it is held")
    ap.add_argument("--find", type=lambda n: int(n, 0),
                    help="look for a structure by behaviour: every word in "
                         "IWRAM that could be a pointer is read at this "
                         "offset early and late, and those whose field "
                         "only climbed are reported")
    ap.add_argument("--trace-shots", dest="trace_shots",
                    help="which frames of the trace to keep a picture of; "
                         "the default keeps the countdown's digits")
    ap.add_argument("--shots", type=Path)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    if args.check or args.rom is None:
        return check()
    report = race(args.rom, args.parts, args.cars, args.points, args.shots,
                  args.chunks, args.garage, args.miles, args.event,
                  args.done, args.force_b, args.force_a,
                  args.force_flags,
                  tuple(int(n, 0) for n in args.route.split(","))
                  if args.route else None,
                  args.trace,
                  [tuple(int(n, 0) for n in one.split(":"))
                   for one in args.hold] if args.hold else None,
                  tuple(int(n, 0) for n in args.trace_shots.split(","))
                  if args.trace_shots else TRACE_SHOTS,
                  [int(one, 0) for one in args.watch] if args.watch else None,
                  args.find,
                  [(one.split(":")[0].upper(), int(one.split(":")[1], 0),
                    int(one.split(":")[2], 0)) for one in args.press]
                  if args.press else None,
                  args.throttle_until)
    print(json.dumps(report, indent=2))
    if args.json:
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
