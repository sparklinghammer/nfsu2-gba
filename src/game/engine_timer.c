/* rom:0x1463C0..0x146424 -- the engine layer's timers: one started, one
 * stopped and one's count read, for timers 0 to 3 (a timer past 3 is
 * left alone or reads 0); the game frame uses timer 3
 * (src/game/game_frame.c). */
#include "global.h"
#include "engine_calls.h"
#include "gba_registers.h"

#define TIMERS              4
#define TIMER_ENABLE        0x80

/* rom:0x1463C0 -- timer `timer` started from `reload` with its prescaler
 * (0 to 3), counting up from the previous timer when `cascade` is set,
 * and with its interrupt when `interrupt` is set. */
void Timer_Start(u32 timer, u32 prescaler, u32 cascade, u32 interrupt, u32 reload)
{
    if ((u32)timer <= TIMERS - 1)
    {
        /* matching: one pointer for both registers keeps the timer's
         * offset in its own register */
        vu16 *reg = &REG_TMCNT_L(timer);

        *reg = reload;
        reg = &REG_TMCNT_H(timer);
        *reg = interrupt << 6 | TIMER_ENABLE | cascade << 2 | prescaler;
    }
}

/* rom:0x1463F8 -- timer `timer` stopped. */
void Timer_Stop(u32 timer)
{
    if ((u32)timer <= TIMERS - 1)
        REG_TMCNT_H(timer) = 0;
}

/* rom:0x14640C -- timer `timer`'s count, or 0 past timer 3. */
u32 Timer_GetCount(s32 timer)
{
    u16 count;

    if ((u32)timer <= TIMERS - 1)
        count = REG_TMCNT_L(timer);
    else
        count = 0;
    return count;
}
