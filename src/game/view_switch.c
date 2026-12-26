/* rom:0x1001D0..0x100290 -- the race view switched, by an entity's trigger, between none
 * (0) and behind the car (2); gCameraOption (0x03005594) keeps which one to
 * go back to after an entity was followed (entity_triggers.c). When the view
 * comes on, the camera is placed at once: race_camera.c's
 * Camera_PlaceBehindCar held in place. Readings by the code. */
#include "global.h"
#include "fixed_math.h"
#include "world.h"
#include "race.h"

extern s32 gViewWasNone;

/* race_camera.c's Camera_PlaceBehindCar, held in place. */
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

/* rom:0x1001D0 -- the view switched between none and behind the car; the
 * camera is placed when it comes on. */
void View_Switch(struct World *world)
{
    s32 view = gViewMode;

    if (view == VIEW_NONE)
    {
        gCameraOption = 0;
        gViewWasNone = 0;
        gViewMode = VIEW_BEHIND;
    }
    else if (view == VIEW_BEHIND)
    {
        gCameraOption = 1;
        gViewWasNone = 1;
        gViewMode = VIEW_NONE;
    }
    if (view == VIEW_NONE)
        PlaceCamera(world);
}
