/* rom:0x105BAC..0x105C68 -- the gear change hint shown to the player.
 *
 * Between first and the car's top gear, a message of the race display
 * (race_messages.c, through hud_gauges.c's RaceMessage_ReplaceForPlayer, for the player's
 * car only) tells whether the engine speed (the state's engineSpeed) is near
 * the shifting point (shiftSpeed): within 199 of it message 13, above it
 * message 9, below it message 10. car_effects.c's Car_CompareShiftSpeed, which
 * compares the two, is inlined. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "car_data.h"
#include "hud.h"
#include "race_messages.h"

#define MESSAGE_TIME    0x40
#define NEAR_SHIFT      199

/* car_effects.c's Car_CompareShiftSpeed, inlined: 0 while the engine speed is
 * within 199 of the shifting point, else the sign of their difference. */
static inline s32 CompareShift(struct Entity *entity)
{
    struct CarState *car = entity->car;
    s32 difference = car->engineSpeed - car->shiftSpeed;
    s32 distance = difference;

    if (difference < 0)
        distance = -difference;
    if (distance <= NEAR_SHIFT)
        return 0;
    if (difference < 0)
        return -1;
    return 1;
}

/* rom:0x105BAC -- the hint for entity's car: nothing up to neutral or past the
 * top gear (0); with force and throttle set, "up" (-1); else "now" (1) near
 * the shifting point, "down" or "up" (0) away from it. */
s32 Car_GetShiftHint(struct World *world, struct Entity *entity, bool32 force)
{
    struct CarState *car = entity->car;
    const struct CarHandling *handling = &sCarHandling[entity->carModel];

    if (car->gear <= 1 || car->gear > handling->gears)
        return 0;
    if (force && car->throttle)
    {
        RaceMessage_ReplaceForPlayer(&world->sprites, RACE_MESSAGE_SHIFT_UP, MESSAGE_TIME,
                                     entity->number);
        return -1;
    }
    switch (CompareShift(entity))
    {
    case 0:
        RaceMessage_ReplaceForPlayer(&world->sprites, RACE_MESSAGE_SHIFT_NOW, MESSAGE_TIME,
                                     entity->number);
        return 1;
    case -1:
        RaceMessage_ReplaceForPlayer(&world->sprites, RACE_MESSAGE_SHIFT_DOWN, MESSAGE_TIME,
                                     entity->number);
        return 0;
    default:
        RaceMessage_ReplaceForPlayer(&world->sprites, RACE_MESSAGE_SHIFT_UP, MESSAGE_TIME,
                                     entity->number);
        return 0;
    }
}
