/* The engine layer's square root as its routines inline it
 * (src/game/engine_wide.c, engine_turn.c, engine_segment.c). The routine
 * of its own, Math_SquareRoot in src/game/engine_root.c, adds the shifted
 * remainder and the value's top bits in one statement; the inlined copies
 * need two (hundred-and-fiftieth batch, docs/NFSU2_DECOMPILATION.md). */
#ifndef GUARD_ENGINE_ROOT_H
#define GUARD_ENGINE_ROOT_H

/* The square root of a 32-bit value, two bits a step, at least 1. */
static inline u32 SquareRoot(u32 value)
{
    u32 root = 0;
    u32 remainder = 0;
    u32 i;
    u32 trial;

    for (i = 0; i < 16; i++)
    {
        /* matching: the shift and the add in two statements */
        remainder <<= 2;
        remainder += value >> 30;
        value <<= 2;
        root <<= 1;
        trial = (root << 1) | 1;
        if (remainder >= trial)
        {
            remainder -= trial;
            root++;
        }
    }
    if (root == 0)
        root = 1;
    return root;
}

#endif /* GUARD_ENGINE_ROOT_H */
