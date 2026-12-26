/* The two pages the game draws on in turn, and the fade of the palette. */
#ifndef GUARD_PAGES_H
#define GUARD_PAGES_H

#define PAGE_BYTES      (gDrawPages.width * gDrawPages.height)

struct DrawPages
{
    s16 width;                  /* +0x00: a line, in pixels, a byte each */
    s16 height;                 /* +0x02 */
    s16 unusedPixelBytes;       /* +0x04: 1; set by main() and read by nothing, as the two
                                   others */
    u16 unusedPitch;            /* +0x06: 240 */
    u8 depth;                   /* +0x08: 8 bits a pixel, or 15 for a single page (mode 3) */
    u8 pages;                   /* +0x09 */
    u16 unusedZero;             /* +0x0A */
    u8 *first;                  /* +0x0C */
    u8 *second;                 /* +0x10 */
};

/* A palette fade under way (PaletteFade_Step). */
struct PaletteFade
{
    const u16 *from;            /* +0x00 */
    const u16 *to;              /* +0x04 */
    u8 count;                   /* +0x08: the colours faded */
    u8 first;                   /* +0x09: the palette's entry of the first */
    u16 step;                   /* +0x0A: past steps, the fade is over */
    u16 steps;                  /* +0x0C */
};

extern struct DrawPages gDrawPages;
extern struct PaletteFade gPaletteFade;

#endif /* GUARD_PAGES_H */
