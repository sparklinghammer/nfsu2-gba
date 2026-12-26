/* The time limits, with the display off (augmented build only; scripts/build_augmented.py).
 *
 * The limits of a race are looked at by the routines that draw its clock: the time left of a
 * time trial and of a drift (Hud_SetTimeLeft), the ten minutes of the others (Hud_SetTimeSpent),
 * but for the cartridge's sprint, whose display has no clock.
 * With the race display off in the SETTINGS nothing is drawn, so nothing ends the race.
 *
 * Here the race's own routine runs all the same, on figures that nobody draws. It stands where
 * the display's would, before the messages' step at the end of Hud_SetUpMode, and inside the
 * set-up of this build's sprint, which passes for a circuit. The modes are Hud_SetUpMode's; the
 * link's own three were never seen in a linked race, which runs in the circuit's or the drag's. */
#include "global.h"
#include "animator.h"
#include "editor.h"
#include "hud.h"
#include "race.h"
#include "world.h"

#define CLOCK_DIGITS    4

/* editor.c: a time trial's clock, the editor's race or the game's. */
void Editor_SetTimeLeft(s32 unused, struct AnimatorState *item, void *car);

/* In place of Race_RunFrame's Hud_SetUpMode. */
void RaceClock_SetUpMode(struct Animator *sprites)
{
    struct AnimatorState unseen[CLOCK_DIGITS];

    if (gHudShown == 0)
    {
        switch (gRaceMode)
        {
        case MODE_TIME_TRIAL:
            Editor_SetTimeLeft(0, unseen, NULL);
            break;
        case MODE_DRIFT:
            Hud_SetTimeLeft(0, unseen, NULL);
            break;
        case MODE_CIRCUIT:
        case MODE_LAP_KNOCKOUT:
        case MODE_DRAG:
        case MODE_FREE_RUN:
        case MODE_LINK_CIRCUIT:
        case MODE_LINK_LAP_KNOCKOUT:
        case MODE_LINK_DRAG:
            Hud_SetTimeSpent(0, unseen, NULL);
            break;
        }
    }
    Hud_SetUpMode(sprites);
}
