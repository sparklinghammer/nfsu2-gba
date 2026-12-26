/* rom:0x12FE80..0x130434 -- the ground of the track: a quad's normal, the ground's
 * height under a place, and a place pushed off a wall.
 *
 * Quad_GetNormal works out, in doubles (libgcc's dp-bit routines), the normal of a
 * four-point face: the cross product of the edges from its first point to the second
 * and to the fourth (x, height at floor, z), scaled to 4096 over its length (an integer
 * square root, Math_SquareRoot, taken as unsigned; 1 for a length of 0), written as
 * three s16. Ground_GetHeight gives the ground's height (in 256ths) at (x, z) on a
 * sector: the sector's node (the world's nodes, 48 bytes) stands for another (inner)
 * when its floor is 0 and NODE_OWN_GROUND is clear; the height is its first point's
 * floor plus the node's height (plus, on a plane of the world's planes, the plane's
 * floor and the point's edge's floor), then the plane through it: the normal is the
 * plane's normal (or the node's normal), and the height moves by -(dx * nx + dz * nz) /
 * ny, 1/ny read from the table at sReciprocals (0x0875B738) (2^24 / (ny + 1); ny of 0
 * taken as 1). Ground_GetHeightAhead does the same at a place moved from (x, z) by
 * distance at an angle (sine and cosine in 1/16384ths), its sector found by the IWRAM
 * sector search from the sector given, which it keeps where the search finds none; it
 * always takes the node's normal. Readings by the code: Quad_GetNormal takes its points
 * from the world's first node, not from the quad it tests.
 *
 * Wall_PushOut tests a place (x, z) against the wall from point a to point b: the
 * nearest point of the segment is a, b, or the projection (the two dot products taken
 * in 1/4096ths, their sum at least 1). When its squared distance is at most limit the
 * answer is 1 and, with out given, the way to it is made 4096 long (Math_SquareRoot),
 * kept in gWallWayOut, the depth in gWallDepth (limit when (x, z) is behind the wall by
 * a's normal at normal, else the distance), and out gets the nearest point moved
 * 100/4096 of the way back. Its callers are the walls of a sector (track_walls.c) and
 * the track's queries (track_queries.c). */
#include "global.h"
#include "world.h"
#include "track.h"
#include "engine_calls.h"
#include "iwram_routines.h"

#define QUAD            4
#define NORMAL_ONE      4096
#define PUSH_OUT        100     /* how far back a place is moved off a wall, in 1/4096ths of the
                                   way */

/* The node a sector's ground is read from. */
static inline struct TrackNode *Sector_Floor(struct World *world, u32 sector)
{
    struct TrackNode *node = &world->nodes[sector];

    if (node->floor == 0 && !(node->flags & NODE_OWN_GROUND) && node->inner != NO_NODE)
        return &world->nodes[node->inner];
    return node;
}

/* rom:0x12FE80 -- a quad's normal, 4096 long, into normal[0..2]. */
void Quad_GetNormal(struct World *world, struct TrackNode *quad, s16 *normal)
{
    if (quad->count == QUAD)
    {
        struct TrackPoint *p0 = &world->points[world->nodes->first];
        struct TrackPoint *p1 = p0 + 1;
        struct TrackPoint *p3 = p0 + 3;
        double ax = p1->x - p0->x;
        double ay = p1->floor - p0->floor;
        double az = p1->z - p0->z;
        double bx = p3->x - p0->x;
        double by = p3->floor - p0->floor;
        double bz = p3->z - p0->z;
        double nx = ay * bz - az * by;
        double ny = az * bx - ax * bz;
        double nz = ax * by - ay * bx;
        double length = Math_SquareRoot(nx * nx + ny * ny + nz * nz);

        if (length == 0)
            length += 1;
        nx = nx * NORMAL_ONE / length;
        ny = ny * NORMAL_ONE / length;
        nz = nz * NORMAL_ONE / length;
        normal[0] = nx;
        normal[1] = ny;
        normal[2] = nz;
    }
}

/* rom:0x1300AC -- the ground's height at (x, z) on a sector, in 256ths;
 * 0 without a node.
 * matching: the edge's address is worked out as a number, the table's
 * base plus the index times 32, as the cartridge adds them in that order;
 * written as world->edges[i] the base is loaded first. */
s32 Ground_GetHeight(struct World *world, u32 sector, s32 x, s32 z)
{
    struct TrackNode *node = Sector_Floor(world, sector);
    struct TrackPoint *point;
    s32 px;
    s32 pz;
    s32 base;
    s32 nx;
    s32 ny;
    s32 nz;
    s32 inverse;

    if (node == NULL)
        return 0;
    point = &world->points[node->first];
    px = point->x;
    base = point->floor + node->height;
    pz = point->z;
    if (node->plane != NO_PLANE)
    {
        struct TrackPlane *plane = &world->planes[node->plane];

        if (point->edge != NO_EDGE)
            base += ((struct TrackEdge *)((u32)world->edges + (point->edge << 5)))->floor;
        base += plane->floor;
        nx = plane->normal[0];
        ny = plane->normal[1];
        nz = plane->normal[2];
    }
    else
    {
        nx = node->normal[0];
        ny = node->normal[1];
        nz = node->normal[2];
    }
    if (ny == 0)
        ny = 1;
    if (ny < 0)
        inverse = -sReciprocals[-ny];
    else
        inverse = sReciprocals[ny];
    return (s32)((s64)((x - px) * nx + (z - pz) * nz) * -inverse >> 16) + (base << 8);
}

