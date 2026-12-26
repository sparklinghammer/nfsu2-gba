/* rom:0x147848..0x147DD0 -- the engine layer's picture drawers: an asset
 * record's picture drawn or pasted into an 8-bit page. A record's
 * picture is LZSS-compressed (Asset_Decode, src/game/engine_lzss.c), packed
 * at 4 or 5 bits a texel (Texels_Unpack5, at the end of the same file,
 * spreads the 5-bit texels), or stored one byte a
 * texel and then read where it lies
 * (specs/NFSU2_MODEL_FORMAT.md, specs/NFSU2_LZSS_CODEC.md). Every drawer
 * adds `colour`, a palette offset, to the texels it writes; the pasters
 * leave the `key` texel undrawn and the last three test the texel
 * already in the page against a range of indexes. Asset_UnpackRuns, last,
 * unpacks a run-length stream. */
#include "global.h"
#include "world.h"
#include "memory.h"
#include "pictures.h"

#define ASSET_COMPRESSED    0x40
#define FORMAT_NIBBLES      3           /* two texels a byte, the high one first */
#define FORMAT_FIVE_BITS    4           /* eight texels in five bytes */
#define FORMAT_BYTES        5           /* one texel a byte */

/* `record`'s picture (its data at `src`) unpacked to `pixels`, one byte
 * a texel; a picture stored so is left where it lies (`pixels` is then
 * `src`). Written once and inlined by every drawer below. */
static inline void UnpackPicture(const struct PictureEntry *record, const u8 *src, u8 *pixels,
                                 s32 size)
{
    if (record->flags & ASSET_COMPRESSED)
    {
        Asset_Decode(src, pixels);
    }
    else if (record->format == FORMAT_BYTES)
    {
    }
    else if (record->format == FORMAT_NIBBLES)
    {
        const u8 *in = src;
        u8 *out = pixels;
        s32 count = size;

        do
        {
            s32 pair = *in++;

            *out++ = pair >> 4;
            *out++ = pair & 0xF;
            count -= 2;
        } while (count > 0);
    }
    else if (record->format == FORMAT_FIVE_BITS)
    {
        Texels_Unpack5(src, pixels, size);
    }
}

/* rom:0x147848 -- `record`'s picture (its data at `bank` plus its
 * offset) drawn into a page `lineWidth` texels wide from `page`. */
void Asset_DrawRecord(u8 *page, s32 lineWidth, const struct PictureEntry *record, const u8 *bank,
                      s32 colour)
{
    s32 width = record->width;
    s32 rows = record->height;
    const u8 *src = bank + record->offset;
    s32 size = width * rows;
    s32 inPlace = FALSE;
    u8 *pixels;

    if (record->format == FORMAT_BYTES && !(record->flags & ASSET_COMPRESSED))
        inPlace = TRUE;
    if (inPlace)
        pixels = (u8 *)src;
    else
        pixels = Memory_Allocate(size);
    UnpackPicture(record, src, pixels, size);

    src = pixels;

    while (rows-- != 0)
    {
        u8 *out = page;
        s32 count = width;

        while (count-- != 0)
            *out++ = *src++ + colour;
        page += lineWidth;
    }
    if (!inPlace)
        Memory_Free(pixels);
}

/* rom:0x14793C -- the same, every texel but `key` pasted. */
void Atlas_Paste(u8 *page, s32 lineWidth, const struct PictureEntry *record, const u8 *bank,
                 u32 key, s32 colour)
{
    s32 width = record->width;
    s32 rows = record->height;
    const u8 *src = bank + record->offset;
    s32 size = width * rows;
    s32 inPlace = FALSE;
    u8 *pixels;

    if (record->format == FORMAT_BYTES && !(record->flags & ASSET_COMPRESSED))
        inPlace = TRUE;
    if (inPlace)
        pixels = (u8 *)src;
    else
        pixels = Memory_Allocate(size);
    UnpackPicture(record, src, pixels, size);

    src = pixels;

    while (rows-- != 0)
    {
        u8 *out = page;
        s32 count = width;

        while (count-- != 0)
        {
            u32 value = *src++;

            if (value != key)
                *out = value + colour;
            out++;
        }
        page += lineWidth;
    }
    if (!inPlace)
        Memory_Free(pixels);
}

/* rom:0x147A38 -- every texel but `key` pasted where the page's own
 * texel lies outside `low`..`high`. */
