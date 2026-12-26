/* rom:0x130B90..0x130E38 -- a traffic car driven ahead, and an entity
 * stepped along its path.
 *
 * TrafficCar_Move speeds an entity up by its period a frame, times 255/256, to twice
 * its car's trafficSpeed (the cars' table at sCarModels (0x087848A0)) plus 500 a level
 * of difficulty (gDifficulty, 0x030057B4); its velocity gains the speed along its
 * heading and loses 122/256 of itself. Its sector is found again (the IWRAM sector
 * search) and the walls are tested where the frame's step takes it
 * (Sector_FindSideMet, between its height and 0x40 above); a wall stops it where it
 * was, with the velocity the test gives back. Then it moves by its velocity times the
 * frame's step / 256. Readings by the code: the search is written as one pass of a
 * loop, as the cartridge counts it. Traffic_StepAlongPath, last, moves an entity to
 * the next point of its path segment at its period, without turning it except where
 * the segment turns. */
#include "global.h"
#include "world.h"
#include "car_data.h"
#include "track.h"
#include "engine_calls.h"
#include "game_state.h"
#include "iwram_routines.h"
#include "race.h"
#include "fixed_math.h"

#define DIFFICULTY_STEP 500
#define DRAG            122
#define TALL            0x40
#define TRIES           1

/* rom:0x130B90 -- a traffic car sped up, steered by its heading, stopped
 * by walls and moved. */
void TrafficCar_Move(struct World *world, struct Entity *entity)
{
    s32 top = (sCarModels[entity->carModel].trafficSpeed + gDifficulty * DIFFICULTY_STEP) * 2;
    u32 angle;
    struct Point2 velocity;
    struct Point2 out;
    s32 moveX;
    s32 moveZ;
    s32 x;
    s32 z;
    s32 i;

    entity->speed = (entity->speed + entity->period) * 255 >> 8;
    if (entity->speed > top)
        entity->speed = top;
    angle = ANGLE(entity->heading);
    entity->velocityX += Math_Sin(angle) * entity->speed >> 14;
    entity->velocityZ = (entity->velocityZ + (Math_Cos(angle) * entity->speed >> 14));
    entity->velocityX = entity->velocityX * DRAG >> 8;
    entity->velocityZ = entity->velocityZ * DRAG >> 8;
    velocity.x = entity->velocityX;
    velocity.z = entity->velocityZ;
    moveX = velocity.x;
    moveZ = velocity.z;
    x = entity->x;
    z = entity->z;
    for (i = 0; i < TRIES; i++)
    {
        world->searchX = x >> 8;
        world->searchY = entity->y >> 8;
        world->searchZ = z >> 8;
        world->lastSector = entity->sector;
        entity->sector = (u16)Render_CallIwram(SECTOR_ROUTINE, world);
        if (entity->sector == NO_SECTOR)
            entity->sector = world->lastSector;
        if (Sector_FindSideMet(world, entity, (x + (moveX * gFrameStep >> 8)) >> 8,
                         (z + (moveZ * gFrameStep >> 8)) >> 8, entity->y >> 8,
                             (entity->y >> 8) + TALL, &out,
                         &velocity))
        {
            entity->velocityX = velocity.x;
            entity->velocityZ = velocity.z;
            entity->x = x;
            entity->z = z;
            break;
        }
        x += moveX;
        z += moveZ;
    }
    entity->x += entity->velocityX * gFrameStep >> 8;
    entity->z += entity->velocityZ * gFrameStep >> 8;
    entity->y += entity->velocityY * gFrameStep >> 8;
}

/* rom:0x130D40 -- an entity stepped along its path: at its period the
 * entity heads for the next point of its segment (the first again after
 * the last), its velocity the distance over the period; at the segment's
 * end its step and timer go back and 2 is answered, else 1. The next
 * point's address is one expression: in two statements the point lives
 * one insn longer and global.c gives it ip and the timer r7, the
 * cartridge's other way round (scripts/replay_global_alloc.py). */
s32 Traffic_StepAlongPath(struct World *world, struct Entity *entity)
{
    struct PathSegment *segment = &world->segments[entity->segment];
    s32 step = entity->step;
    s32 now = entity->timer + 1;

    entity->timer = now;
    if ((s16)entity->timer >= entity->period)
    {
        u32 count = segment->points;
        struct PathPoint *point = world->path;
        struct PathPoint *next;
        s32 inverse;

        point += segment->firstPoint + step;
        entity->timer = now - entity->period;
        step++;
        if (step == count - 1)
            next = world->path + segment->firstPoint;
        else
            next = point + 1;
        if (step >= count)
        {
            entity->step = 0;
            entity->timer = entity->period;
            return 2;
        }
        inverse = sReciprocals[entity->period] >> 8;
        entity->velocityX = (next->x - (entity->x >> 8)) * inverse >> 8;
        entity->velocityZ = (next->z - (entity->z >> 8)) * inverse >> 8;
        if (segment->flags & SEGMENT_TURNS)
            entity->heading = ((point->direction - QUARTER_TURN) & ANGLE_MASK) << 8;
        entity->step = step;
    }
    return 1;
}
