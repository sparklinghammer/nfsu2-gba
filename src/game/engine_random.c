/* rom:0x143EB8..0x143EFC -- the engine layer's random generator: a table
 * of 256 values read in turn (find_music_map.GENERATOR and SEEDER). */
#include "global.h"
#include "fixed_math.h"

extern const u16 sRandomTable[];            /* 256 random values */
extern u32 gRandomIndex;                    /* the random generator's position */

/* rom:0x143EB8 -- the random table's value at an index. */
u16 Random_GetTableValue(u32 index)
{
    index &= 0xFF;
    return sRandomTable[index];
}

/* rom:0x143ECC -- the next random value: the position steps through the
 * table of 256. */
u32 Random_Next(void)
{
    gRandomIndex = (gRandomIndex + 1) & 0xFF;
    return sRandomTable[gRandomIndex];
}

/* rom:0x143EEC -- the generator's position set. */
void Random_Seed(u32 seed)
{
    gRandomIndex = seed & 0xFF;
}
