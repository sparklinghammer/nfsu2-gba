/* The underground mode's pages (augmented build only; scripts/build_augmented.py): the
 * background, the arrows, the rows whose texts have moved, and the five pages that the
 * cartridge no longer draws. Their layout is this build's: nothing says what it was. */
#include "global.h"
#include "career.h"
#include "cars.h"
#include "engine_calls.h"
#include "front_end.h"
#include "message_box.h"
#include "menu_common.h"
#include "pictures.h"
#include "race_data.h"
#include "screens.h"
#include "sound.h"
#include "text.h"
#include "text_ids.h"
#include "world.h"
#include "underground.h"

#define PAGE_BYTES          (240 * 160)
#define LINE_HEIGHT         16
#define RIGHT_X             204         /* where a page's numbers end */
#define SECOND_X            162         /* and those before them */
#define ARROW_X             218         /* the middle of the two arrows */
#define ARROW_UP_Y          46
#define ARROW_DOWN_Y        75
#define ARROW_ROWS          8
#define ARROW_COLOUR        0x0C        /* the brown of the cartridge's two squares */
#define SLOT_ROWS           6           /* EventBoard_Run counts six rows for each race */
#define MODES               4
#define LAST_PLACE_LOSSES   6           /* the game is lost at the sixth */

static const u16 sModeTexts[MODES] = { TEXT_CIRCUIT, TEXT_SPRINT, TEXT_DRAG, TEXT_DRIFT };

/* In place of ShownPage_CopyFullPicture, which copies the packed picture as it is: the
 * page unpacked by the state's opener. Only the mode's dialogs call it, for that picture. */
void Ug_DrawBackground(struct World *world, s32 picture)
{
    gIwramCopy(SHOWN_PAGE, gPictureBuffer, PAGE_BYTES);
}

/* In place of Dialog_DrawArrowFrames, two brown squares: an arrow is drawn when lit. */
void Ug_DrawNoArrows(void)
{
}

static void Arrow_Draw(s32 y, s32 step)
{
    u16 *row = (u16 *)(SHOWN_PAGE + y * 240 + ARROW_X);
    s32 i;
    s32 j;

    for (i = 1; i <= ARROW_ROWS; i++)
    {
        for (j = -((i + 1) >> 1); j < (i + 1) >> 1; j++)
            row[j] = ARROW_COLOUR << 8 | ARROW_COLOUR;
        row += step * 120;
    }
}

void Ug_LightUpArrow(void)
{
    Arrow_Draw(ARROW_UP_Y, 1);
}

void Ug_LightDownArrow(void)
{
    Arrow_Draw(ARROW_DOWN_Y + ARROW_ROWS, -1);
}

static void Page_Begin(struct World *world, u32 title)
{
    Ug_DrawBackground(world, 1);
    Text_DrawStyled(STYLE_SMALL, title, DIALOG_TITLE_X, DIALOG_TITLE_Y, ALIGN_CENTRE, 0);
}

static void Page_Text(u32 text, s32 row, s32 colour)
{
    Text_DrawStyled(STYLE_LARGE, text, DIALOG_LINES_X, DIALOG_LINES_Y + LINE_HEIGHT * row,
                    ALIGN_LEFT, colour);
}

static void Page_Number(s32 number, s32 x, s32 row)
{
    char text[12];

    CareerText_FormatNumber(number, text);
    Text_DrawStyled(STYLE_LARGE, (u32)text, x, DIALOG_LINES_Y + LINE_HEIGHT * row, ALIGN_RIGHT,
                    COLOUR_GREEN);
}

static void Page_Arrows(s32 first, s32 last, s32 count)
{
    if (first > 0)
        Ug_LightUpArrow();
    if (last < count)
        Ug_LightDownArrow();
}

/* A driver of a row of draws, the player at its end. */
static const char *Driver_GetName(s32 draw)
{
    if (draw == DRAW_END)
        return PLAYER_NAME;
    return (gContext->drawKind == 0 ? sRivalNamesKind0 : sRivalNamesKind1)[draw];
}

/* ---- the start and the menu */

/* In UndergroundStart_Run's place, underground.c. `kept`: there is a game to go on with. */
void Ug_DrawStart(struct World *world, bool32 kept, s32 row)
{
    Page_Begin(world, TEXT_UNDERGROUND_MODE);
    Page_Text(TEXT_U_CREATE_NEW, 0, row == 0 ? COLOUR_GREEN : 0);
    Page_Text(TEXT_U_CONTINUE, 1, !kept ? COLOUR_RED : row == 1 ? COLOUR_GREEN : 0);
}

