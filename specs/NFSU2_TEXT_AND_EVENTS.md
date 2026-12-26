# NFS Underground 2 (GBA) — the text banks and the race-event schema

Cartridge: `NFSUG2` / `BNFE` / maker `69`, 8 MiB, SHA-256
`cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded`.

Implementation:
[`../scripts/decode_front_end.py`](../scripts/decode_front_end.py), with
`--check` asserting every constant below against the cartridge.

This document covers the front end's own data model: the string table its
text comes out of, the table of screens, and the **schema of a race event** —
eighteen named parameters with a minimum, a maximum and a label list, which
the cartridge carries because the designers' editor screen is still in it.

Every field of that schema is named by an instruction, not by the shape of
the data. The tool records the halfword at each citation, so a check proves
the instruction it rests on is still there and the reading was not a guess.

## 1. The string table is five banks of 861

The project already knew a pointer array of 4,305 entries at `0x78714C`
whose first 861 are `TEXT_*` keys, with the value for key *k* at *k* + 861
([the ROM map](../docs/NFSU2_ROM_MAP.md), measured by
[`extract_strings.py`](../scripts/extract_strings.py)). The resolver names
what the rest of it is.

At `0x081079E8` a routine takes a language in `r0` and a string id in `r1`
and returns a `char *`:

| Language | Bank | What it holds |
|---|---|---|
| 0 | `0x787EC0` | English |
| 1 | `0x788C34` | French |
| 2 | `0x78A71C` | Italian |
| 3 | `0x7899A8` | German |
| anything else | `0x78714C` | the **key**, e.g. `TEXT_DIFFICULTY_OPTION1` |

So `4,305 = 861 × 5`: one bank of keys and **one bank per language**, each
3,444 bytes, the five contiguous and in that order — and the languages are
`M4`'s four, measured from their contents (`SCARSO`/`MEDIO`/`ELEVATO` is
Italian, `LEICHT`/`MITTEL`/`SCHWER` German), not from the ROM's region code.

Two routes agree on those five addresses.
[`extract_strings.py`](../scripts/extract_strings.py) `--languages` derives
them arithmetically — bank *n* is the table's start plus *n* times the key
offset it measured from the keys that name their own value — and lands on the
same four the resolver loads as literals.

Note the order. The arms for languages **2 and 3 are not in address order**:
language 3 is the third bank and language 2 the fourth. A reading that
assumed `bank = first + language × 0xD74` would have shown German text to an
Italian player, and nothing in the data says otherwise — only the switch does.

### The fallback, and the one thing it proves

Languages 1, 2 and 3 take their entry's `strlen` (`0x0812CD44`) and, when it
is **1 or less**, return a single fixed string instead:

```
08107a3c  ldr   r1, [pc, #0x10]      ; 0x0878a71c, the Italian bank
08107a42  ldr   r0, [r4]
08107a44  bl    #0x812cd44           ; strlen
08107a48  cmp   r0, #1
08107a4a  bgt   #0x8107a58           ; long enough: return it
08107a4c  ldr   r0, [pc, #4]         ; 0x0878b490
```

`0x78B490` reads **`need translation`**, and it is the first byte after the
last bank — the authors' placeholder, stored where the tables end.

It is also unreachable in the shipped cartridge: of the
**3,444 entries in the four language banks, 0 are one byte or shorter**. The
game was finished. Language 0 has no fallback arm at all, which fits: it is
the language the placeholder is written in.

### The keys are sorted with the underscore read as a space

The project's record said "alphabetical order". Under a plain byte
comparison that is false — **28 of the 860 adjacent pairs are inverted**,
starting with `TEXT_ARCHWAY_DRIFT5` before `TEXT_ARCHWAY1`. Replace the
underscore with a space and **0 of 860** are:

| Rule | Adjacent pairs out of order |
|---|---|
| `a < b` on the bytes | 28 |
| the underscore read as a space | **0 of 860** |

That is the designers' tool sorting display names, and it is the same rule
that puts `PAINTS10` before `PAINTS2` — the digits are text too. It matters
in section 5, because a string id *is* a position in this order.

### What the keys leak

The key bank is a list of 861 symbol names, so it is also a list of what the
game once had. `TEXT_CATCH_UP_UNUSED` and `TEXT_TRAFFIC_OPTION_REMOVED` are
in it — the latter at id 448, immediately before `TEXT_TRAFFIC_OPTION1` at
449 — along with the typos `TEXT_WEATHER_SWOW` and
`TEXT_VIEW_CHALLENG_BOARD`.

## 2. Forty-two screens

`0x78D8A4` holds **42 words**, every one an odd (Thumb) ROM pointer,
terminated by a word that is not a pointer at all (`0xA4`). Each is a front
end screen's single entry point; the one this document is about is number
**5**, `0x08123FE1`.

A screen's entry point takes one argument in `r0`, which it passes on to its
row drawer unread, keeps its state in the shared block at `[0x030058AC]`, and
returns 0:

| Context field | Use | Native source |
|---|---|---|
| `+0x3F8` | ~~the scroll~~ the cursor's row on the screen, a **signed** byte added to the first field (batch 702) | `ldrsb` at `0x08124196` |
| `+0x3FE` | ~~the cursor row~~ the first field on the screen (batch 702) | stored at `0x081241F4` |
| `+0x3FF` | ~~the last visible row~~ the field after the last on the screen (batch 702) | stored at `0x081241FE` |
| `+0x411` | entered-once flag; set to 1, and the first entry starts at row 0 with 9 as the end | `0x08123FF8` |
| `+0x4F4 + 16n` | row *n*, sixteen bytes, its value at `+0x04` | sections 6 and 7b |

