/* rom:0x1005A0..0x10077C -- the finish line's place in the lap, set when a
 * race's world opens (race_open.c).
 *
 * The first entity of type 28 (the finish line) is projected on each
 * stretch of the path's first segment in turn (Segment_NearestPoint, kept
 * when Box_Contains says the projection falls on the stretch, as
 * car_transform.c's Entity_StepAlongSegment does). Its distance along the
 * path, interpolated in 64 bits from the squared lengths covered and of the
 * whole stretch, goes to the context's finishDistance (car_checkpoint.c compares cars
 * with it). Then lastPathPoint gets the last point of the segment more than a unit
 * and a half (squared, 3) from the first, or the number of points when every
 * one is that close.
 *
 * The projection is a whole path point: the frame keeps 24 bytes for it
 * (sp+24..47; Segment_NearestPoint writes the first eight, nothing touches
 * the rest), which a structure of two words would not give
 * (docs/NFSU2_DECOMPILATION.md, the two-hundred-and-eighty-ninth batch). */
#include "global.h"
#include "world.h"
#include "race.h"

#define CLOSE               3   /* a squared distance, in whole units */

/* rom:0x1005A0 -- the finish line's distance along the path (the stretch it
 * lies on, then its share of it), and the last path point that is not at the
 * first one, searched from the end. */
void FinishLine_PlaceInLap(struct World *world)
{
    struct Entity *entity = world->entities;
    u32 count = world->entityCount + world->spareEntities;
    u32 points;
    u32 i;
    struct PathPoint *point;
    struct PathPoint *last;
    struct Point2 line[2];      /* a stretch's two ends */
    struct PathPoint near;      /* the finish line's projection on it; x and z only */
    s32 x;
    s32 z;

    for (i = 0; i < count; entity++, i++)
        if (entity->type == TYPE_FINISH_LINE)
            break;
    if (i == count)
        return;

    /* Its distance along the path: the stretch it falls on, then how far
     * along it (squared lengths, so the ratio is of squares). */
    points = world->segments->points;
    point = &world->path[world->segments->firstPoint];
    for (i = 0; i < points - 1; point++, i++)
    {
        line[0].x = point->x;
        line[0].z = point->z;
        line[1].x = point[1].x;
        line[1].z = point[1].z;
        Segment_NearestPoint(&line[0], &line[1], entity->x >> 8, entity->z >> 8,
                             (struct Point2 *)&near);
        if (Box_Contains(line[0].x, line[1].x, line[0].z, line[1].z, near.x, near.z))
        {
            s32 dx = line[1].x - line[0].x;
            s32 dz = line[1].z - line[0].z;
            s64 length = (s64)dx * dx + (s64)dz * dz;
            s32 ex = near.x - line[0].x;
            s32 ez = near.z - line[0].z;
            s32 covered = ex * ex + ez * ez;

            if (length == 0)
                length = 1;
            gContext->finishDistance = point->distance
                                    + (s32)((s64)(point[1].distance - point->distance) * covered
                                            / length);
            break;
        }
    }

    /* The last point not at the first one, searched from the end. */
    last = &world->path[world->segments->firstPoint];
    points = world->segments->points;
    x = last->x >> 8;
    z = last->z >> 8;
    gContext->lastPathPoint = points - 1;
    last += gContext->lastPathPoint;
    while (gContext->lastPathPoint > 0)
    {
        s32 px = last->x >> 8;
        s32 pz = last->z >> 8;

        if ((px - x) * (px - x) + (pz - z) * (pz - z) <= CLOSE)
            break;
        last--;
        gContext->lastPathPoint--;
    }
    if (gContext->lastPathPoint == 0)
        gContext->lastPathPoint = points;
}
