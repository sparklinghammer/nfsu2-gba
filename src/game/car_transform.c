/* rom:0x12F0B8..0x12F7C4 -- entity 0 led along the path, an entity's transform built
 * from its corners, a car's distance in the lap, a racing car's routine, and small
 * helpers.
 *
 * Path_StepFirstEntity moves the world's first entity to the next point of its segment
 * of the track's path (Entity_MoveTo, its step at step wrapping at the segment's count)
 * and puts the four wheel heights of its state at its height.
 * Entity_TransformFromCorners reads an entity's ground record (GroundRecords_Take, into
 * ground, 0xFF for none); with one, it puts four corners (x of -32 and 32, z of 85 and
 * -42) on the ground (Entity_PutPointsOnGround), builds the transform
 * (Car_BuildTransform with the world's view and its record of grounds, 48 bytes each)
 * and, while gViewMode (0x030057A8) is set, runs Car_DrawLamps and
 * Car_DrawExhaustFlames with its heading; for the player's car seen from itself the
 * horizon line (gHorizonLine, 0x03005878) follows the record's +0x1C.
 * Entity_StepAlongSegment projects an entity onto the line from its point of the path
 * to the next (Segment_NearestPoint, and Box_Contains to tell whether the projection
 * falls on it), moving its step on or back by one when it falls on the next or the
 * previous line; the car's distance in the lap (lapDistance) is the point's distance
 * from the start plus the part of the line covered, in squares (a 64-bit product and
 * quotient). RacingCar_RunByState is a racing car's routine by state: set up
 * (PlayerCar_SetUp) when ENTITY_NEW, run (RacingCar_Run) when ENTITY_PLAYER or
 * ENTITY_FINISHED; once finished, the race is ended once: gExitCode (0x03005950) set
 * and the fade (gScreenFade, 0x030057DC) started at -16, then, out of a link race,
 * RACE_FINISHED with the car's number in gEndingCar (0x030059A0). The helpers after it:
 * whether two entities are within 255 (squared, as car_contacts.c measures);
 * gUnusedSixteen (0x030000B0) set to 16 when it is 0 (hidden in the padding); an
 * entity's partnerKey handed to Entity_PartnerHook or Entity_NoPartnerHook; two that
 * look an entity up by its partnerKey (Entity_FindNearby) and, when it is
 * STATUS_PUSHED, push it by -32 or -64 (Entity_NoteDamage) with event sound 17; a car's
 * ten words at parts cleared, or filled from Performance_SumGroup in the order 3, 2, 9,
 * 1, 5, 6, 7, 0, 4, 8; and an entity's step set to the point of its segment nearest to
 * it (squared, in 16ths of whole units), with six routines answering 1 in the alignment
 * after it. ThrownObject_Spawn spawns a TYPE_THROWN from another: its sector,
 * place (0x5000 higher) and heading, its sizes moved by half its heading's sine and
 * cosine, scale 0x80, step 0x20, push -64, with event sound 6; it returns the new
 * index, 0xFFFF when the pool is empty. That entity's routine, ThrownObject_Run, is in
 * thrown_object.c, which also throws one. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "career.h"
#include "cars.h"
#include "memory.h"
#include "track.h"
#include "engine_calls.h"
#include "sound.h"
#include "game_state.h"
#include "iwram_routines.h"
#include "link_exchange.h"
#include "race.h"

void *memset(void *dest, int value, unsigned long bytes);

#define NO_GROUND       0xFF
#define STATE_PAUSED    3
#define NEAR            0xFF
#define PUSH_SOUND      17
#define SPAWN_SOUND     6
#define CORNERS         4

/* rom:0x12F0B8 -- the world's first entity moved on to the next point of
 * its segment. */
void Path_StepFirstEntity(struct World *world)
{
    struct Entity *entity = world->entities;
    struct PathSegment *segment = &world->segments[entity->segment];
    struct PathPoint *point = &world->path[segment->firstPoint] + entity->step;
    struct CarState *car;

    Entity_MoveTo(world, entity, point->x, point->z);
    entity->step++;
    if (entity->step >= segment->points)
        entity->step -= segment->points;
    car = entity->car;
    car->wheelHeight[0] = entity->y;
    car->wheelHeight[1] = entity->y;
    car->wheelHeight[2] = entity->y;
    car->wheelHeight[3] = entity->y;
}

