/* rom:0x107298..0x107480 -- a car's curve and a few computations around
 * it.
 *
 * A car's state block (race_view.c) holds a curve of ten words from
 * curve, sampled every eighth of its curveRange; Curve_Read reads another
 * kind of curve, with its own bounds. Both interpolate linearly. Around
 * them: a vector turned the other way from car_effects.c's, a test on the
 * context, a ratio through Math_Reciprocal, and the cars' places made
 * distinct. Readings by the code. */
#include "global.h"
#include "entity.h"
#include "car_state.h"
#include "race_data.h"
#include "race.h"
#include "cars.h"

#define LAST_GEAR       7

#define CURVE_STEPS     8

/* rom:0x107298 -- (x, z) turned by -angle, each product's fourteen bits of
 * fraction dropped before the sum. */
void Math_UnturnXZ(void *unused, s32 angle, s32 z, s32 x, s32 *outX, s32 *outZ)
{
    s32 cosine;
    s32 sine;

    angle = -angle;
    cosine = Math_Cos(angle);
    sine = Math_Sin(angle);
    *outX = (s32)(((s64)x * cosine) >> 14) + (s32)(((s64)z * sine) >> 14);
    *outZ = (s32)(((s64)x * -sine) >> 14) + (s32)(((s64)z * cosine) >> 14);
}

/* rom:0x107340 -- the car's curve read at value: 0 beyond its eighth
 * sample, otherwise interpolated between two samples. */
s32 Car_ReadCurve(struct Entity *entity, s32 value)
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

/* rom:0x107398 -- whether the car burns rubber: the context's word at
 * burningRubber for the number the entity starts with (0 to 3), which
 * PlayerCar_Drive sets while four wheels slip. The drift score counts
 * it as sliding. */
u8 Car_IsBurningRubber(void *unused, struct Entity *entity)
{
    if (entity->number <= 3 && gContext->burningRubber[entity->number] != 0)
        return TRUE;
    return FALSE;
}

/* rom:0x1073C4 -- the engine's range over the last gear's ratio, both in
 * sixteenths, scaled by 1/6571: a speed in the last gear. Nothing calls
 * it. */
s32 Car_UnusedTopGearSpeed(struct CarState *car)
{
    return Math_Reciprocal(car->ratio[LAST_GEAR] >> 4) * (car->curveRange >> 4) / 6571;
}

/* rom:0x1073F8 -- the cars' places made distinct: a car sharing a place with
 * one before it is moved one place down, until none share. The places are the
 * results copy's `first` words (0x03005930): reached through the structure,
 * the second car's place is built as (j * 4 + 0x20) + gResultsCopy
 * (0x03005910), the structure's address worked out from the field's literal,
 * as in the cartridge; through an array of its own at 0x03005930 neither that
 * address nor the stack slot for the count comes out. */
void Results_SeparatePlaces(void)
{
    bool32 moved;
    s32 i;
    s32 j;

    do
    {
        moved = FALSE;
        for (i = 0; i < gOpponentCount; i++)
        {
            for (j = i + 1; j < gOpponentCount + 1; j++)
            {
                if (gResultsCopy.first[i] == gResultsCopy.first[j])
                {
                    gResultsCopy.first[j] = gResultsCopy.first[i] + 1;
                    moved = TRUE;
                }
            }
        }
    } while (moved);
}
