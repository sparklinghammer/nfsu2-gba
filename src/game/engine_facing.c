/* rom:0x144348..0x1443E8 -- the engine layer's facing test, the negated
 * dot product of two vectors of halfwords (a face's normal against a
 * direction), and the point where two lines meet. The segment reach
 * test before them ends src/game/engine_segment.c; the transforms
 * follow in src/game/engine_matrix.c. */
#include "global.h"

/* rom:0x144348 -- -(a . b), three halfwords each. */
s32 Vector_NegatedDot(const s16 *a, const s16 *b)
{
    return -(a[0] * b[0] + a[1] * b[1] + a[2] * b[2]);
}

/* rom:0x144378 -- the point where the line through `a` and `b` meets the
 * line through `c` and `d`, written to `out`: `a` moved along a-b by the
 * cross product of (c, d) with (c, a), over the cross product of the two
 * directions; when the lines are parallel the parameter is left
 * undivided.
 *
 * matching: the parameter is set in both arms of an if/else, the
 * quotient or the cross product as it is. The division's arm then ends in
 * a jump to the join, whose label starts a new block for cse.c, and
 * (bx - ax) and (by - ay) are worked out again after the division as on
 * the cartridge. With a single if around `t /= divisor`, cse.c follows
 * the jump around the division (-fcse-skip-blocks) and carries both
 * differences past it. */
void Line_Intersect(const s32 *a, const s32 *b, const s32 *c, const s32 *d, s32 *out)
{
    s32 ax = a[0];
    s32 ay = a[1];
    s32 bx = b[0];
    s32 by = b[1];
    s32 cx = c[0];
    s32 cy = c[1];
    s32 dx = d[0];
    s32 dy = d[1];
    s32 cross = (ay - cy) * (dx - cx) - (ax - cx) * (dy - cy);
    s32 t;
    s32 divisor = (dy - cy) * (bx - ax) - (by - ay) * (dx - cx);

    if (divisor != 0)
        t = cross / divisor;
    else
        t = cross;
    out[0] = ax + (bx - ax) * t;
    out[1] = ay + (by - ay) * t;
}
