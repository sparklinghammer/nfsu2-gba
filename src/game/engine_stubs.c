/* rom:0x148F74..0x148F7C -- two empty hooks of the engine layer, the last
 * Thumb before its ARM code (from Iwram_Divide (0x08148F7C), the routines it
 * installs in IWRAM). src/game/engine_system.c calls both: the first while
 * starting the console (a non-zero answer stops it with -3), the second from
 * its shutdown hook (System_Shutdown). */
#include "global.h"
#include "engine_calls.h"

/* rom:0x148F74 -- an empty routine answering 0. */
s32 System_IsCartridgeMissing(void)
{
    return 0;
}

/* rom:0x148F78 -- an empty routine. */
void System_ShutdownHook(void)
{
}
