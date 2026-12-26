/* Two players, two cars, over the link (augmented build only; scripts/build_augmented.py).
 *
 * The player's routine was made for one car. A linked race runs it for both on each console,
 * and three things that it keeps in one place are then mixed:
 *
 * - the frames in the air (gFramesInAir): the car on the ground sets the count back each frame,
 *   so most landings are silent and most jumps are not kept;
 * - the PLAYER STATS: the fastest speed, the nitrous, the rubber and the best jump take the
 *   other player's car in;
 * - the length of a frame (gFrameStep), which each console measures for itself: it heats a
 *   drag's engines, so one can blow on one console alone; and it counts the wait between a race
 *   lost and its results, so that one console closes the session on the other, which then goes
 *   to the main menu.
 *
 * Here each car has its own count, the other player's car leaves this player's statistics
 * alone, and both consoles heat and wait by one step.
 * The cars themselves must move as on the cartridge, which the other console may be: gFramesInAir
 * is given back as the cartridge has it, because a drag's steering reads it (Car_SteerToLane).
 * Nothing of this goes through the cable. Facing a cartridge the heat and the wait are still
 * two, as between two cartridges. */
#include "global.h"
#include "animator.h"
#include "car_state.h"
#include "cars.h"
#include "game_state.h"
#include "link_exchange.h"
#include "race.h"
#include "world.h"

/* A frame of a linked drag in timer 3's ticks (65 ms): the mean of two consoles on the four
 * roads, from 985 to 1111, so an engine heats as fast as on the cartridge. */
#define COMMON_STEP     1060

/* Read and written by nothing in the game; PlayerCar_SetUp makes it 0. */
#define OWN_AIR(car)    ((car)->unusedZero)

/* In place of PlayerCar_Drive's Car_RunPhysics: the landing by the car's own count. */
void LinkRace_RunPhysics(struct World *world, struct Entity *entity, s32 step)
{
    struct CarState *car = entity->car;
    s32 shared = gFramesInAir;

    if (gLinkMode == LINK_NONE)
    {
        Car_RunPhysics(world, entity, step);
        return;
    }
    gFramesInAir = OWN_AIR(car);
    Car_RunPhysics(world, entity, step);
    OWN_AIR(car) = gFramesInAir;
    if (gFramesInAir != 0)              /* no wheel on the ground: one frame more for both cars */
        gFramesInAir = shared + 1;
}

/* In place of RacingCar_Run's Car_HeatEngine: one step for the two consoles. */
void LinkRace_HeatEngine(struct World *world, struct Entity *entity, u8 quiet)
{
    s32 step = gFrameStep;

    if (gLinkMode != LINK_NONE)
        gFrameStep = COMMON_STEP;
    Car_HeatEngine(world, entity, quiet);
    gFrameStep = step;
}

/* In place of Race_RunFrame's Animator_Draw, the last call before the wait for the results is
 * counted. Nothing else in a linked race reads the step until the next frame measures its own
 * (Race_RunFrame does, for the wrong way of a drift, which the link does not offer). */
void LinkRace_DrawDisplay(struct Animator *sprites, u32 setUp)
{
    Animator_Draw(sprites, setUp);
    if (gLinkMode != LINK_NONE)
        gFrameStep = COMMON_STEP;
}

/* In place of RacingCar_RunByState's RacingCar_Run: the other player's car adds nothing to what
 * this player's has done. The collisions are left as they are: one is counted while either car
 * runs. A linked race counts no distance. */
s32 LinkRace_RunCar(struct World *world, struct Entity *entity)
{
    struct Context *context = gContext;
    s32 nitrous = context->raceNitrous;
    s32 rubber = context->raceRubber;
    s32 fastest = context->raceFastest;
    u16 fastestShown = context->stats[STAT_FASTEST];
    u16 nitrousShown = context->stats[STAT_NITROUS];
    u16 rubberShown = context->stats[STAT_RUBBER];
    u16 bestJump = context->stats[STAT_BEST_JUMP];
    s32 answer = RacingCar_Run(world, entity);

    if (gLinkMode != LINK_NONE && entity->number != gPlayerIndex)
    {
        context->raceNitrous = nitrous;
        context->raceRubber = rubber;
        context->raceFastest = fastest;
        context->stats[STAT_FASTEST] = fastestShown;
        context->stats[STAT_NITROUS] = nitrousShown;
        context->stats[STAT_RUBBER] = rubberShown;
        context->stats[STAT_BEST_JUMP] = bestJump;
    }
    return answer;
}
