#ifndef GUARD_CAREER_H
#define GUARD_CAREER_H

/* The underground mode's dialogs: a title, its lines, and a window of rows. */
#define DIALOG_SELECT_X     71          /* "A SELECT", when the row can be chosen */
#define DIALOG_SELECT_Y     130
#define DIALOG_BACK_X       42          /* "B BACK", when it goes back */
#define DIALOG_BACK_Y       127
#define DIALOG_PREVIOUS_X   18          /* the arrows on both sides */
#define DIALOG_NEXT_X       211
#define DIALOG_SIDES_Y      61
#define DIALOG_TITLE_X      120
#define DIALOG_TITLE_Y      18
#define DIALOG_LINES_X      40
#define DIALOG_LINES_Y      39
#define DIALOG_ROWS         4       /* rows shown at once */

#define DRAW_END            22      /* the end of a row of draws */

/* What the career's code shares between files. */


/* The context's rulesGame: the game whose rules screen 32 shows. */
#define RULES_MINI_GAME     0       /* the mini-games */
#define RULES_DRAG          1       /* a drag race */
#define RULES_DRIFT         2       /* a drift race */

/* The context's garageMode: the garage's panel. */
#define PANEL_LIST          0       /* the cars' list */
#define PANEL_MENU          1       /* a car's menu */
#define PANEL_UNUSED_2      2       /* nothing sets it: only the hint to go back */
#define PANEL_LOOKS         3       /* the car's looks, "Visual" (CarMenu_Run) */

/* The small progress gates (the context's progressGates), levels 0 to 5. A won event
 * raises one (OPENS, src/data/events.c); a gate above 0 opens its track in the RACE NOW
 * menus (sTrackGates). The career's own events open by eventsDone, not by these. */
enum
{
    GATE_MAIN_STREET_DRAG,
    GATE_FAIRGROUND_DRAG,
    GATE_WAREHOUSE_DRAG,
    GATE_DOCKS_DRIFT,
    GATE_ARCHWAY_DRIFT,
    GATE_CITYS_EDGE_DRIFT,
    GATE_CITY_HALL,
    GATE_INDUSTRIAL_TOUR,
    GATE_FINANCIAL,
    GATE_DOCKS,
    GATE_OLD_CITY,
    GATE_FAIRGROUND,
    GATE_STADIUM,
    GATE_ARCHWAY,
    GATE_FREEWAY,
    GATE_AIRPORT,
    GATE_COUNT,
    NO_GATE = 0xFF
};

#define GATE_TOP 5              /* the last level of a small progress gate */
#define GATE_DISTANCE 499       /* the distance driven above which gate 99 opens */

/* No event finished in any mode; the fifth mode has none open. Inlined by
 * Profile_Reset (src/game/profile_flags.c). Career_ResetEvents
 * (src/game/career_results.c) does the same with the loop written out: the
 * cartridge has the two shapes.
 *
 * matching: Profile_Reset's loop keeps the constant 0x499 inside the loop
 * only when it comes from this inlined function. Inlined, the address is
 * (plus reg 1177) with the constant as an operand, so the loop pass has no
 * constant to hoist and reload loads it inside the loop; written in place,
 * the constant is a register of its own, which the loop pass hoists (the
 * -dL dump, 2026-11-17). */
static inline void Career_ClearEvents(void)
{
    s32 i;

    for (i = 0; i < CAREER_MODE_COUNT; i++)
        gContext->eventsDone[i] = 0;
    gContext->eventsDone[CAREER_MODE_COUNT - 1] = NO_EVENTS;
    gContext->careerDone = 0;
}

struct UndergroundCounts;

struct SaleRecord;

/* ---- the variables */

extern u8 gCareerMode;                    /* the career mode of the event run: a CAREER_ */
extern u8 gEventIndex;                      /* its place in the mode */
extern u8 gEventNumber;                     /* its place among the eighty */
extern s32 gKeptScore;                      /* a score kept to be tested */
extern u8 gRivalChallengesInARow;           /* back to 0 past two */
extern const struct SaleRecord sLooksForSale[];  /* the looks, eleven a group */
extern const u8 sCarListCars[20];            /* the car of each row of the cars' list */
extern const u8 sCircuitRecordSlots[];      /* a record's slot, by pair of circuit records */
extern const char *const sRivalNamesKind0[20];  /* twenty rivals' names, for draws of kind 0 */
extern const char *const sRivalNamesKind1[20];  /* and twenty for draws of kind 1 */

/* ---- career_progress.c */

/* What a won event gives, by its flags. */
void Event_GiveFlagRewards(s32 event);
/* One step more of the car ladder, after a won event. */
void Career_AdvanceProgressB(void);
/* One step more of the parts catalogue, after a won event. */
void Career_AdvanceProgressA(void);
/* The career's progress as a new profile has it. */
void Career_ResetProgress(void);

/* ---- career_results.c */

/* The mini-games won by a career event unlocked. */
void MiniGames_Unlock(void);
/* Whether every event of one mode is finished. */
bool32 Career_TestModeDone(u8 mode);
/* Whether every event of every mode is finished. */
bool32 Career_TestAllModesDone(void);
/* The events finished, all modes together. */
s32 Career_CountEventsDone(void);
s32 Career_GetPercentDone(void);
/* An empty function. */
void NameEntry_DoneHook(void);
/* Send the program to the results. */
void Career_ShowResults(void);
/* Whether the race just run is a win. */
bool32 Career_TestWin(void);
/* 1 in the career's mode 3, 2 in its mode 4, 0 in the others. */
s32 Career_GetCircuitLevel(void);

/* ---- career_strings.c */

