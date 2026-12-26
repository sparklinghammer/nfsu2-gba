/* rom:0x1134BC..0x113C60 -- the draws packed into the kept state and unpacked
 * from it, the underground mode's state kept and restored, a car of the
 * underground list bought, an event's entry fee and prize, by the level of
 * the current row of draws, and the garage car's grade.
 *
 * The level is where the mode's row of draws ends (new_game.c), one higher
 * while the context's rivalChallenge is set and one lower with easier. The table at
 * sPrizeRecords (0x0878C08C) holds six records: two for draws of kind 0 (from
 * level 6: fee 100, prize 500; below: 100, 750) and four for kind 1 (from
 * levels 16, 11, 6 and 0: fees 200, 200, 200 and 500, prizes 1,000, 2,000,
 * 6,000 and 10,000); the first record whose level is reached gives the
 * answer. Readings by the code. */
#include "global.h"
#include "message_box.h"
#include "car_data.h"
#include "career.h"
#include "save.h"
#include "cars.h"
#include "fixed_math.h"
#include "text_ids.h"

/* The end of a mode's row of draws. matching: no answer after the loop;
 * every row holds its end. */
static inline s32 RowEndOf(u8 mode)
{
    s32 i;

    for (i = 0; i < gContext->drawCount; i++)
        if (gContext->draws[mode][i] == DRAW_END)
            return i;
}

/* The context's byte offset of a member. */
#define OFFSET_OF(type, member) ((u32)&((type *)0)->member)

void *memcpy(void *dest, const void *src, u32 size);  /* newlib's (src/libc/memcpy.c) */
void Draws_Pack(void);
void Draws_Unpack(void);

/* The second twister seeded, as new_game.c's Random2_Seed. */
static inline void Random2_Seed(u32 seed)
{
    s32 i;

    gTwister2Index = 0;
    gTwister2Words[0] = seed | 1;
    for (i = 1; i < TWISTER_WORDS; i++)
        gTwister2Words[i] = gTwister2Words[i - 1] * TWISTER_SEED_STEP;
}

#define DRAW_PLACES 21           /* a row of draws and its end */

/* rom:0x1134BC -- the draws packed into the kept state: their kind and
 * the list's length in one byte, then the four rows at each place in
 * three bytes. */
void Draws_Pack(void)
{
    s32 i;

    gContext->savedDrawCount = gContext->drawCount;
    gContext->savedDrawKind = gContext->drawKind;
    for (i = 0; i < DRAW_PLACES; i++)
    {
        gContext->savedDraws[i].row0 = gContext->draws[0][i];
        gContext->savedDraws[i].row1 = gContext->draws[1][i];
        gContext->savedDraws[i].row2 = gContext->draws[2][i];
        gContext->savedDraws[i].row3 = gContext->draws[3][i];
    }
}

/* rom:0x1135B4 -- the draws unpacked from the kept state. */
void Draws_Unpack(void)
{
    s32 i;

    gContext->drawCount = gContext->savedDrawCount;
    gContext->drawKind = gContext->savedDrawKind;
    for (i = 0; i < DRAW_PLACES; i++)
    {
        gContext->draws[0][i] = gContext->savedDraws[i].row0;
        gContext->draws[1][i] = gContext->savedDraws[i].row1;
        gContext->draws[2][i] = gContext->savedDraws[i].row2;
        gContext->draws[3][i] = gContext->savedDraws[i].row3;
    }
}

/* rom:0x113658 -- the underground mode's state kept in the context's copy
 * (savedValid set, the seed, raceDone, the level, rivalChallenge, the event slots, the
 * car, points and race counts, lastPlaceLosses and the rivals), then
 * Draws_Pack, RecordedBits_Clear and the save written. */
