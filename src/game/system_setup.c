/* rom:0x0FCB0C..0x0FCD2C -- the first functions of the game layer: the
 * machine set up and torn down around a scene.
 *
 * The 128 sprites reset, the palette copied into its shadow, the drawing
 * page chosen each frame, this console's input recorded, the interrupt
 * handlers installed, the display mode set and the scene's blocks given
 * back. */
#include "global.h"
#include "world.h"
#include "pages.h"
#include "race_data.h"
#include "engine_calls.h"
#include "engine_oam.h"
#include "game_state.h"
#include "link.h"
#include "memory.h"
#include "palette.h"
#include "pictures.h"
#include "cars.h"
#include "effects.h"
#include "link_exchange.h"
#include "race.h"

/* The interrupt handlers' table at gInterruptHandlers (0x03005890). */
struct Handlers
{
    void (*serial)(void);       /* Interrupt_DoNothing, which does nothing, until the link
                                   library's */
    void (*frame)(void);        /* Main_TickFrame, the per-frame routine */
    void *lineInterrupt;        /* VCount: the routine copied to IWRAM gSkyLineInterruptCopy
                                   (0x030001C0) */
};

extern u8 gSkyLineInterruptCopy[];
extern struct Handlers gInterruptHandlers;

void Interrupt_DoNothing(void);

#define SPRITE_COUNT        128
#define PALETTE_BYTES       0x200
#define DEPTH_15_BITS       15
#define IWRAM_ROUTINE       ((const void *)0x08133AA8)   /* 0x48 bytes copied to
                                                            gSkyLineInterruptCopy (0x030001C0) */
#define IWRAM_ROUTINE_BYTES 0x48

/* rom:0x0FCB0C -- all 128 sprites hidden and reset: no rotation, at
 * (60, 60), normal mode, no mosaic, 16 colours, shape 3, tile 0. */
void Sprites_ResetAll(void)
{
    u32 i;

    Oam_SetUp(0x200, 4);
    Oam_SetMapping(1);
    for (i = 0; i < SPRITE_COUNT; i++)
    {
        Oam_SetAffineMode(i, OAM_AFFINE);
        Oam_SetAffineIndex(i, 0);
        Oam_SetPosition(i, 60, 60);
        Oam_Hide(i);
        Oam_SetMode(i, OAM_OPAQUE);
        Oam_SetMosaic(i, 0);
        Oam_SetColours256(i, FALSE);
        Oam_SetShapeType(i, 0);
        Oam_SetShape(i, 3);
        Oam_SetTile(i, 0);
    }
}

/* rom:0x0FCB7C -- count colours copied into the palette's shadow from
 * colour first on. */
void Palette_CopyToShadow(s32 first, const u16 *colours, s32 count)
{
    Memory_Copy(gPaletteShadow + first, colours, count * 2, BY_HALFWORDS);
}

/* rom:0x0FCB98 -- a whole palette, 256 colours, copied into its shadow. */
void Palette_Load(const u16 *colours)
{
    Memory_Copy(gPaletteShadow, colours, PALETTE_BYTES, BY_WORDS);
}

/* rom:0x0FCBB4 -- the race results cleared (48 bytes). */
void RaceResults_Clear(void)
{
    Memory_Fill(&gRaceResults, 0, 0x30, BY_WORDS);
}

/* rom:0x0FCBCC -- the page drawn into this frame: with one 15-bit page
 * always the first, else the two pages in turn on the counter's bit 0
 * (a reading). */
void Pages_ChooseDrawPage(void)
{
    if (!(gFramePhase & 1))
    {
        Bitmap_ShowPage(0);
        if (gDrawPages.depth == DEPTH_15_BITS)
            gRaceView.pixels = gDrawPages.first;
        else
            gRaceView.pixels = gDrawPages.second;
    }
    else
    {
        Bitmap_ShowPage(1);
        gRaceView.pixels = gDrawPages.first;
    }
}

/* rom:0x0FCC24 -- this console's input for the frame: in a link race the
 * players' inputs are taken from the link, else the buttons held are the
 * player's. */
void Input_ReadFrame(void)
{
    Keys_Read();
    if (gLinkMode == LINK_RACE)
    {
        LinkRace_CopyInputs();
        LinkRace_FillRecord(gPlayerIndex);
    }
    else
    {
        gPlayerInputs[gPlayerIndex] = gKeysHeld;
    }
}

/* rom:0x0FCC68 -- a routine copied from the cartridge to IWRAM and the
 * interrupt handlers' table filled. */
void Interrupts_SetUp(void)
{
    Memory_Copy(gSkyLineInterruptCopy, IWRAM_ROUTINE, IWRAM_ROUTINE_BYTES, BY_WORDS);
    gInterruptHandlers.serial = Interrupt_DoNothing;
    gInterruptHandlers.lineInterrupt = gSkyLineInterruptCopy;
    gInterruptHandlers.frame = Main_TickFrame;
}

/* rom:0x0FCCA0 -- the display set to bitmap mode 3 for one 15-bit page,
 * mode 4 otherwise (a reading). */
void Display_SetBitmapMode(void)
{
    if (gDrawPages.depth == DEPTH_15_BITS)
        Display_SetMode(DISPLAY_BITMAP16);
    else
        Display_SetMode(DISPLAY_BITMAP8);
    Layers_SetVisible(TRUE, TRUE, TRUE, TRUE);
}

/* rom:0x0FCCD0 -- the scene's seven blocks given back. */
void Scene_FreeBlocks(void)
{
    Memory_Free(gPictureBuffer);
    Memory_Free(gUnusedBlock);
    Memory_Free(gSkyGradient);
    Memory_Free(gRainDrops.place);
    Memory_Free(gRainDrops.speed);
    Memory_Free(gPaletteShadow);
    Memory_Free(gRecords);
}

/* rom:0x0FCD28 -- the first interrupt handler: nothing. */
void Interrupt_DoNothing(void)
{
}
