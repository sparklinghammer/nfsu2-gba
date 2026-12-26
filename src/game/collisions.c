/* rom:0x0FF170..0x0FF384 -- a velocity bounced off a wall, and the
 * walls of a sector walked. Only the camera calls it (camera_place_view.s);
 * the cars have Car_BounceOffWalls.
 *
 * Sector_BounceOffWalls, after it, walks the walls of the point's sector (the
 * world's points at points, its sectors at nodes; track_platforms.c) and
 * hands each wall it hits to the function here. The velocity is two words,
 * x and z; the wall's normal a vector of which x and z are read. Readings
 * by the code. */
#include "global.h"
#include "fixed_math.h"
#include "world.h"
#include "race.h"
#include "track.h"

#define BOUNCE_FLOOR    (-25)
#define BOUNCE_CEILING  (-16)
#define BOUNCE_USED     (-18)       /* the strength used, whatever the clamp gave */

/* rom:0x0FF170 -- velocity bounced off a wall of normal `normal`: when it
 * runs into the wall (a negative dot product, in 64ths), the part along the
 * normal is pushed back by 18/1024 of it; 1 when bounced, else 0. Three
 * vectors are set up and never read, and a bounce strength is worked out,
 * clamped to -25..-16 and then replaced by -18: the cartridge keeps the
 * clamp's code, which only a clamp written and overridden reproduces. */
bool32 Wall_BounceVelocity(const struct Vec3 *point, const struct Vec3 *normal, s32 *velocity)
{
    struct Vec3 unused;
    struct Vec3 move;
    struct Vec3 wall;
    struct Vec3 push;
    struct Vec3 spare;
    s32 dot;
    s32 bounce;
    s32 scale;

    unused.y = 0;
    move.y = 0;
    wall.y = 0;
    push.y = 0;
    spare.x = 0;
    spare.z = 0;
    wall.x = point->x;
    wall.z = point->z;
    move.x = velocity[0];
    move.z = velocity[1];
    dot = (normal->x * move.x >> 6) + (normal->z * move.z >> 6);
    if (dot < 0)
    {
        bounce = -(dot * 418 + 0x19D10000) >> 24;
        if (bounce < BOUNCE_FLOOR)
            bounce = BOUNCE_FLOOR;
        if (bounce > BOUNCE_CEILING)
            bounce = BOUNCE_CEILING;
        bounce = BOUNCE_USED;       /* matching: the clamp above is left in, and overridden */
        scale = bounce * dot >> 10;
        push.x = normal->x * scale >> 12;
        push.z = scale * normal->z >> 12;
        velocity[0] += push.x;
        velocity[1] += push.z;
        return TRUE;
    }
    return FALSE;
}

/* rom:0x0FF208 -- a car at (x, z) and height bounced off the walls of its
 * sector (gCameraSector, 0x030057C4). Each side of the sector, from the point
 * before to the point, is a wall when its flags (its edge's, or the point's
 * own) have bit 12 set, or bit 14 and the car is above the wall's height. A
 * wall bounces the velocity (Wall_BounceVelocity) when the car is less than
 * 100 in front of it and within the wall's length, or less than 100 from one
 * of its ends. Answers whether any wall bounced it. matching: the point's x
 * and z read into locals before the ends' tests; the differences written
 * inline, so that agbcc shares them; the edge read as
 * world->edges[before->edge] twice; the scaled vector declared before the
 * normal; and both end tests' second products written point minus end first,
 * (z - endZ) * (before->z - endZ). The other order computes before->z - endZ
 * first and keeps it live while z, a stack parameter, is reloaded: reload has
 * to spill r5, which then joins its turn of registers, and every later reload
 * moves. */
bool32 Sector_BounceOffWalls(struct World *world, s32 x, s32 z, s32 height, s32 *velocity)
{
    struct TrackNode *node = &world->nodes[gCameraSector];
    struct TrackPoint *point = &world->points[node->first];
    s32 count = node->count;
    struct TrackPoint *before = point + count - 1;
    bool32 bounced = FALSE;

    for (; count != 0; before = point, point++, count--)
    {
        s32 top = before->wallHeight;
        u32 flags;
        struct Vec3 scaled;
        struct Vec3 normal;

        if (before->edge != NO_EDGE)
        {
            flags = world->edges[before->edge].flags;
            top += world->edges[before->edge].wallHeight;
        }
        else
            flags = before->flags;
        if ((flags & WALL_LOW) && height > top)
            flags |= WALL;
        if (flags & WALL)
        {
            if ((before->normal[0] * (x - before->x)
                 + before->normal[1] * (z - before->z)) >> 12 <= WALL_REACH)
            {
                bool32 past = FALSE;
                s32 endX = point->x;
                s32 endZ = point->z;

                if ((x - before->x) * (endX - before->x) + (endZ - before->z) * (z - before->z) < 0)
                {
                    if ((x - before->x) * (x - before->x) + (z - before->z) * (z - before->z)
                        > END_REACH)
                        past = TRUE;
                }
                else if ((x - endX) * (before->x - endX) + (z - endZ) * (before->z - endZ) < 0)
                {
                    if ((x - endX) * (x - endX) + (z - endZ) * (z - endZ) > END_REACH)
                        past = TRUE;
                }
                if (!past)
                {
                    normal.x = before->normal[0];
                    normal.y = 0;
                    normal.z = before->normal[1];
                    scaled.x = normal.x << 2;
                    scaled.z = normal.z << 2;
                    bounced |= Wall_BounceVelocity(&scaled, &normal, velocity);
                }
            }
        }
    }
    return bounced;
}
