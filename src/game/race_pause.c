/* rom:0x12553C..0x12591C -- the race's pause menu (PAUSED): CONTINUE,
 * QUIT and OPTIONS, the last greyed and out of reach in a link game; then
 * the frame of another screen of the paused race, whose B resumes it.
 * Readings by the code; the texts' names are reports/strings_keyed.json's. */
#include "global.h"
#include "front_end.h"
#include "message_box.h"
#include "world.h"
#include "link.h"
#include "race.h"
#include "sound.h"
#include "pictures.h"
#include "text.h"
#include "career.h"
#include "game_state.h"
#include "link_exchange.h"
#include "text_ids.h"
#include "screens.h"
#include "menu_common.h"

s32 PauseMenu_Draw(struct World *world);

#define PAUSE_ROWS          3
#define EXIT_RESUME         1

/* rom:0x12553C -- the pause menu's frame: it marks the race's end as the pause
 * (gRaceEnd, RACE_END_PAUSED), reads the buttons, then draws (PauseMenu_Draw).
 * CONTINUE, or B, resumes the race (Link_CancelPause in a link game, else exit
 * code 1 with a fade out). QUIT asks QUIT: ARE YOU SURE? and on yes quits with
 * EXIT_QUIT: in a link game (unless the link is lost) through Link_SendQuit
 * to SCREEN_MAIN_MENU; otherwise with SCREEN_EVENTS asked for and the career's mode put
 * back when careerRace is set (the main loop then asks for SCREEN_CHALLENGE instead),
 * else to SCREEN_MAIN_MENU. OPTIONS, outside a link game,
 * restarts the screen on row 0 with the race's end set to RACE_END_OPTIONS. B also asks for
 * the race's music again (exitMusic). */
s32 PauseMenu_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        gRaceEnd = RACE_END_PAUSED;
        gContext->screenStarted = 1;
    }
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        switch (gContext->menuCursor)
        {
        case PAUSE_ROW_CONTINUE:
            if (gLinkMode != LINK_NONE)
                Link_CancelPause();
            else
            {
                gExitCode = EXIT_RESUME;
                gScreenFade = FADE_OUT;
            }
            break;
        case PAUSE_ROW_QUIT:
        {
            s32 answer = MessageBox_Confirm(TEXT_QUIT_SURE, MESSAGE_NO_LINE, NULL, BOX_FILL,
                                            BOX_COLOUR, BOX_COLOUR, 0);

            if (answer != 0)
            {
                if (gLinkMode != LINK_NONE)
                {
                    if (answer != MESSAGE_LINK_LOST)
                    {
                        Link_SendQuit();
                        gExitCode = EXIT_QUIT;
                        gScreenFade = FADE_OUT;
                        gRacePhase = RACE_QUIT;
                        Context_ResetStack();
                        gContext->requestedScreen = SCREEN_MAIN_MENU;
                    }
                }
                else
                {
                    gExitCode = EXIT_QUIT;
                    gScreenFade = FADE_OUT;
                    gRacePhase = RACE_QUIT;
                    gKeptScore = gLinkMode;
                    Context_ResetStack();
                    if (gContext->careerRace)
                    {
                        gContext->gameMode = gCareerMode;
                        gContext->requestedScreen = SCREEN_EVENTS;
                    }
                    else
                        gContext->requestedScreen = gContext->careerRace;
                }
            }
            break;
        }
        case PAUSE_ROW_OPTIONS:
            if (gLinkMode == LINK_NONE)
            {
                gContext->screenStarted = 0;
                gContext->menuCursor = 0;
                gRaceEnd = RACE_END_OPTIONS;
            }
            break;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        if (gLinkMode != LINK_NONE)
            Link_CancelPause();
        else
        {
            gExitCode = EXIT_RESUME;
            gScreenFade = FADE_OUT;
        }
        Sound_PlayEvent(SOUND_BACK, 1);
        Music_Request(gContext->exitMusic);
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
        s32 last = PAUSE_ROW_QUIT;

        if (gLinkMode == LINK_NONE)
            last = PAUSE_ROWS - 1;
        gContext->menuCursor++;
        if (gContext->menuCursor > last)
            gContext->menuCursor = last;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    PauseMenu_Draw(world);
    return 0;
}

#define COLOUR_LOCKED       COLOUR_GREY

/* rom:0x1257A8 -- the pause menu drawn: its three rows, OPTIONS greyed in
 * a link game, the row under the cursor blinking. */
s32 PauseMenu_Draw(struct World *world)
{
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_PAUSED);
    for (i = 0; i < PAUSE_ROWS; i++)
    {
        s32 colour;

        if (gLinkMode != LINK_NONE && i == PAUSE_ROW_OPTIONS)
            colour = COLOUR_LOCKED;
        else if (i == gContext->menuCursor)
            colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
        else
            colour = COLOUR_ROW;
        Text_DrawStyled(STYLE_LARGE, sPauseTexts[i], x, y, ALIGN_LEFT, colour);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(PAUSE_ROWS, 0);
    return 0;
}

#define PAUSE_PAGE_ROWS     4

/* rom:0x125850 -- the frame of a screen of the paused race whose draw,
 * front_end_menus.c's PauseRows_Draw, draws nothing: B resumes the race (exit
 * code 1, a fade out); up and down move a cursor over four rows. */
s32 PauseRows_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    PauseRows_Draw(world);
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        gExitCode = EXIT_RESUME;
        gScreenFade = FADE_OUT;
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
        if (gContext->menuCursor > PAUSE_PAGE_ROWS - 1)
            gContext->menuCursor = PAUSE_PAGE_ROWS - 1;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}
