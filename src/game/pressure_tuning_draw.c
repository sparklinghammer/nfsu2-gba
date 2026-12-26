/* rom:0x11BD74..0x11C40C -- Pressure Tuning (SCREEN_PRESSURE_TUNING), another mini-game
 * of numbers (it draws them with FrontEnd_DrawNumber, nitrous_tuning.c): its opening,
 * its results screen, a copy of Engine Tuning's (engine_tuning.c) with its own texts,
 * and its drawing, which pressure_tuning.c's frame calls. Readings by the code. */
#include "global.h"
#include "world.h"
#include "engine_text.h"
#include "front_end.h"
#include "pictures.h"
#include "screens.h"
#include "text.h"
#include "sound.h"
#include "game_state.h"
#include "text_ids.h"
#include "menu_common.h"

extern s32 gUnusedPressureTuningZero;
extern s32 gUnusedPressureTuningValue;

#define TEXT(id)        Text_ResolveString(gLanguage, (id))
#define BLANK           0x1F1F1F1F
#define GEARS           9               /* the highest gear shown, 0 based */
#define NEEDLE_CENTRE   0xE38           /* the needle's middle (pressure_tuning.c's CENTRE) */
#define NEEDLE_LENGTH   57
#define DIAL_X          0x78
#define DIAL_Y          0x5B
#define DIGIT_WIDTH     10
#define PICTURE_DIALS   0x9A            /* + the needle's target: the dial and its green part */
#define PICTURE_PIVOT   0xA4            /* the needle's blue pivot */
#define PICTURE_LAMPS   0xAC            /* + gGearLever: a lamp, red to green, dark then lit */
#define LIT_LAMP        2               /* a lamp's lit picture, after its dark one */

/* Each part of the screen is drawn once on each of the two pages: a bit
 * of 0x03006410 says it is, the page's bit (0 or 1) added to the part's. */
#define DRAWN(bit)      ((gGearPartsPerPage >> (bit)) & 1)
#define MARK_DRAWN(bit) (gGearPartsPerPage |= 1 << (bit))

/* rom:0x11BD74 -- Pressure Tuning opened: the fade in, its numbers set (pressureTuningWait 30,
 * pressureTuningTime 300, pressureTuningTarget 1, gGearPartsPerPage (0x03006410) 0xC00,
 * gUnusedPressureTuningValue (0x03006414) 0x40) and the others cleared; the screen
 * to open next is 11. */
s32 PressureTuning_Open(struct World *world)
{
    gExitCode = 0;
    gScreenFade = FADE_IN;
    gContext->miniGameResumed = 0;
    gContext->pressureTuningNeedle = 0;
    gContext->pressureTuningScore = 0;
    gContext->pressureTuningWait = 30;
    gContext->pressureTuningRound = 0;
    gContext->pressureTuningTime = 300;
    gContext->pressureTuningTarget = 1;
    gContext->pressureTuningStep = PRESSURE_TUNING_WAITING;
    gGearPartsPerPage = GEAR_PART(GEAR_LEVER);
    gUnusedPressureTuningZero = 0;
    gUnusedPressureTuningValue = 0x40;
    gContext->requestedScreen = SCREEN_MINI_GAMES;
    return 1;
}

/* rom:0x11BE08 -- Pressure Tuning's results screen: its hints, its title and
 * three lines, the record (in the career, or from the challenge's list),
 * the score pressureTuningBest; A plays again (Pressure Tuning's opening), B
 * goes back. */
