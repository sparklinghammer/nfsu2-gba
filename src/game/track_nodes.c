/* rom:0x12D954..0x12DBA4 -- a value spread over the track's nodes by distance, and two
 * entities that spread a rising value.
 *
 * The world keeps three arrays read here: points at points (68 bytes: x and z in whole
 * units, a child node at child), nodes at nodes (48 bytes: a first point, a count, the
 * next node at across) and edges at edges (32 bytes, one a point). Node_SpreadStrength
 * walks a node's points: for each, the strength times 512 over the squared distance to
 * the entity (in 1024ths, at least 1) and a quarter of it, both held under 0x1000, go
 * to the point's edge (far) and to the edge before it, round the node (nearBefore,
 * farBefore); it goes one level down into a point's child node, and on along the nodes'
 * list. Burst_Run and Burst_RunLooping advance their animation time (animationTime, by
 * gFrameStep (0x03005B04) / 4, or by 0x80; event sound 7 as they start) and spread (end
 * - time) * 4 from the node of their sector (Sector_GetGroundNode), the end being 256
 * times the frame count (points) of their picture (picture) in the world's directory;
 * at the end the first takes itself out (World_UnlinkEntity) and the second starts
 * again, both spreading 0 first. Readings by the code. Only a thrown object asks
 * for a burst (Burst_Spawn), and none is ever made. */
#include "global.h"
#include "world.h"
#include "track.h"
#include "sound.h"
#include "game_state.h"

#define MOST        0xFFF
#define START_SOUND 7

/* rom:0x12D954 -- strength spread from the entity over node's points and
 * edges, then down one level and along the list. */
void Node_SpreadStrength(struct World *world, struct Entity *entity, s32 strength,
                         struct TrackNode *node, s32 depth)
{
    s32 count = node->count;
    struct TrackPoint *point = &world->points[node->first];
    struct TrackEdge *edge = &world->edges[node->first];
    struct TrackEdge *before = edge + count - 1;

    for (; count != 0; point++, before = edge, edge++, count--)
    {
        s32 dx = point->x;
        s32 dz = point->z;
        s32 distance;
        s32 far;
        s32 near;

        dx -= entity->x >> 8;
        dz -= entity->z >> 8;
        distance = (dx * dx + dz * dz) >> 10;
        if (distance == 0)
            distance = 1;
        far = (strength << 9) / distance;
        near = far >> 2;
        if (far > MOST)
            far = MOST;
        if (near > MOST)
            near = MOST;
        edge->near = near;
        edge->far = far;
        before->nearBefore = near;
        before->farBefore = far;
        if (depth <= 0 && point->child != NO_NODE)
            Node_SpreadStrength(world, entity, strength, &world->nodes[point->child], depth + 1);
    }
    if (node->across != NO_NODE)
        Node_SpreadStrength(world, entity, strength, &world->nodes[node->across], depth);
}

/* rom:0x12DA44 -- a burst animated once through its picture's frames;
 * 0 when it ends and the entity is taken out.
 * matching: the raised value is held in a local and stored after the
 * depth is set, as the cartridge sets its 0 between the add and the
 * store; "*level += ..." stores first. */
s32 Burst_Run(struct World *world, struct Entity *entity)
{
    const struct PictureEntry *picture = &world->directory[entity->picture];
    u16 *time = &entity->animationTime;
    s32 strength;
    s32 depth;
    u16 raised;

    if (*time == 0)
        Sound_PlayEvent(START_SOUND, 1);
    raised = *time + ((gFrameStep << 6) >> 8);
    depth = 0;
    *time = raised;
    strength = ((picture->frames << 8) - *time) << 2;
    Node_SpreadStrength(world, entity, strength, Sector_GetGroundNode(world, entity->sector),
                        depth);
    if (*time >= picture->frames << 8)
    {
        entity->status = depth;
        World_UnlinkEntity(world, entity->number);
        Node_SpreadStrength(world, entity, 0, Sector_GetGroundNode(world, entity->sector), depth);
        return 0;
    }
    return 1;
}

/* rom:0x12DB00 -- a burst animated through its picture's frames again
 * and again.
 * matching: the raised value held in a local, as in Burst_Run. */
s32 Burst_RunLooping(struct World *world, struct Entity *entity)
{
    const struct PictureEntry *picture = &world->directory[entity->picture];
    u16 *time = &entity->animationTime;
    s32 strength;
    s32 depth;
    u16 raised;

    if (*time == 0)
        Sound_PlayEvent(START_SOUND, 1);
    raised = *time + 0x80;
    depth = 0;
    *time = raised;
    strength = ((picture->frames << 8) - *time) << 2;
    Node_SpreadStrength(world, entity, strength, Sector_GetGroundNode(world, entity->sector),
                        depth);
    if (*time >= picture->frames << 8)
    {
        Node_SpreadStrength(world, entity, 0, Sector_GetGroundNode(world, entity->sector), depth);
        *time = depth;
    }
    return 1;
}
