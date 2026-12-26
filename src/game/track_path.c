/* rom:0x107694..0x10793C -- a car measured against the track's path, and
 * the nearest of two lists of values.
 *
 * The world keeps the track's path as segments (the world's segments, 8 bytes:
 * the index of their first point at firstPoint) and points (the world's path, 24
 * bytes: x and z, and a direction at direction). A car entity knows its
 * segment and its point in that segment (point); its position is
 * at x and z in 1/256ths, its heading at heading (race_cars.c).
 * Angles turn in 0x4000 steps. Readings by the code. The game calls
 * Path_GetSideOffset, Path_GetLane and Lanes_NearestMasked. Nothing calls
 * Path_GetDirection, Path_GetFacing, Car_IsNearAhead or Lanes_Nearest, but the
 * opponents' driver has its own inlined copies of Path_GetLane and
 * Car_IsNearAhead (ai_driver.c). */
#include "global.h"
#include "world.h"
#include "track.h"
#include "cars.h"
#include "iwram_routines.h"
#include "fixed_math.h"

s32 Iwram_Call2(u32 routine, s32 a, s32 b);     /* an IWRAM routine called by its index */

#define NEAR            0x17F       /* in whole units */
#define AHEAD           0x665       /* about 36 degrees */
/* The car's point of the path. */
static inline struct PathPoint *CarPoint(struct World *world, struct Entity *car)
{
    struct PathSegment *segment = &world->segments[car->segment];

    return &world->path[segment->firstPoint] + car->point;
}

/* How far the car stands across the path at its point, in whole units:
 * its offset from the point turned by the point's direction; 0 for a
 * world without a path. */
static inline s32 SideOffset(struct World *world, struct Entity *car)
{
    struct PathSegment *segment = world->segments;
    struct PathPoint *point = world->path;
    s32 dx;
    s32 dz;
    s32 cosine;

    if (segment == NULL)
        return 0;
    segment += car->segment;
    point += segment->firstPoint + car->point;
    dx = (car->x >> 8) - point->x;
    dz = (car->z >> 8) - point->z;
    cosine = Math_Cos(point->direction - QUARTER_TURN);
    return (dx * cosine + dz * Math_Sin(point->direction - QUARTER_TURN)) / 0x4000;
}

/* rom:0x107694 -- the path's direction at the car's point, as a heading. */
s32 Path_GetDirection(struct World *world, struct Entity *car)
{
    struct PathPoint *point = CarPoint(world, car);
    s32 angle = -point->direction + QUARTER_TURN;

    if (angle < 0)
        angle += FULL_TURN;
    return angle & ANGLE_MASK;
}

/* rom:0x1076DC -- the car's offset across the path: SideOffset written
 * out. matching: inlined, the same lines keep the angle's constant in a
 * register of its own only when written in the function itself. */
s32 Path_GetSideOffset(struct World *world, struct Entity *car)
{
    struct PathSegment *segment = world->segments;
    struct PathPoint *point = world->path;
    s32 dx;
    s32 dz;
    s32 cosine;

    if (segment == NULL)
        return 0;
    segment += car->segment;
    point += segment->firstPoint + car->point;
    dx = (car->x >> 8) - point->x;
    dz = (car->z >> 8) - point->z;
    {
        s32 sine;

        cosine = Math_Cos(point->direction - QUARTER_TURN);
        sine = Math_Sin(point->direction - QUARTER_TURN);
        return (dx * cosine + dz * sine) / 0x4000;
    }
}

/* rom:0x107758 -- -1 when the car faces more than 60 degrees away from
 * the path's direction, else 1. */
s32 Path_GetFacing(struct World *world, struct Entity *car)
{
    struct PathPoint *point = CarPoint(world, car);
    s32 direction = -point->direction;
    s32 heading = (car->heading >> 8) - QUARTER_TURN;
    s32 turn = (direction - heading) & ANGLE_MASK;

    if (turn > 0xAA9)
    {
        if (turn <= 0x3556)
            return -1;
    }
    return 1;
}

/* rom:0x1077C0 -- the car's lane: its offset across the path in 256ths,
 * rounded, plus 2. */
s32 Path_GetLane(struct World *world, struct Entity *car)
{
    return (SideOffset(world, car) + 0x80) / 0x100 + 2;
}

/* rom:0x107848 -- whether other stands within 0x17F units of car on both
 * axes and within about 36 degrees of car's heading. Written as
 * ai_driver.c's inlined copy must be (tests nested, one FALSE at the end);
 * early returns give this routine the same bytes. */
bool32 Car_IsNearAhead(struct Entity *other, struct Entity *car)
{
    s32 dx = (other->x - car->x) >> 8;
    s32 dz = (other->z - car->z) >> 8;
    s32 turn;

    if ((dx < 0 ? -dx : dx) <= NEAR && (dz < 0 ? -dz : dz) <= NEAR)
    {
        turn = Angle_ShortestTurn(Iwram_Call2(ANGLE_ROUTINE, dz, -dx) - QUARTER_TURN,
                                  car->heading >> 8);
        if ((turn < 0 ? -turn : turn) <= AHEAD)
            return TRUE;
    }
    return FALSE;
}

/* rom:0x1078C0 -- the index of the value of sLaneCentres (0x0878706C) nearest
 * to value, among the four whose bit is set in mask. */
s32 Lanes_NearestMasked(s32 value, s32 mask)
{
    s32 nearest = 0;
    s32 best = 0x7FFFFFFF;
    s32 i;

    for (i = 0; i <= 3; i++)
    {
        if ((mask >> i) & 1)
        {
            s32 distance = sLaneCentres[i] - value;

            if (distance < 0)
                distance = value - sLaneCentres[i];
            if (distance < best)
            {
                nearest = i;
                best = distance;
            }
        }
    }
    return nearest;
}

/* rom:0x107908 -- the index of the value of sLanePositions (0x0878707C)
 * nearest to value, among sixteen. */
s32 Lanes_Nearest(s32 value)
{
    s32 nearest = 0;
    s32 best = 0x7FFFFFFF;
    s32 i;

    for (i = 0; i <= 15; i++)
    {
        s32 distance = sLanePositions[i] - value;

        if (distance < 0)
            distance = value - sLanePositions[i];
        if (distance < best)
        {
            nearest = i;
            best = distance;
        }
    }
    return nearest;
}