s32 PressureTuningResults_Run(struct World *world)
{
    char digits[12];

    Keys_PickOne();
    if (gContext->rulesStarted == 0)
        gExitCode = 0;
    if (gExitCode != 0)
    {
        if (gScreenFade == 0)
        {
            switch (gContext->pressureTuningStep)
            {
            case PRESSURE_TUNING_MISSED:
                gContext->pressureTuningStep = PRESSURE_TUNING_WAITING;
                FrontEnd_GoBack();
                Sound_PlayEvent(SOUND_CANCEL, 1);
                break;
            case PRESSURE_TUNING_DONE:
                PressureTuning_Open(world);
                Sound_PlayEvent(SOUND_ACCEPT, 1);
                FrontEnd_GoToScreen(SCREEN_PRESSURE_TUNING);
                gContext->pressureTuningStep = PRESSURE_TUNING_WAITING;
                break;
            }
        }
        return 0;
    }
    if (gContext->rulesStarted == 0)
    {
        Pages_CopyImage(gPictureBuffer);
        gContext->rulesStarted = 1;
    }
    FrontEnd_DrawHints(world, gContext->careerRace ? HINT_SELECT : HINTS_MENU);
    Text_DrawStyled(STYLE_LARGE, TEXT_MINIGAME4, 0x78, 8, ALIGN_CENTRE, 0);
    Text_DrawWrapped(0x14, 0x18, TEXT(TEXT_MINI_INST5), 0, 3, 1);
    Text_DrawWrapped(0x14, 0x32, TEXT(TEXT_MINI_INST6), 0, 3, 1);
    Text_DrawWrapped(0x14, 0x58, TEXT(TEXT_MINI_INST7), 0, 3, 1);
    if (gContext->careerRace || gContext->challengeEvent)
    {
        s32 x = Text_Width(&sSmallStyle, TEXT(TEXT_SCORE_TO_BEAT)) + 28;

        Text_DrawStyled(STYLE_SMALL, TEXT_SCORE_TO_BEAT, 0x14, 0x71, ALIGN_LEFT, 0);
        Text_FormatNumber(sPressureTuningRecord[MiniGame_GetRecordRow()], digits);
        Text_DrawStyled(STYLE_SMALL, (u32)digits, x, 0x71, ALIGN_LEFT, 0);
    }
    Text_DrawStyled(STYLE_LARGE, TEXT_HI_SCORE, 0x14, 0x80, ALIGN_LEFT, COLOUR_GOLD);
    Text_FormatNumber(gContext->pressureTuningBest, digits);
    Text_DrawStyled(STYLE_LARGE, (u32)digits, 0x68, 0x80, ALIGN_LEFT, COLOUR_GOLD);
    if (gScreenFade == 0)
    {
        if (gContext->screenStarted == 0)
            gContext->screenStarted = 1;
        if (gKeysPressed & BUTTON_A)
        {
            gExitCode = 1;
            gScreenFade = FADE_OUT;
            gContext->pressureTuningStep = PRESSURE_TUNING_DONE;
        }
        if (gContext->careerRace == 0 && (gKeysPressed & BUTTON_B))
        {
            if (gContext->challengeEvent == 1)
            {
                gContext->challengeEvent = 0;
                gContext->careerRace = 1;
            }
            gContext->pressureTuningStep = PRESSURE_TUNING_WAITING;
            FrontEnd_GoBack();
            Sound_PlayEvent(SOUND_CANCEL, 1);
        }
    }
    return 0;
}

/* The picture of lamp i (sLampPictures counts from 0xA8). */
static inline s32 LampPicture(s32 i)
{
    return sLampPictures[i] + 0xA8;
}

/* A number's digits drawn from (x, y), one picture each (0x30 + the
 * character), ten pixels apart. */
static inline void DrawDigits(struct World *world, s32 x, s32 y, char *digit)
{
    for (; *digit != 0; digit++)
    {
        Picture_DrawWithFlags(world, *digit + PICTURE_DIGITS, x, y);
        x += DIGIT_WIDTH;
    }
}

/* rom:0x11C080 -- Pressure Tuning drawn, each part once on each page: the titles (part
 * 8); the gear and its picture, the dial's labels and the needle (pressureTuningNeedle)
 * as a line from the dial's centre (part 2); the score (pressureTuningScore) centred at
 * 0xB4 (part 4); the three lamps, lit while pressureTuningTime holds more than their
 * seconds (part 6); two blanks (part 12); and the gear lever (gGearLever, 0x03006418),
 * stepped toward up or down by gGearLeverRising (0x03006420) until it rests (part 10,
 * marked drawn when it rests up). */
