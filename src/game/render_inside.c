/* rom:0x14D36C..0x14D3EC -- the ARM renderer's test of a point against a
 * convex polygon on screen. ARM C, compiled as render_reciprocal.c is
 * (src/cflags.csv). Readings by the code: the vertices are points of the
 * plan (world.h); the first argument, the world at each call, is not used. */
#include "global.h"
#include "render.h"

#define OUTSIDE         0xFFFF

/* rom:0x14D36C -- (x, y) against the count edges of the polygon whose
 * vertices start at vertex: OUTSIDE as soon as the point lies on the
 * outer side of an edge (the cross product of the edge and the point
 * negative), else inside, the caller's answer. The four differences in
 * locals, in this order, give the cartridge's operands. */
s32 Render_PointInPolygon(void *unused, s32 x, s32 y, const struct TrackPoint *vertex, s32 count,
                          s32 inside)
{
    const struct TrackPoint *previous = vertex + count - 1;

    for (; count != 0; count--)
    {
        s32 dy = vertex->z - previous->z;
        s32 dx = x - previous->x;
        s32 ex = vertex->x - previous->x;
        s32 ey = y - previous->z;

        if (dx * dy - ex * ey < 0)
            return OUTSIDE;
        previous = vertex;
        vertex++;
    }
    return inside;
}
