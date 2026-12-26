/* rom:0x118D60..0x119228 -- the scoring of a points race: its time limit
 * and its counters set at the start, and the frame that counts the points.
 *
 * The points are counted in gUnbankedPoints (0x03006378) while the car
 * slides, multiplied by gDriftMultiplier (0x0300636C) (1 to 5) when they are
 * banked into the score gRaceScore (0x03006384) (capped at 999,999, the HUD's
 * six digits). The time limit gTimeLimit (0x03006368) is the one the HUD
 * counts down (hud_items.c). Drift_ScoreFrame (0x08118F04) counts the
 * points; the banking that follows it is drift_bank.c. Readings by the
 * code. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "race.h"
#include "cars.h"
#include "career.h"
#include "game_state.h"
#include "iwram_routines.h"

/* The waits are counted in gRaceFrames, which the screen's interrupt advances (frame_tick.c), so
 * the frame reads it while it runs: one or two counts past the frame before's end, and now and then
 * a count later for the slide than for the multiplier (scripts/drift_model.py). */
extern s32 gMultiplierWait;                 /* a frame the multiplier waits for */
extern s32 gSlideWait;                      /* a frame the slide waits for */
extern u8 gDriftState;                      /* bit 0 started, bit 1 sliding */

/* rom:0x118D60 -- the time limit: the career event's, or the circuit's
 * times the laps, times 60 (the HUD reads it in hundredths of a
 * second: 150 is 1:30); the multiplier back to 1 and the counters
 * cleared. Records 9 to 32 only: another leaves the limit unset. */
void Race_SetTimeLimit(struct World *world)
{
    s32 limit;

    if (gContext->careerRace)
    {
        s32 event = sModeEvents[gCareerMode][MODE_FIRST_EVENT] + gEventIndex;

        limit = sTimeLimits[event];
    }
    else
    {
        switch (gCircuitRecord)
        {
        case 9:
        case 10:
            limit = sTrackTimeLimits[0];
            break;
        case 11:
        case 12:
            limit = sTrackTimeLimits[1];
            break;
        case 13:
        case 14:
            limit = sTrackTimeLimits[2];
            break;
        case 15:
        case 16:
            limit = sTrackTimeLimits[3];
            break;
        case 17:
        case 18:
            limit = sTrackTimeLimits[4];
            break;
        case 19:
        case 20:
            limit = sTrackTimeLimits[5];
            break;
        case 21:
        case 22:
            limit = sTrackTimeLimits[6];
            break;
        case 23:
        case 24:
            limit = sTrackTimeLimits[7];
            break;
        case 25:
        case 26:
            limit = sTrackTimeLimits[8];
            break;
        case 27:
        case 28:
            limit = sTrackTimeLimits[9];
            break;
        case 29:
        case 30:
            limit = sTrackTimeLimits[10];
            break;
        case 31:
        case 32:
            limit = sTrackTimeLimits[11];
            break;
        }
    }
    limit *= gLapsChosen;
    gTimeLimit = limit * 60;
    gDriftMultiplier = 1;
    gRaceScore = 0;
    gUnbankedPoints = 0;
    gMultiplierWait = gRaceFrames;
    gSlideWait = gRaceFrames;
    gDriftState = 0;
}

extern s32 gDriftLastHeading;               /* the car's heading at the last frame */

s32 Iwram_Call2(u32 routine, s32 a, s32 b);     /* an IWRAM routine called by its index */

#define STARTED         0x01
#define SLIDING         0x02
#define POINTS_MAX      9999
#define TOP_MULTIPLIER  5
#define KEEP_FRAMES     15      /* a slide lasts that long after it stops */
#define MULTIPLIER_FRAMES 90    /* the multiplier falls by one when no slide for that long */
#define SLIDE_START     0xE2    /* about 5 degrees */
#define TURN_ENOUGH     63
#define SLIDE_MAX       0x400

/* The points banked at a slide's end: the score grows by them times the
 * multiplier. */
static inline void Points_BankSlide(void)
{
    s32 score;
    s32 *total;

    /* matching: the two arms are the same; the cartridge keeps the
     * constant of their test, which the compiler loads and drops once
     * it has merged them (0x0811902C). The points' address is copied
     * for the clear after the join (adds r4, r2, #0 at 0x0811902E).
     * The score's address is one register from the arm's load to the
     * clamp's store (ldr r2 at 0x08119030, str r0, [r2, #0] at
     * 0x08119042): the pointer set in each arm; through the global,
     * gcse makes the address in each arm and a copy across the join.
     * The sum is made in the loaded score's register (adds r1, r1, r3
     * at 0x08119034): the load and the add written apart. The new
     * score crosses the join in r1 (cmp r1, r0 at 0x0811903E). */
    if (gUnbankedPoints * gDriftMultiplier > BIG_SLIDE)
    {
        total = &gRaceScore;
        score = *total;
        score += gUnbankedPoints * gDriftMultiplier;
    }
    else
    {
        total = &gRaceScore;
        score = *total;
        score += gUnbankedPoints * gDriftMultiplier;
    }
    *total = score;
    gUnbankedPoints = 0;
    if (score > SCORE_MAX)
        *total = SCORE_MAX;
}

