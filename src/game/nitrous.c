/* rom:0x132C90..0x133044 -- a car's nitrous and its engine's heat.
 *
 * Nitrous_SetUp sets a car's nitrous from its part's level (PART_NITROUS, 100 in
 * the race modes 8 to 12): 0x50000 of it (nitrousLeft), burnt at
 * 0x9C0 - level * 1712 / 100 a frame (nitrousDrain), with a power of
 * 0x1500 + level * 2048 / 100 (nitrousPower); none at level 0. Nitrous_Burn
 * burns a frame of it while it is on (nitrous), at the burn times 256 over
 * the frame rate, and counts it on the race screen (gContext (0x030058AC) raceNitrous,
 * its top half in the NITROUS USED statistic). Car_HeatEngine heats the engine (heat) while
 * the car runs above its limit (by its heatRise times 2^17 over the rate,
 * halved and less a quarter), and cools it by heatFallRate otherwise; at
 * 0x6FFFF the race ends (message 4 to the player, RACE_FAILED, the car
 * in gEndingCar (0x030059A0)), and above 0x50000 the player is warned (message 3).
 * Over the link the rate is still this console's own (gFrameStep): the two consoles
 * do not give a car the same heat, and one may see its engine blow before the other,
 * or alone.
 * Race_EndOnContact ends the race in the same way when the car's contactFlags has one
 * of its low three bits set. engineSpeed and shiftSpeed are in turns a minute. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"
#include "race.h"
#include "hud.h"
#include "engine_calls.h"
#include "game_state.h"
#include "race_messages.h"

#define FULL_NITROUS    100
#define MOST_HEAT       0x6FFFF
#define HOT             0x50000

/* rom:0x132C90 -- a car's nitrous set up from its part's level (full in the
 * race modes 8 to 12). */
void Nitrous_SetUp(struct Entity *unused, struct CarState *car)
{
    s32 level = car->parts[PART_NITROUS];

    if (Race_IsLinked())
        level = FULL_NITROUS;
    car->heat = 0;
    car->heatFallRate = 0x200;
    car->heatRise = 6;
    if (level == 0)
    {
        car->nitrousLeft = 0;
        car->nitrousDrain = 0;
        car->nitrousPower = 0;
        car->nitrous = 0;
    }
    else
    {
        car->nitrousLeft = 0x50000;
        car->nitrousDrain = 0x9C0 - level * 0x6B0 / 100;
        car->nitrousPower = (level << 11) / 100 + 0x1500;
        car->nitrous = 0;
    }
}

/* rom:0x132D3C -- the race ended by entity when its state's contactFlags says so
 * (in the races Race_IsDrag names, out of modes 8 to 12).
 * matching: the message routine is passed the entity's number as the
 * player it is for (hud_gauges.c), which holds it in r3. */
void Race_EndOnContact(struct World *world, struct Entity *entity, s32 unused)
{
    struct CarState *car = entity->car;
    bool32 mode;

    if (car == NULL || !Race_IsDrag())
        return;
    mode = Race_IsLinked();
    if (mode || gRacePhase == RACE_FAILED || !(car->contactFlags & CONTACT_ANY))
        return;
    if (entity->number == gPlayerIndex)
        RaceMessage_ReplaceForPlayer(&world->sprites, RACE_MESSAGE_CRASHED, 0x400, entity->number);
    gRacePhase = RACE_FAILED;
    gEndingCar = entity->number;
    gCountdownTime = RACE_END_TIME;
    gContext->wreckCleared = 0;
    gContext->restoreBumperCamera = 0;
    if (gViewMode == VIEW_NONE)
    {
        gCameraOption = 0;
        gContext->restoreBumperCamera = 1;
    }
}

/* rom:0x132DF8 -- a car's engine heated while it runs above its limit (engineSpeed
 * against shiftSpeed + 200) and cooled otherwise; overheated, the race ends.
 * matching: the frame rate is shifted, divided and turned into the rise in
 * one variable, and the rise is the quotient's half less its quarter in
 * one expression. */
void Car_HeatEngine(struct World *world, struct Entity *entity, u8 quiet)
{
    s32 rate = 600 / (gFrameStep / 28);
    struct CarState *car;
    u32 *heat;
    u32 now;

    if (!Race_IsDrag())
        return;
    car = entity->car;
    heat = &car->heat;
    now = *heat;
    if (now >= MOST_HEAT)
        return;
    if (car->engineSpeed > car->shiftSpeed + 200)
    {
        s32 load = car->heatRise << 17;

        rate <<= 16;
        rate = DIVIDE(rate, 0x1500);
        rate = load / rate / 2 - load / rate / 4;
        *heat += rate;
        if (*heat > MOST_HEAT)
        {
            *heat = MOST_HEAT;
            if (entity->number == gPlayerIndex)
                RaceMessage_ReplaceForPlayer(&world->sprites, RACE_MESSAGE_ENGINE_BLOWN, 0xFF,
                                             entity->number);
            gRacePhase = RACE_FAILED;
            gEndingCar = entity->number;
            gCountdownTime = RACE_END_TIME;
            gContext->wreckCleared = 0;
            gContext->restoreBumperCamera = 0;
            if (gViewMode == VIEW_NONE)
            {
                gCameraOption = 0;
                gContext->restoreBumperCamera = 1;
            }
        }
        else if (*heat > HOT && !quiet)
            RaceMessage_StartForPlayer(&world->sprites, RACE_MESSAGE_ENGINE_HOT, 0x20,
                                       entity->number);
    }
    else if (now != 0)
    {
        if (now < car->heatFallRate)
            *heat = 0;
        else
            *heat = now - car->heatFallRate;
    }
}

/* rom:0x132F64 -- a frame of nitrous burnt, counted on the race screen.
 * matching: the division of what is left by the burn is made and not
 * used, as on the cartridge; the burn is shifted before the rate. */
void Nitrous_Burn(struct World *world, struct Entity *entity)
{
    s32 rate = 600 / ((gFrameRate << 6) / 28);
    struct CarState *car = entity->car;
    s32 left;
    s32 used;

    if (!car->nitrous)
        return;
    if (car->nitrousDrain == 0)
        left = DIVIDE(car->nitrousLeft, 1);
    else
        left = DIVIDE(car->nitrousLeft, car->nitrousDrain);
    used = car->nitrousDrain << 8;
    rate <<= 16;
    rate = DIVIDE(rate, 0x1500);
    used /= rate;
    gContext->raceNitrous += used;
    gContext->stats[STAT_NITROUS] = gContext->raceNitrous >> 16;
    car->nitrousLeft -= used;
    if (car->nitrousLeft < 0)
        car->nitrousLeft = 0;
}