void Underground_KeepState(void)
{
    s32 i;

    gContext->savedValid = 1;
    gContext->savedSeed = gContext->randomSeed;
    gContext->saved03C = gContext->raceDone;
    gContext->savedLevel = gContext->level;
    gContext->savedChallenge = gContext->rivalChallenge;
    gContext->savedEventSlotCount = gContext->eventSlotCount;
    gContext->savedCounts = gContext->underground[0];
    gContext->saved039 = gContext->lastPlaceLosses;
    for (i = 0; i < 8; i++)
    {
        /* matching: both slots reached from the context moved by i slots */
        struct Context *context = gContext;
        u8 *moved = (u8 *)context + i * sizeof(struct EventSlot);
        memcpy(moved + OFFSET_OF(struct Context, savedEventSlots),
               moved + OFFSET_OF(struct Context, eventSlots),
                     sizeof(struct EventSlot));
    }
    for (i = 0; i < 20; i++)
        gContext->savedRivals[i] = gContext->rivals[i];
    Draws_Pack();
    RecordedBits_Clear();
    Save_Write();
}

/* rom:0x11372C -- the underground mode's state restored: the save loaded
 * (which starts the sound driver afresh, and cuts the sound just asked for),
 * then the kept copy given back (the seed again to the second twister),
 * car 14 in the garage, the current car from tradedCar, Draws_Unpack and
 * RecordedBits_Rewind; previousLevel takes the level. */
void Underground_RestoreState(void)
{
    s32 i;

    Save_Load();
    gContext->challengeOdds = 3;
    gContext->randomSeed = gContext->savedSeed;
    Random2_Seed(gContext->randomSeed);
    gContext->raceDone = gContext->saved03C;
    gContext->level = gContext->savedLevel;
    gContext->rivalChallenge = gContext->savedChallenge;
    gContext->eventSlotCount = gContext->savedEventSlotCount;
    gContext->underground[0] = gContext->savedCounts;
    gContext->lastPlaceLosses = gContext->saved039;
    for (i = 0; i < 8; i++)
    {
        /* matching: both slots reached from the context moved by i slots,
         * the source's address taken first */
        struct Context *context = gContext;
        u8 *moved = (u8 *)context + i * sizeof(struct EventSlot);
        void *saved = moved + OFFSET_OF(struct Context, savedEventSlots);

        memcpy(moved + OFFSET_OF(struct Context, eventSlots), saved, sizeof(struct EventSlot));
    }
    for (i = 0; i < 20; i++)
        gContext->rivals[i] = gContext->savedRivals[i];
    gGarageCar = GARAGE_CAR;
    gCurrentCar = gContext->tradedCar;
    Draws_Unpack();
    RecordedBits_Rewind();
    gRivalChallengesInARow = 0;
    gContext->previousLevel = gContext->level;
}

/* rom:0x113858 -- a car of the underground list (its row) asked for:
 * refused with a message (string 0x40) and 1 when it needs a higher level
 * than level; refused (string 0x123) and 2 when the points, plus the
 * value of the car traded in (tradedCar) when trading, fall short of its
 * price; otherwise the purchase is confirmed (string 0x193): 0, or -1 when
 * declined. Nothing calls it.
 */
s32 CarList_TryTakeCar(u8 row, u8 trading)
{
    u32 points;
    u32 price;

    if (sUndergroundCars[sCarListCars[row]].level > gContext->level)
    {
        MessageBox_Show(TEXT_CAR_IS_LOCKED, MESSAGE_NO_LINE, NULL, BOX_FILL, BOX_COLOUR,
                        BOX_COLOUR);
        return 1;
    }
    points = gContext->points;
    price = sUndergroundCars[sCarListCars[row]].price;
    if (trading ? points + sUndergroundCars[gContext->tradedCar].price < price : points < price)
    {
        MessageBox_Show(TEXT_NOT_ENOUGH_CREDITS, MESSAGE_NO_LINE, NULL, BOX_FILL, BOX_COLOUR,
                        BOX_COLOUR);
        return 2;
    }
    if (MessageBox_Confirm(TEXT_SURE_PURCHASE_CAR, MESSAGE_NO_LINE, NULL, BOX_FILL, BOX_COLOUR,
                           BOX_COLOUR, 0) != 0)
        return 0;
    return -1;
}

