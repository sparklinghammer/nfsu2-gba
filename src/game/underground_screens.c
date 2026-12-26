/* rom:0x114514..0x11545C -- the first dialogs, the underground
 * mode's own menus: the opening choice (create new or continue), a
 * scrolling list of text, the underground menu with its drawing, and
 * the choice of a rival in a row of draws (underground_lists.c, which
 * follows, draws that row).
 *
 * Every dialog is called once a frame through the table at
 * sDialogRunners (0x0878C0D8) (underground_hooks.c, Dialogs_Run) and
 * answers 1 to leave the state. On its first frame (gDialogEntered
 * (0x030062FC) clear) it sets its window up; the window's first and last rows
 * live from frame to frame in the bytes gDialogFirstRow (0x03006318) and
 * gDialogLastRow (0x030062F4), the lit row in gDialogRow (0x03006304). A
 * dialog opens another by writing gDialog (0x03006300), keeping itself
 * in gDialogBack (0x030062F0) (career_screens.c). The buttons are read
 * from gKeysPressed (0x03006704), cleared while the screen fades.
 *
 * The menu counts its rows' texts from TEXT_U_VIEW_CHALLENGE_BOARD, whose
 * followers in the table do not fit the rows: the list of texts moved after
 * the mode was dropped. Readings by the
 * code. */
#include "global.h"
#include "message_box.h"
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

void UndergroundStart_Hook(struct World *world);
s32 UndergroundIntro_Draw(struct World *world, s32 first, s32 last);
s32 UndergroundMenu_Draw(struct World *world, s8 first, s8 last);

#define LINE_HEIGHT     16

/* DIALOG_START's rows. */
enum
{
    START_ROW_NEW,
    START_ROW_CONTINUE
};

/* DIALOG_MENU's rows. */
enum
{
    UNDERGROUND_ROW_RACE,
    UNDERGROUND_ROW_CUSTOMIZE,
    UNDERGROUND_ROW_RESULTS,
    UNDERGROUND_ROW_NEXT_EVENT,
    UNDERGROUND_ROW_LIST,
    UNDERGROUND_ROW_SAVE,
    UNDERGROUND_ROW_QUIT
};

#define MENU_ROWS       7

/* The next dialog, remembering this one. */
#define GO_TO_DIALOG(next)                      \
    do                                          \
    {                                           \
        gDialogBack = gDialog;                  \
        gDialog = (next);                       \
        gDialogEntered = 0;                     \
        gDialogRow = 0;                         \
    } while (0)

/* rom:0x114514 -- the opening choice: create new (row 0) or continue
 * (row 1, only when a state is kept, Save_HasKeptGame, which also lights it
 * at first). Creating over a kept state asks DELETE CURRENT GAME? first;
 * then the kept state is forgotten (Save_DeleteCurrentGame) and the front end left
 * for the name entry, to come back on DIALOG_INTRO. Continuing reloads the kept state
 * (Underground_RestoreState) and opens sub-world 3. B leaves the state. */
