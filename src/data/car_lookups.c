/* rom:0x78E5EC..0x78E7AC -- small tables read by an index: the packages'
 * highest levels (package_screen.c, performance.c), what a won event is worth
 * (profile_flags.c), the first random generator's word (random.c), the cars'
 * box (car_contacts.c), the parts on trial (player_car.c) and the directions
 * turned by a row (track_queries.c). */
#include "global.h"
#include "car_state.h"
#include "career.h"
#include "cars.h"
#include "fixed_math.h"
#include "screens.h"
#include "track.h"

/* The highest level of each package, in fours: the last of each four is the
 * mini-game's prize, which has only one; two groups have two packages. */
const u8 sFieldMaxLevels[40] =
{
    3, 3, 3, 1, 3, 3, 3, 1, 3, 3,
    3, 1, 3, 3, 3, 1, 3, 3, 1, 3,
    3, 3, 1, 3, 3, 3, 1, 3, 3, 3,
    1, 3, 3, 3, 1, 3, 3, 1, 0, 0,
};

/* The points a won event gives, by career mode. */
const u8 sModeWinPoints[CAREER_MODE_COUNT] =
{
    8, 8, 8, 8, 8,
};

/* What a word's low bit adds. */
const u32 sTwisterMag[2] =
{
    0, 0x8EBFD028,
};

/* The corners of a car's box, x then z: 1.5 to each side in 1/16384ths. */
#define HALF_BOX 0x6000
const s32 sCarBoxCorners[8] =
{
    -HALF_BOX, HALF_BOX,
    HALF_BOX, HALF_BOX,
    HALF_BOX, -HALF_BOX,
    -HALF_BOX, -HALF_BOX,
};

/* The part a trial's slot changes, from slot 9 (Car_GetRatings). */
const s32 sTrialParts[PACKAGES_COUNT] =
{
    PART_CHASSIS,
    PART_ENGINE,
    PART_TURBO,
    PART_NITROUS,
    PART_DRIVETRAIN,
    PART_TIRES,
    PART_BRAKES,
    PART_EXHAUST,
    PART_SUSPENSION,
    PART_CONTROLS,
};

/* The directions one to eight and one to sixteen, each row turned one step
 * further than the row above. */
#define EIGHTHS(row) \
    ((row) + 0) & 7, ((row) + 1) & 7, ((row) + 2) & 7, ((row) + 3) & 7, \
    ((row) + 4) & 7, ((row) + 5) & 7, ((row) + 6) & 7, ((row) + 7) & 7

const u8 sEighthRows[8 * 8] =
{
    EIGHTHS(0), EIGHTHS(1), EIGHTHS(2), EIGHTHS(3),
    EIGHTHS(4), EIGHTHS(5), EIGHTHS(6), EIGHTHS(7),
};

#define FOUR_SIXTEENTHS(first) \
    (first) & 15, ((first) + 1) & 15, ((first) + 2) & 15, ((first) + 3) & 15
#define SIXTEENTHS(row) \
    FOUR_SIXTEENTHS(row), FOUR_SIXTEENTHS((row) + 4), \
    FOUR_SIXTEENTHS((row) + 8), FOUR_SIXTEENTHS((row) + 12)

const u8 sSixteenthRows[16 * 16] =
{
    SIXTEENTHS(0), SIXTEENTHS(1), SIXTEENTHS(2), SIXTEENTHS(3),
    SIXTEENTHS(4), SIXTEENTHS(5), SIXTEENTHS(6), SIXTEENTHS(7),
    SIXTEENTHS(8), SIXTEENTHS(9), SIXTEENTHS(10), SIXTEENTHS(11),
    SIXTEENTHS(12), SIXTEENTHS(13), SIXTEENTHS(14), SIXTEENTHS(15),
};
