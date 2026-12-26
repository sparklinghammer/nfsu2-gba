/* rom:0x102A1C..0x102CF8 -- two scenes' frames.
 *
 * GarageScene_RunFrame is the garage's frame (race_state_hooks.c calls it on
 * the shown screen, its second argument 1 unless the garage's mode is set;
 * the argument is not read). The palette fade under way stepped, the frame's
 * distance added up, the view's routine run, the race screen's focal raised
 * by 16 up to 165, the followed car placed, the page's middle filled with
 * colour 1, the track's animations and the IWRAM renderer run; while the
 * front end has no exit code, the followed car's windows tinted and, with
 * neither shoulder button held, the garage's preview tried
 * (GaragePreview_Update) when gGaragePreviewWait (0x03005958) is 1, that
 * counter counted down. The sprite group is then drawn. Returns 0 once the
 * front end has an exit code and the screen fade is over, else 1.
 *
 * TitleScene_RunFrame is the title's frame (title_effects.c): the same first
 * steps, the entities' routines run (World_RunEntities, entities.c), the other
 * cars' lamps drawn (race_cars.c's Opponents_Run, held in place), the sky
 * (race_view.c) and the IWRAM renderer, then the page's top 24 lines and
 * its last 22 filled with colour 0xC1 and the track's animations run; the
 * followed car's windows tinted while the front end has no exit code. It
 * returns as GarageScene_RunFrame does. Readings by the code. */
#include "global.h"
#include "world.h"
#include "pages.h"
#include "cars.h"
#include "palette.h"
#include "race.h"
#include "track.h"
#include "engine_calls.h"
#include "game_state.h"
#include "iwram_routines.h"
#include "fixed_math.h"

extern s32 gLastFrameDistance;              /* the distance of the last two frames */

#define FILL_FIRST          0x14A0          /* the page's byte the fill starts at */
#define FILL_LINES          104
#define FILL_COLOUR         0x01010101
#define SHOULDER_BUTTONS    0x30
#define TITLE_COLOUR        0xC1C1C1C1
#define TITLE_TOP_BYTES     0x1680          /* the page's top 24 lines */
#define TITLE_BOTTOM        0x8160          /* the page's byte the bottom fill starts at */
#define TITLE_BOTTOM_BYTES  0x14A0          /* its last 22 lines */

/* rom:0x102A1C -- one frame of the garage's scene: the palette fade stepped,
 * the view run and its depth brought back to 150, the floor band filled, the
 * car drawn and its windows tinted, the preview of a part updated when the
 * shoulder buttons are up; 0 once the screen has faded out. */
s32 GarageScene_RunFrame(struct World *world, s32 unused)
{
    s32 distance;

    GroundRecords_Reset();
    if (gPaletteFade.step <= gPaletteFade.steps)
        PaletteFade_Step(&gPaletteFade);
    distance = gFrameStep / 28;
    if (!(gFramePhase & 1))
        gLastFrameDistance = distance;
    else
        gLastFrameDistance += distance;
    world->skyShown = 0;
    View_RunModeRoutine(world, gViewWindow, 1);
    if (gRaceView.focal < 150)
        gRaceView.focal += 16;
    Entity_TransformFromCorners(world, &world->entities[gPlayerIndex]);
    gIwramFill(world->screen->pixels + FILL_FIRST, FILL_COLOUR, gDrawPages.width * FILL_LINES);
    TrackPictures_SetThirdFrame(world);
    Render_CallIwram(FRAME_ROUTINE, world);
    if (gExitCode == 0)
    {
        Car_TintWindows(world, &world->entities[gViewTarget], TRUE);
        if ((gKeysHeld & SHOULDER_BUTTONS) == 0)
        {
            if (gGaragePreviewWait == 1 && GaragePreview_Update(world, 0))
                gGaragePreviewWait = 0;
            if (gGaragePreviewWait != 0)
                gGaragePreviewWait--;
        }
    }
    Animator_Draw(&world->sprites, FALSE);
    if (gExitCode != 0 && gScreenFade == 0)
        return 0;
    return 1;
}

/* race_cars.c's Opponents_Run, held in place: the other cars' lamps. */
static inline void DrawOtherCars(struct World *world)
{
    struct Entity *entity = world->entities;
    s32 cars = gOpponentCount + 1;
    s32 i;

    for (i = 0; i < cars; i++)
    {
        if (i != gPlayerIndex)
        {
            s32 angle;
            s32 size;

            Entity_TakeGround(world, entity);
            angle = (entity->heading >> 8) & ANGLE_MASK;
            size = 32;
            if (entity->speed <= 127)
                size = 64;
            Car_DrawLamps(world, entity, angle, ANGLE_MASK - gGarageAngle, size);
        }
        entity++;
    }
}

/* rom:0x102B74 -- one frame of the title's scene: the palette fade stepped,
 * the entities and the view run, the sky and the world drawn between two
 * bands of TITLE_COLOUR, the track's pictures stepped and the windows
 * tinted; 0 once the screen has faded out. */
s32 TitleScene_RunFrame(struct World *world)
{
    s32 distance;

    GroundRecords_Reset();
    if (gPaletteFade.step <= gPaletteFade.steps)
        PaletteFade_Step(&gPaletteFade);
    distance = gFrameStep / 28;
    if (!(gFramePhase & 1))
        gLastFrameDistance = distance;
    else
        gLastFrameDistance += distance;
    world->skyShown = 0;
    World_RunEntities(world, 0);
    View_RunModeRoutine(world, gViewWindow, 1);
    Entity_TransformFromCorners(world, &world->entities[gPlayerIndex]);
    DrawOtherCars(world);
    Sky_DrawBand(world);
    Render_CallIwram(FRAME_ROUTINE, world);
    gIwramFill(world->screen->pixels, TITLE_COLOUR, TITLE_TOP_BYTES);
    gIwramFill(world->screen->pixels + TITLE_BOTTOM, TITLE_COLOUR, TITLE_BOTTOM_BYTES);
    TrackPictures_Step(world);
    if (gExitCode == 0)
        Car_TintWindows(world, &world->entities[gViewTarget], TRUE);
    if (gExitCode != 0 && gScreenFade == 0)
        return 0;
    return 1;
}
