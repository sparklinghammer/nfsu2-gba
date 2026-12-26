/* NOT MATCHED. Render_ClipPolygon (rom:0x14CAB0, 680 bytes): a textured
 * polygon cut to the surface's rectangle before it is drawn, called by
 * Render_DrawTexturedPolygon (src/game/render_edges.c) when the polygon's
 * clip flags (+0x1A, Render_ClassifyPolygon in render_bounds.c) are not 0.
 * Two passes: first against the rectangle's left and right (flag 1), then
 * against its top and bottom (flag 2; without it the routine ends there).
 * Each pass hands every edge of the polygon, the last closing on the first,
 * to Render_ClipEdge (0x0814C80C, src/game/render_edges.c)
 * in a 68-byte edge record on the stack, and writes the start of each edge
 * kept, and its end when the edge was cut there (answer bit 2), into the
 * pass's own IWRAM buffers: points at 0x030066A0 or 0x030066C0, texture
 * points at 0x030065F0 or 0x03006610. The polygon is then pointed at them,
 * its two index lists at 0x03006690 (0 to 7, set by engine_system.c), and
 * its count set; the answer is 4 when a pass leaves no point, else 0 (the
 * caller does not read it). A polygon without texture points keeps no
 * point: its loop does nothing. Kept so that the next try starts from it,
 * not part of the build. Written on 2026-11-26 (two-hundred-and-forty-
 * second batch, docs/NFSU2_DECOMPILATION.md); ARM C, to be compiled as
 * src/game/render_reciprocal.c is.
 *
 * What matches: the 108-byte frame and every stack slot (the edge record
 * at sp+40, then clip, indices, texIndices, the old points and texture
 * points, textured, pass, first and firstTex, in the order of the
 * declarations), the head, the pass test, the edge loop and the stores.
 * Found on the way:
 * - clip is a 32-bit local: as a u16, agbcc_arm promotes it signed
 *   (arm.h's PROMOTE_MODE) and zero-extends it by two shifts at each test;
 *   loop.c then finds those chains worth taking out of the pass loop,
 *   where the cartridge tests the spilled clip in place (tst);
 * - the pass loop is `pass = 2; while (--pass != -1)`: the cartridge
 *   derives edge.flags's 0 from the 2 (sub r2, r2, #2) and tests the new
 *   value against -1 (cmn); the y pass without its flag returns 0 at once;
 * - first is read through polygon->points directly, the old pointer kept
 *   in a register and stored to its slot after the textured block.
 * - the old points and texture points are read again after the first
 *   point is found (CSE reuses the reads made for it): the cartridge
 *   stores the old points to their slot after the textured block, and
 *   reads the texture points through polygon->texPoints for the first
 *   texture point. With both, global.c gives the 0x03006690 constant lr
 *   and the old points r0, as the cartridge does (36 lines to 20, the
 *   two-hundred-and-forty-sixth batch; the earlier climb made the first
 *   point depend on the points variable and never tried it).
 * What does not (20 lines, 688 bytes for 680): the cartridge stores the
 * new texture points before it loads the texture index list, and uses
 * that list's pointer at once; this build stores the list's pointer to
 * its slot and loads it back (8 bytes), and two reloads take other
 * registers. A climb over the pass head's, the textured block's and the
 * pass tail's orders (scratchpad gen_cab0b.py, 9 minutes) stays at 20;
 * the first texture point taken from the texPoints variable instead gives
 * 38.
 *
 * Read again in the two-hundred-and-forty-seventh batch: the cartridge
 * stores the texture index list's pointer once, after its first read
 * (where it stores the point index list's twice): a block-local pointer
 * walked for the first texture point and copied to texIndices gives that
 * single store, but global.c then gives the 0x03006690 constant r0 again,
 * which frees lr and saves the point list's reload the cartridge has (37
 * lines, 676 bytes, in every one of 2,768 orders of the textured block
 * with the old texture points kept or read in place).
 *
 * Read in the four-hundred-and-thirty-sixth batch with the dumps: where
 * the 8 bytes come from. Before sched1 (.regmove) the texture index
 * list's load (insn 126) is next to its post-incremented read (130);
 * sched1 puts the texPoints store, the pass test, the texPoints load and
 * the outTex select between them. texIndices gets no register, so reload
 * loads the list into r1 to store it to its slot, the texPoints load then
 * takes r1, and the read reloads the list from the slot. The cartridge
 * has the load right before its read (ldr r3, [r6, #12] at 0x0814CB90,
 * ldrh r2, [r3], #2 at 0x0814CB98) and reload inherits it. Every order
 * of the textured block its dependencies allow (303, the first texture
 * point from the polygon or from the texPoints variable) stays at 20
 * lines or more; even a volatile read of the list (a diagnostic, not a
 * spelling) is moved to the head of the block.
 *
 * Changed in the five-hundred-and-fourteenth batch: 18 lines (13 with
 * the registers masked), 680 bytes, the cartridge's size. sched.c
 * raises an insn that sets a register set only once (birthing_insn_p),
 * which keeps it next to its first use; texIndices is set three times
 * (the load and two post-increments). Read through a block-local
 * pointer set once, the list's load stays right before its read,
 * reload keeps it in r3 and stores the pointer once, as the cartridge
 * does; with the first texture point computed last, from the
 * texPoints variable, the 0x03006690 constant keeps lr and the old
 * points r0 (computed before the stores: 23 lines, 672 bytes).
 * All 122 orders of the block that its dependencies allow, and 594
 * with the outTex choice moved too, give 18 lines at best (scratch
 * cp514b.py, cp514c.py). Left: the block's own order. The cartridge
 * adds the first texture point to texPoints while its load is still
 * in r1; here sched1 puts the pass test between them, its reload takes
 * r1, and texPoints is reloaded from its slot (14 lines, same size).
 *
 * Tried in the five-hundred-and-fifteenth batch: the first texture
 * point computed into a block-local pointer set once and copied to
 * firstTex and texPoint (firstTex is set twice, NULL at the pass's
 * head): every order of the block its dependencies allow (616,
 * scratch cp515.py) stays at 18 lines.
 *
 * To try it: a file of its own at 0x14CAB0, its cflags.csv row as
 * render_reciprocal.c's; Render_ClipEdge is named in ghidra/symbols.csv. */
