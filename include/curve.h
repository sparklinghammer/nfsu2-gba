/* A curve read between evenly spaced samples (curve.c). */
#ifndef GUARD_CURVE_H
#define GUARD_CURVE_H

struct Curve
{
    s32 count;                  /* +0x00 */
    s32 start;                  /* +0x04 */
    s32 end;                    /* +0x08 */
    const s32 *samples;         /* +0x0C */
};

/* The player's car's, by the slip (src/data/car_driving.c). */
extern const struct Curve sYawDampingCurve;
extern const struct Curve sRearSideGripCurve;

#endif /* GUARD_CURVE_H */
