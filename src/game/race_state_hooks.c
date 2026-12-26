/* rom:0x10E900..0x10ED64 -- routines of the race's states and of their
 * tables: a picture of the title, a car's HUD gauges, twenty-five hooks
 * that do nothing or answer 1, the routine that opens the race's screen
 * and the one that runs its end. Readings by the code. */
#include "global.h"
#include "world.h"
#include "career.h"
#include "front_end.h"
#include "game_state.h"
#include "hud.h"
#include "link.h"
#include "race.h"
#include "screens.h"
#include "sound.h"
#include "track.h"
#include "car_data.h"
#include "cars.h"
#include "pictures.h"
#include "link_exchange.h"

struct PartTrial;

/* rom:0x10E900 -- World_FreeBlocks (title_effects.c) on the screen. */
void RaceState_UnusedFreeBlocks(struct World *world)
{
    World_FreeBlocks(world);
}

/* rom:0x10E90C -- GarageScene_RunFrame on the shown screen, 1 unless the
 * context's garageMode is set. */
void GarageScene_RunShown(void)
{
    if (gContext->garageMode == 0)
        GarageScene_RunFrame(&gShownScreen, 1);
    else
        GarageScene_RunFrame(&gShownScreen, 0);
}

/* rom:0x10E944 -- three gauges of the car's HUD from Car_GetRatings's three
 * numbers, each scaled by 6/10 and shown as up to four lamps in a piece
 * and the rest in the next: pieces 2-3, 0-1 and 4-5. */
void Hud_SetCarGauges(struct World *world, const struct PartTrial *trial)
{
    s32 first, second, third;
    struct AnimatorState *piece;

    Car_GetRatings(world, trial, &first, &second, &third);
    first = first * 6 / 10;
    second = second * 6 / 10;
    third = third * 6 / 10;
    piece = &world->sprites.states[2];
    piece[0].shownFrame = 0xFFFF;
    piece[1].shownFrame = -1;
    piece[0].frame = first > 4 ? 4 : first;
    piece[1].frame = first > 3 ? first - 4 : 0;
    piece = &world->sprites.states[0];
    piece[0].shownFrame = 0xFFFF;
    piece[1].shownFrame = -1;
    piece[0].frame = second > 4 ? 4 : second;
    piece[1].frame = second > 3 ? second - 4 : 0;
    piece = &world->sprites.states[4];
    piece[0].shownFrame = 0xFFFF;
    piece[1].shownFrame = -1;
    piece[0].frame = third > 4 ? 4 : third;
    piece[1].frame = third > 3 ? third - 4 : 0;
}

/* rom:0x10EA18 to 0x10EA7C -- hooks: nine that do nothing, one answering 1,
 * one doing nothing, two answering 1 and doing nothing in turn, nine doing
 * nothing, one answering 1, two doing nothing. A scan of the image
 * (2026-12-01: every word equal to an address plus one, every Thumb bl) finds
 * two of them in tables (EmptyState_Open (0x0810EA3C) at rom:0x786CB0,
 * EmptyState_Run (0x0810EA44) at rom:0x786D18), three called (0x0810EA18 by
 * Garage_SetUp, 0x0810EA54 by UndergroundStart_Run, 0x0810EA78 by
 * Event_SetUpRace) and the twenty others reached by nothing. */
void Garage_PaintHook(void) {}
void RaceState_UnusedEmpty1(void) {}
void RaceState_UnusedEmpty2(void) {}
void RaceState_UnusedEmpty3(void) {}
void RaceState_UnusedEmpty4(void) {}
void RaceState_UnusedEmpty5(void) {}
void RaceState_UnusedEmpty6(void) {}
void RaceState_UnusedEmpty7(void) {}
void RaceState_UnusedEmpty8(void) {}

s32 EmptyState_Open(void)
{
    return 1;
}

void RaceState_UnusedEmpty9(void) {}

s32 EmptyState_Run(void)
{
    return 1;
}

void RaceState_UnusedEmpty10(void) {}
s32 RaceState_UnusedOne1(void) { return 1; }
void RaceState_UnusedEmpty11(void) {}
void UndergroundStart_Hook(void) {}
void RaceState_UnusedEmpty12(void) {}
void RaceState_UnusedEmpty13(void) {}
void RaceState_UnusedEmpty14(void) {}
void RaceState_UnusedEmpty15(void) {}
void RaceState_UnusedEmpty16(void) {}
void RaceState_UnusedEmpty17(void) {}
s32 RaceState_UnusedOne2(void) { return 1; }
void RaceState_UnusedEmpty18(void) {}
void Event_SetUpHook(void) {}

/* rom:0x10EA7C -- the race's screen opened: picture 0x1F by default; in a
 * link game 0x24 or 0x25 by the link's answer (and Sound_StopAll), else
 * 0x22 for a drag; then the HUD shown and the sprites reset. */
