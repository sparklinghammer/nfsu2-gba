/* rom:0x12DEA4..0x12E3C4 -- a car against the others, and a racing car's frame.
 *
 * Car_TouchesEntity tells whether a car touches another entity racing (ENTITY_RUNNING,
 * or any in the race modes of Race_IsLinked): a squared distance first (in * 64 bits,
 * 1/256ths of whole units squared, at most 255), then two oriented boxes tested both
 * ways by Box_HitsSegment with the table at sCarBoxCorners (0x0878E624) (the car's
 * sizes are its body's velocity, x and z, at its state's body.velocity.x and
 * body.velocity.z, times 0x1555 / 256; the other's are its entity's velocity, velocityX
 * and velocityZ), then their heights within 0x7FFF. For a contact the normal (from the
 * other to the car, through Vector_Normalize14) and the midpoint are worked out on the
 * stack; the function only answers whether there is one. Car_CollideEntities tests the
 * car against the entities before it in the array, giving both boxes the car's own
 * size, and hands each contact to Car_Collide (the car, the other, the midpoint, the
 * normal). RacingCar_Run is a racing car's routine each frame: its state keeps its
 * place; outside RACE_OPENING, RACE_COUNTDOWN and RACE_FROZEN it is moved
 * (Car_HeatEngine, Nitrous_Burn, PlayerCar_Drive with its entries of gPlayerInputs
 * (0x030059A8) and gCarTransmissions (0x03005524), Race_EndOnContact) and the player's
 * rims drawn; the car gViewTarget (0x030059C4) names is marked (FLAG_FOLLOWED) and
 * loses STATUS_SHOWN when gViewMode is from the car itself; then, unless gSkipGrounding
 * (0x03006158) is set, four body corners are put on the ground (Car_SettleOnGround) and
 * the entity's height is the mean of the four wheels' (the state's wheelHeight). */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"
#include "race.h"
#include "track.h"
#include "game_state.h"

void PlayerCar_Drive(struct World *world, struct Entity *entity, u16 buttons, u8 transmission,
                     s32 frames);

#define NEAR            0xFF
#define HIGH            0x7FFF
#define SIZE_SCALE      0x1555
#define CORNERS         4

/* The squared distance between two entities, in 1/256ths of whole units
 * squared. */
static inline s64 Distance2(struct Entity *a, struct Entity *b)
{
    s32 dx = (a->x - b->x) >> 8;
    s32 dz = (a->z - b->z) >> 8;

    return ((s64)dx * dx + (s64)dz * dz) >> 8;
}

/* The point halfway between two entities. */
static inline void Midpoint(struct Vec3 *out, struct Entity *a, struct Entity *b)
{
    out->x = (a->x + b->x) >> 1;
    out->y = (a->y + b->y) >> 1;
    out->z = (a->z + b->z) >> 1;
}

/* rom:0x12DEA4 -- whether car touches another entity. */
bool32 Car_TouchesEntity(struct World *world, struct Entity *car)
{
    struct Entity *other = world->entities;
    struct CarState *state = car->car;
    s32 count = gOpponentCount + 1;
    bool32 touched = FALSE;
    s32 size[2];
    s32 otherSize[2];
    struct Contact contact;
    s32 out1;
    s32 out2;

    size[0] = state->body.velocity.x * SIZE_SCALE >> 8;
    size[1] = state->body.velocity.z * SIZE_SCALE >> 8;
    for (; count != 0; other++, count--)
    {
        s32 dx;
        s32 dz;
        s32 dy;

        if (!Race_IsLinked() && other->state != ENTITY_RUNNING)
            continue;
        if (other == car)
            continue;
        if (Distance2(other, car) > NEAR)
            continue;
        {
            s32 carX = car->x;
            s32 carZ = car->z;
            s32 otherX = other->x;
            s32 otherZ = other->z;

            otherSize[0] = other->velocityX;
            otherSize[1] = other->velocityZ;
            if (Box_HitsSegment(sCarBoxCorners, car->heading >> 8, other->heading >> 8,
                                otherX - carX,
                             otherZ - carZ, &out1, &out2, size, otherSize) < 0
                && Box_HitsSegment(sCarBoxCorners, other->heading >> 8, car->heading >> 8,
                                   carX - otherX,
                                carZ - otherZ, &out1, &out2, otherSize, size) < 0)
                continue;
        }
        dy = other->y - car->y;
        /* matching: the height in range jumps on to the contact, as the cartridge does */
        if (dy >= 0)
        {
            if (dy <= HIGH)
                goto touching;
        }
        else if (car->y - other->y <= HIGH)
            goto touching;
        continue;
    touching:
        contact.normal.y = 0;
        contact.normal.x = car->x - other->x;
        contact.normal.z = car->z - other->z;
        Vector_Normalize14(&contact.normal);
        Midpoint(&contact.point, car, other);
        touched = TRUE;
    }
    return touched;
}

