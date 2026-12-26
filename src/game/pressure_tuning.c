/* rom:0x11C40C.. -- Pressure Tuning's frame: a mini-game of gears and a needle. Its
 * opening, results screen and drawing (PressureTuning_Draw, 0x0811C080) are before
 * it, in pressure_tuning_draw.c. Readings by the code. */
#include "global.h"
#include "world.h"
#include "career.h"
#include "front_end.h"
#include "palette.h"
#include "save.h"
#include "screens.h"
#include "sound.h"
#include "game_state.h"

void VBlankIntrWait(void);

#define CENTRE          0xE38   /* the needle's middle */
#define NEEDLE_MAX      0x1C70

/* The game's sounds, events of Sound_PlayEvent. */
#define SOUND_SHIFT_MISSED  3
#define SOUND_SHIFT_HIT     6
#define SOUND_COUNTDOWN     11      /* a second of the count-down */

/* rom:0x11C40C -- Pressure Tuning's frame. Leaving, it saves and goes back as Nitrous
 * Tuning's frame does. Its states (pressureTuningStep): 0 a count-down; 1 the lamps
 * counting down (pressureTuningTime in sixtieths, a sound and a red lamp each second);
 * 2 the run, the needle (pressureTuningNeedle) rising faster with the gear
 * (pressureTuningRound) until A: its distance to the gear's target scores
 * (pressureTuningScore) or misses; 3 and 4 the next gear; 5 and 6 the end, with the
 * part a record wins and the best score kept in pressureTuningBest. */
