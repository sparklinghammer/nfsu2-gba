/* rom:0x128780..0x1291C4 -- a car against the track and against another body, and an
 * entity against every car.
 *
 * Car_HitWalls: a car against the track: its two collision tests run
 * (Car_BounceOffWalls at a place three steps ahead along its body's matrix,
 * Car_PushOffCorners); for the player's car, the first frame of a contact (the
 * context's playerHitting clear) counts a wall hit for a car of the player
 * (ENTITY_PLAYER), stops sounds 3 and 1 and plays one of them by the car's speed, and
 * for the kinds Race_IsDrift accepts drops the drift points (Drift_DropPoints); a frame
 * without contact clears playerHitting. It lies in the car physics' stretch the listing
 * has not split; nothing calls it by `bl`.
 *
 * Car_PushBody: a car against another body at a point, along a normal; see its comment.
 * Its caller is Entity_BumpCars, the twin of car_bump.c's Car_MeetFollowingCars: an
 * entity (a thrown or moving object) tested against every car over a step; see its
 * comment. Readings by the code; Body_BounceOffWalls (src/game/body_walls.c) follows. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"
#include "race.h"
#include "sound.h"
#include "game_state.h"
#include "track.h"

#define HARD_HIT        0x80000
#define BOUNCE_FLOOR    (-22)
#define BOUNCE_CEILING  (-17)

/* rom:0x128780 -- a car pushed off the walls and their corners; for the
 * player, the first frame of a hit counts a collision (in the race proper),
 * plays the hard or the soft hit by speed, and in a drift drops points; the
 * hit flag is cleared once nothing is hit. */
void Car_HitWalls(struct World *world, struct Entity *entity)
{
    struct CarState *car = entity->car;
    struct RigidBody *body = &car->body;
    s32 x = entity->x + body->orientation[6] * 3;
    s32 z = entity->z + body->orientation[8] * 3;
    bool32 hit;

    hit = Car_BounceOffWalls(world, entity, x >> 8, z >> 8, entity->y >> 8);
    hit |= Car_PushOffCorners(world, entity);
    if (hit)
    {
        if (entity->number == gPlayerIndex)
        {
            if (gContext->playerHitting != 1)
            {
                gContext->playerHitting = 1;
                if (entity->state == ENTITY_PLAYER)
                    gContext->stats[STAT_COLLISIONS]++;
                Sound_StopEffect(EVENT_HARD_HIT);
                Sound_StopEffect(EVENT_HIT);
                if (car->speed > HARD_HIT)
                    Sound_PlayEvent(EVENT_HARD_HIT, 1);
                else
                    Sound_PlayEvent(EVENT_HIT, 1);
            }
            if (Race_IsDrift())
                Drift_DropPoints(world, entity);
        }
    }
    else if (entity->number == gPlayerIndex)
        gContext->playerHitting = hit;
}

#define MAX_RATE        0xC00
#define HARD_CONTACT    0x4000
#define LOUD_CONTACT    0x800
#define LOUDER_CONTACT  0x5000

/* rom:0x128874 -- a car against another body at a point along a normal: the
 * relative velocity there, and when they close an impulse that pushes the
 * other body back (by the shift given, through its traffic speed unless it is
 * thrown) and turns it, and pushes and turns the car; for the player's car
 * a contact counted and a sound by its strength. Returns whether they
 * met. */
bool32 Car_PushBody(struct World *world, struct Entity *entity, struct Entity *other,
                    const struct Vec3 *point,
                    struct Vec3 *normal, s32 shift)
{
    struct CarState *car = entity->car;
    struct RigidBody *body = &car->body;
    struct Vec3 turnPart;
    struct Vec3 velocity;
    struct Vec3 carOffset;
    struct Vec3 otherOffset;
    struct Vec3 push;
    /* matching: zeroed and never read; the cartridge stores these zeros into its frame */
    struct Vec3 unusedVector;
    s32 rate;
    s32 px;
    s32 pz;
    s32 along;
    s32 bounce;
    s32 impulse;

