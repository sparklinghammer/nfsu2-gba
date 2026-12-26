/* rom:0x111FEC..0x113144 -- the save's flag, the save's checksum, a second
 * random generator, a new game's set-up with its draws, a race set up
 * from the event chosen, its rivals named by the draws, the flag of
 * the event slot's bit 10 set after the race and tested, the race's result
 * recorded, and the events prepared after a race with a rival's challenge
 * drawn. The event slots' set-up, src/game/draw_pair.c, follows.
 *
 * Bit 0 of save byte 0 is the only bit of the profile header the loader
 * unpacks, to gSaveLoaderFlag (0x03006268) (specs/NFSU2_SAVE_FORMAT.md,
 * section 3). Save_Checksum is the save's checksum: the first 500 bytes
 * summed, plus 0xBADDC0DE (the same section 2). Random2_Below is random.c's
 * generator again, a twister of 25 words, with its own words at
 * gTwister2Words (0x03006270): a new game seeds it from the frame counter, so
 * that its draws (numbers 0-19 without repeats, into the context's draws)
 * differ from game to game. Readings by the code. */
#include "global.h"
#include "race_data.h"
#include "career.h"
#include "game_state.h"
#include "memory.h"
#include "race.h"
#include "save.h"
#include "cars.h"
#include "fixed_math.h"
#include "screens.h"

extern struct
{
    u8 flag:1;                                  /* save byte 0, bit 0 */
} gSaveLoaderFlag;

void Draws_MakeRow(void);
void Event_SetUpHook(s32 unused);
char *strcpy(char *to, const char *from);  /* newlib's (src/libc/strcpy.c), not util.c's
                                              Text_Copy */

#define CHECKSUM_BYTES  500
#define CHECKSUM_SALT   0xBADDC0DE
#define NEW_GAME_POINTS 10000
#define DRAW_RANGE      20          /* the draws are numbers 0 to 19 */
#define HARD_ABOVE      10          /* a difficulty above this is level 1, else 2 */

/* matching: the cartridge keeps the empty loops a logging call compiled
 * out of the release build leaves behind. */
#define DEBUG_LOG(value)

/* rom:0x111FEC -- the save's flag (save byte 0, bit 0). */
bool32 Profile_Exists(void)
{
    if (gSaveLoaderFlag.flag)
        return TRUE;
    return FALSE;
}

/* rom:0x112004 -- the save's flag cleared, the profile reset and the save
 * written. */
void Profile_Delete(void)
{
    gSaveLoaderFlag.flag = 0;
    Profile_Reset();
    Save_Write();
}

/* rom:0x112024 -- the save's checksum: its first 500 bytes summed, plus
 * 0xBADDC0DE. */
u32 Save_Checksum(const u8 *data)
{
    u32 sum = 0;
    u16 i;
    const u8 *p;

    p = data;
    for (i = 0; i < CHECKSUM_BYTES; i++)
        sum += *p++;
    sum += CHECKSUM_SALT;
    return sum;
}

/* rom:0x112054 -- a number from 0 to below-1 from the second twister:
 * random.c's Random_Below on its own words. */
u32 Random2_Below(u32 below)
{
    u32 word;
    s32 i;

    if (gTwister2Index == TWISTER_WORDS)
    {
        for (i = 0; i < TWISTER_WORDS - TWISTER_REACH; i++)
            gTwister2Words[i] = gTwister2Words[i + TWISTER_REACH] ^ (gTwister2Words[i] >> 1)
                                 ^ sTwister2Mag[gTwister2Words[i] % 2];
        for (; i < TWISTER_WORDS; i++)
            gTwister2Words[i] = gTwister2Words[i + (TWISTER_REACH - TWISTER_WORDS)]
                                ^ (gTwister2Words[i] >> 1)
                                 ^ sTwister2Mag[gTwister2Words[i] % 2];
        gTwister2Index = 0;
    }
    word = gTwister2Words[gTwister2Index++];
    word ^= (word << 7) & TEMPERING_B;
    word ^= (word << 15) & TEMPERING_C;
    word ^= word >> 16;
    return word % below;
}

