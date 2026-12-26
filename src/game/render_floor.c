/* rom:0x14BB00..0x14C038 -- the floors and ceilings of the ARM renderer: a
 * row, the texture's place worked out again every sixteen texels, with
 * perspective, and the texels between drawn evenly by Render_DrawFlatSpan
 * (specs/NFSU2_MODEL_FORMAT.md, section 8q); and a sector's floor or
 * ceiling drawn row after row between its two sides. ARM C, compiled as
 * render_reciprocal.c is (src/cflags.csv). */
#include "global.h"
#include "render.h"

/* A row to draw, and the span being drawn (render_flat.c): u, v and the
 * four after them are the row's two ends when it starts, and the span's
 * place and steps from its first span on. */
struct FloorRow
{
    s32 shift;                  /* +0x00 */
    u32 uMask;                  /* +0x04 */
    u32 vMask;                  /* +0x08 */
    u8 unknown_0C[0x10 - 0x0C];
    s32 scale;                  /* +0x10: the part of the row a span is */
    const u8 *texture;          /* +0x14 */
    u8 *dest;                   /* +0x18 */
    s32 count;                  /* +0x1C: the row's texels, then the span's */
    s32 u;                      /* +0x20 */
    s32 v;                      /* +0x24 */
    s32 du;                     /* +0x28: the depth's inverse at the row's start */
    s32 dv;                     /* +0x2C: u at the row's end */
    s32 vEnd;                   /* +0x30 */
    s32 inverseEnd;             /* +0x34 */
    s32 uOffset;                /* +0x38 */
    s32 vOffset;                /* +0x3C */
};

#define SPAN        16          /* texels in a span */

/* rom:0x14BB00 -- the row, span after span; the last one is as long as what
 * is left.
 * matching: the place before is kept in a variable for u and one for v. */
void Render_DrawFloorRow(struct FloorRow *row)
{
    s32 scale = row->scale;
    s32 inverse = row->du;
    s32 inverseStep = (s64)(row->inverseEnd - inverse) * scale >> 12;
    s32 u = row->u;
    s32 du = (row->dv - u >> 8) * scale >> 4;
    s32 v = row->v;
    s32 dv = (row->vEnd - v >> 8) * scale >> 4;
    s32 depth = sReciprocals[inverse >> 4];
    s32 texU = (u >> 8) * depth >> 4;
    s32 texV = (v >> 8) * depth >> 4;
    s32 count = row->count;

    row->count = SPAN;
    for (; count > 0; count -= SPAN)
    {
        s32 oldU, oldV;

        inverse += inverseStep;
        u += du;
        v += dv;
        depth = sReciprocals[inverse >> 4];
        oldU = texU;
        texU = (u >> 8) * depth >> 4;
        row->u = oldU + row->uOffset;
        row->du = texU - oldU >> 4;
        oldV = texV;
        texV = (v >> 8) * depth >> 4;
        row->v = oldV + row->vOffset;
        row->dv = texV - oldV >> 4;
        if (count < SPAN)
            row->count = count;
        Render_DrawFlatSpan((const struct Span *)row);
        row->dest += 2 * SPAN;
    }
}

s32 Render_NextFlatEdge(struct FlatSide *side, s32 reversed, s32 left);

#define LONG_SPAN       32      /* longer spans get perspective every SPAN texels */
#define FLAT_SHIFT      17      /* x is in 1/65536ths of a pixel, two pixels a texel */

/* rom:0x14BC60 -- a sector's floor or ceiling: its polygon gone through from
 * its top point down a row at a time, between the side on the left and the
 * one on the right (Render_NextFlatEdge, the second and third arguments
 * choosing the direction round the polygon), until the view's bottom row.
 * A long span is drawn with perspective by Render_DrawFloorRow, a short one
 * evenly between its two ends by Render_DrawFlatSpan. Render_DrawBox
 * (render_box.c) calls it, the last argument 0 for a floor and 1
 * for a ceiling.
 * matching: the arguments unused1 and unused2 are passed and never read;
 * the view's bottom row and the end of the rows are one variable; each pair
 * of values is declared left then right, in the order of the cartridge's
 * stack slots; the short span's fields are written through a pointer. */
