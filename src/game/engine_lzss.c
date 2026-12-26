/* rom:0x14752C..0x147848 -- the engine layer's two LZSS decoders
 * (specs/NFSU2_LZSS_CODEC.md): a stream unpacked to bytes, and the same
 * stream unpacked to VRAM, which takes no byte writes, a halfword at a
 * time. A stream starts with a word whose top 24 bits are the unpacked
 * size; then each flag byte, read high bit first, tells whether the next
 * item is a literal byte (bit clear) or a match of 3 to 18 bytes copied
 * from a 4,096-byte ring (bit set: two bytes, the offset's high nibble
 * with the length, and its low byte). The ring starts filled with 0xFF
 * and writing starts 18 bytes before its end. The drawers that call them
 * are in src/game/engine_asset_draw.c; they also call the last routine,
 * the 5-bit texel unpacker (Texels_Unpack5, rom:0x1477C4).
 *
 * matching: in both, one byte variable holds the flag byte as it is read
 * and the literal, and one counter, `i`, counts the header's bytes, fills
 * the ring and holds the match's first byte and then its length. A byte
 * read into `flags` directly is reloaded into the next of reload's spill
 * registers, which moves the bit's and the flags' reloads after it; one
 * counter for the two entry loops alone is allocated before the remaining
 * count (18 references over 36 insns); used for the match too it lives
 * across the decoding loop, comes after the remaining count, and takes r3
 * as on the cartridge. */
#include "global.h"
#include "memory.h"
#include "pictures.h"

#define RING_SIZE           0x1000
#define RING_MASK           (RING_SIZE - 1)
#define RING_START          (RING_SIZE - 18)    /* N - F */
#define RING_FILL           0xFF
#define FLAG_MATCH          0x80

/* rom:0x14752C -- the LZSS stream at `src` decoded to `dest`. */
void Asset_Decode(const u8 *src, u8 *dest)
{
    u8 header[4];
    s32 bit;
    u32 flags;
    u32 offset;
    u32 written = 0;
    u8 *byte = header;
    u8 *ring = Memory_Allocate(RING_SIZE + 17);
    u32 size;
    s32 remaining;
    s32 at;
    s32 i;

    for (i = 0; i < 4; i++)
        byte[i] = *src++;
    size = *(u32 *)header >> 8;
    remaining = size;
    for (i = 0; i < RING_START; i++)
        ring[i] = RING_FILL;
    at = RING_START;
    bit = 7;
    flags = 7;

    for (;;)
    {
        u8 value;

        flags <<= 1;
        if (++bit == 8)
        {
            value = *src++;
            flags = value;
            bit = 0;
        }
        if (!(flags & FLAG_MATCH))
        {
            value = *src++;
            if (written < size)
            {
                *dest++ = value;
                if (--remaining <= 0)
                    break;
            }
            ring[at] = value;
            at = (at + 1) & RING_MASK;
            written++;
        }
        else
        {
            s32 k;

            i = *src++;
            offset = *src++;
            offset |= (i << 8) & 0xF00;
            i = ((u32)i >> 4) + 2;
            for (k = 0; k <= i; k++)
            {
                value = ring[(at - offset - 1) & RING_MASK];
                if (written < size)
                {
                    *dest++ = value;
                    if (--remaining <= 0)
                        break;
                }
                ring[at] = value;
                at = (at + 1) & RING_MASK;
                written++;
            }
        }
    }
    Memory_Free(ring);
}

/* rom:0x147650 -- the LZSS stream at `src` decoded to `dest` a halfword at
 * a time (VRAM takes no byte writes): each byte waits for the next. */
void Asset_DecodeToVram(const u8 *src, u16 *dest)
{
    u8 header[4];
    s32 bit;
    u32 flags;
    u32 offset;
    u32 size;
    u32 written = 0;
    u8 *byte = header;
    s32 pending = 2;
    u32 low;
    u8 *ring = Memory_Allocate(RING_SIZE + 17);
    s32 remaining;
    s32 at;
    s32 i;

    for (i = 0; i < 4; i++)
        byte[i] = *src++;
    size = *(u32 *)header >> 8;
    remaining = size;
    for (i = 0; i < RING_START; i++)
        ring[i] = RING_FILL;
    at = RING_START;
    bit = 7;
    flags = 7;

    while (TRUE)
    {
        u8 value;

        flags <<= 1;
        if (++bit == 8)
        {
            value = *src++;
            flags = value;
            bit = 0;
        }
        if (!(flags & FLAG_MATCH))
        {
            value = *src++;
            if (written < size)
            {
                if (--pending == 0)
                {
                    *dest++ = (value << 8) | low;
                    pending = 2;
                }
                else
                    low = value;
                if (--remaining <= 0)
                    break;
            }
            ring[at] = value;
            at = (at + 1) & RING_MASK;
            written++;
        }
        else
        {
            s32 k;

            i = *src++;
            offset = *src++;
            offset |= (i << 8) & 0xF00;
            i = ((u32)i >> 4) + 2;
            for (k = 0; k <= i; k++)
            {
                value = ring[(at - offset - 1) & RING_MASK];
                if (written < size)
                {
                    if (--pending == 0)
                    {
                        *dest++ = (value << 8) | low;
                        pending = 2;
                    }
                    else
                        low = value;
                    if (--remaining <= 0)
                        break;
                }
                ring[at] = value;
                at = (at + 1) & RING_MASK;
                written++;
            }
        }
    }
    Memory_Free(ring);
}

/* rom:0x1477C4 -- `count` 5-bit texels (a multiple of 8) unpacked from
 * `src` to one byte each at `dest`, the highest bits first: each five
 * bytes give eight texels.
 *
 * matching: the third byte is unsigned (its shift is `lsrs`) and the two
 * reused bytes signed (`asrs`). The destination and the count are copied
 * before the loop: the two copies add two insns to the source pointer's
 * life (68 against 66) and none to the second byte's, so global.c serves
 * the second byte (22 references over 48 insns) before the source (31
 * over 68), and the byte takes r5 and the source r6 as on the cartridge
 * (scripts/replay_global_alloc.py). */
void Texels_Unpack5(const u8 *src, u8 *dest, s32 count)
{
    s32 a;
    s32 b;
    u32 c;
    u8 *out = dest;
    s32 left = count;

    do
    {
        a = *src++;
        b = *src++;
        c = *src++;
        *out++ = a >> 3;
        *out++ = ((a & 7) << 2) | (b >> 6);
        a = *src++;
        *out++ = (b & 0x3E) >> 1;
        *out++ = ((b & 1) << 4) | (c >> 4);
        b = *src++;
        *out++ = ((c & 0xF) << 1) | (a >> 7);
        *out++ = (a & 0x7C) >> 2;
        *out++ = ((a & 3) << 3) | (b >> 5);
        *out++ = b & 0x1F;
        left -= 8;
    } while (left > 0);
}