/* The second twister seeded, as util.c's Twister_Seed seeds the first. */
static inline void Random2_Seed(u32 seed)
{
    s32 i;

    gTwister2Index = 0;
    gTwister2Words[0] = seed | 1;
    for (i = 1; i < TWISTER_WORDS; i++)
        gTwister2Words[i] = gTwister2Words[i - 1] * TWISTER_SEED_STEP;
}

/* rom:0x1120F8 -- a new game: the seed (the frame counter times 1234) kept
 * at randomSeed and given to the second twister, 10,000 points, the race
 * counts cleared, a row of draws, car 14 in the garage with its profile cleared,
 * and the career's flags (backFromRace to level) and forcedLoss set. Answers 0. */
s32 NewGame_Start(void)
{
    s32 i;
    s32 j;

    gContext->randomSeed = gFramePhase * 1234;
    Random2_Seed(gContext->randomSeed);
    gContext->points = NEW_GAME_POINTS;
    for (i = 0; i < 4; i++)
        for (j = 0; j < 2; j++)
            gContext->raceCounts[i][j] = 0;
    Draws_MakeRow();
    gContext->level = 0;
    gGarageCar = GARAGE_CAR;
    Memory_Fill(&gCarProfiles[GARAGE_CAR], 0, sizeof(struct CarProfile), BY_BYTES);
    NewGame_HookA();
    NewGame_HookB();
    gContext->backFromRace = 0;
    gContext->challengeOdds = 3;
    gContext->freeRace = 0;
    gContext->forcedLoss = 0;
    gRivalChallengesInARow = 0;
    return 0;
}

/* rom:0x1121DC -- ten draws into row 0 (draws), each drawn again until it
 * differs from those before it, then the row's end (22); the kind of draws
 * (drawKind) is 0 and the list's length (drawCount) 11. */
void Draws_MakeRow(void)
{
    u8 drawn[10];
    s32 i;
    s32 j;
    u8 count;
    u8 value;
    bool32 fresh;

    gContext->drawKind = 0;
    gContext->drawCount = 11;
    gContext->rivalChallenge = 0;
    for (i = 0; i < 10; i++)
        drawn[i] |= 0xFF;
    count = 0;
    for (i = 0; i < 10; i++)
    {
        do
        {
            value = Random2_Below(DRAW_RANGE);
            for (j = 0; j < 10; j++)
            {
                if (value == (s8)drawn[j])
                {
                    fresh = FALSE;
                    break;
                }
                fresh = TRUE;
            }
        }
        while (!fresh);
        gContext->draws[0][i] = value;
        drawn[count++] = value;
    }
    gContext->draws[0][10] = DRAW_END;
    for (i = 0; i < 10; i++)
        DEBUG_LOG(gContext->draws[0][i]);
    gContext->lastPlaceLosses = 0;
    Rivals_ClearRecords();
    gContext->raceDone = 0;
}

/* rom:0x112294 -- four rows of twenty draws (each row the numbers 0-19 in
 * a random order), each row ended by 22; the kind of draws is 1 and the
 * list's length 21. */
void Draws_MakeFourRows(void)
{
    u8 drawn[20];
    s32 row;
    s32 i;
    s32 j;
    u8 count;
    u8 value;
    bool32 fresh;

    gContext->drawKind = 1;
    gContext->drawCount = 21;
    gContext->rivalChallenge = 0;
    for (row = 0; row < 4; row++)
    {
        for (i = 0; i < 20; i++)
            drawn[i] |= 0xFF;
        count = 0;
        for (i = 0; i < 20; i++)
        {
            do
            {
                value = Random2_Below(DRAW_RANGE);
                for (j = 0; j < 20; j++)
                {
                    if (value == (s8)drawn[j])
                    {
                        fresh = FALSE;
                        break;
                    }
                    fresh = TRUE;
                }
            }
            while (!fresh);
            gContext->draws[row][i] = value;
            drawn[count++] = value;
        }
    }
    for (row = 0; row < 4; row++)
        gContext->draws[row][20] = DRAW_END;
    for (row = 0; row < 4; row++)
        for (i = 0; i < 20; i++)
            DEBUG_LOG(gContext->draws[row][i]);
    gContext->lastPlaceLosses = 0;
    Rivals_ClearRecords();
    gContext->raceDone = 0;
}