void Render_DrawFlat(const struct TexturedDraw *draw, const struct World *world,
                     const struct TextureAnimation *plane, s32 unused1, s32 unused2, s32 ceiling)
{
    struct FloorRow row;
    struct FlatSide side;
    s32 top;
    struct FloorRow *span = &row;
    s32 leftX, rightX;
    s32 leftRows, rightRows;
    s32 leftIndex, rightIndex;
    s32 leftDx, rightDx;
    s32 pitch;
    u32 bottom;
    s32 leftDu, rightDu;
    s32 leftU, rightU;
    s32 leftDv, rightDv;
    s32 leftV, rightV;
    s32 leftDw, rightDw;        /* w is the depth's inverse */
    s32 leftW, rightW;
    s32 uOffset, vOffset;
    u8 *dest;
    const struct RaceScreen *screen;

    bottom = world->boxBottom;
    side.points = &world->flatPoints[world->firstFlatPoint];
    side.count = world->flatPointCount;
    side.edges = world->flatPointCount;
    side.top = world->boxTop;
    side.bottom = bottom;
    screen = draw->screen;
    side.screen = screen;
    dest = screen->pixels;
    uOffset = plane->scrollX << 7;
    vOffset = plane->scrollY << 7;
    pitch = screen->width;
    leftIndex = Render_FlatTopPoint(&side, &top);
    if (leftIndex == NOT_DRAWN)
        return;
    bottom = (u32)(dest + bottom * pitch);
    row.vOffset = vOffset;
    row.uOffset = uOffset;
    row.shift = draw->widthShift;
    row.uMask = (1 << (draw->widthShift + 15)) - 1;
    row.vMask = ((1 << draw->textureHeight) - 1) << draw->widthShift;
    row.texture = draw->texture;
    rightIndex = leftIndex;
    leftRows = rightRows = 0;
    dest += top * pitch;
    do
    {
        if (--leftRows <= 0)
        {
            side.index = leftIndex;
            if (!Render_NextFlatEdge(&side, 1, ceiling))
                return;
            leftX = side.x;
            leftRows = side.height;
            leftDx = side.dx;
            leftDu = side.du;
            leftDv = side.dv;
            leftDw = side.dInverseDepth;
            leftU = side.u;
            leftV = side.v;
            leftIndex = side.index;
            dest = side.row;
            leftW = side.inverseDepth;
        }
        if (--rightRows <= 0)
        {
            side.index = rightIndex;
            if (!Render_NextFlatEdge(&side, 0, ceiling))
                return;
            rightX = side.x;
            rightRows = side.height;
            rightDx = side.dx;
            dest = side.row;
            rightDu = side.du;
            rightDv = side.dv;
            rightDw = side.dInverseDepth;
            rightU = side.u;
            rightV = side.v;
            rightW = side.inverseDepth;
            rightIndex = side.index;
        }
        {
            s32 start = leftX >> FLAT_SHIFT;
            s32 count = ((rightX + (1 << FLAT_SHIFT) - 1) >> FLAT_SHIFT) - start;

            if (count > 0)
            {
                s32 inverse = sReciprocals[count] >> 8;

                if (count > LONG_SPAN)
                {
                    row.u = leftU;
                    row.dv = rightU;
                    row.v = leftV;
                    row.du = leftW;
                    row.scale = inverse;
                    row.count = count;
                    row.vEnd = rightV;
                    row.inverseEnd = rightW;
                    row.dest = dest + start * 2;
                    Render_DrawFloorRow(&row);
                }
                else
                {
                    s32 depth = sReciprocals[rightW >> 4];
                    s32 uEnd = (rightU >> 8) * depth;
                    s32 vEnd = (rightV >> 8) * depth;
                    s32 uStart, vStart;

                    depth = sReciprocals[leftW >> 4];
                    uStart = (leftU >> 8) * depth >> 4;
                    vStart = (leftV >> 8) * depth >> 4;
                    span->dest = dest + start * 2;
                    span->count = count;
                    span->u = uStart + uOffset;
                    span->du = ((uEnd >> 4) - uStart >> 8) * inverse >> 8;
                    span->v = vStart + vOffset;
                    span->dv = ((vEnd >> 4) - vStart >> 8) * inverse >> 8;
                    Render_DrawFlatSpan((const struct Span *)&row);
                }
            }
        }
        leftX += leftDx;
        rightX += rightDx;
        leftU += leftDu;
        leftV += leftDv;
        leftW += leftDw;
        rightU += rightDu;
        rightV += rightDv;
        rightW += rightDw;
        dest += pitch;
    } while ((u32)dest < bottom);
}
