/* rom:0x10D220..0x10D5E4 -- the legal screen
 * (specs/NFSU2_MODEL_FORMAT.md, section 8dw: background 19, sprite group 5).
 *
 * Legal_Open draws the legal text of the language over it (pictures 45,
 * 46 and 47 for French, German and Italian; English has it in the
 * background) and gives the screen 400 frames; Legal_Run, before it, is
 * the screen's frame.
 * After them come two routines of the garage: its set-up and the
 * decoration of its frames. Readings by the code. */
#include "global.h"
#include "career.h"
#include "cars.h"
#include "front_end.h"
#include "game_state.h"
#include "memory.h"
#include "palette.h"
#include "pictures.h"
#include "text.h"
#include "scene.h"
#include "race.h"
#include "link_exchange.h"
#include "save.h"
#include "screens.h"
#include "text_ids.h"
#include "menu_common.h"

extern s32 gLegalFrames;                    /* the legal screen's frames left
                                               (Legal_Run); 0 once the title has run */

void Garage_PaintHook(void);

#define LEGAL_FRAMES    400
#define PICTURE_RIGHTS_FRENCH   45  /* "all rights reserved", over the English one */
#define PICTURE_RIGHTS_GERMAN   46
#define PICTURE_RIGHTS_ITALIAN  47
#define RIGHTS_Y        144
#define LOCK_OWNED      2

/* rom:0x10D220 -- the legal screen's frame: a string blinks every 32 frames; the screen
 * leaves when its 400 frames are over or START is pressed, and once the fade is over
 * goes back to the title when they ran out, or to the front end on START: SCREEN_MAIN_MENU
 * with a profile, the name typed (SCREEN_NAME_ENTRY) without one. */
s32 Legal_Run(struct World *world)
{
    s32 hasProfile;

    State_ExchangeLinkFrame();
    if (gContext->legalWait != 0)
    {
        gContext->legalWait--;
        return 1;
    }
    if (gFramePhase & 0x20)
        Text_DrawStyled(STYLE_SMALL, TEXT_PRESS_START, 120, 100, ALIGN_CENTRE, COLOUR_RED);
    else
        Pages_CopyImageRect(world, gPictureBuffer, 0, 100, 224, 12);
    if (gExitCode != 0)
    {
        if (gScreenFade == 0)
        {
            Screen_Close(world);
            if (gLegalFrames == 0)
            {
                gState.next = 0xFF;
                gState.current = STATE_TITLE;
                gMainPhase = MAIN_OPEN_STATE;
            }
            else
            {
                gMainPhase = MAIN_OPEN_STATE;
                gState.current = STATE_FRONT_END_FIRST;
                hasProfile = Profile_Exists();
                if (hasProfile)
                    FrontEnd_GoToScreenNow(SCREEN_MAIN_MENU);
                else
                {
                    gContext->keyboardMode = hasProfile;
                    NameEntry_Open(&gShownScreen);
                    gScreenFade = hasProfile;
                    FrontEnd_GoToScreenNow(SCREEN_NAME_ENTRY);
                }
            }
        }
    }
    else if (gScreenFade == 0)
    {
        /* matching: START and the frames' end leave in two branches, which
         * agbcc then merges as the cartridge does */
        if (gKeysPressed & BUTTON_START)
        {
            gExitCode = 1;
            gScreenFade = FADE_OUT;
        }
        else if (gLegalFrames == 0)
        {
            gExitCode = 1;
            gScreenFade = FADE_OUT;
        }
        else
            gLegalFrames--;
    }
    return 1;
}

/* The car at a row of the cars' list (sGarageListCars, rom:0x78BEDC), or the
 * row itself in a link game: RaceCars_GetRow (race_hooks.c), inlined here. */
static inline s32 CarAtRow(s32 row)
{
    if (gLinkMode != LINK_NONE)
        return row;
    return sGarageListCars[row];
}

