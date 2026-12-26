# NFS Underground 2 (GBA) — the save format

Cartridge: `NFSUG2` / `BNFE` / maker `69`, 8 MiB, SHA-256
`cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded`.

Implementation: [`../scripts/decode_save.py`](../scripts/decode_save.py), with
`--check` asserting every constant below against the cartridge and round-trip
testing the format it writes.

Sections 1 to 5 are static: the save hardware's own signature, the library
that drives it, and the pair of routines that read and write the image, with
the format exercised by building an image and parsing it back.

**Section 5b is not static.** EXP-0004
plants an image this project built into an emulated EEPROM and reads what the
game does with it, which confirms the checksum on an image the *game* wrote,
measures the file's byte order, corrects two fields of section 3, and maps the
profile header's own fields. An emulator observation is not a console one.

## 1. The hardware names itself

At ROM `0x756E4C` the image carries the string **`EEPROM_V124`** — Nintendo's
EEPROM library and its version. A cartridge's save hardware is the one thing
it is conventional to label, and that label is the cheapest identification
there is: no sweep, no disassembly.

Immediately after the string sit the library's **two size descriptors**, 12
bytes each:

| Size code | At | Bytes | Scratch buffer | Address bits |
|---|---|---|---|---|
| 4 | `0x756E58` | **512** | `0x03000040` | 6 |
| `0x40` | `0x756E64` | 8,192 | `0x03000400` | 14 |

The library's configure routine at `0x081358DC` picks one by that code and
stores it at `[0x030065C8]`:

```
081358e4  cmp   r0, #4
081358e8  ldr   r1, [pc, #4]        ; 0x030065c8
081358ea  ldr   r0, [pc, #8]        ; 0x08756e58
081358f8  cmp   r0, #0x40
081358fe  ldr   r0, [pc, #8]        ; 0x08756e64
```

and anything else falls through to the small descriptor **and returns 1**,
which is how the library reports a size it does not know.

This game asks for **4**, at `0x0810F84C`. So the save hardware is a 4 Kibit
EEPROM: **512 bytes**, 64 blocks of 8.

### The transfer

One routine at `0x08135924` moves every block, and it is worth reading
because it explains two things:

```
0813592a  ldr   r4, [pc, #0x58]     ; 0x04000208, IME
08135932  strh  r3, [r4]            ; interrupts off
08135934  ldr   r5, [pc, #0x50]     ; 0x04000204, WAITCNT
08135938  ldr   r3, [pc, #0x50]     ; 0x0000f8ff
0813593a  ands  r4, r3              ; clear bits 8-10
0813593c  ldr   r3, [pc, #0x50]     ; 0x030065c8
08135940  ldrh  r3, [r3, #6]        ; the descriptor's +0x06
08135942  orrs  r4, r3              ; ... which is 0x0300
08135946  ldr   r3, [pc, #0x4c]     ; 0x040000d4, DMA3SAD
0813594e  ldr   r1, [pc, #0x4c]     ; 0x040000dc, DMA3CNT
08135970  ldrh  r0, [r2]            ; busy-wait on DMA3's enable bit
```

Interrupts are off for the whole transfer, and the cartridge's wait state is
reprogrammed from the descriptor for the duration — the halfword at the
descriptor's `+0x06` is `0x0300` in both, and the game restores `0x4014`
afterwards. A serial EEPROM is clocked by the DMA, so the timing is the
protocol: that is why both are touched.

Four more entry points surround it, all Thumb: `0x081359A4` reads a block,
`0x08135BC8` gives the loader its retry status, `0x08135C20` writes a block,
and `0x08135C7C` is called thirty times before a write when one context byte
is clear.

## 2. The container: 63 blocks, 504 bytes, and a magic sum

The loader is at **`0x0810F808`**. It allocates `0xFC << 1` = **504 bytes**,
disables the interrupts it does not want, configures the EEPROM, and then:

```
0810f886  bl    #0x81359a4          ; read block r6 into r4
0810f88e  bl    #0x8135bc8          ; the status
0810f87e  cmp   r5, #0x31           ; up to fifty attempts at this block
0810f8aa  adds  r6, #1
0810f8b0  cmp   r6, #0x3e           ; sixty-three blocks
```

63 × 8 = **504**, which is the whole 512-byte EEPROM but for one block. The
writer at `0x0810F9D4` walks exactly the same 63 (`cmp r4, #0x3e` at
`0x0810FA7A`, `adds r5, #8`).

Then the checksum, and it is a nice one:

```
0810f8f8  ldrb  r0, [r1]            ; sum bytes 0 ..
0810f904  cmp   r2, r4              ; .. 0x1f3, which is 499
0810f908  ldr   r2, [pc, #0x48]     ; 0xbaddc0de
0810f90a  adds  r3, r3, r2
0810f90c  movs  r0, #0xfa
0810f90e  lsls  r0, r0, #1          ; the stored word at 500
0810f914  cmp   r3, r0
0810f916  bne   #0x810f970          ; throw the save away
```

**The checksum is the sum of the first 500 bytes plus `0xBADDC0DE`**, stored
as a word at offset 500. The packer computes the same thing at `0x0810F3CA`.
Two consequences worth stating: a blank image's checksum is exactly
`0xBADDC0DE`, and the magic is a 32-bit constant that identifies this format
anywhere it appears.

When the comparison fails the loader frees the buffer, resets the profile
(`0x0812BD50`), copies **18 default bytes** from ROM `0x77C73D` into each
car's `+0x07`, and calls the writer immediately — so a bad checksum is not a
soft failure, it is a reformat.

## 3. The layout

| Offset | Size | What | How it is known |
|---|---|---|---|
| `0x000` | 64 | the **profile header**, copied verbatim to and from the screen context's `+0x4AC` | one `memcpy` of `0x40` each way, `0x0810F42C` and `0x0810EEC8` |
| `0x000` | — | bit 0 of it is a flag in `[0x03006268]` | the only bit the loader unpacks |
| `0x008` | 8 | the **name**, NUL-terminated at `0x03005530` | `cmp r7, #7` at `0x0810F44E` |
| `0x040` | 270 | **18 cars of 15 packed bytes** | `adds r4, #0xf`, `cmp r7, #0x11` |
| `0x14E` | 1 | two nibbles, to `[0x0300595C]` and `[0x0300554C]`: the music's volume (low), the effects' volume (high) | `struct SaveImage`, `src/game/save_parse.c` |
| `0x14F` | 1 | the **settings byte**, below | — |
| `0x150` | 1 | the race's song, to the context's `raceMusic` (`+0x730`): 0 at random, 1 to 7 | played, `scripts/probe_race_song.py` |
| `0x151` | 1 | to the screen context's `+0x772`: the transmission, 0 automatic, 1 manual | `struct SaveImage` |
| `0x158` | — | the **records block**, section 4 | `movs r0, #0xac` / `lsls r0, r0, #1` |
| `0x1EC` | 2 | a halfword to the context's `+0x6C8`: the best score of the first mini-game (section 8) | `struct SaveImage` |
| `0x1F2` | 2 | the packer's last field: the best score of the fourth mini-game | `movs r1, #0xf9` / `lsls r1, r1, #1` |
| `0x1F4` | 4 | the **checksum** | section 2 |

### The settings byte

| Bits | What | Where it lands |
|---|---|---|
| 0 | a flag: the race's display is shown | `[0x03005858]`, confirmed 10 of 10 in EXP-0004 |
| 1 | a flag: the units are metric | `[0x03000050]`, confirmed 10 of 10 |
| **3–4** | **the language** | `[0x030057B0]` — ~~bits 2–4~~, corrected by ten planted bytes; see section 5b. The matched reader (`src/game/save_parse.c`) names bits 3 to 5 the language, bit 2 `noView`, bit 6 `actionCam` and leaves bit 7 unused |
| ~~2–7~~ **2** | ~~cleared out of a value that is 1 here~~ **`noView`**: the camera option, inverted | `[0x03005594]` — ~~bits 5–6~~, corrected the same way, and again by the C (`src/game/save_parse.c`) |
| ~~7~~ **6** | a flag: the action camera; bit 7 is unused | the screen context's `+0x38D`, `actionCam` |

The language bits are the interesting ones. `0x030057B0` is the global the string
resolver switches on — the same one the
[text and events spec](NFSU2_TEXT_AND_EVENTS.md) section 1 traced to five
banks of 861 pointers. So **the language the player picked is two bits of one
byte of the save**, and the resolver's four arms are reached from here — four
banks, four values, no room for the default arm that returns the key.

The loader's own instructions take **three** bits there (`lsls #0x1a` then
`lsrs #0x1d`), and by the time the front end is up the global holds that field
**and 3**: ten planted bytes agree, four of them chosen to separate the two
readings. ~~Which instruction keeps the two is not traced.~~ **The loader keeps three bits
(`Save_Parse`). The language screen keeps two**: it shows a flag by bits 0 and 1 of its cursor, and
sets `gLanguage` to that flag, 0 to 3 (`src/game/language.c`).

### A car's fifteen bytes

The loader unpacks them into a **51-byte** live record
(`adds r5, #0x33`), one byte of the record per packed field, which is why 15
becomes 51. The fields, in the order the loader takes them: 4 bits, 4, 3, 5,
5, then a 6-bit field straddling bytes 2 and 3, ~~an 8-bit field straddling 3
and 4, and then a long run of **2-bit** fields through byte 14~~ two more
of 6 bits, three of 3, and from byte 6 a long run of **2-bit** fields
through byte 14 (section 5at).

**Byte 9 is a bitmap**: it is read eight times, once per bit, and each bit goes
to a different field of the record, interleaved among the 2-bit fields around
it. ~~One upgrade per bit is the obvious reading and it is not proved here.~~ **Each bit is one
group's bonus part** (section 5m, corrected by section 8).

The first five fields are named since the model spec's §8dg and §8dl: the
record's bytes 1 to 5 are the front bumper, the rear bumper, the side
skirt, the spoiler and the rim, so the packed fields of 4, 4, 3, 5 and 5
bits are those, in that order — the spoiler is `packed[1] >> 3`, stored
at `0x0810F4A6`. Each field is wider than its menu: 16 values for 12
bumpers, 8 for 6 skirts, 32 for 19 spoilers and for 19 rims. The loader
does not check a value against the menu's count, and for the spoiler
nothing later does either: a save holding 21 loads as 21 and the garage
draws object 63 (EXP-0020). ~~The other four fields were not planted.~~
All eleven fields of a car's look are named and planted in section 5at.

One slot of the live record, `+0x0C`, is never written by the loader, while
`+0x01` to `+0x0B` and `+0x0D` to `+0x1F` and beyond are.

## 4. The records block

Every field's place, the records' included, is now one list in `scripts/save_model.py`, compared
with the C's structures by its tests and with the chip by `scripts/probe_saved_race.py`.

A second routine, `0x08111480`, takes the image at `+0x158` and fills the
structure at `[0x03005960]`. It begins with **12 halfwords** widened to words
(`cmp r3, #0xb`), and then builds a run of values this way:

```
081114b0  ldr   r4, [pc, #0x3c8]    ; 0x00001770
081114b4  muls  r2, r4, r2          ; minutes x 6000
081114ce  movs  r3, #0x64
081114d0  muls  r0, r3, r0          ; seconds x 100
081114d2  adds  r2, r2, r0
081114d4  str   r2, [r7, #0x30]
```

6,000 and 100 make the unit **centiseconds**: a minute is 6,000 of them and a
second is 100. Each value is assembled from a few bits of minutes and a few of
seconds, scattered across the block's bytes — the minutes in the top two bits
of one byte, the seconds in six bits of another, sometimes straddling. The
destinations run `+0x30`, `+0x34`, `+0x38`, `+0x3C`, `+0x40`, `+0x44`,
`+0x48`, `+0x4C` and on, so this is a table of **times**, which the key bank's
`TEXT_LAP_TIMES`, `TEXT_RACE_TIMES` and `TEXT_HI_SCORE` agree with. **The twelve halfwords are not
times**: they are the drift scores of twelve circuits. Section 8 gives the order of the whole block.

## 5. What is not here: the unlock bits

The [text and events spec](NFSU2_TEXT_AND_EVENTS.md) section 8 sent the search
here: the race-event schema allows `Unlock Flag` 0 to 64, so the cartridge
must keep 64 unlock bits somewhere, and a save is where progress lives. They
are **not identified**, and the reason is structural rather than a lack of
looking.

The loader **does not unpack the header**. It copies all 64 bytes into the
screen context at `+0x4AC` and reads exactly two things out of them — bit 0 of
the first byte and the eight-character name. Everything else in those 64 bytes
is read and written elsewhere, by code that adds a computed offset to the
context pointer, and a computed offset leaves no literal to search for.

What was tried, and what it cost:

- **Searching for the offsets as literals.** Every value from `0x4AC` to
  `0x4EC` was looked for, first as any aligned word in the code region and
  then, properly, as a word that an `ldr rX, [pc, #imm]` actually points at.
  The second search is the honest one and it returns sites in three groups:
  the loader and packer themselves, a routine that copies the profile block
  whole, and **false friends** — `0x4D2` is a multiplier in a seed at
  `0x08112102` and `0x4DC` is a gear index inside a car's physics structure at
  `0x08105918`. A small offset is not a signature.
- **Searching for the car table's unlock field.** The model spec's section 5d
  records `1 << car_index` at the car record's `+0x18`. The game reaches that
  table as `0x087848A0`, the record's own base, which 28 instructions load —
  and the fields they read there are the car's handling constants, not a mask.

So the bounded statement is: the 64 unlock bits are inside the save's first 64
bytes, which is where the profile lives; the loader reads only bit 0 of the
first byte and the eight name bytes, so **55 of the 64 are never looked at on
the way in**; and naming the words needs either the code that *sets* a bit
after a race or a real save image to diff.

**Section 5b took the second route, and the answer is a negative with a
shape**: the header's widest single field is **18 bits**, so there is no
64-bit mask in it at all, and the schema's `Unlock Flag` range is not 64 flags
in this profile. Eighteen is the number of cars whose table carries
`1 << index`, ~~which makes "the owned-car mask" a reading that fits two
measurements and is still not established.~~ **It is the owned-car mask**: `ownedCars` of
`struct ProfileHeader` (`include/global.h`), set by `Car_SetOwned` (`src/game/profile_flags.c`).

## 5b. What the running game says

EXP-0004 has the protocol, the tables
and the bounds. In short, through `scripts/probe_save.py` in mGBA:

- **The size, from the emulated hardware.** libretro reports 128 KiB of save
  memory until the game touches the chip and **512 bytes** afterwards — the
  same number the signature string and the size code gave, by another route.
- **A save file keeps each 8-byte block reversed** against the buffer the game
  packs, which is the EEPROM's 64-bits-a-block protocol showing through. Of
  four orderings tried against an image *the game wrote*, only block-reversal
  matches the checksum: `0xBADE105C` both ways. So section 2's formula is
  confirmed on the game's own data, and `--read` reverses by default.
- **The verbatim header is verbatim.** The reversed image's first 64 bytes are
  byte-identical to the screen context's `+0x4AC`.
- **A crafted image is accepted.** An image built by `decode_save.build` with
  a name and a language, planted before the first frame, puts that name at
  `0x03005530` and leaves the chip unreformatted — this project's checksum
  passes the game's own comparison. The pair of nibbles at `0x14E` came back
  at the two globals the static reading named, 7 and 5 from `0x57`.
- **Two corrections**, both from ten planted settings bytes: the language is
  bits 3-4, and `[0x03005594]` is 1 only when bits 2 to 7 are all zero.
- **The header's fields, by a six-run bit slice.** In run *k* the header's
  byte *i* is `0xFF` when bit *k* of *i* is set, so six runs name the source
  byte of every unpacked field:

| Header bits | Width | Lands in |
|---|---|---|
| byte 0 bit 0 | 1 | `0x03006268` |
| byte 1 | 7 | context `+0x274` |
| bytes 2-3 | **10** | context `+0x0FC` — **the points**, section 5c |
| bytes 3-5 | **18** | context `+0x1F4` — ~~**the catalogue gate**, section 5c~~ **the owned cars**, `ownedCars`, section 8 |
| byte 6 | 5 | context `+0x260` |
| bytes 8-15 | the name | `0x03005530` |
| bytes 16-37 | **38 four-bit fields**, word-wise | context `+0x20E` on |
| bytes 36-41 | **16 three-bit fields** | context `+0x264` on |
| byte 58 bits 3-7 | 5 | `0x030058F8`, context `+0x786` |

`decode_save.py --check` re-derives the two corrections and the widest-field
result from the recorded runs, with the refuted reading as its control, so the
measurements are checked on every run without an emulator.

## 5c. In the garage: the points, and a reading withdrawn

Section 5b ended on a reading: eighteen bits, eighteen cars, each carrying
`1 << index` in the car table, so the field *looked* like the owned-car mask.
EXP-0004 section 8 drove the front end
to the car-purchase screen and settled both fields.

**The ten-bit field is the player's points.** A fresh profile holds 10, and
the screen's corner reads `10 PTS.`; poked to 999 it reads `999 PTS.` Ten bits
cap it at 1,023.

~~**The eighteen-bit field gates the catalogue, and is not a car mask.**~~ **It is the car mask, and
the counts below have another cause** (section 8).
With it
at zero the cursor reaches **two** cars — the Nissan 240SX and the Volkswagen
Golf GTI, which is what EXP-0003 saw and could not explain — and with **any**
non-zero value it walks all **18**, most of them labelled `CAR IS LOCKED`:

| Poked | Cars reachable |
|---|---|
| `0x00000` | 2 |
| `0x00001`, `0x00400`, `0x20000`, `0x3FFFF` | 18 each |

Four values differing in 1, 1, 1 and 18 bits give the same list, and with only
bit 17 set car 17 still reads `CAR IS LOCKED`. So **~~the eighteen-bit field
is the owned-car mask~~** ~~is withdrawn: the width coinciding with the car
count is a coincidence. What the field does is measured; what it means is not.~~ **The withdrawal is
withdrawn (batch 702).** Bit *n* set means that car *n* is owned (`Car_SetOwned`, `Car_TestOwned`,
`src/game/profile_flags.c`). The list shows 18 rows in a link game, or once a car is owned while `gFirstCarBought` is
0; else 2 (`RowCount`, `src/game/garage.c`): so any non-zero value
gave 18. `CAR IS LOCKED` is asked first, of the car's
step in the career (`Car_GetLockState`): so car 17, owned and at step 9, still read it.

One methodological result is worth as much as either. The first attempt poked
the field, left the screen and came back — and every value then looked
identical, because the poke had changed **where the navigation landed**, not
what the list held. Poking and staying changed the answer. A poke that changes
a menu changes your observable.

## 5d. The race screens, and where the career's gate is not

EXP-0004 section 9 went one screen
further, and the front end reads: `MAIN MENU` is RACE NOW, GO UNDERGROUND,
MINI GAMES, GARAGE, PROFILE, MULTIPLAYER, and `RACE NOW` → `CUSTOM RACE`
offers **six race types** — CIRCUIT, DRAG, DRIFT, LAP KO, TIME TRIAL, FREE RUN
— against the **seven** 82-byte track lists of the
[model spec](NFSU2_MODEL_FORMAT.md) section 8ac.

Three results for this document:

- **The points field, a second time.** Buying the ten-point starter car leaves
  the corner reading `0 PTS.`
- **The sixteen three-bit fields reach the track list.** Filling them turns
  seven of the nine visible entries from grey to orange. They are **not** one
  field per track: eight of them colour one entry rather than four, and one
  colours none. ~~What they are stays open;~~ **They are progress gates, 0 to 5**: three for the drags, three for the
  drifts, ten for the circuits (the `GATE_` names, `include/career.h`; `sTrackGates`, `src/data/event_lists.c`). The
  Archway has two, one for its drifts and one for its circuits. The counts of coloured entries above came from a poke
  after the load, and section 5f withdraws them. That the fields reach this screen is new.
- ~~**The career's gate is not in the fields this spec has mapped.**
  `GO UNDERGROUND` refuses a fresh profile with
  `WIN EVENTS TO UNLOCK CARS, TRACKS, & UPGRADES!`~~ — **there is no gate.**
  That box is the career's **greeting**: its key is `TEXT_UG_WELCOME`, id 467,
  and pressing A opens `UNDERGROUND CHALLENGE` on a fresh profile. Asking the
  string table for the key would have said so before any poking did; see
  section 5e for what is behind it.

## 5e. The career, and four bars that will not move

Behind the greeting of section 5d is `UNDERGROUND CHALLENGE`: four progress
bars — **CIRCUIT, DRAG, DRIFT, BONUS** — and a `GARAGE` entry. Opening
`CIRCUIT` gives three more, **LEVEL 1, LEVEL 2, LEVEL 3**.

Two things follow.

**The schema's `Event Type` was not a misfire.** Its four ids read
`TEXT_CIRCUIT`, `TEXT_CIRCUIT_LEVEL1`, `2` and `3`, which the
[text and events spec](NFSU2_TEXT_AND_EVENTS.md) section 5 called a family
the enumeration had landed on by accident. The career draws exactly that:
CIRCUIT, then LEVEL 1 to 3. Four consecutive ids whose names look odd are not
evidence of a misfire; that verdict now stands for `Tuning` alone.

**And every bar reads 0%, whatever is filled.** The four at the top level and
the three inside CIRCUIT stay at zero with the unpacked header fields, the
**eighteen car records** (918 bytes behind `[0x03005544]`), the **records
block** (512 bytes behind `[0x03005960]`) and the header's own copy at
`+0x4AC` all filled with `0xFF` — and they stay at zero after leaving the
screen and coming back. Ten places, one negative: **the percentages are not
read live from any of them.** They are derived earlier, which is why the next
measurement has to be a planted save rather than a poke: the derivation has to
run on the planted data, and this walk creates a fresh profile instead.

