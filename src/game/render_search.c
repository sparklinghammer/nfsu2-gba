/* rom:0x1495B0..0x149728 -- the ARM renderer's sector search: the sector
 * holding a place, looked for from the one it was in. The game calls it by
 * its index (src/game/track_ground.c, thrown_object.c and others); its
 * Thumb relative two levels down is World_FindNestedSector (src/game/entity_ground.c).
 * ARM C, compiled as render_reciprocal.c is (src/cflags.csv). */
#include "global.h"
#include "render.h"
#include "track.h"

#define NONE            0xFFFF

/* rom:0x1495B0 -- the sector holding the search place: the last one if it
 * still does, else the first of its neighbours, across an edge that is not
 * a wall, that does (the node standing for it, where it has one), else
 * NONE.
 * matching: the child is a variable of its own, the last sector and the
 * found one share another; the last sector's answer is the else of the
 * search. */
s32 Render_FindSector(struct World *world)
{
    struct TrackNode *node = &world->nodes[world->lastSector];
    s32 count = node->count;
    struct TrackPoint *point = &world->points[node->first];
    s32 x = world->searchX;
    s32 z = world->searchZ;

    if (Render_PointInPolygon(world, x, z, point, count, world->lastSector) == NONE)
    {
        for (; count != 0; point++, count--)
        {
            s32 wall;

            if (point->edge != NONE)
                wall = world->edges[point->edge].flags & WALL;
            else
                wall = point->flags & WALL;
            if (point->child != NONE && !wall)
            {
                struct TrackNode *child = &world->nodes[point->child];
                s32 found = Render_PointInPolygon(world, x, z, &world->points[child->first],
                                                  child->count,
                                                  point->child);

                if (found != NONE)
                {
                    node = &world->nodes[found];
                    if (node->floor == 0 && node->inner != NONE)
                        return node->inner;
                    return found;
                }
            }
        }
    }
    else
        return world->lastSector;
    return NONE;
}
