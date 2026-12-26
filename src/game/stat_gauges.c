/* rom:0x121C9C..0x121D24 -- a value from 0 to 119 shown by three gauges of
 * four steps of ten: the context's groupPoints holds one value a row of a
 * list, packageGroup the row shown; the gauges are the first three sprites of
 * the screen's sprite group (their frame, frame, is the gauge's step),
 * redrawn by Animator_Draw. The values are the current
 * car's points in each group of performance parts. */
#include "global.h"
#include "world.h"
#include "screens.h"

#define STEP            10
#define STEPS           4

/* rom:0x121C9C -- the package group's three gauges set from its points and
 * drawn: one step a STEP (10) points, the first gauge filled to STEPS (4)
 * steps before the second starts, the third taking the rest. */
void PackageGroup_DrawGauges(struct World *world)
{
    struct AnimatorState *gauges = ((struct Animator *)&world->sprites)->states;
    s32 value = gContext->groupPoints[gContext->packageGroup];
    s32 first;
    s32 second = 0;
    s32 third;

    if (value < STEPS * STEP)
        first = value / STEP;
    else
        first = STEPS;
    if (value >= STEPS * STEP)
    {
        if (value < 2 * STEPS * STEP)
            second = (value - STEPS * STEP) / STEP;
        else
            second = STEPS;
    }
    if (value >= 2 * STEPS * STEP)
        third = (value - 2 * STEPS * STEP) / STEP;
    else
        third = 0;
    gauges->frame = first;
    gauges++;
    gauges->frame = second;
    gauges++;
    gauges->frame = third;
    Animator_Draw(&world->sprites, FALSE);
}
