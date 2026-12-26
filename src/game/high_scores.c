/* rom:0x125CDC..0x1262F0 -- the HIGH SCORES screen (SCREEN_HIGH_SCORES, from PROFILE):
 * a long page of records, shown in a window that scrolls from the context's
 * menuScroll (the first line) to menuEnd (the end) as far as the last line of
 * sHighScoreSections (0x0878D958)'s table. Its frame, then its draw. Readings
 * by the code; the draw's history is in docs/NFSU2_DECOMPILATION.md (batches
 * 158 to 490). */
#include "global.h"
#include "front_end.h"
#include "world.h"
#include "text.h"
#include "pictures.h"
#include "sound.h"
#include "game_state.h"
#include "race_data.h"
#include "screens.h"
#include "text_ids.h"
#include "menu_common.h"

/* The page's eight sections, each by its first and its last line; the
 * last section's last line is the page's (0x72). Not const: the draw
 * reads a line of it again after a call (0x08125F60). */
extern s32 sHighScoreSections[8][2];

s32 HighScores_Draw(struct World *world, s8 top, s8 end);

#define SECTIONS            8

/* rom:0x125CDC -- HIGH SCORES' frame: B goes back; up and down scroll the
 * window by one line while there is more that way. */
s32 HighScores_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    HighScores_Draw(world, gContext->menuScroll, gContext->menuEnd);
    if (gKeysPressed & BUTTON_B)
    {
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    if (gKeysPressed & BUTTON_UP)
    {
        if (gContext->menuScroll != 0)
        {
            gContext->menuScroll--;
            gContext->menuEnd--;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        if (gContext->menuEnd <= sHighScoreSections[SECTIONS - 1][1])
        {
            gContext->menuScroll++;
            gContext->menuEnd++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    return 0;
}

/* rom:0x125DAC -- HIGH SCORES drawn: the lines from the window's top to
 * its end, by the section the table puts each in. MINI GAMES and the four
 * mini-games' best scores; DRAG TRACKS and their times (sTrackMenus[2],
 * the second records); OTHER TRACK with a time and a score under DRIFT
 * and SCORES (sTrackMenus[0]); then DRAG EVENTS, DRIFT EVENTS (scores)
 * and CIRCUIT LEVEL 1 to 3, the career's events by mode with their
 * records. A heading's line is the one before its section. Then the two
 * scrolling arrows. */
s32 HighScores_Draw(struct World *world, s8 top, s8 end)
{
    char text[52];
    s32 x = 16;
    s32 y = 28;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_HIGH_SCORES);
    for (i = top; i < end; i++)
    {
        /* matching: a section and its two columns are variables. From
         * the sixth section on the cartridge shifts the columns, a 0
         * it never reads again (0x081260F8, 0x081260FA) and a 1
         * (0x08126122, 0x08126124), and adds a last line's address as
         * (column * 4 + 40) + table (0x08126126 to 0x0812612A): the
         * order two variable subscripts give, the section's part
         * folded to a constant. The zero the cartridge loads here
         * (0x08125DEE) and stores as the mini-games name's last
         * argument (0x08125E40) is the section's */
        s32 first = 0;
        s32 last = 1;
        s32 section = 0;

        if (i == 0)
        {
            Text_DrawStyled(STYLE_SMALL, TEXT_MINIGAMES, 158, y, ALIGN_RIGHT, COLOUR_RED);
            Text_DrawStyled(STYLE_SMALL, TEXT_SCORES, 166, y, ALIGN_LEFT, COLOUR_RED);
        }
        else if (i <= sHighScoreSections[section][last])
        {
            /* matching: the section's first line read on its own, before
             * the names' table is addressed (0x08125E30, 0x08125E32);
             * the index stays out of r4 (0x08125E34) */
            s32 start = sHighScoreSections[section][first];

            Text_DrawStyled(STYLE_SMALL, sMiniGameRows[i - start], 158, y, ALIGN_RIGHT, 0);
            if (i == 1)
                Text_FormatNumber(gContext->engineTuningBest, text);
            else if (i == 2)
                Text_FormatNumber(gContext->nitrousTuningBest, text);
            else if (i == 3)
                Text_FormatNumber(gContext->menu.dynoRun.best, text);
            else if (i == 4)
                Text_FormatNumber(gContext->pressureTuningBest, text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, 166, y, ALIGN_LEFT, COLOUR_GOLD);
        }
        else
        {
            s32 colour = 8;

            if (section++, i < sHighScoreSections[section][first])
            {
                if (i + 1 == sHighScoreSections[section][first])
                {
                    Text_DrawStyled(STYLE_SMALL, TEXT_DRAG_TRACKS, 140, y, ALIGN_RIGHT, COLOUR_RED);
                    Text_DrawStyled(STYLE_SMALL, TEXT_TIMES, 148, y, ALIGN_LEFT, COLOUR_RED);
                }
            }
            else if (i <= sHighScoreSections[section][last])
            {
                /* matching: the row is a variable of each branch's own
                 * block. One variable for the whole function is one
                 * register for all of them: the sections' first lines
                 * then follow it into r4 and push the table out of it
                 * (the cartridge keeps them in r1, 0x08125ED0, and the
                 * table in r4, 0x08125E28) */
                s32 row = i - sHighScoreSections[section][first];

                Text_DrawStyled(STYLE_SMALL, sTrackMenus[2].tracks[row].name, 140, y, ALIGN_RIGHT,
                                0);
                Time_FormatMinutes(text, gRecords[RECORDS_SECOND + row]);
                Text_DrawStyled(STYLE_SMALL, (u32)text, 148, y, ALIGN_LEFT, colour);
            }
            else if (section++, i < sHighScoreSections[section][first])
            {
                if (i + 2 == sHighScoreSections[section][first])
                    Text_DrawStyled(STYLE_SMALL, TEXT_DRIFT, 234, y, ALIGN_RIGHT, COLOUR_RED);
                if (i + 1 == sHighScoreSections[section][first])
                {
                    Text_DrawStyled(STYLE_SMALL, TEXT_OTHER_TRACKS, 140, y, ALIGN_RIGHT,
                                    COLOUR_RED);
                    Text_DrawStyled(STYLE_SMALL, TEXT_TIMES, 148, y, ALIGN_LEFT, COLOUR_RED);
                    Text_DrawStyled(STYLE_SMALL, TEXT_SCORES, 234, y, ALIGN_RIGHT, COLOUR_RED);
                }
            }
            else if (i <= sHighScoreSections[section][last])
            {
                s32 row = i - sHighScoreSections[section][first];

                Text_DrawStyled(STYLE_SMALL, sTrackMenus[0].tracks[row].name, 140, y, ALIGN_RIGHT,
                                0);
                Time_FormatMinutes(text, gRecords[RECORDS_SECOND + 4 + row]);
                Text_DrawStyled(STYLE_SMALL, (u32)text, 148, y, ALIGN_LEFT, colour);
                Text_FormatNumber(gRecords[RECORDS_FIRST + row], text);
                Text_DrawStyled(STYLE_SMALL, (u32)text, 234, y, ALIGN_RIGHT, colour);
            }
            else
            {
                s32 shadow = 0;
                s32 heading = 24;

                if (section++, i < sHighScoreSections[section][first])
                {
                    if (i + 1 == sHighScoreSections[section][first])
                    {
                        /* matching: this heading's first draw and the two
                           events' row indexes in a do-while (0), the shape of
                           a statement macro; cse then no longer knows that
                           the events' zero is in r8 and writes their literal
                           zeros as the cartridge does (movs at 0x0812603E,
                           0x0812605A, 0x08126076, 0x081260A8, 0x081260CA,
                           0x081260E8) */
                        do {
                            Text_DrawStyled(STYLE_SMALL, TEXT_DRAG_EVENTS, 140, y, ALIGN_RIGHT,
                                            heading);
                        } while (0);
                        Text_DrawStyled(STYLE_SMALL, TEXT_TIMES, 148, y, ALIGN_LEFT, heading);
                    }
                }
                else if (i <= sHighScoreSections[section][last])
                {
                    s32 row;

                    do {
                        row = i - sHighScoreSections[section][first];
                    } while (0);
                    Text_DrawStyled(STYLE_SMALL, sCareerEventLists[0].tracks[row].name, 140, y,
                                    ALIGN_RIGHT, 0);
                    Time_FormatMinutes(text, gRecords[RECORDS_EVENTS + row]);
                    Text_DrawStyled(STYLE_SMALL, (u32)text, 148, y, ALIGN_LEFT, colour);
                }
                else if (section++, i < sHighScoreSections[section][first])
                {
                    if (i + 1 == sHighScoreSections[section][first])
                    {
                        do {
                            Text_DrawStyled(STYLE_SMALL, TEXT_DRIFT_EVENTS, 140, y, ALIGN_RIGHT,
                                            heading);
                        } while (0);
                        Text_DrawStyled(STYLE_SMALL, TEXT_SCORES, 148, y, ALIGN_LEFT, heading);
                    }
                }
                else if (i <= sHighScoreSections[section][last])
                {
                    s32 row;

                    do {
                        row = i - sHighScoreSections[section][first];
                    } while (0);
                    Text_DrawStyled(STYLE_SMALL, sCareerEventLists[1].tracks[row].name, 140, y,
                                    ALIGN_RIGHT, 0);
                    Text_FormatNumber(gRecords[RECORDS_EVENTS + 15 + row], text);
                    Text_DrawStyled(STYLE_SMALL, (u32)text, 148, y, ALIGN_LEFT, colour);
                }
                else if (section++, i < sHighScoreSections[section][first])
                {
                    if (i + 1 == sHighScoreSections[section][first])
                    {
                        Text_DrawStyled(STYLE_SMALL, TEXT_CIRCUIT_LEVEL1, 140, y, ALIGN_RIGHT,
                                        heading);
                        Text_DrawStyled(STYLE_SMALL, TEXT_TIMES, 148, y, shadow, heading);
                    }
                }
                else if (i <= sHighScoreSections[section][last])
                {
                    s32 row = i - sHighScoreSections[section][first];

                    Text_DrawStyled(STYLE_SMALL, sCareerEventLists[2].tracks[row].name, 140, y,
                                    ALIGN_RIGHT, shadow);
                    Time_FormatMinutes(text, gRecords[RECORDS_EVENTS + 30 + row]);
                    Text_DrawStyled(STYLE_SMALL, (u32)text, 148, y, shadow, colour);
                }
                else if (section++, i < sHighScoreSections[section][first])
                {
                    if (i + 1 == sHighScoreSections[section][first])
                    {
                        Text_DrawStyled(STYLE_SMALL, TEXT_CIRCUIT_LEVEL2, 140, y, ALIGN_RIGHT,
                                        heading);
                        Text_DrawStyled(STYLE_SMALL, TEXT_TIMES, 148, y, shadow, heading);
                    }
                }
                else if (i <= sHighScoreSections[section][last])
                {
                    s32 row = i - sHighScoreSections[section][first];

                    Text_DrawStyled(STYLE_SMALL, sCareerEventLists[3].tracks[row].name, 140, y,
                                    ALIGN_RIGHT, shadow);
                    Time_FormatMinutes(text, gRecords[RECORDS_EVENTS + 45 + row]);
                    Text_DrawStyled(STYLE_SMALL, (u32)text, 148, y, shadow, COLOUR_GOLD);
                }
                else if (section++, i < sHighScoreSections[section][first])
                {
                    if (i + 1 == sHighScoreSections[section][first])
                    {
                        Text_DrawStyled(STYLE_SMALL, TEXT_CIRCUIT_LEVEL3, 140, y, ALIGN_RIGHT,
                                        heading);
                        Text_DrawStyled(STYLE_SMALL, TEXT_TIMES, 148, y, shadow, heading);
                    }
                }
                else if (i <= sHighScoreSections[section][last])
                {
                    s32 row = i - sHighScoreSections[section][first];

                    Text_DrawStyled(STYLE_SMALL, sCareerEventLists[4].tracks[row].name, 140, y,
                                    ALIGN_RIGHT, shadow);
                    Time_FormatMinutes(text, gRecords[RECORDS_EVENTS + 65 + row]);
                    Text_DrawStyled(STYLE_SMALL, (u32)text, 148, y, shadow, COLOUR_GOLD);
                }
                else
                {
                    /* matching: a dead store; its block on this path is
                       where the compiler puts the next line's i + 1, as
                       the cartridge does (the adds at 0x0812624C, which
                       the last test's bgt at 0x08126206 jumps to); with
                       no block there the sum is made before the test */
                    section++;
                }
            }
        }
        y += 12;
    }
    if (top > 0)
        FrontEnd_DrawUpArrow(world, x - 16, 28, 1, TRUE);
    else
        FrontEnd_DrawUpArrow(world, x - 16, 28, 1, FALSE);
    if (end <= sHighScoreSections[SECTIONS - 1][1])
        FrontEnd_DrawDownArrow(world, x - 16, 118, 1, TRUE);
    else
        FrontEnd_DrawDownArrow(world, x - 16, 118, 1, FALSE);
    FrontEnd_DrawHints(world, HINT_BACK);
    return 0;
}
