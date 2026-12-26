/* rom:0x108D6C..0x108FB8 -- the race display's last drawers, the one-item
 * switches, two race kinds' sets, and the message picker.
 *
 * Five functions the listing showed as bytes show one item each: the same
 * five bodies Hud_ResetItems's switch has in its cases (race_hud.c).
 * Hud_SetUpTimeTrial and Hud_SetUpFreeRun are the sets Hud_SetUpMode writes in its
 * cases 5 and 6. RaceMessage_Get picks message `index` of the race kind's
 * table (race_messages.c). */
#include "global.h"
#include "world.h"
#include "race_messages.h"
#include "hud.h"
#include "race.h"
#include "engine_calls.h"

#define FIXED_TIME      2084        /* hundredths: 0:20.84 */

/* rom:0x108D6C -- the language as a frame. */
void Hud_SetLanguage(s32 unused, struct AnimatorState *item, void *car)
{
    item->frame = gLanguage;
}

/* rom:0x108D78 -- the listing showed it as bytes, as the four after it. */
void Hud_UnusedHideItem31(struct Animator *sprites)
{
    sprites->states[31].flags &= ~STATE_SHOWN;
}

/* rom:0x108D90 -- item 29 of the HUD hidden. Nothing calls it. */
void Hud_UnusedHideItem29(struct Animator *sprites)
{
    sprites->states[29].flags &= ~STATE_SHOWN;
}

/* rom:0x108DA8 -- item 24 of the HUD hidden. Nothing calls it. */
void Hud_UnusedHideItem24(struct Animator *sprites)
{
    sprites->states[24].flags &= ~STATE_SHOWN;
}

/* rom:0x108DC0 -- item 15 of the HUD hidden. Nothing calls it. */
void Hud_UnusedHideItem15(struct Animator *sprites)
{
    sprites->states[15].flags &= ~STATE_SHOWN;
}

/* rom:0x108DD4 -- item 20 of the HUD hidden. Nothing calls it. */
void Hud_UnusedHideItem20(struct Animator *sprites)
{
    sprites->states[20].flags &= ~STATE_SHOWN;
}

/* rom:0x108DEC -- a time trial's items given to their drawers. */
void Hud_SetUpTimeTrial(struct Animator *sprites)
{
    void *car = gShownScreen.entities[gViewTarget].car;
    struct AnimatorState *items = sprites->states;

    Hud_SetLanguage(0, &items[3], car);
    Hud_SetTimeLeft(0, &items[5], car);
    Hud_SetUnits(0, &items[0], car);
    Hud_SetEngineGauge(0, &items[2], car);
    Hud_SetSpeed(0, &items[11], car);
    Hud_SetGear(0, &items[14], car);
    Hud_SetLap(0, &items[9], car);
    Hud_SetBar(0, &items[1], car);
}

/* rom:0x108E70 -- a free run's items. */
void Hud_SetUpFreeRun(struct Animator *sprites)
{
    void *car = gShownScreen.entities[gViewTarget].car;
    struct AnimatorState *items = sprites->states;

    Hud_SetLanguage(0, &items[3], car);
    Hud_SetTimeSpent(0, &items[5], car);
    Hud_SetRecord(0, &items[9], car);
    Hud_SetUnits(0, &items[0], car);
    Hud_SetEngineGauge(0, &items[2], car);
    Hud_SetSpeed(0, &items[15], car);
    Hud_SetGear(0, &items[18], car);
    Hud_SetLap(0, &items[13], car);
    Hud_SetBar(0, &items[1], car);
}

/* rom:0x108F00 -- a fixed time, 0:20.84, as m:ss. */
void Hud_SetFixedTime(s32 unused, struct AnimatorState *item)
{
    s32 time = FIXED_TIME;
    s32 minutes = DIVIDE(DIVIDE(time, 100), 60);
    s32 seconds = gDivisionRemainder;

    item->frame = DIVIDE(minutes, 10);
    item++;
    item->frame = gDivisionRemainder;
    item++;
    item->frame = DIVIDE(seconds, 10);
    item[1].frame = gDivisionRemainder;
}

/* rom:0x108F64 -- message `index` of the race kind's table. */
const struct RaceMessage *RaceMessage_Get(u32 index)
{
    const struct RaceMessage *messages;

    if (Race_IsDrag())
        messages = sDragMessages;
    else if (Race_IsDrift())
        messages = sDriftMessages;
    else if (Race_IsTimeTrial())
        messages = sTimeTrialMessages;
    else if (Race_IsFreeRun())
        messages = sFreeRunMessages;
    else
        messages = sLapRaceMessages;
    return &messages[index];
}
