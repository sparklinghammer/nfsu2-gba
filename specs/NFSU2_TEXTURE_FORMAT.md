# NFS Underground 2 (GBA) — texture storage

**Cartridge this document applies to.** Internal title `NFSUG2`, game code
`BNFE`, maker code `69`, software version `0`, header checksum valid, 8 MiB.
SHA-256 `cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded`.
No statement here is transferred to another Need for Speed cartridge without a
fresh check on that cartridge.

Producer of every measurement below: `scripts/probe_runtime.py` (EXP-0001) and
`scripts/extract_textures.py`. Offsets are ROM file offsets; add `0x08000000`
for the cartridge address the engine uses.

## 1. The renderer this format feeds

Observed in mGBA across eight scripted checkpoints (EXP-0001):

- `DISPCNT` is `0x1F44` / `0x1F54` at every checkpoint. The low three bits are
  **BG mode 4**: a 240×160, 8 bits-per-pixel, palette-indexed framebuffer.
- Bit 4 (`display_frame`) alternates between 0 and 1 across checkpoints, so the
  engine **page-flips** between the two mode 4 frame buffers.
- Captured frames show perspective-correct textured polygons for the player
  car, traffic, buildings, road and street furniture.

Taken together these establish a **software polygon rasteriser writing 8-bit
palette indices into a double-buffered mode 4 framebuffer**. This is a
rendering-architecture claim backed by register state and frames; it is not a
reconstruction of the rasteriser's inner loop, its clipper or its sampler.

## 2. Texture storage

Textures are stored **raw**: a linear run of 8-bit palette indices, row-major,
top row first, with **no container header, no size field and no compression**.

| Property | Value | How it was established |
|---|---|---|
| Encoding | 8 bits per pixel, palette index | Rendered output is coherent only under this reading |
| Row order | top to bottom, left to right | Rendered output orientation |
| Page width | **128 pixels** | Rendered non-repeating wall art at widths 64, 128 and 256; only 128 is coherent |
| Carving height | 128 pixels (16,384 bytes) used by the extractor | Grid choice, **not** read from a table — see limits |
| Alignment | pages sit on 16,384-byte boundaries within each bank | Contact sheets at that stride show whole, separate images |

### 2.1 Compression was tested and ruled out

Every ROM offset whose first byte is a BIOS compression marker `0x10` was
decoded with a bounded LZ77 implementation (56,244 candidate offsets; 804
decoded without running out of bounds) and each output was tested against the
EWRAM, IWRAM and VRAM captured during gameplay. **One** match survived, 160
bytes long at ROM `0x14158C`, with an expansion ratio of 0.95 — that is noise,
not a compressed resource.

Independently, a verbatim-run comparison between the gameplay EWRAM dump and
the whole ROM found only **1.1 KiB** of byte-identical content, all of it
palette data. So the bulk resources are neither BIOS-compressed nor copied into
work RAM: the rasteriser samples them **in place from cartridge ROM**.

Negative result, bounded: this rules out the BIOS codecs for these banks. It
does not prove that no resource anywhere in this ROM is compressed by some
other codec.

### 2.2 Observed banks

| Bank | Range (end exclusive) | Size | Content | Confirmed by marking? |
|---|---|---|---|---|
| `vehicles` | `0x2B0000`–`0x300000` | 320 KiB | Vehicle sheets (bus, saloons, front/rear/side faces) | **No — see the correction below** |
| `world` | `0x440000`–`0x640000` | 2,048 KiB | City facades, windows, shutters, graffiti and wall art, shopfronts, signage including legible `UNDERGROUND` and `CITY HALL` boards | **Yes** — marking it flattens the buildings and cliff |
| road/ground | `0x3A0000`–`0x440000` | 640 KiB | Road surface and ground | **Yes** — marking it flattens the road |
| scenery billboards | `0x340000`–`0x35E000` | 120 KiB | Trees, bushes, pylons, fences, on a magenta `0x7C1F` colour key | No — no visible change in the tested frame |

These bounds come from the 64 KiB entropy map plus rendered verification at
several offsets inside each range. They are **observed extents, not directory
entries**; the true first and last texture may not land exactly on them.

### 2.3 Correction: the `vehicles` bank is not the player car's texture

This document originally called `0x2B0000`–`0x300000` the vehicle texture bank
because it renders as recognisable vehicle art. EXP-0002
refutes that reading for the player car: filling the whole bank with a constant
index leaves the car on screen **completely unchanged**, while the same
technique visibly flattens the world and road banks.

The player car's texture is **staged into work RAM** at EWRAM `0x0201E000`,
128 × 128 inside a buffer of 256 bytes per row, ~~and its cartridge source has
not been found — it is neither a verbatim copy nor a per-index recolour of any
ROM block.~~
**Batch 702:** its source is the car's LZSS-packed atlas (§3b.1; `src/game/car_setup.c`).
Details in the [model spec](NFSU2_MODEL_FORMAT.md), section 5b.

~~What `0x2B0000` actually feeds is unresolved. Its art is buses and plain
saloons rather than tuner cars, so traffic or menu use is the obvious
candidate, and "no visible change" is bounded to the one frame tested — those
vehicles were not on screen in it.~~
**Batch 702:** the range holds pictures of the asset directory: the traffic's pages (744 to 751,
from `0x2A9258`) and the eighteen opponents' (752 to 769, `0x2C9258` to `0x301658`), named in
`src/data/world_pictures.s`.

## 3. Palettes

### 3.1 The scene palette is assembled at run time, out of indexed banks

The 512-byte background palette captured during gameplay does **not** exist
anywhere in the ROM as a contiguous block. Searching it back into the ROM in
16-colour (32-byte) units shows it is composed from several separate ROM
blocks:

| Palette entries | Source in ROM | Occurrences of that block in ROM |
|---|---|---|
| 0–15 | ~~not found in ROM~~ bank 3, but for entry 0 (batch 715) | — (built or modified at run time) |
| 16–63 | `0x65A1A4` onward, contiguous | 1 |
| 64–159 | `0x659C04` onward, contiguous | 5 |
| 160–175 | `0x1F2438` | 5 |
| 176–191 | `0x1F2358` | 5 |
| 192–223 | not found in ROM | — |
| 224–239 | `0x659D44` | 5 |
| 240–255 | `0x38AD24` | 6 |