    rate = Math_Reciprocal(gFrameRate << 8);
    if (rate > MAX_RATE)
        rate = MAX_RATE;
    turnPart.y = 0;
    velocity.y = 0;
    carOffset.y = 0;
    otherOffset.y = 0;
    push.y = 0;
    unusedVector.x = 0;
    unusedVector.z = 0;
    normal->x >>= 8;
    normal->z >>= 8;
    px = point->x;
    carOffset.x = px - entity->x;
    pz = point->z;
    carOffset.z = pz - entity->z;
    velocity.x = 0;
    velocity.z = 0;
    velocity.x += body->velocity.x;
    velocity.z += body->velocity.z;
    velocity.x = (body->velocity.x * rate) >> 11;
    /* The cartridge's: y, not z. The car's speed along z is so left unscaled, a third
     * too small at 21 frames a second: a shock along z is weaker than the same along x. */
    velocity.y = (body->velocity.z * rate) >> 11;
    otherOffset.x = px - other->x;
    otherOffset.z = pz - other->z;
    turnPart.x = 0;
    turnPart.z = 0;
    if (other->state == ENTITY_THROWN)
    {
        turnPart.x = other->velocityX;
        turnPart.z = other->velocityZ;
    }
    else
    {
        turnPart.x = other->velocityX * other->speed;
        turnPart.z = other->velocityZ * other->speed;
    }
    velocity.x -= turnPart.x;
    velocity.z -= turnPart.z;
    along = ((normal->x * velocity.x) >> 6) + ((normal->z * velocity.z) >> 6);
    if (along < 0)
    {
        bounce = -((along + 0x3000) >> 11) - 17;
        if (bounce < BOUNCE_FLOOR)
            bounce = BOUNCE_FLOOR;
        if (bounce > BOUNCE_CEILING)
            bounce = BOUNCE_CEILING;
        if (other->state != ENTITY_THROWN)
        {
            other->velocityX *= other->speed;
            other->velocityZ *= other->speed;
        }
        impulse = (bounce * along) >> 4;
        push.x = (normal->x * impulse) >> 6;
        push.z = (normal->z * impulse) >> 6;
        if (other->state == ENTITY_THROWN)
        {
            other->velocityX -= push.x >> shift;
            other->velocityZ -= push.z >> shift;
        }
        else
        {
            other->velocityX -= (push.x >> shift) / other->speed;
            other->velocityZ -= (push.z >> shift) / other->speed;
        }
        Vector_Cross(&otherOffset, &push, &turnPart);
        other->turning += turnPart.y >> (shift + 13);
        if (impulse > HARD_CONTACT)
            car->contactFlags |= CONTACT_ENTITY;
        body->momentum.x += push.x;
        body->momentum.z += push.z;
        push.x >>= 8;
        push.z >>= 8;
        Vector_Cross(&carOffset, &push, &turnPart);
        Math_SubVector(&body->angularMomentum, &body->angularMomentum, &turnPart);
        Body_UpdateVelocities(body);
        if (entity->number == gPlayerIndex)
        {
            Sound_StopEffect(EVENT_HARD_HIT);
            Sound_StopEffect(EVENT_HIT);
            if (entity->state == ENTITY_PLAYER)
                gContext->stats[STAT_COLLISIONS]++;
            if (impulse > LOUD_CONTACT)
            {
                if (impulse > LOUDER_CONTACT)
                    Sound_PlayEvent(EVENT_HARD_HIT, 1);
                else
                    Sound_PlayEvent(EVENT_HIT, 1);
            }
        }
        return TRUE;
    }
    return FALSE;
}

#define SHAPE_LONG          1
#define SHAPE_SHORT         3
#define LONG_REACH          0x1000
#define SHORT_REACH         0x800
#define HEIGHT_RANGE        0xFFFF
#define NEAR                0x800
#define CENTRES             0xF42400    /* 4,000 squared */
#define ENDS                0x33A900    /* 1,840 squared */
#define REACH               0x672640    /* 2,600 squared */
#define CHECKED             1
#define HIT                 2

/* car_paths' test: whether two points closing in a step come within the limit. */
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

/* The midpoint of an entity and a car (car_contacts.c has the same for two
 * cars). */
static inline void Midpoint(struct Vec3 *out, const struct Entity *a, const struct Entity *b)
{
    out->x = (a->x + b->x) >> 1;
    out->y = (a->y + b->y) >> 1;
    out->z = (a->z + b->z) >> 1;
}

/* rom:0x128B04 -- an entity against every car over a step; answers bit 0
 * for a car near enough to test, bit 1 for one it met.
 *
 * The entity's move over the step is its velocity (velocityX, velocityZ), times its
 * traffic speed unless it is thrown; a car's is its body's velocity
 * times the reciprocal of the frame step gFrameRate (0x03005814) << 8, at
 * most 0xC00. Each car within the squared distance gTrafficDistance
 * (0x03006394) (in 4096ths) marks bit 0 of the answer; within 0xFFFF in
 * height and 0x800 of squared distance it is tested: an entity without a
 * reach (model not 1 or 3) by its centre's path against the car's within
 * 4,000 (squared 0xF42400), then its two ends along its own heading (yaw,
 * sCarEnds) against the car's two ends within 1,840; an entity with a reach
 * (4,096 for model 1, 2,048 for model 3) by its centre and by its centre
 * moved that far along its heading, within 2,600. A contact hands the car,
 * the entity, their midpoint and the normal from the entity to the car to
 * Car_PushBody (with the shift 1 for an entity with a reach); when they met,
 * the car's flags gets bit 0, the entity is ENTITY_THROWN with its thrownTime
 * cleared, and bit 1 of the answer is set. As in Car_MeetFollowingCars the
 * contact flag is never cleared between cars. The entity is a traffic vehicle, driving or
 * already thrown (asm/traffic_run_vehicle.s is the only caller); the models 1 and 3 are the
 * bus and the fire engine. scripts/traffic_model.py works the shock out outside the game.
 *
 * An attempt from the hundred-and-seventy-first batch to the
 * four-hundred-and-seventeenth (docs/NFSU2_DECOMPILATION.md: the
 * four-hundred-and-fifth batch gave it Car_MeetFollowingCars' shapes).
 * What the cartridge's code asked for: the entity's move is a point kept in
 * the frame like the others (the sums that make the move's end then read
 * the start first, adds r0, r0, r2), and the loops' counters are declared
 * last; with them gcse's partial redundancy pass sees 618 insns and makes
 * its registers in the cartridge's order, which gives their stack slots
 * (scripts/gcse_order.py). */
