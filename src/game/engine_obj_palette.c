/* rom:0x1456EC..0x145C04 -- the engine layer's sprite palette, the
 * counterpart of engine_palette.c for 0x05000200: loaded whole (by the
 * IWRAM copy routine), by banks of sixteen, by entry and by colour (each
 * answering 0, or -1 for a missing source or an index out of range);
 * then brightened, scaled, darkened and faded toward targets, and the
 * whole palette faded and scaled. The masks of 31 and the typed copies of
 * untyped sources are written as in engine_palette.c (matching). */
#include "global.h"
#include "memory.h"
#include "palette.h"
#include "engine_calls.h"
#include "gba_registers.h"

typedef void (*CopyFunc)(void *destination, const void *source, u32 bytes);

#define OBJ_PALETTE_RAM     0x05000200
#define PALETTE_ENTRIES     256
#define BANK_ENTRIES        16
#define LOAD_FAILED         (-1)

/* rom:0x1456EC -- the whole sprite palette. */
s32 ObjPalette_LoadAll(const u16 *colours)
{
    if (colours == NULL)
        return LOAD_FAILED;
    gIwramCopy(OBJ_PALETTE, colours, PALETTE_ENTRIES * 2);
    return 0;
}

/* rom:0x14571C -- one bank of sixteen colours. */
s32 ObjPalette_LoadBank(const u16 *colours, u16 bank)
{
    if (bank > 15 || colours == NULL)
        return LOAD_FAILED;
    gIwramCopy((u8 *)OBJ_PALETTE + bank * 32, colours, BANK_ENTRIES * 2);
    return 0;
}

/* rom:0x145754 -- one entry. */
s32 ObjPalette_SetEntry(u16 index, u16 colour)
{
    if (index > PALETTE_ENTRIES - 1)
        return LOAD_FAILED;
    OBJ_PALETTE[index] = colour;
    return 0;
}

/* rom:0x145778 -- one entry of a bank. */
s32 ObjPalette_SetBankEntry(u16 bank, u16 entry, u16 colour)
{
    if (bank > BANK_ENTRIES - 1 || entry > BANK_ENTRIES - 1)
        return LOAD_FAILED;
    ((u16 *)(bank * 32 + OBJ_PALETTE_RAM))[entry] = colour;
    return 0;
}

/* rom:0x1457A8 -- one entry from its three 5-bit components. */
s32 ObjPalette_WriteEntry(u16 index, u16 red, u16 green, u16 blue)
{
    if (index > PALETTE_ENTRIES - 1)
        return LOAD_FAILED;
    OBJ_PALETTE[index] = red | (green << 5) | (blue << 10);
    return 0;
}

/* rom:0x1457E4 -- one entry of a bank from its components (the entry is
 * checked against 256, as in the background's version). */
s32 ObjPalette_WriteBankEntry(u16 bank, u16 entry, u16 red, u16 green, u16 blue)
{
    if (entry > PALETTE_ENTRIES - 1 || bank > BANK_ENTRIES - 1)
        return LOAD_FAILED;
    ((u16 *)(bank * 32 + OBJ_PALETTE_RAM))[entry] = red | (green << 5) | (blue << 10);
    return 0;
}

/* rom:0x14582C -- a run of entries from `first`, inside the palette. */
s32 ObjPalette_LoadRun(u16 first, const u16 *colours, u16 count)
{
    if (colours == NULL || first > PALETTE_ENTRIES - 1 || first + count > PALETTE_ENTRIES)
        return LOAD_FAILED;
    Memory_Copy(&OBJ_PALETTE[first], colours, count * 2, BY_HALFWORDS);
    return 0;
}

/* rom:0x145870 -- a run of entries inside one bank. */
s32 ObjPalette_LoadBankRun(u16 bank, u16 entry, const u16 *colours, u16 count)
{
    if (colours == NULL || entry > BANK_ENTRIES - 1 || entry + count > BANK_ENTRIES
        || bank > BANK_ENTRIES - 1)
        return LOAD_FAILED;
    Memory_Copy((u16 *)(bank * 32 + OBJ_PALETTE_RAM) + entry, colours, count * 2, BY_HALFWORDS);
    return 0;
}

/* rom:0x1458C0 -- the whole palette from colours brightened: each
 * component raised by its amount, kept at 31 at most. */
void ObjPalette_LoadBrightened(const u16 *colours, u32 red, u32 green, u32 blue)
{
    u32 mask = 31;
    u32 colour;
    u32 r;
    u32 g;
    u32 b;
    u32 i;

    for (i = 0; i < PALETTE_ENTRIES; i++)
    {
        colour = *colours;
        r = colour & mask;
        g = (colour >> 5) & mask;
        b = (colour >> 10) & mask;
        r += red;
        if (r > mask)
            r = mask;
        g += green;
        if (g > mask)
            g = mask;
        b += blue;
        if (b > mask)
            b = mask;
        OBJ_PALETTE[i] = (b << 10) | (g << 5) | r;
        colours++;
    }
}

/* rom:0x145924 -- a run of entries scaled from the same run of colours
 * (the background's version reads colours from their start): each
 * component times its factor over 256, kept at 31 at most. */
