/* rom:0x77C278..0x77C2E4 -- the buttons of the windows over a screen
 * (message_box.c): a confirmation's two and a message's one. */
#include "global.h"
#include "message_box.h"
#include "text_ids.h"

/* 24 by 10, its middle at x from the window's left edge, or from its right edge when x is
 * negative, or the window's middle for 0; y is the same, here from the bottom edge. */
#define BUTTON(x, text)     { x, -17, 24, 10, text, 0xA3A3A3A3 }

const struct MessageButton sConfirmButtons[2] =
{
    BUTTON(40, TEXT_NO),
    BUTTON(-40, TEXT_YES),
};

/* Read by nothing. */
const struct MessageButton sUnusedOkCancelButtons[2] =
{
    BUTTON(40, TEXT_OK),
    BUTTON(-40, TEXT_CANCEL),
};

const struct MessageButton sMessageButton[1] =
{
    BUTTON(0, TEXT_OK),
};

/* Nothing holds its address. */
const u32 sUnusedZeros[7] = { 0 };
