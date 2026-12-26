/* rom:0x135C84..0x135D28 -- the sound driver's first routines: a pitch
 * index to a rate, and mode A's pitch index from a note. The driver is
 * the one specs/NFSU2_AUDIO.md reads (a Logik State engine, as in
 * Driv3r; the section numbers are that spec's). The step's other
 * half is in sound_dma.c. */
#include "global.h"
#include "sound_driver.h"

s32 Div(s32 numerator, s32 denominator);
s32 DivRem(s32 numerator, s32 denominator);

#define OCTAVE_STEPS        768     /* an octave in 64ths of a semitone */
#define TOP_PITCH           7680
#define MODE_A_TOP          7616    /* the top less one semitone (64) */

/* rom:0x135C84 -- a pitch index (64ths of a semitone below the top) to
 * a rate: one octave of rates and a shift (section 32). */
u32 Driver_ComputeStep(s32 index)
{
    s32 octave;
    const u16 *rates;

    index = TOP_PITCH - index;
    octave = Div(index, OCTAVE_STEPS);
    rates = sOctaveRates;               /* matching: its address loaded before the second divide */
    return (u32)(rates[DivRem(index, OCTAVE_STEPS)] << 2) >> (7 - octave);
}

/* rom:0x135CC8 -- mode A's pitch: the index from the note, the
 * instrument's semitones and its fine tune, written over the note, then
 * the slide and the vibrato added and the step set (section 32):
 * index = 7616 - 64 * (note + semitones - 2) - (fine >> 1).
 * matching: the test of the note after the row is computed. Its body is
 * dead (the index is set again before any use) and nothing of it is left
 * in the cartridge, but the compiler removes the comparison only after
 * registers are handed out: until then the note is alive in r0 across
 * the row's two shifts, and their temporary takes r1 as in the cartridge.
 * Without the test it takes r0. Which comparison stood there, and what
 * its body set, is not known. The row is set twice so that it leaves the
 * note's register. */
void Driver_SetModeAPitch(struct SoundChannel *channel)
{
    s32 note = channel->semitones - 1;
    u16 *pitch = &channel->pitch;
    s32 row;
    u16 index;

    note += *pitch;
    row = note - 1;
    row = (u16)row << 6;
    if (note != 0)
        index = 0;
    index = MODE_A_TOP - row - ((s16)channel->fineTune >> 1);
    *pitch = index;
    channel->step = Div(Driver_ComputeStep(index + channel->slide + channel->vibrato) << 12,
                        gSoundEngine->mixRate);
}
