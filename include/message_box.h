/* The message box (src/game/message_box.c, rom:0x118160..0x118D60): a
 * window drawn over the page shown, that runs its own frames until a
 * button is pressed. A text is a string when above 0xFFFF, else a string
 * id; more is a second line, or -1. The colours are palette indices: fill
 * up to 0xFF fills the window, a larger value is pixels copied into it. */
#ifndef GUARD_MESSAGE_BOX_H
#define GUARD_MESSAGE_BOX_H

/* The menus' colours for a box. */
#define BOX_FILL            21
#define BOX_COLOUR          19

/* A box in the menus' colours, and the same with a question. */
#define SHOW(text, more)    MessageBox_Show(text, more, 0, BOX_FILL, BOX_COLOUR, BOX_COLOUR)
#define CONFIRM(text, more) \
    MessageBox_Confirm(text, more, 0, BOX_FILL, BOX_COLOUR, BOX_COLOUR, 0)

#define MESSAGE_NO_LINE     (-1)
#define MESSAGE_LINK_LOST   2       /* MessageBox_Confirm's answer when the link is lost */

/* Two buttons; answers the button chosen (0 or 1), 0 for B, or 2 when the
 * link is lost. selected is the button under the cursor at first. */

/* One button; answers 0. */

/* ---- message_box.c */

s32 MessageBox_Confirm(u32 text, s32 more, void (*callback)(void), u16 fill, u16 colour,
                       u16 unusedColour, u8 selected);
s32 MessageBox_Show(s32 text, s32 more, void (*callback)(void), u16 fill, u16 colour,
                    u16 unusedColour);

/* A button: its place in the window (negative from the right or bottom
 * edge, 0 for the middle), its size and its text. */
struct MessageButton
{
    s16 x;                      /* +0x00 */
    s16 y;                      /* +0x02 */
    s16 width;                  /* +0x04 */
    s16 height;                 /* +0x06 */
    u32 text;                   /* +0x08 */
    u32 unusedFill;             /* +0x0C: 0xA3A3A3A3 in every button; read by nothing */
};

extern const struct MessageButton sConfirmButtons[2];      /* a confirmation's two */
extern const struct MessageButton sMessageButton[1];       /* a message's one */

#endif /* GUARD_MESSAGE_BOX_H */
