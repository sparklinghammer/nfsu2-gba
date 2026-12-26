/* The track and what stands on it: its sectors, grounds, walls, paths and entities. */
#ifndef GUARD_TRACK_H
#define GUARD_TRACK_H

#include "world.h"

/* No index, in the track's tables. */
#define NO_PLANE        0xFFFF
#define NO_EDGE         0xFFFF
#define NO_NODE         0xFFFF
#define NO_SECTOR       0xFFFF

#define WALL            0x1000      /* a point's or edge's flag: the stretch is a wall */
#define WALL_LOW        0x4000      /* a wall only above its height */
#define WALL_REACH      100         /* how far in front of a wall it is felt */
#define END_REACH       9999        /* and around its end, squared */
#define NODE_CHAIN      8           /* a node's flag: a chain of nodes */
#define NODE_OWN_GROUND 0x20        /* a node without a floor that still keeps its own ground,
                                       not its inner node's */
#define SEGMENT_TURNS   2           /* a segment's flag: its points carry the heading */
#define LANE_MIDDLE     2           /* the lane at the path's own middle (Lane_Offset) */

struct Entity;
struct PathPoint;
struct Point2;
struct SceneDescription;
struct TrackNode;
struct TrackPoint;
struct Transform;
struct Vec3;
struct World;

/* ---- the variables */

/* The paths of the gates' group (race_scene.c, path_lines.c). */
extern u16 gGroupRecordCount;
extern s32 gGroundRecordCount;              /* the ground records handed out this frame */
extern s32 gWallDepth;                      /* how deep the last wall met was entered */
extern struct Point2 gWallWayOut;           /* the way out of it, 4096 long */
extern u32 gTrafficDistance;                /* a vehicle's squared distance, in 4096ths */
extern struct Entity *gTrafficRecords[8];   /* the traffic's vehicles, by slot */
extern s32 gUnusedSixteen;                  /* set to 16 by routines nothing calls */
/* A track's routine, run with whether it is applied. */
typedef void (*TrackRoutine)(struct World *world, s32 value);

extern const TrackRoutine sTrackGroupRoutines[];  /* one routine a track, or 0 */
extern const u16 sAnimatedPictures[4];      /* the four animated pictures */
extern const EntityRoutine sEntityRoutines[TYPE_COUNT];  /* one routine an entity type */
extern const struct Vec3 sGlowPlace;        /* where a glow stands on its entity */

/* ---- car_transform.c */

/* An entity's transform from its corners on the ground. */
void Entity_TransformFromCorners(struct World *world, struct Entity *entity);
/* Whether b is within 255 of a. */
bool32 Entity_IsNear(struct Entity *a, struct Entity *b);
/* A TYPE_THROWN spawned from source. */
s32 ThrownObject_Spawn(struct World *world, struct Entity *source);

/* ---- entities.c */

/* The world's entities set up. */
void World_SetUpEntities(struct World *world, const struct Entity *placements);
/* Every entity's block given back. */
void World_FreeEntities(struct World *world);
s32 Entity_Allocate(struct World *world);
/* An entity put at the head of its sector's list. */
void World_LinkEntity(struct World *world, u32 index);
/* An entity taken out of its sector's list. */
void World_UnlinkEntity(struct World *world, u32 index);
/* Every placement put into its sector's list. */
void World_LinkPlacements(struct World *world);
/* The routine of every running entity from first on. */
void World_RunEntities(struct World *world, u32 first);

/* ---- entity_ground.c */

/* An entity's transform from the view, into out. */
void Entity_TransformFromView(struct Transform *view, struct Entity *entity, struct Transform *out);
/* The sector two levels below the last one that holds the search place, or 0xFFFF. */
u32 World_FindNestedSector(struct World *world, u32 unused, s32 unusedX, s32 unusedY, s32 unusedZ);

/* ---- entity_grounds.c */

void Entity_TakeGround(struct World *world, struct Entity *entity);
void Entity_TakeGroundStraight(struct World *world, struct Entity *entity);

/* ---- path_lines.c */

/* The first gate line the entity is on the other side of, compared with the first gate. */
s32 Path_FindLinePassed(struct World *world, struct Entity *entity);

/* ---- thrown_object.c */

/* An object thrown from source at target. */
s32 ThrownObject_Throw(struct World *world, struct Entity *source, struct Entity *target);
/* A piece thrown off source. */
s32 Piece_Throw(struct World *world, struct Entity *source, void *point, s32 kind, void *transform);

/* ---- track_ground.c */

/* The ground's height at (x, z) on a sector, in 256ths. */
s32 Ground_GetHeight(struct World *world, u32 sector, s32 x, s32 z);
/* 1 when a place is within the limit of a wall, and is moved off it. */
s32 Wall_PushOut(struct TrackPoint *a, struct TrackPoint *b, s32 x, s32 z, struct Point2 *out,
                 s32 limit);

