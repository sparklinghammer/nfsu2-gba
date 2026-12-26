/* rom:0x113C60..0x114514 -- the underground mode's small routines: the
 * drift's score to beat, the second twister seeded, the race counts
 * summed, a draw found in its row, a draw read, the row's end tested,
 * hooks of its screens (an event's race set up, a level forced, a state
 * forgotten, the kept state reloaded), the race's settings handed out, the
 * car list's level tests and confirmation, stubs, the current car's row,
 * whether any event is affordable, the rivals' records cleared, the
 * recorded bits, and the dialogs' state (the underground mode's dialogs) opened and
 * run. Readings by the code.
 *
 * Twenty-seven of these routines are never called: no Thumb bl, no ARM b
 * or bl and no word equal to their address (or their address + 1) in the
 * whole 8 MiB image (scanned 2026-11-27). Their comments say so. The
 * empty ones and those answering a constant keep their generated names,
 * since nothing shows what they were for. */
#include "global.h"
#include "message_box.h"
#include "world.h"
#include "car_data.h"
#include "career.h"
#include "game_state.h"
#include "memory.h"
#include "pictures.h"
#include "save.h"
#include "cars.h"
#include "link_exchange.h"
#include "race.h"
#include "routine_tables.h"
#include "text_ids.h"
#include "fixed_math.h"

extern s32 gRecordedBitIndex;                   /* the next bit of the recorded word */
extern s32 gRecordedWord;                       /* the recorded word */
extern s32 gLastReadBit;                        /* the bit last read */
extern s32 gScoreToBeat;                        /* the score to beat */

#define FORCED_LEVEL    67
#define LIST_ROWS       18

#define DRIFT_ROW           3           /* the drift's row of draws */
#define SCORE_STEPS         20

/* The end of the drift's row of draws. matching: no answer after the
 * loop. */
static inline s32 DriftRowEnd(void)
{
    u8 row = DRIFT_ROW;
    s32 i;

    for (i = 0; i < gContext->drawCount; i++)
        if (gContext->draws[row][i] == 22)
            return i;
}

/* rom:0x113C60 -- the drift's score to beat (gScoreToBeat, 0x030062E0): its
 * event's highest score less a twentieth of its range for each place of the
 * row before its end, plus up to half that twentieth at random, once a lap. */
s32 Drift_ComputeTargetScore(void)
{
    u16 lowest;
    u16 highest;
    u16 step;
    u8 end;
    s32 lap;

    lowest = sDriftScoreRange[0][gContext->eventIndex % 8];
    highest = sDriftScoreRange[1][gContext->eventIndex % 8];
    step = highest - lowest;
    step = step / SCORE_STEPS;
    end = DriftRowEnd();
    gScoreToBeat = 0;
    for (lap = 0; lap < gContext->raceLaps; lap++)
    {
        gScoreToBeat = gScoreToBeat + highest - end * step;
        gScoreToBeat += (s32)Random2_Below(step) / 2;
    }
    return gScoreToBeat;
}

/* rom:0x113D28 -- the second twister seeded (new_game.c and event_prizes.c
 * have it inline). */
void Random2_Seed(u32 seed)
{
    s32 i;

    gTwister2Index = 0;
    gTwister2Words[0] = seed | 1;
    for (i = 1; i < TWISTER_WORDS; i++)
        gTwister2Words[i] = gTwister2Words[i - 1] * TWISTER_SEED_STEP;
}

/* rom:0x113D58 -- the underground mode's car, points and race counts. */
struct UndergroundCounts *Underground_GetCounts(void)
{
    return gContext->underground;
}

/* rom:0x113D64 -- the races won, all modes together. */
s32 Races_CountWins(void)
{
    s32 total = 0;
    s32 i;

    for (i = 0; i < 4; i++)
        total += gContext->raceCounts[i][0];
    return total;
}

/* rom:0x113D88 -- the races lost, all modes together. */
s32 Races_CountLosses(void)
{
    s32 total = 0;
    s32 i;

    for (i = 0; i < 4; i++)
        total += gContext->raceCounts[i][1];
    return total;
}

/* rom:0x113DAC -- where a draw stands in a row of draws. matching: no
 * answer after the loop (the draw is always in its row). */
s32 Draws_FindPlace(u8 draw, u8 row)
{
    s32 i;

    for (i = 0; i < gContext->drawCount; i++)
        if (gContext->draws[row][i] == draw)
            return i;
}

/* rom:0x113DF8 -- the draw at a place of a row. */
u32 Draws_GetAt(u8 place, u8 row)
{
    return gContext->draws[row][place];
}

