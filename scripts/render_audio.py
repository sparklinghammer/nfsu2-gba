"""Render a GBAModPlay module from the cartridge to a WAV file.

``decode_modules.py`` decoded what the sequencer stores and
``extract_audio_samples.py`` cut the samples out of a running machine. This
tool turns both into sound, and needs nothing from a running machine to do
it. Three things had to be measured or found first.

**The step is a 20.12 fixed point on bytes.** The channel record in EWRAM at
``0x0200F4FC`` holds the step at ``+0x08`` and a running position at
``+0x04``. Over seven consecutive frames of the attract race the position
advanced by exactly ``step * 176`` each frame, on both live channels
(``4318 * 176 = 759,968`` and ``4075 * 176 = 717,200``, no remainder), and
the word at ``+0x0c`` -- where the sample ends -- was exactly
``length * 4096`` for both (``5046 * 4096 = 0x013B6000``,
``5045 * 4096 = 0x013B5000``). So the mixer adds the step once per output
sample, writes 176 output samples a video frame, and reads the sample byte
at ``position >> 12``. A 258-byte square wave written over slot 24 agrees by
ear: 11,081.7 Hz playback for step 4318 predicts a 42.95 Hz tone, a
zero-crossing count inside one note gave 44.8 Hz, which at nine crossings is
that measurement's own resolution, and it rules out 2048 and 8192 -- each a
factor of two off.

**Sample slot 0 is not a sample. It is the table of instruments**, 3,072
bytes of twelve-byte records at ROM ``0x0431FC``, record *i* describing slot
*i + 1*:

===========  ====  ==================================================
``+0x00``    u16   the sample's length in bytes
``+0x02``    u16   a fine pitch offset, sixteen units to a rung
``+0x04``    u16   the volume a note starts at, never above 64
``+0x06``    u16   loop start, zero when the sample does not loop
``+0x08``    u16   loop length; start plus length is the sample's own
``+0x0a``    u16   a pitch offset in semitones, eight rungs to the unit
===========  ====  ==================================================

Ninety records, and the two that read as all zeros are exactly the two slots
the bank leaves empty. The lengths agree with the manifest on 87 of 88, and
the 88th is the one length the manifest could not bound -- slot 90, 11,335
bytes. Every sample's start then falls out of the table: slot 1 begins where
slot 0 ends and each slot where the one before it ended, **88 of 88** against
the manifest. So the cartridge describes its own bank, and the table the
player builds in RAM adds nothing.

**Pitch is counted in rungs**, a rung being an eighth of a semitone, the
pitch ladder's own unit. A slot's offset is ``semi * 8 + fine / 16`` rungs,
and the tag moves sixteen rungs -- two semitones -- per unit, as section 11
of the spec measured. Sweeping the instrument over module 3 while holding
tag ``0x18`` gave four distinct steps, and this model reproduces **46 of 47**
swept slots exactly, the odd one out by a single unit at 5,135.

**Bit 7 of a note value is the odd semitone**, and the step table above was
measured with it set. Clearing it drops the step by exactly eight rungs --
4318 to 4075, 2720 to 2567, 4135 to 3903, 3282 to 3097, 4105 to 3875 --
five instruments over two tags, while the retrigger count, the sample
pointer and the gain all stay as they were. So it is not a flag on the
instrument: the low seven bits are the instrument either way, and bit 7 is
what makes the scale chromatic instead of whole-tone. The music settles it.
Read without the bit, every interval in the cartridge is even: 1,907
intervals, eleven tritones, and not one third, fourth or fifth. Read with
it, the minor thirds (26), fourths (15), fifths and semitones (14) appear
and the tritones go.

**Volume** is the record's own, and the volume column overrides it: a column
value of 1 or more becomes a gain of ``value - 1``, measured over twelve
values on both channels, and a column value of 0 leaves the gain alone --
which is why a channel with no volume event rests at the record's volume,
64 and 48 on the two channels of the attract race.

**Stream 3 is ProTracker's effect column**, and every tag was identified by
what it moves rather than by the resemblance. Module 3 writes no non-zero
tag of its own, which makes it the bench: force one pair on all of its
stream-3 triples, hold the note column at one instrument and one tag and the
volume column at 0, and watch the channel record and the sequencer's own
counters -- the row index at EWRAM ``0x0200F4E8``, which advances once every
seven frames, and the order index at ``0x0200F4EC``, once every sixty-four
rows.

============  =====================  =========================================
tag           effect                 the parameter, as measured
============  =====================  =========================================
``1``         portamento up          ``value / 2`` rungs a tick
``2``         portamento down        ``value / 2`` rungs a tick
``3``         tone portamento        the same rate, towards the row's note
``4``         vibrato                low nibble the depth, high the phase
                                     rate; the routine is at ``0x08137868``
``10``        volume slide           low nibble off the gain a tick, high on
``11``        position jump          the order index
``12``        set volume             the gain, as it stands
``13``        pattern break          the row index
``15``        set speed or tempo     under 32 the speed, else the tempo
============  =====================  =========================================

The slide law is exact: over values 1, 2, 4, 8 and 15 in both directions the
step moves ``value / 2`` rungs a tick, ten measurements each within half a
per cent, which is a sixteenth of a semitone per unit of value. Tag 15's
split is exact too: value 3 doubles the row rate, 6 leaves it, 12 halves it,
125 leaves it and 250 doubles it. Tags 11 and 13 write their value straight
into the counter -- order 2, 5 and 9 for the one, row 0, 8 and 40 for the
other.

Three of the nine never appear in this cartridge (11, 12 and 15); they are
here because the same sweep that identified the six that do appear
identified them, and leaving a measured result out would be the odd choice.

**The vibrato is the one effect read out of the code rather than fitted.**
Its table is in the cartridge at ROM ``0x756E8C`` -- thirty-two bytes of a
half sine, ProTracker's own -- and the routine at ``0x08137868`` says what
to do with it::

    index   = (phase >> 2) & 0x1f
    eighths = (depth * table[index]) >> 5      # eighths of a rung
    down if phase <= 31, up if phase > 31
    phase   = (phase + ((rate + 4) >> 1)) & 0x3f

That ``+ 4`` before the shift is what made the phase rate look lawless from
outside: it gives 2, 3, 3, 4, 5, 6, 7, 9 index steps for rates 1, 2, 3, 4,
6, 8, 11 and 15, which no proportional rule fits. With it, the arithmetic
reproduces **480 of 480** steps read off the running channel across ten
parameter values, worst error 0.024 per cent.

**The pitch is the engine's index, excursions and all.** A note's own step
comes from the chain of section 32 -- index_for then step_from_index
-- and a slide or a vibrato moves the **index** as the engine does, by its
two excursions at channel +0x80 and +0x84: their sum with the index
was the step on **21,629 of 21,629** readings of the one module that uses
the pitch effects, and the renderer's own state matched the engine's row
for row on **4,134 of 4,134**. Each module is also rendered at the mixing
rate the engine gives it, MODULE_RATES, which --rate overrides.

**A row's length has two truncations, not one.** The engine keeps
``(tempo * 50) / 125`` on the player at ``+0x1C`` and
``(speed * rate) / that`` at ``+0x24``, both integer divisions, so the
one-step ``round(rate * 2.5 / tempo)`` per tick is only right where the
tempo is a multiple of five. Read off the player with the module literal
pointed at each index in turn, the law is exact in **all nine** modules:
module 3's row is 1,261 samples at 10,512 Hz, which is the **119.96 ms**
the capture of section 4 measured and the one-step model missed by a tenth
of a millisecond, and module 7's tempo of 117 loses 0.8 of a divisor and
drifted a row every forty. This tool computes the engine's row, and its
ticks run on through the rows on a countdown of their own, as the engine's do.

**What comes out is the engine's own buffer, byte for byte**, for the nine
modules (section 106): ``music_model.py`` mixes them as the driver's routines
do, ``probe_music_mix.py`` compares it with the game's buffer.

**The level this renders at is a player setting.** The mixer multiplies each
channel's gain by ``[engine + 0x1BAC]``, and that word is written by one
six-instruction accessor at ``0x081360EC`` whose nine callers all compute
their argument from the music setting at IWRAM ``0x0300595C`` -- the low
nibble of profile + ``0x14E``, 4 by default. A scene start passes
``min(8 * s, 63)`` and a standalone refresher passes ``min(9 * s, 63)``, so
the 36 this tool uses and the 32 a race shows are one setting through two
scalings, swept exact on all nine settings. An effect channel is scaled by
``[engine + 0x1BB0]`` instead, from the other nibble, which is why this
tool's constant is the music volume and not a master one.

Usage::

    render_audio.py --rom ROM --check
    render_audio.py --rom ROM --module 3 --output out/audio/module3.wav
    render_audio.py --rom ROM --module 3 --output out/audio/module3.wav \\
        --compare captured.wav

Writes a 16-bit mono WAV at the mixer's own 10,512 Hz. Nothing is resampled
and nothing is filtered, so what comes out is what the engine's own buffer
would hold, bar the hardware's 8-bit width.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import struct
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from decode_modules import (                                  # noqa: E402
    AT_CHANNELS, AT_ORDER_LIST, AT_PATTERN_OFFSETS, AT_ROWS, AT_SPEED,
    AT_TEMPO, BANK_AT, PATTERNS_AT, REST_TAG,
    block, expand, module_starts, u32,
)

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

MIXER_RATE = 10512             # rate 0 of the table at 0x7574E0
SAMPLES_PER_FRAME = 176        # the same row of the table at 0x7574F2
STEP_UNIT = 4096               # read off the machine; see above
VOLUME_FULL = 64               # the top of the tracker's volume column

# A row's length, as the engine computes it: two truncations, not one.
# `[player + 0x1C] = (tempo * 50) / 125` and then
# `[player + 0x24] = (speed * rate) / [player + 0x1C]`, both integer, so a
# tempo that is not a multiple of five loses up to a tick's worth of
# divisor. Read off the player in every module and exact in all nine.
ROW_NUMERATOR, ROW_DENOMINATOR = 50, 125
ROW_FIELDS = {0x1C: "the divisor, (tempo * 50) / 125",
              0x24: "the row, (speed * rate) / the divisor",
              0x30: "the tick, the row divided by the speed",
              0x14: "the speed", 0x3C: "the tempo"}
# what the player held per module, with the rate it ran at: the rate is the
# module's, not the scene's -- module 7 runs at 21,024 Hz on the very screen
# that runs module 3 at 10,512, and it is also the only module of eight
# channels. (module: channels, speed, tempo, rate, divisor, row)
MODULE_TIMING = {0: (2, 6, 125, 10512, 50, 1261),
                 1: (2, 6, 107, 10512, 42, 1501),
                 2: (1, 6, 160, 10512, 64, 985),
                 3: (2, 6, 125, 10512, 50, 1261),
                 4: (2, 6, 125, 10512, 50, 1261),
                 5: (2, 6, 125, 10512, 50, 1261),
                 6: (2, 6, 100, 10512, 40, 1576),
                 7: (8, 3, 117, 21024, 46, 1371),
                 8: (1, 6, 120, 10512, 48, 1314)}
MODULE_RATES = {index: timing[3] for index, timing in MODULE_TIMING.items()}
ROW_LAW_READINGS = (9, 9)
# and what the old one-step model gave, where it differed: the row in
# samples at this tool's own rate, model against the engine's law
ROW_MODEL_WAS = {0: (1260, 1261), 1: (1476, 1501), 2: (984, 985),
                 3: (1260, 1261), 4: (1260, 1261), 5: (1260, 1261),
                 6: (1578, 1576), 7: (675, 685), 8: (1314, 1314)}

# The mixer's own per-channel arithmetic. This was first measured by
# filling one sample with a constant, silencing the other channel and
# reading the buffer the sound DMAs play from, and fitted as
# `(sample * gain * 9) >> 12` -- exact on 75 of 79 readings and one unit
# high at four, which no single divisor could absorb. It has since been read
# out of the routine itself (spec section 37), an ARM function the engine
# installs in IWRAM and calls through a pointer at `[engine + 0x38]`:
#
#     effective = (((gain * V1) >> 6) * V2 >> 6) * V3 >> 6
#     contribution = (effective * sample) >> 8
#
# with V1 = [engine + 0x1BAC] -- 36 in the menus, 32 in a race -- and
# V2 = [engine + 0x1BA8] and V3 = [engine + 0x50] both 64, so the second and
# third stages are identities here. **The gain is truncated before it meets
# the sample**, which is exactly why no divisor fitted: at V1 = 36 the two
# laws agree wherever `gain * 36` is a multiple of 64 and differ by a unit
# where it is not, which is the four misses -- gains 4, 8, 12 and 40.
# Verified against the machine on 1,079 of 1,079 readings, thirteen sample
# values including -128 and 83 gains.
MIXER_VOLUME = 36                 # [engine + 0x1BAC] in the menus
MIXER_VOLUME_IN_A_RACE = 32       # and what the same word holds in a race
MIXER_GAIN_SHIFT = 6              # each of the three scalings
MIXER_SHIFT = 8                   # the `asr #8` before the accumulate
MIXER_MULTIPLIER = 9              # the fitted law, kept for the record
MIXER_FITTED_SHIFT = 12


def contribution(sample: int, gain: int) -> int:
    """One channel's addition to a buffer byte, as the engine computes it.

    MIXER_VOLUME is the music volume, which is the first factor for a
    module channel. The caller picks it by channel index: an effect
    channel takes MIXER_EFFECTS_VOLUME instead (spec section 38). This
    tool renders modules, so the music volume is the right one here.
    """
    return (((gain * MIXER_VOLUME) >> MIXER_GAIN_SHIFT) * sample) \
        >> MIXER_SHIFT
BUFFER_LOW, BUFFER_HIGH = -128, 127     # the mixer's buffer is signed bytes
BUFFER_TO_16 = 256                      # losslessly, to fill a 16-bit WAV
# Direct sound B plays the same buffer as A, which doubles the analogue
# level by exactly 2.000 and is a constant gain, so the render folds it into
# full scale rather than clipping on it.
DIRECT_B_FACTOR = 2
# What the machine makes of one of those bytes, measured by planting a
# constant run in the half of the ring the DMA is playing (spec section 36):
# 384 units of output a byte with both FIFOs routed, 192 with B unrouted,
# and two rails that are not symmetric. So the clamp is on the sum of the
# two FIFOs and the engine's usable byte is 64, not 128 -- the price of the
# doubling above. This render still clamps at the buffer's own range,
# because this cartridge's music peaks at 36 and never reaches either
# figure; a render of four sound effects at gain 72, which reach 104, would
# be louder than the machine.
# Where that routine lives, and how it is reached: a one-instruction
# veneer in the ROM, `bx r3`, with r3 = [engine + 0x38], which the engine
# fills with an IWRAM address of its own allocating. So the mixer is ARM
# code in RAM and no scan of the cartridge's Thumb could have found it.
MIXER_VENEER = 0x08141360
MIXER_FIELD = 0x38
MIXER_IN_IWRAM = 0x03005B10
MIXER_BYTES = 160
MIXER_SOURCE_IN_ROM = 0x141428
MIXER_PATCHED_WORD = (0x24, 0x00000FFF, 0xFFFFFFFF)
MIXER_CALLER = 0x08136D3C
MIXER_GAIN_WORDS = {0x1BAC: "the music volume, 36 in the menus, 32 in a race",
                    0x1BA8: "64 in both scenes measured",
                    0x50: "the fade, bumped by 3 a frame to 0x40"}
# Where the first factor comes from, read in spec section 38. One accessor
# of six instructions writes each volume, and all of its callers compute
# the argument from one IWRAM word -- the music setting at 0x0300595C, the
# low nibble of profile + 0x14E. A scene start passes min(8 * s, 63) and
# the standalone refresher passes min(9 * s, 63), which is the whole of the
# difference between the menus' 36 and a race's 32: one setting of 4.
MUSIC_SETTING_AT, EFFECTS_SETTING_AT = 0x0300595C, 0x0300554C
SETTING_DEFAULTS = {"music": 4, "effects": 8}
SETTING_IN_PROFILE = (0x14E, "low nibble music, high nibble effects")
VOLUME_SETTERS = {0x1BA8: 0x081360D8, 0x1BAC: 0x081360EC, 0x1BB0: 0x08136100}
VOLUME_CALL_SITES = {0x1BA8: 8, 0x1BAC: 9, 0x1BB0: 9}
VOLUME_SHIFT = 3                  # the `lsls #3` every call site performs
VOLUME_CLAMP = 63                 # on the music only; the effects have none
VOLUME_REFRESHER = {"music": 0x080FD0F8, "effects": 0x080FD118}
VOLUME_REFRESH_FACTOR = 9         # (s << 3) + s, where a scene start uses 8
VOLUME_SWEEP = {"readings": 10, "exact": 10, "settings": tuple(range(9))}
# And what steps the setting down before a race: nothing does. A screen
# handler computes it from the front end's own fade counter (spec section
# 43) and applies it with the refresher, which is why the field followed at
# nine times each value:
#     [0x0300595C] = (|[0x030057DC]| * [[0x030058AC] + 0x380]) >> 4
# with the counter set to +-16 by dozens of sites -- its sign is the fade's
# direction -- and walking to 0 two units at a time. When it reaches 0 the
# same handler writes the saved setting back, which is the restore.
FADE_COUNTER_AT = 0x030057DC
FADE_PROFILE_PTR, FADE_SAVED_AT = 0x030058AC, 0x380
FADE_SHIFT = 4                  # the counter is in sixteenths
FADE_HANDLER = 0x0810C9BC       # and 0x0810CAB6 is where it does this
FADE_RESTORE_AT = 0x0810CAF0
# the handler has no `bl` caller: it is a Thumb pointer in the front end's
# dispatch table, the third time in this project that a scan for callers
# came up empty because the thing is reached through a table or a pointer
FADE_HANDLER_TABLE, FADE_HANDLER_CALLERS = 0x08786CE4, 0
FADE_COUNTER_STORES = 46        # every one of them sets +-16 or 0
# measured, with the law checked on each frame the setting changed:
# (what was forced, the sequence the setting took, changes the law held on)
FADE_RUNS = {"nothing": ((4, 3, 2, 1, 0, 4), 4),
             "the counter to -8 at frame 1632": ((4, 3, 2, 1, 0, 4), 4),
             "the saved setting to 8": ((4, 7, 6, 5, 4, 3, 2, 1, 8), 7)}
# And who puts the setting in profile + 0x380 (spec section 44): another
# front-end screen handler, in the same dispatch table as the fade's. At
# 0x0810C062 it snapshots four IWRAM words into four consecutive profile
# words and then clears three of the sources, the live music setting being
# the last word saved.
SAVE_HANDLER, SAVE_AT = 0x0810C018, 0x0810C062
SAVE_HANDLER_TABLE, SAVE_HANDLER_CALLERS = 0x08786C7C, 0
SAVE_BLOCK = {0x374: None,                  # a word the handler computed
              0x378: 0x030000B4,
              0x37C: 0x03005590,
              0x380: 0x0300595C}            # the live music setting
SAVE_CLEARS = (0x030061D4, 0x030000B4, 0x03005590, 0x03006168,
               0x03006130, 0x03006154)
# forcing the live setting before the snapshot carried through to the fade:
# (what the profile then held, the sequence the setting took)
SAVE_RUNS = {"nothing": (4, (4, 3, 2, 1, 0, 4)),
             "the live setting to 6": (6, (6, 5, 4, 3, 2, 1, 0, 6))}
# and the persistent nibble of section 38 is a different thing: in these
# walks profile + 0x14E read 0x00 throughout -- no save file -- while the
# live setting was the default 4, so the nibble never fed it here at all
NIBBLE_IN_THESE_WALKS = 0x00
# The save itself, read in spec section 45 -- and a correction: the nibble
# byte is **not** in the profile. The loader's r8 is the 504-byte save
# block the checker read, so the byte it splits is at BLOCK + 0x14E. The
# cartridge declares EEPROM_V124 at ROM 0x08756E4C and the checker reads 63
# pages of 8 bytes bit-serially through DMA3, then gates the loader on a
# checksum: the sum of the bytes at +0x000..+0x1F3 plus 0xBADDC0DE against
# the word at +0x1F4.
SAVE_CHECKER, SAVE_LOADER = 0x0810F808, 0x0810F418
SAVE_COMPARE_AT = 0x0810F916         # the `bne` that refuses a bad save
SAVE_MAGIC = 0xBADDC0DE
SAVE_BLOCK_BYTES, SAVE_SUMMED, SAVE_SUM_AT = 0x1F8, 0x1F4, 0x1F4
SAVE_NIBBLE_AT = 0x14E               # in the BLOCK, not the profile
SAVE_PAGES, SAVE_PAGE_BYTES = 63, 8  # 63 * 8 = 504 = the block
SAVE_TYPE_AT, SAVE_TYPE = 0x08756E4C, b"EEPROM_V124"
SAVE_READ_ROUTINES = (0x081359A4, 0x08135BC8)
SAVE_DMA_SOURCE = 0x040000D4
SAVE_READ_FRAMES = (6, 55)           # the boot read, by the flag at 0x03006264
# with that one compare turned into a nop the loader runs on whatever was
# read, and the byte it found was 0xFF -- so the split of section 38 ran on
# the machine for the first time and gave both nibbles of it
NIBBLE_FORCED = {"the byte read": 0xFF, "music": 15, "effects": 15}
# what could not be done: seed the save. Every plant left the read at 0xFF,
# because this core's save buffer cannot be written from outside after its
# own init -- a harness limit, not the game's.
SAVE_PLANTS_TRIED = ("frame 0, before any frame ran", "frame 8",
                     "frame 300", "frame 1650",
                     "tiled over all 131,072 bytes")
VOLUME_SWEPT = {0: 0, 1: 8, 2: 16, 3: 24, 4: 32, 5: 40, 6: 48, 7: 56, 8: 63}
VOLUME_FROM_THE_GAME = {4: 36, 3: 27, 2: 18, 1: 9, 0: 0}
# and the second volume: an effect channel is scaled by this field instead,
# chosen by comparing the channel index against [player + 0x0B94]
MIXER_EFFECTS_VOLUME = 64         # [engine + 0x1BB0] with the setting at 8
EFFECTS_VOLUME_FIELD = 0x1BB0
VOLUME_DISPATCH_AT, VOLUME_DISPATCH_ON = 0x08136EFA, 0x0B94
# held at zero for 400 frames of a race with four effects firing: the music
# volume leaves the effects at full, the effects volume leaves the music
# bit-identical to a run with nothing fired
VOLUME_HELD_AT_ZERO = {"nothing, the music alone": (21, 219799),
                       "nothing, four effects": (104, 274267),
                       "the effects volume": (21, 219799),
                       "the music volume": (104, 270015),
                       "both": (2, 191)}
VOLUME_IDENTICAL = {"frames": (400, 400), "differing bytes": 0,
                    "of": 281600}
MIXER_SWEEP = {"readings": 1079, "exact": 1079, "sample values": 13,
               "gains": 83}
# the four points the fitted law missed, and what the real one gives
MIXER_MISSES = {4: (2, 0, 1), 8: (4, 1, 2), 12: (6, 2, 3), 40: (22, 10, 11)}
# and what it does past eight bits: `strb` cannot clamp, so it wraps
MIXER_WRAPS = {600: -108, 700: -83, 800: -58, 1000: -8, 1200: 41}
MIXER_WRAP_READINGS = (11, 11)
# and what reading the routine did to this tool's own output: each module
# rendered both ways over 20 seconds, the share of samples that moved, and
# the peak before and after, which never moved
RENDER_CHANGED = {0: 6.96, 1: 0.00, 2: 0.07, 3: 0.00, 4: 0.51, 5: 5.67,
                  6: 0.00, 7: 5.33, 8: 0.00}
RENDER_PEAKS = {0: 22, 1: 23, 2: 18, 3: 26, 4: 22, 5: 22, 6: 18, 7: 35,
                8: 18}
# and the same measurement for the row length read in spec section 39: the
# share of samples that moved over the same twenty seconds, and the peak
# before and after. Nearly everything moves, because a row that is one
# sample longer shifts every row after it; module 8 is the control, since
# the two laws agree on its tempo of 120 and nothing of it moved at all.
ROW_LAW_CHANGED = {0: 89.31, 1: 82.00, 2: 86.16, 3: 93.01, 4: 87.11,
                   5: 88.34, 6: 76.62, 7: 87.13, 8: 0.00}
ROW_LAW_PEAKS = {0: (22, 22), 1: (23, 23), 2: (18, 18), 3: (26, 26),
                 4: (22, 18), 5: (22, 22), 6: (18, 19), 7: (35, 34),
                 8: (18, 18)}
ROW_LAW_WINDOW = 20            # seconds, the same window as the table above

# The end-to-end check of the level, extended from one module to nine
# (spec section 39). The menus' module literal is pointed at each index in
# turn, every frame is checked against the player's own module pointer, and
# the engine's buffer peak is taken over the frames that pass -- about
# 7,400 to 9,000 frames a module, in forty-second visits between attract
# races. Section 27's one figure that did not match, module 7's 35 against
# "the engine's 26", was a race measured at volume 32 over eleven seconds
# before the attract demo ended and module 3 came back under the same
# (order, row) keys. Measured this way the engine reaches 35 too.
ENGINE_PEAKS = {0: 22, 1: 23, 2: 18, 3: 26, 4: 22, 5: 22, 6: 27, 7: 35,
                8: 18}
RENDER_PEAKS_LONG = {0: 22, 1: 23, 2: 18, 3: 26, 4: 23, 5: 29, 6: 28,
                     7: 34, 8: 18}
# and the same two sides compared per row, which drops the rows the engine
# never reached: (rows in common, exact, within 2, mean |difference|), with
# the engine's peak over those rows against this tool's
ROW_AGREEMENT = {0: (354, 314, 350, 0.21, 22, 22),
                 1: (298, 270, 289, 0.26, 23, 23),
                 2: (445, 395, 433, 0.26, 18, 18),
                 3: (355, 296, 319, 0.63, 26, 26),
                 4: (352, 333, 348, 0.10, 22, 22),
                 5: (355, 313, 344, 0.25, 22, 22),
                 6: (280, 263, 274, 0.14, 27, 27),
                 7: (767, 485, 718, 0.60, 35, 35),
                 8: (235, 222, 227, 0.16, 18, 18)}
ROW_AGREEMENT_TOTAL = {"rows": 3441, "exact": 2891, "within 1": 3206,
                       "within 2": 3302, "mean": 0.34}
# the engine's own pitch state, matched row for row on module 7 -- the only
# module that uses the pitch effects -- with the renderer carrying the
# index and the two excursions instead of scaling a step (section 41).
# The dropped rows are the ones where the render had not triggered that
# voice yet, the engine having joined the module before the window opened.
PITCH_STATE_MATCH = {"rows": 4134, "index": 4134, "slide": 4134,
                     "vib": 4134, "total": 4134, "step": 4134,
                     "dropped": 131}
# and what rendering module 7 at the rate the engine runs it at did:
# (rows exact before, after, mean before, after, peak before, after)
MODULE_SEVEN_RATE = (187, 485, 1.48, 0.60, 34, 35)
# the three corrections of section 40 in order, each measured on the same
# 3,441 rows: keying by the render's own trail instead of order * 64 + row,
# then the engine's pitch chain instead of a float power of two, then the
# engine's own loop arithmetic. (rows exact, mean |difference|)
AGREEMENT_STAGES = {"keyed by the trail": (2432, 0.59),
                    "and the engine's pitch chain": (2506, 0.57),
                    "and the engine's loop": (2589, 0.53),
                    "and the pitch on its index": (2593, 0.53),
                    "and each module at its own rate": (2891, 0.34)}
# what each of the two arithmetic fixes did to the module that needed it:
# (rows exact before, after, mean before, after)
MODULE_EIGHT_PITCH = (185, 222, 0.33, 0.16)
MODULE_FOUR_LOOP = (251, 333, 0.38, 0.10)
# and this tool's own peaks now, over the two windows it was measured on
RENDER_PEAKS_NOW = {0: 22, 1: 23, 2: 18, 3: 26, 4: 20, 5: 22, 6: 19,
                    7: 33, 8: 18}
RENDER_PEAKS_LONG_NOW = {0: 22, 1: 23, 2: 18, 3: 26, 4: 22, 5: 29, 6: 28,
                         7: 34, 8: 18}
# Module 8 was read as the worst of the nine -- 76 of 191 rows exact, mean
# 2.02 -- by keying the render's rows as `order * 64 + row`. It is the only
# module in the cartridge whose patterns break early: all five break at row
# 47, so it renders 240 rows where that key expects 320, and the engine
# agrees with the break and plays rows 0..47 of each order. Keyed by the
# render's own trail it is 185 of 235 exact at a mean of 0.33, and the
# other eight, which break nothing, do not move at all (spec section 40).
ROW_AGREEMENT_WAS = {8: (191, 76, 125, 2.02)}
# These figures are worth what their reading is worth (spec section 106): a
# video frame's peak filed under the row the frame ends in puts a row's end
# in the next one. Done to the engine's exact bytes it is out by this much a
# row, on average over the whole module: (rows, exact, mean |difference|),
# from probe_music_mix.py, which finds no byte apart in any of the nine.
PEAK_READING_ALONE = {0: (510, 480, 0.08), 1: (318, 301, 0.11),
                      2: (638, 584, 0.19), 3: (766, 669, 0.42),
                      4: (830, 824, 0.01), 5: (766, 673, 0.21),
                      6: (446, 437, 0.04), 7: (766, 618, 0.33),
                      8: (238, 226, 0.15)}
ROWS_PER_PATTERN = 64          # what the key assumed
MODULE_EIGHT_BREAKS = (5, 47)  # all five patterns, at row 47
MODULE_EIGHT_ROWS = (240, 320)  # rendered against order * rows
# the buffer is read after the frame runs while the row is read with it, so
# the reading lags by one row; the shift was scanned, not assumed, and the
# same one wins in every module
ROW_READING_SHIFT = 1
ROW_SHIFT_UNANIMOUS = (9, 9)
OUTPUT_PER_BYTE = {"A and B": 384, "A only": 192}
OUTPUT_RAIL = (-24576, 24528)
OUTPUT_USABLE = {"A and B": 64, "A only": 128}
MEASURED_PEAKS = {"the music alone": 36, "four effects at gain 72": 104}

TABLE_AT, TABLE_BYTES = BANK_AT, 3072      # slot 0 is the instrument table
RECORD = 12
SLOTS = 90
RUNGS_PER_SEMITONE = 8
RUNGS_PER_OCTAVE = 96
FINE_PER_RUNG = 16

# The sixteen tags, measured on the running player while each non-rest tag of
# module 3 was forced in turn (spec section 11). They hold for a slot whose
# offset is REFERENCE_RUNGS, which is slot 24's.
STEP_BY_TAG = {
    0x11: 1923, 0x12: 2159, 0x13: 2423, 0x14: 2720, 0x15: 3053,
    0x16: 3427, 0x17: 3847, 0x18: 4318, 0x19: 4847, 0x1A: 5440,
    0x1B: 6106, 0x1C: 6855, 0x1D: 7694, 0x1E: 8636, 0x1F: 9694,
    0x20: 10881,
}
REFERENCE_RUNGS = 39           # slot 24: semi 4, fine 112
REFERENCE_SLOT = 24            # the slot that table was measured on
# and the engine's own chain, read in spec section 32 and implemented in
# section 40: one octave of rates as 768 halfwords, an index counting down
# in sixty-fourths of a semitone, and the octave as a shift. The note field
# the index is built from is twice the tag, because a tag moves two
# semitones.
PITCH_TABLE_AT, PITCH_ENTRIES = 0x756EAC, 768
PITCH_INDEX_TOP, PITCH_INDEX_BASE = 7616, 7680
PITCH_PER_SEMITONE = 64         # sixty-fourths of a semitone
PITCH_PER_TAG = 2               # semitones a tag moves
PITCH_FINE_SHIFT = 1            # `fine` enters as fine >> 1
PITCH_OCTAVE_SHIFT = 7          # rate = (table[rem] << 2) >> (7 - octave)
# and the two excursions the engine adds to the index before the lookup,
# read off module 7 -- the only module that uses the pitch effects -- in
# section 41: the slide at channel +0x80 and the vibrato at +0x84. A unit
# of a slide's value is four index units a tick, which is the half rung the
# traces of section 22 measured, and the index counts downward, so a
# positive excursion is a lower pitch.
SLIDE_FIELD, VIBRATO_FIELD = 0x80, 0x84
PITCH_PER_SLIDE_UNIT = 4
PITCH_SUM_READINGS = (21629, 21629)   # step == chain(index + the two)
# what the two models get of the 100 steps the nine modules were seen to
# play, each at its own module's rate
PITCH_CHAIN_STEPS = (100, 100)
PITCH_MODEL_STEPS = (69, 100)
# and where the float model was wrong: one unit low on module 8's three
# steps and on module 4's four (all slot 49), and a factor of two out on
# all of module 7's, which runs at 21,024 Hz
PITCH_MODEL_MISSED = {4: (4, 16), 7: (24, 24), 8: (3, 3)}
# The engine's loop, read off the channel: +0x0C is the sample's end,
# length * 4096; +0x10 is the loop start in BYTES, added to the sample base
# once on the first wrap; +0x14 is the loop LENGTH, loop_length * 4096. So
# it plays the sample to its own end and only then jumps into the loop,
# where this tool used to wrap at loop start plus loop length. Three slots
# in the bank loop, and two of them end short of their sample, so the
# difference accumulates a byte a loop on slot 49 and 36 on slot 87.
LOOP_FIELDS = {0x0C: "the sample's end, length * 4096",
               0x10: "the loop start, in bytes, added once",
               0x14: "the loop length * 4096, the end from then on"}
LOOP_SLOTS = {49: (5046, 519, 4526), 87: (14167, 4592, 9539)}
LOOP_TAIL = {49: 1, 87: 36}     # bytes the old wrap never played
# Bit 7 of a note value is the odd semitone of the pitch, and the table above
# was measured with it set. Clearing it drops the step by exactly eight rungs
# -- 4318 to 4075, 2720 to 2567, 4135 to 3903, 3282 to 3097 and 4105 to 3875,
# five instruments over two tags. The tag moves sixteen rungs a step, so this
# bit is what makes the scale chromatic instead of whole-tone, and the music
# agrees: read without it every interval in the cartridge is even, with
# eleven tritones and no third, fourth or fifth; read with it the minor
# thirds, fourths, fifths and semitones appear and the tritones go.
SEMITONE_BIT = 0x80

# What the instrument sweep of module 3 produced at tag 0x18, slot by slot.
# Slots outside module 3's own list answer too, because the instrument
# addresses the bank directly, and they are kept here because they test the
# rung model over forty-seven slots instead of fifteen.
SWEPT_AT_TAG_18 = {
    **{s: 4105 for s in range(1, 8)}, **{s: 4075 for s in range(8, 12)},
    12: 5135, **{s: 4075 for s in range(13, 24)},
    **{s: 4318 for s in (24, 25, 26)}, **{s: 4075 for s in range(27, 39)},
    **{s: 4105 for s in range(39, 48)},
}
# Resting gains read at +0x18 with the volume column forced to zero.
MEASURED_GAIN = {**{s: 64 for s in (24, 25, 26)},
                 **{s: 48 for s in range(27, 39)}}

# Stream 3, the effect column. The names are what the measurement showed each
# tag move, not a reading of ProTracker's documentation.
PORTA_UP, PORTA_DOWN, PORTA_TONE, VIBRATO = 1, 2, 3, 4
VOLUME_SLIDE, POSITION_JUMP, SET_VOLUME = 10, 11, 12
PATTERN_BREAK, SET_SPEED = 13, 15
# spec section 89: what module 7 renders, which is the guard on the open
# item section 24 had already closed -- (triggered, no sample, no step)
MODULE_SEVEN_RENDER = (840, 0, 0)
# and the nine tags this tool implements, every one of them a tag the
# engine implements at the row start through its sixteen-entry table. The
# engine also has 0 and 14, which this tool does not: 14 appears nowhere in
# the cartridge and all 213 of tag 0's triples carry value 0.
ENGINE_ROW_TAGS_USED = (1, 2, 3, 4, 10, 11, 12, 13, 15)
ENGINE_ROW_TAGS_MISSED = (0, 14)
# spec section 90: the sequencer keeps two phase accumulators, not one
# divided period. Each falls by the mixer's chunk and, on crossing,
# reloads its period LESS the overshoot -- so no remainder is placed
# anywhere, and the tick grid slides against the row grid instead. This
# tool does the same since section 106; it used to lengthen the row's last
# tick, which moved 789 of module 1's samples by a unit.
ROW_LEFT_AT, ROW_RELOAD_AT = 0x20, 0x24
TICK_LEFT_AT, TICK_RELOAD_AT = 0x2C, 0x30
# module -> (the row in samples, the tick in samples), read off the player
CLOCK_PERIODS = {0: (1261, 210), 1: (1501, 250), 2: (985, 164),
                 3: (1261, 210), 4: (1261, 210), 5: (1261, 210),
                 6: (1576, 262), 7: (1371, 457), 8: (1314, 219)}
CLOCK_CARRY_FIT = (10791, 10791)     # the tick clock against the row clock
CLOCK_RESET_FIT = (0, 7645)          # what a resetting clock would score
CLOCK_FRAMES, CLOCK_WALKS = 1200, 9
CLOCK_ADVANCE = {10512: 176.00, 21024: 352.00}
CLOCK_FPS = 59.7275
# the phase at each row turn steps by -(row mod speed): module -> (the
# remainder, the step seen, the row turns, how many agreed)
CLOCK_DRIFT = {8: (0, 0, 160, 160), 0: (1, 209, 167, 167),
               6: (4, 258, 133, 133)}
# modules 7 and 8, where the row divides. Section 90 first read 108 of
# 108 here, having keyed each row by [player + 0x40] alone -- which is not
# unique over a 1,200-frame walk, so every key merged several rows.
# Re-keyed by consecutive frames holding one row value (spec section 91):
CLOCK_EXACT_ROWS = (467, 467)
CLOCK_SHORT_TICK = 2                 # the only tick period under a frame
# spec section 91: the gate the effects test is the tick index, reset to 0
# at the row and advanced on every crossing of the tick clock -- so `speed`
# crossings take it from 0 to `speed`, and the range 0..speed is normal
# rather than the extra tick section 90 took it for.
TICK_GATE_AT = 0x3A
TICK_GATE_RANGE = (0, 6)             # module 1, speed 6
TICK_GATE_FRAMES = {0: 67, 1: 80, 2: 77, 3: 80, 4: 77, 5: 81, 6: 12}
# tag 10 at value 1 falls one unit per crossing except the 0 -> 1 one
SLIDE_BY_CROSSING = (124, 125)
SLIDE_SKIPPED_AT_GATE_ZERO = 16      # one per row instance
SLIDE_AT_TOP_GATE = 8                # crossings taking the gate 5 -> 6
SLIDE_UNEXPLAINED = 1                # a crossing straddling a sample
# and the drift against a speed-crossing model, which settles section 90's
# closing question in the negative: one gain unit of 64 every tick /
# remainder rows, 250 on module 1 and 65 on module 6, the worst of the nine
CROSSINGS_A_ROW = {1: 6.0040, 6: 6.0153}
CROSSINGS_SEEN_A_ROW = {5: 40, 6: 14, 7: 1}
DRIFT_ROWS_A_UNIT = {1: 250, 6: 65}
EFFECT_NAMES = {
    PORTA_UP: "portamento up", PORTA_DOWN: "portamento down",
    PORTA_TONE: "tone portamento", VIBRATO: "vibrato",
    VOLUME_SLIDE: "volume slide", POSITION_JUMP: "position jump",
    SET_VOLUME: "set volume", PATTERN_BREAK: "pattern break",
    SET_SPEED: "set speed or tempo",
}
# A slide of one unit of value moves the pitch half a rung a tick: measured
# over values 1, 2, 4, 8 and 15 in both directions, each within half a
# per cent of value / 2.
RUNGS_PER_SLIDE_UNIT = 0.5
# The vibrato's table, read out of the cartridge at ROM 0x756E8C rather than
# fitted: thirty-two bytes of a half sine, which is ProTracker's own table.
# The routine at 0x08137868 indexes it, and `check` proves the ROM still
# holds exactly these bytes.
VIBRATO_TABLE_AT = 0x756E8C
VIBRATO_TABLE = (0, 24, 49, 74, 97, 120, 141, 161, 180, 197, 212, 224, 235,
                 244, 250, 253, 255, 253, 250, 244, 235, 224, 212, 197, 180,
                 161, 141, 120, 97, 74, 49, 24)
VIBRATO_PHASE_MASK = 0x3F      # the `ands r0, #0x3f` that closes the routine
EIGHTHS_PER_RUNG = 8           # the excursion's unit, from the measured steps

# The routine forks at 0x08137872 on the engine's mode word, [player + 0x04],
# which is the same word that chooses the pitch path. The renderer models
# mode A, the one this cartridge runs. Mode B's vibrato is a different
# routine, forced and measured rather than guessed:
#
#   index  = the whole six-bit phase, with no shift and no sign flip
#   amount = (depth * table[index]) >> 7
#   phase  = (phase + rate) & 0x3f          -- the rate itself, no (rate+4)>>1
#   it writes channel +0x54 and does not recompute the step
#
# Two consequences worth keeping. Mode B's period arithmetic reads +0x54
# alongside the slide at +0x5E, so the excursion is a period offset there
# and needs no recomputation; and mode A's pitch chain reads +0x80 and
# +0x84 only, so that path forced inside mode A is silent -- one step over
# 218 ticks against sixteen for this one. And the six-bit index reads 32
# bytes past a 32-byte table, into the pitch rate table immediately after
# it, which is why the second half of its cycle is not a sine.
VIBRATO_FORK = 0x08137872           # cmp against the mode word
VIBRATO_MODE_B = 0x08137876
VIBRATO_B_SHIFT = 7                 # against mode A's 5
VIBRATO_B_WRITES = 0x54             # against mode A's +0x84
VIBRATO_B_TABLE_BYTES = 64          # read from a table of 32
VIBRATO_B_EXACT = 852               # ticks predicted, over four values
VIBRATO_B_STEPS_FORCED = 1          # distinct steps when forced in mode A
VIBRATO_A_STEPS = 16                # and what mode A's own path gives
# ProTracker's split, confirmed by the row rate: 3 doubles it, 6 leaves it,
# 12 halves it, 125 leaves it, 250 doubles it.
TEMPO_FLOOR = 32

# Mode B's own coordinates, and a module authored in them: spec section 46.
# Sections 33 and 34 read mode B and entered it from outside; what was
# missing was data authored for it, since this cartridge's notes are mode-A
# coordinates. The note start forks on three fields in this order:
#
#   [player + 0x04] == 0             -> mode A's chain at 0x08135CC8
#   non-zero, slide and fine both 0  -> step = [engine + 0x28][note]
#   non-zero otherwise               -> period = [[engine + 0x2C]][note+fine]
#                                       step  = ((clock / (2 * (period +
#                                               slide))) << 12) / the rate
#
# so mode B's note is a PERIOD index: one entry, a rung, an eighth of a
# semitone, where mode A's note unit is a whole semitone. The engine never
# bounds that index.
MODE_FIELD = 0x04                    # [player + 0x04], the mode word
MODE_FORK_AT = 0x08137E02            # where the note start reads it
MODE_B_SLIDE_TEST = 0x08137E14       # the slide at +0x5E, first
MODE_B_FINE_TEST = 0x08137E1C        # then the fine at +0x44
MODE_B_LOOKUP_AT = 0x08137E68        # the straight word lookup
MODE_B_DIVIDE_AT = 0x08137E20        # the Amiga clock over twice a period
MODE_A_CHAIN_AT = 0x08137E80         # and what this cartridge takes
AMIGA_CLOCK = 0x006C3E1D
PERIOD_TABLE_AT, PERIOD_ENTRIES = 0x138220, 488
PERIOD_TABLE_FIELD, STEP_TABLE_FIELD = 0x2C, 0x28
PERIOD_TABLE_SET_AT = 0x081368DA     # the initialiser, once, rate-blind
PERIOD_PADDING = 488                 # zero halfwords after the table
PERIOD_RANGE = (1814, 54)
# The step table is the divide precomputed, one table per ladder rate: nine
# pointers at 0x0878E7AC, each table 488 words used and 488 zero, tiling
# 0x081389C0 to the divide routine at 0x08141300 with nothing in between.
STEP_TABLE_LIST = 0x0878E7AC
STEP_TABLE_SET_AT = (0x08135E84, 0x08136188)
STEP_TABLE_AT, STEP_TABLE_STRIDE = 0x1389C0, 0x0F40
STEP_TABLE_USED, STEP_TABLE_PADDING = 488, 488
STEP_TABLE_END = 0x08141300          # the divide routine, immediately after
# every entry of every table against the clock over its own period
STEP_TABLES_FROM_PERIODS = (4392, 4392)
# and the ladder named by its own data, including index 8 at 44,100 -- the
# rate whose timer reload is index 7's, so the tables settle what the
# reload cannot
LADDER_FROM_TABLES = {0: 10512, 1: 13379, 2: 15282, 3: 18157, 4: 21024,
                      5: 26758, 6: 31536, 7: 36314, 8: 44100}
# What the period table is as tuning, measured over its own entries: a rung
# is an eighth of a semitone on average and not entry by entry, because the
# periods are integers and the top of the table is coarse -- period 54 to 55
# is a third of a semitone.
PERIOD_SEMITONE_CENTS = (100.15, 81.8, 123.7)       # mean, low, high
PERIOD_OCTAVE_CENTS = (1201.399, 1192.04, 1215.97)  # over 96 rungs
PERIOD_SPAN = (60.84, 1955, 65683)   # semitones, and the hertz at the clock
# The module authored for mode B: thirteen semitones from rung 288, then the
# table's last entry and the first one past it. Written into module 3's
# channel 0 as a tag and bit 7, with the instrument's fine cleared so the
# note start takes the lookup; channel 1 was left as the cartridge wrote it.
AUTHORED_SCALE = tuple(288 + 8 * k for k in range(13)) + (487, 488)
AUTHORED_STEPS = {10512: (6115, 6458, 6841, 7273, 7677, 8129, 8637, 9152,
                          9664, 10237, 10882, 11516, 12230, 25593, 0)}
AUTHORED_READINGS = (15, 15)         # notes played, each step the table's own
AUTHORED_OCTAVE_CENTS = {10512: 1200.00, 21024: 1200.28}
AUTHORED_INTERVAL_CENTS = (93.6, 106.0)
RUNGS_AUTHORABLE = 488               # 488 reads the padding; the step is 0
# The control that says which path ran: [engine + 0x28] repointed at the
# ladder's 44,100 Hz table while the mixer stayed at 10,512. The authored
# notes all moved to the forged table's entries; the cartridge's own note on
# channel 1 of the same run did not move at all, because its fine of 112
# sends it down the divide.
FORGED_STEP_TABLE = 8
FORGED_MOVED = (16, 16)              # authored states following the pointer
FORGED_KEPT = 2437                   # channel 1's step, repointed or not
FORGED_WOULD_HAVE_SAID = 258         # had it taken the lookup
# And what mode A makes of the same bytes: every authored note underflows
# its index -- 7616 - 64 * (288 + 4 - 2) is negative -- and the step is zero
# on all thirteen. Mode A is not transposed by mode B's data; it is silent.
MODE_A_ON_B_DATA = {"indexes": 13, "steps": {0}, "underflowed": 13}
# The instrument's two tuning fields, swept against both modes. In mode B
# the fine is a whole rung and the transpose is not read at all.
MODE_B_FINE_RUNG = (13, 13)          # fine 8 moved every note eight rungs
MODE_B_SEMI_UNMOVED = (13, 13)       # transpose 4 -> 36 moved nothing
MODE_A_SEMI_MOVED = {4: (4296, 4318), 36: (2248, 27420)}
# The map between the two coordinates. They are one ladder rounded twice,
# not a relabelling: the offset that fits best leaves a few cents, and the
# integers coincide on a fifth of the rungs.
RUNG_FROM_INDEX = 6216               # rung = (6216 - index) / 8
RUNG_MAP_CENTS = (3.94, 18.15)       # mean, worst, over all 488 rungs
RUNG_MAP_BEST = (6218, 2.601, 21.242)
RUNG_MAP_INTEGERS = {10512: (98, 488), 21024: (146, 488), 44100: (197, 488)}
RUNG_MAP_COINCIDENCE = {"index": 4296, "rung": 240,
                        10512: 4318, 21024: 2159}

# The mixer's provenance, and the second one beside it (spec section 47).
# The installer at 0x08136544 is three instructions of substance: it takes
# the block the bump allocator at 0x08136400 handed out, picks a source by
# [config + 0x18], and calls 0x08141584 -- two halfwords, `svc #0x11` and
# `bx lr`, which is the BIOS call LZ77UnCompWram. So the routine section 37
# read off the machine is an LZ77 stream in the cartridge, not a copy.
MIXER_INSTALLER = 0x08136544
MIXER_ALLOCATOR = 0x08136400
MIXER_UNPACK = 0x08141584            # svc #0x11, bx lr
MIXER_UNPACK_VRAM = 0x08141588       # svc #0x12 beside it
MIXER_BIOS_CALL = 0x11
MIXER_STREAMS = {0: 0x14158C, 1: 0x141634}
MIXER_SIZES = {0: 0xA0, 1: 0x3EC}    # what the allocator takes for each
MIXER_STREAM_BYTES = {0: 160, 1: 1004}
# and 0x08141428, which section 37 named as the source, is a second build of
# the same routine: one word of forty apart, position-dependent, never
# installed. At 0x03005B10 its `ldr fp, [pc, #-0x34]` would read eight bytes
# below the block; the stream makes that an immediate instead. `fp` is never
# read either way, so the difference is provenance, not behaviour.
MIXER_PLAIN_COPY = 0x141428
MIXER_PLAIN_DIFFERS_AT = 0x24
MIXER_PLAIN_WORDS = (0xE3E0B000, 0xE51FB034)   # mvn fp, #0 / ldr fp, [pc..]
MIXER_PLAIN_POOL = (0x08141420, 0x00000FFF)
# The flag is [config + 0x18], kept at [engine + 0x1BF4] and compared
# against 1 at 0x08136FE8. Mode 0 calls the mixer once per channel with the
# channel record; mode 1 calls it once with a list on the mix's own stack,
# five words a channel, terminated by a gain of 0xFF.
MIXER_MODE_FIELD = 0x1BF4
MIXER_MODE_COMPARE = 0x08136FE8
MIXER_CALL_SITES = {0: 0x08136E8C, 1: 0x08137054}
MIXER_LIST_WORDS = ("the pointer, base + (position >> 12)",
                    "the gain, scaled three times",
                    "the position's fraction, position << 20",
                    "the step's fraction, step << 20",
                    "the step's integer part, step >> 12")
MIXER_LIST_END = 0xFF
MIXER_LIST_BUILT_AT = (0x08136EB4, 0x08136F72)
# The sizing gate: the sum against [config + 0x04], else the initialiser
# returns -1. The game passes a 0x54C work buffer at 0x03005B10, and mode 1
# at rate index 0 needs 352 + 1004 = 1356, which is 0x54C exactly.
MIXER_SIZE_GATE = 0x081367A6
WORK_BUFFER = (0x03005B10, 0x54C)
MIXER_CONFIG_SITES = (0x080FCD62, 0x080FCEE2, 0x080FCF7E, 0x080FD034,
                      0x080FD1C8)
MIXER_INIT_CALLS = (0x080FCD6A, 0x080FCEEC, 0x080FCF86, 0x080FD03C,
                    0x080FD1D2)
# What mode 1 did when the flag was moved at its immediate -- which also
# moves the rate index, because one `movs r1` serves both -- and what it did
# when a trampoline kept the rate.
MIXER_MODE1_REFUSED = {"rate index": 1, "samples": 224, "needed": 1452,
                       "of": 0x54C, "returned": -1}
MIXER_MODE1_RAN = {"samples": 176, "needed": 1356, "of": 0x54C,
                   "halves": (0x03005EFC, 0x03005FAC),
                   "bump ends": 0x0300605C, "installed": 1004}
# The two mixers differ in one place: mode 0 truncates each channel's
# product with `asr #8` and adds the byte, mode 1 accumulates every channel
# and truncates once. Measured on the stream each wrote, 200 frames, the
# half of the ring that changed each frame.
MIXER_STREAM_BYTES_READ = 27280
MIXER_STREAM_DIFFER = {8: 303, 3: 12796}
MIXER_STREAM_BY_ONE = {8: 267, 3: 12740}
MIXER_STREAM_CHANNELS = {8: 1, 3: 2}
# and the residual on one channel. Two explanations failed first -- the list
# builder's shortened count (52 of the differences are in frames that ran
# the full 176) and a parity test of the packed accumulators (152 on even
# indices against 151 on odd) -- and the second failed because it looked for
# the wrong signature, not because the packing was innocent.
MIXER_RESIDUAL_NOT_THE_COUNT = 52
MIXER_RESIDUAL_PARITY = (152, 151)
# The channel's state is identical in both modes at every frame boundary --
# base, position and end agree on all 155 comparable frames and the position
# gap is always zero -- so the residual is made inside the mix.
MIXER_STATE_FRAMES = (155, 0)        # compared, differing
# What makes it: the second mixer keeps TWO output samples in one register,
# the first accumulated into the whole word with `mlane`, the second into its
# top half with `add rX, rX, lr, lsl #16`. The packing then takes the low
# sample's byte from bits 8..15 and the high sample's from bits 24..31:
#
#   and r6, r2, r6, lsr #8      ; the mask is 0x00FF00FF, and `lsr` is why
#   add r6, r6, r7, lsl #8      ; the counter in the mask's top byte is safe
#
# so the high sample's byte is `((H << 16) + L) >> 24` where the per-channel
# mixer would write `H >> 8`. Those differ by exactly one, and only when the
# pair's low product is negative and the high one is a multiple of 256: the
# sign bits of L borrow 1 from the half above it.
MIXER_PAIR_LOW = 0x03005C34          # mlane r6, lr, r4, r6
MIXER_PAIR_HIGH = 0x03005C58         # add r6, r6, lr, lsl #16
MIXER_PACK_AT = 0x03005D88           # and r6, r2, r6, lsr #8
MIXER_PACK_MASK = 0x00FF00FF
MIXER_PACK_STORE = 0x03005DBC        # stm r1!, {r6, r7, r8, sb}
MIXER_PAIR_SWEEP = (3645851, 5715)   # pairs swept, disagreements
MIXER_PAIR_GAP = 1                   # every one of them, in one direction
# A group of four output bytes is laid out low, low, high, high -- samples A,
# B, C, D in time order -- so the borrow can only land on the third or fourth
# byte of a group, and the halves are four-byte aligned.
MIXER_PAIR_BYTES = (2, 3)
MIXER_GROUP_BYTES = 4
MIXER_BLOCK_SAMPLES = 16
# Every differing byte classified by signature. The borrow's is a gap of
# exactly +1 on a group's third or fourth byte with a negative partner two
# bytes earlier; the second truncation's is a gap of -1; the stale byte's is
# `mode 0 == int8(stale + mode 1)`; and a gap wider than one is where a
# product leaves its 16-bit half, which mode 0's own `strb` wraps too.
MIXER_RESIDUAL_CLASSES = {
    8: {"the borrow": 241, "the second truncation": 14, "the stale byte": 7,
        "wider than one": 34, "unclaimed": 7},
    3: {"the borrow": 2, "the second truncation": 11721,
        "the stale byte": 1011, "wider than one": 53, "unclaimed": 9},
}
MIXER_UNCLAIMED_MOD4 = {8: {1: 5, 2: 2}, 3: {1: 8, 2: 1}}
# And what the rest of them needed (spec section 49): the frame mixed in
# more than one pass. The mix clamps its count against the player's two tick
# counters -- shared code, so both modes split at the same places -- and
# each pass realigns with an unpacked prologue and ends with its own
# remainder. A frame of 176 samples is eleven whole blocks of sixteen and the
# ring's halves are four-byte aligned, so a frame mixed in one pass uses
# neither path.
MIXER_TICK_CLAMPS = (0x08136FCE, 0x08136FD6)
MIXER_TICK_FIELDS = (0x20, 0x2C)     # on the player
MIXER_PROLOGUE_AT = 0x03005B20       # and r6, r1, #3
MIXER_REMAINDER_AT = 0x03005DD0
MIXER_PATCH_TABLES = (0x03005EE0, 0x03005EF0)   # offsets, then stores
MIXER_PATCH_RESTORE = 0x03005EAC
MIXER_PATCH_STORES = ("str r6, [r1], #4", "stm r1!, {r6, r7}",
                      "stm r1!, {r6, r7, r8}")
# Separated by how the frame was mixed, over 400 frames of module 8, and
# then forced by holding the tick counters large over 200:
MIXER_ONE_PASS = {"frames": 71, "differ": 99, "at 1 mod 4": 0,
                  "gaps": (1,)}
MIXER_SPLIT = {"frames": 284, "differ": 571, "at 1 mod 4": 103}
MIXER_FORCED = {"single-pass frames": 155, "of": 200, "differ": 241,
                "at 1 mod 4": 0, "gaps": (1,), "on 2": 130, "on 3": 111}
MIXER_UNFORCED = {"differ": 303, "at 1 mod 4": 42}
# Two refusals: the wrap (mode 0 wraps inside a pass, mode 1 between them)
# and splitting as such (with the clamp held, 45 frames still took more than
# one pass and every difference was still a borrow).
MIXER_WRAP_FRAMES = (2, 0)           # frames that wrapped, bytes they differ
MIXER_SPLIT_WITHOUT_A_TICK = (45, 0)  # still split, anomalies
# A carry that looks like a cause and cannot be one: each pass's first
# fraction add takes its carry from a compare. `cmp r4, #0` always sets it,
# so an extra unit of 2^-32 enters the position once per channel per block;
# the fraction's low 20 bits start at zero and every step adds a multiple of
# 2^20, so about a million would be needed to move a sample index.
MIXER_SPURIOUS_CARRY = (0x03005C28, 0x03005B60)   # cmp #0, cmp #0xff
MIXER_CARRY_UNITS = 32               # the fraction's width, 2^-32
MIXER_CARRY_HEADROOM = 20            # bits of zero below the step's own
# And what a tick-driven split adds, named in spec section 50: the second
# mixer reads a sample byte in three places, and the unpacked tail's load is
# **post-indexed** where the prologue's and the block's are not. Every path
# then advances the pointer with `adcs r3, r3, sl`, so the tail gains an
# extra byte a sample -- and because the load is post-indexed the first
# sample of a tail is still right.
MIXER_SAMPLE_LOADS = {0x03005B68: "the prologue",
                      0x03005C30: "a sixteen-sample block",
                      0x03005E10: "the unpacked tail"}
MIXER_LOAD_WORDS = {"plain": 0xE1D3E0D0, "post-indexed": 0xE0D3E0D1}
MIXER_TAIL_LOAD = 0x03005E10
MIXER_TAIL_SAMPLES = 4               # a tail is count mod 4 samples
# The dissection: both tick counters held at one value every frame, so the
# pass lengths are chosen. 64 gives whole blocks, 44 a partial block and no
# tail, 43 both -- and the first two leave nothing but the borrow, which is
# what says the patched partial block is exact.
MIXER_DISSECTION = {
    64: {"passes": (64, 64, 48), "differ": 131, "only the borrow": True},
    44: {"passes": (44, 44, 44, 44), "differ": 132, "only the borrow": True},
    43: {"passes": (43, 43, 43, 43, 4), "differ": 401,
         "only the borrow": False},
}
# and every one of that last run's bytes, placed -- against a five-pass
# frame that never happened, which spec section 51 corrects: a counter that
# reaches zero refills from the player's own row and tick lengths, not from
# the poke, so the frame is 43 and 133.
MIXER_TAIL_ACCOUNT = {"the second or third byte of a tail": 267,
                      "the first byte of a tail": 2,
                      "the borrow, outside a tail": 132,
                      "anything else": 0}
MIXER_TAIL_ACCOUNT_WAS_WRONG = "the passes were taken as five of 43"
# The pass shapes the engine really takes, and every byte placed against
# them: prologue = min((4 - (start & 3)) & 3, count), then whole blocks of
# sixteen, then groups of four through the patched store, then `rest mod 4`
# samples unpacked. Nothing is left over in any configuration.
MIXER_PASS_SHAPES = {None: "whatever the ticks give", 43: (43, 133),
                     44: (44, 132)}
MIXER_PLACED = {
    None: {"tail 2nd or 3rd": 65, "tail 1st": 0, "prologue": 0,
           "the borrow": 238, "anything else": 0},
    43: {"tail 2nd or 3rd": 265, "tail 1st": 0, "prologue": 0,
         "the borrow": 136, "anything else": 0},
    44: {"tail 2nd or 3rd": 0, "tail 1st": 0, "prologue": 0,
         "the borrow": 132, "anything else": 0},
}
MIXER_PLACED_FRAMES = (154, 200)     # frames whose passes reconstruct
# and the carry of section 49, tested rather than argued: the instruction
# that consumes it, patched live in the installed routine, changed nothing.
MIXER_CARRY_PATCH = (0x03005C38, 0xE0B11005, 0xE0911005)   # adcs -> adds
MIXER_CARRY_PATCH_CHANGED = 0

# The fourth thing the allocator can hand out, and the only one the engine
# cannot ask for (spec section 52): 0xB9 * 4 = 740 bytes into
# [engine + 0x3C], guarded by `cmp r5, #0` where r5 is the second argument of
# 0x08136434. That routine has one caller, in the initialiser, which passes
# r8 -- and the only instruction writing r8 before the call is `mov r8, r0`
# with r0 zero. A constant, not a configuration.
BLOCK_FIELD = 0x3C
BLOCK_BYTES = 740
BLOCK_GUARD = 0x0813647E             # cmp r5, #0
BLOCK_GUARD_BRANCH = (0x08136480, 0xD009)
BLOCK_STORE = 0x08136494
BLOCK_DRIVER = (0x08136434, 0x081367D2)    # the routine and its one caller
BLOCK_ARGUMENT_ZEROED = (0x081366FA, 0x081366FC)
BLOCK_WRITERS_OF_R8 = 1
# Nothing reads the field. The one load that looked like a reader is the
# player's +0x3C -- the tempo -- feeding the row divisor of section 39.
BLOCK_ENGINE_ACCESSES = 1            # the store, and no load
BLOCK_FALSE_READER = 0x081368B2      # [player + 0x3C], the tempo
BLOCK_TEMPO_MULTIPLIER = 50          # the immediate beside it
# It is not code: no LZ77 stream in the whole cartridge unpacks to 740
# bytes, and only two unpack to anything ARM-shaped -- the two mixers.
BLOCK_STREAMS_IN_ROM = 734
BLOCK_STREAM_SIZES = 226
BLOCK_STREAMS_OF_ITS_SIZE = 0
BLOCK_ARM_STREAMS = (0x0814158C, 0x08141634)
# Forced into existence by nopping the guard's branch, it is inert.
BLOCK_FORCED = {"[engine + 0x3c]": 0x03005BB0,
                "halves": (0x03005E94, 0x03005F44),
                "counter was": 512, "counter became": 1252,
                "non-zero bytes after 420 frames": 0,
                "capture shifted by": 2}
BLOCK_FORCED_PEAK = (9984, 9984)     # as shipped, forced
BLOCK_FITS = (160, 740, 176, 176, 0x54C)

# The frames section 51 excluded, read in section 53: the window simply
# opened before the module started. The mix's own gate -- the halfword at
# [engine + 0x1BBC], tested at 0x08136FC6 -- is what tells them apart, and
# with it all 200 frames are accounted for.
MIX_GATE_FIELD = 0x1BBC
MIX_GATE_AT = 0x08136FC6
MIX_EXCLUDED = (46, 200)             # frames 0..45, contiguous
MIX_EXCLUDED_FIRST, MIX_EXCLUDED_LAST = 0, 45
MIX_GATE_CLEAR_AMONG_EXCLUDED = 45   # the 46th is the frame it starts in
MIX_GATE_SET_AMONG_KEPT = 154
MIX_MODULE_STARTS_AT = 46            # the first frame with a channel, a row
                                     # divisor and the gate set, all three
# and why their counters run away: with the gate clear the clamps inside it
# are skipped while the decrements after the pass are not, so both counters
# lose the frame's whole sample count, and the refill fires only on an exact
# zero -- which a subtraction steps over once and never meets again.
MIX_CLAMPS_INSIDE_THE_GATE = (0x08136FCE, 0x08136FD6)
MIX_DECREMENTS_OUTSIDE_IT = (0x081370BE, 0x081370C6)
MIX_REFILL_TESTS = (0x08136D88, 0x08136D98)
MIX_COUNTER_FALL = 176               # measured, every frame, exactly
MIX_NEGATIVE_FRAMES = 46             # the same 46
# and what the ring plays meanwhile: nothing at all. Measured frame by
# frame in spec section 55, the 45 frames whose ring is all zeros have a
# capture mean of 0.0 and a peak of 0 -- the ring holds what the allocator
# memset into it and the DMA feeds the FIFOs exactly that.
MIX_SILENT_WINDOW = {"frames": 45, "mean": 0.0, "peak": 0, "non-zero": 0,
                     "distinct values": 1, "music mean after": 604.6}
# The figures this once recorded -- mean 300.2, peak 5,760, 37,813 non-zero
# of 100,944, 42 distinct values, and no period dominating -- were a slicing
# mistake: `len(core.audio)` counts bytes, four to a frame of stereo sound,
# and the split was taken at `// 2` rather than `// 4`, so the slice held 45
# frames of silence and 45 of music. Its mean being exactly half the
# music's, with the music's own peak, was the tell.
MIX_SILENT_WAS = {"mean": 300.2, "peak": 5760, "non-zero": 37813,
                  "samples": 100944, "distinct values": 42}
MIX_SILENT_MISTAKE = "the capture was cut at // 2 where it needed // 4"
# and the four legacy channels are off throughout, so nothing else on the
# console was sounding either
MIX_LEGACY_OFF = {0x04000080: 0x0000,   # SOUNDCNT_L: no volume, no panning
                  0x04000084: 0x0080}   # SOUNDCNT_X: master on, none playing
MIX_LEGACY_CHANNELS_ZERO = 4
# The one real thing that table gives: the ring first holds bytes a frame
# before the capture first sounds.
MIX_LATENCY_FRAMES = 1
MIX_FIRST_BYTES_FRAME, MIX_FIRST_SOUND_FRAME = 45, 46
# The passes themselves are reconstructible from the player's four counters,
# which is how the tails were located: computed against the one seam the
# engine records at [engine + 0x1C04], 154 of 155 frames agree.
MIXER_PASS_FIELDS = (0x20, 0x24, 0x2C, 0x30)      # on the player
MIXER_PASS_DECIDED_AT = 0x08136D88
MIXER_PASS_DECREMENTS = (0x081370BE, 0x081370C6)
MIXER_PASSES_RECONSTRUCTED = (154, 155)


def instruments(rom: bytes) -> dict[int, dict]:
    """Slot -> its record, with the start the table's lengths imply."""
    out, at = {}, TABLE_AT + TABLE_BYTES
    for i in range(SLOTS):
        length, fine, volume, loop_start, loop_length, semi = (
            struct.unpack_from("<6H", rom, TABLE_AT + i * RECORD))
        out[i + 1] = {
            "slot": i + 1, "start": at, "length": length, "fine": fine,
            "volume": volume, "loop_start": loop_start,
            "loop_length": loop_length, "semi": semi,
            "rungs": semi * RUNGS_PER_SEMITONE + fine // FINE_PER_RUNG,
            "empty": not any((length, fine, volume, loop_start,
                              loop_length, semi)),
        }
        at += length
    return out


