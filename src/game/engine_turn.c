/* rom:0x143EFC..0x14402C -- the engine layer's turn of a 2D vector by an
 * angle, read from the sine table of half a turn at sSineTable (0x08757738)
 * (a turn is 0x4000, the values 1.14), and a 3D vector made unit length. */
#include "global.h"
#include "engine_root.h"
#include "fixed_math.h"
#include "geometry.h"

/* The sine of `angle`: the table gives half a turn, the other half is
 * its negative. */
static inline s32 Sine(u32 angle)
{
    s32 sine;

    angle &= FULL_TURN - 1;
    if (angle < HALF_TURN)
        sine = sSineTable[angle];
    else
        sine = -sSineTable[angle - HALF_TURN];
    return sine;
}

/* rom:0x143EFC -- (x, y) turned by `angle`, written to out[0] and
 * out[1]. */
void Math_Turn(s32 x, s32 y, u32 angle, struct Point2 *out)
{
    s32 cosine = Sine(angle + QUARTER_TURN);
    s32 sine = Sine(angle);

    out->x = (x * cosine + y * sine) >> 14;
    out->z = (-sine * x + y * cosine) >> 14;
}

/* rom:0x143FA0 -- a vector of three words scaled to length 1 in 1.14. */
void Vector_Normalize14(struct Vec3 *vector)
{
    s32 x = vector->x;
    s32 y = vector->y;
    s32 z = vector->z;
    s32 length = SquareRoot(x * x + y * y + z * z);

    if (length == 0)
        length = 1;
    vector->x = (x << 14) / length;
    vector->y = (y << 14) / length;
    vector->z = (z << 14) / length;
}
