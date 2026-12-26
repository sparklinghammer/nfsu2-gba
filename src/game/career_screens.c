/* rom:0x117B14..0x117F18 -- STATE_DIALOGS_OPEN and STATE_UNDERGROUND_TITLE and the
 * drawing of some of the dialogs: UNDERGROUND MODE, CUSTOMIZE CAR, TRADE CARS, UPGRADED
 * TO.
 *
 * STATE_DIALOGS_OPEN, STATE_DIALOGS and STATE_UNDERGROUND_TITLE form a closed group
 * (specs/NFSU2_MODEL_FORMAT.md, "States 16, 17 and 25: a closed group"): STATE_DIALOGS
 * opens on the dialog gDialogToOpen (0x030062F8); gDialog (0x03006300) is the one shown
 * and gDialogBack (0x030062F0) the one to go back to. A dialog draws a box
 * (ShownPage_CopyFullPicture), two arrow frames (Dialog_DrawArrowFrames), its title at
 * (120, 18) and its lines from (40, 39), 16 pixels apart; Text_DrawWrappedNarrow draws
 * a scrolling list and the arrows are lit when there are rows above or below.
 *
 * The file's run stops at RivalChallenge_Draw (0x08117F18): career_strings.c (util.c's
 * string helpers again, built with -finline-functions) and career_dialogs.c (the
 * arrows, the underground title's state's opening and a window of rows) follow it.
 * 0x08117D28 hides in padding the listing took for data. Text ids are the text table's
 * keys. Readings by the code. */
#include "global.h"
#include "world.h"
#include "car_data.h"
#include "front_end.h"
#include "game_state.h"
#include "pictures.h"
#include "screens.h"
#include "text.h"
#include "sound.h"
#include "text_ids.h"
#include "career.h"

s32 CarTradeDone_Draw(struct World *world);

#define LINE_HEIGHT     16

/* rom:0x117B14 -- the underground title's state's frame: B asks to leave; once the fade is
 * over, the race opens, to come back on DIALOG_EVENTS (DIALOG_CHALLENGE with the context's
 * freeRace). */
s32 UndergroundTitle_Run(struct World *world)
{
    State_ExchangeLinkFrame();
    if (gExitCode != 0)
    {
        if (gScreenFade == 0)
        {
            Screen_Close(world);
            gContext->backFromRace = 1;
            gMainPhase = MAIN_OPEN_RACE;
            if (gContext->freeRace)
                gDialogToOpen = DIALOG_CHALLENGE;
            else
                gDialogToOpen = DIALOG_EVENTS;
            /* matching: this early return lets the two stores share their end */
            return 1;
        }
    }
    else if (gScreenFade == 0)
    {
        if (gKeysPressed & BUTTON_B)
        {
            gExitCode = 1;
            gScreenFade = FADE_OUT;
        }
        UndergroundTitle_Hook(world, 8);
    }
    return 1;
}

/* rom:0x117BA8 -- the dialogs opened on DIALOG_START, nothing to go back to. */
s32 Dialogs_OpenFirst(void)
{
    gExitCode = 0;
    gScreenFade = FADE_IN;
    gDialogEntered = 0;
    gDialog = DIALOG_START;
    gDialogBack = DIALOG_NONE;
    gUnusedDialogPair[0] = 0;
    gUnusedDialogPair[1] = 0;
    return 1;
}

/* rom:0x117BE8 -- Screen_Close on the screen, after Dialogs_OpenFirst.
 * Nothing calls it (no bl, no ARM branch and no word equal to its address in the image). */
void CareerScreen_UnusedClose(struct World *world)
{
    Screen_Close(world);
}

/* rom:0x117BF4 -- UNDERGROUND MODE: create new, customize car (the second lit
 * when +gDialogFirstRow (0x03006318) is clear), picture 38 in one case. */
s32 UndergroundStart_Draw(struct World *world)
{
    s32 x = DIALOG_LINES_X;
    s32 y = DIALOG_LINES_Y;
    s32 i;

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Text_DrawStyled(STYLE_SMALL, TEXT_UNDERGROUND_MODE, DIALOG_TITLE_X, DIALOG_TITLE_Y,
                    ALIGN_CENTRE, 0);
    Dialog_DrawArrowFrames();
    if (gDialogRow == 1 && gDialogFirstRow == 0)
        Picture_DrawWithFlags(world, PICTURE_SELECT, DIALOG_SELECT_X, DIALOG_SELECT_Y);
    for (i = 0; i < 2; i++)
    {
        s32 colour = 0;

        if (i == 1 && gDialogFirstRow == 0)
            colour = 0x18;
        Text_DrawStyled(STYLE_LARGE, TEXT_U_CREATE_NEW + i, x, y, ALIGN_LEFT, colour);
        y += LINE_HEIGHT;
    }
    return 0;
}