/* The end of the current mode's row of draws (22), within the list's
 * length (drawCount). matching: no answer after the loop; every row holds
 * its end, and the cartridge reads whatever the register holds. */
static inline s32 RowEnd(void)
{
    u8 mode = gContext->gameMode;
    s32 i;

    for (i = 0; i < gContext->drawCount; i++)
        if (gContext->draws[mode][i] == DRAW_END)
            return i;
}

/* The draw at a place in the current mode's row. */
static inline u8 DrawAt(u8 place)
{
    return gContext->draws[(u8)gContext->gameMode][place];
}

/* A rival's name, by the draw, into the context's names. */
static inline void CopyRivalName(s32 slot, u8 draw)
{
    if (gContext->drawKind == 0)
        strcpy(gContext->raceNames[slot], sRivalNamesKind0[draw]);
    else
        strcpy(gContext->raceNames[slot], sRivalNamesKind1[draw]);
}

/* The current mode's row of draws has reached its end at the next place. */
static inline bool32 NextIsEnd(void)
{
    if (DrawAt(gContext->drawNext) == DRAW_END)
        return TRUE;
    return FALSE;
}

/* rom:0x112398 -- a race set up from the event chosen: its mode, its
 * circuit (the mode's track menu), the circuit's scene and group, the
 * opponents, the player's car (CarList_GetTradedCarRow), the laps; then the rivals'
 * names: the draw at drawNext (the last place once the row has
 * ended), and unless freeRace is set the two after it (or the two before the
 * last place, past the row's fifth place). The dialogs' state goes on with its
 * DIALOG_RACE_OPTIONS and the names are cut to 13 letters. The difficulty
 * (gDifficulty, 0x030057B4) is 0 for draws of kind 0; otherwise 1, or 2 near the row's
 * head: the player's place in it (RowEnd, from 0) less one, two more when rivalChallenge is set
 * and one less with easier, against HARD_ABOVE. */
void Event_SetUpRace(void)
{
    u16 mode;
    s32 i;
    u8 draw;
    u8 level;

    gRaceMode = mode = gContext->gameMode;
    gCircuitRecord = sTrackMenus[mode].tracks[gContext->eventIndex].track;
    gScene = sTracks[gCircuitRecord].scene;
    gTrackGroup = sTracks[gCircuitRecord].group;
    gOpponentCount = gContext->raceOpponents;
    gRaceOpponents = gContext->raceOpponents;
    gPlayerCars[0] = gCurrentCar = CarList_GetTradedCarRow();
    gLapsChosen = gContext->raceLaps;
    gRaceLaps = gContext->raceLaps;
    Results_PlaceCars();
    Race_SetUpHook(0);
    Event_SetUpHook(4);
    if (NextIsEnd())
        draw = DrawAt(gContext->drawLast);
    else
        draw = DrawAt(gContext->drawNext);
    CopyRivalName(0, draw);
    if (gContext->freeRace == 0)
    {
        if (RowEnd() <= 4)
            draw = DrawAt(gContext->drawNext + 1);
        else
            draw = DrawAt(gContext->drawLast - 1);
        CopyRivalName(1, draw);
        if (RowEnd() <= 4)
            draw = DrawAt(gContext->drawNext + 2);
        else
            draw = DrawAt(gContext->drawLast - 2);
        CopyRivalName(2, draw);
    }
    gDialog = DIALOG_RACE_OPTIONS;
    gDialogEntered = 0;
    gDialogRow = 0;
    for (i = 0; i < 4; i++)
        DEBUG_LOG(gContext->raceNames[i]);
    for (i = 0; i < 4; i++)
        gContext->raceNames[i][13] = 0;
    if (gContext->drawKind == 0)
        gDifficulty = 0;
    else
    {
        level = RowEnd();
        level--;
        if (gContext->rivalChallenge)
            level += 2;
        if (gContext->easier)
            level--;
        gDifficulty = level > HARD_ABOVE ? 1 : 2;
    }
}

