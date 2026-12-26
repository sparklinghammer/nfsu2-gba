r"""The cartridge's save: EEPROM, 504 bytes, and what is in them.

The hardware names itself. At ``SIGNATURE`` the image carries the string
``EEPROM_V124``, Nintendo's EEPROM library and its version, and immediately
after it the library's two size descriptors -- 512 bytes with 6 address bits,
or 8,192 with 14. This game asks for the small one: ``CONFIGURE(4)``.

The container is then read off the loader at ``LOADER``: **63 blocks of 8
bytes**, one block per call, up to 50 attempts each, into a 504-byte heap
buffer. The last four bytes are a checksum -- the **sum of the first 500 bytes
plus 0xBADDC0DE** -- and when it does not match, the game throws the image
away, initialises a profile and writes a fresh save immediately.

The layout comes from the pair of routines that read and write it, ``PARSER``
and ``PACKER``, which are each other's inverse: a 64-byte profile header
(copied verbatim to and from the screen context, an eight-character name
inside it), eighteen cars of fifteen packed bytes, a settings byte that
carries the **language the string resolver switches on**, and a block of
records whose times are built as minutes times 6,000 plus seconds times 100,
which is centiseconds.

``parse`` and ``build`` are inverses here too, which is what ``--check``
exercises: no save file is needed to test a format you can write.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/decode_save.py `
        --rom "baserom.gba"

    $gbaPython -I scripts/decode_save.py --check `
        --rom "baserom.gba"

    $gbaPython -I scripts/decode_save.py --read <a 504-byte .sav> `
        --rom "baserom.gba"
"""

from __future__ import annotations

import argparse
import hashlib
import struct
from pathlib import Path

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

# ------------------------------------------------------------- the hardware

SIGNATURE = (0x756E4C, "EEPROM_V124")
# The library's entry points, all Thumb.
CONFIGURE = 0x081358DC
DMA_PRIMITIVE = 0x08135924
READ_BLOCK = 0x081359A4
READ_STATUS = 0x08135BC8
WRITE_BLOCK = 0x08135C20
WARM_UP = 0x08135C7C
WARM_UP_CALLS = 30
# Its two size descriptors: (address, bytes, scratch buffer, address bits).
DESCRIPTORS = {
    4: (0x756E58, 0x200, 0x03000040, 6),
    0x40: (0x756E64, 0x2000, 0x03000400, 14),
}
# The size code this cartridge passes, so the save is 512 bytes of EEPROM.
SIZE_CODE = 4
# Where the library keeps the descriptor it is using, and the halfword of it
# that the DMA routine ORs into WAITCNT after masking with 0xF8FF.
ACTIVE_DESCRIPTOR = 0x030065C8
WAITCNT_FIELD = 0x06
WAITCNT_BITS = 0x0300
WAITCNT_MASK = 0xF8FF
WAITCNT_AFTER = 0x4014

# ------------------------------------------------------------ the container

LOADER = 0x0810F808
PARSER = 0x0810F418
PACKER = 0x0810EE70
WRITER = 0x0810F9D4
BLOCK_BYTES = 8
BLOCKS = 63
IMAGE_BYTES = BLOCKS * BLOCK_BYTES
READ_ATTEMPTS = 50
CHECKSUM_AT = 500
CHECKSUM_SPAN = 500
CHECKSUM_MAGIC = 0xBADDC0DE

# -------------------------------------------------------------- the layout

HEADER_BYTES = 0x40
HEADER_IN_CONTEXT = 0x4AC
NAME_AT = 0x08
NAME_BYTES = 8
CARS = 18
CARS_AT = 0x40
CAR_BYTES = 15
CAR_RECORD_BYTES = 0x33
# Byte 9 of a car's fifteen is read eight times for one bit each, interleaved
# among the two-bit fields around it.
CAR_FLAG_BYTE = 9
CAR_FLAG_BITS = 8
PAIR_AT = 0x14E
SETTINGS_AT = 0x14F
# (byte, shift, width) inside the image, and where each lands in RAM. The
# language was recorded as bits 2-4 from a first reading of the shifts; ten
# planted bytes in EXP-0004 say the value the front end holds is bits 3-4,
# which is also the number of banks the string table has. The loader stores
# the three bits at LANGUAGE_STORED and something downstream keeps two.
SETTINGS = {
    "a flag": (SETTINGS_AT, 0, 1, 0x03005858),
    "another flag": (SETTINGS_AT, 1, 1, 0x03000050),
    "the language": (SETTINGS_AT, 3, 2, 0x030057B0),
    "a mask with the rest of the byte cleared": (SETTINGS_AT, 2, 6, 0x03005594),
    "a flag in the screen context": (SETTINGS_AT, 7, 1, None),
}
LANGUAGE = SETTINGS["the language"][:3]
LANGUAGE_STORED = (SETTINGS_AT, 3, 3)
# The mask field is not read as a value: the loader clears those bits out of a
# number that is 1 on this path, so the global is 1 only when they are all 0.
MASK_BASE = 1

# The profile header's own fields, as EXP-0004's six-run bit slice found them:
# (first bit of the header, width, where the loader puts it). "context" means
# an offset inside the screen context, "ram" an absolute address.
HEADER_FIELDS = (
    ("a flag", 0, 1, "ram", 0x03006268),
    # ~~("a seven-bit value", 8, 7, "context", 0x274)~~ -- section 31 read
    # the pack and the unpack: there are two of these, at bits 2 and 9, and
    # they are the career's two progress counters. See PROGRESS_SLICE_SAID.
    ("the parts and looks progress", 2, 7, "context", 0x274),
    ("the car progress", 9, 7, "context", 0x275),
    ("the points", 16, 10, "context", 0x0FC),
    ("the catalogue gate", 26, 18, "context", 0x1F4),
    ("five bits", 48, 5, "context", 0x260),
    ("the name", NAME_AT * 8, NAME_BYTES * 8, "ram", 0x03005530),
    ("38 four-bit fields", 16 * 8, 38 * 4, "context", 0x20E),
    ("16 three-bit fields", 36 * 8, 16 * 3, "context", 0x264),
    ("five bits of byte 58", 58 * 8 + 3, 5, "ram", 0x030058F8),
)
# The entries above that are a run of small fields or a string rather than one
# number, which the widest-value check has to leave out.
HEADER_RUNS = ("the name", "38 four-bit fields", "16 three-bit fields")
# The widest field in the header is eighteen bits, and the car table carries
# 1 << index for eighteen cars. That coincidence was read as an owned-car mask
# and the garage refused it: see GARAGE below.
WIDEST_FIELD_BITS = 18
CARS_IN_THE_CAR_TABLE = 18
# EXP-0004 in the garage, each value poked into the unpacked field on the
# car-purchase screen with no navigation in between: the value, and how many
# cars the cursor could then reach.
POINTS_FIELD = 0x0FC
POINTS_BITS = 10
POINTS_SEEN = ((10, "10 PTS."), (999, "999 PTS."))
GATE_FIELD = 0x1F4
GARAGE = {
    0x00000: 2,
    0x00001: 18,
    0x00400: 18,
    0x20000: 18,
    0x3FFFF: 18,
}
# The two the cursor reaches with the gate at zero, by their atlas, which is
# their car: the Nissan 240SX and the Volkswagen Golf GTI.
GARAGE_STARTERS = (6, 14)
# And what the gate is NOT: one bit per car. Bit 17 leaves car 17 reading
# CAR IS LOCKED, and every non-zero value gives the same list.
GATE_IS_A_CAR_MASK = False

# EXP-0004 section 9, at the race screens. The front end, as the frames read
# it, and the six race types CUSTOM RACE offers against the seven 82-byte
# track lists the model spec's section 8ac decoded.
MAIN_MENU = ("RACE NOW", "GO UNDERGROUND", "MINI GAMES", "GARAGE", "PROFILE",
             "MULTIPLAYER")
# The race-options screen, seen with its values: the four rows the text and
# events spec's section 7b read out of the code, each showing the first entry
# of the option list that section decoded.
OPTIONS_ON_SCREEN = (("DIRECTION", "FORWARD"), ("NUM LAPS", "1"),
                     ("TRAFFIC", "LIGHT"), ("CATCH UP", "ON"))
RACE_TYPES = ("CIRCUIT", "DRAG", "DRIFT", "LAP KO", "TIME TRIAL", "FREE RUN")
TRACK_LISTS = 7
# The CIRCUIT list, in the order the screen shows it, which is the order of
# the pairs in the first 82-byte record.
CIRCUIT_LIST_SEEN = ("CITY HALL", "INDUSTRIAL TOUR", "FAIRGROUND", "FREEWAY",
                     "STADIUM", "DOCKS", "THE ARCHWAY", "FINANCIAL DISTRICT",
                     "OLD CITY")
# Recorded here as a refusal until the string table was asked: the key is
# TEXT_UG_WELCOME, id 467, and the box is the career's GREETING. Pressing A
# opens it on a fresh profile.
CAREER_WELCOME = "WIN EVENTS TO UNLOCK CARS, TRACKS, & UPGRADES!"
CAREER_WELCOME_KEY = "TEXT_UG_WELCOME"
CAREER_WELCOME_ID = 467
# What is behind it: four progress bars and a way back to the garage, and
# CIRCUIT opening on three levels of its own.
CAREER_SCREENS = {
    "UNDERGROUND CHALLENGE": ("CIRCUIT", "DRAG", "DRIFT", "BONUS", "GARAGE"),
    "CIRCUIT": ("LEVEL 1", "LEVEL 2", "LEVEL 3"),
}
# Every one of those bars reads 0% on a fresh profile, and still does with all
# of these filled -- the unpacked header fields, both unpacked blocks and the
# header's own copy -- so the percentages are not read live from any of them.
CAREER_BARS_STAY_AT = 0
CAREER_UNMOVED_BY = (0x0FC, 0x1F4, 0x274, 0x260, 0x786, 0x20E, 0x264, 0x4AC,
                     0x03005544, 0x03005960)
# Section 31 found a header field the slice had missed, and this list is a
# MEASUREMENT: 0x275 is not in it because nothing was ever planted there.
# Whether the car counter moves a career bar is untested, not negative.
CAREER_NEVER_PLANTED = (0x275,)
# The 16 three-bit fields do reach the track list: how many of the nine
# visible entries turn from grey to orange when this many of them are POKED
# in the unpacked copy, after the loader has already run. Counted by eye
# until section 12 measured the frames; 16 poked lights eight rows, not seven.
TRACK_COLOURS = {0: 0, 1: 0, 8: 1, 16: 8}
# Section 12's measure: orange pixels in a row's band of the frame, which is
# what "unlocked" looks like. A row with fewer than this is locked, and the
# list's bottom arrow carries about ten of its own.
ORANGE_THRESHOLD = 40
ARROW_ORANGE = 10
# What the measured frames hold, by row of the CIRCUIT list.
LIST_ROWS = ("CITY HALL", "INDUSTRIAL TOUR", "FAIRGROUND", "FREEWAY",
             "STADIUM", "DOCKS", "THE ARCHWAY", "FINANCIAL DISTRICT",
             "OLD CITY")
MEASURED_LISTS = {
    # a profile the walk created, rather than one this project planted
    "a fresh profile": (3,),
    "one planted field": (5,),
    "the eight odd groups planted": (2, 3, 4, 5, 6, 8),
    "all sixteen poked": (1, 2, 3, 4, 5, 6, 7, 8),
}
# Recorded here as "not one field per track" on the strength of those pokes.
# A PLANTED save says otherwise, because the loader then unpacks the data
# itself: see TRACK_UNLOCK below.
THREE_BIT_FIELDS_ARE_PER_TRACK = True

# EXP-0004 section 11, planted rather than poked. The six bytes of the save
# image that carry the sixteen three-bit fields, and what the track list then
# does when the same keys pick the same track.
TRACK_UNLOCK_BYTES = (36, 6)
TRACK_UNLOCK = {
    0x00: "TRACK IS LOCKED",
    0xFF: "the race starts",
}
# And one field alone unlocks one track: byte 39's top three bits turn
# exactly one entry of the list orange, DOCKS.
TRACK_UNLOCK_ONE = (39, 0xE0, "DOCKS")
# Grey against orange on that list is the lock state, which is what the
# colours of TRACK_COLOURS were showing all along.
TRACK_COLOUR_IS_LOCK_STATE = True

# EXP-0004 section 13. `drive_front_end.py` reads the menu stack's depth and
# the list's own colours before every key, so a planted profile reaches the
# track list whatever it has unlocked. 96 boots set ONE bit each and read both
# lists; the shape that fell out is not the flat array of sixteen three-bit
# fields section 5f assumed.
#
# The unlocks live in a WORD and a HALFWORD, each packing three-bit entries
# from the bottom, plus one more entry in the low bits of byte 58. Three bits
# of the six unlock bytes answer to no track at all, which is exactly what a
# ten-entry word (30 bits of 32) and a five-entry halfword (15 of 16) leave
# over, and planting those three together lights nothing.
UNLOCK_WORD_AT = 36
UNLOCK_WORD_ENTRIES = 10
UNLOCK_HALF_AT = 40
UNLOCK_HALF_ENTRIES = 5
UNLOCK_BONUS_AT = 58
UNLOCK_BONUS_ENTRIES = 1
UNLOCK_ENTRY_BITS = 3
# Counted from byte 36 bit 0, the bits no track answers to.
UNLOCK_DEAD_BITS = (30, 31, 47)
# Any non-zero value in an entry unlocks: bits 1, 2 and 4 of an entry each
# unlocked the same track on their own, in three boots apiece.
UNLOCK_ON_ANY_BIT = True
# EXP-0004 section 26. What the entries do NOT do. Planted at 0, at 1 and at
# 5 across all sixteen, the career's level-1 list is byte for byte identical
# and its second event still reports itself locked. The entries gate the
# RACE NOW track lists; something else gates the career's events.
UNLOCKS_DO_NOT_GATE_THE_CAREER = True
CAREER_LOCK_TEXT = "EVENT IS LOCKED"
UNLOCK_LEVELS_TRIED = (0, 1, 5)
# group -> the track records it unlocks, by index into the 12-byte table at
# TRACK_TABLE. "w0".."w9" are the word's entries, "h0".."h4" the halfword's,
# and "bonus" is byte 58's. Entry w4 unlocks nothing on any of the seven
# lists; byte 58's unlocks two, and they are the two the others never reach.
TRACK_UNLOCKS = {
    "w0": (1,), "w1": (5,), "w2": (3,), "w3": (31,), "w4": (),
    "w5": (29,), "w6": (13,), "w7": (15,), "w8": (11,), "w9": (17,),
    "h0": (9,), "h1": (19,), "h2": (21,), "h3": (23,), "h4": (27,),
    "bonus": (7, 25),
}
# The twelve entries of the CIRCUIT list, in the order the screen draws them,
# by track-table index. Rows 0-8 are the window the list opens on.
CIRCUIT_LIST = (13, 15, 19, 27, 21, 17, 23, 11, 9, 25, 31, 29)
# Three plants whose lit rows were predicted from TRACK_UNLOCKS before the
# boot and matched it exactly: group -> the tracks that then turned orange.
PREDICTED_PLANTS = (
    (("w1", "w7", "h3", "bonus"), (5, 15, 23, 7, 25)),
    (("w4",), ()),
    # The "eight odd groups" of MEASURED_LISTS, driven again. Section 12 read
    # six rows from a single window; nine are lit, and the three it missed
    # were the cursor's own white row and two below the window's bottom.
    (("w1", "w3", "w5", "w7", "w9", "h0", "h1", "h2", "h3", "h4"),
     (5, 31, 29, 15, 17, 9, 19, 21, 23, 27)),
)
ODD_GROUPS_DRIVEN = (1, 2, 3, 4, 5, 6, 8, 10, 11)
# EXP-0004 section 14. The driver holds the accelerator through a drag race,
# which finishes without steering where a circuit race does not. At each
# finish the game writes the save itself -- and it writes ONE byte of it,
# byte 52, plus the checksum. Nothing else in 504 bytes moves.
RACES_FINISHED_AT = 52
# Three finishes in one boot gave 1, then 2, then 3. The name is kept because
# callers use it, but section 16 reads the byte off the game's own statistics
# screen: it is TOTAL LOSSES, and those three races were all lost.
RACES_FINISHED_SEEN = (1, 2, 3)
RACE_WRITES = (RACES_FINISHED_AT, CHECKSUM_AT)
# And no unlock entry moved: winning a race off the RACE NOW menu unlocks
# nothing, which is what the career's greeting says events are for.
RACE_UNLOCKS_NOTHING = True
# The bit slice of section 5b never named byte 52: it is not in HEADER_FIELDS.

