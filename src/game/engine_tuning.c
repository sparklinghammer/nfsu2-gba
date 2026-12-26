/* rom:0x11AB28..0x11B568 -- the mini-games' screens: Engine Tuning's
 * palette, a mini-game's results screen, the part a new record wins, and
 * Engine Tuning's frame (EngineTuning_Run).
 * Readings by the code. */
#include "global.h"
#include "message_box.h"
#include "world.h"
#include "engine_text.h"
#include "career.h"
#include "front_end.h"
#include "palette.h"
#include "pictures.h"
#include "save.h"
#include "screens.h"
#include "sound.h"
#include "text.h"
#include "game_state.h"
#include "text_ids.h"
#include "menu_common.h"

void VBlankIntrWait(void);

#define TEXT(id)        Text_ResolveString(gLanguage, (id))
#define PALETTE_ROW     (24 * 3)        /* one palette of sEngineTuningPalettes */
#define SOUND_HIT       2
#define SOUND_END       4
#define ENGINE_TOP      8000
#define ENGINE_IDLE     1000
#define PROFILE_LENGTH  400
#define FLAT            4
#define STEEPEST        8
#define FLASH_FRAMES    60
#define STRETCHES       10

/* rom:0x11AB28 -- Engine Tuning's palette: entries 128 to 135 and 144 to 159 from
 * the row engineTuningPalette of sEngineTuningPalettes (rom:0x78C6A9), its eight-bit colours
 * brought to the five bits of the hardware. The division by 8 is the
 * cartridge's: a shift written >> 3 gives a longer loop to the first loop
 * pass, which then puts the shifted entry's start after the colour pointer's.
 * Nothing calls it: the ten rows are never shown. */
void EngineTuning_SetPalette(void)
{
    s32 colour = gContext->engineTuningPalette * PALETTE_ROW;
    s32 i;

    for (i = 0; i < 8; i++)
    {
        Palette_WriteEntry(i + 0x80, sEngineTuningPalettes[colour + 2] / 8,
                           sEngineTuningPalettes[colour + 1] / 8,
                           sEngineTuningPalettes[colour] / 8);
        colour += 3;
    }
    for (i = 0; i < 16; i++)
    {
        Palette_WriteEntry(i + 0x90, sEngineTuningPalettes[colour + 2] / 8,
                           sEngineTuningPalettes[colour + 1] / 8,
                           sEngineTuningPalettes[colour] / 8);
        colour += 3;
    }
}

/* rom:0x11ABA0 -- a mini-game's results screen: its title and two lines,
 * the record (in the career, or from the challenge's list), the score
 * engineTuningBest; A plays again, B goes back. */