s32 PressureTuning_Run(struct World *world)
{
    s32 off, miss;

    VBlankIntrWait();
    if (gContext->miniGameResumed)
    {
        gGearPartsPerPage &= ~(GEAR_PART(GEAR_DIAL) | GEAR_PART(GEAR_SCORE)
                               | GEAR_PART(GEAR_LAMPS) | GEAR_PART(GEAR_SCREEN));
        gContext->miniGameResumed = 0;
    }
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
            else if ((u32)(gContext->pressureTuningStep - PRESSURE_TUNING_MISSED) <= 1)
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
    PressureTuning_Draw(world);
    if (gScreenFade != 0)
        return 0;
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    if (gKeysPressed & BUTTON_START)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        FrontEnd_GoToScreen(SCREEN_MINI_GAME_PAUSE);
    }
    switch (gContext->pressureTuningStep)
    {
    case PRESSURE_TUNING_WAITING:
        if (gContext->pressureTuningWait-- < 0)
        {
            gContext->pressureTuningTime = 240;
            gContext->pressureTuningStep = PRESSURE_TUNING_COUNTDOWN;
        }
        break;
    case PRESSURE_TUNING_COUNTDOWN:
        if (gContext->pressureTuningTime <= 0xD1)
        {
            if (((gContext->pressureTuningTime << 8) / 60 & 0xFF) == 0)
            {
                Sound_PlayEvent(SOUND_COUNTDOWN, 1);
                Palette_WriteEntry(0xA0, 0x1F, 0, 0);
            }
            if (gContext->pressureTuningTime <= 0xD1
                && (((gContext->pressureTuningTime + 10) << 8) / 60 & 0xFF) == 0)
                Palette_WriteEntry(0xA0, 0x0F, 0, 0);
        }
        gGearPartsPerPage &= ~GEAR_PART(GEAR_LAMPS);
        if (--gContext->pressureTuningTime <= 0x3B)
            gContext->pressureTuningStep = PRESSURE_TUNING_RISING;
        break;
    case PRESSURE_TUNING_RISING:
        gGearPartsPerPage &= ~GEAR_PART(GEAR_DIAL);
        /* matching: the constant first, as the cartridge adds it */
        gContext->pressureTuningNeedle += 0x96 + (gContext->pressureTuningRound + 1) * 30;
        off = ABS(gContext->pressureTuningNeedle - CENTRE);
        miss = off - ABS(sPressureTuningNeedleTargets[gContext->pressureTuningTarget] - CENTRE);
        /* matching: both arms write the same colour; the cartridge has the
         * call twice */
        if (miss <= 0)
            Palette_WriteEntry(0x20, 0xFC, 0, 0);
        else
            Palette_WriteEntry(0x20, 0xFC, 0, 0);
        if (!(gKeysPressed & BUTTON_A) && gContext->pressureTuningNeedle <= NEEDLE_MAX - 1)
            break;
        if (gContext->pressureTuningNeedle > NEEDLE_MAX)
            gContext->pressureTuningNeedle = NEEDLE_MAX;
        gGearLeverRising = 1;
        gGearPartsPerPage &= ~GEAR_PART(GEAR_LEVER);
        if (miss <= 0)
        {
            gGearPartsPerPage &= ~GEAR_PART(GEAR_SCORE);
            miss = -miss * 300
                   / ABS(sPressureTuningNeedleTargets[gContext->pressureTuningTarget] - CENTRE);
            gContext->pressureTuningScore += miss * (gContext->pressureTuningRound + 1);
            gContext->pressureTuningWait = 60;
            gContext->pressureTuningStep = PRESSURE_TUNING_HIT;
            gGearLever = (miss / 100 + 1) * 2;
            Sound_PlayEvent(SOUND_SHIFT_HIT, 1);
            gContext->engineTuningDamage = miss;   /* here, the last shift's score */
        }
        else
        {
            Palette_WriteEntry(0xA0, 0x0F, 0, 0);
            gContext->pressureTuningWait = 90;
            gContext->pressureTuningStep = PRESSURE_TUNING_MISSED;
            gGearLever = 0;
            Sound_PlayEvent(SOUND_SHIFT_MISSED, 1);
        }
        break;
    case PRESSURE_TUNING_HIT:
        if (gContext->pressureTuningWait-- < 0)
        {
            gContext->pressureTuningTime = 300;
            gContext->pressureTuningStep = PRESSURE_TUNING_FALLING;
            gContext->pressureTuningWait = 120;
            gGearPartsPerPage &= ~GEAR_PART(GEAR_LEVER);
            gGearLeverRising = 0;
            Palette_WriteEntry(0xA0, 0x0F, 0, 0);
        }
        break;
    case PRESSURE_TUNING_FALLING:
        /* matching: two statements, which agbcc keeps as two ands */
        gGearPartsPerPage &= ~GEAR_PART(GEAR_DIAL);
        gGearPartsPerPage &= ~GEAR_PART(GEAR_LAMPS);
        gContext->pressureTuningTime = 300;
        Palette_WriteEntry(0x20, 0xFC, 0, 0);
        gContext->pressureTuningNeedle -= 200;
        if (gContext->pressureTuningNeedle < 0)
            gContext->pressureTuningNeedle = 0;
        if (gContext->pressureTuningWait == 60)
        {
            if (gContext->engineTuningDamage > 200 && gContext->pressureTuningTarget != 0)
                gContext->pressureTuningTarget--;
            if (gContext->engineTuningDamage <= 99 && gContext->pressureTuningTarget <= 2)
                gContext->pressureTuningTarget++;
            gContext->pressureTuningRound++;
        }
        if (gContext->pressureTuningWait-- < 0)
        {
            if (gContext->pressureTuningRound > 9)
            {
                gContext->pressureTuningStep = PRESSURE_TUNING_DONE;
                gContext->pressureTuningWait = 30;
                gContext->pressureTuningRound = 9;
            }
            else
            {
                gContext->pressureTuningTime = 360;
                gContext->pressureTuningStep = PRESSURE_TUNING_COUNTDOWN;
            }
        }
        break;
    case PRESSURE_TUNING_MISSED:
        if (gContext->pressureTuningWait == 30)
        {
            gGearPartsPerPage &= ~GEAR_PART(GEAR_LEVER);
            gGearLeverRising = 0;
        }
        /* matching: case 5 keeps its own copy of case 6's end; agbcc
         * cross-jumps the copy into case 6 as the cartridge does, where a
         * fall-through gives other code */
        if (gContext->pressureTuningWait-- < 0)
        {
            MiniGame_AwardPart(gContext->pressureTuningScore,
                               sPressureTuningRecord[MiniGame_GetRecordRow()], 0x3B, 0x4E);
            gExitCode = 1;
            gScreenFade = FADE_OUT;
            if (gContext->pressureTuningScore > gContext->pressureTuningBest)
                gContext->pressureTuningBest = gContext->pressureTuningScore;
        }
        break;
    case PRESSURE_TUNING_DONE:
        if (gContext->pressureTuningWait-- < 0)
        {
            MiniGame_AwardPart(gContext->pressureTuningScore,
                               sPressureTuningRecord[MiniGame_GetRecordRow()], 0x3B, 0x4E);
            gExitCode = 1;
            gScreenFade = FADE_OUT;
            if (gContext->pressureTuningScore > gContext->pressureTuningBest)
                gContext->pressureTuningBest = gContext->pressureTuningScore;
        }
        break;
    }
    return 0;
}