Palette blocks are standard GBA **BGR555**, little-endian, and several begin
with `0x7C1F` (magenta), the usual colour-key value.

**Where those blocks live, and why the addresses look scattered.** Four of the
six are ranges of the **scene palette table**, which the scene resource record
carries at `+0x00`: `0x659B84` for scenes 0-3 (1,280 colours, five banks of
256) and `0x38AB44` for scene 4 (one bank). Every one of the 1,280 halfwords
has bit 15 clear and every bank begins with `0x7C1F`. Converting the addresses
above into (bank, entry) inside those tables, the ranges land at **their own
index**:

| live entries | ROM address | inside the scene palette table |
|---|---|---|
| 16-63 | `0x65A1A4` | scenes 0-3, bank 3, entry **16** |
| 64-159 | `0x659C04` | scenes 0-3, bank 0, entry **64** |
| 224-239 | `0x659D44` | scenes 0-3, bank 0, entry **224** |
| 240-255 | `0x38AD24` | scene 4, bank 0, entry **240** |
| 160-175 | `0x1F2438` | not in these tables (the car/menu block) |
| 176-191 | `0x1F2358` | the same |

~~So the engine is not gathering colours from unrelated places: it copies
index-aligned slices out of the per-scene banks, which is why the addresses
differ by exactly the entry offset.~~ **Batch 715:** it copies one bank whole, that of the race's city, number + 1
(`paletteBank` in `src/data/tracks.c`): bank 3 here, for the third city. The search above named the first place that
holds the same colours, since the five banks are alike there. A race then writes over entries 0, 160 to 192 and 208
to 223, and 155 to 159 when the player's car has neons (§7). The byte comparison was re-run for this
document: all six ranges match their source byte for byte.

**Confirmed against the running game.** Filling `0x659B84`-`0x65A584` with the
byte `0xE0` -- so every entry becomes `0xE0E0` -- turns the whole world one
blue: road, kerbs, buildings and sky. The car keeps its own colours, which is
the split the ramp sections below describe.
See `experiments/EXP-0003/screenshots/patch_race60_floortex_palette.png`.

### 3.2 The palette carries shading ramps

The captured gameplay palette is not a flat set of colours. It contains
contiguous 16-entry ramps, each a single hue descending in brightness —
entries 160–175 (blue), 176–191 (yellow-green), 208–223 (red), 192–199 (grey),
plus a long continuous grey/brown gradient across entries 32–127.

### 3.3 Vehicle textures are ramp-indexed; world textures are not

Index histograms over whole 16,384-byte pages:

| Page | Distinct indices | Index range |
|---|---|---|
| `vehicles` `0x2B0000` | 19 | 160–205 |
| `vehicles` `0x2B4000` | 19 | 160–206 |
| `world` `0x440000` | 88 | 7–255 |
| `world` `0x508000` (graffiti) | 151 | 1–255 |

Vehicle pages use **only** indices inside the ramp bands (160–175 body ramp,
192–207 grey/chrome ramp). World pages use the whole palette.

The supported reading is that a vehicle texel stores a *shade position within a
ramp*, and the car's actual colour comes from whatever BGR555 values occupy
that ramp band at the time. Rendering the same vehicle page under three
different captured palettes produced the same image in three different hues,
which is consistent with that reading.

~~Not established: where the engine writes a chosen body colour into the ramp,
how many body colours exist, or whether paint/vinyl customisation uses the
same mechanism. The next discriminating experiment is to capture palette RAM
before and after a body-colour change in the garage and diff entries 160–175.~~
**Batch 702:** a race copies whole paints, sixteen colours of the 48 in `sCarPaints`: the player's
to entry 208, two for the opponents to 160 and 176 (`src/game/race_open.c`; customisation spec §2c).
A vinyl keeps thirty fixed colours (model spec §8dh).

## 3b. The resource directory — resolved

There **is** a per-asset `(offset, width, height)` table, and it is the thing
section 4's item 1 asked for. It sits at ROM `0x35EA84`, runs for **1,008
records of 36 bytes** and ends at `0x367844`, a few bytes short of the vehicle
model bank's object table. Record *i* describes asset id *i + 1*; the id is
stored in the record itself, at `+0x14`, which is how the indexing was checked
rather than assumed.

| Field | Offset | Type | Meaning |
|---|---|---|---|
| `id` | `+0x14` | `u16` | the record's own asset id, equal to its index + 1 |
| `offset` | `+0x1C` | `u32` | byte offset of the asset, **relative to ROM `0x1F51A4`** |
| `width` | `+0x20` | `u16` | pixels |
| `height` | `+0x22` | `u16` | pixels |

The base `0x1F51A4` was not guessed. Four consecutive records resolve to four
consecutive car-atlas streams only under that one base, and their stored
offsets differ by exactly the measured spacing of those streams (`0x2768`,
`0x2AD8`, `0x2748`). Every one of the 18 car atlases is entered in this table,
all declared **256 × 200**, and resolving the 18 asset ids a car record names
reproduces the stream census exactly, in order. That is asserted in
`tests/test_car_texture.py`.

### 3b.1 Correction: the car atlas is 256 × 200, not 256 × 192

The atlas is the **whole** decoded payload. 256 × 200 is 51,200, which is the
payload length exactly, and it is what the record above declares.

The earlier reading skipped `0x210` bytes and took 256 × 192. That came from
comparing the staged copy at EWRAM `0x0201B000` while the native decoder
actually writes from `0x0201ADF0`; the difference, 528 bytes, is two rows plus
sixteen texels. The byte-level agreement with the capture was real — it is the
same memory — but the **framing** was wrong, and every exported atlas came out
shifted two rows down and sixteen texels across, with the side view's nose
wrapped onto the opposite edge.

The correction is measurable on the models, not only on the picture. Scoring
the race car's UV islands against its own atlas, the corrected framing puts
**96.9%** of the painted texels inside the islands and leaves 33.6% outside;
the old crop scored 86.8% and 51.3%. Across all 18 cars, the rank of the
correct atlas among 18 candidates improves from a mean of 5.78 to **3.17**
(chance is 9.5).

Two consequences for anything built on this document:

- UV maps as `u * 256 / 32768`, `v * **200** / 32768`.
- The wheel-arch strip, measured as the rows that differ from the capture, is
  rows **166–195**, not 164–191.