/* ---- track_path.c */

/* The car's offset across the path. */
s32 Path_GetSideOffset(struct World *world, struct Entity *car);
/* The car's lane. */
s32 Path_GetLane(struct World *world, struct Entity *car);
/* The lane whose centre is nearest, among those allowed. */
s32 Lanes_NearestMasked(s32 value, s32 mask);

/* ---- track_platforms.c */

/* The track's four animated pictures stepped. */
void TrackPictures_Step(struct World *world);
/* The track group's own routine, if it has one. */
void TrackGroup_RunRoutine(struct World *world, s32 value);
/* Animation 3's frame set by hand. */
void TrackPictures_SetThirdFrame(struct World *world);

/* ---- track_queries.c */

/* The node a sector's ground is read from. */
struct TrackNode *Sector_GetGroundNode(struct World *world, u32 sector);
/* An entity taken out of its sector's list. */
void Sector_RemoveEntity(struct World *world, struct Entity *entity);
/* An entity put back at the head of its sector's list. */
void Sector_AddEntity(struct World *world, struct Entity *entity);

/* ---- track_sectors.c */

/* The entity moved to (x, z), in the sector that holds it, when one does. */
void Entity_MoveTo(struct World *world, struct Entity *entity, s32 x, s32 z);

/* ---- track_tables.c */

/* The world loaded from the track's data. */
void World_Load(struct World *world, const struct SceneDescription *data);
/* The world's blocks given back. */
void World_FreeBlocks(struct World *world);

/* ---- track_walls.c */

/* The side of the entity's sector it meets at (x, z), counted from 1. */
s32 Sector_FindSideMet(struct World *world, struct Entity *entity, s32 x, s32 z, s32 bottom,
                       s32 top, struct Point2 *out, struct Point2 *velocity);

/* ---- traffic.c */

/* The level's numbers taken from its row (level 4 and above take level 3's). */
void Traffic_SetUpLevels(void);
/* A spawn point of placement type 45 or 46. */
s32 Traffic_RunSpawnPoint(struct World *world, struct Entity *point);
s32 Traffic_RunSpawnPointAhead(struct World *world, struct Entity *point);

/* ---- traffic_tests.c */

/* Every vehicle of state 1 or 3 passed to its routine. */
void Traffic_RunVehicles(struct World *world);

/* ---- world_helpers.c */

/* Another entity of the same sector with bit 3 of its flags, neither the entity nor its +0x06. */
struct Entity *Entity_FindNearby(struct World *world, struct Entity *entity, u32 key);
/* A routine that does nothing. */
s32 Entity_PartnerHook(struct World *world, struct Entity *entity, s32 on, u16 key);
/* A routine that does nothing. */
void Entity_NoPartnerHook(struct World *world);
/* Damage noted on an entity, to be counted at its turn. */
void Entity_NoteDamage(struct World *world, struct Entity *entity, s32 damage);
/* An entity put on the ground of its sector, without a transform slot or a second object. */
void Entity_PutOnGround(struct World *world, struct Entity *entity);
/* The ground records all free again. */
void GroundRecords_Reset(void);
/* The next ground record's number, 0 to 63. */
s32 GroundRecords_Take(void);
/* An entity's transform from the view. */
void Entity_PlaceInViewTurned(struct Transform *view, struct Entity *entity, struct Transform *out);
/* 0 when the turn from a to b is within an eighth of a turn of straight on or of straight back. */
s32 Math_IsTurnSideways(s32 a, s32 b);
/* The sector holding (x, y, z) from sector. */
u32 World_FindSectorFrom(struct World *world, u32 sector, s32 x, s32 y, s32 z);
/* Count points turned by the entity's heading and put on the ground. */
void Entity_PutPointsOnGround(struct World *world, struct Entity *entity, struct Vec3 *corner,
                              u16 *sectors, s32 count);
/* An entity put at a point of the path (its place, angle and sector) on the ground. */
void Entity_PutOnPath(struct World *world, struct Entity *entity, struct PathPoint *start);

/* ---- src/data/car_lookups.c */

extern const u8 sEighthRows[];              /* (row + eighth) mod 8, 8 rows */
extern const u8 sSixteenthRows[];           /* (row + sixteenth) mod 16, 16 rows */

/* ---- track_platforms.c, the routines of sTrackGroupRoutines */

void PlatformsA_SetOneWay(struct World *world, bool32 apply);
void PlatformsA_SetOtherWay(struct World *world, bool32 apply);
void PlatformsB_SetOneWay(struct World *world, bool32 apply);
void PlatformsB_SetOtherWay(struct World *world, bool32 apply);

#endif /* GUARD_TRACK_H */