/* rom:0x1301B4 -- the ground's height at distance from (x, z) along angle,
 * in 256ths; 0 without a node.
 * matching: the sector search's answer goes back into sector (the IWRAM
 * call is taken as answering a word), and the two moves are worked out
 * before they are added. */
s32 Ground_GetHeightAhead(struct World *world, s32 x, s32 z, s32 angle, s32 distance, u32 sector)
{
    s32 dx = Math_Sin(angle) * distance >> 14;
    s32 dz = Math_Cos(angle) * distance >> 14;
    struct TrackNode *node;
    struct TrackPoint *point;
    s32 px;
    s32 pz;
    s32 base;
    s32 nx;
    s32 ny;
    s32 nz;
    s32 inverse;

    x += dx;
    z += dz;
    world->searchX = x;
    world->searchZ = z;
    world->lastSector = sector;
    sector = Render_CallIwram(SECTOR_ROUTINE, world);
    if (sector == NO_SECTOR)
        sector = world->lastSector;
    node = Sector_Floor(world, sector);
    if (node == NULL)
        return 0;
    point = &world->points[node->first];
    px = point->x;
    base = point->floor + node->height;
    pz = point->z;
    nx = node->normal[0];
    ny = node->normal[1];
    nz = node->normal[2];
    if (ny == 0)
        ny = 1;
    if (ny < 0)
        inverse = -sReciprocals[-ny];
    else
        inverse = sReciprocals[ny];
    return (s32)((s64)((x - px) * nx + (z - pz) * nz) * -inverse >> 16) + (base << 8);
}

/* rom:0x1302E0 -- 1 when (x, z) is within limit (squared) of the wall
 * from a to b, out then moved off it; else 0. */
s32 Wall_PushOut(struct TrackPoint *a, struct TrackPoint *b, s32 x, s32 z, struct Point2 *out,
                 s32 limit)
{
    s32 nearX;
    s32 nearZ;
    s32 ax = a->x;
    s32 az = a->z;
    s32 bx = b->x;
    s32 bz = b->z;
    bool32 clamped = FALSE;
    s32 fromA = (x - ax) * (bx - ax) + (z - az) * (bz - az);
    s32 fromB;
    s32 dx;
    s32 dz;
    s32 distance;

    /* the nearest point of the segment: a, b, or the projection */
    if (fromA < 0)
    {
        nearX = ax;
        nearZ = az;
        clamped = TRUE;
    }
    fromB = (x - bx) * (ax - bx) + (z - bz) * (az - bz);
    if (fromB < 0)
    {
        nearX = bx;
        nearZ = bz;
        clamped = TRUE;
    }
    fromA >>= 12;
    fromB >>= 12;
    if (!clamped)
    {
        s32 sum = fromA + fromB;

        if (sum == 0)
            sum = 1;
        nearX = ax + (bx - ax) * fromA / sum;
        nearZ = az + (bz - az) * fromA / sum;
    }
    dx = nearX - x;
    dz = nearZ - z;
    if (dx * dx + dz * dz <= limit)
    {
        if (out != NULL)
        {
            s32 nx = dx;
            s32 nz = dz;
            s32 push;

            /* the way to the wall, 4096 long */
            distance = Math_SquareRoot(dx * dx + dz * dz);
            if (distance != 0)
            {
                nx = (nx << 12) / distance;
                nz = (nz << 12) / distance;
            }
            /* which side of the wall, by a's normal; x accumulates the
               place's dot product */
            x = x * a->normal[0] + z * a->normal[1];
            /* matching: fromB, dead since the clamp, holds the side and
               the first push below. The cartridge keeps both in r1 with no
               tie to the temporaries around them (x's sum is read from r9
               through r2 at 0x081303D4, the 100 stays in r0 at 0x081303FA):
               the values of one register written in several places, which
               local-alloc.c does not tie and global.c places; fromB is r1
               where it is first set (0x0813033A). */
            fromB = x - ax * a->normal[0];
            if (fromB - az * a->normal[1] < 0)
                gWallDepth = limit;
            else
                gWallDepth = distance;
            gWallWayOut.x = nx;
            gWallWayOut.z = nz;
            /* out: the nearest point moved back 100/4096 of the way */
            push = PUSH_OUT;
            fromB = nx * push >> 12;
            out->x = nearX - fromB;
            push *= nz;
            out->z = nearZ - (push >> 12);
        }
        return 1;
    }
    return 0;
}