/* rom:0x11272C -- the race just run kept in the current event's won bit: a
 * drift is won when its score beats the score to beat (Drift_CheckScore),
 * another race when the player finishes first (Results_IsFirstAhead). The bit is
 * kept against the row's end: set when the result agrees with whether the
 * next place ends the row. forcedLoss set counts the race as lost and is
 * cleared. */
void Event_StoreWin(void)
{
    if (gContext->gameMode == MODE_DRIFT)
    {
        if (Drift_CheckScore())
        {
            if (NextIsEnd())
                gContext->won = 1;
            else
                gContext->won = 0;
        }
        else
        {
            if (NextIsEnd())
                gContext->won = 0;
            else
                gContext->won = 1;
        }
    }
    else
    {
        if (Results_IsFirstAhead())
        {
            if (NextIsEnd())
                gContext->won = 1;
            else
                gContext->won = 0;
        }
        else
        {
            if (NextIsEnd())
                gContext->won = 0;
            else
                gContext->won = 1;
        }
    }
    if (gContext->forcedLoss)
    {
        if (NextIsEnd())
            gContext->won = 0;
        else
            gContext->won = 1;
        gContext->forcedLoss = 0;
    }
}

/* rom:0x1128A0 -- whether the race Event_StoreWin kept was won: the won bit
 * read against whether the row's end is its last place. */
bool32 Event_IsWon(void)
{
    u8 end = RowEnd();

    if (end == gContext->drawLast ? gContext->won : !gContext->won)
        return FALSE;
    return TRUE;
}

#define EVENT_SLOT(i)   (gContext->eventSlots[i])
#define COUNT_MAX       0xFFF       /* a race count stops at 4,096 */
/* The flag byte of an event slot (struct EventSlot's second byte). */
#define SLOT_FLAGS(i)   (((u8 *)&gContext->eventSlots[i])[1])
#define SLOT_WON        0x04        /* EventSlot.won */

/* Slot 0's won flag, as its byte masked. */
static inline u8 SlotWon(void)
{
    return SLOT_FLAGS(0) & SLOT_WON;
}

/* The races won and lost, all modes together. */
static inline s32 TotalWins(void)
{
    s32 total = 0;
    s32 i;

    for (i = 0; i < 4; i++)
        total += gContext->raceCounts[i][0];
    return total;
}

/* The races lost, summed over the four kinds. */
static inline s32 TotalLosses(void)
{
    s32 total = 0;
    s32 i;

    for (i = 0; i < 4; i++)
        total += gContext->raceCounts[i][1];
    return total;
}

/* rom:0x112920 -- an event's race recorded: the rival met (its draw) is
 * marked met while rivalChallenge is set, otherwise its races are counted (up to
 * 4) and Event_IsWon's answer kept as beaten; the mode's races won or
 * lost are counted (a loss at the row's last place counts lastPlaceLosses up);
 * the other event slots' won flags are drawn again (kept set where
 * keepWon is); the event's fee (Event_GetFee) is taken from the points
 * and its prize (Event_GetPrize) given when Event_IsWon answers; and the
 * level rises when the wins outnumber the losses by more than
 * it, previousLevel keeping the level before and highestLevel the highest. Answers 0. */
