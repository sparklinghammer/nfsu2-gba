/* rom:0x124870..0x124AD4 -- the CIRCUIT screen, under UNDERGROUND
 * CHALLENGE (challenge_menu.c): its three rows, LEVEL 1 to LEVEL 3, are
 * the game modes 2 to 4, each with its progress gauge (challenge_menu.c's
 * ChallengeMenu_DrawGauge). Readings by the code; the rows' names are their texts
 * (0x26D to 0x26F, the title 0x58). */
#include "global.h"
#include "front_end.h"
#include "world.h"
#include "pictures.h"
#include "screens.h"
#include "sound.h"
#include "text.h"
#include "game_state.h"
#include "text_ids.h"

s32 CircuitMenu_Draw(struct World *world);

#define LEVELS              3

/* rom:0x124870 -- the CIRCUIT screen's frame (CircuitMenu_Draw draws it): A
 * sets the game mode to the row's level (2 to 4) and opens SCREEN_EVENTS; B
 * goes back (to UNDERGROUND CHALLENGE, SCREEN_CHALLENGE, with the stack emptied
 * when nothing is on it); up and down move over the three rows. The
 * context's menuCursorReset puts the cursor back on row 0. */
s32 CircuitMenu_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        if (gContext->menuCursorReset == 1)
        {
            gContext->menuCursor = 0;
            gContext->menuCursorReset = 0;
        }
        gContext->screenStarted = 1;
    }
    CircuitMenu_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        gContext->cursorOnNextEvent = 1;
        gContext->gameMode = gContext->menuCursor + CAREER_LEVEL_1;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        FrontEnd_GoToScreen(SCREEN_EVENTS);
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        if (gContext->stackDepth == 0)
        {
            FrontEnd_GoToScreen(SCREEN_CHALLENGE);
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
        if (gContext->menuCursor > LEVELS - 1)
            gContext->menuCursor = LEVELS - 1;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}

#define FIRST_LEVEL_GAUGE   3               /* ChallengeMenu_DrawGauge's row for LEVEL 1 */

/* rom:0x1249B4 -- the CIRCUIT screen drawn: three rows, each with its
 * level's progress gauge, its percentage and, at 100, a tick (picture
 * 151); the row under the cursor blinks. */
s32 CircuitMenu_Draw(struct World *world)
{
    char text[8];
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 indent = 12;
    s32 offset = indent - 60;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_CIRCUIT);
    for (i = 0; i < LEVELS; i++)
    {
        s32 colour;

        if (i == gContext->menuCursor)
            colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
        else
            colour = COLOUR_ROW;
        Text_DrawStyled(STYLE_LARGE, sLevelTexts[i], x - offset, y, ALIGN_RIGHT, colour);
        ChallengeMenu_DrawGauge(world, x + 64 - indent, y + 4, i + FIRST_LEVEL_GAUGE);
        Text_FormatNumber(gContext->percentDone, text);
        strcat(text, sPercentText);
        Text_DrawStyled(STYLE_SMALL, (u32)text, PERCENT_X - indent, y + 2, ALIGN_RIGHT, 0);
        if (gContext->percentDone == 100)
            Picture_DrawWithFlags(world, PICTURE_DONE, DONE_X, y);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(LEVELS, 0);
    return 0;
}
