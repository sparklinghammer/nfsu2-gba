/* rom:0x12D084..0x12D438 -- a racing car's entity set up, and small
 * entity routines.
 *
 * Car_SetUpEntity is the car's routine for an ENTITY_NEW (entity_triggers.c's
 * Car_RunOnPath calls it): it gives the entity a state block of 0x4F8 bytes (the
 * car's state, race_view.c), puts it at its placement, turns its heading into the
 * block's first word, takes two speeds from the handling record (sCarHandling,
 * 0x08784EC0, gearbox.c), the laps, a random value, its lane, four corners of its
 * body (Car_PutCornersOnGround), ten words from gForcedPartLevel (0x03006150) or
 * from the first car, the handling of record 14 and then its own (Car_SetUpHandling,
 * with Race_BracketPhase between), its wheels' grip raised by a quarter, and settles
 * it on the track (Car_SettleInPlace). Entity_RunSideways keeps an entity's yaw a
 * quarter turn off its heading. The rest pass an entity on to the traffic's spawn
 * points (specs/NFSU2_MODEL_FORMAT.md, section 8db) or answer 1; five of them sit in
 * the alignment after the others. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "car_data.h"
#include "cars.h"
#include "memory.h"
#include "race.h"
#include "track.h"

/* A car's five scales in thousandths, which its parts' levels raise (Car_SetUpHandling): its
 * mass, its engine's force, its gears, its grip and its brakes. */
struct Shape
{
    s32 thousandths[5];
};

extern const struct Shape sCarEntityScales;

#define DEFAULT_HANDLING    14
#define HEADING_STEP        2608
#define CORNERS             4

/* rom:0x12D084 -- a racing car's entity set up. */
s32 Car_SetUpEntity(struct World *world, struct Entity *entity)
{
    const struct CarHandling *handling = &sCarHandling[entity->carModel];
    struct CarState *car = Memory_AllocateBlock(sizeof(struct CarState));
    struct CarState *first = world->entities->car;
    struct Vec3 corners[CORNERS];
    struct Shape shape = sCarEntityScales;
    u16 sectors[CORNERS];
    s32 i;

    entity->segment = 0;
    entity->lastSegment = 0;
    if (Race_IsMenuWorld())
    {
        gBodyPull = MENU_PULL;
        gWorldIsRace = 0;
    }
    else
        gWorldIsRace = 1;
    Entity_PutOnGround(world, entity);
    entity->car = car;
    entity->state = ENTITY_RUNNING;
    entity->timer = entity->period;
    entity->step = 0;
    entity->point = 0;
    entity->line = Path_FindLinePassed(world, entity);
    if (Race_IsDrag())
        entity->line = 0;
    entity->forward = 0;
    entity->altLine = entity->line;
    entity->unusedCleared = 0;
    entity->velocityX = 0;
    entity->velocityY = 0;
    entity->velocityZ = 0;
    entity->x = ((const struct Entity *)world->placements)[entity->number].x;
    entity->z = ((const struct Entity *)world->placements)[entity->number].z;
    car->heading = ((entity->heading >> 8) << 15) / HEADING_STEP;
    car->rainDrift = 0;
    car->gear = 1;
    car->frontLoad = handling->rearAxleDistance * (10 * handling->mass) / handling->wheelbase;
    car->rearLoad = handling->frontAxleDistance * (10 * handling->mass) / handling->wheelbase;
    car->wheelsOnGround = 4;
    car->lapsForPlace = car->lapsLeft = gRaceLaps;
    car->laneTimer = (Random_Next() >> 7) & 15;
    Nitrous_SetUp(entity, car);
    if (Race_IsModeFourteen())
        car->lane = LANE_MIDDLE;
    else
    {
        car->lane = Path_GetLane(world, entity);
        if (gRaceMode == MODE_MENU_WORLD)
            car->lane = LANE_MIDDLE;
    }
    corners[0].x = -32;
    corners[1].x = 32;
    corners[2].x = -32;
    corners[3].x = 32;
    corners[0].z = 85;
    corners[1].z = 85;
    corners[2].z = -42;
    corners[3].z = -42;
    Car_PutCornersOnGround(world, entity, corners, sectors, CORNERS);
    if (gForcedPartLevel >= 0)
    {
        car->parts[PART_CHASSIS] = gForcedPartLevel;
        car->parts[PART_DRIVETRAIN] = gForcedPartLevel;
        car->parts[PART_NITROUS] = gForcedPartLevel;
        car->parts[PART_ENGINE] = gForcedPartLevel;
        car->parts[PART_TURBO] = gForcedPartLevel;
        car->parts[PART_SUSPENSION] = gForcedPartLevel;
        car->parts[PART_BRAKES] = gForcedPartLevel;
        car->parts[PART_EXHAUST] = gForcedPartLevel;
        car->parts[PART_TIRES] = gForcedPartLevel;
        car->parts[PART_CONTROLS] = gForcedPartLevel;
    }
    else
    {
        car->parts[PART_CHASSIS] = first->parts[PART_CHASSIS];
        car->parts[PART_DRIVETRAIN] = first->parts[PART_DRIVETRAIN];
        car->parts[PART_NITROUS] = first->parts[PART_NITROUS];
        car->parts[PART_ENGINE] = first->parts[PART_ENGINE];
        car->parts[PART_TURBO] = first->parts[PART_TURBO];
        car->parts[PART_SUSPENSION] = first->parts[PART_SUSPENSION];
        car->parts[PART_BRAKES] = first->parts[PART_BRAKES];
        car->parts[PART_EXHAUST] = first->parts[PART_EXHAUST];
        car->parts[PART_TIRES] = first->parts[PART_TIRES];
        car->parts[PART_CONTROLS] = first->parts[PART_CONTROLS];
    }
    Car_SetUpHandling(world, entity, &shape, &sCarHandling[DEFAULT_HANDLING]);
    Race_BracketPhase(world, entity);
    Car_SetUpHandling(world, entity, &shape, &sCarHandling[entity->carModel]);
    for (i = 0; i < 4; i++)
        car->wheels[i].gripFactor = car->wheels[i].gripFactor * 5 * 1024 >> 12;
    Car_SettleInPlace(world, entity);
    entity->flags |= FLAG_CAR;
    if (entity->number == gPlayerIndex)
        Car_SetUpRims(world, entity);
    car->x = entity->x;
    car->z = entity->z;
    return 1;
}