s32 PressureTuning_Draw(struct World *world)
{
    char digits[12];
    s32 gear = gContext->pressureTuningRound;
    u32 page = gGearPartsPerPage & 1;
    s32 x, y, i;

    if (gear > GEARS)
        gear = GEARS;
    gGearPartsPerPage ^= 1;
    if (!DRAWN(page + GEAR_SCREEN))
    {
        ShownPage_CopyImage(gPictureBuffer);
        MARK_DRAWN(page + GEAR_SCREEN);
        Text_DrawStyled(STYLE_SMALL, TEXT_MINI_SCORE, 0x8C, 0x0A, ALIGN_LEFT, 0);
        Text_DrawStyled(STYLE_LARGE, TEXT_MINI_TIMING, 0x40, 0x69, ALIGN_CENTRE, 0);
        Text_DrawStyled(STYLE_LARGE, TEXT_MINI_TEST, 0xA4, 0x69, ALIGN_CENTRE, 0);
        Text_DrawStyled(STYLE_SMALL, TEXT_MINI_LOW, 0x26, 0x4D, ALIGN_CENTRE, 0);
        Text_DrawStyled(STYLE_SMALL, TEXT_MINI_HIGH, 0xC8, 0x4D, ALIGN_CENTRE, 0);
    }
    if (!DRAWN(page + GEAR_DIAL))
    {
        MARK_DRAWN(page + GEAR_DIAL);
        ShownPage_FillRect(world, 0xC8, 0x68, 0x10, 16, BLANK);
        FrontEnd_DrawNumber(world, gear + 1, 0xD0, 0x68, 1);
        ShownPage_BlitPicture(world, gContext->pressureTuningTarget + PICTURE_DIALS, 0x20, 0x20);
        Text_DrawStyled(STYLE_SMALL, TEXT_MINI_LOW, 0x26, 0x4D, ALIGN_CENTRE, 0);
        Text_DrawStyled(STYLE_SMALL, TEXT_MINI_HIGH, 0xC8, 0x4D, ALIGN_CENTRE, 0);
        x = Math_Sin(gContext->pressureTuningNeedle - NEEDLE_CENTRE) * NEEDLE_LENGTH >> 14;
        y = -(Math_Cos(gContext->pressureTuningNeedle - NEEDLE_CENTRE) * NEEDLE_LENGTH) >> 14;
        BytePage_DrawLine(SHOWN_PAGE, 240, 0x50, x + DIAL_X, y + DIAL_Y, DIAL_X, DIAL_Y);
        Picture_DrawWithFlags(world, PICTURE_PIVOT, 0x70, 0x50);
    }
    if (!DRAWN(page + GEAR_SCORE))
    {
        MARK_DRAWN(page + GEAR_SCORE);
        ShownPage_FillRect(world, 0xB4, 8, 0x2C, 16, BLANK);
        Text_FormatNumber(gContext->pressureTuningScore, digits);
        /* i counts the digits and the ending zero */
        i = 0;
        while (digits[i++] != 0)
            ;
        {
            s32 left = 0xB4 - (i & 1) * 5;

            left -= (i >> 1) * DIGIT_WIDTH;
            DrawDigits(world, left + 0x16, 8, digits);
        }
    }
    if (!DRAWN(page + GEAR_LAMPS))
    {
        MARK_DRAWN(page + GEAR_LAMPS);
        for (i = 0; i <= 2; i++)
        {
            /* matching: x again, now the lamp's lit offset; the cartridge
             * keeps this value in the needle's x register (r6, saved
             * across the sine's call above), which a variable of its own
             * does not get */
            if (gContext->pressureTuningTime / 60 > i)
                x = LIT_LAMP;
            else
                x = 0;
            ShownPage_BlitPicture(world, x + LampPicture(i), (3 - i) * 16 + 8, 0x10);
        }
    }
    if (!DRAWN(page + GEAR_BLANKS))
    {
        MARK_DRAWN(page + GEAR_BLANKS);
        ShownPage_FillRect(world, 0x58, 0x80, 0x40, 16, BLANK);
        ShownPage_FillRect(world, 0x70, 0x68, 0x10, 16, BLANK);
    }
    if (!DRAWN(page + GEAR_LEVER))
    {
        Text_DrawStyled(STYLE_LARGE, sGearLeverTexts[gGearLever >> 1], 0x78, 0x80, ALIGN_CENTRE, 0);
        ShownPage_BlitPicture(world, gGearLever + PICTURE_LAMPS, 0x70, 0x68);
        if (gGearLeverRising)
        {
            if (!(gGearLever & 1))
                gGearLever++;
            else
                MARK_DRAWN(page + GEAR_LEVER);
        }
        else
        {
            if (gGearLever & 1)
                gGearLever--;
            else
                gGearPartsPerPage = (gGearPartsPerPage | 1 << (page + GEAR_LEVER))
                                    & ~GEAR_PART(GEAR_BLANKS);
        }
    }
    return 0;
}
