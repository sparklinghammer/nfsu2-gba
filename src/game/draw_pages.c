/* rom:0x0FE03C..0x0FE508 -- rectangles filled and pictures copied onto the
 * drawing pages.
 *
 * The game draws its menus in a bitmap mode on two pages (gDrawPages
 * (0x03006670): the line width in bytes, the height, then the two pages). A
 * function here acts on both pages, or on the page the screen at gShownScreen
 * (0x030000C0) shows. Pictures are entries of the menus' directory
 * (background.c), whose +0x0C and +0x0E are the width and the height. Rows go
 * through the copy and fill routines behind gIwramCopy (0x03006700) and
 * gIwramFill (0x030066FC), through Memory_Copy, or through two blitters:
 * Render_CopyRect in the IWRAM renderer, reached by its index (Iwram_Call6), and Picture_DrawKeyed
 * (src/game/engine_picture.c), which leaves out the texels equal to its last
 * argument (0 at each call here). */
#include "global.h"
#include "world.h"
#include "pages.h"
#include "memory.h"
#include "pictures.h"
#include "engine_calls.h"
#include "iwram_routines.h"

void Iwram_Call6(u32 routine, void *dest, const void *src, s32 width, s32 height, s32 srcWidth,
                  s32 destWidth);

/* rom:0x0FE03C -- a rectangle of the shown page filled with value. */
void ShownPage_FillRect(struct World *world, s32 x, s32 y, s32 width, s32 height, s32 value)
{
    u8 *row = SHOWN_PAGE;
    s32 lineWidth;
    s32 start;
    s32 i;

    start = y * gDrawPages.width + x;
    lineWidth = gDrawPages.width;
    row += start;
    for (i = 0; i < height; i++)
    {
        Memory_Fill(row, value, width, BY_HALFWORDS);
        row += lineWidth;
    }
}

/* rom:0x0FE080 -- the same rectangle filled on both pages. */
void Pages_FillRect(struct World *world, s32 x, s32 y, s32 width, s32 height, s32 value)
{
    u8 *first = gDrawPages.first;
    u8 *second = gDrawPages.second;
    s32 lineWidth;
    s32 start;
    s32 i;

    start = y * gDrawPages.width + x;
    lineWidth = gDrawPages.width;
    first += start;
    second += start;
    for (i = 0; i < height; i++)
    {
        Memory_Fill(first, value, width, BY_HALFWORDS);
        Memory_Fill(second, value, width, BY_HALFWORDS);
        first += lineWidth;
        second += lineWidth;
    }
}

/* rom:0x0FE0DC -- a menu picture decoded into the buffer if it is packed. */
void Picture_Decode(struct World *world, s32 picture)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = sAssetStore + entry->offset;

    if (entry->flags & PICTURE_PACKED)
        Asset_Decode(source, gPictureBuffer);
}

/* rom:0x0FE114 -- a whole page's image copied to both pages. */
void Pages_CopyImage(const void *image)
{
    gIwramCopy(gDrawPages.first, image, PAGE_BYTES);
    gIwramCopy(gDrawPages.second, image, PAGE_BYTES);
}

/* rom:0x0FE154 -- a whole page's image copied to the shown page. */
void ShownPage_CopyImage(const void *image)
{
    gIwramCopy(SHOWN_PAGE, image, PAGE_BYTES);
}

/* rom:0x0FE184 -- a whole page's image copied to both pages from line y
 * down. */
void Pages_CopyImageFromLine(const u8 *image, s32 y)
{
    s32 bytes = gDrawPages.width * gDrawPages.height;

    y *= gDrawPages.width;              /* from here the offset of line y */
    image += y;
    bytes -= y;
    gIwramCopy(gDrawPages.first + y, image, bytes);
    gIwramCopy(gDrawPages.second + y, image, bytes);
}

/* rom:0x0FE1DC -- a rectangle of a whole page's image copied to the same
 * place on both pages. */
