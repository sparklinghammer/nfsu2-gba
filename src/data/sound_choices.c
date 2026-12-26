/* rom:0x77B834..0x77B878 -- what the game asks the sound driver for: its
 * nine modules of music, and the channel each of its thirty sound effects
 * plays on (sound_control.c; specs/NFSU2_AUDIO.md sections 5 and 20). */
#include "global.h"
#include "sound.h"

/* The modules (sounds.s). */
extern const u8 sMusicModule0[], sMusicModule1[], sMusicModule2[];
extern const u8 sMusicModule3[], sMusicModule4[], sMusicModule5[];
extern const u8 sMusicModule6[], sMusicModule7[], sMusicModule8[];

const void *const sMusicModules[9] =
{
    sMusicModule0,                      /* 0 to 6: the races' */
    sMusicModule1,
    sMusicModule2,
    sMusicModule3,
    sMusicModule4,
    sMusicModule5,
    sMusicModule6,
    sMusicModule7,                      /* MUSIC_TITLE */
    sMusicModule8,
};

/* By effect id. Two sounds on one channel cut each other off. */
const u8 sEffectChannels[30] =
{
    4, 3, 3, 3, 3, 2, 2, 2, 2, 2,       /* 0 to 9 */
    2, 2, 2, 0, 0, 0, 0, 0, 0, 0,       /* 10 to 19 */
    1, 1, 3, 3, 3, 3, 0, 1, 1, 2,       /* 20 to 29 */
};
