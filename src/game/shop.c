/* rom:0x12B238..0x12B66C -- spending the points, and opening everything.
 *
 * The three purchases of the garage (a car, a performance part, a look)
 * ask the same questions in the same order: is it unlocked, is it owned
 * already, are there points enough, does the player confirm. Each answers
 * BUY_DONE, BUY_LOCKED, BUY_TOO_DEAR or BUY_REFUSED
 * (specs/NFSU2_SAVE_FORMAT.md, section 5c: the points at the context's points).
 *
 * Between them lie seven setters that put a part of the career at its
 * end. Nothing in the listing calls them by a direct call. */
#include "global.h"
#include "message_box.h"
#include "career.h"
#include "fixed_math.h"
#include "link_exchange.h"
#include "text_ids.h"

#define MESSAGE(text)   SHOW(text, MESSAGE_NO_LINE)

#define LOOKS_PER_GROUP 11

#define FLAG_FIRST  0x40        /* the two flags an event draws from, in the context's
                                   rewardFlags */
#define FLAG_SECOND 0x80

#define PART_PRICE 4

#define BUY_DONE     0
#define BUY_LOCKED   1
#define BUY_TOO_DEAR 2
#define BUY_REFUSED  (-1)

/* rom:0x12B238 -- draws one of two flags for an event that gives one,
 * sets it in the context and answers it; 0 for the other events. */
u32 Event_PickFlag(s32 event)
{
    if (sEventRecords[event][EVENT_HAS_FLAG] != 0)
    {
        if (Random_Next() & 1)
        {
            gContext->rewardFlags |= FLAG_FIRST;
            return FLAG_FIRST;
        }
        else
        {
            gContext->rewardFlags |= FLAG_SECOND;
            return FLAG_SECOND;
        }
    }
    return 0;
}

/* rom:0x12B29C -- opens every level of the parts catalogue. */
void UnlockAll_Parts(void)
{
    gContext->partsProgress = 100;
}

/* rom:0x12B2B0 -- opens every car, the one behind a score too. */
void UnlockAll_Cars(void)
{
    gContext->carProgress = 100;
    gContext->stats[STAT_DISTANCE] = 500;
}

/* rom:0x12B2D8 -- marks every mini-game as played. */
void UnlockAll_MiniGamesPlayed(void)
{
    gContext->miniGamesSpent = 0xFFFF;
}

/* rom:0x12B2F4 -- finishes every event of the five modes. */
void UnlockAll_Events(void)
{
    s32 mode;

    for (mode = 0; mode < CAREER_MODE_COUNT; mode++)
        gContext->eventsDone[mode] = sModeEvents[mode][MODE_EVENT_COUNT];
    gContext->careerDone = 1;
}

/* rom:0x12B334 -- puts the sixteen small fields at their highest, 5. */
void UnlockAll_SmallFields(void)
{
    s32 i;

    for (i = 0; i < 16; i++)
        gContext->progressGates[i] = GATE_TOP;
}

/* rom:0x12B358 -- sets every flag. */
void UnlockAll_Flags(void)
{
    gContext->rewardFlags = -1;
}

/* rom:0x12B370 -- unlocks every mini-game. */
void UnlockAll_MiniGames(void)
{
    gContext->miniGamesUnlocked = 0xFFFF;
}

/* rom:0x12B388 -- buys a car. While gLinkMode is set nothing is
 * asked and no value is returned: the cartridge leaves its argument in r0.
 * The table has its own variable: without it the compiler loads the
 * table's address after the index, and the cartridge loads it before. */
s32 Shop_BuyCar(u8 car)
{
    const struct CarRecord *table;
    const struct CarRecord *record;

    if (gLinkMode == LINK_NONE)
    {
        table = sCarMenuNames;
        record = &table[car];
        if (!Car_TestLadderLock(record->ladderGate))
        {
            MESSAGE(TEXT_CAR_IS_LOCKED);
            return BUY_LOCKED;
        }
        if (Car_TestOwned(car))
        {
            MESSAGE(TEXT_ALL_READY_OWN);
            return BUY_REFUSED;
        }
        if (gContext->points < record->price)
        {
            MESSAGE(TEXT_NOT_ENOUGH_POINTS);
            return BUY_TOO_DEAR;
        }
        if (CONFIRM(TEXT_SURE_PURCHASE_CAR, -1))
        {
            gContext->points -= record->price;
            Car_SetOwned(car);
            return BUY_DONE;
        }
        return BUY_REFUSED;
    }
}

/* rom:0x12B464 -- buys a level of a performance part, or fits one that is
 * owned. Level 0 is the stock part. A part is opened by the catalogue's
 * progress, or by a mini-game when byMiniGame is set. */
s32 Shop_BuyPart(u16 part, u8 level, u8 byMiniGame, u8 game)
{
    u8 field;
    u16 open;

    if (level == 0)
    {
        if (CONFIRM(TEXT_SURE_INSTALL_PART, -1))
        {
            MESSAGE(TEXT_UPGRADE_INSTALLED);
            return BUY_DONE;
        }
        return BUY_REFUSED;
    }
    level--;
    field = sPartsForSale[part].profileField;
    if (byMiniGame)
        open = MiniGames_TestSpent(game);
    else
        open = Catalogue_TestGate(sPartsForSale[part].gate);
    if (!open)
    {
        MESSAGE(TEXT_PART_IS_LOCKED);
        return BUY_LOCKED;
    }
    if (Profile_GetNibble(field, level))
    {
        if (CONFIRM(TEXT_SURE_INSTALL_PART, -1))
        {
            MESSAGE(TEXT_UPGRADE_INSTALLED);
            return BUY_DONE;
        }
        return BUY_REFUSED;
    }
    if (gContext->points < PART_PRICE)
    {
        MESSAGE(TEXT_NOT_ENOUGH_POINTS);
        return BUY_TOO_DEAR;
    }
    if (CONFIRM(TEXT_SURE_PURCHASE_PART,
                gLanguage == LANGUAGE_ITALIAN ? -1 : TEXT_SURE_PURCHASE_PART_2))
    {
        gContext->points -= PART_PRICE;
        Profile_SetNibble(field, level);
        return BUY_DONE;
    }
    return BUY_REFUSED;
}

/* rom:0x12B5C4 -- fits a look; looks cost nothing once the catalogue has
 * reached them. Level 0 is the stock look. */
s32 Shop_BuyLook(u8 look, u8 level, u8 group)
{
    s32 index;

    if (level == 0)
    {
        if (CONFIRM(TEXT_SURE_INSTALL_PART, -1))
        {
            MESSAGE(TEXT_UPGRADE_INSTALLED);
            return BUY_DONE;
        }
        return BUY_REFUSED;
    }
    index = (group - 1) * LOOKS_PER_GROUP + look;
    if (!Catalogue_TestGate(sLooksForSale[index].gate))
    {
        MESSAGE(TEXT_PART_IS_LOCKED);
        return BUY_LOCKED;
    }
    if (CONFIRM(TEXT_SURE_INSTALL_PART, -1))
    {
        MESSAGE(TEXT_UPGRADE_INSTALLED);
        return BUY_DONE;
    }
    return BUY_REFUSED;
}
