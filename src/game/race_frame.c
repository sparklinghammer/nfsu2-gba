/* rom:0x102138..0x102700 -- the race's frame.
 *
 * In order: the race counter (gFramesSinceRaceStart, 0x030058B0) counted; a step of the
 * race's own (Sound_StartEngine) unless Sound_IsEffectPlaying(1) holds and the
 * context's altEventSounds and lastAltEventSounds agree; the followed car's windows
 * tinted; the track's animations; the context's playerShifted and playerChangedGear
 * cleared; the entities' routines and the view's. In a link race (gLinkMode
 * (0x030057D4) is 2) every car is placed; otherwise the player's car, the other cars'
 * lamps (race_cars.c's Opponents_Run, held in place), Traffic_RunVehicles and, for the
 * kinds Race_IsDrift accepts, Drift_ScoreFrame. Then the sky, the IWRAM renderer, the
 * track's animations, the start countdown (countdown.c) and the sprite group.
 *
 * The race's end: once the race is lost (RACE_FAILED to RACE_DISQUALIFIED) the time
 * (gCountdownTime, 0x030000A8) runs down by the frame's step and, run out, ends the
 * race with the exit code 1 and a fade out; RACE_FINISHED gives the exit code 1 with a
 * fade in. Each car's step (Car_UpdateLapProgress) and place (Race_KeepCarPlace,
 * race_view.c) follow, then the sound of the gears when the context's playerShifted and
 * playerChangedGear are set and the player's car is not boosting (event 6 once its
 * nitrous parts are worth 64, else event 5). In a link race the link may end the race
 * (exit code 1, or EXIT_QUIT with RACE_QUIT). Once the front end has an exit code and
 * the fade is over, the link is left (unless the code is EXIT_QUIT there), RACE_FAILED clears the
 * context's restoreBumperCamera into gCameraOption (0x03005594), and the frame returns
 * 0.
 *
 * Otherwise the wrong-way watch: one frame in the cars' count, the player's place in
 * the race (its lap in the high word, its distance in the low) is kept at the context's
 * playerProgress, the last at lastPlayerProgress; a place going back counts
 * gWrongWayCount (0x0300006C) up to 24, then sets the wrong-way flag (gWrongWay,
 * 0x0300551C), and a place going on counts it down and clears the flag at 0. Outside
 * RACE_COUNTDOWN and the kinds Race_IsDrag accepts, the flag shows a message
 * (RaceMessage_ShowWrongWay) and, for the kinds Race_IsDrift accepts, adds the frame's
 * steps up at the context's wrongWayTime until, past four seconds, RACE_DISQUALIFIED
 * starts the time at 0xC000. The four seconds run on while the car is stopped, until the
 * count is down to 0; a step back after a frame without one clears them. While they
 * stay past the limit gCountdownTime is set again every frame, so the way out waits.
 * Without the flag, message 2 (RaceMessage_Stop). RACE_DISQUALIFIED shows
 * another message (RaceMessage_StartForPlayer). Without an exit code, a link session
 * that ends goes to STATE_PAUSE, and the start button pauses: the link's pause
 * (Link_RequestPause) or STATE_PAUSE with its music. Returns 1. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"
#include "game_state.h"
#include "hud.h"
#include "link.h"
#include "race.h"
#include "sound.h"
#include "track.h"
#include "engine_calls.h"
#include "iwram_routines.h"
#include "link_exchange.h"
#include "race_messages.h"

#define WRONG_WAY_FRAMES    24
#define WRONG_WAY_LIMIT     0xFFFF
#define MUSIC_PAUSE         9
#define EVENT_GEAR          5
#define EVENT_GEAR_HIGH     6           /* a car with more nitrous */
#define GEAR_RATE           1200        /* in 8 Hz: 9,600 Hz */

/* race_cars.c's Opponents_Run, held in place: the other cars' lamps. */
static inline void DrawOtherCars(struct World *world)
{
    struct Entity *entity = world->entities;
    s32 cars = gOpponentCount + 1;
    s32 i;

    for (i = 0; i < cars; i++)
    {
        if (i != gPlayerIndex)
        {
            s32 angle;
            s32 size;

            Entity_TakeGround(world, entity);
            angle = (entity->heading >> 8) & ANGLE_MASK;
            size = 32;
            if (entity->speed <= 127)
                size = 64;
            Car_DrawLamps(world, entity, angle, ANGLE_MASK - gGarageAngle, size);
        }
        entity++;
    }
}

/* rom:0x102138 -- one frame of a race: the engine sound kept going, the
 * windows tinted, the entities, view and cars run, the sky, world and HUD
 * drawn, the countdown run, the end's fade started, each car's lap progress
 * and place kept, the sound of a change of gear, and the pause opened by
 * Start (through the link in a link race). */
