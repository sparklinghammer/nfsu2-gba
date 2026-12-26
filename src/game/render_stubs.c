/* rom:0x14DB88..0x14DB98 -- two stubs of the ARM renderer after its
 * column drawer (render_column.c). ARM C, compiled as render_reciprocal.c is
 * (src/cflags.csv). */
#include "global.h"

/* rom:0x14DB88 -- answers 0xFFFF; nothing in the cartridge calls it. */
s32 Render_UnusedAllOnes(void)
{
    return 0xFFFF;
}

/* rom:0x14DB94 -- empty. */
void Render_UnusedEmpty4(void)
{
}
