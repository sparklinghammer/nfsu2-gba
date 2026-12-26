/* The races' settings of the EXTRAS menu (augmented build only; scripts/build_augmented.py):
 * the difficulty, the heavy traffic, CATCH UP, which the custom race shows and nothing
 * reads, and the second engine.
 *
 * They are for the races that the player sets up; of them the career has the second
 * engine alone, which is only heard. The races over the link have none, as the two
 * consoles must work out the same race, and the editor's race has its own fields (editor.c). */
#include "global.h"
#include "car_state.h"
#include "career.h"
#include "cars.h"
#include "fixed_math.h"
#include "front_end.h"
#include "game_state.h"
#include "link_exchange.h"
#include "model_numbers.h"
#include "race.h"
#include "screens.h"
#include "track.h"
#include "world.h"
#include "editor.h"
#include "extras.h"

extern u32 gVehicleKinds;                   /* the kinds of vehicle drawn from (traffic.c) */
s32 CatchUp_ScaleSpeed(void *unused0, struct CarState *driver, void *unused2,
                       struct CarState *other, s32 speed, s32 range);

#define DIFFICULTY_DEFAULT  1           /* gDifficulty's */
#define DIFFICULTY_HARD     2

#define LEVEL_HEAVY         3           /* sTrafficLevels' fourth row, eight vehicles */
#define VEHICLE_KINDS       11          /* sVehicleModels' rows */

#define EVENT_SCALE_MORE    0x10        /* Career_TranslateMode's */

#define ENGINE_TUNED        21          /* the effect, beside 20 */

/* The game's seven vehicles, and one that it holds and never shows: a picture, then a
 * mesh. Traffic_Spawn reads this table in place of sTrafficVehicleModels. It takes the row
 * of the race's frame number, and the heavy traffic comes every 30 frames: with 8 rows only
 * the even ones, or the odd ones, would come. 11 has no divisor in common with 30. */
const u16 sVehicleModels[VEHICLE_KINDS][2] =
{
    { 744, MODEL_AMBULANCE },
    { 745, MODEL_BUS },
    { 746, MODEL_SALOON },
    { 747, MODEL_FIRE_ENGINE },
    { 748, MODEL_HATCHBACK },
    { 749, MODEL_DELIVERY_VAN },
    { 750, MODEL_PICKUP },
    { 751, MODEL_SPORT_UTILITY },
    { 746, MODEL_SALOON },
    { 748, MODEL_HATCHBACK },
    { 751, MODEL_SPORT_UTILITY },
};

/* EXTRAS's order, the cartridge's own difficulty first. */
static const u8 sDifficulties[] = { DIFFICULTY_DEFAULT, 0, DIFFICULTY_HARD };

/* The throttle of the editor's opponents by their field, in fifths; HARD too gives one more. */
static const u8 sOpponentSpeeds[] = { 5, 4, 5, 6 };

/* The editor's race: the difficulty and CATCH UP of its fields, and its opponents' strength,
 * the event's own. A drift has no opponents, and next to no engine for them: a race of another
 * type made from one has the custom race's. */
static void Races_ApplyEditor(void)
{
    gDifficulty = FIELD(FIELD_DIFFICULTY);
    gCatchUpOption = FIELD(FIELD_CATCH_UP);
    gDriveScale = EVENT[EVENT_DRIVE_SCALE] + EVENT_SCALE_MORE;
    gForcedPartLevel = EVENT[EVENT_PART_LEVEL];
    if (EVENT[EVENT_TYPE] == EVENT_TYPE_DRIFT && !Race_IsDrift())
    {
        gDriveScale = CUSTOM_DRIVE_SCALE;
        gForcedPartLevel = CUSTOM_PART_LEVEL;
    }
}

/* The editor's Opponent 1 to 3: slow, as in the event, or fast. The race's opponents are the
 * fields that are not 0, in their order; `other` is the car of one of them. */
