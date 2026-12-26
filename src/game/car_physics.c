/* rom:0x12A568..0x12A9E0 -- a car's rigid body: the grip of two wheels
 * applied to it, and its velocities from its momenta.
 *
 * Read by the shape of the arithmetic: the body keeps its momentum and
 * angular momentum and derives its velocity and angular velocity from them.
 * That the game means the fields so is a reading, not a capture.
 *
 * Car_ApplyWheelGrip (1,064 bytes) was matched in the
 * three-hundred-and-eightieth batch (docs/NFSU2_DECOMPILATION.md). What
 * the cartridge's code asked for:
 * - The spring's constant 0x1590 is a variable set before the loop: the
 *   cartridge loads it into a spill register at its use (it has no
 *   register of its own), which a constant written in the product does
 *   not give.
 * - The slip's length and its reciprocal are one variable: the root is
 *   copied out of r0 into r2, tested there, and the reciprocal comes back
 *   in r2. With a variable for each, or the call as the argument, the
 *   root stays in r0.
 * - The wheel's change of spin is a sum put in a variable, then scaled by
 *   the step in that variable.
 * - `load` is cleared at the top and is the 0 stored in the steering
 *   vector's y and in the sum of the spins.
 * - The 48 bytes between `slip` and `force` on the stack (sp+24 to sp+72)
 *   are never read nor written: unused locals the frame proves. */
#include "global.h"
#include "car_state.h"
#include "entity.h"
#include "cars.h"
#include "game_state.h"

/* Inline copies of the routines of vector_math.c, for this file, which has
 * their bodies in place of a call. matching: the cartridge has both, the
 * routines and these bodies; a body written out in place compiles to other
 * code than the inlined copy. Vec3_Scale is include/fixed_math.h's. */
static inline void Vec3_Sub(struct Vec3 *out, const struct Vec3 *a, const struct Vec3 *b)
{
    out->x = a->x - b->x;
    out->y = a->y - b->y;
    out->z = a->z - b->z;
}

/* out = a + b. */
static inline void Vec3_Add(struct Vec3 *out, const struct Vec3 *a, const struct Vec3 *b)
{
    out->x = a->x + b->x;
    out->y = a->y + b->y;
    out->z = a->z + b->z;
}

/* A vector turned by a 3 x 3 matrix in 1.12 (column by column). */
static inline void Vec3_MulMatrix(struct Vec3 *out, const struct Vec3 *v, const s32 *m)
{
    out->x = FX_MUL(m[0], v->x) + FX_MUL(m[3], v->y) + FX_MUL(m[6], v->z);
    out->y = FX_MUL(m[1], v->x) + FX_MUL(m[4], v->y) + FX_MUL(m[7], v->z);
    out->z = FX_MUL(m[2], v->x) + FX_MUL(m[5], v->y) + FX_MUL(m[8], v->z);
}

/* The cross product of two vectors in 1.12 fixed point. */
static inline void Vec3_Cross(struct Vec3 *out, const struct Vec3 *a, const struct Vec3 *b)
{
    out->x = FX_MUL(a->y, b->z) - FX_MUL(b->y, a->z);
    out->y = FX_MUL(a->z, b->x) - FX_MUL(b->z, a->x);
    out->z = FX_MUL(a->x, b->y) - FX_MUL(b->x, a->y);  /* not Math_CrossVector's order */
}

/* 1 / value by the reciprocal table, the value halved until the table
 * covers it. */
static inline s32 Fx_Reciprocal(s32 value)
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

#define WHEEL_RAISE 0x1590      /* how far an opponent's springs are always pressed: 27 cm */
#define FRAME_RATE_TEST 199     /* below or at it, wheel spin changes half as fast */

static inline void RigidBody_Update(struct RigidBody *body)
{
    Vec3_Scale(&body->velocity, &body->momentum, body->inverseMass);
    Vec3_Scale(&body->angularVelocity, &body->angularMomentum, body->inverseInertia);
}

/* rom:0x12A568 -- the grip of wheels 0 and 2 applied to the body for one
 * step. The first wheel's sideways axis turns with the steering; the
 * second's is the body's own.
 *
 * A tyre holds by an eighth of its slip, twice the player's share (Car_RunPhysics), up to a
 * slip of 0x8000, 51 m/s; past it the hold falls to half of what it had reached. The
 * springs' push and gripFactor should set that limit, but for every car they give more than
 * 0x8000. */
