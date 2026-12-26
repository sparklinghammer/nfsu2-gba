# NFS Underground 2 (GBA) — car customisation: how it is actually done

Cartridge: `NFSUG2` / `BNFE`, SHA-256
`cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded`.

The question this answers: are rims and decals an **extra layer of geometry**
drawn over the body, or a **texture composited** onto the body texture? The
evidence says texture, and the mechanism is now largely visible.

## 1. There is no overlay geometry layer

Across all 77 objects in the vehicle model bank, only **5 pairs** share more
than half their exact vertex positions, and those are whole-mesh duplicates
(objects 0/6, 1/7/9, 10/14), not thin shells offset over a body. There is no
population of duplicated surfaces such as a decal layer would require.

Refuted: decals as superimposed geometry.

## 2. The rims are 40 × 40 textures, composited at run time

A census of every LZSS stream in the cartridge found **nine 1,600-byte
streams**, at `0x22A17C`, `0x22A9C8`, `0x22ABEC`, `0x22AE10`, `0x22B414`,
`0x22BC1C`, `0x22BDFC`, `0x22C208` and `0x22C428`.

> **Corrected by [model spec §8df](NFSU2_MODEL_FORMAT.md).** There are
> **nineteen** rims, assets 154 to 172: the part table at `0x782B28` names
> all of them, for every car, with the two wheel positions. The census
> found the nine whose last texels stay inside the alphabet; the other
> ten end on texels decoded from the next asset. The same section reads
> the routine that draws a rim into the atlas — the middle 30 × 30 of
> it, turned by the wheel's angle — and replays it against a running
> race.

Each decodes to a clean **40 × 40 8bpp image of an alloy wheel**, ~~nine
distinct designs~~ nine of the nineteen. Their palette indices run `0x10`–`0x18`, i.e. offset by
`0x10` — the same ramp convention the car atlas uses, so a rim texel is a
shade within a ramp exactly like a body texel.

This closes a loop opened earlier: the cartridge car atlas and the atlas
captured from a running game differ **only in ~~rows 164-191~~ rows 166–195**
(for the car captured; 165–194 or 168–197 for others), and that strip
is the wheel arches, which the cartridge leaves empty. The engine composites
the selected rim into the atlas there. Both facts now have direct evidence:
the empty arches in the stored asset, and a catalogue of ~~nine~~ nineteen wheels to put
in them.

So rims are **texture compositing into the car's own atlas**, not geometry and
not a separate draw.

## 2b. The vinyls: 66 ramp-encoded images the directory declares

The game's own menu names them. VISUAL offers **AERODYNAMICS, ACCESSORIES,
~~PRINTS~~ PAINTS, VINYLS**, and the VINYLS page steps through UNMODIFIED, VINYL 1,
VINYL 2, VINYL 3 … with the car wearing each design in the preview.

> **Completed by [model spec §8dg](NFSU2_MODEL_FORMAT.md).** There are
> **72** vinyl images, not 66: six are stored raw (173, 179, 180, 904, 921,
> 929) and the census below, which decodes LZSS streams, never tested
> them. The directory's own class byte (`+0x20`, 14 or 15) names a
> vinyl's ramp. And every one is now named: the part table's pairs 62 to
> 103 are the 42 choices of this menu — VINYL *n* is pair 61 + *n*, one
> to three images at per-car positions — and 34, 35 and 466 are the fixed
> liveries of cars 0 and 7.
>
> **And corrected by [model spec §8dh](NFSU2_MODEL_FORMAT.md):** the two
> "ramps" at `0xE0` and `0xF0` are not shade ramps. They are the two halves
> of a **fixed thirty-colour palette** — entries `0xE1`–`0xEF` and
> `0xF1`–`0xFF` of every scene palette, the garage's at `0x38AB44` and the
> tracks' five banks alike — and no paint moves them. The exports' colours
> are therefore the cartridge's, with no capture needed.

