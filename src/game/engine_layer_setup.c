/* rom:0x1419DC..0x141E68 -- the engine layer's background sizes and
 * controls: a layer's width and height by the video mode, a step of a
 * background palette fade, a text layer's map filled or cleared, the four
 * layers shown at once, BGxCNT's fields set one by one, and the
 * backgrounds' mosaic size. The affine matrix before them is in
 * src/game/engine_layers.c; the scrolls, rotations, maps
 * and tiles follow in src/game/engine_layer_maps.c. */
#include "global.h"
#include "engine_layers.h"
#include "mosaic.h"
#include "pages.h"
#include "palette.h"
#include "pictures.h"
#include "gba_registers.h"

u32 Layer_GetTextHeight(u32 size);
u32 Layer_GetTextWidth(u32 size);
u32 Layer_GetAffineSide(u32 size);
s32 Layer_FillTextRect(u32 layer, u16 x, u16 y, u16 width, u16 height, u16 entry);

/* rom:0x1419DC -- a layer's width in pixels: in mode 0 and for layers 0
 * and 1 of mode 1 from its size field by Layer_GetTextHeight, for an affine layer
 * by Layer_GetAffineSide, the drawing pages' width in modes 3 and 4, 160 in mode
 * 5, 0 for a layer the mode does not have. */
u16 Layer_GetWidth(u32 layer)
{
    u32 size = REG_BGCNT[layer].size;

    switch (REG_DISPCNT_BITS.mode)
    {
    case 0:
        return Layer_GetTextHeight(size);
    case 1:
        if (layer <= 1)
            return Layer_GetTextHeight(size);
        if (layer == 2)
            return Layer_GetAffineSide(size);
        break;
    case 2:
        if (layer <= 1)
            break;
        return Layer_GetAffineSide(size);
    case 3:
    case 4:
        return gDrawPages.width;
    case 5:
        return 160;
    }
    return 0;
}

/* rom:0x141A64 -- a layer's height in pixels, the same way: Layer_GetTextWidth
 * in mode 0 but Layer_GetTextHeight for layers 0 and 1 of mode 1, and in mode 1
 * the affine side for layer 3 (which mode 1 does not have) rather than
 * layer 2, whose height is therefore 0; 128 in mode 5. */
u16 Layer_GetHeight(u32 layer)
{
    u32 size = REG_BGCNT[layer].size;

    switch (REG_DISPCNT_BITS.mode)
    {
    case 0:
        return Layer_GetTextWidth(size);
    case 1:
        if (layer <= 1)
            return Layer_GetTextHeight(size);
        if (layer == 3)
            return Layer_GetAffineSide(size);
        break;
    case 2:
        if (layer <= 1)
            break;
        return Layer_GetAffineSide(size);
    case 3:
    case 4:
        return gDrawPages.height;
    case 5:
        return 128;
    }
    return 0;
}

/* rom:0x141AEC -- one step of a fade: `count` background colours from
 * `first` set `step / steps` of the way from `from` to `to`, then the step
 * advanced, held at steps + 1 once the fade is over. */
void PaletteFade_Step(struct PaletteFade *fade)
{
    u32 i;
    u16 *palette;
    const u16 *from;
    const u16 *to;
    u32 count;
    s32 mask = 31;
    s32 steps;
    s32 step;

    palette = BG_PALETTE;
    from = fade->from;
    to = fade->to;
    steps = fade->steps;
    step = fade->step;
    count = fade->count;
    palette += fade->first;
    for (i = 0; i < count; i++)
    {
        s32 colour = *from++;
        s32 red = colour & mask;
        s32 green = (colour >> 5) & mask;
        s32 blue = (colour >> 10) & mask;
        s32 dRed;
        s32 dGreen;
        s32 dBlue;

        colour = *to++;     /* matching: the target read into the same local */
        dRed = colour & mask;
        dGreen = (colour >> 5) & mask;
        dBlue = (colour >> 10) & mask;

        dRed -= red;
        dGreen -= green;
        dBlue -= blue;
        red += dRed * step / steps;
        green += dGreen * step / steps;
        blue += dBlue * step / steps;
        *palette++ = (blue << 10) | (green << 5) | red;
    }
    step++;
    if (step > steps)
        step = steps + 1;
    fade->step = step;
}

/* rom:0x141BC8 -- 256 for size fields 0 and 1, 512 for 2 and 3: the
 * hardware's height of a text layer, which Layer_GetWidth takes as its
 * width (a 512 x 256 layer is measured 256 wide). */
