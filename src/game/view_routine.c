/* rom:0x100414..0x100440 -- the current view's routine (one a view, from the
 * table at sViewRoutines (rom:0x786E2C), by gViewMode (0x030057A8)) run when
 * it has one, with the three arguments the frame gives: the world, the window
 * at gViewWindow (0x03005970), and 1 for the garage's frame or 0 for the
 * race's (scene_frame.c, race_frame.c). The third is passed on untouched in
 * r2, which is why the first two are kept in r4 and r5. Readings by the code. */
#include "global.h"
#include "race.h"
#include "routine_tables.h"

/* rom:0x100414 -- the camera mode's routine run, when the mode has one. */
void View_RunModeRoutine(struct World *world, void *window, s32 flag)
{
    ViewRoutine routine = sViewRoutines[gViewMode];

    if (routine != NULL)
        routine(world, window, flag);
}
