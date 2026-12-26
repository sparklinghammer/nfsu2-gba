/* rom:0x0FE508..0x0FECF8 -- menu pictures drawn from the asset store.
 *
 * The same operations as draw_pages.c, with the picture's own stored pixels
 * as the source: copied whole, a rectangle, row by row, or through one of the
 * blitters, onto both drawing pages or onto the page the screen at
 * gShownScreen (0x030000C0) shows. Picture_Draw and Picture_DrawClipped clip
 * a picture to the screen's window, lines 16 to 143 and columns 0 to 239. */
#include "global.h"
#include "world.h"
#include "pages.h"
#include "memory.h"
#include "palette.h"
#include "pictures.h"
#include "race.h"
#include "engine_calls.h"
#include "game_state.h"
#include "iwram_routines.h"

void Iwram_Call6(u32 routine, void *dest, const void *src, s32 width, s32 height, s32 srcWidth,
                  s32 destWidth);

#define WINDOW_TOP          16
#define WINDOW_BOTTOM       144
#define WINDOW_RIGHT        240
#define UNCLIPPED_RIGHT     208     /* beyond it a picture may need clipping on the right */

/* rom:0x0FE508 -- a picture drawn on the shown page at (x, y) without its
 * first skipTop and last skipBottom lines, clipped to the window's lines;
 * a picture that may cross a side is handed to Picture_DrawClipped. A slip,
 * kept in both: cut at the top, y is not moved, so the last line is looked for
 * as many lines too low as were cut (line 144 was drawn in Engine Tuning,
 * scripts/minigame_page_model.py, compared with mGBA). */
void Picture_Draw(struct World *world, s32 picture, s32 x, s32 y, s32 skipTop, s32 skipBottom)
{
    /* matching: the window's limits are locals, so their compares are not
       rewritten (y >= 144 stays, and 16 is kept in a register) */
    s32 top = WINDOW_TOP;
    s32 bottom = WINDOW_BOTTOM;
    s32 right = WINDOW_RIGHT;
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;
    u8 *page = SHOWN_PAGE;
    s32 lineWidth = gDrawPages.width;
    s32 width = entry->width;
    s32 rows = entry->height - skipTop - skipBottom;
    s32 cut;
    s32 i;

    if (rows <= 0)
        return;
    if ((u32)x > UNCLIPPED_RIGHT)
    {
        Picture_DrawClipped(world, picture, x, y, skipTop, skipBottom);
        return;
    }
    source += skipTop * width;
    if (y >= bottom || y <= top - rows || x >= right || x <= -width)
        return;
    if (y < top)
    {
        cut = top - y;
        source += cut * width;
        page += lineWidth * cut;
        rows -= cut;
    }
    if (y + rows >= bottom)
        rows -= y + rows - bottom;
    page += lineWidth * y + x;
    for (i = 0; i < rows; i++)
    {
        gIwramCopy(page, source, width);
        source += width;
        page += lineWidth;
    }
}

/* rom:0x0FE5F4 -- the same, clipped on all four sides, through the IWRAM
 * blitter. */
void Picture_DrawClipped(struct World *world, s32 picture, s32 x, s32 y, s32 skipTop,
                         s32 skipBottom)
{
    s32 top = WINDOW_TOP;
    s32 bottom = WINDOW_BOTTOM;
    s32 right = WINDOW_RIGHT;
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;
    u8 *page = SHOWN_PAGE;
    s32 lineWidth = gDrawPages.width;
    s32 stride = entry->width;
    s32 rows = entry->height - skipTop - skipBottom;
    s32 width = stride;

    if (rows <= 0)
        return;
    source += skipTop * width;
    if (y >= bottom || y <= top - rows || x >= right || x <= -width)
        return;
    if (y < top)
    {
        s32 above = top - y;

        source += above * width;
        page += lineWidth * above;
        rows -= above;
    }
    if (y + rows >= bottom)
        rows -= y + rows - bottom;
    if (x < 0)
    {
        s32 left = -x;

        source += left;
        page += left;
        width -= left;
    }
    if (x + width >= right)
        width -= x + width - right;
    page += lineWidth * y + x;
    Iwram_Call6(BLIT_ROUTINE, page, source, width, rows, stride, lineWidth);
}

