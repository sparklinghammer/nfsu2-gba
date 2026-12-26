/* The engine layer's fill of bytes (BytePage_FillBytes, rom:0x148EE4,
 * src/game/engine_rect.c) as an inline function: the rectangle fill
 * (BytePage_FillRect, rom:0x148A34, src/game/engine_line.c) repeats its body
 * for each row, as the cartridge does. */
#ifndef GUARD_ENGINE_FILL_H
#define GUARD_ENGINE_FILL_H

/* `count` bytes from `base + offset` set to `value`'s bytes, written as if
 * the page took halfwords: an odd first byte merged with the halfword's
 * other byte, a second byte alone when the offset is two past a word,
 * whole words, then a byte for each halfword left and an odd last byte
 * merged the same way. The stores are bytes, so the two merges keep only
 * the byte written. */
static inline void FillBytes(s32 offset, s32 count, u8 *base, u32 value)
{
    u32 highMask;
    u32 lowMask;
    u32 high;
    u32 low;
    u8 *at;
    u32 *word;
    s32 words;

    if (count <= 0)
        return;
    /* matching: the masks set after the test, in registers of their own */
    highMask = 0xFF00;
    lowMask = 0xFF;
    high = value & highMask;
    low = value & lowMask;
    at = base + offset;
    if (offset & 1)
    {
        *at = (*at & lowMask) | high;
        at++;
        if (--count <= 0)
            return;
        offset++;
    }
    if ((offset >> 1) & 1)
    {
        *at = value;
        at++;
        count -= 2;
        if (count <= 0)
            return;
    }
    words = count >> 2;
    word = (u32 *)at;
    count -= words << 2;
    while (words != 0)
    {
        *word++ = value;
        words--;
    }
    if (count <= 0)
        return;
    at = (u8 *)word;
    if (count > 1)
    {
        *at = value;
        at++;
        count -= 2;
        if (count <= 0)
            return;
    }
    /* matching: the merge with the byte kept, which combine reduces to the
     * byte alone once flow.c has kept the high mask alive this far */
    if (count != 0)
        *at = (*at & highMask) | low;
}

#endif /* GUARD_ENGINE_FILL_H */
