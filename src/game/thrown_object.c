/* rom:0x12F7C4..0x12FAC8 -- an object thrown at a target and its routine, and a piece
 * thrown off an entity. ThrownObject_Run is the routine of the object car_transform.c's
 * ThrownObject_Spawn spawns: it moves by its velocity times gFrameStep (0x03005B04) /
 * 256, finds its sector (an IWRAM routine * from the world's searchX and searchZ), and
 * ends (Burst_Spawn kind 0, its flags * cleared) when its timer (step) runs out, when
 * it is below the ground or when Sector_FindSideMet finds an obstacle; otherwise it
 * reaches the entity its partnerKey keys, pushes it by its push, gives it its velocity
 * and ends, or, with no such entity, is taken out (World_LinkEntity) and answers 1.
 * ThrownObject_Throw spawns a TYPE_THROWN from source (car_transform.c's
 * ThrownObject_Spawn) and aims it at target: its velocity is the way from it to the
 * target, 0x4000 higher, over 128. Piece_Throw spawns a piece (TYPE_PIECE) at an entity's
 * place moved by an offset (Matrix_RotateVector), thrown up by -512 less a random
 * amount (then a quarter of it) and sideways by a 196th of the entity's own velocity
 * give or take a random 256; scale is 512 give or take 256. Nothing is spawned in
 * RACE_FROZEN. */
#include "global.h"
#include "effects.h"
#include "car_state.h"
#include "world.h"
#include "career.h"
#include "cars.h"
#include "memory.h"
#include "track.h"
#include "engine_calls.h"
#include "sound.h"
#include "game_state.h"
#include "iwram_routines.h"
#include "link_exchange.h"
#include "race.h"

void *memset(void *dest, int value, unsigned long bytes);

#define THROW_RAISE     0x4000

#define SPEED_SHARE     196

/* rom:0x12F7C4 -- the thrown object's routine; 1 once it is taken out
 * without reaching anything.
 * matching: each ending has its own "return 0". agbcc then sends the three
 * identical endings to the shared "return 0" one by one and never merges
 * them with each other (cross-jumping to a label it has just made is not
 * tried); written as one ending they become a single block. */
s32 ThrownObject_Run(struct World *world, struct Entity *entity)
{
    struct Transform transform;
    struct Vec3 point;
    s32 hit;
    struct Entity *target;

    Sector_RemoveEntity(world, entity);
    entity->x += entity->velocityX * gFrameStep >> 8;
    entity->z += entity->velocityZ * gFrameStep >> 8;
    entity->y += entity->velocityY * gFrameStep >> 8;
    if (--entity->step == 0)
    {
        Burst_Spawn(world, entity, 0);
        entity->status = 0;
        return 0;
    }
    world->searchX = entity->x >> 8;
    world->searchZ = entity->z >> 8;
    world->lastSector = entity->sector;
    entity->sector = (u16)Render_CallIwram(SECTOR_ROUTINE, world);
    if (entity->sector == NO_SECTOR)
        entity->sector = world->lastSector;
    if (entity->y > Ground_GetHeight(world, entity->sector, entity->x >> 8, entity->z >> 8))
    {
        Burst_Spawn(world, entity, 0);
        entity->status = 0;
        return 0;
    }
    memset(&point, 0, sizeof(point));
    Entity_PlaceInViewTurned(world->view, entity, &transform);
    Glow_Draw(world, entity, &transform, &point, 0x20, GLOW_TILE, 3);
    hit = Sector_FindSideMet(world, entity, entity->x >> 8, entity->z >> 8, 0, 0, 0, 0);
    if (hit)
    {
        Burst_Spawn(world, entity, 0);
        entity->status = 0;
        return 0;
    }
    target = Entity_FindNearby(world, entity, entity->partnerKey);
    if (target != NULL)
    {
        Entity_NoteDamage(world, target, entity->push);
        target->velocityX += entity->velocityX;
        target->velocityY += entity->velocityY;
        target->velocityZ += entity->velocityZ;
        Burst_Spawn(world, entity, 0);
        entity->status = 0;
        return 0;
    }
    World_LinkEntity(world, entity->number);
    return 1;
}

/* rom:0x12F958 -- an object thrown from source at target.
 * matching: declared to return a value and falling off its end, as the
 * cartridge's epilogue (pop {r1}) shows; its callers' use of it is not read. */
s32 ThrownObject_Throw(struct World *world, struct Entity *source, struct Entity *target)
{
    s32 index = ThrownObject_Spawn(world, source);

    if (index != NO_ENTITY)
    {
        struct Entity *entity = &world->entities[index];
        s32 aim;

        entity->velocityX = (target->x - entity->x) >> 7;
        aim = entity->y + THROW_RAISE;
        entity->velocityY = (target->y - aim) >> 7;
        entity->velocityZ = (target->z - entity->z) >> 7;
        entity->car = NULL;
    }
}

/* rom:0x12F9A8 -- a piece thrown off source; its index, or 0xFFFF.
 * matching: one local per random draw. A single local set twice is left
 * to the global allocator, the sums do not share its register and r4 and
 * r5 come out swapped all through. kind (1 at both calls) is not read. */
s32 Piece_Throw(struct World *world, struct Entity *source, void *point, s32 kind, void *transform)
{
    s32 index = Entity_Allocate(world);
    struct Entity *piece;
    struct Vec3 offset;
    u32 jitterX;
    u32 jitterZ;

    if (gRacePhase != RACE_FROZEN && index != NO_ENTITY)
    {
        piece = &world->entities[index];
        Matrix_RotateVector(transform, point, &offset);
        piece->nextDrawn |= NO_ENTITY;
        piece->status = STATUS_LIVE;
        piece->frame = 0;
        piece->next |= NO_ENTITY;
        piece->mesh = 0;
        piece->animationTime = 0;
        piece->sector = source->sector;
        piece->x = source->x + offset.x;
        piece->y = source->y + offset.y;
        piece->z = source->z + offset.z;
        piece->velocityX = 0;
        piece->velocityZ = 0;
        piece->velocityY = -0x200 - ((s32)Random_Next() >> 5);
        piece->type = TYPE_PIECE;
        piece->picture = 0;
        piece->scale = ((s32)(Random_Next() - 0x3FFF) >> 6) + 0x200;
        piece->car = NULL;
        jitterX = Random_Next();
        piece->velocityX = source->velocityX / SPEED_SHARE + ((s32)(jitterX - 0x3FFF) >> 6);
        jitterZ = Random_Next();
        piece->velocityZ = source->velocityZ / SPEED_SHARE + ((s32)(jitterZ - 0x3FFF) >> 6);
        piece->velocityY >>= 2;
        World_LinkEntity(world, index);
        return index;
    }
    return NO_ENTITY;
}
