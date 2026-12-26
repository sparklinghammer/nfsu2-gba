/* rom:0x127AB4..0x1281F8 -- two cars bumping: the push one racing car
 * gives another at a point of contact, along a normal, and the test that
 * finds the contacts with the cars after it in the array.
 *
 * Car_Collide is the car-against-car version of car_wall_hit.c's
 * Car_PushBody: the speed of each body at the point (its linear velocity
 * plus its spin crossed with the point's offset from its centre), and when
 * they close along the normal an impulse shared out between the two: the
 * linear velocities moved apart, the angular momenta turned by the push's
 * moments, the momenta worked out again from the velocities. Hard contacts
 * set bit 1 of both cars' contactFlags, every contact bit 0 of their flags; when
 * the player's car is one of the two, a contact is counted (for an other
 * car whose state is 256) and a sound plays by its strength.
 *
 * The impulse is a speed, the same for the two cars whatever they weigh: 20 to 17 16ths of
 * the speed they closed at, the most under 2.4 m/s, the least past 7. Two equal cars would
 * keep all their speed at 16, so they part faster than they met. Their own turning counts for
 * about a hundredth of what it should. The push is shifted down to its sign before it
 * turns the cars: a push towards -x or -z turns each by 3 radians a second for a metre of
 * offset, whatever its strength; one towards +x and +z turns neither.
 * scripts/predict_car_shocks.py checks this on mGBA.
 * car_contacts.c's Car_CollideEntities calls it for each car touching one before
 * it in the array; Car_MeetFollowingCars, after it, for the cars after.
 *
 * Car_MeetFollowingCars tests a racing car against each car after it in
 * the entity array over a step: one racing (or any in the race modes of
 * Race_IsLinked, or finished and still shown, or above 255), within 0xFFFF in
 * height and 0x300 in squared distance (in 1/4096ths), has its path over
 * the step (its place and its place plus its body's velocity times the
 * step, in 1/16ths) compared with the car's. When the two centres come
 * within 4,000 (squared 0xF42400), the two ends of each car along its
 * heading (sCarEnds: 832 ahead, -576 behind, times the third row of its
 * orientation) are compared two by two, within 1,840 (squared 0x33A900).
 * A contact hands the other car, the car, their midpoint and the normal
 * from the car to the other to Car_Collide. The flag is never cleared
 * between cars, so every car after the first one touched gets a contact
 * too (the cartridge's). It was written as an attempt in the
 * hundred-and-fifty-eighth batch and matched in the four-hundred-and-fourth
 * (docs/NFSU2_DECOMPILATION.md).
 * */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"
#include "race.h"
#include "sound.h"

#define SPEED_SCALE     0x1555      /* a body's velocity in the units of its spin */
#define PUSH_SCALE      0x3072
#define HARD_CONTACT    0x40000
#define LOUD_CONTACT    0x4000
#define LOUDER_CONTACT  0x30000
#define BOUNCE_FLOOR    (-21)       /* the push against the approach, in 1/16ths */
#define BOUNCE_CEILING  (-17)
#define HEIGHT_RANGE    0xFFFF
#define NEAR_SQUARED    0x300       /* in 1/4096ths, squared */
#define PATHS_SQUARED   0xF42400    /* 4,000 squared */
#define ENDS_SQUARED    0x33A900    /* 1,840 squared */

/* rom:0x127AB4 -- car against other at a point, along a normal from the
 * other to the car (both in the units Car_TouchesEntity works out). */
void Car_Collide(struct World *world, struct Entity *car, struct Entity *other, struct Vec3 *point,
                  struct Vec3 *normal)
{
    struct CarState *carState = car->car;
    struct RigidBody *body = &carState->body;
    struct CarState *otherState = other->car;
    struct RigidBody *otherBody = &otherState->body;
    struct Vec3 otherVelocity;
    struct Vec3 velocity;
    struct Vec3 carOffset;
    struct Vec3 otherOffset;
    struct Vec3 push;
    /* matching: zeroed and never read; the cartridge stores these zeros into its frame */
    struct Vec3 unusedVector;
    s32 along;
    s32 bounce;
    s32 impulse;

