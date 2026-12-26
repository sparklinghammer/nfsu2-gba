# NFS Underground 2 (GBA): the code run from fast memory

The console's internal memory (IWRAM, `0x03000000`, 32 KB) is much faster to fetch code from than the cartridge. The
game copies four pieces of ARM code there, the renderer first of all. This page says what is copied, where, and what
each routine does. Cartridge `NFSUG2` / `BNFE`, SHA-256
`cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded`; the offsets are in the ROM file.

## What is copied, and where

| In IWRAM | From | What | Copied by |
|---|---|---|---|
| `0x030001C0`, 72 bytes | `0x133AA8` | the sky's line interrupt, `Sky_LineInterrupt` ([sky_interrupt.c](../src/game/sky_interrupt.c)) | `Interrupts_SetUp` ([system_setup.c](../src/game/system_setup.c)) |
| `0x03000220`–`0x03000304` | `0x148F7C`–`0x149060` | the engine's division, copy and fill ([engine_iwram.s](../src/game/engine_iwram.s)) | `Iwram_InstallCode` ([engine_calls.c](../src/game/engine_calls.c)), at the start of the program and before each race |
| `0x03000304`–`0x03005504` | `0x149060`–`0x14E260` | the renderer | `Iwram_PatchRoutine`, called by `Iwram_PrepareRenderer` ([race_scene.c](../src/game/race_scene.c)) and by [race_open.c](../src/game/race_open.c) |
| `0x03005B10`, 160 bytes | `0x14158C`, packed | the sound's mixer ([mixer_one_channel.s](../src/packed/mixer_one_channel.s)) | the BIOS's LZ77 call, in `Mixer_Install` ([sound_tick.c](../src/game/sound_tick.c)) |

- The engine's code and the renderer share one room, `gRendererIwram` (`0x03000220`, `0x52E4` bytes).
- For both, an IWRAM address is the ROM offset less `0x148D5C`, plus `0x03000000`.
- The renderer ends at ROM `0x14E140`, IWRAM `0x030053E4`. The game copies `0x5200` bytes, so 288 bytes of the
  compiler's library come along; nothing runs them there.
- A second mixer, packed at `0x141634`, is never asked for.

Captures of the memory agree with this (EXP-0001, on an emulator). In a race, every byte from `0x03000220` to
`0x03005504` is the cartridge's; before the first scene in 3D, only the engine's code is there.

## How the game calls it

- **The engine's three routines** are called through pointers that `Iwram_InstallCode` sets: `gIwramDivide`
  (`0x030066F4`), `gIwramFill` (`0x030066FC`) and `gIwramCopy` (`0x03006700`).
- **The renderer's routines** are called by index: a routine's distance in words from the first one,
  `Render_EmitWall`. The index comes from the macro `IWRAM_ROUTINE` ([iwram_routines.h](../include/iwram_routines.h)).
  `gIwramCode` (`0x030066F0`) holds the start of the copy, and `Render_CallIwram`, `Render_CallBlitter` and
  `Iwram_Call0` to `Iwram_Call8` (engine_calls.c) turn the index into an address and jump there. The game's own code
  is Thumb, so it cannot reach ARM code by a plain call.
- **A frame** is one call, `Render_DrawBoxes`. `Render_ListBoxes` has listed what is seen before it.
- **The sky's interrupt** is the handler that `Interrupts_SetUp` gives for a chosen line of the screen.

The game also asks the renderer for single services: an angle (`Render_ArcTangent`), the sector of a place
(`Render_FindSector`, `Render_PointInPolygon`), rotations and matrices for an entity, a rectangle copied
(`Render_CopyRect`), the sky's band (`Render_CopyRows`) and a turned rim (`Render_BlitTurned`).

## The renderer, routine by routine

The files are in `src/game/`: `render_*.c`, compiled as ARM code by `agbcc_arm`, and eight routines kept in assembly
under `asm/`. The [function index](NFSU2_FUNCTION_INDEX.md) says what calls each one.

