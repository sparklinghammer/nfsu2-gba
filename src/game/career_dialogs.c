/* rom:0x118014..0x118160 -- the dialogs' arrows, the underground title's state opened, and a
 * window of four rows; career_screens.c's dialogs call them. 0x0811815C
 * hides in padding the listing took for data. Readings by the code. */
#include "global.h"
#include "world.h"
#include "career.h"
#include "front_end.h"
#include "pictures.h"
#include "text.h"
#include "game_state.h"
#include "screens.h"
#include "text_ids.h"

/* rom:0x118014 -- the two arrow frames at the right of a dialog. */
void Dialog_DrawArrowFrames(void)
{
    ShownPage_FillRect(&gShownScreen, 0xD2, 0x2E, 0x10, 0x10, 0x0C0C0C0C);
    ShownPage_FillRect(&gShownScreen, 0xD2, 0x4B, 0x10, 0x10, 0x0C0C0C0C);
}

/* rom:0x118050 and 0x118074 -- the up and down arrows lit: the background's bytes
 * put back over the frame. The copy goes by words and drops the low bits of its
 * addresses, so the 0x20 bytes start at column 0xD0. */
void Dialog_LightUpArrow(void)
{
    ShownPage_CopyFullPictureRect(&gShownScreen, PICTURE_BACKGROUND, 0xD2, 0x2E, 0x20, 0x10);
}

void Dialog_LightDownArrow(void)
{
    ShownPage_CopyFullPictureRect(&gShownScreen, PICTURE_BACKGROUND, 0xD2, 0x4B, 0x20, 0x10);
}

/* rom:0x118098 -- the underground title's state opened: background 1, sprite group 5, its title. */
s32 UndergroundTitle_Open(struct World *world)
{
    gExitCode = 0;
    Background_OpenInBank1(world, 1, 5);
    RaceScreen_SetPicture(world, 0x29);
    gUnusedDialogPair[0] = 0;
    gUnusedDialogPair[1] = 0;
    Text_DrawStyled(STYLE_SMALL, TEXT_UNDERGROUND_MODE, DIALOG_TITLE_X, DIALOG_TITLE_Y,
                    ALIGN_CENTRE, 0);
    return 1;
}

/* rom:0x1180E4 -- Screen_Close on the screen, after the underground title's state's opening.
 * Nothing calls it (no bl, no ARM branch and no word equal to its address in the image). */
void CareerDialog_UnusedClose(struct World *world)
{
    Screen_Close(world);
}

/* rom:0x1180F0 -- a window of four places of a row of draws around the
 * row's end (Draws_FindPlace of DRAW_END), within the context's drawCount
 * places; gDialogRow (0x03006304) gets the end's place in the window. */
void DrawsRow_FindWindow(u8 *first, u8 *last, u8 drawsRow)
{
    u8 row = Draws_FindPlace(DRAW_END, drawsRow);
    s32 top;    /* the last window's first row */

    if (row <= 3)
    {
        /* the first window */
        *first = 0;
        *last = DIALOG_ROWS;
        gDialogRow = row;
    }
    else if (row < (top = gContext->drawCount - DIALOG_ROWS))
    {
        /* the window ends at the row */
        *first = row + (1 - DIALOG_ROWS);
        *last = row + 1;
        gDialogRow = DIALOG_ROWS - 1;
    }
    else
    {
        /* the last window */
        *first = top;
        *last = gContext->drawCount;
        gDialogRow = row - top;
    }
}

/* rom:0x11815C (hidden in padding) -- answers 1. Nothing calls it. */
s32 Dialog_UnusedOne(void)
{
    return 1;
}
