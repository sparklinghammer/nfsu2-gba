/* rom:0x135D28..0x135F60 -- the sound driver: a channel's step from its
 * pitch index, and direct sound's DMA and timer set up and stopped
 * (specs/NFSU2_AUDIO.md, whose section numbers are cited).
 * Driver_StopDma was matched in the three-hundred-and-ninety-fourth
 * batch (docs/NFSU2_DECOMPILATION.md). */
#include "global.h"
#include "sound_driver.h"
#include "sound.h"
#include "gba_registers.h"

s32 Div(s32 numerator, s32 denominator);
void *memset();

#define DMA_MODE_A          1
#define DMA_MODE_AB         2
#define SOUNDCNT_H_A        0x0B0E      /* direct sound A on both sides, timer 0, FIFO reset */
#define SOUNDCNT_H_AB       0xBB0E      /* A and B, both reset; reads back 0x330E (section 26) */
#define DMA_FIFO            0xB600      /* enable, sound FIFO timing, 32 bits, repeat */
#define TIMER_ON            0x80
#define DMA_STOP_KEEP       0x499F0000  /* what the stop keeps of DMA1's word */
#define DMA_STOP_MODE       0x84400004  /* enable, 32 bits, fixed destination, count 4 */

/* rom:0x135D28 -- the step again from the index as it stands, with the
 * slide and the vibrato (section 79). */
void Driver_RecomputeStep(struct SoundChannel *channel)
{
    channel->step = Div(Driver_ComputeStep(channel->pitch + channel->slide + channel->vibrato)
                        << 12,
                        gSoundEngine->mixRate);
}

/* rom:0x135D5C -- meant to wait for a scanline, but it reads DISPCNT at
 * 0x04000000, not VCOUNT at 0x04000006: it waits for the display control
 * to equal the value. No call reaches it in the listing. */
void Driver_WaitForDispcnt(s32 line)
{
    while (REG_DISPCNT != line)
        ;
}

/* rom:0x135D6C -- meant to wait until the scanline changes; it reads
 * DISPCNT too, so with the 62 and 61 that Driver_SetUpDma passes it
 * returns at once unless DISPCNT holds that value. */
void Driver_WaitWhileDispcnt(s32 line)
{
    while (REG_DISPCNT == line)
        ;
}

/* rom:0x135D7C -- direct sound fed by DMA from the mixing buffer at the
 * rate given: mode 1, FIFO A alone; mode 2, FIFO A and B from the same
 * buffer, the mode the game uses (section 26). The rate's tables give
 * timer 0's reload, the buffer's length and the mixing rate. */
void Driver_SetUpDma(const void *buffer, s32 rate, s32 mode)
{
    u16 reload;                         /* matching: the reload read before the timer's address */

    if (mode == DMA_MODE_A)
    {
        REG_DMA1CNT_H = 0;
        REG_SOUNDCNT_X = 0;
        REG_SOUNDCNT_H = SOUNDCNT_H_A;
        REG_DMA1SAD = (u32)buffer;
        REG_DMA1DAD = REG_FIFO_A;
        REG_TM0CNT_H = 0;
        gSoundEngine->bufferLength = sDmaBufferLengths[rate];
        reload = sTimerReloads[rate];
        REG_TM0CNT_L = reload;
        Driver_WaitWhileDispcnt(62);
        Driver_WaitWhileDispcnt(61);
        REG_DMA1CNT_H = DMA_FIFO;
        REG_TM0CNT_H = TIMER_ON;
    }
    else if (mode == DMA_MODE_AB)
    {
        REG_DMA1CNT_H = 0;
        REG_DMA2CNT_H = 0;
        REG_SOUNDCNT_X = 0;
        REG_SOUNDCNT_H = SOUNDCNT_H_AB;
        REG_DMA1SAD = (u32)buffer;
        REG_DMA1DAD = REG_FIFO_A;
        REG_DMA2SAD = (u32)buffer;
        REG_DMA2DAD = REG_FIFO_B;
        REG_TM0CNT_H = 0;
        gSoundEngine->bufferLength = sDmaBufferLengths[rate];
        reload = sTimerReloads[rate];
        REG_TM0CNT_L = reload;
        Driver_WaitWhileDispcnt(62);
        Driver_WaitWhileDispcnt(61);
        REG_DMA1CNT_H = DMA_FIFO;
        REG_DMA2CNT_H = DMA_FIFO;
        REG_TM0CNT_H = TIMER_ON;
    }
    gSoundEngine->appliedRate = rate;
    gSoundEngine->requestedRate = rate;
    gSoundEngine->mixRate = sMixingRates[rate];
    gSoundEngine->noteTable = sNoteTables[rate];
}

/* rom:0x135EC4 -- direct sound stopped: the music silenced and the effect
 * channels' gains zeroed, the two DMAs set back to four-word transfers
 * and disabled, timer 0 stopped, the current player's twelve channels
 * cleared, then the sound's stop (sound_output.c).
 * The first DMA's count is written from its whole word, masked and given
 * DMA_STOP_MODE; the halfword stores keep only the low half, the count 4.
 * matching:
 * - the constant is in a variable of its own, set after the mask, and the
 *   second DMA's count is written from it: the cartridge stores the
 *   32-bit register (strh r1). Written as a literal, the count is
 *   narrowed to 4 when the statement is read;
 * - an empty do { } while (0) stands between the two stores. agbcc's
 *   first CSE pass stops at a loop's end, so it no longer knows the
 *   variable's value and does not fold its low half to 4 (movs #4).
 *   What the statement was in the original (an empty macro, most
 *   likely) is not known; a dead test or if (0) there does not do it;
 * - one pointer reaches DMA1's count (its word read through it) and then
 *   DMA2's control, another DMA1's control and then timer 0's: the
 *   cartridge's adds r2, #14 and adds r1, #60. */
void Driver_StopDma(void)
{
    u32 i;
    u32 control;
    u32 mode;
    vu16 *reg;
    vu16 *high;

    Music_Silence();
    for (i = 0; i < gSoundPlayer->effectChannels; i++)
        Channel_ZeroGain(i);
    reg = &REG_DMA1CNT_L;
    control = *(vu32 *)reg & DMA_STOP_KEEP;
    mode = DMA_STOP_MODE;
    control |= mode;
    *reg = control;
    do
    {
    } while (0);
    REG_DMA2CNT_L = mode;
    high = &REG_DMA1CNT_H;
    reg = &REG_DMA2CNT_H;
    *high = 0;
    *reg = 0;
    high = &REG_TM0CNT_H;
    *high = 0;
    gSoundEngine->dmaSetUp = 0;
    for (i = 0; i < PLAYER_CHANNELS; i++)
        memset(CHANNEL_AT(gSoundPlayer, i), 0, sizeof(struct SoundChannel));
    Driver_Stop();
}