def pitch_table(rom: bytes) -> tuple[int, ...]:
    """The engine's one octave of rates: 768 halfwords at ROM 0x756EAC."""
    return struct.unpack_from(f"<{PITCH_ENTRIES}H", rom, PITCH_TABLE_AT)


def index_for(tag: int, record: dict, sharp: bool = True) -> int:
    """The engine's pitch index for a note, in sixty-fourths of a semitone.

    `0x08135CC8` writes this back over the note at channel `+0x46`. The
    note field it works from is twice the tag, because a tag moves two
    semitones, plus bit 7's odd semitone.
    """
    note = PITCH_PER_TAG * tag + (1 if sharp else 0)
    return (PITCH_INDEX_TOP
            - PITCH_PER_SEMITONE * (note + record["semi"] - 2)
            - (record["fine"] >> PITCH_FINE_SHIFT))


def step_from_index(rates: tuple[int, ...], index: int,
                    rate: int = MIXER_RATE) -> int | None:
    """What `0x08135C84` makes of an index: one octave of rates and a shift.

    The index counts downward, so the engine's two excursions -- the slide
    at channel `+0x80` and the vibrato at `+0x84` -- are **added** to it,
    and a positive excursion is a lower pitch. Checked against the engine
    on 21,629 of 21,629 readings of module 7, the only module that uses
    the pitch effects at all.
    """
    n = PITCH_INDEX_BASE - index
    if n < 0:
        return None
    octave, rem = divmod(n, PITCH_ENTRIES)
    if octave > PITCH_OCTAVE_SHIFT:
        return None
    return (((rates[rem] << 2) >> (PITCH_OCTAVE_SHIFT - octave)) << 12) \
        // rate