/* rom:0x10D358 -- the legal screen's opener. */
s32 Legal_Open(struct World *world)
{
    Background_Open(world, 19, 5, 9);
    switch (gLanguage)
    {
    case LANGUAGE_FRENCH:
        Pages_Blit2Picture(world, PICTURE_RIGHTS_FRENCH, 0, RIGHTS_Y);
        break;
    case LANGUAGE_GERMAN:
        Pages_Blit2Picture(world, PICTURE_RIGHTS_GERMAN, 0, RIGHTS_Y);
        break;
    case LANGUAGE_ITALIAN:
        Pages_Blit2Picture(world, PICTURE_RIGHTS_ITALIAN, 0, RIGHTS_Y);
        break;
    }
    gLegalFrames = LEGAL_FRAMES;
    return 1;
}

/* rom:0x10D3B8 -- Screen_Close on the screen (no caller or pointer found
 * in the cartridge). */
void LegalScreen_UnusedClose(struct World *world)
{
    Screen_Close(world);
}

/* rom:0x10D3C4 -- the garage's set-up (called by Garage_Open): it takes
 * the current car (the link's car in a link game, for the player's slot),
 * the screen's context is filled from the template, the car's profile is
 * kept aside and, alone, its paint and window tint shown. */
void Garage_SetUp(struct World *world)
{
    gExitCode = 0;
    gScreenFade = FADE_IN;
    gGarageCar = gCurrentCar;
    if (gLinkMode != LINK_NONE)
        gPlayerCars[gPlayerIndex] = gLinkCarChoice;
    else
        gPlayerCars[gPlayerIndex] = gCurrentCar;
    gGaragePreviewWait = 0;
    RaceScene_OpenWithPlayer(world, &sScreenTemplate, 2, 0);
    Memory_Copy(&gKeptProfile, &gCarProfiles[gGarageCar], sizeof(struct CarProfile), BY_BYTES);
    if (gLinkMode == LINK_NONE)
    {
        gPlayerPaints[0] = gCarProfiles[gGarageCar].partLevels[LOOK_PAINT];
        gPlayerTints[0] = gCarProfiles[gGarageCar].partLevels[LOOK_TINT];
        Garage_PaintHook();
        Palette_LoadPlayerPaints();
    }
}

/* rom:0x10D4A4 -- the garage's frame decoration (Garage_Open, Garage_Run,
 * Garage_RunCarList): the
 * title drawn as a line over two cleared bands, the title string (another in
 * a link game, and one for the car's looks) with the points, and the
 * buttons' hints by the panel: over the cars' list, A upgrades a car that is
 * owned and buys another, and B goes back once a car is owned. */
void Garage_DrawFrame(struct World *world)
{
    gContext->titleAsLine = 1;
    Pages_CopyImageRect(world, gPictureBuffer, 0, 0, 216, 20);
    Pages_CopyImageRect(world, gPictureBuffer, 15, 144, 224, 15);
    if (gLinkMode != LINK_NONE)
    {
        FrontEnd_DrawString(world, TEXT_SELECT_CAR);
        FrontEnd_DrawHints(world, HINTS_MENU);
    }
    else
    {
        if (gContext->garageMode == PANEL_LOOKS)
            FrontEnd_DrawString(world, TEXT_VISUAL);
        else
            FrontEnd_DrawString(world, TEXT_GARAGE);
        FrontEnd_DrawPoints(world);
        if (gContext->garageMode == PANEL_UNUSED_2)
            FrontEnd_DrawHints(world, HINT_ONLY_BACK);
        else if (gContext->garageMode == PANEL_LIST)
        {
            if (Car_GetOwned() && gFirstCarBought == 0)
            {
                if (Car_GetLockState(CarAtRow(gCarListRow)) == LOCK_OWNED)
                    FrontEnd_DrawHints(world, HINT_BACK | HINT_UPGRADE);
                else
                    FrontEnd_DrawHints(world, HINT_BACK | HINT_PURCHASE);
            }
            else
                FrontEnd_DrawHints(world, HINT_PURCHASE);
        }
        else
            FrontEnd_DrawHints(world, HINTS_MENU);
    }
    gContext->titleAsLine = 0;
}
