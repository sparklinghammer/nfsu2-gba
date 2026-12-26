/* NOT MATCHED. Render_EmitWall (rom:0x149060, 1,360 bytes): a wall segment
 * drawn column by column (specs/NFSU2_MODEL_FORMAT.md, sections 8at and
 * 8au). The segment's two ends (swapped when its flag 2 says so) give a
 * step a column for the depth's inverse, the depth, the low and high edges
 * and, for a textured wall, u and v (through Render_DivideLong8 and
 * Render_DivideLong24); the span is cut to the view's columns (the answer
 * is -5 when nothing is left, or when a column lies too far), then each
 * column's rows are found, cut to the view's rows, its two texel columns
 * chosen through the texture's column table, and Render_DrawColumn
 * (render_column.c) draws it. The answer is 0 otherwise.
 * Render_DrawSectorWalls (render_walls.c) calls it. Kept so that the next
 * try starts from it, not part of the build. Written on 2026-11-26
 * (two-hundred-and-fortieth batch, docs/NFSU2_DECOMPILATION.md); ARM C, to
 * be compiled as src/game/render_reciprocal.c is.
 *
 * Read from the cartridge: the 224-byte frame holds an 80-byte record of
 * the span (left, right, count, the inverses and their step, the edges, the
 * depths, u and v and their steps, the textured flag) filled after the
 * clipping and never read again, and the 52-byte column structure that
 * Render_DrawColumn reads; the spilled values sit in the order of the
 * declarations below.
 * What does not match (239 lines at the right size after a hill climb over
 * fifteen groups of statements and the declarations): the cartridge spills
 * left and right and keeps the count in r8 and the low edge in r9; it has
 * one block for every "return -5" (a shared goto was tried, and the
 * products written both ways).
 *
 * To try it: a file of its own at 0x149060, its cflags.csv row as
 * render_reciprocal.c's. */
#include "global.h"

extern const s32 sReciprocals[];

s32 Render_DivideLong24(s32 value, s32 divisor);
s32 Render_DivideLong16(s32 value, s32 divisor);
s32 Render_DivideLong8(s32 value, s32 divisor);

struct ColumnTexture
{
    u8 unknown_00[0x04];
    u32 top;                    /* +0x04 */
    s32 pitch;                  /* +0x08 */
    u32 shading;             /* +0x0C */
    const u8 *nearLine;         /* +0x10 */
    const u8 *farLine;          /* +0x14 */
    s32 step;                   /* +0x18 */
    s32 nearColumn;             /* +0x1C */
    s32 farColumn;              /* +0x20 */
    u8 unknown_24[0x2C - 0x24];
    u32 mask;                   /* +0x2C */
    u8 unknown_30[0x34 - 0x30];
};

void Render_DrawColumn(const struct ColumnTexture *texture, u16 *dest, u32 v, s32 count);

struct WallSpan
{
    s32 left, right, count;
    s32 inverseStart, inverseEnd, dInverse;
    s32 lowStart, lowEnd, highStart, highEnd;
    s32 depthStart, depthEnd;
    s32 uStart, vStart, du, dv;
    s32 dDepth, dLow, dHigh;
    s32 textured;
};

struct WallSegment
{
    u16 x0;                     /* +0x00 */
    s16 x1;                     /* +0x02 */
    s16 inverse0;               /* +0x04 */
    s16 inverse1;               /* +0x06 */
    s16 low0;                   /* +0x08 */
    s16 low1;                   /* +0x0A */
    s16 high0;                  /* +0x0C */
    s16 high1;                  /* +0x0E */
    s32 depth0;                 /* +0x10 */
    s32 depth1;                 /* +0x14 */
    s32 u0;                     /* +0x18 */
    s32 v0;                     /* +0x1C */
    s32 u1;                     /* +0x20 */
    s32 v1;                     /* +0x24 */
    u8 unknown_28[0x30 - 0x28];
    u16 flags;                  /* +0x30 */
};

struct WallSurface
{
    u16 *pixels;                /* +0x00 */
    u8 unknown_04[0x0C - 0x04];
    u32 pitch;                  /* +0x0C */
    u8 unknown_10[0x14 - 0x10];
    u32 shading;                /* +0x14 */
};

struct WallDraw
{
    u8 unknown_00[0x08];
    const struct WallSurface *surface;  /* +0x08 */
    const struct WallSegment *wall;     /* +0x0C */
    u8 unknown_10[0x24 - 0x10];
    u16 widthShift;             /* +0x24 */
    u16 heightShift;            /* +0x26 */
    u32 texels;                 /* +0x28 */
};

struct WallWorld
{
    u32 texels;                 /* +0x00 */
    u8 unknown_04[0xE2 - 0x04];
    u16 left;                   /* +0xE2 */
    u16 right;                  /* +0xE4 */
    u16 top;                    /* +0xE6 */
    u16 bottom;                 /* +0xE8 */
};

struct WallTexture
{
    u8 unknown_00[0x04];
    u32 columns;                /* +0x04 */
};

