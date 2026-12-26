/* rom:0x12C290..0x12C974 -- the profile header made ready for a save, and
 * read back after a load.
 *
 * The header is the 64 bytes at the context's header that the save copies whole
 * (specs/NFSU2_SAVE_FORMAT.md, the profile header and its byte table). */
#include "global.h"
#include "save.h"

/* The player's statistics are the context's stats[] (STAT_ indices in
 * global.h). The header keeps eight of them in the order the PLAYER STATS
 * screen lists them (the save spec's table of header bytes 42 to 57);
 * counters 7 and 9 are not saved. */

/* rom:0x12C290 -- copies the profile into its header, field by field,
 * then packs the 38 settings. */
void Save_PackHeader(void)
{
    s32 i;

    gContext->header.points = gContext->points;
    gContext->header.ownedCars = gContext->ownedCars;
    gContext->header.flags260 = gContext->rewardFlags;
    gContext->header.miniGamesSpent = gContext->miniGamesSpent;

    gContext->header.unlock0 = gContext->progressGates[0];
    gContext->header.unlock1 = gContext->progressGates[1];
    gContext->header.unlock2 = gContext->progressGates[2];
    gContext->header.unlock3 = gContext->progressGates[3];
    gContext->header.unlock4 = gContext->progressGates[4];
    gContext->header.unlock5 = gContext->progressGates[5];
    gContext->header.unlock6 = gContext->progressGates[6];
    gContext->header.unlock7 = gContext->progressGates[7];
    gContext->header.unlock8 = gContext->progressGates[8];
    gContext->header.unlock9 = gContext->progressGates[9];
    gContext->header.unlock10 = gContext->progressGates[10];
    gContext->header.unlock11 = gContext->progressGates[11];
    gContext->header.unlock12 = gContext->progressGates[12];
    gContext->header.unlock13 = gContext->progressGates[13];
    gContext->header.unlock14 = gContext->progressGates[14];
    gContext->header.unlock15 = gContext->progressGates[15];

    gContext->header.partsProgress = gContext->partsProgress;
    gContext->header.currentCar = gCurrentCar;
    for (i = 0; i < CAREER_MODE_COUNT; i++)
        gContext->header.eventsDone[i] = gContext->eventsDone[i];
    gContext->header.flag74D = gContext->careerDone;
    gContext->header.miniGamesUnlocked = gContext->miniGamesUnlocked;
    gContext->header.carProgress = gContext->carProgress;
    gContext->header.flag74E = gContext->careerStarted;

    gContext->header.stats[0] = gContext->stats[STAT_DISTANCE];
    gContext->header.stats[1] = gContext->stats[STAT_COLLISIONS];
    gContext->header.stats[2] = gContext->stats[STAT_NITROUS];
    gContext->header.stats[3] = gContext->stats[STAT_RUBBER];
    gContext->header.stats[4] = gContext->stats[STAT_WINS];
    gContext->header.stats[5] = gContext->stats[STAT_LOSSES];
    gContext->header.stats[6] = gContext->stats[STAT_FASTEST];
    gContext->header.stats[7] = gContext->stats[STAT_BEST_JUMP];

    Profile_PackNibbles();
}

/* rom:0x12C6B8 -- the reverse: the profile from its header, field by
 * field, then the 38 settings unpacked. The current car is not checked: its
 * five bits can say 18 to 31, which no table has, and the garage then stops
 * the game (specs/NFSU2_SAVE_FORMAT.md, "A save value that wedges the game"). */
void Save_UnpackHeader(void)
{
    s32 i;

    gContext->points = gContext->header.points;
    gContext->ownedCars = gContext->header.ownedCars;
    gContext->rewardFlags = gContext->header.flags260;
    gContext->miniGamesSpent = gContext->header.miniGamesSpent;

    /* matching: the sixteen bytes are written through a pointer, not as
     * array elements. agbcc writes a byte of a structure as a bit field
     * (load, mask, store; the value first), and the cartridge does so for
     * every other byte here; for these sixteen it computes the address
     * first and stores directly, which only an indirection gives. */
    *(gContext->progressGates + 0) = gContext->header.unlock0;
    *(gContext->progressGates + 1) = gContext->header.unlock1;
    *(gContext->progressGates + 2) = gContext->header.unlock2;
    *(gContext->progressGates + 3) = gContext->header.unlock3;
    *(gContext->progressGates + 4) = gContext->header.unlock4;
    *(gContext->progressGates + 5) = gContext->header.unlock5;
    *(gContext->progressGates + 6) = gContext->header.unlock6;
    *(gContext->progressGates + 7) = gContext->header.unlock7;
    *(gContext->progressGates + 8) = gContext->header.unlock8;
    *(gContext->progressGates + 9) = gContext->header.unlock9;
    *(gContext->progressGates + 10) = gContext->header.unlock10;
    *(gContext->progressGates + 11) = gContext->header.unlock11;
    *(gContext->progressGates + 12) = gContext->header.unlock12;
    *(gContext->progressGates + 13) = gContext->header.unlock13;
    *(gContext->progressGates + 14) = gContext->header.unlock14;
    *(gContext->progressGates + 15) = gContext->header.unlock15;

    gContext->partsProgress = gContext->header.partsProgress;
    gCurrentCar = gContext->header.currentCar;
    gContext->savedCurrentCar = gCurrentCar;
    for (i = 0; i < CAREER_MODE_COUNT; i++)
        gContext->eventsDone[i] = gContext->header.eventsDone[i];
    gContext->careerDone = gContext->header.flag74D;
    gContext->miniGamesUnlocked = gContext->header.miniGamesUnlocked;
    gContext->carProgress = gContext->header.carProgress;
    gContext->careerStarted = gContext->header.flag74E;

    gContext->stats[STAT_DISTANCE] = gContext->header.stats[0];
    gContext->stats[STAT_COLLISIONS] = gContext->header.stats[1];
    gContext->stats[STAT_NITROUS] = gContext->header.stats[2];
    gContext->stats[STAT_RUBBER] = gContext->header.stats[3];
    gContext->stats[STAT_WINS] = gContext->header.stats[4];
    gContext->stats[STAT_LOSSES] = gContext->header.stats[5];
    gContext->stats[STAT_FASTEST] = gContext->header.stats[6];
    gContext->stats[STAT_BEST_JUMP] = gContext->header.stats[7];

    Profile_UnpackNibbles();
}
