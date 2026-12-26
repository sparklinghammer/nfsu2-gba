/* Pictures: unpacked, pasted into an atlas, drawn onto the pages. */
#ifndef GUARD_PICTURES_H
#define GUARD_PICTURES_H

#include "world.h"

#define PICTURE_PACKED  0x40            /* a picture's flag: its texels are packed */

struct PictureEntry;
struct Window;
struct World;

/* ---- the variables */

extern void *gPictureBuffer;                /* a page's room, for a picture unpacked */
extern const u8 sAssetStore[];              /* the menus' pictures and fonts: their bytes */
extern const struct PictureEntry sPictureDirectory[];  /* and their directory */

/* ---- background.c */

/* A screen opened. */
void Background_Open(struct World *world, s32 picture, s32 bank, s32 group);
/* Background_Open with bank 1 and the second bank 0. */
void Background_OpenInBank1(struct World *world, s32 picture, s32 group);
/* A screen opened from the scene's description. */
void Screen_OpenFromScene(struct World *world);

/* ---- draw_pages.c */

/* A rectangle of the shown page filled with value. */
void ShownPage_FillRect(struct World *world, s32 x, s32 y, s32 width, s32 height, s32 value);
/* A menu picture decoded into the buffer if it is packed. */
void Picture_Decode(struct World *world, s32 picture);
/* A whole page's image copied to both pages. */
void Pages_CopyImage(const void *image);
/* A whole page's image copied to the shown page. */
void ShownPage_CopyImage(const void *image);
/* A rectangle of a whole page's image copied to the same place on both pages. */
void Pages_CopyImageRect(struct World *world, const u8 *image, s32 x, s32 y, s32 width, s32 height);
void ShownPage_CopyImageRect(struct World *world, const u8 *image, s32 x, s32 y, s32 width,
                             s32 height);

/* ---- engine_asset_draw.c */

void Atlas_Paste(u8 *page, s32 lineWidth, const struct PictureEntry *record, const u8 *bank,
                 u32 key, s32 colour);
void Atlas_PasteSparing(u8 *page, s32 lineWidth, const struct PictureEntry *record, const u8 *bank,
                        u32 key, s32 colour, s32 low, s32 high);
/* Every texel but `key` pasted only where the page's own texel lies inside `low`..`high`. */
void Atlas_PasteInside(u8 *page, s32 lineWidth, const struct PictureEntry *record, const u8 *bank,
                       u32 key, s32 colour, s32 low, s32 high);

/* ---- engine_layer_maps.c */

/* The bitmap page shown, 0 or 1 (system_setup.c). */
s32 Bitmap_ShowPage(u32 page);

/* ---- engine_layer_setup.c */

/* A layer's width in pixels. */
u16 Layer_GetWidth(u32 layer);
/* The four layers shown or hidden at once (system_setup.c shows all four). */
s32 Layers_SetVisible(s32 bg0, s32 bg1, s32 bg2, s32 bg3);

/* ---- engine_layers.c */

/* Layer 0 to 3 shown (shown non-zero) or hidden. */
s32 Layer_SetVisible(u32 layer, s32 shown);
/* An affine layer's matrix (8.8) and its offset. */
s32 Layer_SetMatrixAndOffset(s32 layer, s32 pa, s32 pb, s32 pc, s32 pd, s32 x, s32 y);

/* ---- engine_lzss.c */

/* The LZSS stream at `src` decoded to `dest`. */
void Asset_Decode(const u8 *src, u8 *dest);
/* `count` 5-bit texels (a multiple of 8) unpacked from `src` to one byte each at `dest`. */
void Texels_Unpack5(const u8 *src, u8 *dest, s32 count);

/* ---- engine_picture.c */

s32 Picture_DrawKeyed(u8 *destination, s32 pitch, const u8 *source, s32 width, s32 height,
                      u32 transparent);
s32 Picture_DrawKeyedClipped(u8 *destination, s32 x, s32 y, s32 pitch, const u8 *source, s32 width,
                             s32 height, u32 transparent, const struct Window *clip);

/* ---- engine_rect.c */

/* A rectangle of halfwords copied. */
void Rect_CopyHalfwords(u16 *destination, const u16 *source, s32 width, s32 height, s32 sourcePitch,
                        s32 destinationPitch);
/* A line of `colour` bytes from (x0, y0) to (x1, y1) in a page `pitch` bytes wide. */
void BytePage_DrawLine(u8 *destination, s32 pitch, u8 colour, s32 x0, s32 y0, s32 x1, s32 y1);

/* ---- engine_texels.c */

/* `count` texels staged. */
void Atlas_Stage(u8 *texel, s32 count, s32 colour, u32 key, s32 replacement);
/* `count` texels of a car atlas put on their colour ramps. */
void Atlas_ApplyColourBases(u8 *texel, s32 count, s32 first, s32 second);

/* ---- picture_draw.c */

void Picture_Draw(struct World *world, s32 picture, s32 x, s32 y, s32 skipTop, s32 skipBottom);
void Picture_DrawClipped(struct World *world, s32 picture, s32 x, s32 y, s32 skipTop,
                         s32 skipBottom);
/* A whole-page picture copied to the shown page. */
void ShownPage_CopyFullPicture(struct World *world, s32 picture);
/* A rectangle of a whole-page picture copied to the same place on both pages. */
void Pages_CopyFullPictureRect(struct World *world, s32 picture, s32 x, s32 y, s32 width,
                               s32 height);
void ShownPage_CopyFullPictureRect(struct World *world, s32 picture, s32 x, s32 y, s32 width,
                                   s32 height);
/* A picture put at (x, y) on both pages by the second blitter. */
void Pages_Blit2Picture(struct World *world, s32 picture, s32 x, s32 y);
void Picture_DrawWithFlags(struct World *world, s32 picture, s32 x, s32 y);
/* A picture put at (x, y) on the shown page by the IWRAM blitter. */
void ShownPage_BlitPicture(struct World *world, s32 picture, s32 x, s32 y);
/* A picture copied row by row to (x, y) on both pages. */
void Pages_CopyPicture(struct World *world, s32 picture, s32 x, s32 y);
/* A picture copied to (x, y) on the shown page without its first skipTop lines. */
void ShownPage_CopyPictureCut(struct World *world, s32 picture, s32 x, s32 y, s32 skipTop);
/* A screen's context pointed at bank 1 and the menus' pictures. */
void Screen_OpenMenuBackground(struct World *world, s32 picture, s32 unused);
/* A screen closed. */
void Screen_Close(struct World *world);

/* ---- system_setup.c */

/* All 128 sprites hidden and reset. */
void Sprites_ResetAll(void);
/* The page drawn into this frame. */
void Pages_ChooseDrawPage(void);

/* ---- text_draw.c */

/* Does nothing. */
void RaceScreen_SetPicture(struct World *world, s32 picture);
s32 Screen_NeedsRedraw(void);

#endif /* GUARD_PICTURES_H */
