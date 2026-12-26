/* rom:0x1443E8..0x144CC8 -- the engine layer's 3 x 4 transforms: a rotation
 * in 1.14 fixed point (0x4000 is 1.0) kept by columns, and a translation.
 * Built from three angles, from three axes, as one turn about X, Y or Z, as a
 * move or a scale; multiplied (the rotations composed, the translations
 * added), added and subtracted; and applied to one vector or to a list of
 * them, with or without the translation. The angles are those of the engine's
 * sine and cosine (Math_Sin (rom:0x143B18) and Math_Cos (rom:0x143B58), a
 * turn is 0x4000). */
#include "global.h"
#include "fixed_math.h"
#include "memory.h"
#include "geometry.h"

#define ONE                 0x4000          /* 1.0 in 1.14 */

/* A turn of `angle` about X. Written once and inlined by Matrix_FromAngles
 * (rom:0x1443E8) and Matrix_TurnX (rom:0x1447B0), as are the two after it. */
static inline void RotationX(struct Transform *matrix, s32 angle)
{
    matrix->m[0] = ONE;
    matrix->m[1] = 0;
    matrix->m[2] = 0;
    matrix->m[3] = 0;
    matrix->m[4] = Math_Cos(angle);
    matrix->m[5] = Math_Sin(angle);
    matrix->m[6] = 0;
    matrix->m[7] = -Math_Sin(angle);
    matrix->m[8] = Math_Cos(angle);
    matrix->x = 0;
    matrix->y = 0;
    matrix->z = 0;
}

/* A turn of `angle` about Y. */
static inline void RotationY(struct Transform *matrix, s32 angle)
{
    matrix->m[0] = Math_Cos(angle);
    matrix->m[1] = 0;
    matrix->m[2] = -Math_Sin(angle);
    matrix->m[3] = 0;
    matrix->m[4] = ONE;
    matrix->m[5] = 0;
    matrix->m[6] = Math_Sin(angle);
    matrix->m[7] = 0;
    matrix->m[8] = Math_Cos(angle);
    matrix->x = 0;
    matrix->y = 0;
    matrix->z = 0;
}

/* A turn of `angle` about Z. */
static inline void RotationZ(struct Transform *matrix, s32 angle)
{
    matrix->m[0] = Math_Cos(angle);
    matrix->m[1] = Math_Sin(angle);
    matrix->m[2] = 0;
    matrix->m[3] = -Math_Sin(angle);
    matrix->m[4] = Math_Cos(angle);
    matrix->m[5] = 0;
    matrix->m[6] = 0;
    matrix->m[7] = 0;
    matrix->m[8] = ONE;
    matrix->x = 0;
    matrix->y = 0;
    matrix->z = 0;
}

/* `matrix` then `by`: each of matrix's columns turned by by's rotation, the
 * translations added. Inlined by Matrix_MultiplyInPlace (rom:0x1444C8);
 * Matrix_MultiplyInto (rom:0x144604) is the same written out. */
static inline void Multiply(const struct Transform *matrix, const struct Transform *by,
                            struct Transform *out)
{
    s32 b0, b1, b2, b3, b4, b5, b6, b7, b8;
    s32 x;
    s32 y;
    s32 z;

    b0 = by->m[0];
    b3 = by->m[3];
    b6 = by->m[6];
    b1 = by->m[1];
    b4 = by->m[4];
    b7 = by->m[7];
    b2 = by->m[2];
    b5 = by->m[5];
    b8 = by->m[8];

    x = matrix->m[0];
    y = matrix->m[1];
    z = matrix->m[2];
    out->m[0] = (x * b0 + b3 * y + b6 * z) >> 14;
    out->m[1] = (b1 * x + y * b4 + z * b7) >> 14;
    out->m[2] = (x * b2 + y * b5 + z * b8) >> 14;
    x = matrix->m[3];
    y = matrix->m[4];
    z = matrix->m[5];
    out->m[3] = (x * b0 + b3 * y + b6 * z) >> 14;
    out->m[4] = (b1 * x + y * b4 + z * b7) >> 14;
    out->m[5] = (x * b2 + y * b5 + z * b8) >> 14;
    x = matrix->m[6];
    y = matrix->m[7];
    z = matrix->m[8];
    out->m[6] = (x * b0 + b3 * y + b6 * z) >> 14;
    out->m[7] = (b1 * x + y * b4 + z * b7) >> 14;
    out->m[8] = (x * b2 + y * b5 + z * b8) >> 14;
    out->x = matrix->x + by->x;
    out->y = matrix->y + by->y;
    out->z = matrix->z + by->z;
}