#include "global.h"

/* A vertex on screen, and in the texture (render_edges.c). */
struct RenderPoint
{
    s16 x;
    s16 y;
};

struct RenderTexPoint
{
    u16 u;
    u16 v;
};

/* The polygon being drawn (render_edges.c). */
struct RenderPolygon
{
    const struct RenderPoint *points;           /* +0x00 */
    const struct RenderTexPoint *texPoints;     /* +0x04: NULL without a texture */
    const u16 *indices;                         /* +0x08: the polygon's vertices among points */
    const u16 *texIndices;                      /* +0x0C: and among texPoints */
    u8 unknown_10[0x14 - 0x10];
    u32 count;                                  /* +0x14 */
    u8 unknown_18[0x1A - 0x18];
    u16 clip;                                   /* +0x1A: Render_ClassifyPolygon's flags */
};

/* One edge handed to Render_ClipEdge, 68 bytes: its two ends, each a place
 * and a texture place, and whether the texture places are cut too. */
struct ClipEdge
{
    s32 x0, y0, u0, v0;                         /* +0x00 */
    s32 x1, y1, u1, v1;                         /* +0x10 */
    u8 unknown_20[0x40 - 0x20];
    s32 flags;                                  /* +0x40: CLIP_TEXTURED */
};

/* The clipped polygon's points, one buffer a pass (eight points each), and
 * the index list 0 to 7 (engine_system.c). */
