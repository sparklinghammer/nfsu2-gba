/* rom:0x122C98..0x123CB0 -- nine of the front end's screens, from the options and
 * profile menus.
 *
 * Settings_Run is the SETTINGS screen's frame (its own comment says what it does) and
 * Settings_Draw draws it: five of the context's setting rows (menu.settings), each its
 * label and its value, the last greyed from the pause of a drag race.
 * SelectLanguage_Run is the SELECT LANGUAGE screen's frame (front_end_menus.c's
 * SelectLanguage_Draw draws it): A takes the row's language, written to the save
 * outside a link game. CreditsMenu_Run is the CREDITS screen's frame (CreditsMenu_Draw
 * draws it). Both go back on A or B, or, while a race's end is set (gRaceEnd,
 * 0x03005540), put the cursor on a row and set that end to RACE_END_OPTIONS.
 * MiniGames_Run is the MINI GAMES screen's frame and MiniGames_Draw draws it: four
 * rows, a locked one (MiniGames_TestMask) greyed and not opened; A opens the row's
 * mini-game (the context's rulesStarted cleared, and for the second rulesGame and
 * rulesFromEvent too), B goes back (to SCREEN_MAIN_MENU with the screens' stack emptied
 * when nothing is * on it). ProfileMenu_Run is the PROFILE screen's frame
 * (front_end_menus.c's * ProfileMenu_Draw draws it): A opens the row's screen (the
 * profile, the player's statistics, the high scores or the options). ViewProfile_Draw
 * draws VIEW PROFILE: the profile's name, the cars owned out of 18, the events done out
 * of 80 and the career's percentage. EditLicense_Run is the EDIT LICENSE screen's frame
 * (EditLicense_Draw draws it): the name and the home town are typed on the name entry's
 * state's keyboard (the context's keyboardMode telling which, then SCREEN_NAME_ENTRY),
 * the age on SCREEN_AGE. In each, B goes back and up and down move the cursor over the
 * rows. Readings by the code; the screens' names are their titles' texts. */
#include "global.h"
#include "front_end.h"
#include "world.h"
#include "career.h"
#include "save.h"
#include "screens.h"
#include "game_state.h"
#include "pictures.h"
#include "sound.h"
#include "text.h"
#include "cars.h"
#include "hud.h"
#include "link_exchange.h"
#include "race.h"
#include "text_ids.h"
#include "menu_common.h"

/* The setting under the cursor, and any other. */
#define CURSOR_SETTING      gContext->menu.settings.rows[gContext->menuCursor]
#define SETTING(row)        gContext->menu.settings.rows[row]

#define COLOUR_LOCKED       COLOUR_GREY

#define PROFILE_ROWS        4
s32 MiniGames_Draw(struct World *world);

#define LANGUAGES           4

#define SETTING_ROWS        5
#define LABEL_OFFSET        76
#define VALUE_OFFSET        84
#define COLOUR_LOCKED       COLOUR_GREY

#define ROW_CAMERA          0
#define ROW_UNITS           1
#define ROW_HUD             2
#define ROW_ACTION_CAM      3
#define ROW_TRANSMISSION    4

/* The settings taken from SETTINGS' rows. */
static inline void ApplySettings(void)
{
    gCameraOption = SETTING(ROW_CAMERA).shown - SETTING(ROW_CAMERA).value;
    gMetricUnits = SETTING(ROW_UNITS).shown - SETTING(ROW_UNITS).value;
    gHudShown = SETTING(ROW_HUD).shown - SETTING(ROW_HUD).value;
    gContext->actionCam = SETTING(ROW_ACTION_CAM).shown
                        - SETTING(ROW_ACTION_CAM).value;
    gContext->transmission = SETTING(ROW_TRANSMISSION).shown
                           - SETTING(ROW_TRANSMISSION).value;
}

/* rom:0x122C98 -- the SETTINGS screen's frame (Settings_Draw draws it):
 * CAMERA, UNITS, HUD, ACTION CAM and TRANSMISSION, each a choice of two, kept
 * on entry at the context's keptHud and the five after it. Left and right turn the row's
 * choice and apply all five at once. A keeps them, hands a new transmission
 * to the race (gRaceControls (0x03005568) and the player's car), writes the
 * save when one changed outside a link game, and goes back (to the pause's
 * options, row 1, when opened from there); B puts the kept ones back and goes
 * back the same way. From the pause of a drag race the last row is out
 * of reach. */
