/* rom:0x14D034..0x14D36C -- the ARM renderer's trigonometry and matrix
 * product: the angle of a vector by a cubic approximation, a sine and a
 * cosine read from the table of half a turn at sSineTable (0x08757738), the
 * three rotation matrices built from them, and the product of two rotations.
 * ARM C, compiled as render_reciprocal.c is (src/cflags.csv). Angles are in
 * 1/16384ths of a turn; sines and matrix entries are 1.14 fixed point (0x4000
 * is one). src/game/engine_trig.c and src/game/engine_matrix.c have the
 * engine layer's Thumb routines for the same work; the renderer's divide by
 * the table of reciprocals instead of calling a division. */
#include "global.h"
#include "render.h"
#include "fixed_math.h"

#define ONE                 0x4000
#define ONE_SHIFT           14

#define TABLE_LAST          0x7FFE      /* the table of reciprocals' last entry */

/* A rotation, by columns: m[column][row]. The transforms of the engine
 * layer (struct Matrix of src/game/engine_matrix.c) start with one.
 * matching: an array inside a structure. Reached through a pointer to
 * words, or to rows of three, the matrix product below keeps one pointer a
 * matrix where the cartridge adds the row's offset to the field's address. */
struct Rotation
{
    s32 m[3][3];
};

s32 Render_Sine(u32 angle);

/* rom:0x14D034 -- the angle of the vector (x, y): 0 along +x, a quarter
 * turn along +y, negative for y below 0. The routine of Math_ArcTangent
 * (src/game/engine_trig.c), but for its division: the ratio r = (x - |y|) /
 * (x + |y|) (or (x + |y|) / (|y| - x) when x is negative), 1.15, comes from
 * the table of reciprocals, the divisor kept from 1 to the table's last
 * entry. No routine of the renderer calls it; the game does, by its index
 * (src/game/track_path.c, src/game/world_helpers.c).
 * matching: the four constants in variables set before anything else, as
 * the cartridge loads them all first; written where they are used, two or
 * three are loaded there (216 bytes instead of 224). */
s32 Render_ArcTangent(s32 y, s32 x)
{
    s32 quarterPi = QUARTER_PI;
    s32 threeQuarterPi = THREE_QUARTER_PI;
    s32 cubic = ATAN_CUBE;
    s32 linear = ATAN_LINEAR;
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
            sum++;
        else if (sum > TABLE_LAST)
            sum = TABLE_LAST;
        ratio = Render_DivideLong8(x - size, sum) >> 1;
        angle = quarterPi;
    }
    else
    {
        s32 difference = size - x;

        if (difference == 0)
            difference++;
        else if (difference > TABLE_LAST)
            difference = TABLE_LAST;
        ratio = Render_DivideLong8(x + size, difference) >> 1;
        angle = threeQuarterPi;
    }
    cube = ratio * ratio >> 15;
    cube = cube * ratio >> 15;
    angle += (cubic * cube >> 15) - (linear * ratio >> 15);
    angle = RADIANS_TO_TURN * angle >> 16;
    if (y < 0)
        return -angle;
    return angle;
}

/* rom:0x14D114 -- the sine of angle: the table's entry over the first half
 * turn, its negation over the second. Written with the first half's case
 * first, as the cartridge orders them (the other way round the short case
 * becomes conditional instructions). */
s32 Render_Sine(u32 angle)
{
    angle &= ANGLE_MASK;
    if (angle < HALF_TURN)
        return sSineTable[angle];
    return -sSineTable[angle - HALF_TURN];
}

/* rom:0x14D150 -- the cosine: the sine a quarter turn on (a tail call). */
s32 Render_Cosine(u32 angle)
{
    return Render_Sine(angle + QUARTER_TURN);
}

/* rom:0x14D160 -- the rotation by angle about the x axis. */
void Render_RotationX(struct Rotation *rotation, u32 angle)
{
    s32 cosine = Render_Cosine(angle);
    s32 sine = Render_Sine(angle);

    rotation->m[0][0] = ONE;
    rotation->m[0][1] = 0;
    rotation->m[0][2] = 0;
    rotation->m[1][0] = 0;
    rotation->m[1][1] = cosine;
    rotation->m[1][2] = sine;
    rotation->m[2][0] = 0;
    rotation->m[2][1] = -sine;
    rotation->m[2][2] = cosine;
}

/* rom:0x14D1B8 -- about the y axis. */
void Render_RotationY(struct Rotation *rotation, u32 angle)
{
    s32 cosine = Render_Cosine(angle);
    s32 sine = Render_Sine(angle);

    rotation->m[0][0] = cosine;
    rotation->m[0][1] = 0;
    rotation->m[0][2] = -sine;
    rotation->m[1][0] = 0;
    rotation->m[1][1] = ONE;
    rotation->m[1][2] = 0;
    rotation->m[2][0] = sine;
    rotation->m[2][1] = 0;
    rotation->m[2][2] = cosine;
}

/* rom:0x14D210 -- about the z axis. */
void Render_RotationZ(struct Rotation *rotation, u32 angle)
{
    s32 cosine = Render_Cosine(angle);
    s32 sine = Render_Sine(angle);

    rotation->m[0][0] = cosine;
    rotation->m[0][1] = sine;
    rotation->m[0][2] = 0;
    rotation->m[1][0] = -sine;
    rotation->m[1][1] = cosine;
    rotation->m[1][2] = 0;
    rotation->m[2][0] = 0;
    rotation->m[2][1] = 0;
    rotation->m[2][2] = ONE;
}

/* rom:0x14D268 -- rotation followed by by, into out: each of rotation's
 * columns turned by by. The nine words of by are read first, so out may be
 * by; the columns go from the last to the first.
 * matching: by's words are declared row by row and read column by column;
 * the loop counts down with the test after the decrement. */
void Matrix_Multiply(const struct Rotation *rotation, const struct Rotation *by,
                     struct Rotation *out)
{
    s32 b00, b01, b02, b10, b11, b12, b20, b21, b22;
    s32 column;

    b00 = by->m[0][0];
    b10 = by->m[1][0];
    b20 = by->m[2][0];
    b01 = by->m[0][1];
    b11 = by->m[1][1];
    b21 = by->m[2][1];
    b02 = by->m[0][2];
    b12 = by->m[1][2];
    b22 = by->m[2][2];

    column = 3;
    while (column-- != 0)
    {
        s32 x = rotation->m[column][0];
        s32 y = rotation->m[column][1];
        s32 z = rotation->m[column][2];

        out->m[column][0] = (x * b00 + y * b10 + z * b20) >> ONE_SHIFT;
        out->m[column][1] = (x * b01 + y * b11 + z * b21) >> ONE_SHIFT;
        out->m[column][2] = (x * b02 + y * b12 + z * b22) >> ONE_SHIFT;
    }
}
