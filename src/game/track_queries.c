/* rom:0x13316C..0x1333D8 -- small questions put to the track: the walls of
 * a sector, the node its ground is read from, its ground's normal, an
 * entity taken out of or put back into its sector's list, and directions.
 *
 * Sector_PushOutOfWalls tests (x, z) against each wall of a sector (the sides of its
 * node whose edge's flags, or whose point's own flags, has WALL set) with the wall
 * test Wall_PushOut (track_ground.c), within 10000 squared: without a velocity it
 * answers 1 for the first wall met; with one, every wall met pushes the velocity out
 * along the wall test's way out (gWallWayOut, 0x03006508, 4096 long) by 200 less its
 * depth (gWallDepth, 0x03006510), in 1/64ths, and the answer is 1 when any was met. It
 * is Sector_FindSideMet (track_walls.c) given a sector instead of an entity, with a
 * push instead of a bounce. Sector_GetGroundNode and Sector_GetGroundNormal are the
 * node a sector's ground is read from (track_ground.c reads it the same way, inline)
 * and the ground's normal (the plane's normal, or the node's normal without a plane).
 * Sector_RemoveEntity and Sector_AddEntity take an entity out of its sector's list and
 * put it back (entities.c), by its number.
 *
 * Five routines hidden in the alignment after Sector_AddEntity read angles of
 * a full turn of 0x4000 as directions: an eighth of a turn (0 to 7, the
 * nearest, counted from a sixteenth of a turn back) and a sixteenth of a turn
 * (0 to 15, likewise from a 32nd back), each turned by a row of a table
 * (sEighthRows, 0x0878E66C, 8 rows of 8; sSixteenthRows (0x0878E6AC), 16 rows
 * of 16) that holds (row + direction) mod 8 or 16, and the eighth a way (x,
 * z) points to by its signs alone. Angle_GetCosSinPair writes cos + sin and
 * cos - sin of the angle turned back (a diagonal of the turn, in 1/16384ths).
 * Nothing in the cartridge calls the
 * hidden routines. */
#include "global.h"
#include "world.h"
#include "track.h"
#include "fixed_math.h"

#define REACH           10000
#define PUSH_DEPTH      200
#define HALF_EIGHTH     0x400
#define HALF_SIXTEENTH  0x1FF
#define EIGHTHS         8
#define SIXTEENTHS      16

/* rom:0x13316C -- 1 when (x, z) meets a wall of the sector, the velocity
 * pushed out of every wall met when it is given; 0 otherwise. The two
 * heights (the bottom and the top of the mover) are not read. */
s32 Sector_PushOutOfWalls(struct World *world, u32 sector, s32 x, s32 z, s32 bottom, s32 top,
                  struct Point2 *out, struct Point2 *velocity)
{
    struct TrackNode *node = &world->nodes[sector];
    struct TrackPoint *point = &world->points[node->first];
    s32 count = node->count;
    struct TrackPoint *before = point + count - 1;
    s32 hit = 0;

    for (; count != 0; before = point, point++, count--)
    {
        u16 wall;

        if (before->edge != NO_EDGE)
            wall = world->edges[before->edge].flags & WALL;
        else
            wall = before->flags & WALL;
        if (wall)
        {
            if (velocity == NULL)
            {
                if (Wall_PushOut(before, point, x, z, out, REACH))
                    return 1;
            }
            else if (Wall_PushOut(before, point, x, z, out, REACH))
            {
                s32 push = PUSH_DEPTH - gWallDepth;

                velocity->x -= gWallWayOut.x * push >> 6;
                velocity->z -= gWallWayOut.z * push >> 6;
                hit = 1;
            }
        }
    }
    if (hit)
        return 1;
    return 0;
}

/* rom:0x13327C -- the node a sector's ground is read from: the one standing
 * for it (inner) when its floor is 0 and NODE_OWN_GROUND is clear. */
struct TrackNode *Sector_GetGroundNode(struct World *world, u32 sector)
{
    struct TrackNode *node = &world->nodes[sector];

    if (node->floor == 0 && !(node->flags & NODE_OWN_GROUND) && node->inner != NO_NODE)
        return &world->nodes[node->inner];
    return node;
}

/* rom:0x1332B0 -- a sector's ground normal: its plane's, or its node's own. */
s16 *Sector_GetGroundNormal(struct World *world, u32 sector)
{
    struct TrackNode *node = &world->nodes[sector];

    if (node->plane != NO_PLANE)
        return world->planes[node->plane].normal;
    return node->normal;
}

/* rom:0x1332E0 -- a routine that does nothing: 0. */
s32 Track_UnusedZero(void)
{
    return 0;
}

/* rom:0x1332E4 -- an entity taken out of its sector's list. */
void Sector_RemoveEntity(struct World *world, struct Entity *entity)
{
    World_UnlinkEntity(world, entity->number);
}

/* rom:0x1332F0 -- an entity put back at the head of its sector's list. */
void Sector_AddEntity(struct World *world, struct Entity *entity)
{
    World_LinkEntity(world, entity->number);
}

/* rom:0x1332FC -- the eighth of a turn nearest the angle, turned by row. */
u8 Angle_ToEighthTurnedBy(u32 angle, s32 row)
{
    return sEighthRows[(((angle + HALF_EIGHTH) & ANGLE_MASK) >> 11) + row * EIGHTHS];
}

/* rom:0x13331C -- the eighth of a turn nearest the angle. */
u32 Angle_ToEighth(u32 angle)
{
    return ((angle + HALF_EIGHTH) & ANGLE_MASK) >> 11;
}

/* rom:0x133330 -- the eighth of a turn a way points to, by its signs: 0
 * straight down z (and for no way at all), then a turn at a time through
 * 4, straight up z. */
s32 Angle_GetWayEighth(s32 x, s32 z)
{
    if (z < 0)
    {
        if (x < 0)
            return 1;
        if (x > 0)
            return 7;
        return 0;
    }
    if (z > 0)
    {
        if (x < 0)
            return 3;
        if (x > 0)
            return 5;
        return 4;
    }
    if (x < 0)
        return 2;
    if (x > 0)
        return 6;
    return 0;
}

/* rom:0x133370 -- the sixteenth of a turn nearest the angle. */
u32 Angle_ToSixteenth(u32 angle)
{
    return ((angle + HALF_SIXTEENTH) & ANGLE_MASK) >> 10;
}

/* rom:0x133384 -- the sixteenth of a turn nearest the angle, turned by row. */
u8 Angle_ToSixteenthTurnedBy(u32 angle, s32 row)
{
    return sSixteenthRows[(((angle + HALF_SIXTEENTH) & ANGLE_MASK) >> 10) + row * SIXTEENTHS];
}

/* rom:0x1333A8 -- cos + sin and cos - sin of the angle turned back.
 * matching: the second is written with the sine first, which the
 * cartridge calls first. */
void Angle_GetCosSinPair(s32 *out, s32 angle)
{
    angle = -angle;
    out[0] = Math_Cos(angle) + Math_Sin(angle);
    out[1] = -Math_Sin(angle) + Math_Cos(angle);
}
