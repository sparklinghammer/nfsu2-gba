/* rom:0x0FF56C..0x0FF754 -- the race's view set up on the entity it
 * follows (race_camera.c's Camera_FollowEntity keeps its place, sector and
 * height). It was matched in the three-hundred-and-ninety-seventh batch
 * (docs/NFSU2_DECOMPILATION.md), after the attempt of the
 * hundred-and-thirty-third. Readings by the code. */
#include "global.h"
#include "world.h"
#include "pages.h"
#include "track.h"
#include "engine_calls.h"
#include "iwram_routines.h"
#include "race.h"

extern const u8 Render_ListBoxes[];         /* another */

s32 Iwram_Call2(u32 routine, s32 a, s32 b);

#define DEPTH               150
#define HORIZON_DROP        8

/* rom:0x0FF56C -- the view set up on the entity followed: the heading from
 * the camera towards the player's car, then the camera moved onto the
 * entity (its place, sector and the ground's height there), the sector
 * searched again, and view the camera's transform: turned back by the
 * heading and placed at minus the entity's place, raised by its height
 * above the ground. The window is the whole page; the view's box and the
 * world's window copy it, the drawing's centre is the page's middle,
 * lowered to the horizon. The box starts from the entity's sector, or the
 * node drawn for it; then the IWRAM routine at Render_ListBoxes (0x0814D3EC).
 * matching:
 * - fromY, the camera's height shifted like its x and z, is read and not
 *   used. Its load goes; the address of gCameraHeight, kept from it, lives
 *   across the calls without a register and is loaded from the pool when
 *   the height is stored (into r6 in the cartridge). Without it the
 *   address is a short local value and the registers of the followed x
 *   and z, and of the addresses round them, are swapped (38 lines). The
 *   reload into r6 is the proof, the form of the dead assignment the
 *   project accepts;
 * - the test of the search's answer before the last stores, whose body is
 *   dead (drawn is set again below). Its compare and branch go after
 *   reload; what is left is the answer, spilled to the frame, loaded once
 *   more into r6 where nothing reads it (the three-hundred-and-ninety-
 *   first batch's form, the same game's Cars_PushApart);
 * - the window's bottom is read before its top, and the horizon is written
 *   with its shifted term first. */
void View_SetUpOnFollowed(struct World *world, struct Transform *view)
{
    struct ViewBox *box = world->boxes;
    struct Entity *player = &world->entities[gPlayerIndex];
    s32 fromX = gCameraX >> 8;
    s32 fromY = gCameraHeight >> 8;
    s32 fromZ = gCameraZ >> 8;
    s32 toX = player->x >> 8;
    s32 toZ = player->z >> 8;
    s32 ground;
    s32 top;
    s32 bottom;
    s32 sector;
    u16 drawn;
    u32 found;

    gRaceView.focal = DEPTH;
    gViewHeading.y = Iwram_Call2(IWRAM_ROUTINE(Render_ArcTangent), toX - fromX, toZ - fromZ);
    ground = Ground_GetHeight(world, gFollowedSector, gFollowedX >> 8, gFollowedZ >> 8);
    gCameraX = gFollowedX;
    gCameraHeight = ground;
    gCameraZ = gFollowedZ;
    gCameraSector = gFollowedSector;
    world->lastSector = gFollowedSector;
    world->searchX = gCameraX >> 8;
    world->searchZ = gCameraZ >> 8;
    found = Render_CallIwram(IWRAM_ROUTINE(Render_FindSector), world);
    sector = gFollowedSector;
    Matrix_TurnY(view, -gViewHeading.y);
    view->x = -gFollowedX >> 8;
    view->y = (-ground >> 8) + gViewHeight;
    view->z = -(gFollowedZ >> 8);
    world->view = view;
    world->unusedF0 = 0;
    gRaceWindow.top = 0;
    gRaceWindow.left = 0;
    gRaceWindow.right = gDrawPages.width;
    gRaceWindow.bottom = gDrawPages.height - 1;
    box->left = 0;
    box->right = gRaceWindow.right;
    box->top = gRaceWindow.top;
    box->bottom = gRaceWindow.bottom;
    box->flags = 0;
    box->kind = 0;
    box->parent = 0;
    bottom = gRaceWindow.bottom;
    top = gRaceWindow.top;
    gRaceView.centreY = ((bottom - top) >> 1) + ((gHorizonShift >> 8) + gHorizonLine)
                        + HORIZON_DROP;
    gRaceView.centreX = gDrawPages.width >> 1;
    world->left = gRaceWindow.left;
    world->right = gRaceWindow.right;
    world->top = top;
    world->bottom = bottom;
    if (found != NO_NODE)
        drawn = 0;
    gCameraSector = sector;
    box->sector = sector;
    drawn = world->nodes[sector].drawn;
    if (drawn != NO_NODE)
        box->sector = drawn;
    Render_CallIwram(IWRAM_ROUTINE(Render_ListBoxes), world);
}