/* The rows in the order of what UndergroundMenu_Run does on each. */
static const u16 sMenuTexts[] =
{
    TEXT_U_VIEW_CHALLENGE_BOARD,
    TEXT_U_CUSTOMIZE_CAR,
    TEXT_U_RACE_RESULTS,
    TEXT_U_ADV_NEXT_NIGHT,
    TEXT_U_MY_INFORMATION,
    TEXT_SAVEGAME,
    TEXT_QUIT,
};

#define MENU_ROWS           ((s32)(sizeof(sMenuTexts) / sizeof(sMenuTexts[0])))
#define ROW_RACE            0
#define ROW_RESULTS         2
#define ROW_NEXT_NIGHT      3

/* In place of UndergroundMenu_Draw. */
s32 Ug_DrawMenu(struct World *world, s8 first, s8 last)
{
    s32 i;

    Page_Begin(world, TEXT_UNDERGROUND_MODE);
    for (i = first; i < last; i++)
    {
        s32 colour = i == first + gDialogRow ? COLOUR_GREEN : 0;

        if (gContext->raceDone ? i == ROW_RACE : i == ROW_RESULTS || i == ROW_NEXT_NIGHT)
            colour = colour ? COLOUR_GOLD : COLOUR_RED;     /* the cursor still shows */
        Page_Text(sMenuTexts[i], i - first, colour);
    }
    Page_Arrows(first, last, MENU_ROWS);
    return 0;
}

/* In place of UndergroundMenu_Run's MessageBox_Show after a save asked for: on a chip
 * without room for the mode, the game is only kept while the console is on. */
s32 Ug_ShowSaved(s32 text, s32 more, void (*callback)(void), u16 fill, u16 colour,
                 u16 unusedColour)
{
    if (UNDERGROUND->smallChip)
        text = (s32)UG_TEXT(UG_NOT_KEPT);
    return MessageBox_Show(text, more, callback, fill, colour, unusedColour);
}

/* ---- the rivals */

/* In place of RivalChoice_Run's DrawsRow_Draw, whose title and heading ask for text 0. The
 * row under the cursor is lit: the cartridge does not show it. */
s32 Ug_DrawRivals(struct World *world, s8 first, s8 last, s8 row)
{
    s32 y = DIALOG_LINES_Y - 2;
    char number[4];
    s32 i;

    Page_Begin(world, TEXT_U_VIEW_CHALLENGE_BOARD);
    Text_DrawStyled(STYLE_LARGE, sModeTexts[row], DIALOG_LINES_X, y, ALIGN_LEFT, COLOUR_GOLD);
    if (gContext->drawKind != 0)
    {
        Picture_DrawWithFlags(world, PICTURE_PREVIOUS, DIALOG_PREVIOUS_X, DIALOG_SIDES_Y);
        Picture_DrawWithFlags(world, PICTURE_NEXT, DIALOG_NEXT_X, DIALOG_SIDES_Y);
    }
    for (i = first; i < last; i++)
    {
        s32 draw = gContext->draws[row][i];
        s32 colour = i == first + gDialogRow ? COLOUR_GREEN : draw == DRAW_END ? COLOUR_GOLD : 0;

        y += LIST_ROW_HEIGHT;
        CareerText_FormatNumber(i + 1, number);
        Text_DrawStyled(STYLE_LARGE, (u32)number, DIALOG_LINES_X, y, ALIGN_LEFT, colour);
        Text_DrawStyled(STYLE_LARGE, (u32)Driver_GetName(draw), DIALOG_LINES_X + 20, y, ALIGN_LEFT,
                        colour);
    }
    Page_Arrows(first, last, gContext->drawCount);
    return 0;
}

/* In place of StringWindow_Draw, which is empty: who challenges the player. */
s32 Ug_DrawNotice(struct World *world)
{
    Page_Begin(world, TEXT_UNDERGROUND_MODE);
    Page_Text((u32)Driver_GetName(gContext->draws[gContext->gameMode][gContext->drawNext]), 0,
              COLOUR_GREEN);
    Page_Text((u32)UG_TEXT(UG_CHALLENGES_YOU), 1, 0);
    Page_Text(sModeTexts[gContext->gameMode], 3, COLOUR_GOLD);
    return 0;
}

/* ---- the night's races */

/* In place of EventBoard_Draw, which is empty: for each race of the night, its kind, the two
 * drivers, and the track of the player's; once they are run, who has beaten whom. */