~~Ten rows are on screen at a time (`0` to `9`)~~ Nine rows are on screen at a time (`EDITOR_ROWS`,
`src/game/setting_screens.c`), which is why the schema needs a scroll at all: it has eighteen.

## 3. The schema: eighteen records of twenty-eight bytes

`0x78D164`, stride 28, read by the editor at `0x08124118` and `0x08124292`.
The stride is the cartridge's own arithmetic, `index × 8 − index`, then `× 4`:

```
0812412e  lsls  r0, r1, #3
08124130  subs  r0, r0, r1
08124132  lsls  r0, r0, #2        ; index * 28
08124134  adds  r0, r0, r4        ; + 0x0878d164
```

| Offset | Size | Field | Native source |
|---|---|---|---|
| `+0x00` | 16 | the name, NUL-padded, drawn as a `char *` | `r1 = r5` into the drawer at `0x081242A8` |
| `+0x10`–`+0x13` | 4 | zero in all eighteen; no instruction reads them | — |
| `+0x14` | 1 | **the minimum** | `ldrb r3, [r1, #0x14]` at `0x08124154` |
| `+0x15` | 1 | **the maximum** | `ldrb r3, [r1, #0x15]` at `0x081241C4` |
| `+0x16` | 1 | **does this value have words for a name** | `ldrb r4, [r5, #0x16]` at `0x081242AC` |
| `+0x17` | 1 | zero in all eighteen | — |
| `+0x18` | 2 | **the string id of the first label** | `adds r0, #0x18` / `ldrh r1, [r0]` at `0x081242B4` |
| `+0x1A` | 1 | **can this row be changed** | `ldrb r0, [r0, #0x1a]` at `0x08124136` |
| `+0x1B` | 1 | zero in all eighteen | — |

`+0x14` and `+0x15` are the minimum and the maximum because of how the field
*wraps*, not because the values look like a range. Pressing left:

```
08124144  ldr   r2, [pc, #0x24]    ; 0x03006430, the live values
08124152  ldr   r0, [r2]           ; this field's value
08124154  ldrb  r3, [r1, #0x14]
08124156  cmp   r0, r3
08124158  bne   #0x8124170         ; not at the minimum: subtract 1
0812415a  ldrb  r0, [r1, #0x15]    ; at it: wrap to the maximum
```

and pressing right is the same two loads the other way round
(`0x081241C4`, `0x081241CA`). The four cursor and value keys are the GBA's
own bits of the mask at `0x03006704` — `0x10` right, `0x20` left, `0x40` up,
`0x80` down — and both of A and B leave the screen through `0x08126A34`.

### The count is the cartridge's, not the reader's

Eighteen is not where the names stop looking like names. The cursor's own
clamp says it:

```
081240d6  cmp   r1, #0x11
081240d8  bgt   #0x812410c         ; down, at field 17, does nothing
```

and the snapshot of section 6 copies `0x11 + 1` values (`cmp r2, #0x11` at
`0x08127554`). Two independent bounds, both 18.

## 4. What the eighteen are

| # | Name | Range | Editable | Labels from |
|---|---|---|---|---|
| 0 | `Tuning` | 0..1 | yes | id 855 |
| 1 | `Event Number` | 0..64 | no | — |
| 2 | `Unlock Flag` | 0..64 | no | — |
| 3 | `Reward Type` | 0..64 | no | — |
| 4 | `Event Type` | 0..3 | no | id 88 |
| 5 | `Race Type` | 0..1 | no | — |
| 6 | `Track Number` | 0..64 | no | — |
| 7 | `Catchup AI Type` | 0..1 | yes | id 86 |
| 8 | `Time Estimate` | 0..100 | no | — |
| 9 | `Opponent 1` | 0..3 | no | — |
| 10 | `Opponent 2` | 0..3 | no | — |
| 11 | `Opponent 3` | 0..3 | no | — |
| 12 | `Traffic` | 0..2 | yes | id 449 |
| 13 | `Start pos` | 0..3 | yes | — |
| 14 | `Difficulty` | 0..2 | yes | id 130 |
| 15 | `Drift Multi Easy` | 1..10 | yes | — |
| 16 | `Drift Multi Med` | 1..10 | yes | — |
| 17 | `Drift Multi Hard` | 1..10 | yes | — |

Eight rows are editable and ten are not, and the split is informative: the
ten locked rows are the ones an *event* fixes — its number, its unlock bit,
its reward, its type, its track, its three opponents, its estimated time —
while the eight open ones are what a tester changes to try the same race
again. `Track Number`'s maximum is 64, not the 32 tracks this project has
counted gates for, so the range is the editor's limit and not a count.

`+0x1A` does two jobs: it gates the left and right keys (`0x08124136`,
`0x081241A6`) and it picks the row's colour, 0x10 against 8
(`0x081242C8`). A locked row is drawn dimmer *and* refuses to move, from one
byte.

## 5. The labels, and the two rows that print the wrong words

`+0x16` and `+0x18` turn a number into words: the label is the string at
**`+0x18` plus the value**, drawn by the same call that draws the name. The
drawer tells a pointer from an id by magnitude:

```
08107ab6  ldr   r0, [pc, #0x2c]    ; 0x0000ffff
08107ab8  cmp   r5, r0
08107aba  bls   #0x8107af0         ; <= 0xffff: a string id, resolve it
                                   ; above:     a char *, draw it
```

Three of the five fields land on families the authors wrote for this, and
they read correctly in all four languages — **8 labels of 8**:

| Field | Value | Key | English | French | Italian | German |
|---|---|---|---|---|---|---|---|
| `Catchup AI Type` | 0 | `TEXT_CATCHUP_OPTION1` | ON | AVEC | ON | EIN |
| | 1 | `TEXT_CATCHUP_OPTION2` | OFF | SANS | OFF | AUS |
| `Traffic` | 0 | `TEXT_TRAFFIC_OPTION1` | LIGHT | LEGER | SCARSO | LEICHT |
| | 1 | `TEXT_TRAFFIC_OPTION2` | MEDIUM | MODERE | MEDIO | MITTEL |
| | 2 | `TEXT_TRAFFIC_OPTION3` | HEAVY | CHARGE | ELEVATO | SCHWER |
| `Difficulty` | 0 | `TEXT_DIFFICULTY_OPTION1` | EASY | FACILE | FACILE | LEICHT |
| | 1 | `TEXT_DIFFICULTY_OPTION2` | DEFAULT | PAR DEFAUT | NORMALE | NORMAL |
| | 2 | `TEXT_DIFFICULTY_OPTION3` | HARD | DIFFICILE | DIFFICILE | SCHWER |

Each of those keys repeats its own field's name, which is as close to a
signature as a data table gets: `Catchup AI Type` reads
`TEXT_CATCHUP_OPTION*` and nothing else does.

The other two do not work, and the reason is section 1's sort rule.

- **`Tuning`**, base 855, prints `TEXT_YES` for 0 and **`TEXT_YOU_HAVE_WON`**
  for 1. There is no `TEXT_NO` next to `TEXT_YES`: `TEXT_NO` is id **289**
  and `TEXT_YES` is **855**, 566 apart, because the ids follow the keys in
  sorted order. No base makes YES and NO adjacent, so the screen says
  `YOU HAVE WON`.
- ~~**`Event Type`**, base 88, prints `TEXT_CIRCUIT`, then
  `TEXT_CIRCUIT_LEVEL1`, `2` and `3` — the keys that happen to sort after
  it.~~ **Vindicated.** Those four ids are a family the game itself uses: the
  career screen draws `CIRCUIT` and, inside it, `LEVEL 1`, `LEVEL 2` and
  `LEVEL 3` (EXP-0004 §10). Reading
  four consecutive ids as a misfire because their *names* looked odd was the
  mistake; the screen settles it. The verdict stands for `Tuning` alone,
  where `TEXT_NO` is 566 ids away and no base can reach both.

The mechanism is right in all five cases; the data is wrong in ~~two~~ **one**.
A `base + value` enumeration only works where the author also *created* the
family so that it sorts consecutively, which is what `*_OPTION<n>` is for —
and `TEXT_CIRCUIT`, `TEXT_CIRCUIT_LEVEL1..3` turns out to be such a family,
which only the running game could say.

## 6. Where the values live

One word per field, in field order, at RAM `0x03006430`. The editor reads
and writes them directly (`r2 = index × 4 + 0x03006430`, `0x08124144`).

They are filled by the routine at `0x08127538`, which is a column read out of
the menu rows:

```
0812753c  ldr   r6, [pc, #0x24]    ; 0x03006430
0812753e  ldr   r5, [pc, #0x28]    ; 0x030058ac
08127540  movs  r3, #0x9f
08127542  lsls  r3, r3, #3         ; 0x4f8
08127548  lsls  r1, r2, #4         ; row * 16
0812754e  ldrh  r0, [r0]           ; the row's value
08127550  stm   r4!, {r0}
08127554  cmp   r2, #0x11          ; eighteen rows
08127558  movs  r0, #1
0812755a  str   r0, [r6]           ; and word 0 forced to 1
```

So a row of the generic menu is 16 bytes and the snapshot flattens eighteen of
them into the array. ~~Its value is a halfword at the row's start~~ — the row
starts four bytes earlier than that, and `+0x4F8` is its value; section 7b
reads the whole record off the screen that writes it. Word 0 is
then forced to 1 — the same slot `Tuning` occupies, whose range is 0..1.

Two of the eighteen are taken back out again at `0x0812756C`, called from the
race-start path at `0x0811F710`:

| Word | Field | Destination |
|---|---|---|
| 12 | `Traffic` | `0x030063B0`, as a byte |
| 14 | `Difficulty` | `0x030057B4`, as a word |

and that routine does nothing unless word 0 is **zero**, so the array's first
slot is read as a flag by one consumer and as `Tuning` by the editor. ~~Which
of the two the engine means is not settled here.~~ **One switch, the first row of the tuning
screen.** At 1, which `Settings_Snapshot` (`src/game/front_end_menus.c`) always writes, the game
keeps its own rules. At 0, `Settings_Apply` takes the screen's traffic and difficulty, and a drift's
multiplier no longer falls (`src/game/drift_score.c`).

## 7. The records the eighteen names describe: ~~not in the cartridge~~, found

The schema declares a range per column. A row of eighteen bytes that fits all
eighteen ranges occurs at random with probability **6 × 10⁻²⁷**, so the
ranges themselves are a search predicate strong enough to sweep 8 MiB with.
`decode_front_end.py` does exactly that: one bitmask per column, ANDed, then
ANDed again under each stride.

| Column width | Strides tried | Rows required | Bases found |
|---|---|---|---|
| 1 byte | 18, 19, 20, 22, 24, 26, 28, 32, **36**, 40, 44, 48, 64 | 16 | 0, except **109 at stride 36** |
| 2 bytes, high byte zero | 36, 38, 40, 44, 48, 56, 64, 72, 80 | 16 | **0** |

Of 8,388,590 offsets, only **5,202** hold even one fitting row with byte
columns and **4** with halfword columns, which is the measure of how narrow
the predicate is.