s32 RaceScreen_Open(struct World *world)
{
    gRaceScreenPicture = 0x1F;
    gContext->confirmLinkStatus = 0;
    Screen_OpenMenuBackground(world, 1, 5);
    if (Link_IsSessionOpen())
    {
        if (Link_IsSelfPausing())
        {
            gRaceScreenPicture = 0x24;
            RaceScreen_SetPicture(world, 0x24);
        }
        else
        {
            gRaceScreenPicture = 0x25;
            RaceScreen_SetPicture(world, 0x25);
        }
        Sound_StopAll();
    }
    else if (gRaceMode == MODE_DRAG)
    {
        gRaceScreenPicture = 0x22;
        RaceScreen_SetPicture(world, 0x22);
    }
    else
    {
        gRaceScreenPicture = 0x1F;
        RaceScreen_SetPicture(world, 0x1F);
    }
    gRaceEnd = RACE_END_PAUSED;
    Hud_Reset(FALSE);
    Animator_Draw(&world->sprites, FALSE);
    LineInterrupt_Disable();
    return 1;
}

/* rom:0x10EB20 -- a frame of the pause and its options. In a link game, a link that
 * State_ExchangeLinkFrame finds lost leaves the race for SCREEN_LINK_ERROR. Once an
 * exit code is set and the fade is over, the race's music is asked for again
 * (exitMusic), the main loop goes to MAIN_RUN_RACE and code 1 runs Sound_StartEngine
 * (any other code becomes 1). Otherwise the end is run by kind (gRaceEnd (0x03005540):
 * PauseMenu_Run, OptionsMenu_Run, AudioMenu_Run, Settings_Run, SelectLanguage_Run,
 * CreditsMenu_Run); in a link game (Link_IsSessionOpen) only while
 * Link_IsAnyPlayerPausing holds and Link_IsAnyPlayerQuitting does not, and only on one
 * side (Link_IsSelfPausing; the other runs Pause_DrawTitle); RACE_END_PAUSED leaves for
 * SCREEN_LINK_ERROR when the context's confirmLinkStatus is set. When the link game's
 * end is not run, the race is left for the main menu or with code 1, with a fade out. */
s32 RaceEnd_Run(struct World *world)
{
    s32 left = State_ExchangeLinkFrame();

    if (left <= 0 && gLinkMode != LINK_NONE)
    {
        LinkRace_LeaveAgain(left);
        Screen_OpenFromScene(world);
        gExitCode = EXIT_QUIT;
        gRacePhase = RACE_QUIT;
        Context_ResetStack();
        gContext->requestedScreen = SCREEN_LINK_ERROR;
    }
    Keys_PickOne();
    if (gExitCode != 0)
    {
        if (gScreenFade == 0)
        {
            Screen_OpenFromScene(world);
            Music_Request(gContext->exitMusic);
            gMainPhase = MAIN_RUN_RACE;
            gRaceEnd = RACE_END_NONE;
            if (gLinkMode != LINK_NONE && gExitCode != EXIT_QUIT)
                gLinkMode = LINK_RACE;
            if (gHudShown != 0)
                Hud_Reset(TRUE);
            if (gExitCode == 1)
            {
                gExitCode = 0;
                Sound_StartEngine(world);
            }
            else
                gExitCode = 1;
        }
    }
    else if (Link_IsSessionOpen())
    {
        if (Link_IsAnyPlayerPausing() && !Link_IsAnyPlayerQuitting())
        {
            if (Link_IsSelfPausing())
            {
                switch (gRaceEnd)
                {
                case RACE_END_PAUSED:
                    PauseMenu_Run(world);
                    if (gContext->confirmLinkStatus != 0)
                    {
                        gExitCode = EXIT_QUIT;
                        gRacePhase = RACE_QUIT;
                        Context_ResetStack();
                        gContext->requestedScreen = SCREEN_LINK_ERROR;
                    }
                    break;
                case RACE_END_OPTIONS:
                    OptionsMenu_Run(world);
                    break;
                case RACE_END_FIRST_OPTION:
                    AudioMenu_Run(world);
                    break;
                case RACE_END_FIRST_OPTION + 1:
                    Settings_Run(world);
                    break;
                case RACE_END_FIRST_OPTION + 2:
                    SelectLanguage_Run(world);
                    break;
                case RACE_END_FIRST_OPTION + 3:
                    CreditsMenu_Run(world);
                    break;
                }
            }
            else
                Pause_DrawTitle(world);
        }
        else
        {
            if (Link_IsAnyPlayerQuitting())
            {
                gExitCode = EXIT_QUIT;
                gRacePhase = RACE_QUIT;
                Context_ResetStack();
                gContext->requestedScreen = SCREEN_MAIN_MENU;
            }
            else
                gExitCode = 1;
            gScreenFade = FADE_OUT;
        }
    }
    else
    {
        switch (gRaceEnd)
        {
        case RACE_END_PAUSED:
            PauseMenu_Run(world);
            break;
        case RACE_END_OPTIONS:
            OptionsMenu_Run(world);
            break;
        case RACE_END_FIRST_OPTION:
            AudioMenu_Run(world);
            break;
        case RACE_END_FIRST_OPTION + 1:
            Settings_Run(world);
            break;
        case RACE_END_FIRST_OPTION + 2:
            SelectLanguage_Run(world);
            break;
        case RACE_END_FIRST_OPTION + 3:
            CreditsMenu_Run(world);
            break;
        }
    }
    return 1;
}
