/* rom:0x143C24..0x143C5C -- the engine layer's integer square root. The
 * division by the reciprocal table after it opens
 * src/game/engine_vector.c. */
#include "global.h"
#include "fixed_math.h"

/* rom:0x143C24 -- the square root of a 32-bit value, two bits a step,
 * at least 1. */
u32 Math_SquareRoot(u32 value)
{
    u32 root = 0;
    u32 remainder = 0;
    u32 i;
    u32 trial;

    for (i = 0; i < 16; i++)
    {
        remainder = (remainder << 2) + (value >> 30);
        value <<= 2;
        root <<= 1;
        trial = (root << 1) | 1;
        if (remainder >= trial)
        {
            remainder -= trial;
            root++;
        }
    }
    if (root == 0)
        root = 1;
    return root;
}
