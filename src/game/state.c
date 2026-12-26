/* rom:0x0FDF24..0x0FE03C -- the program's state machine, and the language choice's opener.
 *
 * The program is a machine of 26 states. Each has an opening routine and a
 * running routine, one word each in two tables at sStateOpeners
 * (rom:0x786C78) and sStateRunners (rom:0x786CE0); a null word means the
 * state has none (specs/NFSU2_MODEL_FORMAT.md §8dw and §8dy;
 * read_state_changes.py). */
#include "global.h"
#include "world.h"
#include "routine_tables.h"
#include "palette.h"
#include "pictures.h"

/* A menu picture decoded into the buffer if it is packed (background.c
 * does the same in place). */
static inline void DecodeMenuPicture(s32 picture)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = sAssetStore + entry->offset;

    if (entry->flags & PICTURE_PACKED)
        Asset_Decode(source, gPictureBuffer);
}

#define LANGUAGE_BANK       15
#define LANGUAGE_PICTURE    195         /* the flags' background, §8dw */

/* rom:0x0FDF24 -- the program sent to another state: the fade starts out
 * and the main loop's phase goes back to 0 (State_Open sets it to 1). */
void State_Set(s32 state)
{
    gState.next = NO_STATE;
    gState.current = state;
    gScreenFade = FADE_OUT;
    gMainPhase = MAIN_OPEN_STATE;
}

/* rom:0x0FDF48 -- the state to go to when the current one's runner answers
 * 0 (the listing showed this routine as bytes; no bl reaches it). */
void State_SetNext(s32 value)
{
    gState.next = value;
}

/* rom:0x0FDF54 -- that state; Main_Loop sets it when the runner answers 0. */
s32 State_GetNext(void)
{
    return gState.next;
}

/* rom:0x0FDF60 -- the current state's opener run, if it has one. */
s32 State_Open(struct World *world)
{
    StateRoutine open = sStateOpeners[gState.current];

    if (open == NULL)
        return 0;
    gMainPhase = MAIN_RUN_STATE;
    return open(world);
}

/* rom:0x0FDF98 -- the current state's runner run, if it has one. */
s32 State_Run(struct World *world)
{
    StateRoutine run = sStateRunners[gState.current];
    s32 result;

    if (run != NULL)
        result = run(world);
    else
        result = 0;
    return result;
}

/* rom:0x0FDFC4 -- the language choice's opener: bank 15's
 * palette, the flags' background decoded, and the language remembered in
 * the context. */
s32 Language_Open(struct World *world)
{
    Background_LoadFromBank(sPaletteBanks[LANGUAGE_BANK], 0, 0, 0);
    DecodeMenuPicture(LANGUAGE_PICTURE);
    gMainPhase = MAIN_RUN_STATE;
    gContext->menuCursor = gLanguage;
    gState.timer = 0;
    return TRUE;
}

/* rom:0x0FE038 -- does nothing. */
void State_UnusedEmpty1(void)
{
}
