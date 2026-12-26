/* rom:0x0FF384..0x0FF56C -- the race's view set up again when a phase
 * starts (race_open.c, race_scene.c): the view followed, its heading,
 * sector and height, and where the camera stands. Readings by the code. */
#include "global.h"
#include "fixed_math.h"
#include "scene.h"
#include "race.h"
#include "track.h"
#include "cars.h"

extern s32 gStartPoint;                     /* a point along the starting stretch */
extern s32 gCameraMoveX;
extern s32 gUnusedRestartZero;
extern s32 gCameraMoveZ;
extern u16 gUnusedRestartPair[2];

#define FIELD_SCALE         0x400
#define NONE                (-1)
#define HEIGHT_BELOW        0x10000
#define TILT                (-0x11000)
#define RAISED              0x1800  /* the camera above the ground, on the car */
#define LOWERED             0x8000  /* below it, on the racing line */

/* race_camera.c's Camera_PlaceBehindCar, held in place: the camera behind the car
 * followed, at the view's offset turned by the car's heading. */
static inline void PlaceCamera(struct World *world)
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

/* rom:0x0FF384 -- the race's view set up for a phase, on the car followed
 * (gViewTarget, 0x030059C4). With onCar, VIEW_ON_CAR and RACE_COUNTDOWN,
 * the camera on the car itself and 0x1800 above the ground; without, view 4,
 * the camera behind the car from the scene's starting stretch of the racing
 * line and 0x8000 below the ground. Either way the view's heading and sector
 * are the car's and the tilt is reset. */
void Race_RestartPhase(struct World *world, bool32 onCar)
{
    struct Entity *entity = &world->entities[gViewTarget];

    gGarageTurnSpeed = FIELD_SCALE;
    gStartPoint = 0;
    gFollowedEntity = NONE;
    if (onCar)
    {
        gViewMode = VIEW_ON_CAR;
        gRacePhase = RACE_COUNTDOWN;
    }
    else
        gViewMode = VIEW_START;
    gCameraHeight = entity->y - HEIGHT_BELOW;
    gCameraMoveX = 0;
    gUnusedRestartZero = 0;
    gCameraMoveZ = 0;
    gViewHeading.y = (entity->heading >> 8) & 0x3FFF;
    gCameraSector = entity->sector;
    gViewOffsetY = sViewOffsetsY[gViewMode];
    if (onCar)
    {
        gCameraX = entity->x;
        gCameraZ = entity->z;
    }
    else
    {
        struct PathSegment *segment = &world->segments[gSceneDescription->startSegment];
        struct PathPoint *start = world->path + segment->firstPoint + gStartPoint;

        gCameraX = start->x << 8;
        gCameraZ = start->z << 8;
        PlaceCamera(world);
    }
    gUnusedRestartPair[0] = 0;
    gUnusedRestartPair[1] = 0;
    gViewTilt = TILT;
    gCameraHeight = Ground_GetHeight(world, gCameraSector, gCameraX >> 8, gCameraZ >> 8);
    if (onCar)
        gCameraHeight += RAISED;
    else
        gCameraHeight -= LOWERED;
}