/* The current mode's row has ended at the next place. */
static inline bool32 RowEndedHere(void)
{
    if (gContext->draws[(u8)gContext->gameMode][gContext->drawNext] == DRAW_END)
        return TRUE;
    return FALSE;
}

/* rom:0x113E1C -- whether the current mode's row has ended at the next
 * place. */
bool32 Draws_IsRowEnded(void)
{
    if (gContext->draws[(u8)gContext->gameMode][gContext->drawNext] == DRAW_END)
        return TRUE;
    return FALSE;
}

/* rom:0x113E50 -- the event's race set up; answers 1. */
s32 Event_StartRace(void)
{
    Event_SetUpRace();
    return 1;
}

/* rom:0x113E5C -- the rewards a lead unlocks, counted: empty in this
 * build. FeeScreen_Run (underground_events.c) passes it the lead and six
 * outputs; it is declared here without them, as its body reads none. */
void Reward_CountUnlocked(s32 lead, s8 *first, s8 *last, s8 *count, u32 *text, u32 *shown,
                          s32 *message)
{
}

/* rom:0x113E60 -- the level and the highest level set to 67, once every
 * row of draws has ended (new_game.c's Events_PrepareAfterRace). */
void Level_SetFinal(void)
{
    gContext->highestLevel = FORCED_LEVEL;
    gContext->level = FORCED_LEVEL;
}

/* rom:0x113E78 -- the kept state forgotten, car 14's profile cleared, the
 * garage car's paint and neon taken off, and the save written. */
void Save_DeleteCurrentGame(void)
{
    gContext->savedValid = 0;
    Memory_Fill(&gCarProfiles[GARAGE_CAR], 0, sizeof(struct CarProfile), BY_BYTES);
    gCarProfiles[gGarageCar].partLevels[LOOK_PAINT] = 0;
    gCarProfiles[gGarageCar].partLevels[LOOK_TINT] = 0;
    Save_Write();
}

/* rom:0x113ED8 -- the save written and read back; answers whether a state
 * is kept in it. */
bool32 Save_HasKeptGame(void)
{
    Save_Write();
    Save_Load();
    if (gContext->savedValid == 1)
        return TRUE;
    return FALSE;
}

/* rom:0x113F04 -- answers 0. Nothing calls it. */
s32 Underground_UnusedZero1(void)
{
    return 0;
}

/* rom:0x113F08 -- the race's mode, laps, direction and opponents handed out
 * from the current event. Nothing calls it. */
void Race_TakeEventSettings(void)
{
    gRaceMode = gContext->gameMode;
    gRaceLaps = gContext->raceLaps;
    gRaceDirection = gContext->raceDirection;
    gOpponentCount = gContext->raceOpponents;
}

/* rom:0x113F50 -- an empty hook. Nothing calls it. */
void Underground_UnusedEmpty1(void)
{
}

/* rom:0x113F54 -- whether the car at a row of the list is within reach: its
 * level against the level when current is set, else against the
 * highest level reached (highestLevel). Nothing calls it. */
bool32 CarList_IsWithinReach(u8 row, u8 current)
{
    s32 level = sUndergroundCars[sCarListCars[row]].level;

    if (current ? level > gContext->level : level > gContext->highestLevel)
        return FALSE;
    return TRUE;

}

/* rom:0x113FA4 -- the car at a row asked for: refused (string 0x40, 1)
 * above the highest level reached, else confirmed (string 0x196, YES first):
 * 0, or -1 when declined. Nothing calls it. */
s32 CarList_AskForCar(u8 row)
{
    if (sUndergroundCars[sCarListCars[row]].level > gContext->highestLevel)
    {
        MessageBox_Show(TEXT_CAR_IS_LOCKED, MESSAGE_NO_LINE, NULL, BOX_FILL, BOX_COLOUR,
                        BOX_COLOUR);
        return 1;
    }
    if (MessageBox_Confirm(TEXT_SURE_SELECT_CAR, MESSAGE_NO_LINE, NULL, BOX_FILL, BOX_COLOUR,
                           BOX_COLOUR,
                           1) != 0)
        return 0;
    return -1;
}

/* rom:0x114020, 0x114028, 0x114030, 0x114038 -- hooks answering -1;
 * nothing calls them. */
s32 Underground_UnusedMinusOne1(void)
{
    return -1;
}

s32 Underground_UnusedMinusOne2(void)
{
    return -1;
}

s32 Underground_UnusedMinusOne3(void)
{
    return -1;
}

s32 Underground_UnusedMinusOne4(void)
{
    return -1;
}

/* rom:0x114040, 0x114044, 0x114048, 0x11404C -- hooks answering 0;
 * nothing calls them. */
s32 Underground_UnusedZero2(void)
{
    return 0;
}

s32 Underground_UnusedZero3(void)
{
    return 0;
}