A handful of bytes in the final row (199) exceed the 0..31 ramp alphabet in
seven of the 18 atlases. That is the last LZSS token overrunning the image, not
a second encoding; the tests assert the alphabet over rows 0–198.

### 3b.2 The directory read whole: the storage rule closes

Section 3b reads the table at `0x35EA84` for 1,008 records. The model spec
later rebased it sixteen bytes earlier — **1,009 records at `0x35EA74`**,
each numbering itself at `+0x00` — and in that framing the fields are:

| Field | Offset | Type | Meaning |
|---|---|---|---|
| index | `+0x00` | `u16` | the record's own index, 1,009 of 1,009 |
| storage | `+0x02` | `u8` | `0x40` LZSS; `0x00` or `0x10` raw |
| offset | `+0x08` | `u32` | relative to ROM `0x1F51A4` |
| width, height | `+0x0C`, `+0x0E` | `u16` | pixels |
| log2 width, height | `+0x1E`, `+0x1F` | `u8` | set on power-of-two pages |
| class | `+0x20` | ~~`u8`~~ `u16` | ~~a small number, undecoded~~ the picture's palette; for a car's picture its class, 14 and 15 being the vinyls' two ramps (batch 702: `struct PictureEntry`, `include/world.h`) |

Read for every record rather than for the ones a question needed, the
storage rule **closes over the whole table**:

| Storage | Records | Check | Holds on |
|---|---|---|---|
| LZSS, flag `0x40` | 824 | the stream decodes to exactly `width × height` bytes | **824 of 824** |
| raw, flag `0x00` | 175 | `width × height` bytes to the next record's offset | 167 exactly, 7 with one to three bytes of padding to a four-byte boundary, 1 last record with no successor |
| raw, flag `0x10` | 10 | the same | **10 of 10** |

So every record is one 8bpp image of the size it declares, and nothing in
the directory is left undecoded. `scripts/extract_assets.py` exports all
1,009, each PNG holding the stored **indices** as grey: lossless about the
data, and no claim about colour, which is assembled at run time.

What the table holds, by size and referrer:

- **18** LZSS atlases of 256 × 200 — the cars, named by the car table.
- **18** raw pages of 128 × 100, assets 752–769 — by inspection,
  half-resolution car atlases with vinyls already painted in; ~~what draws
  through them is not established~~ they are the **opponents'** pages,
  named by the opponent table (model spec §8do).
- **8** raw pages of 128 × 128, assets 744–751 — the **traffic** atlases
  (model spec §8cr).
- **10** raw images with flag `0x10`, assets 998–1007 — the world's
  **sprites**, named by race placements.
- Assets 932 and 936–939 — the prop sheet and four landmark pages.
- ~~127 records of 2 × 2 and the rest: menu art, previews, rims and vinyls,
  of which the customisation spec covers the last two.~~ Counted in the
  ledger of model spec §8dq: 127 records of 2 × 2, and the rest is the
  **part table's** — 3 liveries, 624 bumpers, 78 skirts, 12 scoops, 19
  rims, 69 vinyls and 3 neon strips — with 14 far pictures of the cars
  and the question mark's page, 1008. There is no menu art and no
  preview in this directory.

**Limit.** "What it is for" is established only where a table names the
asset: ~~the car table for 18, the race placements for 16~~ which is now
987 of the 1,009, the other 22 being 2 × 2 records (model spec §8dq,
`scripts/build_asset_ledger.py`). ~~The class byte at
`+0x20` and the six bytes at `+0x02`…`+0x07` beyond the flag are not decoded.~~
**Batch 702:** the class is in the table above, read by `src/game/car_setup.c`. The bytes `+0x04` to
`+0x07` have no name in this directory.

## 3c. The cartridge's keyed string table

Not a texture, but it is what turns anonymous tables into labelled ones, so it
belongs with the format notes.

A pointer array at **`0x78714C`** holds **4,305** entries. The first **861**
are **keys** — `TEXT_500MILES`, `TEXT_ACCELERATION`, `TEXT_UGBODY_PAINTS7` —
in alphabetical order, and the rest are the strings they name, with the value
for key *k* at index *k* + 861.

That offset is **measured, not assumed**: many keys are their own value in
upper case with underscores for spaces (`TEXT_TOP_SPEED` → `TOP SPEED`), and
`extract_strings.py` requires every such key to agree on one offset before it
will report anything.

Two cautions, both paid for:

- **The keys sort as text.** `TEXT_UGBODY_PAINTS10` comes before
  `TEXT_UGBODY_PAINTS2`, so reading them in table order scrambles any numbered
  family. Sort the suffix numerically.
- **A pool of strings near a table is not a mapping to it.** The paint names
  sit a few kilobytes from the paint ramps and in a different order; what ties
  them together is the key, not the address.

`extract_strings.py --grep` filters by key, and 38 keys match `CARNAME`, which
is the obvious next place to look for the per-car names this project still
lists as open.


## 3d. The world texture directory, and what a floor samples

The scene resource record carries a second table at `+0x1C`: `0x65A584` for
scenes 0-3, **194 records of 36 bytes**, and `0x38AD44` for scene 4, **five**
records of the same shape. This is the directory for the world's texture
pages; the one at section 3b is the directory for the car and menu assets.

| offset | type | meaning | how it was established |
|---|---|---|---|
| `+0x00` | u16 | the record's own index | 194 of 194, in order |
| `+0x02` | u16 | a kind: 0, 1, 2 or 18 | the kinds behave differently below |
| `+0x04` | u32 | a second offset, `+0x08` minus the **height** | 152 of the 152 kind-2 records that fill it |
| `+0x08` | u32 | the page's **byte offset** in the texture blob | patching it moves what a floor samples |
| `+0x0C` | u16 | the page's ~~**height**~~ **width** in pixels (batch 702) | with `+0x0E`, it is the byte size; `struct PictureEntry`, `include/world.h` |
| `+0x0E` | u16 | the page's ~~**width**~~ **height** in pixels (batch 702) | ~~the street reads coherently at this stride~~ see below: it reads as a street at both |
| `+0x1E` | u8 | log2 of `+0x0C` | **384 of 384** power-of-two sides agree |
| `+0x1F` | u8 | log2 of `+0x0E` | the same |
| `+0x20` | u8 | a small code, 0-14 and 255 | not named |

