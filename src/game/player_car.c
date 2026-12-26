/* rom:0x12EAC8..0x12F0B8 -- the player's car: its three ratings for the HUD's gauges,
 * and its entity set up for a race.
 *
 * Car_GetRatings (race_state_hooks.c's Hud_SetCarGauges calls it, the garage with no
 * part tried) clears the car's ten part levels (parts), or reads them again from the
 * profile (Performance_SumGroup), as car_transform.c's Car_ClearPerformance and
 * Car_LoadPerformance do (held in place here); a part tried (kind 21, a slot from 9 on,
 * mapped by the table at sTrialParts (0x0878E644)) replaces one level; the car is set
 * up again from its handling record (Car_SetUpHandling). Each rating is then a weighted
 * sum of levels scaled into the record's range: the second (state) by 1/5000 plus 2, at
 * most 10; the first (ratingB) by 1/8000; the third (ratingC) by 1/6000.
 *
 * PlayerCar_SetUp is the player's car's routine when ENTITY_NEW (car_transform.c's
 * RacingCar_RunByState; race_open.c calls it too), the twin of car_entity.c's
 * Car_SetUpEntity for the other cars: a state block of 0x4F8 bytes, the ten part levels
 * as above, four PLAYER STATS counters kept in finer units in the context for the race
 * (raceDistance to raceFastest), the entity's state (ENTITY_PLAYER) and counters, its
 * heading into the block's first word, two speeds from the handling record, the laps, a
 * lane from Path_GetSideOffset, the nitrous (Nitrous_SetUp), the context's four words
 * at burningRubber cleared, the rims for the player (Car_SetUpRims), its height on the
 * track, the handling (Car_SetUpHandling), the heading again from the body's forward
 * row, and the car settled (Car_FindLanes, Car_SettleInPlace). */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "car_data.h"
#include "career.h"
#include "cars.h"
#include "memory.h"
#include "race.h"
#include "track.h"
#include "link.h"
#include "link_exchange.h"

/* A car's five scales in thousandths, which its parts' levels raise (Car_SetUpHandling): its
 * mass, its engine's force, its gears, its grip and its brakes. */
struct Shape
{
    s32 thousandths[5];
};

extern const struct Shape sPlayerCarScales;

#define HEADING_STEP            2608
#define TRIAL_PART              21

/* car_transform.c's Car_ClearPerformance, held in place: the ten words cleared. */
static inline void Car_ClearParts(struct World *world, struct Entity *entity)
{
    Memory_Fill(entity->car->parts, 0, sizeof(entity->car->parts), BY_BYTES);
}

/* car_transform.c's Car_LoadPerformance, held in place: the ten words read. */
static inline void Car_ReadParts(struct World *world, struct Entity *entity)
{
    struct CarState *car = entity->car;

    car->parts[PART_CHASSIS] = Performance_SumGroup(PACKAGES_CHASSIS);
    car->parts[PART_DRIVETRAIN] = Performance_SumGroup(PACKAGES_DRIVETRAIN);
    car->parts[PART_NITROUS] = Performance_SumGroup(PACKAGES_NITROUS);
    car->parts[PART_ENGINE] = Performance_SumGroup(PACKAGES_ENGINE);
    car->parts[PART_TURBO] = Performance_SumGroup(PACKAGES_TURBO);
    car->parts[PART_SUSPENSION] = Performance_SumGroup(PACKAGES_SUSPENSION);
    car->parts[PART_BRAKES] = Performance_SumGroup(PACKAGES_BRAKES);
    car->parts[PART_EXHAUST] = Performance_SumGroup(PACKAGES_EXHAUST);
    car->parts[PART_TIRES] = Performance_SumGroup(PACKAGES_TIRES);
    car->parts[PART_CONTROLS] = Performance_SumGroup(PACKAGES_CONTROLS);
}

/* rom:0x12EAC8 -- the three ratings into *first, *second and *third, with
 * trial's part (or none) on the car. */