## 5f. The sixteen three-bit fields unlock tracks

Sections 5c to 5e poked RAM. EXP-0004
section 11 **plants a save** instead, so the loader unpacks the data itself —
and planting survives the whole walk: the name is still the planted one at
the main menu, with the chip valid and the planted blocks on it.

Same keys, one difference in the image:

| Save bytes 36–41 | What the selected track does |
|---|---|
| `0x00` | `TRACK IS LOCKED` |
| `0xFF` | **the race starts** |

Those six bytes are the sixteen three-bit fields of section 5b. **They are the
track unlocks** — one of the three things the career's greeting says events
are for. And one field alone unlocks one track: byte 39's top three bits turn
exactly one entry of the list orange, `DOCKS`. So the array is **one field per
track**, and the list's grey against orange is the lock state.

~~They are not one field per track~~ (section 5d) is withdrawn with its
reason: that rested on poking the unpacked copies *after* the loader had run,
where eight fields coloured one entry and one coloured none. **A poke after
the fact and a planted save are different experiments**, and only the second
asks the game to unpack what you wrote.

Which field is which track is one data point, not a mapping — and
EXP-0004 section 12 says why it stays
one. Four planted runs should have indexed all sixteen groups; the key
sequence is **not stable across unlock states**, so two of the four ended in a
race rather than on the list, with byte-identical frames to prove it. Mapping
the rest needs a driver that looks at the frame before choosing its next key.

That section also stops reading frames by eye. Counting the orange pixels of
each row gives: a profile the **walk** creates has **exactly one** track
unlocked (FREEWAY); one planted field lights one (DOCKS); the eight odd groups
light six; and all sixteen poked light **eight**, not the seven section 5d
counted. And the race-options screen, photographed on the way, shows its four
rows with their values — DIRECTION `FORWARD`, NUM LAPS `1`, TRAFFIC `LIGHT`,
CATCH UP `ON` — which is the
[text and events spec](NFSU2_TEXT_AND_EVENTS.md) section 7b's row record and
its three option lists, confirmed on screen.

Section 5g has the driver, the whole mapping, and two corrections to the two
paragraphs above.

## 5g. Which entry unlocks which track, and the shape that was not there

Section 5f's mapping stayed one data point because a fixed key sequence stops
being a walk as soon as the menus move.
[`drive_front_end.py`](../scripts/drive_front_end.py) asks the machine where
it is before every key instead, on two readings:

* **the depth of the menu stack**, the context byte at `+0x412` — `1` is
  RANDOM / CUSTOM RACE, `2` the race types, `3` a track list. It counts, it
  does not name: `B` lowers it and entering a screen raises it, which is all
  the driver needs;
* **the frame**, decoded from mGBA's PNG. A list is a column of text rather
  than a road, and a row is grey when locked and orange when not.

With those, **176 boots reached a track list 176 times out of 176**, against
the two of four that did not in section 12.

**Any one of an entry's three bits unlocks.** 96 of those boots set exactly
one bit of the six unlock bytes and read both track lists, with an unplanted
boot as the control in each. The three bits of an entry each lit the same
track on their own, so the entry is a value and every non-zero value is
unlocked.

**The sixteen entries are not one array.** Section 5b called bytes 36–41 a
flat array of sixteen three-bit fields. They are a **word** at byte 36 holding
ten entries, and a **halfword** at byte 40 holding five — which is why bits
30, 31 and 47 answer to no track at all: they are what ten entries leave of
32 bits and five leave of 16. Planting all three together lights nothing.
The sixteenth entry is elsewhere: the **low three bits of byte 58**, whose
other five bits section 5b had already followed to `0x030058F8`.

| Entry | Bits from byte 36 bit 0 | Track record | Name |
|---|---|---|---|
| `w0` | 0–2 | 1 | `MAIN STREET` |
| `w1` | 3–5 | 5 | `FAIRGROUND` (drag) |
| `w2` | 6–8 | 3 | `WAREHOUSE` |
| `w3` | 9–11 | 31 | `DOCKS DRIFT` |
| `w4` | 12–14 | 23 | `THE ARCHWAY`, its **drift** half (section 5p) |
| `w5` | 15–17 | 29 | `CITY'S EDGE` |
| `w6` | 18–20 | 13 | `CITY HALL` |
| `w7` | 21–23 | 15 | `INDUSTRIAL TOUR` |
| `w8` | 24–26 | 11 | `FINANCIAL DISTRICT` |
| `w9` | 27–29 | 17 | `DOCKS` |
| `h0` | 32–34 | 9 | `OLD CITY` |
| `h1` | 35–37 | 19 | `FAIRGROUND` |
| `h2` | 38–40 | 21 | `STADIUM` |
| `h3` | 41–43 | 23 | `THE ARCHWAY` |
| `h4` | 44–46 | 27 | `FREEWAY` |
| `bonus` | byte 58, bits 0–2 | 7 **and** 25 | `FREEWAY` (drag), `AIRPORT` |

The sixteen records are the sixteen **odd** indices of the 34-record table at
`0x786618`, which section 8ab of the
[model spec](NFSU2_MODEL_FORMAT.md) found are the forward halves of the
sixteen twin pairs. Every list the front end draws is covered: the twelve of
`CIRCUIT` and the four of the second race type, which between them name all
sixteen.

Two of them were not in the unlock bytes at all. Setting every bit of bytes
36–41 left `FREEWAY` (drag, record 7) and `AIRPORT` (record 25) locked, so
the remaining 176 bits of the profile header were bisected over 36 boots:
byte 58 bit 0, bit 1 and bit 2 each unlock **both**. That one entry is
therefore not a track's own — it is what the other fifteen are not.

**Three predictions, made from the table and then booted.** Planting
`w1,w7,h3,bonus` lit records 5, 7, 15, 23 and 25 and nothing else; planting
`w4` alone lit nothing; planting the ten odd-numbered entries lit nine rows of
the `CIRCUIT` list, `[1, 2, 3, 4, 5, 6, 8, 10, 11]`.

That last one corrects section 12. ~~The eight odd groups light six~~: the
driver reads two windows and moves the cursor off the row it is on, and finds
**nine**. The three it missed were one row hidden under the cursor's own white
and two below the bottom of a nine-row window onto a twelve-entry list. The
count was right about the frame it looked at and wrong about the list.

## 5h. The first byte the game wrote by itself

Everything up to here is a save this project **planted**. Section 14 of
EXP-0004 finally got the game to write
one, and what it wrote is one byte.

The driver reaches the race-options screen (a fourth level of the menu stack)
and starts the race. A **drag** race finishes with nothing but the
accelerator held — the second race type's four-track list — where a circuit
race does not: 15,000 held frames left the car on lap 1, because nothing
steers. At each finish the game writes the save itself, and a sweep of all
504 bytes after every chunk says it writes exactly:

| Byte | Before | After one race | After two | After three |
|---|---|---|---|---|
| 52 | 0 | 1 | 2 | 3 |
| 500 | the checksum | redone | redone | redone |

**Byte 52 counts races finished.** It is in the 64-byte profile header, and
the six-run bit slice of section 5b never named it — the loader does not
unpack it into the screen context, which is exactly why a field search could
not find it.

Two negatives come with it, both bounded by the same runs:

- **No unlock entry moved.** The profile was planted with one track and had
  that one track afterwards. A race taken from the RACE NOW menu unlocks
  nothing, which is consistent with the career's greeting saying that
  **events** are what unlock cars, tracks and upgrades.
- **Nothing else in the header moved either**, over three finishes. Whatever
  fills the 38 nibbles, the 7-bit field and the 18-bit gate, finishing a
  random race is not it.

The races were also not **won**: the car finished fourth of four every time.
What a win writes is untested.

## 5i. Twenty-nine attempts to win one

Section 5h finished races and lost them. This set out to **win** one, and did
not. What it settled instead is worth more than the one byte a win would have
moved, so the failure is recorded in full.

**The controls, named by experiment.** `A` accelerates, and it is the only
key that starts a race — holding `B` leaves the options screen, because `B`
is BACK. **`R` shifts up**: pulsing it moved the position box from `4/4` to
`3/4`, and nothing else did.

**The rev gauge, and what it is worth.** The eight columns down the left edge
are the only pixels in that corner that change from frame to frame; the
static scale beside them does not. The number of lit rows is the revs.
Reading it every twelve frames and pressing `R` above 112 lit rows holds the
car at **128–130 MPH**, where a blind pulse on a timer leaves it at 12 to 28.
That is the difference between a car that is driving and a car that is
grinding along a wall.

**And it still fails.** Every attempt ended on the same screen:

> `EVENT: DRAG` · `POSITION: N/A` · `TIME: N/A` · **`FAILED`**

Twenty-nine attempts, twenty-four of which raced: the accelerator alone; the
accelerator with `UP`, `B`, `L` or `R` pulsed at four periods; `TRAFFIC` set
to `NONE` through the options screen; a profile with all eighteen cars
planted `0xFF`, then `0x7F`; three gauge thresholds; and a crude autopilot
steering toward the widest run of road-coloured pixels on one scanline, which
made the car *slower*. **Nothing steers well enough to complete the lap**, so
the game fails the event rather than placing the car — which is why POSITION
and TIME read `N/A` rather than a number.

### What a race that runs well writes

Section 5h saw byte 52 and the checksum. A race that actually covers ground
writes more, and the values move with the run rather than latching:

| Byte | Seen | Moves with |
|---|---|---|
| 42 | 1, 2 | the car — 2 with the game's own, 1 with a planted maxed one |
| 44 | 1, 3, 4, 5, 6 | the track |
| 52 | 1, 2, 3 | the count of races finished (section 5h) |
| 54 | 119 … 209 | how well the car ran — 156 stock, 180 maxed, 209 maxed and shifting |
| 56 | 192 | seen once |

None of 42, 44, 54 or 56 is named. What they are not is the unlocks, which
never moved.

### A clamp the static decode could not see

Planting `0xFF` into all eighteen cars' fifteen bytes, and then `0x7F`, the
game wrote **byte 14 of every car record back as 3** — image bytes 78 to 333,
every fifteenth. A car's last byte is clamped to 3. Section 3's reading of a
car as a bit layout had no bound on that field at all, and no amount of
static reading would have given one: the clamp is in the code that writes.

## 5j. The game names eight of its own bytes

Sections 5h and 5i watched bytes move and could not say what they were. The
answer was two menus away: **PROFILE → PLAYER STATS** prints eight
statistics, and the string table had been saying so all along —
`TEXT_FASTEST_SPEED`, `TEXT_UNITS`, `TEXT_UNITS_MPH`, `TEXT_UNITS_KPH`.

Planting 1001 at byte 42, 1002 at 44 and so on, each statistic drew its own
number. The block is **eight halfwords, bytes 42 to 57**, in the order the
screen lists them:

| Byte | Statistic | Seen in a race |
|---|---|---|
| 42 | `DISTANCE DRIVEN` | 1, 2 — the label follows the units setting, `M` or `KM` |
| 44 | `NUMBER OF COLLISIONS` | 1, 3, 4, 5, 6 |
| 46 | `NITROUS USED` | never moved |
| 48 | `RUBBER BURNT` | never moved |
| 50 | `TOTAL WINS` | never moved |
| 52 | `TOTAL LOSSES` | 1, 2, 3 |
| 54 | `FASTEST SPEED` | 119 … 209 |
| 56 | `BEST JUMP` | 192, once |

**Byte 54 is the fastest speed, in MPH, printed verbatim.** Planting 123 drew
`123 MPH`, 200 drew `200 MPH`, and the halfword 1007 drew `1007 MPH`. So
section 5i's 119 to 209 are top speeds in MPH — and the 128–130 the HUD
showed was only what the sampling caught, not the peak.

### Two corrections

~~Byte 52 counts races finished~~ (section 5h). It is **`TOTAL LOSSES`**, and
it read 1, 2, 3 because all three races were lost — which section 5i had
already established without connecting the two. `TOTAL WINS`, two bytes
earlier, never moved once in twenty-four races.

~~`R` shifts up~~ (section 5i). ~~`PROFILE → OPTIONS → SETTINGS` shows
`TRANSMISSION AUTOMATIC`, so there is no gear to change. `R` does make the
car faster — that part is measured — but it is not a shift, and it is not
nitrous either, because `NITROUS USED` never moved. What it is, is unnamed.~~ **Section 5i was
right, for its races are drags.** A drag always takes the manual gears: `L` one down, `R` one up,
whatever `TRANSMISSION` says (`src/game/asm/player_car_drive.s`; `sBitTests` rows 3 and 4,
`src/data/drift_traffic.c`). So `R` made the car faster by changing gear. The nitrous is then `A` with `Up`, which
only some runs of section 5i pulsed, and a car without a nitrous part has none to burn (`Nitrous_SetUp`,
`src/game/nitrous.c`). Out of a drag, with the automatic gears, `R` is the hand-brake and `L` with `A` the nitrous.

### The units are a conversion, and it is fixed point

`SETTINGS` has a `UNITS` row, `MPH` or `KPH`. Switched to `KPH`, the same
planted halfword drew:

| Stored (MPH) | Printed (KPH) | × 1.6 | × 1.60934 |
|---|---|---|---|
| 1000 | **1599** | 1600 | 1609 |
| 1007 | **1611** | 1611 | 1620 |

Neither a plain 1.6 nor the real conversion reproduces both. `mph × 13107 >>
13` reproduces both exactly — a fixed-point 1.6, `0x3333` over 8192. The save
holds **MPH**; the screen converts.

### The screens these came from

| Depth | Screen | Rows |
|---|---|---|
| 0 | main menu | `RACE NOW`, `GO UNDERGROUND`, `MINI GAMES`, `GARAGE`, `PROFILE`, `MULTIPLAYER` |
| 1 | `PROFILE` | `VIEW PROFILE`, `PLAYER STATS`, `HIGH SCORES`, `OPTIONS` |
| 2 | `OPTIONS` | `AUDIO`, `SETTINGS`, `LANGUAGE`, `CREDITS`, `DELETE PROFILE` |
| 3 | `SETTINGS` | `CAMERA`, `UNITS`, `HUD`, `ACTION-CAM`, `TRANSMISSION` |

A menu's cursor **clamps** at the last row — four `DOWN` presses from
`PROFILE` land on `MULTIPLAYER` and stay. That is not the rule the option
*values* follow, which wrap (the
[text and events spec](NFSU2_TEXT_AND_EVENTS.md) section 7b): a cursor and a
value are bounded differently.

And `VIEW PROFILE` prints `EVENTS COMPLETE: 0/80`. **The career has eighty
events.**

## 5k. The 38 four-bit fields are not the shape they were recorded as

Section 5b's bit slice found **38 four-bit fields at bit 128**, and this
project has read them as a flat run of nibbles ever since. Planting one byte
at a time and reading the context the loader unpacks them into says
otherwise.

| Planted | Fields that lit |
|---|---|
| byte 19 | **0, 1** |
| byte 16 | **6, 7** |
| byte 35 | **32, 33** |
| byte 32 | **none** |

They are **five 32-bit words**, at bytes 16, 20, 24, 28 and 32, and inside a
word the fields run from the **most significant nibble down**. That is why
byte 19 — the top of the first word — carries fields 0 and 1 while byte 16,
three bytes earlier, carries fields 6 and 7. Within a byte, the **even** field
is the high nibble: `0xF0` at byte 19 lit field 0, `0x0F` lit field 1.

So field *f* lives at byte `16 + 4·(f/8) + (3 − (f mod 8)/2)`, in the high
nibble when *f* is even. `nibble_place`, `nibble` and `set_nibble` carry it.

**Byte 32 is not storage.** It is the last word's low byte, where fields 38
and 39 would be, and there are only 38. The loader writes **0** into it on
every boot and redoes the checksum — which is also why the bit slice measured
152 live bits across a 160-bit span: those eight were always dead.

### Where they are read is still unknown, and the negative is bounded

**Known since section 5t**: a bit says that a part of one group is owned at one level.
`Profile_GetNibble` (`src/game/profile_flags.c`) reads it, for two callers: `Shop_BuyPart` (`src/game/shop.c`), which
also sets it, and the package screen (`src/game/package_screen.c`), which shows a cost only for a level not yet owned.

Twelve screens were toured with every field at `0` and then at `15`: the main
menu, `VIEW PROFILE`, `PLAYER STATS`, `HIGH SCORES`, the garage, the career's
two screens, the mini games, the race-type menu, and the `CIRCUIT` track list
at both ends of its window. **Every frame was byte for byte identical.**

The values do reach the game — the context at `+0x20E` holds all 38 of them,
0 to 15 passing through unchanged — so this is a negative about those twelve
screens, not about the fields. The garage, where 38 small numbers would most
naturally live, could not be opened past `CAR IS LOCKED`: planting 1023
points and the full catalogue gate lists the cars but every one stays locked,
and a car's fifteen bytes change its model and paint without owning it.

## 5l. What owns a car: five hundred miles

> **Corrected in batch 702**: five hundred miles do not own a car, they *open* one. The profiles
> planted here had all eighteen bits of the owned-car mask set (`scripts/drive_career.py`), so opening
> the car was enough to show it as owned.

Sections 5j and 5k both ended on the same wall — the garage says
`CAR IS LOCKED` on every profile this project can build, and every screen
behind it is shut. The wall came down to one sweep.

Filling one region of the save at a time and asking the garage whether it
still draws its red lock line:

| Region | The lock |
|---|---|
| bytes 0–7 (flags, points, catalogue gate) | still there |
| bytes 16–35 (the 38 nibbles) | still there |
| bytes 36–41 (the track unlocks) | still there |
| **bytes 42–43** | **gone** |
| bytes 64–333 (the eighteen cars) | still there |
| bytes 334–343, 344–503 | still there |

Bytes 42–43 are `DISTANCE DRIVEN`. Bisecting the halfword: **499 locked, 500
owned.** The threshold is exactly five hundred — and the cartridge says so
itself. `TEXT_500MILES` reads `YOU HAVE DRIVEN OVER 500 MILES!`.

~~**Five hundred miles awards a car**, a `Nissan Skyline`, and nothing else in
the save does.~~ **Five hundred miles open car 0 for sale**: its step is 99, which
`Car_TestLadderLock` answers by the distance (`src/game/progress_gates.c`). Only a purchase makes a
car owned (`Shop_BuyCar`, `src/game/shop.c`), for ten points.
It also settles the unit question of section 5j: the statistic
is in **miles**, because the reward the game names is in miles.

### What is behind the lock

| Screen | What it holds |
|---|---|
| the garage menu | `VISUAL` (drawn greyed), `PERFORMANCE`, `RETURN TO EVENT GRID` |
| the car browser (`DOWN` from the menu) | the car's name, `YOU OWN THIS CAR`, `TOP SPEED` / `ACCELERATION` / `HANDLING` bars, and `A UPGRADE` |
| `PERFORMANCE` | ~~eight categories~~ ten groups, eight in sight: `CONTROLS` and `NITROUS` come with `DOWN` (`src/game/performance.c`) — `EXHAUST`, `ENGINE`, `DRIVETRAIN`, `CHASSIS`, `RIMS & TIRES`, `TURBO`, `SUSPENSION`, `BRAKES` — each at `0 %` |
| `EXHAUST` | `HEADERS` and `EXHAUST BONUS`, both `UNMODIFIED`, over a `PART ALREADY INSTALLED` box |

And the nibbles are still not there. Those six screens were toured at `0` and
at `15` like the twelve before them: **eighteen screens, every frame byte for
byte identical.** The upgrade levels are far more likely to be in the car's
own fifteen bytes, which section 5i already showed the game rewrites.

### A save value that wedges the game

Byte 58 set to `0xFF` leaves the screen **black, and it stays black**. Its low
three bits are section 5g's bonus-track entry and are harmless on their own —
they were planted singly in ninety-six boots — so it is bits 3 to 7, the ones
section 5b followed to `0x030058F8`. **They are the current car** (`currentCar`): `0xFF` asks for
car 31 of 18, and `Save_UnpackHeader` (`src/game/save_header.c`) checks nothing.

**Followed to the end** (batch 704, `scripts/probe_frozen_save.py`, on mGBA). The menus go on as with a sound save.
The screen goes black as **the garage opens**, for every number that the game has no car for: none of the fourteen
from 18 to 31 opens it, and 0 to 17 all do. The same console taken back to its menu and given car 6 opens the garage
(tried on 18 and 31), so the number is the cause and nothing else of the save.

The number is then a row in four tables that end at 17, and the game never comes back from the car's set-up. Three
faults follow each other, and a car meets the first one that it has:

| The car's | Read past the end | Cars, and what happens |
|---|---|---|
| atlas (`Car_SetUp`, `src/game/car_setup.c`) | `sCarModels` | 18, 20, 24, 27 and 30 get picture 0, of two pixels by two and not packed: 4 bytes are asked for, and `Asset_Decode` takes its first bytes for a size, 4,024,893. It writes over the external work memory until the game crashes, some 220,000 bytes on. 21 does the same with picture 45 and 460,551 bytes. 25, 29 and 31 name pictures 30031, 3840 and 1283 of 1,009, whose bytes would lie outside the cartridge |
| parts (the same) | `gCarProfiles`, then `sPartChoices` | 22, 23, 26 and 28 name a small picture that fits, and the cars above that get this far come here too. The profiles' block has one row more, empty, for 18; past it the levels are whatever lies next in the heap. The lists of pieces that they choose hold up to some 65,500 pieces, decoded and pasted one after the other |
| rims (`Car_SetUpRims`, `src/game/car_dress.c`) | `sPartChoices` | 19, whose atlas fits and whose levels are 0: the rim is again a picture whose size is wrong |

