/* rom:0x129D9C..0x12A424 -- a car's frame of physics: its wheels on the
 * track. race_progress.c's Car_SettleInPlace calls it with a step (0x800);
 * wall_ahead.c, after it, finds the wall it pushes the car off.
 *
 * The y axis points down. A body more than 0x800 (10 cm) below its node's ground
 * (Ground_GetHeight) and still falling loses nine tenths of its fall: its velocity is
 * taken from its momentum. The steering's direction is the car's steering (an
 * angle, shifted by 9 in gear 0, else by 8) turned into the body's frame; the
 * rear wheels (2 and 3) take the body's own axis instead. For each wheel: its
 * place turned with the body; the sector under it found by the IWRAM
 * renderer's sector search (the world's searchX to searchZ and lastSector), or the
 * car's node; its depth under the ground (the first wheel's radius added for
 * all four, as the cartridge reads it; a depth past 0x8000 is measured again
 * on the car's node), the highest and lowest kept. A wheel that touches pushes
 * the body straight up by its depth (stiffness) and the speed of its point along the
 * node's normal (Sector_GetGroundNode, made to point down; damping, 10 less when that
 * point rises), and holds it against its slip (the point's speed on the ground plus
 * the wheel's own spin along the steering), within a grip (gripFactor times the push,
 * at most 0x4000). The hold is a sixteenth of the slip until the slip reaches that
 * grip, about 15 m/s for a car at rest; it turns the wheel (spin) too. Force and torque
 * go into the body's momenta, scaled by the step. Then the momenta give the
 * velocities. A landing after more than
 * 4 frames in the air (gFramesInAir, 0x03006480) sounds for the player (events 3
 * or 1) and raises PLAYER STATS' BEST JUMP (the context's +0x76E, 16 a frame);
 * a car whose wheels are more than 0x3000 apart in height, slower than 0x20000
 * (speed), is pushed off the wall ahead (wall_ahead.c's Car_FindWallAhead,
 * kept at wall). Readings by the code; what each wheel word stands for is
 * named by its use only.
 *
 * How it is written, as the cartridge has it (docs/NFSU2_DECOMPILATION.md,
 * the hundred-and-seventieth to three-hundred-and-fifteenth batches): the
 * vector work through inline copies of vector_math.c's routines; the
 * velocity and the normal reached through two pointers set right before
 * the wheel's dot product; the square root and its reciprocal in two
 * statements; the slip's turn of the wheel summed in the grip's variable;
 * 48 bytes of the frame that nothing reads or writes, a transform's size. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"
#include "race.h"
#include "sound.h"
#include "track.h"
#include "engine_calls.h"
#include "iwram_routines.h"

#define WHEELS              4
#define RECIPROCAL_RANGE    0x2000
#define DEEP                0x8000
#define GRIP_MOST           0x4000
#define BUMP_RANGE          0x3000
#define WALL_SPEED          0x1FFFF
#define LANDING_FRAMES      4
#define HARD_LANDING_FRAMES 8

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

/* Inline copies of vector_math.c's routines, for code that has their
 * bodies in place of calls (as car_physics.c). */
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
    out->z = FX_MUL(a->x, b->y) - FX_MUL(b->x, a->y);
}

/* The dot product of two vectors in 1.12 fixed point. */
static inline s32 Vec3_Dot(const struct Vec3 *a, const struct Vec3 *b)
{
    return FX_MUL(a->x, b->x) + FX_MUL(a->y, b->y) + FX_MUL(a->z, b->z);
}

/* out = a + b. */
static inline void Vec3_Add(struct Vec3 *out, const struct Vec3 *a, const struct Vec3 *b)
{
    out->x = a->x + b->x;
    out->y = a->y + b->y;
    out->z = a->z + b->z;
}

/* out = a - b. */
static inline void Vec3_Sub(struct Vec3 *out, const struct Vec3 *a, const struct Vec3 *b)
{
    out->x = a->x - b->x;
    out->y = a->y - b->y;
    out->z = a->z - b->z;
}

/* rom:0x129D9C -- a car's frame of physics: its four wheels on the track push,
 * hold and turn its body for a step. */