/* rom:0x12F128 -- an entity's transform from its corners on the ground. */
void Entity_TransformFromCorners(struct World *world, struct Entity *entity)
{
    s32 angle = ANGLE(entity->heading);
    s32 half = 32;  /* matching: held from the top, for the corners and the last arguments */
    struct Vec3 corners[CORNERS];
    u16 sectors[CORNERS];

    entity->ground = GroundRecords_Take();
    if (entity->ground != NO_GROUND)
    {
        GroundRecords_Take();
        corners[0].x = -32;
        corners[1].x = half;
        corners[2].x = -32;
        corners[3].x = half;
        corners[0].z = 85;
        corners[1].z = 85;
        corners[2].z = -42;
        corners[3].z = -42;
        Entity_PutPointsOnGround(world, entity, corners, sectors, CORNERS);
        Car_BuildTransform(world, entity, corners, sectors, CORNERS, world->view,
                           &world->grounds[entity->ground], 0x40, 0x7F);
        if (gViewMode != VIEW_NONE)
        {
            Car_DrawLamps(world, entity, angle, 0x4000 - gGarageAngle, half);
            Car_DrawExhaustFlames(world, entity, angle, 0x4000 - gGarageAngle, half);
        }
    }
    if (gViewMode <= VIEW_INSIDE && entity->number == gPlayerIndex && entity->ground != NO_GROUND)
    {
        s32 scale = -128;   /* matching: a multiply, not a shift */
        struct Transform *ground = &world->grounds[entity->ground];

        gHorizonLine = ground->m[7] * scale >> 14;
    }
}

/* rom:0x12F244 -- the entity's step along its segment, and its car's
 * distance in the lap. */
void Entity_StepAlongSegment(struct World *world, struct Entity *entity)
{
    struct PathSegment *segment = &world->segments[entity->segment];
    s16 *stepPointer = &entity->step;
    s32 step = *stepPointer;
    struct CarState *car = entity->car;
    struct PathPoint *point = &world->path[segment->firstPoint] + step;
    struct PathPoint *next = point + 1;
    struct Point2 line[3];  /* the line's two ends, and the entity's projection on it */
    s32 length;
    s32 covered;

    line[0].x = point->x;
    line[0].z = point->z;
    line[1].x = next->x;
    line[1].z = next->z;
    Segment_NearestPoint(&line[0], &line[1], entity->x >> 8, entity->z >> 8, &line[2]);
    if (!Box_Contains(line[0].x, line[1].x, line[0].z, line[1].z, line[2].x, line[2].z))
    {
        line[0].x = next->x;
        line[0].z = next->z;
        line[1].x = next[1].x;
        line[1].z = next[1].z;
        Segment_NearestPoint(&line[0], &line[1], entity->x >> 8, entity->z >> 8, &line[2]);
        if (!Box_Contains(line[0].x, line[1].x, line[0].z, line[1].z, line[2].x, line[2].z))
        {
            if (step != 0)
            {
                line[0].x = point[-1].x;
                line[0].z = point[-1].z;
                line[1].x = point->x;
                line[1].z = point->z;
                Segment_NearestPoint(&line[0], &line[1], entity->x >> 8, entity->z >> 8, &line[2]);
                if (Box_Contains(line[0].x, line[1].x, line[0].z, line[1].z, line[2].x, line[2].z))
                    (*stepPointer)--;
            }
        }
        else
            (*stepPointer)++;
    }
    {
        s32 dx = line[1].x - line[0].x;
        s32 dz = line[1].z - line[0].z;
        s32 ex;
        s32 ez;

        length = dx * dx + dz * dz;
        ex = line[0].x - line[2].x;
        ez = line[0].z - line[2].z;
        covered = ex * ex + ez * ez;
    }
    car->lapDistance = point->distance
                       + (s32)((s64)(next->distance - point->distance) * covered / length);
}

/* rom:0x12F3C0 -- a racing car's routine by state. */
s32 RacingCar_RunByState(struct World *world, struct Entity *entity)
{
    Sector_RemoveEntity(world, entity);
    switch (entity->state)
    {
    case ENTITY_NEW:
        PlayerCar_SetUp(world, entity);
        break;
    case ENTITY_PLAYER:
        RacingCar_Run(world, entity);
        break;
    case ENTITY_FINISHED:
        RacingCar_Run(world, entity);
        if (gExitCode == 0)
        {
            gExitCode = 1;
            gScreenFade = FADE_OUT;
        }
        if (gLinkMode == LINK_NONE && gExitCode != 0 && gScreenFade == 0)
        {
            gRacePhase = RACE_FINISHED;
            gEndingCar = entity->number;
        }
        break;
    case STATE_PAUSED:
        break;
    }
    Sector_AddEntity(world, entity);
    return 1;
}

/* The squared distance between two entities, in 1/256ths of whole units
 * squared (car_contacts.c). */
static inline s64 Distance2(struct Entity *a, struct Entity *b)
{
    s32 dx = (a->x - b->x) >> 8;
    s32 dz = (a->z - b->z) >> 8;

    return ((s64)dx * dx + (s64)dz * dz) >> 8;
}

/* rom:0x12F460 -- whether b is within 255 of a. */
bool32 Entity_IsNear(struct Entity *a, struct Entity *b)
{
    if (Distance2(b, a) <= NEAR)
        return TRUE;
    return FALSE;
}

/* rom:0x12F4C0 -- gUnusedSixteen (0x030000B0) set to 16 when it is 0. Nothing
 * in the cartridge calls it (scripts/unreferenced_functions.py). */
