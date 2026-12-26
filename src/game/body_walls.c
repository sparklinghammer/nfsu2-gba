/* rom:0x1291C4..0x12938C -- a body against the walls of its node
 * (Body_BounceOffWalls): for each wall point of the node (an edge-less
 * point, 0xFFFF, with bit 12 of its flags), when the body is within 100 of
 * the wall's line ahead of it and near the stretch to the next point
 * (inside it, or within 100 of either end), the body is bounced off the
 * wall (body_math.c's Body_BounceOffNormal, held in place) at its place pushed four
 * times the normal out. Returns TRUE when a wall was met. A thrown traffic
 * vehicle's frame calls it (asm/traffic_run_vehicle.s); its
 * twin for a car is car_wall_push.c's Car_BounceOffWalls. It lies in the car
 * physics' stretch the listing has not split. Readings by the code. */
#include "global.h"
#include "fixed_math.h"
#include "world.h"
#include "track.h"

#define BOUNCE          19          /* in 1/1024ths */

/* body_math.c's Body_BounceOffNormal, held in place: the body bounced off a wall.
 * Its five vectors make the cartridge's 108-byte frame. */
static inline void Bounce(struct Entity *body, const struct Vec3 *point, const struct Vec3 *normal)
{
    /* matching: zeroed and never read; the cartridge stores these zeros into its frame */
    struct Vec3 unusedFirst;
    struct Vec3 velocity;
    struct Vec3 offset;
    struct Vec3 push;
    /* matching: zeroed and never read; the cartridge stores these zeros into its frame */
    struct Vec3 unusedLast;
    s32 along;

    unusedFirst.y = 0;
    velocity.y = 0;
    offset.y = 0;
    push.y = 0;
    unusedLast.x = 0;
    unusedLast.z = 0;
    offset.x = point->x - body->x;
    offset.z = point->z - body->z;
    velocity.x = 0;
    velocity.z = 0;
    velocity.x += body->velocityX;
    velocity.z += body->velocityZ;
    along = ((normal->x * velocity.x) >> 6) + ((normal->z * velocity.z) >> 6);
    if (along < 0)
    {
        s32 bounce = -BOUNCE;
        s32 impulse = (along * bounce) >> 10;

        push.x = (normal->x * impulse) >> 12;
        push.z = (impulse * normal->z) >> 12;
        body->velocityX += push.x;
        body->velocityZ += push.z;
    }
}

/* How far ahead of a wall's line a place is. */
static inline s32 WallDistance(const struct TrackPoint *wall, s32 x, s32 z)
{
    return (wall->normal[0] * (x - wall->x) + wall->normal[1] * (z - wall->z)) >> 12;
}

/* rom:0x1291C4 -- each stretch from the point before (wall) to the next
 * (point), the last point's stretch first. */
bool32 Body_BounceOffWalls(struct World *world, struct Entity *body)
{
    struct Vec3 place;
    struct Vec3 normal;
    struct TrackNode *node = &world->nodes[body->sector];
    struct TrackPoint *point = &world->points[node->first];
    s32 count = node->count;
    struct TrackPoint *wall = point + count - 1;
    bool32 hit = FALSE;
    bool32 far;
    s32 x = body->x >> 8;
    s32 z = body->z >> 8;

    for (; count != 0; wall = point, point++, count--)
    {
        if (wall->edge != NO_EDGE)
        {
            /* matching: the cartridge copies the wall's pointer from ip
             * again after the edge test, so its compiler saw a label there
             * at reload (reload1.c forgets its reload registers at each
             * label). This store, dead because far is set again before it
             * is read, keeps the jump over it, and so that label, until
             * flow.c deletes it after the last jump pass before reload
             * (docs/NFSU2_DECOMPILATION.md, two-hundred-and-forty-first
             * batch; a dead store so proven is allowed, the owner's
             * decision of 2026-11-26). */
            far = TRUE;
            continue;
        }
        if ((wall->flags & WALL) && WallDistance(wall, x, z) <= WALL_REACH)
        {
            s32 dx = x - wall->x;
            s32 dz = z - wall->z;
            s32 px;
            s32 pz;

            far = FALSE;
            px = point->x;
            pz = point->z;
            if (dx * (px - wall->x) + (pz - wall->z) * dz < 0)
            {
                /* behind the wall's start: near it? */
                if (dx * dx + dz * dz > END_REACH)
                    far = TRUE;
            }
            else
            {
                /* past the next point: near it? */
                if ((x - px) * (wall->x - px) + (z - pz) * (wall->z - pz) < 0
                    && (x - px) * (x - px) + (z - pz) * (z - pz) > END_REACH)
                    far = TRUE;
            }
            if (!far)
            {
                normal.x = wall->normal[0];
                normal.y = 0;
                normal.z = wall->normal[1];
                hit = TRUE;
                place.x = body->x + normal.x * 4;
                place.y = body->y;
                place.z = body->z + normal.z * 4;
                Bounce(body, &place, &normal);
            }
        }
    }
    return hit;
}