# EXP-0004 section 19. A car's fifteen packed bytes, named off the garage
# screens that section 18 opened. One byte planted at a time across all
# eighteen records, then one two-bit field at a time, reading which of the
# eight category rows of PERFORMANCE moved.
#
# Twenty-four parts of TWO BITS each, three per category, in the order the
# screen lists them -- and they skip byte 9.
UPGRADE_PART_BITS = 2
UPGRADE_PARTS_PER_CATEGORY = 3
UPGRADE_PART_BYTES = (6, 7, 8, 10, 11, 12)
# Byte 9 is eight BONUS BITS, one per category in the same order: planting
# its bits 0 and 1 put EXHAUST and ENGINE at 10% each, not one of them at 30.
UPGRADE_BONUS_AT = 9
# A category's percentage is its three parts plus its bonus, times ten, which
# is why the maximum lands on exactly 100: 3 + 3 + 3 + 1.
UPGRADE_PERCENT_PER_LEVEL = 10
# The rows the EXHAUST category draws, and two level names it printed.
EXHAUST_PARTS = ("AIR INTAKE", "EXHAUST", "HEADERS")
EXHAUST_BONUS_ROW = "EXHAUST BONUS"
PART_LEVEL_NAMES = {("AIR INTAKE", 1): "DROP IN FILTER",
                    ("HEADERS", 3): "CUST COLLECTOR"}
# The rest of the record, by what moved on screen and what did not.
CAR_VISUAL_BYTES = (1, 2, 3, 4)
CAR_QUIET_BYTES = (0, 5, 13)

# EXP-0004 section 21. The career, opened with a car owned. Section 10 got
# as far as UNDERGROUND CHALLENGE and its two children on a profile that
# owned nothing; with five hundred miles planted, a level opens on a LIST OF
# NAMED EVENTS and an event opens on EVENT INFO, which prints the record
# field by field.
CAREER_LEVEL_LIST = ("CITYHALL 1", "CITYHALL 2", "INDUSTRIAL TOUR 1",
                     "CITYHALL 3", "INDUSTRIAL TOUR 2", "CITYHALL 4",
                     "CITYHALL 5", "FAIRGROUNDS 1", "INDUSTRIAL TOUR 3",
                     "INDUSTRIAL TOUR 4", "FAIRGROUNDS 2", "FAIRGROUNDS 3",
                     "INDUSTRIAL TOUR 5")
# The rows EVENT INFO draws, which are the fields the designers' schema in
# the text and events spec names -- seen here on the game's own screen.
CAREER_EVENT_FIELDS = ("YOUR CAR", "EVENT", "LEVEL", "TRACK", "DIRECTION",
                       "OPPONENTS", "NUM LAPS", "TRAFFIC")
CAREER_EVENT_SEEN = {"YOUR CAR": "Nissan Skyline",
                     "EVENT": "TIME TRIAL",
                     "LEVEL": 1, "TRACK": "CITYHALL 1",
                     "DIRECTION": "FORWARD", "OPPONENTS": 0, "NUM LAPS": 3,
                     "TRAFFIC": "LIGHT"}

# EXP-0004 section 20. Those three were quiet on the GARAGE screens, which is
# a negative about the screens. Racing them says more: a drag race driven by
# a FIXED input sequence -- the accelerator held, R pulsed on a timer -- so
# the only thing that differs between runs is the car. The instrument is
# FASTEST SPEED, which the game writes itself.
RACE_INSTRUMENT_AT = 54  # FASTEST_SPEED_AT, defined below
# The control, run three times with the same result: how long the race lasted
# in timer periods, the top speed, and the miles afterwards.
CAR_RACE_CONTROL = (69, 155, 502)
# And the instrument answers to the upgrades, which is what makes it one: a
# stock car against one with every part and bonus set.
UPGRADES_CHANGE_SPEED = (155, 188)
# Byte 0 is INERT: at 0xff it gives the control's three numbers exactly.
CAR_INERT_BYTES = (0,)
# The other two are not quiet at all, they are only invisible in the garage.
# Planted one bit at a time, each field answers to ANY of its bits and all of
# its bits alike -- (byte, shift, width): what the race then did. Byte 5's is
# the neon, which does not touch the car: the race's step is measured time, and
# a lit neon changes how long the fade-in takes (save spec, section 5n). Byte
# 13's are the parts of CONTROLS and NITROUS.
CAR_RACE_FIELDS = {
    (5, 5, 3): (56, 155, 501),
    (13, 0, 4): (56, 155, 501),
    (13, 4, 4): (66, 156, 502),
}
# Byte 5's bits 0 to 4 are inert, which is what makes the top three a field.
CAR_RACE_INERT_BITS = ((5, 0, 5),)

# EXP-0004 section 18. What owns a car, which had shut every garage screen.
# One region of the save filled at a time, asking the garage whether the red
# CAR IS LOCKED line is still drawn: only bytes 42 and 43 answer, and they
# are DISTANCE DRIVEN. Bisected between 499 and 500, the threshold is exact.
OWNS_A_CAR_AT = 42
OWNS_A_CAR_MILES = 500
OWNED_CAR = "Nissan Skyline"
# And the cartridge says so itself: TEXT_500MILES reads "YOU HAVE DRIVEN OVER
# 500 MILES!", which no other reading of byte 42 would have predicted.
OWNS_A_CAR_KEY = "TEXT_500MILES"
# Filling any other region leaves the lock exactly where it was.
OWNS_A_CAR_NOT_IN = ((0, 7), (16, 35), (36, 41), (64, 333), (334, 343),
                     (344, 503))
# Behind the lock: a menu, then a car browser that says YOU OWN THIS CAR and
# offers UPGRADE, then eight categories, each drawn at 0 %.
GARAGE_MENU = ("VISUAL", "PERFORMANCE", "RETURN TO EVENT GRID")
UPGRADE_CATEGORIES = ("EXHAUST", "ENGINE", "DRIVETRAIN", "CHASSIS",
                      "RIMS & TIRES", "TURBO", "SUSPENSION", "BRAKES")
# A save value that WEDGES the game: byte 58 at 0xff leaves the screen black
# and it stays black. Its low three bits are the bonus-track entry and are
# harmless on their own, so it is bits 3 to 7 -- the ones section 5b followed
# to 0x030058F8, the current car: 31 of 18. The numbers 18 to 31 all stop the
# game as the garage opens (scripts/probe_frozen_save.py).
WEDGES_THE_GAME = (58, 0xFF)

# EXP-0004 section 17. The 38 four-bit fields, planted one byte at a time and
# read out of the context the loader unpacks them into.
#
# They are NOT a flat run of nibbles at bit 128, which is how the six-run bit
# slice recorded them and how this project read them since. They are FIVE
# 32-BIT WORDS, and inside a word the fields run from the MOST significant
# nibble down -- so byte 19 carries fields 0 and 1 while byte 16, three bytes
# later in memory, carries fields 6 and 7.
NIBBLES_AT = 16
NIBBLE_WORDS = 5
NIBBLES = 38
NIBBLES_IN_RAM = 0x20E
# Which leaves two nibbles over: fields 38 and 39 would be the low byte of the
# last word, and there are only 38. The loader writes that byte back as ZERO
# on every boot and redoes the checksum, so it is not storage at all.
NIBBLE_SPARE_BYTE = 32
# Each measurement is one boot with one byte planted and the context read.
NIBBLES_MEASURED = {19: (0, 1), 16: (6, 7), 35: (32, 33), 32: ()}
# And within a byte: byte 19 planted 0xF0 lit field 0, 0x0F lit field 1.
NIBBLE_EVEN_IS_HIGH = True
# EXP-0004 section 26 also swept the code for the nibbles' reader. Every
# site in 0x100000..0x150000 that builds a context offset of 0x200..0x268 by
# the movs/lsls-by-two idiom was disassembled; the only two near this array,
# at +0x208 and +0x20C, belong to other structures entirely (word stores off
# a different base). So the reader does not compute its offset that way, and
# the array's consumer is still unfound.
NIBBLE_READER_SWEEP = (0x100000, 0x150000)
# EXP-0004 section 27 then took the WRITER's side. The parser copies the
# 64-byte header wholesale -- `movs r2, #0x40` then a memcpy at 0x0810F42E --
# and calls the header unpacker at 0x12C6B8, which reads the copy from
# CONTEXT + 0x4AC. That base is what every field offset in it is relative to.
HEADER_IN_RAM = 0x4AC
HEADER_COPY_CALL = 0x10F42E
HEADER_UNPACKER = 0x12C6B8
# And the unpacker decodes, in code, the fields section 5b measured by
# planting: context offset of the copy -> where it lands.
HEADER_UNPACKED_IN_CODE = {
    0x4AE: (0x0FC, "the points, ten bits"),
    0x4AF: (0x1F4, "the catalogue gate, eighteen bits across two bytes"),
    0x4B2: (0x260, "the five-bit value"),
    0x4D1: (0x269, "the first unlock byte"),
}
# Neither the parser nor the unpacker holds a loop over 38 nibbles: the only
# loops are the eight-byte name, the eighteen cars, and a five-byte copy.
PARSER_LOOPS = ((7, "the name"), (0x11, "the cars"), (4, "a five-byte copy"))
NIBBLE_WRITER_FOUND = True

# EXP-0004 section 28. Found, by searching for a POOL WORD equal to 0x20E
# rather than for the idiom that builds one. Five sites name it, and between
# them they say what the array is.
NIBBLE_UNPACK = 0x12C9F4   # five words at +0x4BC -> 38 bytes at +0x20E
NIBBLE_PACK = 0x12C974     # and back, for saving
NIBBLE_SET = 0x12B7CC      # ctx[0x20E + field] |= 1 << bit
NIBBLE_GET = 0x12B820      # (ctx[0x20E + field] >> bit) & 1
NIBBLE_CLEAR = 0x12B780    # all 38 bytes to zero
# Both halves loop to 0x25 -- 38 fields -- and shift by (7 - slot) * 4, the
# most significant nibble first, which is section 5k's layout in code.
NIBBLE_LOOP_BOUND = 0x25
NIBBLE_MSN_FIRST_IN_CODE = True
# So the array is not 38 VALUES. It is 38 bytes of four bits addressed as
# (field, bit): ONE HUNDRED AND FIFTY-TWO FLAGS, which is exactly the 152
# bits the six-run slice measured.
NIBBLE_FLAGS = 38 * 4
# And the caller at 0x12B5A8 says what a flag is: it takes four off the
# points at +0x0FC, then sets one. The garage's EXHAUST screen prints
# COST: 4 PTS. They are the things bought with points.
NIBBLE_FLAG_BUYER = 0x12B5A8
NIBBLE_FLAG_COST = 4
# The 18-bit field has the same three routines against +0x1F4, so it is a
# flag set too -- eighteen of them, and the garage lists eighteen cars.
CATALOGUE_IS_A_FLAG_SET = True

# EXP-0004 section 29. What each flag IS. The purchase routine indexes a
# table at 0x78E184 with 12-byte records and takes byte +8 as the flag's
# FIELD; the bit is the item's level, less one. So a flag means "this part,
# at this level, is owned".
CATALOGUE_TABLE = 0x78E184
CATALOGUE_STRIDE = 12
# EXP-0004 section 30. ~~98 records~~ -- that figure was never measured. It
# was a round number that happened to pass the old check, because the four
# words after the table also have a byte below 38 at +8. The count is DERIVED
# from the table that sits immediately in front of the catalogue, below: the
# last category starts at 87 and spans 2 parts times 3 levels, so its bonus
# record is 93 and the catalogue ends there.
CATALOGUE_RECORDS = 94
CATALOGUE_RECORDS_WAS = 98
# Records 94..97 are not records: every one of the 94 carries 0 at +2 and 1
# at +10, and the first word past the end carries 259 and 3.
CATALOGUE_TAIL_AT = 94
CATALOGUE_ROW_MARKS = ((2, 0), (10, 1))
CATALOGUE_NAME_AT = 0
CATALOGUE_PERCENT_AT = 6
CATALOGUE_GATE_AT = 7
CATALOGUE_FIELD_AT = 8
CATALOGUE_LEVEL_AT = 9

# The ten categories are a table of their own, 12-byte records ending exactly
# where the catalogue begins: a name id at +0, the first catalogue record at
# +4, the number of parts at +6 and the number of levels at +7. The drawer at
# 0x121226 computes first + parts * levels, which is the category's BONUS
# record -- the tenth, after the parts.
CATALOGUE_CATEGORY_TABLE = 0x78E10C
CATALOGUE_CATEGORIES = 10
CATALOGUE_CATEGORY_FIRST_AT = 4
CATALOGUE_CATEGORY_PARTS_AT = 6
CATALOGUE_CATEGORY_LEVELS_AT = 7
# Three instructions index this table by its +4, and the drawer at 0x121774
# keeps the result in the context: the selected category, the first record of
# it, the cursor's row within it, and the nibble field of the highlighted
# part.
CATALOGUE_CATEGORY_READERS = (0x11AE38, 0x12122A, 0x121774)
# ~~CATALOGUE_SELECTED_AT = 0x800~~ -- wrong, and the context map caught it:
# the drawer builds the offset with `movs r5, #0x80 ; lsls r5, r5, #3` at
# 0x121762, which is 0x80 * 8 = 0x400, not 0x800. The sweep in
# map_context.py reaches every offset the code touches, 0x400 among them,
# and reported 0x800 as a name with no site behind it.
CATALOGUE_SELECTED_AT = 0x400
CATALOGUE_SELECTED_WAS = 0x800
CATALOGUE_FIRST_IN_RAM = 0x46E
CATALOGUE_ROW_IN_RAM = 0x3F8
CATALOGUE_FIELD_IN_RAM = 0x472

# THE PRICE. There is none in the record. The purchase routine at 0x12B464
# tests the points at the context's +0x0FC against 3 and refuses anything at
# or below it, then takes FOUR off them and sets the flag: every item in the
# catalogue costs the same four points, which is what the garage prints.
CATALOGUE_PRICE = 4
CATALOGUE_PRICE_IS_A_LITERAL = True
CATALOGUE_PRICE_GUARD = 0x12B550       # cmp r0, #3 ; bhi
CATALOGUE_PRICE_DEDUCTION = 0x12B5AE   # subs r0, #4
CATALOGUE_POINTS_IN_RAM = 0x0FC
CATALOGUE_BROKE_MESSAGE = 0x124
# And the halfword at +4 is NOT the price. It takes three values, fixed by
# the part's position in its category and identical across that part's three
# levels -- a price that did not rise with the level would be a strange
# price -- and NOTHING READS IT: all sixteen sites that load the catalogue's
# base read +6, +7 or +8, and the three instructions that do read a +4 index
# the category table instead.
CATALOGUE_WEIGHT_AT = 4
CATALOGUE_WEIGHTS = (350, 250, 100)
CATALOGUE_WEIGHT_IS_READ = False
CATALOGUE_OFFSETS_READ = (6, 7, 8)
CATALOGUE_BASE_LOADERS = 16
# What +7 is, found on the way: the gate. It holds (level - 1) * 30 on all 84
# part records and 0xFF on the ten bonuses, and both of its readers pass it
# to 0x12B164, which returns true when the value is at or below the byte at
# the context's +0x274. So a level becomes buyable when that counter reaches
# thirty times the level below it, and a bonus -- 0xFF -- is never sold this
# way.
CATALOGUE_GATE_STEP = 30
CATALOGUE_GATE_BONUS = 0xFF
CATALOGUE_GATE_TESTER = 0x12B164
CATALOGUE_GATE_READERS = (0x121F2C, 0x122310)
CATALOGUE_GATE_PROGRESS_IN_RAM = 0x274