s32 Event_RecordResult(void)
{
    u16 mode;
    s32 end;
    s32 i;
    u8 draw;
    u8 won;

    gContext->backFromRace = 0;
    mode = gContext->gameMode;
    end = RowEnd();
    if (NextIsEnd())
        draw = gContext->draws[(u8)mode][gContext->drawLast];
    else
        draw = gContext->draws[(u8)mode][gContext->drawNext];
    if (gContext->rivalChallenge)
    {
        if (!gContext->rivals[draw].met)
            gContext->rivals[draw].met++;
    }
    else
    {
        if (gContext->rivals[draw].races <= 3)
            gContext->rivals[draw].races++;
        gContext->rivals[draw].beaten = Event_IsWon();
    }
    if (end == gContext->drawLast)
    {
        won = SlotWon();
        if (won == 0)
        {
            if (gContext->raceCounts[mode][0] <= COUNT_MAX)
                gContext->raceCounts[mode][0]++;
            gContext->lastPlaceLosses = 0;
        }
        else
        {
            if (gContext->raceCounts[mode][1] <= COUNT_MAX)
                gContext->raceCounts[mode][1]++;
            if (RowEnd() == gContext->drawCount - 1)
                gContext->lastPlaceLosses++;
        }
    }
    else
    {
        if (gContext->won)
        {
            if (gContext->raceCounts[mode][0] <= COUNT_MAX)
                gContext->raceCounts[mode][0]++;
            gContext->lastPlaceLosses = 0;
        }
        else
        {
            if (gContext->raceCounts[mode][1] <= COUNT_MAX)
                gContext->raceCounts[mode][1]++;
            if (RowEnd() == gContext->drawCount - 1)
                gContext->lastPlaceLosses++;
        }
    }
    for (i = 1; i < gContext->eventSlotCount; i++)
    {
        if (EVENT_SLOT(i).keepWon)
            EVENT_SLOT(i).won = 1;
        else
            EVENT_SLOT(i).won = Random2_Below(2);
    }
    gContext->points -= Event_GetFee(gContext->gameMode);
    if (Event_IsWon())
        gContext->points += Event_GetPrize(gContext->gameMode);
    gContext->raceDone = 1;
    if (TotalWins() - TotalLosses() > gContext->level)
    {
        gContext->previousLevel = gContext->level;
        gContext->level++;
        if (gContext->level > gContext->highestLevel)
            gContext->highestLevel = gContext->level;
    }
    Underground_KeepState();
    return 0;
}

/* The end of a row of draws, as RowEnd but for any row. matching: no
 * answer after the loop. */
static inline s32 RowEndOf(u8 row)
{
    s32 i;

    for (i = 0; i < gContext->drawCount; i++)
        if (gContext->draws[row][i] == DRAW_END)
            return i;
}

/* rom:0x112C90 -- the events prepared after a race. For each event slot in use, a won
 * slot swaps the draws at drawLast and drawNext of its mode's row, and a slot marked
 * easier swaps the draws at drawNext and the one after. Then, one time in challengeOdds
 * (Random2_Below), a rival challenges: with draws of kind 0 in row 0, with kind 1 in a
 * row drawn among those not at their last place; rivalChallenge is set, drawLast gets
 * the row's end, drawNext the place after and gameMode the row, with easier and keepWon
 * cleared. The counter at gRivalChallengesInARow (0x030062EC) lets no more than two
 * challenges follow each other. Every row ended at its first place (all draws met)
 * opens DIALOG_MESSAGE: with kind 0, new rows are drawn (Draws_MakeFourRows); with kind
 * 1, the kept state is forgotten and both levels are set to 67 (Level_SetFinal).
 * lastPlaceLosses above 5 opens it too. The state is then kept (Underground_KeepState).
 *
 * Matched in the four-hundred-and-tenth batch, an attempt since the
 * hundred-and-first (docs/NFSU2_DECOMPILATION.md). What the cartridge's
 * code asked for:
 * - A slot's mode is read through eventSlotHalfwords[i][2], its bits
 *   through eventSlots[i]: the cartridge reads the mode at (context +
 *   0x4C) + i * 8 and the bits at (context + i * 8) + 0x48 (the rule is
 *   in draw_pair.c's header).
 * - Kind 0's challenge searches row mode, just set to 0: the cartridge
 *   walks that row with a pointer, which RowEndOf(0) does not give.
 * - The rows' test is written i <= 3 with the challenge first: the
 *   cartridge branches over it to the clearing.
 * - At the end, the first row's end is tested as it is found, not kept in
 *   end: the cartridge holds it in a register of its own (sl), apart
 *   from end (r8), and stores it as the 0 it equals.   */
