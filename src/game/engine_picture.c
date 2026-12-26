/* rom:0x148B38..0x148D74 -- the engine layer's pictures of bytes put into
 * VRAM, which takes halfwords only: a plain copy, a draw that leaves out a
 * transparent texel, and the same draw placed at (x, y) and clipped to a
 * rectangle. Nothing in the cartridge calls the copy; the draws are called
 * from src/game/logos.c, src/game/draw_pages.c and src/game/picture_draw.c,
 * always with 0 as the transparent texel. The product by a reciprocal
 * before them is src/game/engine_reciprocal.c, the plain copies and fills
 * after them src/game/engine_rect.c. Readings by the code. */
#include "global.h"
#include "geometry.h"
#include "pictures.h"

/* One texel written into VRAM: the halfword holding it is read, and its
 * other byte is written back with it. Each branch stores its own result
 * (matching: converted to the stored halfword, 0xFF00 becomes a halfword
 * temporary that the cartridge loads into a register of its own and
 * copies; one store after the branches loads it straight into the AND's
 * register). */
static inline void PutTexel(u8 *at, u32 texel)
{
    u16 *pair = (u16 *)((u32)at & ~1);
    u32 value = *pair;

    if ((u32)at & 1)
        *pair = (value & 0xFF) | (texel << 8);
    else
        *pair = (value & 0xFF00) | texel;
}

/* rom:0x148B38 -- `height` rows of `width` bytes copied from `source` (rows
 * `width` bytes apart) to `destination` (rows `pitch` bytes apart), by
 * halfwords. When the destination is odd, each row starts with one byte
 * by itself: the first source halfword's low byte goes into the high byte
 * of the destination's halfword, and the source moves on by the whole
 * halfword (the cartridge skips the row's second source byte). An odd
 * count of bytes left ends with one byte in the low half of the last
 * halfword. Returns 0.
 *
 * One `texel` for the three copies is the cartridge's: a variable of each
 * copy alone lives in one block, and local-alloc.c gives the copy loop's
 * the register the odd count needs. */
s32 Picture_CopyRows(u8 *destination, s32 pitch, const u8 *source, s32 width, s32 height)
{
    u16 *row = (u16 *)((u32)destination & ~1);

    while (height != 0)
    {
        s32 count = width;
        const u16 *from = (const u16 *)source;
        u16 *to = row;
        s32 odd;
        u16 texel;

        if ((u32)destination & 1)
        {
            texel = *from++;
            *to = (*to & 0xFF) | (texel << 8);
            to++;
            count--;
        }
        odd = count & 1;
        count >>= 1;
        while (count != 0)
        {
            texel = *from++;
            *to++ = texel;
            count--;
        }
        if (odd)
        {
            texel = *from;
            *to = (*to & 0xFF00) | (texel & 0xFF);
        }
        source += width;
        row += pitch >> 1;
        height--;
    }
    return 0;
}

/* rom:0x148BD8 -- `height` rows of `width` texels drawn from `source` (rows
 * `width` bytes apart) at `destination` (rows `pitch` bytes apart), a texel
 * at a time; the texels equal to `transparent` are left out. Returns 0.
 * Ten calls, at 0x080FDE06..0x080FEA0A. */
s32 Picture_DrawKeyed(u8 *destination, s32 pitch, const u8 *source, s32 width, s32 height,
                      u32 transparent)
{
    while (height-- != 0)
    {
        u8 *at = destination;
        s32 count = width;

        while (count-- != 0)
        {
            u32 texel = *source++;

            if (texel != transparent)
                PutTexel(at, texel);
            at++;
        }
        destination += pitch;
    }
    return 0;
}

/* rom:0x148C6C -- the same draw with the picture placed at (`x`, `y`) of a
 * page `pitch` bytes wide and clipped to `clip`: nothing when the picture
 * lies wholly beyond an edge; the rows above the top and the columns left
 * of the left edge are skipped in the source, the rows and columns beyond
 * the bottom and right edges are not drawn. `stride` is the source's row,
 * then what is left of it after the drawn columns. Returns 0. One call, at
 * 0x080FEA68. */
s32 Picture_DrawKeyedClipped(u8 *destination, s32 x, s32 y, s32 pitch, const u8 *source, s32 width,
                             s32 height,
                 u32 transparent, const struct Window *clip)
{
    s32 left = clip->left;
    s32 right = clip->right;
    s32 top = clip->top;
    s32 bottom = clip->bottom;
    s32 stride = width;

    if (y > bottom || y + height < top || x > right || x + width < left)
        return 0;
    if (y < top)
    {
        s32 cut = top - y;

        height -= cut;
        source += stride * cut;
        y = top;
    }
    if (y + height > bottom)
        height -= y + height - bottom;
    if (x < left)
    {
        s32 cut = left - x;

        width -= cut;
        source += cut;
        x = left;
    }
    if (x + width > right)
        width -= x + width - right;
    destination += y * pitch + x;
    stride -= width;
    while (height-- != 0)
    {
        u8 *at = destination;
        s32 count = width;

        while (count-- != 0)
        {
            u32 texel = *source++;

            if (texel != transparent)
                PutTexel(at, texel);
            at++;
        }
        source += stride;
        destination += pitch;
    }
    return 0;
}
