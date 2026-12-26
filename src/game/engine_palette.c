/* rom:0x1424E4..0x1429AC -- the engine layer's palette loaders and
 * effects: the background palette loaded whole, by banks of sixteen, by
 * entry and by colour (each answering 0, or -1 for a missing source or an
 * index out of range); then brightened, scaled, darkened and faded toward
 * targets, then the whole palette faded and scaled. The masks of 31 are
 * locals declared first: matching, agbcc then keeps 31 in a register as
 * the cartridge does instead of extracting the components with shifts.
 * The colours (or targets) arrive as an untyped pointer copied into a
 * typed local declared first: matching, agbcc then copies that argument
 * after the others, as the cartridge does; the fades read each target
 * colour into its own local.
 * The tile loader before them is at the end of
 * src/game/engine_layer_maps.c. */
#include "global.h"
#include "memory.h"
#include "palette.h"
#include "gba_registers.h"

#define PALETTE_RAM         0x05000000
#define PALETTE_ENTRIES     256
#define BANK_ENTRIES        16
#define LOAD_FAILED         (-1)

/* rom:0x1424E4 -- the whole background palette. */
s32 Palette_LoadAll(const u16 *colours)
{
    if (colours == NULL)
        return LOAD_FAILED;
    Memory_Copy(BG_PALETTE, colours, PALETTE_ENTRIES * 2, BY_WORDS);
    return 0;
}

/* rom:0x142508 -- one bank of sixteen colours. */
s32 Palette_LoadBank(const u16 *colours, u16 bank)
{
    if (bank > 15 || colours == NULL)
        return LOAD_FAILED;
    Memory_Copy((u8 *)BG_PALETTE + bank * 32, colours, BANK_ENTRIES * 2, BY_WORDS);
    return 0;
}

/* rom:0x142538 -- one entry. */
s32 Palette_SetEntry(u16 index, u16 colour)
{
    if (index > PALETTE_ENTRIES - 1)
        return LOAD_FAILED;
    BG_PALETTE[index] = colour;
    return 0;
}

/* rom:0x142558 -- one entry of a bank. */
s32 Palette_SetBankEntry(u16 bank, u16 entry, u16 colour)
{
    if (entry > BANK_ENTRIES - 1)
        return LOAD_FAILED;
    ((u16 *)(bank * 32 + PALETTE_RAM))[entry] = colour;
    return 0;
}

/* rom:0x142580 -- one entry from its three 5-bit components (the neons
 * are written so). */
s32 Palette_WriteEntry(u16 index, u16 red, u16 green, u16 blue)
{
    if (index > PALETTE_ENTRIES - 1)
        return LOAD_FAILED;
    BG_PALETTE[index] = red | (green << 5) | (blue << 10);
    return 0;
}

/* rom:0x1425B8 -- one entry of a bank from its components. */
s32 Palette_WriteBankEntry(u16 bank, u16 entry, u16 red, u16 green, u16 blue)
{
    if (entry > PALETTE_ENTRIES - 1 || bank > BANK_ENTRIES - 1)
        return LOAD_FAILED;
    ((u16 *)(bank * 32 + PALETTE_RAM))[entry] = red | (green << 5) | (blue << 10);
    return 0;
}

/* rom:0x1425FC -- a run of entries from `first`, inside the palette. */
s32 Palette_LoadRun(u16 first, const u16 *colours, u16 count)
{
    if (colours == NULL || first > PALETTE_ENTRIES - 1 || first + count > PALETTE_ENTRIES)
        return LOAD_FAILED;
    Memory_Copy(&BG_PALETTE[first], colours, count * 2, BY_HALFWORDS);
    return 0;
}

/* rom:0x142640 -- a run of entries inside one bank. */
s32 Palette_LoadBankRun(u16 bank, u16 entry, const u16 *colours, u16 count)
{
    if (colours == NULL || entry > BANK_ENTRIES - 1 || entry + count > BANK_ENTRIES
        || bank > BANK_ENTRIES - 1)
        return LOAD_FAILED;
    Memory_Copy((u16 *)(bank * 32 + PALETTE_RAM) + entry, colours, count * 2, BY_HALFWORDS);
    return 0;
}

/* rom:0x14268C -- the whole palette from colours brightened: each
 * component raised by its amount, kept at 31 at most. */
void Palette_LoadBrightened(const u16 *colours, u32 red, u32 green, u32 blue)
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
        BG_PALETTE[i] = (b << 10) | (g << 5) | r;
        colours++;
    }
}

/* rom:0x1426EC -- a run of entries from colours scaled: each component
 * times its factor over 256, kept at 31 at most. */
void Palette_LoadRunScaled(const u16 *colours, u32 red, u32 green, u32 blue, u32 first, u32 count)
{
    u32 mask = 31;
    u16 *entry = &BG_PALETTE[first];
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

/* rom:0x142768 -- a run of entries darkened in place: each lit component
 * lowered by the amount, kept at 0 at least. */
void Palette_DarkenRun(u32 first, u32 count, s32 amount)
{
    s32 mask = 31;
    u16 *entry = &BG_PALETTE[first];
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

/* rom:0x1427C8 -- a run of entries faded up toward target colours: each
 * component below its target raised by the step, never past it. */
void Palette_FadeRunUp(const u16 *targets, u32 first, u32 count, s32 step)
{
    s32 mask = 31;
    u16 *entry = &BG_PALETTE[first];
    s32 colour;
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

/* rom:0x142854 -- the whole palette darkened in place. */
void Palette_Darken(s32 amount)
{
    u32 count = PALETTE_ENTRIES;
    s32 mask = 31;
    u16 *entry = BG_PALETTE;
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

/* rom:0x1428B0 -- the whole palette faded up toward target colours:
 * each component below its target raised by the step, never past it. */
void Palette_FadeUp(const void *data, s32 step)
{
    const u16 *targets = data;
    u32 count = PALETTE_ENTRIES;
    s32 mask = 31;
    u16 *entry = BG_PALETTE;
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

/* rom:0x142938 -- the whole palette from colours scaled: each component
 * times its factor over 256, kept at 31 at most. (The name comes from an
 * earlier reading of a caller.) */
void Background_LoadFromBank(const void *data, u32 red, u32 green, u32 blue)
{
    const u16 *colours = data;
    u32 count = PALETTE_ENTRIES;
    u32 mask = 31;
    u16 *entry = BG_PALETTE;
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
