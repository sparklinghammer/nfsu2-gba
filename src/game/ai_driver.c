/* rom:0x1045D0..0x1047F4 -- an opponent's driving checked against the
 * car followed (Car_DriveToAim, asm/car_drive_to_aim.s, passes
 * its drive force through it).
 *
 * The force is kept unless the car followed stands near and ahead of the
 * opponent (BLOCKED) or, in a drag race, any car after the player's does
 * (CROWDED); on the way, when the player is from 0.6 m behind to 9.6 m ahead (a gap
 * of -49..767), the driver notes whether the player is in its lane. Nothing happens before the race
 * counter passes 50. The lane and the near-and-ahead test are
 * track_path.c's Path_GetLane and Car_IsNearAhead, inlined.
 *
 * Four things of the source show in the code (docs/NFSU2_DECOMPILATION.md,
 * the two-hundred-and-ninety-first batch): the counter's test wraps the
 * whole body, so that no label stands between the two reloads of the world
 * and the second inherits the first's register; the lane is kept in a
 * variable and compared with the driver's; the lane flag is a bit field
 * (its OR takes the loaded byte first and the constant second); the
 * inlined near-and-ahead test has its tests nested. */
#include "global.h"
#include "world.h"
#include "car_state.h"
#include "race.h"
#include "iwram_routines.h"

s32 Iwram_Call2(u32 routine, s32 a, s32 b);     /* an IWRAM routine called by its index */

#define NEAR            0x17F       /* in whole units */
#define AHEAD           0x665       /* about 36 degrees */
#define BLOCKED         (-0x100000)     /* the answer when the car followed is ahead */
#define CROWDED         (-0x40000)      /* the answer when another car is ahead */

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

/* track_path.c's Path_GetLane, inlined: the car's lane. */
static inline s32 Lane(struct World *world, struct Entity *car)
{
    return (SideOffset(world, car) + 0x80) / 0x100 + 2;
}

/* track_path.c's Car_IsNearAhead, inlined: whether other stands near car and
 * ahead of its heading. Written with the tests nested and one FALSE at the
 * end: inlined, the early returns would jump past the answer's 0 (jump.c
 * threads them to the caller's test), where the cartridge's join it. */
static inline bool32 IsAhead(struct Entity *other, struct Entity *car)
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

/* rom:0x1045D0 -- a driver's answer for car: value, unless the car
 * followed stands near and ahead of it (BLOCKED) or, in a drag,
 * any car after the player's does (CROWDED). gap is the player's distance in the lap less the
 * car's: when it is within -49..767 the driver notes whether the car followed is in its
 * lane. Nothing before the race counter passes 50. */
s32 Opponent_CheckCarsAhead(struct World *world, s32 unused, struct Entity *car,
                            struct CarState *driver, s32 value, s32 gap)
{
    struct Entity *followed = &world->entities[gViewTarget];

    if (gFramesSinceRaceStart > 50)
    {
        if ((u32)(gap + 49) <= 816)
        {
            s32 lane = Lane(world, followed);

            if (driver->lane == lane)
                LAP_FLAGS(driver)->sameLane = TRUE;
        }
        if (IsAhead(followed, car))
            return BLOCKED;
        if (Race_IsDrag())
        {
            s32 count = gOpponentCount;
            struct Entity *other = &world->entities[gPlayerIndex] + 1;

            while (count-- != 0)
            {
                if (car->number != other->number && IsAhead(other, car))
                    return CROWDED;
                other++;
            }
        }
    }
    return value;
}
