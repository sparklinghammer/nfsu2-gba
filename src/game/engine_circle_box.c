/* rom:0x143828..0x143B18 -- the engine layer's circle against box test.
 * engine_box_box.c is before it and engine_trig.c after it. Readings by
 * the code.
 *
 * Circle_HitsBox (752 bytes; nothing in the cartridge calls it): a circle at
 * (-x, -y) / 256 against the box of `corners` turned by `angle` (a turn is
 * 0x4000): each edge facing the sixth argument's motion is reduced to its
 * closest point to the centre, and when that point lies within the edge's
 * squared radius (a table of four words copied from sEdgeLimits (0x08757528):
 * 0x4000, 0x1000, 0x4000, 0x1000) the motion along the edge's normal, and
 * 1/256 more, is taken off it and 1 returned; 0 otherwise. The fifth argument
 * is not read.
 *
 * Matched in the three-hundred-and-seventy-eighth batch
 * (docs/NFSU2_DECOMPILATION.md). The last thing left was three frame
 * slots in another order: the motion's y at sp + 88, i + 1 at sp + 92 and
 * the normal's address at sp + 96. What gave it: the inline helpers write
 * their own parameters (the sine masks its angle, the dot product puts
 * its first product back in x, the touch test squares dx and dy in
 * place). Each such parameter keeps a copy insn that leaves no
 * instruction, and the count of insns sets the size of gcse's table
 * (see the slots' note below).
 *
 * Read in the three-hundred-and-fifty-seventh batch (it was 31 lines):
 * - The cartridge reads the motion's two components between the square
 *   root's set-up and its loop. That is the global CSE pass, not the loop
 *   pass: its lazy code motion (lcm.c) inserts at the end of a block and
 *   cannot delay an insertion through a loop, so a read anticipated from
 *   the top of the edge loop's body is computed at the end of the last
 *   block before the root's loop, even when it is used once.
 * - The read is anticipated only if nothing before it in its own block
 *   kills it. A store through an inline helper's pointer argument does
 *   (it may alias the motion); a store to the local array itself does not
 *   (its base is the frame). So the normal is written in place.
 * - The loop pass would then lift the reads out of the edge loop. The dot
 *   product taking the normal by pointer stops it: the address becomes a
 *   register of the global pass, the store of normal[1] then goes
 *   through it, and such a store may alias the motion.
 * - The normal's y stays in a register from its division to the dot
 *   product because the helper reads b[1] before its first product (a
 *   call; the store is not forwarded across it).
 * - The slots: reload numbers them in register order, and the three
 *   registers are created in the order of the expression table's
 *   buckets, hash modulo the table's size, the size being half the
 *   function's insn count made odd. The hashes are 13,803 (`i + 1`),
 *   13,827 (the address) and 13,864 (the motion's y): the cartridge's
 *   order needs 159 to 173 buckets, or 149; with helpers that only read
 *   their parameters this had 155 (their copies are deleted before the
 *   pass). A parameter the helper writes keeps its copy.
 *
 * Also needed (from 205 lines): the
 * table copied as a structure, the corners walked by a pointer assigned
 * after the centre, the sine inlined with a `return` in each branch (the
 * cosine with a result variable), the dot product an inline helper taking
 * the normal by pointer, the touch test an inline `Within` whose sum is a
 * local, the projections written with the differences in the cartridge's
 * order, the push in two statements, and the unused fifth argument.
 */
#include "global.h"
#include "fixed_math.h"

struct EdgeLimits
{
    s32 squared[4];
};

extern const struct EdgeLimits sEdgeLimits;

/* The integer square root, bit by bit. */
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

/* The sine of an angle, from the table of its first half turn. */
static inline s32 Sine(s32 angle)
{
    angle &= FULL_TURN - 1;
    if ((u32)angle < HALF_TURN)
        return sSineTable[angle];
    return -sSineTable[angle - HALF_TURN];
}

/* (x, y) dotted with a vector in 1.12. */
static inline s32 Dot12(s32 x, s32 y, const s32 *b)
{
    s32 by = b[1];

    x = (s64)x * b[0] >> 12;
    return x + ((s64)y * by >> 12);
}

/* TRUE when dx^2 + dy^2 is at most `limit`. */
static inline bool32 Within(s32 dx, s32 dy, s32 limit)
{
    s32 squared;

    dx *= dx;
    dy *= dy;
    squared = dx + dy;
    return squared <= limit;
}

s32 Circle_HitsBox(const s32 *corners, s32 angle, s32 x, s32 y, s32 unused, s32 *velocity)
{
    s32 rotated[4][2];
    struct EdgeLimits limits;
    s32 normal[2];
    s32 edges = 4;
    s32 i;
    s32 centreX;
    s32 centreY;
    s32 cosine;
    s32 sine;
    const s32 *corner;

    limits = sEdgeLimits;
    centreX = -x >> 8;
    centreY = -y >> 8;
    corner = corners;
    cosine = Cosine(angle);
    sine = Sine(angle);
    for (i = 0; i < 4; i++)
    {
        s32 cornerX = corner[0];
        s32 cornerY = corner[1];

        rotated[i][0] = ((cosine * cornerX >> 14) + (cornerY * sine >> 14)) >> 8;
        rotated[i][1] = ((-sine * cornerX >> 14) + (cosine * cornerY >> 14)) >> 8;
        corner += 2;
    }
    i = 0;
    while (edges != 0)
    {
        s32 *from = rotated[i];
        s32 *to = rotated[(i + 1) & 3];
        s32 dx = to[0] - from[0];
        s32 dy = to[1] - from[1];
        s32 length;
        s32 facing;

        length = SquareRoot(dx * dx + dy * dy);
        if (length == 0)
            length = 1;
        normal[0] = (dy << 12) / length;
        normal[1] = (-dx << 12) / length;
        facing = Dot12(velocity[0], velocity[1], normal);
        if (facing > 0)
        {
            s32 limit = limits.squared[i];
            s32 x0 = from[0];
            s32 y0 = from[1];
            s32 x1 = to[0];
            s32 y1 = to[1];
            s32 clamped = FALSE;
            s32 before = (centreX - x0) * (x1 - x0) + (centreY - y0) * (y1 - y0);
            s32 after;
            s32 closestX;
            s32 closestY;

            if (before < 0)
            {
                closestX = x0;
                closestY = y0;
                clamped = TRUE;
            }
            after = (centreX - x1) * (x0 - x1) + (centreY - y1) * (y0 - y1);
            if (after < 0)
            {
                closestX = x1;
                closestY = y1;
                clamped = TRUE;
            }
            before >>= 12;
            after >>= 12;
            if (!clamped)
            {
                s32 sum = before + after;

                if (sum == 0)
                    sum = 1;
                closestX = x0 + (x1 - x0) * before / sum;
                closestY = y0 + (y1 - y0) * before / sum;
            }
            if (Within(closestX - centreX, closestY - centreY, limit))
            {
                s32 pushX = (s64)normal[0] * facing >> 12;
                s32 pushY = (s64)normal[1] * facing >> 12;
                s32 newX = velocity[0] - pushX;
                s32 newY = velocity[1] - pushY;

                velocity[0] = newX - (pushX >> 8);
                velocity[1] = newY - (pushY >> 8);
                return 1;
            }
        }
        i++;
        edges--;
    }
    return 0;
}
