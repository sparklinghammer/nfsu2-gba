/* rom:0x10A8F8..0x10B39C -- the results screen's summary, its two tables
 * of times (one row a racing car, with its place, its driver's name and
 * its time) and the drift's score.
 *
 * Results_DrawSummary draws the summary under the mode's name (its own comment
 * says what it shows). Results_DrawFinishTable draws the race's outcome: TEXT_FAILED,
 * TEXT_TIMED_OUT or TEXT_DISQUALIFIED for the three ways to lose,
 * TEXT_KNOCKED_OUT for a player out of a lap knock-out, and otherwise the
 * FINISH / NAME / TIME table sorted by the first time. Results_DrawTable draws
 * the table sorted by the second time, Results_DrawDriftScore the drift's
 * score and the score to beat. The string names are the
 * cartridge's own keys (scripts/extract_strings.py). Readings by the
 * code; the pages are worked out by scripts/results_page_model.py and compared with mGBA.
 *
 * In French a time is mm'ss": the drawers write the last " at text[5], over the text's
 * terminating zero, so the text goes on with what the stack held (a zero in every page
 * read, so nothing shows). */
#include "global.h"
#include "world.h"
#include "race_data.h"
#include "hud.h"
#include "race.h"
#include "text.h"
#include "career.h"
#include "link_exchange.h"
#include "save.h"
#include "screens.h"
#include "text_ids.h"
#include "menu_common.h"

extern const char *const sOpponentNames[];      /* the rivals' names, one a car but the player's */

#define ROW_HEIGHT      24
#define TABLE_TOP       46
#define ROW_Y(i)        (TABLE_TOP + (i) * ROW_HEIGHT)

/* The finish table: style 0x30, from (48, 76), a line every 12 pixels. */
#define FINISH_LEFT     48
#define FINISH_TOP      76
#define FINISH_LINE     12
#define MESSAGE_X       120         /* a message alone, centred */

/* The summary: style 0x30, labels right-aligned at x 134, values from
 * x 138, from y 24, a line every 12 pixels. */
#define SUMMARY_LABELS  134
#define SUMMARY_TOP     24
#define SUMMARY_LINE    12

/* TRUE in a knock-out race. */
static inline bool32 IsKnockout(void)
{
    return gRaceMode == MODE_LAP_KNOCKOUT;
}

/* The player's row (resultsCar) once the rows are sorted by the first time;
 * row 0 when it is not found. */
static inline s32 PlayerRow(void)
{
    s32 i;

    Results_SortColumn(SORT_FIRST, FALSE);
    for (i = 0; i < 4; i++)
        if (gResultsCopy.cars[i] == gContext->resultsCar)
            return i;
    return 0;
}

/* rom:0x10A8F8 -- the results screen's summary, under the mode's name (TEXT_EVENT): the
 * player's position, time and fastest lap (not for a drag, Race_IsDrag), N/A where
 * there is none. After a link race (linkResults, set by the main loop) the
 * link's results are sorted by their order, the player has lost when they quit
 * (RACE_QUIT), when the car that ended the race was theirs in a race lost by one or
 * someone else's otherwise, and the summary ends with TEXT_QUIT, TEXT_DISQUALIFIED,
 * TEXT_YOU_HAVE_WON or TEXT_YOU_LOST. Otherwise the player's row once sorted by the
 * first time gives the position; a drift, a lost race and a player knocked out of a lap
 * knock-out show N/A. */