/* The text of a rival's message, chosen for RivalMessage_Run (underground_lists.c). */
s32 RivalMessage_ChooseText(void);

/* ---- draw_pair.c */

/* The event slots set up from the rows of draws. */
void EventSlots_SetUp(void);

/* ---- event_prizes.c */

/* The underground mode's state kept in the context's copy. */
void Underground_KeepState(void);
/* The underground mode's state taken back from the copy. */
void Underground_RestoreState(void);
/* The entry fee of the mode's next event. */
s32 Event_GetFee(u8 mode);
/* The prize of the mode's next event. */
s32 Event_GetPrize(u8 mode);

/* ---- engine_tuning.c */

/* A mini-game's part won, when the score is above the record. */
void MiniGame_AwardPart(s32 score, s32 record, s32 fill, s32 colour);

/* ---- performance.c */

/* The points a group of packages adds to the current car. */
s32 Performance_SumGroup(s32 group);

/* ---- profile_flags.c */

/* The cars owned, a bit each. */
u32 Car_GetOwned(void);
/* How many cars the player owns. */
s32 Car_CountOwned(void);
/* Whether a car is locked, available or owned. */
u32 Car_GetLockState(u8 car);
/* A car given to the player. */
void Car_SetOwned(u8 car);
/* One flag of one field set. */
void Profile_SetNibble(u8 field, u8 bit);
/* Whether the player owns this car. */
bool32 Car_TestOwned(u8 car);
/* Whether one flag of one field is set. */
bool32 Profile_GetNibble(u8 field, u8 bit);
/* Its third argument, as a byte. */
u8 Package_GetLevelToBuy(u8 unused1, u16 unused2, u8 value);
/* A value's step in one row of the step table. */
s32 Steps_FindStep(u16 row, u8 value);
/* Whether a car has no body kit (cars 4, 9 and 13). */
bool32 Car_HasNoBodyKit(u16 id);
/* A career mode's number as a race mode. */
void Career_TranslateMode(void);
/* A career race's results recorded. */
void Career_RecordResults(void);
/* A new profile. */
void Profile_Reset(void);

/* ---- progress_gates.c */

/* The mini-game's bit of the unlocked mask. */
u32 MiniGames_TestMask(u16 game);
/* One of the sixteen small fields at +0x264. */
u32 ProgressGates_Get(s32 index);
/* Whether a level of the parts catalogue is open. */
bool32 Catalogue_TestGate(u8 gate);
/* Whether a car's gate is open. */
bool32 Car_TestLadderLock(u8 gate);
/* Whether a mini-game has been played. */
bool32 MiniGames_TestSpent(u8 game);
/* A mini-game unlocked. */
void MiniGames_Set(u16 game);
/* A mini-game marked as played. */
void MiniGames_SetSpent(u16 game);

/* ---- shop.c */

/* A car bought. */
s32 Shop_BuyCar(u8 car);
/* Buys a level of a performance part, or fits one that is owned. */
s32 Shop_BuyPart(u16 part, u8 level, u8 byMiniGame, u8 game);
/* A look bought, or one owned put on. */
s32 Shop_BuyLook(u8 look, u8 level, u8 group);

/* ---- underground_hooks.c */

/* The drift's score to beat (gScoreToBeat, 0x030062E0). */
s32 Drift_ComputeTargetScore(void);
/* The underground mode's car, points and race counts. */
struct UndergroundCounts *Underground_GetCounts(void);
/* The races won, all modes together. */
s32 Races_CountWins(void);
/* The races lost, all modes together. */
s32 Races_CountLosses(void);
/* Where a draw stands in a row of draws. */
s32 Draws_FindPlace(u8 draw, u8 row);
/* The draw at a place of a row. */
u32 Draws_GetAt(u8 place, u8 row);
/* Whether the current mode's row of draws has ended. */
bool32 Draws_IsRowEnded(void);
/* The event's race set up. */
s32 Event_StartRace(void);
/* The rewards a lead unlocks, counted. */
void Reward_CountUnlocked(s32 lead, s8 *first, s8 *last, s8 *count, u32 *text, u32 *shown,
                          s32 *message);
/* The level and the highest level set to 67. */
void Level_SetFinal(void);
/* The kept state forgotten, car 14's profile cleared. */
void Save_DeleteCurrentGame(void);
/* Whether the save reads back as written. */
bool32 Save_HasKeptGame(void);
s32 CarList_GetTradedCarRow(void);
void NewGame_HookA(void);
void NewGame_HookB(void);
/* Whether an event can be paid for. */
bool32 Event_CanAffordAny(void);
/* The twenty rivals' records cleared. */
void Rivals_ClearRecords(void);
/* The recorded bits cleared and their position reset. */
void RecordedBits_Clear(void);
/* The recorded bits' position reset. */
void RecordedBits_Rewind(void);
/* The race's score kept. */
bool32 Drift_CheckScore(void);

/* ---- the underground mode's money (src/data/career_money.c, car_lookups.c) */

/* A level's fee and prize (sPrizeRecords, rom:0x78C08C). */
struct PrizeRecord
{
    u8 drawKind;                /* +0x00: the kind of draws it is for */
    u8 level;                   /* +0x01: the lowest level it applies to */
    u16 fee;                    /* +0x02 */
    u16 prize;                  /* +0x04 */
} __attribute__((packed, aligned(2)));  /* six bytes: agbcc rounds a structure up to four */

extern const struct PrizeRecord sPrizeRecords[6];
extern const u8 sModeWinPoints[CAREER_MODE_COUNT];  /* the points a won event gives */

#endif /* GUARD_CAREER_H */