s32 Ug_DrawBoard(struct World *world, s32 first, s32 last)
{
    s32 i;

    Page_Begin(world, gContext->raceDone ? TEXT_U_RACE_RESULTS : TEXT_U_VIEW_CHALLENGE_BOARD);
    for (i = first; i < last; i++)
    {
        s32 number = i / SLOT_ROWS;
        struct EventSlot *slot = &gContext->eventSlots[number];
        u8 *row = gContext->draws[slot->mode];
        s32 upper = row[slot->drawLast];
        s32 other = row[slot->drawNext];

        /* won: the two change places. The rivals' own pairs are in either order. */
        if (gContext->raceDone && slot->won == (slot->drawLast < slot->drawNext))
        {
            upper = other;
            other = row[slot->drawLast];
        }
        switch (i - number * SLOT_ROWS)
        {
        case 0:
            Page_Text(sModeTexts[slot->mode], i - first, COLOUR_GOLD);
            break;
        case 1:
            Page_Text((u32)Driver_GetName(upper), i - first,
                      gContext->raceDone ? COLOUR_GREEN : 0);
            break;
        case 2:
            Page_Text(gContext->raceDone ? TEXT_BEAT : (u32)"VS", i - first, COLOUR_GOLD);
            break;
        case 3:
            Page_Text((u32)Driver_GetName(other), i - first, 0);
            break;
        case 4:
            if (number == 0)
                Page_Text(sTrackMenus[slot->mode].tracks[slot->index].name, i - first, 0);
            break;
        }
    }
    if (gContext->raceDone && gDialogBack == DIALOG_MENU)       /* there, A does nothing */
        Picture_DrawWithFlags(world, PICTURE_BACK, DIALOG_BACK_X, DIALOG_BACK_Y);
    Page_Arrows(first, last, gContext->eventSlotCount * SLOT_ROWS);
    return 0;
}

/* In place of RivalChallenge_Draw: the race without a fee, then how it went. */
s32 Ug_DrawFreeRace(struct World *world, s32 first, s32 last)
{
    s32 rows;

    Page_Begin(world, TEXT_UNDERGROUND_MODE);
    if (gContext->freeRace)
    {
        rows = Text_DrawWrappedNarrow(DIALOG_LINES_X, DIALOG_LINES_Y,
                                      (const u8 *)UG_TEXT(UG_FREE_RACE), first, last, TRUE);
        Page_Arrows(first, last, rows);
        return 0;
    }
    /* a race left before its end has no result: the cartridge reads the one before it */
    if (gContext->forcedLoss)
    {
        gRaceResults.first[0] = RECORDS_END;
        gContext->forcedLoss = 0;
    }
    if (gRaceResults.first[0] < gRaceResults.first[1])
    {
        Page_Text(TEXT_YOU_HAVE_WON, 0, COLOUR_GREEN);
        Text_DrawStyled(STYLE_LARGE, TEXT_POINTS, DIALOG_LINES_X, DIALOG_LINES_Y + LINE_HEIGHT,
                        ALIGN_LEFT, 0);
        Page_Number(Event_GetFee(gContext->gameMode), RIGHT_X, 1);
    }
    else
        Page_Text(TEXT_YOU_LOST, 0, COLOUR_RED);
    return 0;
}

/* In place of the Text_DrawStyled of a challenge's settings, tracks and options: the row
 * under the cursor is lit, which the cartridge does not show. */
void Ug_DrawRow(s32 style, u32 text, s32 x, s32 y, s32 align, s32 colour)
{
    if (style == STYLE_LARGE && colour == 0 && y == DIALOG_LINES_Y + LINE_HEIGHT * gDialogRow)
        colour = COLOUR_GREEN;
    Text_DrawStyled(style, text, x, y, align, colour);
}

/* In place of the Picture_DrawWithFlags of the pages that B does not leave: no BACK there. */
void Ug_DrawPicture(struct World *world, s32 picture, s32 x, s32 y)
{
    if (picture != PICTURE_BACK)
        Picture_DrawWithFlags(world, picture, x, y);
}

/* ---- MY INFORMATION, sixteen rows */

enum
{
    INFO_NAME,
    INFO_POINTS,
    INFO_LEVEL,
    INFO_COUNTS,                        /* the heads, then a row a kind of race */
    INFO_COUNTS_LAST = INFO_COUNTS + MODES,
    INFO_PLACES,                        /* the same for the player's place */
    INFO_PLACES_LAST = INFO_PLACES + MODES,
    INFO_LAST_LOSSES,
    INFO_WINS,
    INFO_LOSSES,
    INFO_ROWS
};

/* A right-aligned word. */
static void Info_Word(u32 text, s32 x, s32 row)
{
    Text_DrawStyled(STYLE_SMALL, text, x, DIALOG_LINES_Y + 2 + LINE_HEIGHT * row, ALIGN_RIGHT,
                    COLOUR_GOLD);
}

