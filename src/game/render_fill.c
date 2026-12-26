/* rom:0x14D9F0..0x14DA1C -- two empty routines of the ARM renderer and its
 * word fill, just before its reciprocal helpers (render_reciprocal.c).
 * ARM C, compiled as render_reciprocal.c is (src/cflags.csv). Nothing in the cartridge
 * calls the two empty ones. */
#include "global.h"
#include "render.h"

/* rom:0x14D9F0 -- empty. */
void Render_UnusedEmpty2(void)
{
}

/* rom:0x14D9F4 -- empty. */
void Render_UnusedEmpty3(void)
{
}

/* rom:0x14D9F8 -- `value` written over `bytes` bytes from `dest`, sixteen
 * at a time (what is left below sixteen is not written). */
void Render_FillWords(u32 *dest, s32 bytes, u32 value)
{
    s32 count = bytes >> 4;

    if (count == 0)
        return;
    do
    {
        *dest++ = value;
        *dest++ = value;
        *dest++ = value;
        *dest++ = value;
    } while (--count != 0);
}
