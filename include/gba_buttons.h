/* The GBA's buttons, as bits of the key register (REG_KEYINPUT,
 * 0x04000130) once inverted so that a pressed button reads 1. Keys_Read
 * (engine_calls.c) keeps the buttons held in gKeysHeld and those newly
 * pressed in gKeysPressed once a frame; these are the bits tested. */
#ifndef GUARD_GBA_BUTTONS_H
#define GUARD_GBA_BUTTONS_H

#define BUTTON_A            0x0001
#define BUTTON_B            0x0002
#define BUTTON_SELECT       0x0004
#define BUTTON_START        0x0008
#define BUTTON_RIGHT        0x0010
#define BUTTON_LEFT         0x0020
#define BUTTON_UP           0x0040
#define BUTTON_DOWN         0x0080
#define BUTTON_R            0x0100
#define BUTTON_L            0x0200

#endif /* GUARD_GBA_BUTTONS_H */
