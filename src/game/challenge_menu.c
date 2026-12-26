/* rom:0x124350..0x124870 -- the UNDERGROUND CHALLENGE screen's frame, its
 * progress gauges and its drawing.
 *
 * The screen's five rows are CIRCUIT, DRAG, DRIFT, BONUS and GARAGE (texts 0x1D1
 * for the title, the first three from sChallengeModeTexts (0x0878D4D0), then 0x39
 * and 0xD3). Its draw, ChallengeMenu_Draw, matched in the
 * four-hundred-and-twenty-eighth batch: each of the first three rows has a
 * progress gauge (ChallengeMenu_DrawGauge below) with its percentage, BONUS the
 * mini-games' gauge. Readings by the code; the rows' names are their texts. */
#include "global.h"
#include "front_end.h"
#include "world.h"
#include "engine_text.h"
#include "career.h"
#include "pictures.h"
#include "screens.h"
#include "text.h"
#include "sound.h"
#include "game_state.h"
#include "text_ids.h"

s32 ChallengeMenu_Draw(struct World *world);

#define CHALLENGE_ROWS      5

/* rom:0x124350 -- the UNDERGROUND CHALLENGE screen's frame: A on CIRCUIT opens
 * SCREEN_CIRCUIT; on DRAG and DRIFT sets the game mode and opens SCREEN_EVENTS; on
 * BONUS opens SCREEN_CHALLENGE_LIST; on GARAGE asks for SCREEN_CHALLENGE with
 * EXIT_TO_GARAGE and the garage's first panel. B goes back (to SCREEN_MAIN_MENU with
 * the stack emptied when nothing is on it); up and down move over the five rows. The
 * context's menuCursorReset puts the cursor back on row 0. */
s32 ChallengeMenu_Run(struct World *world)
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
    ChallengeMenu_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        gContext->cursorOnNextEvent = 1;
        if (gContext->menuCursor == CHALLENGE_ROW_GARAGE)
        {
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            gContext->requestedScreen = SCREEN_CHALLENGE;
            gExitCode = EXIT_TO_GARAGE;
            gContext->garageMode = PANEL_LIST;
        }
        else if (gContext->menuCursor == CHALLENGE_ROW_BONUS)
        {
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            FrontEnd_GoToScreen(SCREEN_CHALLENGE_LIST);
        }
        else
        {
            switch (gContext->menuCursor)
            {
            case CHALLENGE_ROW_DRAG:
                gContext->gameMode = CAREER_DRAG;
                break;
            case CHALLENGE_ROW_DRIFT:
                gContext->gameMode = CAREER_DRIFT;
                break;
            }
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            if (gContext->menuCursor == CHALLENGE_ROW_CIRCUIT)
                FrontEnd_GoToScreen(SCREEN_CIRCUIT);
            else
                FrontEnd_GoToScreen(SCREEN_EVENTS);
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
        if (gContext->menuCursor > CHALLENGE_ROWS - 1)
            gContext->menuCursor = CHALLENGE_ROWS - 1;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}

#define GAUGE_EMPTY         4               /* the gauge's picture; +n, n tenths full */
#define MINI_GAME_SLOTS     10
#define CIRCUIT_MODES       0               /* the circuit's three levels together */
#define MINI_GAMES_GAUGE    6

/* rom:0x124514 -- a progress gauge at (x, y), a picture of 0 to 10 steps: for the
 * mini-games one step for each of the ten spent; for the circuit row (0) the events
 * done in its three levels out of theirs; for the drag's and the drift's rows those of
 * their mode. The percentage is kept at the context's percentDone for the drawer, which
 * writes it after the gauge. */
void ChallengeMenu_DrawGauge(struct World *world, u16 x, u16 y, u8 which)
{
    s32 total = 0;
    s32 done = 0;
    s32 steps = 0;
    s32 i;

    if (which == MINI_GAMES_GAUGE)
    {
        total = MINI_GAME_SLOTS;
        for (i = 0; i < total; i++)
        {
            if (MiniGames_TestSpent(i))
                steps++;
        }
        Picture_DrawWithFlags(world, GAUGE_EMPTY, x, y);
        Picture_DrawWithFlags(world, GAUGE_EMPTY + steps, x, y);
        gContext->percentDone = steps * 10;
    }
    else
    {
        if (which == CIRCUIT_MODES)
        {
            for (i = 2; i <= 4; i++)
            {
                total += sModeEvents[i][MODE_EVENT_COUNT];
                if (gContext->eventsDone[i] != NO_EVENTS)
                    done += gContext->eventsDone[i];
            }
        }
        else
        {
            total = sModeEvents[which - 1][MODE_EVENT_COUNT];
            done = gContext->eventsDone[which - 1] == NO_EVENTS ? 0
                   : gContext->eventsDone[which - 1];
        }
        total = 300 / total * done;
        steps = total / 3;
        gContext->percentDone = steps;
        steps /= 10;
        Picture_DrawWithFlags(world, GAUGE_EMPTY, x, y);
        Picture_DrawWithFlags(world, GAUGE_EMPTY + steps, x, y);
    }
}

