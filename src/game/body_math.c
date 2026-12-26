/* rom:0x129454..0x129D9C -- a body's motion in the car physics' stretch the listing has
 * not split (0x08127AB4..0x0812A568, car_physics.c after it). Body_Step and Body_SetUp
 * call the quaternion functions; nothing calls Body_BounceOffNormal by `bl` or by a
 * pointer.
 *
 * Body_BounceOffNormal bounces a body off a wall: when its velocity (the body's
 * velocityX and velocityZ, in the ground plane) goes into the wall (its dot * product
 * with the wall's normal, each term in 1/64ths, is negative), 19/1024 of that part of
 * it, times the normal, is given back. The cartridge sets the y of four local vectors
 * and the x and z of a fifth to 0 and works out the offset from the body to the point,
 * none of which it reads again; they are kept, as the cartridge has them.
 *
 * Quat_Multiply multiplies two rotations held as quaternions (x, y, z, w in 1/4096ths),
 * Quat_ToMatrix turns one into its 3x3 matrix, from the doubled x, y and z, and
 * Quat_FromMatrix does the reverse (from the trace when it is large enough, else from
 * the largest of the diagonal), with a square root (Math_SquareRoot) and
 * vector_math.c's Math_Reciprocal held in place. Vector_Normalize makes a vector one
 * long and returns its length. Body_Step moves a rigid body on by a step (position,
 * orientation as a quaternion turned by half its angular velocity and made one long
 * again, its matrix, then car_physics.c's Body_UpdateVelocities held in place).
 * Body_SetUp sets a body up: at a place, still, turned about the vertical by an angle
 * (a rotation matrix from a cosine and a sine, its quaternion, made one long), with
 * three times the mass given and the model's inertia (inertia), each kept with its
 * inverse. Readings by the code: the arithmetic is that of quaternions,
 * which turn the cars (Body_Step). */
#include "global.h"
#include "entity.h"
#include "car_state.h"
#include "cars.h"

#define BOUNCE      19          /* in 1/1024ths */

/* rom:0x129454 -- a body bounced off a wall: when its velocity runs into the
 * normal at `point`, -19/1024 of that component is added along the normal. */
void Body_BounceOffNormal(struct Entity *body, const struct Vec3 *point, const struct Vec3 *normal)
{
    /* matching: zeroed and never read; the cartridge stores these zeros into its frame */
    struct Vec3 unusedFirst;
    struct Vec3 velocity;
    struct Vec3 offset;
    struct Vec3 push;
    /* matching: zeroed and never read; the cartridge stores these zeros into its frame */
    struct Vec3 unusedLast;
    s32 along;

    unusedFirst.y = 0;
    velocity.y = 0;
    offset.y = 0;
    push.y = 0;
    unusedLast.x = 0;
    unusedLast.z = 0;
    offset.x = point->x - body->x;
    offset.z = point->z - body->z;
    velocity.x = 0;
    velocity.z = 0;
    velocity.x += body->velocityX;
    velocity.z += body->velocityZ;
    along = ((normal->x * velocity.x) >> 6) + ((normal->z * velocity.z) >> 6);
    if (along < 0)
    {
        /* matching: the factor in a variable keeps agbcc's `muls` (the
         * cartridge's), the result in its own variable keeps its register. */
        s32 bounce = -BOUNCE;
        s32 impulse = (along * bounce) >> 10;

        push.x = (normal->x * impulse) >> 12;
        push.z = (impulse * normal->z) >> 12;
        body->velocityX += push.x;
        body->velocityZ += push.z;
    }
}

/* rom:0x1294E4 -- the product of two rotations. */
void Quat_Multiply(struct Quaternion *out, const struct Quaternion *a, const struct Quaternion *b)
{
    struct Quaternion r;

    r.x = FX_MUL(a->w, b->x) + FX_MUL(a->x, b->w) + FX_MUL(a->y, b->z) - FX_MUL(a->z, b->y);
    r.y = FX_MUL(a->w, b->y) + FX_MUL(a->y, b->w) + FX_MUL(a->z, b->x) - FX_MUL(a->x, b->z);
    r.z = FX_MUL(a->w, b->z) + FX_MUL(a->z, b->w) + FX_MUL(a->x, b->y) - FX_MUL(a->y, b->x);
    r.w = FX_MUL(a->w, b->w) - FX_MUL(a->x, b->x) - FX_MUL(a->y, b->y) - FX_MUL(a->z, b->z);
    *out = r;
}