The 109 survivors are not records. They fall in three runs, each inside data
this project has already decoded, and **none of them is aligned to the
records of the table it sits in**:

| Run | What is there |
|---|---|
| `0x1E07E3`–`0x1E1857` | the text drawer's own style table at `0x1E0018`, 36-byte self-numbered records |
| `0x1F2BFB`–`0x1F3FF3` | the numeric tables below the car atlases |
| `0x65A7F7`–`0x65BFBB` | the world texture directory at `0x65A584`, 36-byte records |

Two tables of 36-byte records holding small numbers will contain unaligned
18-byte windows that fit any permissive set of ranges; that is what stride 36
found, and the alignment test is what tells it apart from a hit.

So: **the event database is not stored as one row of these eighteen columns
in schema order**, at any of those strides, as bytes or as halfwords. That
closed a guess, not the question — and the subsection below answers the
question. The sweep was right and its reading was right: an event record is
four bytes, not eighteen columns, so no stride and no mask over eighteen
ranges could have found it.

### Found: `0x77C2EE`, and it is four bytes a row

EXP-0004 section 22 found the table,
and the reason this section missed it is the first thing to record: **an
event is not a row of the schema's eighteen columns.** It is **four bytes** —
an event-name string id and a track-table index — and the rest of what
`EVENT INFO` prints is not in it.

The five lists sit immediately before the per-mode track menus at `0x77C4EC`
and are built exactly like them: an 82-byte record, a `u16` count, then up to
twenty `(u16 name id, u16 track index)` pairs.

| List | At | Count | What it holds |
|---|---|---|---|
| 0 | `0x77C2EE` | 15 | `DRAG` — MAIN STREET, FAIRGROUND, WAREHOUSE |
| 1 | `0x77C340` | 15 | `DRIFT` — DOCKS, ARCHWAY, CITY'S EDGE |
| 2 | `0x77C392` | 15 | `CIRCUIT` level 1 — CITYHALL, INDUSTRIAL TOUR, FAIRGROUNDS |
| 3 | `0x77C3E4` | 20 | level 2 — FREEWAY, STADIUM, DOCKS, THE ARCHWAY |
| 4 | `0x77C436` | 15 | level 3 — FINANCIAL, OLDCITY, AIRPORT |

**15 + 15 + 15 + 20 + 15 = 80**, which is the number `VIEW PROFILE` counts.
All eighty names are distinct, every track index is **odd** — the same
sixteen forward halves the unlocks use — and **22 of 22** rows read off the
career's own screens agree with the ROM **in order**: the nine visible rows
of `DRAG` and the thirteen of `CIRCUIT` level 1.

The event names are their own strings, five per track in consecutive ids
(`TEXT_CITYHALL1`…`5`), which is the same base-plus-index habit the schema's
`+0x18` field has — and it is why a search for the *names* found nothing:
nothing stores eighty ids, the table stores one per event and the families
are in the string table.

Two facts fall out of the counts. `THE ARCHWAY` carries **ten** events,
because `THE ARCHWAY 1-5` and `ARCHWAY DRIFT 1-5` are both on track 23. And
one of the sixteen tracks, index **7**, has **no events at all** — one of the
two tracks the save's bonus entry unlocks.

### The index table, and where the four parameters are not

Ten bytes sit immediately before the first record, at **`0x77C2E4`**: five
`(first event, count)` pairs — `(0,15) (15,15) (30,15) (45,20) (65,15)`. So
the five lists are **slices of a global 0–79 index**, each count written
twice, once here and once in its own record's header. That is how a screen
turns "the third row of CIRCUIT level 2" into one number.

### The parameters: `0x78D9D4`, fourteen bytes an event

~~What is still not found is the rest of `EVENT INFO`.~~ Reading the routine
that draws it settles it. At `0x0812_52A0`–`0x0812_53E2` the screen takes the
global event index, computes `index × 8 − index` then `<< 1` — **× 14** — and
reads a table at **`0x78D9D4`** byte by byte:

| Byte | What | How the screen uses it |
|---|---|---|
| +0 | the **save's unlock entry**, 0–15 | — |
| +1 | direction | indexes the `DIRECTION` list at `0x78D4EC` |
| +2 | laps | drawn as a number under `TEXT_NUM_LAPS` |
| +3 | traffic | indexes the `TRAFFIC` list at `0x78D4F4` |
| +4 | opponents | drawn as a number under `TEXT_OPPONENTS` |
| +5 | the event **type**, a single bit | — |

Eighty records of fourteen bytes, ending exactly at `0x78DE34`.

Four laws hold across all eighty:

- `+1` is only ever 0 or 1;
- `+5` is always **one bit**, and it **partitions the five lists**: every
  `DRAG` event is 1, every `DRIFT` event is 2, and the three `CIRCUIT` lists
  hold only 4, 8 and 16 — an independent agreement between two tables
  indexed by the same global number;
- `+0` names, for **80 of 80** events, the very track the event list gives;
- and the two events read off `EVENT INFO` match field for field — event 0
  `(0, 1, 1, 1)` and event 30 `(0, 3, 1, 0)`.

**Byte 0 is not a track index.** It is the index of the save's **unlock
entry** — 0–9 the word's, 10–14 the halfword's, 15 the bonus — in exactly
the order the [save spec](NFSU2_SAVE_FORMAT.md) section 5g measured one entry
at a time. Which answers that section's open question: entries **4 and 13
both name track 23**, 4 for `THE ARCHWAY`'s drift events and 13 for its
circuit ones. `w4` was never idle; it unlocks the drift half of a track whose
circuit half another entry owns.

Four places were ruled out before that, and they are worth keeping because
they are what sent the search to the code:

- **not in the record.** `2 + 20 × 4 = 82` exactly: the 82-byte record has no
  spare room at all.
- **not after the lists.** `0x77C488`–`0x77C4EC` is the track-order data the
  menus use — the same twelve indices repeated.
- **not in the menu row array.** `EVENT INFO` is not built from the 16-byte
  row records at the context's `+0x4F4` that section 7b decoded: every row
  there reads label 0, value 0 while the screen is up.
- **not in the screen context at all.** Across three events, a 2 KiB diff of
  the context moves **seven bytes**: the cursor at `+0x3F8` (0, 1, 2) and
  menu-stack bookkeeping. The screen takes the event index and reads the rest
  **straight out of the ROM**.

A sweep for an 80-byte array of event *types* — fifteen of one value,
fifteen of another, as lists 0 and 1 would require — returned 24 candidates
ROM-wide and none survived the third list. All of which said the same thing:
**stop guessing at the data and read the code**, which is what found it.

### The game draws one

EXP-0004 section 21 opens the career
with a car owned, and its `EVENT INFO` screen prints a record field by field:
`EVENT` `TIME TRIAL`, `LEVEL` `1`, `CITYHALL 1`, `DIRECTION` `FORWARD`,
`OPPONENTS` `0`, `NUM LAPS` `3`, `TRAFFIC` `LIGHT`. A level lists thirteen
such events by name.

That does not find the table, but it changes what the search is: the next
sweep looks for a row carrying a **track index, a level, a direction bit, an
opponent count, a lap count and a traffic setting** — six fields with known
values for a known first event — rather than eighteen columns in the
schema's order, which this section has now ruled out.

## 7b. The rows themselves, and the menu that writes them

Section 8 asked for the writer of the row array. It is **screen 4**, the
race-options menu, and it is the only screen in the front end that builds
rows: five blocks, one per game mode at the context's `+0x4C`, each writing
its rows a field at a time. Reading those stores gives the record, and
corrects section 6.

~~The row array starts at the context's `+0x4F8`.~~ A row **begins four bytes
earlier**, at `+0x4F4`, with its label; `+0x4F8` is the value inside it. The
two readings differ by exactly the field the snapshot does not copy:

| Offset | Size | Field | How it is known |
|---|---|---|---|
| `+0x00` | 4 | the label: a string id, or a `char *` by the `0xFFFF` rule of section 5 | written first in every row, `0x0811F7B4` and on |
| `+0x04` | 2 | ~~**the value**~~ **the lowest value** (`value`, `struct MenuRow`, `include/global.h`); in the settings' screens it is the value | the halfword the snapshot of section 6 reads, `+0x4F8` for row 0 |
| `+0x06` | 2 | **the maximum** | 1, 4, 2, 1 against option lists of 2, —, 3, 2 |
| `+0x08` | 2 | ~~0 or 1; the floor of the number row~~ **the value shown** (`shown`) | 1 for `NUM LAPS`, which starts at one lap |
| `+0x0A` | 1 | a small number, one per row | 4, 2, 3, 5 in mode 0; ~~not decoded~~ what the row sets: 0 the difficulty, 1 the opponents, 2 the laps, 3 the traffic, 4 the direction, 5 the catch-up (`kind`) |
| `+0x0B` | 1 | **whether `+0x0C` holds a list** | 1, 0, 1, 1 — zero on the one row with no list |
| `+0x0C` | 4 | the option list: a pointer into the long array of string ids | `0x0878D4EC`, `0x0878D4F4`, `0x0878D540` |

`+0x06` is the maximum because it is **one less than the length of the list
the same row points at**, on all three choice rows, and because the number row
that has no list carries 4 with a floor of 1 — one to four laps.

### What the shipped menu offers

Mode 0 writes four rows and ends with `movs r3, #4` at `0x0811F89A`:

| Row | Label | Key | Choices |
|---|---|---|---|
| 0 | DIRECTION | `TEXT_DIRECTION` | `FORWARD`, `REVERSE` (ids 134, 135) |
| 1 | NUM LAPS | `TEXT_NUM_LAPS` | a number, 1 to 4 |
| 2 | TRAFFIC | `TEXT_TRAFFIC` | `NONE`, `LIGHT`, `HEAVY` (448, 449, 451) |
| 3 | CATCH UP | `TEXT_CATCH_UP_UNUSED` | `ON`, `OFF` (86, 87) |

Row 0 is the other half of the
[model spec](NFSU2_MODEL_FORMAT.md)'s section 8ab: the direction a circuit is
driven is one bit, and this row is where it is set.

### A second drift, and it points the same way

Section 5 found the editor's `Tuning` row printing `YOU HAVE WON` because a
`base + value` enumeration assumes ids that sort consecutively. `TRAFFIC` says
the same thing from the other end.

| | Its three ids | Its words |
|---|---|---|
| the editor, `base + value` from 449 | 449, 450, 451 | LIGHT, MEDIUM, HEAVY |
| the menu's own list at `0x78D4F4` | **448, 449, 451** | NONE, LIGHT, HEAVY |

They agree on **1 of 3**. The shipped game skips 450 — `MEDIUM` — and begins a
place earlier, at the id whose key is `TEXT_TRAFFIC_OPTION_REMOVED` and whose
words are `NONE`. The key records its own history: an option was removed, the
replacement took a new id outside the family, and the family's `OPTION2` was
left in the table. The explicit list followed; the editor's arithmetic did not.
`CATCH UP` carries the same kind of fossil in the other direction — its label
is `TEXT_CATCH_UP_UNUSED`, a key that says unused, used.

