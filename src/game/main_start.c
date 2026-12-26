/* rom:0x0FC00C..0x0FC2D8 -- the game's start: the memory taken, the
 * context and the display set up, the sprites cleared, the save read, the
 * main loop run, and the memory given back after it (it never ends). scene_setup.c is
 * before it and frame_tick.c after it. Readings by the code.
 *
 * Matched in the three-hundred-and-seventy-fifth batch
 * (docs/NFSU2_DECOMPILATION.md). What the cartridge's code asked for:
 * - The blocks taken are typed pointers: with a void pointer agbcc calls
 *   the allocator before it loads the destination's address.
 * - The context is taken as 0x790 bytes, the size the cartridge asks for.
 * - The sprites' counter is unsigned, and the pages' count is a variable
 *   set after the store of +0x06.
 * - The profile's name is cleared by a loop counted up (see there). */
#include "global.h"
#include "pages.h"
#include "scene.h"
#include "engine_calls.h"
#include "engine_oam.h"
#include "game_state.h"
#include "link_exchange.h"
#include "memory.h"
#include "pictures.h"
#include "race.h"
#include "save.h"
#include "sound.h"
#include "effects.h"
#include "palette.h"
#include "screens.h"
#include "gba_registers.h"

extern u8 gInterruptHandlerRoom[];
extern u8 *gSerialBuffer;
extern s32 gUnusedStarted;

#define DISPSTAT_VBLANK_IRQ 0x0008
#define HEADER_DATA         ((const void *)0x080000FC)
#define HEAP                ((void *)0x02000800)
#define HEAP_BYTES          0x3F800
#define VRAM_SECOND_PAGE    ((void *)0x0600A000)
#define SPRITES             128
#define DRIVE_POINTS        21
#define DRIVE_RANGE         0x2257C0
#define CONTEXT_BYTES       0x790           /* global.h's struct Context reads 0x788 of them */

/* rom:0x0FC00C -- the game's start (a reading of its calls): when the
 * cartridge's check passes (System_Start on the header's bytes from
 * Crt0_IrqHandler (0x080000FC), with the interrupt set-up Interrupts_SetUp), the
 * memory is cleared and its heap set up; the context taken (its drive table's
 * count, range and address, the legal screen's 240 frames), the blocks the game
 * keeps taken, the profile's name cleared, the cars' profiles taken; the
 * display's two pages of 240 by 160 set; the scene's tables installed; the 128
 * sprites hidden and reset; the sound started, the vertical blank's interrupt
 * on, the save read; STATE_LANGUAGE set and the main loop run
 * (System_RunMainLoop with Game_RunFrame); and when it ends the blocks given
 * back. */
void Main_Start(void)
{
    s32 failed;
    s32 letter;
    u32 i;
    s32 pages;

    gScreenFade = 0;
    gDialog = DIALOG_MENU;
    failed = System_Start(HEADER_DATA, gInterruptHandlerRoom, 0x124, Interrupts_SetUp);
    if (failed == 0)
    {
        Iwram_InstallCode(gRendererIwram, 0x52E4);
        Heap_SetUp(EWRAM, HEAP, HEAP_BYTES);
        gContext = Memory_Allocate(CONTEXT_BYTES);
        gContext->speedTableStart = failed;
        gContext->speedTableRange = DRIVE_RANGE;
        gContext->speedTableCount = DRIVE_POINTS;
        gContext->speedTable = gContext->driveForces;
        gContext->legalWait = 240;
        gContext->saveLoaded = failed;
        gSerialBuffer = Memory_Allocate(0x108);
        Random_Next();
        gSceneDescription = NULL;
        gContext->miniGameSaving = 1;
        gDialogToOpen = DIALOG_NONE;
        gDialog = DIALOG_NONE;
        /* matching: counted up. agbcc's loop pass reverses the count, and
         * a reversed counter's address is always reduced to a pointer:
         * the cartridge clears from byte 8 down to the array's start. */
        for (letter = 0; letter < 9; letter++)
            gProfileName[letter] = 0;
        gUnusedStarted = 1;
        Serial_CloseMulti();
        gRecords = Memory_Allocate(0x1B0);
        gPaletteShadow = Memory_Allocate(0x200);
        gSkyGradient = Memory_Allocate(0x400);
        gRainDrops.place = Memory_Allocate(0x100);
        gRainDrops.speed = Memory_Allocate(0x100);
        gCarProfiles = Memory_AllocateBlock(0x3C9);
        Memory_Fill(&gKeptProfile, 0, sizeof(struct CarProfile), BY_BYTES);
        gDrawPages.width = 240;
        gDrawPages.height = 160;
        gDrawPages.depth = 8;
        gDrawPages.unusedPitch = 240;
        pages = 2;
        gDrawPages.first = VRAM;
        gDrawPages.second = VRAM_SECOND_PAGE;
        gDrawPages.unusedPixelBytes = 1;
        gDrawPages.pages = pages;
        gDrawPages.unusedZero = 0;
        gSceneKinds[0] = 9;
        gSceneKindCount = 1;
        gShownScreen.screen = &gRaceView;
        System_StartHook();
        Main_SetUpScene();
        if (gDrawPages.depth == 15)
            Display_SetMode(DISPLAY_BITMAP16);
        else
            Display_SetMode(DISPLAY_BITMAP8);
        Layers_SetVisible(TRUE, TRUE, TRUE, TRUE);
        Oam_SetUp(0x200, 4);
        Oam_SetMapping(1);
        for (i = 0; i < SPRITES; i++)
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
        Sound_RestartDriver();
        REG_DISPSTAT = DISPSTAT_VBLANK_IRQ;
        Save_Load();
        gState.current = STATE_LANGUAGE;
        System_RunMainLoop((void (*)(void))Game_RunFrame);
        System_Shutdown();
        Memory_Free(gPictureBuffer);
        Memory_Free(gUnusedBlock);
        Memory_Free(gSkyGradient);
        Memory_Free(gRainDrops.place);
        Memory_Free(gRainDrops.speed);
        Memory_Free(gPaletteShadow);
        Memory_Free(gRecords);
    }
}
