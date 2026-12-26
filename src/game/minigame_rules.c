/* rom:0x11D7A0..0x11DB7C -- a mini-game's explanation screen, between
 * Dyno Run (dyno_run.c) and the front end's states
 * (front_end_states.c): the mini-game's title and rule lines, its record
 * or the best score, and A to start it or B to go back. Readings by the
 * code. */
#include "global.h"
#include "world.h"
#include "engine_text.h"
#include "career.h"
#include "front_end.h"
#include "pictures.h"
#include "screens.h"
#include "text.h"
#include "sound.h"
#include "game_state.h"
#include "race.h"
#include "text_ids.h"
#include "menu_common.h"

#define TEXT(id)        Text_ResolveString(gLanguage, (id))

/* rom:0x11D7A0 -- the explanation screen of mini-game rulesGame: its title and rule
 * lines (the third line of mini-game 0 lower in French, Italian and German), then, from
 * the career, mini-game 0's record or, with rulesFromEvent, mini-game 2's event record,
 * else the best score. With it, A starts the event (EXIT_TO_RACE, coming back to the
 * main menu or to SCREEN_AFTER_EVENT) and B goes back; without, A opens the mini-game's
 * screen and B goes back. */
s32 MiniGameRules_Run(struct World *world)
{
    char digits[12];
    s32 i = 0;
    s32 best = 0;
    s32 hints;

    Keys_PickOne();
    if (gContext->rulesStarted == 0)
    {
        gExitCode = 0;
        Pages_CopyImage(gPictureBuffer);
        gContext->rulesStarted = 1;
    }
    Text_DrawStyled(STYLE_LARGE, sMiniGameTitles[gContext->rulesGame], 0x78, 8, ALIGN_CENTRE, 0);
    for (; sMiniGameRules[gContext->rulesGame][i] != 0; i += 2)
    {
        s32 lower;

        if (gContext->rulesGame == RULES_MINI_GAME && i == 2 && (u32)(gLanguage - 1) <= 2)
            lower = TRUE;
        else
            lower = FALSE;

        Text_DrawWrapped(0x14, sMiniGameRules[gContext->rulesGame][i] + (lower ? 12 : 0),
                         TEXT(sMiniGameRules[gContext->rulesGame][i + 1]), 0, 3, 1);
    }
    if (gContext->rulesGame == RULES_MINI_GAME
        && (gContext->careerRace || gContext->challengeEvent))
    {
        s32 x = Text_Width(&sSmallStyle, TEXT(TEXT_SCORE_TO_BEAT)) + 28;

        Text_DrawStyled(STYLE_SMALL, TEXT_SCORE_TO_BEAT, 0x14, 0x70, ALIGN_LEFT, 0);
        Text_FormatNumber(sNitrousTuningRecord[gContext->miniGame >> 2], digits);
        Text_DrawStyled(STYLE_SMALL, (u32)digits, x, 0x70, ALIGN_LEFT, 0);
    }
    if (gContext->rulesFromEvent)
    {
        if (gContext->rulesGame == RULES_DRIFT)
        {
            s32 record;

            if (gContext->careerRace)
                record = sFixedRecords[gContext->eventIndex];
            else
                record = gRecords[gContext->eventIndex];
            Text_DrawStyled(STYLE_LARGE, TEXT_SCORE_TO_BEAT, 0x78, 0x7E, ALIGN_RIGHT, COLOUR_GOLD);
            Text_FormatNumber(record, digits);
            Text_DrawStyled(STYLE_LARGE, (u32)digits, 0x7C, 0x7E, ALIGN_LEFT, COLOUR_GOLD);
        }
    }
    else
    {
        if (gContext->rulesGame == RULES_MINI_GAME)
            best = gContext->nitrousTuningBest;
        Text_DrawStyled(STYLE_LARGE, TEXT_HI_SCORE, 0x14, 0x7E, ALIGN_LEFT, COLOUR_GOLD);
        Text_FormatNumber(best, digits);
        Text_DrawStyled(STYLE_LARGE, (u32)digits, 0x68, 0x7E, ALIGN_LEFT, COLOUR_GOLD);
    }
    /* B goes back unless the screen was opened from the career */
    if (gContext->rulesFromEvent)
        hints = HINTS_MENU;
    else if (gContext->careerRace)
        hints = HINT_SELECT;
    else
        hints = HINTS_MENU;
    FrontEnd_DrawHints(world, hints);
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    if (gContext->rulesFromEvent)
    {
        if (gKeysPressed & BUTTON_A)
        {
            if (gContext->careerRace == 0)
            {
                Race_SetUpFromContext();
                gExitCode = EXIT_TO_RACE;
                gContext->requestedScreen = SCREEN_MAIN_MENU;
            }
            else
            {
                Career_TranslateMode();
                Race_SetUpFromContext();
                gExitCode = EXIT_TO_RACE;
                gContext->requestedScreen = SCREEN_AFTER_EVENT;
            }
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            return 1;
        }
        if (gKeysPressed & BUTTON_B)
        {
            FrontEnd_GoBack();
            Sound_PlayEvent(SOUND_CANCEL, 1);
            gContext->nitrousTuningStep = NITROUS_TUNING_WAITING;
        }
    }
    else
    {
        if (gKeysPressed & BUTTON_A)
        {
            if (gContext->rulesGame == RULES_MINI_GAME)
                NitrousTuning_Open(world);
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            FrontEnd_GoToScreen(sMiniGameScreens[gContext->rulesGame][0]);
        }
        if (gContext->careerRace == 0 && (gKeysPressed & BUTTON_B))
        {
            if (gContext->challengeEvent == 1)
            {
                gContext->challengeEvent = 0;
                gContext->careerRace = 1;
            }
            gContext->nitrousTuningStep = NITROUS_TUNING_LEFT;
            FrontEnd_GoBack();
            Sound_PlayEvent(SOUND_CANCEL, 1);
        }
    }
    return 0;
}
