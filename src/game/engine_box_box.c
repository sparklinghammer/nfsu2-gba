/* rom:0x1435CC..0x143828 -- the engine layer's box against box test.
 * Nothing in the cartridge calls it. The segment against a box before it
 * is engine_box_segment.c, the circle against a box after it
 * engine_circle_box.c. Readings by the code.
 *
 * Matched in the three-hundred-and-seventy-seventh batch
 * (docs/NFSU2_DECOMPILATION.md). What the cartridge's code asked for:
 * - The word at sp+64, between the two turned boxes and the edges, is
 *   never read nor written: an unused local the frame proves.
 * - The sine masks its own parameter (angle &= FULL_TURN - 1) and returns in
 *   each branch; the cosine keeps its index and its result in variables.
 *   The parameter masked in place is one insn more when gcse runs, which
 *   gives its table 105 buckets instead of 103, and so the order of the
 *   six addresses it moves out of the loops, and of their frame slots;
 *   it also lengthens the corner pointer's life, which then comes after
 *   the second loop's store pointer in global.c's order (r7, not r6).
 * - The corner pointer is set again before each loop.
 * - The second loop's -sine is set in the for's first clause; the first
 *   loop's is written in the body and moved out by loop.c.
 * - The push is written -crossing + edge: the crossing is loaded first. */
#include "global.h"
#include "fixed_math.h"

/* The cosine of an angle, from the sine table (a quarter turn on). */
static inline s32 Cosine(s32 angle)
{
    u32 at = (angle + QUARTER_TURN) & (FULL_TURN - 1);
    s32 cosine;

    if (at < HALF_TURN)
        cosine = sSineTable[at];
    else
        cosine = -sSineTable[at - HALF_TURN];
    return cosine;
}

/* matching: the parameter masked in place and a return in each branch
 * (see the file's note) */
static inline s32 Sine(s32 angle)
{
    angle &= FULL_TURN - 1;
    if ((u32)angle < HALF_TURN)
        return sSineTable[angle];
    return -sSineTable[angle - HALF_TURN];
}

/* rom:0x1435CC -- a box against a box: the corners turned by the first
 * angle, and turned by the second then moved back by (x, y); each edge of
 * the second set is tested against each edge of the first
 * (Segments_FindCrossing). At the first crossing the push from the first set's
 * edge start to the crossing is written and 1 returned; -1 when none. */
s32 Box_HitsBox(const s32 *corners, s32 angle, s32 otherAngle, s32 x, s32 y, s32 *pushX, s32 *pushY)
{
    s32 turned[4][2];
    s32 other[4][2];
    u8 unused[4];           /* matching: sp+64, never read nor written in the cartridge's frame */
    s32 otherEdge[4];
    s32 edge[4];
    s32 crossing[2];
    s32 cosine;
    s32 sine;
    s32 negSine;
    const s32 *corner;
    s32 i;
    s32 j;

    crossing[1] = crossing[0] = 0;
    corner = corners;
    cosine = Cosine(angle);
    sine = Sine(angle);
    for (i = 0; i < 4; i++)
    {
        s32 cornerX = corner[0];
        s32 cornerY = corner[1];

        turned[i][0] = (cosine * cornerX >> 14) + (sine * cornerY >> 14);
        turned[i][1] = (-sine * cornerX >> 14) + (cosine * cornerY >> 14);
        corner += 2;
    }

    corner = corners;
    cosine = Cosine(otherAngle);
    sine = Sine(otherAngle);
    for (i = 0, negSine = -sine; i < 4; i++)
    {
        s32 cornerX = corner[0];
        s32 cornerY = corner[1];

        other[i][0] = (cosine * cornerX >> 14) + (sine * cornerY >> 14) - x;
        other[i][1] = (negSine * cornerX >> 14) + (cosine * cornerY >> 14) - y;
        corner += 2;
    }

    for (i = 0; i < 4; i++)
    {
        otherEdge[0] = other[i][0];
        otherEdge[1] = other[i][1];
        otherEdge[2] = other[(i + 1) & 3][0];
        otherEdge[3] = other[(i + 1) & 3][1];
        for (j = 0; j < 4; j++)
        {
            edge[0] = turned[j][0];
            edge[1] = turned[j][1];
            edge[2] = turned[(j + 1) & 3][0];
            edge[3] = turned[(j + 1) & 3][1];
            if (Segments_FindCrossing(otherEdge, edge, crossing))
            {
                *pushX = -crossing[0] + edge[0];
                *pushY = -crossing[1] + edge[1];
                return 1;
            }
        }
    }
    return -1;
}
