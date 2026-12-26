/* rom:0x14D8CC..0x14D9F0 -- two routines of the ARM renderer: a stub and the
 * turned blit the cars' rims are drawn with (src/game/car_dress.c calls it by
 * its index). ARM C, compiled as render_reciprocal.c is (src/cflags.csv). */
#include "global.h"

/* The square of the destination drawn, and how the texture turns under it:
 * the steps are in 1/65536ths of a texel. */
struct BlitSquare
{
    s32 left;                   /* +0x00 */
    s32 top;                    /* +0x04 */
    s32 right;                  /* +0x08 */
    s32 bottom;                 /* +0x0C */
    s32 du;                     /* +0x10: a column */
    s32 dv;                     /* +0x14 */
    s32 rowDu;                  /* +0x18: a row */
    s32 rowDv;                  /* +0x1C */
};

/* The texture's place under the square's corner, in 1/65536ths. */
struct BlitOrigin
{
    s32 u;
    s32 v;
};

/* rom:0x14D8CC -- answers 0; nothing in the cartridge calls it. */
s32 Render_UnusedZero(void)
{
    return 0;
}

/* rom:0x14D8D4 -- the square drawn with the texels under it, those that are
 * 0 left out; each is written at two places, the second `second` bytes on
 * (the car's other rim). -1 for an empty square, else 0. texture is the
 * source's centre, textureWidth its row, destWidth the destination's.
 * matching: the loop's five constants are explicit register variables, as
 * in render_flat.c. The steps are copied into r2 and r3 for each row, where
 * the compiler's loop pass would have moved copies into other variables out
 * of the loop, and the loop's own temporaries are in r1 and r0, the next of
 * the compiler's order after them; the other registers are its choice. Of
 * the 32 sets of the five, this one gives these 284 bytes. `dest` is not
 * written: the rows' pointer is a variable of its own (the scheduler treats
 * a variable written twice otherwise). */
s32 Render_BlitTurned(u8 *dest, const struct BlitSquare *square, s32 destWidth, const u8 *texture,
                      const struct BlitOrigin *origin, s32 textureWidth, s32 second)
{
    s32 left = square->left;
    s32 top = square->top;
    s32 right = square->right;
    s32 bottom = square->bottom;
    s32 width = right - left;
    s32 height = bottom - top;

    if (right == left || bottom == top)
        return -1;
    {
        s32 v = origin->v;
        s32 u = origin->u;
        s32 du = square->du;
        s32 dv = square->dv;
        s32 rowDu = square->rowDu;
        s32 rowDv = square->rowDv;
        register const u8 *texels asm("r4") = texture;
        register s32 texelWidth asm("r5") = textureWidth;
        register s32 other asm("r6") = second;
        u8 *line = dest + (top * destWidth + left);

        for (; height != 0; height--)
        {
            s32 count = width;
            u8 *p = line;
            s32 rowU = u;
            s32 rowV = v;
            register s32 stepU asm("r2") = du;
            register s32 stepV asm("r3") = dv;

            for (; count != 0; count--)
            {
                u8 texel = (texels + (rowV >> 16) * texelWidth)[rowU >> 16];

                if (texel != 0)
                {
                    p[other] = texel;
                    *p++ = texel;
                }
                else
                    p++;
                rowU += stepU;
                rowV += stepV;
            }
            u += rowDu;
            v += rowDv;
            line += destWidth;
        }
    }
    return 0;
}
