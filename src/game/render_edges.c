/* rom:0x14C1A4..0x14CAB0 -- a textured polygon in the ARM renderer: its
 * two sides, each routine stepping to its side's next edge and writing
 * where it starts and how x, u and v change a row, and the routine that
 * draws the polygon row after row between them, its spans by
 * Render_DrawSpan8 (render_span8.c); then one edge of a polygon cut to a
 * band of the screen, for the polygon's clipping. ARM C, compiled as
 * render_reciprocal.c is (src/cflags.csv). The two sides are one routine
 * written twice, the index of the vertex going down on the right and up on
 * the left. */
#include "global.h"
#include "render.h"

/* The edge written, and the polygon's progress. */
extern s32 gEdgesLeft;                      /* edges left */
extern s32 gEdgeVertex;                     /* this side's vertex */
extern s32 gEdgeRows;                       /* the edge's height in rows */
extern s32 gEdgeX;                          /* its x, in 1/65536ths */
extern s32 gEdgeDx;                         /* the change of x a row */
extern s32 gEdgeDu;                         /* the change of u a row */
extern s32 gEdgeDv;                         /* the change of v a row */

#define TEX_SHIFT   7       /* u and v are in 1/128ths of the texture, then in 1/256ths of a
                               texel */

/* 0x0814CAB0, asm/render_clip_polygon.s */
void Render_ClipPolygon(const struct Window *window, struct Polygon *polygon);

/* One edge of a polygon, 68 bytes (Render_ClipPolygon builds it on its
 * stack): its two ends, each a place (x, y) and a texture place (u, v). */
struct ClipEdge
{
    s32 x0, y0, u0, v0;                         /* +0x00 */
    s32 x1, y1, u1, v1;                         /* +0x10 */
    u8 unknown_20[0x40 - 0x20];
    s32 flags;                                  /* +0x40: CLIP_TEXTURED */
};

#define CLIP_TEXTURED       1       /* ClipEdge.flags: the texture places are cut too */
#define CLIP_KEPT           1       /* Render_ClipEdge's answer: some of the edge is left */
#define CLIP_START_CUT      2
#define CLIP_END_CUT        4

/* rom:0x14C1A4 -- the next edge of the right side: the vertices gone through down
 * until one lies lower than where the side is; 1 when the edge is written,
 * -1 when no edge is left or the side turns back up.
 * matching: the vertices are reached through pointers to their records,
 * and both reasons to stop are in one test. */
s32 Render_NextRightEdge(const struct TexturedDraw *draw)
{
    s32 widthShift = draw->widthShift;
    u32 textureHeight = draw->textureHeight;
    const struct Polygon *polygon = draw->shape.polygon;
    s32 index = gEdgeVertex;
    const struct ScreenPoint *points = polygon->points;
    s32 count = polygon->count;
    const u16 *indices = polygon->indices;
    s32 edges = gEdgesLeft;
    const struct ScreenPoint *to = &points[indices[index]];
    s32 top = to->y;
    s32 previous;
    s32 height;
    s32 inverse, dx, u, du;
    u32 v;
    s32 dv;
    const struct ScreenPoint *from;
    const struct TexPoint *texFrom;
    const struct TexPoint *texTo;

    for (;;)
    {
        previous = index;
        index--;
        if (index < 0)
            index += count;
        if (--edges < 0 || (to = &points[indices[index]], height = to->y - top) < 0)
            return -1;
        if (height > 0)
            break;
    }
    inverse = sReciprocals[height] >> 8;
    from = &points[indices[previous]];
    dx = (to->x - from->x) * inverse;
    texTo = &polygon->texPoints[polygon->texIndices[index]];
    texFrom = &polygon->texPoints[polygon->texIndices[previous]];
    u = texFrom->u << widthShift >> TEX_SHIFT;
    du = ((texTo->u << widthShift >> TEX_SHIFT) - u) * inverse;
    v = texFrom->v * textureHeight >> TEX_SHIFT;
    dv = ((texTo->v * textureHeight >> TEX_SHIFT) - v) * inverse;
    gEdgesLeft = edges;
    gEdgeVertex = index;
    gEdgeRows = height;
    gEdgeX = from->x << 16;
    gSpanU = u;
    gEdgeDx = dx;
    gSpanV = v;
    gEdgeDu = du >> 16;
    gEdgeDv = dv >> 16;
    return 1;
}

/* rom:0x14C374 -- the next edge of the left side: the vertices gone through up
 * until one lies lower than where the side is; 1 when the edge is written,
 * -1 when no edge is left or the side turns back up.
 * matching: the vertices are reached through pointers to their records,
 * and both reasons to stop are in one test;
 * the count is read again for the comparison, unsigned as the polygon's is. */