void Results_DrawSummary(struct World *world, s32 modeName)
{
    char text[52];
    s32 x;
    s32 y;
    s32 row;
    bool32 lost;
    u8 finished;

    lost = FALSE;
    y = SUMMARY_TOP;
    x = SUMMARY_LABELS;
    if (gContext->linkResults != 0)
    {
        Results_SortColumn(SORT_ORDER, FALSE);
        if (gContext->racePhase == RACE_QUIT)
            lost = TRUE;
        else if (gContext->racePhase >= RACE_FAILED && gContext->racePhase <= RACE_DISQUALIFIED)
        {
            if (gEndingCar == gContext->resultsCar)
                lost = TRUE;
        }
        else if (gEndingCar != gContext->resultsCar)
            lost = TRUE;
        Text_DrawStyled(STYLE_SMALL, TEXT_EVENT, x, y, ALIGN_RIGHT, 0);
        Text_DrawStyled(STYLE_SMALL, (u32)modeName, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
        y += SUMMARY_LINE;
        Text_DrawStyled(STYLE_SMALL, TEXT_POSITION, x, y, ALIGN_RIGHT, 0);
        if (!lost && gContext->racePhase != RACE_DISQUALIFIED)
        {
            CareerText_FormatNumber(1, text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
        }
        else
            Text_DrawStyled(STYLE_SMALL, TEXT_NA, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
        y += SUMMARY_LINE;
        Text_DrawStyled(STYLE_SMALL, TEXT_TIME2, x, y, ALIGN_RIGHT, 0);
        if (!lost)
        {
            if (Race_IsLapKnockOut())
                Time_FormatMinutes(
                    text, Time_ToHundredths(gContext->knockOutFinish[gContext->resultsCar]));
            else
                Time_FormatMinutes(text, gResultsCopy.first[gContext->resultsCar]);
            if (gLanguage == LANGUAGE_FRENCH)
            {
                text[2] = '\'';
                text[5] = '"';
            }
            Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
        }
        else
            Text_DrawStyled(STYLE_SMALL, TEXT_NA, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
        y += SUMMARY_LINE;
        if (!Race_IsDrag())
        {
            Text_DrawStyled(STYLE_SMALL, TEXT_FASTEST_LAP_TIME, x, y, ALIGN_RIGHT, 0);
            if (!lost && gContext->racePhase != 10)
            {
                Time_FormatMinutes(text, gResultsCopy.second[gContext->resultsCar]);
                if (gLanguage == LANGUAGE_FRENCH)
                {
                    text[2] = '\'';
                    text[5] = '"';
                }
                Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
            }
            else
                Text_DrawStyled(STYLE_SMALL, TEXT_NA, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
            y += SUMMARY_LINE;
        }
        y += 24;
        if (gContext->racePhase == RACE_QUIT)
            Text_DrawStyled(STYLE_SMALL, TEXT_QUIT, 120, y, ALIGN_CENTRE, 0);
        else if (gContext->racePhase == RACE_DISQUALIFIED)
            Text_DrawStyled(STYLE_SMALL, TEXT_DISQUALIFIED, 120, y, ALIGN_CENTRE, 0);
        else if (!lost)
            Text_DrawStyled(STYLE_SMALL, TEXT_YOU_HAVE_WON, 120, y, ALIGN_CENTRE, 0);
        else
            Text_DrawStyled(STYLE_SMALL, TEXT_YOU_LOST, 120, y, ALIGN_CENTRE, 0);
    }
    else
    {
        if (gContext->racePhase >= RACE_FAILED && gContext->racePhase <= RACE_DISQUALIFIED)
            finished = FALSE;
        else
            finished = TRUE;
        row = PlayerRow();
        Text_DrawStyled(STYLE_SMALL, TEXT_EVENT, x, y, ALIGN_RIGHT, 0);
        Text_DrawStyled(STYLE_SMALL, (u32)modeName, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
        y += SUMMARY_LINE;
        Text_DrawStyled(STYLE_SMALL, TEXT_POSITION, x, y, ALIGN_RIGHT, 0);
        CareerText_FormatNumber(row + 1, text);
        if (gRaceMode == MODE_DRIFT || !finished)
            Text_DrawStyled(STYLE_SMALL, TEXT_NA, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
        else
            Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
        y += SUMMARY_LINE;
        Text_DrawStyled(STYLE_SMALL, TEXT_TIME2, x, y, ALIGN_RIGHT, 0);
        if (Race_IsLapKnockOut())
            Time_FormatMinutes(text,
                               Time_ToHundredths(gContext->knockOutFinish[gContext->resultsCar]));
        else
            Time_FormatMinutes(text, gResultsCopy.first[row]);
        if (gLanguage == LANGUAGE_FRENCH)
        {
            text[2] = '\'';
            text[5] = '"';
        }
        if (gRaceMode == MODE_DRIFT || !finished || (gRaceMode == MODE_LAP_KNOCKOUT
                                                     && PlayerRow() != 0))
            Text_DrawStyled(STYLE_SMALL, TEXT_NA, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
        else
            Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
        y += SUMMARY_LINE;
        if (!Race_IsDrag())
        {
            Text_DrawStyled(STYLE_SMALL, TEXT_FASTEST_LAP_TIME, x, y, ALIGN_RIGHT, 0);
            Time_FormatMinutes(text, gResultsCopy.second[row]);
            if (gLanguage == LANGUAGE_FRENCH)
            {
                text[2] = '\'';
                text[5] = '"';
            }
            if (gRaceMode == MODE_DRIFT || !finished || (gRaceMode == MODE_LAP_KNOCKOUT
                                                         && PlayerRow() != 0))
                Text_DrawStyled(STYLE_SMALL, TEXT_NA, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
            else
                Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, y, ALIGN_LEFT, COLOUR_GOLD);
            /* matching: dead, as after the other branch's fastest lap.
             * The cartridge computes this line's y + 12 before the N/A
             * test of the time and draws the label from it: gcse.c gives
             * the label that register, and cse.c keeps it only when the
             * register is used later than y, which this second sum is
             * (flow.c then deletes it). */
            y += SUMMARY_LINE;
        }
    }
}

/* rom:0x10AE7C -- the finish table, drawn unless the race was a link race
 * (linkResults); both arguments are unused. A failed,
 * timed-out or disqualified race shows its word alone,
 * as does a player knocked out of a lap knock-out. Otherwise: FINISH, NAME
 * and TIME at x 48, 92 and 180, then a row a car sorted by its first time
 * with its place, its driver's name in style 8 and its time (for the
 * first row of a lap knock-out, Race_IsLapKnockOut, the player's own count of
 * frames turned into a time), and N/A for every car behind the winner of
 * a lap knock-out. */
void Results_DrawFinishTable(struct World *world, s32 picture)
{
    char text[52];
    s32 i;
    s32 x;
    s32 y;
    bool32 knockout;

    if (gContext->linkResults != 0)
        return;
    y = FINISH_TOP;
    x = FINISH_LEFT;
    knockout = IsKnockout();
    if (gContext->racePhase == RACE_FAILED)
        Text_DrawStyled(STYLE_SMALL, TEXT_FAILED, MESSAGE_X, FINISH_TOP, ALIGN_CENTRE, COLOUR_RED);
    else if (gContext->racePhase == RACE_TIMED_OUT)
        Text_DrawStyled(STYLE_SMALL, TEXT_TIMED_OUT, MESSAGE_X, FINISH_TOP, ALIGN_CENTRE,
                        COLOUR_RED);
    else if (gContext->racePhase == RACE_DISQUALIFIED)
        Text_DrawStyled(STYLE_SMALL, TEXT_DISQUALIFIED, MESSAGE_X, FINISH_TOP, ALIGN_CENTRE,
                        COLOUR_RED);
    else
    {
        if (PlayerRow() != 0 && knockout)
        {
            Text_DrawStyled(STYLE_SMALL, TEXT_KNOCKED_OUT, MESSAGE_X, y, ALIGN_CENTRE, COLOUR_RED);
            return;
        }
        Results_SortColumn(SORT_FIRST, FALSE);
        Text_DrawStyled(STYLE_SMALL, TEXT_FINISH, x, y, ALIGN_LEFT, 0);
        Text_DrawStyled(STYLE_SMALL, TEXT_NAME, x + 44, y, ALIGN_LEFT, 0);
        Text_DrawStyled(STYLE_SMALL, TEXT_TIME, x + 132, y, ALIGN_LEFT, 0);
        y += FINISH_LINE;
        for (i = 0; i < gOpponentCount + 1; i++)
        {
            CareerText_FormatNumber(i + 1, text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x, y, ALIGN_LEFT, 0);
            if (gContext->linkResults != 0)
            {
                if (gResultsCopy.cars[i] == gContext->resultsCar)
                    Text_DrawLine(STYLE_LARGE, (u32)gPlayerNames[gResultsCopy.cars[i]], x + 44,
                                  y, ALIGN_LEFT, COLOUR_GOLD);
                else
                    Text_DrawLine(STYLE_LARGE, (u32)gPlayerNames[gResultsCopy.cars[i]], x + 44,
                                  y, ALIGN_LEFT, 0);
            }
            else if (gResultsCopy.cars[i] == 0)
                Text_DrawLine(STYLE_SMALL, (u32)gProfileName, x + 44, y, ALIGN_LEFT, COLOUR_GOLD);
            else
                Text_DrawLine(STYLE_SMALL,
                              (u32)sOpponentNames[gResultsCopy.cars[i] - 1], x + 44, y,
                              ALIGN_LEFT, COLOUR_GOLD);
            if (Race_IsLapKnockOut() && i == 0)
                Time_FormatMinutes(
                    text, Time_ToHundredths(gContext->knockOutFinish[gContext->resultsCar]));
            else
                Time_FormatMinutes(text, gResultsCopy.first[i]);
            if (gLanguage == LANGUAGE_FRENCH)
            {
                text[2] = '\'';
                text[5] = '"';
            }
            if (knockout && i != 0)
                Text_DrawStyled(STYLE_SMALL, TEXT_NA, x + 132, y, ALIGN_LEFT, COLOUR_GOLD);
            else
                Text_DrawStyled(STYLE_SMALL, (u32)text, x + 132, y, ALIGN_LEFT, COLOUR_GOLD);
            y += FINISH_LINE;
        }
    }
}

/* rom:0x10B124 -- the table: a row a racing car from y 46, its place at x
 * 44, its name at 54 (the link's players' names after a link race, the
 * player's in style 8; the player's name, or
 * Underground_GetCounts's when DIALOG_EVENTS opens next, for car 0; a rival's otherwise,
 * from the context's names in the same case), and its time at 192
 * right-aligned, with ' and " in French. */
void Results_DrawTable(void)
{
    char text[16];
    s32 i;

    Results_SortColumn(SORT_SECOND, FALSE);
    for (i = 0; i < gOpponentCount + 1; i++)
    {
        text[0] = '1' + i;
        text[1] = 0;
        Text_DrawLine(STYLE_LARGE, (u32)text, 44, ROW_Y(i) - 1, ALIGN_LEFT, 0);
        if (gContext->linkResults != 0)
        {
            if (gResultsCopy.cars[i] == gContext->resultsCar)
                Text_DrawLine(STYLE_LARGE, (u32)gPlayerNames[gResultsCopy.cars[i]], 54,
                              ROW_Y(i), ALIGN_LEFT, COLOUR_GOLD);
            else
                Text_DrawLine(STYLE_LARGE, (u32)gPlayerNames[gResultsCopy.cars[i]], 54,
                              ROW_Y(i), ALIGN_LEFT, 0);
        }
        else if (gResultsCopy.cars[i] == 0)
        {
            if (gDialogToOpen == DIALOG_EVENTS)
                Text_DrawLine(STYLE_LARGE, (u32)Underground_GetCounts(), 54, ROW_Y(i), ALIGN_LEFT,
                              COLOUR_GOLD);
            else
                Text_DrawLine(STYLE_LARGE, (u32)gProfileName, 54, ROW_Y(i), ALIGN_LEFT,
                              COLOUR_GOLD);
        }
        else if (gDialogToOpen == DIALOG_EVENTS)
            Text_DrawLine(STYLE_LARGE, (u32)gContext->raceNames[gResultsCopy.cars[i] - 1], 54,
                          ROW_Y(i), ALIGN_LEFT, 0);
        else
            Text_DrawLine(STYLE_LARGE, (u32)sOpponentNames[gResultsCopy.cars[i] - 1], 54,
                          ROW_Y(i), ALIGN_LEFT, 0);
        Time_FormatMinutes(text, gResultsCopy.second[i]);
        if (gLanguage == LANGUAGE_FRENCH)
        {
            text[2] = '\'';
            text[5] = '"';
        }
        Text_DrawLine(STYLE_LARGE, (u32)text, 192, ROW_Y(i), ALIGN_RIGHT, COLOUR_GOLD);
    }
}

/* The record the drift's score is compared with: the event's fixed record
 * when the fixed records are picked (careerRace), the first record before the
 * race otherwise (firstRecordBefore, kept by Results_Open). */
static inline s32 ScoreToBeat(void)
{
    if (gContext->careerRace)
        return sFixedRecords[gContext->eventIndex];
    return gContext->firstRecordBefore;
}

/* rom:0x10B2C0 -- the drift's results beside its table: TEXT_TIMED_OUT or
 * TEXT_EVENT_FAILED for RACE_TIMED_OUT and RACE_DISQUALIFIED, otherwise the score of the
 * race just run and the score to beat, labels ending at x 134 and values
 * from x 138. */
void Results_DrawDriftScore(struct World *world)
{
    char text[52];
    s32 x;

    if (gContext->racePhase == RACE_TIMED_OUT)
        Text_DrawStyled(STYLE_SMALL, TEXT_TIMED_OUT, MESSAGE_X, FINISH_TOP, ALIGN_CENTRE,
                        COLOUR_RED);
    else if (gContext->racePhase == RACE_DISQUALIFIED)
        Text_DrawStyled(STYLE_SMALL, TEXT_EVENT_FAILED, MESSAGE_X, FINISH_TOP, ALIGN_CENTRE,
                        COLOUR_RED);
    else
    {
        x = 134;
        Text_DrawStyled(STYLE_SMALL, TEXT_MINI_SCORE, x, 84, ALIGN_RIGHT, 0);
        CareerText_FormatNumber(gRaceScore, text);
        Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, 84, ALIGN_LEFT, COLOUR_GOLD);
        Text_DrawStyled(STYLE_SMALL, TEXT_SCORE_TO_BEAT, x, 96, ALIGN_RIGHT, 0);
        Text_FormatNumber(ScoreToBeat(), text);
        Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, 96, ALIGN_LEFT, COLOUR_GOLD);
    }
}