static s32 Races_ScaleOpponent(const struct CarState *other, s32 speed)
{
    s32 field = FIELD_OPPONENT_1 - 1;
    s32 car = 0;

    do
    {
        do
            field++;
        while (field < FIELD_OPPONENT_3 && FIELD(field) == 0);
        car++;
    } while (field < FIELD_OPPONENT_3 && gShownScreen.entities[car].car != other);
    return speed * sOpponentSpeeds[FIELD(field)] / 5;
}

/* In place of Race_SetUpFromContext's Settings_Apply, which a link race does not call. What
 * the makers' editor sets is for its own race: any other puts it out of use, or a career's
 * rivals would be easier to catch and its drifts would keep their multiplier, and the
 * points won so are saved. */
void Races_ApplySettings(void)
{
    if (EDITOR_IS_RACE())
    {
        Races_ApplyEditor();
        return;
    }
    gSettings[SETTING_TUNING] = 1;
    if (gContext->careerRace == 0 && EXTRA(EXTRA_DIFFICULTY) != 0)
        gDifficulty = sDifficulties[EXTRA(EXTRA_DIFFICULTY)];
    if (gContext->quickRace)
        gCatchUpOption = 0;                 /* the random race draws it, and shows it nowhere */
}

/* In place of Car_DriveToAim's CatchUp_ScaleSpeed. CATCH UP set to OFF: the other car is
 * given as the leader too, level with itself, so that only the difficulty is left. In a drag
 * the cartridge's HARD is slower than its DEFAULT: EXTRAS's and the editor's are faster by a
 * fifth, as in the circuits. */
s32 Races_ScaleSpeed(void *unused0, struct CarState *driver, void *unused2,
                     struct CarState *other, s32 speed, s32 range)
{
    if (gLinkMode != LINK_NONE || gContext->careerRace != 0)
        return CatchUp_ScaleSpeed(unused0, driver, unused2, other, speed, range);
    if (gCatchUpOption != 0)
    {
        driver = other;
        range = 0;
    }
    if (gRaceMode == MODE_SPRINT)
    {
        gRaceMode = MODE_CIRCUIT;           /* the cartridge leaves a sprint at half throttle */
        speed = CatchUp_ScaleSpeed(unused0, driver, unused2, other, speed, range);
        gRaceMode = MODE_SPRINT;
        return speed;
    }
    if (EDITOR_IS_RACE())
        speed = Races_ScaleOpponent(other, speed);
    if (gDifficulty == DIFFICULTY_HARD && Race_IsDrag())
    {
        gDifficulty = DIFFICULTY_DEFAULT;
        speed = CatchUp_ScaleSpeed(unused0, driver, unused2, other, speed, range) * 6 / 5;
        gDifficulty = DIFFICULTY_HARD;
        return speed;
    }
    return CatchUp_ScaleSpeed(unused0, driver, unused2, other, speed, range);
}

/* In place of Traffic_SetUpLevels, the last call of a race's opening. */
void Races_SetUpLast(void)
{
    /* With a song chosen, the opening does not draw one: over the link the number is drawn
     * here, so that the draws after it are those that the cartridge would make. */
    if (gLinkMode != LINK_NONE)
    {
        if (gContext->raceMusic != 0)
            Random_Next();
    }
    /* The player's car has no parts yet: the garage's are added up, as PlayerCar_SetUp will.
     * The opening's own test of the second engine reads the car too early, and never passes. */
    else if (EXTRA(EXTRA_SOUNDS) != 0 && (Performance_SumGroup(PACKAGES_ENGINE) >> 5) > 1)
        gContext->engineSound = ENGINE_TUNED;
    if (EDITOR_IS_RACE())
        gTimeLimit = FIELD(FIELD_TIME) * 100;   /* a drift's, and a time trial's (editor.c) */
    else if (gLinkMode == LINK_NONE && gContext->careerRace == 0 && EXTRA(EXTRA_TRAFFIC) != 0
             && gTrafficLevel != 0)
        gTrafficLevel = LEVEL_HEAVY;
    Traffic_SetUpLevels();
    if (gLinkMode == LINK_NONE && gContext->careerRace == 0 && EXTRA(EXTRA_TRAFFIC) != 0)
        gVehicleKinds = VEHICLE_KINDS;
}