void Car_ApplyWheelGrip(s32 unused, struct Entity *entity, s32 step)
{
    struct Vec3 torque;
    struct Vec3 slip;
    struct Vec3 spare[4];
    struct Vec3 force;
    struct Vec3 pointVelocity;
    struct Vec3 bodyAxis;
    struct Vec3 axis;
    struct CarState *car;
    struct RigidBody *body;
    struct Wheel *wheel;
    s32 load;
    s32 shift;
    s32 i;
    s32 compression = WHEEL_RAISE;  /* matching: a variable set before the loop */

    car = entity->car;
    body = &car->body;
    load = 0;
    shift = 1;
    if (gFramePhase <= FRAME_RATE_TEST)
        shift = 2;
    bodyAxis.x = body->orientation[0];
    bodyAxis.y = body->orientation[1];
    bodyAxis.z = body->orientation[2];
    slip.x = Math_Cos(car->steering >> 9) >> 2;
    slip.y = load;
    slip.z = -Math_Sin(car->steering >> 9) >> 2;
    /* the steered sideways axis: (cos, 0, -sin) turned by the body, its y
     * term left out and one shift for each sum */
    axis.x = (body->orientation[0] * slip.x + body->orientation[6] * slip.z) >> FX_SHIFT;
    axis.y = (body->orientation[1] * slip.x + body->orientation[7] * slip.z) >> FX_SHIFT;
    axis.z = (body->orientation[2] * slip.x + body->orientation[8] * slip.z) >> FX_SHIFT;
    car->spinSum = load;
    for (i = 0; i < 4; i += 2)
    {
        wheel = &car->wheels[i];
        wheel->slip = 0;
        wheel->place.x = 0;
        Vec3_MulMatrix(&wheel->offset, &wheel->place, body->orientation);
        wheel->contact = wheel->offset;
        {
            s32 raise = car->wheels[0].radius - WHEEL_RAISE;

            wheel->contact.y += raise;
        }
        Vec3_Cross(&torque, &wheel->contact, &body->angularVelocity);
        Vec3_Add(&pointVelocity, &body->velocity, &torque);
        load = (wheel->stiffness * compression) >> 8;
        load += (pointVelocity.y * wheel->damping) >> 8;
        if (load < 0)
            load = 0;
        force.x = 0;
        force.y = 0;
        force.z = 0;
        slip.x = pointVelocity.x;
        slip.y = 0;
        slip.z = pointVelocity.z;
        slip.x += FX_MUL(wheel->spin >> 8, axis.z);
        slip.z += FX_MUL(-axis.x, wheel->spin >> 8);
        {
            s32 squared = slip.x * slip.x + slip.z * slip.z;

            if (squared != 0)
            {
                s32 limit;

                wheel->slip = squared >> 8;
                limit = (load * wheel->gripFactor) >> 6;
                if (limit > 0x8000)
                    limit = 0x8000;
                if (squared > limit * limit)
                {
                    s32 strength = limit >> 4;

                    if (squared != 0)
                    {
                        /* matching: the root and its reciprocal in one variable */
                        s32 scale = Math_SquareRoot(squared);

                        scale = Fx_Reciprocal(scale);
                        slip.x = FX_MUL(slip.x, scale);
                        slip.z = FX_MUL(slip.z, scale);
                    }
                    force.x = FX_MUL(slip.x, -strength);
                    force.z = FX_MUL(slip.z, -strength);
                }
                else
                {
                    force.x = (-slip.x << 4) >> 7;
                    force.z = (-slip.z << 4) >> 7;
                }
                {
                    /* matching: the sum in a variable, scaled in place */
                    s32 turn = FX_MUL(axis.z, force.x) + FX_MUL(-axis.x, force.z);

                    turn = turn * step >> shift;
                    wheel->spin += turn;
                }
            }
        }
        Vec3_Scale(&force, &force, step);
        Vec3_Add(&body->momentum, &body->momentum, &force);
        Vec3_Cross(&torque, &wheel->contact, &force);
        Vec3_Sub(&body->angularMomentum, &body->angularMomentum, &torque);
        car->spinSum += wheel->spin;
        axis = bodyAxis;
    }
    RigidBody_Update(body);
}

/* rom:0x12A990 -- the body's velocity and angular velocity from its
 * momentum and angular momentum. */
void Body_UpdateVelocities(struct RigidBody *body)
{
    RigidBody_Update(body);
}