void Car_RunPhysics(struct World *world, struct Entity *entity, s32 step)
{
    struct CarState *car = entity->car;
    struct RigidBody *body = &car->body;
    s32 k;
    s32 lowest = 0x7FFFFF;
    s32 highest = -0x7FFFFF;
    s32 touching = 0;
    s32 shift = 8;
    s32 depth;
    struct Vec3 spin;
    struct Vec3 slip;           /* first the steering's heading, then the wheel's slip */
    struct Transform unused;    /* matching: 48 bytes nothing reads or writes, a transform's size */
    struct Vec3 force;
    struct Vec3 velocity;
    struct Vec3 ahead;
    struct Vec3 steer;
    struct Vec3 normal;
    struct Vec3 *n;
    struct Vec3 *v;

    if (car->gear == 0)
        shift = 9;
    depth = body->position.y - Ground_GetHeight(world, entity->sector, body->position.x >> 8,
                                                body->position.z >> 8);
    if (depth > 0x800 && body->velocity.y > 0)
    {
        body->momentum.y -= body->velocity.y;
        body->velocity.y = body->momentum.y * body->inverseMass >> 12;
    }

    ahead.x = body->orientation[0];
    ahead.y = body->orientation[1];
    ahead.z = body->orientation[2];
    slip.x = Math_Cos(car->steering >> shift) >> 2;
    slip.y = 0;
    slip.z = -Math_Sin(car->steering >> shift) >> 2;
    steer.x = (body->orientation[0] * slip.x + body->orientation[6] * slip.z) >> 12;
    steer.y = (body->orientation[1] * slip.x + body->orientation[7] * slip.z) >> 12;
    steer.z = (body->orientation[2] * slip.x + body->orientation[8] * slip.z) >> 12;
    car->spinSum = 0;

    for (k = 0; k < WHEELS; k++)
    {
        struct Wheel *wheel = &car->wheels[k];
        s32 dot;
        s32 push;

        wheel->slip = 0;
        Vec3_MulMatrix(&wheel->offset, &wheel->place, body->orientation);
        if (k == 2)
            steer = ahead;

        world->searchX = (wheel->offset.x + body->position.x) >> 8;
        world->searchY = (wheel->offset.y + body->position.y) >> 8;
        world->searchZ = (wheel->offset.z + body->position.z) >> 8;
        world->lastSector = entity->sector;
        wheel->node = Render_CallIwram(SECTOR_ROUTINE, world);
        if (wheel->node == NO_SECTOR)
            wheel->node = entity->sector;
        depth = body->position.y + wheel->offset.y + car->wheels[0].radius
              - Ground_GetHeight(world, wheel->node, world->searchX, world->searchZ);
        if (depth > DEEP)
        {
            wheel->node = entity->sector;
            depth = body->position.y + wheel->offset.y + car->wheels[0].radius
                  - Ground_GetHeight(world, wheel->node, world->searchX, world->searchZ);
        }
        if (depth > highest)
            highest = depth;
        if (depth < lowest)
            lowest = depth;

        if (depth > 0)
        {
            struct TrackNode *node;

            touching++;
            wheel->contact = wheel->offset;
            wheel->contact.y += car->wheels[0].radius - depth;
            Vec3_Cross(&spin, &wheel->contact, &body->angularVelocity);
            Vec3_Add(&velocity, &body->velocity, &spin);

            node = Sector_GetGroundNode(world, wheel->node);
            normal.x = node->normal[0];
            normal.y = node->normal[1];
            normal.z = node->normal[2];
            if (normal.y <= 0)
            {
                if (normal.y == 0)
                    normal.y = FX_ONE;
                else
                {
                    normal.x = -normal.x;
                    normal.y = -normal.y;
                    normal.z = -normal.z;
                }
            }
            v = &velocity;
            n = &normal;
            dot = Vec3_Dot(v, n);
            push = wheel->stiffness * depth >> 8;
            if (v->y > 0)
                push += wheel->damping * dot >> 7;
            else
                push += (wheel->damping - 10) * dot >> 7;
            if (push < 0)
                push = 0;

            force.x = 0;
            force.y = -push;
            force.z = 0;
            slip.x = velocity.x;
            slip.y = 0;
            slip.z = velocity.z;
            slip.x += (wheel->spin >> 7) * steer.z >> 12;
            slip.z += -steer.x * (wheel->spin >> 7) >> 12;
            dot = slip.x * slip.x + slip.z * slip.z;
            if (dot != 0)
            {
                s32 grip;

                wheel->slip = dot >> 8;
                grip = wheel->gripFactor * push >> 8;
                if (grip > GRIP_MOST)
                    grip = GRIP_MOST;
                if (dot > grip * grip)
                {
                    push = grip >> 4;
                    if (dot != 0)
                    {
                        dot = Math_SquareRoot(dot);
                        dot = Reciprocal(dot);
                        slip.x = slip.x * dot >> 12;
                        slip.z = slip.z * dot >> 12;
                    }
                    force.x = slip.x * -push >> 12;
                    force.z = slip.z * -push >> 12;
                }
                else
                {
                    force.x = -slip.x >> 4;
                    force.z = -slip.z >> 4;
                }
                /* matching: the turn is summed in the grip's variable,
                 * already set above; summed in place or in a variable set
                 * only here, the sum is copied before the product. */
                grip = (steer.z * force.x >> 12) + (-steer.x * force.z >> 12);
                wheel->spin += grip * step >> 1;
            }
            Vec3_Scale(&force, &force, step);
            Vec3_Add(&body->momentum, &body->momentum, &force);
            Vec3_Cross(&spin, &wheel->contact, &force);
            Vec3_Sub(&body->angularMomentum, &body->angularMomentum, &spin);
        }
        car->spinSum += wheel->spin;
    }

    /* One count for every car driven by this routine. Over the link both are: a car on
     * the ground sets the other's jump back to nothing each frame. */
    if (touching != 0)
    {
        if (gFramesInAir > LANDING_FRAMES)
        {
            if (entity->number == gPlayerIndex)
            {
                Sound_StopEffect(EVENT_HARD_HIT);
                Sound_StopEffect(EVENT_HIT);
                if (gFramesInAir > HARD_LANDING_FRAMES)
                    Sound_PlayEvent(EVENT_HARD_HIT, 1);
                else
                    Sound_PlayEvent(EVENT_HIT, 1);
            }
            if (gFramesInAir > LANDING_FRAMES && !Race_IsMenuWorld())
            {
                if (gContext->stats[STAT_BEST_JUMP] < gFramesInAir << 4)
                    gContext->stats[STAT_BEST_JUMP] = gFramesInAir << 4;
            }
        }
        gFramesInAir = 0;
    }
    else
        gFramesInAir++;

    Vec3_Scale(&body->velocity, &body->momentum, body->inverseMass);
    Vec3_Scale(&body->angularVelocity, &body->angularMomentum, body->inverseInertia);
    if (highest - lowest > BUMP_RANGE && car->speed <= WALL_SPEED)
    {
        if (car->wall != NULL || (car->wall = Car_FindWallAhead(world, entity)) != NULL)
        {
            body->momentum.x += car->wall->normal[0] >> 2;
            body->momentum.z += car->wall->normal[1] >> 2;
        }
    }
}
