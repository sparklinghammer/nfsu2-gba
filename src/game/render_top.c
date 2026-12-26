/* rom:0x14E0DC..0x14E140 -- the last routine of the ARM renderer: a
 * polygon's top point. ARM C, compiled as render_reciprocal.c is
 * (src/cflags.csv). */
#include "global.h"
#include "render.h"

/* rom:0x14E0DC -- among the count points a polygon names by index, the one
 * highest on screen: its y goes to *top and its position in the list is
 * answered.
 * matching: the index is kept in one variable, for the first point and for
 * the others; a variable of the loop's own, or none, gives the loop's three
 * short-lived values other registers. */
s32 Render_TopPoint(const u16 *indices, const struct ScreenPoint *points, s32 count, s32 *top)
{
    s32 highest = 0;
    s32 i;
    s32 low;
    s32 index;

    index = indices[0];
    low = points[index].y;
    for (i = 0; i < count; i++)
    {
        s32 y;

        index = indices[i];
        y = points[index].y;
        if (y < low)
        {
            low = y;
            highest = i;
        }
    }
    *top = low;
    return highest;
}
