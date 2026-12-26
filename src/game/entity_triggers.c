/* rom:0x12CED4..0x12D084 -- three behaviours of the world's entities.
 *
 * An entity is ENTITY_NEW before it is set up and ENTITY_RUNNING while it runs
 * (ENTITY_FINISHED or ENTITY_OUT once a car's race is over, race_results.c). Each
 * behaviour sets up an ENTITY_NEW with Entity_PutOnGround (or Car_SetUpEntity for a
 * car) and returns 1. Trigger_RunProximity (entry 16 of the behaviours' table at
 * sEntityRoutines (rom:0x786D48), specs/NFSU2_MODEL_FORMAT.md) calls
 * Camera_FollowEntity with 0x80 while the player's car is within 181 units (whole units
 * of 4096) and the mode gViewMode (0x030057A8) is not VIEW_ENTITY; once the car is
 * farther and the entity is the one gFollowedEntity (0x030060BC) follows in that mode,
 * it lets it go and sets the mode back (VIEW_NONE or VIEW_BEHIND, from gCameraOption
 * (0x03005594)) through View_Switch. Car_RunOnPath moves a car while it runs
 * (Sector_RemoveEntity, Sector_AddEntity), returning 0 when Car_FollowPath answers 2
 * unless the race (gRacePhase) is in RACE_OPENING, RACE_COUNTDOWN, RACE_FROZEN or
 * RACE_HELD; it marks the player's car in its flags and draws its rims when
 * Math_IsTurnSideways answers for its heading. */
#include "global.h"
#include "world.h"
#include "cars.h"
#include "race.h"
#include "track.h"
#include "fixed_math.h"

#define NEAR            0x7FFF      /* a squared distance in units of 4096 */
#define HALF_TURN_UNITS 0x4000

/* rom:0x12CED4 -- the proximity trigger. */
s32 Trigger_RunProximity(struct World *world, struct Entity *entity)
{
    u16 *state = &entity->state;
    s32 now = *state;

    if (now == ENTITY_RUNNING)
    {
        if (gContext->actionCam)
        {
            struct Entity *player = &world->entities[gPlayerIndex];

            if (player->state != ENTITY_FINISHED && player->state != ENTITY_OUT)
            {
                s32 dx = (entity->x >> 12) - (player->x >> 12);
                s32 dz = (entity->z >> 12) - (player->z >> 12);

                if (dx * dx + dz * dz <= NEAR)
                {
                    if (gViewMode != VIEW_ENTITY)
                        Camera_FollowEntity(entity, 0x80);
                }
                else if (gFollowedEntity == entity->number && gViewMode == VIEW_ENTITY)
                {
                    gFollowedEntity = -1;
                    if (gCameraOption == 0)
                    {
                        gViewMode = VIEW_NONE;
                        View_Switch(world);
                    }
                    else if (gCameraOption == 1)
                    {
                        gViewMode = VIEW_BEHIND;
                        View_Switch(world);
                    }
                }
            }
        }
    }
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, entity);
        *state = ENTITY_RUNNING;
        entity->step = now;
    }
    return 1;
}

/* rom:0x12CFB4 -- an entity that only needs setting up. */
s32 Entity_RunStill(struct World *world, struct Entity *entity)
{
    u16 *state = &entity->state;
    s32 now = *state;

    /* matching: the running state is tested first, as the trigger above
       does, though nothing is done in it */
    if (now == ENTITY_RUNNING)
        ;
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, entity);
        *state = ENTITY_RUNNING;
        entity->step = now;
    }
    return 1;
}

/* rom:0x12CFDC -- a car moved for the frame; 0 when Car_FollowPath stops
 * it. Stopped at the end of its path, a finished opponent is not put back in
 * its sector's list: it is drawn no more, and the cars still meet it. */
s32 Car_RunOnPath(struct World *world, struct Entity *entity)
{
    s32 now = entity->state;

    if (now == ENTITY_RUNNING || now == ENTITY_FINISHED)
    {
        Sector_RemoveEntity(world, entity);
        if (gRacePhase > RACE_COUNTDOWN && gRacePhase != RACE_HELD && gRacePhase != RACE_FROZEN
            && Car_FollowPath(world, entity, 0x57E40) == 2)
            return 0;
        Sector_AddEntity(world, entity);
        entity->flags &= ~FLAG_FOLLOWED;
        if (entity->number == gPlayerIndex)
        {
            entity->flags |= FLAG_FOLLOWED;
            if (Math_IsTurnSideways(ANGLE(entity->heading), HALF_TURN_UNITS - gGarageAngle))
                Car_DrawRims(world, entity);
        }
    }
    else if (now == ENTITY_NEW)
        Car_SetUpEntity(world, entity);
    return 1;
}
