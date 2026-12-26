/* rom:0x1047F4..0x104B80 -- an opponent's speed adjusted to the car it
 * races against, and the car's drive force table worked out before a
 * race.
 *
 * During a race (RACE_RUNNING) and only in the race kinds
 * Race_IsCircuit and Race_IsDrag pick, an opponent's speed is scaled by the
 * gap between the two cars' places in the race (their states' place, kept by
 * Race_KeepCarPlace) and by the difficulty (gDifficulty, 0x030057B4), from
 * tables of one word a difficulty; their laps left (lapsLeft) are compared too.
 * asm/car_drive_to_aim.s passes the two car states (the player's first), which
 * names both fields. A sprint and a lap knock-out are neither kind: their opponents get
 * half their throttle, whatever the difficulty and the places.
 *
 * In metres: an opponent in front of the player loses a 16th of its drive every 51 m, up to
 * half. One behind gains next to nothing: a step of `level` every 51 m, from the third, times
 * the gain, over 256. The gains' table has 13 rows of 12.8 m and the row is not held to them.
 * The level is still 0 over most of the 13, so past about 190 m of lead the rows read are the
 * words that follow: the other tables of car_driving.c, up to 9 percent more, then, for a row
 * at about 885 m, sUnusedCurve's address, which gives five times the drive at the normal
 * difficulty. In a drag, whose gains stand just before it, that row comes at about 355 m. Seen
 * on mGBA (scripts/predict_opponents_drive.py has the rule).
 *
 * Before a race, Race_BracketPhase fills the context's table at driveForces
 * with the car's drive force at twenty speeds: at each, the gearbox
 * (gearbox.c's Gearbox_Shift) is run seven times to settle the gear,
 * the torque curve read at the engine speed (car_curves.c's
 * Car_ReadCurve, inlined), scaled by 0x9999, the gear's ratio, the
 * handling record's driveFactor and 1.0, all in 1/32768ths through 64-bit
 * products, and the engine speed times 16 taken off. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "car_data.h"
#include "cars.h"
#include "race.h"

#define LEVEL_MAX       8
#define LAP_BEHIND      0x4CCC      /* 1.2 in 1/16384ths */

/* rom:0x1047F4 -- half the speed, scaled for the race kind and the
 * difficulty, then pushed on when driver's place is the lower (by the
 * band of range, when both have as many laps left) or held back when it
 * is not, past the race's first 50 counts; 0 outside a race. */
s32 CatchUp_ScaleSpeed(void *unused0, struct CarState *driver, void *unused2,
                       struct CarState *other, s32 speed, s32 range)
{
    s32 level = range >> 12;
    const s32 *gains;
    const s32 *boosts;
    s32 gap;

    speed >>= 1;
    if (gRacePhase == RACE_RUNNING)
    {
        gains = sCatchUpSpeedGains;
        if (Race_IsCircuit())
        {
            speed = speed * sCatchUpScales[gDifficulty] / 0x4000;
            boosts = sCatchUpGains;
        }
        else if (Race_IsDrag())
        {
            speed = speed * sDragCatchUpScales[gDifficulty] / 0x4000;
            boosts = sDragCatchUpGains;
            gains = sDragCatchUpSpeedGains;
        }
        if (Race_IsCircuit() || Race_IsDrag())
        {
            gap = driver->place - other->place;
            if (gap < 0)
            {
                s32 push = boosts[gDifficulty] * -gap;

                if (driver->lapsLeft == other->lapsLeft)
                {
                    s32 band = (range - push) >> 10;

                    level -= 2;
                    if (level < 0)
                        level = 0;
                    if (level > LEVEL_MAX)
                        level = LEVEL_MAX;
                    speed += (gains[band] * level >> 8) * speed / 0x4000;
                }
                else if (driver->lapsLeft < other->lapsLeft)
                {
                    speed = speed * LAP_BEHIND / 0x4000;
                }
            }
            else if (gFramesSinceRaceStart > 50)
            {
                if (driver->lapsLeft == other->lapsLeft)
                {
                    level = ~level;
                    if (level < 0)
                        level = 0;
                    if (level > LEVEL_MAX)
                        level = LEVEL_MAX;
                    speed -= speed * level >> 4;
                }
                else if (driver->lapsLeft > other->lapsLeft)
                {
                    speed /= 2;
                }
            }
        }
        return speed;
    }
    return 0;
}

#define CURVE_STEPS     8
#define SPEEDS          20
#define SETTLE_PASSES   7
#define TABLE_END       ((s32)0xFFF60000)

/* a times b, both in 1/32768ths, through a 64-bit product. */
#define Q15_MUL(a, b)   (((s64)(a) * (b)) >> 15)
#define Q15_ONE         0x8000      /* 1.0 */

/* The car's curve read at value: car_curves.c's Car_ReadCurve, inlined. */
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

/* rom:0x10497C -- the car's drive force at twenty speeds, one step of the
 * top gear's speed range apart, into the context's table; the car left in
 * neutral at its lowest engine speed. The scale is a local set at the top
 * (agbcc then reloads it as a constant inside the loop, as the cartridge
 * does), and the curve's value and the force are two variables: one
 * reused for both takes the cartridge's two registers into one. */
void Race_BracketPhase(struct World *world, struct Entity *entity)
{
    struct CarState *state = entity->car;
    const struct CarHandling *handling = &sCarHandling[entity->carModel];
    struct CarState *car = state;
    s32 scale = 0x9999;
    s32 step;
    s32 ratio;
    s32 i;

    gContext->speedTableStart = 0;
    gContext->speedTableCount = SPEEDS + 1;
    gContext->speedTable = gContext->driveForces;
    {
        s32 product = Math_Reciprocal(car->ratio[handling->gears]) * car->curveRange;
        s32 low = product << 6;

        step = ((product << 7) + low) << 1;
    }
    gContext->speedTableRange = step / 256;
    step /= SPEEDS;
    for (i = 0; i < SPEEDS; i++)
    {
        s32 speed = step * i;
        s32 pass;
        s32 torque;
        s32 force;

        gRacePhase = RACE_COUNTDOWN;
        car->gear = 1;
        for (pass = 0; pass < SETTLE_PASSES; pass++)
        {
            car->shiftDelay = 0;
            ratio = state->ratio[car->gear];
            car->engineSpeed = (s32)(((s64)speed * ratio) >> 30) / 6;
            Gearbox_Shift(world, entity);
        }
        gRacePhase = RACE_HELD;
        if (car->engineSpeed > car->curveRange)
            car->engineSpeed = car->curveRange;
        if (car->engineSpeed < handling->idleSpeed)
            car->engineSpeed = handling->idleSpeed;
        torque = ReadCurve(entity, car->engineSpeed);
        force = (s32)Q15_MUL(Q15_MUL(Q15_MUL(scale * torque, ratio), handling->driveFactor),
                             Q15_ONE);
        force -= car->engineSpeed * 16;
        gContext->driveForces[i] = force;
    }
    gContext->driveForces[i] = TABLE_END;
    car->gear = 1;
    car->engineSpeed = handling->idleSpeed;
}
