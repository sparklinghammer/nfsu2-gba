/* rom:0x11A628..0x11AB28 -- Engine Tuning (SCREEN_ENGINE_TUNING), the mini-game of two curves
 * (specs/NFSU2_MODEL_FORMAT.md, "Five sites whose number comes out of data"):
 * its opening and its drawing. Two profiles of 400 heights, a byte each
 * (sRedProfileHeights (rom:0x78C389) and sBlueProfileHeights (rom:0x78C519)),
 * scroll from right to left; each piece is a slope picture chosen by the
 * difference of two neighbouring heights, nine in red and nine in blue. The
 * drawing, EngineTuning_Draw (0x0811A78C), matched in the
 * four-hundred-and-twenty-seventh batch. Readings by the code. */
#include "global.h"
#include "world.h"
#include "car_data.h"
#include "pictures.h"
#include "screens.h"
#include "sound.h"
#include "text.h"
#include "cars.h"
#include "game_state.h"
#include "race.h"
#include "text_ids.h"

extern u8 gUnusedCurveBytes[8];

#define PROFILE_LENGTH  400
#define PIECES          9
#define PIECE_WIDTH     32
#define FLAT            4       /* the slope of two equal heights */
#define STEEPEST        8
#define RED_SLOPES      0x6B
#define RED_FILL        0x6C
#define BLUE_SLOPES     0x75
#define GAP_TWO         0x7E    /* a 32-pixel piece of the space between the curves */
#define GAP_ONE         0x7D
#define DIGITS          0x30    /* picture 0x30 + a digit's character */
#define PICTURE_HEAT    0x4A    /* four pixels of the overheat gauge, and its end */
#define PICTURE_NITROUS 0x52    /* the four signs on the screen */
#define PICTURE_FUEL    0x53
#define PICTURE_UPSHIFT 0x54    /* the yellow arrow */
#define PICTURE_LEVER   0x55
#define PICTURE_LAMP    0x95    /* the red lamp */
#define HEAT_X          0x61
#define HEAT_Y          0x95

/* rom:0x11A628 -- Engine Tuning opened: the fade in, its counters cleared, the
 * player's car's engine sound started and set from gMiniGameRevs
 * (0x030063F0), which is then 1000; the screen to open next is 11. */
s32 EngineTuning_Open(struct World *world)
{
    s32 i;

    gExitCode = 0;
    gScreenFade = FADE_IN;
    gContext->engineTuningOpening = 1;
    gContext->miniGameResumed = 0;
    gState.step = 0;
    gState.unusedAfterStep = 0;
    gState.drawnColumn = 0;
    gState.drawnRow = 0;
    gState.cursorColumn = 0;
    gState.cursorRow = 0;
    gContext->engineTuningStageWait = 80;
    gContext->engineTuningPalette = 0;
    gContext->engineTuningDamage = 0;
    gContext->engineTuningDamageTarget = 0;
    gContext->engineTuningScore = 0;
    gContext->engineTuningHitFlash = 0;
    gContext->engineTuningStretchBanner = 0;
    gContext->engineTuningScrollSpeed = 0;
    gContext->engineTuningScroll = 0x5000;
    gContext->engineTuningSpeed = 0x100;
    gContext->engineTuningDistance = 0;
    gContext->requestedScreen = SCREEN_MINI_GAMES;
    for (i = 0; i < 8; i++)
        gUnusedCurveBytes[i] |= 0xFF;
    gEngineTuningFrames = 0;
    gContext->engineSound = sCarModels[gPlayerCars[gPlayerIndex]].engineSound;
    Sound_PlayEvent(gContext->engineSound, 1);
    Sound_SetEffectRate(gContext->engineSound, gMiniGameRevs * 600 / 8000 + 480);
    gMiniGameRevs = 1000;
    gContext->requestedScreen = SCREEN_MINI_GAMES;
    return 1;
}

