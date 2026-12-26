/* rom:0x142D64..0x143258 -- the engine layer's plane geometry in 64 bits: an
 * arctangent, a push between two moving bodies and the crossing of two
 * segments. The oriented-box tests after them are engine_box_segment.c
 * (Box_HitsSegment, rom:0x143258), engine_box_box.c (Box_HitsBox,
 * rom:0x1435CC) and engine_circle_box.c (Circle_HitsBox, rom:0x143828). This
 * file's products are 64-bit, through __muldi3, __divdi3 and __negdi2. */
#include "global.h"
#include "engine_root.h"
#include "fixed_math.h"
#include "engine_calls.h"

/* rom:0x142D64 -- the angle of the vector (x, y) in 64 bits, the same
 * approximation as Math_ArcTangent: 0 along +x, a quarter turn (0x1000)
 * along +y, negative for y below 0, a half turn for y zero and x
 * negative. */
s64 Math_ArcTangentWide(s64 y, s64 x)
{
    s64 size;
    s64 ratio;
    s64 angle;
    s64 cube;

    if (y == 0)
    {
        if (x < 0)
            return HALF_TURN;
        return 0;
    }
    size = y;
    if (y <= 0)                 /* y is not 0 here */
        size = -y;
    if (x >= 0)
    {
        s64 sum = x + size;

        if (sum == 0)
            sum++;
        ratio = (x - size) * 0x8001 / sum;
        angle = QUARTER_PI;
    }
    else
    {
        s64 difference = size - x;

        if (difference == 0)
            difference++;
        ratio = (x + size) * 0x8001 / difference;
        angle = THREE_QUARTER_PI;
    }
    cube = ratio * ratio >> 15;
    cube = cube * ratio >> 15;
    {
        /* matching: the two coefficients in variables put them first in
         * the calls to __muldi3 (a literal is folded to the second operand),
         * and the radians are worked out in `cube`. */
        s64 cubic = ATAN_CUBE;
        s64 linear = ATAN_LINEAR;

        cube = (cubic * cube >> 15) - (linear * ratio >> 15) + angle;
    }
    angle = cube * RADIANS_TO_TURN >> 16;
    if (y < 0)
        return -angle;
    return angle;
}

/* The division routine of IWRAM (hud_items.c calls it through the word at
 * gIwramDivide (0x030066F4)). The cartridge's BL here goes to 0x07F45D20, a
 * mirror of OAM where no code is stored (docs/NFSU2_DECOMPILATION.md, "A call
 * that leaves the cartridge"): it was built for the veneer at 0x08745D20,
 * 0x800000 further than a BL reaches, and that veneer's b was built for
 * 0x030066F4, out of reach too (model spec sections 8ey and 8fa). The name is
 * the one the listing gives the BL's target. */
extern s32 sub_07F45D20(s32 number, s32 divisor, s32 *remainder);

/* rom:0x142EF0 -- `velocity` (x, y) pushed back by the other body's: the
 * length of `axis` scales both velocities' sums of components (4.12),
 * their difference, doubled, is divided by the two masses' sum and
 * weighted by the other's, and the result, scaled by the length again
 * (2.14), taken off both components. Nothing in the cartridge calls it;
 * its third argument is not read. */
void Velocity_PushBackAlongAxis(s32 *axis, s32 *velocity, s32 unused, s32 *other, s32 mass,
                                s32 otherMass)
{
    s32 vx = velocity[0];
    s32 vy = velocity[1];
    s32 ox = other[0];
    s32 oy = other[1];
    s32 m = mass;
    s32 n = otherMass;
    s32 ax = axis[0];
    s32 length = axis[1];       /* matching: y read into the length's variable */
    s32 root;
    s32 along;
    s32 otherAlong;
    s32 impulse;

    root = SquareRoot(ax * ax + length * length);
    if (root == 0)
        root = 1;
    length = root;
    along = ((s64)vx * length >> 12) + ((s64)vy * length >> 12);
    otherAlong = ((s64)ox * length >> 12) + ((s64)oy * length >> 12);
    impulse = length * (sub_07F45D20((along - otherAlong) * 2, m + n,
                                     &gDivisionRemainder) * n) >> 14;
    velocity[0] = vx - impulse;
    velocity[1] = vy - impulse;
}

/* rom:0x143004 -- whether the segment `first` (x0, y0, x1, y1) crosses
 * `second` (u0, v0, u1, v1): the point where their lines meet is written
 * to `crossing` (x, y), then tested against both segments' bounding boxes,
 * edges included. Parallel lines are given a determinant of 1. The work is
 * in 64 bits; the temporary of the four swaps is 32 bits, as the
 * cartridge's. Called by the two routines after it. */
bool32 Segments_FindCrossing(const s32 *first, const s32 *second, s32 *crossing)
{
    s64 x0 = first[0];
    s64 y0 = first[1];
    s64 x1 = first[2];
    s64 y1 = first[3];
    s64 u0 = second[0];
    s64 v0 = second[1];
    s64 u1 = second[2];
    s64 v1 = second[3];
    s64 dv = v1 - v0;
    s64 dx = x1 - x0;
    s64 du;
    s64 dy;
    s64 denominator;
    s64 numerator;
    s32 swap;

    /* matching: the determinant in two statements, the second differences
     * worked out between them */
    denominator = dv * dx;
    du = u1 - u0;
    dy = y1 - y0;
    denominator -= du * dy;
    if (denominator == 0)
        denominator++;
    numerator = dx * (y0 - v0) - dy * (x0 - u0);
    crossing[0] = u0 + numerator * du / denominator;
    crossing[1] = v0 + numerator * dv / denominator;

    if (x0 > x1)
    {
        swap = x0;
        x0 = x1;
        x1 = swap;
    }
    if (y0 > y1)
    {
        swap = y0;
        y0 = y1;
        y1 = swap;
    }
    if (u0 > u1)
    {
        swap = u0;
        u0 = u1;
        u1 = swap;
    }
    if (v0 > v1)
    {
        swap = v0;
        v0 = v1;
        v1 = swap;
    }
    if (x0 <= crossing[0] && crossing[0] <= x1 && y0 <= crossing[1] && crossing[1] <= y1
        && u0 <= crossing[0] && crossing[0] <= u1 && v0 <= crossing[1] && crossing[1] <= v1)
        return TRUE;
    return FALSE;

}