s32 UndergroundStart_Run(struct World *world)
{
    u8 kept;

    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        kept = Save_HasKeptGame();
        if (kept)
            gDialogRow = 1;
        else
            gDialogRow = 0;
        gDialogFirstRow = kept;
    }
    else
        kept = gDialogFirstRow;
    if (gScreenFade != 0)
        gKeysPressed = 0;
    UndergroundStart_Draw(world);
    if (gDialogRow == START_ROW_CONTINUE && kept == 0)
        UndergroundStart_Hook(world);
    if (gKeysPressed & BUTTON_A)
    {
        switch (gDialogRow)
        {
        case START_ROW_NEW:
            if (kept)
            {
                if (MessageBox_Confirm(TEXT_DELETE_CURRENT_GAME, TEXT_DELETE_CURRENT_GAME1, NULL,
                                       BOX_FILL,
                                       BOX_COLOUR, BOX_COLOUR, 0) == 0)
                    break;
                Save_DeleteCurrentGame();
                gScreenFade = FADE_OUT;
                gExitCode = EXIT_TO_NAME_ENTRY;
                gDialogToOpen = DIALOG_INTRO;
                Sound_PlayEvent(SOUND_ACCEPT, 1);
                return 0;
            }
            Save_DeleteCurrentGame();
            gScreenFade = FADE_OUT;
            gExitCode = EXIT_TO_NAME_ENTRY;
            gDialogToOpen = DIALOG_INTRO;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            return 0;
        case START_ROW_CONTINUE:
            if (kept)
            {
                Sound_PlayEvent(SOUND_ACCEPT, 1);
                GO_TO_DIALOG(DIALOG_MENU);
                Underground_RestoreState();
            }
            break;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        return 1;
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
    gDialogFirstRow = kept;
    return 0;
}

/* rom:0x1146E8 -- a text of string 0 scrolled four rows at a time (its
 * length measured by Text_DrawWrappedNarrow on the first frame, at least four rows;
 * drawn by UndergroundIntro_Draw). A starts a new game (NewGame_Start) and leaves
 * the dialogs for the garage, to come back on DIALOG_MENU. */
s32 UndergroundIntro_Run(struct World *world)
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
        count = Text_DrawWrappedNarrow(0, 0, Text_ResolveString(gLanguage, 0), 0, 0, FALSE);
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
    UndergroundIntro_Draw(world, first, last);
    if (gKeysPressed & BUTTON_A)
    {
        gDialogBack = gDialog;
        gExitCode = EXIT_DIALOGS_TO_GARAGE;
        gScreenFade = FADE_OUT;
        gDialogToOpen = DIALOG_MENU;
        gDialogRow = 0;
        NewGame_Start();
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

/* rom:0x114844 -- the underground menu, seven rows in a window of four.
 * Row 0 (while raceDone is clear): an event, DIALOG_CHALLENGE when none can be
 * paid for (freeRace set), DIALOG_CHALLENGE_NOTICE when a rival challenges
 * (rivalChallenge), else DIALOG_RIVALS. Row 1: DIALOG_CUSTOMIZE. Row 2 (with raceDone
 * at 1): DIALOG_EVENTS. Row 3 (the same): the events
 * prepared again (Events_PrepareAfterRace). Row 4: DIALOG_STUB_LIST.
 * Row 5: the state kept and SAVED GAME. shown. Row 6 and B: QUIT: ARE
 * YOU SURE?, leaving the state on yes. Up and down move the lit row, the
 * window scrolling at its ends. */
s32 UndergroundMenu_Run(struct World *world)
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
    UndergroundMenu_Draw(world, first, last);
    if (gKeysPressed & BUTTON_A)
    {
        switch (gDialogRow + first)
        {
        case UNDERGROUND_ROW_RACE:
            if (gContext->raceDone == 0)
            {
                /* matching: the sound in each arm, not after them */
                if (!Event_CanAffordAny())
                {
                    gContext->freeRace = 1;
                    gContext->rivalChallenge = 0;
                    GO_TO_DIALOG(DIALOG_CHALLENGE);
                    Sound_PlayEvent(SOUND_ACCEPT, 1);
                }
                else if (gContext->rivalChallenge)
                {
                    gContext->freeRace = 0;
                    GO_TO_DIALOG(DIALOG_CHALLENGE_NOTICE);
                    Sound_PlayEvent(SOUND_ACCEPT, 1);
                }
                else
                {
                    gContext->freeRace = 0;
                    GO_TO_DIALOG(DIALOG_RIVALS);
                    Sound_PlayEvent(SOUND_ACCEPT, 1);
                }
            }
            break;
        case UNDERGROUND_ROW_CUSTOMIZE:
            GO_TO_DIALOG(DIALOG_CUSTOMIZE);
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            break;
        case UNDERGROUND_ROW_RESULTS:
            if (gContext->raceDone == 1)
            {
                GO_TO_DIALOG(DIALOG_EVENTS);
                Sound_PlayEvent(SOUND_ACCEPT, 1);
            }
            break;
        case UNDERGROUND_ROW_NEXT_EVENT:
            if (gContext->raceDone == 1)
            {
                Events_PrepareAfterRace();
                gDialogRow = 0;
                first = 0;
                last = DIALOG_ROWS;
                Sound_PlayEvent(SOUND_ACCEPT, 1);
            }
            break;
        case UNDERGROUND_ROW_LIST:
            GO_TO_DIALOG(DIALOG_STUB_LIST);
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            break;
        case UNDERGROUND_ROW_SAVE:
            Underground_KeepState();
            MessageBox_Show(TEXT_SAVEDGAME, MESSAGE_NO_LINE, NULL, BOX_FILL, BOX_COLOUR,
                            BOX_COLOUR);
            break;
        case UNDERGROUND_ROW_QUIT:
            if (MessageBox_Confirm(TEXT_QUIT_SURE, MESSAGE_NO_LINE, NULL, BOX_FILL, BOX_COLOUR,
                                   BOX_COLOUR, 0))
            {
                Sound_PlayEvent(SOUND_BACK, 1);
                return 1;
            }
            break;
        }
    }
    if ((gKeysPressed & BUTTON_B)
        && MessageBox_Confirm(TEXT_QUIT_SURE, MESSAGE_NO_LINE, NULL, BOX_FILL, BOX_COLOUR,
                              BOX_COLOUR, 0))
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        return 1;
    }
    if (gKeysPressed & BUTTON_UP)
    {
        if (gDialogRow == 0)
        {
            if (first > 0)
            {
                first--;
                last--;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else
        {
            gDialogRow--;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        if (gDialogRow == DIALOG_ROWS - 1)
        {
            if (last < MENU_ROWS)
            {
                first++;
                last++;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else
        {
            gDialogRow++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    gDialogFirstRow = first;
    gDialogLastRow = last;
    return 0;
}

/* rom:0x114B58 -- the underground menu drawn: UNDERGROUND MODE, the rows
 * from first to last, greyed when out of reach (rows 2 and 3 while raceDone
 * is clear, row 0 while it is 1), picture 38 beside a greyed row when it
 * is lit, and the arrows when rows are hidden above or below. */
s32 UndergroundMenu_Draw(struct World *world, s8 first, s8 last)
{
    s32 x = DIALOG_LINES_X;
    s32 y = DIALOG_LINES_Y;
    s32 i;

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    if (gContext->raceDone == 0)
    {
        s32 row = gDialogRow + first;

        if (row == 2 || row == 3)
            Picture_DrawWithFlags(world, PICTURE_SELECT, DIALOG_SELECT_X, DIALOG_SELECT_Y);
    }
    else if (gDialogRow + first == 0)
        Picture_DrawWithFlags(world, PICTURE_SELECT, DIALOG_SELECT_X, DIALOG_SELECT_Y);
    Text_DrawStyled(STYLE_SMALL, TEXT_UNDERGROUND_MODE, DIALOG_TITLE_X, DIALOG_TITLE_Y,
                    ALIGN_CENTRE, 0);
    for (i = first; i < last; i++)
    {
        s32 colour;

        if (((i == UNDERGROUND_ROW_RESULTS || i == UNDERGROUND_ROW_NEXT_EVENT)
             && gContext->raceDone == 0)
            || (i == UNDERGROUND_ROW_RACE && gContext->raceDone == 1))
            colour = COLOUR_RED;
        else
            colour = 0;
        if (i == UNDERGROUND_ROW_QUIT)
            Text_DrawStyled(STYLE_LARGE, TEXT_QUIT, x, y, ALIGN_LEFT, colour);
        else
        {
            Text_DrawStyled(STYLE_LARGE, TEXT_U_VIEW_CHALLENGE_BOARD + i, x, y, ALIGN_LEFT, colour);
            y += LINE_HEIGHT;
        }
    }
    if (first > 0)
        Dialog_LightUpArrow();
    if (last < MENU_ROWS - 1)
        Dialog_LightDownArrow();
    return 0;
}

/* A window of four rows opened round the player's place in a row of
 * draws: career_dialogs.c's DrawsRow_FindWindow, inlined here with this
 * screen's signed rows.
 * matching: the row comes as the caller's s8 and is made a u8 at the
 * call. The cartridge shifts the mode up, takes first's address and only
 * then shifts the mode down; a u8 parameter is converted whole before
 * the address is taken (integrate.c converts the arguments, then copies
 * them, then expands the body). */
static inline void WindowAround(s8 *first, s8 *last, s8 row)
{
    u8 place = Draws_FindPlace(DRAW_END, row);

    if (place <= 3)
    {
        *first = 0;
        *last = DIALOG_ROWS;
        gDialogRow = place;
    }
    else if (place < gContext->drawCount - DIALOG_ROWS)
    {
        *first = place + (1 - DIALOG_ROWS);
        *last = place + 1;
        gDialogRow = DIALOG_ROWS - 1;
    }
    else
    {
        *first = gContext->drawCount - DIALOG_ROWS;
        *last = gContext->drawCount;
        gDialogRow = place - *first;
    }
}

/* A race's track, direction, laps, opponents and traffic drawn at random
 * for a mode: a sprint has one lap, a drift one opponent. Only the circuits'
 * list (sTrackMenus) is as long as the draw: past the end of the others (1, 4
 * and 12 tracks) the entry is 0, TRACK_MENU_WORLD, and the race opens there.
 * matching: a plain block, not do { } while (0), and not a function.
 * flow.c counts a reference inside a loop twice, and with a loop round
 * these lines the mode's shifted copy has 18 references where the
 * cartridge's order of registers says fewer than 16 (it takes r9, after
 * the context's address and the player's place); an inline function's
 * parameter is a copy of the mode, and the code is other code. */
#define DRAW_RACE_SETTINGS(mode)                                \
    {                                                           \
        switch (mode)                                           \
        {                                                       \
        case MODE_CIRCUIT:                                      \
            gContext->eventIndex = Random2_Below(12);           \
            break;                                              \
        case MODE_SPRINT:                                       \
            gContext->eventIndex = Random2_Below(6);            \
            break;                                              \
        case MODE_DRAG:                                         \
            gContext->eventIndex = Random2_Below(8);            \
            break;                                              \
        case MODE_DRIFT:                                        \
            gContext->eventIndex = Random2_Below(16);           \
            break;                                              \
        }                                                       \
        gContext->raceDirection = Random2_Below(2);             \
        if ((mode) == MODE_SPRINT)                              \
            gContext->raceLaps = 1;                             \
        else                                                    \
            gContext->raceLaps = Random2_Below(4) + 1;          \
        if ((mode) == MODE_DRIFT)                               \
            gContext->raceOpponents = 1;                        \
        else                                                    \
            gContext->raceOpponents = Random2_Below(3) + 1;     \
        gContext->raceTraffic = Random2_Below(4);               \
    }

/* rom:0x114C94 -- the choice of a rival in a row of draws. The window of
 * four rows opens round the player's place in the mode's row; up and down
 * move the lit row, then the window; left and right change the mode, for
 * draws of kind 1 only (the context's drawKind), and open the window
 * again. A on the player's own row answers at once, the window not kept.
 * A on a rival more than two places before the player's, or after it,
 * only shows a message from him (gDialogScratchA the rival,
 * gDialogScratchB set); so does the rival two places before when the
 * player is last. Otherwise two places before challenges the rival with
 * the place between kept (the context's easier), one place before is an
 * ordinary race: the last and next places, the mode, and the race's
 * settings drawn at random. Without the entry fee, NOT ENOUGH CREDITS;
 * else sub-world 6 follows. B goes back to sub-world 3. Readings by the
 * code. */
s32 RivalChoice_Run(struct World *world)
{
    s8 first;
    s8 last;
    s8 mode;
    u8 place;

    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        mode = 0;
        WindowAround(&first, &last, mode);
    }
    else
    {
        first = gDialogFirstRow;
        last = gDialogLastRow;
        mode = gDialogListLength;
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    DrawsRow_Draw(world, first, last, mode);
    if ((gKeysPressed & BUTTON_UP) && gScreenFade == 0)
    {
        if (gDialogRow == 0)
        {
            if (first > 0)
            {
                first--;
                last--;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else
        {
            gDialogRow--;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if ((gKeysPressed & BUTTON_DOWN) && gScreenFade == 0)
    {
        if (gDialogRow == DIALOG_ROWS - 1)
        {
            if (last < gContext->drawCount)
            {
                first++;
                last++;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else
        {
            gDialogRow++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if ((gKeysPressed & BUTTON_LEFT) && gScreenFade == 0 && gContext->drawKind != 0)
    {
        if (--mode < 0)
            mode = 3;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        WindowAround(&first, &last, mode);
    }
    if ((gKeysPressed & BUTTON_RIGHT) && gScreenFade == 0 && gContext->drawKind != 0)
    {
        if (++mode > 3)
            mode = 0;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        WindowAround(&first, &last, mode);
    }
    if ((gKeysPressed & BUTTON_A) && gScreenFade == 0)
    {
        place = Draws_FindPlace(DRAW_END, mode);
        if (gDialogRow + first == place)
            return 0;
        if (gDialogRow + first < place - 2)
        {
            gDialogScratchA = gContext->draws[mode][gDialogRow + first];
            gDialogScratchB = 1;
            gMessageText = 0;
        }
        if (gDialogRow + first > place)
        {
            gDialogScratchA = gContext->draws[mode][gDialogRow + first];
            gDialogScratchB = 1;
            gMessageText = 0;
        }
        if (gDialogRow + first == place - 2)
        {
            if (place == gContext->drawCount - 1)
            {
                gDialogScratchA = gContext->draws[mode][gDialogRow + first];
                gDialogScratchB = 1;
                gMessageText = 0;
            }
            else
            {
                gContext->easier = 1;
                gContext->drawLast = gDialogRow + first;
                gContext->drawNext = place;
                gContext->gameMode = mode;
                gDialogScratchA = gContext->draws[mode][gDialogRow + first];
                gDialogScratchB = 0;
                DRAW_RACE_SETTINGS(mode);
            }
        }
        if (gDialogRow + first == place - 1)
        {
            gContext->easier = 0;
            gContext->drawLast = gDialogRow + first;
            gContext->drawNext = place;
            gContext->gameMode = mode;
            gDialogScratchA = gContext->draws[mode][gDialogRow + first];
            gDialogScratchB = 0;
            DRAW_RACE_SETTINGS(mode);
        }
        if (gContext->points < Event_GetFee(mode))
        {
            MessageBox_Show(TEXT_NOT_ENOUGH_CREDITS, MESSAGE_NO_LINE, NULL, BOX_FILL, BOX_COLOUR,
                            BOX_COLOUR);
            return 0;
        }
        GO_TO_DIALOG(DIALOG_RIVAL_MESSAGE);
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if ((gKeysPressed & BUTTON_B) && gScreenFade == 0)
    {
        GO_TO_DIALOG(DIALOG_MENU);
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    gDialogFirstRow = first;
    gDialogLastRow = last;
    gDialogListLength = mode;
    return 0;
}
