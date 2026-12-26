/* rom:0x12DD9C..0x12DEA4 -- more small routines of the world's entities.
 *
 * They follow the pattern of track_routines.c (set up by Entity_PutOnGround when
 * ENTITY_NEW, then ENTITY_RUNNING). Entity_RunWithLamps keeps yaw at its heading's
 * angle and calls Car_DrawLamps with it on the frames it is in sight;
 * Entity_UnusedRunOnGroundA and Entity_UnusedRunOnGroundB are set up and run by
 * Entity_TakeGround; Entity_UnusedSetUpOnGroundA and Entity_UnusedSetUpOnGroundB are
 * only set up. No branch or pointer of the cartridge reaches these four
 * (scripts/unreferenced_functions.py): dead code, kept because the image holds it. */
#include "global.h"
#include "fixed_math.h"
#include "world.h"
#include "cars.h"
#include "track.h"

/* rom:0x12DD9C -- an entity turned with its heading, and handed to
 * Car_DrawLamps on the frames it is in sight. */
s32 Entity_RunWithLamps(struct World *world, struct Entity *entity)
{
    u16 *state = &entity->state;
    s32 now = *state;

    if (now == ENTITY_RUNNING)
    {
        s32 angle = (entity->heading >> 8) & ANGLE_MASK;

        entity->yaw = angle;
        if (entity->flags & FLAG_DRAWN)
            Car_DrawLamps(world, entity, angle, ANGLE_MASK - gGarageAngle, 0x20);
    }
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, entity);
        *state = ENTITY_RUNNING;
    }
    Entity_TakeGround(world, entity);
    return 1;
}

/* rom:0x12DE04, rom:0x12DE34 -- entities that are set up and run. */
s32 Entity_UnusedRunOnGroundA(struct World *world, struct Entity *entity)
{
    u16 *state = &entity->state;
    s32 now = *state;

    if (now == ENTITY_RUNNING)
        ;
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, entity);
        *state = ENTITY_RUNNING;
    }
    Entity_TakeGround(world, entity);
    return 1;
}

s32 Entity_UnusedRunOnGroundB(struct World *world, struct Entity *entity)
{
    u16 *state = &entity->state;
    s32 now = *state;

    if (now == ENTITY_RUNNING)
        ;
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, entity);
        *state = ENTITY_RUNNING;
    }
    Entity_TakeGround(world, entity);
    return 1;
}

/* rom:0x12DE64, rom:0x12DE84 -- entities that are only set up. */
s32 Entity_UnusedSetUpOnGroundA(struct World *world, struct Entity *entity)
{
    u16 *state = &entity->state;
    s32 now = *state;

    if (now == ENTITY_RUNNING)
        ;
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, entity);
        *state = ENTITY_RUNNING;
    }
    return 1;
}

s32 Entity_UnusedSetUpOnGroundB(struct World *world, struct Entity *entity)
{
    u16 *state = &entity->state;
    s32 now = *state;

    if (now == ENTITY_RUNNING)
        ;
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, entity);
        *state = ENTITY_RUNNING;
    }
    return 1;
}
