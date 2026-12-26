/* rom:0x108300..0x1088A4 -- numbers set into a race display's items.
 *
 * Each function is handed (0, the first of its items, the car's state) by
 * race_hud.c and writes digits into the items' frame, the frame each one
 * shows. Digits come from a division routine called through the word at
 * gIwramDivide (0x030066F4), which leaves its remainder at gDivisionRemainder
 * (0x030066E0). */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"
#include "hud.h"
#include "palette.h"
#include "race.h"
#include "career.h"
#include "engine_calls.h"
#include "game_state.h"
#include "race_messages.h"

#define FRAMES_TO_HUNDREDTHS(frames)    ((frames) * 100 / 60)
#define DIGITS          4

/* rom:0x108300 -- the speed in three digits, converted by 256/411 when
 * the settings' bit is clear. */
void Hud_SetSpeed(s32 unused, struct AnimatorState *item, struct CarState *car)
{
    s32 speed = car->speed / SPEED_UNIT;
    s32 units = gMetricUnits;
    u16 hundreds;
    s32 tens;
    u16 ones;

    if (units == 0)
    {
        speed = DIVIDE(speed << 8, 411);
        item->frame = units;
    }
    hundreds = DIVIDE(speed, 100);
    tens = DIVIDE(gDivisionRemainder, 10);
    ones = gDivisionRemainder;
    item->frame = hundreds;
    item->angle = 0;
    item++;
    item->frame = tens;
    item->angle = 0;
    item++;
    item->frame = ones;
    item->angle = 0;
}

/* rom:0x108378 -- the car's place, and beside it the number of cars still
 * in the race (kind 1 or 0x100), at least 1, when Race_IsLapKnockOut answers
 * yes; otherwise the number of cars. */
void Hud_SetPlace(s32 unused, struct AnimatorState *item, struct CarState *car)
{
    s32 place = car->place;
    struct Entity *entity;
    s32 i;

    item->shownFrame = item->frame;
    item->frame = place;
    item++;
    item->shownFrame = item->frame;
    if (Race_IsLapKnockOut())
    {
        entity = gShownScreen.entities;
        item->frame = 0;
        for (i = 0; i < gOpponentCount + 1; i++)
        {
            if (entity->state == ENTITY_RUNNING || entity->state == ENTITY_PLAYER)
                item->frame++;
            entity++;
        }
        if (item->frame == 0)
            item->frame = 1;
    }
    else
    {
        item->frame = gOpponentCount + 1;
    }
}

/* rom:0x1083F4 -- a number in six digits. */
void Hud_SetNumber6(s32 unused, struct AnimatorState *item, void *car)
{
    item->frame = DIVIDE(gRaceScore, 100000);
    item++;
    item->frame = DIVIDE(gDivisionRemainder, 10000);
    item++;
    item->frame = DIVIDE(gDivisionRemainder, 1000);
    item++;
    item->frame = DIVIDE(gDivisionRemainder, 100);
    item++;
    item->frame = DIVIDE(gDivisionRemainder, 10);
    item[1].frame = gDivisionRemainder;
}

/* rom:0x10846C -- the time left, from the event's or the laps' limit: at
 * zero the race is timed out, here in the drawer, so a display without this
 * time has no limit; below ten seconds the digits blink. Four digits:
 * minutes and seconds, two each. */
void Hud_SetTimeLeft(s32 unused, struct AnimatorState *item, void *car)
{
    struct AnimatorState *first = item;
    s32 limit;
    s32 elapsed;
    s32 left;
    s32 minutes;
    s32 seconds;
    s32 i;

    if (Race_IsTimeTrial())
    {
        if (gContext->careerRace)
            limit = sTimeLimits[sModeEvents[gCareerMode][MODE_FIRST_EVENT] + gEventIndex];
        else
            limit = sLapTimeLimits[gContext->eventIndex] * gRaceLaps;
    }
    else if (Race_IsDrift())
    {
        limit = gTimeLimit;
    }
    elapsed = FRAMES_TO_HUNDREDTHS(gRaceFrames);
    if (limit - elapsed < 0)
    {
        left = 0;
        if (gRacePhase != RACE_TIMED_OUT)
        {
            gRacePhase = RACE_TIMED_OUT;
            gCountdownTime = RACE_END_TIME;
            RaceMessage_ReplaceForPlayer(&gShownScreen.sprites, RACE_MESSAGE_TIMED_OUT, 1000,
                                         gPlayerIndex);
        }
    }
    else
    {
        left = limit - elapsed;
    }
    minutes = DIVIDE(DIVIDE(left, 100), 60);
    seconds = gDivisionRemainder;
    item->frame = DIVIDE(minutes, 10);
    item++;
    item->frame = gDivisionRemainder;
    item++;
    item->frame = DIVIDE(seconds, 10);
    item[1].frame = gDivisionRemainder;
    if (limit - elapsed <= 999)
    {
        item = first;
        for (i = 0; i < DIGITS; i++)
        {
            if ((gRaceFrames >> 3) & 1)
                item->flags |= STATE_SHOWN;
            else
                item->flags &= ~STATE_SHOWN;
            item++;
        }
    }
}