s32 Render_NextLeftEdge(const struct TexturedDraw *draw)
{
    s32 widthShift = draw->widthShift;
    u32 textureHeight = draw->textureHeight;
    s32 index = gEdgeVertex;
    s32 edges = gEdgesLeft;
    const struct Polygon *polygon = draw->shape.polygon;
    const struct ScreenPoint *points = polygon->points;
    const u16 *indices = polygon->indices;
    s32 count = polygon->count;
    const struct ScreenPoint *to = &points[indices[index]];
    s32 top = to->y;
    s32 previous;
    s32 height;
    s32 inverse, dx, u, du;
    u32 v;
    s32 dv;
    const struct ScreenPoint *from;
    const struct TexPoint *texFrom;
    const struct TexPoint *texTo;

    for (;;)
    {
        previous = index;
        index++;
        if (index >= polygon->count)
            index -= count;
        if (--edges < 0 || (to = &points[indices[index]], height = to->y - top) < 0)
            return -1;
        if (height > 0)
            break;
    }
    inverse = sReciprocals[height] >> 8;
    from = &points[indices[previous]];
    dx = (to->x - from->x) * inverse;
    texTo = &polygon->texPoints[polygon->texIndices[index]];
    texFrom = &polygon->texPoints[polygon->texIndices[previous]];
    u = texFrom->u << widthShift >> TEX_SHIFT;
    du = ((texTo->u << widthShift >> TEX_SHIFT) - u) * inverse;
    v = texFrom->v * textureHeight >> TEX_SHIFT;
    dv = ((texTo->v * textureHeight >> TEX_SHIFT) - v) * inverse;
    gEdgesLeft = edges;
    gEdgeVertex = index;
    gEdgeRows = height;
    gEdgeX = from->x << 16;
    gSpanU = u;
    gEdgeDx = dx;
    gSpanV = v;
    gEdgeDu = du >> 16;
    gEdgeDv = dv >> 16;
    return 1;
}

/* rom:0x14C548 -- the polygon drawn: clipped to the surface's rectangle
 * when one of its points lies outside (nothing when none is inside), then
 * from its top point down, a row at a time, between the right side and the
 * left one; each side takes its next edge when its rows run out, and the
 * drawing ends when either has none left. Render_ModelEnd (render_model.c)
 * calls it for each polygon of a model that faces the eye.
 * matching: each side's values are declared with their steps, the right
 * side first, then the vertices, the rows left, the row and the pitch (the
 * order of the cartridge's stack slots). */
void Render_DrawTexturedPolygon(const struct TexturedDraw *draw)
{
    const struct RaceScreen *surface = draw->screen;
    struct Polygon *polygon = draw->shape.polygon;
    s32 rightX, rightDx, rightU, rightDu, rightV, rightDv;
    s32 leftX, leftDx, leftU, leftDu, leftV, leftDv;
    s32 rightIndex, leftIndex;
    s32 rightRows, leftRows;
    u8 *row;
    s32 pitch;
    s32 top, first;
    u16 clip;

    pitch = surface->width;
    clip = polygon->clip = Render_ClassifyPolygon(surface->window, polygon);
    if (clip == OFF_SCREEN)
        return;
    if (clip != 0)
        Render_ClipPolygon(surface->window, polygon);
    first = Render_TopPoint(polygon->indices, polygon->points, polygon->count, &top);
    row = surface->pixels + top * pitch;
    leftRows = 0;
    gEdgesLeft = polygon->count;
    rightRows = 0;
    leftIndex = first;
    rightIndex = first;
    gTextureRowShift = draw->widthShift;
    for (;;)
    {
        if (--rightRows <= 0)
        {
            gEdgeVertex = rightIndex;
            if (Render_NextRightEdge(draw) < 0)
                return;
            rightU = gSpanU;
            rightV = gSpanV;
            rightIndex = gEdgeVertex;
            rightX = gEdgeX;
            rightDx = gEdgeDx;
            rightDu = gEdgeDu;
            rightDv = gEdgeDv;
            rightRows = gEdgeRows;
        }
        if (--leftRows <= 0)
        {
            gEdgeVertex = leftIndex;
            if (Render_NextLeftEdge(draw) < 0)
                return;
            leftU = gSpanU;
            leftV = gSpanV;
            leftX = gEdgeX;
            leftIndex = gEdgeVertex;
            leftDx = gEdgeDx;
            leftDu = gEdgeDu;
            leftDv = gEdgeDv;
            leftRows = gEdgeRows;
        }
        if (rightX > leftX)
        {
            s32 start = leftX >> 16;
            s32 count = ((rightX + 0xFFFF) >> 16) - start;    /* the right end rounded up */

            if (count != 0)
            {
                s32 inverse = sReciprocals[count] >> 8;
                s32 du = (rightU - leftU) * inverse;
                s32 dv = (rightV - leftV) * inverse;

                gSpanU = leftU;
                gSpanV = leftV;
                gSpanDu = du >> 16;
                gSpanDv = dv >> 16;
                Render_DrawSpan8(draw->texture, row + start, count);
            }
        }
        rightX += rightDx;
        rightU += rightDu;
        rightV += rightDv;
        leftX += leftDx;
        leftU += leftDu;
        leftV += leftDv;
        row += pitch;
    }
}

