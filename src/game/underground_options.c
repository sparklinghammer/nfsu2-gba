/* rom:0x11708C..0x1175D8 -- the dialogs for a drift's laps and for
 * the race's options (RACE CONTROLS: AUTO, BASIC or ADV in gRaceControls
 * (0x03005568); DRAG CONTROLS: BASIC or ADV in gDragControls (0x0300556C))
 * before CONTINUE starts the race.
 *
 * The options' drawing (RaceOptions_Draw) keeps twelve bytes of stack it never
 * uses, where the laps' drawing keeps its number: the same buffer, left
 * declared. Readings by the code. */
#include "global.h"
#include "number_text.h"
#include "world.h"
#include "front_end.h"
#include "pictures.h"
#include "text.h"
#include "sound.h"
#include "game_state.h"
#include "race.h"
#include "screens.h"
#include "text_ids.h"
#include "career.h"
#include "menu_common.h"

s32 DriftLaps_Draw(struct World *world, u8 rows);
s32 RaceOptions_Draw(struct World *world, s32 rows);

#define VALUE_X         140
#define COLOUR_VALUE    COLOUR_GREEN
#define LINE_HEIGHT     16
#define CHOICE_X        200

/* rom:0x11708C -- a drift's laps only: left and right turn them round, A
 * accepts and opens DIALOG_TRACKS. */