A black screen is not always a crash. Eleven of the cars end with the processor lost, at once or after minutes. 28 and
31 were still pasting pieces after 400 seconds of play, and 26 was not followed to its end. A copy of the cartridge
where the fourteen rows name a real atlas opens for none of them, on the parts or the rims.

A random race asks for the same tables, but its own screen comes first and draws the car's name from
`sCarMenuNames`. Six of the cars are called by another string: 18 is a front bumper. The eight others give no number of
a string but an address, and most of these fill the screen with garbage, a frame every several seconds.

The game does not write such a number itself: the save takes `gCurrentCar`, and no place was found that gives it 18 or
more. A save whose checksum is wrong is replaced by a new profile. Only a save edited by hand, its checksum made right,
gets there.

**A second save that stops the game**, met on the way: `RANDOM RACE` draws a track until it finds one that the player
has opened (`Race_PickRandomMode`, `src/game/race_random.c`). With no track open in the mode drawn it never comes
back. A new game opens three circuits and a drag, so only a made-up save does this.

## 5m. A car's fifteen bytes

Section 3 decoded a car as a bit layout; section 5i found one byte of it
clamped. With the garage open, the screens name the rest. Planting one byte
at a time across all eighteen records, then one two-bit field at a time, and
reading which of `PERFORMANCE`'s eight rows moved:

| Byte | What it is |
|---|---|
| 0 | moved nothing on any garage screen — it is the two bumpers (section 5at) |
| 1–4 | **what the car looks like** — a different body, a different paint, a decal reading `NFS`; the name and the stat bars do not change |
| 5 | moved nothing — it is the scoops and the neon colour (section 5at) |
| **6, 7, 8** | three two-bit parts each for `EXHAUST`, `ENGINE`, `DRIVETRAIN`, `CHASSIS` |
| **9** | **eight bonus bits**, one per category, ~~in the same order~~ the first two swapped: bit 0 is `ENGINE`, bit 1 `EXHAUST` (`src/game/save_parse.c`) |
| **10, 11, 12** | ~~three two-bit parts each for `RIMS & TIRES`, `TURBO`, `SUSPENSION`, `BRAKES`~~ two for `RIMS & TIRES`, three each for `TURBO`, `SUSPENSION` and `BRAKES`, and the first of `CONTROLS` |
| 13 | moved nothing on the rows in sight — it is the two other parts of `CONTROLS` and the two of `NITROUS` |
| 14 | the byte the game **clamps to 3** (section 5i): bit 0 is the bonus of `CONTROLS`, bit 1 that of `NITROUS`, the rest unused |

**Twenty-four parts of two bits**, ~~three per category,~~ (three a group, two for `RIMS & TIRES`,
and one of `CONTROLS`) running continuously
through bytes 6–8 and then 10–12 — so a category's parts can straddle a byte
boundary, and `ENGINE`'s first part is the top two bits of byte 6.

Byte 9 is what gives it away as bonuses rather than more parts: planting its
bits 0 and 1 put `EXHAUST` **and** `ENGINE` at 10 % each, where one more part
would have put one of them at 30 %.

**A category's percentage is its three parts plus its bonus, times ten** —
which is why the maximum lands on exactly 100: `3 + 3 + 3 + 1`. Filling bytes
6–12 with `0xFF` draws every one of the eight rows at `100 %`.

### What a category's own screen shows

`EXHAUST` lists `AIR INTAKE`, `EXHAUST`, `HEADERS` — its three parts — and
`EXHAUST BONUS`, its bit in byte 9. Each part prints a **name for its level**
rather than a number: level 1 of `AIR INTAKE` is `DROP IN FILTER`, level 3 of
`HEADERS` is `CUST COLLECTOR`, and level 0 is `UNMODIFIED`. The screen also
prints a `COST` in points, which is how the upgrade would be earned.

`upgrade_place`, `upgrade_level`, `set_upgrade`, `upgrade_bonus` and
`upgrade_percent` carry all of it.

## 5n. The quiet bytes are only quiet in the garage

Section 5m left bytes 0, 5 and 13 having moved nothing. That was a negative
about the **garage screens**. Racing the car says more.

The instrument is `FASTEST SPEED`, the halfword at byte 54 that the game
writes itself, read after a drag race driven by a **fixed input sequence** —
the accelerator held, `R` pulsed on a timer — so the only thing that differs
between runs is the car. It answers to the upgrades, which is what makes it
an instrument: **155 MPH stock against 188** with every part and bonus set.

The control, run three times with the same three numbers: the race lasts 69
timer periods, tops out at 155 MPH, and leaves 502 miles on the clock.

| Planted | Race | Top speed | Miles |
|---|---|---|---|
| nothing (control) | 69 | 155 | 502 |
| **byte 0** = `0xFF` | 69 | 155 | 502 |
| byte 5, any of bits 5–7 | 56 | 155 | 501 |
| byte 5, any of bits 0–4 | 69 | 155 | 502 |
| byte 13, any of bits 0–3 | 56 | 155 | 501 |
| byte 13, any of bits 4–7 | 66 | 156 | 502 |

**Byte 0 is inert** — at `0xFF` it reproduces the control's three numbers
exactly, twice. That is as close to "this byte is unused" as a behavioural
method gets.

The other two are **not quiet, only invisible in the garage**. Byte 5's top
three bits are a field; its bottom five are inert. Byte 13 is two nibbles,
and the two do different things — the low one shortens the race, the high one
shortens it less and raises the top speed by one. Within a field, **which**
bit is set makes no difference: any of them gives the same result.

~~What those fields *mean* is not established. Three bits and two nibbles that
change how a car drives, and are drawn nowhere.~~ **All are named.** Byte 5's three bits are the
neon's colour (section 5at). Byte 13's low half is `CONTROLS`, its high half `NITROUS`
(`struct SaveCar`, `src/game/save_parse.c`), which `PERFORMANCE` draws below its first eight rows.

**Batch 703: why a lit neon changes the race.** It is not the car. The game does not wait for the screen: a frame lasts
as long as its work, timer 3 measures it (`gFrameStep`, 16,384 ticks a second), and `gFrameRate` is 25,500 over that
count (`Game_RunFrame`, `src/game/game_frame.c`). `Garage_LoadNeons` (`src/game/car_effects.c`) writes a lit neon's five
colours to palette entries `0x9B` to `0x9F` at once; with no neon they stay black, and the race's fade-in raises them to
the scene's colours over eight frames (`Palette_FadeRunUp`, `src/game/engine_palette.c`). That loop branches otherwise
for a colour that is at its target than for one that rises, so the two fades do not take the same time. Counted on the
recorded palettes, the lit one takes 62 more branches, about a quarter of a tick; counted, not measured.

`scripts/probe_neon_race.py` plays the first drag of `RACE NOW` twice, A held and R pressed 6 video frames in 45:

| Neon | Car wrecked at video frame | Frames drawn | `gFrameStep`, 7th frame of the countdown | `gFrameRate`, frame 169 |
|---|---|---|---|---|
| none | 2,132 | 477 | 1,084 | 22 |
| 1 or 7 | 2,130 | 476 | 1,085 | 21 |
| none, its five entries held black through the fade-in, in the shadow too | 2,130 | 476 | 1,085 | 21 |

All of them end by a wreck (`RACE_FAILED`), not at the line. The car's place first differs at frame 169. The third run is the test of the cause: nothing rises, and with other colours
than a neon's it is the lit neon's race at every video frame. The exact model (`simulate_race.compare_exact`) gives each
run to the unit from the buttons and `gFrameRate` alone. So the colour does not matter, only lit or not.

Not explained: a part of `CONTROLS`, with no neon, gave the lit neon's race too, though its fade ran as with none. Not
found again: the 69 and 56 periods above, whose program was not kept. One drag, one car and one way of pressing the
keys, on mGBA; a console may count other ticks.

## 5o. The career, with a car owned

Section 5e reached `UNDERGROUND CHALLENGE` and its two children on a profile
that owned nothing, and found four bars at `0 %` that nothing moved. With
five hundred miles planted the career opens properly, and it is a tree:

| Screen | Rows |
|---|---|
| `UNDERGROUND CHALLENGE` | `CIRCUIT`, `DRAG`, `DRIFT`, `BONUS`, **`GARAGE`** — each with a percentage |
| a discipline | `LEVEL 1`, `LEVEL 2`, `LEVEL 3` |
| a level | a scrolling **list of named events**: `CITYHALL 1`, `CITYHALL 2`, `INDUSTRIAL TOUR 1`, … thirteen of them in level 1 |
| an event | **`EVENT INFO`** |

The fifth row explains the garage's own `RETURN TO EVENT GRID`: the garage is
a room of the career, not a separate menu.

### `EVENT INFO` is the record the spec went looking for

`EVENT INFO` prints, for the selected event:

| Row | Level 1's first event |
|---|---|
| `YOUR CAR` | `Nissan Skyline` |
| `EVENT` | `TIME TRIAL` |
| `LEVEL` | `1` |
| the track | `CITYHALL 1` |
| `DIRECTION` | `FORWARD` |
| `OPPONENTS` | `0` |
| `NUM LAPS` | `3` |
| `TRAFFIC` | `LIGHT` |

Those are the fields of the designers' schema that the
[text and events spec](NFSU2_TEXT_AND_EVENTS.md) decoded at `0x78D164` —
direction, laps, traffic, opponents, level, track — and whose **records**
that spec's section 7 could not find in the ROM. The game draws them.
Finding the table is now a search with a known target rather than a guess,
which is what section 7's bounded negative was waiting for.

### And still not the nibbles

The career's three new screens were toured at `0` and at `15` with the rest.
Twenty-one screens now, every frame byte for byte identical.

## 5p. What the career's own table says about the unlock entries

The career's event parameter table — found by reading the routine that draws
`EVENT INFO`, and described in the
[text and events spec](NFSU2_TEXT_AND_EVENTS.md) section 7 — carries, in the
first byte of each of its eighty records, **the index of the unlock entry
this section measured one at a time**.

It agrees with section 5g for **80 of 80** events, and it settles the entry
that section could not:

| Entry | Track | Why section 5g saw nothing |
|---|---|---|
| `w4` | 23 | `THE ARCHWAY`'s **drift** events raise it; it opens nothing (batch 702) |
| `h3` | 23 | its **circuit** events raise it; it opens `THE ARCHWAY` in every menu that lists it, the drift menu too (batch 702) |

One track record, two unlock entries. Planting `w4` alone lit no row of the
`CIRCUIT` list because the circuit half is `h3`'s, ~~and the drift list was
never opened in that experiment. Nothing was wrong with the measurement; the
question was which list to look at.~~
**Batch 702:** and no other list would have lit. The drift menu has the circuits' twelve gates (`sTrackGates`,
`src/data/event_lists.c`), so The Archway opens there by `h3` too. The drifts' events raise `w4`
(`Event_GiveFlagRewards`), and no menu asks for it.

It also answers the order. ~~No rule puts the sixteen entries in the order
they are in~~ — the event table **indexes them directly, 0 to 15**, so the
order is simply the one that table was written with, and the save follows the
career rather than the track table.

## 5q. The three-bit entry is a progress counter, not a flag

Section 5g established that **any** non-zero value in an unlock entry makes
its track selectable, and left what a value of 2 to 7 means untested. The
career's own code answers it.

At `0x0812_AC70` a routine takes an event's record, reads byte **+7** as an
**entry index** (`0xFF` meaning none) and byte **+8** as a **level**, and
raises the context's unlock array at `+0x264` to that level, keeping the
maximum. A second pair, `+9` and `+10`, is guarded the same way and is used
by exactly one event in eighty.

What the eighty records then say:

- the reward index is 0–15 or `0xFF` in all eighty;
- **every entry's levels are distinct**, and
- **every entry tops out at 5**.

Eleven entries receive **1, 2, 3, 4, 5** from their five events. The other
five receive **2, 3, 4, 5**, their fifth event rewarding nothing — those are
tracks a profile starts with, which is why a fresh profile already has one.

So the three bits hold **how far through a track's five events you are**,
0 to 5. That is why the field is three bits wide and not one, and why
section 5g's single-bit plants all made a track selectable: level ≥ 1 is
"available", and the number above it is progress.

### The rest of the record

| Byte | What |
|---|---|
| +6 | 0 (70 events) or 1 (10) — ~~unnamed~~ `EVENT_HAS_FLAG`, read by a routine nothing calls |
| +7, +8 | the reward: entry index and level |
| +9, +10 | a second reward pair, used once |
| +11 | 0 (77) or 16 (3) — ~~unnamed~~ `EVENT_REWARD_FLAGS`, saved, tested by nothing the game runs |
| +12 | 0–128 — ~~unnamed~~ `EVENT_DRIVE_SCALE`: the opponents' engine force |
| +13 | 0–100, climbing with the list: `DRAG` by sevens, the last `CIRCUIT` list 70, 80, 90, 100 — ~~a percentage by its range and its ladder, unnamed by the code read so far~~ `EVENT_PART_LEVEL`: the level of the opponents' ten parts |

## 5r. What the unlock entries do not do

Section 5q showed the career's reward code raising an entry as a track's five
events are completed. The obvious next question is whether the entries also
decide which **career events** are open. They do not.

Planted across all sixteen entries at **0**, at **1** and at **5**, with a
car owned and the catalogue gate full, the career's `CIRCUIT` level-1 list is
**byte for byte identical** in all three, and its second event still reports
`EVENT IS LOCKED`.

So the entries gate the **`RACE NOW` track lists** — which is what section 5g
measured them on — and the career's own progression is gated by something
else. Whatever that is, it is not in the three-bit entries.

### And the 38 nibbles are still unfound in the code

**Found since, in section 5t.** The readers take the address of the array, `profileNibbles`, and add
the field's number to it (`src/game/profile_flags.c`, `src/game/profile_nibbles.c`).

Every site in `0x100000`–`0x150000` that builds a context offset of `0x200`
to `0x268` by the `movs rX, #imm` / `lsls rX, rX, #2` idiom was listed and
the two near `+0x20E` — at `+0x208` and `+0x20C` — disassembled. Both belong
to other structures entirely, writing words off a different base. The array's
reader does not compute its offset that way, so twenty-one screens and one
code sweep have now failed to find what consumes it.

## 5s. The loader, read rather than inferred

Sections 5b and 5c measured the header's fields by planting bytes and
diffing RAM. With a disassembler the same fields can be **cited**.

The parser at `0x10F418` copies the header **whole**: `movs r2, #64` at
`0x10F42C`, then a call. It does not unpack it there. The routine it calls
next, at `0x12C6B8`, does — and it reads the copy from **the context's
`+0x4AC`**. That is the base every offset in it is relative to, and it is
what section 5b's six-run bit slice was measuring without knowing where from.

| Read from | Lands at | What |
|---|---|---|
| `+0x4AE` (header byte 2) | `+0x0FC` | the points, ten bits |
| `+0x4AF` (byte 3) | `+0x1F4` | ~~the catalogue gate~~ the owned cars, eighteen bits across two bytes |
| `+0x4B2` (byte 6) | `+0x260` | the five-bit value |
| `+0x4D1` (byte 37) | `+0x269` | the first unlock byte |

Every one of those matches what section 5b measured by planting. The parser's
own tail does the same for section 4: byte `0x14E`'s two nibbles go to
`0x0300595C` and `0x0300554C`, and the settings byte `0x14F` splits exactly
as that section has it — bit 0 to `0x03005858`, bit 1 to `0x03000050`, bits
3–4 to `0x030057B0`, and the mask to `0x03005594`.

### And the nibbles are not the loader's doing

Neither routine holds a loop over 38 nibbles. The only loops in the parser
are the eight-byte name (`cmp r7, #7`), the eighteen cars (`cmp r7, #0x11`)
and a five-byte copy in the unpacker. Yet the array at `+0x20E` is already
populated **700 frames into a boot**, before any menu is walked.

So the array is built by neither the parser nor the header unpacker. Section
5t finds the pair that does, and the search that worked was not a watchpoint
but a **pool-word search**: looking for the constant `0x20E` itself rather
than for the arithmetic that builds it.

## 5t. The 38 four-bit fields are 152 flags, and they are bought

Twenty-one screens, an offset sweep and both halves of the loader had failed
to say what this array is. What found it was searching for a **pool word
equal to `0x20E`** rather than for the idiom that builds one. Five sites name
it, and between them they answer everything.

| Routine | What it does |
|---|---|
| `0x12C9F4` | unpacks the five words at `+0x4BC` into 38 bytes at `+0x20E` |
| `0x12C974` | packs them back, for saving |
| `0x12B7CC` | `ctx[0x20E + field] \|= 1 << bit` |
| `0x12B820` | `(ctx[0x20E + field] >> bit) & 1` |
| `0x12B780` | clears all 38 |

**Section 5k is now cited rather than inferred.** Both halves loop to `0x25`
— thirty-eight fields — and shift by `(7 − slot) × 4`: five words, most
significant nibble first, exactly what the dead bits had implied.

### What the array is

It is **not** 38 values. The setter and the getter take a **field and a
bit**, so the array is **38 × 4 = 152 one-bit flags** — which is precisely
the 152-bit width section 5b's slice measured, and the reason planting 0
against 15 moved no screen: a consumer asks for one named flag, not for the
value of a nibble.

### What a flag is

The caller at `0x12B5A8` reads the points at `+0x0FC`, **subtracts four**,
writes them back, and then sets a flag; the getter guards it so it cannot be
bought twice. The garage's `EXHAUST` screen prints `COST: 4 PTS.`

So the 152 flags are **the catalogue of things bought with points**. The car
record (section 5m) holds what is *fitted*; this holds what is *owned*.

And the 18-bit field at `+0x1F4` has the same three routines against it — set
by bit, test by bit, clear — so it is a flag set too. Eighteen flags, and the
garage lists eighteen cars.

## 5u. Every flag, named

Section 5t found the 152 flags and what buys them. The purchase routine also
says what each one *is*: at `0x12B4BA` it indexes a table at **`0x78E184`**
with **12-byte records** and takes byte **+8** as the flag's field, while the
bit is the item's level less one.

~~98 records~~ — **94 records name all 38 fields** (section 5v counts them
from the table in front of them; 98 was a guess that passed a weak check). A
flag `(field, bit)` means *this part, at level bit + 1, is owned*:

| Fields | Category | Parts |
|---|---|---|
| 0–3 | `EXHAUST` | `AIR INTAKE`, `EXHAUST`, `HEADERS`, + bonus |
| 4–7 | `ENGINE` | `VALVETRAIN`, `SECONDARY`, `FUEL SYSTEM`, + bonus |
| 8–11 | `DRIVETRAIN` | `CLUTCH`, `TRACTION`, `GEARING`, + bonus |
| 12–15 | `CHASSIS` | `WEIGHT`, `STIFFNESS`, `REINFORCEMENT`, + bonus |
| 16–18 | `RIMS & TIRES` | `TIRES`, `RIMS`, + bonus |
| 19–22 | `TURBO` | `TURBO & HOUSING`, `INTERCOOLER`, `BOOST CONTROL`, + bonus |
| 23–26 | `SUSPENSION` | `SHOCKS`, `STABILIZERS`, `MOUNTS`, + bonus |
| 27–30 | `BRAKES` | `ROTORS`, `CALIPERS`, `PADS`, + bonus |
| 31–34 | `CONTROLS` | `INPUTS`, `INSTRUMENTS`, `ECU`, + bonus |
| 35–37 | `NITROUS` | `DELIVERY`, `OPTIMIZATION`, + bonus |

Ten categories — ~~the eight the `PERFORMANCE` screen draws, plus `CONTROLS`
and `NITROUS`, which it does not.~~ **the `PERFORMANCE` screen draws all ten**
(`PERFORMANCE_GROUPS`, `src/game/performance.c`): eight rows at once, the last two with `DOWN`.

### The percentages are built to land on 100

Each record carries what its level is worth, and **every category sums to
exactly 100**: the eight with three parts give 30 + 30 + 30 + 10, and the two
with two parts give 43 + 43 + 14. That is the arithmetic behind section 5m's
reading of the `PERFORMANCE` bars, confirmed from the table that feeds them.

`catalogue()` decodes the table and `flag_means(rom, field, bit)` names any
one of the 152 flags.

### What this does not settle

~~Which byte of a record is the **price** is not established — the purchase
seen subtracts a literal 4, while the records carry a halfword at `+4` taking
a handful of values.~~ Section 5v: there is no price byte. ~~And the two
categories the garage does not draw were never reached on screen.~~ **The garage draws them too**,
below the eighth row.

## 5v. The price is not in the record, and the table in front of it

Section 5u left the price open because a record carries a halfword at `+4`
that *looks* like money. It is not money, and the reason the question had an
answer at all is the table that sits **immediately in front of** the
catalogue.

### The ten categories are a table of their own

`0x78E10C` holds **ten 12-byte records** and ends at `0x78E184`, exactly
where the catalogue begins. The drawer at `0x121226` reads three of its
fields and says what they are:

| Offset | Width | Meaning | Values |
|---|---|---|---|
| `+0` | halfword | name string id | `EXHAUST` … `NITROUS`, in the garage's order |
| `+4` | halfword | first catalogue record of this category | 0, 10, 20, 30, 40, 47, 57, 67, 77, 87 |
| `+6` | byte | parts | 3, except `RIMS & TIRES` and `NITROUS` at 2 |
| `+7` | byte | levels | 3 throughout |

At `0x121240` the code computes `first + parts * levels` — which is **the
bonus record**, the one after the parts. So a category's records run
`first … first + parts * levels`, the last of them being the bonus, and they
abut the next category with no gap.

