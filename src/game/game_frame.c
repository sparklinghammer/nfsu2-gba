/* rom:0x0FC950..0x0FCB0C -- the game's frame, run by the library's loop
 * (the start, Main_Start, hands it over). Readings by the code. */
#include "global.h"
#include "effects.h"
#include "scene.h"
#include "engine_calls.h"
#include "engine_oam.h"
#include "game_state.h"
#include "link.h"
#include "palette.h"
#include "pictures.h"
#include "sound.h"
#include "track.h"
#include "race.h"
#include "link_exchange.h"

extern s32 gLinkState;                      /* the link's state, 0 or less when it is lost */

#define LINK_STEP           15
#define STEP_BASE           0x639C
#define DEFAULT_STEP        0x200
#define STEP_LOWEST         10
#define STEP_HIGHEST        100
#define FADE_STEP           2
#define GRADIENT_COLOURS    0x200
#define COLOURS             0x100
#define FADE_RATE           4

/* rom:0x0FC950 -- one frame of the game. The frame's step is read; in a link game
 * whose link is lost (LinkRace_ExchangeOnce at 0 or less) the sound stops, the
 * race's screen closes and the link's end is handled (returning 1). The step of its
 * own (gFrameRate, 0x03005814) is 15 in a link game, else 0x639C over the frame's
 * step, kept within 10 to 100. Then the main loop's frame (Main_Loop), the effects
 * and the sprites; the screen's fade (gScreenFade, 0x030057DC) moves two steps a
 * frame towards 0, darkening (above 0) or lighting (below 0) the scene picture's
 * colours, the sky gradient and the two palettes; the view's shake (gShakeTime,
 * 0x030059B4) moves one towards 0; then Input_ReadFrame and Screen_NeedsRedraw.
 * Answers 0. */
s32 Game_RunFrame(void)
{
    Timer_Stop(3);
    gFrameStep = Timer_GetCount(3);
    if (gLinkMode == LINK_RACE)
    {
        gLinkState = LinkRace_ExchangeOnce();
        if (gLinkState <= 0)
        {
            Sound_StopAll();
            World_FreeBlocks(&gShownScreen);
            LinkRace_LeaveAgain(gLinkState);
            return 1;
        }
    }
    if (gLinkMode == LINK_RACE)
        gFrameRate = LINK_STEP;
    else
    {
        if (gFrameStep == 0)
            gFrameStep = DEFAULT_STEP;
        gFrameRate = STEP_BASE / gFrameStep;
        if (gFrameRate < STEP_LOWEST)
            gFrameRate = STEP_LOWEST;
        else if (gFrameRate > STEP_HIGHEST)
            gFrameRate = STEP_HIGHEST;
    }
    Timer_Start(3, 3, 0, 0, 0);
    Pages_ChooseDrawPage();
    Main_Loop();
    SpriteList_Flush(&gEffectGroup);
    Oam_Flush();
    gFramePhase++;
    if (gScreenFade != 0)
    {
        const u16 *colours = NULL;

        if (gSceneDescription != NULL)
            colours = (const u16 *)(gShownScreen.store
                                    + gShownScreen.directory[gSceneDescription->picture].offset);
        if (gScreenFade > 0)
        {
            if (colours != NULL)
                Palette_FadeBufferUp(gSkyGradient, colours, 0, GRADIENT_COLOURS, FADE_RATE);
            Palette_FadeRunUp(gPaletteShadow, 0, COLOURS, FADE_RATE);
            ObjPalette_FadeRunUp(gShownScreen.otherPalettes, 0, COLOURS, FADE_RATE);
            gScreenFade -= FADE_STEP;
            if (gScreenFade < 0)
                gScreenFade = 0;
        }
        else
        {
            if (colours != NULL)
                Palette_DarkenBuffer(gSkyGradient, 0, GRADIENT_COLOURS, FADE_RATE);
            Palette_DarkenRun(0, COLOURS, FADE_RATE);
            ObjPalette_DarkenRun(0, COLOURS, FADE_RATE);
            gScreenFade += FADE_STEP;
            if (gScreenFade > 0)
                gScreenFade = 0;
        }
    }
    if (gShakeTime != 0)
    {
        if (gShakeTime > 0)
            gShakeTime--;
        else if (gShakeTime < 0)
            gShakeTime++;
    }
    Input_ReadFrame();
    Screen_NeedsRedraw();
    return 0;
}
