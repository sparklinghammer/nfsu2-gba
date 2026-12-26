r"""Decode the cartridge's world scenes: sectors, their boundary edges and maps.

The scene resource table at `0x786A58` holds **five** records of `0x68` bytes.
Two of their pointers change from scene to scene, and they are the world:

  ``+0x18``  the **sector table**, 48-byte records
  ``+0x14``  the **boundary array**, 68-byte records, which the sectors index

A sector record carries a cumulative index into the boundary array at ``+0x00``
and its own corner count at ``+0x02`` -- the cumulative-count pattern this kit
has met before -- its own index at ``+0x0E``, a Q12 2x3 matrix at ``+0x14``, a
height at ``+0x26`` and a world position at ``+0x28`` and ``+0x2C``.

**A 68-byte record is one boundary edge, not a free vertex.** It begins with
that edge's start point, and the rest of it describes the edge: the edge's own
outward normal, the sector on the far side of it, the floor texture at that
corner and the vertical span of the wall standing on it. That is a Doom-style
sector-and-portal world rather than a triangle soup, and section 8 of
``specs/NFSU2_MODEL_FORMAT.md`` gives the evidence.

Measured over all 6,722 edges of the five scenes:

  ``+0x00`` s32 world x, ``+0x04`` s32 world z -- the edge's start point
  ``+0x20`` s32 u, ``+0x24`` s32 v -- the floor texture, 16384 to the tile,
            an affine map of world (x, z) in 85-91% of sectors
  ``+0x30`` u16 the sector across this edge, 0xFFFF for a solid wall,
            repeated at ``+0x32``
  ``+0x34`` two s16 -- the edge's outward normal, unit in Q12, equal to the
            direction to the next corner rotated clockwise, on 100% of edges
  ``+0x38`` s16 -- the floor height at this corner
  ``+0x08`` two s16 -- the vertical span of the wall standing on this edge

Twelve bytes changed nothing on screen at three different moments of the
attract race: ``+0x1C`` (a byte-identical copy of ``+0x18``), ``+0x3A``,
``+0x3C``-``+0x3F`` and ``+0x42``. The rest are read but only partly named.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/extract_track.py `
        --rom "baserom.gba" `
        --output assets/native/track
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import extract_world_textures  # noqa: E402

from gba3dkit.glb import write_glb  # noqa: E402
from gba3dkit.glb_validate import validate_glb  # noqa: E402
from gba3dkit.ir import (Material, Mesh, Node, Primitive, SceneAsset,  # noqa: E402
                         Texture)
from gba3dkit.png import write_rgba_png  # noqa: E402

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

SCENE_TABLE = {"start": 0x786A58, "record_size": 0x68, "count": 5,
               "polygons_at": 0x18, "vertices_at": 0x14}
POLYGON_SIZE = 0x30
VERTEX_SIZE = 68
# The scene whose sector table the attract race draws; the other four leave
# the race byte-identical when zeroed.
RACE_SCENE = 2
MAP_SIZE = 900
NO_NEIGHBOUR = 0xFFFF
# The 164-entry directory at 0x7867C4 is 32 groups of five pointers, one group
# per track. The fifth of each group is that track's **gate** table: 24-byte
# records, self-numbered at +0x14, holding a line across the road and the
# direction you cross it in.
GATE_DIRECTORY = 0x7867C4
GATE_DIRECTORY_COUNT = 164
GATE_GROUP = 5
GATE_SIZE = 0x18
# The other three blocks of a group: placements, runs, route points.
PLACEMENT_SIZE = 164
PLACEMENT_FLAGS_AT, PLACEMENT_MESH_AT, FLAG_SECTOR = 0x0A, 0x36, 0x10     # include/entity.h
TRACK_GROUPS = 32
RUN_SIZE = 8
ROUTE_SIZE = 0x18
# A placement's position is 16.16 of a 256th of a world unit.
FIXED_16_16 = 256.0
# The texture directory scenes 0-3 share, at the scene record's +0x1C, and how
# many records it holds. extract_world_textures.py decodes it.
DIRECTORY = 0x65A584
DIRECTORY_COUNT = 194
# One texture tile along u or v. 16383 -- one short of it -- is the value the
# data uses for a sector that carries exactly one tile.
TILE = 16384
# And the one the renderer counts with. REPEAT is the number of u (or v) in one
# pass over the page, whatever the page's pixel size: texel column is
# u * width / REPEAT and texel row is v * height / REPEAT. Drawn that way the
# city's painted centre lines land down the middle of each carriageway and the
# kerb strips land on the kerbs; at 64 texels to the same step they do not.
# 16383 and 16384 differ by a thirtieth of a texel here, so the picture cannot
# separate them; ~~the corner statistics can~~ the renderer does: the place is
# shifted, not divided (Render_ClipSectorWalls, Render_DrawFlatSpan), so a pass
# is 16384 and a corner at 16383 is one step short of it. REPEAT stays for the
# censuses made with it; the GLB files take TILE.
REPEAT = 16383
# The commonest value of each wall scale, quoted so the census can say how
# concentrated they are. Neither is known to be one pass over the page.
MODAL_V_SCALE = 16384
MODAL_U_SCALE = 256
# 4096 is 1.0 in the normal's fixed point.
Q12 = 4096
# The heights grow downward, the way the screen does: a wall's far end at
# +0x08 is numerically at or below the floor it stands on. The export negates
# them so that up is up.
HEIGHT_SCALE = 256.0
# Section 8ad, which the spec lettered 8r by mistake until this revision:
# the wall's two scales, turned into texture coordinates.
#
# ACROSS, the span is read out of the code rather than measured. The edge
# stepper loads the stored +0x40 and four instructions later shifts it left
# by log2 of the page's HEIGHT minus one (model spec 8n), and the span
# rasteriser counts a texel as 2^15 of a coordinate (8p). So the amount of
# page that runs across a wall is relative to the page, which is why no
# constant ever fitted and why the wall's own length never enters.
# ~~WALL_U_SHIFT_BIAS = 1~~ -- read out of one instruction and never
# measured. Section 8br measured it, three times on one wall by forcing
# the +0x40 it depends on and counting the positions the face spans:
#     +0x40 = 576 -> 284 positions   288 -> 142   144 -> 71
# exactly linear, the ratios 2.0000, 2.0000 and 4.0000 to four places and
# 0.4931 positions per unit at all three. A bias of 4 predicts 288 at
# u = 576, inside the measured spread of 284 (the 21 interior gaps) to
# 303 (the whole face); a bias of 1 predicts 2304. The error was exactly
# EIGHT, three bits of shift, which is what a power of two should be.
WALL_U_SHIFT_BIAS = 4
# And section 8bs found the FORM wrong, not just the bias: the page does
# not enter. Three page shapes on one wall -- 512 positions spanning 284
# to 303, 128 spanning 71 to 75, 64 spanning 35 to 37 -- against a fixed
# shift of 5 predicting 288, 72 and 36, and a shift tracking log2
# predicting 288, 18 and 4.5. The fixed one brackets all three. In passes
# the three are the SAME NUMBER, 0.5625, so a wall shows the same
# fraction of whatever page it wears. The bias above was fitted on page
# 150 alone, where log2(512) - 4 happens to be 5.
WALL_U_SHIFT = 5
WALL_U_PAGE_DOES_NOT_ENTER = True
# Batch 702: that 5 is NOT the wall's law, and the exporter no longer uses it.
# The measurements above counted the positions a face showed ON SCREEN, and
# the camera saw a quarter of the wall. The game's source has the whole of it
# (src/game/render_clip.c, render_emit_wall.s): the far end's u is the near
# one's plus length << (log2 of the page's width - 1), in 128ths of a column,
# so a wall takes length / 256 passes of its page.
WALL_LENGTH_PER_PASS = 256
NODE_CHAIN = 0x08                               # a sector's bit at +0x12: others are drawn for it
WALL_SOLID, WALL_REVERSED, WALL_TWO_PLACES = 0x01, 0x02, 0x80   # bits of +0x2E; SOLID: no wall is drawn there
SIGN_LIFT, SIGN_REACH, SIGN_ALONG = 4, 64, .99      # units before the wall and behind it; the cosine between them
WALL_TWO_SIDED = 0x20                           # a bit of +0x2F: seen from both sides (Render_ClipSectorWalls)
WALL_U_BY_PAGE = ((512, 284, 303, 288, 288), (128, 71, 75, 72, 18),
                  (64, 35, 37, 36, 4.5))
WALL_U_PASSES_EVERY_PAGE = 0.5625
WALL_TEXEL = 1 << 15
# UP, nothing scales it: +0x18 leaves the record and reaches the drawing
# structure untouched (8o), so its unit stays MEASURED. Section 8ah
# measured it on ONE wall drawn ALONE. Edge record 707 of scene 2 was
# isolated by blanking the page index of every other edge that could
# answer to the same marked bytes -- the other 41 edges wearing page 150
# and the 82 wearing a page whose bytes share the fill's range -- so the
# only wall carrying the ramp is that one. Counting the bands it crosses
# at two field values and two ramp bits brackets the pass; a run at
# another frame, where the wall is a different size on screen, gives the
# same count, so this is a property of the field and not of the distance.
#
# And the FORM was wrong until section 8ai. "So many field units to one
# pass of the page" would have to change with the page; it does not. The
# same isolated wall was given page 37 (64 x 128) and page 46 (128 x 64)
# in place of page 150 (256 x 512), and crossed the SAME number of texels
# all three times -- 7 crossings at bit 5, 14 at bit 4, on every column.
# So what the field buys is a texel, and the pass is only that texel
# count divided by the page's rows.
# ~~WALL_V_PER_TEXEL = 212~~ -- section 8bg explained the 212 and it is
# 128 x 13/8: a true measurement of what the emulator draws, with this
# camera's WINDOW CLIP baked into it. Over a span's full, unclipped
# height the law is texels = V * r4 / (128 * (r4 + 1)), which is V / 128
# for any r4 worth drawing, so the format's own constant is 128 and an
# exporter must not bake a camera into a mesh.
WALL_V_PER_TEXEL = 128
WALL_STRIP_TEXELS, WALL_STRIP_LEAST = 2, 8     # wall_cuts: texels off at most, and units of height
WALL_V_PER_TEXEL_CLIPPED = 212
WALL_V_PER_TEXEL_RANGE = (204.8, 219.4)
WALL_V_CLIP_SHARE = 1.656
WALL_V_PAGE_INDEPENDENT = True
WALL_V_SWAPPED_PAGES = ((150, 256, 512), (37, 64, 128), (46, 128, 64))
# Kept for the record: the pass this implies for the page it was first
# measured on, 208 x 512, which is inside the bracket that measurement
# allowed.
WALL_V_PER_PASS = 108544
WALL_V_PER_PASS_RANGE = (104858, 110375)
# Three readings this replaces. 16384 came from the field's own values;
# 25900 from comparing two walls' stated heights with no wall named on
# screen; 225000 was measured HERE one revision ago on a face that turned
# out to belong to another edge, because the fill and the ramp cover a
# byte range that several pages share. Isolating the wall is what makes
# the difference, and it is cheap.
WALL_V_REFUTED_PASSES = (16384, 25900, 225000)
# The measurement itself, so a later revision has numbers to beat. N
# crossings of a ramp whose half period is H put the traversal in
# [N*H, (N+1)*H): the counts are what is observed, the interval follows.
WALL_V_TARGET = {"scene": 2, "edge_record": 707, "sector": 163,
                 "page": 150, "page_size": (256, 512),
                 "isolated_by_blanking": 123, "v_scale": 49152,
                 "screen_heights": (27, 36), "texels": (224, 240)}
# (field value, ramp bit, crossings on most columns). The count does not
# change along the wall, which is what equal +0x18 and +0x1C demand, and
# it does not change with distance.
WALL_V_FORCED = ((49152, 4, 14), (49152, 5, 7),
                 (65535, 4, 19), (65535, 5, 9))
# Bit 3 bands every 8 texels, which is under a pixel on this wall, so its
# count aliases -- 23 to 29 across the columns. Aliasing can only LOSE a
# crossing, never invent one, so the largest count is a lower bound and
# that is all it is used for: 29 * 8 = 232 texels.
WALL_V_ALIASED_BIT = (3, 29, 232)
WALL_V_SAME_AT_ANOTHER_FRAME = True
# Both coordinates restart at zero on every wall.
WALL_UV_RESTARTS = True
# Still a tension. Every value the field takes is a POWER OF TWO -- 16384
# on 914 of scene 0's walls, then 1024, 8192, 512, 32768, 4096 -- and no
# power of two, nor 3 times one, lies in the interval: 98304 is below it
# and 114688 above. So the pass is not a round number of the field, and
# section 8o's "about 200 of the field per texel" is the shape of it --
# sharpened here to between 204.8 and 211.9.
WALL_V_VALUES_ARE_POWERS_OF_TWO = True
# A static law the swap put in a new light: on 210 of 242 (page, scene)
# pairs the COMMONEST +0x18 is the page's WIDTH times 128, and that exact
# value is carried by 3,407 of the 4,184 walls -- 81%. If the field bought
# a texel for 128 rather than the measured 208, a canonical wall would
# show exactly `width` texels. It buys one for 208, so it shows 0.615 of
# that, and nothing yet explains the 13/8.
WALL_V_CANONICAL_IS_WIDTH_TIMES = 128
WALL_V_CANONICAL_SHARE = (3407, 4184)
# Section 8aj went after that gap -- 208 against 128, about 13/8 -- and
# bounded it rather than closing it. Two things it is NOT.
#
# It is not the wall's height. On the isolated wall, raising the top at
# +0x08 and +0x0C from -896 to -1800 leaves the rate alone and only
# clips the wall against the viewport: a count that fell with height
# would have gone from 14 crossings to 5, and it reads 10, which is what
# a taller wall clipped to the same 36 pixels gives. The floor at +0x38
# and the ceiling at +0x3A change nothing at all, which confirms section
# 8l on a second wall and in the game.
WALL_V_HEIGHT_DOES_NOT_ENTER = True
WALL_V_EXTENT_FROM = ("+0x08", "+0x0C")
WALL_V_EXTENT_NOT_FROM = ("+0x38", "+0x3A")
# And it is not the texture path. At ROM 0x0814A420 the edge setup does
# "ldr r2,[r7,#0x18] ; add r2,r2,r0 ; str r2,[r5,#0x1c]" -- the vertical
# field copied with an additive offset and NO shift -- twenty bytes
# after the horizontal one is shifted left by the page's log2 height
# minus one. The page swap and the disassembly say the same thing.
WALL_V_UNSCALED_AT = 0x14A420
WALL_U_SHIFTED_AT = 0x14A40C
# From the stored coordinate to the texel the arithmetic is exact and
# carries no free constant: the span setup takes coord >> 8, multiplies
# by the reciprocal table's 2^24/((z >> 4) + 1) and shifts right by 4,
# and the span loop shifts right by 15. Net, texel = coord / (8 * ((z >>
# 4) + 1)). So whatever the 13/8 is, it is in the PROJECTION's vertical
# scale, where section 8q already put the factor it could not round.
# Section 8al narrowed this and section 8am put it back. The narrowing
# rested on two mistakes of mine: the model spec quoted the texel loop at
# ROM 0x014BDC8 where it is at 0x0814DDC8, and the reachability walk
# started at the wall drawer, which calls nothing. The overlay's own call
# graph -- 47 routines, 47 internal calls -- puts the chain on the wall's
# path: the hub at 0x0814B150 calls 0x0814BC60, which calls the span
# setup at 0x0814BB00 and the texel loop at 0x0814DDC8.
WALL_TEXEL_SHIFTS = (8, 24, 4, 15)
WALL_TEXEL_SHIFTS_ARE_THE_WALLS = True
WALL_TEXEL_LOOP = 0x14DDC8
# Renamed by section 8as: this chain draws the FLOOR and the
# CEILING, not walls.
SURFACE_PATH = (0x14B150, 0x14BC60, 0x14BB00, 0x14DDC8)
# The hub is recursive, which is the portal walk, and it is what calls
# the edge setup, the wall drawer and the span emitter in turn.
WALL_HUB = 0x14B150
WALL_DRAWER = 0x14AFA8
# The drawer's only call leaves the overlay: the module base at
# 0x08149060, which section 8s identified as the dispatcher the ROM
# reaches this code through by INDEX. So a reachability walk started at
# the drawer finds nothing inside the overlay -- not because it is a
# leaf, but because its one edge goes out through a table.
WALL_DRAWER_CALLS_ONLY = 0x149060
# Section 8ak then tested the projection itself, and it is not there
# either. The view structure was found in RAM by the three numbers the
# projection must hold -- 120, 64 and 150 at +0x08, +0x10 and +0x1C --
# and the focal length held at a chosen value before every frame.
VIEW_STRUCT = 0x03000080
VIEW_FIELDS = (("cx", 0x08, 120), ("near_plane", 0x10, 64),
               ("focal", 0x1C, 150))
FOCAL_AT = 0x0300009C
# Held value, the wall's screen heights, the bit-4 crossings. Below 150
# the wall shrinks with F and the count holds; at or above 150 the game
# re-asserts 150 for the render, so F is CLAMPED there from above.
FOCAL_HELD = ((75, (11, 20), 13), (100, (13, 25), 13), (120, (14, 31), 14),
              (150, (28, 36), 14), (160, (28, 36), 14),
              (200, (28, 36), 14), (300, (27, 36), 14))
FOCAL_CLAMP = 150
WALL_V_NOT_THE_FOCAL = True
# So the factor is in the one hop still not disassembled: the per-corner
# vertical texture coordinate must be proportional to the DEPTH, since
# the texel count does not vary with depth and texel = coord / (8 * ((z
# >> 4) + 1)). Writing coord = +0x18 * z / A, the measurement puts A in
# this interval. It is not a power of two either.
WALL_V_COORD_PER_DEPTH_RANGE = (409.6, 423.7)
WALL_V_GAP_IS_IN_THE_PROJECTION = False
# Section 8al found the 128 itself. The routine the wall path calls at
# ROM 0x0814B384 takes two signed halfwords from its third argument and
# shifts BOTH left by seven:
#     0814BCB4  ldrsh ip, [r2, #4]      0814BCC0  lsl ip, ip, #7
#     0814BCBC  ldrsh r4, [r2, #6]      0814BCD8  lsl r4, r4, #7
# A texture base times 128, in the two directions, which is the same 128
# the data carries as the canonical +0x18 = page width x 128. The
# convention is an instruction, not a habit.
WALL_BASE_SHIFT = 7
WALL_BASE_SHIFT_AT = (0x14BCC0, 0x14BCD8)
WALL_SPAN_EMITTER = 0x14BC60
# And the wall drawer's page lookup is richer than it was recorded: the
# directory record's first halfword -- its own index -- selects an entry
# in an EIGHT-BYTE table at the renderer context's +0x48, and that
# entry's +0x02 steps the directory record on by a further 36 bytes
# before the log2s at +0x1E and +0x1F are read.
#     0814B0C4 ldrh r3,[r6,#0x2c]   0814B0D8 ldrh r0,[r2,r3]
#     0814B0E4 add  r3,r1,r0,lsl #3 0814B0EC ldrh r3,[r3,#2]
#     0814B0F4 add  ip,ip,r3,lsl #2 0814B0F8 ldrb r2,[ip,#0x1e]
# The renderer's context is at IWRAM 0x030000C0, found by its +0x20
# holding the scene's own texture directory; its +0x48 points into EWRAM
# at 0x02011B14, and for pages 147 to 151 those records read as zero, so
# for them the step is nil and the record used is the one named.
RENDER_CONTEXT = 0x030000C0
PAGE_INDIRECTION_AT = 0x02011B14
PAGE_INDIRECTION_IS_NIL_FOR = (147, 148, 149, 150, 151)
# Section 8an read the emitter. It builds the span descriptor the texel
# loop consumes, and two of its fields are the masks that loop ANDs with:
#     row    (1 << (log2 height + 15)) - 1          at 0814BD1C..0814BD30
#     column ((1 << log2 width) - 1) << log2 height at 0814BD28..0814BD44
# So the vertical coordinate wraps at 2^(H+15) -- one texel being 2^15,
# that is 2^H TEXELS -- which is the page's own height and confirms from
# the code the premise the measurement rested on.
WALL_ROW_MASK_AT = 0x14BD2C
WALL_COLUMN_MASK_AT = 0x14BD3C
WALL_ROW_WRAPS_AT_PAGE_HEIGHT = True
# The descriptor, field by field, as the emitter fills it at sp+0xA8 and
# the setup and the loop read it.
WALL_SPAN_DESCRIPTOR = (
    (0x00, "log2 height"), (0x04, "row mask"), (0x08, "column mask"),
    (0x10, "one over the span's length"), (0x14, "the page's pixels"),
    (0x18, "the destination"), (0x1C, "the pixel count"),
    (0x20, "coordinate A"), (0x24, "coordinate B"), (0x28, "depth here"),
    (0x2C, "A at the far end"), (0x30, "B at the far end"),
    (0x34, "depth there"))
# And the hop still not read: the per-corner routine at 0x0814B8F8 walks
# a ring of 24-byte corner records and interpolates the pair at +0x10 and
# +0x14 by dividing through the y span, so those two are the texture
# coordinates at a corner. Who writes them is where the two bases above
# and the edge's +0x18 must meet.
WALL_CORNER_ROUTINE = 0x14B8F8
WALL_CORNER_RECORD = 24
WALL_CORNER_TEXTURE_AT = (0x10, 0x14)
# Section 8ao read the producer. The per-edge projection at 0x0814A15C
# fills the corner record -- +0x00 x, +0x04 the floor's screen y, +0x08
# the ceiling's, +0x0C the reciprocal -- and builds the texture pair in
# two blocks, each the same three steps:
#     0814A660 ldr r2,[sp,#0x28]   the field
#     0814A664 lsl r0, r2, r3      shifted left by a variable amount
#     0814A674 asr r0, r0, #7      and back down by SEVEN
#     0814A68C bl  0x0814DAFC      value x table[k] >> 8
#     0814A690 str r0,[r8,#0x10]
# That >> 7 is the counterpart of the emitter's << 7: the canonical 128
# appears on both sides of the pipeline and cancels.
WALL_CORNER_PRODUCER = 0x14A15C
WALL_CORNER_TEXTURE_SHIFTS = (0x14A674, 0x14A6A4, 0x14A714, 0x14A730)
WALL_CORNER_DOWN_SHIFT = 7
# The helper: the same reciprocal table as everywhere else, so it is
# value * 2^24/(k+1) >> 8, which is value * 2^16/(k+1).
WALL_PERSPECTIVE_HELPER = 0x14DAFC
WALL_PERSPECTIVE_HELPER_SHIFT = 8
# NOT SETTLED, and it matters: the two fields feeding those blocks are
# the edge record's +0x20 and +0x24, which this decoder already names u
# and v -- the FLOOR's affine coordinates. So either the corner record
# carries the floor's pair and a wall's own coordinates come from the
# other structure the edge setup fills at its +0x10 to +0x24, or those
# two fields serve both surfaces. Nothing read so far decides it.
WALL_CORNER_FIELDS = ("+0x20", "+0x24")
# Section 8ap settled it IN THE GAME. On the isolated wall, zeroing edge
# 707's own +0x20 and +0x24 leaves the frame byte-identical -- not one
# pixel -- while zeroing the same pair on all 1,519 edges changes 23,153
# pixels and still leaves the wall's bit-4 count at 14. The fields are
# read, and they are not what puts texture on this wall.
WALL_CORNER_FIELDS_ARE_THE_FLOORS = True
WALL_CORNER_FIELDS_ZEROED = ((1, 0, 14), (1519, 23153, 14))
# And section 8aq proved where a wall's vertical travels, by doubling it
# inside the instruction that copies it. The edge setup has two identical
# "add r2, r2, r0" instructions; replacing one with "add r2, r0, r2, lsl
# #1" doubles that field and nothing else.
#   0x0814A424, the record's +0x18 -> the structure's +0x1C:
#       the wall's bands DOUBLE, 7 to 14 at bit 5 and 14 to 29 at bit 4
#   0x0814A43C, the record's +0x1C -> the structure's +0x24:
#       nothing, 14 at bit 4, as section 8o's shut gate predicts
WALL_V_REACHES_THE_SPAN_AT = 0x1C
WALL_V_COPY_SITE = 0x14A424
WALL_V_FAR_COPY_SITE = 0x14A43C
WALL_V_DOUBLED = ((4, 14, 29), (5, 7, 14))
WALL_V_FAR_DOUBLED_CHANGES_NOTHING = True
# Section 8ar closed the last place the leftover factor could have been
# read. The projection's two texture blocks are the TWO CORNERS of one
# edge, not two surfaces: the second ends with "add r8, r8, #0x18",
# stepping to the next 24-byte record, and both read the record's +0x20
# and +0x24 -- this corner's pair and the next corner's. So the corner
# records carry the FLOOR's coordinates only, which is what the game
# already said, and a wall's never pass through them.
WALL_CORNER_BLOCKS_ARE_TWO_CORNERS = True
WALL_CORNER_STEP_AT = 0x14A6C8
# What that leaves: the structure the edge setup fills goes to the edge
# stepper at 0x08149FCC and reaches the emitter by a route not yet read.
# The emitter's own texture bases arrive in its third argument, an
# eight-byte record whose +0x04 and +0x06 it shifts by seven.
WALL_EDGE_STEPPER = 0x149FCC
WALL_COORDS_ROUTE_UNREAD = True
# Section 8as read the hub's two calls to the emitter and they are the
# FLOOR and the CEILING, not two wall passes. Before the first, the hub
# resolves a page exactly as the wall drawer does -- through the same
# eight-byte table at the context's +0x48, indexed by the directory
# record's own index, its +0x02 stepping the record -- and passes THAT
# TABLE ENTRY as the emitter's third argument, which is the record whose
# +0x04 and +0x06 the emitter shifts by seven. Before the second call a
# loop copies each 24-byte record's +0x08 over its +0x04: the ceiling's
# screen y replacing the floor's, the same ring drawn again higher up.
EMITTER_CALLS = ((0x14B384, "floor"), (0x14B434, "ceiling"))
CEILING_SWAP_LOOP = (0x14B3DC, 0x14B3E0, 0x14B3E8)
EMITTER_BASE_RECORD_IS_THE_PAGE_TABLE = True
# So 0x0814BC60 is the floor and ceiling emitter, and a wall's spans do
# NOT go through it. The wall drawer's only call leaves the overlay for
# the dispatcher at 0x08149060, which is why no direct call chain reaches
# a wall's own emission -- it goes out by index. The earlier claim that
# the wall's path runs through 0x0814BC60 is withdrawn.
WALL_PATH_IS_THE_FLOORS = True
# Section 8at followed that index and there was none: 0x08149060 is an
# ordinary routine -- push {r4..lr}, sub sp, #0xe0, four arguments -- and
# it is the WALL'S EMITTER. The overlay's call graph had missed it only
# because the blob was taken to start at 0x14915C.
WALL_EMITTER = 0x149060
# It ends by calling the wall's OWN texel loop, which is nothing like the
# floor's:
#     0814DB5C  and  r3, r8, r4, lsr #15   index = (coord >> 15) & mask
#     0814DB60  ldrb r2, [r0, r3]          one column's bytes
#     0814DB64  ldrb r3, [r6, r3]          the next column's, same index
#     0814DB68  orrs r3, r3, r2, lsl #8    combined into a halfword
#     0814DB6C  strhne r3, [r1]            two screen pixels at once
#     0814DB70  add  r1, r1, lr            down a screen row
#     0814DB74  add  r4, r4, r7            the coordinate, by a constant
# So a wall is drawn TWO SCREEN COLUMNS AT A TIME, down the screen, with
# ONE coordinate stepping by a constant -- affine in height, which is
# what every measurement showed -- and one texel is 2^15 here too.
WALL_TEXEL_LOOP_OWN = 0x14DB24
WALL_TEXEL_LOOP_OWN_SHIFT = 15
WALL_DRAWS_TWO_COLUMNS = True
WALL_REAL_PATH = (0x14B150, 0x14AFA8, 0x149060, 0x14DB24)
# Section 8au found the step, and with it what the canonical value MEANS.
# The emitter has two branches. The simple one, at 0x08149484:
#     08149484  ldr r3, [r6, #0x18]      the structure's +0x18, zero here
#     0814948C  ldr r0, [r6, #0x1c]      the structure's +0x1C: the vertical
#     08149490  lsl r5, r3, #8           the starting coordinate
#     08149494  bl  #0x814dad4           (a * 2^24/(n+1)) >> 16 = a*256/(n+1)
#     08149498  mov ip, r0               the per-pixel step
# Over n pixels the coordinate travels n/(n+1) of V*256, and the loop
# takes (coord >> 15), so a wall crosses V/128 TEXELS. With the canonical
# +0x18 = page width x 128 that is exactly `width` texels: ONE PASS
# ACROSS THE PAGE'S WIDTH. The convention is the simple branch's law.
WALL_V_SIMPLE_BRANCH = 0x149484
WALL_V_STEP_HELPER = 0x14DAD4
WALL_V_HELPER_SHIFTS = ((0x14DA80, 24), (0x14DAD4, 16), (0x14DAFC, 8))
WALL_V_TEXELS_SIMPLE_DIVISOR = 128
# But the measurement says 205 to 212 of the field per texel, not 128 --
# a factor of about 1.63, which is the 13/8 this project has been chasing
# since the canonical law was noticed. So the measured wall does NOT take
# the simple branch: the other one, at 0x08149458, runs the depth through
# the reciprocal table with two more frame slots before dividing by the
# pixel count. Which branch a wall takes turns on [sp, #0x10], and that
# is the next thing to read.
WALL_V_PERSPECTIVE_BRANCH = 0x149458
# Section 8av read the selector and it is a field this project already
# knows. The wall drawer passes the edge's +0x2E as the emitter's third
# argument, and the emitter keeps one bit of it:
#     0814B124 ldrh r2, [r6, #0x2e]     at the call
#     081490AC and  r2, r2, #0x80       bit 7, and nothing else
#     081490B0 str  r2, [sp, #0x10]     the branch selector
# Bit 7 of +0x2E is the gate section 8o measured as almost never open --
# 1 of scene 2's 1,519 edge records. So essentially every wall takes the
# SIMPLE branch, including the one all the measurements were made on:
# edge 707's +0x2E is 0x1102, bit 7 clear.
WALL_V_BRANCH_SELECTOR = ("+0x2E", 7)
WALL_V_BRANCH_SELECTOR_AT = 0x1490AC
WALL_V_GATE_SET_IN_SCENE_TWO = (1, 1519)
# Which CORRECTS section 8au: the measured wall does not take the other
# branch, so the 1.63 is not a branch difference. It is in how the pixel
# count the step is divided by relates to the wall's height on screen --
# the clipping block at 0x081494A0 to 0x081494D8, which advances the
# coordinate by step x rows and shortens the count before the loop runs.
WALL_V_CLIP_BLOCK = (0x1494A0, 0x1494D8)
# Section 8aw read it, and it CONSERVES THE MAPPING, so it cannot be the
# factor either:
#     081494A8 cmp sb, r0            the wall's top against the window's
#     081494B8 rsb r3, r1, r0, lsr #14   the rows cut
#     081494BC rsb r4, r3, r4        shorten the count
#     081494C0 mla r5, ip, r3, r5    advance the coordinate by step x rows
# Advancing by exactly step times the rows cut is what preserving a
# mapping means: the clip changes WHERE a wall starts sampling, never how
# fast. Screen y is carried in 14-bit fixed point through it.
WALL_V_FACTOR_IS_IN_THE_CLIP = False
WALL_V_CLIP_CONSERVES = True
WALL_V_SCREEN_Y_FRACTION_BITS = 14
# So the discrepancy restates itself, and sharply. The step is
# V * 256 / (n + 1) and the loop shifts by 15, so a wall shows
# V / (128 * (n + 1)) texels per screen row. Measured on two columns of
# the isolated wall -- 14 crossings at bit 4 on both -- that puts n + 1
# at 56 to 58 where 35 rows are visible, and at 43 to 45 where 27 are.
# The SAME ratio at two different heights: the count the step is divided
# by is about 1.65 times the wall's visible height. The leftover factor
# is therefore in what r4 counts, not in a constant anywhere.
WALL_V_COUNT_OVER_VISIBLE = ((35, 56, 58), (27, 43, 45))
# WITHDRAWN by section 8ax. r4 is read now, and it is exactly the wall's
# height in rows:
#     081493E4 add r3, sl, #0x3fc0
#     081493E8 add r3, r3, #0x3f      the bottom edge, rounded up
#     081493EC asr r2, sb, #0xe       the top edge, rounded down
#     081493F0 rsb r4, r2, r3, asr #14
# Both edges in the 14-bit fixed point the clip uses. So the law reads
# texels = V/128 * r4/(r4+1), which is 370 at 27 rows and 373 at 35 --
# all but height-independent, like the measurement, and 1.6 times it.
# Solving the law for the count was ill-conditioned for exactly that
# reason, and the 1.65 it produced means nothing.
WALL_V_FACTOR_IS_THE_COUNT = False
WALL_V_COUNT_AT = 0x1493F0
WALL_V_COUNT_IS_THE_ROWS = True
WALL_V_SIMPLE_PREDICTS = ((27, 370), (35, 373))
# So six places have now been eliminated -- the page, the wall's height,
# the focal length, the branch, the clip and the count -- and the
# measurement still disagrees with the arithmetic by a flat 1.6. Every
# remaining candidate has been read instruction by instruction, which
# means ONE OF THOSE READINGS IS WRONG, and reading further is not how
# to find out which. The cheap experiment is to patch one word -- the
# helper's final shift, 0x0814DAD4's >> 16 -- and see whether the bands
# move by the factor that predicts.
WALL_V_READINGS_DISAGREE_BY = 1.6
WALL_V_NEXT_IS_AN_EXPERIMENT = True
# Section 8ay ran it. Patching the helper's final shift -- one word at
# 0x0814DAE4 with its pair at 0x0814DAE8 -- scales every step it returns,
# and the wall's bands follow EXACTLY:
#     shift 16, as shipped   14 crossings at bit 4, 7 at bit 5
#     shift 17, halved        7 crossings at bit 4, 3 at bit 5
#     shift 15, doubled      29 crossings at bit 4
# So the chain field -> step -> coordinate -> >> 15 -> texel is confirmed
# in the game, not merely read. The arithmetic is right.
WALL_V_SHIFT_PATCH = ((16, 14, 7), (17, 7, 3), (15, 29, None))
WALL_V_CHAIN_CONFIRMED = True
# Which leaves the disagreement standing and sharpens what it can be.
# The code's law is V/128 texels; the game gives V/208 on this wall. The
# obvious premise to blame -- that the measured wall is clipped, so the
# count is larger than the rows seen -- does not survive either: at the
# column where the silhouette's top is well inside the viewport, the
# count must equal the rows and the law still misses by the same 1.6.
# An attempt to force more clipping by replacing the window's load at
# 0x081494A0 with an immediate was NOT surgical -- the wall disappeared
# rather than shortening -- so that negative is about the patch, not the
# renderer.
WALL_V_CLIP_WOULD_NOT_EXPLAIN = True
WALL_V_WINDOW_PATCH_FAILED = 0x1494A0
# Section 8az put a SECOND instrument on the same wall. Instead of
# alternating bit planes, the page was labelled in eight bands of 64
# texel rows with eight distinct bytes, and the labels counted down each
# column -- absolute marks, nothing to alias. Every column of the wall
# shows FOUR distinct labels, so the wall crosses more than 192 texels
# and at most 256, at columns 36 pixels tall and at columns 27.
WALL_V_LABEL_BANDS = 64
WALL_V_LABELS_SEEN = 4
WALL_V_LABEL_TEXELS = (192, 256)
# That confirms the ramp's magnitude and refutes the code's 370 twice
# over. The reciprocal table was checked too and is exactly 2^24/(k+1)
# on every entry sampled, so that link is sound.
WALL_V_TABLE_IS_EXACT = True
# But it also WITHDRAWS the narrowing section 8ai made with bit 3. That
# took the largest of a set of aliasing counts as a floor, on the
# argument that aliasing can only lose a crossing -- which is wrong, since
# a stray pixel adds two. The interval returns to what the two unaliased
# bits give, and the per-texel figure with it.
WALL_V_BIT3_FLOOR_WITHDRAWN = True
# Section 8ba read the emitter's last block before the loop, and the
# wall's texture lookup turns out to be TWO-LEVEL. Before the loop runs,
# one byte is read from the page and used to build the array the loop
# will index:
#     081494F4 and  r3, r3, lr          an index, masked
#     081494F8 ldrb r2, [r0, r3]        ONE byte of the page
#     08149500 ldm  r0, {r0, r3, lr}    a mask, a base and a shift
#     08149504 add  r2, r3, r2, lsl lr  base + (that byte << shift)
#     08149508 str  r2, [sp, #0x6c]     -> the loop's +0x10
# and the same three instructions again for the loop's +0x14. So what
# the texel loop walks is NOT the page: it is an array the page's byte
# SELECTS. The page holds indices at that level, and the pixels the loop
# reads live at base + (index << shift).
WALL_LOOKUP_IS_TWO_LEVEL = True
WALL_FIRST_LEVEL_AT = (0x1494F8, 0x149518)
WALL_SELECT_AT = (0x149504, 0x14951C)
# Which is the first candidate in this whole chase that the earlier
# measurements could not have seen: every ramp and every label was
# written into the PAGE, so they measured the first level, while the
# arithmetic read from 0x08149484 describes the second. That the two
# differ by a constant is exactly what a missed indirection looks like.
WALL_RAMPS_MEASURED_THE_FIRST_LEVEL = True
# Section 8bb traced all three words to their source and they are a MASK,
# a base and a shift, each written once in the emitter's prologue from a
# field of the span descriptor, which the drawer fills from the directory
# record the edge's +0x2C names:
#     0814B0F8 ldrb r2,[ip,#0x1e]  0814B100 strh r2,[r8,#0x24]
#     0814B104 ldrb r1,[ip,#0x1f]  0814B10C strh r1,[r8,#0x26]
#     0814B108 ldr  r2,[ip,#8]     0814B114 str  r3,[r8,#0x28]
# So, in the record's own terms, the lookup is
#     line  = table[position & ((1 << +0x1E) - 1)]
#     pixel = pixels[(line << +0x1F) + (texel & ((1 << +0x1F) - 1))]
# with the table at +0x04 and the pixels at +0x08.
WALL_TABLE_FROM = "+0x04"; WALL_PIXELS_FROM = "+0x08"
WALL_POSITION_BITS_FROM = "+0x1E"; WALL_STRIDE_BITS_FROM = "+0x1F"
WALL_DESCRIPTOR_FILLED_AT = (0x14B100, 0x14B10C, 0x14B114)
WALL_EMITTER_SLOTS = ((0x1490B8, 0x18, "base"), (0x1490E8, 0x1C, "shift"),
                      (0x149110, 0x14, "mask"), (0x1490C0, 0x08, "table"))
# The loop's own mask is the one built from the shift, parked at sp+0x88
# and handed over as the descriptor's +0x2C, and the loop advances the
# framebuffer by its pitch each step -- so it walks DOWN THE SCREEN and
# its index is the +0x1F axis.
WALL_LOOP_MASK_SLOT = 0x88; WALL_LOOP_MASK_AT = 0x1490F8
WALL_LOOP_MASK_FIELD = 0x2C; WALL_LOOP_STEPS_DOWN_THE_SCREEN = True
# Page 150's table is a TRIANGLE: 512 bytes holding 0..63 only, steps of
# -1, 0 and +1, 498 runs of one -- four times up and four times down, so
# 512 positions onto 64 lines, a ratio of exactly 8. Of scene 2's kind-2
# records 55 carry the identity and 97 are bent like this.
WALL_TABLE_IS_A_TRIANGLE = True
WALL_TABLE_TARGET = (512, 64, 8.0)
WALL_TABLES_IDENTITY_AND_BENT = (55, 98)
# Which gives a page its real size, and the prediction lands: counted the
# way texture spec 3f counted the overlap -- and reproducing its 94 to the
# page -- the declared width x height runs past the next page's offset on
# 94 of 158 records and the real size on NONE, while the table ends
# exactly where the pixels begin on all 159.
WALL_REAL_SIZE_IS_LINES_TIMES_STRIDE = True
WALL_OVERLAP_DECLARED = (94, 158); WALL_OVERLAP_REAL = (0, 158)
WALL_TABLE_ABUTS_THE_PIXELS = (159, 159)
# ~~The plateaus in the table are where the missing factor hides.~~ Only
# 7 of 511 steps are flat: a ramp undercounts the positions by 1.0139,
# not by 1.60. The obvious guess, refuted.
WALL_TABLE_PLATEAUS = (7, 511)
WALL_TABLE_PLATEAU_FACTOR = 1.0139
WALL_PLATEAUS_ARE_NOT_THE_GAP = True
# EXP-0002 part two marked both axes on edge 707. The control first: a
# flat fill of the 16 KiB alone, an EIGHTH of what every earlier fill
# covered, colours 752 pixels in the same box the long fill gave.
WALL_REAL_FILL = (0x5C2560, 0x5C6560)
WALL_REAL_FILL_PIXELS = 752
WALL_REAL_FILL_BOX = (214, 237, 24, 59)
# Then a ramp on each axis, as (bit, crossings down a column, across a
# row). The line index moves nothing down the face; the texel index moves
# nothing across it. The axes are separated by experiment.
WALL_LINE_AXIS_RAMP = ((5, 0, 5), (4, 0, 14))
WALL_TEXEL_AXIS_RAMP = ((5, 7, 1), (4, 14, 3))
WALL_AXES_ARE_SEPARATED = True
# And the texel axis's 7 and 14 are the SAME numbers sections 8ah to 8az
# measured, so those ramps were marking the +0x1F axis all along. A
# wall's vertical axis is 256 texels, not 512, and [224, 240) sits inside
# it. The 370 that section 8ax derived assumed the 512 axis, so it is
# withdrawn as a prediction for this one and must be derived again.
WALL_V_AXIS_TEXELS = 256
WALL_V_AXIS_WAS_TAKEN_AS = 512
# ~~and so the 370 is withdrawn~~ -- withdrawn in turn by section 8bc:
# derived from the instructions, the law never mentions the page at all.
#     0814948C ldr r0,[r6,#0x1c]   the vertical, V
#     08149488 mov r1, r4          the reciprocal table's index
#     08149494 bl  0x0814DAD4      r0 * 2^24/(r1+1) >> 16
# so step = V * 256 / (r4 + 1) and a wall crosses
#     texels = count * step / 2^15 = V * count / (128 * (r4 + 1))
# which is 384 * r4/(r4+1) when count is r4 -- the 370 reproduced, with no
# page term anywhere in it. A mask cannot change how many texels a
# coordinate crosses, so knowing the axis is 256 neither saves nor sinks
# the prediction.
WALL_V_SIMPLE_PREDICTS_WITHDRAWN = False
WALL_V_LAW_HAS_NO_PAGE_TERM = True
WALL_V_STEP_IS = "V * 256 / (r4 + 1)"
WALL_V_INDEX_AT = 0x149488
# And section 8bc confirmed the law's SCALE, not just its shape: forcing
# that index to a constant makes the divisor a number this project chose,
# so the predicted count follows from V alone. As (n, predicted texels,
# bit-4 crossings, bit-5 crossings); the brackets contain the prediction
# at the coarse bit every time.
WALL_V_FORCED_DIVISOR = ((255, 40.5, 2, 1), (127, 81.0, 5, 2),
                         (63, 162.0, 9, 5))
WALL_V_FORCED_DIVISOR_CONFIRMS = 49152
# So every term is measured on screen except r4. Inverting the shipped
# measurement for it, as (rows drawn, low, high) on r4 + 1:
WALL_V_R4_BRACKET = ((32, 51.2, 54.9), (27, 43.2, 46.3), (35, 56.0, 60.0))
WALL_V_R4_OVER_ROWS = (1.600, 1.714)
# ~~and so the gap is r4~~ -- withdrawn by section 8bd, which measured the
# substitution this inversion rested on. It put the PAINTED ROWS where the
# loop's trip count belongs, and NOPing the top clip shows the two coming
# apart: 14 crossings over 32 rows AND over 20.
# ~~Withdrawn.~~ RESTORED by section 8be, which measured the trip count
# instead of arguing about it: it IS the painted rows, so the inversion
# holds and r4 is between 51 and 53.
WALL_V_R4_IS_THE_WHOLE_GAP = True
WALL_V_R4_BRACKET_WITHDRAWN = False
WALL_V_R4_AT = 0x1493F0
# Section 8bd read r4's two inputs. The emitter walks its second word with
# ldm r4, {r4, r6} and takes both from r6:
#     08149114 tst r1, #2  (r1 = ldrh [r6,#0x30])  picks the pair
#     08149134 ldrsh r3,[r6,#0xa]   08149148 lsl sb, r3, #0xe
#     0814913C ldrsh r1,[r6,#0xe]   08149158 lsl sl, r1, #0xe
#     08149178 ldrsh r3,[r6,#8]     0814918C lsl sb, r3, #0xe
#     08149180 ldrsh r1,[r6,#0xc]   08149194 lsl sl, r1, #0xe
# So sb and sl are two SIGNED HALFWORDS of the per-edge PROJECTED record,
# shifted into the routine's 14-bit fixed point. That record is not the
# geometry record: the drawer passes it as the descriptor's +0x0C from the
# context's +0x68 and steps it by 0x34 an edge, where the boundary-edge
# array steps by 0x44; it culls on the same four halfwords first.
WALL_V_SB_SL_FROM = (0x14914C, 0x149158, 0x14918C, 0x149194)
WALL_V_SB_SL_FIELDS = ((0x0A, 0x0E), (0x08, 0x0C))
WALL_V_SB_SL_SELECTOR = ("+0x30", 1)
WALL_PROJECTED_RECORD = 0x34
WALL_PROJECTED_RECORD_AT = 0x68
WALL_PROJECTED_CULL_FIELDS = (0x08, 0x0A, 0x0C, 0x0E)
# And the halfwords are integers, so r4's rounding does nothing at all:
# (k << 14) + 0x3FFF >> 14 is k. r4 is EXACTLY their difference.
WALL_V_R4_IS_EXACT_DIFFERENCE = True
# The two clips, each NOPed with the shipped run as a control in the same
# batch, as (pixels, columns, rows, crossings at bit 4):
WALL_V_CLIP_SHIPPED = (752, 24, 32, 14)
WALL_V_BOTTOM_CLIP_NOPED = (752, 24, 32, 14)
WALL_V_TOP_CLIP_NOPED = (506, 20, 20, 14)
WALL_V_BOTTOM_CLIP_IS_INERT = True
# ~~WALL_V_CROSSINGS_DO_NOT_FOLLOW_THE_ROWS = True~~ -- the top-clip run
# that said so was not surgical; the flag is set below, where section 8be
# records why.
# What is still unmeasured is therefore the loop's TRIP COUNT, which is
# neither the painted rows nor r4. Forcing it is not available: replacing
# the mov r3, r4 at 0x0814953C with an immediate removes EVERY ramped
# pixel from the whole frame, so that patch is not surgical.
WALL_V_COUNT_FORCE_AT = 0x14953C
WALL_V_COUNT_FORCE_NOT_SURGICAL = True
# ~~and so the trip count is unmeasured~~ -- section 8be measured it, by
# making the loop index the texture with its OWN COUNTER. Replacing
#     0814DB5C and r3, r8, r4, lsr #15     E00837A4
# with
#              and r3, r8, ip              E008300C
# makes the index the iteration number, counting down from the trip count
# to 1, so a ramp on bit b alternates every 2^b trips and the crossings
# COUNT THE TRIPS. The mask is 255 and the count far smaller, so nothing
# wraps; r4, the step, the geometry and the span walk are untouched.
WALL_V_TRIP_COUNT_UNMEASURED = False
WALL_V_INDEX_IS_THE_COUNTER = (0x14DB5C, 0xE00837A4, 0xE008300C)
# As (bit, crossings, low, high) on the trips. Bits 2 and 3 intersect at
# [32, 36) and the frame paints 32 rows, so the trip count IS the painted
# rows. Bit 1 is one crossing short of 16, the usual finest-bit aliasing,
# which is why two coarser bits were run.
WALL_V_TRIPS = ((1, 15, 30, 32), (2, 8, 32, 36), (3, 4, 32, 40))
WALL_V_TRIPS_BRACKET = (32, 36)
WALL_V_TRIP_COUNT_IS_THE_PAINTED_ROWS = True
# Nearly surgical, not perfectly: the y extent, the 32 rows and the right
# edge hold, but 54 marked pixels and two left-hand columns are lost.
WALL_V_TRIPS_BOX = (216, 237, 24, 59)
WALL_V_TRIPS_PIXELS = 698
WALL_V_TRIPS_COLUMNS = 22
# And section 8bd's case against the substitution was a patch that was not
# surgical, which its OWN data says: the top-clip run's box went from
# x 214-237 to x 218-237, losing four columns, and no change to a trip
# count can move a wall's left edge. r4 is read again by the span walk
# after the call, so NOPing its cut changes the walk.
WALL_V_TOP_CLIP_MOVED_THE_BOX = ((214, 237), (218, 237))
WALL_V_TOP_CLIP_NOT_SURGICAL = True
WALL_V_CROSSINGS_DO_NOT_FOLLOW_THE_ROWS = False
# Section 8bf found who fills the projected record: 0x08149728, the one
# routine in the overlay that both loads the context's +0x68 and steps a
# pointer by 0x34. It takes the context in r0 and the edge count in r3,
# reads the view struct from +0x54, and walks the edges by 0x44 while
# stepping the output by 0x34 -- one record out per edge in.
WALL_PROJECTOR = 0x149728
WALL_PROJECTOR_VIEW_AT = 0x54
WALL_PROJECTOR_STEPS = ((0x149888, 0x44), (0x149894, 0x34))
# ONLY +0x00 and +0x04 are projected: a mla with the view matrix then an
# asr #14. The four height halfwords are the edge's own +0x08, +0x0A,
# +0x0C and +0x0E plus an integer bias -- no multiply, no reciprocal, no
# depth. They stay in WORLD units. And two of them CROSS: the edge's
# +0x0A lands at the projected +0x0C and the edge's +0x0C at +0x0A.
WALL_PROJECTED_XY_AT = (0x149834, 0x14988C)
WALL_PROJECTED_HEIGHTS_ARE_COPIES = True
WALL_PROJECTED_CROSSES = ((0x0A, 0x0C), (0x0C, 0x0A))
WALL_PROJECTED_WRITE_SITES = (0x149840, 0x14984C, 0x149858, 0x149868)
# The bias starts as the view struct's +0x28 for the whole frame, then
# splits in two by a signed pair from the 32-byte per-sector record the
# edge's +0x2A names at the context's +0x18: r7 biases the halfwords at
# +0x08 and +0x0A, r6 those at +0x0C and +0x0E. So the emitter's two
# candidate pairs are the TWO SIDES of the boundary, each in its own
# sector's offset, and r4 subtracts across the two biases either way.
WALL_PROJECTED_BIAS_AT = 0x28
WALL_PROJECTED_BIAS_PAIR_AT = (0x08, 0x0A)
WALL_PROJECTED_BIAS_SITES = (0x149808, 0x14980C)
WALL_PROJECTED_PAIRS_ARE_THE_TWO_SIDES = True
# Which makes r4 a WORLD height difference offset by the camera, with no
# depth term -- and that sits badly with section 8ah's distance control,
# which read 14 crossings at bit 4 at BOTH 27 and 35 rows where a
# depth-independent r4 predicts 12 and 15. One of three things is
# true and no reading will say which: the trip count is not the painted
# rows at those frames, r4 moved between them, or the two counts are
# less separated than they look. Carrying section 8be's instrument to
# the second distance decides it in one run.
# ~~WALL_V_R4_HAS_NO_DEPTH_TERM = True~~ and ~~the tension is open~~ --
# section 8bg closed both. Frame 30's wall is 33 rows at its commonest
# column, not 27: section 8ah's "16 to 34 pixels" is the SPREAD OVER
# COLUMNS of that one frame, and quoting its ends as two heights was my
# error. Two readings of 14 crossings at two nearly equal heights are no
# puzzle. What the frames do give is an overlap on r4 + 1, (51.2, 54.9]
# over 32 rows and (51.8, 55.6] over 33, so r4 is 51, 52 or 53.
WALL_V_R4_HAS_NO_DEPTH_TERM = False
WALL_V_FRAME_30 = (33, 34, 36, 14)
WALL_V_R4_OVERLAP = (51.8, 54.9)
WALL_V_DISTANCE_TENSION_OPEN = False
# And the real instrument was inside ONE frame. Frame 30's columns run 16
# to 34 rows on one edge, as (column height, counter crossings at bit 2,
# texture crossings at bit 4):
WALL_V_PER_COLUMN = ((16, 4, 13), (20, 5, 14), (24, 6, 14), (28, 6, 14),
                     (32, 8, 13), (33, 8, 14))
# The counter's crossings are the height over four, column by column, so
# the trip count is each column's OWN painted height -- section 8be's
# result now holds per column over a range of more than two to one. But
# the texels do NOT scale with it: 13 or 14 crossings at every height. A
# step fixed per edge would give about 6.6 crossings at 16 rows.
WALL_V_TRIPS_ARE_PER_COLUMN = True
WALL_V_TEXELS_ARE_FLAT_IN_HEIGHT = True
# So the step is recomputed PER SPAN, and it is: the span loop's back
# edge targets r4's own computation, and sb and sl are marched along the
# edge two screen columns at a time.
#     0814958C add sb, sb, r3      0814958.. += [sp,#0x24]
#     08149590 add sl, sl, ip                 += [sp,#0x20]
#     08149588 add r2, r2, #2      the destination advances two pixels
#     0814959C bne 0x081493E4      back to where r4 is computed
WALL_V_SPAN_LOOP_BACK_EDGE = (0x14959C, 0x1493E4)
WALL_V_SPAN_MARCH_SITES = (0x14958C, 0x149590)
WALL_V_SPAN_MARCH_SLOTS = (0x24, 0x20)
WALL_V_STEP_IS_PER_SPAN = True
# Which names the 13/8 at last. Texels flat while the count varies means
# count / (r4 + 1) is constant, and from 232 / 384 that constant puts
#     r4 + 1 = 1.656 x count
# at every column, over a two-to-one range, in two frames. r4 is the
# span's height BEFORE the window clip at 0x081494BC and the count is
# what the clip leaves, so the factor chased since section 8ag is THE
# CLIP'S SHARE: the window keeps about 8/13 of every column of this wall
# at this camera. It was never a constant of the format, which is why six
# format-level candidates fell one after another and why the ratio held
# across columns, heights and frames -- the camera did not move.
WALL_V_THIRTEEN_EIGHTHS_IS_THE_CLIP = True
WALL_V_CLIP_KEEPS = (8, 13)
# Section 8bh did the comparison section 8bg said it had not done, in a
# unit both sides can speak: passes of the page's vertical axis over the
# wall's WHOLE height. The frame gives texels [224, 240) over 32 painted
# rows, an axis of 256 and a painted share of 0.604 to 0.627 of the span,
# so the whole span is [1.395, 1.553] passes. The exporter gives 1.500
# with the new constant and 0.906 with the old -- the change confirmed
# against a measurement, and the old value excluded by the very
# measurement it came from, because it came from the CLIPPED part of it.
WALL_V_FRAME_PASSES = (1.395, 1.553)
WALL_V_PASSES_NEW = 1.500
WALL_V_PASSES_OLD = 0.906
WALL_V_EXPORT_AGREES_WITH_THE_FRAME = True
# And the comparison caught a 2x nothing else did. wall_uv took BOTH axes
# from entry["height"], which was right while a wall page was believed to
# be columns of its declared +0x0C. Section 8bb replaced the page table's
# entries with the SURFACE, whose height is the texel axis -- 256 here,
# not 512 -- which made the vertical right and HALVED the horizontal:
#     declared +0x0C = 512 -> shift 8 -> across 2.0000
#     surface height = 256 -> shift 7 -> across 1.0000
# The ROM shifts by log2 of +0x0C at 0x0814A40C, which is 9, so 2.0000 is
# right and every wall's horizontal repeat had quietly halved. No test
# failed: the tests that exercise `across` build their own width/height
# dictionaries and never saw a surface.
WALL_U_HALVED_BY_THE_SURFACE = (2.0, 1.0)
WALL_U_REGRESSION_WAS_SILENT = True
WALL_UV_AXES_ARE_NAMED = ("positions", "texels")
# Section 8bi re-exported scene 2 and LOOKED at it: 174 pages, 159 walls
# and 35 floors, every floor unchanged, and 124 of the 159 walls with
# their two sides swapped, since +0x0C counts horizontal positions and
# +0x0E is the texel axis. No page shrank, which is right: the stored art
# is max(table) + 1 lines but the SURFACE is the full positions x texels,
# the same pixel count the record declares, with the table repeating
# lines inside it. Page 150 now reads as a facade -- brick, four tall lit
# windows, lamps along the base, upright -- repeating FOUR times across,
# exactly as its triangle table says. The old reading of the same bytes
# is a column of sideways fragments from several pages, which is section
# 3f's measured overlap seen on screen.
WALL_PAGES_EXPORTED = (174, 159, 35)
WALL_PAGES_TRANSPOSED = (124, 159)
WALL_PAGE_150_REPEATS = 4
WALL_SURFACE_IS_THE_DECLARED_AREA = True
# Section 8bj took it to the other scenes, and the first answer is
# deflationary: scenes 0 to 3 all name the directory at 0x065A584 and the
# palette at 0x0659B84 -- the same records, the same bytes. Exporting the
# four separately gives 174 files each, BYTE FOR BYTE identical, every
# PNG's SHA-256 matching across the runs. So every page-level count here
# is a count of ONE directory, not four, and "scenes 0-3" has been making
# this evidence look four times broader than it is. Edge-level counts are
# different: the geometry does differ per scene.
SHARED_DIRECTORY_SCENES = (0, 1, 2, 3)
SHARED_DIRECTORY_EXPORTS_IDENTICAL = True
PAGE_COUNTS_ARE_ONE_DIRECTORY = True
# Scene 4 keeps its own directory at 0x038AD44 and its own palette, five
# records of kinds 0, 0, 1, 16 and 0 -- NOT ONE kind 2 or 18, so a wall
# page never occurs there and the line table does not apply to it. The
# log2 bytes agree with the declared sides on all five; the +0x04 law
# holds on the two 2x2 kind-0 records, and record 2 carries 0xFFFFFFFF
# there, a sentinel rather than an offset.
SCENE_FOUR_KINDS = (0, 0, 1, 16, 0)
SCENE_FOUR_HAS_NO_WALL_PAGES = True
SCENE_FOUR_SENTINEL = 0xFFFFFFFF
# Where the other scenes DO broaden it: their geometry differs, so the
# pages their walls name differ. As (scene, wall edges, distinct pages,
# bent among them):
PAGES_NAMED_PER_SCENE = ((0, 1661, 65, 32), (1, 1065, 63, 27),
                         (2, 865, 51, 28), (3, 589, 62, 33))
# Between them the four name 149 distinct pages where scene 2 names 51,
# so 98 are named by another scene and never by scene 2 -- 57 of them
# bent. The line table is therefore exercised in the running game on 57
# records every measurement of sections 8bb to 8bi left alone.
PAGES_NAMED_TOGETHER = 149
PAGES_BEYOND_SCENE_TWO = (98, 57)
PAGES_NEVER_NAMED = 19
# Of the 149 in use, nine have no line table and all nine are KIND 0 --
# floor pages named by a wall edge, the overlap between the two families
# already recorded at 2.2% of wall edges. ~~page_surface reads them as
# floors, so they are not a gap.~~ A wall reads them through a table that is
# not theirs (extract_world_textures.upright_surface, batch 705), and many of the sides
# that name a page are openings: is_drawn, model spec 8fd.
PAGES_IN_USE_WITHOUT_A_TABLE = (9, 149)
PAGES_WITHOUT_A_TABLE_ARE_FLOORS = True
# Section 8bk measured a bent page with ABSOLUTE labels rather than a bit
# plane: line k filled with palette index k + 1, 64 lines of 256 bytes.
# Read as whole columns of the bounding box it is worthless -- 6 of 24
# solid, because the box is a BOUNDING box and the wall is slanted inside
# it -- but read inside the flat fill's own 752-pixel mask:
#     24 columns, 24 of 24 UNIFORM over their whole height
#     36, 36, 35, 35, 34 ... 27 pixels, the slanted top of section 8ah
#     19 distinct colours over the 24
# Every column is one colour: a screen column of a wall shows EXACTLY ONE
# stored line, because the page's byte is fetched once before the loop.
# That is the two-level lookup measured rather than read; a page sampled
# per pixel as a 2-D image could not give 24 uniform columns out of 24.
WALL_LABEL_MASK = 752
WALL_LABEL_COLUMNS = (24, 24)
WALL_LABEL_DISTINCT = 19
WALL_COLUMN_IS_ONE_LINE = True
# And at least 19 distinct lines over 24 consecutive positions refutes a
# real alternative: a table could reach page 150's 8-to-1 ratio by
# repeating each line eight times in a row, which would show three or
# four distinct lines over 24 columns. The ratio comes from SWEEPING, as
# the ROM's runs say (498 of length 1, 7 of length 2).
WALL_TABLE_SWEEPS_NOT_REPEATS = True
WALL_TABLE_RUNS = ((1, 498), (2, 7))
# It does NOT read the table's values. Nineteen colours from sixty-four
# labels means the live palette collapses indices onto shared RGBs, and
# it matches no bank in the ROM -- 0 of 24 against banks 0, 1, 2 and 4,
# 3 of 24 against bank 3. The tool's standing warning about a composed
# palette, measured rather than assumed.
# Section 8bn turned to the last unmeasured surface. Both GLBs already
# carry all three: scene 2's plain one has 805 floor triangles, 581 wall
# quads, 283 portal step quads and 805 CEILING triangles, and the
# textured one lays 827 walls over 59 primitives. The ceiling is emitted
# with the FLOOR's convention, which the manifest already says is an
# assumption. Two older claims are stale and corrected:
# ~~122 of 357 sectors stay bare~~ -- the textured map draws 342 of 357
# and leaves 15 without a page, since the kind-2 pages decode;
# ~~the placement of the walls is unknown~~ -- 827 are laid.
SCENE2_TEXTURED = (342, 357, 15)
SCENE2_GLB_SURFACES = (805, 581, 283, 805)
CEILING_USES_THE_FLOORS_CONVENTION = True
# Scene 2 has 31 roofed sectors of 357, naming pages 50 (20 sectors), 20
# (8), 17 (2) and 16 (1). All four are KIND 0, 64 by 64, and share their
# bytes with nothing any sector or edge names -- 16, 17 and 20 overlap no
# record at all, 50 overlaps only 52, which nothing names. So a ceiling
# needs NO isolation, where a wall needed 123 edges blanked.
CEILING_SECTORS = (31, 357)
CEILING_PAGES = ((50, 20), (20, 8), (17, 2), (16, 1))
CEILING_PAGES_NEED_NO_BLANKING = True
# ~~((16, 0x3FA004, ...), (17, ...), (20, ...), (50, 0x441CC4, 0x442CC4))~~
# -- those were the refuted base's addresses. Section 8bo moved them.
CEILING_PAGE_SPANS = ((16, 0x3F530C, 0x3F630C), (17, 0x3F630C, 0x3F730C),
                      (20, 0x3F930C, 0x3FA30C), (50, 0x43CFCC, 0x43DFCC))
# Bounded negative: all four filled, the attract race captured at frames
# 0, 15, 45, 60, 90, 120 and 180 -- NOT ONE PIXEL carries the fill, and
# one page at a time at frame 0 gives nothing either.
CEILING_FRAMES_TRIED = (0, 15, 45, 60, 90, 120, 180)
CEILING_PIXELS_SEEN = 0
# And the data says why. A gate is a line; it counts as roofed when
# either end or its midpoint falls in a sector carrying a ceiling page.
# Over the 32 tracks, 74 gates land in a roofed sector, on 22 of them,
# across scenes 0 to 3. Scene 2's eight tracks split cleanly: 19, 20, 22
# and 23 are roofed (7, 1, 5, 5 gates); 5, 6, 21 and 24 are not. Seven
# blank frames are what an attract route through the second group gives.
ROOFED_GATES = (74, 22, 32)
SCENE2_ROOFED_TRACKS = (19, 20, 22, 23)
SCENE2_UNROOFED_TRACKS = (5, 6, 21, 24)
# What blocks it is the HARNESS, not the format: probe_car_atlas_map
# patch takes --scene race or garage and drives the attract race, so it
# cannot reach tracks 19, 20, 22 or 23. drive_career.py already starts an
# event by index and could seed one.
CEILING_BLOCKED_BY_THE_HARNESS = True
# But planting the ceiling instead of driving to one turned up something
# larger. Section 8bo: THERE IS ONE TEXTURE BASE, 0x38BDF8, and this
# project read every kind-0 page 0x4CF8 too high. Five lines agree --
# page 50 planted on every floor takes a fill at 0x38BDF8 (15,650 pixels
# of road) and not at 0x390AF0 (nothing); the same page as a ceiling
# gives 12 of 12 against 0 of 12; the street renders centred instead of
# spliced; the ROUNDABOUT, the very picture texture spec 3f offered as
# its confirmation, is one continuous annulus instead of two half-arcs
# meeting at a seam; and the renderer uses a single base, the drawer's
# ldr r3, [r4]. The old value survived because EXP-0003's sweep pins an
# address to one 64 KB STEP and the two bases differ by less, so the
# sweep never chose -- roundness did, and roundness is a property of the
# candidate, not of the data.
ONE_TEXTURE_BASE = 0x38BDF8
TEXTURE_BASE_REFUTED = 0x390AF0
TEXTURE_BASE_GAP = 0x4CF8
TEXTURE_BASE_EVIDENCE = ((15650, 0), (12, 0))
# And the cartridge declares it, at the scene record's +0x08 -- which
# texture spec 3f already named, calling it the WALL pages' base. Scene 4
# declares its own, which is why its offsets looked like they started
# again from zero; read there, its five records resolve and record 4 is
# two panels of chevron markings.
TEXTURE_BASE_AT = 0x08
SCENE_BASES = ((0, 0x38BDF8), (1, 0x38BDF8), (2, 0x38BDF8),
               (3, 0x38BDF8), (4, 0x37A93C))
# Section 8bp threaded that through the readers and removed the last two
# refusals. ~~page_table returns nothing for scene 4~~ -- it serves all
# five pages from the scene's own base. And the exporter's --base option
# was REPORTED IN THE MANIFEST AND PASSED TO NOTHING: every read used the
# module constant, so the option could not change a byte. It now defaults
# to the declared base and reaches page_address, page_surface and
# export_page.
SCENE_FOUR_PAGES = 5
SCENE_FOUR_PAGE_SHAPES = ((0, 2, 2), (1, 2, 2), (2, 256, 1),
                          (3, 256, 128), (4, 256, 128))
SCENE_FOUR_CEILING_PAGE = 3
SCENE_FOUR_TEXTURED_GLB = (1, 4, 16)
BASE_OPTION_WAS_INERT = True
# Section 8bq measured the horizontal at last, and it needed no capture:
# section 8bm had already pinned the position each column samples, so the
# span between the first and the last IS the measurement. The two axes
# are not built the same way. The texel loop's index is (coord >> 15),
# stepped by a constant per screen row -- affine, no depth term. The
# horizontal is divided by the DEPTH through the reciprocal table and
# scaled by >> 23:
#     08149418 ldr r2,[sp,#0x40]     the coordinate, from the projected
#     0814941C ldr r0,[r2,r0,lsl #2] the table at 0x0875B738
#     08149424 mul r1, r0, r3        coordinate x 2^24/(depth + 1)
#     0814943C asr r1, r1, #0x17     >> 23
#     08149440 str r1,[sp,#0x78]     -> the span's first index
# So A WALL IS AFFINE UP ITS HEIGHT AND PERSPECTIVE-CORRECT ACROSS ITS
# WIDTH, which is what section 8bm saw without naming it: the position
# step rose from 9 to 17 across the face, and an affine axis cannot.
WALL_IS_PERSPECTIVE_ACROSS = True
WALL_U_INDEX_SITES = (0x149418, 0x14941C, 0x149424, 0x14943C, 0x149440)
WALL_U_SHIFT_IN_THE_ROM = 23
WALL_V_SHIFT_IN_THE_ROM = 15
# sp+0x40 is loaded from the PROJECTED record's +0x10 or +0x14, chosen by
# the same tst r1,#2 on +0x30 that picks the height pair. The edge's own
# +0x40 reaches it only through the edge setup, which writes
# ip + (u << (+0x1E - 1)) into the structure's +0x14 at 0x0814A40C.
WALL_U_FROM_PROJECTED = (0x10, 0x14)
WALL_U_LOAD_SITES = (0x149120, 0x14916C)
# Section 8bt followed that hop. The structure the edge setup fills and the
# projected record the span setup reads are ONE 0x34-byte per-edge record:
# the edge setup writes +0x10/+0x14 in two mirrored branches and the span
# setup swaps them back with the same test, and section 8aq had already
# proved the identity behaviourally by doubling the write to +0x1C.
WALL_RECORD_IS_THE_PROJECTED_ONE = True
WALL_U_STORE_SITES = (0x14A3E0, 0x14A3F4, 0x14A3FC, 0x14A410)
# Every stage between the stores and the index is LINEAR in the stored
# coordinate: the stepper differences the pair (0x0814A004), scales it
# (0x0814A00C, >> 24) and accumulates it (0x0814A098); the span setup scales
# each end by 65536/([r6+0x04 or 0x06] + 1) (0x081491A8, >> 8), differences
# them, divides by the span length (0x081491C8) and accumulates per column
# (0x081492BC); the index is (coord >> 4) x table[depth] >> 23.
WALL_U_CHAIN_IS_LINEAR = True
WALL_U_CHAIN_SITES = (0x14A004, 0x14A00C, 0x14A098,
                      0x1491A8, 0x1491C8, 0x1492BC, 0x149420)
# So the index span is K x (+0x40 << (+0x1E - 1)) with K free of any page
# term, and a pass is 2^(+0x1E) indices, so
#     passes = K x (+0x40) / 2
# THE PAGE CANCELS IN THE CODE -- not by a shift back, which no instruction
# performs, but because the page's own position count is the unit the index
# is read in. That is the form of section 8bs's law, derived.
WALL_U_PAGE_CANCELS = True
WALL_U_PAGE_CANCELS_BY_A_SHIFT_BACK = False
# The number is still measured. Matching passes = K x 576 / 2 against the
# 0.5625 of section 8bs gives K = 1/512, so the fixed shift of 5 is this
# camera's composite scale restated -- as WALL_V_PER_TEXEL = 212 was the
# clip's share restated before section 8bg split it.
WALL_U_COMPOSITE_SCALE = 1 / 512
WALL_U_SHIFT_IS_THE_CAMERA = True
# Section 8bu corrects the number and splits it.
# The 0.5625 above is the FIXED SHIFT'S PREDICTION, not the measurement:
# WALL_U_BY_PAGE's interior spans are 284, 71 and 35, which in passes are
# 0.5547, 0.5547 and 0.5469 -- page-independent to within one position of
# 512, which was section 8bs's point, but not 0.5625.
WALL_U_PASSES_PREDICTED = 0.5625
WALL_U_PASSES_MEASURED = 284 / 512
WALL_U_COMPOSITE_SCALE_MEASURED = 2 * (284 / 512) / 576      # 1/519.3
# The per-end scalars at the projected record's +0x04 and +0x06 live in RAM,
# so they were forced at the two instructions that FETCH them -- rewriting
# each as `mov r1, #N` and leaving r7 itself alone, so the span loop's own
# use of it as the running depth survives. A plain one-byte immediate is far
# too small (N = 63 is a multiply by 1024, and the index left the table), so
# the rotate field is needed: mov r1, #0x1000 is E3A01A01.
WALL_U_SCALAR_FETCH_SITES = (0x1491A4, 0x1491B4)
WALL_U_SCALAR_FETCH_WORDS = (0xE1A01007, 0xE1A01005)   # mov r1,r7 / mov r1,r5
# (forced N, span of 512 interior). The product span x (N + 1) is constant
# to 0.31% over a twofold range, so the scalar divides the horizontal
# exactly as 65536 / (value + 1).
WALL_U_SCALAR_FORCED = ((16384, 165), (12288, 220), (8192, 331))
WALL_U_SCALAR_PRODUCT = 2706329
WALL_U_SCALAR_PRODUCT_SPREAD = 0.0031
WALL_U_SCALAR_IS_A_DIVISOR = True
# Read backwards through the control -- the unpatched span, measured through
# the SAME nine-plane pipeline, which reproduced section 8bm's 284 exactly
# with 0 of 216 column-planes mixed.
WALL_U_CONTROL_SPAN = 284
WALL_U_SCALAR_EFFECTIVE = 9528
# so K = A / (e + 1) with A the span-length divide at 0x081491C8 and the
# per-column depth divide at 0x08149420, still unmeasured.
WALL_U_SCALAR_RESIDUE = 18.35
# The reciprocal table's extent, from the code's own bound at 0x08149400
# (cmp r0, #0x6000): 24576 entries, and ALL of them verified against
# 2^24/(k+1) -- not sampled. The word past the end is 0x03030303, which is
# why forcing N = 0x8000 produced garbage: the pre-scale at 0x0814DAFC has
# no bound check of its own.
RECIPROCAL_TABLE_ENTRIES = 0x6000
RECIPROCAL_TABLE_ALL_VERIFIED = True
RECIPROCAL_TABLE_PAST_THE_END = 0x03030303
# Section 8bv forces the second term inside A: the span-length divide. r8 is
# born at 0x081490A0 as r0 - ip, the span's column count, and is used TWICE
# -- as the divisor index at 0x081491C4 and as the loop counter decremented
# at 0x08149580. Patching the `mov r1, r8` forces the divisor while the loop
# walks the real count, which is the split section 8bg found on the vertical.
# Patching r8 itself would move the geometry.
WALL_U_LENGTH_FETCH_SITE = 0x1491C4
WALL_U_LENGTH_FETCH_WORD = 0xE1A01008          # mov r1, r8
WALL_U_LENGTH_BORN_AT = 0x1490A0               # rsb r8, ip, r0
WALL_U_LENGTH_COUNTER_AT = 0x149580            # subs r8, r8, #1
# (forced N, span of 512 interior). Constant to 1.0% over a twofold range,
# with the geometry UNMOVED in every run -- the wall keeps its 24 columns.
WALL_U_LENGTH_FORCED = ((49, 145), (74, 97), (99, 72))
WALL_U_LENGTH_PRODUCT = 7242
WALL_U_LENGTH_PRODUCT_SPREAD = 0.011
WALL_U_LENGTH_EFFECTIVE = 24.5                 # 7242 / 284 - 1
WALL_U_LENGTH_COLUMNS_ON_SCREEN = 24           # and the mask agrees
WALL_U_LENGTH_RESIDUE = 467.9                  # B = A x (L + 1)
# THE CHAIN DOES NOT CLOSE ABSOLUTELY. Composed from the instructions --
# delta = 576 << 8, the pre-scale x 65536/(e+1), the divide by (L+1),
# accumulation over L columns, and the index's /(8*(d+1)) with d = 9528 >> 12
# -- the result is 142.9 +- 0.2 times the measured span, on four points.
# The gap is not in either forced divide (the scalar varies twofold across
# those points and the ratio does not move) and not in the unmeasured base
# coordinate (with both ends forced equal, it cancels out of the difference).
WALL_U_CHAIN_CLOSES = False
WALL_U_CHAIN_GAP = 142.9
WALL_U_CHAIN_GAP_SPREAD = 0.25        # the half-range; 0.31% of it
# Closure needs 8*(d+1) = 3431, so d + 1 = 429 and a running depth near
# 1.75e6 at the index site -- 184x the 9528 the record holds. So the per-end
# scalar and the index's depth are NOT one quantity at two precisions, and
# section 8bu's inference that the scalars are depths does not survive.
WALL_U_DEPTH_NEEDED = 429
WALL_U_DEPTH_RATIO_TO_SCALAR = 184
WALL_U_SCALAR_IS_A_DEPTH = False
# Section 8bw forced the depth and read it. The index is built twice per
# span, once per end, and both sites are forced to the same value -- forcing
# only the near one would leave a span interpolating between two depths.
WALL_U_DEPTH_SITES = (0x1493F8, 0x14940C)
WALL_U_DEPTH_WORDS = (0xE1A00647, 0xE1A0C643)   # asr r0,r7,#12 / asr ip,r3,#12
WALL_U_DEPTH_BOUND_SITE = 0x149400              # cmp r0, #0x6000
# Forcing a CONSTANT depth flattens the perspective, which is the plainest
# confirmation that this is the perspective divide: the control's per-column
# steps rise 10 to 17, a spread of 7, while every forced run's spread is 1,
# which is quantisation.
WALL_U_DEPTH_FLATTENS = True
WALL_U_DEPTH_CONTROL_SPREAD = 7
WALL_U_DEPTH_FORCED_SPREAD = 1
# (forced N, span of 512 interior). Constant to 1.7% over a FOURFOLD range.
WALL_U_DEPTH_FORCED = ((428, 134), (856, 67), (1712, 33))
WALL_U_DEPTH_PRODUCT = 57145
WALL_U_DEPTH_PRODUCT_SPREAD = 0.017
# NEITHER hypothesis survived: the record's scalar gives 9528 >> 12 = 2 and
# section 8bv's closure demanded 429. The measurement is 200.2, so 8bv had
# the direction right and the number wrong. The running depth at the wall is
# about 200 * 4096 = 819200, which is 86x the 9528 in [r6+0x06] even though
# r7 is initialised from it.
WALL_U_DEPTH_MEASURED = 200.2
WALL_U_DEPTH_RUNNING = 819200
WALL_U_DEPTH_OVER_SCALAR = 86
# Recomposed with the measured depth, section 8bv's gap of 142.9 drops to
# 2.13 +- 0.01 -- flatter than any term in the chain, which is what one
# missing constant looks like. The depth accounted for a factor of 67.
WALL_U_CHAIN_GAP_WITH_DEPTH = 2.13
WALL_U_CHAIN_GAP_WITH_DEPTH_SPREAD = 0.01
WALL_U_DEPTH_EXPLAINS = 67.0
# A CANDIDATE, not a result: the emitter's loop advances its screen cursor
# by two at 0x08149588, so accumulating the step over half the span's width
# would halve the composed value and leave 1.07. Nothing here counts how
# many times the step is applied.
WALL_U_STRIDE_SITE = 0x149588                   # add r2, r2, #2
WALL_U_STRIDE_CANDIDATE = 2
WALL_U_STRIDE_WOULD_LEAVE = 1.07
WALL_U_STRIDE_MEASURED = False
# Section 8bx counted it instead of composing. The wall's mask is
# CONTIGUOUS -- columns 214..237 with no gaps -- so a step per column is a
# step per screen pixel, and the interior span covers 21 gaps.
WALL_U_MASK_COLUMNS = (214, 237)
WALL_U_MASK_IS_CONTIGUOUS = True
WALL_U_INTERIOR_GAPS = 21
# At a forced constant depth the axis is affine, so a step applied every
# OTHER column would leave one zero gap in each pair. (forced depth, zero
# gaps, mean step). There are none, in four runs.
WALL_U_STEP_COUNT = ((428, 0, 6.381), (856, 0, 3.190), (1712, 0, 1.571))
WALL_U_STEP_ONCE_PER_COLUMN = True
WALL_U_STRIDE_REFUTED = True
# The per-column step is the one quantity no count enters. Composed against
# measured it is 1.90 with r8 = 24 and 1.83 with r8 = 25, to 1.7% over a
# fourfold range of depth -- so section 8bw's 2.13 was partly its own
# counting: it composed over L = 24.5 against a span of 21 gaps, and
# 2.13 * 21 / 24.5 = 1.83.
WALL_U_STEP_RESIDUAL = (1.827, 1.900)           # r8 = 25, r8 = 24
WALL_U_STEP_RESIDUAL_SPREAD = 0.017
# Forcing the scalar AND the depth together leaves nothing effective in the
# composition, and the ratio does not move: the residual is not section
# 8bu's effective equal-ends substitution.
WALL_U_BOTH_FORCED = (16384, 856)
WALL_U_BOTH_FORCED_STEP = 1.810
WALL_U_RESIDUAL_IS_EFFECTIVE = False
# Every shift in the chain is now read directly, not inherited, and the
# residual is NOT A POWER OF TWO -- so no single mis-read shift produces it.
# The missing factor is a term, not a shift.
WALL_U_CHAIN_SHIFTS = ((0x14DAFC, 8), (0x14DA80, 24),
                       (0x149420, 4), (0x14943C, 23))
WALL_U_RESIDUAL_IS_A_SHIFT = False
# The remaining candidate, on the same footing the stride had: the span
# setup builds a PAIR of indices half a step apart, and the texel loop
# interpolates between them. It predicts exactly 2, and 1.86 is not 2.
WALL_U_PAIR_SITE = 0x149430                     # add r3, lr, r2, asr #1
WALL_U_PAIR_SLOTS = (0x78, 0x7C)
WALL_U_PAIR_MEASURED = False
# Section 8by read 0x0814DB24 and the pair IS the answer. The routine this
# project called "the texel loop" is the COLUMN DRAWER, and its index is the
# VERTICAL one: and r3, r8, r4, lsr #15 at 0x0814DB5C. It paints TWO
# adjacent screen columns per iteration -- the near one in the low byte, the
# far one in the high byte of one strh, which is the GBA 8bpp idiom because
# VRAM takes no byte write. Hence the cursor's += 2 at 0x08149588.
COLUMN_DRAWER = 0x14DB24
COLUMN_DRAWER_IS_THE_TEXEL_LOOP = False
COLUMN_DRAWER_PAINTS_PER_CALL = 2
COLUMN_DRAWER_WRITE_SITE = 0x14DB6C             # strhne r3, [r1]
COLUMN_DRAWER_NEAR_IS_LOW_BYTE = True
# The pair reaches it through the context at sp+0x5C: [sp+0x78] and
# [sp+0x7C] become the context's +0x10 and +0x14, each turned into a line
# pointer on the way.
WALL_U_PAIR_TO_CONTEXT = (0x6C, 0x70)           # = ctx +0x10, +0x14
WALL_U_CONTEXT_AT = 0x5C
# So the step advances the coordinate once per HALFWORD, not per column, and
# the per-column advance is half the step. Composed with that halving, the
# chain closes: 0.936 +- 0.012 with r8 = 24, 0.900 +- 0.012 with r8 = 25.
# Section 8bv's 143 and section 8bx's 1.86 are accounted for; what is left
# is the r8 bracket plus quantisation, and it is no longer a FACTOR.
WALL_U_STEP_IS_PER_HALFWORD = True
WALL_U_CHAIN_CLOSED_RATIO = (0.900, 0.936)      # r8 = 25, r8 = 24
WALL_U_CHAIN_CLOSED_SPREAD = 0.012
# Three laws that rested on screen measurement are now read from the
# instructions: section 8bb's two-level lookup, its vertical index, and the
# fact that the horizontal index is MASKED rather than clamped -- which is
# why section 8bu's and 8bw's out-of-range forced values gave clean frames
# instead of garbage. The index wraps inside the line table.
WALL_TWO_LEVEL_LOOKUP_SITE = 0x149504           # add r2, r3, r2, lsl lr
WALL_V_INDEX_SITE = 0x14DB5C                    # and r3, r8, r4, lsr #15
WALL_U_MASK_BUILD_SITE = 0x14910C               # sub r2, r2, #1
WALL_V_MASK_BUILD_SITE = 0x1490F4
WALL_U_MASK_APPLY_SITES = (0x1494F4, 0x149510)
WALL_U_INDEX_WRAPS = True
# Both shifts come from one structure as halfwords, the same two numbers the
# directory record holds at +0x1E and +0x1F as bytes.
WALL_SHIFTS_AS_HALFWORDS = (0x24, 0x26)
# Section 8bz resolved r8, and the answer is that "24 or 25" was the wrong
# question. (forced N, span of 512 interior) over a sevenfold range:
WALL_U_LENGTH_SWEEP = ((14, 483), (29, 242), (49, 145), (74, 97), (99, 72))
# N = 14 first read -29, with one interior step of -483: a single WRAP,
# because the ramp starts at an offset (the control's at position 19) and
# the index is masked rather than clamped (section 8by). Adding 512 back to
# the one negative step gives 483. More than one would be a discontinuity.
WALL_U_LENGTH_WRAPPED_AT = 14
WALL_U_LENGTH_WRAP_RAW = -29
# Each point implies r8 + 1 = span x (N + 1) / 284:
WALL_U_LENGTH_IMPLIED = (25.511, 25.563, 25.528, 25.616, 25.352)
WALL_U_LENGTH_MEAN = 25.514
WALL_U_LENGTH_STDERR = 0.044
# so BOTH integers are more than eleven standard errors away.
WALL_U_LENGTH_IS_AN_INTEGER = False
WALL_U_LENGTH_INTEGERS_REFUTED = (25, 26)
# The emitter recomputes r8 twice more, each with its own cmp r8, #1, so a
# face is drawn as MORE THAN ONE SPAN and what a forced divisor is measured
# against is an effective length -- a non-integer by construction, as e, L
# and d are effective in sections 8bu, 8bv and 8bw.
WALL_U_LENGTH_RECOMPUTE_SITES = (0x1492F0, 0x149334)
WALL_U_MULTIPLE_SPANS_INFERRED = True
WALL_U_SPANS_COUNTED = False
# And so the closure is 0.917, not the 0.936/0.900 bracket: the gap is 8.3%
# with nothing left to hide behind. Quantisation of a one-or-two-position
# step over 21 gaps accounts for about 1.3%, so 7% is UNEXPLAINED.
WALL_U_CHAIN_CLOSED = 0.917
WALL_U_CHAIN_GAP_REMAINING = 0.083
WALL_U_CHAIN_QUANTISATION = 0.013
WALL_U_CHAIN_UNEXPLAINED = 0.07
# Section 8ca removed the last EFFECTIVE value instead of the last bracket,
# and the discrepancy went with it. Forcing the scalar, the divisor AND the
# depth together makes every term of the per-column step an integer the
# probe chose, so span / per_column counts the columns the accumulation
# covers -- a count that depends on no length at all.
WALL_U_ALL_FORCED_SITES = (0x1491A4, 0x1491B4, 0x1491C4, 0x1493F8, 0x14940C)
WALL_U_ALL_FORCED_AT = (16384, 856)             # scalar, depth
# (forced divisor, composed per column, measured span)
WALL_U_ALL_FORCED = ((7, 5.3716, 113), (14, 2.8649, 60), (29, 1.4324, 30))
WALL_U_CHAIN_CLOSES_FORCED = True
WALL_U_CHAIN_CLOSED_FORCED = 1.001
WALL_U_CHAIN_CLOSED_FORCED_SPREAD = 0.005
WALL_U_COLUMNS_COUNTED = 20.97
WALL_U_COLUMNS_COUNTED_SPREAD = 0.10
# so section 8bz's 7% was the effective divisor ITSELF: it substituted
# r8 + 1 = 25.514 into table[r8], but the ROM evaluates that table per span
# with an INTEGER index, and 25.514 is not an index. Reproducing a
# multi-span total from one non-integer lookup is wrong by a few percent.
WALL_U_RESIDUAL_WAS_THE_EFFECTIVE_DIVISOR = True
# The arc, gap by gap: 8bv 142.9 -> 8bw 2.13 -> 8bx 1.86 -> 8by 0.917 ->
# 8bz 0.917 -> 8ca 1.001.
WALL_U_GAP_HISTORY = (142.9, 2.13, 1.86, 0.917, 0.917, 1.001)
# A composition of the UNPATCHED wall still needs effective values and will
# still be out by a few percent -- now known to be the price of those
# substitutions and not a missing term, which 8bv..8bz could not tell apart.
WALL_U_UNPATCHED_NEEDS_EFFECTIVE = True
# Section 8cb composes the VERTICAL end to end, applying 8ca's lesson from
# the start: force every term at once. The step is built at 0x08149494 from
# V = [r6+0x1C] (fetched at 0x0814948C) and the height as the divisor index
# (passed at 0x08149488), through the >> 16 helper:
#     step   = (V x 2**24/(h+1)) >> 16 = V x 256 / (h + 1)
#     index  = (coord >> 15) & ((1 << +0x1F) - 1)       section 8by
#     texels = V / (128 x (h + 1))
WALL_V_STEP_SITE = 0x149494
WALL_V_VALUE_SITE = 0x14948C                    # ldr r0, [r6, #0x1c]
WALL_V_DIVISOR_SITE = 0x149488                  # mov r1, r4
WALL_V_VALUE_WORD = 0xE596001C
WALL_V_DIVISOR_WORD = 0xE1A01004
WALL_V_HELPER_SHIFT = 16                        # 0x0814DAD4
# And the 128 is DERIVED, not fitted: 2**(15 + 16 - 24) = 2**7, the index's
# shift against the helper's and the table's scale. So WALL_V_PER_TEXEL is a
# constant of the FORMAT, where section 8bt showed WALL_U_SHIFT = 5 is a
# constant of the camera. The 212 of section 8bg is 128 times the clip's
# share, and the 128 underneath it is the renderer's arithmetic.
WALL_V_PER_TEXEL_IS_DERIVED = True
WALL_V_PER_TEXEL_FROM_SHIFTS = (15, 16, 24)     # 2**(15 + 16 - 24) == 128
WALL_V_PER_TEXEL_IS_THE_FORMAT = True
# (V forced, divisor forced, composed texels/row, measured). Two legs that
# cross: V 8192 with divisor 31 is the same step as V 16384 with divisor 63.
WALL_V_COMPOSED = ((16384, 31, 4.0, 4.0), (8192, 31, 2.0, 2.0),
                   (4096, 31, 1.0, 1.0), (16384, 63, 2.0, 2.0),
                   (16384, 127, 1.0, 1.0))
WALL_V_CHAIN_CLOSES = True
WALL_V_FIT_RESIDUAL = 0.0                       # so the ramp is exactly affine
WALL_V_COLUMNS_AGREEING = 24
# The instrument rewrites EVERY line as the same bit plane of its own index.
# A period of 2**(bit+1) repeats identically in each 256-byte line, so
# whichever line a column samples it reads the same ramp and the horizontal
# drops out of the measurement entirely.
WALL_V_INSTRUMENT_DROPS_THE_HORIZONTAL = True
WALL_V_PLANES = 8                               # 2**8 == 1 << +0x1F
# The first reading was 4.7% low at the three smaller steps -- 1.9096 for
# 2.0000, 0.9548 for 1.0000 -- and the crossing legs exposed it: the same
# step reached two ways gave the same wrong answer, so the error was in the
# READING. The step was taken as (last - first) / (rows - 1), and the rows
# come from the FLAT reference, so 32 pixels the patched frames do not draw
# as wall had their off-palette colour read as bit 0. Discarding them and
# fitting a line over the remaining rows gives the exact value.
WALL_V_ENDPOINT_READING_WAS_LOW = 0.0452
WALL_V_PIXELS_DISCARDED = 32
WALL_V_FIT_BEATS_ENDPOINTS = True
# Section 8cc counted the callers before disassembling the ceiling and
# floor emitters, and found there are none. Scanning the whole 8 MiB for ARM
# bl/blx, for Thumb BL halfword pairs, and for the address as a 32-bit
# literal: (routine, ARM callers, Thumb callers, literal occurrences)
CALLER_CENSUS = ((0x14DB24, 1, 0, 0),      # the column drawer
                 (0x14DAD4, 1, 0, 0),      # the >>16 vertical-step helper
                 (0x14AFA8, 2, 0, 0),      # the edge drawer
                 (0x149060, 1, 0, 43))     # the wall emitter
# So the renderer has exactly ONE texel loop and ONE vertical-step
# computation, and the only way into either is the wall emitter.
ONE_TEXEL_LOOP = True
TEXEL_LOOP_CALLER = 0x149540
V_STEP_CALLER = 0x149494
EMITTER_CALLER = 0x14B12C
# And the only way into the emitter is an edge: its call site sits in a loop
# that strides EDGE records by 0x44 and PROJECTED records by 0x34, indexes
# the directory from the edge's +0x2C (x 36) and skips when that is 0.
EDGE_LOOP_STRIDES = (0x44, 0x34)
EDGE_LOOP_PAGE_FIELD = 0x2C
DIRECTORY_RECORD_STRIDE = 36
# The ceiling page is the SECTOR record's +0x04 and the floor's its +0x08 --
# neither an edge field -- so neither can reach the texturing path as a
# flat. Either something turns a sector's ceiling into an edge beforehand,
# or this renderer does not draw it.
CEILING_IS_NOT_AN_EDGE_FIELD = True
FLAT_IS_NEVER_TEXTURED_HERE = True
# Section 8as's "two emitter calls" was a MISREADING: 0x0814B2EC and
# 0x0814B4C0 are two calls to the EDGE DRAWER, not two emitters, and they
# pass the same four arguments in the same shape. The argument that made a
# ceiling likely does not exist.
EDGE_DRAWER_CALL_SITES = (0x14B2EC, 0x14B4C0)
TWO_EMITTERS_REFUTED = True
# Free confirmation: section 8by's two halfword shifts at [lr+0x24] and
# [lr+0x26] are COPIED here from the directory record's +0x1E and +0x1F
# bytes, and the pixels pointer from its +0x08 plus the blob base (8bo).
SHIFT_COPY_SITES = ((0x14B0F8, 0x14B100), (0x14B104, 0x14B10C))
PIXELS_POINTER_SITES = (0x14B108, 0x14B110, 0x14B114)
SHIFTS_ARE_READ_NOT_INFERRED = True
# Section 8cd blanked every edge's page and looked at what was left.
# The background-layer hypothesis is refuted by the DISPLAY MODE: section
# 8by's drawer writes one halfword as two 8-bit pixels, so 8bpp, so mode 4 --
# and in modes 3 to 5 the GBA offers only BG2, the bitmap itself. There is
# no spare layer; everything on screen was written into the framebuffer.
DISPLAY_MODE = 4
MODE4_HAS_ONLY_BG2 = True
BACKGROUND_LAYER_HYPOTHESIS_REFUTED = True
# The edge array's extent, from the data: +0x2C indexes a directory of 194
# records, and every +0x2C is <= 194 up to index 1518 while 1519 holds
# 21952. Blanking 1440 and blanking all 1519 give byte-identical frames.
EDGE_ARRAY = (0x6B2310, 0x44, 1519)             # base, stride, records
EDGE_ARRAY_END = 0x6CB68C
EDGE_ARRAY_PORTALS = 654                        # +0x2C == 0
EDGE_ARRAY_WITH_A_PAGE = 865
# Blanking them all changes 54% of the frame and removes the buildings, the
# rock face, the street furniture, the road surface and its kerbs. (row
# band, pixels changed of 4800):
BLANK_ALL_CHANGED = ((0, 0), (20, 3522), (40, 4758), (60, 4037),
                     (80, 3204), (100, 2684), (120, 2516), (140, 0))
EDGES_DRAW_THE_WHOLE_WORLD = True
# What remains, measured away from the car at x 0..39 and 205..239: rows
# 0..59 are a SINGLE COLOUR EACH and monotone in brightness -- a sky painted
# one scanline at a time -- and rows 138..159 are a single colour, black.
SKY_IS_PER_SCANLINE = True
SKY_ROWS = (0, 59)
SKY_COLOURS = 17
SKY_ENDS = ((0, 0, 0), (197, 178, 230))
BOTTOM_BAND_ROWS = (138, 159)
# Between them rows ~60..137 keep 4 to 13 colours a row: a ground, full
# width, drawn by something that is NOT the texel loop. With section 8cc's
# single texel loop, that means the ground is NOT TEXTURED -- flat-shaded
# regions, a cream and a dark one with dithering at the boundary. So the
# sector's +0x04 and +0x08 are not consumed as flats anywhere here.
GROUND_ROWS = (60, 137)
GROUND_COLOURS_PER_ROW = (4, 13)
GROUND_IS_TEXTURED = False
GROUND_ROUTINE_FOUND = False
# Section 8ce looked for the painter in the renderer and found there is
# none. Two genuine store-multiples to r0 sit before the emitter -- a block
# COPY and a block FILL, 32 bytes a store, which is 32 pixels in mode 4 --
# but a census gives NO bl at all, in ARM or Thumb, and one literal each,
# in a Thumb pool whose other entries are IWRAM variables. They are a
# runtime library beside the signed divide at 0x08148F7C.
RUNTIME_DIVIDE = 0x148F7C
RUNTIME_BLOCK_COPY = 0x148FF4
RUNTIME_BLOCK_FILL = 0x14901C
RUNTIME_FILL_LITERALS = (0x142AF8, 0x142B00)
RENDERER_CALLS_THE_FILL = False
# And scanning the renderer's ARM region for stores that address memory the
# way a framebuffer writer must -- a register offset or a written-back base
# -- leaves four, none of which paints: a bitset, a bucket counter capped at
# 7, that bucket's entry, and a transform buffer.
RENDERER_OTHER_STORES = ((0x14A8DC, "a bit in a bitset"),
                         (0x14B898, "a bucket counter, capped at 7"),
                         (0x14B8BC, "that bucket's entry"),
                         (0x14D330, "a transform buffer"))
# So the only store that reaches the screen is the column drawer's strh.
ONLY_FRAMEBUFFER_STORE = 0x14DB6C
RENDERER_PAINTS_ONLY_WALLS = True
# The sky and the ground are therefore written OUTSIDE this renderer; the
# place to look is the Thumb pool at rom:0x0FC1CC, which holds the only
# occurrence of 0x0600A000, the mode-4 second page.
BACKGROUND_PAINTER_IS_OUTSIDE = True
MODE4_PAGE_TWO_POOL = 0x0FC1CC
# Section 8cc left open whether anything reads the sector's ceiling page.
# The hub's first twenty instructions read BOTH it and the floor's, and set
# a flag when either is non-zero -- the sector stride being 0x30, from
# add r3,r3,r3,lsl#1 then lsl r3,#4.
SECTOR_STRIDE = 0x30
SECTOR_FLOOR_FIELD = 0x08
SECTOR_CEILING_FIELD = 0x04
SECTOR_FLAG_SITES = (0x14B174, 0x14B19C)        # the two ldrh
SECTOR_FLAG_SET_AT = 0x14B1A8                   # mov sb, #1
# The flag is tested after the first edge pass, and when clear a whole
# section of the hub is skipped. So the fields are READ and they gate a
# second pass: not decoded-but-unused.
SECTOR_FLAG_TESTED_AT = 0x14B2F0
SECTOR_FLAG_SKIPS_TO = 0x14B438
CEILING_FIELD_IS_READ = True
CEILING_FIELD_IS_A_FLAG = True
# Correction to section 8cc: the two edge-drawer calls do NOT pass the same
# values. The first passes a stack buffer and r8, the second sl and sb.
# The one-emitter conclusion is untouched -- it rests on the caller census.
EDGE_DRAWER_ARGS_DIFFER = True
# Section 8cf read the gated pass and REFUTED three earlier conclusions.
# The pass reads the sector's +0x08 (floor) and +0x04 (ceiling), indexes
# the SAME texture directory by the SAME stride of 36, pulls the SAME
# +0x1E, +0x1F and +0x08 the wall path reads, and calls one flat drawer
# twice -- once per surface.
FLAT_PASS_SITES = (0x14B30C, 0x14B388)          # the floor and ceiling ldrh
FLAT_DRAWER = 0x14BC60
FLAT_DRAWER_CALLS = (0x14B384, 0x14B434)        # floor, then ceiling
FLAT_TEXEL_LOOP = 0x14DDC8
FLAT_USES_THE_SAME_DIRECTORY = True
# The flat texel loop's context at r0: +0x00 a shift, +0x04 and +0x08 the
# masks, +0x14 the texture base, +0x18 the framebuffer pointer, +0x1C the
# count, +0x20/+0x24 u and v, +0x28/+0x2C du and dv.
FLAT_CONTEXT = ((0x00, "shift"), (0x04, "mask u"), (0x08, "mask v"),
                (0x14, "texture base"), (0x18, "framebuffer"),
                (0x1C, "count"), (0x20, "u"), (0x24, "v"),
                (0x28, "du"), (0x2C, "dv"))
# index = ((v asr (15 - s)) & mask_v) + ((u & mask_u) >> 15): a PLAIN 2-D
# page, (row << +0x1F) + column, with NO line table. The wall's two-level
# indirection is the WALL'S, not the format's.
FLAT_PAGE_IS_TWO_DIMENSIONAL = True
FLAT_HAS_NO_LINE_TABLE = True
# u += du and v += dv per pixel, so a flat is AFFINE in both axes where a
# wall is perspective-correct across (8bq).
FLAT_IS_AFFINE = True
# strb then fp += 2: one byte written, two advanced, and a byte write to
# GBA VRAM is duplicated across the halfword, so a flat is painted at HALF
# horizontal resolution -- the counterpart of 8by's two-pixels-a-halfword.
FLAT_HALF_RESOLUTION = True
FLAT_WRITE_SITE = 0x14DE10
# THE REFUTATIONS, with the cause of each named.
ONE_TEXEL_LOOP = False                          # was True (8cc)
GROUND_IS_TEXTURED = True                       # was False (8cd)
RENDERER_PAINTS_ONLY_WALLS = False              # was True (8ce)
FLAT_IS_NEVER_TEXTURED_HERE = False             # was True (8cc)
GROUND_ROUTINE_FOUND = True                     # it is 0x0814DDC8
# 8cc's census of 0x0814DB24 was right; the INFERENCE from it was wrong, a
# routine being able to hold a texel loop without calling that one. 8cd
# rested on 8cc. And 8ce's store scan treated writeback as bit 21 alone,
# missing every POST-INDEXED store (P = 0, writeback implicit), and also
# excluded [rN, #imm] without writeback -- the form of BOTH texel loops'
# writes, so strb r6,[fp] was invisible to it twice over.
STORE_SCAN_MISSED_POST_INDEXED = True
CENSUS_WAS_RIGHT_INFERENCE_WAS_NOT = True
# Section 8cg tested the flat path on screen. Scene 2's sectors are at
# rom:0x6AE020, stride 0x30, and exactly 357 consecutive records have both
# +0x04 and +0x08 at most 194 (the directory's record count) while the
# 358th holds 50920 -- the sector count this project already knew. And
# scene 3's sector array begins at rom:0x6CB68C, precisely where section
# 8cd computed the edge array to end: two derivations of one boundary.
SECTOR_ARRAY = (0x6AE020, 0x30, 357)
SECTOR_ARRAY_NEXT_SCENE = 0x6CB68C
SECTORS_WITH_A_CEILING = 31
SECTORS_WITH_A_FLOOR = 250
# THE SKY IS NOT THE CEILING: blanking every one of the 357 +0x04 fields
# changes ZERO pixels. The ceiling path draws nothing in this frame.
CEILING_BLANK_CHANGED = 0
SKY_IS_THE_CEILING = False
# Blanking every +0x08 changed 70.5% of the frame AND the frame is a
# DIFFERENT SCENE -- a different car, a different place. The fields feed
# the flag of section 8ce, the flag gates a branch, and the scripted
# capture diverged. The measurement is VOID as a rendering difference.
FLOOR_BLANK_IS_VOID = True
FLOOR_BLANK_PERTURBED_THE_STATE = True
# The surgical test changes no value the game branches on: fill the PAGE.
# Floor page 10 (126 of the 250 floor sectors) at rom:0x39B308.
FLOOR_PAGE_FILLED = (10, 0x39B308, 65536)
FLOOR_FILL_CHANGED = 15448
FLOOR_FILL_ALL_TO_THE_MARKER = True
FLOOR_FILL_ROWS = (60, 137)
FLOOR_FILL_COLUMNS = (0, 239)
# which is EXACTLY section 8cd's ground band, measured the other way round.
GROUND_IS_THE_FLOOR = True
# Half resolution, now MEASURED rather than inferred: 15426 of the 15448
# marked pixels have their halfword partner marked too.
FLOOR_FILL_PAIRED = 15426
FLAT_HALF_RESOLUTION_MEASURED = True
# A FLAT page's size IS the declared pair: page 10 declares +0x1E = 7 and
# +0x1F = 9, so (1 << 7) << 9 = 65536, and the directory's next offset is
# exactly 65536 further on. For a WALL the declared pair is wrong -- 8bb
# found the real size to be (max(table) + 1) << +0x1F. One directory,
# two kinds of page, the declared pair right for one and wrong for the
# other, which is what 8cf's plain-2-D finding predicts.
FLAT_SIZE_IS_THE_DECLARED_PAIR = True
FLOOR_PAGE_SHIFTS = (7, 9)
# Section 8ch found the SKY's colour source. First, a bounded negative: the
# address scene 2's record gives at +0x00, rom:0x659B84, is NOT the palette
# this race draws through -- bit-planing it left the frame byte-identical
# to the control. An instrument that reports nonsense should first be
# checked for having had no effect, which one glance settles.
SCENE_PALETTE_FIELD_UNUSED_IN_RACE = 0x659B84
# The sky, read where it is visible (the all-edges-blanked frame of 8cd):
# rows 0..23 black, then EIGHTEEN distinct colours each spanning exactly
# TWO rows, rising monotonically. A straight interpolation between the
# endpoints reproduces only 3 of the 18, so it is stored, not computed.
SKY_GRADIENT_ROWS = (24, 59)
SKY_GRADIENT_ENTRIES = 18
SKY_ROWS_PER_ENTRY = 2
SKY_BLACK_ABOVE = (0, 23)
SKY_INTERPOLATION_FITS = 3
# Converting to BGR555 and searching for the first and last within 64 bytes
# gives exactly ONE pair, 34 bytes apart -- 17 halfwords, so 18 entries.
SKY_TABLE_AT = 0x38C150
SKY_TABLE = (0x38E6, 0x3D07, 0x4528, 0x4949, 0x516B, 0x558C, 0x59CE,
             0x5DEF, 0x6210, 0x6611, 0x6A32, 0x6A53, 0x6E74, 0x6E95,
             0x72B6, 0x72D8, 0x76F9, 0x771B)
SKY_TABLE_MATCHED = 18                          # of 18, exactly
# It is a window on a longer ramp: the strictly monotone run around it is
# 29 halfwords, rom:0x38C140..rom:0x38C178, climbing from (1,2,6) to
# (31,27,30) before turning back down, with the sky's 18 at entry 8. So the
# window moves, on the evidence of where the horizon sits.
SKY_RAMP_RUN = (0x38C140, 0x38C178, 29)
SKY_WINDOW_AT_ENTRY = 8
# Confirmed by substitution: filling those 18 halfwords, with the edges
# blanked exactly as in 8cd's frame so only the table differs, changes
# 8329 pixels and ALL of them take the marker, over rows 24..59 and the
# full width, with rows 0..23 untouched.
SKY_FILL_CHANGED = 8329
SKY_FILL_ALL_TO_THE_MARKER = True
SKY_FILL_ROWS = (24, 59)
SKY_FILL_FULL_WIDTH_ROWS = (24, 52)             # 53..59 hold the car
SKY_SOURCE_FOUND = True
SKY_ROUTINE_FOUND = False                       # the data, not the code
# Section 8ci: the window does NOT move. Five moments of the scripted walk,
# every edge blanked so the sky is visible: (at, top row, horizon, first
# entry, entries). The top row and the entry never change; only the horizon
# slips, and the band shortens with it, so the gradient is ANCHORED AT ROW
# 24 and clipped at the horizon. Section 8ch's guess that the window
# travels with the camera's pitch is NOT supported.
SKY_WINDOW_OVER_TIME = ((0, 24, 59, 8, 18), (6, 24, 59, 8, 18),
                        (12, 24, 58, 8, 18), (18, 24, 58, 8, 18),
                        (24, 24, 58, 8, 18))
SKY_WINDOW_MOVES = False
SKY_BAND_IS_ANCHORED_AT_TOP = True
# Nor is it selected by a stored address: 0x0838C150, 0x0838C140,
# 0x0838C138 and 0x0838C172 occur ZERO times as word-aligned literals.
SKY_TABLE_HAS_NO_POINTER = True
# The table sits at blob offset 0x358, inside the span of directory record
# 4 (offset 0x310), 0x48 bytes in. Records 2..5 are a family: each declares
# +0x1E = 0 and +0x1F = 7 -- one row of 128 bytes -- at offsets 256 apart.
SKY_PALETTE_RECORD = 4
SKY_PALETTE_OFFSET = 0x310
SKY_TABLE_INTO_THE_RECORD = 0x48
PALETTE_FAMILY = ((2, 0x110), (3, 0x210), (4, 0x310), (5, 0x410))
PALETTE_FAMILY_SHIFTS = (0, 7)
# Filling the whole 256 bytes from 0x310 changes 17622 pixels over rows
# 24..137 -- the sky AND the ground -- where filling only the sky's 36
# bytes changed 8329 in rows 24..59, all to one marker. A region whose
# neighbourhood repaints the ground is a PALETTE, and the sky occupies 18
# consecutive entries of it from halfword 36.
SKY_RAMP_IS_A_PALETTE = True
PALETTE_FILL_CHANGED = 17622
PALETTE_FILL_ROWS = (24, 137)
SKY_ENTRY_IN_THE_PALETTE = 36
# And filling record 2's span changes ZERO pixels: that one is not in use
# here, so the four are a family of which this race draws through one.
PALETTE_RECORD_2_UNUSED = True
# Section 8cj repairs section 8ce's store scan. The error was the IDEA, not
# the mask: classifying by addressing mode misses post-indexed stores and
# plain [rN, #imm] alike. What distinguishes a painter is that it WALKS
# MEMORY, so its store sits inside a loop -- for every store whose base is
# not the stack, look ahead for a backward branch to at or above it.
STORE_SCAN_BY_LOOP = True
STORE_SCAN_ARM_HITS = 59                        # section 8ce's filter: 4
STORE_SCAN_THUMB_HITS = 16
STORE_SCAN_LOOKAHEAD = (24, 0x100)              # instructions, bytes
# The Thumb region was never unreadable, only mis-disassembled: a straight
# run stops after 256 of 3964 bytes at an embedded literal pool, and
# restarting past each stall covers 100% of it. What is there is a 2-D
# GRAPHICS LIBRARY -- a Bresenham line drawer at 0x08148E9E (two mirrored
# octant loops, strb a pixel at a time with a stride and an error term),
# halfword blits, byte fills. Nothing that paints a sky.
THUMB_REGION_IS_A_GRAPHICS_LIBRARY = True
THUMB_LINE_DRAWER = 0x148E9E
THUMB_STRAIGHT_RUN_COVERED = 256                # of 3964 bytes
# TWO MORE TEXEL LOOPS, so at least FOUR in all -- 8cc said one, 8cf two.
TEXEL_LOOPS = (0x14DB24, 0x14DDC8, 0x14DF80, 0x14E068)
TEXEL_LOOP_COUNT_IS_A_FLOOR = True
# 0x0814DF80 fetches SIXTEEN-BIT texels (ldrh r3,[r3,r1]) and writes
# halfwords, affine in 2-D. 0x0814E068 fetches two EIGHT-BIT texels
# separately and packs them with orr sb, sb, sl, lsl #8 into one halfword
# store -- the horizontal counterpart of section 8by's drawer, which
# instead reads two line pointers at one index.
TEXEL_LOOP_16BIT = 0x14DF80
TEXEL_LOOP_PACKED_PAIR = 0x14E068
# The word fill at 0x0814D9F8 (asrs r1,#4 then four str r2,[r0],#4) has
# exactly two callers and NEITHER paints: 0x0814D3EC clears 4800 bytes at
# [r6+0x64] before walking up to 20 records of 16 bytes, and 0x0814D4D4
# clears 32 bytes of IWRAM at 0x03006B60.
WORD_FILL = 0x14D9F8
WORD_FILL_CALLERS = (0x14D3EC, 0x14D4D4)
WORD_FILL_PAINTS = False
# So the negative stands on a sound scan: the sky's painter is not in the
# renderer's ARM region and not in the Thumb library below it.
SKY_PAINTER_NOT_IN_THESE_REGIONS = (0x148000, 0x14E200)
# Section 8ck: the scene record's +0x64 holds 24 and the sky's top row is
# 24 -- a COINCIDENCE. Forcing that word to 48 and to 12 leaves the band at
# rows 24..59 both times.
SCENE_FIELD_64_IS_NOT_THE_SKY_TOP = True
SCENE_FIELD_64_FORCED = (0x30, 0x0C)
# Aimed at the palette section 8ci found (blob offset 0x310), seven planes
# over its 128 entries give every sky row's index directly: CONSECUTIVE,
# 36 through 53, one per two rows, with index 0 above row 24.
SKY_INDICES = (36, 53)
SKY_INDEX_ABOVE = 0
SKY_INDICES_READ = True
# So the painter writes a run of a constant byte per two rows, INCREMENTING
# the byte; it never reads the colour table, which is only the palette
# those indices land in. And the black band is the cleared framebuffer,
# index 0 -- not a separate fill. 36 lands exactly at 0x38C108 + 72, the
# table of section 8ch.
SKY_PAINTER_WRITES_AN_INCREMENTING_BYTE = True
SKY_BLACK_IS_INDEX_ZERO = True
# The directory record's +0x00 is ITS OWN INDEX in the low halfword and a
# KIND in the high, the index matching in 194 of 194 records.
DIRECTORY_INDEX_AND_KIND = True
DIRECTORY_KINDS = ((2, 153), (0, 29), (0x12, 6), (1, 4), (0x10, 2))
# And kind 1 holds exactly records 2, 3, 4, 5 -- precisely the palette
# family section 8ci identified by filling them. One found by experiment,
# the other by reading the table, agreeing exactly.
DIRECTORY_KIND_PALETTE = 1
DIRECTORY_PALETTE_RECORDS = (2, 3, 4, 5)
DIRECTORY_KIND_BULK = 2                         # 153, against 8bb's 159 walls
DIRECTORY_KIND_OF_FLOOR_PAGE_10 = 0
# Section 8cl. If the sky's indices were texture bytes, the run 36..53
# would be in the cartridge -- and it is, 267 times, every one a false hit
# inside a 0..127 IDENTITY RAMP repeated every 128 bytes. The doubled form
# 36,36,37,37,... occurs zero times. So the painter COMPUTES the indices.
SKY_RUN_HITS = 267
SKY_RUN_IS_AN_IDENTITY_RAMP = True
SKY_RUN_DOUBLED_HITS = 0
SKY_INDICES_ARE_COMPUTED = True
# Section 8cg blanked every ceiling and nothing changed, which left open
# whether zero REMOVES a ceiling or SELECTS A DEFAULT. Setting all 357 to a
# real page changes rows 24..137 -- the sky band included -- in the same
# frame, with a textured ceiling where the gradient was.
CEILING_SET_TO_PAGE = ((10, 17814), (150, 17664))
CEILING_COVERS_THE_SKY_ROWS = True
# But the hub SKIPS the ceiling branch when +0x04 is zero, so the gradient
# is not what that branch draws: it is a BACKDROP, drawn before the sectors
# and painted over by a ceiling when one exists. Section 8cg's negative
# stands; its null result alone could not have told the two apart.
SKY_IS_A_BACKDROP = True
# The frame driver walks the visible-sector list TWICE, backwards in
# 16-byte entries, calling the hub for each -- pass one skipping entries
# whose +0x0A has bit 3, pass two skipping bits 7 and 3 and passing r2 = 1.
FRAME_DRIVER = 0x14D4D4
FRAME_DRIVER_PASSES = 2
FRAME_DRIVER_ENTRY_SIZE = 0x10
FRAME_DRIVER_HUB_CALLS = (0x14D518, 0x14D55C)
# And it has NO ARM CALLER: three literals only, at 0x08102300,
# 0x08102B50 and 0x08102CC8, in the same Thumb pool cluster that holds the
# wall emitter's 43. The renderer's top-level entries are reached from
# THUMB GAME CODE through pointer tables, so the backdrop is drawn there --
# around 0x0810xxxx, not in the 24 KiB section 8cj swept.
FRAME_DRIVER_LITERALS = (0x102300, 0x102B50, 0x102CC8)
RENDERER_CALLED_FROM_THUMB = True
SKY_PAINTER_REGION = (0x0FE000, 0x134000)
# Section 8cm swept that region entire with the resuming disassembler and
# the painter is NOT in it: 105994 instructions, 220610 of 221184 bytes
# (100%), 181 stores inside a loop, 35 of them in a loop that increments.
THUMB_SWEEP = (105994, 220610, 221184, 181, 35)
# The candidates read: a strcpy and an RLE blitter, and the rest alike.
THUMB_SWEEP_STRCPY = 0x12CD32
THUMB_SWEEP_RLE = 0x10BF08
# And the predicate could NEVER have found it. Section 8ck established the
# painter writes a run of a constant byte per two rows, INCREMENTING the
# byte -- so the increment is in an OUTER loop, the stored value never
# changes inside the inner one, and "a store in a loop whose value
# increments" matches the POINTER's increment, which every byte-copy has.
LOOP_PREDICATE_CANNOT_FIND_THE_PAINTER = True
# The constants are not there either: movs rX,#36 occurs 43 times and
# movs rX,#18 51 times, with exactly TWO sites holding both within 32
# bytes -- and both are MENU LAYOUT, where 18 is a line height and 36 a
# coordinate (movs r1,#0x97 and movs r2,#0xDA are screen positions).
SKY_CONSTANT_SITES = (43, 51, 2)
SKY_CONSTANT_PAIRS_ARE_MENUS = True
# Four regions swept, two at 100%, and a fifth search by constants landed
# on menus. Static scanning cannot separate this routine from the dozens
# of byte-copies that share its shape. What would: WATCHING THE WRITE --
# the probe already drives an mGBA core, so it can be extended to break on
# a write into the framebuffer's rows 24..59.
STATIC_SEARCH_EXHAUSTED = True
NEXT_INSTRUMENT_IS_A_WATCHPOINT = True

# Section 8cn: the watchpoint was built (scripts/probe_backdrop.py) and run,
# and there is NO backdrop painter to find. The renderer does not execute
# from the cartridge at all -- it is copied into IWRAM and runs there, so
# four sweeps of the ROM were searching for code the machine never branches
# to. The mapping itself is NOT new: EXP-0001 and EXP-0002 established it on
# 2026-11-01 in docs/NFSU2_IWRAM_CODE.md -- IWRAM 0x03000000 is rom:0x148D5C,
# the copied text being rom:0x14915C..rom:0x14E15C at IWRAM 0x03000400, which
# is section 8cj's swept region almost exactly. What is new is that every
# stop's program counter is in IWRAM, so the renderer is inside that blob.
# Confirmed here on a new anchor -- section 8ce's strhne at rom:0x14DB6C is
# IWRAM 0x03004E10, the store whose next instruction, 0x03004E14, the
# watchpoint reports for the wall drawer.
RENDERER_RUNS_FROM_IWRAM = True
IWRAM_BASE = 0x03000000
IWRAM_ROM_SOURCE = 0x148D5C
IWRAM_ANCHOR_WALL_STORE = (0x03004E10, 0x14DB6C)
IWRAM_TEXT_ROM = (0x14915C, 0x14E15C)           # 20 KiB, at IWRAM 0x03000400
IWRAM_TEXT_AT = 0x03000400
ARM_SWEEP_REGION = (0x148F7C, 0x14E200)         # section 8cj's, for the record
# A refinement to that document: it reads IWRAM 0x03000000..0x03000400 as
# "mixed; not pure text", at 50% identical. The block fill the watchpoint
# caught lives there, at IWRAM 0x030002F0, and matches the cartridge at the
# same displacement -- so that first page holds executed code as well.
IWRAM_FIRST_PAGE_HOLDS_CODE = True
# In the shipped frame every sky-band pixel sampled is written exactly twice
# per frame: a clear, then the wall drawer -- and never by anything writing
# an index in 36..53. (IWRAM, cartridge store, what it writes.)
BAND_WRITERS_UNPATCHED = (
    (0x030002F0, 0x14904C, "zero, 32 bytes a time"),
    (0x03003334, 0x14C090, "a 240-wide ROM image, zero at these rows"),
    (0x03004E10, 0x14DB6C, "a wall texel"),
)
# DMA is refuted as the hidden writer: six seconds of full logging during
# the race shows transfers to 0x040000A0 and 0x040000A4 only, the two audio
# FIFOs. Nothing is DMA'd into VRAM.
DMA_WRITES_VRAM = False
DMA_DESTINATIONS_SEEN = (0x040000A0, 0x040000A4)
# With section 8cd's control re-run -- every edge blanked, so the band is
# bare -- the writer of a sky index is the FLAT TEXEL LOOP of section 8cf,
# unchanged: IWRAM 0x030050B4 is rom:0x14DE10, inside the routine that
# starts at rom:0x14DDC8. Its caller's return address, the seventh word on
# the stack, is 0x03003244 = rom:0x14BF9C, in the gated pass's flat drawer.
SKY_IS_PAINTED_BY_THE_FLAT_LOOP = True
SKY_STORE = (0x030050B4, 0x14DE10)
SKY_FLAT_LOOP_ENTRY = 0x14DDC8
SKY_FLAT_CALLER = (0x03003244, 0x14BFA0)
# The return address maps to rom:0x14BFA0, so the call itself is four bytes
# before it.
SKY_FLAT_CALL_SITE = 0x14BF9C
# And it reads the GROUND's page: sb is 0x0839B308 at every sky stop, which
# is section 8cg's floor page 10. The index the loop computed is in lr, and
# the cartridge holds exactly the byte that was written.
SKY_PAGE_BASE = 0x39B308
SKY_TEXELS_READ = ((0x7F40, 44), (0x7840, 42))
# So there is no separate sky table and no painter: section 8ck's "a run of
# a constant byte per two rows, incrementing it" described the IMAGE, and
# section 8ch's 18 halfwords are the palette window those texels land in.
# REFUTED by section 8co: every sky stop above was at ROW 58, the topmost
# row the flat loop ever draws, where it happens to write page-10 texels
# that fall inside 36..53. The band above it has its own painter.
SKY_HAS_NO_PAINTER = False

# Section 8co. A breakpoint at the flat loop's entry reads its span block
# before the entry code takes it apart; the layout is the entry's own.
FLAT_SPAN_BLOCK = {
    "shift": 0x00, "mask_u": 0x04, "mask_v": 0x08, "page": 0x14,
    "destination": 0x18, "columns": 0x1C, "u": 0x20, "v": 0x24,
    "du": 0x28, "dv": 0x2C,
}
# 220 consecutive calls, edges blanked: two surfaces, both starting at row
# 58 and going DOWN, and not one span above it.
# (page, shift, mask_u, mask_v, spans, columns, first row, last row, dv<0)
FLAT_SPANS_CENSUS = (
    (0x39B308, 7, 0x3FFFFF, 0xFF80, 206, 3100, 58, 87, 206),
    (0x3F930C, 6, 0x1FFFFF, 0x0FC0, 14, 216, 58, 65, 0),
)
FLAT_LOOP_TOPMOST_ROW = 58
# The band above that row is painted by a FIFTH texel loop, where section
# 8cj counted four: an affine image blitter with index 0 transparent and the
# same half-resolution write. Store at rom:0x14D89C (IWRAM 0x03004B40).
BACKDROP_BLITTER = (0x03004B40, 0x14D89C)
BACKDROP_BLITTER_LOOP = (0x14D894, 0x14D8AC)
BACKDROP_IMAGE = 0x34AA74
BACKDROP_ROW_STRIDE = 64
# texel = [r0 + (r2 >> 16)] at the stop, checked against the cartridge:
# (source row pointer, u >> 16, cartridge offset, byte).
BACKDROP_TEXELS_VERIFIED = (
    (0x0834AEB4, 0x33, 0x34AEE7, 135),
    (0x0834AEB4, 0x08, 0x34AEBC, 130),
    (0x0834ADB4, 0x36, 0x34ADEA, 57),
    (0x0834AEB4, 0x00, 0x34AEB4, 135),
)
TEXEL_LOOPS_COUNT = 5
# Section 8ck's "copied rather than painted" Fail branch was the right one.
# REFUTED by section 8cp: the blitter is real and its texels are verified,
# but its image is a STREET LAMP, so that pixel was on a distant lamppost.
BACKDROP_IS_COPIED = False

# Section 8cp. The blitter's row loop carries the geometry once per screen
# row, so a breakpoint at rom:0x14D874 reads it: base, image row, rows left,
# destination, and the shift and dv off the stack.
BLITTER_ROW_HEAD = (0x03004B18, 0x14D874)
# 60 stops in section 8cd's frame: one base, one shift, 103 image rows
# squeezed into TEN screen rows at the horizon -- 12.8 image rows per
# screen row. That is something small and far away, not a backdrop.
SPRITE_IMAGE = 0x34AA74
SPRITE_ROW_SHIFT = 6                            # 64-byte row stride
SPRITE_IMAGE_ROWS_USED = (0, 102)
SPRITE_SCREEN_ROWS = (42, 52)                   # over all 60 stops
SPRITE_ROWS_PER_CALL = 9                        # r7 counts down from 9
SPRITE_DV = 838784
SPRITE_IS_A_STREET_LAMP = True
SPRITE_RENDERED = (64, 128)                     # where the render was cut
# And so the band's painter is unidentified AGAIN. Both section 8cn and
# section 8co named a drawer from a pixel chosen by a CRITERION, and a
# criterion cannot say what is in front of what.
BAND_PAINTER_IS_UNIDENTIFIED = True
# Choosing by a flat run does not rescue it: over 40 frame checks of the
# blanked control, rows 28, 34 and 40 never held a run of 24 identical
# non-zero pixels -- they read as 240 zeros in both pages every time.
BAND_FLAT_RUN_CHECKS = (40, (28, 34, 40), 24)
BAND_READS_AS_ZERO = True
# Which is the instrument limit to resolve first: the window shows a
# gradient in those rows while both pages read zero. A VRAM sample every
# 4 KiB at the same halt is not uniform (0x00000 and 0x01000 are 0xC1,
# 0x02000..0x03000 zero, 0x04000 onward real), which is what a MID-FRAME
# halt looks like. Halt at the end of a frame and cross-check against the
# window before naming any writer from these reads.
VRAM_READS_DISAGREE_WITH_THE_SCREEN = True

# Section 8cq. The cross-check, taken in one halt: DISPCNT, both pages,
# palette RAM and a capture of the window.
# DISPCNT IS readable over the stub where a watchpoint on it is not, and it
# confirms section 8cd's mode-4 reasoning from the hardware register itself.
DISPCNT_READ = (0x1F44, 0x1F54)                 # two halts
DISPCNT_MODE = 4
DISPCNT_FRAMES_SEEN = (0, 1)
MODE4_IS_READ_NOT_INFERRED = True
# The palette is REBUILT INSIDE each frame: all 256 entries are zero at the
# clear and carry 15 distinct halfwords at the flat loop late in the frame.
# A colour read at the start of a frame is meaningless -- and a zero palette
# is why the first cross-check scored 100% against a black window.
PALETTE_DISTINCT_AT_CLEAR = 1
PALETTE_DISTINCT_LATE = 15
PALETTE_IS_REBUILT_PER_FRAME = True
# At the late halt DISPCNT said frame 1 was displayed, and that page carried
# 0 of 2412 sampled content pixels while the page being drawn carried 965.
DISPLAYED_PAGE_CAN_READ_EMPTY = (0, 965, 2412)
# Two faults of the instrument, both measured rather than assumed.
CAPTURE_NEEDS_THE_WINDOW_RAISED = True
ALIGNMENT_MUST_SCORE_ON_CONTENT = True
# And the halt that would make these reads trustworthy is the page flip,
# which is NOT in the relocated renderer: the 32 KiB IWRAM dump holds no
# 0x04000000 literal at all, so nothing there addresses DISPCNT.
PAGE_FLIP_NOT_IN_IWRAM = True
# And section 8ck's indices are not this band's: in section 8cd's own frame
# the band carries 55, 57, 130, 135, 192..216, with 0 of 240 per sampled row
# inside 36..53. The two configurations are not reconciled.
BACKDROP_INDICES_ARE_NOT_SKY_RANGE = True
# And so the exporter's across is on the wrong footing, the same shape of
# error section 8bg found on the vertical. wall_uv applies the VERTICAL's
# unit, 2^15 a step, to an axis that does not use it: on edge 707, +0x40
# is 576 and page 150 has 512 positions, so it lays 4.5 passes where the
# wall spans 303 of 512 positions, which is 0.592. Out by about 7.6.
# LEFT STANDING, not patched: one wall is not a law, and a constant
# fitted to a single measurement is what section 8bo had to undo.
WALL_U_EXPORTER_PASSES = 4.5
WALL_U_MEASURED_PASSES = 303 / 512
WALL_U_EXPORTER_RATIO = 7.6
# ~~WALL_U_NOT_PATCHED = True~~ -- section 8br took the second and third
# points and patched it. Forcing edge 707's +0x40 and counting the
# positions its face spans, over the 21 interior gaps:
WALL_U_NOT_PATCHED = False
WALL_U_FORCED_SPANS = ((576, 284), (288, 142), (144, 71))
WALL_U_SPAN_SPREAD = (284, 303)
WALL_U_SHIFT_BIAS_REFUTED = 1
# Exactly linear -- the ratios are 2.0000, 2.0000 and 4.0000 to four
# places and the constant is 0.4931 positions per unit at all three. A
# bias of 4 predicts 288 positions at u = 576, inside the spread the
# face gives (284 over the interior gaps, 303 over the whole of it); the
# old bias of 1 predicts 2304. The error was exactly EIGHT.
# The FORM is still untested: the shift tracks log2 of the page's
# position count, and every point here is page 150, so whether the bias
# belongs to that log2 or is a fixed shift of 5 needs a page of another
# shape on the same wall -- the swap of section 8ai, measured this way.
WALL_U_FORM_UNTESTED = True
WALL_LABELS_COLLIDE = True
WALL_LIVE_PALETTE_MATCHES = ((0, 0), (1, 0), (2, 0), (3, 3), (4, 0))
WALL_LIVE_PALETTE_IS_COMPOSED = True
# Section 8bl sidesteps the palette rather than calibrating it: a BIT
# PLANE uses only two indices whose colours this project has used all
# along, so three of them on the LINE index -- bits 0, 1 and 2 -- give
# table[position] mod 8 per column with no colour ambiguity. As (bit,
# columns, columns not uniform, the pattern across the face):
WALL_LINE_BITS = (
    (0, 24, 0, "100110111110011011001010"),
    (1, 24, 0, "110010000001010000000100"),
    (2, 24, 0, "111011001010001001111000"))
# Twenty-four uniform columns out of twenty-four in ALL THREE, and by a
# marking on the line axis rather than a labelling, so section 8bk's
# result no longer depends on the palette at all. Had the marking landed
# on the texel axis every column would alternate down its height.
WALL_LINE_BITS_ALL_UNIFORM = True
WALL_TABLE_MOD_8 = (7, 6, 4, 1, 7, 4, 1, 1, 5, 1, 5, 2,
                    0, 3, 5, 0, 1, 5, 4, 4, 5, 2, 1, 0)
# But the values CANNOT be placed in the ROM's table. No consecutive
# stretch matches, and no strided one either: over all 512 starts against
# 128 strides the best agreement is 9 of 24, while 2,000 random
# start/stride pairs average 3.05 and reach 8. The stride search was the
# right test because the table's values mod 8 are perfectly uniform, 64
# of each, so a wrong alignment could never show in their distribution.
WALL_TABLE_BEST_STRIDE_MATCH = (9, 24, 88, -38)
WALL_TABLE_CHANCE = (3.05, 8)
WALL_TABLE_MOD_8_IS_UNIFORM = 64
# That is a statement about the SAMPLING, not the table: the positions
# the columns take do not advance by a constant amount, which is what the
# renderer should do -- the horizontal coordinate is interpolated with
# its own step and a span's two screen columns come from TWO separate
# indices, sp+0x78 and sp+0x7c, built at 0x08149414 to 0x0814944C.
WALL_COLUMN_POSITIONS_ARE_NOT_STRIDED = True
WALL_COLUMN_INDEX_SITES = (0x149414, 0x14944C)
# Section 8bm pinned them, by making the TABLE answer a different
# question: set every entry to one of two line numbers by a bit of its
# OWN index, fill those two lines with the two known palette indices, and
# a column's colour IS that bit of the position it samples. Six captures,
# bits 0 to 5, all 24 of 24 uniform and 0 off-palette.
WALL_POSITION_BITS = ("011001011110100101001101",
                      "001101100001101110000011",
                      "000100101010110111111111",
                      "010110110011000111111111",
                      "001101101001010010101010",
                      "000011100111001110011001")
WALL_COLUMN_POSITIONS = (0, 9, 19, 30, 40, 51, 62, 9, 21, 33, 45, 58,
                         7, 20, 34, 47, 62, 13, 28, 44, 61, 13, 30, 47)
# Every step is far below 64, so the steps are EXACT rather than modular
# -- and they rise monotonically from 9 to 17 across the face. That is
# the perspective, measured, and exactly why no constant stride could
# ever have matched. The wall spans 303 of the page's 512 positions.
WALL_COLUMN_STEPS = (9, 10, 11, 10, 11, 11, 11, 12, 12, 12, 13, 13,
                     13, 14, 13, 15, 15, 15, 16, 17, 16, 17, 17)
WALL_COLUMN_STEPS_RISE = (9, 17)
WALL_FACE_SPANS = 303
# Accumulating those exact steps and testing section 8bl's values against
# the ROM's table at every start: 24 OF 24 AGREE, at p0 = 64, 192, 320
# and 448 -- four starts 128 apart, the triangle's own period -- and 448
# mod 64 is 0, the first column's independently measured position. By
# chance a start agrees on three of twenty-four; 24 of 24 has
# probability 8**-24 per start, about 1e-19 over all 512.
WALL_TABLE_ANCHORS = (64, 192, 320, 448)
WALL_TABLE_MATCH = (24, 24)
WALL_TABLE_LINES_ON_THE_FACE = (
    63, 54, 44, 33, 23, 12, 1, 9, 21, 33, 45, 58,
    56, 43, 29, 16, 1, 13, 28, 44, 61, 50, 33, 16)
# Down, up, down, up, down: FOUR reversals across one wall, the triangle
# read value by value from the screen. Section 8bl's withdrawn claim is
# restored now that the abscissa is measured instead of assumed.
WALL_FACE_REVERSALS = 4
WALL_REVERSAL_NOT_CLAIMABLE = False
WALL_CHAIN_IS_CLOSED = True
# ~~and the direction reverses, so the triangle is confirmed~~ -- NOT
# claimable: at mod 8 a step of +5 cannot be told from -3, so the signs
# cannot be read while the position steps are unknown. (Section 8bm
# pinned the positions and set the flag below to False.)
# For completeness: after the walk, a second loop copies each record's
# +0x00 and +0x04 into the PREVIOUS record's +0x02 and +0x06, so every
# record carries its own projected point and its neighbour's -- the ring
# the corner records of section 8ao form, built here for the edges.
WALL_PROJECTED_RING = (0x1498A0, 0x1498D4)
WALL_PROJECTED_RING_FIELDS = ((0x00, 0x02), (0x04, 0x06))
# The gap is therefore one register wide, and 13/8 sits inside that
# bracket at all three heights -- the number this chase began with.
WALL_V_THIRTEEN_EIGHTHS = 1.625
# Bounded negative: the edge setup adds the SAME bias to all four
# coordinate fields, so the structure's +0x1C is the record's +0x18 plus
# r0, and a bias near -18,750 would have explained everything. NOPing
# the vertical's add changes the bands not at all.
WALL_V_BIAS_SITES = (0x14A418, 0x14A424, 0x14A430, 0x14A43C)
WALL_V_BIAS_NOPED = ((4, 14), (5, 7))
WALL_V_BIAS_IS_NOT_THE_GAP = True
# What that WOULD make the law, if the vertical ran in the same units: a
# coordinate of (base + V) << 7 read as a texel every 2^15 costs 256 of
# the field per texel. The measurement says 205 to 212. So the gap is no
# longer 13/8 but about 1.21, and it is still open.
WALL_V_PER_TEXEL_IF_THE_SHIFT_IS_ALL = 256
# Index 0 names no texture on all three fields: no floor page, open sky,
# no wall.
NO_TEXTURE = 0
# Two edges count as one flat face when their directions agree this
# closely: a normalised dot product of 0.999 is about two and a half
# degrees apart.
COLLINEAR = 0.999
# How much the choice of threshold matters, over the four decoded scenes:
# degrees of slack against the number of consecutive same-page pairs that
# pass. 50 times the angle moves the count by half, so the reading does not
# hinge on where the line is drawn. The tightest is a floor on how many
# pairs really are one flat face.
COLLINEAR_SENSITIVITY = ((0.1, 94), (1.0, 128), (2.563, 133), (5.0, 142))
# Section 8ae's attempt, and section 8ag's correction of it. The attract
# frame's building is painted from page 150: a flat fill of that page's
# declared extent changes 1,534 pixels in the box below. "And nothing
# else" was wrong twice over -- the extent overlaps nine other pages'
# bytes (section 8ah), and the box holds several walls, one in front of
# another. Section
# 8ae then read a ramp on that page as varying ACROSS the face and never
# up it, called the object a hardware sprite and gave up. Both halves of
# that were wrong. The page is named by 42 wall edges and by no sector and
# no item -- scene 2's item pictures live at 0x1E25F8..0x1F2138, nowhere
# near this page -- the marked region has a sloping roofline and a
# diagonal base, which a sprite's box cannot have, and the ramp that
# "varied across only" was simply too coarse: its bit flipped every 256
# texel rows where the face crosses 8 rows per pixel over 14 pixels.
WALL_RAMP_PAGE = 150
WALL_RAMP_PAGE_AT = 0x5C2560
WALL_RAMP_PIXELS = 1534
WALL_RAMP_BOX = (164, 24, 237, 59)
# Withdrawn by section 8ag: both readings below were artefacts of the bit
# chosen, not properties of the wall.
WALL_RAMP_VARIED_ACROSS_ONLY = False
WALL_RAMP_WAS_CALLED_A_SPRITE = False
WALL_RAMP_SETTLED_THE_PASS = True
# What a ramp bit has to be worth to see the vertical at all: the half
# period in texel rows must be under the rows the face crosses. Bits 4 and
# 5 show it, bit 8 cannot.
WALL_RAMP_BITS_THAT_SHOW_IT = (4, 5)
WALL_RAMP_BIT_THAT_HID_IT = 8

# Offsets that moved nothing on screen when overwritten in every record, at
# three different moments of the attract race. Bounded negative, not proof
# that nothing ever reads them.
INERT_BYTES = ((0x1C, 4), (0x3C, 4), (0x42, 2))
# One storey. Every ceiling height in the five scenes is a multiple of this,
# and 4 x 224 = 896 is what most sectors stand at.
STOREY = 224


def scene_pointers(rom: bytes) -> list[dict]:
    """Each scene's sector table and boundary block, with the sizes implied.

    The blocks of all five scenes lie back to back, so a block ends where the
    next one begins; the last pair is bounded by the first address past them
    that no scene points into.
    """
    t = SCENE_TABLE
    out = []
    for i in range(t["count"]):
        base = t["start"] + i * t["record_size"]
        poly = struct.unpack_from("<I", rom, base + t["polygons_at"])[0] - 0x08000000
        vert = struct.unpack_from("<I", rom, base + t["vertices_at"])[0] - 0x08000000
        out.append({"scene": i, "polygons_at": poly, "vertices_at": vert})
    edges = sorted({e[k] for e in out for k in ("polygons_at", "vertices_at")})
    for e in out:
        after = [x for x in edges if x > e["polygons_at"]]
        e["polygon_count"] = (after[0] - e["polygons_at"]) // POLYGON_SIZE if after else 0
    return out


def polygon(rom: bytes, scene: dict, k: int) -> dict:
    """One sector: where its boundary starts, how many corners, where it sits."""
    o = scene["polygons_at"] + k * POLYGON_SIZE
    return {
        "index": k,
        "first_vertex": struct.unpack_from("<H", rom, o)[0],
        "vertex_count": struct.unpack_from("<H", rom, o + 2)[0],
        # Two indices into the 194-entry texture directory at 0x65A584: the
        # floor's at +0x08 and the ceiling's at +0x04, where 0 means open sky.
        # Setting +0x04 to three different pages moves nothing in the frame
        # except the top fifth of the viewport, which is where a surface
        # overhead lands.
        "floor_texture": struct.unpack_from("<H", rom, o + 0x08)[0],
        "ceiling_texture": struct.unpack_from("<H", rom, o + 0x04)[0],
        # The sector drawn right after this one, over it: its signs, its islands (src/game/render_box.c).
        "across": struct.unpack_from("<H", rom, o + 0x06)[0],
        # kept under the old name so nothing that read it breaks
        "second_texture": struct.unpack_from("<H", rom, o + 0x04)[0],
        "self_index": struct.unpack_from("<H", rom, o + 0x0E)[0],
        # Bit 3: a chain of other sectors is drawn for this one, and its own
        # faces never are (src/game/render_box.c).
        "flags": rom[o + 0x12],
        "matrix_q12": [struct.unpack_from("<h", rom, o + 0x14 + 2 * i)[0] for i in range(6)],
        "y": struct.unpack_from("<h", rom, o + 0x26)[0],
        "x": struct.unpack_from("<i", rom, o + 0x28)[0],
        "z": struct.unpack_from("<i", rom, o + 0x2C)[0],
    }


def vertex(rom: bytes, scene: dict, i: int) -> tuple[int, int]:
    """The start point of boundary edge *i*: world x and z."""
    o = scene["vertices_at"] + i * VERTEX_SIZE
    return struct.unpack_from("<i", rom, o)[0], struct.unpack_from("<i", rom, o + 4)[0]


def edge(rom: bytes, scene: dict, i: int) -> dict:
    """One boundary edge, with every field this project has named.

    The unnamed ones are kept under their offsets rather than dropped, so the
    manifest records what is still open instead of hiding it.
    """
    o = scene["vertices_at"] + i * VERTEX_SIZE
    r = rom[o:o + VERTEX_SIZE]
    return {
        "index": i,
        "x": struct.unpack_from("<i", r, 0x00)[0],
        "z": struct.unpack_from("<i", r, 0x04)[0],
        # The wall's vertical span at THIS corner -- top first, bottom second,
        # in the world's downward y. ~~At the far end~~: section 8l saw each
        # pair hold one end and named the ends the wrong way round;
        # Render_ViewSectorPoints puts +0x08 and +0x0A at the point itself.
        "wall_span": list(struct.unpack_from("<2h", r, 0x08)),
        # The same at the NEXT corner. Equal to +0x08 on 92.3% of walls, which
        # is why it looked like a copy; the 7.7% that differ are the sloped
        # ones. It is not the neighbour's span -- section 8l corrects 8f.
        "wall_span_next": list(struct.unpack_from("<2h", r, 0x0C)),
        "floor": struct.unpack_from("<h", r, 0x38)[0],
        # The sector's ceiling: constant around a ring on 93-97%, above the
        # floor on 98-100%, one of a short list of multiples of 224. Nothing on
        # screen shows it drawn; see section 8e of the model spec.
        "ceiling": struct.unpack_from("<h", r, 0x3A)[0],
        "u": struct.unpack_from("<i", r, 0x20)[0],
        "v": struct.unpack_from("<i", r, 0x24)[0],
        "neighbour": struct.unpack_from("<H", r, 0x30)[0],
        "neighbour_again": struct.unpack_from("<H", r, 0x32)[0],
        "normal_q12": list(struct.unpack_from("<2h", r, 0x34)),
        # The wall's texture: an index into the same directory the floor uses,
        # and 0 for no wall at all. Setting every edge to 0 in the running game
        # takes every building away; setting them all to one page clads the
        # whole city in that facade.
        "wall_texture": struct.unpack_from("<H", r, 0x2C)[0],
        # How much of the wall's page runs UP the wall. Zero it in the running
        # game and the wall keeps its variation across but loses all of it
        # upward; double it and the bands up the wall double with it. Forced to
        # one value on all 1,519 records of scene 2, with one page on every
        # wall, two identified walls whose stated heights differ threefold wear
        # the SAME amount of texture to 1.4% -- so the amount belongs to this
        # field, not to the wall. The unit is not decoded. Model spec 8k.
        "wall_v_scale": struct.unpack_from("<i", r, 0x18)[0],
        # The far end of what wall_v_scale starts. The edge stepper at IWRAM
        # 0x03001270 subtracts one from the other, so they are the two ends of
        # one interpolated quantity -- but behind bit 7 of +0x2E, which is set
        # on 9 of the cartridge's 6,722 edges. Forced to twice its twin it
        # shears nothing, so it is read and unreachable. Model spec 8o.
        "wall_v_scale_far": struct.unpack_from("<i", r, 0x1C)[0],
        # The same ACROSS the wall, proven the same two ways in the other
        # direction. Its unit IS read out of the code: the span is this value
        # shifted left by log2 of the page's height minus one (model spec 8n),
        # so it is relative to the page's size. The vertical one is not.
        "wall_u_scale": struct.unpack_from("<h", r, 0x40)[0],
        # Where the wall's picture starts: its column, and its rows in 128ths
        # at the top of this corner and of the next. 3,981 and 4,130 of the
        # 4,184 walls start at zero.
        "wall_u_start": struct.unpack_from("<H", r, 0x28)[0],
        "wall_v_start": list(struct.unpack_from("<2i", r, 0x10)),
        # +0x2F bit 1, which bit 2 always mirrors, is never set on a solid edge,
        # and a portal without it always names a wall. Read as: this portal is
        # open, so nothing stands on it.
        "open_portal": bool(r[0x2F] >> 1 & 1),
        "flags": r[0x2F],
        "edge_kind": r[0x2E],
        # 0xFFFF on all but twenty edges of the five scenes, which carry 0..19
        # in order and sit in two clusters of adjoining sectors in scene 0.
        "reference": struct.unpack_from("<H", r, 0x2A)[0],
        "undecoded": {f"+0x{k:02X}": f"0x{struct.unpack_from('<I', r, k)[0]:08X}"
                      for k in (0x10, 0x14, 0x28)},
    }


def is_drawn(e: dict) -> bool:
    """Whether the game draws a wall on this edge (src/game/render_walls.c).

    ~~A wall stands where the index at `+0x2C` is non-zero.~~ 681 of the 4,184
    edges that name a page have bit 0 of `+0x2E`, and the renderer passes over
    them: they are openings (batch 705). An edge that moves takes its flags
    from here when the track is loaded (Track_CopyFlags), and nothing clears
    the bit of the only one that has it.
    """
    return e["wall_texture"] != NO_TEXTURE and not e.get("edge_kind", 0) & WALL_SOLID


def read_scene(rom: bytes, scene: dict) -> list[dict]:
    """Every sector of a scene, with the boundary edges it indexes."""
    out = []
    for k in range(scene["polygon_count"]):
        p = polygon(rom, scene, k)
        if p["self_index"] != k or not 3 <= p["vertex_count"] <= 64:
            p["suspect"] = True
            out.append(p)
            continue
        p["points"] = [vertex(rom, scene, p["first_vertex"] + j)
                       for j in range(p["vertex_count"])]
        p["edges"] = [edge(rom, scene, p["first_vertex"] + j)
                      for j in range(p["vertex_count"])]
        out.append(p)
    return out


def cumulative_holds(polys: list[dict]) -> bool:
    """first[k] + count[k] == first[k+1], the invariant that pins the pairing."""
    return all(polys[k]["first_vertex"] + polys[k]["vertex_count"]
               == polys[k + 1]["first_vertex"] for k in range(len(polys) - 1))


def normal_agreement(polys: list[dict], tolerance: float = 0.999) -> tuple[int, int]:
    """How many edges carry the direction to the next corner, rotated clockwise.

    Returns (agreeing, tested). Degenerate edges -- the two corners at the same
    point -- have no direction and are not counted either way.
    """
    hit = tested = 0
    for p in polys:
        es = p.get("edges")
        if not es:
            continue
        for j, e in enumerate(es):
            f = es[(j + 1) % len(es)]
            dx, dz = f["x"] - e["x"], f["z"] - e["z"]
            length = math.hypot(dx, dz)
            nx, nz = e["normal_q12"]
            mag = math.hypot(nx, nz)
            if not length or not mag:
                continue
            tested += 1
            # Clockwise in (x, z): (dx, dz) -> (dz, -dx).
            if (dz / length * nx - dx / length * nz) / mag >= tolerance:
                hit += 1
    return hit, tested


def neighbours_agree(polys: list[dict]) -> tuple[int, int]:
    """How many named neighbours really carry the same edge, by coordinates.

    This is what makes the field a portal rather than a number that happens to
    be in range: the sector it names has to own that very edge.
    """
    hit = tested = 0
    for p in polys:
        es = p.get("edges")
        if not es:
            continue
        for j, e in enumerate(es):
            q = e["neighbour"]
            if q == NO_NEIGHBOUR or q >= len(polys) or not polys[q].get("edges"):
                continue
            tested += 1
            f = es[(j + 1) % len(es)]
            want = {(e["x"], e["z"]), (f["x"], f["z"])}
            other = polys[q]["edges"]
            hit += any({(other[i]["x"], other[i]["z"]),
                        (other[(i + 1) % len(other)]["x"],
                         other[(i + 1) % len(other)]["z"])} == want
                       for i in range(len(other)))
    return hit, tested


class _Canvas:
    """A small plotter, so the three maps share one projection and one line."""

    def __init__(self, points, size):
        self.size = size
        x0, x1 = min(q[0] for q in points), max(q[0] for q in points)
        z0, z1 = min(q[1] for q in points), max(q[1] for q in points)
        self.bounds = (x0, x1, z0, z1)
        self.scale = min((size - 20) / max(1, x1 - x0), (size - 20) / max(1, z1 - z0))
        self.buf = bytearray(b"\x0d\x0d\x11\xff" * (size * size))

    def at(self, q):
        x0, _, z0, _ = self.bounds
        return int((q[0] - x0) * self.scale) + 10, int((q[1] - z0) * self.scale) + 10

    def line(self, a, b, colour):
        ax, ay = self.at(a)
        bx, by = self.at(b)
        steps = max(abs(bx - ax), abs(by - ay), 1)
        for t in range(steps + 1):
            px, py = ax + (bx - ax) * t // steps, ay + (by - ay) * t // steps
            if 0 <= px < self.size and 0 <= py < self.size:
                i = (py * self.size + px) * 4
                self.buf[i:i + 4] = bytes(colour) + b"\xff"

    def fill(self, poly, colour):
        """Scanline fill, so a sector can be shown as a surface and not a ring."""
        pts = [self.at(q) for q in poly]
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.size - 1, max(ys)) + 1):
            crossings = []
            for k in range(len(pts)):
                x0, y0 = pts[k]
                x1, y1 = pts[(k + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    crossings.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            crossings.sort()
            for k in range(0, len(crossings) - 1, 2):
                for x in range(max(0, int(crossings[k])),
                               min(self.size - 1, int(crossings[k + 1])) + 1):
                    i = (y * self.size + x) * 4
                    self.buf[i:i + 4] = bytes(colour) + b"\xff"

    def write(self, path):
        write_rgba_png(str(path), self.size, self.size, bytes(self.buf))


def draw_map(polys: list[dict], path: Path, size: int = MAP_SIZE) -> dict:
    """The plain map: every boundary, one colour per sector."""
    pts = [q for p in polys for q in p.get("points", [])]
    if not pts:
        return {}
    c = _Canvas(pts, size)
    for n, p in enumerate(polys):
        pts_p = p.get("points")
        if not pts_p:
            continue
        colour = (90 + (n * 37) % 160, 200 - (n * 53) % 120, 120 + (n * 91) % 130)
        for j in range(len(pts_p)):
            c.line(pts_p[j], pts_p[(j + 1) % len(pts_p)], colour)
    c.write(path)
    x0, x1, z0, z1 = c.bounds
    return {"file": path.name, "x_range": [x0, x1], "z_range": [z0, z1]}


def draw_sectors(polys: list[dict], path: Path, size: int = MAP_SIZE) -> dict:
    """Solid edges white, portals blue -- the picture that shows the model.

    Portals are drawn first so that a solid edge is never hidden under one.
    """
    pts = [q for p in polys for q in p.get("points", [])]
    if not pts:
        return {}
    c = _Canvas(pts, size)
    solid = portal = opened = 0
    for want_solid in (False, True):
        for p in polys:
            es = p.get("edges")
            if not es:
                continue
            for j, e in enumerate(es):
                f = es[(j + 1) % len(es)]
                is_solid = e["neighbour"] == NO_NEIGHBOUR
                if is_solid != want_solid:
                    continue
                if want_solid:
                    solid += 1
                else:
                    portal += 1
                    if e["open_portal"]:
                        opened += 1
                if is_solid:
                    colour = (240, 240, 235)
                elif e["open_portal"]:
                    colour = (70, 190, 110)
                else:
                    colour = (40, 70, 130)
                c.line((e["x"], e["z"]), (f["x"], f["z"]), colour)
    c.write(path)
    return {"file": path.name, "solid_edges": solid, "portal_edges": portal,
            "open_portals": opened,
            "legend": "white: no neighbour (a solid wall); green: a portal the "
                      "+0x2F open bit marks; blue: a portal without it, which "
                      "always carries a wall"}


def draw_floor(polys: list[dict], path: Path, size: int = MAP_SIZE) -> dict:
    """Every boundary coloured by the floor height at its start corner."""
    pts = [q for p in polys for q in p.get("points", [])]
    if not pts:
        return {}
    heights = [e["floor"] for p in polys for e in p.get("edges", [])]
    if not heights:
        return {}
    lo, hi = min(heights), max(heights)
    c = _Canvas(pts, size)
    for p in polys:
        es = p.get("edges")
        if not es:
            continue
        for j, e in enumerate(es):
            f = es[(j + 1) % len(es)]
            t = (e["floor"] - lo) / max(1, hi - lo)
            c.line((e["x"], e["z"]), (f["x"], f["z"]),
                   (int(40 + 215 * t), int(220 - 170 * t), int(255 - 120 * t)))
    c.write(path)
    return {"file": path.name, "floor_range": [lo, hi], "distinct_floors": len(set(heights)),
            "legend": f"blue {lo} to orange {hi}, in the heights' own units"}


def ceiling_texture_census(polys: list[dict]) -> dict:
    """How many sectors roof themselves, and with what.

    0 is open sky, and most of the city is open: the ceiling surface exists in
    the renderer but is almost never in shot.
    """
    named = [p["ceiling_texture"] for p in polys if p.get("edges")]
    roofed = [t for t in named if t]
    pages = {}
    for t in roofed:
        pages[t] = pages.get(t, 0) + 1
    return {"sectors": len(named), "with_a_ceiling": len(roofed),
            "open_sky": len(named) - len(roofed),
            "pages": dict(sorted(pages.items(), key=lambda kv: -kv[1]))}


def ceiling_census(polys: list[dict]) -> dict:
    """What the +0x3A height looks like: per sector, above the floor, quantised.

    A sector world's ceiling should be flat within the sector and step across a
    portal. These are the figures that say whether this field is one.
    """
    flat = tested = 0
    above = corners = quantised = 0
    headroom = []
    for p in polys:
        es = p.get("edges")
        if not es:
            continue
        tested += 1
        flat += len({e["ceiling"] for e in es}) == 1
        for e in es:
            corners += 1
            above += e["ceiling"] < e["floor"]
            quantised += e["ceiling"] % STOREY == 0
        headroom.append(min(e["ceiling"] for e in es) - max(e["floor"] for e in es))
    headroom.sort()
    return {"sectors": tested,
            "flat_within_the_sector": [flat, tested],
            "above_the_floor": [above, corners],
            "a_multiple_of_one_storey": [quantised, corners],
            "headroom_median": headroom[len(headroom) // 2] if headroom else None,
            "headroom_range": [headroom[0], headroom[-1]] if headroom else None}


NO_REFERENCE = 0xFFFF


def flag_census(polys: list[dict]) -> dict:
    """The two-sided figures that make +0x2F bit 1 an open-portal flag.

    A flag earns its name from both directions at once: it is never set where
    it should not be, and where it is clear the thing it suppresses is always
    there.
    """
    set_total = set_solid = 0
    portal_total = portal_clear = clear_with_wall = 0
    kinds = {}
    refs = []
    for p in polys:
        for e in p.get("edges", []):
            kinds[e["edge_kind"]] = kinds.get(e["edge_kind"], 0) + 1
            if e["reference"] != NO_REFERENCE:
                refs.append(e["reference"])
            if e["open_portal"]:
                set_total += 1
                set_solid += e["neighbour"] == NO_NEIGHBOUR
            if e["neighbour"] != NO_NEIGHBOUR:
                portal_total += 1
                if not e["open_portal"]:
                    portal_clear += 1
                    clear_with_wall += e["wall_texture"] != 0
    return {"open_bit_set": set_total,
            "of_those_solid": set_solid,
            "portals": portal_total,
            "portals_without_the_bit": portal_clear,
            "of_those_carrying_a_wall": clear_with_wall,
            "edge_kinds": dict(sorted(kinds.items(), key=lambda kv: -kv[1])),
            "references": sorted(refs)}


def wall_census(polys: list[dict]) -> dict:
    """How many edges carry a wall, split by whether they are solid or a portal.

    The rule the game showed is not "solid edges carry walls": it is +0x2C.
    An edge with no neighbour and +0x2C == 0 draws nothing, and a portal edge
    with a page draws something -- the step between two floors.
    """
    solid_wall = solid_bare = portal_wall = portal_bare = 0
    pages = {}
    for p in polys:
        for e in p.get("edges", []):
            wall = e["wall_texture"] != 0
            if wall:
                pages[e["wall_texture"]] = pages.get(e["wall_texture"], 0) + 1
            if e["neighbour"] == NO_NEIGHBOUR:
                solid_wall += wall
                solid_bare += not wall
            else:
                portal_wall += wall
                portal_bare += not wall
    return {"solid_edges_with_a_wall": solid_wall,
            "solid_edges_with_none": solid_bare,
            "portal_edges_with_a_wall": portal_wall,
            "portal_edges_with_none": portal_bare,
            "pages_named": dict(sorted(pages.items(), key=lambda kv: -kv[1])[:12])}


def wedge_census(polys: list[dict]) -> dict:
    """How many walls are rectangles, and how the rest are sloped.

    A wall's two ends are `wall_span` (+0x08) and `wall_span_next` (+0x0C).
    Most are equal -- a rectangle -- and the rest slope at the top, at the
    bottom, or both. The figures are what a reconstruction has to reproduce,
    and they are also why +0x0C looked like a redundant copy for so long.
    """
    equal = top = bottom = both = walls = 0
    for p in polys:
        for e in p.get("edges", []):
            if not e["wall_texture"]:
                continue
            walls += 1
            here, far = e["wall_span"], e["wall_span_next"]
            if here == far:
                equal += 1
            elif here[0] != far[0] and here[1] != far[1]:
                both += 1
            elif here[0] != far[0]:
                top += 1
            else:
                bottom += 1
    return {"walls": walls, "both_ends_equal": equal, "sloped_top": top,
            "sloped_bottom": bottom, "sloped_at_both": both,
            "note": "+0x08 is this corner's span and +0x0C the next corner's, "
                    "as Render_ViewSectorPoints reads them; model spec 8l saw "
                    "the two ends and named them the wrong way round"}


def wall_uv_census(rom: bytes, polys: list[dict]) -> dict:
    """What the two wall texture-coordinate fields hold.

    Both are reported as shapes, not laws. The axis each one drives is proven
    in the running game (model spec section 8k); the unit neither of them uses
    is decoded, and the arithmetic below is kept because it is what a later
    reading has to account for -- not because it supports one.

    `texel_products_are_whole` is the one arithmetic regularity: the field
    times the page's height (or width) over 16384 lands on a texel. It is near
    enough to free, since the values are multiples of large powers of two, so
    it is recorded and not called evidence.
    """
    vertical = horizontal = far_same = 0
    v_whole = u_whole = 0
    v_modal = u_modal = 0
    spans: dict[int, int] = {}
    scales: dict[int, int] = {}
    for p in polys:
        for e in p.get("edges", []):
            page = e["wall_texture"]
            if not page or page >= DIRECTORY_COUNT:
                continue
            entry = extract_world_textures.texture(rom, DIRECTORY, page)
            height, width = entry["height"], entry["width"]
            v = e["wall_v_scale"]
            u = abs(e["wall_u_scale"])
            if v and height:
                vertical += 1
                far_same += e["wall_v_scale_far"] == v
                spans[v] = spans.get(v, 0) + 1
                texels = v * height / (REPEAT + 1)
                v_whole += abs(texels - round(texels)) < 1e-6
                v_modal += v == MODAL_V_SCALE
            if u and width:
                horizontal += 1
                scales[u] = scales.get(u, 0) + 1
                texels = u * width * MODAL_V_SCALE / MODAL_U_SCALE / (REPEAT + 1)
                u_whole += abs(texels - round(texels)) < 1e-6
                u_modal += u == MODAL_U_SCALE
    return {"walls_with_a_vertical_scale": vertical,
            "far_end_equals_the_near_end": [far_same, vertical],
            "walls_with_a_horizontal_scale": horizontal,
            "vertical_texel_product_is_whole": [v_whole, vertical],
            "horizontal_texel_product_is_whole": [u_whole, horizontal],
            "vertical_is_the_modal_value": [v_modal, vertical],
            "horizontal_is_the_modal_value": [u_modal, horizontal],
            "modal_values": {"wall_v_scale": MODAL_V_SCALE, "wall_u_scale": MODAL_U_SCALE},
            "vertical_values_seen": dict(sorted(spans.items(), key=lambda kv: -kv[1])[:8]),
            "horizontal_values_seen": dict(sorted(scales.items(), key=lambda kv: -kv[1])[:8]),
            "note": "each field sets an amount of texture that belongs to the "
                    "field and not to the wall, proven on two identified walls. "
                    "The horizontal unit is read out of the code -- the value "
                    "shifted by log2 of the page's height minus one (8n); the "
                    "vertical one is measured, about 200 per texel (8o)"}


def wall_uv_laid(polys: list[dict], pages: dict) -> dict:
    """What the two laws give once every wall is laid out.

    The vertical was the open question, so both candidates are scored on
    the same walls: the measured pass and the refuted 16384. The score is
    deliberately weak and is reported as such -- a value that is a power of
    two lands on a quarter of 16384 for free, so the count favours it by
    construction and cannot be read as evidence on its own. Section 8ag
    settled it elsewhere, on a named wall, and the counts are kept because
    they show how little a share like this was ever worth.
    """
    across, up, total, powers = [], [], 0, 0
    quarter_measured = quarter_withdrawn = 0
    for p in polys:
        for e in p.get("edges", []):
            tex = e["wall_texture"]
            if tex == NO_TEXTURE or tex not in pages:
                continue
            a, u = wall_uv(pages[tex], e)
            across.append(a)
            up.append(u)
            total += 1
            v = e["wall_v_scale"]
            powers += v > 0 and not (v & (v - 1))
            for pass_, bucket in ((WALL_V_PER_PASS, "m"),
                                  (WALL_V_REFUTED_PASSES[0], "w")):
                q = v / pass_ * 4
                if abs(q - round(q)) < 1e-9:
                    if bucket == "m":
                        quarter_measured += 1
                    else:
                        quarter_withdrawn += 1
    if not total:
        return {}
    across.sort()
    up.sort()
    return {"walls_laid": total,
            "across_in_passes": {"median": round(across[total // 2], 4),
                                 "min": round(across[0], 4),
                                 "max": round(across[-1], 4)},
            "up_in_passes": {"median": round(up[total // 2], 4),
                             "min": round(up[0], 4),
                             "max": round(up[-1], 4)},
            "vertical_field_is_a_power_of_two": [powers, total],
            "quarter_pass_under_the_measured": [quarter_measured, total],
            "quarter_pass_under_the_refuted": [quarter_withdrawn, total],
            "note": "the second score beats the first, and that is not "
                    "evidence: a power of two lands on a quarter of 16384 "
                    "for free. A ramp on a wall named in the game refuted "
                    "16384 by a factor of 13.7 and the older 25900 by 8.7, "
                    "so this pair of counts is kept only to show what a "
                    "share like it was worth"}


def wall_run_census(polys: list[dict]) -> dict:
    """Is a building's face one wall, or several?

    Asked because a reader looking at the marked frames said the walls
    looked like several polygons with orientations and coordinates of their
    own. The sector graph agrees, and says more precisely what kind of
    several: a run of consecutive edges carrying a wall is usually a
    POLYLINE AROUND a building, each edge a facet facing its own way, and
    only rarely one flat face chopped into collinear pieces.

    That matters for the export twice over. A facet deserves its own quad
    and its own coordinates, which is what it gets. A collinear pair does
    not -- restarting u on the second one puts a seam down the middle of a
    flat face -- and those are counted here so the seam has a size.
    """
    runs: dict[int, int] = {}
    with_page = shared = collinear = 0
    for p in polys:
        es = p.get("edges") or []
        if len(es) < 3:
            continue
        run = 0
        for i, e in enumerate(es):
            if e["wall_texture"] == NO_TEXTURE:
                if run:
                    runs[run] = runs.get(run, 0) + 1
                run = 0
                continue
            run += 1
            with_page += 1
            nxt = es[(i + 1) % len(es)]
            if nxt["wall_texture"] != e["wall_texture"]:
                continue
            shared += 1
            after = es[(i + 2) % len(es)]
            ax, az = nxt["x"] - e["x"], nxt["z"] - e["z"]
            bx, bz = after["x"] - nxt["x"], after["z"] - nxt["z"]
            la = math.hypot(ax, az)
            lb = math.hypot(bx, bz)
            if la and lb and (ax * bx + az * bz) / (la * lb) > COLLINEAR:
                collinear += 1
        if run:
            runs[run] = runs.get(run, 0) + 1
    return {"edges_with_a_wall_page": with_page,
            "runs_by_length": dict(sorted(runs.items())),
            "runs_longer_than_one": sum(n for k, n in runs.items() if k > 1),
            "consecutive_pairs_sharing_a_page": shared,
            "of_those_collinear": collinear,
            "note": "a run of several is mostly a building's corners, not "
                    "one face sliced up: the pairs that share a page are "
                    "rarely collinear. So a facet per edge is the right "
                    "grain, and the seam from restarting u only falls on "
                    "the collinear pairs"}


def wall_uv(entry: dict, e: dict) -> tuple[float, float]:
    """How much page runs across a wall and up it, in page passes.

    Across: the stored +0x40 over 256, whatever the page (batch 702, read in
    the game's own source). ~~+0x40 over 1,024~~: that was fitted on the part
    of one wall a camera saw, and it laid every picture four times too wide.

    Up: +0x18 over the measured field units to ONE TEXEL, then over the
    page's rows to turn texels into passes. That form is measured, not
    assumed: the same isolated wall was given a 256x512 page, a 64x128 one
    and a 128x64 one, and crossed the same number of texels every time
    (section 8ai). A constant "field units per pass" would have had to
    change with the page and does not.

    The two axes are named explicitly, because section 8bb moved them. A page
    table entry now holds the SURFACE the renderer addresses -- `positions`
    across and `texels` up -- and taking both from one field, as this did
    while a wall page was believed to be columns of its declared height, got
    the vertical right and the horizontal wrong by a power of two the moment
    the surface replaced the declared size. The fallback keeps the old meaning
    for a bare `width`/`height` pair, where the declared `+0x0C` is both.
    """
    positions = entry.get("positions") or entry.get("width") or 0
    texels = entry.get("texels") or entry.get("height") or 0
    if not positions or not texels:
        return 0.0, 0.0
    across = abs(e["wall_u_scale"]) / WALL_LENGTH_PER_PASS
    up = e["wall_v_scale"] / WALL_V_PER_TEXEL / texels
    return across, up


def flat_triangles(corners: list[tuple[int, int]]) -> list[tuple[int, int, int]]:
    """A sector's outline cut into triangles: a fan from its first corner, or from the first that has none turned over,
    or ear by ear when there is no such corner (a side a unit out of line is enough). One without an area is left out.
    They all go round the way the sectors do, x into z's place, five nameless ones of the first scene included."""
    n = len(corners)

    def turn(a: int, b: int, c: int) -> int:
        (ax, az), (bx, bz), (cx, cz) = corners[a], corners[b], corners[c]
        return (bx - ax) * (cz - az) - (bz - az) * (cx - ax)

    way = 1 if sum(turn(0, j, j + 1) for j in range(1, n - 1)) > 0 else -1
    for start in range(n):
        fan = [(start, (start + j) % n, (start + j + 1) % n) for j in range(1, n - 1)]
        if all(turn(*one) * way >= 0 for one in fan):
            return [one[::-way] for one in fan if turn(*one)]
    left, found = list(range(n)), []
    while len(left) > 3:
        ears = [k for k in range(len(left)) if turn(left[k - 1], left[k], left[(k + 1) % len(left)]) * way >= 0
                and not any(all(turn(*edge, other) * way > 0 for edge in (
                    (left[k - 1], left[k]), (left[k], left[(k + 1) % len(left)]),
                    (left[(k + 1) % len(left)], left[k - 1])))
                    for other in left)]
        if not ears:
            raise ValueError("an outline that crosses itself")
        k = max(ears, key=lambda ear: turn(left[ear - 1], left[ear], left[(ear + 1) % len(left)]) * way)
        found.append((left[k - 1], left[k], left[(k + 1) % len(left)]))
        del left[k]
    return [one[::-way] for one in [*found, tuple(left)] if turn(*one)]


def back_to_back(polys: list[dict]) -> set[tuple[int, int]]:
    """The walls seen from both sides against which another stands, seen from behind them only, as long and as high:
    the other is what the game shows there, so they need their front only. By the sector's place in the list, and the
    side."""
    stood, double, found = [], [], set()
    for number, p in enumerate(polys):
        es = p.get("edges") or []
        for side, e in enumerate(es):
            after = es[(side + 1) % len(es)]
            size = math.dist((e["x"], e["z"]), (after["x"], after["z"]))
            if not size or not is_drawn(e) or not e["wall_texture"]:
                continue
            way = -1 if e["edge_kind"] & WALL_REVERSED else 1
            ahead = way * (after["z"] - e["z"]) / size, way * (e["x"] - after["x"]) / size
            ends = ((e["x"], e["z"], *e["wall_span"]), (after["x"], after["z"], *e["wall_span_next"]))
            (double if e.get("flags", 0) & WALL_TWO_SIDED else stood).append(((number, side), ends, ahead, size))
    for key, ends, (nx, nz), size in double:
        (ax, az, *_a), _b = ends
        for _other, others, (mx, mz), _size in stood + double:
            if nx * mx + nz * mz > -SIGN_ALONG or any(abs((x - ax) * nx + (z - az) * nz) > SIGN_LIFT
                                                      for x, z, *_heights in others):
                continue
            (first, one), (last, two) = sorted(((x - ax) * -nz + (z - az) * nx, heights) for x, z, *heights in others)
            if last - first < 1:
                continue
            covers = True
            for x, z, top, bottom in ends:
                part = (((x - ax) * -nz + (z - az) * nx) - first) / (last - first)
                high, low = (a + (b - a) * part for a, b in zip(one, two))
                covers &= -.01 <= part <= 1.01 and high <= top + 1 and low >= bottom - 1
            if covers:
                found.add(key)
                break
    return found


def painted_in_turn(polys: list[dict]) -> list[list[int]]:
    """The sectors that another is painted over, each followed by those painted over it, in order; by their places in
    the list."""
    at = {p.get("index", number): number for number, p in enumerate(polys)}
    after = {number: at[p["across"]] for number, p in enumerate(polys) if p.get("across", NO_NEIGHBOUR) in at}
    found = []
    for first in sorted(set(after) - set(after.values())):
        drawn = [first]
        while (following := after.get(drawn[-1])) is not None and following not in drawn:
            drawn.append(following)
        found.append(drawn)
    return found


def height_under(es: list[dict], x: float, z: float) -> float | None:
    """The height of a sector's floor at a place of the ground, None outside it."""
    for one in flat_triangles([(e["x"], e["z"]) for e in es]):
        (ax, az, ay), (bx, bz, by), (cx, cz, cy) = ((es[k]["x"], es[k]["z"], es[k]["floor"]) for k in one)
        whole = (bx - ax) * (cz - az) - (bz - az) * (cx - ax)
        b = ((x - ax) * (cz - az) - (z - az) * (cx - ax)) / whole
        c = ((bx - ax) * (z - az) - (bz - az) * (x - ax)) / whole
        if min(b, c, 1 - b - c) >= -.01:
            return ay + b * (by - ay) + c * (cy - ay)
    return None


def floors_raised(polys: list[dict]) -> dict[int, float]:
    """How far to raise the floor of a sector painted over another's: a start line, a kerb, level with the road, which
    a viewer that sorts by depth would show in pieces or not at all. By the sector's place in the list."""
    raised: dict[int, float] = {}
    for drawn in painted_in_turn(polys):
        for place, number in enumerate(drawn):
            es = polys[number]["edges"]
            for before in drawn[:place] if polys[number]["floor_texture"] != NO_TEXTURE else ():
                if polys[before]["floor_texture"] == NO_TEXTURE:
                    continue
                under = [height_under(polys[before]["edges"], e["x"], e["z"]) for e in es]
                near = [height - raised.get(before, 0) - e["floor"] for height, e in zip(under, es)
                        if height is not None]
                if near and -SIGN_REACH < min(near) < SIGN_LIFT:
                    raised[number] = max(raised.get(number, 0), SIGN_LIFT - min(near))
    return raised


def signs_moved(polys: list[dict]) -> dict[tuple[int, int], tuple[float, float]]:
    """How far to bring the walls of a sector drawn over another in front of the wall they hang on, x and z.

    The game paints them after that wall, so many a sign is level with it or a little behind; a viewer that sorts by
    depth would hide it. One seen from the same side, along it and less than ``SIGN_REACH`` behind is put
    ``SIGN_LIFT`` before it. By the sector's place in the list, and the side."""
    moved: dict[tuple[int, int], tuple[float, float]] = {}

    def wall(number: int, side: int) -> tuple | None:
        es = polys[number]["edges"]
        e, after = es[side], es[(side + 1) % len(es)]
        size = math.dist((e["x"], e["z"]), (after["x"], after["z"]))
        if not is_drawn(e) or not e["wall_texture"] or not wall_cuts(e) or not size:
            return None
        way = -1 if e["edge_kind"] & WALL_REVERSED else 1
        ahead = way * (after["z"] - e["z"]) / size, way * (e["x"] - after["x"]) / size
        dx, dz = moved.get((number, side), (0, 0))
        spans = e["wall_span"], e["wall_span_next"]
        return ((e["x"] + dx, e["z"] + dz), (after["x"] + dx, after["z"] + dz), ahead,
                bool(e.get("flags", 0) & WALL_TWO_SIDED), min(s[0] for s in spans), max(s[1] for s in spans))

    for drawn in painted_in_turn(polys):
        for place, number in enumerate(drawn):
            for side in range(len(polys[number]["edges"]) if place else 0):
                sign = wall(number, side)
                for before in drawn[:place] if sign else ():
                    for other in range(len(polys[before]["edges"])):
                        behind, (a, b, ahead, both, top, bottom) = wall(before, other), wall(number, side)
                        if not behind:
                            continue
                        (cx, cz), d, (nx, nz), _both, high, low = behind
                        facing = ahead[0] * nx + ahead[1] * nz
                        if (abs(facing) if both else facing) < SIGN_ALONG or bottom <= high or low <= top:
                            continue
                        along = [(x - cx) * -nz + (z - cz) * nx for x, z in (a, b, d)]
                        if min(max(along[:2]), max(0, along[2])) - max(min(along[:2]), min(0, along[2])) < 1:
                            continue
                        near = min((x - cx) * nx + (z - cz) * nz for x, z in (a, b))
                        if -SIGN_REACH < near < SIGN_LIFT:
                            (dx, dz), by = moved.get((number, side), (0, 0)), (SIGN_LIFT - near) / facing
                            moved[number, side] = dx + by * ahead[0], dz + by * ahead[1]    # square to the sign
    # Two sectors that have nothing to do with each other may also stand a low wall in a building's front: the race
    # shows the smaller, whose sector is the nearer one.
    level = defaultdict(list)
    for number, p in enumerate(polys):
        for side in range(len(p.get("edges") or [])):
            one = wall(number, side) if (number, side) not in moved else None
            if one and not one[3]:
                (ax, az), (bx, bz), (nx, nz), _both, top, bottom = one
                ends = sorted((-x * nz + z * nx for x, z in ((ax, az), (bx, bz))))
                level[round(nx, 3), round(nz, 3), round(ax * nx + az * nz)].append(
                    (abs(ends[1] - ends[0]) * (bottom - top), (number, side), ends, top, bottom, (nx, nz)))
    for walls in level.values():
        for at, (_area, key, ends, top, bottom, ahead) in enumerate(sorted(walls)):
            if any(min(ends[1], others[1]) - max(ends[0], others[0]) > 1 and min(bottom, low) - max(top, high) > 1
                   and polys[key[0]]["edges"][key[1]]["wall_texture"] !=
                   polys[other[0]]["edges"][other[1]]["wall_texture"]
                   for _wide, other, others, high, low, _way in sorted(walls)[at + 1:]):
                moved[key] = SIGN_LIFT * ahead[0], SIGN_LIFT * ahead[1]
    return moved


def wall_cuts(e: dict) -> list[float]:
    """Where a wall is cut into quads: parts of its length, from this corner to the next; none when it shows nothing.

    The game lays the picture's whole height down every column of the screen, so on a wall that narrows the rows
    draw together. Two triangles cannot: on a quad they are at most ``rows * (1 - low / high) / 4`` texels away. The
    cuts keep that under ``WALL_STRIP_TEXELS``, or a 32nd of the rows, down to ``WALL_STRIP_LEAST`` units of height. A
    column whose bottom is above its top is not drawn (Render_EmitWall), so a wall that turns over is cut where it does.
    """
    here, there = (bottom - top for top, bottom in (e["wall_span"], e["wall_span_next"]))
    if here <= 0 and there <= 0:
        return []
    start, end = 0.0, 1.0
    if here < 0:
        start = here / (here - there)
    elif there < 0:
        end = here / (here - there)
    rows = abs(e["wall_v_scale"]) / WALL_V_PER_TEXEL
    if here == there or e["edge_kind"] & WALL_TWO_PLACES or rows <= 4 * WALL_STRIP_TEXELS:
        return [start, end]
    kept = 1 - 4 * max(WALL_STRIP_TEXELS / rows, 1 / 32)
    high, low = max(here, there), max(min(here, there), 0)
    cuts, height = [], high
    while height * kept > max(low, WALL_STRIP_LEAST):
        height *= kept
        cuts.append((height - here) / (there - here))
    return [start, *sorted(cuts), end]


def wall_corners(entry: dict, e: dict) -> tuple[tuple[float, float], ...]:
    """The picture's place at a wall's four corners, in passes of its page.

    In the order top here, bottom here, top at the next corner, bottom there;
    v grows downward, as the page's rows do. The rules are the game's
    (src/game/render_clip.c, render_emit_wall.s): the picture's first row is
    the wall's TOP, flag 0x02 runs it from the next corner to this one, and
    with flag 0x80 the two heights are places at the bottom of each end
    instead of one length down the wall.
    """
    across, down = wall_uv(entry, e)
    positions = entry.get("positions") or entry.get("width") or 0
    texels = entry.get("texels") or entry.get("height") or 0
    if not positions or not texels:
        return ((0.0, 0.0),) * 4
    start = e["wall_u_start"] / positions
    here, there = start, start + across
    if e["edge_kind"] & WALL_REVERSED:
        here, there = there, here
    row = WALL_V_PER_TEXEL * texels
    top, next_top = (v / row for v in e["wall_v_start"])
    if e["edge_kind"] & WALL_TWO_PLACES:
        bottom, next_bottom = e["wall_v_scale"] / row, e["wall_v_scale_far"] / row
    else:
        next_top = top
        bottom = next_bottom = top + down
    return (here, top), (here, bottom), (there, next_top), (there, next_bottom)


def floor_textures_in_range(polys: list[dict], count: int = DIRECTORY_COUNT) -> tuple[int, int]:
    """How many sectors name a texture the directory actually has.

    An index that is merely small proves little; what makes this a texture
    index is that every sector of every scene lands inside the directory, and
    that scene 4, whose directory holds five records, never names more than 3.
    """
    v = [p["floor_texture"] for p in polys]
    return sum(1 for x in v if x < count), len(v)


def draw_materials(polys: list[dict], path: Path, size: int = MAP_SIZE) -> dict:
    """Every sector filled by the texture its +0x08 names.

    This is the picture that identifies the field: the colours follow the city
    -- one for the carriageways, another for the junction squares, others for
    the plazas and the roundabout -- which a number that merely sat in range
    would not do.
    """
    pts = [q for p in polys for q in p.get("points", [])]
    if not pts:
        return {}
    used = sorted({p["floor_texture"] for p in polys if "points" in p})
    colours = {}
    for k, tex in enumerate(used):
        t = k / max(1, len(used) - 1)
        colours[tex] = (int(30 + 225 * t), int(210 - 150 * abs(0.5 - t) * 2),
                        int(230 - 190 * t))
    c = _Canvas(pts, size)
    for p in polys:
        if "points" not in p:
            continue
        c.fill(p["points"], colours[p["floor_texture"]])
    c.write(path)
    return {"file": path.name, "textures_used": used,
            "sectors_per_texture": {str(t): sum(1 for p in polys
                                                if p.get("floor_texture") == t)
                                    for t in used},
            "legend": "one colour per value of the sector record's +0x08, "
                      "an index into the texture directory at 0x65A584"}


def track_gates(rom: bytes) -> list[dict]:
    """Every track's gates, read from the fifth pointer of each group of five.

    A record is two world points -- a line drawn across the carriageway -- a
    Q12 unit vector, its own index and 0xFFFF. The table ends where the
    self-numbering stops.
    """
    out = []
    groups = (GATE_DIRECTORY_COUNT // GATE_GROUP)
    for g in range(groups):
        base = GATE_DIRECTORY + 4 * (g * GATE_GROUP + 4)
        at = struct.unpack_from("<I", rom, base)[0] - 0x08000000
        gates = []
        k = 0
        while True:
            o = at + k * GATE_SIZE
            if o + GATE_SIZE > len(rom):
                break
            if struct.unpack_from("<H", rom, o + 0x14)[0] != k:
                break
            x1, z1, x2, z2 = struct.unpack_from("<4i", rom, o)
            vx, vz = struct.unpack_from("<2h", rom, o + 0x10)
            gates.append({"index": k, "from": [x1, z1], "to": [x2, z2],
                          "direction_q12": [vx, vz],
                          "tail": struct.unpack_from("<H", rom, o + 0x16)[0]})
            k += 1
        out.append({"track": g, "gates_at_hex": f"0x{at:07X}", "gates": gates})
    return out


def gate_laws(tracks: list[dict]) -> dict:
    """The three checks that make a gate a gate, with no tolerance to tune.

    The Q12 pair is a unit vector, it is perpendicular to the line, and it is
    that line rotated the same way every time.
    """
    unit = perp = handed = total = 0
    for t in tracks:
        for g in t["gates"]:
            total += 1
            vx, vz = g["direction_q12"]
            dx = g["to"][0] - g["from"][0]
            dz = g["to"][1] - g["from"][1]
            m = math.hypot(vx, vz)
            length = math.hypot(dx, dz)
            unit += abs(m - Q12) <= 24
            if m < 1 or length < 1:
                continue
            perp += abs((dx * vx + dz * vz) / (length * m)) < 0.002
            handed += (dx * vz - dz * vx) / (length * m) > 0.998
    return {"gates": total,
            "direction_is_a_unit_vector": [unit, total],
            "perpendicular_to_the_line": [perp, total],
            "the_line_rotated_the_same_way": [handed, total]}


# The table that names the 32 tracks and ties each to its city. Twelve bytes:
# +0x00 the scene, +0x01 the self index, +0x03 0xFF on a track and 0 on the two
# sentinels that bracket them, +0x04 one of two constants, +0x08 a per-track id.
# The 32 tracks are 16 circuits twice over: the odd record is one direction and
# the even one the other, which is what the race-options menu's DIRECTION row
# picks. See the model spec section 8ab.
TRACK_TABLE = 0x786618
TRACK_TABLE_STRIDE = 12
TRACK_FLAG = 0xFF
# The per-mode lists of tracks the menus offer: a count, then that many pairs
# of (string id of the track's name, index into the table above). Indices are
# always odd, so a menu names a circuit and the direction bit chooses the half.
TRACK_MENUS = 0x77C4EC
# EXP-0004 section 22. The career's event database, immediately before those
# menus and built the same way: 82-byte records, a count then (name id,
# track index) pairs. Five of them, and their counts add to the eighty the
# profile screen counts.
EVENT_TABLE = 0x77C2EE
EVENT_RECORDS = 5
EVENT_TOTAL = 80
# EXP-0004 section 23. Ten bytes immediately before the first record: five
# (first event, count) pairs. The lists are slices of a GLOBAL 0..79 index,
# and each count is written twice -- here, and in the record's own header.
EVENT_INDEX = 0x77C2E4
EVENT_INDEX_PAIRS = ((0, 15), (15, 15), (30, 15), (45, 20), (65, 15))
# EXP-0004 section 24. The parameters EVENT INFO draws, found by reading the
# routine that draws them: it takes the global event index, multiplies by 14
# and reads this table, byte by byte. 0x0812_52A0 to 0x0812_53E2.
EVENT_PARAMETERS = 0x78D9D4
EVENT_PARAMETER_STRIDE = 14
# Which byte is which, and the option list the screen indexes with it.
EVENT_UNLOCK_AT = 0
EVENT_DIRECTION_AT = 1
EVENT_LAPS_AT = 2
EVENT_TRAFFIC_AT = 3
EVENT_OPPONENTS_AT = 4
EVENT_TYPE_AT = 5
EVENT_DIRECTION_LIST = 0x78D4EC
EVENT_TRAFFIC_LIST = 0x78D4F4
# The type is a single bit, and it partitions exactly on the five lists.
EVENT_TYPE_BY_LIST = {0: (1,), 1: (2,), 2: (4, 8, 16), 3: (4, 8, 16),
                      4: (4, 8, 16)}
# Byte 0 is not a track index: it is the index of the SAVE'S UNLOCK ENTRY,
# 0..9 the word's, 10..14 the halfword's, 15 the bonus -- the order the save
# format spec's section 5g measured one entry at a time.
EVENT_UNLOCK_TO_TRACK = {0: 1, 1: 5, 2: 3, 3: 31, 4: 23, 5: 29, 6: 13,
                         7: 15, 8: 11, 9: 17, 10: 9, 11: 19, 12: 21,
                         13: 23, 14: 27, 15: 25}
# Two entries name track 23: 4 for its drift events and 13 for its circuit
# ones. That is the entry section 5g found unlocking nothing.
EVENT_TWO_ENTRIES_ONE_TRACK = (4, 13, 23)
# Read off EVENT INFO, field for field: (global index, direction, laps,
# traffic, opponents).
EVENT_PARAMETERS_ON_SCREEN = ((0, 0, 1, 1, 1), (30, 0, 3, 1, 0))
# EXP-0004 section 25. The rest of the record, from the routine at
# 0x0812_AC70 that WRITES the unlock entries: it takes +7 as an entry index,
# +8 as a level, and raises the context's entry array at +0x264 to it,
# keeping the maximum. A second pair, +9 and +10, is guarded the same way.
EVENT_REWARD_ENTRY_AT = 7
EVENT_REWARD_LEVEL_AT = 8
EVENT_REWARD2_ENTRY_AT = 9
EVENT_REWARD2_LEVEL_AT = 10
EVENT_NO_REWARD = 0xFF
EVENT_UNLOCKS_IN_RAM = 0x264
# Which makes the save's three-bit entry a PROGRESS COUNTER, not a flag:
# every entry is raised to 1, 2, 3, 4 and 5 by its five events.
EVENT_UNLOCK_LEVELS = (1, 2, 3, 4, 5)
# ~~Still unnamed: +6 is 0 or 1, +11 is 0 or 16, +12 runs 0..128 and +13
# runs 0..100 on a ladder that climbs with the list.~~ The save spec's
# section 5y found a reader for every one of them, by carrying an offset
# with each tracked register instead of only following register-to-register
# adds: the later fields of a 14-byte record are reached with `adds rN, #k`,
# and the first sweep saw none of them.
EVENT_UNNAMED_BYTES = ()
EVENT_WAS_UNNAMED = (6, 11, 12, 13)
EVENT_READERS = {6: (0x12B246,), 11: (0x12ACDE, 0x12ACF0),
                 12: (0x12B982,), 13: (0x12B998,)}

# +6 and +11 are RACE FLAGS, and they share one word.
#
# 0x12B238 is four instructions long: if +6 is zero it returns zero and does
# nothing; otherwise it asks 0x8143ECC for a number, takes its low bit, and
# ORs 0x40 or 0x80 -- one of two flags, CHOSEN AT RANDOM -- into the word at
# the screen context's +0x260, returning which one it picked.
EVENT_FLAG_AT = 6
EVENT_FLAG_PICKER = 0x12B238
EVENT_FLAG_RANDOM = 0x8143ECC
EVENT_FLAG_BITS = (0x40, 0x80)
EVENT_FLAGS_IN_RAM = 0x260
# Ten events carry it, every one of them a circuit.
EVENT_FLAG_RECORDS = (36, 42, 44, 54, 56, 63, 64, 73, 77, 79)
# +11 is OR'd into the SAME word, and kept as a byte of its own. Three
# events carry 16, which is bit 4.
EVENT_FIXED_FLAG_AT = 11
EVENT_FIXED_FLAG_IN_RAM = 0x280
EVENT_FIXED_FLAG_RECORDS = (33, 40, 47)
EVENT_FIXED_FLAG_VALUE = 16

# Section 5aa asked what the bits of that word mean, and the answer is that
# NOTHING LIVE READS THEM. Four routines touch the word besides the save's
# own pack and unpack, and three of them have no caller at all:
#
#   0x12AC68  the rewards routine, which ORs +11 in       1 caller
#   0x12B238  the picker, which ORs one of +6's two bits  0 callers
#   0x12B074  sets the whole word to -1                   0 callers
#   0x12B334  sets the whole word to -1                   0 callers
#   0x12B14C  `return ctx[0x260] & mask` -- its ONLY      0 callers
#             consumer
#
# So +6 is a DEAD COLUMN: the one routine that reads it is never called, and
# the bits it would set are never tested. +11 is live, because the rewards
# routine is called on a win -- but its bit is still never read.
EVENT_FLAG_WRITERS_LIVE = (0x12AC68,)
EVENT_FLAG_WRITERS_DEAD = (0x12B238, 0x12B074, 0x12B334)
EVENT_FLAG_ONLY_READER = 0x12B14C
EVENT_FLAG_READER_CALLERS = 0
EVENT_FLAG_IS_READ = False
# A caller search is only as good as the entry address it is given. The
# rewards routine was first searched at 0x12AC6C -- a pool-load site four
# bytes inside it -- and came back with zero callers, which read as "dead"
# until the prologue at 0x12AC68 was found.
EVENT_FLAG_REWARDS_ENTRY = 0x12AC68
EVENT_FLAG_REWARDS_CALLED_FROM = 0x12BB82
# And the word was forced across the load of two races, a drag and a
# circuit, at the two values the dead picker chooses between and at both
# extremes. Every frame came back byte for byte identical.
EVENT_FLAG_FORCED = (0x00, 0x40, 0x80, 0xFF)
EVENT_FLAG_FRAMES_IDENTICAL = (243, 120)
# One detail worth keeping: +11's bit is 16, which is inside the FIVE bits
# the save packs, so a flag nothing reads is nonetheless carried in the
# player's profile from one session to the next.
EVENT_FLAG_SAVED_BITS = 5
EVENT_FLAG_IS_SAVED = True

# +12 and +13 are what the race setup hands the OPPONENTS, through two
# globals whose defaults say as much as their values do.
#
# +12 goes out PLUS SIXTEEN. The other writers of that global set 256 and --
# on the quick-race path, twice -- 112, and its one reader is at the end of
# a routine full of sines and cosines that fills a structure for its caller.
EVENT_OPPONENT_A_AT = 12
EVENT_OPPONENT_A_BIAS = 16
EVENT_OPPONENT_A_GLOBAL = 0x03006164
EVENT_OPPONENT_A_DEFAULTS = (256, 112)
EVENT_OPPONENT_A_READER = 0x129D7A
# And section 5z measured this one too, the same way: held across the load,
# four values, one event. Raising it makes BOTH opponents faster and leaves
# the player's car alone, exactly as +13 does -- so the two columns are the
# same kind of thing on different scales.
EVENT_OPPONENT_A_MEASURED = True
EVENT_OPPONENT_A_IS = "the opponents' speed, on a coarser scale"
# (the global held, first opponent, second opponent, the player), seconds.
# The global is the record's +12 plus sixteen, so 104 is MAIN STREET DRAG
# 3's own 88 and is the untouched control.
EVENT_OPPONENT_A_LADDER = ((64, 42, 43, 44), (104, 38, 39, 43),
                           (160, 36, 36, 42), (256, 34, 35, 43))
EVENT_OPPONENT_A_CONTROL = 104
EVENT_OPPONENT_A_SECONDS_PER_UNIT = 0.042
# A fifth run held it at 40 and is NOT in the ladder: the player's car hit
# the traffic, the speed fell from 146 to 77 and the race ended with no
# times at all. A run that crashed is not a data point, so the low end is
# probed no further down than 64.
EVENT_OPPONENT_A_CRASHED_AT = 40
# In all eight races of both ladders the player's own fastest speed, which
# the game writes into the save itself, was the same number.
EVENT_OPPONENT_PLAYER_TOP_SPEED = 156
# +13 goes out as it is, and the quick-race path sets that global to MINUS
# ONE. 0x12D248 reads it, skips everything when it is negative, and
# otherwise writes the same value into NINE consecutive words of another
# structure.
EVENT_OPPONENT_B_AT = 13
EVENT_OPPONENT_B_GLOBAL = 0x03006150
EVENT_OPPONENT_B_UNSET = -1
EVENT_OPPONENT_B_READER = 0x12D248
EVENT_OPPONENT_B_SLOTS = 9
EVENT_OPPONENT_B_FIRST_SLOT = 0x3F8
# What the columns look like, which is the other half of the argument: +12
# is zero on exactly the fifteen DRIFT events -- the one discipline with no
# opponents at all -- and non-zero on every event that has any; +13 climbs
# 0..100 with the event number inside each list, and is zero on DRIFT and on
# the first event of every other list.
EVENT_OPPONENT_A_ZERO_ONLY_ON = "DRIFT"
EVENT_OPPONENT_B_TOP = 100
EVENT_OPPONENT_B_ZERO_WITH_OPPONENTS = (0, 31, 32, 33)
# ~~Which is a READING, not a measurement: no race was run with one of these
# changed and nothing else.~~ Section 5z measured +13. The same event was
# raced four times with the global held at a chosen value through the load
# and nothing else changed, and the opponents' finishing times moved
# monotonically while the player's did not. So the second column is THE
# OPPONENTS' SPEED, on a 0..100 scale worth about a tenth of a second each.
EVENT_OPPONENT_MEASURED = True
EVENT_OPPONENT_B_IS = "the opponents' speed"
# (forced value, first opponent, second opponent, the player) in seconds,
# from the career's MAIN STREET DRAG 3, whose own +13 is 21.
EVENT_OPPONENT_B_LADDER = ((0, 40, 41, 44), (21, 38, 39, 43),
                           (50, 35, 36, 42), (100, 30, 32, 44))
EVENT_OPPONENT_B_CONTROL = 21
EVENT_OPPONENT_B_EVENT = 3
# The control is the first row that was run: untouched, the global held the
# record's own +13 at the moment the race began, which is what ties the
# measurement back to the byte rather than to the global alone.
EVENT_OPPONENT_B_SECONDS_PER_UNIT = 0.1
# What did NOT move is half the evidence: the player's own time wandered by
# a second or two with the shift timing and showed no trend.
EVENT_OPPONENT_B_PLAYER_SPREAD = 2
EVENT_PERCENT_AT = 13

# And a fifth thing the same reading turned up: what locks an event.
# 0x124BF4 compares the list's WINDOW plus the cursor's ROW against the
# discipline's own counter, and draws EVENT IS LOCKED when the selection is
# GREATER -- or when the counter is 0xFF. Measured live: window 0 plus row 6
# against a counter of 3.
EVENT_LOCK_TEST = 0x124BF4
EVENT_LOCK_MESSAGE = 176          # TEXT_EVENT_IS_LOCKED
EVENT_LIST_WINDOW_IN_RAM = 0x3FA
EVENT_LIST_ROW_IN_RAM = 0x3F8
EVENT_LIST_DISCIPLINE_IN_RAM = 0x04C
EVENT_LOCK_COUNTER_IN_RAM = 0x499
EVENT_LOCK_NEVER = 0xFF
EVENT_LOCK_SEEN = ((0, 6, 3, True), (0, 0, 14, False))

# Section 5ae. Each event has a TIME LIMIT, in centiseconds -- the unit the
# save's own records use, minutes * 6000 + seconds * 100. Eighty words at
# 0x77B8D8, indexed by the global event number, and 24 at 0x77B878 for a
# race that did not come from the career, indexed by the byte at the
# context's +0x04A and multiplied by a global.
EVENT_LIMIT_TABLE = 0x77B8D8
EVENT_LIMIT_WORDS = 4
EVENT_LIMIT_OTHER_TABLE = 0x77B878
EVENT_LIMIT_OTHER_ENTRIES = 24
EVENT_LIMIT_CENTISECONDS = True
# Which of the two is used is the gate at the context's +0x248: 1 in a
# career race, 0 in a quick one, measured on both.
EVENT_LIMIT_GATE_IN_RAM = 0x248
EVENT_LIMIT_GATE_SEEN = (("a career event", 1), ("a quick race", 0))
EVENT_LIMIT_READER = 0x10848C
# When the elapsed time passes the limit -- the elapsed counter is converted
# with * 100 / 60, so it is in frames -- a global is set to 9.
EVENT_LIMIT_ELAPSED_GLOBAL = 0x030059C8
EVENT_LIMIT_EXPIRED_SETS = (0x03000058, 9)
# That global is the RACE'S PHASE. Fifty pool words hold its address, 43
# sites read it and 20 write it, and the immediates they store are these.
RACE_PHASE_GLOBAL = 0x03000058
RACE_PHASE_POOLS = 50
RACE_PHASE_READS = 43
RACE_PHASE_WRITES = 20
RACE_PHASE_VALUES = (0, 1, 2, 4, 7, 8, 9, 10, 11)
# Of which five are placed. 11 is the countdown, measured; 2 follows it and
# is written by the countdown's own last step; 4 is where a finished race
# ends up; 9 is what the time limit writes. And 1 is a ONE-FRAME dip inside
# the countdown: 0x0FF384 writes it when its flag is set, the same routine
# the caller at 0x100E6C calls with the flag clear before writing 11 itself,
# so 1 and 11 are one moment reached two ways -- which is why the
# countdown's guard accepts either, as holding 1 across its whole stretch
# confirmed.
RACE_PHASE_NAMED = {11: "the start countdown", 2: "after the countdown",
                    4: "the results", 9: "out of time",
                    1: "the one-frame dip inside the countdown",
                    0: "a race entry routine running, inside the load",
                    7: "quitting the race from the pause menu",
                    10: "past the clock's own ten-minute ceiling",
                    8: "the engine blown, its damage counter at its clamp"}
# ~~One is left that no run here has reached.~~ None is unnamed: 8 was
# driven to in a drag race with the throttle held and the gears never
# changed. ~~One is still only READ, though -- 7, the screen change.~~
# None is: 7 came from quitting a race through the pause menu. Every value
# the code stores has now been watched in a run, and only the two clock
# ceilings needed anything forced.
RACE_PHASE_UNSEEN = ()
RACE_PHASE_READ_ONLY = ()
# And two were reached only by forcing the clock's counter, which is worth
# keeping apart from what a race did on its own.
RACE_PHASE_FORCED_ONLY = (9, 10)
# ~~And one was reached and still has no name: the race passed through 0.~~
# Named since: three routines write 0 within twenty bytes of their own
# prologue, so it is an entry routine running, and it sits strictly inside
# the load's dark frames. Nothing is left in this bucket.
RACE_PHASE_SEEN_UNNAMED = ()
# DRAG is a flat minute and the circuits are two, with a dozen exceptions.
EVENT_LIMIT_DRAG = 6000
EVENT_LIMIT_CIRCUIT = 12000
# DRIFT's fifteen entries are all 150, which is a second and a half and
# cannot be a time limit. Either drift never reaches this reader or the word
# means something else there; nothing here settles which.
EVENT_LIMIT_DRIFT = 150
EVENT_LIMIT_DRIFT_UNEXPLAINED = True
# What each record is, by the names it holds -- and two of them read off the
# career's own screens, in order.
EVENT_LISTS = ("DRAG", "DRIFT", "CIRCUIT LEVEL 1", "CIRCUIT LEVEL 2",
               "CIRCUIT LEVEL 3")
EVENT_LISTS_ON_SCREEN = {
    0: ("MAIN STREET DRAG 1", "MAIN STREET DRAG 2", "FAIRGROUND DRAG 1",
        "MAIN STREET DRAG 3", "MAIN STREET DRAG 4", "FAIRGROUND DRAG 2",
        "MAIN STREET DRAG 5", "FAIRGROUND DRAG 3", "WAREHOUSE DRAG 1"),
    2: ("CITYHALL 1", "CITYHALL 2", "INDUSTRIAL TOUR 1", "CITYHALL 3",
        "INDUSTRIAL TOUR 2", "CITYHALL 4", "CITYHALL 5", "FAIRGROUNDS 1",
        "INDUSTRIAL TOUR 3", "INDUSTRIAL TOUR 4", "FAIRGROUNDS 2",
        "FAIRGROUNDS 3", "INDUSTRIAL TOUR 5"),
}
TRACK_MENU_STRIDE = 82
# The string table's key bank and its English value bank. decode_front_end.py
# measures the five banks; these two are all this tool needs.
STRING_KEYS = 0x78714C
STRING_ENGLISH = 0x787EC0
STRING_BANK_ENTRIES = 861
# A gate of one direction counts as the same gate of the other when their
# midpoints are within this much, which is a sixteenth of a gate's own width.
TWIN_TOLERANCE = 4096


def string_at(rom: bytes, bank: int, index: int) -> str:
    """One entry of a string bank, as text."""
    if not 0 <= index < STRING_BANK_ENTRIES:
        return ""
    word = struct.unpack_from("<I", rom, bank + 4 * index)[0] - 0x08000000
    end = rom.find(b"\x00", word, word + 512)
    return rom[word:end if end >= 0 else word + 512].decode("latin-1")


def track_table(rom: bytes) -> list[dict]:
    """The self-numbered 12-byte records at TRACK_TABLE, sentinels included."""
    out = []
    index = 0
    while rom[TRACK_TABLE + index * TRACK_TABLE_STRIDE + 1] == (index & 0xFF):
        at = TRACK_TABLE + index * TRACK_TABLE_STRIDE
        out.append({"index": index, "scene": rom[at], "spare": rom[at + 2],
                    "flag": rom[at + 3],
                    "constant": struct.unpack_from("<I", rom, at + 4)[0],
                    "id": struct.unpack_from("<I", rom, at + 8)[0],
                    "at_hex": f"0x{at:07X}"})
        index += 1
        if index > 256:
            break
    return out


def track_menus(rom: bytes) -> list[dict]:
    """Each mode's list of tracks: a count then (name id, table index) pairs."""
    out = []
    menu = 0
    while True:
        base = TRACK_MENUS + menu * TRACK_MENU_STRIDE
        count = struct.unpack_from("<H", rom, base)[0]
        if not 1 <= count <= (TRACK_MENU_STRIDE - 2) // 4:
            return out
        entries = []
        for pair in range(count):
            label, index = struct.unpack_from("<HH", rom, base + 2 + 4 * pair)
            entries.append({"name_id": label, "table_index": index,
                            "key": string_at(rom, STRING_KEYS, label),
                            "name": string_at(rom, STRING_ENGLISH, label)})
        out.append({"menu": menu, "at_hex": f"0x{base:07X}", "count": count,
                    "tracks": entries})
        menu += 1


def event_lists(rom: bytes) -> list[dict]:
    """The career's five event lists, in the shape the track menus use."""
    out = []
    for index in range(EVENT_RECORDS):
        base = EVENT_TABLE + index * TRACK_MENU_STRIDE
        count = struct.unpack_from("<H", rom, base)[0]
        entries = []
        for pair in range(min(count, (TRACK_MENU_STRIDE - 2) // 4)):
            label, track = struct.unpack_from("<HH", rom, base + 2 + 4 * pair)
            entries.append({"name_id": label, "table_index": track,
                            "key": string_at(rom, STRING_KEYS, label),
                            "name": string_at(rom, STRING_ENGLISH, label)})
        out.append({"list": index, "at_hex": f"0x{base:07X}", "count": count,
                    "what": EVENT_LISTS[index] if index < len(EVENT_LISTS)
                    else "", "events": entries})
    return out


def event_index(rom: bytes) -> list[dict]:
    """The five (first event, count) pairs that slice the global 0..79 index."""
    out = []
    for index in range(EVENT_RECORDS):
        first, count = rom[EVENT_INDEX + 2 * index: EVENT_INDEX + 2 * index + 2]
        out.append({"list": index, "first": first, "count": count})
    return out


def event_parameters(rom: bytes) -> list[dict]:
    """What EVENT INFO draws for each of the eighty events."""
    out = []
    for index in range(EVENT_TOTAL):
        at = EVENT_PARAMETERS + index * EVENT_PARAMETER_STRIDE
        record = rom[at:at + EVENT_PARAMETER_STRIDE]
        out.append({
            "event": index, "at_hex": f"0x{at:07X}",
            "unlock_entry": record[EVENT_UNLOCK_AT],
            "track": EVENT_UNLOCK_TO_TRACK.get(record[EVENT_UNLOCK_AT]),
            "direction": record[EVENT_DIRECTION_AT],
            "laps": record[EVENT_LAPS_AT],
            "traffic": record[EVENT_TRAFFIC_AT],
            "opponents": record[EVENT_OPPONENTS_AT],
            "type_bit": record[EVENT_TYPE_AT],
            "rewards_entry": record[EVENT_REWARD_ENTRY_AT],
            "rewards_level": record[EVENT_REWARD_LEVEL_AT],
            "rewards_entry2": record[EVENT_REWARD2_ENTRY_AT],
            "rewards_level2": record[EVENT_REWARD2_LEVEL_AT],
            "percent": record[EVENT_PERCENT_AT],
            "race_flag": record[EVENT_FLAG_AT],
            "fixed_flag": record[EVENT_FIXED_FLAG_AT],
            "opponent_a": record[EVENT_OPPONENT_A_AT],
            "opponent_b": record[EVENT_OPPONENT_B_AT],
            "unnamed": {f"+{off}": record[off]
                        for off in EVENT_UNNAMED_BYTES},
        })
    return out


def event_limits(rom: bytes) -> list[int]:
    """The time limit of each event, in centiseconds."""
    return [struct.unpack_from("<I", rom,
                               EVENT_LIMIT_TABLE + EVENT_LIMIT_WORDS * n)[0]
            for n in range(EVENT_TOTAL)]


def event_parameter_laws(rom: bytes, lists: list[dict],
                         parameters: list[dict]) -> dict:
    """Do the parameters agree with the lists, the save and the screen?"""
    events = [event for record in lists for event in record["events"]]
    by_list = {}
    for record in lists:
        first = sum(other["count"] for other in lists
                    if other["list"] < record["list"])
        by_list[record["list"]] = {
            parameters[first + k]["type_bit"] for k in range(record["count"])}
    screen = all(
        (parameters[index]["direction"], parameters[index]["laps"],
         parameters[index]["traffic"], parameters[index]["opponents"])
        == (direction, laps, traffic, opponents)
        for index, direction, laps, traffic, opponents
        in EVENT_PARAMETERS_ON_SCREEN)
    return {
        "records": len(parameters),
        "stride": EVENT_PARAMETER_STRIDE,
        "ends_at_hex": f"0x{EVENT_PARAMETERS + EVENT_TOTAL * EVENT_PARAMETER_STRIDE:07X}",
        "direction_is_a_bit": all(p["direction"] in (0, 1)
                                  for p in parameters),
        "type_is_one_bit": all(bin(p["type_bit"]).count("1") == 1
                               for p in parameters),
        "type_partitions_the_lists": all(
            set(by_list[index]) <= set(expected)
            for index, expected in EVENT_TYPE_BY_LIST.items()),
        "unlock_entry_names_the_list_track": sum(
            parameters[i]["track"] == event["table_index"]
            for i, event in enumerate(events)),
        "of": len(events),
        "two_entries_one_track": EVENT_TWO_ENTRIES_ONE_TRACK,
        "race_flag_records": tuple(
            p["event"] for p in parameters if p["race_flag"]),
        "race_flag_is_a_flag": all(p["race_flag"] in (0, 1)
                                   for p in parameters),
        "fixed_flag_records": tuple(
            p["event"] for p in parameters if p["fixed_flag"]),
        "fixed_flag_values": sorted({p["fixed_flag"] for p in parameters}),
        "opponent_a_zero_only_without_opponents": not any(
            p["opponent_a"] == 0 and p["opponents"] > 0 for p in parameters),
        "opponent_a_zero_on": sorted({
            EVENT_LISTS[n] for n, record in enumerate(lists)
            for k in range(record["count"])
            if parameters[sum(other["count"] for other in lists
                              if other["list"] < n) + k]["opponent_a"] == 0}),
        "opponent_b_tops_out_at": max(p["opponent_b"] for p in parameters),
        "opponent_b_zero_with_opponents": tuple(
            p["event"] for p in parameters
            if p["opponent_b"] == 0 and p["opponents"] > 0),
        "opponent_reading_is_measured": EVENT_OPPONENT_MEASURED,
        "opponent_b_ladder_is_monotone": all(
            EVENT_OPPONENT_B_LADDER[i][1] > EVENT_OPPONENT_B_LADDER[i + 1][1]
            and EVENT_OPPONENT_B_LADDER[i][2]
            > EVENT_OPPONENT_B_LADDER[i + 1][2]
            for i in range(len(EVENT_OPPONENT_B_LADDER) - 1)),
        "opponent_b_player_did_not_move": (
            max(row[3] for row in EVENT_OPPONENT_B_LADDER)
            - min(row[3] for row in EVENT_OPPONENT_B_LADDER)
            <= EVENT_OPPONENT_B_PLAYER_SPREAD),
        "limits_per_discipline": {
            EVENT_LISTS[n]: sorted(set(event_limits(rom)[first:first + count]))
            for n, (first, count) in enumerate(EVENT_INDEX_PAIRS)},
        "limit_tables_abut": (EVENT_LIMIT_OTHER_TABLE
                              + EVENT_LIMIT_OTHER_ENTRIES
                              * EVENT_LIMIT_WORDS == EVENT_LIMIT_TABLE),
        "drag_is_a_flat_minute": set(event_limits(rom)[:15])
                                 == {EVENT_LIMIT_DRAG},
        "drift_is_unexplained": (set(event_limits(rom)[15:30])
                                 == {EVENT_LIMIT_DRIFT}
                                 and EVENT_LIMIT_DRIFT_UNEXPLAINED),
        "flag_word_has_no_live_reader": not EVENT_FLAG_IS_READ,
        "flag_word_dead_writers": len(EVENT_FLAG_WRITERS_DEAD),
        "flag_bit_is_inside_the_saved_field": (
            EVENT_FIXED_FLAG_VALUE < (1 << EVENT_FLAG_SAVED_BITS)),
        "flag_bits_the_picker_sets_are_not_saved": all(
            bit >= (1 << EVENT_FLAG_SAVED_BITS) for bit in EVENT_FLAG_BITS),
        "opponent_a_ladder_is_monotone": all(
            EVENT_OPPONENT_A_LADDER[i][1] > EVENT_OPPONENT_A_LADDER[i + 1][1]
            and EVENT_OPPONENT_A_LADDER[i][2]
            >= EVENT_OPPONENT_A_LADDER[i + 1][2]
            for i in range(len(EVENT_OPPONENT_A_LADDER) - 1)),
        "opponent_a_player_did_not_move": (
            max(row[3] for row in EVENT_OPPONENT_A_LADDER)
            - min(row[3] for row in EVENT_OPPONENT_A_LADDER)
            <= EVENT_OPPONENT_B_PLAYER_SPREAD),
        "opponent_a_control_is_the_records_own": (
            EVENT_OPPONENT_A_CONTROL
            == parameters[EVENT_OPPONENT_B_EVENT]["opponent_a"]
            + EVENT_OPPONENT_A_BIAS),
        "opponent_b_control_is_the_records_own": (
            EVENT_OPPONENT_B_CONTROL
            == parameters[EVENT_OPPONENT_B_EVENT]["opponent_b"]),
        "screen_fields_agree": screen,
        "reward_entry_in_range": all(
            p["rewards_entry"] <= 15 or p["rewards_entry"] == EVENT_NO_REWARD
            for p in parameters),
        "levels_per_entry": {
            str(entry): sorted(p["rewards_level"] for p in parameters
                               if p["rewards_entry"] == entry)
            for entry in range(16)},
        "levels_are_distinct_per_entry": all(
            len({p["rewards_level"] for p in parameters
                 if p["rewards_entry"] == entry})
            == len([p for p in parameters if p["rewards_entry"] == entry])
            for entry in range(16)),
        "top_level_is_five": all(
            max((p["rewards_level"] for p in parameters
                 if p["rewards_entry"] == entry), default=5)
            == EVENT_UNLOCK_LEVELS[-1] for entry in range(16)),
        "percent_never_over_a_hundred": all(
            p["percent"] <= 100 for p in parameters),
    }


def event_laws(rom: bytes, lists: list[dict]) -> dict:
    """Do the five lists hold eighty events, on odd tracks, in screen order?"""
    counts = [record["count"] for record in lists]
    names = [event["name"] for record in lists for event in record["events"]]
    tracks = [event["table_index"] for record in lists
              for event in record["events"]]
    agree = 0
    checked = 0
    for index, expected in EVENT_LISTS_ON_SCREEN.items():
        drawn = [event["name"] for event in lists[index]["events"]]
        checked += len(expected)
        agree += sum(a == b for a, b in zip(drawn, expected))
    return {
        "records": len(lists),
        "counts": counts,
        "total": sum(counts),
        "total_expected": EVENT_TOTAL,
        "names_distinct": len(set(names)) == len(names),
        "tracks_all_odd": all(index % 2 for index in tracks),
        "distinct_tracks": len(set(tracks)),
        "screen_rows_checked": checked,
        "screen_rows_agreeing": agree,
        "index_pairs": [(entry["first"], entry["count"])
                        for entry in event_index(rom)],
        "index_agrees_with_the_records": [
            entry["count"] for entry in event_index(rom)] == counts,
        "index_is_cumulative": all(
            entry["first"] == sum(counts[:entry["list"]])
            for entry in event_index(rom)),
    }


def track_table_laws(rom: bytes, groups: list[dict]) -> dict:
    """Does the table's scene agree with the scene each track's header names?

    The header's two counts already tie a track to a city (section 8j), so the
    table's first byte can be tested rather than assumed. Record *g* + 1 is
    track *g*; the control is the same comparison without that shift.
    """
    table = track_table(rom)
    scenes = [t["scene"] for t in groups]
    shifted = sum(1 for scene, record in zip(scenes, table[1:1 + len(scenes)])
                  if scene == record["scene"])
    unshifted = sum(1 for scene, record in zip(scenes, table[:len(scenes)])
                    if scene == record["scene"])
    tracks = [r for r in table if r["flag"] == TRACK_FLAG]
    twins = [(a, b) for a, b in zip(tracks[::2], tracks[1::2])
             if a["scene"] == b["scene"] and a["constant"] == b["constant"]
             and a["id"] == b["id"]]
    named = {entry["table_index"]
             for menu in track_menus(rom) for entry in menu["tracks"]}
    return {
        "records": len(table),
        "records_flagged_as_tracks": [len(tracks), len(scenes)],
        "scene_agrees_with_the_header": [shifted, len(scenes)],
        "scene_agrees_without_the_shift": [unshifted, len(scenes)],
        "twins_sharing_scene_constant_and_id": [len(twins), len(scenes) // 2],
        "named_by_a_menu": sorted(named),
        "every_named_index_is_odd": all(i % 2 for i in named),
        "per_scene": {scene: sum(1 for t in tracks if t["scene"] == scene)
                      for scene in sorted({t["scene"] for t in tracks})},
    }


def twin_laws(rom: bytes, tracks: list[dict]) -> dict:
    """Is the even half of each pair the same circuit driven the other way?

    For every gate, find the nearest gate of the twin. A gate counts as the
    same gate when the midpoints are within TWIN_TOLERANCE, and the direction
    is opposed when the two crossing vectors have a negative dot product. The
    control is the same measure against an unrelated track of the same city.
    """
    gates = {t["track"]: t["gates"] for t in tracks}

    def middle(gate: dict) -> tuple:
        return ((gate["from"][0] + gate["to"][0]) / 2,
                (gate["from"][1] + gate["to"][1]) / 2)

    def compare(first: int, second: int) -> tuple:
        placed = opposed = aligned = 0
        for gate in gates[first]:
            mid = middle(gate)
            best = None
            for other in gates[second]:
                point = middle(other)
                gap = abs(mid[0] - point[0]) + abs(mid[1] - point[1])
                if best is None or gap < best[0]:
                    best = (gap, other)
            if best and best[0] <= TWIN_TOLERANCE:
                placed += 1
                vx, vz = gate["direction_q12"]
                wx, wz = best[1]["direction_q12"]
                if vx * wx + vz * wz < 0:
                    opposed += 1
                elif vx * wx + vz * wz > 0:
                    aligned += 1
        return len(gates[first]), placed, opposed, aligned

    pairs = sorted(gates)
    total = [0, 0, 0, 0]
    for first, second in zip(pairs[::2], pairs[1::2]):
        for slot, value in enumerate(compare(first, second)):
            total[slot] += value
    control = [0, 0, 0, 0]
    for first, second in zip(pairs[::2], pairs[3::2]):
        for slot, value in enumerate(compare(first, second)):
            control[slot] += value
    return {
        "gates": total[0],
        "a_gate_of_the_twin_at_the_same_place": [total[1], total[0]],
        "and_crossed_the_other_way": [total[2], total[1]],
        "crossed_the_same_way": total[3],
        "control_unrelated_track_same_place": [control[1], control[0]],
    }


def draw_gates(tracks: list[dict], path: Path, size: int = MAP_SIZE) -> dict:
    """All the tracks' gates at once: the lines, and the order they run in.

    Joining one gate's middle to the next draws the route, which is the only
    picture of these tracks this project has.
    """
    pts = [tuple(g[k]) for t in tracks for g in t["gates"] for k in ("from", "to")]
    if not pts:
        return {}
    c = _Canvas(pts, size)
    for n, t in enumerate(tracks):
        gates = t["gates"]
        shade = 60 + (n * 37) % 160
        for g in gates:
            c.line(tuple(g["from"]), tuple(g["to"]), (240, 230, 120))
        for a, b in zip(gates, gates[1:]):
            mid_a = ((a["from"][0] + a["to"][0]) // 2, (a["from"][1] + a["to"][1]) // 2)
            mid_b = ((b["from"][0] + b["to"][0]) // 2, (b["from"][1] + b["to"][1]) // 2)
            c.line(mid_a, mid_b, (shade, 90 + shade // 3, 210))
    c.write(path)
    return {"file": path.name, "tracks": len(tracks),
            "gates": sum(len(t["gates"]) for t in tracks),
            "legend": "yellow: each gate's line across the road; blue: the route "
                      "from one gate's middle to the next"}


def track_header(rom: bytes, group: int) -> dict:
    """The sixteen bytes in front of a group's first block.

    Eight halfwords: the sector and boundary counts of the scene this track is
    laid out on, the three block counts, the texture directory's 194, a route
    number and a zero. The first two are what ties a track to a city.
    """
    at = struct.unpack_from("<I", rom, GATE_DIRECTORY + 4 * (group * GATE_GROUP + 3))[0]
    at -= 0x08000000
    h = struct.unpack_from("<8H", rom, at)
    return {"at_hex": f"0x{at:07X}", "sectors": h[0], "boundary_edges": h[1],
            "placements": h[2], "textures": h[3], "runs": h[4], "route_points": h[5],
            "route": h[6], "tail": h[7]}


def track_scene(rom: bytes, header: dict) -> int:
    """Which of the five scenes a track's header names, by its two counts."""
    for scene in scene_pointers(rom):
        polys = scene["polygon_count"]
        edges = sum(struct.unpack_from("<H", rom,
                                       scene["polygons_at"] + k * POLYGON_SIZE + 2)[0]
                    for k in range(polys))
        if (polys, edges) == (header["sectors"], header["boundary_edges"]):
            return scene["scene"]
    return -1


def track_placements(rom: bytes, group: int, header: dict) -> list[dict]:
    """A's records: 164 bytes each, self-numbered, carrying a world position.

    The position is a 16.16 pair in units of a 256th of a world unit, the same
    scale the exporter divides heights by. Only 35 of the 164 byte columns are
    ever non-zero in the whole cartridge, so most of a record is room the game
    fills in rather than data.
    """
    at = struct.unpack_from("<I", rom, GATE_DIRECTORY + 4 * (group * GATE_GROUP))[0]
    at -= 0x08000000
    out = []
    for k in range(header["placements"]):
        o = at + k * PLACEMENT_SIZE
        out.append({"index": struct.unpack_from("<H", rom, o)[0],
                    "x": struct.unpack_from("<i", rom, o + 0x0C)[0] / FIXED_16_16,
                    "z": struct.unpack_from("<i", rom, o + 0x14)[0] / FIXED_16_16,
                    "code": struct.unpack_from("<H", rom, o + 0x08)[0]})
    return out


def sectors_of_tracks(rom: bytes, scene: int) -> dict[int, tuple[int, ...]]:
    """The sectors that no opening leads to and that tracks place as objects, each with its tracks: the arrows of the
    bends. A race draws those of its own track only (FLAG_SECTOR, include/entity.h)."""
    found: dict[int, tuple[int, ...]] = {}
    for group in range(TRACK_GROUPS):
        header = track_header(rom, group)
        if track_scene(rom, header) != scene:
            continue
        at = struct.unpack_from("<I", rom, GATE_DIRECTORY + 4 * (group * GATE_GROUP))[0] - 0x08000000
        for k in range(header["placements"]):
            record = at + k * PLACEMENT_SIZE
            if struct.unpack_from("<H", rom, record + PLACEMENT_FLAGS_AT)[0] & FLAG_SECTOR:
                sector = struct.unpack_from("<H", rom, record + PLACEMENT_MESH_AT)[0]
                found[sector] = found.get(sector, ()) + (group,)
    return found


def group_name(tracks: tuple[int, ...]) -> str:
    """The start of the name of a node that only some tracks show."""
    return "tracks_" + "_".join(f"{track:02d}" for track in tracks)


def track_route(rom: bytes, group: int, header: dict) -> dict:
    """B and C: runs of route points.

    B is the cumulative-count pattern again -- (run length, running start) --
    and its last run ends exactly where C's records do. C is the route itself:
    a world point, a vector whose length is a multiple of half a Q12 unit, a
    null, a distance that has run from the start of the run, and a halfword.
    """
    b = struct.unpack_from("<I", rom, GATE_DIRECTORY + 4 * (group * GATE_GROUP + 1))[0]
    c = struct.unpack_from("<I", rom, GATE_DIRECTORY + 4 * (group * GATE_GROUP + 2))[0]
    b -= 0x08000000
    c -= 0x08000000
    runs = [{"length": struct.unpack_from("<i", rom, b + r * 8)[0],
             "first": struct.unpack_from("<i", rom, b + r * 8 + 4)[0]}
            for r in range(header["runs"])]
    points = []
    for r in range(header["route_points"]):
        o = c + r * ROUTE_SIZE
        points.append({"index": r,
                       "x": struct.unpack_from("<i", rom, o)[0],
                       "z": struct.unpack_from("<i", rom, o + 4)[0],
                       # +0x08 is zero on all 1,652 points of all 32 tracks, so
                       # this is one scalar and not a vector: a Q12 number that
                       # is a half-step -- 0, 2047, 4095, 6143, 8191 -- on 77%.
                       "pad": struct.unpack_from("<h", rom, o + 8)[0],
                       "scale_q12": struct.unpack_from("<h", rom, o + 0x0A)[0],
                       "reference": struct.unpack_from("<i", rom, o + 0x0C)[0],
                       "run_distance": struct.unpack_from("<i", rom, o + 0x10)[0],
                       "value": struct.unpack_from("<H", rom, o + 0x14)[0]})
    return {"runs_at_hex": f"0x{b:07X}", "points_at_hex": f"0x{c:07X}",
            "runs": runs, "points": points}


def track_groups(rom: bytes) -> list[dict]:
    """Every track: its header, its placements, its route and its gates."""
    gates = {t["track"]: t for t in track_gates(rom)}
    out = []
    for g in range(GATE_DIRECTORY_COUNT // GATE_GROUP):
        h = track_header(rom, g)
        out.append({"track": g, "header": h, "scene": track_scene(rom, h),
                    "placements": track_placements(rom, g, h),
                    "route": track_route(rom, g, h),
                    "gates": gates[g]["gates"]})
    return out


def track_group_laws(tracks: list[dict]) -> dict:
    """The checks that make the three blocks readable rather than guessed."""
    numbered = placed = placements = 0
    cumulative = closes = 0
    stepped = steps = 0
    for t in tracks:
        for k, p in enumerate(t["placements"]):
            placements += 1
            numbered += p["index"] == k
            placed += abs(p["x"]) < 200000 and abs(p["z"]) < 200000
        runs = t["route"]["runs"]
        pts = t["route"]["points"]
        cumulative += all(runs[k]["first"] + runs[k]["length"] == runs[k + 1]["first"]
                          for k in range(len(runs) - 1))
        closes += bool(runs) and runs[-1]["first"] + runs[-1]["length"] == len(pts)
        for r in runs:
            for k in range(r["first"], r["first"] + r["length"] - 1):
                a, b = pts[k], pts[k + 1]
                steps += 1
                d = math.hypot(b["x"] - a["x"], b["z"] - a["z"])
                stepped += abs((b["run_distance"] - a["run_distance"]) - d) < 1.0
    return {"tracks": len(tracks), "placements": placements,
            "placements_self_numbered": [numbered, placements],
            "placements_inside_the_world": [placed, placements],
            "runs_cumulative": [cumulative, len(tracks)],
            "last_run_ends_at_the_point_count": [closes, len(tracks)],
            "route_distance_steps_by_the_gap": [stepped, steps]}


def draw_routes(tracks: list[dict], path: Path, size: int = MAP_SIZE) -> dict:
    """Every track's route, with the placements as dots and the gates as ticks."""
    pts = [(p["x"], p["z"]) for t in tracks for p in t["route"]["points"]]
    if not pts:
        return {}
    c = _Canvas(pts, size)
    for n, t in enumerate(tracks):
        shade = 70 + (n * 53) % 150
        for g in t["gates"]:
            c.line(tuple(g["from"]), tuple(g["to"]), (90, 80, 60))
        for r in t["route"]["runs"]:
            run = t["route"]["points"][r["first"]: r["first"] + r["length"]]
            for a, b in zip(run, run[1:]):
                c.line((a["x"], a["z"]), (b["x"], b["z"]),
                       (shade, 200 - shade // 2, 120))
        for p in t["placements"]:
            c.line((p["x"], p["z"]), (p["x"], p["z"]), (255, 120, 90))
    c.write(path)
    return {"file": path.name, "tracks": len(tracks),
            "route_points": sum(len(t["route"]["points"]) for t in tracks),
            "placements": sum(len(t["placements"]) for t in tracks),
            "legend": "green: each track's route, run by run; grey: the gates; "
                      "red: the placements from the first block"}


def page_table(rom: bytes, scene: int) -> dict:
    """The texture pages one scene can name, as RGBA, keyed by index.

    The directory and the palette come from extract_world_textures, so the two
    tools cannot drift apart on where a page lives.
    """
    blocks = extract_world_textures.scene_blocks(rom)
    block = blocks[scene]
    # ~~Only the directory scenes 0-3 share was swept for its base. Scene 4
    # keeps its own directory and its own palette somewhere else entirely,
    # and its offsets start again from zero, so reading them against this
    # base would invent addresses.~~ Its offsets start again from zero
    # because it declares its own base at the scene record's +0x08, which
    # section 8bo reads; every scene's base comes from its own record now,
    # so no scene has to be refused.
    base = block["blob_base"]
    palette = extract_world_textures.palette(rom, block["palette_at"], extract_world_textures.race_bank(scene))
    # A wall's texel 0 is left undrawn, a floor's is not (Render_EmitWall, Render_DrawFlatSpan).
    standing = [(*palette[0][:3], 0), *palette[1:]]
    out = {}
    for i in range(block["directory_count"]):
        e = extract_world_textures.texture(rom, block["directory_at"], i)
        if not e["width"] or not e["height"]:
            continue
        start = extract_world_textures.page_address(e, base)
        if start + e["width"] * e["height"] > extract_world_textures.BLOB_END:
            # Past the pages' end: no record of the cartridge goes there.
            continue
        # ~~The kind-2 pages are packed in a way this project has not
        # decoded.~~ ~~They are stored in columns, from the other base.~~ They
        # are LINES THROUGH A TABLE, and the sides come from the log2 bytes,
        # so the surface is what the renderer addresses rather than the
        # declared width times height. Section 8bb has the chain.
        surface = extract_world_textures.page_surface(rom, e, base)
        if surface is None:
            continue
        pixels, w, h = surface
        rgba, colours = bytearray(), standing if extract_world_textures.is_wall_page(e) else palette
        for b in pixels:
            rgba += bytes(colours[b])
        out[i] = {"width": w, "height": h, "address": start,
                  # The surface's two axes, named so wall_uv cannot take
                  # one for the other again (section 8bh).
                  "positions": w, "texels": h,
                  "wall": extract_world_textures.is_wall_page(e),
                  "rgba": bytes(rgba)}
        flat = extract_world_textures.flat_surface(rom, e, base)
        if out[i]["wall"] and flat is not None:
            # A floor or a ceiling reads the same bytes in plain rows.
            out[i]["flat"] = {"width": flat[1], "height": flat[2], "address": start, "wall": False,
                              "rgba": b"".join(bytes(palette[b]) for b in flat[0])}
        upright = None if out[i]["wall"] else extract_world_textures.upright_surface(rom, e, base)
        if upright is not None:
            # A wall reads a floor's page through a table that is not its own.
            out[i]["upright"] = {"width": upright[1], "height": upright[2], "address": start,
                                 "positions": upright[1], "texels": upright[2], "wall": True,
                                 "rgba": b"".join(bytes(standing[b]) for b in upright[0])}
    return out


def as_flat(page: dict | None) -> dict | None:
    """A page as a floor or a ceiling reads it: a wall's page in plain rows."""
    return page.get("flat", page) if page else page


def draw_textured(polys: list[dict], pages: dict, path: Path, size: int = MAP_SIZE,
                  swap: bool = False) -> dict:
    """The city from above, each sector wearing the page its +0x08 names.

    This is the check that settles the placement. Under the right number of
    texture units to one pass over a page, the painted centre line runs down
    the middle of every carriageway and the kerb strips sit on the kerbs,
    across streets of several different widths; under a wrong one the markings
    slide off the road or repeat along it.
    """
    pts = [q for p in polys for q in p.get("points", [])]
    if not pts:
        return {}
    c = _Canvas(pts, size)
    drawn = skipped = 0
    for p in polys:
        es = p.get("edges")
        page = as_flat(pages.get(p.get("floor_texture")))
        if not es or len(es) < 3 or not page:
            skipped += 1
            continue
        drawn += 1
        w, h, rgba = page["width"], page["height"], page["rgba"]
        corners = [(c.at((e["x"], e["z"])), e["u"], e["v"]) for e in es]
        for k in range(1, len(corners) - 1):
            (ax, ay), au, av = corners[0]
            (bx, by), bu, bv = corners[k]
            (cx, cy), cu, cv = corners[k + 1]
            det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if det == 0:
                continue
            for y in range(max(0, min(ay, by, cy)), min(size - 1, max(ay, by, cy)) + 1):
                for x in range(max(0, min(ax, bx, cx)), min(size - 1, max(ax, bx, cx)) + 1):
                    l0 = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / det
                    l1 = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / det
                    l2 = 1.0 - l0 - l1
                    if l0 < -0.002 or l1 < -0.002 or l2 < -0.002:
                        continue
                    u = l0 * au + l1 * bu + l2 * cu
                    v = l0 * av + l1 * bv + l2 * cv
                    if swap:
                        u, v = v, u
                    col = int(u * w / REPEAT) % w
                    row = int(v * h / REPEAT) % h
                    o = (y * size + x) * 4
                    t = ((row * w) + col) * 4
                    c.buf[o:o + 4] = rgba[t:t + 4]
    c.write(path)
    rule = ("texel column = v * width / 16383, texel row = u * height / 16383"
            if swap else
            "texel column = u * width / 16383, texel row = v * height / 16383")
    return {"file": path.name, "sectors_drawn": drawn, "sectors_without_a_page": skipped,
            "rule": rule, "axes_swapped": swap,
            "legend": "each sector sampled from the page its +0x08 names"}


def textured_scene_asset(polys: list[dict], pages: dict, name: str,
                         digest: str, placed: dict[int, tuple[int, ...]] | None = None) -> tuple:
    """The floors again, this time with their pages and their texture coordinates.

    One primitive per page, so a viewer shows each surface with its own art.
    The coordinates are the stored u and v divided by one pass over the page,
    and the pages are marked as tiling because sectors routinely run past the
    first pass.

    ``placed`` gives the sectors that only some tracks show (sectors_of_tracks): each lot of tracks has a node of its
    own.
    """
    placed = placed or {}
    # Index 0 is NONE on all three fields -- no ceiling is open sky, no wall
    # is a bare portal. The page table used to drop page 0 as undecoded, so
    # leaving it out happened by accident; now that the wall pages decode, it
    # has to be said, or every edge without a wall grows one.
    def named(i: int) -> bool:
        return i != NO_TEXTURE and i in pages

    # A sector that a chain of others stands for is never drawn itself.
    chains = sum(1 for p in polys if p.get("flags", 0) & NODE_CHAIN)
    polys = [p for p in polys if not p.get("flags", 0) & NODE_CHAIN]

    used = sorted({p["floor_texture"] for p in polys
                   if p.get("edges") and len(p["edges"]) >= 3
                   and named(p["floor_texture"])}
                  | {p["ceiling_texture"] for p in polys
                     if p.get("edges") and len(p["edges"]) >= 3
                     and named(p["ceiling_texture"])}
                  | {e["wall_texture"] for p in polys
                     for e in p.get("edges", [])
                     if named(e["wall_texture"]) and is_drawn(e)})
    walls_laid = rows_laid = upright_laid = flat_walls = 0
    # What names a page that the table does not hold is laid nowhere: counted,
    # so that a page left out of the table cannot pass in silence again.
    whole = [p for p in polys if p.get("edges") and len(p["edges"]) >= 3]
    asked = [p[key] for p in whole for key in ("floor_texture", "ceiling_texture")]
    asked += [e["wall_texture"] for p in whole for e in p["edges"] if is_drawn(e)]
    openings = sum(e["wall_texture"] != NO_TEXTURE and not is_drawn(e) for p in whole for e in p["edges"])
    without = sum(1 for i in asked if i != NO_TEXTURE and i not in pages)
    if not used:
        return None, {}
    textures, materials, prims = [], [], []
    # A wall's page that a floor or a ceiling names is two pictures of the same
    # bytes: the walls' surface, and the plain rows that the floor's drawer
    # reads. Each gets a material of its own. So does a floor's page that a wall
    # names: the walls read it through a table (upright_surface).
    flats = {p[key] for p in polys if p.get("edges") and len(p["edges"]) >= 3
             for key in ("floor_texture", "ceiling_texture")}
    stood = {e["wall_texture"] for p in whole for e in p["edges"] if is_drawn(e)}
    backed, signs, raised = back_to_back(polys), signs_moved(polys), floors_raised(polys)
    slots = [(tex, "") for tex in used if tex in flats or "upright" not in pages[tex]]
    slots += [(tex, "flat") for tex in used if "flat" in pages[tex] and tex in flats]
    slots += [(tex, "upright") for tex in used if "upright" in pages[tex] and tex in stood]

    def world(x: float, y: float, z: float) -> tuple[float, float, float]:
        return x / HEIGHT_SCALE, -y / HEIGHT_SCALE, -z / HEIGHT_SCALE

    def lay(material: Material, sides: dict[tuple[int, ...], tuple[list, list, list]]) -> None:
        for tracks, (pos, uv, idx) in sides.items():
            if idx:
                prims.append((tracks, Primitive(positions=pos, texcoords0=uv, indices=idx, material=len(materials))))
        if any(faces[2] for faces in sides.values()):
            materials.append(material)

    for tex, way in slots:
        page, rows = pages[tex][way] if way else pages[tex], way == "flat"
        laid_flat = rows or not way and "flat" not in pages[tex]
        laid_wall = way == "upright" or not way and "upright" not in pages[tex]
        suffix = {"": "", "flat": "_rows", "upright": "_upright"}[way]
        # The faces seen from one side, and the walls seen from both, which need a material of their own.
        front, front_and_back = defaultdict(lambda: ([], [], [])), defaultdict(lambda: ([], [], []))
        for number, p in enumerate(polys):
            es = p.get("edges")
            if not es or len(es) < 3:
                continue
            tracks = placed.get(p.get("index"), ())
            one_side, both_sides = front[tracks], front_and_back[tracks]
            # A sector's corners go round clockwise from above, and the game sees a floor from above and a ceiling
            # from below; a face of the file is seen from where its corners go round the other way. A roofed sector
            # gets its lid in the same primitive as the page it names, with the floor's u and v: the game draws both
            # with the same points (src/game/render_box.c), once turned to texels of the floor's page
            # (src/game/render_clip.c). A ceiling's page of another size is therefore laid on the floor's scale.
            for key, height, turned in (("floor_texture", "floor", True), ("ceiling_texture", "ceiling", False)):
                if not laid_flat or p[key] != tex:
                    continue
                pos, uv, idx = one_side
                rows_laid += rows
                base = len(pos)
                scale = pages.get(p["floor_texture"] or tex, page)
                wide, high = scale["width"] / page["width"], scale["height"] / page["height"]
                up = raised.get(number, 0) if height == "floor" else 0
                pos.extend(world(e["x"], e[height] - up, e["z"]) for e in es)
                uv.extend((e["u"] / TILE * wide, e["v"] / TILE * high) for e in es)
                for a, b, c in flat_triangles([(e["x"], e["z"]) for e in es]):
                    idx.extend((base + a, base + c, base + b) if turned else (base + a, base + b, base + c))
            # And the walls standing on this sector's edges, one for each edge whose +0x2C names this page: this
            # corner carries the span at +0x08, the next the one at +0x0C. It is seen from inside the sector, or from
            # outside when it is turned over (its picture then runs from the next corner to this one).
            for n, e in enumerate(es):
                if not laid_wall or e["wall_texture"] != tex or not is_drawn(e):
                    continue
                cuts = wall_cuts(e)
                if not cuts:
                    flat_walls += 1
                    continue
                both = e.get("flags", 0) & WALL_TWO_SIDED and (number, n) not in backed
                pos, uv, idx = both_sides if both else one_side
                far, places = es[(n + 1) % len(es)], wall_corners(page, e)
                dx, dz = signs.get((number, n), (0, 0))
                ends = [((c["x"] + dx, span[k], c["z"] + dz), places[2 * end + k])
                        for end, (c, span) in enumerate(((e, e["wall_span"]), (far, e["wall_span_next"])))
                        for k in range(2)]                  # top and bottom here, top and bottom there
                base = len(pos)
                for part in cuts:
                    for near, there in ((ends[1], ends[3]), (ends[0], ends[2])):
                        at, place = (tuple(a + (b - a) * part for a, b in zip(one, two))
                                     for one, two in zip(near, there))
                        pos.append(world(*at))
                        uv.append(place)
                for at in range(base, base + 2 * len(cuts) - 2, 2):
                    quad = (at, at + 2, at + 3), (at, at + 3, at + 1)
                    for a, b, c in quad:
                        if len({pos[a], pos[b], pos[c]}) == 3:          # one that narrows to a point has one less
                            idx.extend((a, c, b) if e["edge_kind"] & WALL_REVERSED else (a, b, c))
                walls_laid += 1
                upright_laid += way == "upright"
        if not any(faces[2] for sides in (front, front_and_back) for faces in sides.values()):
            continue
        look = {"base_color_texture": len(textures), "unlit": True,
                "alpha_mode": "MASK" if 0 in page["rgba"][3::4] else "OPAQUE"}
        lay(Material(name=f"nfsu2_floor_page{tex:03d}{suffix}", double_sided=False, **look), front)
        lay(Material(name=f"nfsu2_floor_page{tex:03d}{suffix}_both", double_sided=True, **look), front_and_back)
        textures.append(Texture(name=f"page{tex:03d}{suffix}", width=page["width"],
                                height=page["height"], rgba=page["rgba"], repeat=True,
                                extras={"rom_address": f"0x{page['address']:07X}"}))
    if not prims:
        return None, {}
    groups = sorted({tracks for tracks, _primitive in prims} | {()})
    names = [name if not tracks else f"{group_name(tracks)}_arrows" for tracks in groups]
    asset = SceneAsset(
        name=name,
        textures=textures,
        materials=materials,
        meshes=[Mesh(name=title, primitives=[one for tracks, one in prims if tracks == group])
                for title, group in zip(names, groups)],
        nodes=[Node(name=title, mesh=k, extras={"tracks": list(group)} if group else {})
               for k, (title, group) in enumerate(zip(names, groups))],
        roots=list(range(len(groups))),
        extras={"source_rom_sha256": digest,
                "note": "floor polygons at the per-corner height from +0x38 and, "
                        "for the sectors whose +0x04 names a page, their ceiling "
                        "at +0x3A; uv is the stored +0x20 and +0x24 over 16384, "
                        "which is one pass over the page, for the floor and for the "
                        "ceiling. The walls stand on the edges whose +0x2C names a "
                        "page and that are no opening (bit 0 of +0x2E), between the spans at +0x08 (this corner) and "
                        "+0x0C (the next); they take +0x40 / 256 passes of it across and "
                        "+0x18 / 128 rows down from their top, as the game's "
                        "renderer does. A floor or a ceiling that names a wall's "
                        "page has a material ending in _rows: the page's bytes in "
                        "plain rows, as the floor's drawer reads them. A wall that "
                        "names a floor's page has one ending in _upright: that page "
                        "through the table that the wall's drawer finds for it. "
                        "A face is seen from the side the game shows it from; a "
                        "wall seen from both has a material ending in _both. A "
                        "wall's texel 0 is clear. A wall that narrows is cut into "
                        "quads, its picture's rows drawing together. A node named "
                        "tracks_..._arrows holds the arrows of the bends that "
                        "only the races on these tracks show"},
    )
    asset.validate()
    return asset, {"pages": [f"page{t:03d}" for t in used],
                   "primitives": len(prims),
                   "walls": walls_laid,
                   "flats_on_wall_pages": rows_laid,
                   "walls_on_floor_pages": upright_laid,
                   "openings": openings,
                   "walls_without_height": flat_walls,
                   "chains": chains,
                   "faces_without_a_page": without,
                   "arrows": sum(p.get("index") in placed for p in polys),
                   "triangles": sum(len(p.indices) // 3 for _tracks, p in prims)}


def build_textured_glb(polys: list[dict], pages: dict, name: str, path: Path,
                       digest: str, placed: dict[int, tuple[int, ...]] | None = None) -> dict:
    """Write the textured scene; the asset itself is textured_scene_asset's.

    Split so that another exporter can add to the same scene in memory --
    export_maps.py stands the scenery in it -- without reading a GLB back.
    """
    asset, info = textured_scene_asset(polys, pages, name, digest, placed)
    if asset is None:
        return {}
    write_glb(path, asset)
    blob = path.read_bytes()
    report = validate_glb(blob)
    return {"file": path.name, "pages": info["pages"],
            "primitives": info["primitives"],
            "walls": info["walls"],
            "triangles": info["triangles"],
            "sha256": hashlib.sha256(blob).hexdigest(),
            "structural_validation_ok": report.valid,
            "structural_errors": report.errors,
            "structural_warnings": report.warnings}


def draw_headroom(polys: list[dict], path: Path, size: int = MAP_SIZE) -> dict:
    """Each sector filled by how much room it has between floor and ceiling.

    If the ceiling at +0x3A means anything, the low sectors should be
    somewhere: under a bridge, inside a yard, beneath an overhang.
    """
    pts = [q for p in polys for q in p.get("points", [])]
    if not pts:
        return {}
    rooms = {}
    for p in polys:
        es = p.get("edges")
        if not es:
            continue
        rooms[id(p)] = max(e["floor"] for e in es) - min(e["ceiling"] for e in es)
    if not rooms:
        return {}
    lo, hi = min(rooms.values()), max(rooms.values())
    c = _Canvas(pts, size)
    for p in polys:
        if id(p) not in rooms or "points" not in p:
            continue
        t = (rooms[id(p)] - lo) / max(1, hi - lo)
        c.fill(p["points"], (int(250 - 200 * t), int(60 + 150 * t), int(70 + 120 * t)))
    c.write(path)
    counts = {}
    for v in rooms.values():
        counts[v] = counts.get(v, 0) + 1
    return {"file": path.name, "headroom_range": [lo, hi],
            "most_common": sorted(counts.items(), key=lambda kv: -kv[1])[:8],
            "legend": "red where the ceiling is lowest, green where it is highest"}


def draw_section(polys: list[dict], path: Path, size: int = MAP_SIZE) -> dict:
    """A vertical slice: floor, ceiling and wall tops along one line of the world.

    Every other picture of this world is a plan. This one is the only view that
    shows the ceiling at all, since nothing on screen draws it.
    """
    pts = [q for p in polys for q in p.get("points", [])]
    if not pts:
        return {}
    xs = sorted(q[0] for q in pts)
    zs = sorted(q[1] for q in pts)
    # cut across the middle of the world, where most sectors are
    cut = zs[len(zs) // 2]
    bands = []
    for p in polys:
        es = p.get("edges")
        if not es:
            continue
        lo_x = min(e["x"] for e in es)
        hi_x = max(e["x"] for e in es)
        lo_z = min(e["z"] for e in es)
        hi_z = max(e["z"] for e in es)
        if not lo_z <= cut <= hi_z:
            continue
        bands.append((lo_x, hi_x,
                      max(e["floor"] for e in es),
                      min(e["ceiling"] for e in es),
                      min(min(e["wall_span"]) for e in es if e["wall_texture"])
                      if any(e["wall_texture"] for e in es) else None))
    if not bands:
        return {}
    x0, x1 = xs[0], xs[-1]
    ys = [v for b in bands for v in (b[2], b[3]) if v is not None]
    ys += [b[4] for b in bands if b[4] is not None]
    y0, y1 = min(ys), max(ys)
    buf = bytearray(b"\x0d\x0d\x11\xff" * (size * size))

    def px(x, y):
        return (int((x - x0) / max(1, x1 - x0) * (size - 20)) + 10,
                int((y - y0) / max(1, y1 - y0) * (size - 20)) + 10)

    def rect(ax, ay, bx, by, colour):
        (ix, iy), (jx, jy) = px(ax, ay), px(bx, by)
        for y in range(max(0, min(iy, jy)), min(size - 1, max(iy, jy)) + 1):
            for x in range(max(0, min(ix, jx)), min(size - 1, max(ix, jx)) + 1):
                o = (y * size + x) * 4
                buf[o:o + 4] = bytes(colour) + b"\xff"

    for lo_x, hi_x, floor, ceiling, top in bands:
        rect(lo_x, floor, hi_x, ceiling, (36, 60, 92))        # the sector's slab
        rect(lo_x, floor, hi_x, floor - 24, (210, 170, 90))   # the floor
        rect(lo_x, ceiling, hi_x, ceiling + 24, (220, 90, 70))  # the ceiling
        if top is not None:
            rect(lo_x, top, hi_x, top + 16, (235, 235, 240))  # where the walls stop
    write_rgba_png(str(path), size, size, bytes(buf))
    return {"file": path.name, "cut_at_z": cut, "sectors_crossed": len(bands),
            "height_range": [y0, y1],
            "legend": "sand: the floor; red: the ceiling at +0x3A; white: where the "
                      "walls stop; the band between is the sector"}


def build_glb(polys: list[dict], name: str, path: Path, digest: str) -> dict:
    """The floor at its per-corner height, plus a wall on every solid edge.

    Two primitives, so a viewer can tell them apart: the floor fans and the
    walls that stand on the edges with no neighbour. A portal edge gets no
    wall, which is the whole point of it being a portal.
    """
    floor_pos, floor_idx = [], []
    ceil_pos, ceil_idx = [], []
    # The walls by what stands behind them (an edge with a neighbour: a step) and by the sides they are seen from.
    walls = {(step, both): ([], []) for step in (False, True) for both in (False, True)}
    backed = back_to_back(polys)
    for number, p in enumerate(polys):
        es = p.get("edges")
        if not es or len(es) < 3 or p.get("flags", 0) & NODE_CHAIN:
            continue
        base = len(floor_pos)
        for e in es:
            floor_pos.append((e["x"] / HEIGHT_SCALE, -e["floor"] / HEIGHT_SCALE,
                              -e["z"] / HEIGHT_SCALE))
        cut = flat_triangles([(e["x"], e["z"]) for e in es])
        floor_idx.extend(base + k for a, b, c in cut for k in (a, c, b))
        # The lid the data describes, seen from below as the floor is from above. It
        # is a separate primitive, where a page is named or not: a viewer can hide it.
        lid = len(ceil_pos)
        for e in es:
            ceil_pos.append((e["x"] / HEIGHT_SCALE, -e["ceiling"] / HEIGHT_SCALE,
                             -e["z"] / HEIGHT_SCALE))
        ceil_idx.extend(lid + k for one in cut for k in one)
        for j, e in enumerate(es):
            # A wall stands where +0x2C names a page and the edge is no opening.
            # The solid edges and the portals that name one are kept apart,
            # because only the first was exported before.
            if not is_drawn(e):
                continue
            both = bool(e.get("flags", 0) & WALL_TWO_SIDED) and (number, j) not in backed
            pos, idx = walls[e["neighbour"] != NO_NEIGHBOUR, both]
            f = es[(j + 1) % len(es)]
            # The quad is a wedge, and both of its ends come from THIS record:
            # +0x08 here, +0x0C at the next corner. The floor is not used -- the
            # running game shows a wall unmoved when +0x38 is zeroed on every
            # record of the scene. Section 8l. It ends where it turns over.
            cuts = wall_cuts(e)
            if not cuts:
                continue
            b, places = len(pos), []
            for part in (cuts[0], cuts[-1]):
                x, z = (e[key] + (f[key] - e[key]) * part for key in ("x", "z"))
                places.append([(x / HEIGHT_SCALE, -(here + (there - here) * part) / HEIGHT_SCALE, -z / HEIGHT_SCALE)
                               for here, there in zip(e["wall_span"], e["wall_span_next"])])
            (top, bottom), (far_top, far_bottom) = places
            pos.extend([bottom, far_bottom, far_top, top])
            quad = [one for one in ((b, b + 1, b + 2), (b, b + 2, b + 3)) if len({pos[k] for k in one}) == 3]
            idx.extend(k for p0, p1, p2 in quad
                       for k in ((p0, p2, p1) if e["edge_kind"] & WALL_REVERSED else (p0, p1, p2)))
    if not floor_idx:
        return {}
    parts = [("floor", False, floor_pos, floor_idx)]
    parts += [("portal_step" if step else "wall", both, *walls[step, both]) for step, both in sorted(walls)]
    parts = [part for part in [*parts, ("ceiling", False, ceil_pos, ceil_idx)] if part[3]]
    prims = [Primitive(positions=pos, indices=idx, material=k) for k, (_name, _both, pos, idx) in enumerate(parts)]
    materials = [Material(name=f"nfsu2_track_{part}" + "_both" * both, double_sided=both, unlit=True)
                 for part, both, _pos, _idx in parts]
    asset = SceneAsset(
        name=name,
        materials=materials,
        meshes=[Mesh(name=name, primitives=prims)],
        nodes=[Node(name=name, mesh=0)],
        roots=[0],
        extras={"source_rom_sha256": digest,
                "note": "floor at the per-corner height from +0x38; a wall wherever "
                        "the edge's +0x2C names a page and it is no opening, as a wedge between +0x08 at "
                        "this corner and +0x0C at the next -- not the floor, which "
                        "the running game shows a wall ignores -- with the solid "
                        "edges and the portals that name one kept as separate "
                        "primitives; a face is seen from the side the game shows it "
                        "from, from both where a material ends in _both; no texture is "
                        "applied, the textured export has them; the ceiling "
                        "primitive is the height at +0x3A"},
    )
    asset.validate()
    write_glb(path, asset)
    blob = path.read_bytes()
    report = validate_glb(blob)
    return {"file": path.name, "floor_vertices": len(floor_pos),
            "floor_triangles": len(floor_idx) // 3,
            "wall_quads": sum(len(walls[False, both][1]) for both in (False, True)) // 6,
            "portal_step_quads": sum(len(walls[True, both][1]) for both in (False, True)) // 6,
            "ceiling_triangles": len(ceil_idx) // 3,
            "sha256": hashlib.sha256(blob).hexdigest(),
            "structural_validation_ok": report.valid,
            "structural_errors": report.errors,
            "structural_warnings": report.warnings}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--no-glb", action="store_true")
    parser.add_argument("--textured-maps", choices=("race", "all", "none"), default="race",
                        help="which scenes get the slow top-down textured render")
    args = parser.parse_args(argv)

    rom = Path(args.rom).read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch.\n  expected {ROM_SHA256}\n  actual   {digest}")

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes = scene_pointers(rom)
    pages = {s["scene"]: page_table(rom, s["scene"]) for s in scenes}
    # The top-down textured render is the slow part, so by default it is drawn
    # for the one scene a screen has been tied to.
    textured_maps = (set(range(len(scenes))) if args.textured_maps == "all"
                     else set() if args.textured_maps == "none" else {RACE_SCENE})
    entries = []
    for scene in scenes:
        polys = read_scene(rom, scene)
        good = [p for p in polys if "points" in p]
        n = scene["scene"]
        normals_ok, normals_tested = normal_agreement(good)
        portals_ok, portals_tested = neighbours_agree(good)
        edges = [e for p in good for e in p["edges"]]
        entry = {
            "scene": n,
            "sectors_at_hex": f"0x{scene['polygons_at']:07X}",
            "boundary_at_hex": f"0x{scene['vertices_at']:07X}",
            "polygons": len(polys),
            "polygons_read": len(good),
            "vertices_used": sum(p["vertex_count"] for p in good),
            "cumulative_count_holds": cumulative_holds(polys),
            "vertex_counts": sorted({p["vertex_count"] for p in good}),
            "normals_clockwise_of_the_edge": [normals_ok, normals_tested],
            "named_neighbours_sharing_that_edge": [portals_ok, portals_tested],
            "solid_edges": sum(1 for e in edges if e["neighbour"] == NO_NEIGHBOUR),
            "floor_values": sorted({e["floor"] for e in edges}),
            "floor_textures_inside_the_directory": list(
                floor_textures_in_range(good, 5 if n == 4 else DIRECTORY_COUNT)),
            "floor_textures_named": sorted({p["floor_texture"] for p in good}),
            "walls": wall_census(good),
            "wall_uv": wall_uv_census(rom, good),
            "wall_uv_laid": wall_uv_laid(good, pages.get(n, {})),
            "wall_runs": wall_run_census(good),
            "wall_wedges": wedge_census(good),
            "ceiling": ceiling_census(good),
            "ceiling_texture": ceiling_texture_census(good),
            "flags": flag_census(good),
            "is_the_attract_race": n == RACE_SCENE,
        }
        entry["map"] = draw_map(good, out_dir / f"scene{n}_map.png")
        entry["sector_map"] = draw_sectors(good, out_dir / f"scene{n}_sectors.png")
        entry["floor_map"] = draw_floor(good, out_dir / f"scene{n}_floor.png")
        entry["material_map"] = draw_materials(good, out_dir / f"scene{n}_materials.png")
        entry["headroom_map"] = draw_headroom(good, out_dir / f"scene{n}_headroom.png")
        entry["section"] = draw_section(good, out_dir / f"scene{n}_section.png")
        if not args.no_glb:
            entry["glb"] = build_glb(good, f"nfsu2_scene{n}",
                                     out_dir / f"nfsu2_scene{n}.glb", digest)
            entry["textured_glb"] = build_textured_glb(
                good, pages[n], f"nfsu2_scene{n}_floors",
                out_dir / f"nfsu2_scene{n}_floors.glb", digest, sectors_of_tracks(rom, n))
        if n in textured_maps:
            entry["textured_map"] = draw_textured(good, pages[n],
                                                  out_dir / f"scene{n}_textured.png")
            # The control: the same render with u and v exchanged. It is kept
            # because a picture that looks right is worth little without the
            # picture that looks wrong beside it.
            entry["textured_map_control"] = draw_textured(
                good, pages[n], out_dir / f"scene{n}_textured_axes_swapped.png", swap=True)
        entries.append(entry)
        print(f"scene {n}: {len(good)} sectors, {entry['vertices_used']} boundary edges, "
              f"{entry['solid_edges']} solid; normals {normals_ok}/{normals_tested}, "
              f"portals {portals_ok}/{portals_tested}"
              + ("  <- the attract race" if entry["is_the_attract_race"] else ""))

    tracks = track_gates(rom)
    gates = draw_gates(tracks, out_dir / "track_gates.png")
    groups = track_groups(rom)
    routes = draw_routes(groups, out_dir / "track_routes.png")
    print(f"{len(tracks)} tracks, {sum(len(t['gates']) for t in tracks)} gates, "
          f"{sum(len(t['route']['points']) for t in groups)} route points, "
          f"{sum(len(t['placements']) for t in groups)} placements")
    table = track_table_laws(rom, groups)
    twins = twin_laws(rom, tracks)
    menus = track_menus(rom)
    named = {e["table_index"]: e["name"] for m in menus for e in m["tracks"]}
    print(f"  the table at 0x{TRACK_TABLE:07X}: {table['records']} records, "
          f"{table['records_flagged_as_tracks'][0]} flagged as tracks, "
          f"scene agrees with the header on "
          f"{table['scene_agrees_with_the_header'][0]} of "
          f"{table['scene_agrees_with_the_header'][1]} "
          f"({table['scene_agrees_without_the_shift'][0]} without the shift)")
    print(f"  {len(menus)} menus name {len(named)} circuits, all at odd "
          f"indices: {table['every_named_index_is_odd']}")
    print(f"  twins: {twins['a_gate_of_the_twin_at_the_same_place'][0]} of "
          f"{twins['gates']} gates have one at the same place in the other "
          f"half, {twins['and_crossed_the_other_way'][0]} of those crossed "
          f"the other way; an unrelated track reaches "
          f"{twins['control_unrelated_track_same_place'][0]}")
    events = event_laws(rom, event_lists(rom))
    print(f"  the career's {events['records']} event lists hold "
          f"{events['total']} events on {events['distinct_tracks']} tracks, "
          f"all odd: {events['tracks_all_odd']}; "
          f"{events['screen_rows_agreeing']} of "
          f"{events['screen_rows_checked']} rows read off the career's own "
          f"screens agree, in order")
    print(f"  and the ten bytes at 0x{EVENT_INDEX:07X} slice a global 0..79 "
          f"index: counts agree with the records "
          f"{events['index_agrees_with_the_records']}, firsts are cumulative "
          f"{events['index_is_cumulative']}")
    pars = event_parameter_laws(rom, event_lists(rom), event_parameters(rom))
    print(f"  the {pars['records']} parameter records of "
          f"{pars['stride']} bytes at 0x{EVENT_PARAMETERS:07X}: the type is "
          f"one bit and partitions the lists "
          f"{pars['type_partitions_the_lists']}, and byte 0 names the save's "
          f"unlock entry for {pars['unlock_entry_names_the_list_track']} of "
          f"{pars['of']} events; the two screens read agree "
          f"{pars['screen_fields_agree']}")
    print(f"  and its reward pair writes the save's unlock entries: every "
          f"entry's levels are distinct "
          f"{pars['levels_are_distinct_per_entry']} and top out at 5 "
          f"{pars['top_level_is_five']}, so the three-bit entry is a "
          f"PROGRESS COUNTER, not a flag")
    print(f"  and the last four bytes, which had no reader until the sweep "
          f"carried an offset: +{EVENT_FLAG_AT} makes "
          f"{EVENT_FLAG_PICKER:#08x} pick "
          f"{EVENT_FLAG_BITS[0]:#04x} or {EVENT_FLAG_BITS[1]:#04x} AT RANDOM "
          f"into the flag word at {EVENT_FLAGS_IN_RAM:#05x} -- on paper, on "
          f"{len(pars['race_flag_records'])} events, all circuits; "
          f"+{EVENT_FIXED_FLAG_AT} ORs {EVENT_FIXED_FLAG_VALUE} into the "
          f"same word on {len(pars['fixed_flag_records'])}")
    print(f"  +{EVENT_OPPONENT_A_AT} goes out plus "
          f"{EVENT_OPPONENT_A_BIAS} to {EVENT_OPPONENT_A_GLOBAL:#010x}, "
          f"which the quick race defaults to "
          f"{EVENT_OPPONENT_A_DEFAULTS[1]}, and it is zero on "
          f"{pars['opponent_a_zero_on']} alone, never on an event that has "
          f"opponents {pars['opponent_a_zero_only_without_opponents']}; "
          f"+{EVENT_OPPONENT_B_AT} goes to "
          f"{EVENT_OPPONENT_B_GLOBAL:#010x}, which the quick race defaults "
          f"to {EVENT_OPPONENT_B_UNSET}, tops out at "
          f"{pars['opponent_b_tops_out_at']} and is spread into "
          f"{EVENT_OPPONENT_B_SLOTS} words by "
          f"{EVENT_OPPONENT_B_READER:#08x}")
    print(f"  and +{EVENT_OPPONENT_B_AT} is MEASURED "
          f"({pars['opponent_reading_is_measured']}): one event raced four "
          f"times with that global held through the load and nothing else "
          f"changed, the opponents' times falling "
          + ", ".join(f"{value}->{first}s" for value, first, _, _
                      in EVENT_OPPONENT_B_LADDER)
          + f" while the player's did not move "
          f"({pars['opponent_b_player_did_not_move']}) -- so it is "
          f"{EVENT_OPPONENT_B_IS}, about "
          f"{EVENT_OPPONENT_B_SECONDS_PER_UNIT} s a unit")
    print(f"  and so is +{EVENT_OPPONENT_A_AT} "
          f"({pars['opponent_a_ladder_is_monotone']}), by the same handle: "
          + ", ".join(f"{value}->{first}s" for value, first, _, _
                      in EVENT_OPPONENT_A_LADDER)
          + f", the player untouched "
          f"({pars['opponent_a_player_did_not_move']}) and its own fastest "
          f"speed {EVENT_OPPONENT_PLAYER_TOP_SPEED} in all eight races -- so "
          f"both columns are {EVENT_OPPONENT_A_IS.split(',')[0]}, "
          f"+{EVENT_OPPONENT_A_AT} at about "
          f"{EVENT_OPPONENT_A_SECONDS_PER_UNIT} s a unit against "
          f"+{EVENT_OPPONENT_B_AT}'s {EVENT_OPPONENT_B_SECONDS_PER_UNIT}")
    print(f"  the flag word at {EVENT_FLAGS_IN_RAM:#05x} has NO LIVE READER "
          f"({pars['flag_word_has_no_live_reader']}): its only consumer "
          f"{EVENT_FLAG_ONLY_READER:#08x} has "
          f"{EVENT_FLAG_READER_CALLERS} callers, and so do "
          f"{pars['flag_word_dead_writers']} of the routines that write it, "
          f"the +{EVENT_FLAG_AT} picker among them -- so that column is "
          f"DEAD. Forced to {EVENT_FLAG_FORCED} across a drag race and a "
          f"circuit, all "
          f"{EVENT_FLAG_FRAMES_IDENTICAL[0] + EVENT_FLAG_FRAMES_IDENTICAL[1]}"
          f" frames came back byte for byte identical")
    print(f"  +{EVENT_FIXED_FLAG_AT} is live -- {EVENT_FLAG_REWARDS_ENTRY:#08x} "
          f"is called from {EVENT_FLAG_REWARDS_CALLED_FROM:#08x} on a win -- "
          f"and its bit is inside the {EVENT_FLAG_SAVED_BITS} the save packs "
          f"({pars['flag_bit_is_inside_the_saved_field']}), while the "
          f"picker's two are not "
          f"({pars['flag_bits_the_picker_sets_are_not_saved']}): a flag "
          f"nothing reads is still carried in the player's profile")
    print(f"  every event has a TIME LIMIT in centiseconds, "
          f"{EVENT_TOTAL} words at {EVENT_LIMIT_TABLE:#08x}: "
          + ", ".join(f"{name} {values}" for name, values
                      in pars["limits_per_discipline"].items())
          + f" -- DRAG a flat minute "
          f"({pars['drag_is_a_flat_minute']}), the circuits two with a "
          f"dozen exceptions")
    print(f"  which of two tables is used is the gate at "
          f"{EVENT_LIMIT_GATE_IN_RAM:#05x}, measured "
          + " and ".join(f"{value} in {where}" for where, value
                         in EVENT_LIMIT_GATE_SEEN)
          + f"; the other table, {EVENT_LIMIT_OTHER_ENTRIES} entries at "
          f"{EVENT_LIMIT_OTHER_TABLE:#08x}, ends where this one begins "
          f"({pars['limit_tables_abut']}). Past the limit, "
          f"{EVENT_LIMIT_EXPIRED_SETS[0]:#010x} is set to "
          f"{EVENT_LIMIT_EXPIRED_SETS[1]}")
    print(f"  DRIFT's fifteen entries are all {EVENT_LIMIT_DRIFT}, a second "
          f"and a half, which cannot be a time limit "
          f"({pars['drift_is_unexplained']}): either drift never reaches "
          f"{EVENT_LIMIT_READER:#08x} or the word means something else "
          f"there, and nothing here settles which")
    print(f"  the global the limit writes to is the RACE PHASE: "
          f"{RACE_PHASE_POOLS} pool words hold "
          f"{RACE_PHASE_GLOBAL:#010x}, {RACE_PHASE_READS} sites read it and "
          f"{RACE_PHASE_WRITES} write it, storing {RACE_PHASE_VALUES}; "
          + ", ".join(f"{value} is {what}" for value, what
                      in sorted(RACE_PHASE_NAMED.items()))
          + f", {RACE_PHASE_FORCED_ONLY} came only from forcing the clock's "
          f"own counter, "
          + (f"{RACE_PHASE_UNSEEN} are values the code stores that no run "
             f"here reached, and "
             if RACE_PHASE_UNSEEN
             else (f"{RACE_PHASE_READ_ONLY} is read in the ROM and has "
                   f"never been watched, the rest were driven to, and "
                   if RACE_PHASE_READ_ONLY
                   else "every other value was driven to in a run, and "))
          + (f"{RACE_PHASE_SEEN_UNNAMED} was reached and still has no name"
             if RACE_PHASE_SEEN_UNNAMED
             else "every value a run reached now has one"))
    print(f"  the WALLS are laid now, not only censused: one quad per edge "
          f"whose +0x2C names a page, between the spans at +0x0C and +0x08. "
          f"Across, the span is the +0x40 shifted by log2 of the page's "
          f"height minus one over a texel's {WALL_TEXEL}, read out of the "
          f"code, and it lands on a median of a quarter or half a pass; up, "
          f"it is the +0x18 over {WALL_V_PER_TEXEL} per TEXEL and then over "
          f"the page's rows -- a form the page swap settled, since the same "
          f"wall crosses the same texels on a 256x512, a 64x128 and a "
          f"128x64 page -- measured on edge record "
          f"{WALL_V_TARGET['edge_record']} of scene "
          f"{WALL_V_TARGET['scene']}, drawn ALONE after blanking the page "
          f"of {WALL_V_TARGET['isolated_by_blanking']} edges that could "
          f"answer to the same bytes: it crosses "
          f"{WALL_V_TARGET['texels'][0]} to {WALL_V_TARGET['texels'][1]} "
          f"texels of a {WALL_V_TARGET['page_size'][1]}-row page, the same "
          f"count at two field values, two ramp bits and two frames. That "
          f"refutes {WALL_V_REFUTED_PASSES}, the last of which was this "
          f"tool's own reading of a face that belonged to another edge. "
          f"The field is still a power of two on most walls and this "
          f"constant is not -- recorded, not resolved, because a power of "
          f"two meets that test for free")
    print(f"  the lock is read too, at {EVENT_LOCK_TEST:#08x}: window plus "
          f"row greater than the discipline's counter draws EVENT IS LOCKED")

    manifest = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "track_gates": {
            "directory_hex": f"0x{GATE_DIRECTORY:07X}",
            "groups_of_five": GATE_DIRECTORY_COUNT // GATE_GROUP,
            "record_size": GATE_SIZE,
            "laws": gate_laws(tracks),
            "map": gates,
            "per_track": [{"track": t["track"], "gates_at_hex": t["gates_at_hex"],
                           "gates": len(t["gates"])} for t in tracks],
        },
        "track_groups": {
            "note": "each group of five is a header, a placement table, a run "
                    "table, a route and the gates; the header's first two "
                    "halfwords are the scene the track is laid out on",
            "laws": track_group_laws(groups),
            "map": routes,
            "per_track": [{"track": t["track"], "scene": t["scene"],
                           "route_number": t["header"]["route"],
                           "placements": len(t["placements"]),
                           "runs": len(t["route"]["runs"]),
                           "route_points": len(t["route"]["points"]),
                           "gates": len(t["gates"])} for t in groups],
        },
        "track_table": {
            "table_hex": f"0x{TRACK_TABLE:07X}",
            "record_size": TRACK_TABLE_STRIDE,
            "menus_hex": f"0x{TRACK_MENUS:07X}",
            "menu_record_size": TRACK_MENU_STRIDE,
            "note": "record g + 1 is track g of the gate directory and its "
                    "first byte is the scene; the 32 tracks are 16 circuits "
                    "twice over, one record per direction, and the menus name "
                    "the odd half",
            "laws": track_table_laws(rom, groups),
            "twins": twin_laws(rom, tracks),
            "records": track_table(rom),
            "menus": track_menus(rom),
        },
        "event_table": {
            "table_hex": f"0x{EVENT_TABLE:07X}",
            "record_size": TRACK_MENU_STRIDE,
            "records": EVENT_RECORDS,
            "note": "the career's event database, immediately before the "
                    "track menus and built the same way: a count then "
                    "(name id, track index) pairs. Five lists, and their "
                    "counts add to the eighty the profile screen counts",
            "index_hex": f"0x{EVENT_INDEX:07X}",
            "laws": event_laws(rom, event_lists(rom)),
            "index": event_index(rom),
            "lists": event_lists(rom),
            "parameters_hex": f"0x{EVENT_PARAMETERS:07X}",
            "parameter_stride": EVENT_PARAMETER_STRIDE,
            "parameter_laws": event_parameter_laws(
                rom, event_lists(rom), event_parameters(rom)),
            "parameters": event_parameters(rom),
        },
        "scene_table_hex": f"0x{SCENE_TABLE['start']:07X}",
        "sector_record_size": POLYGON_SIZE,
        "boundary_record_size": VERTEX_SIZE,
        "model": "a Doom-style sector-and-portal world: each 68-byte record is one "
                 "boundary edge of a sector, beginning with that edge's start point",
        "decoded_fields": {
            "sector": "+0x00 cumulative first edge, +0x02 corner count, "
                      "+0x04 the ceiling's texture index (0 = open sky), "
                      "+0x08 the floor's texture index, +0x0E self index, "
                      "+0x14 six Q12 halfwords, +0x26 y, +0x28 x, +0x2C z",
            "boundary +0x00": "s32 world x of this edge's start corner",
            "boundary +0x04": "s32 world z of this edge's start corner",
            "boundary +0x08": "two s16, the vertical span of the wall on this edge",
            "boundary +0x20": "s32 floor texture u, 16384 to the tile",
            "boundary +0x24": "s32 floor texture v, 16384 to the tile",
            "boundary +0x30": "u16 the sector across this edge, 0xFFFF for solid; "
                              "repeated at +0x32",
            "boundary +0x34": "two s16, the edge's outward normal, unit in Q12, the "
                              "direction to the next corner rotated clockwise",
            "boundary +0x2C": "u16 the wall's texture, 0 for no wall, into the "
                              "same directory the floor's index uses",
            "boundary +0x2F": "flag byte; bit 1, mirrored by bit 2, marks an open "
                              "portal and is never set on a solid edge",
            "boundary +0x38": "s16 floor height at this corner",
            "boundary +0x3A": "s16 the sector's ceiling, above the floor and flat "
                              "around the ring; no screen has shown it drawn",
        },
        "still_open": "+0x0C, +0x10, +0x14, +0x18, +0x28 and +0x40 are read by the "
                      "renderer but not named here. Four readings of them were "
                      "tested and refuted: +0x0C is not the neighbour's wall span, "
                      "+0x18 is not a wall texture coordinate, +0x10/+0x14 are not "
                      "an upper wall at a ceiling step, and +0x40 is not a measure "
                      "of the wall's height -- the ratio that looked like a law is "
                      "forced by the two quantisations alone",
        "inert_bytes": [{"offset_hex": f"+0x{o:02X}", "length": n} for o, n in INERT_BYTES],
        "runtime_checks": [
            "zeroing scene 2's sector table changes the attract race; the other four "
            "scenes leave it byte-identical",
            "zeroing sector 140 alone changes it; sectors 139 and 141 alone do not",
            "overwriting one field of all 1,519 boundary records in turn: every offset "
            "changes the race except +0x1C, +0x3A, +0x3C-+0x3F and +0x42, which were "
            "still identical at frames 0, 180 and 420",
            "the x half of the normal looked inert at frame 0 and changed at 180 and "
            "420: a negative at one frame is worth nothing",
            "+0x3A, the ceiling, and the sector's +0x04 leave the frame byte-identical "
            "at frames 0, 60, 180, 300 and 420, including a ceiling set level with the "
            "floor; past 420 the attract race stops being a usable instrument, so the "
            "changes it shows there were not counted",
            "zeroing the sector record's +0x08 in all 357 sectors of scene 2 changes "
            "the race; zeroing +0x04 the same way left it byte-identical at frames "
            "0, 180 and 420",
            "zeroing the texture directory record that +0x08 names for the streets "
            "-- entry 10, its own +0x08 offset alone -- garbles the street surface "
            "and leaves the buildings, the pavement, the sky and the car untouched",
            "setting the boundary record's +0x2C to 0 in all 1,519 edges of scene 2 "
            "takes every building out of the frame; setting them all to one page "
            "clads the whole city in that one facade with the geometry unchanged",
            "setting every sector's +0x04 to each of three different pages changes "
            "the frame only in rows 24-52 of the viewport, the top fifth, at frames "
            "60 and 180 alike: that is the ceiling, and 0 is open sky",
        ],
        "limits": [
            "The ceiling plane is exported from the height at +0x3A. The game draws a "
            "ceiling where +0x04 names a page, which is 31 of scene 2's 357 "
            "sectors; the rest are open sky and their lid is the data's, not "
            "the screen's.",
            "A wall is exported only on an edge with no neighbour, between the floor and "
            "the nearer end of +0x08; the far end of that pair is not interpreted.",
            "The floor's texture is named -- the sector record's +0x08 indexes the "
            "directory at 0x65A584, which extract_world_textures.py decodes -- but "
            "the GLB is still untextured: the u and v are not yet mapped onto the "
            "page the index picks.",
            "Heights are taken to grow downward, which the data supports but no screen "
            "measurement has confirmed.",
            "One scene was tied to one screen; the other four are read from the same "
            "table but not observed.",
        ],
        "scenes": entries,
    }
    path = out_dir / "track_manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("wrote", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
