/* rom:0x107074..0x107298 -- a car's state, its neons and its paint.
 *
 * A car entity's car field is its state block (race_view.c). The functions here
 * compare two of its values, give a block of it back, smooth and bound two
 * others, load the neon colours (garage, Garage_LoadNeons; model spec §8dg)
 * and the body colours from the cars' table at sCarModels (rom:0x7848A0)
 * (eighteen records of 0x4C, model spec), and turn a vector by an angle with
 * 64-bit products. Readings by the code. */
#include "global.h"
#include "entity.h"
#include "car_state.h"
#include "car_data.h"
#include "cars.h"
#include "memory.h"
#include "palette.h"
#include "link_exchange.h"
#include "race.h"

#define PLAYERS         1
#define PITCH_MAX       0x10000     /* the body's lean on its springs, in 1/256ths of a unit */
#define ROLL_MAX        0xF844      /* of angle */

/* rom:0x107074 -- the engine against its shift speed (shift_hint.c's
 * Car_GetShiftHint reads the same words): 0 while the engine's turn (engineSpeed) is
 * within 199 of the shift speed (shiftSpeed), else the sign of their
 * difference (Hud_SetTachometer reads it). */
s32 Car_CompareShiftSpeed(struct Entity *entity)
{
    struct CarState *car = entity->car;
    s32 difference = car->engineSpeed - car->shiftSpeed;
    s32 distance = difference;

    if (difference < 0)
        distance = -difference;
    if (distance <= 199)
        return 0;
    if (difference < 0)
        return -1;
    return 1;
}

/* rom:0x1070A8 -- does nothing; each race mode's set-up, a new game and the
 * lobby call it. */
void Race_SetUpHook(s32 unused)
{
}

/* rom:0x1070AC -- the atlas block freed and forgotten, when there is one. */
void Atlas_Free(void)
{
    if (gAtlasBlock[0] != NULL)
    {
        Memory_Free(gAtlasBlock[0]);
        gAtlasBlock[0] = NULL;
    }
}

/* rom:0x1070C8 -- the player's neons put in the palette: five colours of
 * the chosen neon, or black when it is off (always off in a link race). */
void Garage_LoadNeons(void *car)
{
    s32 neon = -1;
    const u16 *colours;

    if (!gLinkMode)
    {
        neon = gPlayerNeons[gPlayerIndex];
        if (neon < 0)
            neon = 0;
        if (neon > 7)
            neon = 7;
        neon--;
    }
    if (neon < 0)
    {
        for (neon = NEON_FIRST; neon <= NEON_LAST; neon++)
            Palette_WriteEntry(neon, 0, 0, 0);
    }
    else
    {
        colours = &sNeonPalettes[neon][NEON_SHADE];
        Palette_LoadRun(NEON_FIRST, colours, NEON_COLOURS);
        Palette_CopyToShadow(NEON_FIRST, colours, NEON_COLOURS);
    }
}

/* rom:0x10713C -- each player's paint put in the palette's shadow from
 * entry 0xD0: sixteen colours of its car's row. */
void Palette_LoadPlayerPaints(void)
{
    s32 i;

    for (i = 0; i < PLAYERS; i++)
        Palette_CopyToShadow(PAINT_FIRST + i * 16,
                     &sPaintColours[(sCarModels[gPlayerCars[i]].paintRow << 8)
                                        + (gPlayerPaints[i] << 4)], 16);
}

/* rom:0x107194 -- the car's staged rim block given back. */
void Car_FreeRims(struct Entity *entity)
{
    struct CarState *car = entity->car;

    if (car != NULL && car->rims != NULL)
    {
        Memory_Free(car->rims);
        car->rims = NULL;
    }
}

/* rom:0x1071B8 -- the car's two tilts eased a quarter of the way towards
 * an eighth of z and x, and bounded. The listing showed it as bytes;
 * nothing calls it. */
void Car_EaseTilt(struct Entity *entity, s32 x, s32 z)
{
    struct CarState *car = entity->car;
    s32 value;

    value = car->tiltX + (((z >> 3) - car->tiltX) >> 2);
    car->tiltX = value;
    car->tiltZ = car->tiltZ + (((x >> 3) - car->tiltZ) >> 2);
    if (value > PITCH_MAX)
        car->tiltX = PITCH_MAX;
    else if (value < -PITCH_MAX)
        car->tiltX = -PITCH_MAX;
    if (car->tiltZ > ROLL_MAX)
        car->tiltZ = ROLL_MAX;
    else if (car->tiltZ < -ROLL_MAX)
        car->tiltZ = -ROLL_MAX;
}

/* rom:0x107204 -- (x, z) turned by angle, with fourteen bits of fraction
 * dropped from 64-bit products. */
void Math_TurnXZ(void *unused, s32 angle, s32 x, s32 z, s32 *outZ, s32 *outX)
{
    s32 cosine = Math_Cos(angle);
    s32 sine = Math_Sin(angle);

    *outX = ((s64)x * cosine + (s64)z * sine) >> 14;
    sine = -sine;
    *outZ = ((s64)x * sine + (s64)z * cosine) >> 14;
}
