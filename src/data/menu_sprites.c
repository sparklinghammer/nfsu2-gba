/* rom:0x1E1FE0..0x1E25F8 -- the sprites over the menus (menu_pictures.s has their pictures),
 * as the animator shows them (animator.h): an animation is a run of parts. */
#include "global.h"
#include "animator.h"
#include "track_data.h"

/* Its place, its first picture, where its tiles go, its number, its shape and size, two
 * bytes whose reader is not known, its palette, and a last byte not known either. */
#define PART(x, y, picture, tile, item, kind, a, b, palette, c) \
    { x, y, picture, tile, { 0 }, item, kind, { 0, a, b }, palette, { c, 0 } }

/* x, y, first part, how many. */
const struct Animation sMenuSpriteAnimations[10] =
{
    { 0, 0, 0, 6 },
    { 0, 0, 6, 28 },
    { 0, 0, 34, 6 },
    { 0, 0, 40, 26 },
    { 0, 0, 66, 5 },
    { 0, 0, 71, 2 },
    { 0, 0, 73, 0 },
    { 0, 0, 73, 0 },
    { 0, 0, 73, 0 },
    { 0, 0, 73, 1 },
};

const struct AnimatorPart sMenuSpriteParts[74] =
{
    /* animation 0 */
    PART(8, 104, 57, 0x0, 0, 5, 0x10, 0x7C, 1, 2),          /* four lamps, 0 lit */
    PART(40, 104, 62, 0x4, 1, 4, 0x0C, 0x10, 1, 0),         /* two lamps, 0 lit */
    PART(8, 116, 57, 0x6, 2, 5, 0x10, 0x7C, 1, 2),          /* four lamps, 0 lit */
    PART(40, 116, 62, 0xA, 3, 4, 0x10, 0x10, 1, 0),         /* two lamps, 0 lit */
    PART(8, 128, 57, 0xC, 4, 5, 0x10, 0x7C, 1, 2),          /* four lamps, 0 lit */
    PART(40, 128, 62, 0x10, 5, 4, 0xFC, 0x10, 1, 0),        /* two lamps, 0 lit */
    /* animation 1 */
    PART(0, 0, 3, 0x0, 0, 7, 0x00, 0x90, 0, 0),             /* a background with lines for a list */
    PART(64, 0, 3, 0x4B0, 1, 7, 0x3C, 0xE0, 0, 0),          /* a background with lines for a list */
    PART(128, 0, 3, 0x960, 2, 2, 0x3C, 0xE0, 0, 0),         /* a background with lines for a list */
    PART(160, 0, 3, 0xE10, 3, 10, 0x3C, 0xE0, 0, 0),        /* a background with lines for a list */
    PART(176, 0, 3, 0x12C0, 4, 7, 0x3C, 0xE0, 0, 0),        /* a background with lines for a list */
    PART(48, 32, 3, 0x1770, 5, 0, 0x3C, 0xE0, 0, 0),        /* a background with lines for a list */
    PART(80, 32, 3, 0x1C20, 6, 0, 0x3C, 0xE0, 0, 0),        /* a background with lines for a list */
    PART(112, 32, 3, 0x20D0, 7, 0, 0x3C, 0xE0, 0, 0),       /* a background with lines for a list */
    PART(144, 32, 3, 0x2580, 8, 0, 0x3C, 0xE0, 0, 0),       /* a background with lines for a list */
    PART(176, 32, 3, 0x2A30, 9, 0, 0x3C, 0xE0, 0, 0),       /* a background with lines for a list */
    PART(0, 128, 3, 0x2EE0, 10, 7, 0x3C, 0xE0, 0, 0),       /* a background with lines for a list */
    PART(64, 128, 3, 0x3390, 11, 7, 0x64, 0x78, 0, 0),      /* a background with lines for a list */
    PART(128, 128, 3, 0x3840, 12, 7, 0x64, 0x78, 0, 0),     /* a background with lines for a list */
    PART(192, 128, 3, 0x3CF0, 13, 2, 0x64, 0x78, 0, 0),     /* a background with lines for a list */
    PART(224, 128, 3, 0x41A0, 14, 10, 0x64, 0x78, 0, 0),    /* a background with lines for a list */
    PART(88, 0, 37, 0x4650, 15, 7, 0x78, 0xA0, 0, 0),       /* its right */
    PART(88, 0, 37, 0x4670, 16, 7, 0xA0, 0xA0, 0, 0),       /* its right */
    PART(88, 0, 37, 0x4690, 17, 7, 0xA0, 0xA0, 0, 0),       /* its right */
    PART(88, 0, 37, 0x46B0, 18, 7, 0xA0, 0xA0, 0, 0),       /* its right */
    PART(88, 0, 37, 0x46D0, 19, 7, 0xA0, 0x10, 0, 0),       /* its right */
    PART(88, 0, 37, 0x46F0, 20, 7, 0xA0, 0xA0, 0, 0),       /* its right */
    PART(104, 0, 31, 0x4710, 21, 2, 0xA0, 0x0C, 4, 0),      /* a padlock */
    PART(0, 152, 4, 0x4720, 22, 0, 0x0C, 0x10, 0, 0),       /* a bar, 0 tenths full */
    PART(32, 152, 13, 0x4738, 23, 0, 0x10, 0x10, 0, 0),     /* a bar, 9 tenths full */
    PART(56, 152, 4, 0x4750, 24, 0, 0x10, 0x10, 0, 0),      /* a bar, 0 tenths full */
    PART(88, 152, 13, 0x4768, 25, 0, 0x10, 0x10, 0, 0),     /* a bar, 9 tenths full */
    PART(112, 152, 4, 0x4780, 26, 0, 0x10, 0x10, 0, 0),     /* a bar, 0 tenths full */
    PART(144, 152, 13, 0x4798, 27, 0, 0x10, 0x10, 0, 0),    /* a bar, 9 tenths full */
    /* animation 2 */
    PART(136, 32, 14, 0x0, 0, 0, 0xA0, 0xA0, 0, 0),         /* a bar, 10 tenths full */
    PART(104, 16, 14, 0x18, 1, 0, 0xA0, 0xA0, 0, 0),        /* a bar, 10 tenths full */
    PART(58, 33, 14, 0x30, 2, 0, 0xA0, 0xA0, 0, 0),         /* a bar, 10 tenths full */
    PART(69, 49, 14, 0x48, 3, 0, 0xA0, 0x10, 0, 0),         /* a bar, 10 tenths full */
    PART(114, 69, 14, 0x60, 4, 0, 0xA0, 0xA0, 0, 0),        /* a bar, 10 tenths full */
    PART(160, 64, 30, 0x78, 5, 0, 0xFC, 0x10, 1, 0),        /* a small frame */
    /* animation 3 */
    PART(118, 42, 57, 0x0, 0, 5, 0xFF, 0x7C, 1, 0),         /* four lamps, 0 lit */
    PART(150, 42, 57, 0x4, 1, 5, 0xFF, 0x7C, 1, 0),         /* four lamps, 0 lit */
    PART(182, 42, 62, 0x8, 2, 4, 0x7C, 0x7C, 1, 0),         /* two lamps, 0 lit */
    PART(118, 54, 57, 0xA, 3, 5, 0x7C, 0x7C, 1, 0),         /* four lamps, 0 lit */
    PART(150, 54, 57, 0xE, 4, 5, 0x7C, 0x7C, 1, 0),         /* four lamps, 0 lit */
    PART(182, 54, 62, 0x12, 5, 4, 0x7C, 0x7C, 1, 0),        /* two lamps, 0 lit */
    PART(118, 66, 57, 0x14, 6, 5, 0x7C, 0x7C, 1, 0),        /* four lamps, 0 lit */
    PART(150, 66, 57, 0x18, 7, 5, 0x7C, 0x7C, 1, 0),        /* four lamps, 0 lit */
    PART(182, 66, 62, 0x1C, 8, 4, 0x7C, 0x7C, 1, 0),        /* two lamps, 0 lit */
    PART(118, 78, 57, 0x1E, 9, 5, 0x7C, 0x7C, 1, 0),        /* four lamps, 0 lit */
    PART(150, 78, 57, 0x22, 10, 5, 0xFF, 0x7C, 1, 0),       /* four lamps, 0 lit */
    PART(182, 78, 62, 0x26, 11, 4, 0x7C, 0x7C, 1, 0),       /* two lamps, 0 lit */
    PART(118, 90, 57, 0x28, 12, 5, 0x7C, 0x7C, 1, 0),       /* four lamps, 0 lit */
    PART(150, 90, 57, 0x2C, 13, 5, 0x7C, 0x7C, 1, 0),       /* four lamps, 0 lit */
    PART(182, 90, 62, 0x30, 14, 4, 0x7C, 0x7C, 1, 0),       /* two lamps, 0 lit */
    PART(118, 102, 57, 0x32, 15, 5, 0x7C, 0x7C, 1, 0),      /* four lamps, 0 lit */
    PART(150, 102, 57, 0x36, 16, 5, 0xFF, 0x7C, 1, 0),      /* four lamps, 0 lit */
    PART(182, 102, 62, 0x3A, 17, 4, 0x7C, 0x7C, 1, 0),      /* two lamps, 0 lit */
    PART(118, 114, 57, 0x3C, 18, 5, 0x7C, 0x7C, 1, 0),      /* four lamps, 0 lit */
    PART(150, 114, 57, 0x40, 19, 5, 0x7C, 0x7C, 1, 0),      /* four lamps, 0 lit */
    PART(182, 114, 62, 0x44, 20, 4, 0x7C, 0x7C, 1, 0),      /* two lamps, 0 lit */
    PART(118, 126, 57, 0x46, 21, 5, 0x7C, 0x7C, 1, 0),      /* four lamps, 0 lit */
    PART(150, 126, 57, 0x4A, 22, 5, 0xFF, 0x7C, 1, 0),      /* four lamps, 0 lit */
    PART(182, 126, 62, 0x4E, 23, 4, 0xFF, 0x7C, 1, 0),      /* two lamps, 0 lit */
    PART(40, -8, 13, 0x50, 24, 0, 0x00, 0x90, 0, 0),        /* a bar, 9 tenths full */
    PART(8, -12, 13, 0x68, 25, 0, 0x64, 0x78, 0, 0),        /* a bar, 9 tenths full */
    /* animation 4 */
    PART(118, 38, 57, 0x0, 0, 5, 0xFF, 0x7C, 1, 0),         /* four lamps, 0 lit */
    PART(150, 38, 57, 0x4, 1, 5, 0xFF, 0x7C, 1, 0),         /* four lamps, 0 lit */
    PART(182, 38, 62, 0x8, 2, 4, 0x7C, 0x7C, 1, 0),         /* two lamps, 0 lit */
    PART(40, -8, 13, 0xA, 3, 0, 0x00, 0x90, 0, 0),          /* a bar, 9 tenths full */
    PART(8, -12, 13, 0x22, 4, 0, 0x64, 0x78, 0, 0),         /* a bar, 9 tenths full */
    /* animation 5 */
    PART(40, -8, 13, 0x0, 0, 0, 0x00, 0x90, 0, 0),          /* a bar, 9 tenths full */
    PART(8, -12, 13, 0x18, 1, 0, 0x64, 0x78, 0, 0),         /* a bar, 9 tenths full */
    /* animation 9 */
    PART(0, -16, 13, 0x0, 0, 0, 0xFF, 0xB4, 0, 0),          /* a bar, 9 tenths full */
};
