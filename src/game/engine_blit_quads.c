/* rom:0x1482F0..0x148700 -- the engine layer's two blits over a
 * four-sided shape: a picture of 8-bit texels stretched between two
 * moving edges of a halfword page, texel 0 left undrawn, stepping
 * through the picture by the reciprocal table at 0x0875B738. Nothing in
 * the cartridge calls them (no BL and no literal address). The three
 * blits around them (0x147FE8, 0x148174 and 0x148700) are attempts in
 * docs/attempts/engine_blits_08147FE8.c; the history of these two is in
 * docs/NFSU2_DECOMPILATION.md (batches 149, 412 and 503). */
#include "global.h"

extern const s32 sReciprocals[];            /* 2^24 / (n + 1) */

/* A rectangle of a page, its right and bottom edges excluded. */
struct ClipRect
{
    s32 left;
    s32 top;
    s32 right;
    s32 bottom;
};

/* A page drawn into. */
struct Surface
{
    u8 *pixels;
    const struct ClipRect *clip;
    u32 filler8;
    u32 pitch;                          /* bytes a row */
};

/* A four-sided shape: columns (or rows) `first` to `last`, the span drawn
 * in each running from `start` to `end`, both moving evenly from their
 * value at the first column to their value at the last. The edges are
 * whole texels; the blits follow them in 1/256ths. */
struct BlitQuad
{
    s32 first;
    s32 last;
    s32 startFirst;
    s32 startLast;
    s32 endFirst;
    s32 endLast;
};

/* The part of the picture drawn. */
struct BlitSource
{
    u32 x;
    u32 y;
    u32 width;
    u32 height;
};

struct ScaledBlit
{
    u8 filler0[8];
    struct Surface *target;
    const void *dest;                   /* a BlitQuad; a rectangle for the blits around */
    struct BlitSource source;
    u8 filler20[4];
    u16 rowShift;                       /* a picture row is 1 << rowShift texels */
    const u8 *texels;
};

#define BLIT_CLIPPED        (-5)            /* nothing of the shape is on the page */
#define MOST_TEXELS         0x7FFFFFF       /* a span longer than this is not drawn */

/* rom:0x1482F0 -- the picture stretched over a four-sided shape of a
 * halfword page, column pair by column pair from `first` to `last`, each
 * between the top edge (`start`) and the bottom edge (`end`). A halfword
 * is two columns: one texel is written, into its low byte. Each column
 * pair takes the picture's next row (`v`), each texel down it the next
 * texel of that row (`u`). */
s32 Blit_StretchColumns(struct ScaledBlit *blit)
{
    struct Surface *target = blit->target;
    const struct ClipRect *clip = target->clip;
    const struct BlitQuad *dest = blit->dest;
    const struct BlitSource *source = &blit->source;
    s32 left = dest->first;
    s32 right = dest->last;
    s32 top = dest->startFirst << 8;
    s32 topLast = dest->startLast << 8;
    s32 bottom = dest->endFirst << 8;
    s32 bottomLast = dest->endLast << 8;
    u32 v = source->y << 8;
    u32 sourceHeight = source->height << 8;
    u32 sourceWidth = source->width;
    s32 width = right - left;
    s32 perColumn;
    s32 pairs;
    s16 stepV;
    s32 stepTop;
    s32 stepBottom;
    u16 *column;

    if (width <= 0)
        return BLIT_CLIPPED;
    if (top >> 8 >= clip->bottom && topLast >> 8 >= clip->bottom)
        return BLIT_CLIPPED;
    if (bottom >> 8 < clip->top && bottomLast >> 8 < clip->top)
        return BLIT_CLIPPED;
    /* matching: the index goes through a variable; in place, the table's
     * address is loaded before it (asrs r0, r3, #1 at 0x08148368, then
     * the literal) */
    pairs = width >> 1;
    perColumn = sReciprocals[pairs] >> 8;
    stepV = (sourceHeight * perColumn) >> 16;
    stepTop = ((topLast - top) * perColumn) >> 16;
    stepBottom = ((bottomLast - bottom) * perColumn) >> 16;
    if (left < clip->left)
    {
        /* matching: the span is worked out before the skip and tested as a
         * value (subs r0, r6, r4 at 0x081483A6, cmp r0, #0 at 0x081483AE);
         * written in the test it becomes a comparison of the two edges */
        s32 span = right - left;
        s32 skip = clip->left - left;

        if (right < clip->left || span == 0)
            return BLIT_CLIPPED;
        v += (stepV * skip) >> 1;
        top += (stepTop * skip) >> 1;
        bottom += (stepBottom * skip) >> 1;
        left = clip->left;
        width = right - left;
    }
    if (right >= clip->right)
    {
        if (left >= clip->right)
            return BLIT_CLIPPED;
        width = clip->right - left;
    }
    /* matching: halved in place and then counted up, two statements: in
     * one expression the half is kept and the counter below starts from
     * it, where the cartridge subtracts one again (0x08148418) */
    width >>= 1;
    width++;
    column = (u16 *)target->pixels + (left >> 1);
    if (width != 0)
    {
        u32 halfPitch = target->pitch >> 1;
        u32 shift = blit->rowShift;
        u32 columnV = v;
        s32 columns = width;
        const u8 *texels = blit->texels;

        /* matching: the counter is tested against -1 after its decrement
         * (0x081484DC) and is declared before the texels: declared last it
         * ranks before the column step and takes a low register */
        while (--columns != -1)
        {
            s32 last = bottom >> 8;
            s32 first = top >> 8;
            s32 count = last - first;
            s16 stepU = ((sReciprocals[count] >> 8) * sourceWidth << 8) >> 16;
            u32 position = top;
            u32 u = source->x << 8;

            if (first < clip->top)
            {
                s32 skip = clip->top - first;

                u += stepU * skip;
                count -= skip;
                position = clip->top << 8;
            }
            if (last >= clip->bottom)
                count -= last - clip->bottom;
            count++;
            if (count >= 0 && count <= MOST_TEXELS)
            {
                u16 *out = column + (position >> 8) * halfPitch;
                const u8 *line = texels + ((columnV >> 8) << shift);

                while (count != 0)
                {
                    u8 texel = line[u >> 8];

                    if (texel != 0)
                        *(u8 *)out = texel;
                    out += halfPitch;
                    u += stepU;
                    count--;
                }
            }
            columnV += stepV;
            column++;
            top += stepTop;
            bottom += stepBottom;
        }
    }
    return 0;
}