s32 Underground_UnusedZero4(void)
{
    return 0;
}

s32 Underground_UnusedZero5(void)
{
    return 0;
}

/* The row of the car traded in (tradedCar) in the list, 0 when it is not in
 * it. */
static inline s32 TradedCarRow(void)
{
    u8 car = gContext->tradedCar;
    s32 row;

    for (row = 0; row < LIST_ROWS; row++)
        if (sCarListCars[row] == car)
            return row;
    return 0;
}

/* rom:0x114050 -- the current car set to that row. Nothing calls it. */
void CarList_SelectTradedCar(void)
{
    gCurrentCar = TradedCarRow();
}

/* rom:0x114088 -- that row; the race's set-up (new_game.c) takes it as the
 * player's car. */
s32 CarList_GetTradedCarRow(void)
{
    return TradedCarRow();
}

/* rom:0x1140B4 to 0x1140C4 -- empty hooks. A new game (new_game.c) calls
 * 0x1140B8 and 0x1140BC once the new car's profile is cleared; nothing
 * calls the other three. */
void Underground_UnusedEmpty2(void)
{
}

void NewGame_HookA(void)
{
}

void NewGame_HookB(void)
{
}

void Underground_UnusedEmpty3(void)
{
}

void Underground_UnusedEmpty4(void)
{
}

/* rom:0x1140C8, 0x1140CC -- hooks answering 0; nothing calls them. */
s32 Underground_UnusedZero6(void)
{
    return 0;
}

s32 Underground_UnusedZero7(void)
{
    return 0;
}

/* rom:0x1140D0 -- the rivals' challenge odds (challengeOdds) set: a rival
 * challenges after one event in challengeOdds
 * (new_game.c's Events_PrepareAfterRace); a new game sets 3. Nothing calls it. */
void Rivals_SetChallengeOdds(s32 value)
{
    gContext->challengeOdds = value;
}

/* rom:0x1140E0 -- whether an event can be paid for: mode 0's fee for draws
 * of kind 0; for kind 1, whether some mode's fee is within the points. */
bool32 Event_CanAffordAny(void)
{
    s32 unaffordable;
    s32 mode;

    if (gContext->drawKind == 0)
    {
        if (gContext->points < Event_GetFee(0))
            return FALSE;
        return TRUE;
    }
    unaffordable = 0;
    for (mode = 0; mode < 4; mode++)
        if (gContext->points < Event_GetFee(mode))
            unaffordable++;
    if (unaffordable == 4)
        return FALSE;
    return TRUE;
}

/* rom:0x114138 -- the twenty rivals' records cleared. */
void Rivals_ClearRecords(void)
{
    s32 i;

    for (i = 0; i < 20; i++)
    {
        gContext->rivals[i].races = 0;
        gContext->rivals[i].beaten = 0;
        gContext->rivals[i].met = 0;
    }
}

/* rom:0x11418C -- the recorded bits cleared and their position reset. */
void RecordedBits_Clear(void)
{
    s32 i;

    gRecordedBitIndex = 0;
    gRecordedWord = 0;
    for (i = 0; i < 8; i++)
        gContext->recordedBits[i] = 0;
}

/* rom:0x1141C4 -- the recorded bits' position reset. */
void RecordedBits_Rewind(void)
{
    gRecordedBitIndex = 0;
    gRecordedWord = 0;
}

/* rom:0x1141D8 -- the race's score kept; answers whether it beats the
 * score to beat. */
bool32 Drift_CheckScore(void)
{
    gKeptScore = gRaceScore;
    if (gKeptScore > gScoreToBeat)
        return TRUE;
    return FALSE;
}

/* rom:0x1141FC -- the score to beat. Nothing calls it. */
s32 Drift_GetTargetScore(void)
{
    return gScoreToBeat;
}

/* rom:0x114208 -- the new game's seed (randomSeed) cleared. Nothing calls it. */
void NewGame_ClearSeed(void)
{
    gContext->randomSeed = 0;
}

/* rom:0x114218 -- the event's won cleared when the current mode's row has
 * ended at the next place, else set. Nothing calls it. */
void Underground_SetWonFlag(void)
{
    if (RowEndedHere())
        gContext->won = 0;
    else
        gContext->won = 1;
}

/* rom:0x11426C -- the second byte after the price of the car at a row of
 * the list. Nothing calls it. */
u8 CarList_UnusedGetPriceByte(u8 row)
{
    return sUndergroundCars[sCarListCars[row]].unused_08[0];
}

/* rom:0x11428C -- the row of a car in the list, 0 when it is not in it.
 * Nothing calls it. */