/* rom:0x12D3B4 -- an entity whose yaw is kept a quarter turn off its
 * heading, run by Entity_TakeGround. */
s32 Entity_RunSideways(struct World *world, struct Entity *entity)
{
    u16 *state = &entity->state;
    s32 now = *state;

    if (now == ENTITY_RUNNING)
        entity->yaw = (0x1000 - (entity->heading >> 8)) & 0x3FFF;
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, entity);
        *state = ENTITY_RUNNING;
    }
    Entity_TakeGround(world, entity);
    return 1;
}

/* rom:0x12D400 -- a spawn point ahead of the cars. */
s32 SpawnPoint_RunType42(struct World *world, struct Entity *entity)
{
    return Traffic_RunSpawnPointAhead(world, entity);
}

/* rom:0x12D40C, rom:0x12D410 -- two routines that do nothing. */
s32 ObjectType43_Run(void)
{
    return 1;
}

s32 ObjectType44_Run(void)
{
    return 1;
}

/* rom:0x12D414 -- a spawn point. */
s32 SpawnPoint_RunType45(struct World *world, struct Entity *entity)
{
    return Traffic_RunSpawnPoint(world, entity);
}

/* rom:0x12D420 -- a spawn point. */
s32 SpawnPoint_RunType46(struct World *world, struct Entity *entity)
{
    return Traffic_RunSpawnPoint(world, entity);
}

/* rom:0x12D42C, rom:0x12D430, rom:0x12D434 -- three routines that do
 * nothing. */
s32 ObjectType47_Run(void)
{
    return 1;
}

s32 ObjectType48_Run(void)
{
    return 1;
}

s32 ObjectType49_Run(void)
{
    return 1;
}