void UnusedSixteen_SetDefault(void)
{
    if (gUnusedSixteen == 0)
        gUnusedSixteen = 16;
}

/* rom:0x12F4D4 -- the entity's partnerKey handed on, or not. Nothing in the
 * cartridge calls it. */
void Entity_UnusedPassPartner(struct World *world, struct Entity *entity, s32 on)
{
    if (on)
        Entity_PartnerHook(world, entity, on, entity->partnerKey);
    else
        Entity_NoPartnerHook(world);
}

/* rom:0x12F4F8 -- the entity keyed by partnerKey pushed by -32 when it carries
 * flag 0x20; 0 when there is none. */
s32 Entity_PushPartner(struct World *world, struct Entity *entity)
{
    struct Entity *found = Entity_FindNearby(world, entity, entity->partnerKey);

    if (found == NULL)
        return 0;
    if (found->status & STATUS_PUSHED)
    {
        Entity_NoteDamage(world, found, -32);
        Sound_PlayEvent(PUSH_SOUND, 1);
    }
    return 1;
}

/* rom:0x12F538 -- the entity keyed by twice partnerKey pushed by -64 when it
 * carries flag 0x20 and its pendingDamage is 0; 0 when there is none. */
s32 Entity_PushSecondPartner(struct World *world, struct Entity *entity)
{
    struct Entity *found = Entity_FindNearby(world, entity, entity->partnerKey * 2);

    if (found == NULL)
        return 0;
    if (found->status & STATUS_PUSHED)
    {
        if (found->pendingDamage == 0)
            Entity_NoteDamage(world, found, -64);
        Sound_PlayEvent(PUSH_SOUND, 1);
    }
    return 1;
}

/* rom:0x12F588 -- the car's ten part levels cleared. */
void Car_ClearPerformance(struct World *world, struct Entity *entity)
{
    Memory_Fill(entity->car->parts, 0, sizeof(entity->car->parts), BY_BYTES);
}

/* rom:0x12F5A4 -- the car's ten part levels from Performance_SumGroup. */
void Car_LoadPerformance(struct World *world, struct Entity *entity)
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

/* rom:0x12F644 -- the entity's step set to the point of its segment nearest
 * to it. */
void Entity_SnapToSegment(struct World *world, struct Entity *entity)
{
    struct PathSegment *segment = &world->segments[entity->segment];
    s32 count = segment->points - 1;
    struct PathPoint *point = &world->path[segment->firstPoint];
    s32 i = 0;
    s32 nearest = 0;
    s32 best = 0x7FFFFFFF;

    for (; count != 0; point++, i++, count--)
    {
        s32 dx = (point->x - (entity->x >> 8)) >> 4;
        s32 dz = (point->z - (entity->z >> 8)) >> 4;
        s32 distance = dx * dx + dz * dz;

        if (distance < best)
        {
            best = distance;
            nearest = i;
        }
    }
    entity->step = nearest;
}

/* rom:0x12F6C8 to rom:0x12F6DC -- six routines that do nothing. */
s32 ObjectType15_Run(void)
{
    return 1;
}

s32 Entity_UnusedOne1(void)
{
    return 1;
}

s32 Entity_UnusedOne2(void)
{
    return 1;
}

s32 ObjectType18_Run(void)
{
    return 1;
}

s32 ObjectType19_Run(void)
{
    return 1;
}

s32 ObjectType20_Run(void)
{
    return 1;
}

/* rom:0x12F6E0 -- a TYPE_THROWN spawned from source; its index, or
 * 0xFFFF when there is none to take. */
s32 ThrownObject_Spawn(struct World *world, struct Entity *source)
{
    s32 index = Entity_Allocate(world);

    if (index != NO_ENTITY)
    {
        struct Entity *entity = &world->entities[index];
        s32 aim;
        entity->nextDrawn |= NO_ENTITY;
        entity->type = TYPE_THROWN;
        entity->status = STATUS_IN_USE | STATUS_RUN | STATUS_FINDABLE;
        entity->frame = 0;
        entity->next |= NO_ENTITY;
        entity->mesh = 0;
        entity->picture = 0;
        entity->animationTime = 0;
        entity->sourceEntity = source->number;
        entity->sector = source->sector;
        entity->heading = source->heading;
        entity->x = source->x;
        entity->y = source->y - 0x5000;
        entity->z = source->z;
        entity->velocityX = source->velocityX + (Math_Sin(entity->heading >> 8) << 13 >> 14);
        entity->velocityY = source->velocityY;
        entity->velocityZ = source->velocityZ + (Math_Cos(entity->heading >> 8) << 13 >> 14);
        entity->scale = 0x80;
        entity->step = 0x20;
        entity->push = -64;
        entity->car = NULL;
        Sound_PlayEvent(SPAWN_SOUND, 1);
        World_LinkEntity(world, index);
    }
    return index;
}