**Where they are.** In the cartridge asset directory at `0x35EA84`, which
declares every asset's offset, width and height. 824 of its 1,008 records
decode to exactly the shape they declare; the vinyls are the records whose
every texel sits in a **single 16-entry palette ramp based at `0xE0` or
`0xF0`** — the same shade-within-a-ramp encoding the car body uses at `0xC0`,
one ramp lower, with **shade 0 as the empty area**. That rule is the
definition, so the list comes from the cartridge rather than from a guess:

| Property | Value |
|---|---|
| Count | **66** |
| Ramp | 40 on `0xE0`, 26 on `0xF0`; **none mixes the two** |
| Shapes | 13 × 41 up to 237 × 42; the wide ones are body-length stripes |
| Empty share | 47% to 86% of each image is shade 0 |
| Directory ids | 34–35, 174–178, 181–201, 466, 892–893, 895–903, 905–920, 922–928, 930–931 |
| Storage | LZSS, decoding to exactly width × height |

The final row of each image is the decoder's overrun, one to eight bytes,
exactly as on the car atlas; it is excluded from the export and counted in the
manifest rather than being allowed to disqualify an asset.

Two of the 66 are not vinyls but share the encoding: ids 34 and 35 are a
developer logo. The rule catches them, and saying so is cheaper than
hand-pruning a list.

**Confirmed in the running game.** Walking to VISUAL > VINYLS and matching
EWRAM against each stored image **relabel-invariantly** — on the equality
pattern of neighbouring texels, which survives the ramp the engine applies —
names the asset the preview is showing:

| VINYLS screen | asset | stored at | shape | ramp | staged at |
|---|---|---|---|---|---|
| UNMODIFIED | none | — | — | — | — |
| one step on | 174 | `0x022D55C` | 208 × 48 | `0xE0` | EWRAM `0x02026AD8` |
| two steps on | 177 | `0x022DDC0` | 170 × 40 | `0xE0` | EWRAM `0x0202755A` |
| four steps on | 183 | `0x022F24C` | 208 × 43 | `0xF0` | EWRAM `0x02026AD8` |

UNMODIFIED stages nothing, which is the control: the match is not finding
whatever happens to be in RAM.

~~**What is not settled.** Which asset id is which numbered vinyl beyond those
three; the screen's own palette is captured but the ramp bases the engine
picks for a vinyl are not resolved, so the exported colours are a stand-in.
The menu also lists PRINTS separately from VINYLS, and nothing here says which
assets those are.~~
**Batch 702:** all three are settled. VINYL *n* is choice 61 + *n* of the car's 104
(`src/data/part_places.c`). A vinyl's class, 14 or 15, picks the ramp `0xE0` or `0xF0`
(`src/game/car_setup.c`), and its colours are fixed (the notes above). The entry read as PRINTS is
PAINTS, §2c.

## 2c. PAINTS: 42 colour ramps, and what `base_lo` really is

The fourth menu entry is **PAINTS**, not PRINTS — the pixel font makes the A
look like an R, and the ROM settles it: the string sits at `0x74B034`.

**What choosing a paint does.** It rewrites **palette entries 209–223** and
nothing else. Entry 208 keeps its value (`0x4DC5`) across every colour, and the
whole ramp at 192–207 — `DEFAULT_BASE_HI`, the car's neutral shading — never
moves. So the car's texels are untouched; only the colours behind fifteen of
them change.

That answers a question this project had carried for a long time. `base_lo` is
**not** a per-car value waiting to be found: it is the constant `0xD0` = 208,
and what varies is the fifteen-shade ramp loaded above it.

**Where the colours live.** A table at **`0x1F2338`**, stride **`0x20`**,
**48 records**. Each record is sixteen BGR555 halfwords whose **last fifteen**
are exactly what lands in palette entries 209–223.

| Property | Value |
|---|---|
| Table | `0x1F2338`–`0x1F2938` |
| Record | 32 bytes: one leading halfword + 15 shades |
| Count | 48 |
| Writes | palette entries 209–223 |
| Untouched | entry 208, and 192–207 |

*Corrected:* this was first recorded as 42 records from `0x1F23F8`. Six more
sit before it. The scan that bounded the table walked backwards and stopped at
the first record whose luminance rises once — records 1, 5 and 6 do, by a
single step — so it quit immediately. The count 48 is what makes the ramps and
the names line up one to one, and the end address `0x1F2938` was right all
along.

