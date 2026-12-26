/* rom:0x12A424..0x12A568 -- the wall ahead of a car. The car's frame
 * (Car_RunPhysics, car_frame.c) keeps the answer in
 * the car's wall and pushes the body along the wall's normal.
 *
 * The place 3 units ahead of the car (its place plus three times the third
 * row of its body's orientation, in whole units) is tested against the
 * walls of the nodes under its four wheels, each node once: the first wall
 * point of a wheel's node that borders the car's own node (child) is
 * answered when its flags (its edge's, or its own) have bit 14 and the
 * place is within 100 of the wall's line ahead of it; a bordering point
 * without them ends that node's search. Bit 14 is WALL_LOW (track.h): a
 * wall only above its height. Readings by the code.
 *
 * The twin of car_wall_push.c's Car_PushOffCorners, which walks the same nodes
 * with the same five-word list. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"
#include "track.h"
#include <string.h>

#define WHEELS          4

/* How far ahead of a wall's line a place is. */
static inline s32 WallDistance(const struct TrackPoint *wall, s32 x, s32 z)
{
    return (wall->normal[0] * (x - wall->x) + wall->normal[1] * (z - wall->z)) >> 12;
}

/* Whether a wall point's flags (its edge's, or its own without an edge)
 * have bit 14; a u16, which the cartridge's truncated AND shows. */
static inline u16 IsWall(const struct World *world, const struct TrackPoint *point)
{
    if (point->edge != NO_EDGE)
        return world->edges[point->edge].flags & WALL_LOW;
    return point->flags & WALL_LOW;
}

/* rom:0x12A424 -- the first wall ahead of the car within 100 of the place
 * three units ahead, among the nodes under its wheels; NULL when none. */
struct TrackPoint *Car_FindWallAhead(struct World *world, struct Entity *entity)
{
    struct CarState *car = entity->car;
    struct RigidBody *body = &car->body;
    u32 node = entity->sector;
    /* matching: unused. The cartridge's frame keeps 24 bytes below the
     * list that nothing reads or writes; the twin Car_PushOffCorners
     * (car_wall_push.c) declares these two before the same list and uses
     * them, and with them this function is identical. */
    struct Vec3 place;
    struct Vec3 normal;
    u32 seen[5];
    s32 x, z;
    s32 k;

    memset(seen, 0, sizeof(seen));
    seen[0] = node;
    x = (entity->x + 3 * body->orientation[6]) >> 8;
    z = (entity->z + 3 * body->orientation[8]) >> 8;
    for (k = 0; k < WHEELS; k++)
    {
        s32 i = 0;
        struct TrackNode *wheelNode;
        struct TrackPoint *point;
        s32 j;

        while (seen[i] != 0 && car->wheels[k].node != seen[i])
            i++;
        if (seen[i] != 0)
            continue;
        /* matching: the node stored and indexed in one expression (agbcc
         * then computes the store's address first, as the cartridge does). */
        wheelNode = &world->nodes[seen[i] = car->wheels[k].node];
        point = &world->points[wheelNode->first];
        for (j = 0; j < wheelNode->count; point++, j++)
        {
            if (point->child == node)
            {
                if (IsWall(world, point) && WallDistance(point, x, z) <= WALL_REACH)
                    return point;
                break;
            }
        }
    }
    return NULL;
}