void Events_PrepareAfterRace(void)
{
    s32 i;
    s32 mode;
    s32 end;
    s32 empty;
    u8 draw;

    gContext->rivalChallenge = 0;
    for (i = 0; i < gContext->eventSlotCount; i++)
    {
        if (EVENT_SLOT(i).won)
        {
            draw = gContext->draws[gContext->eventSlotHalfwords[i][2]][EVENT_SLOT(i).drawLast];
            gContext->draws[gContext->eventSlotHalfwords[i][2]][EVENT_SLOT(i).drawLast]
                = gContext->draws[gContext->eventSlotHalfwords[i][2]][EVENT_SLOT(i).drawNext];
            gContext->draws[gContext->eventSlotHalfwords[i][2]][EVENT_SLOT(i).drawNext] = draw;
        }
        else if (EVENT_SLOT(i).easier)
        {
            draw = gContext->draws[gContext->eventSlotHalfwords[i][2]][EVENT_SLOT(i).drawNext];
            gContext->draws[gContext->eventSlotHalfwords[i][2]][EVENT_SLOT(i).drawNext]
                = gContext->draws[gContext->eventSlotHalfwords[i][2]][EVENT_SLOT(i).drawNext + 1];
            gContext->draws[gContext->eventSlotHalfwords[i][2]][EVENT_SLOT(i).drawNext + 1] = draw;
        }
    }

    if (Random2_Below(gContext->challengeOdds) == 0)
    {
        if (gContext->drawKind == 0)
        {
            mode = 0;
            end = RowEndOf(mode);
            if (end == gContext->drawCount - 1)
                gContext->rivalChallenge = 0;
            else
                gContext->rivalChallenge = 1;
        }
        else
        {
            for (i = 0; i < 4; i++)
                if (RowEndOf(i) < gContext->drawCount - 1)
                    break;
            if (i <= 3)
            {
                mode = Random2_Below(4);
                end = RowEndOf(mode);
                while (end == gContext->drawCount - 1)
                {
                    mode = Random2_Below(4);
                    end = RowEndOf(mode);
                }
                gContext->rivalChallenge = 1;
            }
            else
                gContext->rivalChallenge = 0;
        }
        if (gContext->rivalChallenge)
        {
            gContext->drawLast = end;
            gContext->drawNext = end + 1;
            gContext->gameMode = mode;
            gContext->easier = 0;
            gContext->keepWon = 0;
        }
    }
    else
        gContext->rivalChallenge = 0;

    if (gContext->rivalChallenge)
    {
        gRivalChallengesInARow++;
        if (gRivalChallengesInARow > 2)
        {
            gRivalChallengesInARow = 0;
            gContext->rivalChallenge = 0;
        }
    }
    else
        gRivalChallengesInARow = 0;

    gContext->raceDone = 0;
    empty = 0;
    if (gContext->drawKind == 0)
    {
        if (RowEndOf(0) == 0)
        {
            gDialog = DIALOG_MESSAGE;
            gDialogScratchA = 0;
            gDialogScratchB = 0;
            gMessageText = 0;
            gDialogEntered = 0;
            gDialogRow = 0;
            Draws_MakeFourRows();
            gContext->rivalChallenge = 0;
        }
    }
    else
    {
        for (i = 0; i < 4; i++)
            if (RowEndOf(i) == 0)
                empty++;
        if (empty == 4)
        {
            gDialog = DIALOG_MESSAGE;
            gDialogScratchA = 0;
            gMessageText = 1;
            gDialogEntered = 0;
            gDialogRow = 0;
            gContext->savedValid = 0;
            Level_SetFinal();
        }
    }
    if (gContext->lastPlaceLosses > 5)
    {
        gDialog = DIALOG_MESSAGE;
        gDialogScratchA = 0;
        gMessageText = 1;
        gDialogEntered = 0;
        gDialogRow = 0;
        gContext->savedValid = 0;
    }
    Underground_KeepState();
}