void ObjPalette_LoadRunScaled(const u16 *colours, u32 red, u32 green, u32 blue, u32 first,
                              u32 count)
{
    u32 mask = 31;
    u16 *entry = &OBJ_PALETTE[first];
    u32 colour;
    u32 r;
    u32 g;
    u32 b;
    u32 i;

    colours += first;

    for (i = 0; i < count; i++)
    {
        colour = *colours;
        r = colour & mask;
        g = (colour >> 5) & mask;
        b = (colour >> 10) & mask;
        r = (red * r) >> 8;
        if (r > mask)
            r = mask;
        g = (green * g) >> 8;
        if (g > mask)
            g = mask;
        b = (blue * b) >> 8;
        if (b > mask)
            b = mask;
        *entry = (b << 10) | (g << 5) | r;
        entry++;
        colours++;
    }
}

/* rom:0x1459A4 -- a run of entries darkened in place: each lit component
 * lowered by the amount, kept at 0 at least. */
void ObjPalette_DarkenRun(u32 first, u32 count, s32 amount)
{
    s32 mask = 31;
    u16 *entry = &OBJ_PALETTE[first];
    s32 colour;
    s32 r;
    s32 g;
    s32 b;
    u32 i;

    for (i = 0; i < count; i++)
    {
        colour = *entry;
        r = colour & mask;
        g = (colour >> 5) & mask;
        b = (colour >> 10) & mask;
        if (r > 0)
            r -= amount;
        if (r < 0)
            r = 0;
        if (g > 0)
            g -= amount;
        if (g < 0)
            g = 0;
        if (b > 0)
            b -= amount;
        if (b < 0)
            b = 0;
        *entry = (b << 10) | (g << 5) | r;
        entry++;
    }
}

/* rom:0x145A08 -- a run of entries faded up toward the same run of target
 * colours (the background's version reads targets from their start):
 * each component below its target raised by the step, never past it. */
void ObjPalette_FadeRunUp(const u16 *targets, u32 first, u32 count, s32 step)
{
    s32 mask = 31;
    u16 *entry = &OBJ_PALETTE[first];
    s32 colour;
    s32 r;
    s32 g;
    s32 b;
    s32 targetR;
    s32 targetG;
    s32 targetB;
    u32 i;

    targets += first;

    for (i = 0; i < count; i++)
    {
        colour = *entry;
        r = colour & mask;
        g = (colour >> 5) & mask;
        b = (colour >> 10) & mask;
        colour = *targets;
        targetR = colour & mask;
        targetG = (colour >> 5) & mask;
        targetB = (colour >> 10) & mask;
        if (r < targetR)
            r += step;
        if (r > targetR)
            r = targetR;
        if (g < targetG)
            g += step;
        if (g > targetG)
            g = targetG;
        if (b < targetB)
            b += step;
        if (b > targetB)
            b = targetB;
        *entry = (b << 10) | (g << 5) | r;
        entry++;
        targets++;
    }
}

/* rom:0x145AA8 -- the whole palette darkened in place. */
void ObjPalette_Darken(s32 amount)
{
    u32 count = PALETTE_ENTRIES;
    s32 mask = 31;
    u16 *entry = OBJ_PALETTE;
    s32 colour;
    s32 r;
    s32 g;
    s32 b;
    u32 i;

    for (i = 0; i < count; i++)
    {
        colour = *entry;
        r = colour & mask;
        g = (colour >> 5) & mask;
        b = (colour >> 10) & mask;
        if (r > 0)
            r -= amount;
        if (r < 0)
            r = 0;
        if (g > 0)
            g -= amount;
        if (g < 0)
            g = 0;
        if (b > 0)
            b -= amount;
        if (b < 0)
            b = 0;
        *entry = (b << 10) | (g << 5) | r;
        entry++;
    }
}

/* rom:0x145B04 -- the whole palette faded up toward target colours. */
void ObjPalette_FadeUp(const void *data, s32 step)
{
    const u16 *targets = data;
    u32 count = PALETTE_ENTRIES;
    s32 mask = 31;
    u16 *entry = OBJ_PALETTE;
    s32 colour;
    s32 target;
    s32 r;
    s32 g;
    s32 b;
    s32 targetR;
    s32 targetG;
    s32 targetB;
    u32 i;

    for (i = 0; i < count; i++)
    {
        colour = *entry;
        r = colour & mask;
        g = (colour >> 5) & mask;
        b = (colour >> 10) & mask;
        target = *targets;
        targetR = target & mask;
        targetG = (target >> 5) & mask;
        targetB = (target >> 10) & mask;
        if (r < targetR)
            r += step;
        if (r > targetR)
            r = targetR;
        if (g < targetG)
            g += step;
        if (g > targetG)
            g = targetG;
        if (b < targetB)
            b += step;
        if (b > targetB)
            b = targetB;
        *entry = (b << 10) | (g << 5) | r;
        entry++;
        targets++;
    }
}

/* rom:0x145B8C -- the whole palette from colours scaled. */
void ObjPalette_LoadScaled(const void *data, u32 red, u32 green, u32 blue)
{
    const u16 *colours = data;
    u32 count = PALETTE_ENTRIES;
    u32 mask = 31;
    u16 *entry = OBJ_PALETTE;
    u32 colour;
    u32 r;
    u32 g;
    u32 b;
    u32 i;

    for (i = 0; i < count; i++)
    {
        colour = *colours;
        r = colour & mask;
        g = (colour >> 5) & mask;
        b = (colour >> 10) & mask;
        r = (red * r) >> 8;
        if (r > mask)
            r = mask;
        g = (green * g) >> 8;
        if (g > mask)
            g = mask;
        b = (blue * b) >> 8;
        if (b > mask)
            b = mask;
        *entry = (b << 10) | (g << 5) | r;
        entry++;
        colours++;
    }
}
