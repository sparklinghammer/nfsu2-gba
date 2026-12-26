/* rom:0x1333D8..0x133AA8 -- helpers of the world and its entities: copies,
 * neighbours, damage, the sector holding a place, transforms from the view,
 * turns, gates and the race's end.
 *
 * Entity_CopyMotion copies one entity's place, velocity, heading, turning and sector onto
 * another, relinking it in its sector's list on request; Entity_FindNearby finds another
 * entity of the same sector flagged by bit 3, near it (squared distance in 256ths under
 * 128). Damage is noted on an entity (pendingDamage) and counted into its health at its
 * turn, its state set to 2 below 0. World_IsInSector and World_FindSector are the
 * sector tests of track_sectors.c as functions of their own; World_FindSectorFrom searches
 * the sector holding a place from a sector; Entity_PutPointsOnGround puts points of an
 * entity on the ground as Car_PutCornersOnGround puts a car's corners. Entity_PlaceInView
 * and Entity_PlaceInViewTurned build an entity's transform from the view, unturned or turned
 * by its pitch and yaw. A counter at gGroundRecordCount (0x0300553C) hands out numbers 0
 * to 62. Math_IsTurnPastQuarter and Math_IsTurnSideways test the turn from one angle to
 * another (more than a quarter turn; off straight on and straight back by more than a
 * sixteenth). Gate_Contains tests a place between the two lines of a gate (gGates, 0x030060C0),
 * Math_IsNearSegmentMiddle a place nearer a segment's middle than its ends, Race_EndFor ends
 * the race as nitrous.c does, Entity_PutOnPath puts an entity at a point of the path, and
 * Math_PositiveModulo is a modulo never negative. Three empty routines and one answering 0
 * sit between them, two hidden in the alignment. Readings by the code. The counter numbers
 * the frame's 64 ground records (entity_grounds.c holds the same routine). Eleven of these
 * routines are never called: no bl, no ARM branch and no word equal to their address in the
 * image; their comments say so. The ARM code after Sky_LineInterrupt
 * (0x08133AA8) is not part of this file. */
#include "global.h"
#include "car_state.h"
#include "race_data.h"
#include "track.h"
#include "engine_calls.h"
#include "iwram_routines.h"
#include "race.h"
#include "render.h"

s32 Iwram_Call2(u32 routine, s32 a, s32 b);     /* an IWRAM routine called by its index */

#define FAR             0xDAC
#define NO_SLOT         0xFF

/* rom:0x1333D8 -- the angle of the vector (x, y) by the renderer's
 * Render_ArcTangent (0x0814D034, src/game/render_trig.c), kept to a turn.
 * Nothing calls it. */
u32 Math_AngleOf(s32 x, s32 y)
{
    return Iwram_Call2(IWRAM_ROUTINE(Render_ArcTangent), y, x) & ANGLE_MASK;
}

/* rom:0x133400 -- a routine that does nothing (hidden in the alignment). */
void World_UnusedEmpty2(void)
{
}

/* rom:0x133404 -- from's place, velocity, heading, turning and sector copied
 * onto to; with relink, to is taken out of its sector's list before and
 * put back after. Nothing calls it. */
void Entity_CopyMotion(struct World *world, struct Entity *to, struct Entity *from, s32 relink)
{
    if (relink)
        World_UnlinkEntity(world, to->number);
    to->heading = from->heading;
    to->sector = from->sector;
    to->turning = from->turning;
    to->velocityX = from->velocityX;
    to->velocityY = from->velocityY;
    to->velocityZ = from->velocityZ;
    to->x = from->x;
    to->y = from->y;
    to->z = from->z;
    if (relink)
        World_LinkEntity(world, to->number);
}

/* rom:0x133458 -- another entity of the same sector with bit 3 of its
 * flags, neither the entity nor its sourceEntity, within 128 (squared, in
 * 256ths) of it; NULL for none.
 * matching: the sector's first entity is tested once before the loop and
 * the entities' table read after it. */