So where the two disagree, the list is the game and the schema is the
intention. That is worth stating as a rule, because the schema is the more
inviting of the two to read.

### Counted on the screen, and what the floor really is

EXP-0004 section 14 drives this screen
with [`drive_front_end.py`](../scripts/drive_front_end.py) and presses
`RIGHT` on each row eight times, hashing the band the value is drawn in. The
number of distinct values is the row's own bound, read off the screen rather
than out of the ROM for the first time.

| Row | `floor` | `maximum` | Values on screen |
|---|---|---|---|
| DIRECTION | 0 | 1 | **2** |
| NUM LAPS | 1 | 4 | **4** |
| TRAFFIC | 1 | 2 | **3** |
| CATCH UP | 0 | 1 | **2** |

Three of the four are what `maximum - floor + 1` predicts. `TRAFFIC` is not,
and it is the row that settles the field:

- a row **with** an option list runs `0` to `maximum`, so its count is the
  length of its list — 2, 3 and 2, exactly the three lists decoded above;
- a row **without** one runs `floor` to `maximum`, as NUM LAPS does from 1
  to 4;
- and every row opened on the value its `+0x08` names: `FORWARD`, `1`,
  `LIGHT`, `ON`.

So **`+0x08` is the value the row opens on, not a lower bound**. **It is the value itself: the keys
change it, and `+0x04` is the lower bound** (`CustomRace_Run`, `src/game/track_choice.c`).
The name
`ROW_FLOOR` is kept because callers use it, but a floor is what it is not:
`TRAFFIC` opens at 1 and reaches 0. Every row **wraps** — eight presses give
a clean period, never a clamp.

One consequence for the section above. `TEXT_TRAFFIC_OPTION_REMOVED`, the key
that records its own history, is the **third value on the screen**: press
`RIGHT` twice from `LIGHT` and the shipped game offers `NONE`. The option was
not removed; its id was.

### Limits of this section

- ~~Mode 0's four rows are decoded; the other four blocks were read only far
  enough to see that they begin the same way and end with their own count.~~ **All are read**
  (`src/game/track_choice.c`): the table of section 10.
- ~~`+0x0A` has one value per row and no meaning here.~~ **It says what the row sets** (`kind`).
- ~~`+0x08` is the floor for the number row, and 0 or 1 elsewhere with no
  reading that covers both.~~ It is the value the row **opens on**, measured
  on all four rows above. ~~What it is not is a lower bound, and for the number
  row the two coincide, so the subsection above cannot tell which of the two
  the field means there.~~ **It is the value shown; the lower bound is `+0x04`**
  (`include/global.h`).
- The on-screen counts are of mode 0's four rows, reached from the first two
  race types. The other modes' rows were not cycled.
- The eighteen slots the snapshot copies are **not** eighteen rows. No screen
  in this front end writes more than five, so slots past a menu's row count
  hold whatever the previous screen left there. That is a reading of the
  writers, not an observation of the array in a running game.
- ~~Nothing here says which mode reaches which block, or which screen runs
  before the snapshot.~~ **The snapshot is taken when the front end opens** (`FrontEnd_OpenFirst`,
  `src/game/front_end_states.c`), before any of these screens. Section 10 gives the rows of each
  mode.

## 7c. The MINI GAMES row, and the rules the cartridge ships

The main menu's third row is the one this project had never opened. It
holds four **tuning** games:

```
ENGINE TUNING   NITROUS TUNING   DYNO RUN   PRESSURE TUNING
```

Their text ids — 271 to 274, keys `TEXT_MINIGAME1` to `TEXT_MINIGAME4` —
sit together at **`0x78D894`**, and a run of Thumb pointers begins four
words later at **`0x78D8A4`**: `0x0811E32D`, `0x0811EA9D`, `0x0811EFB1`,
`0x0811F245` and more.

### The game explains itself

Beside the names the string table carries a whole `TEXT_MINI_*` family,
including **ten instruction strings** that are the rules of each game:

| | |
|---|---|
| `INST1`, `INST2` | press A and B rapidly to drain an N2O tank — how many units before the limit runs out? |
| `INST3`, `INST4` | use A and B to control the readout; keep within the safe zone to avoid engine damage |
| `INST5`–`INST7` | wait for the timing gauge, stop the needle on the target with A, avoid the red danger zone |
| `INST8`–`INST10` | reduce pressure by pressing the buttons as they pass the green line; mistakes increase engine stress; **too much stress and your engine will blow** |

That last line is the same failure the race's phase **8** names — the
blown engine of the save spec's section 5am. The cartridge describes it in
plain English on one screen and enforces it with a clamped counter on
another.

They score in words, not positions: `PERFECT`, `GOOD`, `OK`, `MISS`,
`LOW`, `HIGH`, `FAILURE`, `GAME OVER`, `SCORE`, `TEST`, `TIMING`.

### All four are locked, and not by the career

On the screen all four rows are **grey**, and pressing `A` does nothing.
They stayed grey with: (**Corrected in batch 702**: a new profile opens `ENGINE TUNING`. The
profiles used here were planted, with that field at 0.)

| planted | |
|---|---|
| every unlock entry | at its top value |
| the two career counters | 90 and 90 |
| all five discipline counters | 12 |
| the points | 1023 |

So the gate is **none of those**. ~~This project has not found what opens
them.~~ Section 7d found it.

## 7d. What greys the mini games

### The loop that draws them

`0x123840` to `0x1238BE` runs `r4` from 0 to 3 over the id table and calls
the text drawer once per row. Everything about a row's appearance is one
argument, computed just before the call:

```
08123844  r0 = ctx[0xFE << 2]      ; the cursor's row, +0x3F8
08123854  cmp  r4, r0
08123856  bne  #0x812388c          ; not the cursor
08123858  r0 = r5 >> 16            ; this row's bit index
0812385a  bl   #0x812b118          ; is it unlocked?
0812385e  cmp  r0, #0
08123860  bne  #0x8123874
08123862  r2 = 0                   ; the cursor, and locked
...
0812388c  r0 = r5 >> 16
0812388e  bl   #0x812b118
08123892  r2 = 8                   ; unlocked
08123894  cmp  r0, #0
08123896  bne  #0x812389a
08123898  r2 = 0x30                ; LOCKED -- the grey
```

`r5` grows by `0x80 << 9` each row, so `r5 >> 16` is simply the row
number. So the style is **one bit**: `8` when set, **`0x30`** when clear,
and `0` for the cursor's own row while it is locked.

### The bit

`0x12B118` is four instructions of pure bit test:

```
0812b11e  r0 = [0x030058AC]        ; the screen context
0812b122  r1 = 0x9E << 2 = 0x278
0812b128  r0 = ctx[0x278]          ; a HALFWORD
0812b12c  r1 = 1 << r2
0812b12e  r0 = r0 & r1
```

**`+0x278` is the mini games' unlock mask**, one bit per game — and it
sits four bytes past the two career progress counters at `+0x274` and
`+0x275`, which is why no amount of career planting moved it.

Six sites touch it: a setter at `0x12B054`, this test, a bit-setter at
`0x12B200` (`mask | 1 << r0`), a constant writer at `0x12B374`, and two
save sites. The constant writer is a routine, `0x12B370`, whose **entire
body** is:

```
0812b370  r0 = [0x030058AC]
0812b374  r1 = 0x9E << 2
0812b37a  r1 = 0x0000FFFF
0812b37c  strh r1, [r0]
0812b37e  bx   lr
```

— unlock everything.

### Four bits of it are saved

The packer at `0x12C54C` shifts the mask **left by four** and drops it
into the **high nibble** of the context byte at `+0x4B1`, keeping that
byte's low nibble. Only four bits survive — one per game, and no more.
The same routine packs the career's car counter from `+0x275` into
`+0x4AD`, shifted by one.

### Forced, and it opens

Held at `0xFFFF` through the menu, the row the walk pressed `A` on
**opened**:

```
ENGINE TUNING
USE THE A AND B BUTTONS TO CONTROL THE READOUT
KEEP WITHIN THE SAFE ZONE TO AVOID ENGINE DAMAGE
HIGH SCORE: 0
```

Which confirms the mask controls the lock, and pairs one game with its
rules by measurement: **ENGINE TUNING is the readout in the safe zone**,
`INST3` and `INST4` — not the timing needle.

### Limits

The force writes a word, so it also cleared `+0x27A`; the menu was already
drawn grey when the window opened, and what turned white is the game that
was entered, not a re-drawn list. ~~What *sets* the mask in ordinary play
was not followed.~~ Section 7e follows it.

## 7e. What opens a mini game: winning, at two moments

The bit-setter is `0x12B1F8` — take a row in `r0`, `mask |= 1 << r0` — and
it has four callers, all inside one routine at **`0x12BF64`**, which the
race's own ending calls from `0x0FC8B8`.

### Three conditions, in order

```
0812bf66  r5 = [0x03006484] + 1      ; the event number
0812bf94  cmp  r5, #5
0812bf96  beq  on
0812bf98  cmp  r5, #0xA
0812bf9a  bne  out                   ; only the 5th and the 10th
0812bf9c  bl   #0x812c230            ; and only if the race was WON
0812bfa0  cmp  r0, #0
0812bfa2  beq  out
0812bfa8  bl   #0x812b1d0            ; and only if the moment is unspent
0812bfae  cmp  r2, #0
0812bfb0  bne  out
```

- **The event number.** A byte at `0x03006484` plus one, and only **5** or
  **10** go any further. Two moments in a career, no others.
- **The win.** `0x12C230` is the test section 5w already named: it calls
  the three failure predicates on the context's race byte and returns
  not-won if any of them holds.
- **The moment must be unspent.** `0x12B1D0` reads a *second* mask, at
  **`+0x276`** — two bytes before the one that greys the menu — and
  indexes it by the moment rather than by the game.

### Which game

~~The index is built from the track byte and the event number:~~ **From the career's mode and the
event's number in its list** (`src/game/career_results.c`):

```
r4 = ((track + 3) % 5) * 2 - 1 + (events + 1) / 5
```

stored into the context at **`+0x480`** on the way past, and the game is
`r4` **modulo four**. Each case then names a screen to go to:

| case | screen | unlocks bit |
|---|---|---|
| 0 | `0x1F` | 0 |
| 1 | `0x20` | 1 |
| 2 | `0x25` | 2 |
| 3 | `0x24` | 3 |

Case 1 clears two context words of its own first, `+0x6F4` and `+0x75C`.

### What this says about the lock

~~A fresh profile has every bit clear because the player has won nothing.~~ **A new profile has bit
0 set**: `Career_ResetProgress` (`src/game/career_progress.c`) opens `ENGINE TUNING`. The other
three open with the career.
The career's unlock entries, its two progress counters and its discipline
counters are all irrelevant to it — which is why section 7c's planting
moved nothing, and why section 7d had to force the mask directly.

### Limits

Static. No run has been driven to a fifth or tenth career win, so the two
moments, the index arithmetic and the screen ids are read rather than
watched. The remainder and quotient helpers at `0x814E68C` and
`0x814E5B0` are identified by shape and by their use with 5, not by
transcription.

## 8. Limits of this section