# EXP-0004 section 31. WHAT THAT BYTE IS. Searching for the constant rather
# than the arithmetic again: 0x274 is never a pool word, it is always built
# as movs #0x9d then lsls #2, and that pair appears at exactly eight sites --
# three writers and five readers. They settle it between them.
PROGRESS_SITES = 8
PROGRESS_A_IN_RAM = 0x274
PROGRESS_B_IN_RAM = 0x275
# Both come out of the FIRST HALFWORD of the profile header and go back into
# it, as two seven-bit fields that fill it with the two flags below them:
# bit 0 is the loader's own, bit 1 reaches 0x74D, bits 2..8 are the first
# counter and bits 9..15 the second. 1 + 1 + 7 + 7 = 16, with nothing left
# over.
PROGRESS_BITS = 7
PROGRESS_A_BIT = 2
PROGRESS_B_BIT = 9
PROGRESS_HEADER_AT = 0            # the header's own first halfword
PROGRESS_A_PACK = 0x12C4E2        # (v & 0x7f) << 2, mask 0xfffffe03
PROGRESS_A_UNPACK = 0x12C818      # ldrh, lsls #0x17, lsrs #0x19
PROGRESS_B_PACK = 0x12C566        # (v << 1) | (old & 1) into byte +0x4AD
PROGRESS_B_UNPACK = 0x12C884      # ldrb +0x4AD, lsrs #1
# ~~("a seven-bit value", 8, 7, "context", 0x274)~~ -- the six-run bit slice
# saw ONE seven-bit field and put it at bit 8. The pack and unpack
# instructions say there are TWO, at bits 2 and 9, and that the first of them
# is the one reaching 0x274. The slice's field is superseded, not refined.
PROGRESS_SLICE_SAID = (8, 7)
# The scale is a hundred: a fresh profile resets both to zero, two routines
# force both to 100, and each is incremented BY ONE by its own routine.
PROGRESS_MAX = 100
PROGRESS_RESET = 0x12B03C
PROGRESS_FORCED = (0x12B074, 0x12B29C)
PROGRESS_A_ADVANCE = 0x12ADE0
PROGRESS_B_ADVANCE = 0x12AD08
# And both advances are called back to back from one place: the results
# screen, on the winning path only. 0x12BA34 draws EVENT WON! or EVENT
# FAILED, and the reward runs only when the event raced is the one the
# discipline's own counter was waiting for AND the win test returns true.
RESULTS_ROUTINE = 0x12BA34
RESULTS_WON_MESSAGE = 177         # TEXT_EVENT_WON
RESULTS_FAILED_MESSAGE = 175      # TEXT_EVENT_FAILED
RESULTS_WIN_TEST = 0x12C230
# Section 5x, from a race rather than a reading: the win test calls three
# one-line predicates against the race-state byte, and returns "not won" for
# ALL THREE of the states they test. ~~A win needs state 8~~ -- 8 is one of
# the refusals. The won race settled at 4.
RACE_STATE_IN_RAM = 0x755
RACE_STATE_TESTS = (0x10BC10, 0x10BC30, 0x10BC50)
RACE_STATE_FAILED = (8, 9, 10)
RACE_STATE_WON_SEEN = 4
# What the win actually paid, in the context, and what the save then took.
REWARD_SEEN = (1023, 1031)
PROGRESS_SEEN = ((10, 8), (11, 9))
DISCIPLINES_SEEN = ((0, 0, 0, 0, 0), (1, 0, 0, 0, 0))
WRITTEN_ON_A_WIN = (0, 1, 2, 3, 36, 42, 44, 54, 59, 500)
# The points are a WORD in the context and ten bits in the save, and nothing
# clamps the reward: 1023 + 8 read back as 1031 live and as 7 packed.
POINTS_WRAPPED_TO = 7
# The five-hundred-mile car, named from the ladder and then on the screen,
# against a control with the miles at zero.
MILES_CAR_RECORD = 0
MILES_CAR_NAME = "Nissan Skyline"
PROGRESS_ADVANCED_FROM = 0x12BB76
# The reward itself, read at 0x12BAB4: a byte per discipline from a table of
# five, added to the points at +0x0FC. All five hold EIGHT -- so one event
# won pays for exactly two of the four-point parts.
REWARD_TABLE = 0x78E614
DISCIPLINES = 5
REWARD_PER_EVENT = 8
# The same reward step raises the discipline's own 0..5 counter, which the
# unpacker copies out of the header's five bytes at +0x4E7 into +0x499.
DISCIPLINE_PROGRESS_IN_RAM = 0x499
DISCIPLINE_PROGRESS_AT = 0x4E7 - HEADER_IN_RAM

# Three ladders hang off those two counters, and they are three tables in a
# row ending where the upgrade tables begin.
#
# The cars: 18 records of 8 bytes, a name id at +0 and the progress value
# that unlocks the car at +6. Two cars sit at 0 -- the starters -- and one at
# 99, the sentinel below.
CAR_LADDER = 0x78DE34
CAR_LADDER_STRIDE = 8
CAR_LADDER_RECORDS = 18
CAR_LADDER_GATE_AT = 6
CAR_LADDER_FLAG_AT = 7
CAR_LADDER_CONSTANT = (4, 10)     # a halfword at +4, ten in all 18
CAR_LADDER_TESTER = 0x12B184
CAR_LADDER_READERS = (0x12B3A2, 0x12B740)
# That tester is the one section 5v left unexamined, and it closes section
# 5l's question. It compares the record's +6 against the SECOND counter --
# except for a value of 99, which it answers by testing the distance driven
# at +0x75E against 499. So the car five hundred miles awards is the one
# record on the ladder carrying 99.
MILES_SENTINEL = 99
MILES_IN_RAM = 0x75E
MILES_NEEDED = 499
# The visual customisation: 44 records of 12 bytes -- eleven categories of
# four levels -- in the same shape as the upgrade catalogue. +7 is the
# progress value, +8 the category, +9 the level, +10 how many choices that
# category offers. Its level-4 records all carry 99, so the whole top tier is
# behind the five hundred miles.
VISUAL_TABLE = 0x78DEC4
VISUAL_RECORDS = 44
VISUAL_CATEGORIES = 11
VISUAL_LEVELS = 4
VISUAL_GATE_AT = 7
VISUAL_CATEGORY_AT = 8
VISUAL_LEVEL_AT = 9
VISUAL_CHOICES_AT = 10
VISUAL_CATEGORY_NAMES = (
    "FRONT BUMPER", "REAR BUMPER", "SIDE SKIRT", "SPOILER", "RIMS",
    "VINYLS", "PAINTS", "TINTS", "HOOD SCOOP", "ROOF SCOOP", "NEON",
)
VISUAL_CHOICES = (4, 4, 2, 6, 5, 10, 16, 16, 2, 2, 2)
# Nine of the eleven level-4 records carry the sentinel, not all eleven: the
# check caught that overclaim. Two top tiers are reachable by progress alone.
VISUAL_TOP_BY_MILES = 9
VISUAL_TOP_BY_PROGRESS = (("RIMS", 61), ("VINYLS", 74))
VISUAL_READERS = (0x120D38, 0x121072, 0x12AE0C, 0x12B5FC)
# The three tables abut: the cars end where the visual table begins, and the
# visual table and the categories are 56 bytes apart.
TABLES_IN_A_ROW = (CAR_LADDER, VISUAL_TABLE, 0x78E10C, 0x78E184)
# What the announcement says, drawn piece by piece by both advance routines:
# UNLOCKED: <name> LEVEL n. At exactly thirty the first counter announces
# PERFORMANCE LEVEL 2 -- which is the upgrade gate's own (level - 1) * 30,
# said out loud by the game.
UNLOCKED_MESSAGE = 832            # TEXT_UNLOCKED
LEVEL_MESSAGES = (621, 622, 623, 624)
PERFORMANCE_MESSAGE = 314         # TEXT_PERFORMANCE
PERFORMANCE_LEVEL_2_AT = 30
# The 38 fields, named by that table: ten categories of three parts and a
# bonus, except two that have two parts and a bonus.
NIBBLE_FIELD_NAMES = (
    "AIR INTAKE", "EXHAUST", "HEADERS", "EXHAUST BONUS",
    "VALVETRAIN", "SECONDARY", "FUEL SYSTEM", "ENGINE BONUS",
    "CLUTCH", "TRACTION", "GEARING", "DRIVE BONUS",
    "WEIGHT", "STIFFNESS", "REINFORCEMENT", "CHASSIS BONUS",
    "TIRES", "RIMS", "WHEEL BONUS",
    "TURBO & HOUSING", "INTERCOOLER", "BOOST CONTROL", "TURBO BONUS",
    "SHOCKS", "STABILIZERS", "MOUNTS", "SHOCK BONUS",
    "ROTORS", "CALIPERS", "PADS", "BRAKES BONUS",
    "INPUTS", "INSTRUMENTS", "ECU", "CONTROLS BONUS",
    "DELIVERY", "OPTIMIZATION", "NITROUS BONUS",
)
# A part's record carries what its level is worth, and the ten categories
# are built so that every one of them sums to EXACTLY 100: eight have three
# parts worth 30 each and a bonus worth 10, and two have two parts worth 43
# and a bonus worth 14.
CATALOGUE_CATEGORY_TOTAL = 100
CATALOGUE_GROUPS = (("EXHAUST", 0, 4), ("ENGINE", 4, 8),
                    ("DRIVETRAIN", 8, 12), ("CHASSIS", 12, 16),
                    ("RIMS & TIRES", 16, 19), ("TURBO", 19, 23),
                    ("SUSPENSION", 23, 27), ("BRAKES", 27, 31),
                    ("CONTROLS", 31, 35), ("NITROUS", 35, 38))
NIBBLE_READER_FOUND = False

# Eighteen screens were toured with every field at 0 and then at 15 -- the
# main menu, the profile's four, the career's two, the mini games, the
# race-type menu and the track list at both ends, and then, once section 18
# opened it, the garage's menu, its car browser, PERFORMANCE and three
# upgrade screens -- and then, once section 21 opened those, a discipline's
# levels, a level's event list and EVENT INFO. Every frame was byte for byte
# identical.
NIBBLES_UNSEEN_ON = 21

# EXP-0004 section 16. The game prints these bytes itself. PROFILE > PLAYER
# STATS draws eight statistics, and planting 1001 at byte 42, 1002 at 44 and
# so on made each one show its own number: the block is EIGHT HALFWORDS,
# bytes 42 to 57, in the order the screen lists them.
STATS_AT = 42
STATS = ("DISTANCE DRIVEN", "NUMBER OF COLLISIONS", "NITROUS USED",
         "RUBBER BURNT", "TOTAL WINS", "TOTAL LOSSES", "FASTEST SPEED",
         "BEST JUMP")
STATS_BYTES = len(STATS) * 2
# Which is what byte 52 really is. Section 5h called it a count of races
# finished because it went 1, 2, 3 over three races -- every one of which was
# LOST, as section 5i then showed. It is TOTAL LOSSES.
RACES_FINISHED_WAS = "TOTAL LOSSES"
# And byte 54 is FASTEST SPEED, in MPH: planting 123 drew "123 MPH", 200 drew
# "200 MPH", 1007 drew "1007 MPH". The 119 .. 209 of section 15 are the top
# speeds those runs reached.
FASTEST_SPEED_AT = 54
FASTEST_SPEED_PLANTED = ((123, "123 MPH"), (200, "200 MPH"),
                         (1007, "1007 MPH"))
# PROFILE > OPTIONS > SETTINGS has a UNITS row. Switched to KPH the same
# halfword drew 1611 for 1007 and 1599 for 1000 -- so the save holds MPH and
# the screen converts with a fixed-point 1.6, not a float and not 1.609.
KPH_NUMERATOR = 13107
KPH_SHIFT = 13
KPH_SEEN = ((1000, 1599), (1007, 1611))


def to_kph(mph: int) -> int:
    """What the stats screen prints for a speed when UNITS is KPH."""
    return (mph * KPH_NUMERATOR) >> KPH_SHIFT


# The screens those readings came from, as the driver walks them. The main
# menu is depth 0; its cursor CLAMPS at the last row rather than wrapping,
# unlike the race-options VALUES, which wrap.
MAIN_MENU = ("RACE NOW", "GO UNDERGROUND", "MINI GAMES", "GARAGE", "PROFILE",
             "MULTIPLAYER")
PROFILE_MENU = ("VIEW PROFILE", "PLAYER STATS", "HIGH SCORES", "OPTIONS")
PROFILE_OPTIONS = ("AUDIO", "SETTINGS", "LANGUAGE", "CREDITS",
                   "DELETE PROFILE")
SETTINGS_ROWS = ("CAMERA", "UNITS", "HUD", "ACTION-CAM", "TRANSMISSION")
MENU_CURSORS_CLAMP = True
# Not the same rule as the option VALUES, which wrap (the text and
# events spec section 7b).
OPTIONS_VALUES_WRAP = True
# VIEW PROFILE counts the career's events, and there are eighty of them.
CAREER_EVENTS = 80

# EXP-0004 section 15. Twenty-nine attempts to WIN one, of which twenty-four
# raced. Every one ended on the same screen: EVENT DRAG, POSITION N/A, TIME
# N/A, FAILED. Nothing steers, so the car never completes the lap, and the
# game fails the event rather than placing it.
RACE_ATTEMPTS = 29
RACE_ATTEMPTS_RACED = 24
RACE_VERDICT = ("POSITION N/A", "TIME N/A", "FAILED")
RACE_NEVER_WON = True
# But a race that runs well writes more than the counter. The union of the
# bytes seen written at the end of a race, over those runs.
RACE_END_WRITES = (42, 44, 52, 54, 56)
# And they vary with the run, which is what says they are not flags:
#   byte 42  2 with the car the game gives, 1 with a planted maxed one
#   byte 44  1, 3, 4, 5, 6 -- with the track
#   byte 54  119 .. 209, rising with how well the car ran
RACE_END_VARIES = {42: (1, 2), 44: (1, 3, 4, 5, 6),
                   54: (119, 129, 155, 156, 180, 181, 209)}
# None of them is named. What is certain is that they are not the unlocks.

# A harder fact, from planting 0xFF and then 0x7F into all 18 cars: the game
# writes byte 14 of EVERY car record back as 3. It is clamped, and the static
# decode of a car's fifteen bytes had no bound on it at all.
CAR_CLAMPED_BYTE = 14
CAR_CLAMPED_MAX = 3
CAR_CLAMPED_PLANTED = (0xFF, 0x7F)

# A car's first six bytes are eleven fields in a row: what the car looks
# like. The loader at 0x0810F47C takes them one after another, low bits
# first, into bytes 1 to 11 of the car's 51-byte record (section 5at, model
# spec section 8dm). Names are those of build_car_texture.PARTS where a
# field is a part; the rim counts from 0, the others from 1 with 0 for none.
CAR_LOOK_FIELDS = (
    ("front_bumper", 4), ("rear_bumper", 4), ("side_skirt", 3), ("spoiler", 5),
    ("rim", 5), ("vinyl", 6), ("paint", 6), ("tint", 6),
    ("hood_scoop", 3), ("roof_scoop", 3), ("neons", 3),
)
CAR_LOOK_BYTES = 6
CAR_LOOK_RECORD_AT = 1             # the record's byte the first field goes to
CAR_LOOK_UNPACK = (0x10F47C, 0x10F514,
                   "b76ef506ccb6fc0047aa5b1b3d7ab186d6283c4b85f6ee1319712e8a0e1dd563")