    otherVelocity.y = 0;
    velocity.y = 0;
    carOffset.y = 0;
    otherOffset.y = 0;
    push.y = 0;
    unusedVector.x = 0;
    unusedVector.z = 0;
    normal->x >>= 8;
    normal->y >>= 8;
    normal->z >>= 8;
    /* the car's speed at the point */
    carOffset.x = point->x - body->position.x;
    carOffset.z = point->z - body->position.z;
    Vector_Cross(&carOffset, &body->angularVelocity, &velocity);
    velocity.x >>= 14;
    velocity.z >>= 14;
    velocity.x += (body->velocity.x * SPEED_SCALE) >> 8;
    velocity.z += (body->velocity.z * SPEED_SCALE) >> 8;
    /* the other's, taken from it */
    otherOffset.x = point->x - otherBody->position.x;
    otherOffset.z = point->z - otherBody->position.z;
    Vector_Cross(&otherOffset, &otherBody->angularVelocity, &otherVelocity);
    otherVelocity.x >>= 14;
    otherVelocity.z >>= 14;
    otherVelocity.x += (otherBody->velocity.x * SPEED_SCALE) >> 8;
    otherVelocity.z += (otherBody->velocity.z * SPEED_SCALE) >> 8;
    velocity.x -= otherVelocity.x;
    velocity.z -= otherVelocity.z;
    along = ((normal->x * velocity.x) >> 6) + ((normal->z * velocity.z) >> 6);
    if (along < 0)
    {
        bounce = -((along + 0x20000) >> 15) - 17;
        if (bounce < BOUNCE_FLOOR)
            bounce = BOUNCE_FLOOR;
        if (bounce > BOUNCE_CEILING)
            bounce = BOUNCE_CEILING;
        impulse = (bounce * along) >> 4;
        push.x = (impulse * normal->x) >> 6;
        push.z = (impulse * normal->z) >> 6;
        push.x = ((push.x >> 4) * PUSH_SCALE) >> 14;
        push.z = ((push.z >> 4) * PUSH_SCALE) >> 14;
        if (impulse > HARD_CONTACT)
        {
            carState->contactFlags |= CONTACT_CAR;
            otherState->contactFlags |= CONTACT_CAR;
        }
        otherBody->velocity.x -= push.x;
        otherBody->velocity.z -= push.z;
        body->velocity.x += push.x;
        body->velocity.z += push.z;
        push.x >>= 24;
        push.y >>= 24;
        push.z >>= 24;
        Vector_Cross(&otherOffset, &push, &otherVelocity);
        Math_AddVector(&otherBody->angularMomentum, &otherBody->angularMomentum, &otherVelocity);
        Vector_Cross(&carOffset, &push, &otherVelocity);
        Math_SubVector(&body->angularMomentum, &body->angularMomentum, &otherVelocity);
        Math_ScaleVector(&body->momentum, &body->velocity, body->mass);
        Math_ScaleVector(&otherBody->momentum, &otherBody->velocity, otherBody->mass);
        carState->flags |= CAR_TOUCHED;
        otherState->flags |= CAR_TOUCHED;
        if (car->number == gPlayerIndex || other->number == gPlayerIndex)
        {
            if (other->state == ENTITY_PLAYER)
                gContext->stats[STAT_COLLISIONS]++;
            Sound_StopEffect(EVENT_HARD_HIT);
            Sound_StopEffect(EVENT_HIT);
            if (impulse > LOUD_CONTACT)
            {
                if (impulse > LOUDER_CONTACT)
                    Sound_PlayEvent(EVENT_HARD_HIT, 1);
                else
                    Sound_PlayEvent(EVENT_HIT, 1);
            }
        }
    }
}

/* Whether two points moving over a step, from carStart to carEnd and from
 * otherStart to otherEnd, come within the squared limit: the end's
 * distance when they still close at the end of the step, else the closest
 * one's along the way.
 * matching: the three differences are structures; their two words share a
 * register pair or a stack slot pair as the cartridge's do (sp+120 to
 * sp+140 in the first test), and the projection is a variable of its own,
 * local to one block, which local-alloc puts in r4 before the length. */
static inline bool32 Approach(const struct Point2 *carStart, const struct Point2 *carEnd,
                              const struct Point2 *otherStart, const struct Point2 *otherEnd,
                              s32 limit)
{
    struct Point2 start;
    struct Point2 end;
    struct Point2 move;
    s32 along;
    s32 length;
    s32 t;

    start.x = otherStart->x - carStart->x;
    start.z = otherStart->z - carStart->z;
    end.x = otherEnd->x - carEnd->x;
    end.z = otherEnd->z - carEnd->z;
    move.x = end.x - start.x;
    move.z = end.z - start.z;
    if (start.x * move.x + start.z * move.z > 0)
        return FALSE;   /* moving apart */
    along = end.x * move.x + end.z * move.z;
    if (along < 0)
        return end.x * end.x + end.z * end.z < limit;   /* still closing at the end */
    if (move.x * move.x + move.z * move.z == 0)
        return FALSE;
    length = Math_SquareRoot(move.x * move.x + move.z * move.z);
    t = along / length;
    start.x = end.x - t * move.x / length;
    start.z = end.z - t * move.z / length;
    return start.x * start.x + start.z * start.z < limit;
}

