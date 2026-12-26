/* New sounds (augmented build only; scripts/build_augmented.py), behind EXTRAS's switch:
 * the count-down's beeps and a purchase's sound. The game asks for the count-down's, and
 * for one when a look or a part is fitted, but by the event 0, which plays nothing. The
 * second engine is in races.c.
 *
 * All are the menus' chime, but not on its own channel, 0: there the tyres silence it in a
 * race, and the message box's own chime covers it in the garage. */
#include "global.h"
#include "menu_common.h"
#include "race.h"
#include "save.h"
#include "sound.h"
#include "sound_driver.h"
#include "extras.h"

#define EFFECT_CHIME        14          /* the menus' own */
#define CHIME_CHANNEL       3           /* the hits' and landings', which cut it */
#define RATE_DIGIT          15282       /* 3, 2, 1 */
#define RATE_START          20392       /* a fourth higher */
#define GAIN_STEP           9           /* a step of the effects' volume */

void VBlankIntrWait(void);

/* In place of Countdown_Run's three calls of Sound_PlayEvent. */
s32 Sounds_PlayDigit(s32 event, s32 unused)
{
    if (EXTRA(EXTRA_SOUNDS) == 0)
        return Sound_PlayEvent(event, unused);
    return Effects_Play(EFFECT_CHIME, gShownDigits == 3 ? RATE_START : RATE_DIGIT, CHIME_CHANNEL,
                        gEffectsVolume * GAIN_STEP);
}

/* In place of Sound_PlayEvent where a look or a part is fitted. */
s32 Sounds_PlayBought(s32 event, s32 unused)
{
    if (EXTRA(EXTRA_SOUNDS) == 0)
        return Sound_PlayEvent(event, unused);
    return Effects_Play(EFFECT_CHIME, RATE_START, CHIME_CHANNEL, gEffectsVolume * GAIN_STEP);
}

/* In place of Garage_Run's two calls of Save_Write, each after a car is sold. The save
 * starts the sound driver again, which takes no effect before its second interrupt. */
bool32 Sounds_SaveCar(void)
{
    bool32 written = Save_Write();

    if (EXTRA(EXTRA_SOUNDS) != 0)
    {
        VBlankIntrWait();
        VBlankIntrWait();
        Sounds_PlayBought(0, 1);
    }
    return written;
}