void Asset_DrawOutsideRange(u8 *page, s32 lineWidth, const struct PictureEntry *record,
                            const u8 *bank, u32 key, s32 colour, s32 low, s32 high)
{
    s32 width = record->width;
    s32 rows = record->height;
    const u8 *src = bank + record->offset;
    s32 size = width * rows;
    s32 inPlace = FALSE;
    u8 *pixels;

    if (record->format == FORMAT_BYTES && !(record->flags & ASSET_COMPRESSED))
        inPlace = TRUE;
    if (inPlace)
        pixels = (u8 *)src;
    else
        pixels = Memory_Allocate(size);
    UnpackPicture(record, src, pixels, size);

    src = pixels;

    while (rows-- != 0)
    {
        u8 *out = page;
        s32 count = width;

        while (count-- != 0)
        {
            u32 value = *src++;

            if (value != key)
            {
                s32 under = *out;

                if (under < low || under > high)
                    *out = value + colour;
            }
            out++;
        }
        page += lineWidth;
    }
    if (!inPlace)
        Memory_Free(pixels);
}

/* rom:0x147B44 -- as Asset_DrawOutsideRange (rom:0x147A38), and index 0 in
 * the page spared too. Its block comes from Memory_AllocateBlock, the others'
 * from Memory_Allocate. */
void Atlas_PasteSparing(u8 *page, s32 lineWidth, const struct PictureEntry *record, const u8 *bank,
                        u32 key, s32 colour, s32 low, s32 high)
{
    s32 width = record->width;
    s32 rows = record->height;
    const u8 *src = bank + record->offset;
    s32 size = width * rows;
    s32 inPlace = FALSE;
    u8 *pixels;

    if (record->format == FORMAT_BYTES && !(record->flags & ASSET_COMPRESSED))
        inPlace = TRUE;
    if (inPlace)
        pixels = (u8 *)src;
    else
        pixels = Memory_AllocateBlock(size);
    UnpackPicture(record, src, pixels, size);

    src = pixels;

    while (rows-- != 0)
    {
        u8 *out = page;
        s32 count = width;

        while (count-- != 0)
        {
            u32 value = *src++;

            if (value != key)
            {
                s32 under = *out;

                if ((under < low || under > high) && under != 0)
                    *out = value + colour;
            }
            out++;
        }
        page += lineWidth;
    }
    if (!inPlace)
        Memory_Free(pixels);
}

/* rom:0x147C54 -- every texel but `key` pasted only where the page's own
 * texel lies inside `low`..`high`. */
void Atlas_PasteInside(u8 *page, s32 lineWidth, const struct PictureEntry *record, const u8 *bank,
                       u32 key, s32 colour, s32 low, s32 high)
{
    s32 width = record->width;
    s32 rows = record->height;
    const u8 *src = bank + record->offset;
    s32 size = width * rows;
    s32 inPlace = FALSE;
    u8 *pixels;

    if (record->format == FORMAT_BYTES && !(record->flags & ASSET_COMPRESSED))
        inPlace = TRUE;
    if (inPlace)
        pixels = (u8 *)src;
    else
        pixels = Memory_Allocate(size);
    UnpackPicture(record, src, pixels, size);

    src = pixels;

    while (rows-- != 0)
    {
        u8 *out = page;
        s32 count = width;

        while (count-- != 0)
        {
            u32 value = *src++;

            if (value != key)
            {
                s32 under = *out;

                if (under >= low && under <= high)
                    *out = value + colour;
            }
            out++;
        }
        page += lineWidth;
    }
    if (!inPlace)
        Memory_Free(pixels);
}

/* rom:0x147D60 -- a run-length stream unpacked into `dest`, at most `size`
 * bytes: each control byte gives a run of (control & 0x7F) + 1 bytes, one
 * byte repeated when bit 7 is set, else copied as they come. A run longer
 * than what is left ends the unpacking. Answers the bytes written. The
 * control byte is a u8: as a wider type the run's register life is two
 * insns shorter, global.c allocates it before the loop counter and the
 * two swap registers (scripts/replay_global_alloc.py). */
s32 Asset_UnpackRuns(const u8 *src, u8 *dest, s32 size)
{
    s32 written = 0;

    while (size != 0)
    {
        u8 control = *src++;
        s32 run = (control & ~0x80) + 1;
        s32 i;

        if (run > size)
            return written;
        if (control & 0x80)
        {
            u8 value = *src++;

            for (i = 0; i < run; i++)
                dest[i] = value;
        }
        else
        {
            for (i = 0; i < run; i++)
                dest[i] = *src++;
        }
        dest += run;
        size -= run;
        written += run;
    }
    return written;
}