u32 Layer_GetTextHeight(u32 size)
{
    switch (size)
    {
    case 0:
    case 1:
        return 256;
    case 2:
    case 3:
        return 512;
    }
    return 0;
}

/* rom:0x141BE0 -- 256 for size fields 0 and 2, 512 for 1 and 3: the
 * hardware's width of a text layer, used for its height. */
u32 Layer_GetTextWidth(u32 size)
{
    switch (size)
    {
    case 0:
    case 2:
        return 256;
    case 1:
    case 3:
        return 512;
    }
    return 0;
}

/* rom:0x141C00 -- an affine layer's side for its size field. */
u32 Layer_GetAffineSide(u32 size)
{
    switch (size)
    {
    case 0:
        return 128;
    case 1:
        return 256;
    case 2:
        return 512;
    case 3:
        return 1024;
    }
    return 0;
}

/* rom:0x141C2C -- a rectangle of a text layer's map, from tile column x
 * and row y, filled with one entry. */
s32 Layer_FillTextRect(u32 layer, u16 x, u16 y, u16 width, u16 height, u16 entry)
{
    u16 columns = Layer_GetWidth(layer) / 8;
    u16 *row = MapEntry(layer, x + columns * y);
    u16 i;
    u16 j;

    if (row != NULL)
    {
        for (j = 0; j < height; j++)
        {
            u16 *at = row;

            for (i = 0; i < width; i++)
                *at++ = entry;
            row += columns;
        }
    }
    return 0;
}

/* rom:0x141CC0 -- a layer's map cleared. The width and height passed are
 * in pixels, so the rectangle is eight times too wide and too high and
 * the fill runs past the map. */
s32 Layer_ClearMap(u32 layer)
{
    Layer_FillTextRect(layer, 0, 0, Layer_GetWidth(layer), Layer_GetHeight(layer), 0);
    return 0;
}

/* rom:0x141CF8 -- the four layers shown or hidden at once
 * (system_setup.c shows all four). */
s32 Layers_SetVisible(s32 bg0, s32 bg1, s32 bg2, s32 bg3)
{
    Layer_SetVisible(0, bg0);
    Layer_SetVisible(1, bg1);
    Layer_SetVisible(2, bg2);
    Layer_SetVisible(3, bg3);
    return 0;
}

/* rom:0x141D34 -- a layer's size field. */
s32 Layer_SetSize(u32 layer, u32 size)
{
    REG_BGCNT[layer].size = size;
    return 0;
}

/* rom:0x141D50 -- a layer's map base, 0 to 31. */
s32 Layer_SetMapBase(u32 layer, u32 base)
{
    if (base > 31)
        return LAYER_FAILED;
    REG_BGCNT[layer].screenBase = base;
    return 0;
}

/* rom:0x141D7C -- a layer's colour mode (1 for 256 colours). */
s32 Layer_SetColourMode(u32 layer, u32 colours256)
{
    REG_BGCNT[layer].colours256 = colours256;
    return 0;
}

/* rom:0x141D98 -- a layer's mosaic: only 0, off, is accepted. */
s32 Layer_SetMosaic(u32 layer, u32 mosaic)
{
    if (mosaic != 0)
        return LAYER_FAILED;
    REG_BGCNT[layer].mosaic = mosaic;
    return 0;
}

/* rom:0x141DBC -- a layer's tile base, 0 to 3. */
s32 Layer_SetTileBase(u32 layer, u32 base)
{
    if (base > 3)
        return LAYER_FAILED;
    REG_BGCNT[layer].charBase = base;
    return 0;
}

/* rom:0x141DEC -- a layer's priority, 0 to 3. */
s32 Layer_SetPriority(u32 layer, u32 priority)
{
    if (priority > 3)
        return LAYER_FAILED;
    REG_BGCNT[layer].priority = priority;
    return 0;
}

/* rom:0x141E18 -- an affine layer's wrapping. */
s32 Layer_SetWrap(u32 layer, u32 wrap)
{
    REG_BGCNT[layer].wrap = wrap;
    return 0;
}

/* rom:0x141E38 -- the backgrounds' mosaic size, 0 to 15 each way, set in
 * the shadow's first byte and the shadow copied to REG_MOSAIC. */
s32 Layers_SetMosaicSize(u32 width, u32 height)
{
    if (width > MOSAIC_MAX || height > MOSAIC_MAX)
        return LAYER_FAILED;
    gMosaicShadow.bgWidth = width;
    gMosaicShadow.bgHeight = height;
    REG_MOSAIC = *(u16 *)&gMosaicShadow;
    return 0;
}