/* rom:0x113924 -- the entry fee of the mode's next event. matching: no
 * answer below the last record's level, which is 0 in both kinds. */
s32 Event_GetFee(u8 mode)
{
    u8 level;

    level = RowEndOf(mode);
    if (gContext->rivalChallenge)
        level++;
    if (gContext->easier)
        level--;
    if (gContext->drawKind == 0)
    {
        if (level >= sPrizeRecords[0].level)
            return sPrizeRecords[0].fee;
        if (level >= sPrizeRecords[1].level)
            return sPrizeRecords[1].fee;
    }
    else
    {
        if (level >= sPrizeRecords[2].level)
            return sPrizeRecords[2].fee;
        if (level >= sPrizeRecords[3].level)
            return sPrizeRecords[3].fee;
        if (level >= sPrizeRecords[4].level)
            return sPrizeRecords[4].fee;
        if (level >= sPrizeRecords[5].level)
            return sPrizeRecords[5].fee;
    }
}

/* rom:0x1139E0 -- the prize of the mode's next event, the same way. */
s32 Event_GetPrize(u8 mode)
{
    u8 level;

    level = RowEndOf(mode);
    if (gContext->rivalChallenge)
        level++;
    if (gContext->easier)
        level--;
    if (gContext->drawKind == 0)
    {
        if (level >= sPrizeRecords[0].level)
            return sPrizeRecords[0].prize;
        if (level >= sPrizeRecords[1].level)
            return sPrizeRecords[1].prize;
    }
    else
    {
        if (level >= sPrizeRecords[2].level)
            return sPrizeRecords[2].prize;
        if (level >= sPrizeRecords[3].level)
            return sPrizeRecords[3].prize;
        if (level >= sPrizeRecords[4].level)
            return sPrizeRecords[4].prize;
        if (level >= sPrizeRecords[5].level)
            return sPrizeRecords[5].prize;
    }
}

/* rom:0x113A9C -- the garage car's grade, 0 to 4: the highest grade among
 * its nine packages (+0x0D, each 0 to 3) and its part slots, a slot graded
 * 3 above its top level, 2 above its middle one, 1 above 0; 4 when all nine
 * packages and ten slots are full, which never happens: slot 3 is not graded. Readings by
 * the code; no caller found in the listing (a table's entry). */
#define GRADE_SLOT(top, middle)                                 \
    level = gCarProfiles[GARAGE_CAR].partLevels[i];             \
    if (level > (top))                                          \
    {                                                           \
        grade = 3;                                              \
        fullSlots++;                                            \
    }                                                           \
    else                                                        \
    {                                                           \
        grade = 2;                                              \
        if (level <= (middle))                                  \
            grade = level > 0;                                  \
    }                                                           \
    if (grade > best)                                           \
        best = grade;                                           \
    break

u8 Career_GradeCar(void)
{
    u8 best;
    u8 fullPackages;
    u8 fullSlots;
    u8 grade;
    s8 level;
    s32 i;

    best = 0;
    fullPackages = 0;
    for (i = 0; i < 9; i++)
    {
        if (gCarProfiles[GARAGE_CAR].packageLevels[i] > best)
            best = gCarProfiles[GARAGE_CAR].packageLevels[i];
        if (gCarProfiles[GARAGE_CAR].packageLevels[i] == 3)
            fullPackages++;
    }
    fullSlots = 0;
    for (i = 0; i < 10; i++)
    {
        /* matching: the cases in this order, the best grade kept in each. */
        switch (i)
        {
        case 0: GRADE_SLOT(6, 3);
        case 1: GRADE_SLOT(6, 3);
        case 2: GRADE_SLOT(4, 2);
        case 8: GRADE_SLOT(4, 2);
        case 4: GRADE_SLOT(10, 5);
        case 9: GRADE_SLOT(20, 10);
        case 5: GRADE_SLOT(4, 2);
        case 7: GRADE_SLOT(32, 16);
        case 6: GRADE_SLOT(32, 16);
        }
    }
    if (fullPackages == 9 && fullSlots == 10)
        return 4;
    return best;
}
