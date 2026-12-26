/* rom:0x0FD24C..0x0FD5CC -- a screen opened on its background picture.
 *
 * A screen keeps a context (the one every state's routines are handed):
 * where the asset store and the picture directory are, its two palette
 * banks, and at sprites the sprite group the engine draws over it. Opening a
 * screen fills that context from a template, loads the bank's palette,
 * decodes the background picture and copies it to both drawing pages
 * (specs/NFSU2_MODEL_FORMAT.md §8dw, "The openers"; the sprite group's
 * builder and consumer in "The whole chain, in code"). */
#include "global.h"
#include "pages.h"
#include "scene.h"
#include "memory.h"
#include "palette.h"
#include "pictures.h"
#include "race.h"
#include "sound.h"
#include "engine_calls.h"
#include "game_state.h"

#define NO_SPRITE_GROUP     0xFFFF
#define BANK_BYTES          0x200

/* rom:0x0FD24C -- a menu picture put on both drawing pages. screen is not
 * read. The packed path passes the copy routine its first two arguments
 * the other way round from the plain path and from Background_Open: it
 * copies the first page over the buffer just decoded. A slip, kept. */
void Pages_LoadMenuPicture(struct World *world, s32 picture)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;

    if (entry->flags & PICTURE_PACKED)
    {
        Asset_Decode(source, gPictureBuffer);
        gIwramCopy(gPictureBuffer, gDrawPages.first, PAGE_BYTES);
        gIwramCopy(gPictureBuffer, gDrawPages.second, PAGE_BYTES);
    }
    else
    {
        gIwramCopy(gDrawPages.first, source, PAGE_BYTES);
        gIwramCopy(gDrawPages.second, source, PAGE_BYTES);
    }
}

/* rom:0x0FD2F0 -- a screen opened: its context filled from the template,
 * its palette bank loaded, its background decoded onto both pages, and its
 * sprite group built unless group is 0xFFFF. The fade starts in. */
void Background_Open(struct World *world, s32 picture, s32 bank, s32 group)
{
    const struct PictureEntry *entry;
    const u8 *source;
    void *buffer;

    gMainPhase = MAIN_RUN_STATE;
    gScreenFade = FADE_IN;
    gExitCode = 0;
    RaceScene_Open(world, &sScreenTemplate);
    world->palettes = sPaletteBanks[bank];
    world->otherPalettes = sPaletteBanks[1];
    world->directory = sPictureDirectory;
    world->store = sAssetStore;
    ObjPalette_LoadRunScaled(world->otherPalettes, 0, 0, 0, 0, 0x100);
    Palette_Load(world->palettes);
    entry = &sPictureDirectory[picture];
    source = entry->offset + sAssetStore;
    if (entry->flags & PICTURE_PACKED)
        Asset_Decode(source, gPictureBuffer);
    buffer = gPictureBuffer;
    gIwramCopy(gDrawPages.first, buffer, PAGE_BYTES);
    gIwramCopy(gDrawPages.second, buffer, PAGE_BYTES);
    if (group != NO_SPRITE_GROUP)
    {
        Animator_Start(&world->sprites, group);
        Animator_Draw(&world->sprites, TRUE);
    }
}

/* rom:0x0FD3F4 -- Background_Open with bank 1 and the second bank 0; the
 * fade is started last. */
void Background_OpenInBank1(struct World *world, s32 picture, s32 group)
{
    const struct PictureEntry *entry;
    const u8 *source;
    void *buffer;

    gMainPhase = MAIN_RUN_STATE;
    gExitCode = 0;
    RaceScene_Open(world, &sScreenTemplate);
    world->palettes = sPaletteBanks[1];
    world->otherPalettes = sPaletteBanks[0];
    world->directory = sPictureDirectory;
    world->store = sAssetStore;
    ObjPalette_LoadRunScaled(world->otherPalettes, 0, 0, 0, 0, 0x100);
    Palette_Load(world->palettes);
    entry = &sPictureDirectory[picture];
    source = entry->offset + sAssetStore;
    if (entry->flags & PICTURE_PACKED)
        Asset_Decode(source, gPictureBuffer);
    buffer = gPictureBuffer;
    gIwramCopy(gDrawPages.first, buffer, PAGE_BYTES);
    gIwramCopy(gDrawPages.second, buffer, PAGE_BYTES);
    if (group != NO_SPRITE_GROUP)
    {
        Animator_Start(&world->sprites, group);
        Animator_Draw(&world->sprites, TRUE);
    }
    gScreenFade = FADE_IN;
}

/* rom:0x0FD4F4 -- a screen opened from the scene's description: both pages
 * cleared and, unless gRacePhase (0x03000058) is 7, the palette set up, a
 * 512-byte picture of the scene copied out, and the car's engine sound
 * started (the context's engineSound, specs/NFSU2_AUDIO.md section 99). */
void Screen_OpenFromScene(struct World *world)
{
    world->palettes = gSceneDescription->palette;
    world->otherPalettes = gSceneDescription->palette2;
    world->directory = gSceneDescription->directory;
    world->store = gSceneDescription->store;
    gIwramFill(gDrawPages.first, 0, PAGE_BYTES);
    gIwramFill(gDrawPages.second, 0, PAGE_BYTES);
    if (gRacePhase != RACE_QUIT)
    {
        ObjPalette_LoadAll(gSceneDescription->palette2);
        Palette_LoadRun(1, gPaletteShadow + 1, 0xFE);
        Palette_WriteEntry(0, 0, 0, 0);
        Memory_Copy(gSkyGradient,
                    gShownScreen.store + gShownScreen.directory[gSceneDescription->picture].offset,
                    BANK_BYTES, BY_BYTES);
        Sound_PlayEvent(gContext->engineSound, 2);
        LineInterrupt_Enable(gSkyGradient);
    }
}
