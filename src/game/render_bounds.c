/* rom:0x14DE28..0x14DF5C -- two tests of the ARM renderer on a polygon:
 * the top and bottom of a run of points (Render_FlatTopPoint) and a polygon's
 * points against a rectangle (Render_ClassifyPolygon). ARM C, compiled as
 * render_reciprocal.c is (src/cflags.csv). Readings by the code.
 *
 * Both compute "outside" as a flag set by one comparison and forced to 1
 * by a second, then tested: the cartridge's conditional moves (movlt 0,
 * movge 1, movlt 1) come from that spelling, not from an || in the test. */
#include "global.h"
#include "render.h"

#define OUT_X           1
#define OUT_Y           2

/* rom:0x14DE28 -- the points' lowest and highest y: the lowest is written
 * to *top and its point's index answered, unless the points are level or lie
 * wholly above the first row or below the last (NOT_DRAWN). */
s32 Render_FlatTopPoint(const struct FlatSide *side, s32 *top)
{
    const struct FlatPoint *point = side->points;
    s32 count = side->count;
    s32 topLimit = side->top;
    s32 bottomLimit = side->bottom;
    s32 low = point->y;
    s32 high = low;
    s32 lowest = 0;
    s32 i;

    for (i = 0; i < count; point++, i++)
    {
        if (point->y < low)
        {
            low = point->y;
            lowest = i;
        }
        if (point->y >= high)
            high = point->y;
    }
    if (low != high)
    {
        s32 outside = high <= topLimit;

        if (low >= bottomLimit)
            outside = 1;
        if (!outside)
        {
            *top = low;
            return lowest;
        }
    }
    return NOT_DRAWN;
}

/* rom:0x14DEB4 -- a polygon's points against the rectangle rect (left,
 * top, right, bottom): OUT_X when a point lies left or right of it, OUT_Y
 * when one lies above or below, OFF_SCREEN when no point is inside it
 * horizontally or none vertically. */
s32 Render_ClassifyPolygon(const struct Window *window, const struct Polygon *polygon)
{
    s32 count = polygon->count;
    const u16 *index = polygon->indices;
    const struct ScreenPoint *points = polygon->points;
    s32 left = window->left;
    s32 insideY = 0;
    s32 right = window->right;
    s32 insideX = 0;
    s32 top = window->top;
    s32 codes = 0;
    s32 bottom = window->bottom;

    for (; count != 0; count--)
    {
        const struct ScreenPoint *point = &points[*index++];

        {
            s32 x = point->x;
            s32 outside = x >= right;

            if (x < left)
                outside = 1;
            if (outside)
                codes |= OUT_X;
            else
                insideX++;
        }
        {
            s32 y = point->y;
            s32 outside = y >= bottom;

            if (y < top)
                outside = 1;
            if (outside)
                codes |= OUT_Y;
            else
                insideY++;
        }
    }
    if (insideX == 0 || insideY == 0)
        return OFF_SCREEN;
    return codes;
}
