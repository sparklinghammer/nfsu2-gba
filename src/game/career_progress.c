/* rom:0x12AFF0..0x12B118 -- the career's progress, reset for a new
 * profile or opened all at once.
 *
 * The reset is called by Profile_Reset (profile_flags.c); it holds the
 * store at 0x12B03C that the save spec names as the reset of partsProgress
 * (decode_save.PROGRESS_RESET). Where this source file began is not known.
 *
 * Nothing in the image calls the opening (specs/NFSU2_SAVE_FORMAT.md, the
 * routines that touch rewardFlags; decode_save.PROGRESS_FORCED). It does what
 * the seven setters of shop.c (0x12B29C to 0x12B370) do, in their order.
 * matching: there they are inlined copies -- the two loops keep their
 * constant offset inside the loop, which only an inlined body gives (see
 * include/career.h) -- while shop.c's own setters are written out:
 * written as calls to these, its two loops stop matching. The reset's own
 * loop is written out too: it hoists its constant. */
#include "global.h"
#include "message_box.h"
#include "career.h"
#include "text.h"
#include "text_ids.h"

#define MESSAGE(text)   SHOW((u32)(text), MESSAGE_NO_LINE)

extern const char sMessageSeparator[];                  /* what separates the parts of a message */

#define LOOK_COUNT          44
#define NOTHING_OPENED      0xFF
#define PARTS_STEP_SECOND   30
#define PARTS_STEP_THIRD    60

#define NO_FIELD 0xFF

/* The small field the event's first reward raises. */
#define REWARDED_GATE gContext->progressGates[sEventRecords[event][EVENT_REWARD_FIELD_A]]

/* rom:0x12AC68 -- what a won event gives: up to two of the sixteen small
 * fields raised to the event's levels (never lowered), and the event's
 * flags, kept in lastRewardFlags and added to rewardFlags. Its one caller is
 * Career_RecordResults (specs/NFSU2_SAVE_FORMAT.md; extract_track
 * EVENT_FLAG_REWARDS_ENTRY). */
void Event_GiveFlagRewards(s32 event)
{
    if (sEventRecords[event][EVENT_REWARD_FIELD_A] != NO_FIELD
        && sEventRecords[event][EVENT_REWARD_LEVEL_A] > REWARDED_GATE)
        REWARDED_GATE = sEventRecords[event][EVENT_REWARD_LEVEL_A];
    /* As the cartridge has it: the second reward is tested on its own
     * field but compared with, and written to, the first one's. */
    if (sEventRecords[event][EVENT_REWARD_FIELD_B] != NO_FIELD
        && sEventRecords[event][EVENT_REWARD_LEVEL_B] > REWARDED_GATE)
        REWARDED_GATE = sEventRecords[event][EVENT_REWARD_LEVEL_B];
    gContext->lastRewardFlags = sEventRecords[event][EVENT_REWARD_FLAGS];
    gContext->rewardFlags |= sEventRecords[event][EVENT_REWARD_FLAGS];
}

/* rom:0x12AD08 -- one step more of the car ladder, after a won event. Each
 * car that opens at the new step is announced ("UNLOCKED: name") and its
 * index kept in unlockedCar; the first such car ends the search, unless its
 * record asks for the fixed text instead, which lets the search go on. */
void Career_AdvanceProgressB(void)
{
    char text[100];
    s32 i;

    gContext->carProgress++;
    gContext->unlockedCar = NOTHING_OPENED;
    for (i = 0; i < CAR_COUNT; i++)
    {
        if (sCarMenuNames[i].ladderGate == gContext->carProgress)
        {
            if (sCarMenuNames[i].isNfsCar == 0)
            {
                Text_Copy(text, Text_ResolveString(gLanguage, TEXT_UNLOCKED));
                strcat(text, sMessageSeparator);
                strcat(text, Text_ResolveString(gLanguage, sCarMenuNames[i].name));
                MESSAGE(text);
                gContext->unlockedCar = i;
                break;
            }
            MESSAGE(TEXT_NFSCARUNLOCKED);
            gContext->unlockedCar = i;
        }
    }
}

/* rom:0x12ADE0 -- one step more of the parts catalogue, after a won event.
 * If a look opens at the new step, says so ("UNLOCKED: name, kind") and
 * keeps its index in unlockedLook. Steps 30 and 60 have a message of their own,
 * and leave 2 or 3 in partsStepUnlocked. */
