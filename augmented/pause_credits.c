/* The real credits from a race's pause (augmented build only; scripts/build_augmented.py).
 *
 * The cartridge greys the CREDITS row of OPTIONS during a race and keeps the cursor off it;
 * behind it is a page with a placeholder (CreditsMenu_Run). features.json opens the row, and
 * the pages are drawn here by the credits' own state, Credits_Run. It needs nothing that the
 * pause has not: the same background, still unpacked in gPictureBuffer, the same palette, and
 * the fonts, which are read from the cartridge.
 *
 * Only its way out must be stopped: Credits_Run leaves by an exit code and a fade, which the
 * pause would take for the end of the race. A linked race's pause has no OPTIONS. */
#include "global.h"
#include "game_state.h"
#include "pictures.h"
#include "race.h"
#include "screens.h"
#include "world.h"

extern s32 gCreditsTimer;               /* credits.c's: frames before the next page, */
extern s32 gCreditsPage;                /* the next page */
extern s32 gCreditsLine;                /* and the next line to draw */

s32 Credits_Run(struct World *world);

/* In place of RaceEnd_Run's CreditsMenu_Run: a frame of the credits, back to OPTIONS on B or
 * after the last page. */
s32 PauseCredits_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gCreditsTimer = 0;
        gCreditsPage = 0;
        gCreditsLine = 0;
        Pages_CopyImage(gPictureBuffer);        /* OPTIONS wiped from both pages */
    }
    Credits_Run(world);
    if (gExitCode != 0)
    {
        gExitCode = 0;
        gScreenFade = 0;
        gContext->screenStarted = 0;
        gContext->menuCursor = OPTIONS_ROW_CREDITS;
        gRaceEnd = RACE_END_OPTIONS;
    }
    return 0;
}