Three laws make the reading checkable rather than plausible:

1. **Self-numbering.** `+0x00` is the record's position, on all 194.
2. **The log2 bytes.** For every side that is a power of two, the byte at
   `+0x1E`/`+0x1F` is its logarithm: 384 sides of 384. A side that is not a
   power of two -- the four 64x240 pages -- carries 0 there instead.
3. **Cumulative offsets inside a kind-0 run.** `off[k] + width*height ==
   off[k+1]` on all 24 consecutive kind-0 pairs. ~~Kind 2 does not obey it, so
   those pages are packed another way and are not claimed here.~~
   **Batch 702:** a wall's page is columns behind a table of lines, §3f.

~~**The blob base is `0x390AF0`**, and it was measured in the running game,
not guessed. The street page's offset is `0xF510`, which puts it at
`0x3A0000`; the roundabout at `0x3B0000`; the 2x2 page after it at
`0x3F0000`. Three round addresses out of a base that is not round is the
corroboration, but the measurement is the sweep in EXP-0003 part eight-h:
with `0x3A0000`-`0x640000` filled with one palette index, the byte at `+0x0A`
of the street's record (the high half of its offset) was walked until the
street stopped showing that colour, which pins the page's address to one
64 KB step.~~

**Refuted. There is one base and it is `0x38BDF8`**; model spec section 8bo
has the measurement. The sweep above is sound and its resolution is the
problem: it pins the address to **one 64 KB step**, and the two candidate
bases differ by `0x4CF8`, well inside a step, so it never chose between them.
What chose was the roundness of `0x3A0000`, which is a property of the
candidate and not of the data. Five things agree on the other base: page 50
planted on every sector's floor takes a fill at `0x38BDF8` (15,650 pixels of
road) and not at `0x390AF0` (nothing); the same page planted as a ceiling
gives 12 of 12 pixels against 0 of 12; the street renders as a centred
carriageway instead of a spliced one; **the roundabout — the very picture
offered below as confirmation — is one continuous annulus instead of two
half-arcs meeting at a seam**; and the renderer uses a single base, the wall
drawer's `ldr r3, [r4]`, with no second one anywhere. The cartridge declares
it at the scene record's `+0x08`, which this document already names, calling
it the wall pages' base: it is every page's base. Scene 4 declares its own,
`rom:0x37A93C`, which is why its offsets appear to start again from zero.

**8 bits per pixel, row-major, index `0x9A` for the parts of a page that carry
no art.** Rendered that way the street page is a kerbed carriageway with a
yellow-and-white dashed kerb line and a white centre line, and the page the
roundabout sectors name is a circular carriageway. ~~Those two pictures are the
confirmation that the base and the width are right.~~
**Batch 702:** they are not. The base is corrected above, and the street is **128 texels wide and
512 rows high**: the renderer steps `1 << +0x1E` texels to a row (`src/game/render_floor.c`). Read
512 to a row, each row is four rows side by side, and it still looks like a road. The square pages
do not tell; pages 10 and 13, and the garage's 3 and 4, do.

**What a sector's floor samples.** The sector record's `+0x08` is an index
into this directory, on **every sector of all five scenes** -- 578, 396, 357,
241 and 3 of them -- and scene 4, whose directory holds five records, never
names more than 3. Section 8c of the
[model format](NFSU2_MODEL_FORMAT.md) has the rest of that evidence,
including the runtime patch that garbles the street and nothing else.

**Limits.** ~~The row stride is confirmed for the 512-wide pages and not for the
64x64 ones, which do not read coherently at 64 bytes per row, so the small
pages are exported as the directory describes them and flagged. Records from
190 upward address bytes past the blob, inside the scene tables at `0x659B84`,
so those are not art even though sectors name them. The blob base was swept
for one page of one scene.~~
**Batch 702:** a row is `+0x0C` texels on every floor page; the small ones looked wrong because of
the base. Records 190 to 193 are pictures: they end at `0x659B84`, where the palettes start
(`src/data/city_pictures.s`).

## 3e. What a texture coordinate counts, and where it lands

The boundary record carries a floor coordinate per corner -- `+0x20` and
`+0x24`, affine in world (x, z). Section 3d names the page. What was left was
the arithmetic between them, and it is this:

```
texel column = u * width  / 16383   (mod width)
texel row    = v * height / 16383   (mod height)
```

