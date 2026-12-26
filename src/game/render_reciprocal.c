/* rom:0x14DA1C..0x14DB24 -- the ARM renderer's divisions by the table of
 * reciprocals (sReciprocals (0x0875B738): entry n is 2^24 / (n + 1), 32,767
 * entries, so a division by n divides by n + 1): seven small helpers the
 * renderer's other routines call. The renderer is ARM code copied to IWRAM
 * (0x5000 bytes to 0x03000400, ghidra/modules.csv); these are its first C,
 * compiled by agbcc's ARM compiler with interworking (src/cflags.csv).
 * engine_reciprocal.c has the Thumb twin of Render_DivideBy. */
#include "global.h"
#include "render.h"

#define TABLE_LAST      0x7FFE      /* the last entry; past it, half of the value is looked up */

/* rom:0x14DA1C -- 1/value from the table; past its end, half of 1/(value
 * / 2). */
s32 Render_Reciprocal(s32 value)
{
    if (value > TABLE_LAST)
        return sReciprocals[value >> 1] >> 1;
    return sReciprocals[value];
}

/* rom:0x14DA4C -- value / (divisor + 1) in 1/65536ths, in 32 bits. */
s32 Render_DivideBy(s32 value, s32 divisor)
{
    return value * (sReciprocals[divisor] >> 8);
}

/* rom:0x14DA64 -- the same, in 1/4096ths. */
s32 Render_DivideByShift4(s32 value, s32 divisor)
{
    return value * (sReciprocals[divisor] >> 8) >> 4;
}

/* rom:0x14DA80 -- value / (divisor + 1) through a 64-bit product, whole. */
s32 Render_DivideLong24(s32 value, s32 divisor)
{
    return ((s64)value * sReciprocals[divisor]) >> 24;
}

/* rom:0x14DAA8 -- value times an unsigned scale, scaled down by 2^24. */
s32 Render_MultiplyLong24(s32 value, u32 scale)
{
    return ((s64)value * scale) >> 24;
}

/* rom:0x14DAD4 -- value / (divisor + 1) through a 64-bit product, in
 * 1/256ths. */
s32 Render_DivideLong16(s32 value, s32 divisor)
{
    return ((s64)value * sReciprocals[divisor]) >> 16;
}

/* rom:0x14DAFC -- the same, in 1/65536ths. */
s32 Render_DivideLong8(s32 value, s32 divisor)
{
    return ((s64)value * sReciprocals[divisor]) >> 8;
}
