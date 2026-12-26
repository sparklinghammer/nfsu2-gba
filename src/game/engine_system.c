/* rom:0x14625C..0x1463C0 -- the engine layer's system routines: the
 * console started (wait states, every memory cleared, the interrupt
 * handler copied to IWRAM and installed), a callback run once or for
 * ever, the sound mixer's interrupts enabled, and empty hooks. A routine
 * that takes a pointer answers -1 when it is NULL. The timers follow in
 * src/game/engine_timer.c. */
#include "global.h"
#include "engine_calls.h"
#include "memory.h"
#include "gba_registers.h"

extern u16 gClipIndices[];                  /* eight halfwords, set to 0 to 7 */

#define INTR_VECTOR         (*(void **)0x03007FFC)

#define EWRAM_BYTES         0x40000
#define IWRAM               ((void *)0x03000000)
#define IWRAM_CLEARED       0x7E00      /* all but the stacks' 512 bytes */
#define VRAM_BYTES          0x18000
#define OAM_BYTES           0x400
#define PLTT_BYTES          0x400

#define IE_GAME             0x2005      /* V-blank, V-count and cartridge */
#define IE_SOUND            0x0601      /* V-blank and the two sound DMAs */
#define FIRST_LINE_HIDDEN   160         /* the first line of the V-blank */

#define SYSTEM_FAILED       (-1)
#define SYSTEM_NO_CARTRIDGE (-3)

/* rom:0x14625C -- the console started: `bytes` of interrupt handler from
 * `handler` copied to `room` in IWRAM and installed, every memory cleared
 * first while the screen is in its V-blank, and `setup` called before the
 * interrupts are enabled. Answers -3 when the cartridge check fails. */
s32 System_Start(const void *handler, void *room, u32 bytes, void (*setup)(void))
{
    u32 i;

    if (handler == NULL || room == NULL || setup == NULL)
        return SYSTEM_FAILED;

    REG_WAITCNT = WAITCNT_GAME;
    REG_IME = 0;
    while (REG_VCOUNT != FIRST_LINE_HIDDEN)
        ;
    REG_DISPCNT = 0;
    Memory_Fill(EWRAM, 0, EWRAM_BYTES, BY_WORDS);
    Memory_Fill(IWRAM, 0, IWRAM_CLEARED, BY_WORDS);
    Memory_Fill(VRAM, 0, VRAM_BYTES, BY_WORDS);
    Memory_Fill(OAM, 0, OAM_BYTES, BY_WORDS);
    Memory_Fill(PLTT, 0, PLTT_BYTES, BY_WORDS);
    Memory_Copy(room, handler, bytes, BY_WORDS);
    for (i = 0; i <= 7; i++)
        gClipIndices[i] = i;
    setup();

    INTR_VECTOR = room;
    REG_IME = 1;
    REG_IE = IE_GAME;
    REG_DISPSTAT = 0;
    if (System_IsCartridgeMissing() != 0)
        return SYSTEM_NO_CARTRIDGE;
    return 0;
}

/* rom:0x14635C -- an empty hook. */
void System_UnusedEmpty1(void)
{
}

/* rom:0x146360 -- the interrupts the sound mixer needs enabled. */
void System_EnableMixerInterrupts(void)
{
    REG_IE = IE_SOUND;
}

/* rom:0x146374 -- an empty hook that answers 0. */
s32 System_UnusedZero(void)
{
    return 0;
}

/* rom:0x146378 -- `callback` called once. */
s32 System_CallOnce(void (*callback)(void))
{
    s32 result;

    if (callback == NULL)
        result = SYSTEM_FAILED;
    else
    {
        callback();
        result = 0;
    }
    return result;
}

/* rom:0x146390 -- `callback` called for ever: the game's main loop. */
s32 System_RunMainLoop(void (*callback)(void))
{
    if (callback == NULL)
        return SYSTEM_FAILED;
    for (;;)
        callback();
}

/* rom:0x1463AC -- the engine's empty shutdown hook called. */
void System_Shutdown(void)
{
    System_ShutdownHook();
}

/* rom:0x1463B8 -- an empty hook that answers 0. */
s32 System_StartHook(void)
{
    return 0;
}

/* rom:0x1463BC -- an empty hook. */
void System_UnusedEmpty2(void)
{
}