struct Entity *Entity_FindNearby(struct World *world, struct Entity *entity, u32 key)
{
    u32 i = world->sectorHeads[entity->sector];
    struct Entity *entities;
    struct Entity *other;

    if (i == NO_ENTITY)
        return NULL;
    entities = world->entities;
    while (i != NO_ENTITY)
    {
        other = &entities[i];
        if ((other->status & STATUS_FINDABLE) && i != entity->number && i != entity->sourceEntity)
        {
            s32 dx = (entity->x - other->x) >> 8;
            s32 dz = (entity->z - other->z) >> 8;

            if ((dx * dx + dz * dz) >> 8 < 0x80)
                return other;
        }
        i = other->next;
    }
    return NULL;
}

/* rom:0x1334D0 -- a routine that does nothing: 0. */
s32 Entity_PartnerHook(struct World *world, struct Entity *entity, s32 on, u16 key)
{
    return 0;
}

/* rom:0x1334D4 -- a routine that does nothing. */
void Entity_NoPartnerHook(struct World *world)
{
}

/* rom:0x1334D8 -- damage noted on an entity, to be counted at its turn. */
void Entity_NoteDamage(struct World *world, struct Entity *entity, s32 damage)
{
    entity->pendingDamage += damage;
}

/* rom:0x1334E4 -- an entity's noted damage counted into its health
 * (health); below 0 its race is over (ENTITY_FINISHED). 1 when it took any.
 * Nothing calls it. */
s32 Entity_TakeDamage(struct Entity *entity)
{
    s32 damage = entity->pendingDamage;

    entity->health += damage;
    entity->pendingDamage = 0;
    if (entity->health < 0)
        entity->state = ENTITY_FINISHED;
    if (damage != 0)
        return 1;
    return 0;
}

/* index if (x, z) is inside sector index (on the inner side of each of its
 * walls), else NO_SECTOR (track_sectors.c, with its arguments in this
 * file's order). */
static inline u32 Sector_Holds(struct World *world, s32 x, s32 z, u32 index)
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

/* rom:0x13351C -- index if (x, z) is inside sector index, else 0xFFFF.
 * Nothing calls it. */
u32 World_IsInSector(struct World *world, s32 x, s32 z, u32 index)
{
    return Sector_Holds(world, x, z, index);
}

/* rom:0x133590 -- the sector of the world's list that holds (x, z), or
 * 0xFFFF. Nothing calls it. */
u32 World_FindSector(struct World *world, s32 x, s32 z)
{
    struct TrackNode *node = world->nodes;
    s32 count = world->nodeCount;

    for (; count != 0; node++, count--)
    {
        if (Sector_Holds(world, x, z, node->sector) != NO_SECTOR)
            return node->sector;
    }
    return NO_SECTOR;
}

/* rom:0x133648 -- an entity put on the ground of its sector, without a
 * transform slot or a second object. */
void Entity_PutOnGround(struct World *world, struct Entity *entity)
{
    entity->y = Ground_GetHeight(world, entity->sector, entity->x >> 8, entity->z >> 8);
    entity->ground = NO_SLOT;
    entity->spoiler = 0;
}

/* rom:0x133674 -- the counter at gGroundRecordCount (0x0300553C) cleared. */
void GroundRecords_Reset(void)
{
    gGroundRecordCount = 0;
}

/* rom:0x133680 -- the next number of the counter at gGroundRecordCount
 * (0x0300553C), 0 to 62; 0xFF once they are used up. */
s32 GroundRecords_Take(void)
{
    s32 n = gGroundRecordCount;

    gGroundRecordCount = n + 1;
    if (n + 1 > 63)
        return 0xFF;
    return n;
}

/* rom:0x133698 -- an entity's transform from the view without turning it:
 * the view's rotation (Matrix_CopyRotation) and its place; nothing for one too
 * far ahead. Nothing calls it. */
