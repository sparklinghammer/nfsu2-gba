/* rom:0x14C038..0x14C1A4 -- the ARM renderer's copy of rows, in blocks of 32
 * bytes. ARM C, compiled as render_reciprocal.c is (src/cflags.csv). The
 * sky is drawn with it (src/game/race_view.c calls it by its index). */
#include "global.h"

#define BLOCK_SHIFT     5       /* a block is 32 bytes */

/* A word made of two halfwords, and a word. */
#define COPY_HALVES     word = *from++; word |= *from++ << 16; *to++ = word;
#define COPY_WORD       *to++ = *from++;
#define EIGHT_TIMES(x)  x x x x x x x x

/* rom:0x14C038 -- height rows of width bytes, rounded up to the next block
 * and one block more, from src to dest; the pitches are in bytes. A source
 * off a word is read by halfwords.
 * matching: the two halfwords are gathered in one variable; as an
 * expression, or in two, the code differs. */
void Render_CopyRows(u32 *dest, const u16 *src, s32 width, s32 height, s32 srcPitch, s32 destPitch)
{
    s32 blocks = width >> BLOCK_SHIFT;

    srcPitch >>= 1;             /* in halfwords */
    destPitch >>= 2;            /* in words */
    if ((u32)src & 3)
    {
        for (; height != 0; height--)
        {
            const u16 *from = src;
            u32 *to = dest;
            s32 n;

            for (n = blocks + 1; n != 0; n--)
            {
                u32 word;

                EIGHT_TIMES(COPY_HALVES)
            }
            src += srcPitch;
            dest += destPitch;
        }
    }
    else
    {
        for (; height != 0; height--)
        {
            const u32 *from = (const u32 *)src;
            u32 *to = dest;
            s32 n;

            for (n = blocks + 1; n != 0; n--)
            {
                EIGHT_TIMES(COPY_WORD)
            }
            src += srcPitch;
            dest += destPitch;
        }
    }
}