/* The midpoint of two entities (car_contacts.c has the same). */
static inline void Midpoint(struct Vec3 *out, struct Entity *a, struct Entity *b)
{
    out->x = (a->x + b->x) >> 1;
    out->y = (a->y + b->y) >> 1;
    out->z = (a->z + b->z) >> 1;
}

/* rom:0x127D70 -- car against the cars after it in the array over a step;
 * returns 0.
 * matching: the scalars are declared before the points, which numbers
 * their pseudos low; gcse's PRE then takes the loop's next values in the
 * cartridge's order (their stack slots at sp+164 and sp+168). The height
 * test holds the rest of the body rather than `continue`: its positive
 * branch then keeps `ble` to the body, with the next values worked out
 * after it. */
s32 Car_MeetFollowingCars(struct World *world, struct Entity *car, s32 step)
{
    struct Entity *other = world->entities;
    struct CarState *state = car->car;
    s32 count = gOpponentCount + 1;
    bool32 touched = FALSE;
    struct Contact contact;
    struct Point2 carStart;
    struct Point2 carEnd;
    struct Point2 otherStart;
    struct Point2 otherEnd;
    struct Point2 carPoint;
    struct Point2 carPointEnd;
    struct Point2 otherPoint;
    struct Point2 otherPointEnd;

    /* skip to the car itself */
    while (count-- != 0 && other++ != car)
        ;
    for (; count != 0; other++, count--)
    {
        struct CarState *otherState;
        s32 i;
        s32 j;
        s32 dx;
        s32 dz;

        if (!Race_IsLinked() && other->state != ENTITY_RUNNING
            && !(other->state == ENTITY_FINISHED && (other->status & STATUS_SHOWN))
            && other->state < ENTITY_PLAYER)
            continue;
        if (ABS(car->y - other->y) <= HEIGHT_RANGE)
        {
            dx = (car->x - other->x) >> 12;
            dz = (car->z - other->z) >> 12;
            if ((u32)(dx * dx + dz * dz) > NEAR_SQUARED)
                continue;
            otherState = other->car;
            carStart.x = car->x >> 4;
            carStart.z = car->z >> 4;
            carEnd.x = ((state->body.velocity.x * step) >> 16) + carStart.x;
            carEnd.z = ((state->body.velocity.z * step) >> 16) + carStart.z;
            otherStart.x = other->x >> 4;
            otherStart.z = other->z >> 4;
            otherEnd.x = ((otherState->body.velocity.x * step) >> 16) + otherStart.x;
            otherEnd.z = ((otherState->body.velocity.z * step) >> 16) + otherStart.z;
            if (Approach(&carStart, &carEnd, &otherStart, &otherEnd, PATHS_SQUARED))
            {
                /* each end of the car against each end of the other */
                for (i = 0; i < 2; i++)
                {
                    s32 offset = (state->body.orientation[6] * sCarEnds[i]) >> 12;

                    carPoint.x = carStart.x + offset;
                    carPointEnd.x = carEnd.x + offset;
                    offset = (state->body.orientation[8] * sCarEnds[i]) >> 12;
                    carPoint.z = carStart.z + offset;
                    carPointEnd.z = carEnd.z + offset;
                    for (j = 0; j < 2; j++)
                    {
                        offset = (otherState->body.orientation[6] * sCarEnds[j]) >> 12;
                        otherPoint.x = otherStart.x + offset;
                        otherPointEnd.x = otherEnd.x + offset;
                        offset = (otherState->body.orientation[8] * sCarEnds[j]) >> 12;
                        otherPoint.z = otherStart.z + offset;
                        otherPointEnd.z = otherEnd.z + offset;
                        touched |= Approach(&carPoint, &carPointEnd, &otherPoint, &otherPointEnd,
                                            ENDS_SQUARED);
                    }
                }
            }
            if (touched)
            {
                contact.normal.y = 0;
                contact.normal.x = (other->x - car->x) >> 2;
                contact.normal.z = (other->z - car->z) >> 2;
                Vector_Normalize14(&contact.normal);
                Midpoint(&contact.point, car, other);
                Car_Collide(world, other, car, &contact.point, &contact.normal);
            }
        }
    }
    return 0;
}
