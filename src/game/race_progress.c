/* rom:0x106E58..0x107074 -- a car settled on the track, and the cars'
 * progress against the leader.
 *
 * Car_SettleInPlace runs twenty steps of the car's rigid body
 * (car_physics.c's Car_RunPhysics and Body_Step, a step of 0x800) under the
 * pull gBodyPull (0x03006138), the wheels' spin cleared, following the sector
 * the entity stands in (World_FindSectorFrom); the entity is put where the
 * body's point (0, +0x454, +0x458), turned by the body, puts it, and its two
 * heights (height) are set from its y. It was matched in the
 * three-hundred-and-ninety-fifth batch (docs/NFSU2_DECOMPILATION.md).
 *
 * Each car's distance run is its laps done times the track's length (the
 * distance from the start line of the path's last point) plus its
 * distance in the lap (the state's lapDistance); each car then keeps how far the
 * leader is ahead of it, plus 1000. Readings by the code: what reads the
 * lead is not followed. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"
#include "track.h"
#include "race.h"

#define SETTLE_STEPS    20
#define STEP            0x800
#define LEAD_BASE       1000

/* rom:0x106E58 -- the car's body run twenty steps where it stands, the
 * entity following it.
 * matching:
 * - the step is a local set to 0x800 (a register equivalent to a
 *   constant, reloaded at each use); the pull is written global first;
 *   the heights go through a pointer local to a block after the loop,
 *   written height[1] = height[0] = ...;
 * - the test of the entity after the loop, whose body is dead (i is not
 *   read again). Nothing of it is left in the cartridge, but its three
 *   instructions stand until registers are handed out: they bring the
 *   count after the first CSE from 93 to 96, and GCSE's expression table
 *   is sized from it. With 93 the two stack slots GCSE makes (entity +
 *   0x98 and i + 1) are numbered the other way and swap places (the
 *   eighty-sixth batch). Which test stood there, if any did, is not
 *   known; the form is the one the same game's Cars_PushApart and
 *   Driver_SetModeAPitch show. */
void Car_SettleInPlace(struct World *world, struct Entity *entity)
{
    struct CarState *car = entity->car;
    struct RigidBody *body = &car->body;
    s32 step = STEP;
    s32 i;

    for (i = 0; i < SETTLE_STEPS; i++)
    {
        u16 sector = entity->sector;
        struct Vec3 rest;
        s32 j;

        world->lastSector = sector;
        entity->sector = World_FindSectorFrom(world, entity->sector, entity->x,
                                              entity->y, entity->z);
        if (entity->sector == NO_SECTOR)
            entity->sector = sector;
        body->momentum.y += (gBodyPull * body->mass >> 12) * step >> 11;
        for (j = 0; j < 4; j++)
            car->wheels[j].spin = 0;
        gFramesInAir = 0;
        Car_RunPhysics(world, entity, step);
        Body_Step(body, step);
        Body_Step(body, step);
        rest.x = 0;
        rest.y = car->centre.y;
        rest.z = car->centre.z;
        Math_MulVectorMatrix(&rest, &rest, body->orientation);
        /* the entity's x, y and z in a row */
        Math_SubVector((struct Vec3 *)&entity->x, &body->position, &rest);
    }
    if (entity != NULL)
        i = 0;
    {
        s16 *height = entity->height;

        height[1] = height[0] = entity->y >> 8;
    }
}

/* rom:0x106F70 -- each car's distance run, then the leader's lead on it. */
void Race_ComputeLeads(struct World *world)
{
    struct Entity *entity = world->entities;
    struct CarState *car;
    s64 leader = 0;
    s32 i;

    for (i = 0; i < gOpponentCount + 1; i++)
    {
        struct PathSegment *segment;
        struct PathPoint *last;
        u16 count;
        s64 run;

        entity->state = ENTITY_FINISHED;
        car = entity->car;
        segment = &world->segments[entity->lastSegment];
        count = segment->points;
        last = &world->path[segment->firstPoint] + count - 1;
        run = (s64)last->distance * (gRaceLaps - car->lapsLeft) + car->lapDistance;
        if (run > leader)
            leader = run;
        car->result = run;
        entity++;
    }
    entity = world->entities;
    for (i = 0; i < gOpponentCount + 1; i++)
    {
        car = entity->car;
        car->result = (s32)leader - car->result + LEAD_BASE;
        entity++;
    }
}
