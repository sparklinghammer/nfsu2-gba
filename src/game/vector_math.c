/* rom:0x12A9E0..0x12AC68 -- vectors and matrices of fixed-point numbers.
 *
 * Named by what they compute: each is the textbook routine. car_physics.c, just
 * before, has several of their bodies inlined (include/fixed_math.h); whether
 * the two were one source file is not known. */
#include "global.h"
#include "fixed_math.h"

/* rom:0x12A9E0 -- out = a - b. */
void Math_SubVector(struct Vec3 *out, const struct Vec3 *a, const struct Vec3 *b)
{
    out->x = a->x - b->x;
    out->y = a->y - b->y;
    out->z = a->z - b->z;
}

/* rom:0x12AA00 -- out = a + b. */
void Math_AddVector(struct Vec3 *out, const struct Vec3 *a, const struct Vec3 *b)
{
    out->x = a->x + b->x;
    out->y = a->y + b->y;
    out->z = a->z + b->z;
}

/* rom:0x12AA20 -- out = v times the matrix m, v as a row. */
void Math_MulVectorMatrix(struct Vec3 *out, const struct Vec3 *v, const s32 *m)
{
    out->x = FX_MUL(m[0], v->x) + FX_MUL(m[3], v->y) + FX_MUL(m[6], v->z);
    out->y = FX_MUL(m[1], v->x) + FX_MUL(m[4], v->y) + FX_MUL(m[7], v->z);
    out->z = FX_MUL(m[2], v->x) + FX_MUL(m[5], v->y) + FX_MUL(m[8], v->z);
}

/* rom:0x12AA88 -- out = v times a number. */
void Math_ScaleVector(struct Vec3 *out, const struct Vec3 *v, s32 scale)
{
    out->x = FX_MUL(v->x, scale);
    out->y = FX_MUL(v->y, scale);
    out->z = FX_MUL(v->z, scale);
}

/* rom:0x12AAA4 -- out = a cross b. */
void Math_CrossVector(struct Vec3 *out, const struct Vec3 *a, const struct Vec3 *b)
{
    out->x = FX_MUL(a->y, b->z) - FX_MUL(b->y, a->z);
    out->y = FX_MUL(a->z, b->x) - FX_MUL(b->z, a->x);
    out->z = FX_MUL(b->y, a->x) - FX_MUL(a->y, b->x);
}

/* rom:0x12AAF8 -- a dot b. */
s32 Math_DotVector(const struct Vec3 *a, const struct Vec3 *b)
{
    return FX_MUL(a->x, b->x) + FX_MUL(a->y, b->y) + FX_MUL(a->z, b->z);
}

/* rom:0x12AB20 -- about FX_ONE / value, from the reciprocal table: the value
 * is halved until it fits the table, and the answer shifted as often. */
s32 Math_Reciprocal(s32 value)
{
    s32 shift = 0;

    if (value < 0)
    {
        value = -value;
        while (value > RECIPROCAL_RANGE)
        {
            value >>= 1;
            shift++;
        }
        return -(sReciprocals[value >> 1] >> (shift + 1));
    }
    while (value > RECIPROCAL_RANGE)
    {
        value >>= 1;
        shift++;
    }
    return sReciprocals[value >> 1] >> (shift + 1);
}

/* rom:0x12AB74 -- where value lies in the table at sSineTable (rom:0x757738),
 * by halving the step from the middle; the answer is centred on 0. The table
 * is the sine over half a turn (fixed_math.h). Nothing calls it. */
s32 Math_SearchSineTable(s32 value)
{
    s32 at = 0x1000;
    u32 step = 0x800;
    s32 difference;

    do
    {
        difference = sSineTable[at] - value;
        if (difference == 0)
            step = 0;
        else if (difference < 0)
            at -= step;
        else
            at += step;
        step >>= 1;
    } while (step != 0);
    return at - 0x1000;
}

/* rom:0x12ABB8 -- out = v scaled to length 1, for four numbers. */
void Math_NormalizeVector4(s32 *out, const s32 *v)
{
    s32 scale;

    scale = Math_SquareRoot((FX_MUL(v[0], v[0]) + FX_MUL(v[1], v[1]) + FX_MUL(v[2], v[2])
                             + FX_MUL(v[3], v[3])) << FX_SHIFT);
    if (scale != 0)
        scale = sReciprocals[scale >> 1] >> 1;
    out[0] = FX_MUL(v[0], scale);
    out[1] = FX_MUL(v[1], scale);
    out[2] = FX_MUL(v[2], scale);
    out[3] = FX_MUL(v[3], scale);
}

/* rom:0x12AC30 -- m = a turn of angle about the vertical axis. */
void Math_MakeRotationY(s32 *m, s32 angle)
{
    s32 cosine = Math_Cos(angle * 4) >> 2;
    s32 sine = Math_Sin(angle * 4) >> 2;

    m[0] = cosine;
    m[1] = 0;
    m[2] = -sine;
    m[3] = 0;
    m[4] = FX_ONE;
    m[5] = 0;
    m[6] = sine;
    m[7] = 0;
    m[8] = cosine;
}
