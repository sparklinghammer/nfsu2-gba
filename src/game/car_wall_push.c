/* rom:0x1281F8..0x128780 -- a car pushed off the walls' corners near its
 * wheels, then a car bounced off a wall: the rigid-body version of
 * body_math.c's Body_BounceOffNormal, which the car physics' wall tests call
 * (three callers, the first here), and the walls of a car's node tested
 * at a place (Car_BounceOffWalls). */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"
#include "track.h"
#include <string.h>

bool32 Car_BounceAtPoint(struct Entity *entity, const struct Vec3 *point,
                         const struct Vec3 *normal);

#define HARD_PUSH       0x4000      /* above it, contactFlags bit 0 is set */
#define CORNER_REACH    9999        /* squared, in whole units */
#define WHEELS          4
#define BOUNCE_FLOOR    (-25)
#define BOUNCE_CEILING  (-16)

/* Whether a wall point's stretch is a wall: its edge's flags, or its own
 * without an edge. */
static inline u16 IsWall(const struct World *world, const struct TrackPoint *point)
{
    u16 edge = point->edge;

    if (edge != NO_EDGE)
        return world->edges[edge].flags & WALL;
    return point->flags & WALL;
}

/* rom:0x1281F8 -- the car pushed off the walls' corners near it. For the
 * node under each wheel, each node once (the car's own first), the first
 * point bordering the car's node is found; when the stretch before it is
 * a wall, its corner, and when the next point's stretch is, the next
 * point's corner, within 100 of the car pushes the car away from it
 * (Car_BounceAtPoint at four normals out of the car's place). Returns whether
 * the car was bounced. */
bool32 Car_PushOffCorners(struct World *world, struct Entity *entity)
{
    struct Vec3 place;
    struct Vec3 normal;
    u32 seen[5];
    struct CarState *car = entity->car;
    u32 node = entity->sector;
    bool32 hit = FALSE;
    s32 k;

    memset(seen, 0, sizeof(seen));
    seen[0] = node;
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
        wheelNode = &world->nodes[seen[i] = car->wheels[k].node];
        point = &world->points[wheelNode->first];
        for (j = 0; j < wheelNode->count; point++, j++)
        {
            if (point->child == node)
            {
                struct TrackPoint *prev = point - 1;
                struct TrackPoint *next;
                s32 dx, dz, distance;

                if (j == 0)
                    prev += wheelNode->count;
                if (IsWall(world, prev))
                {
                    dx = (entity->x >> 8) - point->x;
                    dz = (entity->z >> 8) - point->z;
                    distance = dx * dx + dz * dz;
                    if (distance <= CORNER_REACH)
                    {
                        distance = Math_SquareRoot(distance);
                        normal.x = (dx << 12) / distance;
                        normal.y = 0;
                        normal.z = (dz << 12) / distance;
                        place.x = entity->x + normal.x * 4;
                        place.y = entity->y;
                        place.z = entity->z + normal.z * 4;
                        hit |= Car_BounceAtPoint(entity, &place, &normal);
                    }
                }
                next = point + 1;
                if (j == wheelNode->count - 1)
                    next -= wheelNode->count;
                if (IsWall(world, next))
                {
                    dx = (entity->x >> 8) - next->x;
                    dz = (entity->z >> 8) - next->z;
                    distance = dx * dx + dz * dz;
                    if (distance <= CORNER_REACH)
                    {
                        distance = Math_SquareRoot(distance);
                        normal.x = (dx << 12) / distance;
                        normal.y = 0;
                        normal.z = (dz << 12) / distance;
                        place.x = entity->x + normal.x * 4;
                        place.y = entity->y;
                        place.z = entity->z + normal.z * 4;
                        hit |= Car_BounceAtPoint(entity, &place, &normal);
                    }
                }
                break;
            }
        }
    }
    return hit;
}

/* rom:0x12845C -- a car bounced off a wall at a point of its body: the
 * point's velocity (the body's velocity plus its turning, through a cross
 * product with a sixteenth of its angular momentum's y), and when it goes
 * into the wall an impulse along the normal, scaled by a factor from -25
 * (a slow hit) to -16 (past 10 m/s), is given to the body's
 * momentum and, crossed with the point's offset, to its angular momentum.
 * The impulse does not look at the mass: in 16ths of the speed met, the factor is what a car of
 * 1,365 kg gets. A heavier one is still going into the wall after a fast hit, and is pushed
 * again in the next frame (scripts/predict_car_shocks.py);
 * the car's flags note the hit (16, and 2 or 4 for a side wall;
 * contactFlags bit 0 for a hard one). Returns whether the car was bounced. */