def step_from_chain(rates: tuple[int, ...], tag: int, record: dict,
                    sharp: bool = True,
                    rate: int = MIXER_RATE) -> int | None:
    """The step the engine computes, by its own arithmetic.

    Section 32 read the chain off `0x08135CC8` and `0x08135C84`; the note
    field it works from is **twice the tag** plus bit 7's odd semitone,
    because a tag moves two semitones. The index counts downward, the
    table holds one octave of rates, and the octave is a shift:

        note   = 2 * tag + bit 7
        index  = 7616 - 64 * (note + semi - 2) - (fine >> 1)
        octave, rem = divmod(7680 - index, 768)
        step   = (((rates[rem] << 2) >> (7 - octave)) << 12) / rate

    This reproduces all sixteen tags of STEP_BY_TAG on slot 24 exactly,
    and all 100 steps the engine was seen to use across the nine modules,
    where the float model below gets 69.
    """
    return step_from_index(rates, index_for(tag, record, sharp), rate)


def step_for(tag: int, record: dict, sharp: bool = True,
             rates: tuple[int, ...] | None = None,
             rate: int = MIXER_RATE) -> int | None:
    """The step the engine would use, or None for a tag never measured.

    ``sharp`` is bit 7 of the note value, which the measured table was taken
    with set; clearing it is one semitone down.

    With ``rates`` -- the engine's own table, from ``pitch_table(rom)`` --
    this computes the engine's arithmetic exactly and honours ``rate``. The
    renderer passes it. Without it the measured table above is scaled by a
    float power of two instead, which is **one unit low** on nine of the
    hundred steps the nine modules play, and which cannot answer for a
    module running at another rate at all; the tools that have no ROM in
    hand still call it that way, and spec section 40 records what the
    difference is.
    """
    if rates is not None:
        return step_from_chain(rates, tag, record, sharp, rate)
    base = STEP_BY_TAG.get(tag)
    if base is None:
        return None
    moved = record["rungs"] - REFERENCE_RUNGS
    if not sharp:
        moved -= RUNGS_PER_SEMITONE
    return int(base * 2 ** (moved / RUNGS_PER_OCTAVE))