s32 DriftLaps_Run(struct World *world)
{
    u8 rows;

    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        gDialogRow = 0;
        rows = 1;
        gContext->raceDirection = 0;
        gContext->raceOpponents = 0;
        gContext->raceTraffic = 0;
        gContext->raceLaps = 1;
    }
    else
        rows = 1;
    if (gScreenFade != 0)
        gKeysPressed = 0;
    DriftLaps_Draw(world, rows);
    if (gKeysPressed & BUTTON_A)
    {
        gContext->raceLaps += 2;
        gDialogBack = gDialog;
        gDialog = DIALOG_TRACKS;
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if ((gKeysPressed & BUTTON_LEFT) && gScreenFade == 0)
    {
        if (gContext->raceLaps == 0)
            gContext->raceLaps = 2;
        else
            gContext->raceLaps--;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if ((gKeysPressed & BUTTON_RIGHT) && gScreenFade == 0)
    {
        if (gContext->raceLaps == 2)
            gContext->raceLaps = 0;
        else
            gContext->raceLaps++;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    return 0;
}

/* rom:0x117214 -- the drift's laps drawn: RACE OPTIONS, NUM LAPS and the
 * laps. */
s32 DriftLaps_Draw(struct World *world, u8 rows)
{
    char number[12];

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    if (gContext->raceDone == 0)
        Picture_DrawWithFlags(world, PICTURE_BACK, DIALOG_BACK_X, DIALOG_BACK_Y);
    Picture_DrawWithFlags(world, PICTURE_PREVIOUS, DIALOG_PREVIOUS_X, DIALOG_SIDES_Y);
    Picture_DrawWithFlags(world, PICTURE_NEXT, DIALOG_NEXT_X, DIALOG_SIDES_Y);
    Text_DrawStyled(STYLE_SMALL, TEXT_RACE_OPTIONS, DIALOG_TITLE_X, DIALOG_TITLE_Y, ALIGN_CENTRE,
                    0);
    Text_DrawStyled(STYLE_LARGE, TEXT_NUM_LAPS, DIALOG_LINES_X, DIALOG_LINES_Y, ALIGN_LEFT, 0);
    FormatNumber(gContext->raceLaps + 2, number);
    Text_DrawStyled(STYLE_LARGE, (u32)number, VALUE_X, DIALOG_LINES_Y, ALIGN_LEFT, COLOUR_VALUE);
    return 0;
}

/* DIALOG_RACE_OPTIONS's rows. */
enum
{
    RACE_OPTION_ROW_CONTINUE,
    RACE_OPTION_ROW_RACE_CONTROLS,
    RACE_OPTION_ROW_DRAG_CONTROLS
};

/* rom:0x117310 -- CONTINUE, RACE CONTROLS and DRAG CONTROLS: A on
 * CONTINUE opens DIALOG_DRIFT_CHALLENGE for a drift, else leaves the front end
 * with EXIT_TO_RACE, fading out; left and right turn the lit option
 * round. */
s32 RaceOptions_Run(struct World *world)
{
    u8 rows = 3;

    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        gDialogRow = 0;
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    RaceOptions_Draw(world, rows);
    if ((gKeysPressed & BUTTON_A) && gDialogRow == RACE_OPTION_ROW_CONTINUE)
    {
        if (gContext->gameMode == MODE_DRIFT)
        {
            gDialogBack = gDialog;
            gDialog = DIALOG_DRIFT_CHALLENGE;
            gDialogEntered = 0;
            gDialogRow = 0;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
        }
        else
        {
            gScreenFade = FADE_OUT;
            gExitCode = EXIT_TO_RACE;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
        }
    }
    if ((gKeysPressed & BUTTON_UP) && gScreenFade == 0 && gDialogRow > 0)
    {
        gDialogRow--;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if ((gKeysPressed & BUTTON_DOWN) && gScreenFade == 0 && gDialogRow < rows - 1)
    {
        gDialogRow++;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if ((gKeysPressed & BUTTON_LEFT) && gScreenFade == 0)
    {
        switch (gDialogRow)
        {
        case RACE_OPTION_ROW_RACE_CONTROLS:
            if (--gRaceControls < 0)
                gRaceControls = 2;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            break;
        case RACE_OPTION_ROW_DRAG_CONTROLS:
            if (--gDragControls < 0)
                gDragControls = 1;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            break;
        }
    }
    if ((gKeysPressed & BUTTON_RIGHT) && gScreenFade == 0)
    {
        switch (gDialogRow)
        {
        case RACE_OPTION_ROW_RACE_CONTROLS:
            if (++gRaceControls > 2)
                gRaceControls = 0;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            break;
        case RACE_OPTION_ROW_DRAG_CONTROLS:
            if (++gDragControls > 1)
                gDragControls = 0;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            break;
        }
    }
    return 0;
}

/* rom:0x1174E8 -- the race's options drawn: OPTIONS, CONTINUE, RACE
 * CONTROLS with AUTO, BASIC or ADV, DRAG CONTROLS with BASIC or ADV; the
 * arrows and picture 38 when an option is lit. */
s32 RaceOptions_Draw(struct World *world, s32 rows)
{
    /* matching: unused. The cartridge's frame is 20 bytes, 8 for the
     * texts' stacked arguments and 12 nothing reads or writes, the size
     * of the laps' drawing's number buffer above. */
    char number[12];

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    if (gContext->raceDone == 0)
        Picture_DrawWithFlags(world, PICTURE_BACK, DIALOG_BACK_X, DIALOG_BACK_Y);
    if (gDialogRow > 0)
    {
        Picture_DrawWithFlags(world, PICTURE_PREVIOUS, DIALOG_PREVIOUS_X, DIALOG_SIDES_Y);
        Picture_DrawWithFlags(world, PICTURE_NEXT, DIALOG_NEXT_X, DIALOG_SIDES_Y);
        Picture_DrawWithFlags(world, PICTURE_SELECT, DIALOG_SELECT_X, DIALOG_SELECT_Y);
    }
    Text_DrawStyled(STYLE_SMALL, TEXT_OPTIONS, DIALOG_TITLE_X, DIALOG_TITLE_Y, ALIGN_CENTRE, 0);
    Text_DrawStyled(STYLE_LARGE, TEXT_CONTINUE, DIALOG_LINES_X, DIALOG_LINES_Y, ALIGN_LEFT, 0);
    Text_DrawStyled(STYLE_LARGE, TEXT_RACECONTROLS, DIALOG_LINES_X,
                    DIALOG_LINES_Y + LINE_HEIGHT, ALIGN_LEFT, 0);
    Text_DrawStyled(STYLE_LARGE, gRaceControls + TEXT_RACE_SETTING1, CHOICE_X,
                    DIALOG_LINES_Y + LINE_HEIGHT, ALIGN_RIGHT, COLOUR_VALUE);
    Text_DrawStyled(STYLE_LARGE, TEXT_DRAGCONTROLS, DIALOG_LINES_X,
                    DIALOG_LINES_Y + 2 * LINE_HEIGHT, ALIGN_LEFT, 0);
    Text_DrawStyled(STYLE_LARGE, gDragControls + TEXT_DRAG_SETTING1, CHOICE_X,
                    DIALOG_LINES_Y + 2 * LINE_HEIGHT, ALIGN_RIGHT, COLOUR_VALUE);
    return 0;
}