~~**16383 is one pass over the page, whatever the page's pixel size.**~~
**Batch 702:** for the renderer **16,384** is one pass, whatever the page's size: `(flatU <<
widthShift) >> 7`, then `>> 15` (`src/game/render_clip.c`, `render_floor.c`). The data's values stop
one short, at 16,383. In the rule above `width` is `+0x0C` and `height` is `+0x0E`.
Not 64
texels, not a fixed 8.8 fraction, and not something that scales with the page:
a 512x128 street page and a 64x64 pavement page both take 16383 from edge to
edge.

**The spans prove the repeat.** Take each sector's corners and measure how far u
runs and how far v runs across it. Those spans are **exact whole multiples of
16383**: on 59.2% of all 1,575 sectors of the five scenes, both of them at once.
With 16384 in place of 16383 the same test gives **0.1%**. The street sectors
are the clearest case -- their median span is 98,298 along u, which is six times
16383 to the unit, and exactly 16383 across v -- and 98,304 is what 16384 would
have required.

| page | sectors | median u span | median v span |
|---|---|---|---|
| 10, the street, ~~512x128~~ 128x512 | 126 | 6 passes | **1 pass** |
| 11, the roundabout, 512x512 | 23 | 1 pass | 1 pass |
| 15, pavement, 64x64 | 28 | 6 | 6 |
| 17, 64x64 | 18 | 3 | 6 |
| 20, the roundabout's ring, 64x64 | 19 | 5 | 5 |
| 50, 64x64 | 5 | 4 | 4 |

That table is also the reason the mapping reads correctly. A street sector
spans **exactly one pass across** and six **along**: ~~the page's 128-pixel side
is laid across the carriageway and its 512-pixel side runs down it, repeating.~~
**Batch 702:** it is the other way round. u runs over the 128 texels of a row, six times along the
street; v runs over the 512 rows, once across it.
So the white dashes the artist painted down the middle of the strip arrive down
the middle of the road, and the yellow-and-white kerb strips arrive on the
kerbs, on streets of several different widths at once. Nothing is fitted here --
the only free choice is which of the two sides takes u, and the picture settles
it.

**The pictures.** `scripts/extract_track.py` writes
`scene2_textured.png`, the whole city from above wearing the pages its sectors
name, and beside it `scene2_textured_axes_swapped.png`, the same render with u
and v exchanged. In the first, the kerb lines run along every street and around
the roundabout's ring. In the second they become rungs of a ladder across the
roads. `scene2_uv_rule_and_control.png` puts the roundabout from both side by
side.

**The floors are textured, and in perspective.** Replacing the street page with
a checkerboard puts that checkerboard on the ground in the attract race,
receding with the camera -- at one texel to a cell it is a fine weave, at four
a field of diamonds. So the floor is sampled per pixel from this page and not
flat-filled from one texel of it; see EXP-0003 part eight-i.

**Each sector lays the page out for itself.** Where two sectors that name the
same page share a corner, their coordinates agree exactly on only 12-18% of
those corners, and modulo one pass on no more. The floor art is therefore *not*
continuous across the city: a sector is textured on its own, the way a sector
engine textures a flat. That negative is measured over 472, 311, 321 and 202
shared corners in scenes 0 to 3.

**What the export does with it.** `nfsu2_sceneN_floors.glb` carries the floor
polygons with `TEXCOORD_0 = (u, v) / 16383` and one primitive per page, each
page embedded and marked as tiling, since sectors routinely run past the first
pass. The kit's GLB writer gained that: a `Texture` can now ask for REPEAT
instead of clamping, which it did before for every texture.

**Limits.**

- A sector whose page is one of the kind-2 records is left bare, in the render
  and in the GLB: ~~those pages are packed in a way this project has not decoded,
  so there are no pixels to place.~~
  **Batch 702:** a floor or a ceiling that names such a page reads its bytes as plain rows, without
  the table of lines (`src/game/render_box.c`; model spec §8g).
  In scene 2 that is 122 sectors of 357.
- 16383 against 16384 is settled by the spans, not by the pictures: at 512
  texels the two differ by a thirty-second of a texel.
- The rule is measured for the floors. ~~Nothing here says how a **wall** maps its
  page -- the boundary record's own texture index at `+0x2C` is still only
  characterised.~~
  **Batch 702:** a wall's law is §3g.
- The rendered city is a reconstruction from the data, not a capture. The game
  agrees that the page is sampled per pixel and in perspective; ~~it has not been
  asked whether each texel lands exactly where this rule puts it, which is what
  the full marker-image ruler of section 6c would measure.~~
  **Batch 702:** it has now: the renderer's rules, run as a model, give 1,558 race pages to the
  byte, with 9,249 floors and 1,202 ceilings ([engine doc](../docs/NFSU2_ENGINE.md), "The pixels of
  the track").
- Heights, walls and the ceiling are unchanged: the textured export carries
  floors only.

## 3f. The wall pages, a second base, and columns

`+0x02` of a directory record is not decoration. It splits the directory in two,
and the split is exactly the one the geometry uses:

| kind | what names it | stored | counted from |
|---|---|---|---|
| 0 | a **sector's** floor, through the sector record's `+0x08` | rows | ~~`0x390AF0`~~ **`0x38BDF8`** |
| 2 and 18 | a **boundary edge's** wall, through its own `+0x2C` | lines through a table | **`0x38BDF8`** |

The split is strong but not exact, and the figures matter more than the slogan. (They count the pages that a side
*names*: 681 of those sides are openings where no wall is drawn, model spec §8fd.)
**97.8%** of the 4,180 wall edges of scenes 0-3 name a kind-2 or kind-18 page;
the other 90 name a kind-0 one. Of the sectors that name a floor page other than
0, **99.1%** name a kind-0 page. Twelve indices are named by both a floor and a
wall somewhere, so the two families overlap at the edges of the set rather than
being disjoint.

**They are stored as columns.** Read a wall page row by row and it is
vertical-striped noise; read it column by column -- byte *k* of a column going
down the image -- and it is a facade. The span rasteriser says the same thing
in two instructions: it indexes a page as `(row) + (column << log2 of the
height)` (model spec section 8p), which is column-major by construction. That is what a wall rasteriser drawing
vertical spans wants, and it is also what the record has been saying all along:
`+0x04` is `+0x08` minus the **height**, which is one *column* back, on 152 of
the 152 records that fill it.

~~**And they count from a different base.**~~ **They count from the same
one**, and this paragraph had the right pointer under the wrong name.
`0x38BDF8` is what the scene record carries at `+0x08`, and model spec
section 8bo measures that a floor and a ceiling read from it too; `0x390AF0`
was swept to one 64 KB step and then rounded, and is refuted. The checkerboard
result below stands and now reads the other way: a checkerboard written where
`0x390AF0` puts page 43 changed nothing on screen **because that address is
not where any page lives**. The two differ by `0x4CF8`, not `0x3D08`, which
is the arithmetic of the two values above.

The wall base was then bracketed to the byte, with the whole city clad in page
43 so that the page was certainly on screen:

| window | the clad frame |
|---|---|
| `0x42A000`-`0x42A800` | unchanged |
| `0x42A800`-`0x42AE0C` | unchanged |
| `0x42AE0C`-`0x42EE8C` | **every building re-clad** |
| `0x42EE8C`-`0x42F000` | unchanged |

`0x38BDF8 + 0x9F094` is `0x42AE8C`, and 128x128 bytes from there is
`0x42EE8C`. The 128 bytes before it are the guard column `+0x04` points at.
Eight runs, and the answer is a pointer the cartridge already held.

**They overlap, and that is measurable.** The packing above is not merely
"unaccounted for": the declared `width × height` of a wall page routinely runs
**past the next page's offset**. Over the directory, **94 of the 159 wall
pages** do this; of the **35 floor pages, none** does. Page 150, for one,
declares `0x20000` bytes from `0x5C2560`, which covers part of 147 and 148 and
the whole of 149 and 151 to 156.

The practical consequence is a trap, and it caught this project: **filling or
ramping "a page" marks a byte range that several pages share**, so any wall
wearing one of them answers. Model spec section 8ah had to isolate one wall —
blanking the `+0x2C` of 123 edges — before a ramp could be read as belonging
to it, and the reading before that isolation was wrong. ~~Whatever the packing
turns out to be, the addressing is unaffected: the drawer indexes a page as
`row + (column << log2 height)`, so a page is still 512 rows tall to the
arithmetic even where its bytes are another page's.~~

**And the overlap is now decoded: it was the declared size never being a
storage size.** Model spec section 8bb reads the chain from the edge's `+0x2C`
to a texel and finds a first level — the `1 << +0x1E` bytes at `+0x04`, which
is what the "guard column" above really is — holding one **line number** per
horizontal position. The pixels are `(max(table) + 1)` lines of `1 << +0x1F`
bytes, and a table that repeats or mirrors its lines makes the addressable
surface larger than the bytes. Page 150's table is a triangle over 64 distinct
lines, so its art is 16 KiB where it declares 131,072 bytes. Counted the same
way as the overlap above — which reproduces the **94** of this section to the
page — the real size runs past the next page's offset on **0 of 158** records,
and the table ends exactly where the pixels begin on **159 of 159**. In the game, filling those 16 KiB alone colours the
whole of edge 707's wall — the same 752 pixels the eight-times-larger fill
gave. So the trap is real but its cause is not shared bytes: it is a fill eight
times too long.

**Limits.** Kind 18 is treated as a wall page because the edges name it and it
is not contiguous with the floors, but only kind 2 was put on screen. ~~What
the overlapping offsets mean — a shared atlas, a wrapping index, or a declared
size that is not a storage size — is **not decoded**; only the overlap itself
is measured.~~ The size law is a bound on what is *addressed*: it does not
promise that no byte past it belongs to the page.
~~And a wall's **texture coordinates** are not decoded here:~~
**Batch 702:** a wall's texture coordinates are §3g. Before that:
see
section 8d of the [model format](NFSU2_MODEL_FORMAT.md) for what was tested
and refuted, and sections 8ag and 8ah for the vertical scale measured in the
game.

## 3g. Where a wall's page lands on the wall

Section 3e gave the floor's rule: a vertex carries `u` and `v`, and `REPEAT`
(16383) is one pass over the page whatever its pixel size. A wall does not
work that way. Its two corners carry nothing; the **edge** carries two scales,
one per direction, and section 8k of the model spec proves which is which in
the running game.

| field | direction | units |
|---|---|---|
| boundary `+0x18`, s32 | **up** the wall | ~~the floor's: 16384 is one pass over the page~~ 128 to one texel, from `+0x10` / 128 at the wall's top (batch 702) |
| boundary `+0x40`, s16 | **across** the wall | ~~not decoded~~ 256 to one pass of the page, whatever its width, from the column at `+0x28` (batch 702) |

~~**Neither unit is decoded, and a first reading of them was wrong.**~~
**Batch 702:** both units are read in the renderer (`src/game/render_clip.c`,
`src/game/asm/render_emit_wall.s`) and stand in the table. A first reading of them was wrong.
This
section first said `+0x18` was a span in the floor's units, so that a facade
was a page stretched to the wall a whole or half number of times. That is
withdrawn: 16384 was taken from the floor rule and never measured on a wall,
and the statistic that seemed to confirm it ("exactly one pass on half the
walls") only restated that 16384 is the commonest value.

That refutation stood on counted checkerboard cells, and those turned out to be
aliased by a factor of four to six -- the cells were smaller than a screen
pixel. Re-measured with a **ramp**, which reads the texel a pixel sampled
instead of counting cells between pixels, two walls identified by bisection
wear the **same** amount of texture at one forced value although their stated
heights differ threefold. The span reading is the one that survives: the amount
of texture on a wall is a property of `+0x18`, not of the wall. ~~What is still
missing is the constant.~~
**Batch 702:** it is 128 to the texel.
Model spec section 8k has the walls, the numbers and
what rules out the alternatives.

So a wall page's placement is known by direction and by shape, not by amount:

- `+0x18` moves the page **up** the wall, linearly in its value;
- `+0x40` moves it **across**, linearly in its value;
- each sets an amount that belongs to the field rather than to the wall;
- ~~how many texels either buys is open.~~
  **Batch 702:** both are in the table above.

That still changes how the pages themselves should be read: a facade page is
not necessarily worn once per wall, so the exported pages are whole images of
unknown repeat, not tiles of known size.

**Measured with a ramp page.** A bit-plane ramp (model spec section 8k) reads
the texel a pixel sampled instead of counting cells between pixels, and on one
identified wall it gives 2.22 passes up and 0.74 across for stated field
values. Two things follow for anyone reading these pages:

- **A wall's `u` starts at 0 at one of its corners** -- the **next** one in the
  ring, not the edge's own, shown by moving that corner and watching the zero
  move with it. Read `u` across a row of buildings and it restarts at zero on
  each, so a page is not continued from one wall to the next and each facade is
  a self-contained image.
- **Across a wall the mapping is perspective-correct; up a column it is
  affine.** The `u` steps accelerate with foreshortening while the `v` steps
  fit a straight line to one texel. A reconstruction that draws these walls
  with one scheme for both axes will not match.

The horizontal one is **read out of the routine**: ~~the span of `u` across a
wall is `+0x40` shifted left by **log2 of the page's height, minus one**, so it
is relative to the page's own size.~~
**Batch 702:** the shift is the log2 of the page's **width**, minus one, and u counts 128ths of a
column, so the page's size cancels: `+0x40` / 256 passes.
That is why no fixed constant ever fitted
and why the wall's length never entered. Model spec section 8n names the
instruction, `ldrh r6, [r7, #0x40]` at IWRAM `0x030015C0`, and confirms the
shift on screen with a 512-tall page against a 128-tall one.

~~That has a consequence for reading these pages: **a page's height sets the
horizontal scale too**, so the tall kind-2 pages are not merely taller facades;
for the same stored value they also tile four times as fast along a wall. And
for a 128-tall page the commonest `+0x40` of 256 shifts to exactly 16,384 --
**a wall and a floor do share the repeat unit after all**, once the page-size
shift is applied.~~
**Batch 702:** no. A wall shows the same share of any page for the same `+0x40`, as model spec §8bs
measured, and the commonest value, 256, is exactly one pass.

~~The vertical scale's arithmetic is not traced. Measured against real wall
heights it is about one page pass per 25,900 of `+0x18`, in 24,000 to 28,000
(model spec section 8m), and in the light of the horizontal half the thing to
look for there is another shift by the page's size rather than a constant. So
this project still exports wall pages without placing them.~~
**Batch 702:** it is traced: 128 of `+0x18` to the texel, with no term for the page (model spec
§8cb). `scripts/extract_track.py` lays the walls by these two laws; the maps themselves were not set
beside a page of the game.

## 4. What is still unknown

0. ~~**What `0x2B0000` feeds, and the cartridge source of the staged car page.**
   See section 2.3.~~
   **Batch 702:** both answered in section 2.3.
1. ~~**The resource directory.**~~ Resolved: see section 3b. ~~The table of
   4-byte `(count, start_index)` records around `0x782E00`–`0x783200` is a
   different, still-undecoded structure; it is not the asset directory.~~
   **Batch 702:** it is the inside of `sPartChoices` (`0x782B28` to `0x784868`): for each of the 18
   cars, 104 choices of a part, each a count and a first place. `0x782E00` is choice 78 of car 1 and
   `0x783200` choice 22 of car 4 (`struct PartChoice`, `include/car_data.h`;
   `src/data/part_places.c`).
2. ~~**True per-texture heights.**~~ Resolved for every asset the directory
   covers: the record carries the height. ~~The carved 128×128 pages in
   `assets/native/textures/` were cut blind and should be re-cut against the
   directory; that work has not been done.~~
   **Batch 702:** that folder is no longer kept. Every picture is exported by its record, in
   `assets/pictures/` (`scripts/game_pictures.py`).
3. ~~**UV convention, sampler precision and wrapping.**~~ **Resolved for the
   floors**: see section 3e. One pass over a page is 16,383 units of u or v,
   whatever the page measures in pixels, and the spans prove it. ~~Sampler
   precision and the exact texel each screen pixel takes are still unmeasured,
   The **walls** now have their page (section 3f and model format section 8d)
   but not their coordinates: every field of the boundary record was tested
   against the edge's length and the wall's height and none scales the page.~~
   **Batch 702:** the sampler takes the nearest texel, `>> 15`, with perspective every 16 texels of
   a floor's row and at every column of a wall, and its pages come out to the byte (§3e). The walls'
   coordinates are §3g.
   One earlier reading is refuted:
   |grad u| / |grad v| does not equal the page's height over its width (11-18%
   of sectors), because the artwork is deliberately stretched across a
   carriageway and repeated along it.