s32 Race_RunFrame(struct World *world)
{
    struct CarState *car;
    s32 player;
    s32 i;

    gFramesSinceRaceStart++;
    if (!Sound_IsEffectPlaying(1) || gContext->altEventSounds != gContext->lastAltEventSounds)
        Sound_StartEngine(world);
    Car_TintWindows(world, &world->entities[gViewTarget], FALSE);
    TrackGroup_RunRoutine(world, 0);
    GroundRecords_Reset();
    gContext->playerShifted = 0;
    gContext->playerChangedGear = 0;
    world->skyShown = 0;
    World_RunEntities(world, 0);
    View_RunModeRoutine(world, gViewWindow, 0);
    if (gLinkMode == LINK_RACE)
    {
        for (i = 0; i < gOpponentCount + 1; i++)
            Entity_TransformFromCorners(world, &world->entities[i]);
    }
    else
    {
        Entity_TransformFromCorners(world, &world->entities[gPlayerIndex]);
        DrawOtherCars(world);
        Traffic_RunVehicles(world);
        if (Race_IsDrift())
            Drift_ScoreFrame(world, &world->entities[gPlayerIndex]);
    }
    Sky_DrawBand(world);
    Render_CallIwram(FRAME_ROUTINE, world);
    TrackPictures_Step(world);
    Countdown_Run(world);
    Hud_SetUpMode(&world->sprites);
    Animator_Draw(&world->sprites, FALSE);

    if (gRacePhase >= RACE_FAILED && gRacePhase <= RACE_DISQUALIFIED && gExitCode == 0)
    {
        if (gCountdownTime < gFrameStep)
        {
            gExitCode = 1;
            gScreenFade = FADE_OUT;
            gCountdownTime = 0;
        }
        else
            gCountdownTime -= gFrameStep;
    }
    if (gRacePhase == RACE_FINISHED && gExitCode == 0)
    {
        gExitCode = 1;
        gScreenFade = FADE_IN;
    }
    {
        /* matching: the count is read before the counter is set, and
         * read again after each car's step; written
         * i < gOpponentCount + 1 like the places' loop below, the
         * counter is set before the count's load (race_cars.c's
         * Race_UpdateCars, the same two loops, has the same shape). */
        s32 count = gOpponentCount;

        for (i = 0; i < count + 1; i++, count = gOpponentCount)
            Car_UpdateLapProgress(world, &world->entities[i]);
    }
    for (i = 0; i < gOpponentCount + 1; i++)
        Race_KeepCarPlace(world, i);
    if (gContext->playerShifted != 0)
    {
        struct CarState *state = world->entities[gPlayerIndex].car;

        if (gContext->playerChangedGear != 0 && state->nitrous == 0)
        {
            if ((state->parts[PART_NITROUS] >> 5) > 1)
            {
                Sound_PlayEvent(EVENT_GEAR_HIGH, 1);
                Sound_SetEffectRate(EVENT_GEAR, GEAR_RATE);     /* 5 and 6 share a channel */
            }
            else
            {
                Sound_PlayEvent(EVENT_GEAR, 1);
                Sound_SetEffectRate(EVENT_GEAR, GEAR_RATE);
            }
        }
    }
    if (gLinkMode == LINK_RACE && gExitCode == 0)
    {
        if (Link_IsAnyRaceOver())
        {
            gExitCode = 1;
            gScreenFade = FADE_OUT;
            gShakeTime = -16;
        }
        if (Link_IsAnyPlayerQuitting())
        {
            gExitCode = EXIT_QUIT;
            gScreenFade = FADE_OUT;
            gShakeTime = -16;
            gRacePhase = RACE_QUIT;
        }
    }
    if (gExitCode != 0 && gScreenFade == 0)
    {
        if (gLinkMode != LINK_NONE && gExitCode != EXIT_QUIT)
            Link_SendRaceOver();
        if (gRacePhase == RACE_FAILED && gContext->restoreBumperCamera != 0)
        {
            gContext->restoreBumperCamera = 0;
            gCameraOption = 1;
        }
        return 0;
    }

    player = gPlayerIndex;
    car = world->entities[player].car;
    if (gFramePhase % (gOpponentCount + 1) == player)
    {
        gContext->lastPlayerProgress = gContext->playerProgress;
        gContext->playerProgress = ((s64)car->lapsForPlace << 32) + car->lapDistance;
    }
    if (gContext->lastPlayerProgress > gContext->playerProgress)
    {
        if (gWrongWayCount < WRONG_WAY_FRAMES)
        {
            gWrongWayCount++;
            gContext->wrongWayTime = 0;
        }
        else
            gWrongWay = 1;
    }
    else if (--gWrongWayCount <= 0)
    {
        gWrongWayCount = 0;
        gWrongWay = 0;
        gContext->wrongWayTime = 0;
    }
    if (gRacePhase != RACE_COUNTDOWN && !Race_IsDrag())
    {
        if (gWrongWay != 0)
        {
            RaceMessage_ShowWrongWay(&world->sprites, 60, gPlayerIndex);
            if (Race_IsDrift())
            {
                gContext->wrongWayTime += gFrameStep;
                if (gContext->wrongWayTime > WRONG_WAY_LIMIT)
                {
                    gRacePhase = RACE_DISQUALIFIED;
                    gCountdownTime = RACE_END_TIME;
                }
            }
        }
        else
            RaceMessage_Stop(RACE_MESSAGE_WRONG_WAY);
    }
    if (gRacePhase == RACE_DISQUALIFIED)
        RaceMessage_StartForPlayer(&gShownScreen.sprites, RACE_MESSAGE_DISQUALIFIED, 64,
                                   gPlayerIndex);
    if (gExitCode == 0)
    {
        if (Link_IsSessionOpen())
        {
            if (Link_IsAnyPlayerPausing())
            {
                Sound_StopAll();
                gLinkMode = LINK_LOBBY;
                State_Set(STATE_PAUSE);
                gScreenFade = 1;
                gContext->menuCursor = 0;
            }
            else if ((gKeysPressed & BUTTON_START) && gScreenFade == 0 && gRaceEnd == RACE_END_NONE)
                Link_RequestPause();
        }
        else if ((gKeysPressed & BUTTON_START) && gScreenFade == 0 && gRaceEnd == RACE_END_NONE)
        {
            Sound_StopAll();
            Music_Request(MUSIC_PAUSE);
            State_Set(STATE_PAUSE);
            gScreenFade = 1;
            gContext->menuCursor = 0;
        }
    }
    return 1;
}