s32 MiniGameResults_Run(struct World *world)
{
    char digits[12];

    Keys_PickOne();
    if (gContext->rulesStarted == 0)
        gExitCode = 0;
    if (gExitCode != 0)
    {
        if (gScreenFade == 0)
        {
            switch (gContext->engineTuningStage)
            {
            case ENGINE_TUNING_OVER:
                gContext->engineTuningStage = ENGINE_TUNING_COUNTDOWN;
                FrontEnd_GoBack();
                Sound_PlayEvent(SOUND_CANCEL, 1);
                break;
            case ENGINE_TUNING_AGAIN:
                EngineTuning_Open(world);
                Sound_PlayEvent(SOUND_ACCEPT, 1);
                FrontEnd_GoToScreen(SCREEN_ENGINE_TUNING);
                gContext->engineTuningStage = ENGINE_TUNING_COUNTDOWN;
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
    Text_DrawStyled(STYLE_LARGE, TEXT_ENGINE_TUNING, 0x78, 8, ALIGN_CENTRE, 0);
    Text_DrawWrapped(0x14, 0x1E, TEXT(TEXT_MINI_INST3), 0, 3, 1);
    Text_DrawWrapped(0x14, 0x40, TEXT(TEXT_MINI_INST4), 0, 3, 1);
    if (gContext->careerRace || gContext->challengeEvent)
    {
        s32 x = Text_Width(&sSmallStyle, TEXT(TEXT_SCORE_TO_BEAT)) + 28;

        Text_DrawStyled(STYLE_SMALL, TEXT_SCORE_TO_BEAT, 0x14, 0x62, ALIGN_LEFT, 0);
        Text_FormatNumber(sMiniGameTargetScores[MiniGame_GetRecordRow()], digits);
        Text_DrawStyled(STYLE_SMALL, (u32)digits, x, 0x62, ALIGN_LEFT, 0);
    }
    Text_DrawStyled(STYLE_LARGE, TEXT_HI_SCORE, 0x14, 0x7E, ALIGN_LEFT, COLOUR_GOLD);
    Text_FormatNumber(gContext->engineTuningBest, digits);
    Text_DrawStyled(STYLE_LARGE, (u32)digits, 0x68, 0x7E, ALIGN_LEFT, COLOUR_GOLD);
    FrontEnd_DrawHints(world, gContext->careerRace ? HINT_SELECT : HINTS_MENU);
    if (gScreenFade == 0)
    {
        if (gContext->screenStarted == 0)
            gContext->screenStarted = 1;
        if (gKeysPressed & BUTTON_A)
        {
            gExitCode = 1;
            gScreenFade = FADE_OUT;
            gContext->engineTuningStage = ENGINE_TUNING_AGAIN;
        }
        if (gContext->careerRace == 0 && (gKeysPressed & BUTTON_B))
        {
            if (gContext->challengeEvent == 1)
            {
                gContext->challengeEvent = 0;
                gContext->careerRace = 1;
            }
            gContext->engineTuningStage = ENGINE_TUNING_COUNTDOWN;
            FrontEnd_GoBack();
            Sound_PlayEvent(SOUND_CANCEL, 1);
        }
    }
    return 0;
}

/* rom:0x11ADF8 -- a score above the record, in the career or from the
 * challenge's list, wins the mini-game's part: its name shown, the
 * mini-game marked as played, which puts the part on sale (Shop_BuyPart).
 * Compared with mGBA (scripts/minigame_model.py). */
void MiniGame_AwardPart(s32 score, s32 record, s32 fill, s32 colour)
{
    if (score > record && (gContext->careerRace || gContext->challengeEvent))
    {
        gContext->miniGamePrizePart = sPackageGroups[gContext->miniGame].count
                                * sPackageGroups[gContext->miniGame].levels
                                + sPackageGroups[gContext->miniGame].firstPart;
        MessageBox_Show(sPartsForSale[gContext->miniGamePrizePart].name, MESSAGE_NO_LINE, NULL,
                        fill, colour, 0x13);
        MiniGames_SetSpent(gContext->miniGame);
    }
}

/* rom:0x11AE8C -- Engine Tuning's frame, the mini-game of two curves.
 *
 * Every frame: the engine's sound restarted when miniGameResumed asks for it, the
 * screen drawn (engine_tuning_draw.c's EngineTuning_Draw), and once the exit code is set and
 * the fade over, the save written and the front end left (the career's results, the
 * challenge's list, or SCREEN_MINI_GAMES). Otherwise the engine's value (gMiniGameRevs,
 * 0x030063F0, 0 to 8000) sets the engine's pitch; while engineTuningHitFlash counts
 * down after a hit, palette entries 0x92 and 35 flash; START opens
 * SCREEN_MINI_GAME_PAUSE. By stage (engineTuningStage): 0, a countdown
 * (engineTuningStageWait); 1, the run: the place engineTuningDistance moves on by
 * engineTuningSpeed (wrapping at 400 heights, in 8192ths), the gap between the red
 * curve's edge and the blue curve's at the place plus 100 is measured, the car
 * (engineTuningScroll, in 256ths) outside it starts the flash and adds 100 to
 * engineTuningDamageTarget, inside it adds 128 to the score engineTuningScore (and 128
 * more within 15 of the middle); at each stretch's end (sEngineTuningStretchEnds,
 * 0x0878C97C, ten) or the wrap, engineTuningDamageTarget drops by 0xA00 (kept within
 * 0x1400..0x7200) and the speed engineTuningSpeed grows by 32 up to 0x380; A and B
 * steer (engineTuningScrollSpeed, 30 a frame), one alone revs the engine up, none or
 * both let it fall; the drift from the middle pulls the car; the bar engineTuningDamage
 * follows engineTuningDamageTarget by 127 a frame and at 0x7200 ends the run (stage 2);
 * 2 and 3, a second countdown, then the score (engineTuningScore / 256) against the
 * record (MiniGame_AwardPart), the exit code 1 and the best engineTuningBest. The
 * palette's second loop sets the same entry three times, as the cartridge does.
 *
 * It was an attempt from the hundred-and-sixty-sixth batch to the
 * four-hundred-and-twenty-sixth; what matched it is said where it is written. */
s32 EngineTuning_Run(struct World *world)
{
    s32 wrapped = FALSE;
    s32 colour[3];
    s32 i;
    u8 unused[4];       /* matching: the frame is 20 bytes (sub sp, #20 at 0x0811AE96):
                           colour, these 4, then wrapped's slot at sp+16 */

    VBlankIntrWait();
    if (gContext->miniGameResumed != 0)
    {
        Sound_PlayEvent(gContext->engineSound, 1);
        Sound_SetEffectRate(gContext->engineSound, gMiniGameRevs * 600 / 8000 + 480);
        gContext->miniGameResumed = 0;
        gContext->engineTuningOpening = 1;
    }
    EngineTuning_Draw(world);
    if (gExitCode != 0)
    {
        if (gScreenFade == 0)
        {
            gContext->miniGameSaving = 1;
            Save_Write();
            gContext->miniGameSaving = 0;
            if (gContext->careerRace != 0)
                Career_ShowResults();
            else if (gContext->engineTuningStage == ENGINE_TUNING_OVER
                     || gContext->engineTuningStage == ENGINE_TUNING_AGAIN)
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
    if (gMiniGameRevs < 0)
        gMiniGameRevs = 0;
    else if (gMiniGameRevs > ENGINE_TOP)
        gMiniGameRevs = ENGINE_TOP;
    Sound_SetEffectRate(gContext->engineSound, gMiniGameRevs * 600 / 8000 + 480);
    gEngineTuningFrames++;
    if (gContext->engineTuningHitFlash != 0)
    {
        gContext->engineTuningHitFlash--;
        /* the colour read twice: the cartridge's loop keeps the palette's
           pointer before the colours' (0x0811B062), which a local for it
           reverses */
        for (i = 0; i < 3; i++)
            colour[i] = (sEngineTuningPalettes[30 + i] >> 3)
                        + gContext->engineTuningHitFlash
                              * (31 - (sEngineTuningPalettes[30 + i] >> 3)) / 60;
        Palette_WriteEntry(0x92, colour[2], colour[1], colour[0]);
        for (i = 0; i < 3; i++)
            colour[2] = gContext->engineTuningHitFlash / 15 + 27;
        colour[1] = gContext->engineTuningHitFlash * 31 / 60;
        colour[0] = gContext->engineTuningHitFlash * 31 / 60;
        Palette_WriteEntry(35, colour[2], colour[1], colour[0]);
    }
    if (gKeysPressed & BUTTON_START)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        FrontEnd_GoToScreen(SCREEN_MINI_GAME_PAUSE);
        Sound_StopEffect(gContext->engineSound);
    }
    switch (gContext->engineTuningStage)
    {
    case ENGINE_TUNING_COUNTDOWN:
        if (gContext->engineTuningStageWait-- < 0)
            gContext->engineTuningStage = ENGINE_TUNING_RUNNING;
        break;
    case ENGINE_TUNING_RUNNING:
    {
        s32 frac, at, after;
        s32 red0, red1, slope, edge;
        s32 top, bottom;
        s32 drift;

        gContext->engineTuningDistance += gContext->engineTuningSpeed;
        if ((gContext->engineTuningDistance >> 13) > PROFILE_LENGTH - 1)
        {
            gContext->engineTuningDistance -= PROFILE_LENGTH << 13;
            wrapped = TRUE;
        }
        at = (gContext->engineTuningDistance >> 8) + 100;
        frac = at & 31;
        at >>= 5;
        if (at > PROFILE_LENGTH - 1)
            at -= PROFILE_LENGTH;
        after = at + 1;
        if (after > PROFILE_LENGTH - 1)
            after = at - (PROFILE_LENGTH - 1);
        red1 = sRedProfileHeights[after];
        red0 = sRedProfileHeights[at];
        slope = red1 - red0 + FLAT;
        if (slope < 0)
            slope = 0;
        if (slope > STEEPEST)
            slope = STEEPEST;
        /* edge is read inside top's sum, after the red curve's height
           (0x0811B204), and is the last term of bottom's, which agbcc
           takes from 160 first (0x0811B212) */
        top = (red0 << 4) + (((red1 << 4) - (red0 << 4)) * frac >> 5)
              + (edge = sEngineTuningSlopeEdges[slope]);
        bottom = 160 - ((sBlueProfileHeights[at] << 4)
                        + (((sBlueProfileHeights[after] << 4) - (sBlueProfileHeights[at] << 4))
                           * frac >> 5))
               - edge;
        if ((gContext->engineTuningScroll >> 8) < top
            || (gContext->engineTuningScroll >> 8) > bottom)
        {
            if (gContext->engineTuningHitFlash == 0)
            {
                gContext->engineTuningHitFlash = FLASH_FRAMES;
                Sound_PlayEvent(SOUND_HIT, 1);
            }
            gContext->engineTuningDamageTarget += 100;
        }
        else
            gContext->engineTuningScore += 128;
        drift = ((gContext->engineTuningScroll >> 7) - (top + bottom)) << 1;
        if ((drift < 0 ? -drift : drift) <= 15)
            gContext->engineTuningScore += 128;
        if (wrapped
            || gContext->engineTuningDistance >
                   sEngineTuningStretchEnds[gContext->engineTuningPalette] << 11)
        {
            gContext->engineTuningStretchBanner = 20;
            if (++gContext->engineTuningPalette > STRETCHES - 1)
                gContext->engineTuningPalette = 0;
            gContext->engineTuningDamageTarget -= 0xA00;
            if (gContext->engineTuningDamageTarget <= 0x13FF)
                gContext->engineTuningDamageTarget = 0x1400;
            if (gContext->engineTuningDamageTarget > 0x7200)
                gContext->engineTuningDamageTarget = 0x7200;
            gContext->engineTuningSpeed += 32;
            if (gContext->engineTuningSpeed > 0x380)
                gContext->engineTuningSpeed = 0x380;
        }
        if (gKeysHeld & BUTTON_A)
            gContext->engineTuningScrollSpeed -= 30;
        if (gKeysHeld & BUTTON_B)
            gContext->engineTuningScrollSpeed += 30;
        if (!(gKeysHeld & BUTTON_A) != !(gKeysHeld & BUTTON_B))
            gMiniGameRevs += (ENGINE_TOP - gMiniGameRevs) / 50;
        else
            gMiniGameRevs -= (gMiniGameRevs + ENGINE_IDLE) / 50;
        drift >>= 3;
        if (drift > 18)
            drift = 18;
        if (drift < -18)
            drift = -18;
        gContext->engineTuningScrollSpeed += drift;
        gContext->engineTuningScroll += gContext->engineTuningScrollSpeed;
        if (gContext->engineTuningScroll <= 0x10FF)
        {
            gContext->engineTuningScroll = 0x1100;
            gContext->engineTuningScrollSpeed = 0;
        }
        if (gContext->engineTuningScroll > 0x8800)
        {
            gContext->engineTuningScroll = 0x8800;
            gContext->engineTuningScrollSpeed = 0;
        }
        if (gContext->engineTuningDamage < gContext->engineTuningDamageTarget)
        {
            gContext->engineTuningDamage += 127;
            if (gContext->engineTuningDamage > gContext->engineTuningDamageTarget)
                gContext->engineTuningDamage = gContext->engineTuningDamageTarget;
        }
        if (gContext->engineTuningDamage > gContext->engineTuningDamageTarget)
        {
            gContext->engineTuningDamage -= 127;
            if (gContext->engineTuningDamage < gContext->engineTuningDamageTarget)
                gContext->engineTuningDamage = gContext->engineTuningDamageTarget;
        }
        if (gContext->engineTuningDamage > 0x7200)
        {
            gContext->engineTuningDamage = 0x7200;
            gContext->engineTuningStage = ENGINE_TUNING_OVER;
            gContext->engineTuningStageWait = 100;
            Sound_PlayEvent(SOUND_END, 1);
            Sound_StopEffect(gContext->engineSound);
        }
        break;
    }
    /* matching: stages 2 and 3 are two cases with the same body. The
       cartridge's dispatch tests 2 and 3 apart (0x0811B168, 0x0811B16E),
       which two labels on one body would make a range of; jump2's
       cross-jumping then folds the two bodies into one (0x0811B4DC). An
       inline helper for the body is not folded. */
    case ENGINE_TUNING_OVER:
        if (gContext->engineTuningStageWait-- < 0)
        {
            MiniGame_AwardPart(gContext->engineTuningScore >> 8,
                               sMiniGameTargetScores[MiniGame_GetRecordRow()], 103, 109);
            gExitCode = 1;
            gScreenFade = FADE_OUT;
            Sound_StopEffect(gContext->engineSound);
            if ((gContext->engineTuningScore >> 8) > gContext->engineTuningBest)
                gContext->engineTuningBest = gContext->engineTuningScore >> 8;
        }
        break;
    case ENGINE_TUNING_AGAIN:
        if (gContext->engineTuningStageWait-- < 0)
        {
            MiniGame_AwardPart(gContext->engineTuningScore >> 8,
                               sMiniGameTargetScores[MiniGame_GetRecordRow()], 103, 109);
            gExitCode = 1;
            gScreenFade = FADE_OUT;
            Sound_StopEffect(gContext->engineSound);
            if ((gContext->engineTuningScore >> 8) > gContext->engineTuningBest)
                gContext->engineTuningBest = gContext->engineTuningScore >> 8;
        }
        break;
    }
    return 0;
}
