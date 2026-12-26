/* rom:0x11545C..0x1160F8 -- the dialogs that show text and
 * lists: a mode's row of draws (the rivals in order, the player's place
 * at the row's end), a text wrapped into lines of twenty characters, a
 * rival's message (FROM: and its text), the event slots' board, and
 * texts that lead to another dialog, and the two-row dialog that
 * leaves the front end.
 *
 * Like underground_screens.c: a dialog sets its window up on its first
 * frame (gDialogEntered (0x030062FC) clear) and keeps its first and last
 * rows in gDialogFirstRow (0x03006318) and gDialogLastRow (0x030062F4)
 * and its length in gDialogListLength (0x0300630C) from frame to frame; up
 * and down scroll the window. A message's sender is the draw in
 * gDialogScratchA (0x03006308), its text id gMessageText (0x03006310);
 * gDialogScratchB (0x03006314) is set when the message is shown on its own
 * (0x03006310 is then kept), and in TextWindow_Run it is the dialog that
 * follows.
 *
 * Text_DrawWrappedNarrow wraps a text: words are copied up to a space; once a line
 * holds twenty characters it is cut before the last word, or a word too
 * long for a line is cut at twenty with a hyphen. Only the lines from
 * first to last are drawn, 16 pixels apart, and only when draw is set;
 * the number of lines is the answer, which the dialogs use as the
 * text's length.
 *
 * The last dialog (CustomizeCar_Run) returns from each arm of A: the
 * cartridge's second arm then jumps into the first from the exit code's
 * store on, where one return after both arms shared only the sound's
 * call with the function's last one. Text ids are
 * the string table's keys; 0xD1 is FROM:, 0x33A UNDERGROUND MODE; the
 * draws' heading uses ids 0 to 3 (the row, or 0 for draws of kind 0).
 * Readings by the code. */
#include "global.h"
#include "world.h"
#include "career.h"
#include "front_end.h"
#include "game_state.h"
#include "pictures.h"
#include "screens.h"
#include "text.h"
#include "sound.h"
#include "text_ids.h"
#include "menu_common.h"

/* matching: the reader's answer has the type of gDialogScratchA
 * (0x03006308), else agbcc loads that address before the call */
s32 RivalMessage_Draw(struct World *world, s8 first, s8 last);
s32 TextWindow_Draw(struct World *world, s32 first, s32 last);

#define LINE_HEIGHT     16
#define LINE_CHARS      20
#define SENDER_X        82
#define HEADING_Y       37
#define ROWS_Y          53
#define COLOUR_PLAYER   COLOUR_GREEN

#define TEXT_ROWS       3
#define SLOT_ROWS       6       /* rows an event slot takes on the board */

/* rom:0x11545C -- a mode's row of draws: the place's number and the
 * rival's name (the player's, from Underground_GetCounts, at the row's end),
 * twelve pixels apart; picture 38 beside the lit row when it is the
 * row's end; with draws of kind 1, pictures 39 and 40 (the arrows between
 * modes). */
s32 DrawsRow_Draw(struct World *world, s8 first, s8 last, s8 row)
{
    s32 x = DIALOG_LINES_X;
    s32 y = ROWS_Y;
    char number[4];
    s32 i;

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    if (gDialogRow + first == Draws_FindPlace(DRAW_END, row))
        Picture_DrawWithFlags(world, PICTURE_SELECT, DIALOG_SELECT_X, DIALOG_SELECT_Y);
    Text_DrawStyled(STYLE_SMALL, 0, DIALOG_TITLE_X, DIALOG_TITLE_Y, ALIGN_CENTRE, 0);
    if (gContext->drawKind == 0)
        Text_DrawStyled(STYLE_LARGE, 0, DIALOG_LINES_X, HEADING_Y, ALIGN_LEFT, 0);
    else
        Text_DrawStyled(STYLE_LARGE, row, DIALOG_LINES_X, HEADING_Y, ALIGN_LEFT, 0);
    for (i = first; i < last; i++)
    {
        CareerText_FormatNumber(i + 1, number);
        Text_DrawStyled(STYLE_LARGE, (u32)number, x, y, ALIGN_LEFT, 0);
        if (gContext->draws[row][i] == DRAW_END)
            Text_DrawStyled(STYLE_LARGE, (u32)Underground_GetCounts(), x + 20, y, ALIGN_LEFT,
                            COLOUR_PLAYER);
        else if (gContext->drawKind == 0)
            Text_DrawStyled(STYLE_LARGE, (u32)sRivalNamesKind0[gContext->draws[row][i]],
                            x + 20, y, ALIGN_LEFT, 0);
        else
            Text_DrawStyled(STYLE_LARGE, (u32)sRivalNamesKind1[gContext->draws[row][i]],
                            x + 20, y, ALIGN_LEFT, 0);
        y += LIST_ROW_HEIGHT;
    }
    if (gContext->drawKind != 0)
    {
        Picture_DrawWithFlags(world, PICTURE_PREVIOUS, DIALOG_PREVIOUS_X, DIALOG_SIDES_Y);
        Picture_DrawWithFlags(world, PICTURE_NEXT, DIALOG_NEXT_X, DIALOG_SIDES_Y);
    }
    if (first > 0)
        Dialog_LightUpArrow();
    if (last < gContext->drawCount)
        Dialog_LightDownArrow();
    return 0;
}