/* rom:0x14C80C -- one edge of a polygon cut to a band of the screen, for
 * Render_ClipPolygon (0x0814CAB0, asm/render_clip_polygon.s).
 * low and high are the band's bounds (the rectangle's left and right, or its
 * top and bottom when vertical is set); the coordinate across the band (a:
 * x, or y when vertical) is compared with them, and an end beyond one is
 * moved onto it, the other coordinate (b) and, for a textured edge, the
 * texture places (c and d) moved the same fraction of the way, through the
 * reciprocal table. 0 when the whole edge lies beyond one bound, else
 * CLIP_KEPT with CLIP_START_CUT and CLIP_END_CUT for the ends cut.
 * matching: the locals are declared in the frame's order, from the top; the
 * fraction is one variable for both ends (it keeps r0, which leaves a0 r4
 * and puts clipped on the stack); the length is worked out before the cut,
 * the texture places are read c0, d0, c1, d1, and the start's answer bit is
 * set before clipped is cleared. */
s32 Render_ClipEdge(s32 low, s32 high, struct ClipEdge *edge, s32 vertical)
{
    s32 a0, a1, b0, b1, c0, c1, d0, d1;
    s32 result = CLIP_KEPT;
    s32 textured;
    s32 length;
    s32 cut;
    s32 clipped = 0;
    s32 f;

    textured = edge->flags & CLIP_TEXTURED;
    if (vertical)
    {
        a0 = edge->y0;
        b0 = edge->x0;
        b1 = edge->x1;
        a1 = edge->y1;
        c0 = edge->v0;
        d0 = edge->u0;
        c1 = edge->v1;
        d1 = edge->u1;
    }
    else
    {
        a0 = edge->x0;
        b0 = edge->y0;
        a1 = edge->x1;
        b1 = edge->y1;
        c0 = edge->u0;
        d0 = edge->v0;
        c1 = edge->u1;
        d1 = edge->v1;
    }

    /* The start. */
    if (a0 < low)
    {
        if (a1 < low)
            return 0;
        clipped = 1;
        length = a1 - a0;
        cut = low - a0;
        a0 = low;
    }
    else if (a0 > high)
    {
        if (a1 > high)
            return 0;
        clipped = 1;
        length = a0 - a1;
        cut = a0 - high;
        a0 = high;
    }
    if (clipped)
    {
        f = cut * (sReciprocals[length] >> 8);
        b0 += (b1 - b0) * f >> 16;
        if (vertical)
        {
            edge->x0 = b0;
            edge->y0 = a0;
        }
        else
        {
            edge->x0 = a0;
            edge->y0 = b0;
        }
        if (textured)
        {
            c0 += (c1 - c0) * f >> 16;
            d0 += (d1 - d0) * f >> 16;
            if (vertical)
            {
                edge->u0 = d0;
                edge->v0 = c0;
            }
            else
            {
                edge->u0 = c0;
                edge->v0 = d0;
            }
        }
        result |= CLIP_START_CUT;
        clipped = 0;
    }

    /* The end. */
    if (a1 < low)
    {
        clipped = 1;
        length = a0 - a1;
        cut = low - a1;
        a1 = low;
    }
    else if (a1 > high)
    {
        clipped = 1;
        length = a1 - a0;
        cut = a1 - high;
        a1 = high;
    }
    if (clipped)
    {
        f = cut * (sReciprocals[length] >> 8);
        b1 += (b0 - b1) * f >> 16;
        if (vertical)
        {
            edge->x1 = b1;
            edge->y1 = a1;
        }
        else
        {
            edge->x1 = a1;
            edge->y1 = b1;
        }
        if (textured)
        {
            c1 += (c0 - c1) * f >> 16;
            d1 += (d0 - d1) * f >> 16;
            if (vertical)
            {
                edge->u1 = d1;
                edge->v1 = c1;
            }
            else
            {
                edge->u1 = c1;
                edge->v1 = d1;
            }
        }
        result |= CLIP_END_CUT;
    }
    return result;
}