void Entity_PlaceInView(struct Transform *view, struct Entity *entity, struct Transform *out)
{
    s32 x = (entity->x >> 8) + view->x;
    s32 z = (entity->z >> 8) + view->z;
    s32 depth = (view->m[2] * x + view->m[8] * z) >> 14;
    s32 across;
    s32 height;

    if (!(entity->flags & FLAG_ALWAYS) && depth > FAR)
        return;
    across = (view->m[0] * x + view->m[6] * z) >> 14;
    height = (entity->y >> 8) + view->y;
    Matrix_CopyRotation(out, view);
    out->x = across;
    out->y = height;
    out->z = depth;
}

/* rom:0x1336F8 -- an entity's transform from the view, turned by its
 * pitch and yaw (Matrix_TurnX and Matrix_TurnY, two turns) and always
 * drawn. */
void Entity_PlaceInViewTurned(struct Transform *view, struct Entity *entity, struct Transform *out)
{
    struct Transform pitched;
    struct Transform turned;
    struct Transform both;
    s32 x;
    s32 y;
    s32 z;

    Matrix_TurnX(&pitched, entity->pitch);
    Matrix_TurnY(&turned, entity->yaw);
    Matrix_MultiplyInto(&pitched, view, &both);
    Matrix_MultiplyInto(&both, &turned, out);
    x = (entity->x >> 8) + view->x;
    y = (entity->y >> 8) + view->y;
    z = (entity->z >> 8) + view->z;
    out->x = (view->m[0] * x + view->m[6] * z) >> 14;
    out->y = y;
    out->z = (view->m[2] * x + view->m[8] * z) >> 14;
}

/* rom:0x133780 -- 1 when the turn from a to b (Angle_ShortestTurn, then
 * Math_Abs) is more than a quarter turn. Nothing calls it. */
s32 Math_IsTurnPastQuarter(s32 a, s32 b)
{
    if (Math_Abs(Angle_ShortestTurn(a, b)) <= 0x1000)
        return 0;
    return 1;
}

/* rom:0x13379C -- 0 when the turn from a to b is within a sixteenth of a
 * turn of straight on or of straight back, else 1.
 * matching: the limit is a local, which keeps the two tests from being
 * folded into one unsigned range test. */
s32 Math_IsTurnSideways(s32 a, s32 b)
{
    s32 turn = Math_Abs(Angle_ShortestTurn(a, b));
    s32 limit = 0x400;

    if ((turn < limit && turn > -limit) || (turn < limit + 0x2000 && turn > 0x2000 - limit))
        return 0;
    return 1;
}

/* rom:0x1337D0 -- the sector holding (x, y, z) from sector: the IWRAM
 * sector search, then the search two levels below (World_FindNestedSector).
 * matching: the arguments are passed on to World_FindNestedSector, which reads
 * none of them but the world (entity_ground.c). */
u32 World_FindSectorFrom(struct World *world, u32 sector, s32 x, s32 y, s32 z)
{
    u32 found;

    world->searchX = x >> 8;
    world->searchY = y >> 8;
    world->searchZ = z >> 8;
    world->lastSector = sector;
    found = Render_CallIwram(SECTOR_ROUTINE, world);
    if (found == NO_SECTOR)
        return World_FindNestedSector(world, sector, x, y, z);
    return found;
}

/* rom:0x133838 -- count points turned by the entity's heading and put on
 * the ground, their sectors into sectors (Car_PutCornersOnGround without the car). */