/* rom:0x1295A4 -- a rotation's matrix from its quaternion. */
void Quat_ToMatrix(s32 *m, const struct Quaternion *q)
{
    struct Vec3 xs;
    struct Vec3 ys;
    struct Vec3 zs;
    struct Vec3 ws;
    struct Vec3 twice;

    twice.x = q->x * 2;
    twice.y = q->y * 2;
    twice.z = q->z * 2;
    xs.x = FX_MUL(q->x, twice.x);
    xs.y = FX_MUL(q->x, twice.y);
    xs.z = FX_MUL(q->x, twice.z);
    ys.y = FX_MUL(q->y, twice.y);
    ys.z = FX_MUL(q->y, twice.z);
    zs.z = FX_MUL(q->z, twice.z);
    ws.x = FX_MUL(q->w, twice.x);
    ws.y = FX_MUL(q->w, twice.y);
    ws.z = FX_MUL(q->w, twice.z);
    m[0] = FX_ONE - (ys.y + zs.z);
    m[1] = xs.y - ws.z;
    m[2] = xs.z + ws.y;
    m[3] = xs.y + ws.z;
    m[4] = FX_ONE - (xs.x + zs.z);
    m[5] = ys.z - ws.x;
    m[6] = xs.z - ws.y;
    m[7] = ys.z + ws.x;
    m[8] = FX_ONE - (xs.x + ys.y);
}

extern const struct Vec3 sQuatNextAxes;

/* vector_math.c's Math_Reciprocal, held in place: 1/value from the table. */
static inline s32 Reciprocal(s32 value)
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

/* rom:0x129678 -- a rotation's quaternion from its 3x3 matrix: from the
 * trace when it is large enough, else from the largest of the diagonal. */
void Quat_FromMatrix(struct Quaternion *q, const s32 *m)
{
    struct Vec3 unusedAxes = sQuatNextAxes;   /* copied, not read again */
    s32 trace = m[0] + m[4] + m[8] + FX_ONE;
    s32 s;

    if (trace > 64)
    {
        /* matching: this branch's root is a variable of its own; shared
         * with the other branches' s it takes their register. */
        s32 root = Math_SquareRoot(trace << 6) << 3;

        q->w = root >> 1;
        root = Reciprocal(root) >> 1;
        q->x = FX_MUL(m[7] - m[5], root);
        q->y = FX_MUL(m[2] - m[6], root);
        q->z = FX_MUL(m[3] - m[1], root);
    }
    else if (m[0] > m[4] && m[0] > m[8])
    {
        s = Math_SquareRoot(FX_ONE + m[0] - m[4] - m[8]) << 6;
        q->x = s >> 1;
        if (s != 0)
            s = Reciprocal(s) >> 1;
        q->y = FX_MUL(m[3] + m[1], s);
        q->z = FX_MUL(m[2] + m[6], s);
        q->w = FX_MUL(m[7] - m[5], s);
    }
    else if (m[4] > m[8])
    {
        s = Math_SquareRoot(FX_ONE + m[4] - m[0] - m[8]) << 6;
        q->y = s >> 1;
        if (s != 0)
            s = Reciprocal(s) >> 1;
        q->x = FX_MUL(m[3] + m[1], s);
        q->z = FX_MUL(m[7] + m[5], s);
        q->w = FX_MUL(m[2] - m[6], s);
    }
    else
    {
        s = Math_SquareRoot(FX_ONE + m[8] - m[0] - m[4]) << 6;
        q->z = s >> 1;
        if (s != 0)
            s = Reciprocal(s) >> 1;
        q->x = FX_MUL(m[2] + m[6], s);
        q->y = FX_MUL(m[7] + m[5], s);
        q->w = FX_MUL(m[3] - m[1], s);
    }
}

