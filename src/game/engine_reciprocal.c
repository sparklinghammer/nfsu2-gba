/* rom:0x148B24..0x148B38 -- a product by a reciprocal of the engine
 * layer's table, between the rectangle fill (the end of
 * src/game/engine_line.c) and the picture copy (the head of
 * src/game/engine_picture.c). */
#include "global.h"
#include "fixed_math.h"

/* rom:0x148B24 -- `value` / (`divisor` + 1) in 1/65536ths, through the
 * table's 2^24 / (n + 1). Nothing in the cartridge calls it. */
s32 Math_DivideReciprocal(s32 value, s32 divisor)
{
    return value * (sReciprocals[divisor] >> 8);
}
