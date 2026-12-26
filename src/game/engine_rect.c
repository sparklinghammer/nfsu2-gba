/* rom:0x148D74..0x148F74 -- the engine layer's plain copies and fills: words, rectangles
 * of halfwords and of words, a fill eight words a turn, a line of bytes, and a fill of
 * bytes. Nothing in the cartridge calls the copies or the fill; the rectangle copy of
 * halfwords and the line are called from the game at 0x08118800..0x0811C200. The texel
 * drawers before them (Picture_DrawKeyed, rom:0x148BD8, Picture_DrawKeyedClipped
 * (rom:0x148C6C)) are the end of src/game/engine_picture.c. */
#include "global.h"
#include "pictures.h"

/* rom:0x148D74 -- `count` words copied. */
void Words_Copy(u32 *destination, const u32 *source, u32 count)
{
    while (count != 0)
    {
        *destination++ = *source++;
        count--;
    }
}

/* rom:0x148D88 -- a rectangle of halfwords copied: `width` and the two
 * pitches in bytes, `height` rows. */
void Rect_CopyHalfwords(u16 *destination, const u16 *source, s32 width, s32 height, s32 sourcePitch,
                        s32 destinationPitch)
{
    sourcePitch >>= 1;
    destinationPitch >>= 1;
    width >>= 1;
    for (; height != 0; height--)
    {
        const u16 *from = source;
        u16 *to = destination;
        s32 count = width;

        while (count != 0)
        {
            *to++ = *from++;
            count--;
        }
        source += sourcePitch;
        destination += destinationPitch;
    }
}

/* rom:0x148DDC -- the same in words. */
void Rect_CopyWords(u32 *destination, const u32 *source, s32 width, s32 height, s32 sourcePitch,
                  s32 destinationPitch)
{
    sourcePitch >>= 2;
    destinationPitch >>= 2;
    width >>= 2;
    while (height != 0)
    {
        const u32 *from = source;
        u32 *to = destination;
        s32 count = width;

        height--;
        while (count != 0)
        {
            *to++ = *from++;
            count--;
        }
        source += sourcePitch;
        destination += destinationPitch;
    }
}

/* rom:0x148E28 -- `value` written over `words` words, eight a turn (the
 * odd words past a multiple of eight are left). */
void Words_FillByEight(u32 *destination, u32 value, u32 words)
{
    words >>= 3;
    while (words != 0)
    {
        *destination++ = value;
        *destination++ = value;
        *destination++ = value;
        *destination++ = value;
        *destination++ = value;
        *destination++ = value;
        *destination++ = value;
        *destination++ = value;
        words--;
    }
}

/* rom:0x148E48 -- a line of `colour` bytes from (x0, y0) to (x1, y1) in a
 * page `pitch` bytes wide, by Bresenham's steps: along the longer axis
 * one byte a step, across it when the error runs out. The end point is
 * not drawn; nothing is for a single point. */
void BytePage_DrawLine(u8 *destination, s32 pitch, u8 colour, s32 x0, s32 y0, s32 x1, s32 y1)
{
    s32 dx = x1 - x0;
    s32 dy = y1 - y0;
    s32 width = dx;
    s32 height = dy;
    s32 stepX;
    s32 stepY;
    s32 error;
    s32 count;

    if (width <= 0)
    {
        if (width == 0 && height == 0)
            return;
        width = -width;
    }
    if (height < 0)
        height = -height;
    stepX = 1;
    if (dx < 0)
        stepX -= 2;
    stepY = 1;
    if (dy < 0)
        stepY -= 2;
    stepY = pitch * stepY;
    destination += pitch * y0 + x0;
    if (width > height)
    {
        count = width;
        error = count;
        while (count > 0)
        {
            *destination = colour;
            destination += stepX;
            error -= height;
            if (error <= 0)
            {
                destination += stepY;
                error += width;
            }
            count--;
        }
    }
    else
    {
        error = height;
        count = height;
        while (count > 0)
        {
            *destination = colour;
            destination += stepY;
            error -= width;
            if (error <= 0)
            {
                destination += stepX;
                error += height;
            }
            count--;
        }
    }
}

/* rom:0x148EE4 -- `count` bytes from `base + offset` set to `value`'s bytes,
 * written as if the page took halfwords: an odd first byte merged with the
 * halfword's other byte, a second byte by itself when the offset is two past
 * a word, whole words, then a byte for each halfword left and an odd last
 * byte merged the same way. The stores are bytes, so the two merges keep only
 * the byte written; the masks stay variables, as the cartridge keeps them in
 * r8 and r9. The rectangle fill (BytePage_FillRect, rom:0x148A34,
 * src/game/engine_line.c) repeats this body for each row, through
 * include/engine_fill.h's inline copy of it. */
void BytePage_FillBytes(s32 offset, s32 count, u8 *base, u32 value)
{
    u32 highMask;
    u32 lowMask;
    u32 high;
    u32 low;
    u8 *at;
    u32 *word;
    s32 words;

    if (count <= 0)
        return;
    /* matching: the masks set after the test, in registers of their own */
    highMask = 0xFF00;
    lowMask = 0xFF;
    high = value & highMask;
    low = value & lowMask;
    at = base + offset;
    if (offset & 1)
    {
        *at = (*at & lowMask) | high;
        at++;
        if (--count <= 0)
            return;
        offset++;
    }
    if ((offset >> 1) & 1)
    {
        *at = value;
        at++;
        count -= 2;
        if (count <= 0)
            return;
    }
    words = count >> 2;
    word = (u32 *)at;
    count -= words << 2;
    while (words != 0)
    {
        *word++ = value;
        words--;
    }
    if (count <= 0)
        return;
    at = (u8 *)word;
    if (count > 1)
    {
        *at = value;
        at++;
        count -= 2;
        if (count <= 0)
            return;
    }
    /* matching: the merge with the byte kept, which combine reduces to the
     * byte alone once flow.c has kept the high mask alive this far */
    if (count != 0)
        *at = (*at & highMask) | low;
}
