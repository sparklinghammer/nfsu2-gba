/* rom:0x148884..0x148B24 -- the engine layer's clipped line (a segment of one
 * colour drawn into a byte page, cut to a rectangle first) and its rectangle
 * fill. Nothing in the cartridge calls either (no BL and no literal address),
 * like the scaled blits before it (two in src/game/engine_blit_quads.c, three
 * in src/game/asm: blit_stretch.s, blit_stretch_to_byte_page.s and the turned
 * one, blit_transform.s). Readings by the code. */
#include "global.h"
#include "engine_fill.h"
#include "geometry.h"

/* rom:0x148884 -- a line from (x0, y0) to (x1, y1) drawn in `colour` into
 * a byte page `pitch` bytes wide, clipped to `clip`: each end outside is
 * moved along the line onto the edge it crossed, first the left and right
 * edges, then the top and bottom ones; then the line is stepped
 * Bresenham's way along its longer axis, one byte a step. Nothing is
 * drawn when the whole line lies beyond one edge, or when it is a point. */
void BytePage_DrawLineClipped(u8 *pixels, s32 pitch, u8 colour, s32 x0, s32 y0, s32 x1, s32 y1,
                  const struct Window *clip)
{
    s32 left = clip->left;
    s32 right = clip->right;
    s32 top = clip->top;
    s32 bottom = clip->bottom;
    s32 dx;
    s32 dy;
    s32 adx;
    s32 ady;
    s32 stepX;
    s32 stepY;
    s32 count;
    s32 error;

    if (x0 < left && x1 < left)
        return;
    if (x0 > right && x1 > right)
        return;
    if (y0 < top && y1 < top)
        return;
    if (y0 > bottom && y1 > bottom)
        return;

    /* the ends moved onto the left and right edges */
    if (x1 != x0)
    {
        if (x0 < left)
        {
            y0 += (left - x0) * (y1 - y0) / (x1 - x0);
            x0 = left;
        }
        else if (x0 > right)
        {
            y0 += (x0 - right) * (y1 - y0) / (x0 - x1);
            x0 = right;
        }
        if (x1 < left)
        {
            y1 += (left - x1) * (y0 - y1) / (x0 - x1);
            x1 = left;
        }
        else if (x1 > right)
        {
            y1 += (x1 - right) * (y0 - y1) / (x1 - x0);
            x1 = right;
        }
    }

    /* then onto the top and bottom edges */
    if (y1 != y0)
    {
        if (y0 < top)
        {
            x0 += (top - y0) * (x1 - x0) / (y1 - y0);
            y0 = top;
        }
        else if (y0 > bottom)
        {
            x0 += (y0 - bottom) * (x1 - x0) / (y0 - y1);
            y0 = bottom;
        }
        if (y1 < top)
        {
            x1 += (top - y1) * (x0 - x1) / (y0 - y1);
            y1 = top;
        }
        else if (y1 > bottom)
        {
            x1 += (y1 - bottom) * (x0 - x1) / (y1 - y0);
            y1 = bottom;
        }
    }

    dx = x1 - x0;
    dy = y1 - y0;
    adx = dx;
    ady = dy;
    if (adx <= 0)
    {
        if (adx == 0 && ady == 0)
            return;
        adx = -adx;
    }
    if (ady < 0)
        ady = -ady;
    stepX = 1;
    if (dx < 0)
        stepX = -1;
    stepY = 1;
    if (dy < 0)
        stepY = -1;
    stepY *= pitch;
    pixels += y0 * pitch + x0;

    /* one byte a step along the longer axis; the error term says when to
     * step along the other one */
    if (adx > ady)
    {
        count = adx;
        error = adx;
        while (count > 0)
        {
            *pixels = colour;
            pixels += stepX;
            error -= ady;
            if (error <= 0)
            {
                pixels += stepY;
                error += adx;
            }
            count--;
        }
    }
    else
    {
        error = ady;
        count = ady;
        while (count > 0)
        {
            *pixels = colour;
            pixels += stepY;
            error -= adx;
            if (error <= 0)
            {
                pixels += stepX;
                error += ady;
            }
            count--;
        }
    }
}

/* rom:0x148A34 -- a rectangle of a byte page filled with `value`, a row at a
 * time: the byte fill of BytePage_FillBytes (rom:0x148EE4)
 * (src/game/engine_rect.c) inlined for each row. Nothing when the rectangle's
 * width or height is negative. */
void BytePage_FillRect(const struct Window *rect, u8 *base, s32 pitch, u32 value)
{
    s32 left = rect->left;
    s32 top = rect->top;
    s32 width = rect->right - left;
    s32 height = rect->bottom - top;

    if (width < 0 || height < 0)
        return;
    base += top * pitch;
    while (height != 0)
    {
        FillBytes(left, width, base, value);
        base += pitch;
        height--;
    }
}
