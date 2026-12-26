/* rom:0x147EB0..0x147FE8 -- the engine layer's conversion of an 8-bit
 * picture to 4-bit tiles: frames laid side by side in a picture
 * `pitch` texels wide, each `width` by `height`, written one after
 * another as 8 x 8 tiles of 4 bits a texel, texel 0 leaving the tile's
 * own nibble, and an empty hook after it. No call to either is known
 * (the code map finds none by bl). */
#include "global.h"

/* rom:0x147EB0 -- `pitch / width` frames of `src`, each `width` by
 * `height` texels, converted to 4-bit tiles at `dest`. */
void Tiles_FromFrames(const u8 *src, void *dest, s32 pitch, s32 height, s32 width)
{
    s32 frames = pitch / width;
    s32 tiles = (height >> 3) * (width >> 3);
    s32 tileColumns = width >> 3;
    u16 *out = (u16 *)((u32)dest & ~1);
    s32 frame;

    for (frame = 0; frame < frames; frame++)
    {
        const u8 *tile = src;
        s32 column = 0;
        s32 i;

        for (i = 0; i < tiles; i++)
        {
            const u8 *texel = tile;
            s32 row;

            for (row = 0; row < 8; row++)
            {
                s32 pairs;

                for (pairs = 2; pairs != 0; pairs--)
                {
                    u32 old = *out;
                    u32 value;
                    u32 low;
                    u32 high;

                    low = *texel++;
                    high = *texel++ << 4;
                    if ((low | high) == 0)
                        value = old & 0xFF;
                    else if (low == 0)
                        value = (old & 0x0F) | high;
                    else if (high == 0)
                        value = (old & 0xF0) | low;
                    else
                        value = low | high;

                    low = *texel++ << 8;
                    high = *texel++ << 12;
                    if ((low | high) == 0)
                        value |= old & 0xFF00;
                    else if (low == 0)
                        value |= (old & 0x0F00) | high;
                    else if (high == 0)
                        value |= (old & 0xF000) | low;
                    else
                        value |= low | high;
                    *out++ = value;
                }
                texel += pitch - 8;
            }
            tile += 8;
            if (++column >= tileColumns)
            {
                column = 0;
                tile += (pitch - tileColumns) * 8;
            }
        }
        src += width;
    }
}

/* rom:0x147FE4 -- an empty hook. */
void Tiles_UnusedEmpty(void)
{
}
