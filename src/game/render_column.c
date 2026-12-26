/* rom:0x14DB24..0x14DB88 -- the ARM renderer's column drawer: a textured
 * column of a wall, two pixels wide (specs/NFSU2_MODEL_FORMAT.md, section
 * 8by). ARM C, compiled as render_reciprocal.c is (src/cflags.csv). */
#include "global.h"

/* A textured column's state, as this routine reads it. */
struct ColumnTexture
{
    u8 unknown_00[0x04];
    u32 top;                    /* +0x04: the first row, in 1/16384ths */
    s32 pitch;                  /* +0x08: halfwords from one row to the next */
    u8 unknown_0C[0x10 - 0x0C];
    const u8 *nearLine;         /* +0x10: the near column's texels */
    const u8 *farLine;          /* +0x14: the far column's */
    s32 step;                   /* +0x18: the texture's step a row */
    u8 unknown_1C[0x2C - 0x1C];
    u32 mask;                   /* +0x2C: the texture's height less one */
};

/* rom:0x14DB24 -- count rows of two pixels, the near column's texel in the
 * low byte and the far column's in the high one; transparent where both
 * are 0.
 * matching: the far texel and its shifted value are one variable, the near
 * texel and the pair another; an expression, or other sharings, give other
 * registers (docs/NFSU2_DECOMPILATION.md, two-hundred-and-twenty-ninth
 * batch). */
void Render_DrawColumn(const struct ColumnTexture *texture, u16 *dest, u32 v, s32 count)
{
    s32 pitch = texture->pitch;
    u32 mask;
    s32 step;
    const u8 *nearLine;
    const u8 *farLine;

    dest += (texture->top >> 14) * pitch;
    mask = texture->mask;
    step = texture->step;
    nearLine = texture->nearLine;
    farLine = texture->farLine;
    for (; count != 0; count--)
    {
        u32 at = (v >> 15) & mask;
        u32 far = farLine[at];
        u32 pair = nearLine[at];

        far <<= 8;
        pair |= far;
        if (pair != 0)
            *dest = pair;
        dest += pitch;
        v += step;
    }
}