/* rom:0x1443E8 -- the transform of three angles: a turn about X, then
 * about Y, then about Z. */
void Matrix_FromAngles(struct Transform *matrix, const struct Vec3 *angles)
{
    struct Transform turnY;
    struct Transform turnZ;

    RotationX(matrix, angles->x);
    RotationY(&turnY, angles->y);
    RotationZ(&turnZ, angles->z);
    Matrix_MultiplyInPlace(matrix, &turnY);
    Matrix_MultiplyInPlace(matrix, &turnZ);
}

/* rom:0x1444C8 -- `matrix` followed by `by`, in place. */
void Matrix_MultiplyInPlace(struct Transform *matrix, const struct Transform *by)
{
    struct Transform result;

    Multiply(matrix, by, &result);
    Memory_Copy(matrix, &result, sizeof(result), BY_WORDS);
}

/* rom:0x144604 -- `matrix` followed by `by`, into `out`.
 * matching: Multiply written out; called through the helper, agbcc lays
 * the five values it keeps on the stack in another order. */
void Matrix_MultiplyInto(const struct Transform *matrix, const struct Transform *by,
                         struct Transform *out)
{
    s32 b0, b1, b2, b3, b4, b5, b6, b7, b8;
    s32 x;
    s32 y;
    s32 z;

    b0 = by->m[0];
    b3 = by->m[3];
    b6 = by->m[6];
    b1 = by->m[1];
    b4 = by->m[4];
    b7 = by->m[7];
    b2 = by->m[2];
    b5 = by->m[5];
    b8 = by->m[8];

    x = matrix->m[0];
    y = matrix->m[1];
    z = matrix->m[2];
    out->m[0] = (x * b0 + b3 * y + b6 * z) >> 14;
    out->m[1] = (b1 * x + y * b4 + z * b7) >> 14;
    out->m[2] = (x * b2 + y * b5 + z * b8) >> 14;
    x = matrix->m[3];
    y = matrix->m[4];
    z = matrix->m[5];
    out->m[3] = (x * b0 + b3 * y + b6 * z) >> 14;
    out->m[4] = (b1 * x + y * b4 + z * b7) >> 14;
    out->m[5] = (x * b2 + y * b5 + z * b8) >> 14;
    x = matrix->m[6];
    y = matrix->m[7];
    z = matrix->m[8];
    out->m[6] = (x * b0 + b3 * y + b6 * z) >> 14;
    out->m[7] = (b1 * x + y * b4 + z * b7) >> 14;
    out->m[8] = (x * b2 + y * b5 + z * b8) >> 14;
    out->x = matrix->x + by->x;
    out->y = matrix->y + by->y;
    out->z = matrix->z + by->z;
}

/* rom:0x14475C -- the identity. */
void Matrix_SetIdentity(struct Transform *matrix)
{
    matrix->m[0] = ONE;
    matrix->m[1] = 0;
    matrix->m[2] = 0;
    matrix->m[3] = 0;
    matrix->m[4] = ONE;
    matrix->m[5] = 0;
    matrix->m[6] = 0;
    matrix->m[7] = 0;
    matrix->m[8] = ONE;
    matrix->x = 0;
    matrix->y = 0;
    matrix->z = 0;
}

/* rom:0x14477C -- the rotation whose columns are the axes `x`, `y` and
 * `z`, without translation. */
void Matrix_FromAxes(struct Transform *matrix, const struct Vec3 *x, const struct Vec3 *y,
                     const struct Vec3 *z)
{
    matrix->m[0] = x->x;
    matrix->m[1] = x->y;
    matrix->m[2] = x->z;
    matrix->m[3] = y->x;
    matrix->m[4] = y->y;
    matrix->m[5] = y->z;
    matrix->m[6] = z->x;
    matrix->m[7] = z->y;
    matrix->m[8] = z->z;
    matrix->x = 0;
    matrix->y = 0;
    matrix->z = 0;
}

/* rom:0x1447B0 -- a turn about X. */
void Matrix_TurnX(struct Transform *matrix, s32 angle)
{
    RotationX(matrix, angle);
}