/* rom:0x12E070 -- car against the entities before it, each contact
 * handed to Car_Collide; whether there was one. */
bool32 Car_CollideEntities(struct World *world, struct Entity *car)
{
    struct Entity *other = world->entities;
    struct CarState *state = car->car;
    s32 count = gOpponentCount;
    bool32 touched = FALSE;
    s32 size[2];
    s32 otherSize[2];
    struct Contact contact;
    s32 out1;
    s32 out2;

    size[0] = state->body.velocity.x * SIZE_SCALE >> 8;
    size[1] = state->body.velocity.z * SIZE_SCALE >> 8;
    for (; count != 0 && other != car; other++, count--)
    {
        s32 dy;

        if (Distance2(other, car) > NEAR)
            continue;
        {
            s32 carX = car->x;
            s32 carZ = car->z;
            s32 otherX = other->x;
            s32 otherZ = other->z;

            otherSize[0] = state->body.velocity.x * SIZE_SCALE >> 8;
            otherSize[1] = state->body.velocity.z * SIZE_SCALE >> 8;
            if (Box_HitsSegment(sCarBoxCorners, car->heading >> 8, other->heading >> 8,
                                otherX - carX,
                             otherZ - carZ, &out1, &out2, size, otherSize) < 0
                && Box_HitsSegment(sCarBoxCorners, other->heading >> 8, car->heading >> 8,
                                   carX - otherX,
                                carZ - otherZ, &out1, &out2, otherSize, size) < 0)
                continue;
        }
        dy = other->y - car->y;
        /* matching: the height in range jumps on to the contact, as the cartridge does */
        if (dy >= 0)
        {
            if (dy <= HIGH)
                goto touching;
        }
        else if (car->y - other->y <= HIGH)
            goto touching;
        continue;
    touching:
        contact.normal.y = 0;
        contact.normal.x = car->x - other->x;
        contact.normal.z = car->z - other->z;
        Vector_Normalize14(&contact.normal);
        Midpoint(&contact.point, car, other);
        Car_Collide(world, car, other, &contact.point, &contact.normal);
        touched = TRUE;
    }
    return touched;
}

/* rom:0x12E260 -- a racing car's routine each frame; 0 while the cars
 * are not put on the ground. */
s32 RacingCar_Run(struct World *world, struct Entity *entity)
{
    struct CarState *car = entity->car;
    s32 frames = gFrameRate;
    struct Vec3 corners[CORNERS];
    u16 sectors[CORNERS];

    car->x = entity->x;
    car->z = entity->z;
    if (gRacePhase != RACE_OPENING)
    {
        if (gRacePhase != RACE_COUNTDOWN && gRacePhase != RACE_FROZEN)
        {
            Car_HeatEngine(world, entity, 0);
            Nitrous_Burn(world, entity);
            if (entity->number == gPlayerIndex && gViewMode != VIEW_NONE
                && Math_IsTurnSideways(ANGLE(entity->heading), 0x4000 - gGarageAngle))
                Car_DrawRims(world, entity);
            PlayerCar_Drive(world, entity, gPlayerInputs[entity->number],
                            gCarTransmissions[entity->number],
                            frames);
            Race_EndOnContact(world, entity, 0);
        }
        if (gViewTarget == entity->number)
        {
            entity->flags |= FLAG_FOLLOWED;
            if (gViewMode <= VIEW_INSIDE)
                entity->status &= ~STATUS_SHOWN;
            else
                entity->status |= STATUS_SHOWN;
        }
        else
        {
            entity->flags &= ~FLAG_FOLLOWED;
            entity->status |= STATUS_SHOWN;
        }
        if (gSkipGrounding)
            return 0;
        corners[0].x = -32;
        corners[0].z = 85;
        corners[1].x = 32;
        corners[1].z = 85;
        corners[2].x = -32;
        corners[2].z = -42;
        corners[3].x = 32;
        corners[3].z = -42;
        car->wheelsOnGround = Car_SettleOnGround(world, entity, corners, sectors, CORNERS, frames);
        entity->y = (((car->wheelHeight[0] + car->wheelHeight[1]) >> 1)
                     + ((car->wheelHeight[2] + car->wheelHeight[3]) >> 1)) >> 1;
    }
    return 1;
}