4. **Whether textures are mip-mapped or appear at several resolutions.** ~~Not
   examined.~~
   **Batch 702:** a wall, a floor and a ceiling take the same picture at every distance
   (`src/game/render_box.c`, `render_clip.c`). The cars' small far pictures are in model spec §8dq.

## 5. Reproducing this

```powershell
$gbaPython -I scripts/probe_runtime.py `
    --rom "baserom.gba" `
    --output experiments/EXP-0001

$gbaPython -I scripts/extract_textures.py `
    --rom "baserom.gba" `
    --palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin `
    --output assets/native/textures
```

Both scripts refuse to run on a ROM whose SHA-256 does not match the cartridge
named at the top of this document. Neither writes to the ROM.

## 6. Settled by the sources (batch 702)

The code of the game is now read whole in `src/`. This table gathers the questions of this document that it
answers; the old sentence is struck in its own section. What is still open is in one list only:
[STATUS](../STATUS.md#open-questions).

| Asked in | Question | Answer | Where |
|---|---|---|---|
| §2.3, §4 | what the bytes from `0x2B0000` feed | the traffic's and the opponents' pages, assets 744 to 769 | `src/data/world_pictures.s` |
| §2.3, §4 | where the staged car page comes from | the car's packed atlas | `src/game/car_setup.c` |
| §3.3 | where a body colour is written | a race copies whole paints to entries 208, 160 and 176 | `src/game/race_open.c` |
| §3b.2 | what the class at `+0x20` is | a palette; for a car's picture its class, 14 and 15 a vinyl's ramps | `struct PictureEntry`, `include/world.h`; `src/game/car_setup.c` |
| §3d | which of `+0x0C` and `+0x0E` is the width | `+0x0C`; the street is 128 x 512 | `struct PictureEntry`; `src/game/render_floor.c` |
| §3d | whether records 190 to 193 are pictures | yes, four | `src/data/city_pictures.s` |
| §3e | how many units make one pass of a floor | 16,384 in the renderer; the data stops at 16,383 | `src/game/render_clip.c`, `render_floor.c` |
| §3e | how a floor reads a wall's page | as plain rows | `src/game/render_box.c` |
| §3g | how much of its page a wall takes across | `+0x40` / 256 passes, whatever the page, from column `+0x28` | `src/game/render_clip.c`, `src/game/asm/render_emit_wall.s` |
| §3g | how much a wall takes down | `+0x18` / 128 texels, from `+0x10` / 128 at the top | `src/game/asm/render_emit_wall.s` |
| §4 | what `0x782E00` to `0x783200` is | part of the cars' choices of parts | `struct PartChoice`, `include/car_data.h`; `src/data/part_places.c` |
| §4 | whether walls, floors and ceilings have smaller pictures for the distance | no, one picture | `src/game/render_box.c` |

**An error of the exporter, corrected in batch 702.** `page_surface` in `scripts/extract_world_textures.py` took
`+0x0E` as the width of a floor's page. The pages that are not square, 10 and 13 of the cities and 3 and 4 of the
garage, were then read with two or four rows side by side. It now reads a floor's page in rows of `+0x0C` texels, as
the game does (`src/game/render_floor.c`), and the PNG files of `assets/native/` and the GLB maps were exported again.
~~A floor or a ceiling that names a wall's page (kind 2) is not covered: `page_surface` still gives it the wall's
surface, through the table of lines, where the game reads plain rows of `+0x0C` texels (`src/game/render_box.c`). That
is 15 faces of the GLB maps: in scene 1, floors on pages 46, 99 and 180 (four sectors) and ceilings on 43, 46, 99 and
105 (four); in scene 3, floors on 184 and 185 (five) and ceilings on 186 (two).~~
`assets/pictures/` had them right all along.

**Batch 703: the fifteen faces, and fourteen pages that the maps left out.** `flat_surface` in
`scripts/extract_world_textures.py` reads any page as the floor's drawer does: rows of `1 << +0x1E` texels,
`1 << +0x1F` of them, from the bytes at `+0x08`, with no table of lines. On the GLB maps a wall's page that a floor or
a ceiling names has a second material, whose name ends in `_rows`, for those faces: eight in scene 1 and seven in
scene 3.

Laying the seven of scene 3 showed that their pages were not in the maps at all. `BLOB_END` stood at `0x640000`, from
the time when the pages past it were taken for scene tables, and `page_table` in `scripts/extract_track.py` dropped
every page whose start plus width by height went past it: fourteen of the 194. Pages 184 to 193 do cross it; 170 to 173
end before, but store fewer lines than their height. The pages end at `0x659B84`, where the
race's colours begin and where the last page ends to the byte. With the bound there, the four cities' maps gain 131
walls and 66 floors and ceilings that named those pages, and no face of the five scenes is without its page: ~~4,184
walls laid, as many as the plans hold~~. The PNG files were whole already, `--all-pages` took no account of the bound.

**Batch 705: 697 of those walls are not there.** 681 sides name a page and are openings, 16 belong to sectors that the
renderer never draws themselves: the maps now lay the 3,487 others (model spec §8fd). And the drawer of a wall looks at
no kind of page either: 32 walls name a floor's page, whose `+0x04` is 0, and take the numbers of
its lines at the store's first bytes, which are not a table of theirs. `upright_surface` reads any page so; on the maps the material of those walls ends in `_upright`.

## 7. The files compared with the running game (batch 715)

`scripts/probe_texture_files.py` reads the PNG files and holds them against the game, on an emulator. `--draw` stops
the game in `Main_Loop` and calls its own routines for each picture; `--race` follows a race. The files are
`assets/pictures/city`, `garage` and `world` (numbers with a palette), and in `assets/native/`: `world_textures` and
`world_textures_scene4` (the same pages in colour), `asset_directory` (the same pictures as numbers) and the 18 sheets
of `car_texture`.

| Files | Drawn by | Pictures | Pixels | Apart |
|---|---|---|---|---|
| Walls of the cities | `Render_EmitWall` | 159 | 6,784,478 | 0 |
| Floors of the cities | `Render_DrawFlat` | 27 | 508,012 | 0 |
| Far views | `Asset_DrawRecord` | 4 | 61,440 | 0 |
| Pages of the garage | `Render_DrawFlat` | 4 | 65,544 | 0 |
| Cars, scenery, packed | `Asset_DrawRecord` | 824 | 3,456,730 | 0 |
| Cars, scenery, in rows | `Asset_DrawRecord` | 185 | 550,744 | 0 |
| The cars' sheets in colour | the same | 18 | 640,651 | 0 |

- **A page is drawn flat**, a part at a time: a wall or a floor made in the game's memory, square to the eye, where a
  texel is a pixel of the screen (two across for a floor). The renderer divides by a table whose entry *n* is
  1 / (*n* + 1), so 63 steps across and 127 rows make its steps whole.
- **The numbers and the colours are compared**: the page in memory, then what the console sends to its screen.
- **What the car wears** then goes through the routine that its set-up gives it (`src/game/car_setup.c`):
  `Atlas_ApplyColourBases` moves a sheet and its parts to the car's two ramps, `Atlas_Stage` prepares a rim, and
  `Atlas_PasteInside` puts the three neon pictures on entries `0x9B` to `0x9F`.
- **Left out, and counted:** the pairs of zeros of the walls, 135,842 pixels, and the zeros of the rims and of the
  neons, 14,528 and 465, which the game does not draw; 9,993 pixels at the end of 824 packed pictures, which
  the cartridge does not hold, since the game unpacks them from the next picture's bytes (§3b); 280,949 pixels of the
  cars' sheets in entries `0xC0` and `0xD0`, which the window tint writes.
- **The five `.pal` files of bands and the six of palettes** are the cartridge's bytes. A band is a sky's gradient, a
  colour a line of the screen; in a race of each city, the game's copy of it is the file's.
- **In races:** one race in each city, 12 pages each, drawn by the model of the renderer with the files in place of
  the cartridge's pictures: none apart, with the entities or without, and the sky neither. That holds for the pictures
  stored in rows, 375 of the 1,199 of a race; the packed ones, every car's sheet among them, are read where the game
  unpacked them. The palette of the console is the city's file but for the entries that a race writes.

### What was wrong in the files

- **The floors of `assets/pictures/city` were in a mirror**, 25 files of 27: `game_pictures.py` took every page of a
  city for columns. A wall's page is; a floor's is rows of `+0x0C` texels (§6). Pages 10 and 13, which are not square,
  were scrambled. The cartridge came back identical all the same, since the packer turned them back.
- **The pages of `assets/native/`, the GLB maps, the world's objects and the opponents wore bank 0**, which no race
  loads. They now have the bank of a city that shows them: 183 of the 194 pages have changed. A picture that several
  cities show has the first one's; the others show it in their own bank. The banks differ at entries 1 to 59 and 192
  to 208, bank 0 at 160 and 176 too.
- **The three neon pictures wore the paint's ramp**, and picture 65 of the menus, the race's background, and the
  title film's frames of `assets/film` wore bank 0. The question mark that stands for a locked car wore a city's
  palette: the garage alone shows it, in its own.
- **The ends of eleven files of `assets/pictures/world` and of one of the menus** were an older guess of the pixels
  that the cartridge does not hold.

### Which way round

A floor's file is the ground seen from above, a wall's the wall seen from inside its sector. The plans show 1,017
floors of the four cities so and 27 in a mirror; 3,166 of the walls, and 333 with the flag that turns the picture
over. Nine pages, 47, 48, 117 to 120, 137, 143 and 144, are never shown but turned over.

### Limits

An emulator, not a console. The routines are called from outside the game's own course. The palette of a page is that
of a city that shows it: proved for the city by its race, not for each page on its own. The exporter's rule chooses
that city, in the probe too. 22 pages are shown by no city and have the first city's palette, and so do the cars'
pictures and the traffic's, which no list of a city names. The five files of `world_textures` that are bands of
colours show their bytes as if they were numbers: nothing draws them so.
