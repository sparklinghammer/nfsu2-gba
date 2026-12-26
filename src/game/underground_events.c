/* rom:0x1160F8..0x11708C -- the dialogs around an event: the
 * reward unlocked, the underground cars' list (trade or upgrade), the
 * entry fee or purse with the race counts that may raise the level, a
 * rival's challenge accepted, and the race's opponents and laps.
 *
 * As in underground_screens.c and underground_lists.c, a dialog sets its
 * window up on its first frame and keeps its rows in gDialogFirstRow
 * (0x03006318), gDialogLastRow (0x030062F4) and gDialogListLength
 * (0x0300630C) between frames; here those bytes also hold what a reward
 * unlocked (its kinds in 0x03006318 and 0x0300630C, the cars in 0x030062F4
 * and gDialogScratchA (0x03006308), how many in gDialogScratchB
 * (0x03006314)), filled by Reward_CountUnlocked (a stub in this build). The
 * race's settings are the context's 4 bit fields; the screen stores them
 * one lower (laps two lower) while they are chosen and adds that back when A
 * accepts.
 *
 * Text ids are the string table's keys (REWARD, YOU HAVE UNLOCKED, LV,
 * ENTRY FEE, PURSE, FEE FOR THIS RACE, PURSE FOR THIS RACE, YOU HAVE WON,
 * RACE OPTIONS, OPPONENTS, NUM LAPS). Readings by the code. */
#include "global.h"
#include "number_text.h"
#include "world.h"
#include "car_data.h"
#include "race_data.h"
#include "career.h"
#include "front_end.h"
#include "pictures.h"
#include "text.h"
#include "screens.h"
#include "sound.h"
#include "game_state.h"
#include "text_ids.h"
#include "menu_common.h"

s32 Reward_Draw(struct World *world);
s32 CarTrade_Draw(struct World *world, s8 first, s8 last);
s32 FeeScreen_Draw(struct World *world);
s32 RaceSettings_Draw(struct World *world, u8 rows);

#define LINE_HEIGHT     16
#define VALUE_X         140
#define COLOUR_LOCKED   3
#define COLOUR_VALUE    COLOUR_GREEN

/* rom:0x1160F8 -- a reward: A goes to DIALOG_MENU, remembering this one;
 * B (with raceDone set) goes to 3 too. */