/* rom:0x1085EC -- the time spent: the digits blink after 9:50, and after ten
 * minutes the player is disqualified, here in the drawer. A sprint's display
 * has no such time, so a sprint has no limit. */
void Hud_SetTimeSpent(s32 unused, struct AnimatorState *item, void *car)
{
    struct AnimatorState *first = item;
    s32 shown = FRAMES_TO_HUNDREDTHS(gRaceFrames);
    s32 elapsed = FRAMES_TO_HUNDREDTHS(gRaceFrames);
    s32 minutes;
    s32 seconds;
    s32 i;

    minutes = DIVIDE(DIVIDE(shown, 100), 60);
    seconds = gDivisionRemainder;
    item->frame = DIVIDE(minutes, 10);
    item++;
    item->frame = gDivisionRemainder;
    item++;
    item->frame = DIVIDE(seconds, 10);
    item[1].frame = gDivisionRemainder;
    if (elapsed > 59000)
    {
        item = first;
        for (i = 0; i < DIGITS; i++)
        {
            if ((gRaceFrames >> 3) & 1)
                item->flags |= STATE_SHOWN;
            else
                item->flags &= ~STATE_SHOWN;
            item++;
        }
    }
    if (elapsed > 60000 && gRacePhase != RACE_DISQUALIFIED)
    {
        gRacePhase = RACE_DISQUALIFIED;
        gCountdownTime = RACE_END_TIME;
        RaceMessage_ReplaceForPlayer(&gShownScreen.sprites, RACE_MESSAGE_DISQUALIFIED, 1000,
                                     gPlayerIndex);
    }
}

/* rom:0x1086F0 -- the record to beat, as m:ss: the event's, or the one the
 * table at sCircuitRecordSlots (0x0877C4DC) gives for gCircuitRecord
 * (0x03005520). */
void Hud_SetRecord(s32 unused, struct AnimatorState *item, void *car)
{
    s32 record;
    s32 minutes;
    s32 seconds;

    if (gContext->careerRace)
        record = gRecords[sModeEvents[gCareerMode][MODE_FIRST_EVENT] + gEventIndex
                          + RECORDS_EVENTS];
    else
    {
        s32 slot = sCircuitRecordSlots[(gCircuitRecord - 1) >> 1] + RECORDS_SECOND;

        record = gRecords[slot];
    }
    minutes = DIVIDE(DIVIDE(record, 100), 60);
    seconds = gDivisionRemainder;
    item->frame = DIVIDE(minutes, 10);
    item++;
    item->frame = gDivisionRemainder;
    item++;
    item->frame = DIVIDE(seconds, 10);
    item[1].frame = gDivisionRemainder;
}

/* rom:0x1087AC -- the tachometer: the needle's angle from the engine's
 * turn against its range, and the light's colour (0x3C0 in gears 1 to 6
 * while Car_CompareShiftSpeed says nothing, 0x7BDE otherwise), except while the
 * screen is leaving or fading. */
void Hud_SetTachometer(s32 unused, struct AnimatorState *item, struct CarState *car)
{
    s32 turn;
    s32 needle;

    DIVIDE(car->shiftSpeed * 7200, car->curveRange);
    turn = car->engineSpeed;
    if (turn < 0)
        turn = -turn;
    needle = DIVIDE(turn * 7200, car->curveRange * 100);
    if (needle == 0)
    {
        item->dy = 0x98;
        return;
    }
    /* matching: needle's low halfword, signed and doubled, written as shifts */
    item->dy = 0xA0 - ((needle << 17) >> 16);
    item->dx = -Math_Sin((item->dy << 13) / 0x98) >> 10;
    if (gExitCode == 0 && gScreenFade == 0)
    {
        if (Car_CompareShiftSpeed(&gShownScreen.entities[gPlayerIndex]) == 0)
        {
            if ((u32)(car->gear - 1) <= 5)
                ObjPalette_SetEntry(0x7E, 0x3C0);
            else
                ObjPalette_SetEntry(0x7E, 0x7BDE);
        }
        else
        {
            ObjPalette_SetEntry(0x7E, 0x7BDE);
        }
    }
}