**Their names.** The cartridge ships a **keyed string table** (see the
[texture spec](NFSU2_TEXTURE_FORMAT.md) and `scripts/extract_strings.py`): a
pointer array at `0x78714C` whose first 861 entries are keys like
`TEXT_ACCELERATION`, with the value for key *k* at index *k* + 861. The paints
are `TEXT_UGBODY_PAINTS0`…`TEXT_UGBODY_PAINTS48`: suffix 0 is the menu heading
`PAINTS`, and **record *r* carries suffix *r* + 1**.

The pool looked scrambled for a while because the keys are sorted **as text**,
so `PAINTS10` sits before `PAINTS2`. Ordered numerically they line up exactly.

| record | key | name |
|---|---|---|
| 0 | `TEXT_UGBODY_PAINTS1` | Sky Blue |
| 1 | `TEXT_UGBODY_PAINTS2` | Yellow |
| 6 | `TEXT_UGBODY_PAINTS7` | Green Blue |
| 8 | `TEXT_UGBODY_PAINTS9` | Blue |
| 10 | `TEXT_UGBODY_PAINTS11` | Slate Blue |
| 47 | `TEXT_UGBODY_PAINTS48` | Metallic Aquamarine |

**Checked against the running game.** Reading palette RAM on VISUAL > PAINTS,
with the savestate layout proof exact each time, and matching entries 209–223
against the table:

| PAINTS step | caption on screen | record | name from the key |
|---|---|---|---|
| 0 | Green Blue | 6 | Green Blue |
| 2 | Blue | 8 | Blue |
| 4 | Slate Blue | 10 | Slate Blue |

The screen opens on the car's installed paint, record 6, not on record 0.

**Open.** The leading halfword of each record is a mid-tone of the same hue and
is **not** written into the palette on this screen; ~~what reads it is undecoded~~.
A race loads a paint record whole, sixteen halfwords to a palette row, so it
is entry 0 of the row: overwritten by the glass in the player's row, and
~~under no texel of any opponent's page in the other two (model spec §8do).
What it was meant to colour is still open.~~
**Batch 702:** under no texel of an opponent's page in the other two (model spec §8do), but under
many of the **traffic's**: the bus, the saloon and the hatchback have texels on `0xA0`, the pickup
and the delivery van on `0xB0` (`src/game/race_open.c`, `render_span8.c`; `src/data/drift_traffic.c`).
**Batch 703: seen** in a race with that colour changed (`scripts/probe_traffic_paint.py`): it fills
the window panes of the saloon, the hatchback, the pickup and the delivery van, and on the bus the
upper part of an end wall and the edge of the roof. The figures are in model spec §8do.

## 2d. Body kits: nineteen spoiler meshes, and five kinds that are texture

The AERODYNAMICS menu sells six kinds of part. The cartridge's string table
counts them: `TEXT_UGSPOILER` has **19** entries, `TEXT_UGFRONT_BUMPER` and
`TEXT_UGREAR_BUMPER` 12 each, `TEXT_UGROOF_SCOOP` 9, `TEXT_UGHOOD_SCOOP` and
`TEXT_UGSIDE_SKIRT` 6 each.

**Objects 43–61 are the nineteen spoilers.** Collapsing one object at a time
on VISUAL > AERODYNAMICS > SPOILER, which previews the part on the car:

| spoiler shown | object drawn | the other eighteen |
|---|---|---|
| SPOILER 1 | **43** | none drawn |
| SPOILER 2 | **44** | — |
| SPOILER 4 | **46** | — |

So **spoiler *n* is object 42 + *n***, the same one-based numbering the paints
and the car names use, and the nineteen objects match the nineteen names
exactly. Their shapes agree: every one of 43–61 is 54–86 wide, 6–20 tall and
8–30 deep — a spoiler and nothing else.