/* rom:0x0FE6D0 -- a whole-page picture copied to the shown page. A packed
 * picture is decoded into the buffer, and then the packed bytes are copied
 * all the same: the copy reads the source in both branches. A slip, kept. Only
 * the underground mode's dialogs call it, with picture 1, which is packed: they
 * are drawn over noise (scripts/dialog_page_model.py, compared with mGBA). */
void ShownPage_CopyFullPicture(struct World *world, s32 picture)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;

    if (entry->flags & PICTURE_PACKED)
    {
        Asset_Decode(source, gPictureBuffer);
        gIwramCopy(SHOWN_PAGE, source, PAGE_BYTES);
    }
    else
    {
        gIwramCopy(SHOWN_PAGE, source, PAGE_BYTES);
    }
}

/* rom:0x0FE75C -- a whole-page picture copied to both pages from line y
 * down. */
void Pages_CopyFullPictureFromLine(struct World *world, s32 picture, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;
    s32 bytes = gDrawPages.width * gDrawPages.height;

    y *= gDrawPages.width;              /* from here the offset of line y */
    source += y;
    bytes -= y;
    gIwramCopy(gDrawPages.first + y, source, bytes);
    gIwramCopy(gDrawPages.second + y, source, bytes);
}

/* rom:0x0FE7D4 -- a rectangle of a whole-page picture copied to the same
 * place on both pages. */
void Pages_CopyFullPictureRect(struct World *world, s32 picture, s32 x, s32 y, s32 width,
                               s32 height)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;
    u8 *first = gDrawPages.first;
    u8 *second = gDrawPages.second;
    s32 lineWidth;
    s32 start;
    s32 i;

    start = y * gDrawPages.width + x;
    lineWidth = gDrawPages.width;
    source += start;
    first += start;
    second += start;
    for (i = 0; i < height; i++)
    {
        gIwramCopy(first, source, width);
        gIwramCopy(second, source, width);
        source += lineWidth;
        first += lineWidth;
        second += lineWidth;
    }
}

/* rom:0x0FE85C -- the same onto the shown page. */
void ShownPage_CopyFullPictureRect(struct World *world, s32 picture, s32 x, s32 y, s32 width,
                                   s32 height)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;
    u8 *page = SHOWN_PAGE;
    s32 lineWidth;
    s32 start;
    s32 i;

    start = y * gDrawPages.width + x;
    lineWidth = gDrawPages.width;
    source += start;
    page += start;
    for (i = 0; i < height; i++)
    {
        gIwramCopy(page, source, width);
        source += lineWidth;
        page += lineWidth;
    }
}

/* rom:0x0FE8CC -- a picture put at (x, y) on both pages by the IWRAM
 * blitter. */
void Pages_BlitPicture(struct World *world, s32 picture, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;
    u8 *first = gDrawPages.first;
    s32 lineWidth = gDrawPages.width;
    s32 start = lineWidth * y + x;

    first += start;
    Iwram_Call6(BLIT_ROUTINE, first, source, entry->width, entry->height, entry->width, lineWidth);
    Iwram_Call6(BLIT_ROUTINE, gDrawPages.second + start, source, entry->width, entry->height,
                 entry->width, lineWidth);
}

/* rom:0x0FE95C -- a picture put at (x, y) on both pages by the second
 * blitter. */
void Pages_Blit2Picture(struct World *world, s32 picture, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;
    u8 *dest = gDrawPages.first;
    s32 lineWidth = gDrawPages.width;
    s32 start = lineWidth * y + x;

    dest += start;
    Picture_DrawKeyed(dest, lineWidth, source, entry->width, entry->height, 0);
    dest = gDrawPages.second;
    dest += start;
    Picture_DrawKeyed(dest, lineWidth, source, entry->width, entry->height, 0);
}

/* rom:0x0FE9D8 -- the same onto the shown page. */
void Picture_DrawWithFlags(struct World *world, s32 picture, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;
    u8 *page = SHOWN_PAGE;
    s32 lineWidth = gDrawPages.width;

    page += y * lineWidth + x;
    Picture_DrawKeyed(page, lineWidth, source, entry->width, entry->height, 0);
}