/* rom:0x115608 -- a list of sixteen rows drawn by StubList_Draw (a stub):
 * B goes to DIALOG_MENU. */
s32 StubList_Run(struct World *world)
{
    s8 first;
    s8 last;

    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        gDialogRow = 0;
        first = 0;
        last = DIALOG_ROWS;
    }
    else
    {
        first = gDialogFirstRow;
        last = gDialogLastRow;
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    if (gKeysPressed & BUTTON_B)
    {
        gDialogBack = gDialog;
        gDialog = DIALOG_MENU;
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if ((gKeysPressed & BUTTON_UP) && first > 0)
    {
        first--;
        last--;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if ((gKeysPressed & BUTTON_DOWN) && last < 16)
    {
        first++;
        last++;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    StubList_Draw(world, first, last);
    gDialogFirstRow = first;
    gDialogLastRow = last;
    return 0;
}

/* Whether a line (counted from 1) is in the window and to be drawn. */
#define SHOWN(line)     (draw && (line) - 1 >= first && (line) - 1 < last)

/* rom:0x115700 -- a text wrapped into lines of twenty characters, the
 * lines from first to last drawn from (x, y); answers the number of
 * lines. */
s32 Text_DrawWrappedNarrow(s32 x, s32 y, const u8 *text, s8 first, s8 last, s32 draw)
{
    u8 line[128];
    s32 start = 0;
    s32 i = 0;
    s32 n = 0;
    s32 lines = 1;

    while (text[i] != 0)
    {
        s32 word = i;

        while (text[i] != ' ' && text[i] != 0)
        {
            line[n] = text[i];
            i++;
            n++;
        }
        line[n] = text[i];
        n++;
        if (text[i] != 0)
            i++;
        if (n >= LINE_CHARS)
        {
            if (word > start)
            {
                /* the line ends before this word, which starts the next */
                n--;
                if (SHOWN(lines))
                {
                    while (n > 0)
                    {
                        n--;
                        if (line[n] == ' ')
                            break;
                    }
                    line[n] = 0;
                    Text_DrawStyled(STYLE_LARGE, (u32)line, x, y, ALIGN_LEFT, 0);
                    y += LINE_HEIGHT;
                }
            }
            else
            {
                /* a word longer than a line: cut at twenty, hyphenated */
                u8 *end = &line[LINE_CHARS];

                word = start + LINE_CHARS;
                if (text[word] == ' ')
                    word++;
                if (line[n - 1] == ' ' || line[n - 1] == 0)
                    n--;
                if (n > LINE_CHARS)
                    *end++ = '-';
                *end = 0;
                if (SHOWN(lines))
                {
                    Text_DrawStyled(STYLE_LARGE, (u32)line, x, y, ALIGN_LEFT, 0);
                    y += LINE_HEIGHT;
                }
            }
            i = word;
            n = 0;
            start = i;
            lines++;
        }
    }
    if (SHOWN(lines))
    {
        line[n] = 0;
        Text_DrawStyled(STYLE_LARGE, (u32)line, x, y, ALIGN_LEFT, 0);
    }
    return lines;
}

/* rom:0x115878 -- a rival's message: on the first frame its text is
 * chosen (RivalMessage_ChooseText) unless it is shown on its own, and measured. A
 * goes back when shown on its own; otherwise the event slots are set up
 * (EventSlots_SetUp) and DIALOG_DRIFT_LAPS (a drift challenge),
 * DIALOG_RACE_SETTINGS (another challenge, rivalChallenge) or DIALOG_FEE follows. The
 * sound of that A is never heard: setting the slots up saves, which starts the sound
 * driver afresh, and it has no channel for effects until the next mixing. */
s32 RivalMessage_Run(struct World *world)
{
    s8 first;
    s8 last;
    s8 count;

    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        gDialogRow = 0;
        first = 0;
        last = TEXT_ROWS;
        if (gDialogScratchB == 0)
            gMessageText = RivalMessage_ChooseText();
        count = Text_DrawWrappedNarrow(0, 0, Text_ResolveString(gLanguage, gMessageText), 0,
                                       TEXT_ROWS, FALSE);
        if (count < TEXT_ROWS)
            count = TEXT_ROWS;
    }
    else
    {
        first = gDialogFirstRow;
        last = gDialogLastRow;
        count = gDialogListLength;
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    RivalMessage_Draw(world, first, last);
    if (gKeysPressed & BUTTON_A)
    {
        if (gDialogScratchB != 0)
            gDialog = gDialogBack;
        else
        {
            EventSlots_SetUp();
            if (gContext->rivalChallenge)
            {
                if (gContext->gameMode == MODE_DRIFT)
                    gDialog = DIALOG_DRIFT_LAPS;
                else
                    gDialog = DIALOG_RACE_SETTINGS;
            }
            else
                gDialog = DIALOG_FEE;
        }
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if ((gKeysPressed & BUTTON_UP) && first > 0)
    {
        first--;
        last--;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if ((gKeysPressed & BUTTON_DOWN) && last < count)
    {
        first++;
        last++;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    gDialogFirstRow = first;
    gDialogLastRow = last;
    gDialogListLength = count;
    return 0;
}

/* rom:0x115A38 -- the message drawn: UNDERGROUND MODE, FROM: and the
 * sender's name, then the text's lines in the window; picture 44 while
 * raceDone is clear. */
s32 RivalMessage_Draw(struct World *world, s8 first, s8 last)
{
    s32 y = DIALOG_LINES_Y;

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    if (gContext->raceDone == 0)
        Picture_DrawWithFlags(world, PICTURE_BACK, DIALOG_BACK_X, DIALOG_BACK_Y);
    if (first > 0)
        Dialog_LightUpArrow();
    if (last < gDialogListLength)
        Dialog_LightDownArrow();
    Text_DrawStyled(STYLE_SMALL, (u32)TEXT_UNDERGROUND_MODE, DIALOG_TITLE_X, DIALOG_TITLE_Y,
                    ALIGN_CENTRE, 0);
    Text_DrawStyled(STYLE_LARGE, (u32)TEXT_FROM, DIALOG_LINES_X, y, ALIGN_LEFT, 0);
    if (gContext->drawKind == 0)
        Text_DrawStyled(STYLE_LARGE, (u32)sRivalNamesKind0[gDialogScratchA], SENDER_X, y,
                        ALIGN_LEFT, 0);
    else
        Text_DrawStyled(STYLE_LARGE, (u32)sRivalNamesKind1[gDialogScratchA], SENDER_X, y,
                        ALIGN_LEFT, 0);
    y += LINE_HEIGHT;
    Text_DrawWrappedNarrow(DIALOG_LINES_X, y, Text_ResolveString(gLanguage, gMessageText), first,
                           last, TRUE);
    return 0;
}

/* rom:0x115B50 -- string 0 in a window (drawn by StringWindow_Draw, a stub);
 * A takes the rival at drawNext as a message's sender and
 * opens sub-world 6. */
s32 StringWindow_Run(struct World *world)
{
    s8 first;
    s8 last;
    s8 count;

    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        gDialogRow = 0;
        first = 0;
        last = TEXT_ROWS;
        count = Text_DrawWrappedNarrow(0, 0, Text_ResolveString(gLanguage, 0), 0, TEXT_ROWS, FALSE);
        if (count < TEXT_ROWS)
            count = TEXT_ROWS;
    }
    else
    {
        first = gDialogFirstRow;
        last = gDialogLastRow;
        count = gDialogListLength;
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    StringWindow_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        gDialogScratchA = Draws_GetAt(gContext->drawNext, gContext->gameMode);
        gDialogScratchB = 0;
        gDialog = DIALOG_RIVAL_MESSAGE;
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if ((gKeysPressed & BUTTON_UP) && first > 0)
    {
        first--;
        last--;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if ((gKeysPressed & BUTTON_DOWN) && last < count)
    {
        first++;
        last++;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    gDialogFirstRow = first;
    gDialogLastRow = last;
    gDialogListLength = count;
    return 0;
}

/* rom:0x115C9C -- the event slots' board, six rows a slot (drawn by
 * EventBoard_Draw, a stub). A while raceDone is clear starts an event
 * (Event_StartRace, leaving on success); otherwise it goes to DIALOG_EVENTS
 * when come from DIALOG_MENU, to DIALOG_FEE when the race's flag is as it
 * should be (Event_IsWon), else to DIALOG_MENU, as does B (with raceDone set). While a race's
 * result waits (backFromRace), it is recorded (Event_StoreWin, Event_RecordResult)
 * and the frame ends when that answers 1. */
s32 EventBoard_Run(struct World *world)
{
    s8 first;
    s8 last;
    u8 count;

    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        gDialogRow = 0;
        first = 0;
        last = DIALOG_ROWS;
        count = gContext->eventSlotCount * SLOT_ROWS;
    }
    else
    {
        first = gDialogFirstRow;
        last = gDialogLastRow;
        count = gDialogListLength;
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    if (gKeysPressed & BUTTON_A)
    {
        if (gContext->raceDone == 0)
        {
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            if (Event_StartRace())
                return 0;
        }
        else if (gDialogBack == DIALOG_MENU)
            gDialog = DIALOG_EVENTS;
        else if (Event_IsWon())
        {
            gDialog = DIALOG_FEE;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
        }
        else
        {
            gDialog = DIALOG_MENU;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
        }
        gDialogEntered = 0;
        gDialogRow = 0;
    }
    if ((gKeysPressed & BUTTON_B) && gContext->raceDone != 0)
    {
        gDialogEntered = 0;
        gDialogRow = 0;
        gDialog = DIALOG_MENU;
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    if ((gKeysPressed & BUTTON_UP) && first > 0)
    {
        first--;
        last--;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if ((gKeysPressed & BUTTON_DOWN) && last < count)
    {
        first++;
        last++;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if (gContext->backFromRace)
    {
        Event_StoreWin();
        if (Event_RecordResult() == 1)
            return 0;
    }
    EventBoard_Draw(world, first, last);
    gDialogFirstRow = first;
    gDialogLastRow = last;
    gDialogListLength = count;
    return 0;
}

/* rom:0x115E64 -- the text gDialogScratchA (0x03006308) in a window (drawn
 * by TextWindow_Draw, a stub): A forgets the kept state and leaves the state
 * when gMessageText (0x03006310) is 1, else opens the dialog in
 * gDialogScratchB (0x03006314). */
s32 TextWindow_Run(struct World *world)
{
    s8 first;
    s8 last;
    s8 count;

    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        gDialogRow = 0;
        first = 0;
        last = DIALOG_ROWS;
        count = Text_DrawWrappedNarrow(0, 0, Text_ResolveString(gLanguage, gDialogScratchA), 0,
                                       0, FALSE);
        if (count < DIALOG_ROWS)
            count = DIALOG_ROWS;
    }
    else
    {
        first = gDialogFirstRow;
        last = gDialogLastRow;
        count = gDialogListLength;
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    TextWindow_Draw(world, first, last);
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        if (gMessageText == 1)
        {
            Save_DeleteCurrentGame();
            return 1;
        }
        gDialogBack = gDialog;
        gDialog = gDialogScratchB;
        gDialogEntered = 0;
        gDialogRow = 0;
    }
    if ((gKeysPressed & BUTTON_UP) && first > 0)
    {
        first--;
        last--;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if ((gKeysPressed & BUTTON_DOWN) && last < count)
    {
        first++;
        last++;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    gDialogFirstRow = first;
    gDialogLastRow = last;
    gDialogListLength = count;
    return 0;
}

/* rom:0x115FE4 -- a dialog with two rows: A leaves for the garage (row 0) or
 * for the empty state (row 1), to come back on this dialog, the screen
 * fading out; B goes back to DIALOG_MENU; up and down move
 * between the rows. Drawn by CustomizeCar_Draw. */
s32 CustomizeCar_Run(struct World *world)
{
    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        gDialogRow = 0;
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    CustomizeCar_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        if (gDialogRow == 0)
        {
            gExitCode = EXIT_DIALOGS_TO_GARAGE;
            gDialogToOpen = DIALOG_CUSTOMIZE;
            gScreenFade = FADE_OUT;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            return 0;
        }
        else
        {
            gExitCode = EXIT_TO_EMPTY;
            gDialogToOpen = DIALOG_CUSTOMIZE;
            gScreenFade = FADE_OUT;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            return 0;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        gDialogBack = gDialog;
        gDialog = DIALOG_MENU;
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    if (gKeysPressed & BUTTON_UP)
    {
        if (--gDialogRow < 0)
            gDialogRow = 0;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        if (++gDialogRow > 1)
            gDialogRow = 1;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}
