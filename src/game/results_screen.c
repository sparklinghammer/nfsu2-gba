/* rom:0x10A3FC..0x10A8F8 -- the results screen opened, the results
 * sorted, a time written as text, and the screen's menu drawn.
 *
 * Results_Open is the results' opener (specs/NFSU2_MODEL_FORMAT.md, 8dw):
 * background 20 under bank 6, the results sorted (Results_SortColumn) and copied
 * (race_results.c), the first record before the race kept in the context's
 * firstRecordBefore, the records compared unless the race phase is 8 to 10, the mode's
 * picture, and a save with the context's miniGameSaving set around it. Results_SwapRows
 * swaps two rows of the copy, column by column, for the sort,
 * Results_SortColumn: a plain exchange sort on one column (0x04 or 0x20 the
 * second time, 0x02 the first, 0x08 the points, 0x40 the order; 0x10 the points
 * largest first, else the first time), the largest or the smallest first: as
 * every pair (i, j) is tried both ways, a swap when row j is the smaller leaves
 * the largest first. Time_FormatResults
 * writes a time in hundredths as "mm:ss:hh" (with ' and " in French), its
 * leading zeros and separators dropped. ResultsMenu_Draw draws the screen's
 * menu: two lines from the table at sMenuRowTexts (0x0878D50C), string 0x152,
 * and string 0xD3 in a career event; the line under the cursor (gResultsCursor,
 * 0x030061C8, set by Results_Open to the second line after a won career event)
 * blinks with the frame counter. Readings by the code. */
#include "global.h"
#include "world.h"
#include "race_data.h"
#include "link.h"
#include "pictures.h"
#include "race.h"
#include "save.h"
#include "text.h"
#include "engine_calls.h"
#include "front_end.h"
#include "game_state.h"
#include "screens.h"
#include "text_ids.h"

#define TIME_DIGITS         8
#define RESULTS_X              48
#define MENU_TOP            24
#define MENU_LINE           12
#define TEXT_PLAIN          8
#define TEXT_LIT            0

/* rom:0x10A3FC -- the results' opener: the results screen on background 20,
 * the results sorted and copied, the records, the mode's picture, and a
 * save with the context's miniGameSaving set around it. */
bool32 Results_Open(struct World *world)
{
    Background_Open(world, 20, 6, 9);
    Results_SortColumn(SORT_ORDER, FALSE);
    Results_CopyCars(world);
    if (gContext->careerRace == 0)
        gContext->firstRecordBefore = gRecords[gContext->eventIndex];
    if ((u8)(gContext->racePhase - 8) > 2)
        Results_CheckRecords();
    if (gContext->careerRace && gContext->raceWon)
        gResultsCursor = RESULTS_LINE_NEW_EVENT;
    else
        gResultsCursor = RESULTS_LINE_RESTART;
    gState.step = 0;
    gState.unusedAfterStep = 0;
    Results_DrawModePicture(world);
    switch (gRaceMode)
    {
    case MODE_CIRCUIT:
    case MODE_SPRINT:
    case MODE_DRAG:
    case MODE_DRIFT:
        break;
    case MODE_LINK_CIRCUIT:
    case MODE_LINK_SPRINT:
    case MODE_LINK_DRAG:
        LinkRace_ResultsHook();
        break;
    }
    gResultsFirstFrame = TRUE;
    gContext->miniGameSaving = TRUE;
    Save_Write();
    gContext->miniGameSaving = FALSE;
    return TRUE;
}

/* rom:0x10A4F0 -- two cars' rows of the copy swapped. */
void Results_SwapRows(s32 a, s32 b)
{
    s32 kept;

    kept = gResultsCopy.second[a];
    gResultsCopy.second[a] = gResultsCopy.second[b];
    gResultsCopy.second[b] = kept;
    kept = gResultsCopy.drivenCars[a];
    gResultsCopy.drivenCars[a] = gResultsCopy.drivenCars[b];
    gResultsCopy.drivenCars[b] = kept;
    kept = gResultsCopy.cars[a];
    gResultsCopy.cars[a] = gResultsCopy.cars[b];
    gResultsCopy.cars[b] = kept;
    kept = gResultsCopy.points[a];
    gResultsCopy.points[a] = gResultsCopy.points[b];
    gResultsCopy.points[b] = kept;
    kept = gResultsCopy.first[a];
    gResultsCopy.first[a] = gResultsCopy.first[b];
    gResultsCopy.first[b] = kept;
    kept = gResultsCopy.order[a];
    gResultsCopy.order[a] = gResultsCopy.order[b];
    gResultsCopy.order[b] = kept;
}

/* rom:0x10A568 -- the copy's rows sorted on one column: the largest first
 * when largestFirst is set, the smallest first otherwise (measured on mGBA by
 * scripts/probe_race_camera.py, copy_steps). */
