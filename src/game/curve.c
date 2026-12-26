/* rom:0x107480..0x1074EC -- a curve read by linear interpolation.
 *
 * A curve is count samples, evenly spaced from start to end (car_curves.c
 * reads another kind, kept in a car's state). The context holds one from
 * speedTableCount on (asm/car_drive_to_aim.s), and the cartridge two, for
 * the player's car (src/data/car_driving.c). */
#include "global.h"
#include "curve.h"

/* rom:0x107480 -- a curve read at x: its last sample at or beyond the end, its first
 * over the whole first step (i is 0 there, which the test takes for being below the
 * start), otherwise interpolated. So a curve jumps at its second sample. As the cartridge
 * has it, the distance into a step is x - i * step, without the start. */
s32 Curve_Read(const struct Curve *curve, s32 x)
{
    s32 step = (curve->end - curve->start) / (curve->count - 1);
    s32 i = (x - curve->start) / step;
    s32 low;

    if (i <= 0)
        return curve->samples[0];
    if (i >= curve->count)
        return curve->samples[curve->count - 1];
    low = curve->samples[i];
    return low + ((curve->samples[i + 1] - low) * (x - i * step)) / step;
}