/* rom:0x1447F4 -- a turn about Y. */
void Matrix_TurnY(struct Transform *matrix, s32 angle)
{
    RotationY(matrix, angle);
}

/* rom:0x144838 -- a turn about Z. */
void Matrix_TurnZ(struct Transform *matrix, s32 angle)
{
    RotationZ(matrix, angle);
}

/* rom:0x14487C -- a move by `offset`. */
void Matrix_Move(struct Transform *matrix, const struct Vec3 *offset)
{
    matrix->m[0] = ONE;
    matrix->m[1] = 0;
    matrix->m[2] = 0;
    matrix->m[3] = 0;
    matrix->m[4] = ONE;
    matrix->m[5] = 0;
    matrix->m[6] = 0;
    matrix->m[7] = 0;
    matrix->m[8] = ONE;
    matrix->x = offset->x;
    matrix->y = offset->y;
    matrix->z = offset->z;
}

/* rom:0x1448A4 -- the translation set, the rotation kept. */
void Matrix_SetTranslation(struct Transform *matrix, const struct Vec3 *offset)
{
    matrix->x = offset->x;
    matrix->y = offset->y;
    matrix->z = offset->z;
}

/* rom:0x1448B4 -- a scale along each axis. */
void Matrix_Scale(struct Transform *matrix, const struct Vec3 *scale)
{
    matrix->m[0] = scale->x;
    matrix->m[1] = 0;
    matrix->m[2] = 0;
    matrix->m[3] = 0;
    matrix->m[4] = scale->y;
    matrix->m[5] = 0;
    matrix->m[6] = 0;
    matrix->m[7] = 0;
    matrix->m[8] = scale->z;
    matrix->x = 0;
    matrix->y = 0;
    matrix->z = 0;
}

/* rom:0x1448D8 -- `source`'s rotation copied, the translation kept. */
void Matrix_CopyRotation(struct Transform *matrix, const struct Transform *source)
{
    Memory_Copy(matrix, source, sizeof(matrix->m), BY_WORDS);
}

/* rom:0x1448E8 -- `other` added, element by element. */
void Matrix_Add(struct Transform *matrix, const struct Transform *other)
{
    matrix->m[0] += other->m[0];
    matrix->m[1] += other->m[1];
    matrix->m[2] += other->m[2];
    matrix->m[3] += other->m[3];
    matrix->m[4] += other->m[4];
    matrix->m[5] += other->m[5];
    matrix->m[6] += other->m[6];
    matrix->m[7] += other->m[7];
    matrix->m[8] += other->m[8];
    matrix->x += other->x;
    matrix->y += other->y;
    matrix->z += other->z;
}

/* rom:0x14494C -- `other` subtracted, element by element. */
void Matrix_Subtract(struct Transform *matrix, const struct Transform *other)
{
    matrix->m[0] -= other->m[0];
    matrix->m[1] -= other->m[1];
    matrix->m[2] -= other->m[2];
    matrix->m[3] -= other->m[3];
    matrix->m[4] -= other->m[4];
    matrix->m[5] -= other->m[5];
    matrix->m[6] -= other->m[6];
    matrix->m[7] -= other->m[7];
    matrix->m[8] -= other->m[8];
    matrix->x -= other->x;
    matrix->y -= other->y;
    matrix->z -= other->z;
}

/* rom:0x1449B0 -- `vector` turned and moved. */
void Math_TransformVector(const struct Transform *matrix, const struct Vec3 *vector,
                          struct Vec3 *out)
{
    s32 x = vector->x;
    s32 y = vector->y;
    s32 z = vector->z;

    out->x = ((matrix->m[0] * x + matrix->m[3] * y + matrix->m[6] * z) >> 14)
             + matrix->x;
    out->y = ((matrix->m[1] * x + matrix->m[4] * y + matrix->m[7] * z) >> 14)
             + matrix->y;
    out->z = ((matrix->m[2] * x + matrix->m[5] * y + matrix->m[8] * z) >> 14)
             + matrix->z;
}