def period_table(rom: bytes) -> tuple[int, ...]:
    """Mode B's periods: 488 halfwords at ROM 0x138220, 1814 down to 54.

    The initialiser stores this one pointer into `[engine + 0x2C]` at
    `0x081368DA` whatever the rate, because the divide takes the rate
    afterwards. 488 zero halfwords follow it, which is what mode B reads
    when its unbounded index runs off the end.
    """
    return struct.unpack_from(f"<{PERIOD_ENTRIES}H", rom, PERIOD_TABLE_AT)


def step_table(rom: bytes, index: int) -> tuple[int, ...]:
    """The precomputed steps for one ladder rate, from the nine at 0x1389C0.

    `[engine + 0x28]` is set from the pointer list at ROM 0x0878E7AC, so
    each rate gets its own table of 488 words and 488 zero words. Every one
    of the 4,392 entries is the divide the other path performs:
    `((0x006C3E1D / (2 * period)) << 12) / rate`.
    """
    at = STEP_TABLE_AT + index * STEP_TABLE_STRIDE
    return struct.unpack_from(f"<{STEP_TABLE_USED}I", rom, at)


def step_mode_b(periods: tuple[int, ...], note: int, fine: int = 0,
                slide: int = 0, vibrato: int = 0,
                rate: int = MIXER_RATE,
                steps: tuple[int, ...] | None = None) -> int | None:
    """Mode B's step for a note in rungs, by whichever path its fields pick.

    With `steps` given and the fine, slide and vibrato all zero, this is the
    straight lookup the note start takes -- `[engine + 0x28][note]` -- and a
    note of 488 or more lands in the table's zero padding, which is a step
    of 0 and a silent channel. Otherwise it is the divide, over the period
    at `note + fine` offset by the slide at channel `+0x5E` and mode B's own
    vibrato at `+0x54`.

    The engine bounds neither index. This returns None where the divide's
    index leaves the table, because what the engine reads there is whatever
    follows it in the cartridge.
    """
    if steps is not None and not (fine or slide or vibrato):
        return steps[note] if note < STEP_TABLE_USED else 0
    i = note + fine
    if not 0 <= i < PERIOD_ENTRIES:
        return None
    return ((AMIGA_CLOCK // (2 * (periods[i] + slide + vibrato) or 1)) << 12) \
        // rate


def rung_for_index(index: int) -> int | None:
    """Mode A's index as a mode-B rung, within the few cents the two agree to.

    The two ladders are one ladder rounded twice: mode A reads one octave of
    rates and shifts, mode B divides an integer period. The offset that fits
    all 488 rungs best leaves a mean of 2.6 cents and 21 at worst, and the
    multiple of eight beside it -- 6216, which keeps whole rungs -- leaves
    3.9 and 18. So this converts a pitch, not a representation: the steps
    themselves coincide on about a fifth of the rungs.
    """
    rung, left = divmod(RUNG_FROM_INDEX - index, 8)
    if not 0 <= rung < RUNGS_AUTHORABLE:
        return None
    return rung + (left >= 4)


def author_note(rung: int) -> tuple[int, bool]:
    """The tag and bit 7 that write one mode-B rung into a pattern.

    A note value is twice the tag plus bit 7 of the instrument byte, in both
    modes; what differs is what the engine does with it. Mode B reads it as
    a period index, so a semitone is eight of these and an octave ninety-six,
    and the authorable range is 0 to 487.
    """
    if not 0 <= rung < RUNGS_AUTHORABLE:
        raise ValueError(f"rung {rung} is outside mode B's table")
    return rung >> 1, bool(rung & 1)


def lz77(data: bytes) -> bytes:
    """The BIOS's LZ77, as `svc #0x11` implements it.

    The engine's mixer is stored this way and unpacked into RAM through the
    veneer at 0x08141584, so reading the routine the cartridge actually runs
    means decompressing it rather than searching for its bytes.
    """
    if not data or data[0] != 0x10:
        raise ValueError(f"not an LZ77 stream: {data[:1].hex()}")
    size = data[1] | data[2] << 8 | data[3] << 16
    out, at = bytearray(), 4
    while len(out) < size:
        flags = data[at]
        at += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if flags & (0x80 >> bit):
                b0, b1 = data[at], data[at + 1]
                at += 2
                disp = ((b0 & 0xF) << 8 | b1) + 1
                for _ in range((b0 >> 4) + 3):
                    out.append(out[-disp])
            else:
                out.append(data[at])
                at += 1
    return bytes(out)


def mixer_code(rom: bytes, mode: int = 0) -> bytes:
    """The ARM the engine installs for a configuration's `+0x18`.

    Mode 0 is the per-channel mixer section 37 read, 160 bytes; mode 1 is
    the single-pass mixer of section 47, 1,004 bytes, which the game never
    asks for and which reads a list on the mix's own stack.
    """
    at = MIXER_STREAMS[mode]
    return lz77(rom[at:at + 0x1000])


def per_channel_byte(product: int) -> int:
    """The byte the per-channel mixer stores for one product.

    `add r7, r8, r7, asr #8` then `strb`, with nothing in the buffer yet, so
    the byte is the product's bits 8 to 15.
    """
    return (product >> 8) & 0xFF


def packed_pair_bytes(low: int, high: int) -> tuple[int, int]:
    """The two bytes the list mixer stores for a pair sharing one register.

    The low sample is accumulated into the whole word and the high one into
    its top half, then the packing masks `(acc >> 8) & 0x00FF00FF`, which
    takes the low sample's byte from bits 8 to 15 and the high sample's from
    bits 24 to 31. `lsr` is what keeps the loop counter in the mask's top
    byte from reaching the result.
    """
    acc = (low + (high << 16)) & 0xFFFFFFFF
    masked = (acc >> 8) & MIXER_PACK_MASK
    return masked & 0xFF, (masked >> 16) & 0xFF


def pair_borrows(low: int, high: int) -> bool:
    """Whether the packing loses one unit on the pair's high sample.

    The sign bits of a negative low product borrow 1 from the half above it,
    which moves the high sample's byte only when its own product is a
    multiple of 256. Exact over every pair swept: the packed byte is then
    the per-channel byte less one, and equal to it otherwise.
    """
    return low < 0 and high % 256 == 0


def row_samples(tempo: int, speed: int, rate: int = MIXER_RATE) -> int:
    """How many samples a row lasts, as the engine computes it.

    The driver's rate-change routine keeps two words on the player:
    `[player + 0x1C]` is `(tempo * 50) / 125` and `[player + 0x24]` is
    `(speed * rate) / [player + 0x1C]`, both truncating. Two truncations
    in series, so `round(rate * 2.5 / tempo)` per tick -- which is the same
    arithmetic in one step -- is only right when the tempo is a multiple of
    five. Read off the player in all nine modules, and exact in all nine:
    module 3's row is 1,261 samples at 10,512 Hz, which is the 119.96 ms
    the capture of section 4 measured, where the one-step model gives
    1,260 and 119.86.
    """
    return (speed * rate) // ((tempo * ROW_NUMERATOR) // ROW_DENOMINATOR)


def tick_samples(tempo: int, speed: int, rate: int = MIXER_RATE) -> int:
    """A row's samples divided among its ticks, as `[player + 0x30]` is."""
    return row_samples(tempo, speed, rate) // speed


def read_modules(rom: bytes) -> list[dict]:
    """Each module's header fields and its patterns, blocks included."""
    starts = module_starts(rom)
    ends = starts[1:] + [BANK_AT]
    out = []
    for i, at in enumerate(starts):
        channels = u32(rom, at + AT_CHANNELS)
        order: list[int] = []
        while rom[at + AT_ORDER_LIST + len(order)] != 0xFF:
            order.append(rom[at + AT_ORDER_LIST + len(order)])
        offs, k = [0], 0
        while True:
            v = u32(rom, at + AT_PATTERN_OFFSETS + k * 4)
            if v == 0 or v <= offs[-1]:
                break
            offs.append(v)
            k += 1
        base = at + PATTERNS_AT
        bounds = offs + [ends[i] - base]
        patterns = []
        for p in range(len(offs)):
            cur, blocks = base + bounds[p], []
            for _ch in range(channels):
                b = block(rom, cur)
                blocks.append(b)
                cur += b["size"]
            patterns.append(blocks)
        out.append({"index": i, "at": at, "channels": channels,
                    "rows": u32(rom, at + AT_ROWS),
                    "tempo": u32(rom, at + AT_TEMPO),
                    "speed": u32(rom, at + AT_SPEED),
                    "order": order, "patterns": patterns})
    return out


def wanted(module: dict) -> tuple[set[int], set[int]]:
    """The tags and instruments a module's own data asks for, rests apart."""
    tags, inst = set(), set()
    for blocks in module["patterns"]:
        for b in blocks:
            for _rows, tag, value in b["notes"]:
                if tag == REST_TAG:
                    continue          # a rest's instrument is 0, which is
                tags.add(tag)         # none; bit 7 is the pitch, not a flag
                if value & 0x7F:
                    inst.add(value & 0x7F)
    return tags, inst


def rungs(step: int, moved: float) -> int:
    """A step moved by a number of rungs, an eighth of a semitone each."""
    return max(1, int(step * 2 ** (moved / RUNGS_PER_OCTAVE)))


class Voice:
    """One mixer channel: where it is in its sample, how loud, and what the
    effect column is doing to it."""

    __slots__ = ("start", "end", "loop_at", "loop_end", "loop_add",
                 "loop_word", "pos", "step", "base_step", "target", "gain",
                 "slot", "record", "effect", "value", "phase", "held",
                 "index", "slide", "vib", "rates", "rate")

    def __init__(self, rates: tuple[int, ...],
                 rate: int = MIXER_RATE) -> None:
        # the engine's own pitch state: an index in sixty-fourths of a
        # semitone and the two excursions it adds to it, the slide at
        # channel +0x80 and the vibrato at +0x84 (spec section 41)
        self.rates, self.rate = rates, rate
        self.index = self.slide = self.vib = 0
        self.start = self.end = self.pos = self.step = self.base_step = 0
        self.loop_at = self.loop_end = 0
        self.loop_add = self.loop_word = 0
        self.gain = 0              # in the engine's own units, 0 to 64
        self.slot: int | None = None
        self.record: dict | None = None     # the instrument it sounds
        self.effect = self.value = self.phase = self.target = 0
        self.held: dict[int, int] = {}      # a tag's last non-zero value

    def retune(self) -> None:
        """The step the engine would compute from where the pitch now is."""
        self.step = step_from_index(self.rates,
                                    self.index + self.slide + self.vib,
                                    self.rate) or 0

    def trigger(self, record: dict, index: int) -> None:
        self.record = record
        self.start = record["start"]
        self.end = record["length"] * STEP_UNIT
        self.pos = 0
        # a new note sets the index and clears both excursions, which is
        # what the engine's channel does: its +0x80 read 0 on every row
        # that carried one
        self.index = self.target = index
        self.slide = self.vib = 0
        self.retune()
        self.base_step = self.step
        # the engine's own three words, read off the channel in section 40:
        # +0x0C the sample's end, +0x10 the loop start in BYTES, added to
        # the sample base once on the first wrap, and +0x14 the loop
        # LENGTH in 20.12. So it plays the sample to its own end and only
        # then jumps into the loop, where this tool used to wrap at loop
        # start plus loop length and never play the tail.
        self.loop_add = record["loop_start"] if record["loop_length"] else 0
        self.loop_word = record["loop_length"] * STEP_UNIT
        if record["loop_length"]:
            self.loop_at = record["loop_start"] * STEP_UNIT
            self.loop_end = ((record["loop_start"] + record["loop_length"])
                             * STEP_UNIT)
        else:
            self.loop_at = self.loop_end = 0
        self.gain = record["volume"]
        self.phase = 0

    def slide_to(self, tag: int, value: int, started: dict | None) -> None:
        """A note on a row with a tone portamento: the pitch to slide to, on
        the instrument the voice already sounds, whatever the cell names;
        the cell's instrument, when it names one, gives its volume back
        (section 106)."""
        if self.record is not None:
            self.target = index_for(tag, self.record,
                                    bool(value & SEMITONE_BIT))
        if started is not None:
            self.gain = started["volume"]

    def mix(self, rom: bytes, made: list[int]) -> None:
        """The voice's samples added to a run of the buffer. A voice whose
        gain comes to 0 is not mixed at all: its sample waits."""
        scaled = [contribution(byte - 256 if byte > 127 else byte, self.gain)
                  for byte in range(256)]
        if not self.running() or not contribution(-256, self.gain):
            return
        for at in range(len(made)):
            made[at] += scaled[rom[self.start + (self.pos >> 12)]]
            self.pos += self.step
            # the ARM mixer's own wrap, instruction for instruction: base
            # += the loop start once, the position loses the end it passed,
            # and the end becomes the loop length. A loop length of zero
            # stops the voice, which `running` then reports.
            while self.end and self.pos >= self.end:
                self.start += self.loop_add
                self.loop_add = 0
                self.pos -= self.end
                self.end = self.loop_word
            if not self.end:
                return

    def running(self) -> bool:
        return bool(self.step) and self.pos < self.end

    def take_effect(self, tag: int, value: int) -> None:
        """A row's effect. Value 0 on a slide means 'go on as before', which
        is how the cartridge writes tags 3 and 4 on the rows after the one
        that starts them."""
        self.effect = tag
        if value:
            self.held[tag] = value
            self.value = value
        else:
            self.value = self.held.get(tag, 0)
        # another effect leaves the vibrato's excursion as it stands: only a
        # note clears +0x84. Section 41 read it 0 under a portamento because
        # the phase had come back to 0 there (section 106)

    def tick(self, first: bool = False) -> None:
        """What the effect does on one tick of a row.

        The slides do nothing on a row's first tick -- their traces give six
        steps over a six-tick row, so five moves. The vibrato and the tone
        portamento run on every one: neither routine of the driver looks at
        the tick (section 106).
        """
        tag, value = self.effect, self.value
        if first and tag not in (VIBRATO, PORTA_TONE):
            return
        if tag in (PORTA_UP, PORTA_DOWN):
            # the engine's own excursion, in index units: a unit of the
            # slide's value is four of them, which is the half rung the
            # traces measured, and the index counts downward, so up is
            # negative. It persists until the next note.
            moved = value * PITCH_PER_SLIDE_UNIT
            self.slide += -moved if tag == PORTA_UP else moved
            self.retune()
        elif tag == PORTA_TONE and self.target != self.index:
            want = self.target - self.index     # the excursion that lands
            moved = value * PITCH_PER_SLIDE_UNIT
            if self.slide < want:
                self.slide = min(self.slide + moved, want)
            else:
                self.slide = max(self.slide - moved, want)
            self.retune()
        elif tag == VIBRATO:
            # the routine at 0x08137868, instruction for instruction, and
            # its eighths of a rung are index units as they stand -- the
            # engine's pitch unit is a sixty-fourth of a semitone, which is
            # an eighth of a rung. A positive excursion is a lower pitch.
            depth, rate = value & 0x0F, value >> 4
            eighths = (depth * VIBRATO_TABLE[(self.phase >> 2) & 0x1F]) >> 5
            self.vib = eighths if self.phase <= 0x1F else -eighths
            self.phase = ((self.phase + ((rate + 4) >> 1))
                          & VIBRATO_PHASE_MASK)
            self.retune()
        elif tag == VOLUME_SLIDE:
            moved = (value >> 4) - (value & 0x0F)
            self.gain = min(VOLUME_FULL, max(0, self.gain + moved))


def render(rom: bytes, module: dict, table: dict[int, dict],
           seconds: float | None = None,
           effects: bool = True,
           rate: int = MIXER_RATE) -> tuple[list[int], dict]:
    """Mix the module into signed 16-bit samples at `rate`, MIXER_RATE by
    default.

    `rate` is the mixing rate the steps, the row length and the output are
    all computed at. The engine picks it per module -- eight of the nine at
    10,512 Hz and module 7 at 21,024 (spec section 39) -- so
    `MODULE_RATES[index]` renders a module the way the engine runs it.

    The sequencer runs row by row and tick by tick, because the effect column
    acts between ticks, and it can be sent elsewhere by a position jump or a
    pattern break -- so the walk is a loop over a moving place in the order
    list, not a walk down it, and it is capped in case a jump sends it round
    for ever.
    """
    rows = module["rows"]
    speed, tempo = module["speed"], module["tempo"]
    rates = pitch_table(rom)        # so the steps are the engine's own
    voices = [Voice(rates, rate) for _ in range(module["channels"])]
    out: list[int] = []
    tally = {"triggered": 0, "rests": 0, "no_step": [], "no_sample": [],
             "no_pattern": [], "stopped_early": False, "rows": 0,
             "effects": {}, "jumped": 0, "broke": 0, "looped_out": False,
             # the (order index, row) of each row rendered, in order, so a
             # comparison against the engine can key by the sequencer's own
             # place instead of assuming `order * rows + row`. Module 8
             # breaks every pattern at row 47, which is exactly where that
             # assumption goes wrong (spec section 40).
             "trail": []}
    limit = None if seconds is None else int(seconds * rate)
    cap = len(module["order"]) * rows * 4
    tick_left = 0                   # the ticks' own countdown (section 90)
    order_index, row = 0, 0

    while order_index < len(module["order"]):
        if tally["rows"] >= cap:
            tally["looped_out"] = True
            break
        pattern = module["order"][order_index]
        if pattern >= len(module["patterns"]):
            tally["no_pattern"].append(pattern)
            order_index, row = order_index + 1, 0
            continue
        laid = [(expand(b["notes"], rows), expand(b["second"], rows),
                 expand(b["third"], rows))
                for b in module["patterns"][pattern]]
        jump_to: int | None = None
        break_to: int | None = None
        while row < rows:
            for ch, voice in enumerate(voices):
                note, vol, eff = (laid[ch][0][row], laid[ch][1][row],
                                  laid[ch][2][row])
                if effects and eff is not None:
                    voice.take_effect(*eff)
                    if eff[0]:
                        tally["effects"][eff[0]] = \
                            tally["effects"].get(eff[0], 0) + 1
                if note is not None:
                    tag, value = note
                    if tag == REST_TAG:
                        tally["rests"] += 1
                    else:
                        # the low seven bits are the instrument whether or
                        # not bit 7 is set: the channel's sample pointer and
                        # its gain followed them either way
                        slot = value & 0x7F
                        record = table.get(slot)
                        if effects and voice.effect == PORTA_TONE:
                            voice.slide_to(tag, value, record)
                            record = None
                        else:
                            voice.slot = slot
                        # the pitch is carried as the engine's index now,
                        # and the step comes off it; a tag the sweep never
                        # measured is still refused rather than computed
                        index = (index_for(tag, record,
                                           bool(value & SEMITONE_BIT))
                                 if record and tag in STEP_BY_TAG else None)
                        step = (step_from_index(rates, index, rate)
                                if index is not None else None)
                        if effects and voice.effect == PORTA_TONE:
                            pass                    # no new note
                        elif record is None or record["empty"]:
                            tally["no_sample"].append(voice.slot)
                        elif step is None:
                            tally["no_step"].append((tag, voice.slot))
                        else:
                            voice.trigger(record, index)
                            tally["triggered"] += 1
                if vol is not None and vol[0] != 0:
                    voice.gain = max(0, vol[0] - 1)
                if not effects:
                    continue
                if voice.effect == SET_VOLUME:
                    voice.gain = min(VOLUME_FULL, voice.value)
                elif voice.effect == SET_SPEED and voice.value:
                    if voice.value < TEMPO_FLOOR:
                        speed = voice.value
                    else:
                        tempo = voice.value
                elif voice.effect == POSITION_JUMP:
                    jump_to = voice.value
                elif voice.effect == PATTERN_BREAK:
                    break_to = voice.value

            tally["trail"].append((order_index, row))
            # the row and the ticks each have a countdown, and the ticks'
            # runs on through the rows: the row's remainder goes nowhere
            row_left, first = row_samples(tempo, speed, rate), True
            while row_left:
                if tick_left == 0:
                    if effects:
                        for voice in voices:
                            voice.tick(first=first)
                    first, tick_left = False, tick_samples(tempo, speed, rate)
                run = min(row_left, tick_left)
                made = [0] * run
                for voice in voices:
                    voice.mix(rom, made)
                out.extend(max(BUFFER_LOW, min(BUFFER_HIGH, acc))
                           * BUFFER_TO_16 for acc in made)
                row_left -= run
                tick_left -= run
            row += 1
            tally["rows"] += 1
            if limit is not None and len(out) >= limit:
                tally["stopped_early"] = True
                return out[:limit], tally
            if jump_to is not None or break_to is not None:
                break

        if jump_to is not None:
            tally["jumped"] += 1
            order_index, row = jump_to, 0
        elif break_to is not None:
            tally["broke"] += 1
            order_index, row = order_index + 1, min(break_to, rows - 1)
        else:
            order_index, row = order_index + 1, 0
    return out, tally


def write_wav(path: Path, data: list[int],
              rate: int = MIXER_RATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack(f"<{len(data)}h", *data))


def envelope(data: list[int], window: int) -> list[float]:
    """Mean absolute level per window -- what a capture can be compared
    against without caring about phase or the mixer's own filter."""
    return [sum(abs(x) for x in data[a:a + window]) / window
            for a in range(0, len(data) - window + 1, window)]


def read_capture(path: Path) -> tuple[list[int], int]:
    with wave.open(str(path)) as f:
        if f.getsampwidth() != 2:
            raise SystemExit("the capture must be 16-bit")
        n, rate, chans = f.getnframes(), f.getframerate(), f.getnchannels()
        raw = f.readframes(n)
    vals = struct.unpack_from(f"<{n * chans}h", raw, 0)
    return list(vals[::chans]), rate


def pearson(x: list[float], y: list[float]) -> float | None:
    """None when either window is flat: a flat window correlates with
    nothing, and reading that as zero would hide it."""
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sx = sum((v - mx) ** 2 for v in x) ** 0.5
    sy = sum((v - my) ** 2 for v in y) ** 0.5
    if sx == 0 or sy == 0:
        return None
    return sum((u - mx) * (v - my) for u, v in zip(x, y)) / (sx * sy)


def best_alignment(pattern: list[float],
                   haystack: list[float]) -> tuple[float | None, int]:
    """Slide the shorter envelope along the longer, coarse then fine."""
    width, span = len(pattern), len(haystack) - len(pattern)
    if span <= 0 or width < 8:
        return None, 0
    coarse = max(1, span // 400)
    best, where = -2.0, 0
    for lag in range(0, span + 1, coarse):
        r = pearson(pattern, haystack[lag:lag + width])
        if r is not None and r > best:
            best, where = r, lag
    for lag in range(max(0, where - coarse), min(span, where + coarse) + 1):
        r = pearson(pattern, haystack[lag:lag + width])
        if r is not None and r > best:
            best, where = r, lag
    return (None if best < -1.5 else best), where


def check(rom: bytes) -> int:
    bad = 0
    digest = hashlib.sha256(rom).hexdigest()
    print(f"  ROM sha256 {digest}")
    if digest != ROM_SHA256:
        print("    NOT the cartridge this tool was measured on")
        bad += 1
    table = instruments(rom)

    print("\n  the step's unit, as the machine showed it:")
    for step, length in ((4318, 5046), (4075, 5045)):
        print(f"    step {step}: {step} * {SAMPLES_PER_FRAME} = "
              f"{step * SAMPLES_PER_FRAME:,} a frame, and {length} * "
              f"{STEP_UNIT} = {length * STEP_UNIT:#010x} at the end")
    rate = 4318 * MIXER_RATE / STEP_UNIT
    print(f"    so step 4318 plays its sample at {rate:,.1f} Hz")
    if not 11080 < rate < 11083:
        print("    which is not what the pointer arithmetic gives")
        bad += 1

    print("\n  the instrument table at slot 0:")
    live = [r for r in table.values() if not r["empty"]]
    print(f"    {len(table)} records, {len(live)} filled, blank at "
          f"{[s for s, r in table.items() if r['empty']]}")
    over = [r["slot"] for r in live if r["volume"] > VOLUME_FULL]
    print(f"    volume from {min(r['volume'] for r in live)} to "
          f"{max(r['volume'] for r in live)}, none above "
          f"{VOLUME_FULL}: {not over}")
    if over:
        bad += 1
    loops = [r for r in live if r["loop_length"]]
    print(f"    {len(loops)} samples loop, and loop start plus loop length "
          f"lands inside the sample for all of them: "
          f"{all(r['loop_start'] + r['loop_length'] <= r['length'] for r in loops)}")
    for r in loops:
        print(f"      slot {r['slot']}: {r['loop_start']} + "
              f"{r['loop_length']} = {r['loop_start'] + r['loop_length']} "
              f"of {r['length']}")
    if not all(r["loop_start"] + r["loop_length"] <= r["length"]
               for r in loops):
        bad += 1
    end = max(r["start"] + r["length"] for r in live)
    print(f"    the bank runs {table[1]['start']:#08x}..{end:#08x}, inside "
          f"the cartridge: {end <= len(rom)}")
    if end > len(rom):
        bad += 1

    print("\n  the rung model against the instrument sweep:")
    ok = sum(1 for s, want in SWEPT_AT_TAG_18.items()
             if step_for(0x18, table[s]) == want)
    off = [(s, step_for(0x18, table[s]), w)
           for s, w in SWEPT_AT_TAG_18.items()
           if step_for(0x18, table[s]) != w]
    print(f"    {ok} of {len(SWEPT_AT_TAG_18)} slots exact; off by: "
          + (", ".join(f"slot {s} gives {g} not {w}" for s, g, w in off)
             or "nothing"))
    if ok < len(SWEPT_AT_TAG_18) - 1:
        print("    the model no longer reproduces the sweep")
        bad += 1

    print("\n  bit 7 of a note value, against the steps measured with it "
          "cleared:")
    for slot, tag, with_bit, without in ((24, 0x18, 4318, 4075),
                                         (24, 0x14, 2720, 2567),
                                         (49, 0x18, 4135, 3903),
                                         (87, 0x18, 3282, 3097)):
        mine = step_for(tag, table[slot], False)
        print(f"    slot {slot:2d} tag {tag:#04x}: set {with_bit}, cleared "
              f"{without}, and this tool gives {mine} -- "
              f"{96 * math.log2(without / with_bit):+.2f} rungs measured")
        if abs(mine - without) > 2:
            print("      which the renderer does not reproduce")
            bad += 1

    clear = sharp = 0
    odd_without = odd_with = total_gaps = 0
    for m in read_modules(rom):
        for blocks in m["patterns"]:
            for b in blocks:
                last_flat = last_sharp = None
                for _rows, tag, value in b["notes"]:
                    if tag == REST_TAG:
                        continue
                    if value & SEMITONE_BIT:
                        sharp += 1
                    else:
                        clear += 1
                    flat = 2 * tag
                    pitched = flat + (1 if value & SEMITONE_BIT else 0)
                    if last_flat is not None:
                        total_gaps += 1
                        odd_without += abs(pitched - last_sharp) % 2
                        odd_with += abs(flat - last_flat) % 2
                    last_flat, last_sharp = flat, pitched
    print(f"    {sharp} values carry the bit and {clear} do not, and a rest "
          f"always carries it")
    print(f"    of {total_gaps} intervals, {odd_with} are odd when the bit "
          f"is ignored and {odd_without} when it is read")
    if odd_with or not odd_without:
        print("    the bit is what makes the scale chromatic, and that no "
              "longer holds")
        bad += 1

    print("\n  the record's volume against the gains measured at +0x18:")
    hit = sum(1 for s, g in MEASURED_GAIN.items()
              if table[s]["volume"] == g)
    print(f"    {hit} of {len(MEASURED_GAIN)} slots")
    if hit != len(MEASURED_GAIN):
        bad += 1

    print("\n  the tags, two semitones apart:")
    tags = sorted(STEP_BY_TAG)
    ratios = [STEP_BY_TAG[b] / STEP_BY_TAG[a] for a, b in zip(tags, tags[1:])]
    want = 2 ** (2 / 12)
    worst = max(abs(r - want) / want for r in ratios)
    print(f"    {len(ratios)} ratios, mean {sum(ratios) / len(ratios):.5f} "
          f"against {want:.5f}, worst {worst:.2%}")
    if worst > 0.005:
        bad += 1

    print("\n  what each module asks for, and which slots it uses:")
    blocks, prev = [], 0
    for m in read_modules(rom):
        tags, inst = wanted(m)
        miss_t = sorted(t for t in tags if t not in STEP_BY_TAG)
        miss_i = sorted(i for i in inst
                        if i not in table or table[i]["empty"])
        state = "renderable" if not (miss_t or miss_i) else "partial"
        print(f"    module {m['index']} at {m['at']:#08x}: {state}, slots "
              f"{min(inst)}..{max(inst)}, {len(tags)} tags")
        if miss_t:
            print(f"      tags with no measured step: {miss_t}")
        if miss_i:
            print(f"      instruments with no record: {miss_i}")
        blocks.append((m["index"], min(inst), max(inst)))
    overlaps = [(a, b) for a in blocks for b in blocks
                if a[0] < b[0] and a[2] >= b[1]]
    print(f"    {len(blocks)} blocks, {len(overlaps)} overlapping, covering "
          f"slots {blocks[0][1]}..{blocks[-1][2]}")
    if overlaps:
        print("    the blocks overlap, so the bank is not partitioned")
        bad += 1

    print("\n  the effect column, and what each tag was measured to move:")
    print(f"    the slide moves value / 2 rungs a tick, which is "
          f"{PITCH_PER_SLIDE_UNIT} index units of the engine's own "
          f"sixty-fourths: {PITCH_PER_SLIDE_UNIT / EIGHTHS_PER_RUNG} of a "
          f"rung, exactly the {RUNGS_PER_SLIDE_UNIT} measured (spec "
          f"section 41)")
    if PITCH_PER_SLIDE_UNIT / EIGHTHS_PER_RUNG != RUNGS_PER_SLIDE_UNIT:
        bad += 1
    used = {}
    for m in read_modules(rom):
        for blocks in m["patterns"]:
            for b in blocks:
                for _rows, tag, value in b["third"]:
                    if tag:
                        used.setdefault(tag, set()).add(value)
    for tag in sorted(used):
        print(f"    tag {tag:2d} {EFFECT_NAMES.get(tag, 'UNKNOWN'):19s} "
              f"values {sorted(used[tag])}")
    unknown = sorted(t for t in used if t not in EFFECT_NAMES)
    print(f"    {len(used)} tags appear in the cartridge, {len(unknown)} of "
          f"them unidentified{': ' + str(unknown) if unknown else ''}")
    if unknown:
        bad += 1
    stored = tuple(rom[VIBRATO_TABLE_AT:
                       VIBRATO_TABLE_AT + len(VIBRATO_TABLE)])
    print(f"    the vibrato table is in the cartridge at "
          f"{VIBRATO_TABLE_AT:#08x}: {len(VIBRATO_TABLE)} bytes, peak "
          f"{max(VIBRATO_TABLE)} at index "
          f"{VIBRATO_TABLE.index(max(VIBRATO_TABLE))}, and the ROM still "
          f"holds them: {stored == VIBRATO_TABLE}")
    print(f"    the routine forks at {VIBRATO_FORK:#010x} on the engine's "
          f"mode word; this renderer models the mode this cartridge runs")
    print(f"    the other path {VIBRATO_MODE_B:#010x} indexes the same table "
          f"by {VIBRATO_B_TABLE_BYTES} values of a six-bit phase, scales by "
          f">> {VIBRATO_B_SHIFT} and writes +{VIBRATO_B_WRITES:#04x}: forced "
          f"inside this mode it gave {VIBRATO_B_STEPS_FORCED} distinct step "
          f"against {VIBRATO_A_STEPS}, because the pitch chain reads +0x80 "
          f"and +0x84 and not +{VIBRATO_B_WRITES:#04x}")
    print(f"    its excursion was predicted from the ROM on "
          f"{VIBRATO_B_EXACT} of {VIBRATO_B_EXACT} ticks, the phases past "
          f"the table included")
    if VIBRATO_B_TABLE_BYTES <= len(VIBRATO_TABLE):
        print("    which would no longer read past the table")
        bad += 1
    if VIBRATO_B_STEPS_FORCED >= VIBRATO_A_STEPS:
        bad += 1
    if stored != VIBRATO_TABLE:
        bad += 1
    print(f"    the phase advances (rate + 4) >> 1 a tick: "
          + ", ".join(f"{r}->{(r + 4) >> 1}" for r in (1, 2, 3, 4, 6, 8, 11,
                                                       15)))
    measured_advance = {1: 2, 2: 3, 3: 3, 4: 4, 6: 5, 8: 6, 11: 7, 15: 9}
    if any((r + 4) >> 1 != a for r, a in measured_advance.items()):
        print("    which is not what the machine showed")
        bad += 1
    voice = Voice(pitch_table(rom))
    voice.index = voice.target = index_for(0x18, table[REFERENCE_SLOT])
    voice.retune()
    voice.base_step = voice.step
    voice.take_effect(VIBRATO, 0x8F)
    ladder = []
    for _ in range(64):
        voice.tick()
        ladder.append(voice.step)
    print(f"    at value 0x8f the step runs "
          f"{min(ladder)}..{max(ladder)}, both sides of 4318: "
          f"{min(ladder) < 4318 < max(ladder)}")
    if not min(ladder) < 4318 < max(ladder):
        bad += 1

    print("\n  the mixer's own arithmetic, read out of the routine:")
    print(f"    the veneer {MIXER_VENEER:#010x} is `bx r3` with "
          f"r3 = [engine + {MIXER_FIELD:#04x}], which held "
          f"{MIXER_IN_IWRAM:#010x}: ARM code in IWRAM")
    if MIXER_IN_IWRAM & 1 or MIXER_IN_IWRAM >> 24 != 3:
        print("    which is not an even IWRAM address, so not ARM in RAM")
        bad += 1
    got = struct.unpack_from("<I", rom, MIXER_VENEER - 0x08000000)[0]
    print(f"    the veneer's own word is {got:#010x} = `bx r3` plus a "
          f"`movs r0, r0`: {got == 0x46C04713 or got & 0xFFFF == 0x4718}")
    if got & 0xFFFF != 0x4718:
        bad += 1
    at, was, now = MIXER_PATCHED_WORD
    pool = struct.unpack_from("<I", rom, MIXER_SOURCE_IN_ROM + at)[0]
    print(f"    its ROM source {0x08000000 + MIXER_SOURCE_IN_ROM:#010x} "
          f"differs "
          f"from the installed copy in one word, at +{at:#04x}: the ROM "
          f"loads {was:#010x} into fp and the copy sets {now:#010x}")
    if pool != 0xE51FB034:
        print(f"      but that word reads {pool:#010x}, not the pool load")
        bad += 1
    print(f"    the gain is scaled three times before the call, by "
          + ", ".join(f"[engine + {k:#06x}] ({v})"
                      for k, v in sorted(MIXER_GAIN_WORDS.items())))
    print(f"    so: (((gain * {MIXER_VOLUME}) >> {MIXER_GAIN_SHIFT}) * "
          f"sample) >> {MIXER_SHIFT}, with the second and third scalings "
          f"identities at 64")
    s = MIXER_SWEEP
    print(f"    swept against the machine: {s['exact']} of {s['readings']} "
          f"readings over {s['sample values']} sample values and "
          f"{s['gains']} gains")
    if s["exact"] != s["readings"]:
        bad += 1
    print("    and the four points the fitted law missed:")
    for gain, (eff, real, fitted) in sorted(MIXER_MISSES.items()):
        mine = contribution(127, gain)
        print(f"      gain {gain:3d}: (g * {MIXER_VOLUME}) >> 6 = {eff:3d}, "
              f"so {real:3d} against the fitted {fitted:3d}, and this tool "
              f"now gives {mine}")
        if mine != real or real == fitted:
            bad += 1
        if (127 * gain * MIXER_MULTIPLIER) >> MIXER_FITTED_SHIFT != fitted:
            bad += 1
    print(f"    past eight bits it wraps rather than clamps, since the "
          f"routine ends in `strb` (measured in a race, so at "
          f"V1 = {MIXER_VOLUME_IN_A_RACE}):")
    for gain, value in sorted(MIXER_WRAPS.items()):
        eff = (gain * MIXER_VOLUME_IN_A_RACE) >> MIXER_GAIN_SHIFT
        raw = (eff * 127) >> MIXER_SHIFT
        wrapped = ((raw + 128) & 0xFF) - 128
        print(f"      gain {gain:4d}: {raw:4d} wraps to {wrapped:4d}, "
              f"measured {value:4d}: {wrapped == value}")
        if wrapped != value:
            bad += 1
    got, of = MIXER_WRAP_READINGS
    print(f"      {got} of {of} readings, five of them wrapped")
    if got != of:
        bad += 1
    print("    and what reading it did to this tool's own output, each "
          "module rendered both ways over 20 seconds:")
    for module, share in sorted(RENDER_CHANGED.items()):
        print(f"      module {module}: {share:5.2f}% of samples moved, peak "
              f"{RENDER_PEAKS[module]} either way")
    unchanged = [m for m, s in RENDER_CHANGED.items() if not s]
    print(f"      {len(unchanged)} of {len(RENDER_CHANGED)} modules are "
          f"unchanged: {unchanged}")
    if max(RENDER_CHANGED.values()) > 10 or not unchanged:
        bad += 1
    if RENDER_PEAKS[3] != 26 or RENDER_PEAKS[7] != 35:
        print("      but the peaks section 27 recorded have moved")
        bad += 1
    print(f"    and the same for the row length, over the same "
          f"{ROW_LAW_WINDOW} seconds (spec section 39):")
    for module, share in sorted(ROW_LAW_CHANGED.items()):
        before, after = ROW_LAW_PEAKS[module]
        print(f"      module {module}: {share:5.2f}% of samples moved, peak "
              f"{before} -> {after}")
        if RENDER_PEAKS[module] != before:
            print("        but that is not the peak the mixer's law left")
            bad += 1
    still = [m for m, s in ROW_LAW_CHANGED.items() if not s]
    print(f"      {len(still)} module is untouched, {still}, whose tempo "
          f"the two laws agree on: "
          f"{ROW_MODEL_WAS[still[0]][0] == ROW_MODEL_WAS[still[0]][1]}")
    if len(still) != 1 or ROW_MODEL_WAS[still[0]][0] \
            != ROW_MODEL_WAS[still[0]][1]:
        bad += 1
    if ROW_LAW_PEAKS[3][1] != 26:
        print("      and module 3's peak no longer matches the engine's 26")
        bad += 1

    print("\n  the level, against the engine, in all nine modules "
          "(spec section 39):")
    print("    module   engine   render   rows   exact   within 2   mean|d|")
    for index, (rows, exact, two, mean_d, theirs, mine) in \
            sorted(ROW_AGREEMENT.items()):
        print(f"    {index:6d}   {theirs:6d}   {mine:6d}   {rows:4d}   "
              f"{exact:5d}   {two:8d}   {mean_d:7.2f}")
        if ENGINE_PEAKS[index] != theirs:
            print("      but that is not the peak the engine reached")
            bad += 1
        if exact > rows or two > rows or two < exact:
            bad += 1
    t = ROW_AGREEMENT_TOTAL
    print(f"    over all nine: {t['exact']} of {t['rows']} rows exact, "
          f"{t['within 1']} within 1, {t['within 2']} within 2, mean "
          f"|difference| {t['mean']} of {BUFFER_HIGH}")
    if sum(v[0] for v in ROW_AGREEMENT.values()) != t["rows"]:
        bad += 1
    exact_peaks = [k for k, v in ROW_AGREEMENT.items() if v[4] == v[5]]
    print(f"    the peaks agree exactly on {len(exact_peaks)} of "
          f"{len(ROW_AGREEMENT)} modules: {exact_peaks}")
    if len(exact_peaks) != len(ROW_AGREEMENT):
        bad += 1
    got, of = ROW_SHIFT_UNANIMOUS
    print(f"    the reading's lag of {ROW_READING_SHIFT} row was scanned "
          f"and wins in {got} of {of} modules")
    if got != of:
        bad += 1
    breaks, at = MODULE_EIGHT_BREAKS
    rendered, assumed = MODULE_EIGHT_ROWS
    print(f"    and module 8 is keyed by the render's own trail, not by "
          f"order * {ROWS_PER_PATTERN} + row: its {breaks} patterns all "
          f"break at row {at}, so it renders {rendered} rows where that key "
          f"expects {assumed}")
    was = ROW_AGREEMENT_WAS[8]
    now = ROW_AGREEMENT[8]
    print(f"      which read {was[1]} of {was[0]} rows exact at a mean of "
          f"{was[3]}, and reads {now[1]} of {now[0]} at {now[3]} once keyed "
          f"properly and once the pitch and the loop are the engine's")
    if now[3] >= was[3] or now[1] <= was[1]:
        print("      but the correction no longer improves it")
        bad += 1
    print("    the three corrections, on the same rows:")
    for label, (exact, mean_d) in AGREEMENT_STAGES.items():
        print(f"      {label:30}  {exact} exact, mean {mean_d}")
    stages = list(AGREEMENT_STAGES.values())
    if [v[0] for v in stages] != sorted(v[0] for v in stages) \
            or [v[1] for v in stages] != sorted((v[1] for v in stages),
                                                reverse=True):
        print("      but they no longer improve in order")
        bad += 1
    if stages[-1][0] != ROW_AGREEMENT_TOTAL["exact"] \
            or stages[-1][1] != ROW_AGREEMENT_TOTAL["mean"]:
        bad += 1
    before, after, was_mean, now_mean = MODULE_EIGHT_PITCH
    print(f"      module 8 on the pitch chain: {before} -> {after} rows "
          f"exact, mean {was_mean} -> {now_mean}")
    before, after, was_mean, now_mean = MODULE_FOUR_LOOP
    print(f"      module 4 on the engine's loop: {before} -> {after} rows "
          f"exact, mean {was_mean} -> {now_mean}, and its peak reaches the "
          f"engine's {ENGINE_PEAKS[4]}")
    if ROW_AGREEMENT[4][5] != ENGINE_PEAKS[4] \
            or ROW_AGREEMENT[8][1] != MODULE_EIGHT_PITCH[1] \
            or ROW_AGREEMENT[4][1] != MODULE_FOUR_LOOP[1]:
        bad += 1

    print("\n  the pitch chain against the float model (spec section 40):")
    rates = pitch_table(rom)
    ref = table[24]
    hits = [tag for tag, want in STEP_BY_TAG.items()
            if step_from_chain(rates, tag, ref) == want]
    print(f"    the chain reproduces {len(hits)} of {len(STEP_BY_TAG)} "
          f"measured tags on slot {REFERENCE_SLOT} exactly")
    if len(hits) != len(STEP_BY_TAG):
        bad += 1
    got, of = PITCH_CHAIN_STEPS
    mine, also = PITCH_MODEL_STEPS
    print(f"    and of the {of} steps the nine modules were seen to play, "
          f"at each module's own rate, the chain gets {got} and the float "
          f"model {mine}")
    if got != of or mine >= of:
        bad += 1
    for index, (missed, steps) in sorted(PITCH_MODEL_MISSED.items()):
        print(f"      module {index}: the model missed {missed} of {steps}"
              + ("  (a factor of two: that module runs at "
                 f"{MODULE_RATES[index]} Hz, where the model computes for "
                 f"{MIXER_RATE})"
                 if MODULE_RATES[index] != MIXER_RATE else
                 "  (one unit low, the float model's truncation)"))
    print(f"    the engine's loop fields: "
          + ", ".join(f"+{k:#04x} {v}" for k, v in sorted(LOOP_FIELDS.items())))
    for slot, (length, start, loop) in sorted(LOOP_SLOTS.items()):
        record = table[slot]
        print(f"      slot {slot}: length {length}, loop {start}+{loop}, "
              f"so {LOOP_TAIL[slot]} byte(s) the old wrap never played: "
              f"{(record['length'], record['loop_start'], record['loop_length']) == (length, start, loop)}")
        if (record["length"], record["loop_start"],
                record["loop_length"]) != (length, start, loop):
            bad += 1
        if length - start - loop != LOOP_TAIL[slot]:
            bad += 1
    m8 = read_modules(rom)[8]
    _, tally = render(rom, m8, instruments(rom))
    print(f"      the render breaks {tally['broke']} times and lays "
          f"{len(tally['trail'])} rows, the last of them "
          f"{tally['trail'][-1]}")
    if tally["broke"] != breaks or len(tally["trail"]) != rendered:
        print(f"      and module 8 no longer breaks {breaks} times")
        bad += 1
    if [t for t in tally["trail"] if t[1] > at]:
        print(f"      and its trail now passes row {at}")
        bad += 1
    # spec section 89: module 8's break is the engine's own, and every tag
    # this tool implements is one the engine implements at the row start --
    # the per-tick table's bound of ten is not the engine's whole answer.
    m7 = read_modules(rom)[7]
    _, seven = render(rom, m7, instruments(rom))
    print(f"      and module 7 triggers {seven['triggered']} notes, "
          f"skipping {len(seven['no_sample'])} for no sample and "
          f"{len(seven['no_step'])} for no measured step")
    if (seven["triggered"], len(seven["no_sample"]),
            len(seven["no_step"])) != MODULE_SEVEN_RENDER:
        print(f"      which is not {MODULE_SEVEN_RENDER} -- section 24 read "
              f"the instrument from the low seven bits regardless of bit 7, "
              f"and section 89 struck the open item that said otherwise")
        bad += 1
    if sorted(EFFECT_NAMES) != sorted(ENGINE_ROW_TAGS_USED):
        print(f"      and the tags this tool implements, "
              f"{sorted(EFFECT_NAMES)}, are no longer the ones section 89 "
              f"checked against the engine's row-start table")
        bad += 1

    print("\n  what that reading does to the engine's exact bytes "
          "(spec section 106)")
    for index, (rows, exact, mean_d) in sorted(PEAK_READING_ALONE.items()):
        print(f"    module {index}: {exact} of {rows} rows exact, mean "
              f"{mean_d}, against {ROW_AGREEMENT[index][3]} recorded")
    worst = max(PEAK_READING_ALONE, key=lambda m: PEAK_READING_ALONE[m][2])
    print(f"    module {worst} is the worst with no byte apart, as it is in "
          f"the table above")
    if worst != max(ROW_AGREEMENT, key=lambda m: ROW_AGREEMENT[m][3]):
        bad += 1

    print("\n  two clocks, and a remainder that goes nowhere (spec "
          "section 90)")
    print(f"    the sequencer keeps a row countdown at + "
          f"{ROW_LEFT_AT:#04x} reloaded from + {ROW_RELOAD_AT:#04x}, and a "
          f"tick countdown at + {TICK_LEFT_AT:#04x} reloaded from + "
          f"{TICK_RELOAD_AT:#04x} -- the second is the field section 39 "
          f"did not have")
    wrong = 0
    for module, (row, tick) in sorted(CLOCK_PERIODS.items()):
        _ch, speed, tempo, rate = MODULE_TIMING[module][:4]
        divisor = (tempo * 50) // 125
        if ((speed * rate) // divisor, rate // divisor) != (row, tick) \
                or row // speed != tick \
                or row != MODULE_TIMING[module][5]:
            wrong += 1
    print(f"    every period follows the engine's own arithmetic, the row "
          f"as (speed * rate) / ((tempo * 50) / 125) and the tick as the "
          f"same without the speed: "
          f"{len(CLOCK_PERIODS) - wrong} of {len(CLOCK_PERIODS)}")
    if wrong:
        bad += 1
    rems = {m: row % MODULE_TIMING[m][1]
            for m, (row, _t) in CLOCK_PERIODS.items()}
    leave = sum(1 for r in rems.values() if r)
    print(f"      the remainders are {dict(sorted(rems.items()))}, so "
          f"{leave} of {len(rems)} modules leave one")
    print(f"    on crossing, each clock reloads its period LESS the "
          f"overshoot: the tick clock fits the row clock's advance on "
          f"{CLOCK_CARRY_FIT[0]:,} of {CLOCK_CARRY_FIT[1]:,} frame pairs, "
          f"over {CLOCK_WALKS} walks of {CLOCK_FRAMES:,} frames")
    print(f"      and a clock that reset to its period instead would fit "
          f"{CLOCK_RESET_FIT[0]} of {CLOCK_RESET_FIT[1]:,} crossings")
    if CLOCK_CARRY_FIT[0] != CLOCK_CARRY_FIT[1] \
            or CLOCK_CARRY_FIT[1] != CLOCK_WALKS * (CLOCK_FRAMES - 1) \
            or CLOCK_RESET_FIT[0] or leave != 7:
        bad += 1
    for rate, advance in sorted(CLOCK_ADVANCE.items()):
        print(f"      the advance is the mixer's own output: {advance:.2f} "
              f"a frame at {rate:,} Hz against {rate / CLOCK_FPS:.2f}")
        if abs(advance - rate / CLOCK_FPS) > 0.01:
            bad += 1
    print("    so the tick grid slides against the row grid, every row:")
    for module, (rem, step, turns, right) in sorted(CLOCK_DRIFT.items()):
        tick = CLOCK_PERIODS[module][1]
        print(f"      module {module}, remainder {rem}: the phase steps "
              f"{step} = -{rem} mod {tick} on {right} of {turns} row turns")
        if step != (-rem) % tick or right != turns \
                or rem != rems[module]:
            bad += 1
    short = sorted(m for m, (_r, t) in CLOCK_PERIODS.items()
                   if t < min(CLOCK_ADVANCE.values()))
    print(f"      a row holds exactly its speed in tick indices only where "
          f"the row divides: {CLOCK_EXACT_ROWS[0]} of "
          f"{CLOCK_EXACT_ROWS[1]} rows of the two that do; and module "
          f"{short[0]} is the only one whose tick is shorter than a "
          f"frame's output, which is why the advance comes from the row "
          f"clock")
    if CLOCK_EXACT_ROWS[0] != CLOCK_EXACT_ROWS[1] \
            or short != [CLOCK_SHORT_TICK]:
        bad += 1

    print("\n  the tick gate, and what section 90 got wrong about it "
          "(spec section 91)")
    lo, hi = TICK_GATE_RANGE
    speed_one = MODULE_TIMING[1][1]
    print(f"    the gate the effects test is at + {TICK_GATE_AT:#04x}: "
          f"reset to {lo} at the row and advanced on every crossing, so "
          f"{speed_one} crossings take it to {hi} -- the range "
          f"{lo}..{hi} is normal and not an extra tick")
    print(f"      module 1's 700 frames fall by gate value "
          f"{TICK_GATE_FRAMES}, the {TICK_GATE_FRAMES[hi]} at {hi} being "
          f"each row's tail")
    if hi != speed_one or lo != 0 \
            or sorted(TICK_GATE_FRAMES) != list(range(lo, hi + 1)):
        bad += 1
    print(f"    tag 10 at value 1 falls one unit per crossing except the "
          f"{lo} -> {lo + 1} one: {SLIDE_BY_CROSSING[0]} of "
          f"{SLIDE_BY_CROSSING[1]} frame pairs, with "
          f"{SLIDE_SKIPPED_AT_GATE_ZERO} skipped at gate {lo} -- one a row "
          f"-- and {SLIDE_AT_TOP_GATE} applied at gate {hi}")
    if SLIDE_BY_CROSSING[0] + SLIDE_UNEXPLAINED != SLIDE_BY_CROSSING[1] \
            or SLIDE_AT_TOP_GATE > SLIDE_SKIPPED_AT_GATE_ZERO:
        bad += 1
    print(f"      so a row has {speed_one} crossings and {speed_one - 1} "
          f"applications, which is what section 77 measured")
    for module, crossings in sorted(CROSSINGS_A_ROW.items()):
        row, tick = CLOCK_PERIODS[module]
        speed = MODULE_TIMING[module][1]
        print(f"      module {module}: {row} / {tick} = {crossings:.4f} "
              f"crossings a row against {speed}, so one gain unit of "
              f"{VOLUME_FULL} every {DRIFT_ROWS_A_UNIT[module]} rows")
        if abs(row / tick - crossings) > 0.0001 \
                or DRIFT_ROWS_A_UNIT[module] != tick // (row % speed):
            bad += 1
    print(f"      too little for section 41's residual of "
          f"{ROW_AGREEMENT_TOTAL['mean']} of {BUFFER_HIGH}, and still what "
          f"moved 789 of module 1's samples by a unit until section 106")
    print(f"      and a {speed_one + 1}th crossing does happen: crossings "
          f"counted inside each sampled row window gave "
          f"{CROSSINGS_SEEN_A_ROW}, the single "
          f"{max(CROSSINGS_SEEN_A_ROW)} being the one row in "
          f"{DRIFT_ROWS_A_UNIT[1]} the arithmetic predicts")
    if max(CROSSINGS_SEEN_A_ROW) != speed_one + 1 \
            or CROSSINGS_SEEN_A_ROW[speed_one + 1] != 1:
        bad += 1
    if ENGINE_PEAKS[7] != 35 or ROW_AGREEMENT[7][5] != 35:
        print("    but module 7 no longer reaches the engine's 35")
        bad += 1

    print("\n  the pitch on the engine's index (spec section 41):")
    got, of = PITCH_SUM_READINGS
    print(f"    step == chain(index + [channel + {SLIDE_FIELD:#04x}] + "
          f"[channel + {VIBRATO_FIELD:#04x}]) on {got} of {of} readings of "
          f"module 7, the only module with pitch effects")
    if got != of:
        bad += 1
    p = PITCH_STATE_MATCH
    print(f"    and the renderer's own state against the engine's, row by "
          f"row over {p['rows']} rows: " + ", ".join(
              f"{k} {p[k]}" for k in ("index", "slide", "vib", "total",
                                      "step")))
    if any(p[k] != p["rows"] for k in ("index", "slide", "vib", "total",
                                       "step")):
        bad += 1
    print(f"      ({p['dropped']} rows dropped, where the render had not "
          f"triggered that voice yet)")
    before, after, was_mean, now_mean, was_peak, now_peak = \
        MODULE_SEVEN_RATE
    print(f"    rendering module 7 at the {MODULE_RATES[7]} Hz the engine "
          f"gives it: {before} -> {after} rows exact, mean {was_mean} -> "
          f"{now_mean}, peak {was_peak} -> {now_peak}")
    if (after, now_peak) != (ROW_AGREEMENT[7][1], ROW_AGREEMENT[7][5]) \
            or now_peak != ENGINE_PEAKS[7]:
        bad += 1
    if MODULE_RATES[7] == MIXER_RATE:
        bad += 1

    print("\n  what the machine makes of one buffer byte:")
    print(f"    {OUTPUT_PER_BYTE['A and B']} units of output a byte with "
          f"both FIFOs routed, {OUTPUT_PER_BYTE['A only']} with A alone: "
          f"a factor of "
          f"{OUTPUT_PER_BYTE['A and B'] // OUTPUT_PER_BYTE['A only']}")
    if OUTPUT_PER_BYTE["A and B"] != DIRECT_B_FACTOR \
            * OUTPUT_PER_BYTE["A only"]:
        print("    which is not the doubling direct sound B was measured to "
              "be")
        bad += 1
    print(f"    the rails {OUTPUT_RAIL[0]} and {OUTPUT_RAIL[1]} fall at a "
          f"byte of {OUTPUT_USABLE['A and B']}, not "
          f"{OUTPUT_USABLE['A only']}, so this render's clamp at "
          f"{BUFFER_HIGH} is the wider of the two")
    if OUTPUT_USABLE["A and B"] >= BUFFER_HIGH:
        bad += 1
    if OUTPUT_RAIL[1] > OUTPUT_PER_BYTE["A and B"] * OUTPUT_USABLE["A and B"]:
        print("    and the positive rail is past 384 * 64 after all")
        bad += 1
    print(f"    the music peaks at {MEASURED_PEAKS['the music alone']}, "
          f"inside both; four effects at gain 72 reach "
          f"{MEASURED_PEAKS['four effects at gain 72']}, outside one: "
          f"{MEASURED_PEAKS['the music alone'] < OUTPUT_USABLE['A and B'] < MEASURED_PEAKS['four effects at gain 72']}")
    if not MEASURED_PEAKS["the music alone"] < OUTPUT_USABLE["A and B"] \
            < MEASURED_PEAKS["four effects at gain 72"]:
        bad += 1

    print("\n  where the first factor comes from (spec section 38):")
    print(f"    one accessor writes each volume: "
          + ", ".join(f"[engine + {k:#06x}] at {v:#010x} "
                      f"({VOLUME_CALL_SITES[k]} call sites)"
                      for k, v in sorted(VOLUME_SETTERS.items())))
    print(f"    every site reads one word -- the music setting at "
          f"{MUSIC_SETTING_AT:#010x}, the effects one at "
          f"{EFFECTS_SETTING_AT:#010x} -- which is profile + "
          f"{SETTING_IN_PROFILE[0]:#05x}, {SETTING_IN_PROFILE[1]}, "
          f"defaulting to {SETTING_DEFAULTS['music']} and "
          f"{SETTING_DEFAULTS['effects']}")
    print(f"    a scene start passes min(s << {VOLUME_SHIFT}, "
          f"{VOLUME_CLAMP}) and the refresher at "
          f"{VOLUME_REFRESHER['music']:#010x} passes "
          f"min({VOLUME_REFRESH_FACTOR} * s, {VOLUME_CLAMP}):")
    for setting, want in sorted(VOLUME_SWEPT.items()):
        law = min(setting << VOLUME_SHIFT, VOLUME_CLAMP)
        print(f"      setting {setting}: measured {want:2d}, "
              f"law {law:2d}: {law == want}")
        if law != want:
            bad += 1
    s = VOLUME_SWEEP
    print(f"      {s['exact']} of {s['readings']} readings, the clamp "
          f"biting once")
    if s["exact"] != s["readings"]:
        bad += 1
    print(f"    and the refresher's law, read off the game's own countdown:")
    for setting, want in sorted(VOLUME_FROM_THE_GAME.items(), reverse=True):
        law = min(VOLUME_REFRESH_FACTOR * setting, VOLUME_CLAMP)
        print(f"      setting {setting}: measured {want:2d}, "
              f"law {law:2d}: {law == want}")
        if law != want:
            bad += 1
    if VOLUME_FROM_THE_GAME[4] != MIXER_VOLUME \
            or min(4 << VOLUME_SHIFT, VOLUME_CLAMP) != MIXER_VOLUME_IN_A_RACE:
        print("      but the two scalings no longer give 36 and 32 from 4")
        bad += 1
    print(f"    and what steps the setting down before a race is nothing: "
          f"the screen handler {FADE_HANDLER:#010x} computes it (spec "
          f"section 43), (|[{FADE_COUNTER_AT:#010x}]| * [profile + "
          f"{FADE_SAVED_AT:#05x}]) >> {FADE_SHIFT}, and applies it with the "
          f"refresher:")
    for forced, (sequence, held) in FADE_RUNS.items():
        steps = len(sequence) - 2       # the start and the restore are not
        print(f"      forcing {forced:32} -> {list(sequence)}, the law held "
              f"on {held} of {steps} fade steps")
        if held != steps:
            bad += 1
    if FADE_RUNS["the saved setting to 8"][0][1] != 7 \
            or FADE_RUNS["the saved setting to 8"][0][-1] != 8:
        print("      but forcing the saved setting no longer scales it")
        bad += 1
    print(f"\n    the save the nibble really comes from (spec section 45):")
    print(f"      the cartridge declares "
          f"{SAVE_TYPE.decode()} at {SAVE_TYPE_AT:#010x}: "
          f"{rom[SAVE_TYPE_AT - 0x08000000:SAVE_TYPE_AT - 0x08000000 + len(SAVE_TYPE)] == SAVE_TYPE}")
    if rom[SAVE_TYPE_AT - 0x08000000:
            SAVE_TYPE_AT - 0x08000000 + len(SAVE_TYPE)] != SAVE_TYPE:
        bad += 1
    print(f"      {SAVE_CHECKER:#010x} reads {SAVE_PAGES} pages of "
          f"{SAVE_PAGE_BYTES} = {SAVE_PAGES * SAVE_PAGE_BYTES} bytes through "
          f"DMA3 at {SAVE_DMA_SOURCE:#010x}, and gates "
          f"{SAVE_LOADER:#010x} on sum(+0x000..+{SAVE_SUMMED - 1:#05x}) + "
          f"{SAVE_MAGIC:#010x} == the word at +{SAVE_SUM_AT:#05x}")
    if SAVE_PAGES * SAVE_PAGE_BYTES != SAVE_SUMMED + 4:
        bad += 1
    if struct.unpack_from("<H", rom,
                          SAVE_COMPARE_AT - 0x08000000)[0] & 0xFF00 != 0xD100:
        print(f"      but {SAVE_COMPARE_AT:#010x} is no longer a `bne`")
        bad += 1
    print(f"      the nibble is at BLOCK + {SAVE_NIBBLE_AT:#05x}, not in the "
          f"profile -- the loader's own r8 is that block")
    n = NIBBLE_FORCED
    print(f"      with the compare nopped the loader ran and split the "
          f"{n['the byte read']:#04x} it found: music {n['music']}, effects "
          f"{n['effects']}")
    if (n["the byte read"] & 0x0F, n["the byte read"] >> 4) \
            != (n["music"], n["effects"]):
        print("      which is not the split section 38 read")
        bad += 1
    print(f"      and the save could not be seeded: "
          f"{len(SAVE_PLANTS_TRIED)} plants tried "
          f"({', '.join(SAVE_PLANTS_TRIED)}), every one left the read at "
          f"{n['the byte read']:#04x}")

    print(f"      and what puts the setting there (spec section 44): the "
          f"screen handler {SAVE_HANDLER:#010x} at {SAVE_AT:#010x}, "
          f"snapshotting {len(SAVE_BLOCK)} IWRAM words into profile + "
          + ", ".join(f"{k:#05x}" for k in sorted(SAVE_BLOCK)) + ":")
    for off, source in sorted(SAVE_BLOCK.items()):
        print(f"        +{off:#05x} <- "
              + (f"{source:#010x}" if source else
                 "a word the handler computed")
              + ("   (the live music setting)"
                 if source == MUSIC_SETTING_AT else ""))
        if source in SAVE_CLEARS:
            print(f"               and that source is then cleared")
    if SAVE_BLOCK[FADE_SAVED_AT] != MUSIC_SETTING_AT:
        print("        but the last word is no longer the music setting")
        bad += 1
    for forced, (saved, sequence) in SAVE_RUNS.items():
        print(f"        forcing {forced:22} -> the profile held {saved}, "
              f"and the setting walked {list(sequence)}")
        if sequence[0] != saved or sequence[-1] != saved:
            bad += 1
        steps = [s for s in sequence[1:-1]]
        if steps != sorted(steps, reverse=True):
            bad += 1
    if SAVE_RUNS["the live setting to 6"][0] == \
            SAVE_RUNS["nothing"][0]:
        print("        but forcing the live setting changed nothing")
        bad += 1
    got = struct.unpack_from("<I", rom,
                             SAVE_HANDLER_TABLE - 0x08000000)[0]
    print(f"        the saver has {SAVE_HANDLER_CALLERS} callers too: a "
          f"Thumb pointer at {SAVE_HANDLER_TABLE:#010x}, "
          f"{(FADE_HANDLER_TABLE - SAVE_HANDLER_TABLE) // 4} entries before "
          f"the fade's")
    if got != SAVE_HANDLER | 1 or SAVE_HANDLER_CALLERS:
        print("        but that table word is not the saver")
        bad += 1
    print(f"      the handler has {FADE_HANDLER_CALLERS} callers: it is a "
          f"Thumb pointer in the table at {FADE_HANDLER_TABLE:#010x}, and "
          f"of the {FADE_COUNTER_STORES} stores that can reach the counter "
          f"every one sets it to a sixteen or a zero")
    if FADE_HANDLER_CALLERS:
        bad += 1
    got = struct.unpack_from("<I", rom, FADE_HANDLER_TABLE - 0x08000000)[0]
    if got != FADE_HANDLER | 1:
        print(f"      but that table word is {got:#010x}, not the handler")
        bad += 1
    print(f"    the caller chooses between [engine + {0x1BAC:#06x}] and "
          f"[engine + {EFFECTS_VOLUME_FIELD:#06x}] at "
          f"{VOLUME_DISPATCH_AT:#010x}, by the channel index against "
          f"[player + {VOLUME_DISPATCH_ON:#06x}]:")
    for label, (peak, non_zero) in VOLUME_HELD_AT_ZERO.items():
        print(f"      held at zero: {label:26} peak {peak:3d}, "
              f"{non_zero:6d} non-zero bytes")
    if VOLUME_HELD_AT_ZERO["the effects volume"] \
            != VOLUME_HELD_AT_ZERO["nothing, the music alone"]:
        print("      but zeroing the effects volume no longer leaves the "
              "music alone")
        bad += 1
    if VOLUME_HELD_AT_ZERO["the music volume"][0] \
            != VOLUME_HELD_AT_ZERO["nothing, four effects"][0]:
        bad += 1
    got, of = VOLUME_IDENTICAL["frames"]
    print(f"      and byte for byte: {got} of {of} frames identical, "
          f"{VOLUME_IDENTICAL['differing bytes']} differing bytes of "
          f"{VOLUME_IDENTICAL['of']}")
    if got != of or VOLUME_IDENTICAL["differing bytes"]:
        bad += 1

    print("\n  the pattern break, against the data around it:")
    m = read_modules(rom)[8]
    quiet = True
    for p, blocks in enumerate(m["patterns"]):
        for ch, b in enumerate(blocks):
            third = expand(b["third"], m["rows"])
            for row, e in enumerate(third):
                if not e or e[0] != PATTERN_BREAK:
                    continue
                after = 0
                for c, other in enumerate(blocks):
                    notes = expand(other["notes"], m["rows"])
                    after += sum(1 for r in range(row + 1, m["rows"])
                                 if notes[r] is not None
                                 and notes[r][0] != REST_TAG)
                print(f"    module 8 pattern {p}: break at row {row}, "
                      f"{after} playing notes after it")
                quiet = quiet and after == 0
    print(f"    every break leaves the rest of its pattern empty: {quiet}")
    if not quiet:
        bad += 1

    print("\n  the row, against what the capture and the player showed:")
    row_ms = 1000 * row_samples(125, 6) / MIXER_RATE
    print(f"    tempo 125, speed 6: {row_samples(125, 6)} samples a row, "
          f"{row_ms:.2f} ms, against the capture's 119.96 ms")
    if abs(row_ms - 119.96) > 0.01:
        bad += 1
    print(f"    and the law against the player's own words, every module "
          f"(spec section 39):")
    for index, (channels, speed, tempo, rate, divisor, row) in \
            sorted(MODULE_TIMING.items()):
        got_divisor = (tempo * ROW_NUMERATOR) // ROW_DENOMINATOR
        got_row = row_samples(tempo, speed, rate)
        model, law = ROW_MODEL_WAS[index]
        print(f"      module {index}: {channels} channels, speed {speed}, "
              f"tempo {tempo} at {rate} Hz -> divisor {got_divisor}, row "
              f"{got_row}: {(got_divisor, got_row) == (divisor, row)}"
              f"   (this tool's own row {row_samples(tempo, speed)}, the "
              f"one-step model gave {model})")
        if (got_divisor, got_row) != (divisor, row):
            bad += 1
        if row_samples(tempo, speed) != law:
            bad += 1
        if MODULE_RATES[index] != rate:
            bad += 1
    got, of = ROW_LAW_READINGS
    print(f"      {got} of {of} modules, read off [player + 0x1C] and "
          f"[player + 0x24] with the module literal pointed at each")
    if got != of or of != len(MODULE_TIMING):
        bad += 1
    differed = [k for k, (model, law) in ROW_MODEL_WAS.items()
                if model != law]
    print(f"      the one-step model differed on {len(differed)} of "
          f"{len(ROW_MODEL_WAS)} modules: {differed}")
    if not differed:
        bad += 1

    print("\n  mode B's own coordinates (spec section 46):")
    periods = period_table(rom)
    print(f"    the period table at {PERIOD_TABLE_AT + 0x08000000:#010x}: "
          f"{PERIOD_ENTRIES} halfwords, {periods[0]} down to {periods[-1]}, "
          f"then {PERIOD_PADDING} zero")
    if (periods[0], periods[-1]) != PERIOD_RANGE:
        bad += 1
    if any(struct.unpack_from(f"<{PERIOD_PADDING}H", rom,
                              PERIOD_TABLE_AT + PERIOD_ENTRIES * 2)):
        print("    but the padding after it is not zero")
        bad += 1
    agree = of = 0
    for index, rate in sorted(LADDER_FROM_TABLES.items()):
        table = step_table(rom, index)
        for note, period in enumerate(periods):
            of += 1
            agree += table[note] == step_mode_b(periods, note, rate=rate)
    got, want = STEP_TABLES_FROM_PERIODS
    print(f"    the nine step tables against the clock over their own "
          f"periods: {agree} of {of}")
    if (agree, of) != (got, want):
        bad += 1
    if STEP_TABLE_AT + 0x08000000 + 9 * STEP_TABLE_STRIDE != STEP_TABLE_END:
        print("    but the nine tables no longer tile up to the divide")
        bad += 1

    lookup = step_table(rom, 0)
    want_steps = AUTHORED_STEPS[10512]
    mine = tuple(step_mode_b(periods, note, steps=lookup)
                 for note in AUTHORED_SCALE)
    print(f"    the authored scale {AUTHORED_SCALE[0]}..{AUTHORED_SCALE[12]} "
          f"by eights, then {AUTHORED_SCALE[13]} and "
          f"{AUTHORED_SCALE[14]}: steps {mine[:4]}.. {mine[-2:]}")
    if mine != want_steps:
        bad += 1
    got, of = AUTHORED_READINGS
    print(f"      the engine played every one of them: {got} of {of} notes "
          f"at the step its own table holds, and "
          f"{AUTHORED_SCALE[14]} read the padding for a step of 0")
    if got != of or of != len(AUTHORED_SCALE) or mine[-1] != 0:
        bad += 1
    if [author_note(r) for r in AUTHORED_SCALE[:13]] != \
            [(r >> 1, False) for r in AUTHORED_SCALE[:13]]:
        bad += 1
    print(f"      an octave of it measures "
          f"{AUTHORED_OCTAVE_CENTS[10512]:.2f} cents at 10,512 Hz and "
          f"{AUTHORED_OCTAVE_CENTS[21024]:.2f} at 21,024, its semitones "
          f"{AUTHORED_INTERVAL_CENTS[0]} to {AUTHORED_INTERVAL_CENTS[1]}")
    octave = 1200 * math.log2(want_steps[12] / want_steps[0])
    if abs(octave - AUTHORED_OCTAVE_CENTS[10512]) > 0.01:
        bad += 1

    got, of = FORGED_MOVED
    print(f"    repointing [engine + {STEP_TABLE_FIELD:#04x}] at the "
          f"ladder's {LADDER_FROM_TABLES[FORGED_STEP_TABLE]} Hz table moved "
          f"{got} of {of} authored states onto it, while the cartridge's "
          f"own note on channel 1 stayed at {FORGED_KEPT} where that table "
          f"says {FORGED_WOULD_HAVE_SAID}")
    if got != of or FORGED_KEPT == FORGED_WOULD_HAVE_SAID:
        bad += 1
    print(f"    and mode A on the same bytes: "
          f"{MODE_A_ON_B_DATA['underflowed']} of "
          f"{MODE_A_ON_B_DATA['indexes']} indexes underflowed and the step "
          f"was {sorted(MODE_A_ON_B_DATA['steps'])} on every one -- silence, "
          f"not a transposition")
    if MODE_A_ON_B_DATA["steps"] != {0} \
            or MODE_A_ON_B_DATA["underflowed"] != MODE_A_ON_B_DATA["indexes"]:
        bad += 1

    got, of = MODE_B_FINE_RUNG
    print(f"    the instrument's fine is a whole rung in mode B: a fine of "
          f"8 moved {got} of {of} notes exactly one semitone, where mode A "
          f"takes it as fine >> 1, a sixteenth of a rung")
    if got != of:
        bad += 1
    got, of = MODE_B_SEMI_UNMOVED
    low, high = sorted(MODE_A_SEMI_MOVED)
    print(f"    and its transpose is mode A's alone: 4 -> 36 moved "
          f"{of - got} of {of} notes in mode B, where in mode A the same "
          f"change moved the index "
          f"{MODE_A_SEMI_MOVED[low][0]} -> {MODE_A_SEMI_MOVED[high][0]} and "
          f"the step {MODE_A_SEMI_MOVED[low][1]} -> "
          f"{MODE_A_SEMI_MOVED[high][1]}")
    if got != of:
        bad += 1
    moved = MODE_A_SEMI_MOVED[low][0] - MODE_A_SEMI_MOVED[high][0]
    if moved != PITCH_PER_SEMITONE * (high - low):
        print(f"    but {moved} is not {high - low} semitones of mode A's "
              f"index")
        bad += 1

    rates = pitch_table(rom)
    errs = []
    for rung in range(RUNGS_AUTHORABLE):
        octave, rem = divmod(PITCH_INDEX_BASE - RUNG_FROM_INDEX + 8 * rung,
                             PITCH_ENTRIES)
        if not 0 <= octave <= PITCH_OCTAVE_SHIFT:
            continue
        a = (rates[rem] << 2) >> (PITCH_OCTAVE_SHIFT - octave)
        b = AMIGA_CLOCK // (2 * periods[rung])
        errs.append(abs(1200 * math.log2(a / b)))
    mean, worst = sum(errs) / len(errs), max(errs)
    print(f"    rung = ({RUNG_FROM_INDEX} - index) / 8 over all "
          f"{len(errs)} rungs, in hertz before the mixer divide: "
          f"{mean:.2f} cents on average, {worst:.2f} at worst -- one ladder "
          f"rounded twice, not a relabelling")
    if (round(mean, 2), round(worst, 2)) != RUNG_MAP_CENTS:
        bad += 1
    c = RUNG_MAP_COINCIDENCE
    print(f"      the one place they coincide exactly: index {c['index']} "
          f"and rung {c['rung']} both give {c[10512]} at 10,512 Hz and "
          f"{c[21024]} at 21,024")
    if rung_for_index(c["index"]) != c["rung"]:
        bad += 1
    for rate in (10512, 21024):
        if step_from_index(rates, c["index"], rate=rate) != c[rate] \
                or step_table(rom, 0 if rate == 10512 else 4)[c["rung"]] \
                != c[rate]:
            bad += 1

    print("\n  the mixer, unpacked, and the second one (spec section 47):")
    print(f"    the veneer at {MIXER_UNPACK:#010x} is "
          f"svc #{MIXER_BIOS_CALL:#04x} then bx lr: "
          f"{rom[MIXER_UNPACK - 0x08000000:MIXER_UNPACK - 0x08000000 + 4].hex()}")
    if struct.unpack_from("<2H", rom, MIXER_UNPACK - 0x08000000) != \
            (0xDF00 | MIXER_BIOS_CALL, 0x4770):
        bad += 1
    for mode, stream in sorted(MIXER_STREAMS.items()):
        code = mixer_code(rom, mode)
        print(f"    [config + 0x18] == {mode}: {stream + 0x08000000:#010x} "
              f"-> {len(code)} bytes, and the allocator takes "
              f"{MIXER_SIZES[mode]:#x}")
        if len(code) != MIXER_STREAM_BYTES[mode] \
                or len(code) != MIXER_SIZES[mode]:
            bad += 1
    plain = rom[MIXER_PLAIN_COPY:MIXER_PLAIN_COPY + MIXER_SIZES[0]]
    live = mixer_code(rom, 0)
    differ = [i for i in range(0, len(live), 4)
              if live[i:i + 4] != plain[i:i + 4]]
    print(f"    and the plain copy at "
          f"{MIXER_PLAIN_COPY + 0x08000000:#010x} differs in "
          f"{len(differ)} word(s) of {len(live) // 4}, at "
          f"{[f'{d:#04x}' for d in differ]}: "
          f"{MIXER_PLAIN_WORDS[0]:#010x} against "
          f"{MIXER_PLAIN_WORDS[1]:#010x}")
    if differ != [MIXER_PLAIN_DIFFERS_AT] \
            or struct.unpack_from("<I", live, MIXER_PLAIN_DIFFERS_AT)[0] \
            != MIXER_PLAIN_WORDS[0] \
            or struct.unpack_from("<I", plain, MIXER_PLAIN_DIFFERS_AT)[0] \
            != MIXER_PLAIN_WORDS[1]:
        bad += 1
    at, want = MIXER_PLAIN_POOL
    if struct.unpack_from("<I", rom, at - 0x08000000)[0] != want:
        bad += 1
    print(f"      the literal it would load is {want:#010x} at "
          f"{at:#010x}, which is why the stream makes it an immediate")
    ran, refused = MIXER_MODE1_RAN, MIXER_MODE1_REFUSED
    print(f"    mode 1 run: {ran['samples']} samples a frame need "
          f"{ran['needed']} of {ran['of']:#x}, the halves move to "
          f"{ran['halves'][0]:#010x}/{ran['halves'][1]:#010x} and the bump "
          f"ends at {ran['bump ends']:#010x}; at rate index "
          f"{refused['rate index']} it needs {refused['needed']} and the "
          f"initialiser returns {refused['returned']}")
    if ran["needed"] != ran["of"] or refused["needed"] <= refused["of"] \
            or ran["installed"] != MIXER_STREAM_BYTES[1]:
        bad += 1
    if ran["needed"] != 2 * ran["samples"] + MIXER_SIZES[1] \
            or refused["needed"] != 2 * refused["samples"] + MIXER_SIZES[1]:
        bad += 1
    for module, differing in sorted(MIXER_STREAM_DIFFER.items()):
        print(f"    module {module}, {MIXER_STREAM_CHANNELS[module]} "
              f"channel(s): {differing} of {MIXER_STREAM_BYTES_READ} bytes "
              f"of stream differ between the two mixers, "
              f"{MIXER_STREAM_BY_ONE[module]} of them by one")
        if MIXER_STREAM_BY_ONE[module] > differing:
            bad += 1
    if MIXER_STREAM_DIFFER[3] <= 10 * MIXER_STREAM_DIFFER[8]:
        print("    but two channels no longer differ far more than one")
        bad += 1
    frames, differing = MIXER_STATE_FRAMES
    print(f"      the channel's own state is identical in both modes on "
          f"{frames} of {frames} frame boundaries ({differing} differ), so "
          f"the residual is made inside the mix")
    if differing:
        bad += 1
    print(f"      it is the packed pair: the high sample's byte is "
          f"((H << 16) + L) >> 24 where the per-channel mixer writes "
          f"H >> 8, so a negative L borrows one")
    swept = wrong = 0
    for low in range(-4096, 4097, 3):
        for high in range(-4096, 4097, 37):
            swept += 1
            theirs = per_channel_byte(high)
            mine = packed_pair_bytes(low, high)[1]
            want = (theirs - 1) & 0xFF if pair_borrows(low, high) else theirs
            if mine != want:
                wrong += 1
    print(f"        the law over {swept:,} pairs here: {wrong} exceptions "
          f"(and {MIXER_PAIR_SWEEP[1]} disagreements in "
          f"{MIXER_PAIR_SWEEP[0]:,} swept, every one by "
          f"{MIXER_PAIR_GAP:+d})")
    if wrong:
        bad += 1
    for low in range(-4096, 4097, 101):
        for high in range(-4096, 4097, 101):
            if packed_pair_bytes(low, high)[0] != per_channel_byte(low):
                bad += 1
                break
    for module, classes in sorted(MIXER_RESIDUAL_CLASSES.items()):
        print(f"      module {module}, by signature: "
              + ", ".join(f"{v} {k}" for k, v in classes.items()))
        if sum(classes.values()) != MIXER_STREAM_DIFFER[module]:
            bad += 1
        if classes["unclaimed"] > 0.05 * MIXER_STREAM_DIFFER[module]:
            print("        but the unclaimed share has grown past a "
                  "twentieth")
            bad += 1
    if MIXER_RESIDUAL_CLASSES[8]["the borrow"] \
            < 0.5 * MIXER_STREAM_DIFFER[8] \
            or MIXER_RESIDUAL_CLASSES[3]["the second truncation"] \
            < 0.5 * MIXER_STREAM_DIFFER[3]:
        print("        and the dominant cause of each is no longer what it "
              "was")
        bad += 1
    print(f"      the two hypotheses that failed first: the shortened count "
          f"({MIXER_RESIDUAL_NOT_THE_COUNT} differences in frames that ran "
          f"the full count) and a parity test "
          f"({MIXER_RESIDUAL_PARITY[0]} even against "
          f"{MIXER_RESIDUAL_PARITY[1]} odd, because the borrow lands on "
          f"bytes {MIXER_PAIR_BYTES[0]} and {MIXER_PAIR_BYTES[1]} of four, "
          f"one of each)")
    if sum(MIXER_PAIR_BYTES) % 2 == 0:
        bad += 1

    print("\n  and what the rest of them needed (spec section 49):")
    one, split = MIXER_ONE_PASS, MIXER_SPLIT
    print(f"    separated by how the frame was mixed: {one['frames']} frames "
          f"in one pass differ on {one['differ']} bytes, "
          f"{one['at 1 mod 4']} at an index of 1 mod 4, gaps "
          f"{one['gaps']}; {split['frames']} split frames differ on "
          f"{split['differ']}, {split['at 1 mod 4']} of them at 1 mod 4")
    if one["at 1 mod 4"] or one["gaps"] != (MIXER_PAIR_GAP,) \
            or not split["at 1 mod 4"]:
        bad += 1
    forced, unforced = MIXER_FORCED, MIXER_UNFORCED
    print(f"    forced, by holding the tick counters at "
          f"[player + {MIXER_TICK_FIELDS[0]:#04x}] and "
          f"+{MIXER_TICK_FIELDS[1]:#04x} large: "
          f"{forced['single-pass frames']} of {forced['of']} frames in one "
          f"pass, {forced['differ']} differing bytes against "
          f"{unforced['differ']}, and {forced['at 1 mod 4']} at 1 mod 4 "
          f"against {unforced['at 1 mod 4']}")
    if forced["at 1 mod 4"] or forced["gaps"] != (MIXER_PAIR_GAP,) \
            or forced["on 2"] + forced["on 3"] != forced["differ"] \
            or unforced["at 1 mod 4"] <= 0:
        bad += 1
    if forced["differ"] != MIXER_RESIDUAL_CLASSES[8]["the borrow"]:
        print("    but the forced run no longer leaves exactly the borrow's "
              "own count")
        bad += 1
    frames, differ = MIXER_WRAP_FRAMES
    print(f"    not the wrap: {frames} frames wrapped and differed on "
          f"{differ} bytes; not splitting as such: "
          f"{MIXER_SPLIT_WITHOUT_A_TICK[0]} frames split without a tick and "
          f"gave {MIXER_SPLIT_WITHOUT_A_TICK[1]} anomalies")
    if differ or MIXER_SPLIT_WITHOUT_A_TICK[1]:
        bad += 1
    print(f"    and the carry a compare leaves in each pass's first fraction "
          f"add ({MIXER_SPURIOUS_CARRY[0]:#010x}, "
          f"{MIXER_SPURIOUS_CARRY[1]:#010x}) is one unit of "
          f"2^-{MIXER_CARRY_UNITS} where the step's own bits start "
          f"{MIXER_CARRY_HEADROOM} higher: "
          f"{1 << MIXER_CARRY_HEADROOM:,} of them would move a sample index")
    if MIXER_CARRY_HEADROOM >= MIXER_CARRY_UNITS:
        bad += 1

    print("\n  the tick split, named (spec section 50):")
    code = mixer_code(rom, 1)
    base = STEP_TABLE_AT          # unused here; the routine runs at 0x03005B10
    base = 0x03005B10
    for at, what in sorted(MIXER_SAMPLE_LOADS.items()):
        got = struct.unpack_from("<I", code, at - base)[0]
        kind = next((k for k, v in MIXER_LOAD_WORDS.items() if v == got),
                    "something else")
        print(f"    {at:#010x}  {got:08x}  {kind:<13} -- {what}")
        want = "post-indexed" if at == MIXER_TAIL_LOAD else "plain"
        if kind != want:
            bad += 1
    print(f"    so the tail gains a byte a sample, and its first sample is "
          f"still right because the load is post-indexed")
    for hold, row in sorted(MIXER_DISSECTION.items()):
        passes = row["passes"]
        print(f"    both tick counters at {hold}: passes {passes}, "
              f"partial blocks {tuple(c % MIXER_BLOCK_SAMPLES for c in passes)}"
              f", tails {tuple(c % MIXER_TAIL_SAMPLES for c in passes)} -> "
              f"{row['differ']} differing bytes, only the borrow: "
              f"{row['only the borrow']}")
        if sum(passes) != 176:
            bad += 1
        has_tail = any(c % MIXER_TAIL_SAMPLES for c in passes)
        if has_tail == row["only the borrow"]:
            print("      but a tail no longer decides whether anything but "
                  "the borrow appears")
            bad += 1
    if MIXER_DISSECTION[44]["differ"] >= MIXER_DISSECTION[43]["differ"]:
        bad += 1
    print(f"    and the 43-sample passes' {MIXER_TAIL_ACCOUNT['the second or third byte of a tail'] + MIXER_TAIL_ACCOUNT['the first byte of a tail'] + MIXER_TAIL_ACCOUNT['the borrow, outside a tail'] + MIXER_TAIL_ACCOUNT['anything else']} "
          f"bytes, placed: "
          + ", ".join(f"{v} {k}" for k, v in MIXER_TAIL_ACCOUNT.items()))
    if sum(MIXER_TAIL_ACCOUNT.values()) != MIXER_DISSECTION[43]["differ"] \
            or MIXER_TAIL_ACCOUNT["anything else"]:
        bad += 1
    got, of = MIXER_PASSES_RECONSTRUCTED
    print(f"    the passes computed from [player + "
          + ", +".join(f"{off:#04x}" for off in MIXER_PASS_FIELDS)
          + f"] against the seam the engine records: {got} of {of} frames")
    if got < of - 1:
        bad += 1

    print("\n  and placed against the passes the engine took "
          "(spec section 51):")
    print(f"    the earlier account was placed against five passes of 43, "
          f"which never happen: {MIXER_TAIL_ACCOUNT_WAS_WRONG}, because a "
          f"counter at zero refills from [player + "
          f"{MIXER_PASS_FIELDS[1]:#04x}] and +{MIXER_PASS_FIELDS[3]:#04x}")
    for hold, shape in sorted(MIXER_PASS_SHAPES.items(),
                              key=lambda kv: (kv[0] is not None, kv[0])):
        placed = MIXER_PLACED[hold]
        total = sum(placed.values())
        print(f"    counters {'held at %d' % hold if hold else 'as shipped'}"
              f", passes {shape}: {total} differing bytes -- "
              + ", ".join(f"{v} {k}" for k, v in placed.items()))
        if placed["anything else"] or placed["tail 1st"] \
                or placed["prologue"]:
            bad += 1
        if hold and isinstance(shape, tuple):
            if sum(shape) != 176:
                bad += 1
            if any(c % MIXER_TAIL_SAMPLES for c in shape) != bool(
                    placed["tail 2nd or 3rd"]):
                print("      but a tail no longer decides the tail bytes")
                bad += 1
    if MIXER_PLACED[None]["the borrow"] + MIXER_PLACED[None]["tail 2nd or 3rd"] \
            != MIXER_STREAM_DIFFER[8]:
        print("    and the unforced run's bytes no longer add up to its 303")
        bad += 1
    at, was, now = MIXER_CARRY_PATCH
    print(f"    the carry of section 49, tested: {at:#010x} patched from "
          f"{was:08x} to {now:08x} live, and it changed "
          f"{MIXER_CARRY_PATCH_CHANGED} bytes")
    if MIXER_CARRY_PATCH_CHANGED:
        bad += 1
    if (was ^ now) & 0xF0FFFFFF != (was ^ now):
        bad += 1                      # the two differ in the opcode nibble
    frames, of = MIXER_PLACED_FRAMES
    print(f"      over {frames} of {of} frames, the rest being those whose "
          f"passes do not reconstruct and which are left out")
    if frames >= of:
        bad += 1

    print(f"\n  the block at [engine + {BLOCK_FIELD:#04x}] "
          f"(spec section 52):")
    at, branch = BLOCK_GUARD_BRANCH
    print(f"    {BLOCK_BYTES} bytes, guarded by cmp at {BLOCK_GUARD:#010x} "
          f"and the beq {branch:#06x} at {at:#010x}, stored by "
          f"{BLOCK_STORE:#010x}")
    if struct.unpack_from("<H", rom, BLOCK_GUARD - 0x08000000)[0] != 0x2D00 \
            or struct.unpack_from("<H", rom, at - 0x08000000)[0] != branch:
        bad += 1
    driver, caller = BLOCK_DRIVER
    print(f"    {driver:#010x} has one caller, {caller:#010x}, which passes "
          f"r8; and r8 is written {BLOCK_WRITERS_OF_R8} time before it, by "
          f"the zeroing at {BLOCK_ARGUMENT_ZEROED[1]:#010x} -- a constant, "
          f"not a configuration")
    if BLOCK_WRITERS_OF_R8 != 1:
        bad += 1
    print(f"    the field has {BLOCK_ENGINE_ACCESSES} access through the "
          f"engine's pointer and no load; {BLOCK_FALSE_READER:#010x} is the "
          f"player's +{BLOCK_FIELD:#04x}, the tempo, times "
          f"{BLOCK_TEMPO_MULTIPLIER} for the row divisor")
    if BLOCK_TEMPO_MULTIPLIER != ROW_NUMERATOR:
        print("      but that is no longer the row law's own numerator")
        bad += 1
    print(f"    of {BLOCK_STREAMS_IN_ROM} LZ77 streams in the cartridge "
          f"({BLOCK_STREAM_SIZES} distinct sizes), "
          f"{BLOCK_STREAMS_OF_ITS_SIZE} unpack to {BLOCK_BYTES} bytes and "
          f"only " + ", ".join(f"{a:#010x}" for a in BLOCK_ARM_STREAMS)
          + " unpack to ARM")
    if BLOCK_STREAMS_OF_ITS_SIZE \
            or tuple(MIXER_STREAMS[m] + 0x08000000
                     for m in sorted(MIXER_STREAMS)) != BLOCK_ARM_STREAMS:
        bad += 1
    f = BLOCK_FORCED
    print(f"    nopped, it is allocated at {f['[engine + 0x3c]']:#010x}, the "
          f"ring moves to {f['halves'][0]:#010x}/{f['halves'][1]:#010x}, the "
          f"counter goes {f['counter was']} -> {f['counter became']}, and "
          f"after 420 frames "
          f"{f['non-zero bytes after 420 frames']} of its {BLOCK_BYTES} "
          f"bytes are non-zero")
    if f["non-zero bytes after 420 frames"] \
            or f["counter became"] - f["counter was"] != BLOCK_BYTES \
            or f["halves"][0] - f["[engine + 0x3c]"] != BLOCK_BYTES:
        bad += 1
    if BLOCK_FORCED_PEAK[0] != BLOCK_FORCED_PEAK[1]:
        print("      but the music no longer peaks where it did")
        bad += 1
    *parts, room = BLOCK_FITS
    print(f"      it fits: {' + '.join(str(p) for p in parts)} = "
          f"{sum(parts)} of {room:#x}, and the capture only shifts by "
          f"{f['capture shifted by']} samples")
    if sum(parts) > room:
        bad += 1

    excluded, of = MIX_EXCLUDED
    print(f"\n  the {excluded} frames section 51 left out "
          f"(spec section 53):")
    print(f"    frames {MIX_EXCLUDED_FIRST} to {MIX_EXCLUDED_LAST} of {of}, "
          f"contiguous, before the module starts at frame "
          f"{MIX_MODULE_STARTS_AT}")
    if MIX_EXCLUDED_LAST - MIX_EXCLUDED_FIRST + 1 != excluded \
            or MIX_MODULE_STARTS_AT != MIX_EXCLUDED_LAST + 1:
        bad += 1
    print(f"    the mix's gate at [engine + {MIX_GATE_FIELD:#06x}], read at "
          f"{MIX_GATE_AT:#010x}, is clear on "
          f"{MIX_GATE_CLEAR_AMONG_EXCLUDED} of the {excluded} and set on "
          f"{MIX_GATE_SET_AMONG_KEPT} of the {of - excluded} kept")
    if MIX_GATE_SET_AMONG_KEPT != of - excluded \
            or MIX_GATE_CLEAR_AMONG_EXCLUDED != excluded - 1:
        bad += 1
    print(f"    with the gate clear, the clamps at "
          + " and ".join(f"{a:#010x}" for a in MIX_CLAMPS_INSIDE_THE_GATE)
          + " are skipped while the decrements at "
          + " and ".join(f"{a:#010x}" for a in MIX_DECREMENTS_OUTSIDE_IT)
          + f" are not, so both counters fall by exactly "
          f"{MIX_COUNTER_FALL} a frame")
    if MIX_COUNTER_FALL != 176 or MIX_NEGATIVE_FRAMES != excluded:
        bad += 1
    for at in MIX_CLAMPS_INSIDE_THE_GATE:
        if at < MIX_GATE_AT:
            bad += 1
    print(f"      and the refills at "
          + " and ".join(f"{a:#010x}" for a in MIX_REFILL_TESTS)
          + " fire only on an exact zero, which a subtraction steps over "
            "once and never meets again")
    w = MIX_SILENT_WINDOW
    print(f"    what the ring plays meanwhile, frame by frame (spec section "
          f"55): over {w['frames']} frames whose ring is all zeros the "
          f"capture's mean is {w['mean']} and its peak {w['peak']} -- "
          f"{w['non-zero']} non-zero samples, {w['distinct values']} "
          f"distinct value, against the music's {w['music mean after']}")
    if w["mean"] or w["peak"] or w["non-zero"] \
            or w["distinct values"] != 1 or not w["music mean after"]:
        bad += 1
    was = MIX_SILENT_WAS
    print(f"      what this once said -- mean {was['mean']}, peak "
          f"{was['peak']}, {was['non-zero']} of {was['samples']} non-zero, "
          f"{was['distinct values']} distinct values -- was a slicing "
          f"mistake: {MIX_SILENT_MISTAKE}")
    if abs(was["mean"] * 2 - w["music mean after"]) > 5:
        print("        and its mean is no longer half the music's, which "
              "was the tell")
        bad += 1
    print(f"      the four legacy channels are off throughout: "
          + ", ".join(f"{at:#010x} = {v:#06x}"
                      for at, v in sorted(MIX_LEGACY_OFF.items()))
          + f", and {MIX_LEGACY_CHANNELS_ZERO} channels' own registers read "
            f"zero")
    if MIX_LEGACY_OFF[0x04000080] or MIX_LEGACY_OFF[0x04000084] != 0x80 \
            or MIX_LEGACY_CHANNELS_ZERO != 4:
        bad += 1
    print(f"      and the ring first holds bytes on frame "
          f"{MIX_FIRST_BYTES_FRAME} where the capture first sounds on "
          f"{MIX_FIRST_SOUND_FRAME}: {MIX_LATENCY_FRAMES} frame of latency")
    if MIX_FIRST_SOUND_FRAME - MIX_FIRST_BYTES_FRAME != MIX_LATENCY_FRAMES \
            or MIX_FIRST_BYTES_FRAME != MIX_EXCLUDED_LAST:
        bad += 1
    return bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rom", required=True)
    ap.add_argument("--module", type=int, default=None)
    ap.add_argument("--output", default=None)
    ap.add_argument("--seconds", type=float, default=None)
    ap.add_argument("--compare", default=None,
                    help="a 16-bit WAV captured from an emulator")
    ap.add_argument("--no-effects", action="store_true",
                    help="ignore stream 3, to hear what it contributes")
    ap.add_argument("--amplify", type=float, default=1.0,
                    help="multiply the output, for listening only: the "
                         "default of 1 is the engine's own level, its "
                         "buffer's full scale mapped to the WAV's")
    ap.add_argument("--rate", type=int, default=None,
                    help="the mixing rate; the default is the one the "
                         "engine uses for this module")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)

    rom = Path(args.rom).read_bytes()
    if args.check:
        bad = check(rom)
        print("\n  " + ("all checks pass" if not bad
                        else f"{bad} check(s) failed"))
        return 1 if bad else 0

    if args.module is None:
        print("give --module, or --check")
        return 2
    modules = read_modules(rom)
    if not 0 <= args.module < len(modules):
        print(f"there are {len(modules)} modules, numbered from 0")
        return 2
    m = modules[args.module]
    table = instruments(rom)
    print(f"module {m['index']} at {m['at']:#08x}: {m['channels']} channels, "
          f"{m['rows']} rows, tempo {m['tempo']}, speed {m['speed']}, "
          f"{len(m['order'])} orders")
    # the engine picks the mixing rate per module, and rendering a module
    # at its own is what made module 7 reach the engine's peak exactly
    # (spec section 41); --rate overrides it
    rate = args.rate or MODULE_RATES.get(m["index"], MIXER_RATE)
    data, tally = render(rom, m, table, args.seconds,
                        effects=not args.no_effects, rate=rate)
    print(f"  {len(data):,} samples = {len(data) / rate:.2f} s at "
          f"{rate} Hz{' (cut short)' if tally['stopped_early'] else ''}"
          + ("" if rate == MIXER_RATE else ", the rate the engine runs "
             "this module at"))
    print(f"  {tally['rows']} rows, {tally['triggered']} notes triggered, "
          f"{tally['rests']} rests")
    if tally["effects"]:
        print("  effects taken: " + ", ".join(
            f"{EFFECT_NAMES.get(t, '?')} x{n}"
            for t, n in sorted(tally["effects"].items())))
        if tally["jumped"] or tally["broke"]:
            print(f"    {tally['jumped']} position jumps, "
                  f"{tally['broke']} pattern breaks")
    if tally["looped_out"]:
        print(f"  the sequence was still going at {tally['rows']} rows and "
              f"was cut there: a jump sends it round for ever")
    for key, label in (("no_step", "no measured step"),
                       ("no_sample", "no sample"),
                       ("no_pattern", "no such pattern")):
        if tally[key]:
            print(f"  {len(tally[key])} skipped for {label}: "
                  f"{sorted(set(tally[key]))[:8]}")
    peak = max((abs(x) for x in data), default=0)
    print(f"  peak {peak} = {peak // BUFFER_TO_16} of the mixer's 127, "
          f"mean |x| {sum(abs(x) for x in data) / max(1, len(data)):.1f}")
    if args.amplify != 1.0:
        data = [max(-32768, min(32767, int(x * args.amplify))) for x in data]
        print(f"  amplified by {args.amplify:g} for listening, which is not "
              f"the engine's level")

    if args.output:
        write_wav(Path(args.output), data, rate)
        print(f"  wrote {Path(args.output)} at {rate} Hz")

    if args.compare:
        heard, rate = read_capture(Path(args.compare))
        win_ms = 10.0
        mine = envelope(data, int(MIXER_RATE * win_ms / 1000))
        theirs = envelope(heard, int(rate * win_ms / 1000))
        print(f"\n  against {Path(args.compare).name} at {rate} Hz: "
              f"{len(mine)} and {len(theirs)} windows of {win_ms:.0f} ms")
        pattern, hay, which = ((theirs, mine, "the capture inside the render")
                               if len(theirs) <= len(mine)
                               else (mine, theirs,
                                     "the render inside the capture"))
        r, lag = best_alignment(pattern, hay)
        if r is None:
            print("    one of the envelopes is flat, so nothing was compared")
        else:
            print(f"    best envelope correlation {r:+.3f}, {which}, at a "
                  f"lag of {lag * win_ms / 1000:.2f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