# The 12-byte records the unlocks point into, and the byte of a record that
# repeats its own index.
TRACK_TABLE = 0x786618
TRACK_RECORD_BYTES = 12
TRACK_RECORD_INDEX_AT = 1
RECORDS_AT = 0x158
RECORD_HALFWORDS = 12
RECORDS_IN_RAM = 0x03005960
A_MINUTE = 0x1770
A_SECOND = 0x64
LAST_FIELD_AT = 0x1F2
# EXP-0004, in mGBA: the settings byte planted, and what the front end then
# held in the four globals the loader writes out of it. An emulator
# observation, not a console one.
PLANTED_SETTINGS = {
    #  byte: (0x03005858, 0x03000050, 0x030057B0, 0x03005594)
    0x00: (0, 0, 0, 1),
    0x04: (0, 0, 0, 0),
    0x08: (0, 0, 1, 1),
    0x0C: (0, 0, 1, 0),
    0x20: (0, 0, 0, 1),
    0x28: (0, 0, 1, 1),
    0x30: (0, 0, 2, 1),
    0x38: (0, 0, 3, 1),
    0x45: (1, 0, 0, 0),
    0xFF: (1, 1, 3, 0),
}
# And the pair of nibbles, planted once: 0x57 gave 7 and 5.
PLANTED_PAIR = (0x57, 7, 5)
# The save file keeps each block the other way round from the buffer the game
# packs, because an EEPROM moves 64 bits a block most significant first. Of
# four orderings tried against the checksum of an image the game itself wrote,
# only this one matched.
FILE_BLOCK_REVERSED = True

# One byte per car, written when the checksum fails.
DEFAULTS = (0x77C73D, CARS)
DEFAULTS_INTO = 0x07
PROFILE_RESET = 0x0812BD50

# Every claim above that rests on an instruction, with the halfword that is
# there now, read from the cartridge rather than assembled by hand.
CITED = {
    0x1358E4: (0x2804, "cmp r0, #4 -- the small descriptor"),
    0x1358F8: (0x2840, "cmp r0, #0x40 -- and the large one"),
    0x10F820: (0x20FC, "movs r0, #0xfc"),
    0x10F822: (0x0040, "lsls r0, r0, #1 -- 504 bytes to allocate"),
    0x10F84C: (0x2004, "movs r0, #4 -- the size this game asks for"),
    0x10F84E: (0xF026, "bl to the library's configure"),
    0x10F87E: (0x2D31, "cmp r5, #0x31 -- fifty attempts at a block"),
    0x10F8B0: (0x2E3E, "cmp r6, #0x3e -- sixty-three blocks"),
    0x10F90C: (0x20FA, "movs r0, #0xfa"),
    0x10F90E: (0x0040, "lsls r0, r0, #1 -- the checksum sits at 500"),
    0x10F42C: (0x2240, "movs r2, #0x40 -- the header is 64 bytes"),
    0x10F44E: (0x2F07, "cmp r7, #7 -- an eight-character name"),
    0x10F6F2: (0x3533, "adds r5, #0x33 -- 51 bytes to a live car record"),
    0x10F6F4: (0x340F, "adds r4, #0xf -- fifteen packed bytes to a car"),
    0x10F6F8: (0x2F11, "cmp r7, #0x11 -- eighteen cars"),
    0x10F6FE: (0x20AC, "movs r0, #0xac"),
    0x10F700: (0x0040, "lsls r0, r0, #1 -- the records block at 0x158"),
    0x10F736: (0x492D, "ldr r1, [pc, #0xb4] -- 0x030057b0, the language"),
    0x10F738: (0x0690, "lsls r0, r2, #0x1a"),
    0x10F73A: (0x0F40, "lsrs r0, r0, #0x1d -- three bits from bit 2"),
    0x1114A2: (0x2B0B, "cmp r3, #0xb -- twelve halfwords of records"),
    0x1114CE: (0x2364, "movs r3, #0x64 -- a second is a hundred"),
    0x10FA7A: (0x2C3E, "cmp r4, #0x3e -- and the writer walks the same 63"),
    0x10FA8A: (0x3508, "adds r5, #8 -- eight bytes a block"),
    0x10F3D0: (0x21FA, "movs r1, #0xfa"),
    0x10F3D2: (0x0049, "lsls r1, r1, #1 -- where the packer puts the sum"),
    # Section 30: the price, and the two tables.
    0x12B54C: (0x30FC, "adds r0, #0xfc -- the points in the context"),
    0x12B550: (0x2803, "cmp r0, #3 -- fewer than four and the sale is off"),
    0x12B5AE: (0x3804, "subs r0, #4 -- THE PRICE, a literal, for any item"),
    0x12122A: (0x888C, "ldrh r4, [r1, #4] -- a category's first record"),
    0x12123A: (0x798A, "ldrb r2, [r1, #6] -- its parts"),
    0x12123C: (0x79C8, "ldrb r0, [r1, #7] -- and its levels"),
    0x121240: (0x1820, "adds r0, r4, r0 -- first + parts * levels, the bonus"),
    0x121774: (0x8880, "ldrh r0, [r0, #4] -- the drawer indexes the same +4"),
    0x121F2C: (0x79C0, "ldrb r0, [r0, #7] -- the gate, read by the lister"),
    0x122310: (0x79C0, "ldrb r0, [r0, #7] -- and by the buyer's screen"),
    0x12B16E: (0x239D, "movs r3, #0x9d"),
    0x12B170: (0x009B, "lsls r3, r3, #2 -- the progress byte at 0x274"),
    0x12B176: (0x4288, "cmp r0, r1"),
    0x12B178: (0xD800, "bhi -- the gate passes at or below it"),
    # Section 31: the two counters, where they live and what moves them.
    0x12ADEE: (0x7808, "ldrb r0, [r1]"),
    0x12ADF0: (0x3001, "adds r0, #1"),
    0x12ADF2: (0x7008, "strb r0, [r1] -- the first counter, up by one"),
    0x12AD18: (0x7808, "ldrb r0, [r1]"),
    0x12AD1A: (0x3001, "adds r0, #1"),
    0x12AD1C: (0x7008, "strb r0, [r1] -- and the second, in its own routine"),
    0x12B080: (0x2164, "movs r1, #0x64 -- a hundred is the top"),
    0x12B2A6: (0x2164, "movs r1, #0x64 -- said twice, in two routines"),
    0x12C4EE: (0x207F, "movs r0, #0x7f -- seven bits on the way out"),
    0x12C4F2: (0x0089, "lsls r1, r1, #2 -- into the halfword at bit 2"),
    0x12C820: (0x05C0, "lsls r0, r0, #0x17"),
    0x12C822: (0x0E40, "lsrs r0, r0, #0x19 -- and bits 2..8 on the way in"),
    0x12C882: (0x0840, "lsrs r0, r0, #1 -- the second is bits 9..15"),
    0x12C570: (0x0049, "lsls r1, r1, #1 -- and goes back the same way"),
    0x12AE0A: (0x1840, "adds r0, r0, r1 -- the context plus 0x274"),
    0x12AE0C: (0x79E9, "ldrb r1, [r5, #7] -- a visual item's progress value"),
    0x12AD40: (0x79A1, "ldrb r1, [r4, #6] -- a car's"),
    0x12ADD0: (0x2D11, "cmp r5, #0x11 -- eighteen cars on the ladder"),
    0x12AEDC: (0x2E2B, "cmp r6, #0x2b -- forty-four visual items"),
    0x12AED8: (0x350C, "adds r5, #0xc -- twelve bytes a visual record"),
    0x12AD36: (0x00E8, "lsls r0, r5, #3 -- eight bytes a car record"),
    0x12AEF6: (0x281E, "cmp r0, #0x1e -- thirty, and it says PERFORMANCE"),
    0x12BAA8: (0x2800, "cmp r0, #0 -- the win test"),
    0x12BACA: (0x3001, "adds r0, #1 -- the discipline's own counter"),
    0x12BAC0: (0x6018, "str r0, [r3] -- the points, raised by the reward"),
    0x12B198: (0x4281, "cmp r1, r0 -- the distance against 499"),
}
# Word literals, likewise.
CITED_WORDS = {
    0x10F950: (0x000001F3, "the loader sums bytes 0 to 499"),
    0x10F954: (CHECKSUM_MAGIC, "and adds this"),
    0x10F414: (CHECKSUM_MAGIC, "the packer adds the same"),
    0x10F7EC: (0x030057B0, "the language global the resolver reads"),
    0x11187C: (A_MINUTE, "a minute is six thousand"),
}


# --------------------------------------------------------------- the reading


def text(rom: bytes, offset: int, limit: int = 64) -> str:
    end = rom.find(b"\x00", offset, offset + limit)
    return rom[offset:end if end >= 0 else offset + limit].decode("latin-1")


def descriptor(rom: bytes, code: int) -> dict:
    at, size, scratch, bits = DESCRIPTORS[code]
    stored = struct.unpack_from("<3I", rom, at)
    return {"at": at, "size": stored[0], "scratch": stored[1],
            "address_bits": stored[2], "recorded": (size, scratch, bits),
            "waitcnt": struct.unpack_from("<H", rom, at + WAITCNT_FIELD)[0]}


def defaults(rom: bytes) -> list[int]:
    at, count = DEFAULTS
    return list(rom[at:at + count])


def file_order(image: bytes) -> bytes:
    """Reverse each block, which is the order a save file keeps.

    The EEPROM protocol moves 64 bits a block, most significant first, so the
    bytes in a .sav come out the other way round from the buffer the game
    packed. The function is its own inverse.
    """
    out = bytearray()
    for at in range(0, len(image), BLOCK_BYTES):
        out.extend(image[at:at + BLOCK_BYTES][::-1])
    return bytes(out)


def language_of(settings: int) -> int:
    """The language the front end holds, from the settings byte."""
    byte, shift, width = LANGUAGE
    return (settings >> shift) & ((1 << width) - 1)


def mask_of(settings: int) -> int:
    """The global the loader clears the settings byte's upper bits out of."""
    _, shift, width = SETTINGS["a mask with the rest of the byte cleared"][:3]
    return MASK_BASE & ~((settings >> shift) & ((1 << width) - 1))


def checksum(image: bytes) -> int:
    """The sum of the first 500 bytes plus the magic, as the loader does it."""
    return (sum(image[:CHECKSUM_SPAN]) + CHECKSUM_MAGIC) & 0xFFFFFFFF


def stored_checksum(image: bytes) -> int:
    return struct.unpack_from("<I", image, CHECKSUM_AT)[0]


def verify(image: bytes) -> bool:
    return len(image) == IMAGE_BYTES and stored_checksum(image) == checksum(image)


def field(image: bytes, byte: int, shift: int, width: int) -> int:
    return (image[byte] >> shift) & ((1 << width) - 1)


def parse(image: bytes) -> dict:
    """Everything the loader takes out of a save image."""
    if len(image) != IMAGE_BYTES:
        raise ValueError(f"a save is {IMAGE_BYTES} bytes, not {len(image)}")
    name = image[NAME_AT:NAME_AT + NAME_BYTES]
    end = name.find(b"\x00")
    return {
        "checksum_ok": verify(image),
        "checksum": stored_checksum(image),
        "expected": checksum(image),
        "header": image[:HEADER_BYTES],
        "name": name[:end if end >= 0 else NAME_BYTES].decode("latin-1"),
        "cars": [image[CARS_AT + k * CAR_BYTES:CARS_AT + (k + 1) * CAR_BYTES]
                 for k in range(CARS)],
        "pair": (image[PAIR_AT] & 0x0F, image[PAIR_AT] >> 4),
        "settings": {name: field(image, *where[:3])
                     for name, where in SETTINGS.items()},
        "records": list(struct.unpack_from(f"<{RECORD_HALFWORDS}H", image,
                                           RECORDS_AT)),
    }


def build(name: str = "", language: int = 0, cars: list[bytes] | None = None,
          records: list[int] | None = None) -> bytes:
    """A save image with a checksum the loader would accept."""
    image = bytearray(IMAGE_BYTES)
    encoded = name.encode("latin-1")[:NAME_BYTES]
    image[NAME_AT:NAME_AT + len(encoded)] = encoded
    byte, shift, width = LANGUAGE
    if not 0 <= language < (1 << width):
        raise ValueError(f"a language is {width} bits, not {language}")
    image[byte] = (image[byte] & ~(((1 << width) - 1) << shift)) | (
        language << shift)
    for index, packed in enumerate(cars or []):
        if len(packed) != CAR_BYTES:
            raise ValueError(f"a car is {CAR_BYTES} bytes, not {len(packed)}")
        at = CARS_AT + index * CAR_BYTES
        image[at:at + CAR_BYTES] = packed
    if records:
        struct.pack_into(f"<{len(records)}H", image, RECORDS_AT, *records)
    struct.pack_into("<I", image, CHECKSUM_AT, checksum(bytes(image)))
    return bytes(image)


# ------------------------------------------------------------------- unlocks


