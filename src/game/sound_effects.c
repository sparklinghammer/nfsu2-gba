/* rom:0x13711C..0x137260 -- the sound driver's echo: its two delay lines
 * set up, its level and the echo mixed over a half
 * (specs/NFSU2_AUDIO.md). The music mixer before it is
 * src/game/asm/mixer_mix_music.s; the effects mixer after the echo is
 * src/game/sound_mix_effects.c. */
#include "global.h"
#include "sound_driver.h"

void *memset();                         /* matching: declared without a prototype, as the driver
                                           did */

#define ECHO_TAP_A          (352 * 2)   /* samples */
#define ECHO_TAP_B          (470 * 2)

/* rom:0x13711C -- the echo set up on a buffer of the given bytes: two
 * delay lines of 704 and 940 samples, the buffer cleared, both positions
 * and the level at zero. Answers 0. */
s32 Echo_SetUp(s8 *buffer, u32 bytes)
{
    gSoundEngine->echoLengthA = 352;
    gSoundEngine->echoLengthB = 470;
    gSoundEngine->echoLengthA <<= 1;
    gSoundEngine->echoLengthB <<= 1;
    gSoundEngine->echoBuffer = buffer;
    memset(buffer, 0, bytes);
    gSoundEngine->echoPositionA = 0;
    gSoundEngine->echoPositionB = 0;
    gSoundEngine->echoLevel = 0;
    return 0;
}

/* rom:0x137188 -- the echo's level, 0 for none. */
void Echo_SetLevel(s32 level)
{
    gSoundEngine->echoLevel = level;
}

#define ECHO_LEVEL_MAX      63

/* rom:0x13719C -- the echo over a mixed half: each sample is fed, with
 * what the line B holds, back into line B at the level (at most 63, in
 * 128ths after doubling), and line B's next sample less line A's is
 * added to it. The tick calls it when a level and a buffer are set.
 *
 * matching: the loop is a guard and a do-while (the cartridge tests
 * `--samples != -1` once before the loop, sets the tap there, and again
 * at the bottom; a while loop's test copied before it is merged into the
 * bottom one by jump.c's cross-jumping, since the loop then starts right
 * after it). The tap is carried from turn to turn, not worked out from
 * line B's position each time. The doubled level is a variable of its
 * own (the clamp stays in the argument's register); the input sample is
 * read first into `input`, so that the sum takes the tap's register;
 * line B's sample less line A's goes through `delay` (both loads kept
 * signed); the tap's first address is an integer sum with the position
 * first, the cartridge's operand order (pointer arithmetic puts the
 * pointer first). */
void Echo_Mix(s8 *buffer, s32 level, s32 samples)
{
    s32 positionA;
    s32 positionB;
    s32 lengthA;
    s32 lengthB;
    s8 *echo;
    s8 *tap;
    s32 input;
    s32 gain;
    s32 delay;

    if (level > ECHO_LEVEL_MAX)
        level = ECHO_LEVEL_MAX;
    gain = level << 1;
    positionA = gSoundEngine->echoPositionA;
    positionB = gSoundEngine->echoPositionB;
    lengthA = gSoundEngine->echoLengthA;
    lengthB = gSoundEngine->echoLengthB;
    echo = gSoundEngine->echoBuffer;
    if (--samples != -1)
    {
        tap = (s8 *)(positionB + (s32)echo);
        do
        {
            input = *buffer;
            *tap = (gain * (*tap + input)) >> 7;
            tap++;
            if (++positionB >= lengthB)
            {
                tap = echo;
                positionB = 0;
            }
            if (++positionA >= lengthA)
                positionA = 0;
            delay = *tap - (s8)((u8 *)echo)[positionA];
            *buffer++ += delay;
        } while (--samples != -1);
    }
    gSoundEngine->echoPositionA = positionA;
    gSoundEngine->echoPositionB = positionB;
}
