/* rom:0x105770..0x105BAC -- the player's car steered between a drag race's lanes.
 *
 * asm/player_car_drive.s is the only caller, with the buttons: in a drag left and right change
 * lane, and the car does not turn. The file's name dates from a first reading; the opponents'
 * lanes are track_walls.c's and Car_DriveToAim's.
 *
 * The sixteen lane positions of sLanePositions (0x0878707C), against the
 * car's offset across the path, give the lane it is nearest when it has to
 * find one; left and right (bits 5 and 4 of the buttons) move it one lane either
 * way; the car's distance to its lane, from the lanes Car_FindLanes worked
 * out at the start (gLanePositions, 0x030060F0, with the lane base and side
 * it chose), gives a push of three quarters of 4096 times the side across,
 * the momentum slowed in the lane, and the turn towards the heading
 * gAheadHeading (0x0300613C) is added to the body's angular momentum about
 * its height. Readings by the code. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"

#define LANES           16
#define KEY_LEFT        0x20
#define KEY_RIGHT       0x10
#define IN_LANE         128
#define PUSH_BACK       0x6400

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

/* The lane nearest to the car's offset across the path. */
static inline s32 NearestLane(struct World *world, struct Entity *entity)
{
    s32 offset = SideOffset(world, entity);
    s32 nearest = 0;
    s32 best = 0x7FFFFFFF;
    s32 i;

    for (i = 0; i < LANES; i++)
    {
        s32 distance = sLanePositions[i] - offset;

        if (distance < 0)
            distance = offset - sLanePositions[i];
        if (distance < best)
        {
            nearest = i;
            best = distance;
        }
    }
    return nearest;
}

/* rom:0x105770 -- the car steered to its lane for the frame; returns the
 * push back the driver feels (0 or +-0x6400). */
s32 Car_SteerToLane(struct World *world, struct Entity *entity, struct CarState *car, u32 keys)
{
    s32 result = 0;
    s32 push = gSideLaneStep * 3 << 10;
    struct RigidBody *body = &car->body;
    s32 *across = &body->velocity.x;
    s32 *momentum = &body->momentum.x;
    s32 *position = &body->position.x;
    s32 distance;

    if (gFramesInAir)
    {
        car->targetLane = NearestLane(world, entity);
        return 0;
    }
    if (car->flags & CAR_FIND_LANE)
    {
        if (ABS(across[gLaneBase]) <= 0x7FF)
        {
            car->targetLane = NearestLane(world, entity);
            car->flags &= ~CAR_FIND_LANE;
        }
    }
    if (car->flags & CAR_TOUCHED)
        car->flags |= CAR_FIND_LANE;
    /* matching: ABS reads the value twice, as the cartridge does */
    if (ABS(across[gOtherLaneBase]) <= 0x7FFF)
        push = push * ABS(across[gOtherLaneBase]) >> 15;
    if (car->flags & (CAR_WALL_LEFT | CAR_WALL_RIGHT))
    {
        body->momentum.x -= body->momentum.x >> 2;
        body->momentum.z -= body->momentum.z >> 2;
        if (car->flags & CAR_WALL_LEFT)
            car->targetLane += gSideLaneStep;
        if (car->flags & CAR_WALL_RIGHT)
            car->targetLane -= gSideLaneStep;
    }
    distance = gSideLaneStep * (position[gLaneBase] >> 8) - gLanePositions[car->targetLane];
    if (ABS(distance) < IN_LANE)
        car->laneReached = car->targetLane;
    if (keys & KEY_LEFT)
    {
        if (car->targetLane >= car->laneReached && car->targetLane != 0)
            car->targetLane--;
    }
    else if (keys & KEY_RIGHT)
    {
        if (car->targetLane <= car->laneReached && car->targetLane < LANES - 1)
            car->targetLane++;
    }
    distance = gSideLaneStep * (position[gLaneBase] >> 8) - gLanePositions[car->targetLane];
    if (distance > IN_LANE)
    {
        if (car->steering > 0)
            car->steering = 0;
        if (car->steering > -0x800)
            result = -PUSH_BACK;
        momentum[gLaneBase] -= push;
        car->body.momentum.x -= car->body.momentum.x >> 7;
        car->body.momentum.z -= car->body.momentum.z >> 7;
    }
    else if (distance < -IN_LANE)
    {
        if (car->steering < 0)
            car->steering = 0;
        if (car->steering < 0x800)
            result = PUSH_BACK;
        momentum[gLaneBase] += push;
        car->body.momentum.x -= car->body.momentum.x >> 7;
        car->body.momentum.z -= car->body.momentum.z >> 7;
    }
    else
    {
        car->steering = 0;
        momentum[gLaneBase] -= momentum[gLaneBase] >> 2;
    }
    /* matching: the turn reuses distance; a variable of its own takes r3 */
    distance = car->heading - gAheadHeading;
    if (distance < -HALF_TURN)
        distance += FULL_TURN;
    if (distance > HALF_TURN)
        distance -= FULL_TURN;
    if (distance != 0)
    {
        distance <<= 2;
        if (distance == 0)
            distance = 1;
        car->body.angularMomentum.y += distance;
    }
    return result;
}