/* A number drawn digit by digit, ten pixels a digit, centred on centre:
 * FrontEnd_DrawNumber's text (src/game/nitrous_tuning.c, 0x0811B568)
 * without its centred test, the centre a parameter that is not written
 * to. EngineTuning_Draw draws its score through it, inlined. What shows it
 * on the cartridge: the call to Text_FormatNumber takes the array's
 * address afresh (add r1, sp, #20 at 0x0811AA66) while the count and
 * the walk read the copy gcse made at the function's start (sp+56,
 * stored at 0x0811A7A8). The same lines written in EngineTuning_Draw
 * itself make the call read that copy too (ldr r1, [sp, #56]); a centre
 * written to, as FrontEnd_DrawNumber's x is, gets a register of its own
 * before the call (movs r5, #120). */
static inline void Number_DrawCentred(struct World *world, s32 number, s32 centre, s32 y)
{
    char digits[12];
    char *digit;
    s32 x;
    s32 n = 0;

    Text_FormatNumber(number, digits);
    while (digits[n++] != 0)
        ;
    x = centre - (n >> 1) * 10 - (n & 1) * 5;
    for (digit = digits; *digit != 0; digit++, x += 10)
        Picture_DrawWithFlags(world, *digit + DIGITS, x, y);
}

/* rom:0x11A78C -- Engine Tuning drawn: on its first frame the background and a line of
 * text (0x136), and the bar of engineTuningDamage; then nine pieces of each curve from
 * the place engineTuningDistance (in 1/8192ths of a height step), the space between
 * them filled, the frame's pictures, the number engineTuningScore centred at the top,
 * two pictures while engineTuningStretchBanner counts down, and the last one when
 * engineTuningStage is 2.
 *
 * It was an attempt from the hundred-and-sixty-sixth batch to the
 * four-hundred-and-twenty-seventh. What the cartridge's code asked for, each said where
 * it is written: the score drawn by an inline helper, the red and blue heights before
 * the piece as two variables, each curve's scroll added in one statement, the gap's
 * rows counted before the fill's height, and the first frame's bar counted by i. */
