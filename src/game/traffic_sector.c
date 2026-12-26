/* rom:0x11A3C8..0x11A4FC -- the end of the traffic's code (Traffic_RunVehicle,
 * before it, is asm/traffic_run_vehicle.s): the sector holding the search place, then
 * the path's point index wrapped, an inline function that traffic.c's
 * Traffic_Spawn has a static copy of. Readings by the code. */
#include "global.h"
#include "iwram_routines.h"
#include "render.h"
#include "track.h"

/* A path of the traffic, as far as the wrap reads it. */
struct Path
{
    u16 points;                 /* +0x00: how many */
};

u32 Iwram_Call6(u32 routine, struct World *world, s32 x, s32 z, struct TrackPoint *points,
                u32 count, u32 sector);

/* rom:0x11A3C8 -- the sector holding the search place: the last sector
 * (the world's lastSector) when it does, else the first of its neighbours that does,
 * reached through a side with a child node that is not a closed wall (a
 * side with an edge counts as open). A neighbour's node that stands for
 * another (its inner, when its floor is 0) is answered in its place.
 * 0xFFFF when none holds it. */
u32 Traffic_FindSector(struct World *world)
{
    struct TrackNode *node = &world->nodes[world->lastSector];
    struct TrackPoint *point = &world->points[node->first];
    s32 count = node->count;
    s32 x = world->searchX;
    s32 z = world->searchZ;
    u32 sector;

    if (Iwram_Call6(IWRAM_ROUTINE(Render_PointInPolygon), world, x, z, point, count,
                    world->lastSector) == NO_NODE)
    for (; count != 0; point++, count--)
    {
        u16 wall;

        if (point->edge != NO_EDGE)
            wall = 0;
        else
            wall = point->flags & WALL;
        if (point->child != NO_NODE && (!wall || point->texture == 0))
        {
            struct TrackNode *child = &world->nodes[point->child];

            sector = Iwram_Call6(IWRAM_ROUTINE(Render_PointInPolygon), world, x, z,
                                 &world->points[child->first],
                                  child->count, point->child);
            if (sector != NO_NODE)
            {
                node = &world->nodes[sector];
                if (node->floor == 0 && node->inner != NO_NODE)
                    return node->inner;
                return sector;
            }
        }
    }
    else
        return world->lastSector;
    return NO_NODE;
}

/* rom:0x11A4E4 (hidden in padding) -- a path's point index wrapped: 0 past
 * its last point but one, counted from the end below 0.
 * matching: an inline function, which agbcc also emits last in the file.
 * The last sector's node and the node found share a variable; with one
 * each, agbcc swaps the registers of the node and the sector found. */
inline s32 Path_WrapPointIndex(s32 index, const struct Path *path)
{
    if (index >= path->points - 2)
        index = 0;
    if (index < 0)
        index += path->points - 2;
    return index;
}