/* rom:0x144A08 -- `count` vectors turned and moved, `in` to `out`. */
void Matrix_TransformVectors(const struct Transform *matrix, const struct Vec3 *in,
                             struct Vec3 *out, s32 count)
{
    s32 m0 = matrix->m[0];
    s32 m1 = matrix->m[1];
    s32 m2 = matrix->m[2];
    s32 m3 = matrix->m[3];
    s32 m4 = matrix->m[4];
    s32 m5 = matrix->m[5];
    s32 m6 = matrix->m[6];
    s32 m7 = matrix->m[7];
    s32 m8 = matrix->m[8];
    s32 tx = matrix->x;
    s32 ty = matrix->y;
    s32 tz = matrix->z;
    s32 i;

    for (i = 0; i != count; i++)
    {
        s32 x = in->x;
        s32 y = in->y;
        s32 z = in->z;

        out->x = ((x * m0 + y * m3 + z * m6) >> 14) + tx;
        out->y = ((x * m1 + y * m4 + z * m7) >> 14) + ty;
        out->z = ((x * m2 + y * m5 + z * m8) >> 14) + tz;
        in++;
        out++;
    }
}

/* rom:0x144ACC -- `vector` turned only. */
void Matrix_RotateVector(const struct Transform *matrix, const struct Vec3 *vector,
                         struct Vec3 *out)
{
    s32 x = vector->x;
    s32 y = vector->y;
    s32 z = vector->z;

    out->x = (matrix->m[0] * x + matrix->m[3] * y + matrix->m[6] * z) >> 14;
    out->y = (matrix->m[1] * x + matrix->m[4] * y + matrix->m[7] * z) >> 14;
    out->z = (matrix->m[2] * x + matrix->m[5] * y + matrix->m[8] * z) >> 14;
}

/* rom:0x144B18 -- `count` vectors turned only. */
void Matrix_RotateVectors(const struct Transform *matrix, const struct Vec3 *in, struct Vec3 *out,
                          s32 count)
{
    s32 m0 = matrix->m[0];
    s32 m1 = matrix->m[1];
    s32 m2 = matrix->m[2];
    s32 m3 = matrix->m[3];
    s32 m4 = matrix->m[4];
    s32 m5 = matrix->m[5];
    s32 m6 = matrix->m[6];
    s32 m7 = matrix->m[7];
    s32 m8 = matrix->m[8];
    s32 i = 0;

    while (i != count)
    {
        s32 x = in->x;
        s32 y = in->y;
        s32 z = in->z;

        out->x = (x * m0 + y * m3 + m6 * z) >> 14;
        out->y = (x * m1 + y * m4 + m7 * z) >> 14;
        out->z = (x * m2 + y * m5 + m8 * z) >> 14;
        in++;
        out++;
        i++;
    }
}

/* rom:0x144BC0 -- `vector` moved by the translation first, then turned;
 * only the result's x and z are written (to `out`). */
void Matrix_MoveThenRotateXZ(const struct Transform *matrix, const struct Vec3 *vector,
                             struct Point2 *out)
{
    s32 x = vector->x + matrix->x;
    s32 y = vector->y + matrix->y;
    s32 z = vector->z + matrix->z;

    out->x = (matrix->m[0] * x + matrix->m[3] * y + matrix->m[6] * z) >> 14;
    out->z = (matrix->m[2] * x + matrix->m[5] * y + matrix->m[8] * z) >> 14;
}

/* rom:0x144C04 -- `count` vectors moved by the translation, then turned. */
void Matrix_MoveThenRotateVectors(const struct Transform *matrix, const struct Vec3 *in,
                                  struct Vec3 *out, s32 count)
{
    s32 m0 = matrix->m[0];
    s32 m1 = matrix->m[1];
    s32 m2 = matrix->m[2];
    s32 m3 = matrix->m[3];
    s32 m4 = matrix->m[4];
    s32 m5 = matrix->m[5];
    s32 m6 = matrix->m[6];
    s32 m7 = matrix->m[7];
    s32 m8 = matrix->m[8];
    s32 tx = matrix->x;
    s32 ty = matrix->y;
    s32 tz = matrix->z;
    s32 i;

    for (i = 0; i != count; i++)
    {
        s32 x = in->x + tx;
        s32 y = in->y + ty;
        s32 z = in->z + tz;

        out->x = (x * m0 + y * m3 + z * m6) >> 14;
        out->y = (x * m1 + y * m4 + z * m7) >> 14;
        out->z = (x * m2 + y * m5 + z * m8) >> 14;
        in++;
        out++;
    }
}
