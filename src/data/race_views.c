/* rom:0x786E4C..0x786EB4 -- where each view of the race stands from the car
 * it follows, in whole units (race_camera.c, view_switch.c, race_restart.c,
 * asm/camera_place_view.s). race.h is not included: it declares
 * sViewOffsetsY without its const, which the routines' matching needs. */
#include "global.h"

/* Across the car: every view is on its axis. */
const s32 sViewOffsetsX[6] =
{
    0, 0, 0, 0, 0, 0,
};

/* In height, in 256ths of the other two tables' unit. */
const s32 sViewOffsetsY[6] =
{
    -25600, -35840, -38400, -29440, -20480, -26880,
};

/* Along it: negative is behind. */
const s32 sViewOffsetsZ[6] =
{
    0, -290, -300, -150, 200, -120,
};

/* Nothing holds its address. */
const s32 sUnusedNumbers[8] =
{
    0, 1, 2, 3, 4, 5, 6, 7,
};
