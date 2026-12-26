/* rom:0x11CA00.. -- Dyno Run (SCREEN_DYNO_RUN), a mini-game of buttons (A, B, L and R lit
 * in eight slots, specs/NFSU2_MODEL_FORMAT.md, "Five sites whose number
 * comes out of data"): its opening and its results screen, the same copy
 * as Engine Tuning's and Pressure Tuning's. Its state is kept in the context where the
 * menu's rows are (struct DynoRunState). Readings by the code. */
#include "global.h"
#include "world.h"
#include "engine_text.h"
#include "career.h"
#include "front_end.h"
#include "pictures.h"
#include "save.h"
#include "screens.h"
#include "text.h"
#include "sound.h"
#include "game_state.h"
#include "text_ids.h"
#include "menu_common.h"

void VBlankIntrWait(void);

#define TEXT(id)        Text_ResolveString(gLanguage, (id))
#define LAMP_BUTTONS    0x303   /* A, B, L and R */
#define EMPTY_SLOT      (-1)
#define S               (gContext->menu.dynoRun)
#define DIGITS          0x30    /* the picture of digit 0 */
#define DIGIT_WIDTH     10
#define LAMP_PICTURE    0xBB    /* + the button, + 4 when bright */
#define PICTURE_GRAPH   0xB4    /* the power's graph, uncovered by the bar */
#define PICTURE_MARK    0xB9    /* the red arrow at the bar's height */
#define TARGET_X        0xC7    /* where a lamp is bright */
#define ELAPSED_MAX     0x3000
#define BAR_MAX         0x7F00
#define BAR_STEP        0x200
#define MESSAGE_TIME    20

/* S.redraw: a bit for the background taken, then three counts of two bits,
 * the pages a part is still to be drawn on. */
#define BACKGROUND_TAKEN    0x01
#define SCORE_PAGE          0x02
#define SCORE_PAGES         0x06
#define MESSAGE_PAGE        0x08
#define MESSAGE_PAGES       0x18
#define BLANK_PAGE          0x20
#define BLANK_PAGES         0x60
#define REDRAW_SCORE        (2 * SCORE_PAGE)
#define REDRAW_MESSAGE      (2 * MESSAGE_PAGE)
#define REDRAW_BLANK        (2 * BLANK_PAGE)

/* The game's sounds, events of Sound_PlayEvent. */
#define SOUND_LAMP_MISSED   1       /* a button pressed for nothing */
#define SOUND_LAMP_GONE     2       /* a lamp left unpressed */
#define SOUND_LAMP_HIT      5

/* rom:0x11CA00 -- Dyno Run opened: the fade in, its numbers set, its
 * eight slots emptied; the screen to open next is 11. */
s32 DynoRun_Open(struct World *world)
{
    s32 i;

    gExitCode = 0;
    gScreenFade = FADE_IN;
    gContext->miniGameResumed = 0;
    gContext->menu.dynoRun.message = 0;
    gContext->menu.dynoRun.redraw = REDRAW_SCORE;
    gContext->menu.dynoRun.bar = 0x5000;
    gContext->menu.dynoRun.lastBar = 0x5000;
    gContext->menu.dynoRun.barTarget = 0x5000;
    gContext->menu.dynoRun.drain = 20;
    gContext->menu.dynoRun.missPenalty = 0x500;
    gContext->menu.dynoRun.state = DYNO_RUN_WAITING;
    gContext->menu.dynoRun.timer = 60;
    gContext->menu.dynoRun.score = 0;
    gContext->menu.dynoRun.elapsed = 0;
    gContext->requestedScreen = SCREEN_MINI_GAMES;
    gContext->menu.dynoRun.lamp = 0;
    for (i = 0; i < 8; i++)
        gContext->menu.dynoRun.slots[i] = EMPTY_SLOT;
    return 1;
}

/* rom:0x11CAC4 -- Dyno Run's results screen: its hints, title and three
 * lines, the record (in the career, or from the challenge's list), the
 * best score; A plays again, B goes back. */