static void Info_DrawRow(s32 i, s32 row)
{
    s32 mode;

    if (i == INFO_NAME)
        Page_Text((u32)PLAYER_NAME, row, COLOUR_GREEN);
    else if (i == INFO_POINTS)
    {
        Page_Text(TEXT_POINTS, row, 0);
        Page_Number(gContext->points, RIGHT_X, row);
    }
    else if (i == INFO_LEVEL)
    {
        Page_Text(TEXT_LV, row, 0);
        Page_Number(gContext->level, RIGHT_X, row);
    }
    else if (i == INFO_COUNTS)
    {
        Info_Word((u32)UG_TEXT(UG_WON), SECOND_X, row);
        Info_Word((u32)UG_TEXT(UG_LOST), RIGHT_X, row);
    }
    else if (i <= INFO_COUNTS_LAST)
    {
        mode = i - INFO_COUNTS - 1;
        Page_Text(sModeTexts[mode], row, 0);
        Page_Number(gContext->raceCounts[mode][0], SECOND_X, row);
        Page_Number(gContext->raceCounts[mode][1], RIGHT_X, row);
    }
    else if (i == INFO_PLACES)
        Info_Word((u32)UG_TEXT(UG_PLACE), RIGHT_X, row);
    else if (i <= INFO_PLACES_LAST)
    {
        mode = i - INFO_PLACES - 1;
        Page_Text(sModeTexts[mode], row, 0);
        if (mode == MODE_CIRCUIT || gContext->drawKind != 0)
            Page_Number(Draws_FindPlace(DRAW_END, mode) + 1, RIGHT_X, row);
        else
            Info_Word((u32)"-", RIGHT_X, row);
    }
    else if (i == INFO_LAST_LOSSES)
    {
        Page_Text((u32)UG_TEXT(UG_LAST_LOSSES), row, 0);
        Page_Number(gContext->lastPlaceLosses, RIGHT_X - 20, row);
        Info_Word((u32)"/ 6", RIGHT_X, row);
    }
    else if (i == INFO_WINS)
    {
        Page_Text(TEXT_TOTAL_WINS, row, 0);
        Page_Number(Races_CountWins(), RIGHT_X, row);
    }
    else if (i == INFO_LOSSES)
    {
        Page_Text(TEXT_TOTAL_LOSSES, row, 0);
        Page_Number(Races_CountLosses(), RIGHT_X, row);
    }
}

/* In place of StubList_Draw, which is empty. */
s32 Ug_DrawInformation(struct World *world, s32 first, s32 last)
{
    s32 i;

    Page_Begin(world, TEXT_U_MY_INFORMATION);
    for (i = first; i < last; i++)
        Info_DrawRow(i, i - first);
    Page_Arrows(first, last, INFO_ROWS);
    return 0;
}

/* ---- the texts */

/* In place of UndergroundIntro's Text_ResolveString. */
const char *Ug_GetIntro(s32 language, s32 id)
{
    return sUndergroundTexts[UG_INTRO][language];
}

/* In place of RivalMessage_Run's Text_ResolveString, asked once as the dialog opens: what the
 * rival gDialogScratchA says, kept in gMessageText. gDialogScratchB set, he does not race the
 * player, and gDialogListLength still has the kind of race that RivalChoice_Run showed. */
const char *Ug_ChooseMessage(s32 language, s32 id)
{
    s32 row = gDialogListLength;

    if (gDialogScratchB != 0)
        gMessageText = Draws_FindPlace(gDialogScratchA, row) < Draws_FindPlace(DRAW_END, row)
                     ? UG_TOO_FAR : UG_BEATEN;
    else if (gContext->rivalChallenge)
        gMessageText = UG_DARE;
    else
        gMessageText = UG_ACCEPTED + gDialogScratchA % UG_ANSWERS;
    return sUndergroundTexts[gMessageText][language];
}

/* In place of RivalMessage_Draw's: the text chosen. */
const char *Ug_GetMessage(s32 language, s32 id)
{
    return sUndergroundTexts[id][language];
}

/* In place of TextWindow's Text_ResolveString: gMessageText is 0 when the first list is won,
 * 1 when the game ends. */
const char *Ug_GetEnd(s32 language, s32 id)
{
    if (gMessageText == 0)
        return sUndergroundTexts[UG_FOUR_LISTS][language];
    if (gContext->lastPlaceLosses >= LAST_PLACE_LOSSES)
        return sUndergroundTexts[UG_GAME_OVER][language];
    return Text_ResolveString(language, TEXT_UCHALLENGE_COMPLETE);
}

/* In place of RivalChallenge_Run's Text_ResolveString. */
const char *Ug_GetFreeRace(s32 language, s32 id)
{
    return sUndergroundTexts[UG_FREE_RACE][language];
}