s32 Render_EmitWall(const struct WallDraw *draw, const struct WallWorld *world, u32 flags, const struct WallTexture *texture)
{
    struct WallSpan span;
    struct ColumnTexture column;
    s32 left;
    s32 right;
    s32 dInverse;
    s32 lowEnd;
    s32 highEnd;
    s32 lowStart;
    s32 depthEnd;
    s32 uStart;
    s32 vStart;
    s32 du;
    s32 dv;
    const u8 *columns;
    s32 dLow;
    s32 dHigh;
    s32 heightShift;
    u32 texels;
    u32 mask;
    s32 textured;
    u16 *dest;
    s32 dDepth;
    u32 top;
    s32 depthStart;
    s32 row;
    const struct WallSurface *surface = draw->surface;
    const struct WallSegment *wall = draw->wall;
    s32 count;
    s32 inverseStart;
    s32 inverseEnd;
    s32 highStart;

    dest = surface->pixels;
    right = (wall->x1 + 1) >> 1;
    left = (s16)wall->x0 >> 1;
    count = right - left;
    textured = flags & 0x80;
    texels = draw->texels;
    columns = (const u8 *)(world->texels + texture->columns);
    if (count <= 1)
        return -5;
    column.pitch = surface->pitch >> 1;
    column.shading = surface->shading;
    heightShift = draw->heightShift;
    column.mask = (1 << heightShift) - 1;
    mask = (1 << draw->widthShift) - 1;
    span.textured = textured;
    if (wall->flags & 2)
    {
        inverseStart = wall->inverse1;
        inverseEnd = wall->inverse0;
        depthStart = wall->depth1;
        highEnd = wall->high0 << 14;
        depthEnd = wall->depth0;
        lowEnd = wall->low0 << 14;
        lowStart = wall->low1 << 14;
        highStart = wall->high1 << 14;
    }
    else
    {
        inverseEnd = wall->inverse1;
        depthStart = wall->depth0;
        depthEnd = wall->depth1;
        inverseStart = wall->inverse0;
        lowStart = wall->low0 << 14;
        lowEnd = wall->low1 << 14;
        highStart = wall->high0 << 14;
        highEnd = wall->high1 << 14;
    }
    depthStart = Render_DivideLong8(depthStart, inverseStart);
    depthEnd = Render_DivideLong8(depthEnd, inverseEnd);
    dDepth = Render_DivideLong24(depthEnd - depthStart, count);
    if (textured)
    {
        uStart = Render_DivideLong8(wall->u0, inverseStart);
        vStart = Render_DivideLong8(wall->v0, inverseStart);
        du = Render_DivideLong24(Render_DivideLong8(wall->u1, inverseEnd) - uStart, count);
        dv = Render_DivideLong24(Render_DivideLong8(wall->v1, inverseEnd) - vStart, count);
    }
    inverseStart = sReciprocals[inverseStart] << 8;
    inverseEnd = sReciprocals[inverseEnd] << 8;
    dInverse = Render_DivideLong24(inverseEnd - inverseStart, count);
    dLow = Render_DivideLong24(lowEnd - lowStart, count);
    dHigh = Render_DivideLong24(highEnd - highStart, count);
    if (left < world->left >> 1)
    {
        s32 edge = world->left >> 1;
        s32 cut;

        if (right < edge)
            return -5;
        cut = edge - left;
        depthStart += cut * dDepth;
        inverseStart += cut * dInverse;
        lowStart += cut * dLow;
        highStart += cut * dHigh;
        uStart += cut * du;
        count = right - edge;
        left = edge;
        vStart += cut * dv;
    }
    if (right > world->right >> 1)
    {
        s32 edge = world->right >> 1;

        if (left > edge)
            return -5;
        right = edge;
        count = edge - left;
    }
    if (count <= 1)
        return -5;
    span.left = left;
    span.right = right;
    span.count = count;
    span.inverseStart = inverseStart;
    span.dDepth = dDepth;
    span.inverseEnd = inverseEnd;
    span.dInverse = dInverse;
    span.highStart = highStart;
    span.lowEnd = lowEnd;
    span.depthStart = depthStart;
    span.highEnd = highEnd;
    span.lowStart = lowStart;
    span.depthEnd = depthEnd;
    span.uStart = uStart;
    span.vStart = vStart;
    span.du = du;
    span.dv = dv;
    span.dLow = dLow;
    span.dHigh = dHigh;
    dest += left;
    for (; count != 0; count--)
    {
        s32 rows = ((highStart + 0x3FFF) >> 14) - (lowStart >> 14);
        s32 index = inverseStart >> 12;
        s32 mid = (inverseStart + (dInverse >> 1)) >> 12;
        s32 step;
        u32 v;

        top = lowStart;
        row = lowStart >> 14;
        if ((u32)index >= 0x6000)
            return -5;
        column.nearColumn = sReciprocals[index] * (depthStart >> 4) >> 23;
        column.farColumn = sReciprocals[mid] * ((depthStart + (dDepth >> 1)) >> 4) >> 23;
        if (textured)
        {
            v = sReciprocals[index] * (uStart >> 4) >> 8;
            step = Render_DivideLong24((vStart * sReciprocals[index] >> 12) - v, rows);
        }
        else
        {
            v = wall->u0 << 8;
            step = Render_DivideLong16(wall->v0, rows);
        }
        if (lowStart < world->top << 14)
        {
            s32 cut;

            top = world->top << 14;
            cut = (top >> 14) - row;
            rows -= cut;
            v += step * cut;
        }
        if (highStart >= world->bottom << 14)
            rows = rows - 1 - ((highStart >> 14) - world->bottom);
        if (rows > 0)
        {
            column.nearLine = (const u8 *)(texels + (columns[column.nearColumn & mask] << heightShift));
            column.farLine = (const u8 *)(texels + (columns[column.farColumn & mask] << heightShift));
            column.step = step;
            column.top = top;
            Render_DrawColumn(&column, dest, v, rows);
        }
        inverseStart += dInverse;
        depthStart += dDepth;
        lowStart += dLow;
        uStart += du;
        vStart += dv;
        dest++;
        highStart += dHigh;
    }
    return 0;
}
