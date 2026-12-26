/* rom:0x12B66C..0x12B6EC -- how far the current car is built.
 *
 * In a file of its own: whether it ended shop.c or opened profile_flags.c is
 * not known. The table of steps at sPartLevelSteps (rom:0x78E0DF) is the one
 * Steps_FindStep (profile_flags.c) reads, four bytes a part slot. */
#include "global.h"
#include "cars.h"

#define PART_SLOTS   11
#define GRADED_SLOTS 9          /* slots 6 and 7 are not graded */
#define GRADE_TOP    3
#define GRADE_ALL    4          /* every graded slot at the top grade */

/* rom:0x12B66C -- grades each part slot of the current car against the
 * table: 3 above the first two steps, 2 above the first, 1 above zero,
 * 0 otherwise. Returns the highest grade, or 4 when all nine graded slots
 * are at 3. PLAYER STATS shows it as the
 * ride style (PlayerStats_Draw). */
s32 Car_GradeParts(void)
{
    u8 best = 0;
    u8 topCount = 0;
    s32 i;

    for (i = 0; i < PART_SLOTS; i++)
    {
        u8 grade;

        if (i == 6 || i == 7)
            continue;
        /* matching: the level is read again for each test, not kept in a
         * variable; kept, it moves the registers and the compiler does not
         * reload it for the last test as the cartridge does */
        if (gCarProfiles[gCurrentCar].partLevels[i] > sPartLevelSteps[i][0] + sPartLevelSteps[i][1])
        {
            grade = GRADE_TOP;
            topCount++;
        }
        else if (gCarProfiles[gCurrentCar].partLevels[i] > sPartLevelSteps[i][0])
            grade = 2;
        else if (gCarProfiles[gCurrentCar].partLevels[i] > 0)
            grade = 1;
        else
            grade = 0;
        if (grade > best)
            best = grade;
    }
    if (topCount == GRADED_SLOTS)
        return GRADE_ALL;
    return best;
}