void Career_AdvanceProgressA(void)
{
    char text[120];
    s32 i;

    gContext->partsProgress++;
    gContext->unlockedLook = NOTHING_OPENED;
    for (i = 0; i < LOOK_COUNT; i++)
    {
        if (sLooksForSale[i].gate == gContext->partsProgress)
        {
            Text_Copy(text, Text_ResolveString(gLanguage, TEXT_UNLOCKED));
            strcat(text, sMessageSeparator);
            strcat(text, Text_ResolveString(gLanguage, sLooksForSale[i].name));
            strcat(text, sMessageSeparator);
            if (sLooksForSale[i].kind == 1)
                strcat(text, Text_ResolveString(gLanguage, TEXT_UGLEVEL1));
            else if (sLooksForSale[i].kind == 2)
                strcat(text, Text_ResolveString(gLanguage, TEXT_UGLEVEL2));
            else if (sLooksForSale[i].kind == 3)
                strcat(text, Text_ResolveString(gLanguage, TEXT_UGLEVEL3));
            else if (sLooksForSale[i].kind == 4)
                strcat(text, Text_ResolveString(gLanguage, TEXT_UGLEVEL4));
            MESSAGE(text);
            gContext->unlockedLook = i;
            break;
        }
    }

    gContext->partsStepUnlocked = NOTHING_OPENED;
    if (gContext->partsProgress == PARTS_STEP_SECOND)
    {
        Text_Copy(text, Text_ResolveString(gLanguage, TEXT_UNLOCKED));
        strcat(text, sMessageSeparator);
        strcat(text, Text_ResolveString(gLanguage, TEXT_PERFORMANCE));
        strcat(text, sMessageSeparator);
        strcat(text, Text_ResolveString(gLanguage, TEXT_UGLEVEL2));
        MESSAGE(text);
        gContext->partsStepUnlocked = 2;
    }
    else if (gContext->partsProgress == PARTS_STEP_THIRD)
    {
        Text_Copy(text, Text_ResolveString(gLanguage, TEXT_UNLOCKED));
        strcat(text, sMessageSeparator);
        strcat(text, Text_ResolveString(gLanguage, TEXT_PERFORMANCE));
        strcat(text, sMessageSeparator);
        strcat(text, Text_ResolveString(gLanguage, TEXT_UGLEVEL3));
        MESSAGE(text);
        gContext->partsStepUnlocked = 3;
    }
}

#define SMALL_FIELDS   16

/* rom:0x12AFF0 -- the career's progress as a new profile has it. */
void Career_ResetProgress(void)
{
    s32 i;

    for (i = 0; i < SMALL_FIELDS; i++)
        gContext->progressGates[i] = 0;
    gContext->progressGates[GATE_CITY_HALL] = 1;
    gContext->progressGates[GATE_FREEWAY] = 1;
    gContext->progressGates[GATE_MAIN_STREET_DRAG] = 1;
    gContext->progressGates[GATE_DOCKS_DRIFT] = 1;
    gContext->rewardFlags = 0xF;
    gContext->partsProgress = 0;
    gContext->carProgress = 0;
    gContext->miniGamesSpent = 0;
    gContext->miniGamesUnlocked = 1;
}

/* As UnlockAll_Parts: every level of the parts catalogue. */
static inline void OpenParts(void)
{
    gContext->partsProgress = 100;
}

/* As UnlockAll_Cars: every car, the one behind a score too. */
static inline void OpenCars(void)
{
    gContext->carProgress = 100;
    gContext->stats[STAT_DISTANCE] = 500;
}

/* As UnlockAll_MiniGamesPlayed: every mini-game marked as played. */
static inline void SpendMiniGames(void)
{
    gContext->miniGamesSpent = 0xFFFF;
}

/* As UnlockAll_Events: every event of the five modes finished. */
static inline void FinishEvents(void)
{
    s32 mode;

    for (mode = 0; mode < CAREER_MODE_COUNT; mode++)
        gContext->eventsDone[mode] = sModeEvents[mode][MODE_EVENT_COUNT];
    gContext->careerDone = 1;
}

/* As UnlockAll_SmallFields: the sixteen small fields at their highest. */
static inline void FillSmallFields(void)
{
    s32 i;

    for (i = 0; i < SMALL_FIELDS; i++)
        gContext->progressGates[i] = GATE_TOP;
}

/* As UnlockAll_Flags: every flag set. */
static inline void SetAllFlags(void)
{
    gContext->rewardFlags = -1;
}

/* As UnlockAll_MiniGames: every mini-game unlocked. */
static inline void UnlockMiniGames(void)
{
    gContext->miniGamesUnlocked = 0xFFFF;
}

/* rom:0x12B074 -- the seven above, one after the other. */
void UnlockAll_Run(void)
{
    OpenParts();
    OpenCars();
    SpendMiniGames();
    FinishEvents();
    FillSmallFields();
    SetAllFlags();
    UnlockMiniGames();
}
