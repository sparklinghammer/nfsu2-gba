/* rom:0x10559C..0x105770 -- the lanes of the player's car in a drag, worked out once.
 *
 * player_car.c calls it when the car is set up, and nothing else does.
 *
 * The car's heading is taken from its body's third row, which points ahead (the state's
 * body.orientation[6] and [8], through the angle routine Math_ArcTangent) into gAheadHeading
 * (0x0300613C). When it runs along an axis (within 255 of 0 or of a half
 * turn) the lane base is the body's first axis (gLaneBase (0x0300615C) 0, the
 * other 2), otherwise its third; the side the lanes count from
 * (gSideLaneStep, 0x03006160) is -1 within 255 of three quarters or a half
 * turn, else 1. The sixteen lane positions of sLanePositions (0x0878707C),
 * moved by the side times the body's position on that axis and by the car's
 * offset across the track's path (track_path.c's SideOffset, inlined), go to
 * gLanePositions (0x030060F0), which ai_steer.c steers by; the lane's entry
 * of sLaneValues (0x087870BC) goes to laneReached and targetLane. Readings by the code. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"

#define THREE_QUARTERS  0x3000
#define NEAR_AXIS       255
#define LANES           16

/* track_path.c's SideOffset: the car's offset across the path. */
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

/* rom:0x10559C -- the car's lanes for the frame: the heading, the lane
 * base and side it gives, the sixteen lanes' positions relative to the
 * car, and the lane's value into laneReached and targetLane.
 * matching: the body's position on the axis is read as
 * *(position + axis), so the scaled axis is added to the state and the
 * field's offset after it, again at each pass, as the cartridge does;
 * position[axis] adds the offset to the state first and loop.c takes
 * that sum out of the loop. The table's address is taken before the
 * lane's. */
void Car_FindLanes(struct World *world, struct Entity *entity)
{
    struct CarState *car = entity->car;
    const s32 *values;
    s16 *lane;
    s32 offset;
    s32 i;

    gAheadHeading = Math_ArcTangent(car->body.orientation[6] >> 4, car->body.orientation[8] >> 4);
    if (ABS(gAheadHeading) <= NEAR_AXIS || ABS(gAheadHeading - HALF_TURN) <= NEAR_AXIS)
    {
        gLaneBase = 0;
        gOtherLaneBase = 2;
    }
    else
    {
        gLaneBase = 2;
        gOtherLaneBase = 0;
    }
    if (ABS(gAheadHeading - THREE_QUARTERS) <= NEAR_AXIS
        || ABS(gAheadHeading - HALF_TURN) <= NEAR_AXIS)
        gSideLaneStep = -1;
    else
        gSideLaneStep = 1;
    offset = SideOffset(world, entity);
    values = sLaneValues;
    lane = &car->lane;
    for (i = 0; i < LANES; i++)
        gLanePositions[i] = sLanePositions[i]
                          + gSideLaneStep * (*(&car->body.position.x + gLaneBase) >> 8) - offset;
    car->laneReached = values[*lane];
    car->targetLane = car->laneReached;
}
