/* rom:0x11B568..0x11BD74 -- Nitrous Tuning (SCREEN_NITROUS_TUNING), a mini-game of
 * numbers: the number drawer it shares with Pressure Tuning (SCREEN_PRESSURE_TUNING), a
 * palette entry of the shadow, its drawing and its opening, a text drawn in lines of 31
 * letters, and the screen's frame. Readings by the code. */
#include "global.h"
#include "world.h"
#include "career.h"
#include "front_end.h"
#include "pictures.h"
#include "save.h"
#include "text.h"
#include "screens.h"
#include "sound.h"
#include "game_state.h"
#include "palette.h"
#include "text_ids.h"

void VBlankIntrWait(void);

#define DIGITS          0x30    /* picture 0x30 + a digit's character */
#define DIGIT_WIDTH     10

/* rom:0x11B568 -- a number drawn digit by digit from (x, y), ten pixels a
 * digit; centred on x when centred is set. */
void FrontEnd_DrawNumber(struct World *world, s32 number, s32 x, s32 y, u8 centred)
{
    char digits[12];
    char *digit;

    Text_FormatNumber(number, digits);
    if (centred)
    {
        s32 n = 0;

        while (digits[n++] != 0)
            ;
        x = x - (n >> 1) * DIGIT_WIDTH - (n & 1) * (DIGIT_WIDTH / 2);
    }
    for (digit = digits; *digit != 0; digit++, x += DIGIT_WIDTH)
        Picture_DrawWithFlags(world, *digit + DIGITS, x, y);
}

/* rom:0x11B5D4 -- an entry of the palette's shadow from three 5-bit
 * values; -1 for an entry past 255. */
s32 PaletteShadow_SetEntry(u16 index, u16 red, u16 green, u16 blue)
{
    if (index > 0xFF)
        return -1;
    gPaletteShadow[index] = green << 5 | red | blue << 10;
    return 0;
}

#define SMALL_DIGITS        0x60    /* the picture of a small 0 */
#define SCREEN_FRAMES       0x7F    /* + nitrousTuningFrame, 8 to 19: the green screen's frames */
#define PICTURE_HEAT_BAR    0x49    /* the bar from green to red */
#define PICTURE_TANK        0x51    /* the bottle */

/* rom:0x11B610 -- Nitrous Tuning drawn: its texts, the numbers nitrousTuningCount and
 * nitrousTuningValue / 16, a two-digit picture of nitrousTuningRound, a picture that
 * turns through 0x87 to 0x92 (nitrousTuningFrame), two bars (nitrousTuningGauge against
 * 1000, and nitrousTuningProgress / 16), and the texts of states 5 and 3 of
 * nitrousTuningStep. */
s32 NitrousTuning_Draw(struct World *world)
{
    u8 unused[12];

    ShownPage_CopyImage(gPictureBuffer);
    Text_DrawStyled(STYLE_LARGE, TEXT_UNITS, 0x10, 9, ALIGN_LEFT, 0);
    Text_DrawStyled(STYLE_LARGE, TEXT_LIMIT, 0x7A, 0x81, ALIGN_LEFT, 0);
    Text_DrawStyled(STYLE_SMALL, TEXT_POWER, 0x28, 0x91, ALIGN_CENTRE, 0);
    Text_DrawStyled(STYLE_SMALL, TEXT_TANK, 0x58, 0x91, ALIGN_CENTRE, 0);
    FrontEnd_DrawNumber(world, gContext->nitrousTuningCount, 0x60, 8, 1);
    FrontEnd_DrawNumber(world, gContext->nitrousTuningValue >> 4, 0xC6, 0x80, 1);
    Picture_DrawWithFlags(world, SMALL_DIGITS, 0x9F, 0x58);
    Picture_DrawWithFlags(world, gContext->nitrousTuningRound + SMALL_DIGITS, 0xA9, 0x58);
    if (++gContext->nitrousTuningFrame > 19)
        gContext->nitrousTuningFrame = 8;
    ShownPage_BlitPicture(world, gContext->nitrousTuningFrame + SCREEN_FRAMES, 0x98, 8);
    gContext->nitrousTuningTicks++;
    {
        s32 level = (1000 - gContext->nitrousTuningGauge) / 67 * 8;

        ShownPage_CopyPictureCut(world, PICTURE_HEAT_BAR, 0x18, level + 0x20, level);
    }
    {
        s32 level = gContext->nitrousTuningProgress >> 4;

        ShownPage_CopyPictureCut(world, PICTURE_TANK, 0x49, level + 0x20, level);
    }
    if (gContext->nitrousTuningStep == NITROUS_TUNING_TANK_EMPTY)
        Text_DrawStyled(STYLE_LARGE, TEXT_TANK_EMPTY, 0x58, 0x50, ALIGN_CENTRE, 0);
    if (gContext->nitrousTuningStep == NITROUS_TUNING_OVER_LIMIT)
        Text_DrawStyled(STYLE_LARGE, TEXT_OVER_LIMIT, 0x58, 0x50, ALIGN_CENTRE, 0);
    return 0;
}

