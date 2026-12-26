/* rom:0x1429AC..0x142A90 -- the engine layer: a buffer of colours
 * darkened, and a buffer of colours faded toward targets. */
#include "global.h"
#include "palette.h"

/* rom:0x1429AC -- a run of colours in any buffer darkened in place. */
void Palette_DarkenBuffer(u16 *colours, u32 first, u32 count, s32 amount)
{
    s32 mask = 31;
    u16 *entry = &colours[first];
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

/* rom:0x142A08 -- a run of colours faded toward a run of targets: each
 * component below its target is raised by `step`, and none passes it
 * (game_frame.c's gradient). The entry is set in two statements: the
 * extra insn before the loop makes `targets` live one insn longer, so
 * global.c allocates the counter first and the two get the cartridge's
 * ip and r8 (scripts/replay_global_alloc.py). */
void Palette_FadeBufferUp(u16 *colours, const u16 *targets, u32 first, u32 count, s32 step)
{
    s32 mask = 31;
    u16 *entry = colours;
    s32 colour;
    s32 target;
    s32 r;
    s32 g;
    s32 b;
    s32 targetR;
    s32 targetG;
    s32 targetB;
    u32 i;

    entry += first;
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