| ROM | IWRAM | Routine | What it does | File |
|---|---|---|---|---|
| `0x149060` | `0x03000304` | `Render_EmitWall` | draws a wall, column by column | [asm/render_emit_wall.s](../src/game/asm/render_emit_wall.s) |
| `0x1495B0` | `0x03000854` | `Render_FindSector` | finds the sector that holds a place | [render_search.c](../src/game/render_search.c) |
| `0x149728` | `0x030009CC` | `Render_ViewSectorPoints` | turns a sector's points into the view | [asm/render_view_sector_points.s](../src/game/asm/render_view_sector_points.s) |
| `0x1498F4` | `0x03000B98` | `Render_BuildFlat` | cuts the floor's polygon to the box being drawn | [render_clip.c](../src/game/render_clip.c) |
| `0x149FCC` | `0x03001270` | `Render_ClipSegment` | cuts a wall at one end | the same |
| `0x14A15C` | `0x03001400` | `Render_ClipSectorWalls` | takes a sector's walls to the screen | the same |
| `0x14A88C` | `0x03001B30` | `Render_AddEntities` | lists a sector's entities, each once a frame | [render_entities.c](../src/game/render_entities.c) |
| `0x14AA98` | `0x03001D3C` | `Render_DrawEntities` | draws a sector's entities, the farthest first | [asm/render_draw_entities.s](../src/game/asm/render_draw_entities.s) |
| `0x14AFA8` | `0x0300224C` | `Render_DrawSectorWalls` | draws a sector's walls | [render_walls.c](../src/game/render_walls.c) |
| `0x14B150` | `0x030023F4` | `Render_DrawBox` | draws a box: floor, ceiling, walls, entities | [render_box.c](../src/game/render_box.c) |
| `0x14B500` | `0x030027A4` | `Render_AddBoxes` | adds the boxes seen through a sector's openings | [asm/render_add_boxes.s](../src/game/asm/render_add_boxes.s) |
| `0x14B8F8` | `0x03002B9C` | `Render_NextFlatEdge` | gives the next edge of a floor or a ceiling | [asm/render_next_flat_edge.s](../src/game/asm/render_next_flat_edge.s) |
| `0x14BB00` | `0x03002DA4` | `Render_DrawFloorRow` | draws a row of a floor or a ceiling | [render_floor.c](../src/game/render_floor.c) |
| `0x14BC60` | `0x03002F04` | `Render_DrawFlat` | draws a sector's floor or ceiling | the same |
| `0x14C038` | `0x030032DC` | `Render_CopyRows` | copies rows; the sky's band | [render_rows.c](../src/game/render_rows.c) |
| `0x14C1A4` | `0x03003448` | `Render_NextRightEdge` | gives the next edge on a polygon's right | [render_edges.c](../src/game/render_edges.c) |
| `0x14C374` | `0x03003618` | `Render_NextLeftEdge` | the same, on its left | the same |
| `0x14C548` | `0x030037EC` | `Render_DrawTexturedPolygon` | draws a model's polygon | the same |
| `0x14C80C` | `0x03003AB0` | `Render_ClipEdge` | cuts a polygon's edge to a band of the screen | the same |
| `0x14CAB0` | `0x03003D54` | `Render_ClipPolygon` | cuts a polygon to the screen's rectangle | [asm/render_clip_polygon.s](../src/game/asm/render_clip_polygon.s) |
| `0x14CD58` | `0x03003FFC` | `Render_ModelBegin` | turns, moves and projects a model's points | [asm/render_model_begin.s](../src/game/asm/render_model_begin.s) |
| `0x14CED0` | `0x03004174` | `Render_ModelEnd` | draws the model's polygons that face the eye | [render_model.c](../src/game/render_model.c) |
| `0x14D034` | `0x030042D8` | `Render_ArcTangent` | the angle of a vector | [render_trig.c](../src/game/render_trig.c) |
| `0x14D114` | `0x030043B8` | `Render_Sine`, `Render_Cosine` (`0x14D150`) | a sine, a cosine | the same |
| `0x14D160` | `0x03004404` | `Render_RotationX`, `Y` (`0x14D1B8`), `Z` (`0x14D210`) | a rotation about an axis; nothing calls the third | the same |
| `0x14D268` | `0x0300450C` | `Matrix_Multiply` | one matrix followed by another | the same |
| `0x14D36C` | `0x03004610` | `Render_PointInPolygon` | is a point inside a sector? | [render_inside.c](../src/game/render_inside.c) |
| `0x14D3EC` | `0x03004690` | `Render_ListBoxes` | lists the frame's boxes, from the eye's sector on | [render_boxlist.c](../src/game/render_boxlist.c) |
| `0x14D4D4` | `0x03004778` | `Render_DrawBoxes` | draws the frame: every box, the last one first | [render_frame.c](../src/game/render_frame.c) |
| `0x14D578` | `0x0300481C` | `Render_CopyRect` | copies a rectangle of texels | the same |
| `0x14D67C` | `0x03004920` | `Render_DrawScaledPicture` | draws a flat picture at a distance | [asm/render_draw_scaled_picture.s](../src/game/asm/render_draw_scaled_picture.s) |
| `0x14D8D4` | `0x03004B78` | `Render_BlitTurned` | draws a turned square in two places; the rims | [render_blit.c](../src/game/render_blit.c) |
| `0x14D9F8` | `0x03004C9C` | `Render_FillWords` | fills memory | [render_fill.c](../src/game/render_fill.c) |
| `0x14DA1C` | `0x03004CC0` | `Render_Reciprocal` and six more | divisions by a table of reciprocals | [render_reciprocal.c](../src/game/render_reciprocal.c) |
| `0x14DB24` | `0x03004DC8` | `Render_DrawColumn` | draws two columns of a wall at once | [render_column.c](../src/game/render_column.c) |
| `0x14DB98` | `0x03004E3C` | `Render_AddSectorEntities` | lists the entities of a box's sector | [render_sectors.c](../src/game/render_sectors.c) |
| `0x14DC64` | `0x03004F08` | `Render_AddSectorBox` | adds the box of a sector inside another | the same |
| `0x14DD10` | `0x03004FB4` | `Render_MergeBoxes` | joins the boxes of a group | [render_boxes.c](../src/game/render_boxes.c) |
| `0x14DDC8` | `0x0300506C` | `Render_DrawFlatSpan` | writes the texels of a floor or a ceiling | [render_flat.c](../src/game/render_flat.c) |
| `0x14DE28` | `0x030050CC` | `Render_FlatTopPoint` | finds the top of a floor's polygon | [render_bounds.c](../src/game/render_bounds.c) |
| `0x14DEB4` | `0x03005158` | `Render_ClassifyPolygon` | is a polygon inside the rectangle, across it, outside? | the same |
| `0x14DF5C` | `0x03005200` | `Render_SpanTexels16` | writes texels of 16 bits; nothing calls it | [render_span16.c](../src/game/render_span16.c) |
| `0x14DFB0` | `0x03005254` | `Render_DrawSpan8` | writes the texels of a model | [render_span8.c](../src/game/render_span8.c) |
| `0x14E0DC` | `0x03005380` | `Render_TopPoint` | finds the top of a model's polygon | [render_top.c](../src/game/render_top.c) |

Seven more routines, `Render_UnusedEmpty1` and the like, are empty or answer a fixed number, and nothing calls them.

`Render_AddBoxes` goes through the sectors of the city's plan (`struct TrackNode`, 48 bytes each), whose address is
the world's `nodes` field (`+0x14`). How a frame is drawn with all this is in the
[overview](NFSU2_OVERVIEW.md#3-rendering), and in the [engine page](NFSU2_ENGINE.md#rendering).
