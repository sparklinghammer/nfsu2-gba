/* rom:0x100800..0x100BDC -- a race's world loaded and given back.
 *
 * World_Load fills the world from the track's data and from the track group's row
 * of five pointers (sGroupRecordLists, rom:0x7867B0, one row a group, chosen by
 * gTrackGroup (0x03005900)): its counts (nodes, points, entities, animations),
 * then the points and nodes are read for edges and floors
 * (Track_CountEdgesAndFloors counts them, Track_CopyFlags copies each point's
 * flags to the next edge and each node's values to the next floor, 20 bytes from
 * the world's planes), and the world's blocks are taken: floors, edges, animations
 * (8 bytes each), the sectors' heads, the entities (164 bytes each, with 32
 * spare), buffers of 0x400, 0x2000, 0x1A00 and 0x780 bytes. The car the view
 * follows starts as the player's, and race_scene.c's count of the group's records
 * is held in place at the end. World_FreeBlocks gives every block back and stops
 * what the race started. Readings by the code; most of the copied words are not
 * read. */
#include "global.h"
#include "scene.h"
#include "effects.h"
#include "race_data.h"
#include "cars.h"
#include "engine_calls.h"
#include "memory.h"
#include "track.h"
#include "race.h"

#define NONE            0xFFFF
#define LAST_RECORD     255
#define SPARE_ENTITIES  32

extern u8 gModelProjected[];

/* rom:0x100800 -- the points that start an edge (edge not 0xFFFF) counted
 * into the world's edgeCount and the nodes that carry a floor (plane) into
 * planeCount. Each bound is read before its count is cleared: that is what puts
 * the world in ip and the count in r3 as the cartridge has them (global.c
 * then allocates the count before the world; scripts/replay_global_alloc.py). */
void Track_CountEdgesAndFloors(struct World *world)
{
    s32 count;
    s32 i;
    s32 total;

    total = world->pointCount;
    count = 0;
    for (i = 0; i < total; i++)
        if (world->points[i].edge != NONE)
            count++;
    world->edgeCount = count;
    total = world->nodeCount;
    count = 0;
    for (i = 0; i < total; i++)
        if (world->nodes[i].plane != NONE)
            count++;
    world->planeCount = count;
}

/* rom:0x100860 -- the edges' flags and the floors' values copied from the
 * points and nodes that carry them. */
void Track_CopyFlags(struct World *world)
{
    s32 next;
    s32 i;
    s32 n;

    n = world->pointCount;
    next = 0;
    for (i = 0; i < n; i++)
    {
        if (world->points[i].edge != NONE)
        {
            world->edges[next].flags = world->points[i].flags;
            next++;
        }
    }
    n = world->nodeCount;
    next = 0;
    for (i = 0; i < n; i++)
    {
        if (world->nodes[i].plane != NONE)
        {
            world->planes[next].flags = world->nodes[i].flags;
            world->planes[next].moreFlags |= NONE;
            world->planes[next].normal[0] = world->nodes[i].normal[0];
            world->planes[next].normal[1] = world->nodes[i].normal[1];
            world->planes[next].normal[2] = world->nodes[i].normal[2];
            next++;
        }
    }
    TrackGroup_RunRoutine(world, 1);
}

/* race_scene.c's World_CountGroupRecords, held in place. */
static inline void CountRecords(struct World *world)
{
    u16 *start = (u16 *)world->segments;
    u32 i;

    if (start == NULL || world->points == NULL)
        return;
    gGates = (struct PathLine *)sGroupRecordLists[gTrackGroup][4];
    gGroupRecordCount = 0;
    i = *start;
    if (i > LAST_RECORD || gGates[i].x == RECORDS_END)
        return;
    gGroupRecordCount = 1;
    while (TRUE)
    {
        i++;
        if (i > LAST_RECORD || gGates[i].x == RECORDS_END)
            return;
        gGroupRecordCount++;
    }
}

/* rom:0x100904 -- the world loaded from the track's data. */
void World_Load(struct World *world, const struct SceneDescription *data)
{
    const u16 *counts = sGroupRecordLists[gTrackGroup][3];

    world->nodeCount = counts[COUNT_NODES];
    world->pointCount = counts[COUNT_POINTS];
    world->animationCount = counts[COUNT_PICTURES];
    world->entityCount = counts[COUNT_PLACEMENTS];
    world->spareEntities = SPARE_ENTITIES;
    world->nodes = data->nodes;
    world->points = data->points;
    Track_CountEdgesAndFloors(world);
    world->planes = Memory_AllocateBlock(world->planeCount * 20);
    world->edges = Memory_AllocateBlock(world->edgeCount * 32);
    Track_CopyFlags(world);
    world->directory = data->directory;
    world->assetDirectory = data->assetDirectory;
    world->spriteFrames = data->spriteFrames;
    world->animations = Memory_AllocateBlock(world->animationCount * 8);
    world->store = data->store;
    world->bank = data->bank;
    world->spriteTiles = data->spriteTiles;
    world->shading = data->shading;
    world->sectorHeads = Memory_AllocateBlock(world->nodeCount * 2);
    world->entities = Memory_AllocateBlock((world->entityCount + world->spareEntities)
                                           * sizeof(struct Entity));
    world->placements = sGroupRecordLists[gTrackGroup][0];
    world->segments = (struct PathSegment *)sGroupRecordLists[gTrackGroup][1];
    world->path = (struct PathPoint *)sGroupRecordLists[gTrackGroup][2];
    world->screen = &gRaceView;
    world->projected = Memory_AllocateBlock(0x1A00);
    world->unusedAfterLastSector = 0;
    world->lastSector = 0;
    world->boxes = Memory_AllocateBlock(0x400);
    world->groups = Memory_Allocate(0x2000);
    world->flatPoints = Memory_AllocateBlock(0x780);
    world->routines = sEntityRoutines;
    world->models = data->models;
    world->modelPoints = data->modelPoints;
    world->modelIndices = data->modelIndices;
    world->modelTexIndices = data->modelTexIndices;
    world->modelTexPointsCopy = data->modelTexPointsCopy;
    world->modelTexPoints = data->modelTexPoints;
    world->modelSizesCopy = data->modelSizesCopy;
    world->modelSizes = data->modelSizes;
    world->garageFloor = data->garageFloor;
    world->modelProjected = (struct ScreenPoint *)gModelProjected;
    gViewTarget = gPlayerIndex;
    CountRecords(world);
}

/* A block given back, and its pointer cleared. */
#define FREE_BLOCK(block)               \
    do                                  \
    {                                   \
        if ((block) != NULL)            \
        {                               \
            Memory_Free(block);        \
            (block) = NULL;             \
        }                               \
    } while (0)

/* rom:0x100B0C -- the world's blocks given back. */
void World_FreeBlocks(struct World *world)
{
    FREE_BLOCK(world->planes);
    FREE_BLOCK(world->edges);
    FREE_BLOCK(world->animations);
    FREE_BLOCK(world->sectorHeads);
    FREE_BLOCK(world->projected);
    FREE_BLOCK(world->groups);
    FREE_BLOCK(world->flatPoints);
    FREE_BLOCK(world->boxes);
    FREE_BLOCK(world->grounds);
    FREE_BLOCK(gRaceView.shading);
    Animator_Stop(&world->sprites);
    SpriteList_Free(&gEffectGroup);
    Atlas_Free();
    World_FreeEntities(world);
    FREE_BLOCK(world->entities);
    Timer_Stop(3);
}
