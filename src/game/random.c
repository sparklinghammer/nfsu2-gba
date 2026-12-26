/* rom:0x12CA6C..0x12CB10 -- the generator behind the random choices of the game.
 *
 * It keeps 25 words and hands them out one a call; when all 25 have been
 * used it makes 25 new ones, each from itself and the word seven places
 * on. Twister_Seed (src/game/util.c) fills the words. */
#include "global.h"
#include "fixed_math.h"

/* rom:0x12CA6C -- a number from 0 to below-1. */
u32 Random_Below(u32 below)
{
    u32 word;
    s32 i;

    if (gTwisterIndex == TWISTER_WORDS)
    {
        for (i = 0; i < TWISTER_WORDS - TWISTER_REACH; i++)
            gTwisterWords[i] = gTwisterWords[i + TWISTER_REACH] ^ (gTwisterWords[i] >> 1)
                             ^ sTwisterMag[gTwisterWords[i] % 2];
        for (; i < TWISTER_WORDS; i++)
            gTwisterWords[i] = gTwisterWords[i + (TWISTER_REACH - TWISTER_WORDS)]
                               ^ (gTwisterWords[i] >> 1)
                             ^ sTwisterMag[gTwisterWords[i] % 2];
        gTwisterIndex = 0;
    }
    word = gTwisterWords[gTwisterIndex++];
    word ^= (word << 7) & TEMPERING_B;
    word ^= (word << 15) & TEMPERING_C;
    word ^= word >> 16;
    return word % below;
}