s32 DynoRunResults_Run(struct World *world)
{
    char digits[12];

    Keys_PickOne();
    if (gContext->rulesStarted == 0)
        gExitCode = 0;
    if (gExitCode != 0)
    {
        if (gScreenFade == 0)
        {
            switch (gContext->menu.dynoRun.state)
            {
            case DYNO_RUN_OVER:
                gContext->menu.dynoRun.state = DYNO_RUN_WAITING;
                FrontEnd_GoBack();
                Sound_PlayEvent(SOUND_CANCEL, 1);
                break;
            case DYNO_RUN_AGAIN:
                DynoRun_Open(world);
                Sound_PlayEvent(SOUND_ACCEPT, 1);
                FrontEnd_GoToScreen(SCREEN_DYNO_RUN);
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
    Text_DrawStyled(STYLE_LARGE, TEXT_MINI_DYNO_RUN, 0x78, 8, ALIGN_CENTRE, 0);
    Text_DrawWrapped(0x14, 0x18, TEXT(TEXT_MINI_INST8), 0, 3, 1);
    Text_DrawWrapped(0x14, 0x3F, TEXT(TEXT_MINI_INST9), 0, 3, 1);
    Text_DrawWrapped(0x14, 0x5A, TEXT(TEXT_MINI_INST10), 0, 3, 1);
    if (gContext->careerRace || gContext->challengeEvent)
    {
        s32 x = Text_Width(&sSmallStyle, TEXT(TEXT_SCORE_TO_BEAT)) + 28;

        Text_DrawStyled(STYLE_SMALL, TEXT_SCORE_TO_BEAT, 0x14, 0x73, ALIGN_LEFT, 0);
        Text_FormatNumber(sDynoRunRecord[MiniGame_GetRecordRow()], digits);
        Text_DrawStyled(STYLE_SMALL, (u32)digits, x, 0x73, ALIGN_LEFT, 0);
    }
    Text_DrawStyled(STYLE_LARGE, TEXT_HI_SCORE, 0x14, 0x82, ALIGN_LEFT, COLOUR_GOLD);
    Text_FormatNumber(gContext->menu.dynoRun.best, digits);
    Text_DrawStyled(STYLE_LARGE, (u32)digits, 0x68, 0x82, ALIGN_LEFT, COLOUR_GOLD);
    if (gScreenFade == 0)
    {
        if (gContext->screenStarted == 0)
            gContext->screenStarted = 1;
        if (gKeysPressed & BUTTON_A)
        {
            gExitCode = 1;
            gScreenFade = FADE_OUT;
            gContext->menu.dynoRun.state = DYNO_RUN_AGAIN;
        }
        if (gContext->careerRace == 0 && (gKeysPressed & BUTTON_B))
        {
            if (gContext->challengeEvent == 1)
            {
                gContext->challengeEvent = 0;
                gContext->careerRace = 1;
            }
            gContext->menu.dynoRun.state = DYNO_RUN_WAITING;
            FrontEnd_GoBack();
            Sound_PlayEvent(SOUND_CANCEL, 1);
        }
    }
    return 0;
}

/* rom:0x11CD38 -- Dyno Run drawn: the background taken once, the lamps
 * erased where they were and drawn where they are along their routes
 * (bright within 13 pixels of the target), the bar, the score
 * centred, the message under the lamps until its time runs out, and the
 * "game over" text in state 2. */
s32 DynoRun_Draw(struct World *world)
{
    char digits[12];
    s32 i;

    if (!(S.redraw & BACKGROUND_TAKEN))
    {
        Pages_CopyImage(gPictureBuffer);
        S.redraw |= BACKGROUND_TAKEN;
    }
    if (S.redraw & SCORE_PAGES)
        ShownPage_CopyImageRect(world, gPictureBuffer, 0x58, 4, 0x40, 0x10);
    ShownPage_CopyImageRect(world, gPictureBuffer, 0xE0, (((S.lastBar - 2) >> 8) + 8) & ~1, 0x20,
                            0x20);
    for (i = 0; i <= 7; i++)
    {
        if (S.slots[i] >= 0)
            ShownPage_CopyImageRect(world, gPictureBuffer, S.lastX[i] & ~1, S.lastY[i] + 8, 0x20,
                                    0x10);
    }
    if (!(S.redraw & SCORE_PAGES))
    {
        Picture_DrawClipped(world, PICTURE_GRAPH, 0xC8, 0x10, 0, 0x7F - (S.bar >> 8));
        ShownPage_CopyImageRect(world, gPictureBuffer, 0xC8, (S.bar >> 8) + 0x10, 0x20,
                     0x8F - (S.bar >> 8));
    }
    for (i = 0; i <= 7; i++)
    {
        const u8 *routeX = S.routeX[i];
        const u8 *routeY = S.routeY[i];

        if (S.slots[i] >= 0 && routeX[S.steps[i]] <= 0xDC && routeY[S.steps[i]] <= 0x81)
        {
            s32 bright = ABS(routeX[S.steps[i]] - TARGET_X) <= 13 ? 4 : 0;

            Picture_DrawWithFlags(world, S.slots[i] + LAMP_PICTURE + bright, routeX[S.steps[i]],
                                  routeY[S.steps[i]] + 8);
        }
        S.lastX[i] = S.x[i];
        S.lastY[i] = S.y[i];
        S.x[i] = routeX[S.steps[i]];
        S.y[i] = routeY[S.steps[i]];
    }
    Picture_DrawWithFlags(world, PICTURE_MARK, 0xE0, (S.bar >> 8) + 8);
    if (S.redraw & SCORE_PAGES)
    {
        s32 x;
        char *digit;

        Text_FormatNumber(S.score, digits);
        i = 0;
        while (digits[i++] != 0)
            ;
        x = 0x78 - (i >> 1) * DIGIT_WIDTH - (i & 1) * (DIGIT_WIDTH / 2);
        for (digit = digits; *digit != 0; x += DIGIT_WIDTH, digit++)
            Picture_DrawWithFlags(world, *digit + DIGITS, x, 4);
        S.redraw -= SCORE_PAGE;
    }
    if (S.redraw & BLANK_PAGES)
    {
        ShownPage_CopyImageRect(world, gPictureBuffer, 0x78, 0x70, 0x40, 0x10);
        S.redraw -= BLANK_PAGE;
    }
    if (S.message != 0)
    {
        if (S.redraw & MESSAGE_PAGES)
        {
            ShownPage_CopyImageRect(world, gPictureBuffer, 0x78, 0x70, 0x40, 0x10);
            Text_DrawStyled(STYLE_LARGE, S.message, 0x98, 0x70, ALIGN_CENTRE, S.messageColour);
            S.redraw -= MESSAGE_PAGE;
        }
        if (S.messageTimer-- < 0)
        {
            S.message = 0;
            S.redraw |= REDRAW_BLANK;
        }
    }
    if (S.state == DYNO_RUN_OVER)
        Text_DrawStyled(STYLE_LARGE, TEXT_MINI_GAME_OVER, 0x78, 0x50, ALIGN_CENTRE, 0);
    return 0;
}

/* rom:0x11D0E0 -- a lamp sent along route 1 or 0, showing button
 * `button`: it takes the next slot of eight, if that slot is empty. */
void FrontEnd_SetLamp(s32 route, s32 button)
{
    s32 lamp;

    if (++S.lamp > 7)
        S.lamp = 0;
    lamp = S.lamp;
    if (S.slots[lamp] == EMPTY_SLOT)
    {
        if (route)
        {
            S.routeX[lamp] = sRoute1;
            S.routeY[lamp] = sRoute1Y;
        }
        else
        {
            S.routeX[lamp] = sRoute0;
            S.routeY[lamp] = sRoute0Y;
        }
        S.slots[S.lamp] = button;
        S.steps[S.lamp] = 1;
        S.x[S.lamp] = 10;
        S.y[S.lamp] = 10;
        S.lastX[S.lamp] = 10;
        S.lastY[S.lamp] = 10;
        S.hit[S.lamp] = 0;
    }
}

/* rom:0x11D1DC -- Dyno Run's frame: the screen drawn first; leaving, it
 * saves and goes back as Nitrous Tuning and Pressure Tuning do. Its states (state): 0
 * waits; 1 plays: lamps sent along two routes at random (a second, on the
 * other route, after 0x800 frames), a button pressed while its lamp is
 * within 21 pixels of the target raises the bar (within 13) or lowers it,
 * a button with no lamp lowers it, a lamp leaving unpressed lowers it, and
 * the bar drains each frame; the game ends when the bar is empty; 2 and 3
 * show the part a record wins and keep the best score in best. */
s32 DynoRun_Run(struct World *world)
{
    s32 i;
    const u8 *routeX, *routeY;
    s32 off;
    u32 unmatched = LAMP_BUTTONS;

    VBlankIntrWait();
    if (gContext->miniGameResumed)
    {
        S.redraw = REDRAW_SCORE | REDRAW_MESSAGE | REDRAW_BLANK;
        gContext->miniGameResumed = 0;
    }
    DynoRun_Draw(world);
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
            else if ((u32)(S.state - DYNO_RUN_OVER) <= 1)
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
        return 0;
    }
    if (gScreenFade != 0)
        return 0;
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    if (gKeysPressed & BUTTON_START)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        FrontEnd_GoToScreen(SCREEN_MINI_GAME_PAUSE);
    }
    switch (S.state)
    {
    case DYNO_RUN_WAITING:
        if (S.timer-- < 0)
        {
            S.state = DYNO_RUN_RUNNING;
            S.timer = 10;
        }
        break;
    case DYNO_RUN_RUNNING:
        if (++S.elapsed > ELAPSED_MAX)
            S.elapsed = ELAPSED_MAX;
        S.drain = S.elapsed * 108 / ELAPSED_MAX + 20;
        S.missPenalty = S.elapsed * 3840 / ELAPSED_MAX + 0x500;
        if (S.timer-- < 0)
        {
            S.timer = -(S.elapsed * 60) / ELAPSED_MAX + 100;
            if (Random_Next() & 7)
            {
                s32 route = Random_Next() & 1;
                s32 button = Random_Next() & 3;

                FrontEnd_SetLamp(route, button);
                if (S.elapsed > 0x800 && !(Random_Next() & 3))
                {
                    route ^= 1;
                    button = (button + (1 + Random_Next() % 3)) & 3;
                    FrontEnd_SetLamp(route, button);
                }
            }
        }
        for (i = 0; i < 8; i++)
        {
            if (S.slots[i] >= 0)
            {

                S.steps[i]++;
                routeX = S.routeX[i];
                routeY = S.routeY[i];
                off = ABS(routeX[S.steps[i]] - TARGET_X);
                if (off <= 21 && S.hit[i] == 0 && (gKeysPressed & sLampButtons[S.slots[i]]))
                {
                    unmatched &= ~sLampButtons[S.slots[i]];
                    if (off <= 13)
                    {
                        S.hit[i] = 1;
                        S.steps[i] = routeY[S.steps[i]];
                        S.barTarget += 0x1400;
                        S.routeX[i] = sLampRoute;
                        S.routeY[i] = sLampRouteY;
                        S.score += 1 + (14 - off) / 7;
                        S.redraw |= REDRAW_SCORE;
                        if (S.messageTimer != MESSAGE_TIME)
                        {
                            /* matching: each arm sets its redraw bit; agbcc merges
                             * the two tails */
                            if (off <= 1)
                            {
                                S.message = TEXT_MINI_PERFECT;
                                S.messageColour = 0xA0;
                                S.redraw |= REDRAW_MESSAGE;
                            }
                            else
                            {
                                S.message = TEXT_MINI_GOOD;
                                S.messageColour = 8;
                                S.redraw |= REDRAW_MESSAGE;
                            }
                        }
                        Sound_PlayEvent(SOUND_LAMP_HIT, 1);
                    }
                    else
                    {
                        S.message = TEXT_MINI_MISS;
                        S.redraw |= REDRAW_MESSAGE;
                        S.messageColour = 0xA8;
                        S.barTarget -= 0x100;
                        Sound_PlayEvent(SOUND_LAMP_MISSED, 1);
                    }
                    S.messageTimer = MESSAGE_TIME;
                }
                if (routeX[S.steps[i]] > 0xFE || routeY[S.steps[i]] > 0x87)
                {
                    if (S.hit[i] == 0)
                    {
                        S.barTarget -= S.missPenalty;
                        Sound_PlayEvent(SOUND_LAMP_GONE, 1);
                    }
                    S.slots[i] = EMPTY_SLOT;
                }
            }
        }
        if (gKeysPressed & unmatched)
        {
            S.barTarget -= 0x1400;
            Sound_PlayEvent(SOUND_LAMP_MISSED, 1);
            S.messageTimer = MESSAGE_TIME;
            S.redraw |= REDRAW_MESSAGE;
            S.message = TEXT_MINI_MISS;
            S.messageColour = 0xA8;
        }
        S.barTarget -= S.drain;
        if (S.barTarget < 0)
            S.barTarget = 0;
        if (S.barTarget > BAR_MAX)
            S.barTarget = BAR_MAX;
        S.lastBar = S.bar;
        if (S.bar < S.barTarget)
            S.bar += BAR_STEP;
        if (S.bar > S.barTarget)
            S.bar -= BAR_STEP;
        if (S.bar == 0)
        {
            S.state = DYNO_RUN_OVER;
            S.timer = 120;
        }
        break;
    case DYNO_RUN_OVER:
        /* matching: cases 2 and 3 each keep their own copy; agbcc
         * cross-jumps them into one as the cartridge has it */
        if (S.timer-- < 0)
        {
            MiniGame_AwardPart(S.score, sDynoRunRecord[MiniGame_GetRecordRow()], 0x3B, 0x4E);
            gExitCode = 1;
            gScreenFade = FADE_OUT;
            if (S.score > S.best)
                S.best = S.score;
        }
        break;
    case DYNO_RUN_AGAIN:
        if (S.timer-- < 0)
        {
            MiniGame_AwardPart(S.score, sDynoRunRecord[MiniGame_GetRecordRow()], 0x3B, 0x4E);
            gExitCode = 1;
            gScreenFade = FADE_OUT;
            if (S.score > S.best)
                S.best = S.score;
        }
        break;
    }
    return 0;
}