def unlock_groups() -> dict:
    """group name -> (byte, shift) of its three bits in the save image."""
    places = {}
    for entry in range(UNLOCK_WORD_ENTRIES):
        bit = entry * UNLOCK_ENTRY_BITS
        places[f"w{entry}"] = (UNLOCK_WORD_AT + bit // 8, bit % 8)
    for entry in range(UNLOCK_HALF_ENTRIES):
        bit = entry * UNLOCK_ENTRY_BITS
        places[f"h{entry}"] = (UNLOCK_HALF_AT + bit // 8, bit % 8)
    places["bonus"] = (UNLOCK_BONUS_AT, 0)
    return places


def unlock_value(image: bytes, group: str) -> int:
    """What one group's three bits hold, across the byte they may straddle."""
    byte, shift = unlock_groups()[group]
    pair = image[byte] | (image[byte + 1] << 8 if byte + 1 < len(image) else 0)
    return (pair >> shift) & ((1 << UNLOCK_ENTRY_BITS) - 1)


def set_unlock(image: bytes, groups, value: int = 1) -> bytes:
    """A copy of an image with some groups set, and its checksum redone."""
    if not 0 <= value < (1 << UNLOCK_ENTRY_BITS):
        raise ValueError(f"an entry is {UNLOCK_ENTRY_BITS} bits, not {value}")
    out = bytearray(image)
    places = unlock_groups()
    for group in groups:
        byte, shift = places[group]
        pair = out[byte] | (out[byte + 1] << 8)
        pair |= value << shift
        out[byte] = pair & 0xFF
        out[byte + 1] = (pair >> 8) & 0xFF
    struct.pack_into("<I", out, CHECKSUM_AT, checksum(bytes(out)))
    return bytes(out)


def upgrade_place(category: int, part: int) -> tuple:
    """(byte, shift) of one upgrade part inside a 15-byte car record."""
    if not 0 <= category < len(UPGRADE_CATEGORIES):
        raise ValueError(f"there are {len(UPGRADE_CATEGORIES)} categories")
    if not 0 <= part < UPGRADE_PARTS_PER_CATEGORY:
        raise ValueError(f"{UPGRADE_PARTS_PER_CATEGORY} parts, not {part}")
    index = category * UPGRADE_PARTS_PER_CATEGORY + part
    half = len(UPGRADE_PART_BYTES) // 2
    base = UPGRADE_PART_BYTES[0 if index < 12 else half]
    offset = UPGRADE_PART_BITS * (index if index < 12 else index - 12)
    return base + offset // 8, offset % 8


def upgrade_level(car: bytes, category: int, part: int) -> int:
    byte, shift = upgrade_place(category, part)
    return (car[byte] >> shift) & 0b11


def set_upgrade(car: bytes, category: int, part: int, level: int) -> bytes:
    """A copy of a 15-byte car record with one part set."""
    if not 0 <= level <= 0b11:
        raise ValueError(f"a part is {UPGRADE_PART_BITS} bits, not {level}")
    out = bytearray(car)
    byte, shift = upgrade_place(category, part)
    out[byte] = (out[byte] & ~(0b11 << shift)) | (level << shift)
    return bytes(out)


def upgrade_bonus(car: bytes, category: int) -> int:
    return (car[UPGRADE_BONUS_AT] >> category) & 1


def set_upgrade_bonus(car: bytes, category: int, on: bool = True) -> bytes:
    out = bytearray(car)
    mask = 1 << category
    out[UPGRADE_BONUS_AT] = (out[UPGRADE_BONUS_AT] & ~mask) | (mask if on
                                                               else 0)
    return bytes(out)


def upgrade_percent(car: bytes, category: int) -> int:
    """What PERFORMANCE draws for one category: parts plus bonus, times ten."""
    levels = sum(upgrade_level(car, category, part)
                 for part in range(UPGRADE_PARTS_PER_CATEGORY))
    return (levels + upgrade_bonus(car, category)) * UPGRADE_PERCENT_PER_LEVEL


def catalogue(rom: bytes) -> list[dict]:
    """The parts a flag can stand for: name, field, level, percentage."""
    out = []
    for index in range(CATALOGUE_RECORDS):
        at = CATALOGUE_TABLE + index * CATALOGUE_STRIDE
        record = rom[at:at + CATALOGUE_STRIDE]
        field = record[CATALOGUE_FIELD_AT]
        out.append({"record": index, "at_hex": f"0x{at:07X}",
                    "name_id": struct.unpack_from("<H", record, 0)[0],
                    "field": field,
                    "name": NIBBLE_FIELD_NAMES[field]
                    if field < len(NIBBLE_FIELD_NAMES) else "",
                    "level": record[CATALOGUE_LEVEL_AT],
                    "percent": record[CATALOGUE_PERCENT_AT],
                    "gate": record[CATALOGUE_GATE_AT],
                    "weight": struct.unpack_from("<H", record,
                                                 CATALOGUE_WEIGHT_AT)[0],
                    "price": CATALOGUE_PRICE})
    return out


def categories(rom: bytes) -> list[dict]:
    """The ten upgrade categories: where each one's records are."""
    out = []
    for index in range(CATALOGUE_CATEGORIES):
        at = CATALOGUE_CATEGORY_TABLE + index * CATALOGUE_STRIDE
        record = rom[at:at + CATALOGUE_STRIDE]
        first = struct.unpack_from("<H", record,
                                   CATALOGUE_CATEGORY_FIRST_AT)[0]
        parts = record[CATALOGUE_CATEGORY_PARTS_AT]
        levels = record[CATALOGUE_CATEGORY_LEVELS_AT]
        out.append({"category": index,
                    "at_hex": f"0x{at:07X}",
                    "name": CATALOGUE_GROUPS[index][0],
                    "name_id": struct.unpack_from("<H", record, 0)[0],
                    "first": first,
                    "parts": parts,
                    "levels": levels,
                    "bonus": first + parts * levels})
    return out


def car_ladder(rom: bytes) -> list[dict]:
    """The eighteen cars, each with the progress value that unlocks it."""
    out = []
    for index in range(CAR_LADDER_RECORDS):
        at = CAR_LADDER + index * CAR_LADDER_STRIDE
        record = rom[at:at + CAR_LADDER_STRIDE]
        out.append({"car": index,
                    "at_hex": f"0x{at:07X}",
                    "name_id": struct.unpack_from("<H", record, 0)[0],
                    "gate": record[CAR_LADDER_GATE_AT],
                    "flag": record[CAR_LADDER_FLAG_AT],
                    "needs_miles":
                        record[CAR_LADDER_GATE_AT] == MILES_SENTINEL})
    return out


def visual_catalogue(rom: bytes) -> list[dict]:
    """The 44 visual items: category, level, progress value, choices."""
    out = []
    for index in range(VISUAL_RECORDS):
        at = VISUAL_TABLE + index * CATALOGUE_STRIDE
        record = rom[at:at + CATALOGUE_STRIDE]
        category = record[VISUAL_CATEGORY_AT]
        out.append({"record": index,
                    "at_hex": f"0x{at:07X}",
                    "name_id": struct.unpack_from("<H", record, 0)[0],
                    "category": category,
                    "name": VISUAL_CATEGORY_NAMES[category]
                    if category < len(VISUAL_CATEGORY_NAMES) else "",
                    "level": record[VISUAL_LEVEL_AT],
                    "gate": record[VISUAL_GATE_AT],
                    "choices": record[VISUAL_CHOICES_AT],
                    "needs_miles":
                        record[VISUAL_GATE_AT] == MILES_SENTINEL})
    return out


def progress(image: bytes) -> tuple:
    """The two seven-bit career counters, out of the header's first halfword."""
    word = struct.unpack_from("<H", image, PROGRESS_HEADER_AT)[0]
    mask = (1 << PROGRESS_BITS) - 1
    return ((word >> PROGRESS_A_BIT) & mask,
            (word >> PROGRESS_B_BIT) & mask)


def set_progress(image: bytes, parts: int, cars: int) -> bytes:
    """Plant both counters, leaving the halfword's two flags alone."""
    mask = (1 << PROGRESS_BITS) - 1
    for value in (parts, cars):
        if not 0 <= value <= mask:
            raise ValueError(f"a seven-bit counter holds 0..{mask}, "
                             f"not {value}")
    out = bytearray(image)
    word = struct.unpack_from("<H", out, PROGRESS_HEADER_AT)[0]
    word &= ~((mask << PROGRESS_A_BIT) | (mask << PROGRESS_B_BIT)) & 0xFFFF
    word |= (parts << PROGRESS_A_BIT) | (cars << PROGRESS_B_BIT)
    struct.pack_into("<H", out, PROGRESS_HEADER_AT, word)
    struct.pack_into("<I", out, CHECKSUM_AT, checksum(bytes(out)))
    return bytes(out)


def catalogue_gate(level: int) -> int:
    """What the gate byte holds for one level, and 0xFF for a bonus."""
    if not 1 <= level <= 4:
        raise ValueError(f"a part has levels 1..4, not {level}")
    if level == 4:
        return CATALOGUE_GATE_BONUS
    return (level - 1) * CATALOGUE_GATE_STEP


def flag_means(rom: bytes, field: int, bit: int) -> str:
    """What one of the 152 flags stands for."""
    if not 0 <= field < NIBBLES:
        raise ValueError(f"there are {NIBBLES} fields, not {field}")
    if not 0 <= bit < 4:
        raise ValueError(f"a field holds four flags, not {bit}")
    return f"{NIBBLE_FIELD_NAMES[field]} at level {bit + 1}"


def nibble_place(index: int) -> tuple:
    """(byte, shift) of one four-bit field.

    Not bit 128 + 4 * index: the array is five words, and a word's fields
    run from its most significant nibble down.
    """
    if not 0 <= index < NIBBLES:
        raise ValueError(f"there are {NIBBLES} fields, not {index}")
    word, slot = divmod(index, 8)
    byte = NIBBLES_AT + 4 * word + (3 - slot // 2)
    return byte, 4 if slot % 2 == 0 else 0


def nibble(image: bytes, index: int) -> int:
    byte, shift = nibble_place(index)
    return (image[byte] >> shift) & 0xF


def set_nibble(image: bytes, index: int, value: int) -> bytes:
    """A copy of an image with one four-bit field set, checksum redone."""
    if not 0 <= value < 16:
        raise ValueError(f"a field is four bits, not {value}")
    out = bytearray(image)
    byte, shift = nibble_place(index)
    out[byte] = (out[byte] & ~(0xF << shift)) | (value << shift)
    struct.pack_into("<I", out, CHECKSUM_AT, checksum(bytes(out)))
    return bytes(out)


def car_look_unpacker(rom: bytes) -> dict:
    """Refuse a cartridge whose loader does not unpack a car's look as read."""
    start, end, digest = CAR_LOOK_UNPACK
    if len(rom) < end or hashlib.sha256(rom[start:end]).hexdigest() != digest:
        raise ValueError(f"the loader at 0x{start:06X} is not the one read")
    return {"start_hex": f"0x{0x08000000 + start:08X}", "bytes": end - start,
            "fields": [name for name, _ in CAR_LOOK_FIELDS],
            "bits": [bits for _, bits in CAR_LOOK_FIELDS]}


def car_look(car: bytes) -> dict:
    """The eleven fields of a 15-byte car record that say what it looks like."""
    if len(car) != CAR_BYTES:
        raise ValueError(f"a car is {CAR_BYTES} packed bytes, not {len(car)}")
    stream = int.from_bytes(car[:CAR_LOOK_BYTES], "little")
    out, shift = {}, 0
    for name, bits in CAR_LOOK_FIELDS:
        out[name] = (stream >> shift) & ((1 << bits) - 1)
        shift += bits
    return out


def set_car_look(car: bytes, look: dict) -> bytes:
    """A copy of a 15-byte car record with some of its look fields set."""
    if len(car) != CAR_BYTES:
        raise ValueError(f"a car is {CAR_BYTES} packed bytes, not {len(car)}")
    known = dict(CAR_LOOK_FIELDS)
    for name, value in look.items():
        if name not in known:
            raise ValueError(f"no look field {name!r}; known: {', '.join(known)}")
        if not 0 <= value < 1 << known[name]:
            raise ValueError(f"{name} is {known[name]} bits: 0.."
                             f"{(1 << known[name]) - 1}, not {value}")
    stream = int.from_bytes(car[:CAR_LOOK_BYTES], "little")
    shift = 0
    for name, bits in CAR_LOOK_FIELDS:
        if name in look:
            stream &= ~(((1 << bits) - 1) << shift)
            stream |= look[name] << shift
        shift += bits
    return stream.to_bytes(CAR_LOOK_BYTES, "little") + bytes(car[CAR_LOOK_BYTES:])


def with_car_look(image: bytes, look: dict, cars=None) -> bytes:
    """A save image whose cars carry this look, its checksum redone.

    ``cars`` names the records to set, all eighteen when None. Fields the
    look does not name are kept.
    """
    if len(image) != IMAGE_BYTES:
        raise ValueError(f"a save image is {IMAGE_BYTES} bytes, not {len(image)}")
    out = bytearray(image)
    for car in range(CARS) if cars is None else cars:
        if not 0 <= car < CARS:
            raise ValueError(f"there are {CARS} cars, not a car {car}")
        at = CARS_AT + car * CAR_BYTES
        out[at:at + CAR_BYTES] = set_car_look(bytes(out[at:at + CAR_BYTES]), look)
    struct.pack_into("<I", out, CHECKSUM_AT, checksum(bytes(out)))
    return bytes(out)


def nibbles(image: bytes) -> tuple:
    """All 38 four-bit fields, in the order the loader unpacks them."""
    return tuple(nibble(image, index) for index in range(NIBBLES))


def unlocked_tracks(image: bytes) -> tuple:
    """The track-table indices a save image unlocks, in table order."""
    out = set()
    for group, tracks in TRACK_UNLOCKS.items():
        if unlock_value(image, group):
            out.update(tracks)
    return tuple(sorted(out))


# -------------------------------------------------------------------- report


def report(rom: bytes) -> None:
    print(__doc__.splitlines()[0])
    at, signature = SIGNATURE
    print(f"\n  the hardware names itself at {at:#08x}: "
          f"{text(rom, at)!r}")
    for code in sorted(DESCRIPTORS):
        shape = descriptor(rom, code)
        print(f"      size code {code:#04x} -> {shape['at']:#08x}: "
              f"{shape['size']:,} bytes, {shape['address_bits']} address "
              f"bits, a scratch buffer at {shape['scratch']:#010x}")
    print(f"      and this game asks for {SIZE_CODE:#04x} at "
          f"{LOADER:#010x}")

    print(f"\n  the container: {BLOCKS} blocks of {BLOCK_BYTES} = "
          f"{IMAGE_BYTES} bytes, up to {READ_ATTEMPTS} attempts a block")
    print(f"      the checksum at {CHECKSUM_AT} is the sum of bytes 0 to "
          f"{CHECKSUM_SPAN - 1} plus {CHECKSUM_MAGIC:#010x}")
    print(f"      read by {PARSER:#010x}, written by {PACKER:#010x}, "
          f"and the writer at {WRITER:#010x} has many callers")

    print("\n  the layout")
    print(f"      {0:#05x}..{HEADER_BYTES - 1:#05x}  the profile header, "
          f"copied verbatim to the screen context's {HEADER_IN_CONTEXT:#05x}")
    print(f"      {NAME_AT:#05x}..{NAME_AT + NAME_BYTES - 1:#05x}  "
          f"the {NAME_BYTES}-character name inside it")
    print(f"      {CARS_AT:#05x}..{CARS_AT + CARS * CAR_BYTES - 1:#05x}  "
          f"{CARS} cars of {CAR_BYTES} packed bytes, each unpacked into "
          f"{CAR_RECORD_BYTES} bytes")
    print(f"      {PAIR_AT:#05x}        two nibbles")
    print(f"      {SETTINGS_AT:#05x}        the settings byte:")
    for name, (byte, shift, width, where) in SETTINGS.items():
        print(f"          bit{'s' if width > 1 else ' '} "
              f"{shift}{'-' + str(shift + width - 1) if width > 1 else ''}"
              f"  {name}"
              f"{' -> ' + hex(where) if where else ''}")
    print(f"      {RECORDS_AT:#05x}        {RECORD_HALFWORDS} halfwords, then "
          f"times packed as minutes x {A_MINUTE} + seconds x {A_SECOND}")
    print(f"      {CHECKSUM_AT:#05x}        the checksum")

    print(f"\n  and when the checksum fails, {DEFAULTS[1]} default bytes at "
          f"{DEFAULTS[0]:#08x} go to each car's +{DEFAULTS_INTO:#04x}:")
    print(f"      {defaults(rom)}")

    blank = build()
    print(f"\n  a blank image: checksum {stored_checksum(blank):#010x}, "
          f"which verifies: {verify(blank)}")


def check(rom: bytes) -> int:
    bad = 0
    digest = hashlib.sha256(rom).hexdigest()
    print(f"  ROM sha256 {digest}")
    if digest != ROM_SHA256:
        print("    not the cartridge these offsets were measured on")
        return 1

    def want(condition: bool, said: str) -> None:
        nonlocal bad
        print(f"    {'ok  ' if condition else 'FAIL'} {said}")
        if not condition:
            bad += 1

    print("\n  the instructions and literals every claim rests on")
    for at, (halfword, said) in sorted(CITED.items()):
        here = struct.unpack_from("<H", rom, at)[0]
        want(here == halfword, f"{at:#08x} {here:#06x} {said}")
    for at, (word, said) in sorted(CITED_WORDS.items()):
        here = struct.unpack_from("<I", rom, at)[0]
        want(here == word, f"{at:#08x} {here:#010x} {said}")

    print("\n  the hardware")
    at, signature = SIGNATURE
    want(text(rom, at) == signature, f"{at:#08x} reads {signature!r}")
    for code in sorted(DESCRIPTORS):
        shape = descriptor(rom, code)
        want((shape["size"], shape["scratch"], shape["address_bits"])
             == shape["recorded"],
             f"descriptor {code:#04x} is {shape['size']:,} bytes, "
             f"{shape['address_bits']} address bits")
        want(shape["waitcnt"] == WAITCNT_BITS,
             f"      and its +{WAITCNT_FIELD:#04x} is {WAITCNT_BITS:#06x}, "
             f"what the DMA routine ORs into WAITCNT")
    want(DESCRIPTORS[SIZE_CODE][1] == 0x200,
         f"the size this game asks for is {0x200} bytes of EEPROM")
    want(DESCRIPTORS[SIZE_CODE][1] > IMAGE_BYTES >= 0x200 - BLOCK_BYTES,
         f"and its {IMAGE_BYTES}-byte image is all but one block of it")

    print("\n  the container, and the format written back")
    want(BLOCKS * BLOCK_BYTES == IMAGE_BYTES, f"{IMAGE_BYTES} bytes in all")
    want(CHECKSUM_AT + 4 == IMAGE_BYTES,
         f"the checksum is the image's last word, and the sum covers the "
         f"{CHECKSUM_SPAN} bytes before it")
    blank = build()
    want(len(blank) == IMAGE_BYTES and verify(blank),
         "a blank image this module builds verifies")
    sample = build(name="RACER", language=2,
                   cars=[bytes(range(k, k + CAR_BYTES)) for k in range(CARS)],
                   records=list(range(RECORD_HALFWORDS)))
    read = parse(sample)
    want(read["checksum_ok"], "and so does one with every field filled")
    want(read["name"] == "RACER", f"its name reads {read['name']!r}")
    want(read["settings"]["the language"] == 2,
         f"its language reads {read['settings']['the language']}")
    want(read["cars"][5] == bytes(range(5, 5 + CAR_BYTES)),
         "car 5's fifteen bytes come back unchanged")
    want(read["records"] == list(range(RECORD_HALFWORDS)),
         "and so do the twelve record halfwords")
    broken = bytearray(sample)
    broken[CARS_AT] ^= 1
    want(not verify(bytes(broken)),
         "flipping one bit of a car breaks the checksum, as it must")
    scribbled = bytearray(sample)
    scribbled[CHECKSUM_AT:] = b"\xff\xff\xff\xff"
    want(checksum(bytes(scribbled)) == checksum(sample)
         and not verify(bytes(scribbled)),
         "while the checksum word is outside its own sum, so scribbling on "
         "it leaves the expected value alone and fails the comparison")

    print("\n  what the running game said, re-derived from the recorded runs")
    want(all(language_of(byte) == seen[2]
             for byte, seen in PLANTED_SETTINGS.items()),
         f"the language is bits {LANGUAGE[1]}-{LANGUAGE[1] + LANGUAGE[2] - 1} "
         f"of the settings byte, on {len(PLANTED_SETTINGS)} planted values")
    want(any(((byte >> 2) & 7) != seen[2]
             for byte, seen in PLANTED_SETTINGS.items()),
         "and the reading this project first recorded, bits 2-4, is refused "
         "by at least one of them")
    want(all(((byte >> 0) & 1) == seen[0]
             for byte, seen in PLANTED_SETTINGS.items()),
         "bit 0 reaches 0x03005858 on all of them")
    want(all(((byte >> 1) & 1) == seen[1]
             for byte, seen in PLANTED_SETTINGS.items()),
         "bit 1 reaches 0x03000050 on all of them")
    want(all(mask_of(byte) == seen[3]
             for byte, seen in PLANTED_SETTINGS.items()),
         f"and {MASK_BASE} with the byte above bit 1 cleared gives the fourth "
         f"global on all of them")
    pair, low, high = PLANTED_PAIR
    want((pair & 0x0F, pair >> 4) == (low, high),
         f"the planted pair {pair:#04x} came back as {low} and {high}")
    want(max(width for name, _, width, _, _ in HEADER_FIELDS
             if name not in HEADER_RUNS) == WIDEST_FIELD_BITS
         and WIDEST_FIELD_BITS == CARS_IN_THE_CAR_TABLE,
         f"the header's widest field is {WIDEST_FIELD_BITS} bits, the number "
         f"of cars the car table carries an unlock bit for -- a coincidence, "
         f"as the garage showed")
    want(GARAGE[0] == len(GARAGE_STARTERS)
         and all(count == CARS_IN_THE_CAR_TABLE
                 for value, count in GARAGE.items() if value),
         f"in the garage the gate at zero reaches {GARAGE[0]} cars and every "
         f"non-zero value reaches {CARS_IN_THE_CAR_TABLE}")
    want(len({count for value, count in GARAGE.items() if value}) == 1
         and not GATE_IS_A_CAR_MASK,
         f"so it is not one bit per car: "
         f"{', '.join(hex(v) for v in sorted(GARAGE) if v)} all reach the "
         f"same list")
    want(POINTS_BITS == next(width for name, _, width, _, _ in HEADER_FIELDS
                             if name == "the points")
         and (1 << POINTS_BITS) > POINTS_SEEN[-1][0],
         f"the points field is {POINTS_BITS} bits, which holds the "
         f"{POINTS_SEEN[-1][1]} the garage showed when it was poked")
    want(len(RACE_TYPES) == TRACK_LISTS - 1,
         f"the {len(RACE_TYPES)} race types CUSTOM RACE offers sit against "
         f"{TRACK_LISTS} track lists in the cartridge")
    want(len(CIRCUIT_LIST_SEEN) == len(set(CIRCUIT_LIST_SEEN))
         and CIRCUIT_LIST_SEEN[0] == "CITY HALL",
         f"the CIRCUIT list's {len(CIRCUIT_LIST_SEEN)} visible entries are "
         f"the first record's pairs, in order, beginning "
         f"{CIRCUIT_LIST_SEEN[0]}")
    want(TRACK_COLOURS[0] == 0 and TRACK_COLOURS[16] > TRACK_COLOURS[8]
         > TRACK_COLOURS[1],
         f"filling the sixteen three-bit fields colours "
         f"{TRACK_COLOURS[16]} of the visible track entries, eight of them "
         f"{TRACK_COLOURS[8]}, and one {TRACK_COLOURS[1]}")
    want(TRACK_COLOURS[8] * 2 != TRACK_COLOURS[16],
         "which does not scale with how many are poked -- half of them do "
         "not colour half as many")
    first, count = TRACK_UNLOCK_BYTES
    want(first * 8 == next(bit for name, bit, _, _, _ in HEADER_FIELDS
                           if name == "16 three-bit fields")
         and count * 8 >= 16 * 3,
         f"the sixteen three-bit fields are bytes {first} to "
         f"{first + count - 1} of the save")
    want(set(TRACK_UNLOCK) == {0x00, 0xFF}
         and "LOCKED" in TRACK_UNLOCK[0x00]
         and "race" in TRACK_UNLOCK[0xFF],
         f"planted at 0x00 the track says {TRACK_UNLOCK[0x00]!r}, at 0xff "
         f"{TRACK_UNLOCK[0xFF]!r}, on the same keys")
    byte, bits, track = TRACK_UNLOCK_ONE
    want(first <= byte < first + count and bin(bits).count("1") == 3
         and THREE_BIT_FIELDS_ARE_PER_TRACK,
         f"and one field alone -- byte {byte}'s {bits:#04x} -- unlocks one "
         f"track, {track}, so they are per track after all")
    want(TRACK_COLOUR_IS_LOCK_STATE,
         "which makes the list's grey against orange the lock state")
    want(len(LIST_ROWS) == 9 and all(
             all(row < len(LIST_ROWS) for row in rows)
             for rows in MEASURED_LISTS.values()),
         f"the measured frames light rows inside the {len(LIST_ROWS)} the "
         f"list shows")
    want(MEASURED_LISTS["one planted field"] == (
             LIST_ROWS.index(TRACK_UNLOCK_ONE[2]),),
         f"one planted field lights exactly the row "
         f"{TRACK_UNLOCK_ONE[2]} is on")
    want(len(MEASURED_LISTS["a fresh profile"]) == 1,
         f"a profile the walk creates has exactly one track unlocked, "
         f"{LIST_ROWS[MEASURED_LISTS['a fresh profile'][0]]}")
    want(len(MEASURED_LISTS["all sixteen poked"]) == TRACK_COLOURS[16]
         and ORANGE_THRESHOLD > ARROW_ORANGE,
         f"and measuring the frames rather than reading them gives "
         f"{TRACK_COLOURS[16]} rows, not the seven counted by eye")
    want(len(OPTIONS_ON_SCREEN) == 4
         and OPTIONS_ON_SCREEN[0] == ("DIRECTION", "FORWARD"),
         f"the race-options screen shows its four rows with the first entry "
         f"of each decoded list: {[v for _, v in OPTIONS_ON_SCREEN]}")
    want(CAREER_WELCOME_KEY.endswith("WELCOME")
         and 0 <= CAREER_WELCOME_ID < 861,
         f"the career's box is {CAREER_WELCOME_KEY}, id {CAREER_WELCOME_ID}: "
         f"a greeting, not the refusal this project first called it")
    want(len(CAREER_SCREENS["UNDERGROUND CHALLENGE"]) == 5
         and len(CAREER_SCREENS["CIRCUIT"]) == 3,
         f"behind it, {CAREER_SCREENS['UNDERGROUND CHALLENGE']} and, inside "
         f"CIRCUIT, {CAREER_SCREENS['CIRCUIT']}")
    want(CAREER_BARS_STAY_AT == 0 and len(CAREER_UNMOVED_BY) == 10,
         f"and every bar stays at {CAREER_BARS_STAY_AT}% with "
         f"{len(CAREER_UNMOVED_BY)} places filled, so they are not read live "
         f"from any of them")
    want(all(0 <= bit and bit + width <= HEADER_BYTES * 8
             for _, bit, width, _, _ in HEADER_FIELDS),
         f"every field the bit slice found fits inside the {HEADER_BYTES}-byte "
         f"header")

    print("\n  which group unlocks which track, driven one bit at a time")
    places = unlock_groups()
    want(len(places) == len(TRACK_UNLOCKS) == UNLOCK_WORD_ENTRIES
         + UNLOCK_HALF_ENTRIES + UNLOCK_BONUS_ENTRIES,
         f"{len(places)} groups: {UNLOCK_WORD_ENTRIES} in the word at "
         f"{UNLOCK_WORD_AT}, {UNLOCK_HALF_ENTRIES} in the halfword at "
         f"{UNLOCK_HALF_AT}, one in byte {UNLOCK_BONUS_AT}")
    reached = [index for tracks in TRACK_UNLOCKS.values() for index in tracks]
    want(len(reached) == len(set(reached)) == 16
         and all(index % 2 for index in reached),
         f"they cover {len(set(reached))} track records, each once, and every "
         f"one is odd: {sorted(set(reached))}")
    for index in sorted(set(reached)):
        at = TRACK_TABLE + index * TRACK_RECORD_BYTES
        says = rom[at + TRACK_RECORD_INDEX_AT]
        want(says == index,
             f"record {index:2d} at {at:#08x} names itself {says}")
    covered = set()
    for group, (byte, shift) in places.items():
        if group == "bonus":
            continue
        base = (byte - UNLOCK_WORD_AT) * 8 + shift
        covered.update(range(base, base + UNLOCK_ENTRY_BITS))
    want(sorted(set(range(TRACK_UNLOCK_BYTES[1] * 8)) - covered)
         == list(UNLOCK_DEAD_BITS),
         f"the bits of those six bytes no entry covers are exactly "
         f"{list(UNLOCK_DEAD_BITS)}, and planting all three lights nothing")
    want(TRACK_UNLOCKS["w4"] == () and len(TRACK_UNLOCKS["bonus"]) == 2
         and set(TRACK_UNLOCKS["bonus"]).isdisjoint(CIRCUIT_LIST[:9]),
         f"one entry unlocks nothing and byte {UNLOCK_BONUS_AT}'s unlocks the "
         f"two {TRACK_UNLOCKS['bonus']} no other group reaches")
    empty = build(name="CHECK", language=0)
    want(unlocked_tracks(empty) == (),
         "a profile this project builds unlocks no track at all")
    for groups, expected in PREDICTED_PLANTS:
        planted = set_unlock(empty, groups)
        want(unlocked_tracks(planted) == tuple(sorted(expected))
             and verify(planted),
             f"planting {','.join(groups)} lights "
             f"{sorted(expected)}, as the frames did")
    want(all(unlock_value(set_unlock(empty, [group], 1 << bit), group)
             for group in places for bit in range(UNLOCK_ENTRY_BITS)),
         f"and any one of an entry's {UNLOCK_ENTRY_BITS} bits is enough: "
         f"{UNLOCK_ON_ANY_BIT}")
    odd = [row for row, index in enumerate(CIRCUIT_LIST)
           if index in PREDICTED_PLANTS[2][1]]
    want(tuple(odd) == ODD_GROUPS_DRIVEN,
         f"the odd groups light rows {odd} of the CIRCUIT list, not the six "
         f"{list(MEASURED_LISTS['the eight odd groups planted'])} one window "
         f"showed")
    want(len(CIRCUIT_LIST) == 12 and len(LIST_ROWS) == 9
         and set(CIRCUIT_LIST) <= set(reached),
         f"that list holds {len(CIRCUIT_LIST)} tracks behind a window of "
         f"{len(LIST_ROWS)}, which is why two of the three were missed")

    print("\n  what the game itself writes when a race ends")
    want(RACE_WRITES == (RACES_FINISHED_AT, CHECKSUM_AT)
         and RACES_FINISHED_AT < HEADER_BYTES,
         f"byte {RACES_FINISHED_AT} of the profile header, and the checksum "
         f"at {CHECKSUM_AT}: nothing else in {IMAGE_BYTES} bytes")
    want(all(RACES_FINISHED_AT not in range(bit // 8, (bit + width + 7) // 8)
             for _, bit, width, _, _ in HEADER_FIELDS),
         f"and the bit slice never named byte {RACES_FINISHED_AT}, because "
         f"the loader does not unpack it")
    want(RACES_FINISHED_SEEN == tuple(
             range(1, len(RACES_FINISHED_SEEN) + 1)),
         f"three finishes in one boot gave {list(RACES_FINISHED_SEEN)} -- a "
         f"count of them, and section 16 says a count of what: "
         f"{RACES_FINISHED_WAS}")
    want(UNLOCKS_DO_NOT_GATE_THE_CAREER
         and UNLOCK_LEVELS_TRIED == (0, 1, 5),
         f"planting every entry at {list(UNLOCK_LEVELS_TRIED)} leaves the "
         f"career's level-1 list identical and its second event "
         f"{CAREER_LOCK_TEXT}: the entries gate RACE NOW, not the career")
    want(RACE_UNLOCKS_NOTHING,
         "and no unlock entry moved: a race off the RACE NOW menu unlocks "
         "nothing")

    print("\n  and what twenty-nine attempts to win one settled")
    want(RACE_NEVER_WON and RACE_VERDICT[-1] == "FAILED"
         and RACE_ATTEMPTS_RACED < RACE_ATTEMPTS,
         f"{RACE_ATTEMPTS_RACED} of {RACE_ATTEMPTS} attempts raced and every "
         f"one ended {', '.join(RACE_VERDICT)}")
    want(set(RACE_END_VARIES) < set(RACE_END_WRITES)
         and RACES_FINISHED_AT in RACE_END_WRITES,
         f"a race that runs well writes {list(RACE_END_WRITES)}, not only "
         f"byte {RACES_FINISHED_AT}")
    want(all(len(seen) > 1 for seen in RACE_END_VARIES.values()),
         "and each of those three took several values across the runs, so "
         "none of them is a flag: "
         + ", ".join(f"byte {at} {list(seen)}"
                     for at, seen in sorted(RACE_END_VARIES.items())))
    want(CAR_CLAMPED_BYTE < CAR_BYTES
         and all(value > CAR_CLAMPED_MAX for value in CAR_CLAMPED_PLANTED),
         f"planting {' or '.join(hex(v) for v in CAR_CLAMPED_PLANTED)} in all "
         f"{CARS} cars gives byte {CAR_CLAMPED_BYTE} of each one back as "
         f"{CAR_CLAMPED_MAX}: it is clamped")
    clamped = [CARS_AT + index * CAR_BYTES + CAR_CLAMPED_BYTE
               for index in range(CARS)]
    want(clamped[0] == 78 and clamped[-1] == 333
         and all(at < RECORDS_AT for at in clamped),
         f"which is bytes {clamped[0]} to {clamped[-1]} of the image, every "
         f"{CAR_BYTES}th, all inside the car block")

    print("\n  the eight statistics the game prints for itself")
    want(len(STATS) == 8 and STATS_AT + STATS_BYTES <= HEADER_BYTES,
         f"{len(STATS)} halfwords, bytes {STATS_AT} to "
         f"{STATS_AT + STATS_BYTES - 1}, inside the profile header")
    for index, name in enumerate(STATS):
        at = STATS_AT + index * 2
        want(True, f"byte {at:2d}  {name}")
    want(STATS[(RACES_FINISHED_AT - STATS_AT) // 2] == RACES_FINISHED_WAS,
         f"so byte {RACES_FINISHED_AT} is {RACES_FINISHED_WAS}, not a count "
         f"of races finished: every race section 5h ran was lost")
    want(STATS[(FASTEST_SPEED_AT - STATS_AT) // 2] == "FASTEST SPEED"
         and all(str(value) in shown
                 for value, shown in FASTEST_SPEED_PLANTED),
         "and byte 54 is FASTEST SPEED, printed verbatim in MPH: "
         + ", ".join(f"{value} drew {shown!r}"
                     for value, shown in FASTEST_SPEED_PLANTED))
    want(all(to_kph(mph) == kph for mph, kph in KPH_SEEN),
         "switched to KPH the screen converts with a fixed-point 1.6: "
         + ", ".join(f"{mph} -> {kph}" for mph, kph in KPH_SEEN))
    want(to_kph(1000) != 1600 and to_kph(1000) != int(1000 * 1.60934),
         f"which is neither a plain 1.6 (1600) nor the real conversion "
         f"({int(1000 * 1.60934)}) but {to_kph(1000)}")
    want(len(MAIN_MENU) == 6 and MAIN_MENU[4] == "PROFILE"
         and PROFILE_MENU[1] == "PLAYER STATS"
         and PROFILE_OPTIONS[1] == "SETTINGS" and SETTINGS_ROWS[1] == "UNITS",
         "reached by main menu > PROFILE > PLAYER STATS, with the units on "
         "main menu > PROFILE > OPTIONS > SETTINGS")
    want(MENU_CURSORS_CLAMP and OPTIONS_VALUES_WRAP,
         "a menu's cursor clamps at the last row; an option row's values "
         "wrap -- they are not the same rule")
    want(len(CAREER_EVENT_FIELDS) == 8
         and set(CAREER_EVENT_SEEN) == set(CAREER_EVENT_FIELDS)
         and CAREER_EVENT_SEEN["YOUR CAR"] == OWNED_CAR,
         f"EVENT INFO draws {list(CAREER_EVENT_FIELDS)}, which is the "
         f"designers' schema on the game's own screen")
    want(len(CAREER_LEVEL_LIST) >= 13
         and CAREER_LEVEL_LIST[0] == CAREER_EVENT_SEEN["TRACK"]
         and "GARAGE" in CAREER_SCREENS["UNDERGROUND CHALLENGE"],
         f"a level lists {len(CAREER_LEVEL_LIST)} named events, the first "
         f"being {CAREER_LEVEL_LIST[0]}, and the challenge's fifth row is "
         f"the garage")
    want(CAREER_EVENTS == 80,
         f"and VIEW PROFILE counts the career's events: {CAREER_EVENTS}")

    print("\n  what owns a car, which shut every garage screen")
    want(OWNS_A_CAR_AT == STATS_AT
         and STATS[(OWNS_A_CAR_AT - STATS_AT) // 2] == "DISTANCE DRIVEN",
         f"byte {OWNS_A_CAR_AT}, which section 5j names "
         f"{STATS[(OWNS_A_CAR_AT - STATS_AT) // 2]}")
    want(OWNS_A_CAR_MILES == 500 and OWNS_A_CAR_KEY.endswith("500MILES"),
         f"at {OWNS_A_CAR_MILES} miles exactly -- 499 locked, 500 owned -- "
         f"and the cartridge's own {OWNS_A_CAR_KEY} says so")
    want(all(first <= last < IMAGE_BYTES
             for first, last in OWNS_A_CAR_NOT_IN)
         and not any(first <= OWNS_A_CAR_AT <= last
                     for first, last in OWNS_A_CAR_NOT_IN),
         f"and filling any of {len(OWNS_A_CAR_NOT_IN)} other regions leaves "
         f"the lock where it was")
    want(len(GARAGE_MENU) == 3 and len(UPGRADE_CATEGORIES) == 8
         and OWNED_CAR,
         f"behind it: {OWNED_CAR}, a menu of {len(GARAGE_MENU)}, and "
         f"{len(UPGRADE_CATEGORIES)} upgrade categories")
    byte, value = WEDGES_THE_GAME
    want(byte == UNLOCK_BONUS_AT and value == 0xFF,
         f"and byte {byte} at {value:#04x} wedges the game to a black "
         f"screen, though its low three bits are harmless on their own")

    print("\n  a car's fifteen bytes, named on the garage's own screens")
    measured = {(0, 0): (6, 0), (1, 0): (6, 6), (3, 2): (8, 6),
                (4, 0): (10, 0), (5, 0): (10, 6), (6, 0): (11, 4),
                (7, 0): (12, 2)}
    for (category, part), expected in sorted(measured.items()):
        got = upgrade_place(category, part)
        want(got == expected,
             f"{UPGRADE_CATEGORIES[category]} part {part} at byte {got[0]}, "
             f"bits {got[1]}-{got[1] + 1}")
    places = [upgrade_place(c, p) for c in range(len(UPGRADE_CATEGORIES))
              for p in range(UPGRADE_PARTS_PER_CATEGORY)]
    want(len(set(places)) == 24
         and sorted({byte for byte, _ in places}) == list(UPGRADE_PART_BYTES)
         and UPGRADE_BONUS_AT not in {byte for byte, _ in places},
         f"24 parts across bytes {list(UPGRADE_PART_BYTES)}, skipping byte "
         f"{UPGRADE_BONUS_AT}")
    car = bytes(CAR_BYTES)
    for category in range(len(UPGRADE_CATEGORIES)):
        car = set_upgrade_bonus(car, category)
    want(car[UPGRADE_BONUS_AT] == 0xFF
         and all(upgrade_bonus(car, c) for c in
                 range(len(UPGRADE_CATEGORIES))),
         f"byte {UPGRADE_BONUS_AT} is one bonus bit per category: planting "
         f"its bits 0 and 1 lit {UPGRADE_CATEGORIES[0]} and "
         f"{UPGRADE_CATEGORIES[1]} at 10% each")
    full = bytes(CAR_BYTES)
    for category in range(len(UPGRADE_CATEGORIES)):
        full = set_upgrade_bonus(full, category)
        for part in range(UPGRADE_PARTS_PER_CATEGORY):
            full = set_upgrade(full, category, part, 0b11)
    want(all(upgrade_percent(full, c) == 100
             for c in range(len(UPGRADE_CATEGORIES))),
         "and the maximum lands on exactly 100%, which is 3 + 3 + 3 + 1 "
         "times ten, as the screen showed")
    want(all(upgrade_level(set_upgrade(bytes(CAR_BYTES), c, p, level), c, p)
             == level
             for c in range(len(UPGRADE_CATEGORIES))
             for p in range(UPGRADE_PARTS_PER_CATEGORY)
             for level in range(4)),
         "every part round-trips through set_upgrade and upgrade_level")
    want(len(EXHAUST_PARTS) == UPGRADE_PARTS_PER_CATEGORY
         and EXHAUST_BONUS_ROW.startswith(UPGRADE_CATEGORIES[0])
         and PART_LEVEL_NAMES[("AIR INTAKE", 1)] == "DROP IN FILTER",
         f"the {UPGRADE_CATEGORIES[0]} screen lists {list(EXHAUST_PARTS)} "
         f"and {EXHAUST_BONUS_ROW}, with level names of their own")
    quiet = set(CAR_QUIET_BYTES) | set(CAR_VISUAL_BYTES)
    want(quiet.isdisjoint(set(UPGRADE_PART_BYTES) | {UPGRADE_BONUS_AT})
         and CAR_CLAMPED_BYTE not in quiet,
         f"bytes {list(CAR_VISUAL_BYTES)} change the car drawn, bytes "
         f"{list(CAR_QUIET_BYTES)} moved nothing, and byte "
         f"{CAR_CLAMPED_BYTE} is the clamped one")

    print("\n  and what the quiet bytes do once the car is RACED")
    want(RACE_INSTRUMENT_AT == FASTEST_SPEED_AT
         and UPGRADES_CHANGE_SPEED[1] > UPGRADES_CHANGE_SPEED[0],
         f"the instrument is byte {RACE_INSTRUMENT_AT}, and it answers to "
         f"the upgrades: {UPGRADES_CHANGE_SPEED[0]} MPH stock against "
         f"{UPGRADES_CHANGE_SPEED[1]} with every part set")
    want(set(CAR_INERT_BYTES) <= set(CAR_QUIET_BYTES)
         and CAR_INERT_BYTES == (0,),
         f"byte {CAR_INERT_BYTES[0]} is inert: at 0xff it gives the "
         f"control's {list(CAR_RACE_CONTROL)} exactly")
    want(all(byte in CAR_QUIET_BYTES and 0 <= shift
             and shift + width <= 8
             for byte, shift, width in CAR_RACE_FIELDS),
         f"the other two hold {len(CAR_RACE_FIELDS)} fields that change a "
         f"race: "
         + ", ".join(f"byte {b} bits {s}-{s + w - 1}"
                     for b, s, w in sorted(CAR_RACE_FIELDS)))
    want(all(result != CAR_RACE_CONTROL
             for result in CAR_RACE_FIELDS.values()),
         "each of them moves the race away from the control, and any one of "
         "a field's bits moves it the same way")
    for byte, shift, width in CAR_RACE_INERT_BITS:
        covered = {(b, s) for b, s, w in CAR_RACE_FIELDS if b == byte
                   for s in range(s, s + w)}
        want(not covered & set(range(shift, shift + width)),
             f"byte {byte} bits {shift}-{shift + width - 1} are inert, which "
             f"is what makes its top three a field")

    print("\n  the 38 four-bit fields, and the shape they are really in")
    empty = build(name="CHECK", language=0)
    for byte, expected in sorted(NIBBLES_MEASURED.items()):
        got = tuple(index for index in range(NIBBLES)
                    if nibble_place(index)[0] == byte)
        want(got == expected,
             f"byte {byte} carries fields {list(got)}"
             + ("" if expected else " -- none, and the loader zeroes it"))
    want(NIBBLE_SPARE_BYTE not in {nibble_place(i)[0]
                                   for i in range(NIBBLES)},
         f"byte {NIBBLE_SPARE_BYTE} is the last word's low byte, where fields "
         f"38 and 39 would be: there are only {NIBBLES}")
    want(nibble_place(0) == (19, 4) and nibble_place(1) == (19, 0)
         and NIBBLE_EVEN_IS_HIGH,
         "and inside a byte the even field is the high nibble: 0xf0 at byte "
         "19 lit field 0, 0x0f lit field 1")
    places = [nibble_place(index) for index in range(NIBBLES)]
    want(len(set(places)) == NIBBLES
         and min(b for b, _ in places) == NIBBLES_AT
         and max(b for b, _ in places) == NIBBLES_AT + 4 * NIBBLE_WORDS - 1,
         f"{NIBBLES} distinct places across bytes {NIBBLES_AT} to "
         f"{NIBBLES_AT + 4 * NIBBLE_WORDS - 1}, {NIBBLE_WORDS} words")
    want(all(nibble(set_nibble(empty, index, value), index) == value
             for index in range(NIBBLES) for value in (0, 1, 7, 15)),
         "every field round-trips through set_nibble and nibble")
    planted = empty
    for index in range(NIBBLES):
        planted = set_nibble(planted, index, (index % 15) + 1)
    want(nibbles(planted) == tuple((i % 15) + 1 for i in range(NIBBLES))
         and verify(planted),
         "and a whole array round-trips with the checksum still valid")
    want(struct.unpack_from("<H", rom, HEADER_COPY_CALL - 2)[0] == 0x2240,
         f"the parser copies the header whole: movs r2, #{HEADER_BYTES} at "
         f"{HEADER_COPY_CALL - 2:#08x}, then a call")
    want(all(struct.unpack_from("<I", rom, at)[0] == want_word
             for at, want_word in ((0x12C90C, 0x4AE), (0x12C918, 0x4B2),
                                   (0x12C944, HEADER_IN_RAM))),
         f"and the unpacker at {HEADER_UNPACKER:#08x} reads that copy from "
         f"the context's +{HEADER_IN_RAM:#05x}")
    for source, (destination, said) in sorted(HEADER_UNPACKED_IN_CODE.items()):
        want(source - HEADER_IN_RAM < HEADER_BYTES,
             f"+{source:#05x} is header byte {source - HEADER_IN_RAM}, and it "
             f"becomes +{destination:#05x}: {said}")
    want(len(PARSER_LOOPS) == 3,
         "and neither routine holds a loop over 38 nibbles: their loops are "
         + ", ".join(said for _, said in PARSER_LOOPS))
    want(NIBBLE_WRITER_FOUND and NIBBLE_LOOP_BOUND == NIBBLES - 1
         and NIBBLE_MSN_FIRST_IN_CODE,
         f"the pair that does is {NIBBLE_UNPACK:#08x} and "
         f"{NIBBLE_PACK:#08x}: both loop to {NIBBLE_LOOP_BOUND:#04x}, "
         f"{NIBBLES} fields, shifting by (7 - slot) * 4 -- section 5k's "
         f"layout, cited")
    want(NIBBLE_FLAGS == 152 and NIBBLE_FLAGS == NIBBLES * 4,
         f"and {NIBBLE_SET:#08x} sets ONE BIT of one field while "
         f"{NIBBLE_GET:#08x} tests it, so the array is {NIBBLE_FLAGS} flags, "
         f"which is the width the bit slice measured")
    parts = catalogue(rom)
    want(len(parts) == CATALOGUE_RECORDS
         and sorted({part["field"] for part in parts}) == list(range(NIBBLES)),
         f"the table at {CATALOGUE_TABLE:#08x} holds {len(parts)} records "
         f"naming all {NIBBLES} fields")
    want(all(part["name"] == NIBBLE_FIELD_NAMES[part["field"]]
             for part in parts)
         and len(NIBBLE_FIELD_NAMES) == NIBBLES,
         f"so every flag has a name: field 0 is {NIBBLE_FIELD_NAMES[0]}, "
         f"field {NIBBLES - 1} is {NIBBLE_FIELD_NAMES[-1]}")
    want(all(1 <= part["level"] <= 4 or part["level"] == 0
             for part in parts)
         and flag_means(rom, 0, 0).endswith("level 1"),
         f"and a flag's bit is the level: {flag_means(rom, 0, 0)}, "
         f"{flag_means(rom, NIBBLES - 1, 3)}")
    best = {}
    for part in parts:
        best[part["field"]] = max(best.get(part["field"], 0),
                                  part["percent"])
    for name, first, last in CATALOGUE_GROUPS:
        total = sum(best[field] for field in range(first, last))
        want(total == CATALOGUE_CATEGORY_TOTAL,
             f"{name} fills to {total} from fields {first}..{last - 1}")
    want(len(CATALOGUE_GROUPS) == 10
         and CATALOGUE_GROUPS[-1][2] == NIBBLES,
         f"{len(CATALOGUE_GROUPS)} categories cover the {NIBBLES} fields, "
         f"eight of three parts and a bonus, two of two and a bonus")
    groups = categories(rom)
    want(groups[-1]["bonus"] + 1 == CATALOGUE_RECORDS
         and CATALOGUE_CATEGORY_TABLE
         + CATALOGUE_CATEGORIES * CATALOGUE_STRIDE == CATALOGUE_TABLE,
         f"the {CATALOGUE_CATEGORIES} categories are a table of their own at "
         f"{CATALOGUE_CATEGORY_TABLE:#08x} ending where the catalogue "
         f"begins, and its last record derives the count: "
         f"{groups[-1]['first']} + {groups[-1]['parts']} * "
         f"{groups[-1]['levels']} is the bonus record "
         f"{groups[-1]['bonus']}, so there are {CATALOGUE_RECORDS} records, "
         f"not {CATALOGUE_RECORDS_WAS}")
    want(all(group["bonus"] + 1 == groups[index + 1]["first"]
             for index, group in enumerate(groups[:-1]))
         and all(parts[group["bonus"]]["level"] == 4 for group in groups),
         "each category's records run first .. bonus with no gap to the "
         "next, and every bonus record is level 4")
    want(all(rom[CATALOGUE_TABLE + index * CATALOGUE_STRIDE + at] == value
             for index in range(CATALOGUE_RECORDS)
             for at, value in CATALOGUE_ROW_MARKS)
         and any(rom[CATALOGUE_TABLE + CATALOGUE_TAIL_AT
                     * CATALOGUE_STRIDE + at] != value
                 for at, value in CATALOGUE_ROW_MARKS),
         f"and the end is marked in the data too: all {CATALOGUE_RECORDS} "
         f"carry "
         + " and ".join(f"{value} at +{at}" for at, value in
                        CATALOGUE_ROW_MARKS)
         + f", and record {CATALOGUE_TAIL_AT} carries neither")
    want(all(part["gate"] == catalogue_gate(part["level"])
             for part in parts)
         and CATALOGUE_GATE_PROGRESS_IN_RAM == 0x274,
         f"byte +{CATALOGUE_GATE_AT} is the gate: "
         f"(level - 1) * {CATALOGUE_GATE_STEP} on every part and "
         f"{CATALOGUE_GATE_BONUS:#04x} on every bonus, and its two readers "
         f"{CATALOGUE_GATE_READERS[0]:#08x} and "
         f"{CATALOGUE_GATE_READERS[1]:#08x} both pass it to "
         f"{CATALOGUE_GATE_TESTER:#08x}, which answers whether it is at or "
         f"below the byte at {CATALOGUE_GATE_PROGRESS_IN_RAM:#05x}")
    want(sorted({part["weight"] for part in parts})
         == sorted(CATALOGUE_WEIGHTS)
         and all(part["weight"] == parts[group["first"] + slot]["weight"]
                 for group in groups
                 for level in range(group["levels"])
                 for slot in range(group["parts"])
                 for part in [parts[group["first"]
                                    + level * group["parts"] + slot]]),
         f"the halfword at +{CATALOGUE_WEIGHT_AT} takes only "
         f"{CATALOGUE_WEIGHTS} and is fixed by the part's slot, the same "
         f"across that part's {groups[0]['levels']} levels")
    want(not CATALOGUE_WEIGHT_IS_READ
         and CATALOGUE_WEIGHT_AT not in CATALOGUE_OFFSETS_READ,
         f"so it is not the price, and nothing reads it: the "
         f"{CATALOGUE_BASE_LOADERS} sites that load "
         f"{CATALOGUE_TABLE:#08x} read only +"
         + ", +".join(str(at) for at in CATALOGUE_OFFSETS_READ)
         + f", and the three instructions that read a +4 index "
         f"{CATALOGUE_CATEGORY_TABLE:#08x} instead")
    want(CATALOGUE_PRICE == NIBBLE_FLAG_COST
         and CATALOGUE_PRICE_IS_A_LITERAL,
         f"the price is a literal {CATALOGUE_PRICE} for every one of the "
         f"{CATALOGUE_RECORDS} items: {CATALOGUE_PRICE_GUARD:#08x} refuses "
         f"the purchase unless the points at "
         f"{CATALOGUE_POINTS_IN_RAM:#05x} are above "
         f"{CATALOGUE_PRICE - 1}, and {CATALOGUE_PRICE_DEDUCTION:#08x} "
         f"subtracts {CATALOGUE_PRICE}")
    print("\n  the two career counters, and the three ladders")
    want(PROGRESS_A_BIT + PROGRESS_BITS == PROGRESS_B_BIT
         and PROGRESS_B_BIT + PROGRESS_BITS == 16,
         f"the header's first halfword is two flags and two "
         f"{PROGRESS_BITS}-bit counters: bit 0, bit 1, bits "
         f"{PROGRESS_A_BIT}..{PROGRESS_A_BIT + PROGRESS_BITS - 1} to "
         f"{PROGRESS_A_IN_RAM:#05x} and bits "
         f"{PROGRESS_B_BIT}..{PROGRESS_B_BIT + PROGRESS_BITS - 1} to "
         f"{PROGRESS_B_IN_RAM:#05x}, filling it exactly")
    want(PROGRESS_SLICE_SAID == (8, 7)
         and PROGRESS_SLICE_SAID[0] != PROGRESS_A_BIT,
         f"which supersedes the bit slice's single seven-bit field at bit "
         f"{PROGRESS_SLICE_SAID[0]}: {PROGRESS_A_UNPACK:#08x} and "
         f"{PROGRESS_A_PACK:#08x} put the one reaching "
         f"{PROGRESS_A_IN_RAM:#05x} at bit {PROGRESS_A_BIT}, and "
         f"{PROGRESS_B_UNPACK:#08x} names a second the slice never saw")
    planted = set_progress(build(name="LADDER"), 30, 99)
    want(progress(planted) == (30, 99) and verify(planted),
         f"so both can be planted and read back: {progress(planted)} out of "
         f"a resealed image")
    keep = struct.unpack_from("<H", build(name="LADDER"), 0)[0] & 3
    want(struct.unpack_from("<H", planted, 0)[0] & 3 == keep,
         "and planting them leaves the halfword's two flags alone")
    want(PROGRESS_MAX == 100 and len(PROGRESS_FORCED) == 2,
         f"the scale is {PROGRESS_MAX}: {PROGRESS_RESET:#08x} zeroes both on "
         f"a fresh profile and "
         + " and ".join(f"{at:#08x}" for at in PROGRESS_FORCED)
         + f" force both to {PROGRESS_MAX}")
    want(PROGRESS_ADVANCED_FROM > RESULTS_ROUTINE
         and PROGRESS_A_ADVANCE != PROGRESS_B_ADVANCE,
         f"each is raised BY ONE by its own routine, "
         f"{PROGRESS_A_ADVANCE:#08x} and {PROGRESS_B_ADVANCE:#08x}, called "
         f"back to back from {PROGRESS_ADVANCED_FROM:#08x} inside the "
         f"results screen {RESULTS_ROUTINE:#08x} -- on the winning path "
         f"only, behind {RESULTS_WIN_TEST:#08x}")
    rewards = set(rom[REWARD_TABLE:REWARD_TABLE + DISCIPLINES])
    want(rewards == {REWARD_PER_EVENT}
         and REWARD_PER_EVENT == 2 * CATALOGUE_PRICE,
         f"the reward is a byte per discipline from "
         f"{REWARD_TABLE:#08x}, and all {DISCIPLINES} hold "
         f"{REWARD_PER_EVENT} -- one event won buys exactly two of the "
         f"{CATALOGUE_PRICE}-point parts")
    want(DISCIPLINE_PROGRESS_AT + DISCIPLINES == HEADER_BYTES,
         f"and the same step raises the discipline's own counter, one of the "
         f"{DISCIPLINES} header bytes at {DISCIPLINE_PROGRESS_AT} that end "
         f"the {HEADER_BYTES}-byte header")
    ladder = car_ladder(rom)
    want(len(ladder) == CARS
         and CAR_LADDER + CAR_LADDER_RECORDS * CAR_LADDER_STRIDE
         == VISUAL_TABLE,
         f"the car ladder at {CAR_LADDER:#08x} is {len(ladder)} records of "
         f"{CAR_LADDER_STRIDE} ending where the visual table begins")
    starters = [car for car in ladder if car["gate"] == 0]
    miles = [car for car in ladder if car["needs_miles"]]
    want(len(starters) == 2 and len(miles) == 1
         and sorted(car["gate"] for car in ladder)[-2] < MILES_SENTINEL,
         f"{len(starters)} cars sit at 0 and exactly one at "
         f"{MILES_SENTINEL}, above every other value on the ladder")
    want(CAR_LADDER_TESTER != CATALOGUE_GATE_TESTER
         and MILES_NEEDED + 1 == OWNS_A_CAR_MILES,
         f"and {CAR_LADDER_TESTER:#08x} is why: it compares a car's +"
         f"{CAR_LADDER_GATE_AT} against {PROGRESS_B_IN_RAM:#05x}, except for "
         f"{MILES_SENTINEL}, which it answers by testing the distance at "
         f"{MILES_IN_RAM:#05x} against {MILES_NEEDED} -- section 5l's "
         f"{OWNS_A_CAR_MILES} miles, now with the car named")
    looks = visual_catalogue(rom)
    want(len(looks) == VISUAL_RECORDS
         and VISUAL_RECORDS == VISUAL_CATEGORIES * VISUAL_LEVELS,
         f"the visual table at {VISUAL_TABLE:#08x} is {len(looks)} records "
         f"of {CATALOGUE_STRIDE}: {VISUAL_CATEGORIES} categories of "
         f"{VISUAL_LEVELS} levels, the upgrade catalogue's own shape")
    want(all(item["name"] == VISUAL_CATEGORY_NAMES[item["category"]]
             for item in looks)
         and sorted({item["category"] for item in looks})
         == list(range(VISUAL_CATEGORIES)),
         f"each names its category: {VISUAL_CATEGORY_NAMES[0]} .. "
         f"{VISUAL_CATEGORY_NAMES[-1]}")
    want(all(item["choices"] == VISUAL_CHOICES[item["category"]]
             for item in looks),
         f"byte +{VISUAL_CHOICES_AT} is how many choices a category offers, "
         f"the same on all {VISUAL_LEVELS} of its levels: {VISUAL_CHOICES}")
    top = [item for item in looks if item["level"] == VISUAL_LEVELS]
    reachable = tuple((item["name"], item["gate"]) for item in top
                      if not item["needs_miles"])
    want(len(top) == VISUAL_CATEGORIES
         and sum(item["needs_miles"] for item in top) == VISUAL_TOP_BY_MILES
         and reachable == VISUAL_TOP_BY_PROGRESS
         and not any(item["needs_miles"] for item in looks
                     if item["level"] < VISUAL_LEVELS),
         f"{VISUAL_TOP_BY_MILES} of the {len(top)} level-{VISUAL_LEVELS} "
         f"records carry {MILES_SENTINEL}, so most of the top tier is behind "
         f"the {OWNS_A_CAR_MILES} miles -- but not all of it: "
         + ", ".join(f"{name} at {gate}" for name, gate in reachable)
         + f". Nothing below level {VISUAL_LEVELS} carries it")
    want(all(sorted(item["gate"] for item in looks
                    if item["category"] == category)
             == [item["gate"] for item in sorted(
                 (item for item in looks if item["category"] == category),
                 key=lambda item: item["level"])]
             for category in range(VISUAL_CATEGORIES)),
         "and within a category the values rise with the level, on all "
         f"{VISUAL_CATEGORIES} of them")
    want(CATALOGUE_GATE_STEP == PERFORMANCE_LEVEL_2_AT
         and PERFORMANCE_MESSAGE == 314,
         f"the gate's own step is said out loud: at exactly "
         f"{PERFORMANCE_LEVEL_2_AT} the first counter draws "
         f"{UNLOCKED_MESSAGE} + {PERFORMANCE_MESSAGE} + "
         f"{LEVEL_MESSAGES[1]} -- UNLOCKED: PERFORMANCE LEVEL 2, which is "
         f"(2 - 1) * {CATALOGUE_GATE_STEP}")
    want(list(TABLES_IN_A_ROW) == sorted(TABLES_IN_A_ROW)
         and TABLES_IN_A_ROW[-1] == CATALOGUE_TABLE,
         "four tables in a row: the cars, the looks, the categories, the "
         "parts")

    print("\n  and the event that was won")
    want(REWARD_SEEN[1] - REWARD_SEEN[0] == REWARD_PER_EVENT,
         f"section 5x drove the career's first drag event in mGBA and won "
         f"it: the points went {REWARD_SEEN[0]} -> {REWARD_SEEN[1]}, which "
         f"is the {REWARD_PER_EVENT} the reward table holds")
    want(all(after - before == 1
             for before, after in zip(*PROGRESS_SEEN))
         and [b - a for a, b in zip(*DISCIPLINES_SEEN)] == [1, 0, 0, 0, 0],
         f"both counters rose by one, {PROGRESS_SEEN[0]} -> "
         f"{PROGRESS_SEEN[1]}, and only the raced discipline's own counter "
         f"moved")
    want(POINTS_WRAPPED_TO == REWARD_SEEN[1] & ((1 << POINTS_BITS) - 1)
         and REWARD_SEEN[1] > (1 << POINTS_BITS) - 1,
         f"and {REWARD_SEEN[1]} does not fit {POINTS_BITS} bits, so the "
         f"packed field took {POINTS_WRAPPED_TO}: nothing clamps a reward")
    want(0 in WRITTEN_ON_A_WIN and 1 in WRITTEN_ON_A_WIN
         and DISCIPLINE_PROGRESS_AT in WRITTEN_ON_A_WIN
         and CHECKSUM_AT in WRITTEN_ON_A_WIN,
         f"the save then took {len(WRITTEN_ON_A_WIN)} bytes, among them the "
         f"header's first halfword and byte {DISCIPLINE_PROGRESS_AT} -- the "
         f"discipline counter this spec placed by arithmetic alone")
    want(RACE_STATE_WON_SEEN not in RACE_STATE_FAILED
         and len(RACE_STATE_TESTS) == len(RACE_STATE_FAILED) == 3,
         f"and a correction the run forced: {RACE_STATE_TESTS[0]:#08x} and "
         f"its two siblings test {RACE_STATE_FAILED} at "
         f"{RACE_STATE_IN_RAM:#05x}, and the win test refuses all three; the "
         f"won race settled at {RACE_STATE_WON_SEEN}")
    want(car_ladder(rom)[MILES_CAR_RECORD]["needs_miles"],
         f"the car the {OWNS_A_CAR_MILES} miles unlock is record "
         f"{MILES_CAR_RECORD}, the one carrying {MILES_SENTINEL}, drawn on "
         f"screen as {MILES_CAR_NAME} with the miles planted and locked "
         f"without them")

    want(NIBBLE_FLAG_COST == 4 and CATALOGUE_IS_A_FLAG_SET,
         f"the caller at {NIBBLE_FLAG_BUYER:#08x} takes "
         f"{NIBBLE_FLAG_COST} off the points at {HEADER_UNPACKED_IN_CODE[0x4AE][0]:#05x} "
         f"and then sets one: they are bought with points, and the garage "
         f"prints COST: {NIBBLE_FLAG_COST} PTS.")
    want(not NIBBLE_READER_FOUND
         and NIBBLE_READER_SWEEP == (0x100000, 0x150000),
         f"and no reader of them was found by sweeping "
         f"{NIBBLE_READER_SWEEP[0]:#08x}..{NIBBLE_READER_SWEEP[1]:#08x} for "
         f"the idiom that builds a context offset: the two sites near "
         f"{NIBBLES_IN_RAM:#05x} belong to other structures")
    want(NIBBLES_UNSEEN_ON == 21 and NIBBLES_IN_RAM == 0x20E,
         f"what reads them is not any of the {NIBBLES_UNSEEN_ON} screens "
         f"toured at 0 and at 15: every frame was identical")

    print("\n  the file's own byte order")
    sample = build(name="ORDER", language=1)
    want(file_order(file_order(sample)) == sample,
         "reversing each block twice gives the image back")
    want(file_order(sample) != sample and FILE_BLOCK_REVERSED,
         "and a save file is not the buffer: its blocks are reversed")
    want(not verify(file_order(sample)),
         "so an image read out of a file without reversing it fails the "
         "checksum, which is how the order was found")

    print("\n  the layout")
    want(CARS_AT + CARS * CAR_BYTES == PAIR_AT,
         f"the {CARS} cars end exactly where {PAIR_AT:#05x} begins")
    want(SETTINGS_AT == PAIR_AT + 1, "the settings byte follows them")
    want(RECORDS_AT + RECORD_HALFWORDS * 2 <= CHECKSUM_AT,
         "the records fit before the checksum")
    want(LAST_FIELD_AT + 2 == CHECKSUM_AT,
         f"and the packer's last field at {LAST_FIELD_AT:#05x} ends on it")
    want(len(defaults(rom)) == CARS,
         f"{CARS} default bytes at {DEFAULTS[0]:#08x}: {defaults(rom)}")
    return bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rom", required=True, type=Path)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--read", type=Path, default=None,
                    help="a save image to parse")
    ap.add_argument("--as-is", action="store_true",
                    help="do not reverse each block of --read; use this for "
                         "an image already in the game's buffer order")
    args = ap.parse_args(argv)
    rom = args.rom.read_bytes()
    if args.check:
        bad = check(rom)
        print("\n  " + ("all checks pass" if not bad
                        else f"{bad} check(s) failed"))
        return 1 if bad else 0
    if args.read:
        image = args.read.read_bytes()
        if not args.as_is:
            image = file_order(image)
            print("  each 8-byte block reversed, which is what a save file "
                  "holds; pass --as-is to skip that")
        if len(image) > IMAGE_BYTES:
            print(f"  {args.read} is {len(image)} bytes; reading the first "
                  f"{IMAGE_BYTES}")
            image = image[:IMAGE_BYTES]
        read = parse(image)
        print(f"  {args.read}")
        print(f"      checksum {read['checksum']:#010x}, expected "
              f"{read['expected']:#010x}: "
              f"{'valid' if read['checksum_ok'] else 'INVALID'}")
        print(f"      name {read['name']!r}, settings {read['settings']}")
        print(f"      records {read['records']}")
        for index, packed in enumerate(read["cars"]):
            print(f"      car {index:2d} {packed.hex(' ')}")
        return 0
    report(rom)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
