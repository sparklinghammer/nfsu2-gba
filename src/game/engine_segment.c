/* rom:0x14402C..0x144348 -- the engine layer's plane geometry: the point
 * of a line nearest a point, a point tested against a box, a position
 * pulled along a direction, a segment's unit normal and a point's
 * distance along it, and whether a point lies within reach of a
 * segment. */
#include "global.h"
#include "engine_root.h"
#include "fixed_math.h"
#include "geometry.h"

/* rom:0x14402C -- the point of the line through `a` and `b` nearest
 * (x, y), written to `out`: `a` plus (b - a) times the share of the
 * projection, worked out in 64 bits. */
void Segment_NearestPoint(const struct Point2 *a, const struct Point2 *b, s32 x, s32 y,
                          struct Point2 *out)
{
    s32 ax = a->x;
    s32 ay = a->z;
    s32 bx = b->x;
    s32 by = b->z;
    s32 dx;
    s32 dy;
    s32 along;
    s32 total;

    /* matching: the differences assigned where they are first used */
    along = (x - ax) * (dx = bx - ax) + (y - ay) * (dy = by - ay);
    total = (x - bx) * (ax - bx) + (y - by) * (ay - by) + along;

    if (total == 0)
    {
        out->x = along * dx + ax;
        out->z = ay + dy * along;
    }
    else
    {
        out->x = (s64)dx * along / total + ax;
        out->z = ay + (s64)dy * along / total;
    }
}

/* rom:0x1440E0 -- TRUE when (x, y) lies in the box between x0 and x1
 * and between y0 and y1, the bounds in either order. */
s32 Box_Contains(s32 x0, s32 x1, s32 y0, s32 y1, s32 x, s32 y)
{
    if (x1 < x0)
    {
        s32 swap = x0;

        x0 = x1;
        x1 = swap;
    }
    if (y0 < y1)
    {
        s32 swap = y0;

        y0 = y1;
        y1 = swap;
    }
    if (y <= y0 && y >= y1 && x >= x0 && x <= x1)
        return TRUE;
    return FALSE;
}

/* rom:0x144118 -- `position` pulled back along `pull` scaled by `scale`
 * (in 1/4096ths, the product in 64 bits), and by `damping`/256 of that
 * again. */
void Math_PullBack(const struct Point2 *pull, struct Point2 *position, s32 damping, s32 scale)
{
    s32 x = ((s64)pull->x * scale) >> 12;
    s32 y = ((s64)pull->z * scale) >> 12;
    s32 newX = position->x - x;
    s32 newY = position->z - y;

    position->x = newX - ((damping * x) >> 8);
    position->z = newY - ((damping * y) >> 8);
}

/* The unit normal (1.12) of the segment (x0, y0)-(x1, y1). */
static inline void SegmentNormal(s32 x0, s32 y0, s32 x1, s32 y1, struct Point2 *normal)
{
    s32 dx = x1 - x0;
    s32 dy = y1 - y0;
    s32 length = SquareRoot(dx * dx + dy * dy);

    if (length == 0)
        length = 1;
    normal->x = (dy << 12) / length;
    normal->z = (-dx << 12) / length;
}

/* rom:0x144190 -- the unit normal of the segment (x0, y0)-(x1, y1). */
void Segment_GetNormal(s32 x0, s32 y0, s32 x1, s32 y1, struct Point2 *normal)
{
    SegmentNormal(x0, y0, x1, y1, normal);
}

/* rom:0x144200 -- (x, y) dotted with that normal: how far the point lies
 * across the segment's direction, measured from the origin (1.12). */
s32 Segment_DotNormal(s32 x0, s32 y0, s32 x1, s32 y1, s32 x, s32 y)
{
    struct Point2 normal;

    SegmentNormal(x0, y0, x1, y1, &normal);
    return x * normal.x + y * normal.z;
}

/* rom:0x144280 -- whether (x, y) lies within `reach` of the segment from
 * `a` to `b` (`reach` a squared distance): the point of the segment
 * nearest it is the end before which it projects, or else the share of
 * the segment its projections on both ends give (in 1/4096ths). The
 * fifth argument is not read; nothing in the cartridge calls it. */
s32 Segment_IsNear(const struct Point2 *a, const struct Point2 *b, s32 x, s32 y, s32 unused,
                   s32 reach)
{
    s32 ax = a->x;
    s32 ay = a->z;
    s32 bx = b->x;
    s32 by = b->z;
    s32 clamped = FALSE;
    /* matching: the differences written again below, kept by gcse */
    s32 before = (x - ax) * (bx - ax) + (y - ay) * (by - ay);
    s32 after;
    s32 closestX;
    s32 closestY;

    if (before < 0)
    {
        closestX = ax;
        closestY = ay;
        clamped = TRUE;
    }
    after = (x - bx) * (ax - bx) + (y - by) * (ay - by);
    if (after < 0)
    {
        closestX = bx;
        closestY = by;
        clamped = TRUE;
    }
    before >>= 12;
    after >>= 12;
    if (!clamped)
    {
        s32 sum = before + after;

        if (sum == 0)
            sum = 1;
        closestX = ax + (bx - ax) * before / sum;
        closestY = ay + (by - ay) * before / sum;
    }
    {
        s32 dx = closestX - x;
        s32 dy = closestY - y;

        if (dx * dx + dy * dy <= reach)
            return TRUE;
        return FALSE;
    }
}
