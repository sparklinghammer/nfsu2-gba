"""The sound-effect side of the engine: the bank, its directory and its sounds.

The cartridge carries a sound-effect API, a directory of thirty sounds and
237,027 bytes of waveform for them. This tool reads all of it out of the ROM,
extracts the sounds, and records the measurements made of them.

**Corrected: the game does play them** (audio spec, section 102). This tool
long said it never asks for one. The race it was measured in was the one of
the title's film, which asks for none. ``probe_effects_volume.py`` and
``probe_minigame_sounds.py`` measure the effects at the usual setting. What is
said below of a silent game holds for those two captures only.

**The path.** A dispatcher at ``0x080FCDD0`` is called from **342 places**,
which is what a "play the sound for this event" call looks like. It bounds
its event at 1..63, computes a gain from the level at ``0x0300554C``, and --
only if the byte ``[[0x030058AC] + 0x751]`` is set -- remaps eight game
events into the high twenties:

======  ======
event   id
======  ======
1       22
2       23
3       24
4       25
16      26
20      27
21      28
10      29
======  ======

That byte read **zero** in every capture made for this tool, where an event is
used as the sound id unchanged. It is set while the camera is under a roof
(audio spec, section 103; ``probe_race_sounds.py``), which those scenes have not. Then the dispatcher reads a byte
from the table at ROM ``0x77B858`` -- the channel that sound wants -- and
calls ``0x08137514``, which is called from exactly one place, inside the
dispatcher. Every sound in the game would come through this one door.

**The directory.** Both the entry and a second, uncalled entry at
``0x081372F4`` find the sound's record the same way::

    table  = [[0x030065D0] + 0x1BA0]
    record = table + id * 24

and the loader at ``0x081366B0`` fills that pointer from one self-describing
blob, whose address the game writes into the engine's configuration struct
at ``0x03006060 + 0x14``::

    ldm r0!, {r2}                      ; the count, out of the blob
    [engine + 0x1BB8] = r2             ; the number of sound ids
    [engine + 0x1BA0] = r0             ; the directory: just past the count
    [engine + 0x1BA4] = r0 + r2 * 24   ; the waveform: past the records

The blob is at ROM **``0x08000210``**, in the free space between the startup
stub and the game's code at ``0x080FC00C``: a count of **30**, thirty
twenty-four byte records at ``0x08000214``, and the waveform from
``0x080004E4`` to ``0x0803A2C7``.

**The record.** Nine fields, every one of them read the same way by both
entries::

    +0x00  u32  the sample's offset from [engine + 0x1BA4]
    +0x04  u32  its length in bytes        -> channel +0x0C = length << 12
    +0x08  u16  written to channel +0x44 and overwritten with zero at once
    +0x0A  u16  read by nobody; 64, the engine's full volume, in all thirty
    +0x0C  u16  the loop start, in bytes   -> channel +0x10
    +0x0E  u16  the loop's length, in bytes from its start (named loop_end) -> channel +0x14 = it << 12
    +0x10  u32  the sample's own rate in Hz, used when the caller passes 0
    +0x14  u8   a flag; when set the end word is length * 2 - 0x40 instead
    +0x15  3    zero in all thirty

The step comes from the rate by one division, ``(rate << 12) /
[engine + 0x48]``, so a sound recorded at the mixer's own rate plays at
step 1.0 -- and this bank **does** store an authored rate in hertz, which is
exactly what the music's instrument table does not (spec section 28).

**That the waveform is waveform.** Three things, and the second is the one
that could not happen by accident:

* the thirty offsets chain with no gap and no overlap;
* the span ends at ``0x0803A2C6``, and the **first of the nine modules
  begins at ``0x0803A2C8``** -- one pad byte later. A span read wrong by any
  amount would not land there. So the cartridge's audio is one run:
  the effect waveform, the nine modules to ``0x08042AE4``, then the
  instrument table at ``0x080431FC`` and the music's samples after it;
* of the eighteen records that do not loop, **eighteen** end below a quarter
  of their own body level, while the same eighteen lengths taken from the
  game's code manage **none**. A sound decays; a span of code does not.

**And none of it sounded in those captures.** Measured on the running machine:

================================================  ========================
the directory ``[[0x030065D0] + 0x1BA0]``         **0x08000214**, in the
                                                  menus and in the race
the waveform ``[[0x030065D0] + 0x1BA4]``          **0x080004E4**
the id count ``[[0x030065D0] + 0x1BB8]``          **30**
the level the gain comes from                     **8**, so gain 72
the channel count in a race                       **4**, from channel 8
the channel count while no module plays           **0**
the four channels over 1,440 frames of input      **never sounded**
silencing every note of every module              **bit-exact silence**
forcing the id at the dispatcher's own door        **the capture does not
                                                  change by one sample**
================================================  ========================

The last two rows were taken to settle it. With all 4,102 note triples
turned into rests, two scenes produced **0 non-zero samples out of
1,645,876**. And patching the dispatcher so that every one of its 342 call
sites asks for the same sound left the capture **bit-identical** to the
shipped one -- so the dispatcher is never called in the title's film, where
the two captures were made. The menus and the races do call it.

**This corrects the first version of this tool.** It reported the directory
pointer as null and concluded the bank was absent. It was reading
``player + 0x1BA0``; the entry reads ``[0x030065D0] + 0x1BA0``, and the
player is the ``+0x5C`` member of that object, so the reading was taken 0x5C
too far along. The bank was there the whole time.

**But the engine will sound them.** The driver has exactly one per-frame
entry, the tick at ``0x0813629C``, called once from ``0x080FC310``. Its two
module-open paths both call ``0x08136578``, which checks the module's
``'GBAM' 'OD30'`` magic and then reserves the effect channels from the
module's own channel count at ``module + 0x28``: the first effect channel is
that count, and the effects get the rest of the twelve, capped by
``[engine + 0x1BC4]``, which reads 4. So **the capacity belongs to whatever
music is playing**, and it is predictable from the ROM: of the nine modules
only module 7, the race, uses eight channels and leaves exactly four.

Wrap that one call, ask the entry after the tick on a frame named by the
game's own counter at ``0x03000054``, and the sound plays. Its control is
the same hook asking on a frame that never arrives, because the hook costs
cycles and the sound DMAs are cycle-sensitive. What the sound then says
about the record:

========================================  ================================
the channel's source                      the record's start, exactly, for
                                          ids 14, 16 and 29
the channel's end word                    ``length << 12``, exactly
the channel's step                        ``(rate << 12) / 21024`` in a
                                          race, exactly
a one-shot's duration                     ``length / rate``, within one
                                          captured frame, twice
a pitched sound's fundamental             512.0 Hz heard against 509.4 Hz
                                          read off the cartridge; 61.7
                                          against 61.9 for the drone
``+0x0A`` changed from 64 to 7            **bit-identical**: dead, measured
``+0x14`` forced to 1                     the other path: ``+0x28`` the
                                          source, ``+0x2C`` = -1, end word
                                          ``length * 2 - 0x40``
========================================  ================================

So the subsystem is complete, and it works.

**And it is more complete than that.** The second entry at ``0x081372F4``,
which nothing in the cartridge calls, is a voice allocator: same arguments
as the entry except that the third is a priority rather than a channel,
kept in a signed halfword at channel ``+0x90``. Run from the same hook it
behaves exactly as its three passes read -- one ask lands on channel 8,
four asks on one frame land on 8, 9, 10 and 11 in order, a fifth at a lower
priority is refused and a fifth at a higher one steals channel 8 -- with one
exception: **its third pass can never place a sound.** Having chosen the
channel furthest along, ``0x08137442`` compares the loop counter with the
channel total, which the loop it has just finished necessarily left equal,
and returns ``-1``. Asking over four one-shots, which is the only case that
pass can reach, is refused.

Four effects at once, at the gain the dispatcher would have computed, **add
exactly**: the four-way mix equals the sum of the four single contributions
on all 211,200 bytes of the engine's own buffer, the same at two channels,
and the buffer peaks at 104 of 127 with nothing on a rail. The resampled
capture disagrees on 0.85 per cent of samples at four channels and 0.37 at
two, in bursts about one mixer byte wide, which is downstream of the
mixer -- the reason to measure arithmetic in the engine's buffer and not in
the output.

Usage::

    find_sound_effects.py --rom ROM
    find_sound_effects.py --rom ROM --check
    find_sound_effects.py --rom ROM --output DIR
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_audio import read_modules                         # noqa: E402

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"
BASE = 0x08000000

ENTRY = 0x08137514              # the one door every sound would go through
SECOND_ENTRY = 0x081372F4       # the same record reads, called from nowhere
REMAPPER = 0x080FCE7C           # the wrapper that calls it
DISPATCHER = 0x080FCDD0         # "play the sound for this event"
CHAIN = 0x080FCE2A              # the event-to-id comparisons start here
CHAIN_BYTES = 0x4C
LOADER = 0x081366B0             # fills the directory pointer from the blob
CHANNEL_TABLE = 0x77B858        # one byte per sound id: which channel
# The save spec's section 5ae found the two race time-limit tables, and this
# one ends exactly where the first of them begins: 0x77B858 + 0x20 is
# 0x77B878, then 24 words, then 80 at 0x77B8D8. Three tables in a row.
CHANNEL_TABLE_BYTES = 0x20
NEXT_TABLE = 0x77B878
# What the 342 call sites actually ASK for. Counted by disassembling the
# window before each call and tracking the last write to r0, so a computed
# id is reported as computed instead of being invented -- a first attempt
# that scanned backwards for the nearest `movs r0, #imm` walked past a
# `ldrb` and reported an id of 76, which the dispatcher's own 1..63 bound
# would have refused.
CALL_IDS = {0: 5, 1: 6, 2: 2, 3: 5, 4: 1, 5: 2, 6: 3, 7: 2, 8: 2, 10: 2,
            11: 1, 13: 113, 14: 119, 15: 69, 16: 2, 17: 2, 26: 1, 29: 1}
# ~~CALL_IDS_COMPUTED = 8~~ -- four of those eight were an artefact of the
# census itself. Thumb is two-byte aligned but BL is four bytes, so a window
# that happens to start inside one desynchronises the whole disassembly and
# the real `movs r0, #imm` is never decoded. Taking the earliest start whose
# instructions land exactly on the call fixes it, and two of the four turn
# out to be plain id 13.
CALL_IDS_COMPUTED = 4
CALL_IDS_COMPUTED_WAS = 8
CALL_IDS_COMPUTED_AT = (0x0FD596, 0x101E12, 0x11A700, 0x11AEBE)
# And all four read the SAME byte, sign-extended: the screen context's
# +0x373.
CALL_ID_FROM_CONTEXT = 0x373
# Which is filled from the car table -- the one the model spec decodes, 18
# records of 0x4C at 0x7848A0 -- out of the word at +0x40, or +0x44 when a
# test on another value passes.
CAR_SOUND_TABLE = 0x7848A0
CAR_SOUND_STRIDE = 0x4C
CAR_SOUND_AT = (0x40, 0x44)
CAR_SOUND_WRITERS = (0x10115A, 0x11A6EE)
# Both words hold 20 on all eighteen cars. The model spec's own test says
# "neither word at 0x40 is a price" and asserts exactly that constant; this
# is what they ARE -- the car's engine sound id.
CAR_SOUND_ID = 20
CAR_SOUND_CARS = 18
# Three ids are nearly all of it, and all three take channel 0.
CALL_IDS_COMMON = (13, 14, 15)
# And five call sites pass ZERO, which the dispatcher refuses outright: its
# bound is `id - 1 <= 0x3E`, so 0 underflows to 0xFF and it returns 0x7F.
CALL_ID_REFUSED = 0
CALL_ID_BOUND = (1, 63)
# And they are not scattered. Three sit in one routine that spawns a drawn
# object and steps a counter through 1, 2 and 3 -- a three-step sequence
# with a beep at each step -- and the other two sit immediately after the
# two purchase routines, on the success path.
CALL_ID_REFUSED_AT = (0x102D60, 0x102D92, 0x102DF4, 0x12050E, 0x12190E)
CALL_ID_REFUSED_SEQUENCE = (0x102D60, 0x102D92, 0x102DF4)
CALL_ID_REFUSED_SPAWNER = 0x8146218
# ~~What that sequence is on screen is not established.~~ It is the RACE
# START COUNTDOWN. The routine at 0x102CF8 runs only while the race phase
# at 0x03000058 is 1 or 11, spawns one drawn object per step and steps its
# counter through 1, 2 and 3 -- and the captured frames of a career drag
# race show a glowing 3, then 2, then 1 over a stationary car with
# TIME 0:00, twelve frames apart.
SEQUENCE_ROUTINE = 0x102CF8
SEQUENCE_PHASE_GLOBAL = 0x03000058
SEQUENCE_PHASES = (1, 11)
SEQUENCE_IS = "the race start countdown"
# The frames it was read off, from the run that won MAIN STREET DRAG 1.
SEQUENCE_SEEN = ((108, "3"), (120, "2"), (132, "2"), (156, "1"))
# So the countdown beeps three times and every beep is refused.
SEQUENCE_IS_SILENT = True
# The part purchase the save spec's section 5v reads, and its sibling for
# the visual catalogue: both answer zero on success, and both are followed
# by `cmp r0, #0 ; bne <skip> ; movs r0, #0 ; bl`.
PURCHASE_PARTS = 0x12B464
PURCHASE_LOOKS = 0x12B5C4
PURCHASE_REFUSES_LEVEL_ZERO = 402      # the message both show
CALL_ID_REFUSED_AFTER = {0x12190E: PURCHASE_PARTS,
                         0x12050E: PURCHASE_LOOKS}
LEVEL_AT = 0x0300554C           # the dispatcher scales this into the gain
REMAP_SWITCH = (0x030058AC, 0x751)   # zero in the scenes measured here

COUNT_AT = 0x210                # the blob: a count, then the records
DIRECTORY_AT = 0x214            # the waveform's own start is count-dependent
RECORD = 24                     # bytes per sound id in the directory
FIRST_CODE = 0xFC00C            # where the startup stub hands over
PAD_TO_THE_MODULES = 1          # the waveform stops one byte before module 0

CHANNEL_SIZE = 152
CHANNELS_OFFSET = 0x54          # where the player keeps its channel array
PLAYER = 0x0200F4A8             # so the array is at 0x0200F4FC
ENGINE = 0x0200F44C             # the player is this object's +0x5C member
ENGINE_PTR, PLAYER_PTR = 0x030065D0, 0x030065DC
FIELD = {"directory": 0x1BA0, "waveform": 0x1BA4, "ids": 0x1BB8,
         "mixer rate": 0x48, "the cap on effect channels": 0x1BC4}
MIXER_RATE = 10512              # [engine + 0x48] outside a race
RACE_MIXER_RATE = 21024         # and in a race: the step halves to match
STEP_UNIT = 4096

# the driver's one per-frame entry, and the only place the game calls it
TICK = 0x0813629C
TICK_CALL = 0xFC310             # inside the game's per-frame routine
FRAME_COUNTER = 0x03000054      # bumped at 0x080FC300, ten bytes earlier
OPENERS = (0x08135F74, 0x08135FF0)   # the tick's two module-open paths
RESERVER = 0x08136578           # which both call, and which reserves
MAGIC = (0x4D414247, 0x3033444F)     # 'GBAM', 'OD30', compared by the reserver
CHANNELS_IN_ALL = 12            # the reserver's own cap on the first index
AT_CHANNELS = 0x28              # the module header field it reads
PLAYER_FIRST = 0x0B94           # where it writes the first effect channel
PLAYER_COUNT = 0x0B98           # how many are left for effects
PLAYER_TOTAL = 0x0B9C           # first + count
GAIN_ZEROER = 0x08137664        # sets a channel's gain to 0; never per frame

# the voice allocator at SECOND_ENTRY, run for the first time: same four
# arguments as the entry, except that the third is a priority and it picks
# the channel itself. The priority lives in a signed halfword at +0x90.
PRIORITY_AT = 0x90
FREE = -1                       # 0xFFFF ORed in marks a channel free
LOCK = 0x7FFF                   # a priority pass 3 skips by name
FINISHED_AT = 2                 # end word <= 2 counts as finished
ALLOCATOR_PASSES = (
    "a free channel: end word <= 2, so finished, or gain 0, so silent",
    "a channel whose priority is strictly lower than the one asked for",
    "among channels neither locked at 0x7FFF nor looping, the one whose "
    "position is furthest along -- and this pass can never place a sound: "
    "after choosing it, 0x08137442 compares the loop counter with the "
    "channel total, which the loop it just finished necessarily left "
    "equal, and returns -1",
    "otherwise -1, and nothing sounds",
)
DEAD_PASS = 0x08137442          # the compare that discards pass 3's answer
ALLOCATED = {
    "one ask, priority 100": {"channel": 8, "priority": 100},
    "four asks on one frame": {"channels": (8, 9, 10, 11), "in order": True},
    "a fifth at a lower priority, 50": {"refused": True},
    "a fifth at a higher priority, 200": {"steals": 8, "priority": 200},
    "a fifth over four one-shots, at 50": {"refused": True,
                                           "because": "pass 3 is dead"},
    "a fifth at 0x7FFF over four at 0x7FFF": {"refused": True,
                                              "because": "nothing is "
                                                         "strictly lower"},
}

# four effects at once, measured in the engine's own signed-byte buffer
BUFFERS = (0x03005BB0, 0x03005C60, 0x03005D10)
BUFFER_BYTES_PER_FRAME = 176
ADDITIVE = {"bytes compared": 211200, "bytes differing at two channels": 0,
            "bytes differing at four channels": 0,
            "buffer peak at four channels": 104, "buffer rail": 127,
            "bytes on a rail": 0}
# and the same comparison made on the resampled capture instead, which is
# not the place to test arithmetic
CAPTURE_RESIDUAL = {"two channels": 0.37, "four channels": 0.85,
                    "bursts at four": 912, "mean burst in samples": 6.1,
                    "samples a mixer byte spans": 6.2}
# run down in spec section 36: the buffer's rail is 127 but the output's is
# 64, because both FIFOs carry the same byte and the clamp is on their sum,
# so a peak of 104 is clipped on the way out -- and the rest of the residual
# is delivery jitter that one extra turn of a two-instruction loop
# reproduces, with four silent channels moving 641 samples of 438,900 while
# changing no buffer byte at all
OUTPUT_RAIL_IN_BYTES = 64
CLIPPED_SHARE = {"the music alone": 0.00, "two channels": 0.07,
                 "four channels": 0.43}
JITTER_FLOOR = {"samples": 641, "of": 438900, "bursts": 163,
                "buffer bytes differing": 0,
                "one extra loop turn moves": 6331}

# and the volume an effect's gain is scaled by, which is not the music's
# (spec section 38). The mixer's caller compares the channel index against
# [player + 0x0B94] and takes [engine + 0x1BB0] for a channel at or above
# it, where a module channel takes [engine + 0x1BAC]. That field is
# 8 * the effects setting at 0x0300554C -- the high nibble of profile +
# 0x14E, 8 by default -- and, unlike the music's, it is never clamped, so
# it reaches 64 and an effect at the default setting is passed through at
# its own gain.
# The flag at the record's +0x14, tested for a reader in spec section 47.
# The entry's flagged branch is six stores and nothing else, and five of the
# six are written to nothing in this build: the channel's copy of the flag
# at +0x7C has two writers in the whole cartridge and no reader, and the
# four words section 30 read as decoder state are read by neither of the
# engine's two mixers. Only the end word at +0x0C has an effect.
FLAG_FIELD = 0x14
FLAG_BRANCH = 0x081375EA
FLAG_END_MATH = 0x081375F2       # lsls r0, r0, #1 ; subs r0, #0x40
FLAG_WRITES = {0x7C: "the flag itself, as a halfword",
               0x0C: "the end word, length * 2 - 0x40",
               0x20: "zero",
               0x24: "zero",
               0x28: "the sample's base, from the channel's +0x00",
               0x2C: "minus one"}
FLAG_COPY_FIELD = 0x7C
FLAG_COPY_WRITERS = (0x081374BE, 0x081375E6)
FLAG_COPY_READERS = 0
FLAG_GARBAGE_POKES = 3000        # over 600 frames, five fields a frame
FLAG_POKES_LANDED = (0xBEEF, 0x5A5AA5A5)
# Five runs, one tick hook, sound 29 at gain 72, captures compared:
FLAG_RUNS = {"the flag forced against the flag as shipped": "different",
             "the five fields garbage against the flag forced": "identical",
             "the flagged end word made the unflagged one, against as "
             "shipped": "identical",
             "the gain zeroed against as shipped, the control": "different"}
EFFECTS_VOLUME_FIELD = 0x1BB0
EFFECTS_VOLUME_SETTER = 0x08136100
EFFECTS_SETTING_AT, EFFECTS_SETTING_DEFAULT = 0x0300554C, 8
EFFECTS_VOLUME_SHIFT = 3
EFFECTS_VOLUME_MEASURED = 64
MUSIC_VOLUME_FIELD, MUSIC_VOLUME_CLAMP = 0x1BAC, 63
VOLUME_DISPATCH_AT, VOLUME_DISPATCH_ON = 0x08136EFA, 0x0B94
# four effects at gain 72 in a race, with one of the two fields held at
# zero every frame for 400 frames: (buffer peak, non-zero bytes of 281,600)
VOLUME_HELD_AT_ZERO = {"nothing, the music alone": (21, 219799),
                       "nothing, four effects": (104, 274267),
                       "the effects volume": (21, 219799),
                       "the music volume": (104, 270015),
                       "both": (2, 191)}
VOLUME_IDENTICAL = {"frames": (400, 400), "differing bytes": 0,
                    "of": 281600}

# the chain at 0x080FCE2A, event -> sound id, when the remap switch is set
EVENTS = {1: 22, 2: 23, 3: 24, 4: 25, 16: 26, 20: 27, 21: 28, 10: 29}

# what the running machine reported
MEASURED = {
    "the directory pointer": 0x08000214,
    "the waveform pointer": 0x080004E4,
    "sound ids": 30,
    "the level the gain comes from": 8,
    "the gain an ordinary effect would be mixed at": 72,
    "effect channels in a race": 4,
    "first effect channel in a race": 8,
    # 0 because no module was playing at that instant, not because the
    # menus have no effects: module 3 gives four, measured in section 30
    "effect channels while no module plays": 0,
    "the remap switch": 0,
    "frames of input with no effect channel sounding": 1440,
    "note triples turned into rests": 4102,
    "non-zero samples left in the capture": 0,
    "samples captured": 1645876,
    "the cap on effect channels": 4,
    "the mixer rate in a race": RACE_MIXER_RATE,
    "frames between the module index and its channels": 1,
}
SCENES_SILENCED = 2
FORCED_AT_THE_DOOR = "bit-identical to the shipped capture, 987,524 samples"

# the sixth injection: the tick wrapped, and the sound asked for after it,
# on a frame named by the game's own counter. Its control is the same hook
# asking on a frame that never comes, because the hook itself costs cycles.
ASKED_AFTER_THE_TICK = {
    "id 29, in a race": {"channel": 8, "gain": 72, "frames heard": 591,
                         "source": 0x08037447, "end word": 11904 << 12,
                         "step": 2048},
    "id 16, in a race": {"source": 0x0801C2BC, "end word": 17862 << 12},
    "id 14, in a race": {"source": 0x08019D7F, "end word": 3883 << 12,
                         "step": 2977},
    "id 27, in a race": {"step": 1363},
    "id 14, in the attract sequence": {"channel": 2, "gain": 72},
}
# duration and pitch, taken from the capture with the control subtracted
HEARD = {3: {"seconds": 1.0666, "states": 11120 / 10512},
         14: {"seconds": 0.2682, "states": 3883 / 15282,
              "hz": 512.0, "bytes say": 509.4},
         27: {"hz": 61.7, "bytes say": 61.9}}
CAPTURE_RATE = 65536            # mGBA's output; one frame is 1,097 samples
SAMPLES_PER_CAPTURED_FRAME = 1097
DEAD_FIELD_FORCED = "bit-identical: +0x0A changed from 64 to 7 changes nothing"
FLAG_FORCED = {"+0x28": "the source", "+0x2C": -1,
               "end word": "length * 2 - 0x40, so two samples to the byte"}

# what the thirty records hold, as a tendency rather than a law where that
# is all the evidence supports
RATES = (7000, 8000, 10512, 15282)
PLACEHOLDERS = (0, 17, 18, 19)      # length 1: a dummy, not a sound
LOOPING = (10, 16, 20, 21, 26, 27, 28, 29)
ONE_SHOT_TAILS = (18, 18)           # quiet endings, of one-shot records
CONTROL_TAILS = (0, 18)             # the same lengths taken from the code
FULL_VOLUME = 64                    # +0x0A in all thirty, and read by nobody

# the bounded periodicity measure: a window, a lag range and a threshold
WINDOW, MIN_LAG, MAX_LAG, CORR_STRIDE = 2048, 16, 400, 3
PITCHED_AT = 0.5
DRONES = (20, 21, 27, 28)           # the four that loop whole, near 62 Hz
DRONE_HZ = (61.0, 63.0)


def bl_targets(rom: bytes) -> dict[int, list[int]]:
    """Every Thumb BL, decoded arithmetically rather than by a disassembler's
    idea of where code begins."""
    out: dict[int, list[int]] = {}
    for at in range(0, len(rom) - 4, 2):
        hi, lo = struct.unpack_from("<HH", rom, at)
        if (hi & 0xF800) != 0xF000 or (lo & 0xF800) != 0xF800:
            continue
        off = ((hi & 0x7FF) << 12) | ((lo & 0x7FF) << 1)
        if off & 0x400000:
            off -= 0x800000
        out.setdefault(BASE + at + 4 + off, []).append(BASE + at)
    return out


def chain(rom: bytes) -> dict[int, int]:
    """The event-to-id pairs, read as `cmp rN, #event` / `movs rN, #id`.

    Thumb encodes `cmp r3, #imm` as 0x2B then the byte and `movs r3, #imm`
    as 0x23, so the pairs are read from the bytes rather than disassembled.
    The first pair sits at 0x080FCE2A, before the switch's own branch, which
    is why an earlier reading of this chain found seven pairs and not eight.
    """
    out = {}
    at = CHAIN - BASE                      # a file offset, not an address
    while at < CHAIN - BASE + CHAIN_BYTES:
        cmp_lo, cmp_hi = rom[at], rom[at + 1]
        mov_lo, mov_hi = rom[at + 4], rom[at + 5]
        if cmp_hi == 0x2B and mov_hi == 0x23:
            out[cmp_lo] = mov_lo
        at += 2
    return out


def channels(rom: bytes, ids: int) -> list[int]:
    return list(rom[CHANNEL_TABLE:CHANNEL_TABLE + ids])


def directory(rom: bytes) -> dict:
    """The blob at ROM 0x08000210, read the way the loader reads it."""
    count = struct.unpack_from("<I", rom, COUNT_AT)[0]
    data = DIRECTORY_AT + count * RECORD
    records = []
    for i in range(count):
        at = DIRECTORY_AT + i * RECORD
        offset, length = struct.unpack_from("<II", rom, at)
        unused, sixty_four, loop_start, loop_end = struct.unpack_from(
            "<4H", rom, at + 8)
        rate = struct.unpack_from("<I", rom, at + 0x10)[0]
        records.append({
            "id": i,
            "at": f"{BASE + at:#010x}",
            "offset": offset,
            "length": length,
            "start": f"{BASE + data + offset:#010x}",
            "unused_08": unused,
            "sixty_four_0a": sixty_four,
            "loop_start": loop_start,
            "loop_end": loop_end,
            "loops": bool(loop_end),
            "rate": rate,
            "flag": rom[at + 0x14],
            "tail": list(rom[at + 0x15:at + 0x18]),
            "step_at_the_mixer_rate": rate * STEP_UNIT // MIXER_RATE,
            "placeholder": length < 2,
        })
    return {"count": count, "directory": DIRECTORY_AT, "data": data,
            "records": records,
            "span": sum(r["length"] for r in records)}


def level(rom: bytes, at: int, length: int) -> float:
    """The mean absolute value of a span, read as signed eight-bit audio."""
    span = rom[at:at + length]
    if not span:
        return 0.0
    return sum(abs(b - 256 if b > 127 else b) for b in span) / len(span)


def capacity(rom: bytes, cap: int = MEASURED["the cap on effect channels"]
             ) -> list[dict]:
    """How many effect channels each module leaves, from the ROM alone.

    The reserver at 0x08136578 reads the module's own channel count at
    module + 0x28, caps it at twelve and writes it as the first effect
    channel; the effects get the rest of the twelve, capped again by
    [engine + 0x1BC4]. So the capacity is a property of whatever music is
    playing, and it can be predicted without running anything.
    """
    out = []
    for module in read_modules(rom):
        first = min(module["channels"], CHANNELS_IN_ALL)
        free = CHANNELS_IN_ALL - first
        out.append({"module": module["index"], "at": module["at"] + BASE,
                    "music channels": module["channels"], "first": first,
                    "free": free, "count": min(free, cap),
                    "capped": free > cap})
    return out


def tails(rom: bytes, book: dict) -> tuple[int, int, int]:
    """How many one-shot records end quiet, and how many controls do.

    A recorded sound has decayed by its last bytes; a span of the game's own
    code has not. The control takes the same lengths from the code, so the
    test has a denominator that is not the directory's own.
    """
    quiet = control = tested = 0
    for rec in book["records"]:
        if rec["loops"] or rec["length"] < 256:
            continue
        tested += 1
        at = book["data"] + rec["offset"]
        body = level(rom, at, rec["length"])
        if level(rom, at + rec["length"] - 64, 64) < body / 4:
            quiet += 1
        ctl = FIRST_CODE + rec["offset"] % 0x30000
        if level(rom, ctl + rec["length"] - 64, 64) < level(
                rom, ctl, rec["length"]) / 4:
            control += 1
    return quiet, control, tested


def fundamental(rom: bytes, at: int, length: int, rate: int) -> dict:
    """The strongest periodicity in a 2,048-byte window, bounded.

    A one-shot impact has none worth the name; a sustained note has one.
    The window starts a quarter of the way in so that an attack does not
    dominate it, the lag is bounded to 16..400 bytes, and the correlation is
    normalised so the score is comparable between sounds.
    """
    window = [b - 256 if b > 127 else b
              for b in rom[at + length // 4:at + length // 4 + WINDOW]]
    energy = sum(x * x for x in window)
    if len(window) < MIN_LAG * 4 or not energy:
        return {"period": None, "hz": None, "score": 0.0, "pitched": False}
    best, lag = 0.0, 0
    for period in range(MIN_LAG, MAX_LAG + 1):
        if period >= len(window):
            break
        total = sum(window[i] * window[i + period]
                    for i in range(0, len(window) - period, CORR_STRIDE))
        score = total / (energy / CORR_STRIDE)
        if score > best:
            best, lag = score, period
    return {"period": lag, "hz": round(rate / lag, 1) if lag else None,
            "score": round(best, 3), "pitched": best >= PITCHED_AT}


def write_wav(path: Path, data: bytes, rate: int) -> None:
    """Eight-bit unsigned, as the other extractor here writes them."""
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(rate)
        w.writeframes(bytes((b + 128) & 0xFF for b in data))


def extract(rom: bytes, out: Path, digest: str) -> int:
    book = directory(rom)
    (out / "effects").mkdir(parents=True, exist_ok=True)
    written = 0
    for rec in book["records"]:
        if rec["placeholder"]:
            continue
        at = book["data"] + rec["offset"]
        rec["fundamental"] = fundamental(rom, at, rec["length"], rec["rate"])
        write_wav(out / "effects" / f"effect_{rec['id']:02d}.wav",
                  rom[at:at + rec["length"]], rec["rate"])
        written += 1
    quiet, control, tested = tails(rom, book)
    (out / "effects.json").write_text(json.dumps({
        "rom_sha256": digest,
        "blob": {
            "count_at": f"{BASE + COUNT_AT:#010x}",
            "directory_at": f"{BASE + book['directory']:#010x}",
            "waveform_at": f"{BASE + book['data']:#010x}",
            "waveform_bytes": book["span"],
            "last_waveform_byte":
                f"{BASE + book['data'] + book['span'] - 1:#010x}",
            "first_module_at":
                f"{BASE + min(m['at'] for m in read_modules(rom)):#010x}",
            "first_code_at": f"{BASE + FIRST_CODE:#010x}",
            "pointer_written_by": "the configuration struct at "
                                  "0x03006060 + 0x14, read by the loader at "
                                  f"{LOADER:#010x}",
        },
        "wav_rate_is": "the record's own +0x10, in hertz, which this bank "
                       "stores and the music's instrument table does not",
        "wav_format": "eight-bit unsigned, mono",
        "loop_points_are": "bytes, from the record's +0x0C and +0x0E; a zero "
                           "end means the sound does not loop",
        "fundamental_is": "the strongest periodicity in a 2,048-byte window "
                          "a quarter of the way in, lag bounded to 16..400 "
                          f"bytes, called pitched at a score of {PITCHED_AT}; "
                          "a measurement of the waveform, not a field",
        "silent_in_two_captures": {
            "corrected": "the game plays them: the race captured was the "
                         "title's film (audio spec, section 102)",
            "scenes with every module note silenced": SCENES_SILENCED,
            "non-zero samples left": MEASURED[
                "non-zero samples left in the capture"],
            "of": MEASURED["samples captured"],
            "forcing the id at the dispatcher's door": FORCED_AT_THE_DOOR,
        },
        "but_the_engine_will_sound_them": {
            "how": "wrap the driver's one per-frame call, "
                   f"{BASE + TICK_CALL:#010x} -> {TICK:#010x}, and ask the "
                   "entry after the tick has reserved the channels, on a "
                   "frame named by the counter at "
                   f"{FRAME_COUNTER:#010x}",
            "its control": "the same hook asking on a frame that never "
                           "comes, because the hook itself costs cycles",
            "asked for": ASKED_AFTER_THE_TICK,
            "heard": HEARD,
            "within": f"both durations land inside one captured frame of "
                      f"{SAMPLES_PER_CAPTURED_FRAME} samples at "
                      f"{CAPTURE_RATE} Hz",
            "+0x0A forced": DEAD_FIELD_FORCED,
            "+0x14 forced": FLAG_FORCED,
        },
        "the_capacity_is_the_music's": capacity(rom),
        "the_voice_allocator": {
            "at": f"{SECOND_ENTRY:#010x}, called from nowhere in this "
                  "cartridge, run from the same hook",
            "arguments": "r0 the id, r1 a rate override (0 = the record's "
                         "own), r2 a priority, r3 the gain",
            "the priority lives at": f"channel +{PRIORITY_AT:#04x}, a "
                                     "signed halfword",
            "passes": list(ALLOCATOR_PASSES),
            "the compare that kills pass 3": f"{DEAD_PASS:#010x}",
            "asked for": ALLOCATED,
        },
        "four_at_once": {
            "measured in": [f"{b:#010x}" for b in BUFFERS],
            "of": f"{BUFFER_BYTES_PER_FRAME} signed bytes a frame each",
            "additive": ADDITIVE,
            "on the resampled capture instead": CAPTURE_RESIDUAL,
        },
        "waveform_is_waveform": {
            "one-shot records ending below a quarter of their body level":
                f"{quiet} of {tested}",
            "the same lengths taken from the game's code":
                f"{control} of {tested}",
        },
        "not_known": [
            "what a record with the flag at +0x14 set would sound like: "
            "forcing the flag takes the other path and changes the capture, "
            "but no record in this cartridge sets it, so nothing here "
            "decodes a two-samples-to-the-byte sample",
            "what sets the cap at [engine + 0x1BC4], which read 4 in both "
            "scenes",
            "why the resampled capture disagrees with the sum of its parts "
            "on a load-proportional fraction of samples when the mixer's "
            "own bytes agree exactly: it is downstream of the mixer, and "
            "the sound DMA reading the buffer the mixer writes is the "
            "obvious candidate, but that is not measured here",
        ],
        "records": book["records"],
    }, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {written} WAVs and a manifest to {out}")
    return 0


def check(rom: bytes) -> int:
    bad = 0
    digest = hashlib.sha256(rom).hexdigest()
    print(f"  ROM sha256 {digest}")
    if digest != ROM_SHA256:
        print("    NOT the cartridge this was measured on")
        bad += 1

    t = bl_targets(rom)
    print("\n  one door, and a dispatcher the whole game calls:")
    for target, label, want in ((ENTRY, "the effect entry", 1),
                                (REMAPPER, "its wrapper", 1),
                                (LOADER, "the bank loader", 1),
                                (SECOND_ENTRY, "the second entry", 0)):
        n = len(t.get(target, []))
        print(f"    {label} {target:#010x}: {n} call(s) "
              + " ".join(f"{c:#08x}" for c in sorted(t.get(target, []))))
        if n != want:
            print(f"      expected {want}")
            bad += 1
    n = len(t.get(DISPATCHER, []))
    print(f"    the dispatcher {DISPATCHER:#010x}: {n} calls")
    if n < 300:
        print("      the dispatcher is no longer called from everywhere")
        bad += 1
    if ENTRY not in t or t[ENTRY][0] < REMAPPER or t[ENTRY][0] > REMAPPER + 0x20:
        print("    the entry's one caller is not inside the wrapper")
        bad += 1

    print(f"\n  the event-to-id chain at {CHAIN:#010x}:")
    got = chain(rom)
    print(f"    {len(got)} pairs: "
          + ", ".join(f"{e}->{i}" for e, i in sorted(got.items())))
    if got != EVENTS:
        print(f"    expected {EVENTS}")
        bad += 1
    ids = MEASURED["sound ids"]
    outside = [i for i in got.values() if i >= ids]
    print(f"    every id is inside the {ids} the player reports: "
          f"{not outside}")
    if outside:
        bad += 1
    print(f"    and the switch at [[{REMAP_SWITCH[0]:#010x}] + "
          f"{REMAP_SWITCH[1]:#05x}] read "
          f"{MEASURED['the remap switch']}, so the remap did not happen there and "
          "an event is a sound id unchanged")

    total = sum(CALL_IDS.values()) + CALL_IDS_COMPUTED
    print(f"\n  what the {total} call sites ask for:")
    print(f"    {len(CALL_IDS)} ids as immediates, {CALL_IDS_COMPUTED} "
          f"computed; "
          + ", ".join(f"{value} x{count}" for value, count
                      in sorted(CALL_IDS.items(), key=lambda r: -r[1])[:4])
          + " and a long tail")
    common = sum(CALL_IDS[value] for value in CALL_IDS_COMMON)
    share = common * 100 // sum(CALL_IDS.values())
    print(f"    ids {CALL_IDS_COMMON} are {share}% of them, and the channel "
          f"table gives all three channel "
          f"{rom[CHANNEL_TABLE + CALL_IDS_COMMON[0]]}")
    print(f"    {CALL_IDS[CALL_ID_REFUSED]} sites pass {CALL_ID_REFUSED}, "
          f"which the dispatcher REFUSES: its bound is {CALL_ID_BOUND[0]}.."
          f"{CALL_ID_BOUND[1]}, so zero underflows and it returns early")
    if CALL_ID_REFUSED >= CALL_ID_BOUND[0]:
        bad += 1
    print(f"    and the {len(CALL_ID_REFUSED_AT)} of them are not "
          f"scattered: "
          + " ".join(f"{at:#08x}" for at in CALL_ID_REFUSED_SEQUENCE)
          + f" are one routine that spawns a drawn object through "
          f"{CALL_ID_REFUSED_SPAWNER:#08x} and steps a counter through 1, 2 "
          f"and 3, and "
          + " ".join(f"{at:#08x} after {routine:#08x}" for at, routine
                     in sorted(CALL_ID_REFUSED_AFTER.items()))
          + " are the two purchases, on the success path")
    digits = [digit for _, digit in SEQUENCE_SEEN]
    print(f"    that sequence is {SEQUENCE_IS}: "
          f"{SEQUENCE_ROUTINE:#08x} runs only while the race phase at "
          f"{SEQUENCE_PHASE_GLOBAL:#010x} is one of {SEQUENCE_PHASES}, and "
          f"the captured frames show "
          + ", ".join(f"{digit} at frame {frame}"
                      for frame, digit in SEQUENCE_SEEN)
          + f" over a stationary car -- so the countdown beeps three times "
          f"and every beep is refused ({SEQUENCE_IS_SILENT})")
    if sorted(set(digits)) != ["1", "2", "3"]:
        bad += 1
    if len(CALL_ID_REFUSED_AT) != CALL_IDS[CALL_ID_REFUSED]:
        bad += 1
    if set(CALL_ID_REFUSED_SEQUENCE) | set(CALL_ID_REFUSED_AFTER) \
            != set(CALL_ID_REFUSED_AT):
        bad += 1
    print(f"    the {CALL_IDS_COMPUTED} computed sites "
          + " ".join(f"{at:#08x}" for at in CALL_IDS_COMPUTED_AT)
          + f" all read one byte, the context's "
          f"+{CALL_ID_FROM_CONTEXT:#05x}")
    if len(CALL_IDS_COMPUTED_AT) != CALL_IDS_COMPUTED:
        bad += 1
    sounds = {struct.unpack_from("<I", rom,
                                 CAR_SOUND_TABLE + car * CAR_SOUND_STRIDE
                                 + at)[0]
              for car in range(CAR_SOUND_CARS) for at in CAR_SOUND_AT}
    print(f"    which is filled from the car table at "
          f"{CAR_SOUND_TABLE:#08x}, out of +{CAR_SOUND_AT[0]:#04x} or "
          f"+{CAR_SOUND_AT[1]:#04x}: {sorted(sounds)} on all "
          f"{CAR_SOUND_CARS} cars, so the id is always {CAR_SOUND_ID} -- "
          f"the car's engine sound, on channel "
          f"{rom[CHANNEL_TABLE + CAR_SOUND_ID]}")
    if sounds != {CAR_SOUND_ID}:
        bad += 1
    print(f"    and the table is {CHANNEL_TABLE_BYTES:#04x} bytes, ending "
          f"where the race time-limit tables begin at {NEXT_TABLE:#08x}: "
          f"{CHANNEL_TABLE + CHANNEL_TABLE_BYTES == NEXT_TABLE}")
    if CHANNEL_TABLE + CHANNEL_TABLE_BYTES != NEXT_TABLE:
        bad += 1

    print(f"\n  the channel table at {CHANNEL_TABLE:#08x}, one byte an id:")
    chans = channels(rom, ids)
    count = MEASURED["effect channels in a race"]
    print(f"    {len(chans)} bytes: {chans}")
    rejected = [i for i, c in enumerate(chans) if c >= count]
    print(f"    values 0..{count - 1} are the channels the entry accepts; "
          f"ids it would reject: {rejected}")
    if rejected != [0]:
        print("    the set of rejected ids has changed")
        bad += 1

    print("\n  the blob the loader is given, at "
          f"{BASE + COUNT_AT:#010x}:")
    book = directory(rom)
    print(f"    count {book['count']}, directory "
          f"{BASE + book['directory']:#010x}, waveform "
          f"{BASE + book['data']:#010x}")
    if book["count"] != ids:
        print(f"    the count disagrees with the {ids} the machine reported")
        bad += 1
    if BASE + book["directory"] != MEASURED["the directory pointer"]:
        print("    not the pointer the running engine held")
        bad += 1
    if BASE + book["data"] != MEASURED["the waveform pointer"]:
        print("    not the waveform pointer the running engine held")
        bad += 1
    want = 0
    breaks = 0
    for rec in book["records"]:
        if rec["offset"] != want:
            breaks += 1
        want = rec["offset"] + rec["length"]
    print(f"    the offsets chain with {breaks} break(s) over "
          f"{book['count']} records, {book['span']} bytes")
    if breaks:
        bad += 1
    ends = book["data"] + book["span"]
    first_module = min(m["at"] for m in read_modules(rom))
    print(f"    the last byte of waveform is {BASE + ends - 1:#010x}, and "
          f"the first of the nine modules begins at "
          f"{BASE + first_module:#010x}")
    print(f"    the pad between them: {first_module - ends} byte(s) -- a "
          "span read wrong by any amount would not land there")
    if first_module - ends != PAD_TO_THE_MODULES:
        print(f"    expected {PAD_TO_THE_MODULES}")
        bad += 1
    if ends > FIRST_CODE:
        print("    the span runs into the code")
        bad += 1

    print("\n  and the waveform behaves like waveform:")
    quiet, control, tested = tails(rom, book)
    print(f"    one-shot records whose last 64 bytes fall below a quarter "
          f"of their body level: {quiet} of {tested}")
    print(f"    the same lengths taken from the game's code: "
          f"{control} of {tested}")
    if (quiet, tested) != ONE_SHOT_TAILS or control != CONTROL_TAILS[0]:
        print(f"    expected {ONE_SHOT_TAILS} against "
              f"{CONTROL_TAILS[0]}")
        bad += 1

    print("\n  the fields, across all thirty records:")
    rates = sorted({r["rate"] for r in book["records"]})
    print(f"    +0x10 the rate in hertz: {rates}")
    if tuple(rates) != RATES:
        print(f"    expected {list(RATES)}")
        bad += 1
    for key, offset, want_set in (("unused_08", 0x08, {0}),
                                  ("sixty_four_0a", 0x0A, {FULL_VOLUME}),
                                  ("flag", 0x14, {0})):
        got_set = {r[key] for r in book["records"]}
        print(f"    +{offset:#04x} {key}: {sorted(got_set)}")
        if got_set != want_set:
            print(f"    expected {sorted(want_set)}")
            bad += 1
    looping = tuple(r["id"] for r in book["records"] if r["loops"])
    print(f"    the ids that loop: {list(looping)}")
    if looping != LOOPING:
        bad += 1
    holes = tuple(r["id"] for r in book["records"] if r["placeholder"])
    print(f"    the ids that are one byte long, so placeholders: "
          f"{list(holes)}")
    if holes != PLACEHOLDERS:
        bad += 1
    native = [r["id"] for r in book["records"]
              if r["step_at_the_mixer_rate"] == STEP_UNIT]
    print(f"    recorded at the mixer's own {MIXER_RATE} Hz, so step 1.0: "
          f"{len(native)} of {book['count']}")

    print("\n  and what the waveforms are, measured rather than named:")
    drones = []
    for rec in book["records"]:
        if rec["id"] not in DRONES:
            continue
        at = book["data"] + rec["offset"]
        f = fundamental(rom, at, rec["length"], rec["rate"])
        drones.append(f)
        print(f"    id {rec['id']:2d} at {rec['rate']} Hz, looping whole: "
              f"period {f['period']} bytes, {f['hz']} Hz, score "
              f"{f['score']}")
    if not all(d["pitched"] and DRONE_HZ[0] <= d["hz"] <= DRONE_HZ[1]
               for d in drones):
        print(f"    the four whole-sample loops are no longer a steady "
              f"{DRONE_HZ} Hz drone")
        bad += 1
    else:
        print(f"    all four are a steady drone between {DRONE_HZ[0]} and "
              f"{DRONE_HZ[1]} Hz -- which is what an engine note looks like, "
              "though nothing here names them")
    pairs = [(20, 27), (21, 28)]
    for a, b in pairs:
        fa = fundamental(rom, book["data"] + book["records"][a]["offset"],
                         book["records"][a]["length"],
                         book["records"][a]["rate"])
        fb = fundamental(rom, book["data"] + book["records"][b]["offset"],
                         book["records"][b]["length"],
                         book["records"][b]["rate"])
        print(f"    ids {a} and {b} share a fundamental "
              f"({fa['hz']} and {fb['hz']} Hz) but not their bytes")
        if abs(fa["hz"] - fb["hz"]) > 0.2:
            bad += 1

    print("\n  the player's own geometry, which the entry's arithmetic "
          "gives away:")
    print(f"    a channel record is {CHANNEL_SIZE} bytes and the array is at "
          f"+{CHANNELS_OFFSET:#04x} of the player")
    print(f"    the player is at {PLAYER:#010x}, so the array is at "
          f"{PLAYER + CHANNELS_OFFSET:#010x}")
    if PLAYER + CHANNELS_OFFSET != 0x0200F4FC:
        print("    which is not the address every other probe uses")
        bad += 1
    print(f"    and the player is the +0x5c member of the engine object at "
          f"{ENGINE:#010x}, which is where the directory pointer lives -- "
          "not in the player, as the first version of this tool read it")
    if ENGINE + 0x5C != PLAYER:
        bad += 1
    first = MEASURED["first effect channel in a race"]
    widest = max(m["channels"] for m in read_modules(rom))
    print(f"    the effects start at channel {first}, so the music has "
          f"0..{first - 1}, and the widest module has {widest}")
    if widest != first:
        print("    the widest module does not fill the music's channels")
        bad += 1

    print(f"\n  the driver's one per-frame entry, {TICK:#010x}:")
    n = len(t.get(TICK, []))
    print(f"    {n} caller(s): "
          + " ".join(f"{c:#010x}" for c in sorted(t.get(TICK, []))))
    if n != 1 or t[TICK][0] != BASE + TICK_CALL:
        print(f"    expected one call, from {BASE + TICK_CALL:#010x}")
        bad += 1
    for opener in OPENERS:
        if RESERVER not in t or not any(
                opener <= c <= opener + 0xC0 for c in t[RESERVER]):
            print(f"    the opener {opener:#010x} does not reach the "
                  f"reserver {RESERVER:#010x}")
            bad += 1
    print(f"    both module-open paths reach the reserver {RESERVER:#010x}, "
          f"which checks {MAGIC[0]:#010x} and {MAGIC[1]:#010x} -- 'GBAM' "
          "and 'OD30' -- before reserving anything")
    for value in MAGIC:
        if rom.count(struct.pack("<I", value)) < 9:
            print(f"    {value:#010x} appears in fewer places than there "
                  "are modules")
            bad += 1
    print(f"    the gain zeroer {GAIN_ZEROER:#010x} has "
          f"{len(t.get(GAIN_ZEROER, []))} callers and none of them is the "
          "tick, so nothing re-silences an effect every frame")
    if any(TICK <= c <= TICK + 0x80 for c in t.get(GAIN_ZEROER, [])):
        bad += 1

    print("\n  the capacity is whatever the music leaves, capped at "
          f"{MEASURED['the cap on effect channels']}:")
    rows = capacity(rom)
    for row in rows:
        print(f"    module {row['module']}: {row['music channels']} music "
              f"channels, effects at {row['first']}.."
              f"{row['first'] + row['count'] - 1}, {row['free']} free"
              + ("  (capped)" if row["capped"] else ""))
    race = [r for r in rows
            if r["first"] == MEASURED["first effect channel in a race"]]
    if len(race) != 1 or race[0]["count"] != MEASURED[
            "effect channels in a race"]:
        print("    no single module predicts the race's reservation")
        bad += 1
    else:
        print(f"    module {race[0]['module']} is the only one that predicts "
              f"the race's first {race[0]['first']} and count "
              f"{race[0]['count']}, and the machine read exactly that")

    print("\n  asked for after the tick, and heard:")
    for label, got in ASKED_AFTER_THE_TICK.items():
        print(f"    {label}: "
              + ", ".join(f"{k} {v:#010x}" if k == "source" else f"{k} {v}"
                          for k, v in got.items()))
    for sid, want in HEARD.items():
        rec = next(r for r in book["records"] if r["id"] == sid)
        if "seconds" in want:
            states = rec["length"] / rec["rate"]
            over = (want["seconds"] - states) * CAPTURE_RATE
            print(f"    id {sid} lasted {want['seconds']:.4f} s against the "
                  f"{states:.4f} s its record states: "
                  f"{over:.0f} samples long, under one frame's "
                  f"{SAMPLES_PER_CAPTURED_FRAME}")
            if not 0 <= over < SAMPLES_PER_CAPTURED_FRAME:
                print("      which is no longer within a frame")
                bad += 1
        if "hz" in want:
            mine = fundamental(rom, book["data"] + rec["offset"],
                              rec["length"], rec["rate"])
            apart = abs(want["hz"] - mine["hz"]) / mine["hz"]
            print(f"    id {sid} came out at {want['hz']} Hz against "
                  f"{mine['hz']} Hz measured from the cartridge's bytes: "
                  f"{apart * 100:.1f}% apart")
            if apart > 0.02 or abs(mine["hz"] - want["bytes say"]) > 0.5:
                print("      the two measurements no longer agree")
                bad += 1
    for sid, want in ASKED_AFTER_THE_TICK.items():
        if "source" not in want:
            continue
        rec = next(r for r in book["records"]
                   if r["id"] == int(sid.split()[1].rstrip(",")))
        if int(rec["start"], 16) != want["source"]:
            print(f"    {sid}: the channel's source is not the record's own "
                  "start")
            bad += 1
        if rec["length"] << 12 != want["end word"]:
            bad += 1
        if "step" in want and (rec["rate"] << 12) // RACE_MIXER_RATE != want[
                "step"]:
            print(f"    {sid}: the step is not the rate over the race's "
                  f"{RACE_MIXER_RATE} Hz")
            bad += 1
    print("    every source, end word and step the channel got is the "
          "record's own arithmetic, exactly")
    print(f"    and forcing the record: {DEAD_FIELD_FORCED}")
    print("    the flag at +0x14 forced to 1: "
          + ", ".join(f"{k} = {v}" for k, v in FLAG_FORCED.items()))

    print(f"\n  the voice allocator {SECOND_ENTRY:#010x}, which this "
          "cartridge never calls, run for the first time:")
    for n, pas in enumerate(ALLOCATOR_PASSES, 1):
        print(f"    pass {n}: {pas}")
    hi, lo = struct.unpack_from("<2H", rom, DEAD_PASS - BASE)
    print(f"    the compare at {DEAD_PASS:#010x} is {hi:#06x} "
          f"{lo:#06x} -- cmp r5, r0 then bne, so pass 3's answer is thrown "
          "away")
    if hi != 0x4285 or (lo & 0xFF00) != 0xD100:   # cmp r5, r0 ; bne
        print("    which is not the instruction pair this rests on")
        bad += 1
    for label, got in ALLOCATED.items():
        print(f"    {label}: "
              + ", ".join(f"{k} {v}" for k, v in got.items()))
    refused = [k for k, v in ALLOCATED.items() if v.get("refused")]
    print(f"    {len(refused)} of the {len(ALLOCATED)} asks were refused, "
          "and each refusal is one of the passes failing for a stated "
          "reason")
    if len(refused) != 3:
        bad += 1

    print("\n  four effects at once, in the engine's own eight bits:")
    print(f"    {ADDITIVE['bytes compared']} buffer bytes from "
          f"{len(BUFFERS)} buffers of {BUFFER_BYTES_PER_FRAME}")
    print(f"    the four-way mix against the sum of the four single "
          f"contributions: {ADDITIVE['bytes differing at four channels']} "
          "bytes differ")
    print(f"    at two channels: "
          f"{ADDITIVE['bytes differing at two channels']} bytes differ")
    print(f"    the buffer peaked at {ADDITIVE['buffer peak at four channels']}"
          f" of {ADDITIVE['buffer rail']} with "
          f"{ADDITIVE['bytes on a rail']} bytes on a rail, so the mixer adds "
          "its channels exactly and nothing clipped")
    if (ADDITIVE["bytes differing at four channels"]
            or ADDITIVE["bytes on a rail"]
            or ADDITIVE["buffer peak at four channels"]
            >= ADDITIVE["buffer rail"]):
        bad += 1
    print(f"    the same comparison on the resampled capture disagrees on "
          f"{CAPTURE_RESIDUAL['four channels']}% of samples at four "
          f"channels and {CAPTURE_RESIDUAL['two channels']}% at two, in "
          f"{CAPTURE_RESIDUAL['bursts at four']} bursts of about "
          f"{CAPTURE_RESIDUAL['mean burst in samples']} samples -- one "
          f"mixer byte spans {CAPTURE_RESIDUAL['samples a mixer byte spans']}"
          " -- so that residual is downstream of the mixer, not in it")
    print(f"    and downstream of it, two things: the output rails at a "
          f"byte of {OUTPUT_RAIL_IN_BYTES}, which "
          f"{CLIPPED_SHARE['four channels']}% of the four-channel bytes "
          f"pass ({CLIPPED_SHARE['two channels']}% at two, "
          f"{CLIPPED_SHARE['the music alone']}% for the music), and a "
          f"jitter floor of {JITTER_FLOOR['samples']} samples of "
          f"{JITTER_FLOOR['of']:,}")
    print(f"      the floor was measured with four channels of zeros, which "
          f"changed {JITTER_FLOOR['buffer bytes differing']} buffer bytes; "
          f"one extra turn of a counting loop moves "
          f"{JITTER_FLOOR['one extra loop turn moves']:,} samples instead")
    if ADDITIVE["buffer peak at four channels"] <= OUTPUT_RAIL_IN_BYTES:
        print("      so nothing clipped after all")
        bad += 1
    if JITTER_FLOOR["buffer bytes differing"]:
        bad += 1
    if JITTER_FLOOR["samples"] >= JITTER_FLOOR["one extra loop turn moves"]:
        print("      and the loop moved less than the channels, so the "
              "floor is not a cycle effect")
        bad += 1

    print(f"\n  the volume an effect's gain is scaled by (spec section 38):")
    print(f"    the caller picks it at {VOLUME_DISPATCH_AT:#010x} by the "
          f"channel index against [player + {VOLUME_DISPATCH_ON:#06x}]: "
          f"[engine + {EFFECTS_VOLUME_FIELD:#06x}] at or above it, "
          f"[engine + {MUSIC_VOLUME_FIELD:#06x}] below")
    print(f"    that field is the effects setting at "
          f"{EFFECTS_SETTING_AT:#010x} shifted by {EFFECTS_VOLUME_SHIFT}, "
          f"written by {EFFECTS_VOLUME_SETTER:#010x} with no clamp, so the "
          f"default {EFFECTS_SETTING_DEFAULT} gives "
          f"{EFFECTS_SETTING_DEFAULT << EFFECTS_VOLUME_SHIFT} against the "
          f"music's ceiling of {MUSIC_VOLUME_CLAMP}")
    if EFFECTS_SETTING_DEFAULT << EFFECTS_VOLUME_SHIFT \
            != EFFECTS_VOLUME_MEASURED:
        print("      which is not what the field measured")
        bad += 1
    if EFFECTS_VOLUME_MEASURED <= MUSIC_VOLUME_CLAMP:
        print("      and the effects no longer reach past the music's clamp")
        bad += 1
    print(f"    held at zero for 400 frames with four effects at gain 72:")
    for label, (peak, non_zero) in VOLUME_HELD_AT_ZERO.items():
        print(f"      {label:26} peak {peak:3d}, {non_zero:6d} non-zero "
              f"bytes of {VOLUME_IDENTICAL['of']:,}")
    if VOLUME_HELD_AT_ZERO["the effects volume"] \
            != VOLUME_HELD_AT_ZERO["nothing, the music alone"]:
        print("      but zeroing it no longer leaves the music alone")
        bad += 1
    got, of = VOLUME_IDENTICAL["frames"]
    print(f"      and that row is identical frame by frame: {got} of {of}, "
          f"{VOLUME_IDENTICAL['differing bytes']} differing bytes")
    if got != of or VOLUME_IDENTICAL["differing bytes"]:
        bad += 1

    print(f"\n  the flag at a record's +{FLAG_FIELD:#04x} "
          f"(spec section 47):")
    print(f"    its branch at {FLAG_BRANCH:#010x} writes "
          f"{len(FLAG_WRITES)} words:")
    for off, what in sorted(FLAG_WRITES.items()):
        print(f"      +{off:#04x}  {what}")
    print(f"    the channel's copy at +{FLAG_COPY_FIELD:#04x} has "
          f"{len(FLAG_COPY_WRITERS)} writers -- "
          + ", ".join(f"{w:#010x}" for w in FLAG_COPY_WRITERS)
          + f" -- and {FLAG_COPY_READERS} readers in the whole cartridge")
    if FLAG_COPY_READERS or len(FLAG_COPY_WRITERS) != 2:
        bad += 1
    for at in FLAG_COPY_WRITERS:
        half = struct.unpack_from("<H", rom, at - BASE)[0]
        if (half & 0xFF00) != 0x3000 or (half & 0xFF) != FLAG_COPY_FIELD:
            print(f"    but {at:#010x} no longer adds "
                  f"{FLAG_COPY_FIELD:#04x} to a register")
            bad += 1
    if struct.unpack_from("<2H", rom, FLAG_END_MATH - BASE) != (0x0040,
                                                                0x3840):
        print(f"    and the end word's arithmetic at {FLAG_END_MATH:#010x} "
              f"has moved")
        bad += 1
    for what, result in FLAG_RUNS.items():
        print(f"    {what}: {result}")
    if sorted(FLAG_RUNS.values()).count("identical") != 2:
        bad += 1
    print(f"    the pokes landed -- the channel read back "
          f"{FLAG_POKES_LANDED[0]:#x} and {FLAG_POKES_LANDED[1]:#x} -- over "
          f"{FLAG_GARBAGE_POKES} of them, and the capture did not move")

    print("\n  what the two captures of the title's film measured (the game "
          "does play its effects, audio spec section 102):")
    for k, v in MEASURED.items():
        shown = f"{v:#010x}" if k.endswith("pointer") else v
        print(f"    {k}: {shown}")
    print(f"    scenes in which silencing the sequencer gave silence: "
          f"{SCENES_SILENCED}")
    print(f"    forcing the id at the dispatcher's door: "
          f"{FORCED_AT_THE_DOOR}")
    if MEASURED["non-zero samples left in the capture"]:
        print("    something survived the silencing; this is now wrong")
        bad += 1
    return bad


def report(rom: bytes) -> None:
    t = bl_targets(rom)
    ids = MEASURED["sound ids"]
    book = directory(rom)
    print("the sound-effect path, outermost first:\n")
    print(f"   {DISPATCHER:#010x}  the dispatcher, "
          f"{len(t.get(DISPATCHER, []))} callers")
    print(f"   {CHAIN:#010x}  the event-to-id chain inside it, which the "
          f"switch at [[{REMAP_SWITCH[0]:#010x}] + {REMAP_SWITCH[1]:#05x}] "
          f"turns off -- and it read {MEASURED['the remap switch']}")
    print(f"   {REMAPPER:#010x}  the wrapper, "
          f"{len(t.get(REMAPPER, []))} caller")
    print(f"   {ENTRY:#010x}  the entry, "
          f"{len(t.get(ENTRY, []))} caller")
    print(f"   {SECOND_ENTRY:#010x}  a second entry with the same record "
          f"reads, {len(t.get(SECOND_ENTRY, []))} callers")
    print(f"   {LOADER:#010x}  the loader, which fills the directory "
          f"pointer from the blob at {BASE + COUNT_AT:#010x}")
    print("\n   event -> sound id, if the switch were set:")
    for e, i in sorted(chain(rom).items()):
        print(f"      {e:3d} -> {i:3d}")
    print(f"\n   the channel each of the {ids} ids asks for:")
    chans = channels(rom, ids)
    for a in range(0, ids, 10):
        print("      ids " + " ".join(f"{i:3d}"
                                      for i in range(a, min(a + 10, ids))))
        print("          " + " ".join(f"{c:3d}" for c in chans[a:a + 10]))

    print(f"\n   the directory: {book['count']} records of {RECORD} bytes at "
          f"{BASE + book['directory']:#010x}, waveform at "
          f"{BASE + book['data']:#010x}, {book['span']} bytes\n")
    print("      id   start         bytes    rate   step    loop        "
          "chan  waveform")
    for rec in book["records"]:
        loop = (f"{rec['loop_start']}..{rec['loop_start'] + rec['loop_end']}"
                if rec["loops"] else "-")
        if rec["placeholder"]:
            what = "placeholder"
        else:
            f = fundamental(rom, book["data"] + rec["offset"],
                            rec["length"], rec["rate"])
            what = (f"pitched, {f['hz']} Hz" if f["pitched"]
                    else f"noisy (score {f['score']})")
        print(f"     {rec['id']:3d}   {rec['start']}  {rec['length']:7d}  "
              f"{rec['rate']:6d}  {rec['step_at_the_mixer_rate']:5d}  "
              f"{loop:11s}  {chans[rec['id']]:3d}   {what}")

    quiet, control, tested = tails(rom, book)
    print(f"\n   one-shot records that end quiet: {quiet} of {tested}; "
          f"the same lengths from the game's code: {control} of {tested}")
    print(f"\n   measured: the four effect channels never sounded over "
          f"{MEASURED['frames of input with no effect channel sounding']} "
          "frames of input; with every note of every module turned into a "
          f"rest the capture held "
          f"{MEASURED['non-zero samples left in the capture']} non-zero "
          f"samples of {MEASURED['samples captured']:,} in "
          f"{SCENES_SILENCED} scenes; and forcing the id at the "
          f"dispatcher's door left the capture {FORCED_AT_THE_DOOR}.")
    print("   the race of those captures was the title's film, which asks "
          "for none: the menus and the races do (audio spec, section 102).")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rom", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--output",
                    help="write the thirty sounds as WAVs and a manifest")
    args = ap.parse_args(argv)
    rom = Path(args.rom).read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if args.check:
        bad = check(rom)
        print("\n  " + ("all checks pass" if not bad
                        else f"{bad} check(s) failed"))
        return 1 if bad else 0
    if args.output:
        return extract(rom, Path(args.output), digest)
    report(rom)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
