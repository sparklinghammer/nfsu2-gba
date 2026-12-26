/* rom:0x78E0D4..0x78E5EC -- the parts and looks by level: how far each of a
 * car's fields goes (garage_menu.c), how many a level has (profile_flags.c,
 * part_grade.c), the performance packages' groups and the parts for sale (performance.c). The
 * fields are the profile's partLevels: 5 is the vinyl, 6 the paint, 7 the windows' tint
 * (the LOOK_ numbers). */
#include "global.h"
#include "cars.h"
#include "screens.h"
#include "text_ids.h"

/* The highest choice of each field in the garage. */
const u8 sGarageFieldMaxLevels[11] =
{
    12, 12, 6, 19, 18, 42, 48, 48, 6, 6, 6,
};

/* How many choices each of the four career levels adds to a field. */
const u8 sPartLevelSteps[11][4] =
{
    { 4, 4, 4, 0 },
    { 4, 4, 4, 0 },
    { 2, 2, 2, 0 },
    { 6, 6, 7, 0 },
    { 5, 5, 5, 3 },
    { 10, 10, 10, 12 },
    { 16, 16, 16, 0 },
    { 16, 16, 16, 0 },
    { 2, 2, 2, 0 },
    { 2, 2, 2, 0 },
    { 2, 2, 2, 0 },
};

/* Each group's name, its first part among sPartsForSale, the packages of a
 * level, its levels, and whether a mini-game's prize follows them. */
const struct PackageGroup sPackageGroups[PACKAGES_COUNT] =
{
    { TEXT_UGCAT_EXHAUST, 0, 3, 3, TRUE },            /* PACKAGES_EXHAUST */
    { TEXT_UGCAT_ENGINE, 10, 3, 3, TRUE },            /* PACKAGES_ENGINE */
    { TEXT_UGCAT_DRIVETRAIN, 20, 3, 3, TRUE },        /* PACKAGES_DRIVETRAIN */
    { TEXT_UGCAT_CHASSIS, 30, 3, 3, TRUE },           /* PACKAGES_CHASSIS */
    { TEXT_UGCAT_RIMSTIRES, 40, 2, 3, TRUE },         /* PACKAGES_TIRES */
    { TEXT_UGCAT_TURBO, 47, 3, 3, TRUE },             /* PACKAGES_TURBO */
    { TEXT_UGCAT_SUSPENSION, 57, 3, 3, TRUE },        /* PACKAGES_SUSPENSION */
    { TEXT_UGCAT_BRAKES, 67, 3, 3, TRUE },            /* PACKAGES_BRAKES */
    { TEXT_UGCAT_CONTROLS, 77, 3, 3, TRUE },          /* PACKAGES_CONTROLS */
    { TEXT_UGCAT_NOS, 87, 2, 3, TRUE },               /* PACKAGES_NITROUS */
};

/* ---- the parts for sale. Every part costs the same (PART_PRICE, shop.c).
 * A part's points are the height its group's bar reaches: 30, 30, 30 and the
 * prize's 10 for a group of three, 43, 43 and 14 for a group of two. */

#define PRIZE_GATE 0xFF     /* only a mini-game gives it */

/* A part at a level: its name, a value nothing reads, its points, the
 * profile's field, the level. Level n opens at step 30 * (n - 1). */
#define PART(name, value, points, field, level) \
    { name, value, points, 30 * ((level) - 1), field, level, 1, 0 }
#define PRIZE(name, points, field) \
    { name, 100, points, PRIZE_GATE, field, 4, 1, 0 }

#define LEVEL_OF_THREE(first, second, third, field, level) \
    PART(first, 350, 10 * (level), field, level), \
    PART(second, 250, 10 * (level), (field) + 1, level), \
    PART(third, 100, 10 * (level), (field) + 2, level)
#define GROUP_OF_THREE(first, second, third, prize, field) \
    LEVEL_OF_THREE(first, second, third, field, 1), \
    LEVEL_OF_THREE(first, second, third, field, 2), \
    LEVEL_OF_THREE(first, second, third, field, 3), \
    PRIZE(prize, 10, (field) + 3)

#define GROUP_OF_TWO(first, value1, second, value2, prize, field) \
    PART(first, value1, 14, field, 1), PART(second, value2, 14, (field) + 1, 1), \
    PART(first, value1, 28, field, 2), PART(second, value2, 28, (field) + 1, 2), \
    PART(first, value1, 43, field, 3), PART(second, value2, 43, (field) + 1, 3), \
    PRIZE(prize, 14, (field) + 2)

const struct SaleRecord sPartsForSale[94] =
{
    GROUP_OF_THREE(TEXT_UGAIRINTAKE, TEXT_UGEXHAUST, TEXT_UGHEADERS, TEXT_UGEXHAUSTBONUS, 0),
    GROUP_OF_THREE(TEXT_UGVALVECYLINDER, TEXT_UGSECONDARYSYSTEMS, TEXT_UGFUELSYSTEM,
        TEXT_UGENGINEBONUS, 4),
    GROUP_OF_THREE(TEXT_UGCLUTCHFLYWHEEL, TEXT_UGDRIVESHIFTTRACTION, TEXT_UGGEARING,
        TEXT_UGDRIVETRAINBONUS, 8),
    GROUP_OF_THREE(TEXT_UGWEIGHTREDUCTION, TEXT_UGSTIFFNESS, TEXT_UGREINFORCEMENT,
        TEXT_UGCHASSISBONUS, 12),
    GROUP_OF_TWO(TEXT_UGTIRES, 350, TEXT_UGPERFRIMS, 250, TEXT_UGTIRESRIMSBONUS, 16),
    GROUP_OF_THREE(TEXT_UGTURBOHOUSING, TEXT_UGINTERCOOLER, TEXT_UGBOOSTCONTROL,
        TEXT_UGTURBOBONUS, 19),
    GROUP_OF_THREE(TEXT_UGSHOCKSSPRINGS, TEXT_UGSTABILIZERS, TEXT_UGBUSHINGSMOUNTS,
        TEXT_UGSUSPENSIONBONUS, 23),
    GROUP_OF_THREE(TEXT_UGROTORS, TEXT_UGCALIPERS, TEXT_UGPADS, TEXT_UGBREAKSBONUS, 27),
    GROUP_OF_THREE(TEXT_UGINPUTS, TEXT_UGINSTRUMENTS, TEXT_UGENGINEMANAGEMENT,
        TEXT_UGCONTROLSBONUS, 31),
    GROUP_OF_TWO(TEXT_UGDELIVERY, 250, TEXT_UGOPTIMIZATION, 100, TEXT_UGNOSBONUS, 35),
};