/* not const: the draw keeps the entry's address at sp+16 (str r0, [sp, #16]
   at 0x08124690) and reads the entry again through it for
   Text_ResolveString (0x08124718); declared const, the entry's value is
   kept instead */
extern u32 sChallengeModeTexts[3];          /* CIRCUIT, DRAG, DRIFT */

/* A row's colour: it blinks under the cursor. */
#define ROW_COLOUR(row)                                                 \
    (gContext->menuCursor == (row) ? (MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW) : COLOUR_ROW)

/* rom:0x12463C -- the UNDERGROUND CHALLENGE screen drawn: CIRCUIT, DRAG
 * and DRIFT with a progress gauge each (ChallengeMenu_DrawGauge with 0, 1
 * and 2), its percentage and, at 100, a tick (picture 151); BONUS with the
 * mini-games' gauge; GARAGE. The row under the cursor blinks. Each label
 * is drawn at x - (indent - 60), 48 pixels right of the menu's column.
 *
 * It was an attempt from the hundred-and-twentieth batch to the
 * four-hundred-and-twenty-eighth. What the cartridge's code asked for,
 * each said where it is written: the colour as a nested test, the label's
 * offset in a variable (so that fold keeps indent - 60 whole), that
 * variable local to the loop's body for the three rows and a second one
 * for the last two rows, and the table not const. */
s32 ChallengeMenu_Draw(struct World *world)
{
    char text[8];
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 indent = 12;
    s32 i;
    s32 colour;
    s32 offset;         /* the label's offset, for BONUS and GARAGE */

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_UCHALLENGE);
    for (i = 0; i < 3; i++)
    {
        u32 label;
        /* the loop's own offset: 12 - 60 is worked out in the loop (movs r5,
           #12; subs r5, #60 at 0x08124694), and the label's x, 36 - r5, only
           as the call's argument (movs r6, #36; subs r2, r6, r5 at 0x081246A2,
           after the stack arguments). loop.c moves a subtraction into the
           argument's move only when its registers are invariant, which a
           variable read after the loop is not: the function's offset there
           gives the subtraction before the stores */
        s32 rowOffset;

        /* a nested test: the row under the cursor shares the dim phase's 8
           (movs r2, #0 at 0x08124682, movs r2, #8 at 0x08124688) */
        if (i == gContext->menuCursor)
            colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
        else
            colour = COLOUR_ROW;
        label = sChallengeModeTexts[i];
        rowOffset = indent - 60;
        Text_DrawStyled(STYLE_LARGE, label, x - rowOffset, y, ALIGN_RIGHT, colour);
        ChallengeMenu_DrawGauge(world, x + 64 - indent, y + 4, i);
        Text_FormatNumber(gContext->percentDone, text);
        strcat(text, sPercentText);
        Text_DrawStyled(STYLE_SMALL, (u32)text, PERCENT_X - indent, y + 2, ALIGN_RIGHT, 0);
        if (gContext->percentDone == 100)
        {
            Text_Width(&sSmallStyle, Text_ResolveString(gLanguage, sChallengeModeTexts[i]));
            Picture_DrawWithFlags(world, PICTURE_DONE, DONE_X, y);
        }
        y += MENU_ROW_HEIGHT;
    }
    /* the rows after the loop read the loop's 12 - 60 (r5): cse2 finds it
       there (movs r0, #36; subs r2, r0, r5 at 0x0812473E, and at
       0x081247E6 for GARAGE) */
    offset = indent - 60;
    Text_DrawStyled(STYLE_LARGE, TEXT_BONUS, x - offset, y, ALIGN_RIGHT,
                    ROW_COLOUR(CHALLENGE_ROW_BONUS));
    ChallengeMenu_DrawGauge(world, x + 64 - indent, y + 4, MINI_GAMES_GAUGE);
    Text_FormatNumber(gContext->percentDone, text);
    strcat(text, sPercentText);
    Text_DrawStyled(STYLE_SMALL, (u32)text, PERCENT_X - indent, y + 2, ALIGN_RIGHT, 0);
    if (gContext->percentDone == 100)
        Picture_DrawWithFlags(world, PICTURE_DONE, DONE_X, y);
    y += MENU_ROW_HEIGHT;
    offset = indent - 60;
    Text_DrawStyled(STYLE_LARGE, TEXT_GARAGE, x - offset, y, ALIGN_RIGHT,
                    ROW_COLOUR(CHALLENGE_ROW_GARAGE));
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(5, 0);
    return 0;
}
