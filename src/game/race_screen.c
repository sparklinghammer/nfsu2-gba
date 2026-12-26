/* rom:0x10077C..0x100800 -- the race screen's drawing set up when a race's
 * scene opens (race_open.c): the scene's two palettes (the description's
 * first and second blocks, each at a bank given by its +0x5A and +0x58), the
 * first loaded into the hardware (Palette_Load); the drawing set-up at
 * gRaceView (0x03000080) aimed at video memory (0x06000000) and the page's
 * size halved as its centre, the window at gRaceWindow (0x03005580)
 * (race_view.c), and blocks of 0x1000 and 0xC00 bytes, the first filled from
 * the world's shading (Memory_Copy). Readings by the code; the set-up's
 * words are struct RaceScreen's (world.h), whose word at +0x18 has no name:
 * this routine does not write it. */
#include "global.h"
#include "pages.h"
#include "scene.h"
#include "memory.h"
#include "palette.h"
#include "race.h"
#include "gba_registers.h"

/* rom:0x10077C -- a race screen's drawing set up: its palettes, the 3D
 * view's pixels (VRAM), window, centre, near plane and depth, a copy of the
 * scene's shading table, and the ground records. */
void RaceScreen_SetUpDrawing(struct World *world, const struct SceneDescription *scene)
{
    world->palettes = scene->palette;
    Palette_Load(scene->palette + scene->paletteBank);
    world->otherPalettes = scene->palette2 + scene->otherBank;
    gRaceView.width = gDrawPages.width;
    gRaceView.window = &gRaceWindow;
    gRaceView.centreX = gDrawPages.width >> 1;
    gRaceView.centreY = gDrawPages.height >> 1;
    gRaceView.pixels = VRAM;
    gRaceView.near = 64;
    gRaceView.focal = 150;
    gRaceView.shading = Memory_Allocate(0x1000);
    Memory_Copy(gRaceView.shading, world->shading, 0x1000, BY_WORDS);
    world->grounds = Memory_Allocate(0xC00);
}
