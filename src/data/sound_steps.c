/* rom:0x138220..0x141300 -- the notes of the sound driver's mode B: the
 * periods, then for each of the nine mixing rates the step through a sample
 * that plays each period (specs/NFSU2_AUDIO.md section 47). No module of this
 * game uses mode B: the driver carries it.
 *
 * The periods are listed once, in include/sound_periods.inc, and each table
 * here works its entries out from them. The driver does the same division
 * itself for a note with a slide or a fine tune. */
#include "global.h"
#include "sound_driver.h"

#define AMIGA_CLOCK     7093789         /* Hz, twice a PAL Amiga's sound clock */
#define PERIOD_ROOM     976             /* the room of a table; the 488 periods fill half */

/* The step, in 4096ths of a sample, that plays a period at a mixing rate:
 * the period's own rate in Hz over the mixer's. */
#define STEP(period, rate)  (((AMIGA_CLOCK / (2 * (period))) << 12) / (rate))

const u16 sPeriodTable[PERIOD_ROOM] =
{
#define P(period)   period,
#include "sound_periods.inc"
#undef P
};

const u32 sNoteSteps10512[PERIOD_ROOM] =
{
#define P(period)   STEP(period, 10512),
#include "sound_periods.inc"
#undef P
};

const u32 sNoteSteps13379[PERIOD_ROOM] =
{
#define P(period)   STEP(period, 13379),
#include "sound_periods.inc"
#undef P
};

const u32 sNoteSteps15282[PERIOD_ROOM] =
{
#define P(period)   STEP(period, 15282),
#include "sound_periods.inc"
#undef P
};

const u32 sNoteSteps18157[PERIOD_ROOM] =
{
#define P(period)   STEP(period, 18157),
#include "sound_periods.inc"
#undef P
};

const u32 sNoteSteps21024[PERIOD_ROOM] =
{
#define P(period)   STEP(period, 21024),
#include "sound_periods.inc"
#undef P
};

const u32 sNoteSteps26758[PERIOD_ROOM] =
{
#define P(period)   STEP(period, 26758),
#include "sound_periods.inc"
#undef P
};

const u32 sNoteSteps31536[PERIOD_ROOM] =
{
#define P(period)   STEP(period, 31536),
#include "sound_periods.inc"
#undef P
};

const u32 sNoteSteps36314[PERIOD_ROOM] =
{
#define P(period)   STEP(period, 36314),
#include "sound_periods.inc"
#undef P
};

const u32 sNoteSteps44100[PERIOD_ROOM] =
{
#define P(period)   STEP(period, 44100),
#include "sound_periods.inc"
#undef P
};
