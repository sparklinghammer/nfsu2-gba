/* CAR GRADE: four stars in the garage for how far a car is built (augmented build only;
 * scripts/build_augmented.py).
 *
 * The rule is the makers', from Career_GradeCar, which nothing calls: the grade is the level
 * of the best thing fitted, 0 to 3, and 4 once everything is at its highest. Theirs cannot
 * give 4, and reads the underground mode's car alone. It wants ten full looks and grades
 * nine; it asks a level 3 of the prizes of the mini-games, which have one level; it counts
 * nine packages of the thirty-eight; and the steps of its looks are of an older order, the
 * vinyls' standing for the roof scoops, which stop far below. Here:
 * - a look's steps are the ones the garage uses (sPartLevelSteps), as in the game's other
 *   grade, the RIDE STYLE of PLAYER STATS (Car_GradeParts), which counts looks only;
 * - as there, the paint and the window tint do not count: no colour is better than another;
 * - what the garage does not let a car change is not asked of it. */
#include "global.h"
#include "career.h"
#include "cars.h"
#include "front_end.h"
#include "game_state.h"
#include "link_exchange.h"
#include "pages.h"
#include "pictures.h"
#include "screens.h"
#include "extras.h"

#define GRADE_TOP           3
#define GRADE_FULL          4           /* nothing better to fit */
#define STARS               GRADE_FULL

#define FIRST_ROW_NO_LOOKS  16          /* the last two cars of the list, whose VISUAL is grey */

#define STAR_SIDE           16
#define STAR_STEP           13          /* the stars' points overlap */
#define STARS_X             184         /* right of the cars, below the texts */
#define STARS_Y             52
#define STAR_EDGE           0x2F        /* its outline's colour, black */
#define STAR_UNLIT          0x33        /* a dark grey */

void Garage_DrawCarPanel(struct World *world);

/* Whether the garage lets a car change a look that counts. */
static bool32 Look_Counts(s32 car, s32 look)
{
    if (look == LOOK_PAINT || look == LOOK_TINT)
        return FALSE;
    if (car == sGarageListCars[FIRST_ROW_NO_LOOKS]
        || car == sGarageListCars[FIRST_ROW_NO_LOOKS + 1])
        return FALSE;
    return look > LOOK_SIDE_SKIRT || !Car_HasNoBodyKit(car);
}

/* The step of the catalogue that a look's level belongs to, 0 to 3. */
static s32 Look_GetGrade(s32 look, s32 level)
{
    const u8 *steps = sPartLevelSteps[look];

    if (level > steps[0] + steps[1])
        return GRADE_TOP;
    if (level > steps[0])
        return 2;
    return level > 0;
}

/* A car's grade, 0 to GRADE_FULL. */
s32 Grade_GetCar(s32 car)
{
    const struct CarProfile *profile = &gCarProfiles[car];
    bool32 full = TRUE;
    s32 best = 0;
    s32 grade;
    s32 i;

    for (i = 0; i < LOOK_COUNT; i++)
    {
        if (!Look_Counts(car, i))
            continue;
        grade = Look_GetGrade(i, profile->partLevels[i]);
        if (grade < GRADE_TOP)
            full = FALSE;
        if (grade > best)
            best = grade;
    }
    for (i = 0; sFieldMaxLevels[i] != 0; i++)       /* the packages and the prizes */
    {
        grade = profile->packageLevels[i];
        if (grade < sFieldMaxLevels[i])
            full = FALSE;
        if (grade > best)
            best = grade;
    }
    return full ? GRADE_FULL : best;
}

/* The game's star `grade` times, then the same without its light. On mGBA the four take a tenth
 * of the garage's frames, when the switch is on. */
static void Stars_Draw(struct World *world, s32 grade)
{
    const u8 *star = sAssetStore + sPictureDirectory[PICTURE_DONE].offset;
    u8 unlit[STAR_SIDE * STAR_SIDE];
    s32 x = STARS_X;
    s32 i;

    for (i = 0; grade < STARS && i < STAR_SIDE * STAR_SIDE; i++)
        unlit[i] = star[i] == 0 || star[i] == STAR_EDGE ? star[i] : STAR_UNLIT;
    for (i = 0; i < STARS; i++)
    {
        if (i < grade)
            Picture_DrawWithFlags(world, PICTURE_DONE, x, STARS_Y);
        else
            Picture_DrawKeyed(SHOWN_PAGE + STARS_Y * gDrawPages.width + x, gDrawPages.width,
                              unlit, STAR_SIDE, STAR_SIDE, 0);
        x += STAR_STEP;
    }
}

/* In place of Garage_Run's Garage_DrawCarPanel: the stars too, for a car that the player
 * owns, on the list, its menu and its looks. The car is the list's row's: gCurrentCar stays
 * the one before while a locked car hides behind its question mark. Nothing is drawn while
 * the list moves, as for its arrows. A look being tried counts once it is fitted. */
void Grade_DrawCarPanel(struct World *world)
{
    s32 car = sGarageListCars[gCarListRow];

    Garage_DrawCarPanel(world);
    if (!EXTRA(EXTRA_GRADE) || gLinkMode != LINK_NONE || Car_GetLockState(car) != CAR_OWNED)
        return;
    if (gContext->garageMode != PANEL_LIST || gContext->garageWait < 0)
        Stars_Draw(world, Grade_GetCar(car));
}