The rule is the car set-up's own instruction — second object = the
profile's spoiler byte + 42 — and nothing checks the byte against the
menu's 19. The save keeps five bits of it, so a save edited by hand can
hold 20 to 31, and the garage then asks for objects 62 to 73, which are
not spoilers: planted and seen for 21, 24 and 31 (model spec §8dl,
EXP-0020).

**What a spoiler wears and where it stands** (model spec §8dr,
`scripts/export_spoilers.py`, EXP-0024). It is drawn from **its car's
atlas** — the walker sets one page a record — and its UV faces lie in
texels 120–146 × 96–122, a patch every atlas keeps for it in the car's
paint shades. It is drawn through the transform after the car's, which
the car's routine fills with its own moved to (0, y, z): two halfwords
at the end of the car's record, `rom:0x7848A0 + 0x4C × car + 0x30`.
Whichever spoiler is chosen stands at that anchor.

Everything this menu sells is one of eleven fields in the first six
bytes of a save's car — bumpers, skirt, spoiler, rim, vinyl, paint,
tint, scoops, neon colour (save spec §5at). A save planted with a look
and raced draws exactly what this document's rules compose, in the
garage and in the race: atlas, spoiler, paint, neons and glass, 39
readings of 39 on three cars (model spec §8dm, EXP-0021). A livery
car skips the six pasted parts and takes the other five fields.

**The other five kinds are not meshes.** They are composited into the car's
staged atlas at run time, exactly as the rims are. Diffing the staged atlas in
EWRAM between a part's settings 0 and 1:

| part kind | texels changed | atlas rows | atlas columns |
|---|---|---|---|
| FRONT BUMPER | 1,896 | 96–199 | 15–248 |
| REAR BUMPER | 1,634 | 116–199 | 2–250 |
| SIDE SKIRT | 1,853 | 162–199 | 71–194 |
| HOOD SCOOP | 1,233 | 30–59 | 17–72 |
| ROOF SCOOP | 519 | 30–59 | 120–142 |
| **SPOILER** | **0** | — | — |

The rule the engine follows is legible: **a part that changes the car's
silhouette needs geometry; a part that only repaints the body is painted into
the atlas.** The spoiler is the only one that sticks out, and it is the only
one with a mesh. None of 43–61 is drawn on the FRONT BUMPER screen, and the
spoiler leaves the atlas byte-identical — the two mechanisms do not overlap.

This also maps five more atlas regions, alongside the rim rows 166–195 already
recorded in the texture spec.

**Where those regions come from** is [model spec §8dg](NFSU2_MODEL_FORMAT.md):
the part table at `0x782B28` holds, for every car, 12 front bumpers, 12 rear
bumpers, 6 side skirts, 6 hood scoops and 6 roof scoops as placements of
images in the atlas, and the car set-up draws the chosen one of each before
the ramps. Walked in the garage, 15 such choices are reproduced to the byte.
A sixth kind lives in the atlas too: the NEONS of ACCESSORIES, three strips
drawn after the ramps.

## 3. There are 18 cars, each with its own atlas

The same census found exactly **18 streams of 51,200 bytes**, all 4-aligned,
all with distinct payloads whose values are 0..31. Six were decoded and
rendered: each is a different car — plan view, front and rear faces, side
profile — and **every one has empty wheel arches**.

| Group | Offsets |
|---|---|
| 1 | `0x1F51AC`, `0x1F8620`, `0x1FB3B4`, `0x1FE204`, `0x2013BC`, `0x2044D4`, `0x206D18`, `0x2096F0`, `0x20C42C`, `0x20F11C` |
| 2 | `0x233C24`, `0x236538`, `0x239080`, `0x23B9A8` |
| 3 | `0x3301D8`, `0x332940`, `0x335418`, `0x337B60` |

`scripts/build_car_texture.py --all-cars --rims` exports all of them.

**Resolved (EXP-0003).** No *pointer* table exists, and none can: the
addresses are built at run time from an asset id. The cartridge's asset
directory at `0x35EA84` turns an id into `(offset, width, height)`, and the car
table at `0x784888` gives each car its asset id together with the 1-based
number of its mesh. Car *k* takes the *k*-th stream in the order listed above,
with meshes `(2k, 2k+1)` for *k* ≤ 13 and `(68+2(k-14), …)` for the last four.
Three runtime observations confirm it; see
[the model spec](NFSU2_MODEL_FORMAT.md) §5d.