void Car_GetRatings(struct World *world, const struct PartTrial *trial, s32 *first, s32 *second,
                    s32 *third)
{
    struct Entity *entity = &world->entities[gPlayerIndex];
    struct CarState *car = entity->car;
    const struct CarHandling *handling = &sCarHandling[entity->carModel];
    struct Shape shape = sPlayerCarScales;
    s32 value;

    if (Link_IsSessionOpen())
        Car_ClearParts(world, entity);
    else
        Car_ReadParts(world, entity);
    if (trial != NULL && trial->kind == TRIAL_PART && trial->slot > 8)
        car->parts[sTrialParts[trial->slot - 9]] = trial->level;
    Car_SetUpHandling(world, entity, &shape, &sCarHandling[entity->carModel]);

    value = car->parts[PART_ENGINE] * 20 + car->parts[PART_TURBO] * 10
            + car->parts[PART_EXHAUST] * 10 + car->parts[PART_DRIVETRAIN] * 10;
    value = handling->ratingA[0] + (handling->ratingA[1] - handling->ratingA[0]) * value / 5000;
    value += 2;     /* matching: the 2 added on its own */
    if (value > 10)
        value = 10;
    *second = value;
    value = car->parts[PART_CHASSIS] * 10 + car->parts[PART_NITROUS] * 20
            + car->parts[PART_ENGINE] * 15 + car->parts[PART_TURBO] * 15
          + car->parts[PART_EXHAUST] * 10 + car->parts[PART_DRIVETRAIN] * 10;
    value = handling->ratingB[0] + (handling->ratingB[1] - handling->ratingB[0]) * value / 8000;
    *first = value;
    value = car->parts[PART_SUSPENSION] * 10 + car->parts[PART_BRAKES] * 20
            + car->parts[PART_CONTROLS] * 10 + car->parts[PART_TIRES] * 20;
    value = handling->ratingC[0] + (handling->ratingC[1] - handling->ratingC[0]) * value / 6000;
    *third = value;
}

/* rom:0x12ED54 -- the player's car's entity set up; answers 1. The fastest speed is kept
 * in miles an hour (PlayerCar_Drive: over 0x2393) and read back here as kilometres an
 * hour: a race has 62 % of it to beat, and may leave a lower one. */
s32 PlayerCar_SetUp(struct World *world, struct Entity *entity)
{
    const struct CarHandling *handling = &sCarHandling[entity->carModel];
    struct CarState *car = Memory_AllocateBlock(sizeof(struct CarState));
    struct Shape shape = sPlayerCarScales;
    s32 i;

    entity->car = car;
    if (Link_IsSessionOpen())
        Car_ClearParts(world, entity);
    else
        Car_ReadParts(world, entity);
    gContext->raceDistance = gContext->stats[STAT_DISTANCE] << 16;
    gContext->raceFastest = gContext->stats[STAT_FASTEST] * SPEED_UNIT;
    gContext->raceNitrous = gContext->stats[STAT_NITROUS] << 16;
    gContext->raceRubber = gContext->stats[STAT_RUBBER] << 6;
    entity->state = ENTITY_PLAYER;
    entity->unusedCleared = 0;
    entity->step = 0;
    entity->point = 0;
    entity->forward = 0;
    entity->line = Path_FindLinePassed(world, entity);
    if (Race_IsDrag())
        entity->line = 0;
    entity->altLine = entity->line;
    entity->velocityX = 0;
    entity->velocityY = 0;
    entity->velocityZ = 0;
    if (Race_IsLinked())
        entity->flags = (entity->flags & ~FLAG_ALWAYS) | FLAG_KEEPS_MODEL;
    car->heading = ((entity->heading >> 8) << 15) / HEADING_STEP;
    car->gear = 1;
    /* The weight (ten times the mass) shared between the axles: each carries
     * the other's share of the wheelbase.
     * matching: ten times the first word, then the product (as car_entity.c) */
    car->frontLoad = handling->rearAxleDistance * (10 * handling->mass) / handling->wheelbase;
    car->rearLoad = handling->frontAxleDistance * (10 * handling->mass) / handling->wheelbase;
    car->wheelsOnGround = 4;
    car->lapsForPlace = car->lapsLeft = gRaceLaps;
    car->lapDistance = 0;
    car->lineDistance = 1;
    car->unusedMaximum = 0x7FFFFFFF;
    car->unusedZero = 0;
    car->flameB = 0xFFFF;
    car->flameA = -1;
    car->contactFlags = 0;
    car->lane = Lanes_NearestMasked(Path_GetSideOffset(world, entity), -1);
    car->laneBit = 1 << car->lane;
    Nitrous_SetUp(entity, car);
    for (i = 0; i < 4; i++)
        gContext->burningRubber[i] = 0;
    if (entity->number == gPlayerIndex)
        Car_SetUpRims(world, entity);
    entity->y = Ground_GetHeight(world, entity->sector, entity->x >> 8, entity->z >> 8);
    car->x = entity->x;
    car->z = entity->z;
    gBodyPull = RACE_PULL;
    Car_SetUpHandling(world, entity, &shape, &sCarHandling[entity->carModel]);
    car->heading = Math_ArcTangent(car->body.orientation[6] >> 4, car->body.orientation[8] >> 4);
    Car_FindLanes(world, entity);
    Car_SettleInPlace(world, entity);
    if (Race_IsLinked() || gLinkMode != LINK_NONE)
        entity->spoiler = 0;
    return 1;
}