/* rom:0x11B78C -- Nitrous Tuning opened: the fade in, its numbers set
 * (nitrousTuningValue from sNitrousTuningValues (rom:0x78CA1C)'s first word,
 * nitrousTuningWait 30, nitrousTuningGauge 300), the others cleared; the screen to open
 * next is 11. */
s32 NitrousTuning_Open(struct World *world)
{
    gExitCode = 0;
    gScreenFade = FADE_IN;
    gContext->miniGameResumed = 0;
    gState.step = 0;
    gState.unusedAfterStep = 0;
    gState.drawnColumn = 0;
    gState.drawnRow = 0;
    gState.cursorColumn = 0;
    gState.cursorRow = 0;
    gContext->nitrousTuningStep = NITROUS_TUNING_WAITING;
    gContext->nitrousTuningValue = sNitrousTuningValues[0] << 4;
    gContext->nitrousTuningWait = 30;
    gContext->nitrousTuningRound = 0;
    gContext->nitrousTuningGauge = 300;
    gContext->nitrousTuningCount = 0;
    gContext->nitrousTuningFrame = 0;
    gContext->nitrousTuningTicks = 0;
    gContext->nitrousTuningProgress = 0;
    gContext->requestedScreen = SCREEN_MINI_GAMES;
    return 1;
}

/* rom:0x11B828 -- a text drawn in style 0x30 in lines of at most 31
 * characters, 12 pixels apart from (x, y), cut between words (a word too
 * long for a line is cut with a hyphen); only the lines first to last - 1
 * are drawn. Answers the number of lines. */
s32 Text_DrawWrapped(s32 x, s32 y, const char *text, u8 first, u8 last, s32 unused)
{
    char line[128];
    s32 start = 0;
    s32 at = 0;
    s32 length = 0;
    s32 lines = 1;

    while (text[at] != 0)
    {
        s32 next = at;

        while (text[at] != ' ' && text[at] != 0)
            line[length++] = text[at++];
        line[length++] = text[at];
        if (text[at] != 0)
            at++;
        if (length >= 32)
        {
            if (next > start)
            {
                /* the line ends before this word */
                length--;
                if (lines - 1 >= (s8)first && lines - 1 < (s8)last)
                {
                    while (length > 0)
                    {
                        length--;
                        if (line[length] == ' ')
                            break;
                    }
                    line[length] = 0;
                    Text_DrawStyled(STYLE_SMALL, (u32)line, x, y, ALIGN_LEFT, 0);
                    y += 12;
                }
            }
            else
            {
                /* a word longer than a line, cut */
                char *end = &line[32];

                next = start + 32;
                if (text[next] == ' ')
                    next++;
                if (line[length - 1] == ' ' || line[length - 1] == 0)
                    length--;
                if (length > 32)
                    *end++ = '-';
                *end = 0;
                if (lines - 1 >= (s8)first && lines - 1 < (s8)last)
                {
                    Text_DrawStyled(STYLE_SMALL, (u32)line, x, y, ALIGN_LEFT, 0);
                    y += 12;
                }
            }
            at = next;
            length = 0;
            start = at;
            lines++;
        }
    }
    if (lines - 1 >= (s8)first && lines - 1 < (s8)last)
    {
        line[length] = 0;
        Text_DrawStyled(STYLE_SMALL, (u32)line, x, y, ALIGN_LEFT, 0);
    }
    return lines;
}

/* rom:0x11B9B0 -- Nitrous Tuning's frame. Leaving, it saves and goes back (to the
 * career's results, the challenge's list, or SCREEN_MINI_GAMES). Start opens
 * SCREEN_MINI_GAME_PAUSE. Its states (nitrousTuningStep): 0 a count-down, 1 the run
 * (the button nitrousTuningButton, 1 then 2, pressed in turn raises nitrousTuningGauge
 * and counts a point in nitrousTuningCount above 0x311; nitrousTuningValue runs down to
 * state 3), 2 nothing, 3 and 4 the end, 5 a pause between rounds (eight rounds of
 * nitrousTuningRound). The end shows the part a record wins and keeps the best score in
 * nitrousTuningBest. */