s32 EngineTuning_Draw(struct World *world)
{
    u8 unused[12];      /* matching: the frame is 64 bytes (sub sp, #64 at
                           0x0811A796) and no instruction reads or writes
                           sp+8 to sp+19; the score's array, the inline
                           helper's, is at sp+20 */
    s32 left;
    s32 red;
    s32 blue;
    s32 place;
    s32 i;
    s32 row;
    s32 rows;

    if (gContext->engineTuningOpening)
    {
        gContext->engineTuningOpening = 0;
        Pages_CopyImage(gPictureBuffer);
        Text_DrawLine(STYLE_LARGE, TEXT_OVERHEAT, 10, 0x91, ALIGN_LEFT, 0);
        /* counted by i: the cartridge counts in r7 (0x0811A7CC), the
           register the pieces' loop gives i */
        for (i = 0; i < gContext->engineTuningDamage >> 8; i += 4)
            Pages_Blit2Picture(world, PICTURE_HEAT, i + HEAT_X, HEAT_Y);
    }

    place = gContext->engineTuningDistance / 8192;
    left = -((gContext->engineTuningDistance >> 8) & 31) & ~3;
    red = sRedProfileHeights[place];
    blue = sBlueProfileHeights[place];
    for (i = 0; i < PIECES; i++)
    {
        /* two variables for the heights before the piece: the red one is
           kept in r2 (0x0811A860), the blue one in r1 (0x0811A904) */
        s32 pieceX, blueBefore, redBefore, slope;
        s32 top, bottom, gap, y, fillY;

        if (++place >= PROFILE_LENGTH)
            place -= PROFILE_LENGTH;
        pieceX = left;
        redBefore = red;
        left += PIECE_WIDTH;

        red = sRedProfileHeights[place];
        slope = red - redBefore + FLAT;
        if (slope < 0)
            slope = 0;
        if (slope > STEEPEST)
            slope = STEEPEST;
        if (slope == FLAT)
        {
            top = red << 4;
            bottom = (red + 1) << 4;
        }
        else if (slope > FLAT)
        {
            top = redBefore << 4;
            bottom = red << 4;
        }
        else
        {
            top = red << 4;
            bottom = redBefore << 4;
        }
        slope = sRedSlopePictures[slope];
        /* each curve's scroll in one statement: with fewer uses, top,
           bottom and y come after the gap and i in global.c's order, which
           gives the cartridge's gap r6, i r7, bottom r8 and y r9; top's
           sum is made in r1 first (0x0811A8C6) */
        top += 0x50 - (gContext->engineTuningScroll >> 8);
        Picture_Draw(world, RED_SLOPES, pieceX, top & 15, 0, 0x80 - top);
        Picture_Draw(world, slope + RED_SLOPES, pieceX, top, 0, 0);

        blueBefore = blue;
        blue = sBlueProfileHeights[place];
        slope = blue - blueBefore + FLAT;
        if (slope < 0)
            slope = 0;
        if (slope > STEEPEST)
            slope = STEEPEST;
        if (slope == FLAT)
        {
            y = (blueBefore + 1) << 4;
            top = blueBefore << 4;
        }
        else if (slope <= FLAT)
        {
            y = blueBefore << 4;
            top = blue << 4;
        }
        else
        {
            y = blue << 4;
            top = blueBefore << 4;
        }
        slope = sBlueSlopePictures[slope];
        gap = 10 - ((y - bottom) >> 4);
        bottom += 0x50 - (gContext->engineTuningScroll >> 8);
        y += (gContext->engineTuningScroll >> 8) - 0x50;
        /* the rows counted before the fill's height: the cartridge
           shifts the gap (0x0811A980) before it stores the fill's height
           at sp+52 (0x0811A982) */
        rows = gap >> 1;
        fillY = top - 0x50;
        for (row = 0; row < rows; row++)
        {
            Picture_Draw(world, GAP_TWO, pieceX, bottom, 0, 0);
            bottom += 32;
        }
        if (gap & 1)
            Picture_Draw(world, GAP_ONE, pieceX, bottom, 0, 0);
        Picture_Draw(world, slope + BLUE_SLOPES, pieceX, 160 - y, 0, 0);
        /* the fill's top made in top's register (adds r4, r2, r0 at
           0x0811A9EC) */
        top = fillY + (gContext->engineTuningScroll >> 8);
        Picture_Draw(world, RED_FILL, pieceX, 160 - top, 0, 0);
    }

    Picture_DrawWithFlags(world, PICTURE_LAMP, 0x5D, 0x4C);
    Picture_DrawWithFlags(world, PICTURE_NITROUS, 0xD8, 0x7D);
    Picture_DrawWithFlags(world, PICTURE_FUEL, 8, 0x14);
    Picture_DrawWithFlags(world, PICTURE_HEAT, (gContext->engineTuningDamage >> 8) + HEAT_X,
                          HEAT_Y);
    ShownPage_FillRect(world, 0x58, 0, 0x40, 16, 0x09090909);
    Number_DrawCentred(world, gContext->engineTuningScore >> 8, 120, 0);
    if (gContext->engineTuningStretchBanner != 0)
    {
        gContext->engineTuningStretchBanner--;
        Picture_DrawWithFlags(world, PICTURE_LEVER, 0x70, 0x64);
        Picture_DrawWithFlags(world, PICTURE_UPSHIFT, 0x70, 0x74);
    }
    if (gContext->engineTuningStage == ENGINE_TUNING_OVER)
        Text_DrawStyled(STYLE_LARGE, TEXT_ENGINE_BLOWN, 0x78, 0x50, ALIGN_CENTRE, 0);
    return 0;
}
