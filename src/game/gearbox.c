/* rom:0x1043A8..0x1045D0 -- a car's automatic gearbox.
 *
 * A car's state block (race_view.c) holds the gear engaged at gear (set
 * by car_parts.c's Car_SetState), the engine's speed at engineSpeed, a delay
 * before the next change at shiftDelay and one ratio a gear from ratio; the
 * car's torque curve is read by car_curves.c's Car_ReadCurve. Both are
 * inlined here. An engine's speed is in turns a minute: the wheels' spins summed
 * (512 times a velocity, for the player's car and for the others) times 0x109A and the
 * ratio, over 2^30 and 6, is the turns of a tyre of 34.5 cm rolling at that speed, times
 * the ratio. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "car_data.h"
#include "cars.h"
#include "race.h"

#define CURVE_STEPS     8
#define SHIFT_DELAY     5

/* A car's gear set: car_parts.c's Car_SetState, inlined. */
static inline void SetGear(struct CarState *car, s32 gear)
{
    if (gRacePhase == RACE_HELD)
        return;
    if (car->gear != gear)
    {
        if (car == gShownScreen.entities[gPlayerIndex].car)
        {
            gContext->playerShifted = 1;
            gContext->playerChangedGear = 1;
        }
        car->flameB = 0;
    }
    car->gear = gear;
}

/* The car's curve read at value: car_curves.c's Car_ReadCurve, inlined. Only the top is
 * held: under zero, the wheels turning backwards after a shock, the fields before the
 * curve are read (revBoost first). Seen on mGBA. */
static inline s32 ReadCurve(struct Entity *entity, s32 value)
{
    struct CarState *car = entity->car;
    s32 step = car->curveRange >> 3;
    s32 i = value / step;
    s32 low;

    if (i > CURVE_STEPS)
        return 0;
    low = car->curve[i];
    return low + ((car->curve[i + 1] - low) * (value - i * step)) / step;
}

/* rom:0x1043A8 -- the gear changed when the delay has run out: up from
 * neutral, or past the shifting speed below the top gear (never from
 * reverse); down from the second forward gear (3) or above when the
 * curve, times the ratio, gives more in the gear below at the speed the
 * car would have there. While a launch lasts (launch, set to 15 when
 * the engine reached its top in neutral) only first gear shifts up. */
void Gearbox_Shift(void *unused, struct Entity *entity)
{
    const struct CarHandling *handling = &sCarHandling[entity->carModel];
    struct CarState *car = entity->car;
    s32 engineSpeed = car->engineSpeed;
    s32 gear;

    if (car->shiftDelay > 0)
        return;
    {
        s32 locked = car->launch;

        gear = car->gear;
        if (locked != 0 && gear != 1)
            return;
    }
    if (gear == 1 || (engineSpeed >= car->upshiftSpeed && gear < handling->gears && gear != 0))
    {
        SetGear(car, gear + 1);
    }
    else if (gear > 2)
    {
        s32 lowerSpeed = (s32)(((s64)((car->spinSum >> 8) * 0x109A) * car->ratio[gear - 1]) >> 30)
                         / 6;
        s32 here = ReadCurve(entity, car->engineSpeed) * car->ratio[car->gear];

        if (here < ReadCurve(entity, lowerSpeed) * car->ratio[car->gear - 1])
            SetGear(car, car->gear - 1);
    }
    car->shiftDelay = SHIFT_DELAY;
}
