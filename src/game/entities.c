/* rom:0x0FEEB8..0x0FF170 -- the world's entities: set up, handed out,
 * linked into their sectors, run, and given back.
 *
 * The world's context (the same structure as a screen's, at gShownScreen
 * (0x030000C0) for the one shown) keeps an array of 164-byte entity records:
 * first the track's placements (entityCount of them), then a pool (spareEntities, 32 in
 * every race measured). Each sector keeps the head of a list of the entities
 * standing in it, chained through the records' next. A record's type picks
 * its routine in the table at sEntityRoutines (0x08786D48)
 * (specs/NFSU2_MODEL_FORMAT.md §8db and §8dc: "The array is the track's
 * placements, then a pool of 32"). */
#include "global.h"
#include "world.h"
#include "cars.h"
#include "memory.h"
#include "track.h"
#include "race.h"

/* rom:0x0FEEB8 -- the world's entities set up: no sector has an entity,
 * the placements are copied in, and the pool's records are numbered after
 * them and marked free. */
void World_SetUpEntities(struct World *world, const struct Entity *placements)
{
    u16 *head;
    struct Entity *entity;
    u32 count;
    u32 i;

    count = world->nodeCount;
    head = world->sectorHeads;
    for (i = 0; i < count; i++)
        *head++ = NO_SECTOR;

    Memory_Copy(world->entities, placements, world->entityCount * sizeof(struct Entity), BY_WORDS);

    entity = world->entities;
    for (i = 0; i < world->entityCount; i++)
    {
        entity->state = ENTITY_NEW;
        entity->car = NULL;
        entity++;
    }
    for (i = 0; i < world->spareEntities; i++)
    {
        entity->number = world->entityCount + i;
        entity->status = 0;
        entity->car = NULL;
        entity->state = ENTITY_NEW;
        entity++;
    }
}

/* rom:0x0FEF44 -- every entity's block given back; the player's entity is
 * first handed to Car_FreeRims. */
void World_FreeEntities(struct World *world)
{
    struct Entity *entity = world->entities;
    u32 i;

    for (i = 0; i < world->entityCount; i++)
    {
        if (entity->car != NULL)
        {
            if (entity->number == gPlayerIndex)
                Car_FreeRims(entity);
            Memory_Free(entity->car);
            entity->car = NULL;
        }
        entity++;
    }
    for (i = 0; i < world->spareEntities; i++)
    {
        if (entity->car != NULL)
        {
            Memory_Free(entity->car);
            entity->car = NULL;
        }
        entity++;
    }
}

/* rom:0x0FEFC8 -- the number of a free record of the pool, or 0xFFFF
 * (§8dc: it walks only the pool). */
s32 Entity_Allocate(struct World *world)
{
    struct Entity *entity = &world->entities[world->entityCount];
    u32 i;

    for (i = 0; i < world->spareEntities; i++)
    {
        if (!(entity->status & STATUS_IN_USE))
            return entity->number;
        entity++;
    }
    return NO_ENTITY;
}

/* rom:0x0FF008 -- does nothing. */
void World_UnusedEmpty1(void)
{
}

/* rom:0x0FF00C -- an entity put at the head of its sector's list. */
void World_LinkEntity(struct World *world, u32 index)
{
    struct Entity *entity = &world->entities[index];
    u16 *head;

    if (entity->sector != NO_SECTOR)
    {
        head = &world->sectorHeads[entity->sector];
        entity->next = *head;
        *head = index;
    }
}

/* rom:0x0FF040 -- an entity taken out of its sector's list. */
void World_UnlinkEntity(struct World *world, u32 index)
{
    struct Entity *entity = &world->entities[index];
    u16 *head;
    u32 previous;
    u32 current;

    if (entity->sector == NO_SECTOR)
        return;
    head = &world->sectorHeads[entity->sector];
    if (*head == index)
    {
        *head = entity->next;
        return;
    }
    previous = *head;
    for (current = world->entities[previous].next; current != NO_ENTITY;
         current = world->entities[previous].next)
    {
        if (current == index)
        {
            world->entities[previous].next = entity->next;
            return;
        }
        previous = current;
    }
}

/* rom:0x0FF0AC -- every placement put into its sector's list. */
void World_LinkPlacements(struct World *world)
{
    u32 i;

    for (i = 0; i < world->entityCount; i++)
    {
        struct Entity *entity = &world->entities[i];
        u16 *head;

        if (entity->sector != NO_SECTOR)
        {
            head = &world->sectorHeads[entity->sector];
            entity->next = *head;
            *head = i;
        }
    }
}

/* rom:0x0FF0F0 -- the routine of every running entity from first on. */
void World_RunEntities(struct World *world, u32 first)
{
    struct Entity *entity = &world->entities[first];
    u32 end = world->entityCount + world->spareEntities;
    u32 i;

    for (i = first; i < end; i++)
    {
        if ((entity->status & (STATUS_IN_USE | STATUS_RUN)) == (STATUS_IN_USE | STATUS_RUN))
            sEntityRoutines[entity->type](world, entity);
        entity++;
    }
}

/* rom:0x0FF14C -- one entity's routine. */
s32 World_RunEntity(struct World *world, u32 index)
{
    struct Entity *entity = &world->entities[index];

    return sEntityRoutines[entity->type](world, entity);
}
