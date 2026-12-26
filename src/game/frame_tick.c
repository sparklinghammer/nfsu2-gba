/* rom:0x0FC2D8..0x0FC460 -- the frame's interrupt routine. Readings by the
 * code and by specs/NFSU2_AUDIO.md (the driver's three calls). */
#include "global.h"
#include "link_serial.h"
#include "scene.h"
#include "game_state.h"
#include "link_exchange.h"
#include "sound.h"
#include "sound_driver.h"
#include "palette.h"
#include "race.h"
#include "gba_registers.h"

void CpuSet(const void *src, void *dest, u32 control);
void SoftReset(u32 flags);

#define CPU_SET_FILL_32     0x05000000      /* fill, 32 bits a unit */
#define PLTT_WORDS          0x100
#define RESET_KEYS          0x000F          /* A, B, Select and Start */
#define DMA_STOP_MASK       0xC5FF          /* the start timing, the repeat and the DRQ bits
                                               cleared */
#define DMA_ENABLE_MASK     0x7FFF

/* A DMA channel stopped: its control's timing bits cleared, then its
 * enable bit, then read back. */
#define DMA_STOP(regs)                          \
{                                               \
    vu16 *dma = (vu16 *)(regs);                 \
    dma[5] &= DMA_STOP_MASK;                    \
    dma[5] &= DMA_ENABLE_MASK;                  \
    dma[5];                                     \
}

/* rom:0x0FC2D8 -- the frame's interrupt routine: the sound driver's frame
 * handed over; the tick, the race's frames (outside a race's end, while
 * racing), the frame counter and the link's count advanced; the driver's
 * tick and buffers; the sky gradient's first colour (from the scene's line,
 * the horizon and the view's shake); Link_CountDownTimer. A, B, Select and Start
 * held together reset the console: interrupts off, the sound silenced, the
 * palette cleared, the four DMA channels stopped, and once the keys are
 * let go SoftReset. Then the interrupt's flags. */
void Main_TickFrame(void)
{
    Driver_HandOverFrame();
    gAudioTick++;
    if (gRaceEnd == RACE_END_NONE && gRacePhase == RACE_RUNNING)
        gRaceFrames++;
    gFrameCount++;
    gLinkFrames++;
    Driver_Tick();
    Driver_FlipBuffers();
    if (gSceneDescription != NULL)
        gGradientNext = gSkyGradient + (gSceneDescription->gradientLine - (gHorizonLine >> 1))
                          - (gViewShake[1] >> 1);
    Link_CountDownTimer();
    if ((gKeysHeld & RESET_KEYS) == RESET_KEYS)
    {
        u32 zero;

        REG_IME = 0;
        Sound_StopAll();
        zero = 0;
        CpuSet(&zero, PLTT, CPU_SET_FILL_32 | PLTT_WORDS);
        DMA_STOP(REG_ADDR_DMA0);
        DMA_STOP(REG_ADDR_DMA0 + 12);
        DMA_STOP(REG_ADDR_DMA0 + 24);
        DMA_STOP(REG_ADDR_DMA3);
        while ((gKeysHeld & RESET_KEYS) == RESET_KEYS)
            Input_ReadFrame();
        SoftReset(0xFF);
    }
    REG_DISPSTAT &= 0xFF;
    REG_IME = 0;
    INTR_CHECK |= 1;
    gFrameFlags |= 1;
    REG_IME = 1;
}