s32 Settings_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gContext->menuCursor = 0;
        gContext->keptHud = gHudShown;
        gContext->keptUnits = gMetricUnits;
        gContext->keptCamera = gCameraOption;
        gContext->keptActionCam = gContext->actionCam;
        gContext->keptTransmission = gContext->transmission;
        SETTING(ROW_CAMERA).label = TEXT_CAMERA;
        SETTING(ROW_CAMERA).value = 0;
        SETTING(ROW_CAMERA).maximum = 1;
        SETTING(ROW_CAMERA).shown = gCameraOption;
        SETTING(ROW_CAMERA).isList = TRUE;
        SETTING(ROW_CAMERA).kind = ROW_CAMERA;
        SETTING(ROW_CAMERA).options = sCameraTexts;
        SETTING(ROW_UNITS).label = TEXT_UNITS;
        SETTING(ROW_UNITS).value = 0;
        SETTING(ROW_UNITS).maximum = 1;
        SETTING(ROW_UNITS).shown = gMetricUnits;
        SETTING(ROW_UNITS).isList = TRUE;
        SETTING(ROW_UNITS).kind = ROW_UNITS;
        SETTING(ROW_UNITS).options = sSpeedUnitTexts;
        SETTING(ROW_HUD).label = TEXT_HUD;
        SETTING(ROW_HUD).value = 0;
        SETTING(ROW_HUD).maximum = 1;
        SETTING(ROW_HUD).shown = gHudShown;
        SETTING(ROW_HUD).isList = TRUE;
        SETTING(ROW_HUD).kind = ROW_HUD;
        SETTING(ROW_HUD).options = sHudTexts;
        SETTING(ROW_ACTION_CAM).label = TEXT_ACTION_CAM;
        SETTING(ROW_ACTION_CAM).value = 0;
        SETTING(ROW_ACTION_CAM).maximum = 1;
        SETTING(ROW_ACTION_CAM).shown = gContext->actionCam;
        SETTING(ROW_ACTION_CAM).isList = TRUE;
        SETTING(ROW_ACTION_CAM).kind = ROW_ACTION_CAM;
        SETTING(ROW_ACTION_CAM).options = sActionCamTexts;
        SETTING(ROW_TRANSMISSION).label = TEXT_TRANSMISSION;
        SETTING(ROW_TRANSMISSION).value = 0;
        SETTING(ROW_TRANSMISSION).maximum = 1;
        SETTING(ROW_TRANSMISSION).shown = gContext->transmission;
        SETTING(ROW_TRANSMISSION).isList = TRUE;
        SETTING(ROW_TRANSMISSION).kind = ROW_TRANSMISSION;
        SETTING(ROW_TRANSMISSION).options = sTransmissionTexts;
    }
    Settings_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        bool32 changed;
        u8 transmission;

        Sound_PlayEvent(SOUND_ACCEPT, 1);
        /* matching: the tests in two pairs, then the transmission as a value */
        if (gHudShown != gContext->keptHud || gMetricUnits != gContext->keptUnits)
            changed = TRUE;
        else if (gCameraOption != gContext->keptCamera
                 || gContext->actionCam != gContext->keptActionCam)
            changed = TRUE;
        else
            changed = gContext->transmission != gContext->keptTransmission;
        transmission = gContext->transmission;
        if (transmission != gContext->keptTransmission)
        {
            gRaceControls = transmission;
            gCarTransmissions[gPlayerIndex] = transmission;
        }
        if (changed && gLinkMode == LINK_NONE)
            Save_Write();
        if (gRaceEnd != RACE_END_NONE)
        {
            gContext->menuCursor = OPTIONS_ROW_SETTINGS;
            gRaceEnd = RACE_END_OPTIONS;
        }
        else
            FrontEnd_GoBack();
    }
    if (gKeysPressed & BUTTON_B)
    {
        gCameraOption = gContext->keptCamera;
        gMetricUnits = gContext->keptUnits;
        gHudShown = gContext->keptHud;
        gContext->actionCam = gContext->keptActionCam;
        gContext->transmission = gContext->keptTransmission;
        if (gRaceEnd != RACE_END_NONE)
        {
            gContext->menuCursor = OPTIONS_ROW_SETTINGS;
            gRaceEnd = RACE_END_OPTIONS;
        }
        else
            FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    if (gKeysPressed & BUTTON_UP)
    {
        if (gContext->menuCursor > 0)
        {
            gContext->menuCursor--;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        s32 cursor = gContext->menuCursor;

        if (gContext->gameMode == MODE_DRAG && gRaceEnd != RACE_END_NONE ? cursor < 3 : cursor < 4)
        {
            gContext->menuCursor++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if (gKeysPressed & BUTTON_LEFT)
    {
        if (CURSOR_SETTING.shown == CURSOR_SETTING.value)
            CURSOR_SETTING.shown = CURSOR_SETTING.maximum;
        else
            CURSOR_SETTING.shown--;
        ApplySettings();
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if (gKeysPressed & BUTTON_RIGHT)
    {
        if (CURSOR_SETTING.shown == CURSOR_SETTING.maximum)
            CURSOR_SETTING.shown = CURSOR_SETTING.value;
        else
            CURSOR_SETTING.shown++;
        ApplySettings();
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    return 0;
}

/* rom:0x1232A0 -- SETTINGS drawn: five of the context's setting rows, each its label
 * and its value (a text from its options, or a number); the last row greyed when the
 * settings are opened from the pause of a drag race; the row under the cursor blinks. */
s32 Settings_Draw(struct World *world)
{
    char text[52];
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_SETTINGS);
    for (i = 0; i < SETTING_ROWS; i++)
    {
        s32 colour;

        if (gContext->gameMode == MODE_DRAG && gRaceEnd != RACE_END_NONE && i == 4)
            colour = COLOUR_LOCKED;
        else if (gContext->menuCursor == i)
            colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
        else
            colour = COLOUR_ROW;
        Text_DrawStyled(STYLE_LARGE, SETTING(i).label, x + LABEL_OFFSET, y, ALIGN_RIGHT,
                        colour);
        if (gContext->gameMode == MODE_DRAG && gRaceEnd != RACE_END_NONE && i == 4)
            colour = COLOUR_LOCKED;
        else
            colour = COLOUR_ROW;
        if (SETTING(i).isList)
            Text_DrawStyled(STYLE_LARGE,
                            SETTING(i).options[SETTING(i).shown],
                            x + VALUE_OFFSET, y, ALIGN_LEFT, colour);
        else
        {
            Text_FormatNumber(SETTING(i).shown, text);
            Text_DrawStyled(STYLE_LARGE, (u32)text, x + VALUE_OFFSET, y, ALIGN_LEFT, colour);
        }
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_CHANGES);
    Menu_EndDraw(gContext->gameMode == MODE_DRAG && gRaceEnd != RACE_END_NONE ? 4 : 5, 0);
    return 0;
}

/* rom:0x123428 -- the SELECT LANGUAGE screen's frame: A takes the row's
 * language (written to the save outside a link game) and goes back, or,
 * while a race's end is set, puts the cursor on row 2 and sets that end to
 * 2; B does the same without a language; up and down move over the four
 * rows. */
s32 SelectLanguage_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gContext->menuCursor = 0;
    }
    SelectLanguage_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        /* matching: one case per language, four identical bodies; cases
         * sharing one body fold into a range test */
        switch (gContext->menuCursor)
        {
        case LANGUAGE_ENGLISH:
            gLanguage = gContext->menuCursor;
            break;
        case LANGUAGE_FRENCH:
            gLanguage = gContext->menuCursor;
            break;
        case LANGUAGE_ITALIAN:
            gLanguage = gContext->menuCursor;
            break;
        case LANGUAGE_GERMAN:
            gLanguage = gContext->menuCursor;
            break;
        }
        if (gLinkMode == LINK_NONE)
            Save_Write();
        if (gRaceEnd != RACE_END_NONE)
        {
            gContext->menuCursor = OPTIONS_ROW_LANGUAGE;
            gRaceEnd = RACE_END_OPTIONS;
        }
        else
            FrontEnd_GoBack();
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        if (gRaceEnd != RACE_END_NONE)
        {
            gContext->menuCursor = OPTIONS_ROW_LANGUAGE;
            gRaceEnd = RACE_END_OPTIONS;
        }
        else
            FrontEnd_GoBack();
    }
    if (gKeysPressed & BUTTON_UP)
    {
        gContext->menuCursor--;
        if (gContext->menuCursor < 0)
            gContext->menuCursor = 0;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        gContext->menuCursor++;
        if (gContext->menuCursor > LANGUAGES - 1)
            gContext->menuCursor = LANGUAGES - 1;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}

/* rom:0x12359C -- the CREDITS screen's frame: A or B goes back, or, while
 * a race's end is set, puts the cursor on row 3 and sets that end to 2. */
s32 CreditsMenu_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gContext->menuCursor = 0;
    }
    CreditsMenu_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        if (gRaceEnd != RACE_END_NONE)
        {
            gContext->menuCursor = OPTIONS_ROW_CREDITS;
            gRaceEnd = RACE_END_OPTIONS;
        }
        else
            FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    if (gKeysPressed & BUTTON_B)
    {
        if (gRaceEnd != RACE_END_NONE)
        {
            gContext->menuCursor = OPTIONS_ROW_CREDITS;
            gRaceEnd = RACE_END_OPTIONS;
        }
        else
            FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    return 0;
}

/* rom:0x123650 -- the MINI GAMES screen's frame: A opens the row's mini-game when it is
 * open (the context's rulesStarted cleared, and for the second rulesGame and
 * rulesFromEvent too), B goes back (to SCREEN_MAIN_MENU with * the screens' stack
 * emptied when nothing is on it), up and down move over the four rows. */
s32 MiniGames_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    MiniGames_Draw(world);
    if ((gKeysPressed & BUTTON_A) && MiniGames_TestMask(gContext->menuCursor))
    {
        switch (gContext->menuCursor)
        {
        case MINI_GAME_ENGINE:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            gContext->rulesStarted = 0;
            FrontEnd_GoToScreen(SCREEN_ENGINE_TUNING_RESULTS);
            break;
        case MINI_GAME_NITROUS:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            gContext->rulesStarted = 0;
            gContext->rulesGame = RULES_MINI_GAME;
            gContext->rulesFromEvent = 0;
            FrontEnd_GoToScreen(SCREEN_MINI_GAME_RULES);
            break;
        case MINI_GAME_DYNO:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            gContext->rulesStarted = 0;
            FrontEnd_GoToScreen(SCREEN_DYNO_RUN_RESULTS);
            break;
        case MINI_GAME_PRESSURE:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            gContext->rulesStarted = 0;
            FrontEnd_GoToScreen(SCREEN_PRESSURE_TUNING_RESULTS);
            break;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        if (gContext->stackDepth == 0)
        {
            FrontEnd_GoToScreen(SCREEN_MAIN_MENU);
            Context_ResetStack();
        }
        else
            FrontEnd_GoBack();
    }
    if (gKeysPressed & BUTTON_UP)
    {
        gContext->menuCursor--;
        if (gContext->menuCursor < 0)
            gContext->menuCursor = 0;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        gContext->menuCursor++;
        if (gContext->menuCursor > MINI_GAME_COUNT - 1)
            gContext->menuCursor = MINI_GAME_COUNT - 1;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}

/* rom:0x12381C -- the MINI GAMES menu drawn: its four rows, a locked one
 * greyed, the one under the cursor blinking when it is open. */
s32 MiniGames_Draw(struct World *world)
{
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_MINIGAMES);
    for (i = 0; i < MINI_GAME_COUNT; i++)
    {
        s32 colour;

        if (i == gContext->menuCursor)
        {
            if (!MiniGames_TestMask(i))
                colour = COLOUR_LIT;
            else
                colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
        }
        else
            colour = !MiniGames_TestMask(i) ? COLOUR_LOCKED : COLOUR_ROW;
        Text_DrawStyled(STYLE_LARGE, sMiniGameRows[i], x, y, ALIGN_LEFT, colour);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(MINI_GAME_COUNT, 0);
    return 0;
}

/* PROFILE's rows. */
enum
{
    PROFILE_ROW_VIEW,
    PROFILE_ROW_STATS,
    PROFILE_ROW_HIGH_SCORES,
    PROFILE_ROW_OPTIONS
};

/* rom:0x1238E4 -- PROFILE's frame. */
s32 ProfileMenu_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    ProfileMenu_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        switch (gContext->menuCursor + gContext->menuScroll)
        {
        case PROFILE_ROW_VIEW:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            FrontEnd_GoToScreen(SCREEN_VIEW_PROFILE);
            break;
        case PROFILE_ROW_STATS:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            FrontEnd_GoToScreen(SCREEN_PLAYER_STATS);
            break;
        case PROFILE_ROW_HIGH_SCORES:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            FrontEnd_GoToScreen(SCREEN_HIGH_SCORES);
            break;
        case PROFILE_ROW_OPTIONS:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            FrontEnd_GoToScreen(SCREEN_OPTIONS);
            break;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    if (gKeysPressed & BUTTON_UP)
    {
        gContext->menuCursor--;
        if (gContext->menuCursor < 0)
            gContext->menuCursor = 0;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        gContext->menuCursor++;
        if (gContext->menuCursor > PROFILE_ROWS - 1)
            gContext->menuCursor = PROFILE_ROWS - 1;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}

extern const char sSlashText[];             /* the "/" between a count and its total */

#define LABEL_X             148
#define VALUE_X             156
#define VALUE_COLOUR        COLOUR_GOLD
#define CARS                18
#define EVENTS              80

/* rom:0x123A28 -- the VIEW PROFILE screen drawn: the profile's name, the
 * cars owned out of 18, the events done out of 80 and the career's
 * percentage. */
s32 ViewProfile_Draw(struct World *world)
{
    char text[20];
    char total[20];

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_VIEW_PROFILE);
    Text_DrawStyled(STYLE_LARGE, TEXT_NAMEC, LABEL_X, 28, ALIGN_RIGHT, 0);
    Text_DrawStyled(STYLE_LARGE, (u32)gProfileName, VALUE_X, 28, ALIGN_LEFT, VALUE_COLOUR);
    Text_DrawStyled(STYLE_LARGE, TEXT_CARS_OWNED, LABEL_X, 64, ALIGN_RIGHT, 0);
    Text_FormatNumber(Car_CountOwned(), text);
    strcat(text, sSlashText);
    Text_FormatNumber(CARS, total);
    strcat(text, total);
    Text_DrawStyled(STYLE_LARGE, (u32)text, VALUE_X, 64, ALIGN_LEFT, VALUE_COLOUR);
    Text_DrawStyled(STYLE_LARGE, TEXT_EVENTS_COMPLETE, LABEL_X, 82, ALIGN_RIGHT, 0);
    Text_FormatNumber(Career_CountEventsDone(), text);
    strcat(text, sSlashText);
    Text_FormatNumber(EVENTS, total);
    strcat(text, total);
    Text_DrawStyled(STYLE_LARGE, (u32)text, VALUE_X, 82, ALIGN_LEFT, VALUE_COLOUR);
    Text_DrawStyled(STYLE_LARGE, TEXT_PER_GAME_COMPLETE, LABEL_X, 100, ALIGN_RIGHT, 0);
    Text_FormatNumber(Career_GetPercentDone(), text);
    strcat(text, sPercentText);
    Text_DrawStyled(STYLE_LARGE, (u32)text, VALUE_X, 100, ALIGN_LEFT, VALUE_COLOUR);
    FrontEnd_DrawHints(world, HINT_BACK | HINT_EDIT_NAME);
    return 0;
}

/* The licence's rows. */
enum
{
    LICENSE_ROW_NAME,
    LICENSE_ROW_AGE,
    LICENSE_ROW_HOMETOWN
};

#define LICENSE_ROWS        3

/* rom:0x123B6C -- the EDIT LICENSE screen's frame (front_end_menus.c's EditLicense_Draw
 * draws it): A edits the row (the name and the home town on the name entry's state's
 * keyboard, the context's keyboardMode telling which, then SCREEN_NAME_ENTRY; the age
 * on SCREEN_AGE), B goes back, up and down move over three rows. Nothing in the sources
 * opens this screen. */
s32 EditLicense_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    EditLicense_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        switch (gContext->menuCursor + gContext->menuScroll)
        {
        case LICENSE_ROW_NAME:
            gContext->keyboardMode = NAME_BY_KEYBOARD;
            NameEntry_Open(world);
            FrontEnd_GoToScreen(SCREEN_NAME_ENTRY);
            break;
        case LICENSE_ROW_AGE:
            FrontEnd_GoToScreen(SCREEN_AGE);
            break;
        case LICENSE_ROW_HOMETOWN:
            gContext->keyboardMode = TOWN_BY_KEYBOARD;
            NameEntry_Open(world);
            FrontEnd_GoToScreen(SCREEN_NAME_ENTRY);
            break;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    if (gKeysPressed & BUTTON_UP)
    {
        gContext->menuCursor--;
        if (gContext->menuCursor < 0)
            gContext->menuCursor = 0;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        gContext->menuCursor++;
        if (gContext->menuCursor > LICENSE_ROWS - 1)
            gContext->menuCursor = LICENSE_ROWS - 1;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}