**This counts the catalogue.** The last category starts at 87 with 2 parts
and 3 levels, so its bonus is record 93 and there are **94 records**, not the
98 section 5u carried. The data agrees twice over: all 94 records hold `0` at
`+2` and `1` at `+10`, and the word just past the end holds `259` and `3`.
The old figure was never measured — it passed only because the bytes after
the table happen to hold a value below 38 at `+8`, which was all the check
asked.

The same `+4` is read by the screen's own drawer at `0x121774`, which puts
the category (`+0x800` in the context), its first record (`+0x46E`), the
cursor's row inside it (`+0x3F8`) and the highlighted part's nibble field
(`+0x472`) side by side in RAM.

### The price is a literal 4, for everything

The purchase routine `0x12B464` takes a record index and a level. Before it
touches the flag it tests the player's points:

- `0x12B54C` `adds r0, #0xfc` — the points, at the context's `+0x0FC`.
- `0x12B550` `cmp r0, #3`, then `bhi` — **at or below 3 and the sale is
  refused**, with message `0x124`.
- `0x12B5AE` `subs r0, #4` — and that is the whole of the price.

No field of the record enters the arithmetic. **Every one of the 94 items
costs four points**, which is what the garage prints as `COST: 4 PTS.` on
every part it offers.

### So what is the halfword at `+4`?

Not the price, and nothing reads it:

- It takes **three values only**: 350, 250, 100.
- It is fixed by the part's **slot** in its category and is **identical
  across that part's three levels** — 350 / 250 / 100 for slots 0 / 1 / 2,
  100 for every bonus, with `NITROUS` using 250 / 100 for its two parts and
  `RIMS & TIRES` using 350 / 250.
- Of the **sixteen** sites that load `0x78E184`, not one indexes `+4`. They
  read `+6`, `+7` and `+8`. The three instructions in the whole image that
  read a `+4` at this stride — `0x11AE38`, `0x12122A`, `0x121774` — index the
  **category** table instead.

A price that does not rise with the level is not a price. It is recorded here
as an **unread column with a measured pattern**, and left unnamed. **The sources agree**:
`unusedValue` of `struct SaleRecord`, and the price is `PART_PRICE`, 4 (`src/game/shop.c`).

### And `+7` is the gate

Found on the way, because it was the other column the code reads. Byte `+7`
holds `(level − 1) × 30` on all 84 part records and `0xFF` on all ten
bonuses. Both of its readers — `0x121F2C` and `0x122310` — pass it to
`0x12B164`, which is four instructions long:

```
movs r3, #0x9d ; lsls r3, r3, #2   ->  the context's +0x274
ldrb r1, [r1]  ; cmp r0, r1 ; bhi  ->  true when the value is <= it
```

So a part's level becomes available once the byte at `+0x274` reaches thirty
times the level below it, and a bonus — `0xFF` — is never offered through
this gate. ~~What increments `+0x274` is not established.~~ **A career event won increments it**
(section 5w). A bonus comes from a mini-game instead: `MiniGame_AwardPart`
(`src/game/engine_tuning.c`) gives it when the career's target is beaten.

`categories()` decodes the first table, `catalogue()` the second, and
`catalogue_gate(level)` reproduces the gate byte.

## 5w. The gate's progress byte, and the three ladders that hang off it

Section 5v ended on a byte it could not name: the upgrade gate compares a
part's `(level − 1) × 30` against the byte at the context's `+0x274`, and
nothing said what put a value there. It is the **career's progress counter**,
it lives in the save, and there are **two** of them.

### Eight sites, and they settle it between them

`0x274` is never a literal pool word in this image. It is always built as
`movs rX, #0x9d` then `lsls rX, rX, #2`, and that pair appears at exactly
**eight** sites — three writers and five readers:

| at | what it does |
|---|---|
| `0x12ADEE`–`0x12ADF2` | `ldrb` / `adds r0, #1` / `strb` — **up by one** |
| `0x12B03C` | stores the reset value, beside `+0x275`, `+0x276`, `+0x278` |
| `0x12B07A`, `0x12B2A0` | `movs r1, #0x64` — **forced to 100**, in two routines |
| `0x12B16E` | the upgrade gate's tester |
| `0x12AE06` | compared against a record's `+7` in a 44-record loop |
| `0x12AEEE` | `cmp r0, #0x1e` — **thirty**, tested on its own |
| `0x12C4E2` | masked with `0x7F` — seven bits, into the save |

A counter that resets to zero, rises by one, is forced to 100 and is tested
at 30 is a **0..100 progress value**, and the gate's `(level − 1) × 30` reads
off it as thirty per level.

### It is the seven-bit header field — and there are two of them

The pack and the unpack are both short enough to quote whole.

Out, at `0x12C4E8`:

```
ldrb r1, [ctx + 0x274]     ands r1, #0x7f     lsls r1, r1, #2
ldrh r2, [ctx + 0x4AC]     ands r0, #0xfffffe03     orrs r0, r1     strh
```

In, at `0x12C818`:

```
ldrh r0, [ctx + 0x4AC]     lsls r0, r0, #0x17     lsrs r0, r0, #0x19
strb r0, [ctx + 0x274]
```

`0x1FC` is bits 2..8; `<<23` then `>>25` is the same seven bits read back.
And twenty-six bytes later, at `0x12C884`, the unpacker does it again for a
**second** counter:

```
ldrb r0, [ctx + 0x4AD]     lsrs r0, r0, #1     strb r0, [ctx + 0x275]
```

Byte `+0x4AD` is the halfword's top half, so `>>1` is bits 9..15. The
header's **first halfword** is therefore accounted for exactly:

| bits | what |
|---|---|
| 0 | the loader's own flag |
| 1 | a flag, unpacked to `+0x74D` |
| 2–8 | the **parts and looks** progress, to `+0x274` |
| 9–15 | the **car** progress, to `+0x275` |

1 + 1 + 7 + 7 = 16, with nothing left over.

**A correction.** ~~The six-run bit slice recorded one seven-bit value, at
header bit 8, reaching `+0x274`.~~ The instructions say there are two, at
bits 2 and 9, and that the first of them is the one reaching `+0x274`. The
slice's field is **superseded, not refined**: it was six bits out of place
and it merged a pair. `progress()` and `set_progress()` read and plant both.

### What advances it: an event won, and nothing else

Both counters are raised by their own routine — `0x12ADE0` for the first,
`0x12AD08` for the second — and both are called back to back from one place,
`0x12BB76`, inside the results screen at `0x12BA34`. That screen draws
`EVENT WON!` or `EVENT FAILED`, and the reward path is guarded twice:

- `0x12BA9E`: the event just raced must equal the byte the discipline's own
  counter is sitting on, or the whole reward is skipped;
- `0x12BAA8`: the win test at `0x12C230` must return non-zero.

Only then does the game pay out:

1. `0x12BAB4`–`0x12BAC0`: a byte from a five-entry table at **`0x78E614`**,
   indexed by discipline, added to the points at `+0x0FC`. All five hold
   **eight** — so **one event won buys exactly two of section 5v's
   four-point parts**.
2. `0x12BACA`: the discipline's own counter, one of the header's last five
   bytes (59..63, copied to `+0x499`), up by one.
3. `0x12BB76`: both progress counters, up by one, each announcing what it
   unlocked.

### Three ladders, four tables in a row

Each advance routine walks its own table and announces every record whose
threshold **equals** the new value, as `UNLOCKED: <name> LEVEL n`. The tables
run head to tail into the ones section 5v found:

| at | records | stride | what |
|---|---|---|---|
| `0x78DE34` | 18 | 8 | the **cars** |
| `0x78DEC4` | 44 | 12 | the **visual customisation** |
| `0x78E10C` | 10 | 12 | the upgrade categories (section 5v) |
| `0x78E184` | 94 | 12 | the upgrade parts (section 5v) |

**The cars.** A name id at `+0`, a constant 10 at `+4`, the progress value at
`+6`, a flag at `+7`. **The 10 is the price in points, and the flag marks the five NFS cars**
(`struct CarRecord`, `include/global.h`).
Two cars sit at 0 — the starters — and the thresholds
climb to 80. One sits at **99**, and that is where section 5l closes: the
car-side tester at `0x12B184` compares `+6` against `+0x275` *except* for a
value of 99, which it answers by testing the distance driven at `+0x75E`
against 499. **The car five hundred miles awards is the single record on the
ladder carrying 99**, which the spec can now name from the table rather than
from one observation.

**The visual customisation.** Eleven categories of four levels, in the
upgrade catalogue's own 12-byte shape: name id at `+0`, the progress value at
`+7`, the category at `+8`, the level at `+9`, and at `+10` **how many
choices that category offers** — constant across its four levels.

| category | choices | levels open at |
|---|---|---|
| `FRONT BUMPER` | 4 | 11, 39, 63, 99 |
| `REAR BUMPER` | 4 | 12, 40, 64, 99 |
| `SIDE SKIRT` | 2 | 13, 41, 65, 99 |
| `SPOILER` | 6 | 5, 35, 77, 99 |
| `RIMS` | 5 | 1, 31, 51, 61 |
| `VINYLS` | 10 | 25, 55, 71, 74 |
| `PAINTS` | 16 | 0, 19, 69, 99 |
| `TINTS` | 16 | 0, 7, 36, 99 |
| `HOOD SCOOP` | 2 | 15, 45, 68, 99 |
| `ROOF SCOOP` | 2 | 29, 60, 75, 99 |
| `NEON` | 2 | 23, 49, 66, 99 |

The values rise with the level in all eleven. ~~**Nine** of the eleven top
tiers carry the 99 sentinel, so most of the fourth level is behind the five
hundred miles — but not all of it: `RIMS` opens at 61 and `VINYLS` at 74.~~ **Nine of the eleven top
tiers hold 99, and here it is no sentinel**: a look is tested against the number of events won alone
(`Catalogue_TestGate`, `src/game/progress_gates.c`), which stops at 80, so the five hundred miles do
not open them. Nor would they add anything: `sPartLevelSteps` (`src/data/part_groups.c`) gives these
nine no choice at level 4. `RIMS` opens at 61 and `VINYLS` at 74.
That exception is in this spec because the check written for "all eleven"
failed on it.

### Which counter gates what

Measured by following each table's readers, not by assuming the pair move
together:

- the visual table's `+7` is read at `0x120D38`, `0x121072`, `0x12AE0C` and
  `0x12B5FC` — the first two are callers of `0x12B164`, which tests
  **`+0x274`**;
- the car ladder's `+6` is read at `0x12AD40`, `0x12B3A2` and `0x12B740` —
  the last two are the only callers of `0x12B184`, which tests **`+0x275`**.

So `+0x274` gates the upgrade parts *and* the visual items, and `+0x275`
gates the cars. The reset and both unlock-all routines write them together,
which is why the pair reads as one number in play.

And at exactly 30 the first routine draws `UNLOCKED:` + `PERFORMANCE` +
`LEVEL 2` — the gate's own `(2 − 1) × 30`, said out loud by the game.

`car_ladder()` and `visual_catalogue()` decode the two new tables.

## 5x. The event won, in the emulator

Sections 5v and 5w are read off instructions. This one is a **race**: the
career's first drag event, driven and won in mGBA, with the context and the
save sampled on either side. Everything 5w predicted happened, one reading
of 5w's own was wrong, and two open questions closed.

### Getting a win at all

The event is `MAIN STREET DRAG 1` — the event table gives it **one lap
against one opponent**, the shortest race the career offers. Two things had
to be right:

- **The throttle alone loses.** Holding `A` redlines on the line: the car
  never moves, the speed box stays at `000`, a blown-engine icon appears and
  the results read `POSITION: N/A` / `EVENT FAILED`. The gauge has to be read
  every twelve frames and `R` pressed when the revs are up — which is what
  section 5n's `hold_a_race` already did.
- **The profile decides the race.** The same inputs win with the points
  planted at 1023 and **lose with them at 100**, at every shift threshold
  tried. The header seeds the race, so a loss is a loss and not a
  refutation. The winning run is reproducible to the frame: 2,784 frames,
  112 shifts, three runs identical.

The won race draws `EVENT RESULTS — EVENT: DRAG, POSITION: 1, TIME: 00:41,
EVENT WON!` over `1 DRIVE 00:41` and `2 DUKE 00:48`.

### A correction, caught by the run

~~A win requires the race-state byte at `+0x755` to be 8.~~ It is the
opposite. `0x12C230` calls three one-line predicates — `0x810BC10`,
`0x810BC30` and `0x810BC50`, testing **8**, **9** and **10** — and returns
"not won" for all three; only a state that is none of them reaches the
position comparison. The lost runs settled at **8**. The won run settled at
**4**.

### What the win paid

Sampled in the screen context, before and after:

| | before | after |
|---|---|---|
| points, `+0x0FC` | 1023 | **1031** |
| parts progress, `+0x274` | 10 | **11** |
| car progress, `+0x275` | 8 | **9** |
| disciplines, `+0x499` | `[0, 0, 0, 0, 0]` | **`[1, 0, 0, 0, 0]`** |

Eight points, both counters up by one, and the DRAG discipline's own counter
up by one — the three steps 5w read at `0x12BAB4`, `0x12BACA` and
`0x12BB76`, in that order.

### The two announcements

The results screen then showed them one after the other, in the order the
code calls the two routines:

1. **`UNLOCKED: FRONT BUMPER LEVEL 1`** — the looks table's `FRONT BUMPER`
   level 1 carries 11, and the first counter had just reached 11.
2. **`UNLOCKED: Toyota Celica`** — the car ladder's `Toyota Celica` carries
   9, and the second counter had just reached 9.

And with the first counter planted at 29 instead of 10, the same win drew
**`UNLOCKED: PERFORMANCE LEVEL 2`** — the upgrade gate's own
`(2 − 1) × 30`, said by the game at exactly the value section 5v derived from
a `cmp r0, #3` and a `subs r0, #4` four months of reading apart.

### What the save then took

One press later the header is packed back, and the ten bytes it writes are
each one 5w named:

| byte | before → after | what |
|---|---|---|
| 0, 1 | `41,16` → `45,18` | the halfword's bits 2–8 and 9–15: **10 → 11** and **8 → 9** |
| 2, 3 | `255,255` → `7,252` | the ten-bit points field |
| 36 | 1 → 2 | a three-bit unlock entry, section 5q's 0..5 counter |
| 42 | 244 → 246 | `DISTANCE DRIVEN`, 500 → 502 |
| 44 | 0 → 2 | `NUMBER OF COLLISIONS` |
| 54 | 0 → 156 | `FASTEST SPEED`, 156 MPH |
| 59 | 0 → 1 | **the DRAG discipline's counter**, the first of the header's last five bytes |
| 500 | — | the checksum, still valid |

Byte 59 is the one worth pausing on: section 5w placed the discipline
counters at header bytes 59–63 purely from `0x4E7 − 0x4AC`, and the save
wrote byte 59 and nothing else in that range.

**A reward can overflow.** The points are a *word* in the context and a
**ten-bit field** in the save: 1023 + 8 is 1031 live, and the packed field
took **7**. Nothing clamps it.

### The five-hundred-mile car is the `Nissan Skyline`

Section 5l planted five hundred miles and a car appeared; section 5w said
from the ladder that it must be the one record carrying the 99 sentinel,
which is record 0, `Nissan Skyline`. Opening the career's `GARAGE` with the
miles planted and both counters at zero draws:

> `GARAGE — Nissan Skyline — YOU OWN THIS CAR`

and the control, the same screen with the miles at zero, draws:

> `GARAGE — ???? — CAR IS LOCKED`

Named from the table, confirmed on the screen, with a control.

`drive_career.py` runs the race and the garage; `--check` asserts this
section's measurements against section 5w's constants without an emulator.

## 5y. The event record's last four bytes, and what locks an event

The 80 event records at `0x78D9D4` carried four bytes nothing had a reader
for: `+6`, `+11`, `+12` and `+13`. A sweep for the table's readers had found
only `+0`. The sweep was wrong, not the table.

### Why the first sweep saw nothing

The sweep followed the register that receives `base + index * stride` through
register-to-register adds. A 14-byte stride is open-coded — `index << 3`,
`− index`, `<< 1` — and the *later fields* are then reached with
`adds rN, #k` before the load. Carrying an **offset** with each tracked
register instead of a bare set of registers turned 1 column into 13:

| offset | read at |
|---|---|
| `+1` … `+5` | two sites each — the fields already named |
| `+6` | `0x12B246` |
| `+7` … `+10` | the reward routine at `0x12AC6C` |
| `+11` | `0x12ACDE`, `0x12ACF0` |
| `+12` | `0x12B982` |
| `+13` | `0x12B998` |

### `+6` and `+11` are race flags, and they share one word

`0x12B238` is four instructions of consequence:

```
ldrb r0, [event + 6]   cmp r0, #0   beq  -> return 0, nothing set
bl 0x8143ECC           movs r1, #1  ands r1, r0      ; one bit of a number
                       orrs r0, #0x40   or   orrs r0, #0x80
```

Both arms OR their bit into the word at the context's **`+0x260`** and return
it. So `+6` says *this event picks between two race flags at random* — which
of the two is not the record's business. **Ten events carry it, every one a
circuit**: 36, 42, 44, 54, 56, 63, 64, 73, 77 and 79.

`+11` is OR'd into the **same word** at `0x12ACF0`, and kept as a byte of its
own at `+0x280`. Three events carry **16**, which is bit 4: 33, 40 and 47.

~~What any bit of that word *means* is not established.~~ **No bit has an effect**: the word is
saved, and only `Career_TestFlags` (`src/game/progress_gates.c`) tests it, which nothing calls.
It is the same word the
header's five-bit field unpacks into, so the save and the event write flags
into one place.

### `+12` and `+13` are what the race hands the opponents

Neither stays in the record: the setup at `0x12B8DE` copies both into
globals, and the globals' *other* writers are the argument.

| | `+12` | `+13` |
|---|---|---|
| written to | `0x03006164`, **plus 16** | `0x03006150`, as it is |
| a random or a custom race sets | 112 (`0x11E7FA`, `0x11FCCC`) | **−1** |
| ~~another path~~ the garage's scene sets (`GarageScene_Open`, `src/game/race_open.c`) | 256 (`0x1013C0`) | 0 |
| read by | `0x129D7A` | `0x12D248` |