- Everything here is static: the ROM, its instructions, and arithmetic on
  them. Nothing in this document was observed in a running game, so "the
  screen prints `YOU HAVE WON`" is a reading of the code that draws it, not a
  capture of it.
- ~~**Whether the shipped game can reach screen 5 was not established.** It is
  entry 5 of the table and its code is intact; who pushes that index, and
  under what condition, was not traced.~~ **It cannot.** Screen 5 is behind a seventh row of the
  main menu, which is shown only when a constant that is always false is true (`MainMenu_Run`,
  `src/game/front_end_states.c`). The augmented build opens it.
- The language identities come from the words in each bank, which is strong
  for Italian and German and weaker in principle for English against French;
  the region code `M4` is consistent with four and names none of them.
- The scan's negative is bounded exactly by the table in section 7. A record
  that interleaves these fields with others, orders them differently from the
  screen, packs two into a byte, or stores them per column rather than per
  row, would not be found by it. `Opponent 1..3` at 0..3 in particular is too
  narrow for a car id, so at least one column is an index into something
  else — which is a hint that the stored record is **not** this one.
- ~~Word 0 of the value array is forced to 1 by the snapshot and tested for 0
  by the applier, while the editor treats it as `Tuning`. No experiment here
  separates "a flag that shares a slot" from "a parameter the snapshot
  overrides".~~ **One switch**: section 6's answer.
- ~~The next measurement: find the writer of the row array at `+0x4F8` for
  this screen — 18 halfword stores, or a loop of them with stride 16 — and it
  will name the record the values come from.~~ **Done, in section 7b, and it
  does not name a record.** The writer is screen 4, the race-options menu, and
  it writes **four or five** rows of constants, not eighteen from a table. So
  the eighteen slots are a parameter block the front end fills piecemeal, and
  the ten locked fields of the editor are locked because this front end never
  offers them — not because an event record supplies them.
- ~~The next measurement is therefore about the *career* rather than the menu:
  `Unlock Flag` allows 0 to 64 and the cartridge has to store 64 unlock bits
  somewhere in its save data. Find the save layout's flag words and what reads
  them, and the events — if the shipped game has them as records at all —
  are at the other end of that read.~~ **There is no such word of 64 bits.** The career's events, the eighty
  records of section 7, open one after the other by the count won in each list (`eventsDone`,
  `src/game/events_list.c`). The sixteen progress gates of the [save spec](NFSU2_SAVE_FORMAT.md), section 8, open the
  tracks of the `RACE NOW` menus.

## 9. Reproducing this

```powershell
$gbaPython -I scripts/decode_front_end.py `
    --rom "baserom.gba"

$gbaPython -I scripts/decode_front_end.py --check `
    --rom "baserom.gba"
```

The check asserts the halfword at each of the 20 cited instructions and the
drawer's `0xFFFF` literal, the five
banks and their spacing, the fallback's position and text, both sort counts,
the 42 screens, the eighteen names and ranges, the three option families, the
options menu's four rows against the lists they point at, the drift between
the menu's Traffic ids and the editor's, and the scan's result including the
alignment of every survivor.

The tracks of sections 8ab and 8ac of the
[model spec](NFSU2_MODEL_FORMAT.md) come out of `extract_track.py`, which
prints the scene agreement and the twin measure with their controls:

```powershell
$gbaPython -I scripts/extract_track.py --rom $gbaRom `
    --output assets/native/track --no-glb --textured-maps none
```

## 10. Settled by the sources (batch 702)

`src/` and `include/` rebuild the cartridge byte for byte. They were read again for what this page had left open. One
statement published above was wrong: a new profile does not have its four mini-games closed (sections 7c and 7e).

| Asked | Answer | Where |
|---|---|---|
| What is word 0 of the values? (6, 8) | one switch: 1, the game's own rules; 0, the tuning screen's traffic and difficulty | `Settings_Snapshot`, `Settings_Apply`, `src/game/front_end_menus.c` |
| Which other words are read? (6) | none outside the screen itself | `src/game/setting_screens.c` |
| The fields of a menu's row? (7b) | `+0x04` the lowest value, `+0x06` the highest, `+0x08` the value shown, `+0x0A` what it sets: 0 difficulty (in no row), 1 opponents, 2 laps, 3 traffic, 4 direction, 5 catch-up | `struct MenuRow`, `include/global.h`; the `KIND_` names, `src/game/track_choice.c` |
| The rows of each mode? (7b) | circuit: direction, laps, traffic, catch-up. Drag: direction, traffic, catch-up. Drift: direction, laps. Lap knock-out: direction, opponents, traffic, catch-up. Time trial and free run: direction, laps, traffic. Over the link: two rows for a circuit, one for a drag | `src/game/track_choice.c` |
| Which mini-games are open in a new profile? (7c, 7e) | Engine Tuning alone | `Career_ResetProgress`, `src/game/career_progress.c`; `MiniGames_TestMask`, `src/game/progress_gates.c` |
| How is a moment's number made? (7e) | `(mode + 3) % 5 * 2 + (event / 5 - 1)`, with the career's mode and the event 5 or 10 of its list; the game is that number modulo 4 | `src/game/career_results.c` |
| What are the ten moments? (7e) | one for each group of parts: the game won gives the group's bonus | `MiniGame_AwardPart`, `src/game/engine_tuning.c` |
| Can the shipped game reach screen 5? (8) | no | `MainMenu_Run`, `src/game/front_end_states.c` |
| Where are the 64 unlock bits? (8) | nowhere. The career's events open by the count won in each list (`src/game/events_list.c`), the tracks of `RACE NOW` by sixteen progress gates | `include/career.h`; `sEventRecords`, `src/data/events.c` |
