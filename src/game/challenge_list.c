/* rom:0x1262F0..0x1267F0 -- the challenge's list of events: its frame and
 * its drawing.
 *
 * The frame (ChallengeList_Run) draws the list, then reads the buttons: A
 * starts the event under the cursor unless it is refused, B goes back, Up
 * and Down move the cursor and scroll the window. It calls the drawing
 * before the drawing's definition, without a prototype, as the cartridge
 * does: the window's signed bytes are passed as ints.
 *
 * The drawing (ChallengeList_Draw): Rows first to last (signed bytes) are
 * drawn 12 pixels apart from y 28, each "<kind> <number>": the kind from a
 * table of four string ids (sEventKindTexts (0x0878D894): TEXT ids 0x10F to
 * 0x112) by row % 4, the number row / 4 + 1. A row whose event is refused
 * (EventSlotLocked, include/front_end.h) is drawn in colour 0x30, the others
 * in colour 8; the row under the cursor is drawn in colour 0 when refused and
 * blinks otherwise. A row whose mini-game is spent gets a picture after its
 * text. With arrows asked for, the background, the title and two arrows are
 * drawn first.
 *
 * Readings by the code. */
#include "global.h"
#include "front_end.h"
#include "world.h"
#include "engine_text.h"
#include "career.h"
#include "message_box.h"
#include "pictures.h"
#include "text.h"
#include "sound.h"
#include "game_state.h"
#include "text_ids.h"
#include "menu_common.h"
#include "screens.h"

#define COLOUR_LOCKED       COLOUR_GOLD
#define COLOUR_OPEN         COLOUR_GREY
#define LAST_SHOWN          9
#define LAST_ROW            8

/* rom:0x1262F0 -- the event list's frame. A starts the event under the cursor: a
 * refused one shows MessageBox_Show, otherwise its row goes to the context's miniGame
 * and the screen of its kind opens (row % 4: Engine Tuning's, the rules', Dyno Run's,
 * Pressure Tuning's). B goes back, to SCREEN_CHALLENGE when the stack is empty (the
 * window kept). Up and Down move the cursor over nine rows and scroll the window past
 * them. */
s32 ChallengeList_Run(struct World *world)
{
    s32 arrows;     /* the list's title and arrows drawn */

    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    /* matching: the 1 through a variable. The cartridge loads it into a
     * saved register before the other arguments and tests A and the row's
     * parity with that register; with a constant argument agbcc loads the
     * 1 into r3 at the call and again at the first test */
    arrows = 1;
    /* matching: called before its definition, without a prototype, so the
     * window's signed bytes are passed as ints */
    ChallengeList_Draw(world, (s8)gContext->menuScroll, (s8)gContext->menuEnd, arrows);
    if (gKeysPressed & BUTTON_A)
    {
        if (EventSlotLocked(gContext->menuCursor + gContext->menuScroll))
            MessageBox_Show(TEXT_EVENT_IS_LOCKED, MESSAGE_NO_LINE, 0, BOX_FILL, BOX_COLOUR,
                            BOX_COLOUR);
        else
        {
            gContext->miniGame = gContext->menuCursor + gContext->menuScroll;
            gContext->challengeEvent = 1;
            gContext->careerRace = 0;
            /* the row read again: the stores above may have changed it */
            switch ((gContext->menuCursor + gContext->menuScroll) % MINI_GAME_COUNT)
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
            default:
                /* matching: a dead store. The cartridge shares the four
                 * cases' FrontEnd_GoToScreen call (cross-jumping); agbcc
                 * does that only when the last case's break is still there
                 * at its last jump pass, which a default holding code that
                 * flow.c deletes gives. Any such statement gives the same
                 * bytes; the MINI GAMES frame (profile_screens.c), with no
                 * default, keeps four calls in the cartridge and here. */
                arrows = 0;
                break;
            }
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        if (gContext->stackDepth == 0)
        {
            u8 scroll = gContext->menuScroll;
            u8 end = gContext->menuEnd;

            FrontEnd_GoToScreen(SCREEN_CHALLENGE);
            Context_ResetStack();
            gContext->menuScroll = scroll;
            gContext->menuEnd = end;
        }
        else
            FrontEnd_GoBack();
    }
    if (gKeysPressed & BUTTON_UP)
    {
        if (gContext->menuCursor == 0)
        {
            if (gContext->menuScroll != 0)
            {
                gContext->menuScroll--;
                gContext->menuEnd--;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else
        {
            gContext->menuCursor--;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        if (gContext->menuCursor == LAST_ROW)
        {
            if (gContext->menuEnd <= LAST_SHOWN)
            {
                gContext->menuScroll++;
                gContext->menuEnd++;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else if (gContext->menuCursor <= LAST_ROW)
        {
            gContext->menuCursor++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    return 0;
}

/* rom:0x1265D4 -- the list drawn, rows first to last. */
s32 ChallengeList_Draw(struct World *world, u8 first, u8 last, u8 arrows)
{
    s32 x = 36;
    s32 y = 28;
    s32 i;
    char text[100];
    char number[20];

    if (arrows)
    {
        ShownPage_CopyImage(gPictureBuffer);
        FrontEnd_DrawString(world, TEXT_BONUS);
        if ((s8)first > 0)
            FrontEnd_DrawUpArrow(world, 20, y, 0, TRUE);
        else
            FrontEnd_DrawUpArrow(world, 20, y, 0, FALSE);
        if ((s8)last <= LAST_SHOWN)
            FrontEnd_DrawDownArrow(world, x - 16, 124, 0, TRUE);
        else
            FrontEnd_DrawDownArrow(world, x - 16, 124, 0, FALSE);
    }
    for (i = (s8)first; i < (s8)last; i++)
    {
        s32 colour;
        s32 width;
        s32 top = (s8)first;

        if (gContext->menuCursor + top == i)  /* matching: the window's top read first, into a
                                                 variable */
        {
            if (!EventSlotLocked(i))
                colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_LOCKED;
            else
                colour = COLOUR_LIT;
        }
        else if (!EventSlotLocked(i))
            colour = COLOUR_LOCKED;
        else
            colour = COLOUR_OPEN;
        text[0] = 0;
        strcat(text, Text_ResolveString(gLanguage, sEventKindTexts[i % 4]));
        strcat(text, sSpaceText);
        Text_FormatNumber(i / 4 + 1, number);
        strcat(text, number);
        Text_DrawStyled(STYLE_SMALL, (u32)text, x, y, ALIGN_LEFT, colour);
        width = Text_Width(&sSmallStyle, text);
        if (MiniGames_TestSpent(i))
            Picture_DrawWithFlags(world, PICTURE_TICK, x + width + 4, y);
        y += LIST_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    return 0;
}
