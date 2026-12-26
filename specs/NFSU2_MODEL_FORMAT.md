# NFS Underground 2 (GBA) — vehicle model format

**Cartridge this document applies to.** Internal title `NFSUG2`, game code
`BNFE`, maker code `69`, 8 MiB, header checksum valid, SHA-256
`cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded`.
Nothing here transfers to another Need for Speed cartridge without being
re-derived on that cartridge.

Producer of every measurement: `scripts/extract_models.py`. Offsets are ROM
file offsets; add `0x08000000` for the cartridge address.

## 1. How the bank was found

The resource record at `0x786A58` holds 22 cartridge pointers; four further
records follow at stride `0x68`. All five records carry **identical** geometry
pointers, so there is one shared vehicle bank referenced from five contexts,
not five banks.

Pointers 13–21 of each record:

| Slot | Offset | Role |
|---|---|---|
| 13 | `0x367858` | object table (32-byte header, then records) |
| 14 | `0x368488` | vertex array |
| 15 | `0x36C8B8` | position-index array |
| 16 | `0x3716E0` | UV-index array |
| 17, 18 | `0x376508` | UV data (listed twice) |
| 19, 21 | `0x379F74` | per-face byte array — **not decoded** |
| 20 | `0x37A93C` | not part of the mesh bank: the garage backdrop panorama — see §6b |

## 2. Object table — confirmed

The table starts at `0x367878`, after a 32-byte zero header, and holds **77
records of 40 bytes**. Eight bytes remain before the vertex array; they are not
a further record and were not decoded.

| Offset | Type | Field |
|---|---|---|
| `0x00` | u16 | flags — the value is `7` in all 77 records |
| `0x02` | u16 | face count |
| `0x04` | u16 | vertex count |
| `0x06` | u16 | UV count |
| `0x08` | u32 | cumulative vertex count, inclusive of this record |
| `0x0C` | u32 | cumulative index count |
| `0x10` | u32 | cumulative UV count |
| `0x14` | u32 | cumulative face count |
| `0x18` | u32 | cumulative vertex count, repeated |
| `0x1C` | u32 | cumulative face count, repeated |

An object's start is therefore `cumulative − count`.

There are **78 objects**, not 77. The last 8 bytes before the vertex array
(`0x368480`) hold a further record's four `u16` counts — flags 7, 60 faces, 64
vertices, 162 UVs — while the vertex data overwrites where its cumulative
fields would sit. Its starts come from the previous record. It fits the
leftover capacity of every array exactly (2,909 − 2,845 = 64 vertices,
2,501 − 2,441 = 60 faces, 3,739 − 3,577 = 162 UVs) and parses to a closed mesh
with 100% two-face edges and no out-of-range index. It is a tall, thin prop
(bbox x ±9, y −98..−1, z −5..70), not a car.

**Batch 604 of the decompilation log reads the same bytes more simply.** A row
starts at `0x367858`, with no header: 78 rows of 40 bytes, each the firsts of a
model's parts and then its own counts. The table above takes the counts of a
row with the firsts of the next one, which is why they looked like inclusive
sums and why the last record looked cut. What follows a model's last corner, up
to four a polygon, is the authors' tool's memory and not data.

That also resolves two loose ends recorded here earlier: the "8 undecoded
bytes" and the "64 vertices and 60 faces past the table's end".

**This is what pins the layout.** Six invariants were tested across all 77 full
records, and all six hold with **zero failures**:

1. `indexCum == 4 * faceCum` — four indices per face, everywhere.
2. `vertexCum2 == vertexCum`.
3. `faceCum2 == faceCum`.
4. `vertexCum[i] − vertexCum[i−1] == vertexCount[i]`.
5. `faceCum[i] − faceCum[i−1] == faceCount[i]`.
6. `uvCum[i] − uvCum[i−1] == uvCount[i]`.

Totals across the 77 full records: **2,845 vertices, 2,441 faces, 3,577 UV
entries**; with the 78th, **2,909 / 2,501 / 3,739**, which is the full capacity
of each array.

## 3. Vertices — confirmed

Three `s16` values, **stride 6 bytes**, no padding: `x`, `y`, `z`.
Indices in the face arrays are **relative to the object's own vertex start**,
not global. That is what makes the array readable at all: read globally, only
130 distinct index values appear across 2,909 vertices, which looks like
nonsense until the per-object base is applied.

Native `y` grows **downward** — every vehicle spans roughly `y[-66, 0]` with
the ground plane at zero.

Typical object bounding boxes, in native units:

| Object | vertices | faces | dx | dy | dz |
|---|---|---|---|---|---|
| 0 | 52 | 49 | 100 | 66 | 202 |
| 1 | 32 | 26 | 112 | 66 | 206 |
| 2 | 61 | 50 | 98 | 62 | 208 |
| 8 | 64 | 59 | 114 | 67 | 205 |

Width ≈ 100, height ≈ 65, length ≈ 205, with `x` mirrored about zero. These
are road-car proportions, and shaded previews show car bodies with bonnet,
roofline, rear deck and wheel arches.

## 4. Faces — a packed variable-length stream

**This section replaces an earlier, wrong reading.** Faces were documented here
as fixed 8-byte slots of four `u16`. They are not. Each object's index data is
a **packed stream**: a face consumes **3 or 4 `u16`**, and the byte array at
`0x379F74` gives the count. The stream starts at the object's slot base
(`faceStart * 8`); whatever is left of the `4 * faceCount` slot region is
padding and is never referenced. The UV-index stream at `0x3716E0` is packed
identically and driven by the same counts.

`indexCum == 4 * faceCum` in the object table is therefore an **allocated
capacity**, not the packed length.

The two readings are not close:

| | Fixed 8-byte slots | Packed by `0x379F74` |
|---|---|---|
| Position indices outside the object's vertex count | 79 | **0** |
| UV indices outside the object's UV count | 33 | **0** |
| Median share of edges used by exactly two faces | 42.2% | **79.3%** |
| Objects at or above 60% | 26 of 77 | **74 of 77** |
| Faces the extractor must drop | 28 | **0** |

A single 3-index face misaligns everything after it in that object, which is
exactly why the fragmentation correlated with the count of faces marked 3
(6.94 per broken object against 0.23 per clean one) while every other
hypothesis — vertex base, triangulation, duplicated faces, culling — came back
negative. The signal was pointing at the right array the whole time; the
reading of it was wrong.

**How the earlier refutation went wrong.** Testing "is `0x379F74` a vertex
count" by asking whether a face marked 3 has three *distinct* indices assumes
fixed slots. Under packing the question is meaningless, because the fourth
`u16` of a marked-3 face is simply the first index of the next face. With the
packed parse, a marked-3 face has exactly 3 distinct vertices in 361 of 374
cases, and a marked-4 face has 4 distinct in 2,116 of 2,127.

The native rasteriser trace agreed and I under-weighted it: the read groups
stepped 8, 8, 8, **6**, 8, 8 bytes. That 6 is a three-index face.

**Vertex order is a fan, `a b c d`, not a strip.** ~~Each quad was projected onto
its own best-fit plane and tested for self-intersection under both orderings.~~
**Batch 716: the game takes the order as it is stored, always** (§8ff). The test
below measured the shapes and not the drawing, and its rule reordered a dozen
quads whose sides cross:

| Ordering | Quads that come out simple |
|---|---|
| fan `a,b,c,d` | **1,479** |
| strip `a,b,d,c` | 181 |
| both | 200 |
| neither | 94 |

~~A fixed `(a,b,c)` + `(a,c,d)` split is therefore wrong for **275 quads
(14.1%)**~~: the 181 that are simple only in strip order, plus 94 that are simple
under neither ordering when the plane is chosen from a normal taken in native
order.

That last group was an artefact of the test, not of the data. Taking the
projection plane from the quad's **thinnest extent** instead of from a normal
computed in the native order — which is meaningless precisely when the order is
a bowtie — leaves **0 of 1,954 quads self-intersecting**, with 241 needing a
reordering. ~~`triangulate_quad` in `scripts/extract_models.py` does this, then
takes the diagonal from a reflex corner when the quad is concave.~~ It keeps the
stored order since batch 716 and only chooses the diagonal.

Quads are near-planar: the fourth vertex sits a median of **1.22 native units**
off the plane of the first three, against car dimensions around 200.

**Triangles are stored in quad slots** with a repeated index: 460 of 2,414
face slots (19%) carry fewer than four distinct vertices. The extractor emits
only the non-degenerate half of such a slot.

## 4b. This bank is the in-race car — confirmed by marking

Zeroing the vertex array in a patched copy of the ROM and running to the same
gameplay frame makes **the car disappear from the screen**
(EXP-0002). The bank described here is
what the engine draws, not an unused leftover.

## 5. UV data — confirmed

`0x376508` holds **4-byte entries: two `u16`**. Both components span exactly
`[0, 32767]`.

Read as **Q8.8 texel coordinates**, that is exactly `[0.0, 128.0]` texels on
both axes — an exact match for the 128-pixel texture page width established
independently in the [texture spec](NFSU2_TEXTURE_FORMAT.md). The normalised
coordinate is `value / 32768`.

Three pieces of evidence support the UV reading:

1. **Index validity.** A parallel per-face index array exists and 99.66% of its
   values fall inside each object's own UV count.
2. **Spatial locality.** The four UV points of a real face are far more compact
   than four points drawn at random from the same object's UV pool: median
   half-extent **5,954 against 18,668**, a ratio of 0.32. Random data would
   show no such clustering.
3. **Coherent sampling.** Rendering an object with these coordinates against a
   vehicle texture page produces coherent texture features — headlights,
   grille, window bands — rather than noise.

UV count exceeds vertex count per object (object 0: 61 UVs for 52 vertices),
which is the expected signature of seam splitting.

Two further results close this:

4. **UV 0..1 addresses the whole 256 × 200 atlas**, not a 128-pixel page, with
   `u * 256 / 32768` and `v * 200 / 32768`. The height was 192 here until the
   asset directory settled the atlas geometry; see
   [the texture spec](NFSU2_TEXTURE_FORMAT.md) §3b.1 for the correction and
   what it measurably improves. Drawing an object's UV polygons as
   a wireframe over the atlas settles it directly: the islands trace the
   painted features — the plan-view outline over the plan view, the profile
   island over the painted side, the small boxes over the front and rear
   panels. Three alternative scalings were tried and none lines up. The
   Q8.8-over-128 arithmetic coincides with `value / 32768` for `u`, which is
   why a 128-wide reading looked right in isolation.
5. **Plotting the faces in UV space shows a hand-authored unwrap.** Objects
   resolve into recognisable islands — a plan-view silhouette of the car, a
   side-profile island, and small rectangles for wheels and lights — laid out
   to fill the page. Random or normal-derived data does not produce islands.
6. **Marking the array proves the engine reads it.** Filling `0x376508` with a
   constant in a patched copy makes every texel sample one point, and the car
   renders as a single flat colour
   (EXP-0002).

So the UV reading is **confirmed**, and the car is textured rather than
flat-shaded.

## 5b. The texture itself — located in RAM, unresolved in ROM

The car's texture is **staged into work RAM**, not sampled from a cartridge
texture bank. EXP-0002 marked 2.6 MiB of
ROM texture data without the car changing at all — including the `0x2B0000`
bank that *renders* as vehicle art and had been labelled "vehicles" on the
strength of that. That label was wrong for the player car; `0x2B0000` is
something else, most likely traffic or menu art.

The staging buffer, read out of the EXP-0001 gameplay capture:

| Property | Value |
|---|---|
| Cartridge source | LZSS stream at ROM `0x1FB3B4`, decoded then palette-based |
| Address at run time | EWRAM `0x0201ADF0` – `0x020276F0` (the race; the garage stages at `0x02019720`) |
| Size | **256 × 200**, 8bpp, 51,200 bytes — the whole decoded payload, and what the asset directory declares |
| Palette indices | **entirely 192–223**, i.e. two 16-entry ramps and nothing else |
| Content | one complete car atlas: plan view, front and rear views with lights and plate, side profile with alloy wheels |

Every index decomposes as `0xC0 + ramp*16 + shade`, with `ramp` ∈ {0,1} and
`shade` ∈ 0–15 — a 4-bit shade plus a 1-bit ramp select.

The objects exported by `extract_models.py` sample a **128 × 128 window** of
that buffer, at offset `0x1E000` (row 48, left half), with UVs read as
`value / 32768`. Because the buffer is 256 bytes per row, sampling that window
at a 128-byte stride produces obvious horizontal striping; at 256 it does not,
which is how the stride was found. Which window each object uses in general is
**not** resolved — only that this one renders correctly for the objects tested.

The 256-byte stride was determined by consequence: sampling at 128 produces
clear horizontal striping across the model, and at 256 the striping vanishes
and wheels, glass and panels land where they belong. Treating the buffer as one
256 × 256 atlas instead gives a visibly wrong result.

**The ROM source is a compressed stream at `0x164AE0`**, running to somewhere
between `0x169506` and `0x16A3DB` — about 19–23 KiB, carved verbatim to
`assets/raw/car_texture_stream_0164AE0.bin`. It was located by bisecting the
cartridge while watching the staged page's own bytes rather than the screen
(EXP-0002), which pinned the earliest
byte the decode depends on to `0x164AE8`–`0x164AF0` — exactly where the region
steps from long single-value runs to high entropy.

Since ~20 KiB of input for a 16 KiB page would be an expansion, the stream
almost certainly decodes the **whole staging buffer** (roughly 45 KiB of car
pages), not one page.

**The codec is not identified.** Verbatim copy, constant index offset, global
index LUT, per-row LUT, 4bpp nibble expansion in both orders, 8×8/16×16/32×32
tile orders, a 4-bit-shade plus 1-bit-ramp plane split, BIOS LZ77 and the VC
codec were each tested against the de-strided staged page and each ruled out.
The protocol lists the tests and their bounds.

The atlas is now reconstructed **from the cartridge** rather than lifted from a
capture: see the [codec spec](NFSU2_LZSS_CODEC.md). `extract_models.py
--native-texture` exports textured GLBs using it, and `--texture` still exports
from a runtime capture when the composited rims are wanted (since §8df,
`--native-texture --rims` draws each car's stock rim by the game's own rule,
with no capture). Both carry their
provenance in the GLB `extras`, and the objects to texture must be listed
explicitly because the atlas belongs to one car.

## 4c. Winding: ~~native faces are clockwise~~ seen from outside, faces turn counter-clockwise

> **Refuted by batch 716** (§8ff). `(x, -y, -z)` is a half turn about x and turns
> no face over. The game shows a polygon whose first three corners turn
> counter-clockwise on the screen, which is glTF's rule too. The GLB files were
> inside out from this section on; they now keep the game's order.

> **Lettering corrected.** This section was 4b, which section *This bank is
> the in-race car* above already carries. Nothing referenced it by number.

Once positions are flipped to `(x, -y, -z)`, the native face order winds
**clockwise**. glTF treats counter-clockwise as front-facing, so the exporter
reverses each triangle. Without that, any viewer which culls backfaces shows
the inside of the far side of the shell and a car reads as two overlapping
bodies — which is what several earlier previews in this project were actually
showing. Rendering with the correct sign gives a solid car; the models are now
exported single-sided.

## 5c. Mesh quality: resolved

With the packed parse, the median share of edges used by exactly two faces is
**79.3%**, and 74 of 77 full objects are at or above 60% (objects 63, 67 and 76
remain lower and were not investigated). Rendered with a depth buffer, the
objects are clean car shells; the crossed and fragmented faces are gone, and
the extractor drops no faces at all.

Also fixed along the way, and independent of the packing: quad triangulation
must pick its projection plane from the quad's **thinnest extent**, not from a
normal taken in the stored vertex order — that normal is meaningless exactly
when the order is a bowtie. With the extent-based plane, 0 of 1,954 quads
remain self-intersecting; a fixed `a,c` diagonal mis-splits 275 (14.1%).
**Batch 716:** that rule is gone. The game never reorders a quad (§8ff).

## 5d. Which atlas belongs to which mesh — resolved

The cartridge pairs them itself. A table of **18 records of `0x4C` bytes** at
ROM `0x784888` carries, per car, the texture asset id and the number of the
mesh that wears it:

| Field | Offset | Type | Meaning |
|---|---|---|---|
| unlock bit | `+0x18` | `u32` | `1 << car_index` for all 18 records |
| asset id | `+0x20` | `u16` | index into the asset directory (texture spec §3b) |
| mesh number | `+0x24` | `u16` × 4 | the same value four times |

The mesh number is **1-based**. Subtracting one gives the index this document
uses, and that object is the **high-detail** mesh of a hi/lo pair whose
low-detail half is the next index. So the cars are:

| car | asset id | atlas | objects (hi, lo) |
|---|---|---|---|
| 0–9 | 2, 4, …, 20 | `0x1F51AC` … `0x20F11C` | (0,1) … (18,19) |
| 10–13 | 202, 204, 206, 208 | `0x233C24` … `0x23B9A8` | (20,21) … (26,27) |
| 14–17 | 940, 941, 942, 943 | `0x3301D8` … `0x337B60` | (68,69) … (74,75) |

Resolving those 18 asset ids through the asset directory reproduces the
18-stream census exactly, in this order, and every record's unlock field is
`1 << index`. Both are asserted in `tests/test_nfsu2_models.py`.

**The game's own base for these records is `0x7848A0`**, this table's base plus
`0x18`, which 28 instructions load; from there the unlock field is `+0x00` and
the asset id `+0x08`, and both read exactly as above. Two other words are
worth a negative: `+0x40` and `+0x44` are **20 in all eighteen records**, so
they are not a price — the garage charges 10 points for each of the two cars
it offers a new profile (EXP-0004 §8).

### 5d.1 Why the table was hard to find, and how it was confirmed

The stream addresses appear **nowhere** in the cartridge as 32-bit pointers,
and no array anywhere in the image has consecutive differences equal to the
stream spacing, under any base, stride 2 or 4, scaled by 1, 2 or 4. Both
searches came back empty. The addresses are built at run time from an asset
id, which is why only the id — a small integer indistinguishable from any other
counter — is stored.

Three **runtime** observations confirm the reading, each a positive signal
rather than an absence. In a patched copy one object's vertices are zeroed,
which collapses that object onto the origin; the frame is then compared against
an unpatched run at the same point. Exactly one object changes it:

| scene | staged atlas | object lost | car record says |
|---|---|---|---|
| attract race | 2 (`0x1FB3B4`) | 4 | car 2, mesh number 5 |
| garage, "Nissan 240SX" | 6 (`0x206D18`) | 12 | car 6, mesh number 13 |
| garage, "Volkswagen Golf GTI" | 14 (`0x3301D8`) | 68 | car 14, mesh number 69 |

The staged atlas is identified **ramp-invariantly**: the engine rewrites every
stored value through two palette ramps whose bases are the car's paint colour,
so the staged bytes are a relabelling of the stored block. A relabelling
preserves which neighbouring texels are equal, so matching that equality
pattern as a substring finds both the atlas and its staging address, with no
knowledge of the bases. It located the race atlas at EWRAM `0x0201B000` and the
garage's at `0x02019720`.

An independent statistical check agrees: scoring each car's UV islands against
all 18 atlases ranks the paired atlas a mean of 3.17 out of 18 (chance 9.5),
first outright for 7 of the 18 and in the top three for 13.

**What this does not cover.** 36 of the 78 objects. The remaining 42 — the 19
small body-kit parts at indices 43–61, the props, the flat square at 76 — have
no car record and no atlas is claimed for them. The cars' display names are
not in this table; "Nissan 240SX" and "Volkswagen Golf GTI" above are read off
the garage screen, and the string pool at `0x74C6B0` holds 13 distinct car
names for 18 records, so several cars share a name.

## 6. What is not decoded

1. ~~**The codec of the car texture stream.**~~ Decoded; see
   [the codec spec](NFSU2_LZSS_CODEC.md). ~~What remains open is where a car's
   **paint colour** (`base_lo`) comes from,~~
   **Batch 702:** `base_lo` is no value of a car: it is `0xD0` for the first player, sixteen more
   for each of the next two (`src/game/car_setup.c`), and the paint is the row of colours loaded
   there (customisation spec §2c).
   ~~and where the chosen rim is
   composited into rows 166–195 of the atlas~~ — the rim is section 8df:
   which rim, where, and by which routine.
2. ~~The per-face byte array at `0x379F74`~~ — **decoded**: it is the per-face
   index count, 3 or 4. See section 4.
3. ~~**The per-face 16-bit array at `0x37A93C`.**~~ ~~It is the engine's
   shading table.~~ **Both readings refuted.** `0x37A93C`–`0x38A93C` is not
   part of the mesh bank at all: it is the **garage backdrop panorama**, an
   8bpp image of 512 texel columns × 128 texels stored column-major. It looked
   like a parallel array because it begins immediately where the per-face index
   counts end; it then looked like a table of shading ramps because reading an
   image 128 bytes to a line, without its palette, turns photographic gradients
   into convincing colour ramps. See §6b.

4. **World placement.** No per-object transform was found in this bank. ~~The
   48-byte records at `0x660000` carry Q12 matrix-like constants and sequential
   identifiers and are a candidate instance table, but they are not decoded.~~
   **Batch 702:** these are sectors of the first city, `struct TrackNode` (`include/world.h`,
   `src/data/city_plans.c`), and the constants are their ground's slope. An object's place is in its
   `struct Entity`, one for each placement of the track (`include/entity.h`,
   `src/data/track_lists.c`).
5. ~~**Object-to-car mapping.**~~ **Resolved** for the 36 car meshes by the
   car table at `0x784888`; see section 5d. ~~Which car each record *is* by
   name~~ — **resolved too**: car *k* carries `TEXT_CARNAME<k+1>` in the
   cartridge's keyed string table, so car 0 is a Nissan Skyline, car 6 a
   Nissan 240SX and car 14 a Volkswagen Golf GTI. The eighteen entries hold
   thirteen distinct names — the count this project had already measured from
   the string pool — and the two cars EXP-0003 reached in the garage match
   their on-screen captions. ~~Still open: what the other 42 objects are.~~
   **Partly resolved**: objects **43–61 are the nineteen spoilers**, spoiler
   *n* being object 42 + *n*, confirmed by collapsing one object at a time on
   the game's SPOILER screen; the other five kinds of body part have no mesh
   and are composited into the car's atlas instead (see the
   [customisation spec](NFSU2_CUSTOMISATION.md) §2d). The remaining 23 — 28–42,
   62–67, 76 and 77 — are drawn on **none** of the four screens reachable here:
   the attract race, the garage's purchase screen and two aerodynamics
   previews. By size they group as car-sized bodies (28–36, 200–415 long),
   large props (37–42 and 62–67, up to 899 × 666 × 778), a flat
   100 × 11 × 100 square at 76 — ~~the flat shadow this project had suspected~~
   the menus' map of a track (§8ff) —
   and 18 × 97 × 75 at 77. That is a bounded negative result plus their
   measurements, not a decoded role.
6. ~~**The 8 bytes** between the object table's last record and the vertex array.~~
   **Batch 702:** there are none: the rows start at `0x367858`, without a header (§2,
   `src/data/models.c`).
7. ~~**Track and world geometry.**~~ **Decoded** — and it was not where this
   note had been looking. The scene resource table at `0x786A58` holds **five**
   records, and two of their pointers are the world: `+0x18` a **polygon
   table** of 48-byte records and `+0x14` a **vertex array** of 68-byte
   records. See section 8. ~~The 164-entry directory at `0x7867C4` is a separate
   thing and is still undecoded.~~
   **Batch 702:** it is inside `sGroupRecordLists` (`0x7867B0`, `src/data/tracks.c`): five lists for
   each of 34 track groups, the placements, the path's segments, the path, the counts and the gates
   (`src/data/track_lists.c`).

## 6b. What `0x37A93C` really is: the garage backdrop

This section has now been wrong twice, and both errors are recorded here
because the second was more persuasive than the first.

**Withdrawn reading 1 — a per-face 16-bit attribute.** The supporting
statistics (83 distinct values, 35 high bytes and 49 low bytes, a median of six
values per object, a "perfect path graph" over an 11-value alphabet) were all
computed over slices of a region that is not indexed by face.

**Withdrawn reading 2 — a table of 512 shading ramps of 128 palette indices.**
This one survived a runtime test and still fell. Drawn 128 bytes to a line, the
region really does read as flat runs with ordered two-value dithering at every
transition, really does use only 107 palette indices with under 17 per line,
and 450 of its 512 lines really do begin and end on the same index. Every one
of those numbers is true. None of them means "shading table".

**What it is.** The garage backdrop panorama: `0x37A93C`–`0x38A93C`, 65,536
bytes, **512 texel columns of 128 texels, stored column-major** — one 128-byte
group is one column of the image, top to bottom.

| Property | Value |
|---|---|
| Extent | `0x37A93C`–`0x38A93C`, 65,536 bytes, then ~527 bytes of uniform padding |
| Shape | 512 × 128, column-major; 360 of the 512 columns distinct |
| Content | the garage **ground**, seen from above: concrete with a yellow-and-black hazard-stripe bracket marking the car's platform, repeated over two 256-column halves that differ mainly by a lit patch |
| Alphabet | 107 palette indices overall, under 17 in any one column |
| Column endpoints | 450 of 512 columns begin and end on the same index — the panorama is unlit at top and bottom |
| Pointed to by | the scene resource record at `0x786A58`, field `+0x50` |

**The experiment that settled it.** Write a 64-value ramp into one 128-byte
group of a patched copy, walk to the garage, and read the displayed frame. If
the group were a row, the ramp would appear as a horizontal run. It appears as
a **two-pixel-wide vertical run**, 39 scanlines tall, with the ramp's values
increasing *downward*; the next group lands on the screen column immediately to
the left. Filling a group with one byte puts exactly that palette index on
screen, so the bytes are drawn texels and not an indirection into anything.

**Why the ramps looked so real.** Because they are real — they are the
*columns* of a photograph of a concrete floor, dithered to a 256-colour
palette. A smooth
vertical gradient read as a one-dimensional sequence is indistinguishable from
a shading ramp until you have the palette that gives it its colours.

**The palette that settled it.** The libretro core exposes only EWRAM and
IWRAM, so the garage's palette was read out of an mGBA savestate. Its offset
was not assumed: EWRAM was located inside the savestate by searching for bytes
read through the memory map, palette RAM and VRAM were derived backwards from
it, and the derivation was then **checked by rebuilding the frame the core had
displayed** — 16,320 of 16,320 pixels exact, over the 68 scanlines the saved
page still held. `probe_car_atlas_map.py frame` does this and refuses to report
offsets it could not rebuild from.

**Where it is drawn.** On the ground around the car, and only there: 10,050
of the screen's 38,400 pixels on the first garage screen, spanning the full
width and rows 72–140. Section 6c measures the mapping. Columns ~268–489
changed nothing on that screen because one view reaches only about half the
stored width.

**Why nothing in the race.** Filling the whole region leaves the attract race
byte-identical at eight sample points spanning its 3,000-frame loop. The race
does not draw the garage.

**What "row 8" was.** The earlier bisection, nine runs, landed on "row 8" and
that was read as *the surface samples row 8*. Group 8 is simply the first
backdrop column not clipped off the right edge of the screen; group 7 is
clipped, which is why it changed nothing. A bisection finds a boundary, not a
unique cause, and nothing in that run distinguished the two.

**Measured.** §6c gives the mapping from texel to pixel.

## 6c. How the backdrop reaches the screen

Every backdrop texel's destination was measured rather than inferred. Three
patched runs replace the whole image with marker images — column modulo 128,
column divided by 128, then texel-within-column — drawn from palette entries
whose colour nothing else in the garage palette shares. Each displayed pixel
then names the stored byte it read, so one capture set yields a `(u, v)` for
every pixel that reads the backdrop. `probe_car_atlas_map.py backdrop` does it.

**The mapping is a plane under exact perspective.** For each surface,

```
u = a + (b·x + c) / (y − y₀)
v = d + (e·x + f) / (y − y₀)
```

with a **horizontal vanishing line** at screen row `y₀`. Fitted:

| screen | surface | y₀ | mean \|du\| | mean \|dv\| | worst | inliers |
|---|---|---|---|---|---|---|
| garage 0 (Nissan 240SX) | the whole ground | 56.25 | 0.283 | 0.253 | 0.86 | 7,857 / 10,050 |
| garage 1 (VW Golf GTI) | right of the fold | 56.00 | 0.254 | 0.286 | 0.94 | 6,056 / 10,848 |
| garage 1 | left of the fold | 56.25 | 0.257 | 0.288 | 0.99 | 3,562 |

Errors under a third of a texel, worst case under one texel, against a texel
grid that is itself integer — the fit is at the measurement floor.

**Affine mapping is excluded.** Over exactly the same pixels, the best affine
map misses by 3.61 texels in *u* and 1.62 in *v* on the first screen (1.56 and
1.37 on the second), an order of magnitude worse. ~~Whether the engine achieves
this with perspective-correct polygon mapping or with a per-scanline ground
caster is **not** decided here: for a plane the two produce the same formula.~~
**Batch 702:** polygons. The ground is two floor sectors side by side, drawn row after row by
`Render_DrawFlat` (`src/game/render_floor.c`).

**The horizon does not move; the texture's orientation does.** `y₀` lands
within a quarter-row of 56 in all four fits, while *u*'s `x` coefficient goes
from −21.09 on the first screen to about +1.2 on the second. The camera's
height and pitch are fixed for the garage and it yaws around the car, which is
also why each screen reaches only part of the stored width: `u` 8–259 on the
first, 73–260 on the second, out of 512.

**The fold: the *v* coordinate is mirrored at texture row 8.3.** Part of the
footprint reverses *v* while continuing the same plane in *u*. One model covers
both parts:

```
v = m + |V − m|        with   V = c₀ + (c₁·x + c₂) / (y − y₀)
```

| screen | mirror row *m* | mean \|dv\| | within 1.5 texels | direct / mirrored |
|---|---|---|---|---|
| garage 0 | **8.30** | 0.359 | 8,929 / 9,002 (99.2%) | 7,846 / 1,156 |
| garage 1 | **8.35** | 0.564 | 7,639 / 7,996 (95.5%) | 6,034 / 1,962 |

Two measurements of `m` from completely different camera angles, a twentieth of
a texel apart.

**It beats the alternative on parsimony.** Two *independent* planes fitted to
the same split reach 0.275 and 0.458 texels — better by 0.08 and 0.11 — for six
parameters against four. They do not earn the two extra. The free fit also
lands close to what a mirror predicts: on the first screen the mirrored
branch's `c₂` comes out within 0.3% of `−c₂` of the direct branch, and `c₀`
within 2.6%.

**Confirmed by prediction, not by fit.** Mark texture rows 20–24 in a patched
copy, and ask the folded model — fitted *before* the run — which pixels must
change: those whose `V` lands in the stripe, and those whose `2m − V` does. The
mirrored set is the real test, since the model learned it from the other
branch:

| screen | pixels predicted mirrored | of those, changed |
|---|---|---|
| garage 0 | 170 | 156 (92%) |
| garage 1 | 182 | 160 (88%) |

The mirrored branch is predicted at least as well as the direct one, so the
far half of the footprint is the *same image read backwards*, not a second
surface that happens to anti-correlate. `probe_car_atlas_map.py backdrop
--verify-fold` performs this.

**What row 8 is.** The ground recedes, `V` falls, and it runs off the top of
the image — the far edge of the texture. ~~Rather than clamp or tile, the engine
reflects.~~
**Batch 702:** no code reflects. The two sectors meet there, and the picture's `u` is near 0 on both
sides of the joint: `flatU` runs from 16342 to 2 in the one and from 42 to 16383 in the other. The
picture (record 3 of `0x38AD44`) starts 520 bytes after `0x37A93C`, 4 x 128 + 8, so its first texel
is "row 8" here. That also is why the far edge seems to wrap.
The mirror sits at row 8.3, and the stored image accounts for it: 245
of the 512 columns open with a run of exactly **7** identical texels, and only
18 of 512 have the same byte at rows 7 and 8, so the content begins at row 7–8.
The ground's own samples bear it out — over the whole fitted surface *v* never
falls below 8. Rows 0–6 are a border this surface never reaches; the 1,048
pixels that are *not* on this plane do read them.

**Not a reflection in the floor.** The obvious rival reading for a garage is a
mirror-finish floor reflecting the scene. It is not that: the reflection here
is of a texture *coordinate*, `u` runs on unchanged across the fold, and the
mirrored band lies exactly where the plane runs past the image's edge.

**There is no second fold: the far edge wraps.** The complete addressing law
is

```
v = (m + |V − m|) mod 128          m ≈ 8.3
```

— reflect at the near edge of the image, wrap at the far one, the column being
128 bytes. Three independent readings, two of them needing no model at all:

1. **Follow a screen column toward the horizon.** On the second garage screen
   at *x* = 238 the measured *v* climbs 104, 107, 111, 116, 120, 126 — and then
   reads **3**. A second reflection would have brought it back down through
   126, 120. It wrapped.
2. **Score the pixels where the two laws disagree.** Four pixels of the ground
   plane run past the end of the column on that screen. Against their measured
   *v*, a wrap misses by **0.90** texels and a second reflection by **122.90**.
3. **Mark both ends of the column at once.** The last seven rows in one colour,
   the first seven in another, in a single patched copy. Both bands appear, and
   they **touch** — in 8 of 8 screen columns on the first garage screen and 50
   of 50 on the second, never apart. A reflection about row 8.3 cannot produce
   a row below 8, so one pixel showing the start of the column would be enough;
   there are 40 and 54.

So the near edge and the far edge behave *differently*, which is worth saying
plainly: the symmetry one expects of a wrap mode is not there. An
implementation that reflects a signed coordinate and then masks the byte offset
into the column to seven bits reproduces both halves, but no instruction
sequence is claimed here.

**How much one plane and one law explain, and what the rest is.** Of the whole
backdrop footprint: 88.8% on the first garage screen, 70.4% on the second,
79.4% on the third, at a tolerance of 1.5 texels. The rest is **not another
surface**. It is the same plane where the mapping's own step is large: near the
vanishing line one screen pixel can advance many texels, and a model right to a
fraction of a step then misses by several texels while being geometrically
correct.

Grouping every measured pixel by that step settles it:

| texels moved per screen pixel | garage 0 | garage 2 | garage 1 |
|---|---|---|---|
| under 1 | 0 of 4,744 | 0 of 4,836 | 210 of 4,611 |
| 1 – 2 | 0 of 2,725 | 0 of 2,681 | 514 of 2,261 |
| 2 – 4 | 333 of 1,298 | 792 of 1,336 | 794 of 1,930 |
| 4 – 8 | 470 of 965 | 922 of 933 | 1,091 of 1,440 |
| over 8 | 318 of 318 | 374 of 374 | 597 of 606 |

On two of the three screens **every single pixel** whose step is under two
texels is claimed, and every pixel whose step is over eight is not. Expressed
against the step rather than against the texel grid, the residual is 0.42, 0.48
and 0.59 of one step at the median, and 92.9%, 91.8% and 74.2% of pixels fall
within one step. Loosening the tolerance from 1.5 to 6 texels takes the
unexplained share to 3.1%, 4.3% and 3.8%.

**The surface is not tessellated.** The signed residual drawn over the screen
is a smooth left-right dipole fading toward the bottom, with no straight edges
and no blocks — which is what a mesh of quads each carrying its own
interpolation would leave. Sweeping seed boxes over each screen and peeling
surfaces one at a time finds exactly **one**: 92.0%, 90.3% and 80.8%. The extra
surfaces a peel proposes come back with the first one's coefficients negated —
the mirrored branch re-found, not new geometry.

**The one exception, stated.** On the second garage screen 724 pixels (6.7%)
miss while stepping under two texels, in a block at *x* 0–160, *y* 96–139.
Fitted on their own they give a plane with vanishing row 54.75 against 56.00
for the rest — the same horizon, and `u` and `v` coefficients of the same shape
and sign. So it is the same surface under a slightly different best fit: a
systematic drift of up to about three texels across the screen that one global
projective map cannot absorb. Fixed-precision interpolation in the renderer
would produce exactly this, but that is a reading of the shape, not a decoded
routine.

~~**Still open.** Which of perspective-correct mapping and ground casting the
engine uses, which a plane cannot decide. And the source of the sub-step drift:
the shape fits fixed-precision interpolation, but no routine has been read.~~
**Batch 702:** both answered by `src/game/render_floor.c` and `render_clip.c`. The ground is
polygons; the texture's place is worked out with perspective every 16 texels of a row and drawn
evenly between, in whole numbers, which gives the drift. A model of these rules gives 1,012 garage
pages to the byte ([engine doc](../docs/NFSU2_ENGINE.md), "The pixels of the garage").
Nothing here is a claim about the race, which does
not draw this image at all.

## 8. World scenes: sectors and their boundary edges

Five scenes, read from the resource table at `0x786A58` (stride `0x68`). The
two pointers that change from scene to scene are the geometry; everything else
in the record is shared, including the vehicle bank and the asset directory.

| scene | sector table | boundary array | sectors | boundary edges |
|---|---|---|---|---|
| 0 | `0x065D0CC` | `0x0663D2C` | 578 | 2,503 |
| 1 | `0x068D608` | `0x0692048` | 396 | 1,686 |
| 2 | `0x06AE020` | `0x06B2310` | **357** | 1,519 |
| 3 | `0x06CB68C` | `0x06CE3BC` | 241 | 1,002 |
| 4 | `0x06DEDF4` | `0x06DEE84` | 3 | 12 |

**The sector record, 48 bytes.**

| offset | type | meaning |
|---|---|---|
| `+0x00` | u16 | first boundary edge, **cumulative** |
| `+0x02` | u16 | corner count, 3 to 16 |
| `+0x04` | u16 | the **ceiling's texture**, 0 for open sky | §8g |
| `+0x08` | u16 | the **floor's texture**, an index into the directory at `0x65A584` |
| `+0x0E` | u16 | the record's own index |
| `+0x14` | 6 × s16 | a 2 × 3 matrix in Q12 (4096 = 1.0) |
| `+0x26` | s16 | y |
| `+0x28` | s32 | world x |
| `+0x2C` | s32 | world z |

`first[k] + count[k] == first[k+1]` holds across **every** polygon of all five
scenes — the same cumulative-count pattern the vehicle bank uses, and the thing
that pins the pairing between the two blocks. The record is also self-numbered
at `+0x0E`, so the indexing is checked rather than assumed.

**The 68-byte record is one boundary *edge*, not a free vertex.** It begins
with that edge's start point, and everything after describes the edge itself:
its own outward normal, the sector on the far side of it, the floor texture at
that corner, and the wall standing on it. This supersedes the wording above:
what section 8b calls a sector is the polygon, and its "vertices" are its
boundary edges, taken in order. The arithmetic still proves the stride: each
scene's boundary block divides by 68 to the byte against the total the sector
table demands — 170,204 bytes for 2,503 edges, 114,648 for 1,686, 103,292 for
1,519.

**Confirmed against the running game.**

- Zeroing scene 2's polygon table changes the attract race; zeroing each of the
  other four scenes' tables leaves it **byte-identical**. Scene 2 is the track
  the demo drives.
- Zeroing scene 2's vertex block changes it too, and the half from `0x6BA000`
  is the half that matters at that frame.
- Zeroing **polygon 140 alone** changes the frame; polygons 139 and 141 alone
  do not. It is a quad spanning x 86,457–88,704 and z −31,804…−23,964.

**Drawn from above it is a city** — streets, junctions, a roundabout and a long
freeway. That picture is the check worth most per minute spent, and
`scripts/extract_track.py` writes one per scene beside a GLB.

**Limits.** One scene is tied to one screen; the other four are read from the
same table but never observed.

## 8b. The other 60 bytes: a sector-and-portal world

The 68-byte record is a boundary edge. Read that way, the fields fall out.

| offset | type | meaning | how it was established |
|---|---|---|---|
| `+0x00` | s32 | world **x** of this edge's start corner | the map draws a city |
| `+0x04` | s32 | world **z** of the same corner | the same |
| `+0x08` | 2 × s16 | the wall's top and bottom at ~~the **far**~~ **this** corner, `wallHeight` and `wallBottom` (batch 702) | §8l, zeroed in the running game; the ends from `Render_ClipSectorWalls` (`src/game/render_clip.c`) and `src/game/asm/render_emit_wall.s` |
| `+0x0C` | 2 × s16 | the same at ~~**this**~~ the **next** corner, `nextHeight` and `nextBottom` (batch 702); equal to `+0x08` on 92.3%, the rest sloped | §8l, the same way |
| `+0x1C` | s32 | the **far end** of what `+0x18` starts, behind a gate open on 9 edges; identical to it on all 6,722 | §8o, from the code; the game cannot confirm it |
| `+0x10`, `+0x14` | ~~2 × s16 each~~ s32 each | ~~a further pair, zero on all but a handful~~ the picture's **v** at the wall's top, at this end and at the far one; not 0 on 63 edges each (batch 702) | read: 0xFF changes the race; `src/game/render_clip.c` |
| `+0x18` | s32 | ~~scales the wall's page **up** the wall; not a span, unit unknown~~ how much of the page runs down the wall, 128 to the texel (§8cb) | §8k, in the running game |
| `+0x1C` | s32 | a byte-identical copy of `+0x18` | **inert** on screen |
| `+0x20` | s32 | floor texture **u**, 16384 to the tile | affine in world (x, z) |
| `+0x24` | s32 | floor texture **v**, same units | the same |
| `+0x28` | u16 | ~~a bit field, zero on 98%~~ the wall's first column of its page, `wallU`; not 0 on 207 edges (batch 702) | read; `src/game/render_clip.c` |
| `+0x2A` | u16 | a reference, 0xFFFF for none; twenty edges of scene 0 carry 0-19, a moving part's number: `struct TrackEdge` (batch 702) | §8h |
| `+0x2C` | u16 | the **wall's texture**, 0 for no wall | re-clads the city; see §8d |
| `+0x2E` | u8 | ~~an edge kind~~ flags: bit 0, an opening, no wall drawn; bit 1, the picture reversed **and the wall seen from outside its sector** (batch 717). Value 1 is a portal on 99.5%, 2 is solid on 94.3% | §8f, §8fd, §8fg |
| `+0x2F` | u8 | flags; **bit 1, mirrored by bit 2, marks an open portal**; bit 5, the wall seen from its two sides (batch 717) | §8f, §8fg |
| `+0x30` | u16 | **the sector across this edge**, 0xFFFF = solid | 99.4–100% really share that edge |
| `+0x32` | u16 | ~~the same index again~~ the same but on 39 edges, where it is another sector of a chain (`include/world.h`) | read |
| `+0x34` | 2 × s16 | **the edge's outward normal**, unit in Q12 | 100% in all five scenes |
| `+0x38` | s16 | the **floor height** at this corner | read |
| `+0x3A` | s16 | the sector's **ceiling** height | flat in the sector, above the floor; §8e |
| `+0x3C` | 4 × u8 | always 0x08 or 0x04; no code reads it | **inert** at 0x00, 0x04 and 0xFF |
| `+0x40` | s16 | ~~scales it **across** the wall; the same limits~~ how much of the page runs across the wall, 256 to the whole page (batch 702) | §8k, the same way |
| `+0x42` | s16 | 256 on most records, `+0x18` over 64; no code reads it | **inert** on screen |

**The normal is exact.** For every edge, take the direction to the next corner
and rotate it clockwise in (x, z) — that is, `(dx, dz) → (dz, −dx)`. It matches
the pair at `+0x34` to within a thousandth on **100.0% of the edges of all five
scenes**, 6,722 of them, and the pair's length is 4096 ± 24 on 6,719. There is
no fitting and no tolerance to tune here: the law either holds or it does not.

**The neighbour is a portal.** `+0x30` names another sector, or 0xFFFF for a
solid wall. It is not merely a number in range: the sector it names carries
that very edge, by coordinates, on **99.4% to 100%** of the edges that name
one, and points back on 96.8% to 99.6%. That is a Doom-style sector graph.
Drawing solid edges white and portals blue (`scene2_sectors.png`) shows it at a
glance — the white lines close the kerbs of every street and the blue ones are
the internal cuts between adjacent sectors, radiating around the roundabout.

**The floor texture is a plane.** Fitting `u = a·x + b·z + c` by least squares
over each sector's corners, the worst corner is wrong by under 1/1024 of a tile
on 85–91% of sectors (median 1.1 to 2.5 units out of 16,384). A flat floor
textured by projection, which is what a sector floor is.

**What the renderer actually reads.** Overwriting one field of all 1,519
boundary records of scene 2 and photographing the same frame, every offset
changes the attract race except `+0x1C`, `+0x3C`–`+0x3F` and `+0x42` — **ten**
bytes, still identical at frames 0, 180, 420, 600 and 900. `+0x3A` was in that
list until section 8e read it as the sector's ceiling; it is identical at those
moments too, which says what is drawn rather than what the field is.

That last clause is the point. At frame 0 alone, the **x** half of the normal
also looked inert; at frames 180 and 420 it changes the picture. A negative
bounded to one frame is worth nothing, and this sweep was re-run at three.

**The accounting.** Of the 60 bytes past x and z: **35** are named above with
measured evidence (u, v, the neighbour twice, the normal, the floor height, the
wall's texture from section 8d, the ceiling from section 8e, the flag byte, the
edge kind and the reference from section 8f, the wall's two texture coordinates
from section 8k and its near end from section 8l), **10** moved nothing on screen at
five moments -- `+0x1C` among them, and section 8o now says why rather than
promoting it -- ~~and the remaining **15** are read by the renderer but only
characterised, not named --
`+0x10`, `+0x14` and `+0x28`, four readings of which section 8f tests and
refutes. `+0x10` and `+0x14` are now known to be read and to change nothing on
a wall at four forced values (section 8o).~~
**Batch 702:** all are named now: `struct TrackPoint`, `include/world.h`. `+0x10` is the picture's
place at the wall's top, and is used on every wall (§8o).

**Limits.** No ceiling is decoded, so nothing is exported above the walls. A
wall is exported only on an edge with no neighbour. Heights are taken to grow
downward, which the ordering of `+0x08` against `+0x38` supports but no screen
measurement confirms. The u and v are decoded and the page they address is now
named -- see section 8c -- ~~but the mapping from the one to the other is not.~~
**Batch 702:** the mapping is 16,384 units to one pass of the page, on each axis
(`src/game/render_floor.c`; texture spec §3e).

## 8c. Which image a floor samples

The sector record's `+0x08` is the floor's texture: an index into the 194-entry
directory at `0x65A584`, which the
[texture format](NFSU2_TEXTURE_FORMAT.md) section 3d decodes.

**It is in range on every sector of every scene** -- 578, 396, 357, 241 and 3 --
and that is not the weak kind of "in range". Scene 4 has a directory of its own
with **five** records, and its three sectors never name anything above 3. A
field that happened to be a small number would not track the size of each
scene's own table.

**The map says what it is.** Filling every sector with a colour for the value
of `+0x08` draws a material map of the city: one value on every carriageway and
every junction arm, another on the little squares at the junction centres,
others on the plazas, on the roundabout's ring and on its island, and the long
freeway in the carriageway's colour from end to end. `scene2_materials.png`,
beside the other maps. A number merely sitting in range does not paint roads.

**And the game agrees, twice.**

- Zeroing `+0x08` in all 357 sectors of scene 2 changes the attract race.
  Zeroing `+0x04` the same way leaves it **byte-identical at frames 0, 180 and
  420** -- which says only that no ceiling was in shot at those moments, as
  section 8g later showed by setting it to a page instead of to zero.
- Zeroing **one field of one record** -- the `+0x08` offset of directory entry
  10, which is what the street sectors name -- garbles the street surface and
  leaves the buildings, the pavement, the sky and the car untouched.
  `patch_race60_floortex_entry10_offset.png` against its baseline.

~~Entry 10 is `512x128` at `0x3A0000`:~~
**Batch 702:** entry 10 is **128 texels wide and 512 rows high**, at `0x39B308` (the base is §8bo's;
`widthShift` 7 and `textureHeight` 9, `struct PictureEntry`):
a kerbed carriageway with a dashed kerb
line and a white centre line. Entry 11, which the roundabout and the plazas
name, is `512x512` at `0x3B0000`: a circular carriageway.

**Where the page lands on the floor** is section 3e of the
[texture format](NFSU2_TEXTURE_FORMAT.md): ~~texel column is `u * width / 16383`
and texel row is `v * height / 16383`, with 16383 one pass over the page.~~
**Batch 702:** the renderer counts **16,384** to a pass: `(flatU << widthShift) >> 7`, then `>> 15`
for the texel (`src/game/render_clip.c`, `render_floor.c`). The width is `+0x0C` of the entry and
the height `+0x0E`. The data's spans are multiples of 16,383, one short.
`extract_track.py` writes the city textured that way, and
`nfsu2_sceneN_floors.glb` carries the floors with those coordinates.

**Limits.** The directory is shared by scenes 0-3, and the blob base was swept
for one page of one scene. ~~Indices 190 and above address bytes past the blob,
inside the scene tables, so the handful of sectors that name them are not
explained.~~
**Batch 702:** they are pictures like the others. With §8bo's base the four lie from `0x647B44` to
`0x659B84`, where the palettes start: a white square, two ceilings with lamps and a yellow grid on
the road (`src/data/city_pictures.s`).
The index at `+0x04` is the ceiling's texture; section 8g
has the test.


## 8d. Which image a wall wears

The boundary record's `+0x2C` is the wall's texture: an index into the same
194-entry directory the floor's index uses, and **0 means no wall at all**.

**The game said so twice, in one picture each.**

- Set `+0x2C` to 0 in all 1,519 boundary records of scene 2 and **every
  building leaves the frame**. The car, the road and the sky stay; the city is
  gone.
- Set them all to one page instead -- a single byte, since every index fits in
  the low half -- and the whole city is clad in that one facade, block after
  block, with the geometry untouched. Page 43 gives a pale ribbed wall, page 27
  a dark one topped with foliage. `patch_race60_wall_all_43.png` and
  `patch_race60_wall_all_27.png`.

Those two runs are the strongest evidence in this project: not "the frame
changed" but "the frame changed into the thing the reading predicts". The
zeroed run's camera has moved, as it always does when a patch reaches data the
game's logic reads; what it shows is that no building stands anywhere. The
cladding runs keep the camera, so those are a true before-and-after.
`experiments/EXP-0003/screenshots/wall_index_evidence.png` has all four.

~~**A wall stands where the index is non-zero, not where the edge is solid.**~~ In
scene 2, 582 of the 831 solid edges name a page and 249 name none, and 283 of
the portal edges name one -- the step between two floors that meet at a portal.
`extract_track.py` exports those as two primitives, `nfsu2_track_wall` for the
solid edges and `nfsu2_track_portal_step` for the portals, so the newer claim
stays separable from the older one.

**Batch 705:** a side that names a page can still be an opening. Bit 0 of `+0x2E` says so, and the renderer then
draws nothing (`WALL_SOLID`, `src/game/render_walls.c`): 681 of the 4,184 sides that name a page, 677 of them on the
next sector. What the table below counts is pages named, not walls drawn (§8fd).

| scene | solid with a wall | solid with none | portal with a wall |
|---|---|---|---|
| 0 | 1,131 | 401 | 530 |
| 1 | 679 | 283 | 386 |
| 2 | 582 | 249 | 283 |
| 3 | 369 | 145 | 220 |

**Where the wall's texture coordinates are: `+0x18` and `+0x40`, one per
direction.** Section 8k proves it in the running game and gives the one law
either of them obeys.

**A correction to what this section used to say.** It used to record that no
field places the wall, on the strength of four measurements. Those measurements
are still true, and three of them were tested *with the two axes swapped*:

- The edge's length is a whole multiple of `+0x18` on 0.0-0.7%. True, and
  beside the point: `+0x18` runs **up** the wall, not along it.
- The wall's height is a whole multiple of `+0x40` on 20-32%, with the ratios
  clustering on 1.75. True, and the same mistake in the other direction --
  that clustering is the quantisation artefact section 8m of the protocol
  takes apart. `+0x40` runs **across**.
- No field's corner-to-corner step is proportional to the edge's length on more
  than 8%. True, and it refutes only the idea that a *corner carries a
  coordinate*. Neither of these two does: they are per-edge, one scale each.
- The square-texel guess giving 28% stands as written and is still refuted.

The lesson is in `docs/knowledge/SECTOR_PORTAL_WORLDS.md`: a refutation is only
as wide as the relation it tested, and "no field places the wall" was wider
than the evidence. What was actually refuted is that any field is a *whole
multiple* of a length -- and neither of the two real ones is.

## 8e. The ceiling, and what it is not

The ceiling was sitting in the inert column. `+0x3A`, two bytes this project
had listed as moving nothing on screen, is a **per-sector ceiling height**.

| what a ceiling must be | what `+0x3A` is |
|---|---|
| flat within the sector | the same at every corner of the ring on **88-97%** of sectors, against 37-53% for the wall's own top at `+0x08` |
| above the floor | numerically above it on **96-99%** of corners |
| able to step at a portal | differs across the portal on **9-24%** of the portal corners matched in both rings, the same on the rest |
| a designer's quantity, not noise | a multiple of **224** on 92-97% of the city's corners, out of a list of ten to seventeen values per scene |

The standard storey is **896 above the floor**, four times 224, and it is the
headroom of 207 of scene 2's 357 sectors; 448 is the next most common, then
1,344. The garage, scene 4, uses multiples of 64 instead and stands at 512.

About half the walls stop exactly there -- the wall's top at `+0x08` equals the
ceiling on 49-63% of corners -- so the sector is closed at the top by its own
walls as often as not.

`extract_track.py` now decodes it, counts those figures into the manifest,
draws `sceneN_headroom.png` and puts the lid in the GLB as its own primitive,
`nfsu2_track_ceiling`, which a viewer can hide.

**What it is not.**

- **Nothing shows it drawn.** Overwriting it leaves the attract race
  byte-identical at frames 0, 60, 180, 300 and 420, and so does setting the
  ceiling level with the floor, which would slice the view if a ceiling plane
  were being rasterised. The height is in the data and well formed; no screen
  has shown a ceiling surface.
- ~~**The sector's `+0x04` is not the ceiling's texture.**~~ It is; section 8g
  has the runtime test and the correction. The headroom argument here ran the
  wrong way round -- a covered place has a lower ceiling, so less headroom
  argues for a roof.

**The inert column is now ten bytes**, not twelve: `+0x1C`, `+0x3C`-`+0x3F` and
`+0x42`, still identical at frames 0, 180, 420, 600 and 900. (Section 8o explains `+0x1C`
rather than moving it: the renderer reads it as the far end of what `+0x18`
starts, behind a flag bit set on 9 of 6,722 edges, so it is inert for a
reason.) `+0x3A` leaves it
for the named column, which makes the accounting 22 named, 10 inert and 28 read
but unnamed at this point in the story. Section 8k later moves `+0x18` and
`+0x40` across, and section 8l `+0x0C`, for a final 35 named, 10 inert and 15
unnamed.

**A limit on the instrument, found on the way.** Past about 420 frames the
attract race stops being a usable measurement: the baseline repeats the same
frame for several frames at a time, and two unrelated patches -- the ceiling
column and the sector's `+0x04` -- produce *byte-identical* "changed" frames.
A difference that two different causes produce identically is not evidence
about either. The apparent reads at 600, 900 and 1,200 frames are therefore not
counted here, and every claim above is bounded to the five moments where the
instrument is sound. EXP-0003 part twelve has the figures.

## 8f. The flag byte, the reference, and four readings that failed

Of the bytes the renderer reads without a name, three gave something.

**`+0x2F` bit 1 marks an open portal, and bit 2 always mirrors it.** The two
bits agree on all 6,710 edges of the four city scenes, and the figures are
two-sided and exact:

- the bit is set on **1,843** edges and **not one of them is solid** -- 0 of
  1,843, across all five scenes;
- of the **1,028** portal edges that do *not* carry it, **1,028 name a wall** --
  every single one.

So the bit says "this portal is open, nothing stands here", and its absence on
a portal is what a wall hangs from. A portal that carries the bit names a wall
only 21% of the time; one that does not, always. No tolerance is tuned here:
both counts are 0 and 100%.

~~**`+0x2E` is an edge kind, not yet named.**~~ Flags: bit 0, no wall is drawn; bit 1, the picture reversed; bit 7,
`+0x30` and `+0x32` name two sectors (`include/world.h`, `src/game/render_walls.c`; batch 705). Value 1 is a portal on 99.5% of its
2,099 edges, value 2 is solid on 94.3% of its 741, and value 0, the commonest at
3,859, is 81% solid. It tracks solidity without being determined by it, which is
as far as the data takes it.

**`+0x2A` is a reference with `0xFFFF` for none**, and it is used almost
nowhere: **twenty** edges of the 6,710, all of them in scene 0, carrying
**0 to 19 in order**, and sitting in two tight clusters of adjoining sectors --
sectors 112-114 around (52,000, -18,500) and 304/305/309/310/343/344 around
(43,000, 40,000). ~~Whatever list it indexes has twenty entries and has not been
located.~~
**Batch 702:** the list is in RAM, `World.edges`, made when a track is loaded; §8h.
The race scenes have none, which is why the field looked like a
constant `0xFFFF` until the exceptions were counted.

### Four readings that failed

Each of these is the obvious guess, and each is refuted with its figure, so the
next attempt starts after them rather than before.

| reading | test | result |
|---|---|---|
| `+0x0C` is the **neighbour's** wall span, not a copy of this edge's | compare against both at a shared portal corner | the edge's own on 92-96%, the neighbour's on 41-44%. Still true, and the conclusion drawn from it -- that it is a copy -- is corrected in §8l: it is the wall's end at ~~this corner~~ the next corner (batch 702) |
| `+0x18` is the wall's **horizontal texture coordinate** | its step from corner to corner should be a whole pass of 16,383, as the floor's is | **0.0%** of 4,422 non-zero steps |
| `+0x10`/`+0x14` are the **upper wall** drawn where two ceilings differ | they should be non-zero exactly where the ceiling steps | non-zero on 2 to 22 edges per scene; of scene 0's 22, fourteen are solid and five are portals that step |
| `+0x40` measures the **wall's height** | the ratio to the height looked like seven over a small integer on 77.5% | an artefact: wall heights are a multiple of 224 on 83.0% and `+0x40` of 32 on 92.6%, both together on 76.4%, which forces exactly that pattern |

That last one is worth keeping as a method, not just a result. **Before reading
a ratio between two quantised fields as a law, check what the quantisations
alone would produce.** Here they produce the whole effect.

### Why the flag bit has no screen test

Overwriting `+0x2F` does change the attract race, but two different fills --
`0x17`, which sets the bit everywhere, and `0x11`, which clears it everywhere --
produce **byte-identical** frames. By the rule from part twelve, a difference
two unrelated causes produce identically is not evidence about either, so the
bit's reading rests on the counts above and not on a picture.

## 8g. The ceiling's texture, and a correction

The sector record's `+0x04` is the **ceiling's texture**, and `0` means open
sky. Section 8e said it was not, and section 8e was wrong.

**How the game says so.** Set every sector's `+0x04` to one page -- a single
byte, since every index fits in the low half -- and photograph frame 60. Do it
three times, with pages 10, 50 and 15. The three frames differ from each other
in **694, 706 and 716 pixels**, and every one of those pixels is in **rows
24-52** of a viewport that runs from row 24 to row 137. The ground is identical
across the three. The buildings are identical. The car is identical. Only the
top fifth of the screen moves, which is where a surface overhead lands.

Repeat at frame 180: 104 pixels, rows 24-51. The signature holds.

`screenshots/ceiling_texture_band.png` puts the three side by side, and
`ceiling_texture_mask.png` is the difference between two of them over the whole
frame -- a wedge at the top and nothing else.

**What it names.** Of the 194 directory records, the ones a ceiling picks are
kind 0 -- the same row-major family the floors use -- and mostly 64x64. ~~Three
scenes name a kind-2 page once or twice each, which is not explained.~~
**Batch 702:** two scenes do, on six sectors: 106, 107, 255 and 369 of scene 1, 5 and 7 of scene 3.
The renderer looks at no kind: such a page is read as plain rows, its table of lines ignored
(`src/game/render_box.c`).

| scene | sectors | with a ceiling | open sky |
|---|---|---|---|
| 0 | 578 | 90 | 488 |
| 1 | 396 | 17 | 379 |
| 2 | 357 | **31** | 326 |
| 3 | 241 | 27 | 214 |
| 4, the garage | 3 | 1 | 2 |

So the city is open above almost everywhere, which is why the ceiling surface
had never been caught: in scene 2 it exists over 31 sectors of 357, and none of
them was in shot at the moments tested.

**The sector record is now the whole quartet.** A sector in this engine carries
exactly what a Doom sector carries:

| | height | texture |
|---|---|---|
| floor | boundary `+0x38`, per corner | sector `+0x08` |
| ceiling | boundary `+0x3A`, per corner | sector `+0x04`, 0 for open sky |

**The correction, plainly.** Section 8e ruled `+0x04` out as the ceiling's
texture on two grounds. The first was that the sectors naming one are small
isolated patches rather than covered areas -- true, and exactly what a city with
a handful of covered spots looks like. The second was that those sectors have
*less* headroom than the rest, median -476 to -784 against -896, which was read
as evidence against a roof. It is evidence **for** one: a covered place has a
lower ceiling. The inference was backwards, and the runtime test that settles it
is the one above.

**Limits.** ~~The ceiling's own texture coordinates are not measured. The export
maps it with the corner's `+0x20`/`+0x24`, which is the floor's mapping and an
assumption. Where a ceiling names a kind-2 page -- five sectors across scenes 1
and 3 -- nothing says how a column-major page lies on a horizontal surface.~~
**Batch 717:** right for `u` and `v`, not for the scale. The places are scaled by the size of the **floor's** page, so
83 ceilings whose page has another size show it larger or smaller (§8fg).
**Batch 702:** the assumption was right. `Render_DrawBox` draws the floor's own points again at the
ceiling's height, with the same u and v (`src/game/render_box.c`). On 30 tracks 1,202 ceilings were
compared with the game's pages, no byte apart ([engine doc](../docs/NFSU2_ENGINE.md), "The pixels of
the track"). Whether one of the six sectors above was among them was not looked at.

## 8h. The twenty, and where the list is not

`+0x2A` carries `0xFFFF` on 6,702 of the 6,722 boundary edges. Twenty carry
**0 to 19, in order, all in scene 0**, and they are not scattered: they are two
closed arrangements.

| value | sector | the edge runs | across to | wall |
|---|---|---|---|---|
| 0 | 112 | (53312, -19488) - (53312, -21276) | solid | 41 |
| 1 | 112 | (51968, -19491) - (53312, -19488) | 113 | none |
| 2 | 113 | the same line, from the other side | 112 | 35 |
| 3 | 113 | (51968, -17699) - (53312, -17696) | 114 | 35 |
| 4 | 114 | the same line, from the other side | 113 | 27 |
| 5 | 114 | (51968, -17699) - (51968, -11424) | solid | 27 |

Six values for a **corridor of three sectors**, with each internal portal
numbered from both sides and a solid edge capping each end. The other fourteen
do the same for a ring of six -- sectors 304, 305, 309, 310, 343 and 344 around
(43,000, 39,000), where 343 and 344 form a long central strip and the other four
sit at its ends. Every one of the twenty has floor 0 and ceiling -896.

**One flag goes with them.** Bit 6 of `+0x2F` is set on exactly **six** of the
6,722 edges of the five scenes, and **every one of those six is among the
twenty** -- values 2, 3, 14, 16, 17 and 18, which are the inner faces of the two
arrangements. ~~A containment with no exceptions, on counts that small, is worth
recording even though six is too few to name the bit from.~~
**Batch 702:** the bit is `WALL_LOW` (`0x4000`, `include/track.h`): a wall that stops what is above
its top (`src/game/collisions.c`).

**Where the list is not.** The twenty index something with twenty entries, and
this is where it is not:

- **Not keyed by position.** None of the twenty edges' start points appears
  anywhere in the cartridge outside the boundary array -- 0 of 20, searched as
  an (x, z) pair of s32 over all 8 MiB.
- **Not keyed by edge index.** No run of three of their edge indices as u16
  appears anywhere -- 0 of 18 possible runs, and 0 of 17 for runs of four.
- **Not a self-numbered table of twenty.** Scanning every stride from 2 to 0x68
  for a u16 column counting 0..19, the only hits in the ROM are the tracks' gate
  tables of section 8i, and those count on past twenty.
- **Not reachable from the scene record.** Scene 0's resource record is
  identical to scenes 1 to 3 except for the two geometry pointers, so a
  per-scene list of twenty is not hanging off it.

~~And no screen can help: scene 0 is not the attract race, which draws scene 2, so
nothing in this project's runtime harness has ever rendered these sectors.~~
**Batch 702:** the list is not in the cartridge, which is why no search found it. `World_Load`
allocates it, 32 bytes a record (`struct TrackEdge`, `src/game/track_tables.c`). The twenty are
**moving parts**, raised and lowered by `src/game/track_platforms.c`: 0 to 5 in the financial
district, 6 to 19 at the city hall, with one routine for each way of driving
(`src/data/track_motion.c`).

## 8i. The track gates

Hunting the twenty turned up something else. The 164-entry directory at
`0x7867C4` is **32 groups of five pointers**, one group per track, and the
**fifth** pointer of each group is that track's **gate table**: 24-byte records,
self-numbered, holding a line drawn across the carriageway and the direction you
cross it in.

| offset | type | meaning |
|---|---|---|
| `+0x00`, `+0x04` | s32 | one end of the line, in world x and z |
| `+0x08`, `+0x0C` | s32 | the other end |
| `+0x10` | 2 x s16 | the direction of travel, a **Q12 unit vector** |
| `+0x14` | u16 | the record's own index |
| `+0x16` | u16 | a reference, `0xFFFF` for none |

**Three laws, and each of them is exact.** Over all **846** gates of all 32
tracks:

- the pair at `+0x10` has length 4096 within 24 -- **846 of 846**;
- it is perpendicular to the line -- **846 of 846**;
- it is that line rotated the *same* way every time -- **846 of 846**, with none
  the other way.

That is the same shape as the boundary edge's own normal law: either a hundred
per cent or the wrong field.

The tables hold **11 to 39 gates each**, median 29, and the record count is read
from where the self-numbering stops rather than assumed.

**And the gates have a reference of their own.** `+0x16` is `0xFFFF` on all but
**54** of the 846, spread over 18 of the 32 tracks, always an *even* number per
track -- two, four or six -- with values from 18 to 68. Not one of them is an
index into its own track's gates, so it points outside the table. Even counts
and a null make it look like a pairing of some sort; nothing here says of what.
It is the second field in this cartridge with exactly that shape, the first
being the boundary edge's `+0x2A` of section 8h.

**Corrected in batch 603 of the decompilation log.** The 846 above are the first
of two lists: after the lap's gates the table goes on with those of the way that
takes every shortcut, 1,683 gates in all, and `+0x16` names a gate of the other
list where the two ways part or meet. `+0x14` is the gate's point of the path,
which is the record's own index in the first list only. After the last gate the
four ends are `0x7FFFFFFF`; the eight bytes that follow them are what the
authors' tool still had in memory from the tracks before.

**Drawn, they are the races.** `track_gates.png` puts every gate's line in
yellow and joins each gate's middle to the next in blue. The blue lines close
into circuits through the city, and one track is a single long straight crossed
by forty gates -- the sprint. It is the only picture this project has of these
tracks, since the geometry the other four pointers of each group address is
still not decoded.

**Limits.** Only the fifth pointer of each group is read; the other four, which
address `0x6DF258`-`0x73AFE8`, are not. Nothing here is confirmed on screen:
the attract race draws scene 2, and these tracks have never been rendered by
this project's harness. The reading of a gate as a checkpoint is an
interpretation of its shape and its ordering, not a measurement.

## 8j. The other four pointers of a track group

Section 8i read the fifth pointer of each group of five. The other four are a
header and three tables, and the header is what ties the whole thing together.

### The header, and what a track is

The fourth pointer of a group is sixteen bytes in front of the first, and it is
eight halfwords:

| halfword | meaning |
|---|---|
| 0 | the **sector count** of the scene this track is laid out on |
| 1 | that scene's **boundary edge count** |
| 2 | how many records the first block holds |
| 3 | **194**, the texture directory's record count, on all 32 |
| 4 | how many records the second block holds |
| 5 | how many the third holds |
| 6 | a **route number** |
| 7 | zero |

The first two are not a coincidence: `578 2503` is scene 0's sector and edge
count to the record, `396 1686` is scene 1's, `357 1519` scene 2's and
`241 1002` scene 3's. **So the five world scenes are the cities and the 32
entries are routes through them**: ten tracks on scene 0, eight on scene 1,
eight on scene 2 and six on scene 3. The pair (scene, route number) is unique
across all 32.

That answers what the 164-entry directory is for. It is not a second world; it
is the race list, laid over the world sections 8 and 8b already decode.

### The three tables

Every one of the 32 groups has its block sizes equal to its header's counts
times a fixed stride -- 32 of 32 for each of the three -- which is what pins
the strides.

**The first block: placements, 164 bytes each.** 876 of them across the 32
tracks, 11 to 47 per track. Each is **self-numbered** at `+0x00` -- 876 of 876
-- and carries a world position at `+0x0C` and `+0x14` as a **16.16 fixed-point
pair in units of a 256th of a world unit**, the same 256 the exporter divides
heights by. All 876 land inside the world's box. Only **35 of the 164 byte
columns are ever non-zero** in the whole cartridge, so most of a record is room
the game fills in rather than data it reads -- the shape of a runtime structure
with its initial values in ROM.

**The second block: runs, 8 bytes each.** Two s32: a length and a running
start. It is the cumulative-count pattern this kit keeps meeting:
`first[k] + length[k] == first[k+1]` in **32 of 32** groups, and the last run
ends exactly at the third block's record count in **32 of 32**.

**The third block: the route, 24 bytes each.** 1,652 points over the 32 tracks,
grouped into the runs above.

| offset | type | meaning |
|---|---|---|
| `+0x00`, `+0x04` | s32 | the point, in world x and z |
| `+0x08` | s16 | **zero on all 1,652 points of all 32 tracks** |
| `+0x0A` | s16 | one Q12 scalar, a half-step -- 0, 2047, 4095, 6143, 8191, which is 0, 0.5, 1, 1.5, 2 one short -- on 1,275 of 1,652 |
| `+0x0C` | ~~s32~~ 2 × u16 | ~~a reference, -1 on 1,597 of 1,652~~ the segment and the point a car may turn into here, 0xFFFF for none (`struct PathPoint`, batch 702) |
| `+0x10` | s32 | how far the route has run since the start of its run |
| `+0x14` | u16 | ~~a value, 0 to 65535~~ the sector under the point (batch 702) |

The distance at `+0x10` is the claim worth checking, and it checks: inside a
run it steps by **exactly** the straight-line gap to the next point on 1,231 of
1,412 steps, to within one unit. The misses are where a run bends.

`track_routes.png` draws all of it -- each track's route run by run, the gates
as ticks and the placements as dots. The routes follow the streets the sector
map already drew, which is the cross-check that the header's scene link is real.

**Both readings of `+0x0A` and the misses above are settled by batch 603.**
`+0x0A` is the direction to the next point (the last point's to its segment's
first), a whole turn being 16,384, cut toward zero: exact on 1,651 of 1,652. The
distance adds the lengths up before it cuts them, and is exact on every lap. A
shortcut's starts from the lap's point before the one that branches and is
stretched to end on the lap's own distance, so that cars on both ways compare:
exact on 171 of the 241 such points, one or two units off on the others.

That scalar is **signed** -- 829 of the 1,652 points are positive, 555 negative
and 268 zero, with the half-steps running to plus or minus two -- so it is a
quantity with a side to it, a turn or an offset rather than a width.

**Limits.** ~~The 164-byte record is read for two fields of the 35 that are ever
live; the rest is uncharacterised.~~
**Batch 702:** the record is `struct Entity` (`include/entity.h`), and each of the 35 live bytes
lies in a field that it names. The pair at `+0x68` is read by nothing.
~~The scalar at the route point's `+0x0A` is
a half-step in Q12 on three quarters of the points -- the same "one short"
convention the texture repeat uses, 2047 for a half and 4095 for one -- but
what it scales is open.~~
**Batch 702:** it scales nothing: it is the direction, an angle (the note above; `struct PathPoint`,
`include/world.h`).
Nothing here is confirmed on screen: the attract race
draws scene 2 directly, not a track, so this project's harness has never
rendered one of these routes.

## 8k. The wall's texture coordinates

Two fields of the boundary record place the wall's page, one per direction, and
the game names which is which.

| offset | type | what it does |
|---|---|---|
| `+0x18` | s32 | scales the page **up** the wall |
| `+0x40` | s16 | scales it **across** the wall |

Each sets an amount of texture that belongs to the field and not to the wall,
and neither unit is decoded; the last parts of this section say what was
measured, what was refuted, and what two earlier revisions got wrong.

### How the game said so

The instrument is section 8d's cladding run with the page replaced: every edge
of scene 2 set to page 43, and page 43 itself overwritten with a checkerboard,
so the wall's own art cannot be confused with the pattern being measured. Each
variant then changes exactly one field in all 1,519 records, and the reference
is the cladding run -- not the stock game, which differs from it for a second
reason. The band measured is the left-hand facade, rows 26-61 and columns
0-109, counted as colour changes between neighbouring pixels across and up.

With 2-texel cells, zeroing one field kills one direction:

| run | `+0x18` | `+0x40` | changes across | changes up |
|---|---|---|---|---|
| reference | stock | stock | 1,363 | 1,921 |
| | 0 | stock | 1,147 | **200** |
| | 0xFFFFFFFF | stock | 1,150 | **278** |
| | stock | 0 | **351** | 1,862 |
| | stock (`+0x28` zeroed) | | 1,286 | 1,923 |

The picture says it more plainly than the counts. With `+0x18` zeroed the
facade is **pure vertical stripes** -- the page never advances going up. With
`+0x40` zeroed it is **pure horizontal bands** -- it never advances going
across. `experiments/EXP-0003/screenshots/wall_uv_evidence.png`, top row.

With 32-texel cells, where a cell stays well above one screen pixel and the
count rises with the density instead of saturating, doubling a field doubles
its own direction and leaves the other alone:

| `+0x18` | changes across | changes up | | `+0x40` | across | up |
|---|---|---|---|---|---|---|
| 0x2000 | 196 | 224 | | 0x0100 | 188 | 484 |
| 0x4000 | 200 | **400** | | 0x0200 | 236 | 623 |
| 0x8000 | 219 | **642** | | 0x0400 | **331** | 623 |

`+0x18` doubled gives 1.79x then 1.60x up the wall while across moves 1.02x and
1.09x. `+0x40` doubled gives 1.26x then 1.40x across while up moves 1.29x and
1.00x -- and those last two figures are an artefact of the statistic, not of
the field; counted properly they are 1.71x and 2.02x. The paragraph after next
says why.

### ~~The one law, and it is vertical~~ Withdrawn, and why

This section first read `+0x18` as a **span** in the floor's units -- 16384
being one pass over the page, as `REPEAT` is for a floor -- and reported that
`+0x18 x page height / 16384` is a whole number of texels on 4,118 of 4,171
walls and exactly one pass on 2,059.

**Both halves of that are withdrawn.** The arithmetic is still true; what it
was taken to mean is not.

- The unit was **imported from the floor rule, never measured on a wall**. A
  floor's 16383 was established by fitting screen pixels to texels. Nothing had
  done that for a wall.
- "Exactly one pass on 2,059" is **circular**. It says no more than "`+0x18` is
  16384 on 2,059 walls", because 16384 was assumed to be the pass. The same
  circle was in the horizontal reading, where 256 is the modal value and 256
  was assumed to be the pass.
- "A whole number of texels on 98.7%" is **near enough to free**: the values are
  multiples of large powers of two and the page sizes are powers of two, so the
  product lands on a texel whatever the unit. Dividing by 64 instead of 256
  gives 100.0%.

### What the game says instead: a scale, not a span

The test is the one the span reading never had. Force `+0x18` to a single value
on **all 1,519** boundary records of scene 2, clad every wall in the same
128x128 page and replace that page with a 64-texel checkerboard. A span would
then put **the same number of texel-bands on every wall**, since every wall
would wear the page the same number of times.

It does not. Two walls, each identified by bisection (section 8p of the
protocol, `scripts/find_wall_record.py`):

| record | length | height | bands at `+0x18` = 0x8000 | passes |
|---|---|---|---|---|
| 758 | 7,836 | 896 | 5 over 29 px | about 4.0 |
| 707 | 7,830 | 1,344 | 3 over 24 px | about 1.7 |

Same forced value, same page, near-identical lengths -- and the **shorter** wall
wears more than twice the texture. Across all 29 unclipped screen columns of
that frame the count runs from 5.8 to 9.9 passes at one value.
`experiments/EXP-0003/screenshots/wall_uv_not_a_span.png` rings the two walls.

So `+0x18` is a **rate**: it scales something the wall already has. It is not a
per-wall span, and its unit is not decoded.

### What is established

| claim | how |
|---|---|
| `+0x18` places the page **up** the wall and nothing else | zero it and the facade becomes pure vertical stripes; `+0x40` zeroed makes it pure horizontal bands |
| `+0x40` places it **across** and nothing else | the same, in the other direction |
| each is **linear in its own value** | doubling `+0x40` multiplies the across-density by 1.71 then 2.02, with the up-density flat; doubling `+0x18` does the same upward |
| neither is a per-wall span | the table above |
| `+0x10` and `+0x14` are inert here | zeroing either gives a **byte-identical** frame |

The linearity figure is worth a note of its own. Counting *every* colour change
in a band gives 1.26x and 1.40x for a doubling -- which is what this spec
reported first. Counting only the boundaries **between the two ruler colours,
inside wall pixels**, gives 1.71x and 2.02x. The first measure was counting the
walls' silhouettes against the sky as well as the texture, and silhouettes do
not move when a texture scale does. Same runs, same frames, a better statistic.

### What the ramp measured

The experiment the last revision called for was built and run. `--bitplane` in
`probe_car_atlas_map.py` writes one bit plane of a ramp over a texture page --
texel value = MARK where bit *k* of the row (or column) is set, GROUND where it
is clear -- in the page's own column-major order. Seven runs name the texel
every pixel sampled, exactly, because a ramp is read **at a point**: the colour
of one pixel says which texel it fetched and nothing about its neighbours
matters. Protocol part seventeen has the method.

**First, it showed the checkerboard had been lying.** On record 707 the ramp
gives 9 to 16 texels per screen pixel. The checkerboard, counting 64-texel
cells on the same wall, implied two or three. It was under-reading by a factor
of four to six, which is why the previous revision's pass counts disagreed with
each other. Every number taken from a counted ruler on these walls is out by
that much; the ones below replace them.

**The vertical, on two walls, and it settles something.** Two records were
identified by bisection and each confirmed by re-cladding it alone, which also
gives its exact footprint. Both were measured from the same seven frames, with
`+0x18` forced to 0xE000 on all 1,519 records and one 128-tall page on every
wall:

| record | floor | `+0x08` top | ceiling | that height | passes | columns |
|---|---|---|---|---|---|---|
| 707 | 448 | -896 | -448 | 1,344 | **2.220** (2.128-2.320) | 32 |
| 610 | 0 | -448 | -896 | 448 | **2.252** (1.646-3.141) | 74 |

Their heights, read as section 8b reads them -- the floor at `+0x38` up to the
nearer end of `+0x08` -- differ by a **factor of three**. They wear the **same
amount of texture**, to 1.4%. So `+0x18` is not a density over that height, and
the quantity the previous revision used to refute the span reading was the
wrong quantity.

A second runtime check says the same thing from the other side: force `+0x38`
to 0 on all 1,519 records, and record 707's footprint and its whole v sequence
come back **byte-identical** -- same 40 columns, same 21-pixel extent at column
180, same 13.0 texels per pixel -- while the rest of the frame changes. The
floor field does not set this wall's bottom.

Linearity was checked over a 64-fold range: at `+0x18` = 0x380000 the step's
residue modulo the page must be 64 x 13.15 = 73.6, and it is 75.

**The horizontal, and a fact that comes free.** Reading `u` straight across the
frame shows it **restart at 0 on every wall**:

```
  ... 125 125 126 126 | 1 3 4 5 6 7 8 9 11 ... 84 88 94 | 0 15 30 46 61 77 | 0 12 ...
      the wall before     record 707, 40 columns          the next      and the next
```

So a wall's `u` is anchored at one of its corners -- section 8m shows it is the
**next** one in the ring, not the edge's own -- and the page is not shared along
a row of buildings. Record 707 is 7,830 units long and spans **94 texels
across, 0.74 passes**, at `+0x40` = 0x100. The accelerating steps are
foreshortening: across a wall the mapping is perspective-correct, while up a
column it is affine -- the vertical readings fit a straight line to one texel.

### What is still not decoded, and why no constant is published

For `+0x18` the two walls now say: **the same value puts the same amount of
texture on walls of very different stated heights**. That is what a *span*
looks like -- the page fitted to the wall a fixed number of times, whatever the
wall is. The one competing reading was a density over a height the two walls
happen to share, floor to **ceiling** (`+0x3A`), which is 896 on both; one more
run rules it out. Move record 707's `+0x3A` from -448 to -896 and its
footprint does not budge: columns 150-189 either way, 21 pixels at column 180
either way. Neither the floor nor the ceiling is what this wall is drawn
between.

So the span reading is the one left standing, and the previous revision's
refutation of it -- built on counted checkerboard cells -- falls with the
aliasing. **The amount of texture on a wall is a property of `+0x18` and not of
the wall.**

~~A constant is still not published, because none of the readings gives a round
one:~~
**Batch 702:** the renderer has two round ones: 128 of `+0x18` to the texel, and 256 of `+0x40` to
one pass of the page, whatever the wall and the camera (`src/game/render_clip.c`,
`src/game/asm/render_emit_wall.s`). The readings tried here:

| reading | constant it implies |
|---|---|
| span: passes = `+0x18` / C | C = 25,900 in 24,000-28,000 -- which holds no power of two. Section 8m measures this against real heights |
| across: passes = `+0x40` x length / C | no constant: section 8m halves a wall and the span does not halve |

And two sweeps of the cartridge corroborate neither:

- Sweeping a constant for the share of walls whose vertical pass count lands on
  a multiple of a half peaks at 29,482,450 with 51.3% -- 15% away from anything
  measured, and with `+0x18` quantised to multiples of 2048 and the heights to
  multiples of 224 that peak is exactly the artefact section 8m of the protocol
  exists to warn about.
- The same sweep across finds **nothing**: 3.8% at best, the noise floor. Walls
  do not tile a whole number of times along their length.

**And a separate thing is now open: what fixes a wall's top and bottom.**
Section 8b reads the extent as `+0x38` up to `+0x08`. On record 707, at frame
60, patched one field at a time:

| field | forced to | what the wall does |
|---|---|---|
| `+0x38` (floor) | 0, on all 1,519 records | **nothing**: same 40 columns, same 21 pixels, same v sequence |
| `+0x3A` (ceiling) | -896, on that record | **nothing**: same 40 columns, same 21 pixels |
| `+0x08` (top) | -448, on that record | its drawn extent and its texel rate both change |

So of the three, only `+0x08` moves it, and section 8e's ceiling -- found by
the four static tests it describes -- is not drawn as this wall's top. That
does not unmake section 8e, which never claimed a ceiling was *rendered*; it
does mean a wall's bottom is still unaccounted for, since the floor field does
not supply it either. The next experiment is a sweep of the record's remaining
columns against this wall's footprint, the same strided sweep section 8f used
for the flag byte, now that one wall can be watched on its own.

## 8l. What a wall is drawn between

Section 8k left this open: the fields that look like a wall's top and bottom
are not the ones it is drawn between. With one wall made identifiable -- its
own texture page, filled with a single index, so a single frame shows its
footprint -- every 32-bit word of its record was zeroed in turn and the
footprint re-read. Sixteen runs, one wall, one frame.

| word zeroed on record 707 | what the wall does |
|---|---|
| `+0x00`, `+0x04` | gone from the frame -- its position |
| **`+0x08`** | **28 px to 22 px at the measured column, and the collapse grows toward one end** |
| **`+0x0C`** | **28 px to 7 px, and the collapse grows toward the OTHER end** |
| `+0x10`, `+0x14`, `+0x18`, `+0x1C`, `+0x20`, `+0x24`, `+0x28`, `+0x30`, `+0x34`, `+0x38`, `+0x3C`, `+0x40` | nothing: same columns, same height |

`+0x38` and `+0x3A` fall in that last row together, since one word covers both.
**Neither the floor height nor the sector's ceiling is what a wall stands
between.** Section 8e is not unmade by that -- it never claimed the ceiling was
drawn -- but the floor's role in a wall is gone.

### The wedge

The two that matter do not resize the wall evenly. Column by column:

| screen column | as it ships | `+0x08` = 0 | `+0x0C` = 0 |
|---|---|---|---|
| 151 | 35 px | **35 px** | gone |
| 169 | 28 px | 22 px | 6 px |
| 187 | 18 px | 7 px | **11 px** |

Zeroing one leaves one end standing and collapses the other; zeroing the other
does the reverse. That is a **wedge**, and it says each field is the wall's
vertical span at one of its two ends: ~~`+0x0C` at this edge's own corner,
`+0x08` at the far one~~. Both halves of each pair are read -- zeroing a pair
takes that end to nothing rather than to the floor.

**Batch 702:** the two ends were named the wrong way round. `+0x08` and `+0x0A` are the wall's top and bottom at this
edge's own corner, `+0x0C` and `+0x0E` at the next one: `Render_ViewSectorPoints`
(`src/game/asm/render_view_sector_points.s`) copies them to the projected wall's `low`, `high`, `nextLow` and
`nextHigh`, and `Render_ClipSectorWalls` (`src/game/render_clip.c`) projects the first two at this point's depth and
the last two at the next point's. The members are `wallHeight`, `wallBottom`, `nextHeight` and `nextBottom`
of `struct TrackPoint` (`include/world.h`).

Record 610, found and confirmed independently, gives the same wedge with the
ends swapped on screen, as its orientation demands: `+0x08` = 0 costs it 5
pixels at one end and 1 at the other, `+0x0C` = 0 leaves only its far end
standing, and `+0x38`/`+0x3A` = 0 changes nothing at all.

### Two corrections

- Section 8b calls `+0x08` "the vertical span of the wall on this edge" and
  `+0x0C` "a second such pair". They are **both** the wall's span, at its two
  ends, and ~~`+0x08`~~ `+0x0C` (batch 702) is the span at the corner this record does *not* hold.
- Section 8f tested "`+0x0C` is the **neighbour's** wall span" and refuted it,
  concluding it was a copy of this edge's. The refutation stands; the
  conclusion does not. It matches `+0x08` on **92.3%** of walls because
  that is how many walls are rectangles, and the rest are the sloped ones:
  136 with a sloped bottom, 51 with a sloped top, 136 sloped at both.

And one tempting law, tested and refuted: if a ring passed one span from corner
to corner, `+0x08` of an edge would be `+0x0C` of the next. It is, on 49-63%
by scene -- which is no better than the 59% of corners whose spans are equal
anyway. Each edge carries both of its own ends.

### What the exporter does now

`extract_track.py` builds each wall as the quad between ~~`+0x0C` at this corner
and `+0x08` at the next~~, and no longer uses the floor for it. The 323 sloped
walls of scenes 0-3 come out sloped, and `wall_wedges` in the manifest counts
them.

**Batch 702:** the exporter is corrected on three points, and the GLB maps were written again. The wall stands between
`+0x08`/`+0x0A` at this corner and `+0x0C`/`+0x0E` at the next, so a sloped wall no longer leans the wrong way. Its
picture takes `+0x40` / 256 passes of the page across, not `+0x40` / 1,024. The picture's first row is at the wall's
top, and the rows run down.
What is still open is section 8k's constants, which are divided by a
height -- and that height is now a measured quantity rather than an assumed
one, which is the thing that was blocking them.

## 8m. The two constants, measured against real heights

Section 8k could not divide by a height, because section 8l had not yet said
what a wall stands between. It does now, and the three walls named so far are
all rectangles whose heights are known exactly:

| record | `+0x0C` | `+0x08` | height | length |
|---|---|---|---|---|
| 610 | (-448, 0) | (-448, 0) | **448** | 7,840 |
| 622 | (-896, 0) | (-896, 0) | **896** | 3,591 |
| 707 | (-896, 448) | (-896, 448) | **1,344** | 7,830 |

### Up the wall: a span, and a constant that is not round

With `+0x18` forced to 0xE000 on all 1,519 records and one 128-tall page on
every wall, records 610 and 707 -- **a threefold difference in height** -- wear
2.252 and 2.220 passes. The amount belongs to the field. So

> **one pass over the page per about 25,900 of `+0x18`**

and the honest interval is 24,000 to 28,000, from the spread of the per-column
readings on both walls. That interval is wide because a 21-pixel wall's edges
are good to about a pixel; an attempt to fit the edge correction out, using
columns from 17 to 33 pixels tall, was not stable enough to narrow it -- the
two walls' fits disagreed by 14% and pulled the correction in opposite
directions, which is what an overfit looks like.

What the interval does settle is that **no power of two fits**:

| candidate | distance from the measurement |
|---|---|
| 2^14 = 16,384 -- the floor's own repeat | **-37%** |
| 0x6000 = 24,576 | -5% |
| 0x6800 = 26,624 | +3% |
| 2^15 = 32,768 | **+27%** |

So the wall does not borrow the floor's unit, which section 8k had already
withdrawn as an assumption and can now record as measured. The cartridge's
commonest `+0x18` is 16,384, which shows about **0.63** of a page up a wall.

### Across the wall: neither a span nor a density

The same instrument gives record 707's `u` span as **93 texels** over its 7,830
units at `+0x40` = 0x100, read at both ends and anchored at 0. Then the wall
was made **half as long**, by moving the far corner to the midpoint -- eight
byte fills, since `--field` writes one byte at a time -- and the footprint
re-checked afterwards: record 707 now draws columns 180-189 and record 708 the
columns it vacated, so the segment measured is the right one.

| record 707 | length | `u` at its far end |
|---|---|---|
| as it ships | 7,830 | **93** |
| far corner moved to the midpoint | 3,915 | **70** |
| a span would give | | 93 |
| a density would give | | 47 |

**Neither** -- and section 8n explains why: the code makes this span a property
of the field and the page alone, so both numbers are the part that was *drawn*,
not the span that was assigned. What follows was written before that was known
and is kept for the method.

Halving the wall took three quarters of the texture with it, not
all and not half. Fitted as a straight line the two points give
`u = 47 + 0.0059 x length`, an intercept of half the full span, which is not a
reading so much as a restatement. So no constant is quoted across, and what
`+0x40` scales is now a sharper question than it was: it is linear in its own
value (section 8k) and **not** linear in the wall's length.

### A correction to section 8k

Section 8k says a wall's `u` is anchored "at its own first corner". The halving
run shows which corner: `u` = 0 sat at the end that **moved**, so it is
anchored at the **next** corner in the ring, the one this record does not hold,
and grows toward the edge's own corner. The observation that it restarts at
zero on every wall is unaffected.
**Batch 702:** true of this wall, not of all. Edge 707 has flag `0x02` (`POINT_REVERSED`, `src/game/render_clip.c`):
its picture starts at the next corner and runs to the edge's own; 333 of the 4,184 walls have it. The same bit is
`PROJECTED_LATER` (`include/render.h`): the wall's two ends are swapped on the screen and it is drawn in the second
pass, so it is a wall seen from the other side of its edge, and its picture reads from left to right there as on any
other wall. The others start at the edge's own corner. The start is the column at `+0x28`, which is 0 on most.

### Where this leaves the exporter

`extract_track.py` places a wall's geometry correctly and still places no wall
texture. Up the wall it now could, to about 8%, which is worse than the floors
are placed and would put a visible seam at every storey; ~~across, there is no
rule to apply at all. Both wait on a wall big enough on screen to measure to a
percent -- or on the routine that reads these two fields.~~
**Batch 702:** the rule across is `+0x40` / 256 passes from the column at `+0x28`, and both wait for
nothing (§8n, §8cb).

## 8n. The routine that reads the two scales

Section 8m could quote no constant for either scale. The reason is in the code,
and the code was found by a text search rather than a sweep.

### Finding it

The IWRAM-resident text is 20 KiB of ARM at ROM `0x14915C`, loaded at
`0x03000400` ([the IWRAM notes](../docs/NFSU2_IWRAM_CODE.md)). A routine that
reads a boundary record must load several of its fields from one base, so
disassemble that text and list every `[reg, #imm]` access **excluding `sp` and
`pc`** -- the stack frame and the literal pool, which otherwise swamp
everything. That leaves 1,058 accesses, and only **four** touch `+0x40`:

| | |
|---|---|
| `0x030015C0` | `ldrh r6, [r7, #0x40]` -- a **halfword**, which is `+0x40`'s width |
| `0x03002D7C` | a store |
| `0x03003ACC`, `0x0300407C` | word loads |

And the same `r7` carries `ldrh [r7, #0x28]` and `ldrh [r7, #0x2a]` within ten
instructions: three halfword reads at three of the record's halfword offsets.

### Proving it, the same way everything else here was proved

Overwrite the instruction with `mov r6, #0` -- four bytes at ROM `0x14A31C` --
and photograph the clad city with a 2-texel ruler:

| run | across (u) | up (v) |
|---|---|---|
| reference | 1,363 | 1,921 |
| `+0x40` zeroed **in the data** | 351 | 1,862 |
| the instruction **NOPed** | **321** | **2,084** |

The vertical twin is the one `+0x18` load that uses the same base:
`0x030016C4`, `ldr r2, [r7, #0x18]`, ROM `0x14A420`. NOPed it gives **1,152 /
203** against the data's **1,147 / 200** -- the same frame to within noise.

So `r7` is the boundary edge record, and both instructions are named:

| field | instruction | IWRAM | ROM |
|---|---|---|---|
| `+0x40` | `ldrh r6, [r7, #0x40]` | `0x030015C0` | `0x0014A31C` |
| `+0x18` | `ldr r2, [r7, #0x18]` | `0x030016C4` | `0x0014A420` |

The routine runs from about IWRAM `0x03001594` to `0x030016E0`
(ROM `0x0014A2F0`-`0x0014A43C`). It reads the record's `+0x20` and `+0x24`
(the floor's u and v), `+0x28`, `+0x2A`, `+0x2E`, the group `+0x10`, `+0x14`,
`+0x18`, `+0x1C`, and `+0x40`, and fills a per-edge draw structure.

### The answer: there is no constant, there is a shift

Four instructions after the `+0x40` load:

```
    03001688  ldr   r2, [sp, #0x10]
    0300168C  ldrb  r3, [r2, #0x1e]      the texture record's log2 of its height
    03001690  sub   r3, r3, #1
    03001694  add   r3, ip, r6, lsl r3   the far end = the near end + (+0x40 << (log2 - 1))
    03001698  str   r3, [r5, #0x10]
```

~~`+0x1E` of a 36-byte texture directory record is **log2 of the page's height**
(texture spec section 3d).~~
**Batch 702:** it is log2 of the page's **width** (`widthShift`, `include/world.h`), and u counts
128ths of a column. So the span is `+0x40` / 256 of the page's width: **the page cancels, and a wall
takes `+0x40` / 256 passes of any page**. Where this section says "height", read "width".
So the span of `u` across a wall is

> **`+0x40` shifted left by (log2 of the page's height, minus one)**

and the whole of section 8m's search for a constant was looking for something
that cannot exist: **the scale is relative to the page's own size.** Which of
the two ends gets the offset is chosen by bit 1 of `+0x2E`, two instructions
earlier -- the same flag byte section 8f names.

**Confirmed on screen.** Clad the city in a 128-tall page and then in a
512-tall one, same 2-texel ruler, `+0x40` forced to 0x100 on every edge:

| page | across (u) | up (v) |
|---|---|---|
| 43, 128 wide x **128** tall | 1,377 | 1,308 |
| 27, 128 wide x **512** tall | **2,537** | 1,344 |

The across count rises and the up count does not. A 2-texel ruler saturates, so
a fourfold span reads as 1.8x, but the direction and the axis are exactly the
prediction.

### What this costs the earlier sections, and what it gives back

- **Section 8k's withdrawn assumption was half right.** It read 16,384 as one
  pass, borrowed from the floor, and section 8k withdrew it as unmeasured. For
  a 128-tall page the modal `+0x40` of 256 shifts to `256 << 6` = **16,384**
  exactly. The unit does carry over from the floor; what was missing was the
  page-size shift. Borrowing it was still the wrong method -- it happened to
  land on the right number for the commonest page size.
- **Section 8m's screen measurements were lower bounds.** The code makes the
  `u` span a property of the field and the page, with the wall's length nowhere
  in it. The 93 texels measured across record 707, and the 70 after halving
  it, are therefore what was *drawn*, not what was assigned: a wall's far end
  is not always on screen. That dissolves the "neither a span nor a density"
  result -- it is a span, and both measurements were truncated. **An extent
  measured on screen is a lower bound unless both ends are shown to be drawn.**
- **`+0x10`, `+0x14` and `+0x1C` are read by this routine**, as a group with
  `+0x18`, each added to a common value. Zeroing any of the three leaves the
  wall band byte-identical (1,363 / 1,921, the reference exactly), which agrees
  with what the data says they hold: zero on all but a handful, and a copy of
  `+0x18`.

### What is still open

The vertical scale's arithmetic. Section 8o follows it two routines further and
shows there is **no** shift by the page's size on its path -- the opposite of
what this paragraph guessed -- ~~so its unit is absolute and still measured
rather than read: about 200 of the field per texel.~~
**Batch 702:** its unit is absolute and is read: 128 of the field to the texel (§8cb,
`src/game/asm/render_emit_wall.s`).

## 8o. Following the vertical scale out of the record

Section 8n named the instruction that reads `+0x18` and left what happens next
untraced. This traces it two routines further, which is as far as it goes
before the span rasteriser, and settles two things on the way.

### What the producer does: nothing

At IWRAM `0x030016B8` the routine writes four of the record's words into the
draw structure it is building, each with one common additive offset and **no
shift and no multiply**:

| from the record | into the draw structure |
|---|---|
| `+0x10` | `+0x18` |
| `+0x18` | `+0x1C` |
| `+0x14` | `+0x20` |
| `+0x1C` | `+0x24` |

So whatever `+0x18` means, it reaches the rasteriser in the units it is stored
in. Compare the horizontal half, which is shifted by the page's size in this
same routine -- the asymmetry is in the code, not in the measurement.

### What the consumer does: it is an edge stepper, and it pairs them

The structure goes to `0x03001270` (ROM `0x0149FCC`), which divides a
difference by a count four or six times and steps the structure along. The
pairing is the useful part:

```
    ands  r4, r4, #0x80            only if bit 7 of +0x2E is set
    ldr   r3, [r5, #0x20] ; ldr r0, [r5, #0x18] ; rsb r0, r0, r3   one pair
    ldr   r2, [r5, #0x24] ; ldr r3, [r5, #0x1c] ; rsb r0, r3, r2   the other
```

Mapped back through the table above, the two pairs are the record's
**(`+0x10`, `+0x14`)** and **(`+0x18`, `+0x1C`)**. So

> `+0x18` and `+0x1C` are the two ends of **one** interpolated quantity, taken
> along the wall.

**And the gate is almost never open.** Bit 7 of `+0x2E` is set on **9 of the
6,722** edges of all five scenes, and on **6 of the 4,184** that carry a wall.
So on essentially every wall in the cartridge the stepping above never runs.

That closes three questions at once, and the runtime agrees with all three:

| field | what the code does | what the game shows |
|---|---|---|
| `+0x18` | written into the structure **unconditionally**, before the gate | NOPing its load collapses the vertical texture (section 8n) |
| `+0x1C` | only stepped behind the gate | forced to **twice** `+0x18`, the facade does not shear: the three thirds of record 707 give 115, 262, 207 either way |
| `+0x10`, `+0x14` | ~~the same gate, and zero in the data anyway~~ `+0x14` the same gate; `+0x10` is used without it (batch 702) | four forced values, identical frames: see below |

So the quantity is **constant along a wall** in practice: taken from `+0x18`,
never interpolated towards `+0x1C`. `+0x1C` equals `+0x18` on 6,722 of 6,722
edges, which is consistent and which also means no frame of this cartridge can
distinguish the pairing -- **it is read from the code, and the one experiment
that could confirm it came back negative because the gate is shut.** Section
8e's inert verdict therefore stands for `+0x1C`, with a reason attached rather
than a measurement.

It also adds a second named bit to the flag halfword of section 8f, which found
bit 1: **bit 7 of `+0x2E` gates both pairs** -- and it is set on 9 edges in the
whole cartridge.

### Two measurements this turn

**The vertical scale is not page-relative.** Clad the city in a 512-tall page
instead of a 128-tall one, same ruler, both scales forced:

| page | across (u) | up (v) |
|---|---|---|
| 128 tall | 1,377 | 1,308 |
| 512 tall | **2,537** | 1,344 |

The horizontal span follows the page's height, as section 8n's shift requires.
The vertical does not move. So no `lsl` by `log2` is applied to `+0x18`
anywhere on its path, which matches the producer reading above, and its unit
is **absolute**: with section 8m's 287 texels at `+0x18` = 57,344, one texel is
about **200** units of the field, in 187 to 219.

~~**`+0x10` and `+0x14` do nothing to a wall.**~~
**Batch 702:** true of `+0x14` where flag `0x80` is clear, not of `+0x10`: with the gate shut, v
starts at `+0x10` / 128 texels at the wall's top (`v = vA << 8`, `src/game/asm/render_emit_wall.s`).
Section 8f recorded them as
zero on all but a handful of edges and refuted one reading of them. They were
now forced to 0x3800, 0x7000 and 0xE000 on all 1,519 records, with `+0x18` and
`+0x1C` held at 0xE000. ~~All four frames give the same counts to the digit,
1,645 across and 1,301 up -- which the gate above explains.~~
**Batch 702:** the counts do not come from the gate. The three values are 112, 224 and 448 texels,
whole numbers of the ruler's period of 4 texels, so the ruler could not show the shift. That is
worked out here, not run again.

### Where the trail stops

The conversion from the stored value to a texel is in neither routine. It is in
the span rasteriser that consumes the stepped structure, which this turn did
not reach, so the unit stays a measurement -- about 200 per texel -- rather
than a constant read out of an instruction. The horizontal half took four
instructions to settle because the shift happened at the point of production;
the vertical one happens later, and section 8p follows it to the fetch.

## 8p. The span rasteriser, and one texel

Section 8o followed the vertical scale as far as the edge stepper and stopped
before the fetch. This is the fetch. It was found by listing every `ldrb` with
a **register** offset in the IWRAM text -- a texel read indexes a page with a
computed value, so that one instruction form is the whole search, and there are
nine of them in 20 KiB.

### The loop

At IWRAM `0x0300506C` (ROM ~~`0x014BDC8`~~ **`0x0814DDC8`**, corrected in
section 8am — the old figure was out by `0x2000` and sent a later search
looking for branches to an address nothing calls), eleven instructions:

```
    0300506C  push  {r4, r5, r6, r7, r8, sb, lr}
    03005070  add   r1, r0, #0x20 ; ldm r1, {r1, r2}    the two coordinates
    03005078  add   fp, r0, #0x18 ; ldm fp, {fp, ip}    destination, pixel count
    03005080  add   r3, r0, #0x28 ; ldm r3, {r3, r4}    the two per-pixel steps
    03005088  ldm   r0, {r5, r7, r8}                    a log2 and two masks
    0300508C  ldr   sb, [r0, #0x14]                     the page's pixels
    03005094  rsb   r5, r5, #0xf                        r5 = 15 - log2
  loop:
    0300509C  and   r0, r1, r7
    030050A0  add   r1, r1, r3
    030050A4  and   lr, r8, r2, asr r5
    030050A8  add   lr, lr, r0, lsr #15
    030050AC  ldrb  r6, [sb, lr]
    030050B0  add   r2, r2, r4
    030050B4  strb  r6, [fp]
    030050B8  subs  ip, ip, #1 ; add fp, fp, #2 ; bne loop
```

So the texel index is

> **`((v >> 15) & mask) + ((u >> (15 - log2)) & mask)`**

and the second term is `(u >> 15) << log2`: a coordinate reduced to a whole
number and then **multiplied by 2^log2**.

### What that settles

**One texel is 2^15 of a texture coordinate**, in both directions. The
rasteriser is affine -- it adds a constant step per pixel, with no divide --
which is the other half of the measurement in section 8k, where `v` fitted a
straight line up a column to one texel while `u` accelerated across.

**And it makes section 3f and section 8n the same fact.** A column-major page
is indexed `column x height + row`; this loop multiplies one coordinate by
`2^log2` and leaves the other alone, so `log2` is the page's **height**, the
multiplied coordinate is the **column**, and the plain one is the **row**. The
texture spec deduced the column-major storage from the art, and section 8n read
a shift by `log2` of the height out of the setup for the horizontal scale.
Both are this one instruction pair. It also explains, without any measurement,
why the horizontal span follows the page's height and the vertical does not --
the asymmetry is the storage order, not a design choice about scales.

The runtime agrees: section 8n's two clad frames, a 128-tall page against a
512-tall one, move the across count and not the up count.

### The one hop still missing

Between the record and this loop sits a span descriptor -- `+0x00` its log2,
`+0x04` and `+0x08` the masks, `+0x14` the page, `+0x18`/`+0x1C` the
destination and the run length, `+0x20`/`+0x24` the coordinates, `+0x28`/`+0x2C`
the steps. Section 8q reads what fills it: a perspective divide through a
reciprocal table, which is where the non-round factor comes from.

## 8q. The span setup: a reciprocal table, and the chain closed

Section 8p left one hop: what fills the span descriptor from the edge stepper.
The span loop has exactly **two** callers, and each is preceded by four stores
through one base into the descriptor's `+0x20`, `+0x24`, `+0x28` and `+0x2C`.
At IWRAM `0x03002E58` (ROM `0x014B9B4`):

```
    asr   r3, r1, #4
    ldr   r1, [pc, #0x7c]           a table
    ldr   r0, [r1, r3, lsl #2]      table[depth >> 4]
    asr   r2, r7, #8                a texture coordinate >> 8
    mul   ip, r0, r2                times the table entry
    ...
    asr   r5, ip, #4
    add   r2, r1, r2 ; str r2, [sl, #0x20]      the span's coordinate
    rsb   r1, r1, r5 ; asr r1, r1, #4
    str   r1, [sl, #0x28]                        and its step per pixel
```

**The table is a reciprocal.** It sits at ROM `0x075B738`, and
`table[k] == 2^24 / (k + 1)` exactly -- on **32,767 entries**, not merely the
first 4,096 this section originally checked (section 8t). Indexed by
`depth >> 4`, it is the perspective divide, and the sine table sits
immediately before it at `0x757738`.

### The whole chain, end to end

| step | where | what happens |
|---|---|---|
| the record | `+0x18`, `+0x40` | stored |
| the edge setup | IWRAM `0x030015C0`, `0x030016C4` | `+0x40` shifted left by log2 of the page's height minus one (§8n); `+0x18` passed through **unchanged** |
| the edge stepper | IWRAM `0x03001270` | interpolated along the edge, the far ends behind a flag (§8o) |
| the span setup | IWRAM `0x03002E58` | `>> 8`, times `2^24 / (depth + 1)`, `>> 4` -- the perspective divide |
| the span loop | IWRAM `0x0300506C` | `>> 15`, plus the column times `2^log2` -- the texel (§8p) |

Every arrow is an instruction in the cartridge, and two of them were checked by
patching the instruction and matching the frame against the same field zeroed
in the data (§8n).

### Why the vertical constant is not round, and why it is still a constant

The divide makes the factor between the stored field and a texel look
depth-dependent, and the data says it is not. Two free checks, from
measurements already in hand:

- record 707's 32 measured columns span a **twofold range of apparent size** --
  33 pixels tall at one end, 17 at the other, so roughly a twofold range of
  depth -- and their pass counts run 2.128 to 2.320, a spread of **9%**;
- records 707 and 610, at different depths in the same frame, agree to **1.4%**.

So the `z` the table divides by is cancelled by a `z` the projection has
already multiplied in, as a perspective-correct mapper requires, and the
stored field does map to a fixed number of texels. What the remaining factor
contains is therefore the **projection's own scale**, which is a property of
the camera and the world units rather than of the texture format -- which is
why section 8o's 200 units per texel is not a round number and was never going
to be.

That is the honest end of this thread: the arithmetic is read instruction by
instruction from the record to the texel, and the one number that remains
measured rather than read is measured *because it belongs to the projection*,
not to the format. Closing it means decoding the projection, which is a
different piece of work.

## 8r. Looking for the projection: the renderer is in two halves

Section 8q closed the arithmetic from a boundary record to a texel and left one
factor belonging to the projection. Going after it found something more useful
than the factor: **the renderer is split across two code regions**, and this
project had only ever disassembled one of them.

### Climbing the call tree

The per-edge routine of section 8n is called from one place, and climbing from
there reaches `0x030023F4`, then `0x03004778`, which **nothing in the IWRAM
text calls**. That is the entry from the main ROM, and it is a two-pass draw
loop:

```
    ldrh  r5, [r6, #0xee]          how many items
    ldr   r3, [r6, #0x60]          the list
    add   r4, r3, r5, lsl #4       16 bytes each, walked BACKWARDS
    ldrh  r3, [r4, #0xa]           each item's flags
    ands  r2, r3, #8               pass one skips bit 3
    ...
    tst   r3, #0x80                pass two skips bit 7 as well
```

So the IWRAM code is handed a **display list of 16-byte items** that is already
in screen space -- which is why the per-edge routine never touches the record's
world coordinates. Everything this project has read in the IWRAM blob is the
**back end**: per-edge setup, edge stepping, span setup, span rasteriser.

### Where the front end is

The world tables are referenced from exactly one place each, and they all lead
to a **table of scene descriptors at ROM `0x0786A58`, stride `0x68`, five
entries**. The base is not a guess: the loader at `0x080FC5D0` is

```
    ldr   r0, [pc, ..]      ; 0x03000074, the scene index
    ldr   r1, [r0]
    movs  r0, #0x68
    muls  r1, r0, r1
    ldr   r0, [pc, ..]      ; 0x08786A58
    adds  r1, r1, r0
```

and the descriptor's first word is `0x0659B84`, the scene palette this project
decoded in section 3.1 of the texture spec. An earlier revision of this section
put the table at `0x0786A60` and every offset in it was therefore **eight too
small**; what follows is the corrected map, for scene 0.

| offset | points at | what it is |
|---|---|---|
| `+0x00` | `0x0659B84` | the **scene palette**, 5 banks of 256 BGR555 -- already decoded |
| `+0x04` | `0x01F2138` | a **second palette**, 5 banks |
| `+0x08` | `0x038BDF8` | the **wall texture blob** -- already decoded |
| `+0x0C` | `0x01F51A4` | the **asset blob** -- already decoded, as `build_car_texture`'s `data_base` |
| `+0x10` | `0x01E25F8` | a **second pixel blob**, 64,320 bytes |
| `+0x14` | `0x0663D2C` | the **boundary-edge array** |
| `+0x18` | `0x065D0CC` | the **sector array** |
| `+0x1C` | `0x065A584` | the **texture directory**, 194 records |
| `+0x20` | `0x035EA74` | the **asset directory**, 1,009 records -- see the correction below |
| `+0x24` | `0x01F2B38` | a **second texture directory**, 155 records, over the `+0x10` blob |
| `+0x28` | `0x065C0CC` | a **shading table** -- see below |
| `+0x2C` | `0x01F4104` | **group headers** over the next array |
| `+0x30` | `0x01F413C` | an array of **20-byte items**, 210 of them |

**Scenes 0 to 3 carry identical pointers for all of these**; only scene 4, the
garage, differs. So every share quoted below rests on **two** instances, not
five.

### A correction: the asset directory starts sixteen bytes earlier

This project has read the asset directory as **1,008 records of 36 bytes at
`0x35EA84`** since EXP-0002, with offsets relative to `0x1F51A4`, and
`build_car_texture` still reads it that way and produces correct atlases.

The descriptor points at `0x035EA74`, sixteen bytes earlier, and that is the
real base:

- a `u16` at `+0x00` equals the record's own index for **1,009 consecutive
  records** from `0x035EA74`, and for **one** from `0x035EA84`;
- the array then ends exactly where the descriptor's `+0x2C` region begins.

The two readings are the same array. The project's record *k* is the real
record *k+1* seen from sixteen bytes late, which is why it works at all: its
"offset at +28" is the real record's `+0x08` and its "size at +32" is the real
`+0x0C`, and both match on **1,008 of 1,008** records. What the old base costs
is record 0 -- a 2x2 placeholder -- and the field names. The extraction is
unaffected; the map is not.

### The shading table at `+0x28`

4,096 bytes, and the arithmetic says what it is: **256 rows of 16**, the row
indexed by a palette entry and the column by a light level.

| test | result |
|---|---|
| `row[row[k][8]] == row[k]` | **256 / 256** -- column 8 is an idempotent canonical form |
| `row[k][8] == k` | 240 / 256, and the table has exactly 240 distinct rows |
| luminance of `pal[row[k][8]]` equals that of `pal[k]`, against **bank 0** of the `+0x00` palette | **256 / 256** |
| mean luminance by column, 0 to 15 | 22.5, 60.7, **99.6** at column 8, 122.3, 133.8 |

So columns below 8 darken, column 8 is the identity, and columns above
brighten -- a light ramp over the scene palette, built against bank 0. The rule
is now exact (decompilation log, batch 602): each of red, green and blue, 0 to
31, times `(80 + 31 * column) / 320`, rounded down and kept at 31, then the
first nearest entry of bank 0 by the integer "redmean" distance
`((512 + m) * dr * dr >> 8) + 4 * dg * dg + ((768 - m) * db * db >> 8)`, `m`
the mean of the two reds. It gives back all 4,096 bytes here and at `0x38ADF8`
(`shading` in `scripts/game_pictures.py`). It is
loaded in the hardcoded scene-0 init at `0x00FBE86` into the runtime scene
struct at `+0x2C`, beside the texture directory at `+0x20` and the wall blob at
`+0x00`.

### The group headers and the item array

`+0x2C` is **7 records of 8 bytes** (scene 4: 10). Section 8z reads the shape out of the consumer: `{s16 x; s16 y; u16 first; u16 count}`, the first two a signed **origin** added to every item's own position. They are (0, 0) in both scenes, which is why this section saw `{u32 always zero;
u16 first; u16 count}`, and `first[k] + count[k] == first[k+1]` holds **6 of 6**
and **9 of 9** -- the cumulative-count pattern this kit keeps meeting. The
totals, 210 and 74, are exactly the record counts of the `+0x30` array at a
stride of 20, bounded independently by the region's extent.

In that array, a `u8` at `+0x0C` equals the record's index **within its group**
on **210 of 210** and **74 of 74**, and a `u16` at `+0x06` is non-decreasing
within every group on 203 of 203 and 67 of 67. What the records are was **not
determined** here, and **section 8w settles it**: they are screen layouts, and
the two guesses below were both right for the wrong reason. `+0x00` and
`+0x02` span 0..258 and -16..150, three orders of magnitude smaller than this
world's coordinates, so they are not world positions -- they are positions on
the *screen*; `+0x04` is under 155 on all of them, which made it a candidate
index into the `+0x24` directory but equally into the other two, so the bounds
could not choose, and only a patched frame did.

The code that installs the table is **Thumb, in the main ROM**, at
`0x080FBE74`, with its literal pool at `0x080FBF80`.

That region had been scanned once before and reported 12 immediate accesses in
256 KiB, which should have been a warning: a disassembler stops at the first
undecodable byte, and the main ROM's text has data embedded in it. With
capstone's `skipdata` the same scan runs to the end. **The main ROM is
readable; it simply had never been read.**

### The division primitives, as a by-product

Climbing also passed the engine's divide. At `0x03004CC8`-`0x03004D4C` there
are four of them, all using section 8q's `2^24 / (k + 1)` table and all
computing `x / (y + 1)`:

| at | how | precision |
|---|---|---|
| `0x03004CC8` | the table entry itself | a reciprocal |
| `0x03004CF0` | `x * (t >> 8)` | scaled by 2^16 |
| `0x03004D08` | `x * (t >> 8) >> 4` | the cheap one |
| `0x03004D24` | `smull`, then `>> 24` across both halves | exact, 64-bit |

The `+ 1` is in the table's indexing, so every caller passes a divisor already
reduced by one. That is worth knowing before reading any arithmetic in this
engine.

### What is still not decoded

**The projection.** Nothing in this section computes a screen coordinate from a
world one; the routine at `0x080FBE74` is scene setup, storing pointers and
constants into globals. The transform, the camera and whatever walks the
sectors into that display list are all in the main ROM, now reachable but not
read. The factor section 8q left open lives there.

## 8s. The display list, and how the world is walked

Section 8r said the front end was in the main ROM. That was half wrong, and the
half that is wrong is the more interesting one: **the builder is in the same
IWRAM blob**, in the 0x900 bytes just before the entry point. The main ROM only
allocates the context, writes the **first** item, and calls in.

### How the ROM calls into the blob

No word anywhere in the cartridge equals `0x03004778`. The ROM never holds an
IWRAM code address -- it holds the routine's **ROM** address and turns it into
a word index:

```
    ldr   r0, [pc, ..]      ; 0x0814D3EC, the ARM routine, by ROM address
    ldr   r6, [pc, ..]      ; 0x08149060, the module base
    subs  r0, r0, r6
    lsrs  r0, r0, #2        ; a word index
    bl    #0x8142b4c        ; the dispatcher, which adds the loaded base and 0xE4
```

That is why searching the cartridge for IWRAM addresses found nothing, and it
is the general lesson: **an overlay is called by index, not by address.**

### The display list

`ctx+0x60` is `0x400` bytes -- **64 items of 16** -- and `ctx+0xEE` is the
count, written once, at IWRAM `0x03004760`:

```
    03004760  strh  r3, [r6, #0xee]
```

An item is seven halfwords:

| offset | meaning |
|---|---|
| `+0x00` | the **sector index**, into the 48-byte sector array at `ctx+0x14` |
| `+0x02`, `+0x04` | the clip window's **left and right x** |
| `+0x06`, `+0x08` | its **top and bottom y** |
| `+0x0A` | **flags** -- bit 3 "subsumed, do not draw", bit 7 a deferred class, bit 0 read but never written in this build |
| `+0x0C` | the **portal recursion depth** |
| `+0x0E` | the originating sector, written by the emitter and never read |

So the context's `+0xE2`/`+0xE4`, which section 8n called viewport dimensions,
are really the **current item's x clip window**, reloaded on every expansion.
The fixed screen rectangle is at `ctx+0x58`..`+0x5E`.

### The walk: a breadth-first portal flood

The builder is at IWRAM `0x03004690`. The queue and the output are the **same
array**: a read pointer walks forward while the expander appends at the tail.

```
    030046E0  ldrh  r3, [r5, #0xc]        the item's depth
    030046E4  cmp   r3, #4
    030046E8  bhi   ...                   deeper than 4 -> a leaf, no expansion
    ...
    03004754  cmp   ip, r7                r7 = 20
    03004758  bls   ...                   more than 20 items -> stop
```

So **at most five portal crossings and about twenty-one sectors a frame**,
into a buffer of sixty-four.

The expander, at IWRAM `0x030027A4`, walks a sector's edges and for each one:

```
    03002894  ldrh  r5, [r3, #0x30]       the sector across this edge
    030028A8  cmp   r5, r2                r2 = 0xFFFF
    030028AC  beq   ...                   solid -> next edge
```

a portal's two corners go through a 2x2 rotation from the camera at `ctx+0x54`,
then the perspective divide of section 8q, and the child's x window is the
projected span intersected with the parent's. A far corner is dropped by

```
    0300295C  cmp   r6, #0x6000
```

-- the reciprocal table's own last index, which is a tidy coincidence and may
not be one.

**The culling is by winding, not by the normal.** A portal whose projected span
runs right to left is facing away and is dropped. The outward normal at edge
`+0x34`, which section 8b proves to a thousandth on 6,722 of 6,722 edges, is
read at exactly **four** sites in the whole 20 KiB blob -- IWRAM `0x03002BBC`,
`0x03002DB8`, `0x03004208`, `0x030050EC` -- and all four are in the wall and
floor rasterisers. **None is in the traversal.** A field can be exact, central
to the format, and not used for the thing it looks made for.

**And there is no sort.** The back end walks the list **backwards**, so the
drawing order is breadth-first order reversed: by portal hop count, deepest
first. Nothing in the build path compares two items.

### What is verified here, and what is not

Verified against the cartridge directly: the count write, the depth gate, the
twenty-item cap, the portal test and its `0xFFFF`, the far-cull constant, the
builder's and expander's prologues, the four edge-normal sites, and that the
old descriptor base `0x0786A60` occurs **zero** times in eight megabytes while
`0x0786A58` occurs three.

Taken from the analysis and **not** re-derived here: the item field semantics
beyond `+0x00` and `+0x0C`, the merge pass at `0x03004FB4` that unions the
windows of items sharing a sector and flags the rest with bit 3, the emitter at
`0x03004F08`, and what bits 0 and 7 mean. Those rest on reading, not on a
measurement or a patched frame, and the routines that would settle bits 0 and 7
(`0x08149728`, `0x0814BC60`, `0x0814DB98`) were not read.

## 8t. The projection

It is in the overlay too, inside the expander of section 8s, and it comes out
in one line.

### The transform

The expander loads the camera once into its frame: the matrix from `ctx+0x54`,
the focal length from the view struct's `+0x1C`. Then per corner, with the
world x at edge `+0x00` and z at `+0x04`:

```
    030028C0  mul  r2, r3, r2          z * M18
    030028C8  mul  r1, r3, r1          z * M20
    030028E0  mla  lr, r3, lr, r1      x * M08 + z * M20
    030028E8  mla  ip, r3, ip, r2      x * M00 + z * M18
    0300293C  asr  r8, r2, #0xe        >> 14
    03002944  asr  r7, ip, #0xe
```

So, with the camera's yaw `a`:

> `u = (x' cos a + z' sin a) >> 14`  and  `v = (-x' sin a + z' cos a) >> 14`,
> where `x' = worldX + tx` and `z' = worldZ + tz`, and `tx`, `tz` are minus the
> camera's position shifted right by 8.

The matrix is built at ROM `0x1447F4` as a 3x3 of 12-byte rows in **Q14**:
`M00 = cos a`, `M08 = -sin a`, `M18 = sin a`, `M20 = cos a`, `M10 = 0x4000`,
the rest zero, with the translation in the three words after it.

### The divide, and a shift budget that cancels exactly

```
    030029EC  ldr  r0, [pc, #0x104]    the reciprocal table
    030029F4  ldr  r3, [r0, r5, lsl #2]    recip[v] = 2^24 / (v + 1)
    030029F8  mul  r1, r3, r1              times F
    03002A08  asr  r0, r7, #1              u >> 1
    03002A0C  asr  r1, r1, #7              (F * recip) >> 7
    03002A10  mul  ip, r1, r0
    03002A24  ldr  r0, [sp, #8]            cx
    03002A2C  add  r7, r0, ip, asr #16
```

`1 + 7 + 16 = 24`, which is exactly the table's `2^24`. The two shifts are
overflow headroom and nothing else, so the whole projection is

> **`screen_x = cx + F * u / (v + 1)`**

with `F` the focal length at view `+0x1C` and `cx = width / 2` at view `+0x08`.
A near plane of **64** at view `+0x10` rejects or interpolates a corner behind
it, and a far plane of **0x6000** drops it.

**`F` is 150 during a race.** The frame setup re-asserts it every frame; other
code writes 0x10 and 0x46 for other views, and one site ramps it upward to
0x95, an intro zoom.

### The two tables, both exact

| table | ROM | law | holds |
|---|---|---|---|
| sine | `0x757738` | `T[i] == trunc(16384 * sin(pi * i / 8192))` | **8,192 of 8,192** |
| reciprocal | `0x75B738` | `T[k] == 2^24 / (k + 1)` | **32,767 of 32,767** |

The sine table is a **half turn** in 8,192 entries, amplitude `0x4000` -- Q14,
a full turn being `0x4000` units of angle -- and the other half comes from
negating. The rounding is **truncation**: rounding to nearest disagrees on
4,194 of the 8,192. Section 8q quoted the reciprocal table as exact "for at
least 4,096 entries", which was only as deep as it had been checked; it is
exact to 32,767, and the far clip at 0x6000 sits comfortably inside.

The two tables are adjacent: `0x757738 + 0x4000 = 0x75B738`.

### Where the camera comes from

The per-frame setup is **Thumb**, at ROM `0x0FF56C`. It takes the camera's
world position from IWRAM globals (`0x030060A4` x, `0x030060A0` z, both Q8),
derives the yaw from the movement since the previous frame, builds `M` from
the negated angle, writes the translation as minus the position shifted by 8,
stores `M` at `ctx+0x54`, seeds the display list's first item with the camera's
sector, and calls the builder.

The view struct is the IWRAM global at `0x03000080`: `+0x08` half the width,
`+0x0A` the horizon's y, `+0x0C` the width, `+0x10` the near plane, `+0x1C`
the focal length.

### What is still missing

**The vertical projection** is section 8u: the same formula with the horizon in
place of `cx`. The three load sites this section pointed at -- IWRAM
`0x03004980`, `0x030049F8`, `0x03004A70` -- turned out to be span-gradient
divides for clipping, not it; the projection is in the per-edge routine, found
by following the focal length rather than the table.

## 8u. The vertical projection

It is the same formula, with the horizon in place of the centre.

### Finding it

The per-edge routine takes the focal length from the view struct into its frame
at `[sp, #0x44]`, and the horizon -- the view's `+0x0A` -- into `[sp, #0x48]`.
`[sp, #0x44]` is read at exactly two instructions and `[sp, #0x48]` at three,
so the search is over in two greps.

### The heights that go in

At IWRAM `0x03001544` the routine reads, per corner, the **floor** at the edge
record's `+0x38` and the **ceiling** at `+0x3A`, each for this corner and for
the next (`[sp, #0x58]` is `r7 + 0x44`), and adds a camera-height term:

```
    03001544  ldrsh r1, [r0, #0x38]     the next corner's floor
    03001548  ldrsh r3, [r7, #0x38]     this corner's floor
    0300155C  add   sb, r3, r0          plus the eye height
    03001564  ldrsh r0, [r7, #0x3a]     this corner's ceiling
    03001574  ldrsh r3, [r1, #0x3a]     the next corner's
```

### The divide

```
    030018BC  asr  r4, r3, #7           r4 = (F * recip[v]) >> 7
    ...
    03001974  ldr  r2, [sp, #0xc]       the floor height
    03001978  asr  r3, r2, #1           >> 1
    0300197C  mul  r1, r4, r3
    03001980  ldr  r3, [sp, #8]         the ceiling height
    03001984  asr  r2, r3, #1
    03001988  mul  r0, r4, r2
    03001994  ldr  ip, [sp, #0x48]      the horizon
    03001998  add  r1, ip, r1, asr #16
    0300199C  str  r1, [r8, #4]         screen y of the floor
    030019A0  add  r0, ip, r0, asr #16
    030019A4  str  r0, [r8, #8]         screen y of the ceiling
```

`>>1`, `>>7`, `>>16` -- **24 bits again**, cancelling the reciprocal table's
`2^24` exactly, as section 8t's horizontal half does. So

> **`screen_y = horizon + h * F / (v + 1)`**

with `h` the world height relative to the eye and `v` the same depth the
horizontal divide uses. Both axes are one formula; only the origin differs,
`cx` across and the horizon up.

### What it writes

A **24-byte record per corner**, built at `r8` and stepped by `0x18`:

| offset | holds |
|---|---|
| `+0x00` | screen x, copied from the horizontal pass |
| `+0x04` | screen y of the **floor** |
| `+0x08` | screen y of the **ceiling** |
| `+0x0C` | `recip[v]`, kept for the span setup |
| `+0x10`, `+0x14` | two further divided quantities, from the helper at `0x03004DA0` |

So the per-edge routine hands the rasteriser, per corner, a screen x and the
two y's that bound the floor and the ceiling, with the reciprocal kept so the
span setup of section 8q does not divide twice.

### An open thread, stated plainly

This routine **never reads `+0x08` or `+0x0C`** -- checked over its whole
extent, `0x03001400` to `0x03001C00`, for any access to those offsets from the
edge pointer. But section 8l proves in the running game that those two fields
are what a **wall** is drawn between: zero either and the wall collapses at one
end. So this is the **floor-and-ceiling** path, and a wall's own quad is built
somewhere else, from the two spans, presumably with this same divide.

Section 8v goes after it: the wall's **drawer** is found, at `0x0300224C`, and
the instruction that reads `+0x08`/`+0x0C` is still not, with the search
bounded there.

## 8v. The wall drawer, and the fields still not traced

Section 8u ended on an open thread: section 8l proves in the running game that
a wall stands between the edge record's `+0x0C` and `+0x08`, and the routine
that projects heights never reads either. This went after the wall's own path.

### The wall drawer

IWRAM `0x0300224C`, called by the item consumer from `0x03002590` and
`0x03002764`. Its `r6` is the edge record and its `r5` is that edge's projected
screen quad:

```
    03002330  ldrsh r3, [r5, #8]        the quad's y values, as s16
    03002334  ldrh  r2, [r4, #0xe8]     against the context's bottom
    0300234C  ldrsh r3, [r5, #0xc]
    03002350  ldrh  r2, [r4, #0xe6]     and its top
    ...
    03002368  ldrh  r3, [r6, #0x2c]     the WALL'S PAGE
    0300236C  ldr   r2, [r4, #0x20]     the texture directory
    03002374  add   r3, r3, r3, lsl #3
    03002378  lsl   r3, r3, #2          x 36, a directory record
    0300239C  ldrb  r2, [ip, #0x1e]     its log2 height
```

So this is where a wall becomes spans: the quad is clipped against the item's
y window, the page is read from `+0x2C` -- the field section 8d proved by
re-cladding the city -- the 36-byte directory record is fetched, and its
`+0x1E` is taken, which is the very shift sections 8n and 8p decoded. Three
results from three different methods meet in nine instructions.

### What is still not traced, and where I looked

~~**Which instruction reads `+0x08` and `+0x0C`.**~~
**Batch 702:** `Render_ViewSectorPoints`, which puts a sector's points in the view before the
per-edge routine runs, reads `+0x08`, `+0x0A`, `+0x0C` and `+0x0E`
(`src/game/asm/render_view_sector_points.s`). What was tried before:
Bounded:

- not anywhere in the per-edge projection routine, `0x03001400`-`0x03001C00`,
  from **any** base, not merely from the edge pointer;
- not in the wall drawer above, which takes a quad already built;
- the two candidates that matched on offsets turned out to be other
  structures: `0x03002B9C` walks the 24-byte corner records by index, and
  `0x03001BCC` is an **object** transform, not an edge one.

So section 8l's result stands exactly as it was -- proven at runtime, by
zeroing each field and watching one end of a marked wall collapse -- and the
instruction behind it is not yet named. The honest position is that the wall's
*drawing* is found and its *extent's source* is not.

### Two things found on the way

**An object transform.** At `0x03001BCC` a structure's `+0x0C` and `+0x14` are
taken as world coordinates, shifted right by 8 and run through the same camera
matrix as section 8t's, with a dispatch through a function-pointer table at
`ctx+0x78` selected by the object's `+0x4E`. That is the sprite and car path,
and it shares the projection.

**A refinement to section 8u.** The two height terms there are the camera
matrix's own `ty` at `M+0x28`, plus -- when the argument's `+0x0A` is not
`0xFFFF` -- a pair of signed halfwords from a **20-byte** record indexed out of
`ctx+0x1C`. So the floor and the ceiling can be shifted **independently**, per
entry, which the section's "offset by a camera-height term" understated.

## 8w. The item array: a screen's worth of sprites

Section 8r left the `+0x30` array -- 210 records of 20 bytes in scenes 0 to 3,
74 in the garage -- with three facts and an honest "what the records are is
**not determined**". They are **screen layouts**: each item places one picture
on the GBA's screen, and a group is one screen's worth of them.

### What settled it

Zeroing one field of every item in a patched copy and re-running to the
garage's car-purchase screen. The race's sampled frame draws none of these,
so every patch there left it byte-identical -- which is why the static census
had stalled. The garage draws them, and the picture is unambiguous:

| field zeroed | the frame | what it says |
|---|---|---|
| `+0x00`, `+0x02` | **changed**, 1,293 pixels, x 1..55, y 0..135 | the three rows of stat dots leave their rows and pile into the top-left corner, over the word GARAGE: these are **x and y on screen** |
| `+0x04` | **changed**, 11,121 pixels | every dot becomes a different graphic: this **names the picture** |
| `+0x06` | **changed**, 252 pixels, x 9..38, y 105..134 | exactly the dot block, nothing else |
| `+0x0D` | **changed**, 720 pixels | the dots change **size**, not colour |
| `+0x08`, `+0x0C`, `+0x0E`, `+0x0F`, `+0x12`, `+0x10` | identical | inert on this screen |

### The record

| offset | meaning | share |
|---|---|---|
| `+0x00` | x on screen, `u16`; under 512, the hardware's nine bits | 284/284 |
| `+0x02` | y on screen, `s16`; within the hardware's eight | 284/284 |
| `+0x04` | which picture, indexing the scene's `+0x24` directory | 284/284 in range |
| `+0x06` | the first **32-byte tile** this item draws from, counted from its group's own start | **284/284** |
| `+0x08` | four bytes, zero in the cartridge: a runtime slot | 284/284 |
| `+0x0C` | the item's index within its group | 284/284 |
| `+0x0D` | the **GBA's own OBJ shape-and-size code** | **251/251** |
| `+0x0E` | zero | 284/284 |
| `+0x0F` | a byte, nine values in scene 0 and ten in scene 4 -- **not read**; see 8x | -- |
| `+0x10` | a byte, eight values -- **not read**; see 8x | -- |
| `+0x11` | a byte that fits four bits, read as a palette bank -- see 8x | 284/284 fit |
| `+0x12` | a byte, 0 to 6 -- **not read**; see 8x | -- |
| `+0x13` | zero | 284/284 |

### The hardware is visible in the data

`+0x0D` runs 0 to 11 with eleven distinct values, and that is not a
coincidence of range: it is `shape * 4 + size` exactly as the GBA's OAM
defines it, and the picture's own width and height in the directory determine
it with **nothing left over**.

| `+0x0D` | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| picture | 8x8 | 16x16 | 32x32 | 64x64 | 16x8 | 32x8 | 32x16 | 64x32 | 8x16 | 8x32 | 16x32 | 32x64 |

Every item whose picture is a legal sprite size agrees: **251 of 251** across
both scenes. Where a picture is *not* one -- scene 4 carries 240x160 and 96x8
pictures, 33 items' worth -- the rule does not apply, and the tool says so
instead of forcing it. Those are the garage's backdrop, drawn another way.

That `+0x00` is under 512 on all 284 and `+0x02` within a signed byte's range
on all 284 is the same hardware showing through: an OBJ's x is nine bits and
its y is eight.

### The bit depth, derived rather than guessed

Counting plain tiles made `+0x06` exact on scene 0's 210 items and wrong on
35 of scene 4's. The ratio of the observed step to the tile count is 1 or 2,
never anything else, and the directory record's `+0x22` times that ratio is
**10 on all 48 pictures** where the step is unambiguous. So `+0x22` is
`40 / bits per pixel`: **10 for a four-bit picture, 5 for an eight-bit one**,
and scene 4 mixes the two where scene 0 does not.

With the depth in hand the law is exact:

> `+0x06` is the running total, within the group, of each earlier picture's
> size in 32-byte tiles -- `(w/8) * (h/8) * 10 / +0x22`.

**284 of 284, both scenes.** A field that was 203/203 on one scene and broken
on the other was not two rules; it was one rule missing a term.

### Reading a screen

Scene 0's group 0 decodes as the race HUD and nothing has to be guessed to
see it: a 64x64 dial at (176, 96) with a second 64x64 over it at (174, 103);
32x32 panels at the four corners of the top edge; and picture 42, 8x8, placed
86 times in rows of four at (208, 9), (214, 9), (224, 9), (230, 9) and again
at y = 20 -- **a digit font and its counters**.

### What is still not read

**Section 8x supersedes this paragraph.** It was written from a zero fill,
and a zero fill is not enough: `+0x10` filled with `0xFF` instead *does*
change the frame. What follows is kept only as the state this section left
things in.

`+0x0F`, `+0x10` and `+0x12`. Bounded: zeroing each of them across all 74
items leaves the garage's frame **byte-identical**, so whatever they do, that
screen does not do it.

### A reading withdrawn -- and, in section 8z, restored

While climbing I read `0x08101CA0` as the routine that hands the item array to
a drawing context, on the strength of its reading `+0x30` and `+0x2C` from its
`r1`. At the time that was not sound: its `r0` and its `r1` are two different
structures, and matching a pair of offsets is exactly the circumstantial
evidence this project refuses elsewhere. So it was withdrawn, with the note
that the routine is reached by **no `BL` anywhere in the 8 MiB cartridge** --
a direct arithmetic decode of every `BL` at every even address -- and that its
address appears as a stored pointer nowhere either.

Both of those facts are still true, and the reading was still **right**.
Section 8z finds the same body *inlined* at a live call site, `0x08100DB0` to
`0x08100DD0`, immediately followed by `bl 0x8146070` and `bl 0x8145DF4`. The
copy at `0x08101CA0` is dead; what it does is what the engine does. The
withdrawal was correct procedure on the evidence available and wrong about the
world, and both halves of that are worth keeping.

What *is* read from code: `0x08101C1C` loads a picture record, adds the
scene's pixel blob to its `+0x08`, and takes its `+0x0C` and `+0x0E` with
`ldrh` -- the offset, the width and the height, confirmed by the instructions
that use them rather than by their shape.

## 8x. The items are hardware sprites, and the three unnamed bytes

Section 8w named seven of an item's fields and left `+0x0F`, `+0x10` and
`+0x12` unread, on the strength of a zero fill that changed nothing. This
section goes after them, and the first thing it does is withdraw that bound.

### A zero fill is not a bound

Filled with `0xFF` instead of zero, `+0x10` **changes the frame** -- on the
garage's first screen and on its third, 1,004 pixels each, over exactly the
meter block at x 8..55, y 104..135. `+0x0F` and `+0x12` survive the `0xFF`
fill on both screens, so their bound is now the stronger one; `+0x10`'s was
simply wrong.

**A fill that changes nothing proves nothing until a second fill agrees.**
Zero is the likeliest value to coincide with "no effect": it is what a
disabled flag, an unused index and an empty offset all look like.

### They really are objects

The saved bitmap page rebuilds the displayed garage frame exactly -- *except
for the dots*, which are absent from it. So the dots are not drawn into the
bitmap at all; the hardware composites them. Which means object attribute
memory is the place to read, and the items can be matched there entry by
entry instead of argued from ranges.

At the garage, **6 of 128 objects** are not parked at y = 160, and all six
are scene 4's group 0:

| OAM slot | x | y | size code | OAM tile | item | picture | `+0x06` |
|---|---|---|---|---|---|---|---|
| 48 | 8 | 104 | 5 | **512** | 0 | 57 | 0 |
| 47 | 40 | 104 | 4 | **516** | 1 | 62 | 4 |
| 46 | 8 | 116 | 5 | **518** | 2 | 57 | 6 |
| 45 | 40 | 116 | 4 | **522** | 3 | 62 | 10 |
| 44 | 8 | 128 | 5 | **524** | 4 | 57 | 12 |
| 43 | 40 | 128 | 4 | **528** | 5 | 62 | 16 |

Position agrees 6/6, the shape-and-size code agrees 6/6, and **OAM tile minus
`+0x06` takes exactly one value, 512** -- which is not an arbitrary base: in
a bitmap mode the hardware fetches object tiles only from `0x06014000`, which
counted from `0x06010000` in 32-byte tiles is number 512. Not because one
240x160 page overruns `0x06010000` -- 38,400 bytes does not -- but because
mode 4 is double buffered and its second page ends at `0x06013600`. Section 8w's
`+0x06` is the object's character name, and its group's upload base is forced
by the console.

The hardware's OAM and a 1,024-byte buffer in IWRAM are
**byte-identical**: the engine keeps a shadow and copies it over. Its base is `0x03006730` -- section 8y reads that out of the code; an earlier draft of this section said `0x03006888`, which is the address of **slot 43**, where the matched entries happen to begin.

### The record is bytes, not halfwords

Reading `+0x0E` and `+0x10` as halfwords hid the structure. By bytes:

| offset | scene 0 | scene 4 | |
|---|---|---|---|
| `+0x0E` | always 0 | always 0 | 284/284 |
| `+0x0F` | 9 values, 0..255 | 10 values | -- |
| `+0x10` | 8 values, 10..208 | 8 values | -- |
| `+0x11` | 9 values, **0..13** | 3 values, 0..4 | **fits four bits 284/284** |
| `+0x12` | 0..6 | 0..2 | -- |
| `+0x13` | always 0 | always 0 | 284/284 |

`+0x11` fitting four bits on every item, and reading 1 for all six objects
whose OAM palette bank is 1, is what a palette bank looks like. It is *not*
established as one: forced to 0, 3, 7 or 12 on item 0 it leaves the object at
bank 1 all the same.

### What the pair actually does, swept

Item 0's `+0x10`/`+0x11` pair was set to eighteen values and the object's
palette bank read back out of OAM each time, with the object palette compared
as well:

| pair | bank | object palette |
|---|---|---|
| 0x0000, 0x000F, 0x0010, 0x007C, 0x00FF, 0x0100, **0x017C** (as shipped), 0x0200, 0x0300, 0x0F00, 0x1000, 0xF000, 0x0FFF, 0xF0FF | **1** | unchanged |
| 0xFF00, 0xFFF0, 0xFFFF | **15** | unchanged |

So the bank is 15 exactly when `+0x11` is `0xFF`, and 1 for every ordinary
value including `0xF0`. **`0xFF` is a sentinel**, not a bank.

**Section 8y names it.** `+0x11` is the **colour depth**: `0xFF` means eight
bits per pixel, anything else four. The bank is set from `+0x11` and then
*overwritten* from the picture record's `+0x20`, which is why an ordinary
value never reaches the hardware and why the sentinel's `0xFF & 0xF` = 15
survives -- an eight-bit sprite has no bank to overwrite. `+0x10` is not read
by the consumer at all; what moved under a `0xFFFF` fill was `+0x11`, its
neighbour.

That is the whole of what these three bytes were caught doing. Stated plainly:
`+0x0F` and `+0x12` have no observable effect on two garage screens under
either fill; `+0x10`/`+0x11` have exactly one, and it is a sentinel's.

### `+0x04` is the first of a run, not the picture

The three 32x8 meter rows all name picture 57. The tiles they actually
uploaded are pictures **58, 60 and 61** -- consecutive 32x8 directory records
at `+0x80`, `+0x180` and `+0x200` past 57's data. On screen those rows read
1, 3 and 4 lit dots.

> `+0x04` names the **first** picture of a run and the runtime adds the value
> being displayed.

Which is why a static read of `+0x04` cannot reproduce a screen, and why
section 8w's "which picture" is the base and not the answer. The run's length
is not in the record: picture 57's own data is exactly one frame, 128 bytes.

### Two corrections to this project's instruments

**The savestate's OAM offset was never checked.** `locate_state_regions`
places palette RAM and VRAM by walking back from EWRAM and `rebuild_frame`
scores those two; the OAM offset it also returns is scored by nothing. It is
in fact right -- but a first reading of it looked wrong, because the live
objects sit in slots 43 to 48 and slots 0 to 23 are all the same parked
sprite. A region that is "obviously wrong" from its first page may be right.

**A degenerate score is not a score.** A first search for OAM scored a window
whenever an entry's (x, y) was a position some item asks for. `(0, 0)` is one
of those, so 51,379 windows matched and the winner was a block of zeros.
Scoring on position *and* size code, counting distinct items, and throwing
out uniform windows left the right answer at the top.

## 8y. Who writes the OAM

Section 8x proved the items become hardware objects by reading object
attribute memory. This section reads the code that puts them there, and in
doing so settles the three bytes 8x could only bound.

### The shadow's base, from the code

Four routines at ROM `0x08145314`, `0x08145334`, `0x08145354` and
`0x08145374` are the same four instructions with four different literals:

```
    0814531C  lsls r0, r0, #3           slot x 8
    0814531E  ldr  r1, [pc, #8]         ; = 0x03006730
    08145320  adds r0, r0, r1
    08145322  strh r2, [r0]
```

with `0x03006730`, `0x03006732`, `0x03006734` and `0x03006736` -- the four
halfwords of object 0 -- each guarded by `cmp r0, #0x7f`. So the shadow's
**slot 0 is at `0x03006730`**, 128 slots, bounds-checked. That is the same
buffer 8x measured byte-for-byte against the hardware, now named by the code
rather than by an offset into a savestate.

**These four are dead.** No `BL` anywhere in the 8 MiB cartridge reaches any
of them, checked by decoding every `BL` arithmetically at every even address.
The cartridge carries a sprite library whose rawest entry points were never
linked against -- as it carries the unused routine at `0x08101CA0` from 8w.

### The library that is alive

Each of these is one OAM field, bounds-checked at 127, writing into the
shadow. Named from their own instructions, not from a guess:

| at | writes | where in the attributes |
|---|---|---|
| `0x08145394` | position | x into attr1 bits 0-8, y into attr0's low byte |
| `0x0814508C` | affine index | attr1 bits 9-13, rejected above 31 |
| `0x081450E0` | shape and size | via its own **twelve-entry jump table**, rejected above 11 |
| `0x081453D4` | graphics mode | attr0 bits 10-11 |
| `0x08145404` | mosaic | attr0 bit 12 |
| `0x08145434` | 256-colour | attr0 bit 13 |
| `0x08145554` | tile number | attr2 bits 0-9, **plus a base held at `0x03006720`** |
| `0x081455C4` | palette bank | attr2 bits 12-15 |

Two of those settle open questions on their own. The shape-and-size setter
rejects anything above 11 and dispatches through a table of exactly twelve
entries -- section 8w's `+0x0D` is the GBA's OBJ code, and the cartridge
says so itself. And the tile base of 512 that 8x measured is **not a
constant**: `0x08145554` adds a global at `0x03006720`.

### The consumer: `0x08145DF4`

Fifteen callers. Its `r6` is the 20-byte item and its `r7` is the slot:

```
    08145E40  ldrh r0, [r6]            x
    08145E46  ldrh r1, [r6, #2]        y, both offset by a container's own
    08145E64  ldrh r1, [r5]            the container's flags
    08145E68  ands r0, r1              bit 0: draw it at all?
    08145E72  bl   0x8145394             -> set position
    08145E7A  bl   0x8145298             -> or hide it
    08145E84  ldrh r1, [r6, #4]        the picture
    08145E8A  lsls r0, r0, #2          x 36, a directory record
    08145E92  ldrh r1, [r6, #6]
    08145E96  bl   0x8145554             -> set tile
    08145E9A  ldrb r1, [r6, #0xd]
    08145E9E  bl   0x81450e0             -> set shape and size
    08145EAA  ldrb r0, [r6, #0x11]
    08145EAC  cmp  r0, #0xff
    08145EB4  bl   0x8145434 (1)         -> 256-colour
    08145EBE  bl   0x8145434 (0)         -> or sixteen
    08145EC2  ldrb r1, [r6, #0x11]
    08145EC6  bl   0x81455c4             -> set palette bank from it
    ...
    08145F5C  ldrh r1, [r4, #0x20]     the PICTURE's +0x20
    08145F60  bl   0x81455c4             -> set palette bank from THAT
```

### What it reads, and what it does not

Over the whole routine, every `ldr`/`ldrh`/`ldrb` based on `r6`:

| offset | loads | |
|---|---|---|
| `+0x00`, `+0x02` | 1 each | x and y |
| `+0x04` | 2 | the picture |
| `+0x06` | 5 | the tile |
| `+0x0D` | 1 | the shape-and-size code |
| `+0x11` | 4 | the colour depth |
| **every other byte** | **0** | |

`+0x0F`, `+0x10` and `+0x12` are **never loaded**. Section 8x bounded them to
two garage screens by patching; this bounds them absolutely, for this path:
no screen drawn through `0x08145DF4` can depend on them. `+0x08`, `+0x0C`,
`+0x0E` and `+0x13` are not read either -- consistent with 8w, which found
`+0x08` and `+0x0E` inert in the cartridge and `+0x0C` a self-index.

### `+0x11` is the colour depth, and the bank comes from the picture

`0xFF` means eight bits per pixel and anything else four. Confirmed on
screen: with `+0x11` forced to `0xFF` the object reads back **8bpp**, and
with 1, 3 or 7 it reads back 4bpp.

The bank is written twice -- from `+0x11`, then from the picture record's
`+0x20` -- and the second write wins. That is exactly why forcing `+0x11` to
3 left the bank at 1 in section 8x, and why `0xFF` survived: the eight-bit
branch skips the overwrite, so `0xFF & 0xF` = 15 remains. A field that looked
like an unexplained sentinel was a depth flag all along.

So the picture directory gains two names: **`+0x20` is the palette bank**
and **`+0x22` is 40 / bits per pixel**.

### Three agreements at 251/251

Restricted to the items whose picture is a legal sprite size -- the ones this
path can draw:

| | |
|---|---|
| the item's `+0x11` == `0xFF` agrees with the picture's `+0x22` == 5 | **251/251** |
| the code's upload length, `w*h >> 5` or `>> 6`, equals 8w's `(w/8)(h/8)*10 / +0x22` | **251/251** |
| the picture's `+0x20` fits a palette bank's four bits | **251/251** |

The first is the valuable one: the depth is encoded **twice**, once per item
and once per picture, by two fields this project decoded months and sections
apart, and they never disagree on an item that is drawn.

### And the run, in the code

Section 8x found that three items naming picture 57 drew pictures 58, 60 and
61. Here is the arithmetic:

```
    08145F14  ldrh   r1, [r6, #4]      the picture
    08145F1A  lsls   r0, r0, #2        x 36
    08145F26  ldrsh  r1, [r5, r3]      the container's +0x06: a frame
    08145F32  lsls   r1, r0, #3
    08145F36  lsls   r1, r1, #2        x 36 again
    08145F38  adds   r4, r4, r1        advance the record by that many
```

`+0x04` is the base and the container's frame index is added to it, as
records and not as bytes.

## 8z. Is there another consumer?

Section 8y found one routine that turns a 20-byte item into a hardware
object, and found it reads six of the twenty bytes. Three remain unread, and
scene 4 carries 33 items whose pictures -- 240x160 and 96x8 -- are not legal
sprite sizes and so cannot be what that routine draws. Both point the same
way: look for a second consumer.

**There is not one.** What follows is the search, and what it turned up
instead.

### The search, and its bounds

Every `ldr`/`ldrh`/`ldrb` in the cartridge's code half, `0x000000`-`0x400000`
as Thumb with `skipdata`, whose displacement is one of the item's offsets
**and whose width matches that field** -- a `+0x0F` can only be a byte, an x
or a picture only a halfword. Without the width filter the sweep returns 174
windows, almost all of them word loads at `+0x0C` or `+0x10` from unrelated
structures; with it, 9,097 loads remain and they group into **21 windows**
that read two or more of x, y, picture and tile off one register.

Exactly one of the 21 is `0x08145DF4`. The two that come closest are other
records:

- the **only** window that touches `+0x10` or `+0x12`, at `0x08103FA8`, is
  based on a table at `0x087848A0` indexed by a byte from `0x03000068`;
- the only other one that reads `+0x0D`, at `0x08133E6E`, walks a **16-byte**
  array at IWRAM `0x03006530`.

So: **no routine in the cartridge reads an item's `+0x0F`, `+0x10` or `+0x12`
in the item's own company.** The bound is a sweep's bound -- a consumer that
reached those fields through a computed index rather than a fixed
displacement would not appear, and neither would one outside the first 4 MiB
-- but within it the answer is clean.

### What the search found instead: the withdrawal was wrong

Section 8w withdrew `0x08101CA0` as the item array's context builder. Its
body appears **inline** at a live call site:

```
    08100DB0  adds r4, r7, #0
    08100DB2  adds r4, #0xa4
    08100DB4  ldr  r0, [r7, #0x28]
    08100DB6  str  r0, [r4]
    08100DC2  ldr  r0, [r3, #0x30]     the item array
    08100DC4  str  r0, [r4, #0xc]
    08100DC6  ldr  r0, [r3, #0x2c]     the group headers
    08100DC8  str  r0, [r4, #0x10]
    08100DD0  strh r1, [r4, #0x18]     the group index
    08100DD4  bl   #0x8146070
    08100DDC  bl   #0x8145df4
```

Instruction for instruction the same, and followed immediately by the prelude
and the consumer. `0x08101CA0` is a dead copy of a live routine. The reading
was right; the evidence for it was not, and withdrawing it was still the
right call at the time.

### The whole chain, in code

**The builder** fills a context at `r7 + 0xA4`: the item array from the
descriptor's `+0x30`, the group headers from `+0x2C`, the group index at
`+0x18`.

**The prelude, `0x08146070`**, reads that group's header:

```
    08146074  ldrh r1, [r4, #0x18]     the group
    08146076  lsls r1, r1, #3          x 8
    08146078  ldr  r0, [r4, #0x10]     the headers
    0814607C  ldrh r5, [r0, #6]        its COUNT
    08146098  bl   #0x8144d64          allocate 0xc0 << 2 = 768 bytes
    081460A2  lsls r1, r2, #4          48 records of 16
    081460AC  strh r3, [r0]            mark the first COUNT of them
```

**The consumer, `0x08145DF4`**, reads `first` and walks:

```
    08145E14  ldrh r1, [r2, #4]        FIRST
    08145E16  lsls r0, r1, #2
    08145E18  adds r0, r0, r1
    08145E1A  lsls r0, r0, #2          x 20 -- the stride, from the code
    08145E24  ldrsh r0, [r2, r1]       the header's +0x00, SIGNED
    08145E2A  ldrsh r3, [r2, r0]       and its +0x02
    08145E32  movs r7, #0x30           the slot starts at 48
    ...
    0814602C  adds r6, #0x14           the next item
    0814602E  subs r7, #1              the next slot, DOWNWARD
    08146030  adds r5, #0x10           its 16-byte runtime record
```

### Three things that were measured are now explained

**Why the garage's objects sat in slots 43 to 48.** The slot starts at 48 and
counts down, and that group has six items. Section 8x measured the slots; here
is the reason.

**Why a group never has more than 48 items.** The prelude allocates for
exactly 48 and marks `count` of them. The largest group in the cartridge is
scene 0's fifth, with **44**; scene 4's largest has 28. The data respects a
bound the code imposes.

**What the group header's first word is.** Section 8r called it `{u32 always
zero; u16 first; u16 count}`. The consumer reads those four bytes as **two
signed halfwords** and adds them to every item's x and y: they are the
group's **origin**. Both scenes use (0, 0), which is exactly why the word
read as zero -- a field can be a law and still do no work, as this project's
sector card has it.

### Which screen asks for which group

The group index is per scene and chosen by game state. Of the consumer's
twelve call sites, six resolve to a literal within 512 bytes:

| call site | group |
|---|---|
| `0x0810199A` | **0** -- the garage's three stat meters, the six objects of 8x |
| `0x08100DDC` | 2 |
| `0x08100E14` | 1, chosen against group 2 by a test at `0x0810EDF8` |
| `0x0810EB0C` | 1 |

the rest being computed or set further back than the window reaches.

### And the 33 atypical items

Zeroing the x, y, picture, tile and size code of **every** item from 6 to 73
leaves the garage's first and third screens **byte-identical**. They are not
drawn there. ~~Whether any screen draws them is **not established**;~~
**Batch 702:** no screen does. The menus start groups 3, 4, 5 and 9 (`src/data/screen_table.c`,
`src/game/career_dialogs.c`, `legal_screen.c`, `results_screen.c`) and the garage group 0
(`src/game/race_open.c`). Groups 1 and 2, with most of these items, are started by nothing; the odd
ones of the other groups are 8 x 8 sprites placed above the screen (`src/data/menu_sprites.c`).
what is
established is that if one does, it goes through `0x08145DF4`, because there
is no other consumer to go through.

## 8aa. The screens, rebuilt

Sections 8w to 8z named every field an item needs: where (its x and y plus
its group's origin), which picture, how big (the OBJ code), at what depth and
in which palette bank. Nothing is left to find out at run time except *which*
picture of a run a widget is showing. So the screens can be drawn from the
cartridge alone, and `extract_screen_layout.py --render` does it.

Fourteen groups carry items: **seven in scene 0, seven in scene 4**.

### The check

Scene 4's group 0 is the one an emulator has shown: three rows of six stat
dots at (8, 104) through (40, 128). Rendered from the ROM it comes out in
exactly those places, every dot in its row -- and all of them **unlit**,
because `+0x04` names the first picture of a run and the lit variants are
runtime state. The geometry is the cartridge's; the values are not. That is
the prediction section 8x made, met.

### What scene 0 turns out to be

~~Seven **HUD layouts**, one per race mode, and they read themselves out:~~
**Batch 702:** seven **HUD layouts**, five of them used: group 4 for a drag, 3 for a drift, 1 for a
time trial, 2 for a free run, 0 for any other race (`src/game/race_open.c`). Nothing starts 5 and 6.
They read themselves out:

| group | items | what it shows |
|---|---|---|
| 0 | 25 | POS 0/0 and LAP 0/0 at the left, TIME and BEST at the right, the turn arrow, the speedometer with its rev dial and N2O gauge |
| 1 | 17 | LAP only at the left, TIME and BEST at the right |
| 2 | 21 | LAP, TIME and BEST stacked at the right |
| 3 | 32 | LAP and **COMBO x 0**, a six-digit counter, a tyre icon |
| 4 | 35 | a vertical bar gauge at the left, opponent markers crossed out, warning triangles, a strip along the bottom |
| 5 | 44 | the largest: three counter rows, the tyre and its gauge, the dial |
| 6 | 36 | a column of 9s, opponent markers, triangles, no dial |

The words are legible in the rendering -- POS, LAP, TIME, BEST, COMBO, MPH,
N2O -- and no part of that came from a guess: each is a picture the item
array places at a position the item array gives.

Scene 4's are the garage's: group 0 the three stat meters, group 3 a grid of
eight rows of ten, group 4 a single row.

### What the renderer cannot do, and says so

**The run.** A meter renders at its lowest setting, because which picture of
the run is showing is the value the game is displaying.

**The groups whose pictures are not sprites.** Scene 4's group 1 draws as
noise. Its 28 items name 240x160 and 96x8 pictures, which no object can be,
and drawing them through an OBJ window is meaningless. The tool reports the
count rather than hiding it.

### Those groups cannot be drawn at all

Two readings could have saved them, and the cartridge refuses both.

- **`+0x06` as a byte offset into a strip.** Group 1's values step by 1,200,
  which is exactly one 240x160 eight-bit image in 32-byte units, so the
  reading is tempting. It reaches **blob + 766,488** at its furthest, and
  scene 4's pixel blob is **581,344** bytes. Impossible.
- **`+0x06` as an object's character name.** The hardware masks it to ten
  bits, giving 176, 352, 416, 920 for consecutive items -- and in a bitmap
  mode object memory holds 512 four-bit tiles, so 920 does not exist.

Together with 8z's result that no second consumer exists in the swept range,
and with zeroing every field of items 6 to 73 leaving two garage screens
byte-identical, the economical reading is that **these groups are not drawn
by this engine**. ~~That is a reading, not a proof: "never drawn" is not
something this project can establish, and the bound is what is written above.~~
**Batch 702:** the sources establish it: no call and no row of `src/data/screen_table.c` names these
groups, and `World_BuildSpriteGroup` (`src/game/race_scene.c`) has no caller.

Worth noting all the same: section 8w's cumulative law holds on them,
**284 of 284**, including every item here. A law computed at authoring time
holds over data the engine never reads.

## 8ab. The sixteen tracks, and why there are thirty-two

Section 8i found the 32 gate tables and section 8j the five pointers that make
a track, with the header's first two halfwords tying each track to a city. What
none of it had was a **name**, or any account of why a cartridge with sixteen
named circuits carries thirty-two of everything.

Both are in a table of twelve-byte records at **`0x786618`**, reached from the
race-start path at `0x0811F6B4`, which builds index × 12 out of a shift, an
add and a shift, and reads the record's first two bytes.

### The table

Thirty-four records, self-numbered at `+0x01`:

| Offset | Size | Field | How it is known |
|---|---|---|---|
| `+0x00` | 1 | **the scene the track runs on**, 0 to 3 | 32 of 32 against the header's own two counts |
| `+0x01` | 1 | the self index | the numbering runs 0 to 33 |
| `+0x02` | 1 | zero in all 34 | — |
| `+0x03` | 1 | `0xFF` on a track, `0` on the two records that bracket them | 32 of 34 |
| `+0x04` | 4 | one of exactly two constants, 9,830 or 10,813 | 0.30 and 0.33 in 1/32768ths, the scale of the cars' records; read by nothing (NFSU2 batch 594) |
| `+0x08` | 4 | ~~a per-circuit id, 204 to 219, one value per pair~~ the picture of the circuit's map in the menus' directory, 204 to 219, one per pair (§8dw) | ~~not decoded; see below~~ read by `0x0811F168` |

**Record *g* + 1 is track *g* of the gate directory.** The scene byte agrees
with the scene that track's own header declares on **32 of 32**, and the
control — the same comparison without the shift — scores 22 of 32. So the
alignment is measured, not assumed. The split across cities is
`{0: 10, 1: 8, 2: 8, 3: 6}`, which is the distribution section 8j had already
counted from the headers alone.

### The thirty-two are sixteen circuits twice over

Records 1 to 32 fall into sixteen **twins**: 2*k* − 1 and 2*k* share their
scene, their `+0x04` and their `+0x08`, on 16 of 16. And the per-mode menus of
section 8ac name only the **odd** member of each pair, 16 of 16, under the keys
`TEXT_TRACK1` to `TEXT_TRACK16`:

| # | Track | Scene | | # | Track | Scene |
|---|---|---|---|---|---|---|
| 1 | MAIN STREET | 0 | | 17 | DOCKS | 1 |
| 3 | WAREHOUSE | 1 | | 19 | FAIRGROUND | 2 |
| 5 | FAIRGROUND | 2 | | 21 | STADIUM | 2 |
| 7 | FREEWAY | 3 | | 23 | THE ARCHWAY | 2 |
| 9 | OLD CITY | 0 | | 25 | AIRPORT | 3 |
| 11 | FINANCIAL DISTRICT | 0 | | 27 | FREEWAY | 3 |
| 13 | CITY HALL | 0 | | 29 | CITY'S EDGE | 0 |
| 15 | INDUSTRIAL TOUR | 1 | | 31 | DOCKS DRIFT | 1 |

The index the game ends up with is the odd one **plus a bit**: at
`0x0811F654` the menu's pair gives a halfword, bit 7 of the context's `+0x49`
is added to it, and the sum is stored at `0x03005520` for the lookup above. One
bit, two records, and the race-options menu of section 8ac has exactly one row
whose two choices are `FORWARD` and `REVERSE`.

### The even twin is the same circuit driven the other way

That is a prediction about **geometry**, and the gates settle it. For every
gate of the odd track, take the nearest gate of its twin by midpoint:

| Measure | Twins | The control |
|---|---|---|
| gates with one at the same place in the other half | **402 of 420** | 30 of 388 |
| of those, crossed the **opposite** way | **359**, 89.3% | — |
| crossed the same way | 35 | — |
| bounding boxes overlapping | 0.987 to 1.000 on all 16 | 0.000 to 0.001 |

The control is the same measure against an unrelated track of the same city,
which finds 30 of 388 — so coincidence at a gate's width is not cheap. The
first gate of each pair shows the shape of it plainly: track 0 runs
`[130000, −58568] → [162768, −58584]` with its crossing vector `[1, 4096]`,
and track 1 runs `[161984, 83112] → [129216, 83096]` with `[1, −4096]` — the
ends swapped and the vector negated.

What this is **not** is the same table reversed. Only **5 of about 420** gate
lines are byte-identical between twins, gate counts differ in 9 of 16 pairs
(11/11 but 38/39, 31/33, 17/16), and route-point counts differ in 9 of 16. The
reverse direction was **laid out again**, not derived, which is what a
gate-based system forces: a gate carries the direction you cross it in, so a
reverse lap needs its own table either way.

### The two fields that are not decoded

`+0x04` takes exactly two values over all 32 tracks: **9,830** and **10,813**.
Their ratio is exactly 1.1, and read as fractions of 2¹⁴ they are 0.600 and
0.660. Tracks 1 to 8 and 29 to 32 carry the first, tracks 9 to 28 the second.
~~Recorded, not explained.~~
**Batch 702:** in 32,768ths they are 0.30 and 0.33: the first on the drags, the drifts and CITY'S
EDGE, the second on the circuits. No code reads the field, `unusedShare` (`include/race_data.h`,
`src/data/tracks.c`).

`+0x08` takes sixteen values, **204 to 219**, one per twin, so it is a
per-circuit id. One tempting reading is **refuted**: as records of the
1,009-entry asset directory, 204 to 219 are two 256×200 car atlases, three
16×16 tiles and a five-image cycle of user-interface panels, which is not
sixteen per-track anythings. As string ids they give `TEXT_FREEWAY1` and
`TEXT_HIGH_SCORES`, which the track names already contradict.

**Read in §8dw.** The directory was a third one: 204 to 219 are records of
the *menus'* picture directory, the sixteen circuit maps, and `+0x08` is
the map of the record's track.

## 8ac. The race-options menu, and the per-mode track lists

The same path reads a second table, of **82-byte records at `0x77C4EC`**,
indexed by the game mode at the context's `+0x4C`:

```
0811f65a  ldrb  r1, [r0]          ; the context's +0x4a, which pair
0811f65c  lsls  r1, r1, #2
0811f65e  movs  r0, #0x52
0811f660  muls  r0, r4, r0        ; the mode at +0x4c, times 82
0811f662  adds  r1, r1, r0
0811f664  adds  r2, #4            ; 0x0877c4ec + 4
0811f666  adds  r1, r1, r2
0811f66a  adds  r0, #0x49         ; the context's +0x49
0811f66c  ldrb  r0, [r0]
0811f66e  lsrs  r0, r0, #7        ; its top bit
0811f670  ldrh  r1, [r1]          ; the index out of the table
0811f672  adds  r0, r0, r1        ; plus the direction
0811f674  str   r0, [r3]          ; 0x03005520, what the lookup reads
```

A record is a count and then that many pairs — the string id of a circuit's
name and its index into section 8ab's table:

| Menu | Tracks | Which |
|---|---|---|
| 0, 3, 4, 5, 6 | 12 | the eight city circuits plus CITY HALL, AIRPORT, CITY'S EDGE and DOCKS DRIFT |
| 1 | 1 | MAIN STREET alone |
| 2 | 4 | MAIN STREET, FAIRGROUND, WAREHOUSE, FREEWAY |

Seven records, every index in them odd, 16 distinct circuits named. Room for
twenty pairs; the longest uses twelve.

**Seen on screen.** EXP-0004 section 9
drives the front end to `RACE NOW` → `CUSTOM RACE`, which offers **six race
types** — CIRCUIT, DRAG, DRIFT, LAP KO, TIME TRIAL, FREE RUN — against these
seven records, and `CIRCUIT` lists

> CITY HALL, INDUSTRIAL TOUR, FAIRGROUND, FREEWAY, STADIUM, DOCKS,
> THE ARCHWAY, FINANCIAL DISTRICT, OLD CITY

which is the first record's pairs **in their stored order**, nine of its
twelve visible above the list's scroll arrow. The order this section read out
of the cartridge is the order the game draws.

The **rows** of that menu are decoded in the
[text and events spec](NFSU2_TEXT_AND_EVENTS.md) section 7b, which is where the
`FORWARD`/`REVERSE` row and the direction bit meet.

### Limits of this section

- The scene byte is confirmed against the header's counts, which is a second
  reading of the same cartridge rather than an observation of a race on that
  track. No track other than the attract race's has been driven here.
- "The twin is the other direction" rests on 402 of 420 gates coinciding with
  89.3% of them opposed, plus the `FORWARD`/`REVERSE` row and the one-bit
  arithmetic. It has **not** been seen in the running game, and 35 gates
  crossed the same way are not explained by it.
- 18 of 420 gates have no counterpart within a gate's width in the twin, so
  the two layouts are near each other, not identical.
- ~~`+0x04` and `+0x08` are named by their shape only.~~
  **Batch 702:** `+0x04` is read by nothing, and `+0x08` is the track's map (§8dw; `struct
  TrackRecord`, `include/race_data.h`).
- Which mode selects which of the seven menus is not traced; the menus are
  numbered here by position.

## 7. Reproducing this

```powershell
$gbaPython -I scripts/extract_models.py `
    --rom "baserom.gba" `
    --output assets/native/models
```

Current result: 77 objects, **zero object-table invariant failures**, 77 GLB
files, 4,365 triangles, 28 faces dropped, **zero GLB structural validation
failures**.

Export conventions, which are presentation choices and not recovered fields:
positions are emitted as `(x, −y, −z)` so the model is Y-up and the coordinate
system stays right-handed; quads are triangulated as described in section 4;
glTF needs one attribute set per vertex, so position/UV index pairs are
combined into new vertices while the native starts stay in the manifest.

## 8ad. The walls, laid

> **Lettering corrected.** This section and the two after it were written as
> 8r, 8s and 8t, which are already taken by *Looking for the projection*,
> *The display list* and *The projection* above. They are **8ad, 8ae and
> 8af**; a reference to "section 8r" in the wall tools or tests before this
> revision meant this one.

Sections 8k to 8q read the wall's two texture scales down to the
instruction. This puts them to work: the textured export no longer stops at
the floors.

### What is laid

One quad per boundary edge whose `+0x2C` names a page, between the spans at
~~`+0x0C` (this corner) and `+0x08` (the far one)~~ `+0x08` (this corner) and `+0x0C` (the next one; corrected in
batch 702, §8l), in the primitive of the
page it names. Scenes 0 to 3 give **1,657**, **1,023**, **827** and **542**
walls (**batch 705:** with every page read and the openings left empty, 1,416, 858, 739 and 474; §8fd),
against the 1,655, 1,065, 864 and 587 edges the older census counts
— two independent counts that agree to within what separates them, since
the census wants a vertical scale and the export wants a page the table
holds.

**Index 0 is none**, on all three fields: no floor page, open sky, no
wall. That used to happen by accident, because page 0 was dropped as
undecoded; with the wall pages decoding it has to be said, or every edge
without a wall grows one. The first run of this export did exactly that
and claimed 2,499 walls in scene 0.

Their art comes with them: the page table used to skip every kind other
than 0, on the belief that the wall pages were packed in a way this project
had not decoded. They are stored in columns from the other base, and
`extract_world_textures.page_pixels` has returned them in reading order for
some time — so the skip was stale, and removing it is what dresses the
façades.

### Across, as the code has it

```
across = (+0x40 << (log2(page height) − 1)) / 2^15
```

~~every step of which is read rather than measured: the shift from the edge
stepper at IWRAM `0x030015C0` (§8n), the texel's `2^15` from the span
rasteriser (§8p). **The page's width does not enter.**~~
**Batch 702:** the divisor is wrong. u counts 128ths of a column, and `+0x1E` is the log2 of the
page's width, so the law is `across = +0x40 / 256` passes, whatever the page
(`src/game/render_clip.c`, `asm/render_emit_wall.s`).
Dividing by it as
well puts the median span at four thousandths of a pass; leaving it out
puts it at exactly **a quarter or a half** of one, which is what a façade
should wear.

### Up, as the measurement has it

```
up = +0x18 / 25900
```

25,900 being the measured field units to one pass (§8o), with the interval
24,000–28,000 the measurement allows.

### And a tension this export puts on the table

Laid out, the vertical field is a **power of two** on **6,097** of the
6,579 walls of scenes 0 to 3. Under the withdrawn reading of 16,384 to a
pass, 3,986 of them land on a whole quarter-pass; under the measured
25,900, ninety do.

That is **not** evidence, and the tool says so: a power of two meets the
quarter-pass test under 16,384 for free, which is the very weakness that
made the first reading wrong. The exporter therefore uses the measurement,
because an in-game bisection withdrew 16,384 and nothing here repeats it.
But the arithmetic is recorded beside the law rather than left out, because
the two cannot both be right. **Batch 702:** neither is. It is 128 to the texel (§8bg, §8cb), and the
exporter uses that.

### Limits

~~Nothing here was checked against the running game.~~
**Batch 702:** the renderer's own rules now are: a model of them gives 1,558 race pages to the byte,
with 14,155 walls ([engine doc](../docs/NFSU2_ENGINE.md), "The pixels of the track").
The walls stand and
their spans are clean, which is a shape argument, not the kind of proof the
floors got by watching a centre line run down a carriageway. ~~The vertical
direction is assumed to run from the lower corner up;~~
**Batch 702:** it runs down from the wall's top, where v is `+0x10` / 128 texels;
a negative `+0x18`,
which some walls carry, would flip it and is laid as given.

## 8ae. An attempt to settle the vertical pass in the game, and why it did not

> **Withdrawn by section 8ag.** Both of this section's conclusions were
> wrong. The object *is* a wall -- edge record 707 of scene 2, named by
> bisection -- and the ramps did not fail because the target was wrong but
> because the bit chosen flipped every 256 texel rows on a face that crosses
> eight rows per screen pixel over fourteen pixels. The provenance result
> below stands; the reasoning after it is struck.

Section 8ad laid the walls and left one question: 16,384 to a pass, which
the field values would make whole, or the measured 25,900. This went after
it with a ramp, and came back with an observation that does not answer it
and one warning that saves the next attempt.

### Finding the target

The attract race's obvious building, on the right of the frame, is painted
from **page 150** at `0x5C2560`. Filling that page flat changes exactly
**x 164–237, y 24–58** — 1,451 pixels, the building and nothing else —
while the two pages beside it in the blob change the left-hand cliff and
the road.

Page 150 is 256 × 512, and the twenty-seven walls of scene 2 that name it
all carry `+0x18` = 32,768: **two** passes under 16,384, **1.27** under
25,900. One transition up the wall against two: an easy read.

### What the ramp showed

Three runs, each a bit plane of a ramp over that page, read column by
column up the building:

| ramp | what changed |
|---|---|
| rows, bit 8 (flips every 256) | a boundary **across** the face, between x=200 and x=210 |
| columns, bit 7 (flips every 128) | the whole face one colour |
| columns, bit 3 (flips every 8) | a boundary **across** the face, between x=220 and x=232 |

In all three, **every column of the face is uniform from top to bottom**.
Both page axes vary across the thing and neither varies up it.

### Why that settles nothing

~~Because the thing is not shown to be a wall. A free-standing building in
the middle distance is exactly what section 8x calls an **item**, drawn as
a hardware sprite, and the marked region is a clean rectangle of the kind
a sprite makes. A sprite samples its page by screen position, not by an
edge's `+0x18`, so nothing it does can speak for the wall law.~~

~~So the reading is: **the attract frame's obvious building is the wrong
target**, and the next attempt has to pick a face that the sector graph
says is a wall — an edge whose `+0x2C` names the page being marked, whose
two corners are on screen, and whose page nothing else on that frame
uses — before a ramp on it means anything.~~

Struck. Section 8ag names the edge, shows the region is two projected
quads and not a sprite's box, and reads the vertical off the same page
with a finer bit.

### What the turn does leave

- Page 150 paints that object, measured by a flat fill against a baseline
  at pixel level, which is a provenance result whatever the object is.
- The ramp instrument works on a world page: all three runs changed the
  frame, and the boundaries they drew are legible column by column.
- The vertical pass is **still** 25,900 by measurement and still argued
  against by the field's powers of two. Nothing here moves it either way.

Structural GLB validity is not evidence of correct geometry, and a plausible
shaded preview is not a comparison against the game's renderer.

## 8af. One wall or several: what a run of edges around a building is

A reader looking at the marked frames of section 8ae said the walls there
looked like **several polygons, each with its own orientation and its own
UV**, and that this might be behind the inconsistency the ramps showed. The
observation is right, and the sector graph says something more precise than
the screen could: it says what kind of several.

### The measurement

`wall_run_census()` in `scripts/extract_track.py` walks every sector's edge
ring in order and counts **runs** -- stretches of consecutive edges that
carry a wall page (`+0x2C` not 0). For each consecutive pair inside a run
that names the **same** page it also compares the two edge directions in
the ground plane; a normalised dot product above `COLLINEAR` = 0.999 --
about two and a half degrees apart -- means the two lie flat in one line.
Over the five scenes:

| run length | runs |
|---|---|
| 1 | 1,192 |
| 2 | 261 |
| 3 | 202 |
| 4 | 265 |
| 5 | 71 |
| 6 | 36 |
| 7 | 19 |
| 8 | 8 |
| 9 | 4 |

2,058 runs, 4,184 edges with a wall page, and 866 runs longer than one
edge. Of the 1,034 consecutive pairs that share a page, **133 are
collinear** -- 12.9%.

The share does not depend on where the line is drawn. Over the four scenes
the other wall tests use -- 4,180 edges, 1,030 shared pairs --
`COLLINEAR_SENSITIVITY` records what each threshold admits:

| slack | pairs collinear |
|---|---|
| 0.1° | 94 |
| 1° | 128 |
| 2.563° (the constant) | 133 |
| 5° | 142 |

Fifty times the angle moves the count by half, so 94 is a floor on the
pairs that really are one flat face and 142 a ceiling on anything a
reasonable reading would call one.

### What that means

A run of several edges naming one page is, seven times out of eight, a
**polyline around a building**: edge after edge sharing a texture and
turning a corner between each, every facet facing its own way with
coordinates of its own. Only the remaining eighth is one flat face chopped
into pieces that happen to lie in a line.

Scene 4 is the clean control. It has four wall edges, all naming page 3,
one single run of four, all four consecutive pairs sharing the page -- and
**not one of them collinear**. A closed box: four facets, four directions,
one texture. Sharing a page is not being the same face, and the smallest
scene in the ROM says so on its own.

So the per-edge quad the exporter already lays is the right grain, and that
is the first thing this settles: the decomposition the reader saw is in the
data, not an artefact of the export. The second is a size for a known
defect. Section 8ad records that `u` restarts at 0 on every edge
(`WALL_UV_RESTARTS`), which puts a seam wherever a face continues across an
edge boundary -- and the census says that is exactly the 133 collinear
pairs, not the 1,034 that merely share a page. Everywhere else the restart
is what a facet wants.

### What it does not mean

It does not rescue the ramps of section 8ae. Those were fired at an object
the sector graph never called a wall, and a finer account of real walls
does not make a sprite into one. The vertical pass is untouched: 25,900 by
measurement, 16,384 by the field's powers of two, still undecided.

### Limits of the run census

Collinearity is measured in the ground plane only (`x`, `z`), which is
where the edges live; nothing here looks at the vertical. The threshold is
a choice, and the table above is there so that choice is visible rather
than buried in a constant. Runs are counted along the ring from its first
edge, so a run that wraps past the last edge is counted as two -- the
same-page and collinear tests do wrap, the run lengths do not, which can
only understate the long runs. The census reads the decoded sector graph of
five scenes, so it is a statement about them and not about all 28 tracks.
And as above, no part of this was checked against the running game.

## 8ag. The vertical pass, measured on a wall the game named

> **Corrected by section 8ah.** Everything below about *which* face edge 707
> paints, and therefore the number 225,000, is wrong: 707 paints the
> **right** block, not the left one, and the left face belongs to another
> edge whose page was rewritten by the same ramp. What stands is the
> identification of 707, the argument that the object is a wall, and the
> finding that section 8ae's ramps were too coarse. The measurement is
> redone in 8ah on that wall drawn alone.

Section 8ae fired three ramps at the attract frame's building, read them as
varying across the face and never up it, concluded the object was a
hardware sprite and stopped. Every part of that after the flat fill was
wrong. This section names the wall, shows why the ramps looked flat, and
reads the vertical off the same page.

### The target is a wall, by three independent arguments

**Nothing else can reach the page.** In scene 2, page 150 is named by **42
boundary edges** and by **no sector field at all** — not a floor, not a
ceiling, not the second index. Items cannot reach it either: scene 2's item
pictures come from a directory of their own at `0x1F2B38`, 155 records, and
every one of their data runs lies inside `0x1E25F8`–`0x1F2138`. The page is
at `0x5C2560`. A sprite has nowhere to read those bytes from.

**The marked region is not a box.** A flat fill marks 1,534 pixels in
`x 164–237, y 24–59`, and their shape is two quads: a left face whose top
edge climbs from `(164, 31)` to `(214, 24)` and whose base climbs from
`(164, 44)` to `(204, 41)`, and a right face of constant extent, `y 24–58`,
from `x 214` to `x 237`. Sloping edges of two different slopes meeting at a
corner are what a projected quad looks like; a hardware sprite's region is
a rectangle.

**The game names the edge.** Blanking the `+0x2C` of candidate edges in a
patched copy and bisecting on whether the box changes — seven runs, each
against a baseline captured the same way — leaves **edge record 707**,
sector 163. ~~It accounts for 680 of the 1,534 pixels: the left face. The
right face is a second edge in the complement, not yet named.~~ Struck: it
paints the **right** block, as section 8ah shows by drawing it alone, and
"680 pixels" was the arithmetic of a box holding several walls.

### Why the ramps looked flat

A bit plane of the page's row index paints a band every `2^bit` texel rows.
The face crosses **eight texel rows per screen pixel** and is **fourteen
pixels tall**, so it crosses about 112 rows in all. Section 8ae used bit 8,
which bands every 256 rows: over 112 rows it cannot change once. Bit 5
bands every 32 rows and bit 4 every 16, and both show the variation at
once — in **diagonals parallel to the roofline**, which is exactly what
lines of constant texture row look like on a receding wall.

| bit | half period | bands down the face at `x = 164` | crossings |
|---|---|---|---|
| 8 | 256 rows | one | 0 |
| 5 | 32 rows | 4, 4, 4, 2 px | 3 |
| 4 | 16 rows | 2, 2, 2, 2, 2, 2, 1, 1 px | 7 |

Bits 4 and 5 agree on the rate to the pixel: 32 rows per 4 px and 16 rows
per 2 px are both **8.0 texel rows per screen pixel**.

### `+0x18` drives it, forced in the cartridge

| `+0x18` on every edge | rows per screen pixel | the face |
|---|---|---|
| 0 | 0 | one flat colour, 0 crossings on every column |
| 49,152 (as shipped) | 8.0 | bands 4 px at bit 5 |
| 65,535 | 10.67 | bands 3 px at bit 5 |

65,535 / 49,152 = 1.3334 and 10.67 / 8.0 = 1.3338: the rate follows the
field to a third of a per cent, and zeroing the field removes the vertical
coordinate entirely. That is the field proven on a wall, which is what
sections 8k to 8ae never had.

### ~~The pass~~

~~Edge 707 carries `+0x18` = 49,152 and crosses **112 texels** over its whole
14-pixel height. The page is 256 × 512, so a full pass up it is 512 texels,
and **one pass ≈ 225,000 of `+0x18`**.~~

~~The second face in the same frame, wearing the same page, runs at 6.4
texels per pixel over 35 pixels — 224 texels — which no single constant
reconciles with the first unless the wall's own height enters.~~

Both struck. The 112 texels were read off the **left** face, which edge 707
does not paint; the "disagreement" between the two faces was two different
walls being compared as if they were one. Section 8ah redoes the
measurement with the wall drawn alone, and the disagreement dissolves: on
that wall the band count is the same on every column, at two field values,
two ramp bits and two frames.

### Two bounded negatives from the same frame

- Overwriting page 150's directory record at `+0x1E` and `+0x1F` — the
  log2 of its height and width, 9 and 8 — leaves the frame **byte-identical**.
  So the wall's vertical scale is not taken from the page's size at draw
  time, unlike the horizontal, which section 8n reads as shifted by log2 of
  the height.
- Overwriting edge 707's own `+0x08` and `+0x0C` tops, and its `+0x3A`,
  changes the frame elsewhere but leaves **this face's screen extent and
  band rate untouched**. Section 8v already recorded that nothing is known
  to read `+0x08`/`+0x0C`; this adds that whatever sets this wall's extent,
  those two fields of this record do not.

### Limits

One wall, one frame, one page. The emulator is mGBA 0.11-219; nothing here
is physical-console evidence.

## 8ah. The same wall, drawn alone, and what the pass really is

Section 8ag measured a face and attributed it to edge 707. It was the wrong
face. Drawing 707 **alone** fixes that, brackets the pass properly, and
turns up the reason the mistake was possible at all.

### Why a marked page does not mark one wall

A fill or a ramp writes a **byte range**, and the wall pages share bytes.
Over the 194-record directory, **94 of the 159 wall pages have a declared
`width × height` that runs past the next page's offset**; for the 35 floor
pages the figure is **zero**. Page 150's declared extent, `0x5C2560` for
`0x20000` bytes, covers part of pages 147 and 148 and all of 149, 151, 152,
153, 154, 155 and 156. So "fill page 150 and see what turns blue" marks ten
pages, and any wall wearing one of them answers.

On top of that, the renderer has no depth buffer: in the box of section
8ag, blanking edge 707 changes the pixels **and** so does blanking edge 620
(sector 145, page 135), because they are drawn one over the other. A test
that asks "did the box change" cannot tell a visible wall from the one
behind it.

### Isolating one wall

Blank the `+0x2C` of every edge that could answer to the fill — the other
41 edges wearing page 150 and the 82 wearing 147, 148, 149 or 151, **123 in
all** — and leave the rest of the city standing. Then exactly one wall is
marked. (Blanking *every* edge instead wrecks the scene: the frame changes
everywhere and 707's wall is not drawn at all.)

Edge 707 alone marks **752 pixels, `x 214–237`, `y 24–59`** — the right
block. Its top edge falls from `(214, 24)` to `(237, 32)` and its base is
near level, so it is 36 screen pixels tall at its near end and 27 at its
far one.

### The count, and the bracket

`N` crossings of a ramp whose half period is `H` put the traversal in
`[N·H, (N+1)·H)`. On the isolated wall:

| `+0x18` | bit | half period | crossings on most columns | texels |
|---|---|---|---|---|
| 49,152 | 4 | 16 | **14** | [224, 240) |
| 49,152 | 5 | 32 | **7** | [224, 256) |
| 65,535 | 4 | 16 | **19** | [304, 320) |
| 65,535 | 5 | 32 | **9** | [288, 320) |

The count is the **same on every column** — which is what equal `+0x18` and
`+0x1C` demand, and is the control section 8ag lacked — and the four
intervals intersect:

> **one pass = 104,858 – 110,375 of `+0x18`**, over the page's 512 rows:
> **204.8 to 215.6 of the field per texel**

That is section 8o's "about 200 per texel" sharpened, and it refutes
16,384, 25,900 **and section 8ag's own 225,000**. No power of two lies in
the interval: 98,304 is below it, 114,688 above.

### The distance control

At frame 30 the same wall is a different size — 36 columns wide instead of
24, 16 to 34 pixels tall instead of 27 to 36 — and the bit-4 count is still
**14**. The texels a wall wears are a property of its field, not of how big
it happens to be on screen. A measurement that changed with distance would
have been the projection's scale, not the texture's.

### What this costs the export

`WALL_V_PER_PASS` goes from 25,900 to **107,600**, the middle of the
bracket: the walls' vertical texture is laid about **4.2 times** finer than
the previous revision, and about half as fine as section 8ag's 225,000.
`WALL_V_REFUTED_PASSES` now carries all three.

### Limits

Still one wall, one page, one scene, and an interval rather than a number:
the bands are counted in whole crossings, so the bracket cannot be narrower
than one half period at each end. A second isolated wall, on a page of
another height, is what would test whether the constant is the page's or
the format's — and whether the per-texel figure is the real invariant.
Section 8ai does that test, by a shorter route than finding a second wall.

## 8ai. The page swapped under the wall: there is no pass, only a texel

The test section 8ah asked for was a second wall on a page of another
shape. The attract race offers none: of the short pages, the four with no
byte clash are on screen at none of the frames 0, 30, 60, 90, 150, 210,
270, 330, and the five busiest show 22 pixels at frame 0 and a ten-pixel
sliver at 390. So instead of finding another wall, **give the wall we have
another page**. Its `+0x2C` is one byte; the geometry, the field and the
frame all stay as they are.

### The same wall, three pages

| page | size | other edges wearing it | bit 5 | bit 4 |
|---|---|---|---|---|
| 150 | 256 × 512 | 41 | **7** | **14** |
| 37 | 64 × 128 | 1 | **7** | **14** |
| 46 | 128 × 64 | 2 | **7** | **14** |

Identical, on every column, for a page sixteen times smaller and for one
whose two axes are swapped. A rule of the form "so many field units to one
**pass** of the page" would have had to change by a factor of four between
the first row and the second. It does not change at all.

> **What `+0x18` buys is a TEXEL, not a fraction of a page.** The page's
> size enters only when texels are turned into texture coordinates.

So the exporter's `up` becomes `+0x18 / 208 / rows` rather than
`+0x18 / 107,600`, which for the 512-row page it was measured on is the
same number, and for every other page is not.

### The constant, narrowed

Bit 3 bands every 8 texels, which on this wall is under a screen pixel, so
its count aliases: 23 to 29 crossings across the columns. Aliasing can only
**lose** a crossing, never invent one, so its largest count is a lower
bound and is used as nothing else:

| bound | from |
|---|---|
| texels ≥ 232 | bit 3, 29 crossings, on the columns where it did not alias |
| texels < 240 | bit 4, 14 crossings |

With `+0x18` = 49,152 that is **204.8 to 211.9 of the field per texel** —
`WALL_V_PER_TEXEL_RANGE` — and `WALL_V_PER_TEXEL` is 208, the middle of it. The pass that implies for
a 512-row page, 106,496, sits inside the bracket section 8ah measured, so
the two readings agree where they overlap.

### A static law this puts in a new light

Over the five scenes, on **210 of 242** (page, scene) pairs the commonest
`+0x18` is the page's **width × 128**, and that exact value is carried by
**3,407 of the 4,184 walls — 81%**.

If the field bought a texel for 128, a canonical wall would show exactly
`width` texels: one pass over the page's width. It buys one for 208, so a
canonical wall shows 0.615 of that. Either the canonical value is not one
pass of anything, or something scales by 13/8 between the designers'
number and the renderer's. **Nothing here explains it**, and it is recorded
because it is the sharpest open thread the vertical has left.

### Limits

The swap changes the page the wall samples, not the renderer: it shows that
the traversal does not depend on the page's size, which is a statement
about this wall's arithmetic and not a proof that every wall's is the same.
The constant is still measured on one wall at one frame of one scene. And
the per-texel figure is an interval; 208 is the middle of it, and the next
thing that would narrow it is a wall tall enough on screen for bit 3 not to
alias.

## 8aj. Where the 13/8 is not

Section 8ai left one number unexplained. The commonest `+0x18` for a page is
its **width × 128**; the field buys a texel for about **208**. If it bought
one for 128, a canonical wall would show exactly `width` texels — one pass
over the page's width — and the convention would explain itself. The ratio is
about **13/8**, and this section rules out two places it could have been
hiding and names the one that is left.

### Not the wall's height

Same isolated wall, same ramp, three fields patched one at a time:

| patched | the wall on screen | crossings at bit 4 |
|---|---|---|
| nothing | 27–36 px tall | **14** |
| `+0x08` and `+0x0C` tops, −896 → −1800 | 35–36 px, every column at the viewport's top | **10** |
| `+0x38`, the floor | unchanged | **14** |
| `+0x3A`, the ceiling | unchanged | **14** |

The middle row is the test. Raising the top makes the wall taller in the
world, and the count falls — but not nearly far enough for the height to be in
the arithmetic. If the texels went as `1/height`, a wall 1.67 times taller
would show 141 of them over its whole face and about 85 over the 36 pixels the
viewport leaves, which is **5** crossings. If the count is a property of the
field alone, the taller wall still carries ~236 texels over a face that is now
about 45 pixels, of which 36 are visible: **11 or 12**. The reading is 10, and
the spread across columns runs 9 to 12.

> **The wall's height does not enter.** What changed is the clipping, not the
> rate.

Two smaller things fall out. `+0x08` and `+0x0C` set this wall's extent, which
confirms section 8l in the game on a **second** wall; and `+0x38` and `+0x3A`
do not — the same negative section 8ag reported, but from the right face this
time.

### Not the texture path

The edge setup handles the two scales twenty bytes apart, and the asymmetry is
plain in the instructions:

```
    0814A40C  add  r3, ip, r6, lsl r3     the HORIZONTAL, shifted by log2 h - 1
    0814A410  str  r3, [r5, #0x14]
    0814A420  ldr  r2, [r7, #0x18]        the VERTICAL
    0814A424  add  r2, r2, r0             an additive offset, and nothing else
    0814A428  str  r2, [r5, #0x1c]
```

That is the instruction-level reason the page swap of section 8ai came back
identical three times: on the vertical path there is no page term to change.
The measurement and the disassembly agree, which neither did alone.

From there to a texel the arithmetic carries no free constant either. The span
setup takes the coordinate `>> 8`, multiplies by the reciprocal table's
`2^24 / ((z >> 4) + 1)` and shifts `>> 4`; the span loop shifts `>> 15`. Net:

> **`texel = coord / (8 × ((z >> 4) + 1))`**

Every shift is an instruction, and 2^24 ÷ 2^8 ÷ 2^4 ÷ 2^15 = 2^-3 is the whole
of it.

### So it is in the projection

The texture path is exonerated end to end and the height is out, so the factor
between the designers' `width × 128` and the renderer's 208 lives in the
**vertical projection's own scale** — exactly where section 8q put the factor
it could not round, and where section 8u reads
`screen_y = horizon + h × F / (v + 1)` with `F` = 150 during a race.

The discriminating experiment is therefore to change `F` and re-count. It is
not as cheap as it sounds: `F` is re-asserted every frame, and it is **not**
written by an immediate — there is no `mov rX, #0x96` anywhere in the ROM as
ARM, and none in `0x140000`–`0x160000` as Thumb, so the value reaches the view
struct from a table or a literal that still has to be found.

### Limits

Everything here is one wall, one frame, one scene again. The height test rests
on reading a clipped count against two predictions rather than on an unclipped
measurement, which a wall that stays inside the viewport when it grows would
improve. And "it is in the projection" is where the elimination points, not
something measured: nothing here has changed `F` and watched the count move.
Section 8ak does that, and the projection fails the test too.

## 8ak. The view structure, and the focal length is not it either

Section 8aj eliminated the wall's height and the texture path and pointed at
the projection's own scale. This changed that scale in the running game, and
the factor is not there.

### Finding the view structure

The projection must hold three fixed numbers during a race: `cx` = 120 at
`+0x08`, a near plane of 64 at `+0x10`, and `F` = 150 at `+0x1C`. Three values
at three offsets is a signature, and scanning the core's memory for it finds
**one** structure:

> **the view is at IWRAM `0x03000080`**, and `F` is the halfword at
> **`0x0300009C`**

The halfword 150 appears four times in all of IWRAM, and this is the only one
with 64 twelve bytes before it and 120 twenty bytes before it. Section 8t read
those three offsets out of the instructions; this is the structure they were
reading.

### Holding it

`F` is re-asserted every frame, so it has to be **held**: written before each
frame rather than once. Held for four frames on the isolated wall of section
8ah, with the same bit-4 ramp:

| `F` held | read back each frame | the wall on screen | crossings |
|---|---|---|---|
| 75 | 79 | 11–20 px | 13 |
| 100 | 104, 100, 100, 104 | 13–25 px | 13 |
| 120 | 124, 120, 120, 120 | 14–31 px | 14 |
| 150 (shipped) | 150 | 28–36 px | **14** |
| 160 | **150**, 160, 160, 160 | 28–36 px | 14 |
| 200 | **150**, 200, 200, 200 | 28–36 px | 14 |
| 300 | 300 | 27–36 px | 14 |

Two things to read off it. **`F` is clamped at 150 from above**: a larger value
is overwritten with 150 on the first frame and the frame renders at 150, which
is why 160, 200 and 300 are pixel-identical to the shipped run. Below 150 the
hold takes, with the game nudging it up by four once — the ramp section 8t saw.

And the useful one: **halving `F` halves the wall on screen and leaves the
texture traversal alone.** At `F` = 75 the wall is 11 to 20 pixels tall instead
of 28 to 36, and the count reads 13 against 14. That difference is the ramp
aliasing, not the traversal: 236 texels over 11 pixels is 21 texels a pixel, so
bit 4's bands are three quarters of a pixel wide and crossings are lost. A
count that followed `F` would have halved, to 7.

> **The focal length is not the factor.** It scales the wall on the screen and
> not the texture on the wall.

### What is left

Three eliminations now: not the page (8ai), not the wall's height, not the
texture path (8aj), not the focal length. What remains is the one hop still
not disassembled — **how a corner's vertical texture coordinate is built.**

It must be proportional to the depth. The texel count does not vary with depth
(section 8ah's distance control) while `texel = coord / (8 × ((z >> 4) + 1))`
does, so `coord` has to carry a `z` that cancels. Writing
`coord = +0x18 × z / A`, the measured 232 to 240 texels at `+0x18` = 49,152
puts

> **`A` between 409.6 and 423.7** — and no power of two lies in it either.

That `A` is the 13/8, and it lives in whatever instruction multiplies the
vertical scale by the depth. Finding it is the next step, and it is now a
search for one multiply rather than a question about the whole renderer.

### Limits

The clamp is read from seven held values at one moment of one race; nothing
here says where the clamp is in the code, or whether it is a clamp rather than
a per-frame re-assertion that happens to win. The `F` = 75 reading is a count
on an aliasing ramp, which is why the argument rests on the direction and size
of the change rather than on the count alone. And `A` is inferred from the
measurement and the shifts, not read from an instruction.

## 8al. The 128 is an instruction, and a correction to section 8aj

Looking for the multiply that section 8ak pointed at turned up the **128**
instead — the one the data carries as the canonical `+0x18` = page width × 128
on 81% of walls.

### Where it is

The wall path calls `0x0814BC60` from `0x0814B384`, and that routine opens by
taking two signed halfwords out of its third argument and shifting **both**
left by seven:

```
    0814BCB4  ldrsh ip, [r2, #4]
    0814BCBC  ldrsh r4, [r2, #6]
    0814BCC0  lsl   ip, ip, #7
    0814BCD8  lsl   r4, r4, #7
```

Two texture bases, one per direction, each multiplied by 128. The same pair
turns up in the edge setup of section 8n — `+0x04` and `+0x06` of an eight-byte
record reached through the context's `+0x48` — where they are **halved**
instead, by `lsl #16` then `asr #17`. Two stages treat the same pair
differently, which is worth knowing before either is quoted as the unit.

> **The designers' × 128 is an instruction, not a habit.**

### What it would make the law, and what is still missing

If the vertical ran in those units — a coordinate of `(base + V) << 7`, read as
one texel every 2^15 — then one texel would cost **256** of the field, and a
canonical wall would show exactly half the page's width in texels. The
measurement says **205 to 212**. So the gap between the convention and the
renderer is no longer the 13/8 of section 8ai but about **1.21**, and it is
still open: 192 texels is what 256-per-texel predicts for this wall, against a
bracket of 232 to 240 that four runs agree on.

### ~~A correction to section 8aj~~

~~Section 8aj said the texture path carries no free constant, reading the chain
`>> 8`, `2^24 / ((z >> 4) + 1)`, `>> 4`, `>> 15` out of the span routine at
`0x0814BB00` and its texel loop. **That chain is not shown to be the wall's.**
No branch anywhere in the 20 KiB blob reaches the texel loop's address, and the
wall path calls `0x0814BC60` instead.~~

Withdrawn by section 8am: the chain **is** the wall's. Two mistakes made it
look otherwise, both mine, and both are named there.

The measurements are untouched either way. The page swap, the height test and
the focal-length hold are runtime results and stand as they are.

### Limits

Two instruction addresses and a call, read out of the cartridge and checked
against its bytes; nothing here was patched and watched. What the eight-byte
record at the context's `+0x48` is, and which of its two readings the wall uses,
is not decided. And the 1.21 is a ratio between a measurement and a law that
has not been shown to be the wall's own.

## 8am. The overlay's call graph, and section 8al withdrawn

Section 8al claimed the span chain of section 8aj was not on the wall's path.
It is. The claim rested on two mistakes, both mine, and the way to settle such
a question properly is to build the call graph rather than to grep for one
address.

### The graph

Every `bl` in the 20 KiB overlay that lands inside it, against every routine
entry (a `push` that saves `lr`): **47 routines, 47 internal calls.** The hub
is `0x0814B150`, and it **calls itself** — the portal walk of section 8s. Per
sector it calls, in order:

| it calls | which is |
|---|---|
| `0x0814A15C` | the edge setup — the `+0x18` copy of section 8aj lives here |
| `0x0814AFA8` (twice) | the wall drawer of section 8v |
| `0x0814BC60` (twice) | the span emitter — the `lsl #7` pair of section 8al |
| `0x08149728`, `0x081498F4`, `0x0814AA98`, `0x0814DB98` | the rest of a sector's work |

and `0x0814BC60` in turn calls `0x0814BB00`, the span setup, and `0x0814DDC8`,
the texel loop — which `0x0814BB00` also calls.

> ~~**The wall's path is `0x0814B150` → `0x0814BC60` → `0x0814BB00` →
> `0x0814DDC8`.**~~ Struck by section 8as: that path is the **floor's and the
> ceiling's**. The hub's two calls to the emitter are those two surfaces, and
> a wall's spans do not go through it.

### The two mistakes

**Section 8p's ROM address for the texel loop is wrong.** It reads
`IWRAM 0x0300506C (ROM 0x014BDC8)`; the loop is at **`0x0814DDC8`**,
instruction for instruction — `rsb r5, r5, #0xf`, `and lr, r8, r2, asr r5`,
`add lr, lr, r0, lsr #15`, `ldrb r6, [sb, lr]`, `add fp, fp, #2`. The quoted
offset is out by `0x2000`. Looking for branches to the wrong address naturally
found none.

**And the walk started at the wall drawer**, whose only call **leaves the
overlay**: `0x08149060`, the module base that section 8s identified as the
dispatcher the ROM reaches this code through by index. So a walk started there
finds nothing inside the overlay — not because `0x0814AFA8` is a leaf, but
because its one edge goes out through a table. It prepares a wall and returns;
the hub emits it.

### What the wall drawer actually does with the page

Worth recording, because it is more than section 8v took down:

```
    0814B0C4  ldrh r3, [r6, #0x2c]     the edge's page index
    0814B0D0  add  r3, r3, r3, lsl #3
    0814B0D4  lsl  r3, r3, #2          x 36 -- a directory record
    0814B0D8  ldrh r0, [r2, r3]        the record's own index, its +0x00
    0814B0E4  add  r3, r1, r0, lsl #3  r1 = ctx+0x48: an EIGHT-BYTE table
    0814B0EC  ldrh r3, [r3, #2]
    0814B0F4  add  ip, ip, r3, lsl #2  x 36 again -- step the record on
    0814B0F8  ldrb r2, [ip, #0x1e]     log2 height
    0814B104  ldrb r1, [ip, #0x1f]     log2 width
```

So the record whose log2s are read is **not necessarily the one `+0x2C`
names**: it is stepped on by an entry of an eight-byte table, indexed by the
named record's own index. A zero index is the "nothing to draw" exit, which is
the `0 = no wall` of section 8d read out of the code.

The renderer's context is at **IWRAM `0x030000C0`** — found by its `+0x20`
holding the scene's own texture directory, `0x0865A584` — and its `+0x48`
points into EWRAM at `0x02011B14`. For pages 147 to 151 those eight-byte
records read as **zero** at the attract frame, so for them the step is nil and
the record used is the record named.

### Limits

The graph counts direct `bl`s only: a call through a register or a table would
not appear, and the overlay is entered by index from the main ROM exactly that
way (section 8s), so "47 calls" is the internal graph and not the whole truth.
The eight-byte table was read at one moment of one race; whether it is filled
later, or indexed by something other than the record's own index, is not
established. And nothing here explains the 1.21 of section 8al — the chain
being the wall's puts it back on the table, it does not close it.

## 8an. Inside the span emitter: the masks, the descriptor, and the hop left

With the path settled, this reads `0x0814BC60`, the routine the hub calls to
emit a wall's spans.

### The two masks, and what they confirm

The emitter takes the log2s the wall drawer stored for it and builds the two
masks the texel loop ANDs with:

```
    0814BD10  ldrh r2, [r6, #0x24]     log2 HEIGHT
    0814BD1C  add  r3, r3, #0xf        + 15
    0814BD24  lsl  r3, r2, r3
    0814BD28  ldrh r1, [r6, #0x26]     log2 WIDTH
    0814BD2C  sub  r3, r3, #1          (1 << (H + 15)) - 1   -- the row mask
    0814BD34  lsl  r2, r2, r1
    0814BD3C  sub  r2, r2, #1
    0814BD40  lsl  r2, r2, r3          ((1 << W) - 1) << H   -- the column mask
```

One texel is 2^15 of a coordinate, so a row mask of `2^(H+15) − 1` means the
vertical coordinate **wraps at 2^H texels** — the page's own height.

That is worth more than it looks. Every measurement from section 8ah onward
divided the texels a wall crosses by the page's rows to get "a pass", on the
strength of the addressing. Here the wrap is in an instruction, for this
routine, on this path.

### The span descriptor

The emitter fills a descriptor at `sp+0xA8` and hands it to the span setup;
both it and the texel loop read these fields:

| offset | what |
|---|---|
| `+0x00` | log2 height |
| `+0x04`, `+0x08` | the row and column masks above |
| `+0x10` | one over the span's length, from the reciprocal table |
| `+0x14` | the page's pixels |
| `+0x18` | the destination |
| `+0x1C` | the pixel count |
| `+0x20`, `+0x24` | the two coordinates |
| `+0x28`, `+0x34` | the depth at each end |
| `+0x2C`, `+0x30` | the two coordinates at the far end |

### The hop that is left

The coordinates at `+0x20` and `+0x24` come from `0x0814B8F8`, which the
emitter calls twice — once with 1 and once with 0, the two sides. That routine
walks a ring of **24-byte corner records** (`add r3, r4, r4, lsl #1` then
`lsl #3`) and interpolates two of their fields, `+0x10` and `+0x14`, by
dividing through the span in y:

```
    0814BA00  ldr r3, [r6, #0x10]      this corner
    0814BA08  ldr r0, [r7, #0x10]      the next
    0814BA10  rsb r0, r3, r0
    0814BA14  bl  #0x814da80           divided by the y span
    0814BA18  str r0, [r5, #0x14]
    0814BA1C  ldr sb, [r6, #0x14]      and the same for +0x14
```

So **a corner's two texture coordinates are the 24-byte record's `+0x10` and
`+0x14`** — the record section 8u found the vertical projection emitting. Who
writes those two is the remaining hop, and it is where the bases the emitter
shifts by 7 and the edge's `+0x18` have to meet.

### Limits

This is reading, not running: every address here is checked against the
cartridge's bytes and none of it has been patched and watched. The emitter has
a second path for spans of 32 pixels or fewer, at `0x0814BF00`, which is not
read here. And the 1.21 is untouched — this section maps the road to it.

## 8ao. The producer of a corner's texture pair, and where the 128 cancels

The hop section 8an named is the per-edge projection at `0x0814A15C` — the
routine sections 8t and 8u read for the screen coordinates. It fills the
24-byte corner record, and two of its stores are the pair:

| the record | what the projection writes |
|---|---|
| `+0x00` | the corner's screen x |
| `+0x04` | the screen y of the **floor** |
| `+0x08` | the screen y of the **ceiling** |
| `+0x0C` | `recip[v]`, straight out of the table |
| `+0x10`, `+0x14` | the two **texture coordinates** |

### The three steps, twice

The pair is built in two blocks of identical shape, whose four shifts sit at
`0x0814A674`, `0x0814A6A4`, `0x0814A714` and `0x0814A730` — two coordinates in
each of two blocks, each doing the same three things:

```
    0814A660  ldr r2, [sp, #0x28]      the field
    0814A664  lsl r0, r2, r3           shifted left by a variable amount
    0814A674  asr r0, r0, #7           and back down by SEVEN
    0814A68C  bl  #0x814dafc
    0814A690  str r0, [r8, #0x10]
```

and the helper at `0x0814DAFC` is the perspective divide in its smallest form:

```
    0814DAFC  push {r4, lr}
    0814DB00  ldr  r2, [pc, #0x10]     0x0875B738, the reciprocal table
    0814DB04  ldr  ip, [r2, r1, lsl #2]
    0814DB08  smull r3, r4, r0, ip
    0814DB0C  lsr  r2, r3, #8
    0814DB10  orr  r0, r2, r4, lsl #24   the 64-bit product >> 8
```

so `helper(value, k) = value × 2^24 / ((k + 1) × 2^8)` — a value over a depth,
in 2^16.

### Where the 128 cancels

That `asr #7` is the **counterpart of the emitter's `lsl #7`** (section 8al).
The canonical 128 appears on both sides of the pipeline: the projection
divides a coordinate down by it before the perspective divide, and the emitter
multiplies a base back up by it afterwards. Finding one without the other was
what made the designers' `width × 128` look like it should be the whole law.

### What is not settled, and it is the next question

The two fields feeding those blocks are the edge record's **`+0x20` and
`+0x24`** — which this project's decoder already names `u` and `v`, the
**floor's** affine coordinates of section 8c. So either the corner record
carries the floor's pair, and a wall's own coordinates come from the other
structure the edge setup fills at its `+0x10` to `+0x24` (section 8aj's
table), or those two fields serve both surfaces.

Nothing read so far decides it, and it is exactly the sort of question that
has gone wrong twice in these sections by being answered from the code alone.
The way to settle it is in the game: zero the edge's `+0x20` and `+0x24` on
the isolated wall and see whether the wall's texture moves, or only the floor's.

### Limits

Reading again, not running. The two blocks are structurally identical but were
not proved to be the two sides of one edge rather than two different cases.
The variable shift at `0814A664` is not traced to its source. And the 1.21 of
section 8al is still open: the `<< 7` and `>> 7` cancelling removes one
candidate for it rather than supplying one.

## 8ap. The corner pair is the floor's, settled in the game

Section 8ao ended on a question it would not answer from the code: the edge's
`+0x20` and `+0x24` feed the corner record's texture pair, and those two are
the **floor's** affine coordinates in the decode. Do they serve the wall too?

Three runs on the isolated wall, same ramp, same frame:

| what was zeroed | the frame | the wall's bit-4 count |
|---|---|---|
| nothing | — | **14** |
| edge 707's own `+0x20` and `+0x24` | **byte-identical**, not one pixel | **14** |
| the same pair on all 1,519 edges | **23,153 pixels** change | **14** |

The third row proves the patch lands and the fields are read — the scene's
floors move under it. The second proves this wall does not care: zeroing the
pair on the very edge whose wall is being measured changes **nothing at all**.
And through both, the texture on the wall never budges.

> **The corner record's texture pair is the floor's.** It is not what puts
> texture on a wall.

### Where the wall's own coordinates are, then

Section 8aj's table already had them. The edge setup copies four of the
record's words into the structure it builds:

| from the record | into the structure |
|---|---|
| `+0x10` | `+0x18` |
| `+0x18` — **the vertical scale** | `+0x1C` |
| `+0x14` | `+0x20` |
| `+0x1C` | `+0x24` |

and the span setup at `0x0814BB00` takes two of them as the coordinates to
divide by depth. ~~So the vertical arrives as the structure's `+0x24`, from the
record's `+0x1C`.~~ Struck: section 8aq moved each copy in turn and the
vertical travels through the structure's **`+0x1C`**, from the record's
`+0x18` — the field the measurements had been forcing all along.

That reading is consistent with everything measured: no page term anywhere on
it (section 8ai), no height term (section 8aj), no focal length (section 8ak),
and a `>> 15` at the end for the texel.

### Limits

The second row is a strong negative but a narrow one: it says edge 707's pair
does nothing **at this frame**, which could also be true of a sector whose
floor is not in view. And the 1.21 is still open.

## 8aq. The route proved by moving it: doubling one instruction

Section 8ap read where a wall's vertical travels and guessed wrong about which
word it lands in. This moved it instead.

The edge setup copies two of the record's words with **identical**
instructions, eighteen apart:

```
    0814A420  ldr r2, [r7, #0x18]     the vertical scale
    0814A424  add r2, r2, r0
    0814A428  str r2, [r5, #0x1c]

    0814A438  ldr r2, [r7, #0x1c]     its twin, the far end
    0814A43C  add r2, r2, r0
    0814A440  str r2, [r5, #0x24]
```

Replacing one `add r2, r2, r0` with `add r2, r0, r2, lsl #1` doubles **that
field and nothing else** — a one-word change, the rest of the cartridge
untouched. On the isolated wall:

| what was doubled | bit 5 | bit 4 |
|---|---|---|
| nothing | 7 | 14 |
| `0x0814A424` — the record's `+0x18` into the structure's `+0x1C` | **14** | **29** |
| `0x0814A43C` — the record's `+0x1C` into the structure's `+0x24` | — | **14** |

> **The wall's vertical travels through the structure's `+0x1C`.** Doubling
> the field at its copy doubles the bands exactly, at both bits; doubling the
> twin's copy changes nothing at all.

The second row is the route proved rather than read: the field, the
instruction that carries it, the structure's word, and the bands on the wall,
in one line. The third is section 8o's shut gate showing up on screen — the
far end is only stepped behind a flag set on 9 of 6,722 edges, so on this wall
it is never read.

### Limits

One wall, one frame. Doubling an instruction doubles it for **every** edge in
the scene, so the rest of the frame changes too; what is measured is this
wall's own columns, which is why the isolation of section 8ah matters here as
well. And the 1.21 of section 8al is untouched — this says where the field
goes, not what the constant on it is.

## 8ar. The two blocks are two corners, not two surfaces

The variable shift of section 8ao was the last place the leftover factor could
plausibly have been hiding in what had been read. It is not there, because the
blocks it belongs to are not the wall's.

Section 8ao found the projection building a texture pair in **two blocks of
identical shape**. They are the **two corners of one edge**:

```
    0814A6C8  add  r8, r8, #0x18        step to the next 24-byte record
    ...
    0814A704  ldr  r2, [sp, #0x24]      the NEXT corner's +0x20
    0814A708  ldr  r3, [sp, #0x18]
    0814A70C  lsl  r0, r2, r3
    0814A714  asr  r0, r0, #7
    0814A718  bl   #0x814dafc
    0814A71C  str  r0, [r8, #0x10]
```

The first block reads the edge record's `+0x20` and `+0x24`; the second reads
the **next** record's, saved into the frame at `0x0814A3B0` and `0x0814A3B8`
from `[sp, #0x58]`, the following edge. Two corners, one pair each, and both
pairs are the **floor's** — which is exactly what section 8ap's three runs had
already said from the screen.

> So a wall's coordinates **never pass through the corner records**, and the
> `>> 7` there is the floor's business.

### What that leaves

The structure the edge setup fills — the one whose `+0x1C` section 8aq proved
carries the wall's vertical — goes to the edge stepper at `0x08149FCC` and
reaches the span emitter by a route **not yet read**. The emitter's own
texture bases arrive in its third argument, an eight-byte record whose `+0x04`
and `+0x06` it shifts left by seven; whether that record is the table at the
renderer context's `+0x48` from section 8am, whose entries for these pages
read as zero, is not established.

That is where the 1.21 has to be, and it is now the only unread hop on the
wall's path.

### Limits

Reading, not running. "Both pairs are the floor's" is an inference from the
sources of the two blocks plus section 8ap's runs, not from a patch that moved
the second block alone. And nothing here measures anything — it removes a
candidate.

## 8as. The emitter's two calls are the floor and the ceiling

Following the structure meant reading the hub's two calls to `0x0814BC60`.
They are not two wall passes. They are the two horizontal surfaces, and that
withdraws what section 8am said about the wall's path.

### The first call: a page resolved exactly as the wall drawer resolves one

```
    0814B31C  ldr  r0, [r6, #0x20]      the texture directory
    0814B320  add  r1, r1, r1, lsl #3
    0814B328  lsl  r1, r1, #2           x 36
    0814B324  ldr  r2, [r6, #0x48]      the EIGHT-BYTE table
    0814B32C  ldrh ip, [r0, r1]         the record's own index
    0814B330  add  r2, r2, ip, lsl #3   the entry for this page
    0814B334  ldrh r3, [r2, #2]
    0814B340  add  r0, r0, r3, lsl #2   step the record on, x 36 again
    0814B344  ldrb r1, [r0, #0x1e]      log2 height
    0814B34C  ldrb ip, [r0, #0x1f]      log2 width
```

the same indirection section 8am found in the wall drawer — and `r2`, the
entry of that table, is handed to the emitter as its **third argument**: the
record whose `+0x04` and `+0x06` it shifts left by seven (section 8al).

> **The emitter's texture bases are fields of the page table at the renderer
> context's `+0x48`.** For pages 147 to 151 section 8am read those entries as
> **zero** at the attract frame, so for them the bases contribute nothing.

### The second call: the ceiling, by swapping one word per corner

```
    0814B3DC  ldr  r3, [r2, #8]        the corner's ceiling y
    0814B3E0  str  r3, [r2, #4]        over its floor y
    0814B3E8  add  r2, r2, #0x18       the next corner
```

The same ring of 24-byte records is drawn a second time with each corner's
`+0x08` copied over its `+0x04`. One surface, then the other, from one
projection — which is why both of section 8ar's texture blocks hold the same
pair: a floor and its ceiling share the coordinates and differ only in height.

### What this withdraws, and what is left

Section 8am's "the wall's path is `0x0814B150` → `0x0814BC60` → `0x0814BB00` →
`0x0814DDC8`" is **the floor's and the ceiling's**. A wall's spans do not go
through the emitter at all.

And the reason no call chain reaches a wall's own emission is already on
record: the wall drawer's **only** call leaves the overlay, for the dispatcher
at `0x08149060` that the ROM reaches this code through **by index** (section
8am). So the next step is not another `bl` to follow — it is the index the
drawer passes, and the table it indexes.

### Limits

Reading, not running: nothing here was patched. Which of the two calls is the
floor and which the ceiling rests on the swap loop's direction — `+0x08` over
`+0x04` — and on section 8g's reading of those two fields, not on a frame. And
this says where a wall is **not** drawn; where it is drawn is section 8at.

## 8at. The wall's own rasteriser

Section 8as left one thing to follow: the index the wall drawer passes to
`0x08149060`. There is no index. **`0x08149060` is an ordinary routine** —
`push {r4, r5, r6, r7, r8, sb, sl, lr}`, `sub sp, sp, #0xe0`, four arguments —
and the wall drawer calls it the way anything calls anything:

```
    0814B118  mov r0, r8               the wall's structure
    0814B120  mov r1, r4
    0814B124  ldrh r2, [r6, #0x2e]     the edge's flags
    0814B128  mov r3, ip
    0814B12C  bl  #0x8149060
```

The overlay's call graph had missed it for one reason: the blob was taken to
begin at `0x14915C`, and this routine sits `0xFC` bytes before that. Calling
it "the dispatcher" was a guess from its address, and it is withdrawn.

### It is the wall's emitter, and the wall has its own texel loop

`0x08149060` ends by calling `0x0814DB24`, which is **not** the loop sections
8p and 8am read. It is the wall's:

```
    0814DB5C  and  r3, r8, r4, lsr #15    index = (coordinate >> 15) & mask
    0814DB60  ldrb r2, [r0, r3]           one column's bytes
    0814DB64  ldrb r3, [r6, r3]           the next column's, SAME index
    0814DB68  orrs r3, r3, r2, lsl #8     combined into a halfword
    0814DB6C  strhne r3, [r1]             two screen pixels at once
    0814DB70  add  r1, r1, lr             down one screen row
    0814DB74  add  r4, r4, r7             the coordinate, by a constant
    0814DB78  subs ip, ip, #1
    0814DB7C  bne  #0x814db5c
```

Four things fall out of eight instructions, and every one of them matches what
the game had already shown:

- **One coordinate, not two.** The floor's loop combines a row and a column
  (section 8p); a wall's indexes with a single value. A wall is a column of
  one texture column.
- **It steps by a constant** — `[r0, #0x18]` — so the vertical mapping is
  **affine down the wall**, which is why the texel count never varied with
  depth (section 8ah) and why `+0x18` doubled it exactly (section 8aq).
- **One texel is 2^15** here too, and the wrap is a mask at `[r0, #0x2C]`
  rather than the page's log2 — so nothing about a wall's vertical passes
  through the page's size, which is the page swap of section 8ai explained at
  the instruction level.
- **Two screen columns at a time.** Two byte arrays are read at the same
  index and packed into a halfword, and the destination steps by a screen
  row. That is the mode-4 write the whole renderer is built around.

> **The wall's path is `0x0814B150` → `0x0814AFA8` → `0x08149060` →
> `0x0814DB24`.**

### Limits

Reading, not running. Which of `[r0, #0x10]` and `[r0, #0x14]` is the left
column and which the right is not established. The per-pixel step is section
8au. The emitter at `0x08149060` is 1,360 bytes and only its call sites have
been read here.

## 8au. The step, and what the canonical value means

The texel loop's per-pixel step is `[r0, #0x18]`, which the emitter writes at
`0x08149528` from `ip`. There are **two branches** that set `ip`, and the
simple one gives the law the data has been hinting at since section 8ai.

### The simple branch

```
    08149484  ldr r3, [r6, #0x18]      the structure's +0x18 -- zero in the data
    08149488  mov r1, r4              the pixel count
    0814948C  ldr r0, [r6, #0x1c]     the structure's +0x1C -- the VERTICAL
    08149490  lsl r5, r3, #8          the starting coordinate
    08149494  bl  #0x814dad4
    08149498  mov ip, r0              the per-pixel step
```

and `0x0814DAD4` is one of three helpers that all multiply by the same
reciprocal table and differ only in the shift they finish with:

| helper | final shift | what it computes |
|---|---|---|
| `0x0814DA80` | `>> 24` | `a / (n + 1)` |
| `0x0814DAD4` | `>> 16` | `a × 256 / (n + 1)` |
| `0x0814DAFC` | `>> 8` | `a × 65536 / (n + 1)` |

So the step is `V × 256 / (n + 1)`, the coordinate travels `n/(n+1)` of
`V × 256` over the wall's `n` pixels, and the loop takes `coordinate >> 15`:

> **a wall crosses `V / 128` texels** — 128 of the field per texel.

And with the canonical `+0x18` = **page width × 128** (section 8ai, 81% of
walls), that is exactly `width` texels: **one pass across the page's width**.
The convention is this branch's law, written in the data.

### But the measured wall does not take it

Four runs measured **205 to 212** of the field per texel (section 8ai), not
128. The ratio is about **1.63** — the 13/8 this project has been chasing
since the convention was noticed, and it is now located: the measured wall
takes the **other** branch, at `0x08149458`, which runs a depth through the
reciprocal table with two more frame slots before dividing by the pixel count:

```
    08149458  ldr ip, [sp, #0x38]
    08149460  mul r2, r0, r3           r0 = table[...]
    08149468  mul r0, lr, r0
    08149470  asr r5, r2, #8
    08149474  rsb r0, r5, r0, asr #12
    08149478  bl  #0x814da80           / (pixel count + 1)
```

Which branch a wall takes turns on `[sp, #0x10]`. ~~The measured wall takes
the other branch.~~ Struck by section 8av: it does not.

### Limits

Reading, not running: no branch was patched and watched, and which one the
measured wall takes was an **inference from the discrepancy** rather than an
observation — section 8av reads the selector and the inference was wrong. `[sp, #0x34]` and `[sp, #0x38]` are not identified. What is solid
is the simple branch's arithmetic, instruction by instruction, and that it
makes the canonical value mean one pass across the page's width — which is the
first time that convention has had a meaning rather than a share.

## 8av. The selector is the gate section 8o already measured

The branch turns on `[sp, #0x10]`, and the emitter sets it from its **third
argument** in two instructions:

```
    0814B124  ldrh r2, [r6, #0x2e]     at the call, the edge's flags
    ...
    081490AC  and  r2, r2, #0x80       bit 7, and nothing else
    081490B0  str  r2, [sp, #0x10]     the branch selector
```

**Bit 7 of `+0x2E`** — the gate of section 8o, measured there as set on 9 of
the 6,722 edges of all five scenes, and here on **1 of scene 2's 1,519 edge
records**. So essentially every wall in the cartridge takes the **simple**
branch.

Including the one every measurement was made on: edge 707's `+0x2E` is
`0x1102`, bit 7 **clear**.

### Which corrects section 8au

That section inferred, from the 1.63 between its reading and the measurement,
that the measured wall must take the perspective branch. It does not. The
inference is withdrawn, and the factor is somewhere else.

The remaining candidate is now specific. The step is divided by a pixel count,
and between computing it and calling the loop the emitter **clips**:

```
    081494B8  rsb r3, r1, r0, lsr #14
    081494BC  rsb r4, r3, r4            shorten the count
    081494C0  mla r5, ip, r3, r5        and advance the coordinate by step x rows
    081494D4  rsbge r3, r0, sl, asr #14
    081494D8  rsbge r4, r3, r2          the other end
```

So the count the step was computed with and the count the loop runs are **not
the same number**, and what the wall shows is a part of what the step was
scaled for. ~~That block is where the 1.63 has to be.~~ Struck by section 8aw:
the clip conserves the mapping and cannot be it.

### Limits

Reading, not running. Section 8o's gate count and this one differ in scope —
nine edges over five scenes there, one over scene 2 here — and neither has
been watched on screen. Nothing here measures the clip; it names it.

## 8aw. The clip conserves the mapping, and the factor becomes a count

```
    081494A0  ldrh r3, [r0, #0xe6]       the window's top
    081494A4  lsl  r0, r3, #0xe          in 14-bit fixed point
    081494A8  cmp  sb, r0                against the wall's top edge
    081494AC  bge  #0x81494c4
    081494B4  str  r0, [sp, #4]          start at the window's top instead
    081494B8  rsb  r3, r1, r0, lsr #14   the rows cut off
    081494BC  rsb  r4, r3, r4            shorten the count
    081494C0  mla  r5, ip, r3, r5        advance the coordinate by step x rows
```

`mla r5, ip, r3, r5` advances the texture coordinate by **exactly the step
times the rows cut**. That is what conserving a mapping means: the clip moves
where a wall starts sampling and never changes how fast it samples. Screen y
travels through it in 14-bit fixed point, which is worth recording on its own.

So section 8av's "the factor has to be in the clip" is **withdrawn**. It
cannot be.

### What the factor is instead: the count

The step is `V × 256 / (n + 1)` and the loop shifts by 15, so a wall shows

> `V / (128 × (n + 1))` **texels per screen row**

and `n` is whatever `r4` holds when the step is computed. Turning the
measurements round gives `n` rather than a constant. On the isolated wall,
14 crossings at bit 4 on both columns measured:

| visible rows | texels | texels per row | so `n + 1` is |
|---|---|---|---|
| 35 | 232–240 | 6.63–6.86 | **56–58** |
| 27 | 232–240 | 8.59–8.89 | **43–45** |

The same ratio at two different heights: **the count the step is divided by is
about 1.65 times the wall's visible height**, at both. A clip removes a fixed
number of rows, not a fixed fraction, so this is not the clip — and a constant
would not scale with the column either.

> ~~The leftover factor is in **what `r4` counts**, and it counts about 1.65
> rows for every row drawn.~~

Struck by section 8ax: `r4` is exactly the row count, and solving the law for
it was ill-conditioned.

### Limits

Reading, plus arithmetic on measurements already taken; nothing new was run.
The two rows of the table are two columns of one wall at one frame, and the
ratio is a range because the crossing counts are whole numbers. And "it is in
`r4`" is where elimination points — three places have now been eliminated this
way, and two of those eliminations had to be withdrawn, so it is a lead rather
than a conclusion. Section 8ax withdraws this one too.

## 8ax. `r4` is the row count, and the reading has run out

```
    081493E4  add r3, sl, #0x3fc0
    081493E8  add r3, r3, #0x3f         the bottom edge, rounded up
    081493EC  asr r2, sb, #0xe          the top edge, rounded down
    081493F0  rsb r4, r2, r3, asr #14
```

Both edges in the same 14-bit fixed point the clip uses, the bottom rounded up
by adding `0x3FFF` before the shift. So `r4` is **exactly the wall's height in
screen rows** — not 1.65 of anything.

### Why the previous section's inversion was worthless

The law reads `texels = V/128 × r4/(r4+1)`. That ratio is 0.964 at 27 rows and
0.972 at 35, so the prediction is **370 and 373** — all but independent of the
height, which is also what the measurement is. Solving a nearly
height-independent law for the height was ill-conditioned, and the 1.65 it
produced carries no information. Withdrawn.

What is left is what was there before, stated plainly:

| | texels on this wall |
|---|---|
| the arithmetic, read instruction by instruction | **370–373** |
| the game, four runs, two bits, two field values | **232–240** |

A flat factor of about **1.6**, with no height dependence on either side.

### Six eliminations, and what that means

Not the page (8ai), not the wall's height (8aj), not the focal length (8ak),
not the branch (8av), not the clip (8aw), not the count (here). Every
remaining candidate is arithmetic that has been read instruction by
instruction — so **one of those readings is wrong**, and reading further is
not how to find out which.

The cheap test is to patch **one word** and watch: the helper at `0x0814DAD4`
finishes with `lsr r2, r3, #0x10`, and changing that 16 to 17 halves every
step it returns. If the bands halve with it, the chain from the field to the
pixels is as read and the error is in what the field *is*; if they do not, the
step is not what drives them and the error is further down.

### Limits

Reading, and arithmetic on measurements already taken. Nothing new was run,
and the experiment above is named rather than performed — section 8ay performs
it. Six eliminations in a row, two of them already withdrawn once, is itself a
warning: this has been a chain of code readings with one runtime check in it,
and the honest reading of that record is that the code is being read correctly
and something in the **measurement's premises** has not been examined with the
same care.

## 8ay. The chain confirmed by patching one word, and the gap still open

The helper at `0x0814DAD4` finishes by assembling a 64-bit product shifted
right by sixteen — `lsr r2, r3, #0x10` at `0x0814DAE4` with
`orr r0, r2, r4, lsl #16` beside it. Changing that pair scales every step the
helper returns, and nothing else in the cartridge.

| the helper's shift | bit 4 | bit 5 |
|---|---|---|
| 16, as shipped | **14** | **7** |
| 17, halving every step | **7** | **3** |
| 15, doubling it | **29** | — |

Exactly halved and exactly doubled, at both ramp bits.

> **The chain is confirmed in the game**: the field, the step, the coordinate,
> the shift of fifteen and the pixels move together as read. The arithmetic of
> sections 8au to 8ax is right.

### So the gap is real, and it is not the clip

The code's law gives `V / 128` texels; the game gives `V / 208` on this wall.
The natural suspect was a premise of the *measurement* — that the wall is
unclipped, so the rows seen are the rows the step was scaled for. It does not
survive. At the column where the silhouette's top is at `y = 32`, well inside
the viewport, there is nothing to clip; the count must be the rows seen, and
the law still misses by the same 1.6 there as at the column that touches the
viewport's edge.

An attempt to force more clipping — replacing the window's load at
`0x081494A0` with an immediate — was **not surgical**: the wall vanished
instead of shortening, so that run says something about the patch and nothing
about the renderer.

### Where this leaves it

Two things are now established by experiment rather than reading: the field
drives the texture (`+0x18` doubled, section 8aq) and the step drives it with
the scale read here. Between them sits one multiplication by a table entry,
and the measured result is 1.6 times finer than the arithmetic says it should
be, on a wall that is not clipped at one of the two columns measured.

The exporter keeps the **measured** constant, because it reproduces what the
game draws; the spec keeps the **code's** law beside it, because every
instruction in it has been read and three of them have now been moved and
watched. They disagree, that disagreement is recorded rather than averaged,
and the next session should start by doubting the ramp itself — the one
instrument in this chain that has never been checked against a second method.

### Limits

Three runs for the shift, two for the window, all on one wall at one frame.
The shift patch changes the helper for every caller, floors included; only the
isolated wall's own columns were read. And "doubt the ramp" is a suggestion,
not a finding — section 8az acts on it.

## 8az. A second instrument, and the ramp survives it

The ramp was the one thing in this chain never checked against another
method. So the page was labelled instead of ramped: eight bands of **64 texel
rows**, each a distinct byte, written in the wall's column-major order. Absolute
marks, each about nine screen pixels tall on this wall — nothing to alias — and
the labels counted down each column.

| column | visible rows | distinct labels |
|---|---|---|
| 214 | 36 | **4** |
| 216 | 35 | **4** |
| 222 | 32 | **4** |
| 228 | 30 | **4** |
| 234 | 28 | **4** |
| 237 | 27 | **4** |

Four labels of 64 means the wall crosses **more than 192 texels and at most
256**, at every column from 36 rows tall down to 27. The ramp's `[224, 240)`
sits inside that, measured by a different mechanism.

> **The ramp is sound.** Two instruments, one relative and one absolute, agree
> on the same wall — and the arithmetic's 370 is outside what either allows.

The reciprocal table was checked at the same time and is **exactly
`2^24 / (k + 1)`** at every entry sampled, so that link of the chain is not
the problem either.

### What this withdraws

Section 8ai narrowed the texel interval to `[232, 240)` using bit 3, on the
argument that *aliasing can only lose a crossing, so the largest count is a
floor*. That argument is **wrong**: a stray pixel of another colour adds two
crossings, so the largest of a noisy set is not a bound in either direction.
The interval returns to what the two unaliased bits give, `[224, 240)`, and
the per-texel figure with it: **204.8 to 219.4**, `WALL_V_PER_TEXEL` now 212.

### Where the thread stands

- The field drives the texture — proven by doubling it (8aq).
- The step drives it at the scale read — proven by patching the shift (8ay).
- The wall crosses 224–240 texels — now measured twice, two ways (8ai, here).
- The arithmetic of the simple branch says 370 — read instruction by
  instruction, with its table verified (8au, here).

Those cannot all be true. Everything in the chain has now been either moved
and watched or verified against the cartridge's bytes, **except what happens
between the step being stored and the loop consuming it** — the emitter's
remaining 1,360 bytes, of which only the call sites and this one branch have
been read.

### Limits

One wall, one frame, one page again. The labels give an interval, not a
number, and a wall whose sampling starts mid-label shows one more label than
its span strictly requires — which is why the bound is "more than 192", not
"at least 256". And the factor of about 1.6 is still unexplained; this section
makes it harder to blame the measurement, not easier to blame anything else.

## 8ba. The wall's lookup is two-level, and that is where the gap lives

Reading the emitter's last block before it calls the loop turns up something
no measurement in this chase could have seen.

```
    081494F4  and  r3, r3, lr           an index, masked
    081494F8  ldrb r2, [r0, r3]         ONE byte of the page
    08149500  ldm  r0, {r0, r3, lr}     a mask, a base and a shift
    08149504  add  r2, r3, r2, lsl lr   base + (that byte << shift)
    08149508  str  r2, [sp, #0x6c]      -> the loop's +0x10
```

and the same three instructions again, from a second index, for the loop's
`+0x14`. Those two words are what section 8at called "one column's bytes" and
"the next column's".

> **What the texel loop walks is not the page.** It is an array the page's
> byte *selects*: the page holds an index at that level, and the pixels the
> loop reads live at `base + (index << shift)`.

### Why that matters more than another constant would

Every instrument in sections 8ah to 8az wrote into the **page** — the ramps,
the labels, the flat fills. So all of them measured the **first** level: how
the page's own bytes are sampled. The arithmetic read from `0x08149484`
onwards — the step, the shift of fifteen, the mask — describes the **second**:
how the selected array is indexed.

Two quantities, measured and computed, that were never the same quantity. A
constant factor between them is exactly what a missed indirection looks like.

This does not close the 1.6: the relation between the two levels is not read
here, and nothing has been patched to test it. But it is the first candidate
that explains *why* a careful measurement and a careful reading could both be
right.

### What to do with it

The next step is to mark the **second** level: find the base and the shift at
`0x08149500`'s three words, write a ramp into the array they select rather
than into the page, and count again. If the bands follow the arithmetic there,
the chain is closed and everything measured so far is a measurement of the
first level — which the exporter would then need to model as an indirection
rather than as a scale.

### Limits

Reading only. The base and the shift are frame slots that have not been traced
to their source, the two indices are not identified as horizontal or vertical,
and nothing here has been run. In particular this does **not** say the page is
"not pixels": the flat fills of section 8ae changed the building's colour,
which a pure index table could also do, and which reading is right is the
experiment above.

## 8bb. The second level is lines through a table, and the axes were crossed

Section 8ba found the indirection. This section traces it to its source,
proves its size law against the whole directory, and marks **both** of its
axes in the running game. Three readings of the ROM and one experiment.

### Where the base, the shift and the mask come from

The emitter's `ldm` at `0x08149500` loads three consecutive stack words, and
they are not "a base and a shift": they are a **mask, a base and a shift**,
the mask being the same value the `and` two instructions earlier already
used. Each is written once, in the prologue, from a field of the emitter's
first argument — the span descriptor the wall drawer fills:

```
081490B8  str r2, [sp, #0x18]   <- ldr  r2, [lr, #0x28]   the base
081490E8  str r3, [sp, #0x1c]   <- ldrh r3, [lr, #0x26]   the shift
081490F8  str r3, [sp, #0x88]      (1 << shift) - 1
08149110  str r2, [sp, #0x14]   <- ldrh r3, [lr, #0x24]   (1 << that) - 1
081490C0  str r0, [sp, #8]      <- [r1] + [r3, #4]        the first level
```

and the drawer fills those three descriptor fields from the **directory
record** the edge's `+0x2C` names, five instructions before it calls:

```
0814B0F8  ldrb r2, [ip, #0x1e]      record +0x1E
0814B0FC  ldr  r3, [r4]             the wall blob's base
0814B100  strh r2, [r8, #0x24]      -> descriptor +0x24
0814B104  ldrb r1, [ip, #0x1f]      record +0x1F
0814B108  ldr  r2, [ip, #8]         record +0x08
0814B10C  strh r1, [r8, #0x26]      -> descriptor +0x26
0814B110  add  r3, r3, r2
0814B114  str  r3, [r8, #0x28]      -> descriptor +0x28, the pixels
```

So, in the directory record's own terms, with no slot left unaccounted:

| field | what it is |
| --- | --- |
| `+0x04` | the **first level**: a table of `1 << +0x1E` bytes |
| `+0x08` | the **second level**: the pixels |
| `+0x1E` | log2 of the table's length — the number of **positions** |
| `+0x1F` | log2 of a line's length — the **stride**, and the texel count |

and the lookup is

```
line    = table[position & ((1 << +0x1E) - 1)]
pixel   = pixels[(line << +0x1F) + (texel & ((1 << +0x1F) - 1))]
```

That `(1 << +0x1F) - 1` is the mask the emitter parks at its `sp+0x88` and
hands over as the descriptor's `+0x2C`, which is exactly what the wall's own
texel loop ANDs with at `0x0814DB5C`. The loop's two pointers are two
adjacent **positions**, written as one halfword into two side-by-side screen
pixels, while `r1` advances by the framebuffer's pitch each iteration
(`0x0814DB58` and `0x0814DB70`). So the loop walks **down the screen** and
its index is the `+0x1F` axis.

### The table is a triangle, and it gives the page's real size

Page 150's table is 512 bytes holding the values 0 to 63 only, with steps of
`-1`, `0` and `+1` and 498 runs of one: a **triangle wave**, four times up
and four times down, 512 positions onto 64 distinct lines — a ratio of
exactly 8. So the stored art is 64 lines of 256 bytes, **16 KiB**, while the
record's declared `256 x 512` is 131,072 bytes. Of scene 2's kind-2 records,
55 carry the identity table and **98 are bent** this way, with ratios from
2.081 to 8.

This predicts a size, and the prediction is testable against a measurement
this project already had. Section 3f of `specs/NFSU2_TEXTURE_FORMAT.md`
counted how many wall pages' declared size runs past the next page's offset:

| the size taken as | runs past the next page |
| --- | --- |
| declared `width x height` | **94 of 158** |
| `(max(table) + 1) << +0x1F` | **0 of 158** |

The first row is section 3f's own count, reproduced to the page, so the two
measurements are of the same thing and only the size differs. And on **159 of
159** records the table ends exactly where the pixels begin.
The overlap that section 3f recorded as a trap for a fill was never a quirk
of the blob: it was the declared size being the size of the *addressable
surface*, not of the bytes.

### Both axes, marked on one wall

EXP-0002 part two, on edge 707 isolated the usual way (123 edges blanked, the
city left standing). First the control: a flat fill of the 16 KiB alone —
`rom:0x5C2560` to `rom:0x5C6560`, an eighth of what every previous fill covered —
colours **752 pixels in the box x 214-237, y 24-59**, which is the whole of
that wall and the same box the 131,072-byte fill gave. Seven eighths of what
was being filled was never this page.

Then a ramp on each axis of the real layout, 64 lines of 256 bytes:

| ramp on | bit | crossings down a column | crossings across a row |
| --- | --- | --- | --- |
| the **line** index | 5 | **0** on 24 of 24 | 5 on 27 of 33 |
| the **line** index | 4 | **0** on 24 of 24 | 14 on 27 of 33 |
| the **texel** in a line | 5 | **7** on 24 of 24 | 1 |
| the **texel** in a line | 4 | **14** on 22 of 24 | 3 |

The line index moves nothing at all down the face and everything across it;
the texel index does the opposite. The axes are separated, by experiment, on
one wall.

And the second row of that table is the resolution of the whole chase. Seven
at bit 5 and fourteen at bit 4 are the **same numbers sections 8ah to 8az
measured** — `WALL_V_FORCED` and `WALL_V_DOUBLED` carry them. Those ramps
were marking the `+0x1F` axis all along, the one the loop masks to
`(1 << 8) - 1`. So a wall's vertical texture axis is **256 texels, not 512**,
and the measured interval `[224, 240)` sits inside it with room to spare.

### What this does and does not settle

Settled: the chain from the edge's `+0x2C` to a texel, every field named; the
real size of a wall page, confirmed against 158 records and in the game; which
axis each measurement was of; and that the exporter must model an indirection.

The exporter does. `extract_world_textures` gains `wall_table` for the first
level, `wall_surface` for a wall page as the renderer addresses it, and
`page_surface` for either kind with the sides its pixels really have; both
`export_page` and `extract_track`'s `page_table` take their dimensions from
there instead of from `+0x0C` and `+0x0E`, which for a wall read the other way
round and so transposed every wall page this project had exported.

~~The plateaus in the table are where the missing factor hides.~~ Refuted
here, and worth recording because it was the obvious guess: only **7 of 511**
steps are flat, so a ramp undercounts the positions by a factor of **1.0139**,
not 1.60.

Still open: the ~1.6 itself. It is no longer a discrepancy between a
measurement and an unknown — it is a discrepancy on a **named axis of 256
texels**, between the 7-and-14 crossings measured there and the 370 that
section 8ax derived from the simple branch at `0x08149484`. ~~That derivation
assumed the measured axis was the 512 one, which is now false, so the 370 is
withdrawn as a prediction for this axis and has to be derived again.~~
Withdrawn in section 8bc: the derivation never used the page's size at all,
so knowing the axis is 256 neither saves nor sinks it. The 370 stands as
arithmetic and the gap is elsewhere. The
pieces are in hand: the loop runs its count times (`0x081493F0`), adding the
descriptor's `+0x18` to the coordinate each time, and crosses one texel per
`2^15`. Texels crossed is `count * step / 2^15`, and nothing in that formula
is unread except the step's own arithmetic.

### Limits

The 24-column, 33-row box is one wall at one camera position in an emulator,
not a console. The line-table reading is proved for the pages the wall path
uses; the kind-18 records were not separately checked, and one of scene 2's
194 records still yields no surface. The `max(table) + 1` size law is a bound
on what is *addressed*, not a promise that no byte beyond it belongs to the
page. Scene 4's directory is excluded throughout, as everywhere in this file.

## 8bc. The prediction, redone — and the gap is one register wide

Section 8bb asked for the prediction to be derived again. Doing so from the
instructions, rather than from the earlier summaries, shows first that the
page's size was never in it.

### The law, read whole

```
081493E4  add r3, sl, #0x3fc0
081493E8  add r3, r3, #0x3f
081493EC  asr r2, sb, #0xe
081493F0  rsb r4, r2, r3, asr #14    the height in rows, rounded outward
08149484  ldr r3, [r6, #0x18]        the starting coordinate
08149488  mov r1, r4                 the reciprocal table's index
0814948C  ldr r0, [r6, #0x1c]        the vertical
08149490  lsl r5, r3, #8             start << 8
08149494  bl  0x0814DAD4             r0 * 2^24/(r1+1) >> 16
```

and `0x0814DAD4` takes its value in `r0` and its index in `r1`, so

> the step is `V * 256 / (r4 + 1)`, and a wall crosses
> `count * step / 2^15`, which is `V * count / (128 * (r4 + 1))` texels.

With `V = 49152` and `count = r4`, that is `384 * r4/(r4 + 1)` — **372 texels
at 32 rows**, which is section 8ax's 370 reproduced from the instructions.
Nothing in it mentions `+0x1E`, `+0x1F`, a page width or a page height, so
section 8bb's reason for withdrawing it was wrong and is withdrawn above. The
page's size enters only where the index is *masked*, and a mask cannot change
how many texels a coordinate crosses.

### The law is now confirmed quantitatively, not just proportionally

Section 8az halved and doubled the helper's shift and watched the bands
follow, which tests the chain's *shape*. This tests its *scale*: patch
`0x08149488` from `mov r1, r4` to `mov r1, #n`, so the divisor is a number
this file chose rather than one the renderer computed, and the predicted texel
count follows from `V` alone.

| forced `n` | predicted texels | bit 4 | bit 5 | measurement brackets |
| --- | --- | --- | --- | --- |
| 255 | 40.5 | 2 → `[32, 48)` | 1 → `[32, 64)` | **yes** |
| 127 | 81.0 | 5 → `[80, 96)` | 2 → `[64, 96)` | **yes** |
| 63 | 162.0 | 9 → `[144, 160)` | 5 → `[160, 192)` | bit 5 yes, bit 4 one short |

Three forced divisors, and the intervals contain the prediction at the coarse
bit every time. So **`V = 49152` really is what the branch is fed**, the
reciprocal table really is `2^24/(n + 1)`, the step really is `V * 256/(n+1)`,
and the loop really crosses one texel per `2^15`. Every term of the law is now
measured on the screen except one.

### Which term, measured rather than guessed

Inverting the shipped measurement for that one term: with `V = 49152` and the
crossings giving texels in `[224, 240)` over the **32** rows the same frame
draws,

> `r4 + 1` is in `(51.2, 54.9]`,  so **`r4` is between 51 and 53**
> — ~~withdrawn in section 8bd, which measured the assumption behind it~~,
> and **restored** in section 8be, which measured the assumption properly:
> the trip count is the painted rows, so the substitution holds.

where 32 rows are drawn. The same inversion at the two older heights gives
`r4 + 1` in `(43.2, 46.3]` at 27 rows and `(56.0, 60.0]` at 35 — a ratio to
the drawn height of **1.600 to 1.714 at all three**, which brackets `13/8 =
1.625`, the number this chase started from. So the gap is not a loose factor
any more: it is a single register, `r4`, which `0x081493F0` computes as about
`13/8` of the rows the renderer then draws.

That is a far smaller claim than any earlier one, and it is falsifiable: `r4`
is `ceil(sl / 2^14) - floor(sb / 2^14)` from two values this routine receives,
so reading `sl` and `sb` out of the machine settles it outright.

### A bounded negative, cheap and worth having

The edge setup adds the **same** `r0` to all four of the structure's
coordinate fields (`0x0814A418`, `0x0814A424`, `0x0814A430`, `0x0814A43C`),
so the structure's `+0x1C` is the record's `+0x18` *plus a bias*, and a bias
of about `-18,750` would have explained everything. Replacing the vertical's
`add r2, r2, r0` at `0x0814A424` with a NOP changes the bands **not at all**:
14 at bit 4 and 7 at bit 5, before and after. The bias is not the gap.

### Limits

One wall, one camera, one emulator. The bracket on `r4` assumes the drawn
count is the loop's count, which is the reading of `0x081494DC` and
`0x08149534` and has not itself been patched. And the column height the probe
reads is **32** on the shipped runs but **27** on the forced ones, which
nothing here explains; the bracket above therefore uses each run's own height
rather than a single number, and the three brackets agreeing is what carries
it. The bit-4 row at `n = 63` is one crossing short of its prediction, the
same single-crossing aliasing the ramp has shown before at fine bits.

## 8bd. Where sl and sb come from, and the assumption that cost the bracket

Section 8bc left one unread term, `r4`, and bracketed it by inverting the
measurement. This section reads `r4`'s two inputs, then tests the assumption
the inversion rested on — and the assumption fails.

### sl and sb, traced

The emitter's second word is a pointer it walks with `ldm r4, {r4, r6}` at
`0x08149070`, and `r6` is where both values come from:

```
08149100  ldrh  r1, [r6, #0x30]
08149114  tst   r1, #2
08149118  beq   0x08149160
0814911C  ...                       the bit-1 side
08149134  ldrsh r3, [r6, #0xa]      08149148  lsl sb, r3, #0xe
0814913C  ldrsh r1, [r6, #0xe]      08149158  lsl sl, r1, #0xe
08149160  ...                       the other side
08149178  ldrsh r3, [r6, #8]        0814918C  lsl sb, r3, #0xe
08149180  ldrsh r1, [r6, #0xc]      08149194  lsl sl, r1, #0xe
```

So `sb` and `sl` are two **signed halfwords** of the record `r6` points at,
shifted into the same 14-bit fixed point the rest of the routine uses, with
the pair chosen by **bit 1 of that record's `+0x30`**. The record is not the
geometry record: the drawer passes it as the descriptor's `+0x0C`
(`0x0814B11C`) from the renderer context's `+0x68`, and steps it by **0x34**
per edge (`0x0814B134 add r5, r5, #0x34`), where the boundary-edge array
steps by `0x44`. It is the per-edge **projected** record, and the drawer culls
on the same four halfwords `+0x08`, `+0x0A`, `+0x0C` and `+0x0E` against the
context's `+0xE6` and `+0xE8` before it calls (`0x0814B08C` to `0x0814B0C0`).

And because the halfwords are integers, the rounding in `r4`'s formula does
nothing: `(k << 14) + 0x3FFF >> 14` is `k`, so

> ~~`r4` is **exactly** the integer difference of those two halfwords —
> no rounding, no clipping, no page term, no focal term.~~ True of its
> **first** value only: section 8bg finds that the span loop marches `sb` and
> `sl` and recomputes `r4` for every span, so `r4` is a per-span screen
> height, not a per-edge world one.

### The two clips, each against a control

`r4` is then cut twice before it reaches the loop, and the step was already
divided by the uncut value:

```
081494BC  rsb   r4, r3, r4      the top clip
081494D8  rsbge r4, r3, r2      the bottom clip
```

Each was replaced with a NOP, in one batch with the shipped run as the
control, same ramp on the texel axis at bit 4:

| run | pixels | box | columns | rows | crossings |
| --- | --- | --- | --- | --- | --- |
| as shipped | 752 | `x 214-237, y 24-59` | 24 | 32 | **14** |
| bottom clip NOPed | 752 | `x 214-237, y 24-59` | 24 | 32 | **14** |
| top clip NOPed | 506 | `x 218-237, y 30-59` | 20 | 20 | **14** |

Two results, and the second is the important one.

**The bottom clip is inert for this wall.** NOPing `0x081494D8` gives a
byte-identical frame: same box, same rows, same crossings. A clean bounded
negative with its control in the same batch.

**The top clip places and sizes the drawn part — and the crossings did not
follow it.** NOPing `0x081494BC` leaves `r4` larger, so the loop's trip count can
only have grown; yet the painted height *fell* from 32 rows to 20 and the
crossings stayed at exactly 14. Texels crossed is therefore **not** the
painted rows times the step.

### What that costs, and what survives

Section 8bc's bracket on `r4` was computed as `V * rows / (128 * texels)`,
with `rows` standing in for the loop's trip count. The top-clip run shows
those two coming apart — same crossings over 32 rows and over 20 — so the
substitution is wrong and the bracket is **withdrawn above**. The agreement
of three brackets at three heights, which is what I said carried it, only
shows the ratio is stable; it never tested the substitution itself.

What survives is section 8bc's other half, which never used the painted rows:
the **forced-divisor** table. `V = 49152`, the reciprocal table, the step
`V * 256 / (n + 1)` and one texel per `2^15` are all still confirmed on the
screen, because there the divisor was a number this file chose and the
prediction followed from `V` alone.

So the state of the vertical is: the law is read and its scale is confirmed;
`r4` is read down to two halfwords of a named record; and the quantity that
is still **not** measured is the loop's trip count, which is neither the
painted rows nor `r4`.

### Limits

One wall, one camera, one emulator, three runs. Why removing the top clip
makes the wall *shorter* rather than longer is not explained here — the
destination pointer is built from the window bound stored at `0x081494B4`, so
the start moves when the cut is removed, but that is a reading, not a
measurement. Forcing the trip count directly is not available: replacing
`mov r3, r4` at `0x0814953C` with an immediate removes **every** ramped pixel
from the whole frame, so that patch is not surgical and says nothing about
the engine — the second patch in this chase to fail that way, after the
window patch of section 8az.

## 8be. The trip count, measured — and section 8bd's withdrawal withdrawn

Section 8bd withdrew the bracket on `r4` because the loop's trip count was
unmeasured and the painted rows had been standing in for it. The right answer
is to measure the trip count, not to argue about it, and the loop hands over
the instrument itself.

### Make the index be the counter

```
0814DB4C  subs   ip, r3, #0            ip = the trip count
0814DB5C  and    r3, r8, r4, lsr #15   index = coord >> 15, masked
0814DB78  subs   ip, ip, #1
0814DB7C  bne    0x0814DB5C
```

Replace `0x0814DB5C` with `and r3, r8, ip` — `E00837A4` becomes `E008300C` —
and the texture index *is* the iteration number, counting down from the trip
count to 1. With the page ramped on bit `b` of the byte within a line, the
bands down a column alternate every `2^b` iterations, so **the crossings count
the trips**. The mask is 255 and the count is far smaller, so nothing wraps.

Nothing else moves: `r4`, the step, the geometry and the span walk are all
untouched, so the silhouette must stay where it was. That is the check this
chase has twice needed and once skipped.

| ramp bit | crossings (range over columns) | trips |
| --- | --- | --- |
| 1 | 15 (13–18) | `[30, 32)` |
| 2 | 8 (6–9) | `[32, 36)` |
| 3 | 4 (3–4) | `[32, 40)` |

Bits 2 and 3 intersect at **`[32, 36)`**, and the frame paints **32 rows**. So

> the loop's trip count **is** the painted rows.

Bit 1 is one crossing short of the 16 that 32 trips would give, with a spread
of 13 to 18 across columns — the same single-crossing aliasing the finest bit
has shown throughout, and the reason two coarser bits were run.

### Which puts the bracket back

Section 8bc computed `r4` by inverting `texels = count * V / (128 * (r4 + 1))`
with the painted rows for `count`. That substitution is now measured, on this
wall, in this frame, and it is **correct** — so the bracket is restored above:
`r4` is between **51 and 53** where 32 rows are drawn, a ratio to the drawn
height of 1.600 to 1.714, which brackets `13/8`.

### And section 8bd's reason was a patch that was not surgical

Section 8bd's case against the substitution was the top-clip run: NOPing
`0x081494BC` left 14 crossings while the painted rows fell from 32 to 20. Its
own recorded data says why that is not evidence — the box went from
`x 214-237` to `x 218-237`, **losing four columns**. No change to a loop's
trip count can move a wall's left edge. `r4` is read again by the span walk
after the call, so NOPing its cut changes the walk, not just the count; the
patch is the third in this chase to fail that way, and the first whose failure
was recorded in the measurement and not noticed. The bottom-clip result of
section 8bd stands: NOPing `0x081494D8` gives a byte-identical frame, so that
clip is inert for this wall.

### Limits

This patch is *nearly* surgical, not perfectly: the y extent, the 32 rows and
the box's right edge hold, but the frame loses 54 marked pixels and two
columns at the left, `x 216-237` against `x 214-237`, which nothing here
explains. The measurement is therefore of the 22 columns that remain, and the
two coarse bits agreeing is what carries it rather than any single run. One
wall, one camera, one emulator, and the trip count is measured only at this
height — the 27-row and 35-row cases are still inferred.

## 8bf. The projected record is filled by 0x08149728, and its heights are not projected

`r4` is the difference of two halfwords of the per-edge record at the
renderer context's `+0x68`. This section finds who writes them.

### The producer

Searching the overlay for the two patterns the drawer uses — a pointer
stepped by `0x34` and a load of the context's `+0x68` — turns up one routine
that does both: `0x08149728`. It takes the context in `r0`, the edge count in
`r3`, reads the view struct from the context's `+0x54` and the output array
from its `+0x68`, then walks the boundary edges by `0x44`
(`0x08149888 add r4, r4, #0x44`) while stepping the output by `0x34`
(`0x08149894 add lr, lr, #0x34`). One record out per edge in.

### What it writes, field by field

```
08149814  mul  r3, r0, r3          the view matrix, on the edge's own x and z
08149824  mla  r2, ip, r2, r3
08149830  asr  r2, r2, #0xe
08149834  strh r2, [lr]            +0x00  the PROJECTED x
08149860  asr  r0, r0, #0xe
0814988C  strh r0, [lr, #4]        +0x04  the PROJECTED depth

08149838  ldrh r3, [r4, #8]        08149840  strh r3, [lr, #8]
08149844  ldrh r2, [r4, #0xa]      0814984C  strh r2, [lr, #0xc]
08149850  ldrh r3, [r4, #0xc]      08149858  strh r3, [lr, #0xa]
0814985C  ldrh r2, [r4, #0xe]      08149868  strh r2, [lr, #0xe]
```

Two things, and both matter.

**The four height halfwords are copied, not projected.** Only `+0x00` and
`+0x04` go through the view matrix and the `asr #14`. The other four are the
boundary edge's own `+0x08`, `+0x0A`, `+0x0C` and `+0x0E` plus an integer
bias — no multiply, no reciprocal, no depth anywhere. So they stay in world
units.

**And two of them cross.** The edge's `+0x0A` is stored at the projected
`+0x0C`, while the edge's `+0x0C` is stored at the projected `+0x0A`. The
array is not a copy of the edge's layout, and reading it as one would pair the
wrong extents.

### The bias, and why there are two of them

```
081497AC  ldrh   r3, [r4, #0x2a]      the edge's sector index
081497C8  addne  r5, r3, r2, lsl #5   a 32-byte record at the context's +0x18
081497CC  ldr    r6, [sp, #0x18]      the view struct's +0x28
081497E0  mov    r7, r6
081497F8  ldrsh  r1, [r5, #8]         08149808  add r7, r6, r1
08149804  ldrsh  r3, [r5, #0xa]       0814980C  add r6, r6, r3
```

So the bias starts as one number for the whole frame — the view struct's
`+0x28` — and splits into **two**, by a signed pair taken from the 32-byte
per-sector record the edge's `+0x2A` names. `r7` biases the halfwords written
at `+0x08` and `+0x0A`; `r6` biases those at `+0x0C` and `+0x0E`. Put
together with the crossing above:

| projected | holds |
| --- | --- |
| `+0x08` | edge `+0x08` + `r7` |
| `+0x0A` | edge `+0x0C` + `r7` |
| `+0x0C` | edge `+0x0A` + `r6` |
| `+0x0E` | edge `+0x0E` + `r6` |

which is why the emitter has two candidate pairs and picks between them with
bit 1 of `+0x30`: they are the **two sides of the boundary**, each in its own
sector's offset. And either way `r4` subtracts across the two biases —
`(edge +0x0E + r6) - (edge +0x0C + r7)` on the bit-1 side, `(edge +0x0A + r6)
- (edge +0x08 + r7)` on the other.

### What follows, and the tension it creates

`r4` is therefore a **world-space height difference, offset by the camera**,
and it contains no depth term at all. That is a strong claim with a sharp
consequence: `r4` cannot change when the same wall is seen from further away.

And that sits badly with a measurement already in this file. Section 8ah's
distance control put the same wall at 27 rows and at 35 rows and read **14
crossings at bit 4 both times**. Under `texels = count * 384 / (r4 + 1)` with
the trip count equal to the painted rows — both now measured, in sections 8be
and 8bf — a depth-independent `r4` of 52 would give 12 crossings at 27 rows
and 15 at 35. It gave 14 at each.

So one of three things is true, and no reading will say which: the trip count
is not the painted rows at those two frames, or `r4` moved between them
because the camera's own `+0x28` or the sector pair moved, or section 8ah's
two counts are less separated than they look. The discriminating experiment is
to carry section 8be's instrument — the loop indexing its texture with its own
counter — to the second distance and read the trip count there. That is one
run, and it decides between the three.

### The second loop, for completeness

After the walk, `0x081498A0` to `0x081498D4` steps back through the array and
copies each record's `+0x00` and `+0x04` into the **previous** record's `+0x02`
and `+0x06`. So every record carries its own projected point and its
neighbour's — the same ring the corner records of section 8ao form, built here
for the edges.

### Limits

Read only; nothing in this section was run. The view struct's `+0x28` and the
32-byte per-sector record's `+0x08` and `+0x0A` are named by their use, not
measured, and the claim that the heights are depth-independent is a claim
about these instructions, which could be wrong if `r4`'s inputs are rewritten
between this routine and the emitter. The halfwords are read with `ldrh`,
unsigned, and then stored as halfwords, so a bias large enough to wrap is not
accounted for here.

## 8bg. The step is per span, and the 13/8 is the window clip's share

Section 8bf asked for the trip count at a second distance. Running it settled
something better, and it closes the vertical.

### Frame 30 was never a second distance

Carrying section 8be's counter instrument to frame 30 first needed its
control, and the control says the comparison was void: the wall there is **33
rows** at its commonest column and 34 at its tallest, against 32 and 36 at
frame 0. Section 8ah's "16 to 34 pixels tall" is the **spread over columns**
within that one frame, and quoting its ends as two heights — which section 8bf
did — was an error. Two readings of 14 crossings at two nearly equal heights
are not a puzzle.

What the two frames do give is an overlap: `r4 + 1` in `(51.2, 54.9]` at frame
0 over 32 rows and in `(51.8, 55.6]` at frame 30 over 33, so on those two
frames alone `r4` is **51, 52 or 53**.

### The real instrument was inside one frame

Frame 30's columns run from **16 to 34 rows** on one edge, and each span
carries its own count. Reading each column's height against its crossings, on
frames already captured, puts the two measurements side by side:

| column height | counter instrument, bit 2 | texture ramp, bit 4 |
| --- | --- | --- |
| 16 rows | 4 | 13 |
| 20 rows | 5 | 14 |
| 24 rows | 6 | 14 |
| 28 rows | 6–7 | 14 |
| 32 rows | 8 | 13–14 |
| 33–34 rows | 8 | 14 |

Two conclusions, and they are opposite in shape.

**The trip count is each column's own painted height.** The counter's
crossings are the height divided by four, column by column, over a range of
more than two to one. Section 8be's result, which rested on one height where
every column agreed, now holds per column across the whole spread.

**The texels crossed do not scale with it.** Thirteen or fourteen crossings at
every height from 16 rows to 34. If texels were `count * step / 2^15` with a
step fixed per edge, 16 rows would show about 6.6 crossings. So **the step is
recomputed per span**, inversely with the count.

### And it is, at one instruction

```
0814958C  add sb, sb, r3        sb += [sp, #0x24]
08149590  add sl, sl, ip        sl += [sp, #0x20]
08149588  add r2, r2, #2        the destination advances two pixels
0814959C  bne 0x081493E4        back to where r4 is computed
```

The span loop's back edge targets `0x081493E4` — `r4`'s own computation. So
`sb` and `sl` are **marched along the edge, two screen columns at a time**,
and `r4`, the step and the count are all per span. Section 8bf read `r4`'s
*first* value correctly; what it missed is that the loop then walks it, which
is why the "no depth term" conclusion is struck through above.

### Which names the 13/8 at last

Texels crossed is flat while the count varies, so `count / (r4 + 1)` is
constant. From the measurement, `232 / 384`:

> `r4 + 1` is **1.656 × count** at every column, over a two-to-one range of
> heights, in two frames.

`r4` is the span's height *before* the window clip at `0x081494BC`; the count
is what the clip leaves. So the factor this file has chased since section 8ag
is **the clip's share: the window keeps about 8/13 of every column of this
wall at this camera**, and `13/8 = 1.625` sits inside the bracket.

That is why six format-level candidates were eliminated one after another —
the page, the height, the focal length, the branch, the clip as a *mapping*,
the count — and why the ratio stayed stable across columns, heights and
frames: the camera did not move between them. **It was never a constant of the
format.** Section 8av withdrew the clip because the `mla` at `0x081494C0`
conserves the *coordinate*; that was right, and beside the point. The clip
does not distort the mapping, it shortens the loop, while the step was already
divided by the unclipped height.

### What the exporter should carry

Over a span's full, unclipped height the law is

> `texels = V * r4 / (128 * (r4 + 1))`, which is `V / 128` for any `r4` worth
> drawing — **384 texels for the canonical field**, exactly the "one pass
> across the page's width" that section 8ax derived and that `+0x18 = width ×
> 128` was built for.

So `WALL_V_PER_TEXEL` moves from the measured **212** to **128**. The 212 is
`128 × 13/8`: a true measurement of what the emulator draws, with this
camera's clip baked into it, and an exporter must not bake a camera into a
mesh. Both numbers stay in the decoder, the second as the clipped figure it
is.

### Limits

The clip's share is measured on one wall at one camera, over its own columns;
that it is 8/13 is a fact about this frame pair, not a constant of anything.
`[sp, #0x20]` and `[sp, #0x24]`, the per-span increments, are set between
`0x081491A0` and `0x081493D8`, which this file has not disassembled, so what
marches `sb` and `sl` is named by its use. The counter instrument loses a few
marked pixels, as section 8be records. And the change to `WALL_V_PER_TEXEL`
rests on the law above rather than on a re-measurement of an exported mesh: no
screenshot was compared before and after it.

## 8bh. The exporter against the frame, and a 2x regression section 8bb left

Section 8bg changed `WALL_V_PER_TEXEL` on the strength of the law and said so:
no exported mesh had been compared with a screenshot. Doing the comparison
confirms the change and turns up a second fault, introduced two sections
earlier and invisible to the whole test suite.

### One unit both sides can speak

Passes of the page's vertical axis over the wall's **whole** height. From the
frame, on edge 707 at frame 0:

| from | value |
| --- | --- |
| 14 crossings at bit 4 | texels in `[224, 240)` over the painted rows |
| the vertical axis (section 8bb) | wraps at **256** texels |
| painted rows / span height (8be, 8bg) | 32 of `r4` in `[51, 53]`, so 0.604 to 0.627 |

so the frame puts the whole span at **`[1.395, 1.553]` passes**. And the
exporter:

| constant | `up` | inside the frame's interval |
| --- | --- | --- |
| **128**, section 8bg's | **1.500** | **yes** |
| 212, the measured one | 0.906 | no |

The change is confirmed against a measurement rather than against the law it
came from, and the old constant is excluded by the same measurement it was
derived from — because it was derived from the *clipped* part of it.

### And the horizontal had been halved

`wall_uv` took both axes from one field, `entry["height"]`, which was right
while a wall page was believed to be columns of its declared `+0x0C`. Section
8bb replaced the page table's entries with the **surface**, whose `height` is
the texel axis — 256 for page 150, not 512. The vertical became correct by
that change. The horizontal did not:

```
declared +0x0C = 512   ->  shift 8  ->  across 2.0000
surface height = 256   ->  shift 7  ->  across 1.0000
```

The ROM shifts by log2 of `+0x0C` (`0x0814A40C`), which is 9 for this page, so
2.0000 is the right answer and section 8bb had quietly halved every wall's
horizontal repeat. **Nothing failed**: the tests that exercise `across` build
their own `{"width": …, "height": …}` dictionaries, which kept the old
meaning, so no test ever saw a surface. A silent 2x, living between two
sections that were each correct about their own half.

`wall_uv` now takes the two axes from names that cannot drift — `positions`
across and `texels` up, which `page_table` writes alongside `width` and
`height` — and falls back to the old reading for a bare pair, where the
declared `+0x0C` really is both.

### Limits

The comparison is arithmetic in a shared unit, not a rendered image placed
beside a screenshot: it checks the repeat count, not the phase, the
orientation or where the first texel lands. The frame's interval is wide,
`[1.395, 1.553]`, because `r4` is bracketed rather than read, and 1.500 sits
comfortably inside while 0.906 is well outside — a factor-of-two question,
answered, and not a tighter one. One wall, one camera, one page shape; the
`across` figure of 2.0000 is checked against the shift the ROM performs, not
against a screen.

## 8bi. The pages re-exported, and looked at

Sections 8bb to 8bh changed how a wall page is read, byte for byte, without
anyone looking at one. Re-exporting scene 2 and opening the results is the
check that costs nothing and that this project's own rules ask for.

### What changed across the directory

174 pages written, 159 of them walls and 35 floors. Every floor page comes out
exactly as before — the change touches only the wall path. Of the 159 walls,
**124 come out with their two sides swapped**, because `+0x0C` is the count of
horizontal positions and `+0x0E` the texel axis, not a height and a width. The
other 35 are square, so the transposition does not show.

No page shrank, and that is right rather than surprising: the stored art is
`max(table) + 1` lines, but the **surface** the renderer addresses is the full
`positions x texels`, which is the same pixel count the record declares. The
table repeats lines inside it.

### Page 150, the wall every measurement in this file was taken on

The new reading is **a facade**: brickwork, four tall lit windows with
arched tops, lamps along the base, upright, with the ground at the bottom —
and it **repeats four times across**, which is exactly what its line table
said it would do. 512 positions, four up-and-down sweeps over 64 distinct
lines, a ratio of 8, so the art appears four times, mirrored.

The old reading of the same bytes is a column of sideways fragments stitched
from several different pages — brick, a cathedral window lying on its side, a
clock face, magenta sprite blocks — because reading `width * height` bytes
from `+0x08` as columns ran 131,072 bytes through seven neighbouring pages'
data and transposed what it found. Section 3f measured that overlap as an
anomaly; here it is, on screen.

Page 26 is the same story at another ratio: a row of trees against the
transparency key, upright, **repeating four times**, from a table that puts
512 positions onto 128 lines.

### Two things the re-export caught on its own

**The filenames were lying.** They were built from `+0x0E` and `+0x0C`, so
page 150 was written as `page150_wall_256x512_…` while the PNG inside it is
512 by 256. A file named after a shape it does not have is how a transposed
page goes unnoticed; the name now carries the surface's own shape.

**The tool's header still described the old model** — "+0x04 a second offset,
`+0x08` minus the height", "`+0x1E` log2 of `+0x0C`, a self-check, not a
second field", and a "Columns, column-major" paragraph explaining why `+0x04`
sits one height back. All three are corrected in place: `+0x04` is the line
table, which is *why* it measures a height back; the two log2 bytes are read
by the renderer as a mask and a shift; and a wall page is lines through a
table. The manifest now records `surface`, `positions` and `lines_stored` for
every wall page, so the three numbers that differ from the declared pair are
in the evidence rather than only in this file.

### Limits

Scene 2 only, and one palette bank: the colours are indicative, as the tool
has always said. "Upright" and "repeats four times" are judgements about
pictures, not measurements — what is measured is the repeat count the table
predicts and the shape the manifest records. The exported PNGs are the game's
own art and stay outside the repository.

## 8bj. The other scenes, and what "scenes 0-3" has been hiding

Everything about the line table was measured on scene 2. Taking it to the
other scenes gives one deflationary answer and one real broadening.

### Scenes 0 to 3 are one directory, not four

All four name the directory at `rom:0x65A584` and the palette at `rom:0x659B84` —
the same records, the same bytes. Exporting each of the four separately
produces **174 files each, byte for byte identical**: every PNG's SHA-256
matches across the four runs, with no file present in one and absent in
another.

So every page-level count in this project — 159 wall pages, 35 floors, 124
transposed, the table abutting the pixels on 159 of 159, the overlap at 94 of
158 declared against 0 of 158 real, 56 identity tables against 103 bent
(55 and 98 counting only kind 2) — is a count of **one** directory. It is
not multiplied by the scenes that share it, and the phrase "scenes 0-3" has
been making this evidence look four times broader than it is. Edge-level
counts are different: the geometry really does differ per scene, so a figure
over 4,180 wall edges is a figure over four scenes.

### Scene 4 has no wall pages at all

Its own directory at `rom:0x38AD44`, its own palette at `rom:0x38AB44`, five
records of kinds **0, 0, 1, 16 and 0**. Not one kind 2 or 18, so a wall page
never occurs there and the line table simply does not apply to scene 4. The
log2 bytes agree with the declared sides on all five; the `+0x04` law holds
on the two 2x2 kind-0 records and record 2 carries `0xFFFFFFFF` in that
field, a sentinel rather than an offset. That is the whole of what five
records will support, and the base its offsets count from is still unswept.

### Where the other scenes do broaden it

The four scenes' geometry differs, so the pages their walls *name* differ,
and that is a genuine test of records no measurement had touched:

| scene | wall edges | distinct pages named | of them bent |
| --- | --- | --- | --- |
| 0 | 1,661 | 65 | 32 |
| 1 | 1,065 | 63 | 27 |
| 2 | 865 | 51 | 28 |
| 3 | 589 | 62 | 33 |

Between them the four name **149 distinct pages**, where scene 2 alone names
51. So **98 pages are named by another scene and never by scene 2, and 57 of
those are bent** — the line table is exercised in the running game on 57
records that every measurement in sections 8bb to 8bi left alone. Each scene
names between 19 and 29 pages no other scene does, and 19 of the directory's
wall pages are never named by any of the four.

Of the 149 in use, nine have no line table, and all nine are **kind 0** —
floor pages named by a wall edge, which is the overlap between the two
families this project already records at 2.2% of wall edges. ~~`page_surface`
reads them as floors, so they are not a gap.~~ **Batch 705:** a wall does not read them as a floor does: it goes
through a table that is not theirs (§8fd).

### Limits

~~The 57 bent pages are exercised by the game, not by a measurement: no ramp
or capture in this project has been taken on any scene but 2. What this
section establishes is that they are *drawn*~~ What this section establishes is that they are *named*; batch 705
measured them, and one is never drawn (§8fd). They are named through the same records the
corrected reader now decodes, and the decoder covers 140 of the 149
pages in use with a line table ~~and the remaining nine as floors~~. Scene 4's
own blob base remains unswept, so its five records are read but not exported.

## 8bk. A bent page measured: one line per screen column

Every ramp in this chase has been a **bit plane**, which counts alternations.
This one writes an **absolute label** into each stored line — line `k` gets
palette index `k + 1`, 64 lines of 256 bytes over page 150's art — so the
colour at a horizontal position names the line that position takes.

### Read inside the wall's own mask

Read as whole columns of the bounding box the measurement is worthless: only
6 of 24 columns came out solid, because the box is a *bounding* box and the
wall is a slanted shape inside it, so every column mixed in scenery. The flat
fill of the same 16 KiB gives the wall's exact 752-pixel mask, and reading
the labelled capture only there is the question properly asked.

| | |
| --- | --- |
| columns in the mask | 24 |
| columns **uniform** over the mask | **24 of 24** |
| pixels per column | 36, 36, 35, 35, 34 … 27, falling left to right |
| distinct colours over the 24 | 19 |

**Every column is one colour, over its whole height.** That is the two-level
lookup seen directly, and it is the first time it has been measured rather
than read: a screen column of a wall shows **exactly one stored line**,
because the page's byte is fetched once, before the loop, and the loop then
walks that line. A page sampled per pixel as a two-dimensional image could
not produce 24 uniform columns out of 24. The falling pixel counts are the
wall's slanted top, as section 8ah recorded.

### What it says about the table, and what it cannot

At least **19 distinct lines over 24 consecutive positions**. That settles a
real alternative: a table with page 150's 8-to-1 ratio could reach it by
repeating each line eight times in a row, which would show three or four
distinct lines over 24 columns. It shows nineteen. So the ratio comes from
**sweeping** — the table advances about one line per position and turns
around — which is what the ROM's own runs say (498 runs of length 1 and 7 of
length 2) and what the triangle reading predicted.

It does **not** read the table's values. Nineteen distinct colours from
sixty-four labels means the live palette collapses many indices onto a shared
RGB, and the colours match no palette bank in the ROM — 0 of 24 against banks
0, 1, 2 and 4, and 3 of 24 against bank 3. That is this tool's standing
warning about a composed palette, now measured rather than assumed, and it is
why the repeats in the sequence are at distances a triangle would not produce:
they are collisions, not returns. Reading the values needs a handful of
indices whose live colours are checked distinct first.

### Scope

Page 150 is bent, and it is the page every vertical measurement here was
taken on, so this measures a bent table — but it is scene 2's, reached
through the race capture, which drives scene 2. The **57 bent pages only the
other scenes name** (section 8bj) ~~are still exercised by the game and
untouched by any measurement; reaching them needs a capture of another track,
which this harness's scripted walk does not do.~~
**Batch 702:** pages of 30 tracks, in the four cities, have since been worked out to the byte.
**Batch 705:** they showed 53 of the 57, and a camera put before their walls three of the four others (§8fd).

### Limits

One wall, one camera, one page. "Uniform" is measured to the pixel over the
mask; "at least 19 distinct lines" is a lower bound, since collisions can
only merge lines, never split them. Nothing here reads a single value of the
table, so the triangle's shape is supported by the count of distinct lines
and refuted-alternative, not confirmed value by value.

## 8bl. The palette sidestepped, and the anchor that is still missing

Section 8bk could not read the table's values because sixty-four labels came
back as nineteen colours. The fix is not to calibrate the live palette but to
stop needing one: a **bit plane uses only two indices**, whose colours this
project has used throughout, so three bit planes on the **line** index —
bits 0, 1 and 2 — give each column's `table[position] mod 8` with no colour
ambiguity anywhere.

### What the three captures give

| bit | columns | not uniform | pattern across the face |
| --- | --- | --- | --- |
| 0 | 24 | **0** | `100110111110011011001010` |
| 1 | 24 | **0** | `110010000001010000000100` |
| 2 | 24 | **0** | `111011001010001001111000` |

**Twenty-four uniform columns out of twenty-four, in all three.** Section
8bk's result — a screen column shows exactly one stored line — is now
confirmed three more times, and by a marking on the line axis rather than a
labelling, so it does not depend on the palette at all. Had the marking
landed on the texel axis instead, every column would alternate down its
height; not one does.

Read together, the three bits give

```
table[position] mod 8  =  7 6 4 1 7 4 1 1 5 1 5 2 0 3 5 0 1 5 4 4 5 2 1 0
```

### And they cannot be placed in the ROM's table

No consecutive stretch of the table matches. Nor does any strided one:
searching all 512 starts against 128 strides, the best agreement is **9 of
24**, while 2,000 random start-and-stride pairs average 3.05 and reach 8. The
run is not a strided sample of the table, and the stride search was the right
test precisely because the table's values mod 8 are perfectly uniform — 64 of
each — so a wrong alignment could never be caught by their distribution.

What follows is a statement about the **sampling**, not about the table: the
positions the 24 columns take do not advance by a constant amount. That is
what the renderer should do — the horizontal coordinate is interpolated
across the face with its own step, and a span's two screen columns come from
**two separate indices**, `sp+0x78` and `sp+0x7c`, built at `0x08149414` to
`0x0814944C` through the reciprocal table. The measured steps are 1 to 4 in
size, consistent with the positions advancing by a few per column rather
than by one.

~~The direction reverses, so the triangle is confirmed.~~ Not claimable from
this: at mod 8 a step of `+5` is indistinguishable from `-3`, so the signs in
the sequence cannot be read while the position steps are unknown. Section 8bm
pins the positions and the reversals then follow from the matched values —
four of them, across one wall.

~~The run is not a strided sample of the table.~~ True, and now explained
rather than merely measured: section 8bm shows the step **rising from 9 to
17** across the face, which is the perspective.

### Where that leaves it

The instrument is sound and now palette-free; what is missing is the
**position each column samples**. It is well defined and reachable by the
same trick that measured the trip count in section 8be: the two indices are
in registers the emitter builds, so routing one of them into the texture
index would pin each column's position directly, and the measured values
could then be placed in the table value by value.

### Limits

Three captures, one wall, one camera. The values are three bits each, so this
reads `table[p] mod 8` and nothing finer; six bit planes would give the whole
line number and the same anchoring problem. The uniform columns are measured
to the pixel inside the flat fill's mask, as section 8bk requires.

## 8bm. The positions pinned, and the chain closed

Section 8bl read `table[position] mod 8` for 24 columns and could place it
nowhere, because the positions the columns sample were assumed. They need not
be: **the first level is a table in the ROM, so it can be made to answer a
different question.**

### The instrument

Set every entry of page 150's 512-byte line table to one of **two** line
numbers by a bit of its own index — entry `p` takes line 0 when bit `b` of
`p` is clear and line 1 when it is set — and fill line 0 and line 1 each with
one of the two palette indices every ramp in this project has used. Then a
column's colour **is bit `b` of the position it samples**. Six captures, bits
0 to 5, give each column's position mod 64, with no palette question and no
assumption about how the coordinate advances.

All six came back **24 of 24 uniform, 0 off-palette**:

```
bit 0  011001011110100101001101      bit 3  010110110011000111111111
bit 1  001101100001101110000011      bit 4  001101101001010010101010
bit 2  000100101010110111111111      bit 5  000011100111001110011001
```

### What the positions are

```
position mod 64:  0  9 19 30 40 51 62  9 21 33 45 58  7 20 34 47 62 13 28 44 61 13 30 47
steps:               9 10 11 10 11 11 11 12 12 12 13 13 13 14 13 15 15 15 16 17 16 17 17
```

Every step is far below 64, so the steps are **exact**, not merely modular,
and they **rise monotonically from 9 to 17** across the face. That is the
perspective, measured: the horizontal coordinate advances faster at one end
than the other, which is exactly why no constant stride could ever have
matched. The wall spans **303 of the page's 512 positions**.

### The chain closes

Accumulating the exact steps from an unknown start and testing section 8bl's
measured values against the ROM's table at every start:

> **24 of 24 agree**, at `p0` = 64, 192, 320 and 448 — four starts 128 apart,
> which is the triangle's own period.

and the independently measured low bits agree with it: `448 mod 64` is 0,
which is the first column's measured position. By chance a start would agree
on three of twenty-four, and 24 of 24 has probability `8^-24` per start,
about `1e-19` over all 512.

The line numbers the table gives at those positions are

```
63 54 44 33 23 12 1 | 9 21 33 45 58 | 56 43 29 16 1 | 13 28 44 61 | 50 33 16
```

— down, up, down, up, down: **four reversals of direction across one wall**,
which is the triangle read value by value from the screen rather than from
the ROM. Section 8bl's withdrawn claim is restored above, now that the
abscissa is measured instead of assumed.

### What is now established end to end

The edge's `+0x2C` names a directory record; the record's `+0x04` is a table
of `1 << +0x1E` line numbers and its `+0x08` the lines themselves, `1 <<
+0x1F` bytes each; a screen column samples one position, takes the line that
position names, and walks it down the screen. Every link has been measured in
the running game: the surface (8bb), the axes (8bb), the trip count (8be),
the clip's share (8bg), one line per column (8bk), the values (8bl) and now
the positions and the match (8bm).

### Limits

One wall, one camera, one page, 24 columns of its 512 positions. The anchor
is determined modulo 128, not absolutely, because the table repeats with that
period — four starts fit equally well and nothing here distinguishes them.
The steps are exact only because they are smaller than 64; a wall whose
coordinate advanced faster than that would need a seventh bit plane.

## 8bn. The ceilings are exported and unmeasurable from the attract race

With the walls settled, the ceiling is the last surface whose mapping is
assumed rather than measured. This section establishes what is already there,
then bounds why the measurement cannot be taken with the present harness.

### What the export already carries

Both GLBs of a scene already hold all three surfaces. For scene 2,
`nfsu2_scene2.glb` has 805 floor triangles, 581 wall quads, 283 portal step
quads and **805 ceiling triangles**; the textured
`nfsu2_scene2_floors.glb` has 59 primitives over 2,371 triangles and lays
827 walls. The builder emits ceilings with the **floor's** convention and
says so in its own manifest note — nothing measures the ceiling's mapping.

Two older statements in the project's prose are stale and corrected here.
~~The sectors whose page is kind 2 stay bare, 122 of 357 in scene 2.~~ The
textured map now draws **342 of 357** sectors and leaves **15** without a
page, because the kind-2 pages decode since section 8bb. ~~The placement of
the walls is unknown.~~ 827 of scene 2's 865 wall-bearing edges are laid.

### The ceilings themselves

Scene 2 has **31 roofed sectors** of 357, naming four pages: 50 (20
sectors), 20 (8), 17 (2) and 16 (1). All four are **kind 0** — floor pages,
64 by 64 — and, unlike the wall pages, they share their bytes with nothing
any sector or edge names: pages 16, 17 and 20 overlap no other record at
all, and page 50 overlaps only page 52, which nothing names. **A ceiling
needs no isolation**: a flat fill of its page marks exactly those ceilings,
where a wall needed 123 edges blanked first.

### The bounded negative

All four pages filled, the attract race captured at frames 0, 15, 45, 60,
90, 120 and 180: **not one pixel** carries the fill, at any frame. Filled one
page at a time at frame 0, likewise nothing. So no ceiling of scene 2 is on
screen in the attract race at the frames sampled.

### Why, from the data

Each track's gates are lines in the plan, and a gate counts as roofed when
either end or its midpoint falls inside a sector carrying a ceiling page.
Over the 32 tracks, **74 gates land in a roofed sector, on 22 of them**,
spread over scenes 0, 1, 2 and 3. Scene 2's eight tracks split cleanly:

| scene 2 tracks | roofed gates |
| --- | --- |
| 19, 20, 22, 23 | 7, 1, 5, 5 |
| 5, 6, 21, 24 | none |

So the scene has roofs and four of its tracks drive under them, while four
do not. Seven blank frames are exactly what an attract route through the
second group would give, and the negative is explained rather than merely
recorded.

### What blocks the measurement

`probe_car_atlas_map patch` takes `--scene race` or `--scene garage` and
drives the attract race. It cannot start a chosen track, so it cannot reach
tracks 19, 20, 22 or 23. The instrument for a ceiling is otherwise ready and
cheaper than the wall's: no blanking, a page shared with nothing, and the
same ramps.

The next experiment is therefore about the harness, not the format: give the
patch probe a way to begin a named track — `scripts/drive_career.py` already
starts an event by index and could seed it — then fill page 50 and capture.
Pass: pixels carry the fill. Fail: they do not, and the ceiling is not drawn
by this renderer at all, which the two emitter calls of section 8as make
unlikely but do not exclude.

### Limits

Seven frames of one scripted route. The gate test is evidence, not proof: a
route may cross a sector without a gate inside it, so a track with no roofed
gate could still pass under a roof between gates. Scene 4 has one roofed
sector and no roofed gate. ~~Nothing here measures a ceiling's mapping, which
remains the floor's convention, assumed.~~
**Batch 702:** the ceiling's mapping is the floor's, read in `src/game/render_box.c` and compared on
1,202 ceilings (§8g).

## 8bo. There is one texture base, the record declares it, and the old one was wrong

Planting a ceiling to measure its mapping turned up something larger. The
project has used **two** texture bases since the beginning — `0x390AF0` for a
kind-0 page and `0x38BDF8` for a kind-2 one. There is one, it is
`0x38BDF8`, and every floor this project has exported was read 0x4CF8 bytes
too high.

### How the wrong one survived

Texture spec section 3f records the sweep that found `0x390AF0`: with a
region filled, the high half of the street record's offset was walked until
the street stopped showing the fill, **which pins the page's address to one
64 KB step**. The two candidate bases differ by `0x4CF8`, about 19.7 KB —
well inside one step, so the sweep never chose between them. What chose was
the observation that `0x390AF0` puts the street at `0x3A0000`, the roundabout
at `0x3B0000` and the page after at `0x3F0000`: "three round addresses out of
a base that is not round is the corroboration."

Roundness is not evidence. It is a property of the *candidate*, not of the
data, and here it picked the wrong one.

### Five lines that agree on the other base

| evidence | at `0x390AF0` | at `0x38BDF8` |
| --- | --- | --- |
| page 50 planted on **every** sector's floor, then filled | nothing | **15,650 pixels** of road |
| the same page planted as sector 163's **ceiling** | 0 of 12 pixels | **12 of 12** |
| page 10, the street, rendered | spliced: a road edge above, another texture below | a clean kerbed carriageway, centred |
| page 11, the roundabout, rendered | **split down the middle**, two half-arcs offset at a vertical seam | one continuous annulus, kerbs and dashes unbroken |
| the renderer itself | — | a **single** base: the wall drawer's `ldr r3, [r4]` of section 8bb, with no second one anywhere in the path |

The fourth row is the one that settles it, because the roundabout is the
picture texture spec section 3f offered as its own confirmation. It was
spliced, and each half looked enough like a roundabout that nobody looked
twice.

### The cartridge has been declaring it all along

The scene table's record carries the base at `+0x08`:

| scene | `+0x08` | |
| --- | --- | --- |
| 0, 1, 2, 3 | `0x0838BDF8` | `rom:0x38BDF8` |
| 4 | `0x0837A93C` | `rom:0x37A93C` |

`0x390AF0` appears nowhere as a declared base. The value this project reached
by sweeping and rounding was never in the data; the value beside it was, in a
field the reader already knew — section 3f names `+0x08` as "the **wall**
pages' base", which is exactly right except for the word *wall*.

### What that also unlocks

Scene 4 was excluded from every export because "its offsets start again from
zero, so reading them against this base would invent addresses". They start
again from zero because **scene 4 declares its own base**, `rom:0x37A93C`.
Read there, its five records resolve: two 2x2, a 256x1 strip, and two
256x128 pages, of which record 4 renders as two panels of dark surface with
yellow-and-black chevron markings — real art, correctly framed. `scene_blocks`
now carries `blob_base` per scene, taken from the record rather than from a
constant.

### Limits

The in-game measurements are one frame of one scene. The pictures are
judgements, but the roundabout's seam is a structural fact, not a matter of
taste: at the old base the two halves do not meet. Scene 4's pages are
decoded and rendered here, not yet exported by the tool's own path, and
~~nothing has been measured about scene 4 in the running game.~~
**Batch 702:** 1,012 pages of the garage, which is scene 4, have since been worked out to the byte
(§8bp).
The old base's
own evidence is kept in texture spec section 3f with its correction beside
it, as the evidence contract requires.

## 8bp. Scene 4 exported, and an option that did nothing

Section 8bo found that every scene declares its texture base at the record's
`+0x08`, and that scene 4's is its own. Threading that through the readers
removes the last excluded scene.

### Two refusals, both removed

`page_table` refused scene 4 outright — "its offsets start again from zero,
so reading them against this base would invent addresses". They start again
from zero because the base they count from is scene 4's own; with the base
taken from the block rather than from a module constant, the refusal has
nothing left to protect and is gone.

The exporter had a `--base` option that was **reported in the manifest and
passed to nothing**: every read inside it used the module constant, so the
option could not change a single byte of the output. It now defaults to the
scene's declared base and is threaded through `page_address`, `page_surface`
and `export_page`, and the manifest records the base used, the base the scene
declares, and whether the two differ.

### What scene 4 holds

Five records, all kind 0, exported at `rom:0x37A93C`:

| record | shape | at | |
| --- | --- | --- | --- |
| 0 | 2x2 | `rom:0x37A93C` | identical to record 1, byte for byte |
| 1 | 2x2 | `rom:0x37A940` | |
| 2 | 256x1 | `rom:0x37A944` | a one-row strip |
| 3 | 256x128 | `rom:0x37AB44` | two panels, chevrons |
| 4 | 256x128 | `rom:0x382B44` | the same pair, a second variant |

Records 3 and 4 render as two dark panels, each lit towards its centre and
carrying a yellow-and-black **chevron** at its inner edge. Scene 4's geometry
is three sectors, twelve boundary edges, all twelve solid, no portals — and
its **one roofed sector names page 3**. ~~So the chevrons are a ceiling, which
fits a short enclosed space rather than a street.~~
**Batch 702:** they are the garage's **floor**. The third sector has the flag of a chain, and
`Render_DrawBox` draws its two members in its place: each has page 3 as its floor and no ceiling
(`src/game/render_box.c`; `sMenuWorldNodes`, `src/data/track_lists.c`).

With `page_table` serving the scene, `extract_track` now writes
`nfsu2_scene4_floors.glb`: one primitive on page 3, four walls, sixteen
triangles. Before this it wrote nothing textured for scene 4 at all.

### Limits

~~Scene 4 is read and exported, not measured: nothing in this project has
captured it in the running game, so its base is corroborated by the record
that declares it and by the pages rendering as coherent art, not by a frame.~~
**Batch 702:** the room is worked out from these records to the byte on 1,012 garage pages ([engine
doc](../docs/NFSU2_ENGINE.md), "The pixels of the garage"), which confirms the base.
Its palette is its own and only bank 0 was used. Records 0 and 1 are two
bytes of colour each and carry no picture worth the name; record 2 is a
single row.

## 8bq. A wall is affine up and perspective-correct across

The vertical is settled. The horizontal has only ever been read out of one
instruction — the shift at `0x0814A40C` — and never measured. Measuring it
needs no new capture: section 8bm already pinned the position each of the 24
columns samples, and the span between the first and the last **is** the
horizontal measurement.

### The two axes are not built the same way

The texel loop's index is `(coord >> 15) & mask`, stepped by a constant per
screen row: affine, with no depth term, which sections 8at and 8bc measured.
The horizontal index is not that at all:

```
08149418  ldr r2, [sp, #0x40]        the coordinate, from the projected record
0814941C  ldr r0, [r2, r0, lsl #2]   the reciprocal table at 0x0875B738
08149420  asr r3, lr, #4
08149424  mul r1, r0, r3             coordinate x 2^24/(depth + 1)
0814943C  asr r1, r1, #0x17          >> 23
08149440  str r1, [sp, #0x78]        -> the first of the span's two indices
```

and the same three instructions again for `sp+0x7c`. So the horizontal index
is **divided by the depth** through the same reciprocal table at
`0x0875B738` that the rest of the renderer uses, and scaled by `>> 23` — not
by the `>> 15` that defines a texel on the vertical axis.

> A wall in this game is **affine up its height and perspective-correct
> across its width**.

That is exactly what section 8bm saw without naming it: the position step
rose monotonically from 9 to 17 across the face. An affine axis cannot do
that; a perspective-divided one must.

`sp+0x40` is loaded from the **projected record's** `+0x10` or `+0x14`
(`0x08149120` and `0x0814916C`), chosen by the same `tst r1, #2` on `+0x30`
that picks the height pair. The edge's own `+0x40` reaches it only through
the edge setup, which writes `ip + (u << (+0x1E - 1))` into the structure's
`+0x14` at `0x0814A40C` — one hop that is read but not yet followed to the
projected record.

### The exporter's horizontal is on the wrong footing

`wall_uv` computes `across` as `(|+0x40| << (log2 positions - 1)) / 2^15` —
the **vertical's** unit, `2^15` per step, applied to an axis that does not
use it. On edge 707, `+0x40` is 576 and page 150 has 512 positions, so the
exporter lays **4.5 passes**. ~~The wall actually spans 303 of 512 positions,
which is **0.592 passes**: the exporter is out by a factor of about **7.6**
on the one wall that has been measured.~~
**Batch 702:** the 303 positions are only the part of the wall in view. The whole wall takes 576 /
256 = **2.25 passes**, so 4.5 was twice too many, not 7.6 times.

This is the same shape of error that section 8bg found on the vertical.
~~It is left standing rather than patched, because one wall is not a law.~~
Section 8br took the second and third points and patched it: the error is
exactly **eight**, three bits of shift.

### Next

Follow the one unread hop: the edge setup's `0x0814A40C` writes the
structure's `+0x14`, and the projected record's `+0x10` and `+0x14` are what
the span setup reads. Relating them closes the chain statically, and a second
isolable wall on another page gives the second point a law needs.

### Limits

One wall, one camera, one page. The 303 positions are section 8bm's
measurement, carried here rather than retaken, and they are the span across
the wall's **drawn** width — ~~the isolation of section 8ah showed that width
to be the whole wall, but nothing re-checked it for this purpose.~~
**Batch 702:** it was not the whole wall: 24 pixels of about 51 were in view, worked out from §8bv's
divisor and the law below.
The
perspective reading is from the instructions; nothing here patches the
horizontal index to confirm it the way section 8be patched the vertical's.

## 8br. The horizontal law, measured three times on one wall

Section 8bq left the exporter's `across` standing because one measurement
cannot carry a law. The second point does not need a second wall: the same
wall with a different `+0x40` varies the one input the law depends on, at the
same camera, the same page and the same isolation — which is how section 8ah
took the vertical's second point, by forcing `+0x18`.

### The instrument, and three points

Section 8bm's: every entry of page 150's line table is set to one of two line
numbers by a bit of its own index, the two lines are filled with the two
known palette indices, and a column's colour is then that bit of the position
it samples. Six captures give each column's position; the steps stay far
below the modulus, so they are exact.

| `+0x40` | positions the face spans | per unit |
| --- | --- | --- |
| 576 | 284 | 0.4931 |
| 288 | 142 | 0.4931 |
| 144 | 71 | 0.4931 |

The ratios are **2.0000, 2.0000 and 4.0000** to four places, and the constant
is the same to four places at every point. The span is exactly linear in
`+0x40`, so the exporter's error is a **unit**, not a curve.

Those spans are over the 21 interior gaps. At `+0x40` of 288 and 144 the
first two columns read the same position and then jump — an artefact of the
leading edge, not of the law — so the leading gap is dropped from all three
and the comparison stays like for like. Over the whole face the figures are
303, 160 and 84.

### The bias is four, and the error was a factor of eight

`wall_uv` shifts the stored `+0x40` left by `log2(positions) - bias`. With
`bias = 1`, read out of the instruction at `0x0814A40C` and never measured,
edge 707 lays 2,304 positions. With `bias = 4` it lays **288**, which sits
inside the spread the face itself gives — 284 over the interior gaps, 303
over the whole of it. The old value is out by `2^3`, and a power of two is
what a shift should be wrong by.

~~`WALL_U_SHIFT_BIAS` therefore moves from 1 to 4.~~ It did, and section
8bs then found the whole **form** wrong: the page does not enter at all, and
page 150 is the one shape on which the two forms agree.

### What is still not tested

The **form**. The shift tracks `log2` of the page's position count, and every
point above is page 150, so nothing here distinguishes "`log2(positions) - 4`"
from "a fixed shift of 5". Section 8ai already has the instrument: put page
46 or page 37 on the same wall, whose position counts are 64 and 128, and
measure the span again. If the span in *passes* holds, the shift tracks the
page; if the span in *positions* holds, it does not.

### Limits

One wall, one camera, one page shape, three forced values of one field. The
leading gap is dropped on evidence of an artefact, not on a reading of why it
occurs. The hop section 8bq named — the edge setup's `0x0814A40C` against the
projected record's `+0x10` and `+0x14` — is still unread, so the bias of 4 is
fitted to a measurement rather than derived from the code.

## 8bs. The page does not enter the horizontal, and 8br's agreement was a coincidence

Section 8br fitted a bias on page 150 and said in its own limits that the
form was untested: the shift tracks `log2` of the page's position count, and
every point was that one page. Putting other pages on the same wall tests it,
and the two candidates predict very different spans.

### Three page shapes, one wall

Page 150 has 512 positions, page 37 has 128 and page 46 has 64. Each was put
on edge 707 by its `+0x2C`, with the other edges that wear it blanked, and
the span measured with section 8bm's instrument rebuilt for that page's own
line table.

| positions | measured span (face / interior) | fixed shift of 5 | shift tracking `log2` |
| --- | --- | --- | --- |
| 512 | 303 / 284 | **288** | 288 |
| 128 | 75 / 71 | **72** | 18 |
| 64 | 37 / 35 | **36** | 4.5 |

A fixed shift brackets all three. A shift that tracks the page misses two of
them by a factor of four and eight, and matches the third only because
`log2(512) - 4` happens to equal 5. **Section 8br's bias was the right
answer on the one page where the wrong form gives it.**

### What the law is

> ~~`across` is `(+0x40 << 5) / 2^15` passes, with **no page term at all**.~~
>
> **Batch 702:** `across` is `+0x40 / 256` passes, with no page term. The form was right, and the 5 is
> what the camera saw: a quarter of the wall's passes (`src/game/render_clip.c`, l. 301 to 340).

In passes the three measurements are the same number — ~~`288/512`, `72/128`
and `36/64` are each **0.5625**~~ — so a wall shows the same *fraction* of
whatever page it wears. **Correction, from §8bu:** those three fractions are
the fixed shift's *predictions*, not the measurements. The measured interior
spans give `284/512` and `71/128`, both **0.5547**, and `35/64`, **0.5469** —
page-independent to within one position of 512, which is the point the
section was making, but the number is 0.5547 and not 0.5625. The per-page shift the ROM applies at `0x0814A40C`
must therefore cancel downstream, the way the `<< 7` and `>> 7` of section
8ao cancel against each other.

That also squares the horizontal with what section 8ai found for the
vertical, which is the same statement turned the other way up: swapping the
page under a wall changed neither axis's behaviour, because neither axis
reads the page's size.

~~`wall_uv` drops `positions.bit_length()` and uses `WALL_U_SHIFT = 5`.~~
**Batch 702:** it divides by 256 now (`WALL_LENGTH_PER_PASS`, `scripts/extract_track.py`);
§8l has the two other corrections of the walls. The GLB maps themselves were not set beside a page of the game.

### Limits

Three page shapes, one wall, one camera, one value of `+0x40` per page —
section 8br varied the field on page 150 only, so linearity is measured on
one shape and the shift's independence from the page on one field value.
The cancellation downstream of `0x0814A40C` is inferred from the measurement,
not read: ~~that hop remains unfollowed, so this is still a fitted law rather
than a derived one.~~ Section 8bt followed the hop and derived the form: the
page term cancels in the code, and only the numeric `0.5625` stays measured.

## 8bt. Following the hop: the page cancels in the code, and the 5 is the camera

Section 8bs ended with the law's form measured and its mechanism assumed: a
wall shows the same fraction of whatever page it wears, so the per-page
shift the ROM applies at `0x0814A40C` *must* cancel, but nothing had been
read that cancels it. This section reads the whole chain, from the edge
setup's two stores to the index the texel loop uses.

### One record, two names

Section 8aj called `r5` in the edge setup "the structure the edge setup
fills" and section 8bf called the span setup's `r6` "the projected record".
They are the same 0x34-byte per-edge record, which is why the chain looked
broken at this hop:

- The edge setup writes `[r5, #0x10]` and `[r5, #0x14]` in two mirrored
  branches, and `[r5, #0x1c]` / `[r5, #0x24]` at the sites of section 8aq.
- The span setup loads `[r6, #0x10]` and `[r6, #0x14]` at `0x0814912C` /
  `0x08149120`, and reads the vertical from `[r6, #0x1c]`.
- Section 8aq already proved the identity behaviourally: doubling the write
  at `0x0814A424` doubled the vertical bands the span setup produced.

The mirroring corroborates it structurally. The edge setup picks which end
goes where:

```
0814a3e0  str   ip, [r5, #0x14]        the near coordinate
0814a3e8  ldrb  r3, [r2, #0x1e]        the page's position shift
0814a3ec  sub   r3, r3, #1
0814a3f0  add   r3, ip, r6, lsl r3     + (+0x40 << (+0x1E - 1))
0814a3f4  str   r3, [r5, #0x10]        the far one
0814a3f8  b     0x0814a414
0814a3fc  str   ip, [r5, #0x10]        the mirrored branch
0814a404  ldrb  r3, [r1, #0x1e]
0814a408  sub   r3, r3, #1
0814a40c  add   r3, ip, r6, lsl r3
0814a410  str   r3, [r5, #0x14]
```

and the span setup swaps them back the same way, `[r6+0x14]` into `[sp+0x40]`
on one branch and `[r6+0x10]` into it on the other. So **`+0x10` and `+0x14`
are one edge's two horizontal texture coordinates, differing by exactly
`+0x40 << (+0x1E - 1)`.**

### The chain from that difference to an index

Four stages lie between the stores and the texel loop, and every one of them
is linear in the stored coordinate:

| site | instruction | effect on the coordinate |
| --- | --- | --- |
| `0x0814A000` | `ldmda r1, {r0, r1}` then `sub r0, r1, r0` | differences the pair |
| `0x0814A00C` | `bl 0x0814DAA8` (`umull`, `>> 24`) | scales the difference |
| `0x0814A098` | `add r2, r2, r7` into `[r5, #0x10]` | accumulates per scanline |
| `0x081491A8` | `bl 0x0814DAFC` (`table[r1]`, `>> 8`) | `x 65536 / ([r6+0x04 or 0x06] + 1)`, per end |
| `0x081491C8` | `rsb r0, r3, r0` then `bl 0x0814DA80` | difference / span length = the per-column step |
| `0x081492BC` | `mla r1, r2, r1, ip` into `[sp, #0x40]` | accumulates per column |
| `0x08149420` | `asr r3, lr, #4`, `mul r1, r0, r3`, `asr r1, r1, #0x17` | `x table[depth] >> 23` |

The last row is the divide that produces the index, and it composes to a
clean form. With `table[k] == 2^24 / (k + 1)`:

```
index = ((coord >> 4) * 2^24/(d+1)) >> 23  =  coord / (8 * (d+1))
```

`d` is `r7 >> 12` at `0x081493F8`, the running depth — bounds-checked
against `0x6000` at `0x08149400` — and it does not depend on the horizontal
coordinate at all. The second divide at `0x08149430` repeats the whole thing
half a step along, so a span gets two perspective-divided ends and
interpolates between them: the per-scanline correction of section 8bq, now
read rather than inferred.

### Why the page cancels

Every stage above multiplies the coordinate by something, or adds a constant
to it, or differences two of them. Nothing masks it, wraps it, or indexes a
table with it. So the index difference across an edge is

```
index span = K * (+0x40 << (+0x1E - 1))
```

for one composite `K` that is built from the camera and the span geometry and
contains **no page term**. The line table has `1 << +0x1E` entries, so one
pass over the page is `2^(+0x1E)` indices, and

```
passes = index span / 2^(+0x1E) = K * (+0x40) / 2
```

**The `2^(+0x1E - 1)` the edge setup put in divides out against the
`2^(+0x1E)` positions the index is measured in.** That is the cancellation,
and it is not the shift-back the handoff predicted: no instruction shifts by
`+0x1E` again. The page term cancels because the page's own position count is
the unit the index is read in — the same reason a fraction of a page is the
page-independent quantity, which section 8bs measured without being able to
say why.

### What the 5 actually is

The form is now derived; the number is not. Matching the derived
`passes = K * (+0x40) / 2` against section 8bs's measurement, with
`+0x40 = 576` and 0.5625 passes on all three page shapes, gives

```
K = 2 * 0.5625 / 576 = 1/512
```

~~`K = 1/512`.~~ **Correction, from §8bu:** 0.5625 is the fixed shift's
prediction, not the measurement. The measured interior span is 284 of 512,
so `K = 2 * 284/512 / 576 = 1/519`, and section 8bu splits it further into
`K = A / (e + 1)`.

so `WALL_U_SHIFT = 5` is a restatement of `K = 1/512` at this camera, exactly
as `WALL_V_PER_TEXEL = 212` was a restatement of the clip's share before
section 8bg split it. ~~**The horizontal has no camera-independent constant
either.** The exporter keeps the 5 because it is the measured value at the
harness's camera, and `WALL_U_SHIFT_IS_THE_CAMERA = True` records that it is
not a format constant.~~
**Batch 702:** it has one, read in the sources: 256 of `+0x40` to a pass. u is `+0x40 << (+0x1E -
1)` in 128ths of a column (`src/game/render_clip.c`), and the drawer takes `u / 128` columns after
the perspective (`src/game/asm/render_emit_wall.s`). The 5 came from a wall seen in part.

### Limits

The derivation is of the *form*, on one read of one path: the chain is
linear, so the page cancels, so `passes` is proportional to `+0x40` with a
page-independent constant. The constant itself is still one camera's
measurement, ~~the semantics of `[r6+0x04]` / `[r6+0x06]` — the per-end
scalars the `0x0814DAFC` call divides by — are not established~~ — §8bu
forced them and measured the divide — and the
derivation covers the wall emitter at `0x08149060` only; whether the ceiling
and floor emitters share the chain is untested.

## 8bu. Forcing the per-end scalar: K splits, and the table has an end

Section 8bt left `K` a single opaque composite and named its first term: the
per-end divide at `0x081491A8`, where each of the edge's two horizontal
coordinates is multiplied by `65536 / ([r6+0x04 or 0x06] + 1)`. Those two
scalars live in a RAM record, so no field patch reaches them. The two
instructions that *fetch* them do:

```
rom:0x1491A4  E1A01007  mov r1, r7      r7 = ldrsh [r6, #6]
rom:0x1491B4  E1A01005  mov r1, r5      r5 = ldrsh [r6, #4]
```

Rewriting each as `mov r1, #N` forces the divisor while leaving `r7` itself
alone, which matters: the span loop goes on using `r7` as the running depth
at `0x081493F8`, so the perspective must survive the patch. It does — every
forced frame's position ramp still rises with a growing step.

### The prediction, and what it cost to measure

> `span(N) * (N + 1)` is constant, because the pre-scale is a multiply by
> `65536/(N+1)` and every later stage is linear (§8bt).

Written before the measurement, and three things had to be fixed before it
could be tested at all:

- **A plain `mov` immediate is one byte, and one byte is far too small.**
  `N = 63` means a multiply by 1024, and the span came out 916 of 512
  positions: the index ran off the end of the line table into the pixels
  that follow it, so all 24 columns read texture bytes as line numbers. The
  real scalar is of order `2^13`, which needs ARM's rotate field —
  `mov r1, #0x1000` is `E3A01A01`.
- **Six bit planes read the position only modulo 64.** At the forced values
  the steps reach 40, which that reading silently wrapped. Nine planes cover
  the page's 512 positions, so the position comes out absolute.
- **An all-or-nothing purity check cried wolf.** Every patched frame carries
  a constant 26-pixel fringe — the same 26 at two different `N` — so no
  column is *perfectly* uniform and the first version of the check rejected
  valid frames. The dominant colour's share is 0.96, and judging a column by
  that share passes them.

### The measurement

Page 150 on edge 707 of scene 2, `+0x40 = 576`, the span over the interior
gaps, which is the convention §8bm and §8bs measured in:

| forced `N` | span of 512 | predicted | product `span * (N+1)` |
| --- | --- | --- | --- |
| — (control) | **284** | — | — |
| 16384 | 165 | — (the base) | 2,703,525 |
| 12288 | **220** | 220.0 | 2,703,580 |
| 8192 | **331** | 330.0 | 2,711,883 |

**The product is constant to 0.31% over a twofold range of `N`.** Every run
is inside the table, rises all the way across the face, and keeps all 24
columns on the wall. So the per-end scalar is a divisor of the horizontal,
exactly as `65536 / (value + 1)`.

### Two corroborations worth as much as the result

The control was run through the *same nine-plane pipeline*, and it reproduced
§8bm's six-plane reading: span **284**, and steps
`11 10 11 11 11 12 12 12 13 13 13 14 13 15 15 15 16 17 16 17 17` against
§8bm's `… 10 11 10 11 11 11 12 …` — with **0 of 216 column-planes mixed**,
which also proves the 26-pixel fringe belongs to the patch and not to the
instrument.

And the reciprocal table's extent, checked against the code's own bound:
`cmp r0, #0x6000` at `0x08149400` says 24576 entries, and **all 24,576 words
from `rom:0x75B738` match `2^24/(k+1)` exactly** — not sampled, every one.
The word at index 32768 is `0x03030303`, which is not a reciprocal at all,
and that is precisely why `N = 0x8000` produced garbage. The pre-scale at
`0x0814DAFC` has **no bound check of its own**, so it trusts its caller.

### What K is made of now

Reading the constant product backwards through the control gives the real
scalar:

```
e + 1 = 2,706,329 / 284   ->   e = 9528
```

and `K` splits:

```
K = A / (e + 1)        A = 18.35, measured
```

`e = 9528` is of order `2^13`, which squares with the same register being
shifted right by 12 before it indexes the table at `0x081493F8`: the two
divides read one quantity at two precisions. What remains in `A` is the
span-length divide at `0x081491C8` and the per-column depth divide at
`0x08149420`.

### Limits

`e = 9528` is the **effective equal-ends value**: the patch forces both ends
to the same `N`, while unpatched the two ends carry their own scalars, so
this is the single value that reproduces the real span and not necessarily
either end's. One wall, one camera, one page, one value of `+0x40`; three
forced points over a twofold range, all on the same side of the real value.
The *semantics* of `[r6+0x04]` / `[r6+0x06]` are still not established — that
they are divisors is measured, ~~that they are depths is an inference from
their magnitude and from the `>> 12` at `0x081493F8`~~ — §8bv refutes that
inference: the quantity the index divides by is about 184 times larger, so
the two divides do **not** read one value at two precisions. And `A = 18.35`
is one number standing for two unmeasured divides.

## 8bv. Measuring A: the span length divides, and the chain is short by 143

Section 8bu split `K` into `A / (e + 1)` and left `A` holding two divides.
This section forces the first, and the second falls out of the arithmetic as
a number rather than a measurement.

### The span length is used twice, and only one use is patched

```
081490a0  rsb  r8, ip, r0       r8 = the span's column count
081490c4  cmp  r8, #1           nothing to draw at one column or less
081491c4  mov  r1, r8           <- the divisor index
081491c8  rsb  r0, r3, r0       the two ends' difference
081491cc  bl   0x0814da80       (difference * table[r1]) >> 24
081491d4  str  r0, [sp, #0x28]  -> the per-column step
...
08149580  subs r8, r8, #1       and r8 is ALSO the loop counter
```

Rewriting `mov r1, r8` (`rom:0x1491C4`, `E1A01008`) as `mov r1, #N` forces
the **divisor** while the loop goes on walking the real count. That is the
same shape of split §8bg found on the vertical, where the step divided by the
unclipped `r4` while the loop ran the clipped count — and it is why the patch
must go on the `mov` and not on `r8` itself, which would move the geometry.

### The measurement

Page 150 on edge 707 of scene 2, `+0x40 = 576`, the span over the interior
gaps, nine bit planes:

| forced `N` | span of 512 | predicted | product `span * (N+1)` |
| --- | --- | --- | --- |
| — (control) | **284** | — | — |
| 49 | 145 | — (the base) | 7,250 |
| 74 | **97** | 96.7 | 7,275 |
| 99 | **72** | 72.5 | 7,200 |

Constant to **1.0%** over a twofold range of `N`, every run rising all the
way across the face and inside the table, and — the point of patching the
`mov` — **the geometry unmoved in every single run**, the wall occupying the
same 24 columns and the same rows as the control.

Read backwards through the control, `7242 / 284 - 1 = 24.5`, and the mask
finds the wall **24 columns** wide. So `r8` is the span's column count, the
divide at `0x081491C8` is a divide by it, and its value agrees with what the
screen shows. The measurement cannot separate 24 from 25 — the product's 1%
spread puts it at `24.5 +- 0.3` — so which end is inclusive is still open.

`A` therefore splits once more:

```
A = B / (L + 1)      L = 24.5, so B = 18.35 * 25.5 = 468
```

### And then the chain does not close

With both terms measured, the whole of §8bt's chain can be composed from the
instructions and compared against the screen. Taking `+0x40 = 576` and page
150's `+0x1E` of 9, so a delta of `576 << 8 = 147456`; the pre-scale's
`x 65536 / (e + 1)`; the span-length divide by `L + 1`; accumulation over
`L` columns; and the index's `/ (8 * (d + 1))` with `d = r7 >> 12` and
`r7 = 9528` from the record:

| point | composed | measured | ratio |
| --- | --- | --- | --- |
| unpatched | 40,598 | 284 | 143.0 |
| scalar forced to 16384 | 23,611 | 165 | 143.1 |
| scalar forced to 12288 | 31,480 | 220 | 143.1 |
| scalar forced to 8192 | 47,219 | 331 | 142.7 |

**The gap is a constant 142.9 ± 0.25**, a spread of 0.31%. It is not an
error in either measured
divide: the scalar varies by a factor of two across those rows and the ratio
does not move, and the span-length term is the same in all four. It is not
the unmeasured base coordinate `ip` either — in the three forced rows both
ends carry the *same* scalar, so the difference is exactly
`delta * 65536 / (N + 1)` and `ip` cancels out of it.

So one factor in the chain is mis-read, by a constant, and the arithmetic
says where it most likely is. Closure needs `8 * (d + 1) = 3431`, that is
`d + 1 = 429` and a running depth of about `1.75e6` at the index site —
**184 times the 9528 the record holds**, although `r7` is initialised from
`[r6+0x06]` and advanced by `mla r7, r2, lr, r7` at `0x081492C4`. That
resolves the oddity §8bu flagged, which it could only note: the per-end
scalar and the index's depth are *not* one quantity at two precisions. They
differ by two orders of magnitude, and §8bu's inference that the scalars are
depths does not survive it.

### Limits

Four points, one wall, one camera, one page, one value of `+0x40`. `L = 24.5`
is a bracket, not an integer. `B = 468` is arithmetic on two measurements,
not a measurement. The missing 143 is **localised, not identified**: the
depth term is where the composition needs it, but a mis-read shift anywhere
in the chain would look the same, and nothing here measures the depth — the
next experiment forces the table argument at `0x0814941C` to read it
directly. Until it does, the chain is confirmed *relatively*, term by forced
term, and refuted *absolutely*. ~~Closure needs `d + 1 = 429`.~~ §8bw
measured it: 200.2, so the prediction of 429 is refuted while the *direction*
of the localisation was right.

## 8bw. Reading the depth: 200, not 2 and not 429, and 143 becomes 2.13

§8bv left two rival depths, which predicted opposite things for the same
forced value — and so a single sweep settles them. The index is built twice
per span, once for each end, and both are forced to the same `N`:

```
081493f8  asr  r0, r7, #0xc           E1A00647   the near end's depth index
08149400  cmp  r0, #0x6000            E3500A06   the table's length
0814940c  asr  ip, r3, #0xc           E1A0C643   the far end's, half a step on
0814941c  ldr  r0, [r2, r0, lsl #2]              table[r0]
08149428  ldr  ip, [r2, ip, lsl #2]              table[ip]
```

Forcing only the near one would leave a span interpolating between two
different depths, and its columns would read a mixture.

### Forcing the depth flattens the perspective

Before any arithmetic, the frames say plainly that this is the perspective
divide. The control's per-column steps **rise** across the face, as every
measurement since §8bm has shown; at a forced constant depth they are
**flat**:

| run | steps | spread |
| --- | --- | --- |
| control | 10 … 17 | **7** |
| `N` = 428 | 6, 7 | 1 |
| `N` = 856 | 3, 4 | 1 |
| `N` = 1712 | 1, 2 | 1 |

A spread of one is quantisation. An affine axis cannot rise, and this one
stops rising exactly when the depth stops varying.

### The measurement

| forced `N` | span of 512 | predicted | product |
| --- | --- | --- | --- |
| — (control) | **284** | — | — |
| 428 | 134 | — (the base) | 57,486 |
| 856 | **67** | 67.1 | 57,419 |
| 1712 | **33** | 33.6 | 56,529 |

Constant to **1.7%** over a *fourfold* range, every run inside the table,
rising monotonically, with **0 of 216 column-planes mixed** and the geometry
unmoved. Read backwards through the control:

```
d + 1 = 57145 / 284 = 201.2      so the depth index is 200.2
```

**Neither hypothesis was right.** The record's own scalar gives
`9528 >> 12 = 2`; §8bv's closure demanded 429; the measurement is 200. So
§8bv's *direction* was right — the depth is two orders of magnitude above
what the record holds — and its *number* is refuted. The running depth at
the wall is about `200 × 4096 = 819,200`, which is **86 times** the 9528 in
`[r6+0x06]`, although `r7` is initialised from it.

### 143 becomes 2.13

Recomposing §8bv's chain with the measured depth instead of the assumed one:

| point | with `d+1 = 3` | with `d+1 = 201` | measured | ratio |
| --- | --- | --- | --- | --- |
| unpatched | 40,598 | 606 | 284 | 2.13 |
| scalar forced to 16384 | 23,611 | 352 | 165 | 2.14 |
| scalar forced to 12288 | 31,480 | 470 | 220 | 2.14 |
| scalar forced to 8192 | 47,219 | 705 | 331 | 2.13 |

**The depth accounted for a factor of 67 of the 143, and what is left is
2.13 ± 0.01** — a residual flatter than any term in the chain, which is what
a single missing constant looks like.

There is a candidate in plain sight. The emitter's loop advances its screen
cursor by **two** at `0x08149588` (`add r2, r2, #2`), so if the step is
accumulated over half as many columns as the span is wide, the composed
value halves and the residual becomes **1.07** — closure to within the
combined uncertainty of four measured terms. That is a candidate, not a
result: nothing here counts how many times the step is applied.

### Limits

`d = 200.2` is the **effective** value, as `e` and `L` are: the real depth
varies across the face, which is the whole point of the axis, so 200 is the
single constant that reproduces the span and not the depth at any one
column. Three forced points, one wall, one camera, one page. The forced runs
all lie *below* the real value in index terms, and the `N = 1712` point's
span of 33 carries a 3% quantisation of its own. ~~The residual 2.13~~ —
§8bx restates it as 1.86 on a count-free quantity, part of the 2.13 having
been a counting mismatch of this section's own — is
**not** explained — ~~the stride at `0x08149588` is a candidate that would
leave 7% unaccounted, itself within the combined uncertainty~~, refuted in
§8bx by counting, which is
exactly why it had to be measured rather than assumed. The next experiment
counts the step's applications directly: at a forced constant depth the axis
is affine, so the per-column step is readable.

## 8bx. Counting the step: once per column, and the residual is not a shift

§8bw left one candidate for its residual — the emitter's loop advancing its
screen cursor by two at `0x08149588` — and the way to test it is to count,
not to compose. The forced frames of §8bw already hold the answer, so this
section spent one new capture, not thirty.

### Per column means per pixel

The wall's mask is **contiguous**: columns 214 to 237 of the frame, 24 of
them, with no gaps. So a step "per column" is a step per screen pixel
column, and the interior span of §8bm's convention covers **21 gaps**, from
column 216 to column 237.

### The count

At a forced constant depth the axis is affine, so a step applied once every
*two* columns would leave one gap of **zero** in each pair — a staircase with
flat treads. There are none:

| run | gaps | zero | min | max | mean |
| --- | --- | --- | --- | --- | --- |
| depth 428 | 21 | **0** | 6 | 7 | 6.381 |
| depth 856 | 21 | **0** | 3 | 4 | 3.190 |
| depth 1712 | 21 | **0** | 1 | 2 | 1.571 |
| scalar 16384 **and** depth 856 | 21 | **0** | 1 | 2 | 1.810 |

**The step is applied once per screen column, and the stride of 2 at
`0x08149588` is refuted** as the missing factor. (The wall's per-column
heights *do* come in pairs — 36, 36, 35, 35, 34, 34 … 27, 27 — but that is
equally consistent with quantising a slope of 9 rows over 23 columns, and
two runs of four in the same list say it is quantisation. It proves nothing
about a stride.)

### The residual, restated so no count enters it

The per-column step is the one quantity that does not depend on how many
columns anything covers. Composed from the instructions, with
`delta = 576 << 8`, `difference = (delta * table[scalar]) >> 8`,
`step = (difference * table[r8]) >> 24` and `per column = step / (8(d+1))`:

| run | composed, `r8` = 24 | composed, `r8` = 25 | measured | ratio |
| --- | --- | --- | --- | --- |
| depth 428 | 11.815 | 11.361 | 6.381 | 1.852 / 1.780 |
| depth 856 | 5.915 | 5.687 | 3.190 | 1.854 / 1.782 |
| depth 1712 | 2.959 | 2.845 | 1.571 | 1.883 / 1.811 |
| scalar 16384, depth 856 | 3.438 | 3.306 | 1.810 | **1.900 / 1.827** |

So the residual is **1.83 to 1.90**, the bracket being `r8` = 25 against
`r8` = 24, and it holds to 1.7% across a fourfold range of depth.

That also **corrects §8bw**: its 2.13 was composed over `L = 24.5` columns
against a span measured over 21 gaps, and `2.13 * 21 / 24.5 = 1.83`. A
seventh of §8bw's residual was its own counting.

### It is not an effective substitution, and it is not a shift

Two possibilities are closed here.

The composition used `e = 9528`, which is §8bu's *effective equal-ends*
value — defined under a patch that forced both ends to one scalar, then
applied to runs where the ends carry their own. That is a real
approximation, and it is not the residual: the last row of the table forces
the **scalar and the depth together**, so nothing effective is left in the
composition, and the ratio is unchanged.

And every shift in the chain has now been read directly rather than
inherited: `>> 8` at `0x0814DAFC` (`lsr r2, r3, #8` then
`orr r0, r2, r4, lsl #24`), `>> 24` at `0x0814DA80` (`lsr r2, r3, #0x18`
then `orr r0, r2, r4, lsl #8`), and `>> 4` then `>> 23` at `0x08149420` and
`0x0814943C`. **1.86 is not a power of two**, so no single mis-read shift
can produce it. The missing factor is a term, not a shift.

One candidate is left in the instructions: the span setup builds a **pair**
of indices half a step apart — `add r3, lr, r2, asr #1` at `0x08149430`
feeds `[sp+0x7C]` while `[sp+0x78]` takes the coordinate itself — and the
texel loop at `0x0814DB24` interpolates between them. If what advances the
texture across a span is the pair's difference rather than the step, that is
half the step. But that predicts exactly 2, and the measurement is 1.86, so
it stands on the same footing the stride had before this section counted it.

### Limits

`r8` is still a bracket, 24 or 25, and it moves the residual by 4% — which
is why the residual is quoted as a range and not a number; resolving it to
an integer is worth one experiment on its own. One wall, one camera, one
page, one value of `+0x40`. The count is decisive for a stride of two but
bounds other strides only loosely: a step applied *twice* per column would
leave no zeros either, and would show up in the ratio rather than in the
count. ~~The missing factor is a term, not a shift.~~ §8by found it: the
factor of two is real, but it is not a stride — the loop paints **two
columns per iteration**, so the step is per halfword, not per column.

## 8by. Reading the loop: two pixels a write, and the chain closes

Every measurement since §8bv had a factor of about two in it that no forced
sweep could see, because it never varied. §8bx ruled out a shift and left one
candidate: the pair of indices the span setup builds half a step apart. This
section reads the routine that consumes them, and the pair turns out to be
the whole answer — for a reason that belongs to the GBA and not to the
format.

### What `0x0814DB24` actually is

This project has been calling it "the texel loop". It is the **column
drawer**, and its index is the *vertical* one:

```
0814db24  push {r4, r5, r6, r7, r8, lr}
0814db38  ldr  r8, [r0, #0x2c]        the vertical mask
0814db3c  ldr  r7, [r0, #0x18]        the vertical step
0814db40  ldr  r6, [r0, #0x10]        the NEAR column's line
0814db44  mov  r4, r2                 the starting vertical coordinate
0814db48  ldr  r0, [r0, #0x14]        the FAR column's line
0814db4c  subs ip, r3, #0             the count: the column's height
0814db5c  and  r3, r8, r4, lsr #15    index = (coord >> 15) & mask
0814db60  ldrb r2, [r0, r3]           the far line's texel
0814db64  ldrb r3, [r6, r3]           the near line's texel
0814db68  orrs r3, r3, r2, lsl #8
0814db6c  strhne r3, [r1]             ONE HALFWORD = TWO 8bpp PIXELS
0814db70  add  r1, r1, lr             on to the next screen row
0814db74  add  r4, r4, r7             coord += the vertical step
0814db78  subs ip, ip, #1
0814db7c  bne  0x814db5c
```

**One call paints two adjacent screen columns**, the near one in the low
byte and the far one in the high byte of a single `strh`. That is the
standard GBA 8-bit-per-pixel idiom — VRAM will not take a byte write — and
it is why the emitter advances its screen cursor by two at `0x08149588`.

### Where the pair goes

The call site fills the context at `sp+0x5C`, so `[sp+0x6C]` is its `+0x10`
and `[sp+0x70]` its `+0x14`:

```
081494e4  ldr  r3, [sp, #0x78]       the NEAR horizontal index
081494f0  ldr  r1, [sp, #0x7c]       the FAR one, half a step on
081494f4  and  r3, r3, lr            masked
081494f8  ldrb r2, [r0, r3]          table[index] -- the line number
08149504  add  r2, r3, r2, lsl lr    pixels + (line << +0x1F)
08149508  str  r2, [sp, #0x6c]       -> the context's +0x10
08149510  and  r1, r1, r0
08149518  ldrb r3, [r2, r1]
0814951c  add  r3, r0, r3, lsl lr
08149520  str  r3, [sp, #0x70]       -> the context's +0x14
08149540  bl   0x0814db24
```

So `[sp+0x78]` and `[sp+0x7C]` are the horizontal indices **of the two
columns painted together**. They are half a step apart because the step
advances the coordinate once per halfword — once per *two* columns — which
is exactly the factor §8bx could not place.

### The chain closes

Composing §8bx's per-column step with the halving the loop demands:

| run | composed `r8`=24 | composed `r8`=25 | measured | ratio |
| --- | --- | --- | --- | --- |
| depth 428 | 5.908 | 5.680 | 6.381 | 0.926 / 0.890 |
| depth 856 | 2.957 | 2.844 | 3.190 | 0.927 / 0.891 |
| depth 1712 | 1.480 | 1.423 | 1.571 | 0.942 / 0.906 |
| scalar 16384, depth 856 | 1.719 | 1.653 | 1.810 | 0.950 / 0.913 |

**0.936 ± 0.012 with `r8` = 24, 0.900 ± 0.012 with `r8` = 25.** §8bv's 143
and §8bx's 1.86 are gone: what is left is 6% to 10%, and it is **no longer a
factor** — it is the width of the `r8` bracket plus the quantisation of a
step of one or two positions read over 21 gaps. The horizontal chain is
closed to within the terms' own precision.

### Three laws that were measured are now read

The call site and the loop between them put §8bb's formulas into
instructions, where they had rested on screen measurements alone:

- **The two-level lookup.** `add r2, r3, r2, lsl lr` at `0x08149504` is
  literally `pixels + (table[index] << +0x1F)`.
- **The vertical index.** `and r3, r8, r4, lsr #15` at `0x0814DB5C` is
  `(coord >> 15) & ((1 << +0x1F) - 1)`, the mask built at `0x081490F4`.
- **The horizontal is masked, not clamped.** `0x0814910C` builds
  `(1 << +0x1E) - 1` into `[sp+0x14]`, and `0x081494F4` applies it before
  the table lookup. **That is why §8bu's and §8bw's wildly out-of-range
  forced values produced *clean* frames** instead of garbage: the index
  wraps inside the line table. §8bw inferred the wrap from the frames; here
  it is the instruction.

Both shifts come from one structure, `[lr+0x24]` and `[lr+0x26]` as
halfwords — the positions shift and the line-bytes shift, 9 and 8 for page
150 — so the same two numbers the directory record holds at `+0x1E` and
`+0x1F` as bytes.

### Limits

`r8` is still 24 or 25 and that bracket is now most of the remaining 6–10%,
~~so resolving it is what would turn "closed to within precision" into a
number.~~ §8bz resolved it, and the answer was that the question was wrong:
`r8 + 1` is **25.51 ± 0.04**, not an integer, so the bracket was never the
explanation and the remaining gap is 8.3% with nothing to hide behind. The
0.936 is one wall, one camera, one page, one `+0x40`. That the
two columns are near-low and far-high is read from the register assignments,
not confirmed on screen by painting them differently. And nothing here
re-examines the *vertical* chain, whose own constant §8bg split but never
composed end to end.

## 8bz. Resolving r8: the question was ill-posed, and the excuse is gone

§8by closed the horizontal chain to 0.936 or 0.900 and blamed the difference
on an unresolved span length: 24 or 25. Resolving it took one sweep, and
neither answer is right.

### The discriminating values

`span(N) * (N + 1)` is constant (§8bv), so with the control's span of 284 the
two candidates predict different spans at the same forced divisor. The best
resolution is the largest span that still fits:

| forced `N` | predicted, `r8` = 24 | predicted, `r8` = 25 | apart |
| --- | --- | --- | --- |
| 14 | 473.3 | 492.3 | **18.9** |
| 29 | 236.7 | 246.1 | 9.5 |
| 49 | 142.0 | 147.7 | 5.7 |

A reading exact to ±1 separates them several times over.

### One wrap, recovered

`N` = 14 first read **−29**, with a last interior step of −483. That is a
single wrap: the ramp starts at an offset — the control's starts at position
19 — so a span approaching 492 crosses 512, and §8by established that the
index is **masked, not clamped**, so it wraps cleanly inside the line table
rather than reading past it. Adding 512 back to the one negative step gives
**483**. The probe now does this itself, and refuses to do it when more than
one interior step is negative, since that would be a real discontinuity
rather than a wrap.

### Five determinations, and both integers refuted

| forced `N` | span | implied `r8 + 1` |
| --- | --- | --- |
| 14 | 483 | 25.511 |
| 29 | 242 | 25.563 |
| 49 | 145 | 25.528 |
| 74 | 97 | 25.616 |
| 99 | 72 | 25.352 |

Mean **25.514**, standard deviation 0.099, standard error **0.044** over a
sevenfold range of `N`. So `r8 + 1 = 25` lies **11.6 standard errors** away
and `r8 + 1 = 26` lies 11.0 away. **Both are refuted, and "is it 24 or 25"
was the wrong question.**

The emitter explains it: `r8` is recomputed twice more, at `0x081492F0`
(`rsb r8, r3, r0`) and `0x08149334` (`rsb r8, r1, r3`), each followed by its
own `cmp r8, #1`. A face is drawn as **more than one span**, each with its
own length, so what a forced divisor is compared against is an *effective*
length — a non-integer by construction, exactly as `e`, `L` and `d` are
effective values in §8bu, §8bv and §8bw.

### What that does to the closure

| `r8 + 1` | composed / measured |
| --- | --- |
| 25 (§8by's optimistic bracket) | 0.936 |
| 26 (§8by's pessimistic bracket) | 0.900 |
| **25.51, measured** | **0.917** |

The gap is **8.3%**, and it is no longer bracketed by anything. §8by could
say "what remains is the `r8` bracket plus quantisation"; that is no longer
available. The quantisation of a one-or-two-position step over 21 gaps is
about 1.3%, so **7% is unexplained**.

Resolving an uncertainty made the result worse, and that is the point of
resolving it.

### Limits

The five points share one control, so a systematic error in the control's
284 moves all five together — it would not change the refutation of the
integers, which depends on the *ratios*, but it would move 25.514 bodily.
The inference that the effective length reflects multiple spans is read from
two recomputation sites, not measured: nothing here counts the spans. The
next experiment does, by forcing the scalar, the depth **and** the divisor
together, which makes every span's step identical by construction so that
`span / step` counts the columns the accumulation covers — a count that
depends on no length at all. §8ca did it, and the count is 21: the chain
closes to 0.3%, and this section's 7% was the effective divisor itself.

## 8ca. Forcing everything: the count is 21, and the chain closes

§8bz left the horizontal closed to 0.917 with about 7% unexplained and
nothing to attribute it to, every bracket having been resolved away. This
section removes the last *effective* value instead of the last bracket, and
the discrepancy goes with it.

### Nothing effective left

Forcing the scalar, the divisor **and** the depth together makes every term
of the per-column step an integer the probe chose:

| forced | sites | register |
| --- | --- | --- |
| the two ends' scalar | `rom:0x1491A4`, `rom:0x1491B4` | `r1` |
| the span-length divisor | `rom:0x1491C4` | `r1` |
| the two ends' depth index | `rom:0x1493F8`, `rom:0x14940C` | `r0`, `ip` |

```
difference = (delta * table[scalar]) >> 8            0x0814DAFC
step       = (difference * table[divisor]) >> 24     0x0814DA80
per column = step / (8 * (depth + 1)) / 2            0x08149420, halved
                                                     because the drawer
                                                     paints two columns a
                                                     write (§8by)
```

with `delta = +0x40 << (+0x1E - 1) = 576 << 8`. Every span then carries the
same step whatever the face's real subdivision, so `span / per_column` counts
the columns the accumulation covers — a count that depends on no length.

### The measurement

Scalar 16384, depth 856, page 150 on edge 707 of scene 2:

| forced divisor | composed per column | measured span | composed / measured | count |
| --- | --- | --- | --- | --- |
| 7 | 5.3716 | 113 | 0.998 | 21.04 |
| 14 | 2.8649 | 60 | 1.003 | 20.94 |
| 29 | 1.4324 | 30 | 1.003 | 20.94 |

**Closure 1.001 ± 0.003, and the count is 20.97 ± 0.05 against 21 interior
gaps.** Every run keeps the wall's 24 columns and rows where the control has
them, and each run's steps sit on a single plateau — 5 or 6, then 2 or 3,
then 1 or 2 — so the forced divisor governs the whole face and the
subdivision is invisible, as it had to be.

### What §8bz's 7% was

The effective divisor itself. §8bz measured `r8 + 1 = 25.514` and
substituted it into `table[r8]`, but the ROM evaluates that table **per span
with an integer index**, and 25.514 is not an index. Reproducing a
multi-span total from one non-integer lookup is wrong by a few percent, and
that is the whole of the 7%.

So the arc ends where it started, as an identity:

| section | the gap |
| --- | --- |
| §8bv, with the depth assumed | 142.9 |
| §8bw, the depth measured | 2.13 |
| §8bx, restated on the step | 1.86 |
| §8by, the drawer's two pixels a write | 0.917 |
| §8bz, the divisor measured as effective | 0.917 |
| **§8ca, the divisor forced** | **1.001** |

**The wall's horizontal is composed end to end from the instructions and
confirmed against the screen to 0.3%.** Nothing in it is unaccounted for.

### Limits

Three divisors, one scalar, one depth, one wall, one camera, one page, one
`+0x40`. The closure is for the *forced* configuration; a composition of the
**unpatched** wall still needs effective values for the scalar, the depth and
the divisor, and will still be out by a few percent — but that is now known
to be the price of those substitutions and not a missing term, which is what
§8bv through §8bz could not tell apart. The number of spans a face is drawn
in is **still not counted**: this section shows only that it does not matter
once the divisor is known. ~~And the *vertical* chain has never been composed
end to end, though §8by now supplies its index and mask.~~ §8cb composed it,
and it closes exactly.

## 8cb. The vertical, composed end to end — and 128 is the format's

§8bg split the vertical's constant into the window clip's share and left
`WALL_V_PER_TEXEL = 128` against a measured 212, but the chain had never
been composed from the instructions against a frame. §8by supplied the last
piece. This section applies §8ca's lesson **from the start** — force every
term at once, not one at a time — and the vertical closes on the first
attempt.

### The composition

```
08149484  ldr  r3, [r6, #0x18]   E5963018  the start coordinate's field
08149488  mov  r1, r4            E1A01004  <- the DIVISOR, the height
0814948c  ldr  r0, [r6, #0x1c]   E596001C  <- V, the coordinate span
08149490  lsl  r5, r3, #8                  the start coordinate
08149494  bl   0x0814dad4                  (V * table[r1]) >> 16
```

`0x0814DAD4` is `lsr r2, r3, #0x10` then `orr r0, r2, r4, lsl #16`, so the
step is `V * 2^24/(h+1) >> 16 = V * 256/(h+1)`, and §8by's index is
`(coord >> 15) & ((1 << +0x1F) - 1)`. Therefore

> **texels per screen row = `V / (128 * (h + 1))`**

and the 128 is not fitted to anything. It is `2^(15 + 16 - 24) = 2^7` — the
index's shift, the helper's shift and the table's scale, and nothing else.
**So `WALL_V_PER_TEXEL = 128` is a constant of the format**, ~~where §8bt
showed the horizontal's `WALL_U_SHIFT = 5` is a constant of the camera.~~
**Batch 702:** the horizontal has its own, 256 to one pass of the page (§8bt).
The
212 of §8bg is the camera's, being 128 times the clip's share; the 128
underneath it is the renderer's arithmetic, now derived rather than split by
measurement.

### The instrument

Every line of the page is rewritten as the same bit plane of its own index.
A pattern of period `2^(bit+1)` repeats identically in each 256-byte line,
so whichever line a column samples it reads the same ramp and **the
horizontal drops out of the measurement entirely** — which is what made this
a one-turn result rather than another arc. Eight planes cover a line's 256
texels, so the texel index comes out absolute at every pixel.

### The measurement

Two legs, each holding one term fixed, page 150 on edge 707 of scene 2:

| `V` forced | divisor forced | composed | measured | columns | worst residual |
| --- | --- | --- | --- | --- | --- |
| 16384 | 31 | 4.0000 | **4.0000** | 24 of 24 | 0.00 |
| 8192 | 31 | 2.0000 | **2.0000** | 24 of 24 | 0.00 |
| 4096 | 31 | 1.0000 | **1.0000** | 24 of 24 | 0.00 |
| 16384 | 63 | 2.0000 | **2.0000** | 24 of 24 | 0.00 |
| 16384 | 127 | 1.0000 | **1.0000** | 24 of 24 | 0.00 |

**Exact in every column of every configuration, with a worst least-squares
residual of 0.00 texels** — which also proves the ramp is *exactly* affine,
confirming from the frame what §8bq had claimed from the instruction form.
The step is linear in `V` and inversely linear in the divisor, each
confirmed over a fourfold range, and the two legs cross: `V` = 8192 with
divisor 31 and `V` = 16384 with divisor 63 are the same step and read the
same.

### The 4.7% that was mine

The first reading of the three smaller steps came out 4.7% low —
1.9096 against 2.0000, 0.9548 against 1.0000 — and that crossing is what
exposed it. The same step reached two different ways gave the *same* wrong
answer, so the error could not be in either term; it had to be in the
reading.

It was. The step was taken as `(last - first) / (rows - 1)`, and the rows
come from the **flat reference frame**, not from the patched one: 32 masked
pixels are not drawn as wall in these runs, and reading their off-palette
colour as bit 0 corrupted their index. An endpoint difference is hostage to
its two endpoints. Discarding the pixels the frame did not draw and fitting
a line over the remaining thirty rows per column gives the exact value and a
zero residual.

**An endpoint difference and a fit disagree only when something is wrong, so
use the fit and read its residual.** §8bm through §8ca all measured spans by
differencing endpoints; the residual is what would have caught this years of
sections earlier.

### Limits

One wall, one camera, one page, one edge. The closure is for the **forced**
configuration: the real renderer passes the *clipped* height as the loop
count while the step divides by the *unclipped* one, which is §8bg's split,
and forcing the divisor sidesteps it — so composing the unpatched vertical
still needs the clip's share, and the 212 per field unit remains this
camera's figure. `V` itself is `[r6+0x1C]`, which §8aq traced to the edge
setup's `0x0814A424`, but its relation to the edge record's `+0x18` is not
re-derived here. ~~And the ceiling and floor emitters are untouched: the
column drawer is shared, but whether their callers compute the step the same
way is untested.~~ §8cc counted the callers: **there are no ceiling and
floor emitters.** The drawer has exactly one caller and the renderer one
texel loop.

## 8cc. There is no ceiling emitter: one texel loop, reachable only by an edge

The plan for this section was to disassemble the ceiling and floor emitters
and compare their step construction against the wall's, so that the laws of
§8cb and §8ca could carry over. Counting the callers first made the
comparison unnecessary, and refuted the premise.

### One texel loop, one way in

Scanning the whole 8 MiB for ARM `bl`/`blx`, for Thumb `BL` halfword pairs,
and for the address as a 32-bit literal anywhere:

| routine | ARM `bl` | Thumb `BL` | literals |
| --- | --- | --- | --- |
| the column drawer `0x0814DB24` | **1**, from `0x08149540` | 0 | **0** |
| the `>> 16` vertical-step helper `0x0814DAD4` | **1**, from `0x08149494` | 0 | **0** |
| the edge drawer `0x0814AFA8` | 2 | 0 | 0 |
| the wall emitter `0x08149060` | 1, from `0x0814B12C` | 0 | 43 |

~~So **the sector-world renderer contains exactly one texel loop and exactly
one vertical-step computation**, and the only way into either is the wall
emitter. There is no second drawer to compare against.~~ **§8cf refutes
this.** The census is right about `0x0814DB24` and the inference from it is
wrong: a routine can hold a texel loop without calling that one. There is a
second, at `0x0814DDC8`, and it draws the flats.

### And the only way into the emitter is an edge

The emitter's one direct call site sits in a loop whose strides name what it
walks:

```
0814b0c4  ldrh r3, [r6, #0x2c]      the EDGE's page index
0814b0d0  add  r3, r3, r3, lsl #3   x 9
0814b0d4  lsl  r3, r3, #2           x 36 -- the directory record's stride
0814b0dc  add  ip, r2, r3           the directory record
0814b0e0  cmp  r0, #0
0814b0e8  beq  0x0814b130           index 0 -> nothing drawn
...
0814b12c  bl   0x08149060           the emitter
0814b130  add  r6, r6, #0x44        the next EDGE record
0814b134  add  r5, r5, #0x34        the next PROJECTED record
0814b138  subs r7, r7, #1
0814b13c  bne  0x0814b000
```

`0x44` and `0x34` confirm the edge and projected record sizes from the
instructions, and `cmp r0, #0` / `beq` is §8ab's "0 means no wall". **Every
textured pixel this renderer draws is reached by indexing the directory from
an *edge's* `+0x2C`.**

The project located the ceiling page at the **sector** record's `+0x04` and
the floor's at `+0x08`. Neither is an edge field, so ~~**neither can reach the
texturing path as a flat.** Either something turns a sector's ceiling into
an edge beforehand, or this renderer does not draw it at all.~~ — **wrong,
and §8cf shows where they go**: the hub's second pass indexes the *same*
directory with the same stride of 36 and reads the same `+0x1E`, `+0x1F`
and `+0x08` from the record, then hands them to a flat drawer of its own.
They reach the texturing path without being edges, because the texturing
path is not only the wall's.

### §8as's "two emitter calls" was a misreading

Both §8as and the handoff that followed it leaned on "two emitter calls" to
argue that a ceiling is probably drawn. The two `bl` sites, `0x0814B2EC` and
`0x0814B4C0`, are two calls to the **edge drawer** `0x0814AFA8` — not two
emitters — and they pass the same four arguments in the same shape, so they
are two passes over the same kind of data. There is one emitter, called
once. The argument that made a ceiling likely does not exist.

That turns the ceiling from an *unverified assumption* into a **bounded
negative**: within this chain, a flat is never textured. The project's own
note about "an upper wall at a ceiling step" is the hypothesis that now
deserves the next experiment — that this renderer, like a Doom wall pass,
draws only walls, the upper ones included, and leaves sky and ground to the
background layers.

### A confirmation that came free

§8by found two halfword shifts at `[lr+0x24]` and `[lr+0x26]` feeding both
index masks, and inferred they were "the same two numbers the directory
record holds at `+0x1E` and `+0x1F` as bytes". Here is the copy:

```
0814b0f8  ldrb r2, [ip, #0x1e]
0814b100  strh r2, [r8, #0x24]
0814b104  ldrb r1, [ip, #0x1f]
0814b10c  strh r1, [r8, #0x26]
0814b108  ldr  r2, [ip, #8]        the pixels offset
0814b110  add  r3, r3, r2          + the blob base
0814b114  str  r3, [r8, #0x28]
```

So the page-shift arithmetic of §8bt, §8ca and §8cb rests on an instruction
and not on an inference, and `+0x08` plus the scene's declared base (§8bo)
is likewise read here rather than deduced.

### Limits

The emitter's address appears in **43 Thumb literal pools** whose
neighbouring words are genuine ARM function starts — `0x0814D578` and
`0x0814D034` both begin with a `push` — so those pools are real pointer
tables and an *indirect* call to the emitter cannot be excluded. It does not
touch the conclusion: whatever calls the emitter, the emitter draws from an
edge record and a directory record, and the drawer it calls appears in no
pool at all. The claim is scoped to this renderer: sprites, the HUD and the
car atlases are drawn elsewhere and are not counted here. ~~And nothing in
this section shows what *does* fill the screen above and below the walls —
only that this chain does not texture it.~~ §8cd blanked every edge and
looked: a per-scanline sky gradient above, a flat-shaded ground below.

## 8cd. Blanking every edge: a sky of one colour a scanline, and a flat ground

§8cc left the obvious question open. The answer took one capture, because
§8cc had already established that **every textured pixel is reached through
an edge's `+0x2C`** — so blanking every one of them stops the texel loop
entirely, and whatever remains was put on the screen by something else.

### The background-layer hypothesis is refuted by the display mode

The handoff proposed that the sky and ground might be GBA background layers.
They cannot be. §8by's drawer writes one halfword as **two 8-bit pixels**,
which is 8bpp and therefore **mode 4** — and in modes 3, 4 and 5 the GBA
offers **only BG2**, the bitmap itself. There is no spare layer. Everything
on screen was written into the framebuffer. The renderer's own instructions
settle a hardware question without a capture.

### The edge array's true extent

Blanking "every edge" needs the array's end, and the data gives it: `+0x2C`
indexes a directory of 194 records, and every record's `+0x2C` is at most
194 up to index **1518**, while index 1519 holds 21952. So the array is
**1519 records at `rom:0x6B2310`, stride `0x44`, ending `rom:0x6CB68C`** —
**654** of them portals with no page and **865** naming one. Blanking 1440
and blanking all 1519 give byte-identical frames, which confirms the tail
carries nothing.

### What goes, and what stays

| rows | pixels changed by blanking every edge |
| --- | --- |
| 0–19 | **0** of 4800 |
| 20–39 | 3522 |
| 40–59 | 4758 |
| 60–79 | 4037 |
| 80–99 | 3204 |
| 100–119 | 2684 |
| 120–139 | 2516 |
| 140–159 | **0** of 4800 |

54% of the frame changes. The buildings, the rock face, the street
furniture, the road surface and its kerbs all go — the control is a real
race scene and the blanked frame keeps only a sky, a ground and the car.
**So the edges draw the whole world, the road included**, and the "floor"
the project had been looking for is not among them.

### The sky is one flat colour per scanline

Measured away from the car, at `x` 0–39 and 205–239:

- **Rows 0–59 are a single colour each**, and the sequence is **monotone in
  brightness**, from `(0, 0, 0)` through `(49, 56, 115)`, `(74, 80, 148)`,
  `(115, 113, 180)`, `(139, 129, 205)`, `(164, 153, 222)` to
  `(197, 178, 230)` — **17 distinct colours over 56 rows**.
- **Rows 138–159 are a single colour each**, black.

A gradient painted a scanline at a time, with a black band below. Not a
texture, not a layer: a fill.

### The ground is flat-shaded, not textured

Between them, rows ~60–137 keep 4 to 13 colours a row away from the car —
two large regions, a cream `(255, 234, 197)` and a dark `(0, 16, 16)`, with
dithering at their boundary. So a ground *is* drawn, full width, by
something that is not the texel loop.

~~Put beside §8cc, that settles its nature: **there is exactly one texel loop,
and this ground does not go through it, so the ground is not textured.** It
is flat-shaded regions.~~ **§8cf refutes this too**, and the measurement above
is what it should have suggested: the ground survived because it is drawn
from the *sector's* `+0x08`, which blanking *edges* never touched. It is
textured, by `0x0814DDC8`, at half horizontal resolution. The sector's `+0x04` and `+0x08` page fields are
therefore not consumed as flats anywhere in this renderer — the question
§8cc left as "either something turns them into edges, or they are not drawn"
resolves to the second for the floor, since the floor that *is* drawn
carries no texture at all.

### Limits

One camera, one frame, one scene. "The ground is flat-shaded" is inferred
from §8cc's single texel loop plus the ground's survival, not from reading
the routine that draws it — **that routine is still unidentified**, and
~~finding it is the next step: a loop in the renderer that writes the
framebuffer without a texture read.~~ ~~§8ce looked, and there is no such
loop: the renderer paints wall columns and nothing else.~~ §8cf found the
routine: `0x0814DDC8`, reached from the hub's gated second pass. The ground
is textured after all; only the sky is still unaccounted for. The two uniform
bands are measured away
from the car only, so the car's own columns are not included in the claim.
And the harness's frame is a single instant of one race; a tunnel or an
underpass could be lit differently without contradicting any of this.

## 8ce. The renderer paints nothing else — and the hub does read `+0x04`

§8cd asked which routine paints the sky and the ground. The search found no
such routine *in the renderer*, which is itself the answer to a larger
question, and found on the way that the sector fields §8cc had written off
are read after all.

### The runtime's fill is not the painter

Two genuine store-multiples to `r0` sit just before the wall emitter, and
they are a block copy and a block fill:

```
08148ff4  push {r4-r10}            the block COPY: r0 dst, r1 src, r2 bytes
08148ff8  lsr  r2, r2, #5
08149004  ldm  r1!, {r3-r10}
08149008  stm  r0!, {r3-r10}
...
0814901c  push {r4-r10}            the block FILL: r0 dst, r1 pattern, r2 bytes
08149020  lsr  r2, r2, #5
0814902c  mov  r3, r1              ... splat r1 into eight registers
0814904c  stm  r0!, {r3-r10}       32 bytes -- 32 pixels in mode 4 -- a store
```

Thirty-two bytes a store is exactly how one would clear a mode-4
framebuffer. But a census of both gives **no `bl` at all, in ARM or Thumb,
and one literal each** — at `rom:0x142AF8` and `rom:0x142B00`, inside a
*Thumb literal pool* whose other entries are IWRAM variables. They belong to
a small runtime library sitting beside a signed divide at `0x08148F7C`, and
**the renderer never calls either of them.**

### And the renderer's only framebuffer store is the drawer's

Scanning its ARM region for stores that address memory the way a
framebuffer writer must — a register offset or a written-back base, not a
constant structure field — leaves four, and none paints:

| site | what it writes |
| --- | --- |
| `0x0814A8DC` | `orr r3, ip, r3, lsl r0` then `strb` — a **bit in a bitset** |
| `0x0814B898` | a per-bucket **counter**, capped at 7 |
| `0x0814B8BC` | that bucket's entry, an index `(sl - base) >> 4` |
| `0x0814D330` | `str r4, [sl, r6, lsl #2]` stepping back by 3 — a **transform buffer** |

~~So the only store that reaches the screen is the column drawer's
`strhne r3, [r1]` at `0x0814DB6C`. **The sector renderer paints wall columns
and nothing else**, which closes §8cd's question from the other side: the
sky gradient and the flat ground are written by code *outside* this
renderer.~~ **Wrong, and §8cf names the cause**: this scan treated writeback
as bit 21 alone, so it missed every **post-indexed** store, where P is 0 and
writeback is implicit — and it excluded `[rN, #imm]` without writeback, which
is the form of both texel loops' writes. The flat drawer's `strb r6, [fp]`
was invisible to it twice over. The place to look for the **sky** is still
the Thumb pool at `rom:0x0FC1CC` that holds the only occurrence of
`0x0600A000`, the mode-4 second page.

### The hub does read the ceiling and floor fields

§8cc said a sector's `+0x04` could not reach the texturing path, and left
open whether anything read it at all. The hub's first twenty instructions
read **both**:

```
0814b164  ldr  ip, [r6, #0x14]       the SECTOR array
0814b168  add  r3, r3, r3, lsl #1    x 3
0814b16c  lsl  r3, r3, #4            x 16, so the sector stride is 0x30
0814b170  add  r5, ip, r3            the sector record
0814b174  ldrh r0, [r5, #8]          the FLOOR page field
0814b178  mov  sb, #0
0814b188  cmp  r0, sb
0814b198  bne  0x0814b1a8            non-zero -> the flag
0814b19c  ldrh r3, [r5, #4]          the CEILING page field
0814b1a0  cmp  r3, sb
0814b1a4  beq  0x0814b1ac
0814b1a8  mov  sb, #1
```

`sb` is 1 when **either** field is non-zero. It is then tested after the
first edge pass, and when it is clear a whole section of the hub is skipped:

```
0814b2ec  bl   0x0814afa8            the first edge pass
0814b2f0  cmp  sb, #0                the sector flag
0814b2f4  and  sb, r0, #0xff         (reused for the pass's result)
0814b2fc  beq  0x0814b438            neither page set -> skip ahead
```

**So the ceiling and floor page fields are read, and they gate a second pass
over the sectors.** They are not decoded-but-unused. §8cc's negative stands
exactly as stated — they never reach the texel loop, so nothing textures a
flat — but the fields earn their place as a **flag**, and the branch they
guard is where "something turns a sector's ceiling into an edge" would have
to live.

### A correction to §8cc

§8cc said the two calls to the edge drawer "pass the same four arguments in
the same shape, so they are two passes over the same kind of data". The
shape is the same and the first two arguments are, but the **third and
fourth differ**: the first call passes a stack buffer and `r8`, the second
passes `sl` and `sb`. The conclusion §8cc drew from them — that there is one
emitter, not two — is untouched, since it rests on the caller census and not
on the arguments.

### Limits

The painter is still not identified; this section bounds where it is **not**.
The four stores above are the ARM region's only candidates by that filter,
and the region below `0x08148F7C` is Thumb, which this scan reads as ARM and
so cannot speak for — the renderer proper begins at the divide. What the
gated second pass actually does is unread: that it is reached only when a
floor or ceiling page is named is the whole of the claim. ~~Unread~~ — §8cf
read it, and it draws textured flats, which refutes three of this section's
and its predecessors' conclusions.

## 8cf. The second pass draws textured flats, and three sections were wrong

Reading the stretch §8ce left unread refutes §8cc's central claim, §8cd's
conclusion and §8ce's own. The measurements in all three stand; the
inferences drawn from them do not.

### What the gated pass does

```
0814b300  mov  r0, r6 / mov r1, r5 / bl 0x081498f4
0814b30c  ldrh r3, [r5, #8]         the sector's FLOOR page
0814b314  beq  0x0814b388           none -> try the ceiling
0814b31c  ldr  r0, [r6, #0x20]      the texture DIRECTORY
0814b320  add  r1, r1, r1, lsl #3   x 9
0814b328  lsl  r1, r1, #2           x 36 -- the directory record's stride
0814b33c  add  r3, r3, r3, lsl #3   the second level, x 9 then
0814b340  add  r0, r0, r3, lsl #2   x 36 -- exactly the wall path's
0814b344  ldrb r1, [r0, #0x1e]      the POSITIONS shift
0814b34c  ldrb ip, [r0, #0x1f]      the LINE-BYTES shift
0814b354  ldr  r1, [r0, #8]         the pixels offset
0814b35c  add  r3, r3, r1           + the blob base
0814b384  bl   0x0814bc60           THE FLAT DRAWER
0814b388  ldrh r3, [r5, #4]         the sector's CEILING page
0814b390  beq  0x0814b438           none -> done
0814b434  bl   0x0814bc60           the same drawer, for the ceiling
```

**The floor and ceiling pages index the same directory, by the same stride
of 36, and yield the same `+0x1E`, `+0x1F` and `+0x08` the wall path reads
at `0x0814B0F8`.** One routine, `0x0814BC60`, is called twice — once per
surface — and it calls `0x0814DDC8`, which is a **second texel loop**:

```
0814ddf8  and  r0, r1, r7            u & mask
0814ddfc  add  r1, r1, r3            u += du
0814de00  and  lr, r8, r2, asr r5    (v >> (15 - s)) & mask
0814de04  add  lr, lr, r0, lsr #15   + the column
0814de08  ldrb r6, [sb, lr]          the TEXEL
0814de0c  add  r2, r2, r4            v += dv
0814de10  strb r6, [fp]              one pixel
0814de18  add  fp, fp, #2            but TWO bytes on
```

Three things follow, and each is a format finding:

- **A flat's page is a plain two-dimensional array**, `(row << +0x1F) +
  column`, with no line table. The wall's `pixels + (table[position] <<
  +0x1F) + texel` indirection (§8bb) is the *wall's*, not the format's.
- **A flat is affine in both axes** — `u += du`, `v += dv` per pixel — where
  a wall is perspective-correct across (§8bq). That is what a floor span is
  after a per-scanline divide.
- **A flat is painted at half horizontal resolution.** `strb` then `fp += 2`
  writes one byte and skips one, and a byte write to GBA VRAM is duplicated
  across the halfword, so each texel covers two screen pixels. It is the
  counterpart of §8by's two-pixels-per-halfword on the wall side, reached
  the other way round.

### What was wrong, and why

| section | the claim | why it failed |
| --- | --- | --- |
| §8cc | "exactly one texel loop" | The caller census of `0x0814DB24` was correct. The **inference** was not: a routine can hold a texel loop without calling that one, and `0x0814DDC8` does. |
| §8cc | the sector's `+0x04` "cannot reach the texturing path" | It reaches it without being an edge, because the texturing path is not only the wall's. |
| §8cd | "the ground is not textured" | Rested entirely on §8cc's one-loop claim. The **ablation** was sound and its result was the clue: the ground survived because it is drawn from the *sector's* `+0x08`, and only *edges* were blanked. |
| §8ce | "the renderer paints wall columns and nothing else" | The store scan treated writeback as bit 21 alone, so it missed every **post-indexed** store, where P is 0 and writeback is implicit; and it excluded `[rN, #imm]` without writeback, which is the form of *both* texel loops' writes. `strb r6, [fp]` was invisible to it twice over. |

The common thread is that each section generalised a *sound* local result —
a census, an ablation, a scan — into a claim about everything, and the scan
that should have caught it had a filter with a hole in it. §8ce even wrote
"bound where a routine is **not**"; the bound was real for the stores it
could see, and silent about the ones it could not.

### What still stands

§8cd's measurements are untouched and now read correctly: blanking every
edge changes 54% of the frame, removes the buildings, the rock face, the
street furniture and the road surface, and leaves rows 0–19 and 140–159
*exactly* unchanged. The sky is still one flat colour per scanline over 60
rows. The wall's own laws, §8bt through §8cb, never depended on any of the
refuted claims. And §8cc's caller census is still correct as a statement
about `0x0814DB24`.

### Limits

~~`0x0814BC60` itself is read only at its calls and its stores; what it
computes between them — the per-scanline `du`/`dv` and the clipping — is
unread, so the flats have no measured law yet, only a decoded loop.~~
**Batch 702:** it is `Render_DrawFlat`, read whole in `src/game/render_floor.c`: 16,384 units to a
pass, perspective every 16 texels of a row. 9,249 floors and 1,202 ceilings were compared, no byte
apart.
That the
byte write is duplicated across the halfword is the documented GBA VRAM
behaviour, not something measured here. **And the sky is still unexplained:
~~it may well be the *ceiling*, drawn by this very path from the sector's
`+0x04` with a page that is a vertical ramp — which is now the obvious
experiment, since forcing that field on the current sector should change
it.~~ §8cg ran it: **the sky is not the ceiling.**

## 8cg. The sky is not the ceiling, and the ground is the floor, textured

Two questions, one capture each, and the surgical one answered both: §8cf's
flat path draws the **ground**, from the sector's `+0x08`, textured — and
the **sky** is none of the three surfaces this renderer draws.

### The sector array, and three counts that check out

Scene 2's sectors are at `rom:0x6AE020`, stride `0x30`, and **exactly 357**
consecutive records have both `+0x04` and `+0x08` at most 194 — the
directory's record count — while the 358th holds 50920. That 357 is the
sector count this project already knew. **31** of them name a ceiling page
and **250** a floor, and 31 is `CEILING_SECTORS` exactly.

Scene 3's sector array begins at `rom:0x6CB68C`, which is precisely where
§8cd computed the edge array to end from the `+0x2C ≤ 194` bound. Two
independent derivations of the same boundary.

### The sky is not the ceiling

Blanking **every** sector's `+0x04` — all 357 — changes **zero pixels**, in
the sky, the ground and the bottom band alike. The ceiling path exists and
draws nothing here: the camera is on an open track, and the 31 roofed
sectors are elsewhere in the city, as §8bb's roofed-track list implies.

### Blanking every floor is not a rendering test

Blanking every `+0x08` changed 70.5% of the frame — and the frame is **a
different scene**: a different car, in a different place. The fields feed
the flag of §8ce, the flag gates a branch, and with 250 floors zeroed the
scripted capture diverged. **The measurement is void**, and the number must
not be read as a rendering difference. The same hazard the project recorded
for three earlier patches: compare the frame, not just the statistic.

### The surgical test: the ground is floor page 10

Filling the **page** instead of blanking the field changes no value the game
branches on. Floor page 10 — named by 126 of the 250 floor sectors, pixels
at `rom:0x39B308` — filled with one colour:

| | |
| --- | --- |
| pixels changed | **15,448** of 38,400 (40.2%) |
| changed **to the marker** | **15,448** — every one |
| rows spanned | **60 … 137** |
| columns spanned | 0 … 239, the full width |
| rows 100–137 | 240 of 240 marked |

Nothing else moved. **The ground is the floor, textured, from the sector's
`+0x08`** — and rows 60–137 are *exactly* the ground band §8cd measured
from the other direction, by blanking edges.

### Half resolution, measured

§8cf inferred from `strb` + `fp += 2` and the GBA's VRAM behaviour that a
flat is painted two screen pixels at a time. On screen, **15,426 of the
15,448 marked pixels have their halfword partner also marked — 100%**. The
inference is now a measurement.

### A flat page's size is the declared pair

Page 10 declares `+0x1E = 7` and `+0x1F = 9`, so `(1 << 7) << 9` = **65,536
bytes**, and the directory's next offset is exactly 65,536 further on. They
agree exactly.

That is worth stating because for a **wall** the declared pair is *wrong* —
§8bb found a wall page's real size to be `(max(table) + 1) << +0x1F`, and
§3f's overlap census failed on 94 of 158 records until it was corrected.
**The same directory describes two kinds of page, and the declared pair is
right for one and wrong for the other**, which is exactly what §8cf's
finding predicts: a flat is a plain two-dimensional array, so its declared
rows and row-bytes *are* its size, while a wall's line table makes its
declared pair an upper bound it never reaches.

### Limits

One camera, one frame, one scene. The ceiling's negative is bounded to
**this** frame: it shows that no ceiling is drawn here, not that the ceiling
path draws nothing anywhere — ~~the 31 roofed sectors remain unobserved, and
the harness still cannot drive to one.~~
**Batch 702:** 1,202 ceilings were since compared on 30 tracks (§8g).
Page 10 is one floor page of the six
in use. ~~And **the sky is still unaccounted for**~~ — §8ch found its colour
source and confirmed it by substitution — now bounded on three
sides: not the walls (§8cd, rows 0–19 unchanged by blanking every edge), not
the ceiling (this section, zero pixels), and not the floor (this section,
the fill reaches only rows 60–137).

## 8ch. The sky is an eighteen-entry gradient at `rom:0x38C150`

Bounded on three sides by §8cd and §8cg, the sky had nowhere left to come
from inside the renderer. Reading its colours and looking them up in the ROM
found the table, and filling that table confirmed it.

### A null instrument, and how it showed itself

The first attempt bit-planed scene 2's palette — the address the scene
record's `+0x00` gives, `rom:0x659B84` — expecting each pixel's colour to
report one bit of its index. The reading came back degenerate: two indices,
0 and 255, and 19,344 off-palette samples of 36,000.

The diagnosis was not in the numbers but in the picture. **The frame was
byte-identical to the control**: the palette patch had changed nothing at
all. So `rom:0x659B84` is not the palette this race draws through — a
bounded negative worth having, since the project's scene table has carried
that field as *the* palette.

**An instrument that reports nonsense should first be checked for having had
no effect**, which one glance settles and no amount of statistics does.

### The sky, read where it is visible

Measured on the all-edges-blanked frame of §8cd — the control's sky is
behind a rock face — at column 2, rows 0 to 59:

- **rows 0–23: black**, one colour;
- **rows 24–59: eighteen distinct colours, each spanning exactly two rows**,
  rising monotonically from `(49, 56, 115)` to `(222, 194, 238)`.

A straight interpolation between the endpoints reproduces only 3 of the 18,
so it is not computed — it is stored.

### The table

Converting each to BGR555 and searching the ROM for the first and last
within sixty-four bytes of each other gives **exactly one pair**:
`rom:0x38C150` and `rom:0x38C172`, thirty-four bytes apart — seventeen
halfwords, so **eighteen entries**. Reading them:

```
rom:0x38C150  38E6 3D07 4528 4949 516B 558C 59CE 5DEF 6210
rom:0x38C162  6611 6A32 6A53 6E74 6E95 72B6 72D8 76F9 771B
```

**Eighteen of eighteen match the screen exactly.**

They are a window on a longer ramp: the strictly monotone run around them is
**29 halfwords, `rom:0x38C140` to `rom:0x38C178`**, climbing from
`(1, 2, 6)` to `(31, 27, 30)` before turning back down, and the sky's
eighteen begin at **entry 8** of it. So the window moves — with the camera's
pitch, on the evidence of where the horizon sits — and the table is longer
than any one frame shows.

### Confirmed by substitution

Filling those eighteen halfwords with one colour, with the edges blanked
exactly as in §8cd's frame so that only the table differs:

| | |
| --- | --- |
| pixels changed | **8,329** |
| changed **to the marker** | **8,329** — every one |
| rows | **24 … 59**, the sky band exactly |
| rows changed in all 240 columns | 24 … 52 |
| rows 53–59 | partial — the car stands in them |
| rows 0–23 | **unchanged** |

So the sky's colours are that table, read **one entry per two screen rows**,
and the black above row 24 is not from it.

### Limits

The **routine** that paints it is still unidentified; this section pins the
data, not the code. The window's position — entry 8 of 29 — is one camera's,
and nothing here measures what moves it. The black band above the gradient
is unexplained, as is the bottom band of §8cd. ~~And whether this table is a
region of some palette or a dedicated ramp is not settled~~ — §8ci settles
it: a palette region, shared with the ground. It sits 840 bytes
past the one texture base of §8bo, which is not a palette offset any
structure in this project names.

## 8ci. The window does not move, and the ramp is a palette the ground shares

§8ch left two questions: what selects the sky's eighteen-entry window on a
twenty-nine-entry ramp, and whether that ramp is a palette. The first
answer is that nothing selects it — the window does not move — and the
second is yes.

### The window is fixed, and §8ch's guess was wrong

Five moments of the scripted walk, each with every edge blanked so the sky
is not behind a building:

| `--at` | top row | horizon | rows | first entry | entries |
| --- | --- | --- | --- | --- | --- |
| 0 | 24 | 59 | 36 | **8** | 18 |
| 6 | 24 | 59 | 36 | **8** | 18 |
| 12 | 24 | 58 | 35 | **8** | 18 |
| 18 | 24 | 58 | 35 | **8** | 18 |
| 24 | 24 | 58 | 35 | **8** | 18 |

The top row and the entry never move. Only the horizon slips by one row, and
the band shortens with it. So **the gradient is anchored at row 24 and
clipped at the horizon**, and §8ch's suggestion that the window travels with
the camera's pitch is **not supported** — over twenty-four frames of driving
it does not travel at all.

Nor is it selected by a stored address: `0x0838C150`, `0x0838C140`,
`0x0838C138` and `0x0838C172` occur **zero** times as word-aligned literals
anywhere in the cartridge.

### It is a palette, and the ground draws through it

The table sits at blob offset `0x358`, which falls inside the span of
**directory record 4**, whose offset is `0x310`, 0x48 bytes in. Records 2 to
5 are a family — every one declares `+0x1E = 0` and `+0x1F = 7`, a single
row of 128 bytes, at offsets spaced 256 bytes apart:

| record | offset | `+0x1E` | `+0x1F` |
| --- | --- | --- | --- |
| 2 | `0x110` | 0 | 7 |
| 3 | `0x210` | 0 | 7 |
| 4 | `0x310` | 0 | 7 |
| 5 | `0x410` | 0 | 7 |

Filling the whole 256 bytes from `0x310` changes **17,622 pixels over rows
24 … 137** — the sky band *and* the ground — in several colours, where
filling only the sky's 36 bytes changed 8,329 pixels in rows 24–59 and all
of them to one marker. **A region whose neighbourhood repaints the ground is
a palette**, and the sky simply occupies eighteen consecutive entries of it,
beginning at halfword 36.

And filling record 2's span changes **zero pixels**, so that one is not in
use here: the four are a family of palettes of which this race draws through
one.

### Limits

Five moments of one scripted walk, on one track, with little pitch in any of
them — "the window does not move" is bounded to that, and a jump or a slope
could still move it. The palette conclusion rests on the ground changing
when the neighbourhood is filled; nothing here reads the indices the ground
holds, so "shared palette" is inferred from the repaint and not from the
texels. Records 2, 3 and 5 are untested beyond record 2's null. And the
**routine** that paints the sky is still unidentified, as is the black band
above row 24 — §8cj repairs the scan that was meant to find it, and the
painter is still not there.

## 8cj. The store scan repaired: four texel loops, and still no sky painter

§8cf named the hole in §8ce's store scan. This section closes it, and the
repaired scan turns up two more texel loops, a graphics library nobody had
read, and the same negative on a sound footing.

### The filter was the wrong idea, not just the wrong mask

§8ce classified stores by **addressing mode** — register offset, or
writeback as bit 21 — and so missed post-indexed stores and plain
`[rN, #imm]` alike. The repair is not a better mask. The property that
actually distinguishes a painter is that **it walks memory, so its store
sits inside a loop**: for every store whose base is not the stack, look
ahead for a backward branch that jumps to at or above it.

| scan | stores found | painters among them |
| --- | --- | --- |
| §8ce, by addressing mode | 4 | **0** |
| §8cj, by loop membership (ARM) | **59** | both known texel loops, and two more |
| §8cj, Thumb below `0x08148F7C` | **16** | a 2-D graphics library |

Both texel loops already known — `strhne r3, [r1]` at `0x0814DB6C` and
`strb r6, [fp]` at `0x0814DE10` — come back in the ARM list, which is what
says the filter works.

### The Thumb region was never unreadable, only mis-disassembled

§8ce could not speak for `0x08148000`–`0x08148F7C`, and §8cf put that down
to its being Thumb. It is Thumb, but a straight run stops after **256 of
3,964 bytes** at an embedded literal pool. Restarting the disassembler past
each stall covers **100%** of it, and what is there is a **two-dimensional
graphics library**: a Bresenham line drawer at `0x08148E9E` — two mirrored
octant loops, `strb r6, [r4]` a pixel at a time with a stride and an error
term — halfword blit loops, and byte fills. Nothing that paints a sky.

### Two more texel loops

The ARM list holds two that neither §8cc nor §8cf had seen:

```
0814df94  ldrh r3, [r3, r1]          a SIXTEEN-BIT texel
0814df9c  strh r3, [r6], #2
   with asr #9 on two accumulators and add r3, r3, r2, lsl r0 -- affine 2-D

0814e068  ldrb sb, [r0]              two EIGHT-BIT texels, separately
0814e07c  ldrb sl, [r0]              fetched with a fixed-point advance
0814e090  orr  sb, sb, sl, lsl #8
0814e094  strh sb, [r1], #2          packed into one halfword write
```

So the renderer has **at least four** texel loops, where §8cc said one and
§8cf said two. The second of these is the horizontal counterpart of §8by's
drawer: two neighbouring texels combined into a single store, rather than
two line pointers read at one index.

### The word fill does not paint

`0x0814D9F8` is a memset — `asrs r1, r1, #4` then four `str r2, [r0], #4`,
sixteen bytes an iteration — and it has exactly two callers, neither of
which touches the framebuffer:

- `0x0814D3EC` clears **4,800 bytes** at `[r6+0x64]`, then walks up to 20
  records of 16 bytes calling `0x0814B500` and `0x0814DC64`. That is the
  bucket list of §8ce, not a screen.
- `0x0814D4D4` clears 32 bytes of IWRAM at `0x03006B60`.

### So the negative stands, on a sound scan

The sky's painter is **not** in the renderer's ARM region and **not** in the
Thumb library below it. §8ce reached that conclusion with a filter that
could not have found it; this section reaches it with one that finds every
loop store in both regions, 75 of them, and reads the candidates.

### Limits

"Not in these two regions" is the whole claim: the cartridge is 8 MiB and
only `0x08148000`–`0x0814E200` has been swept this way. The loop test needs
the branch within 24 instructions and 0x100 bytes of the store, so a very
long unrolled body would escape it. The two new texel loops are read at
their loops only — what feeds them, and which surface each draws, is
unknown, so the count of four is a floor and not a tally.

## 8ck. The sky's indices are 36 to 53, and the directory declares its kinds

The whole-ROM sweep §8cj called for was not reached, because two cheaper
things came first: a coincidence worth refuting, and an instrument that
could at last be aimed correctly.

### The scene record's `+0x64` is a coincidence

Scene 2's record holds **24** at `+0x64`, and the sky's gradient begins at
row **24**. Forcing that word to 48 and to 12 leaves the band at rows 24–59
both times. Not the sky's top row.

### The sky's palette indices, read rather than inferred

§8ch's palette bit-plane failed because it was aimed at the address the
scene record calls the palette, which §8ch then refuted. §8ci found the
real one — the region at blob offset `0x310`. Aimed there, seven planes
over its 128 entries give the index of every sky row directly:

| rows | index |
| --- | --- |
| 0–23 | **0** |
| 24–25 | 36 |
| 26–27 | 37 |
| … | … |
| 58–59 | **53** |

**Consecutive, 36 through 53, one index per two rows.** Three things follow:

- The painter writes a **run of a constant byte per two rows, incrementing
  the byte** — it does not read the colour table at all, which is only the
  palette those indices land in.
- The black band above row 24 is **index 0**: the cleared framebuffer, not a
  separate fill. §8cd's "a black band" and §8ch's "not from the table" are
  the same fact.
- §8ci concluded "palette" from a repaint and listed *reading the indices*
  among its limits. They are read now, and 36 lands exactly at
  `0x38C108 + 72 = rom:0x38C150`, §8ch's table.

### The directory declares what each record is

Chasing "36 and 18 as adjacent halfwords" led to `rom:0x65AA94`, which is
directory **record 36** at offset 0 — a false lead, and a better find. The
record's `+0x00` is **its own index in the low halfword and a kind in the
high**, the index matching in **194 of 194** records:

| kind | records | what is known of them |
| --- | --- | --- |
| 2 | **153** | the bulk; §8bb counts 159 wall pages in scene 2 |
| 0 | 29 | includes floor page 10 (§8cg) |
| 0x12 | 6 | — |
| **1** | **4** | **records 2, 3, 4, 5** |
| 0x10 | 2 | — |

**Kind 1 holds exactly records 2, 3, 4 and 5 — precisely the palette family
§8ci identified by filling them.** One found by experiment, the other by
reading the table, and they agree exactly. The palettes are self-describing,
and `+0x00` is a field this project had not decoded.

### Limits

"Kind 1 is a palette" rests on its four records being §8ci's four, not on
reading code that switches on the field; kinds 0, 0x10 and 0x12 are not
identified at all, and kind 0 holding a floor page is one record of
twenty-nine. The index-and-kind reading of `+0x00` comes from the data's own
consistency over 194 records, not from an instruction. And the sky's
**painter** is still unfound — this section says exactly what it writes,
which is what a whole-ROM sweep should now look for: a loop storing an
incrementing byte over a 240-wide run.

## 8cl. The sky is a backdrop a ceiling covers, and the renderer is called from Thumb

The painter is still not found, but this section narrows where it can be
from eight megabytes to one region, and settles what the sky is in relation
to the ceiling.

### The indices are generated, not stored

If the sky's eighteen indices were texture bytes, the run 36…53 would be in
the cartridge. It is — **267 times** — and every one is a false hit: each
sits inside a **0…127 identity ramp repeated every 128 bytes**, a test
pattern, not a sky. The doubled form 36, 36, 37, 37 … occurs **zero** times.
So the painter computes the indices.

### A ceiling covers the sky's rows

§8cg blanked every sector's `+0x04` and nothing changed, which left open
whether zero *removes* a ceiling or *selects a default*. Setting all 357 to
a real page answers it:

| every `+0x04` set to | pixels changed | rows |
| --- | --- | --- |
| page 10 (a floor page) | 17,814 | 24 … 137 |
| page 150 (a wall page) | 17,664 | 24 … 137 |

Both change the **sky band**, and the frame is the same moment — same car,
same place — with a textured ceiling where the gradient was.

But the hub *skips* the ceiling branch when `+0x04` is zero
(`0x0814B388`: `ldrh r3, [r5, #4]; cmp r3, #0; beq 0x0814B438`), so the
gradient is **not** what that branch draws. It is a **backdrop**, drawn
before the sectors and painted over by a ceiling when one exists. §8cg's
"the sky is not the ceiling" stands; what was missing is that its null
result could not have distinguished the two readings on its own, and this
is the experiment that does.

### The frame driver, and where the renderer is called from

`0x0814D4D4` walks the visible-sector list **twice**, backwards in 16-byte
entries, calling the hub for each — the first pass skipping entries whose
`+0x0A` has bit 3, the second skipping bits 7 and 3 and passing `r2 = 1`:

```
0814d4ec  ldrh r5, [r6, #0xee]      how many entries
0814d500  sub  r4, r4, #0x10        backwards, 16 bytes each
0814d508  ands r2, r3, #8
0814d518  bl   0x0814b150           pass one
...
0814d540  tst  r3, #0x80
0814d548  tst  r3, #8
0814d558  mov  r2, #1
0814d55c  bl   0x0814b150           pass two
```

No backdrop fill in it. And it has **no ARM caller at all** — only three
literals, at `0x08102300`, `0x08102B50` and `0x08102CC8`, in the same Thumb
pool cluster that holds the wall emitter's 43 (§8cc). **The renderer's
top-level entries are reached from Thumb game code through pointer tables**,
so the backdrop is drawn by that caller, in the Thumb code around
`0x0810xxxx` — not in the 24 KiB §8cj swept.

### Limits

"A ceiling covers the sky's rows" is measured; that the gradient is drawn
*before* the sectors is inferred from the hub skipping the branch, not
observed. The ceiling sweep also changed rows 60–137, which is expected —
setting all 357 ceilings raises §8ce's flag for the 107 sectors that had
neither page, so more floors are drawn too — but it is not separately
verified. And the painter remains unfound after four attempts; what is now
known is what it writes (§8ck) and the region it must be in — §8cm sweeps
that region too, and it is not there either.

## 8cm. The Thumb region sweeps clean, and the predicate cannot find it

§8cl narrowed the backdrop painter to the Thumb code that calls the
renderer. That region is now swept entire, and the painter is not in it —
but the more useful result is why this method could never have found it.

### The sweep

`rom:0x0FE000`–`rom:0x134000`, with §8cj's resuming disassembler:

| | |
| --- | --- |
| instructions | 105,994 |
| bytes covered | **220,610 of 221,184 — 100%** |
| stores inside a loop | **181** |
| of those, in a loop that increments by one | **35** |

Reading the candidates: `0x0812CD32` is a **strcpy** —
`ldrb r0, [r1]; strb r0, [r2]; adds r1, #1; adds r2, #1; cmp r0, #0; bne` —
and `0x0810BF08` is an **RLE blitter**, copying a run of bytes whose length
it has just read. The remainder are of that kind. No backdrop painter.

### Why the predicate was never going to find it

§8ck established that the painter writes **a run of a constant byte per two
rows, incrementing the byte**. The increment is therefore in an **outer**
loop: inside the inner loop the stored *value* never changes, only the
*pointer* does. §8cj's predicate — "a store in a loop" — finds the inner
loop, and the "increments by one" refinement matches the **pointer's**
increment, which every byte-copy in the cartridge also has. The filter
cannot distinguish the painter from a memcpy by construction.

### The constants are not there either

`movs rX, #36` occurs 43 times in the region and `movs rX, #18` 51 times,
and there are exactly **two** sites where both appear within 32 bytes —
`rom:0x124734`/`rom:0x12473E` and `rom:0x1247FC`/`rom:0x124808`. Both are
**menu layout**: `movs r1, #0x97; movs r2, #0xDA` are screen coordinates,
`bl 0x080FE9D8` is a draw call, `movs r6, #0x12; add r8, r6` advances the
cursor by a **line height** of 18, and `cmp r7, #2` closes a loop over three
items. 18 is a line height there and 36 a coordinate.

### Where this leaves it

Four regions have now been swept without finding the painter, two of them
at 100% coverage, and the fifth search — by constants — landed on menus.
The method is exhausted: static scanning cannot separate this routine from
the dozens of byte-copies that share its shape.

What would: **watching the write rather than looking for it.** The probe
already drives an mGBA core, so it can be extended to read memory, and from
there to break on a write into the framebuffer's rows 24–59. That names the
routine in one run and needs no predicate at all.

### Limits

The sweep's coverage is of *bytes decoded*, not of code proven reachable; a
region of data that happens to decode as Thumb contributes false candidates
and a region of code hidden behind an unusual alignment could still be
missed. The 35 incrementing loops were read by their shape, not all
exhaustively traced. And "the constants are not there" is bounded to
immediates in `movs`: a painter loading 36 from a literal pool or computing
it would not appear.

## 8cn. There is no backdrop painter: the band is a flat, and the renderer runs from IWRAM

§8cm's successor instrument was built and run. It answers the question in
one go, and the answer is that the search of §8cj–§8cm was looking for a
routine that **does not exist**: no routine paints the sky band. The band is
drawn by the **flat texel loop of §8cf**, from a texture page, like any
other horizontal surface — and the reason four cartridge sweeps could not
connect it to anything is that the renderer does not execute from the
cartridge at all. It is copied into **IWRAM** and runs there.

### The instrument

A write watchpoint on a pixel, over mGBA's GDB stub, driven from Python
through the remote serial protocol — no `gdb` binary. The libretro core the
other probes drive is mGBA **0.11** and has no debugger, so the Qt frontend
in `tools/mgba/app/mGBA-0.10.5-win64` is used instead, launched with `-g`.
Five properties of that stub each produce *silence* rather than an error,
and all five had to be found by experiment:

- Only the **Qt** frontend's stub binds. `mgba-sdl.exe -g` prints
  `Debugger: Couldn't open socket` on this build and never listens.
- `pauseOnFocusLost` must be off. The stub is serviced from the core
  thread, which the frontend parks when the window goes inactive — and it
  goes inactive the instant a script takes the foreground. This is why the
  first connections answered `?` and then nothing.
- **One client per launch.** After a disconnect the stub accepts a socket
  and never reads it again (it sits in `CLOSE_WAIT`), so every run
  relaunches the emulator.
- Do **not** send `+` acknowledgements. This stub reads a `+` and returns,
  discarding the rest of that receive buffer, so an ack glued to the next
  command swallows the command.
- Interrupting a running machine with `\x03` yields the stop packet and then
  nothing further. Frames are stepped with a throwaway watchpoint instead,
  which leaves the machine halted in a state that still answers.

Two limits of the watchpoints themselves, both measured: `Z2,addr,len` with
`len > 1` is answered `OK` and **ignored** — only the base address trips —
and a write to an **I/O register** never trips one, so the DMA channels
cannot be watched this way.

Reaching the race: the 0.10.5 frontends refuse the 0.11 core's savestates,
so EXP-0002's scripted walk is replayed **in mGBA's own window** once, by
keyboard, ending on Shift+F1; every later run starts from that savestate
with `-t`, which also starts the machine halted.

### The renderer runs from IWRAM

Every stop reported a program counter in **IWRAM**, never in the cartridge:
`0x030002F4`, `0x03003338`, `0x03003418`, `0x03004E14`, `0x030050B8`,
`0x0300533C`. Dumping IWRAM over the stub and searching the cartridge for it
reproduces a mapping this project **already had** — EXP-0001 and EXP-0002
established it on 2026-11-01, in
[the IWRAM code document](../docs/NFSU2_IWRAM_CODE.md):

> **IWRAM `0x03000000` is `rom:0x148D5C`**, byte for byte, the copied text
> being `rom:0x14915C`–`rom:0x14E15C` (20 KiB) at IWRAM `0x03000400`.

It is confirmed here on a new anchor: §8ce's `strhne r3, [r1]` at
`rom:0x14DB6C` lands on IWRAM `0x03004E10`, which is exactly the store whose
next instruction, `0x03004E14`, the watchpoint reports for the wall drawer.

What is new is the consequence, which nothing had joined up: **the renderer
is inside that blob and executes from it**. §8cj swept
`rom:0x148F7C`–`rom:0x14E200` for the painter; that range is the IWRAM
text's own ROM image almost exactly. The sweeps were reading the right
bytes while the machine ran a copy of them somewhere else, and every census
of callers — §8cc's "one ARM caller and no literal", §8cl's frame driver
with **no** ARM caller at all — was counting branches to addresses the
machine never executes.

The cartridge copy is the *image*, not the code that runs. A census over it
answers "what in the ROM names this address", which is a different question
from "what calls this routine" as soon as the routine has been relocated.

### What writes the band, in the frame as it ships

In the unpatched race, every sky-band pixel sampled — row 25 column 5,
row 30 column 0, rows 46, 52 and 57 — is written exactly **twice per
frame**:

| Writer | IWRAM | Cartridge | What it writes |
|---|---|---|---|
| 32-byte block fill | `0x030002F0` | `rom:0x14904C` | zero, `stm r0!, {r3..sl}` |
| 240-wide row copier | `0x03003334`… | `rom:0x14C090`… | a ROM image, zero at these rows |
| wall column drawer | `0x03004E10` | `rom:0x14DB6C` | a wall texel |

and the value left behind is the drawer's. Not one of the sampled pixels
ever received an index in 36…53 from a dedicated routine, in 40 stops. The
band one sees at the top of the shipped frame is **scenery**, drawn by the
wall path over a cleared buffer.

A transfer the CPU never stores would have explained that, so DMA was
checked and **refuted**: six seconds of mGBA at full log level during the
race shows DMA to `0x040000A0` and `0x040000A4` only — the two audio FIFOs.
Nothing is DMA'd into VRAM.

### Blank the edges, and the writer is named

§8cd's control, re-run under the watchpoint: every edge record's `+0x2C`
blanked, so no wall is drawn and the band is bare. Now the band carries sky
indices, and a watchpoint on one of them (row 58, column 116) answers:

```
stop 1 pc=0x030050B8  value now 44   <-- A SKY INDEX
       r6=0000002C  r9=0839B308  fp=060036D4  sp=03007CD4  lr=00007F40
stop 3 pc=0x030050B8  value now 42   <-- A SKY INDEX
       r6=0000002A  r9=0839B308  fp=060036D4  sp=03007CD4  lr=00007840
```

`0x030050B8` is `rom:0x14DE14`, so the store is `rom:0x14DE10` — and that is
inside the routine that begins at `rom:0x14DDC8`: **§8cf's flat texel
loop**, unchanged, down to its `strb r6, [fp]` and `add fp, fp, #2`:

```
rom:0x14DDF8  and   r0, r1, r7            ; u & maskU
rom:0x14DDFC  add   r1, r1, r3            ; u += du
rom:0x14DE00  and   lr, r8, r2, asr r5    ; (v >> s) & maskV
rom:0x14DE04  add   lr, lr, r0, lsr #15   ; the page index
rom:0x14DE08  ldrb  r6, [sb, lr]          ; the texel
rom:0x14DE0C  add   r2, r2, r4            ; v += dv
rom:0x14DE10  strb  r6, [fp]              ; the sky
rom:0x14DE14  subs  ip, ip, #1
rom:0x14DE18  add   fp, fp, #2            ; half horizontal resolution
```

The loop is entered with `push {r4, r5, r6, r7, r8, sb, lr}`, so the
caller's return address is the seventh word on the stack: `[sp+24]` reads
`0x03003244` at every sky stop, which is `rom:0x14BFA0` — so the call itself
is `rom:0x14BF9C`, inside the flat drawer §8cf found the gated pass calling
twice.

### What it reads: the floor's own page

`sb` is the page base the loop indexes, and it reads **`0x0839B308`** at
every sky stop — `rom:0x39B308`, which §8cg identified by substitution as
**floor page 10**, the ground's page. The index the loop computed is in `lr`
at the stop, and the cartridge agrees byte for byte:

| Stop | index `lr` | `rom:0x39B308 + lr` | ROM byte | written |
|---|---|---|---|---|
| 1 | `0x7F40` | `rom:0x3A3248` | 44 | 44 |
| 3 | `0x7840` | `rom:0x3A2B48` | 42 | 42 |

So the band above the horizon and the ground below it are the **same
surface, the same page and the same loop**, sampled at different `v`. That
is why §8ci's palette fill repainted rows 24–137 together — sky *and*
ground — and why §8ch's 18 halfwords at `rom:0x38C150` are a **palette
window**, not a sky table: the indices 36…53 are texels of page 10, and that
window is simply where they land.

### ~~What this corrects~~ — and what §8co corrects in it

**§8co refutes the central claim of this section.** The sky stops read here
were all at **row 58**, the topmost row the flat loop ever draws, where that
loop happens to write page-10 texels whose values fall inside 36…53. Above
row 58 the flat loop does not draw at all, and the band is painted by a
different routine entirely — an image blitter. The *measurements* below
stand: the flat loop does write those pixels at row 58, from page 10, byte
for byte. The generalisation from them to "the band is a flat" does not.
The original wording follows.

### What this corrects

- §8ck's "the painter writes a run of a constant byte per two rows,
  incrementing it" was a description of the **image**, read off the screen,
  and was then treated as the signature of a routine. No such routine
  exists. ~~The painter writes an incrementing constant byte per two
  rows.~~ — the band is textured, and its row-wise look is what an affine
  `v` step produces on that page.
- §8cj–§8cm's bounded negatives stand as measurements and were never going
  to succeed: they searched the cartridge for code that runs from IWRAM.
- §8cc's and §8cl's caller censuses are correct about the **cartridge
  image** and say nothing about what the machine branches to.

### Limits

A watchpoint covers **one address**: a routine that never writes the watched
pixel cannot appear in these lists, so "the writers of the band" is bounded
to the five pixels sampled, in the frames sampled. The stop reports the
instruction *after* the store, so each cartridge offset here is the reported
address minus four. The blanked-edge run is a **patched** cartridge: it
shows what draws the band when nothing covers it, which is §8cd's control
and not the shipped frame. The IWRAM mapping is established for the single
copy present during these frames; nothing here proves the same ROM block is
copied to the same place at every scene, and no copier was identified. And
page 10's role is read from `sb` and the texel values at two stops — the
identification rests on §8cg for what page 10 is.

## 8co. The backdrop is a blitted image, and the blitter is a fifth texel loop

§8cn asked the right question with the right instrument and then answered a
different one. Its sky stops were all at **row 58**; a census of the flat
loop's spans shows that is the **topmost row that loop ever draws**, and the
rows above it are painted by a routine none of the five searches had looked
at, because it is not shaped like a painter at all.

### The flat loop stops at the horizon

A breakpoint at the flat loop's entry (IWRAM `0x0300506C`, `rom:0x14DDC8`)
catches its span descriptor before the entry code takes it apart. The block
is read by the entry itself, so its layout is not guessed:

| Offset | Register | Meaning |
|---|---|---|
| `+0x00` | `r5` | shift applied to `v` |
| `+0x04` | `r7` | mask on `u` |
| `+0x08` | `r8` | mask on `v` |
| `+0x14` | `sb` | page base |
| `+0x18` | `fp` | destination in the framebuffer |
| `+0x1C` | `ip` | columns |
| `+0x20`, `+0x24` | `r1`, `r2` | `u`, `v` |
| `+0x28`, `+0x2C` | `r3`, `r4` | `du`, `dv` |

220 consecutive calls, edges blanked, give **two** surfaces and nothing else:

| Page | Shift | `u` mask | `v` mask | Spans | Columns | Rows | `dv` |
|---|---|---|---|---|---|---|---|
| `0x0839B308` | 7 | `0x3FFFFF` | `0xFF80` | 206 | 3,100 | 58…87 | negative, 206 of 206 |
| `0x083F930C` | 6 | `0x1FFFFF` | `0xFC0` | 14 | 216 | 58…65 | positive, 14 of 14 |

Both start at **row 58** and go down. Not one span of either reaches row 57
or above. So whatever draws the band cannot be this loop, and §8cn's single
sky pixel was on the one row where the two meet.

### The painter, at last

Watching row 36, column 120 of the band in §8cd's control — the blanked
cartridge walked from boot, so this is that section's own frame and not a
later moment — gives a writer at IWRAM `0x03004B44`, which is
`rom:0x14D8A0`, so the store is **`rom:0x14D89C`**:

```
rom:0x14D870  ldr    r1, [sp, #4]            ; the row shift
rom:0x14D874  asr    r3, r5, #0x10           ; row = v >> 16
rom:0x14D878  add    r0, sb, r3, lsl r1      ; source row
rom:0x14D888  add    r5, r5, r3              ; v += dv
rom:0x14D894  ldrb   r1, [r0, r2, lsr #16]   ; texel = row[u >> 16]
rom:0x14D898  cmp    r1, #0
rom:0x14D89C  strbne r1, [ip]                ; index 0 is TRANSPARENT
rom:0x14D8A0  add    ip, ip, #2              ; half horizontal resolution
rom:0x14D8A4  add    r2, r2, r8              ; u += du
rom:0x14D8AC  bne    rom:0x14D894
```

This is a **fifth texel loop**, where §8cj counted four, and it is an
ordinary affine image blitter: a source row chosen by `v >> 16`, a texel by
`u >> 16`, index 0 skipped, one byte written per two screen pixels. Its
source base `sb` is **`0x0834AA74`** — `rom:0x34AA74` — at every stop.

### Verified against the cartridge, five times

At each stop the texel the loop had just stored is `[r0 + (r2 >> 16)]`, and
both registers are on the record, so the claim is checkable rather than
plausible:

| Stop | `r0` | `r2 >> 16` | Cartridge offset | Byte there | Written |
|---|---|---|---|---|---|
| 1 | `0x0834AEB4` | `0x33` | `rom:0x34AEE7` | 135 | 135 |
| 4 | `0x0834AEB4` | `0x08` | `rom:0x34AEBC` | 130 | 130 |
| 6 | `0x0834ADB4` | `0x36` | `rom:0x34ADEA` | 57 | 57 |
| 9 | `0x0834AEB4` | `0x00` | `rom:0x34AEB4` | 135 | 135 |
| 11 | `0x0834AEB4` | `0x2A` | `rom:0x34ADDE`… `rom:0x34AEDE` | 196 | 196 |

**Five of five.** The two source rows seen, `rom:0x34AEB4` and
`rom:0x34ADB4`, are `0x100` apart and sit `0x440` and `0x340` above the
base — both exact multiples of **64**, so the image's row stride is 64
bytes and those are its rows 17 and 13. Every `u >> 16` observed (0, 8,
0x2A, 0x33, 0x36) is below 64, which is the same width read the other way.
So the backdrop is a **64-byte-wide stored image at `rom:0x34AA74`**,
stretched across the screen by `du` and down it by `dv`.

### ~~What this settles~~ — §8cp refutes the identification

**The blitter is real and its texels are verified; what it draws is not the
backdrop.** §8cp reads its source image and renders it: `rom:0x34AA74` is a
64 × 128 **street lamp**, index 0 transparent. The watched pixel at row 36
was on a distant lamppost, exactly as §8cn's was on the horizon. Everything
below about the *loop* stands — it is a fifth texel loop, it is an affine
sprite blitter, its texels are in the cartridge byte for byte. The sentence
"the backdrop is a blitted image" does not.

### What this settles, and what it corrects

- **§8ck's "Fail" branch was the right one.** It said that if nothing wrote
  the band in a loop, the sky would be **copied rather than painted**, and
  that one should then look for a blit. It is a blit.
- ~~§8cn: the band is a flat, and sky and ground are one surface.~~
  **Refuted here.** That section's measurements at row 58 stand; the
  generalisation does not. The flat loop never draws above row 58.
- §8cj's four texel loops are **five**. This one was in the ARM region that
  section swept, and its 59 loop stores must have included it: a
  `strbne`/`add #2` pair reads as a byte copy, which is exactly the blind
  spot §8cm proved the predicate had.
- §8ck's indices **36…53** are not this band's. In §8cd's own frame, the
  band's rows carry values like 55, 57, 130, 135, 192…216, and **0 of 240**
  in each sampled row falls in 36…53. Those indices belong to the
  configuration §8ck measured, not to this one, and the two have not been
  reconciled.

### Limits

The span census is 220 consecutive calls in one frame of one blanked run:
"the flat loop never draws above row 58" is bounded to that. The blitter is
established from one watched pixel, row 36 column 120, over 14 stops; its
source base is constant across them but the image's height, its palette and
what selects it are unread. The row stride of 64 is inferred from two source
rows and the `u` values seen, not from a header. And the band in the
savestate control — a later moment of the attract demo — is index 0 above
row 50 entirely, so what the band holds **varies with the scene**, which is
one more reason §8ck's indices and these do not have to agree.

## 8cp. The image is a street lamp, and the band is still unidentified

The way to read a blitter's image is to ask the blitter. Its **row** loop
carries the whole geometry once per screen row:

```
rom:0x14D86C  mov  ip, r6             ; the destination row
rom:0x14D870  ldr  r1, [sp, #4]       ; the row shift
rom:0x14D874  asr  r3, r5, #0x10      ; image row = v >> 16
rom:0x14D878  add  r0, sb, r3, lsl r1 ; the source row
```

A breakpoint at `rom:0x14D874` therefore gives, per row, the image base
(`sb`), the image row (`v >> 16`), the destination (`r6`), the rows left
(`r7`), the shift and `dv` off the stack. Sixty of them, in §8cd's frame:

| Quantity | Value |
|---|---|
| Image base | `0x0834AA74` at **every** stop |
| Row shift | **6**, so a **64-byte** row stride |
| Image rows used | **0…102** |
| Screen rows covered | **42…52** over all 60 stops; `r7` counts down from **9**, so one call draws nine rows |
| `dv` | 838,784 — **12.8 image rows per screen row**, and 102 rows over the call's eight steps is 12.75 |
| `du` | 1,398,016 and 1,677,696 |

A 103-row image squeezed into nine screen rows at the horizon is not a
backdrop; it is something small and far away. Rendering it says what:
64 bytes wide, 128 rows, through the 256 background entries read straight
out of palette RAM at `0x05000000`, `rom:0x34AA74` is a **street lamp** —
a post, a crossbar and two lamps, on index 0 throughout, which is the
transparency the `cmp r1, #0` skips.

### So the band is unidentified again, and this is the second time

Both §8cn and §8co named a drawer from a watched pixel, and both pixels
turned out to be on something else: the horizon row, then a distant
lamppost. The common cause is that **the pixel was chosen by a criterion**
— "the row with the most indices in 36…53", then "a pixel of the band" —
and a criterion cannot tell you what is in front of what.

Choosing it by a *flat run* instead, which is what a gradient band looks
like, does not rescue it either. Over **40** frame checks of the blanked
control, rows 28, 34 and 40 never held a run of 24 identical non-zero
pixels: they read as **240 zeros**, in both Mode 4 pages, at every check.

### An instrument limit that has to be resolved first

The window shows a gradient band in those very rows while both pages read
as zero there. One of the two is wrong, and nothing further should be built
on either until it is known which. A sample of VRAM every 4 KiB at the same
halt shows the picture is **not uniform**: `0x00000` and `0x01000` are
`0xC1` throughout, `0x02000`–`0x03000` are zero, `0x04000` onward carries
real content. That is consistent with a halt taken **mid-frame**, on a write
to row 100, with the band not yet drawn in the page being drawn — and the
other page apparently cleared as well.

So the next instrument is not another pixel. It is a halt **at the end of a
frame**, and a cross-check of what the reads say against what the window
shows, pixel for pixel, before any writer is named from them.

### Limits — and see §8cq, which measures the reads themselves

The geometry above is one blitter call pattern in one frame: `sb` was
constant across 60 stops, but a second image elsewhere in the same frame
would not have shown. The image's height of 128 is where the render was cut,
not a measured extent — rows 96…119 all carry data, so it may be taller. The
palette is the one in RAM at that halt, which is the scene's, not
necessarily the one the lamp was authored against. And the 40-check negative
is bounded to three rows of one control, reached one way.

## 8cq. The reads are of a frame in progress, and the palette is rebuilt inside it

§8cp stopped on an instrument limit rather than a finding: the window showed
a gradient where both Mode 4 pages read as index 0. That had to be measured
before anything else, so one halt now carries all of it at once — DISPCNT,
both pages, palette RAM, and a capture of the window.

### What the hardware register says

`DISPCNT` at `0x04000000` **is** readable over the stub, where a watchpoint
on it is not (§8cn). Two halts give `0x1F44` and `0x1F54`:

| Field | Value |
|---|---|
| Background mode | **4**, both times |
| BG2 | enabled |
| Displayed frame | **0**, then **1** |

So §8cd's mode-4 reasoning — inferred from a halfword write painting two
8-bit pixels — is now **read off the hardware register**, and the page flip
is observed alternating.

### The palette is empty at the start of a frame

The clear at `0x08144E98` runs once a frame. Reading palette RAM there, and
again at the flat loop late in the same frame:

| Halt | Distinct halfwords in the 512 bytes of palette RAM |
|---|---|
| At the clear | **1** — every entry zero |
| At the flat loop, late | **15** |

The palette is therefore **rebuilt inside each frame**, and any colour read
at the start of one is meaningless. A zero palette also makes every pixel
black, which is why the first cross-check scored **100%** against a black
window: black page, black screen, perfect agreement, no information.

### The displayed page can read as empty

At the late halt, `DISPCNT` says frame **1** is displayed — and page
`0x0600A000` carried **0 of 2,412** sampled content pixels while the page
being drawn, `0x06000000`, carried 965. What is on the screen at a halt and
what a page holds are not the same thing at an arbitrary moment in a frame.

### Two faults in the instrument, both measured

- **An occluded window captures whatever is in front of it.**
  `CopyFromScreen` reads the screen, not the window: the first capture came
  back uniformly black because the terminal was over it. The window has to
  be raised before the shot, which `shot_bmp.ps1` now does.
- **A score computed over index-0 regions is meaningless.** Alignment is now
  scored only on pixels where the page carries content, and even then a
  black palette defeats it — so the palette's own state has to be checked
  first.

### Where the page flip is not

The halt that would make these reads trustworthy is the **page flip**. It is
not in the relocated renderer: the 32 KiB of IWRAM dumped in §8cn contains
**no `0x04000000` literal at all**, so nothing there addresses DISPCNT. The
flip is in cartridge-resident code — the same kind as the clear at
`0x08144E98`, which the watchpoint reported running from the cartridge
rather than from IWRAM.

### Limits

Two halts, one run, one scene. "The palette is rebuilt inside each frame"
is read from 1 distinct halfword against 15 at two points of one frame; it
does not say what rebuilds it or when within the frame. The displayed page
reading as empty is one observation and may be a fade in the attract demo
rather than the normal case. And the literal search for the page flip is
bounded to 32-bit aligned literals inside the IWRAM text: code that builds
`0x04000000` with a `mov`/`lsl` pair would not appear in it.

## 8cr. The twenty-three objects without a role, named and mostly textured

The bank's 78 objects were 36 car meshes, 19 spoilers and **23 with no
decoded role**: objects 28–42, 62–67, 76 and 77. Their bounding boxes
suggested things, and a bounding box is a criterion. So they were **drawn**
— `scripts/render_model_sheet.py`, a z-buffered flat-shaded contact sheet in
the standard library — and looked at.

### What they are

| Objects | Class | Shapes |
|---|---|---|
| 28 | other | a large wedge-nosed vehicle, 15 faces |
| 29–36 | **traffic** | ambulance, bus, saloon, fire engine, hatchback, delivery van, pickup, sport utility |
| 37–39 | **prop** | street lamp with two arms, lamp post with a lantern head, street lamp with one arm |
| 40–42 | **prop** | telephone kiosk, skip, yellow works vehicle on large wheels |
| 62–67 | **landmark** | clock tower, skyscraper with a spire, statue on a pedestal, lion on a plinth, fountain monument, observation tower |
| 76 | other | a flat square plate, for the menus' map of a track (§8ff) |
| 77 | other | a question mark |

These are descriptions of rendered meshes. No string in the cartridge names
any of them.

### Three routes to a texture

The asset directory (texture spec §3b.2) holds the pages; what was missing
is which object wears which. Three independent routes pair **18** of the 23.

**Landmarks: read from the cartridge.** A race placement is a 164-byte
record (§ "The three tables"). Cross-tabulating its columns against the
asset it names at `+0x48` shows that records of **type 40** at `+0x4E` are
scenery, and that their `+0x36` is a **1-based mesh number**:

| `+0x36` | Object | `+0x48` asset | Page | Placements |
|---|---|---|---|---|
| 1 | 0 | 2 | car 0's own atlas | 128 |
| 63 | 62 | 936 | 128 × 128 | 2 |
| 65 | 64 | 937 | 64 × 128 | 10 |
| 66 | 65 | 939 | 128 × 128 | 2 |
| 68 | 67 | 938 | 64 × 128 | 2 |
| 0 | — | 998…1007 | a sprite | 235 |

The first row is the convention showing itself where nobody disputes it:
mesh number 1 is car 0, and asset 2 is car 0's atlas in the car table, which
is 1-based too. The pages then agree with the shapes — asset 936 has the
clock on it, asset 939 has the lion — and worn on the wrong objects they are
nonsense.

**Traffic: order, with a control.** Assets 744–751 are eight raw 128 × 128
pages laid out like a car atlas: plan view over front, rear and side. Worn
**in order** on objects 29–36, all eight texture correctly — wheels on the
wheels, the ladder along the fire engine's roof. **Shifted by one**, all
eight are wrong. Eight of eight against none of eight.

**Props: inspection only.** Objects 37–42 keep their UVs inside
sub-rectangles of one page, and asset 932 is a sheet of small props. Worn
from it the box is a telephone kiosk and the stepped block a yellow vehicle
on large wheels, where assets 936, 939 and 1008 give nonsense. Nothing in
the cartridge has been found that names this pairing; it is recorded as
inspection and is the weakest of the three.

### A scoring method that cannot discriminate here

The score that paired the car atlases — the share of painted texels inside
an object's UV islands — was tried first and returns the **same value for
every candidate page**: these pages are fully painted, with no index 0 to
mark what is outside an island, so there is nothing for the score to see.
It is bounded to sparse atlases and is no use on a dense one.

### The sprites, and section 8cp's lamp

The directory's ten records with storage flag `0x10`, assets **998…1007**,
are the world's sprites: a marker, two pylons, a street lamp, three
telegraph poles, a broadleaf tree and two conifers. Seven of them are named
by scenery placements with mesh number **0**, 235 times in all. Asset
**1001** is 64 × 128 at `rom:0x34AA74` — exactly the image §8cp caught the
blitter reading, and it is placed **121** times. So that blitter is the
sprite path of these records, and index 0 is its transparency.

### What was exported

`scripts/export_world_objects.py` writes 18 textured GLB under
`assets/native/models/world_textured/` and ten sprite cards under
`assets/native/models/sprites/`, each structurally validated, with a
manifest carrying every object's class, name and the basis of its pairing.
A sprite card is in **pixel** units: the sprite's world size is not decoded,
and a card that claimed one would be inventing it.

### Limits

~~Objects **28, 63, 66, 76 and 77** are named and left untextured.~~ — **77 wears asset 1008**, read from the code in §8cz; 28, 63, 66 and 76 stay bare. No
placement names objects 63 or 66 — ~~asset 936 carries a fountain in one
quadrant and may be 66's, which inspection suggests and nothing establishes~~
(§8dn: that quarter lies under the clock tower's own faces, and no page of
the directory is 63's or 66's).
The colours are a **presentation palette**, one bank of the scene palette at
`rom:0x659B84`: it renders an ambulance white and a fire engine red, and the
palette the race draws through is assembled at run time (§8cq). ~~The traffic
pairing is established by render, not by a table: nothing has been found
that stores it.~~ — §8cz finds the table, at `rom:0x78C210`, for seven of the
eight. `+0x36` is a mesh number **only on type-40 records** — on
types 4 and 12 the same column holds values up to 437 that are something
else. — a **sector**, under flag `0x10` of `+0x0A` (§8cz).
~~And no placement gives a height or a scale, so none of this places an
object in a scene.~~ — §8cs finds both in the record.

## 8cs. The scenery stands where the record puts it

§8cr left the landmarks and sprites named and at the origin. The same
cross-tabulation that found the mesh number finds the rest of a placement,
and every piece of it is checked against something outside the record.

### The sector, which is also the ground

`+0x78` is the **sector the object stands in**. Of the 347 type-40 records,
329 name a sector (the other 18 hold `0xFFFF`), and **329 of 329** lie
inside that sector's polygon — the placement's position divided by 256
against the sector's own corner coordinates. That one check settles three
things at once: the field, the unit of a placement's position (256 times
the vertices'), and the height the object stands at, which is the sector's
floor.

### The heading

`+0x2C` is a 16.16 heading with **64 units to the turn**. Its integer part
never exceeds 63 on any scenery record, and one statue is placed four times
on one track at exactly **0, 16, 32 and 48** — four statues facing four
ways. The sprites all carry `0x00027D00`, a default nothing reads as a
direction.

### The scale: three measurements that share no assumption

~~A model unit is **four raw world units**.~~ — **refuted by §8cv**: measured in
the running game on two landmarks, a model unit is **one** raw world unit.
The table below is kept as the record of how a wrong scale came to look
measured.

| Measurement | Reads | Says |
|---|---|---|
| ~~`+0x80` on scenery~~ | ~~1024 on **251 of 251** records naming a page~~ | ~~4.0, read as 8.8~~ — **withdrawn by §8ct**: doubled in the running game, it changes no sprite's size |
| the clock tower in its sector | footprint 672 model units; sector 2,691 raw wide | 672 × 4 = 2,688, **4.00** |
| start-grid slots | nearest neighbour most often **448** raw apart (66 of 128) | a 100-unit-wide car fits at 4 and cannot at 8 |

The first is a reading of a field, the second a coincidence of two
independent lengths to 0.1%, the third a bound from geometry that has
nothing to do with either. `+0x80` holds 256 on the 96 type-40 records that
are car slots; what that means there is not settled, and the scale does not
rest on it.

### The sprite's size, from its twin

The street lamp exists twice: object 37, a mesh 254 by 255 model units, and
sprite asset 1001, 64 by 128 texels. The sprite blitter writes one texel
over two screen pixels (§8co), so 64 texels across and 128 up is a square
picture — and so is the mesh. At four raw units a model unit that makes a
texel ~~**16 raw units across and 8 up**~~ ~~**8 raw units up**; the width
is **12**, measured in §8ct~~ — **the whole argument is withdrawn by §8cu**,
which measures the card in the running game at 641 raw units tall: **5 raw
units a texel, both ways**. The sprite is not the size of its mesh twin. It
is one sprite, applied to all ten.

### What was exported, and what it looks like

`scripts/export_scene_scenery.py` writes one GLB per scene in the **same
frame** as `nfsu2_sceneN.glb`, so the two overlay exactly:

| Scene | Landmarks | Sprites |
|---|---|---|
| 0 | 8 | 36 |
| 1 | — | 34 |
| 2 | — | 27 |
| 3 | — | 14 |
| 4 | — | — |

A scene is the union of the tracks laid out on it, and each track lays its
scenery out **again**: the forward and reverse routes put the same lion 560
raw units apart. ~~The same mesh and page in the same sector within 768 raw
units is kept once, with the other track recorded — sixteen landmark
records become eight landmarks, every one with exactly one twin.~~
**Batch 717:** the two are two places, and each race shows its own track's.
Every object now stands where its track puts it, under a node named after
the tracks (§8fg): 16 landmarks, and 36, 36, 31 and 26 sprites.

Drawn in place, the clock tower stands at a junction with a footprint one
carriageway wide, and the statue stands at a kerb with lamps a third of its
height strung along the road. Both pictures were looked at.

### Limits

The scale rests on three **static** measurements; none is a capture of the
running game. The sprite scale is one mesh-and-sprite pair. ~~The **sense**
of the heading — which way positive turns — is not decoded, and for a
four-way statue it cannot be told from the data.~~ **Batch 717:** the
landmarks are turned as the game's own matrix turns them (§8fg). A sprite card faces +Z in
the file, where the game turns it to the camera: glTF has no billboard. The
tower's footprint is deeper than its sector (778 × 4 against 1,236), so it
overhangs into the neighbours, which nothing here checks. Eighteen records
name no sector and are left out. And the colours remain a presentation
palette.

## 8ct. The scale against the running game, and what a circuit is made of

### The scale, measured on screen

§8cs asked for a frame. The deterministic core gives one: the scripted walk
into the attract race, replayed on patched copies whose patches change
pixels and not the simulation, so the runs stay frame-locked and a frame
difference is exactly what the patch drew.

**The lamp, made solid.** Filling sprite asset 1001 with a non-zero index
turns every street lamp into its whole 64 × 128 card. Nineteen cards stand
wholly on screen between frames 792 and 1140, from 6 × 6 pixels to 14 × 18.

**`+0x80` is not the sprite's scale.** With `+0x80` doubled to 2048 on
**all 121** lamp placements, every one of those cards is the **same size**
as before, to the pixel, in every frame compared. So the field that reads
4.0 as 8.8 is not what sizes a sprite, and the first of §8cs's three
supports is **withdrawn**. It is untested for meshes.

**The card is not square.** The blitter writes two pixels a step and rounds
the count up, so a card's true width is between the measured one and two
less. ~~Over the nineteen, width over height lies between **0.66 and 0.84**;
§8cs assumed 1.0, on the argument that a texel covers two screen pixels. A
texel is therefore **12 raw units across** for 8 up — three quarters — and
the exporter is corrected.~~ **Corrected by §8cu**: those nineteen cards
were cut off at the foot by portal steps standing in front of them, which
made them look squatter than they are. Whole, the same lamps are a **half**
as wide as tall, and the texel is square. "Not square" stands; "three
quarters" does not.

**Two runs are void, and recorded as such.** The car was to be the
reference object in the same frames. Zeroing every car mesh's vertices
makes it vanish — and the run differs from the baseline over the **whole
viewport from frame 0**, so the simulation reads the mesh. Filling the car
meshes' UV data instead, which EXP-0002 did to one array, also differs
everywhere. Neither isolates the car, and no absolute scale was read off
the screen.

~~**So the model scale stands on two static measurements, not three, and on
no capture**: the clock tower's footprint times four against its sector's
width (4.00), and the start-grid spacing that fits a car at four and not at
eight. It is plausible on screen — a lamp card stands about half as tall as
the two-storey block behind it — and plausible is all that frame says.~~
**Both fell in §8cv**: the scale is one, the tower's agreement was a
coincidence, and "plausible on screen" had been said of a scale four times
too large.

### What a circuit is made of

The question "is the track a model, or a texture drawn through a mode?" has
a definite answer, and it is neither.

| Question | Answer | Evidence |
|---|---|---|
| Is there a hardware mode doing the perspective, like an affine background? | **No.** The display is bitmap mode 4; BG2 is the only background in that mode and it *is* the bitmap. Everything is drawn into it by code. | `DISPCNT` reads `0x1F44` / `0x1F54` (§8cq); the renderer's stores go to `0x0600xxxx` and `0x0600Axxx` |
| Is the track a 3D model? | **No.** A scene is a set of ~~convex~~ ground **sectors** (convex but for 27 of the four cities' 1,572, counted on the export at batch 719) — 578 in scene 0 — each a polygon with a floor height per corner, joined by **portal** edges that name the sector across. | §8 and the scene tables at `0x786A58`; the neighbour law holds on 966 of 971 named edges |
| Is the road a texture? | It is the **floor of the sectors**: one page per sector, drawn span by span by a software loop — affine in both axes, at half horizontal resolution. Not a tilted layer. | the flat loop at `rom:0x14DDC8` (§8cf); filling floor page 10 repaints exactly the ground band (§8cg) |
| Are the buildings models? | **No.** A building is a **wall**: a sector edge that names a texture page at `+0x2C`, with a top and a bottom at each of its two corners (`+0x0C`, `+0x08`). Rows of them are the city. | blanking every edge's page removes every building (§8cd); the column drawer at `rom:0x14DB24` (§8by) |
| How is it drawn? | From the camera's sector outward through the portals, breadth first, each wall as perspective-correct columns, then the floors as spans from the horizon down. No depth buffer, no sort. | the hub `0x0814B150` and frame driver `0x0814D4D4` (§8cl); the flat loop draws rows 58…87 only (§8co) |
| What is a real mesh, then? | The **cars, traffic and six landmarks** — the model bank — and nothing else in the world. Lamps, pylons, poles and trees are **sprites** turned to the camera. | §8cr; the sprite blitter at `rom:0x14D894` (§8co) |
| Where does the renderer run? | In **IWRAM**, copied from `rom:0x14915C`–`rom:0x14E15C`. | §8cn |

It is the sector-and-portal world of a 1990s corridor engine, laid out as a
city and driven through.

### The maps

`scripts/export_maps.py` writes two files per scene into
`assets/native/maps/`, in one frame:

- `sceneN_circuit.glb` — the floor of every sector, its ceiling where it has
  one, and a wall on every edge that names a page. Textured. No scenery.
- `sceneN_complete.glb` — the same, with the landmarks and sprite cards
  standing in it.

| Scene | Sectors | Walls | Triangles | Landmarks | Sprites |
|---|---|---|---|---|---|
| 0 | 578 | 1,410 | 4,483 | 16 | 36 |
| 1 | 396 | 858 | 2,632 | — | 36 |
| 2 | 357 | 738 | 3,044 | — | 31 |
| 3 | 241 | 472 | 2,334 | — | 26 |
| 4 | 3 | 0 | 4 | — | — |

The figures are batch 717's: no wall on an opening or without height, each track's own scenery, and tall walls cut
into strips (§8fg).

All ten are structurally valid, and each complete map was drawn and looked
at: the road carries its lane lines, the walls their facades, and a statue
stands at a junction with lamps along the kerb.

`scripts/build_asset_index.py` writes `assets/README.md` and counts every
export set against what its tool is known to write: 23 of 23 complete.

### Limits

The screen measurement fixes a sprite's **shape** and refutes a field; it
does not fix an absolute size, because both attempts to isolate a reference
object changed the simulation. The frames compared are the ones in which
the marked run stayed locked — after frame 1146 the differences spread and
are not used. The table above summarises sections of this document; where
it says how the world is drawn, it is as bounded as they are, and §8cq's
caution about reading a frame in progress applies to the row census. ~~And a
wall's two texture coordinates still do not stand on the same footing.~~
**Batch 702:** they do: both are read in the renderer, 128 to the texel up and 256 to the pass
across (§8bt, §8cb).

## 8cu. A size read off the screen: the walls as a ruler

§8ct could not read an absolute size, because the reference it reached for —
the car — steers the simulation however it is marked. A wall does not, and a
wall's height is a number in the cartridge.

### The ruler

In the race scene, every **solid** wall is made exactly **896** raw units
tall and stood on its own floor — 582 edges — and every wall page, 159 of
them, is filled with one index. The 283 portal edges that name a page are
switched off: they are steps, not buildings.

Then each screen column of wall gives its height in rows `h` and the row of
its foot `b`, and for walls on level ground

> `b = H + (C / 896) × h`

with `H` the horizon row and `C` the **camera's height in raw units**. A
line through those pairs is the camera, calibrated from the frame itself on
up to 145 columns at a time — 92 frames calibrate, with a median residual
of 0.64 rows and a worst of 1.09. Anything standing on that ground, `hl` rows tall
with its foot on row `rl`, is then `S = C × hl / (rl − H)` raw units tall.

Three runs carry it, frame-locked because they differ in pixels only: walls
filled with index 1 and the lamp filled solid; the same with index 2, so
the two differ exactly on the walls; and the first with the lamp left alone,
so those two differ exactly on the lamp's card.

### The lamp is 641 raw units tall

| Camera | Height `C` | Cards | Median size |
|---|---|---|---|
| high — a crane shot | 670…1,008 | 10 | **658** |
| low — at bumper height | 35…425 | 21 | **639** |
| all | | **31** | **641**, quartiles 591 / 666 |

The two regimes are the control inside the measurement. A size that leaked
the camera into itself would differ between a view from 900 units up, where
a lamp's foot is 22 to 26 rows under the horizon, and one from 100 units up,
where it is 1.5 to 15. They agree to 3%.

~~So a sprite texel is **5 raw units**: 641 over 128 is 5.01.~~ **Not so:
§8cx measures the rows drawn at 600 and the texel at the placement's
`+0x70` over 256, which is 4.6875.** And the card is
**half as wide as it is tall** — over the 31 cards, width over height is
bracketed between 0.49 and 0.62 by the blitter's rounding, and between 0.48
and 0.56 on the 19 cards at least 20 rows tall — so the texel is square,
which is also what §8cp's `du = 2 × dv` said from inside the blitter.

### What it corrects

- ~~A sprite is the size of its mesh twin~~ (§8cs). The lamp's mesh at four
  raw units a model unit is 1,020 tall; its sprite is 641. They are not the
  same size, and the argument that tied them is withdrawn.
- ~~The card is three quarters as wide as tall~~ (§8ct). That was measured
  on cards **cut off at the foot**: a portal step stood in front of each,
  and removing the steps for this run uncovered six more rows at the bottom
  of the same lamp in the same frame — 12 × 16 became 10 × 22.
- The exporter's sprite texel goes from 12 × 8 to ~~**5 × 5**~~ — and
  from there, in §8cx, to each placement's `+0x70` over 256.

### Which field sizes a sprite: three refuted, none found

| Field | Doubled on all 121 lamp placements | Verdict |
|---|---|---|
| `+0x80` (1024) | every card the same size | not it (§8ct) |
| `+0x68`, `+0x6A` (255…271) | every card the same size, to the pixel | **not it** |
| `+0x70` (1200) | the run **diverges** — differences everywhere | ~~read by the simulation; void as a size test~~ **it is the size** — measured in §8cx with the ruler in the frame, which needs no second run |

~~No placement field is yet known to size a sprite. The 5 raw units a texel
may simply be a constant of the sprite path.~~ **`+0x70` sizes it (§8cx):
a texel is that field over 256 raw units.**

### What it does not settle: the model scale

The wall ruler sizes things that stand on the ground and are flat to the
camera. A car is neither thin nor markable: turning every **paint ramp**
white, a palette patch the simulation cannot read, changes the picture
across its whole width, so the ramps colour more than cars and no car is
isolated. The model scale of four raw units therefore still rests on §8cs's
two static measurements. One new thing bears on it: in the low shots the
camera is 35 to 425 raw units up while looking at a car from bumper height,
which is where a car 250 units tall — 62 model units at four — would put
it. That is consistent, and no more.

**Settled for landmarks in §8cv, and not as expected: the scale is one.**
The remark above about a car 250 units tall was consistency with a wrong
number; no car has been measured.

### Limits

Walls on level ground are assumed; a frame in which too many columns leave
the line gives no calibration and is skipped, and a card whose foot is at
or above the horizon is not sized. The fit sheds its worst column in turn
— the first version shed by threshold all at once, and one wall on a far
hill then cost it sound columns, which a test caught. One sprite, one scene,
one stretch of the attract demo: frames 780 to 1160. The size is of the
whole 64 × 128 card, margins included, not of the lamp drawn inside it.

**Added by §8cv: the fit can be wrong with no error bar.** In scene 0, with
a camera 75 units up, it returned a camera height of exactly 896, of
exactly zero, and negative ones, each with a formal error near nothing —
see that section's table. The ruler needs level ground *and* a camera well
above it; ~~the scene 2 result above was taken with both, and from two
camera heights.~~ **It was not** (§8cw): the camera is 64 units up in every
soundly calibrated frame, the "two camera heights" were two families of a
bad fit, and the lamp's 641 has no control. It stands as 512 to 768.
## 8cv. A mesh sized in the running game: the model scale is one, not four

§8cu left the model scale on two static measurements and proposed a
landmark as the mesh to measure. Two landmarks were measured. **A model
unit is one raw world unit.** Four is refuted, and so are both measurements
it stood on. Tool: `scripts/probe_landmark_scale.py` (EXP-0007).

### Sending the demo to a landmark

Every landmark stands in scene 0; the attract race runs in scene 2. The
track it runs was read out of the running machine: during the demo the only
gate-directory pointers present in RAM are four of **group 20**'s five —
at `0x030000F8`, `0x03000100`, `0x03000104` and `0x030060C0`.

Overwriting group 20's five pointers with another track's is not enough:
the car then drives the other city's coordinates across scene 2, on a flat
ground with no walls, and the demo is back at the title within 800 frames.
Overwriting scene 2's record in the scene table (`rom:0x786A58`, `0x68`
bytes a record) with the other track's scene as well is enough. The demo
then drives the other track, in its own scene, **with no input at all** —
which closes, for the attract race, the item the patch probe has carried
since §8bj.

### Why the wall ruler failed there

§8cu's ruler fits `b = H + (C / 896) × h` per frame and assumes walls on
level ground. Scene 0 has **22 floor heights**, pavements 112 units above
the road among them, and the demo films the first landmark from a camera
about 75 raw units up. The fits were worthless and did not look it:

| What the fit returned | Formal error | What it was |
|---|---|---|
| `C` = 896, `H` an integer | ± 0 | one far wall facing the camera, its foot hidden to varying depths by the car and by objects in front: every column shares a top row, and a shared top row is a slope of exactly one |
| `C` = 0, `H` an integer | ± 0 | far walls seen from a low camera all have their feet on the horizon: true, and of no use |
| `C` negative | ± 10 to 30 | walls standing on raised floors |

Flattening the scene removes the third. Nothing removes the first two: at
a camera 75 units up the lion's foot is **2.5 rows** under the horizon, and
`C × hl / (rl − H)` divides by that. The calibrating ruler needs a camera
well above the ground. That is a limit of §8cu's method and is now recorded
there.

### The ruler moved into the object's plane

Three patches to a copy, then three frame-locked runs:

1. the demo sent to the landmark's track, as above;
2. the scene made **flat** — every corner's floor (`+0x38`) at zero, every
   sloped floor plane levelled, every solid wall 896 raw units tall, every
   stepped portal switched off, every wall page filled with one index. In
   scene 0: 1,131 walls, 530 steps, 159 pages, 723 corner floors, 85 planes;
3. the landmark's own sector redrawn so that **one solid wall runs through
   the landmark's plane**, 8 raw units behind its centre, at a height chosen
   for the run. The mesh is drawn over its sector's walls, so the wall hides
   nothing of it.

Wall and mesh then share a floor and a depth, and

> size = wall height × object rows / wall rows

with no camera in it. The masks are §8cu's: two wall fills give the walls,
two fills of the landmark's page give the mesh. The three runs are locked
to each other, **not** to the unpatched game — the geometry patch changes
where the cars go.

### Two landmarks, one answer

| | Lion on a plinth | Statue on a pedestal |
|---|---|---|
| object, page | 65, asset 939 | 64, asset 937 |
| track, placement, sector | 8, 25, sector 1 | 13, 29, sector 377 |
| mesh, model units | 504 × **320** × 224 | 246 × **701** × 246 |
| wall in its plane | 448 raw | 896 raw |
| frames captured / sized | 71 / 56 | 81 / 78 |
| **size, median** | **309 raw** | **717 raw** |
| quartiles | 299 / 324 | 711 / 742 |
| raw units per model unit | **0.97** | **1.02** |
| at four it would be | 1,280 | 2,804 |

On the sixteen frames where the lion spans twelve rows or more the median
is 317. Its silhouette is 23 columns by 15 rows where the mesh is 504 by
320 — 1.53 against 1.58 — so the scale is the same across as up.

The first attempt already excluded four before any number came out: with
the wall in the lion's plane left at 896, the wall ran off the **top of the
viewport** — more than 36 rows — where the lion was 15 rows tall. That
bounds the lion under 363 raw units. At four it is 1,280.

### The control: a wall as tall as the prediction

If the scale is one the lion is 320 raw units tall, so a wall 320 tall in
its plane must end on the lion's own top row. It does: lion rows 45 to 60
and wall top 45 at frame 657, 47 and 47 at frame 669, and the sixteen large
frames give a median of exactly 320. Over all 56 frames the median is 295,
which is rounding: a lion 8 rows tall against a wall 9 rows tall reads 284.

The wall itself answers to its number: at frame 645 the 448 wall spans 25
rows and the 320 wall 18 — 1.39, against 1.40.

### The two static supports were coincidences

§8cs set four on the clock tower's footprint — 672 model units, times four
2,688, against a sector 2,691 wide — and on start-grid slots 448 apart.
The first agreement is real to 0.1% and means nothing: the sector is a
**triangle** 2,691 wide and 1,236 deep, and a tower 2,688 by 3,112 does not
fit in it at all. Asked of every landmark placement — does the whole
footprint, turned by its heading, lie inside the sector the record names?

| Scale | Footprints wholly inside, of 16 |
|---|---|
| 1 | **14** |
| 4 | **2** |

The two that fail at one are the clock tower's own two placements, in that
triangle. The grid-slot argument only ever said "not eight".

### `+0x80` moves no mesh either

§8ct cleared `+0x80` as a sprite's scale and left it untested for meshes.
Doubled to 2048 on the landmark's placement, every captured frame is
identical to the pixel: 71 of 71 for the lion, 81 of 81 for the statue.

### What changed in the exports

`export_scene_scenery.MODEL_SCALE` is 1.0, was 4.0. **Every landmark in
every scenery GLB and complete map written before this section was four
times too large.** They were regenerated. The lamp's mesh twin is now 255
raw units tall against its sprite's 641: still not twins, from the other
side.

### Limits

Two landmarks, both in scene 0; the clock tower, the skyscraper, the
fountain and the observation tower were not measured. ~~**No car, no traffic
vehicle and no spoiler was measured**~~ (a car was, in §8cw: one holds), and nothing here shows that they
share the landmarks' scale: at one a car is 100 × 66 × 202 raw units on a
road 2,688 wide. The wall stands 8 raw units behind the mesh's centre and
the mesh has depth, so a size is good to a few percent; the statue's wall
is seen at a grazing angle and its top wanders five rows across the
statue's eleven columns, the median taken being the centre's. A removed
wall — tried once, to see which wall stood behind the lion — changes the
run and was used for the picture only. The libretro core is an emulator.
## 8cw. A car sized without marking it: one holds for cars, and §8cu's control does not hold

§8cv measured two landmarks and no car. A car is now sized — **one raw unit
per model unit holds for cars too** — and the instrument built for it shows
that §8cu's control was not one. Tool: `scripts/probe_car_scale.py`
(EXP-0008).

### The car is what the world is not

A car cannot be marked: its vertices, its UV data and its paint ramps all
steer the run (§8ct, §8cu). It does not have to be. The attract race is
left on its own track and the copy of scene 2 is patched so that everything
which is *not* a car is known:

- the scene is flat, as in §8cv — 391 corner floors, 87 planes, 283 steps;
- all 582 solid walls are made `W` raw units tall, and `W` is **low**: 224,
  then 112. The demo's camera turns out to ride 64 units up; a wall that
  fits on screen from close by is what gives the fit a lever;
- the 159 wall pages are filled with one index and the 29 floor pages with
  another; the 107 sectors whose floor is drawn from a wall page are given
  a floor page, and no sector keeps a ceiling.

Three frame-locked runs give a **wall mask** (two wall fills) and a **floor
mask** (two floor fills). A silhouette is a connected patch that is
neither, clear of the viewport's edges.

### The guard the ruler lacked

A wall column is used only if **floor lies directly under its foot and
directly over its top**. That is what removes §8cv's exact-and-wrong fit: a
wall whose foot is hidden by a car shares its top row with its neighbours,
and a shared top row is a slope of one. A frame is also refused when its
walls differ by less than 8 rows on screen — a line through one cluster is
not a camera.

### The camera: 64 raw units up, horizon on row 56.5

Median and quartiles over the frames that carry a large silhouette:

| Walls | Frames calibrated, of 301 | Horizon row | Camera height, raw |
|---|---|---|---|
| 224 | 239 | 56.5 (56.3 / 56.7) | **64.5** (61.5 / 68.7) |
| 112 | 160 | 56.5 (56.2 / 56.6) | **63.0** (61.4 / 63.9) |

Halving the walls halves the slope and leaves the camera where it was: the
ruler answers to its number. And the horizon does not move — over 1,800
frames of cuts between a dozen shots, the camera never tilts and never
rises.

### The car

| | Walls 224 | Walls 112 | The 36 car meshes, model units |
|---|---|---|---|
| silhouettes of 20 rows or more | 220 | 154 | |
| **height, raw** | **71.8** (67.8 / 76.3) | **69.5** (68.2 / 71.0) | 57 to 70, median 62 |
| **width seen end-on, raw** | **94.1** (90.7 / 98.2), 79 | **92.7** (89.2 / 97.2), 36 | 87 to 114, median 99 |
| width seen side-on, raw | 167.6, 104 | 157.8, 86 | length 196 to 227 |

A car is **one raw unit per model unit** to within the bank's own spread.
At four it would stand 228 to 280 tall.

The height reads a little over the meshes and the reasons are in the
silhouette: it includes the shadow under the car and whatever spoiler the
car wears, and which of the eighteen cars is on screen is not identified.
The side-on width is short of the length because a width is read with the
scale of the silhouette's *nearest* point; it is a lower bound and is
reported as one.

The height is robust for a reason worth writing down. With the foot at one
depth and the roof at another, the estimate is off by the relative depth
difference times *(camera height − object height)*. The camera is at roof
height, so that product is nearly nothing: **the roof sits on the horizon
whatever its distance.**

### What this does to §8cu

§8cu's lamp card, 641 raw units, rested on a control: the same size from a
camera "670 to 1,008 units up" and from one "35 to 425 up". Neither was a
camera height.

- §8cu's own fits put the horizon anywhere from row **30 to row 69** and
  the camera from **−408 to 1,082**. Here it is row 56.5 and 64, in 399
  calibrated frames, from two wall heights.
- Between its frames 1124 and 1128 the fitted horizon jumps from row 56.2
  to row 43.9 while the lamp's card does not move — 14 by 24 pixels, foot
  on row 59, in both.
- Its "high" regime brackets 896, the wall height: §8cv's shared-top-row
  artefact, a slope of one.

**The control is withdrawn. The number is not refuted**, and there is a
reason it may be near right: where the slope is one and the fitted
"horizon" is a wall's top row, `C × hl / (rl − H)` *is* wall height × lamp
rows / rows from that wall's top to the lamp's foot — §8cv's in-plane
ratio, right if the lamp stands at that wall's foot and wrong by the depth
between them otherwise.

The one sound reading available: with the horizon on row 56.5 and the
camera 64 up, those same cards — 24 rows, foot on row 59 — give
64 × 24 / 2.5 = 614, and half a row either way makes it **512 to 768**.
That is 4 to 6 raw units a texel. ~~The exporter keeps 5 as the middle of the
bracket, and says so.~~ It applies the flattened scene's camera to a frame of
the unflattened one, which is an assumption. **§8cx settles it: 600, at
4.6875 a texel — inside this bracket, and 2% from the 614 above.**

It could not be settled here: **no lamp card appears** in the flattened
scene. In 2 × 301 frames no silhouette is taller than it is wide. Why the
sprites are absent from this run is not known.

### Limits

One scene, the attract demo, 1,800 frames sampled every 6. The car on
screen is not identified, so the comparison is with the range of all 36 car
meshes. No traffic vehicle and no spoiler alone was measured. A silhouette
includes the shadow. The three runs are locked to each other, not to the
unpatched game. The libretro core is an emulator.

## 8cx. A sprite's card sized by a wall in its plane: 600, and the field that sets it

§8cw left the street lamp's card at 512 to 768 raw units and asked for it to
be measured again with a wall in its plane. It has been: **the rows drawn
make the lamp 600 raw units tall**, and the number is not a constant of the
sprite path — **the placement's `+0x70` sets it. A sprite texel is
`+0x70 / 256` raw units**, 4.6875 for the 1200 a lamp carries. Tool:
`scripts/probe_sprite_scale.py` (EXP-0009).

The experiment was given a pass mark — within 5% of a whole number of raw
units a texel, 512, 640 or 768 — and **did not meet it**: 600 is 6% under
640. The mark assumed the wrong kind of answer.

### The lamp was already there

The plan was to rewrite the lion's placement so that it named the lamp. It
was not needed: track 8's placement 27 **is** a street lamp, asset 1001, in
sector 1 — the lion's sector — at (896, −20160). §8cv's scene is used as it
stands (the demo sent to track 8, the world flat, sector 1 redrawn with one
solid wall eight raw units behind the plane), the lamp is moved to
x = −1680 in front of that wall, and the lion is moved aside to x = 896 so
that it hides nothing. No field of the lamp's record is rewritten but its
position.

The card draws there, a solid rectangle once its picture is filled, and its
last row is on the wall's foot row or up to two and a half rows under it.

### Counting rows cannot settle it

Card rows over wall rows, wall height times that — §8cv's reading — gave
**569 to 590** by three wall heights. The slope of card rows against wall
rows over the same frames gave **592 to 637**, with a constant of one and a
half rows left over. A ratio and a slope that differ by 8% mean the two
rasterisers do not count rows the same way, and with cards 13 to 34 rows
tall one row is 3 to 8%. Both refinements below come from that.

### The card, read to a fraction of a row

A sprite is a picture, so its picture can be made to say which of its rows
is on which screen row. The lamp's 128 texel rows are replaced by **bit
planes**: in run `k`, every texel row whose number has bit `k` set is one
index and the rest another. Seven runs number every screen row of the card.

One frame, 34 rows of card: texel rows 0, 3, 7, 10, 14, 18, 21, 25 … 113,
117, 120. The step is 3.647 texel rows a screen row, so the whole picture
would take **35.1** rows — and 34 are drawn. That is the rule in **every
whole card read, 776 of 776**, across six cases:

> the blitter steps through the picture as if the card were `n` rows tall,
> and draws `n − 1`. The first row shows texel row 0; the last `128 / n`
> texel rows of the picture — four to nine of them for a lamp here — are
> never drawn.

So "the card's height" has two meanings one row apart, and one row is the
whole disagreement of the previous paragraph. What follows sizes **the rows
drawn**, which is what is on the screen.

### The wall, read by its top alone

Sized against the wall's whole height, foot to top, the six cases below
come out at 615, 625, 285, 1,124, 531 and 337 — and the lamp and the
128-row square, which have the same rows and the same field, are 15% apart.
The wall's foot is not a clean edge: the card's own foot is 0 to 2.5 rows
off it, frame by frame.

The top is. Raise the wall and its top moves up by the same number of rows
for every raw unit added, whatever rows the rasteriser chooses to fill:

    rows per raw unit = −(top row at H2 − top row at H1) / (H2 − H1)
    card              = rows drawn / rows per raw unit

Each case is run at two to four wall heights (448, 576, 640, 768). Runs at
different heights are not always the same moment — in some frames the card
sits a pixel or two along — so within a frame only the heights whose card
is identical, rows and place, are used. One size is then fitted to all
frames together, with a free intercept per frame.

### Six measurements, one law

| Case | Texel rows | `+0x70` | Frames | Wall tops | Rows drawn, raw units | Texel rows × field / 256 |
|---|---|---|---|---|---|---|
| lamp, wall plane at z = −20264 | 128 | 1200 | 84 | 291 | **598.2** ± 4.8 | 600 |
| lamp, wall plane 288 nearer the road | 128 | 1200 | 33 | 116 | **604.3** ± 4.3 | 600 |
| lamp, field rewritten | 128 | 512 | 32 | 64 | **252.5** ± 4.6 | 256 |
| lamp, field rewritten | 128 | 2400 | 12 | 24 | **1,150** ± 32 | 1,200 |
| asset 1005, 128 × 128 | 128 | 1200 | 51 | 102 | **597.3** ± 6.7 | 600 |
| asset 998, 64 × 64 | 64 | 1200 | 32 | 64 | **305.3** ± 3.9 | 300 |

The errors are formal. The three readings of a 128-row card at 1200 agree
to 1.2% from two wall planes and two pictures.

### `+0x70` is the size

§8cu doubled `+0x70` on all 121 lamps, saw the run diverge, and could say
nothing: its instrument compared a patched run with an unpatched one. With
the ruler in the frame no second run is needed, and with **one** lamp
changed, off the road, most frames stay in step anyway.

- 512 for 1200 makes the same lamp **252** raw units tall for 601; the
  ratio is 0.420 and the fields' is 0.427.
- 2400 makes it **1,150**; the ratio is 1.91 for 2.00, with 12 frames and
  the card cut by the viewport in the others.
- Frame by frame, where the changed run and the run at 1200 are the same
  picture outside the two cards: the rows drawn are those of one scale
  times the two fields, each rounded, in **49 of 50** frames at 512 and
  **11 of 11** at 2400.

The exception is 9 rows at 512 where 19 rows at 1200 allow 8 at most. Over
the run the card at 512 is 6, 7, 9, 10, 11, 13, 14 or 15 rows and never 8
or 12, while the card at 1200 beside it steps a row at a time. The row
count is therefore not a plain rounding of the scale; what it is has not
been read.

### The unit is the texel, not the card

"Half the field" would also give 600 for a lamp. The two squares separate
the readings: at the same 1200 the 64-row picture is **305** tall and the
128-row one **597**. The field sizes a **texel** — `+0x70 / 256` raw units,
~~the same 24.8 fixed point as the placement's position at `+0x0C` and
`+0x14`~~ a halfword in 8.8 fixed point (§8cy), with the eight fraction
bits of the position at `+0x0C` and `+0x14`.

Across, a texel is as wide as it is tall to within what the blitter's
two-pixel columns allow. With column bit planes on the near lamp case, by
hand: the step across per two-pixel column is 1.70 to 2.00 times the step
down per row over fifteen distinct frames, median 1.85, which makes a texel
0 to 18% wider than tall on screen. The 128 × 128 sprite is drawn 32 pixels
by 32 rows in the frame where the lamp is 18 by 32.

### Who carries what

| Placements | `+0x70` |
|---|---|
| sprites, mesh number 0: 227 of 235 | 1200 |
| sprites: 8, all on track 27 | 512 |
| mesh number 1 (asset 2): 96 | 1200 (~~83~~ 84), 800 (12)~~, one of 328,880~~ |
| landmarks | 800 or 1200 for the lion and the clock tower; ~~132,272 to 591,024 for the statues; 394,416 or 1200 for the observation tower~~ 1200 for the statues and the observation tower — the larger numbers were `+0x70` and `+0x72` read as one word (§8cy) |

Track 27's eight stand exactly where track 26 stands the same sprites at
1200. On track 27 those lamps are 256 raw units tall, not 600.

~~The field **means something else on a mesh**: §8cv measured the lion at one
raw unit a model unit on track 8, where its field is 800, and nothing was
tried with it changed.~~ **Tried in §8cy: on a mesh it moves nothing.** The
mesh-number-1 placements were not measured.

### What it corrects

- ~~The lamp's card is 641 raw units tall, 5 raw units a texel~~ (§8cu):
  **600**, and 4.6875. §8cw's bracket of 512 to 768 held the answer, and
  its one sound reading — 614, from the demo's camera — is 2% from it.
- ~~No placement field is known to size a sprite~~, and ~~`+0x70` is void
  as a size test~~ (§8cu): it is the field.
- ~~The 5 raw units a texel may simply be a constant of the sprite path~~
  (§8cu): it is neither 5 nor a constant.
- The exporter sized every card at 5 raw units a texel. It now reads each
  placement's field: cards are **6.25% smaller**, and a scene keeps a note
  where another track sizes the same sprite differently.
- §8cv's lion read 309 for a mesh 320 tall by the same row ratio, and its
  control — the wall made 320 tall, the two tops on one row — is the
  top-only reading; that one gave 320.

### Limits

~~The law is read off six measurements good to 1 to 3%, not out of the code
that computes it~~ — §8cz reads it out of the code, `field × size >> 9` each side; the 2400 case is 1.6 formal errors low. One sector, one
pass of one camera, cards 6 to 35 rows tall. The size is that of the rows
drawn, one fewer than the step through the picture implies, and a GLB quad
shows the whole picture. The wall is eight raw units behind the card, about
0.3% of the distance. The pictures were filled solid; index 0 is
transparent and was not used. Why the runs at different wall heights fall
out of step is not established. Why no sprite appears in the flattened
scene 2 (§8cw) is still not known. The runs are locked to each other, not
to the unpatched game. The libretro core is an emulator.

## 8cy. On a mesh the size field moves nothing, and it is a halfword

§8cx found that `+0x70` sizes a sprite's texel and left open what it means
on a mesh placement, where it reported "six-digit values" on the statues.
Both ends are now settled: **those values were two fields read as one
word, and on a mesh placement `+0x70` moves nothing on the screen.** Tools:
`scripts/probe_landmark_scale.py --size-field` and
`scripts/probe_sprite_scale.py --field-width`.

### The six-digit values were two fields

132,272 is `0x000204B0`: 1200 with a 2 in the halfword above it. Read as
halfwords, the 347 type-40 placements carry:

| Placements | `+0x70` | `+0x72` | `+0x74` |
|---|---|---|---|
| sprites, mesh number 0: 235 | 1200 (227), 512 (8) | 0 | 0 |
| mesh number 1 (asset 2): 96 | 1200 (84), 800 (12) | 0; 5 on one record, track 20 | 0 |
| lion and clock tower, tracks 8 and 9 | 800 on track 8, 1200 on track 9 | 0 | 0 |
| four statues, tracks 12 and 13 | 1200 | 2 on track 12, 3 on track 13 | the same 2 and 3 |
| statue, tracks 0 and 1 | 1200 | 9 | `0xFFFF` |
| observation tower, tracks 10 and 11 | 1200 | 0 on track 10, 6 on track 11 | 0 |

That it is a halfword is tested, not read off the table. On the lamp of
§8cx a **1 written to `+0x72`** — which as one word would be 66,736, a
texel of 260 raw units — leaves **96 of 96 frames identical**. So the size
field is 16 bits, 8.8 fixed point, and `+0x72` is another field.

Counted by hand over all 876 placements of the nine types in the
cartridge, the halfword at `+0x70` takes four values: 1200 (793), 800 (71),
512 (8) and 256 (4).

### On a mesh it sizes nothing

§8cv's scene and frames, one run per trial, each compared with the run
that rewrites nothing — whole screen, pixel for pixel:

| Landmark | In the cartridge | Rewritten to | Frames identical |
|---|---|---|---|
| lion, track 8 | `+0x70` = 800 | 0, 1, 400, 1200, 1600, 65535 | **71 of 71**, six times |
| | `+0x72`, `+0x74` = 0, 0 | 3, 3 | 71 of 71 |
| statue, track 13 | `+0x70` = 1200 | 0, 600, 2400 | **81 of 81**, three times |
| | `+0x72`, `+0x74` = 3, 3 | 0 and 3; 3 and 0; 0 and 0 | 81 of 81, three times |

A lion whose field is zero and one whose field is 65,535 are the same
picture. The field does not size a mesh, does not move it, and does not
steer the run inside these frames. Neither do the two halfwords after it.

### The negative has a scale

"Identical" is only worth what the comparison can see. The same comparison
on the lamp:

| Lamp's `+0x70` | Frames identical, of 96 |
|---|---|
| 1199 for 1200 | 85 — the card's top row moves in the other eleven |
| 0 | 8 — the card is gone |

One part in 1,200 shows on a sprite. The mesh trials run from zero to
eighty times the cartridge's value.

### What it corrects

- ~~The statues carry size fields of 132,272 to 591,024, the observation
  tower 394,416, one mesh-number-1 record 328,880~~ (§8cx): each is 1200
  with a small number in the next halfword.
- ~~The field is 24.8 fixed point, like the position~~ (§8cx): it is a
  halfword, 8.8, with the position's eight fraction bits.
- ~~The field means something else on a mesh~~ (§8cx): nothing drawn reads
  it there. The lion's 800 on track 8 against 1200 on track 9 makes no
  difference to the picture.
- The exporter and the probe read the field as a word; they now read a
  halfword. No export changes: the halfword above is zero on all 235
  sprites.

### Limits

71 and 81 frames, with the landmark in view. ~~A use that needs the car to
reach the object, or that happens off screen or later — a collision reach,
a trigger — is not excluded; the field's four values across every
placement type suggest it is a general property of the record that the
sprite path happens to use as a size, and that is a guess.~~ — §8cz reads the walker: the mesh branch never loads the field, and a mesh
further than `0x1000` without flag 2 is drawn as a sprite that the field sizes. A use
outside the walker is still not excluded. Two landmarks
of six. No mesh-number-1 placement was tried, and what those 96 records
draw is not established here. `+0x72` and `+0x74` are not decoded: only
that rewriting them changes nothing in view. Why doubling `+0x70` on all
121 lamps made §8cu's run diverge was not examined. The libretro core is
an emulator.

## 8cz. Who names a mesh: the code, read; one bare object textured, four left

§8cr paired 18 objects with a page and left five bare — 28, 63, 66, 76 and
77 — because no table named a page for them. The step set for them was to
find each one's record and fill candidate pages in the running game. It
did not come to that: **the pairing that no table stores is written by an
instruction**, and reading the instructions settles one of the five, puts a
table under seven pairings that rested on a render, and says why the other
four have nothing to fill. `scripts/read_mesh_namers.py` rereads all of it
from the ROM and refuses a ROM where any of it differs.

### The method: scan for the store, not for the table

An entity's mesh number is the halfword at `+0x36` of a 164-byte record.
Whatever the game draws as a mesh, something wrote that halfword. In Thumb
a store to that offset has one compact form, `strh rd, [rb, #0x36]`, which
is a 10-bit pattern. Between `rom:0x0F0000` and `rom:0x144000` the pattern
occurs **nine** times, all nine in code, and each one's source was read
(~~one compact form~~: it is not the only form — §8do finds five more
stores, through a base register, in the race set-up; all five write a
car's or an opponent's mesh number, so the table's conclusion stands):

| Store | What it writes |
|---|---|
| `rom:0x102778`, `rom:0x104030` | field `+2` of an 18-record table at `rom:0x77C750` — the opponents |
| `rom:0x103FDC` | a mesh-number repeat of the car table at `rom:0x784888` |
| `rom:0x119B36` | field `+2` of a table at `rom:0x78C210` — the traffic |
| `rom:0x10DE18` | the immediate **78** |
| `rom:0x12D89A`, `rom:0x12F72A`, `rom:0x12F9FE` | zero |
| `rom:0x130E68` | the same field of another record |

No unconditional ARM `strh rd, [rn, #0x36]` exists in the first `0x1F0000`
bytes.

### The question mark wears asset 1008

At `0x0810DE16`, seven halfwords:

```
movs r0, #0x4e          ; 78
strh r0, [r6, #0x36]    ; the mesh number
adds r1, r6, #0
adds r1, #0x48
movs r0, #0xfc
lsls r0, r0, #2         ; 0x3F0 = 1008
strh r0, [r1]           ; the asset
```

Mesh number 78 is object **77**, the question mark, and it is stored
beside asset **1008** in the two fields a placement uses for a mesh and
its page. Asset 1008 is a raw 128 × 128 page that §8cr had tried on the
props and found to be nonsense there.

Worn on object 77 it is not nonsense: the page's curled drawing is the
face of the mark, and its rim runs along the mesh's own outline, front and
back. Worn from assets 936, 939, 932, 744 and 938 the same mesh shows
pieces of a clock tower, a lion, a van. One pairing read from code, five
controls by render.

The routine is a car menu's. It reads the entry's car from an 18-byte
order at `rom:0x78BEDC`, calls `0x0812B734` on it, and takes this branch
when that returns 1 **and** the entry's byte in a second 18-byte table at
`rom:0x78BEEE` is zero; otherwise it names a car. ~~What `0x0812B734` tests
was not read: "a car that is not available yet" fits, and is a reading.~~
Read in §8di: a lock per car, opened by the save's car progress; and the
mark is seen there in the running game.

### The traffic pairing is stored, for seven of eight

`rom:0x78C210` holds `(asset, mesh number)` halfword pairs:

| Asset | 744 | 745 | 746 | 747 | 748 | 749 | 750 |
|---|---|---|---|---|---|---|---|
| Mesh number | 30 | 31 | 32 | 33 | 34 | 35 | 36 |
| Object | 29 | 30 | 31 | 32 | 33 | 34 | 35 |

The spawner at `0x08119B22` loads the table's address from `rom:0x119B60`,
indexes it with a kind, and writes the asset to `+0x48`, the mesh number
to `+0x36`, the kind to `+0x7C` and **512** to the size field `+0x70`. The
kind is drawn below a count held at `0x030063AC`, and the only instruction
that sets it, at `0x08119320`, sets the constant **7**.

So §8cr's "in order, with a control" pairing was right, and for objects
29 to 35 it is now read from the cartridge rather than seen in a render.
The **eighth** vehicle is not there: the halfwords after the seventh pair
are `16, 0`, the count is 7, and object 36 with asset 751 remains a
pairing by order and render only.

### The walker: what a mesh number and a size field do

The renderer walks the entity records in ARM code at `0x0814AAE4` (the
record is index × 164 from the context's `+0x3C`). Read once, it answers
three questions earlier sections measured or left open. With `depth` the
entity's distance along the view axis in raw units, and `flags` its
`+0x0A`:

1. **Flag 2 zeroes the depth** used for the two choices below (not the one
   used to project). Every landmark and every sprite placement in the
   cartridge carries it; the 96 mesh-number-1 records and the 32 type-0
   records do not.
2. **Mesh number 0, or a depth over `0x1000`, is a sprite.** A record that
   names a mesh and is further than that is drawn from the **next**
   directory record (`addeq r4, r4, #0x24`), unless flag `0x40` is set, in
   which case it stays a mesh.
3. **Otherwise a mesh, and from depth `0x200` on it is mesh number + 1**
   (`cmp ip, #0x200` / `addge r5, r5, #1`). The object drawn is the number
   minus one. This is the car's hi/lo pair of §6, found there by collapsing
   vertices, as code: the low-detail mesh is the next object and it takes
   over at 512 raw units.
4. **`+0x64` is a second object**, 0-based, drawn with the first from the
   next ~~texture slot~~ **transform** (`+0x88` plus one — a 48-byte entry
   of rotation and translation, not a texture: §8dr; the page is the
   record's own); negative, it is drawn before it.
   A car set-up routine stores `n + 42` there (`0x08103FF8`, through a
   pointer to `+0x64`), which is spoiler *n* as §8cr named them.
5. **A sprite's card** is `field × width >> 9` raw units each side of the
   position and `2 × (field × height >> 9)` tall, `field` being the
   **signed** halfword at `+0x70` and the sizes the directory record's
   `+0x0C` and `+0x0E`.
6. **The mesh branch never reads `+0x70`.**

Under flag `0x10` the column at `+0x36` is not a mesh number at all: the
walker hands it to the sector drawer `0x0814B150` as a **sector**. That is
what the values up to 526 on types 4 and 12 are.

### Two measurements, now read

Point 5 is §8cx's law. A texel of `field / 256` raw units is what a card
of `field × size / 256` means, and the code's own numbers are:

| Case | Field | Page | Card by the code | Measured in §8cx |
|---|---|---|---|---|
| Lamp | 1200 | 64 × 128 | 300 × **600** | 598.2 ± 4.8, 604.3 ± 4.3 |
| Lamp | 512 | 64 × 128 | 128 × **256** | 252.5 ± 4.6 |
| Lamp | 2400 | 64 × 128 | 600 × **1200** | 1150.1 ± 32.0 |
| Asset 1005 | 1200 | 128 × 128 | 600 × **600** | 597.3 ± 6.7 |
| Asset 998 | 1200 | 64 × 64 | 300 × **300** | 305.3 ± 3.9 |

Six measurements within two of their own formal errors of a law they were
not fitted to. The shift floors each half, so a card is an even number of
raw units: 1199 for 1200 gives 598, which is the one row §8cy saw move.

Point 6 is §8cy's negative, and point 2 bounds it: a mesh's size field is
used after all, when the mesh is far enough to be drawn as a sprite and
carries no flag 2. That is what the field is doing on a car's record.

### Four objects nothing names

No store above can write 29, 64, 67 or 77, the mesh numbers of objects
**28, 63, 66 and 76**. No placement does either: over the 876 records,
those whose `+0x36` is a mesh number hold 0, 1, 63, 65, 66, 68 — and 90
and 91 on types 16, 42 and 45, past the bank's 78 objects, which is not
understood. The walker's rule 3 cannot reach them from a number that is
named: 63 follows the clock tower and 66 the lion, but landmarks carry
flag 2 and never take the next object.

So there is no record to send the demo to and no candidate to fill. The
four are exported bare, with this as the reason.

The same census says something §8cr did not: **object 36 and the six
props, 37 to 42, are named by nothing either.** They are textured — by
order and by inspection — and the lamps the tracks actually place are
sprites (asset 1001, 121 times), not these meshes. ~~Their pages may be
right and the objects unused; nothing read here decides.~~
**Batch 702:** the objects are unused. The sources write an entity's `mesh` from the car and
opponent tables, the traffic's table of seven, the spoilers, the question mark and the tracks'
lists, and none of these gives 36 to 42 (`src/game/traffic.c`, `car_dress.c`, `car_repaint.c`,
`garage.c`, `track_sectors.c`, `asm/race_set_up_cars.s`; names in `include/model_numbers.h`).

### What was exported

`export_world_objects.py` now writes **19** textured GLB: object 77 joins
them, wearing asset 1008. Each pairing's basis in the manifest says which
of the routes it rests on, and seven traffic vehicles moved from "by
render" to "read from the cartridge".

### What it corrects

- ~~Objects 28, 63, 66, 76 and 77 are named and left untextured~~ (§8cr):
  77 wears asset 1008.
- ~~The traffic pairing is established by render, not by a table: nothing
  has been found that stores it~~ (§8cr): `rom:0x78C210` stores seven of
  the eight.
- ~~The law is read off six measurements, not out of the code that
  computes it~~ (§8cx): it is read, above.
- ~~A use of the field on a mesh off screen or later is not excluded~~
  (§8cy): the walker uses it when the mesh is drawn as a sprite, far away;
  a use outside the walker is still not excluded.

### Limits

A static reading of one ROM. ~~**Nothing in this section was seen in the
running game**~~ — rules 1 to 3 and the card's law were seen since, on a forced record
(§8da): the question mark was not put on screen, and the pass mark
set for this step — a page whose fill changes exactly the mesh's
silhouette — was not the instrument used. The store scan covers one Thumb
instruction form in one address range. A store through a computed pointer
(`adds rX, #0x36` then `strh`) was searched for in `0x0F0000..0x150000`
and found once, at `rom:0x137DE4`, where the register already holds
`+0x46` and the store goes to `+0x7C`; a pointer built any other way, as
the spoiler's is, would not show, nor would a block copy of a record, and
code outside the range was not scanned. "Named by nothing" is bounded by that
and is not a claim that the game never draws the object. ~~Whether the
traffic records carry flag 2, and so whether rule 3 gives a traffic
vehicle its neighbour's mesh at 512 units, was not read.~~ They do, by a constant
the spawner stores, and so it does not (§8db). The count of 18
opponents comes from the table's own run of assets 752 to 769, not from a
bound in code. ~~The values 90 and 91 are unexplained.~~ They mark traffic spawn
points, records the walker never draws (§8db); ~~what tells 90 from 91 is still not known~~
no code reads the number (§8db). Rules 1 to 6 are read
from the instructions listed in `read_mesh_namers.py`'s `WALKER`, not from
the whole function: the frame step added to the asset from `+0x44` and
`+0x46`, and the substitution a far sprite without storage flag `0x10`
gets, are in the same code and ~~are not written up here~~ are written up in §8da,
read and not seen.

## 8da. The far rule on screen: forced on one record, exact to a unit; fourteen pictures named

§8cz read the entity walker and saw none of its rules run. The step set
after it was to put the second one on screen: *a record with a mesh,
further than `0x1000` and without flag `0x40`, is drawn as a sprite from
the directory record after its own*. It ran, the thresholds are now
measured to one raw unit, and the reading of §8cz holds. What changed is
what the rule is **for**: in a race it never fires, and the record it
points at is meaningful for only one family of cars.
`scripts/probe_far_rule.py` (EXP-0010) makes every run below.

### What the live records carry

The walker decides from the record in RAM, not from the cartridge's
placement, so the records were read first — the context is at IWRAM
`0x030000C0` (§8am), its `+0x3C` the entity records, 164 bytes each.

| Record | Where | `+0x0A` | Type | Mesh number | Asset | `+0x70` |
|---|---|---|---|---|---|---|
| 0, the player | attract race | `0x29` | 41 | 5 | 6 | 1600 |
| 1 to 3, opponents | attract race | **`0x00`** | 43 | 23, 25, 69 | 761, 762, 763 | 1600 |
| 0, the player | drag race | `0x09` | 0 | 1 | 2 | 1600 |
| 1, the opponent | drag race | **`0x22`** | 41 | 71 | 764 | 1600 |
| 2 and 3, idle | drag race | `0x00` | 14 | 1 | 2 | 1200 |

Flag `0x04` comes and goes on top of these: the walker sets it on a record
that passes its depth and height tests (`orr r2, r2, #4` at `0x0814ACA8`).
The race is `MAIN STREET DRAG 1`, started and not driven. The opponent's
row and the attract opponents' rows are in the tool's report; the other
three were read once in the runs behind this section.

**The race opponent carries flag `0x02`.** §8cz's rule 1 zeroes the depth
used to choose under that flag, so the opponent is the high-detail mesh at
every distance: neither the low-detail mesh nor the far card can be reached.
The attract race's opponents carry no flag.

### The game as shipped does not draw the card

The record after the race opponent's atlas is asset 765. Filling its 12,800
bytes with one palette index in a patched copy changes **0 of 700 frames**
of the standing race, while the opponent drives from 350 to past 13,000 raw
units and is flagged drawn as deep as 9,994. Held at six depths either side
of the thresholds (below), still with its flag: 0 of 156 frames.

The attract race is the other candidate, since its opponents carry no flag.
In 2,400 frames the three of them are between `0x1000` and the far clip in
435 opponent-frames, and in **none** of those would a card reach a screen
column: they are behind or beside the camera. Filling asset 764 — the
record after the third opponent's atlas, and nobody's own page — in two
runs that follow the same path changes 0 of 2,400 frames.

### Forced: the thresholds, to one raw unit

One halfword of RAM is rewritten **once**: flag `0x02` cleared on the race
opponent's record. The game does not set it again. The run is then made
twice, asset 765 filled with index 1 and with index 2; a pixel that differs
between the two is the card.

During the countdown nothing moves, so the record's `+0x0C` and `+0x14` are
written each frame to stand it at a chosen depth, 16 frames a depth. The
depth is the walker's own — `(m[+0x08] × dx + m[+0x20] × dz) >> 14` over the
camera block at the context's `+0x54` — and the last 8 frames of each hold
are counted:

| Held at | Frames with a card | Pixels | Box on screen | Box by the arithmetic |
|---|---|---|---|---|
| 511 | 0 of 8 | — | — | — |
| 512 | 0 of 8 | — | — | — |
| **4096** | **0 of 8** | — | — | — |
| **4097** | **8 of 8** | 704 | 156..187 × 61..82 | 157..187 × 61..83 |
| **9999** | **8 of 8** | 140 | 166..179 × 71..80 | 166..178 × 71..81 |
| **10000** | **0 of 8** | — | — | — |

So a mesh becomes the card **past** 4,096 (`cmp ip, #0x1000` / `ble`), and
nothing is drawn **past** 9,999 (`cmp ip, r3` / `bhi`, with `r3` built as
`0x2700 + 0xF`). The 704 pixels are the whole box, 32 by 22.

The low-detail mesh is read the same way, by comparing the run with the
flag cleared against the run with it intact — the only difference between
them, until they first differ, is what the flag chooses. They are identical
for the 60 frames before the holds and the **16 of 16** at 511, and differ
on **14 of 16** at 512, in a box of 42 by 27 pixels where the car stands
(151..192 × 97..123). §8cz's rule 3, `cmp ip, #0x200` / `addge`, to the
unit. After that first difference the two runs are no longer frame-locked,
so the later holds are not read this way.

### The card is the next record, sized by the car's own field

The card at 4,097 and at 9,999 is where the walker's arithmetic puts it, to
a pixel: the reciprocal of the depth times the view's scale (150, at the
view block's `+0x1C`) shifted right 8 is the zoom; the card is the centre
plus `zoom × (side ∓ (field × width >> 9)) >> 16` across and from
`zoom × (height − 2 × (field × height >> 9)) >> 16` down to the foot. With
the opponent's field of 1600 and record 765's 128 × 100 that is a card **800
raw units wide and 624 tall** — eight car-widths. The box drawn has the
arithmetic's height row for row, and is **two pixels wider** than the edges
the walker hands the blitter, at both depths and for both record sizes
below; that is the blitter's doing and was not read. The third tile of
`experiments/EXP-0010/far_card.png` shows what is on it when nothing is
filled: **the next opponent's atlas**, whole.

### A car that moves reads its threshold one tick late

With the flag cleared and nothing held, the opponent drives away by itself.
The card is on screen over 55 game ticks; the last logged depth without it
is 4,172, the first with it 4,266, the last with it 10,041 and the next
without it 10,159. Both ends are one tick late — the frame shown was drawn
before the record moved again — and the count agrees: exactly 55 ticks have
a logged depth between 4,096 and 9,999. Consistent with the thresholds
above, and by itself unable to place them closer than a tick, which is 94
to 118 raw units here. The holds are what place them.

### The far clip is the length of a table

The instruction after the clip test loads `0x0875B738` and indexes it by
depth. It is a table of **10,000 reciprocals**, `2**24 // (depth + 1)`,
every one of which was compared. 9,999 is its last index.

### What "the record after" is: fourteen far pictures, and a rule opponents must not reach

The directory holds 18 car-table atlases. For the first **14** the record
after the atlas is a **16 × 16** picture — assets 3, 5, … 21 and 203, 205,
207, 209, the only 16 × 16 records there are — and it shows a car from
behind: roof, two lamps, a plate. With the field every car record carries,
1600, the walker makes it `1600 × 16 >> 9` = 50 either side: **a card 100
raw units wide and 100 tall**, where the 36 car meshes are 87 to 114 wide
(§8cw). The rule, the directory's order and the field were made for each
other, and that is the role of fourteen assets nothing else names.
`extract_assets.py` now lists it in the manifest, as a referrer.

They are LZSS streams, so the walker cannot draw one from the bank. It does
not try: a record with flag `0x08` — both player records carry it — takes
its pixels from the pointer at `+0x84`, and beyond `0x1000` from that
pointer **plus the atlas's width times its height** (`mlagt` at
`0x0814AD00`, over the record before the one drawn). This was seen, forced:
the opponent was lent the player's pointer, asset and flag `0x08`, and the
256 bytes at pointer + 51,200 filled with two indices in turn. Held at
4,097 the difference is a box 170..175 × 80..82 against 170..174 × 80..83 by
the arithmetic for a 16 × 16 record; at 9,999, 170..173 × 79..80 against
171..173 × 79..81; nothing at 4,096 or 10,000. **Before the fill those 256
bytes are all zero**: in this single-player race nothing has staged a far
picture after the player's atlas.

Opponent atlases are stored back to back — 752 to 769, each 128 × 100 and
raw — so for them the record after is a neighbour's atlas and the card is
the 800 × 624 one above. That is what flag `0x02` prevents. The four
car-table atlases past the fourteen, 940 to 943, are followed by another
atlas or by an 85 × 37 page, not by a picture.

### Also in the same code, read and not seen

- The frame step: `+0x46` plus the high byte of `+0x44` is added to the
  record index, in records. Both were zero on every record read.
- A record with **no** mesh number, from depth `0x1000` on, whose page lacks
  storage flag `0x10`, is drawn from the next record at a quarter of the
  width and height (`0x0814ADC8` to `0x0814AE00`). The ten street-furniture
  pages carry `0x10`, so no placed lamp takes it.

### Corrections

- ~~Nothing in this section was seen in the running game~~ (§8cz, limits):
  rules 1 to 3 and the card's size law are now seen, on a forced record.
  The question mark is still not.
- §8cz's rule 3 was read as "the car's hi/lo pair". In the race observed
  the opponent is the **high** mesh at every distance, because of flag
  `0x02`; the low one was seen only with the flag cleared.
- The step's own wording — "a car further than `0x1000` is drawn from the
  asset after its atlas" — is true of the instruction and false of the race:
  no car in the standing race or the attract race was drawn that way.
- §8cz and `read_mesh_namers.py` give the walker's address as `0x0814AAE4`. That is
  the first instruction of its loop body, where the record's address is formed; the
  function is entered at `0x0814AA98` (the address §8am's call graph lists), and its
  loop follows the halfword at the record's `+0x04` until `0xFFFF`.

### Limits

One ROM, in one emulator (mGBA's libretro core), not a console. One race,
one opponent, and the thresholds are measured on a record **the game never
leaves in that state during that race** — one flag bit cleared by hand.
Clearing it is not invisible to the game: the forced run's opponent is a
raw unit off the natural one's path within 150 frames, either because
something else reads the flag or because drawing differently shifted the
frame pacing; the two-fill comparison does not depend on which. What sets
flag `0x02`, and whether every race gives it to every opponent, was not
read: one drag event was observed, no circuit and ~~no traffic~~ — the event has
traffic, and a standing player never comes within reach of a spawn point (§8db). The fourteen
pictures were **not** seen on screen from the cartridge's own data — the
bytes a far player would be drawn from were zero — so their role rests on
the instruction, the directory's order, the picture and the size
arithmetic; ~~where the game stages them, link play being the obvious
candidate, is not known~~ the car set-up stages none: its block is exactly
the atlas, and the fourteen are one picture (§8de). Their colours are not resolved: the manifest's
PNGs are the stored indices. Flags ~~`0x01`,~~ `0x08` beyond the pixel source,
and `0x20` are not decoded; `0x01` was read in §8db, not seen. The player's and the idle slots' rows of the
first table come from runs made while building the tool, not from its
report.

## 8db. A race with traffic, read alive: flag 2 is the spawner's constant, and 90 and 91 are spawn points

§8da left three things unread: whether traffic records carry flag `0x02`,
which kinds are spawned, and what the records with mesh numbers 90 and 91
are while a race runs. All three are answered, from the live records of a
driven race and from the routines those records pointed at.
`scripts/probe_traffic_records.py` (EXP-0011) makes every run below; its
`--static` half needs no emulator.

### The race, and why it has to be driven

`MAIN STREET DRAG 1` — the event §8da stood still in — **asks for traffic**:
its event record's level is 1, and the packed race byte at the game
context's `+0x4E` reads 81 on all 1,769 frames of the race (bits 6 and 7:
level 1). §8da saw no vehicle because the player never moved. So did a run
here that held the accelerator and took no gear: 0 traffic records in the
whole race. With a gear taken whenever the rev gauge is up, the first
vehicle appears at frame 411.

Every frame, all 63 records of the entity array (the renderer context's
`+0x3C`, 164 bytes each; the count is the sum of the two halfwords at its
`+0xF8` that the type dispatch adds) are read. Nothing is written to RAM and the
cartridge image is not patched. Two races, with 1023 and with 100 points
planted in the profile — the header seeds the race, so they differ.

### What the records are

One race, 1,769 frames, by type, flags (without the walker's drawn bit),
mesh number and asset:

| Type | Flags | Mesh number | Asset | Records | What |
|---|---|---|---|---|---|
| 0 | `0x09` | 1 | 2 | 0 | the player |
| 41 | `0x22` | 71 | 764 | 1 | the opponent |
| 14 | `0x00` | 1 | 2 | 2, 3 | idle car slots |
| 4 | `0x12` | 434, 437, 438 | 811 | 6 to 8 | sector records (flag `0x10`) |
| 45 | `0x00` | 91 | 811 | 9 to 12 | **spawn points** |
| 42 | `0x00` | 91 | 811 | 13 to 17 | **spawn points** |
| 16 | `0x00` | 0 | 811 | 18 | not read |
| 40 | `0x02` | 65 | 937 | 19 | a landmark |
| 40 | `0x02` | 0 | 1000, 1001, 1006 | 20 to 30 | sprites |
| 54 | `0x02` | 30 to 36 | 744 to 750 | 31 to 34, 44 | **traffic** |

The second race has another opponent — mesh number 23, asset 761 — and it
carries `0x22` too.

### Traffic carries flag 2, because the spawner writes the constant

Over the two races a traffic record was read **7,141** times (4,062 and
3,079), and its flags were `0x02` every time — never `0x00`, never another
bit beside the drawn one.

It is not a property of the event. The spawner at `0x0811959C` has two
branches, and each stores the same four constants in the new record:

```
ldr  r0, =0xFFFF ; strh r0, [r6, #4]     ; no successor in a list
movs r0, #7      ; strh r0, [r6, #8]
movs r0, #2      ; strh r0, [r6, #0xa]   ; the flags
movs r0, #0x36   ; strh r0, [r1]         ; r1 = record + 0x4E: type 54
```

at `0x081198A4` to `0x081198E0` and at `0x081199CE` to `0x08119A52`. So
**every traffic vehicle, on every track and at every level, is born with
flags = 2**, and nothing else sets them at birth.

What the flag buys is now plain. Without it, §8cz's rules 2 and 3 would
give a vehicle past 512 raw units **the mesh after its own** and, past
4,096, a card from **the record after its atlas**. For a car out of the car
table those are its low-detail mesh and its far picture. For traffic the
bank holds one mesh a vehicle and the directory one atlas a vehicle, back
to back: the ambulance would turn into the bus at 512 units and into a
card of the bus's atlas at 4,096. Flag 2 is what keeps a family with no
low-detail twin out of both rules — the same reason §8da found for the
opponents' atlases.

### All seven kinds, and no eighth

| Kind | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|
| Mesh number | 30 | 31 | 32 | 33 | 34 | 35 | 36 |
| Asset | 744 | 745 | 746 | 747 | 748 | 749 | 750 |
| Record-frames, 1023 points | 1,436 | 587 | 484 | — | 789 | 766 | — |
| Record-frames, 100 points | 537 | 539 | — | 697 | 761 | — | 545 |

Each race shows five kinds; the two together show **all seven of §8cz's
table**, each with the mesh number and the asset the table pairs, and the
size field 512. Mesh number 37 — object 36, asset 751 — was spawned in
neither, as the count of 7 at `0x030063AC` (read as 7 on every frame of
both races once the traffic is set up, 25 frames in) says it cannot be. Object 36 stays a vehicle the bank holds
and this spawner never draws.

### Mesh numbers 90 and 91 are traffic spawn points

A record's type indexes a table of ~~65~~ 57 routines at `rom:0x786D48`
(the eight after them are the views': `sViewRoutines`, NFSU2 batch 595)
(`ldrh r0, [record + 0x4E]` / `lsls r0, #2` / `add r0, table` /
`ldr r2, [r0]` at `0x080FF124`). Three entries are thunks to two routines
that are the same code but for one constant:

| Type | Routine | Third argument to the spawner |
|---|---|---|
| 42 | `0x081194CC` | 2 |
| 45, 46 | `0x081193FC` | 0 |

Read once, either routine:

1. on its first call sets itself up and stores **`0xFF` in its own
   texture slot**, `+0x88` (a **transform** slot: §8dr);
2. returns at once if the traffic cap at `0x030063B0` is zero, or if the
   live count at `0x03006390` has reached it;
3. takes the player's record (index at `0x030059C4`), and the squared
   distance to it in units of 256 raw units; if that is below the reach
   at `0x030063A8` it counts its timer at `+0xA0` down, and at zero
   **calls the spawner with itself as the source**, then reloads the
   timer from `0x030063B4`.

The spawner puts the vehicle on **the first node of the path the source
names at `+0x72`** (`ldr r0, [node]` / `lsls r0, #8` / `str r0,
[record + 0x0C]`, and the same for z), not on the source's own position,
and copies the path number into the vehicle. Seen: **16 spawns in the two
races, 16 on the first node of their path to the unit, 16 on a path that
exactly one type-42 or type-45 record of the track names**, and the
vehicle's `+0x9E` holding 2 when that record is a 42 and 0 when it is a
45, every time.

So the records with mesh numbers 90 and 91 are not drawn objects at all.
Over the cartridge's 32 placement tables:

| | Count |
|---|---|
| Records of type 42 or 45 | **168** (42 and 126) |
| … with mesh number 90 | 22 |
| … with mesh number 91 | 146 |
| … with a mesh number inside the bank | 0 |
| Other records numbered past the bank | 8 (seven of type 16, one of type 4, all 91) |
| Type 46 | none placed |
| Tracks with no spawn point | groups 28 to 31 |

Why the number is never drawn: the walker's mesh branch begins
`ldrb r3, [r7, #0x88]` / `cmp r3, #0xff` / `beq` at `0x0814AE58` — **a
mesh record whose texture slot is `0xFF` is skipped** (the slot names a transform, §8dr) — and ~~the routine
above keeps the slot at `0xFF`~~ a spawn point is never given another (§8dc: the
store is in a set-up drawn types share). In the two races the nine spawn points of
this track were read 29,097 times: the slot was `0xFF` on all but the
first 29 frames of each race, before set-up, and the walker's drawn bit
was set on **none**.

### The levels

The set-up at `0x08119284` copies one row of a table at `rom:0x78C190`,
four rows of eight words, chosen by the level at `0x03000078`:

| Level | Cap | Reach² | Timer reload | Unread |
|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0, 0, 0, 0, 0 |
| 1 | 4 | 1300 | 80 | 40, 200000, 1, 80, 120000 |
| 2 | 6 | 1300 | 50 | 60, 200000, 1, 200, 120000 |
| 3 | 8 | 1300 | 30 | 40, 200000, 1, 400, 120000 |

In the race the cap read 4 and the live count never passed 4; the reach
read **2600**, twice the table's — the set-up doubles it when
`0x0810EDA0` returns non-zero, which was not read. A reach² of 2600 is 51
units of 256, about 13,050 raw units between the player and the spawn
point — which is why a car that crawls meets nothing.

### Also in the walker, read and not seen

- **Flag `0x01`** chooses the horizontal window a record is clipped to.
  Set, the walker takes the view's own bounds (the context's `+0x58` and
  `+0x5A`); clear, the two halfwords its caller handed it (`0x0814AAF8` to
  `0x0814AB5C`). The player's record carries it. §8da listed the flag as
  not decoded.
- Flag `0x10` records go to their own routine (`0x0814B150`) under a far
  limit of 13,999, not 9,999.

### Corrections

- §8da, limits: "one drag event was observed, no circuit and ~~no
  traffic~~". The event has traffic, level 1; the standing player was
  never within reach of a spawn point, so none appeared.
- §8cz, limits: ~~"Whether the traffic records carry flag 2 … was not
  read"~~ and ~~"The values 90 and 91 are unexplained"~~ — both read here.
- §8cz's comment in `read_mesh_namers.py` that types 16, 42 and 45 carry
  90 and 91 "not understood" now holds for type 16 and one type-4 record
  only.

### Limits

One ROM, in one emulator (mGBA's libretro core), not a console. **One
event on one track**, twice; no circuit was driven, and levels 2 and 3
were read from the table, not raced. The routines were read at the
instructions `probe_traffic_records.py` pins, not as whole functions: the
spawner's branch for a moving player (third argument 1, called from
`0x08119380`) was not followed, and none of the 16 spawns seen came from
it. ~~**What 90 and 91 tell apart is not known**:~~
**Batch 702:** nothing in the game: the record's type decides, never its number
(`Traffic_RunSpawnPoint` and `Traffic_RunSpawnPointAhead`, `src/game/traffic.c`). What the authors
meant is lost ([STATUS](../STATUS.md#open-questions), "What the cartridge cannot tell"):
neither spawn-point
routine, nor their set-up at `0x08133648`, nor the spawner reads `+0x36`
of a spawn point; the two numbers do not follow the type (both types
carry both). ~~The eight other records numbered past the bank — type 16 and
one type 4 — were not read.~~ Type 16 is a proximity trigger and none of the eight
is ever drawn (§8dc). That the drawn bit was never set on a spawn
point says the walker never got one through its window test; whether it
was ever handed one was not read, and the instruction that clears the bit
was not found, so a count of "marked drawn" is what the walker left at
the end of a frame, no more. Five words of each level are unnamed. Type
52, the 24 records the vehicles are allocated among, was not read.

## 8dc. Every track, read alive: no record ever names the eleven objects, and why the list is closed

§8cz left eleven objects of the bank named by no placement and by no store
it found: **28, 36, 37 to 42, 63, 66 and 76** — mesh numbers 29, 37 to 43,
64, 67 and 77. §8db then showed a family, traffic, whose records exist
only at run time. So the step was: is one of those eleven numbers ever in
a live record, on any track? **No** (counted here on the mesh number
alone; §8dd reads the second object as well, and the answer holds) —
over all 32 track groups, in a real
race and in the attract race, 80,339 frames. And the reason the answer is
more than "not seen" is in the code: the list of what can build a record
at run time is closed, and has four entries.
`scripts/probe_traffic_records.py --tracks` (EXP-0012) makes the runs.

### The array is the track's placements, then a pool of 32

The renderer context's `+0xF8` and `+0xFA` are two halfwords the type
dispatch adds to get the number of records (§8db). They are **the number
of placements the track has, and the size of a pool**. On every one of the
32 groups, in both races, the first read exactly the group's placement
count in the cartridge (11 to 47) and the second read **32**.

The routine that hands out a free record, `0x080FEFC8`, walks only the
pool:

```
ldrh r2, [context + 0xF8] ; r2 = entities + r2 * 164   ; first pool record
ldrh r0, [context + 0xFA]                               ; how many
loop:  ldrh r1, [r2, #8] ; tst bit 0 ; free -> return [r2] (its own number)
       adds r2, #164
```

It is called from **four** places in the whole code area — every Thumb
`bl` below the asset bank at `rom:0x1F51A4` decoded — and no pointer to it
is stored anywhere in the image, so it is not called through a table:

| Call | What the caller stores at `+0x36` of the record it gets |
|---|---|
| `0x081195AE` | the traffic table's mesh number — the spawner of §8db |
| `0x0812D864` | zero (`0x0812D89A`) |
| `0x0812F6EA` | zero (`0x0812F72A`); and type 51 |
| `0x0812F9B8` | zero (`0x0812F9FE`) |

So a record that names a mesh is one of three things: **a placement**; **a
placed slot rewritten** — which is how cars arrive, and whose stores §8cz
listed; or **a traffic vehicle**. Nothing else can be built.

### The runs: a real race sent to each track, and the attract race

The attract race was the obvious vehicle and is a poor one alone: its
traffic cap reads **0** on every frame, so nothing is ever spawned there.
The career's drag event — the one race reachable by a scripted menu walk —
was therefore **sent** to each group, as `probe_landmark_scale.py` sends
the attract race: the event's own group (0) in the gate directory at
`rom:0x7867C4` takes the other group's five pointers, and its scene's
record in the scene table the other scene's. The car is driven the same
blind way, accelerator and gears. It does not need to drive well: the
placements are loaded either way, and traffic is on (cap 4).

A frame is counted only when the word at `0x030000F8` is the intended
group's first directory pointer. That discards a menu's own world — 33
records under a pointer no group has, on the first 7 frames of a race.

| | Real race | Attract race |
|---|---|---|
| Groups with records | 32 of 32 | 32 of 32 |
| Frames counted | 41,939 | 38,400 |
| Fewest in a group | 294 | 1,200 |
| Groups under 1,000 frames | 9, 11, 13, 28, 30 | none |
| Array = placements + 32 | all 32 | all 32 |
| Groups where traffic spawned | 17 | 0 |
| Spawns | 101 | 0 |

The five short races are ones the game ended early and left for another
world; their frames after that are not counted.

### What was live

| Mesh numbers | Where from | Real race | Attract race |
|---|---|---|---|
| 0, 1, 63, 65, 66, 68, 90, 91 | the placements — the whole column of the cartridge | all eight | all but 1 |
| 71 | a placed slot rewritten: the opponent (type 41, asset 764) | 32 groups | — |
| 5; 23, 25, 69 | placed slots rewritten: the attract race's car (type 41) and its three opponents (type 43) | — | 32 groups |
| 30 to 36 | the pool: traffic (type 54, assets 744 to 750) | 17 groups | — |
| **29, 37 to 43, 64, 67, 77** | — | **never** | **never** |

Every class of type, mesh number and asset that was live and is not in its
track's placement table is in that table's rows 2 to 4, and there are no
others: in the real race type 14 (the idle car slots, records 2 and 3) and
type 41 (record 1), then the seven traffic classes, all at record numbers
past the placements; in the attract race types 41 and 43 on records 0 to
3. Conversely every placed class was live in the real race; in the attract
race the two car-slot classes are not, having been rewritten on every
frame counted.

Traffic was read 61,250 times in the real races, with flags `0x02` every
time, all seven kinds, never more than 4 at once: §8db's findings, on 17
tracks instead of one.

### The per-group table

| Group | Scene | Placed | Race frames | Spawns | Attract frames | Mesh numbers live |
|---|---|---|---|---|---|---|
| 0 | 0 | 31 | 1,490 | 8 | 1,200 | 0, 1, 5, 23, 25, 30, 31, 32, 34, 35, 65, 69, 71, 91 |
| 1 | 0 | 31 | 1,490 | 0 | 1,200 | 0, 1, 5, 23, 25, 65, 69, 71, 91 |
| 2 | 1 | 27 | 1,491 | 0 | 1,200 | 0, 1, 5, 23, 25, 69, 71, 91 |
| 3 | 1 | 24 | 1,491 | 0 | 1,200 | 0, 1, 5, 23, 25, 69, 71, 91 |
| 4 | 2 | 20 | 1,491 | 0 | 1,200 | 0, 1, 5, 23, 25, 69, 71, 91 |
| 5 | 2 | 20 | 1,491 | 0 | 1,200 | 0, 1, 5, 23, 25, 69, 71, 91 |
| 6 | 3 | 12 | 1,491 | 0 | 1,200 | 1, 5, 23, 25, 69, 71, 91 |
| 7 | 3 | 11 | 1,491 | 0 | 1,200 | 1, 5, 23, 25, 69, 71, 91 |
| 8 | 0 | 33 | 1,490 | 5 | 1,200 | 0, 1, 5, 23, 25, 30, 31, 33, 34, 36, 63, 66, 69, 71, 90, 91 |
| 9 | 0 | 33 | 294 | 1 | 1,200 | 0, 1, 5, 23, 25, 31, 63, 66, 69, 71, 90, 91 |
| 10 | 0 | 47 | 1,490 | 10 | 1,200 | 0, 1, 5, 23, 25, 31, 32, 34, 35, 68, 69, 71, 91 |
| 11 | 0 | 46 | 369 | 4 | 1,200 | 0, 1, 5, 23, 25, 31, 34, 68, 69, 71, 91 |
| 12 | 0 | 31 | 1,490 | 8 | 1,200 | 0, 1, 5, 23, 25, 30, 31, 65, 69, 71, 91 |
| 13 | 0 | 31 | 333 | 4 | 1,200 | 0, 1, 5, 23, 25, 31, 65, 69, 71, 91 |
| 14 | 1 | 27 | 1,491 | 8 | 1,200 | 0, 1, 5, 23, 25, 31, 34, 35, 69, 71, 90, 91 |
| 15 | 1 | 27 | 1,263 | 6 | 1,200 | 0, 1, 5, 23, 25, 30, 31, 33, 34, 36, 69, 71, 90, 91 |
| 16 | 1 | 29 | 1,491 | 6 | 1,200 | 0, 1, 5, 23, 25, 30, 31, 32, 33, 34, 36, 69, 71, 91 |
| 17 | 1 | 29 | 1,491 | 5 | 1,200 | 0, 1, 5, 23, 25, 30, 31, 33, 34, 36, 69, 71, 91 |
| 18 | 2 | 29 | 1,491 | 0 | 1,200 | 0, 1, 5, 23, 25, 69, 71, 90, 91 |
| 19 | 2 | 29 | 1,031 | 0 | 1,200 | 0, 1, 5, 23, 25, 69, 71, 90, 91 |
| 20 | 2 | 31 | 1,491 | 10 | 1,200 | 0, 1, 5, 23, 25, 31, 32, 34, 35, 69, 71, 91 |
| 21 | 2 | 31 | 1,491 | 10 | 1,200 | 0, 1, 5, 23, 25, 30, 31, 33, 34, 36, 69, 71, 91 |
| 22 | 2 | 28 | 1,491 | 4 | 1,200 | 0, 1, 5, 23, 25, 30, 31, 33, 34, 69, 71, 91 |
| 23 | 2 | 27 | 1,491 | 4 | 1,200 | 0, 1, 5, 23, 25, 31, 34, 69, 71, 91 |
| 24 | 3 | 29 | 1,491 | 4 | 1,200 | 0, 1, 5, 23, 25, 31, 34, 69, 71, 90, 91 |
| 25 | 3 | 29 | 1,491 | 4 | 1,200 | 0, 1, 5, 23, 25, 30, 31, 33, 34, 69, 71, 90, 91 |
| 26 | 3 | 25 | 1,491 | 0 | 1,200 | 0, 1, 5, 23, 25, 69, 71, 91 |
| 27 | 3 | 25 | 1,491 | 0 | 1,200 | 0, 1, 5, 23, 25, 69, 71, 91 |
| 28 | 0 | 16 | 991 | 0 | 1,200 | 1, 5, 23, 25, 69, 71 |
| 29 | 0 | 16 | 1,490 | 0 | 1,200 | 1, 5, 23, 25, 69, 71 |
| 30 | 1 | 26 | 389 | 0 | 1,200 | 0, 1, 5, 23, 25, 69, 71 |
| 31 | 1 | 26 | 1,491 | 0 | 1,200 | 0, 1, 5, 23, 25, 69, 71 |

### The records numbered past the bank are never drawn, on any track

§8db measured that on one track. Over the 32 groups, the records numbered
90 or 91 without the sector flag — types 42, 45, 16 and the one type-4
record — were read **443,058** times (231,858 and 211,200), and the
walker's drawn bit was set on **none**.

Type 16 was read as well. Its routine (`0x0812CED4`, entry 16 of the table
at `rom:0x786D48`) is a **proximity trigger**: when the player's record
comes within a squared distance of `0x7FFF` in units of 16 raw units —
about 2,900 raw units — it copies its own position, sector and record
number into words at `0x030060A0` to `0x030060BC` and sets the state word
at `0x030057A8` to 7 (`0x081004D8`). It draws nothing and spawns nothing.

### What this does to the eleven objects

Objects 28, 36, 37 to 42, 63, 66 and 76 are **not drawn in a race**, in the
sense now bounded twice: no placement of any track names them, no record
built at run time can (four allocations, three with mesh number 0, one
with 30 to 36), and no live record did. Six of them are props textured by
inspection (§8cr), one is the eighth traffic vehicle, and four stay bare.
What remains possible is narrow: a store to `+0x36` of a **placed** slot in
a form §8cz's scan does not match, executed in a mode not raced here.

### The world a menu loads: a thirty-third group, one placement

The 33 records left out above are not noise. The pointer RAM holds on
those frames, `0x086DF1B4`, is the first word of the five at
`rom:0x7867B0` — **the 20 bytes in front of group 0** of the gate
directory. It is a group like the others with three of its pointers
null: its header at `rom:0x6DEDE4` declares 3 sectors, 12 boundary edges
and **one placement**, and that placement is a car slot — type 4, flags
`0x02`, mesh number 1, asset 2 — with the pool of 32 after it. This is
the world the front end stands a car in. It was read from the
cartridge and seen loaded for 7 frames; ~~no menu was walked with the
census running, so what mesh numbers its slot and its pool take there
is not known~~ twelve menu walks later it holds a car and nothing else
(§8dd). The question mark of §8cz (mesh number 78, stored by a car
menu) is the one number known to be written in a menu.

### Corrections

- §8db said a spawn point's routine "keeps `0xFF`" in its texture slot.
  The store is in the set-up `0x08133648`, which **drawn** types call too
  (type 40, at `0x0812D3E8`); a drawn mesh is given a slot later, by code
  not read, and a spawn point never is. What was measured stands — the
  slot is `0xFF` on every frame after set-up — and "keeps" claimed a
  mechanism that was not read.
- §8db's limits listed "the seven type-16 records numbered 91" as unread:
  type 16 is the trigger above. What 91 means on it is as unknown as on a
  spawn point.
- §8db gave the count of records as "the sum of the two halfwords at
  `+0xF8`"; they are now named — placements and pool.

### Limits

One ROM, in one emulator. The real race is **one event type with one car
and one opponent**, sent to tracks it was not made for: the car drives
blind, five races end before 1,000 frames (294 at the least), and in 15
groups no traffic spawned, so "what a race builds" was exercised unevenly.
No circuit or drift event of the career was run, no link play, no race at
traffic levels 2 or 3. The closed list is closed for what was scanned:
calls by `bl` below `rom:0x1F51A4` and stored pointers; a record written
into a pool slot without the allocator, or a block copy from a table
other than the placements, would escape it, and the census is the only
check on that. The three zero stores are §8cz's reading of the register
stored; this tool checks the store's form, not the register's value. The
~~comparison rows of `track_census.json` were recomputed once from the saved
classes, without the emulator, after empty placements (types 28 and 29)
were left out of the placed classes~~ report now on disk is a full rerun's
(§8dd). What assigns a texture slot, ~~what
tells 90 from 91,~~
(90 and 91: §8db)
types 28, 29, 51 and 52, and the spawner's branch for a
moving player are still unread.

## 8dd. The menus' world, and the second object: twelve walks, cars and spoilers only

§8dc closed the races and left one place where a record could still name
one of the eleven objects no placement names: the front end's own world.
It has been read on every frame of twelve menu walks — **61,595 frames** —
and it holds a car and nothing else. On the way the census found a field
it had not been reading: the walker draws a **second object** for a
record, and §8dc's "no live record names them" had been counted on the
mesh number alone. The 64 races were run again with both fields read. The
conclusion stands, and is now stated for both.
`scripts/probe_traffic_records.py --menus` (EXP-0013) makes the walks.

### The world the menus keep loaded

The gate directory at `rom:0x7867C4` has a group in front of group 0, at
`rom:0x7867B0`: placements at `rom:0x6DF1B4`, header at `rom:0x6DEDE4`, the
other three pointers null. The header declares 3 sectors, 12 boundary
edges and **one placement**:

| Type | Flags | Mesh number | Asset | Size field |
|---|---|---|---|---|
| 4 | `0x02` | 1 | 2 | 256 |

From the first START after the attract race, RAM `0x030000F8` holds
`0x086DF1B4` and the context's two counts read **1 and 32**: that
placement, then the pool of §8dc. It stays loaded through every menu
reached; the only frames without it are the attract race each walk
starts in, the fades, where no world is loaded at all, and the race two
of the walks end in.

### What the slot becomes

On a screen that shows a car the slot is rewritten — type **0**, flags
`0x0A`, the car's mesh number and its atlas — exactly as a race rewrites
its placed car slots. For 23 frames at each load it is still the
placement, with the atlas already changed (type 4, mesh number 1).

| Walk | Screens crossed | Frames in the menus' world | The slot: mesh number / asset | Second object |
|---|---|---|---|---|
| `purchase` | new profile, name entry, car purchase, 20 cars along | 5,078 | 13 / 14 and 69 / 940 | — |
| `vinyls` | purchase, MAIN MENU, GARAGE, UPGRADE, VISUAL, VINYLS, 6 along | 5,496 | 13 / 14 | — |
| `paints` | the same down to PAINTS, 4 along | 4,986 | 13 / 14 | — |
| `aero0` to `aero2` | AERODYNAMICS: front bumper, rear bumper, side skirt, 6 designs each | 5,156, 5,326, 5,496 | 13 / 14 | — |
| `aero3` | AERODYNAMICS: **spoiler**, 6 designs | 5,666 | 13 / 14 | **43, 44, 45, 46, 47, 48** |
| `aero4`, `aero5` | AERODYNAMICS: hood scoop, roof scoop, 6 designs each | 5,836, 6,006 | 13 / 14 | — |
| `career-garage` | planted save: main menu, career, GARAGE | 4,770 | 1 / 2 | — |
| `career-event` | planted save: career, DRAG, the event list, event info | 5,028 | none | — |
| `quick-race` | planted save: quick race, its track list and options | 2,751 | none | — |

Over the twelve walks the slot's mesh numbers are **1, 13 and 69** — the
placement's own and two cars — and **no pool record names a model**, by
mesh number or as second object, on any frame. None of 29, 37 to 43, 64,
67 or 77 appears.

The purchase screen offers a new profile two cars and goes round them. Its
record shows two more pairings, mesh number 13 with asset 940 and 69 with
14, for 231 and 241 frames against 1,568 and 1,163: the mesh number and
the atlas are written on different frames of the change. They are
transients, not pairings.

### The second object: a spoiler is the car's `+0x64`

§8cz's rule 4 read it from the walker: `+0x64` is a second object, a
**0-based object index**, drawn with the first — before it when negative —
from the next ~~texture slot~~ transform (§8dr). It is now seen. On AERODYNAMICS > SPOILER the
mesh number stays 13 and the record's `+0x64` goes **43, 44, 45, 46, 47,
48** as the designs go by, about 170 frames each: objects 43 to 61 are the
bank's 19 spoilers, and a spoiler is drawn as its car's second
object. The other five part kinds — bumpers, skirt, scoops — change
neither field over six designs each: whatever previews them is not a
record's model.

In the attract race the car carries one too: `+0x64` reads 43 or −43 from
frame to frame, the sign being the walker's "draw it first".

### The races again, with both fields

§8dc's census is the same tool, and it read `+0x36` only. Run again in
full with `+0x64` read on every record:

| | Real race | Attract race |
|---|---|---|
| Frames counted | 41,939 | 38,400 |
| Mesh numbers of the eleven | none | none |
| Second objects seen | none | 43 |
| … among the eleven | none | none |

Every other figure of §8dc came back the same. The quick-race walk adds a
race nobody sent anywhere: group 12, 831 frames, three opponents (mesh
numbers 7, 11 and 13 on assets 755 to 757) and four traffic kinds in the
pool — and nothing else that names a model.

### What this leaves of the eleven

Objects 28, 36, 37 to 42, 63, 66 and 76 are named by no placement, cannot
be built in the pool, are in no live record of a race on any track by
either field, and are in no record of the menus' world over the twelve
walks. Nothing in the running game was seen to draw them. That is a bound,
not a proof of dead data: the screens below were not reached.

### Corrections

- §8dc: "no record ever names the eleven objects" was counted on the mesh
  number. The walker draws `+0x64` as well, and the census now reads it;
  the sentence holds for both. Its report was replaced by the rerun's.
- §8dc: the menus' world, "seen loaded for 7 frames; no menu was walked
  with the census running" — walked now, above.
- §8dc's limits said the comparison rows had been recomputed once from the
  saved classes. The rerun's report comes straight from the tool.

### Limits

One ROM, in one emulator. **Twelve walks, the ones this project already
had**: a new profile's purchase screen and its VISUAL menus on one car,
the career's garage and event menus on one planted save, the quick race's
lists. Not reached: the car menu that stores the question mark (§8cz —
it needs a profile for which `0x0812B734` returns 1), RIMS and the
performance menus, any link-play screen, the options, the credits. Six
designs a part were stepped through, so 13 of the 19 spoilers were not
seen as a second object. ~~Which instructions write `+0x64` was not scanned:
§8cz read one, in the car set-up, and a scan for the others was started
and dropped — the store's Thumb form is also the low half of many IWRAM
addresses in literal pools, and telling them apart was not done.~~ (Scanned
in §8dl, by following the register: ten stores, each read.) The
observer wraps `nfs_runtime.run_frames`; a walk that stepped the core any
other way would not be seen.

## 8de. The far picture in colour: one picture stored fourteen times, and nothing that stages it

The step was to colour the fourteen far pictures §8da named. There is
**one**. The fourteen directory records hold the same 112 bytes, and what
would tell one car's from another's is only its paint. It is exported in
colour, through the two ramps its car's atlas uses, in the race's palette
and in each of the cartridge's 48 paints. Reading how a car's pixels are
staged then answered a question §8da left open: **nothing stages a far
picture**, and neither of the walker's two far paths can show the one the
cartridge stores. `scripts/extract_assets.py` and
`scripts/build_car_texture.py --far` make the files.

### One stream, fourteen records

An asset's own bytes run from its offset to the next asset's — the bank
stores its images back to back. For the fourteen 16 × 16 records after the
first fourteen car atlases that is **112 bytes each, and the fourteen runs
are identical**:

| Asset | 3 | 5 | 7 | 9 | 11 | 13 | 15 |
|---|---|---|---|---|---|---|---|
| ROM offset | `0x1F85B0` | `0x1FB344` | `0x1FE194` | `0x20134C` | `0x204464` | `0x206CA8` | `0x209680` |

| Asset | 17 | 19 | 21 | 203 | 205 | 207 | 209 |
|---|---|---|---|---|---|---|---|
| ROM offset | `0x20C3BC` | `0x20F0AC` | `0x211AC8` | `0x2364C8` | `0x239010` | `0x23B938` | `0x23E6D4` |

Each begins `10 00 01 00`: an LZSS stream declaring 256 bytes.

### What it decodes to, and where it stops

The decoder (codec spec) has no length but the declared size. From the 112
bytes it produces **226** of the 256: rows 0 to 13 and two pixels of row
14. Then it is in the middle of a token and goes on reading — into the
next asset, the following car's atlas — for 3 to 14 bytes more. The last
**30 pixels** of each of the fourteen decoded images therefore come from
another asset's first bytes, and they are the only pixels in which the
fourteen differ, and the only ones holding values past `0x1F`.

The 226:

```
row  3   .  .  .  6  5  4  4  4  4  4  4  4  5  .  .  .
row  4   .  .  6  4  3 15 15 15 15 15 15 15  3  5  .  .
row  5   .  5  6  5  6  6  6  5  5  6  7  6  6  5  6  .
row  6   7  5 27 28 27  4  7  8  7  8  6 27 28 27  5  6
row  7   6  5  4  4  4  4  5  7  7  6  5  4  4  4  5  5
row  8   4  4  5  7  6  5  7 13 13  9  5  5  7  6  4  4
row  9   4  4  5  7  6  6  6  6  6  6  6  6  7  5  4  4
row 10   4  3  3  3  3  3  3  3  3  3  3  3  3  3  3  4
row 11   2  1  2  2  1  2  2  2  2  2  2  2  2  1  1  1
row 12   1  1  1  1  1  1  1  1  1  1  1  1  1  1  1  1
```

(`.` is 0; rows 0 to 2 and 13 are all 0.) Fourteen values: 0 to 9, 13 and
15 — a 4-bit shade — and 27 and 28 on six pixels of row 6. That is the
alphabet of a car atlas, shade plus ramp select, and the six pixels on the
second ramp sit where a car seen from behind has its lights.

### Every stream of the bank stops short

The texture spec (§3b.1) had noticed "a handful of bytes in the final row"
of seven atlases outside the ramp alphabet, and the vinyl export leaves a
final row out for the same reason. Measured over the whole directory:

| | |
|---|---|
| LZSS records | 824 |
| … whose decoding reads past their own bytes | **824** |
| Bytes read past, least and most | 1 and 19 |
| Pixels decoded from the next asset, least and most | 1 and 37 |

For the 18 car atlases, 256 × 200, that is 1 to 26 pixels at the end of row 199. For a
16 × 16 picture it is 30 of 256. The one stream whose native read was
traced (codec spec: `0x1FB3B4`, 11,746 bytes read) is asset 6, whose own
bytes are 11,744: the native routine reads the same two bytes too far.

### Colour

A car atlas is decoded and then passed through `0x08147E54`: a value up to
`0x0F` takes the first base, up to `0x1F` the second less 16, anything else
is left. With the bases of the captured race — `0xD0` and `0xC0` — the far
picture's own pixels land in palette entries 208 to 223 and on 203 and
204. A paint is fifteen shades loaded at entries 209 to 223
(`rom:0x1F2338`, 48 records), so the picture is drawn 49 times: in the
captured palette, then in each paint. It reads as a car from behind in
every one — a dark band where shade 15 is, the two lights, a lighter
skirt — and was **looked at**.

| File | What |
|---|---|
| `far_car.png` | 16 × 16, the captured race's palette; the 30 pixels the stream does not hold are transparent |
| `far_car_x8.png` | the same, enlarged eight times |
| `far_car_paints.png` | the captured palette, then the 48 paints in table order, seven a row |
| `far_car_manifest.json` | the fourteen assets, the 226, the indices, the limits |

`asset_directory_manifest.json` now gives every LZSS record its `stream`
— own bytes, bytes read, own pixels, pixels from what follows — and marks
the fourteen as one stream.

### Nothing stages it

§8da read the walker's far path for a record with flag `0x08`: pixels at
the pointer in `+0x84`, and past `0x1000` at that pointer **plus the
atlas's width times its height**. It found zeros there and asked where
the far picture is staged. The car set-up answers (`0x081035D8` to
`0x08103B50`):

```
r1 = directory + asset * 36            ; the car's atlas record
[sp+0x18] = [r1+0xC] * [r1+0xE]        ; width * height = 51,200
r0 = allocate([sp+0x18])               ; 0x08144CC8: bytes, rounded to words
[0x03006174] = r0                      ; what +0x84 is given
decode(bank + [r1+8], r0)              ; 0x0814752C: that record, nothing else
...
ramps(r0, [sp+0x18], base, 0xC0)       ; 0x08147E54, over the same count
```

The block is **exactly the atlas**. Nothing is decoded after it and the
ramps stop where it stops. The walker's `pointer + width × height` is the
first byte **past the allocation**: for a far car with its own pixels the
card is drawn from whatever the heap holds next. That is the zeros of §8da.

The other path — a record without flag `0x08`, the next directory record
read **from the bank** — cannot show it either: the walker adds the
record's offset to the bank's base and hands that to the blitter as
pixels, and the record is an LZSS stream. It would draw 112 bytes of
tokens and then the next atlas's.

So the far picture is stored, fourteen times, in a form no path read can
display: one generic image, never decoded by the set-up, behind a rule
the race switches off for opponents (§8da). The simplest reading is a
feature cut before release with its data left in the bank. That reading
rests on two routines and one walker; it is not a proof that no other
code decodes the record.

### Corrections

- §8da: "fourteen pictures named", "a 16 × 16 picture of a car from
  behind" after each atlas — true record by record, and they are **one
  picture**; the differences between the fourteen decoded images are the
  next asset's bytes.
- §8da: "a record with flag `0x08` reads … its far picture just past the
  atlas there" — it reads just past the atlas; nothing puts a picture
  there. And "where the game stages them, link play being the obvious
  candidate, is not known": the set-up read here stages none, whatever
  the mode; no other staging was found or looked for.
- The asset manifest's "colour: unresolved" stands for the directory as a
  whole; for this picture the colour is the atlas's rule, assumed.

### Limits

One ROM. The colours are the car atlas's rule **applied by assumption**:
the far picture was never seen on screen, the set-up does not run the
ramps over it, and whether the cut feature would have is not knowable
from this build — drawn with its stored values instead it would use
palette entries 0 to 28, and index 0 would be the natural transparent
one. The palette is one captured race's (EXP-0001); entries 192 to 208
are that capture's, only 209 to 223 change with the paint. The 30 pixels
"from the next asset" are computed by walking the tokens that lie wholly
inside the asset's own bytes; alignment padding inside those bytes is
counted as the asset's. That every stream stops short is measured, and
why — an encoder that drops its last group, or a size field rounded up —
is not established. "Nothing stages it" is read from one set-up routine,
at the instructions `probe_far_rule.py` pins; the decoder has fourteen
other callers, and none was checked for this record. No link-play code
was read.

## 8df. The rims: nineteen designs, drawn turned into the atlas, by a rule read and replayed

The step was to put the rims in the wheel arches as the game does: the
cartridge stores every car atlas with empty arches, a captured atlas has
wheels in them, and §8de stopped at the set-up's second decode. The
routines are read, the rule is modelled, and the model is held against a
running race **one change of the atlas at a time**. EXP-0014,
`scripts/probe_rim_blit.py`; the model is `composite_rims` in
`scripts/build_car_texture.py`.

### Which rim, and where: the part table

Two tables, one after the other:

| | address | shape |
|---|---|---|
| placements | `rom:0x77C828` | 3,168 records of 8 bytes: `s16 x`, `s16 y`, `s16 asset id`, `s16 0`; `x = -1` is "nothing in the atlas" (434 records) |
| part table | `rom:0x782B28` | 18 cars × 104 pairs of `u16 count`, `u16 first placement` |

(Both are built from `src/data/part_places.c`, where a kind of part is a line a
car.) The placements end exactly where the part table begins, and the pairs
name every placement once — but for one slip in the data: placement 2231
is named by no pair and placement 2024 by two.

The rim routines address the table at `0x782BB8 + 416 × car + 4 × choice`:
pairs 36 to 54 of a car's record. Each of those 19 pairs names **two**
placements — the two wheels of the side view — and both name the same
asset:

- the 19 choices name assets **154 to 172** in order, for every car: nineteen
  40 × 40 images, nineteen distinct designs;
- a car's 19 choices share one pair of positions; the 18 cars have 13
  different ones. Car 2, the car of the captured race: (30, 161) and
  (183, 161).

So there are **nineteen rims, not nine**. The census of §2 of the
customisation spec looked for clean streams and found nine: the other ten
end, as every stream of this bank does (§8de), on texels decoded from the
next asset, and those carry the values 0, 6, 64, 127 and 240 that the
census refused.

A static check on all 18 cars at once: in the stored atlas, a disc of
radius 12 about the centre of each wheel placement is **entirely** the
value `0x11` — 448 texels of 448, in all 36 discs. The positions the table
gives are the empty arches.

The other pairs of a record are read here for their shape only:

| pairs | placements each | assets named | |
|---|---|---|---|
| 0–11, 12–23 | 2 | per car, up to 89 × 54 | 12 choices, twice |
| 24–29 | 1 | per car, 131 × 40 | 6 choices |
| 30–35, 55–60 | 1 | 22–27, 28–33 | 6 choices, twice |
| **36–54** | **2** | **154–172, 40 × 40** | **the 19 rims** |
| 61 | 3 | 933–935, strips 8 high | |
| 62–103 | 1 to 3 | 173–201 and 892–931 | 42 choices |

Customisation spec §2d measured that five kinds of part are painted into
the atlas; this is the table their positions would come from. ~~Which range
is which kind was **not** established here.~~ Each is named in §8dg. The last range names 69 images
for 42 choices; 63 of them are among the 66 vinyls already exported, six
are not (173, 179, 180, 904, 921, 929), and ~~three exported vinyls (34, 35,
466) are named by no pair~~ — they are the liveries of cars 0 and 7, and
the six are vinyls stored raw (§8dg).

### Staging: a block of its own

The rim set-up, `0x0810421C`, called at the end of the car's
(`0x081042E0`), after the atlas is staged:

```
if gate() or [0x030057D4]: return           ; 0x0810EE4C
car    = entity[+0x89]
choice = (s8) profile[5]                    ; [0x03005544] + 51 * [0x03005880]
pair   = 0x782BB8 + 416 * car + 4 * choice
place  = 0x77C828 + 8 * u16[pair + 2]
record = directory + 36 * s16[place + 4]
block  = allocate(record.width * record.height)       ; 0x08144CC8
car_structure[+0xA4] = block                ; entity[+0x8C] is that structure
decode(bank + record.offset, block)         ; 0x0814752C
stage(block, width * height, 0xB0, 0x10, 0) ; 0x08147E2C
draw(context, entity)                       ; 0x08104054
```

`stage` is 38 bytes: a texel equal to `0x10` becomes 0, every other texel
has `0xB0` added. A rim's own values are `0x10` to `0x1F`, so the image
lands on palette entries `0xC1` to `0xCF` — the grey ramp, the atlas's own
second ramp — with 0 where there is no rim. The texels borrowed from the
next asset are staged like the rest and become `0xB0`, `0xB6`, `0x2F`…;
they sit at the end of the last row, outside what an unturned wheel shows.

The gate returns "no" for a race mode of 8 to 12 at `0x030058A0`. No such
mode was met; in the two races watched the mode was 13 and 2.

### The draw: thirty by thirty, turned

`0x08104054` reads the same pair and placement, then:

```
angle  = car_structure[+0xA8] >> 8          ; arithmetic; 0x4000 to a turn
inset  = size >> 3                          ; 5
square = (x + 5, y + 5) .. (x + 35, y + 35) ; 30 x 30, in the atlas
matrix = 4*cos(angle), 4*sin(angle), -4*sin(angle), 4*cos(angle)
origin = -60*(cos(-angle) + sin(-angle)), -60*(cos(-angle) - sin(-angle))
second = (y2 - y) * 256 + (x2 - x)          ; from the first wheel to the other
blit(atlas, square, 256, block + 20*40 + 20, origin, 40, second)
```

Sine is a table of `0x2000` signed halfwords over half a turn at
`rom:0x757738`, `0x4000` for 1.0; cosine is sine a quarter turn on. Four
times that is 1.0 in 16.16: the rim is sampled at **one texel per texel**,
about its centre, and −60 is minus half the square in the same units.

The blitter is ARM, in the code copied to IWRAM (`rom:0x14D8D4`, 284
bytes). For each texel of the square it reads
`centre[(v >> 16) * 40 + (u >> 16)]`; a 0 is skipped; any other value is
written **twice**, at the texel and at the texel plus `second`. One walk
draws both wheels.

So the game never pastes the 40 × 40 image. It shows the middle 30 × 30 of
it, turned by the wheel's angle — the wheels of the side view really turn,
in the texture. Unturned, the square is the rim's columns and rows 5 to
34.

Two consequences, both seen in the running game:

- **the atlas is a palimpsest.** A turned rim does not cover exactly the
  texels the last angle covered, and a skipped texel keeps what was there.
  What a capture holds in the squares is the last blit over what every
  earlier one left;
- **a turned square reads past the rim.** Its corners reach 21 texels from
  the centre and the block stops at 20: up to three texels a blit are read
  from the heap on either side of the block. Where those bytes are not 0
  they are drawn.

### Held against the running game

Every frame of two races, the player's atlas, rim block, angle and the 128
bytes on each side of the block are read; nothing is written. A count
starts when the car is settled (the rim block is the staged asset, a rim
is in the squares, nothing outside them moved since the last frame), and
from there each change of the atlas is compared with the model applied to
**the atlas of the frame before**, at the angle read on the same frame.

The race the title screen's first choices lead to (car 2, mode 13), 3,036
frames:

| | |
|---|---|
| the car is staged | twice, 43 frames apart; each time the atlas is **the cartridge's atlas plus one blit** at the angle then held, to the byte (1,290 bytes, all in the squares) |
| longest period | 828 frames, 228 distinct angles, **109 changes — every one the blit and nothing else** |
| all 45 periods | 166 changes that are the blit and nothing else |
| changes reading past the rim | 65, at most 3 texels; in 7 the heap's bytes reached the atlas |
| changes that ended a period | 44: in 38 the squares are still the blit and something else wrote elsewhere; in 6 the squares are not the blit |

The 44 begin 828 frames after the second staging: something else starts
writing values `0xE1` to `0xEF` into the body of the atlas, a few rows at
a time — looked at, a flame vinyl appears on the bonnet and on the side.
In the six where the squares are not the blit, of which the report keeps
two, rows 94 or 95 to 195 had been rewritten, squares included, before
the rim was drawn again. That writer was not read.

The career's first drag event (car 0, mode 2), 300 frames: the squares
are one blit over the cartridge's atlas at the angle of the frame the car
settles, and then **the atlas does not change once in 263 frames, through
76 distinct angles**. In a drag race the rim is drawn at set-up and never
turned. (1,703 other bytes of that atlas differ from the cartridge's,
outside the squares — ~~presumably the career car's other parts; not
looked at~~ car 0's livery, to the byte: §8dg.)

The EXP-0001 capture (car 2, angle 525,610): its rim block is the staged
asset 154 to the byte, and one blit at its angle over the cartridge's
atlas leaves **84** of the 1,356 differing bytes, all inside the squares;
unturned it leaves 1,140. The 84 are what earlier angles left.

### What is exported

- `rim_<offset>.png`: the **19** designs (nine before), staged; the key and
  the texels borrowed from the next asset transparent.
- `with_rims/carNN_atlas_rim00.png`: each of the 18 atlases with its stock
  rim (choice 0, asset 154) drawn by the rule, **unturned**; and
  `with_rims/rim_choices.png`, one wheel square with each of the 19.
- `extract_models.py --native-texture --rims`: the 36 car GLB wear that
  atlas. Three cars' meshes were drawn with it by the sheet renderer and
  looked at: the wheels sit in the arches of the mesh.

The stored atlases are still exported as they are stored; the dressed
ones are a reconstruction and are kept apart.

### Corrections

- Customisation spec §2: "nine 1,600-byte streams", "a catalogue of nine
  wheels" — nineteen; the nine are the ones whose last texels happen to
  stay inside the alphabet. And "differ only in rows 164-191": rows 166 to
  195 for car 2, 165 to 194 or 168 to 197 for others — the square's first
  row is the placement's y plus 5.
- §6 item 1 and customisation spec §6 item 4, "where the chosen rim is
  composited" and "how the choice is stored": answered above.
- `STATUS.md` after §8de, "the set-up's second decode … passed through
  another ramp routine with base `0xB0`": it is the rim's, into its own
  block; `0x08147E2C` is not a ramp routine but a key-and-offset one.
- The pass mark set for this step, "rows 166 to 195 byte for byte against
  the capture", is **not met by one blit and cannot be**: the atlas keeps
  what earlier angles drew. It is met in the form the mechanism allows —
  every change replayed, and the staged atlas reproduced from the
  cartridge alone.

### Limits

One ROM, an emulator, one car in each of two races, one rim choice (0,
asset 154): ~~the other 18 choices are read from the table and drawn by the
model, not seen in the game~~ (§8dg: choices 1, 2, 7 and 18 seen in the
garage's RIMS menu, each the asset the table names). The exported atlases are unturned by choice;
no angle is "the" angle. What an export cannot reproduce is the heap
around the rim block. The gate's modes 8 to 12 were not met, and why a
drag race never redraws the rim was not read — the routine is called from
two places in the race code (`0x0812D05E`, `0x0812E2CA`) that were not
followed. ~~The set-up's first loop, at `0x08103B54`, draws pair 61's
strips where the atlas holds `0xC1`; it was read for its arguments only.
The roles of the other pair ranges are not established~~ (§8dg: that loop
is the set-up's last, the neons; every range is named), nor is the writer
of the vinyl seen in the attract race.

## 8dg. The part table, whole: every range named in the garage, and seventy-two vinyls

§8df read the table that places the rims and left its other pair ranges
"read for their shape only". They are all named now, each by walking the
garage's own menu to a choice and comparing **the whole staged atlas**
with a model of the car set-up. EXP-0015, `scripts/probe_part_table.py`;
the model is `dress_atlas` in `scripts/build_car_texture.py`.

### What the set-up does with the table

The car set-up, `0x0810355C` to `0x08103BFC`, decodes the atlas and then
reads the 51-byte profile one byte at a time. For each byte that is not 0
it takes one pair of the car's record — the byte is 1-based, so the
literal it adds to is the pair **before** the range — and draws that
pair's placements into the atlas **as decoded, before the ramps**:

| profile byte | pairs | choices | the garage calls it | rule |
|---|---|---|---|---|
| 1 | 0–11 | 12 | FRONT BUMPER | paste |
| 2 | 12–23 | 12 | REAR BUMPER | paste |
| 3 | 24–29 | 6 | SIDE SKIRT | paste |
| 9 | 30–35 | 6 | HOOD SCOOP | spare `0x0F`–`0x1F` |
| 6 | 62–103 | 42 | VINYLS | spare `0x10`–`0x1F` |
| 10 | 55–60 | 6 | ROOF SCOOP | paste |
| — | | | *the ramps, `0x08147E54`* | |
| 11 | 61 | ~~on or off~~ six colours, one pair (§8dh) | NEONS | only where `0xC1`, `+0x90` |

in that order. Bytes 4 and 5 are read elsewhere: 4 is the spoiler, a mesh
(§8dd), and 5 the rim, 0-based (§8df). With the rims' pairs 36 to 54 the
seven ranges cover the 104 pairs of a record exactly once.

Three routines do the drawing; each decodes the asset by its own storage,
then walks its texels over the atlas from `atlas + y × 256 + x`:

- **paste**, `0x0814793C`: every texel but the key is written;
- **spare**, `0x08147B44`: likewise, but an atlas texel that is 0, or
  inside the range given, is left alone. A vinyl is given `0x10`–`0x1F`:
  it lands on **paint**, stored shades `0x01` to `0x0F`, and never on
  glass, chrome or the arches. The hood scoop spares one shade more;
- **only**, `0x08147C54`: written only where the atlas is inside the
  range, with a constant added. The neons run **after** the ramps, where
  the atlas holds `0xC1` — the staged value of the arches' and the
  underside's filling — and write `0x9B` to `0x9F`: five entries of a
  palette ramp of their own.

The key is 0, except for an asset whose directory class byte (`+0x20`) is
14 or 15: then it is `0xE0` or `0xF0`, the first entry of the vinyl's
ramp. That byte is the directory's own statement of what a vinyl is.

Each routine computes one address and walks on: a placement on the
atlas's last rows runs past the block's end. Car 14's neons do, by 17
texels; car 6's first vinyl by 76. The game writes those into the heap
where the rule lets it; the model counts them and does not draw them.

### Two cars take no parts

For cars 0 and 7 the set-up does not read the profile at all. It reads a
word at `0x030058F8` and draws a fixed pair: for 0, pair 0; for 7, pairs
24 and 25. In those two cars' records every other placement, rims apart,
is "nowhere": car 0's row holds assets 34 and 35 at pair 0 and car 7's
asset 466 at pairs 24 and 25, and nothing else. They are **liveries** —
34 and 35 are the developer's logo (customisation spec §2b).

The word was 14 in the garage with car 14 on screen and 0 in a race with
car 0: the player's car, on what was seen. Read so, car 0 wears its
livery when it is the player's.

### Held against the garage

28 walks, each from power-on: AERODYNAMICS and its six parts,
ACCESSORIES' RIMS and NEONS, VINYLS; two cars (14 and 6). After each, the
atlas the game has staged is compared with `dress_atlas` given the kind
and the choice the walk aimed at — the **whole** atlas, wheels included,
since in the garage the wheel angle is 0.

| | |
|---|---|
| walks | 28 |
| reproduced to the byte | **28** |
| of them changing the atlas outside the wheels | 21 |
| choices walked | front bumper 1, 2, 5, 12; rear 1, 7, 12; skirt 1, 6; hood scoop 1, 6; roof scoop 1, 6; vinyl 1, 2, 4, 20, 42; neons; rims 0, 1, 2, 7, 18 |
| SPOILER | no byte of the atlas changes, as §2d of the customisation spec found |
| RIMS | step *k* stages asset 154 + *k* in the rim block, and the squares are one unturned blit |

So the unturned rim atlases §8df exports are what the garage shows, to
the byte, and five rim choices are now seen in the game rather than one.

The garage previews a choice without writing the profile: the bytes stay
0 while the atlas changes, drawn by a second routine that calls the same
three pastes (calls at `0x0810753A` to `0x08107612`; not read). The
**profile bytes** in
the table above are therefore the set-up's code, pinned; the **ranges and
rules** are the garage's. The set-up path itself was checked once, in a
race: the career's drag event stages car 0 with the word at 0, and its
atlas is the model with the livery to the byte outside the wheels — 1,703
bytes away from the model without, the bytes §8df could not explain.

### Seventy-two vinyls, every one named

The class byte counts 76 records of class 14 or 15. Four are not vinyls
(348 to 350 are 2 × 2 placeholders; 932 is a 128 × 128 image outside the
ramp). Of the 72:

- 66 are the first census's (customisation spec §2b), all LZSS;
- **six are stored raw** — 173, 179, 180, 904, 921, 929 — and the census,
  which decoded streams, never tested them;
- 69 are named by the 42 vinyl choices, one to three images each, the
  same images for every car at per-car positions;
- 3 are the liveries of cars 0 and 7 (34, 35, 466).

None is named by nothing. "VINYL *n*" of the menu is pair 61 + *n*:
VINYL 1 is assets 173 to 175, which is what the VINYLS screen was seen
to show one step in (asset 174, §2b).

### What is exported

- `decals/`: **72** vinyl images (66 before), each with what names it.
- `with_parts/part_table.json`: the table, car by car and kind by kind —
  every choice's placements and assets.
- `with_parts/car02_parts.png` and `car02_vinyls.png`: car 2's atlas with
  each bumper, skirt, scoop and the neons (43 tiles), and with each of
  the 42 vinyls, each with the stock rim. Looked at.
- `extract_models.py --native-texture --rims --parts vinyl=1,…`: the car
  GLB wear a dressed atlas.

### Corrections

- §8df, "which range is which kind was not established here" and the
  shape table's empty names: named above.
- §8df, "three exported vinyls (34, 35, 466) are named by no pair": they
  are named by pairs 0, 24 and 25 of cars 0 and 7; that count looked at
  pairs 62 to 103 only.
- §8df, "(1,703 other bytes … presumably the career car's other parts)":
  car 0's livery, to the byte.
- §8df, "the set-up's first loop, at `0x08103B54`, draws pair 61's
  strips": it is the last, the neons, and `0x08103B54` is where it reads
  byte 11.
- §8df's limit "one rim choice seen": five, in the RIMS menu.
- Customisation spec §2b: "66" vinyls, and VISUAL's third entry read as
  "PRINTS" — it is PAINTS.

### Limits

One ROM, an emulator, two cars of 18 in the garage and one in a race; 19
of the 85 choices that are not rims walked on one car, two of them again
on a second. The other cars' rows are read by the
same code and drawn by the same model, not seen. ~~The colours of the
vinyls and of the neons are those of a race's palette: the ramps the
garage loads at `0xE0`, `0xF0` and `0x9B` were not captured.~~ (§8dh: the
vinyls' thirty colours are in every scene palette, and that race's held
them; the neons' are six records after the paints.) The word at
`0x030058F8` is named from two sightings. The garage's own drawing
routine was not read, ~~and no profile with a part bought was driven into a
race: the byte-to-range pairing rests on the set-up's code~~ (a save
carrying parts is raced in §8dm; none was bought).

## 8dh. The colours of the vinyls and of the neons: a fixed thirty, and six ramps after the paints

§8dg exported the vinyls and the neon strips through a race's palette and
said their own colours were not captured. The step was to find where the
cartridge keeps them. For the vinyls the answer undoes the question: they
have **no ramp of their own**. EXP-0016, `scripts/probe_part_table.py
--colours`; `vinyl_palette`, `neon_ramps` and `with_cartridge_colours` in
`scripts/build_car_texture.py`.

### A vinyl's colours are part of every scene palette

A vinyl's texels are palette entries `0xE0` to `0xFF` (§8dg): two
sixteen-entry groups whose first entry is the key. Read on the garage's
VINYLS screen at seven successive choices, those 32 entries of palette RAM
**never change** — and they are the 32 halfwords at `rom:0x38AD04`, which
is entries `0xE0` to `0xFF` of the garage's scene palette at
`rom:0x38AB44`.

The tracks' palette, five banks at `rom:0x659B84` that scenes 0 to 3
share, holds the same colours in every bank:

| | |
|---|---|
| palettes compared | 6: the garage's, and the tracks' five banks |
| entries that differ among them | **one**, `0xE0` — a key, never drawn |
| distinct colours a vinyl can show | 30: `0xE1`–`0xEF` and `0xF1`–`0xFF` |

So a vinyl is not "a design in a sixteen-shade ramp", as customisation
spec §2b read it: it is an image in a **fixed thirty-colour palette** split
in two halves, and a design uses one half. It looks the same in the garage
and on every track, whatever the car's paint.

It also means the earlier exports were right. The palette of the EXP-0001
race, which they used, holds these 32 entries but for the key `0xE0`. The
PNGs written from the cartridge's colours are, texel for texel, the PNGs
written before; what changes is that no capture is needed, and that the
colours are no longer an assumption.

### The neons: six records after the paints

The paints are 48 records of 32 bytes at `rom:0x1F2338` (customisation
spec §2c). The array goes on: six more records at `rom:0x1F2938`, each
eleven halfwords of filler (`0x7C1F`) and then **five shades**, darkest
first; the record after them is filler throughout.

| colour | record | shades (BGR555) | |
|---|---|---|---|
| 1 | `0x1F2938` | `0120 0240 0B22 2BCA 5FF7` | green |
| 2 | `0x1F2958` | `2520 4640 6702 7BCA 7FF7` | cyan |
| 3 | `0x1F2978` | `2409 4811 6059 795E 7EFF` | magenta |
| 4 | `0x1F2998` | `0109 0232 0B19 2BBE 5FFF` | yellow |
| 5 | `0x1F29B8` | `0009 0032 0879 297E 5F1F` | red |
| 6 | `0x1F29D8` | `2460 48C0 6522 7A0A 7F57` | blue |

Halfwords 11 to 15 are what a record is for: they go to palette entries
`0x9B` to `0x9F`, the five values the neon strips hold in the atlas
(§8dg). The string table has `NEONS 1` to `NEONS 6` and no seventh.

The code, two routines:

```
0x08102E60:  slot_neons[slot] = profile[11]        ; 0x03006134 + slot
             (1 instead, when 0x030057D4 is set)
0x081042E0:  ... stage the atlas, the rim ...
             n = clamp(slot_neons[slot], 0, 7) - 1
             if n < 0:  entries 0x9B..0x9F = 0     ; 0x08142580, five times
             else:      entries 0x9B..0x9F = 5 halfwords at 0x081F294E + 32 * n
```

So **profile byte 11 is the neons' colour**, 1 to 6, and §8dg's "on or
off" was half of it: any colour draws the same pair 61, and the colour is
five palette entries. The clamp allows 7, which would load a record of
filler; no menu offers it.

### Held against the garage

Three walks on the garage's second car, palette RAM read at each press of
RIGHT — 22 readings on VINYLS, NEON and TINTS:

| | |
|---|---|
| readings whose entries `0xE0`–`0xFF` are the cartridge's | **22 of 22** |
| NEON, steps 1 to 6 | the slot's byte is the step, and entries `0x9B`–`0x9F` are that colour's record — 7 readings of 7, the list stopping at 6 |
| readings with no neons | 15: five zeros in 12; in the other 3, the first reading of each screen before any press, record 1 is still there |

### What is exported

- The 72 vinyl PNGs, now from the cartridge's colours: `--decals` needs no
  palette file. The files are the same as before, texel for texel.
- `with_parts/car02_neons.png`: car 2's atlas with the neons in each of
  the six colours. Looked at: green, cyan, magenta, yellow, red, blue.
- The other two sheets and `extract_models.py --parts` take their vinyl
  and neon colours from the cartridge; `neons=3` is the third colour.

### Seen in passing: the tints

ACCESSORIES is TINTS, RIMS, NEON. On TINTS each choice writes **one
colour to two palette entries, `0xC0` and `0xD0`** — the first entry of
each of the atlas's two ramps; `0xD0` is what the stored value 0 shows,
the glass and the atlas's unused ground alike — and is named like a paint
(Yellow, Red, Orange…). Six choices read `1671`, `14B3`, `1553`,
`166C`, `4CB1`, `2665`; untinted, both hold `4DC5`. None of those
halfwords is anywhere in the colour array (`0x1F0000`–`0x1F5200`) and
~~they are not a shade of the paint of the same name~~: the tint is computed,
~~and what computes it was not read~~ — from a shade of that paint, halfword
12 of its record, which the comparison then made had not tried: §8dj.

### Corrections

- §8dg, the table's NEONS row "on or off" and `PARTS`' one choice: six
  colours, one pair.
- §8dg's limit "the colours of the vinyls and of the neons are those of a
  race's palette: the ramps the garage loads … were not captured" — the
  vinyls' are every palette's, and the neons' are the six records above.
- Customisation spec §2b, "a single 16-entry palette ramp based at `0xE0`
  or `0xF0` — the same shade-within-a-ramp encoding the car body uses":
  the encoding is two halves of a fixed palette, not a shade ramp; no
  paint moves them.
- Customisation spec §2c, the paints' "leading halfword … a mid-tone of
  the same hue": still unread, and it is **not** the tint of that name.

### Limits

One ROM, an emulator, one car, seven vinyl choices of 42. That the 30
colours are the same in six palettes is the cartridge's; that nothing
rewrites them elsewhere in a race rests on one captured palette. The
neons' record was read for each of the six colours in the garage, not in
a race. The tints are an observation of two palette entries on one
screen: their formula, their profile byte and what they look like on a
car were not established. The paint loader's first entry (`0xD0`) and the
VINYLS screen's own values at `0xC0` and `0xD0` (`5E27`, `3544`) were
seen and not explained.

## 8di. The question mark, live: a locked car the career garage hides

Object 77, the question mark, wears asset 1008 by a store read in a car
menu's code (§8cz), "when `0x0812B734` returns 1 … what it tests was not
read". It is read now, the menu is reached, and the mark is seen in the
entity array at every entry where the reading says it must be. EXP-0017,
`scripts/probe_traffic_records.py --garage`; the reading is
`garage_entries` in `scripts/read_mesh_namers.py`.

### What `0x0812B734` tests

```
0x0812B734(car):
    lock = byte[0x0878DE34 + 8 * car + 6]
    if not unlocked(lock):      return 1          ; 0x0812B184
    if owned(car):              return 2          ; bit `car` of context +0x1F4
    return 3

unlocked(lock):
    if lock == 0x63:  return u16[context + 0x75E] > 499      ; by points
    return lock <= byte[context + 0x275]                     ; by car progress
```

The context is the game's, at `[0x030058AC]`. `+0x275` is the save's
seven-bit **car progress**, the counter `drive_career.profile` plants.
So 1 is "locked", and each car has the progress that unlocks it:

| car | 6, 14 | 17 | 12 | 11 | 1 | 2 | 15 | 9 | 8 | 5 | 13 | 10 | 3 | 16 | 4 | 7 | 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lock | 0 | 9 | 17 | 21 | 26 | 33 | 37 | 43 | 47 | 53 | 57 | 62 | 67 | 73 | 79 | 80 | points |

A new profile has cars 6 and 14 open and nothing else — the two cars its
purchase screen offers.

### Which screen, and which entries

The byte at `0x03006080` indexes a table of screen handlers at
`rom:0x786CE0`; entry **13** is `0x0810DEDC`, the routine that calls the
one holding the question mark's store. Screen 13 is the **career's
garage**: a list of 18 entries, LEFT and RIGHT, in the order of the 18
bytes at `rom:0x78BEDC` — cars 6, 14, 17, 12, 11, 1, 2, 15, 9, 8, 5, 13,
10, 3, 16, 4, 0, 7. A second table of 18 bytes at `rom:0x78BEEE` says,
per entry, whether a locked car is still shown: 1 for nine entries, 0 for
nine. The mark is drawn for an entry whose car is **locked and hidden**;
a locked car that is shown is drawn as itself, under "CAR IS LOCKED".

The hidden nine are cars 11, 15, 9, 13, 10, 16, 4, 0 and 7: the secret
cars, the two with a livery (§8dg) among them.

### Seen

A planted career, the walk to the garage, RIGHT eighteen times, at three
values of the car progress. At each entry the one model record of the
menu's world is read and compared with what the two tables and the locks
predict.

| progress | entries as predicted | question marks | for cars |
|---|---|---|---|
| 8 | 19 of 19 | 8 | 7, 11, 15, 9, 13, 10, 16, 4 |
| 60 | 19 of 19 | 4 | 7, 10, 16, 4 |
| 127 | 19 of 19 | 0 | — |

57 readings of 57. The mark's record is type 0, **mesh number 78, asset
1008**, flags `0x06`: marked drawn, and without flag `0x08` — it has no
pixels of its own, so the walker draws asset 1008 straight from the bank,
where a car's record (flags `0x0E`) is given its staged atlas. On screen:
"????", "CAR IS LOCKED", and a blue question mark turning on the garage's
floor. Looked at.

At progress 127 the list shows all 18 cars, each with the mesh number and
the asset the car table pairs with it: the pairing of §6 is now seen live
for every car, not for the few a race had shown.

One artefact: for about twenty frames after the list leaves a car for a
hidden one, the record holds mesh number 78 with **the previous car's
asset** — the mesh is switched before the page. Five such pairs were
recorded in one walk (assets 2, 4, 8, 14, 18), each marked drawn.

### What it does not show

The eleven objects that nothing names — 28, 36 to 42, 63, 66 and 76 —
are not here either: over the three walks, 23,490 frames of the menu's
world, the only mesh numbers are the cars' and 78, there is no second
object, and no model is in the pool. This was the one car screen §8dd had
not censused.

### Corrections

- §8cz, "what `0x0812B734` tests was not read: 'a car that is not
  available yet' fits, and is a reading": read; it is the lock above, and
  the second table is "shown when locked".
- §8dd, "not reached: the question-mark car menu": reached. It is not a
  menu of its own but the career garage's car list, which §8dd's
  `career-garage` walk entered without stepping through.
- §8cz's "one pairing read from code, five controls by render" for object
  77 and asset 1008: now also seen in the running game.

### Limits

One ROM, an emulator, three progress values, a profile that owns every
car: state 3, "unlocked and not owned", and what PURCHASE does were not
exercised. The points lock of car 0 was met on its open side only
(1,023 points). The twenty-frame artefact is read from the record, not
judged on screen. ~~The performance menus,~~ link play, options and credits
remain uncensused (the performance menus: §8dk).

## 8dj. The window tint: one shade of a paint, scaled by where the car points

§8dh saw that TINTS writes one colour to palette entries `0xC0` and `0xD0`,
found it stored nowhere, and left it "computed, by code not read". The
code is read, and the rule reproduces every tint of the garage's list.
EXP-0018, `scripts/probe_part_table.py --tints`; `tint_colours` in
`scripts/build_car_texture.py`.

### The routine

`0x08100290`, 382 bytes, called from three places:

```
t      = [0x03005590]                         ; the tint
colour = u16[0x081F2138 + 0x218 + 32 * t]     ; halfword 12 of paint record t
R, G, B = the three five-bit channels, each << 3
angle  = mode ? [0x030060A8] : entity[+0x2C] >> 8
k      = clamp(|sin(angle) >> 9|, 0x10, 0x1C)
entry 0xC0 = (R*k >> 8) | (G*k >> 8) << 5 | (B*k >> 8) << 10
k      = clamp(|sin(angle + 0x1000) >> 9|, 0x10, 0x1C)
entry 0xD0 = the same with this k
```

So:

- **a tint is one shade of a paint.** `0x081F2138 + 0x218` is `0x1F2350`:
  halfword 12 of the first paint record, the twelfth of its fifteen
  shades. Tint *t* takes it from paint record *t* — which is why the menu
  names tints like paints, and why there are as many. Tint 0, untinted
  glass, is record 0's: `0x6E88`, a pale blue;
- **the glass glints.** The colour is scaled by a factor out of 32 that is
  the sine of an angle for `0xC0` and its cosine for `0xD0`, held between
  16 and 28: half brightness to seven eighths. `0xC0` is what the stored
  value `0x10` shows and `0xD0` what the stored value 0 shows — two groups
  of glass that catch the light a quarter turn apart;
- **the angle is the car's or the view's.** One caller (`0x08102180`)
  passes mode 0 and the heading of the record whose index is at
  `0x030059C4`; the two others (`0x08102AE4`, `0x08102C98`) pass mode 1
  and the word at `0x030060A8`, and in that mode the routine does nothing
  unless a counter at `0x030060EA` is above 2. In either mode it does
  nothing while `0x03005950` is set;
- the shift is arithmetic, so a negative sine rounds away from zero:
  −11,585 gives 23 where +11,585 gives 22.

The tint itself is profile byte 8: `0x0810D468` copies it to a byte a slot
at `0x03006154`, and the word at `0x03005590` holds the one in force. The
routine writes the palette's shadow and, unless `0x030057DC` is set, the
entry itself.

This is also what the paint record's halfwords are for beyond the fifteen
shades of the body: the customisation spec's "leading halfword … a
mid-tone of the same hue" is **not** the tint; it stays unread.

### Held against the garage

The TINTS list, from its first entry past its last, palette RAM read at
each press:

| | |
|---|---|
| readings | 52 |
| as the rule says, both entries | **52** |
| tints | 48, numbered 0 to 47; the list steps by one and stops at 47 |
| the slot's byte | follows the tint at every reading |
| the view's angle | 10,247 at every reading — 225°, where both factors are 23, so the two entries are equal there |

That equality is the garage's angle, not a property of tints: on the
VINYLS screen the same untinted glass read `5E27` and `3544`, which is
tint 0 at a quarter turn — the factors at their two bounds.

### Held against a race

The race the title screen leads to, 900 frames, untinted:

| | |
|---|---|
| frames whose pair of entries some angle gives | 900 of 900 |
| frames explained by the heading or the view's angle read on the same frame | 811 |
| … or read within the eight frames before | 896 |
| not explained by a recent angle | 4 |
| distinct pairs | 20 |

The palette is written when a frame is drawn, a few frames after the
angle moved; hence the lag. The four frames left hold a pair the rule can
produce and no angle read in the last eight frames produces: an older
value still standing, on what was seen.

### What is exported

- `with_parts/car02_tints.png`: car 2's atlas with each of the 48 tints,
  at the garage's angle. Looked at: the windscreen, the rear window and
  the side windows take the colour — and so does the atlas's unused
  ground, which is the same stored value 0.
- `with_cartridge_colours(..., tint=, angle=)` for any palette, and
  `extract_models.py --parts tint=N` for a GLB's texture.

### Corrections

- §8dh, "the tint is computed, and what computes it was not read": read
  above; and its "the VINYLS screen's own values at `0xC0` and `0xD0`
  (`5E27`, `3544`) were seen and not explained": tint 0 at a quarter
  turn.
- §8dh, "is named like a paint": it **is** a paint's shade, the record of
  the same number.
- Customisation spec §6 item 7, "what computes them, and which profile
  byte holds the choice, is not read": halfword 12 of the paint record,
  and profile byte 8.
- `STATUS.md` after §8di named `0x081070C8` "the garage's palette
  routine" as the place to start: that routine loads the neons only. The
  tint was found through the RAM byte that follows the choice.

### Limits

One ROM, an emulator, one car. The 48 tints are read in the garage at one
angle; ~~in a race only the untinted glass was seen, so a tint other than 0
at angles other than the garage's rests on the code~~ (tints 5 and 47 are
seen in a standing race in §8dm; a tinted car turning is still not). Which
caller ran on
a given frame was not recorded; the heading was read from the player's
record, where the routine takes the record indexed at `0x030059C4`; and
the counter at `0x030060EA` was not read. What the two glass groups are on each car — which windows hold
`0x10` and which 0 — was looked at on one atlas only. An export has no
"current angle": the sheet uses the garage's.

## 8dk. The PERFORMANCE menu: ten pages of text, the world kept and nothing in it

The garage's UPGRADE menu has VISUAL, walked to its last entry in §8dg to
§8dj, and PERFORMANCE, never entered. It was the last car screen not
censused, and eleven objects — 28, 36 to 42, 63, 66 and 76 — are still
drawn by nothing seen. It is walked now, every page of it. EXP-0019,
`scripts/probe_traffic_records.py --performance`.

### What the screen is

PERFORMANCE is **screen 19** of the front end (not its alone: §8dp sees
the link's error screen with the byte at 19 too). The handler table at
`rom:0x786CE0` gives it the routine at `0x0811E020`, which is also the
handler of screen 4, the main menu, and of screen 20, the event grid:
three screens of text and bars, one routine. The garage's car list is
screen 13, with a routine of its own (§8di).

On screen: a list of ten categories with a bar each — EXHAUST, ENGINE,
DRIVETRAIN, CHASSIS, RIMS & TIRES, TURBO, SUSPENSION, BRAKES, CONTROLS,
NITROUS — and, behind each, a page of three or four parts with their
choices (SHOCKS: UNMODIFIED, STREET SHOCKS, …). The pages stay on screen
19. The list at both ends and two pages were looked at.

### What the entity array holds there

A planted career with every car open; each of the ten categories opened,
every row of its page stepped through its choices; every frame filed
under the screen it was drawn on.

| | |
|---|---|
| categories opened | 10, each page and the way back on screen 19 |
| frames on screen 19 | 32,798 |
| of them with the entity array in place | 32,782 |
| model records on screen 19 | **0** |
| second objects on screen 19 | 0 |
| the eleven mesh numbers, on any screen of the walk | none |

So the menu does not unload the garage's world: the array, its one
placement and its pool are still there. It **empties the slot** — the
car's record names no mesh while PERFORMANCE is up — and draws its text
and bars. Counting "frames with records" and "frames with a
model" apart is what tells this from a screen with no world at all.

None of the eleven is drawn here. With §8dc (every track), §8dd (the
menus' world), §8di (the career garage's list) and this, every screen
reached that shows a car has been censused.

### Seen on the way: VISUAL is not offered to the two livery cars

The upgrade menu was opened on the first four cars of the garage's list
and its first usable entry taken:

| car | livery (§8dg) | first usable entry | screen | garage atlas against `dress_atlas` |
|---|---|---|---|---|
| 0 | yes | PERFORMANCE | 19 | 0 bytes unlike |
| 7 | yes | PERFORMANCE | 19 | 0 bytes unlike |
| 6 | no | VISUAL | 13 | 0 bytes unlike |
| 14 | no | VISUAL | 13 | 0 bytes unlike |

For cars 0 and 7 the menu shows VISUAL greyed and the cursor starts on
PERFORMANCE; looked at for both. That is the menu's side of what the set-up
code says — those two cars take no parts — and the garage's atlas of
each, **whole**, is the model with its livery: car 7's livery is now
seen, where §8dg had read it from the table and seen only car 0's.

### Corrections

- §8dd and §8di, "the performance menus … remain uncensused": censused
  above.
- §8dg saw car 0's livery in a race and read car 7's from the table: the
  upgrade menu agrees that neither takes parts, and car 7's livery is now
  seen to the byte.

### Limits

One ROM, an emulator, one profile. The ten category names are read off
the screen, not from a table: the list's own data was not located, and
that it has ten entries is the cursor stopping on the tenth. A choice was
previewed on every row, none was bought, so what a performance part does
to a car in a race — and whether RIMS & TIRES changes the rim drawn —
is not established. Link play, options and credits are not walked; they
show no car on what is known.

## 8dl. Who can write the second object: ten stores, one of them a door

Eleven objects — 28, 36 to 42, 63, 66 and 76 — are named by no placement
and by no store to the mesh number (§8cz), and no screen censused draws
them (§8dc, §8dd, §8di, §8dk). One field was left: the second object, the
signed halfword at `+0x64` that the walker draws with a record's mesh
(§8dd). §8dd had started a scan for its writers and dropped it. It is done
here, statically, and then one consequence is run. Reading:
`scripts/read_mesh_namers.py`; run: EXP-0020,
`scripts/probe_traffic_records.py --spoiler-saves`.

### The scan

A Thumb `strh` carries an offset of at most 62, so no instruction stores to
`[record, #0x64]` directly: the code first moves a register to
record + something. A pattern cannot find that; following the register can.
`stores_at_offset` sweeps the Thumb code from `rom:0x0F0000` to
`rom:0x149060` — where the renderer's ARM begins — keeping for each register
an offset from whatever it last pointed at (`adds`/`subs` by an immediate,
`adds` of a register holding a constant, copies through low and high
registers), forgetting r0 to r3 at a `bl` and everything at a
`push {.., lr}`, and resuming after a `bx`, `b` or `pop {.., pc}` only at the
next branch target or function entry, so that literal pools are not read as
code. It reports each store whose effective offset is `0x64`.

| | found |
|---|---|
| halfword stores | **11** |
| word stores at the same offset | 17 |
| byte stores | 0 |
| ARM stores at `[rn, #0x64]`, `rom:0x149060` to `rom:0x14E15C` | **0** |
| ARM halfword reads there | 1: the walker's `ldrsh r2, [r7, #0x64]` at `0x0814AE6C` |

A word store whose two halves form an address on a four-byte boundary is a
literal and is left out; that is what §8dd's dropped scan could not tell
apart.

### The eleven halfword stores

| store | what it writes |
|---|---|
| `0x0810277E` | **0** — the set-up of the car the title screen's race drives; the register was loaded from `0x030057DC`, zero on this path |
| `0x08103DE8` | **the profile's spoiler byte + 42**, when the byte is not zero |
| `0x08103FFE` | **the profile's spoiler byte + 42**, when the byte is not zero (the car set-up at `0x08103EC4`) |
| `0x08104016` | that byte, when it is zero: **0** |
| `0x0810401E` | **0** |
| `0x0810DDD8` | **0** — the career garage's car list |
| `0x0810DE28` | **0** — beside the question mark's mesh number and asset (§8cz) |
| `0x0812F04E` | **0** |
| `0x08131B00` | **its own value negated** (`rsbs r0, r2, #0`): the sign, which says whether the second object is drawn before the first |
| `0x0813366A` | **0** — beside a texture slot of `0xFF` |
| `0x08137D24` | not an entity: the module player's channel record, nine bits of a pattern cell |

So ten stores reach an entity record, and they can write three things:
zero, the field's own value with its sign turned, and **42 plus the
profile's spoiler byte**. The byte is byte 4 of the car's 51-byte record,
read with `ldrsb` at `0x08103DE0` and `0x08103FF2`.

The 17 word stores are each a 32-bit quantity of another structure, or a
zero: a buffer pointer of the renderer context and its release
(`0x08100A1E`, `0x08100B62`, `0x08101816`), eight steps of two damped sums
kept beside words at `+0x70` and `+0x74` (`0x081051BA` to `0x081051E0`,
`0x08106710` to `0x08106732`), four accumulated sums (`0x08111618`,
`0x0812A24E`, `0x0812A892`, `0x0813152E`), and two tables the sweep decodes
as instructions (`0x080F6982`, `0x081415CC`). They are read by their
context; none was followed back to its allocation.

### What a record starts with

All **877** placements of the cartridge — the 876 of the 32 track groups
and the one of the menus' world — hold **0** at `+0x64`.

### What the byte can be

The menu offers SPOILER 1 to SPOILER 19 (customisation spec §2d): bytes 1
to 19, objects 43 to 61. The save keeps less of the byte than the record
does. The loader at `0x0810F4A2`:

```
0810f4a2  ldrb  r0, [r4, #1]      ; a car's packed byte 1
0810f4a4  lsrs  r0, r0, #3        ; its top five bits
0810f4a6  strb  r0, [r1, #4]      ; the record's byte 4
```

**Five bits, unsigned: 0 to 31.** So a save can hold twelve values the menu
does not offer, 20 to 31, which the set-up would turn into objects 62 to
73 — and 63 and 66 are two of the eleven.

### EXP-0020: saves the menu cannot write

A planted career whose every car carries the value in that field, the walk
to the garage, and at four entries of the list the profile's byte as the
loader left it and the one model record of the menus' world:

| value in the save | the record's byte 4 | second object, four entries |
|---|---|---|
| 0 | 0 | 0, 0, 0, 0 |
| 19 | 19 | −61, 61, 61, −61 |
| **21** | 21 | **−63, 63, 63, −63** |
| **24** | 24 | **−66, 66, 66, −66** |
| 31 | 31 | −73, 73, 73, −73 |

20 entries of 20: the byte is the value planted and the second object is
the byte plus 42, sign aside. **Nothing between the save and the record
clamps it.** A save holding 21 or 24 makes the garage ask the walker for
object 63 or 66.

Looked at: with 21, a shape larger than the car and wearing the car's atlas
is drawn with it on the three cars looked at, covering the second of them —
object 63 is no spoiler. With 24, two of the four screens are
pixel-identical to the save without a spoiler, one differs by a band of 301
pixels above the car and one over the floor; what object 66 puts on screen
was not made out.

### The verdict

| objects | what could name them | does it |
|---|---|---|
| 63, 66 | spoiler byte 21, 24 | **not from the menu; from a save edited by hand, yes — seen** |
| 76 | spoiler byte 34 | no: the save's five bits stop at 31 |
| 28, 36 to 41 | spoiler byte −14, −6 to −1 | no: the save's field is unsigned |
| 42 | spoiler byte 0 | no: a zero byte is stored as no second object |

So **nine of the eleven — 28, 36 to 42 and 76 — are reached by no
placement, no store to either field, no save and no screen**: on what is
read here they are data the game does not draw. **Objects 63 and 66 are
drawn only by a save the game's own menu cannot write.** All eleven are
exported as they are.

### Corrections

- §8dd, "Which instructions write `+0x64` was not scanned … telling them
  apart was not done": scanned above, and told apart.
- The dropped scan's count, 96 hits (STATUS), was a pattern's; the register
  sweep finds 28, of which 11 are halfword stores.
- §8cz and §8dk, "eleven objects … drawn by nothing seen": still true of
  the game as shipped; two of them are now seen drawn from an edited save.

### Limits

One ROM. (§8do: the sweep also forgot r0 to r3 wherever it resumed after
an unconditional branch, and missed five stores to the mesh number that
way; run under both readings of a jump it finds the same eleven halfword
stores to the second object.) The sweep follows a register through one
function in address
order: a pointer computed in one function and stored through in another is
not seen, nor is a copy of a whole record — bounded on the other side by
the live censuses, 80,339 race frames (§8dc) and over 100,000 menu frames
(§8dd, §8di, §8dk), which saw no second object but 0 and the spoilers'.
The word stores are read by context. That the menu stops at 19 is its
names counted and the six designs a part §8dd stepped; the routine that
steps the byte was not read. EXP-0020 is one emulator, one planted career,
four entries of the garage for each of five values; no race was run with
such a save, and no value from 20 to 31 other than 21, 24 and 31. ~~What
objects 63 and 66 are — and what the nine are — is not established.~~
(§8cr had named all eleven by shape — 63 is the skyscraper, 66 the
fountain monument; §8dn settles their pages.)

## 8dm. A save that carries parts, raced: the model is the race's too

§8dg to §8dj composed everything the VISUAL menu sells — six kinds of
atlas part, the spoiler, the rims, the paints, the neons, the tints — and
checked each against a garage *preview*, which does not write the profile.
No profile carrying a part had been raced, so that a race draws what the
model says rested on the set-up's code. It is run here, by planting the
parts in the save. EXP-0021, `scripts/probe_part_table.py --race-looks`.

### The eleven fields of a save's car

The loader at `0x0810F47C` takes a car's first six packed bytes as one
stream of bits, low bits first, into bytes 1 to 11 of the car's 51-byte
record (save spec §5at; `decode_save.CAR_LOOK_FIELDS`):

| record byte | bits | field | the menu's choices |
|---|---|---|---|
| 1 | 4 | front bumper | 12 |
| 2 | 4 | rear bumper | 12 |
| 3 | 3 | side skirt | 6 |
| 4 | 5 | spoiler | 19 |
| 5 | 5 | rim, from 0 | 19 |
| 6 | 6 | vinyl | 42 |
| 7 | 6 | **paint**, from 0 | 48 |
| 8 | 6 | tint | 48 |
| 9 | 3 | hood scoop | 6 |
| 10 | 3 | roof scoop | 6 |
| 11 | 3 | neon colour | 6 |

48 bits, six bytes exactly. Bytes 1 to 6 and 8 to 11 are the set-up's and
the tint routine's own reads (§8df, §8dg, §8dh, §8dj). **Byte 7 is the paint**:
it was the one byte of the eleven with no reader named, and a save holding
20 or 47 there puts paint record 20 or 47 in palette entries 209 to 223.

### The run

Three saves, each with one look given to all eighteen cars. The career
garage's list is stepped to a car — **the car the garage shows when it is
left is the car raced** — and the career's first drag race is started and
left standing. The player's car is read once in the garage and at twelve
points of the race, 20 frames apart.

| run | car | the look |
|---|---|---|
| a choice of each | 6 | bumpers 3 and 5, skirt 2, spoiler 4, rim 7, vinyl 9, paint 20, tint 5, scoops 2 and 3, neon 4 |
| the last of each | 14 | bumpers 12 and 12, skirt 6, spoiler 19, rim 18, vinyl 42, paint 47, tint 47, scoops 6 and 6, neon 6 |
| a livery car | 0 | the first look again |

Each reading asks six things:

| | garage, of 3 | race, of 36 |
|---|---|---|
| the record's bytes 1 to 11 are the save's | 3 | 36 |
| the staged atlas, whole, is `dress_atlas` of those parts and that rim | 3 | **36** |
| the second object is the spoiler + 42, sign aside | 3 | **36** |
| palette entries 209 to 223 are the save's paint | 3 | 36 |
| the neon strip's five entries are the save's neon colour | 3 | 36 |
| the two glass entries are `tint_colours` of the save's tint at an angle of those frames | 3 | 36 |

**Nothing differs.** The atlas a race stages is the garage's, byte for
byte, wheels included — 0 bytes of 51,200 unlike the model in every
reading — and it is not the stored atlas: 11,905 bytes outside the wheels
differ from it for car 6, 10,183 for car 14. The second object is 46 and
61 in the race, −46 and −61 in the garage.

### The livery car

Car 0 was given the same eleven fields as car 6. Its atlas is its livery
and its rim and nothing else — the six atlas parts are skipped, as the
set-up's code says (§8dg). But the fields that are not atlas parts are
**not** skipped: its record carries spoiler 4 and the walker is handed
object 46, its palette holds paint 20, neon colour 4 and tint 5, and its
rim is rim 7. The menu does not offer VISUAL to this car (§8dk); a save can
still dress it in everything but the pasted parts.

### Corrections

- §8dg, "no profile with a part bought was driven into a race: the
  byte-to-range pairing rests on the set-up's code": raced above, on two
  cars and at both ends of each range; the pairing is seen.
- §8dj, "in a race only the untinted glass was seen": tints 5 and 47 are
  seen in a race, at the angle the standing car holds.
- No section had named a reader of profile byte 7. It is the paint, and
  the slot's paint byte at `0x03006130` holds the same value in every
  reading.

### Limits

One ROM, an emulator, three saves, three cars of 18, one event. The race
is a drag race left standing: the car does not turn, so each reading's
glass is one angle, and a drag race does not turn its rims (§8df). The
parts were planted, not bought: what the game writes when a part is
bought, and the garage's own preview routine, are still not read. Values
past a menu's last choice were not planted here, the spoiler's apart
(§8dl). The neon strip is not pasted on the livery car and what its five
palette entries then colour, if anything, was not looked for. Performance
parts — the save's other nine bytes — were not planted. One race screen
was looked at.

## 8dn. The four bare objects: no page in the cartridge is theirs

§8cr named the 23 non-car objects by drawing them, and paired 19 with a
page. Four stayed bare: **28**, a large wedge-nosed vehicle; **63**, a
skyscraper with a spire; **66**, a fountain monument; **76**, a flat square
plate. §8cz to §8dl then showed that nothing the shipped game does draws
them — 63 and 66 only from an edited save, as a "spoiler". The question
left is the one an export needs answered: is there a page they could wear?
`scripts/probe_object_pages.py`; nothing here is run in an emulator.

**Batch 716:** 76 is drawn, by the menus: `Map_DrawCircuit` turns a track's map on
it, pictures 204 to 219 of the menus' own directory (§8ff). No page of the
directory looked at here is its own, as found below; three stay bare.

So of the eleven objects nothing names, seven have a page — the sport
utility 36 by order with a control, the props 37 to 42 by inspection
(§8cr) — and these four are the remainder.

### The inventory: every large asset has an owner

The directory holds **63** assets at least 60 texels each way. Each is
named by something:

| assets | what | named by |
|---|---|---|
| 18, 256 × 200 | the cars' atlases | the car table |
| 18, 128 × 100 | the opponents' atlases | the opponent table |
| 8, 128 × 128 | traffic vehicles, objects 29 to 36 | the spawner's table for seven, order with a control for the eighth |
| 4 | landmarks, objects 62, 64, 65, 67 | scenery placements |
| 1 | the question mark, object 77 | one instruction of the car menu |
| 1 | the prop sheet, objects 37 to 42 | inspection only (§8cr) |
| 10 | sprites | their storage flag `0x10`; seven are placed |
| 3 | parts pasted into a car's atlas | the part table's placements |

**None is named by nothing.** Fourteen of them are pages a world mesh
wears — raw, unflagged, a power of two each way: 744 to 751, 932, 936 to
939 and 1008 — and each of the fourteen is taken.

### The coverage: no page has room, and each bare object wants a page

The share of a page lying inside its owner's UV faces, and inside a bare
object's:

| page | owner | covered | by quarter |
|---|---|---|---|
| 936 | 62, the clock tower | **90 %** | 100, 92, 98, 69 |
| 939 | 65, the lion | 75 % | 92, 94, 52, 63 |
| 938 | 67, the observation tower | 58 % | 41, 55, 64, 72 |
| 937 | 64, the statue | 56 % | 41, 40, 72, 72 |
| 744 to 751 | 29 to 36 | 48 to 78 % | — |
| 932 | 37 to 42 | 26 % | 1, 0, 36, 67 |

| bare object | covers, of a page of its own |
|---|---|
| 66 | **100 %** |
| 76 | 98 % |
| 63 | 82 % |
| 28 | 62 % |

Each bare object lays its faces over most or all of a page: none of them
is a tenant of a corner. And §8cr's one lead does not hold: it read the
lower-right quarter of page 936 as a fountain that "may be 66's". That
quarter is **69 % under the clock tower's own faces** — the triangles of
its pyramid roof, whose apex sits on the apex of the picture. Looked at
again, the picture is a pyramid, lit: the tower's roof, not a fountain.

### The seam score, and where it can be believed

Where an object's UV faces end, its own page tends to change colour. The
score is how often the palette index changes across the edges of the
faces, over how often it changes anywhere on the page at the same
distance; above one, the page has seams where the object has edges.

The control is every pairing already established, each object ranked
against all fourteen pages:

| | own page ranked first |
|---|---|
| the eight traffic vehicles | **8 of 8**, scores 1.88 to 2.85 |
| the four landmarks and the question mark | **0 of 5** |

So the score knows a drawn vehicle atlas — flat colour, hard outlines —
and knows nothing of a photographic page, which changes everywhere. It
can speak for object 28, a vehicle, and for no other bare object.

Object 28's best page scores **1.65** (page 748, the hatchback's). Every
vehicle scores at least 1.88 on its own page, and a vehicle on a *wrong*
page reaches 1.93. So 28 fits no traffic page as an owner fits its own.
Looked at: worn from the saloon's, the hatchback's or the sport utility's
page it reads as a plain car, because its faces follow the same plan —
roof over front and rear over side — at about twice a traffic car's size
(190 × 136 × 415 against 100 × 63 × 200).

### The verdict

| object | shape (§8cr) | page | what draws it |
|---|---|---|---|
| 28 | large wedge-nosed vehicle, 15 faces, laid out like a traffic car | **none in the directory** | nothing ~~read~~ (batch 702: the sources are whole) |
| 63 | skyscraper with a spire | **none in the directory** | only an edited save (§8dl) |
| 66 | fountain monument | **none in the directory** | only an edited save (§8dl) |
| 76 | flat square plate; its top is one whole page | **none in the directory**; the menus' 204 to 219 | ~~nothing read~~ the menus (§8ff) |

They are exported as they are, untextured: a page chosen for them would be
an invention.

### Corrections

- §8cr, "asset 936 carries a fountain in one quadrant and may be 66's":
  that quarter is the clock tower's roof, under object 62's own faces.
- §8dl, "what objects 63 and 66 are — and what the nine are — is not
  established": §8cr had named all eleven by shape. EXP-0020's "shape
  larger than the car" is the skyscraper, 779 units tall.
- STATUS's step for this section said objects 62 to 73 are otherwise car
  meshes: 62 to 67 are the six landmarks.

### Limits

One ROM, read statically. The inventory is the asset directory: a page
stored outside it — in a scene's own block, say — would not be seen. An
owned page could still be worn by a second object; the coverage says how
little room that leaves, not that it never happens, and a mesh may reuse
texels. The seam score is trusted on vehicle atlases only, on a control of
eight, and its margin for object 28 is narrow (1.65 against 1.88). The
prop sheet's pairing is still an inspection; its six props cover 26 % of
it, so most of that sheet is art no object in the bank uses. What the four
objects were for is not established.

## 8do. What an opponent wears: its page as stored, and a paint drawn at random

The player's car is modelled from its save to the race (§8dm). The other
cars of a race come from the opponent table at `rom:0x77C750`, of which
§8cz had read two fields of six. This reads the rest, the code that uses
them, and three races. `scripts/probe_opponent_dress.py`; EXP-0022 with
`--race`; `--export` writes the eighteen opponents as GLB.

### The table

Eighteen records of 12 bytes. The literal `0x0877C750` is loaded at four
places, and between them they read five of the six halfwords:

| field | holds | read by |
|---|---|---|
| `+0` | the asset, 752 to 769 in order: a raw 128 × 100 page | the race set-up, to the record's `+0x48` |
| `+2` | the mesh number | the race set-up, to `+0x36` |
| `+4` | a car, 0 to 17 | the race set-up, to `+0x89` |
| `+6` | 0, 1 or 2 | **nothing found**: none of the four readers reads it |
| `+8` | a word, 20 in all eighteen | `0x081010D4`, only in the race that lends the player a car |

The car at `+4` is not always the car whose mesh `+2` names: in records 6,
7 and 15 they differ (mesh of car 5 with car 7, of car 8 with car 5, of
car 6 with car 3). The page fits the **mesh** — all eighteen were drawn and
read as cars (`--export`) — so `+4` is what the opponent drives as, not
what it looks like.

### The set-up: no copy, no parts, no spoiler

The slot loop at `0x08103C8C` runs over the four slots of a race. For a
slot that is not the player's, in an ordinary race:

```
08103e34  ldr   r1, [sp, #0x10]     ; the race's first record
08103e36  subs  r1, #1
08103e38  add   r1, sb              ; + the slot, 1 to 3
08103e3a  strb  r1, [r7]            ; -> the slot's byte at 0x03006168
08103e44  ldrh  r1, [r0, #4]        ; the table's car      -> +0x89
08103e4a  ldrh  r1, [r0, #2]        ; the table's mesh     -> +0x36
08103e4e  ldrh  r0, [r0]            ; the table's asset    -> +0x48
08103e54  movs  r1, #2 ; orrs       ; flag 2: always near (§8da)
```

and, for every slot, `str r0, [r5, #0x3c]` with r0 = 0 clears `+0x84`, the
pointer to a staged atlas. The player's set-up then stages its own; nothing
stages an opponent's. So an opponent has **no copy of its page in RAM**:
there is nothing for the part routines to paste into, and it is drawn from
the page as the cartridge stores it. Its second object is zero (§8dl). What
looks like a vinyl or a scoop on an opponent is painted into its page.

Opponents are **consecutive records**: first + slot.

### The colours: three rows, two of them drawn at random

Each page paints its body from one palette row, and which one is the
record modulo 3 — read off the texels of all eighteen pages:

| record mod 3 | body row | pages |
|---|---|---|
| 0 | `0xA0`–`0xAF` | 6 |
| 1 | `0xB0`–`0xBF` | 6 |
| 2 | `0xD0`–`0xDF` | 6 |

Three consecutive records are therefore one car on each row. The race
fills the rows at `0x08100F84`:

```
08100f84  bl    0x08143ecc ; bl 0x0814e85c with r1 = 17   ; a random 0..16
08100f90  (the same again)                                ; another
08100fa4  cmp   r4, r6 ; ... adds r0, r4, #1 ; modulo 17  ; step off the player's car number
08100fc0  ldr   r0, =0x0877c72c ; ldrb r4, [r1]           ; -> a paint, from a list of 17
08100fca  lsls  r1, r4, #5 ; adds r1, r1, =0x081f2338     ; that paint's record
08100fd0  movs  r0, #0xa0 ; movs r2, #0x10 ; bl           ; 16 halfwords to row A
08100fd8  ...             movs r0, #0xb0                  ; the other paint to row B
08100fe4  ... the player's car and paint ...  movs r0, #0xd0  ; the player's paint to row D
```

- **Rows A and B** each take one whole paint record, drawn at random from
  the 17 paints listed at `rom:0x77C72C`: 0, 1, 3, 4, 6, 9, 11, 13, 15, 32,
  33, 35, 36, 38, 43, 45, 47.
- **Row D is the player's paint.** Every third opponent wears the colour
  the player chose.
- **The glass is the player's too.** Every opponent page has texels on
  `0xC0` and on `0xD0`, the two entries the tint routine rewrites each
  frame from the player's tint and angle (§8dj).

The same routine, when `[0x030057D4]` is set — the race lends the player a
car out of this table — loads paints 0, 1 and 2 into the three rows and
does no drawing of lots.

### The paints' leading halfword

A paint record is loaded **whole**: sixteen halfwords to sixteen entries.
So the leading halfword, which the customisation spec found written
nowhere on the PAINTS screen, is entry 0 of the row. In row D the tint
routine overwrites it at once with the glass. In rows A and B it stays —
~~and **no opponent page has a texel on `0xA0` or `0xB0`**. It is loaded and,
on what is read here, shown by nothing.~~
**Batch 702:** true of the opponents' pages, not of the **traffic's**. Counted inside the models'
faces: the bus has 2,610 texels on `0xA0`, the saloon 1,054 and the hatchback 965; the pickup has
1,240 on `0xB0` and the delivery van 843. `Render_DrawSpan8` writes a texel as it is
(`src/game/render_span8.c`), so these take the first halfword of the two opponents' paints
(`src/game/race_open.c`).
**Batch 703: seen**, by `scripts/probe_traffic_paint.py`. It plays a race with heavy traffic, then plays it again on
copies of the cartridge where one halfword of the paint drawn for a row is magenta. The keys, the vehicles' places and
the page in video memory stay the same, and every pixel that changes is a texel of the entry that was changed:

| Vehicle | Entry | Pixels that change | What they are, as looked at |
|---|---|---|---|
| bus | `0xA0` | 533 | the upper part of an end wall, then the edge of the roof |
| hatchback | `0xA0` | 233 | the windscreen and the side windows |
| saloon | `0xA0` | 43 | the windows, and a line round the wheel arch |
| pickup | `0xB0` | 160 | the windscreen |
| delivery van | `0xB0` | 208 | the windscreen and the side window |

So the traffic has no glass of its own: its panes take the first colour, a mid-tone, of the paint that the race drew for
that row of the opponents. The second halfword, changed as a control, moves other pixels; a row never moves a pixel of
the other row's vehicles. Industrial Tour and Freeway, on mGBA; the ambulance and the fire engine have no such texel.

### EXP-0022: three races

The career's first drag race, left standing, read three times each:

| race | opponents, by record | rows A, B |
|---|---|---|
| one opponent | 12 | paints 43, 1 |
| three opponents | 9, 10, 11 | another pair of the list |
| three opponents, another seed | 6, 7, 8 | another pair of the list |

The three pairs seen are (43, 1), (15, 33) and (33, 35). Over 9 readings
and 21 readings of an opponent:

| | |
|---|---|
| the slot's byte is a record of the table, and the records are consecutive | 21 of 21, 9 of 9 |
| asset, mesh number and car are that record's | 21, 21, 21 |
| `+0x84` is zero: no staged atlas | **21 of 21** |
| second object is zero | 21 of 21 |
| flag 2 is set | 21 of 21 |
| rows A and B are whole paint records of the list | 9 of 9 |
| row D's fifteen shades are the player's paint | 9 of 9 |
| row D's entry 0 is still the paint's leading halfword | 0 of 9 |

### The export

`--export` writes eighteen GLB, each the table's mesh wearing the table's
page: geometry and texels from the cartridge, structurally valid, all
eighteen looked at on one sheet. **Their colours are a presentation**, and
the manifest says so: one bank of the track palette, the body row filled
with one paint of the seventeen (record modulo 17), untinted glass — where
the game draws the paint at random and takes the glass from the player.

### Corrections

- §8cz, "the pattern occurs nine times … each one's source was read": the
  nine are one instruction form. The slot loop above keeps record + `0x0A`
  in a register and stores the mesh number at `#0x2C`. §8dl's register
  sweep finds five such stores in the race set-up (`0x08103D08`,
  `0x08103D64`, `0x08103DCA`, `0x08103E20`, `0x08103E4C`), all writing a mesh
  number of the car table or of the opponent table, and seven on other
  structures. §8cz's conclusion — no store names the bare objects — stands
  on fourteen stores, not nine.
- §8dl's sweep forgot r0 to r3 wherever it resumed after an unconditional
  branch, and so **missed** those five until they were met by reading the
  routine. It now runs under both readings of a jump. For the second
  object the two agree: the same eleven halfword stores.
- Customisation spec §2c and item 8, "what reads the leading halfword is
  undecoded": the race's row loader reads it, as entry 0 of a row.

### Limits

One ROM, an emulator, one event, three races, two seeds; the opponents
stand still. That an opponent is drawn from its page in ROM is the zero at
`+0x84` and the page being stored raw: the walker's read of the directory
record was not followed for an opponent, and the page was not altered to
see the screen change. Field `+6` has no reader among the literal's four
sites; a reader reaching the table another way would not be seen. What
picks a race's first record, and the track palette's bank, were not read.
~~The race that lends the player a car (`[0x030057D4]`) was read, not run.~~
(§8dp: it is the link's race, and its set-up is run by setting the word.)
The export shows one paint an opponent; the game shows any of seventeen,
or the player's.

## 8dp. The race that lends a car is the link: everybody drives a table car

§8do read a second branch in the race set-up, taken when `[0x030057D4]` is
set: the *player's* slot is filled from the opponent table too. No walk of
this project had set that word. This finds what does, and runs the branch.
`scripts/probe_opponent_dress.py --link-flag`, EXP-0023.

### What sets the word

The address is loaded at 87 places. A search for a store through one of
those loads finds ten: the boot's zero, five clean-ups in the link module
that each store a register beside the same reset of the block at
`0x03006520`, one store of a value just loaded (`0x081225FA`, not
followed), and three stores of the constant **1**. One of the three is in
the race module, at `0x0810263C`, after two calls into the link module that
test the session's state. The other two are the same four instructions:

```
0810957e  bl    0x08133c18
08109582  ldr   r1, =0x030057d4
08109584  movs  r0, #1
08109586  str   r0, [r1]            ; and again at 0x081098ea .. 0x081098f2
```

`0x08133C18` is in the serial driver, and begins by writing `0x2000` to
`SIOCNT` (`0x04000128`): the multiplayer mode of the link port.

```
08133c1c  ldr   r0, =0x04000128
08133c1e  movs  r2, #0x80 ; lsls r2, r2, #6
08133c24  strh  r1, [r0]
```

Just before its call, the first setter zeroes a 16-byte block at
`0x03006520` and copies into it the eight bytes of the profile's **name**
from `0x03005530` — the first thing one console tells the other. So the
word is "**a link session is open**", and the lent-car race is the game's
multiplayer.

That fits what a link needs. A player's own car is an atlas staged in RAM
from a save's eleven fields (§8dm); none of that can cross the cable in a
record index. In a link both players drive one of the eighteen stored
pages.

### What the branch does, forced on one console

A linked race needs two consoles (save spec §5ap to §5as ran one, by
hand, for other questions). What the set-up does with the word can be seen
on one: on the career event's own screen, before the press that loads the
race, the word is **set to 1 by hand** — the only write — and every frame
from there is read. Three runs, three cars chosen in the career garage:

| the player's car | its slot's byte | asset | mesh number | car `+0x89` | `+0x84` | second object | frames |
|---|---|---|---|---|---|---|---|
| 0 | 0 | **752** | 7 | 3 | 0 | 0 | 50 |
| 6 | 6 | **758** | 11 | 7 | 0 | 0 | 63 |
| 14 | 14 | **766** | 75 | 17 | 0 | 0 | 63 |

Each row is the table's record of that number, field for field
(`rom:0x77C750`): **the record is the car the player came with**. For as
long as the race exists the six things the slot loop settles — a record of
the table, its asset, its mesh number, its car, no staged atlas, no second
object — hold in every frame: 50 of 50, 63 of 63, 63 of 63.

The colours follow a frame or two later, read from the palette's shadow
copy (the pointer at `0x0300594C`; the screen is still faded out): rows A,
B and D hold **paints 0, 1 and 2**, whole, and the table's word at `+8`,
20, is in the game context's `+0x373`. With those two, all eight hold in
48, 62 and 62 frames.

The other three slots keep whatever records their bytes last held (9, 10
and 11 here): in a real link they would be the other players'.

### And then the game looks for the cable

About 63 frames after the slots are filled the race is dropped and the
screen reads

```
MULTIPLAYER
CHECK GAME BOY ADVANCE GAME LINK CABLE AND BATTERIES
```

looked at once; two of the three runs reach it inside the frames watched
(the screen byte goes to 19). That the game answers a word set by hand
with the link's own error is the running half of the static reading.

### Corrections

- §8do, "the race that lends the player a car … was read, not run": it is
  the link's race, and its set-up is run above.
- §8do's reading of that branch said the player's record is
  `[0x03005944]`. In the slot loop it is the **slot's byte**; the word at
  `0x03005944` is written from that byte later (`0x08103EF4`) and by the
  link's car list (`0x0810DB58`), and stayed 0 in all three runs.
- §8dk named screen 19 as PERFORMANCE. The link's error is shown with the
  screen byte at 19 as well: 19 is not PERFORMANCE's alone.

### Limits

**No linked race was run.** One console, one word written by hand: this
shows what the set-up does when the word is 1, and the static reading
shows who sets it; that a real link reaches the same state is the join of
the two, not an observation. The race existed for about a second, faded
out, so no car was seen on screen and nothing drawn was compared. Two
things the code does later in a linked race were read and not seen: the
paint word set to the car number modulo 3 (`0x0810274A`) and
`[0x03005944]` taking the slot's byte — both were still 0 when the race
was dropped. Which of a link's players gets which slot, and what the other
consoles send, were not looked at. The stores are those one pattern finds —
a load of the address, then a store through that register within eight
instructions; the five clean-ups and `0x081225FA` were not read through.

## 8dq. The ledger: every asset and every object, with its owner and its export

Sections 8cr to 8dp each named some assets for the question they were
asking, and §8dn gave an owner to the 63 *large* ones. Nobody had put the
whole directory and the whole bank in one table. This does: 1,009 assets
and 78 objects, one row each — what names it, what kind of thing that makes
it, which exported file carries it. `scripts/build_asset_ledger.py`; a
static reading of the cartridge, crossed with a listing of `assets/`.

### One rule for an owner

An asset's owner is the table, the flag or the instruction that names it.
Nothing is decided by looking at the picture, except the prop sheet, which
stays labelled as inspection (§8cr). Every record gets exactly one kind;
the tool refuses a record two sources claim.

| Kind | Assets | Count | What names it | Export |
|---|---|---:|---|---|
| car atlas | 2–20 even, 202–208 even, 940–943 | 18 | the car table, `rom:0x784888` | textured GLB, colour image |
| far picture | 3–21 odd, 203–209 odd | 14 | the record after a car's atlas, by the walker's rule (§8da) | colour image |
| opponent page | 752–769 | 18 | the opponent table (§8do) | textured GLB |
| traffic page | 744–751 | 8 | the traffic table for seven, order with a control for 751 (§8cz) | textured GLB |
| prop sheet | 932 | 1 | **inspection only** (§8cr) | textured GLB |
| landmark page | 936–939 | 4 | scenery placements (§8cr) | textured GLB |
| question mark page | 1008 | 1 | one instruction of a car menu (§8cz) | textured GLB |
| sprite | 998–1007 | 10 | storage flag `0x10`; seven of them placed (§8cr) | GLB card |
| rim | 154–172 | 19 | part table, pairs 36–54 (§8df) | colour image |
| vinyl | 173–201, 892–931 | 69 | part table, pairs 62–103 (§8dg) | colour image |
| livery | 34, 35, 466 | 3 | part table, cars 0 and 7 (§8dg) | colour image |
| front bumper | 312 in 13 cars' blocks | 312 | part table, pairs 0–11 | index image |
| rear bumper | 312 in 13 cars' blocks | 312 | part table, pairs 12–23 | index image |
| side skirt | 78 in 13 cars' blocks | 78 | part table, pairs 24–29 | index image |
| hood scoop | 22–27 | 6 | part table, pairs 30–35 | index image |
| roof scoop | 28–33 | 6 | part table, pairs 55–60 | index image |
| neons | 933–935 | 3 | part table, pair 61 | index image |
| stub, named | 0, 36–63, 462–465, 467–470, 472–515, 772–795 | 105 | part table, at (−1, −1) only | index image |
| stub, unnamed | 1, 348–353, 471, 624–629, 684–689, 770, 771 | 22 | **nothing read** | index image |

The counts add to 1,009. **987 assets have an owner; the 22 that do not
are all 2 × 2 records.** No image larger than four texels is unowned, so
the directory holds no menu art, no preview and no page waiting for a
mesh: it is the cars, what is pasted on them, and fourteen pages and ten
sprites for the world.

"Index image" is not a gap for the six kinds that carry it. A bumper, a
skirt or a scoop is stored in the car's own shades — `0x00` to `0x1F`, the
two ramps the set-up moves to the paint and the glass (§8dg) — so on its
own it has no colour; the neons' strips take the colour of the neon
chosen. They are exported as stored, and `dress_atlas` pastes any of them
on its car.

### The part table, pair by pair

913 of the 1,009 are named by the part table: 18 cars of 104 pairs, each
pair a run of the 3,168 placements. Read whole, three things show that the
range-by-range reading of §8dg did not need.

**A placement at (−1, −1) is the table's "nothing".** The paste skips it.
434 placements are there, 266 of them naming a 2 × 2 record — and **every**
placement of a 2 × 2 record is there: 105 stubs, none ever drawn. The
other 168 name a real image from a car that does not take it. No image is
named *only* that way: each of the 808 is drawn on at least one car.

**Thirteen cars have a body kit; five have none.** Cars 0 and 7 are the
livery cars (§8dg). Cars **4, 9 and 13** are new here: their thirty
bumper and skirt pairs all name asset 0 at (−1, −1), so no bumper and no
skirt choice draws anything on them, while their scoops, neons and vinyls
are placed like any other car's. That leaves 13 cars × 24 = 312 bumper
images each way and 13 × 6 = 78 skirts. The eighteen cars carry thirteen
distinct names (`TEXT_CARNAME`), and the five without a kit are exactly
the five that share a name with another car: 0 and 4 with 3, 9 with 2,
7 with 5, 13 with 8. ~~Whether the garage offers those five the menu at all
was not looked at.~~ It was, in §8dz: cars 4, 9 and 13 get the AERODYNAMICS
list with its three body-kit rows greyed, and cars 0 and 7 get no VISUAL menu.

**The table partitions its placements, but for one slip.** 3,166
placements are named by exactly one pair. Placement 2024 is named by two —
car 1's vinyl 17 and car 4's — and placement 2231, which sits in car 4's
run between its vinyl 16 and its vinyl 18 and holds the same asset 892 at
(7, 151), is named by none. Car 4's pair points at car 1's placement,
(0, 153): by the table, car 4 wears vinyl 17 seven texels to the left and
two below where its own record would put it. ~~Read, not run.~~ Run in
§8ea: the game draws placement 2024, as the table says.

**Where the 22 unnamed stubs sit.** Six after each of the blocks of cars
14, 15 and 16 (348–353, 624–629, 684–689); two before car 0's second run
(770, 771); one where car 7's second skirt would be (471 — the pair names
the livery, 466, a second time); and record 1. Position is all that is
known of them.

### The 78 objects

| Class | Objects | Drawn by | Page | Open |
|---|---|---|---|---|
| car | 0–27, 68–75 | the car table | its car's atlas | — |
| spoiler | 43–61 | a profile's spoiler byte, as a car's second object (§8dd) | ~~the texture slot after its car's — **not read**~~ its car's page (§8dr) | ~~**all 19**~~ — |
| traffic | 29–36 | the traffic table, 29–35 | 744–751 | 36: drawn by nothing read |
| prop | 37–42 | nothing ~~read~~ (batch 702) | 932, by inspection | ~~all 6~~ — |
| landmark | 62–67 | placements, for 62, 64, 65, 67 | 936, 937, 939, 938 | 63, 66: no page, drawn only from a save edited by hand (§8dl) |
| other | 28, 76, 77 | a car menu, for 77 | 1008 for 77 | 28, 76: no page, drawn by nothing |

48 objects are closed and 30 are open. The 30 are two different things.
Eleven are the objects nothing read draws (§8dl); of those, seven have a
page anyway and four have none in the cartridge (§8dn). ~~Reading the game
further can only close them by finding a path that draws them.~~
**Batch 702:** the sources are read whole and hold no such path: the cartridge draws none of the
eleven, 63 and 66 apart from an edited save (§8dl). The augmented build shows 36 to 42 ([its
table](../docs/NFSU2_AUGMENTED_BUILD.md)).

**The nineteen spoilers are the other kind, and the ledger's one real
gap.** The game does draw them, on any car, from the garage's menu. The
walker takes the second object's texture from the slot after the car's
(`+0x88` plus one, §8cz) ~~and what fills that slot has never been read —
§8dc left "what assigns a texture slot" open. So the spoilers are
exported plain, and no export shows a car with one.~~ **Read in §8dr**: the
slot is a transform, the page is the car's own, and the nineteen are
exported textured — 67 closed, 11 open. Their UV faces all lie
inside 0.47–0.57 across and 0.48–0.62 down: a small patch of whatever
page that slot holds.

### Crossed with the export tree

Against `assets/` as regenerated: all 1,009 assets have their index
image; each of the 60 pages a mesh wears is on at least one GLB; each of
the 105 images whose colours are the cartridge's own — far pictures, rims,
vinyls, liveries — has a colour image. All 78 objects have a plain GLB and
the 55 with a page a textured one. Nothing the ledger calls closed is
missing a file; the tool writes `assets/ledger.json`, one row per asset
and per object, and `assets/REGISTRE.md`, the same in two tables.

### Corrections

- The texture spec's §3b.2 said the directory's remainder was "menu art,
  previews, rims and vinyls". There is no menu art and no preview in it:
  the remainder is the part table's.
- It also said what draws through the 18 pages of 128 × 100 "is not
  established", and that purpose was known "for 18 and 16" assets. Both
  struck there: §8do named the opponents, and the count is 987.
- The README's first priority still read "the role of the 23 remaining
  objects … no role decoded". Struck: all 78 have one since §8cr.

### Limits

The ledger covers the asset directory and the model bank, nothing else.
The world's own pages, the screens' pictures, the tracks, the audio and
the strings are other stores with their own exports (the asset index
counts 28 sets); how much of the 8 MiB the known stores add up to was not
measured. An owner is a static reading: "drawn" means a pair places it,
not that a frame showed it. The export columns list files by name and say
nothing of their content. The slip in car 4's vinyl and the three cars
without a kit were read from the table and not looked at in the garage.

## 8dr. The page a spoiler wears: its car's — the "texture slot" is a transform

§8cz read in the entity walker that a second object is drawn "from the
next texture slot (`+0x88` plus one)", and the ledger of §8dq left the
nineteen spoilers open because nobody had read what such a slot holds.
Read, it holds no texture at all. `scripts/export_spoilers.py`, EXP-0024.

### What the walker does with `+0x88`

The mesh branch ends in a loop over the record's one or two objects
(`0x0814AF38`), and the slot is used in exactly one place:

```
0814af48  ldrh  r3, [r2, r0]          ; this object's slot
0814af4c  ldr   r1, [r6, #0xfc]       ; a table of the renderer context
0814af50  add   r3, r3, r3, lsl #1
0814af54  add   r1, r1, r3, lsl #4    ; table + 48 * slot
0814af58  str   r1, [sp, #0x84]       ; the drawer's argument, +0x3C
```

The drawer's first call, `0x0814CD58`, loads twelve words from that
pointer and uses them on every vertex:

```
X = m9  + (x·m0 + y·m3 + z·m6 >> 14)
Y = m10 + (x·m1 + y·m4 + z·m7 >> 14)
Z = m11 + (x·m2 + y·m5 + z·m8 >> 14)      ; then the reciprocal of Z
```

So an entry is **a transform**: a rotation of nine words in 2.14 and a
translation of three, 48 bytes. `+0x88` is a record's **transform slot**,
and "`0xFF`: skipped" (§8db) means a record that has been given no
transform.

The page is another matter, and it is settled **before** the loop, once
per record. The walker takes the directory record of the asset at
`+0x48`; with flag `0x08` the pixels are the staged copy at `+0x84`,
otherwise the cartridge's own; and it writes the pixel pointer, the
width's log2 and the height into the drawer's argument block
(`0x0814AEE0`–`0x0814AF34`). The loop then changes two things only — the
object and the transform. **Both objects of a record are drawn from the
same page: a spoiler wears its car's atlas.**

### Where the second transform comes from

`0x08131580` is the car's own routine: it builds the car's transform into
the entry it is handed, and keeps a pointer to the entry 48 bytes on
(`adds r0, #0x30` at `0x08131598`). Its last lines:

```
0813181e  mov   r0, sb ; adds r0, #0x64 ; ldrsh r0, [r0, r2]
08131826  cmp   r0, #0 ; beq  done           ; no second object: nothing more
0813182a  ...  movs r2, #0x30 ; bl 0x08144ee8 ; copy the car's 48 bytes into the next
08131836  vector = (0, [car + 0x32], [car + 0x30])   ; two signed halfwords
0813184a  bl    0x081449b0                    ; vector through the car's transform
08131852  next.translation = result
```

with `car` the record of the car table as the game addresses it —
`0x087848A0 + 0x4C × car`. (The exporters read the same table from
`0x784888`, 0x18 bytes early; there the two halfwords are at `+0x48` and
`+0x4A`.) So the entry after a car's is **the car's transform moved to
one point of the car**, (0, y, z) in the car's own model units: the
spoiler's anchor. It does not depend on which spoiler is carried.

| car | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| y | −50 | −43 | −43 | −46 | −46 | −40 | −45 | −47 | −44 |
| z | −63 | −53 | −57 | −58 | −58 | −52 | −60 | −60 | −63 |

| car | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 |
|---|---|---|---|---|---|---|---|---|---|
| y | −47 | −43 | −47 | −44 | −47 | −67 | −44 | −47 | −45 |
| z | −60 | −63 | −63 | −63 | −60 | −39 | −60 | −60 | −60 |

Native y grows downward and z toward the nose: every anchor is on the
centre line, 40 to 67 units up and 39 to 63 behind the car's origin.
Car 14, the hatchback, carries it highest and furthest forward; drawn, it
sits on the roof's rear edge, and the others on the boot lid (the sheet
`--sheet` draws was looked at).

### In the running game (EXP-0024)

A save with a spoiler planted, shown in the career garage and then raced,
four times: cars 0, 7, 6 and 14 with spoilers 1, 7, 19 and 12. Every
record with a second object is read with the entry its slot names and the
entry after it.

| | readings | second object is the spoiler | the rotation is the car's | the entry is the model's, to the integer |
|---|---|---|---|---|
| garage | 12 | 12 | 12 | 12 |
| race | 24 | 24 | 24 | 24 |

"The model" is `second_transform`: the car's twelve words, with the
anchor put through them by the routine's own arithmetic.

**And on screen.** In a standing race the camera is behind the car. Five
walks of the same event, read at the same frame, differing only by a poke
held for twelve frames:

| | pixels that change |
|---|---|
| spoiler 19; texels [120, 96, 147, 123) of the staged atlas filled with one index | **79**, in the box (105, 123)–(133, 128): the spoiler |
| spoiler 19; the atlas's rows 0 to 165 filled, those texels left | 1,781 — the car |
| pixels both pokes change | **0** |
| no spoiler; the same texels filled | **0** |

That box of texels is where the nineteen spoilers' UV faces lie on a
256 × 200 page. Marking it repaints the spoiler and nothing else; with no
spoiler it repaints nothing, so no face of the car samples it. Each atlas
carries the spoiler's art in its own paint shades, which is why a spoiler
takes the car's colour.

### The export

`export_spoilers.py --export` writes, under `assets/native/models/`:

- `spoilers/` — the 19 spoilers, each wearing a car's atlas (car 2's);
- `cars_with_spoiler/` — the 18 cars, each with one spoiler as a second
  node translated to its anchor. Which spoiler is the exporter's choice
  (1 + car modulo 19): all nineteen stand at the same anchor on any car.

The ledger now closes the nineteen: 67 objects closed, 11 open — the
eleven nothing read draws.

### Corrections

- **§8cz, rule 4** and **§8dd** said the second object is drawn "from the
  next texture slot". It is drawn from the next **transform**; its page is
  the record's. Struck there. The same name was carried into §8db, §8dc,
  §8dl, STATUS, the sector-world knowledge card and the tools'
  comments; wherever "texture slot" stands for `+0x88`, it is the
  transform slot. `probe_opponent_dress.py` keeps the key `texture_slot`
  in its report, for the files already written.
- **§8dq** called the spoilers' page "the texture slot after its car's —
  not read" and listed all 19 as open. Struck there.
- **The car table** was read from `0x784888` with records of 0x4C bytes.
  The stride is right and the base is 0x18 early: the game's own literal
  is `0x087848A0`. Every field the exporters use sits at the same place
  either way; what changes is where a record *ends* — the last 0x18 bytes
  of "car *k*" as exported are the first 0x18 of car *k* + 1 as the game
  sees it, and the two halfwords at exporters' `+0x48`, `+0x4A` are this
  car's anchor. The exporters' constants are left as they are.

### Limits

One ROM. The anchor was held in the game on four cars of eighteen, one
spoiler each, at rest; the on-screen control is one car, one spoiler, one
frame. What **assigns** a record its transform slot is still not read
(§8dc), nor why the sign of `+0x64` alternates in a race. The lone
spoilers are shown on one car's atlas; the patch differs slightly between
cars (four variants of the box over the eighteen atlases) and its colours
follow the paint. The 342 pairs of car and spoiler are not all exported.

## 8ds. A map of the cartridge: 93.2 % read by a store, 5.6 % padding, 1.2 % open

§8dq and §8dr closed the asset directory and the model bank. "All the
assets" was still a claim about two stores, with no count of the 8 MiB
behind it. This lays every store the project's tools read end to end over
the image and looks at what is left. `scripts/map_cartridge.py`; a static
reading, writing `output/cartridge_map.json` and `output/cartridge_map.md`.

### How a byte is counted

Each store gives its own ranges. A range is **computed** when a tool
derives it from the cartridge's own tables — a directory's offsets, a
header's counts, a pointer array, a law the bytes obey — and **declared**
when it is an address and a length a tool holds as a constant. What no
range covers is a gap; a gap is cut wherever one byte repeats 256 times or
more, and a piece of one repeated byte is **padding**. Every other piece
of 256 bytes or more is **open** and is listed.

| | bytes | share |
|---|---:|---:|
| covered by a store | 7,818,035 | 93.2 % |
| — of which computed | 7,388,047 | |
| — of which declared | 431,785 | |
| padding | 470,451 | 5.6 % |
| open, in 42 gaps of 256 bytes or more | 98,985 | 1.2 % |
| open, in shorter gaps | 1,137 | 0.0 % |

The four rows of counts add to 8,388,608. (Computed and declared add to
1,797 bytes more than "covered": the bytes two ranges both hold.)

### The stores, in the order the cartridge keeps them

| From | Store | Bytes | How it is measured |
|---|---|---:|---|
| `0x000000` | header and start-up stub | 464 | declared |
| `0x000210` | **sound effects**: a count, 24-byte records, the waveforms | 237,751 | the directory's own offsets and lengths |
| `0x03A2C8` | **nine modules** | 36,660 | each from its magic to the next |
| `0x0431FC` | **instrument table and samples** | 756,856 | the table's lengths, laid end to end |
| `0x0FBE74` | **code**: Thumb, the renderer's ARM block, Thumb helpers | 344,772 | declared — from the last sample's end to the menus' pictures |
| `0x150138` | **the menus' pictures** (scene 4's screens): tiles, palette block, directory, groups, items | 599,100 | the picture directory; 14 compressed pictures at their stream's length |
| `0x1E25F8` | **the race's screen pictures** (scenes 0 to 3), with the paint and neon ramps in their palette block | 76,716 | the picture directory |
| `0x1F51A4` | **asset directory**: 1,009 images, then the records | 1,517,236 | each record's offset to the next |
| `0x367858` | **model bank** | 78,047 | the object table's counts |
| `0x37A93C` | scene 4's pages, palette, directory, shading | 70,588 | its texture directory |
| `0x38BDF8` | **the world's pages**, then palettes, directory, shading | 2,953,428 | the texture directory; a wall page by its line table |
| `0x65D0CC` | **five scenes**: sectors and boundary edges | 532,696 | sector counts and corner counts |
| `0x6DF258` | **32 tracks**: header, placements, runs, route points, gates, unused gate records | 353,176 | each header's counts; gates by self-numbering |
| `0x745D44` | **strings** the keyed table reaches, and the table | 73,609 | the 4,305 pointers |
| `0x75B738` | reciprocal table, bit lengths | 131,324 | by their own law (below) |
| `0x77C4EC`… | the small tables the specs name | 55,873 | declared |

Three things came out of doing the sum.

**The first megabyte is sound, not code.** `0x000210` to `0x0FBE74` is the
effects, the modules and the samples; the code begins at the byte after
the last sample. The ROM map's first row, "`0x000000`–`0x160000`, ARM/Thumb
code and mixed data", is struck.

**`0x150138` to `0x1DE018` is the menus' pictures.** Four rows of the ROM
map — "low-entropy runs", "an LZSS stream, not the car's", "high entropy,
unresolved", "structured numeric tables" — were pieces of one store: the
226 pictures of scene 4's screen directory, 14 of them LZSS streams.

**Two tables were sized by the law their own words obey.** The mesh
drawer's divide reads `0x75B738`: word *k* is 2²⁴ / (*k* + 1), and that
holds for **32,767** words — to `0x77B734` — where 256 bytes follow that
are each the bit length of their own index. Both lengths are counted, not
taken from the code's bound (`cmp r3, #0x6000`), which stops well short.

### What is open

| From | Bytes | What is known |
|---|---:|---|
| `0x73C7E8` | 38,236 | ~~**an image store coded row by row**; four car-menu routines hold its address (literal pools at `0x10BF44`, `0x10C71C`, `0x10C85C`, `0x10CBB0`). Not read~~ read in §8du: the title screen's film, nine frames of changes to car 2's atlas, 38,199 bytes |
| ~~32 gaps in the gate slots~~ | ~~29,832~~ | ~~records past a track's gate list, numbered out of order~~ read in §8et: each track's second line set, then its erased lines |
| ~~`0x754F93`~~ | ~~7,961~~ | ~~text the keyed table does not reach: driver names, legal lines, credits~~ read in §8eg: drivers, credits, nicknames; 462 bytes of the code's constants stay open from `0x756CDE` |
| `0x784DF8` | 6,176 | words after the car table |
| `0x78D94C` | 4,004 | the menus' own tables, after the screen table |
| `0x78C22C` | 3,896 (in three pieces of 349, 763 and 1,440 since §8dw read the tables between them) | small tables between the traffic pairs and the event schema |
| ~~`0x78B490`~~ | ~~3,456~~ | ~~"need translation", then pointers to driver names and small records~~ §8eg counts the drivers' and nicknames' runs and the credits' tables; 320 bytes stay open from `0x78B4D8` and 624 from `0x78BFA0` |
| `0x77B834` | 3,256 | the music's pointer table and the sound ids' tables, then tables up to the track lists |
| `0x786C60` | ~~1,260~~ 1,028 from `0x786D48`, since §8dw read the states' two tables | Thumb entry points and constants before the string table |
| `0x7574AC` | 652 | the audio engine's banner and rate tables |
| ~~`0x37AA44`~~ | ~~256~~ | ~~between scene 4's strip and its two pages~~ read in §8ev: the second half of scene 4's sky gradient |

A note says what was seen at the address, not what the bytes are for.
Only the first row looks like an asset nobody has read: its bytes open
with eighteen empty rows — `NN 03 00 80 00 80` — and go on as rows of
runs and literals in the world's palette indices.

**A track's gate slot is 256 records and mostly unused.** Each of the 32
gate tables sits in a slot of `0x1800` bytes. After the gates come records
numbered out of order — on track 0: 0, 1, 36 to 46, 15 to 26, after a
list of 27 — and then a filler record, four words of `0x7FFFFFFF` and
eight bytes of `0xCD`, to the slot's end. The filler is counted as part of
the track store (computed: every record compared with the filler); the
out-of-order records are left open. They look like what a longer, older
list left behind; that is a reading of their numbers, not a result.

*Corrected in §8et:* the out-of-order records are the track's second
line set, which the game reads up to the first record that opens with
`0x7FFFFFFF`; the numbers are path points, not record numbers. The
records after that mark are erased lines.

**The track directory's last four words are not a 33rd track.** 164 words
are 32 groups of five and four more; the four equal the first four words
of track 10's group.

**The zeros start at `0x78E8F0`**, not `0x790000`: 464,656 bytes to the
end of the image.

### Read is not exported

The map says a store is *read*. Set against the asset index, one store is
read and not exported: **the screens' pictures** — 226 in the menus'
directory and 155 in the race's, 675,816 bytes with their directories —
are drawn into fourteen whole-screen renders by
`extract_screen_layout.py --render` and ~~never written one by one. That,
and the row-coded store at `0x73C7E8`, is the 2D art still to convert.~~
were never written one by one — until §8dt, which writes all 381. ~~The
row-coded store at `0x73C7E8` is the 2D art still to convert.~~ That store
is read in §8du.

### Overlaps

Two stores claim the same bytes in one place only: the paint ramps and the
neon ramps (§8dh) lie inside the race screens' palette block — the same
bytes under two names. Inside one store, fourteen compressed pictures
read 1 to 15 bytes into the next, as §8de found the asset directory's
streams do.

### Corrections

- ROM map: "`0x000000`–`0x160000` code and mixed data", the three rows
  for `0x162A00`–`0x1D0000`, "`0x790000`–`0x800000` zero padding" and
  "where the music and sample data live is unresolved" — struck there.
- `build_car_texture.GARAGE_BACKDROP` runs `0x37A93C`–`0x38A93C`; scene
  4's own directory puts its two 32 KiB pages at `0x37AB44`–`0x38AB44`,
  0x208 bytes later (§8bp). The constant is left as it is — callers use
  it — and the map counts the directory's pages.

### Limits

"Covered" means a tool of this project reads the range by a rule; it does
not mean every field in it is named — a placement record has columns
nobody has read (§8j). The code is one declared range of 344,772 bytes:
nothing here checks that each byte of it is an instruction or a literal,
and a table inside it would not show. The "looks like" column is four
cheap counts and is wrong on small samples. One ROM.

## 8dt. The screens' pictures, one by one: 381 written, 180 in colours that are sure

§8ds found a store that is read and not exported: the two screen
directories, drawn into whole screens by `extract_screen_layout.py` and
never written singly. `scripts/export_screen_pictures.py` writes each
picture; EXP-0025 holds the menus' backgrounds against the running game.

### How a picture is stored

A screen directory is made of the asset directory's own 36-byte record,
and the record's storage byte at `+0x02` says how the pixels lie:

| Storage byte | Pictures | Stored as |
|---|---:|---|
| `0x04`, `0x14` | 168 | **OBJ tiles**: 8 × 8 tiles of four bits a pixel, one after another, `width / 8` to a row |
| `0x00` | 196 | **rows**, one byte a pixel |
| `0x40` | 14 | an **LZSS stream** of the asset codec, decoding to rows of one byte a pixel |
| `0x04` on a 2 × 2 record | 3 | a stub |

Two checks stand behind the first two rows. Every one of the 251 items the
sprite path draws (§8w) names a picture with bit `0x04`, and no other.
And in the menus' directory a picture of sprite size stored with `0x00`
is more coherent across its 8-pixel seams read as rows on 127 of 134, and
read as tiles on 7.

The fourteen compressed pictures are all 240 × 160: **the menus'
backgrounds** — the two menu backdrops, the title, the publisher's and the
developer's screens, the name-entry keyboard, the mini-games' panels, the
dyno's graph.

| | menus (`rom:0x1E0018`) | race (`rom:0x1F2B38`) |
|---|---:|---:|
| pictures | 226 | 155 |
| OBJ tiles | 17 | 151 |
| rows | 192 | 4 |
| compressed full screens | 14 | — |
| stubs | 3 | — |

### Whose colours

A picture stores palette indices. Where its colours come from differs by
kind, and so does how sure they are.

**An OBJ picture** takes sixteen colours of the scene's object palette —
the first 256 entries of the block at the descriptor's `+0x04` — in the
row its record names at `+0x20`. That was held at run time when the
layouts were decoded (`extract_screen_layout.py`, on the object palette
memory). 168 pictures.

**A background's bank is not in its record.** The menus' block at
`rom:0x1DE018` is sixteen banks of 256 colours, and a background's `+0x20`
agrees with the bank it is shown in on one of thirteen. The pairing is in
a table the front end keeps of its 42 screens, at **`rom:0x78D014`**:
eight bytes a screen, the background picture, then the bank.

```
0811e0d4  ldr   r4, =0x0878d014
0811e0d6  lsls  r0, r0, #3 ; adds r0, r0, r4 ; ldrh r1, [r0]
0811e0de  bl    0x080fe0dc                 ; decode picture r1 if its byte has 0x40
...
0811e0f4  ldrh  r0, [r0]                   ; the record's +2
0811e0f6  lsls  r0, r0, #9
0811e0f8  ldr   r1, =0x081de018 ; adds r0, r0, r1
0811e0fe  bl    0x080fcb98                 ; 512 bytes into the palette
```

| Background | Bank | Screens that show it |
|---|---|---|
| 1 | 1 | 27 of the 42 |
| 3 | 2 | 3, 12, 13, 14, 17 |
| 22 | 7 | 20, 21 |
| 72 | 9 | 23 |
| 80 | 10 | 31, 32, 36, 37 |
| 150 | 12 | 22 |
| 153 | 13 | 28 |
| 184 | 14 | 29 |

The table ends where the race-event schema begins (`0x78D164`); it was
336 bytes of §8ds's open gap at `0x78C22C`.

**Four more pairs are seen at the boot** (EXP-0025). The game is booted
and pressed on with A and START for 9,000 frames; every twelfth frame the
bitmap is compared with each background and the palette RAM with each
bank. A pair counts when all 256 entries of the palette are the bank's.

| Background | Bank | Samples | Best share of the bitmap that is the picture |
|---|---|---:|---:|
| 195 | 15 | 19 | 0.69 |
| 18 | 4 | 17 | 1.00 |
| 17 | 3 | 31 | 0.58 |
| 19 | 5 | 76 | 1.00 |
| 22 | 7 | 58 | 0.96 |

The last row is one of the table's pairs, shown by the game. Where the
share is under one the game draws over the background.

**Two backgrounds are left.** Picture 20 is in neither list; it is shown
in bank 6 — the directory's neighbours take 5 and 7, and bank 6 leaves it
smoothest — and the manifest marks that **inferred**. Picture 65 is
decoded by the race's set-up (`0x081016EA`), not by a menu, and is shown
~~in the track's first bank~~ in the first city's bank as a presentation: no
race loads the first of the five (batch 715; texture spec §7).

**A small 8-bit picture has no palette of its own.** It is drawn over
whatever screen needs it and takes that screen's bank; only three palette
entries are the same in all eight banks the table loads. ~~These 196
pictures are written as a **presentation**~~ (88 of them have a bank from
the code since §8dv; the rest are still a presentation): in bank 1, which 27 screens
load — or, where a picture has colours enough to measure, in the loaded
bank that leaves it clearly smoothest. Index 0 is written transparent:
entry 0 of every bank is `0x7C1F`, the blitters' key.

### The smoothness measure, and its control

"Smoothest" is the mean colour distance between touching pixels over the
mean distance between two pixels taken at random. On the twelve
backgrounds whose bank is known it picks the right bank of the twelve
loaded for **eight**, and misses the four that are flat panels and grids
(80, 150, 153, 184). So it speaks for drawn and photographic pictures,
and is used only to choose a presentation: the sixteen track maps come
out in bank 2 — the second backdrop's — and the four flags in bank 15.

### What is written

`assets/native/screen_pictures/menus/` and `race/`: each picture in
colour, and again under `indices/` as its stored indices in grey; and
`screen_pictures_manifest.json` with, for each, its storage, the palette
it is shown through and what that rests on.

| | pictures | colours sure | a presentation |
|---|---:|---:|---:|
| menus | 226 | 29 | 197 |
| race | 155 | 151 | 4 |

The race's 151 sprites decode to the same pixels `extract_screen_layout`
draws its screens from, on 151 of 151. Three sheets — the backgrounds, the
race's sprites, the menus' small pictures — were looked at.

### Corrections

- §8ds: "the screens' pictures … never written one by one". Written now;
  the map's export column says so, and its open total falls by the 336
  bytes of the screen table (98,649).
- `extract_screen_layout` calls the record's `+0x20` its palette bank. For
  an OBJ picture it is the object palette's row. For a background it is
  not the bank; what it is there is not read.

### Limits

~~201 pictures are in presentation colours: which screen draws each small
picture, and so which bank it really takes, was not read.~~ Read for half
of them in §8dv: 105 of the menus' pictures are now a presentation. ~~One background
is inferred~~ (read in §8dw: the routine that opens program state 6 passes
picture 20 and bank 6) and one shown in a palette that is a choice. The record's
`+0x20` on a non-OBJ picture, the screen table's words at `+4` and `+6`,
and what storage byte `0x14` adds to `0x04` are not read. A picture the
runtime selects by adding a widget's value to an item's base (§8x) is
exported like any other, with no note of which item it serves. One ROM.

## 8du. The store at 0x73C7E8 is a film: nine looks of the title screen's car

§8ds left one stretch of the cartridge that looked like art and that no
tool read: 38 KiB after the last gate table, whose address four car-menu
routines hold. It is not a set of pictures. `scripts/export_title_demo.py`,
EXP-0026.

### The code, from the routine

`0x0810BE80` draws one row. It takes the car's atlas record for its width,
the staged atlas of the player's slot as its destination, and an offset
into the store kept at `0x03006200`:

```
0810beb0  ldr  r2, [=0x03006200]          ; where the current frame starts
0810beb6  ldrb r0, [store + r2]           ; a record's first byte: its row
0810beba  cmp  r0, r4 ; beq found         ; the row asked for?
0810bec6  ldrb / ldrb / orrs              ; no: a 16-bit length at +1
0810bed4  adds r2, r0, r1                 ; skip 3 + length
0810bed6  adds r6, r6, r5                 ; and one row of the destination
...
found:    adds r2, #3
0810bef2  ldrb r0, [store + r2] ; adds r4, r4, r0     ; a skip
0810bef8  cmp  r4, width ; bge done
0810befe  ldrb r3, [store + r2]                       ; a count
0810bf12  ldrb / strb, count times                    ; that many texels
0810bf20  cmp  r4, width ; blt again
```

So a **record** is a row number, a 16-bit length and that many bytes, and
a row's bytes are **(skip, count, count texels)** repeated until 256
texels are passed. A caller (`0x0810C6DA`) moves the offset on by skipping
as many records as the atlas has rows — 200 — which makes a **frame**:
200 records, numbered 0 to 199.

Read that way the store is **nine frames, 1,800 records, 38,199 bytes**,
`0x73C7E8` to `0x745D1F`, every row ending exactly where its record does.
The 37 bytes after it are not a tenth frame.

| Frame | Offset | Texels |
|---|---|---:|
| 0 | `0x0000` | 2,277 |
| 1 | `0x0EDB` | 4,481 |
| 2 | `0x264E` | 3,397 |
| 3 | `0x3931` | 2,213 |
| 4 | `0x47FA` | 2,062 |
| 5 | `0x5630` | 2,761 |
| 6 | `0x68D7` | 2,273 |
| 7 | `0x780C` | 2,474 |
| 8 | `0x8824` | 1,927 |

All but 8 of the 23,865 texels are staged values of the paint, the glass
and the two vinyl ramps: a frame is written straight into an atlas that
has already been through the ramps.

### What the frames are

Each frame holds only the texels that **change** from one look of a car's
atlas to the next — including those that go back to bare paint when a
vinyl is taken off. Applied in order to car 2's atlas as the part model
stages it, they give nine looks, and each is the model's own
(`dress_atlas`, §8dg) for a set of choices:

| After frame | The look | Texels unlike the model |
|---|---|---:|
| 0 | vinyl 2 | **0** |
| 1 | vinyl 9 | 850 — **0** with the vinyl's bonnet piece 3 right and 1 up |
| 2 | vinyl 3 | 714 — 22 with its bonnet piece 18 left and 2 down |
| 3 | + front bumper 4 | the same 714 |
| 4 | front bumper 2 | 714 |
| 5 | + rear bumper 2 | 714 |
| 6 | rear bumper 1 | 714 |
| 7 | + side skirt 2 | 714 |
| 8 | vinyl 6 | **0** |

The bumpers and the skirt are the part table's to the texel: the count
does not move while they come and go, and the last look, with all four
kinds on, is exact. The film was made from the same art by the same
rules; **two vinyls sit elsewhere on the bonnet than the table puts them
today**, and under vinyl 3 the film carries 22 texels in the row just
below two of its pieces — a row more than the pieces have.

### In the running game (EXP-0026)

The game is booted, pressed on to the title screen, and left alone. In
the menus' world (mode 13), with car 2 staged, the offset at `0x03006200`
steps through the nine frame starts and `0x9537`, then begins again: a
loop of about 3,060 frames. Each time the offset moves on, the staged
atlas is read and compared with the atlas read when the frame began.

| | steps |
|---|---|
| read, over two passes of the loop | 17 |
| frames of the film seen | all nine |
| every texel of the frame is on the atlas afterwards | **17** |
| nothing else changed | **17** |
| on car 2, in mode 13 | 17 |

Both answers leave out the two wheel squares, where the game redraws the
rims as they turn (§8df): about 1,100 texels change there at thirteen of
the steps, and 4 to 177 texels of a frame fall inside them. Nothing was written to
the game.

So **left at its title screen, the game dresses car 2 in nine looks** —
three vinyls, two front bumpers, two rear ones, a skirt, a fourth vinyl —
~~each wiped in row by row~~ (§8er: the vinyls and the skirt are wiped in; the bumpers appear at once) from stored differences, without going through
the part table at all.

### What is written

`assets/native/title_demo/`: the nine frames as sparse pictures, the atlas
after each, and car 2 wearing each look as a GLB. The cartridge map
counts the store: 93.7 % covered, 60,413 bytes open in 41 gaps.

### Corrections

- §8ds called this "an image store coded row by row" that "looks like an
  asset nobody has read". It is read, and it is a film of differences on
  an atlas the project already exports; the map's note is removed.

### Limits

Which routine starts the film, the script that times its steps and the
wipe's order of rows were not read: the offset and the atlas were
watched, not the screen. Why two vinyls sit differently in the film than
in the part table is not known; that the film predates the table's last
edit fits and is not established. The base the frames are applied to is
the model's atlas with the stock rim; in the game the rims turn. The GLB
are in a race's captured palette, not the menus'. One ROM.

## 8dv. Which screen draws which picture: 45 more pictures in their own colours, 47 by a run

§8dt wrote the menus' 196 small 8-bit pictures through a palette that was
a choice: such a picture takes the bank of the screen that draws it, and
nobody had read which screen that is. It is read here from the code.
`scripts/read_picture_sites.py`, `scripts/export_screen_pictures.py`,
EXP-0027.

### The helpers, and what they are passed

Twenty-six routines hold the address of the menus' picture directory
(`0x081E0018`) and index it by one of their arguments times 36 — the three
instructions `lsls a, b, #3 / adds a, a, b / lsls a, a, #2`, with `b` a
copy of an argument register. For twenty-three the picture's number is
`r1`; for the three text drawers (`0x08107A70`, `0x08107B34`,
`0x08107C24`) it is `r0`, the "style", which is the font's picture.

They are called from **444 sites**. Walking back from each call to the
instruction that last set the register:

| What the site passes | Sites | Reading |
|---|---:|---|
| a constant — `movs`, or a literal | 428 | that picture |
| a constant added to something loaded | 12 | a **base**: the first of the pictures the site draws from |
| anything else | 4 | computed; not read |

Four of the bases are one idiom: `ldrb r1, [r4] / adds r1, #0x30` inside
a loop that stops on a zero byte. The bytes are a string of digits, so a
digit is its ASCII code, and `'0' + 0x30` is picture **96**: the ten
16 × 16 digits, 96 to 105.

### From a site to a screen, from a screen to a bank

A site lies in a function; a function belongs to every front-end screen
whose handler (the 42 entries at `rom:0x78D8A4`) reaches it by calls. The
call graph is the code's `bl`s, direct and through the `bx rN` veneers at
`0x0814E140` and `0x0814E15C`, ~~640 functions in all~~ (718 once a routine
reached only through a table counts as a function, §8dw). A called address
counts as a function only when it opens with `push {…, lr}`: a literal
pool that reads as a `bl` otherwise splits the function it lands in, and
did — the routine that draws a number was for a moment "reached by 41
screens".

The screen's bank is the screen table's (§8dt). So for each picture the
sites reach:

| Verdict | Pictures named by a constant | Pictures reached by a run |
|---|---:|---:|
| drawn where **one bank** is loaded | ~~33~~ 31: pictures 46 and 47 were given a screen that is not theirs (§8dw) | 39 |
| drawn under several banks that give its texels **the same colours** | 8 | 8 |
| drawn under banks that differ | 2 (the two fonts) | 1 |
| in a function no screen's handler reaches | 5 | — |

The second row is not a loophole. The nine digits 96 to 104 are drawn by
screens that load banks 9, 12, 13 and 14, and every palette index they use
holds the same colour in all four; the tenth, 105, uses one that does
not.

**A run** is a reading of the directory, not of the code: a base site
adds a variable to its base, and a picture is taken to be in the base's
run when every record from the base to it has the base's size. What the
variable can reach was not read, so ~~a picture settled only by a run is
marked so, and not counted as sure~~ — read in §8eh, and sure. (Nine of them were seen whole where
the run places them, in §8dx, and are.)

### On screen (EXP-0027)

The game is booted and wandered with a fixed list of twenty presses for
24,000 frames. Whenever the palette RAM is one of the sixteen banks and
the bitmap has changed, each of 164 small pictures is looked for in it —
every texel but the key equal, at one position.

| Picture | Seen under bank | Bitmaps | The code says |
|---|---|---:|---|
| 4 | 1 | 31 | bank 1 |
| 52 | 2 | 60 | banks 1 and 2, same colours |
| 55 | 2 | 60 | banks 1 and 2, same colours |
| 200 to 203 | 15 | 1 to 3 | ~~no site names them~~ named inline, in the state opened under bank 15 (§8dw) |

Three pictures the code settles are seen, each under a bank the code
gives; none is seen under another. The four flags of the language screen,
which no call site names, are settled by being seen. The walk met banks
1, 2, 3, 4, 5, 7, 10 and 15 and found few pictures: most menu screens draw
text over their pictures or show them clipped, and the search asks for
every texel.

### What changes in the export

| Menus' pictures | §8dt | now |
|---|---:|---:|
| colours sure | 29 | **74** |
| settled by a run | — | 47 |
| a presentation | 197 | 105 |

The 45 gained are 41 named by a constant and the four flags. The
manifest's basis says, for each, the screens and the bank.

### Corrections

- §8dt: "196 small 8-bit pictures … written as a presentation". 45 of
  them now have their bank from the code or the screen, and 47 more from
  a run; the count of presentations is 105, which includes the three
  stubs, the inferred background and the race's background.

### Limits

~~**96 of the 192 small pictures are reached by no site.**~~ 47 since §8dw,
which read five table sites and the inline ones. They are drawn
through data — a screen's own tables hold picture numbers the code loads
and passes on, which the four computed sites and the 262 calls through
`bx r3` are the visible edge of — and those tables are not read. The call
graph does not follow function pointers, so a function reached only
through one shows "no screen": 182 of the 444 sites are in such
functions, most of them calls of the text drawers, and five pictures are
named there only (34, 38, 39, 40, 44, from sites between `0x0810B41E` and
`0x08117D64`). "Reached by a screen's handler" is reachability, not
execution: a handler that can call a routine need not. The on-screen
search found seven pictures of 164. One ROM.

## 8dw. The picture numbers that pass through data: five tables, the record offsets, and the program's 26 states

§8dv left 96 of the menus' 192 small pictures reached by no call site and
supposed their numbers came out of tables. They do, and by two more paths
the walk-back could not see. `scripts/read_picture_sites.py`,
`scripts/export_screen_pictures.py`; static, with one control by eye.

### Five sites whose number comes out of data

Each was read by hand, and the tool pins the instructions the reading
rests on: an image whose code differs there is refused.

| Site | The number is | Pictures | Screen | Bank |
|---|---|---|---:|---:|
| `0x0811A900` | `0x6B` + a word of the nine at `rom:0x78C9A4` | 109–116, 147 | 22 | 12 |
| `0x0811A9DA` | `0x75` + a word of the nine at `rom:0x78C9C8` | 117–124, 148 | 22 | 12 |
| `0x0811C314` | `0xA8` + a word of the three at `rom:0x78CA68` + 0 or 2 | 168–171 | 28 | 13 |
| `0x0811CEEE` | `0xBB` or `0xBF` + a slot's value, 0 to 3 | 187–194 | 29 | 14 |
| `0x0811F218` | the halfword at `+0x08` of a track-table record | 204–219 | 3 and 17 | 2 |

The first two are one routine, `0x0811A78C`. It walks two tables of 400
bytes at `rom:0x78C389` and `rom:0x78C519` with one index that wraps at
400, takes the difference of two neighbouring heights plus 4, clamps it to
0..8 and looks the picture up. The eighteen pictures are slopes on a
grid, nine in red and nine in blue: the routine draws two curves, piece by
piece. §8dv had these two sites as bases 107 and 117 with a run that
reached nothing, because the pictures after a base are of several sizes.

At the third, the index runs 0 to 2 over the words 1, 0, 0 and the last
term is 0 or 2 by a comparison: four lamps, lit and dim.

At the fourth the variable is a slot of eight at `+0x5D0` of the state
block. One routine fills it, `0x0811D0E0`, called from two places, and
both mask what they pass with 3 (`0x0811D400`, `0x0811D434`), the value
returned by `0x08143ECC`. The eight pictures are the four buttons A, B, L
and R, twice — one set dim, one bright.

### The track table's `+0x08` is the circuit's map

§8ab left this field as "a per-circuit id, 204 to 219 … not decoded" and
refuted two readings of it. It is a picture of the menus' directory. The
routine at `0x0811F168` finds the track's record, loads the halfword,
does nothing when it is zero, and otherwise indexes the directory with it
— the same times-36 the helpers use, written inline — and hands the
record to `0x08102F18` with a matrix built from the frame counter: the
map turns. Sixteen pictures of 64 × 68, each named by two records, and
record *g* + 1 is track *g*:

| Picture | Tracks | Picture | Tracks |
|---:|---|---:|---|
| 216 | 0, 1 | 208 | 16, 17 |
| 217 | 2, 3 | 209 | 18, 19 |
| 218 | 4, 5 | 210 | 20, 21 |
| 219 | 6, 7 | 211 | 22, 23 |
| 204 | 8, 9 | 212 | 24, 25 |
| 205 | 10, 11 | 213 | 26, 27 |
| 206 | 12, 13 | 214 | 28, 29 |
| 207 | 14, 15 | 215 | 30, 31 |

The four maps of tracks 0 to 7 are straight strips. The manifest gives
each map its tracks (`map_of_tracks`). The routine belongs to screens 3
and 17, which both load bank 2 — the bank §8dt's smoothness measure had
picked for the maps as a presentation.

### A record offset added to the directory's address

Seventeen places name a picture with no helper called: `ldr r0,
=0x081E0018`, then a constant — `movs`/`lsls`, or a literal — added to
it, a multiple of 36. Sixteen are in one routine, `0x080FD5CC`, four
times each of pictures 200 to 203 in four branches: the flags of the
language screen. The seventeenth, in `0x080FDFC4`, is background 195.

### The program's 26 states

Above the 42 screens of the front end there is a table of states. Two
routines read it with the byte at `0x03006080`: `0x080FDF60` calls the
entry of the table at `rom:0x786C78`, **what opens a state**, and
`0x080FDF98` the entry of the table at `rom:0x786CE0`, **what runs it**.
Seventeen of the 26 have both; nine have neither.

| State | Opens | Runs | What the opening routine opens |
|---:|---|---|---|
| 0 | `0x080FECF8` | `0x080FDC60` | — |
| 1 | `0x0810C018` | `0x0810C9BC` | — (the title's film, §8du, is its neighbour) |
| 2 | `0x080FDFC4` | `0x080FD5CC` | background 195 under bank 15; the runner draws the flags |
| 3 | `0x0810CCAC` | `0x0810D064` | — (the runner is also screen 20's handler) |
| 4, 19, 20 | `0x0811DE1C`, `0x0811DEC4`, `0x0811DF3C` | `0x0811E020` | the front end: background and bank from the screen table |
| 5 | `0x080FEDC0` | `0x080FEE1C` | — |
| 6 | `0x0810A3FC` | `0x0810B794` | background 20 under bank 6 |
| 8 | `0x08109F98` | `0x08109D80` | background 1 under bank 1 |
| 13 | `0x0810DB24` | `0x0810DEDC` | — |
| 14, 15, 16 | … | … | — |
| 17 | `0x08114358` | `0x081143F0` | background 1 under bank 1 |
| 18 | `0x0810D358` | `0x0810D220` | background 19 under bank 5 |
| 25 | `0x08118098` | `0x08117B14` | background 1 under bank 1 |

**The openers.** `0x080FD2F0(context, picture, bank, r3)` fills the
context from a template at `rom:0x786BF8` (through `0x0810188C`), sets
`+0x30` to the bank's address — `0x081DE018 + bank × 512` — `+0x20` to
the directory and `+0x00` to the picture store, loads the whole palette
(`0x080FCB98`) and decodes the picture if its storage byte says LZSS.
`0x080FD3F4` is the same with bank 1 written in. State 2's own routine
passes the address of bank 15 to another loader (`0x08142938`).

So three background pairs are now read from the code: **20 → 6**, which
§8dt had inferred and could not see; 19 → 5 and 195 → 15, which the boot
had shown (EXP-0025). 1 → 1 the screen table already held.

### A function starts where a word points, too

§8dv took a called address for a function start. A routine reached only
through a table was then the tail of the function before it, and its
sites were given that function's screens. Every word of the image that is
a Thumb pointer to code opening with `push {…, lr}` is now a start: 120
such addresses, 75 of them new, and **718 functions** with three state
routines that save nothing.
A function that holds the address of a table of two or more such
pointers is taken to reach each of them (four tables, the states' two and
the screens' one excepted, since following those would give every screen
to every other).

This corrects two pictures. **46 and 47** — two lines of a copyright
notice — were "drawn by screen 20, bank 7" in §8dv: their sites are in
the routines of state 18, which the old reading had merged into screen
20's handler, the function before them.

### What a state's bank is worth: one control passes, one fails

A screen's bank is the one the front end loads for it. A state's is only
the one its opening routine loads; the state may load another before it
draws. Two states could be checked:

- **state 2 passes**: the flags were found on screen under bank 15
  (EXP-0027), the bank the state opens under;
- ~~**state 6 fails**~~ (refuted in §8ei: state 6 draws under bank 6, and 34 shows its four key-coloured entries): picture 34 is drawn by the state's routines at
  (4, 136), over background 20. Laid there under bank 6 it does not join
  the background: a patch of unrelated colours, the key's magenta among
  them. Counted: the picture uses **4 palette entries that bank 6 leaves
  at the key colour** — entries nothing drawn under the bank uses. Of
  the 88 small pictures whose bank is sure, none uses such an entry of
  its own bank; the other four pictures that rest on a state use none
  either, which does not prove their bank. (The rule is for small
  pictures: backgrounds 17 and 19 each use one.)

So a bank that rests on a state alone is a **reading**, marked `STATE` in
the manifest and not counted as sure, unless the picture was also seen:
pictures 34, 38, 44, 46 and 47.

### What changes in the export

| Menus' pictures | §8dt | §8dv | now |
|---|---:|---:|---:|
| colours sure | 29 | 74 | **118** |
| settled by a run | — | 47 | 47 |
| a state's bank, to check | — | — | 5 |
| a presentation | 197 | 105 | 56 |

The 44 gained: 45 pictures through the five tables — the 46th, 117, a
constant named already — and background 20, less 46 and 47, which were
sure for a wrong reason. Among the small pictures the sites now reach
145 of 192:

| Verdict | Named by a constant | Through a table | By a run |
|---|---:|---:|---:|
| one bank, from screens | 30 | 46 | 39 |
| one bank, from a state alone | 9 | — | — |
| several banks, the same colours | 8 | — | 8 |
| banks that differ | 2 | — | 1 |
| no screen and no state with a bank | 2 | — | — |

The cartridge map counts the tables read: the states' two (208 bytes),
the two profiles (800), the picture tables of three sites (84). Covered
7,857,662 bytes, open 59,173 in 43 gaps.

### Corrections

- §8ab: "`+0x08` … a per-circuit id … not decoded". It is the picture of
  the circuit's map in the menus' directory.
- §8dt: "One background is inferred". Picture 20's bank is read: state
  6's opening routine passes 20 and 6. The inference was right.
- §8dv: "640 functions"; "33 [pictures] drawn where one bank is loaded"
  — 46 and 47 were not; "the four flags … which no call site names" —
  they are named inline; "96 of the 192 small pictures are reached by no
  site" — 47 now.

### Limits

~~**47 small pictures are still reached by nothing**~~ (220, 221 and 222
are drawn on screen 14, seen in §8dx; the path is still not found): 0, 15, 16, 21, 33,
41–43, 45, 66, 69, 71, 75–79, 86–95, 106, 152, 158–163, 165–167,
181–183, 186, 220–224. No helper call, no inline offset and none of the
five tables names them; whether a path not found here draws them or they
are unused is not known. Pictures 39 and 40 are named only in routines
that neither a screen nor a state with a bank reaches. ~~(Unreached.)~~ §8ek: state 17's sub-screen table reaches them.

The five table sites were found by reading the two computed sites, the
two bases with broken runs and the one inline index; a sixth could exist
in a form not looked for. What the screens are — a graph, lamps, buttons
— is said from what the pictures show, not from a name in the code. The
map routine writes `0xBE` to `+0x08` of the draw surface before it draws;
that field is not read, so the maps' bank is the screens', not a proof of
how the textured drawer colours them. A state's bank is a reading (above).
Reachability is not execution. One ROM.

## 8dx. The menus' pictures looked for on screen: every screen under its bank, twelve pictures settled, fifty not seen

§8dw left 54 small pictures unsettled and said only the running game could
tell an unused picture from one drawn by a path not found.
`scripts/find_pictures_on_screen.py`, EXP-0028: a walk that writes
nothing, and a tour of the 42 screens that writes a labelled poke.

### How a picture is looked for

The menus draw into a mode-4 bitmap, which holds palette indices — the
bytes a picture stores. A picture is looked for with no palette: at the
place where most of its texels are equal, starting from up to three of its
own runs of texels. It is **seen** when every texel but the key is equal.
A picture of 64 texels or more with six in ten equal is noted *in part*,
which settles nothing by itself: one digit is 87 % of another.

Beside each hit the palette RAM is read, and the **banks that hold the
picture's own colours** at its indices are listed. A sighting counts when
it lasts two looks or more and that list is not empty. Both conditions
were learnt from the data: one look can be the frame a change of screen
leaves behind, and for about a second after a screen opens the bitmap of
the screen *left* stays up under a palette that is fading in and is no
bank's. Counted without them, ten of eighteen sightings of the walk were
on a screen the code does not give the picture; with them, none.

At every look the program's state (`0x03006080`, §8dw) is read and, in the
front end, the screen being **drawn** — `+0x412` of the context, or
`+0x415` while a change is pending (`+0x416`), which is how the dispatcher
at `0x0811E11C` picks its handler.

Of the 192 small pictures, 181 are looked for whole. Three are strips
taller than the screen — the fonts — and are cut at the period their blank
rows keep (17, 13 and 12 rows for pictures 2, 48 and 66), each cell looked
for by itself. Eight cannot be looked for: seven have four texels or
fewer (15, 16, 21, 33, 71, 75, 78) and one a single colour (152).

### The walk: nothing written

Seven routes, 121,050 frames, a look every four. A blank cartridge with
EXP-0027's presses; two blank cartridges with a scripted new profile and
then keys from a fixed generator; two with a career profile placed in the
save memory before the first frame and the same generator; that profile's
first drag event driven to its end; and the same event paused.

It met states 0, 1, 2, 6, 13, 15 and 18, and 14 of the 42 screens, under
the two front-end states 4 and 20.

| What | Count |
|---|---:|
| states and screens seen that have a bank read | 26 |
| of them seen under that bank | **26** |
| of them seen under another bank too | 0 |
| sightings of a whole picture on a screen | 8 |
| of them on a screen the code gives the picture | **8** |

State 2 is seen under bank 15 and state 18 under bank 5, the banks their
opening routines pass. **State 6 is under bank 6 for 16 of its 299
bitmaps** and under a palette that is no bank for the rest: it opens with
background 20 and then loads another — which is what §8dw's control on
picture 34 had found by eye. State 18's screen is background 19 with
nothing drawn over it.

### The forced tour: one poke a screen

The walk reaches a third of the screens. The tour reaches each, from the
main menu of the career profile, by writing the request for a change of
screen that the game's own routines write. The one at `0x08126A34` (the
"back") was read for it and is pinned:

| Written | Where | What it is |
|---|---|---|
| the screen left | `+0x415` | so that it is drawn while the fade runs |
| the screen asked for | `+0x412` | |
| 0, and the screen table's bytes 6 and 7 | `+0x3F9`, `+0x3FC`, `+0x3FD` | the pending scroll and cursor, copied to `+0x3F8`, `+0x3FA`, `+0x3FB` on entry |
| -16 | `0x030057DC` | the fade-out |
| 1 | `+0x416` | a change is pending |

The front end then does what it does for any change: at `0x0811E064` it
clears the flag and the entered byte (`+0x411`), decodes the screen's
background, loads its bank and runs its handler. Ten keys are pressed on
each screen — every key but the two that leave it. A screen entered this
way did not get there by its own menu: what is shown is what its handler
draws on entry, and nothing is claimed about how a player reaches it.

42 routes, 283,374 frames.

| What | Count |
|---|---:|
| screens entered | 42 |
| of them seen under the bank the screen table gives | **42** |
| of them seen under another bank too | 0 |
| small pictures seen whole | 35 |
| sightings of a whole picture on a screen | 44 |
| of them on a screen the code gives the picture | **41** |
| of them the code gives no screen at all | 3 |
| of them under a palette that does not hold the screen's bank's colours | 0 |

So §8dt's table is seen for all 42 screens, and the reading of §8dv and
§8dw — which screen draws which picture — is met on every one of the 41
sightings it could be checked on. Among them are five pictures of the
table sites (168 to 171 on screen 28, 187 on screen 29). The code gives
the 42 screens 222 pairs of a picture and a screen, over 132 pictures;
41 pairs were seen, of 30 pictures — the rest are not contradicted,
they are not seen whole.

**An animated entry.** The condition on the palette leaves out more than
fades. Pictures 107 and 109 to 112 are whole on screen 22 for 84 looks
and counted for none: of the six palette entries picture 109 uses, five
hold bank 12's colours and the sixth, entry 35, is cycled by the screen —
`0x001B` in the bank; `0x0C7B`, `0x043B`, `0x109B`, `0x085B` in the
palette RAM on four looks. The slopes of the curves shimmer. Their bank
is 12; one of their colours is the screen's to move.

### What it settles

**Three pictures ~~no site names~~** (named behind a branch: §8eb): 220, 221 and 222, seen whole on screen
14 at (113, 75), (140, 55) and (113, 55), under bank 2. A path the static
reading does not find draws them there. The fourth of their size, 223,
was not seen.

**Nine pictures of a run.** §8dv gave 47 pictures a bank by a *run* — the
records of a base's size after it — and marked the reading as one of the
directory, not of the code. Nine are seen whole on a screen the run gives
them and under one of its banks: 97 on screen 28, 103 on screens 22, 23
and 28, and 134, 135, 137, 139, 141, 143, 145 on screen 23. They are now
read and seen.

**Picture 165, by inference.** It is not seen whole: 6,842 of its 9,216
texels, of 91 indices, are in the bitmap of screen 28 at (48, 23), where
pictures 154, 155 and 156 match in part too (96 %, 86 %, 77 %). They are
frames of one panel, of which the screen shows one. 165 is shown in
screen 28's bank, 13, as an inference.

| Menus' pictures | §8dv | §8dw | now |
|---|---:|---:|---:|
| colours sure | 74 | 118 | **130** |
| settled by a run, not seen | 47 | 47 | 38 |
| a state's bank, to check | — | 5 | 5 |
| a presentation | 105 | 56 | 53 |

The rule of §8dw — no small picture uses an entry its own bank leaves at
the key colour — holds for the hundred that are now sure.

### What it does not find

**Fifty of the 54 are not seen**: 42 that were looked for and the 8 that
cannot be. Not seen in the entry view of any of the 42 screens, nor in
states 0, 1, 2, 6, 13, 15 and 18:

0, 34, 38–47, 66, 69, 76, 77, 79, 86–95, 106, 158–163, 166, 167, 181–183,
186, 223, 224.

Font 66 is among them: 34 and 41 cells of fonts 2 and 48 are found in
the tour, on every screen, and none of 66's 110. The five pictures in a state's
bank (34, 38, 44, 46, 47) are not seen either: states 16, 17 and 25 were
not reached, state 6 did not show picture 34 on the event raced, and
state 18 showed its background alone — so the control this experiment had
set itself, "46 and 47 must be found in state 18", was not met, and says
nothing about the search. What does speak for the search is the 44
sightings of the tour.

"Not seen" is not "unused". A screen was looked at as it opens and under
ten keys, not in every state a player can put it in; four states were not
reached, and the pictures named only in their routines (38, 39, 40, 44)
could not be. (State 8 was reached in §8dy: it is the credits, and shows
none of them. States 16, 17 and 25 are entered by nothing found.)

### Corrections

- §8dv: "a picture settled only by a run is … not counted as sure". Nine
  of the 47 are now seen where the run places them.
- §8dw: "47 small pictures are still reached by nothing". Three of them
  are drawn on screen 14; the path is still not found.
- EXP-0027 (§8dv): pictures 52 and 55 were reported "seen under bank 2".
  They are; and the same search, without the two conditions above, also
  finds them on screens that do not draw them, during the second a screen
  takes to fade in.

### Limits

The tour's screens are entered by a poke, each from a fresh boot; what a
handler draws on entry with the context the main menu left is what was
looked at. A whole match needs every texel: a picture the game draws with
text over it, clipped, or turned — the sixteen maps turn — is not seen,
which is why 41 of the 222 pairs the code gives were. A sighting needs a
bank's colours at every index of the picture, so a picture with an
animated entry is whole on screen and not counted. The generator's
routes are blind. The palette beside a hit is the
palette RAM at that frame; a bank is recognised by equality, on the
picture's own indices. One ROM, one emulator core.

## 8dy. What moves the program between states: the credits are state 8, and three states nothing enters

§8dx could not reach states 8, 16, 17 and 25 and asked what puts the
program in each. `scripts/read_state_changes.py` reads it from the code;
EXP-0029 enters the one that keys can reach.

### The state block and the main loop

| Address | What it is |
|---|---|
| `0x03006080` | the state |
| `0x03006081` | a pending state, `0xFF` when there is none |
| `0x03006082`, `0x03006084` | a stage and a frame counter, used by state 0 |
| `0x030059D0` | the main loop's phase |

The main loop is `0x080FC568`. At phase 0, once no fade is running, it
calls the state's opening routine (`0x080FDF60`, §8dw); at phase 1 its
runner (`0x080FDF98`). When a runner returns 0 the loop sets the state to
the pending one (`0x080FC5BC`). Phases 4 and 5 are a race.

**One routine sets the state**: `0x080FDF24(state)` writes `0xFF` to the
pending byte, the state, -16 to the fade (`0x030057DC`) and 0 to the
phase. It has 25 callers; 11 more places store to the byte directly. All
36 pass a constant but one — the main loop's own, which passes the
pending state.

### Who sets which state

A writer lies in a function; the function belongs to the states whose
opening routine or runner reaches it.

| State | Set from the routines of | 
|---:|---|
| 1 | state 18 |
| 2 | no state: the start-up code, `0x080FC26C` |
| 3 | states 16, 17 |
| 4 | states 16, 17, 18 |
| 6 | no state: the main loop at a race's end, and `0x0812BF64`, `0x0812C1D4` |
| 8 | states 4, 19, 20 — the front end |
| 13 | states 4, 6, 16, 17, 19, 20 |
| 14 | states 4, 16, 17, 19, 20 |
| 15 | no state: the race's step, `0x08102138` |
| 17 | state 6, and the main loop at a race's end |
| 18 | state 1 |
| 19 | states 6, 13, 15, and the main loop |
| 20 | states 8, 13 |

**Four states with routines are set by no writer found: 0, 5, 16 and
25.** State 0 is entered all the same: state 2's runner returns 0, and
the pending byte is 0 at the boot — the walk of §8dx goes 2, then 0. For
5, 16 and 25 nothing was found.

### The front end leaves by an exit code

The 42 screens never write the state. A handler leaves a code in
`0x03005950`, and the front end's runner (`0x0811E192` on, pinned)
compares it:

| Code | The runner then | Screens whose handler writes it |
|---:|---|---|
| 13 | pushes the screen, sets screen 6 and **state 8** | 6 |
| 8 | pushes the screen, sets screen 3 and state 13 | 0, 1, 4, 15, 20, 33 |
| 9 | sets screen 3 and state 13 | 13, 34 |
| 5 | sets state 14 | none found |
| 7 | writes 4 to the phase: a race | 4, 18, 19, 32, 34, 41 |

### The screens' graph

A screen opens another through `0x08126944(screen)`: it saves the screen
left, its cursor and scroll on a stack of twenty (`+0x46D` is the depth),
and writes the request §8dx's poke copied — which that section took from
the "back" routine, `0x08126A34`, and which is this routine's too. It has
64 callers, 63 with a constant; the back routine has 48, and
`0x08126888`, which sets a screen with no fade, 8.

| Screen | Can open |
|---:|---|
| 0 | 1, 5, 11, 15, 24, 33, 38 |
| 1 | 0, 2, 41 |
| 2 | 0, 3 |
| 3 | 0, 2, 4, 38 |
| 4 | 3, 32 |
| 6 | 0, 7, 8, 9, 20, 38 |
| 11 | 0, 31, 32, 36, 37 |
| 15 | 0, 16, 17, 39 |
| 17 | 0, 15, 16, 18, 38 |
| 24 | 6, 25, 30, 35 |
| 39 | 0, 15, 36, 38 |

and twenty more rows in the tool's report: 31 of the 42 screens open
another. The shortest way from the main menu to screen 6 is **0, 24, 6**.

### State 8 is the credits (EXP-0029)

With the career profile in place and nothing written: from the top of the
main menu, DOWN four times and A (PROFILE, screen 24), DOWN three times
and A (OPTIONS, screen 6), DOWN three times and A (CREDITS). The front
end is then left for state 8.

| What | Measured |
|---|---|
| state 8 entered at | frame 7,612, from state 4, screen 6 |
| it lasts | 11,628 frames — it ends by itself |
| it returns to | state 20, screen 6 |
| bitmaps looked at in it | 111 |
| of them under bank 1, the bank its opening routine loads | 104 |
| under another bank | 0 |
| unsettled pictures seen in it | none: 16 cells of font 2, 10 of font 48 |

So §8dw's reading of a state's bank holds for state 8 as it did for
states 2 and 18, and fails for state 6 alone. What the screens on the way
are called is read off the screen: 24 draws `PROFILE` (VIEW PROFILE,
PLAYER STATS, HIGH SCORES, OPTIONS), 6 draws `OPTIONS` (AUDIO, SETTINGS,
LANGUAGE, CREDITS, DELETE PROFILE), and the main menu ends with PROFILE
and MULTIPLAYER. Scout runs of one row each — not kept as an experiment
— gave the rows their screens: PROFILE's four open 25, 30, 35 and 6,
OPTIONS' first three open 7, 8 and 9, and the main menu's six give
screen 1 (RACE NOW), a dialog, screen 11, state 13, screen 24 and
screen 33. Each is in the graph above.

### States 16, 17 and 25: a closed group

Nothing sets 16 or 25. State 17 is set in two places, each behind
compares of one signed byte, `0x030062F8`:

- after the results (`0x0810B638`), when the byte is 8 or 15;
- at a race's end in the main loop (`0x080FC7AC` on), when the word at
  `0x030057D4` is 0 and the byte is 19 — which the loop then makes 8 — 8
  or 15.

Every store of 8, 15 or 19 to that byte is in the routines of states 16,
17 and 25 themselves, but for the main loop's 19-into-8. So the gate of
state 17 is opened only from inside the group, and the group is entered
by nothing found. Over EXP-0029 the byte is -1 and the word 0 at every
change of state or screen.

The routines of 16 and 17 set states 3, 4, 13 and 14, leave exit codes
4, 6 and 1, and name pictures 38, 39, 40 and 44 — `A SELECT`, `B BACK`
and two small ones — which is why those four pictures were never seen.

### The logos

State 0's runner shows a picture a stage from two tables: the picture at
`rom:0x786C60`, its bank at `rom:0x786C6C`, -1 ending each.

| Stage | Picture | Bank |
|---:|---:|---:|
| 0 | 18 | 4 |
| 1 | 17 | 3 |

The boot had shown both pairs (EXP-0025); they are now read. **All
thirteen menu backgrounds have their bank from the code**: eight from the
screen table, three from the routines that open a state, two from this
table.

### Corrections

- §8dt: "the boot shows four more pairs". All four are read: 19 and 195
  in §8dw, 17 and 18 here.
- §8dx: the request for a change of screen was credited to the "back"
  routine; the routine that opens a screen, `0x08126944`, writes the same
  and is the one a screen calls.
- §8dx's next step asked how states 8, 16, 17 and 25 are entered: 8 by
  keys; the other three by nothing found.

### Limits

A writer in a function that no state's routine reaches by calls has no
source here: five functions, named in the table. The readings of the
gate and of the exit codes are of constants and compares; a store
through a pointer this does not follow would not be seen, and "nothing
found" is the size of the search, not proof that a state is dead —
states 16, 17 and 25 may be what a second console brings, which one
emulator core cannot show. The screens' graph is who *can* call the
routine, not which key does. Two rows of the main menu were not opened.
One ROM.

## 8dz. The garage offers no body kit to cars 4, 9 and 13, and no visual menu to the livery cars

§8dq read that the part table gives cars 4, 9 and 13 no bumper and no
skirt, and asked whether the garage offers them the menu at all.
`scripts/probe_body_kits.py`, EXP-0030: nothing written but a save image
placed before the first frame (`probe_far_rule.career_top` with
`cars=127`, a career profile that owns every car).

### The garage's list

The career garage lists the eighteen cars in this order, read back from
the player's slot at each step, not assumed:

0, 7, 6, 14, 17, 12, 11, 1, 2, 15, 9, 8, 5, 13, 10, 3, 16, 4

so car 9 is at step 10, car 13 at step 13 and car 4 at step 17. From a car
the walk is A (UPGRADE: VISUAL, PERFORMANCE, RETURN TO EVENT GRID), A
(VISUAL: AERODYNAMICS, ACCESSORIES, PAINTS, VINYLS), A (AERODYNAMICS: the
six rows FRONT BUMPER, REAR BUMPER, SIDE SKIRT, SPOILER, HOOD SCOOP, ROOF
SCOOP).

### Reading a row off the screen

The menu draws a row in orange, in grey, or in white under the cursor —
three exact colours in mGBA's frame. Each row is read left of where the
car is drawn, in six frames between which the cursor is moved down; a
row's colour is the one it shows away from the cursor. The selected row
blinks, so the frames where it is drawn plain say nothing of the cursor.
Then A is pressed on each row in turn, and a row *opens* when the list
leaves the screen; B comes back.

### What the garage shows, car by car

| Cars | UPGRADE's VISUAL row | Greyed AERODYNAMICS rows | Rows that open |
|---|---|---|---|
| 1, 2, 3, 5, 6, 8, 10, 11, 12, 14, 15, 16, 17 | orange | none | all six |
| **4, 9, 13** | orange | **FRONT BUMPER, REAR BUMPER, SIDE SKIRT** | the other three |
| **0, 7** | **grey**, the cursor starting on PERFORMANCE | — (no list) | — |

On the thirteen cars with a kit, FRONT BUMPER opens on UNMODIFIED, RIGHT
picks FRONT BUMPER 1, and the atlas the garage stages for its preview is
**byte for byte** `dress_atlas(car, {"front_bumper": 1})` outside the
wheels — 0 bytes apart on all thirteen — and differs from the bare car by
1,268 to 2,799 bytes. The menu labels the choice PART IS LOCKED; the
preview is drawn all the same.

### Against the part table

| Car | Kinds the table leaves with no choice |
|---:|---|
| 0 | rear bumper, side skirt, hood scoop, roof scoop |
| 4, 9, 13 | front bumper, rear bumper, side skirt |
| 7 | front bumper, rear bumper, hood scoop, roof scoop |

**On all sixteen cars that have the list, the rows the garage greys are
exactly the kinds the table leaves empty** — none on thirteen, the three
body-kit rows on 4, 9 and 13. A greyed row never opens; an orange one
always does. The spoiler, which is not a pair of the table, is orange
everywhere.

The two livery cars do not reach that comparison: their VISUAL row is
greyed, so neither their kit, their paint nor their vinyls can be changed
in the garage. The table agrees in its own way — what it holds for them
is their livery, in the slots of their first bumper (car 0) or first two
skirts (car 7), and their scoops are empty — and the set-up code draws the
livery instead of any part (§8dg).

### What this settles for the exports

Nothing changes. The exporters follow the table, and the game offers
exactly what the table holds: no body-kit choice exists for cars 4, 9 and
13, and the thirteen-car count of §8dq — 312 bumper images each way and
78 skirts — is what a player can fit. Car 0 is a Nissan Skyline like car
4, and car 7 a Nissan 350Z, by the names the garage draws; the five
kitless cars are the five that share a name with another (§8dq).

### Corrections

- §8dq: "Whether the garage offers those five the menu at all was not
  looked at." It was: 4, 9 and 13 get the menu with the three rows
  greyed; 0 and 7 do not get VISUAL.

### Limits

The rows are read from the screen; the routine that greys them was not
found — the row names go through the string table, and none of the
part-table addresses the set-up uses is held by another routine, so the
greying may test something else that agrees with the table on these
eighteen cars. One profile, which owns every car; one emulator core; the
preview, not a car raced with a part.

## 8ea. Car 4 wears vinyl 17 where the table says: the slip is the game's own

§8dq found the part table's one slip: car 4's vinyl 17 names placement
2024 — car 1's, at (0, 153) — while car 4's own, 2231, which holds the
same asset 892 at (7, 151), is named by nothing. Every export follows the
table, so car 4's vinyl 17 is drawn seven texels left of and two below
where its own record would put it. `scripts/probe_body_kits.py --vinyl`,
EXP-0031: nothing written but a save placed before the first frame that
owns every car (`probe_far_rule.career_top`, `cars=127`).

### The walk

The career garage is stepped to the car (car 4 at step 17, car 1 at step
7, §8dz), then A (UPGRADE), A (VISUAL), DOWN three times and A (VINYLS),
and RIGHT to each vinyl. At vinyls 16, 17 and 18 the atlas the garage
stages for its preview is compared, outside the wheels, with
`dress_atlas` given that vinyl as the table names it, with the bare car,
and — for vinyl 17 — with the vinyl drawn from placement 2231 instead
(`moved_vinyl`).

### What the garage draws

| Car | Vinyl | Unlike the table | Unlike placement 2231 | Unlike the bare car |
|---:|---:|---:|---:|---:|
| 4 | 16 | **0** | — | 939 |
| 4 | **17** | **0** | 696 | 2,249 |
| 4 | 18 | **0** | — | 2,259 |
| 1 | 16 | **0** | — | 908 |
| 1 | 17 | **0** | 707 | 2,498 |
| 1 | 18 | **0** | — | 2,168 |

**The game draws car 4's vinyl 17 from placement 2024, as the table
says.** The atlas is the table's byte for byte, and 696 bytes away from
what placement 2231 would draw. The slip is in the game as shipped, not
only in the table as read: car 4 wears that vinyl at car 1's place, and
placement 2231 is dead data. The exports were right and do not change.

### Corrections

- §8dq: "Read, not run." It was run here; the game agrees with the table.

### Limits

The garage's preview, not a car raced with the vinyl; the set-up the race
uses reads the same pair (§8dg) and was not run with it. One profile, one
emulator core.

## 8eb. Pictures 220 to 223: the four arrows of screens 12 and 14, behind a branch

§8dx saw pictures 220, 221 and 222 whole on screen 14 under bank 2 when no
site of §8dv–§8dw named them, and asked what draws them. The answer is in
the code, and the walk-back of §8dv had passed over it.
`scripts/read_picture_sites.py`.

### Where they are drawn

Screen 14's functions call two routines with the screen positions the
pictures were seen at: `0x081278B4` with x 113 (`0x08122416`,
`0x081223D8`) and `0x081278FC` with x 140 (`0x0812244C`, `0x08122474`).
Each draws one picture through the helper `0x080FE9D8`, chosen by two
flags — its fourth argument and a word on the stack:

| Routine | flag on, r3 = 0 | flag on, r3 ≠ 0 | flag off, r3 = 0 | flag off, r3 ≠ 0 |
|---|---:|---:|---:|---:|
| `0x081278B4` (left) | **220** | 196 | **222** | 198 |
| `0x081278FC` (right) | **221** | 197 | **223** | 199 |

The code is `movs r1, #0xDC ; cmp r3, #0 ; beq over ; movs r1, #0xC4 ;
over: … bl 0x080FE9D8`. Walking back from the call, §8dv met `movs r1,
#0xC4` first and stopped: it read 196, 197, 198 and 199 and never the
constant the branch keeps when it is taken. Screen 14's caller passes 0 as
r3, so the screen draws 220 to 223; 196 to 199 are the same arrows where
another caller passes r3 ≠ 0.

### The reading added

`skipped_constant`: walking back to the `movs` that sets the argument,
when the instruction before it is a conditional branch whose target is
the instruction after it, the branch jumps over the `movs`, and a `movs`
of the same register a few instructions earlier is the other value. Over
all 449 constant sites of the 26 helpers this finds exactly four, the
ones above. They are added as sites of their own, marked `skipped`.

### What changes

| | before | now |
|---|---:|---:|
| constant sites | 445 | 449 |
| small pictures reached by nothing found | 47 | **43** |
| menus' pictures, colours sure | 130 | **131** |
| a presentation | 53 | 52 |
| unsettled small pictures | 54 | 53 |

220 to 223 are drawn by screens 12 and 14, both under bank 2 — the bank
they were seen under. 223, the dim right arrow, was never seen and is now
settled by the code. 220 to 222 were already sure by sight; their basis is
now the code, and the forced tour of §8dx (judged again) has every whole
sighting on a screen the code gives the picture: 44 of 44.

### Corrections

- §8dx: "Three pictures no site names: 220, 221 and 222 … A path the
  static reading does not find draws them there." The path is a helper
  call whose constant sits on a skipped branch.
- §8dw's list of pictures reached by nothing: 220, 221, 222 and 223 leave
  it.

### Limits

The idiom is read in one form — a conditional branch over one `movs`. An
`if/else` with two calls is two sites already; a value chosen by a table
or by arithmetic is not this. 43 small pictures are still reached by
nothing found; none of them is in this form.

## 8ec. No function relays a picture number the calls do not already name

§8eb left 43 small pictures of the menus reached by nothing found, and the
next step supposed a form the walk-back cannot see: a wrapper that takes
a picture number as its own argument and passes it on, so that the
helper's site reads as "computed" and the constant sits at the wrapper's
callers. `scripts/read_picture_sites.py` (`forwarded_argument`,
`relays`); static.

### The reading

From a computed site, the argument register is followed back to the
function's first instruction: a copy (`adds rD, rS, #0`, `mov rD, rS`)
moves the trail to its source, any other write ends it, and so does a
call while the value is in r0 to r3. Reaching the entry in r0 to r3, the
value is that argument, and every caller of the function is read for the
constant it passes there.

### What it finds

Of the 466 sites, two are computed. One is the front end's background,
read from the screen table (§8dt). The other is a relay:

| Site | In | Forwards | Callers | Constants at the callers | Pictures no other site names |
|---|---|---:|---:|---|---|
| `0x080FE560` | the helper `0x080FE508` | r1 | 6 | 107, 108, 125, 126 | none |

`0x080FE508` hands its own picture, unchanged, to the helper `0x080FE5F4`
when the picture's left edge is past x = 208 — the clipped case. Its
callers' pictures are already counted at the callers' own sites.

### The other places an unreached number turns up

Every call of the code was read for an unreached picture number passed as
a constant in r0 to r3. Of the 37 numbers above 20 (smaller ones are
everywhere), 25 turn up. None reaches a helper's picture register — such
a call would already be a site. Those passed to a helper are its x or y;
the rest go to routines that are not picture helpers — the text drawers,
a divide, palette loaders and others. The one that looked like a wrapper,
`0x08127808`, hands its r1 to the text drawer: a string id. No store of a constant to an object's `+0x48`
— the field the directory indexers `0x0812DA44`, `0x0812DB00` and
`0x0812FB80` read — exists in the code.

**So the 43 are drawn by no call this reading can see.** §8dx's pictures
not seen on any of the 42 screens nor in seven states are 49 now that 223
is settled. The two lists share **42 pictures**: each is either drawn by a
path outside every form read here (a pointer call, a value built by
arithmetic, a state not reached) or not drawn at all. The 43rd unreached,
165, was seen in part (§8dx); the seven unseen that are reached are 34, 38,
39, 40, 44, 46 and 47, named in routines of states the walk did not show
them in. The 42 stay exported in presentation colours and are marked so.

### Limits

The walk is straight-line: a value that arrives by different branches is
followed along one. A function called only through a pointer has no
callers here. The census of constants is r0 to r3 only, and a number held
in a stack argument is not seen. One ROM.

## 8ed. Stock-taking: what is still not identified or not exported

The goal of this line of work is every asset identified and every model
exported to GLB. Four records already keep, each for its part, what is
open: the ledger (§8dq), the asset index, the screen pictures' manifest
(§8dt) and the cartridge map (§8ds). `scripts/asset_balance.py` reads the
four together; it rebuilds nothing. Counts as of this section, after the
ledger, the map and the export were rebuilt.

### What is done

| Record | Closed |
|---|---|
| asset directory | **987 of 1,009** assets have an owner and an export; every one has its index image |
| models | **67 of 78** objects closed; all 78 have a plain GLB, 55 a textured one; the 36 car meshes, 19 spoilers, 18 opponents, 18 cars with their spoiler and 10 sprite cards as GLB |
| asset index | **37 of 37** sets hold the count their tool writes; none is short |
| screen pictures | 381 written, in colour and as indices; colours sure for **131 of 226** menus' pictures and **151 of 155** race pictures |
| cartridge | **93.7 %** covered by a store, 5.6 % padding, 0.7 % open; every store has an export or is stated to be no asset |
| audio | by listing: 88 sample WAV and 9 module renders in `out/audio/`, 26 effects in `output/effects/` (ids 0, 17, 18 and 19 are one-byte placeholders, audio spec) |

### What is open, and what would close it

**1. Eleven objects nothing is found to draw** — the largest gap for the
goal.

| Objects | What they are | Page | Export |
|---|---|---|---|
| 28, 76 | a wedge-nosed vehicle; a flat square plate (drawn by the menus: §8ff) | none named; the menus' maps | plain GLB; 76 textured |
| 36 | a sport utility vehicle | 751, by order with a control | plain and textured |
| 37–42 | street lamps, a kiosk, a skip, a works vehicle | 932, by inspection only | plain and textured |
| 63, 66 | a skyscraper with a spire; a fountain monument | none named | plain GLB |

~~Every one is open for the same reason: no placement, table or instruction
read draws it.~~
**Batch 702:** closed. All the code is in `src/`, and nothing there draws them in the game as shipped (§8cz, §8dq).
A save edited by hand, with 21 or 24 as its spoiler, makes the garage ask for 63 or 66 (§8dl).
~~*Next:* a census at run time of the object numbers the
game instantiates — the entity records' mesh number, read at every frame
of a race on each of the five scenes, the attract demo and the garage.
An object that appears gets its drawer and, through the entity's slot,
its page; one that never appears over the census is "not instantiated in
the runs made", which bounds it.~~
That census was already made, in §8dc and §8dd: none of the eleven was
ever live in 80,339 race and attract frames on 32 tracks and 61,595
menu frames (§8ee).

**2. 95 menus' pictures and 4 race pictures not in sure colours.**

| Basis | Pictures | What would close it |
|---|---:|---|
| a run (§8dv) | ~~38~~ 0 | ~~each run's variable read, as §8dw did for five sites~~ read in §8eh: every one is named by a value its variable takes |
| a program state's bank (§8dw) | ~~5~~ 2 | ~~seen on screen: 34 is named in state 6, 38 and 44 in state 17 (never reached), 46 and 47 in state 18 (reached, not showing them)~~ §8ei saw 34, 46 and 47 (and 45) in their states; 38 and 44 stay |
| inferred (§8dx) | 1 | 165 seen whole |
| presentation, unreached and unseen (§8ec) | ~~42~~ 41 (45 was seen in §8ei) | none known: bounded — §8el adds every sub-screen of state 17 to the bound |
| presentation, the fonts 2 and 48 | 2 | none needed: drawn under many banks that differ, by design |
| presentation, 39 and 40 | ~~2~~ 0 | ~~the routines that name them reached by a screen or state~~ seen in state 17's sub-screens 16 and 20 under bank 1 (§8ek) |
| presentation, 105 | 1 | the tenth digit, whose banks differ on one index (§8dv) |
| presentation, stubs 27–29 | 3 | none: 2 × 2 placeholders |
| presentation, background 65 | 1 | none: drawn in the palette of the track raced |
| race: 2, 3, 4 and 115 | 4 | ~~the race scene's own sites read, as §8dv did for the menus~~ read in §8ef: nothing names them, a race does not show them |

**3. 22 assets with no owner** — all 2 × 2 records of four texels (§8dq),
exported as index images. Nothing in them to identify; they stay listed
by position.

**4. 59,173 bytes open in the cartridge**, 27 gaps of 1 KiB or more:

| Gaps | Bytes | Where | What |
|---:|---:|---|---|
| ~~20~~ | ~~23,592~~ | ~~from `0x715A10`~~ | ~~stale records past each track's gate list (§8ds)~~ read in §8et: second line sets and erased lines |
| ~~1~~ | ~~7,961~~ | ~~`0x754F93`~~ | ~~text the keyed string table does not reach: driver names, legal lines, credits~~ read in §8eg |
| ~~1~~ | ~~6,176~~ | ~~`0x784DF8`~~ | ~~words after the car table~~ §8eu: `sPartPercents` and `sCarHandling` |
| ~~1~~ | ~~4,004~~ | ~~`0x78D94C`~~ | ~~the menus' own tables, after the screen table~~ §8eu: cut at the code's names |
| ~~1~~ | ~~3,456~~ | ~~`0x78B490`~~ | ~~"need translation", then pointers to driver names~~ §8eg: 320 bytes from `0x78B4D8` and 624 from `0x78BFA0` stay open |
| ~~1~~ | ~~3,256~~ | ~~`0x77B834`~~ | ~~the music's pointer table and sound ids (audio spec), then tables~~ §8eu: cut at the code's names |
| ~~1~~ | ~~1,440~~ | ~~`0x78CA74`~~ | ~~words up to the event schema~~ §8eu: cut at the code's names |
| ~~1~~ | ~~1,028~~ | ~~`0x786D48`~~ | ~~tables of the race's object routines~~ §8eu: cut at the code's names |

None looks like art. One is a text asset that is not exported: the 7,961
bytes of driver names and credits. ~~*Next, cheap:* decode them as the
keyed table's strings are, into the reports.~~ Done in §8eg.

### Order of work

1. ~~the run-time census of object numbers (item 1);~~ already made (§8ee);
2. ~~the race's four small pictures (item 2, last row);~~ done in §8ef;
3. ~~the unkeyed text at `0x754F93` (item 4);~~ done in §8eg;
4. ~~the 38 runs' variables (item 2).~~ done in §8eh.

Engine questions — the states 16, 17 and 25, the title film's timing, the
page flip, the band painter — stay out of this list.

### Limits

The balance counts what the records say; a record that is wrong is
counted wrong. The audio exports live in `out/` and `output/`, outside
`assets/`, and only their count is checked here.

## 8ee. The census of live objects was already made: the ledger now carries it

§8ed's first item asked for a run-time census of the object numbers the
game instantiates, for the eleven objects nothing is found to draw. That
census exists. §8dc (EXP-0012) read the mesh number of every live record
at every frame over all 32 track groups, raced and left to the attract
race — 80,339 frames — and §8dd (EXP-0013) did the same over twelve walks
of the menus' world — 61,595 frames. None of mesh numbers 29, 37 to 43,
64, 67 and 77 was ever live, and §8dc read why the answer is more than
"not seen": the list of what can build a record at run time is closed,
with four entries, none of which names them. The ledger did not say so,
which is why the stock-taking proposed the census again.

### What changes

`build_asset_ledger.py` gives each object it lists a `census` — whether
it was looked for, whether it was seen alive, and over how many frames of
which runs (`census_of`, from the figures `probe_traffic_records.py`
pins). The eleven open objects carry it; `assets/REGISTRE.md` shows it in
its "what stays open" table, and `asset_balance.py` lists the objects
never seen alive. Their state stays "open": nothing draws them, and four
have no page.

### Where the eleven stand against the goal

| Objects | Identified | GLB | What is left |
|---|---|---|---|
| 28, 76 | by shape | plain | no page exists to wear |
| 63, 66 | by shape | plain | no page exists to wear |
| 36 | by shape | plain and textured (page 751, by order with a control) | none drawn |
| 37–42 | by shape | plain and textured (page 932, by inspection) | the page is not proven |

Every one is exported. What no experiment of one console can add is a
drawer: the runs made, and the closed list of record builders, both say
the game as raced never puts them on screen. §8dc lists what was not run:
the career's circuit and drift events, traffic levels 2 and 3, link play.

### Corrections

- §8ed, item 1: "*Next:* a census at run time…". It was made in §8dc and
  §8dd; the item is closed as bounded, and the order of work moves up.

### Limits

The ledger copies the census's figures; it does not rerun it.

## 8ef. The race's four 8-bit records: index ramps nothing names and a race does not show

§8ed's second item: the race directory (scene 0) holds 151 OBJ pictures
and four records stored as 8-bit rows — 2, 3 and 4 (16 × 16) and 115
(8 × 8) — still in a presentation palette. The question was which routine
draws each, and under which palette.

### What they hold

They are not drawings. Every row of 2 and of 4 is the same sixteen
indices, 255, 206, 157, 108, 58, 9, 19, 43, 67, 90, 114, 138, 162, 185,
209, 233 — steps of 49 down, then of 24 up; 3 is eight rows of 32 and 48
and eight rows of that ramp; 115 is zero. Their class bytes (`+0x20`) are
15, 2, 15 and `0xFFFF`.

### Nothing names them

`read_picture_sites.references_to_records` looks for every way the image
could name a record: a word anywhere that points at the record or at its
pixels, and in the code a constant added to — or a field read through — a
register just loaded with the directory's address. For 2, 3, 4 and 115:
**no word, no offset.** The control, record 5, which the race's set-up
uploads, is found both ways.

The race code that does use its directory was read too:

- six set-up routines (`0x08100BDC`, `0x081011AC`, `0x08101474`,
  `0x0810188C`, `0x08101C1C`, `0x08101C4C`) copy records into the object
  tiles through `0x08145C68`. Followed past their calls by a scout (not
  kept as a tool), the records they step to are 0 and 1 — read whole in
  two of them — then 5 (six frames long), 6, 7 and 8: never 2, 3, 4 or
  115;
- `0x08131B14` projects a point of the world to the screen and draws a
  picture of the directory there; its two callers pass picture 53;
- the 210 layout items of §8x name bases among 26 to 154, none of the
  four.

### A race does not show them (EXP-0032)

`find_pictures_on_screen.py --race-rows`: the career's first drag event,
driven to its end, nothing written but the planted save. At every eighth
frame the first row of picture 2 — the sixteen indices above — is looked
for in the mode-4 bitmap and in the 32 KiB of object tiles. Over 9,349
frames and 1,168 bitmaps: **found in neither.**

### What it settles

The four stay exported as they are, in the presentation palette, and the
manifest says why: nothing in the cartridge names them and a race does
not show them. A ramp of indices in a picture record reads like a palette
or shading table that a tool exported with the pictures; that is a
reading of its shape, not a finding.

### Corrections

- §8ed, item 2, last row: "the race scene's own sites read" — done here;
  no site exists.

### Limits

One race, of one event type; the circuit and drift events and link play
were not run. The search is for picture 2's row; 3 holds the same row,
115 is zeros and would match anything blank. A reference through a
pointer the reading does not follow would be missed. One ROM.

## 8eg. The unkeyed text: drivers, credits in three languages, nicknames, then the code's constants

§8ed's fourth item: 7,961 bytes at `rom:0x754F93`–`0x756EAC`, after the
keyed table's last string, that the cartridge map listed as text no tool
reads. The question was what its strings are and what reads them.

`scripts/export_unkeyed_text.py` reads the block by the code that uses
it and writes `reports/strings_unkeyed.json` beside
`reports/strings_keyed.json`.

### What the block holds

Every word of the image that points into the block was counted: 574
words, naming 299 starts. Split at those starts and their terminators,
the block is text to `0x756CDE` and data from there to its end:

| From | What | Reached by |
|---|---|---|
| `0x754F93` | one zero after the keyed table's last string | — |
| `0x754F94` | eleven driver names and `INVALID LANGUAGE` | the run of pointers at `rom:0x78B4A4` |
| `0x755000` | the credits: English, French, Italian | the routine at `0x08109D80` |
| `0x756B74` | `" "`, `"????"`, `" "` | literals of the code |
| `0x756B84` | 40 nicknames | the run of pointers at `rom:0x78BF00` |
| `0x756CE0` | constants of the code; not text (below) | literals of the code, or nothing |

Between the starts there is only the zero that ends each string and the
zeros that align the next to a word: **every byte before `0x756CE0` is
a string something points at, or padding.**

### The drivers

A run of 13 pointers at `rom:0x78B4A4`, whose address two literals hold
(`ldr` at `0x0810B04C` and `0x0810B234`): DUKE, STEELE, SWIFT, FRANKY,
DEUCE, NITRO, BURNOUT, SLICK, BOOMER, DYLAN, RANGER, WINGNUT, then
`INVALID LANGUAGE`. NITRO's pointer goes to the keyed table's own
`NITRO` (`rom:0x74DA64`), not into this block: the linker kept one copy
of the string. The run's end is measured — the next word,
`0x00001301`, points at nothing — and what reads the thirteenth word was
not looked for.

### The credits

The credits are program state 8 (§8dy): the word at `rom:0x786D00`, the
ninth of the state runners' table, is `0x08109D81`. Its routine reads the
language global `0x030057B0` (the save spec's settings byte) and picks two tables:

| Language global | Page lengths at | Lines at | Pages | Lines |
|---|---|---|---:|---:|
| 1 (French) | `rom:0x78BDC8` | `rom:0x78B880` | 63 | 167 |
| 2 (Italian) | `rom:0x78BE08` | `rom:0x78BB20` | 63 | 154 |
| any other — 0 (English) and **3 (German)** | `rom:0x78BD88` | `rom:0x78B618` | 63 | 154 |

A page length is a byte; a zero ends the table, and the lengths' sum is
the number of lines. The sums are not assumed: the three lists of lines
are **end to end** — English ends where French begins, French one word
before Italian, Italian where the first page table begins — and the tool
refuses an image where they are not.

**German gets the English credits.** The routine has no arm for 3. The
word between the French and Italian lists, `rom:0x78BB1C`, points at an
empty string, and the line printer has an arm that reads lines from it
— the Italian list one place late, after an empty line — taken when the
routine's own copy of the language is 3. The routine sets that copy only
to 0, 1 or 2. A getter beside it (`0x08109FF8`), with the same four arms,
is called by nothing and named by no word.

**A line's first byte is its style.** `'0'` is a name and `'1'` a
heading: the printer at `0x08109F18` subtracts `'0'`, shifts it into a
style value, and draws the rest with `0x08107B34` at x = 120, sixteen
pixels below the last. A line that starts with `'x'` is a legal line:
~~its style is the next byte's low four bits~~ (§8eq: the byte is skipped and never used), and `0x0812CB10` draws it;
the next line goes down by what that routine returns. Neither printer looks at the style byte
before using it.

**One line lacks its digit.** French `rom:0x755EBC` begins
`x"NISSAN" et les noms…`: the quote is taken as the style (value `0x20`,
which no other line has) and the line is drawn from `NISSAN"` — the
opening quote lost. The English and Italian lines have the digit
(`x0"NISSAN" …`). That is the game's data, read, not seen: the credits
were not run in French. (Seen since, in §8em: the French line is drawn without its opening quote.)

The English list opens with the headings `Need for Speed ™ ¥` — the
bytes `0x99` and `0xA5` — and `Underground 2`; what the font draws for
`0xA5` was not read.

### The nicknames

A run of 40 pointers at `rom:0x78BF00`, loaded by five literals
(`0x081124AA`, `0x08112570`, `0x0811262C`, `0x08115562`, `0x08115AC2`;
a second literal names its 21st word, `rom:0x78BF50`). At `0x081124AA`
an entry is copied, by `0x081500EC`, into a record whose byte `+0x88` is
zero. Six of the forty are surnames of the external team in the credits
— HOPWOOD, GARRISON, DUKES, GORE, BROWN, D MANN — which reads like a
development team's tags; where the game shows them was not looked for.

### The end of the block is not text

From `0x756CE0` to `0x756EAC`, 460 bytes:

- constants the code loads by address: one-character strings (`%`, `/`,
  `M`, spaces), `KM`, `Placeholder`, and words that are numbers — 1,000
  ten times, 120, −380, 255, 192, 100;
- 55 words that are IWRAM addresses (`0x0300xxxx`), 31 of them in a row
  from `0x756D64`;
- two Nintendo library identification strings:
  `MultiSioSync4Sio32Load010918` at `0x756DE0` and `EEPROM_V124` at
  `0x756E4C` (the save spec's library);
- the EEPROM library's two device records, named by the two words at
  `0x756E74`: 512 bytes with 6 address bits, and 8,192 bytes with 14;
- 32 bytes at `0x756E8C` that are floor(255 · sin(πk / 32)) for
  k = 0 … 31: a half sine.

The map keeps them open, with that note; they are no text asset.

### The characters

Of the bytes above `0x7F` the block's text uses, four are used by no
string of the keyed table: `0x99`, `0xA5`, `0xE0` (`à`) and `0xE8`
(`è`). The keyed table's French and Italian are mostly upper case,
which explains the last two by their look; the font's glyphs for the
four were not read.

### The cartridge map

`map_cartridge.py` counts the block as the store `strings unkeyed`: the
281 strings before the tail, the two runs of pointers, the three lists of
lines with the fourth arm's word, and the three page tables — 287
ranges, 9,380 bytes, all computed. Covered: 7,867,042 bytes (93.8 %),
from 7,857,662; open: 49,162 bytes in 44 gaps, from 59,173 in 43. Three
gaps have new notes: the block's tail (`0x756CDE`), the small records
after the drivers' run (`0x78B4D8`), the small tables after the
nicknames' run (`0x78BFA0`).

### Corrections

- §8ds, "What is open": `0x754F93`, "text the keyed table does not
  reach" — read here; and `0x78B490`, "'need translation', then pointers
  to driver names" — the drivers' run is counted here, and the bytes
  after it stay open.
- §8ed, item 4 and the order of work, item 3 — done here.

### Limits

A static reading of one ROM. The credits were not run in any language
but English (EXP-0029), so the French slip and the German arm are
readings of the code. Who reads the drivers' thirteenth word, where the
nicknames are shown, and what the font draws for the four bytes above
were not read. A string reached only through a pointer that is not a
whole word of the image would be counted as padding or tail; none
appears before `0x756CE0`.

## 8eh. The variables of the runs: every run picture is named by a value the code allows

§8ed's last item: 38 menu pictures were settled only by a *run* (§8dv)
— a call site passes `base + variable`, and a picture was taken into
the run when every record from the base to it has the base's size. What
the variable can be was not read. The question was which values each
run's variable takes.

`scripts/read_run_variables.py` reads them. There are ten base sites,
in five families; each variable is traced to the instructions that
write it, and those instructions are pinned by one digest over twelve
ranges of code.

### The five families

| Base + variable | Site | Screens | The variable | Values | Pictures |
|---|---|---|---|---:|---|
| 4 + n | `0x08124566` | 15, 16 | how many of ten flags `0x0812B1D0(k)`, k = 0 … 9, are set | 0 – 10 | 4 – 14 |
| 127 + n | `0x0811B6DA` | 23 | `[context + 0x718]`, a frame counter | 1 – 19 | 128 – 146 |
| 154 + n | `0x0811C17E` | 28 | `[context + 0x6A8]` | 0 – 3 | 154 – 157 |
| 172 + n | `0x0811C38E` | 28 | the word at `0x03006418` | 0 – 7 | 172 – 179 |
| 96 + digit | five sites | 22, 23, 28, 29 | a character of a number written in decimal, plus `0x30` | 0 – 9 | 96 – 105 |

How each range is read:

- **4 + n.** From `0x0812453A`: `r5` starts at 0, a loop runs `k` from 0
  to `r7` = 10 and adds one when `0x0812B1D0(k)` returns not zero. The
  same screens' other base site, `0x0812461E`, draws a gauge whose value
  is computed from a table and the save; its range was not bounded, and
  is not needed: the count reaches every picture of the run.
- **127 + n.** Set to 0 when the screen opens (`0x0811B7EC`, through
  `0x710 + 8`); one more at `0x0811B6C0` before each draw; set back to 8
  at `0x0811B6C4` when past 19. The counter runs 1 … 19 once, then
  8 … 19 again and again: an animation of twelve frames after a lead-in
  of seven.
- **154 + n.** Set to 1 at `0x0811BDBA`; one less at `0x0811C8CA` while
  above 0; one more at `0x0811C8EC` while not above 2. It also indexes
  the four words at `rom:0x78CA48`.
- **172 + n.** Set to 0 at `0x0811C7EC`, or to 2 (q + 1) at `0x0811C778`
  with q a quotient by 100; one more at `0x0811C3A6` when it is even and
  a flag at `0x03006420` is set. Its half indexes the four string ids at
  `rom:0x78CA58`, so it stays below 8.
- **Digits.** Four sites draw a character of a string written by
  `0x0812CDB8` — a decimal itoa — plus `0x30`, which takes `'0'` … `'9'`
  to 96 … 105 (the §8dv reading of `adds #0x30` after a byte load).
  The fifth, `0x0811B6B2`, draws `[context + 0x70C] + 0x60`. The numbers
  are `[context + 0x6B8] >> 8` (screen 22), the argument of the number
  drawer `0x0811B568` (screens 23 and 28; on 23, `[context + 0x700] >>
  4`), a number written at `0x0811C250` (28) and `[context + 0x594]`
  (29). A decimal string can hold any of the ten digits; which numbers
  each screen shows was not bounded.

Ten base sites name 48 run pictures: **all 48 are named by a value
their variable can take** — the 38 that rested on the run alone, the
nine that EXP-0028 had seen whole (97, 103 and seven of the counter's),
and digit 105.

### In the emulator (EXP-0033)

`read_run_variables.py --watch`: screens 22, 23, 28 and 29, each
entered by the forced tour's poke (§8dx) from a career profile's main
menu, then the forced tour's keys and A four times. While the screen is
shown, the variables are read in RAM at every frame.

| Screen | Frames shown | Seen |
|---:|---:|---|
| 22 | 608 | `[context + 0x6B8] >> 8`: 0 |
| 23 | 311 | `[context + 0x718]`: **0 … 19, every value**; `[context + 0x700] >> 4`: 0; `[context + 0x70C]`: 0 |
| 28 | 416 | `[context + 0x6A8]`: 0; `0x03006418`: 0 and 1 |
| 29 | 237 | `[context + 0x594]`: 0 |

No value fell outside its reading. The counter took every value the
code gives it — 0 is its value before the first draw — so pictures 128
to 146 are named at run time as well as in the code. The other
variables barely moved: a screen entered by a poke has no race or
upgrade behind it, so its numbers stay at zero. That bounds the run, not
the reading.

### What it settles

`export_screen_pictures.py` takes the reading: a picture of a run whose
variable is read is graded "read from the code … by a variable read",
and its colours are sure. **The 38 become sure: 169 of the menus' 226
pictures, from 131.** §8dw's control holds for them: of the 139 small
pictures whose bank is now sure (101 before), none uses a palette entry
its bank leaves at the key colour. `asset_balance.py` now counts 57 menu
pictures not
sure: 51 in a presentation palette, five on a program state's bank and
one inferred.

### Corrections

- §8dv: "a picture settled only by a run is marked so, and not counted
  as sure" — the variables are read here, and the 38 are sure.
- §8ed, item 2, first row, and the order of work, item 4 — done here.

### Limits

A static reading of one ROM. Each range is the writers this reading
found; a writer through a pointer it does not follow would widen it.
The run in the emulator moved only the counter of screen 23; the other
ranges rest on the code. Digit 105 keeps its own question (§8dv: its
banks differ on one index).

## 8ei. The pictures of the program states: four seen, and a control turned around

After §8eh the screen pictures not in sure colours were five graded
STATE — 34 in state 6, 38 and 44 in states 16 and 17, 46 and 47 in
state 18 — one inferred and 51 in a presentation palette. The question
was whether the five are drawn, and under which bank.

### Why EXP-0028 did not see them

The code says when each is drawn:

- **state 18** is the legal screen that alternates with state 1 on the
  way in. Its opening routine, `0x0810D358` (the word at
  `rom:0x786CC0`), draws one line of copyright by the language global
  `0x030057B0`: **45 for French (1), 47 for Italian (2), 46 for German
  (3), and nothing for English.** EXP-0028 ran in English, so state 18
  showed its background alone. Picture 45 had no site: it is passed as
  `movs r1, #0x2D` followed by a branch to the shared call, a shape the
  site reading (§8dv, §8eb) does not follow.
- **state 6** is the results. `0x0810B39C` switches on the race mode
  `0x030058A0` and draws picture 34 at (4, 136) for modes 1, 7 and 9 (or
  past 11); two more sites, `0x0810BCC4` and `0x0810BD4E`, draw it too,
  under conditions not read. A drag race is mode 2 (career 10), and EXP-0028 raced a drag.
- **state 17** is set at a race's end when the byte `0x030062F8` is 8,
  15 or 19 (§8dy), which nothing outside states 16, 17 and 25 writes.

### EXP-0034: `find_pictures_on_screen.py --states`

Five routes under EXP-0028's watch, each from a career profile
(`drive_career.profile(10, 8)`) placed before the first frame:

| Route | What is written | Frames |
|---|---|---:|
| `lang-french`, `lang-italian`, `lang-german` | the profile with its settings byte's language set to 1, 2 or 3 and its checksum made again; then the keys to the main menu | 6,001 + the walk each |
| `results-poked` | the career's first drag race, driven to its end; on the results (state 6), **a poke**: the race mode, 2, made 1 | 10,303 |
| `gate-poked` | the same race; at its start, **a poke**: `0x030062F8`, −1, made 8 | 15,511 |

A sighting is EXP-0028's: the picture found whole in the bitmap, for
two looks or more, while the palette RAM held some bank's colours at the
picture's indices.

| Picture | State | Bank of the palette RAM | Looks | At | Route |
|---:|---:|---:|---:|---|---|
| 34 | 6 | **6** | 2 | (4, 136) | `results-poked` |
| 45 | 18 | **5** | 9 | (0, 144) | `lang-french` |
| 46 | 18 | **5** | 7 | (0, 144) | `lang-german` |
| 47 | 18 | **5** | 7 | (0, 144) | `lang-italian` |
| 38 | 17 | 1 | **1** | (71, 130) | `gate-poked` |
| 44 | — | — | — | — | not seen |

Each copyright line appears in its own language's run and in no other.
Each is also found during the fades, under a palette that is no bank;
those looks are not sightings. A look is taken when the bitmap or the
palette changes, so a picture on a still screen counts once: 38 was
found whole once, under bank 1, in the 778 frames state 17 lasted —
below the rule of two. Gating state 17 by the poke worked; 44 was not
drawn in it.

### State 6 draws under bank 6, after all

§8dw used picture 34 as the control that failed: laid under bank 6 it
uses four entries that bank leaves at the key colour, so bank 6 was
taken to be not the bank it is drawn under. A scout over the same route
(not kept as a tool) read the palette RAM at every fourth frame of state
6: **213 of 390 looks are bank 6 exactly, with picture 34's first row
in the bitmap**; the rest are fades. So the
results are drawn under bank 6, and picture 34 is written into the
bitmap as it is: its four entries — 8, 16, 24 and 32, used by 14 of its
880 texels — show the key colour, magenta, on the screen. The export
keeps bank 6 and says so.

### What it settles

`export_screen_pictures.py` takes the sightings (`SEEN_IN_A_STATE`): 34,
46 and 47 keep the bank their state opens under and are now sure; 45,
which no site reading names, gets bank 5 from its sighting. **Menus'
pictures in sure colours: 173 of 226, from 169.** Left: 38 and 44 on a
state's bank, 165 inferred, and 50 in a presentation palette.

### Corrections

- §8dw, "state 6 fails … not the bank it is drawn under" — refuted: the
  results are drawn under bank 6 and picture 34 shows its four
  key-coloured entries. The rule "no small picture whose bank is sure
  uses an entry its bank leaves at the key colour" has one exception,
  34: of 143 such pictures, one.
- §8dx, "state 18 showed its background alone" — in English; the line
  is drawn by language.
- §8ed, item 2, the row "a program state's bank": 5, now 2 (38, 44).

### Limits

Emulator observations, not the console. 34 was drawn because the race
mode was poked; which events reach mode 1, 7 or 9 was not mapped. State
17 was reached by a poke of its gate, and 38 seen once, 44 not. One ROM.

## 8ej. State 17's two pictures: 38 and 44 under bank 1

§8ei left two pictures on a state's bank: 38 (`A SELECT`) and 44, named
only in the routines of states 16 and 17, which EXP-0034 opened by a
poke of the gate byte and saw 38 in once.

### How state 17 chooses what it draws

States 16 and 17 share a runner, `0x081143F0`, which calls one of 21
handlers by the byte `0x03006300` (the table at `rom:0x78C0D8`). Their
opening routines set that byte: state 16's (`0x08117BA8`) to 0, and
**state 17's (`0x08114358`) to the gate byte `0x030062F8` itself** — so
the 8, 15 or 19 that opens state 17 (§8dy) is also the sub-screen it
opens on. The gate then becomes 17.

- Picture 38 is drawn by `0x08117BF4` at (71, 130), from handler 0,
  when the byte `0x03006304` is 1 and `0x03006318` is 0; other handlers
  name it too, through sites §8dw gave no state.
- Picture 44 is drawn by `0x08117C8C` at (42, 127), from handler 1,
  with no condition.
- Handler 1 is entered when the byte takes 1: from the "back" byte
  `0x030062F0` (`0x08115930`) or the "next" byte `0x03006314`
  (`0x08115F38`), and the only constant 1 stored to the next byte is in
  handler 19 (`0x08117868`), which also sets the sub-screen to 8. No run
  here took that path.

### EXP-0035: `find_pictures_on_screen.py --state-17`

The career's first drag race, with **a poke** at its start: the gate
byte, −1, made 8. At the race's end the main loop sets state 17, which
opens on sub-screen 8 and moves to 3. Then sixteen keys one at a time,
and at the end **a second poke**: the sub-screen byte, 3, made 1, then
DOWN and UP. At every fourth frame the bitmap is searched for 38 and 44
and the palette RAM compared with the sixteen banks — every fourth
frame, not only when the screen changes, since EXP-0028's watcher counts
a still screen once.

| Picture | Sub-screen | Where | Palette RAM | Reads |
|---:|---:|---|---|---:|
| 38 | 3 | (71, 130) | **bank 1** exactly | 960, over the sixteen keys |
| 38 | 1 | (71, 130) | bank 1 | 6, as the poke took effect |
| 44 | 1 | (42, 127) | **bank 1** exactly | 174, after the poke only |

Both are where their sites put them; EXP-0028's watcher also counts 38
for seven looks, a sighting by its own rule. The keys did not move
sub-screen 3: it is waiting for something the run did not give it, a
reading of its look, not a finding.

### What it settles

`SEEN_IN_A_STATE` takes both, with bank 1, the bank state 17 opens
under. **Menus' pictures in sure colours: 175 of 226, from 173**, and
no picture rests on a state's bank any more. Left: 165, inferred, and 50
in a presentation palette — 42 of them bounded as unreached and unseen
(§8ec), the two fonts, 39 and 40, the tenth digit 105, three stubs and
background 65 (§8ed).

### Corrections

- §8dy, "the gate of state 17" — the gate byte is also the sub-screen
  state 17 opens on.
- §8ei, "38 seen once, 44 not" — both seen here.

### Limits

Two pokes: the gate byte and, for 44, the sub-screen byte. Which play
leads a player into state 17 (the routines of states 16, 17 and 25 hint
at link play by their look) was not read. Emulator, one ROM.

## 8ek. Pictures 39 and 40: state 17's sub-screens 16 and 20, under bank 1

§8dw found 39 and 40 named only in routines no screen or state reaches:
four of them, `0x0811545C`, `0x08116EE4`, `0x08117214` and `0x081174E8`,
each drawing 39 at (18, 61) and 40 at (211, 61). The question was who
calls them, and under which bank they draw.

### Who reaches them

Each of the four has one caller, and each caller lies in a handler of
state 17's sub-screen table (`rom:0x78C0D8`, §8ej): **handler 4 reaches
`0x0811545C`, 16 reaches `0x08116EE4`, 18 reaches `0x081174E8` and 20
reaches `0x08117214`.** The call graph of §8dw does not follow that
table, which is why the four looked unreached. (The test builds the
graph with the 21 handlers as entry points and finds exactly these
four.)

### EXP-0036: the same route, four more sub-screens

`find_pictures_on_screen.py --state-17`, with the sub-screen byte
`0x03006300` poked in turn to 1, then 4, 16, 18 and 20 — **pokes**,
labelled in the report — and the bitmap read every fourth frame for 38,
39, 40 and 44.

| Sub-screen poked | Pictures held | Where | Bank of the palette RAM | Reads |
|---:|---|---|---:|---:|
| 1 | 44 | (42, 127) | 1 | 174 |
| 4 | 44 (left from 1) | (42, 127) | 1 | 5 |
| 16 | **39, 40** | (18, 61), (211, 61) | **1** | 174 each |
| 18 | 39, 40 (left from 16) | as above | 1 | 3 |
| 20 | **39, 40** | (18, 61), (211, 61) | **1** | 177 each |

Both are where every one of their sites puts them, under bank 1, the
bank state 17 opens under. Handlers 4 and 18 call their routines behind
conditions this run did not meet: the screen kept what the previous
sub-screen had drawn for a few frames, then cleared.

### What it settles

`SEEN_IN_A_STATE` takes both (bank 1, EXP-0036), with the reason the
code reading gave them no state. **Menus' pictures in sure colours: 177
of 226, from 175.** Left: 165, inferred, and 48 in a presentation
palette: the two fonts (2, 48), digit 105, the stubs 27–29, background
65, and 41 pictures no site names and no run has shown — §8ec's 42 less
45, which §8ei saw.

### Corrections

- §8dw, "pictures 39 and 40 are named only in routines that neither a
  screen nor a state with a bank reaches" — state 17 reaches them
  through its sub-screen table.
- §8ed, item 2, the row "presentation, 39 and 40" — settled here.

### Limits

Each sub-screen was entered by a poke; how a player reaches 16 and 20
was not read. Handlers 4 and 18 were not seen drawing. Emulator, one
ROM.

## 8el. The 41 unnamed pictures: not in any of state 17's 21 sub-screens

> **Corrected (batch 691): 37, not 41.** Pictures 41, 42, 43 and 224 are drawn by `Logos_Run`
> (`src/game/logos.c`), the publisher's lines under the first logo, when the save's language is
> French, German or Italian; seen on the unchanged cartridge. The runs below were all in English.

§8ek found that state 17's table of sub-screen handlers hid four
routines from the call graph. 41 menu pictures were still named by no
site and shown by no run: 0, 15, 16, 21, 33, 41–43, 66, 69, 71, 75–79,
86–95, 106, 152, 158–163, 166, 167, 181–183, 186 and 224. The question
was whether any of the 21 sub-screens draws one.

### Static: the group names constants only

With the 21 handlers of `rom:0x78C0D8` and state 25's two routines
(`0x08117B14`, `0x08118098`) as entry points, the call graph reaches
**110 picture sites, every one a constant**: pictures 1, 2, 38, 39, 40,
44 and 48. No site in the group computes its picture, so none can name
one of the 41.

### EXP-0037: `find_pictures_on_screen.py --all-sub-screens`

The route of EXP-0035 (a drag race, the gate byte **poked** to 8), then
**the sub-screen byte poked** to each of 0 … 20 in turn — 2 last, since
its handler leaves the state — with DOWN and UP on each. The bitmap is
searched at one read in four for the 45 unsettled pictures and, as the
control, 38, 39, 40 and 44; EXP-0028's watcher runs as well. 28,293
frames; state 17 held until handler 2 left it (for state 13), and the
palette RAM was bank 1 for 26 of the 29 bitmaps the watcher kept.

| Control | Found on sub-screens |
|---:|---|
| 38 | 0, 1, 18 |
| 39, 40 | 16, 18, 20 (and 2 and 17, left over for a read) |
| 44 | 1, 3, 19, 20 |

**None of the 41 was found on any sub-screen**, by either search. The
fonts 2 and 48 were found as strips, as everywhere.

### What it settles

The 41 stay in a presentation palette, and the manifest now says why:
each carries "no call site, table or inline offset names it, and it was
not seen" in the walks and forced tour (EXP-0027, EXP-0028), the state
routes (EXP-0034 to EXP-0036) or any of the 21 sub-screens (EXP-0037).
That is a bound, not a proof that they are unused. The menus stand at
177 of 226 pictures in sure colours.

### Corrections

None.

### Limits

Each sub-screen was entered by a poke and held for about 720 frames
under two keys; a sub-screen that draws only after a particular input,
or with a link partner, would not show it. State 25 was not entered.
Emulator, one ROM.

## 8em. The French credits' slip, seen: the opening quote is lost

§8eg read the credits printer and one French legal line,
`rom:0x755EBC`, stored as `x"NISSAN" et les noms…` with no style digit:
the printer takes the byte after `x` as the style without looking at it,
so the line should be drawn from `NISSAN"`, its opening quote lost, with
a style value of `0x20` that no other line has. That was a reading of
the code; the credits had been run in English only (EXP-0029).

### EXP-0038: `find_pictures_on_screen.py --credits-pages`

Two boots, each with the career profile planted and its settings byte's
language set — English (0), French (1) — then EXP-0029's keys to
OPTIONS > CREDITS and the credits left to run. The routine counts its
pages in the word at `0x03000004` and **adds one as soon as a page is
drawn** (`0x08109F42`): while page *k* is on the screen the word holds
*k* + 1. (A first capture, taken at the counter's value, showed the
page before the one wanted in both languages — which is how this was
found.) Pages 50 and 57 are captured 40 frames after they appear, as
PNG beside the report, not committed.

| Language | Page 57 begins | Heading |
|---|---|---|
| English | `"NISSAN" and the names, logos, marks and designs of the NISSAN products …` | CREDITS |
| French | `NISSAN" et les noms, logos, marques et formes distinctives des produits NISSAN …` | GENERIQUE |

**The French line is drawn without its opening quote**, and the closing
one stays, as the reading said. The text is the same white as every
other legal line: ~~whatever the style value `0x20` selects, it does not
change the colour on this page~~ (§8eq: legal lines ignore it). Page 50, the control, is the same in
both languages but for its heading: `NISSAN MOTOR CO., LTD.` and the
names under it, lines the two lists share (§8eg).

### What it settles

§8eg's slip is the game's, and shows: a French player sees `NISSAN" et
les noms` on page 57. Nothing is re-exported — `reports/strings_unkeyed.json`
already records the line as stored and as the printer reads it.

### Corrections

- §8eg, "read, not seen: the credits were not run in French" — seen
  here.

### Limits

Emulator, one ROM; the page was looked at, not compared texel for texel
with a font rendering. What the style value selects was not read.

## 8en. Where the goal stands: closed, bounded, open

The goal set on 2026-11-11 is to finish identifying the cartridge's
assets and models and their conversion to GLB. §8ed took stock once;
§8ee to §8em have moved most of what it listed. This takes stock again,
from the records rebuilt on 2026-11-15 — the ledger
(`build_asset_ledger.py`), the asset index (`build_asset_index.py`), the
screen manifest (`export_screen_pictures.py`) and the cartridge map
(`map_cartridge.py`) — through `asset_balance.py`. Rebuilding changed
no tracked file.

### What is exported

| Kind | Files | Where |
|---|---:|---|
| GLB | 238 | 78 objects plain, 55 textured (36 cars from their atlases, 19 from the directory), 19 spoilers, 18 opponents, 18 cars with their spoiler, 10 sprite cards, 6 runtime-textured, 9 title-film cars, 5 × 3 track files, 5 × 2 maps |
| PNG | 2,308 | the 1,009 directory records, atlases, world pages, vinyls, rims, 381 screen pictures in colour and as indices, title film |
| WAV | 123 | 88 samples and 9 module renders in `out/audio/`, 26 effects in `output/effects/` |
| text | 2 reports | the keyed table (`reports/strings_keyed.json`) and the text it does not reach (`reports/strings_unkeyed.json`, §8eg) |

All 37 sets of the index are complete. Every store of the cartridge map
has an export or is stated to be no asset; 93.8 % of the image is read
by a store and 5.6 % is padding.

### Closed

| What | Count | Last section |
|---|---:|---|
| directory records with a kind and an owner | 987 of 1,009 | §8dq |
| objects identified, exported, textured where a page exists | 67 of 78 closed; 74 textured | §8dr |
| menu screen pictures in sure colours | 182 of 226 | §8ek, §8eo, §8fe |
| race screen pictures in sure colours | 151 of 155 | §8ef |
| the unkeyed text, with every string's pointer | 7,961 bytes | §8eg |
| audio exported | 123 WAV | §8ed |

### Bounded

Each of these was looked for and not found, within the stated scope;
the export carries it as it is, and the manifest or ledger says why.

| What | Count | Bound | Sections |
|---|---:|---|---|
| directory records nothing names | 22 | all 2 × 2, four texels; no table, flag or instruction names them | §8dq |
| objects nothing draws in the game as shipped | 11 (28, 36, 37–42, 63, 66, 76) | 63 and 66 only from a save edited by hand (§8dl); never alive in 80,339 race and attract frames on 32 tracks and 61,595 menu frames (EXP-0012, EXP-0013); 28, 63, 66 and 76 have no page, so stay plain | §8dc, §8dd, §8ee |
| menu pictures no site names | ~~41~~ 37: `Logos_Run` draws 41, 42, 43 and 224 in French, Italian or German (batch 691, §8el) | no call site, table or inline offset; not seen in EXP-0027, EXP-0028, EXP-0034 to EXP-0036, or any of state 17's 21 sub-screens (EXP-0037) | §8ec, §8el |
| race records 2, 3, 4, 115 | 4 | index ramps and zeros; nothing names them, a race does not show them (EXP-0032) | §8ef |
| records past each track's gate list | 23,592 bytes in 20 gaps | stale records, by their look | §8ds |

### Presentation by design

Seven menu pictures have no single right palette and none is missing:
the fonts 2 and 48, drawn under banks that differ; the stubs 27–29,
2 × 2 placeholders; background 65, drawn in the palette of the track
raced.

### Open

| What | Next experiment |
|---|---|
| ~~picture 165, inferred: 6,842 of its 9,216 texels were in screen 28's bitmap (§8dx)~~ | ~~find what makes screen 28 draw this variant of its panel~~ settled in §8eo: cut from background 153, bank 13 |
| ~~digit 105, whose banks differ on one index (§8dv)~~ | ~~see it whole on a screen~~ settled in §8eo: alike in its four banks but for one texel, a presentation by design |
| five unread table gaps, 15,904 bytes (`0x784DF8`, `0x78D94C`, `0x77B834`, `0x78CA74`, `0x786D48`) | none looks like art (§8ed); they are tables for the engine side, not open assets |

So two screen pictures are the last open assets; everything else is
closed, bounded with its experiment, or a presentation by design.

### Engine questions, kept apart

Not part of the goal and not counted above: how a player enters states
16, 17 and 25 (by their look, link play); which events give race modes
1, 7 and 9; what the credits' style value selects; the title film's
timing; the page flip and the band painter; German's credits falling to
English (read, not seen).

### Limits

The balance counts what the records say. "Bounded" is a scope, not a
proof of absence: each bound names the runs it rests on.

## 8eo. The last two: 165 is cut from a background, 105 differs by one texel

§8en left two open assets, both menu pictures: 165, "inferred" from a
partial sighting on screen 28 (§8dx), and 105, the tenth digit, whose
banks differ on one index (§8dv).

### Picture 165: a piece of background 153

No call site, table or inline offset names 165 (144 × 64). The one
`movs r1, #0xA5` before a call, at `0x0812766E`, is shifted left to 330,
a string id for `0x08127808`, not a picture. What EXP-0028 found on
screen 28 was not 165 drawn but **the screen's own background**: 165
lies in background 153 — the picture screen 28 shows under bank 13 — at
(48, 23), and **8,559 of its 9,216 texels equal the background's index
for index**. The other 657 are spread over the whole panel, a variant
of the same art (a tachometer dial). Picture 164 sits in the same
background at (112, 80), 94 % equal, and is drawn there by the site
`0x0811C200`.

Sharing the background's indices on 93 % of its texels puts 165 in the
background's palette: under bank 13 it uses no entry the bank leaves at
the key colour, and it reads as one dial. The export now gives it bank
13 as **read from its background** (`CUT_FROM_A_BACKGROUND`,
`cut_share`), sure. Whether the game ever draws the variant was not
found: no site names it.

### Picture 105: alike but for one texel

The digit 9 is drawn by the five digit sites of §8eh on screens 22, 23,
28 and 29, which load banks 12, 9, 13 and 14. Of its 79 inked texels,
**78 have the same colour under all four**; the last, index 255, is
white (`0x7FFF`) under banks 9, 13 and 14 and `0x1C80` under bank 12,
screen 22's. No single palette is right for every screen that draws it,
as for the two fonts; it is shown in bank 13, one of the three that
agree, and graded "PRESENTATION by design" (`ALMOST_ALIKE`).

### What it settles

**Menus' pictures in sure colours: 178 of 226** (182 since §8fe); the rest are the 41
bounded as unnamed and unseen (§8el) and seven a presentation by design
(the fonts 2 and 48, digit 105, the stubs 27–29, background 65). With
the race's 151 of 155 (its four 8-bit records bounded, §8ef), **no asset
of §8en's balance is open any more**: every line is closed, bounded by
named experiments, or a presentation by design.

### Corrections

- §8dx, "picture 165 was not seen whole: 6,842 of its 9,216 texels were
  in the bitmap of screen 28 … an inference" — those texels were the
  background; 165 is cut from it, and its bank is read from it.
- §8en, "Open: picture 165 … digit 105" — settled here.

### Limits

The bank of 165 rests on shared indices, not on a sighting: no site
draws it. 105 was not seen whole on screen 22. One ROM.

## 8ep. Race modes: no single-player path gives 1, 7 or 9

The first engine question §8en set apart. §8ei found that the results
(state 6) draw picture 34 only for race modes 1, 7 and 9, or past 11, and
saw it after poking the mode to 1. The question was which events give
those modes.

### Where the mode comes from

The mode global `0x030058A0` is copied from the context's `+0x4C` when a
race is built, or taken from a link record's nibble (save spec §5al).
`scripts/read_race_modes.py` reads every single-player writer of `+0x4C`
that passes a value:

| Path | Code | Values |
|---|---|---|
| custom race, by row of the race-type menu | `0x0811F00C`, six arms at `rom:0x11F02C` | CIRCUIT 0, DRAG 2, DRIFT 3, LAP KO 4, TIME TRIAL 5, FREE RUN 6 |
| random race | `0x0811E754`: `0x0812CA6C(7)`, drawn again while it is 1 | 0, 2, 3, 4, 5, 6 |
| career, by discipline and event kind | `0x0812B8B4` | discipline 0 → 2, discipline 1 → 3; event kind (byte `+5` of `rom:0x78D9D4`) 8 → 5, 4 → 0, 16 → 4 |

The 80 career events carry kinds 1 (15), 2 (15), 4 (26), 8 (10) and 16
(14). **No path gives 1, 7 or 9**; the random race even refuses 1 by an
explicit compare. The values agree with what the project measured: a
career drag runs in 2, a drift in 3, a career circuit in 5 (save spec
§5al), a linked circuit in 0 (§5aq).

### A mode 1 that was the poke's

Driving the career by poke — the main menu asked for screen 15
(UNDERGROUND CHALLENGE), then CIRCUIT, LEVEL 1 and its first event — a
race started with the mode at **1** and `+0x4C` still holding 1: the
list's discipline index, copied as it was, with the career's translation
(`0x0812B8B4`) not run on the way. The project's own walks of the career
through its menus measured 5 for the same discipline. So that mode 1 is
the poke route's, not a path of the game; it is recorded here so that it
is not taken for one. (The race could not be finished either: holding
the accelerator for 24,000 frames left the car against a wall.)

### What it settles

Picture 34's branch on the results is reached in single play by no
path found: only the link's record nibble, which one console cannot
reach (save spec §5ao), could set 1, 7 or 9. §8ei's sighting under a
poked mode stands as the picture's colours; whether a player ever sees
it is open with the link.

### Limits

A static reading of the writers that pass a value; writers that copy a
value from elsewhere (the link record, the poke route) are named, not
bounded. One ROM.

## 8eq. The credits' style value: a palette offset, which legal lines never use

§8eg read that each credits line opens with a style byte, and §8em saw
the French legal line whose quote was taken as its style drawn in the
same white as every other line. The question was what the style value
selects.

### In the code

- The line printer (`0x08109F18`) turns `'0'` or `'1'` into a value of
  0 or `0x10` and passes it as the second stack argument of the line
  drawer `0x08107B34`, which hands it down through the text drawer
  `0x08146A0C` (whose other stack arguments are x, y and the alignment:
  1 centred, −1 right-aligned) to the glyph drawer `0x081468CC`.
- **The glyph drawer writes each texel as the glyph's value plus that
  argument** (`ldr r6, [sp, #0x2C]` then `adds r2, r2, r6` at
  `0x08146944`, and the same at `0x081469BC` on its other path). So the
  style is a **palette offset**: a name's glyphs use entries 1 to 7, a
  heading's 17 to 23.
- Under bank 1, the credits' palette (§8dy), entries 1–7 run from black
  to white and 17–23 through greens: names white, headings green.
- **The legal printer (`0x0812CB10`) never reads its style argument**:
  no load of `[sp, #0xC0]` between its entry and its return at
  `0x0812CCEE`, and both its calls to the line drawer pass a style of 0.
  The style byte of a legal line is skipped and its value thrown away.

`export_unkeyed_text.style_reading` checks the two adds and the absent
load, and refuses an image where they differ.

### On the screen (EXP-0038)

Page 2 was added to EXP-0038's captures: `Executive Producer` over
`Warren Wall`, in both languages. Measured from the PNG, the heading's
rows are green (`(41, 255, 41)` the commonest ink) and the name's white
(`(255, 255, 255)`), in English and in French alike. Page 50, which
§8em had taken as a heading over names, is three legal lines
(`x1NISSAN MOTOR CO., LTD.`, `x0Nobukazu …`), and is white throughout,
as legal lines always are.

### What it settles

The French slip of §8eg costs its line the opening quote and nothing
else: the quote's value as a style is never used. Every legal line is
drawn in the name colours, whatever its digit.

### Corrections

- §8eg, "a line that starts with `'x'` is a legal line: its style is the
  next byte's low four bits" — the byte is skipped as a style, but the
  legal printer never uses it.
- §8em, "whatever the style value `0x20` selects, it does not change the
  colour on this page" — it selects nothing: legal lines ignore it. And
  "Page 50, the control, … `NISSAN MOTOR CO., LTD.` and the names" —
  those are legal lines too.

### Limits

Page 0, which holds the bytes `0x99` and `0xA5`, was not captured: it is
on the screen too briefly for the capture's 40-frame wait, which caught
page 1 being drawn instead. What the font draws for those two bytes is
still not read. One ROM, emulator.

## 8er. The title film is played by a script

§8du found the nine frames of the title film and saw the offset at
`0x03006200` step through them in a loop of about 3,060 frames, at
uneven intervals. The question was what sets the pace.

### A byte script and its interpreter

`0x0810C358` runs a **script** at `rom:0x78BE48` with its counter at
`0x03006204`, through a table of 13 handlers at `rom:0x10C3B8`. A command
that has not finished returns and is called again on the next frame; one
that has moves the counter on, and the next command runs at once.

| Opcode | Bytes | What it does |
|---:|---:|---|
| 0 | 2 | wait until the clock `0x030057D8` is *n* past the last mark (`0x0300620C`) |
| 1 | 3 | turn the heading `0x030061F4` by 2 a call towards *a* (mod 100); the third byte gives the direction |
| 2 | 2 | set the heading |
| 3 | 2 | set the distance `0x030061F8` to 500 *n* |
| 4 | 2 | move the distance towards 500 *n*, 500 a call |
| 5 | 2 | set the tilt `0x0300609C` |
| 6 | 2 | move the tilt towards its target, `0x800` a call |
| 7 | 3 | distance and tilt together; done when both are |
| 8 | 3 | **film**: apply the next frame (§8du); the two bytes are the part's kind and choice |
| 9 | 2 | write `0x030000B4` and redress the car (`0x0810293C`) |
| 10 | 2 | write `0x03005590` and redress the car |
| 11, 12 | 1 | end (`0x030061D4` = 1) |

`export_title_demo.read_script` decodes it: **49 commands, 116 bytes**,
ending on 12 at `+115`. It sets the camera, turns it, writes 8, 16, 33
and 2 to `0x030000B4` with a wait of 15 after each (by its shape, four
body colours shown in turn; ~~what the global holds was not read~~ §8es: the paint record — Blue, Steel Blue, Metallic Yellow, Red), turns
again, then plays the nine film frames between camera moves. Its film
commands name the parts: (5, 2), (5, 9), (5, 1), (0, 6), (0, 3), (1, 2),
(1, 1), (2, 2), (5, 6) — kind 5 the vinyls, 0 and 1 the front and rear
bumpers, 2 the skirt, as §8du's looks are. The second bytes match §8du's
labels for six of the nine (2, 9, 2, 1, 2, 6); for vinyl 3 and the front
bumpers 4 and 2 they read 1, 6 and 3 — another numbering, and the
drawer does not use them.

**How a frame is applied depends on its kind.** For kinds 0 and 1 the
command loops in one call until all 200 rows are drawn: a bumper appears
at once. For the others it draws ten rows a call, five each side of the
middle row going outwards, and finishes in 20 calls: a vinyl or the
skirt is wiped in from the middle.

### The pace (EXP-0039)

`export_title_demo.py --script-timing`: the game booted, pressed on to
the title and left alone; the script's counter, the clock and the film's
offset read at every frame for 9,000 frames.

- **The clock `0x030057D8` counts the menus' world's rendered frames**:
  603 ticks in 2,473 emulator frames over one run of the script, 4.1
  frames a tick, about 14.6 a second.
- A **wiped** film frame takes **20 or 21 ticks** (80 to 106 emulator
  frames); a **bumper** frame **one tick**.
- A wait of 12 after a wiped frame passes at once: the film command does
  not set the mark, so its 20 ticks have already covered the 12. After a
  bumper it waits its 12 ticks.
- The script runs 603 ticks, from the first camera command to the end;
  the title then holds for about 580 frames and the script starts again.
  One loop is about 3,050 frames, as §8du measured.

### Corrections

- §8du, "each wiped in row by row from stored differences" — the vinyls
  and the skirt are; the four bumper frames are applied in one call.

### Limits

The clock's rate is the emulator's rendering of the menus' world; on a
console the rate may differ, and the script counts ticks, not time. What
`0x030000B4` and `0x03005590` hold ~~was not read~~ is read in §8es: the paint and the window tint. One ROM.

## 8es. The script's two settings: the paint and the window tint

§8er left the script's commands 9 and 10 as "write `0x030000B4`" and
"write `0x03005590`", each followed by a call to `0x0810293C`. Both
words were already named in the project:

- `0x030000B4` is **the car's paint record** (`probe_opponent_dress.py`,
  `PAINT_WORD`): a record of the paint table at `rom:0x1F2338`, whose
  fifteen shades the game writes to palette entries 209–223
  (`build_car_texture.PAINT_TABLE`);
- `0x03005590` is **the window tint** in force (§8dj), one shade of paint
  record *t* written to entries `0xC0` and `0xD0`.

The script uses command 9 four times and command 10 never: it shows the
car in paints 8, 16, 33 and 2 — by the keyed table's names
(`TEXT_UGBODY_PAINTS<r+1>`), **Blue, Steel Blue, Metallic Yellow and
Red** — fifteen ticks each, then plays the film in red.

### Seen (EXP-0039, again)

The run of §8er was repeated with the paint word, the tint word and
palette entries 209–223 read at every change of the script's counter.
Matched against the paint table, the body's entries are record 0 before
the script, then records **8, 16, 33 and 2 in turn**, each from the
change after its command (the call redresses the car on its next
frame); they stay record 2 to the end. The tint stays 0 throughout.

### Corrections

- §8er, "by its shape, four body colours shown in turn; what the global
  holds was not read" — read here: the paint record; and "what
  `0x030000B4` and `0x03005590` hold was not read" — the paint and the
  tint.

### Limits

What `0x0810293C` does beyond the paint was not read. One ROM, emulator.

## 8et. A track's second line set

**Question.** What are the 29,832 bytes that §8ds left open in the 32
gate slots: the records numbered out of order after a track's gates,
up to the filler?

**Answer: the lines of the track's other road, then erased lines.** The
decompiled code reads them:

- `World_CountGroupRecords` (`rom:0x101D80`, `src/game/race_scene.c`)
  takes the slot (the group's fifth pointer). It starts at record *n*,
  where *n* is the first halfword of the group's second block, the
  number of main lines. It counts records up to the first whose first
  word is `0x7FFFFFFF`, stopping at record 255 at most, and stores the
  count at `0x0300007C`.
- `Car_UpdateLapProgress` (`rom:0x1325B8`, `src/game/path_lines.c`)
  tracks a car across both sets: `line` in the main set, `altLine` in
  the second. A main line's +0x16 (`link`) gives the second-set line it
  stands for; `0xFFFF` means none.

A record is the gate record of §8: two ends, a Q12 normal at +0x10, a
path point at +0x14 and the link at +0x16. In the main set the point
equals the record's number, which is why §8's reader stops where the
self-numbering stops. In the second set the points are the other
road's, so they look "out of order".

| Measured on the 32 tracks | Value |
| --- | --- |
| tracks whose main lines have links | 18 |
| links that fall outside the second set | 0 |
| second-set lines per track | 11 to 40 |
| bytes of second-set lines | 20,088 |
| bytes of the end mark and erased lines | 9,744 |

**The erased lines.** After the mark, records keep their normal, point
and link, but `0x7FFFFFFF` is written over all four coordinates (406
records, every one). They look like lines
deleted in the authoring tool, which wrote the mark over the points and
left the rest. The game never reads them: its count stops at the first
mark.

**Recorded.** `scripts/map_cartridge.py` (`second_line_set`) now covers
each slot as the second line set, the end mark with the erased lines,
and the filler. The cartridge's open bytes go from 49,162 in 44 gaps
to 19,330 in 12.

### Limits

The second set was read in the code and measured in the cartridge, not
watched in a race. Which road it is on each track (a shortcut, the
drag strip's other lane) was not drawn.

## 8eu. The last open tables, cut at the code's names

**Question.** §8ds left twelve gaps open, 19,330 bytes, among the small
tables around the string table. The decompiled code now names most
addresses in that area. Do the names account for the gaps?

**Answer: all but one.** Eleven gaps are tables that the code reads
under a name in `ghidra/symbols.csv`. `map_cartridge.py` now cuts
whatever the stores leave open (padding apart) at each named data
address; each piece runs to the next name. 130 tables cover 19,656
bytes. A piece is `declared`: its end is where the next name starts,
which is this project's statement, not a count read from the
cartridge.

Where a C declaration gives a length that can be counted (an element
of known size and constant dimensions), the length was compared with
the piece:

| Declarations compared | Equal | Longer than the piece | Shorter |
| --- | --- | --- | --- |
| 15 | 15 | 0 | 0 |

The largest gap, 6,176 bytes after the car table, is
`sPartPercents[10][5]` (200 bytes) and then `sCarHandling`, 18 records
of 332 bytes (5,976). The other 115 pieces have a declaration with an
open length or a struct of unknown size; their length is bounded only
by the next name.

**Two stores added.** Both were already known:

- The menus' world of §8dd, read through the group in front of group 0
  (`0x7867B0`): a 16-byte header and its one 164-byte placement.
- The sound library's banner text at `0x7574AC`, which nothing reads.

**Left.** One gap: the 256 bytes between scene 4's strip and its two
pages (§8ds). The code map's 1,034 unknown bytes outside code all lie
in art stores:

- four rows of 128 bytes in the scene asset store;
- three of 63 bytes near the asset store;
- the 256 bytes above;
- a few short runs.

### Limits

A name says that the code reads from that address. It does not say
that the table ends where the next name begins. The 115 pieces without
a countable length may hold the end of one table and the start of an
unnamed one.

## 8ev. A texture record of kind 1 is a strip of colours

The cartridge map's last open gap, 256 bytes at `0x37AA44`, holds
BGR555 colours. They go on from the strip of scene 4's page 2, which
ends at `0x7FF4`. A texture record of kind 1 (its halfword at +0x02)
holds colours at two bytes a texel, not indices.

Each scene description names one at +0x5E: record 2 in scenes 0 and
4, records 3 to 5 in scenes 1 to 3. `Screen_OpenFromScene`
(`src/game/background.c`) copies 512 bytes of it into `gSkyGradient`,
the line interrupt's colours. The strips measure 1 x 128 in scenes 0
to 3 and 1 x 256 in scene 4. At two bytes a texel, each runs exactly to
the next record's offset.

Counted at one byte, as before, scene 4's second half stayed open.
Scenes 0 to 3 left four rows of 128 unknown bytes in the code map
(§8eu). `scripts/map_cartridge.py` (`COLOUR_STRIP`) sizes them
now. The map has no open byte, and the code map has 266 unknown bytes
outside code instead of 1,034.

## 8ew. Three menu pictures of class 11

A screen picture's +0x22 is 40 divided by its bits per pixel. The
menus' directory has 206 records with 5 (eight bits), 17 with 10 (four
bits) and three with 11: pictures 27, 28 and 29. Those three declare
2 x 2 pixels and hold 15, 14 and 14 at +0x20. Each heads a 64-byte
slot that runs to the next record. No drawing site passes their
numbers (`scripts/read_picture_sites.py`, 466 sites). Their bytes are
rows of four halfwords, each row shifted by one from the previous, and
the run goes on from slot to slot. They are not decoded.

## 8ex. The sky gradients, exported

`scripts/export_sky_gradients.py` writes the five strips of §8ev as
colour PNG, one row per stored colour, with a manifest of their
colours. Scenes 0 to 3 are night skies, black down to a glow of
colour at rows 62 to 64: blue, pink, white and crimson. Scene 4 (the
menus) goes from blue to a pale cyan. Past row 64 each 128-colour
record is black. Which screen line takes which colour is
not exported: it depends on the horizon.

`scripts/map_cartridge.py` declares such a slot (`PIXEL_CLASSES`,
`MOST_SLOT`) instead of counting one byte. The code map's unknown
bytes outside code drop from 266 to 77, all short runs.

## 8ey. The veneer after the title film

*Since batch 606 the film and this veneer are built from `src/data/title_film.s`; the film's
frames go through PNG files and come back byte for byte (`scripts/title_film.py`), which
confirms §8du's reading: the authors' tool counts at most 128 pixels at a time.*

Nine bytes stood open between the title film's last frame (ending at
`0x745D1F`, §8du) and `sLanguageOrder` (`0x745D28`). The first is a
zero that word-aligns what follows. The other eight are a linker's
Thumb-to-ARM veneer:

| ROM | Bytes | Instruction |
|---|---|---|
| `0x745D20` | `78 47` | `bx pc` (Thumb): enter ARM at `0x745D24` |
| `0x745D22` | `C0 46` | `nop` (Thumb) |
| `0x745D24` | `72 02 A3 EA` | `b` (ARM), 24-bit distance `0xA30272` |

Taken literally, the `b` lands at `0x070066F4`. A `b` reaches 32 MB
either way, and the distance it holds is the distance to `0x030066F4`
modulo 2^26. `0x030066F4` is `gIwramDivide`, the word that holds the
address of the IWRAM division. The veneer was therefore built for a
direct call to that symbol, a call no `b` from the cartridge can
make.

~~**Nothing calls it.**~~ One `bl` was built for it, out of reach (§8fa).

- ~~No Thumb `bl` in the image targets `0x745D20`~~ (one does, modulo
  2^23: §8fa), and no word of the
  image holds `0x08745D20` or `0x08745D21`.
- The game calls the division through the pointer (`DIVIDE`), not
  through this veneer.
- `bx pc; nop` (`78 47 C0 46`) occurs once in the whole image, so
  this is the image's only such veneer. The code map's `arm_veneers`
  list is empty because no call reaches it.

`scripts/map_cartridge.py` reads the veneer (`veneer_target`,
`DIVIDE_VENEER`). It refuses an unaligned or short place, a missing
`bx pc` or `nop`, and a conditional branch. It declares the eight
bytes as code. The code map's unknown bytes outside code drop from 77
to 69. `map_code.py` lists the eight bytes as a declared ARM range.
It does the same for the renderer's block. It never seeds a `bx pc`
veneer as a Thumb function, because Luvdis cannot read one. The
rebuild stays identical.

### Limits

Which object asked for the veneer is not known: no relocation
survives in the image. The truncated distance suggests a linker that
did not check the reach of the branch it wrote. That is a reading of
the bytes, not a known fact about the toolchain.

## 8ez. The word that closes the gate directory

The four zeros at `0x786A54` were counted as unknown by the code map
and as padding by the cartridge map. They lie between the gate
directory's 164 words and `sTrackScenes` (`0x786A58`). They are a
null pointer: the fifth word of the directory's last group.

- `sGroupRecordLists` (`0x7867B0`) is read in groups of five pointers.
  Its group 0 is the menus' world ("The world the menus keep loaded"
  above), and its groups 1 to 33 are the directory's groups 0 to 32.
- 34 groups of 20 bytes run from `0x7867B0` to `0x786A58`, exactly
  where `sTrackScenes` begins.
- The track table (`0x786618`, 34 records of 12 bytes) names group `t`
  in record `t`'s byte `+0x01`. Its last record, 33, names group 33.
- Group 33's first four pointers are group 11's (the directory's group
  10, as `directory_tail` already found). Its fifth, the gate table, is
  null. That track record therefore reuses track 10's geometry and has
  no gates. Whether a menu ever offers it is not read here.

`scripts/extract_track.py` keeps its count of 164 words, the
directory's non-null words. `scripts/map_cartridge.py` adds the null
as group 32's gate pointer. It refuses to do so when the word is not
zero or does not close a group of five.

The one zero at `0x745D1F` before the veneer of §8ey word-aligns the
ARM code. `map_code.py` now counts one to three zeros as padding
when they end at a word where ARM code starts, as it already did
before data. That changes only this byte.

The code map's unknown bytes outside code drop from 69 to 64. What
remains is two runs:

- the 56 bytes before `sCarModels`, with no reader (batch 548);
- 8 zeros at `0x78CA74`, after `sLampPictures`. The code reads that
  table only for lamps 0 to 2, so the 8 zeros lie beyond any index
  the code uses.

## 8fa. The veneer's caller, out of reach too

Correction to §8ey: one call was built for the veneer.

The rebuild has always reported one call that leaves the cartridge:
the Thumb `bl` at `rom:0x142FD0` (`02 F6 A6 FE`, in `Velocity_PushBackAlongAxis`,
`src/game/engine_wide.c`). It goes to `0x07F45D20`, and the decompilation
log describes it under "A call that leaves the cartridge". That target
is the veneer's address, `0x08745D20`, less `0x800000`.

A `bl` holds a 22-bit distance in halfwords and so reaches 4 MB either
way. The veneer is `0x602D4C` bytes past the call. That distance,
taken modulo 2^23, is `-0x1FD2B4`, which is what the `bl` holds.

The routine at `0x142EF0` divides through this call, so the chain
reads:

1. the `bl`, built for the veneer and short of it by `0x800000`;
2. the veneer, its `b` built for `0x030066F4` and short of it by
   `0x04000000`;
3. `0x030066F4`, `gIwramDivide`, a word that holds the IWRAM
   division's address. Called directly, the CPU would run that
   address as an instruction.

No step reaches the next. No other `bl` of the Thumb ranges targets
the veneer modulo 2^23. The rest of the game calls the division
through the word (`DIVIDE`).

**Changes.**

- `scripts/map_cartridge.py` names the caller (`DIVIDE_VENEER_CALLER`)
  in the veneer's label.
- `src/game/engine_wide.c` says the same in its comment on
  `sub_07F45D20`.

A test checks the caller's target and that it is the only one.

### Limits

Whether `Velocity_PushBackAlongAxis` runs at all is still not read. If it does, its
call would leave the cartridge. Which toolchain wrote both truncated
distances is a reading of the bytes, not a known fact.

## 8fb. The title script's camera, and the distance nothing reads

Correction to §8er: the distance at `0x030061F8` moves no camera.

**Question.** §8er listed three camera settings in the title script: the
heading, the distance and the tilt. Which of them place the camera?

**Answer.** The heading and the tilt. `Camera_PlaceView` (`rom:0x0FF754`)
runs with the garage flag set and `gViewMode` (`0x030057A8`) at 4, and puts the
camera at the car's place plus `sin(h) * tilt >> 14` along x and
`cos(h) * tilt >> 14 + 0x2000` along z, where *h* is `gViewHeading.y`
(`0x03000214`) and *tilt* is `0x0300609C`. The tilt is the circle's radius.

The distance word `0x030061F8` appears in five literal pools:
`0x0810C26C`, `0x0810C4E8`, `0x0810C524`, `0x0810C61C` and `0x0810CC44`.
All five are in `Title_Open`, `TitleScript_Run` and
`TitleCamera_MoveDistance` (`rom:0x10C018` to `0x10CCAC`), which set
the word or compare it with their own target. No other routine
reads it, so commands 3, 4 and 7 only take time.

### Seen

`probe_title_car.py` records the title from boot over 9,000 video frames.
`title_script_model.py` works the script and the camera out over three
runs of the film, 1,606 frames, and every value is exact: the camera's
x, z and sector, and the script's globals at `0x03006204`, `0x0300620C`,
`0x030061F4`, `0x030061F8`, `0x0300609C`, `0x03006200`, `0x030061E8`,
`0x030000B4`, `0x03005590`, `0x030061D4`, `0x03000214`, `0x03005948`,
`0x030061EC`, `0x03006208` and `0x03005950`.

### Corrections

- §8er, opcode 3 "set the distance `0x030061F8` to 500 *n*" and
  opcode 4 "move the distance": both are right about the word, but
  nothing reads it, so neither moves the camera.

### Limits

The scan covers aligned literal words only; an address built in a register from a base would not
be seen, and none of the title's routines builds one. One ROM, emulator.

## 8fc. Settled by the sources (batch 702)

The code of the game is now read whole in `src/`. This table gathers the questions of this document that it
answers. The old sentence is struck in its own section, with the answer after it. What is still open is in one
list only: [STATUS](../STATUS.md#open-questions).

| Asked in | Question | Answer | Where |
|---|---|---|---|
| §6 | what the 48-byte records at `0x660000` are | sectors of the first city; the constants are the ground's slope | `struct TrackNode`, `include/world.h`; `src/data/city_plans.c` |
| §6 | what the directory at `0x7867C4` is | part of the 34 track groups' five lists | `sGroupRecordLists`, `src/data/tracks.c`; `src/data/track_lists.c` |
| §6c | how the garage's ground is drawn, what the fold and the drift are | two floor sectors side by side; the fold is their joint; the drift is whole-number arithmetic, perspective every 16 texels | `src/game/render_floor.c`, `render_box.c` |
| §8b, §8o | what `+0x10` and `+0x14` of an edge do | the picture's v at the wall's top, at each end; `+0x14` counts only with flag `0x80` | `src/game/render_clip.c`, `src/game/asm/render_emit_wall.s` |
| §8b | what `+0x28` is | the wall's first column of its page, not a bit field | `wallU`, `struct TrackPoint`, `include/world.h` |
| §8c | what the pictures 190 to 193 are | a white square, two ceilings with lamps, a yellow grid | `src/data/city_pictures.s` |
| §8c | how a floor's u and v become texels | 16,384 to a pass; u over the width `+0x0C`, v over the height `+0x0E` | `src/game/render_clip.c`, `render_floor.c` |
| §8f, §8h | what the twenty `+0x2A` name, and where the list is | moving parts, in a list made in RAM at the track's loading | `struct TrackEdge`; `src/game/track_tables.c`, `track_platforms.c` |
| §8h | what bit 6 of `+0x2F` is | a wall that stops only what is above its top | `WALL_LOW`, `include/track.h`; `src/game/collisions.c` |
| §8g, §8bn | a ceiling's u and v | the floor's own, the same points drawn at the ceiling's height | `src/game/render_box.c` |
| §8g | how a ceiling reads a wall's page | as plain rows; the renderer looks at no kind | `src/game/render_box.c`, `render_floor.c` |
| §8j | the fields of a placement and of a path's point | all named; the point's `+0x0A` is a direction | `struct Entity`, `include/entity.h`; `struct PathPoint`, `include/world.h` |
| §8k to §8bt | how much of its page a wall takes **across** | `+0x40` / 256 passes, whatever the page and the camera; 1,024 was measured on a wall seen in part | `src/game/render_clip.c`, `src/game/asm/render_emit_wall.s` |
| §8k to §8cb | how much of it a wall takes **down** | `+0x18` / 128 texels, from `+0x10` / 128 at the top | `src/game/asm/render_emit_wall.s` |
| §8v | what reads `+0x08` and `+0x0C` of an edge | the routine that puts a sector's points in the view | `src/game/asm/render_view_sector_points.s` |
| §8z, §8aa | whether the odd items and all the race layouts are drawn | no: groups 5 and 6 of the race, 1 and 2 of the menus are started by nothing | `src/game/race_open.c`, `src/data/screen_table.c`, `src/data/menu_sprites.c` |
| §8ab | what `+0x04` of a track is | 0.33 or 0.30, read by nothing | `unusedShare`, `include/race_data.h`; `src/data/tracks.c` |
| §8bp | whether the garage's chevrons are a ceiling | no, its floor | `src/game/render_box.c`; `sMenuWorldNodes`, `src/data/track_lists.c` |
| §8cf | the arithmetic of the flats | read whole | `Render_DrawFlat`, `src/game/render_floor.c` |
| §8cz, §8dq | what draws the objects 28, 36 to 42, 63, 66 and 76 | nothing in the game as shipped; a save edited by hand, with 21 or 24 as its spoiler, makes the garage ask for 63 or 66 (§8dl) | `include/model_numbers.h` and the writers of `mesh` named in §8cz |
| §8db | what tells spawn points 90 and 91 apart | nothing in the game: the type decides | `src/game/traffic.c` |
| §8do | what shows a paint's first halfword | the traffic: the panes of four vehicles, and the bus's end wall and roof edge, seen in a race | `src/game/race_open.c`, `render_span8.c`; `scripts/probe_traffic_paint.py` |

**What this rests on.** The sources give back the cartridge to the byte. The laws of the walls, floors and
ceilings were also run as models beside the game: 1,558 race pages and 1,012 garage pages, no byte apart
([engine doc](../docs/NFSU2_ENGINE.md)), on an emulator. Which of the 57 bent pages were among them is in §8fd.

## 8fd. The bent pages, all seen but one; and walls that are not there (batch 705)

§8bj counted 57 pages whose table of lines is bent and that the third city does not name, so that no measurement of
that time could reach them. This section says which ones the game has since shown, and what the search turned up.

### Seen in played races

`scripts/probe_sector_pixels.py` now tells which picture each byte of a wall comes from, and whether its column read a
line that is not the one of its number (`walls`). One race of each of the 30 tracks was played again in both views,
1,623 pages, no byte apart:

| Of the 57 | Count |
|---|---|
| shown with bent columns | 52 |
| shown, by a wall that uses the straight start of the table only | 1 (173) |
| not met by the camera | 4 (92, 94, 107, 112) |

These are the very pages of batch 663: the 60 races gave the same counts one by one, so this is what they showed.

### Seen from a camera put before them

`scripts/probe_wall_pages.py` does not wait for a race to pass a wall. It holds the game as `Render_DrawBoxes` is
called, writes a view and a list of boxes where the renderer reads them, and has the cartridge's own routine draw.

| The four cities, on mGBA | Count |
|---|---|
| Pictures that a side names | 149 |
| Of them, drawn by at least one wall, and shown | 144, 144 |
| Pages drawn (a picture and a city each), 38,400 bytes compared in each | 220 |
| Bytes apart | 0 |
| Bent pictures among them, shown with bent columns | 84, 81 |

- **Of the 57, 55 show their bent columns**, byte for byte the model's: 92, 107 and 112 among them.
- **Picture 92 is on no track's way.** Its six walls close a sector that nothing leads to (below).
- **Picture 94 is never drawn.** One side names it, and that side is an opening. So do pictures 21, 25, 50 and 51,
  which are not bent.
- **Picture 173 is drawn, and never bent.** Its only wall (sector 66 of the fourth city, side 3) is 32 units long
  and takes 64 columns, from the fourth on, where the table is straight up to the 127th. Pictures 138 and 141, which
  the third city names too, were only seen so.

### A named page is not a wall

4,184 sides name a page and 3,487 are walls that the renderer can draw:

| Sides that name a page | Count | Why nothing is drawn |
|---|---|---|
| Openings | 681 | bit 0 of `+0x2E` (`WALL_SOLID`) |
| Sides of a sector that others stand for | 16 | bit 3 of the sector's `+0x12` (`NODE_CHAIN`): `Render_DrawBox` draws the sectors of its chain and goes back |
| Walls | 3,487 | |

An edge that moves has flags of its own in memory, copied from the point's at the loading (`Track_CopyFlags`). One of
the 681 has such an edge, number 4 of the first city, and nothing found clears its bit. Nine of the 3,487 have no
height when the track is loaded; two of them get theirs from a moving edge.

The GLB maps had a wall across each of these openings. `is_drawn` in `scripts/extract_track.py` leaves them out, and
the export leaves out the faces of the six sectors that a chain stands for. In the third city the sectors of a chain
cover less than half of the one they stand for: the maps have four holes there, where the game draws no floor either.

### A wall that names a floor's page

32 of the walls drawn, 27 in the first city and five in the fourth, name pages 16, 17, 23, 24 or 49, of kind 0. The
wall's drawer does not look at the kind: it takes the numbers of the lines at `+0x04`, which is 0 for those pages, so at
the first byte of the store. Page 0's table is there, but it is 8 bytes long and the wall uses 64 or 128: the others are
page 0's texels and what follows them. The wall shows a few lines of its page, stood on end and repeated. Of page 49's
128 lines, twelve are past its end. It is the mirror of the floors that name a wall's page (texture spec §3f).
`upright_surface` in `scripts/extract_world_textures.py` reads it so, and the maps have a material for it, whose name
ends in `_upright`. The model had it right by its own reading: it follows the drawer, not the page's kind.

### Rooms that no track reaches

At least 24 sectors of the four cities, 16 of them in the first, are linked to nothing: no side, no chain and no inner
sector leads to them from any point of the 32 tracks' ways, or from any thing placed. 75 walls stand in them. Seven,
near (86,000, -20,000) and (85,000, -24,000), hold the 26 walls of picture 23, six of them as two groups in steps; an
eighth beside them holds the walls of picture 92. A race cannot show them. What they were for is not known.

### Limits

An emulator. The placed camera stands where the game does not put its own: it shows how the pictures are read, not
that a race shows them. A picture was looked at on one of its walls, not on all. What is out of
reach was worked out from the plans, taking every link as passable. The GLB files themselves
are not compared with the game.

## 8fe. The exported pictures are what the game shows (batch 714)

§8dt wrote the 381 screen pictures as PNG files, §2b of the customisation spec and §8dg the vinyls and the rims, §8du
the title film. Their bytes were known to be the cartridge's; what the running game makes of them had been compared
for the menus' pages only. `scripts/probe_picture_files.py` reads the PNG files and holds them against the game, on
mGBA.

### Each picture alone, drawn by the game's own routine

The game is stopped in `Main_Loop`, and the probe calls the cartridge's routines one at a time (`--draw`). The page's
numbers are compared with the file of numbers, and the console's screen with the colour file. A routine that leaves
pixels alone draws twice, over two pages of different numbers and colours: what differs was not drawn, and the file
must have it transparent.

| Files | Drawn by | Count | Pixels compared | Apart |
|---|---|---|---|---|
| Packed pages | `Picture_Decode`, `Pages_CopyImage` | 14 | 537,600 | 0 |
| Pictures of bytes | `Picture_DrawKeyed`; the menus' own of an even width by `Picture_DrawClipped` too | 196 | 389,592 | 0 |
| Pictures of tiles | `Oam_CopyTiles` and a sprite | 168 | 138,944 | 0 |
| Vinyls | `Atlas_PasteSparing` | 72 | 343,523 | 0 |
| Rims | `Asset_Decode`, `Atlas_Stage` | 19 | 30,156 | 0 |
| The film's frames | `TitleFilm_DrawRow` | 9 | 460,794 | 0 |

- **Pictures 27, 28 and 29 of the menus are never drawn**: 2 × 2 placeholders of a class that no routine takes. Their
  files are compared with the cartridge's bytes only.
- **Left out of the comparison:** 244 pixels past the bytes of a rim's own, which its file leaves empty, and six
  texels of the film in the two entries that the window tint moves (`car_tint.c`): no file can hold their colour.
- **The palette is the manifest's.** This comparison proves that a file wears the palette named, not that the game
  would choose it. For the pictures in sure colours, the choice was read in the code or seen on the screen (§8dt to
  §8eo); for the other 48 it is the export's own.

### Where the game uses them

| Played | Compared | Apart |
|---|---|---|
| Four walks of the menus | 6,373 pages made with the files' pictures; the colours of 9 pictures, 6,661 times | 0 |
| The same walks and eight races | 372,162 sprites, each looked for among the files by its tiles, and its row of the palette | 0 |
| The first logo in the four languages | the line under it, whole and in its colours, in 210 frames a language; English has none | 0 |

The sprites met are 82 different pictures: 6 of the menus, 76 of the race. 8,733 times the colours were not the
file's: always in a fade, and always the file's faded. `Palette_FadeUp` raises every part of a colour to one level at
most and `Palette_Darken` lowers them all alike; a frame that ends while one of them goes through the palette shows
the first entries one step ahead of the others, and no colour departs from that.

One entry of the sprites' palette never has the cartridge's colour once a race has begun: `0x7E`, the shift light,
which `Hud_SetTachometer` writes at `0x3C0` or at `0x7BDE`. The files have the cartridge's white, which only a race's
first frames show.

### Four pictures take their palette

Pictures 41 and 224 (French), 43 (Italian) and 42 (German) are the lines that `Logos_Run` draws under the first logo.
`read_picture_sites.py` does not follow the numbers that this routine keeps in its own code, so the export had shown
them in the palette most screens load. They now wear bank 4, that of the logo's stage, seen on screen in each
language. **Menus' pictures in sure colours: 182 of 226, from 178.** Left: 37 that nothing names, and the seven of
"Presentation by design" (§8en).

### Limits

An emulator, not a console. The routines are called from outside the game's own course: it is the drawing that is
proved, not that a screen asks for the picture. 286 of the 381 screen pictures were not met in these walks and races.

## 8ff. The exported models are what the game draws (batch 716)

`scripts/probe_model_files.py` reads the files with readers of its own and holds them against the game, on an
emulator: the 78 OBJ files of `assets/models` and the 208 GLB files of `assets/native`. Before anything is drawn it
asks four things of them:

- the OBJ files give back the bytes of the cartridge's six tables of models, 78,047, but for 1,496 that no polygon
  reads: the room left after a model's triangles, since a table of corners keeps four places for each;
- each polygon of a GLB file is cut in one of the two ways that a quad can be, its corners in the game's order;
- each model wears the picture that the cartridge pairs with it: the cars' table, the traffic's, the scenery placed in
  the tracks, the locked car's in `Garage_RunCarList`. Seven pairs are read nowhere (36 to 42): they were chosen by
  looking, and the game never draws those models;
- material, texture filter, nodes and names of the files are exactly those expected, and no file is missing.

### Drawn by the game

`Render_ModelEnd` is called in the menus on a room of the probe's own.

| Drawn | Compared | Apart |
|---|---|---|
| Each of the 2,501 polygons alone, seen from its front in two pictures that name the column and the row, then from behind | 8,842,557 pixels; the place in the picture at 2,221,855 of them | outlines within 10 pixels and 2 %, but for the quads below; 0.65 texel of 128 on the average; from behind, nothing drawn |
| Each of the 78 models whole, from eight sides, in its picture | 624 pages, 2,775,627 pixels, made from the OBJ file by `entity_pixels_model.py` | 0 |
| The 130 pictures of the dressed files, against `Car_SetUp`, `Car_SetUpRims`, `Asset_DrawRecord` and the title's routine | 3,498,815 pixels in colour | 0 |
| The place of a spoiler on each of the 18 cars, against `Car_BuildTransform` | 18 | 0 |

Then the files' models are played in place of the cartridge's: a race in each city and two walks to the garage, 65
pages, no byte apart, in 168 drawings of models. The 17 pairs of a model and a picture met there are the files'. A
model of the OBJ files is seen from the side where the first three corners turn counter-clockwise on the screen.

### What was wrong in the GLB files, now corrected

- **Every one was inside out.** The exporter turned each triangle over, since section 4c took the change of axes for a
  mirror; `(x, -y, -z)` is a half turn, and the game's own order already turns counter-clockwise, as glTF wants. The
  viewers that show both sides of a face hid it.
- **26 quads were cut otherwise than now**, in the two street lamps, the lamp post, the fire engine, the hatchback, the
  works vehicle, three spoilers and two cars from afar. In 11 of them the old rule had moved the corners, to undo sides
  that cross; the game does not. The exporter now keeps the order and cuts from corner 0, unless the halves then turn
  by more than 60 degrees and less the other way. Drawn both ways, 2,114 quads: for 16 the outline depends on the cut,
  and the file has the better one.
- **Cars 0 and 7 lacked their livery**, 1,702 and 2,087 pixels of their sheet. `Car_SetUp` pastes it when the player
  drives one of them.
- **Object 76, the flat square, had no picture.** `Map_DrawCircuit` turns a track's map on it in the menus: pictures
  204 to 219 of the menus' directory. The file wears the first track's. Sections 8cr, 8dn and 8ee called it drawn by
  nothing, because they looked for it among the entities.

### What the files cannot hold

- **Polygons without an inside.** 23 name a corner twice and come back on themselves; the game fills nothing between
  their two sides, but for a few pixels of `32_saloon` 17 and `37_sport_utility` 20 (108 and 1,966 pixels in all, from
  eight sides). The files have no triangle for them. Two others, `43_works_vehicle` 1 and `58_spoiler_15` 5, have
  their first three corners in line, so that the game shows them or not by the rounding of the screen.
- **Quads that cross themselves**, or nearly: 21. Two triangles cover up to 332 pixels that the game leaves bare.
- **The inside of a quad.** The game goes from side to side, row by row; two triangles bend the picture along their
  diagonal. The worst place seen is 13.3 texels off; three polygons are more than 4 off on the average, two of them of
  the fountain, which has no picture.
- **The order of drawing.** The game paints its polygons one over the other; a viewer sorts them by depth. 24,210 of
  2,707,808 pixels then show another polygon, 0.9 %, most in the spoilers.
- **The paints and the glass**: a race draws the opponents' and the traffic's paint at random, and the window tint
  writes two entries. An opponent's file has one of the 17 paints.

### Limits

An emulator, not a console. The routines are called from outside the game's own course. The colours of the scenery are
those of one city, chosen by the same reading of the placements as the exporter's; the races show the pairs, and the
batch before compared the palettes. The map on the square is compared with its PNG file, itself held against the game
(§8fe). The livery was seen from a call made by hand, not in a race.

## 8fg. The maps of the cities, face by face, and thirty races beside them

Batch 717, 2026-12-25. `scripts/probe_map_files.py` holds the maps written by `export_maps.py`, `extract_track.py` and
`export_scene_scenery.py` against the game. It reads the GLB files with a reader of its own, which follows glTF, and
it knows the cartridge from the tables and the drawers' models (sections 8cb and 8fd), not from the exporters.

### Compared without the game

The tables give the faces of a scene: each floor, each ceiling, each wall that names a page, is no opening and has
some height. 4,685 faces in the five scenes. The triangles of a file must cover each of them once, and nothing else,
turned the right way, with the picture laid as the renderer's rules lay it; the pictures are the pages' bytes in the
city's colours. In the complete maps, each object of a track's records has its node, at its place, of its size, turned
its way. The 25 files give no fault.

### Drawn by the game

A race is stopped as it draws its boxes, in a cartridge made longer that holds the scene's own points and sectors at
rest and pictures of the probe's: one says a page's number, three together say a texel's address. The eye is put
before every wall, on its two sides, one sector at a time; a face seen by few pixels gets two more eyes, along it.

| Scene | Eyes | Pixels compared | Places in a picture | Shown otherwise | Texels off, on the average |
|---|---|---|---|---|---|
| 0 | 2,998 | 10,249,808 | 1,005,863 | 10,286 (0.10 %) | 0.09 |
| 1 | 1,839 | 6,009,126 | 589,952 | 1,026 (0.02 %) | 0.10 |
| 2 | 1,594 | 5,445,602 | 535,113 | 396 (0.01 %) | 0.10 |
| 3 | 1,090 | 3,522,228 | 345,652 | 699 (0.02 %) | 0.11 |
| 4 | 16 | 5,460 | 519 | 0 (0.00 %) | 0.00 |

Shown otherwise: another face, or one that only the game or only the file shows, past three pixels of an outline.
Texels off: beyond what one pixel of the screen covers.

### Whole pictures, in thirty races

An event is raced on each of the tracks 0 to 29. Now and then the page is drawn again from the race's own camera with
those pictures, then held against the whole map as a viewer shows it, sorted by depth, with the race's own arrows.

594 pages, 3,059,078 pixels. 3,222 show another face than the file or none, 0.11 %; 7,436 more, 0.24 %, are left bare
by the game where the file has a building past a wall. The picture's places are 0.0 to 0.5 texels off, a race's
average. All the 217 objects that the thirty tracks list were there, and each race had its own arrows.

Each lamp, pylon and landmark stands at its node; 34 were near enough for the game to give them a height, within one
unit, and the turned meshes within 3.2 units.

### What was wrong in the maps, now corrected

- **Every face was shown from its two sides.** The game shows a floor from above only, a ceiling from below only and a
  wall from inside its sector; from outside with the flag 0x02 of `+0x2E` (reversed), from both with the flag 0x20 of
  `+0x2F` (two-sided). From outside a city's walls are not there: that is why the camera sees the road through them.
  The files now ask for one side, and for both on the two-sided walls only.
- **The arrows of the bends were all shown together.** 246 sectors, all of page 86, are not of the city but of its
  tracks: records of types 4 and 12 place them, with the flag 0x10 of `+0x0A` and the sector's number at `+0x36`, and
  a race draws its own track's only. The files have them in nodes named after their tracks, `tracks_04_05_arrows`.
- **The two ways of a circuit do not share their scenery.** 560 units, or 112 to 896, apart: section 8cs took that for
  the same object told twice and kept the first. Each stands where its own track puts it: 233 records, 16 of them
  landmarks, in 145 nodes under one named after their tracks, `tracks_12_scenery`. Hide the other tracks' nodes to
  have a race's own scenery.
- **83 ceilings had their picture too large or too small.** `Render_BuildFlat` scales the places by the **floor's**
  page, and `Render_DrawBox` only changes the height for the ceiling: a ceiling's picture is laid on the floor's
  scale.
- **Signs and lines stood behind, or level with, what they are painted on.** A sector that another names at `+0x06` is
  painted over it, whatever the depth. 41 signs are less than 4 units before their wall, level with it, or up to 60
  units behind; 19 start lines, crossings and kerbs are level with the road. A viewer sorts by depth and loses them,
  so the files bring them 4 units forward. The same is done for the smaller of two walls laid on one another.
- **Floors that turn inwards** were cut into a fan from their first corner, with triangles outside the sector; and a
  wall that ends in a point gave a triangle without an inside. Eight walls without any height are gone.

### What a reader found

A separate reader gave the probe some 120 kinds of wrong files: 46 passed the first version. A sign could stand behind
its wall; a node of an unknown sort, a picture in the plain map, a blended material, shapes to come, packed or outside
bytes, points without a number and a PNG file's colour hints were not looked at. Each row of a file is now held to the
words that a map needs, and each sign to its wall. The same files are refused, but for those that show the same thing.
The reader also found a sign of scene 3, sector 217, one unit behind a two-sided wall: the exporter skipped such
walls.

### What the files cannot hold

- **The game looks through openings only.** A tall building behind a low wall is in the file, and not in the race when
  no opening leads to its sector: up to 1.2 % of a race's pixels.
- **A two-sided wall seen from behind, in a sector that another is painted over, comes out in the other's place.** The
  drawer of two-sided walls comes last and finds the points of the sector painted over: sectors 285 of scene 1, 341 of
  scene 2, 177 and 229 of scene 3. The file shows the wall.
- **Floors that slope, or whose picture's places lie on no plane**: 247 sectors of 1,575. The game fills them row by
  row from the eye's place, so that their edges and their picture bend as one drives; triangles lay them once. They
  are counted apart: 6,982 pixels, and 1.5 texels off on the average.
- **What moves**: the 20 sides and the floors of the fairground's rides, at rest; pictures that slide or follow one
  another, on their first; the sprites, that the game turns to the camera and a file cannot; the sky.
- **The order of the walls in a sector.** The game paints them as they are listed: in the two sails of sector 380 of
  scene 0, both seen from their two sides, the one behind may be shown over the nearer.
- **Eighteen records name no sector.** The game never draws them (seen on tracks 12, 22 and 24); neither do the files.

### Limits

An emulator, not a console. Scene 4, the garage's, is drawn by the game but not raced. Tracks 30 and 31 are not raced:
no event runs on them, so their 16 objects are compared with the tables only. One lamp of track 27 stands 44,000 units
above the road, in the game too: its sector's normal is nearly level, and `Ground_GetHeight` divides by it. A race
shows the places it goes through, and one look in three compares the whole page. An object's height is the ground's
under it, which a race writes only when a car has come near.