s32 NitrousTuning_Run(struct World *world)
{
    bool32 finished = FALSE;

    VBlankIntrWait();
    if (gContext->miniGameResumed)
        gContext->miniGameResumed = 0;
    if (gExitCode != 0)
    {
        if (gScreenFade == 0)
        {
            gContext->miniGameSaving = 1;
            Save_Write();
            gContext->miniGameSaving = 0;
            if (gContext->careerRace)
            {
                Career_ShowResults();
            }
            else if ((u32)(gContext->nitrousTuningStep - NITROUS_TUNING_OVER_LIMIT) <= 1)
            {
                if (gContext->challengeEvent == 1)
                {
                    gContext->challengeEvent = 0;
                    gContext->careerRace = 1;
                    gContext->stackDepth--;
                    FrontEnd_GoBack();
                }
                else
                {
                    Context_ResetStack();
                    FrontEnd_GoToScreenNow(SCREEN_MINI_GAMES);
                }
                gScreenFade = FADE_OUT;
                gContext->changePending = 1;
                Sound_PlayEvent(SOUND_CANCEL, 1);
            }
        }
    }
    else
    {
        NitrousTuning_Draw(world);
        if (gScreenFade == 0)
        {
            if (gContext->screenStarted == 0)
                gContext->screenStarted = 1;
            if (gKeysPressed & BUTTON_START)
            {
                Sound_PlayEvent(SOUND_ACCEPT, 1);
                FrontEnd_GoToScreen(SCREEN_MINI_GAME_PAUSE);
                return 0;
            }
            switch (gContext->nitrousTuningStep)
            {
            case NITROUS_TUNING_WAITING:
                if (gContext->nitrousTuningWait-- < 0)
                {
                    gContext->nitrousTuningStep = NITROUS_TUNING_PUMPING;
                    gContext->nitrousTuningButton = 1;
                }
                break;
            case NITROUS_TUNING_PUMPING:
                gContext->nitrousTuningGauge -= 2;
                if (gKeysPressed & gContext->nitrousTuningButton)
                {
                    gContext->nitrousTuningButton ^= 3;
                    /* matching: the sum grouped so that it is not reassociated */
                    gContext->nitrousTuningGauge = gContext->nitrousTuningGauge
                                                   + (-(gContext->nitrousTuningRound * 3) + 40);
                    if (gContext->nitrousTuningGauge > 0x311)
                    {
                        gContext->nitrousTuningCount++;
                        /* matching: grouped as the cartridge negates, then adds */
                        gContext->nitrousTuningProgress +=
                            (-(gContext->nitrousTuningRound * 3) + 40) / 2;
                        if (gContext->nitrousTuningProgress > 0x6F0)
                        {
                            gContext->nitrousTuningProgress = 0x6F0;
                            gContext->nitrousTuningStep = NITROUS_TUNING_TANK_EMPTY;
                            gContext->nitrousTuningWait = 100;
                        }
                    }
                }
                if (gContext->nitrousTuningGauge < 10)
                    gContext->nitrousTuningGauge = 10;
                if (gContext->nitrousTuningGauge > 1000)
                    gContext->nitrousTuningGauge = 1000;
                gContext->nitrousTuningValue -= 4;
                if (gContext->nitrousTuningValue < 0)
                {
                    gContext->nitrousTuningStep = NITROUS_TUNING_OVER_LIMIT;
                    gContext->nitrousTuningValue = 0;
                    gContext->nitrousTuningWait = 100;
                }
                break;
            case NITROUS_TUNING_TANK_EMPTY:
                gContext->nitrousTuningGauge -= 64;
                if (gContext->nitrousTuningGauge < 300 - gContext->nitrousTuningRound * 25)
                    gContext->nitrousTuningGauge = 300 - gContext->nitrousTuningRound * 25;
                if (gContext->nitrousTuningWait > 0x43)
                    gContext->nitrousTuningValue += 0x30;
                if (--gContext->nitrousTuningWait < 0)
                {
                    gContext->nitrousTuningProgress = 0;
                    gContext->nitrousTuningStep = NITROUS_TUNING_PUMPING;
                    gContext->nitrousTuningGauge = 300 - gContext->nitrousTuningRound * 25;
                    if (++gContext->nitrousTuningRound > 7)
                        gContext->nitrousTuningStep = NITROUS_TUNING_DONE;
                }
                break;
            case NITROUS_TUNING_OVER_LIMIT:
                gContext->nitrousTuningGauge -= 16;
                if (gContext->nitrousTuningGauge < 0)
                    gContext->nitrousTuningGauge = 0;
                if (--gContext->nitrousTuningWait < 0)
                    finished = TRUE;
                break;
            case NITROUS_TUNING_DONE:
                if (--gContext->nitrousTuningWait < 0)
                    finished = TRUE;
                break;
            }
        }
    }
    if (finished)
    {
        MiniGame_AwardPart(gContext->nitrousTuningCount,
                           sNitrousTuningRecord[MiniGame_GetRecordRow()], 0x4A, 0x68);
        gExitCode = 1;
        gScreenFade = FADE_OUT;
        if (gContext->nitrousTuningCount > gContext->nitrousTuningBest)
            gContext->nitrousTuningBest = gContext->nitrousTuningCount;
    }
    return 0;
}