s32 Reward_Run(struct World *world)
{
    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        gDialogRow = 0;
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    Reward_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        gDialogBack = gDialog;
        gDialog = DIALOG_MENU;
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if ((gKeysPressed & BUTTON_B) && gContext->raceDone)
    {
        gDialog = DIALOG_MENU;
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    return 0;
}

/* rom:0x11619C -- REWARD: YOU HAVE UNLOCKED, then one or two rewards (how
 * many in gDialogScratchB (0x03006314)), each a car of the list (kind 0)
 * or LV and a level (kinds 1 and 2). The level's text is never written in
 * this function: the cartridge draws the buffer as the stack holds it. */
s32 Reward_Draw(struct World *world)
{
    s32 x = DIALOG_LINES_X;
    s32 y;
    char level[8];

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    Text_DrawStyled(STYLE_SMALL, TEXT_REWARD, DIALOG_TITLE_X, DIALOG_TITLE_Y, ALIGN_CENTRE, 0);
    Text_DrawStyled(STYLE_LARGE, TEXT_YOUHAVEUNLOCKED, DIALOG_LINES_X, DIALOG_LINES_Y, ALIGN_LEFT,
                    0);
    y = DIALOG_LINES_Y + LINE_HEIGHT;
    if (gDialogScratchB != 0)
    {
        switch (gDialogFirstRow)
        {
        case 0:
            Text_DrawStyled(STYLE_LARGE,
                            (u32)sUndergroundCars[gDialogLastRow].name, x, y,
                            ALIGN_LEFT, 0);
            break;
        case 1:
            Text_DrawStyled(STYLE_LARGE, TEXT_LV, x + 136, y, ALIGN_LEFT, 0);
            Text_DrawStyled(STYLE_LARGE, (u32)level, x + 155, y, ALIGN_LEFT, 0);
            break;
        case 2:
            Text_DrawStyled(STYLE_LARGE, TEXT_LV, x + 136, y, ALIGN_LEFT, 0);
            Text_DrawStyled(STYLE_LARGE, (u32)level, x + 155, y, ALIGN_LEFT, 0);
            break;
        }
        y += LINE_HEIGHT;
        if (gDialogScratchB > 1)
        {
            switch (gDialogListLength)
            {
            case 0:
                Text_DrawStyled(STYLE_LARGE,
                                (u32)sUndergroundCars[gDialogScratchA].name,
                                x, y, ALIGN_LEFT, 0);
                break;
            case 1:
                Text_DrawStyled(STYLE_LARGE, TEXT_LV, x + 136, y, ALIGN_LEFT, 0);
                Text_DrawStyled(STYLE_LARGE, (u32)level, x + 155, y, ALIGN_LEFT, 0);
                break;
            case 2:
                Text_DrawStyled(STYLE_LARGE, TEXT_LV, x + 136, y, ALIGN_LEFT, 0);
                Text_DrawStyled(STYLE_LARGE, (u32)level, x + 155, y, ALIGN_LEFT, 0);
                break;
            }
        }
    }
    return 0;
}

/* rom:0x116318 -- the underground cars, fourteen to trade
 * (gDialogListLength (0x0300630C) 0) or 27 or 39 to upgrade: A on a car
 * within reach of the level or on any upgrade keeps its row in
 * gDialogScratchB (0x03006314) and opens DIALOG_CAR_TRADED; B goes to
 * DIALOG_CUSTOMIZE. Nothing is paid and no car changes: the purchase
 * (CarList_TryTakeCar) is never called, and nothing opens this dialog. */
s32 CarTrade_Run(struct World *world)
{
    s8 first;
    s8 last;
    u8 count;
    u8 row;
    bool32 open;

    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        gDialogRow = 0;
        first = 0;
        last = DIALOG_ROWS;
        if (gDialogListLength == 0)
            count = 14;
        else if (gDialogListLength == 1)
            count = 27;
        else
            count = 39;
    }
    else
    {
        first = gDialogFirstRow;
        last = gDialogLastRow;
        count = gDialogScratchA;
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    CarTrade_Draw(world, first, last);
    if (gKeysPressed & BUTTON_A)
    {
        open = FALSE;
        row = first + gDialogRow;
        switch (gDialogListLength)
        {
        case 0:
            if (sUndergroundCars[row].level <= gContext->level)
                open = TRUE;
            break;
        case 1:
            open = TRUE;
            break;
        case 2:
            open = TRUE;
            break;
        }
        if (open)
        {
            gDialogScratchB = row;
            gDialogBack = gDialog;
            gDialog = DIALOG_CAR_TRADED;
            gDialogEntered = 0;
            gDialogRow = 0;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        gDialogBack = gDialog;
        gDialog = DIALOG_CUSTOMIZE;
        gDialogEntered = 0;
        gDialogRow = 0;
    }
    if (gKeysPressed & BUTTON_UP)
    {
        if (gDialogRow == 0)
        {
            if (first > 0)
            {
                first--;
                last--;
            }
        }
        else
            gDialogRow--;
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        if (gDialogRow == DIALOG_ROWS - 1)
        {
            if (last < count)
            {
                first++;
                last++;
            }
        }
        else
            gDialogRow++;
    }
    gDialogFirstRow = first;
    gDialogLastRow = last;
    gDialogScratchA = count;
    return 0;
}

/* rom:0x116504 -- the cars' list drawn: TRADE CAR or UPGRADE, and for
 * the trade the cars' names, greyed above the level. */
s32 CarTrade_Draw(struct World *world, s8 first, s8 last)
{
    s32 x = DIALOG_LINES_X;
    s32 y = DIALOG_LINES_Y;
    s32 i;

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    Text_DrawStyled(STYLE_SMALL, TEXT_TRADE_CAR + gDialogListLength,
                    DIALOG_TITLE_X, DIALOG_TITLE_Y, ALIGN_CENTRE, 0);
    for (i = first; i < last; i++)
    {
        if (gDialogListLength == 0)
        {
            if (sUndergroundCars[i].level <= gContext->level)
                Text_DrawStyled(STYLE_LARGE, sUndergroundCars[i].name, x, y,
                                ALIGN_LEFT, 0);
            else
                Text_DrawStyled(STYLE_LARGE, sUndergroundCars[i].name, x, y,
                                ALIGN_LEFT, COLOUR_LOCKED);
        }
        y += LINE_HEIGHT;
    }
    return 0;
}

/* rom:0x1165C4 -- the fee or purse: A goes to DIALOG_EVENTS before a race
 * (raceDone clear); after one, when the wins outnumber the losses by more
 * than previousLevel, the level is kept there and the rewards are counted
 * (Reward_CountUnlocked): any opens DIALOG_REWARD, else DIALOG_MENU.
 * Reward_CountUnlocked is empty, so gDialogScratchB keeps what it held: after a
 * drift its score to beat, and DIALOG_REWARD opens with no reward. */
s32 FeeScreen_Run(struct World *world)
{
    if (gScreenFade != 0)
        gKeysPressed = 0;
    if (gKeysPressed & BUTTON_A)
    {
        gDialogBack = gDialog;
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        if (gContext->raceDone == 0)
            gDialog = DIALOG_EVENTS;
        else
        {
            u16 wins = Races_CountWins();
            s32 lead = wins - (u16)Races_CountLosses();

            if (lead > gContext->previousLevel)
            {
                gContext->previousLevel = gContext->level;
                Reward_CountUnlocked(lead, &gDialogFirstRow, &gDialogLastRow,
                                     &gDialogListLength,
                             &gDialogScratchA, &gDialogScratchB, &gMessageText);
                if (gDialogScratchB != 0)
                {
                    gDialogBack = gDialog;
                    gDialog = DIALOG_REWARD;
                    gDialogEntered = 0;
                    gDialogRow = 0;
                }
                else
                    gDialog = DIALOG_MENU;
            }
            else
                gDialog = DIALOG_MENU;
        }
    }
    if ((gKeysPressed & BUTTON_B) && gContext->raceDone)
    {
        gDialog = DIALOG_MENU;
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    FeeScreen_Draw(world);
    return 0;
}

/* rom:0x116710 -- ENTRY FEE with the race's fee and purse before a race,
 * PURSE with YOU HAVE WON and the purse after one (Event_GetFee,
 * Event_GetPrize for the current mode). */
s32 FeeScreen_Draw(struct World *world)
{
    s32 y = DIALOG_LINES_Y;
    char number[12];

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    if (gContext->raceDone == 0)
        Picture_DrawWithFlags(world, PICTURE_BACK, DIALOG_BACK_X, DIALOG_BACK_Y);
    if (gContext->raceDone == 0)
        Text_DrawStyled(STYLE_SMALL, TEXT_ENTRY_FEE, DIALOG_TITLE_X, DIALOG_TITLE_Y, ALIGN_CENTRE,
                        0);
    else
        Text_DrawStyled(STYLE_SMALL, TEXT_PRIZE_MONEY, DIALOG_TITLE_X, DIALOG_TITLE_Y, ALIGN_CENTRE,
                        0);
    if (gContext->raceDone == 0)
    {
        Text_DrawStyled(STYLE_LARGE, TEXT_RACE_FEE, DIALOG_LINES_X, y, ALIGN_LEFT, 0);
        y += LINE_HEIGHT;
        FormatNumber(Event_GetFee(gContext->gameMode), number);
        Text_DrawStyled(STYLE_LARGE, (u32)number, DIALOG_LINES_X, y, ALIGN_LEFT, 0);
        y += LINE_HEIGHT;
        Text_DrawStyled(STYLE_LARGE, TEXT_RACE_PURSE, DIALOG_LINES_X, y, ALIGN_LEFT, 0);
        y += LINE_HEIGHT;
        FormatNumber(Event_GetPrize(gContext->gameMode), number);
        Text_DrawStyled(STYLE_LARGE, (u32)number, DIALOG_LINES_X, y, ALIGN_LEFT, 0);
    }
    else
    {
        Text_DrawStyled(STYLE_LARGE, TEXT_YOU_HAVE_WON, DIALOG_LINES_X, y, ALIGN_LEFT, 0);
        y += LINE_HEIGHT;
        FormatNumber(Event_GetPrize(gContext->gameMode), number);
        Text_DrawStyled(STYLE_LARGE, (u32)number, DIALOG_LINES_X, y, ALIGN_LEFT, 0);
    }
    return 0;
}

/* rom:0x116990 -- a rival's challenge (string 0): A, when the challenge
 * is open (freeRace), sets a race up against a rival of row 0 at random
 * (its next place the row's end, its last place drawn among the first
 * ten), circuit mode, two laps, one opponent, a track, direction and
 * traffic at random, and starts it (Event_StartRace). Otherwise the fee is
 * given back when the player's car beat the rival's, and DIALOG_MENU
 * follows with the state kept. */
s32 RivalChallenge_Run(struct World *world)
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
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        if (gContext->freeRace)
        {
            gContext->drawNext = Draws_FindPlace(DRAW_END, 0);
            gContext->drawLast = Random2_Below(10);
            while (gContext->drawLast == gContext->drawNext)
                gContext->drawLast = Random2_Below(10);
            gContext->gameMode = MODE_CIRCUIT;
            gContext->raceLaps = 2;
            gContext->eventIndex = Random2_Below(12);
            gContext->raceDirection = Random2_Below(2);
            gContext->raceOpponents = 1;
            gContext->raceTraffic = Random2_Below(4);
            Event_StartRace();
        }
        else
        {
            if (gRaceResults.first[0] < gRaceResults.first[1])
                gContext->points += Event_GetFee(gContext->gameMode);
            gDialogBack = gDialog;
            gDialogEntered = 0;
            gDialogRow = 0;
            gDialog = DIALOG_MENU;
            Underground_KeepState();
        }
    }
    RivalChallenge_Draw(world, first, last);
    if (gContext->freeRace)
    {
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
    }
    gDialogFirstRow = first;
    gDialogLastRow = last;
    gDialogListLength = count;
    return 0;
}

/* DIALOG_RACE_SETTINGS's rows. */
enum
{
    RACE_SETTING_ROW_OPPONENTS,
    RACE_SETTING_ROW_LAPS
};

/* rom:0x116C34 -- the race's settings: opponents and laps for a circuit,
 * opponents for the other modes, none for the drift; left and right turn
 * the lit setting round, A accepts and opens DIALOG_TRACKS. */
s32 RaceSettings_Run(struct World *world)
{
    u8 rows;

    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        gDialogRow = 0;
        /* two settings for circuits, one for the other modes, none for the drift */
        if (gContext->gameMode == MODE_CIRCUIT)
            rows = 2;
        else if (gContext->gameMode == MODE_SPRINT)
            rows = 1;
        else if (gContext->gameMode != MODE_DRIFT)
            rows = 1;
        else
            rows = 0;
        gContext->raceDirection = 0;
        gContext->raceOpponents = 0;
        gContext->raceTraffic = 0;
        gContext->raceLaps = 1;
    }
    else
        rows = gDialogFirstRow;
    if (gScreenFade != 0)
        gKeysPressed = 0;
    RaceSettings_Draw(world, rows);
    if (gKeysPressed & BUTTON_A)
    {
        gContext->raceOpponents++;
        gContext->raceLaps += 2;
        gDialogBack = gDialog;
        gDialog = DIALOG_TRACKS;
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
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
        if (gDialogRow == RACE_SETTING_ROW_OPPONENTS)
        {
            if (gContext->raceOpponents == 0)
                gContext->raceOpponents = 2;
            else
                gContext->raceOpponents--;
        }
        else if (gDialogRow == RACE_SETTING_ROW_LAPS)
        {
            if (gContext->raceLaps == 0)
                gContext->raceLaps = 2;
            else
                gContext->raceLaps--;
        }
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if ((gKeysPressed & BUTTON_RIGHT) && gScreenFade == 0)
    {
        if (gDialogRow == RACE_SETTING_ROW_OPPONENTS)
        {
            if (gContext->raceOpponents == 2)
                gContext->raceOpponents = 0;
            else
                gContext->raceOpponents++;
        }
        else if (gDialogRow == RACE_SETTING_ROW_LAPS)
        {
            if (gContext->raceLaps == 2)
                gContext->raceLaps = 0;
            else
                gContext->raceLaps++;
        }
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    gDialogFirstRow = rows;
    return 0;
}

/* rom:0x116EE4 -- the race's settings drawn: RACE OPTIONS, then a row for
 * the opponents (stored one lower) and, when there are two rows, one for
 * the laps (stored two lower), each number written into a buffer of its
 * own by number_text.h's helpers. */
s32 RaceSettings_Draw(struct World *world, u8 rows)
{
    s32 y = DIALOG_LINES_Y;
    char number[12];

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    if (gContext->raceDone == 0)
        Picture_DrawWithFlags(world, PICTURE_BACK, DIALOG_BACK_X, DIALOG_BACK_Y);
    Picture_DrawWithFlags(world, PICTURE_PREVIOUS, DIALOG_PREVIOUS_X, DIALOG_SIDES_Y);
    Picture_DrawWithFlags(world, PICTURE_NEXT, DIALOG_NEXT_X, DIALOG_SIDES_Y);
    Text_DrawStyled(STYLE_SMALL, TEXT_RACE_OPTIONS, DIALOG_TITLE_X, DIALOG_TITLE_Y, ALIGN_CENTRE,
                    0);
    Text_DrawStyled(STYLE_LARGE, TEXT_OPPONENTS, DIALOG_LINES_X, y, ALIGN_LEFT, 0);
    FormatNumber(gContext->raceOpponents + 1, number);
    Text_DrawStyled(STYLE_LARGE, (u32)number, VALUE_X, y, ALIGN_LEFT, COLOUR_VALUE);
    y += LINE_HEIGHT;
    if (rows > 1)
    {
        Text_DrawStyled(STYLE_LARGE, TEXT_NUM_LAPS, DIALOG_LINES_X, y, ALIGN_LEFT, 0);
        FormatNumber(gContext->raceLaps + 2, number);
        Text_DrawStyled(STYLE_LARGE, (u32)number, VALUE_X, y, ALIGN_LEFT, COLOUR_VALUE);
        /* matching: dead, as after the first row. The cartridge sets the
         * second row's 55 before the first number's digit loop (loop.c
         * hoists y + LINE_HEIGHT there) and keeps it in r9 through that
         * loop, spilling rows to a 24-byte frame. The hoisted sum stays
         * where loop.c put it only while this second sum refers to it;
         * without it local-alloc.c moves the 55 next to its one use and
         * the frame is 20 bytes. flow.c deletes this store afterwards. */
        y += LINE_HEIGHT;
    }
    return 0;
}