The layout guess — consecutive slots — happened to be right, but it was not
evidence, and the small 16 × 16 asset that sits between every pair of atlases
is why each group looked like it had ~105 bytes of filler between entries.

## 4. Paint colour is one argument

The routine at ROM `0x147E54` applies two palette-ramp bases to the decoded
atlas in place: `v <= 0x0F` takes `base_lo`, `0x10..0x1F` takes
`base_hi - 0x10`. In the captured race `base_lo = 0xD0` (red) and
`base_hi = 0xC0` (grey/chrome). **`base_lo` is the body colour**, so
repainting a car is a change of that single argument. ~~Where the per-car value
comes from is not resolved.~~
**Batch 702:** there is no value by car. The base is `0xD0` for the first player, sixteen more for
each of the next two (`PAINT_FIRST`, `src/game/car_setup.c`), and the paint is the row of colours
loaded there (§2c).

## 5. Variant records: the same mesh with a different mapping

**Corrected twice.** This section once rested on a per-face `u16` at
`0x37A93C`, and the correction then called that region the engine's shading
table. Neither is right: it is the **garage backdrop panorama**, an image that
is not part of the mesh bank at all ([model spec](NFSU2_MODEL_FORMAT.md) §6b).
Every comparison of "the per-face `u16`" below was comparing slices of a
photograph of a wall, and the conclusion drawn from it — that the array is the
per-face appearance attribute distinguishing one variant of a car from another
— stays **withdrawn**.

What survives is the part that was measured on the mesh arrays themselves:

| Pair | vertices | faces | UV indices | UV data |
|---|---|---|---|---|
| 0 vs 6 | identical | identical | identical | identical |
| 1 vs 7 | identical | identical | identical | identical |
| 10 vs 14 | identical | 14 bytes differ | **248 bytes differ** | **different count (81 vs 98)** |

So objects 10 and 14 are the same body with a **different texture mapping** —
the shape of a livery or decal variant, and that reading stands. Objects 0/6
and 1/7 are byte-identical in every mesh array there is; nothing now
distinguishes them, and why the bank stores each twice is unresolved. The car
table does answer *who* owns them: objects 0 and 1 are car 0's pair and objects
6 and 7 are car 3's, and the two cars carry **different atlases** (`0x1F51AC`
and `0x1FE204`). So the bank stores one body shell twice and sells it as two
cars with different paintwork — the duplication is in the mesh, and the
difference is entirely in the texture.

## 6. What is still open

0. ~~**Car names.**~~ **Resolved** in the model spec, section 6: car *k* carries
   `TEXT_CARNAME<k+1>` in the keyed string table, 18 entries and 13 distinct
   names. As it stood: the car table carries no string id. The pool at `0x74C6B0`
   holds 13 distinct car names for 18 records, so several cars share a name;
   only two are named here, read off the garage screen ("Nissan 240SX" is car
   6, "Volkswagen Golf GTI" is car 14).
1. ~~**Decals/vinyls themselves.**~~ **Resolved**: 66 of them, found through
   the asset directory and confirmed on the game's own VINYLS screen — see
   section 2b. ~~What remains is which id is which numbered design beyond the
   three observed, and what the PRINTS entry of the same menu draws on.~~
   VINYL *n* is pair 61 + *n* of the part table (model spec §8dg); the
   entry read as PRINTS is PAINTS, section 2c.
2. ~~**The `0x37A93C` encoding.**~~ Settled, and it was never a customisation
   field, nor a shading table: it is the garage backdrop panorama. ~~What this
   bank has **no** decoded field for is per-face material or colour — if one
   exists, it has not been found.~~
   **Batch 702:** there is none. The renderer sets one picture for a whole model, before its
   polygons (`src/game/render_model.c`), and `struct Model` (`include/world.h`) has no field for a
   face's look.
