/* rom:0x12B118..0x12B238 -- questions asked of the career's progress.
 *
 * The context keeps how far the player has come as a few counters and
 * masks: the parts and looks progress at partsProgress and the car progress at
 * carProgress (decode_save.PROGRESS_A_IN_RAM, PROGRESS_B_IN_RAM), and two masks
 * of mini-games at miniGamesSpent and miniGamesUnlocked (decode_front_end.MINI_GAMES_*).
 * A thing is open when its gate is not above the counter. */
#include "global.h"
#include "career.h"

#define GATE_BY_SCORE 99        /* a car gate opened by a score, not by the counter */

/* rom:0x12B118 -- the mini-game's bit of the unlocked mask: non-zero when unlocked. */
u32 MiniGames_TestMask(u16 game)
{
    return gContext->miniGamesUnlocked & (1 << game);
}

/* rom:0x12B138 -- one of the sixteen small fields at progressGates. */
u32 ProgressGates_Get(s32 index)
{
    return gContext->progressGates[index];
}

/* rom:0x12B14C -- the flags at rewardFlags under a mask. */
u32 Career_TestFlags(u32 mask)
{
    return gContext->rewardFlags & mask;
}

/* rom:0x12B164 -- whether a level of the parts catalogue is open: 1 or 0. */
bool32 Catalogue_TestGate(u8 gate)
{
    bool32 open = FALSE;

    if (gate <= gContext->partsProgress)
        open = TRUE;
    return open;
}

/* rom:0x12B184 -- whether a car's gate is open: 1 or 0. Gate 99 opens on
 * a score above 499 instead of the car progress. */
bool32 Car_TestLadderLock(u8 gate)
{
    bool32 open;

    if (gate == GATE_BY_SCORE)
    {
        if (gContext->stats[STAT_DISTANCE] > GATE_DISTANCE)
            return TRUE;
        return FALSE;
    }
    open = FALSE;
    if (gate <= gContext->carProgress)
        open = TRUE;
    return open;
}

/* rom:0x12B1D0 -- whether a mini-game has been played: 1 or 0. */
bool32 MiniGames_TestSpent(u8 game)
{
    if ((u32)gContext->miniGamesSpent >> game & 1)
        return TRUE;
    return FALSE;
}

/* rom:0x12B1F8 -- unlock a mini-game. */
void MiniGames_Set(u16 game)
{
    gContext->miniGamesUnlocked |= 1 << game;
}

/* rom:0x12B218 -- a mini-game has been played. */
void MiniGames_SetSpent(u16 game)
{
    gContext->miniGamesSpent |= 1 << game;
}
