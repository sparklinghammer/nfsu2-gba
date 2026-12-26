/* rom:0x122498..0x122894 -- the OPTIONS screen (AUDIO, SETTINGS, LANGUAGE,
 * CREDITS, DELETE PROFILE): its frame and its draw. Opened from the race's
 * pause, only the first three rows can be reached, and they are handed to the
 * race's routine through the race's end (gRaceEnd, 0x03005540, 3 to 6) rather
 * than opened as screens. Readings by the code; the texts' names are
 * reports/strings_keyed.json's. */
#include "global.h"
#include "front_end.h"
#include "message_box.h"
#include "world.h"
#include "game_state.h"
#include "screens.h"
#include "pictures.h"
#include "sound.h"
#include "text.h"
#include "link_exchange.h"
#include "race.h"
#include "text_ids.h"
#include "menu_common.h"

s32 OptionsMenu_Draw(struct World *world);

/* rom:0x122498 -- the OPTIONS screen's frame (OptionsMenu_Draw draws it). A on the
 * first four rows opens the row's screen (the sound, the settings, the languages or the
 * credits); from the race's pause it sets the race's end to the row's
 * (RACE_END_FIRST_OPTION on) instead and starts the screen again. A on the fifth row,
 * outside the pause, asks DELETE ALL GAME DATA?, and on yes leaves the link game,
 * clears the profile (Profile_Delete), says DELETED PROFILE and opens the name entry's
 * state's keyboard for a new name (SCREEN_NAME_ENTRY). B goes back: to the pause (its
 * OPTIONS row) when entered from it, to the options when entered from one of their
 * screens, otherwise to the screen before. Up and down move over the rows, two fewer
 * from the pause. */
s32 OptionsMenu_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    OptionsMenu_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        switch (gContext->menuCursor)
        {
        case OPTIONS_ROW_AUDIO:
            if (gRaceEnd != RACE_END_NONE)
            {
                gContext->screenStarted = 0;
                gRaceEnd = RACE_END_FIRST_OPTION;
            }
            else
                FrontEnd_GoToScreen(SCREEN_AUDIO);
            break;
        case OPTIONS_ROW_SETTINGS:
            if (gRaceEnd != RACE_END_NONE)
            {
                gContext->screenStarted = 0;
                gRaceEnd = RACE_END_FIRST_OPTION + OPTIONS_ROW_SETTINGS;
            }
            else
                FrontEnd_GoToScreen(SCREEN_SETTINGS);
            break;
        case OPTIONS_ROW_LANGUAGE:
            if (gRaceEnd != RACE_END_NONE)
            {
                gContext->screenStarted = 0;
                gRaceEnd = RACE_END_FIRST_OPTION + OPTIONS_ROW_LANGUAGE;
            }
            else
                FrontEnd_GoToScreen(SCREEN_LANGUAGE);
            break;
        case OPTIONS_ROW_CREDITS:
            if (gRaceEnd != RACE_END_NONE)
            {
                gContext->screenStarted = 0;
                gRaceEnd = RACE_END_FIRST_OPTION + OPTIONS_ROW_CREDITS;
            }
            else
                gExitCode = EXIT_TO_CREDITS;
            break;
        case OPTIONS_ROW_DELETE:
            if (gRaceEnd == RACE_END_NONE
             && MessageBox_Confirm(TEXT_DELETE_ALL_GAME_DATA, MESSAGE_NO_LINE, NULL, BOX_FILL,
                                   BOX_COLOUR, BOX_COLOUR, 0))
            {
                gLinkMode = LINK_NONE;
                Profile_Delete();
                MessageBox_Show(TEXT_DELETEDPROFILE, MESSAGE_NO_LINE, NULL, BOX_FILL, BOX_COLOUR,
                                BOX_COLOUR);
                gContext->keyboardMode = NAME_BY_KEYBOARD;
                NameEntry_Open(&gShownScreen);
                FrontEnd_GoToScreen(SCREEN_NAME_ENTRY);
            }
            break;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        if (gRaceEnd == RACE_END_OPTIONS)
        {
            gContext->screenStarted = 0;
            gContext->menuCursor = PAUSE_ROW_OPTIONS;
            gRaceEnd = RACE_END_PAUSED;
        }
        else if (gRaceEnd > RACE_END_OPTIONS)
        {
            gContext->screenStarted = 0;
            gContext->menuCursor = 0;
            gRaceEnd = RACE_END_OPTIONS;
        }
        else
            FrontEnd_GoBack();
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

        if (gRaceEnd != RACE_END_NONE ? cursor < OPTIONS_ROW_LANGUAGE : cursor < OPTIONS_ROW_DELETE)
        {
            gContext->menuCursor++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    return 0;
}

#define COLOUR_LOCKED       COLOUR_GREY

/* rom:0x122730 -- OPTIONS drawn: AUDIO, SETTINGS and LANGUAGE, then
 * CREDITS and DELETE PROFILE, those two greyed from the race's pause; the
 * row under the cursor blinks. */
s32 OptionsMenu_Draw(struct World *world)
{
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 i;
    s32 colour;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_OPTIONS);
    for (i = 0; i < 3; i++)
    {
        Text_DrawStyled(STYLE_LARGE, sOptionsRows[i], x, y, ALIGN_LEFT,
                        gContext->menuCursor == i ? (MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW)
                        : COLOUR_ROW);
        y += MENU_ROW_HEIGHT;
    }
    if (gRaceEnd != RACE_END_NONE)
        colour = COLOUR_LOCKED;
    else if (gContext->menuCursor == OPTIONS_ROW_CREDITS)
        colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
    else
        colour = COLOUR_ROW;
    Text_DrawStyled(STYLE_LARGE, sOptionsRows[i], x, y, ALIGN_LEFT, colour);
    y += MENU_ROW_HEIGHT;
    if (gRaceEnd != RACE_END_NONE)
        colour = COLOUR_LOCKED;
    else if (gContext->menuCursor == OPTIONS_ROW_DELETE)
        colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
    else
        colour = COLOUR_ROW;
    Text_DrawStyled(STYLE_LARGE, TEXT_DELPROFILE, x, y, ALIGN_LEFT, colour);
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(gRaceEnd != RACE_END_NONE ? 3 : 5, 0);
    return 0;
}
