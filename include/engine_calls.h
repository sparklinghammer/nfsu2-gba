/* The engine layer's calls: the routines kept in IWRAM, the timers, the system
 * (engine_calls.c, engine_timer.c, engine_system.c, engine_stubs.c). */
#ifndef GUARD_ENGINE_CALLS_H
#define GUARD_ENGINE_CALLS_H

/* ---- the variables */

extern void (*gIwramFill)(void *dest, u32 value, s32 bytes);  /* the fill, in IWRAM */
extern void (*gIwramCopy)(void *dest, const void *src, s32 bytes);  /* the copy, in IWRAM */
extern s32 (*gIwramDivide)(s32 number, s32 divisor, s32 *remainder);  /* the division, in IWRAM */
extern s32 gDivisionRemainder;              /* the remainder of the division just made */
extern u8 gRendererIwram[];                 /* the IWRAM room of the renderer, 0x52E4 bytes */

/* ---- engine_calls.c */

/* The engine's ARM code copied to IWRAM. */
s32 Iwram_InstallCode(u8 *room, u32 bytes);
/* Words copied over routine `index`'s entry. */
u8 *Iwram_PatchRoutine(s32 index, s32 words, const void *source);
/* Routine `index` with one argument. */
s32 Render_CallIwram(s32 index, void *argument);
/* Routine `index` with seven arguments. */
s32 Render_CallBlitter(s32 index, u8 *dest, const s32 *square, s32 destWidth, const u8 *centre,
                       const s32 *origin, s32 srcWidth, s32 second);
/* The two video modes the game draws in: one page of 15-bit colours, or two
 * pages of palette indices. */
#define DISPLAY_BITMAP16    3
#define DISPLAY_BITMAP8     4

/* The display's video mode (DISPCNT, the rest cleared), 0 to 5. */
s32 Display_SetMode(u32 mode);
/* The buttons held and just pressed, read once a frame. */
void Keys_Read(void);

/* ---- engine_stubs.c */

/* An empty routine answering 0. */
s32 System_IsCartridgeMissing(void);
/* An empty routine. */
void System_ShutdownHook(void);

/* ---- engine_system.c */

/* The console started. */
s32 System_Start(const void *handler, void *room, u32 bytes, void (*setup)(void));
/* `callback` called for ever. */
s32 System_RunMainLoop(void (*callback)(void));
/* The engine's empty shutdown hook called. */
void System_Shutdown(void);
/* An empty hook that answers 0. */
s32 System_StartHook(void);

/* ---- engine_timer.c */

/* Timer `timer` started from `reload` with its prescaler (0 to 3). */
void Timer_Start(u32 timer, u32 prescaler, u32 cascade, u32 interrupt, u32 reload);
/* Timer `timer` stopped. */
void Timer_Stop(u32 timer);
/* Timer `timer`'s count, or 0 past timer 3. */
u32 Timer_GetCount(s32 timer);

#endif /* GUARD_ENGINE_CALLS_H */
