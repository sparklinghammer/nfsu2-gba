/* rom:0x11A4FC..0x11A628 -- small tests of the traffic: a place near one of
 * the four racing cars, the vehicles passed to their routine, and a row of
 * bit tests chosen by the race; then five empty hooks and one answering 0.
 * The traffic's records are gTrafficRecords (0x030063C0) (traffic.c).
 * Readings by the code. */
#include "global.h"
#include "world.h"
#include "race.h"
#include "track.h"

extern u8 gBitTestRow;                      /* the row of bit tests */

#define RACING_CARS     4
#define TRAFFIC_SLOTS   8
#define FIRST_MASK      0
#define FIRST_VALUE     1
#define SECOND_MASK     2
#define SECOND_VALUE    3
#define GATE_EIGHT_ROWS 3       /* the races Race_IsDrag picks use the rows 3 further on */

/* rom:0x11A4FC -- whether a place is within the level's distance of one
 * of the four racing cars. */
bool32 Traffic_IsNearRacingCar(struct World *world, struct Entity *entity)
{
    u8 i;

    for (i = 0; i < RACING_CARS; i++)
    {
        struct Entity *car = &world->entities[i];
        s32 dx = (entity->x - car->x) >> 8;
        s32 dz = (entity->z - car->z) >> 8;

        if ((u32)(dx * dx + dz * dz) <= gTrafficDistance)
            return TRUE;
    }
    return FALSE;
}

/* rom:0x11A550 -- every vehicle running or thrown passed to its routine. */
void Traffic_RunVehicles(struct World *world)
{
    s32 i;

    for (i = 0; i < TRAFFIC_SLOTS; i++)
    {
        struct Entity *vehicle = gTrafficRecords[i];

        if (vehicle != NULL && (vehicle->state == 1 || vehicle->state == 3))
            Entity_TakeGround(world, vehicle);
    }
}

/* rom:0x11A584 -- the row of bit tests, three further on in the races
 * Race_IsDrag picks. */
void BitTests_SetRow(void *unused, s32 row)
{
    if (Race_IsDrag())
        gBitTestRow = row + GATE_EIGHT_ROWS;
    else
        gBitTestRow = row;
}

/* rom:0x11A5AC -- test number of the current row: both values match
 * their masked patterns. */
bool32 BitTests_Match(u16 first, u16 second, u16 test)
{
    if ((first & sBitTests[gBitTestRow][test][FIRST_MASK])
            == sBitTests[gBitTestRow][test][FIRST_VALUE]
        && (second & sBitTests[gBitTestRow][test][SECOND_MASK])
            == sBitTests[gBitTestRow][test][SECOND_VALUE])
        return TRUE;
    return FALSE;
}

/* rom:0x11A5F8 -- a row, three further on in the races
 * Race_IsDrag picks. */
s32 BitTests_ShiftRow(s32 row)
{
    if (Race_IsDrag())
        return row + GATE_EIGHT_ROWS;
    return row;
}

/* rom:0x11A610, 0x11A614, 0x11A618, 0x11A61C, 0x11A620 (hidden in padding
 * the listing took for data) */
void BitTests_UnusedEmpty1(void)
{
}

void BitTests_UnusedEmpty2(void)
{
}

void BitTests_UnusedEmpty3(void)
{
}

void BitTests_UnusedEmpty4(void)
{
}

void BitTests_UnusedEmpty5(void)
{
}

/* rom:0x11A624 (hidden) */
s32 BitTests_UnusedZero(void)
{
    return 0;
}
