/* rom:0x14DDC8..0x14DE28 -- the ARM renderer's span of a floor or a ceiling
 * (specs/NFSU2_MODEL_FORMAT.md: the flats, at half horizontal resolution),
 * called by Render_DrawFloorRow (render_floor.c).
 * ARM C, compiled as render_reciprocal.c is (src/cflags.csv). */
#include "global.h"
#include "render.h"

/* rom:0x14DDC8 -- count texels written every other byte: in video memory a
 * byte written covers both bytes of its halfword.
 * matching: the loop's ten values are explicit register variables. The
 * cartridge keeps dest in r11 and does not save it, and leaves r10 unused:
 * agbcc_arm gives r11, fixed, to no variable of its own choice, and r10
 * before it. Of the 1,024 sets of the ten, three give these 96 bytes: all
 * of them, and all but one of the two masks. The three registers left are
 * the compiler's choice for its temporaries, in its order (r0, lr, r6). */
void Render_DrawFlatSpan(const struct Span *span)
{
    register u32 u asm("r1") = span->u;
    register s32 v asm("r2") = span->v;
    register u8 *dest asm("r11") = span->dest;
    register s32 count asm("r12") = span->count;
    register s32 du asm("r3") = span->du;
    register s32 dv asm("r4") = span->dv;
    register s32 shift asm("r5") = 15 - span->shift;
    register u32 uMask asm("r7") = span->uMask;
    register u32 vMask asm("r8") = span->vMask;
    register const u8 *texture asm("r9") = span->texture;

    for (; count != 0; count--)
    {
        *dest = texture[(vMask & (v >> shift)) + ((u & uMask) >> 15)];
        u += du;
        v += dv;
        dest += 2;
    }
}