`0x12D248` is the telling one: it loads the global, **returns at once if it
is negative**, and otherwise writes that one value into **nine consecutive
words** of a structure. A parameter with a "not set" sentinel that is then
copied to nine slots is a per-opponent value, and the columns agree: (**The slots are ten, one a
group of parts, of each car's own structure**: `gForcedPartLevel`, `src/game/car_entity.c`. At -1 an opponent is
given the first car's own ten levels.)

- `+12` is **zero on exactly the fifteen `DRIFT` events** — the one
  discipline whose every event has `opponents = 0` — and **non-zero on every
  one of the 55 events that has opponents**.
- `+13` climbs **0 … 100** with the event number inside each list (`DRAG` by
  sevens; the last circuit list 70, 80, 90, 100) and is zero on `DRIFT` and
  on the first event of each other list — events 0, 31, 32 and 33.

**That they are the opponents' difficulty is a reading, not a measurement.**
No race was run with one of them changed and nothing else. Two events that
differ in `+13` alone do not exist in the drag list: 3 and 10 share `+12` but
differ in track and opponent count, and event 10's race blew the engine on a
different track before producing a time. The discriminating experiment is
named in the limits.

### What a win opens is the next event

(NFSU2 batch 594, over the whole table.) `+7` and `+8` of an event are the unlock
entry of the **next event of its list** and that event's place among the five of its
entry, on 75 of 75; the last event of each of the five lists holds `0xFF`. `+9` and
`+10` would open a second one: only event 13 names it, entry 0 at level 0, which
raises nothing.

### And what locks an event

Chasing those columns through the career turned up the lock, which had been
assumed and never read. At `0x124BD6`:

```
r1 = ctx[0x3FA] + (signed) ctx[0x3F8]      ; the list's window plus the row
r0 = ctx[0x499 + ctx[0x04C]]               ; that discipline's own counter
cmp r1, r0 ; bgt  -> EVENT IS LOCKED       ; and 0xFF locks it too
```

It is **not** the three-bit unlock entries and **not** the career progress
counter: planting either left the message on screen. It is the discipline's
own 0..15 counter, the one the reward step raises — section 5x's byte 59.

Measured live, at the drag list: `window 0`, `row 6`, counter `3` → locked;
with the counter planted at 14 the same list opened every event.

Two things about that list are worth writing down for the next driver:

- **a tap moves the cursor two rows**, because the key repeat fires inside
  the hold, so counting presses selects the wrong event;
- **the cursor opens on the current event**, not on the first.

Reading `window + row` out of RAM after each press solves both, which is what
`drive_career.py --event` now does.

## 5z. The opponents' speed, measured

Section 5y read `+13` as a per-opponent parameter and said plainly that it
was a reading. This measures it, by racing **one event four times** with
that one value held at a chosen number and nothing else touched.

### The window a poke needs

The value is not read where it is written. `0x12B998` copies the record's
`+13` into the global at `0x03006150` when the race is set up, and
`0x12D248` consumes it later, during the load, skipping everything if it is
negative. So there is a window — after the setup, before the consumer — and
a poke only has to survive it.

Rather than find the exact frame, the driver writes the value on **every
frame of the load** and stops the moment the race HUD appears. The libretro
core hands out raw host pointers for its memory maps, so the write is a
`memmove` into the right one.

The first run is the **control**, with nothing written. At the first racing
frame the global held **21** — which is `MAIN STREET DRAG 3`'s own `+13`.
That is what ties everything below back to the record byte rather than to
the global alone.

### Four races, one event, one number

`MAIN STREET DRAG 3`, two opponents, the same planted profile and the same
gauge-driven inputs every time:

| held at | `DUKE` | `STEELE` | `DRIVE` (us) |
|---|---|---|---|
| 0 | **00:40** | **00:41** | 00:44 |
| 21 — the record's own | **00:38** | **00:39** | 00:43 |
| 50 | **00:35** | **00:36** | 00:42 |
| 100 | **00:30** | **00:32** | 00:44 |

Both opponents get **strictly faster** at every step, together, by about ten
seconds across the range — a tenth of a second per unit. The player's own
time wanders between 42 and 44 with the shift timing and shows no trend at
all, which is the half of the evidence that rules out "the poke made the
whole race faster".

**`+13` is the opponents' speed**, on a 0..100 scale, and the career's
ladders — `DRAG` by sevens, the last circuit list 70, 80, 90, 100 — are the
difficulty curve, written out event by event.

### And `+12` is the same kind of thing

The other column has its own global, `0x03006164`, and takes the record's
`+12` **plus sixteen**. Held the same way, across the same event:

| held at | `DUKE` | `STEELE` | `DRIVE` (us) | our top speed |
|---|---|---|---|---|
| 64 | **00:42** | **00:43** | 00:44 | 156 |
| 104 — the record's own 88 + 16 | **00:38** | **00:39** | 00:43 | 156 |
| 160 | **00:36** | **00:36** | 00:42 | 156 |
| 256 | **00:34** | **00:35** | 00:43 | 156 |

The same signature: both opponents faster at every step, the player's time
flat at 42–44 and **the player's own fastest speed exactly 156 in all eight
races of both ladders** — a number the game writes into the save itself, so
it needs no reading off a screen.

So **both columns set the opponents' speed**, on different scales: about a
tenth of a second per unit for `+13`, about four hundredths for `+12`. ~~Which
*mechanism* each one is — a skill, a power multiplier, something else — is
not established;~~ **Batch 702 has the mechanism**: `+12`, plus 16, is `gDriveScale`, which
multiplies the engine's force in 256ths (`src/game/asm/car_drive_to_aim.s`, `src/game/body_math.c`);
`+13` is the level given to every part of the car.
what is measured is the effect and the direction.

A fifth run held `+12`'s global at 40 and is **not** in that table. The
player's car hit the traffic, the speed fell from 146 to 77 and the race
ended with no times at all. A run that crashed is not a data point, so the
low end is probed no further down than 64.

### What this does and does not settle

It settles both columns' **effect**. It does not say what either one is
inside the simulation, it does not test whether they interact — every run
held one and left the other at its natural value — and it was measured on
one event, one discipline and one car. Whether a unit is worth the same
fraction of a second on a circuit is untested, since nothing here can drive
one.

`drive_career.py --force-a` and `--force-b` run them, and the control is the
same command without either flag.

## 5aa. The race-flag word is written and never read

Section 5y left the word at the context's `+0x260` with three writers and no
meaning: the save's five bits unpack into it, an event's `+11` ORs a fixed
bit, and its `+6` ORs one of two bits at random. This asks what any of them
is *for*, and the answer is **nothing**.

### Five routines, and three of them are unreachable

Besides the save's own pack and unpack, five routines touch the word:

| at | what it does | callers |
|---|---|---|
| `0x12AC68` | the rewards routine; ORs `+11` in | **1** |
| `0x12B238` | the picker; ORs one of `+6`'s two bits | **0** |
| `0x12B074` | sets the whole word to −1 | **0** |
| `0x12B334` | sets the whole word to −1 | **0** |
| `0x12B14C` | `return ctx[0x260] & mask` — its **only** consumer | **0** |

Three of the writers and **the single reader** are unreachable: no `bl`
targets them anywhere in the code region, and none of their addresses
appears as a word anywhere in the image, so they are not in a pointer table
either.

So **`+6` is a dead column.** The one routine that reads it is never called,
and the bits it would set are never tested by anything. `+11` is live — the
rewards routine runs on a win, from `0x12BB82`, right after the two progress
advances — but its bit is never read either.

### A correction about how that was nearly got wrong

The rewards routine was first searched for callers at `0x12AC6C`, which is a
pool-load site **four bytes inside it**, and came back with zero. That read
as "dead" and would have been written down as such. Its prologue is at
`0x12AC68`, and from there it has a caller.

**A caller search is only as good as the entry address it is given.** Find
the prologue first; a `push {…, lr}` scan backwards costs nothing, and for a
leaf with no prologue the literal pool before it marks the boundary.

### And the measurement agrees

The word was held across the load of two races — a drag event and a circuit
event, the latter one of the ten that carry `+6` — at **`0x00`, `0x40`,
`0x80` and `0xFF`**, which are the two bits the dead picker chooses between
and both extremes.

Every frame came back **byte for byte identical**: 243 frames on the drag
race, 120 on the circuit, against each other and against the untouched
control, with the same finishing times and the same top speed.

One check makes that sound rather than circular. The untouched circuit run
read **0** from the word at the first racing frame — which at first looked
like the experiment's undoing, since a value written *after* the poking
window would have overwritten it. It is the opposite: the picker is dead, so
nothing ever sets those bits, and the word kept the forced value for the
whole race.

### A dead flag that is nonetheless saved

`+11`'s bit is 16, which is **inside the five bits the save packs**, while
the picker's `0x40` and `0x80` are not. So a flag that nothing reads is
still written into the player's profile on a win and carried from one
session to the next — which is why section 5b's bit slice found a five-bit
field there in the first place.

## 5ab. The screen context, counted

Twenty-odd sections of this spec have named a field of the screen context
one at a time — the points, the catalogue gate, the 152 flags, the career
counters, the list cursor, the race state. None of them ever asked **how
many fields there are**. This counts them, and the number is humbling.

### The sweep

The context is reached through a pointer at `0x030058AC`. `map_context.py`
finds every pool word holding it, the `ldr` that loads it, the dereference
that turns it into a base, and then carries an **offset** with each register
so that `adds rN, #k` before a load is reported as `+k` — the same fix that
turned one event-record column into thirteen in section 5y.

| | |
|---|---|
| offsets touched | **370** |
| load and store sites | **2,107** |
| read only | 40 |
| written only | 144 |
| both | 186 |
| highest offset | `0xDEC` |
| **named by this project** | **22 — six per cent** |

That last row is the point of the exercise. Everything this spec has
established about the screen context covers roughly one field in twenty.

### Two things the count caught

A map is worth having because it **disagrees** with you.

- ~~The selected upgrade category is at `+0x800`.~~ It is at **`+0x400`**.
  The drawer builds the offset with `movs r5, #0x80 ; lsls r5, r5, #3` at
  `0x121762`, which is 0x400. The sweep listed `0x800` as a name with no
  site behind it, which is exactly what a wrong name looks like.
- The sweep itself was missing `adds`'s mirror. Teaching it `subs rN, #k`
  took it from 366 offsets to **370** — the lock's own `subs r6, #2` builds
  one of them.

A name with no site is a wrong name or a blind spot, and there is no third
option. It is worth running the map after every batch of naming for that
reason alone.

### The live pass

Ranking offsets by how busy they are says which to look at, not what they
hold. Stepping one list and reading seven bytes after every press settles
that in a single run:

| offset | sites | 8 → 5 → 8 |
|---|---|---|
| `+0x3F8` | 183 | **8, 7, 6, 5, 6, 7, 8** |
| `+0x3FA` | 41 | 6 throughout |
| `+0x3FB` | 44 | 15 throughout |
| `+0x411` | 51 | 1 throughout |
| `+0x04E` | 73 | 0 throughout |
| `+0x414` | 36 | 255 throughout |
| `+0x46D` | 43 | 2 throughout |

Exactly **one** of the cursor's seven busiest neighbours is the cursor.
That is six plausible candidates ruled out for the price of one run, and it
confirms `+0x3F8` from the other side: section 5y read it out of the lock's
arithmetic, and here it moves.

`+0x04C` was read on three lists and gives **0** on `DRAG`, **2** on
`CIRCUIT LEVEL 1` and **3** on `CIRCUIT LEVEL 2` — the event table's own
list numbers, measured rather than inferred.

### And a name the control refused

`+0x3FB` is constant while the cursor moves and differs between lists, and
on the `DRAG` list it reads **15**, which is exactly how many events that
list has. "The number of entries in the open list" is a good name, it fits
44 sites, and it is **wrong**: on the 20-event `CIRCUIT LEVEL 2` list it
reads **18**.

So it is per-list, it is not the count, ~~and it stays unnamed.~~ **and section 5ag names it**:
`menuEnd`, the first row not shown.
The second
list cost one run and stopped a plausible name from entering this spec.

## 5ac. The busiest field, named by prediction

Section 5ab ranked 370 context offsets by how many instructions touch them
and left the top of the list unnamed. The busiest of all that is not the
cursor is **`+0x4E`, with 73 sites** — and its writer was already in this
spec, unread.

### One byte, three fields

The race setup at `0x12B8DE` builds it out of the event record, one field
at a time, each with its own mask:

```
ldrb r0, [event + 2]   ; laps
movs r1, #0xf ; ands r1, r0 ; (mask ~0x0F) ; strb      -> bits 0..3
ldrb r0, [event + 4]   ; opponents
ands #3 ; lsls #4      ; (mask ~0x30) ; strb           -> bits 4..5
ldrb r1, [event + 3]   ; traffic
lsls r1, #6            ; (mask 0x3F)  ; strb           -> bits 6..7
```

4 + 2 + 2 = 8 bits, with nothing left over. And five bytes below it,
`+0x49`'s **bit 7** takes the event's `direction` the same way
(`lsls r1, #7`, mask `0x7F`).

The readers agree: `0x109226` pulls bits 0–3 out and merges them into
another structure, `0x1123E4` writes bits 4–5 into two globals, and
`0x10927A` takes the top two with `lsrs r0, r0, #6`.

### Predicted, then measured

The event table gives `MAIN STREET DRAG 1` one lap, one opponent, traffic 1,
direction 0, and `MAIN STREET DRAG 3` one lap, **two** opponents, traffic 1,
direction **1**. So the byte must read:

| event | laps | opponents | traffic | direction | `+0x4E` | `+0x49` |
|---|---|---|---|---|---|---|
| 0 | 1 | 1 | 1 | 0 | **81** | **0x00** |
| 3 | 1 | 2 | 1 | 1 | **97** | **0x80** |

Both numbers were written down **before** the races. Both came back exactly:
81 and 97, 0x00 and 0x80.

That is the difference between this section and a reading. Two events, two
different values in each byte, predicted from a table and confirmed in the
emulator — a control, not one measurement taken twice.

### The three behind it, ranked and not named

The next busiest are recorded by the **shape** of their sites, which is what
the next session should start from, and nothing more:

| offset | sites | what every site does |
|---|---|---|
| `+0x411` | 51 | `ldrsb` / `cmp #0` / `bne` / `movs #1` / `strb` — a **latch**: tested for zero and set to one before any key is read |
| `+0x248` | 45 | `ldrb` / `cmp #0` / `beq` — a **gate**, compared against zero and nothing else |
| `+0x46D` | 43 | `ldrb` / `subs #1` / `strb` — a **countdown** |

All three sat still while a list's cursor moved, so none of them is cursor
state. What any of them *gates*, *counts* or *latches* is not established,
and the shapes above are deliberately as far as this spec goes.

## 5ad. The latch: a screen's setup, held shut

Section 5ac ranked `+0x411` by the idiom its 51 sites share — tested for
zero, set to one — and refused to name it. This names it, by holding it.

### What the idiom turns out to be

Every one of those sites is the **head of a screen's handler**, and the
shape is always the same. The garage's catalogue drawer at `0x121746` is
typical:

```
ldrsb r6, [ctx + 0x411]
cmp r6, #0 ; bne <past the whole body>     ; already done -- skip
movs r0, #1 ; strb r0, [ctx + 0x411]       ; claim it
... read the selected category, the first record, the highlighted field ...
```

So the guarded body is the screen's **one-time setup**, not a per-frame
action. And `0x122522` is the other half:

```
if [0x03005540] != 0:  ctx[0x411] = 0 ;  [0x03005540] = 3
```

— cleared when a screen change is asked for, so the next screen's setup
runs once and then latches itself shut.

### Held shut, and the screen comes up uninitialised

Walking to the career's `DRAG` list with the byte **held at one** through
every frame, against the same walk untouched:

| | `+0x3F8` row | `+0x3FA` window | `+0x3FB` |
|---|---|---|---|
| control | 8 | 6 | 15 |
| held at 1 | **0** | **0** | **9** |

And the screen shows it. The control scrolled the window to the current
event and put the cursor on it — `MAIN STREET DRAG 5` at the top of the
visible nine, cursor on the last entry. The held run drew the list from
`MAIN STREET DRAG 1` with the cursor near the top: the list is *there*, but
nothing moved it to where the player left off.

That is the setup, skipped. **`+0x411` is "this screen has run its one-time
setup".**

### A measurement that needs every frame

The first attempt wrote the byte **once per keypress** and changed nothing —
not one pixel. That is not a null result, it is a miss: the window between
the clear at `0x122522` and the next screen's test is a handful of
**frames**, and a write that lands outside it is a write the game never
sees.

Writing between every frame is what made the difference visible. When a
forced value appears to do nothing, the first thing to check is whether the
write could have been in the right place at all.

### And a little about `+0x3FB`

It is **9** when the setup has not run and 15 when it has, so it is
initialised state rather than a constant of the screen — which section 5ab
could not tell. It still is not the list's length, ~~and it still has no name.~~ **and its name is
`menuEnd`** (section 5ag).

## 5ae. The gate, and the time limit behind it

`+0x248` was recorded in section 5ac as a shape: 45 sites, every one of them
`ldrb` / `cmp r0, #0` / `beq`, and nothing else. Following one of those
branches turned out to answer a bigger question than the byte's.

### What it chooses between

At `0x10848C` the gate picks one of two tables:

```
if ctx[0x248] != 0:
    event  = EVENT_INDEX[discipline * 2] + [0x03006484]   ; the global event
    limit  = [0x0877B8D8 + event * 4]
else:
    limit  = [0x0877B878 + ctx[0x4A] * 4] * [0x030058A4]
```

The two tables **abut**: 24 words at `0x877B878`, then 80 — which is
`EVENT_TOTAL` — at `0x877B8D8`.

And the tail says what the number is for:

```
elapsed = [0x030059C8] * 100 / 60        ; frames to centiseconds
if limit - elapsed < 0:  [0x03000058] = 9
```

So it is a **time limit**, in the save's own unit — centiseconds, the
`minutes × 6000 + seconds × 100` of section 4 — and running past it sets a
global to 9.

### The limits themselves

| discipline | limits, in centiseconds |
|---|---|
| `DRAG` | **6000** on all fifteen — a flat minute |
| `DRIFT` | **150** on all fifteen |
| `CIRCUIT LEVEL 1` | 12000, with 18000, 22500 and 30000 |
| `CIRCUIT LEVEL 2` | 12000, with 16500, 19500, 21000, 22500 |
| `CIRCUIT LEVEL 3` | 12000, with 15000 and 21000 |

Two minutes for a circuit, one for a drag, and a dozen longer exceptions.

~~**`DRIFT`'s 150 is a second and a half and cannot be a time limit.** Either
drift never reaches this reader or the word means something else there.
Nothing here settles which, and it is recorded rather than smoothed over.~~ **It is a time limit:
1:30 a lap.** `Race_SetTimeLimit` (`src/game/drift_score.c`) multiplies the word by the laps and by
60, and the display counts that in hundredths.

### Measured on both sides of its own question

The gate reads a byte, so it was read — in a career event race and in a
`RANDOM RACE` started from the front end, same cartridge, same driver:

| | `+0x248` | `+0x4A` |
|---|---|---|
| a career event | **1** | 3 |
| a quick race | **0** | 0 |

Exactly the two values the two branches need. So **`+0x248` says the race's
limit comes from the career's per-event table** — in plainer words, that
the race was started from the career.

A caution the same runs produced: read before the attract sequence has run,
the byte gave **20**. The context is not a structure until the game has
built it, and a value read too early is not a reading of anything.

## 5af. The last shape: a menu return stack

`+0x46D` was the last of section 5ac's three shapes — 43 sites, every one of
them `ldrb` / `subs #1` / `strb`, recorded as "a countdown". It is not a
countdown. It is the **depth of the menu's return stack**, and the shape was
the pop.

### The push gives the size away

At `0x11E1B2`:

```
n = ctx[0x46D]
cmp n, #0x13 ; bhi  -> refuse          ; the stack holds TWENTY
ctx[0x431 + n] = ctx[0x3F8]            ; the cursor's row
ctx[0x445 + n] = ctx[0x3FA]            ; the list's window
ctx[0x459 + n] = ctx[0x3FB]            ; the per-list byte
ctx[0x46D] += 1
```

And the pop at `0x126A34` is the mirror: refuse when the depth is zero,
decrement, then `ctx[0x412] = ctx[0x41D + n]` — restoring the **menu-stack
depth** section 5g named long ago.

So there are **four parallel arrays of twenty bytes** and then their depth,
end to end:

| at | twenty bytes of |
|---|---|
| `0x41D` | the menu depth |
| `0x431` | the cursor's row |
| `0x445` | the list's window |
| `0x459` | `+0x3FB` |
| `0x46D` | **how many are in use** |

`0x41D + 0x14 = 0x431`, and so on to `0x459 + 0x14 = 0x46D`. The arithmetic
closes.

**None of those four bases is a constant anywhere in the image.** The code
reaches them by adding to and subtracting from the depth's own offset —
`subs r4, #0x3C`, `subs r4, #0x28`, `subs r4, #0x14` — which is precisely
why the sweep in section 5ab had to carry an offset per register to see them
at all.

### Watched climbing

Walking into the career, reading both depths at each screen:

| screen | menu depth `+0x412` | stack depth `+0x46D` | `0x41D` |
|---|---|---|---|
| the main menu | 0 | 0 | 0 |
| the career | 15 | **1** | 0 |
| `UNDERGROUND CHALLENGE` | 17 | **2** | **15** |

One per screen, and the first entry ends up holding **15** — the menu depth
of the screen left behind. That is what a return stack is.

### And `+0x3FB`, at last placed

It is not named, but it is now **located**: it is saved and restored
alongside the cursor's row and the list's window, by the same push and the
same depth. Whatever it holds, it is per-screen list state of exactly that
family — which is more than section 5ab could say and still less than a
name.

With this the map has **no shapes left**: every offset it ranked above forty
sites is either named or, in the one case of `+0x3FB`, placed.

## 5ag. `+0x3FB`, and why its first name was refused

Three sections have circled this byte. Section 5ab measured it and refused
"the number of entries in the open list". Section 5ad found it is set by the
screen's setup. Section 5af found it is pushed and popped with the cursor
and the window. This reads the routine that writes it, and the answer
explains the refusal.

### One instruction settles it

In the career's list routine, at `0x124B3E`:

```
ctx[0x3FB] = ctx[0x3FA] + 9
```

The window, plus the nine rows a list draws. ~~**It is the last visible row.**~~ **Batch 702:** it is the row after:
the list draws from `menuScroll` up to `menuEnd`, which it leaves out (`src/game/events_list.c`).

A few instructions later the same routine clamps the other way — when the
cursor would run past the end it sets `ctx[0x3FA] = count − 9` and
`ctx[0x3FB] = count` — which is the same relation at the bottom of the list.

### Which is exactly why 15 looked like a count

| screen | window `+0x3FA` | `+0x3FB` | window + 9 |
|---|---|---|---|
| the `DRAG` list, 15 events | 6 | **15** | 15 |
| `CIRCUIT LEVEL 2`, 20 events | 9 | **18** | 18 |
| a list whose setup was held shut | 0 | **9** | 9 |

The 15 that made "the list's length" irresistible was a window of **6** and
nothing more. On the 20-event list the window was 9, and the byte read 18 —
the measurement that refused the name in section 5ab was refusing a
coincidence, and this is the coincidence.

### The byte is per-screen scratch

The relation is a property of the **list** screens. On the garage's car
screen the byte reads 0 where the relation would predict 9, and other
screens step it as a cursor of their own: several sites do `ldrb` /
`adds #1` / `strb` or `subs #1` and then play sound `0xD`, clamped at 6, 8
or 9 depending on the screen.

So `+0x3FB` is not one field with one meaning — it is a slot each screen
uses for itself, which is also why the menu's return stack saves it
alongside the cursor and the window. On a list it is ~~the last visible row~~ the first row not shown;
elsewhere it is whatever that screen wanted a byte for.

With it the map names **29** offsets and has nothing left that it ranked
above forty sites.

## 5ah. The race's phase machine

Section 5ae found a global that the time limit writes **9** into. The audio
spec's section 101 found the start countdown refusing to run unless the same
global holds **1 or 11**. It is the race's own phase, and it is worth one
section of its own because three sections have now bumped into it from
different directions.

### The census

Fifty pool words hold `0x03000058`. **43 sites read it and 20 write it**,
and the immediates they store are:

```
0, 1, 2, 4, 7, 8, 9, 10, 11
```

### Watched through a race

Sampled every twelve frames of a career drag race and recorded whenever it
changed:

| frame | phase |
|---|---|
| 12 | 2 |
| 36 | **0** |
| 60 | **11** |
| 192 | **2** |
| 2844 | **4** |

The countdown's digits — section 101's 3, 2 and 1 — were captured at frames
**108, 120 and 156**, which is inside the 60–192 window. So **11 is the
countdown**, measured rather than inferred from the guard.

And the countdown ends its own phase: its last step writes **2** at
`0x102D9A`, the instruction immediately after the third refused beep. The
run shows exactly that, at frame 192.

The race then ran in 2 until frame 2844, where it became **4** — the
results.

### What is named, and what is not

| phase | what |
|---|---|
| **11** | the start countdown — measured |
| **2** | what follows it, written by the countdown's last step |
| **4** | where a finished race ends up |
| **9** | out of time, from section 5ae's reader |
| **0** | reached — frame 36, between the two 2s — and still nameless |
| ~~1,~~ 7, 8, 10 | values the code stores that no run here reached |

Five of the nine are unplaced, and the honest split matters: **0** was
measured and simply cannot be named from one sample, while the other four
were never observed at all. Phase **1** is the other value the countdown's
guard accepts and this race never used — which suggests 1 and 11 are one
step reached two ways, but nothing here shows it. ~~Phase 1 was never
reached by any run here.~~ Section 5ai reached it, one frame wide, and
named it.

## 5ai. Phase 1 and phase 11 are one moment

The previous section left 1 as the countdown's other accepted value, never
seen. It is seen now, and the two are the same moment reached two ways —
which the ROM says first and a measurement then confirms twice.

### What the ROM says

Phase **1** is written at exactly two sites, phase **11** at exactly two
others:

| writes 1 | writes 11 |
|---|---|
| `0x0FF3C8` | `0x100E74` |
| `0x104A26` | `0x104A78` |

Both pairs turn out to be one routine, not two.

**The first pair is one routine and one argument.** `0x0FF384` takes a flag
in `r1`:

```
080ff3b8  mov  r0, r8          ; the flag
080ff3ba  cmp  r0, #0
080ff3bc  beq  #0x80ff3e4
080ff3be  ldr  r2, =0x030057a8
080ff3c0  movs r0, #5
080ff3c2  str  r0, [r2]        ; companion = 5
080ff3c4  ldr  r1, =0x03000058
080ff3c6  movs r0, #1
080ff3c8  str  r0, [r1]        ; phase = 1
080ff3ca  b    #0x80ff3ec
080ff3e4  ldr  r1, =0x030057a8 ; the flag was clear
080ff3e6  movs r0, #4
080ff3e8  str  r0, [r1]        ; companion = 4, phase untouched
```

The companion it writes beside the phase is `0x030057A8`, a second global
of its own — 5 goes there with phase 1, and 2 with phase 11.

Four callers reach it, and the flag each passes decides the phase:

| caller | flag | what the phase becomes |
|---|---|---|
| `0x100E6C` | **0** | untouched — then the caller writes **11** itself at `0x100E74`, eight bytes later, and the companion **2** |
| `0x10136C` | 1 | **1**, then the caller writes the companion **4** |
| `0x10168E` | 1 | **1**, then the caller writes the companion **5** again |
| `0x101C98` | passed through | a thunk; its flag is its own caller's |

**The second pair brackets a loop.** In `0x10497C`, `0x104A26` stores 1,
seven passes of a loop run whose body is `0x1043A8` and two maths helpers —
nothing in them waits for anything — and `0x104A78` stores 11 at the end.

So in both places, 1 means *the restart is under way* and 11 means *it is
done*. They are not two states; they are the two ends of one.

### What the run says

Sampled once per **frame** instead of once per chunk, the same scripted
drag race gives:

| frame | phase |
|---|---|
| 1 | 2 |
| 24 | 0 |
| 50 | 11 |
| **54** | **1** |
| **55** | 11 |
| 179 | 2 |

**Phase 1 lasts a single frame.** A sampler that looks every twelve frames
had one chance in twelve and missed it — which is the whole reason section
5ah could not place it. Two runs put the dip on frame 54.

### The control that settles the guard

Section 101 of the audio spec found the countdown refusing to run unless
the phase holds 1 or 11. If they are one moment, the countdown should not
care which. So: **1 written into the global before every frame** of
`55..178`, the stretch where the control held 11 — 124 writes, one per
frame.

The countdown ran anyway. The same four digits on the same four frames:

| frame | control | held at 1 |
|---|---|---|
| 108 | 3 | 3 |
| 120 | 2 | 2 |
| 132 | 2 | 2 |
| 156 | 1 | 1 |

### But the phase is not inert

Two things did move, and they are worth more than the confirmation:

- the handover to 2 came at frame **184** instead of 179 — five frames late;
- the position readout drew **1/2** through the countdown where the control
  drew **2/2**.

So something other than the countdown reads this global and behaved
differently — unsurprising with 43 read sites, and not explained here. By
frame **204** the two runs were indistinguishable again.

### What this leaves

Four of the nine values are still unplaced: ~~**0**, reached at frame 24 and
nameless, and~~ **7, 8, 10**, which no run here has reached — section 5aj
names 0. The chunk-sampled frame numbers of section 5ah also sit about one
chunk later than the traced ones on every transition; taking a picture does
not advance the core, so nothing here explains the drift, and only the
traced numbers are used for order and duration.

## 5aj. Phase 0 is an entry routine running

The last value any run reached without a name. The ROM gives it away
immediately, and a measurement then says where it sits.

### Three routines, and each writes 0 first

Phase 0 is written at three sites, and every one of them is the routine's
**first** act — at most twenty bytes past its own prologue, before anything
else happens:

| prologue | writes 0 at | distance |
|---|---|---|
| `0x100BDC` | `0x100BF0` | 20 |
| `0x1011AC` | `0x1011BA` | 14 |
| `0x101474` | `0x101488` | 20 |

```
08100bdc  push {r4, r5, r6, r7, lr}
08100bde  mov  r7, sl
08100be0  mov  r6, sb
08100be2  mov  r5, r8
08100be4  push {r5, r6, r7}
08100be6  adds r7, r0, #0
08100be8  mov  sb, r1
08100bea  ldr  r0, =0x03000058
08100bec  movs r1, #0
08100bf0  str  r1, [r0]        ; phase = 0, before anything
```

So **0 does not mean a state the race is in; it means an entry routine is
running.**

### And each of them ends somewhere already named

Walking forward from each prologue — skipping literal pools, which a long
Thumb routine carries between its own instructions — each reaches a phase
write further on without returning first:

| routine | ends in |
|---|---|
| `0x100BDC` | **11**, which it writes itself at `0x100E74` after calling the restart with the flag clear |
| `0x1011AC` | **1**, through the restart at `0x10136C` with the flag set |
| `0x101474` | **1**, through the restart at `0x10168E` with the flag set |

That closes the triangle of section 5ai: **0 opens what 1 and 11 close.**

A fourth global, `0x03006158`, goes with them — 1 from the first two
entries, 0 from the third. ~~What it selects is not known here.~~ **It is `gSkipGrounding`: set, the
cars are not put on the ground** (`src/game/entity_ground.c`, `src/game/car_contacts.c`).

### Where it sits in the load

The phase held 0 from frame **24** to **49**, twenty-six frames. The screen
was dark for longer, measured off the video buffer's visible pixels rather
than by eye:

| | frames |
|---|---|
| the screen is dark | **22 – 58** |
| the phase is 0 | **24 – 49** |

So the phase sits **strictly inside** the load: dark two frames before 0
begins, and still dark for nine frames after 11 has replaced it. Phase 0 is
the middle of the load, not its edges. At frame 12 the screen still showed
the DRAG instructions; at frame 64 the track was up with the car at the
line.

### The rule that makes all of this readable

A frame-boundary sampler sees only the **last** write of each frame. That
is why twenty-six frames of 0 means a routine that really runs that long,
and why the one-frame dip to 1 of section 5ai carries no 0 beside it: the
routine that wrote it began and ended inside a single frame, so only its
final word on the subject is visible.

Three traces of the same scripted race gave the same five frame numbers.

## 5ak. 7, 8 and 10 — and what the race state really is

The three values left. Reading them closed something larger than itself.

### The race state is the phase

Section 5w named a byte at **`+0x755`** as "the race's own state", because
the win test reads it and refuses three values, 8, 9 and 10. Those are the
phase's numbers, and that is not a coincidence:

```
080fc740  ldr  r2, [r0]        ; r0 = 0x03000058 -- THE PHASE
080fc742  cmp  r2, #7
080fc744  beq  skip
080fc746  cmp  r2, #0xa
080fc748  beq  skip
080fc74a  ldr  r0, [r6]        ; the context
080fc74c  ldr  r3, =0x755
080fc750  strb r2, [r0]        ; +0x755 = the phase
```

Three sites copy it — `0x0FC750`, `0x0FC87A`, `0x0FC8C6` — and the other
two copy unconditionally, then branch on 7. So **`+0x755` is the phase,
copied into the context as a byte**, and the win test's three refusals are
phase values. ~~The race's state byte is a machine of its own.~~ It is one
quantity read two ways, and the project had it as two.

### A bank of one-line mode predicates

What decides which ending fires is a second global, `0x030058A0`, asked
through a bank of tiny functions — one per mode, each `cmp` and `bx lr`:

| routine | true when the mode is |
|---|---|
| `0x10EDA0` | 2 or 10 |
| `0x10EDB8` | 3 |
| `0x10EDCC` | 4 or 11 |
| `0x10EDE4` | **5** |
| `0x10EDF8` | 6 |

### 9 and 10 are two different ceilings

Both compare the same quantity — the clock's counter at `0x030059C8`,
converted with `× 100 / 60` into hundredths — but against different things,
in different routines:

- **9**, at `0x108516`, is the **event's own limit** from the table. Its
  routine opens with `bl 0x810EDE4` and returns at once unless the mode is
  **5**, which is why a career drag never reaches 9 however long it runs.
- **10**, at `0x1086B4`, is in the routine that *draws* the clock, and its
  threshold is a constant: `0xEA60` = 60000 hundredths = **ten minutes**.
  No mode gate.

Forced, with three runs:

| what was held | result |
|---|---|
| the counter at **40000** | **phase 10**, frame 203 |
| the counter at **10000** and the mode at **5** | **phase 9**, frame 203 |
| the counter at **10000** alone | **neither** |

The third is the control, and it is what makes the other two mean
something: 16666 hundredths is past the drag's 6000 but not past 60000, and
without mode 5 the limit's routine is not running at all.

### 8 is a third ending, and it stays out of reach

`0x132EAA` and `0x1339A2` write it, with the same companions as 9 and 10.
Its routine, `0x132DF8`, wants two things at once:

```
08132e20  bl   #0x810eda0      ; mode 2 or 10, or return
...
08132e88  ldr  r0, =0x0006ffff
08132e8a  cmp  r1, r0
08132e8c  bls  carry on
08132e8e  str  r0, [r6]        ; clamp the counter
...                            ; then phase = 8
```

The counter is `race + 0x4E4`, a field of the structure behind `+0x8C`, not
a global — so this harness cannot hold it. Holding the mode at 2 for
**981 frames** of a drag race was not enough, and **8 is still unreached**.
That is a bounded negative, not a conclusion about what 8 means.

### 7 is not an ending at all

Six sites write it, and five of them do the same thing beside it:

```
0810ec6a  ldr  r1, =0x03005950
0810ec6c  movs r0, #2
0810ec6e  str  r0, [r1]
0810ec70  ldr  r1, =0x03000058
0810ec72  movs r0, #7
0810ec74  str  r0, [r1]        ; phase = 7
0810ec76  bl   #0x81268ec
0810ec7a  ldr  r0, [r4]
0810ec7c  ldr  r1, =0x00000414
0810ec80  movs r1, #0x26
0810ec82  strb r1, [r0]        ; the screen to go to
```

A screen id into the context at **`+0x414`**, then one shared call. The ids
seen are `0x26`, `0x00`, `0x0F` and `0x13`. So **7 is leaving the race for
a screen** — which is exactly why the first state copy refuses to pass 7
on, and why the other two branch on it to choose a screen.

Nothing here was watched: no run has been driven out of a race, so 7 is
read and not measured.

### Where the nine values stand

| | |
|---|---|
| measured in a plain race | 0, 1, 2, 4, 11 |
| reached only by forcing the clock | 9, 10 |
| read in the ROM, never reached | 7, 8 |

## 5al. The race modes

Section 5ak found the endings gated by a second global, `0x030058A0`, asked
through one-line predicates. This reads that enum whole, and it settles one
oddity and corrects one claim.

### The bank, complete

Nine predicates, `0x10ED70` through `0x10EE24`, each a load, one or two
`cmp`s and a `bx lr`:

| routine | true when the mode is |
|---|---|
| `0x10ED70` | 0 or 8 |
| `0x10ED88` | 1 or 9 |
| `0x10EDA0` | 2 or 10 |
| `0x10EDB8` | 3 |
| `0x10EDCC` | 4 or 11 |
| `0x10EDE4` | 5 |
| `0x10EDF8` | 6 |
| `0x10EE0C` | 7 or 12 |
| `0x10EE24` | 13 |

Every value from **0 to 13**, no gap and no repeat. Five predicates accept
two modes each, which says those pairs are treated alike. Three of the five
pair a value with one eight higher — 0/8, 1/9, 2/10 — and the other two do
not: 4/11 and 7/12. So there is a majority, not a rule, ~~and nothing here
says what the second value of a pair is.~~ **and the second value is the race over the link, by the
tests that read it** (`include/global.h`). Nothing in the sources ever writes 8 to 12.

### Where the value comes from

The global has 31 pool words, 26 readers and 5 writers, and **only one
writer stores an immediate**: `13`, at `0x1011DA`. Every race's mode comes
from data instead:

- `0x1123AC` and `0x11F642` copy the context's **halfword at `+0x4C`**
  straight in;
- `0x1270AA` takes the **high nibble of byte +2** of a record.

That accounts for four of the five. The fifth, `0x113F14`, also computes
its value and has not been read here.

### Watched

One trace per discipline, reading the global every frame:

| the event list's discipline | the mode during the race |
|---|---|
| 0 | **2** |
| 1 | **3** |
| 2 | **5** |

Before any race is built the global holds **13** — the one immediate, the
front end's own value. Two further routes, `1,0,3,0` and `1,0,4,0`, reached
no race at all because the list ran out of rows, so **two of the five
disciplines are unmeasured**.

### One slot, two meanings

`+0x4C` is the event list's discipline index while browsing — the list
reported 0, 1 and 2 — and the race's mode once the race is built, where the
same offset holds 2, 3 and 5. It is the trap of section 5ag again: a slot
each screen uses for itself, not one field with one meaning.

### What it settles

~~**Mode 5 is the circuit's.** That is the mode section 5ak found gating the
per-event time limit — so the limit is a circuit rule.~~ **Mode 5 is the time trial's**
(`MODE_TIME_TRIAL`, `include/global.h`), and so is the limit. `Career_TranslateMode`
(`src/game/profile_flags.c`) gives an event of the circuit lists mode 0, 4 or 5 by its type. The one
watched was therefore a time trial, as the first of the list is (section 5o). A drag race can
never time out, and the drag column of the limit table, `EVENT_LIMIT_DRAG`
= 6000, is never applied to anything. Section 5ae's reading of that table
stands; what changes is that one of its columns is dead in practice.

### And what it corrects

Section 5ak reported that holding the mode at 2 for 981 frames of a drag
race produced no phase 8. ~~That bounded the mode as a cause.~~ It bounded
nothing: **a drag race already runs in mode 2**, so those 981 writes
changed no value at all. Phase 8 is the drag's own ending, its mode gate is
satisfied by simply racing a drag, and the only condition still untested is
the counter at `race + 0x4E4`.

A hold is only an experiment when the value it writes differs from the
value already there. This one did not, and nothing in the run said so.

## 5am. The counter at `+0x4E4`, and phase 8 driven to

The last unreached value. It needed no forcing at all — only a longer
race, and a way to find a structure that has no address of its own.

### Finding a structure by what it does

The counter lives at `race + 0x4E4`, where `race` is reached only as
`[argument + 0x8C]` down a chain of handlers the ROM calls through a
pointer table at `0x786D48`. There is nothing to search the ROM for.

So the search went the other way, through behaviour:

1. read every word of IWRAM and EWRAM;
2. keep each one that could be a pointer into RAM — **102 candidates**;
3. read `candidate + 0x4E4` early in a race and again much later;
4. keep those whose field **only climbed**.

Exactly **one** survived: `0x02028058`, whose field went from 30,532 to
243,206 over 800 frames. The address is this boot's; the search is the
reproducible part.

### The clamp and the phase are the same frame

Watching that word every frame through a longer race:

| frame | the counter |
|---|---|
| 1798 | 457,828 |
| 1802 | 458,726 |
| **1805** | **458,751** = `0x6FFFF` |

And the phase became **8** at frame **1805**. Two runs put it on the same
frame.

### What the screen says

| frame | what is drawn |
|---|---|
| 1800 | nothing unusual; the clock reads 0:26 |
| 1810 | a **wrecked car under a red cross**; the clock stopped at 0:27 |
| 1950 | the same, still stopped |

The race was driven with the **throttle held and the gears never changed**,
which is how a drag race destroys an engine. So the counter at `+0x4E4` is
the **engine's damage**, it climbs about 266 a frame while the revs stay
over their reference, it is clamped at `0x6FFFF`, and meeting that clamp is
phase **8**: the engine blown.

### And the negative that was only a budget

Section 5ak recorded 8 as unreached after a 1,400-frame run. ~~Its counter
could not be held, so 8 stays out of reach.~~ The run was about four
hundred frames short of the clamp. Nothing had to be held at all; the race
simply had to last longer.

### The machine, complete

| | |
|---|---|
| driven to in a plain race | 0, 1, 2, 4, **8**, 11 |
| reached only by forcing the clock | 9, 10 |
| ~~read in the ROM, never reached~~ | ~~7~~ — section 5an watched it |

All nine values of the race phase are now named.

## 5an. Phase 7 watched: quitting a race

The last value that had only been read. Reaching it needed the trace to
press buttons, and the first two attempts failed for a reason worth as
much as the result.

### The throttle is the A button

`phase_trace` holds the throttle on every frame, and the throttle is
**A**. So while it is held, no menu ever sees a fresh press: every
confirmation is swallowed, and the run looks exactly like one where the
button did nothing. Letting the throttle go after a chosen frame is what
made the presses real.

### What is not phase 7

Two controls, both useful:

- **Pausing alone.** START raised the pause menu — `CONTINUE`, `QUIT`,
  `OPTIONS` — at frame 650 with the phase still **2**.
- **The failed race's results.** After the engine blew, the game loaded
  the `EVENT RESULTS` screen by itself (dark 2012–2077) reading
  `EVENT: DRAG`, `POSITION: N/A`, `TIME: N/A`, **`EVENT FAILED`** — and
  the phase stayed **8** through 4,200 frames. Pressing A there **retried
  the race**: 0 at 3019, 11 at 3046, 1 at 3049, 11 at 3050, 2 at 3172, a
  whole second race rather than a screen change.

So the phase a failed race ends in survives its own results screen, and
the way out is not A.

### What is

| frame | press | what it does |
|---|---|---|
| 600 | `START` | the pause menu |
| 700 | `DOWN` | `QUIT` |
| 800 | `A` | `QUIT: ARE YOU SURE?`, with `NO` selected |
| 900 | `RIGHT` | `YES` |
| **1000** | `A` | confirms |

The phase became **7** at frame **1000** — the very frame the
confirmation was taken — and the screen blanked at **1005**, five frames
later, lighting again at 1027 on **`UNDERGROUND CHALLENGE`**.

That order matters: 7 is written **before** the screen changes, which fits
what section 5ak read in the ROM. Those six sites write a screen id into
the context at `+0x414` and call one shared routine; the phase is the
*request* for a screen, not a report that one is up.

### A bonus the screen gave

`UNDERGROUND CHALLENGE` lists the career's five rows:

```
CIRCUIT   DRAG   DRIFT   BONUS   GARAGE
```

Which names section 5al's modes — **2 is DRAG, 3 is DRIFT**, ~~5 is
CIRCUIT~~ 5 is the time trial — and explains its two routes that reached no race: they were
`BONUS`, with no event open on a fresh profile, and `GARAGE`, which is not
a race at all. The misses were the menu's shape, not the harness's.

### The machine, every value watched

| | |
|---|---|
| driven to in a run | 0, 1, 2, 4, **7**, 8, 11 |
| reached by forcing the clock | 9, 10 |

Nothing is left read-only. Only the two clock ceilings needed anything
forced, and each of those had a control that fired neither.

## 5ao. The modes above seven

Section 5al left five predicates accepting two modes each — 0/8, 1/9,
2/10, 4/11, 7/12 — with only the low half of any pair ever observed. This
goes after the high halves, and comes back with two more low modes, one
measured negative, and a forced result that supports the pairing without
making it playable.

### The front end, mapped

Every race driven in this project came from one row of one menu. The
`MAIN MENU` has six:

```
RACE NOW   GO UNDERGROUND   MINI GAMES   GARAGE   PROFILE   MULTIPLAYER
```

`GO UNDERGROUND` is row 1 — the career, and everything measured so far.
`RACE NOW` offers `RANDOM RACE` and `CUSTOM RACE`.

### Two more modes, both low

| where | the mode |
|---|---|
| `RACE NOW` → `RANDOM RACE` | **3** — it drew a drift |
| `RACE NOW` → `CUSTOM RACE` | **0** — a four-car, single-lap race |

And the quick race's limit gate at `+0x248` read **0**, which is section
5ae's own reading of that byte seen from the other side: the per-event
limit does not apply outside the career.

So the modes watched are now **0, 2, 3, 5** and the front end's **13**.
Nothing above seven.

### Where a high mode could come from

The nibble writer of section 5al, `0x1270AA`, takes the **high nibble of
byte 2** of a request record at **`0x03006530`** — a nibble, so it can
hold anything from 0 to 15. Byte 0's low six bits go to `0x03005520` and
index a ROM table at `0x08786618`. The career path does not use that
record at all; it copies the context's `+0x4C`.

### The candidate, and why it is out of reach

Five low modes, five high ones, and a `MULTIPLAYER` row. One console
cannot test it: the screen stops at

```
MULTIPLAYER
CONNECTING...
WAITING FOR PLAYERS
```

with the mode still **13**. That is a bounded negative with a named
screen, not a conclusion.

### Forcing the pair instead

The drag's own halfword was held at **10** — 2 plus 8 — writing the whole
word as `0x0051000A` so the packed byte at `+0x4E` beside it survived
untouched. The mode took it: 13 at frame 1, **10 at frame 3**, exactly as
the drag takes 2.

A race-shaped sequence then ran: **2 → 0 → 11 → 2** at frames 1, 24, 26,
137. But it was a different shape — a **6-frame load** against the drag's
36, a countdown at 26–137 instead of 50–179, and **no one-frame dip** to 1
at all. And the screen drew an incoherent scene: a striped blob and a row
of green blocks on a dark background.

So the guard accepts the high twin and the rest of the setup does not
prepare it. **The pairing is supported as code structure, not as a
playable mode** — and nothing here says the high half is the link-cable
variant, only that `MULTIPLAYER` is where to look next with a second
console.

### Where the fourteen modes stand

| | |
|---|---|
| watched in a run | 0, 2, 3, 5, 13 |
| taken when forced, but drawing nothing | 10 |
| never observed | 1, 4, 6, 7, 8, 9, 11, 12 |

## 5ap. Two linked instances

Section 5ao ended on a bound: the remaining modes sit behind `MULTIPLAYER`,
and one console stops at `CONNECTING... WAITING FOR PLAYERS`. That bound is
liftable on this machine, and this section lifts it.

### Why the harness could never do it

The libretro core every measurement in this spec was made with has **no
serial support at all**. Its wrapper source, `tools/mgba/libretro.c`,
contains no occurrence of `lockstep`, `link`, `sio` or `multiplayer`: the
subsystem is absent, not merely unused. Two cores driven from Python
therefore cannot be connected — and loading the same DLL twice in one
process would give them one copy of its globals anyway.

### Why the standalone build can

`mGBA.exe` carries `Lockstep`, `New multiplayer window` and
`QGBA::MultiplayerController`. Its multiplayer windows are **extra windows
inside one process**, which is what the lockstep driver needs — there is no
network involved.

Driven once, the result is unambiguous:

| | |
|---|---|
| visible windows | **2** |
| process ids | **1** |
| window titles | `Joueur 1 of 2`, `Joueur 2 of 2` |

The emulator is stating that the link is up. `scripts/link_mgba.ps1` does
the whole walk and prints the handles as JSON.

### Hygiene

mGBA writes its save beside the ROM it opens, and the second player gets
its own: `linked.sav` and `linked.sa2`. The script therefore **copies the
cartridge into a working directory and opens the copy**, so the ROM this
project identifies by hash is never opened and gains no files.

### What it buys, and what it costs

Each window has its own `Tools → Scripting…` console, and this build
exposes `emu:read8/16/32`, `emu:write32`, `emu:setKeys`, `emu:getKeys`,
`emu:runFrame`, the `frame` and `keysRead` callbacks and a `socket`
library — the shipped `scripts/socketserver.lua` even binds a port and
increments it when busy, which is exactly what two players need. So the
memory reading of every section above is reachable per player, over one
socket each; `Tools → Start GDB server…` is a second route.

What is lost is the frame: the windows run free, so the per-frame
determinism sections 5ai onward depend on does not exist inside a link. A
linked session is for **observing a state this harness cannot enter**, and
the frame-accurate claims stay with the libretro harness.

### What is still not shown

~~Nothing here drove the game's own multiplayer screens.~~ Section 5aq
drove them. The rest of this section stands.

## 5aq. The cartridge connects, and the mode it takes refuses the pairing

Both instances were walked to `MULTIPLAYER` by hand, and the game connected
them.

### The handshake

| | |
|---|---|
| one instance alone | `CONNECTING....` / `WAITING FOR PLAYERS` |
| both there | `CONNECTING....` / **`2 PLAYERS READY`** |
| one side only | `ACCEPT` / `2 PLAYERS READY`, with `A SELECT` |

The `ACCEPT` prompt is one-sided: the other window offers only `B BACK`.
Which side has it follows the window, not the player number.

### What the link then offers

`SELECT CAR` on each side, then the host picks from **two** disciplines —

```
CIRCUIT   DRAG
```

— against the career's five rows, and then from **nine** tracks: `CITY
HALL`, `INDUSTRIAL TOUR`, `FAIRGROUND`, `FREEWAY`, `STADIUM`, `DOCKS`,
`THE ARCHWAY`, `FINANCIAL DISTRICT`, `OLD CITY`. Then the race runs in both
windows at once, one car each: **`POS 1/2`** against **`POS 2/2`**, one
lap, the same clock on both.

### The measurement

Read mid-race through the scripting console of the window titled
`Joueur 1 of 2`:

```lua
console:log("mode=" .. emu:read32(0x030058A0)
         .. " phase=" .. emu:read32(0x03000058)
         .. " ctx4C=" .. emu:read16(emu:read32(0x030058AC) + 0x4C))
```

```
mode=0  phase=2  ctx4C=0
```

The phase is **2**, the racing one, so the read landed where it should.
The mode came from the same context slot as ever. And the mode is **0**.

### What that refuses

Section 5al's five predicates each accept a value and a higher one, and the
tempting reading was that the high half is the same discipline over the
link. **It is not.** A linked race takes **0** — the very value a
single-player `CUSTOM RACE` takes — not its discipline plus eight.

So the high halves `8, 9, 10, 11, 12` remain unobserved, and the link is
not where they live, at least not for this race type. What the link *does*
change is which value a discipline takes at all: ~~a circuit raced alone runs
in mode **5**, and the link ran in **0**.~~ **a circuit race is 0 alone and over the link; the 5 was
a time trial's.**

### Limits

~~One race, one discipline~~ — section 5ar ran the other discipline and
read both windows. What stands: the circuit race's discipline was taken as
the host left it and not re-read on screen during the race.

## 5ar. A drag over the link, read on both sides

The two limits of 5aq, closed.

### The link's drag is its own thing

Choosing `DRAG` instead of `CIRCUIT` gives **four** strips, not nine:

```
MAIN STREET   FAIRGROUND   WAREHOUSE   FREEWAY
```

and one option screen the circuit never shows — `DIRECTION` / `FORWARD`,
which is the field section 5ac already found at `+0x49`. Then the drag HUD,
with its rev ladder, in both windows at once.

### Both sides read

| | mode | phase | `+0x4C` |
|---|---|---|---|
| the host | **2** | 2 | 2 |
| the other player | **2** | 2 | **0** |

The direction byte read **0** on both, which is `FORWARD` with section
5ac's bit 7 clear.

### What it settles

**The mode agrees on both sides, and it is the career drag's own value.**
So the link does not shift a discipline's mode at all — a linked drag is
`2`, exactly as a career drag is. With 5aq's circuit `0` beside it, both of
the link's disciplines now say the same thing, and the reading that a high
half is the same discipline over a cable is finished.

~~What the link really changes is *which* race a discipline means: its
circuit behaves like a quick race, mode **0**, rather than like the
career's circuit, mode **5** — and 5 is the mode that carries the
per-event time limit. The link has no career rules, so it does not use the
career's mode.~~ **The link changes nothing here.** The career's race was a time trial, mode 5, and
the link's a circuit, mode 0 (`include/global.h`).

### And one thing that does not agree

`+0x4C` holds the mode on the host and **zero** on the other player, while
the mode global holds 2 on both. So the guest's mode did not come from that
slot — it came from the other writer, the record's nibble of section 5al,
or that slot was simply never written on the guest. Nothing here says
which, and it is the first time the two writers have been told apart by a
measurement.

### Where the fourteen modes stand now

| | |
|---|---|
| watched in a run | 0, 2, 3, 5, 13 |
| taken when forced, but drawing nothing | 10 |
| never observed, and not behind the link | 1, 4, 6, 7, 8, 9, 11, 12 |

## 5as. The guest's writer: narrowed to two, caught by neither

Section 5ar left a sharp question. On the guest, `+0x4C` held **0** while
the mode global held **2** — so the guest's mode did not come from the slot
every other measurement had it come from. This went after the writer, and
came back with a narrowing, a dead end and two notes.

### The fifth writer, read at last

`0x113F14` — the one writer section 5al left unexamined — turns out to be a
**third copy of `+0x4C`**:

```
08113f08  ldr  r1, =0x030058a0
08113f0a  ldr  r0, =0x030058ac
08113f0c  ldr  r2, [r0]
08113f10  adds r0, #0x4c
08113f12  ldrh r0, [r0]
08113f14  str  r0, [r1]        ; the mode
08113f16  ldr  r1, =0x030058a4
08113f1a  adds r3, #0x4e
08113f1c  ldrb r0, [r3]
08113f1e  lsls r0, r0, #0x1c
08113f20  lsrs r0, r0, #0x1c
08113f22  str  r0, [r1]        ; and the laps, from +0x4E's low nibble
```

It also derives a second global, `0x030058A4`, from the **low nibble of
`+0x4E`** — the packed laps field of section 5ac — which is a small bonus:
that global is the lap count.

So all five writers of the mode are now read, and they are only three
kinds: **three copies of the context slot, one record nibble, one
immediate 13**.

### Which narrows the guest to two sources

With no writer left unexamined, the guest's `2` can only have come from:

1. the **record nibble** at `0x1270AA`, `[0x03006530 + 2] >> 4`; or
2. a **context copy** taken while `+0x4C` still held 2, with the slot
   cleared afterwards.

There is no third possibility. ~~**This section settled neither.**~~ **It is the first.** When every
player is ready, each console takes the mode, the track, the traffic and the laps from the host's
record: `gRaceMode = host->head.setup.gameMode` (`MultiplayerScreen_Run`,
`src/game/front_end_lobby.c`).

### Why not: a watchpoint cannot live in a linked session

The obvious instrument is a write watchpoint on the mode global, set on the
guest before the race starts. mGBA's debugger takes it — `Added watchpoint
#1` — but setting it **stops that instance**, the other side times out to
`CONNECTING.... WAITING FOR PLAYERS`, and **the link does not recover**:
backing out of the multiplayer screen and re-entering left both sides
waiting, and only restarting the emulator brought the handshake back.

So the two instruments this project has are exclusive: the scripting
console reads without stopping and cannot say *who wrote*; the debugger
says who wrote and cannot keep the link alive.

### Two notes for the next attempt

- **The profiles live in the working directory.** Pointing `-Work` at a
  folder that already holds `linked.sav` and `linked.sa2` skips the name
  entry and the car purchase on both sides. It works, and it halves the
  walk.
- **The attract loop reclaims an idle window within seconds.** That is what
  makes a two-window walk fragile: each side idles while the other is
  driven, and a key sent to a window that has fallen into the demo is lost.
  Driving the two sides in lockstep, a few frames apart, is the thing to
  build before trying this again.

Note also that 2 appears **before** the race as well as during it, at frame
12, so "2 is racing" is not safe: what is safe is that the countdown hands
over to it.

## 5at. A car's first six bytes, named: what it looks like

Section 3 read a car's fifteen bytes as a bit layout and section 5m named
bytes 6 to 12 from the PERFORMANCE screens, leaving bytes 0 and 5 as having
moved nothing and bytes 1 to 4 as "what the car looks like". The loader
and two planted saves name all six. `car_look`, `set_car_look` and
`with_car_look` carry it; `car_look_unpacker` refuses a cartridge whose
loader is not the one read.

### The layout, from the loader

`0x0810F47C` to `0x0810F514` stores eleven bytes, to `+1` through `+0xB` of
the car's 51-byte record, each a field of the first six packed bytes taken
in order, low bits first:

| bits of the six bytes | width | record byte | what it is |
|---|---|---|---|
| 0–3 | 4 | 1 | front bumper |
| 4–7 | 4 | 2 | rear bumper |
| 8–10 | 3 | 3 | side skirt |
| 11–15 | 5 | 4 | spoiler |
| 16–20 | 5 | 5 | rim, counted from 0 |
| 21–26 | 6 | 6 | vinyl |
| 27–32 | 6 | 7 | paint, counted from 0 |
| 33–38 | 6 | 8 | window tint |
| 39–41 | 3 | 9 | hood scoop |
| 42–44 | 3 | 10 | roof scoop |
| 45–47 | 3 | 11 | neon colour |

Forty-eight bits and no gap. The record's `+0x0C`, which section 3 found
the loader never writes, is the byte after the last of them; the two-bit
upgrade fields begin at packed byte 6 and record byte `+0x0D`.

What each record byte *is* comes from the model spec: the car set-up and
the tint routine read bytes 1 to 6 and 8 to 11 (its §8df to §8dj), and
byte 7 is the paint by planting (its §8dm).

### Seen

EXP-0021 (`scripts/probe_part_table.py --race-looks`) plants a look in
every car of a save, reads the record back and holds the car the game
draws against the model, in the garage and in a race: 39 readings on three
cars, the eleven record bytes equal to the save's in all of them, and the
atlas, the spoiler, the paint, the neons and the glass equal to what those
values should draw. The values planted were one from the middle of each
menu and the last of each menu.

### Corrections

- Section 3, "a 6-bit field straddling bytes 2 and 3, an 8-bit field
  straddling 3 and 4, and then a long run of 2-bit fields through byte 14":
  after the first 6-bit field come **two more of 6 bits and three of 3**;
  there is no 8-bit field, and the 2-bit fields begin at byte 6.
- Section 5m, byte 0 "moved nothing on any garage screen", and section 5n,
  "byte 0 is inert": byte 0 is the two bumpers, and planted with 3 and 5,
  or 12 and 12, it changes the atlas the game stages (EXP-0021). Section
  5n's instrument was a race's three numbers, which a bumper has no reason
  to move. Why section 5m's screens did not move was not re-examined: its
  garage menu drew VISUAL greyed, which the model spec's §8dk saw on the
  two cars that take no pasted part, but which car that profile showed was
  not recorded.
- Section 5m, bytes 1 to 4 "a different body, a different paint, a decal":
  the skirt and the spoiler, the rim and the vinyl, the paint, the tint and
  one bit of the hood scoop.
- Section 5n, "byte 5's top three bits are a field; its bottom five are
  inert … what those fields mean is not established": the top three bits
  are the **neon colour**; the bottom five are the hood scoop's upper two
  bits and the roof scoop. ~~Why a neon colour shortened that section's
  fixed-input race from 69 timer periods to 56 is not explained here, and
  was not rerun.~~ Section 5n says why: the race's step is measured time, and a lit neon changes how long the
  fade-in takes.

### Limits

Each field is wider than its menu, and only the spoiler was planted past
its menu's last choice (model spec §8dl). ~~Byte 13 and the meaning of its
two nibbles are untouched.~~ **Byte 13 is two parts of `CONTROLS` and two of `NITROUS`**
(`struct SaveCar`, `src/game/save_parse.c`).
All eighteen records were planted alike; the
garage and the race read the record of the car shown, index `0x03005880`.

## 6. Limits of this section

- ~~Static only. No EEPROM was read, no save file parsed.~~ Sections 1 to 5
  are static; section 5b is mGBA, one core version, one boot path, 700 frames
  of the attract sequence. **No console.** And no save file from real hardware
  has been parsed: the images read back are the emulator's.
- The 64-byte header's fields are **located and sized** by section 5b; section
  5c names two of them in the garage — ~~the points and the catalogue gate —~~ the points and the
  owned cars —
  section 5f names the **sixteen three-bit fields as the track unlocks**,
  section 5j names **eight halfwords as the statistics the game prints**,
  section 5t and 5u name the **38 nibbles as 152 named part-and-level
  flags**, and section 5w names ~~the 7-bit value~~ the **two** seven-bit
  values as the career's progress counters and the last five bytes as the
  disciplines' own counters. ~~What is still unnamed is a handful of flags:
  bit 1 of the first halfword, the five bits at header bit 48, and byte 58's
  upper bits.~~ **Nothing of the header is unnamed now** (`struct ProfileHeader`,
  `include/global.h`): bit 1 is "the career is finished", the five bits are the events' reward
  flags, byte 58's upper bits the current car.
- ~~What owns a car is not found.~~ Section 5l: five hundred miles in
  `DISTANCE DRIVEN`. What that did **not** do is name the nibbles — six more
  screens opened and all six are identical at 0 and 15.
- ~~Which car five hundred miles awards is observed once, on one profile.
  Whether further thresholds award further cars is untested, and so is
  whether a *purchase* works with points once something is owned.~~ **Car 0, by its step 99**
  (`src/data/cars_and_looks.c`). No other car has a distance. A purchase takes ten points and sets
  the car's bit (`Shop_BuyCar`, `src/game/shop.c`).
- ~~Byte 58 at `0xFF` wedges the game. Which of its five upper bits does it,
  and whether the save is left valid, are untested.~~ **Any car number from 18 to 31 does it**, as the garage
  opens: section 5l.
- Section 5j's statistics are named by what the screen draws them as, not by
  the code that writes them. `DISTANCE DRIVEN` reading 1 or 2 after a race is
  taken on the screen's word; no distance was measured independently.
- ~~Which three-bit field is which track is one observation, not a mapping.~~
  Section 5g maps all sixteen, each against the track-table record it unlocks.
  ~~What stays open is what a value of 2 to 7 means.~~ Section 5q: it is how
  far through that track's five events the profile is, 0 to 5, written by the
  career's own reward code. Values 6 and 7 are reachable in the field and are
  never written by the game.
- Entry `w4` of the word unlocks nothing on any of the seven lists (struck once, restored by batch 702). The
  career's event parameter table names it: byte 0 of each event record is the
  **unlock entry's own index**, and entries 4 and 13 both name track 23 —
  4 for `THE ARCHWAY`'s drift events, 13 for its circuit ones. ~~`w4` unlocks
  the drift half of a track whose circuit half `h3` owns, which is why no
  track list ever lit for it.~~ **Batch 702:** `w4` opens nothing. The drifts' events raise it
  (`Event_GiveFlagRewards`, `src/game/career_progress.c`) and only the save reads it: no row of `sTrackGates` holds
  `GATE_ARCHWAY_DRIFT`, the drift menu asks for `h3` too (`src/data/event_lists.c`), and the career's drift events
  open by `eventsDone` (`src/game/events_list.c`). See the
  [text and events spec](NFSU2_TEXT_AND_EVENTS.md) section 7.
- No
  rule was found that puts the sixteen entries in the order they are in: the
  twelve bytes of each track record, the order of the menus, the scene byte
  and the label id were all checked against it and none of them matches.
- Section 5g is a **behavioural** result throughout. The word-and-halfword
  split is established by which bits are dead, at one-bit resolution with a
  control, and not by disassembling the loader: the instruction that extracts
  an entry has not been cited.
- Section 5c reaches the car-purchase screen and nothing past it. No race is
  driven and nothing is bought, ~~so what the gate *means* is open,~~ **(the gate is the owned-car
  mask, section 8)**
  and the
  pokes are into the unpacked copy rather than the save.
- ~~The colour readings are by eye.~~ Section 5f's last paragraph measures
  them: orange pixels per row, with the list's own arrow as the floor. The
  one judgement left is where a row's band begins and ends.
- ~~A car's fifteen bytes are decoded as a bit layout, not as meanings: which
  field is which upgrade is not established, and "one bit per upgrade" for
  byte 9 is a reading.~~ **All fifteen bytes are named** (`struct SaveCar`,
  `src/game/save_parse.c`), and byte 9 is one bonus a bit.
- The records block's times are decoded as centiseconds from the arithmetic;
  ~~which time belongs to which track is not traced.~~ **section 8 gives the order.**
- ~~`0x08135C7C`, called thirty times before a write, is not identified.~~ **It is
  `VBlankIntrWait`**: the wait for a frame, thirty times (`src/game/save_io.c`).
- ~~The two nibbles at `0x14E` and the bytes at `0x150`, `0x151`, `0x1EC` and
  `0x1F2` are located and not named.~~ **All are named**: section 3's table and section 8.
- ~~Section 5h's races were all lost — fourth of four, every time.~~ Worse,
  and section 5i says so precisely: they were **failed**, with POSITION and
  TIME reading `N/A`, because the car never completes the lap. What a win
  writes is untested over twenty-nine attempts, and the blocker is named — an
  autopilot that can hold a racing line, which the one-scanline heuristic
  tried here is not.
- ~~A car's fifteen bytes are bounded in exactly one place.~~ Section 5m
  names eleven of the fifteen. ~~What stays open: bytes 0, 5 and 13 moved
  nothing on any garage screen, which is a negative about those screens;
  bytes 1–4 are "the car drawn" and are not resolved into model, colour and
  decal; and which of the eighteen records the garage shows is not traced —
  all eighteen were planted alike.~~ **Nothing stays open**: section 5at names bytes 0 to 5, section
  8 the rest, and the garage shows the car under its cursor.
- The upgrade percentages are read from the screen, and the level names
  (`DROP IN FILTER`, `CUST COLLECTOR`) from two levels of two parts.
  ~~What a part does to the car is untested.~~ Section 5n races one: every
  part and bonus set takes the top speed from 155 MPH to 188.
- Section 5v's price is **what the code does**, not a priced purchase
  observed on screen: no part was bought with points in an emulator, so the
  refusal below four points and the deduction of four are read, not measured.
- The halfword at `+4` of a catalogue record is **unread and unnamed**. The sources confirm it:
  `unusedValue` (`src/game/shop.c`).
  The
  negative is bounded to this image: 16 pool-word loaders of `0x78E184`, none
  indexing `+4`, and 3 instructions at this stride reading a `+4` anywhere,
  all three against `0x78E10C`. A reader that computed the address another
  way — through a register copied out of the loop, or from a different base —
  would survive this.
- ~~What increments the gate's progress byte at the context's `+0x274` is not
  found, so section 5v says when a level becomes buyable without saying what
  makes it so. The same routine's sibling at `0x12B184` tests a halfword at
  `+0x75E` against 499 for a sentinel argument of 99 — unexamined.~~ Section
  5w: an event won, and the sibling is the car ladder's own tester.
- ~~Section 5w is **static**, like 5v: the counters' arithmetic, the reward of
  eight and the three ladders are read out of instructions and tables. No
  event was won in an emulator with the counters watched, so the pay-out and
  the two `UNLOCKED:` announcements are not observed.~~ Section 5x won one.
  What is still static is **everything the win did not touch**: the other
  four disciplines, every ladder threshold except 9, 11 and 30, the
  `0x12B074` and `0x12B29C` routines that force both counters to 100, and the
  reset at `0x12B03C`. One event of eighty was raced.
- ~~The second counter at `+0x275` has **never been planted**.~~ Section 5x
  planted it at 8 and read it back out of the context, and the win moved it.
  What is still untested is whether it moves a **career bar**: the bars were
  not looked at in that run, so `CAREER_NEVER_PLANTED` stands.
- ~~Section 5w names the five-hundred-mile car *from the table*.~~ Section 5x
  confirmed it on screen with a control: `Nissan Skyline` and
  `YOU OWN THIS CAR` with the miles planted, `????` and `CAR IS LOCKED`
  without. ~~What that does **not** establish is that the miles *award* the
  car rather than merely unlock it for purchase — the screen offered
  `UPGRADE` rather than `PURCHASE`, which is suggestive and not a reading of
  the code.~~ **The miles unlock it for purchase, and do not award it.** The screen offered
  `UPGRADE` because the planted profile owned all eighteen cars (section 5l's note).
- Winning is **fragile and profile-dependent**: the same inputs win with the
  points planted at 1023 and lose with them at 100. Why the header changes
  the race is not established, so section 5x's race is one reproducible
  configuration rather than a general way to win.
- ~~Section 5y's reading of `+12` and `+13` as the opponents' parameters is
  not measured.~~ ~~Section 5z did that for `+13`; `+12` is still only a
  reading.~~ Section 5z measured both, four values each, each against a
  control that read the record's own value back out of the global.
- Section 5z measured them on **one event, one discipline, one car**, in the
  emulator. Whether a unit is worth the same fraction of a second on a
  circuit, or with an upgraded car, is untested. Each ladder also held one
  column and left the other at its natural value, so **nothing here tests
  whether the two interact**.
- ~~What either column *is* inside the simulation is not established — only
  its effect and its direction. `+12`'s global defaults to 256 elsewhere in
  the code, which would suit a multiplier, but no arithmetic was read to
  confirm that.~~ **`+12` is a multiplier of the engine's force and `+13` a level of parts**
  (section 8).
- One run of `+12`'s ladder, at 40, ended in a crash into the traffic and
  produced no times. It is excluded, and the low end of that column is
  therefore unprobed below 64.
- The poke holds the global across the whole load rather than at a known
  frame. That is sufficient — the consumer reads it once in that window —
  but it means the experiment does not say *when* `0x12D248` runs, and a
  revision that read the global twice, before and after, would not be
  noticed by it.
- ~~What the race-flag word at `+0x260` means, bit by bit, is unknown.~~
  Section 5aa: nothing live reads it, so there is no meaning to find in this
  build. What that does **not** establish is why the code is there — whether
  the consumer was cut late or the whole feature never shipped is not
  something the image can say.
- Section 5ag reads **one** list routine. "The window plus nine" is that
  routine's arithmetic and three readings taken from screens it drives; a
  list screen elsewhere in the game that draws a different number of rows
  would not be covered by it.
- That the byte is per-screen scratch rests on one contrary reading — the
  garage's car screen — and on the increment-and-sound sites belonging to
  other screens. No second screen's use of it was followed to a meaning.
- Section 5af reads one push and one pop and watches the depth climb to
  **two**. The twenty-entry limit comes from a `cmp` and not from a run, and
  nothing here pops back up a deep stack or overflows one.
- The four arrays are grouped by their arithmetic and by one push that
  writes three of them; the fourth, `0x41D`, is written somewhere this
  section did not find — only read, by the pop. That they are one structure
  is a reading of the layout, not a single routine seen filling all four.
- Section 5ae reads the gate in two races and reads its **branches** in the
  code. What it does not do is force it: no race was run with the gate
  flipped, so "the career's limit table is what a career race uses" rests
  on the branch and the reading, not on a changed outcome.
- The global set to 9 past the limit, at `0x03000058`, is **not** the race
  state of section 5x — that is a byte at the context's `+0x755`. ~~What
  `0x03000058` is, and whether 9 there means what 9 means at `+0x755`, is
  not established.~~ **`0x03000058` is `gRacePhase`, and 9 is "timed out"** (`include/race.h`); the
  byte at `+0x755` is its copy for the results (`racePhase`, `include/global.h`).
- ~~`DRIFT`'s 150 is unexplained. It is one of two things — a path drift never
  takes, or a word that means something else for that discipline — and
  nothing here distinguishes them.~~ **`DRIFT`'s 150 is 1:30 a lap** (`Race_SetTimeLimit`,
  `src/game/drift_score.c`).
- Section 5ad names `+0x411` from **one screen's** behaviour. The idiom is
  the same at all 51 sites, which is strong, but only the career's list was
  held shut; what the latch's body does on the other fifty is read, not
  seen.
- Holding it at one is a *negative* intervention: it shows what the setup
  does by removing it. It does not show that the latch is the only thing
  gating that body, and a screen whose setup has other guards would look
  the same.
- Section 5ac names `+0x4E` and `+0x49`'s bit 7 from **one writer and two
  events**. Both bytes are read elsewhere by code this spec has not
  followed, and nothing was forced: the prediction confirms what the setup
  *puts* there, not that anything downstream uses it as laps, opponents or
  traffic.
- The three ranked shapes — a latch, a gate, a countdown — are the idiom
  their sites share and nothing else. "Sat still while the cursor moved" is
  one list and one screen.
- Section 5ab's sweep follows a context base only `0x120` bytes past the
  pool-word load that produced it. One named offset — `+0x499`, the
  discipline counters — is reached by code whose base is loaded further
  back, and the sweep does not see it. The true number of fields is
  therefore **at least** 370, and the six per cent named is an **upper**
  bound on the coverage.
- The live pass stepped **one** list and read seven bytes. "Exactly one of
  the seven moved" is a statement about that list and those bytes, not
  about the context at large, and a byte that only changes on some other
  screen would read as constant here.
- Section 5aa's "no caller" rests on a `bl` scan of `0x000000`–`0x160000`
  and a word search for each entry address. A routine reached by an `ldr pc`
  or by arithmetic on a return address would be missed by both, and a
  caller outside that code region would be missed by the first.
- The frames compared in section 5aa are from **two** races. They are
  identical to the byte, which is strong, but they are a drag event and one
  circuit event driven without steering — not a tour of what the flags might
  have affected.
- The lock is read from `0x124BD6` and confirmed at two points — locked at
  `window 0 + row 6` against a counter of 3, open at every row with the
  counter at 14. It is not bisected: that the comparison is strictly
  `greater than` rather than `>=` is taken from the `bgt`, not from a run at
  the boundary.
- ~~The car ladder's flag at `+7` is unknown; it is 1 on five of the eighteen
  records. The 56 bytes between the visual table's end and the category table
  are unread.~~ **The flag marks the five NFS cars.** The 56 bytes are two tables and a byte of
  padding: `sGarageFieldMaxLevels`, eleven bytes, and `sPartLevelSteps`, eleven rows of four
  (`src/data/part_groups.c`).
- ~~How a progress value translates into races is not derived.~~ **A progress value is the number of
  career events won**, 80 at most; only the unlock-all routine, which nothing calls, writes 100
  (`src/game/career_progress.c`).
  The reward step
  raises the discipline's own counter and both progress counters by one each,
  but nothing here relates the 5 × 16 events to the 0..100 scale.
- Section 5n's three race numbers come from one drag race on one track with
  one fixed input sequence. They compare runs; they are not a measurement of
  a car's performance, ~~and what byte 5's three bits or byte 13's two nibbles
  *mean* is not established.~~ **and those bits are the neon's colour and four parts** (section 8).
- The menu-stack depth is a **menu** byte. During a race it read 4 in one run
  and 32 in another, so section 5g's driver uses the frame there, not the
  byte. And a race fades to black between events, which fools a single frame:
  two samples in a row are needed before calling a race over.
- ~~The next measurement is a **runtime** one.~~ Done, in section 5b, as far
  as the attract sequence reaches. What it cannot do is give the fields
  meanings, because meaning needs the garage and a race. **The next
  measurement is a driven one**: plant a profile — and *plant* it rather than
  poke it, which section 5f is the reason for — drive the front end, and read
  what the game offers. ~~the 18-bit
  field against the list of cars~~ — done in section 5c, which named the
  points field and withdrew the car-mask reading. ~~What is left is the 16
  three-bit fields against the sixteen circuits~~ — section 5d reached that
  screen: they colour it, and not one per track. **What is left is the career
  itself**: `GO UNDERGROUND` refuses a fresh profile and none of the mapped
  fields opens it, so the next measurement is in the save's other two blocks —
  the eighteen cars of fifteen packed bytes, and the records block — with the
  same method, a fill-and-diff then a bit slice.

## 7. Reproducing this

```powershell
$gbaPython -I scripts/decode_save.py `
    --rom "baserom.gba"

$gbaPython -I scripts/decode_save.py --check `
    --rom "baserom.gba"
```

And, given a 504-byte image from an emulator or a flash cart:

```powershell
$gbaPython -I scripts/decode_save.py --read saves\nfsu2.sav `
    --rom "baserom.gba"
```

That reverses each block on the way in, because a file is in the file's order
and section 5b is why. Pass `--as-is` for an image already in the game's
buffer order — one read straight out of RAM, for instance.

The check asserts the halfword at each of 66 cited instructions and 5 word
literals, both size descriptors, the container's bounds, the layout's
adjacencies, the 18 default bytes, a round trip through `build` and `parse`
with a negative control on the checksum, the block-reversal's involution,
section 5b's two corrections re-derived from the recorded runs with the
refuted reading as their control, section 5v's two tables — the ten
categories deriving the catalogue's 94 records, the gate byte against its
rule, and the unread `+4` against its three values — and section 5w's two
counters, planted and read back out of a resealed image with the halfword's
two flags left alone, plus its three ladders and the reward of eight, and
section 5x's measurements — the points that overflowed, the ten bytes the
win wrote, and the corrected race state — **267 checks** in all, none of
them needing an emulator.

The runtime half is EXP-0004:

```powershell
$gbaPython -I scripts/probe_save.py --rom $gbaRom --dump

$gbaPython -I scripts/probe_save.py --rom $gbaRom --plant --name METAPIX `
    --language 3 --settings 0x4d --pair 0x57 --field18 0x3ffff
```

Section 5x's race, which needs the libretro core:

```powershell
$gbaPython scripts/drive_career.py --rom $gbaRom --parts 10 --cars 8

$gbaPython scripts/drive_career.py --rom $gbaRom --garage --miles 500
$gbaPython scripts/drive_career.py --rom $gbaRom --garage --miles 0
```

The first wins `MAIN STREET DRAG 1` and prints the context on either side of
the win, the bytes the save then took and the frames of the two
announcements; the other two are the five-hundred-mile car and its control.
`--check` runs this section's offline assertions alone. The defaults are the
configuration that won: changing `--points` is enough to lose.

and, for the field hunt, two boots differing in one field with `--out`, then a
diff of the dumps:

```powershell
$gbaPython -I scripts/probe_save.py --rom $gbaRom --plant --fill 0x00 --out $env:TEMP\nfsu2_save
```

Section 5g's driver takes the unlock entries by name and reports the rows that
turn orange, reaching the list on its own:

```powershell
$gbaPython -I scripts/drive_front_end.py --rom $gbaRom --mode 0 --groups w1,w7,h3,bonus
```

`--bits` plants bare bits instead, counted from byte 36 bit 0, which is how
the table was found; `--shots` keeps every frame; `--check` runs the offline
half alone — the row bands, the threshold, and the three predicted plants
re-derived from `TRACK_UNLOCKS` without an emulator.

Section 5h is the same driver with `--race`, which opens the options screen,
starts the race and holds the accelerator, reporting what the game wrote:

```powershell
$gbaPython -I scripts/drive_front_end.py --rom $gbaRom --mode 1 --groups w0 --race 10
```

`--options` instead cycles the four rows of the options screen and counts the
values each one offers, against what the row records predict. Section 5i's
`--shift` reads the rev gauge before every chunk and presses `R` when the
revs are up, which is what keeps the car at speed:

```powershell
$gbaPython -I scripts/drive_front_end.py --rom $gbaRom --mode 1 --groups w0 --race 300 --shift
```

## 8. Settled by the sources (batch 702)

`src/` and `include/` rebuild the cartridge byte for byte. They were read again for what this page had left open.
Five statements published above were wrong: the withdrawal of the owned-car mask (section 5c), the withdrawal of the
gear that `R` changes (section 5j), the car given by five hundred miles (section 5l), `PERFORMANCE` without `CONTROLS`
and `NITROUS` (section 5u), and mode 5 as the circuit's (section 5al).

| Asked | Answer | Where |
|---|---|---|
| What is the 18-bit field? (5, 5b, 5c) | the owned cars, a bit a car, as first read; the withdrawal was wrong | `ownedCars`, `include/global.h`; `Car_SetOwned`, `src/game/profile_flags.c` |
| Why did any non-zero value list 18 cars? (5c) | the list has 18 rows in a link game, or once a car is owned while `gFirstCarBought` is 0; else 2. The lock is tested before the ownership | `RowCount`, `src/game/garage.c`; `CarList_GetRowCount`, `src/game/race_hooks.c`; `Car_GetLockState`, `src/game/profile_flags.c` |
| What are the sixteen three-bit fields? (5d, 5q, 5r) | progress gates, 0 to 5: how far the career has come through a circuit's five events. At any level but 0 a gate opens its track in the menus of `RACE NOW`; the career's own events open by the count won in each list (`eventsDone`, `src/game/events_list.c`). The Archway has two gates, and its drifts' gate opens no menu entry; the Airport's also opens the Freeway drag. Order: the drags of Main Street, the fairground and the warehouse; the drifts of the docks, the archway and the city's edge; then City Hall, Industrial Tour, Financial, Docks, Old City, Fairground, Stadium, Archway, Freeway, Airport | the `GATE_` names, `include/career.h`; `sTrackGates`, `src/data/event_lists.c` |
| Which are open in a new profile? | four, at 1: Main Street's drag, the docks' drift, City Hall, Freeway | `Career_ResetProgress`, `src/game/career_progress.c` |
| Which instruction extracts one? (6) | the header is unpacked field by field | `Save_UnpackHeader`, `src/game/save_header.c` |
| What did `R` do in the test races? (5i, 5j) | it changed up: a drag always has the manual gears | `src/game/asm/player_car_drive.s`; `sBitTests`, `src/data/drift_traffic.c` |
| Why does a lit neon change a race? (5n) | the time of the fade-in, not the car: the race's step is timer 3's count | `Garage_LoadNeons`, `src/game/car_effects.c`; `Palette_FadeRunUp`, `src/game/engine_palette.c`; `scripts/probe_neon_race.py` |
| Do five hundred miles give a car? (5l) | no: they open car 0 for sale, at ten points like the others | `Car_TestLadderLock`, `src/game/progress_gates.c`; `Shop_BuyCar`, `src/game/shop.c` |
| Which groups does `PERFORMANCE` draw? (5l, 5u) | all ten, eight rows at once | `PERFORMANCE_GROUPS`, `src/game/performance.c`; `sPackageGroups`, `src/data/part_groups.c` |
| What are a car's bytes 9 to 14? (5m, 5n) | byte 9, from bit 0: the bonus of engine, exhaust, drivetrain, chassis, rims and tires, turbo, suspension, brakes. Bytes 10 to 12: tires, rims, three of turbo, three of suspension, three of brakes, the inputs. Byte 13: instruments, engine management, nitrous delivery, nitrous optimization. Byte 14: the bonus of controls, the bonus of nitrous | `struct SaveCar` and `Save_Pack`, `src/game/save_parse.c` |
| What are `+6` and `+11` of an event? (5q, 5y) | a flag nothing reads in play, and reward flags that are saved and never tested | `Event_PickFlag`, `src/game/shop.c`; `Event_GiveFlagRewards`, `src/game/career_progress.c` |
| What are `+12` and `+13`? (5y, 5z) | the opponents' engine force in 256ths, less 16; the level of their ten groups of parts. A random or a custom race sets 112 and -1, which gives them the first car's own levels | `Career_TranslateMode`, `src/game/profile_flags.c`; `src/game/car_entity.c` |
| What does the price read? (5v) | nothing: 4 points a part, 10 a car | `PART_PRICE`, `src/game/shop.c`; `CAR_PRICE`, `src/data/cars_and_looks.c` |
| Where does a bonus part come from? (5v) | from a mini-game of the career whose target is beaten | `MiniGame_AwardPart`, `src/game/engine_tuning.c` |
| Who opens the looks at 99? (5w) | nobody: the counter stops at 80, and that level adds no choice | `Catalogue_TestGate`, `src/game/progress_gates.c`; `sPartLevelSteps`, `src/data/part_groups.c` |
| `+0x3FB`, `+0x411`, `0x03006158`, `0x03000058`? (5ab to 5ai) | the end of the list's window, the first row not shown; the screen has started; cars not put on the ground; the race's phase | `menuEnd`, `screenStarted`, `include/global.h`; `gSkipGrounding`, `include/cars.h`; `include/race.h` |
| `DRIFT`'s 150? (5ae) | 1:30 a lap | `Race_SetTimeLimit`, `src/game/drift_score.c` |
| What are the fourteen modes? (5al to 5ar) | 0 circuit, 1 sprint (in no menu), 2 drag, 3 drift, 4 lap knock-out, 5 time trial, 6 free run, 13 the garage's world. 8 to 11 are named by the tests as circuit, sprint, drag and lap knock-out over the link, and nothing writes 8 to 12 | the `MODE_` names, `include/global.h`; `src/game/race_modes.c` |
| Where does the guest's mode come from? (5as) | from the host's record | `MultiplayerScreen_Run`, `src/game/front_end_lobby.c` |
| Which record is which? (4, 6) | twelve drift scores; sixteen times, the four drags then twelve circuits, in the menus' order; then the eighty events by number, 15 to 29 being drift scores. A time loses its hundredths | `struct RecordsBlock`, `src/game/save_records.c`; `src/game/high_scores.c` |
| The bytes `0x152` to `0x157`? | written by nothing in the cartridge; the augmented build uses them | `struct SaveImage`, `src/game/save_parse.c` |
| `0x1EC` to `0x1F3`? | the best scores of Engine Tuning, Nitrous Tuning, Dyno Run and Pressure Tuning | the same |
| `0x08135C7C`? (6) | `VBlankIntrWait`, thirty times before a write, except in a mini-game's save | `Save_Write`, `src/game/save_io.c` |

| Why does byte 58 at `0xFF` stop the game? (5l) | its upper five bits are the current car, and 18 to 31 are read past the ends of the cars' tables | `Car_SetUp`, `src/game/car_setup.c`; `scripts/probe_frozen_save.py` |

Nothing of this spec is left among the open questions of [STATUS.md](../STATUS.md).

## 9. The file, compared whole (batch 712)

A `.sav` is the EEPROM's 512 bytes: the image's 63 blocks of eight, each block's bytes the other way round, then a
last block that nothing in the cartridge writes and that an erased chip leaves at `0xFF`. `scripts/save_file.py`
writes one from a readable JSON file and reads one back into it:

```powershell
$gbaPython -I scripts/save_file.py --rom $gbaRom --new --json output/save/new.json --sav output/save/new.sav
$gbaPython -I scripts/save_file.py --read output/save/new.sav --json output/save/mine.json
$gbaPython -I scripts/save_file.py --write output/save/mine.json --sav output/save/mine.sav
```

`scripts/probe_save_file.py` compares its files with the game's own, on mGBA:

| Compared | Result |
|---|---|
| 200 random profiles, by opposite pairs: the game reads the file, the 512 bytes are turned over in the chip, the game saves | the image's 504 bytes equal in all 200, the last eight left turned over; 200 profiles equal in memory; each of the 3,765 bits that the game's own values set seen at 0 and at 1 |
| an erased chip, a file with one bit wrong | the game writes the new profile's file, equal to `--new`, and after the choice of each of the four languages to `--new --language` |
| 48 such saves, with every level of every look, opened in the garage, and 48 in a race | all go on; a vinyl 63 on car 17, which the tool refuses, stops the garage |
| 163 files that the game saved on six walks of the menus | each the same after `--read` and `--write` |
| the stand-alone mGBA 0.10.5, its files read from the disk | the new profile's file where there was none and over a wrong one; a file made here kept as it is |

The other bits of the image are 0 in every save the game makes: those no field holds, the bytes `0x152` to `0x157`
among them, and the high bits of a field wider than its values. `--read` refuses a file that sets one, so also a save
of the augmented build that uses those bytes.

The highest values are the game's own: car 17, language 3, volumes 8, race music 7, transmission 1, gates 5, the
events of each list (15, 15, 15, 20, 15, or 255 for the last while it is closed), and the looks of
`sGarageFieldMaxLevels` (12, 12, 6, 19, 18, 42, then 47 for the paint and the tint, 6, 6, 6). The loader checks none
of them, and some stop the game when passed; both directions refuse them. What the tool does not check is likelihood:
a look may be on before the career opens it. An emulator observation, not a console one.