void Pages_CopyImageRect(struct World *world, const u8 *image, s32 x, s32 y, s32 width, s32 height)
{
    u8 *first = gDrawPages.first;
    u8 *second = gDrawPages.second;
    s32 lineWidth;
    s32 start;
    s32 i;

    start = y * gDrawPages.width + x;
    lineWidth = gDrawPages.width;
    image += start;
    first += start;
    second += start;
    for (i = 0; i < height; i++)
    {
        gIwramCopy(first, image, width);
        gIwramCopy(second, image, width);
        image += lineWidth;
        first += lineWidth;
        second += lineWidth;
    }
}

/* rom:0x0FE250 -- the same onto the shown page. */
void ShownPage_CopyImageRect(struct World *world, const u8 *image, s32 x, s32 y, s32 width,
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

/* rom:0x0FE2A8 -- a picture's pixels put at (x, y) on both pages by the
 * IWRAM blitter. */
void Pages_BlitPixels(struct World *world, s32 picture, const void *pixels, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    u8 *first = gDrawPages.first;
    s32 lineWidth = gDrawPages.width;
    s32 start = lineWidth * y + x;

    first += start;
    Iwram_Call6(BLIT_ROUTINE, first, pixels, entry->width, entry->height,
                 entry->width, lineWidth);
    Iwram_Call6(BLIT_ROUTINE, gDrawPages.second + start, pixels, entry->width, entry->height,
                 entry->width, lineWidth);
}

/* rom:0x0FE330 -- the same onto the first page only. */
void FirstPage_BlitPixels(struct World *world, s32 picture, const void *pixels, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    u8 *first = gDrawPages.first;
    s32 lineWidth = gDrawPages.width;

    first += y * lineWidth + x;
    Iwram_Call6(BLIT_ROUTINE, first, pixels, entry->width, entry->height, entry->width, lineWidth);
}

/* rom:0x0FE380 -- a picture's pixels copied row by row to (x, y) on both
 * pages. */
void Pages_CopyPixels(struct World *world, s32 picture, const u8 *pixels, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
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
        Memory_Copy(first, pixels, width, BY_HALFWORDS);
        Memory_Copy(second, pixels, width, BY_HALFWORDS);
        pixels += width;
        first += lineWidth;
        second += lineWidth;
    }
}

/* rom:0x0FE3F0 -- the same onto the shown page. */
void ShownPage_CopyPixels(struct World *world, s32 picture, const u8 *pixels, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    s32 width = entry->width;
    s32 rows = entry->height;
    u8 *page = SHOWN_PAGE;
    s32 lineWidth;
    s32 start;
    s32 i;

    start = y * gDrawPages.width + x;
    lineWidth = gDrawPages.width;
    page += start;
    for (i = 0; i < rows; i++)
    {
        Memory_Copy(page, pixels, width, BY_HALFWORDS);
        pixels += width;
        page += lineWidth;
    }
}

/* rom:0x0FE450 -- a picture's pixels put at (x, y) on both pages by the
 * second blitter. */
void Pages_Blit2Pixels(struct World *world, s32 picture, const void *pixels, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    u8 *dest = gDrawPages.first;
    s32 lineWidth = gDrawPages.width;
    s32 start = lineWidth * y + x;

    dest += start;
    Picture_DrawKeyed(dest, lineWidth, pixels, entry->width, entry->height, 0);
    dest = gDrawPages.second;
    dest += start;
    Picture_DrawKeyed(dest, lineWidth, pixels, entry->width, entry->height, 0);
}

/* rom:0x0FE4C4 -- the same onto the shown page. */
void ShownPage_Blit2Pixels(struct World *world, s32 picture, const void *pixels, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    u8 *page = SHOWN_PAGE;
    s32 lineWidth = gDrawPages.width;

    page += y * lineWidth + x;
    Picture_DrawKeyed(page, lineWidth, pixels, entry->width, entry->height, 0);
}
