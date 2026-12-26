/* rom:0x143258..0x1435CC -- the engine layer's segment against box test.
 * engine_wide.c is before it and engine_box_box.c after it. Readings by
 * the code.
 *
 * Box_HitsSegment (884 bytes) is called four times by src/game/car_contacts.c
 * (with the table of four corners at sCarBoxCorners (0x0878E624), +-1.5 in
 * 1.14): a segment along `heading`, from 2 units ahead to 1.25 behind, less
 * (x, y), is tested against each edge of the box of `corners` turned by
 * `boxAngle` that faces the moving direction (the eighth argument when either
 * of its components passes 0x3FF, the heading's vector over 16 otherwise);
 * the first edge crossed (by Segments_FindCrossing) gives the push from the
 * crossing to the segment's end on the edge's outer side, and 1 is returned,
 * -1 when no edge is crossed. The ninth argument is not read.
 *
 * Matched in the three-hundred-and-seventy-ninth batch
 * (docs/NFSU2_DECOMPILATION.md). What the cartridge's code asked for:
 * - The word at sp+32, between the turned corners and the edge, is never
 *   read nor written: an unused local the frame proves.
 * - The corners are walked by a pointer set before the cosine, as in
 *   engine_box_box.c; the sine masks its own parameter, as there.
 * - The motion's two absolute values are an inline helper with a return
 *   in each branch.
 * - The crossed edge's normal is computed by an inline helper that writes
 *   it through a pointer (the cartridge keeps the normal's address in a
 *   frame slot of its own, sp+112, and stores both words through it);
 *   the facing edge's normal before it is written in place.
 * - The segment's back end is read into two locals before either is
 *   shifted (two loads, then two shifts).
 * - The crossing is cleared by crossing[1] = crossing[0] = 0, and the
 *   direction test is written as the case that keeps the heading. */
#include "global.h"
#include "fixed_math.h"

/* The square root of src/game/engine_wide.c's Velocity_PushBackAlongAxis, inlined. */
static inline u32 SquareRoot(u32 value)
{
    u32 root = 0;
    u32 remainder = 0;
    u32 i;
    u32 trial;

    for (i = 0; i < 16; i++)
    {
        remainder <<= 2;
        remainder += value >> 30;
        value <<= 2;
        root <<= 1;
        trial = (root << 1) | 1;
        if (remainder >= trial)
        {
            remainder -= trial;
            root++;
        }
    }
    if (root == 0)
        root = 1;
    return root;
}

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

/* As in src/game/engine_box_box.c, where this spelling is proved. */
static inline s32 Sine(s32 angle)
{
    angle &= FULL_TURN - 1;
    if ((u32)angle < HALF_TURN)
        return sSineTable[angle];
    return -sSineTable[angle - HALF_TURN];
}

/* matching: a return in each branch */
static inline s32 Abs(s32 value)
{
    if (value < 0)
        return -value;
    return value;
}

/* The unit normal of an edge (dx, dy), in 1.12: (dy, -dx) over its length. */
static inline void EdgeNormal(s32 *out, s32 dx, s32 dy)
{
    s32 length = SquareRoot(dx * dx + dy * dy);

    if (length == 0)
        length = 1;
    out[0] = (dy << 12) / length;
    out[1] = (-dx << 12) / length;
}

s32 Box_HitsSegment(const s32 *corners, s32 heading, s32 boxAngle, s32 x, s32 y, s32 *pushX,
                    s32 *pushY, const s32 *velocity, const s32 *otherVelocity)
{
    s32 rotated[4][2];
    u8 unused[4];           /* matching: sp+32, never read nor written in the cartridge's frame */
    s32 edge[4];
    s32 segment[4];
    s32 crossing[2];
    s32 normal[2];
    s32 direction[2];
    s32 outward[2];
    s32 cosine;
    s32 sine;
    const s32 *corner;
    s32 i;

    crossing[1] = crossing[0] = 0;
    cosine = Cosine(heading);
    sine = Sine(heading);
    segment[0] = (sine * 0x8000 >> 14) - x;
    segment[1] = (cosine * 0x8000 >> 14) - y;
    segment[2] = (sine * -0x5000 >> 14) - x;
    segment[3] = (cosine * -0x5000 >> 14) - y;
    if (Abs(velocity[0]) <= 0x3FF && Abs(velocity[1]) <= 0x3FF)
    {
        direction[0] = sine >> 4;
        direction[1] = cosine >> 4;
    }
    else
    {
        direction[0] = velocity[0];
        direction[1] = velocity[1];
    }

    corner = corners;
    cosine = Cosine(boxAngle);
    sine = Sine(boxAngle);
    for (i = 0; i < 4; i++)
    {
        s32 cornerX = corner[0];
        s32 cornerY = corner[1];

        rotated[i][0] = (cosine * cornerX >> 14) + (cornerY * sine >> 14);
        rotated[i][1] = (-sine * cornerX >> 14) + (cosine * cornerY >> 14);
        corner += 2;
    }

    for (i = 0; i < 4; i++)
    {
        s32 dx;
        s32 dy;
        s32 length;
        s32 facing;

        edge[0] = rotated[i][0];
        edge[1] = rotated[i][1];
        edge[2] = rotated[(i + 1) & 3][0];
        edge[3] = rotated[(i + 1) & 3][1];
        dx = edge[2] - edge[0];
        dy = edge[3] - edge[1];
        length = SquareRoot(dx * dx + dy * dy);
        if (length == 0)
            length = 1;
        outward[0] = (dy << 12) / length;
        outward[1] = (-dx << 12) / length;
        facing = ((s64)direction[0] * outward[0] >> 12) + ((s64)direction[1] * outward[1] >> 12);
        if (facing > 0 && Segments_FindCrossing(edge, segment, crossing))
        {
            s32 x0 = edge[0] >> 8;
            s32 y1 = edge[3] >> 8;
            s32 x1 = edge[2] >> 8;
            s32 y0 = edge[1] >> 8;
            s32 endX = segment[2];      /* matching: both words read, then shifted */
            s32 endY = segment[3];
            s32 backX = endX >> 8;
            s32 backY = endY >> 8;

            EdgeNormal(normal, x1 - x0, y0 - y1);
            if (backX * normal[0] + backY * normal[1] < 0)
            {
                *pushX = segment[2] - crossing[0];
                *pushY = segment[3] - crossing[1];
            }
            else
            {
                *pushX = segment[0] - crossing[0];
                *pushY = segment[1] - crossing[1];
            }
            return 1;
        }
    }
    return -1;
}
