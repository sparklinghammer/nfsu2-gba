# NFSU2 audio

ROM `cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded`,
8,388,608 bytes, game code `BNFE`, maker `69` (Electronic Arts). Offsets are
file offsets; add `0x08000000` for cartridge addresses.

Everything here is read with
`scripts/identify_audio.py`, whose `--check`
re-proves every share below and exits non-zero if one has moved.

## 1. The driver names itself

ROM `0x7574AC`, in plain ASCII:

    GBAModPlay (C) Logik State 2003 www.LogikState.com

So the sound driver is **GBAModPlay**, by Logik State -- not Nintendo's m4a /
MP2K. The kit holds two MP2K extractors, for InitialD and for Spyro, and
**neither applies**.

That is checked, not inferred from the string alone:

| test | result |
|---|---|
| runs of MP2K song-table records, `{u32 header; u16 ms; u16 me}` with a plausible song header behind the pointer | **none** at a minimum run of eight, anywhere in 8 MiB |
| library version tags in the ROM | `EEPROM_V124` only -- the save library |
| the strings `Sappy`, `MPlay`, `m4a` | absent |

The credits name **Pocketeers** as the external development team (ROM
`0x755BA9`), and the string **Allister Brimble** (`0x755A60`) sits next to
the heading `Audio Team` (`0x755A74`) -- adjacent, though the list puts some
names before their heading and some after, so even the attribution is an
inference. All of which fits a Logik State engine; but a credits line is not
evidence, and the two tests above are.

## 2. The same engine is in Driv3r, by the data

`projets/Driver` holds a `GBAMOD30` module editor for Driv3r. The kinship is
established from the cartridges, not from a name: both carry the `GBAMOD30`
magic, and both carry `Logik State`. NFSU2 carries the whole banner.

So the GBAMOD30 header offsets the kit already knows apply here. **Checked,
not transplanted**: every field of every module must land inside the range
the format allows, and all nine do.

## 3. The mixer

ROM `0x130000`-`0x136000`, found by the hardware it cannot avoid naming. Of
the sound registers' word-aligned literals in the whole cartridge,
**thirteen** are in that 24 KiB and twenty are scattered over the other
8,364 KiB.

The initialiser, Thumb at `0x08135D86`:

```
    08135D86  ldr  r5, =0x040000c6      DMA 1 control
    08135D8A  strh 0, [r5]              stop it
    08135D8C  ldr  r0, =0x04000084      SOUNDCNT_X
    08135D8E  strh 0, [r0]              master off
    08135D90  ldr  r1, =0x04000082      SOUNDCNT_H
    08135D96  strh 0x0b0e, [r1]
    08135D98  ldr  r0, =0x040000bc      DMA 1 source
    08135D9A  str  r3, [r0]             the mixing buffer
    08135D9C  adds r1, #0x3e            = 0x040000C0, DMA 1 destination
    08135D9E  subs r0, #0x1c            = 0x040000A0, FIFO A
    08135DA0  str  r0, [r1]
    08135DA2  ldr  r4, =0x04000102      timer 0 control
    08135DA4  strh 0, [r4]              stop it
    08135DAE  ldr  r0, =0x087574f2      the per-frame table
    08135DB8  ldr  r0, =0x087574e0      the reload table
    08135DBE  ldr  r0, =0x04000100      timer 0 reload
    08135DC0  strh r1, [r0]
```

`SOUNDCNT_H = 0x0B0E` decodes as: PSG at full volume, **Direct Sound A** at
full volume, to **both speakers**, driven by **timer 0**, FIFO reset. So the
output path is DMA 1 -> FIFO A, clocked by timer 0.

**What the running machine says.** Read out of the hardware during the
attract race, DMA 1's source is IWRAM **`0x03005C60`** and its destination
is FIFO A, timer 0's reload is `0xF9C4` -- **10,512 Hz**, the foot of the
rate ladder -- and `SOUNDCNT_H` is **`0x330E`**, not the `0x0B0E` the
initialiser writes. Something enables Direct Sound B's two speakers after
initialisation. That buffer is where section 12 measures a volume.

> **Nothing does, and section 26 settles it.** `0x08135D7C` takes a mode in
> `r2`: mode 1 is the `0x0B0E` path read above, which the game never takes,
> and mode 2 writes `0xBB0E` and points both DMAs at one buffer. Bits 11 and
> 15 are the FIFO resets and do not persist, so `0xBB0E` reads back as
> exactly `0x330E`. The buffer address above is also one of **three** the
> mixer cycles, 176 bytes apart.

## 4. The rate ladder, and a law inside it

Timer 0's reload comes from a table at `0x7574E0`, and a second table at
`0x7574F2` is indexed the same way:

| i | reload | Hz | samples a frame | one frame would need |
|---|---|---|---|---|
| 0 | 63940 | 10512.0 | 176 | 175.9 |
| 1 | 64278 | 13336.4 | 224 | 223.2 |
| 2 | 64439 | 15293.7 | 256 | 255.9 |
| 3 | 64604 | 18001.3 | 304 | 301.2 |
| 4 | 64738 | 21024.1 | 352 | 351.8 |
| 5 | 64908 | 26715.3 | 446 | 447.0 |
| 6 | 65003 | 31477.0 | 526 | 526.7 |
| 7 | 65073 | 36235.9 | 606 | 606.3 |
| 8 | 65073 | 36235.9 | 606 | 606.3 |

> The second table is the first's rate times one video frame, **nine of
> nine**, within one per cent.

Two tables that have to agree, and do, is the strongest thing a static read
can offer: neither was fitted to the other.

## 5. Nine modules

| at | channels | orders | rows | tempo | speed |
|---|---|---|---|---|---|
| `0x03A2C8` | 2 | 8 | 64 | 125 | 6 |
| `0x03B524` | 2 | 5 | 64 | 107 | 6 |
| `0x03BE94` | 1 | 10 | 64 | 160 | 6 |
| `0x03C614` | 2 | 12 | 64 | 125 | 6 |
| `0x03D79C` | 2 | 13 | 64 | 125 | 6 |
| `0x03EAF0` | 2 | 12 | 64 | 125 | 6 |
| `0x0401BC` | 2 | 7 | 64 | 100 | 6 |
| `0x040D18` | **8** | 12 | 64 | 117 | 3 |
| `0x042AE4` | 1 | 5 | 64 | 120 | 6 |

The order list sits at `+0x14C`, terminated by `0xFF`, and its length equals
the header's order count on **nine of nine**.

A tenth match of the magic, at `0x1365A8`, is **not** a module: it is inside
the player and every field behind it is nonsense. It is the constant the
player compares against. Driv3r shows the same arrangement -- ten modules and
one such match -- which is a small corroboration that this reading of the
false positive is right.

## 6. Where the samples are, and are not

**Not in the modules.** Module 0 measured in 512-byte windows along its whole
4,700 bytes gives entropy 3.2 to 3.5 with 38 to 53 per cent zero crossings:
sequence data throughout. Eight-bit audio would sit near entropy 7.

**In a shared bank.** Measured the same way in 4 KiB windows, eight-bit audio
begins at ROM `0x045AE4` -- just past the last module -- and 37 windows of it
run from there past `0x090000`. Driv3r's bank likewise follows its modules.

> **Section 8 supersedes that bound.** The bank really starts at
> `0x0431FC`, about 10 KiB earlier. The entropy measure was not wrong, it was
> coarse: the first samples are quiet enough to fall under its threshold. A
> measure gives a bound; the player's own table gives the number.

## 7. More tables the sound code points at

Three further tables are named by literals inside the mixer.

**The nominal rates**, `0x757504`, nine words: 10512, 13379, 15282, 18157,
21024, 26758, 31536, 36314 and **44100**. These are the rates the engine
*intends*; section 4's are what the timer reload actually achieves, and the
two differ by up to 0.9 per cent (13336 against 13379, 18001 against 18157).
Both are real: one is the label, the other the hardware.

**The pitch ladders**, nine of them, listed by a `0xFFFFFFFF`-terminated
pointer table at `0x78E7AC` which the audio code loads at `0x08135EC0` and
`0x08136220`. They sit at `0x1389C0`, `0x139900`, `0x13A840`, `0x13B780`,
`0x13C6C0`, `0x13D600`, `0x13E540`, `0x13F480` and `0x1403C0`, 3,904 bytes
each -- of which **488 entries** are used and the rest is zero.

Each ladder is geometric:

| | |
|---|---|
| entries | **488**, every one of the nine |
| span | 33.6x, which is **60.9 semitones** |
| step | **an eighth of a semitone** -- 8.02 entries a semitone, on all nine |
| root | the mixer rate times the first entry is **8,000,000**, within 0.3% on all nine |

So a ladder is the per-eighth-semitone step through a sample at its mixer
rate, and the nine are the same ladder rescaled -- 761 at the foot of the
10512 Hz one against 181 at the foot of the 44100 Hz one.

**A configuration block**, `0x756D58`, which names the IWRAM structures the
player uses, among them `0x03006530` -- the sixteen-byte array the code at
`0x08133E6E` walks.

## 8. The samples, and the table that is not in the cartridge

**The cartridge holds no sample directory.** Sweeping `0x030000`-`0x050000`
for arrays of increasing starts, at seven strides, four field offsets and
both addressings, finds nothing. That is not a gap in the search.

**The player builds the table in RAM.** With the attract race running,
sweeping all of EWRAM and IWRAM for words pointing into the cartridge's audio
region turns up a run of **53 increasing pointers at EWRAM `0x02010BE8`**,
bounded by zero words at both ends -- and, separately, one pointer at
`0x0200F4FC` that moves from one entry of that run to another between frame
240 and frame 600. That one is the voice being mixed. The run is the table.

| | |
|---|---|
| slots | **91**, of which **89** are filled |
| the empty ones | indices 53 and 54 |
| first | `0x0431FC` |
| last | `0x0F922D` |
| lengths | 2,515 bytes upward, by difference |

> **Corrected.** An earlier draft of this section said 53 entries ending at
> `0x09DE79`. The table has **two empty slots in the middle**, and the
> run-finder stopped at the first of them -- so it found the longer of two
> pieces and said nothing about the rest. The bank is more than twice the
> size reported, and 88 samples come out rather than 52.
>
> A run-finder that cannot cross a gap does not fail; it succeeds on a
> fragment. That is worse.

[`scripts/extract_audio_samples.py`](../scripts/extract_audio_samples.py)
reads it -- by finding the **longest** run of increasing cartridge pointers
in EWRAM, not by remembering the address -- cuts the 88 bounded slices and
writes them as mono eight-bit WAV. Their waveforms are plainly audio:
decaying plucks, sustained loops, a gated pattern, a rhythm loop with sharp
attacks.

**Slot 0 is not audio.** It begins `d6 09 00 00 40 00 00 00`, which is
structure. It is written out with the rest and flagged in the manifest rather
than quietly dropped.

## 9. Inside a module

Section 5 listed the nine modules by their header fields. This takes one
apart. Everything below is read by
[`scripts/decode_modules.py`](../scripts/decode_modules.py), whose `--check`
re-proves it.

### The layout

| at | what |
|---|---|
| `+0x000` | the magic `GBAMOD30` |
| `+0x028` | channels |
| `+0x034` | how many entries the order list has |
| `+0x13C` | rows per pattern, `+0x140` mode, `+0x144` tempo, `+0x148` speed |
| `+0x14C` | the order list, a byte per entry, closed by `0xFF` |
| `+0x250` | pattern offsets, one per pattern **after the first**, relative to the pattern area |
| `+0x650` | the pattern area |

`+0x650` is the same in **all nine** modules.

Module 8 stores **four** patterns and its order list uses three, so the
stored count is not the used count and both are reported.

### A pattern is one block per channel

A **block** is five `u32` -- the cumulative ends of five streams -- then that
many bytes. Lay the channels' blocks end to end and that is the pattern.

> The blocks of a pattern add up to the distance to the next pattern on
> **64 of 64** patterns, across one-, two- and eight-channel modules.

That is what makes this a reading rather than a guess: nothing over, nothing
short, nowhere.

### The five streams

| stream | what | share |
|---|---|---|
| 0 | the channel's records | -- |
| 1 | **empty** | 161/161 |
| 2 | short, ~~**not decoded**~~ the volume column (section 12) | -- |
| 3 | short, ~~**not decoded**~~ the effect column (section 20); usually the four bytes `40 00 00 00` | 148/161 |
| 4 | **not a stream**: the word `PAD` or a prefix of it | 161/161 |

Stream 4 takes the block to a multiple of four bytes, **161/161**. Whoever
wrote the packer aligned the blocks and spelled the padding.

Streams 0, 2 and 3 each end with a zero byte, 161/161.

### The three tracks -- corrected

An earlier draft of this section read stream 0 as records closed by `ff 80`.
That was wrong, and so was the fixed six-byte reading before it. **`ff 80` is
not a terminator**: it is a triple's own tag and value. Read flat:

| stream | entry | what |
|---|---|---|
| 0 | triples `<rows> <tag> <value>` | the notes |
| 2 | pairs `<rows> <value>` | a second track |
| 3 | triples `<rows> <tag> <value>` | a third track |

and each stream is closed by a single zero byte.

> Each of the three tracks' durations sums to **exactly** the pattern's row
> count, on **161 blocks of 161**.

Read stream 2's pairs the other way round, `<value> <rows>`, and that falls
to **0/161** -- so the order of the two bytes is settled as well.

A block is therefore three run-length tracks over the same rows, plus the
padding. 4,102 triples in stream 0 across the cartridge.

### What a triple says

**The tag `0xFF` is a rest**, and when it is, the value is `0x80` -- on all
**2,043** of them, never once carrying a note.

The other tags run `0x11` to `0x20`: sixteen slots, of which fourteen are
used anywhere in the cartridge. How many a module uses tracks how big it is:

| module | channels | distinct tags |
|---|---|---|
| 2, 3, 5, 6, 8 | 1 or 2 | **1** |
| 0, 1 | 2 | 2 |
| 4 | 2 | 6 |
| 7 | **8** | **14** |

That is what an instrument index looks like. It is not proven to be one --
the sample bank holds 53 and these are sixteen slots -- so the tool calls
the field a tag.

The **value** carries a flag in bit 7 and a note in bits 0 to 6. Bit 7 is
set on 4,015 of the 4,102 triples and clear on 87; the note spans 0 to 90,
which is 90 semitones if 0 means none, and the rest's `0x80` is exactly
note 0.

> **Both halves of that sentence were wrong, and section 22 corrects them.**
> Bits 0 to 6 are not a note but an **instrument**, which section 10 goes on
> to establish below. And bit 7 is not a flag on that instrument: it is the
> **odd semitone of the pitch**, worth eight rungs, and the low seven bits
> are the instrument whether it is set or not.

### The grid

With all three tracks tiling the rows, `--grid` writes what the cartridge
stores, row by row. Module 2's first pattern comes out as a melody that
moves every eight rows:

```
    row  | ch0  note  vol  fx
      0  |   7   15+    0   0/0
      1  |  ..  ...     0   0/0
      ...
      8  |   7   16+    0   0/0
```

It is a transcription of stored rows, **not** a render: nothing here says
what note 15 sounds like.

## 10. The instruments

Section 9 called a triple's value a note, on the strength of its spanning 0
to 90. It is not a note. It is an **instrument**, and the module says which
ones it may use.

### A module's instrument list

At **`+0x38`** every module carries a list: one leading zero, then
non-decreasing bytes. Read it that way and the nine lists are contiguous,
disjoint, and together they tile **1 to 90 with nothing missing**.

| module | entries | distinct | its slice |
|---|---|---|---|
| 0 | 7 | 7 | 1..7 |
| 1 | 7 | 7 | 8..14 |
| 2 | 9 | 9 | 15..23 |
| 3 | 15 | 15 | 24..38 |
| 4 | 11 | 11 | 39..49 |
| 5 | **17** | 15 | 50..64 |
| 6 | 9 | 9 | 65..73 |
| 7 | 14 | 14 | 74..87 |
| 8 | 3 | 3 | 88..90 |

Module 5's list repeats a value, which is why it has more entries than
distinct values -- and why a reader that insists on strictly ascending
bytes stops in the middle of it, as a first version of this one did.

### The law

> A triple's value, bits 0 to 6, is **0 for a rest** or a member of **its
> own module's list**. **4,102 of 4,102.**

Module 2's values are 15, 16, 17, 19, 20, 21, 22 and its slice is 15..23.
Module 8's are 88, 89, 90 and its slice is 88..90. Nothing strays.

So what section 9 printed as a note column is an instrument column, and
the tag -- `0x11` to `0x20`, which a module uses more of the bigger it is --
is the other thing. ~~**Which is still unknown.**~~ **It is the pitch** (section 11).

### And a field named on the way

**`+0x138` is the pattern count**, 9 of 9 modules, which until now had to be
derived from the offset table's length.

**What follows the list, and the order list, is the piece before's.** Both are
in memory that the authors' tool did not clear from a piece to the next: module
4's eleven instruments are followed by 35 to 38, the end of module 3's, and
module 1's order list by the last two of module 0's. Taking the pieces in order
gives every one of those bytes back (batch 605 of the decompilation log). The
same batch names the notes: tag and odd bit together are FastTracker's note
number, 49 for C-4, and 1,878 of the 2,059 notes are that one.

### Instruments against samples

The player's table has **91 slots**, 89 filled. Numbering a slot by its
index, every instrument any module actually plays has a filled slot: **84 of
84**.

A tidier claim does **not** hold. Six instruments are listed by a module and
never played -- 29, 30, 53, 54, 80 and 84 -- while only two slots are empty,
53 and 54. The empty slots are therefore *not* "the instruments nobody
plays", and this section does not say they are.

### What is still not known

- ~~What the tag selects~~ -- section 11 measures it: pitch, two semitones a step.
- ~~Whether a slot's index is the instrument number~~ -- section 11 settles it: it is, 15 of 15.
- ~~What streams 2 and 3 carry~~ -- the volume (sections 12 and 17) and the effect column (section 20).
- ~~What bit 7 of a value is~~ -- section 22 measures it: the odd semitone of the pitch, eight rungs.

## 11. The tag is the pitch

Section 10 named the instrument column and left the tag -- `0x11` to `0x20`
-- as the last unknown. It is the **pitch**, and the measurement is direct.

### Sweeping it

Every non-rest tag of module 3, the one the attract race plays, was set to
each of its sixteen values in turn and the player's own state read out of
EWRAM at the same frame. The word at **`0x0200F504`** is the channel's step
through its sample:

| tag | step | | tag | step | |
|---|---|---|---|---|---|
| `0x11` | 1923 | | `0x19` | 4847 | x1.1225 |
| `0x12` | 2159 | x1.1227 | `0x1A` | 5440 | x1.1223 |
| `0x13` | 2423 | x1.1223 | `0x1B` | 6106 | x1.1224 |
| `0x14` | 2720 | x1.1226 | `0x1C` | 6855 | x1.1227 |
| `0x15` | 3053 | x1.1224 | `0x1D` | 7694 | x1.1224 |
| `0x16` | 3427 | x1.1225 | `0x1E` | 8636 | x1.1224 |
| `0x17` | 3847 | x1.1226 | `0x1F` | 9694 | x1.1225 |
| `0x18` | 4318 | x1.1224 | `0x20` | 10881 | x1.1225 |

> Every step multiplies the one before by **exactly two semitones**:
> fifteen ratios, all 2.00. The sixteen tags therefore span **thirty
> semitones**, two and a half octaves.

### And the instrument addresses the sample table directly

Section 10 left open whether a slot's index is the instrument number or off
by one -- the table has 91 slots and two holes, so it was a question. The
running player answers it. Holding the tag still and sweeping the instrument
over module 3's whole slice, the channel's sample pointer at `0x0200F4FC` is
the table's slot of that number:

> **15 of 15**, instruments 24 through 38, each pointing at slot 24 through
> slot 38.

The instrument also carries a little pitch of its own: 24, 25 and 26 play at
step 4318 and 27 through 38 at 4075, exactly one semitone lower. So the tag
sets the pitch in whole tones and the instrument contributes its own
offset.

> Two semitones a step would leave the engine unable to play half the
> chromatic scale, which should have been read as an unfinished reading
> rather than a curiosity. **Section 22 finds the odd semitone**: it is bit
> 7 of the value, the byte this section treats as nothing but an
> instrument.

### A relation I extrapolated and withdraw

Three of the swept steps -- at tags `0x12`, `0x14` and `0x18` -- are exact
entries of the 10512 Hz ladder, at rungs 144, 176 and 240. Sixteen rungs per
tag step, at eight rungs a semitone, is two semitones, and it was tempting
to write `rung = (tag - 9) x 16`.

Sweeping all sixteen shows the exact matches scattered across ladders 0, 1,
3 and 5 with no consistent spacing. They are coincidences: the nine ladders
are the same geometric sequence rescaled, so their integer values collide
often. **Withdrawn.** What the two-semitone measurement does not need is a
rung formula.

## 12. Stream 2 is the volume

Sections 9 to 11 left two columns unread. This names one of them, and the
proof is not a shape argument: it is the samples the hardware consumes.

### The channel record

The player keeps a **152-byte record per channel** in EWRAM, the first at
`0x0200F4FC`:

| offset | what | how it was found |
|---|---|---|
| `+0x00` | the sample's cartridge pointer | sweeping the instrument: slot *n* for instrument *n*, 15/15 |
| `+0x08` | the step through the sample | sweeping the tag: two semitones a step, 15/15 |
| `+0x18` | **the gain**, `value - 1` | sweeping stream 2 |
| `+0x8C` | stream 2's value, verbatim | sweeping stream 2 |

### The measurement

DMA 1's source register names the buffer the hardware actually reads:
IWRAM `0x03005C60`. Setting every stream-2 value of module 3 to one number
and measuring the mean absolute deviation of the 176 samples that make one
frame at 10,512 Hz:

| value | gain, `value - 1` | amplitude | amplitude per unit of gain |
|---|---|---|---|
| 1 | 0 | **0.000** | -- |
| 2 | 1 | 0.000 | -- |
| 9 | 8 | 0.739 | 0.0924 |
| 17 | 16 | 1.493 | 0.0933 |
| 33 | 32 | 2.926 | 0.0914 |
| 65 | 64 | 5.858 | 0.0915 |

> Amplitude is proportional to `value - 1`: the per-unit figure is constant
> **within 2.1%** across gains of 8, 16, 32 and 64, and a gain of 0 gives
> **exact silence**.

That is a volume, measured on what the hardware is handed.

### The value zero

`0` is the commonest value in the column -- **1,145 of 2,557 pairs** -- and
it does **not** behave as gain 64: it gives amplitude 4.456 where gain 64
gives 5.858. So it is not 64, whatever `+0x18` reads.

The natural reading of the commonest value in a run-length column is **leave
the volume alone**, and that is offered as a reading rather than a result.

### The column's shape

2,557 pairs, **16 distinct values**, 0 to 45, **never above 64** -- which is
the range a tracker volume has.

## 13. Stream 3 is an effect column, and nearly always empty

283 triples in all. **213 of them are tag 0 with value 0**, and only three
of the nine modules ever use a non-zero tag:

| module | tags it uses |
|---|---|
| 1 | 10 |
| 7 | 1, 2, 3, 4, 10 |
| 8 | 13 |

The values are small: tag 10 takes 1, 5 or 15; tag 2 takes 1 or 15; tag 3
takes 0 or 48; tag 4 takes 0 or 130. ~~**Not decoded.** With 70 non-empty
triples spread over three modules there is little to measure, and nothing
here was measured.~~ **Decoded since**: sections 20, 76, 78 and 80 (`struct SoundRowDecoder`,
`include/sound_driver.h`).

## 14. The step is a 20.12 fixed point on bytes

Everything above leaves one number unread: a channel's step is a number of
*what*. It is not in the data, so it was read off the running machine.

The channel record holds the step at `+0x08`. Dumping the whole 152-byte
record frame by frame shows which words move, and only two do: `+0x04`,
which rises steadily, and `+0x00`, which jumps once when a note starts and
then holds. So `+0x00` is where the sample ends and **`+0x04` is the running
position**.

| channel | step | position per frame | step x 176 |
|---|---|---|---|
| 0 | 4318 | 759,968 | **759,968** |
| 1 | 4075 | 717,200 | **717,200** |

> Exact on both channels over seven consecutive frames, with no remainder.
> The mixer adds the step once per output sample and writes **176** output
> samples a video frame -- the same 176 the table at `0x7574F2` gives for
> rate 0.

And the word at `+0x0c`, which the position is racing towards:

| channel | sample length | `+0x0c` | length x 4096 |
|---|---|---|---|
| 0 | 5046 | `0x013B6000` | **`0x013B6000`** |
| 1 | 5045 | `0x013B5000` | **`0x013B5000`** |

> So the fractional part is **twelve bits**, and the mixer reads the sample
> byte at `position >> 12`.

Step 4318 therefore plays its sample at `4318 * 10512 / 4096` = **11,081.7
Hz**.

### Checked by ear, and the trap that was in the way

A square wave of 258 bytes written over sample slot 24, with the whole
module forced to that one instrument at one tag, should sound at
`11081.7 / 258` = 42.95 Hz. Counting zero crossings inside a single note
gave **44.8 Hz** -- nine crossings, so the count's own resolution is about
11 per cent, and the agreement is as close as nine crossings can be. What
the count does settle is the unit: 2048 would predict 86 Hz and 8192 would
predict 21 Hz, each a factor of two away.

Two earlier attempts at this measurement came out exactly an octave low,
and the reason is worth recording. **The kit's mGBA binding produces 1,097
stereo frames per emulated frame**, which at 59.7275 fps is **65,536 Hz**,
not the 32,768 Hz the capture scripts had been labelling their WAVs with.
Every tone measured in those files was half its real frequency. The tempo
measurement in section 9 survives unchanged -- a lag of 7,862 frames was
read as two rows at 32,768 Hz and is one row at 65,536 Hz, and the row comes
out at 119.96 ms either way -- but nothing else measured in those captures
should be trusted without rescaling.

## 15. Sample slot 0 is the table of instruments

Section 8 flagged slot 0 as "structure and not waveform" and left it there.
Its first eight bytes are `d6 09 00 00 40 00 00 00`: 2,518, which is the
length of slot 1, and 64, which is the gain the running channel rests at.
It is a table of **twelve-byte records at ROM `0x0431FC`**, record *i*
describing slot *i + 1*:

| offset | | field |
|---|---|---|
| `+0x00` | u16 | the sample's **length** in bytes |
| `+0x02` | u16 | a **fine** pitch offset, sixteen units to a rung |
| `+0x04` | u16 | the **volume** a note starts at, never above 64 |
| `+0x06` | u16 | **loop start**, zero when the sample does not loop |
| `+0x08` | u16 | **loop length**; start plus length is the sample's own |
| `+0x0a` | u16 | a pitch offset in **semitones**, eight rungs to the unit |

Ninety records, 1,080 of slot 0's 3,072 bytes, and the rest zero. Four
things check it:

| | |
|---|---|
| lengths | **87 of 88** agree with the manifest of section 8 |
| the 88th | slot 90, whose length section 8 could not bound: **11,335** |
| blanks | the records that read as all zeros are exactly the slots the bank leaves empty |
| volumes | **15 of 15** against the gains measured at `+0x18` |

### The bank describes itself

Slot 1 begins where slot 0 ends, and every slot after it where the one
before ended:

> `0x0431FC + 3072 = 0x043DFC`, then each start is the previous start plus
> the previous length. **88 of 88** against the manifest, and the bank ends
> at `0x0FBE74`, its last slot's own end.

So nothing about the bank needs the table the player builds in RAM. Section
8's table is a confirmation, not a dependency, and a renderer can work from
the cartridge alone.

### Three samples loop

| slot | loop start | loop length | sum | sample length |
|---|---|---|---|---|
| 12 | 10,290 | 3,057 | 13,347 | **13,347** |
| 49 | 519 | 4,526 | 5,045 | 5,046 |
| 87 | 4,592 | 9,539 | 14,131 | 14,167 |

> Every one lands inside its sample, and slot 12's lands on the last byte.
> The other 86 filled records have both fields zero.

## 16. Pitch is counted in rungs, and the instrument carries its own

Section 11 measured the tag as two semitones a step and found that the
instrument shifts the pitch as well, without saying where that shift comes
from. It comes from the record of section 15, and the unit is the pitch
ladder's own: a **rung**, an eighth of a semitone.

> A slot's offset is `semi * 8 + fine / 16` rungs.

Holding tag `0x18` and sweeping the instrument over module 3's whole slice
gives four distinct steps. Every one is a whole number of rungs from slot
24's:

| slots | semi | fine | rungs | step | rungs from slot 24 |
|---|---|---|---|---|---|
| 1-7, 39-47 | 4 | 0 | 32 | 4105 | -7 |
| 8-23, 27-38 | 3 | 112 | 31 | 4075 | -8 |
| **24-26** | 4 | 112 | **39** | **4318** | 0 |
| 12 | 7 | 112 | 63 | 5135 | +24 |

> `4318 * 2 ** (rungs / 96)` reproduces **46 of the 47** swept slots
> exactly. The odd one is slot 12, where the engine's own rounding gives
> 5,135 against this arithmetic's 5,134 -- one unit, 0.02 per cent.

> **Retired for the renderer in section 40.** That one-unit miss is not
> special to slot 12: swept over every step the nine modules actually play,
> the float model gets **69 of 100** -- one unit low on seven of them and a
> factor of two out on module 7's twenty-four, since it has no rate to work
> with. The engine's own chain, section 32's arithmetic with the note field
> read as twice the tag, gets **100 of 100** and reproduces all sixteen
> tags of this table exactly. The renderer computes that now; the tools
> with no ROM in hand still use the model above.

Section 11's withdrawal of `rung = (tag - 9) * 16` stands: against ladder 0
alone it is exact on only 3 of the 16 tags, so the engine is not reading
that table at those tags. What the rung model needs is not a rung formula
but the ratio, and the ratio is measured.

## 17. The volume column, exactly

Section 12 measured the amplitude against gains of 8, 16, 32 and 64 -- all
outside the range the column actually uses, which is 0 to 45. Forcing the
whole column to one value and reading the gain field at `+0x18` settles it
over the real range:

| column value | 0 | 1 | 2 | 8 | 16 | 24 | 32 | 40 | 45 | 48 | 56 | 64 | 65 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gain at `+0x18` | *held* | 0 | 1 | 7 | 15 | 23 | 31 | 39 | 44 | 47 | 55 | 63 | 64 |

> **gain = value - 1** for every value of 1 or more, on both channels. A
> value of **0 leaves the gain alone** -- which is why a channel with no
> volume event rests at its instrument record's volume, and why the two
> channels of the attract race sit at 64 and 48. Section 12 gave that
> reading as a reading; it is now a measurement.

## 18. Which module uses which sample

Section 8 left this open. It falls out of the modules' own data: each
module's instrument column uses a **contiguous block of slots, and the nine
blocks partition the bank** with no overlap and no gap.

| module | slots | | module | slots |
|---|---|---|---|---|
| 0 | 1-7 | | 5 | 50-64 |
| 1 | 8-14 | | 6 | 65-73 |
| 2 | 15-23 | | 7 | 74-87 |
| 3 | 24-38 | | 8 | 88-90 |
| 4 | 39-49 | | | |

> Slots 1 to 90 covered, nine blocks, zero overlaps. The two empty slots,
> 53 and 54, fall inside module 5's block.

## 19. The music, rendered

`scripts/render_audio.py` mixes a module from the cartridge alone: the
sequencer of sections 9 and 10, the pitch of sections 11 and 16, the volume
of sections 12 and 17, the samples and loops of section 15, and the step
unit of section 14. A tracker tick is `2.5 / tempo` seconds and a row is
`speed` ticks, so module 3 at tempo 125 and speed 6 gives 210 mixer samples
a tick and **119.86 ms a row**, against the 119.96 ms the capture measured.
Output is 16-bit mono at the mixer's own 10,512 Hz, unresampled and
unfiltered.

> **Corrected in section 39.** The engine truncates twice --
> `(tempo * 50) // 125`, then `(speed * rate) //` that -- so module 3's row
> is **1,261** samples and **119.96 ms** exactly, the capture's own figure,
> and the one-step model above was right only for a tempo that is a
> multiple of five. The renderer now computes the engine's row; the law was
> read off `[player + 0x1C]` and `[player + 0x24]` and is exact in all nine
> modules.

All nine modules render, and `--check` reports each one renderable -- every
tag it asks for has a measured step and every instrument has a record.

### Against the machine

The attract race was captured for 30 seconds and the mean absolute level of
each 10 ms window compared with the same measure over each render, sliding
the capture along to find its best place:

| module | 0 | 1 | 2 | **3** | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| correlation | +0.40 | +0.12 | +0.05 | **+0.74** | +0.42 | +0.32 | +0.17 | +0.12 | +0.07 |

> **Module 3 is the one the attract race plays**, and it wins by 0.32 over
> the runner-up, at a lag of 3.77 s into the render. The control matters:
> without the other eight, +0.74 would be a number with nothing to compare
> it to. It is not 1.0 because the capture carries the engine's sound
> effects over the music, and because the hardware's buffer is 8 bits wide
> while the render's is 16.

> **Section 102 withdraws section 25**: this cartridge has sound effects. The title's film asks for none,
> so what follows holds for that scene.
>
> **The first of those two reasons is wrong, and section 25 disproves it.**
> This cartridge has no sound effects: with every note of every module
> turned into a rest, the capture holds **0 non-zero samples of 1,645,876**
> in two different scenes. Everything audible is the module. The gap belongs
> to the 8-bit buffer, to the renderer's own level choice, and to what an
> envelope can see.

## 20. Stream 3 is the effect column

Section 13 counted stream 3 and stopped: 283 triples, 213 of them `(0, 0)`,
and only three modules using a non-zero tag. The tags it listed -- 1, 2, 3,
4, 10 and 13 -- are ProTracker's own effect numbers, which is a resemblance
and not a result. **Every one was identified by what it moves.**

### The bench

Module 3, the one the attract race plays, writes no non-zero tag of its own.
So force one pair on all sixteen of its stream-3 triples, hold the note
column at instrument 24 and tag `0x18` so the step would otherwise be a
constant 4318, hold the volume column at 0 so the gain would otherwise be a
constant 64, and watch what varies. Two sequencer counters were needed as
well, and both were found by their shape: the **row index at EWRAM
`0x0200F4E8`**, which advances by one every seven frames -- the 119.86 ms row
-- and the **order index at `0x0200F4EC`**, which advances once every
sixty-four rows, at frames 454, 912 and 1371 of a 1,500-frame trace.

| tag | what moved | what did not | so it is |
|---|---|---|---|
| 1 | the step, up | the gain | portamento up |
| 2 | the step, down | the gain | portamento down |
| 3 | the step, sweeping | the gain | tone portamento |
| 4 | the step, oscillating | the gain | vibrato |
| 10 | the gain | the step | volume slide |
| 11 | the order index | step, gain, row | position jump |
| 12 | the gain, at once | the step | set volume |
| 13 | the row index | step, gain, order | pattern break |
| 15 | the row rate | step, gain | set speed or tempo |

Nine tags, and the control pair `(0, 0)` moves nothing.

### The slide's unit

The step does not fall by a fixed amount. With tag 2 at value 15 the
decrements run 228, 215, 205, 193, 183 -- shrinking as the step falls, which
is the signature of a multiplicative law. Read as ratios they are constant,
so the slide moves the **pitch**, and the unit is the pitch ladder's own
rung, an eighth of a semitone:

| value | 1 | 2 | 4 | 8 | 15 |
|---|---|---|---|---|---|
| tag 1, rungs a tick | +0.496 | +1.002 | +1.998 | +4.001 | +7.501 |
| tag 2, rungs a tick | -0.505 | -1.006 | -2.001 | -4.003 | -7.498 |
| `value / 2` | 0.5 | 1.0 | 2.0 | 4.0 | 7.5 |

> **The slide moves `value / 2` rungs a tick** -- a sixteenth of a semitone
> per unit of value -- on ten measurements in both directions, every one
> within half a per cent, and the spread inside a single slide never above
> 0.055 of a rung.

### The volume slide, and set volume

Tag 10 leaves the step alone and walks the gain down by the low nibble every
tick, with six gains to a row because the speed is 6:

| value | the gains, tick by tick |
|---|---|
| 1 | 64, 63, 62, 61, 60, 59 |
| 5 | 64, 59, 54, 49, 44, 39 |
| 15 | 64, 49, 34, 19, 4, **0** |

> The last one would reach -11 and stops at 0, so the gain is floored. The
> cartridge's three values are `0x01`, `0x05` and `0x0F`, all with a zero
> high nibble, so only the downward half is exercised by the music.

Tag 12 writes the gain **as it stands**: value 32 gives gain 32, where the
volume column's 32 would give 31. The column's `value - 1` is the column's,
not the engine's idea of a volume.

### Vibrato

At the cartridge's own tempo a tick is 19.98 ms against a frame's 16.74, so
one tick in six goes unseen and the shape came out inconsistent between
speeds. Patching the module's tempo to 32 makes a tick 78 ms -- four and a
half frames -- and its speed to 48 makes a row long enough for a whole
cycle. Then the excursion, in rungs per unit of the **low** nibble:

> 0.000, 0.092, 0.189, 0.283, 0.377, 0.471, 0.546, 0.629, 0.703, 0.765,
> 0.826, 0.876, 0.906, 0.952, 0.967, 0.982

against ProTracker's own 32-entry sine table over 255:

> 0.000, 0.094, 0.192, 0.290, 0.380, 0.471, 0.553, 0.631, 0.706, 0.773,
> 0.831, 0.878, 0.922, 0.957, 0.980, 0.992

**Sixteen magnitudes, every one within 1.6 per cent of full scale**, and the
excursion scales exactly with the low nibble -- 0.63 rungs per unit at a
fixed phase, for depths 2, 8 and 15, constant to one per cent. The sign is
negative over the first eight entries and positive over the last eight, as
measured. **Not resolved:** how the high nibble advances the phase. At high
nibble 1 the phase moves one entry a tick, which is what the renderer
assumes; at 8 the trace gives about 1.4 entries a tick, which no simple rule
explains, and the frame-to-tick reconstruction is still lossy enough to be
the cause.

> **Section 23 settles all of this**, and the suspicion in that last
> sentence was right: the reconstruction was the problem. With the player's
> own tick counter the ticks come out exact, the table turns out to be in
> the cartridge at ROM `0x756E8C`, and the routine at `0x081378AC` gives the
> phase rate as `(rate + 4) >> 1` -- the `+ 4` being why nothing
> proportional ever fitted. The per-unit figures above are also the
> truncated ones; section 23 has the arithmetic they come from.

### Position jump, pattern break, set speed

| tag | value | what the counter did |
|---|---|---|
| 11 | 2, 5, 9 | the **order index** became 2, 5, 9; the row stayed 0 |
| 13 | 0, 8, 40 | the **row index** became 0, 8, 40 |
| 15 | 3, 6, 12 | the row rate went x2.000, x1.000, x0.500 |
| 15 | 125, 250 | the row rate went x1.000, x2.000 |

> Tag 15's split is ProTracker's: **under 32 the value is the speed** in
> ticks a row, **32 and over it is the tempo** in beats a minute. The
> module's own speed is 6 and its tempo 125, which is why those two values
> change nothing.

### The data keeps every prediction the reading makes

Four predictions, all answerable from the cartridge with no emulator:

| if stream 3 is an effect column then | and the data says |
|---|---|
| a pattern break leaves the rest of its pattern empty | module 8 breaks at row 47 of four patterns and has **0 playing notes** in rows 48 to 63 of any of them |
| tone portamento sits on a row carrying its target note | **5 of 5** occurrences of tag 3 value 48 carry a note; both occurrences of value 0 sit on a row with none |
| a `continue` follows a non-zero value for the same tag | **16 of 16** for tags 3 and 4 |
| a volume slide does not share its row with a volume the column sets | **57 slides, 0 clashes** |

## 21. The effects, rendered and checked against the machine

`render_audio.py` now runs the sequencer tick by tick, because the effect
column acts between ticks, and follows a position jump or a pattern break by
moving where it is in the order list rather than walking down it -- capped,
since a jump can send it round for ever. Module 8 is the visible case: its
five pattern breaks cut sixteen rows from each of five patterns, **320 rows
to 240**, and the render goes from 40.00 s to 30.00 s.

Section 19's correlation could say nothing about stream 3, because the module
it compared writes no effect. So write one into it: patch module 3's
stream-3 triples, capture 30 seconds of what the emulator then plays, and
render that same patched cartridge twice -- once honouring stream 3, once
ignoring it.

| forced pair | honoured | ignored | the difference |
|---|---|---|---|
| `(0, 0)`, the control | +0.739 | +0.739 | **+0.000** |
| volume slide, 5 | **+0.783** | +0.480 | **+0.302** |
| volume slide, 15 | **+0.787** | +0.361 | **+0.426** |
| portamento up, 8 | **+0.744** | +0.356 | **+0.388** |
| set volume, 20 | **+0.616** | +0.522 | +0.094 |
| portamento down, 8 | +0.549 | +0.589 | **-0.040** |

> Five of the six do better with stream 3 honoured, and the control does
> exactly as well either way, which is the check that the harness is not
> flattering itself. **The exception is honest and expected**: an envelope
> measures loudness over time, so it constrains the volume effects directly
> and the pitch effects only through how fast a sample is consumed -- which
> is why sliding *up*, which exhausts the sample sooner, shows +0.388 while
> sliding *down* sits at -0.040, inside the noise. The pitch effects were
> measured on the channel's step instead, where they are exact.

## 22. Bit 7 of a note value is the odd semitone

Section 10 called bit 7 of a note value a flag and read nothing off it.
Section 11 then measured the tag at **two semitones a step**, and left a
puzzle in plain sight: sixteen tags two semitones apart give a whole-tone
scale, and nobody writes a tune in whole tones. Bit 7 is the missing
semitone.

### What the machine does with it

Force the whole of module 3 to one value and one tag, read the channel
record, then clear bit 7 of that value and read it again:

| instrument | tag | bit set | bit cleared | rungs |
|---|---|---|---|---|
| 24 | `0x18` | 4318 | 4075 | **-8.02** |
| 24 | `0x14` | 2720 | 2567 | **-8.02** |
| 49 | `0x18` | 4135 | 3903 | **-8.00** |
| 87 | `0x18` | 3282 | 3097 | **-8.04** |
| 0 | `0x18` | 4105 | 3875 | **-7.97** |

> **Eight rungs, which is one semitone**, on five instruments over two tags.
> Everything else stays as it was: the retrigger count is 58 either way, the
> gain follows the instrument's record either way (31 for slot 87 in both
> cases), and the sample pointer is the same slot either way.

That last point matters, because it refutes the obvious reading. The bit is
**not** a flag saying whether the low seven bits are an instrument: they are
the instrument whichever way the bit goes. Nor is it a legato or a
retrigger suppressor, which is what two of the four instruments that appear
with it clear -- the looping slots 49 and 87 -- had suggested.

### The music settles it

Read the pitch as `2 * tag` and every interval in the cartridge comes out
**even**; read it as `2 * tag + bit7` and the ordinary intervals appear.
Same 1,907 intervals, both ways:

| interval | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 10 | 12 |
|---|---|---|---|---|---|---|---|---|---|
| the tag alone | - | 53 | - | 28 | - | **11** | - | 5 | 15 |
| the tag and bit 7 | **14** | 38 | **26** | - | **15** | **0** | **1** | 5 | 15 |

> The whole-tone reading has **eleven tritones and not one third, fourth or
> fifth**. Reading the bit, the minor thirds, the fourths, a fifth and the
> semitones appear and **the tritones go**. Module 7's sixteen pitches stop
> being a whole-tone row and become nine notes of the twelve; module 4's six
> stop being `0, 10, 12, 14, 16` and become `0, 10, 12, 14, 15, 17`, with a
> minor third in it.

### Where the cartridge uses it

**87 of 4,102** values have the bit clear, in two modules only -- module 4
(13) and module 7 (74). The other 4,015 carry it, and **every one of the
2,043 rests is exactly `0x80`**: the bit set, instrument 0. The low seven
bits, when the bit is clear, are 49, 79, 81 or 87, each inside its own
module's block of the bank.

And they are chromatic neighbours of what is already playing:

| | |
|---|---|
| the low bits restate the instrument already sounding | **75 of 87** |
| the other twelve | the first note on their channel, with nothing sounding yet |
| the tag is the same as the sounding note's | **83 of 87** |
| rows the triple holds | **1**, all 87 |

> So a bit-7-clear triple is a one-row note a semitone below the note
> already playing, at the same tag. A chromatic grace note, which is exactly
> what the interval table says appeared.

### What it fixed in the renderer

The renderer had been taking the instrument only when bit 7 was set, which
left twelve notes of module 7 with no instrument at all -- the twelve whose
channel had nothing sounding yet. They were reported as skipped, and the
tally said so. Reading the low bits regardless, module 7 goes from **828
triggered notes to 840** and skips none.

### What the envelope cannot say

The comparison of section 21 was run on this too: clear bit 7 throughout
module 3 in the cartridge, capture the machine, and render that patched
cartridge both reading the bit and ignoring it. **+0.604 against +0.638**, a
difference of -0.034, with the untouched control at exactly 0.000 either
way.

> **Inconclusive, and expected to be.** A one-semitone transposition of a
> whole module barely changes its loudness over time, which is all an
> envelope measures -- the same limit that put the downward portamento at
> -0.040 in section 21. The bit is settled on the step the mixer actually
> uses, five times, and on the interval census. It is not settled there, and
> this is recorded rather than averaged into the good news.

## 23. The vibrato, read out of the code

Section 20 left the vibrato's phase rate unresolved, and said why: the
frame-to-tick reconstruction dropped ticks where the step happened to
repeat. Both halves of that are now settled -- the ticks by a counter, and
the arithmetic by the routine itself.

### The player counts its own ticks

The row index was already known. **The tick index is at EWRAM
`0x0200F4E0`**, found the same way: a byte that runs 0 to speed - 1 and
wraps when the row index moves -- **27 wraps, 27 of them on a row change**.
A tick is 19.98 ms against a frame's 16.74, so reading the counter every
frame gives at least one reading per tick and never misses one. With the
module's speed patched to 48 and its tempo left alone, a run is **49
consecutive ticks with every gap exactly 1**.

### The table is in the cartridge

> ROM **`0x756E8C`**: `0 24 49 74 97 120 141 161 180 197 212 224 235 244 250
> 253 255 253 250 244 235 224 212 197 180 161 141 120 97 74 49 24`

Thirty-two bytes of a half sine, symmetric about its peak of 255 at index
16 -- **ProTracker's own vibrato table**, byte for byte. Found by searching
the ROM for a sixteen-value run whose shape matched the measured
magnitudes: one place in 8 MiB.

### And the routine says what to do with it

The literal `0x08756E8C` sits in two pools, at `0x1378A8` and `0x1378DC`,
because there are **two** vibrato paths and a flag reached through
`0x030065DC` chooses between them. On the running machine **that flag is
0**, so the second path runs, at `0x081378AC`:

| | |
|---|---|
| `+0x56` | the depth, the low nibble of the value |
| `+0x58` | the phase rate, the high nibble |
| `+0x5a` | the phase |
| `+0x84` | where it writes the result |

```
index   = (phase >> 2) & 0x1f            ; lsrs #0x12, ands #0x1f
eighths = (depth * table[index]) >> 5    ; muls, asrs #5
down if phase <= 31, up if phase > 31    ; cmp #0x1f, bls, rsbs
phase   = (phase + ((rate + 4) >> 1)) & 0x3f   ; adds #4, lsrs #1, ands #0x3f
```

**That `+ 4` before the shift is the whole answer.** It gives 2, 3, 3, 4, 5,
6, 7 and 9 index steps a tick for rates 1, 2, 3, 4, 6, 8, 11 and 15 -- which
is why no proportional rule fitted, and why the estimates of section 20
(0.5, 0.75, 1.0, 1.5 and 2.25 entries a tick) looked lawless. They were each
exactly a quarter of these.

### What it predicts, and what the machine did

| | |
|---|---|
| steps predicted within two units | **480 of 480**, ten parameter values |
| worst relative error | **0.024 per cent** |
| phase advance observed against `(rate + 4) >> 1` | **8 of 8** rates |

The excursion's unit comes out of the same measurement: index 1 at depth 15
gives `(15 * 24) >> 5` = 11 and the step moved 1.375 rungs, and index 8
gives 84 and it moved 10.5 -- so the field is in **eighths of a rung**, a
sixty-fourth of a semitone, and the excursion is `depth * table[index] / 256`
rungs before truncation.

One more thing the trace shows: the phase had already advanced by a row's
**first** tick, while a slide's six steps over a six-tick row leave only
five moves. So the vibrato runs on every tick and the slides skip the first,
and the renderer now does the same.

### The envelope cannot adjudicate this either

Patching a vibrato onto module 3 and comparing, as sections 21 and 22 did:

| forced pair | the measured law | vibrato ignored | the raw rate instead |
|---|---|---|---|
| `(0, 0)`, the control | +0.739 | +0.739 | +0.739 |
| vibrato `0x82` | +0.708 | +0.727 | +0.712 |
| vibrato `0x8F` | +0.530 | +0.668 | +0.487 |
| vibrato `0xFF` | +0.531 | +0.699 | +0.540 |

> **Ignoring the vibrato scores better.** That is the measure, not the
> implementation: a correct pitch modulation adds envelope detail that has
> to align perfectly to help, while a render with no vibrato has a clean
> envelope that matches the gross loudness shape better. At depth 2 -- the
> only vibrato this cartridge writes -- the gap is **-0.019**, which is
> noise. The finding rests on the disassembly and on 480 of 480 steps read
> off the channel the mixer actually uses. This is the third time the
> envelope has come out blind to a pitch finding, after the downward
> portamento and bit 7, and it is recorded rather than quoted the flattering
> way round.

## 24. Which module plays where

Every section so far left this open, and the correlations of sections 19 and
21 only ever named module 3 for one scene. The selection is in the
cartridge, and `scripts/find_music_map.py` reads it with no emulator at all.

### A module is chosen by index

Nine words at ROM **`0x77B834`**, in order, are the nine modules' addresses,
and **each one appears exactly once in the whole 8 MiB** -- so nothing
refers to a module except through this table, and the thing passed around is
an index.

### One function asks for it

**`0x080FCE90`** takes the index in `r0`. It returns at once if that index is
already playing, reloads the sample bank when entering or leaving index 7,
indexes the table and calls the player's start entry at **`0x08135F60`** --
reached from exactly two places, one per branch -- and then writes the index
to **IWRAM `0x03000048`**.

> That word is therefore **the module now playing**, and `-1` when the music
> is stopped. It is the observable the rest of this section rests on.

Index 0 to 8 is the table's entry of the same number. **Index 9 is module 7
again**: `cmp r4, #9` at `0x080FCFBC` then `ldr r0, [r0, #0x1c]`.

### Nineteen call sites

| how the index arrives | sites |
|---|---|
| a literal `movs r0, #7` | **11** |
| a literal 3 | 1, at `0x0810C206` |
| a literal 8 | 1, at `0x0810A2BA` |
| a literal 9, so module 7 | 1, at `0x081026C6` |
| a signed byte from `[0x030058AC] + 0x372` | **5** |

### And that byte is set in one place

At **`0x08101042`**, branching on the byte at `state + 0x730`:

| `state + 0x730` | what the index becomes |
|---|---|
| zero | the generator at `0x08143ECC`, reduced **modulo 7** by the compiler's divide helper at `0x0814E85C` -- so **0 to 6** |
| non-zero | that byte **less one**, so a selection of 1 to n gives 0 to n-1 |

So the nine modules fall into three groups with none left over:

| | |
|---|---|
| **0 to 6** | the front end's pool, drawn or selected |
| **7** | the race, which eleven literal sites ask for |
| **8** | one site |

### What the machine showed

Reading `0x03000048` while driving: the attract sequence and the menus the
probes' walk reaches play **module 3**, and pressing further in plays
**module 7**. Module 3 is what section 19's envelope comparison also picked
for the attract race, +0.74 against +0.42, so two unrelated methods agree on
that screen.

### The draw was never observed

> Across **fifteen** different numbers of idle frames before the walk -- the
> only handle on the generator from outside -- the index came out **3 every
> time**, and `state + 0x372` read **0** throughout.

That last number is what makes the result precise rather than vague. The
five computed call sites read that byte, so a computed site would have asked
for 0, not 3; and the only literal 3 in the cartridge is at `0x0810C206`. So
module 3 came from that site, the decider at `0x08101042` was **not
reached**, and whether modules 0, 1, 2, 4, 5 and 6 ever sound is **not
settled by measurement** -- only that the code can ask for them.

This also retires a claim this turn nearly made. Before the divide helper
was recognised for what it is, index 5 appeared in no literal and in no
table, which read as *module 5 is unreachable*. It is reachable, through the
draw. **A number absent from every table is not unused if something computes
it.**

## 25. The sound effects, and the fact that there are none

> **Wrong, corrected in section 102**: the game asks for its effects and they are heard. The race
> captured here was the one of the title's film, which asks for none.

The cartridge carries a complete sound-effect API. Nothing in this game uses
it, and the proof of that is firmer than the usual negative, so it is worth
setting out in order. `scripts/find_sound_effects.py` reads the API from the
ROM alone.

### One door, and a dispatcher the whole game calls

| | |
|---|---|
| `0x080FCDD0` | the dispatcher, "play the sound for this event" -- **342 callers** |
| `0x080FCE40` | a chain of comparisons inside it, event to sound id |
| `0x080FCE7C` | a wrapper, **1 caller** |
| `0x08137514` | the entry, **1 caller** |

So every sound in the game would pass through one function, and 342 places
in the code ask for one.

| event | 2 | 3 | 4 | 10 | 16 | 20 | 21 |
|---|---|---|---|---|---|---|---|
| sound id | 23 | 24 | 25 | 29 | 26 | 27 | 28 |

> **Corrected in section 29.** The chain begins at `0x080FCE2A`, not
> `0x080FCE40`, and has **eight** pairs: the first, event 1 to id 22, sits
> before the branch this reading started after. And the whole remap is
> conditional on the byte `[[0x030058AC] + 0x751]`, which read **0**, so an
> event is used as the sound id **unchanged**.

### What the entry does, and what its arithmetic gives away

```
if id  >= [[0x030065D0] + 0x1BB8]  return -2     ; the id count
if ch   < 0                        return -3
if ch  >= [[0x030065DC] + 0x0B98]  return -4     ; the channel count
channel = player + 0x54 + ([player + 0x0B94] + ch) * 152
channel[+0x40] = id
record  = [player + 0x1BA0] + id * 24
if arg2 == 0: arg2 = record[+0x10]
return ch                          ; 0x08137608, the argument it was given
```

> **The last two lines are wrong, and section 29 corrects them.** The record
> comes from `[[0x030065D0] + 0x1BA0]` -- the *engine* object, of which the
> player is the `+0x5C` member. Reading it at `player + 0x1BA0` is a reading
> taken 0x5C too far along, and that is the whole reason the directory
> looked null.

That `152` is the channel record's own size and `+0x54` is where the player
keeps its array -- so **the player object begins at `0x0200F4A8`**, and the
`0x0200F4FC` that every probe in this spec has used as a bare constant is
simply `player + 0x54`. Thirty sections in, the address finally has a reason.

### The byte table is the channel, not a priority

Section 20 guessed that the thirty-two bytes at ROM `0x77B858` were
priorities or categories. They are **the channel each sound id asks for**:
the entry takes that byte as the argument it bounds against the channel
count.

> `4 3 3 3 3 2 2 2 2 2 2 2 2 0 0 0 0 0 0 0 1 1 3 3 3 3 0 1 1 2`

Thirty bytes for thirty ids, values 0 to 3 for four channels -- **except id
0, whose byte is 4**, which the entry would reject with -4.

### And none of it sounds

| read on the running machine | |
|---|---|
| the id count | **30** |
| the channel count | **4** |
| the first of them | **8**, so the music has channels 0 to 7 |
| the widest module | **8** channels, which fills exactly that |
| the directory pointer | **0**, in the menus and in the race alike |
| the four channels over 1,440 frames of varied input | **never sounded** |

> **The directory pointer row is wrong**: read in the engine object it is
> `0x08000214`, in the menus and in the race alike, and the bank behind it
> is complete. Section 29 reads it and extracts the thirty sounds. The
> conclusion of this section survives, but not for this reason.

~~A null directory means the entry would index address zero, so it cannot
work if called.~~ **Withdrawn**: the directory is a valid cartridge address
and the entry would work perfectly well if it were called. Nothing in this
section's conclusion rested on it, because the decisive measurement never
needed to trace a call:

> Turn **all 4,102 note triples of all nine modules into rests**, so the
> sequencer can start nothing, and capture. In the attract scene and in the
> race alike the result is **0 non-zero samples of 1,645,876** -- not a
> quiet capture, an empty one.

**Everything audible in this game is the module.**

### Which corrects something this spec said three times

Sections 19, 21 and 22 each explained an imperfect correlation by saying the
capture carries the engine's sound effects over the music. It does not.
*An explanation that is never tested gets repeated until it sounds like a
finding.* The remaining gap belongs to the hardware's 8-bit buffer, to the
renderer's own level choice -- which section 19 already recorded as a choice
-- and to what an envelope can see.

## 26. Direct sound B: one function, two modes, and a register that lies

Section 3 recorded a discrepancy and section 14 repeated it: the initialiser
writes `SOUNDCNT_H = 0x0B0E`, the running machine reads `0x330E`, so
"something enables direct sound B after initialisation" and that something
was never found. **Nothing does.** `scripts/find_direct_sound.py` reads the
whole thing.

### Two modes, one function

`0x08135D7C` takes a buffer in `r0`, a rate index in `r1` and a **mode in
`r2`**, and its first instruction after the prologue is `cmp r2, #1`.

| mode | SOUNDCNT_H | the DMAs |
|---|---|---|
| 1 | `0x0B0E` | DMA 1 to FIFO A |
| **2**, at `0x08135E04` | **`0xBB0E`** | **DMA 1 to FIFO A and DMA 2 to FIFO B, both from the same buffer** |

> Mode 1 is the branch sections 3 and 14 read, and **the game never takes
> it.** One function with a mode argument looked like one initialiser,
> because the first branch was the one the disassembly fell into.

### And the register does not read back what is written

Bits 11 and 15 of `SOUNDCNT_H` are the two FIFO resets, which do not
persist. Patching the literal mode 2 loads and reading the register back:

| written | reads back |
|---|---|
| `0xBB0E` | **`0x330E`** |
| `0x8B0E` | `0x030E` |
| `0xB80E` | `0x300E` |
| `0x880E` | `0x000E` |

> Four written values, four read-backs, each exactly the write less
> `0x8800`. That is the whole of the discrepancy, and `0xBB0E & ~0x8800` is
> `0x330E` on the nose.

### B carries A's bytes, and doubles the level

The two DMAs share one source on **900 of 900** frames. Patching the
literal to unroute one or the other:

| routed | mean level |
|---|---|
| A and B | **1572.2** |
| A only | 786.0 |
| B only | 786.0 |
| neither | **0.0** |

> Routing B as well multiplies the level by **exactly 2.000**, A alone
> equals B alone to the tenth, and unrouting both gives exact silence.
> Direct sound B is a **one-bit volume doubling** -- not stereo, not a
> second group of channels. The renderer's single mono buffer is missing
> nothing, which is worth knowing before anyone goes looking for the other
> half of the sound.

### Three buffers, 176 bytes each

> **Corrected in sections 36 and 37: it is two buffers of one frame of
> samples, reallocated when the rate changes.** The DMA source register
> this paragraph reads is the emulator's own bookkeeping -- it still
> alternates with the driver's per-frame call replaced by `bx lr`. The
> engine holds the pair in its own first two words: `0x03005BB0` and
> `0x03005C60`, 176 bytes each, in the menus at 10,512 Hz, and
> `0x03005BB0` and `0x03005D10`, 352 bytes each, in a race at 21,024 Hz.
> All three addresses here are real buffers; none of them is a third
> buffer. **Section 38 adds the routine and the table**: `0x0813615c`
> reads a nine-entry rate ladder, writes the reload to `TM0CNT_L` and the
> length to `[engine + 0x1BD0]`, and the cap at `[engine + 0x1BC8]` is 4,
> so this game can only ever select index 0 or index 4 -- the two rings
> measured here. **Section 39 corrects what selects between them**: not the
> scene but the **module**. Module 7 runs at 21,024 Hz on the very screen
> that runs module 3 at 10,512, with nothing changed but the one literal of
> section 35, and it is the only module of the nine with eight channels.

The DMA source cycles between IWRAM `0x03005BB0`, `0x03005C60` and
`0x03005D10` -- **176 bytes apart**, the frame's own sample count, which is
now the third independent sighting of that number after the position
arithmetic of section 14 and the rate table of section 4. Section 3's single
`0x03005C60` was one of three.

### And the mixer never overflows

Reading those buffers over 300 frames, in the menus, in the race, and with a
module forced to full gain on every row:

| | |
|---|---|
| samples read | **158,400** |
| at an eight-bit extreme | **0** |
| the loudest peak seen | **36** of 127 |

So section 19's open question -- what the mixer does on overflow -- is moot
for this cartridge: it never gets there, and the render clips where the
engine would not.

> **Answered in section 37 rather than left moot.** The mixing routine ends
> each sample with `strb`, so it cannot clamp: it **wraps**. Poking a gain
> large enough to pass eight bits gives -108, -83, -58, -8 and 41 where the
> arithmetic gives 148, 173, 198, 248 and 297, on 11 of 11 readings.

> **Sharpened in section 36.** The buffer is eight bits wide, but the
> output stage rails at a byte of **64**, not 127, because both FIFOs carry
> the same byte and the clamp is on their sum. The music's peak of 36 is
> still comfortably inside it; four sound effects at the game's own gain,
> which reach 104, are not.

**Still unread:** the mixer's per-channel arithmetic. A constant sample of
`+127` on one channel, with the other silenced, gives buffer values of 17,
8, 4, 1 and 0 for gains 64, 32, 16, 8 and 4. No single shift or divide fits
that -- `127 * gain >> 9` gives 15, 7, 3, 1, 0 -- and it is recorded as five
measured points rather than forced into a formula.

## 27. The mixer's arithmetic, and a level that is no longer a choice

Section 19 recorded the render's level as "a choice, not a measurement" and
section 26 narrowed it without settling it. The mixer's own arithmetic can
be measured, and it turns the choice into a reading.

### The method: choose the sample so the law reads itself

One channel, the other's notes turned into rests, and its sample filled with
a **constant** -- so the buffer the sound DMAs play from holds one number
and there is nothing to disentangle. Then sweep.

> The trick that cracked it: at a sample of **64**, a law of the form
> `(sample * m) >> 6` returns `m` itself. So the buffer value *is* the
> multiplier, read off rather than fitted.

### The law

> **contribution = (sample * gain * 9) >> 12**

| what was swept | points | exact |
|---|---|---|
| sample 1..127 at gain 64 | 10 | **10** |
| gain 1..64 at sample 127 | 12 | 8 |
| nineteen gains against samples 64, 32 and 16 | **57** | **57** |

Seventy-five of seventy-nine readings, and every one of the fine sweep's
fifty-seven. At gain 64 it reduces to `(sample * 9) >> 6`, and the nineteen
multipliers read at sample 64 are exactly `floor(gain * 9 / 64)`: 9, 8, 7,
7, 6, 6, 5, 5, 4, 3, 3, 2, 2, 1, 1, 0, 0, 0, 0.

### Why it is the closest law and not the only one

The four misses are sample 127 at gains 4, 8, 12 and 40, each one unit high.
They are not noise, and no divisor can absorb them:

> For a floor division `sample * gain / D`, sample 127 at gain 8 gives 1, so
> `D` must be above **508**; at gain 64 it gives 17, so `D` must be at most
> **478**. The intervals do not meet.

So the volume curve is **not a plain multiply**, and `× 9 >> 12` is a model
that is exact at full gain and over the whole fine sweep and one unit high
at four low-gain points with a full-scale sample. What the engine does there
instead is **not read**.

> **Read in section 37, and the fit is retired.** The engine scales the
> gain *before* it meets the sample -- `(gain * 36) >> 6` in the menus --
> and only then multiplies and shifts by eight. Two truncations in series,
> the first on the gain alone, which is why no single divisor could fit: the
> two laws agree wherever `gain * 36` is a multiple of 64 and differ by a
> unit where it is not, and gains 4, 8, 12 and 40 are exactly the four
> points where it is not. The renderer now computes what the routine
> computes.

### What the renderer does with it

The renderer now computes what the mixer computes: that contribution per
channel, summed, **clamped to signed bytes as the mixer's buffer is**, and
scaled by **256** -- which is the mixer's own full scale mapped to a 16-bit
WAV, direct sound B's measured doubling (section 26) included as the factor
of two it is.

| | the engine's buffer | the render |
|---|---|---|
| module 3's peak | **26** of 127 | **26** |
| its mean where it sounds | 4.59 | 3.92 |

> The peaks agree exactly, which is the first end-to-end check of the level
> this spec has had: it exercises the step, the pitch, the volume, the
> mixer's arithmetic and the clamp at once. ~~Module 7, at eight channels,
> peaks at 35 against the engine's 26 in the stretch driven, and that is
> recorded rather than explained.~~ **Section 39 explains it: the 26 was a
> race, where the music volume is 32 and where the attract demo hands the
> music back to module 3 after eleven seconds, so two modules' rows were
> keyed together.** Asked for in the menus, the engine peaks at 35 too, and
> the check now covers all nine modules rather than one.

The output is therefore quiet in absolute terms -- the engine uses about a
fifth of its buffer -- and `--amplify` multiplies it for listening, saying
so when it does. **The default is the engine's level.**

### And the headroom that explains the whole thing

At full gain one channel reaches `127 * 9 / 64` = **17** of the buffer's 127.
Eight channels at full gain would reach 136, just past it. So the engine's
own arithmetic leaves room for about seven channels at full volume, which is
why section 26 found it never saturating: its modules never ask for that.

## 28. Each sample's own rate, and the music's tuning

The sample manifest has carried "each sample's authored rate" as unknown
since the samples were cut, and wrote every WAV at 8363 Hz -- ProTracker's
convention for C-2, imposed rather than read.

### There is nothing to read

**The cartridge stores no authored rate.** The instrument record of section
15 carries a **rung offset** instead, `semi * 8 + fine / 16`, an eighth of a
semitone each. That is the same information in another coordinate: a sample
recorded faster is given a positive offset so it plays faster. Looking for a
rate field was looking for something the format does not have.

A rung offset needs one absolute reference to become a rate, and that
reference is not in the cartridge either. It is in the music.

### The music is in tune at A = 440

For a periodic sample of period *P* bytes played at rate *R*, the sounding
pitch is *R / P*, and *R* comes from the pitch chain -- the tag, bit 7, and
the slot's rung offset. So measure *P* by autocorrelation, interpolated to
hundredths of a byte, and compute the pitch of every note the cartridge
writes:

| slot | the notes written for it | cents off |
|---|---|---|
| 79 | D1, E1, G1, A1, D2 | **-4.1 to -3.6** |
| 49 | D2, C3, D3, E3, F3, G3 | **+14.3 to +14.6** |
| 87 | D4, D#4, E4, G4, A4, A#4, B4, D5, E5 | **+2.5 to +2.9** |

> **31 of 31** pairs land within half a semitone of a **named** note, and
> within one sample the offset is constant to within **half a cent** --
> spreads of 0.35, 0.48 and 0.42 across six, five and nine notes.

That constancy is the whole argument. A detuned instrument would wander
between its own notes; a wrong pitch chain would scatter them. An offset
that is the same for all nine notes of a sample, to a third of a cent, can
only be the residue of measuring *P* from a waveform -- and it confirms the
pitch chain of sections 11, 16 and 22 in absolute musical terms, which no
step measurement could.

| reference swept | 430 | 435 | **440** | 445 | 450 |
|---|---|---|---|---|---|
| mean cents off | 40.5 | 25.8 | **8.2** | 14.4 | 32.9 |

### So the rate to write is the engine's own

`extract_audio_samples.py` now writes each sample at the rate the engine
plays it at for the note the music most often writes for it: between
**6,588 and 20,919 Hz**, median **10,458**. Five slots -- 29, 30, 53, 80 and
84 -- have no note written anywhere in the cartridge and fall back to the
reference tag, which the manifest records per sample along with the rate and
why it was chosen. The manifest's `not_known` list is now empty, and
`--rate` still forces one rate for everything if that is wanted.

> The old 8363 Hz was not merely arbitrary: it was 20 per cent below the
> median and off by an octave and a half at the extremes. Every sample
> previously came out of this project at the wrong pitch.

## 29. The effect directory: a complete bank, and a pointer read in the wrong object

Section 25 closed the sound-effect side with a null directory pointer and
the conclusion that nothing sounds. The conclusion holds. The pointer does
not: the bank is **complete, extractable and 231 KiB long**, and it has
been sitting in the first quarter-megabyte of the cartridge the whole time.
`scripts/find_sound_effects.py` now reads it, and `--output DIR` writes the
sounds out.

### The misreading, first, because it is the transferable part

The entry's record lookup is

```
r3 = [0x030065D0]           ; the ENGINE object
r0 = 0xDD << 5              ; = 0x1BA0, built, not pooled
r1 = [r3 + r0]              ; the directory
r5 = r1 + id * 24           ; the record
```

and the engine's own initialiser ends with `[0x030065DC] = engine + 0x5C`.
So the player every other section of this spec uses is the `+0x5C` member of
the object the directory lives in, and reading `player + 0x1BA0` reads
`engine + 0x1BFC` -- a different field, which happens to be zero.

Two separate things made that easy to get wrong, and both are worth naming:

* **the constant is not in a literal pool.** `0x1BA0` is assembled as
  `movs rd, #0xDD; lsls rd, rd, #5`, so a ROM search for the word finds
  nothing and the field looks unwritten. The same trick already hid the
  mixer's multiplier in section 27. Searching for the idiom finds **three**
  users: the loader and the two entries.
* **the base was taken from the surrounding prose rather than the
  instruction.** The id count really does come through `0x030065D0` and the
  channel count really does come through `0x030065DC`; a reading that has
  both in hand will reach for the nearer one.

*A pointer read as null is a claim about an address, and the address has to
be read from the instruction that uses it, not from the field beside it.*

### The bank is one self-describing blob, and the game hands over its address in the open

The loader at `0x081366B0` is called once, from the engine's initialiser,
with whatever sits at `+0x14` of the configuration struct the game fills in
at `0x03006060`:

```
[0x03006060 + 0x10] = 0x080431FC      ; the music's instrument table
[0x03006060 + 0x14] = 0x08000210      ; the effect bank
```

and the loader does nothing but divide the blob into three:

```
ldm r0!, {r2}                         ; the count
[engine + 0x1BB8] = r2                ; 30 sound ids
[engine + 0x1BA0] = r0                ; the directory, just past the count
[engine + 0x1BA4] = r0 + r2 * 24      ; the waveform, just past the records
```

| | |
|---|---|
| the count | ROM `0x08000210` = **30** |
| the directory | ROM `0x08000214`, 30 records of 24 bytes |
| the waveform | ROM `0x080004E4` to `0x0803A2C6`, **237,027 bytes** |

Read off the running machine, in the menus and in the race alike,
`[engine + 0x1BA0]` is `0x08000214` and `[engine + 0x1BA4]` is `0x080004E4`.
The id count `30` that section 25 already measured is the first word of that
same blob -- which is to say section 25 was reading the bank's own header
and calling the bank absent.

### The record, nine fields, from two readers that agree

The entry at `0x08137514` and a second entry at `0x081372F4` -- a voice
allocator with a priority halfword at channel `+0x90`, **called from
nowhere** -- read the record identically, offset for offset:

| field | | what the engine does with it |
|---|---|---|
| `+0x00` | u32 | the sample's offset from `[engine + 0x1BA4]`; to channel `+0x00` |
| `+0x04` | u32 | the length in bytes; channel `+0x0C` = length `<< 12` |
| `+0x08` | u16 | written to channel `+0x44` and overwritten with zero two instructions later -- dead in both readers |
| `+0x0A` | u16 | **read by nobody**, and **64** in all thirty: the engine's own full volume, written by a tool and ignored by the runtime |
| `+0x0C` | u16 | the loop start, in bytes; to channel `+0x10` |
| `+0x0E` | u16 | the loop's **length**, in bytes from its start (section 85); channel `+0x14` = it `<< 12`; zero means no loop |
| `+0x10` | u32 | **the sample's own rate, in hertz** |
| `+0x14` | u8 | a flag; when set, the end word is `length * 2 - 0x40` instead |
| `+0x15` | 3 | zero in all thirty |

> **Both doubtful rows are measured in section 30, by forcing the record.**
> `+0x0A` changed from 64 to 7 leaves the capture **bit-identical**, so
> "read by nobody" is a measurement now, not a reading of the
> disassembly. `+0x14` forced to 1 takes the other path and the channel
> shows it: `+0x28` the source, `+0x2C` set to `-1`, and the end word
> `length * 2 - 0x40` -- two samples to the byte less a 0x40 header, a
> four-bit form this cartridge never uses.

The rate becomes the step by one division, `(rate << 12) / [engine + 0x48]`,
so a sound recorded at the mixer's own 10,512 Hz plays at step `0x1000` --
exactly 1.0, one byte per output sample. **24 of the 30 are recorded at
precisely that rate**, which is its own small confirmation that `+0x10` is a
rate and not an index.

And note what that means against section 28: **this bank stores an authored
rate in hertz, and the music's instrument table does not.** The same engine,
two banks, two ways of saying where the pitch comes from -- the effects name
a frequency, the instruments name a transposition in rungs. *When one bank
of a format lacks a field, the other bank of the same format is the place to
look for what replaces it.*

### That the waveform is waveform

Three things, and the second could not happen by accident:

1. the thirty offsets **chain with no gap and no overlap** across all 30
   records, 237,027 bytes;
2. the last byte of waveform is `0x0803A2C6` and **the first of the nine
   modules begins at `0x0803A2C8`** -- one pad byte later. A span read wrong
   by any amount would not land there. The cartridge's audio is one
   unbroken run: the effect waveform, the nine modules to `0x08042AE4`, the
   instrument table at `0x080431FC`, then the music's samples;
3. of the eighteen records that do not loop, **eighteen** end with their
   last 64 bytes below a quarter of their own body level. The same eighteen
   lengths taken from the game's code manage **none**. A recorded sound has
   decayed by its end; a span of code has not.

### The thirty sounds

| | |
|---|---|
| sounds extracted | **26** WAVs, at the rate each record names |
| placeholders | ids **0, 17, 18, 19**, one byte long each |
| rates | 7,000, 8,000, 10,512 and 15,282 Hz |
| looping | ids **10, 16, 20, 21, 26, 27, 28, 29** |
| looping over the whole sample | 20, 21, 27, 28, 29 -- the four at 7,000 and 8,000 Hz among them |
| an inner loop | 10 (`0..14911` of 14,912), 16 (`4615..13247` of 17,862), 26 (`7293..10367` of 17,660) |

Id 0 is the one the channel table rejects, and it is also one byte long: the
two readings agree on it being nothing.

### What the waveforms are, measured rather than named

The strongest periodicity in a 2,048-byte window a quarter of the way into
each sound, with the lag bounded to 16..400 bytes, separates the bank
cleanly in two. **Eighteen of the twenty-six** score below 0.5 -- impacts,
skids, whooshes, nothing sustained. **Eight are pitched**, and four of those
are the same thing:

| id | rate | loop | period | fundamental | score |
|---|---|---|---|---|---|
| 20 | 7,000 Hz | whole | 113 B | **61.9 Hz** | 0.85 |
| 27 | 7,000 Hz | whole | 113 B | **61.9 Hz** | 0.82 |
| 21 | 8,000 Hz | whole | 128 B | **62.5 Hz** | 0.57 |
| 28 | 8,000 Hz | whole | 128 B | **62.5 Hz** | 0.80 |
| 16 | 10,512 Hz | 4615..13247 | 20 B | 525.6 Hz | 0.58 |
| 26 | 10,512 Hz | 7293..10367 | 19 B | 553.3 Hz | 0.63 |
| 14 | 15,282 Hz | -- | 30 B | 509.4 Hz | 0.89 |
| 13 | 10,512 Hz | -- | 29 B | 362.5 Hz | 0.51 |

The last two are one-shots, not loops: id 14 is the most strongly periodic
sound in the bank and only 3,883 bytes long, and id 13, at 0.51, sits on the
threshold and should be read as borderline rather than as a tone.

Four sounds that loop over their whole length and hold a steady tone near
**62 Hz** are what an engine note looks like, and the four come as **two
pairs at two rates** -- 20 with 27, 21 with 28 -- each pair sharing its
fundamental to the tenth of a hertz while sharing **none of its bytes**: of
the overlapping length, 0.9 per cent of bytes are equal, which is chance.
Two takes of the same note, not one sample duplicated. All twenty-six
waveforms are distinct; the bank has no duplicates at all.

That is as far as the measurement goes. Nothing in the cartridge names these
sounds, the dispatcher never runs, and the event-to-id chain is switched
off, so *which* sound is which event is **not** established here -- only
that four of them are a sustained low tone and eighteen are not pitched at
all.

### And it still does not sound -- now for a sharper reason

Section 25's proof was that silencing every note of every module leaves a
bit-exact silence. That proof never depended on the directory, so it stands.
This section adds a second, aimed at the path rather than the output:

> Patch the dispatcher so that **every one of its 342 call sites** asks for
> the same sound, at the gain the dispatcher itself would compute. Run the
> same walk. The capture is **bit-identical** to the shipped one, all
> 987,524 samples of it.

If any of those 342 sites were reached, forcing the id would have changed
something. So the dispatcher is **never called**, and the silence is not a
missing bank, not a zero level -- the level reads **8**, which would give an
ordinary effect a gain of 72 -- and not a rejected channel. The game simply
never asks.

> **Wrong, corrected in section 102**: the game asks for its effects and they are heard. The race
> captured here was the one of the title's film, which asks for none.

### What five injections could not do

Making the engine sound one of these was tried five ways and none produced a
sample. The obstacle is worth recording precisely, because it is the next
experiment's starting point:

| where the sound was asked for | what happened |
|---|---|
| every dispatcher call site | the capture does not change: the dispatcher is never called |
| in place of the music request `0x080FCE90` | the walk never reaches a race, so the channels never exist |
| after the engine's initialiser, `0x080FCEF0` | the initialiser has not reserved the channels yet |
| at the request's last instruction, `0x080FD000` | still one frame too early |
| at the top of the request, every call | breaks the request; the engine goes silent |

The reason is a one-frame gap, and it was measured: asking for module 7
**re-initialises the whole engine** with a second configuration -- the same
effect bank, four effect channels -- and the channels themselves
(`first = 8`, `count = 4`) appear on the **next** frame, set by the
engine's own tick, not by the request. Every hook above runs before that
tick. **The next discriminating experiment is to hook the engine's per-frame
update, after the reservation, and ask there.** Until then: the bank is
read, the records are extracted, and whether this engine can be made to
sound one of them in this cartridge is unmeasured.

> **Done, in section 30.** The experiment named above is the sixth
> injection and it works: an effect from this bank sounds, and the record's
> fields were then measured through the sound it makes. The last sentence of
> this subsection is **withdrawn** -- it is measured now. Everything else
> in this section stands, including the 342 forced call sites: the engine can
> be made to sound an effect, and the game still never asks for one.

## 30. The engine's tick, and the first effect this cartridge has sounded

Five injections failed for one reason, and naming it exactly is what made
the sixth work. The failure was never the bank, the gain or the channel
record. It was that **the driver has one per-frame entry and every hook was
on the wrong side of it**.

### The tick, and the only place the game calls it

The game's per-frame routine at `0x080FC2D8` bumps three counters and then
makes a single call into the sound driver:

```
0x080FC300   ldr r1, =0x03000054     ; the frame counter
0x080FC302   ldr r0, [r1]
0x080FC304   adds r0, #1
0x080FC306   str r0, [r1]
0x080FC310   bl 0x0813629C           ; the driver's tick
```

`0x0813629C` is the **tick**, and it has exactly **one caller** in the whole
ROM, this one. Its first three acts are three calls: `0x0813615C`, then
`0x08135F74` and `0x08135FF0` -- the two module-open paths. Each of those
calls the same function, and that function is where the effect channels come
from.

### The reserver, and a capacity that belongs to the music

`0x08136578` first checks the module's own magic -- the two words
`'GBAM'` and `'OD30'` compared against `0x4D414247` and `0x3033444F`, which
is where the engine's name comes from -- and then reserves:

```
first  = [module + 0x28]                     capped at 12
count  = 12 - first                          capped at [engine + 0x1BC4]
total  = first + count
```

written to `[player + 0x0B94]`, `[player + 0x0B98]` and `[player + 0x0B9C]`,
the three words the entry at `0x08137514` bounds its channel argument
against. `[module + 0x28]` is the module's **music** channel count, the same
field the renderer reads as `AT_CHANNELS`. So the effect subsystem's
capacity is not a constant of the engine at all:

> **However many of the twelve channels the current module does not use is
> what the effects get, up to four.**

That is predictable from the cartridge alone, and it matches the machine:

| module | music channels | first effect channel | effect channels |
|---|---|---|---|
| 0 | 2 | 2 | 4 (10 free, capped) |
| 1 | 2 | 2 | 4 (10 free, capped) |
| 2 | 1 | 1 | 4 (11 free, capped) |
| 3 | 2 | 2 | 4 (10 free, capped) |
| 4 | 2 | 2 | 4 (10 free, capped) |
| 5 | 2 | 2 | 4 (10 free, capped) |
| 6 | 2 | 2 | 4 (10 free, capped) |
| 7 | 8 | 8 | **4 (exactly 4 free)** |
| 8 | 1 | 1 | 4 (11 free, capped) |

`[engine + 0x1BC4]` reads **4** in both scenes, so module 7 -- the race, the
only module that uses eight channels -- is the one module whose own layout
and the engine's cap agree. The live reading in a race is `first = 8`,
`count = 4`, `total = 12`: the prediction, exactly.

### The one-frame gap, measured a second time, in another scene

Section 29 measured the gap in the race. The attract sequence shows it
again, and more legibly, because the module there starts from nothing:

| frame counter | module index | first | count |
|---|---|---|---|
| 1394 | -1 | 0 | 0 |
| **1396** | **3** | 0 | 0 |
| **1397** | 3 | **2** | **4** |
| 1403 | 3 | 2 | 4, and id 14 is on channel 2 at gain 72 |

The index is written on 1396 by the request; the channels exist on 1397,
written by the tick. One frame, every time. And at 1394, with no module at
all, `count` is **0** -- so an effect cannot sound when no music is playing,
because the entry bounds the channel against a count of zero and returns
`-4`. The subsystem's existence is a consequence of the music.

### The sixth injection: wrap the one call, and ask after it

```
0x080FC310   bl 0x0813629C   ->   bl trampoline

    push {lr}
    bl   0x0813629C          ; the tick, run exactly as before
    ldr  r0, =0x03000054     ; the game's own frame counter
    ldr  r0, [r0]
    ldr  r1, =frame
    cmp  r0, r1
    bne  done
    movs r0, #id
    movs r1, #0              ; no rate override: use the record's own
    movs r2, #channel
    movs r3, #72             ; the gain the dispatcher would have computed
    bl   0x08137514          ; the entry
  done:
    pop  {r0}
    bx   r0
```

Ten instructions, no RAM gate, and the frame is named by a number baked into
the patch, so the injection is a single shot at a frame chosen from outside
and the game's own timing is otherwise untouched.

**The control matters here and it is not the shipped ROM.** The trampoline
costs ten instructions of ROM every frame and the sound DMAs are
cycle-sensitive, so a capture taken with the hook in place is not comparable
with a capture taken without it. The control is **the same hook asking on
frame `0x7FFFFFFF`**, which never arrives. Everything below is measured
against that.

### What the sound says about the record

With the hook in place, in a race, asking for id 29 on frame 1673: channel 8
carries id 29 for all 591 frames that follow, at gain 72, its position
advancing through 591 distinct values, and the capture's mean level goes from
**966.8 to 2679.4**. It sounds, it loops, and it does not stop.

Then the record's own fields, each one read back out of the sound:

| the record says | the channel got | exact? |
|---|---|---|
| id 29 starts at `0x08037447` | `+0x00` = `0x08037447` | yes |
| id 16 starts at `0x0801C2BC` | `+0x00` = `0x0801C2BC` | yes |
| id 14 starts at `0x08019D7F` | `+0x00` = `0x08019D7F` | yes |
| id 29 is 11,904 bytes | `+0x0C` = 48,758,784 = 11904 << 12 | yes |
| id 16 is 17,862 bytes | `+0x0C` = 73,162,752 = 17862 << 12 | yes |
| id 14 is 3,883 bytes | `+0x0C` = 15,904,768 = 3883 << 12 | yes |
| id 14 is authored at 15,282 Hz | `+0x08` = 2,977 = (15282 << 12) / 21024 | yes |
| id 29 is authored at 10,512 Hz | `+0x08` = 2,048 = (10512 << 12) / 21024 | yes |
| id 27 is authored at 7,000 Hz | `+0x08` = 1,363 = (7000 << 12) / 21024 | yes |

The divisor is `[engine + 0x48]`, and **it reads 21,024 in a race against
10,512 in the menus** -- the observation section 29 recorded and could not
place. It belongs here: the step compensates for it, so a record authored at
the menus' own rate plays at its authored pitch in a race as well, at half a
sample per output sample instead of one.

And then the two measurements that leave the channel record behind and look
only at what came out of the speaker, by subtracting the control capture
sample by sample:

| sound | the record states | the difference measures | apart by |
|---|---|---|---|
| id 3, one shot | 11,120 / 10,512 = 1.0578 s | 1.0666 s | +577 samples |
| id 14, one shot | 3,883 / 15,282 = 0.2541 s | 0.2682 s | +923 samples |
| id 14, pitch | 509.4 Hz from its bytes | **512.0 Hz**, score 0.823 | 0.5 % |
| id 27, pitch | 61.9 Hz from its bytes | **61.7 Hz**, score 0.772 | 0.3 % |

One frame at this capture's 65,536 Hz is 1,097 samples, so **both durations
are right to within one frame** -- the mixer renders a frame's block at a
time and the sound ends inside the last one. The two pitches are the
cartridge's own bytes, measured by autocorrelation on the ROM in section 29
and measured again in the emulator's output here, by two programs that share
no code. That is the strongest link in this whole document between a byte in
the cartridge and a sound: the directory's offset, length and rate fields
predict where a sound starts, how long it lasts and what pitch it holds, and
all three come back out of the hardware.

### The flag at `+0x14`, and a field that is dead

Two of section 29's open questions close by forcing the record instead of
the code.

**`+0x0A`, which holds 64 in all thirty records and which no instruction
reads.** Change it to 7 in the cartridge and ask for that sound: the capture
is **bit-identical** to the run with the record untouched. A field written by
the authoring tool and ignored by the runtime, now measured rather than
inferred.

**The flag at `+0x14`, zero in all thirty records.** Force it to 1 on one
record and the entry takes its other path, and the channel shows it:
`+0x28` holds the source address and `+0x2C` holds `-1`, two words the
unflagged path never writes at all, and `+0x0C` becomes `length * 2 - 0x40`
instead of `length << 12`. The capture differs. What the flag *means* follows
from that arithmetic rather than from a decode: **two samples to the byte,
less a 0x40 header**, with decoder state in `+0x20`, `+0x24`, `+0x28` and
`+0x2C` -- a four-bit compressed sample.

> **Half of that is wrong, and section 47 says which half.** The end word's
> arithmetic stands. The four fields are not decoder state in this build:
> nothing reads them, nothing reads the flag's own copy at `+0x7C` either,
> and poking all five full of garbage every frame leaves the capture
> bit-identical while restoring just the end word makes the flagged run
> identical to the unflagged one. What the hunt for their reader did turn up
> is a **second mixer**, 1,004 bytes the BIOS unpacks when
> `[config + 0x18]` is 1.

The sound all but vanishes when the
flag is forced, because an end word 2,065 times smaller is reached at once,
which is what a plain PCM record forced through a decoder's bounds should do.
**No record in this cartridge sets it**, so nothing here decodes a compressed
sample and the codec itself is unread. The engine supports a form this game
does not use.

### It sounds, and the game still never asks

> **Wrong, corrected in section 102**: the game asks for its effects and they are heard. The race
> captured here was the one of the title's film, which asks for none.

Nothing above weakens section 25 or 29. The dispatcher's 342 call sites,
forced to ask for the same sound, still leave the capture bit-identical;
silencing all 4,102 note triples still leaves 0 non-zero samples. What
changes is the character of the silence:

> It is not a subsystem that cannot work. It is a complete, working
> subsystem that is never called. Ask it once, from outside, one frame after
> the music starts, and it plays the sound the cartridge describes, at the
> pitch and for the length the cartridge states.

### Limits of this section

- The sound was produced by a patched ROM in an emulator. Nothing in the
  shipped cartridge reaches this code, so this is the engine's capability,
  not the game's behaviour.
- Everything was asked at gain 72 on the first effect channel. Mixing
  several effects at once, the priority halfword at `+0x90` the uncalled
  allocator writes, and gains other than 72 are unmeasured. **The first two
  are measured in section 31**; gains other than 72 still are not.
- The flag's meaning is arithmetic plus two decoder-shaped fields, not a
  decoded sample. Calling it four-bit is an inference; what is measured is
  the end word, the two fields, and that the capture changes.
- The capacity table is computed from the nine module headers and confirmed
  live for module 3 and module 7. The other seven are prediction.
- `[engine + 0x1BC4]` reads 4 in both scenes. **Read in section 34**: it is
  an argument of the engine's initialiser, `r2`, which the game sets to 4 at
  `0x080FCD66`; whether it is ever anything else in another build is
  unknown.

## 31. Four at once, and the allocator nobody calls

Section 30 asked for one sound on one channel. This section uses the same
hook to fill the subsystem: all four channels at the gain the dispatcher
would have computed, and the second entry -- the voice allocator that
chooses the channel itself and that nothing in this cartridge calls.

### The allocator's arguments, and its passes

`0x081372F4` takes the entry's arguments with one substitution: `r0` the
sound id, bounded against the thirty at `[engine + 0x1BB8]`; `r1` a rate
override, 0 meaning the record's own; **`r2` a priority** where the entry
took a channel; `r3` the gain. The priority is a **signed halfword at
channel `+0x90`**, and the allocator reads and writes it in three passes:

| pass | what it looks for |
|---|---|
| 1 | a **free** channel: end word `<= 2`, so finished, or gain 0, so silent. It marks those by ORing `0xFFFF` into `+0x90` and takes the first that reads `-1` |
| 2 | a channel whose priority is **strictly lower** than the one asked for |
| 3 | among channels neither locked at `0x7FFF` nor looping (`+0x14 != 0`), the one whose **position is furthest along** |
| — | otherwise `-1`, and nothing sounds |

Five predictions were written from that reading before any of them was run.
Four held:

| asked for | predicted | measured |
|---|---|---|
| one ask, priority 100 | channel 8 | channel 8, `+0x90` = 100 |
| four asks on one frame | 8, 9, 10, 11 in order | 8, 9, 10, 11 in order |
| a fifth at priority 50 over four at 100 | refused | refused |
| a fifth at priority 200 over four at 100 | steals a channel | steals channel 8 at frame 1733, `+0x90` = 200, and the sound it displaced had held the channel for exactly the 60 frames between |
| a fifth at `0x7FFF` over four at `0x7FFF` | refused: nothing is strictly lower and pass 3 skips `0x7FFF` by name | refused |

### The prediction that failed, and why

The fifth was: **four one-shots** started ten frames apart at priority 100,
then a sound at priority 50. Pass 2 can find nothing lower, but pass 3
should apply -- these sounds do not loop, so nothing is skipped -- and it
should take the channel furthest along, the one started first. It was
**refused**.

Re-reading the pass explains it, and the explanation is a defect in the
engine:

```
0x081373F6   adds r5, r1, #0        ; r5 = first
...                                 ; the loop runs while r5 < total
0x08137424   blt  0x08137402
0x08137426   movs r2, #1
0x08137428   rsbs r2, r2, #0
0x0813742A   cmp  r7, r2            ; did the pass choose a channel?
0x0813742C   bne  0x08137430        ; yes
0x08137430   ...                    ; r4 = that channel
0x0813743C   ldr  r6, =0x0B9C
0x08137440   ldr  r0, [r0]          ; r0 = the channel total
0x08137442   cmp  r5, r0            ; r5 is the loop counter, left at total
0x08137444   bne  0x08137448        ; never taken
0x08137446   b    0x08137314        ; return -1
```

The loop it has just finished leaves `r5` equal to the total by
construction, so the compare at `0x08137442` always matches and the choice
is thrown away. **Pass 3 computes its victim and then discards it.** The
allocator this engine ships has three passes on paper and two that can
fire: a free channel, or a lower-priority one, and otherwise nothing. The
run is what showed it; the disassembly is what explains it.

The C source agrees (decompilation log, two-hundred-and-eleventh batch):
`Effects_PlayUnused` in `src/game/sound_play.c` compiles to these bytes
with the same test after the third pass, the index compared with the
channel total, and nothing setting the index to the channel found.

> The order matters for the record: the prediction was made first, it
> failed, and the code was then re-read. Had the run been done without a
> prediction, "refused" would have looked like one more thing the
> subsystem cannot do.

### Four at once, and where to measure addition

All four channels take their sound on the same frame, each at gain 72, each
advancing its own position. The question is whether the mixer adds them,
and the first attempt to answer it measured the wrong thing.

Measured on the **resampled capture**, subtracting the control: the
four-way mix differs from the sum of the four single contributions on
**0.85 per cent** of samples, and at two channels on **0.37** -- roughly
proportional to the number of channels sounding. The disagreements come in
**912 unbroken bursts** averaging 6.1 samples, where one of the mixer's own
output bytes spans 6.2 samples of the capture. Only 431 of 5,590 are within
one buffer unit, so it is not rounding; and the engine's buffer never
reaches a rail, so it is not saturation.

Measured in **the engine's own signed-byte buffer** -- `0x03005BB0`,
`0x03005C60` and `0x03005D10`, 176 bytes a frame each -- the answer is
clean:

| | |
|---|---|
| buffer bytes compared | **211,200** |
| four-way mix against the sum of four contributions | **0 bytes differ** |
| the same at two channels | **0 bytes differ** |
| the buffer's peak with four effects at gain 72 | **104** of 127 |
| bytes sitting on a rail | **0** |

> **The mixer adds its channels exactly, byte for byte**, at two channels
> and at the full four, and at the gain the game itself would have used it
> would still have had 23 of its 127 units in hand.

> **The last clause is wrong, and section 36 says why.** The output rails
> at a byte of 64, so a peak of 104 has nothing in hand at all: 0.43 per
> cent of those bytes are clipped on the way out.

So the whole capture residual is **downstream of the mixer**: in how those
bytes reach the output, not in the arithmetic that produced them. The
obvious candidate is the sound DMA reading the buffer the mixer is writing,
which would explain both the one-byte width and the proportionality to the
number of channels, but that is an inference -- what is measured is that the
mixer's own bytes agree exactly and the resampled output does not.

> **Measured in section 36, and that candidate is refuted.** The mixer
> writes the half of the ring the DMA is not playing, every frame, which a
> sentinel and the mixer's own footprint both show. The residual is two
> things instead: the clipping above, and a floor of delivery jitter that
> **one extra turn of a two-instruction loop** is enough to produce.

### Limits of this section

- Two identical runs of the same patched ROM gave bit-identical captures,
  so none of the above is emulator noise. It is still an emulator.
- ~~The capture residual's mechanism is not established. The next
  discriminating experiment is to watch the DMA's source register against
  the buffer the mixer is filling, within a frame.~~ **Done in section
  37**, and the register turned out to be the emulator's rather than the
  game's. The mechanism is the output's rail at a byte of 64 plus
  cycle-driven delivery jitter.
- Every ask used gain 72 and no rate override. Priorities were tried at 50,
  100, 200 and `0x7FFF` only, and the allocator was never asked for more
  sounds than there are channels in one frame.
- ~~Pass 1's "free" test was exercised only on channels that had never
  sounded. A channel whose sound has genuinely finished -- end word `<= 2`
  -- was not tested separately from one whose gain is zero.~~ **Tested in
  section 87**: of twelve allocator calls, all twelve landed on the channel
  the predicate names, and **three** were decided by the end word alone
  with the gain still at 72 -- two at an end word of 0, one of them in
  shipped data with no patch at all, and one at the bound's own value 2.

## 32. The pitch chain, read instead of fitted, and what `fine` does in between

Sections 11, 16, 22, 23 and 28 all rest on a **rung** -- an eighth of a
semitone -- and on a slot's offset being `semi * 8 + fine / 16` rungs. That
model was fitted: it is exact on every measurement taken, but this
cartridge only ever writes `fine` as 0, 16, 48 or 112, so nothing bounded
the field between those. This section reads the arithmetic instead.

### Two routines, and the one this game takes

The note-start routine at `0x08137CE0` has three ways out, chosen by
`[player + 0x04]`:

| `[player + 0x04]` | what happens |
|---|---|
| non-zero, with no slide and no fine | the step is a straight lookup in a word table at `[engine + 0x28]`, 488 entries, one a rung |
| non-zero otherwise | the Amiga clock `0x006C3E1D` divided by twice a period from the halfword table at `[engine + 0x2C]`, indexed by `note + fine` |
| **zero** | `0x08135CC8`, and this is what the gate reads in both scenes |

The first two are worth recording because they are the engine's other
modes, and because the step tables are per mixer rate -- `0x081389C0` for
the menus' 10,512 Hz and `0x0813C6C0` for the race's 21,024 -- each 488
words doubling every 96 entries. But neither is this game's path.

> Read properly in section 46: there are **nine** such tables, one per rate
> on the ladder, and each is the divide precomputed -- exact on 4,392 of
> 4,392 entries. "Doubling every 96" is true as pitch and not as integers:
> the entries are rounded, and 119 of 392 double exactly at 21,024 Hz with
> 253 within one unit.

### The arithmetic, in full

`0x08135CC8` computes an index and **writes it back over the note** at
channel `+0x46`:

```
index = 7616 - 64 * (note + semi - 2) - (fine >> 1)
```

`semi` is channel `+0x3C`, from the instrument record's `+0x0A`; `fine` is
channel `+0x44`, from the record's `+0x02`. It then adds the two excursions
at `+0x80` and `+0x84` -- **the slide and the vibrato**, in that order,
as their values showed in section 41 -- and calls `0x08135C84`:

```
n      = 7680 - index
octave = n / 768,  rem = n % 768
rate   = (table[rem] << 2) >> (7 - octave)
step   = (rate << 12) / [engine + 0x48]
```

The table is at ROM `0x08756EAC`: **768 halfwords, one octave of rates**,
16,726 Hz rising monotonically to 33,421 -- 1.9981 times the first, which is
the integer table's rounding of a doubling.

> So the engine's pitch unit is a **sixty-fourth of a semitone**. 768 to an
> octave, 64 to a semitone, **eight to a rung** -- and eighths of a rung is
> exactly the unit section 23 measured the vibrato in. The whole ladder is
> one octave of rates plus a shift, not a 488-entry table and not a
> logarithm.

The index counts **downward**: `7680 - index`, so a larger index is a lower
pitch, which is why the field reads like a period even though the table
holds rates.

### What `fine` does between the multiples of sixteen

It enters as `fine >> 1`, in sixty-fourths of a semitone. So **one fine unit
is a sixteenth of a rung**, the field is **linear** with no special
behaviour at multiples of sixteen, and the only quantisation is the shift:
an odd value truncates down by a sixteenth of a rung.

Measured by adding a delta to every instrument's `+0x02`, running the same
walk and reading the index and the step off the machine:

| delta | the index moved by | `-(fine >> 1)` predicts |
|---|---|---|
| +1 | 0 | 0 |
| +2 | -1 | -1 |
| +3 | -1 | -1 |
| +7 | -3 | -3 |
| +8 | -4 | -4 |
| +15 | -7 | -7 |
| +16 | **-8** | -8 |
| +17 | -8 | -8 |
| +24 | -12 | -12 |
| +31 | -15 | -15 |
| +32 | **-16** | -16 |

Twelve deltas, every movement exact, and the whole chain -- index, octave,
remainder, table, two shifts and a divide -- reproduced the channel's step
on **72 of 72** readings across six channels.

> `+16` moving the index by exactly 8, an eighth of 64, is the clean
> statement of "sixteen units to a rung". `+8` moving it by 4 and `+2` by 1
> is what the four authored values could never have shown.

> **Implemented in section 40**, where one thing left implicit here had to
> be read: the `note` the index is built from is the channel's note field,
> which is **twice the tag** plus bit 7's odd semitone, because a tag moves
> two semitones. With that, this chain reproduces every step the engine was
> seen to use in all nine modules -- 100 of 100 -- and the renderer uses it
> for a note's own step.

### So the rung model stands here, and only here

`semi * 8 + fine / 16` rungs is **exact for all 89 non-empty slots of this
cartridge**, whose fine values are 0, 16, 48 and 112. It would differ from
the engine for **fourteen of the fifteen** values between two multiples of
sixteen. The renderer is therefore right for this game and would be wrong
for a module that tuned an instrument more finely -- which is the useful
thing to know about a fitted model, and could not be said before.

### Limits of this section

- The sweep moved **every** instrument's fine field by the same delta, so
  what is measured is the field's effect, not one slot's. The index was read
  on six channels and two distinct slots.
- The two paths the gate does not select are read from the disassembly and
  were never executed: `[player + 0x04]` read 0 in both scenes.
- `semi` was swept too, after this section was first written: adding 1 and
  2 to every instrument's `+0x0A` moved the index by **exactly -64 and
  -128**, and the chain reproduced the step on **18 of 18** readings. So the
  formula has no unswept term left, and a unit of `semi` is a whole
  semitone against `fine`'s sixteenth of a rung.
- The excursions at `+0x80` and `+0x84` were 0 in every reading here, so
  the chain is verified without them; section 23 measures the vibrato
  separately.
- An octave of index is a shift of the same table entry, so the rate
  doubles only **to within one hertz**: the entry has been truncated once
  already, and `x >> k` against `x >> (k - 1)` differs by the bit that fell
  off. At index 4000 the two readings are 28,952 and 28,953.

## 33. One word, two modes: the second vibrato is not a dead path

Section 23 found two vibrato routines and said "a flag reached through
`0x030065DC` chooses between them", read 0, and left the second
unmeasured. Section 32 found a gate at `[player + 0x04]` choosing between
three pitch paths, read 0, and left two of them unexecuted. **They are the
same word**, and it selects the engine's whole mode.

```
0x0813786C   ldr r0, =0x030065DC
0x0813786E   ldr r0, [r0]
0x08137870   ldr r0, [r0, #4]
0x08137872   cmp r0, #0
0x08137874   beq 0x081378AC        ; mode A, and this is the branch taken
```

### The two modes, side by side

| | **mode A**, `[player + 0x04] == 0` -- this cartridge | **mode B**, non-zero |
|---|---|---|
| the pitch | `0x08135CC8`: an index in sixty-fourths of a semitone, one octave of rates at `0x08756EAC` plus a shift | a period table at `[engine + 0x2C]` indexed by `note + fine`, the Amiga clock `0x006C3E1D` over twice the period |
| the vibrato | `0x081378AC`: `(phase >> 2) & 0x1F`, `>> 5`, a sign flip at phase 32, writes `+0x84`, then recomputes the step | `0x08137876`: the whole six-bit phase, `>> 7`, no sign flip, writes `+0x54`, recomputes nothing |
| what the pitch adds | `+0x80` and `+0x84` | `+0x5E`, the slide, and `+0x54` |
| the phase advance | `(rate + 4) >> 1` | the **rate itself** |

> So the second vibrato is **mode B's** vibrato. It writes `+0x54` and
> recomputes nothing because mode B's own period arithmetic -- at
> `0x08137AC0` and `0x08137C0C` -- reads `+0x54` beside the slide at every
> pitch update. Calling it a dead alternative to the first was wrong: it is
> the matching half of a coherent second mode.

### Forced inside mode A, it is silent

Replacing the `beq` at `0x08137874` with a `nop` makes the routine always
take mode B's path while the engine stays in mode A. With module 3's
pattern data patched as section 23 patched it -- one tag, one instrument,
volumes cleared, the effect column set to vibrato -- and the value `0xFF`:

| | mode A's own path | mode B's path, forced |
|---|---|---|
| distinct steps over 218 ticks | **16** | **1** |
| `+0x84` | -118 .. -84 and up | **0 throughout** |
| `+0x54` | 0 throughout | 0 .. 29 |
| phase advance a tick | 9, which is `(15 + 4) >> 1` | **15**, the rate |

Mode A's pitch chain reads `+0x80` and `+0x84` and not `+0x54`, so the
excursion lands in a field nothing in that mode consults: **the field moves
and the pitch does not**.

### And its six-bit index reads past the table

The table is **32 bytes**. Mode B indexes it by the whole phase, 0 to 63.
The 32 bytes that follow are the pitch rate table of section 32, and they
are **immediately adjacent -- zero bytes apart**:

```
0x08756E8C   the vibrato table, 32 bytes
0x08756EAC   the rate table, 768 halfwords
```

So mode B's second half-cycle is not a sine. It is the low and high bytes
of the first sixteen rate entries:

> 86, 65, 101, 65, 116, 65, 131, 65, 146, 65, 161, 65, 176, 65, 192, 65,
> 207, 65, 222, 65, 237, 65, 252, 65, 12, 66, 27, 66, 42, 66, 57, 66

running 12 to 252 with **sixteen descents** where the table's own 32 bytes
rise once and fall once. And since mode B never negates, its excursion is
one-sided.

That is measured, not inferred. Predicting `+0x54` for every tick from the
ROM's bytes -- pairing the value with the phase of the **previous** tick,
because the routine computes before it advances -- gives:

| value | rate | depth | ticks | exact | phases past the table |
|---|---|---|---|---|---|
| `0xFF` | 15 | 15 | 213 | **213** | 24 |
| `0x8F` | 8 | 15 | 213 | **213** | 4 |
| `0xF8` | 15 | 8 | 213 | **213** | 24 |
| `0x44` | 4 | 4 | 213 | **213** | 8 |

**852 of 852**, the out-of-bounds reads included.

### Limits of this section

- Mode B was never entered. Only its vibrato routine was forced, inside
  mode A, so what mode B *sounds* like is still unmeasured; its pitch paths
  are read from the disassembly.
- Whether the authors intended a 64-byte table is not knowable from here.
  What is measured is that the index spans 64 values, the table is 32 bytes
  long, and the bytes read past it are the rate table's.
- The forced run patches one halfword of code and the module's pattern
  data. The comparison is against the same pattern patch with the fork left
  alone, so the two arms differ by that one halfword.
- Four parameter values, one channel, one module.

## 34. Mode B, entered from outside, and the configuration the game passes

Section 33 left one thing open: what mode B *sounds* like. Getting there
first meant finding how the mode word is set, and the answer is that it
never is.

### The configuration struct, read in the open

The game fills a struct at `0x03006060` and hands it to the engine's
initialiser at `0x081366E8`:

| | |
|---|---|
| `+0x00` | `0x03005B10`, a work buffer |
| `+0x04` | `0x0000054C`, its size |
| `+0x08` | a block from the allocator at `0x08144D64` |
| `+0x0C` | `0x2000`, its size |
| `+0x10` | `0x080431FC`, **the instrument table** |
| `+0x14` | `0x08000210`, **the effect bank** |
| `+0x18` | `0`, which selects how much of the buffer the mixer needs: 0 wants `samples * 2 + 0xA0`, 1 wants `samples * 2 + 0x3EC` |

and three more arguments: `r1 = 0`, the **mixer-rate index**, capped at 4
and used to index the samples-per-frame table at `0x087574F2`; `r2 = 4`;
and `r3 = 2`.

Those last two close two older questions:

> **`r2 = 4` is where the cap of four effect channels comes from.** The
> initialiser writes it straight to `[engine + 0x1BC4]` at `0x081367FE`,
> which is the word section 30 found capping the reservation and could not
> account for. It is an argument of the engine's init, chosen by the game at
> `0x080FCD66`.

> **`r3 = 2` is the direct sound mode of section 26.** It is passed through
> to `0x08135D7C`, the hardware initialiser whose `cmp r2, #1` section 26
> read as two modes. The call site names the mode the game picks, which no
> amount of reading the callee could have settled.

### The mode word is never written

The initialiser memsets the whole engine object -- `0x1E4C` bytes from
`[engine]`, at `0x0813674A` -- so every field starts at zero, the mode word
among them. And nothing ever writes it afterwards:

> **20,135 stores** were scanned across `0x08008000` to `0x08160000`, every
> `str` to `+0x04` through the player pointer and every `str` to `+0x60`
> through the engine pointer. **None** can reach the word. Poked to 1 from
> outside, it also **stayed 1 for all 420 frames** of a run, which is the
> same negative measured the other way round.

~~So mode B is not a path the game declines to take; **there is no code in
this cartridge that could select it.** What follows is the engine's
capability, reached by writing one word from the harness, and that is all it
is.~~ **Corrected in section 95.** The scan above asked for stores
*through the player pointer*, and the module loader does not load that
pointer -- it receives it in `r4`. At `0x0813660C` the loader stores
`[module + 0x140]`, the header's **mode** field, into `[player + 0x04]`,
with the offset built by `movs r1, #0xa0` and `lsls r1, r1, #1` so that no
offset scan could see it either. Mode B is selectable from **data**; what
is true of this cartridge is that none of its nine modules declares it.

### Mode B's pitch, exactly

With the word poked to 1, every note that starts afterwards takes the
period path, and its step is

```
period = periodtable[channel +0x44 + channel +0x46] + channel +0x5E + channel +0x54
rate   = 0x006C3E1D / (2 * period)
step   = (rate << 12) / [engine + 0x48]
```

on **10 of 10** readings in the race and **152 of 152** in the patched
module -- every tick whose index fell inside the table, with no exceptions.

### And this cartridge's notes mean something else in it

One entry of the period table is a **rung**, an eighth of a semitone. Mode
A multiplies the same note byte by **64**, a whole semitone. So the two
modes read one byte as eight times different an interval, and the music is
authored for one of them:

| | mode A | mode B | |
|---|---|---|---|
| note 49, fine 112 | step 4075 | step 1218 | **-20.9 semitones** |
| note 54, fine 0 | — | step 562 | |
| note 0 | — | step 380, the table's own first entry | |

> The modes are not two readings of the same data. A module authored for
> mode A plays nearly two octaves low in mode B, which is the useful thing
> to know about a format with two pitch representations.

### Mode B's vibrato bends the pitch, and mode A's would not

Section 33 forced mode B's vibrato inside mode A and it was silent -- one
distinct step over 218 ticks -- because mode A's chain reads `+0x80` and
`+0x84`. Inside mode B, where the period arithmetic adds `+0x54`:

| | mode A's own vibrato | mode B's, in mode B |
|---|---|---|
| distinct steps over ~200 ticks | 16 | **46** |
| which field carried the excursion | `+0x84` | `+0x54` |
| the step against its own arithmetic | section 23's law | **152 of 152** |

The same routine that changed nothing in mode A moves the step to 46
values in mode B. That is the clearest possible confirmation that the two
vibratos belong to the two modes rather than being alternatives.

### Mode B does not bound its period index

Neither of mode B's pitch paths compares the index against the table's
length. Switching the mode word mid-note leaves `+0x46` holding a mode-A
index -- 4,296 -- and mode B then indexes a **488-entry** table (ROM
`0x08138220` to `0x081385F0`, 1,814 down to 54, monotone) with 4,408:

> 48 of the 201 ticks did exactly that, and produced steps up to
> **197,435** against a normal 4,318. At `0x1000` to the sample that is
> forty-eight samples an output sample: noise, read from whatever follows
> the table.

Mode A cannot do this: its index comes out of `7616 - 64 * (...)` and the
arithmetic bounds it. Mode B takes the note as it finds it.

### Limits of this section

- Mode B was entered by writing RAM from the harness. Nothing in the
  cartridge does this, and the write races the engine's own
  re-initialisation: a module request memsets the engine, so a note that
  starts in the same frame as a re-init still begins in mode A. That is
  where the 48 out-of-range ticks come from, and they are an artefact of
  the switch, not of mode B playing its own data.
- ~~No module authored for mode B exists to test, so "mode B plays
  correctly" is not shown -- only that its arithmetic is exactly as read,
  and that mode A's data is wrong for it.~~ **Authored and played in section
  46**, where the note value is read as a period index in rungs: fifteen
  notes, every step the table's own, and the straight word lookup beside
  the divide told apart by forging the pointer each reads. That section also
  corrects the unit of `fine` in mode B -- a whole rung, not a sixteenth of
  one -- and finds the instrument's transpose unread in this mode.
- The configuration struct is read from the one call site that fills it.
  Three other sites write `[0x03006060 + 4]` and were not traced.
- ~~`config + 0x18`'s second value, 1, was never passed.~~ **Passed in
  section 47**, where it turns out to select a **second mixer**: 1,004 bytes
  the BIOS unpacks instead of 160, called once a frame with a list on the
  mix's stack instead of once per channel. The five sites write that flag
  with the same register that carries the rate index, so it has to be moved
  by a trampoline rather than by its immediate.

## 35. The draw, enumerated, and all nine modules heard

Section 24 left two things open: whether the front end's draw ever runs, and
whether the six modules only it can ask for ever sound. The first is now a
sharper negative and the second is measured.

### The draw is a table, not a generator

`0x08143ECC` was called "the generator". It is not one:

```
0x08143ECC   ldr r2, =0x0300670C      ; a cursor in IWRAM
0x08143ECE   ldr r0, [r2]
0x08143ED0   adds r0, #1
0x08143ED4   ands r0, #0xFF           ; wraps at 256
0x08143ED6   str r0, [r2]
0x08143ED8   ldr r1, =0x08757538      ; a table in the cartridge
0x08143EDE   ldrh r0, [r0, r1]
0x08143EE0   bx lr
```

**256 halfwords at ROM `0x08757538`, read in order by an eight-bit cursor.**
All 256 are distinct, 69 to 32,749, and `0x08143EEC` is the seeder, which
writes the same cursor and nothing else. So the draw has no state but a
position, and the whole sequence of modules it could ever produce is in the
cartridge:

```
00333263512043662413322103611466
65104530200564532155366221336436
34201040232445210524614506221315
12354344521604612363432636404464
60136513625212565514246500464513
36242305431551065342310463016324
25236061040004240462506312564302
22545406515644324356332603266654
```

each entry taken modulo 7, and over the full cycle:

| module | times | |
|---|---|---|
| 0 | 32 | 12.5 % |
| 1 | 28 | 10.9 % |
| 2 | 39 | 15.2 % |
| 3 | 41 | 16.0 % |
| 4 | 41 | 16.0 % |
| 5 | 33 | 12.9 % |
| 6 | 42 | 16.4 % |

> So "random" is a 256-long cycle that repeats exactly, every one of the
> seven appears, and the modulo leaves a bias of up to a third between the
> least and most frequent -- 28 against 42 where 36.6 would be flat, which
> is what reducing a uniform sixteen-bit table modulo 7 does.

And the override is not a draw either: `state + 0x730` is **copied from a
saved field**, `strb` at `0x0810F768` from `[profile + 0x150]`. Zero means
draw; anything else is a stored setting, less one.

### The decider still never runs, and now the test is sharper

`state + 0x372` is written in exactly **two** places, the decider's own two
branches. So planting a sentinel there and seeing whether it survives is a
measurement that needs no patch at all:

> `0xAA` planted at `state + 0x372` **survived all four walks** -- the
> attract sequence, the race, a walk that backs out of the menus and
> around, and a long idle before entering. `state + 0x730` read **0**
> throughout, and the only modules heard were 3 and 7.

That is stronger than section 24's "the byte read 0": a byte that reads 0
might have been written 0, and a sentinel that survives cannot have been
written at all.

### All nine, heard by pointing the one literal at them

The module the menus play comes from the single `movs r0, #3` at
`0x0810C204`. Patch that operand to each index in turn and the same screen
asks for that module. `0x03000048`, polled during the capture, read back the
index asked for **every time**.

Then each capture was checked against the renderer's own output for the same
module, by cross-correlating loudness envelopes in 50 ms windows over all
lags:

| heard | r0 | r1 | r2 | r3 | r4 | r5 | r6 | r7 | r8 |
|---|---|---|---|---|---|---|---|---|---|
| **0** | **+0.90** | +0.15 | +0.12 | +0.62 | +0.72 | +0.58 | +0.17 | +0.17 | +0.19 |
| **1** | +0.15 | **+0.59** | +0.14 | +0.14 | +0.25 | +0.12 | +0.31 | +0.26 | +0.28 |
| **2** | +0.11 | +0.29 | **+0.73** | +0.12 | +0.15 | +0.10 | +0.14 | +0.18 | +0.51 |
| **3** | +0.58 | +0.21 | +0.14 | **+0.85** | +0.58 | +0.45 | +0.17 | +0.23 | +0.15 |
| **4** | +0.77 | +0.15 | +0.11 | +0.65 | **+0.86** | +0.59 | +0.15 | +0.20 | +0.17 |
| **5** | +0.64 | +0.07 | +0.15 | +0.47 | +0.62 | **+0.97** | +0.12 | +0.16 | +0.15 |
| **6** | +0.22 | +0.19 | +0.11 | +0.17 | +0.16 | +0.10 | **+0.85** | +0.17 | +0.11 |
| **7** | +0.17 | +0.39 | +0.11 | +0.18 | +0.23 | +0.16 | +0.21 | **+0.61** | +0.21 |
| **8** | +0.22 | +0.50 | +0.41 | +0.11 | +0.32 | +0.16 | +0.30 | **+0.76** | — |

> **The diagonal wins all nine rows.** The weakest diagonal is +0.59 and
> the strongest off-diagonal anywhere is +0.77, so the test is per row
> rather than global: the narrowest margin over a row's own runner-up is
> **0.09**, module 4 against module 0's render.

Two things follow. Every one of the nine modules plays through the engine,
including the six the cartridge can only reach through a draw that never
runs; and the renderer is right about all nine, not only the two a walk
could previously hear. Sections 19 and 21 compared one module each.

The off-diagonal structure is itself informative: modules 0, 3, 4 and 5
correlate with each other at +0.45 to +0.77, which is what a set of
front-end tracks sharing a tempo and a drum pattern should do, and modules
6 and 2 sit apart from everything.

### Limits of this section

- Pointing the literal at another index is a patch. It shows the module
  plays and that the render matches it; it does not show the game ever asks
  for it, and the sentinel says it does not.
- The draw's cycle is read from the table and the cursor's arithmetic. It
  was never run, because the decider was never reached, so the sequence is
  computed rather than observed.
- Where the cursor stands when the decider would first run is unknown:
  every other caller of `0x08143ECC` advances it, so the first module drawn
  depends on how much else has drawn.
- Four walks, one emulator. The screens a real player reaches with a save
  file were not driven. ~~Or the options screen that writes
  `profile + 0x150`~~: there is none, only loading a save writes it (batch 689).
- The envelope correlation compares loudness over time, not samples. It
  separates the nine here; it is not a bit-level parity claim.

## 36. The residual, run down: a rail at 64 and a jitter one loop buys

Section 31 measured the four-way mix twice and got two answers. In the
engine's own buffer the mix is the sum of its parts on all 211,200 bytes; in
the resampled capture the two disagree on 0.85 per cent of samples, in
bursts about one mixer byte wide, roughly in proportion to how many channels
sound. The section named the obvious candidate -- the sound DMA reading the
buffer the mixer is writing -- and said plainly that it was an inference.

It was the wrong inference. The residual is two things, and neither is a
race.

### The experiment that separates arithmetic from delivery

Point all four effect records' `+0x00` at the ROM's **zero tail** --
464,656 bytes of zeros from `0x0878E8F0`, so a record's offset from the
waveform base is simply that address less `0x4E4`. The channels then run
their whole per-sample path, read, scale by the gain and add, and contribute
exactly nothing. The buffer the DMA plays must therefore be identical to the
control's, while the mixer does four channels' worth of extra work every
frame.

| | |
|---|---|
| buffer frames compared | **400** |
| buffer bytes differing | **0** of 211,200 |
| capture samples differing | **641** of 438,900 (0.15%) |
| in unbroken bursts | **163**, of three or five samples |
| the largest difference | 6,144 |
| peak of either capture | 8,064, so nothing clipped |

> **The same bytes reach the output differently.** Nothing about the
> arithmetic changed, nothing about the buffer changed, and the capture
> did. So whatever section 31 measured on the capture, it was not measuring
> addition.

### It grows with the load, and it never grows much

Adding the silent channels one at a time, with the buffer checked every
time:

| silent channels | buffer bytes differing | samples differing | bursts |
|---|---|---|---|
| 1 | 0 | 420 | 106 |
| 2 | 0 | 575 | 145 |
| 3 | 0 | 629 | 159 |
| 4 | 0 | 641 | 163 |

Bursts of **three or five** samples and never four or six. One hardware
sample spans 65536/21024 = **3.117** capture samples, so each burst is one
or two substituted samples, not a shift of the stream.

### What the capture is, read off a planted byte

The capture needs calibrating before anything is concluded from it. Plant a
constant run in the half of the ring the DMA is playing -- plant it in both
halves and whichever one is playing carries it -- and read the sample it
comes out as:

| mixer byte | as shipped, A and B | with B unrouted |
|---|---|---|
| 1 | **384** | **192** |
| 16 | 6,144 | 3,072 |
| 40 | 15,360 | 7,680 |
| 64 | **24,528** | 12,288 |
| 85 | 24,528 | 16,320 |
| 127 | 24,528 | 24,384 |
| -64 | -24,576 | -12,288 |
| -100 | -24,576 | -19,200 |
| -128 | -24,576 | -24,576 |

> **384 units of output per unit of the mixer's byte, exact over `-64..63`
> and flat outside it.** With direct sound B unrouted it is 192 a byte and
> exact over the whole signed range. So the clamp is on the **sum of the
> two FIFOs**, near `0x6000`, and the two rails -- `-24,576` and `+24,528`
> -- are not symmetric: `-64` lands on one exactly where `+64` is already
> over the other.

That also explains the shape of every difference measured in this section
and in section 31: they are whole multiples of 192, because mGBA holds each
hardware sample for about three capture samples and interpolates one
half-step between neighbours.

### The rail is at 64, so B's doubling is paid for

Section 26 measured direct sound B as an exact doubling of the level and
called it a one-bit volume control. It is, and this is its price: the
engine's usable byte is **64, not 128**. Counting buffer bytes past it:

| | peak | bytes past 64 |
|---|---|---|
| the music alone | 21 | **0.00%** |
| two effects at gain 72 | 75 | 0.07% |
| four effects at gain 72 | 104 | **0.43%** |

The cartridge's own content never comes near the rail. Section 31's four
effects, at the gain the game itself computes, sit over it on nearly half a
per cent of samples -- which is where a good part of its 0.85 per cent went,
and why the mix "fell short of the sum" rather than differing in both
directions.

### And the rest is bought with one turn of a loop

Replace the asks with a counting loop after the tick and change only the
pooled count, so every run executes the same instructions:

| extra turns | samples differing of 438,900 | bursts | mean burst |
|---|---|---|---|
| 1 | **6,331** (1.44%) | 2,077 | 3.0 |
| 3 | 18,436 (4.20%) | 6,104 | 3.0 |
| 9 | 54,566 (12.43%) | 18,142 | 3.0 |
| 39 | 230,121 (52.43%) | 70,599 | 3.3 |
| 119 | 366,024 (83.40%) | 39,189 | 9.3 |

> **One extra turn of `subs`/`bne` -- under ten cycles in a frame of
> 280,896 -- moves 1.44 per cent of the captured samples.** Four silent
> channels moved 0.15. The resampled capture is simply not reproducible
> against the frame's cycle budget, so it can never be the instrument for a
> question about arithmetic. The engine's own buffer is, and that is what
> section 31 ended up using.

The differences fall between **5.8 and 54.2 per cent** of the frame and
nowhere else. A single planted byte gives the ruler: byte *p* of the
playing half comes out at capture sample `50 + 3.117p`, so that window is
buffer byte **4 to 175** of 352 -- the first half of what is being played,
which is what the CPU is busy through.

### Where the driver sits in the frame

A stub that logs `VCOUNT` either side of the call, identical in every run:

| | |
|---|---|
| entry scanline | **160**, on **300 of 300** frames |
| which is | the first line of vblank |
| return scanline | 168..209 |
| so the driver costs | 8..49 lines, mean **24.91** |
| as a share of the frame | **10.9%** |
| four channels carrying sound cost | **+0.00 lines** |

The last row is worth its own sentence: **the mix costs the same whether its
channels sound or not**, so it runs over its reserved slots unconditionally.
That is why the residual saturates at four channels instead of scaling with
them -- what grows is a handful of cycles, not the work.

And nothing interrupts for sound: `IE` reads **`0x2005`** -- vblank, vcount
and the cartridge, with no timer and no DMA interrupt enabled -- and the
handler sits in IWRAM at `0x030059E0`. All of the audio work is in that one
vblank-time call.

### The ring is two buffers of 352, from the mixer's own footprint

Section 26 read the DMA source register and reported three buffers 176 bytes
apart. Diffing the IWRAM around them frame by frame -- no patch, no poke,
just the mixer's own footprint -- says otherwise:

| | |
|---|---|
| everything that ever changes | `0x03005BB0`..`0x03005E6F`, **704 bytes** |
| bytes in that span that never changed | **0** |
| frame pairs where only the first 352 changed | **60** |
| only the second 352 | **59** |
| **both** | **0** |
| **neither** | **0** |
| the half alternating, pair to pair | **118 of 118** |
| bytes of the half actually rewritten | 163..339 of 352 |

**352 bytes at 21,024.1 Hz is 16.743 ms, and a frame is 16.743 ms.** The
rate is not assumed either: timer 0, which clocks both FIFOs, reads a reload
of `0xFCE2`, which counts **798** ticks, and 16,777,216/798 is 21,024.1 --
the number the engine keeps at `[engine + 0x48]`. So the mixer fills one
whole frame of samples per frame, into the half the DMA is not playing, and
`0x03005C60` was the first half's midpoint all along.

A sentinel says the same thing from the other side. Plant 176 bytes of 85 in
one window at a frame boundary and run one frame, forty times per window:
the sentinel is heard on **20 frames of 40**, up to **549 capture samples**
of it -- which is 176 bytes' worth played exactly as planted -- and the
count of bytes still holding 85 afterwards is 0 or 176 and nothing between,
mean 88. So each window is, frame by frame, either wholly rewritten or
wholly untouched, in the same 20/20 split as the hearing. **Nothing was
heard that the mixer had already got to, and nothing partial was heard at
all**, which is what a mixer running a whole buffer ahead of the playhead
looks like.

### And the register that said otherwise is the emulator's

Three readings, and they agree:

- the only aligned words in the whole ROM that hold `0x040000BC` are the two
  pools of `0x08135D7C`'s branches, and that function is called from
  **one** place, `0x081367EC`, inside the initialiser `0x081366E8`;
- the initialiser does not run per frame: a sentinel in the `0x1E4C` bytes
  it memsets survives **20 of 20** frames;
- replace the driver's per-frame call with `bx lr` -- the capture then peaks
  at **0**, exact silence -- and clear the emulator's copy of the register
  before each frame, and it comes back a buffer base on **20 of 20** frames
  anyway, still alternating.

> **An IO register the emulator maintains is not a register the game
> wrote.** The CPU cannot even read this one: a stub loading `0x040000BC`
> got `0xF7FDF7FD` before the call and `0xBCF0BCF0` after, the second being
> the stub's own `pop {r4, r5, r6, r7}` opcode coming back off the
> prefetch -- open bus, which is what a write-only DMA register gives.

### Limits of this section

- Every figure here is mGBA through this kit's libretro core. The byte-to
  output map, the rails and the delivery jitter are that core's output
  stage; what a console's own mixer does with a byte of 64 is not
  established here, and the jitter in particular looks like an emulator
  artefact, since the hardware's FIFO is clocked by a timer the CPU does
  not touch.
- The jitter's own mechanism inside the emulator is not identified. It is in that core's output stage, not in the
  cartridge: reading the core's code would settle it. What a console does with these bytes needs a recording from a
  console: [question Q2](../STATUS.md).
  What is
  measured is its dose-response, its three-sample width, its window in the
  frame and that it needs no sound at all to appear.
- The clipping share and the jitter floor do not add up to section 31's 0.85
  per cent on the nose. That figure was built from five separate runs, each
  carrying its own jitter, so the arithmetic of combining them is not
  straightforward and is not attempted.
- The ring was measured in the race, with a module playing. Whether the
  mixer still fills 352 bytes a frame when no module is open was not
  checked.
- The sentinel's two outcomes were counted separately, not paired frame by
  frame: 20 of 40 frames heard it and the survivor count was always 0 or
  176. That the *same* 20 frames are the untouched ones follows from the
  counts rather than from a per-frame record.
- The curve was read at one offset in the half being played, over 64 bytes,
  with three readings a value. The two rails are flat over every value
  tried past them, but `+24,528` is not `384 * 64` and no reason for the
  48-unit difference is offered.

## 37. The mixer, read: forty ARM instructions the cartridge does not hold

Section 27 fitted the mixer's arithmetic and said what it could not do:
`(sample * gain * 9) >> 12` is exact on 75 of 79 readings and one unit high
at four low-gain points with a full-scale sample, and no divisor can absorb
them. The way to retire a fit is to read the instruction that implements it.

### Why no search of the cartridge could find it

Four searches of the ROM came up empty, and each failure was informative:

| what was looked for | result |
|---|---|
| a Thumb loop in the driver that loads a byte and stores one | the five in `0x08135200`..`0x08135440` are link-cable and interrupt work on another object, `[0x030065C0]` |
| a shift by twelve near a byte load, the position's own signature | **none** in the driver, in the stretch past its filler, or in the code copied to IWRAM |
| ARM prologues (`0xE92D`) anywhere near the driver | **0** of the cartridge's 64 |
| the two buffer addresses in any aligned pool | **nowhere** |

The mixer is not in the cartridge's Thumb at all. The tick's own code says
where it is instead:

    r3 = [engine + 0x38]
    bl  0x08141360          ; and 0x08141360 is one instruction: bx r3

A veneer. `[engine + 0x38]` held **`0x03005B10`** -- an even address in
IWRAM, so `bx` enters **ARM** -- which is **160 bytes** below the first
buffer at `0x03005BB0`, allocated by the engine's own bump allocator at
`[engine + 0x30]`. So the driver installs its mixer in RAM, right under the
buffers it fills, and calls it through a pointer.

> *A routine called through a pointer is not in the call graph, and code in
> RAM is not in the ROM.* Two reasons a static search cannot find a mixer,
> and both are ordinary for a sound driver that cares about cycles.

> And a third, read in section 47: the code the engine installs is an
> **LZ77 stream**, unpacked by the BIOS through a two-halfword veneer at
> `0x08141584` (`svc #0x11`, `bx lr`). The plain ARM at `0x08141428` that
> this section names as the source is a second build of the same routine,
> one word apart, and it is never installed; what runs comes from the stream
> at `0x0814158C`. The flag that chooses the stream also chooses **a second,
> 1,004-byte mixer** which this cartridge never asks for.

### The routine, in full

Forty instructions, read off the running machine at `0x03005B10`, with
`r0` = the channel record, `r1` = the buffer, `r2` = the sample count:

    ldr  sl, [r0, #0x0C]      ; the end word; if zero, return at once
    ldr  sb, [r0, #0x18]      ; the gain, already scaled by the caller
    ldr  r3, [r0]             ; the sample's base
    ldr  r4, [r0, #0x04]      ; the position, 20.12 fixed point
    ldr  r5, [r0, #0x08]      ; the step
    mvn  fp, #0               ; -1, and never read again
    ldr  ip, [r0, #0x10]      ; the loop start
    ldr  r0, [r0, #0x14]      ; the loop's end word
  loop:
    cmp  r4, sl               ; past the end?
    bge  wrap
    asr  r6, r4, #12          ; the sample index
    add  r4, r4, r5           ; advance the position
    ldrsb r7, [r3, r6]        ; the sample, signed
    ldrsb r8, [r1]            ; what the buffer already holds
    mul  r7, sb, r7           ; gain * sample
    add  r7, r8, r7, asr #8   ; accumulate
    strb r7, [r1], #1         ; and store it back as a byte
    subs r2, r2, #1
    bne  loop
    ...                       ; write r3, r4, sl and ip back to the record
  wrap:
    add  r3, r3, ip           ; rebase to the loop start
    mov  ip, #0               ; which is only added once
    sub  r4, r4, sl           ; carry the overshoot
    mov  sl, r0               ; and the end becomes the loop's end
    tst  sl, sl               ; a loop end of zero means stop
    beq  done
    b    loop

Three things fall out of it for nothing. The channel's `+0x0C` **becomes**
the loop end after the first wrap, which is why forcing the flag at `+0x14`
on a looping record looked inconclusive in section 30 -- the loop reloads it
within the frame. `fp` is loaded with `-1` and never read. And the
accumulate ends in `strb`, so the mixer **cannot** clamp.

### The gain is not the channel's gain

`0x08136D3C`, the mix, scales it three times before the call and writes the
result over the channel's own `+0x18`, restoring it afterwards:

> **effective = (((gain × V1) >> 6) × V2 >> 6) × V3 >> 6**

| the word | what it held |
|---|---|
| `[engine + 0x1BAC]` | **36** in the menus, **32** in a race |
| `[engine + 0x1BA8]` | 64, so an identity |
| `[engine + 0x50]` | 64, the fade, bumped by 3 a frame and clamped there |

A negative result is replaced by zero, and a zero one skips the call
entirely. So the whole chain is

> **contribution = ((((gain × 36) >> 6) × sample) >> 8)**, accumulated into
> the buffer byte and stored back as a byte.

### The four misses, explained by one truncation

`36/64/256` is `9/4096` exactly, so the fitted law was the same number --
*without the intermediate truncation*. The two agree wherever `gain × 36`
is a multiple of 64 and differ by a unit where it is not:

| gain | `(gain × 36) >> 6` | exactly | so at sample 127 | the fit gave |
|---|---|---|---|---|
| 4 | **2** | 2.25 | **0** | 1 |
| 8 | **4** | 4.5 | **1** | 2 |
| 12 | **6** | 6.75 | **2** | 3 |
| 40 | **22** | 22.5 | **10** | 11 |
| 64 | 36 | 36 | 17 | 17 |
| 32 | 18 | 18 | 8 | 8 |
| 16 | 9 | 9 | 4 | 4 |

> The four misses are the four gains in section 27's sweep where
> `gain × 36` is not a multiple of 64. Nothing else in the sweep could have
> shown it, and no divisor could have absorbed it, because the truncation is
> on the gain alone.

### Swept against the machine

The record pointed at constant runs patched into the ROM's zero tail, one
channel driven from the harness -- source, position, step, end word and gain
poked straight into its record, the others' sources zeroed so the mixer
skips them, and the sequencer's two countdowns at `player + 0x20` and
`+ 0x2C` poked large so no row advances inside the frame:

| | |
|---|---|
| sample values, including `-1`, `-64` and `-128` | **13** |
| gains, 0..79 and 96, 112, 127 | **83** |
| readings | **1,079** |
| exact | **1,079** |

### And past eight bits it wraps

| poked gain | effective | the arithmetic | the buffer |
|---|---|---|---|
| 500 | 250 | 124 | 124 |
| 600 | 300 | 148 | **-108** |
| 700 | 350 | 173 | **-83** |
| 800 | 400 | 198 | **-58** |
| 1000 | 500 | 248 | **-8** |
| 1200 | 600 | 297 | **41** |

11 of 11 readings, five of them wrapped, each the low byte of the sum read
as signed. **So the mixer wraps rather than clamps** -- section 19's
question, answered rather than called moot. The renderer clamps instead,
which is now a documented difference and unreachable for this cartridge:
its modules peak at 26 and 35.

### What it did to the render

Each module rendered both ways over 20 seconds, 210,240 samples apiece:

| module | samples that moved | peak, either way |
|---|---|---|
| 0 | 6.96% | 22 |
| 1 | **0** | 23 |
| 2 | 0.07% | 18 |
| 3 | **0** | **26** |
| 4 | 0.51% | 22 |
| 5 | 5.67% | 22 |
| 6 | **0** | 18 |
| 7 | 5.33% | **35** |
| 8 | **0** | 18 |

> Four of the nine are bit-identical, and **no peak moved** -- so section
> 27's end-to-end check, module 3's peak of 26 against the engine's own
> buffer, survives the correction that replaced its law. Where the two
> differ it is by one buffer unit on a sample whose gain is one of the
> truncating ones.

### What else turned up in the tick

Reading the tick to find the mix call settled three smaller things:

- the buffer to fill is `[engine + 4 × ([engine + 8] ^ 1)]`, and
  `0x081363C4` flips `[engine + 8]` at the end of the frame, copying the old
  value to `+0x0C`. That is the swap, and it is why a buffer read after the
  frame is `[engine + 4 × [engine + 8]]`;
- the tick clears that buffer before mixing, with the same `memset` at
  `0x08150098` that `0x08136090` uses to stop the sound;
- and `0x08136234` is a **440 Hz test tone**: a 32-bit phase stepping by
  `0x055B9156` a sample -- 21,024 × `0x055B9156` / 2³² is 439.8 Hz -- whose
  top five bits are stored as the byte, gated on `[engine + 0x10]` and
  `[engine + 0x14]` and sounding 30 frames in 59. The tick calls it every
  frame, before the mix, and takes the mix path only when it returns 0.
  Both gates read **0** in the menus and in a race, so it never sounds here.

### Limits of this section

- The sweep drove one channel in a live race, so the buffer's modal value
  covered 50 to 100 per cent of its bytes, a mean of 91: the rest is the
  music, which the poke cannot hold off between the mixer's chunks. Every
  reading compared is the modal value, and a separate run from a fresh walk
  gave **352 of 352** bytes at one value.
- `[engine + 0x1BAC]` was read in two scenes, 36 and 32. ~~What sets it is
  not read, and whether a third scene uses a third value is unknown.~~
  **Read in section 38**: the accessor at `0x081360ec`, from the music
  setting at `0x0300595c`, as `min(8 * s, 63)` at a scene start and
  `min(9 * s, 63)` in the refresher -- so the two values are one setting of
  4, and a third scene can only be a third setting, bounded to 0..63. The
  renderer uses 36, which is what the fitted law approximated. Section 38
  also shows that the first factor is **not** always this field: an effect
  channel takes `[engine + 0x1BB0]` instead.
- The installed copy differs from its ROM source at `0x08141428` in exactly
  one word: the ROM loads `0x00000FFF` into `fp` from its own pool and the
  copy sets `-1`. `fp` is never read afterwards, so what a variant would do
  with a twelve-bit mask is not shown, and whether the ROM holds other
  variants was not pursued.
- The wrap was reached by poking a gain the engine would never compute. It
  shows what the `strb` does, not something this cartridge ever hears.
- Every figure is this emulator at particular frames.

## 38. The volume, traced to a setting: one number, two scalings, two destinations

Section 37 read the mixer and left one word unexplained. The gain the engine
hands the mixer is `(gain * [engine + 0x1BAC]) >> 6` and then two more
truncations, and that first factor held **36 in the menus and 32 in a race**
-- the level of every render depends on it, and nothing said where either
number came from.

### The field is too far for an immediate, so there is an accessor

`0x1BAC` is 7,084 bytes into the engine object. A Thumb word store reaches
124 bytes from its base and an ARM one 4,095, so no instruction in the
cartridge can name the field with an immediate: whatever writes it must
carry `0x1BAC` itself. That makes the search exhaustive instead of
hopeful. **Four** aligned words in the whole cartridge are `0x1BAC`:
`0x081360fc`, `0x08136eac` and `0x08136f2c`, all pools beside the driver,
and `0x0875dc34` out in the data.

Two of the pools belong to the mixer's caller, which only reads the field.
The first belongs to a run of six-instruction accessors sitting 420 bytes
in front of the driver's tick:

| at | what it does |
|---|---|
| `0x081360cc` | `SOUNDCNT_X = 0x80` -- the master enable, nothing else |
| `0x081360d8` | `[engine + 0x1BA8] = r0` |
| **`0x081360ec`** | **`[engine + 0x1BAC] = r0`** |
| `0x08136100` | `[engine + 0x1BB0] = r0` |
| `0x08136114` | `[engine + 0x24] = r0`, but only if `r0 <= [engine + 0x1BC8]` |

Each is the same six instructions -- load the engine pointer from
`0x030065d0`, load the offset from the pool, add, `str r0`, `bx lr` -- so the
field has exactly one writer, and the question becomes who calls it.

### Nine call sites, and all of them read one word

A scan of the whole cartridge for a Thumb `bl` to each accessor, at every
two-byte alignment, finds the three volumes written from one family of
functions in the game's own audio facade:

| accessor | call sites | what they pass |
|---|---|---|
| `0x081360d8` | 8 | `0x40` at five, `0` at three |
| `0x081360ec` | 9 | `min(8 * s, 63)` at five, `0` at three, `min(9 * s, 63)` at one |
| `0x08136100` | 9 | `8 * e` at six, `0` at three |

with `s` the word at **`0x0300595c`** and `e` the word at **`0x0300554c`**.
Nothing else is consulted -- no table, no scene number, no argument. Five
sites are scene starts and open with the same four calls, the shape of
"the sound is being set up for this screen":

    movs r0, #0x40            ; bl 0x081360d8    [+0x1BA8] = 64
    ldr  r0, =0x0300595c      ; r0 = [r0] << 3, capped at 63
                              ; bl 0x081360ec    [+0x1BAC] = min(8s, 63)
    ldr  r0, =0x0300554c      ; r0 = [r0] << 3, uncapped
                              ; bl 0x08136100    [+0x1BB0] = 8e

Three more pass zero to all three -- the mute path -- and two are
standalone refreshers, `0x080fd0f8` for the music and `0x080fd118` for the
effects. **The refresher does not use the same scaling.** It computes
`(s << 3) + s`, nine times the setting, where every scene start computes
eight.

So 36 and 32 are not two designs. They are **one setting of 4** through the
two scalings, and the pair that looked like a policy ("quieter in a race")
is the difference between two call sites.

### The scene-start law, swept

The walk is run to the frame before a race begins, the setting is poked,
the race starts, and the field is read -- nine runs plus a control that
pokes nothing. The setting is read back in the same breath, so a run whose
poke was overwritten would show it rather than pass quietly.

| setting | `[engine + 0x1BAC]` | `min(8s, 63)` |
|---|---|---|
| 0 | 0 | 0 |
| 1 | 8 | 8 |
| 2 | 16 | 16 |
| 3 | 24 | 24 |
| 4 | 32 | 32 |
| 5 | 40 | 40 |
| 6 | 48 | 48 |
| 7 | 56 | 56 |
| 8 | **63** | 63 |
| control (4) | 32 | 32 |

**10 of 10**, and the clamp bites exactly once: at the top setting the
music runs at 63 of 64, not 64. `[engine + 0x1BB0]` has no such compare, so
the effects reach 64. At both sliders maximum the two are **not** at the
same level.

### The other law, measured without a poke at all

Reading the two settings and the three volumes every frame of the walk
shows the writes in order, and the game performs the second law itself:

| frame | what changed |
|---|---|
| 6 | the settings are written **4** and **8** -- the defaults, from `0x0812bdc6` |
| 13 | `0x1BA8`, `0x1BAC`, `0x1BB0` = 64, **32**, 64 -- a scene start, eight times 4 |
| 14 | all three zeroed -- the mute path |
| 56 | 64, **36**, 64 -- the refresher, nine times 4 |
| 1629..1653 | the setting steps 4, 3, 2, 1, 0 and the field follows **36, 27, 18, 9, 0** |
| 1657 | the setting is restored to 4, `0x1BA8` and `0x1BB0` zeroed |
| 1658 | the race begins and the field is **32** again -- eight times 4 |

Five more points for `9 * s`, taken from the game's own arithmetic rather
than from a patched run.

### Where the setting itself comes from

`0x0810f708` reads **one byte, at `0x14e` into the block its caller hands
it**, and splits it (section 45 corrects profile to that block, which is
the 504-byte save image):

    lsls r0, r1, #0x1c ; lsrs r0, r0, #0x1c ; str r0, [0x0300595c]   ; low nibble
    lsls r1, r1, #0x18 ; lsrs r1, r1, #0x1c ; str r1, [0x0300554c]   ; high nibble

So the music setting is the low nibble and the effects setting the high
one, and the defaults of 4 and 8 are the byte `0x84`. The next byte,
`+0x14f`, carries three more options in bits 0, 1 and 2..4. `0x0810f2d0`
packs the two nibbles back into `+0x14e`, which is the options screen
saving them. **Section 45 reads where that byte lives**: in the save block
the checker at `0x0810F808` reads from an EEPROM, gated on a checksum, and
it ran the split on the machine for the first time -- on the `0xFF` an
erased save returns, which gave 15 and 15.

The whole chain, then:

    profile + 0x14e  ->  0x0300595c / 0x0300554c  ->  [engine + 0x1BAC]
                                                      [engine + 0x1BB0]
                     ->  the gain the mixer multiplies by

### Two volumes, because the caller picks one per channel

The pool word `0x1BB0` resolves the other half. At `0x08136efa` the
mixer's caller reads `[player + 0x0B94]` -- the index of the first effect
channel, the same word the harness uses to find them -- and branches on the
channel it is about to mix:

    cmp r7, r0 ; bge 0x8136f34
      gain * [engine + 0x1BAC] >> 6     ; a module channel: the music volume
      b ...
    0x8136f34:
      gain * [engine + 0x1BB0] >> 6     ; an effect channel: the effects volume

then `* [engine + 0x1BA8] >> 6` and `* [engine + 0x50] >> 6` for both. So
`0x1BAC` is the **music** volume and `0x1BB0` the **effects** volume, which
is why they are written from two different settings.

Proved on the running machine rather than off the listing: four effects are
fired at gain 72 in a race, one of the two fields is held at zero every
frame, and the mixer's buffer is read for 400 frames -- 281,600 bytes.

| held at zero | peak | mean &#124;x&#124; | non-zero bytes |
|---|---|---|---|
| nothing, music alone | 21 | 2.168 | 219,799 |
| nothing, four effects | 104 | 17.422 | 274,267 |
| the effects volume | **21** | **2.168** | **219,799** |
| the music volume | 104 | 17.058 | 270,015 |
| both | 2 | 0.001 | 191 |

The third row is not merely the same shape as the first: compared frame by
frame it is **identical, 0 differing bytes of 281,600 on 400 of 400
frames**. Zeroing the effects volume removes the four effects and leaves
the music untouched; zeroing the music volume leaves the effects at their
full 104. With both at zero the buffer is silent from the second frame on
-- the 191 bytes are all in frame 0, peak 1, the tail of what the mixer had
already written before the first poke.

### The rate table, found in the same stretch

`0x0813615c`, three accessors further on, is the routine section 26
inferred: it compares the applied rate index at `[engine + 0x20]` with the
requested one at `+0x24` and, when they differ, reads **four tables** and
rebuilds the ring.

| index | `TM0CNT_L` | that reload's rate | `[engine + 0x48]` | `[engine + 0x1BD0]` |
|---|---|---|---|---|
| 0 | `0xf9c4` | 10,512.0 | 10512 | 176 |
| 1 | `0xfb16` | 13,336.4 | 13379 | 224 |
| 2 | `0xfbb7` | 15,293.7 | 15282 | 256 |
| 3 | `0xfc5c` | 18,001.3 | 18157 | 304 |
| **4** | `0xfce2` | **21,024.1** | **21024** | **352** |
| 5 | `0xfd8c` | 26,715.3 | 26758 | 446 |
| 6 | `0xfdeb` | 31,477.0 | 31536 | 526 |
| 7 | `0xfe31` | 36,235.9 | 36314 | 606 |
| 8 | `0xfe31` | 36,235.9 | 44100 | 606 |

Nine entries, the ladder a tracker driver of this family ships with. Two
things follow. **The cap at `[engine + 0x1BC8]` is 4**, and the accessor at
`0x08136114` refuses any request above it, which is why only indices 0 and
4 were ever seen: 21,024 Hz is this game's ceiling by construction, not by
accident. ~~(That is this section's reading of the word.)~~ **Corrected in
section 42**: that word is not a cap of four but the index the engine was
**initialised** with -- the init stores its `r1` there, and it read 0 in a
configuration initialised at index 0. The accessor that would clamp against
it has no caller at all, so only 0 and 4 occur because those are the only
values the game's five init sites pass. And **index 8 is wrong in the cartridge** -- its reload is index
7's, so a request for 44,100 Hz would run at 36,236 -- which the cap makes
unreachable. The routine then re-seeds twelve channels, clears both buffers
with the length at `+0x1BCC`, and ramps the fade at `+0x50` by three a
frame to 64, which is the ramp section 26 saw and could not place.

### Limits

- ~~**What steps the setting down before the race is not identified.**~~
  **Read in section 43: nothing steps it.** A front-end screen handler
  computes it as `(|fade counter| * the saved setting) >> 4` and applies it
  with the refresher, which is why the field followed at nine times each
  value, and the restore is the same handler writing the saved value back.
  Five stores in the cartridge can reach `0x0300595c` -- the profile nibble at
  `0x0810f716`, a restore from profile + `0x734` at `0x081229f6` gated on
  `[0x03006704] & 2`, the options row copies at `0x08122af6` and
  `0x08122b76`, and the default at `0x0812bdca` -- and **none of them steps
  by one**: the two row copies move their halfword by four, and the options
  structure at profile + `0x538`..`0x54c` read **all zeros** through the
  whole countdown, so that screen never ran. The address also sits in a
  table of IWRAM addresses in the data at `0x0877c1fc`, so a write through
  a pointer the code never loaded from a pool is possible and would be
  invisible to this scan.
- **Scan bounds.** Thumb only; a store is counted only when its base
  register was loaded from a pool word within 124 bytes of the target for a
  word, 62 for a halfword and 31 for a byte, and the store falls within 24
  instructions of that load and before the register is reused. 324 pool
  words were examined for the music setting and 146 for the effects one,
  from 17 and 19 aligned words equal to the two addresses. An ARM-mode
  writer, a `memcpy` and a write through a table pointer are all outside
  it.
- The nine call sites are read off the listing. Three of them -- the mute
  path -- were never observed firing with a value other than zero.
- `[engine + 0x28]`, the fourth table's entry, is **the per-rate pitch
  ladder** -- and this closes a loop rather than opening one.
  `identify_audio.py` had already found **nine** ladders at `0x081389C0`
  and every `0x0F40` after it, 488 words used and the remaining 1,952 bytes
  zero in all nine, each one's first entry times its nominal rate landing
  within 0.3 per cent of 8,000,000. It could not say what selected one.
  **The rate index does**: nine rates, nine ladders, index 0 giving
  `0x081389C0` and index 4 `0x0813C6C0`, the two that section 32 identified
  by rate. It also isolates the table's fault: index 8's ladder was
  authored for 44,100 Hz -- 181 × 44,100 is 7,982,100 -- so only the reload
  halfword is wrong.
- Everything here is an emulator observation of this cartridge at
  particular frames, not a physical-console proof.

## 39. The level, checked in all nine modules, and the row length read off the player

Section 27 compared one module's loudest buffer byte with the renderer's
and got 26 against 26. Module 7 gave **35 against the engine's 26**, and
that was recorded rather than explained. It is explained now, and the
explanation is that the 26 was not a measurement of module 7.

### Three things wrong with the old figure

**The attract race ends.** The race a scripted walk reaches is the attract
demo. Following the player's own module pointer frame by frame, it holds
module 7 for about eleven seconds and then goes back to module 3, twice
more in seventy seconds. Over that window only **355 of module 7's 768**
`(order, row)` pairs were ever visited and the order index never passed 5.

**So the comparison was mixing two modules under one set of row keys.** The
channels say so without any inference. On what the player called pattern 0
rows 8 to 13, channels 0 and 1 were running sample slots 24, 24, 25, 24, 26
and 31, 32, 33, 34, 35, 36 at steps 4318 and 4075 -- the two steps section 1
measured in the attract race -- and those sequences appear **nowhere** in
module 7. They are **module 3's pattern 1, channels 0 and 1**, which a
search of every module, pattern and channel in the cartridge finds at once.
Module 3 has **two** channels; module 7 has eight. Module 7's own notes
were on channel 2, slot 82, over and over, exactly as its data says.

**And a race is not the renderer's level.** Section 38: the music volume is
`min(8 * s, 63)` at a scene start and `min(9 * s, 63)` in the refresher, so
a race runs at 32 where the renderer computes 36 -- eight ninths.

> Three sources of error, all of them in the measurement, and none in the
> renderer. The lesson is cheap to state and was expensive here: **check
> what is playing before comparing against it.** The player's first word is
> the module's own ROM address, which settles it in one read a frame.

### The clean measurement

Section 35's method removes all three at once. The module the menus play
comes from one `movs r0, #3` at `0x0810C204`; pointing it at 7 makes the
menus ask for module 7, at the menus' volume of 36. Every frame is then
checked against the player's module pointer and only the frames that pass
are counted.

**The engine's buffer peaks at 35** -- the renderer's own figure, exactly.

So the same method was run for all nine modules, 7,363 to 9,000 valid
frames each, in forty-second visits between attract races:

| module | the engine's peak | the render's | over the rows both played |
|---|---|---|---|
| 0 | 22 | 22 | 22 / 22 |
| 1 | 23 | 23 | 23 / 23 |
| 2 | 18 | 18 | 18 / 18 |
| 3 | 26 | 26 | 26 / 26 |
| 4 | 22 | 23 | 22 / 23, and 22 / 22 once section 40 reads the loop |
| 5 | 22 | **29** | **22 / 22** |
| 6 | 27 | 28 | 27 / 27 |
| 7 | **35** | 34 | 35 / 34 |
| 8 | 18 | 18 | 18 / 18 |

Module 5's 29 is the window, not the level: over a whole run the render
reaches a moment the engine's visits never covered, and on the rows the
engine did play both peak at 22. That is what the fourth column is for --
compare per row and the rows nobody reached drop out instead of counting
against one side.

| module | rows in common | exact | within 2 | mean &#124;difference&#124; |
|---|---|---|---|---|
| 0 | 354 | 314 | 350 | 0.21 |
| 1 | 298 | 270 | 289 | 0.26 |
| 2 | 445 | 395 | 433 | 0.26 |
| 3 | 355 | 296 | 319 | 0.63 |
| 4 | 352 | 242 | 340 | 0.48 |
| 5 | 355 | 313 | 344 | 0.25 |
| 6 | 280 | 263 | 274 | 0.14 |
| 7 | 767 | 154 | 624 | 1.52 |
| 8 | 235 | 185 | 229 | 0.33 |
| **all nine** | **3,441** | **2,432** | **3,202** | **0.59** |

> **These are the figures with the rows keyed properly and nothing else
> changed.** Section 40 then reads the engine's pitch chain and its loop
> arithmetic into the renderer and improves them to **2,589 exact of the
> same 3,441, mean 0.53**, with the peaks agreeing exactly on eight of the
> nine; module 8 goes to 222 and module 4 to 333. The table there is the
> current one.

2,975 of the 3,441 are within **one** unit of 127. The buffer is read after
the frame runs while the row is read with it, so the reading lags by a row;
that shift was **scanned, not assumed**, over −3..+3, and the same **+1**
wins in **9 of 9** modules, which is what a reading artefact looks like and
not what a difference in the sound looks like.

### The row length, which is two truncations

Chasing the drift that made the first comparison refuse to align -- the
best correlation over 150 offsets was 0.135 -- turned up a real fault in
the renderer. The driver's rate-change routine computes

    [player + 0x1C] = (tempo * 50) / 125            ; truncated
    [player + 0x24] = (speed * rate) / [player + 0x1C]
    [player + 0x30] = [player + 0x24] / speed

so a row is **`(speed * rate) // ((tempo * 50) // 125)`** samples, two
truncations in series, where the renderer used `round(rate * 2.5 / tempo)`
per tick and multiplied by the speed. The two agree only when `tempo * 50`
divides by 125, which is to say when the tempo is a multiple of five.

Read off the player with the literal pointed at each module in turn, the
law is **exact in all nine**:

| module | channels | speed | tempo | rate | divisor | row | ms | the old model |
|---|---|---|---|---|---|---|---|---|
| 0 | 2 | 6 | 125 | 10,512 | 50 | 1,261 | 119.96 | 1,260 |
| 1 | 2 | 6 | 107 | 10,512 | 42 | 1,501 | 142.79 | 1,476 |
| 2 | 1 | 6 | 160 | 10,512 | 64 | 985 | 93.70 | 984 |
| 3 | 2 | 6 | 125 | 10,512 | 50 | 1,261 | 119.96 | 1,260 |
| 4 | 2 | 6 | 125 | 10,512 | 50 | 1,261 | 119.96 | 1,260 |
| 5 | 2 | 6 | 125 | 10,512 | 50 | 1,261 | 119.96 | 1,260 |
| 6 | 2 | 6 | 100 | 10,512 | 40 | 1,576 | 149.92 | 1,578 |
| **7** | **8** | 3 | 117 | **21,024** | 46 | 1,371 | 65.21 | 685 against 675 |
| 8 | 1 | 6 | 120 | 10,512 | 48 | 1,314 | 125.00 | 1,314 |

Two checks fall out of the table. **Module 3's row is 1,261 samples, which
is 119.96 ms** -- the figure section 4 measured off a capture and the
one-step model missed by a tenth of a millisecond, having given 1,260. And
module 7's tempo of 117 loses 0.8 of a divisor in the first truncation,
which is a drift of a row every forty: the reason no offset could align the
two series.

The renderer computed from then on the engine's row and put its remainder, at
most `speed - 1` samples, on the row's last tick (until section 106, where
the ticks run on as the engine's). Rendered both ways over the
same twenty seconds:

| module | samples that moved | peak, before → after |
|---|---|---|
| 0 | 89.31% | 22 → 22 |
| 1 | 82.00% | 23 → 23 |
| 2 | 86.16% | 18 → 18 |
| 3 | 93.01% | 26 → 26 |
| 4 | 87.11% | 22 → 18 |
| 5 | 88.34% | 22 → 22 |
| 6 | 76.62% | 18 → 19 |
| 7 | 87.13% | 35 → 34 |
| **8** | **0.00%** | 18 → 18 |

Nearly everything moves, because a row one sample longer shifts every row
after it. **Module 8 is the control**: its tempo of 120 is one the two laws
agree on, and not one sample of it moved. Module 3's peak is still 26,
which is still the engine's.

### The rate belongs to the module, not the scene

Section 26 read two rings and called them "the menus" and "a race". The
table above says otherwise: **module 7 runs at 21,024 Hz on the very screen
that runs module 3 at 10,512**, with nothing changed but the one literal.
Eight of the nine modules ask for rate index 0 and module 7 alone for index
4 -- and module 7 is also the only module of eight channels, the others
having one or two.

### Limits

- **The engine's per-row peak is biased up.** It is the maximum over whole
  frames, and a row is 3.9 frames at module 7's tempo, so a frame that
  straddles two rows lends its peak to both. The renderer's per-row peak is
  exact. That is the likeliest reason the median ratio over rows is 0.92
  and module 7 reads 35 against 34.
- ~~**Module 8 is the worst agreement per row**, mean 2.02 of 127 with 76
  of 191 rows exact, and its row length was already right, so whatever that
  is, it is not the row law. One channel, 191 rows in common, unread.~~
  **Section 40: it was the key.** Module 8 is the only module whose
  patterns break early, so `order * 64 + row` was offset by sixteen rows a
  pattern; keyed by the render's own trail, and with the engine's pitch
  chain and loop read in, it is 222 of 235 rows exact at a mean of 0.16,
  and **module 7** is now the worst at 1.48.
- The engine's windows are not continuous: between 7,363 and 9,000 frames a
  module, in visits of about forty seconds, because the attract race
  interrupts and the module pointer changes. Rows nobody reached are
  dropped, not counted.
- ~~**Where the rate request comes from is unread.** The accessor that
  writes it, `0x08136114`, has **no** Thumb caller in the cartridge, so the
  index reaches `[engine + 0x24]` by some other path.~~ **Read in section
  42**: by no path at all at runtime. The index is `r1` of the engine's
  initialiser, one of five literal arguments in the game's facade, and the
  site that passes 4 is reached only when the sound id switches to **7** --
  three copies of one immediate, which moving to 6 moves the rate with
  it.
- ~~Where the engine puts the row's remainder inside the row is not
  measured;~~ **Measured in section 90**: nowhere. The engine runs two
  phase accumulators, the row at `[player + 0x20]` and the tick at
  `[player + 0x2C]`, both carrying their overshoot, so the tick grid slides
  against the row grid by the remainder every row -- 460 of 460 row turns
  step by `-(row mod speed)`. What was unmeasured was:
  the renderer put it on the last tick, until section 106. It is at most
  `speed - 1` samples, under a millisecond.
- The renderer still writes every module at 10,512 Hz. For module 7, whose
  engine rate is 21,024, its row of 685 samples is the same law at its own
  rate and half a sample short of the engine's 1,371 a row.
- One emulator, this cartridge, these frames.

## 40. Module 8, which was my own key, and the two pieces of arithmetic it turned up

Section 39 left module 8 as the worst agreement of the nine -- a mean of
2.02 of 127 with 76 of 191 rows exact -- and noted that its row length was
already right, so whatever it was, it was not the row law. It was not the
renderer either. It was the key.

### The one module whose rows I had mis-keyed

Module 8 is the simplest thing in the cartridge: **one** channel, one note
at row 0 of each pattern -- tag `0x18` on slot 88 for pattern 0 and slot 89
for the others -- and rests on every other row. Both slots are 45,864 bytes
with no loop, so nothing about it involves summing channels.

It is also **the only module in the cartridge whose patterns break early**.
All five break at row 47, so it renders **240** rows where
`order * 64 + row` expects 320, and the engine agrees with the break: it
plays rows 0..47 of each of the five orders. Keyed against
`order * 64 + row`, the two series were offset by sixteen rows a pattern
after the first.

`render()` now reports its own **trail** -- the `(order, row)` of every row
it lays -- so a comparison keys by the sequencer's place instead of
assuming it. Keyed that way module 8 reads **185 of 235 rows exact at a
mean of 0.33**, and the other eight modules, which break nothing, do not
move by a single row: that is this correction's control.

> *A harness that mis-keys one asset looks exactly like an engine that
> disagrees about it.* The tell was there to be read -- the renderer had
> been reporting `broke: 5` for module 8 all along.

### The pitch chain, implemented instead of approximated

With the key fixed, module 8's remaining difference was one unit of step:
the engine's channel held **5,933** where the renderer computed **5,932**.
So the steps were swept properly -- every `(slot, step)` pair the engine
was seen to use, in all nine modules, with the literal pointed at each --
and compared against the renderer's model:

| | steps | the renderer's float model |
|---|---|---|
| all nine modules | **100** | **69** |

The misses are of two kinds. Module 4's four, on slot 49, and module 8's
three are **one unit low**, which is what truncating a float power of two
does. Module 7's twenty-four are a **factor of two**: that module runs at
21,024 Hz and the model computes for 10,512, which it has no parameter for.

Section 32 had already read the engine's own arithmetic. The one thing it
left implicit is that the note field the index is built from is **twice the
tag**, because a tag moves two semitones:

    note   = 2 * tag + (1 if bit 7 else 0)
    index  = 7616 - 64 * (note + semi - 2) - (fine >> 1)
    octave, rem = divmod(7680 - index, 768)
    step   = (((rates[rem] << 2) >> (7 - octave)) << 12) / rate

That reproduces **all sixteen** tags of the renderer's own measured table
on slot 24 exactly -- 1,923 through 10,881 -- and **100 of the 100** steps
the engine played. The renderer now computes it, which takes module 8 to
**222 of 235 rows exact at a mean of 0.16**.

> The float model is still there for the tools that hold no ROM, and still
> one unit low on nine of a hundred. `step_for` takes the engine's table as
> an argument and uses the chain when it is given one.

### The loop, which plays the tail first

The pitch fix left module 4 two units **under** the engine where it had
been one over. Module 4 plays slot 49, one of only three looping slots in
the bank and one of two whose loop does not end where the sample does:

| slot | length | loop | the tail |
|---|---|---|---|
| 12 | 13,347 | 10,290 + 3,057 | 0 |
| **49** | 5,046 | 519 + 4,526 | **1** |
| **87** | 14,167 | 4,592 + 9,539 | **36** |

Read off the engine's channel, its three words are **the sample's end**
(`length * 4096` at `+0x0C`), **the loop start in bytes** (`+0x10`) and the
**loop length** in 20.12 (`+0x14`). And the ARM mixer's wrap, which section
37 read instruction by instruction, uses them like this:

    add r3, r3, ip   ; the sample base += the loop start, once
    mov ip, #0
    sub r4, r4, sl   ; the position loses the end it just passed
    mov sl, r0       ; and the end becomes the loop length
    tst sl, sl ; beq done

So the engine plays the sample **to its own end** and only then jumps into
the loop, where the renderer wrapped at loop start plus loop length and
never played the tail -- a drift of one byte a loop on slot 49 and 36 on
slot 87, accumulating. The renderer now does what those five instructions
do, which takes module 4 to **333 of 352 rows exact at a mean of 0.10**,
and its peak to the engine's **22**.

### The three corrections, and where the level stands

Each measured on the same 3,441 rows:

| | rows exact | mean &#124;difference&#124; |
|---|---|---|
| keyed by the trail | 2,432 | 0.59 |
| and the engine's pitch chain | 2,506 | 0.57 |
| and the engine's loop | **2,589** | **0.53** |

| module | rows | exact | within 2 | mean | the engine's peak | the render's |
|---|---|---|---|---|---|---|
| 0 | 354 | 314 | 350 | 0.21 | 22 | 22 |
| 1 | 298 | 270 | 289 | 0.26 | 23 | 23 |
| 2 | 445 | 395 | 433 | 0.26 | 18 | 18 |
| 3 | 355 | 296 | 319 | 0.63 | 26 | 26 |
| 4 | 352 | 333 | 348 | 0.10 | 22 | 22 |
| 5 | 355 | 313 | 344 | 0.25 | 22 | 22 |
| 6 | 280 | 263 | 274 | 0.14 | 27 | 27 |
| 7 | 767 | 183 | 631 | 1.48 | **35** | 34 |
| 8 | 235 | 222 | 227 | 0.16 | 18 | 18 |

**The peaks now agree exactly on eight of the nine**, module 7 alone
sitting one unit under, and 3,007 of the 3,441 rows are within one unit of
127.

### Limits

- **Module 7 is now the worst row agreement**, 1.48 of 127, and the
  explanation of section 39 applies to it most: its row is 3.9 frames where
  a 10,512 Hz module's is 7 to 9, so a frame straddling two rows imports
  twice as much of its neighbour; and the renderer writes it at 10,512
  where the engine runs it at 21,024. **Section 41 settles which**: at its
  own 21,024 Hz it goes to 485 of 767 rows exact at a mean of 0.60, and its
  peak reaches the engine's 35. The rest is the frame granularity.
- ~~**The slides and the vibrato still scale the step**, by a float power
  of two, where the engine adds its excursions to the **index** before the
  table lookup (section 32).~~ **Moved onto the index in section 41**, and
  the two measured ladders this spec holds now come out exact rather than
  approximate: 21 of 21 vibrato phases and 18 of 18 slide steps. The
  renderer's whole pitch state was then matched against the engine's words
  row for row -- index, both excursions, their total and the step -- on
  4,134 of 4,134 rows of module 7.
- The loop's first wrap is read from the ARM listing and its three fields
  from the channel; **no wrap was caught in the act**. The window that
  watched slot 49 for 436 frames never saw the position pass the sample's
  end, because the note retriggers first.
- `step_for` keeps the float model when it is given no table, which is how
  `extract_audio_samples.py` and `find_sample_pitch.py` still call it, so
  their recorded evidence is unchanged and still one unit low where it was.
- Nine modules, one emulator, these frames.

## 41. The vibrato and the slides moved onto the index, and what that left

Section 40 closed with the pitch effects still scaling a step by a float
power of two where the engine adds its excursions to the **index** and then
looks the table up. Only **module 7** uses them at all -- one portamento
up, ten down, ten tone portamentos, sixteen vibratos -- and it was also the
worst row agreement of the nine, 1.48 of 127, so the two were worth putting
together.

### The engine's two excursions, and which is which

Section 32 named the fields as "the vibrato and the slide" in the order
`+0x80`, `+0x84`. The values say the opposite. Captured over 4,200 frames
of module 7, `+0x80` took 0, ±4, ±8, ±16, ±64, ±128, 60, 120, 180 and 240
-- ramps -- while `+0x84` took 0, 1, 4, 6, 8, 10 and −12..−15, which is
exactly the range a vibrato of depth 2 can reach, since `(2 * 255) >> 5` is
15. Traced row by row, the one that ramps is on the rows that carry a
portamento and the small one is on the rows that carry a vibrato. **So
`+0x80` is the slide and `+0x84` is the vibrato.** They were never both
non-zero at once in this cartridge.

And the sum is the step, exactly:

    step == chain(index + [channel + 0x80] + [channel + 0x84])

on **21,629 of 21,629** readings -- every frame of every sounding channel in
the capture. The index counts downward, so a **positive** excursion is a
**lower** pitch.

### The three rules, read off the traces

| | what the engine's channel did |
|---|---|
| a note | sets the index and clears **both** excursions: `+0x80` read 0 on every row that carried one |
| a slide | `+0x80 += ∓value * 4` a tick -- four index units is the half rung section 22 measured -- twice over a three-tick row, and it **persists** after the effect stops, until the next note |
| a tone portamento | moves `+0x80` toward `target - index` and **clamps** there: value 48 on a distance of 64 landed on −64 in one move and stayed |
| a vibrato | writes `+0x84` per tick from its phase; ~~cleared when another effect takes the channel over~~ only a note clears it (section 106) |

The vibrato's own excursion needs no conversion: section 32's pitch unit is
a sixty-fourth of a semitone, which is an eighth of a rung, and eighths of
a rung is the unit section 23 had already measured the vibrato in. The same
`(depth * table[phase >> 2 & 31]) >> 5` is the index excursion as it
stands, positive below phase 32 and negative above.

### What the renderer now carries, and how exactly it matches

A voice holds the engine's index and the two excursions, and its step is
`step_from_index(index + slide + vib)` recomputed whenever any of them
moves. Against the engine's own words, row by row over **4,134** rows of
module 7:

| | rows where a value the engine held is one the model held |
|---|---|
| the index | **4,134** |
| the slide, `+0x80` | **4,134** |
| the vibrato, `+0x84` | **4,134** |
| their total | **4,134** |
| the step, at the engine's rate | **4,134** |

131 rows are dropped, all of them rows where the render had not yet
triggered that voice because the engine joined the module before the
capture window opened; they say nothing either way.

The two measured ladders this spec already held come out **exact** rather
than approximate, which is the clean statement of what the change buys:

| | the float model | the index |
|---|---|---|
| the vibrato trace at depth 15, 21 phases | within 2 steps | **21 of 21 exact** |
| the three slide ladders, 18 steps | within 0.2 per cent | **18 of 18 exact** |

### And the rate, which was the rest of module 7

Being right about the pitch bought almost nothing on the buffer: module 7
went from 183 rows exact to 187 of 767, with the mean stuck at 1.48. That
is a useful negative -- with the row length, the pitch, the loop and the
excursions all the engine's own, what was left could not be the arithmetic.
Section 40 had named the suspect: the renderer writes every module at
10,512 Hz where the engine runs this one at **21,024**.

`render()` now takes the rate, and `--rate` overrides the default, which is
the rate the engine gives that module. Rendering module 7 at its own:

| | at 10,512 Hz | at 21,024 Hz |
|---|---|---|
| rows exact | 187 | **485** |
| within 1 | 468 | 667 |
| within 2 | 631 | 718 |
| mean &#124;difference&#124; | 1.48 | **0.60** |
| peak against the engine's 35 | 34 | **35** |

### Where the level stands now

| | rows exact | mean &#124;difference&#124; |
|---|---|---|
| keyed by the trail (section 40) | 2,432 | 0.59 |
| and the engine's pitch chain | 2,506 | 0.57 |
| and the engine's loop | 2,589 | 0.53 |
| and the pitch on its index | 2,593 | 0.53 |
| and each module at its own rate | **2,891** | **0.34** |

| module | rows | exact | within 2 | mean | the engine's peak | the render's |
|---|---|---|---|---|---|---|
| 0 | 354 | 314 | 350 | 0.21 | 22 | 22 |
| 1 | 298 | 270 | 289 | 0.26 | 23 | 23 |
| 2 | 445 | 395 | 433 | 0.26 | 18 | 18 |
| 3 | 355 | 296 | 319 | 0.63 | 26 | 26 |
| 4 | 352 | 333 | 348 | 0.10 | 22 | 22 |
| 5 | 355 | 313 | 344 | 0.25 | 22 | 22 |
| 6 | 280 | 263 | 274 | 0.14 | 27 | 27 |
| 7 | 767 | 485 | 718 | 0.60 | **35** | **35** |
| 8 | 235 | 222 | 227 | 0.16 | 18 | 18 |

**All nine peaks agree exactly**, 3,206 of the 3,441 rows are within one
unit of 127, and the mean difference is a third of a unit.

### Limits

- The excursions were read on **one module**, because it is the only one
  that uses the pitch effects. A cartridge that used them differently would
  not be covered by these three rules.
- **What the engine does with a vibrato that simply stops**, with no other
  effect and no new note, is unobserved: nothing in this cartridge does
  that. The renderer clears the excursion when another effect takes over,
  which is what was seen, and leaves it alone on an empty effect column.
- The capture samples **frames**, not ticks: a row of module 7 is 3.9 of
  them, so within a row only three or four of its excursion values are
  seen. The comparison is therefore "a value the engine held is one the
  model held too", not a tick-for-tick identity.
- The means of this table are made by its reading: a video frame's peak is
  filed under the row the frame ends in. Compared byte by byte, seven modules
  were exact already and modules 1 and 7 were not (section 106).
- `rungs()` and `STEP_BY_TAG` are still in the tool: the first is now
  unused by the voice path and the second is what `step_for` falls back to
  for the tools that hold no ROM.
- One emulator, this cartridge, these frames.

## 42. Nothing asks for a rate: the index is an argument, and the id is an immediate

Sections 38 and 39 left this open twice over. The driver has an accessor
that writes the requested rate index -- `0x08136114`, which clamps against
`[engine + 0x1BC8]` -- and it has **no caller** in the cartridge's Thumb,
at any two-byte alignment. So nothing requests a rate at runtime at all.

### The index is an argument of the initialiser

Section 34 had already read it and the consequence was not followed through:
`r1` of the engine's initialiser `0x081366E8` **is** the mixer-rate index.
Five sites call it, and what each passes is a literal:

| site | `r1` | |
|---|---|---|
| `0x080FCD6A` | 0 | |
| **`0x080FCEEC`** | **4** | inside the id switch below |
| `0x080FCF86` | 0 | |
| `0x080FD03C` | 0 | |
| `0x080FD1D2` | 4 | but its function `0x080FD1AC` has **0 callers** |

So exactly **one reachable site** asks for 21,024 Hz.

The initialiser then spends that argument three ways, all in its first forty
instructions: it stores it to **`[engine + 0x1BC8]`**, indexes the
halfword table at `0x087574F2` by twice it for `[engine + 0x1BCC]`, and
passes it as `r1` to the hardware initialiser `0x08135D7C`, which is where
timer 0's reload comes from.

> **That corrects a reading of mine.** Sections 38 and 39 called
> `[engine + 0x1BC8]` "the cap of four". It is not a cap at all: it is the
> index the engine was **built** for, which the accessor would clamp a later
> request against -- a sensible ceiling, since the ring was sized for that
> rate. Measured in both configurations it read exactly the index: 4 when
> the init passed 4, **0** when it passed 0.

### And the id that gets it is one immediate

`0x080FCE90` is the game's only way to ask for a sound id -- **19 call
sites**, among them `0x0810C206`, which is the `bl` after the module
literal section 35 patched. It takes an id in `r0`, compares it with the id
playing at `0x03000048`, and re-initialises the engine only when the switch
**crosses 7**:

    cmp r4, #7 ; bne ...        ; 0x080FCEA4, the id asked for
    cmp r0, #7 ; beq ...        ; 0x080FCEA8, the id playing
    ...                          ; switching TO 7: r1 = 4
    0x080FCF40: cmp r0, #7      ; switching AWAY from 7: r1 = 0

If neither side is 7 the rate is not touched. So **id 7 gets 21,024 Hz and
every other id gets 10,512, by three copies of one immediate.**

Which is testable by moving it. Point all three compares at 6 instead and
ask for each module in turn:

| | module 6 | module 7 |
|---|---|---|
| the shipped `cmp #7` | 10,512 Hz | **21,024 Hz** |
| the same ROM with `cmp #6` | **21,024 Hz** | 10,512 Hz |

The rate followed the immediate and not the module, with the shipped runs
as the controls. `[engine + 0x20]`, `[engine + 0x24]`, `[engine + 0x1BC8]`,
`[engine + 0x1BCC]` and `[engine + 0x1BD0]` all followed it too -- 4, 4, 4,
352, 352 against 0, 0, 0, 176, 176.

> So section 39's "the rate belongs to the module, not the scene" is right
> about where it lands and wrong about why: it belongs to the **id**, and
> the id happens to be the module index because that is what
> `0x03000048` holds. A cartridge that asked for its modules by some other
> numbering would put the fast rate somewhere else entirely.

### Limits

- The caller scans are Thumb `bl` at every two-byte alignment over the
  whole cartridge. An ARM caller, a call through a pointer or a jump table
  would not show -- which is exactly how the mixer of section 37 hid, so
  "no caller" here means "no Thumb `bl`", and the accessor's clamp is
  therefore **unexercised**, not proven dead.
- The id rule was moved for one pair, 6 and 7, with the two shipped runs as
  controls. The other eight ids were not each walked through the switch.
- What the game's 19 sites each ask for, and in what order, is not
  enumerated; only the literal at `0x0810C204` was ever driven.
- The cap at `[engine + 0x1BC4]`, four effect channels, is a different word
  and still `r2` of the same init (section 34); nothing here changes it.
- One emulator, this cartridge, these frames.

## 43. The setting that goes down is not stepped: it is the screen's fade, multiplied

Section 38 found the music setting counting **4, 3, 2, 1, 0** in eight-frame
steps just before a race, with `[engine + 0x1BAC]` following at nine times
each value, and then restored to 4. It also found that **none of the five
stores that can reach the setting steps it by one**, and that the options
screen -- whose row copies could have -- never ran. The countdown has been
carried as an open question for three sections.

It was the wrong question. **Nothing steps the setting.** It is computed.

### The product, and where it is

`0x0810CAB6`, inside a front-end screen handler, does this and then applies
it with the refresher of section 38:

    r1 = |[0x030057DC]|                  ; the front end's fade counter
    r0 = [[0x030058AC] + 0x380]          ; the setting it keeps saved
    [0x0300595C] = (r1 * r0) >> 4        ; and then bl 0x080FD0F8

That is why the field followed at **nine** times each value and not eight:
the refresher is the `min(9 * s, 63)` path, so the countdown was never a
scene start.

`0x030057DC` is the **screen fade counter**. Forty-six stores in the
cartridge can reach it and **every one of them sets it to ±16 or to 0** --
its sign is the fade's direction -- and it walks to zero two units at a
time. The music level simply rides it: with 4 saved, `(|c| * 4) >> 4`
changes every four counter units, which at two units a frame is one step
every **eight frames**. The countdown's shape was the screen's, all along.

And the restore is the same handler's other branch, at `0x0810CAF0`: when
the counter reads 0 it writes the **saved** value straight back and
refreshes.

### Shown by forcing both ends of the product

| forced | the setting's sequence | the law held on |
|---|---|---|
| nothing (the control) | 4, 3, 2, 1, 0, then 4 | **4 of 4** steps |
| the counter to −8 at frame 1632 | 4, 3, 2, 1, 0, then 4 | **4 of 4**, and the step came **four frames early** |
| the saved setting to 8 | 4, **7, 6, 5, 4, 3, 2, 1**, then **8** | **7 of 7** |

The law is checked on each frame where the setting *changed*, because the
handler runs a frame or two after the counter moves; the two readings that
are not steps in each run are the state before the fade starts and the
restore, which is the other branch.

Forcing the saved setting to 8 is the decisive one: it changed the whole
countdown, and `[engine + 0x1BAC]` followed at **63, 54, 45, 36, 27, 18,
9** -- `min(9 * s, 63)` with the clamp biting at s = 7, exactly as section
38 measured it -- and the restore wrote **8**.

> So three of this spec's loose ends were one thing: the audio side never
> touched the setting, and the five stores section 38 enumerated were
> right to be the only ones. What moved it was a **display** counter, read
> by a screen handler, multiplied into an audio setting.

### Why no scan found the handler either

`0x0810C9BC` has **no `bl` caller** in the cartridge. It is a Thumb pointer
in the front end's dispatch table at `0x08786CE4`, beside its neighbours
`0x080FDC61`, `0x080FD5CD` and `0x0810D065`.

> That is the **third** time in this project that a scan for callers came up
> empty because the thing is reached through a pointer: the mixer in RAM
> behind `[engine + 0x38]` (section 37), the rate accessor that nothing
> calls because the index is an init argument (section 42), and now a screen
> handler in a dispatch table. The pattern is worth stating once: *in this
> engine and this game, "no caller" means "not called by a `bl`", and the
> next question is always which table holds the pointer.*

### Limits

- ~~**What steps the fade counter by two is still outside reach.**~~ **`Game_RunFrame` steps
  `gScreenFade` by two towards 0, every frame** (`FADE_STEP`, `src/game/game_frame.c`).
  Of the 46
  stores that can reach it, every one sets ±16 or 0; the stepper writes
  through a pointer no address-keyed scan can follow, the same blind spot
  as above, and it is a **display** question rather than an audio one.
- The product was exercised at one fade, the one before a race, with two
  forced values and one control. Other screens' fades were not driven.
- ~~`profile + 0x380` is read as the saved setting because the fade scales
  it and the restore writes it back; nothing here reads **who** saves it
  there or how it relates to the nibble at profile + `0x14E` that section 38
  read.~~ **Read in section 44**: another screen handler, `0x0810C018`,
  snapshots the live setting into it along with three other IWRAM words, and
  it is a working copy rather than the persistent nibble -- which read
  `0x00` throughout these walks, so the nibble path is exact as arithmetic
  and unexercised on the machine.
- The handler does a great deal besides -- it is a screen's whole
  per-frame update -- and only its fade arithmetic was read.
- One emulator, this cartridge, these frames.

## 44. Who puts the setting in the profile, and why that word is not the saved one

Section 43 left two things: who writes `profile + 0x380`, the word the fade
multiplies, and how it relates to the nibble at `profile + 0x14E` that
section 38 read into the live setting. Both answers are short.

### A second screen handler, in the same table

`0x0810C062`, inside the handler at **`0x0810C018`**, snapshots four IWRAM
words into four consecutive profile words and then clears three of the
sources:

| profile | from |
|---|---|
| `+0x374` | a word the handler computed earlier |
| `+0x378` | `[0x030000B4]`, then zeroed |
| `+0x37C` | `[0x03005590]`, then zeroed |
| **`+0x380`** | **`[0x0300595C]`, the live music setting** |

It also clears `[0x030061D4]`, `[0x03006168]`, `[0x03006130]` and
`[0x03006154]`. So the word the fade scales is a **context save**, written
when that screen runs -- the trace put 4 there at frame **1470**, a hundred
and sixty frames before the fade started.

And like the fade's handler, `0x0810C018` has **no `bl` caller**: it is a
Thumb pointer at `0x08786C7C`, twenty-six entries before the fade's own at
`0x08786CE4` in the same dispatch table. Two neighbours in one table, one
saving the setting and one fading it.

### Shown by forcing the source

| forced | the profile then held | the setting's sequence |
|---|---|---|
| nothing (the control) | 4 | 4, 3, 2, 1, 0, then 4 |
| the **live** setting to 6, at frame 1465 | **6** | 6, **5, 4, 3, 2, 1, 0**, then **6** |

Forcing the live word five frames before the snapshot put 6 in the profile,
and the fade then scaled 6: `[engine + 0x1BAC]` followed at 45, 36, 27, 18,
9, 0 and the restore wrote 6. The snapshot's source is the live setting, not
the profile's own nibble.

### Which is the answer to the second question too

`profile + 0x14E` and `profile + 0x380` are different kinds of thing:

- **`+0x14E`** is the **persistent** pair of nibbles -- low for the music,
  high for the effects -- that the options screen packs and the profile
  loader at `0x0810F708` unpacks into the two live words (section 38).
- **`+0x380`** is a **working copy** of the live music word, taken by a
  screen handler and read by one other, the fade.

Nothing links them directly, and in these walks nothing could have: the
byte at `+0x14E` read **`0x00` from boot to the race**, every frame. This
cartridge was run without a save file, so the live setting's 4 is the
**default** written at `0x0812BDCA`, and the nibble path of section 38 --
which is exact as arithmetic -- was never exercised on the machine at all.

> *A word that holds a setting is not necessarily where the setting lives.*
> One is what the game remembers, the other is what a screen borrowed.

### Limits

- ~~The first word of the block, `+0x374`, comes from a register the handler
  computed further up; what it is was not read, and the four IWRAM words it
  clears are named by address only.~~ **The four words are the player's car, its paint, its window
  tint and the music's volume** (`keptCar`, `keptPaint`, `keptWindowTint`, `keptMusicVolume`,
  `include/global.h`). `Title_Open` keeps them. `Title_Leave` puts back the first three, and `Title_Run`
  the volume, once its fade is over (`src/game/title_effects.c`):
  the film of the title drives another car. The four it clears are
  `gTitleEnding`, `gPlayerCars`, `gPlayerPaints` and `gPlayerTints`.
- ~~**The nibble path is still unexercised.** `+0x14E` read zero throughout,
  so the loader at `0x0810F708` was never seen to feed the live word; a run
  from a save file is the discriminating experiment, and it was not
  driven.~~ **Section 45 ran it** -- by nopping the checksum compare that
  refuses an erased save, which made the loader split the `0xFF` it read
  into 15 and 15 -- and corrects this section twice over: the byte is at
  **block + `0x14E`**, not profile + `0x14E`, and a save still could not be
  seeded into this core, so the game has never been seen running from one.
- One screen's save and one fade, at one scene change, with one forced value
  and one control.
- The handler does far more than this block; only the four stores and the
  clears were read.
- One emulator, this cartridge, these frames.

## 45. The save, read and gated -- and the nibble split run at last, on the wrong byte

Section 44 named the experiment: run the game from a save, so the loader at
`0x0810F418` would feed the live settings from the profile's nibble instead
of the defaults. This section does the reading, runs the split on the
machine for the first time, and **fails** at the one thing it set out to do,
for a reason worth recording.

### A correction first: the nibble is not in the profile

Sections 38 and 44 both said "profile + `0x14E`". That is wrong. The
loader's own `r8` is the **504-byte save block** the checker read, and the
byte it splits is at **block + `0x14E`**:

    0x0810F708  r2 = 0x0300595C
                r0 = 0xA7 << 1 = 0x14E ; add r0, r8 ; ldrb r1, [r0]
                [0x0300595C] = r1 & 0x0F        ; the music
                [0x0300554C] = (r1 >> 4) & 0x0F ; the effects

Section 44's measurement of `profile + 0x14E` -- `0x00` from boot to the
race -- was therefore a reading of an unrelated word. Its conclusion still
stands, for the reason this section gives instead.

### The save, and the gate

The cartridge declares **`EEPROM_V124`** at ROM `0x08756E4C`. The checker at
`0x0810F808` allocates 504 bytes, masks the interrupt enable, and reads
**63 pages of 8 bytes** bit-serially -- the routines at `0x081359A4` and
`0x08135BC8`, with DMA3's source register `0x040000D4` named right before
them -- then:

    sum = the bytes at block + 0x000 .. 0x1F3
    if sum + 0xBADDC0DE == the word at block + 0x1F4:
        0x0810F418 applies the profile

So **a save is accepted only when its own checksum agrees**, and the magic
constant is `0xBADDC0DE`. 63 × 8 is 504, which is 500 summed bytes plus the
four of the checksum: the block is exactly its own payload and its sum.

The checker runs **by itself at boot**: the flag at `0x03006264` reads 1
from frame **6 to 55** while the wait-state register toggles, which is the
EEPROM reads happening. In this core the read comes back `0xFF`, the sum
fails, and the defaults of section 38 stand -- which is why no walk here
has ever seen the nibble feed the live words, exactly as section 44 said
and now for a read reason rather than an unread one.

### The split, run on the machine

`0x0810F916` is the `bne` that refuses a bad save. Turned into a `nop`, the
loader runs on whatever the read returned:

| | the live settings |
|---|---|
| the compare intact, any planting | 4 and 8 -- the defaults |
| the compare nopped | **15 and 15** |

Fifteen and fifteen are the two nibbles of **`0xFF`**, the byte the read
returned. So section 38's arithmetic -- the low nibble to `0x0300595C`, the
high to `0x0300554C` -- **ran on the machine for the first time**, and it
is what section 38 read off the instructions.

### What could not be done

A chosen nibble could not be got in. The save block was forged -- the byte
at `+0x14E` set and the checksum at `+0x1F4` computed -- and planted into
the core's save buffer **five** ways:

- before any frame ran at all,
- at frame 8, before the game's first EEPROM access,
- at frame 300 and at frame 1650,
- and tiled over all **131,072** bytes the core offers, so that any
  512-byte-aligned window would have held it.

Every one left the read at `0xFF`, and the buffer read back as the core's
own content afterwards. **This harness cannot seed the save from outside
after the core's own initialisation**, so the game was never made to accept
a save. That is a limit of the emulator plumbing here, not of the game: the
gate, the block, the checksum and the split are all read, and the only
missing step is a save the core will serve.

> The positive control matters here: the trampoline does fire. Calling the
> volume accessor through it at the same moment zeroed `[engine + 0x1BAC]`
> where the control kept 32, so the checker was genuinely called -- the save
> it read was simply erased.

### Limits

- **No save was loaded.** Everything about a *valid* save is read from the
  code and from one forged block that the core would not serve; nothing here
  shows the game running from a real one.
- The nibble split was exercised on `0xFF`, which is the one byte value that
  cannot distinguish the low nibble from the high. The two destinations are
  told apart by the instructions and by section 38's defaults, not by this
  run.
- Nopping the compare is a patch of the cartridge: it shows what the loader
  does with a block, not that the game would ever accept that block.
- The checker's two other callers, `0x0811372E` and `0x08113EDE`, were never
  reached; only the boot one and the forced call ran.
- One emulator, one core's save plumbing, these frames.

## 46. Mode B, authored: a module written in its own coordinates

Sections 33 and 34 read mode B and entered it from outside, and left one
thing missing: a module authored for it. What they had was this cartridge's
notes read as mode-B coordinates, which come out nearly two octaves low --
a statement about the wrong data, not about the mode. This section writes
the right data.

### The fork is three fields, in this order

```
0x08137E02   ldr r0, =0x030065DC      ; the player
0x08137E06   ldr r0, [r0, #4]         ; the mode word
0x08137E08   cmp r0, #0
0x08137E0A   beq 0x08137E80           ; mode A: bl 0x08135CC8
0x08137E12   ldrsh r0, [channel + 0x5E]   ; the slide
0x08137E14   cmp r0, #0
0x08137E16   bne 0x08137E20           ; non-zero: the divide
0x08137E1A   ldrsh r0, [channel + 0x44]   ; the fine
0x08137E1C   cmp r0, #0
0x08137E1E   beq 0x08137E68           ; both zero: the straight lookup
```

and the two mode-B exits are

```
0x08137E68   step   = [engine + 0x28][note]
0x08137E20   period = [[engine + 0x2C]][note + fine]
             step   = ((0x006C3E1D / (2 * (period + slide))) << 12) / rate
```

### Mode B's note is a period index, and its fine is a rung

| | mode A | mode B |
|---|---|---|
| what a note unit is | a **semitone**, `64 *` the index | a **rung**, one table entry |
| the record's `fine` at `+0x02` | `fine >> 1`, a sixteenth of a rung | whole **rungs**, sixteen times coarser |
| the record's transpose at `+0x0A` | added to the note | **never read** |
| the authorable range | the index's own arithmetic bounds it | 0 to 487, and nothing bounds it |

The last two rows are measurements, not readings of the formula. Setting
instrument 24's fine to 8 moved every authored note up exactly one semitone
-- the entry eight rungs further on -- on **13 of 13** notes. Setting its
transpose from the cartridge's 4 to 36 moved **0 of 13** notes in mode B,
while the same change in mode A moved the index 4296 to 2248, which is
exactly 64 a unit, and the step 4318 to 27420.

> So an instrument's transpose is a mode-A feature. In mode B the note value
> is the whole pitch, and the fine is part of the same ladder rather than a
> finer one.

### The straight lookup is the divide, precomputed nine times

`[engine + 0x28]` is set from a list of **nine pointers** at ROM
`0x0878E7AC`, one per rate on the ladder of section 42, by two stores at
`0x08135E84` and `0x08136188`. Each table is 488 words used and 488 zero,
and the nine tile `0x081389C0` up to the divide routine at `0x08141300`
with nothing in between. `[engine + 0x2C]`, the period table, is set once
at `0x081368DA` and is rate-blind, because the divide takes the rate
afterwards.

Every entry of every table is the other path's arithmetic:

```
table[note] == ((0x006C3E1D / (2 * periods[note])) << 12) / rate
```

on **4,392 of 4,392** entries. That is the same nine blocks
`identify_audio.py` found as "pitch ladders" without knowing what indexed
them, and it names each one's rate **exactly** where section 42's
`first entry * rate ≈ 8,000,000` named it within a per cent -- index 8's
**44,100** included, which is worth keeping because index 8's timer reload
is index 7's 36,314. The data says what the hardware cannot.

### A module authored for mode B, and played

Module 3's channel 0, every pattern, with its note entries rewritten as a
chromatic scale in rungs -- 288, 296, ... 384, then the table's last entry
and the first one past it -- and instrument 24's fine cleared so the note
start takes the lookup. A note value is twice the tag plus bit 7 of the
instrument byte in both modes, so rung 288 is tag 144 with bit 7 clear.
Channel 1 was left exactly as the cartridge wrote it.

| rung | 288 | 296 | 304 | ... | 376 | 384 | 487 | 488 |
|---|---|---|---|---|---|---|---|---|
| the step the engine used | 6115 | 6458 | 6841 | | 11516 | 12230 | 25593 | **0** |
| what the table holds | 6115 | 6458 | 6841 | | 11516 | 12230 | 25593 | -- |

**15 of 15** notes at the step its own table holds, at the menus' 10,512 Hz,
and channel 0 played them **in the order they were written**: 288, 296 up
to 384, then 487, then 488, then round again. Rung 488 is one past the
table and reads its zero padding: the step is 0 and the channel goes
silent, which bounds the authorable range at 0 to 487 -- 60.875 semitones.

> This is the thing sections 33 and 34 could not show: **mode B plays data
> authored for it**, note for note, at the pitch the author chose.

As tuning, the authored octave measures **+1200.00 cents** at 10,512 Hz and
+1200.28 at 21,024, and its twelve semitones run 93.6 to 106.0 cents. The
jitter is the period table's own: integers, and coarse at the top, where
period 55 to 54 is a third of a semitone.

### Which path ran: the pointer forged

Reading the step and finding it in the table proves nothing about which code
produced it, because both paths produce the same number. So
`[engine + 0x28]` was repointed at the ladder's 44,100 Hz table while the
mixer stayed at 10,512, in the same frames:

| | the authored notes, fine 0 | the cartridge's note on channel 1, fine 112 |
|---|---|---|
| the pointer as shipped | 6115 for rung 288 | 2437 |
| repointed at 44,100 | **1457**, the forged table's entry | **2437**, unmoved |
| what the forged table says | 1457 | 258 |

**16 of 16** authored states followed the forged pointer; channel 1 did not
move, because its fine of 112 sends it down the divide, which never reads
that pointer. One run, both paths, each shown by what it ignored.

### And mode A cannot read mode B's data at all

The same patched cartridge in mode A, which reads those bytes as semitones:

```
index = 7616 - 64 * (288 + 4 - 2) = -10944
```

**13 of 13** indexes underflowed -- 48448 to 54592 as halfwords -- and the
step was **0** on every one of them. Section 34 measured the other
direction and found mode A's data 20.9 semitones low in mode B; this
direction is not a transposition at all. The channel is silent.

> The two modes are not two readings of one format. Each one's data is
> unusable in the other, and in mode A's case it does not even sound wrong.

### One ladder, rounded twice

The two coordinate systems do describe the same ladder. One reading
coincides exactly -- mode A's index 4296 and mode B's rung 240 both give
step 4318 at 10,512 Hz and 2159 at 21,024 -- which suggests

```
rung = (6216 - index) / 8
```

and that is a coincidence of rounding, not an identity. Swept over the
constant and measured in hertz before the mixer divide, across all 488
rungs:

| offset | mean error | worst |
|---|---|---|
| 6208 | 14.72 cents | 22.83 |
| **6216**, the multiple of eight | **3.94 cents** | **18.15** |
| **6218**, the best fit | **2.60 cents** | 21.24 |
| 6224 | 10.35 cents | 30.66 |

and as integers the two ladders agree on only 98 of 488 steps at 10,512 Hz,
146 at 21,024, 197 at 44,100. So the conversion is good to a few cents and
no better: mode A reads one octave of rates and shifts, mode B divides an
integer period, and the two roundings do not meet.

The period table itself, measured as tuning: eight rungs average **100.15
cents** and range 81.8 to 123.7; ninety-six average **1201.40** and range
1192.04 to 1215.97; the whole table spans **60.84 semitones**, 1,955 Hz to
65,683 Hz at the Amiga clock.

### Limits of this section

- The authored module is module 3 with its channel 0 rewritten, not a module
  built from nothing: the headers, the order list, the volume column and the
  effect column are the cartridge's own. What was authored is the pitch.
- Mode B is still entered by writing one word from outside. Section 34's
  scan stands: no store in this cartridge can reach it.
- Every reading here is at the menus' **10,512 Hz**, because that is where
  the walk ends. The 21,024 Hz figures are computed from the cartridge's own
  tables, not played.
- `render_audio.py` implements mode B's two paths, its coordinate map and the
  authoring helper, and checks them against these readings; it does **not**
  render in mode B. There is no `--mode` switch.
- The divide path was exercised at fine 8 and fine 112 only. Mode B's own
  slide at `+0x5E` was never authored, and its vibrato was measured in
  section 34 rather than here.
- Channel 1 was left as shipped in every run, so the authored data was heard
  beside mode-A data rather than alone.
- One emulator, these frames, this cartridge.

## 47. The compressed flag has no reader, and the engine has a second mixer

Section 30 forced the effect record's flag at `+0x14` to 1, watched four
channel words appear that the unflagged path never writes, and read them as
**decoder state for a four-bit sample**. That inference is what this section
set out to confirm by authoring a compressed sample, the way section 46
authored a module for mode B. It does not survive: the fields have no
reader, and looking for one turned up something else the engine can do.

### The mixer is not copied into RAM; the BIOS unpacks it

Section 37 found the mixer running at IWRAM `0x03005B10` and named ROM
`0x08141428` as its source, because the bytes match. The installer says
otherwise -- it is three instructions of substance:

```
0x08136544   r1 = [engine + 0x38]          ; the block to unpack into
0x0813654C   r0 = [config + 0x18]
0x08136552   r0 == 0 -> source 0x0814158C, bl 0x08141584
0x08136568   r0 == 1 -> source 0x08141634, bl 0x08141584
```

and `0x08141584` is two halfwords: `svc #0x11`, `bx lr`. That is
**LZ77UnCompWram**, with `svc #0x12` sitting beside it at `0x08141588`. So
the routine is an **LZ77 stream** in the cartridge: 168 bytes at
`0x0814158C` unpacking to the 160 that run, byte for byte what the machine
holds.

> And `0x08141428` is a **different build of the same routine**, one word
> out of forty apart. At offset `0x24` the plain copy has
> `ldr fp, [pc, #-0x34]` where the stream has `mvn fp, #0`; the pool word it
> would load is `0x00000FFF` at `0x08141420`, sitting between `0x12345676`
> filler. That load is position-dependent -- installed at `0x03005B10` it
> would read 8 bytes *below* the block -- which is presumably why the
> shipped stream turns the literal into an immediate. `fp` is never read
> either way. Section 37's `MIXER_PATCHED_WORD` had the word right and the
> direction wrong: nothing patches a copy, there are two encodings and the
> compressed one is the one that runs.

`0x08136400`, which hands out the block, is the engine's **bump
allocator**: round the size up to four, bump `[engine + 0x30]`, memset the
block to zero, bump a counter in the caller's word, return the old top. It
is called for the mixer's code, then twice more for the ring's two halves,
and once more for a 740-byte block into `[engine + 0x3C]` when its caller's
second argument is non-zero -- which in this cartridge it never is, and
section 52 shows it never can be: that argument is a constant zero.

### One configuration word, two mixers

`[config + 0x18]` is stored to `[engine + 0x1BF4]`, and three things read
it:

| | mode 0, which the game passes | mode 1 |
|---|---|---|
| the allocation | `0xA0`, 160 bytes | `0x3EC`, **1,004 bytes** |
| the stream | `0x0814158C` | `0x08141634` |
| how the mix calls it | `0x08136E8C`, **once per channel**, `r0` = the channel record | `0x08137054`, **once**, `r0` = `sp` |
| the sizing it must pass | `samples * 2 + 0xA0` | `samples * 2 + 0x3EC` |

The sizing is a gate at `0x081367A6`: the sum is compared against
`[config + 0x04]`, the work buffer's size, and the initialiser returns
**-1** if it does not fit. The game passes `0x54C` with the buffer at
`0x03005B10`, and at the menus' 176 samples a frame mode 1 needs
`352 + 1004 = 1356`, which is `0x54C` **exactly**.

The list the single-pass mixer reads is built at `0x08136EB4`..`0x08136F72`
from each channel record, five words apiece:

```
pointer  = [channel + 0x00] + ([channel + 0x04] >> 12)
gain     = the channel's gain, scaled three times as section 37 read it
position = [channel + 0x04] << 20        ; the fraction, 0.32
step     = [channel + 0x08] << 20        ; its fraction
whole    = [channel + 0x08] >> 12        ; and its integer part
```

terminated by a gain of `0xFF` and a back-pointer word, and the routine
reads them five at a time with `ldr rX, [r0], #4` from `r0 + 0x1C`, carries
the 0.32 position into the pointer with `adcs`, accumulates with `mlane`,
and packs **two output samples per register** with `add r6, r6, lr, lsl #16`.

### Mode 1, run

The five sites that fill the struct write the flag with the very register
that carries the initialiser's second argument:

```
0x080FCD62   movs r1, #0        ; the flag
0x080FCD64   str  r1, [r0, #0x18]
0x080FCD66   movs r2, #4        ; and r1 is still the mixing-rate index
0x080FCD6A   bl   0x081366E8
```

so moving the immediate to 1 asks for **rate index 1** as well: 224 samples,
`448 + 1004 = 1452` against 1,356, the gate refuses, and the engine comes
back as it was memset -- every field zero, no mixer, no rate, silence. That
is the measurement, not a guess. Trampolining the five `bl` sites instead --
set the flag through `r0`, restore `r1`, tail-call the initialiser -- gets
mode 1 with the rate kept:

| | mode 0 | mode 1 |
|---|---|---|
| `[engine + 0x1BF4]` | 0 | **1** |
| needed, of `0x54C` | 512 | **1,356** |
| the routine at `0x03005B10` | 160 bytes, the stream's | **1,004 bytes, the stream's, byte for byte** |
| the ring's halves | `0x03005BB0` / `0x03005C60` | `0x03005EFC` / `0x03005FAC` |
| the bump's end | `0x03005D10` | `0x0300605C`, the buffer's last byte |
| the music | plays | **plays** |

### Where the two mixers differ: one truncation

Mode 0 truncates each channel's product and adds the byte; mode 1
accumulates every channel's product and truncates once. Comparing the
stream each one actually wrote -- the half of the ring that changed, read
every frame -- over 200 frames:

| | mode 0 against mode 1 |
|---|---|
| module 8, **one channel** | 303 of 27,280 bytes differ, 267 of them by one |
| module 3, **two channels** | 12,796 of 27,280 differ (46.9%), **12,740 by exactly one** |

which is the arithmetic: two truncated fractions carry about half the time,
and on one channel there is nothing to carry.

> The one-channel residual of 1.1 per cent took a section of its own, and it
> **is** the packed pair of accumulators borrowing -- section 48. Two
> explanations were refused on the way: the list builder's shortened count,
> since 52 of the differing bytes fall in frames that ran the full 176; and
> the pair itself, on a parity test that was the wrong test, since the
> borrow lands on the third and fourth byte of each group of four, which is
> one even index and one odd.

### And the flag's five fields change nothing

The flagged branch is six stores:

```
0x081375E8   [channel + 0x7C] = record[+0x14]            ; the flag itself
0x081375F6   [channel + 0x0C] = record[+0x04] * 2 - 0x40 ; the end word
0x081375FA   [channel + 0x20] = 0
0x081375FC   [channel + 0x24] = 0
0x08137600   [channel + 0x28] = [channel + 0x00]         ; the sample's base
0x08137606   [channel + 0x2C] = -1
```

`+0x7C` has exactly ~~**two writers**~~ **three** in the cartridge,
`0x081374BE` and `0x081375E6` -- and the note start's clear at
`0x08137ED4`, found in **section 82** once that routine had been read --
and **no reader at all**. The sound region
`0x08140000`..`0x08160000` holds exactly **two** LZ77 streams, and they are
the two mixers. The second mixer's five words a channel come from `+0x00`,
`+0x04`, `+0x08` and `+0x18`, not from these.

So the fields were tested on the machine, five runs with the same tick hook
asking for sound 29 at gain 72 so that the captures are comparable:

| | against | result |
|---|---|---|
| the flag forced to 1 | the flag as shipped | **different** -- section 30's finding |
| the flag forced, all five fields filled with `0x5A5AA5A5` and `0xBEEF` every frame, 3,000 pokes | the flag forced | **bit-identical** |
| the flag forced, but its end-word arithmetic made the unflagged `length << 12` | the flag as shipped | **bit-identical** |
| the gain at `+0x18` zeroed every frame | the flag as shipped | different -- the control |

The pokes landed: the channel read back `0xBEEF` at `+0x7C` and
`0x5A5AA5A5` at `+0x28`. The control says a poke of exactly that kind
reaches the mixer.

> **The end word is the whole of the flag.** Its other five writes are
> written to nothing in this build, and section 30's "four-bit sample with
> decoder state in `+0x20`, `+0x24`, `+0x28` and `+0x2C`" is withdrawn: the
> arithmetic of `length * 2 - 0x40` is still two samples to a byte less a
> 0x40 header, but there is **no decoder in this cartridge** for those
> fields to feed, so a compressed sample cannot be authored for it the way
> section 46 authored a module for mode B. What the engine has instead is a
> second mixer, and that one runs.

### Limits of this section

- Mode 1 was reached by trampolining the initialiser's five call sites.
  Nothing in the cartridge passes 1, and the second mixer fits the work
  buffer only at rate index 0, so it was heard at **10,512 Hz only**.
- The list's layout is read off the builder's instructions. It lives on the
  mix's own stack and was never dumped.
- ~~The one-channel residual stands unexplained, with the two hypotheses
  above refuted rather than a third offered.~~ **Explained in section 48**:
  it is the packed pair, and the parity test that cleared the packing was
  looking for the wrong signature.
- The flag was tested on record 29, which loops, at one gain, with the four
  words overwritten **once a frame** rather than inside the mix. A reader
  that consumed and restored them within one call would be invisible to the
  poke -- but there is no such reader in the code either.
- ~~`[engine + 0x3C]`'s 740-byte block is never allocated in this
  cartridge, so what it is for is unread.~~ **Read in section 52**: the
  allocation's argument is a **constant zero**, no stream in the cartridge
  unpacks to 740 bytes, the field has one writer and no reader, and forced
  into existence the block stays all-zero for 420 frames while the music
  plays unchanged. What the 740 bytes are for in the engine's own library is
  still unknown. This cartridge holds no answer: nothing asks for the block (`extraBlock`,
  `src/game/sound_tick.c`).
- One emulator, these frames, this cartridge.

## 48. The residual of one channel: two samples in one register

Section 47 left the second mixer agreeing with the first everywhere the
arithmetic said it should, except for 303 bytes of 27,280 on a one-channel
module -- 1.1 per cent, almost all by one unit, where one channel means
there is no second truncation to blame. This section is that 1.1 per cent.

### First, it is not the bookkeeping

The two mixers carry the position differently. Mode 0 keeps 20.12 in the
channel's `+0x04`, advances it a sample at a time and writes the exact value
back. Mode 1 is handed `base + (position >> 12)` and `position << 20` -- the
same number to the bit, since `position << 20` puts the 12 fractional bits
at the top of a 0.32 word -- carries the fraction into the pointer with
`adcs`, and leaves the channel to be advanced afterwards in Thumb:

```
0x0813707C   pos = [channel + 0x04] + [channel + 0x08] * count
0x08137086   [channel + 0x04] = pos
0x0813708A   if pos >= [channel + 0x0C]:
                 [channel + 0x00] += [channel + 0x10]
                 [channel + 0x04]  = pos - [channel + 0x0C]
                 [channel + 0x0C]  = [channel + 0x14]
                 [channel + 0x10]  = 0
```

which is the wrap mode 0's mixer does inside the frame, done between passes
instead -- and the count is shortened at `0x08136F80` so the mixer stops at
the end rather than wrapping inside a pass.

Measured, the two agree completely: over **155 of 155** comparable frames
the channel's base, position and end are identical in both modes, and the
position gap is **0** every time. So nothing accumulates, nothing drifts,
and the 303 bytes are made inside the mix.

### Then, it is not the buffer either

Mode 0 accumulates into the byte already in the buffer and mode 1 stores
over it:

```
mode 0:   ldrsb r8, [r1] ; add r7, r8, r7, asr #8 ; strb r7, [r1], #1
mode 1:   lsr   r7, r7, #8                        ; strb r7, [r1], #1
```

so wherever the half still held something, mode 0 would add it. It does not:
**19,224** bytes were left over from the previous frame and came out
identical in both modes, and only 27 of the 303 fit
`mode 0 == int8(stale + mode 1)`. The engine clears the buffer, and that
difference in the two routines' endings is not the residual.

### It is the pair of samples that share a register

The second mixer's unrolled loop keeps **two output samples in one
register**. The first is accumulated into the whole word, the second into
its top half:

```
mlane r6, lr, r4, r6          ; r6 += L          -- sample A
add   r6, r6, lr, lsl #16     ; r6 += H << 16    -- sample C
```

Sixteen samples go into eight registers that way, and the packing takes the
low sample's byte from bits 8 to 15 and the high sample's from bits 24 to 31:

```
and r6, r2, r6, lsr #8        ; the mask is 0x00FF00FF
and r7, r2, r7, lsr #8
add r6, r6, r7, lsl #8        ; four output bytes in one word
stm r1!, {r6, r7, r8, sb}     ; sixteen at a time
```

> `lsr` rather than `asr` is deliberate: the mask's top byte carries the
> loop counter, decremented by `subs r2, r2, #0x1000000`, and a logical
> shift keeps bits 24 to 31 of the shifted accumulator at zero so the
> counter never reaches the result. Two jobs, one register.

So where the per-channel mixer writes `H >> 8` for the high sample, the
packing writes

```
((H << 16) + L) >> 24
```

and those are the same number **unless the low product L is negative**, in
which case its sign bits borrow 1 from the half above -- which moves the
high sample's byte only when `H` is an exact multiple of 256.

Swept over every pair in range: **5,715** disagreements in **3,645,851**
pairs, every single one of them the per-channel byte **minus one**, and
every single one with `L < 0` and `H` a multiple of 256. Stated as a law --
*the packed byte is the per-channel byte less one when the pair's low
product is negative and its high product is a multiple of 256, and equal to
it otherwise* -- it has **no exceptions** over an exhaustive grid, and
`render_audio.py` re-sweeps 606,282 pairs of its own in `--check`.

### Which is why the parity test cleared it wrongly

A group of four output bytes is laid out **low, low, high, high** -- samples
A, B, C, D in time order, with C and D the top halves -- so the borrow can
only land on a group's **third or fourth** byte. Section 47 tested even
against odd indices, got 152 to 151, and concluded the packing was innocent;
but `{2, 3}` is one even index and one odd, so that test could not see it.
Counted properly, on module 8:

| the index of a differing byte, mod 4 | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| how many | **0** | 42 | 152 | 109 |

The first byte of a group never differs at all, 86 per cent land on the
third or fourth, the gap is **+1** on 249 of 303, and of those, **243 have
a negative partner two bytes earlier** -- the pair's low sample, which is
exactly where the borrow comes from.

### Every differing byte, by signature

Each mechanism has a signature that can be tested byte by byte: the borrow
is a gap of +1 on a group's third or fourth byte with a negative partner;
the second truncation is a gap of -1; the stale byte is
`mode 0 == int8(stale + mode 1)`; and a gap wider than one is a product
leaving its 16-bit half, which mode 0's own `strb` wraps too.

| | the borrow | the second truncation | the stale byte | wider than one | unclaimed |
|---|---|---|---|---|---|
| module 8, one channel, 303 | **241** | 14 | 7 | 34 | **7** |
| module 3, two channels, 12,796 | 2 | **11,721** | 1,011 | 53 | **9** |

So 296 of module 8's 303 and 12,787 of module 3's 12,796 carry a known
signature, the dominant cause in each is the one its channel count predicts,
and the two mixers differ for two reasons rather than one: **where they
truncate**, which is the big effect on more than one channel, and **the pair
that shares a register**, which is the whole of it on one.

> ~~The one-channel row of that table is superseded by section 51.~~ It is:
> with each frame's passes reconstructed, module 8's same 303 bytes are
> **238 borrows and 65 tail samples**, and nothing else. The 14 that looked
> like a second truncation, the 7 like a stale accumulate, the 34 wider than
> one and the 7 unclaimed were all tail bytes, read a byte or two too far by
> the post-indexed load of section 50.

> Section 49 sharpens that last clause into a clean statement. Give the
> second mixer a whole frame in one pass and the borrow is not the dominant
> cause but the **only** one: 241 of 241 differences, every one +1 on a
> group's third or fourth byte. Everything else in the tables above needs the
> frame to be split into passes.

### Limits of this section

- The borrow is proven as arithmetic and matched to the machine by its
  signature -- the gap, the index within a group and the partner's sign --
  not by reproducing each byte from its own two products. Doing that would
  mean knowing every pass's boundary and every sample's product, and the
  pass boundaries were only read for the last pass of each frame.
- **Sixteen bytes of module 8's 303 are claimed by signatures that cannot
  strictly apply** on one channel: 14 look like a second truncation and 7
  like a stale accumulate, where there is no second channel and the buffer
  is cleared. They are counted where their signature puts them and said so
  here; with the 7 unclaimed, that is 28 bytes of 27,280 this section does
  not account for honestly.
- The "wider than one" class is named by its gap, not demonstrated: no
  product was observed leaving its half.
- ~~The 42 differing bytes at an index of 1 mod 4 are not the borrow by its
  own signature, and the phase that would explain them does not hold up.~~
  **Bounded in section 49**: they need the frame to be mixed in **several
  passes**, and they are gone when it is not -- with the player's tick
  counters held so the clamp cannot split a frame, all 241 remaining
  differences are the borrow, +1 on a group's third or fourth byte, none on
  its first or second. So the borrow is the whole difference between the two
  mixers per frame; what a tick-driven split adds is still unidentified.
- One emulator, 200 frames, two modules, this cartridge.

## 49. The forty-two bytes: one pass, and only the borrow

Section 48 explained 241 of module 8's 303 differing bytes with the packed
pair's borrow and left the rest characterised rather than explained: 42 of
them sit at a frame index of 1 mod 4, where the borrow cannot reach, and the
gaps run from -9 to +9 instead of the borrow's single +1. This section is
those forty-two.

### What a split frame is

A frame of 176 samples is **eleven whole blocks of sixteen**, and the ring's
halves are four-byte aligned, so a frame mixed in one go exercises neither
of the second mixer's two awkward paths:

- the **prologue**, where `and r6, r1, #3` takes the bytes needed to reach a
  four-byte boundary and mixes them one at a time, unpacked;
- the **remainder**, where `count mod 16` patches the routine's own code. The
  count over four indexes two tables -- offsets at `0x03005EE0` that compute
  which instruction to overwrite, and store instructions at `0x03005EF0`
  (`str r6, [r1], #4`, `stm r1!, {r6, r7}`, `stm r1!, {r6, r7, r8}`) -- the
  original is saved at `[r0, #-8]` and put back at `0x03005EAC`, and the last
  `count mod 4` samples are mixed unpacked.

Neither changes the layout: the packed words land in `r6`, `r7`, `r8` and
`sb`, so a partial store writes the same bytes in the same order, and a
prologue that realigns still leaves the groups at frame indices 0, 4, 8 and
so on. Both paths are exact by reading.

But the mix does not run once a frame. Its count is clamped against the
player's two tick counters at `0x08136FCE` and `0x08136FD6` -- code both
modes share -- so a frame is split wherever a tick falls, and each pass
realigns and ends with its own remainder.

### Separated by how the frame was mixed

The mode-1 path records its last pass in `[engine + 0x1C04]` and
`[engine + 0x1C08]`, so the frames can be told apart. Over 400 frames of
module 8:

| | frames | differing bytes | at index 1 mod 4 | gaps |
|---|---|---|---|---|
| the last pass covered the whole frame from offset 0 | 71 | **99** | **0** | **+1 only** |
| split into passes | 284 | 571 | 103 | -10 to +12 |

Every difference in a frame mixed in one pass is the borrow, and nothing
else: 99 of 99, all +1, all on a group's third or fourth byte, none on its
first or second.

### Forced, so it is not a correlation

Holding both tick counters large every frame stops the clamp biting, and
155 of 200 frames are then mixed in a single pass. The sequencer stops being
told about its ticks, which costs this comparison nothing: both modes get
the same poke and the same notes.

| | differing bytes | index mod 4 | gaps |
|---|---|---|---|
| the counters as the game leaves them | 303 | 0, **42**, 152, 109 | -9 .. +9 |
| the counters held large | **241** | 0, **0**, 130, 111 | **+1 only** |

> So the forty-two are an artefact of the frame being mixed in **several
> passes**, and they do not survive the frame being mixed in one. The
> borrow is the whole of the difference between the two mixers when each is
> given a frame at a time.

> Section 50 names what a split adds: a pass whose count is not a multiple
> of four ends in an **unpacked tail**, whose sample load is post-indexed
> where every other path's is not, so its second and third samples are read
> a byte and two bytes too far. With that and the borrow, all 401 differing
> bytes of a forced run are accounted for and none is left over.

### Two things it is not

**It is not the wrap.** Mode 0's mixer wraps inside a pass, per sample,
where mode 1 shortens the pass and wraps the channel between passes, so a
frame in which the sample reaches its end is the one frame where the two
cannot be mixing the same samples. Two frames of 355 wrapped, and **neither
differed at all**.

**It is not splitting as such.** With the counters held, 45 frames still
took more than one pass -- split by the per-channel end rather than by a
tick -- and every one of the 241 differences in that run was still a borrow.
What the anomalies need is a **tick-driven** split, which is also the one
kind that runs the sequencer between two passes of the same frame.

### A smaller thing, read and bounded

Each pass's first fraction add takes its carry from a compare rather than
from an add. In the block loop the instruction before it is `cmp r4, #0`,
which always sets the carry, so `adcs r1, r1, r5` adds an extra unit of
2^-32 to the position once per channel per block; in the prologue the
compare is `cmp r4, #0xFF`, which sets it only for a gain of 255 or more.
Either way the fraction's low 20 bits start at zero and each step adds a
multiple of 2^20, so about a million such carries would be needed to move a
sample index. It cannot be the residual, and it is recorded because it looks
like one.

> That argument has a hole -- the fraction need not travel 2^20, only cross
> 2^32 -- so section 51 **tested** it instead: patching the consuming
> `adcs r1, r1, r5` at `0x03005C38` to `adds`, live in the installed
> routine, changed nothing at all. The carry is innocent by experiment, not
> by arithmetic.

### Limits of this section

- ~~The mechanism **inside** a tick-driven split is still unidentified. Both
  paths a split brings into play were read instruction by instruction and
  are exact, so what differs is neither the prologue nor the patched partial
  block by their own structure.~~ **Named in section 50**: it is the
  unpacked tail, whose sample load is **post-indexed** --
  `ldrsb lr, [r3], #1` where the prologue and the block both have
  `ldrsb lr, [r3]` -- so the pointer gains a byte a sample and a pass's last
  one or two samples are read too far along. The partial block really is
  exact: four passes of 44 samples run it every frame and leave nothing but
  the borrow.
- The forced run holds the player's tick counters from outside, which stops
  the sequencer advancing on ticks. The notes still play and both modes see
  the same ones, but it is not a configuration the game can reach.
- "One pass" is read from the **last** pass of each frame -- offset 0 and
  the full count -- which cannot distinguish a frame mixed once from one
  whose earlier passes happened to leave that state. The forced run is what
  makes the claim, and it reports 155 of 200 single-pass frames.
- Module 8 only, 200 and 400 frames, one emulator.

## 50. The tick split, named: a post-indexed load in the tail

Section 49 showed that everything the borrow does not explain needs the
frame to be split by a tick, and left the mechanism inside that split
unidentified. It is one instruction.

### Three loads, and one that is not like the others

The second mixer reads a sample byte in three places:

```
0x03005B68   e1d3e0d0   ldrsb lr, [r3]        the prologue
0x03005C30   e1d3e0d0   ldrsb lr, [r3]        the sixteen-sample block
0x03005E10   e0d3e0d1   ldrsb lr, [r3], #1    the unpacked tail
```

The two words differ in the write-back and pre/post bits, and every path
then advances the pointer properly with `adcs r3, r3, sl` -- the step's whole
part, carrying the fraction from `adcs r8, r8, sb`. So in the **tail** the
pointer gains **one extra byte per sample**, and because the load is
post-indexed the first sample of a tail still reads the right byte: it is the
second and third that are read too far along.

A tail is the last `count mod 4` samples of a pass, so a pass whose count is
a multiple of four has none.

### Dissected by forcing the pass lengths

The counts come from the player's two tick counters, which can be held at a
chosen value every frame -- the same for both modes, since the clamp is
shared code. Three settings, 200 frames each, on module 8:

| both counters held at | the frame's passes | partial blocks | tails | differing bytes | what they are |
|---|---|---|---|---|---|
| **64** | 64, 64, 48 | none | none | **131** | +1 on byte 2 or 3: **only the borrow** |
| **44** | 44, 44, 44, 44 | 12 each | none | **132** | +1 on byte 2 or 3: **only the borrow** |
| **43** | 43, 43, 43, 43, 4 | 11 each | 3 each | **401** | -11 to +9, 128 of them at index 1 mod 4 |

> So the **patched partial block is exact** -- measured, not just read: four
> passes of 44 samples each run it every time and leave nothing but the
> borrow. What the anomalies need is a pass whose count is **not a multiple
> of four**, which is exactly a tail.

### Every byte, placed

With the counters at 43 the passes start at 0, 43, 86, 129 and 172, so the
tails are bytes 40-42, 83-85, 126-128 and 169-171 of each frame. Of the 401
differing bytes:

| where | how many |
|---|---|
| the **second or third** byte of a tail | **267** |
| the **first** byte of a tail | **2** |
| elsewhere, +1 on a group's third or fourth byte -- the borrow | **132** |
| elsewhere, anything else | **0** |

Nothing is left over. The first byte of a tail is right because the load is
post-indexed; the rest are read one and two bytes too far; and the borrow
accounts for every difference outside a tail.

> **The two are mine, and so are these positions: see section 51.** Holding
> the counters at 43 gives passes of **43 and 133**, not five of 43, because
> a counter that reaches zero refills from the player's own row and tick
> lengths rather than from the poke; and a pass that starts unaligned spends
> its first samples on a prologue, so its tail is shorter than
> `count mod 4`. Placed against the passes the engine really took, the same
> run is **265** on a tail's second or third sample, **0** on a tail's
> first, **0** in a prologue, **136** the borrow, and **0** anything else.

> The corruption cannot spread, which is why section 48 saw isolated bytes
> and never a run longer than two. Each pass rebuilds its list from the
> channel record, and the Thumb code recomputes that record's position
> exactly after every pass -- `pos + step * count` -- so a tail's wrong
> pointer dies with its pass and never reaches the next one or the frame
> boundary. That is also why the two modes' channel state agreed on 155 of
> 155 boundaries while their bytes did not.

### The passes are reconstructible

The mix decides each pass at `0x08136D88`:

```
if [player + 0x20] == 0:  run the row,  [player + 0x20] = [player + 0x24]
if [player + 0x2C] == 0:  run the tick, [player + 0x2C] = [player + 0x30]
count = min(what is left of the frame, [player + 0x20], [player + 0x2C])
```

and both counters lose `count` at `0x081370BE` and `0x081370C6`. Reading
those four words at a frame boundary therefore gives every seam of the next
frame, which the engine itself records only for the last pass: computed
against recorded, **154 of 155** frames agree.

### What this means for the engine

This is a fault in **GBAModPlay's second mixer**, not in this cartridge: a
pass whose length is not a multiple of four plays its last one or two
samples from the wrong place. The game never meets it, because it never
installs that mixer -- `[config + 0x18]` is 0 at all five sites -- and the
mixer it does install reads `ldrsb r7, [r3, r6]` with an index it recomputes
every sample, so it has nothing of the kind.

### Limits of this section

- The instruction is read from the LZ77 stream and its effect is measured by
  where the differing bytes fall, not by single-stepping the routine: no
  trace of `r3` was taken.
- ~~**Two** differing bytes of 401 sit on a tail's first byte, where the
  post-indexed load should still be right.~~ **They were a mistake of
  mine** (section 51): with the frame's passes reconstructed properly, no
  byte sits on a tail's first sample in any run.
- The dissection holds the player's tick counters from outside, which stops
  the sequencer advancing on its own ticks. Both modes get the same poke and
  the same notes, but the pass lengths are chosen rather than the game's.
- Module 8 at 10,512 Hz, whose step's whole part is 1. A step below one byte
  a sample would make the extra advance proportionally worse, and that was
  not measured.
- One emulator, 200 frames a setting.

## 51. The two bytes were mine: every byte, placed against the real passes

Section 50 placed 401 differing bytes and left two on a tail's **first**
sample, where a post-indexed load should still read the right byte. Chasing
those two found two mistakes in my own bookkeeping and none in the engine.

### A pass pays for its alignment before it starts counting

The tails were taken to be the last `count mod 4` bytes of a pass. That
ignores the prologue: a pass that starts unaligned spends its first one to
three samples there, unpacked, so the blocks and the tail divide what is
**left**, not the whole count. Dividing a pass honestly:

```
prologue = min((4 - (start & 3)) & 3, count)
rest     = count - prologue
blocks   = (rest // 16) * 16
partial  = ((rest % 16) // 4) * 4
tail     = rest % 4
```

### And the counters do not refill from the poke

Worse, the passes themselves were wrong. Holding both tick counters at 43
does not make five passes of 43: when a counter reaches zero the mix refills
it from the player's **own** row and tick lengths, `[player + 0x24]` and
`[player + 0x30]`, not from whatever was poked in. So the frame is

| held at | the passes the engine really took | on |
|---|---|---|
| 43 | **43, 133** | 154 frames of 200 |
| 44 | **44, 132** | 154 frames of 200 |

one split, not four, and section 50's five-pass table described a frame that
never happened. The arithmetic it names is unaffected -- the post-indexed
load is still post-indexed -- but the bytes it placed were placed against a
fiction.

### Placed again, and nothing is left over

Reconstructing each frame's passes from all four counters, dividing each
pass as above, and classifying every differing byte:

| | tail's 2nd or 3rd sample | tail's 1st | a prologue byte | the borrow, in a block | **anything else** |
|---|---|---|---|---|---|
| the counters as the game leaves them, **303** bytes | **65** | 0 | 0 | **238** | **0** |
| held at 43, passes 43 and 133, **401** bytes | **265** | 0 | 0 | 136 | **0** |
| held at 44, passes 44 and 132, **132** bytes | 0 | 0 | 0 | **132** | **0** |

> So the whole difference between the engine's two mixers, in every
> configuration measured, is **exactly two things**: the packed pair's
> borrow inside a block, and the post-indexed load in an unpacked tail. A
> tail's first sample is never wrong -- 0 of all of them in all three runs --
> no prologue byte is ever wrong, and nothing is unaccounted for.

That supersedes the classification of section 48, which split module 8's 303
bytes into 241 borrows and four smaller classes with 7 unclaimed. With the
passes right, the same 303 are **238 borrows and 65 tail samples**: the "14
that looked like a second truncation", the "7 like a stale accumulate", the
"34 wider than one" and the "7 unclaimed" were all tail bytes read a byte or
two too far.

### And the carry is innocent, by experiment

Section 49 recorded a carry that looks like a cause: the block loop's first
fraction add inherits the carry of `cmp r4, #0`, which always sets it, and
argued from the fraction's headroom that it could not matter. The argument
had a hole -- the fraction does not need to travel 2^20, only to **cross**
2^32, so a single extra unit could carry into the pointer one sample early.

So it was tested instead of argued. The consuming instruction is
`0x03005C38`, `e0b11005`, `adcs r1, r1, r5`; poking `e0911005`, `adds r1,
r1, r5`, into the installed routine every frame -- read back live to prove
it landed -- changed **nothing at all**: 401 differing bytes before and
after, with the same count in every class.

### Limits of this section

- The pass schedule is computed from four counters read at a frame boundary
  and agrees with the one seam the engine records on 154 of 155 frames; ~~the
  frames where it does not reconstruct (46 of 200 in the held runs, where
  the sum of the computed passes is not the frame) are **excluded** from the
  accounting rather than explained.~~ **Explained in section 53**: those 46
  are frames 0 to 45 of the window, before the module starts, where the mix's
  gate `[engine + 0x1BBC]` is clear, the mixer is never called and no half of
  the ring changes -- so the exclusion dropped no bytes, and with that gate as
  a fifth input all 200 frames are accounted for.
- The division of a pass into prologue, blocks, partial block and tail is
  read off the routine, not traced: no register was watched crossing from
  one part to the next.
- The classes are still signatures. "The borrow, in a block" counts a gap of
  +1 on a group's third or fourth byte; a tail byte is counted by position.
  Nothing is left over, which is the strongest thing this can say, not a
  per-byte reproduction from each sample's own two products.
- Module 8 at 10,512 Hz, 200 frames a configuration, one emulator.

## 52. The block at `[engine + 0x3C]`: 740 bytes nothing can ask for

Section 47 found the engine's bump allocator handing out four things -- the
mixer's code, the two halves of the ring, and a block of 740 bytes into
`[engine + 0x3C]` when the second argument of `0x08136434` is non-zero --
and recorded that this cartridge never asks for the fourth. It is stronger
than that, and the block is inert.

### The argument is a hard zero

The guard is `cmp r5, #0` at `0x0813647E`, where `r5` is that second
argument. `0x08136434` has **one** caller, `0x081367D2` in the initialiser,
which passes `r1 = r8`; and between the initialiser's entry and that call,
exactly one instruction writes `r8`:

```
0x081366FA   movs r0, #0
0x081366FC   mov  r8, r0
```

So the argument is not a configuration this build happens to leave at zero.
It is a **constant zero**, and no value of the configuration struct, the
mixing rate or anything else can make the allocation happen.

### Nothing reads the field

Of every load and store of `+0x3C` in `0x08008000`..`0x08160000`, exactly
two are reached through the engine's own pointer word `0x030065D0`: the
store at `0x08136494` that would fill it, and a load at `0x081368B2` that
turns out to be the **player's** `+0x3C`, not the engine's --

```
0x081368A0   r2 = [0x030065DC]          ; the player
0x081368AE   r1 = 0x32                  ; fifty
0x081368B2   r0 = [r2, #0x3C]           ; the tempo
0x081368B4   r0 = r1 * r0
0x081368BA   / 125, >> 16
0x081368C4   [player + 0x1C] = the result
```

which is section 39's row divisor, `(tempo * 50) / 125`, computed in the
initialiser -- an incidental confirmation that `[player + 0x3C]` holds the
tempo and that the 50 is an immediate.

So the engine's `+0x3C` has **one writer and no reader** in the cartridge.

### It is not code

If it held a routine, its source would be an LZ77 stream like the two
mixers'. Scanning the **whole** 8 MB cartridge for streams: **734** of them,
226 distinct unpacked sizes, **none** of 740 bytes, and only **two** that
unpack to anything ARM-shaped -- `0x0814158C` to 160 bytes and `0x08141634`
to 1,004, the two mixers of section 47. There is no third routine to install
there.

### Forced, and still untouched

Nopping the `beq` at `0x08136480` -- `0xD009`, the branch the guard takes --
makes the allocation happen. It fits: 160 + 740 + 176 + 176 is 1,252 of the
work buffer's `0x54C`.

| | as shipped | the guard nopped |
|---|---|---|
| `[engine + 0x3C]` | **0** | `0x03005BB0` |
| the ring's halves | `0x03005BB0` / `0x03005C60` | `0x03005E94` / `0x03005F44` |
| the allocator's counter at `+0x1BD4` | 512 | **1,252** |
| the capture | mean 1403.7, peak 9984 | **mean 1403.7, peak 9984** |
| the 740 bytes, after 420 frames | -- | **0 non-zero** |

> The block is allocated, pointed at, and **never written**: not one of its
> 740 bytes has moved from the zeros the allocator memset into it. The music
> is unchanged; the capture differs only by a **two-sample delay** at
> 65,536 Hz -- 173,992 samples differ unaligned, 5,311 of 460,842 after
> shifting by two -- which is the DMA reading a ring that now lives 740 bytes
> further on.

### What it was for is unknown

The size is **fixed**, where the ring's halves are `[engine + 0x1BCC]` each
and scale with the mixing rate, so it is not a sample buffer sized by the
rate. Beyond that this cartridge says nothing. One arithmetic coincidence is
worth recording and not believing: 740 is 37 x 20, and the second mixer's
channel list is five words -- 20 bytes -- an entry; but that mixer builds its
list on the mix's own stack, in the 0x260 bytes of frame at `0x08136D46`,
and never looks at `+0x3C`.

### Limits of this section

- "No reader" is bounded by the scan: Thumb loads and stores of `+0x3C`
  whose base register is loaded from the engine's pointer word within the
  preceding 48 bytes, over `0x08008000`..`0x08160000`. A read through a
  pointer copied further back, or from ARM code, would be outside it.
- The forced allocation was run in mode 0 at 10,512 Hz for 420 frames. A
  configuration where the work buffer is too small for it was not tried, and
  the second mixer plus this block would need 1,004 + 740 + 352 = 2,096
  bytes against the 0x54C the game passes.
- The block stayed zero for those 420 frames with one module playing and no
  effects. Nothing was asked of the engine that it does not do by itself.
- What the 740 bytes are for in the library this engine came from is not
  knowable from this cartridge.

## 53. The forty-six frames: the window opened before the module did

Section 51 placed every differing byte against each frame's reconstructed
passes, on 154 frames of 200, and excluded the other 46 without asking what
they were. They are the beginning of the window.

### Contiguous, and before anything plays

The excluded frames are **0 to 45**, in one run, and the mix's own gate
tells them from the rest. `0x08136FC4` loads the halfword
`[engine + 0x1BBC]`, `0x08136FC6` tests it, and the per-channel work is
skipped when it is zero:

| | the 46 excluded | the 154 kept |
|---|---|---|
| `[engine + 0x1BBC]` is zero | **45** | 0 |
| `[engine + 0x1BBC]` is set | 1, the frame the module starts in | **154** |

and the first frame with a channel at `[player + 0x0B94]`, the first with a
row divisor at `[player + 0x1C]`, and the first with that gate set are the
**same frame**. The module I point the screen's literal at does not start
until 46 frames into the window.

### Nothing was lost by excluding them

In all 46, no half of the ring changed, and `[engine + 0x1C04]` points into
neither half while `[engine + 0x1C08]` reads 0: **the mixer was never
called**. So the exclusion dropped no bytes -- there were none to compare --
and the two filters of section 51, "a half changed" and "the passes add up",
selected exactly the same 154 frames.

### Why the counters run away

The negative counters that made the schedule bail are the same thing seen
from the other side. With the gate clear, the mix skips the two clamps --

```
0x08136FC6   if [engine + 0x1BBC] == 0: skip the clamps
0x08136FCE       if count > [player + 0x20]: count = [player + 0x20]
0x08136FD6       if count > [player + 0x2C]: count = [player + 0x2C]
```

-- but **not** the decrements that follow the pass:

```
0x081370BE   [player + 0x20] -= count
0x081370C6   [player + 0x2C] -= count
```

so both counters lose the frame's whole 176 samples every frame. Measured:
the fall is **exactly 176** a frame, and nothing brings them back, because
the refill at the loop's head fires only on an **exact** zero:

```
0x08136D88   if [player + 0x20] == 0: run the row,  refill from [player + 0x24]
0x08136D98   if [player + 0x2C] == 0: run the tick, refill from [player + 0x30]
```

Once a subtraction has stepped past zero -- which it does on the first such
frame -- the test never matches again. All 46 frames with negative counters
are exactly the 46 excluded; from frame 46 on they are positive, because a
module start writes them.

> So the reconstruction of section 51 needs a **fifth** input: the gate.
> With it, 200 frames of 200 are accounted for -- 154 as passes, 46 as frames
> in which no module is open and the mixer is not called.

### What the ring plays meanwhile

Nothing writes it, so the DMA has only what the allocator memset into it.

> ~~Over those 46 frames the capture is neither silence nor music: mean 300
> against the music's 593, peak 5,760, 37,813 of 100,944 samples non-zero,
> and only 42 distinct values.~~ **Every number in that paragraph was a
> slicing mistake of mine** -- see section 55. The capture was cut at
> `split // 2` where the length is in bytes and the samples are one per
> four, so the "before" slice held 45 frames of silence and 45 of music,
> which is exactly why its mean was half the music's. Measured frame by
> frame, those 45 frames have a mean of **0.0** and a peak of **0**: the
> ring is zero and so is the sound, and the console's other four channels
> are off throughout.

### Limits of this section

- One window of 200 frames, one module, one walk. That the module starts at
  frame 46 is a property of this walk, not of the game: a different walk
  would move it.
- The gate separates the two sets without a mistake here, which is a
  measurement over 200 frames and not a reading of what else may clear it.
- The counters' runaway is read from the instructions and confirmed by their
  constant fall of 176 a frame. That only a module start recovers them is an
  observation of this run: no other recovery path was looked for.
- ~~What the ring holds during those frames was not traced back to the scene
  that left it there.~~ It holds **nothing**: section 55 measures the ring
  as all zeros and the capture over those frames as silent, and corrects the
  residue this section reported.

## 54. The ladder's 44,100: one entry whose arithmetic outruns its hardware

Section 46 named every rate of the ladder from the step tables, index 8's
44,100 included, and noted that index 8's timer reload is index 7's. This
section measures what that costs, and runs it.

### Three numbers an entry, and one entry where they disagree

The ladder is four tables: the timer reload at `0x087574E0`, the nominal
rate at `0x08757504`, the samples a frame at `0x087574F2`, and the step
table at `0x0878E7AC`. Two of those can be turned into a rate without the
engine's help -- `16,777,216 / (0x10000 - reload)`, and the samples a frame
times the console's 59.7275 -- and compared with what the table claims:

| index | reload | from the reload | samples | from the samples | the table |
|---|---|---|---|---|---|
| 0 | `0xF9C4` | 10,512 | 176 | 10,512 | 10,512 |
| 4 | `0xFCE2` | 21,024 | 352 | 21,024 | 21,024 |
| 6 | `0xFDEB` | 31,477 | 526 | 31,417 | 31,536 |
| 7 | `0xFE31` | 36,236 | 606 | 36,195 | 36,314 |
| **8** | **`0xFE31`** | **36,236** | **606** | **36,195** | **44,100** |

Every index agrees with its own table to within **0.9 per cent**. Index 8 is
out by **17.8 on its reload and 17.9 on its length**: both are
**bit-identical** to index 7's, and only its rate -- and so its step table, which section 47
showed is built from that rate exactly -- is different.

> So index 8 is index 7's hardware with 44,100's arithmetic. Everything the
> engine computes from the rate is then a factor of 44,100 / 36,236 =
> **1.217** wrong: steps too small, rows too long. That is **340 cents**
> flat and the same factor slow.

### Nothing can select it, twice over

The initialiser clamps its rate-index argument at `0x08136704`,
`cmp r7, #4`, so no argument above 4 survives. And even with that lifted,
the sizing gate of section 47 needs `samples * 2 + 0xA0` to fit
`[config + 0x04]`:

| the buffer a site passes | the largest index that fits |
|---|---|
| `0x54C` = 1,356, passed by three sites | **6** -- 7 and 8 need 1,372 |
| `0x6AC` = 1,708, passed by two sites | **8** |

Forced to index 8 with the game's own 0x54C buffer, the initialiser does
exactly that: the engine comes back with its rate at **0** and the samples
field already written to 606, which is the gate refusing between those two
stores.

### Run, on the site that already passes the room

One of the two 0x6AC sites is live: the re-initialisation inside the game's
"ask for sound id" entry, which runs when the id crosses 7 -- so a walk that
ends in the race ends on it. With the clamp lifted and the index passed only
where the buffer is big enough, index 7 and index 8 both run, on the same
hardware:

| | as shipped | index 7 | index 8 |
|---|---|---|---|
| `[engine + 0x48]` | 21,024 | 36,314 | **44,100** |
| the index it kept at `+0x1BC8` | 4 | 7 | 8 |
| samples a frame | 352 | 606 | **606** |
| the row, in samples | 1,371 | 2,368 | **2,876** |
| the step for note index 3,592 | 4,075 | 2,359 | **1,943** |

and the two ratios are the rates':

```
the row:  2876 / 2368 = 1.2145      against 44100 / 36314 = 1.2144
the step: 1943 / 2359 = 0.8237      against 36314 / 44100 = 0.8234
```

> The music plays, and it plays **3.4 semitones flat and a fifth slower**,
> because the hardware drains 606 samples a frame whatever the engine
> believes. Index 8 is not a rate the ladder can reach; it is a rate the
> ladder's **data** claims and its hardware does not deliver.

### Limits of this section

- Index 7's own numbers are 0.22 per cent apart, so "correct" here means to
  a fifth of a per cent; only index 8 is out by a seventh of itself.
- The two indices were reached by lifting the clamp and trampolining the
  init's argument. Nothing in the cartridge passes either, and the first
  attempt at this -- enlarging the three `0x54C` pool words to `0x55C` --
  broke the next scene's initialiser, because the ring then ends twelve
  bytes inside the configuration struct at `0x03006060`. That is recorded
  because it looks like a tidier patch and is not.
- The step and row ratios are the engine's own fields. The pitch and tempo
  that follow from them are arithmetic, confirmed by ear in the two
  captures rather than measured from them.
- One module, one walk, 420 frames, one emulator. Whether a console's timer
  would give the same 36,236 Hz as this core was not checked.

## 55. The ring's residue does not exist

Section 53 said that while nothing writes the ring the capture is "neither
silence nor music": mean 300.2 against the music's 593.0, peak 5,760, 37,813
of 100,944 samples non-zero, 42 distinct values, and no period dominating.
Every one of those numbers is an artefact of how I cut the capture.

### The ring is zero, and so is the sound

Frame by frame, over the window and past the module's start:

| frame | the gate | the ring's non-zero bytes | the capture's mean | its peak |
|---|---|---|---|---|
| 0 .. 44 | 0 | **0** | **0.0** | **0** |
| 45 | 1 | 154 | 0.0 | 0 |
| 46 | 1 | 310 | 1035.4 | 5,760 |
| 47 | 1 | 301 | 1065.1 | 4,224 |

Over the 45 frames whose ring is all zeros the capture's mean is **0.0** and
its peak is **0**: not one non-zero sample. There is no residue. The ring
holds what the allocator memset into it -- nothing -- and the DMA feeds the
FIFOs exactly that.

> And the console's other four channels are off throughout: `SOUNDCNT_L` is
> `0x0000`, so no legacy channel is panned anywhere at any volume;
> `SOUNDCNT_X` is `0x0080`, master enabled with **no** channel playing; and
> every one of the four channels' control and frequency registers reads
> zero. This cartridge's menus make no sound outside the FIFOs.

### Where the 300.2 came from

`len(core.audio)` counts **bytes** of interleaved stereo, four to a frame of
sound, and the left channel I compared is one entry per four of those bytes.
The split between "before the module" and "after it" was taken at
`split // 2` instead of `split // 4`, so the "before" slice ran twice as
long as it should: 45 frames of silence **and 45 of music**.

Which is why its mean was 300.2 where the music's is 604.6 -- half of it, to
within a tenth -- and why its peak was the music's own 5,760, and why 37 per
cent of its samples were non-zero, and why 42 distinct values appeared in a
stretch whose real content has exactly **one**. The period test that found
nothing was looking at music for half its length.

> The tell was in the numbers and I missed it: a slice whose mean is exactly
> half the next slice's, with the same peak, is a slice that contains the
> next slice.

### One frame of latency, which is worth keeping

The same table gives something real. The ring first holds bytes on frame 45
and the capture first sounds on frame 46: the mixer fills a half during one
frame and the DMA plays it during the next, so a buffer is written one frame
before it is heard. Section 36 measured the offset *within* a frame -- byte 0
of the playing buffer at capture sample 50 -- and this is the frame-sized
part of the same thing.

### Limits of this section

- The silence is measured as mean and peak per frame over 45 frames of one
  window; "not one non-zero sample" is that peak of 0, not a histogram.
- The legacy channels were read once a frame over 60 frames of this walk. A
  channel enabled and silenced between two reads would not show.
- ~~The two sound DMAs' control registers read `0x0400` -- enable clear,
  timing 0 -- throughout, which cannot be what feeds the FIFOs while the
  music plays.~~ **That was a register-map mistake of mine** (section 56):
  `0x040000C0` and `0x040000C2` are the two halves of the *destination*, and
  `0x00A0`/`0x0400` is FIFO A's address. Read properly the controls are
  `0xB600` -- enabled, repeat, 32-bit, timing special -- with the ring as
  source and the two FIFOs as destinations.
- The one-frame latency is read off the first frame that sounds, not from a
  planted sentinel.

## 56. The sound DMAs, with the register map right

Section 55 reported the two sound DMAs as reading `0x0400` with their enable
bit clear and timing 0, and said that cannot be what feeds the FIFOs while
the music plays. It cannot, and it is not what they read: the map was wrong.

### Four registers a channel, not three

```
DMA1   SAD 0x040000BC   DAD 0x040000C0   CNT_L 0x040000C4   CNT_H 0x040000C6
DMA2   SAD 0x040000C8   DAD 0x040000CC   CNT_L 0x040000D0   CNT_H 0x040000D2
```

The probe read `0x040000C0` and `0x040000C2` as "count" and "control". Those
are the two halves of the **destination**: FIFO A is `0x040000A0`, whose low
half is `0x00A0` -- 160 in decimal, the "count 160" -- and whose high half is
`0x0400`, the "control". DMA 2's 164 and `0x0400` are FIFO B's `0x040000A4`
the same way.

Read properly, over 20 frames of a race:

| | DMA 0 | DMA 1 | DMA 2 | DMA 3 |
|---|---|---|---|---|
| source | 0 | **a ring half** | **the same ring half** | `0x0D000000` |
| destination | 0 | **FIFO A** | **FIFO B** | `0x03007DA4` |
| count | 0 | 4 | 4 | 68 |
| control | `0x0000` | **`0xB600`** | **`0xB600`** | `0x0000` |

and `0xB600` decodes as **enabled, repeat, 32-bit transfers, timing
special** -- the textbook FIFO setup. The source alternates between the
ring's two halves as the driver re-points it, and both DMAs read the **same**
half, which is section 26's "the two DMAs shared one source on 900 of 900
frames" from the register side.

### What programs them, and the two modes again

`0x08135D7C` -- section 26's hardware initialiser, taking the ring in `r0`,
the rate index in `r1` and the direct-sound mode in `r2` -- is where it
happens, and the mode decides how many DMAs are set up:

```
cmp r2, #1 ; bne 0x08135E04
    r5 = 0x040000C6, [r5] = 0            ; mode 1: stop DMA 1
    [0x04000084] = 0                     ; the legacy master off
    [0x04000082] = 0x0B0E                ; SOUNDCNT_H, A only
    [0x040000BC] = the ring              ; DMA 1's source
    [0x040000C0] = 0x040000A0            ; and its destination, FIFO A
    ... the ladder's length and reload ...
    r0 = 0xB6 << 8 ; b 0x08135E66        ; one enable
cmp r2, #2 ; bne 0x08135E6C              ; neither mode: no DMA work at all
    r6 = 0x040000C6, r5 = 0x040000D2, both cleared
    [0x04000082] = 0xBB0E                ; SOUNDCNT_H, A and B
    DMA 1 -> FIFO A and DMA 2 -> FIFO B, both from the ring
    ... the ladder ...
    [r6] = 0xB600                        ; 0x08135E64
0x08135E66:
    [r5] = 0xB600                        ; DMA 1 in mode 1, DMA 2 in mode 2
    [0x04000102] = 0x80                  ; and the timer runs
```

> So section 26's two modes are **one DMA against two**, and the second
> enable at `0x08135E66` is shared by both paths -- it writes DMA 1's control
> in mode 1 and DMA 2's in mode 2. The game takes mode 2.

And the count of 4 comes from the **stop** path, `0x08135EC4`, which silences
every channel, writes the counts, then clears both controls and the timer:

```
0x08135EFC   [0x040000C4] = 4           ; DMA1CNT_L
0x08135F00   [0x040000D0] = 4           ; DMA2CNT_L
0x08135F08   [0x040000C6] = 0
0x08135F0A   [0x040000D2] = 0
0x08135F0E   [0x04000102] = 0
```

### The experiment that did not work

Nopping the two enabling stores should have left the DMAs dead. It did not:
the live controls still read `0xB600` and the music still played. And
nopping just one changed the capture by a factor of **0.916** with the peak
down from 8,064 to 6,336 -- while nopping **both** put it back to the
shipped level, which is the signature of a routine's cycle count moving
rather than of a FIFO going quiet, exactly as section 36 found the capture to
be sensitive to a single extra loop turn.

> So something else reaches those registers, or this core's readback does not
> reflect the clears. Either way the DMAs were **not** disabled from the
> cartridge side, and the reading above stands on the registers and the code,
> not on an experiment. ~~Poking the registers from outside does not work
> either: 480 pokes of zero landed and the controls still read `0xB600`
> afterwards, because the driver rewrites them.~~

**Corrected in section 57.** Something else does reach those registers: an
ARM helper at `0x08141324`, which restarts both channels once a frame.
The sentence about the pokes was wrong twice over. "480 pokes landed" meant
only that `poke()` found *a* map containing the address and called
`memmove`; the harness's maps are the memory regions, and the IO register
file is not among them, so those writes never reached `0x040000C6` at all
and the `0xB600` read back afterwards was never evidence of a rewrite. A
write that does reach it -- the same zero stored from **inside** the
cartridge, in front of the driver's tick -- holds both controls at `0x0000`
and silences the capture, which is how section 57 could measure anything.

### Limits of this section

- The register states are mGBA's. Section 26 established that the *source*
  register is this core's bookkeeping rather than what the game wrote, and
  the same caution applies to the rest of them; what is new here is that the
  destinations are the FIFOs and the control is a sane `0xB600`, both of
  which the code at `0x08135D7C` also writes.
- ~~Which writer keeps them enabled after the setup's stores are nopped is
  unidentified. The three pool words for `0x040000C6` in the driver are at
  `0x08135DD8`, `0x08135E8C` and `0x08135F58`, and the third belongs to the
  stop path, so the question stands.~~ **Answered in section 57**: the
  helper at `0x08141324`, which is ARM and therefore needed neither a pool
  word nor a `movs`/`lsls` pair.
- Mode 1 was read, not run: the game passes 2, and section 26's limit on
  mode 1 still holds.
- Twenty frames of one walk for the register states, 240 for each capture.

## 57. What re-enables them: an ARM helper, one half a frame

Section 56 ended on a routine that writes `0xB600` into both sound DMAs'
controls and an experiment saying it cannot be the one that matters: nop its
two enabling stores and the controls still read `0xB600` with the music
playing. The writer that survives those nops is an **ARM** helper at
`0x08141324`, and it restarts both channels once every frame.

### Why four searches missed it

Every search was for Thumb, and in Thumb `0xB600` is awkward: too big for
one `movs`, so it is `movs rX, #0xb6` then `lsls rX, rX, #8`, or a pool word.
In ARM it is one instruction. The data processing immediate is an 8-bit
value rotated right by an even amount, and `0xB6` rotated right by 24 is
`0xB600`:

```
0x08141330   e3a06cb6   mov r6, #0xb600      ; imm8 0xb6, rotate field 12
```

and the registers are reached as displacements from a base held in a
register -- `strh r6, [r5, #0xc6]` with `r5 = 0x04000000` -- so no pool word
anywhere in this helper holds `0x040000C6`. That is the same disguise the
game's own disabler wore in section 56, where the base was `0x040000B0` and
the channel stride `0xC`; the difference is that this one is also ARM.

The bounded negatives are worth keeping, because each is a search that was
correctly run and correctly found nothing:

| searched over 8,388,608 bytes | found |
| --- | --- |
| Thumb `movs rX, #0xb6` + `lsls rX, #8` | 2, both in the setup (26, 56) |
| Thumb `movs rX, #0x5b` + `lsls rX, #9` | 0 |
| pool words **equal** to `0xB600`, with a loader | 1 word at `0x086C2E90`, 0 loaders |
| pool words whose **low** half is `0xB600`, with a loader | 25 words, 0 loaders |
| pool words whose **high** half is `0xB600`, with a loader | 0 loaders |
| a second copy of either enable sequence | 1 occurrence each, at `0x08135DC8` and `0x08135E5E` |
| ARM `mov rX, #0xb600` | **4**, at `0x08141330`, `0x08141380`, `0x081413B0`, `0x081413F0` |

The last row is the answer. The first six are why it took this long.

### Four helpers, one caller

The four sit in the driver's ARM section, immediately before the plain-ARM
mixer build of section 47, three of them behind a Thumb veneer (`0x4778`,
`bx pc`) so Thumb code can `bl` into ARM:

| entry | its word | ARM body | what it restarts | callers |
| --- | --- | --- | --- | --- |
| `0x08141320` | `0x4778` | `0x08141324` | both channels, source from `r0` | **1** |
| `0x08141370` | `0x4778` | `0x08141374` | DMA 1 alone | 0 |
| `0x081413A0` | `0x4778` | `0x081413A4` | DMA 2 alone | 0 |
| `0x081413D0` | `0xE12FFF1F` | `0x081413D4` | both, source read through the engine | 0 |

The fourth's entry word is not a Thumb veneer at all: `0xE12FFF1F` is `bx pc`
in **ARM**, which from ARM jumps past the body's own prologue and from Thumb
is not an instruction. So the fourth helper has no Thumb entry point, which
is a second reason nothing calls it and worth separating from the first --
one of these is unused, the other is unreachable the way its neighbours are
reached.

and each body is the textbook restart -- stop the channel, reload its
source, start it again -- because a DMA whose repeat bit is set will not
take a new source until it is disabled:

```
0x08141324   push {r0-r8, sb, sl, fp, ip}
0x08141328   mov  r5, #0x4000000
0x0814132c   mov  r4, #0
0x08141330   mov  r6, #0xb600
0x08141334   strh r4, [r5, #0xc6]     ; DMA1CNT_H = 0        -- stop
0x08141338   str  r0, [r5, #0xbc]     ; DMA1SAD   = r0       -- the half
0x0814133c   strh r6, [r5, #0xc6]     ; DMA1CNT_H = 0xb600   -- start
0x08141340   strh r4, [r5, #0xd2]     ; and the same three for DMA 2
0x08141344   str  r0, [r5, #0xc8]
0x08141348   strh r6, [r5, #0xd2]
0x0814134c   pop  {r0-r8, sb, sl, fp, ip}
0x08141350   bx   lr
```

Only the first is reached, from `0x0813614A`, with `r0 = r4`: the half the
driver has just finished filling. The fourth would not have needed an
argument at all -- it reads `[0x030065D0]`, then `[engine + 8]` as an index
and `[engine + index * 4]` as the half -- and nothing calls it. So the
driver ships four ways to restart its DMAs and uses one, which is the same
shape as the two mixers of section 47 and the nine step tables of section 46:
this driver is a library with one customer.

### The experiment, with a graded control

Nopping the two re-enabling stores inside the helper -- `0x0814133C` and
`0x08141348`, each `e1c56cb6`/`e1c56db2` replaced by `mov r0, r0` -- against
the shipped run and against nopping only DMA 2's, module 8, the same walk,
180 frames of capture:

| run | DMA1 / DMA2 control | mean \|left\| | peak | the mixer filled |
| --- | --- | --- | --- | --- |
| as shipped | `0xB600` / `0xB600` | 800.3 | 8,064 | 267..665 of 704 |
| both re-enables nopped | `0x0000` / `0x0000` | **0.0** | **0** | 267..665 of 704 |
| DMA 2's alone nopped | `0xB600` / `0x0000` | **400.2** | **4,032** | 267..665 of 704 |

The middle row is the one section 56 could not get: the controls stay at
zero, the capture is silent, and the mixer goes on filling the ring exactly
as before. Mixing and playback are separable, and this helper is the whole
of playback.

### The second channel is not a second stream

The bottom row is exact, not approximate: half the mean and half the peak,
8,064 to 4,032. The reason is in the sources. Over 120 frames the two
channels were pointed at the **same** address on 120 of them -- DMA 1 into
FIFO A and DMA 2 into FIFO B, one ring half feeding both -- and
`SOUNDCNT_H` reads `0x330E`, which sends A to both speakers and B to both
speakers. So the two FIFOs carry the same bytes and the output is the
driver's mono stream summed with itself. Removing one channel removes one
term of that sum, which is a halving and not a muting, and nothing about
the stream changes.

> This also retires the idea that the pair is stereo. There is one stream.
> The second DMA buys 6 dB and nothing else.

### One half a frame, and never the one playing

The helper is called once a frame. Sampling `DMA1SAD` every frame for 120
frames gives exactly two values, `0x03005BB0` and `0x03005D10`, the engine's
two ring halves, 352 bytes apart; every one of the 118 complete runs is
**1 frame** long.

And the halves are strictly double-buffered. Poisoning both with `0xA5` and
running exactly one frame, eight times over:

| frame | ~~played~~ the source register named | `0x03005BB0` rewritten | `0x03005D10` rewritten |
| --- | --- | --- | --- |
| 0 | `0x03005D10` | 0 / 352 | **352 / 352** |
| 1 | `0x03005BB0` | **352 / 352** | 0 / 352 |
| 2 | `0x03005D10` | 0 / 352 | **352 / 352** |
| ... | alternating | ... | ... |

352 bytes are laid down every frame, all of them in one half and none in the
other, for eight frames running, and the half alternates. At 59.727 frames a
second that is 21,024 bytes a second -- which is exactly the rate ladder's
entry for this index (reload `0xFCE2`, rate 21,024, samples 352, section 23).
The ring, the ladder and the helper agree on one number.

> **The column heading was wrong, and section 59 fixes it.** It said
> "played", from `DMA1SAD` -- and section 26 had already established that
> *that* register is this core's bookkeeping rather than what the game
> wrote. Read as written, the table then says the mixer rewrites the half
> being played, which is the opposite of double buffering, and the prose
> above it said the opposite of the table. The arbiter is audibility, in
> section 59: poisoning the half the source register names changes **nothing**
> in the capture, and poisoning the other one rails it. So that column names
> the half about to be **filled**, the mixer never writes the half being
> sounded, and the conclusion of this section stands -- on a measurement of
> what is heard rather than on a register.

### Limits of this section

- The callers were found by scanning **Thumb** `bl` pairs across
  `0x08008000`..`0x08160000`. An ARM `bl`, or a call through a pointer
  table, would not have been seen; "0 callers" for the other three means no
  Thumb `bl` reaches them, not that nothing can.
- The other three helpers are read, not run. What section 47 says about the
  second mixer applies here too: built, correct-looking, and nothing in this
  cartridge asks for it.
- Section 56's caution about mGBA's registers is now partly discharged for
  these two: a write from inside the cartridge moves them, and the capture
  follows -- to silence, and to exactly half. Whether the hardware agrees is
  untested; this is an emulator observation, not a console one.
- Module 8, one walk. 180 frames of capture a run, 120 frames of source
  sampling, 8 frames of the poison test.
- Why `[0x03005BB0]` and not the other half is pointed at on a given frame
  is the caller's business, at `0x08136148`, and is not read here.

## 58. The caller: which half, and what it does when the mixer misses

Section 57 left the choice of ring half to "the caller's business, at
`0x08136148`". The caller turns out not to choose at all, and the two fields
it keeps beside the index turn out to be a missed-deadline detector with a
response attached -- one that this cartridge can never run.

> **Sharpened in section 64**, and the "can never run" is stronger than this
> section establishes. The detector is the design's intent, not a live
> mechanism in this build: the initialiser writes `[+0x08] = 0` and
> `[+0x0C] = 1`, and the flip carries `[+0x0C] = [+0x08] ^ 1` forward
> exactly, so the two words are **never equal** and the comparison at
> `0x08136140` can never fire. The patches below set the flag by breaking
> one of the flip's two stores, which no runtime condition does -- they sit
> in one straight-line block. So the response is unreachable for two
> independent reasons: the zero gate measured here, and that invariant.

### The hand-over reads an index it does not set

The whole function is eleven instructions:

```
0x08136130   push {r4, lr}
0x08136134   r2 = [0x030065D0]       ; the engine
0x08136136   r1 = [r2 + 0x08]        ; the index, 0 or 1
0x08136138   r0 = r1 << 2
0x0813613a   r0 = r2 + r0
0x0813613c   r4 = [r0]               ; so the half, the pointers being at +0 and +4
0x0813613e   r0 = [r2 + 0x0C]
0x08136140   cmp r0, r1
0x08136142   bne 0x08136148
0x08136144   r0 = 1
0x08136146   [r2 + 0x10] = 1         ; only when the index did not move
0x08136148   r0 = r4
0x0813614a   bl 0x08141320           ; section 57's helper, on that half
0x0813614e   r0 = r4                 ; and hand the half back to the caller
```

So `[engine + 0x08]` names the half and nothing here moves it. The flip is
at the **end of the mixing routine**, twelve instructions after the mix
returns:

```
0x081363e4   r0 = [0x030065D0]
0x081363e6   r1 = [r0 + 0x08]
0x081363e8   [r0 + 0x0C] = r1        ; remember the half just dealt with
0x081363ec   r1 ^= 1
0x081363ee   [r0 + 0x08] = r1        ; and switch to the other one
```

and the `eors` is used three more times -- at `0x081362B8`, `0x08136314`
and `0x081363D4` -- purely as "the half that is *not* playing", to pass the
one being filled. Only `0x081363EE` writes it back.

### Who writes these fields, counted properly

| field | written at | read at |
| --- | --- | --- |
| `+0x08` the index | **2**: `0x08136838` (init, 0), `0x081363EE` (the flip) | 6 |
| `+0x0C` the previous index | **2**: `0x0813683C` (init, 1), `0x081363E8` | **1**, the comparison above |
| `+0x10` the flag | **2**: `0x0813683E` (init, 0), `0x08136146` | **1**, at `0x08136244` |
| `+0x14` the gate | **1**: `0x08136842` (init, **0**) | **1**, at `0x0813623E` |
| `+0x1C` the counter | 3: the init and two in the counting path | 1 |

> That table took two tries, and the first was wrong in both directions. A
> scan that accepts any `str rX, [rY, #0x14]` inside a function that loads
> the engine pointer somewhere credited the engine with three writers of
> `+0x14` that actually write a **channel** record (`0x0813748C`,
> `0x08137DAE`, `0x08137DC6`) and one writer of `+0x10` that writes the
> player (`0x08136AC6`, through `[0x030065DC]`). Tracking the register that
> holds the dereferenced pointer fixed that -- and then lost the flip,
> because bailing out at the first `bl` misses that the driver re-reads the
> pointer through a preserved `r4` afterwards. Modelling the call convention
> instead -- `r0`-`r3` clobbered, `r4`-`r7` preserved -- found all ten sites
> that had been read by hand.

### What the comparison means

The flip always leaves `+0x0C` and `+0x08` different. So the hand-over's
`cmp` can only succeed if the flip has **not** run since the last hand-over:
the mixer missed its frame. `[engine + 0x10]` is a starvation flag, and two
patches show it:

| run | index | previous | flag | the half changed | capture |
| --- | --- | --- | --- | --- | --- |
| as shipped | 1,0,1,0,... | always its complement | **0** on 120/120 | 119 of 119 | mean 690.3 |
| the flip nopped | frozen at 0 | 0 | **1** on 120/120 | **0** of 119 | **0.0** |
| the record nopped | 1,0,1,0,... | stuck at the init's 1 | **1** on 120/120 | 119 of 119 | mean 690.4 |

The middle run is also a reminder of how the double buffer works: with the
index frozen the mixer always fills the *other* half, which is never played,
and the played half is the one the initialiser zeroed -- so the result is
silence rather than a buzz. The third run shows the flag latching: equality
only happens on alternate frames there, but nothing ever clears `+0x10`, so
it reads 1 from the first one onwards.

### The response, and the gate that disables it

The flag's one reader, `0x08136234`, is not a counter but a comfort-noise
generator. Both gates must pass, and then:

```
if [engine + 0x14] == 0: return 0              ; the gate
if [engine + 0x10] == 0: return 0              ; nothing flagged
[engine + 0x1C] += 1 ; if > 0x3B: 0            ; the counter, wrapping at 59
if [engine + 0x1C] > 0x1D:
    memset(buffer, 0, count)                   ; via 0x08150098
else:
    repeat count times:
        [engine + 0x18] += 0x055B9156          ; an accumulator
        *buffer++ = [engine + 0x18] >> 27      ; arithmetic, so -16..15
return 1                                       ; and the caller aborts its mix
```

Thirty flagged frames of quiet noise, thirty of silence, alternating for as
long as the mixer keeps missing -- about half a second of each, at a
sixteenth of the rail. It is dither rather than repair: something deliberate
to put in the ring instead of whatever stale bytes it held.

And it is **unreachable as shipped**, because `[engine + 0x14]` is written
in exactly one place and that place writes zero. Forcing it open from the
harness, which can reach RAM, exercises the whole path:

| run | the counter | the flag |
| --- | --- | --- |
| gate forced, the flip nopped | 1, 2, 3, ... **0..59**, 147 single rises, 2 wraps in 150 frames | set on 150/150 |
| gate forced, the flip intact | **0** throughout | set on 0/150 |
| as shipped | 0 throughout, gate 0 | 0 |

The second row is the control that matters: with the gate open and the mixer
healthy the counter does not move, so it counts **starvations and not
frames**.

Forcing the counter separates the two branches, since classifying frames by
the value read afterwards is ambiguous:

| forced counter | at the compare | both halves span | all-zero frames |
| --- | --- | --- | --- |
| 5 | 6, so the noise branch | **-16..15** over 60 frames | 0 of 60 |
| 40 | 41, so the zero-fill branch | -2..1 | **59 of 60** |

`-16..15` is exactly what an arithmetic shift of 27 allows, and the one
non-zero frame in the zero-fill run is its first, before the response had
reached both halves. Heard rather than inferred, the noise run's capture
peaks at **6,144**, and 6,144 is 16 x 384 -- sixteen being the shift's
range and 384 the output units a buffer byte is worth with both FIFOs
routed, measured in section 36 for an entirely different purpose. Two
sections agree on a number neither was looking for.

### The frame, in order

The game's audio frame is three calls in one routine at `0x080FC2D8`:

```
0x080fc2dc   bl 0x08136130    ; hand the half filled last frame to the DMAs
0x080fc310   bl 0x0813629C    ; the sequencer's tick (section 43)
0x080fc314   bl 0x081363C4    ; mix into the other half, then flip
```

which is why playback runs exactly one frame behind the mix, as section 53
measured from the other end.

### Limits of this section

- The writer counts are a straight-line analysis over 77 literal loads of
  the engine pointer: conditional branches are walked through rather than
  followed, so a write on a path this misses would be missed. Its one
  verifiable claim -- that it finds every site read by hand -- holds for
  all ten.
- The gate was forced from the harness, not by the cartridge. Whether any
  build of this game sets `[engine + 0x14]` is unknown; in this one nothing
  does. (`testTone`, `src/game/sound_tone.c`.)
- `0x08150098` is read as a memset from its two call sites, both passing
  zero in `r1` and a length in `r2`. It was not traced.
- Module 8, one walk, mGBA: 120 frames a run for the fields, 150 for the
  gate, 200 for the noise, 60 a branch for the forcing.
- Why the sequencer's tick sits between the hand-over and the mix rather
  than before both is not established; the order is read, not justified.

## 59. The order of the tick: free here, and not free in general

Section 58 read the game's audio frame as three calls and left the middle
one's position unexplained. The first thing wrong with the question was its
premise: the three are not "hand over, sequence, mix".

### What each call actually does

```
0x080FC2DC   bl 0x08136130   hand the half filled last frame to the DMAs
0x080FC310   bl 0x0813629C   the tick
0x080FC314   bl 0x081363C4   the second pass
```

The **tick** does far more than sequence. Its first three calls are the
module-open paths of sections 38 and 43 (`0x0813615C`, `0x08135F74`,
`0x08135FF0`); then it **clears** the half it is about to fill --
`memset(half, 0, [engine + 0x1BD0])` through `0x08150098`, from either of
two branches depending on `[engine + 0x1BF4]` and the legacy halfword at
`[engine + 0x1BBC]`; then it runs the starvation check of section 58; and
then it **mixes the music** into that half, `0x08136D3C` with
`[player + 0x0B94]`, the module's own channel count.

The **second pass** mixes the **effects**: `0x08137260` walks the channel
records from `[player + 0x0B94]` to `[player + 0x0B9C]` -- the ones the
reserver of section 43 hands the effect subsystem -- into the same half, and
**then flips** the index.

> So the second call finishes a buffer the tick started, and the flip is the
> last thing in the frame. The flip riding inside that call is what makes the
> order interesting: permute the calls and the flip moves with them.

### Permuting them changes nothing -- exactly nothing

The bodies take no arguments and the hand-over's return value is discarded,
so the order can be permuted by rewriting the three `bl` targets in place.
Comparing the mixer's own output -- the 352 bytes it writes each frame, read
back exactly, rather than the capture, which goes through the emulator's
resampler -- over 120 frames of module 8:

| compared | best lag | blocks identical |
| --- | --- | --- |
| as shipped against itself | 0 | **120 of 120** |
| as shipped against the tick moved after the second pass | -1 frame | **119 of 119** |
| as shipped against the hand-over moved last | -1 frame | **119 of 119** |

Byte-identical. Not similar: identical, every block, with the one-frame
offset that the permutation's effect on the sampling point explains. The
capture comparison that was tried first gave a residual of 0.27 at its best
lag against 1.28 at lag zero, which is the resampler and not the mix -- a
reason to measure a driver's output where the driver writes it.

### Why it is free, and when it would not be

The reason is not that the order is irrelevant. It is that the **second pass
has nothing to write**: sections 25, 29 and 30 found that this game never
asks for a sound effect, so `0x08137260` walks an empty range and the only
thing the second call does is flip.

Giving it something to write takes some care. The sound-effect work forced
an effect by replacing the music request at `0x080FCE90` with a call to the
dispatcher, which leaves **no module open** -- and the effect capacity is
whatever channels the module does not use, so that method yields `0..-1`
channels and silence in both orders. It has to be fired *beside* the music
instead, from a trampoline on `0x080FC346`, a per-frame call in the same
routine that is not one of the three, and fired **periodically** rather than
every frame: re-triggering it every frame makes its contribution identical
each time, which hides the very difference being looked for. Fired once every
64 frames, with module 8 playing and channels 8..11 reserved for effects:

| compared | with the effect sounding | blocks identical, best lag in +-4 |
| --- | --- | --- |
| shipped against the tick moved after the second pass, **no effect** | -- | 119 of 119 |
| the same two, **effect fired every 64 frames** | 120 of 120 frames in both | **0 of 116** |

So the permuted order is not a delay of the shipped one; it is different
audio. The mechanism follows from where the flip sits: with the flip between
the two passes, the music goes into one half and the effects into the other,
so a buffer ends up holding the music mixed on one frame and the effects
mixed on the next. The effect is still heard -- it sounded on 120 of 120
frames in both orders -- but it is no longer aligned with the music it was
mixed against.

> **The order is therefore not arbitrary and not currently observable.** The
> shipped order is the one that puts both passes into the same buffer before
> the flip, which is the only order that mixes a frame's music and a frame's
> effects together. This cartridge would sound the same in any of the three,
> and only because it never fires an effect.

### What this also corrected

Settling where the mixer writes needed the question put as audibility rather
than as registers, and that overturned a column heading in section 57.
Poisoning one half at a time with `0xA5` -- `-91` signed, against a music
byte that peaks near 21 -- for 120 frames:

| poisoned | the driver rewrote | capture mean | against the control |
| --- | --- | --- | --- |
| neither, the control | -- | 690.3 | 1.00x |
| the half `DMA1SAD` names | 352 of 352 | **690.3** | **1.00x** |
| the other half | 0 of 352 | **24,566.7**, peak 24,576 | **35.59x** |

The half the source register names is inaudible and is the one the driver
refills; the other is what reaches the speakers and the driver never touches
it. Section 57's conclusion -- a strict double buffer, 352 bytes a frame,
never the half being played -- is right, and its table's "played" column was
not. Section 26's warning about that register was there to be read.

### Limits of this section

- ~~The permutations are of the three `bl` targets only. Moving the bodies,
  or splitting the flip out of the second call, was not tried, and the
  obvious fourth order -- the flip before both passes -- is not reachable
  this way.~~ **Done in section 60**, which takes the flip out as a stub,
  reaches those orders, and finds that the only placement that changes
  anything is the one between the two passes -- the one this section's
  order B was.
- The effect run fires one sound id, 29, every 64 frames in one scene. Which
  ids reach which channels is section 30's subject and is not revisited.
- The claim that the shipped order is the only one aligning a frame's music
  with its effects follows from the reading of where the flip sits plus the
  0-of-116 measurement; it was not confirmed by listening for a misaligned
  effect.
- Module 8, one walk, mGBA, 120 frames a run; the capture comparison used a
  4-sample stride over 60,000 samples.

## 60. The flip taken out: the frame is a cycle, and only one cut matters

Section 59 could permute three `bl` targets, and the flip rode inside the
third of them, so the orders that needed the flip on its own stayed out of
reach -- above all the one that flips **before** either pass has filled
anything. Taking it out answers that, and replaces section 59's conclusion
with a sharper one.

### The surgery, and the two controls that validate it

The flip is six halfwords at the end of `0x081363C4`, immediately before
that function's epilogue:

```
0x081363e4   2068   ldr  r0, [r4]        ; r4 still holds the engine pool
0x081363e6   8168   ldr  r1, [r0, #8]
0x081363e8   c160   str  r1, [r0, #0xc]
0x081363ea   0122   movs r2, #1
0x081363ec   5140   eors r1, r2
0x081363ee   8160   str  r1, [r0, #8]
0x081363f0   10bc   pop  {r4} ; pop {r0} ; bx r0
```

so it can be excised with six `mov r0, r0` -- the `bne` at `0x081363D2`
then lands on the first of them, which is harmless -- and rebuilt as a
28-byte stub in the ROM's filler, carrying its own literal for
`0x030065D0`. Composite stubs of the form "call X, then Y" then let the
flip sit at any point in the frame. Five placements, module 8, 120 frames,
comparing the **whole ring** -- both halves at every frame boundary, so that
nothing depends on which half a register names:

| | placement | index | capture | rings matching the shipped run |
| --- | --- | --- | --- | --- |
| **D** | at the end of the second pass, where it was | 0,1 | mean 689.6, peak 7,296 | **120 of 120** at lag 0 |
| **E** | before everything | 0,1 | 689.6, 7,296 | 0 as ordered pairs, **120 of 120** as unordered |
| **F** | after the hand-over, before both passes | 0,1 | 689.6, 7,296 | 0 ordered, **120 of 120** unordered |
| **G** | between the two passes | 0,1 | 689.6, 7,296 | **120 of 120** at lag 0 |
| **H** | nowhere -- no flip at all | **0** | **0.0, 0** | 0 of 116 |

D is the control that says the surgery is faithful: the flip rebuilt as a
stub and called from the same place reproduces the shipped ring byte for
byte. H is the control that says the stub is what supplies the flip: without
it the index freezes and the output is silent, exactly as section 58 found.

> E and F differ from the shipped run only in **which buffer holds which**.
> Compared as ordered pairs they match nothing; compared as unordered pairs
> they match all 120 frames. The flip moving across the frame boundary
> inverts the parity of the two halves and ~~changes nothing else~~.

**Corrected in section 61.** That is true of E and false of F. Both write
identical bytes -- the ring is the same, frame for frame -- but in F the
buffer those bytes go into is the one just handed to the DMAs, so the sound
is not the same: 4.5% of the old buffer is heard and the rest is overwritten
mid-playback. E's parity swap shows up as its two poison levels exchanging;
F's tear shows up as both of them collapsing to a tenth. "The same buffers"
was taken for "the same output", and only one experiment separated them.

### H also corrects a detail of section 58

Nopping the flip in section 58 set the starvation flag on 120 frames of 120.
Removing it here sets it on **none**. Both are right: section 58 nopped only
the store at `0x081363EE`, leaving the record at `0x081363E8` to copy the
index into `+0x0C`, so the two agreed and the hand-over saw equality. Taking
out all six halfwords removes the record too, and the initialiser leaves
`+0x08` at 0 and `+0x0C` at 1 -- never equal, so nothing is ever flagged.

> The starvation detector needs the record to work. A driver that stopped
> flipping *and* stopped recording would starve silently, undetected, which
> is the one failure its own detector cannot see.

### What the flip's position actually decides

All four placements agree, so the position looks free -- and that cannot be
the whole story, because section 59 found that moving the entire second call
**did** change the audio once an effect was firing. Moving that call puts the
flip between the two passes, which is placement G. So the question is not
where the flip is but whether it **separates the two mixing passes**. D, E
and F keep the music pass and the effect pass on the same side of it; G does
not.

With one effect fired every 64 frames beside the music, from the trampoline
of section 59, each placement against D:

| placement | no effect | with the effect | capture, with the effect |
| --- | --- | --- | --- |
| E before everything | 120 of 120 | **120 of 120** | mean 2,591.0, peak 14,208 |
| F after the hand-over | 120 of 120 | **120 of 120** | 2,392.7, 14,208 |
| G between the two passes | 120 of 120 | **0 of 116** | 2,419.5, 14,208 |

> **The flip may be cut anywhere in the frame except between the two passes.**
> The hand-over plays `half[index]` and each pass fills `half[index ^ 1]`, so
> the four operations form a cycle and the frame boundary can be put at any
> point in it -- which is why three of the four placements are
> indistinguishable, and why section 59's permutations were too. What the
> flip must not do is fall between two passes that are meant to reach the
> same buffer. Section 59's order B was placement G in disguise.

### Limits of this section

- The stub is a faithful copy of the six halfwords, and D proves it against
  the shipped ring; it is not the same code path, since it is reached by
  `bl` and keeps its own literal.
- The placements are the four reachable by putting the stub before or after
  one of the three existing calls. The flip in the middle of a pass, or
  twice in a frame, was not tried.
- ~~With the effect firing, E and F match D's rings frame for frame while
  their capture means differ by up to 8% (2,392.7 against 2,591.0, with the
  same peak). The ring comparison is the authority, as section 59
  established; the likeliest cause is the effect's trigger phase moving
  inside the 120-frame window, and that was not pinned down.~~ **Answered in
  section 61, and the guess was wrong**: the effect fires on the same two
  frames in every placement. F's 8% is a tear -- it fills the buffer the
  DMAs were just handed -- and the ring comparison, taken as the authority
  here, is exactly what cannot see it.
- One sound id, 29, in one scene, module 8, one walk, mGBA.

## 61. The effect's phase was not the answer: one placement tears

Section 60 left one number unexplained and guessed at it. With an effect
firing, the two placements that cross the frame boundary matched the
reference ring frame for frame, yet one of them -- the flip moved to just
after the hand-over -- captured a mean 8% lower at the same peak. The guess
was that the effect's trigger phase had moved inside the capture window. It
had not. The explanation is a tear, and it can be located to within a few
bytes.

### The guess, refuted in one line

The trigger fires when the game's own frame counter is a multiple of 64, and
that counter is bumped once a frame whatever the calls do. Recording the
frames on which it fires:

| placement | fired on frames |
| --- | --- |
| D, at the end of the second pass | **39, 103** |
| E, before everything | **39, 103** |
| F, after the hand-over | **39, 103** |

Identical. The effect's phase is not involved at all.

### Content and sound, a frame at a time

Two series, one frame per entry over 130 frames: the **content**, summing
the absolute value of every byte in both halves of the ring, and what is
**heard**, the mean of the capture produced during that frame.

| placement against D | content | heard |
| --- | --- | --- |
| E, before everything | lag 0, residual **0.0000** | lag 0, residual **0.0001** |
| F, after the hand-over | lag 0, residual **0.0000** | lag **+1**, residual **0.0761** |

The content totals agree exactly -- 575,133 over the first 120 frames in all
three. So the driver writes identical bytes, and section 60's reading of the
buffers was right. But a pure one-frame delay would leave nothing over, and
F leaves 7.6%: something is read while it is being written.

### Which half is heard, and E really is a parity swap

Poisoning one half with `0xA5` on every frame and reading the level, against
a baseline of about 721 with nothing poisoned:

| placement | half 0 poisoned | half 1 poisoned |
| --- | --- | --- |
| as shipped | **12,651.2** | 12,627.4 |
| D, at the end | 12,650.4 | 12,628.0 |
| E, before everything | **12,628.1** | **12,650.4** |
| F, after the hand-over | **1,257.1** | **1,264.1** |

E's two numbers are the shipped pair **exchanged**, each matching to within
one unit: a parity swap, exactly as section 60 said. F's collapse to a tenth
of the level is something else, and section 60 was wrong to call it the same
thing.

### The tear, located

The trace says why. With `i` the index at the frame's start, each pass takes
"the other half" from the index **as it stands when that pass runs**:

```
D   hand over half[i] ; the passes fill half[i ^ 1] ; flip
E   flip ; hand over half[i ^ 1] ; the passes fill half[i]
F   hand over half[i] ; flip ; the passes fill half[i]        <-- the same one
```

so in F the mixer fills the buffer the DMAs were handed a moment earlier.
Poisoning one eighth of both halves at a time, 44 bytes of 352, says how
much of it survives to be heard and which part:

| eighth | as shipped | F, after the hand-over | F as a share |
| --- | --- | --- | --- |
| 0..44 | +2,981.0 | **+1,080.2** | **36.2%** |
| 44..88 | +2,992.5 | **0.0** | 0% |
| 88..132 | +2,976.6 | 0.0 | 0% |
| 132..176 | +2,977.5 | 0.0 | 0% |
| 176..220 | +2,977.4 | 0.0 | 0% |
| 220..264 | +2,980.5 | 0.0 | 0% |
| 264..308 | +2,986.5 | 0.0 | 0% |
| 308..352 | +2,961.7 | 0.0 | 0% |

As shipped, every eighth of the buffer contributes the same amount, flat to
within 1%: nothing overwrites the buffer being played, which is section 59's
conclusion measured a different way. In F, **only the first eighth is heard
at all**, and only a third of it; the other seven contribute exactly zero.

> So the DMAs get through about **36.2% of 44 bytes, some 16 of the 352**,
> before the mixer overwrites the rest: 4.5% of the buffer. And the
> whole-half poison gives the same fraction independently --
> (1,257.1 - 720.5) / (12,651.2 - 721.5) = **4.5%** -- which is how a tear
> of that size shows up as an 8% drop in the mean and a 7.6% residue that no
> shift can remove.

### Limits of this section

- ~~Why the DMAs have consumed only ~16 bytes when the mixer arrives is not
  established here. The driver was measured entering at scanline 160 of a
  frame (section 36), so the two do not obviously agree, and nothing in this
  section pins the timing down; the 4.5% is a measurement, not a
  derivation.~~ **Answered in section 62**: 16 bytes is one sound-FIFO DMA
  request, the four words of section 56, and the scanline was never going to
  explain it. Delaying the passes moves the figure in whole requests.
- The eighths are 44 bytes, so the tear point is located to one eighth and
  then only by a ratio inside it.
- One sound id, 29, module 8, one walk, mGBA; 60 frames a poison run, 130
  for the series.
- F is a patch, not a shipped path: nothing in this cartridge tears.

## 62. The sixteen bytes are one DMA request

Section 61 measured that when the mixer fills the buffer the DMAs were just
handed, 16 of its 352 bytes are heard, and could not say why 16 -- the
driver runs at scanline 160, which gives no such number. The answer was
already in section 56, written down five sections earlier for another
purpose: a sound-FIFO DMA moves **four words, sixteen bytes, per request**.

### The edge is at 16, to the byte

Poisoning a suffix of both halves and reading the level, the contribution
falls off linearly and stops dead:

| poisoned from byte | level | above the baseline |
| --- | --- | --- |
| 0 | 1,800.7 | +1,080.2 |
| 4 | 1,533.6 | +813.1 |
| 8 | 1,262.8 | +542.3 |
| 12 | 992.2 | +271.7 |
| 14 | 856.4 | +135.9 |
| 15 | 786.1 | **+65.6** |
| **16** | 720.5 | **+0.0** |
| 17, 20, 32 | 720.5 | +0.0 |

Each byte is worth about 67.5 of the level and the sixteenth is worth 65.6,
so the sixteen are heard in full and the seventeenth is not heard at all.
Not "about 16": 16.

### It is not the rate, and not the buffer

Forcing a different module through the same patch gives a ring of the same
352 bytes -- the rate belongs to the scene, not the module -- and **zero**
survivors: poisoning from byte 0 changes nothing. So the figure is not a
property of the clock or of the buffer's size. What differs between those
two runs is how much work happens between the hand-over and the mixer's
write.

### The quantum, by delaying the passes

If the survivors are whole requests already latched into the FIFO, the count
can only be 0, 16, 32, ... and inserting a delay between the flip and the
two passes should move it in those steps. A stub of `subs`/`bne` turns does
the delaying; the edge is found by binary search, since a suffix starting
before it is heard and one starting at or after it is not:

| delay | the edge | in requests |
| --- | --- | --- |
| none | **16** | 1 |
| 1,600 turns | **16** | 1 |
| 3,200 turns | **48** | 3 |
| 6,400 turns | **80** | 5 |
| 12,800 turns | -- | the run broke the scene; not a measurement |

Every edge is a whole number of 16-byte requests. Never 20, never 24, never
72. Together with the module that gives 0, the measured counts are 0, 1, 3
and 5 requests.

> ~~The three non-zero counts are **odd**, which is a 32-byte step -- and 32
> bytes is the FIFO's own depth, eight words. That is an observation, not a
> conclusion: four delays are not enough to say requests always arrive in
> pairs, and nothing here was arranged to test it.~~ **Refuted in section
> 63**: those four delays are a 1 : 2 : 4 ladder, so increments of one, two
> and four requests come out as 1, 3, 5 whether or not anything is paired.
> Cut the delay axis finely and the even rungs are there -- 2, 4, 6 and 8
> requests -- so the quantum is one request of sixteen bytes and the odd run
> was an artefact of the ladder.

### Two runs that were not measurements

Both are recorded because each looked like a result first.

- The delay stub's branch was `bne -2`, which in Thumb targets the branch
  itself rather than the `subs` before it -- an infinite loop inside the
  audio routine. The three runs made with it reported a 176-byte ring and a
  silent capture, which reads as "zero survivors" and is in fact a hung
  frame. The offset has to be `-3`.
- ~~The longest delay, 12,800 turns, breaks the frame honestly: the ring
  comes back at 176 bytes with a baseline of 428.5, the engine having
  re-initialised for another scene. A delay long enough to miss the deadline
  measures nothing about the tear.~~ **Corrected in section 64**: nothing
  re-initialised and no deadline was missed. 176 bytes is rate-ladder index
  0, the menus, and the run never left them -- the race was never entered.
  With the walk stretched, 12,800 turns reaches the race perfectly well. The
  run is still unusable for measuring the tear, but because it is not in the
  race, not because the frame broke.

> Hence the guard every run now passes first: the race's own ring size and a
> live baseline, or the run is thrown away rather than averaged in.

### Limits of this section

- ~~Four delays, one of them invalid, and the correspondence between turns
  and requests is monotone but was not calibrated in cycles: 1,600 turns
  moved nothing, 3,200 moved it two requests, 6,400 moved it two more.~~
  **Calibrated in section 63** over 22 valid delays: the fit is 1,331 turns
  a request, and a request is 12,768 cycles of the clock, so a turn of this
  stub costs about **9.6 cycles** -- which is what a Thumb `subs`/`bne` pair
  fetched from ROM costs. The relation is monotone in the large and off by
  one rung twice in 21 neighbouring pairs.
- That the survivors are the FIFO's contents is an inference from the
  quantum matching the DMA's transfer size. Nothing here reads the FIFO.
- The 16 bytes are measured with the flip moved -- a patch. Nothing in this
  cartridge tears, so this is the size of a wound that is never inflicted.
- Module 8, the race scene, one walk, mGBA, 60 frames a poison run.

## 63. The requests are not paired: a ladder, not the machine

Section 62 ended on an observation it was careful not to call a conclusion.
The edges measured were 16, 16, 48 and 80 bytes -- 1, 1, 3 and 5 requests --
and all three non-zero counts were odd, a step of 32 bytes, which is the
sound FIFO's own depth of eight words. It reads as a pair of requests.

It is not. Those four delays are **none, 1,600, 3,200 and 6,400 turns**: a
1 : 2 : 4 ladder. A quantity rising at one request per so many turns, probed
at delays in that ratio, produces increments of one, two and four requests
and therefore the sequence 1, 3, 5 -- whether anything is paired or not. The
pattern was in the choice of delays, not in the hardware.

### What the edge actually counts

Worth stating plainly before measuring, because it explains why only whole
requests can ever be read. The poison is written to both halves at the top
of a frame; the mixer then overwrites all 352 bytes of the playing half when
the driver runs; the DMAs walk the half once over the frame. So the DMAs
read poison from the suffix's start up to **wherever they had got to when
the mixer wrote**, and fresh mixer output thereafter. The edge is that read
position -- and a FIFO DMA advances its source by four words at a time, so
the position can only be a multiple of sixteen.

That reframes section 61's figure. The 16 bytes are not the width of a
tear; they are **one request already latched** when the mixer arrived.

### Route one: cut the delay axis finely

The test is not more points of the same ladder. It is to bisect the delay
between each pair of anchors whose edges differ and ask whether an
intermediate rung exists, then sweep a linear ladder across the whole usable
range. 22 valid delays, each edge found by binary search:

| the rung | first reached at | in requests |
| --- | --- | --- |
| 16 bytes | 0 turns | 1 |
| **32 bytes** | 1,696 turns | **2** |
| 48 bytes | 3,200 turns | 3 |
| **64 bytes** | 5,600 turns | **4** |
| 80 bytes | 5,184 turns | 5 |
| **96 bytes** | 7,488 turns | **6** |
| 112 bytes | 8,512 turns | 7 |
| **128 bytes** | 9,024 turns | 8 |

Every count from 1 to 8 occurs, the even ones included. The requests are not
paired, and 32 bytes is not the step. The first delay to leave the 16-byte
rung was found by bisection at 1,696 turns and it goes to **32**, not 48.

### Route two: take DMA 2 away

If "a pair" meant DMA 1's request plus DMA 2's, then removing one channel
would have to change the step. The two channels take the same half from the
same source (section 57), and the helper's second start,
`strh r6,[r5,#0xd2]` at `0x08141348`, nops out in one ARM word. The edge is
then measured at four delays with both channels and with one:

| delay | both channels | DMA 1 alone | the level, both | one | ratio |
| --- | --- | --- | --- | --- | --- |
| none | 16 | **16** | 720.5 | 360.4 | 1.9992 |
| 2,400 turns | 32 | **32** | 718.8 | 359.2 | 2.0011 |
| 3,600 turns | 48 | **48** | 713.9 | 357.4 | 1.9975 |
| 5,600 turns | 64 | **64** | 630.2 | 315.1 | 1.9999 |

Identical on all four, while the level halves exactly -- four more
confirmations of section 57's summed mono pair, at delays it never used. So
the pair was never the two channels either.

### The delay, calibrated

With 22 valid points a least-squares fit gives **0.012023 bytes a turn**,
that is **1,331 turns per 16-byte request**. A request is 16 samples at the
race's 21,024 Hz, and at 16,777,216 cycles a second that is **12,768
cycles**; so a turn of the stub costs about **9.6 cycles**, which is what a
Thumb `subs`/`bne` pair fetched out of ROM costs. Section 62's uncalibrated
delay is now a clock.

### Where the scale ends, both ends

Two delays read off the scale rather than on it, and both are reported as
such rather than as rungs:

- **1,000 turns: nothing survives.** The edge is 0, meaning the mixer wrote
  before the DMAs had taken a single request of the new half.
- **6,016 turns: everything survives.** The edge is 352, the whole half,
  meaning no suffix was ever silent.

Neither is a measurement of the quantum: at the ends the method cannot tell
a position from a crossed half boundary. And the ladder has a ceiling --
from **10,496 turns** up, every run comes back with a 176-byte ring, the
engine having re-initialised for another scene. Section 62 knew only that
12,800 turns broke it; the break is now bracketed between 9,984 and 10,496.

### Repeating a run is not a control

Each of seven delays was run three times, and each triple came back
**identical to the decimal** -- baselines of 693.3, 693.3, 693.3 and so on.
mGBA with the same ROM, the same walk and no live input is deterministic, so
a repeat re-executes the same trace and measures nothing. The off-scale
readings are reproducible in exactly that empty sense. What separated them
from rungs was not repetition but the guards: the scene's own ring size, a
live baseline, and the ring's two half pointers read again at the end of
every capture and required to be the ones that were poisoned.

### Limits of this section

- 8 of the 22 rungs in a half were reached. The usable delay range stops
  near 10,000 turns, which buys 128 bytes of the 352; rungs 9 to 21 were
  never visited, so "every count occurs" is established for 1 to 8.
  **Section 64 names why the range ends**: the scripted walk stops reaching
  the race, not anything breaking. A longer walk would buy the remaining
  rungs, the audio frame's own budget being 28,125 turns -- nearly three
  times what was spent here.
- The staircase is monotone in the large and ragged by one rung in the
  small: 2 of 21 neighbouring pairs are out of order (5,504 turns reads 80
  where 5,600 reads 64; 9,024 reads 128 where 9,472 reads 112). The mixer's
  own work varies from frame to frame and the delay is not locked to the
  sample clock.
- That the latched quantity is the FIFO's contents is still an inference
  from the quantum matching the DMA's transfer size. Nothing here reads the
  FIFO, and the 32-byte depth remains two requests -- it is simply not what
  sets the step.
- The whole staircase is measured with the flip moved, which this cartridge
  never does. Module 8, the race scene, one walk, mGBA, 60 frames a run,
  threshold 20 on the mean level.

## 64. The delay's ceiling was my walk's; the real one is a frame

Sections 62 and 63 both stopped at the same wall. Above about 10,000 loop
turns of delay inserted into the audio frame, every run came back with a
176-byte ring and a lower level, which section 62 wrote up as "the engine
having re-initialised for another scene" and section 63 bracketed between
9,984 and 10,496 turns. Neither asked what that state was.

It is the menus. **176 bytes is rate-ladder index 0**, 10,512 Hz, the
ladder's own entry for them, and the engine's rate field reads 10,512 to
match. Nothing re-initialised and nothing broke.

### The race was never entered

Tracing the ring length across the whole walk settles it, since the race's
index 4 is not asked for by the scene but by the game's single sound-id
entry at `0x080FCE90` when the id crosses 7:

| delay | the ring, across the walk |
| --- | --- |
| none | 176 from frame 30, **352 from frame 1,686** |
| 9,996 turns | 176 from frame 30, **352 from frame 1,686** |
| 9,997 turns | 176 from frame 30, and **never anything else** |

So the broken runs did not leave the race; they never reached it. And the
game's own tick at `0x03005560`, which advances once a game frame and is
reset when the engine re-initialises, shows the race arriving later and
later as the delay grows -- 88 frames of it inside the capture undelayed,
then 85, 86, 78, 75 and **67** at 9,996 turns -- while the runs that stay in
the menus read about a thousand.

### Three reasons it is the walk and not a budget

- **The edge is one turn wide**: 9,996 turns reaches the race, 9,997 does
  not. Found by bisection, and on a deterministic emulator an exact edge is
  no surprise -- but a budget that one loop turn of ten cycles decides is
  not a budget.
- **It is not monotone.** With the walk stretched to 600-frame idles, a
  delay of **12,800 turns reaches the race** -- the very delay section 62
  called broken -- and so does 20,000. 9,997 turns still does not. A limit
  that a bigger delay passes and a smaller one fails is a phase, not a
  ceiling.
- **The figure is nowhere near any budget**: 9,997 turns is about 96,000
  cycles, 0.34 of a frame.

The walk is open loop -- 240 idle frames, start for six, 240 idle, then ten
rounds of a-for-six and 120 idle -- so once the game runs slightly behind,
the scripted presses land on the wrong menu screens and the race is never
started.

### The real budget, with no input at all

Take the presses out and the artefact goes with them. The title screen is
silent, so the level says nothing, but two instruments work there: the
game's tick, and the engine's buffer index, whose flip can be counted. Both
are read over 60 frames while the delay grows:

| delay | of a frame | ticks | flips | cost read back |
| --- | --- | --- | --- | --- |
| 0 to 28,000 turns | up to 0.96 | **60 / 60** | 59 | fits |
| 30,000 turns | 1.03 | 56 | 55 | 300,960 cycles |
| 35,000 turns | 1.20 | 48 | 47 | 351,120 cycles |
| 40,000 turns | 1.37 | 42 | 41 | 401,280 cycles |
| 50,000 turns | 1.71 | 33 | 33 | 510,720 cycles |
| 60,000 turns | 2.05 | 28 | 27 | 601,920 cycles |

Bisected, the tick holds 60 of 60 up to **28,125 turns** and drops one at
**28,139** -- about **270,000 cycles, 0.962 of a frame**. So the audio
frame's budget is a frame, and the game's own per-frame work is the
remainder, about **10,800 cycles, under 4%** of one.

Two things follow from the flips tracking the ticks. The engine mixes once
per **game** frame, not once per emulated frame, so an overrunning audio
frame does not starve the ring -- it slows the whole game down and the DMAs,
still clocked by their own timer, play each half more than once. And the
cost in cycles can be read straight back out of the tick rate, which is the
right-hand column; it agrees with the bisected figure to within the
coarseness of counting whole ticks over 60 frames.

### And the engine cannot see any of it

Section 58 read `[engine + 0x10]` as a missed-deadline flag, set by the
hand-over when the buffer index equals the record beside it. At every delay
above, up to an audio frame costing 2.05 frames, that flag reads **0 on 60
of 60 frames** and the starvation counter stays 0. The flag is not merely
quiet; its condition is unreachable.

The initialiser at `0x0813682C` writes `[+0x08] = 0` and `[+0x0C] = 1`, and
the flip does `[+0x0C] = [+0x08]` then `[+0x08] ^= 1`, which carries
`[+0x0C] = [+0x08] ^ 1` forward exactly. Two writers each, both known, both
in one straight-line block with no branch between them. Measured over 60
frames, with the reachable states listed by patch:

| the engine | the pair `([+0x08], [+0x0C])` | equal | flag set |
| --- | --- | --- | --- |
| as shipped | (0, 1) and (1, 0) | **0 / 60** | **0 / 60** |
| the flip's own store nopped | (0, 0) | 60 / 60 | 60 / 60 |
| the record store nopped | (0, 1) and (1, 1) | 30 / 60 | 60 / 60 |
| both stores nopped | (0, 1) | 0 / 60 | 0 / 60 |
| the whole flip nopped | (0, 1) | 0 / 60 | 0 / 60 |

Breaking either store on its own sets the flag, which is how section 58
found it; breaking both leaves the invariant intact and the flag silent. So
the detector is the design's intent and not a live mechanism here, and the
starvation response is unreachable for **two** independent reasons: the gate
at `[+0x14]`, written once with zero, and this invariant.

> The flag's word is read correctly, which is worth proving rather than
> assuming: writing the record over the index from the harness before each
> frame sets the flag on **60 of 60** frames. It then reads (0, 1) and
> (1, 0) again at the sample point, the flip having restored the inequality
> inside the same frame.

### Limits of this section

- The budget is quoted in cycles through section 63's 9.6 cycles a turn,
  which is itself a fit, so the 270,000 carries about a per cent of
  uncertainty. The bisection brackets the turn count to 14 turns, not to one.
- ~~The tick is read as one per game frame because it advanced 60 times in
  60 frames undelayed and tracked the flips thereafter; its reset at the
  engine's re-initialisation is inferred from the menus' runs reading about
  a thousand where the race's read tens, not from the store that clears
  it.~~ **Read in section 66**: the tick is incremented at `0x080FC2E0`,
  two instructions after the hand-over call, so it counts **audio-frame
  invocations** -- which, the audio frame running in the interrupt handler,
  means serviced interrupts. And the store that clears it is
  `0x08133B4E`, inside the game's frame limiter at `0x08133AF0`: that
  routine halts, waits for a flag, compares the tick against its argument
  and zeroes it once the count is reached.
- ~~The budget is measured on the title screen, where the mixer has nothing
  to mix. A frame with real sequencer and effect work has less slack, and
  the figure for the race was not measured -- the walk cannot hold the race
  still for a delay sweep, which is the whole point of this section.~~
  **Measured in section 65**, by making the delay a word the harness writes
  rather than an immediate: the race is reached with it at zero and the
  delay raised afterwards. The race holds 60 of 60 ticks to **23,935 turns**
  and loses one at **23,949** -- 0.818 of a frame -- so its own per-frame
  work is **50,986 cycles, 18.2%**, against 13,584 for the title screen
  through the same stub. The slack is still 2.4 times the delay this section
  took for a ceiling.
- That the DMAs keep consuming while the game slows is an inference from the
  flips falling with the ticks and the timer being untouched. The repeated
  half was not read out of the capture.
- Nothing here is a physical-console observation, and the whole sweep is one
  emulator, one ROM, one walk.

## 65. The budget in the race: 18% of a frame is the game's own

Section 64 measured the audio frame's budget on the title screen and said
plainly why it stopped there: a scripted walk cannot hold the race still
while the delay being measured slides the menus under the presses. That
limit is now lifted, and the race's figure is the interesting one, because
the title screen's mixer has nothing to mix.

### Two wrong turns first, both instructive

**Closing the walk is not enough.** Polling the engine costs the emulated
machine nothing, so the walk was closed around its own target: press, wait,
read the rate field, press again, and start measuring only once the race's
index 4 is actually up. That works -- and it still cannot sweep the budget,
because the race stops being *reachable* at a smaller delay than the budget.
At every delay that got there, up to 20,000 turns, the tick read a full 60
of 60.

**And the first "unreachable" was my own cap again**, the very mistake
section 64 is about. 25,000 turns looked unreachable under one schedule and
came up at frame 4,192 under a tighter one:

| delay | 40 presses, 60 apart | 300 presses, 20 apart | 200 presses, 120 apart |
| --- | --- | --- | --- |
| 20,000 turns | frame 2,352 | frame 1,956 | frame 2,256 |
| 22,000 turns | frame 2,286 | frame 2,320 | frame 2,508 |
| 25,000 turns | **never** | frame 4,192 | frame 8,052 |
| 28,000 turns | never | never | never |
| 32,000 turns | never | never | never |
| 40,000 turns | never | never | never |

So the negative is only worth recording three schedules deep: at 28,000
turns and above the race never comes up, after 25,446 emulated frames and
25,066 of the game's own ticks. Which is itself a result -- the race becomes
unreachable at about the delay where the audio frame stops fitting in a
frame -- but it is an obstacle, not a measurement.

### The instrument: a delay the harness can turn

The fix is to stop baking the delay into the ROM as an immediate. The stub
reads its loop count from a word in ROM filler instead, which `core.maps`
makes writable, so the race is reached with the count at **zero** and the
delay raised only afterwards. Setup and measurement are decoupled.

Two controls before using it. It reproduces section 64's fixed-stub sweep on
the title screen -- 60 of 60 ticks to 25,000 turns, then 55, 47, 41 and 27
at 30,000 to 60,000, one tick below the fixed stub each time, the extra load
and compare costing about 2,800 cycles a call. And the race now comes up at
**frame 1,428 every time**, whatever the delay is set to afterwards.

That second control buys something section 64 could not have: with the race
always starting on the same frame, the capture's level is comparable across
delays. Below the budget it is, to a tenth: **889.1, 888.8, 888.7, 889.1,
889.3** at 0 to 20,000 turns.

### The race's own frame costs 18% of one

| delay | of a frame | ticks | flips | level | peak |
| --- | --- | --- | --- | --- | --- |
| 0 to 20,000 turns | up to 0.68 | **60 / 60** | 59 | 888.7 to 889.3 | 8064 |
| 25,000 turns | 0.85 | 58 | 56 | 906.7 | 8064 |
| 28,000 turns | 0.96 | 52 | 52 | 920.7 | 8064 |
| 30,000 turns | 1.03 | 48 | 48 | 931.4 | 8064 |
| 35,000 turns | 1.20 | 42 | 42 | 947.1 | 8064 |
| 40,000 turns | 1.37 | 37 | 37 | 933.0 | 8064 |

Bisected, through the same stub on both screens:

| screen | holds 60/60 to | loses one at | of a frame | its own work |
| --- | --- | --- | --- | --- |
| the title screen | 27,831 turns | 27,845 | 0.952 | 13,584 cycles, **4.8%** |
| **the race** | **23,935 turns** | **23,949** | **0.818** | **50,986 cycles, 18.2%** |

So the race does **37,402 cycles more a frame**, 3.8 times the title
screen's own work, and the audio frame's slack falls to 0.86 of what it has
there. Both figures come from one stub, so the difference is clean even
though each carries that stub's own cost.

> **Relabelled in section 66.** "Its own work" is not the game's rendering:
> the audio frame runs in the **interrupt handler** and the main loop sleeps
> in the BIOS Halt between interrupts, so what these figures measure is the
> handler's cost per invocation -- the audio frame itself. Both numbers
> survive as **means**, measured directly against 49,919 to 53,174 and
> 14,236 to 15,061 cycles, but the quantity varies by a factor of 2.3
> between consecutive seconds.

And the delay section 62 took for a ceiling, 9,997 turns, is **42% of the
race's budget** -- two and a half times under it, in the scene where the
budget is tightest. Section 64's reading survives the harder test.

### What an overrun sounds like, where there is something to hear

The title screen could not say, being silent. In the race the peak never
moves from 8064 at any delay, and the level moves by about 5% once ticks are
being lost -- *upward*, 889 to 947 -- while the flips fall with the ticks.
That is the shape of material being replayed rather than lost: the driver
mixes once per game frame, the DMAs keep consuming at their own timer's
rate, and a half gets played more than once. Nothing clips and nothing goes
silent.

The engine still notices none of it: `[engine + 0x10]` reads 0 on 60 of 60
frames at every delay on both screens, as section 64's invariant requires.

### Limits of this section

- ~~The own-work figure is quoted at the threshold, where the frame has just
  stopped fitting. Read back out of the tick rate deeper into the overload
  it climbs instead of holding -- 50,582, 55,311, 63,120, 65,280 and 71,507
  cycles at 25,000 to 40,000 turns -- and the title screen's climbs the same
  way, 1.24 to 1.99 times its own threshold figure. The climb is a property
  of the method and is not explained here.~~ **Explained in section 66**:
  the quantity is not constant. Measured directly, the handler's cost swings
  between 32,223 and 78,660 cycles from one second of the race to the next,
  a factor of 2.4, and each delay's single 60-frame window catches different
  content -- a larger delay lets the game advance less far inside the same
  window. The climb is that variation sampled once per delay, not a bias in
  the estimator, whose per-window figures agree with the measured period.
- Both budgets include the stub's own cost, about 2,800 cycles a call, so
  each absolute figure is that much pessimistic. The difference between the
  two screens does not carry it.
- One race, one car, one moment of one module. The race's work varies with
  what is on screen, and this is a single 60-frame window beginning at frame
  1,428.
- The cycle figures go through section 63's 9.6 cycles a turn, itself a fit,
  so they carry about a per cent. The bisections bracket to 14 turns.
- That a half is replayed rather than dropped is still read off the flips and
  the level, not out of the capture's bytes.
- The unreachability of the race above 28,000 turns is a bounded negative:
  three input schedules, the longest 25,446 frames and 200 presses. Nothing
  says a fourth would fail.

## 66. The climb was the quantity, not the estimator

Section 65 left one thing unexplained: the cost read back out of the tick
rate climbs as the delay grows, 50,582 to 71,507 cycles in the race, where a
fixed cost would hold. Two readings and one new instrument settle it, and
they also relabel what sections 64 and 65 were measuring.

### Where the audio frame actually runs

The tick at `0x03005560` is incremented at `0x080FC2E0`, **two instructions
after the hand-over call** -- inside the audio frame itself. So it counts
audio-frame invocations, not frames of anything.

And the routine at `0x08133AF0` is the game's frame limiter:

```
0x08133AF6   [sp] = r0               ; the argument: how many ticks to wait
0x08133AFA   r2 = halfword [0x0300590C]
0x08133B02   r1 = r2 & 0xFFFE        ; clear bit 0
0x08133B08   halfword [0x0300590C] = r2
0x08133B16   svc #2                  ; the BIOS Halt
0x08133B18   r1 = halfword [0x0300590C]
0x08133B28   if (r1 & 1) == 0: halt again
0x08133B36   r0 = [sp]
0x08133B3C   r2 = [0x03005560]       ; the tick
0x08133B3E   if r0 >= r2: go back and wait
0x08133B4E   [0x03005560] = 0        ; the count reached: clear it
```

So the main loop **sleeps in the BIOS Halt** until the handler sets bit 0 of
a flag at `0x0300590C`, and the audio frame runs in that handler.
~~Section 64's "the game's own per-frame work" and section 65's "its own
work" are therefore neither the game's logic nor the race's rendering: they
are the **interrupt handler's cost per invocation**. The game's drawing is
not in them at all -- which is also why removing one DMA or moving the flip
has ever had any effect on the figure.~~ **Wrong, and measured in section
67.** The handler is entered once a frame and costs **37,243 cycles** in a
race, 13.3 per cent of a frame, where section 65's threshold put the
per-frame figure at 50,986. What the period of a delayed invocation holds is
everything the delay displaces -- the handler *and* the main loop's own
frame -- so sections 64 and 65 measured the game's whole per-frame work,
which is what section 65 called it before this section relabelled it.

> One limit falls out of this reading, and one claim does not survive the
> next section. Section 64 inferred the tick's reset from the menu runs
> reading about a thousand; the store is `0x08133B4E`. ~~And section 65's
> claim about "the race doing 3.8 times the work" is a claim about
> **audio** work: 352 bytes a frame against 176, plus the race module's
> sequencer and effects.~~ The 3.8 is a statement about the **whole frame**.
> The audio frame's own share of it is 36,749 cycles of 50,986 in a race and
> 1,953 of 13,584 on the title screen (sections 67 and 68), so in a race
> most of the frame's work *is* the audio frame, while on the title screen
> almost none of it is.

### The instrument: VCOUNT at the handler's entry

A stub in ROM filler at `0x08139200` records `VCOUNT` at the handler's entry
and counts invocations; the harness samples both every emulated frame. Below
the budget the entry line should stand still, an interrupt-started routine
always beginning at the same point of the frame. It does, and the line it
reads is **160** -- the scanline section 26 measured for the driver,
recovered here by a different route. The period then reads **228.00 lines
exactly**, one frame, and above the budget it is the invocation period, so
the cost is `period - delay` with no model in between.

### What the cost really does

| screen | delay | mean | min | max | spread |
| --- | --- | --- | --- | --- | --- |
| the race | 30,000 turns | 53,174 | 32,223 | 75,494 | **2.34x** |
| the race | 35,000 turns | 49,919 | 32,284 | 78,660 | **2.44x** |
| the title screen | 30,000 turns | 14,236 | 9,427 | 19,749 | 2.09x |
| the title screen | 35,000 turns | 15,061 | 10,460 | 16,588 | 1.59x |

Sixteen consecutive 60-frame windows each, cycles. The quantity swings by a
factor of **2.3** from one second to the next, and that is the answer: each
delay in section 65 was one 60-frame window, and a larger delay lets the
game advance less far inside it, so each sample caught different content.
The climb is the quantity varying, not the estimator drifting -- window by
window the tick estimator and the measured period agree, for instance 36,111
against 36,378 and 42,466 against 45,823.

Section 65's threshold figures survive as **means**: 50,986 against a
measured 49,919 to 53,174 in the race, and 13,584 against 14,236 to 15,061
on the title screen. What they do not survive as is constants.

### Three faults in the instrument, all mine

Each is recorded because each failed in a way that looked like data.

- **The scratch words were the pool words.** Holding a word's own address in
  it and then storing through that pointer overwrites the pointer: the first
  invocation turned the delay pool into a garbage count and hung the frame,
  reporting zero ticks at every delay including the control.
- **The emulated CPU cannot write to the cartridge.** With the scratch moved
  after the pool but still in ROM filler, the stores were simply dropped and
  the invocation counter never moved, while the game ran perfectly. Only the
  delay word can live in ROM, because the stub merely reads it and the
  harness writes it host-side. The counters went to EWRAM at `0x0203FF00`,
  with a sentinel word beside them checked after every capture.
- **`0x8809` is `ldrh r1,[r1]`, not `ldrh r1,[r0]`.** The encoding is
  `0x8800 | (imm5 << 6) | (Rb << 3) | Rd`. This one is the instructive one:
  it recorded a constant instead of VCOUNT, which made every period come out
  as a whole number of frames -- the same information the tick already gave,
  dressed up as a finer measurement. Nothing failed. The guard now is
  `assert 0 <= line < 228` on what is recorded.

### Limits of this section

- Sixteen windows a screen, at two delays, in one race of one module.
  ~~Why the cost swings 2.3x is not attributed here: the channel count, the
  effects and what is on screen were not varied against it.~~ **Attributed
  in sections 67 and 68, differently in the two scenes.** In a race it is
  the live voice count, to a law: the audio frame's own range over the same
  kind of windows is 34,735 cycles against this section's 43,271. On the
  title screen it is not the audio frame at all, which there is flat to
  1.11x while the figure above swings 2.09x, and what moves it is still
  unattributed.
- The period resolves the cost only above the budget; below it the period is
  228 lines by construction. The undelayed cost is therefore an
  extrapolation from the cost being flat in the delay, which these runs
  support but do not prove.
- `VCOUNT` has a resolution of 1,232 cycles. A window's period averages
  about fifty invocations, so the mean is finer than that, but jitter inside
  a line is invisible.
- The sentinel guards one word of the scratch region, not all of it.
- ~~The handler's cost includes anything else in the handler, which was not
  enumerated: "the audio frame's cost" is an upper bound on the driver's
  own.~~ **Enumerated in section 67** by wrapping the handler the game
  installs: the handler holds **494 cycles** more than the audio frame in a
  race and 415 more on the title screen, which is of the order of the
  wrapper's own cost, so there is nothing measurable in it but the audio
  frame.

## 67. The cost is the live voices, and the handler is the audio frame

> **Every cycle figure in this section is four times too small.** The
> timer's control word `0x82` selects prescaler **F/256**, not F/64, which
> section 68 measures at 255.99 cycles a tick. Everything that is a ratio
> survives untouched -- the line, the correlation coefficients, the slope's
> invariance under the intervention, the residuals across five rings, the
> spreads -- because every figure carries the same factor. The absolute
> cycle counts and the shares of a frame below do not. **Section 68 gives
> them rescaled**, and the sentences that compare them with sections 64 and
> 65 are struck where the factor changes what they say.

Section 66 left the swing unattributed and named three suspects: the channel
count, the effects, and what is on screen. The first is the answer -- and
getting there needed a better instrument than a period, which then also
overturned what sections 64 to 66 thought they were timing.

### A timer, not a scanline

Timer 0 carries the sample-rate reload, **`0xF9C4`** on the menus and
**`0xFCE2`** in a race -- the rate ladder's own first field, recovered here
off the live registers -- and timer 3 runs at prescaler 1024. But timers 1
and 2 read control word **zero** in both scenes and over 120 race frames, so
two of the four are free, and a free timer measures an invocation from
inside it:

| where | what the stub does |
|---|---|
| `0x080FC2DC`, before the hand-over | stop timer 2, reload it with zero, start it at prescaler 64 |
| `0x080FC314`, after the second pass returns | read the count into a 64-entry ring in EWRAM |

64 cycles of resolution, no frame bookkeeping, no delay stub, no estimator
-- and the game at full speed, which is what sections 64 to 66 could not
have. The first attempt did read `VCOUNT` once a frame and difference it,
and it returned **negative costs**: mGBA returns from a frame exactly where
the VBlank handler runs, so the frame index the host puts on an entry is
ambiguous by one frame. That ambiguity is the whole reason for the timer.

### What the audio frame costs

| screen | invocations | min | max | spread | mean | of a frame |
|---|---|---|---|---|---|---|
| a race | 600 | 2,688 | 19,392 | **7.21x** | 9,179 | 3.3% |
| the title screen | 600 | 448 | 512 | 1.14x | 496 | 0.2% |

One invocation a frame, **600 of 600**, on both screens. And the race's
7.2-fold swing is a line in one number -- the channels whose step at `+0x08`
is not zero and whose position at `+0x04` has not yet passed the limit at
`+0x0C`:

| live voices | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| mean cycles | 3,801 | 5,833 | 7,739 | 9,933 | 12,027 | 13,996 | 15,925 | 17,789 |
| invocations | 78 | 99 | 139 | 105 | 61 | 72 | 24 | 22 |

**r = +0.971** over 600 invocations and eight distinct counts, on the line
`1,751 + 2,031 a voice`. Reading "live" instead as "the position moved since
the frame before" gives the same thing, r = +0.968 and 2,010 a voice. The
title screen is **silent** -- not one channel has a step -- which is why its
figure is a floor and not a scene to compare against.

### The intervention

A correlation with a busy pattern is not yet a cost. So force every note
triple of the race module's channels from index *k* upwards into a rest --
tag `0xFF`, value `0x80`, the form section 7 settled -- and change nothing
else:

| channels kept | triples rested | live counts | mean | the line |
|---|---|---|---|---|
| 0..7 | 0 of 955 | 1..8 | 9,179 | 1,751 + **2,031** a voice |
| 0..3 | 350 of 955 | 1..4 | 6,853 | 1,663 + **2,038** a voice |
| 0..1 | 826 of 955 | 0..2 | 3,195 | 1,575 + **2,046** a voice |
| 0..0 | 893 of 955 | 0..1 | 2,368 | 1,557 + **2,053** a voice |

The mean falls by a factor of four and **the slope barely moves**: four
figures inside **1.1 per cent** of each other, and drifting upward as
channels are removed rather than scattering, which says the per-channel
overhead of a channel with nothing to play is small and not zero. The
rest-writer walks the
module's patterns block by block and asserts section 7's own bound -- each
pattern's blocks ending exactly where the next pattern begins -- on every
build, so a mis-walked module cannot be read as a measurement.

### Predicted, then measured, on five rings

Two scenes give two points, and two points fix the two unknowns of "a voice
costs a setup plus so much a sample" exactly, which is a fit and not a test.
So move the ring instead. `movs r1, #4` at `0x080FCEE6` and at `0x080FD1CC`
is the rate index the engine's initialiser is handed at the two sites that
ask for anything but zero; `r2` is 4 and `r3` is 2 at both, and `r1` is the
only argument that differs from the sites that ask for zero.

Index 7 came back at 352 with both literals moved, and the reason is in the
initialiser rather than in the patch:

```
0x08136704   cmp  r7, #4
0x08136706   bls  0x0813670A
0x08136708   movs r7, #4
```

> **The engine clamps the rate index to 4.** The ladder's rungs 5 to 8 --
> 446, 526 and 606 samples an invocation -- are unreachable through this
> initialiser, whatever asks. That is the same 4 the tool had recorded as
> `[engine + 0x1BC8]`, now read as a clamp in code rather than as a stored
> argument.

The five rings that are reachable, each measured in its own race, with the
module index at IWRAM `0x03000048` and the engine's own ring length asserted
so a patch that failed cannot be read as a measurement:

| index | ring | rate | mean | the line | r |
|---|---|---|---|---|---|
| 0 | 176 | 10,512 Hz | 5,693 | 1,637 + 1,108 a voice | +0.908 |
| 1 | 224 | 13,379 Hz | 6,675 | 1,695 + 1,360 a voice | +0.933 |
| 2 | 256 | 15,282 Hz | 7,216 | 1,654 + 1,525 a voice | +0.951 |
| 3 | 304 | 18,157 Hz | 8,305 | 1,750 + 1,794 a voice | +0.960 |
| 4 | 352 | 21,024 Hz | 9,179 | 1,751 + 2,031 a voice | +0.971 |

> A voice costs **179 cycles plus 5.28 a sample**: five rings, **r =
> +0.99985**, every residual within **0.6 per cent** (+0.0, -0.1, -0.3,
> +0.6, -0.2). Nothing was fitted to get there -- each slope was measured in
> its own race and the line across them drawn afterwards.

The fixed part barely moves across a ring that doubles, 1,637 to 1,751, so
it is per-invocation overhead and not per-sample work. The menu, measured
first and on the real menu module, agrees within 6 per cent at ring 176
(1,171 a voice) but has almost no leverage: two voices on 592 of its 600
invocations.

### And the handler is nothing but the audio frame

The BIOS takes the handler's address from `0x03007FFC`; the game puts
`0x030059E0` there, ARM code in IWRAM, and `IE` reads **`0x2005`** --
VBlank, VCount and GamePak. So an ARM wrapper poked into EWRAM starts
timer 1, calls the handler the game installed, reads the timer into a second
ring, and runs beside the timer-2 stubs, giving both numbers for the same
frame. Its twenty-two instructions are hand-encoded, so they are
disassembled and asserted before the poke -- each mnemonic by name, and each
pc-relative load by **which pool word it lands on**.

| screen | the handler | the audio frame | the difference |
|---|---|---|---|
| a race | 2,816..19,520, mean **9,311** (3.31% of a frame) | 2,688..19,392, mean **9,187** (3.27%) | **124 cycles** |
| the title screen | 576..640, mean **592** (0.21%) | 448..512, mean **488** (0.17%) | **104 cycles** |

600 entries in 600 frames on both screens -- the handler is entered **once a
frame** despite the two display interrupts being enabled -- and the
difference is the size of the wrapper's own cost. So there is nothing
measurable in the interrupt handler but the audio frame. ~~and the figures
sections 64 to 66 called the handler's cost are between five and twenty-five
times too large to be it.~~ **Rescaled in section 68**: the handler costs
37,243 cycles a frame in a race, which is 73 per cent of section 65's 50,986
and not a fifth of it, and 2,368 against 13,584 on the title screen. The
reading stands -- those budgets are the whole frame's work and the handler
is the audio frame -- but in a race the two are much closer than this
section's figures made them look.

Window by window, the handler and the audio frame move together, and that is
where section 66's swing goes:

| frames | the handler | the audio frame |
|---|---|---|
| 0..60 | 9,820 | 9,700 |
| 60..120 | 6,585 | 6,466 |
| 240..300 | 10,975 | 10,853 |
| 300..360 | 6,351 | 6,224 |
| 480..540 | **15,028** | 14,908 |
| 540..600 | 12,214 | 12,086 |

A 2.37-fold swing in the race, every cycle of it the audio frame's, and on
the title screen the handler is **flat at 2,368** over all ten windows while
section 66's figure there swung 2.09-fold. So the audio frame's swing is the
voices, measured. ~~Section 66's swing is mostly the main loop's work, which
this instrument does not touch, and the ratios agreeing at 2.3 is a
coincidence of size -- the audio frame's whole range in the race is 8,677
cycles against section 66's 43,271.~~ **Rescaled in section 68**, the audio
frame's range in the race is **34,735 cycles against section 66's 43,271**,
four fifths of it, so the two agreeing at 2.3 is not a coincidence: in a
race what section 66 watched swinging was mostly this. On the title screen
it was not, because there the audio frame does not swing at all, and what
moves section 66's figure there is still unattributed.

### Limits of this section

- 600 invocations a screen, one module in a race, one menu module, one
  emulator, one ROM. The title screen is silent, so its figure is the
  no-voice floor rather than a second scene to compare against.
- The timer's own six register accesses sit inside every figure: under
  1 per cent of a race's 9,179 cycles, but up to about a tenth of the title
  screen's 496. Every figure is a multiple of 64 cycles.
- The cost still varies **inside** a voice count: the cheapest one-voice
  invocation is 2,688 cycles where the one-voice mean is 3,801, and the
  dearest invocation is 19,392 where the line's eight-voice value is 17,999,
  7.2 per cent lower. A voice
  whose sample runs out part way through the buffer is mixed for part of it,
  so the count is a count of voices and not of samples mixed. That is the
  obvious reading and it was not measured.
- The voice count is also read once a frame, after the frame, so an
  invocation is scored against the records as they stood at the frame's end.
  That misalignment is the other candidate for the residual on r = 0.971,
  and the two were not separated.
- Why a voice costs 5.28 cycles a sample is measured, not disassembled: the
  mixer's inner loop was not counted instruction by instruction, so the
  split between 179 and 5.28 is a line through five rings and nothing more.
- The handler's non-audio work is an **upper bound** of 124 cycles, not a
  measurement: the wrapper's own cost is of that order and was not
  subtracted.
- Effects were not varied on their own. The live count mixes music and
  effect channels -- the race's effects live on channels 8 to 11 -- and no
  run here fired one deliberately.
- Nothing here is a physical-console observation.

## 68. The mixer's inner loop, and the factor of four in section 67

Section 67 ended with "why a voice costs 5.28 cycles a sample is measured,
not disassembled". Disassembling it took eleven instructions to explain --
and the first thing the explanation did was expose a unit error that ran
through the whole of section 67.

### The chain to the loop

The second pass at `0x081363C4` calls `0x08137260`, which is the
**per-channel loop**:

```
0x08137282   r0 = [channel + 0x0C]          ; the position's limit
0x08137284   if r0 <= 2: skip this channel
0x08137288   r6 = [channel + 0x18]          ; the gain
0x08137294   r0 = r6 * [engine + 0x1BB0] >> 6
0x0813729E   r2 = r0 * [engine + 0x1BA8] >> 6
0x081372A2   [channel + 0x18] = r2          ; both masters read 64
0x081372A6   if r2 < 0: [channel + 0x18] = 0
0x081372B2   r2 = [engine + 0x1BD0]         ; the ring, 352 in a race
0x081372B4   r3 = [engine + 0x38]
0x081372B6   r0 = the channel record, r1 = the buffer
0x081372BA   bl 0x08141360
0x081372BE   [channel + 0x18] = r6          ; the unscaled gain back
0x081372C0   next channel, while index < [player + 0x0B9C]
```

`0x08141360` is **not a function**: its two halfwords are `0x4718 0x0000`,
a Thumb `bx r3` thunk. So the routine that mixes one channel is whatever
`[engine + 0x38]` holds, chosen at runtime, and in a race it reads
**`0x03005B10`** -- ARM code in **IWRAM**, which is where the engine copies
it. Eleven instructions a sample:

```
0x03005B40   cmp   r4, sl              ; the position against the limit
0x03005B44   bge   out
0x03005B48   asr   r6, r4, #0xc        ; position >> 12, section 14's 20.12
0x03005B4C   add   r4, r4, r5          ; position += step
0x03005B50   ldrsb r7, [r3, r6]        ; the sample byte
0x03005B54   ldrsb r8, [r1]            ; the buffer so far
0x03005B58   mul   r7, sb, r7          ; times the gain
0x03005B5C   add   r7, r8, r7, asr #8  ; >> 8 and accumulate
0x03005B60   strb  r7, [r1], #1
0x03005B64   subs  r2, r2, #1
0x03005B68   bne   0x03005B40
```

That is section 12's gain, section 14's 20.12 position and section 28's
`>> 8` contribution, in one loop, with the clamp section 28 looked for
nowhere in sight: the accumulation is a plain signed byte add and wraps.

> **One correction, from section 69 -- and section 59 had it right all
> along.** The chain above is what the cartridge says statically, and the
> loop at the end of it is the one that spends the cycles, but ~~the second
> pass~~ is not how the **music** reaches it. `0x08137260` iterates the
> **effect** channels, from `[player + 0x0B94]` to `[player + 0x0B9C]`, and
> its mix call fires **0.00 times a frame** in a race; the music is mixed
> from inside the sequencer's tick, through `0x08136D3C`, which calls the
> same thunk at `0x08136E8C` six times a frame. Section 59 wrote both of
> those sentences before this section existed. Re-deriving a chain from the
> disassembly without re-reading the section that already held it is how
> this paragraph went wrong; everything measured below is the same routine
> either way, since both callers reach it through `[engine + 0x38]`.

### Eleven instructions cannot cost five cycles

Pointing `[engine + 0x38]` at an EWRAM wrapper that starts a timer, calls
the real routine and records both the elapsed count and the sample count it
was handed gives **1,810 calls** over 300 race frames. The mixer is called
in **chunks**: one to twelve calls a frame, handed anything from 1 to 352
samples, about 1.8 calls a voice, and the chunks of a voice sum to the ring.

And the first run of it said 5.36 cycles a sample -- **half a cycle an
instruction**, which no processor does. The unit was wrong, and it was wrong
in section 67 too.

> The timer's control word `0x82` is prescaler **F/256**, not F/64. Measured
> rather than looked up again, by starting the timer once from a guarded
> stub and reading the count once a frame against a frame's known 280,896
> cycles: `0x81` gives 4,389 ticks a frame (**64.00** cycles a tick), `0x82`
> gives 1,097.3 (**255.99**) and `0x83` gives 274.3 (**1024.05**).

So every cycle figure in section 67 is **four times too small**. Rescaled:

| | section 67 said | it is |
|---|---|---|
| the audio frame in a race | 2,688..19,392, mean 9,179 | **10,752..77,568, mean 36,749** |
| the same, of a frame | 3.3% | **13.1%** |
| on the title screen | 448..512, mean 496 | **1,792..2,048, mean 1,953** |
| the line in the voices | 1,751 + 2,031 a voice | **7,004 + 8,126 a voice** |
| a voice | 179 + 5.28 a sample | **716 + 21.11 a sample** |
| the handler | 9,311 / 592 | **37,243 / 2,368** |
| the handler's extra | 124 / 104 | **494 / 415** |

Everything that was a ratio is untouched: r = +0.971 and +0.99985, the
residuals within 0.6 per cent, the 1.1 per cent spread of the slope under
the intervention, the 7.21-fold swing, the 2.37-fold window swing.

**What should have caught it sooner.** Section 26 timed this same call by
scanline and got 8 to 49 lines, a mean of 24.91 -- and 9,179 cycles is 7.45
lines, *below* that minimum, while the true 36,749 is 29.8 lines, inside it
and near its mean. Section 67's own check compared the two and only tested
that both "vary several-fold". A check on the shape passed where a check on
the magnitude would have failed.

### Where the twenty-two cycles go

`WAITCNT` reads **`0x4014`** on the running machine: ROM wait state 0 is 3
cycles for a first access and 1 for a sequential one, with the prefetch
buffer on. The channel records put the sample pointer in the cartridge
(`0x080C2B85` on channel 0), the mixer's buffer is IWRAM
(`0x03005BB0`, DMA 1's source), and the code is IWRAM. So, in ARM7TDMI
cycles:

| | where | cycles |
|---|---|---|
| `cmp r4, sl` | | 1 |
| `bge` not taken | | 1 |
| `asr r6, r4, #0xc` | | 1 |
| `add r4, r4, r5` | | 1 |
| `ldrsb r7, [r3, r6]` | the sample, **in ROM at 3 waits** | **6** |
| `ldrsb r8, [r1]` | the buffer, IWRAM | 3 |
| `mul r7, sb, r7` | the gain is below 256, so one internal cycle | 2 |
| `add r7, r8, r7, asr #8` | | 1 |
| `strb r7, [r1], #1` | the buffer, IWRAM | 2 |
| `subs r2, r2, #1` | | 1 |
| `bne` taken | | 3 |
| | | **22** |

against a measured **22.13** cycles a sample on the 132 calls handed the
whole ring, and 21.4 as the slope across all chunk sizes. **The sample byte
coming from the cartridge is 6 of those 22** -- more than a quarter of the
mixer's time is the cartridge's wait states.

### The account is causal, not a coincidence of sums

Two instructions of the loop were replaced in IWRAM, with the delta
predicted from the table above **before** the run:

| the patch | predicted | the slope | the full-ring cost |
|---|---|---|---|
| as it is | -- | 21.43 | 22.13 |
| `mul r7, sb, r7` -> `and r7, r7, r7` | **-1** | 20.48 (-0.95) | 21.13 (**-1.00**) |
| `ldrsb r8, [r1]` -> `mov r8, #0` | **-2** | 19.54 (-1.89) | 20.15 (**-1.98**) |

Both land on the prediction, and the second confirms the buffer read is the
IWRAM three and not the cartridge six. Each patch changes what the mixer
produces, which is why this is a cost experiment and not a decode; the
routine is read back after every run to prove the poke held.

### And section 67's law comes out of it

A voice is handed the whole ring each frame, in about 1.8 calls:

| live voices | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| calls a frame | 2.0 | 3.7 | 5.3 | 7.2 | 9.1 | 10.4 |
| cycles in the mixer | 8,735 | 16,550 | 23,929 | 32,735 | 40,771 | 48,000 |
| samples handed | 404 | 759 | 1,051 | 1,436 | 1,784 | 2,087 |

which is **7,853 cycles a voice** by the differences of those means, against
section
67's **8,126** for the whole audio frame: the mixer is 97 per cent of what a
voice costs. And `352 x 21.44 + 1.8 x 248` = **7,993**, which is the law
rebuilt from the loop and the call.

### Limits of this section

- The cycle account is mGBA's charging, not a console's. It agrees with the
  ARM7TDMI's published S/N/I rules on eleven instructions and on two
  predicted deltas, which is the strongest thing an emulator can offer here,
  and it is still not silicon.
- The 22-cycle table assumes the sample read is non-sequential, which it is
  whenever the step moves the position by at least one byte; a step below
  `0x1000` would read the same byte twice and could be cheaper. That was not
  swept.
- `[engine + 0x38]` was read in a race, a menu and the title screen, but
  only the race's value is a routine: the other two read zero, because the
  engine is not up. Whether another routine is ever installed there -- a
  second mixer for mode B, say -- is not settled here.
- The audio frame's fixed 7,004 cycles a frame are not decomposed; the
  hand-over, the sequencer's tick and the buffer bookkeeping are in there
  together.
- 1,810 calls, one race, one module; the patches were run for 200 frames
  each.

## 69. The fixed 7,004 cycles, and where the mixing really happens

Section 68 accounted for the slope of section 67's line and left the
intercept as one block: "the hand-over, the sequencer's tick and the buffer
bookkeeping are in there together". They are not together at all, and
splitting them moved something section 68 had got wrong.

### The three calls, one at a time

The audio frame makes exactly three calls and they do not nest, so one free
timer can take each in turn: a stub at each site stops timer 2, reloads it
with zero, starts it at **prescaler 64** -- 64.00 cycles a tick, measured in
section 68, and the parts here are small -- calls that site's own target,
and adds the elapsed count to that site's accumulator in EWRAM.

| the call | a race | the title screen |
|---|---|---|
| `0x08136130`, the hand-over | **128**, flat | 144 |
| `0x0813629C`, the tick | **33,712** (10,240..60,224) | 1,344, flat |
| `0x081363C4`, the second pass | **389** (384..448) | 384 |
| all three | 34,229, 12.2% of a frame | 1,872, 0.7% |

Handing the filled half to the DMAs is **128 cycles** -- section 57's ARM
helper is four stores and a return. The second pass is 389, which is the
flip and nothing else. Everything the engine does a frame is in the tick.

### So the second pass does not mix the music, and section 68 should have known

**Section 59 had already read this correctly** -- "the tick ... **mixes the
music** into that half, `0x08136D3C`" and "the **second pass** mixes the
**effects**: `0x08137260` walks the channel records from
`[player + 0x0B94]` to `[player + 0x0B9C]`". Section 68 then re-derived the
chain from the disassembly, found the second pass's call to `0x08137260`,
and wrote that up as the path to the mixer **without checking the section
that already held it**. The fault is section 68's alone; what this section
adds is the first measurement of it. The call is there and it runs -- the
gate at `[engine + 0x1BF4]` reads **0** in a race, so the branch is not
taken -- but its mix call **never fires**:

| the mixer thunk's caller | calls a frame | cycles a frame |
|---|---|---|
| `0x08136E8C`, inside `0x08136D3C` | **6.03** | 27,047 |
| `0x081372BA`, inside `0x08137260` | **0.00** | 0 |

Because of what that loop iterates over. It runs the index from
`[player + 0x0B94]` to `[player + 0x0B9C]`, which section 31 read as the
**first effect channel** and the total: 8 to 12 in a race. So
`0x08137260` is the **effects'** mixer, and the four effect channels never
sound in these walks -- section 31 recorded exactly that over 1,440 frames.
The music is mixed somewhere else.

> **The music is mixed from inside the sequencer's tick**, through
> `0x08136D3C`, which calls the thunk at `0x08136E8C` six times a frame.
> That is also where section 68's chunking comes from: the driver mixes up
> to the next sequencer event, processes it, and mixes on.

### Inside the tick

Nine call sites, timed the same way (a race):

| | cycles a frame | calls a frame |
|---|---|---|
| `0x0813615C`, section 42's rate change | 64 | 1.00 |
| `0x08135F74` | 64 | 1.00 |
| `0x08135FF0` | 128 | 1.00 |
| `0x08150098`, the buffer clear | 512 | 1.00 |
| `0x08136234` | 128 | 1.00 |
| **`0x08136D3C`, the mixing driver** | **32,607** (9,088..59,136) | 1.00 |
| the tick's own body, by subtraction | 209 | -- |

and inside that driver:

| | cycles a frame | calls a frame |
|---|---|---|
| `0x08136C2C` | 1,657 | **0.26** |
| `0x081379E0` | 1,541 | **0.77** |
| the mixer, at `0x08136E8C` | 27,047 | 6.03 |
| its own body, by subtraction | 2,362 | -- |

### The sequencer, named by its two rates

Those two call rates are not arbitrary. A tracker ticks `tempo x 2 / 5`
times a second and takes `speed` ticks to a row, and section 5 read both
numbers out of every module header. So the rates are **predictable from the
cartridge**, and they were predicted before being measured:

| module | tempo | speed | ticks a frame | measured | rows a frame | measured |
|---|---|---|---|---|---|---|
| 7, a race | 117 | 3 | 0.784 | **0.77** | 0.261 | **0.26** |
| 3, a menu | 125 | 6 | 0.837 | **0.830** | 0.140 | **0.140** |

> `0x081379E0` is the **per-tick** routine and `0x08136C2C` the **per-row**
> routine: four figures from two modules, each within 1 per cent of what the
> header predicts. What either routine *does* was not read, only how often
> it runs and what it costs -- 2,001 and 6,373 cycles a call in the race,
> 629 and 2,314 in the menu, which is about three times less on a module
> with two channels instead of eight.

### The intercept, measured instead of extrapolated

7,004 is where section 67's line cuts the axis: a frame with no voice live,
which a race never has. Rest **every** note of the race module -- all 955
triples, tag `0xFF` value `0x80` -- and the race plays silence with its
engine fully up: 352 samples a frame, twelve channel records, the sequencer
still walking its patterns.

> The whole audio frame then costs **6,127 cycles** a frame, against the
> line's **7,004**: the extrapolation is **12.5 per cent high**. That is the
> direction section 67's own intervention predicted, its slope drifting from
> 8,126 up to 8,213 as channels were taken away, so the true curve is
> slightly convex and the line's intercept overshoots.

And those 6,127 account for themselves exactly:

| | cycles a frame |
|---|---|
| the hand-over | 128 |
| the tick's four small calls | 320 |
| the buffer clear | 576 |
| the mixing driver | 4,414 |
| ├ `0x08136C2C`, the rows | 1,467 |
| ├ `0x081379E0`, the ticks | 1,548 |
| ├ the mixer | **0** |
| └ its own body | 1,399 |
| the tick's own body | 192 |
| the second pass | 394 |
| the audio frame's own code | 103 |
| **the whole audio frame** | **6,127** |

Nothing is left over: the parts sum to the measured whole. And the mixer is
called **not once** when every note is a rest, which is the cleanest
confirmation that a rested channel is skipped rather than mixed at silence.

So the "fixed" part is **three quarters sequencer**: 3,015 of 6,127 in the
row and tick routines, plus 1,399 in the driver's own walk between them.
The hand-over, the buffer clear and the flip together are 1,098 -- under a
fifth.

### Limits of this section

- The fixed part is not a constant either: the silent race's audio frame
  runs from 2,560 to 12,032 cycles, a factor of 4.7, because a row boundary
  or a tick boundary falls inside some frames and not others. 6,127 is its
  mean over 600 invocations.
- ~~`0x08135F74`, `0x08135FF0` and `0x08136234` are timed and not read: 64,
  128 and 64-to-128 cycles are too small to care about, which is the only
  reason they are left unnamed.~~ **Read and named since**: `Player_OpenModule` and
  `Player_OpenModuleAgain` open the module asked for on the first or the second player
  (`src/game/sound_player.c`), `Driver_PlayTestTone` is the test tone (`src/game/sound_tone.c`).
- The buffer clear reads 512 cycles in a race and 576 with everything
  rested, a one-tick difference at this instrument's 64-cycle resolution, so
  those two are the same figure. 320 on the title screen, where the ring is
  176 rather than 352.
- The two sequencer routines are identified by their **rates**, which the
  module header predicts, and by nothing else. Neither body was
  disassembled, and the per-call costs are means over 300 frames of one walk
  each.
- The three-call sum in a race, 34,229, is not subtracted from section 68's
  36,749: those are different runs over different windows at different voice
  counts. At this run's mean of 3.4 voices section 67's line predicts 34,632,
  which the three calls account for to 99 per cent.
- One race, one menu, one module each, mGBA's charging rather than a
  console's.

## 70. The per-row routine: the song position, and three run-length cursors

Section 69 found `0x08136C2C` by its rate -- called `tempo x 2 / 5 / speed`
times a second -- and left its body unread. It is the sequencer's row step,
and reading it closes the loop back to the pattern format of sections 6 and
13: the cartridge's three run-length tracks appear in RAM as **three
counters a channel, each counting down one a row**.

### What it does

```
0x08136C38   if halfword [engine + 0x1BBC] == 0: nothing to do
0x08136C4A   [player + 0x38] = [player + 0x3A] = 0, byte [player + 0x4C] = 0
0x08136C56   r6 = [player + 0x40]            ; the row about to be decoded
             for ch in 0 .. [player + 0x0B94] - 1:
0x08136C78     r0 = bl 0x08136B68(player + 0x774 + ch * 0x58, carried, r6)
               carried = r0                  ; the return feeds the next one
0x08136C92   [player + 0x40] += 1            ; the row advances
             for ch in 0 .. [player + 0x0B94] - 1:
0x08136CB6     bl 0x08137CE0(player + 0x7C4 + ch * 0x58,
                             player + 0x54 + ch * 0x98)
0x08136CCC   if [player + 0x40] == [player + 0x08]:   ; the pattern ended
0x08136CD6     [player + 0x44] += 1                   ; the order index
0x08136CDE     if [player + 0x44] >= [[player] + 0x34]:
0x08136CE6       [player + 0x44] = 0
0x08136CEA       [player + 0x48] += 1                 ; times round the list
0x08136D08     [player + 0x40] = 0
```

Two passes over the **music** channels -- `[player + 0x0B94]`, which section
31 read as the module's own channel count -- with a decode of every channel
before any of them is applied, and the row advancing between the two. The
stride is `0x58`, **88 bytes a channel**, based at `player + 0x774`; the
applier is handed that record plus `0x50` together with the 152-byte channel
record of section 12, at its usual `player + 0x54 + ch * 0x98`.

> The decoder's return value is carried into the next channel's call. What
> it is was not read: it starts at zero each row and travels down the
> channels, which is the shape of a cursor or a running count, and the
> second loop does not see it.

### The song position, against the module header

| field | what | read live | the cartridge says |
|---|---|---|---|
| `[player + 0x40]` | the row about to be decoded | 0..63 | -- |
| `[player + 0x08]` | rows a pattern | **64** | **64** at `module + 0x13C` |
| `[player + 0x44]` | the order index | 0..3 seen | 12 orders at `[module + 0x34]` |
| `[player + 0x48]` | times round the order list | 0 | -- |
| `[player]` | the module | `0x08040D18` | **entry 7** of the nine at `0x77B834` |

Over 2,400 race frames the three position fields changed **421** times, and
**420** of those are one of the three transitions the code allows: a step to
the next row, a pattern end (row 63 to 0 with the order index up one), or an
order-list wrap. The one that is not is a jump from row 2 of order 3 to row
0 of order 0 -- ~~the start entry at `0x08135F60` restarting the module,
which the game does on its own~~ **the module changing**, as section 71
shows: at about 725 frames into this walk the music switches from module 7
to module 3, and the start entry resets the position with it.

### Both loops run once a channel a row

| | calls a frame | rows a frame | calls a row | the module's channels |
|---|---|---|---|---|
| a race, module 7 | **2.05** | 0.26 | **7.9** | **8** |
| a menu, module 3 | **0.28** | 0.140 | **2.0** | **2** |

Predicted from the header twice over: the rate from tempo and speed in
section 69, the count per row from the channel count here.

### Where a row's 6,373 cycles go

| | a race, module 7 | a menu, module 3 |
|---|---|---|
| the decoder `0x08136B68` | 636 a frame, **310 a call** | 91 a frame, 324 a call |
| the applier `0x08137CE0` | 789 a frame, **385 a call** | 182 a frame, 651 a call |
| the row routine's own body | 232 a frame, 892 a row | 364 a row |
| the whole row | **6,373 a row** | 2,314 a row |

So a row costs `890 + channels x 695` in the race, and the per-call figures
barely move between a two-channel module and an eight-channel one, which is
what a per-channel call should do.

### The 88-byte record is three run-length cursors

Dumping channel 0's record frame by frame -- section 14's method on a
different structure -- **8 of its 22 words ever change**: `+0x00`, `+0x04`,
`+0x08`, `+0x20`, `+0x24`, `+0x30`, `+0x34` and `+0x50`, the last being what
the applier is handed. The other fourteen hold zero throughout.

And three of them count **down by exactly one a row**: `+0x04`, `+0x24`,
`+0x34`. Three tracks, three cursors -- which is section 13's reading of a
block as three run-length tracks over the same rows, now visible in RAM.
Each sits beside a word that changes with it, so the record is three
`(something, rows remaining)` pairs plus the applied result.

The test is the cartridge. At a pattern's first row, each counter should
hold that channel's first `<rows>` byte for that stream, less one, because a
counter holds the rows left in the run **after** the row just decoded. The
order list and the pattern offsets give the pattern; the block's five
cumulative ends give the three streams:

| caught at a pattern start | 17 |
|---|---|
| counters equal to the ROM's first runs, less one | **13** |
| the exception, every time | the middle counter reads 0 where 63 is due |

Thirteen of seventeen on all three counters at once. ~~and the four that
miss are the same miss: the middle track -- the pairs of section 13's
stream 2 -- reading 0 instead of 63, and only at the pattern starts that
follow pattern 2 in the order list. The same pattern agrees when another
precedes it, so it is a carry-over from the pattern before and not a
misread of the format. **Not explained.**~~ **Explained in section 71, and
it is this measurement's fault**: the module playing changes during a long
race walk, those four starts belong to **module 3**, and they were compared
against module 7's bytes. Re-read the module at each start and it is
**318 of 318**, counters and cursors, over every channel of every start.

> The timing field conventions had to be got right before any of this
> agreed, and they are worth stating: `[player + 0x40]` names the row
> **about to be** decoded, since the routine reads it, decodes, then
> increments it; and a counter holds the rows remaining **after** the row
> just decoded, so a one-row run leaves zero. Reading the counters in the
> frame where the row field still says 0 gives the state left by row 63 of
> the previous pattern, which is how this measurement first came out 0 of
> 17.

### Limits of this section

- ~~The decoder and the applier are timed and their arguments read, not
  disassembled. What the carried return value is, and which of the three
  cursor pairs is which stream, are readings from position and behaviour --
  the counters' order matching the streams' order -- rather than from
  code.~~ **The decoder is read in section 72**: the carried value is the
  pattern block's address, threaded through the channels on row 0 and zero
  on every other row, and the three pairs are named from the calls --
  `+0x00` stream 0, `+0x20` stream 2, `+0x30` stream 3. **And the applier
  is read in section 73**: it is the note start, and every field it writes
  into the channel record comes from section 15's instrument record or from
  the nine-bit field.
- ~~Four of seventeen pattern starts disagree on the middle counter, always
  after one particular pattern. The next experiment is to log that track's
  runs across the boundary rather than only at row 0.~~ **Closed in section
  71**: the walk's module changes under the measurement, and with it re-read
  at every start nothing disagrees.
- The order index only reached 3 of 12 in 2,400 frames and the loop counter
  never left 0, so the order-list wrap is read from the code and from one
  restart, not watched happening.
- ~~`[player + 0x38]`, `[player + 0x3A]` and the byte at `[player + 0x4C]`
  are cleared at the top of every row and nothing here says what they
  are.~~ **Section 76**: `[player + 0x38]` is the **tick inside the row**,
  which the effects read as the gate that keeps them off the row's own
  tick; it runs 0 to 6 against module 1's speed of 6. The byte at
  `[player + 0x4C]` is still unexplained.
- One race and one menu, one module each; the cost figures are means over
  300 frames and carry mGBA's charging.

## 71. The middle counter: the walk changed module under the measurement

Section 70's four misses were written up as a carry-over from one pattern to
the next. They are nothing of the kind. The word beside each counter is a
**ROM pointer into the pattern data**, and logging those pointers across a
boundary showed them leaving module 7's patterns entirely.

### The cursors name the byte they sit on

Mapping a pointer back through the order list, the pattern offsets and the
block's five cumulative ends says exactly where a cursor is -- and at a
pattern's first row each one sits **just past the first entry of its
stream**:

| the pair | the stream | where the cursor lands | the entry's size |
|---|---|---|---|
| `+0x00`, `+0x04` | 0, the notes | byte **3** of the stream | a triple, 3 bytes |
| `+0x20`, `+0x24` | 2, the pairs | byte **2** | a pair, 2 bytes |
| `+0x30`, `+0x34` | 3, the third | byte **3** | a triple, 3 bytes |

So section 13's entry sizes -- triples in streams 0 and 3, pairs in stream 2
-- are confirmed from the running machine, by where the cursor stops.

### And the module playing changes mid-race

| | |
|---|---|
| the module index at IWRAM `0x03000048`, over 9,000 race frames | **7 and 3** |
| how often it changed | **5 times** |
| the first change | about frame **725** |

The walk presses a button every sixty frames, so the game moves in and out
of races and the music follows. Section 70's position run was 2,400 frames
and crossed the first of those changes; its seventeen pattern starts were
**six of module 7's and eleven of module 3's**, all compared against module
7's bytes.

> And module 3 is exactly where a middle counter of 0 comes from. On
> **channel 0** -- the channel section 70 compared -- its patterns **4, 5
> and 6** begin the middle track with a **one-row run** where every pattern
> of module 7 begins with 64:
>
> | module 7, every stored pattern | first runs `(1, 64, 64)` -> counters `(0, 63, 63)` |
> |---|---|
> | module 3, patterns 0 to 3 | `(1, 64, 64)` -> `(0, 63, 63)` |
> | module 3, patterns **4, 5, 6** | `(1, 1, 64)` -> `(0, **0**, 63)` |
>
> Module 3's order list is `[1, 1, 3, 4, 4, 1, 1, 4, 6, 7, 0, 2]`, so its
> orders 3 and 4 are both pattern 4 -- and orders 3 and 4 are exactly where
> section 70's four misses fell. The counter was right every time; the
> prediction was read out of the wrong module.
>
> This is a statement about channel 0 and not about a module. Surveying
> every channel of every stored pattern, the first runs are all over the
> place -- module 7's channel 1 opens `(4, 4, 64)`, its channel 7 opens
> `(1, 1, 64)` in four patterns, its channel 6 opens `(2, 1, 2)` in two --
> and nothing here says why. Module 3's pattern 5 never appears in its
> order list at all, so its runs are read and not played.

### Redone, and it is exact

With the module re-read at every pattern start, and the check widened from
channel 0 to **every channel of the pattern** and from the counters to the
cursors as well:

| | |
|---|---|
| pattern starts caught in 9,000 frames | **26** |
| cursors sitting just past their stream's first entry | **318 of 318** |
| counters equal to that entry's rows, less one | **318 of 318** |

Twenty-six starts across two modules, eight channels or two, three tracks
each. Nothing is approximate here: every pointer is a byte address computed
from the cartridge and every counter a byte read from it.

### What this costs the sections before it

- Section 70's "420 of 421 position changes" keeps its figure, and the one
  exception is now named: the module change at frame 725, which resets the
  position through the start entry.
- The timing runs of sections 67 to 69 are **600 emulated frames or fewer**
  from the moment the race is reached, so all of them sit inside the first
  module and none crosses a change. Section 66's sixteen 60-frame windows
  are 960 frames; under its delay the game advances far less per frame, and
  whether those later windows crossed a change was not checked.

### Limits of this section

- Why the module changes is not established. The walk is a button every
  sixty frames and the game goes where it likes; the five changes are
  observations of one walk, not a mechanism.
- The cursor check assumes the first entry of each stream is consumed at
  row 0, which is what 318 of 318 confirms, and says nothing about entries
  later in a stream: no cursor was followed through a mid-pattern run
  change.
- Module 3's pattern 5 never appears in its order list, so its first runs
  are read from the cartridge and not seen played. The count of stored
  patterns comes from the offsets table stopping where it stops rising --
  six for module 7 and seven for module 3 -- and module 3's order list names
  a 7, which that count does not cover: section 6 already warned that the
  stored count and the used count differ, and nothing here resolves it.
- One emulator, one ROM, one walk, two modules.

## 72. The decoder, and the carried value

Section 70 left two things open: what the value carried from channel to
channel is, and which of the three cursor pairs belongs to which stream.
Both are in `0x08136B68`, and reading it also turns section 70's counter
convention from an inference into a quotation.

### Two paths, and the carried value is the block

```
0x08136B68   r5 = r1                        ; the carried value
0x08136B6C   if r2 != 0: the other path     ; r2 is the row
             ; row 0:
0x08136B76   if r5 != 0: skip the lookup    ; a later channel
0x08136B7E   r3 = [player]                  ; the module
0x08136B8A   r0 = byte [module + 0x14C + [player + 0x44]]   ; the order list
0x08136B98   r0 = [module + 0x24C + r0 * 4]                 ; that pattern's offset
0x08136B9A   r5 = [player + 0x50] + r0                      ; the block
0x08136B9C   r4 = r5 + 0x14                 ; past the five cumulative ends
             ... the three readers, primed with their streams' starts ...
0x08136BDA   r5 = r4 + [r5 + 0x10]          ; + ends[4]: the NEXT channel's block
0x08136BDE   return r5
             ; any other row:
0x08136BEE   ... the three readers, each handed zero ...
0x08136C22   return 0
```

> **The carried value is the pattern block's address.** Channel 0 of row 0
> gets zero, computes the block from the order list and the offsets table,
> and each channel returns the block advanced by its own size, so the
> blocks are threaded through the channels in order -- which is section 6's
> "lay the channels' blocks end to end", walked. On every row but the first
> the decoder is handed nothing and returns **zero**: each track continues
> from its own record.

Three things in that lookup, checked on the running machine:

| | live | the cartridge |
|---|---|---|
| `[player + 0x50]`, the data base | `0x08041368` | `module + 0x650` = `0x08041368` |
| `[module + 0x24C]`, the first offset | -- | **0**, so pattern 0 sits at offset zero |
| `byte [module + 0x14C + order]` | -- | the order list of section 5 |

So the offsets table section 6 recorded "at `+0x250`" is a table at
**`+0x24C` indexed by the pattern number**, whose first entry is zero -- the
same bytes, one entry earlier, and now indexed rather than walked.

### The two readers are the run-length machine

`0x08136500` reads the triples of streams 0 and 3; `0x081364D4` reads the
pairs of stream 2. They are the same routine twice, over entries of three
bytes and of two:

```
0x08136500   if r1 != 0:                    ; a stream start was given
                 rows  = byte [r1]
                 value = (byte [r1+1] << 8) | byte [r1+2]   ; a triple
                 cursor = r1 + 3
             else:
                 cursor, rows, value = [r4], [r4+4], [r4+8]
             if rows <= 0:                  ; the run is exhausted
                 rows  = byte [cursor]
                 value = (byte [cursor+1] << 8) | byte [cursor+2]
                 cursor += 3
             rows -= 1
             [r4], [r4+4], [r4+8] = cursor, rows, value
             return value
```

> A track's state is **three words**: `+0x00` the cursor, `+0x04` the rows
> left, `+0x08` the value. That is exactly what section 70 watched moving,
> and `rows -= 1` after the re-read is its "rows remaining **after** the row
> just decoded" convention, now quoted instead of inferred. The pair reader
> is the same with two-byte entries and no stack frame at all -- it ends in
> `bx lr`, which is why it is the cheaper of the two.

And the decoder calls them at `record + 0x00`, `record + 0x20` and
`record + 0x30`, in that order, with streams 0, 2 and 3 -- so **section 70's
three pairs are named from the code**: `+0x00`/`+0x04` is stream 0,
`+0x20`/`+0x24` is stream 2, `+0x30`/`+0x34` is stream 3.

### The six bytes it writes

```
v0 = triple(record + 0x00, stream 0)
byte [record + 0x50] = (v0 >> 7) & 0xFF        ; (tag << 1) | the value's bit 7
byte [record + 0x51] = (v0 >> 7) >> 8
byte [record + 0x52] = v0 & 0x7F               ; the value's low seven bits
byte [record + 0x53] = pair(record + 0x20, stream 2)
v3 = triple(record + 0x30, stream 3)
byte [record + 0x54] = v3 >> 8                 ; stream 3's tag
byte [record + 0x55] = v3                      ; stream 3's value
```

A triple gives `(tag << 8) | value`, so shifting right by seven puts the
**tag** and the **value's bit 7** -- the retrigger flag of section 10 -- into
one sixteen-bit field, and leaves the value's low seven bits, the
instrument, in a byte of its own. The volume column arrives as one byte and
the third track as its tag and value, unpacked.

> At a pattern's first row every one of those six bytes is predictable from
> the cartridge. Over 26 pattern starts in 9,000 race frames, across two
> modules of eight channels and two: **106 of 106 channels have all six
> bytes exactly**, which is 636 bytes read out of the ROM and found in RAM.

### Limits of this section

- The bytes are predicted at a pattern's **first** row, where every stream
  is primed from its own start. Nothing here follows a reader through a
  mid-pattern re-read, though the code for it is quoted above and section
  70 watched the counters descend.
- ~~What the applier does with those six bytes is section 70's other callee
  and is still only timed.~~ **Read in section 73**: it is the note start,
  and the field is masked to nine bits there, so the upper byte never
  reaches the channel record at all -- `0x1FF`, tag `0xFF` with the value's
  bit 7, is the applier's own test for a rest.
- Row 0 takes the lookup path and other rows do not, so the decoder's 310
  cycles a call of section 70 is a mean over both; the two were not timed
  apart.
- `[player + 0x50]` was read in one race, where it equals the module's own
  data base. Whether it is ever anything else -- a decompressed copy, say --
  is not shown.
- One race, one menu, two modules, one emulator.

## 73. The applier is the note start

`0x08137CE0` is the last unread routine of the row step, and it turns out to
be the thing sections 12, 14 and 15 were each measuring a corner of: the
note start. It takes the decoder's six bytes and the 152-byte channel
record, and every field it writes was already known -- from sweeps. Now it
is read.

### The nine-bit field, and what a rest is

```
0x08137CEC   r4 = byte [six + 2]              ; the value's low seven bits
0x08137CF6   ip = (byte [six + 1] << 8) | byte [six + 0]
0x08137D00   ip &= 0x1FF                      ; nine bits
0x08137D0E   [channel + 0x8C] = byte [six + 3]   ; the volume column, verbatim
0x08137D5E   if ip == 0x1FF: return           ; a rest
```

The field is nine bits because the decoder shifted `(tag << 8) | value` down
by seven: eight bits of tag with the value's bit 7 beneath them. So
`0x1FF` is tag `0xFF` with bit 7 of the value set -- **exactly section 7's
rest**, `tag 0xFF value 0x80`, falling out of the applier's own comparison.
And a rest still writes the volume column, which is why section 12 found
`+0x8C` carrying stream 2's value verbatim.

### The instrument tables, in the engine

```
0x08137D6C   index = r4 - 1                   ; zero-based
0x08137D6E   halfword [channel + 0x40] = index
0x08137D98   record = [engine + 0x179C] + 12 * index
0x08137DA6   [channel + 0x00] = [engine + 0x17A0 + 4 * index]
```

| | live | what it is |
|---|---|---|
| `[engine + 0x179C]` | **`0x080431FC`** | section 15's twelve-byte instrument records, exactly where that section put them |
| `[engine + 0x17A0 + 4i]` | `0x08043DFC`, `0x080447D2`, ... | an array of **sample pointers**, one an instrument |

Section 12 found `+0x00` by sweeping the instrument and seeing slot *n* for
instrument *n*, 15 of 15. Here is the array it was reading.

### Every field of the instrument record, spent

```
0x08137DB0   if halfword [record + 0x00]: [channel + 0x0C] = that << 12
0x08137DBA   [channel + 0x10] = halfword [record + 0x06]
0x08137DBE   if halfword [record + 0x08]: [channel + 0x14] = that << 12
0x08137D40   [channel + 0x18] = halfword [record + 0x04]
0x08137DCC   halfword [channel + 0x44] = halfword [record + 0x02]
0x08137DD4   halfword [channel + 0x3C] = halfword [record + 0x0A]
0x08137DDE   halfword [channel + 0x46] = ip
0x08137DE2   [channel + 0x04] = 0
```

| the instrument record (section 15) | the channel record | which section measured it |
|---|---|---|
| `+0x00` the length | `+0x0C` = length `<< 12` | **14**, as `length x 4096`, exact on two channels |
| `+0x02` the fine offset | `+0x44` | 24, as the sixteenth of a rung |
| `+0x04` the start volume | `+0x18`, the gain | **12**, by sweeping stream 2 |
| `+0x06` the loop start | `+0x10` | 31, in bytes |
| `+0x08` the loop length | `+0x14` = length `<< 12` | 31, as the end |
| `+0x0A` the semitones | `+0x3C` | 24, eight rungs to the unit |
| -- | `+0x04` = 0 | **10**, the retrigger, seen as the position dropping to zero |

Nothing is left over in either record, and the position reset that section
10 watched to decide what bit 7 does is one store here.

### Predicted, then measured

At a pattern's first row the six bytes are the cartridge's own (section 72),
so every one of those fields is predictable. Over 26 pattern starts in 9,000
race frames, two modules, 87 notes and 19 rests:

| the field | right | wrong |
|---|---|---|
| `+0x00` the sample pointer | **87** | 0 |
| `+0x0C` the limit | **87** | 0 |
| `+0x10` the loop start | **87** | 0 |
| `+0x14` the loop end | **87** | 0 |
| `+0x18` the gain | **87** | 0 |
| `+0x3C` the semitones | **87** | 0 |
| `+0x40` the instrument | **87** | 0 |
| `+0x44` the fine | **87** | 0 |
| `+0x04` the position | **87** | 0 |
| `+0x8C` the volume column | **106** | 0 |
| | **889** | **0** |

### Three fields that something else touches first

Those three had to be handled on their own terms, and each one turned into a
confirmation of an earlier section:

- **the gain**. On ten of the 87 notes it is not the instrument's start
  volume, and on all ten the volume column is non-zero and the gain is
  `column - 1` -- **section 12's law**, winning over the note's own volume
  because the column is applied after. Predicted that way, 87 of 87.
- **the position**. The mixer advances it later in the same frame, so a
  reset cannot be seen as a zero; what it can be seen as is a position
  inside one frame's worth of steps, which only a note started this frame
  has. 87 of 87, against a rest's channel sitting at 23 million.
- **the pitch at `+0x46`**. The applier writes the nine-bit field, and by
  the frame's end the per-tick routine has replaced it with a composed
  pitch in rungs -- tag `0x18` with the retrigger bit, `0x031`, comes back
  as `0x0E08`. So it is reported rather than predicted, and what composes it
  is sections 23 and 42's business.

### Limits of this section

- ~~`+0x46` is the one field the applier writes that this section does not
  predict, because the tick overwrites it inside the same frame. Reading it
  at the moment of the write would need a stub that snapshots the record,
  which was not built.~~ **Predicted in section 74**: it is not the tick
  that rewrites it but the applier's own second half, which in mode A calls
  `0x08135CC8` and composes
  `0x1DC0 - 64 * (field + semitones - 2) - (fine >> 1)` -- 87 of 87.
- ~~The applier has a second half past the note start -- from
  `0x08137E02`, a path gated on `[player + 4]` that reads `+0x5E` and
  `+0x2C` -- and it is not read here. The portamento and vibrato of sections
  23 and 24 live somewhere in it.~~ **Read in section 74**: the gate is
  section 33's mode selector, the arithmetic behind it is mode B's and is
  section 46's formula, and mode A instead composes the pitch.
- The field at `0x08137D1A`'s special case, taken when stream 3's tag's low
  nibble is 3, writes the nine-bit field to `halfword [channel + 0x64]`;
  **section 74 reads that tag as a portamento**, `+0x5E` being its
  accumulator and `+0x64` its target, from where both are used rather than
  from running them. Of the other clears a note makes,
  `[channel + 0x48] = -1` is the effect tag (section 76), `+0x80` the
  portamento's accumulator (section 75), and `+0x84` and `+0x54` the
  vibrato's output in each mode (section 78). ~~`+0x7C` and `+0x88` are
  still unexplained.~~ **Both closed in section 82**: `+0x88` is the pitch
  slide's remembered parameter (section 80) and `+0x7C` is section 47's
  compressed flag, which a note clears because the channel records are
  shared with the sound effects.
- 87 notes of two modules at pattern starts only. A note that begins
  mid-pattern takes the same path, but the prediction was not made there,
  because the cartridge's bytes for a mid-pattern row need the run-length
  walk of section 72 followed forward.

## 74. The applier's second half: the mode gate, and the pitch

Section 73 left the applier's second half unread, "gated on `[player + 4]`",
and guessed the portamento lived in it. The gate turns out to be something
the spec already knew, the arithmetic behind it turns out to be section 46's
own formula, and the branch this cartridge actually takes turns out to be
the one field section 73 could not predict.

### The gate is the mode selector

```
0x08137E02   r0 = [0x030065DC]        ; the player
0x08137E06   r0 = [r0 + 4]
0x08137E08   cmp r0, #0
0x08137E0A   beq 0x08137E80           ; mode A
```

Four instructions that section 33 had already quoted, from `0x0813786C`:
"`cmp r0, #0` ... mode A, and this is the branch taken". `[player + 4]`
reads **0** on the running machine, so this cartridge takes the `0x08137E80`
branch -- and everything between the gate and it belongs to **mode B**,
which no module here selects.

### Mode B's arithmetic is section 46's formula

Read rather than run, it has a fast path and a slow one:

```
             ; neither the fine nor [channel + 0x5E] is set:
0x08137E6C   r1 = [engine + 0x28]
0x08137E74   [channel + 0x08] = [r1 + field * 4]        ; the step, from a table
             ; otherwise:
0x08137E28   r1 = [engine + 0x2C]
0x08137E2C   r0 = halfword [r1 + (field + fine) * 2]    ; a period
0x08137E34   r1 = ([channel + 0x5E] + r0) * 2
0x08137E3E   r0 = 0x006C3E1D                            ; the Amiga clock
0x08137E40   [channel + 0x08] = r0 / r1
0x08137E46   r0 <<= 12
0x08137E4C   [channel + 0x08] = r0 / [engine + 0x48]    ; over the mixer rate
```

> That is `((0x006C3E1D / (2 * period)) << 12) / rate` -- **section 46's
> formula, to the parenthesis**, which that section derived by fitting it to
> 4,392 of 4,392 ladder entries without having read this code.

And the two tables are the ones those sections named, read live:

| | live | what it is |
|---|---|---|
| `[engine + 0x28]` | **`0x0813C6C0`** | ladder **4** of the nine at `0x081389C0`, stride `0x0F40`: `(0x0813C6C0 - 0x081389C0) / 0x0F40` = **4.0** exactly, the race's own rate |
| `[engine + 0x2C]` | **`0x08138220`** | the 488-halfword period table, the exact address section 46 used |

So the identity section 46 proved numerically -- a ladder entry is the clock
over twice the period at the same index, scaled -- is the relation between
the two tables this one routine chooses between. The fast path reads the
answer; the slow path recomputes it.

### Mode A composes the pitch instead

```
0x08137E80   r0 = the channel ; bl 0x08135CC8
0x08137E88   [channel + 0x94] = 0
```

And `0x08135CC8` is the pitch composer:

```
0x08135CCE   r0 = ldrsh [channel + 0x3C]        ; the instrument's semitones
0x08135CD6   r3 = halfword [channel + 0x46]     ; the nine-bit field
0x08135CD8   r0 = (r0 - 1) + r3
0x08135CDE   r1 = ((r0 - 1) & 0xFFFF) << 6      ; times 64
0x08135CE6   r0 = 0x1DC0 - r1
0x08135CF0   r1 = (signed) halfword [channel + 0x44] >> 1    ; the fine
0x08135CF8   halfword [channel + 0x46] = r0 - r1
```

> `pitch = 0x1DC0 - 64 * (field + semitones - 2) - (fine >> 1)`, and over
> the same 26 pattern starts as section 73, **87 of 87 notes** hold exactly
> that. Which closes section 73's one unpredicted field: `+0x46` is the
> nine-bit field when the applier writes it and the composed pitch a few
> instructions later, in the same call.

The example section 73 reported now reads out: field `0x031`, the
instrument's semitones 15 and fine 112 give
`0x1DC0 - 64 * (49 + 15 - 2) - 56` = **3,592** = `0x0E08`, the step 4,075
beside it.

### And `+0x5E` is the slide

```
0x08137E8E   if stream 3's tag == 3: keep it
0x08137E9A   else: halfword [channel + 0x5E] = 0
```

Every note clears `+0x5E` **unless** the third track's tag is 3, which is
also the tag whose special case at `0x08137D1A` stores the nine-bit field
into `halfword [channel + 0x64]`. A field added to the period in mode B's
divide, preserved across a note only by one tag, beside a field holding that
note's pitch: that is a portamento's accumulator and its target, and section
73 flagged both as unexplained.

> **Bounded negative.** Over 6,000 race frames the third track's tag was
> **0 on all 19,458 channel samples**, `+0x5E` never left zero and `+0x64`
> never left zero, so neither branch ran. Section 13 records this module
> using tags 1, 2, 3, 4 and 10 somewhere in that track, so they are
> reachable -- just not in the patterns these walks play, whose third track
> is one 64-row run of tag 0. **Section 75 plays one**: the tag is a
> portamento and its value is the rate, `+0x64` does take the field, and
> the accumulator that moves is `+0x80` -- `+0x5E` being the other mode's.

### Limits of this section

- Mode B's arithmetic is read and never executed here, so the formula is
  confirmed against section 46's fit of the tables rather than against the
  running machine. What would settle it is forcing `[player + 4]` non-zero,
  which sections 33 and 34 showed changes the pitch wholesale and is not a
  change this section needs.
- ~~The slide is a reading from where a field is used and what preserves
  it, not from running it. The next experiment is a pattern whose third
  track carries tag 3 -- the cartridge has them -- played with `+0x5E`
  watched.~~ **Done in section 75**, and the reading was right in kind and
  wrong in mode: the portamento routine is gated on `[player + 4]` as well,
  so mode A slides in `+0x80` with its rate in `+0x60`, which is why
  watching `+0x5E` showed nothing.
- `0x08135CC8`'s own callers beyond the applier were not enumerated, and
  section 23's `0x081378AC`, which recomputes the step for the vibrato, is
  a different routine doing a related job.
- `[channel + 0x94]`, cleared beside the call, **is the slide routine's
  own field** (section 75), as is `+0x80`, cleared on a note unless the
  third track's tag is 3. And `[channel + 0x48] = -1` is **the effect tag**
  (section 76), the dispatcher's own index, set to a value its bound
  rejects. The rest of section 73's clears are still unexplained.
- 87 notes, 26 pattern starts, two modules, one emulator.

## 75. The tag played: the portamento runs, in the other mode's fields

Section 74 read `+0x5E` as a portamento's accumulator and `+0x64` as its
target and could run neither, because no pattern any walk reaches carries a
third-track tag of 3. This section plays one. The tag is a portamento, its
value is the rate, and the accumulator it moves is **not** the field section
74 named -- that one belongs to the other mode.

### Where the tag is, in the whole cartridge

Walking every stored pattern of all nine modules and reading the third
track's triples:

| module | third-track tags it uses |
|---|---|
| 0, 2, 3, 4, 5, 6 | **0** only |
| 1 | 0, 10 |
| 8 | 0, 13 |
| **7** | **0, 1, 2, 3, 4, 10** |

which is section 13's own table, recovered by a different walk. Tag 3
appears **five times in the cartridge**, all in module 7's **pattern 5**:

| | row | rows | value |
|---|---|---|---|
| channel 5 | 7 | 1 | `0x30` |
| channel 5 | 8 | 1 | `0x00` |
| channel 7 | 4 | 1 | `0x30` |
| channel 7 | 5 | 1 | `0x00` |
| channel 7 | 62 | 1 | `0x30` |

Pattern 5 is orders **8 and 10** of module 7's list
`[0, 0, 1, 2, 1, 2, 3, 4, 5, 6, 5, 6]`, and section 71 showed the module
changes after about 725 frames -- long before order 8.

### The intervention, and its control

One byte: the order list's first entry, 0 to 5, so the race's music starts
on the pattern that carries the tag. Same module, same engine, same walk.
The control is the same walk with the byte left alone.

| over 420 race frames, channel 5 | patched | the control |
|---|---|---|
| the third track's tags seen | **0:379, 2:8, 3:6, 4:16, 10:11** | 0:420 |
| `+0x60`, mode A's rate | **48** | 0 |
| `+0x80`, mode A's accumulator | **6 distinct values** | 1 (zero) |
| `+0x46`, the pitch | 6 | 1 |
| `+0x08`, the step | 19 | 1 |
| `+0x5E`, mode B's accumulator | 1 (zero) | 1 (zero) |

Channel 7 gives the same with eight distinct accumulator values. **In the
control every one of those fields holds a single value**, so nothing here is
the walk drifting: the patch opens that whole track, tags 2, 4 and 10
included.

> **The portamento runs.** `+0x60` reads **48**, which is the tag's own
> value `0x30`, so the third track's value is the slide's **rate**. And
> `+0x80` moves: it reads **-64** on the row the tag lands and zero
> elsewhere, which is the slide stepping and then being clamped -- the
> tag-3 run is one row long and the next row's value is zero.

### Why `+0x5E` never moved: the slide is gated on the mode too

```
0x0813774C   if the argument is zero: return
0x08137756   r7 = [player + 4]                 ; the mode, again
0x0813775A   if mode == 0: go to 0x081377E8    ; mode A
             ; mode B:
0x0813775E   r4 = channel + 0x5E               ; the accumulator
0x08137762   r5 = channel + 0x62               ; the rate
0x0813776C   halfword [r4] = [r5] + [r4]       ; accumulator += rate
0x08137780   r0 = halfword [channel + 0x46]    ; the pitch
0x08137782   r3 = [engine + 0x28]              ; the step ladder
0x0813778C   r1 = [r3 + pitch * 4] + [channel + 0x5E]
0x08137796   r0 = [r3 + [channel + 0x64] * 4]  ; the target's step
0x0813779E   if r1 < r0: return                ; not there yet
             ; mode A, at 0x081377E8:
0x081377EC   r0 = halfword [channel + 0x46]
0x081377F2   r3 = [channel + 0x80]             ; a 32-bit accumulator
0x081377F4   r0 = pitch + r3
0x08137806   r0 = ldrsh [channel + 0x60]       ; the rate
0x08137812   if rate * 4 <= |difference|: keep sliding
0x0813781E   r0 = [channel + 0x94] - pitch     ; the snap
0x08137824   [channel + 0x80] = r0
0x08137828   [channel + 0x94] = 0
```

The same gate as the applier's second half, and the same split: **mode B
slides in `+0x5E` with the rate in `+0x62` and the target in `+0x64`; mode
A slides in `+0x80` with the rate in `+0x60` and `+0x94` beside it.** So
section 74's reading was right in kind and wrong in mode -- `+0x5E` is the
*other* mode's accumulator, which is exactly why playing the tag did not
move it.

> And `+0x64` is written whatever the mode: the applier's tag-3 case stores
> the nine-bit field there, and in play it reads **60** on channel 5 --
> which is a tag-30 note's field, `30 << 1` with bit 7 clear -- and 53 or 60
> on channel 7. Mode B would use it as the slide's target; mode A does not
> read it at all.

### Two of section 73's unexplained clears, named

- `[channel + 0x80]` is cleared on a note **unless the third track's tag is
  3** -- the clear at `0x08137DF0` sits behind exactly that test. Mode A's
  accumulator, preserved across a note by the portamento and reset by
  everything else: the same rule `+0x5E` has in mode B.
- `[channel + 0x94]`, cleared beside the pitch call at `0x08137E88`, is the
  slide routine's own field, the one it reads when it snaps.

### Limits of this section

- The slide was watched at the row granularity of a host sample once a
  frame, and the accumulator's -64 is one sample of it. How it ramps between
  rows, and what `0x08137812`'s `rate * 4` comparison does over a longer
  run, were not followed: this is a demonstration that the portamento runs
  and reads its rate from the tag, not a decode of its curve.
- `+0x94` held zero throughout both runs, so the snap path was never taken;
  `+0x5E` and `+0x62` likewise stayed zero, being mode B's.
- The patch moves one byte of the order list, which changes what the race
  plays. Everything compared is between that run and the untouched one over
  the same 420 frames, and nothing here says the game ever reaches order 8
  on its own -- section 71 says it does not, in the walks available.
- ~~Tags 1, 2, 4 and 10 of the third track now play as well and are not
  read.~~ **Section 76 reads the dispatcher they all go through**: the
  third track is a MOD effect column, 1 and 2 the pitch slides, 4 the
  vibrato, `0x0A` the volume slide, and tag 13 nothing at all. Tag 10 is
  measured there; 1, 2 and 4 are reachable and still unmeasured.

## 76. Tag 10 is a volume slide, and the third track is MOD's effect column

Section 75 left four third-track tags playing and unread. This section reads
the dispatcher that handles all of them, measures the commonest one, and
names three more fields earlier sections had listed as unexplained.

### The dispatcher, and what each tag gets

```
0x08137A14   r0 = [channel + 0x48]        ; the effect tag
0x08137A22   cmp r0, #0xA
0x08137A24   bls 0x08137A28               ; above ten: nothing
0x08137A28   r0 = [0x08137A38 + r0 * 4]
0x08137A30   mov pc, r0
```

An eleven-entry jump table at **`0x08137A38`**:

| tag | handler | what it is |
|---|---|---|
| 0 | `0x08137A64` | ~~no effect~~ **the arpeggio** (section 77) |
| **1** | `0x08137B10` | the pitch up, in `+0x5E` by `+0x62` |
| **2** | `0x08137B44` | the pitch down, the same two fields |
| **3** | `0x08137B78` -> `0x0813773C` | the tone portamento of section 75 |
| **4** | `0x08137B80` -> `0x08137868` | the vibrato, which sections 23 and 24 measured |
| 5 | `0x08137B88` | its own handler |
| 6 | `0x08137B96` | its own handler |
| 7, 8, 9 | `0x08137BB6` | **the same address the bound falls to**: nothing |
| **10** | `0x08137BA4` -> `0x081376F4` | the volume slide |

> So the third track is a **MOD effect column**, number for number: 1 and 2
> the pitch slides, 3 the tone portamento, 4 the vibrato, `0x0A` the volume
> slide. Section 13 had read the column as "not decoded" with a census of
> tags 1, 2, 3, 4, 10 and 13; this is what those numbers are.
>
> And **tag 13 does nothing**. ~~Module 8's three triples carry it~~
> **recounted in section 80**: module 8 stores **four** and its order list
> reaches **three** -- 13 is above the bound of ten, and the branch goes to
> the same address as tags 7, 8 and 9 -- the handler that does nothing. A
> tag the cartridge ships and the driver ignores.

### Tag 10's handler

```
0x081376FA   r2 = halfword [channel + 0x4C]        ; the amount up
0x081376FE   r3 = halfword [channel + 0x4E]        ; the amount down
0x08137706   r0 = ldrsh [player + 0x38]            ; the tick inside the row
0x0813770A   if r0 == 0: return                    ; not on the row's own tick
0x0813770C   if r2: [channel + 0x18] += r2
0x0813771C   else:  [channel + 0x18] -= r3
0x08137722   if [channel + 0x18] < 0:    = 0
0x0813772E   if [channel + 0x18] > 0x40: = 0x40
```

The gain, slid and **clamped to 0..64** -- which is the range section 12
measured for it by sweeping, now read off the clamp.

### Played, and measured

Module 1 carries **33** of the cartridge's 37 tag-10 triples, value 1, in
its patterns 2 and 3, both named by its own order list. Two one-byte
changes bring it up: the music request's literal at `0x0810C204`, 3 to 1, so
a menu asks for module 1; and that module's first order entry, so it starts
on the pattern that carries the tag. The control is the same walk with
neither byte touched.

| 600 frames | patched | the control |
|---|---|---|
| the module playing | **1** | 3 |
| the third track's tags, channel 1 | **0:459, 10:141** | 0:600 |
| `+0x4E`, the amount down | **0 and 1** | 0 |
| `+0x4C`, the amount up | 0 | 0 |
| the gain's distinct values, channels 0 and 1 | **29 and 37** | 1 and 1 |
| `[player + 0x38]`, as a halfword | 0..6 | 0..6 |

and the slide itself, tick by tick on channel 1:

| row | tag/value | `[+0x48]` | the tick | the gain |
|---|---|---|---|---|
| 17 | 10 / `0x01` | 10 | 0 | 64 |
| 17 | 10 / `0x01` | 10 | 2 | **63** |
| 17 | 10 / `0x01` | 10 | 3 | **62** |
| 17 | 10 / `0x01` | 10 | 4 | **61** |
| 17 | 10 / `0x01` | 10 | 5 | **60** |
| 18 | 0 | 0 | 0 | 59 |
| 19 | 10 / `0x01` | 10 | 0 | 64 (the note restarts it) |
| 19 | 10 / `0x01` | 10 | 2..6 | 63, 62, 61, 60, **59** |

> **One unit a tick, and the unit is the tag's value.** The gain holds still
> on tick 0 -- the handler's own `if r0 == 0: return` -- and falls by one on
> every tick after it. In the control the gain holds **a single value**
> across 600 frames, so none of this is the walk.

Every tag-10 value in the cartridge -- 1, 5 and 15, which is section 13's
own census -- has a zero high nibble, so this driver's volume slide only
ever goes **down** in the shipped music.

### Three more fields, named

- **`[channel + 0x48]` is the effect tag**: the dispatcher's index. Section
  73 saw the note start write `-1` there and could not explain it -- that is
  "no effect on this channel", a value the bound rejects.
- **`[player + 0x38]` and `[player + 0x3A]` are the tick inside the row**,
  cleared by the row routine at the top of every row (section 70's other two
  unexplained clears) and read by the effects as the gate that keeps them
  off the row's own tick. The halfword runs **0 to 6**, and module 1's
  speed is **6**, from its header.
- `+0x4C` and `+0x4E` are the slide's two amounts, one a direction.

### Limits of this section

- What sets `[channel + 0x48]` from the third track's tag, and `+0x4C` and
  `+0x4E` from its value, was not read: the tag's low nibble appears in the
  applier's test and the dispatcher's index, and the handler reads the two
  amounts, but the path between the decoded byte and those fields is still
  only inferred from their values matching.
- ~~Tags 5 and 6 have handlers and no triple in the cartridge carries them,
  so nothing here says what they do.~~ **Section 77 reads and retags them**:
  each is two calls, MOD's `5xy` and `6xy`, and their volume-slide half runs
  exactly as tag 10 does. Tags 1 and 2 are reachable and still unmeasured;
  tag 4 is measured there, moving section 23's `+0x84`.
- The volume slide was watched once a frame, so a tick that falls between
  two frames is missed -- tick 1 is absent from the table above for that
  reason, not because the handler skipped it.
- Two one-byte changes, one walk, 600 frames, one emulator. The control
  shares the walk but not the module, since the point of the patch is to
  change which module plays.

## 77. Tags 5 and 6: two calls each, and what the engine supports

Section 76 left two handlers with no content in the cartridge. They are two
calls each, and they are MOD's own combinations:

```
0x08137B88   bl 0x0813773C   ; the tone portamento
0x08137B8E   bl 0x081376F4   ; then the volume slide        -- tag 5
0x08137B96   bl 0x08137868   ; the vibrato
0x08137B9C   bl 0x081376F4   ; then the volume slide        -- tag 6
```

which is MOD's `5xy` and `6xy` to the instruction. **And tag 0 is not a
no-op either**, which section 76 took it for from the table alone:

```
0x08137A6C   r2 = ldrsh [player + 0x3A]      ; the row's tick, again
0x08137A7A   if r2 == 0: nothing
0x08137A80   r1 = halfword [channel + 0x50]
0x08137A82   r0 = halfword [channel + 0x52]
0x08137A84   cmn r1, r0                      ; both zero?
0x08137A86   if so: nothing
0x08137A8A   if r2 == 4: halfword [player + 0x3A] = 1    ; a three-tick cycle
```

Two offsets, a tick gate and a wrap at four: **the arpeggio**, MOD's `0xy`,
which does nothing when `xy` is zero -- and the cartridge's third tracks
carry tag 0 with value 0 on every one of their runs. So the whole table
reads:

| the engine | 0 none, 1 and 2 the pitch slides, 3 the tone portamento, 4 the vibrato, **5 and 6 those two each with a volume slide**, 7 to 9 nothing, 10 the volume slide, above 10 nothing |
|---|---|
| **MOD** | 0 arpeggio, 1 and 2 the pitch slides, 3 tone portamento, 4 vibrato, 5 and 6 those with a volume slide, 7 tremolo, 8 pan, 9 sample offset, A volume slide, B to F jumps, volume, break, extended, speed |

> ~~**This driver implements MOD effects 0 to 6 and `0x0A`, and nothing
> else.** Everything MOD numbers above `0x0A` falls past the bound, and 7,
> 8 and 9 share the do-nothing address inside it. Which is why module 8's
> three triples of tag 13 -- MOD's **pattern break** -- do nothing: the
> authoring tool emitted an effect the runtime does not have.~~
> **Corrected in section 89.** This paragraph reasons from the *per-tick*
> table alone. The engine has a second, **sixteen**-entry table at
> `0x08137F0C` for the row start, where tags 11 to 15 point at five
> distinct routines -- tag 13's is MOD's pattern break, field for field.
> The driver implements **thirteen** effects at the row start and eight per
> tick; 7, 8 and 9 are the only three absent from both. Section 40 had
> already measured the engine taking module 8's break.

### Giving them content

Module 1's pattern 2 carries 17 third-track triples of tag 10, and that
pattern plays under section 76's two patched bytes. Rewriting that one tag
byte, seventeen times, is the whole intervention; everything else is the
same walk.

| channel 1, 600 frames | the tags seen | `+0x84` | the step | the gain |
|---|---|---|---|---|
| **10**, untouched | 0:459, 10:141 | 1 | 2 | **37** |
| **retagged 5** | 0:459, 5:141 | 1 | 2 | **37** |
| **retagged 6** | 0:459, 6:141 | 1 | 2 | **37** |
| **retagged 4**, the vibrato alone | 0:459, 4:141 | **2** | **4** | 2 |
| 4 on the first triple, 6 on the rest | 0:459, 6:141 | 1 | 2 | 37 |

Two things in that table, one positive and one negative.

> **The volume-slide half runs.** Retagged 5 and retagged 6 move the gain
> through exactly the same 37 distinct values as tag 10 does, and the
> control of section 76 -- the same walk with the module untouched -- holds
> it at one. So the second call of each handler is doing what section 76
> measured.
>
> **The other half shows nothing**, and the measurement is not blind: tag 4
> on its own moves `+0x84` to two values and the step to four while leaving
> the gain at two, which is section 23's vibrato writing section 23's field.
> The observable exists; under tags 5 and 6 it does not move. Setting a
> vibrato with one tag-4 triple and continuing it with 6 did not move it
> either.

The reading is MOD's: `5xy` and `6xy` **continue** a portamento or a vibrato
rather than starting one, taking `xy` for the volume slide, so the half that
needs a target or a depth does nothing when nothing has set one. Every
retagged triple here carries value 1, which is the volume slide's parameter
and not the vibrato's.

### Limits of this section

- That reading is not proved. What would prove it is a tag-4 triple with a
  real depth in its value, running for several rows, then tag 6 -- and the
  single-triple attempt above is too short to say whether it failed for
  want of depth, for want of rows, or because this driver's `6` does not
  continue at all.
- Tags 5 and 6 are **absent from the whole cartridge**, so everything here
  is a retag: it says what the engine does with those tags, not what this
  game sounds like.
- ~~Tag 4's own parameters were not decoded.~~ **Section 78 decodes
  them**: the value's high nibble is the rate and its low one the depth,
  MOD's `4xy`, so `0x82` is rate 8 depth 2 and the retag's value 1 was a
  depth of 1 with no rate -- a vibrato the triples were never authored
  for, as this limit said.
- The cross-reading against MOD is a mapping of behaviours, not a claim
  about this engine's ancestry beyond what the banner already says it is.
- 600 frames, one walk, one module, one emulator; the gain's "37 values" is
  the same count in three runs, which is the point, and not a fit.

## 78. The vibrato, with its parameters and its law

Section 23 read part of this routine years of work ago -- "`(phase >> 2) &
0x1F`, `>> 5`, a sign flip at phase 32, writes `+0x84`" -- and left the
parameters out. They are two nibbles of the tag's value, and the law they
drive holds on every sample of it.

### The parameters are MOD's `4xy`

```
0x0813803E   r2 = value >> 4                      ; the rate
0x08138040   r1 = value & 0x0F                    ; the depth
0x08138046   [channel + 0x48] = the tag
0x08138048   if rate:  halfword [channel + 0x58] = rate
0x08138052   if depth: halfword [channel + 0x56] = depth
0x0813805C   if neither: done                     ; 400 continues
0x08138066   else: halfword [channel + 0x5A] = 0  ; the phase restarts
```

The **high** nibble is the rate and the **low** one the depth, each written
only when non-zero, so `4x0` keeps the depth and `40y` keeps the rate, and
the phase restarts whenever either arrives. That is MOD's `4xy`, nibble for
nibble. The cartridge's two triples carry `0x82` -- **rate 8, depth 2** --
and `0x00`, which continues.

### Mode A's law, and mode B's variant

```
             ; mode A, at 0x081378AC, which is this cartridge's:
0x081378B6   index = (phase >> 2) & 0x1F
0x081378C0   wave  = byte [0x08756E8C + index]
0x081378C8   out   = (depth * wave) >> 5
0x081378CC   [channel + 0x84] = out, or -out when phase > 0x1F
0x081378EC   phase = (phase + ((rate + 4) >> 1)) & 0x3F
0x081378FC   bl 0x08135D28                        ; recompute the step
             ; mode B, at 0x08137876:
0x08137886   wave  = byte [0x08756E8C + phase]    ; the raw phase, 64 wide
0x0813788A   [channel + 0x54] = (depth * wave) >> 7
0x0813789A   phase = (phase + rate) & 0x3F
```

The table is the one section 23 found at ROM **`0x756E8C`**: 0, 24, 49, 74,
97, 120, 141, 161, 180 ... 255 at index 16 ... 24 -- a **half sine in 32
bytes**, which mode A folds with its own sign flip and mode B reads across
64 entries. Mode A's output lands in `+0x84`, mode B's in `+0x54`, which is
one of the fields section 73 saw a note clear without explanation.

### Measured on the running channel

Module 7's pattern 5 carries both tag-4 triples, on channels 5 and 7, and
section 75's one-byte order patch plays it. Reading the depth, the rate, the
phase and `+0x84` every frame:

| | channel 5 | channel 7 |
|---|---|---|
| the third track's tags | 0:379, 2:8, 3:6, **4:16**, 10:11 | 0:381, 1:4, 2:8, 3:4, **4:15**, 10:8 |
| the depth, the rate | **2, 8** | **2, 8** |
| `+0x84` | 10 values, **-15 to 10** | 10 values, -15 to 10 |

The routine writes `+0x84` and **then** advances the phase, so the phase a
sample carries is one step ahead of the output beside it. Walking it back
turns the law into a check, and the walk-back is itself the measurement:

| the phase walked back by | channel 5 | channel 7 |
|---|---|---|
| 0 | 1 of 337 | 2 of 348 |
| 4 | 10 | 9 |
| **5** | **337 of 337** | **348 of 348** |
| **6** = `(rate + 4) >> 1` | **337 of 337** | **348 of 348** |
| 7 | 331 | 343 |
| 8 | 331 | 343 |

> `+0x84 = ±((depth x wave[(phase >> 2) & 0x1F]) >> 5)`, **685 of 685
> samples** across two channels. And the advance is bracketed to **5 or 6**:
> the index discards the phase's low two bits, so those two cannot be told
> apart from the output, while 4, 7 and 8 all fail. The code says
> `(rate + 4) >> 1`, which at rate 8 is 6.

So the whole effect is predictable from the cartridge: two nibbles of a
triple's value, a 32-byte table at a known address, and a phase that
advances by half the rate plus two.

### Limits of this section

- One depth and one rate -- 2 and 8 -- because those are the only ones the
  cartridge's two tag-4 triples carry. Section 77's retag used value 1,
  which is a depth of 1 and no rate, and was not re-measured here.
- ~~`0x08135D28`, which the routine calls to turn `+0x84` into a step, is
  not read. The step moved through 18 and 20 values while the vibrato ran,
  which says the call does something and nothing more.~~ **Read in section
  79**: it is the step's one law, and the vibrato's `+0x84` is one of its
  three inputs.
- Mode B's variant is read and never runs in this cartridge, like the rest
  of mode B.
- The host samples once a frame and the vibrato runs once a tick, so some
  ticks are missed. That costs nothing here: every check is a relation
  between a phase and an output read in the same sample.
- The sign flip is read at `phase > 0x1F` and measured only where the
  samples fall; `+0x84` reached -15 and 10, so both halves of the cycle are
  covered, but not every phase inside them.

## 79. The step-only entry: how an effect reaches the mixer

**Section 32 already read this arithmetic.** It read `0x08135CC8`, composed
the index, and reproduced the channel's step on 72 of 72 readings through
the mapper at `0x08135C84`, the one-octave table at `0x08756EAC` and the
divide by `[engine + 0x48]`. Nothing below replaces any of that; the law is
section 32's.

What section 78 left open is narrower and worth a section of its own: the
call the vibrato makes **after** writing `+0x84`, at `0x08135D28`. Section
78 could show the step moving while the vibrato ran and no more than that,
so the output it had just proved to the unit was not yet shown to reach the
mixer at all. It does, and the way it does says something about the engine's
shape.

```
0x08135D28:
    sum  = halfword [channel + 0x46]        ; the index section 32 composes
         + word     [channel + 0x80]        ; the slide
         + word     [channel + 0x84]        ; the vibrato
    r0   = 0x08135C84 (sum)                 ; section 32's mapper
    step = (r0 << 12) / [[0x030065D0] + 0x48]
    [channel + 0x08] = step
```

### Two entry points, one law

That is **the tail of `0x08135CC8` compiled a second time**, entered where
the index is taken as it stands instead of being composed. The two tails are
34 bytes each and **differ in exactly two bytes** -- `0x08135D0C` and
`0x08135D18`, the low halves of the `bl` to the mapper and the `bl` to the
BIOS divide, which must differ because the copies sit 54 bytes apart.
Instruction for instruction, there is nothing else between them.

The composer has **one** caller: mode A's branch at `0x08137E82`, inside
the note start. The step-only entry has **six**, and every one is a routine
this spec has already named:

| the caller | the routine |
|---|---|
| `0x081361C8` | the rate change, `0x0813615C` (section 69) |
| `0x08137856` | the tone portamento, `0x0813773C` (sections 75, 77) |
| `0x081378FC` | the vibrato, `0x08137868` (section 78) |
| `0x08137B3E`, `0x08137B72` | ~~the tick routine, `0x081379E0` (section 70)~~ **tags 1 and 2's own handlers** (section 80) |
| `0x08137FAC` | the note start, `0x08137CE0` (section 73) |

> So the engine has **one** place where a pitch becomes an increment, and
> every effect that moves a pitch ends by calling it. A note start composes
> and then recomputes; a slide, a vibrato and a tick only recompute. That is
> why `+0x80` and `+0x84` are accumulators rather than operands: nothing
> adds them anywhere else.

The first caller is also why the divisor is a field. When the mixing rate
changes, `0x0813615C` walks the channels and recomputes every step from the
same three inputs.

> The two callers inside `0x081379E0` were attributed to the tick routine
> here because the nearest preceding `push {.., lr}` is that routine's.
> **Section 80 reads them**: they are tags 1 and 2's handlers, jump-table
> targets inside the dispatcher rather than calls the tick makes itself. The
> count of six does not change, and the reading is cleaner for it: all six
> callers are the rate change, the note start, and the four effects that
> move a pitch.

### Measured, with the two excursions live

Every frame of a walk, for every channel, the three inputs, the divisor and
`+0x08` read together and scored against the law:

| the walk | what it covers | samples fitting |
|---|---|---|
| a race, untouched | module 7 at 21,024 Hz, both excursions idle | **1,800 of 1,800** |
| the same race under section 75's order patch | the slide and the vibrato live | **2,400 of 2,400** |
| the whole way in, boot to race | module 3 at **10,512**, module 7 at 21,024 | **4,823 of 4,823** |

> **9,023 of 9,023 samples**, against section 32's 72. The third walk is
> what settles the divisor: 66 samples at 10,512 Hz and 4,757 at 21,024,
> each scored against the field's own value in the same run, so the engine
> reads `[engine + 0x48]` and does not carry a race's rate around.

Six deliberately wrong laws, on the 4,200 samples of the two races:

| the law, changed | samples fitting |
|---|---|
| the law | **4,200 of 4,200** |
| the index term dropped | 0 |
| the mapper's bias one semitone down, 7,680 to 7,616 | 0 |
| the shift one short, `<< 11` | 0 |
| the menus' 10,512 as the divisor | 0 |
| the vibrato term dropped | 4,174 |
| the slide term dropped | 4,081 |

The last two are the point. They fail only where the term they drop is
non-zero, and the arithmetic is exact: of the **145** samples carrying a
non-zero slide or vibrato, the law fits 145, dropping the vibrato fits
**119**, dropping the slide fits **26**, and 119 + 26 = 145. The two
excursions never overlap in these walks, and each accounts for precisely
its own samples -- which is section 78's `+0x84` arriving at the mixer's
increment, measured rather than assumed.

One thing section 32 left as a rounding remark can also be stated as a
bound now. Across **all 768** entries, the table at `0x08756EAC` departs
from `16726 * 2 ** (i / 768)` by at most **1 unit, 0.006 %**, and it rises
everywhere. It is an equal-tempered octave to the integer, not merely
"1.9981 times the first".

### Limits of this section

- The law is section 32's. What is new here is the second entry point, its
  six callers, and the measurement with `+0x80` and `+0x84` non-zero.
- The walks reached **28 distinct sums**, all in octaves 4 and 5, touching
  **26 of the table's 768 entries**; an untouched race uses two. The
  ladder's 768 entries are checked against the ROM, but the engine was only
  seen to read 26 of them.
- Only two divisors, 10,512 and 21,024, of the five rungs section 67 showed
  reachable.
- A sum above 7,680 would make the mapper's dividend negative and hand it a
  negative remainder -- a read **before** the table -- and an octave above 7
  would shift by 32 or more and give zero. The sums observed are 3,592 to
  4,344, so both branches are latent and unexercised.
- The host samples once a frame while the step is recomputed up to once a
  tick from six places. Every check relates inputs and an output read in
  the same sample, so a missed tick costs nothing, but **which** of the six
  callers wrote a given step is not established.
- That `[engine + 0x48]` is the mixer's own rate rests on section 39's
  measurement, not on anything here; this section reads it as a number.

## 80. Tags 1 and 2: the pitch slide, and the cartridge plays them

Section 76 named tags 1 and 2 "the pitch slides" from their place in the
dispatch table and left it there. They are MOD's `1xx` and `2xx`, and this
is the rare unknown the cartridge **plays** rather than one a retag has to
provoke: seven triples, all in module 7, all in patterns its order list
names.

### Two routines, one sign apart

The handlers are `0x08137B10` for tag 1 and `0x08137B44` for tag 2, and
each is a 52-byte copy of the other with a different scratch register. Each
gates on the mode and calls its own worker:

```
r1 = [[0x030065DC]]                       ; the player
if [player + 0x04] != 0:                  ; mode B, never taken here
    halfword [channel + 0x5E] += halfword [channel + 0x62]
    return                                ; and no step is recomputed
r0 = ldrsh [player + 0x38]                ; the row's tick
bl 0x0813796C   (tag 1)  /  bl 0x08137908   (tag 2)
r0 = channel
bl 0x08135D28                             ; section 79's step-only entry
```

The two workers are **100 bytes each and differ in exactly two bytes**,
`+0x47` and `+0x5B`: `0x1B` and `0x1A` in tag 1's copy, `0x19` and `0x18`
in tag 2's -- `subs r0, r0, r5` and `subs r0, r0, r1` against `adds`. Two
routines, duplicated source, one sign apart. Nothing else about them
differs.

### The law

```
0x0813796C (r0 = the tick, r1 = the channel, r2 = a parameter or 0):
    if r2 != 0:  word [channel + 0x88] = r2      ; store a fresh parameter
    else:        r2 = word [channel + 0x88]      ; or reuse the stored one
    high = (r2 >> 4) & 0xFF
    if high == 0x0F:  if tick != 0: return
                      [channel + 0x80] -= (r2 & 0x0F) << 2
    elif high == 0x0E: if tick != 0: return
                      [channel + 0x80] -= (r2 & 0x0F)
    else:             if tick == 0: return
                      [channel + 0x80] -= (r2 & 0xFFFF) << 2
```

with `+=` in tag 2's copy. Six things follow, and each is read rather than
assumed:

- **One field moves**: `+0x80`, the 32-bit signed mode-A accumulator
  section 74 found and section 79 showed reaching the mixer. The only other
  write anywhere in the worker is the parameter itself.
- **The parameter lives at `+0x88`**, read and written as a **word**. The
  per-tick handler always passes 0, so it always reuses; the value is put
  there by the row-start appliers at `0x08137F60` and `0x08137F84`, which
  pass the triple's value byte. A value byte of 0 therefore means **reuse
  the last parameter** -- MOD's own idiom, in the code.
- **The parameter is used whole**, `(p & 0xFFFF) * 4`, and split into
  nibbles only for the two special high nibbles: `0xFx` is `(p & 0xF) * 4`
  and `0xEx` is `(p & 0xF)` unscaled.
- **The tick gate is inverted between the branches.** The ordinary case
  applies on every tick of the row **but** tick 0; the `0xEx` and `0xFx`
  cases apply **only** on tick 0.
- **There is no clamp.** Each worker contains six compares and they are
  against 0, `0x0E` and `0x0F` -- the parameter's shape and the tick, never
  a bound. `+0x80` is unbounded. Mode A clamps the gain (tag 10, 0 to
  `0x40`) and does not clamp the pitch.
- `+0x80` subtracted **raises** the frequency, because section 32's index
  counts downward. So tag 1 is portamento **up** and tag 2 portamento
  **down**, which is MOD's assignment -- established here from the two
  `subs`/`adds` bytes and from the two effects measured against each other,
  not from the convention.

Mode B's arm adds `+0x62` into `+0x5E`, and its row-start appliers write
`-value` for tag 1 (`rsbs r0, r2, #0` at `0x08137F70`) and `+value` for
tag 2 (`strh r2, [channel + 0x62]` at `0x08137F98`): the same sign split in
another pair of fields. It never runs here, and the store tag 1's negation
branches to was not followed.

### What the cartridge carries, recounted

Counted with the project's own module reader, every third-track triple of
all nine modules:

| | tag 0 | 1 | 2 | 3 | 4 | 10 | 13 | all |
|---|---|---|---|---|---|---|---|---|
| patterns stored | 213 | **1** | **6** | 10 | 8 | 41 | 4 | **283** |
| patterns the order lists reach | 209 | **1** | **6** | 10 | 8 | 41 | 3 | **278** |

> **This corrects section 13's census**, which the tool carried as `(3, 0)`
> for tag 13 and roughly half of the above for module 7's other tags --
> `(3, 0x30)` as 3 against 6, `(4, 0x82)` as 2 against 4, `(10, 0x05)` as 2
> against 4. The tags present and their values were right; the counts were
> not, and they are not reproducible as a per-triple count under either
> denominator. Module 7's patterns 5 and 6 are near-duplicates of each
> other, as are 3 and 4, which is where the factor of two comes from. Three
> independent counts agree on the numbers above.

The seven tag 1 and tag 2 triples, all module 7:

| pattern | channel | rows | tag | value |
|---|---|---|---|---|
| 3 | 6 | 2 | 2 | `0x01` |
| 4 | 6 | 2 | 2 | `0x01` |
| 5 | 5 | 33-34 | 2 | `0x0F` |
| 5 | 7 | 30-31 | 2 | `0x0F` |
| **5** | **7** | **61** | **1** | **`0x02`** |
| 6 | 5 | 33-34 | 2 | `0x0F` |
| 6 | 7 | 30-31 | 2 | `0x0F` |

An unpatched race never reaches them -- in 9,000 frames the race module
held only order entries 0 to 5 -- so the same one-byte order move section
75 used puts the pattern first. The data is the cartridge's own; only the
order in which it is played changes.

### Measured

A walk with module 7's order entry 0 moved from 0 to 5, 420 frames, three
channels logged:

| channel | tag | value | `+0x88` | `+0x80` | the step |
|---|---|---|---|---|---|
| 5 | 2 | `0x0F` | 15 | 0, 60, 120, 180, 240 | 2067 down to 1664 |
| 7 | 2 | `0x0F` | 15 | 0, 60, 120, 180, 240 | 2067 down to 1664 |
| 7 | **1** | `0x02` | 2 | 0, -8, -16 | 1951 **up** to 1980 |

`4 * 15 = 60` a tick and `4 * 2 = 8` a tick, twice a row at module 7's
speed of 3, in opposite directions -- and section 79's law predicts the
step on **1,260 of 1,260** samples of that walk, the slid ones included.

A larger sweep by retag, on module 1's seventeen tag-10 triples with the
menu's request literal pointed at module 1, took it further: across sixteen
walks the step matched section 79's law on **68,638 of 68,638** samples,
and every increment of `+0x80` on a frame pair whose applied tag was 1 or 2
was an exact multiple of the predicted unit with the predicted sign on
**1,223 of 1,223** pairs, the deltas observed being `{0, ±4}`, `{0, ±8}`,
`{0, +60}`, `{0, ±16}`, `{0, -4}` and `{0, ±508}` and nothing else. The
controls in that sweep are what make it mean anything: untouched, the gain
moves and `+0x80` is zero on all 1,400 samples; retagged to 7, nothing
moves at all; retagged 1 against retagged 2 on identical bytes gives
`+0x80` of **-160** against **+160**.

> Two further things that sweep settled. The `0xEx` and `0xFx` branches
> fire **twice a row, not once**: the row-start applier and the per-tick
> handler both reach the worker with the tick at 0, and both apply.
> And the absence of a clamp is not only read but seen -- at `p = 0x7F`,
> `+0x80` ran to **-20,320** and **+20,320** with no bound, the step
> reaching `0x9D9D` in one direction and **0** in the other as the mapper
> ran off its table.

### Limits of this section

- The cartridge gives tag 1 exactly **one** triple and one value, `0x02`.
  Tag 2 gives two values, `0x01` and `0x0F`. Everything else -- `0x7F`,
  `0xE4`, `0xF4` and the retag pairs -- is patched data, so the `0xEx` and
  `0xFx` branches rest on a patch and not on shipped music. ~~Value `0x00`,
  the "reuse the stored parameter" path at the row start, is in the code
  and was never run~~ -- **run in section 86**, by retagging a channel whose
  third track already alternated: the store is reused **184 of 184** times
  and the arm's behaviour accounts for every row of the walk. ~~`0xE0` and
  `0xF0`, whose unit is zero, were not tried either.~~ **`0xF0` was tried in
  section 86 too**, and moves the accumulator by nothing across 56 rows
  while its store holds `0xF0` -- so a zero unit is not an empty store.
  `0xE0` still was not.
- The applier only ever passes a byte, so the worker's `& 0xFFFF` can never
  see more than eight bits from pattern data. Nothing fed it sixteen.
- **Mode B never ran**: `[player + 0x04]` is 0 throughout and `+0x5E` and
  `+0x62` held 0 across every walk. Its arithmetic is read, not measured,
  and in mode B neither effect recomputes the step.
- `+0x80` is not tag 1 and 2's alone -- tag 3 writes it too -- so "`+0x80`
  moved" is not by itself evidence of a pitch slide. The scoring looks only
  at frames whose applied tag is 1 or 2.
- ~~The driver holds byte stores to a `+0x88` offset at `0x08131DEC`,
  `0x08131E16` and `0x08133660`, on record bases not shown to be these
  channel records. In everything walked `+0x88` held exactly the parameter,
  so no interference was observed; it is not ruled out elsewhere.~~
  **Closed in section 82**: those routines walk their records with a stride
  of `0xFC`, and the channel record's `0x98` never appears below
  `0x08135000`, so they are on another structure and cannot reach this
  field at all.
- Modules 0, 2, 3, 4, 5, 6 and 8 were never walked for this question. That
  they carry no tag 1 or 2 is a static count, not a play.
- The host samples once a frame while the effect applies once a tick. At
  these tempos a tick is slower than a frame, so no tick was missed, but a
  row-boundary increment is attributed to a row only to within a frame.
- `|+0x80|` was pushed to about 20,000, not to a 32-bit overflow.

## 81. Tag 0 does not arpeggiate: the wrong table, in the wrong units

Section 76 read tag 0's handler at a glance -- two offsets at `+0x50` and
`+0x52`, a gate on `[player + 0x3A]`, a wrap at four -- and called it
"MOD's `0xy` arpeggio doing nothing when `xy` is zero", which it is on all
**213** of the cartridge's tag-0 triples. Giving it a parameter does not
produce an arpeggio. It produces a step read out of **another rate's table
at an index eight times too large**.

### The parameter is stored, and then never used

The row-start applier's entry 0, `0x08137F4C`:

```
r2 = value >> 4                      ; x
r6 = value & 0x0F                    ; y
[channel + 0x48] = the tag
[channel + 0x50] = x << 3            ; stored unconditionally
[channel + 0x52] = y << 3            ; stored unconditionally
```

Both stores are unconditional -- the applier clears `+0x50` and `+0x52` for
every channel a few instructions earlier, at `0x08137EDE`, so a zero nibble
gives a zero field and there is **no** "keep the previous `y`" here, unlike
the vibrato at `0x0813803E`. The `<< 3` is eight units a nibble step, and
eight units is a semitone in the table the next paragraph reaches -- which
is the only evidence that the nibbles were ever meant as semitones.

Tag 0's handler, `0x08137A64`, then does this:

```
r2 = ldrsh [player + 0x3A]           ; the gate
if r2 == 0: return                   ; the row's own tick does nothing
r1 = ldrh [channel + 0x50] ; r0 = ldrh [channel + 0x52]
cmn r1, r0
if r1 + r0 == 0: return              ; a zero parameter does nothing
if r2 == 4: [player + 0x3A] = 1      ; the wrap
if [player + 0x04] == 0:             ; mode A, this cartridge
    r1 = [[0x030065D0] + 0x28]       ; mode B's step table
    r0 = ldrh [channel + 0x46]       ; the mode-A pitch, UNMODIFIED
    [channel + 0x08] = [r1 + 4 * r0] ; the step, written raw
    return
```

> **The two offsets are loaded into `cmn` and nowhere else.** Neither arm
> adds them to `+0x46`, `+0x80`, `+0x84`, `+0x44`, `+0x5E` or `+0x54`;
> nothing stores to `+0x46`; and tag 0 is the only handler in the column
> that does not call section 79's step-only entry -- it writes `+0x08`
> itself. There is no three-state cycle to find either: the gate is
> compared against 0 and against 4, never against 1, 2 or 3.

### The units do not match, by a factor of eight

`[engine + 0x28]` is the **step table section 32 found for mode B** --
`0x0813C6C0` in a race. The ladder holds nine of them, one a mixing rate,
at `0x081389C0` with a stride of `0x0F40`; each holds **488 rising entries
then 488 zeros**, and the rise is `2 ** (1/96)` an entry: **96 entries an
octave, eight a semitone**, which is section 11's rung.

A mode-A pitch is in **sixty-fourths** of a semitone. Indexing a
rung table with it overshoots by eight, and the pitches this cartridge
plays -- 3,592 to 4,488 -- run clean off the race's own table, which is
ladder table 4 of 9:

| `+0x46` | the address read | lands in | the word |
|---|---|---|---|
| 3,592 | `0x0813FEE0` | table 7, entry 664 -- its zero padding | 0 |
| 3,960 | `0x081404A0` | **table 8, entry 56** | 272 |
| 4,024 | `0x081405A0` | **table 8, entry 120** | 432 |
| 4,152 | `0x081407A0` | **table 8, entry 248** | 1,090 |
| 4,344 | `0x08140AA0` | **table 8, entry 440** | 4,392 |
| 4,472 | `0x08140CA0` | table 8, entry 568 -- its zero padding | 0 |

So the step written is not rubbish: it is a **real step, for the wrong rate
and the wrong note**. The ladder block ends at `0x08141300`, and the lowest
pitch that would leave it is 4,880 -- past which the read would land in the
BIOS divide thunks that section 79 named. Nothing observed goes there.

### Measured

Six tag-0 value bytes of module 7's pattern 5 set to `0x37`, the order
patch of section 75 applied in both arms, 420 frames, three channels:

| | samples |
|---|---|
| on an arpeggio tick -- tag 0, offsets live, gate >= 2 | **242** |
| of those, section 79's law for the step | **0 of 242** |
| of those, `[[engine + 0x28] + 4 * [ch + 0x46]]` | **242 of 242** |
| every other sample, by section 79's law | 928 of 1,018 |
| the remaining 90, holding the step of the frame before | 90 |
| **accounted for** | **1,260 of 1,260** |

The 90 are the point of a clobbered step: nothing recomputes `+0x08` until
a note starts or an effect asks, so the wrong step simply survives. And
what the arpeggio wrote, against what the step should have been: at pitch
3,960, **3,097 -> 272**; at 4,024, **2,759 -> 432**; at 4,152, **2,458 ->
1,090**; at 4,344, **2,067 -> 4,392**; at 4,472, **1,842 -> 0**. Three and
a half octaves down, then an octave up, then silence on the channel whose
step becomes zero.

A wider set of arms confirmed the rest. `0x37` gives `+0x50` = 24 and
`+0x52` = 56; `0xFF` gives 120 and 120 -- and the step differs from the
`0x37` arm on **0 of 420** frames, so **only "non-zero" is read**, never
the magnitude. `0x30` gives 24 and 0 and still runs, so the `cmn` is a sum
and not an and. The pitch itself never moves: against its control, `+0x46`,
`+0x80` and `+0x84` differ on **0 of 420** frames each. With every value
left at 0 the law fits **1,680 of 1,680** and the table fits none -- the
parameter-free arm does nothing whatever, exactly as the `cmn` says.

> **The wrap at four is dead code in this cartridge.** At module 7's own
> speed of 3 a row is three ticks and the gate only ever reads 1, 2, 3 --
> `{1: 137, 2: 140, 3: 143}` in every arm, patched or not. Raising the
> module's speed byte to 8 reaches it: the control then reads 1 through 8
> flat, and with the effect live the gate goes `1 1 2 3 4 2 2 3 4 2 2`, so
> the wrap makes it cycle with period three after its first firing. Because
> the gate is one player-wide halfword, one channel's arpeggio wrapped it
> for another three rows before that channel's own tag-0 span began.

### Limits of this section

- **None of this is audible in the shipped game.** All 213 tag-0 triples
  carry value 0, the `cmn` returns at once, and the handler writes nothing.
  Everything above is what the code would do, reached by changing data.
- Six parameter values of 256 were tried -- `0x00`, `0x01`, `0x07`,
  `0x30`, `0x37`, `0xFF`. The five non-zero ones were indistinguishable in
  every field logged, which is expected once only the `cmn` reads them, but
  the other 250 are extrapolation.
- **The cycle's order cannot be established at all**, and this section does
  not assert MOD's: the offsets are never read into a pitch, so there is
  nothing to order. Nor is the negation asserted for mode B.
- **Mode B is read only.** Its arm uses the `[engine + 0x2C]` period table,
  the Amiga clock and two BIOS divides, and `[player + 0x04]` is 0 on every
  frame of every arm. Whether `+0x50` and `+0x52` would reach a pitch there
  is unknown -- they do not appear in that arm either.
- The out-of-range read is established **for the pitches observed**. No
  survey proves that no module can produce a `+0x46` below 488, which
  would index the race's own table legitimately; and nothing reached 4,880,
  where the read would leave the ladder entirely.
- Module 1's seventeen alternating tag-0 triples were located and never
  run, so the cross-module replication is missing: the only controls are
  other channels of the same module and pattern.
- The wrap exists only under a patched speed byte, and the other eight
  modules' speeds were not tried.
- No audio was rendered. The step is the read-out, so "a glitch rather than
  an arpeggio" is an inference from step values and not a waveform
  measurement. All of it is mGBA, not a physical console.

## 82. The note start's last two clears, closed from two directions

Section 73 listed the fields the note start clears and could not account
for all of them; section 78 struck the ones the vibrato explained and left
**two**, `+0x7C` and `+0x88`. Both are now answered, and neither answer is
new work -- each is a field another section had already read, which nothing
had connected to the clear.

### `+0x88` is the pitch slide's parameter, so a new note forgets it

Section 80 read `+0x88` as the word the slide workers store their parameter
in and reread on every tick, with a value byte of 0 meaning "reuse". A note
start clearing it is then exactly what a tracker should do: the remembered
amount belonged to the note that was sliding, and the next note starts
without one.

That the two are the same field is worth taking from the code rather than
from the offsets agreeing. Inside the driver `+0x88` is reached **ten**
times, and only nine of them name the offset:

| where | how many | on what |
|---|---|---|
| the two slide workers, `0x0813796C` and `0x08137908` | 4 | the channel record |
| `0x08131C18`, `0x08131DC4` (twice), `0x08131E30`, `0x08133648` | 5 | **another structure** |
| the note start's clear at `0x08137DFC` | 1 | the channel record, **by stepping a pointer** |

> **The tenth is the one this section nearly missed, and the lesson is
> worth more than the field.** A scan for `adds rX, #0x88` and for the
> immediate forms of `str` and `strh` finds **nine** sites and none of them
> in the note start -- which first read as "the note start does not touch
> `+0x88` at all", against section 73's own list. The machine said
> otherwise: under section 75's order patch, `+0x88` held 15 while a slide
> ran and **fell back to 0 on the frame a new note landed**, on both
> channels that carry one. The mechanism is four instructions up from the
> vibrato's clear:
>
> ```
> 0x08137DF2   adds r0, r5, #0     ; the channel record
> 0x08137DF4   adds r0, #0x84
> 0x08137DF6   mov  r1, sb         ; zero
> 0x08137DF8   str  r1, [r0]       ; + 0x84 = 0, the vibrato's output
> 0x08137DFA   adds r0, #4         ; + 0x88, named nowhere
> 0x08137DFC   str  r1, [r0]       ; + 0x88 = 0, the slide's parameter
> ```
>
> The address is formed by **incrementing a pointer**, so no scan keyed on
> the offset can see it. Two adjacent fields, one base, one `+4`.

The five in the middle row are what section 80 left as an open end -- byte
stores to a `+0x88` offset on record bases it could not identify. The
stride settles them. Inside the driver there are **12** `adds rX, #0x98`,
from `0x08135F2C` to `0x08137C4E`, and **11** `adds rX, #0xFC`, from
`0x08131A0C` to `0x0813CE5C`; and of the twelve, **none** sits below
`0x08135000`, while six of the eleven do. All five of those stores are in
`0x08131xxx`, where the channel record's stride never appears and only
`0xFC` is walked.

> So they are on another structure and cannot reach a channel's `+0x88`.
> **Section 80's interference bound is closed.**

### `+0x7C` is section 47's compressed flag, and the clear is its third write

Section 47 read this field years of work ago: it is the channel's copy of
the effect record's `+0x14`, the flag whose end-word arithmetic is `length
* 2 - 0x40`, and that section established that it has **no reader at all**
and that poking `0xBEEF` into it every frame leaves the capture
bit-identical. Nothing here replaces any of that.

What section 73 was looking at is its **third write**:

| where | what |
|---|---|
| `0x081374BE`, in the voice allocator `0x081372F4` | `strh [channel + 0x7C] = ldrb [record + 0x14]` |
| `0x081375E6`, in the direct entry `0x08137514` | the same two instructions |
| **`0x08137ED4`, in the note start `0x08137CE0`** | `strh [channel + 0x7C] = 0` |

> ~~Section 47: "`+0x7C` has exactly two writers in the cartridge,
> `0x081374BE` and `0x081375E6`"~~ -- **three**. The note start clears it,
> which section 47 could not have seen because the note start was not read
> until section 73. Those three are every instruction between `0x08130000`
> and `0x08140000` that forms a channel address at `+0x7C` **by naming the
> offset**, and all three are stores.
>
> That qualifier is not a formality: the `+0x88` clear above is named
> nowhere and was found only on the machine. So the scan is evidence that
> nothing reads `+0x7C` *by that route*, and the claim that nothing reads
> it at all rests on section 47's sentinel and on this section's, not on
> the scan.

So section 73's open item resolves to: **a music note clears the effect
bank's compressed flag**, because the channel records are shared between
the module's voices and the sound effects, and a note arriving on a channel
an effect has used must not inherit its end-word form.

Two small additions, measured because they were cheap:

| | |
|---|---|
| the flag across the bank | **0 in all thirty** records, so `+0x7C` is zero in anything the cartridge can ask for |
| the flag patched to 1 on record 20 | `+0x7C` reads **1** -- the field is that byte, not a constant |
| a sentinel of `0xFFFF` poked on all **591** frames the sound was live | the capture **identical byte for byte**, 2,633,392 bytes, and the end word, loop start and limit sets unchanged |

The sentinel is a replication of section 47's own poke with a different
value and a different sound, not a new finding.

### Limits of this section

- Both halves are connections, not measurements: `+0x88` is section 80's
  field and `+0x7C` is section 47's. What is new is the third write, the
  stride argument that closes section 80's bound, and the clear that no
  scan could see.
- "Read by nothing" is bounded twice over. A scan sees only instructions
  that **name** the offset, and this section's own `+0x88` clear proves
  that blind spot is real: a pointer stepped forward from a neighbouring
  field is invisible to it, as are a register-held offset and anything
  outside `0x08130000`..`0x08140000`. What covers those is the sentinel,
  and a sentinel covers only the frames it ran for.
- ~~The alternative end word the flag gates, `(length << 1) - 0x40` =
  20,560 for sound 20, **did not appear** in the channel record on any
  sampled frame of the patched arm. The host samples once a frame and the
  start writes the end word twice, so something plausibly overwrites it
  inside the frame.~~ **Resolved in section 83**: the mixing driver replaces
  `+0x0C` with `+0x14` the first time the cursor runs past it, and 20,560 is
  passed inside the first frame -- the position already reads 459,216 when
  the host first looks. The guess above was right about "inside the frame"
  and wrong to leave it there.
- ~~The direct entry `0x08137514` fired nothing when handed 8 as its third
  argument, so every arm here goes through the voice allocator
  `0x081372F4`. The entry's third argument is therefore not a plain channel
  index -- a pitfall for anyone reusing the harness, and not resolved
  here.~~ **It was resolved in section 30 and this section failed to look.**
  That section reads the entry's own arithmetic -- `channel = player + 0x54
  + ([player + 0x0B94] + ch) * 152` -- so the argument is an index
  **relative to the first effect channel**, bounded against
  `[player + 0x0B98]`, which is 4 in every scene. Handing it 8 is refused
  with **-4**, exactly as section 30's three return codes say. Measured
  here for completeness, firing sound 20 at gain 72 from a stub that keeps
  the return value: arguments 0, 1, 2 and 3 return **0, 1, 2 and 3** and
  sound on absolute channels **8, 9, 10 and 11**; 4 and 5 return **-4** and
  sound nothing; an id of 30 or 200 returns **-2**; a genuinely negative
  argument returns **-3**, while a byte of 255 returns **-4**, since 255 is
  not negative. The one thing section 30 does not say is what the entry
  returns when it succeeds: `0x08137608` is `adds r0, r7, #0`, so it hands
  back **the channel argument it was given**, not a flag.
- ~~The loop census does not reconcile with the effect tool's prose about
  "the eighteen records that do not loop". Over the bank's loop fields, a
  non-zero start or end gives 8 of 30, a non-zero start alone 2, an end
  differing from the length 25, and a non-zero end differing from the
  length 3. None of those splits 12 and 18, so the two statements count
  different things; this section measures the fields and leaves the
  reconciliation open.~~ **Reconciled in section 84** by reading the tool's
  own criterion: `bool(loop_end)` gives 8 looping and 22 not, and its decay
  test skips the 4 records under 256 bytes, which leaves eighteen. The
  eighteen were that test's sample, not a loop census.
- One sound, one gain, one priority, 591 frames, one race, one sentinel
  value.

## 83. The mixer's loop step: the end word is not a constant

Section 82 patched an effect record's loop flag to 1, watched `+0x7C` read
1 -- so the flag was read -- and then found `+0x0C` holding `length << 12`
on every sampled frame, never the `(length << 1) - 0x40` the start routine
stores **after** it. It left that unresolved. The answer is four
instructions of the mixing driver, and it explains a field this spec has
used as a constant since section 31.

### The per-channel step, at `0x08137070`

Inside the mixing driver `0x08136D3C`, once a chunk, for every channel:

```
r2 = [channel + 0x0C]                    ; the end of this pass
if r2 == 0 and [channel + 0x18] == 0: next channel       ; nothing to mix
r0 = [channel + 0x04] + [channel + 0x08] * samples       ; advance
[channel + 0x04] = r0
r3 = r0 - r2
if r0 < r2: next channel                 ; the end is not reached
[channel + 0x00] += [channel + 0x10]     ; the base moves by the loop start
[channel + 0x04] = r3                    ; the position keeps the overshoot
[channel + 0x0C] = [channel + 0x14]      ; the end becomes the loop end
[channel + 0x10] = 0                     ; the loop start is consumed
channel += 0x98                          ; and on to the next
```

> So three fields that look like constants of a voice are not. `+0x0C` is
> the end of the **current** pass; `+0x10` is a **one-shot** offset, applied
> once and then cleared; `+0x14` is the end of every pass after the first.
> The skip at the top is the same test section 31 used to call a channel
> free.

### Measured against the bank's own bytes

Firing through the voice allocator and reading the five words every frame.
Each prediction comes from the twenty-four byte record, not from the run:

| id | length | loop | the end word | the base moved by | the loop start field |
|---|---|---|---|---|---|
| 16 | 17,862 | 4,615..13,247 | 73,162,752 -> **54,259,712** | **4,615** | 4,615 -> **0** |
| 26 | 17,660 | 7,293..10,367 | 72,335,360 -> **42,463,232** | **7,293** | 7,293 -> **0** |

`73,162,752` is `17862 << 12` and `54,259,712` is `13247 << 12`, which is
the record's loop end -- and the new end word equals `+0x14` exactly in
both. The base moves by the loop start to the byte, and the field that
carried it reads zero afterwards, so a second wrap repeats the loop without
moving the base again.

### Why section 82 could not see the flagged form

| id | the flagged end word | the position on the first frame live |
|---|---|---|
| 16 | 35,660 | **685,236** |
| 20 | 20,560 | **459,216** |

The flagged form is **three orders of magnitude smaller** than `length <<
12`, so the cursor runs past it inside the first frame, the driver wraps,
and `+0x0C` is already `+0x14` by the time a host sampling once a frame
looks. Section 82's "did not appear" was a sampling artefact, and the
mechanism is this.

> It is also why section 47 saw the capture **change** when it forced the
> flag: with the end word at 20,560 and a step near 4,096, the first pass is
> about five samples long before the voice jumps to its loop. The flag does
> not make a sound compressed; it makes its first pass almost nothing.

### The same step on a music voice is a stop, not a loop

The driver walks every channel with the `0x98` stride, so the module's own
voices run through the same four instructions. Over 240 frames of a race,
on three music channels:

| | |
|---|---|
| `+0x10`, the loop start field | **0 on every frame, every channel** |
| `+0x14`, the loop end | **0 on every frame, every channel** |
| what the end word does at the end of a pass | goes to **0**, equal to `+0x14` |

> So the arithmetic is universal and the behaviour is in the data: a voice
> whose `+0x14` is non-zero loops, and a voice whose `+0x14` is zero
> **stops**, with its end word zeroed and the gate at the top skipping it
> from then on. That is why section 31's free test reads a finished channel
> by its end word. ~~And the music's notes are all of the second kind in
> this cartridge.~~ **Wrong, and section 85 corrects it**: three of the
> ninety instruments the modules name carry a loop, one of them in the race
> module, and a music voice was caught looping on channel 7.

The end-word changes that are *not* wraps are easy to tell apart and were:
a new note writes a fresh end word while `+0x14` is still zero, and those
transitions fail the `new end == +0x14` test that every real wrap passes.

### Limits of this section

- ~~Two looping ids, 16 and 26, and two flagged arms, 16 and 20. The bank
  holds **8** records with a non-zero loop start or end by section 82's
  count, so six of the eight looping sounds are unexercised.~~ **All eight
  measured in section 84**, each against its own bytes: 8 of 8. The two
  flagged arms are still two.
- ~~The music observation is three channels of one module over 240 frames
  of one race. That `+0x14` is zero for **every** instrument of **every**
  module is not shown here; what is shown is that it was zero on every
  frame observed, and that the note start does not write it.~~ **Settled in
  section 85, against this section**: the note start does write `+0x14`,
  from the instrument record's own loop length, and three of the ninety
  instruments the modules name carry one.
- ~~Section 31 reads a free channel as one whose end word is `<= 2` while
  this section sees the end word go to exactly **0**. Whether anything ever
  leaves it at 1 or 2 is not settled here.~~ **Settled in section 87, in
  favour of both**: the end word has a **third** writer, the flagged arm's
  `(length << 1) - 0x40`, which is not shifted by twelve and reaches 2 at a
  length of 33 and 0 at 32. The value **1** is reached by no length at all.
  Everything this section measures is shifted, so 0 is its only value below
  4,096, and section 31's bound is the right one for the other form.
- The chunk size `samples` is the driver's own, which section 68 measured
  as 1 to 352 bytes a call; the step arithmetic was not re-measured against
  a chunk boundary, so a wrap that falls exactly on one is untested.
- All of it is mGBA, and the effect arms go through the allocator because
  of the argument convention section 82 misread and section 30 had already
  documented.

## 84. Every looping record, and what the eighteen were

Two open ends from the last two sections, both small and both closeable:
section 83 measured the mixer's loop step on **two** of the eight records
the bank gives a loop, and section 82 could not reconcile its own loop
census with the effect tool's prose about "the eighteen records that do not
loop".

### The eighteen, answered by reading the code that produced it

Section 82 tried four criteria over the loop fields -- a non-zero start or
end gave 8, a non-zero start 2, an end differing from the length 25, a
non-zero end differing from the length 3 -- and none of them split the
thirty 12 and 18, so it recorded that the two statements must count
different things and left it there. The answer was in the tool, not in the
data: `find_sound_effects.py` defines `"loops": bool(loop_end)`, and its
decay test skips a record that loops **or** whose length is under 256
bytes.

| | |
|---|---|
| `bool(loop_end)` | **8** loop, **22** do not |
| of those 22, under 256 bytes | **4** -- ids 0, 17, 18 and 19 |
| so the decay test runs on | **18** |

> So "the eighteen records that do not loop" is the **decay test's own
> sample**, not a loop census: twenty-two records do not loop, and four of
> them are too short for the test to say anything about. Section 82's four
> criteria were careful answers to a question nobody had asked.

### The eight that loop, and what each one's bytes predict

| id | length | loop start | loop end | the new end word | the base moves by |
|---|---|---|---|---|---|
| 10 | 14,912 | 0 | 14,911 | 61,075,456 | 0 |
| **16** | 17,862 | **4,615** | 13,247 | 54,259,712 | **4,615** |
| 20 | 10,312 | 0 | 10,312 | 42,237,952 | 0 |
| 21 | 11,487 | 0 | 11,487 | 47,050,752 | 0 |
| **26** | 17,660 | **7,293** | 10,367 | 42,463,232 | **7,293** |
| 27 | 10,267 | 0 | 10,267 | 42,053,632 | 0 |
| 28 | 8,874 | 0 | 8,874 | 36,347,904 | 0 |
| 29 | 11,904 | 0 | 11,904 | 48,758,784 | 0 |

Five of the eight loop **whole** -- a zero start and an end equal to the
length -- id 10 loops the whole sample less a single byte, and only 16 and
26 have a loop start worth the name. The four the effect tool calls drones,
20, 21, 27 and 28, are a subset of the five chosen by the fundamental it
measured near 62 Hz, which is a different selection from this one.

### Measured, one record at a time

Each fired through the voice allocator at gain 72, watched for 420 frames,
and scored at its **first** wrap against three predictions taken from its
own twenty-four bytes: the new end word is `loop end << 12`, the base moves
by exactly `loop start`, and the loop-start field is consumed:

> **8 of 8**, every prediction right, and every voice still sounding after
> the wrap rather than stopping. Each record wrapped **4 or 5 times** in
> the 384 frames it was live, which is the loop doing its work and not a
> one-shot.

That extends section 83's law from the two records it measured to every
record in the cartridge that has a loop at all, with the two interesting
cases -- a real loop start -- among them.

### Limits of this section

- The voices were fired one at a time, each on the first effect channel, so
  nothing here says how the step behaves with four voices wrapping in one
  chunk.
- ~~The wrap counts, 4 and 5 in 384 frames, are reported and not turned
  into a law: the loop's period in frames follows from the step, the rate
  and the loop length, and that arithmetic was not checked.~~ **Checked in
  section 85** on a music voice: `(run << 12) / (step x 352.0)` gives 53.70
  frames against 53.67 measured, 0.06 per cent apart.
- ~~Only the first wrap of each record was scored. Later wraps should move
  the base by nothing at all, since the loop-start field is consumed, and
  that was observed on 16 and 26 only by the field reading zero
  afterwards.~~ **Observed in section 85**: three later wraps of a music
  voice moved the base by exactly nothing.
- The flagged arms of section 83 are untouched here, so the two end-word
  forms are still exercised on two records.
- The eighteen are reconciled by reading the tool's criterion, not by
  re-running its decay test.
- mGBA, as ever, and the effect side is still a subsystem no shipped code
  path reaches.

## 85. The music loops too, and the second field is a length

Section 83 read the mixer's loop step and generalised it: a voice whose
`+0x14` is zero stops, "and the music's notes are all of the second kind in
this cartridge". That last clause is **wrong**, and the way it is wrong is
worth more than the clause.

### The instrument record, and what a note copies out of it

The note start fills the voice from a **twelve-byte** record -- the address
is `[[engine + 0x179C]] + instrument * 12`, the stride visible as
`(i * 2 + i) << 2` at `0x08137D7C`:

| | |
|---|---|
| `+0x00` | the length in bytes | `[channel + 0x0C] = length << 12`, **if non-zero** |
| `+0x02` | the fine tune | `[channel + 0x44]` |
| `+0x04` | 64 in most records | `[channel + 0x18]`, the gain |
| `+0x06` | the loop start | `[channel + 0x10]`, unconditionally |
| `+0x08` | the loop's length | `[channel + 0x14] = it << 12`, **if non-zero** |
| `+0x0A` | the semitone offset | `[channel + 0x3C]` |

So the music's voices are filled from the same three fields the effect
bank uses, with the same two "only if non-zero" gates, and the mixer's loop
step cannot tell the two apart.

### The second field is a loop **length**, not a loop end

Section 83 and section 84 both called `+0x08` of a record "the loop end",
following the effect tool's own field map. Add the two numbers instead:

| | loop start + the field | the length |
|---|---|---|
| the bank's id 16 | 4,615 + 13,247 = **17,862** | 17,862 |
| the bank's id 26 | 7,293 + 10,367 = **17,660** | 17,660 |
| the bank's five whole loops | 0 + length | length |
| the bank's id 10 | 0 + 14,911 | 14,912, **one short** |
| instrument 11 | 10,290 + 3,057 = **13,347** | 13,347 |
| instrument 48 | 519 + 4,526 = 5,045 | 5,046, **one short** |
| instrument 86 | 4,592 + 9,539 = 14,131 | 14,167, **36 short** |

> **Seven of the bank's eight and one of the three instruments land on the
> length exactly**, and the others are a byte or two short of it. The field
> is the loop's own length, measured from the loop start -- which is why the
> mixer writes it into `+0x0C` *after* moving the base by the loop start.
> It reads as an end only because the base has moved underneath it.

### Three instruments loop, and one of them is in the race

Of the **90** instrument indices the nine modules name -- read from each
module's own list at `+0x38` -- exactly **three** carry a non-zero loop
length:

| instrument | module | length | loop |
|---|---|---|---|
| 11 | 1 | 13,347 | 10,290 + 3,057 |
| 48 | 4 | 5,046 | 519 + 4,526 |
| **86** | **7, the race** | 14,167 | 4,592 + 9,539 |

~~"The music's notes are all of the second kind in this cartridge"
(section 83).~~ Three of them are not, and one is reachable in the very
scene section 83 watched -- its three channels simply never played
instrument 86 in the 240 frames it looked at.

### The first music loop observed

A race walked 3,000 frames, every music channel read every frame. Channel
7 carries instrument 86, and its position drops **six** times. Classifying
before scoring, because the three cases look alike from outside:

| | how it shows | how many |
|---|---|---|
| a **wrap** | the position drops, the end word does not rise | **4** |
| a **refill** by a new note | the end word or the loop-start field rises | 1 |
| a **stop** | the end word becomes 0 | 1 |

And the four wraps, against instrument 86's own bytes:

| wrap | frame | the end word | the base moved | the field |
|---|---|---|---|---|
| **the first** | 490 | 58,028,032 -> **39,071,744** | **+4,592** | 4,592 -> **0** |
| the second | 544 | 39,071,744 | **0** | 0 |
| the third | 597 | 39,071,744 | **0** | 0 |
| the fourth | 651 | 39,071,744 | **0** | 0 |

> **4 of 4.** `58,028,032` is `14167 << 12` and `39,071,744` is `9539 <<
> 12`; the base moves by the loop start once and never again, because the
> field is consumed. Section 84 predicted exactly that about later wraps
> and could only show the field reading zero afterwards; here the later
> wraps are observed.

### The other two, caught the same way

The menu's request literal at ROM `0x0010C204` makes any module play -- the
`movs r0, #3` section 80's retag work already used -- so modules 1 and 4
were asked for in turn:

| instrument | module | channel | wraps scored | the end word | the base, first wrap |
|---|---|---|---|---|---|
| 11 | 1 | 1 | **6 of 6** | 12,521,472 = `3057 << 12` | **+10,290** |
| 48 | 4 | 0 | **6 of 6** | 18,538,496 = `4526 << 12` | **+519** |

> With section 85's four on instrument 86, that is **16 of 16** wraps
> scored across all three looping instruments -- of **69** seen, since
> module 4's voice wrapped 59 times in its walk and only its first six were
> scored -- each against its own twelve bytes, and in each case the base
> moves once and then never again.

### The period, derived rather than reported

Section 84 reported its wrap counts and left the arithmetic alone. The
cursor advances by the step each output sample and the mixer runs
`rate / 59.7275` samples a frame, so a loop of `run << 12` cursor units
takes `(run << 12) / (step * samples)` frames. The rate is the **module's**,
which section 39 established and this is a second use of:

| module | rate | step | predicted | measured | apart |
|---|---|---|---|---|---|
| 7 | 21,024 Hz | 2,067 | **53.70** | 53.67 | 0.06 % |
| 1 | 10,512 Hz | 2,567 | **27.72** | 28 | 1.03 % |
| 4 | 10,512 Hz | 4,135 | **25.47** | 25.5 | 0.10 % |

> The first pass of this was **2 x out** on modules 1 and 4, because it
> reused the race's 352.0 samples a frame. Reading `[engine + 0x48]` per
> walk gives 176.0 for the menu-side modules and the law closes. Module 1's
> 1.03 % is the coarsest because its gaps are whole frames against a
> 27.72-frame period, where one frame is already 3.6 per cent.

### Limits of this section

- ~~One instrument caught looping, 86. Instruments 11 and 48 are located in
  the table and in modules 1 and 4, and were **not** caught playing; those
  two modules were not walked for this.~~ **All three are caught now**, by
  asking for modules 1 and 4 at the menu's request literal: **16** wraps
  scored of 69 seen.
- One channel per module, 2,400 to 3,000 frames each. The gaps are three on
  module 7 and six apiece on 1 and 4.
- The period is checked at three steps, three loop lengths and **two**
  rates. The samples a frame come from the rate the engine holds, and a
  frame in which the mixer runs short chunks would still shift it; module
  1's measured gaps are whole frames against a 27.72-frame period, so its
  1.03 per cent is the grain of the sampling rather than a disagreement.
- The relation `loop start + the field = length` is exact on eight of the
  eleven records that have a loop and a byte or two short on three. Why
  those three stop early -- a trimmed sample, a deliberate gap -- is not
  established, and the engine does not care either way.
- Whether any of the **other** instrument slots carry a loop is unknown:
  the survey covers the 90 indices the modules name, and the table extends
  past them.
- The refill and the stop are classified by their own signature rather than
  by reading the note start at that frame, so a refill that happened to
  leave the end word unchanged would be counted as a wrap. None of the four
  wraps can be one, since each leaves the end word at the loop's length.

## 86. The value-0 arm of tags 1 and 2: the store is reused

Section 80 read both workers of the pitch slide -- `0x0813796C` for tag 1
and `0x08137908` for tag 2, a hundred bytes that differ at two -- and found
the same two-armed row start in each:

```
if value != 0:  [channel + 0x88] = value
else:           value = [channel + 0x88]
```

It is MOD's own idiom: a slide whose parameter column is blank continues at
the rate the last non-blank one set. Section 80 recorded as a limit that
the second arm **is in the code and was never run**, and that is exactly
right about the cartridge: of the seven tag-1 and tag-2 triples the nine
modules store, not one has a zero value byte. The arm is reachable all the
same, because the triples are data.

### The bench: a channel that already alternates

Module 1's pattern 2, channel 1, carries **33** third-track triples that
alternate -- 16 with tag 10 and value `0x01`, 17 with tag 0 and value
`0x00`. Laid out one per row they put the non-zero value on **16** of the
pattern's 64 rows -- 16 to 30 and 48 to 62, every other one -- and zero on
the other 48. The walks log rows 8 to 63, so all sixteen fall inside the
window, which carries the value on 16 rows and zero on 40. Retag all 33
and write `0x04`
on the sixteen and `0x00` on the seventeen, and the applied column becomes
"a parameter, a zero, the parameter again, a zero", row by row. That is
the pair of arms, sixteen times, with no module authored for it.

Channel 0 is left untouched in every walk, so each walk carries its own
control channel, and the note stream is untouched too, so all seven walks
start notes at the same rows -- 19, 33 and 51.

| walk | what it is for |
|---|---|
| untouched | tags 10 and 0 as shipped: the slide never runs |
| all tag 1, value `0x04` | the first arm alone, which is section 80's law |
| tag 1, `0x04` then `0x00` | **the experiment** |
| all tag 1, value `0x00` | the second arm with nothing ever stored |
| all tag 2, value `0x04` | the same three for the other worker |
| tag 2, `0x04` then `0x00` | |
| all tag 2, value `0x00` | |

Seven walks of 700 frames, differing by those 66 bytes alone. The
parameter `0x04` is neither `0xFx` nor `0xEx`, so its unit is `4 * 4` on
every tick but the row's first: -16 a tick for tag 1, +16 for tag 2, and
five ticks a row at speed 6.

### Relation C -- the two arms, at every row start

336 row starts on the bench channel across the six patched walks, each
predicted from the triple's value byte and from whether the row also
starts a note:

| at the row start | predicted | |
|---|---|---|
| the value is non-zero | `[channel + 0x88]` becomes the value | **144 of 144** |
| the value is zero, no note started | the store is unchanged -- the reuse arm | **184 of 184** |
| the value is zero, a note started | the store is 0 | **8 of 8** |

The third line is not a third arm: it is the reuse arm reading a store that
section 82's note start has just cleared. Which also settles the order of
the two, something no amount of reading the handlers could: on a row
carrying both a note and a zero-valued slide, **the note start runs first**.

> The arm the cartridge never takes is taken 184 times here, and behaves
> as the code reads on every one of them.

### Relation D -- where the experiment and the all-0x04 walk run together

The prediction was an identity. If the zero reuses the store then the
experiment applies the same unit on every tick as the all-`0x04` walk, so
the two logs should agree frame for frame. They do not: the accumulator
agrees on **27 of the 56** rows of the forced pattern.

The difference is not a failed law but a second law acting on it, and once
that is named the agreement itself becomes predictable:

- the reuse arm keeps the store, so the experiment matches the control unit
  for unit wherever its store holds the parameter;
- the note start zeroes the accumulator (section 82), so a note start while
  both stores hold the parameter puts the two walks in the same state, and
  they stay there;
- a note start on a row whose value is zero clears the store instead, and
  the experiment stops sliding until the next non-zero value puts it back.

So a row agrees exactly when the experiment's store holds the parameter
**and** a note start has happened since it last did not. Scored over both
tags, that is **112 of 112** rows:

| rows | the experiment's store | agrees |
|---|---|---|
| 8 .. 16 | 0, nothing stored yet | no |
| 17, 18 | 4, but no note start yet to re-zero the accumulator | no |
| 19 .. 32 | 4, re-zeroed at row 19 | **yes** |
| 33 .. 48 | 0, cleared by the note at row 33, and no non-zero value until 49 | no |
| 49, 50 | 4, not yet re-zeroed | no |
| 51 .. 63 | 4, re-zeroed at row 51 | **yes** |

> Rows 19 to 32 are the whole claim in one place. The accumulator reads
> -80, -144, -240, -304, -384, -464, -544 and on to -1,104 in **both**
> walks -- in the control because the stream hands it `0x04` on every row,
> and in the experiment because on half of those rows the stream hands it
> nothing and the store is read instead.

### The bounded negative: the arm alone does nothing

The two all-zero walks never store anything, so every row's reuse reads the
zero the note start left. The accumulator moves on **0 of 473** frames of
the forced pattern in each, and takes exactly one value -- which is what
the untouched walk does. A zero value byte is therefore not a slide of rate
zero that the mixer rounds away; it is a read of an empty store.

### Section 80's law, with the parameter coming from the store

Relation A, the step at `+0x08` from the composed pitch, fits **9,800 of
9,800** -- every channel of every frame of all seven walks. Relation B,
the increment between consecutive frames, fits **2,864 of 2,864** over the
six patched walks: 478 of 478 in each all-`0x04` walk, 476 of 476 in each
experiment, 478 of 478 in each all-zero walk. The law does not care where
the parameter came from, which is the point.

### A hole in section 80's scorer, and why its number stands

Relation B's scorer writes `clean = step and delta % step == 0 and ...`.
A zero unit short-circuits the whole expression to false, so "the
accumulator does not move" -- a prediction, and a true one -- was being
counted as a miss. On the new walks the unmended scorer reads **1,492 of
2,864** instead of 2,864: 268 of 476 on each experiment, and **0 of 478**
on each all-zero walk, where every single frame it rejects is a frame the
law gets right.

Section 80's own numbers are untouched by it. Re-running its scorer over
its three logs reproduces relation A at 36,614 + 9,800 + 22,224 =
**68,638 of 68,638** and relation B at 31 + 850 + 342 = **1,223 of 1,223**,
and prints no line at all for a zero stored parameter, because none of its
sixteen walks had one. The perfect score is itself the proof that the hole
never fired there. The mend lives in the new probe rather than in the old
one, so the published measurement stays reproducible exactly as published.

### The arm with a high nibble: the shape travels, not only the size

Ten more walks on the same bench, the sixteen carrying `0xF4`, `0xE4` and
`0xF0` in turn while the seventeen carry zero, each reused walk against its
own all-value control, both tags for the first two values:

| the value | the unit section 80 reads | the store took | the accumulator reached |
|---|---|---|---|
| `0xF4` | `4 * (p & 0xF)` = 16, tick 0 only | `0xF4` | -576 for tag 1, **+576** for tag 2 |
| `0xE4` | `1 * (p & 0xF)` = 4, tick 0 only | `0xE4` | -144, **+144** |
| `0xF0` | `4 * 0` = 0, tick 0 only | `0xF0` | 0, one value in 56 rows |

The store takes the **raw byte**, high nibble and all -- `0xF4`, not 4 --
so the nibble that decides the gate's shape is in the store, and a reused
row reads it back whole. The two magnitudes stand exactly 4 apart, 576
against 144, which is `4 * (p & 0xF)` against `1 * (p & 0xF)` and nothing
else.

Scored the same four ways over the ten walks: relation A, the step,
**14,000 of 14,000**. Relation B, the increment, **4,770 of 4,770** mended
-- 2,984 by the unmended scorer, which now rejects the two `0xF0` walks
entirely. Relation C, the row start: the value is stored **360 of 360**,
the store is reused **195 of 195**, the store reads zero where the note
start cleared it **5 of 5**, which is 560 row starts and every one
predicted. Relation D, each reused walk against its control: **224 of 224**
rows over the four pairs whose unit is non-zero.

### Relation E: two increments a row, and the four exceptions named

Section 80 established that the `0xEx` and `0xFx` branches fire **twice a
row** -- the row-start applier and the per-tick handler both reach the
worker with the tick at 0, and both apply. This bench measures it on a new
denominator and finds the same thing, and finds it on the **reused** rows
too, where the applier passes a zero and the worker takes the other arm.
The applier applies either way.

Counted row by row over the eight walks whose unit is non-zero:

| the row | increments |
|---|---|
| row 8, the first logged, whose row start happened before the walk | **0** |
| a row carrying a note start -- 19, 33 and 51 | **1**, the reset swallowing one |
| every other row whose store holds a live unit | **2** |

**448 of 448** rows. And the contrast with a plain parameter is total: on
the same bench `0x04` gives **4, 5 or 6** increments a row -- the row's own
tick count, six or seven -- and never 2. The high nibble does not scale the
slide, it changes when the slide happens, and it does that from the store
as readily as from the stream.

### The zero unit is not an empty store

`0xF0` separates two things that look alike from outside the channel. Its
store holds `0xF0`, which is **not** zero, so the reuse arm cannot be what
stops the accumulator; and the accumulator still takes exactly **one**
value, 0, across 56 rows, with **0** increments, in the all-value walk and
in the reused walk alike. The unit `4 * (p & 0xF)` is zero and that is the
whole of it.

This is also the value section 80 recorded as never tried, and the reason
it is worth a walk of its own: without it, "nothing moved" has two possible
causes and the measurement cannot tell them apart.

Its own pair is the one relation D cannot score. The reused walk agrees
with its control on all **56** rows, but only because neither ever moves,
and the predictor has nothing to separate a convergence from a pair of
still accumulators. That is why relation D is reported over four pairs and
not five.

### Limits of this section

- One module, one pattern, one channel, 700 frames a walk. The bench is a
  patch of a shipped pattern, not a module authored for this.
- ~~One parameter, `0x04`. The reuse arm with a `0xFx` or `0xEx` value in
  the store -- where the unit changes shape as well as size -- is not
  measured. It is the same instruction either way, but that is read, not
  run.~~ **Run above**, in ten more walks at `0xF4`, `0xE4` and `0xF0`: the
  store takes the raw byte and the reused rows fire twice a row exactly as
  the stream-fed ones do.
- The high-nibble walks are still one module, one pattern, one channel.
  Relation E's four exceptions -- the first row logged and the three note
  rows -- are **named rather than independently measured**: a row that gave
  one increment for some other reason would be absorbed by the same rule.
- Three high-nibble values only, `0xF4`, `0xE4` and `0xF0`. `0xE0` was not
  tried; its unit is zero by the same arithmetic as `0xF0`'s, which is read
  and not run. `0xF0` itself is walked for tag 1 only, so tag 2's zero unit
  is unmeasured.
- The store's **width** is not exercised. `+0x88` is a word and a value
  byte is eight bits, so no reuse here has carried a parameter above
  `0xFF`.
- "The note start runs before the row's effect" rests on **8** row starts,
  all of them the same three note rows of this one channel.
- Relation D's note starts are the ones the applied bytes report, the same
  signature section 80's scorer uses; a note that left the first two
  applied bytes unchanged would be missed. The three rows are the same
  three in all seven walks, patched and not.
- The all-zero walks show the arm doing nothing, which is not the same as
  showing the shipped cartridge unaffected by it. No shipped triple has a
  zero value byte, so the arm cannot be reached at all without a patch.

## 87. The free test's bound: a third form of the end word

Section 31 reads the allocator's first pass as taking "a free channel: end
word `<= 2`, so finished, or gain 0, so silent". Section 83 measures the end
word going to exactly **0** when a pass finishes, and records the
disagreement as an open limit: whether anything ever leaves it at 1 or 2 is
not settled there.

Both are right. What neither had is the third writer.

### What the allocator actually tests

From the ROM, at `0x08137350`:

```
ldr  r0, [r4, #0x0c]     ; the end word
adds r1, r4, #0
adds r1, #0x90           ; the priority halfword
cmp  r0, #2
bhi  +4                  ; unsigned: skip unless end word <= 2
ldrh r0, [r1, #0]
orrs r0, r2              ; r2 = 0xFFFF
strh r0, [r1, #0]
ldr  r0, [r4, #0x18]     ; the gain
cmp  r0, #0
bne  +4
...                      ; the same OR
```

So the field is the one section 83 measures, the compare is **unsigned**,
and the two halves -- a finished end word and a silent gain -- mark the
same halfword independently.

### Three forms, not two

A scan of the driver from `0x08135000` to `0x08138220` finds 16 stores and
20 loads at `+0x0C`, and the ones that reach a **channel** record write one
of three shapes:

Each row names the storing instruction, with the instruction before it in
brackets, because that is the one that gives the value its shape:

| the writer | what it writes | below 4,096 |
|---|---|---|
| the note start `0x08137DB8`, the allocator `0x08137482`, the door `0x081375A8` (each after an `lsls #12`) | `length << 12` | only 0 |
| the mixer's loop step `0x0813709A` (after `ldr r0, [r4, #0x14]`) | `[channel + 0x14]`, itself `run << 12` or 0 | only 0 |
| the note start's stop `0x081380AE` (after `movs r0, #0`) | `0` | 0 |
| the allocator `0x081374CE` and the door `0x081375F6`, **flagged** (each after `lsls #1`, `subs #0x40`) | `(length << 1) - 0x40` | **1 and 2 live here** |

The first three are shifted left by twelve, so section 83 is right that
nothing can leave them between 1 and 4,095. The fourth is not shifted --
it is the arm selected by the record's compressed flag, the one section 47
proved has no decoder in this build -- and it is the one the bound fits.

### Which lengths reach the bound

`(length << 1) - 0x40`, compared unsigned against 2:

| the length | the end word | free? |
|---|---|---|
| 0 to 31 | wraps below zero, so very large unsigned | **no** |
| 32 | **0** | yes |
| 33 | **2** | yes |
| 34 and up | 4 and up | no |

So the bound's slack over "exactly 0" is a window **one value wide**: the
end word 2, from a sample of exactly 33 bytes. And **1 is reached by no
length and no writer at all** -- `2 * length - 64` is even.

### Measured, five arms

Sound 20 fired at gain 72 through the door the game uses, with two bytes of
its bank record changed per arm. The record's loop run is zeroed in every
arm, because sound 20 loops over its whole sample and the mixer's loop step
would otherwise replace the end word with `[channel + 0x14]` within a frame
-- which is section 83's step confirming itself, and which made the first
attempt at this read `10312 << 12` in three arms out of five.

| arm | flag | length | predicted | measured |
|---|---|---|---|---|
| as shipped | 0 | 10,312 | 42,237,952 | **42,237,952** |
| flagged, 33 bytes | 1 | 33 | **2** | **2** |
| flagged, 32 bytes | 1 | 32 | **0** | **0** |
| flagged | 1 | 10,312 | 20,560 | the pass had already finished |
| plain, 33 bytes | 0 | 33 | 135,168 | the pass had already finished |

The last two are not misses: 20,560 and 135,168 are five and thirty-three
samples, consumed inside the first frame, so a host that samples once a
frame cannot see them. The three arms whose end word is large or tiny
enough to persist read exactly what the arithmetic says.

### And an end word of 2 leaves the voice stuck

With the end word at 2, the channel sat at cursor **0** on every one of 204
frames, carrying the id and a gain of 72, neither advancing nor being
retired. The samples remaining round to none, so the mixer never moves it,
and nothing resets it. That is what the bound is for: `<= 2` is the set of
end words that leave a voice occupying a channel it will never finish, and
pass 1 is what reclaims them.

### Pass 1's predicate, scored

Four calls to the allocator sixty frames apart, in three arms -- as
shipped, flagged with 33 bytes, flagged with 32 -- with sound 20 asked for
first and sound 21 for the three later calls, so that where it lands is
visible in the channel's own id. Predicted from the state of the four
effect channels on the frame before each call: **the lowest-numbered
channel whose end word is at or below 2 or whose gain is zero**.

**12 of 12** calls landed on the predicted channel. Split by which half of
the predicate decided it:

| decided by | calls | |
|---|---|---|
| both halves -- a channel that had never sounded | 9 | 9 exact |
| the end word **alone**, end word 0 with gain 72 | 2 | 2 exact |
| the end word **alone**, end word **2** with gain 72 | 1 | 1 exact |

The three end-word-only calls are exactly what section 31 said was
untested. One of the two with an end word of 0 happens at frame 1820 in
the **as shipped** arm, with no flag and no length change: a voice whose
sound genuinely finished, reclaimed by the end-word half alone while its
gain was still 72. And the arms alternate between channels 8 and 9 as each
voice finishes, which the predicate gets right call for call.

> My own first scoring of this run read 4 of 9, because I scored the
> narrative I expected -- "the stuck arm reuses channel 8 every time" --
> instead of the predicate the instructions state. The machine was right
> on all twelve. The lesson is in the card.

### Limits of this section

- The window is reachable only by patch. All thirty bank records carry flag
  **0** (section 47), and no instrument record in the first 256 has a
  length between 1 and 33, so no shipped record can land in it. The four
  bank records of length 1 (ids 0, 17, 18 and 19) wrap below zero on the
  flagged arm and read as **not** free.
- The priority halfword at `+0x90` was never caught holding `-1`. It is
  ORed and consumed inside one call, below a once-a-frame sample, so the
  observable scored here is which channel the next allocation lands on, not
  the mark itself.
- The flagged arm still has no decoder (section 47), so a 33-byte "stuck"
  voice is a state the engine can hold, not a sound it can play.
- ~~Twelve calls, three arms, four effect channels, one sound pair and one
  gain. Priorities were not varied, so passes 2 and 3 are not exercised
  here any more than they were in section 31.~~ **Pass 3 is exercised in
  section 88**, at four priorities and with the discard patched out, where
  it serves the ask on 11 of 11 arms. Pass 2's own choice among several
  lower-priority channels is still unvaried.
- The scan covers `0x08135000` to `0x08138220` and the pointer-walk form
  `adds rX, #0x0C`; a store through a register offset, which no site in
  that range uses for this field, would be invisible to it.

## 88. Pass 3, with the discard patched out

Section 31 predicted that four one-shots at one priority followed by an ask
at a lower one would be served by the allocator's third pass -- the channel
furthest along -- measured a **refusal**, and then re-read the code and
found why: the loop leaves `r5` at the channel total and the compare at
`0x08137442` is against that same total, so the choice is thrown away. It
left as a limit that **nothing was patched to confirm the pass would
otherwise work**. This section patches it.

### The two numbers are both 12

The loop and the compare read their bound from the same place. At
`0x081373E2` the literal `0x0B9C` is turned into `0x0B94` by a `subs
r1, #8`, so the loop runs from `[player + 0x0B94]`, the first effect
channel, to `[player + 0x0B9C]`, the channel total; and at `0x0813743C` the
compare loads `0x0B9C` again. On the machine those are **8** and **12**, so
the loop covers channels 8 to 11 and leaves `r5` at **12**, which is what
`[player + 0x0B9C]` holds. `cmp r5, r0` matches, `bne` is not taken, and
`b 0x08137314` returns -1.

> `[player + 0x0B98]` is 4, the live effect channels; `[player + 0x0B9C]`
> is 12, all of them, music included. The pass is bounded by the total and
> compared against the total.

### One byte

`0x08137444` holds `0xD100`, a `bne` to the success path four bytes on.
`0xE000` is an unconditional branch to the same address, so the high byte
goes from `0xD1` to `0xE0` and nothing else in the cartridge changes.

### Eleven arms

Four asks of sound 3 ten frames apart -- 11,120 bytes at 10,512 Hz, which
does not loop and is still playing fifty frames later -- then a fifth ask
of sound 4 twenty frames after the last, so that where it lands is visible
in the channel's own id.

| arm | patched | asked | predicted | measured |
|---|---|---|---|---|
| section 31's own case | no | 100 then 50 | refused | **refused** |
| the same | **yes** | 100 then 50 | takes channel 8, the furthest along | **channel 8** |
| sound 29, which loops | yes | 100 then 50 | refused: `+0x14` is non-zero | **refused** |
| all at `0x7FFF` | yes | `0x7FFF` twice | refused: the lock is skipped by name | **refused** |
| pass 2's case | yes | 100 then 200 | takes channel 8 | **channel 8** |
| pass 2's case | no | 100 then 200 | takes channel 8 | **channel 8** |
| channel 8 locked | yes | `0x7FFF`, 100, 100, 100 then 50 | channel 9, the furthest unlocked | **channel 9** |
| the same | no | | refused | **refused** |
| cursors reversed from the host | yes | 100 then 50 | **channel 11** | **channel 11** |
| cursors left as the engine had them | yes | 100 then 50 | channel 8 | **channel 8** |
| cursors reversed | no | 100 then 50 | refused | **refused** |

**11 of 11.** So the pass is not merely unreachable, it is **complete**: it
computes a victim, honours both of its filters, and the only thing wrong
with it is the compare that discards the answer.

### It chooses by position, and the proof needed a poke

In every arm but one the four asks were made in channel order, so the
cursors fall as the channel number rises and the furthest-along channel is
always the lowest-numbered. "The greatest position" and "the first
unlocked" predict the same channel there, and no run of that shape can
separate them.

Rewriting the four cursors from the host on the frame before the fifth ask,
ascending in channel order, separates them. Channel 11 becomes the furthest
along while channel 8 stays the lowest, and the patched pass took **channel
11**:

| channel | the engine's cursor | rewritten | after two more frames |
|---|---|---|---|
| 8 | 35,323,904 | 13,697,024 | 14,417,920 |
| 9 | 28,114,944 | 20,905,984 | 21,626,880 |
| 10 | 20,905,984 | 28,114,944 | 28,835,840 |
| 11 | 13,697,024 | 35,323,904 | 36,044,800 |

Which matches the loop's own arithmetic at `0x08137414`: `ldr r0, [r4, #4]`
is the cursor, `cmp r0, r6` against the best so far, and `bls` skips unless
it is **strictly** greater -- so the first of equal positions wins, and the
greatest position wins outright. The third arm is what makes the poke
honest: with the same rewritten cursors and no patch, the ask was still
**refused**, so it is the patched branch and not the poke that serves it.

### Limits of this section

- This is a **modified** engine. What is shown is that pass 3 would work if
  the compare were not there, not that any build of this cartridge does it.
  One byte was changed and the shipped behaviour is the refusal.
- The cursor rewrite is a host write into emulator RAM, outside anything
  the engine would do, and it is the only measurement here that depends on
  one. The two arms that did not use it agree with it.
- Eleven arms, one gain (72), one pair of sounds, four priorities (50, 100,
  200 and `0x7FFF`), and the asks always ten frames apart. Pass 2's own
  choice among several lower-priority channels is not varied here any more
  than in section 31.
- Whether the compare is a transcription slip or a deliberate disabling is
  not knowable from the bytes. It is reported as what it does.
- All of it is mGBA, at particular frames.

## 89. Two tables, not one: the engine implements thirteen effects

Section 40 measured module 8 and wrote: "it is also the only module in the
cartridge whose patterns break early. All five break at row 47, so it
renders **240** rows where `order * 64 + row` expects 320, **and the engine
agrees with the break**: it plays rows 0..47 of each of the five orders."

Section 77 read the dispatcher and wrote the opposite: "This driver
implements MOD effects 0 to 6 and `0x0A`, and nothing else. [...] Which is
why module 8's three triples of tag 13 -- MOD's **pattern break** -- do
nothing."

Both cannot be true, and the measurement wins. The reading was wrong, and
it was wrong for a reason worth having: **the engine has two dispatch
tables of different sizes, and section 77 reasoned from the smaller one.**

### The per-tick table is bounded at ten; the row-start table is not

| | where | entries | the tag it stops at |
|---|---|---|---|
| the per-tick handler | `0x08137A38` | **11** | `cmp r0, #0xa` at `0x08137A22`, then `bls`; anything higher branches to `0x08137BB6` |
| the row-start applier | `0x08137F0C` | **16** | nothing: every tag 0 to 15 has an entry |

And the sixteen entries are not padding. Tags 11 to 15 point at five
**distinct** addresses, while 7, 8 and 9 share one:

| tag | the row-start applier | |
|---|---|---|
| 7, 8, 9 | `0x081381CE` | the tail every applier read here ends by branching to, so they add nothing of their own |
| 11 | `0x0813809E` | |
| 12 | `0x081380DA` | |
| 13 | `0x081380DE` | |
| 14 | `0x0813810C` | |
| 15 | `0x08138178` | |

### What three of them do

**Tag 13, the pattern break**, at `0x081380DE` -- and it is MOD's, to the
field:

```
r2 = [player]
if byte [player + 0x4C] != 0: nothing     ; one break a row
[player + 0x40] = value                   ; the row becomes the value
[player + 0x44] += 1                      ; the order index advances
if [player + 0x44] >= [[player] + 0x34]:  ; past the order list's length
    [player + 0x44] = 0                   ; wrap
byte [player + 0x4C] = 1                  ; and mark it done
```

`+0x40` and `+0x44` are the row and order fields section 23 reads every
frame. **Tag 12, the volume**, is one instruction -- `str r6, [r5, #0x18]`,
the channel's gain, which is MOD's `Cxx` exactly. **Tag 11, the position
jump**, sets `[player + 0x44]` to the value less one and reloads the row
from `[player + 0x08]`, with a branch through `0x08136A48` when a byte at
`[player + 0x54]` is set.

> The design is right and the reading was hasty. A position jump, a volume,
> a pattern break, an extended command and a speed **are once-a-row
> effects**: they have nothing to do on tick 1. Having no per-tick handler
> is what they should look like, and the bound of ten is the engine saying
> so rather than the engine lacking them.

So the engine implements **thirteen** of MOD's sixteen effects at the row
start -- 0 to 6 and 10 to 15 -- and **eight** per tick -- 0 to 6 and 10.
Only 7, 8 and 9, MOD's tremolo, pan and sample offset, are absent from
both.

### What this settles, and what it vindicates

- **Section 77's "and nothing else" is wrong** and is struck there.
- **Section 40's measurement was right**, and so is the renderer: its five
  breaks on module 8 are the engine's own. `render_audio.py` implements
  tags 1, 2, 3, 4, 10, 11, 12, 13 and 15, and every one of those nine is a
  tag the engine implements at the row start.
- The renderer does **not** implement tags 0 and 14, which the engine does.
  Tag 14 never appears in the cartridge. Tag 0 appears **213** times and
  carries value 0 on every one of them, which section 81 showed is a
  no-op -- so both omissions are inert here, and both are now on the
  record rather than unnoticed.
- Re-rendered to check the arithmetic: module 8 lays **240** rows with the
  break and **320** without it, which is `5 * 64`, and the same **13**
  notes either way. Every break leaves only empty rows behind it -- the
  renderer's own check verifies that -- so the difference is 80 rows of
  silence and not one note.

### An open item that had closed sixty-five sections earlier

While auditing the open list for this, one item turned out to be describing
a renderer that no longer exists: "Module 7 asks for a note on a channel
before any instrument has been set on it, twelve times. Those notes are
skipped rather than guessed at."

Section 24 closed that: reading a note's instrument from the low seven bits
whether or not bit 7 is set took module 7 from 828 triggered notes to 840
and left it skipping none. Re-rendered now, module 7 reports **840
triggered, 0 skipped for no sample, 0 for no measured step**. The item is
struck, and `render_audio.py`'s own check gains the assertion that would
have caught it.

### Limits of this section

- The three appliers are **read**, not run. What is measured at runtime is
  the pattern break's effect on module 8's rows, by section 40, and that
  measurement is a render keyed against a capture rather than a direct
  observation of `[player + 0x40]` across a break.
- Tags 11, 12, 14 and 15 appear nowhere in the cartridge, so their appliers
  are read and never exercised. Tag 11's branch through `0x08136A48` is not
  followed here.
- The claim that `0x081381CE` is a shared tail rests on the three appliers
  read in this section plus tags 7, 8 and 9 pointing straight at it. Tag
  1's applier, read in section 80, ends elsewhere, so "every applier" is
  not established.
- The renderer's omission of tag 0 is inert **because** all 213 shipped
  triples carry value 0 (section 81). A patched cartridge with a non-zero
  tag-0 value would diverge, and section 81 measured what the engine does
  with one.

## 90. Two clocks: the row's remainder goes nowhere

Section 39 read the row's length off the player -- `[player + 0x1C]` is
`(tempo * 50) / 125` and `[player + 0x24]` is `(speed * rate) /
[player + 0x1C]`, both truncating -- and left a limit: the renderer divides
that row by the speed and puts the remainder, at most `speed - 1` samples,
on the row's last tick, and **where the engine puts it is not measured**.

It puts it nowhere. There are two clocks.

### Found by shape, not by reading

A countdown has a shape nothing else in the player has: it falls by the
mixer's chunk on most frames and jumps back up when it crosses. Scoring
every one of the player's first 48 words on how often it falls and how
often it rises, over 300 frames of a race, picks out two:

| | reloaded from | module 7's value |
|---|---|---|
| `[player + 0x20]` | `[player + 0x24]`, the row in samples | 1,371 |
| `[player + 0x2C]` | `[player + 0x30]`, the tick in samples | 457 |

`[player + 0x30]` is the field section 39 never had. For the race it is
exactly `1371 / 3`, which is why that module gave no sign of the problem.

### Both carry their overshoot

At a crossing the clock does not reload its period: it reloads **the period
less the overshoot**. Module 8's row clock reads 58 and then 1,196, where
its period is 1,314 and the frame produced 176 samples -- and
`1314 - (176 - 58)` is 1,196. Module 6's tick clock reads 116 and then
202 on a period of 262: `262 - (176 - 116)`.

That is a phase accumulator, and it gives a law that needs nothing from
outside the player. Both clocks are driven by the same samples, so taking
the frame's advance from the row clock -- whose period always exceeds a
frame's output -- the tick clock must satisfy

```
(tick before - tick after - advance) mod the tick's period == 0
```

**10,791 of 10,791** frame pairs, over all nine modules asked for at the
menu's request literal, 1,200 frames each. And the control is a perfect
zero: a clock that reset to its period on crossing instead of carrying
would fit **0 of 7,645** crossings.

The advance itself is the mixer's own output, with no parameter fitted:
**176.00** samples a frame on the eight modules at 10,512 Hz and
**352.00** on module 7 at 21,024, against `rate / 59.7275` -- 0.00 per cent
on all nine.

### So the remainder slides the tick grid, one row at a time

The row resets the tick **index** but not the tick **clock**. So the tick
grid slides against the row grid by exactly the remainder every row, and
the phase at each row turn steps by `-(row mod speed)`:

| module | row | tick | remainder | the phase's step a row | row turns |
|---|---|---|---|---|---|
| 8 | 1,314 | 219 | **0** | **0** | 160 of 160 |
| 0 | 1,261 | 210 | **1** | **209** = -1 mod 210 | 167 of 167 |
| 6 | 1,576 | 262 | **4** | **258** = -4 mod 262 | 133 of 133 |

**460 of 460** row turns, three modules, three different remainders.

~~What that looks like inside a row is an extra tick index. Where the row
divides exactly a row holds exactly `speed` of them, on **108 of 108**
whole rows of modules 7 and 8; where it does not, some rows hold
`speed + 1` and module 6 has one that holds `speed + 2`. The counts are not
ordered by the remainder's size, which is the drift and not noise. This
also explains something section 80 recorded as a curiosity: "the tick runs
0 to 6 against module 1's speed of 6". Seven indices for a speed of six is
the extra tick, and its length is the remainder -- one sample.~~

**All of that is wrong, and section 91 replaces it.** The counts were
keyed on the row index, which is not unique over a 1,200-frame walk, so
each key merged several rows; re-keyed, the clean half is **467 of 467**
rows holding exactly `speed` indices where the row divides, and the rest is
sampling spread. And the range 0 to `speed` is the **normal** one: the gate
at `[player + 0x3A]` is reset to 0 at the row and advanced on each
crossing, so `speed` crossings take it from 0 to `speed`. Section 80's
curiosity is the reset value plus six crossings, not the remainder.

### What the renderer did instead, until section 106

`render_audio.py` kept the row exact and lengthened its last tick by the
remainder. So its tick boundaries agree with the engine's at every row
boundary and differ inside the row by up to `speed - 1` samples, and it
never starts the further tick the engine starts. For module 6 that is the
engine's seventh tick of 4 samples against a sixth tick lengthened by 4.

~~Whether implementing the two clocks moves the renderer's agreement is not
settled here; section 41's residual is a mean of 0.34 of 127 over the nine
modules, and the tick grid is one of several things inside it.~~
**Settled in section 91, and it is not**: the engine applies `row / tick`
effect steps a row against the renderer's `speed`, which on module 1 is
6.0040 against 6 -- one gain unit of 64 every 250 rows. That cannot be
inside a residual of 0.34 of 127.

### Limits of this section

- ~~The clocks are measured, not read. Which instructions reload `+0x20` and
  `+0x2C` was not disassembled: the law is scored on their values, and a
  routine that produced the same values another way would not be told
  apart.~~ **They are read since**: the mixer reloads each of them when it reaches 0 (`rowCountdown`
  from `rowLength`, `tickCountdown` from `tickLength`), and takes from both the samples it mixed
  (`src/game/asm/mixer_mix_music.s`).
- Module 2 is the only module whose tick period, 164, is **shorter** than
  a frame's 176 samples, so its clock can cross twice between two samples.
  The first scoring of this used a modulo on each clock separately and read
  0 of 1,199 on module 2 for that reason alone; the law here takes the
  advance from the row clock, which never crosses twice.
- One walk per module, 1,200 frames, sampled once a frame. A clock that
  misbehaved for fewer than 176 samples between two samples of mine would
  be invisible.
- The phase step is measured on three modules, one of each remainder
  present, not on all nine.
- The fraction of rows holding an extra tick index is reported as measured
  and not predicted: the drift explains its order of magnitude, and a
  once-a-frame sample of a window as short as one sample does not pin it.

## 91. The tick gate, and three numbers section 90 got wrong

Section 90's two clocks are right, and so is what was scored on their
values: the carry at **10,791 of 10,791** frame pairs against **0 of
7,645** for a resetting clock, the advance at 176.00 and 352.00 samples a
frame, and the phase stepping by `-(row mod speed)` on **460 of 460** row
turns. What it built on top of those is wrong in three places, and the next
thing it suggested does not follow.

### The per-row counts were keyed on the row alone

Section 90 counted the tick indices a row holds by filing every frame under
`[player + 0x40]`. Over 1,200 frames that index cycles -- module 0's
pattern is 64 rows and the walk covers 167 of them -- so **each key merged
several different rows** and the sets it reported are unions of passes, not
rows.

Re-keyed by consecutive frames carrying one row value, which identifies a
row instance without needing the order index:

| module | remainder | rows | indices a row, re-counted | section 90 said |
|---|---|---|---|---|
| 7 | 0 | 307 | **3 on 307** | 3 on 62 |
| 8 | 0 | 160 | **6 on 160** | 6 on 46 |
| 0, 3, 4, 5 | 1 | 167 | 6 on 139, 7 on 28 | 6 on 4, 7 on 58 |
| 1 | 1 | 139 | 5 on 7, 6 on 82, 7 on 50 | 6 on 13, 7 on 49 |
| 2 | 1 | 213 | 5 on 86, 6 on 127, **7 on none** | 6 on 9, 7 on 53 |
| 6 | 4 | 133 | 5 on 2, 6 on 83, 7 on 48 | 6 on 30, 7 on 31, 8 on 1 |

The clean half survives and is bigger than reported: where the row divides
exactly, a row holds exactly `speed` indices on **467 of 467** rows, not
108 of 108. The other half does not survive at all -- the spread of 5, 6
and 7 is what a once-a-frame sample does to six crossings whose period is
within a frame's reach, and module 2, whose tick of 164 is shorter than a
frame, never shows 7 at all.

### The range 0 to speed is normal, not a remainder

Section 90 read "the tick runs 0 to 6 against module 1's speed of 6" --
section 80's curiosity -- as the extra tick the remainder starts. It is
not. The gate at `[player + 0x3A]`, which section 77 found the effects
testing, is the tick index: **reset to 0 at the row and advanced on every
crossing of the tick clock**, so `speed` crossings take it from 0 to
`speed`. Seven values for a speed of six is the reset value plus six
crossings, and it has nothing to do with the remainder.

Module 1's forced pattern, 700 frames, reading the gate every frame: it
runs `[0, 1, 2, 3, 4, 5, 6]` and the frames fall `{0: 67, 1: 80, 2: 77,
3: 80, 4: 77, 5: 81, 6: 12}` -- the twelve at 6 being the tail of each row.

### What the gate actually gates, measured

Tag 10 at value 1 takes the gain down one unit per crossing, **except the
crossing that takes the gate from 0 to 1**:

| what the pair held | frames | the gain fell |
|---|---|---|
| a crossing, the gate 0 -> 1 | **16** | **0** -- one per row instance |
| a crossing, the gate n -> n+1 for n >= 1 | 72 | 1 each |
| a crossing, the gate 5 -> 6 | 8 of those 72 | 1 each |
| no crossing | 36 | 0 |

**124 of 125** frame pairs. The one miss is a pair holding one crossing
with the gate reading 3 before and after and no fall, which is a crossing
that straddled the sample; it is named rather than absorbed.

So a row has `speed` crossings and `speed - 1` applications -- which is
exactly what section 77 measured. ~~Nothing was being missed~~: the renderer
started its ticks again at each row, which section 106 corrects.

### And the suggestion does not follow

Section 90 closed by wondering whether implementing the two clocks would
move the renderer's agreement. It would not, and the size is now known.
The engine's crossings a row are `row / tick`, not `speed`: 6.0040 on
module 1 against 6. So the engine applies 5.0040 a row where a six-crossing
model applies 5, and the two drift apart by **one gain unit every 250
rows** on module 1 -- `tick / remainder` rows in general, which is 65 on
module 6, the worst of the nine.

Section 41's residual is a mean of 0.34 of 127 over 3,441 rows. A gain
error that needs 250 rows to reach one unit of 64 cannot be in it, and the
per-row peak comparison could not have decided it either way. It was still a
fault: 789 of module 1's samples, by one unit (section 106).

> A genuine `speed + 1`-th crossing does happen: counting crossings inside
> each sampled row window gave `{5: 40, 6: 14, 7: 1}`, and that single 7 is
> the one row in 250 the arithmetic predicts. It is the only one seen.

### Limits of this section

- The gate's law is measured on one module, one pattern, one effect and one
  value: tag 10 at value 1 on module 1's channel 1, 125 frame pairs. Tag
  10's other values and the other effects are not re-measured against the
  clock here.
- The one miss of 125 is explained by a crossing straddling a sample, which
  is consistent with every other pair but not shown independently.
- The seventh crossing is seen once. One sighting is not a measurement of
  its rate; the rate is arithmetic from the periods.
- The re-count of indices a row is still a once-a-frame sample, so the
  spread of 5, 6 and 7 on the remainder modules is reported as what the
  sampling gives and not as a property of the engine.
- Why the error happened is worth recording: the first key was the row
  index, which is not unique over a walk, and nothing in the result looked
  wrong -- 58 of 62 is a plausible-looking number. It was caught by
  dividing `1501 / 250` and finding 6.004 where the table implied about
  6.5.

## 92. The ask's gain, and pass 2's choice

Two limits carried since section 31 and repeated in sections 87 and 88:
every ask used gain **72** and no other, and pass 2's choice among several
channels of lower priority was never varied. Both close here, and the gain
turns out to be the more interesting of the two.

### The door does not look at the gain

The argument arrives in `r3`, moves to `ip` at `0x08137520`, is compared
against nothing, and lands at `0x081375B4`:

```
mov r0, ip
str r0, [r4, #0x18]     ; the gain
str r0, [r4, #0x1c]     ; and again
```

Two **word** stores of the argument as given. The door's three refusals --
`-2` for an id past the count, `-3` for a negative channel, `-4` for a
channel past the live count -- are all it checks, and none of them is about
the gain.

Measured by asking for sound 3 in a race, one gain an arm:

| asked | `+0x18` | `+0x1C` | the capture's peak |
|---|---|---|---|
| 0 | 0 | 0 | 7,680 |
| 1 | 1 | 1 | 7,680 |
| 16 | 16 | 16 | 7,680 |
| 64 | 64 | 64 | 13,440 |
| **72** | 72 | 72 | 14,592 |
| 100 | 100 | 100 | 18,048 |
| 127 | 127 | 127 | 22,272 |
| 140 | | | 24,192 |
| 150 | | | **24,576** |
| 200 | 200 | 200 | **24,576** |
| 255 | 255 | 255 | **24,576** |

**8 of 8** on the two fields, over 0 to 255. The tracker's own volume
column stops at 64 (section 12) and the shipped ask uses **72**, which the
engine takes without comment.

### And the output saturates between 140 and 150

24,576 is the rail section 26 measured. Gains 150, 160, 180, 200 and 255
all reach it and 140 does not, so for this sound in a race the extra gain
stops buying anything somewhere in between. The first three arms sit at
7,680 because that is the **music's** own peak in the window: at gains 0,
1 and 16 the effect's contribution never rises above it.

> The peak is not linear in the gain -- it is the maximum of a sum, not a
> sum of maxima -- so no slope is claimed from this table. What it bounds
> is where more gain stops mattering.

### Gain 0 silences the voice without stopping it, and gives the channel away

At gain 0 the cursor still took **64** distinct values, so the voice is
mixed and advances; it simply contributes nothing. That follows from
section 83's skip, which needs the end word **and** the gain to be zero.

The consequence is section 87's pass-1 rule, which frees a channel on
either the end word or a zero gain. Asked for at gain 0 and then asked
again sixty frames later for another sound, with three empty channels
available:

| | channel 8 | channels 9, 10, 11 |
|---|---|---|
| before the second ask | sound 3, end word 45,547,520, **gain 0** | empty |
| the second ask landed on | **channel 8** | |

Pass 1's predicate names channel 8, and that is where it went. **An ask at
gain 0 is an ask thrown away**: the channel is reclaimable the moment it is
granted.

### Pass 2 takes the first of lower priority, not the lowest

The loop at `0x081373C8` reads each channel's `+0x90`, compares it with the
priority asked, skips the channel when it is `bge`, and otherwise writes
the asked priority and leaves. So it takes the **lowest-numbered** channel
of strictly lower priority. Nothing in it ranks them.

Four asks at 200, 150, 100 and 50 fill channels 8 to 11 in that order, and
a fifth at **175** separates the two readings:

| | |
|---|---|
| channels of strictly lower priority | 9 (150), 10 (100), 11 (50) |
| "the first of them" says | **channel 9** |
| "the lowest priority" says | channel 11 |
| it landed on | **channel 9** |

So a sound of priority 175 displaces the 150 and leaves the 50 playing,
which is the opposite of what a priority scheme is usually for. With pass 3
discarded (section 88), the engine as shipped has no way to prefer the
least important voice.

### Limits of this section

- One sound, 3, and one race for the gain sweep. The rail is where **this**
  sample at **this** rate meets the music already playing; another sound or
  a quieter scene would saturate at a different gain.
- The peak is a capture maximum over 160 frames, so a single louder frame
  outside the window would move it. The three arms at 7,680 are read as
  the music's peak because that is what sections 26 and 77 measured it to
  be, not because the effect was shown to contribute nothing.
- `+0x1C` is written the same value and never read in this section. What
  reads it is not established here.
- Pass 2 is separated on **one** arrangement of four priorities and one
  asked value. A rule that happened to agree with "the first of lower
  priority" on 200, 150, 100, 50 and 175 but not elsewhere would not be
  told apart.
- Gain 0's consequence is measured once, with three empty channels
  available, which is the case that makes it visible. Whether the engine
  would prefer the gain-0 channel over an empty one with a different
  channel order is not tested: pass 1 scans in order, and channel 8 came
  first anyway.

## 93. The rate override, which pitches an effect

The door's second argument has been named since section 30 and untried
ever since; section 92 left it as the last of that family. It is a rate
override, and it works.

### What the door does with it

`r1` goes to `r6` at `0x0813751C`. At `0x08137592` the engine keeps it when
it is non-zero and otherwise loads the record's own rate from `+0x10`:

```
cmp r6, #0 ; bne +2 ; ldr r6, [r5, #0x10]
```

and the step then comes from section 79's law, instruction for instruction:

```
0x081375D8   lsls r0, r6, #0xc      ; the rate << 12
0x081375DA   ldr  r1, [r3, #0x48]   ; the engine's mixing rate
0x081375DC   bl   0x08141300        ; the divider
0x081375E0   str  r0, [r4, #8]      ; the step
```

So the prediction is exact for any override `R`: the channel's `+0x08`
holds `(R << 12) / [engine + 0x48]`, and that divisor is 21,024 in a race.

### Measured, eight arms

Sound 3 asked for in a race, one override an arm. The shared trampoline
passes `movs r1, #0`, which cannot carry a sixteen-bit rate, so two of its
halfwords were rewritten -- the rate comes from the table's own halfword
and the channel argument becomes a literal 0 -- with both old values
asserted first.

| asked | the rate used | the step predicted | measured | the cursor's values |
|---|---|---|---|---|
| **0** | 10,512, the record's | 2,048 | **2,048** | 64 |
| 1 | 1 | **0** | **0** | **1** |
| 1,000 | 1,000 | 194 | **194** | 124 |
| 5,000 | 5,000 | 974 | **974** | 124 |
| 10,512 | 10,512 | 2,048 | **2,048** | 64 |
| 21,024 | 21,024 | 4,096 | **4,096** | 32 |
| 42,048 | 42,048 | 8,192 | **8,192** | 16 |
| 65,535 | 65,535 | 12,767 | **12,767** | 11 |

**8 of 8.** The control is inside the table: an override of 0 and an
override of 10,512 are the record's own rate by two different routes, and
both give 2,048.

### The voice's life follows, which is the second observable

The cursor's distinct values are the frames the voice advanced, and they
are `length / rate` seconds of them. Sound 3 is 11,120 bytes:

| the rate | `length / rate * 59.7275` | its ceiling | the cursor took |
|---|---|---|---|
| 10,512 | 63.2 | 64 | **64** |
| 21,024 | 31.6 | 32 | **32** |
| 42,048 | 15.8 | 16 | **16** |
| 65,535 | 10.1 | 11 | **11** |

**5 of 5** counting the override-0 arm, which gives 10,512 by the other
route. The 1,000 and 5,000 arms want 665 and 133 frames and the window
holds 124, so they are capped by it and not scored.

> So the override is a working pitch control for the sound-effect side:
> twice the rate is an octave up and half the length. Nothing in the
> cartridge uses it -- the game never asks for an effect at all (sections
> 25, 29 and 30) -- but the door grants it.

### A rate of 1 is a stuck voice through the front door

`(1 << 12) / 21024` truncates to **0**, and a step of 0 never advances the
cursor: it took **one** value across 160 frames. The channel is granted,
carries the id and a gain of 72, and will not finish.

Section 87 reached that state by patching a bank record's length and flag.
This reaches it with a legal argument to the entry the game itself uses,
which makes it the cheaper demonstration of the same hazard -- and section
87's pass 1 cannot reclaim this one, because its end word is `11120 << 12`
and its gain is 72.

### Limits of this section

- One sound, 3, and one race, so the divisor is 21,024 throughout. The
  same override at the menus' 10,512 would halve every step, which is
  section 39's law and is not re-measured here.
- Seven distinct rates, all below 65,536 because the argument is read as a
  halfword by the trampoline. What the door does with a rate above that is
  untested; `r1` is a word and `lsls #12` would overflow a 32-bit product
  at about 1,048,576.
- The step is read off the channel, not heard. That the pitch moves is an
  inference from the step and the life, both measured, and from section
  79's law relating them -- not from a capture compared against a tone.
- The trampoline rewrite gives up the channel argument, so every arm fired
  on relative channel 0 and the allocator chose the rest. Section 86's
  harness note applies: the door's third argument is a **relative**
  channel bounded by four.
- The life is the ceiling of a frame count, and the two slow arms are
  capped by a 160-frame window rather than measured.

## 94. A module written from nothing, and the engine plays it

Section 46 authored module 3's note column and had the engine play what it
wrote. The limit that survived it was that the authored module was a
**patch** of a shipped one. This writes a whole one: every byte of the
1,616-byte header and of the pattern block is chosen here.

### What had to be true first, and who had already established it

A generator cannot leave a field to chance, so two facts had to hold. Both
were already in the project, and finding that out is part of the record:

**`+0x138` is the pattern count** -- section 10 says so, 9 of 9 modules,
and `decode_modules.py`'s own check has been asserting it. I re-derived it
from a header survey before looking, which was wasted work; what this
section adds is not the field but the use of it.

**Every other non-zero header word falls in a field the decoder names.**
That part is new here: over all 404 words of all nine headers, `+0x138` is
the only unnamed one that is ever non-zero. So zero is the shipped value
for everything else, and writing zeros is measured rather than hoped.

**Span 1 of a channel block is empty everywhere** -- also already
asserted by `decode_modules.py`'s check, block by block. Across every block
of every module the five spans give 34, **1**, 23, 7 and 4 distinct
lengths, and span 1's single length is **0**. Section 13 read streams 0, 2
and 3 and left span 1 unexplained; it is unexplained still, and it is never
used, so writing nothing there rests on the tool's own check.

### The module

One channel, 16 rows, mode 0, tempo 125, speed 6, one pattern, one order
entry, instrument 88 -- which module 8 plays itself, so the sample exists
and does not loop. Eight two-row notes on rising tags 24 to 31, each with
bit 7 set.

Written over module 8's slot, the smallest at 1,816 bytes, and the module
comes to **1,668**: the header plus a 52-byte block whose five end words
are 25, 25, 28, 32, 32 and whose spans are the note triples, nothing, one
volume pair, one third-track triple and no padding.

### Round-tripped through the project's own decoder

A generator whose output its own reader does not recognise has not
understood the format, so this runs before anything is emulated:
**13 of 13**. The channels, rows, mode, tempo, speed, order list, pattern
count, patterns used and instrument list all read back as written, and each
of the three tracks covers exactly 16 rows -- which is section 13's
`161 of 161` law applied to data that did not exist an hour ago.

> One field reads differently and should: `closes` is False. The decoder
> compares a pattern's blocks against the span from its offset to the
> **next module's start**, and a module smaller than its slot cannot fill
> that. It is a property of the decoder's bound, not of the data.

### The engine plays it

The menu's request literal pointed at index 8, nothing else touched:

| | |
|---|---|
| the engine says it is playing | module **8**, as asked |
| the row took | **0 to 15**, all sixteen |
| the order took | **0** alone -- a one-pattern module looping on itself |
| the mixing rate | 10,512, module 8's own |

And the note column came out as written. The engine's applied byte is the
**note**, which section 40 read as `2 * tag + bit 7`: tags 24 to 31 with
bit 7 set give 49, 51, 53, 55, 57, 59, 61, 63, and those are the eight
values seen, each held for about 115 frames.

### The pitches are exactly where the law says

| the note | the tag | the step | the renderer's chain |
|---|---|---|---|
| 49 | 24 | 5,933 | **5,933** |
| 51 | 25 | 6,659 | **6,659** |
| 53 | 26 | 7,475 | **7,475** |
| 55 | 27 | 8,390 | **8,390** |
| 57 | 28 | 9,418 | **9,418** |
| 59 | 29 | 10,571 | **10,571** |
| 61 | 30 | 11,866 | **11,866** |
| 63 | 31 | 13,319 | **13,319** |

**8 of 8** against `render_audio.py`'s own chain, section 40's law. And the
control is the neighbouring instrument: predicting with 87 instead of the
88 that was written gives **0 of 8**, so the engine used the instrument the
authored byte named and not one next to it.

> The run is in tune. `13319 / 5933` is **2.2449** over fourteen semitones,
> and equal temperament gives **2.2449**. Nothing was fitted to make that
> happen: the tags were chosen by counting, and the step came off the
> channel.

### And a field named in passing

Authoring forces a question reading never had to ask: the note's value byte
carried **88** and the channel's `+0x40` read **87**. Written with 88, 89
and 74 in turn, the field read 87, 88 and 73 -- **3 of 3**. So the value
byte names the instrument **one-based** and `+0x40` holds the zero-based
index. For a sound effect the door writes its id straight through
(section 30), which is already zero-based, so the two paths agree about the
field and differ about the column.

### Limits of this section

- The module occupies a shipped module's slot. Nothing here adds a tenth
  module: the engine finds modules by a scan for the magic and is asked for
  one by index, and extending that is untouched.
- ~~Mode 0 only. The header has a mode field and this writes zero into it;
  whether declaring mode 1 there is enough to reach the engine's second
  mode is **not** tested, and sections 33 and 34's finding stands -- no
  store in the cartridge reaches it, 20,135 scanned.~~ **Tested in section
  95, and it is enough**: the same module generated with mode 1 puts
  `[player + 0x04]` and `[engine + 0x60]` at 1 and its steps on mode B's
  period path, 8 of 8. The loader copies the header's mode field, and
  section 34's scan could not have found that store.
- One channel, one pattern, one instrument, eight notes, no effects. The
  third track carries tag 0 at value 0, which section 81 showed does
  nothing, so the effect column is written but not exercised.
- Span 1 is written empty because it is empty everywhere, not because its
  purpose is known. A module needing it could not be authored from what is
  established here.
- The volume column is one pair at value 0, which the renderer reads as
  "leave the gain alone". What the engine does with a non-zero volume
  column in an authored module is not measured here.
- The pitches are read off the channel's step, not heard. The octave ratio
  is arithmetic on two measured steps.

## 95. The module selects the mode, and it was never a harness-only path

Section 34 wrote: "mode B is not a path the game declines to take; **there
is no code in this cartridge that could select it**." It rested on a scan
-- 20,135 stores across `0x08008000` to `0x08160000`, every `str` to
`+0x04` through the player pointer and every `str` to `+0x60` through the
engine pointer, none of which could reach the word.

That is wrong, and section 94's generator is what made it findable. A
module whose header declares mode **1** puts the engine in mode B, from
data alone.

### Measured first

The authored module of section 94, generated twice and differing in one
header word:

| the header declares | `[player + 0x04]` | `[engine + 0x60]` | the steps |
|---|---|---|---|
| mode 0 | 0 | 0 | 5,933 .. 13,319 |
| mode **1** | **1** | **1** | **1,535 .. 1,697** |

One value each across 300 frames. The engine is in mode B because the
module said so.

### And the store, once it was worth looking for

The module loader at `0x08136578`, in its tail:

```
0x081365FA   movs r7, #0x9e ; lsls r7, r7, #1   ; 0x13c, the rows
0x081365FE   adds r0, r3, r7 ; ldr r0, [r0]
0x08136602   str  r0, [r4, #8]
0x08136604   movs r1, #0xa0 ; lsls r1, r1, #1   ; 0x140, the mode
0x08136608   adds r0, r3, r1 ; ldr r0, [r0]
0x0813660C   str  r0, [r4, #4]                  ; the mode word
0x0813660E   str  r3, [r4]                      ; the module's base
0x08136610   movs r2, #0xca ; lsls r2, r2, #3   ; 0x650, the pattern data
0x08136616   str  r0, [r4, #0x50]
```

So the store is an ordinary `str r0, [r4, #4]`. Two things hid it:

- **the offsets are built by a shift.** 0x13C, 0x140 and 0x650 are all too
  large for a word load's five-bit immediate, so the loader makes each with
  `movs` and `lsls`. A scan for a field at `+0x140` finds nothing, which is
  section 82's lesson -- an offset scan cannot see an address computed --
  in a second form.
- **the player arrives in `r4` as an argument.** Section 34's scan asked
  for stores *through the player pointer*, meaning the routine had to load
  `0x030065DC` itself. The loader does not: it is handed the pointer. A
  scan keyed on how a pointer is obtained misses every routine that
  receives it.

### What is actually true

Mode B is **selectable from data**, by one word of a module's header, and
the engine's own loader does it. What no shipped module does is declare it:
all nine have **mode 0**, which is why the word is only ever 0 and why
section 34's other negative -- the initialiser memsets it and nothing
observed ever changes it -- is exactly right about the cartridge as it
ships.

> The distinction matters for anyone reusing this engine. "There is no code
> that could select it" says the capability needs patched code. "No shipped
> module declares it" says the capability needs one authored word -- and
> section 94's generator writes that word.

### Mode B's pitch, on data authored for mode A

Section 34's formula, scored on the authored module's eight notes:

```
period = periodtable[+0x44 + +0x46] + +0x5E + +0x54
step   = ((0x006C3E1D / (2 * period)) << 12) / [engine + 0x48]
```

| the note | `+0x44` | `+0x46` | the index | the period | the step | predicted |
|---|---|---|---|---|---|---|
| 49 | 48 | 49 | 97 | 900 | 1,535 | **1,535** |
| 51 | 48 | 51 | 99 | 888 | 1,556 | **1,556** |
| 53 | 48 | 53 | 101 | 874 | 1,581 | **1,581** |
| 55 | 48 | 55 | 103 | 862 | 1,603 | **1,603** |
| 57 | 48 | 57 | 105 | 850 | 1,625 | **1,625** |
| 59 | 48 | 59 | 107 | 838 | 1,648 | **1,648** |
| 61 | 48 | 61 | 109 | 826 | 1,673 | **1,673** |
| 63 | 48 | 63 | 111 | 814 | 1,697 | **1,697** |

**8 of 8**, with `+0x54` and `+0x5E` at zero throughout and every index
inside the 488-entry table.

And the interval is the rung. The eight notes span fourteen mode-A units,
which mode B reads as fourteen **eighths** of a semitone: the measured
ratio is `1697 / 1535` = **1.1055** against `2 ** (14 / 8 / 12)` =
**1.1064**, 0.08 per cent apart. Section 46 said the same thing the other
way round -- this cartridge's notes come out nearly two octaves low in mode
B -- and here it is on a module written for the purpose.

### Limits of this section

- One authored module, one channel, eight notes, one walk of 400 frames
  each way. The loader's store is read, and what is measured is its effect
  on the mode word and on the steps.
- `+0x54` and `+0x5E` were zero throughout, so the formula's two additive
  terms are carried rather than exercised. Section 34 exercised them.
- The module declares mode 1 and the engine stays in mode B for the whole
  walk. Switching mode mid-note is section 34's experiment, not repeated
  here.
- Nothing here says mode B is **useful** in this cartridge: a module
  authored for mode A and played in mode B is out of tune by design, and
  authoring a module whose notes are rungs is section 46's work, on a
  patched module rather than a generated one.
- The scan section 34 ran is not re-run. What is shown is one store it
  could not have found, not a recount of the 20,135.

## 96. The render's residual is not the observable, and module 3 is worse

> **Refuted in section 106.** The residual was the observable: the render of
> module 3 was the game's byte for byte. The reasoning below shows that the
> share of straddling frames does not predict the mean; it does not show that
> the straddling does not cause it. Its columns "within 1" and "off by more
> than 1" are section 41's "within 2".

Section 41 left the renderer's remaining disagreement "concentrated in
module 7 at 0.60, where a row is 3.9 frames and the engine's per-row peak
is the most contaminated by its neighbours". That explanation is **not
supported**, and the module it names is not the worst one. Both follow from
the numbers already recorded, with no new capture.

### The contamination is one data point

A frame carries `rate / 59.7275` samples and a row carries `row`, so the
share of a row's audio that falls in a frame straddling a row boundary is
the ratio of the two. Against the recorded per-row means:

| module | the straddling share | the mean residual |
|---|---|---|
| 6 | 11.2% | 0.14 |
| 1 | 11.7% | 0.26 |
| 8 | 13.4% | 0.16 |
| 0 | 14.0% | 0.21 |
| **3** | **14.0%** | **0.63** |
| 4 | 14.0% | 0.10 |
| 5 | 14.0% | 0.25 |
| 2 | 17.9% | 0.26 |
| **7** | **25.7%** | **0.60** |

Pearson's r is **+0.601** over the nine, which looks like support until
module 7 is removed: then it is **+0.164**. Module 7 is the extreme of both
columns, so it carries the whole correlation by itself, and module 3
refutes the explanation outright -- the same 14.0 per cent as modules 0, 4
and 5, and three times their residual.

### Module 3 is the worst module per row

| module | rows | within 1 | off by more than 1 | the mean |
|---|---|---|---|---|
| **3** | 355 | 319 | **10.1%** | **0.63** |
| 7 | 767 | 718 | 6.4% | 0.60 |
| 8 | 235 | 227 | 3.4% | 0.16 |
| 5 | 355 | 344 | 3.1% | 0.25 |
| 1 | 298 | 289 | 3.0% | 0.26 |
| 2 | 445 | 433 | 2.7% | 0.26 |
| 6 | 280 | 274 | 2.1% | 0.14 |
| 0 | 354 | 350 | 1.1% | 0.21 |
| 4 | 352 | 348 | 1.1% | 0.10 |

Section 41's word was "concentrated", and by total contribution it is
right: module 7's 767 rows at 0.60 give 460 against module 3's 224. But
per row module 3 is worse on both measures, and nothing in the project said
so.

### And no recorded property explains it

| against the mean residual | r |
|---|---|
| rows off by more than 1 | **+0.916** |
| the rows rendered | +0.642 |
| the channels | +0.616 |
| the notes triggered | +0.621 |
| the straddling share | +0.601 |
| the instruments named | +0.565 |
| the effects taken | +0.540 |
| the notes a row | +0.391 |

The first is circular -- the share of rows off by more than one unit is
nearly the quantity being explained. Every other sits between +0.39 and
+0.65, and every one of them is confounded the same way: module 7 is the
largest module in the cartridge on channels, rows, notes and effects at
once, so any of them correlates with any residual it happens to have.

### What the open question actually is

Modules 0, 3, 4 and 5 are **identical** in every timing property the
project records -- 2 channels, 64 rows, tempo 125, speed 6, 10,512 Hz, a
row of 1,261 samples, 14.0 per cent straddling -- and their residuals are
**0.21, 0.63, 0.10 and 0.25**, with 1.1, 10.1, 1.1 and 3.1 per cent of
rows off by more than a unit.

So whatever is left is in the **data**, not in the configuration and not in
the observable. That is a sharper question than section 41's and it is
where this section stops: the next measurement is a per-row comparison of
module 3 against module 0, two modules that differ only in what they play.

> This replaces a plausible explanation with a bounded ignorance, which is
> the better of the two. "The per-row peak is contaminated" would have sent
> the next session to a finer observable; the numbers say it would have
> found nothing.

### Limits of this section

- Everything here is arithmetic on numbers section 41 recorded, not a new
  capture. If those per-row means are wrong, so is this.
- Nine points. A correlation over nine modules, one of which is the
  extreme of every axis, cannot distinguish much, and that is the finding
  rather than a complaint about it.
- The straddling share is computed as one frame's samples over one row's,
  which assumes the capture's frames are evenly spaced against the row
  grid. Section 90's two clocks say the grids slide, so the share is an
  average and not a per-row property.
- Module 3's data was examined in section 106: many of its rows are loudest at
  their end, which the reading files under the next row.
- The `off by more than 1` column is derived from the recorded rows and
  within-1 counts, so it is not independent of the mean it is correlated
  against.

## 97. What this does not do

- Three of the nine effects -- 11, 12 and 15 -- never appear in this
  cartridge. They are implemented because the same sweep identified them,
  and nothing in this cartridge exercises them.
- ~~**The engine's second mode is read and entered, but no module exists for
  it** (sections 33 and 34). What is not shown is mode B playing data
  authored for it: this cartridge's notes are mode-A coordinates and come
  out nearly two octaves low.~~ **Authored in section 46**: module 3's
  channel 0 rewritten as a chromatic scale in rungs played **15 of 15**
  notes at the step mode B's own table holds, in the order written, with the
  octave measuring +1200.00 cents; which of its two paths produced each step
  was settled by repointing `[engine + 0x28]` at another rate's table, and
  the same bytes in mode A underflow the index and are **silent** on 13 of
  13. ~~What remains is that mode B is still **reached by writing one word
  from the harness**, because no store in the cartridge can reach it --
  20,135 scanned --~~ **Closed in section 95**: the module loader at
  `0x0813660C` copies the header's mode field into the mode word, so mode B
  is selectable from data and the nine shipped modules simply all declare
  mode 0 -- ~~and that the authored module is a patch of a shipped
  one rather than a module built from nothing.~~ **A whole module is written in section 94**: every byte of its header and pattern, round-tripped through the project's own decoder 13 of 13, played by the engine, and in tune on 8 of 8 notes against the renderer's chain. It declares mode 0, so the second mode is still reached only by the harness word.
- **The front end's draw was never observed** (sections 24 and 35), and the
  negative is now a sentinel that survived four walks rather than a byte
  that read 0. The draw itself is no longer a mystery -- it is a 256-entry
  table read by a cursor, enumerated in section 35 -- and all nine modules
  have been heard and checked against their renders by pointing the one
  literal at them. ~~What is still unobserved is the **game** asking for any
  module but 3 and 7.~~ **The game asks for them.** A race takes one of modules 0 to 6, drawn at
  random or named by the save (`raceMusic`, `src/game/race_open.c`; heard with
  `scripts/probe_race_song.py`), a beaten record asks for module 8 (`src/game/race_results.c`), and
  the menus for module 7.
- (Withdrawn by section 102.) The sound-effect side is read in sections 25, 29 and 30, and **the game
  never asks for any of it**, so nothing is missing from the render. The
  bank, the record and the channels are measured, and an effect was made to
  sound by asking from outside (section 30), but no shipped code path
  reaches it.
- ~~**The flag at `+0x14` is identified by its arithmetic, not decoded**
  (section 30). Forcing it to 1 takes the entry's other path -- end word
  `length * 2 - 0x40`, `+0x28` the source and `+0x2C` set to `-1` -- which
  reads as a four-bit sample with decoder state.~~ **Tested in section 47,
  and the decoder is not there**: `+0x7C`, where the entry copies the flag,
  has two writers in the cartridge and no reader; the sound region holds
  exactly two LZ77 streams and both are mixers; filling all five fields with
  garbage every frame leaves the capture **bit-identical**, while restoring
  only the end word's arithmetic makes the flagged run bit-identical to the
  unflagged one. The end word is the whole of the flag here. A compressed
  sample cannot be authored for this build, because nothing in it would
  decode one.
- **Every ask used gain 72 and no rate override** (sections 30 and 31). Four
  effects at once and the priority halfword at `+0x90` are now measured,
  ~~but other gains are not.~~ **Other gains are measured in section 92**:
  the door writes the argument to `+0x18` and `+0x1C` unclamped, 8 of 8
  over 0 to 255, and the capture reaches section 26's rail between 140 and
  150 for one sound in a race. ~~A rate override is still untried.~~ **Tried in section 93**: the override replaces the record's rate and the step follows section 79's law on 8 of 8 arms, with a rate of 1 giving a step of 0 and a voice that never advances. What sets
  `[engine + 0x1BC4]`, the cap of four, is read in section 34: the game
  passes it to the engine's initialiser.
- ~~**The capture residual of section 31 is unexplained.**~~ **Run down in
  section 36**, and it is two things: the output stage rails at a mixer
  byte of **64**, which 0.43 per cent of the four-effect bytes pass, and a
  floor of delivery jitter that **one extra turn of a two-instruction
  loop** reproduces. The candidate section 31 named -- the DMA reading the
  buffer the mixer is writing -- is refuted: the mixer fills the half of
  the ring that is not playing, on 119 of 119 frame pairs. What is still
  unidentified is the jitter's mechanism inside the emulator, and whether
  a console clips where this core does. The first is in the emulator's own code, not in the
  cartridge; only the second needs a console: [question Q2](../STATUS.md).
- **The renderer clamps at the buffer's own 127, not at the output's 64**
  (sections 26 and 36). For this cartridge the difference is unreachable --
  the music peaks at 36 -- but a render of four sound effects at gain 72
  would be louder than the machine, which clips 0.43 per cent of those
  bytes. The constants are recorded in `render_audio.py`; the render's
  behaviour is unchanged.
- **The allocator's third pass is dead** (section 31), so the engine as
  shipped cannot steal a channel from a lower-priority sound that is merely
  further along -- only from one of strictly lower priority. Measured by its
  refusal and explained by the compare at `0x08137442`; ~~nothing was
  patched to confirm the pass would otherwise work.~~ **Patched in section
  88**: one byte turns the discard into an unconditional branch, and the
  pass then serves the ask on **11 of 11** arms, honouring both of its
  filters and choosing by position -- shown by reversing the cursors from
  the host, where it took channel 11 instead of channel 8.
- ~~The `fine` field takes only four values in this cartridge -- 0, 16, 48
  and 112 -- so "sixteen units to a rung" is fitted to those, and nothing
  bounds it between them.~~ **Read in section 32**: the field enters the
  engine's own sixty-fourths of a semitone as `fine >> 1`, so one unit is a
  sixteenth of a rung and the field is linear, odd values truncating down.
  The rung model is exact for all 89 non-empty slots here and would differ
  for fourteen of the fifteen values in between. `semi` was swept as well:
  a unit moves the index by a whole 64, on 18 of 18 readings, so the index
  formula has no unswept term.
- ~~Module 7 asks for a note on a channel before any instrument has been
  set on it, twelve times. Those notes are skipped rather than guessed
  at.~~ **Closed in section 24 and only struck in section 89**, where the
  audit found it: reading the instrument from the low seven bits regardless
  of bit 7 took module 7 to **840** triggered notes and none skipped, and
  the renderer's check now asserts it.
- ~~**The volume curve is not a plain multiply** (section 27). The law
  `(sample * gain * 9) >> 12` is exact on all 57 points of the fine sweep
  and one unit high at four -- sample 127 at gains 4, 8, 12 and 40 -- and
  no divisor can fit both ends, so what the engine does at low gain with a
  full-scale sample is unread. The renderer uses the law, so it is one unit
  loud at those four combinations.~~ **Read in section 37**: the gain is
  scaled and truncated before it meets the sample, `(gain * 36) >> 6` and
  then `* sample >> 8`, which is why no divisor fitted, and the renderer
  now computes that instead. ~~What is still unread is **what sets
  `[engine + 0x1BAC]`**, the first of the three volumes, which held 36 in
  the menus and 32 in a race.~~ **Read in section 38**: one accessor at
  `0x081360ec` writes it, nine call sites call that accessor, and every one
  of them computes its argument from the music setting at `0x0300595c` --
  `min(8 * s, 63)` at a scene start and `min(9 * s, 63)` in the refresher,
  so 36 and 32 are one setting of 4 through two scalings. The setting is
  the low nibble of profile + `0x14e`.
- ~~**What steps the music setting down before a race is not identified**
  (section 38). The word counts 4, 3, 2, 1, 0 in eight-frame steps and the
  field follows at nine times each value, then it is restored to 4; but of
  the five stores in the cartridge that can reach the word, none steps by
  one, and the options screen whose row copies could have done it never ran
  -- its structure read all zeros throughout. A write through the pointer
  held in the data table at `0x0877c1fc` would be outside the scan's
  bounds.~~ **Read in section 43, and the premise was wrong**: nothing steps
  it. A front-end screen handler computes it as
  `(|[0x030057DC]| * [profile + 0x380]) >> 4` -- the screen's own fade
  counter times the setting it keeps saved -- and applies it with the
  refresher, which is why the field followed at nine times each value and
  why the steps are eight frames apart. The restore is that handler's other
  branch. Forcing the saved setting to 8 turned the sequence into 7, 6, 5,
  4, 3, 2, 1 with the restore writing 8. The five stores section 38
  enumerated were right to be the only ones that touch the word from the
  audio side; ~~what is still out of reach is what steps the **fade
  counter**, every one of whose 46 reachable stores sets it to ±16 or 0.~~ **the counter is stepped
  by `Game_RunFrame`**, two a frame towards 0 (`src/game/game_frame.c`).
- **An effect channel is scaled by `[engine + 0x1BB0]`, not by `0x1BAC`**
  (section 38), and that field is `8 *` the effects setting with **no
  clamp**, so at the top setting the effects run at 64 of 64 where the
  music is held to 63. The renderer renders modules, so it uses the music
  volume; an effect render would need the other field.
- ~~Module 7's render peaks at 35 of the mixer's 127 where the engine's own
  buffer reached 26 in the stretch driven. Whether the difference is the
  eight channels, the stretch, or the four misses above is not
  established.~~ **Run down in section 39, and the 26 was not a measurement
  of module 7**: the attract race hands the music back to module 3 after
  eleven seconds, so that window keyed two modules' rows together -- module
  3's two channels were sounding on channels 0 and 1 throughout -- and a
  race runs the music volume at 32 against the renderer's 36. Asked for in
  the menus instead, the engine's own buffer peaks at **35**. The check now
  covers all nine modules: the peaks agree exactly on seven, within one
  unit on the other two, and 3,098 of 3,397 rows agree within 2 of 127.
- **The renderer's row length was wrong for eight of the nine modules**
  (section 39), by up to 1.7 per cent, because the engine truncates twice:
  `(tempo * 50) // 125` and then `(speed * rate) //` that. It now computes
  the engine's row, which makes module 3's row the 119.96 ms the capture of
  section 4 measured exactly. ~~What is not measured is where the engine
  puts the row's remainder inside the row -- at most `speed - 1` samples.~~
  **Measured in section 90: nowhere.** The sequencer keeps two phase
  accumulators, the row at `[player + 0x20]` and the tick at
  `[player + 0x2C]`, each reloading its period less the overshoot, so the
  tick grid slides against the row grid by the remainder every row -- the
  phase steps by `-(row mod speed)` on 460 of 460 row turns. The renderer
  does the same since section 106. ~~And
  module 8's per-row agreement, the worst of the nine at a mean of 2.02 of
  127, is unexplained by anything read so far.~~ **Run down in section 40,
  and it was the key, not the engine**: module 8 is the only module whose
  patterns break early, all five at row 47, so `order * 64 + row` was
  offset by sixteen rows a pattern. Keying by the render's own trail, and
  then implementing the engine's pitch chain and its loop arithmetic, takes
  it to 222 of 235 rows exact at a mean of 0.16 and the nine together to
  2,589 of 3,441 with the peaks agreeing exactly on eight.
- ~~**The slides and the vibrato still scale the step rather than move the
  index** (section 40).~~ **Done in section 41**: a voice carries the
  engine's index and its two excursions, matched against the engine's own
  words on 4,134 of 4,134 rows, and the two ladders this spec holds come
  out exact rather than approximate. What is unobserved there is a vibrato
  that simply stops with no other effect and no new note, which nothing in
  this cartridge does.
- **Section 41's explanation of its own residual is withdrawn in section
  96, and given back in section 106**, by the bytes themselves. Section 96's
  argument was: the per-row peak's contamination by neighbouring rows correlates
  with the residual at +0.601 over the nine modules and at **+0.164** once
  module 7 -- the extreme of both axes -- is removed, and module 3 refutes
  it outright: the same straddling share as modules 0, 4 and 5 and three
  times their residual. Module **3** is also the worst module per row, 0.63
  and 10.1 per cent of rows off by more than a unit, where section 41 named
  module 7. No recorded property of a module explains the residual, and
  modules 0, 3, 4 and 5 are identical in every one of them.
- **Each module now renders at the rate the engine gives it** (section 41),
  which is what took module 7's peak onto the engine's 35 and the nine
  modules to 2,891 of 3,441 rows exact at a mean of 0.34, with every peak
  agreeing exactly. Since section 106 its samples are the game's in all
  nine.
- **The rate is the module's, not the scene's** (section 39): module 7 runs
  at 21,024 Hz on the same screen that runs module 3 at 10,512. ~~Which
  code asks for an index is unread -- the accessor at `0x08136114` has no
  caller in the cartridge's Thumb -- and the renderer still writes every
  module at 10,512 Hz.~~ **Read in section 42**: nothing asks at runtime.
  The index is `r1` of the engine's initialiser, and the one reachable site
  that passes 4 is taken only when the sound id switches to **7** -- so it
  belongs to the id, not to the module's data, which moving the immediate
  to 6 demonstrated. The renderer now writes each module at the rate the
  engine gives it (section 41). What is still unexercised is the accessor's
  clamp, which nothing calls.
- Every sweep here is an emulator observation at particular frames, not a
  physical-console proof.

## 98. What the 342 call sites actually ask for

> **Wrong, corrected in section 102**: the game asks for its effects and they are heard. The race
> captured here was the one of the title's film, which asks for none.

The dispatcher at `0x080FCDD0`, its 342 callers and the conclusion that the
game never plays one of these sounds are section 7's. What was never
counted is **which ids those callers pass**, and the distribution says
something the call count does not.

| id | sites |
|---|---|
| **14** | **119** |
| **13** | **109** |
| **15** | **69** |
| 1 | 6 |
| 0, 3 | 5 each |
| 6 | 3 |
| 2, 5, 7, 8, 10, 16, 17 | 2 each |
| 4, 11, 26, 29 | 1 each |

Eighteen ids as immediates, ~~eight~~ **four** sites where the id is
computed (section 99 corrects the count and the table above with it: `13` is
113 sites, not 109), and **three ids are 88 %** of the whole — which is what a front end looks like:
a cursor move, a confirmation and a cancel, repeated on every screen. The
channel table gives all three **channel 0**, the lowest of the five values
it holds.

**Five sites pass `0`, which the dispatcher refuses.** Its bound is
`id − 1 ≤ 0x3E`, so zero underflows to 0xFF and the routine returns `0x7F`
without touching a channel. Those five calls could never have made a sound
even on a build where the effects worked.

And the channel table has neighbours: it is `0x20` bytes and ends exactly at
`0x877B878`, where the save spec's section 5ae found the race time-limit
tables — 24 words, then 80 at `0x877B8D8`. Three tables in a row.

### A caution about counting ids

The first census scanned backwards from each call for the nearest
`movs r0, #imm` and reported an id of **76** — a number the dispatcher's own
`1..63` bound would refuse. There is no such call: at that site r0 is loaded
from memory, and the scan had walked past the `ldrb` to an unrelated
immediate. Disassembling the window **in order** and keeping the last write
to r0 reports those eight sites as computed instead.

A backwards scan for "the instruction that set this register" is wrong
whenever anything else wrote it in between, and the symptom is a value
outside the range the consumer accepts. **An id your own reading says is
impossible is a bug in the reading.**

## 99. The computed ids are one byte, and it is the car's engine

Section 98 reported eight sites whose id is computed. **Four of them were
the census's own fault**, and the cause is worth knowing because it will
happen to anyone who writes one of these.

Thumb instructions are two-byte aligned, but `bl` is four bytes. A window
that happens to begin inside one desynchronises the whole disassembly after
it, so the real `movs r0, #imm` is never decoded and the site looks
computed. Taking the **earliest start whose instructions land exactly on the
call** fixes it, and two of the four turn out to be a plain id `13` — which
is why section 98's table now reads 113 there rather than 109.

### The four that are real read one byte

`0x0FD596`, `0x101E12`, `0x11A700` and `0x11AEBE` all do the same thing:

```
ldrb r0, [ctx + 0x373] ; lsls #0x18 ; asrs #0x18     ; a signed byte
movs r1, #1 (or #2) ; bl 0x080FCDD0
```

So a sound id here is either an immediate or **this one context byte**.

### And the byte comes from the car table

Two sites write it, `0x10115A` and `0x11A6EE`, and both take it from the
car table the model spec decodes — 18 records of `0x4C` at `0x7848A0` —
out of the word at **`+0x40`**, or **`+0x44`** when a test on another value
passes:

```
r0 = [car * 0x4C + 0x7848A0 + 0x40]
ctx[0x373] = r0
```

**Both words hold 20 on all eighteen cars.** The model spec's own test is
called `test_neither_word_at_0x40_is_a_price` and asserts exactly that
constant. This is what they are: **the car's engine sound id** — and because
every car carries the same number, the id is always **20**.

Id 20 is inside the dispatcher's `1..63`, sits on **channel 1** in the table
at `0x877B858`, and is one of the four ids the dispatcher would remap — to
`0x1B` — if the switch at `[[0x030058AC] + 0x751]` were set. Section 7
measured that switch as zero in every capture, so it stays 20.

None of which it ever makes a sound with: the bank is reached and never
heard, which section 7 established and nothing here changes.

## 100. The five calls that could never sound

> **Corrected in section 102**: these five calls are refused, but the others are heard.

Section 98 counted five sites passing id `0`, which the dispatcher refuses:
its bound is `id − 1 ≤ 0x3E`, so zero underflows to `0xFF` and it returns
`0x7F` without touching a channel. **Those five are not scattered**, and
where they sit is the interesting part.

### Three are one sequence

`0x102D60`, `0x102D92` and `0x102DF4` are in a single routine. It calls
`0x8146218`, fills the returned object's fields — a tile id, a pair of
coordinates computed as `(n << 4) + 0x40`, a lifetime — and steps a counter:

```
0x102D5C   if [0x030058F4] == 0:      play 0
0x102D86   n += 1 ; if n == 3:        play 0
0x102DE8   if n == 1 or n == 2:       play 0
```

A three-step sequence that spawns something drawn and beeps at each step.

~~What it is on screen is not established here, and "a countdown" is the
obvious guess rather than a reading.~~ **It is the race start countdown**,
and section 101 shows it.

### Two are the purchases

`0x12190E` sits immediately after `0x12B464` — the part purchase the save
spec's section 5v reads instruction by instruction — and `0x12050E` after
`0x12B5C4`, its sibling for the visual catalogue. Both routines answer zero
on success and show message **402** when the level is zero, and both call
sites are the same shape:

```
bl <purchase> ; cmp r0, #0 ; bne <skip> ; movs r0, #0 ; bl 0x080FCDD0
```

So the confirmation a player would hear on buying a part, and the one on
buying a vinyl, are both `play 0`.

### What that is worth saying, and what it is not

Five calls that **cannot** make a sound, in the two purchase confirmations
and one three-step sequence, is exactly the shape of feedback wired up last
and left on a placeholder. It fits section 7's finding — the bank is
complete and never heard — without being more evidence for it: a call with a
valid id would be just as silent, since nothing is heard at all.

What is not established is why `0` rather than a real id: a cut sound, a
default never filled in, or an id that meant something in an earlier build.
The cartridge cannot say which.

## 101. The sequence is the start countdown, and it is silent

Section 100 left the three-step sequence unnamed. The answer was already on
disk, in frames captured for a different experiment.

### The guard says when it runs

The routine's entry is `0x102CF8`, and its first act is to refuse to run:

```
r0 = [0x03000058]                 ; the race phase
cmp r0, #1 ; beq ...              ; only in phase 1
cmp r0, #0xB ; bne <return>       ; or phase 11
r6 = [0x030057DC] ; cmp r6, #0 ; bne <return>
```

`0x03000058` is the same global the save spec's section 5ae watched the
**time limit** write `9` into when a race runs long. So it is the race's own
phase, and this sequence belongs to **phase 1** — the beginning.

### The frames say what it draws

From the run that won `MAIN STREET DRAG 1`, twelve frames apart, over a
stationary car with `TIME 0:00` and the speed box at `000`:

| frame | on screen |
|---|---|
| 108 | a glowing **3** |
| 120 | **2** |
| 132 | **2** still |
| 156 | **1** |

Three, two, one. **The sequence is the race start countdown**, each step
spawning its digit through `0x8146218` and calling the dispatcher with
id `0`.

So the countdown beeps three times and **every beep is refused** — which is
the most concrete thing this spec can say about a game whose sound-effect
bank is complete and never heard: even the three calls that mark the start
of every race were never given a sound to play.

### A note on where the answer came from

No new capture was made for this. The frames were taken for section 5x's
race, kept, and read again. **Captures outlive the question they were taken
for**, and a run that cost four minutes answered a question asked three
sections later for nothing.

## 102. The bank is heard: the race of the captures was the title's film

Sections 25, 29, 30 and 98 say that the game never asks for an effect. **That is wrong.** The menus, the
mini-games and the races ask for them, and the mixer plays them.

### What misled

| Evidence given | Why it did not show it |
|---|---|
| every note a rest: an empty capture, in two scenes | neither was a race the player starts. Section 64's walk, run again, ends in the title's film, as section 39 had seen: it asks for no effect |
| every call site forced to one id: the same capture | right, for that film: it reaches none of the 342 sites |
| the four channels silent over 1,440 frames of input | the walk stopped before the menus |

The walk run again, with a few more presses: no effect from the language screen to the legal one (2,931 readings, the
setting at 8). Then the front end opens, and the effect 14 plays at a gain of 72. The film left alone for 4,745
readings with the four channels open starts none.

A second thing hides the effects in later captures: the save that `drive_front_end.plant` writes leaves the effects
volume at 0. The races started from it ask for their effects at a gain of nothing.

### The same race at three settings

`scripts/probe_effects_volume.py` drives one race with the same keys, 2,400 video frames, and writes only
`gEffectsVolume` (`0x0300554C`):

| Effect | Starts | Gain at 0 | at 4 | at 8 | Bytes of the mix changed when silenced, at 8 |
|---|---|---|---|---|---|
| 1, a knock | 13 | 0 | 36 | 72 | 1,830 of 2,112 |
| 3, a hard knock | 7 | 0 | 36 | 72 | 1,721 |
| 5, a change of gear | 35 | 0 | 32 | 64 | 1,752 |
| 16, the tyres | 1 | 0 | 32 | 64 | 1,136 |
| 20, the engine | 1 | 0 | 32 | 64 | 668 |

The starts do not depend on the setting. The last column runs six frames twice from a saved state, once with the
channel's gains at zero.

### In the mini-games

`scripts/sound_effects_model.py` carries the four channels sample by sample, and
`scripts/probe_minigame_sounds.py` finds them equal to the game's at 105,965 readings of 20 games. The
engine page lists which effect is heard when.

### What stays true

The directory, the records, the channels' arithmetic and the voice allocator are as read. The five calls with id
0 are refused. An effect asked for between the driver's start and the opening of a module has no channel, and is
refused. The byte `+0x751` read zero in the captures above, all made where no road is covered: section 103.

## 103. The effects 22 to 29 are those of a covered road

The byte `+0x751` of the context, `altEventSounds`, is set by the camera's routine (`rom:0x0FF754`) while the sector the
camera stands in has a ceiling, the halfword `+0x04` of its record. `Sound_PlayEvent` then gives 22 to 25 for the
events 1 to 4, 26 for 16, 27 for 20, 28 for 21 and 29 for 10, on the same channels and at the same gains.

Why no capture had met it: they were made at the docks, whose way has no ceiling. Of the 32 tracks, 24 have one or
more. `scripts/probe_race_sounds.py` drives races there:

| Effect | Starts in 36 races |
|---|---|
| 1 | 235 |
| 3 | 19 |
| 5 | 874 |
| 6 | 603 |
| 8 | 123 |
| 10 | 118 |
| 16 | 1,451 |
| 20 | 23 |
| 22 | 3 |
| 24 | 1 |
| 26 | 127 |
| 27 | 20 |
| 29 | 13 |

The channels worked out by `scripts/race_sound_model.py` equal the game's at 115,552 readings, none apart. The
effects 22 and 24, 26, 27 and 29 are heard in place of 1 and 3, 16, 20 and 10. Silenced on a saved state, the 26, 27 and 29 change the
mixer's bytes: 664, 1,236 and 954 of 2,112 in one race of the old city; the 22 and 24, 1,758 and 1,459 in a drag.

`Effects_Play` is not atomic. The interrupt that mixes fell 18 times between its writes: the gain was already the
new effect's and the position still the old one's. Section 102's row *5* called a change of gear the nitrous; the
nitrous is 10 when it lights and 8 when it stops.

Not met: 2, 4, 21 and their covered forms 23, 25 and 28, that no race asked for.

## 104. Reading the save restarts the driver too, and mutes what follows

`Save_Write` (`rom:0x10F9D4`) was known to start the driver afresh. `Save_Load` does it as well, by `Sound_Start`, and both
then call `Music_Request` with the music that was playing. Read after every video frame of the underground mode's
dialogs:

| Step | Rate | Channels for effects |
|---|---|---|
| the save waits thirty frames (`Save_Write` only) | 21,024 | 4, the effects go on |
| the sound is muted, the four channels are cleared | 21,024 | 4 |
| the driver is started | 10,512 | 0 |
| the music is asked for (module 7, the fast one) | 21,024 | 0 |
| the next mixing opens the music | 21,024 | 4 |

An effect asked for in the two steps at 0 is refused: 738 of 5,640 in 42 games. `Underground_RestoreState` asks for the
effect 14 and then reads the save: the effect runs one video frame and is cleared.

`scripts/sound_effects_model.py` takes a save written or read as one write to the whole driver. The channels equal the
game's at 272,285 readings, over 1,118 saves written and 16 read.

## 105. Settled by the sources (batch 702)

`src/` and `include/` rebuild the cartridge byte for byte. They were read again for what this page had left open.

| Asked | Answer | Where |
|---|---|---|
| The streams of a channel's block? (9, 10, 13) | 0 the notes, 2 the volumes, 3 the effects | `struct SoundRowDecoder`, `include/sound_driver.h` |
| What steps the fade counter? (43, 97) | the game's frame, two steps towards 0 | `Game_RunFrame`, `src/game/game_frame.c` |
| The words `+0x374` to `+0x380`? (43, 44) | the player's car, paint, window tint and music volume, kept during the title's film | `Title_Open`; `Title_Leave` for the first three, `Title_Run` for the volume, `src/game/title_effects.c` |
| `0x08135F74`, `0x08135FF0`, `0x08136234`? | the two openings of a module, and the test tone | `src/game/sound_player.c`, `src/game/sound_tone.c` |
| What reloads the two clocks? (90) | the mixer, when a countdown reaches 0 | `src/game/asm/mixer_mix_music.s` |
| Does the game ask for a module other than 3 and 7? (97) | yes: 0 to 6 in a race, 8 for a record | `src/game/race_open.c`, `src/game/race_results.c` |
| What are the 740 bytes for? (45, 52) | not in this cartridge: the argument that asks for them is always false | `Driver_SetUpMemory`, `src/game/sound_tick.c` |
| Who sets the test tone? (58) | nothing: a 440 Hz tone whose switch stays off (`src/game/sound_tone.c`) | `testTone`, `include/sound_driver.h` |
| Why do five calls ask for sound 0? (100) | not in this cartridge: the call answers "refused" and does nothing | `Sound_PlayEvent`, `src/game/sound_control.c` |

Still open, in the one list of [STATUS.md](../STATUS.md): question Q2, the sound of a console (the clipping of sections
36 and 97). The render of module 3 was settled in section 106. The jitter of section 36 is made in the emulator: its code
would explain it, and a console would only show whether it has any.

## 106. The mix, byte for byte, and what module 3's gap was (batch 706)

Question Q4 asked why the render of module 3 was further from the game's mix than the others: 0.63 of 127 a row
against 0.21 for module 0 (sections 41 and 96). **It was not.** The samples were the game's; the reading was wrong.

### The buffer itself, not its peaks

`scripts/music_model.py` follows the driver's own routines, now all read: the three streams of a channel, a row
applied, the two clocks, the effects' ticks, the mixer. `scripts/probe_music_mix.py` reads the half of the buffer that
the driver has just filled after every video frame and compares each byte.

| Played | Video frames | Bytes | Apart |
|---|---|---|---|
| the nine modules in the garage, once each and 100 frames more | 36,573 | 6,980,160 | **0** |
| the title's own music, module 3, from its first frame to the end of its fade | 2,526 | 444,576 | **0** |

In the garage the module is asked for by writing the two words that `Player_Start` and `Sound_RequestRate` write, and
the music's volume is put at the menus' 36. That is not the game's own road: `Music_Request` starts the driver again
when it enters or leaves module 7 (section 42). On the title nothing is written, and the road is the game's. What is
compared is the half that `Driver_HandOverFrame` gives the DMAs, not what comes out of the hardware.

### What the old reading did

Sections 39 to 41 took the loudest byte of each video frame and filed it under the row the frame ends in. A row of
1,261 samples is 7.2 frames, so the end of a row is filed under the next one. Two errors follow: a row that is loudest
at its end is read too low, and a row quieter than the end of the one before is read too high. The same reading done
to the exact bytes (`read_by_peaks`), over whole modules:

| module | rows | read low | read high | the mean error | recorded in section 41, over fewer rows |
|---|---|---|---|---|---|
| **3** | 768 | **51** | 53 | **0.42** | **0.63** |
| 7 | 768 | 28 | 126 | 0.33 | 0.60 |
| 5 | 768 | 14 | 81 | 0.21 | 0.25 |
| 2 | 640 | 3 | 51 | 0.19 | 0.26 |
| 8 | 240 | 0 | 13 | 0.15 | 0.16 |
| 1 | 320 | 1 | 16 | 0.11 | 0.26 |
| 0 | 512 | 0 | 30 | 0.08 | 0.21 |
| 6 | 448 | 0 | 9 | 0.04 | 0.14 |
| 4 | 832 | 1 | 5 | 0.01 | 0.10 |

Module 3 comes out the worst and module 7 the second, with no byte wrong. It is not that module 3 has more rows read
wrong: 12.6 per cent of them, as module 5 (12.2) and less than module 7 (19.3). Each is further out: by 3.3 of 127 on
average, against 1.7 in modules 5 and 7 and 1.4 in module 0. Its loud row ends are followed by quieter rows, or are
missed in their own. Modules 0, 3, 4 and 5 share their timing, as section 96 says, and differ in that.

The recorded figures are higher than these by 0.01 to 0.27. That capture came in visits of some forty seconds and its
script was not kept, so the difference is not explained. In modules 0 and 3 it cannot be the render's, which was
already exact.

### What the renderer had wrong, all the same

`scripts/render_audio.py` was exact on seven modules out of nine before this section, module 3 among them. The model
showed two faults in the others, now corrected:

| module | samples wrong | by at most | why |
|---|---|---|---|
| 1 | 789 of 480,320 | 1 | the ticks started again at each row; the driver's run on (section 90), so a volume slide falls elsewhere |
| 7 | 27,516 of 1,052,928 | 8 | a tone portamento moves on a row's first tick too: the driver's routine does not look at the tick |

Two rules of the same effect were put right from the driver's source with it, and no module of the cartridge tells
them apart: the note's target is reckoned on the instrument that sounds, and the instrument that the cell names gives
its volume only. Undone one at a time, they change no sample; the first tick undone gives the 27,516 back.

A third came from the source as well. **Only a note clears the vibrato's excursion** (`effect_apply_row.s`), not
another effect, as section 41 said from a reading of 0: the vibrato's phase had come back to 0 there.

### Limits of this section

- The nine modules and the effects they use: 0, 1, 2, 3, 4, 10 and 13. The driver's others are refused by the model.
- Volume 36 in the garage; 36, 27, 18, 9 and 0 on the title.
- An emulator observation, not a console one: what a speaker gives is question Q2.

## 107. The exported sounds are what the game mixes (batch 713)

`scripts/game_sounds.py` writes the 88 instruments and the 30 effects as WAV files, with two tables. That these give
the cartridge's bytes back says nothing of their reading: a rate, a sign or a loop may be wrong and still come back.
`scripts/probe_sample_mix.py` works out the mix with the files, and compares it with the half of the buffer the game
has just filled.

| Compared | How the game is made to play it | Bytes | Not zero | Apart |
|---|---|---|---|---|
| every sample of the 118 files, twice round those that loop | address, length and loop from the driver's own tables, put on a channel at a gain of 256 and a step of one: the mixer then writes the bytes as they are | 1,316,128 | 1,139,025 | **0** |
| the 26 effects that hold a sound | `Sound_PlayEvent`, for the cursor's effect 13, with the pointer to the records moved so that record 13 is the one wanted | 2,192,960 | 1,789,214 | **0** |
| ten races from the title on, music and effects together | the game's own calls | 20,153,936 | 5,890,520 | **0** |

At the gains of a race a sample one too high can give the same byte: only the first line sees every bit. It compares
the driver's record of each sound with the files' too, every column of the two tables. The second shows that the game
takes the rate, the length and the loop that the files say. The rate written in an instrument's WAV, that of its C-4,
is within 0.02 per cent of the driver's step.

### In the races

The seven pieces of the races, one a race and three of them twice; circuits, two drags and a drift; three settings of
the effects, 8, 4 and 1; traffic, nitrous, covered roads. Music and effects sound together in 35,202 of the 85,565
half-buffers; the title and the menus before a race are silent, the save having the music at 0. The effects met are 1,
3, 5, 6, 8, 10, 16, 20, 22, 26, 27 and 29.

What comes from where:

| | From the files | From the cartridge or the game |
|---|---|---|
| the music | the samples, the volume, the tuning and the loop of each instrument | the notes: the pieces are not read from their text files |
| an effect | the samples; the limits and the loop of its channel are held against its record at every frame, none apart, and so is the step of the effects that play at their own rate | the place reached, the gain, and the step of the engine, the tyres and the gears, which the game gives (`scripts/race_sound_model.py` works those out) |

### What the comparison taught

- **The effects' setting counts twice.** `Sound_PlayEvent` makes its gain from it, and `Mixer_MixEffects` scales the
  channel's gain by the driver's effects volume, which is 8 times the same setting. The table of section 102 gives the
  channel's gain. What is mixed is less, and falls as the square:

| Setting | Gain of a knock on its channel | Gain mixed |
|---|---|---|
| 8 | 72 | 72 |
| 4 | 36 | 18 |
| 2 | 18 | 4 |
| 1 | 9 | 1 |

- **A piece opens at the full fade.** `Player_StartAtOrder` puts the driver's fade at 64 before the first mixing, so
  the climb from 0 that follows a driver's start is not heard on the music.
- **An effect's loop has a start and a length.** Section 29 called the halfword `+0x0E` the loop's end; section 85 had
  the right reading for the music's records, and it is the same here. `effects.csv` keeps its column `loop_end`.
- **No piece plays four of the instruments that have a sample**: 29, 30, 80 and 84. Only the first comparison plays
  them.

### Limits of this section

- An emulator observation: what a console's speaker gives of the buffer is question Q2.
- The gain in the second comparison is that of the effect 13, the one asked for. The gains of the events 5, 20, 21, 27
  and 28 are met in the races, but for 21 and 28.
- The mixing at 21,024 Hz is heard in the second comparison only, with the menus' music.
- The first two comparisons write memory: the volumes, a channel or the records' pointer. In the races the two volumes
  and the race's piece are written, since the save they start from has the volumes at 0.
- The half-buffers of the frames where the driver starts again are not compared: none is mixed there.
