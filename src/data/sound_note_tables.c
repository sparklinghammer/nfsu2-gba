/* rom:0x78E7AC..0x78E7D0 -- mode B's steps for each mixing rate, in the
 * order of sMixingRates (sound_rates.c). The tables are in sound_steps.c. */
#include "global.h"
#include "sound_driver.h"

const u32 *const sNoteTables[9] =
{
    sNoteSteps10512,
    sNoteSteps13379,
    sNoteSteps15282,
    sNoteSteps18157,
    sNoteSteps21024,
    sNoteSteps26758,
    sNoteSteps31536,
    sNoteSteps36314,
    sNoteSteps44100,
};