/* The points banked when they pass 9,999: the same, written apart, the
 * points cleared again once the score is clamped. */
static inline void Points_BankFull(u8 multiplier)
{
    /* matching: the two arms are the same, as above; the test reads the
     * multiplier passed, the arms the global again, which the cartridge
     * reloads and multiplies a second time (ldrb r0, [r6, #0] at
     * 0x0811916A); both clears store the same zero (0x08119178 and
     * 0x08119182) */
    if (gUnbankedPoints * multiplier > BIG_SLIDE)
    {
        gRaceScore += gUnbankedPoints * gDriftMultiplier;
        gUnbankedPoints = 0;
        if (gRaceScore > SCORE_MAX)
            gRaceScore = SCORE_MAX;
        gUnbankedPoints = 0;
    }
    else
    {
        gRaceScore += gUnbankedPoints * gDriftMultiplier;
        gUnbankedPoints = 0;
        if (gRaceScore > SCORE_MAX)
            gRaceScore = SCORE_MAX;
        gUnbankedPoints = 0;
    }
}

/* rom:0x118F04 -- a frame of the car's points: a slide starts when the car
 * moves more than about 5 degrees off its heading above the kind's speed;
 * while it lasts, points grow with the square of the speed and the angle;
 * they are banked at 9,999 or when the slide ends, and the multiplier
 * rises with the points of the slide. Kind 3 is the only one used. */
void Drift_ScoreFrame(struct World *world, struct Entity *entity)
{
    struct CarState *car = entity->car;
    struct RigidBody *body = &car->body;
    s32 kind = 3;
    s32 slide;
    u8 level;

    slide = Math_Abs(Angle_ShortestTurn(entity->heading >> 8,
                                      Iwram_Call2(ANGLE_ROUTINE, body->velocity.x >> 8,
                                                   body->velocity.z >> 8)));
    if (car->lapsLeft == 0)
    {
        gDriftLastHeading = entity->heading;
        return;
    }
    if (car->speed >= sDriftSlideSpeeds[kind])
        gMultiplierWait = gRaceFrames + MULTIPLIER_FRAMES;
    if (gSettings[0] != 0 && gMultiplierWait - gRaceFrames < 0)
    {
        gMultiplierWait = gRaceFrames + MULTIPLIER_FRAMES;
        if (gDriftMultiplier > 1)
            gDriftMultiplier--;
    }

    if (!(gDriftState & STARTED))
    {
        gDriftState |= STARTED;
    }
    else
    {
        /* not the first frame: the slide is followed and scored (the
           first frame only marks the start and goes to the end) */
        if (gDriftState & SLIDING)
        {
            if (!((Math_Abs((gDriftLastHeading >> 8) - (entity->heading >> 8)) > TURN_ENOUGH
                   || Car_IsBurningRubber(world, entity))
                  && car->speed >= sDriftSlideSpeeds[kind]))
            {
                if (gSlideWait - gRaceFrames < 0)
                {
                    Points_BankSlide();
                    gDriftState &= ~SLIDING;
                    gDriftLastHeading = entity->heading;
                    return;
                }
            }
            else
            {
                gSlideWait = gRaceFrames + KEEP_FRAMES;
            }
        }
        else if (Car_IsBurningRubber(world, entity) && car->speed >= sDriftSlideSpeeds[kind]
                 && slide > SLIDE_START)
        {
            gDriftState |= SLIDING;
            gSlideWait = gRaceFrames + KEEP_FRAMES;
            gMultiplierWait = gRaceFrames + MULTIPLIER_FRAMES;
        }

        if (gDriftState & SLIDING)
        {
            s32 speed = car->speed / SPEED_UNIT;
            s32 reference = sDriftReferenceSpeeds[kind] / SPEED_UNIT;
            s32 degrees = slide * 360 >> 14;
            s32 gain = (speed * speed << 8) / (reference * reference);

            if (car->gear != 0)
            {
                gain = gain * degrees * 3 / 172;
                if (slide > SLIDE_MAX)
                    slide = SLIDE_MAX;
                gain = slide * gain;
                gain >>= 9;
                gUnbankedPoints += (gain * 120 / gFrameRate) >> 10;
                if (gUnbankedPoints > POINTS_MAX)
                {
                    Points_BankFull(gDriftMultiplier);
                }
                for (level = TOP_MULTIPLIER; level > gDriftMultiplier; level--)
                {
                    if (gUnbankedPoints >= sDriftMultiplierPoints[kind][level])
                    {
                        gDriftMultiplier = level;
                        break;
                    }
                }
            }
        }
    }
    gDriftLastHeading = entity->heading;
}