s32 CarList_FindRow(s32 car)
{
    s32 row;

    for (row = 0; row < LIST_ROWS; row++)
        if (sCarListCars[row] == car)
            return row;
    return 0;
}

/* The recorded bits' position moved to the next word after 32 bits. */
#define NEXT_RECORDED_WORD()                    \
    if (gRecordedBitIndex > 31)                 \
    {                                           \
        gRecordedBitIndex = 0;                  \
        gRecordedWord++;                    \
    }

/* rom:0x1142B0 -- a bit recorded. Nothing calls it. */
void RecordedBits_Write(s32 bit)
{
    NEXT_RECORDED_WORD();
    if (bit)
        gContext->recordedBits[gRecordedWord] |= 1 << gRecordedBitIndex;
    gRecordedBitIndex++;
}

/* rom:0x1142FC -- a bit read back into gLastReadBit (0x030062D4). Nothing
 * calls it. */
void RecordedBits_Read(void)
{
    u32 bit;

    NEXT_RECORDED_WORD();
    bit = (gContext->recordedBits[gRecordedWord] >> gRecordedBitIndex) & 1;
    if (bit)
        gLastReadBit = 1;
    else
        gLastReadBit = bit;
    gRecordedBitIndex++;
}

#define DIALOG_OPENED   17          /* no code compares gDialogToOpen with it */

/* rom:0x114358 -- the dialogs' state opened: background 1, sprite group 5, the dialog
 * asked for (gDialogToOpen) shown, nothing to go back to. backFromRace is set
 * when it opens on DIALOG_EVENTS or DIALOG_DRIFT_CHALLENGE, cleared with
 * freeRace on DIALOG_CHALLENGE. */
bool32 Dialogs_Open(struct World *world)
{
    gExitCode = 0;
    gScreenFade = FADE_IN;
    Background_OpenInBank1(world, 1, 5);
    gDialogEntered = 0;
    gDialog = gDialogToOpen;
    gDialogToOpen = DIALOG_OPENED;
    gDialogBack = DIALOG_NONE;
    gUnusedDialogPair[0] = 0;
    gUnusedDialogPair[1] = 0;
    if (gDialog == DIALOG_EVENTS)
        gContext->backFromRace = 1;
    if (gDialog == DIALOG_DRIFT_CHALLENGE)
        gContext->backFromRace = 1;
    if (gDialog == DIALOG_CHALLENGE)
    {
        gContext->backFromRace = 0;
        gContext->freeRace = 0;
    }
    return TRUE;
}

/* rom:0x1143F0 -- the dialogs' frame: the dialog's routine run (a positive
 * answer starts the fade out); once faded, by the exit code: the garage, the
 * empty state, the name entry, or the race, which comes back on
 * DIALOG_CHALLENGE for a free race, DIALOG_DRIFT_CHALLENGE for a drift and
 * DIALOG_EVENTS otherwise; any other code the front end. */
s32 Dialogs_Run(struct World *world)
{
    State_ExchangeLinkFrame();
    if (sDialogRunners[gDialog](world) > 0)
    {
        gExitCode = 1;
        gScreenFade = FADE_OUT;
    }
    if (gExitCode != 0 && gScreenFade == 0)
    {
        Screen_Close(world);
        {
            /* matching: the scenes' kinds emptied but for one, 0, kept as the main
             * menu, through pointers and one value */
            s32 *count = &gSceneKindCount;
            s8 *stack = gSceneKinds;
            s32 value = 0;

            stack[0] = value;
            value = 1;
            *count = value;
        }
        gSceneKind = 0;
        if (gExitCode == EXIT_DIALOGS_TO_GARAGE)
        {
            gUnusedLeaveValue = 0;
            gDialog = DIALOG_EXIT;
            State_Set(STATE_GARAGE);
        }
        else if (gExitCode == EXIT_TO_EMPTY)
            State_Set(STATE_EMPTY);
        else if (gExitCode == EXIT_TO_NAME_ENTRY)
        {
            gUnusedLeaveFlag = 0;
            gDialog = DIALOG_INTRO;
            State_Set(STATE_NAME_ENTRY);
        }
        else if (gExitCode == EXIT_TO_RACE)
        {
            gContext->backFromRace = 1;
            gMainPhase = MAIN_OPEN_RACE;
            if (gContext->freeRace)
                gDialogToOpen = DIALOG_CHALLENGE;
            else if (gContext->gameMode == MODE_DRIFT)
                gDialogToOpen = DIALOG_DRIFT_CHALLENGE;
            else
                gDialogToOpen = DIALOG_EVENTS;
        }
        else
        {
            State_Set(STATE_FRONT_END_FIRST);
            gDialog = DIALOG_NONE;
            gDifficulty = 1;
        }
    }
    return 1;
}
