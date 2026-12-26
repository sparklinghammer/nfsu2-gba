/* rom:0x143C5C..0x143E08 -- the engine layer's small vector mathematics:
 * a division through the table of reciprocals, another by the BIOS
 * whose answer is lost, an absolute value, points
 * projected onto the screen, the cross and dot products. The shortest
 * turns after them are src/game/engine_shortest_turn.c. */
#include "global.h"
#include "fixed_math.h"
#include "geometry.h"

/* rom:0x143C5C -- value / divisor through the table of reciprocals
 * (value / (divisor + 1), by the table's entries), a negative divisor's
 * sign carried over. Each case returns its own product (agbcc merges
 * the two tails into one): with the
 * inverse kept in a variable across both cases, the local allocator
 * sorts the positive case's three temporaries in another order and
 * gives the table's base r0 where the cartridge has r1. */
s32 Math_DivideByReciprocal(s32 value, s32 divisor)
{
    if (divisor < 0)
        return (-(sReciprocals[-divisor] >> 8) * value) >> 16;
    return ((sReciprocals[divisor] >> 8) * value) >> 16;
}

/* The BIOS's Div (SWI 6) answer: the quotient in r0, the remainder in r1. */
struct DivResult
{
    s32 quotient;
    s32 remainder;
};

/* rom:0x143C8C -- number divided by divisor through the BIOS (SWI 6) into a
 * structure passed by value, which the caller never sees: the answer is
 * lost. Nothing in the cartridge calls it. */
void Math_DivideBios(s32 number, s32 divisor, struct DivResult result)
{
    asm volatile ("mov r0, %2\n\tmov r1, %3\n\tswi 6\n\tstr r0, %0\n\tstr r1, %1"
                  : "=m" (result.quotient), "=m" (result.remainder)
                  : "r" (number), "r" (divisor)
                  : "r0", "r1", "r2", "r3");
}

#define MAX_DEPTH           0x7FFE

/* rom:0x143CAC -- an absolute value. */
s32 Math_Abs(s32 value)
{
    if (value < 0)
        value = -value;
    return value;
}

/* rom:0x143CB4 -- points (x, y, depth as halfwords) projected: each
 * scaled by scale over its depth (kept in 1..0x7FFE) and moved to the
 * screen's centre. */
void Math_ProjectPoints(const s16 *points, s16 *screen, s32 count, s32 scale, s32 centreX,
                        s32 centreY)
{
    s32 depth;
    s32 factor;

    while (count != 0)
    {
        depth = points[2];
        if ((u32)depth > MAX_DEPTH)
        {
            if (depth < 0)
                depth = 1;
            else if ((u32)depth > MAX_DEPTH)
                depth = MAX_DEPTH;
        }
        factor = (sReciprocals[depth] >> 8) * scale;
        screen[0] = ((points[0] * factor) >> 16) + centreX;
        screen[1] = ((points[1] * factor) >> 16) + centreY;
        points += 3;
        screen += 2;
        count--;
    }
}

/* rom:0x143D20 -- the same for the points an index list names. */
void Math_ProjectIndexedPoints(const s16 *points, const u16 *indices, s16 *screen, s32 count,
                               s32 scale, s32 centreX, s32 centreY)
{
    const s16 *point;
    s32 depth;
    s32 factor;

    while (count != 0)
    {
        point = &points[*indices++ * 3];
        depth = point[2];
        if ((u32)depth > MAX_DEPTH)
        {
            if (depth < 0)
                depth = 1;
            else if ((u32)depth > MAX_DEPTH)
                depth = MAX_DEPTH;
        }
        factor = (sReciprocals[depth] >> 8) * scale;
        screen[0] = ((point[0] * factor) >> 16) + centreX;
        screen[1] = ((point[1] * factor) >> 16) + centreY;
        screen += 2;
        count--;
    }
}

/* rom:0x143DA0 -- the cross product of two vectors of words. */
void Vector_Cross(const struct Vec3 *a, const struct Vec3 *b, struct Vec3 *out)
{
    out->x = a->y * b->z - a->z * b->y;
    out->y = a->z * b->x - a->x * b->z;
    out->z = a->x * b->y - a->y * b->x;
}

/* rom:0x143DD4 -- the dot product of two vectors of three words. */
s32 Vector_Dot3(const struct Vec3 *a, const struct Vec3 *b)
{
    return a->x * b->x + a->y * b->y + a->z * b->z;
}

/* rom:0x143DF4 -- of two words. */
s32 Vector_Dot2(const struct Point2 *a, const struct Point2 *b)
{
    return a->x * b->x + a->z * b->z;
}