extern struct RenderPoint gClipPointsA[];
extern struct RenderPoint gClipPointsB[];
extern struct RenderTexPoint gClipTexPointsA[];
extern struct RenderTexPoint gClipTexPointsB[];
extern u16 gClipIndices[];

s32 Render_ClipEdge(s32 low, s32 high, struct ClipEdge *edge, s32 vertical);

#define CLIP_X          1       /* a point lies left or right of the rectangle */
#define CLIP_Y          2       /* above or below it */
#define CLIP_TEXTURED   1       /* ClipEdge.flags */
#define CLIP_END        4       /* Render_ClipEdge: the edge's end was cut too */
#define CLIP_EMPTY      4       /* no point is left */

s32 Render_ClipPolygon(const s32 *rect, struct RenderPolygon *polygon)
{
    struct ClipEdge edge;
    u32 clip;
    const u16 *indices;
    const u16 *texIndices;
    const struct RenderPoint *points;
    const struct RenderTexPoint *texPoints;
    s32 textured;
    s32 pass = 2;
    const struct RenderPoint *first;
    const struct RenderTexPoint *firstTex;
    struct RenderPoint *out = gClipPointsA;
    struct RenderTexPoint *outTex = gClipTexPointsA;

    clip = polygon->clip;
    edge.flags = 0;
    textured = polygon->texPoints != NULL;
    if (textured)
        edge.flags |= CLIP_TEXTURED;
    while (--pass != -1)
    {
        const struct RenderPoint *point;
        const struct RenderTexPoint *texPoint;
        u32 count;
        s32 n;

        if (pass == 0)
        {
            if (!(clip & CLIP_Y))
                return 0;
        }
        else if (!(clip & CLIP_X))
            continue;
        indices = polygon->indices;
        firstTex = NULL;
        first = &polygon->points[*indices++];
        if (pass == 0)
            out = gClipPointsB;
        if (textured)
        {
            /* matching: the list is read through a pointer set once, so
             * that sched1 keeps its load next to its first read */
            const u16 *list;

            if (pass == 0)
                outTex = gClipTexPointsB;
            texPoints = polygon->texPoints;
            list = polygon->texIndices;
            texIndices = list + 1;
            polygon->texIndices = gClipIndices;
            polygon->texPoints = outTex;
            firstTex = &texPoints[*list];
            texPoint = firstTex;
        }
        points = polygon->points;
        polygon->points = out;
        polygon->indices = gClipIndices;
        n = 0;
        point = first;
        count = polygon->count;
        for (; count != 0; count--)
        {
            const struct RenderPoint *from;
            const struct RenderTexPoint *fromTex;
            s32 result;

            if (!textured)
                continue;
            from = point;
            fromTex = texPoint;
            if (count == 1)
            {
                point = first;
                texPoint = firstTex;
            }
            else
            {
                point = &points[*indices++];
                texPoint = &texPoints[*texIndices++];
            }
            edge.u0 = fromTex->u;
            edge.v0 = fromTex->v;
            edge.u1 = texPoint->u;
            edge.v1 = texPoint->v;
            edge.x0 = from->x;
            edge.y0 = from->y;
            edge.x1 = point->x;
            edge.y1 = point->y;
            if (pass == 0)
                result = Render_ClipEdge(rect[1], rect[3], &edge, 1);
            else
                result = Render_ClipEdge(rect[0], rect[2], &edge, 0);
            if (result == 0)
                continue;
            out->x = edge.x0;
            out->y = edge.y0;
            outTex->u = edge.u0;
            outTex->v = edge.v0;
            n++;
            out++;
            outTex++;
            if (result & CLIP_END)
            {
                out->x = edge.x1;
                out->y = edge.y1;
                outTex->u = edge.u1;
                outTex->v = edge.v1;
                n++;
                out++;
                outTex++;
            }
        }
        polygon->count = n;
        if (n == 0)
            return CLIP_EMPTY;
    }
    return 0;
}
