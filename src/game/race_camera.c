/* rom:0x100440..0x1005A0 -- the race camera's place, by the view chosen in
 * gViewMode (0x030057A8).
 *
 * For views 1 to 6 the camera stands at an offset from the car the view
 * follows (gViewTarget, 0x030059C4): three tables of six words, one entry a
 * view, give the offset's x (sViewOffsetsX, rom:0x786E4C) and z
 * (sViewOffsetsZ, rom:0x786E7C) in whole units and a value kept in
 * gViewOffsetY (0x030060B0) (sViewOffsetsY, rom:0x786E64); the offset is
 * turned by the car's heading (Matrix_TurnY, Math_TransformVector) and added
 * to its place, giving the camera's x and z (gCameraX, 0x03005860, gCameraZ
 * (0x030000A0)). View 7 follows an entity instead (Camera_FollowEntity,
 * called by Trigger_RunProximity in entity_triggers.c): its place, sector and
 * number are kept and the view set to 7. */
#include "global.h"
#include "fixed_math.h"
#include "world.h"
#include "engine_oam.h"
#include "race.h"

/* rom:0x100518 -- the camera placed behind the car for the current view.
 * matching: defined inline before its caller, so that agbcc copies it into
 * Camera_RunFrame and emits it last, after Camera_FollowEntity. */
inline void Camera_PlaceBehindCar(struct World *world)
{
    struct Entity *entity = &world->entities[gViewTarget];
    struct Transform turn;
    struct Vec3 offset;
    struct Vec3 at;

    offset.x = sViewOffsetsX[gViewMode] << 8;
    offset.z = sViewOffsetsZ[gViewMode] << 8;
    gViewOffsetY = sViewOffsetsY[gViewMode];
    Matrix_TurnY(&turn, entity->heading >> 8);
    Math_TransformVector(&turn, &offset, &at);
    gCameraX = entity->x + at.x;
    gCameraZ = entity->z + at.z;
}

/* rom:0x100440 -- the frame's camera: behind the followed car unless the
 * view is 0. */
void Camera_RunFrame(struct World *world)
{
    Oam_HideRange(0, 0x80);
    Oam_Flush();
    if (gViewMode != VIEW_NONE)
        Camera_PlaceBehindCar(world);
}

/* rom:0x1004D8 (hidden in the listing) -- the camera fixed on an entity. */
void Camera_FollowEntity(struct Entity *entity, s32 value)
{
    gFollowedX = entity->x;
    gFollowedZ = entity->z;
    gFollowedSector = entity->sector;
    gViewHeight = value;
    gFollowedEntity = entity->number;
    gViewMode = VIEW_ENTITY;
}