bool32 Car_BounceAtPoint(struct Entity *entity, const struct Vec3 *point, const struct Vec3 *normal)
{
    struct CarState *car = entity->car;
    struct RigidBody *body = &car->body;
    struct Vec3 turnPart;
    struct Vec3 velocity;
    struct Vec3 offset;
    struct Vec3 push;
    struct Vec3 spin;
    s32 along;

    turnPart.y = 0;
    velocity.y = 0;
    offset.y = 0;
    push.y = 0;
    spin.x = 0;
    spin.z = 0;
    offset.x = point->x - body->position.x;
    offset.z = point->z - body->position.z;
    spin.y = body->angularMomentum.y >> 4;
    Vector_Cross(&offset, &spin, &velocity);
    velocity.x >>= 14;
    velocity.z >>= 14;
    velocity.x += body->velocity.x;
    velocity.z += body->velocity.z;
    along = ((normal->x * velocity.x) >> 6) + ((normal->z * velocity.z) >> 6);
    if (along < 0)
    {
        s32 bounce = -(along * 418 + 0x19D10000) >> 24;
        s32 impulse;
        s32 side;

        if (bounce < BOUNCE_FLOOR)
            bounce = BOUNCE_FLOOR;
        if (bounce > BOUNCE_CEILING)
            bounce = BOUNCE_CEILING;
        impulse = (along * bounce) >> 10;
        push.x = (normal->x * impulse) >> 12;
        push.z = (normal->z * impulse) >> 12;
        if (impulse > HARD_PUSH)
            car->contactFlags |= CONTACT_WALL;
        car->flags |= CAR_AT_WALL;
        side = normal->z;
        if (side < 0)
            side = -side;
        if (side <= 0x7FF)
        {
            if (normal->x > 0)
                car->flags |= CAR_WALL_LEFT;
            else
                car->flags |= CAR_WALL_RIGHT;
        }
        body->momentum.x += push.x;
        body->momentum.z += push.z;
        Vector_Cross(&offset, &push, &turnPart);
        turnPart.x >>= 12;
        turnPart.y >>= 12;
        turnPart.z >>= 12;
        Math_AddVector(&body->angularMomentum, &body->angularMomentum, &turnPart);
        Body_UpdateVelocities(body);
        return TRUE;
    }
    return FALSE;
}

/* How far ahead of a wall's line a place is. */
static inline s32 WallDistance(const struct TrackPoint *wall, s32 x, s32 z)
{
    return (wall->normal[0] * (x - wall->x) + wall->normal[1] * (z - wall->z)) >> 12;
}

/* rom:0x1285B8 -- a car against the walls of its node, at a place (x, z,
 * y): each wall point (bit 12 of its flags, or bit 14 when the place is
 * above its height) within 100 of the place and near the stretch to the
 * next point bounces the car (Car_BounceAtPoint) at its place pushed out by
 * four times the normal; a low wall met is kept at the car's wall.
 * Returns whether a wall bounced the car. The far end's test is written
 * out in place: computed through locals, its second difference would come
 * before the first product and the registers would not be the
 * cartridge's (scripts/replay_global_alloc.py). */
bool32 Car_BounceOffWalls(struct World *world, struct Entity *entity, s32 x, s32 z, s32 y)
{
    struct Vec3 place;
    struct Vec3 normal;
    struct CarState *car = entity->car;
    struct TrackNode *node = &world->nodes[entity->sector];
    struct TrackPoint *point = &world->points[node->first];
    s32 count = node->count;
    struct TrackPoint *wall = point + count - 1;
    bool32 hit = FALSE;

    car->wall = NULL;
    for (; count != 0; count--)
    {
        s32 height = wall->wallHeight;
        u32 flags;

        if (wall->edge != NO_EDGE)
        {
            flags = world->edges[wall->edge].flags;
            height += world->edges[wall->edge].wallHeight;
        }
        else
            flags = wall->flags;
        if ((flags & WALL_LOW) && y > height)
            flags |= WALL;
        if ((flags & WALL) && WallDistance(wall, x, z) <= WALL_REACH)
        {
            s32 dx = x - wall->x;
            s32 dz = z - wall->z;
            bool32 far = FALSE;
            s32 px = point->x;
            s32 pz = point->z;

            if (dx * (px - wall->x) + (pz - wall->z) * dz < 0)
            {
                if (dx * dx + dz * dz > END_REACH)
                    far = TRUE;
            }
            else
            {
                if ((x - px) * (wall->x - px) + (z - pz) * (wall->z - pz) < 0
                    && (x - px) * (x - px) + (z - pz) * (z - pz) > END_REACH)
                    far = TRUE;
            }
            if (!far)
            {
                if (flags & WALL_LOW)
                    car->wall = wall;
                normal.x = wall->normal[0];
                normal.y = 0;
                normal.z = wall->normal[1];
                place.x = entity->x + normal.x * 4;
                place.y = entity->y;
                place.z = entity->z + normal.z * 4;
                hit |= Car_BounceAtPoint(entity, &place, &normal);
            }
        }
        wall = point;
        point++;
    }
    return hit;
}
