/* rom:0x133AA8..0x133AF0 -- the sky's line interrupt, ARM code.
 *
 * system_setup.c's Interrupts_SetUp copies these 0x48 bytes (68 of code and
 * the literal gGradientNext (0x030058A8)) to IWRAM gSkyLineInterruptCopy
 * (0x030001C0) and puts them in the third slot of the interrupt handlers'
 * table at gInterruptHandlers (0x03005890); race_view.c's
 * LineInterrupt_Enable points 0x030058A8 at a list of colours (gSkyGradient,
 * 0x03005564) and switches the line interrupt on. At each line match up to
 * line 79 the routine writes the next colour into palette entry 0, the
 * backdrop, and moves the match two lines down: a gradient of one colour
 * every two lines over the top half of the screen.
 *
 * The file is ARM: it is compiled by agbcc's ARM compiler (agbcc_arm,
 * scripts/build_agbcc_arm.sh) with -O2 -fomit-frame-pointer, its row in
 * src/cflags.csv; the code runs from IWRAM, where ARM is fast, and returns
 * with mov pc, lr. */
#include "global.h"
#include "palette.h"
#include "gba_registers.h"

#define BG_PLTT         ((vu16 *)0x05000000)

#define LAST_LINE       79
#define NEXT_MATCH      0x200       /* the VCOUNT match, DISPSTAT's bits 8-15, two lines on */

/* rom:0x133AA8 -- the gradient's next colour, then the next match. */
void Sky_LineInterrupt(void)
{
    u16 *colour;

    if (REG_VCOUNT > LAST_LINE)
        return;
    colour = gGradientNext;
    BG_PLTT[0] = *colour++;
    gGradientNext = colour;
    REG_DISPSTAT += NEXT_MATCH;
}
