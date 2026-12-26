/* rom:0x108AEC..0x108D6C -- more of the race display's items, and the
 * message relays.
 *
 * Like hud_items.c, each drawer is handed (0, its first item, the car's
 * state) and sets frames (frame) or offsets (flags, +0x0E) of the items:
 * the gear, a gauge from the engine's turn, a bar, the lap, a
 * four-digit number, the units' sign by language. The relays start or
 * stop a race message (race_messages.c's RaceMessage_Launch) for the player only. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "hud.h"
#include "engine_calls.h"
#include "race.h"
#include "race_messages.h"

/* rom:0x108AEC -- frames in hundredths of a second. */
s32 Time_ToHundredths(s32 frames)
{
    return frames * 100 / 60;
}

/* rom:0x108AFC -- the shown display reset with its items (show 1) or all
 * hidden, and the messages cleared. */
void Hud_Reset(s32 show)
{
    struct Animator *sprites = &gShownScreen.sprites;
    struct Animation *header = &sprites->animations[sprites->current];
    struct AnimatorState *item = sprites->states;
    u32 i;

    if (show == 1)
    {
        Hud_ResetItems(sprites);
    }
    else
    {
        for (i = 0; i < header->partCount; i++)
        {
            item->flags &= ~STATE_SHOWN;
            item++;
        }
    }
    RaceMessages_StopAll(sprites);
}

/* rom:0x108B48 -- a message started into a free slot. */
void RaceMessage_Start(s32 unused, u32 index, s32 time)
{
    RaceMessage_Launch(index, time, FALSE);
}

/* rom:0x108B58 -- the gear: 1 to 6 as frames 0 to 5, reverse and
 * neutral (0 and 1) as frames 10 and 11. */
void Hud_SetGear(s32 unused, struct AnimatorState *item, struct CarState *car)
{
    s32 gear = car->gear;

    if (gear <= 1)
        gear += 10;
    else
        gear--;
    item->frame = gear;
}

/* rom:0x108B68 -- a gauge's offset from the engine's turn against its
 * range, at one of two scales by the context's transmission. */
void Hud_SetEngineGauge(s32 unused, struct AnimatorState *item, struct CarState *car)
{
    if (gContext->transmission)
        item->angle = DIVIDE(ABS(car->engineSpeed) << 13, car->curveRange) - 0x200;
    else
        item->angle = DIVIDE(ABS(car->engineSpeed) * (7 << 10), car->curveRange) - 0x200;
}

/* rom:0x108BD0 -- the listing showed it as bytes. */
void Hud_UnusedSetGaugeAngle(s32 unused, struct AnimatorState *item)
{
    item->angle = 0x3800;
}

/* rom:0x108BD8 -- a bar's frame from nitrousLeft, shown. */
void Hud_SetBar(s32 unused, struct AnimatorState *item, struct CarState *car)
{
    s32 frame = car->nitrousLeft / 0xB6DC;

    item->flags |= STATE_SHOWN;
    if (car->nitrousLeft == 0)
        item->frame = 0;
    else
        item->frame = frame;
}

/* rom:0x108C0C -- a drag's item moved by the engine's heat: one
 * and a half times its top bits, negated. */
void Hud_SetHeatOffset(s32 unused, struct AnimatorState *item, struct CarState *car)
{
    s32 value = car->heat >> 13;

    item->dy = -(value + (value >> 1));
}

/* rom:0x108C24 -- does nothing. */
void Hud_UnusedEmpty1(void)
{
}

/* rom:0x108C28 -- the lap being run and, beside it, the race's laps. */
void Hud_SetLap(s32 unused, struct AnimatorState *item, struct CarState *car)
{
    s32 lap = gRaceLaps - car->lapsLeft + 1;

    if (lap > gRaceLaps)
        lap = gRaceLaps;
    item->frame = lap;
    item[1].frame = gRaceLaps;
}

/* rom:0x108C48 -- does nothing. */
void Hud_UnusedEmpty2(void)
{
}

/* rom:0x108C4C -- a number in four digits. */
void Hud_SetNumber(s32 unused, struct AnimatorState *item, void *car)
{
    item->frame = DIVIDE(gUnbankedPoints, 1000);
    item++;
    item->frame = DIVIDE(gDivisionRemainder, 100);
    item++;
    item->frame = DIVIDE(gDivisionRemainder, 10);
    item[1].frame = gDivisionRemainder;
}

/* rom:0x108C9C -- the drift multiplier's item shows the current multiplier. */
void Hud_SetMultiplier(s32 unused, struct AnimatorState *item, void *car)
{
    item->frame = gDriftMultiplier;
}

/* rom:0x108CA8 -- the units' sign: none while the settings' bit is clear,
 * else 3 in Italian and 2 in the other languages. */
void Hud_SetUnits(s32 unused, struct AnimatorState *item, void *car)
{
    s32 frame = gMetricUnits;

    if (frame != 0)
    {
        switch (gLanguage)
        {
        case LANGUAGE_ENGLISH:
        case LANGUAGE_FRENCH:
        case LANGUAGE_GERMAN:
            frame = 2;
            break;
        case LANGUAGE_ITALIAN:
            frame = 3;
            break;
        default:
            return;
        }
    }
    item->frame = frame;
}

/* rom:0x108CDC -- a message started into a free slot, for the player. */
void RaceMessage_StartForPlayer(void *unused, u32 index, s32 time, s32 player)
{
    if (player == gPlayerIndex)
        RaceMessage_Launch(index, time, FALSE);
}

/* rom:0x108CF8 -- a message started over its slot, for the player. */
void RaceMessage_ReplaceForPlayer(void *unused, s32 index, s32 time, s32 player)
{
    if (player == gPlayerIndex)
        RaceMessage_Launch(index, time, TRUE);
}

/* rom:0x108D14 -- message 2 started, for the player. */
void RaceMessage_ShowWrongWay(void *unused, s32 time, s32 player)
{
    if (player == gPlayerIndex)
        RaceMessage_Launch(RACE_MESSAGE_WRONG_WAY, time, FALSE);
}

/* rom:0x108D30 -- Hud_SetUnits, then the next item shown. */
void Hud_SetUnitsAndShowNext(s32 unused, struct AnimatorState *item, void *car)
{
    s32 frame = gMetricUnits;

    if (frame != 0)
    {
        switch (gLanguage)
        {
        case LANGUAGE_ENGLISH:
        case LANGUAGE_FRENCH:
        case LANGUAGE_GERMAN:
            frame = 2;
            break;
        case LANGUAGE_ITALIAN:
            frame = 3;
            break;
        default:
            goto next;
        }
    }
    item->frame = frame;
next:
    item++;
    item->flags |= STATE_SHOWN;
}