/* rom:0x117C8C -- a list under UNDERGROUND MODE, with picture 44. */
s32 UndergroundIntro_Draw(struct World *world, u8 first, u8 last)
{
    s32 count;

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    Picture_DrawWithFlags(world, PICTURE_BACK, DIALOG_BACK_X, DIALOG_BACK_Y);
    Text_DrawStyled(STYLE_SMALL, TEXT_UNDERGROUND_MODE, DIALOG_TITLE_X, DIALOG_TITLE_Y,
                    ALIGN_CENTRE, 0);
    count = Text_DrawWrappedNarrow(DIALOG_LINES_X, DIALOG_LINES_Y, Text_ResolveString(gLanguage, 0),
                                   (s8)first, (s8)last, TRUE);
    if ((s8)first > 0)
        Dialog_LightUpArrow();
    if ((s8)last < count)
        Dialog_LightDownArrow();
    return 0;
}

/* rom:0x117D10 -- the front end left for the garage, to come back on DIALOG_MENU. */
s32 FrontEndExit_Run(void)
{
    gExitCode = EXIT_DIALOGS_TO_GARAGE;
    gDialogToOpen = DIALOG_MENU;
    return 0;
}

/* rom:0x117D28 (hidden in padding) -- answers 0. Nothing calls it. */
s32 Career_UnusedZero(void)
{
    return 0;
}

/* rom:0x117D2C, 0x117D30, 0x117D34 -- the drawers of StubList_Run,
 * StringWindow_Run and EventBoard_Run (underground_lists.c), which pass
 * them the screen and the window's rows: they answer 0 and draw nothing
 * in this build. */
s32 StubList_Draw(struct World *world, s32 first, s32 last)
{
    return 0;
}

s32 StringWindow_Draw(struct World *world)
{
    return 0;
}

s32 EventBoard_Draw(struct World *world, s32 first, s32 last)
{
    return 0;
}

/* rom:0x117D38 -- a list under UNDERGROUND MODE titled by gDialogScratchA
 * (0x03006308), picture 44 unless the context's raceDone is set. */
s32 TextWindow_Draw(struct World *world, u8 first, u8 last)
{
    s32 count;

    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    if (gContext->raceDone == 0)
        Picture_DrawWithFlags(world, PICTURE_BACK, DIALOG_BACK_X, DIALOG_BACK_Y);
    Text_DrawStyled(STYLE_SMALL, TEXT_UNDERGROUND_MODE, DIALOG_TITLE_X, DIALOG_TITLE_Y,
                    ALIGN_CENTRE, 0);
    count = Text_DrawWrappedNarrow(DIALOG_LINES_X, DIALOG_LINES_Y, Text_ResolveString(gLanguage,
                                   gDialogScratchA), (s8)first, (s8)last, TRUE);
    if ((s8)first > 0)
        Dialog_LightUpArrow();
    if ((s8)last < count)
        Dialog_LightDownArrow();
    return 0;
}

/* rom:0x117DCC -- CUSTOMIZE CAR: trade cars, upgrade. */
s32 CustomizeCar_Draw(struct World *world)
{
    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    Text_DrawStyled(STYLE_SMALL, TEXT_U_CUSTOMIZE_CAR, DIALOG_TITLE_X, DIALOG_TITLE_Y, ALIGN_CENTRE,
                    0);
    Text_DrawStyled(STYLE_LARGE, TEXT_TRADE_CAR, DIALOG_LINES_X, DIALOG_LINES_Y, ALIGN_LEFT, 0);
    Text_DrawStyled(STYLE_LARGE, TEXT_UPGRADED, DIALOG_LINES_X, DIALOG_LINES_Y + LINE_HEIGHT,
                    ALIGN_LEFT, 0);
    return 0;
}

/* rom:0x117E20 -- the "traded / upgraded" message's frame: A or B goes to
 * DIALOG_CAR_TRADE, remembering this one. */
s32 CarTradeDone_Run(struct World *world)
{
    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        gDialogRow = 0;
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    CarTradeDone_Draw(world);
    if ((gKeysPressed & BUTTON_A) || (gKeysPressed & BUTTON_B))
    {
        gDialogBack = gDialog;
        gDialog = DIALOG_CAR_TRADE;
        gDialogEntered = 0;
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    return 0;
}

/* rom:0x117E9C -- TRADE CARS or TRADED CAR. (by gDialogListLength
 * (0x0300630C)), UPGRADED TO and, for the first, the next text. */
s32 CarTradeDone_Draw(struct World *world)
{
    ShownPage_CopyFullPicture(world, PICTURE_BACKGROUND);
    Dialog_DrawArrowFrames();
    Text_DrawStyled(STYLE_SMALL, TEXT_TRADE_CAR + gDialogListLength, DIALOG_TITLE_X,
                    DIALOG_TITLE_Y, ALIGN_CENTRE, 0);
    Text_DrawStyled(STYLE_LARGE, TEXT_UPGRADED_TO, DIALOG_LINES_X, DIALOG_LINES_Y, ALIGN_LEFT, 0);
    if (gDialogListLength == 0)
        Text_DrawStyled(STYLE_LARGE, sUndergroundCars[gDialogScratchB].name,
                        DIALOG_LINES_X, DIALOG_LINES_Y + LINE_HEIGHT, ALIGN_LEFT, 0);
    return 0;
}
