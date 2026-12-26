/* rom:0x10ED64.. -- tests of the race mode (gRaceMode, 0x030058A0, copied from the
 * context's gameMode when a race is set up, Race_SetUpFromContext): the single-player
 * modes 0 to 6 and the modes above them, which the tests pair with them
 * (0 and 8, 1 and 9, 2 and 10, 4 and 11, 7 and 12; specs
 * NFSU2_MODEL_FORMAT.md, section 8ep). Readings by the code. */
#include "global.h"
#include "race.h"
#include "pictures.h"
#include "link_exchange.h"

/* rom:0x10ED64 -- Screen_OpenFromScene run (background.c). */
void RaceMode_UnusedOpenScreen(void)
{
    /* matching: called without the world */
    ((void (*)(void))Screen_OpenFromScene)();
}

/* rom:0x10ED70 -- a circuit race, alone or linked. */
bool32 Race_IsCircuit(void)
{
    if (gRaceMode == MODE_CIRCUIT || gRaceMode == MODE_LINK_CIRCUIT)
        return TRUE;
    return FALSE;
}

/* rom:0x10ED88 -- a sprint, alone or linked: the mode whose results page reads SPRINT, in no
 * menu. */
bool32 Race_IsSprint(void)
{
    if (gRaceMode == MODE_SPRINT || gRaceMode == MODE_LINK_SPRINT)
        return TRUE;
    return FALSE;
}

/* rom:0x10EDA0 -- a drag, alone or linked. */
bool32 Race_IsDrag(void)
{
    if (gRaceMode == MODE_DRAG || gRaceMode == MODE_LINK_DRAG)
        return TRUE;
    return FALSE;
}

/* rom:0x10EDB8 -- a drift. */
bool32 Race_IsDrift(void)
{
    if (gRaceMode == MODE_DRIFT)
        return TRUE;
    return FALSE;
}

/* rom:0x10EDCC -- a lap knock-out, or mode 11 (not 4 + 8: the link modes
 * are not all the single-player modes moved by eight). */
bool32 Race_IsLapKnockOut(void)
{
    if (gRaceMode == MODE_LAP_KNOCKOUT || gRaceMode == MODE_LINK_LAP_KNOCKOUT)
        return TRUE;
    return FALSE;
}

/* rom:0x10EDE4 -- a time trial. */
bool32 Race_IsTimeTrial(void)
{
    if (gRaceMode == MODE_TIME_TRIAL)
        return TRUE;
    return FALSE;
}

/* rom:0x10EDF8 -- a free run. */
bool32 Race_IsFreeRun(void)
{
    if (gRaceMode == MODE_FREE_RUN)
        return TRUE;
    return FALSE;
}

/* rom:0x10EE0C -- mode 7 or 12 (no caller found). */
bool32 Race_IsModeSevenOrTwelve(void)
{
    if (gRaceMode == 7 || gRaceMode == 12)
        return TRUE;
    return FALSE;
}

/* rom:0x10EE24 -- the garage's world. */
bool32 Race_IsMenuWorld(void)
{
    if (gRaceMode == MODE_MENU_WORLD)
        return TRUE;
    return FALSE;
}

/* rom:0x10EE38 -- mode 14. */
bool32 Race_IsModeFourteen(void)
{
    if (gRaceMode == 14)
        return TRUE;
    return FALSE;
}

/* rom:0x10EE4C -- a link game, or a mode of 8 to 12. */
bool32 Race_IsLinked(void)
{
    if (gLinkMode != LINK_NONE)
        return TRUE;
    if (gRaceMode >= MODE_LINK_CIRCUIT && gRaceMode <= 12)
        return TRUE;
    return FALSE;
}