3. ~~**Stream-to-car indexing**~~ — resolved, see section 3. ~~Where `base_lo`
   comes from per car~~ — resolved too: it does not come from anywhere per car.
   `base_lo` is the fixed `0xD0`, and the paint is the ramp loaded above it,
   chosen from the ~~42~~ 48-record table in section 2c.
4. ~~**Rim placement**: which atlas pixels a rim is composited into, and how the
   choice is stored.~~ **Resolved** in [model spec §8df](NFSU2_MODEL_FORMAT.md):
   the choice is byte 5 of the profile, the pair at
   `0x782BB8 + 416 × car + 4 × choice` names the rim and its two wheel
   positions, and the routine at `0x08104054` draws the 30 × 30 square
   five texels inside each, turned. The strip the engine overwrites is rows
   **166–195** of the 256 × 200 atlas for the car captured.
5. ~~**The rest of the part table.**~~ **Resolved** in model spec §8dg, every
   range named in the garage. As it stood: its other pair ranges — 12 + 12 choices
   of two placements, three ranges of 6, and 42 choices naming 69 images
   of which 63 are among the vinyls of section 2b — are read for their
   shape only (model spec §8df). Which range is which part kind, and what
   the six images outside the 66 are, is open.
6. ~~**The colours of a vinyl and of the neons.** The images and their places
   are known; the palette ramps the garage loads for them at `0xE0`, `0xF0`
   and `0x9B` were not captured, so every export uses a race's palette.~~
   **Resolved** in model spec §8dh: a vinyl's thirty colours are in every
   scene palette; the neons have six colours of five shades at `0x1F2938`,
   right after the paints, chosen by profile byte 11.
7. ~~**The tints.** ACCESSORIES > TINTS writes one colour to palette entries
   `0xC0` and `0xD0` per choice, named like a paint. The colours are not
   stored as such and are not the paints' leading halfwords; what computes
   them, and which profile byte holds the choice, is not read (model spec
   §8dh).~~ **Resolved** in model spec §8dj: tint *t* is halfword 12 of paint
   record *t* — 48 tints, tint 0 the untinted glass — scaled by a factor that
   follows the car's or the view's angle, one for each of the two entries;
   the choice is profile byte 8. All 48 are reproduced in the garage.
8. **The paints' leading halfword** (section 2c) ~~is still unread~~: it is not
   the tint. The race loads it as entry 0 of a palette row (model spec §8do);
   ~~nothing found draws through that entry.~~
   **Batch 703:** the traffic does: its window panes, and on the bus an end
   wall and the edge of the roof (model spec §8do).
9. **Opponents take none of this.** An opponent is its own 128 × 100 page,
   worn as stored, with its decals painted in; its body colour is a paint
   drawn at random from a list of seventeen, or the player's own, and its
   glass is the player's (model spec §8do).

## 7. Settled by the sources (batch 702)

The code of the game is now read whole in `src/`. This table gathers the questions of this document that it
answers; the old sentence is struck in its own section. What is still open is in one list only:
[STATUS](../STATUS.md#open-questions).

| Asked in | Question | Answer | Where |
|---|---|---|---|
| §2b | which picture is which vinyl | VINYL *n* is choice 61 + *n* of the car's 104 | `struct PartChoice`, `include/car_data.h`; `src/data/part_places.c` |
| §2b | which ramp a vinyl takes | its picture's class: 14 for `0xE0`, 15 for `0xF0` | `src/game/car_setup.c` |
| §2c, §6 | what a paint's first halfword colours | the window panes of the traffic, and the bus's end wall and roof edge, through entries `0xA0` and `0xB0`; seen in a race | `src/game/race_open.c`, `render_span8.c`; `scripts/probe_traffic_paint.py` |
| §2c | what the player's own row shows of it | nothing: the glass is written over entry `0xD0` | `TINT_ENTRY_B`, `src/game/car_tint.c` |
| §4, §6 | where a car's `base_lo` comes from | from the player's number, not from the car | `PAINT_FIRST`, `include/car_data.h`; `src/game/car_setup.c` |
| §6 | whether a face has a look of its own | no, one picture for a model | `src/game/render_model.c`; `struct Model`, `include/world.h` |