void Entity_PutPointsOnGround(struct World *world, struct Entity *entity, struct Vec3 *corner,
                              u16 *sectors, s32 count)
{
    struct Transform turn;

    Matrix_TurnY(&turn, entity->heading >> 8);
    while (count-- != 0)
    {
        s32 x = corner->x << 8;
        s32 z = corner->z << 8;
        s32 turnedX = (x * turn.m[0] + turn.m[6] * z) >> 14;
        s32 turnedZ = (x * turn.m[2] + turn.m[8] * z) >> 14;
        u32 sector;

        world->searchX = (entity->x + turnedX) >> 8;
        world->searchY = entity->y >> 8;
        world->searchZ = (entity->z + turnedZ) >> 8;
        world->lastSector = entity->sector;
        sector = Render_CallIwram(SECTOR_ROUTINE, world);
        if (sector == NO_SECTOR)
            sector = world->lastSector;
        corner->x = turnedX;
        corner->z = turnedZ;
        if (sector != NO_SECTOR)
            corner->y = Ground_GetHeight(world, sector, world->searchX, world->searchZ);
        *sectors++ = sector;
        corner++;
    }
}

/* rom:0x13392C -- 1 when (x, z) is between the two lines of gate index
 * (gGates, 0x030060C0, 24 bytes a gate: two points and a normal at +0x10).
 * matching: each field is read from the table by index. Nothing calls it. */
s32 Gate_Contains(s32 x, s32 z, u32 index)
{
    s32 nz = gGates[index].normalZ;
    s32 nx = -gGates[index].normalX;
    s32 x1 = gGates[index].x;
    s32 z1 = gGates[index].z;
    s32 x2 = gGates[index].end.x;
    s32 z2 = gGates[index].end.z;
    s32 first = 0;
    s32 second;

    if (nz * (x - x1) + nx * (z - z1) <= 0)
        first = 1;
    second = 0;
    if ((x - x2) * nz + (z - z2) * nx <= 0)
        second = 1;
    if (second != first)
        return 1;
    return 0;
}

/* rom:0x13399C -- the race ended by entity, as nitrous.c ends it. Nothing calls it. */
void Race_EndFor(struct Entity *entity)
{
    gRacePhase = RACE_FAILED;
    gEndingCar = entity->number;
    gCountdownTime = RACE_END_TIME;
    gContext->wreckCleared = 0;
    gContext->restoreBumperCamera = 0;
    if (gViewMode == VIEW_NONE)
    {
        gCameraOption = 0;
        gContext->restoreBumperCamera = 1;
    }
}

/* rom:0x1339FC -- an entity put at a point of the path (its place, angle
 * and sector) on the ground, its car's body 0x19 units above it. */
void Entity_PutOnPath(struct World *world, struct Entity *entity, struct PathPoint *start)
{
    struct CarState *car = entity->car;

    entity->x = start->x << 8;
    entity->z = start->z << 8;
    entity->heading = start->direction;
    entity->sector = start->node;
    entity->y = Ground_GetHeight(world, entity->sector, entity->x >> 8, entity->z >> 8);
    car->body.position.x = entity->x;
    car->body.position.y = entity->y - 0x1900;
    car->body.position.z = entity->z;
}

/* rom:0x133A50 -- a routine that does nothing (hidden in the alignment). */
void World_UnusedEmpty3(void)
{
}

/* rom:0x133A54 -- 1 when (x, z) is nearer the middle of the segment from
 * (x1, z1) to (x2, z2) than its ends are. Nothing calls it. */
s32 Math_IsNearSegmentMiddle(s32 x1, s32 x2, s32 z1, s32 z2, s32 x, s32 z)
{
    s32 midX = (x1 + x2) >> 1;
    s32 midZ = (z1 + z2) >> 1;
    s32 dx = x - midX;
    s32 dz = z - midZ;
    s32 ex = x1 - midX;
    s32 ez = z1 - midZ;
    s32 outside = 0;

    if (ex * ex + ez * ez > dx * dx + dz * dz)
        outside = 1;
    return outside;
}

/* rom:0x133A90 -- a modulo b, never negative. Nothing calls it. */
s32 Math_PositiveModulo(s32 a, s32 b)
{
    if (a >= 0)
        return a % b;
    do
        a += b;
    while (a < 0);
    return a;
}
