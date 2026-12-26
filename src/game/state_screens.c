/* rom:0x0FECF8..0x0FEEB8 -- the routines of STATE_LOGOS and STATE_UNUSED_5, and of a
 * screen like STATE_UNUSED_5's.
 *
 * The logos' opener and the openers of the unused state 5 and of a screen that shares its
 * shape fill the screen's context from the template at sScreenTemplate
 * (0x08786BF8) through RaceScene_OpenWithPlayer (with the scene's kind kept, or 6),
 * set both palettes and fade in; their runners hand each frame to
 * GarageScene_RunFrame and fall back to World_FreeBlocks
 * (specs/NFSU2_MODEL_FORMAT.md §8dw, the state tables). */
#include "global.h"
#include "pages.h"
#include "palette.h"
#include "race.h"
#include "track.h"
#include "scene.h"
#include "engine_calls.h"
#include "game_state.h"

/* A palette the menus do not have: they have sixteen, and this place is inside their
 * pictures' directory. Nothing is seen of it, Logos_Open loads it scaled by 0: black. */
#define NO_SUCH_BANK        18

#define STATE00_TIMER       480
#define PALETTE_ENTRIES     0xD0

/* rom:0x0FECF8 -- the logos' opener. */
s32 Logos_Open(struct World *world)
{
    struct ProgramState *state = &gState;
    const u16 *palette = sPaletteBanks[NO_SUCH_BANK];

    state->stage = NO_STATE;
    state->timer = STATE00_TIMER;
    gMainPhase = MAIN_RUN_STATE;
    LineInterrupt_Disable();
    Background_LoadFromBank(palette, 0, 0, 0);
    return TRUE;
}

/* rom:0x0FED30 -- an opener of STATE_UNUSED_5's shape: the screen built with the
 * scene's kind kept (gSceneKind, 0x0300004C, kept at gKeptSceneKind
 * (0x03006190)). */
s32 KeptKind_Open(struct World *world)
{
    gExitCode = 0;
    gKeptSceneKind = gSceneKind;
    RaceScene_OpenWithPlayer(world, &sScreenTemplate, gKeptSceneKind, 0);
    Palette_LoadRunScaled(world->palettes, 0, 0, 0, 0, PALETTE_ENTRIES);
    ObjPalette_LoadRunScaled(world->otherPalettes, 0, 0, 0, 0, PALETTE_ENTRIES);
    Palette_LoadPlayerPaints();
    gScreenFade = FADE_IN;
    return TRUE;
}

/* rom:0x0FED98 -- its runner. */
s32 KeptKind_Run(struct World *world)
{
    if (!GarageScene_RunFrame(&gShownScreen, 1))
    {
        World_FreeBlocks(world);
        return FALSE;
    }
    return TRUE;
}

/* rom:0x0FEDC0 -- STATE_UNUSED_5's opener: the screen built with 6. */
s32 UnusedScene_Open(struct World *world)
{
    gExitCode = 0;
    RaceScene_OpenWithPlayer(world, &sScreenTemplate, 6, 0);
    Palette_LoadRunScaled(world->palettes, 0, 0, 0, 0, PALETTE_ENTRIES);
    ObjPalette_LoadRunScaled(world->otherPalettes, 0, 0, 0, 0, PALETTE_ENTRIES);
    Palette_LoadPlayerPaints();
    gScreenFade = FADE_IN;
    return TRUE;
}

/* rom:0x0FEE1C -- STATE_UNUSED_5's runner. */
s32 UnusedScene_Run(struct World *world)
{
    if (!GarageScene_RunFrame(&gShownScreen, 1))
    {
        World_FreeBlocks(world);
        return FALSE;
    }
    return TRUE;
}

/* rom:0x0FEE44 -- a rectangle of a whole page's image copied to the same
 * place on the shown page: ShownPage_CopyImageRect again (draw_pages.c). */
void ShownPage_CopyImageRectCopy(struct World *world, const u8 *image, s32 x, s32 y, s32 width,
                                 s32 height)
{
    u8 *page = SHOWN_PAGE;
    s32 lineWidth;
    s32 start;
    s32 i;

    start = y * gDrawPages.width + x;
    lineWidth = gDrawPages.width;
    image += start;
    page += start;
    for (i = 0; i < height; i++)
    {
        gIwramCopy(page, image, width);
        image += lineWidth;
        page += lineWidth;
    }
}

/* rom:0x0FEE9C -- does nothing. */
void State_UnusedEmpty2(void)
{
}

/* rom:0x0FEEA0 -- the screen's blocks freed. Nothing calls it. */
void StateScreen_UnusedFreeBlocksA(struct World *world)
{
    World_FreeBlocks(world);
}

/* rom:0x0FEEAC -- the screen's blocks freed. Nothing calls it. */
void StateScreen_UnusedFreeBlocksB(struct World *world)
{
    World_FreeBlocks(world);
}