/* rom:0x129938 -- a vector made one long; its length returned. */
s32 Vector_Normalize(struct Vec3 *v)
{
    s32 length = Math_SquareRoot(v->x * v->x + v->y * v->y + v->z * v->z);

    if (length != 0)
    {
        s32 inverse = Reciprocal(length);

        v->x = FX_MUL(inverse, v->x);
        v->y = FX_MUL(inverse, v->y);
        v->z = FX_MUL(v->z, inverse);
    }
    return length;
}

/* A quaternion made one long again (its length's inverse from the table
 * directly: a turn's length stays near one). */
static inline void Quaternion_Normalise(struct Quaternion *q)
{
    s32 length = Math_SquareRoot((FX_MUL(q->x, q->x) + FX_MUL(q->y, q->y)
                               + FX_MUL(q->z, q->z) + FX_MUL(q->w, q->w)) << 12);
    s32 inverse = length;

    if (length != 0)
        inverse = sReciprocals[length >> 1] >> 1;
    q->x = FX_MUL(q->x, inverse);
    q->y = FX_MUL(q->y, inverse);
    q->z = FX_MUL(q->z, inverse);
    q->w = FX_MUL(q->w, inverse);
}

/* rom:0x1299E4 -- a rigid body moved on by a step: its position by its
 * velocity, its orientation by its angular velocity (the quaternion turned,
 * made one long again and its matrix rebuilt), then car_physics.c's
 * Body_UpdateVelocities held in place (its velocities from its momenta). */
void Body_Step(struct RigidBody *body, s32 step)
{
    struct Quaternion *turn;

    body->position.x += FX_MUL(body->velocity.x, step);
    body->position.y += FX_MUL(body->velocity.y, step);
    body->position.z += FX_MUL(body->velocity.z, step);
    body->spin.w = 0;
    body->spin.x = body->angularVelocity.x >> 1;
    body->spin.y = body->angularVelocity.y >> 1;
    body->spin.z = body->angularVelocity.z >> 1;
    turn = &body->turn;
    Quat_Multiply(&body->spin, turn, &body->spin);
    body->turn.x += FX_MUL(body->spin.x, step);
    body->turn.y += FX_MUL(body->spin.y, step);
    body->turn.z += FX_MUL(body->spin.z, step);
    body->turn.w += FX_MUL(body->spin.w, step);
    Quaternion_Normalise(turn);
    Quat_ToMatrix(body->orientation, turn);
    Vec3_Scale(&body->velocity, &body->momentum, body->inverseMass);
    Vec3_Scale(&body->angularVelocity, &body->angularMomentum, body->inverseInertia);
}

/* What Body_SetUp reads of its fourth argument. */
struct BodyModel
{
    u8 unknown_00[0xC4];
    s32 inertia;                /* +0xC4 */
};

/* rom:0x129B6C -- a rigid body set up: at a place, still, turned by an
 * angle about the vertical, with a mass (three times the one given) and
 * the model's inertia, both kept with their inverses. */
void Body_SetUp(struct RigidBody *body, const struct Vec3 *place, s32 angle,
                const struct BodyModel *model, s32 mass)
{
    struct Transform rotation;
    s32 index;
    s32 cosine;
    s32 sine;
    struct Quaternion *turn;

    body->position = *place;
    body->momentum = sZeroVector;
    body->angularMomentum = sZeroVector;
    index = (angle >> 10) << 2;
    cosine = Math_Cos(index) >> 2;
    sine = Math_Sin(index) >> 2;
    rotation.m[0] = cosine;
    rotation.m[1] = 0;
    rotation.m[2] = -sine;
    rotation.m[3] = 0;
    rotation.m[4] = FX_ONE;
    rotation.m[5] = 0;
    rotation.m[6] = sine;
    rotation.m[7] = 0;
    rotation.m[8] = cosine;
    turn = &body->turn;
    Quat_FromMatrix(turn, rotation.m);
    Quaternion_Normalise(turn);
    Quat_ToMatrix(body->orientation, turn);
    body->mass = mass * 3;
    body->inverseMass = Reciprocal(body->mass);
    body->inertia = model->inertia;
    body->inverseInertia = Reciprocal(body->inertia);
    body->velocity = sZeroVector;
    body->angularVelocity = sZeroVector;
    body->spin.w = 0;
    body->spin.x = 0;
    body->spin.y = 0;
    body->spin.z = 0;
    body->driveScale = gDriveScale;
}
