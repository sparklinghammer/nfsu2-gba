/* rom:0x12591C..0x125CDC -- the PLAYER STATS screen (SCREEN_PLAYER_STATS, from
 * PROFILE): nine statistics (DISTANCE DRIVEN to RIDE STYLE, texts from
 * sStatTexts (0x0878D51C)), the context's stats[] (global.h's STAT_ indices),
 * shown in a window that scrolls from the context's menuScroll (the first) to
 * menuEnd (the end): its frame and its draw. Readings by the code; the texts'
 * names are reports/strings_keyed.json's. */
#include "global.h"
#include "front_end.h"
#include "world.h"
#include "cars.h"
#include "pictures.h"
#include "sound.h"
#include "text.h"
#include "game_state.h"
#include "hud.h"
#include "text_ids.h"
#include "menu_common.h"
#include "screens.h"

s32 PlayerStats_Draw(struct World *world, s8 top, s8 end);

#define STATS               9

/* rom:0x12591C -- PLAYER STATS' frame: B goes back; up and down scroll
 * the window by one row while there is more that way. */
s32 PlayerStats_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    PlayerStats_Draw(world, gContext->menuScroll, gContext->menuEnd);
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
        if (gContext->menuEnd < STATS)
        {
            gContext->menuScroll++;
            gContext->menuEnd++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    return 0;
}

extern const char sKmText[];                /* "KM" */
extern const char sMilesText[];             /* "M", miles */

#define LABEL_X             124
#define UNIT_X              156
#define FIRST_ROW_Y         28
#define VALUE_COLOUR        COLOUR_GOLD
#define MILES_TO_KM         0x1999          /* 1.6 in 12-bit fixed point */

/* The screen's rows. They skip STAT_UNKNOWN_7, so the last two are not their
 * counters' indices. */
enum
{
    STAT_ROW_DISTANCE,
    STAT_ROW_FASTEST,
    STAT_ROW_COLLISIONS,
    STAT_ROW_NITROUS,
    STAT_ROW_RUBBER,
    STAT_ROW_WINS,
    STAT_ROW_LOSSES,
    STAT_ROW_BEST_JUMP,
    STAT_ROW_RIDE_STYLE
};

/* rom:0x1259E4 -- PLAYER STATS drawn: the statistics from top to end, each
 * its label then its value from the context's counters (stats): the
 * distance and the fastest speed in miles or, with gMetricUnits (0x03000050)
 * set, in kilometres; the ride style (Car_GradeParts, kept at +0x770) as a
 * word. */
s32 PlayerStats_Draw(struct World *world, s8 top, s8 end)
{
    char text[52];
    s32 x = 132;
    s32 y = FIRST_ROW_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_PLAYER_STATS);
    for (i = top; i < end; i++)
    {
        s32 value;

        Text_DrawStyled(STYLE_SMALL, sStatTexts[i], LABEL_X, y, ALIGN_RIGHT, 0);
        switch (i)
        {
        case STAT_ROW_DISTANCE:
            value = gContext->stats[STAT_DISTANCE];
            if (gMetricUnits)
                value = (value * MILES_TO_KM) >> 12;
            Text_FormatNumber(value, text);
            strcat(text, sDoubleSpaceText);
            strcat(text, gMetricUnits ? sKmText : sMilesText);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x, y, ALIGN_LEFT, VALUE_COLOUR);
            break;
        case STAT_ROW_FASTEST:
            value = gContext->stats[STAT_FASTEST];
            if (gMetricUnits)
                value = (value * MILES_TO_KM) >> 12;
            Text_FormatNumber(value, text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x, y, ALIGN_LEFT, VALUE_COLOUR);
            Text_DrawStyled(STYLE_SMALL, gMetricUnits ? TEXT_UNITS_KPH : TEXT_UNITS_MPH, UNIT_X, y,
                            ALIGN_LEFT, VALUE_COLOUR);
            break;
        case STAT_ROW_COLLISIONS:
            Text_FormatNumber(gContext->stats[STAT_COLLISIONS], text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x, y, ALIGN_LEFT, VALUE_COLOUR);
            break;
        case STAT_ROW_NITROUS:
            Text_FormatNumber(gContext->stats[STAT_NITROUS], text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x, y, ALIGN_LEFT, VALUE_COLOUR);
            break;
        case STAT_ROW_RUBBER:
            Text_FormatNumber(gContext->stats[STAT_RUBBER], text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x, y, ALIGN_LEFT, VALUE_COLOUR);
            break;
        case STAT_ROW_WINS:
            Text_FormatNumber(gContext->stats[STAT_WINS], text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x, y, ALIGN_LEFT, VALUE_COLOUR);
            break;
        case STAT_ROW_LOSSES:
            Text_FormatNumber(gContext->stats[STAT_LOSSES], text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x, y, ALIGN_LEFT, VALUE_COLOUR);
            break;
        case STAT_ROW_BEST_JUMP:
            Text_FormatNumber(gContext->stats[STAT_BEST_JUMP], text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x, y, ALIGN_LEFT, VALUE_COLOUR);
            break;
        case STAT_ROW_RIDE_STYLE:
        {
            s32 style = gContext->stats[STAT_RIDE_STYLE] = Car_GradeParts();

            if (style == 0)
                Text_DrawStyled(STYLE_SMALL, TEXT_UNIMPRESSIVE, x, y, ALIGN_LEFT, VALUE_COLOUR);
            else if (style == 1)
                Text_DrawStyled(STYLE_SMALL, TEXT_DECENT, x, y, ALIGN_LEFT, VALUE_COLOUR);
            else if (style == 2)
                Text_DrawStyled(STYLE_SMALL, TEXT_SWEET, x, y, ALIGN_LEFT, VALUE_COLOUR);
            else if (style == 3)
                Text_DrawStyled(STYLE_SMALL, TEXT_IMPRESSIVE, x, y, ALIGN_LEFT, VALUE_COLOUR);
            else if (style == 4)
                Text_DrawStyled(STYLE_SMALL, TEXT_OUTSTANDING, x, y, ALIGN_LEFT, VALUE_COLOUR);
            break;
        }
        }
        y += LIST_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINT_BACK);
    return 0;
}