/* rom:0x0FEA28 -- a picture handed at (x, y) to a third drawer with the
 * screen's second page word. */
void Picture_DrawClippedToPage(struct World *world, s32 picture, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;

    Picture_DrawKeyedClipped(SHOWN_PAGE, x, y, gDrawPages.width, source, entry->width,
                             entry->height, 0,
                             world->screen->window);
}

/* rom:0x0FEA88 -- a picture put at (x, y) on the shown page by the IWRAM
 * blitter. */
void ShownPage_BlitPicture(struct World *world, s32 picture, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;
    u8 *page = SHOWN_PAGE;
    s32 lineWidth = gDrawPages.width;

    page += y * lineWidth + x;
    Iwram_Call6(BLIT_ROUTINE, page, source, entry->width, entry->height, entry->width, lineWidth);
}

/* rom:0x0FEAEC -- a picture copied row by row to (x, y) on both pages. */
void Pages_CopyPicture(struct World *world, s32 picture, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;
    s32 width = entry->width;
    s32 rows = entry->height;
    u8 *first = gDrawPages.first;
    u8 *second = gDrawPages.second;
    s32 lineWidth;
    s32 start;
    s32 i;

    start = y * gDrawPages.width + x;
    lineWidth = gDrawPages.width;
    first += start;
    second += start;
    for (i = 0; i < rows; i++)
    {
        Memory_Copy(first, source, width, BY_HALFWORDS);
        Memory_Copy(second, source, width, BY_HALFWORDS);
        source += width;
        first += lineWidth;
        second += lineWidth;
    }
}

/* rom:0x0FEB68 -- the same onto the shown page. */
void ShownPage_CopyPicture(struct World *world, s32 picture, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    s32 width = entry->width;
    s32 rows = entry->height;
    const u8 *source = entry->offset + sAssetStore;
    u8 *page = SHOWN_PAGE;
    s32 lineWidth;
    s32 start;
    s32 i;

    start = y * gDrawPages.width + x;
    lineWidth = gDrawPages.width;
    page += start;
    for (i = 0; i < rows; i++)
    {
        Memory_Copy(page, source, width, BY_HALFWORDS);
        source += width;
        page += lineWidth;
    }
}

/* rom:0x0FEBD0 -- a picture copied to (x, y) on the shown page without its
 * first skipTop lines. */
void ShownPage_CopyPictureCut(struct World *world, s32 picture, s32 x, s32 y, s32 skipTop)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;
    u8 *page = SHOWN_PAGE;
    s32 lineWidth = gDrawPages.width;
    s32 width = entry->width;
    s32 rows = entry->height - skipTop;
    s32 i;

    if (rows <= 0)
        return;
    source += skipTop * width;
    page += lineWidth * y + x;
    for (i = 0; i < rows; i++)
    {
        gIwramCopy(page, source, width);
        source += width;
        page += lineWidth;
    }
}

/* rom:0x0FEC54 -- a screen's context pointed at bank 1 and the menus'
 * pictures, a background decoded onto both pages and the palette set. */
void Screen_OpenMenuBackground(struct World *world, s32 picture, s32 unused)
{
    const struct PictureEntry *entry;
    const u8 *source;
    void *buffer;

    gExitCode = 0;
    world->palettes = sPaletteBanks[1];
    world->otherPalettes = sPaletteBanks[0];
    world->directory = sPictureDirectory;
    world->store = sAssetStore;
    entry = &sPictureDirectory[picture];
    source = entry->offset + sAssetStore;
    if (entry->flags & PICTURE_PACKED)
        Asset_Decode(source, gPictureBuffer);
    buffer = gPictureBuffer;
    gIwramCopy(gDrawPages.first, buffer, PAGE_BYTES);
    gIwramCopy(gDrawPages.second, buffer, PAGE_BYTES);
    Palette_LoadAll(world->palettes);
}

/* rom:0x0FECEC -- a screen closed: every block of its world freed. */
void Screen_Close(struct World *world)
{
    World_FreeAll(world);
}