/* rom:0x148500 -- the picture stretched over a four-sided shape of a
 * halfword page, row by row from `first` to `last`, each between the left
 * edge (`start`) and the right edge (`end`), a texel a halfword. */
s32 Blit_StretchRows(struct ScaledBlit *blit)
{
    struct Surface *target = blit->target;
    const struct ClipRect *clip = target->clip;
    const struct BlitQuad *dest = blit->dest;
    const struct BlitSource *source = &blit->source;
    s32 top = dest->first;
    s32 bottom = dest->last;
    s32 left = dest->startFirst << 8;
    s32 right = dest->endFirst << 8;
    s32 leftLast = dest->startLast << 8;
    s32 rightLast = dest->endLast << 8;
    u32 v = source->y << 8;
    u32 sourceHeight = source->height;
    u32 sourceWidth = source->width;
    s32 height = bottom - top;
    s32 perRow;
    u32 stepV32;
    s16 stepV;
    s32 stepLeft;
    s32 stepRight;
    u32 halfPitch;
    u16 *row;

    if (height <= 0)
        return BLIT_CLIPPED;
    /* matching: the two sides are one test. With a return each, as in the
     * columns' blit, the routine has 176 instructions before gcse, whose
     * expression table then has 89 buckets for the 87 of 172 to 175, and
     * the loop's temporaries are numbered in another order (the next
     * count is kept on the frame at 0x0814867C, the next right edge in r8
     * at 0x0814868C). Joining the height's test instead does the same */
    if ((left >> 8 >= clip->right && leftLast >> 8 >= clip->right)
        || (right >> 8 < clip->left && rightLast >> 8 < clip->left))
        return BLIT_CLIPPED;
    perRow = sReciprocals[height] >> 8;
    stepV32 = sourceHeight * perRow << 8;
    stepV = stepV32 >> 16;
    stepLeft = ((leftLast - left) * perRow) >> 16;
    stepRight = ((rightLast - right) * perRow) >> 16;
    if (top < clip->top)
    {
        /* matching: as in the columns' blit (subs r0, r7, r5 at 0x081485AA,
         * cmp r0, #0 at 0x081485B2) */
        s32 span = bottom - top;
        s32 skip = clip->top - top;

        if (bottom < clip->top || span == 0)
            return BLIT_CLIPPED;
        v += stepV * skip;
        left += stepLeft * skip;
        right += stepRight * skip;
        top = clip->top;
        height = bottom - top;
    }
    if (bottom >= clip->bottom)
    {
        if (top >= clip->bottom)
            return BLIT_CLIPPED;
        height = clip->bottom - top;
    }
    halfPitch = target->pitch >> 1;
    row = (u16 *)target->pixels + top * halfPitch;
    if (height > 0)
    {
        /* matching: the counter is declared first and tested against -1
         * after its decrement (0x081486DE) */
        s32 rows = height;
        u32 shift = blit->rowShift;
        const u8 *texels = blit->texels;
        u32 rowV = v;

        while (--rows != -1)
        {
            s32 last = right >> 9;
            s32 first = left >> 9;
            s32 count = last - first;
            s16 stepU = ((sReciprocals[count] >> 8) * sourceWidth << 8) >> 16;
            u32 position = left;
            u32 u = source->x << 8;

            if (left >> 8 < clip->left)
            {
                s32 skip = (clip->left >> 1) - first;

                u += stepU * skip;
                count -= skip;
                position = clip->left << 8;
            }
            if (right >> 8 >= clip->right)
                count -= (right >> 8) - clip->right >> 1;
            if (count >= 0 && count <= MOST_TEXELS)
            {
                u16 *out = row + (position >> 9);
                const u8 *line = texels + ((rowV >> 8) << shift);

                while (count != 0)
                {
                    u8 texel = line[u >> 8];

                    if (texel != 0)
                        *(u8 *)out = texel;
                    out++;
                    u += stepU;
                    count--;
                }
            }
            rowV += stepV;
            row += halfPitch;
            left += stepLeft;
            right += stepRight;
        }
    }
    return 0;
}
