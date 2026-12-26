/* rom:0x102700..0x102A1C -- the player's car repainted: the garage
 * preview's car brought up to date with the garage's choices (the car, its
 * paint and its window tint), then the same for the title script or a menu
 * (Car_Redress, which title_effects.c calls, forced once when its scene
 * opens).
 *
 * A paint changed starts a palette fade of the car's fifteen colours at entry 209
 * from the old paint's row to the new one's, in eight steps (gPaletteFade,
 * 0x030060E0, which the garage's frame steps), and keeps the new paint; a window
 * tint changed is kept; either dresses the car again (Palette_LoadPlayerPaints).
 * Nothing is done while a screen fade runs. Readings by the code. */
#include "global.h"
#include "world.h"
#include "pages.h"
#include "car_data.h"
#include "cars.h"
#include "palette.h"
#include "race.h"
#include "game_state.h"
#include "link_exchange.h"

#define LINK_PAINTS         3
#define PAINT_COLOURS       15  /* a paint's row, its transparent entry left out */
#define PAINT_ENTRY         209
#define PAINT_FADE_STEPS    8
#define GARAGE_DEPTH        70

/* rom:0x102700 -- the garage preview's car brought up to date, unless a
 * screen fade runs (answering 0). In a link game the car is the link's list's
 * (gLinkCarChoice, 0x03005944), with paint 0 to 2 by the garage's car and no
 * tint. Otherwise the paint and the tint are the garage car's profile's: a
 * car changed (or force) dresses the new car and fades its paint in from the
 * old car's; a paint changed fades from the old paint; a tint changed is
 * kept. Then the neons (Car_CopyNeons). Answers 1. */
s32 GaragePreview_Update(struct World *world, s32 force)
{
    s32 player = gPlayerIndex;
    struct Entity *slot = &world->entities[player];
    s32 fade = gScreenFade;
    s32 paint;
    s32 tint;
    s8 *car;

    if (fade != 0)
        return 0;
    if (gLinkMode != LINK_NONE)
    {
        gPlayerPaint = gGarageCar % LINK_PAINTS;
        gWindowTint = fade;
        slot->carModel = sOpponents[gLinkCarChoice].car;
        slot->mesh = sOpponents[gLinkCarChoice].mesh;
        slot->spoiler = fade;
        slot->picture = sOpponents[gLinkCarChoice].page;
        gRaceView.focal = GARAGE_DEPTH;
        return 1;
    }
    gPlayerPaint = paint = gCarProfiles[gGarageCar].partLevels[LOOK_PAINT];
    gWindowTint = tint = gCarProfiles[gGarageCar].partLevels[LOOK_TINT];
    car = &gPlayerCars[player];
    if (gCurrentCar != *car || force)
    {
        gPaletteFade.from = &sPaintColours[(sCarModels[*car].paintRow << 8)
                                                    + (gPlayerPaints[player] << 4) + 1];
        gPaletteFade.to = &sPaintColours[(sCarModels[gCurrentCar].paintRow << 8)
                                                  + (paint << 4) + 1];
        gPaletteFade.steps = PAINT_FADE_STEPS;
        gPaletteFade.step = 0;
        gPaletteFade.count = PAINT_COLOURS;
        gPaletteFade.first = PAINT_ENTRY;
        *car = gCurrentCar;
        gPlayerTints[gPlayerIndex] = gWindowTint;
        gPlayerPaints[gPlayerIndex] = gPlayerPaint;
        slot->carModel = gCurrentCar;
        GarageScene_RunFrame(world, 0);
        Car_StageAtlas(world);
        gRaceView.focal = GARAGE_DEPTH;
    }
    else if (paint != gPlayerPaints[player])
    {
        struct PaletteFade *fadeInfo = &gPaletteFade;
        const struct CarModel *models = sCarModels;            /* matching: the table's address
                                                                  before the car's index */
        const struct CarModel *model = &models[gCurrentCar];

        fadeInfo->from = &sPaintColours[(model->paintRow << 8) + (gPlayerPaints[player] << 4) + 1];
        fadeInfo->to = &sPaintColours[(model->paintRow << 8) + (paint << 4) + 1];
        fadeInfo->steps = PAINT_FADE_STEPS;
        fadeInfo->step = 0;
        fadeInfo->count = PAINT_COLOURS;
        fadeInfo->first = PAINT_ENTRY;
        gPlayerPaints[player] = paint;
        Palette_LoadPlayerPaints();
    }
    else if (tint != gPlayerTints[player])
    {
        gPlayerTints[player] = tint;
        Palette_LoadPlayerPaints();
    }
    Car_CopyNeons(world, 0);
    return 1;
}

/* rom:0x10293C -- force set: the paint's fade starts even when the
 * paint is the player's already. */
void Car_Redress(struct World *world, s32 force)
{
    s32 player = gPlayerIndex;
    s32 fade = gScreenFade;

    if (fade == 0)
    {
        if (gPlayerPaint != gPlayerPaints[player] || force)
        {
            struct PaletteFade *paint = &gPaletteFade;
            const struct CarModel *models = sCarModels;            /* matching: the table's address
                                                                      before the car's index */
            const struct CarModel *model = &models[gCurrentCar];

            paint->from = &sPaintColours[(model->paintRow << 8) + (gPlayerPaints[player] << 4) + 1];
            paint->to = &sPaintColours[(model->paintRow << 8) + (gPlayerPaint << 4) + 1];
            paint->steps = PAINT_FADE_STEPS;
            paint->step = 0;
            paint->count = PAINT_COLOURS;
            paint->first = PAINT_ENTRY;
            gPlayerPaints[player] = gPlayerPaint;
            gCarProfiles[gGarageCar].partLevels[LOOK_PAINT] = gPlayerPaint;
            Palette_LoadPlayerPaints();
        }
        else if (gWindowTint != gPlayerTints[player])
        {
            gPlayerTints[player] = gWindowTint;
            Palette_LoadPlayerPaints();
        }
    }
}