void Results_SortColumn(s32 column, s32 largestFirst)
{
    s32 i;
    s32 j;

    Results_SeparatePlaces();
    for (i = 0; i < gOpponentCount + 1; i++)
    {
        for (j = 0; j < gOpponentCount + 1; j++)
        {
            if (largestFirst)
            {
                if (column == SORT_SECOND || column == SORT_SECOND_TOO)
                {
                    if (gResultsCopy.second[j] < gResultsCopy.second[i])
                        Results_SwapRows(j, i);
                }
                else if (column == SORT_FIRST)
                {
                    if (gResultsCopy.first[j] < gResultsCopy.first[i])
                        Results_SwapRows(j, i);
                }
                else if (column == SORT_POINTS || column == SORT_MIXED)
                {
                    if (gResultsCopy.points[j] < gResultsCopy.points[i])
                        Results_SwapRows(j, i);
                }
                else if (column == SORT_ORDER)
                {
                    if (gResultsCopy.order[j] < gResultsCopy.order[i])
                        Results_SwapRows(j, i);
                }
            }
            else
            {
                if (column == SORT_SECOND || column == SORT_SECOND_TOO)
                {
                    if (gResultsCopy.second[j] > gResultsCopy.second[i])
                        Results_SwapRows(j, i);
                }
                else if (column == SORT_FIRST || column == SORT_MIXED)
                {
                    if (gResultsCopy.first[j] > gResultsCopy.first[i])
                        Results_SwapRows(j, i);
                }
                else if (column == SORT_POINTS)
                {
                    if (gResultsCopy.points[j] > gResultsCopy.points[i])
                        Results_SwapRows(j, i);
                }
                else if (column == SORT_ORDER)
                {
                    if (gResultsCopy.order[j] > gResultsCopy.order[i])
                        Results_SwapRows(j, i);
                }
            }
        }
    }
}

/* rom:0x10A6F4 -- a time in hundredths of a second, its sign dropped and
 * held under an hour, written as "mm:ss:hh"; the leading zeros and
 * separators are then taken off ("0" for no time at all). */
void Time_FormatResults(u8 *text, s32 time)
{
    s32 hundredths;
    s32 seconds;
    u8 *digit;
    s32 i;
    s32 j;

    if (time < 0)
        time = -time;
    if (time > LONGEST_TIME)
        time = LONGEST_TIME;
    time = DIVIDE(time, 100);
    hundredths = gDivisionRemainder;
    time = DIVIDE(time, 60);
    seconds = gDivisionRemainder;
    text[0] = DIVIDE(time, 10) + '0';
    text[1] = gDivisionRemainder + '0';
    if (gLanguage == LANGUAGE_FRENCH)
        text[2] = '\'';
    else
        text[2] = ':';
    text[3] = DIVIDE(seconds, 10) + '0';
    text[4] = gDivisionRemainder + '0';
    if (gLanguage == LANGUAGE_FRENCH)
        text[5] = '"';
    else
        text[5] = ':';
    text[6] = DIVIDE(hundredths, 10) + '0';
    text[7] = gDivisionRemainder + '0';
    text[8] = '\0';
    for (i = 0, digit = text; i < TIME_DIGITS; digit++, i++)
    {
        if (*digit != '0' && i != 2 && i != 5)
        {
            for (j = 0; i <= TIME_DIGITS; digit++, i++, j++)
                text[j] = *digit;
            break;
        }
    }
    if (i == TIME_DIGITS)
    {
        text[0] = '0';
        text[1] = '\0';
    }
}

/* The cursor's colour: lit five frames in eight. */
static inline s32 BlinkColour(void)
{
    return MENU_BLINK_LIT() ? TEXT_LIT : TEXT_PLAIN;
}

/* A line's colour: it blinks under the cursor. */
#define LINE_COLOUR(line)                                               \
    (gResultsCursor == (line) ? (MENU_BLINK_LIT() ? TEXT_LIT : TEXT_PLAIN) : TEXT_PLAIN)

/* rom:0x10A808 -- the results screen's menu, the cursor's line blinking. */
void ResultsMenu_Draw(struct World *world)
{
    s32 x = RESULTS_X;
    s32 y = MENU_TOP;
    s32 i;

    for (i = 0; i < 2; i++)
    {
        s32 colour;

        if (i == gResultsCursor)
            colour = BlinkColour();
        else
            colour = TEXT_PLAIN;
        Text_DrawStyled(STYLE_SMALL, sMenuRowTexts[i], x, y, ALIGN_LEFT, colour);
        y += MENU_LINE;
    }
    /* matching: the last two lines test the blink in place; through
       BlinkColour, as the first two do, they compile to other code */
    Text_DrawStyled(STYLE_SMALL, TEXT_QUIT, x, y, ALIGN_LEFT,
                    LINE_COLOUR(RESULTS_LINE_QUIT));
    y += MENU_LINE;
    if (gContext->careerRace)
        Text_DrawStyled(STYLE_SMALL, TEXT_GARAGE, x, y, ALIGN_LEFT,
                        LINE_COLOUR(RESULTS_LINE_GARAGE));
}
