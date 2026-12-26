/* rom:0x1175D8..0x117B14 -- the dialogs' track list (SELECT TRACK, the current
 * mode's track menu, sTrackMenus), its frame and its drawing, and the drift's
 * challenge: the rival met and the score to beat (DRIFT, SCORED:), with the
 * player's score once the race is run. underground_options.c comes before,
 * career_screens.c follows. The score to beat comes from Drift_ComputeTargetScore
 * (underground_hooks.c) on the drift screen's first frame and is kept at
 * gDialogScratchB (0x03006314) while the screen shows it. Readings by the
 * code. */
#include "global.h"
#include "number_text.h"
#include "world.h"
#include "career.h"
#include "front_end.h"
#include "pictures.h"
#include "text.h"
#include "sound.h"
#include "game_state.h"
#include "race.h"
#include "screens.h"
#include "text_ids.h"

/* matching: answered as an s32 where the score is a u32, so that agbcc
 * loads the score's address before the call */
s32 TrackList_Draw(struct World *world, s8 first, s8 last);
s32 DriftChallenge_Draw(struct World *world);

#define TRACK_COUNT(mode)       ((u8)sTrackMenus[mode].count)

#define LINE_HEIGHT     16
#define ROW_DRIFT       3       /* the drift's row of draws */

/* rom:0x1175D8 -- SELECT TRACK's frame: the current mode's tracks four
 * at a time (drawn by TrackList_Draw); A keeps the lit track's row in the
 * context's eventIndex and opens DIALOG_FEE; up and down move the lit row,
 * or the window at its ends, while no fade runs. */
s32 TrackList_Run(struct World *world)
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
    TrackList_Draw(world, first, last);
    if (gKeysPressed & BUTTON_A)
    {
        /* matching: the context taken first, then the row in a variable
         * of its own; as one statement agbcc gives the window's rows each
         * other's registers */
        struct Context *context = gContext;
        u8 row = first + gDialogRow;

        context->eventIndex = row;
        gDialogBack = gDialog;
        gDialog = DIALOG_FEE;
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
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
            if (last < TRACK_COUNT(gContext->gameMode))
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

/* rom:0x117768 -- SELECT TRACK: the current mode's tracks from first to
 * last, with picture 44 while raceDone is clear and the arrows. */
s32 TrackList_Draw(struct World *world, s8 first, s8 last)
{
    s32 x = DIALOG_LINES_X;
    s32 y = DIALOG_LINES_Y;
    s32 i;

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    if (gContext->raceDone == 0)
        Picture_DrawWithFlags(world, PICTURE_BACK, DIALOG_BACK_X, DIALOG_BACK_Y);
    if (first > 0)
        Dialog_LightUpArrow();
    if (last < TRACK_COUNT(gContext->gameMode))
        Dialog_LightDownArrow();
    Text_DrawStyled(STYLE_SMALL, TEXT_SELECT_TRACK, DIALOG_TITLE_X, DIALOG_TITLE_Y, ALIGN_CENTRE,
                    0);
    for (i = first; i < last; i++)
    {
        Text_DrawStyled(STYLE_LARGE,
                        (u32)sTrackMenus[gContext->gameMode].tracks[i].name, x,
                        y, ALIGN_LEFT, 0);
        y += LINE_HEIGHT;
    }
    return 0;
}

/* rom:0x117844 -- the drift's challenge: on the first frame before the
 * race, the score to beat is set (Drift_ComputeTargetScore); A starts the race
 * (EXIT_TO_RACE, fading out), or after it opens DIALOG_EVENTS. */
s32 DriftChallenge_Run(struct World *world)
{
    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        if (gContext->backFromRace == 0)
            gDialogScratchB = Drift_ComputeTargetScore();
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    DriftChallenge_Draw(world);
    if (gContext->backFromRace == 0)
    {
        if (gKeysPressed & BUTTON_A)
        {
            gScreenFade = FADE_OUT;
            gExitCode = EXIT_TO_RACE;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
        }
    }
    else if (gKeysPressed & BUTTON_A)
    {
        gDialogBack = gDialog;
        gDialog = DIALOG_EVENTS;
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    return 0;
}

/* rom:0x11790C -- the drift's challenge drawn: DRIFT, the rival (at the
 * row's last place once the row has ended), SCORED: and the score to
 * beat; after the race, the player's name and score. */
s32 DriftChallenge_Draw(struct World *world)
{
    s32 x = DIALOG_LINES_X;
    s32 y = DIALOG_LINES_Y;
    char number[8];
    u8 rival;

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    Picture_DrawWithFlags(world, PICTURE_BACK, DIALOG_BACK_X, DIALOG_BACK_Y);
    Text_DrawStyled(STYLE_SMALL, TEXT_DRIFT, DIALOG_TITLE_X, DIALOG_TITLE_Y, ALIGN_CENTRE, 0);
    /* the rival met: at the row's last place once the row has ended */
    rival = gContext->draws[ROW_DRIFT][Draws_IsRowEnded() ? gContext->drawLast
                                       : gContext->drawNext];
    Text_DrawStyled(STYLE_LARGE, (u32)sRivalNamesKind1[rival], x, y, ALIGN_LEFT, 0);
    y += LINE_HEIGHT;
    Text_DrawStyled(STYLE_LARGE, TEXT_SCORED, x, y, ALIGN_LEFT, 0);
    FormatNumber(gDialogScratchB, number);
    Text_DrawStyled(STYLE_LARGE, (u32)number, x + 60, y, ALIGN_LEFT, 0);
    y += LINE_HEIGHT;
    if (gContext->backFromRace)
    {
        Text_DrawStyled(STYLE_LARGE, (u32)Underground_GetCounts(), x, y, ALIGN_LEFT, 0);
        y += LINE_HEIGHT;
        Text_DrawStyled(STYLE_LARGE, TEXT_SCORED, x, y, ALIGN_LEFT, 0);
        FormatNumber(gRaceScore, number);
        Text_DrawStyled(STYLE_LARGE, (u32)number, x + 60, y, ALIGN_LEFT, 0);
    }
    return 0;
}
