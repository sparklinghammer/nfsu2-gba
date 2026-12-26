/* rom:0x12DBA4..0x12DD9C -- small routines of the world's entities.
 *
 * Fifteen routines answering 1 sit in the alignment after Burst_RunLooping
 * (track_nodes.c). Entity_RunGrounded is a routine whose entity is set on the ground as
 * it starts (Ground_GetHeight from its sector and place) and keeps yaw at its heading's
 * angle, then is run by Entity_TakeGround; 3 puts it back to running without turning
 * it. The others follow the same pattern (set up by Entity_PutOnGround when ENTITY_NEW,
 * then ENTITY_RUNNING): Thrower_Run is such an entity that, with a timer (where a car
 * keeps its line) counted down by random steps from 512, calls ThrownObject_Throw;
 * Entity_RunTurnedAtOrigin keeps entity 0 at the world's origin; Glow_Run hands
 * Glow_Draw a transform from Entity_PlaceInViewTurned and the point sGlowPlace
 * (0x08756D38); Entity_RunFacingView keeps yaw at its heading's angle and viewYaw at
 * that angle seen from the view (gViewHeading, 0x03000210, less a half turn). The
 * routines after it are in entity_routines.c. */
#include "global.h"
#include "effects.h"
#include "fixed_math.h"
#include "world.h"
#include "cars.h"
#include "track.h"

#define STATE_RESUMED   3
#define TIMER_START     512

/* These kinds keep a timer where a car keeps its line. */
#define routineTimer        line

/* rom:0x12DBA4 to rom:0x12DBDC -- fifteen routines that do nothing. */
s32 ObjectType21_Run(void)
{
    return 1;
}

s32 ObjectType24_Run(void)
{
    return 1;
}

s32 ObjectType25_Run(void)
{
    return 1;
}

s32 ObjectType26_Run(void)
{
    return 1;
}

s32 ObjectType27_Run(void)
{
    return 1;
}

s32 ObjectType30_Run(void)
{
    return 1;
}

s32 ObjectType31_Run(void)
{
    return 1;
}

s32 ObjectType32_Run(void)
{
    return 1;
}

s32 ObjectType33_Run(void)
{
    return 1;
}

s32 ObjectType34_Run(void)
{
    return 1;
}

s32 ObjectType35_Run(void)
{
    return 1;
}

s32 ObjectType36_Run(void)
{
    return 1;
}

s32 ObjectType37_Run(void)
{
    return 1;
}

s32 ObjectType38_Run(void)
{
    return 1;
}

s32 ObjectType39_Run(void)
{
    return 1;
}

/* rom:0x12DBE0 -- an entity on the ground, turned with its heading. */
s32 Entity_RunGrounded(struct World *world, struct Entity *entity)
{
    u16 *state = &entity->state;
    s32 now = *state;

    if (now == ENTITY_RUNNING)
        entity->yaw = ANGLE(entity->heading);
    else if (now == STATE_RESUMED)
        *state = ENTITY_RUNNING;
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, entity);
        *state = ENTITY_RUNNING;
        entity->y = Ground_GetHeight(world, entity->sector, entity->x >> 8, entity->z >> 8);
        entity->yaw = ANGLE(entity->heading);
    }
    Entity_TakeGround(world, entity);
    return 1;
}

/* rom:0x12DC38 -- an entity on the ground that calls ThrownObject_Throw now and
 * then, its timer counted down by random steps. */
s32 Thrower_Run(struct World *world, struct Entity *entity)
{
    u16 *state = &entity->state;
    s32 now = *state;

    if (Entity_RunGrounded(world, entity))
    {
        if (now == ENTITY_RUNNING)
        {
            entity->routineTimer -= Random_Next() >> 11;
            if (entity->routineTimer <= 0)
            {
                ThrownObject_Throw(world, entity, world->entities);
                entity->routineTimer = TIMER_START;
            }
        }
        else if (now == ENTITY_NEW)
        {
            Entity_PutOnGround(world, entity);
            *state = ENTITY_RUNNING;
            entity->routineTimer = TIMER_START;
        }
    }
    Entity_TakeGround(world, entity);
    return 1;
}

/* rom:0x12DCA4 -- an entity turned with its heading; entity 0 is kept at
 * the world's origin. */
s32 Entity_RunTurnedAtOrigin(struct World *world, struct Entity *entity)
{
    u16 *state = &entity->state;
    s32 now = *state;

    if (now == ENTITY_RUNNING)
    {
        if (entity->number == 0)
        {
            entity->x = 0;
            entity->z = 0;
            entity->sector = 0;
        }
        entity->yaw = ANGLE(entity->heading);
    }
    else if (now == STATE_RESUMED)
        ;
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, entity);
        *state = ENTITY_RUNNING;
    }
    Entity_TakeGround(world, entity);
    return 1;
}

/* rom:0x12DCF4 -- an entity drawn from its transform. */
s32 Glow_Run(struct World *world, struct Entity *entity)
{
    struct Transform transform;
    struct Vec3 point = sGlowPlace;

    Entity_PlaceInViewTurned(world->view, entity, &transform);
    Glow_Draw(world, entity, &transform, &point, 0xC0, GLOW_TILE, 2);
    Entity_TakeGround(world, entity);
    return 1;
}

/* rom:0x12DD40 -- an entity turned with its heading, viewYaw holding that
 * heading seen from the view.
 * matching: the angle is a u16, as the field it goes to. As an s32 the
 * mask is loaded straight into the register both "and"s use; as a u16 it
 * is loaded into r0 and copied, as on the cartridge. */
s32 Entity_RunFacingView(struct World *world, struct Entity *entity)
{
    u16 *state = &entity->state;
    s32 now = *state;

    if (now == ENTITY_RUNNING)
    {
        u16 angle = (entity->heading >> 8) & ANGLE_MASK;

        entity->yaw = angle;
        entity->viewYaw = (gViewHeading.y - angle - HALF_TURN) & ANGLE_MASK;
    }
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, entity);
        *state = ENTITY_RUNNING;
    }
    Entity_TakeGround(world, entity);
    return 1;
}
