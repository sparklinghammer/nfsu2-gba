/* rom:0x143B18..0x143C24 -- the engine layer's trigonometry: a sine and a
 * cosine read from the table of half a turn at sSineTable (0x08757738) (a
 * turn is 0x4000, the values 1.14), and an arctangent of a vector in the same
 * angles by a cubic approximation. src/game/engine_turn.c reads the same
 * table in place. */
#include "global.h"
#include "fixed_math.h"

/* rom:0x143B18 -- the sine of `angle`.
 * matching: a return in each branch here, where the cosine below needs a
 * result variable, as when both are inlined side by side in the circle
 * test (engine_circle_box.c). */
s32 Math_Sin(s32 angle)
{
    u32 at = angle & (FULL_TURN - 1);

    if (at < HALF_TURN)
        return sSineTable[at];
    return -sSineTable[at - HALF_TURN];
}

/* rom:0x143B58 -- the cosine of `angle`: the sine a quarter turn on. */
s32 Math_Cos(s32 angle)
{
    u32 at = (angle + QUARTER_TURN) & (FULL_TURN - 1);
    s32 cosine;

    if (at < HALF_TURN)
        cosine = sSineTable[at];
    else
        cosine = -sSineTable[at - HALF_TURN];
    return cosine;
}

/* rom:0x143B9C -- the angle of the vector (x, y): 0 along +x, a quarter
 * turn along +y, negative for y below 0. The ratio r = (x - |y|) /
 * (x + |y|) (or (x + |y|) / (|y| - x) when x is negative), 1.15, is put
 * through atan(r) ~ 0.9817 r - 0.1963 r^3 from pi/4 (or 3 pi/4), and the
 * radians turned into angles. A zero divisor is taken as 1.
 * The ratio's 0x8001 (1.15 one plus a unit) is the cartridge's. */
s32 Math_ArcTangent(s32 y, s32 x)
{
    s32 size = y;
    s32 ratio;
    s32 angle;
    s32 cube;

    if (y < 0)
        size = -y;
    if (x >= 0)
    {
        s32 sum = x + size;

        if (sum == 0)
            sum = 1;
        ratio = (x - size) * 0x8001 / sum;
        angle = QUARTER_PI;
    }
    else
    {
        s32 difference = size - x;

        if (difference == 0)
            difference = 1;
        ratio = (x + size) * 0x8001 / difference;
        angle = THREE_QUARTER_PI;
    }
    cube = ratio * ratio >> 15;
    cube = cube * ratio >> 15;
    angle += (cube * ATAN_CUBE >> 15) - (ATAN_LINEAR * ratio >> 15);
    angle = RADIANS_TO_TURN * angle >> 16;
    if (y < 0)
        return -angle;
    return angle;
}