s32 Entity_BumpCars(struct World *world, struct Entity *entity)
{
    struct Entity *other;
    s32 count;
    s32 result;
    /* matching: a point in the frame, not two scalars (see the comment) */
    struct Point2 move;
    s32 shift;
    s32 reach;
    bool32 touched;
    s32 rate;
    struct CarState *otherCar;
    struct Contact contact;
    struct Point2 start;
    struct Point2 end;
    struct Point2 otherStart;
    struct Point2 otherEnd;
    struct Point2 point;
    struct Point2 pointEnd;
    struct Point2 otherPoint;
    struct Point2 otherPointEnd;
    /* matching: declared last (see the comment) */
    s32 i;
    s32 j;

    other = world->entities;
    count = gOpponentCount + 1;
    result = 0;
    reach = 0;
    touched = FALSE;
    rate = Math_Reciprocal(gFrameRate << 8);

    if (rate > MAX_RATE)
        rate = MAX_RATE;
    if (entity->state == ENTITY_THROWN)
    {
        move.x = entity->velocityX >> 4;
        move.z = entity->velocityZ >> 4;
    }
    else
    {
        move.x = entity->velocityX * entity->speed >> 4;
        move.z = entity->velocityZ * entity->speed >> 4;
    }

    for (; count != 0; other++, count--)
    {
        s32 dx = (entity->x - other->x) >> 12;
        s32 dz = (entity->z - other->z) >> 12;
        u32 distance = dx * dx + dz * dz;

        if (distance > gTrafficDistance)
            continue;
        result |= CHECKED;
        if (ABS(entity->y - other->y) <= HEIGHT_RANGE)
        {
            if ((s32)distance > NEAR)
                continue;
            otherCar = other->car;
            if (entity->model == SHAPE_LONG || entity->model == SHAPE_SHORT)
            {
                shift = 1;
                reach = SHORT_REACH;
                if (entity->model == SHAPE_LONG)
                    reach = LONG_REACH;
            }
            else
                shift = 0;
            start.x = entity->x >> 4;
            start.z = entity->z >> 4;
            end.x = start.x + move.x;
            end.z = start.z + move.z;
            otherStart.x = other->x >> 4;
            otherStart.z = other->z >> 4;
            otherEnd.x = (otherCar->body.velocity.x * rate >> 15) + otherStart.x;
            otherEnd.z = (otherCar->body.velocity.z * rate >> 15) + otherStart.z;
            if (reach == 0)
            {
                if (Approach(&start, &end, &otherStart, &otherEnd, CENTRES))
                {
                    for (i = 0; i < 2; i++)
                    {
                        s32 offset = Math_Sin(entity->yaw) * sCarEnds[i] >> 14;

                        point.x = start.x + offset;
                        pointEnd.x = end.x + offset;
                        offset = Math_Cos(entity->yaw) * sCarEnds[i] >> 14;
                        point.z = start.z + offset;
                        pointEnd.z = end.z + offset;
                        for (j = 0; j < 2; j++)
                        {
                            offset = otherCar->body.orientation[6] * sCarEnds[j] >> 12;
                            otherPoint.x = otherStart.x + offset;
                            otherPointEnd.x = otherEnd.x + offset;
                            offset = otherCar->body.orientation[8] * sCarEnds[j] >> 12;
                            otherPoint.z = otherStart.z + offset;
                            otherPointEnd.z = otherEnd.z + offset;
                            touched |= Approach(&point, &pointEnd, &otherPoint, &otherPointEnd,
                                                ENDS);
                        }
                    }
                }
            }
            else
            {
                s32 offset;

                touched = Approach(&start, &end, &otherStart, &otherEnd, REACH);
                offset = Math_Sin(entity->yaw) * reach >> 14;
                start.x += offset;
                end.x += offset;
                offset = Math_Cos(entity->yaw) * reach >> 14;
                start.z += offset;
                end.z += offset;
                touched |= Approach(&start, &end, &otherStart, &otherEnd, REACH);
            }
            if (touched)
            {
                contact.normal.y = 0;
                contact.normal.x = (other->x - entity->x) >> 2;
                contact.normal.z = (other->z - entity->z) >> 2;
                Vector_Normalize14(&contact.normal);
                Midpoint(&contact.point, entity, other);
                if (Car_PushBody(world, other, entity, &contact.point, &contact.normal, shift))
                {
                    otherCar->flags |= CAR_TOUCHED;
                    entity->state = ENTITY_THROWN;
                    result |= HIT;
                    entity->thrownTime = 0;
                }
            }
        }
    }
    return result;
}
