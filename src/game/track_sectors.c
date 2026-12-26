/* rom:0x130E38..0x130F98 -- an entity copied onto another, and an entity
 * put in the sector that holds a place.
 *
 * Entity_CopyMotionMarked, hidden in the alignment after Traffic_StepAlongPath, copies an
 * entity's place, velocity, heading, sector and some halfwords (mesh,
 * turning, unusedCopiedA, unusedCopiedB, picture) onto another, clears bit 2 of the first's
 * flags and bit 9 of the other's, and notes in the other's copyOf whom it
 * was copied from. Entity_MoveTo looks through the world's list of sectors
 * (nodeCount of them, each a node of 48 bytes whose sector names a sector) for
 * the first whose outline holds (x, z) (on the inner side of each side,
 * by the sign of a cross product); found, the entity is taken out of its
 * sector (World_UnlinkEntity), put there at (x, z) and height 0, and put back
 * (World_LinkEntity). Nothing in the cartridge calls
 * Entity_CopyMotionMarked. */
#include "global.h"
#include "world.h"
#include "track.h"

#define STATUS_200    0x200

/* rom:0x130E38 -- from copied onto to. */
void Entity_CopyMotionMarked(struct World *world, struct Entity *from, struct Entity *to)
{
    to->heading = from->heading;
    to->sector = from->sector;
    to->turning = from->turning;
    to->velocityX = from->velocityX;
    to->velocityY = from->velocityY;
    to->velocityZ = from->velocityZ;
    to->x = from->x;
    to->y = from->y;
    to->z = from->z;
    to->mesh = from->mesh;
    to->unusedCopiedA = from->unusedCopiedA;
    to->unusedCopiedB = from->unusedCopiedB;
    to->picture = from->picture;
    from->status &= ~STATUS_SHOWN;
    to->status &= ~STATUS_200;
    to->copyOf = from->number;
}

/* index if (x, z) is inside sector index (on the inner side of each of its
 * walls), else NO_SECTOR. */
static inline u32 Sector_Holds(struct World *world, u32 index, s32 x, s32 z)
{
    struct TrackNode *node = &world->nodes[index];
    struct TrackPoint *point = &world->points[node->first];
    s32 count = node->count;
    struct TrackPoint *before = point + count - 1;

    for (; count != 0; before = point, point++, count--)
    {
        s32 dx = point->x - before->x;
        s32 dz = point->z - before->z;
        s32 px = x - before->x;
        s32 pz = z - before->z;

        if (dz * px - pz * dx < 0)
            return NO_SECTOR;
    }
    return index;
}

/* The sector of the world's list that holds (x, z), or NO_SECTOR. */
static inline u32 Sector_Find(struct World *world, s32 x, s32 z)
{
    struct TrackNode *node = world->nodes;
    s32 count = world->nodeCount;

    for (; count != 0; node++, count--)
    {
        if (Sector_Holds(world, node->sector, x, z) != NO_SECTOR)
            return node->sector;
    }
    return NO_SECTOR;
}

/* rom:0x130EB0 -- the entity moved to (x, z), in the sector that holds it,
 * when one does. */
void Entity_MoveTo(struct World *world, struct Entity *entity, s32 x, s32 z)
{
    u32 found = Sector_Find(world, x, z);

    if (found != NO_SECTOR)
    {
        World_UnlinkEntity(world, entity->number);
        entity->sector = found;
        entity->x = x << 8;
        entity->z = z << 8;
        entity->y = 0;
        World_LinkEntity(world, entity->number);
    }
}
