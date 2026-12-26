/* rom:0x136234..0x13629C -- the sound driver's test tone
 * (specs/NFSU2_AUDIO.md sections 37 and 58). */
#include "global.h"
#include "sound_driver.h"

void *memset();                         /* matching: declared without a prototype, as the driver
                                           did */

#define TONE_STEP           0x055B9156  /* 439.8 Hz at 21,024 Hz */
#define TONE_FRAMES         60
#define TONE_ON_FRAMES      30

/* rom:0x136234 -- a 440 Hz tone: a phase stepping by 0x055B9156 a
 * sample, its top five bits written as the sample, sounding 30 frames in
 * every 60 and silent in the others. Only while +0x14 is set, which
 * nothing in this cartridge does, and once a frame has been handed over;
 * answers 1 when it wrote the buffer. */
s32 Driver_PlayTestTone(s8 *buffer, s32 samples)
{
    struct SoundEngine *engine = gSoundEngine;

    if (engine->testTone != 0 && engine->frameHandedOver != 0)
    {
        if (++engine->toneFrame > TONE_FRAMES - 1)
            engine->toneFrame = 0;
        if (gSoundEngine->toneFrame <= TONE_ON_FRAMES - 1)
        {
            while (samples != 0)
            {
                gSoundEngine->tonePhase += TONE_STEP;
                *buffer++ = gSoundEngine->tonePhase >> 27;
                samples--;
            }
        }
        else
            memset(buffer, 0, samples);
        return TRUE;
    }
    return FALSE;
}
