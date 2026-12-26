/* rom:0x1F4104..0x1F51A4 -- the sprites of the race's display (race_pictures.s has their pictures),
 * as the animator shows them (animator.h): an animation is a run of parts. */
#include "global.h"
#include "animator.h"
#include "track_data.h"

/* Its place, its first picture, where its tiles go, its number, its shape and size, two
 * bytes whose reader is not known, its palette, and a last byte not known either. */
#define PART(x, y, picture, tile, item, kind, a, b, palette, c) \
    { x, y, picture, tile, { 0 }, item, kind, { 0, a, b }, palette, { c, 0 } }

/* x, y, first part, how many. */
const struct Animation sRaceSpriteAnimations[7] =
{
    { 0, 0, 0, 25 },
    { 0, 0, 25, 17 },
    { 0, 0, 42, 21 },
    { 0, 0, 63, 32 },
    { 0, 0, 95, 35 },
    { 0, 0, 130, 44 },
    { 0, 0, 174, 36 },
};

const struct AnimatorPart sRaceSpriteParts[210] =
{
    /* animation 0 */
    PART(176, 96, 26, 0x0, 0, 3, 0x38, 0x38, 0, 4),         /* the dial, MPH */
    PART(233, 122, 86, 0x40, 1, 9, 0x0A, 0x7C, 6, 1),       /* a gauge, 0 of 6 */
    PART(174, 103, 52, 0x44, 2, 3, 0x38, 0x0A, 5, 1),       /* the needle */
    PART(0, 8, 132, 0x84, 3, 2, 0x38, 0x38, 4, 1),          /* a panel: POS, LAP */
    PART(32, 8, 136, 0x94, 4, 2, 0xFC, 0x0A, 4, 1),         /* its figures */
    PART(176, 8, 137, 0xA4, 5, 2, 0x7C, 0x7C, 4, 0),        /* a panel: TIME, BEST */
    PART(208, 8, 141, 0xB4, 6, 2, 0x08, 0x7C, 4, 0),        /* its figures */
    PART(23, 9, 42, 0xC4, 7, 0, 0x38, 0x7C, 5, 2),          /* a small digit: 0 */
    PART(36, 9, 42, 0xC5, 8, 0, 0x7C, 0x7C, 5, 0),          /* a small digit: 0 */
    PART(208, 9, 42, 0xC6, 9, 0, 0x7C, 0x7C, 5, 4),         /* a small digit: 0 */
    PART(214, 9, 42, 0xC7, 10, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(224, 9, 42, 0xC8, 11, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(230, 9, 42, 0xC9, 12, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(208, 20, 42, 0xCA, 13, 0, 0x7C, 0x7C, 5, 4),       /* a small digit: 0 */
    PART(214, 20, 42, 0xCB, 14, 0, 0x7C, 0x7C, 5, 0),       /* a small digit: 0 */
    PART(224, 20, 42, 0xCC, 15, 0, 0x7C, 0x7C, 5, 0),       /* a small digit: 0 */
    PART(230, 20, 42, 0xCD, 16, 0, 0x7C, 0x7C, 5, 0),       /* a small digit: 0 */
    PART(23, 20, 42, 0xCE, 17, 0, 0x7C, 0x7C, 5, 2),        /* a small digit: 0 */
    PART(36, 20, 42, 0xCF, 18, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(195, 150, 42, 0xD0, 19, 0, 0x7C, 0x7C, 5, 3),      /* a small digit: 0 */
    PART(202, 150, 42, 0xD1, 20, 0, 0x7C, 0x7C, 5, 0),      /* a small digit: 0 */
    PART(209, 150, 42, 0xD2, 21, 0, 0x7C, 0x7C, 5, 0),      /* a small digit: 0 */
    PART(219, 128, 30, 0xD3, 22, 1, 0x7C, 0x7C, 6, 1),      /* a digit: 0 */
    PART(0, 32, 59, 0xD7, 23, 7, 0x38, 0x7C, 11, 0),        /* a car struck out */
    PART(88, 40, 61, 0xF7, 24, 7, 0x38, 0x38, 13, 0),       /* the wrong way */
    /* animation 1 */
    PART(176, 96, 26, 0x0, 0, 3, 0x38, 0x38, 0, 4),         /* the dial, MPH */
    PART(233, 122, 86, 0x40, 1, 9, 0x0A, 0x7C, 6, 1),       /* a gauge, 0 of 6 */
    PART(174, 103, 52, 0x44, 2, 3, 0x38, 0x0A, 5, 1),       /* the needle */
    PART(0, 8, 147, 0x84, 3, 2, 0x38, 0x38, 4, 1),          /* a panel: LAP, TIME */
    PART(32, 8, 151, 0x94, 4, 2, 0xFC, 0x0A, 4, 1),         /* its figures */
    PART(27, 20, 42, 0xA4, 5, 0, 0x7C, 0x7C, 5, 4),         /* a small digit: 0 */
    PART(33, 20, 42, 0xA5, 6, 0, 0x7C, 0x7C, 5, 0),         /* a small digit: 0 */
    PART(43, 20, 42, 0xA6, 7, 0, 0x7C, 0x7C, 5, 0),         /* a small digit: 0 */
    PART(49, 20, 42, 0xA7, 8, 0, 0x7C, 0x7C, 5, 0),         /* a small digit: 0 */
    PART(23, 9, 42, 0xA8, 9, 0, 0x7C, 0x7C, 5, 2),          /* a small digit: 0 */
    PART(36, 9, 42, 0xA9, 10, 0, 0x7C, 0x7C, 5, 0),         /* a small digit: 0 */
    PART(195, 150, 42, 0xAA, 11, 0, 0x7C, 0x7C, 5, 3),      /* a small digit: 0 */
    PART(202, 150, 42, 0xAB, 12, 0, 0x7C, 0x7C, 5, 0),      /* a small digit: 0 */
    PART(209, 150, 42, 0xAC, 13, 0, 0x7C, 0x7C, 5, 0),      /* a small digit: 0 */
    PART(219, 128, 30, 0xAD, 14, 1, 0x7C, 0x7C, 6, 1),      /* a digit: 0 */
    PART(88, 40, 61, 0xB1, 15, 7, 0x38, 0x38, 13, 0),       /* the wrong way */
    PART(0, 40, 59, 0xD1, 16, 7, 0x38, 0x7C, 11, 0),        /* a car struck out */
    /* animation 2 */
    PART(176, 96, 26, 0x0, 0, 3, 0x38, 0x38, 0, 4),         /* the dial, MPH */
    PART(233, 122, 86, 0x40, 1, 9, 0x0A, 0x7C, 6, 1),       /* a gauge, 0 of 6 */
    PART(174, 103, 52, 0x44, 2, 3, 0x38, 0x0A, 5, 1),       /* the needle */
    PART(0, 8, 142, 0x84, 3, 2, 0x38, 0x38, 4, 1),          /* a panel: LAP, TIME, BEST */
    PART(32, 8, 146, 0x94, 4, 2, 0xFC, 0x0A, 4, 1),         /* its figures */
    PART(27, 20, 42, 0xA4, 5, 0, 0x7C, 0x7C, 5, 4),         /* a small digit: 0 */
    PART(33, 20, 42, 0xA5, 6, 0, 0x7C, 0x7C, 5, 0),         /* a small digit: 0 */
    PART(43, 20, 42, 0xA6, 7, 0, 0x7C, 0x7C, 5, 0),         /* a small digit: 0 */
    PART(49, 20, 42, 0xA7, 8, 0, 0x7C, 0x7C, 5, 0),         /* a small digit: 0 */
    PART(27, 31, 42, 0xA8, 9, 0, 0x7C, 0x7C, 5, 4),         /* a small digit: 0 */
    PART(33, 31, 42, 0xA9, 10, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(43, 31, 42, 0xAA, 11, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(49, 31, 42, 0xAB, 12, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(23, 9, 42, 0xAC, 13, 0, 0x7C, 0x7C, 5, 2),         /* a small digit: 0 */
    PART(36, 9, 42, 0xAD, 14, 0, 0x7C, 0x7C, 5, 0),         /* a small digit: 0 */
    PART(195, 150, 42, 0xAE, 15, 0, 0x7C, 0x7C, 5, 3),      /* a small digit: 0 */
    PART(202, 150, 42, 0xAF, 16, 0, 0x7C, 0x7C, 5, 0),      /* a small digit: 0 */
    PART(209, 150, 42, 0xB0, 17, 0, 0x7C, 0x7C, 5, 0),      /* a small digit: 0 */
    PART(219, 128, 30, 0xB1, 18, 1, 0x7C, 0x7C, 6, 1),      /* a digit: 0 */
    PART(0, 40, 59, 0xB5, 19, 7, 0x38, 0x7C, 11, 0),        /* a car struck out */
    PART(88, 40, 61, 0xD5, 20, 7, 0x38, 0x38, 13, 0),       /* the wrong way */
    /* animation 3 */
    PART(176, 96, 26, 0x0, 0, 3, 0x38, 0x38, 0, 4),         /* the dial, MPH */
    PART(233, 122, 86, 0x40, 1, 9, 0x0A, 0x7C, 6, 1),       /* a gauge, 0 of 6 */
    PART(174, 103, 52, 0x44, 2, 3, 0x38, 0x0A, 5, 1),       /* the needle */
    PART(0, 8, 127, 0x84, 3, 2, 0x38, 0x38, 4, 1),          /* a panel: LAP, TIME, COMBO */
    PART(32, 8, 131, 0x94, 4, 2, 0xFC, 0x0A, 4, 1),         /* its figures */
    PART(80, 0, 83, 0xA4, 5, 5, 0xFC, 0x7C, 4, 3),          /* a panel without words: left */
    PART(112, 0, 84, 0xA8, 6, 5, 0x7C, 0x7C, 4, 0),         /* middle */
    PART(144, 0, 85, 0xAC, 7, 4, 0x38, 0x7C, 4, 0),         /* right */
    PART(96, 0, 42, 0xAE, 8, 0, 0x7C, 0x7C, 5, 6),          /* a small digit: 0 */
    PART(104, 0, 42, 0xAF, 9, 0, 0x7C, 0x7C, 5, 0),         /* a small digit: 0 */
    PART(112, 0, 42, 0xB0, 10, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(120, 0, 42, 0xB1, 11, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(128, 0, 42, 0xB2, 12, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(136, 0, 42, 0xB3, 13, 0, 0x38, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(23, 9, 42, 0xB4, 14, 0, 0x38, 0x7C, 5, 2),         /* a small digit: 0 */
    PART(36, 9, 42, 0xB5, 15, 0, 0x7C, 0x7C, 5, 0),         /* a small digit: 0 */
    PART(27, 20, 42, 0xB6, 16, 0, 0x7C, 0x7C, 5, 4),        /* a small digit: 0 */
    PART(33, 20, 42, 0xB7, 17, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(43, 20, 42, 0xB8, 18, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(49, 20, 42, 0xB9, 19, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(39, 31, 42, 0xBA, 20, 0, 0x7C, 0x7C, 5, 1),        /* a small digit: 0 */
    PART(196, 149, 42, 0xBB, 21, 0, 0x7C, 0x7C, 5, 3),      /* a small digit: 0 */
    PART(203, 149, 42, 0xBC, 22, 0, 0x7C, 0x7C, 5, 0),      /* a small digit: 0 */
    PART(210, 149, 42, 0xBD, 23, 0, 0x7C, 0x7C, 5, 0),      /* a small digit: 0 */
    PART(219, 128, 30, 0xBE, 24, 1, 0x7C, 0x7C, 6, 1),      /* a digit: 0 */
    PART(88, 16, 30, 0xC2, 25, 1, 0xFC, 0x7C, 6, 4),        /* a digit: 0 */
    PART(104, 16, 30, 0xC6, 26, 1, 0xFC, 0x7C, 6, 0),       /* a digit: 0 */
    PART(120, 16, 30, 0xCA, 27, 1, 0xFC, 0x7C, 6, 0),       /* a digit: 0 */
    PART(136, 16, 30, 0xCE, 28, 1, 0x38, 0x7C, 6, 0),       /* a digit: 0 */
    PART(88, 40, 61, 0xD2, 29, 7, 0x38, 0x38, 13, 0),       /* the wrong way */
    PART(0, 128, 64, 0xF2, 30, 7, 0x38, 0x7C, 12, 0),       /* the tyres, step 1 */
    PART(0, 40, 59, 0x112, 31, 7, 0x7C, 0x7C, 11, 0),       /* a car struck out */
    /* animation 4 */
    PART(0, 4, 93, 0x0, 0, 11, 0x38, 0x38, 7, 6),           /* a drag race's scale */
    PART(0, 68, 94, 0x20, 1, 10, 0xFC, 0x38, 7, 0),         /* a drag race's scale */
    PART(0, 100, 95, 0x28, 2, 2, 0xFC, 0x38, 7, 0),         /* a drag race's scale */
    PART(0, 132, 96, 0x38, 3, 2, 0xFC, 0x38, 7, 0),         /* a drag race's scale */
    PART(216, 100, 117, 0x48, 4, 10, 0x08, 0x7C, 7, 0),     /* a drag race's scale, moving */
    PART(216, 68, 116, 0x50, 5, 10, 0x38, 0x0A, 7, 0),      /* a drag race's scale, moving */
    PART(216, 132, 118, 0x58, 6, 1, 0x08, 0x7C, 7, 1),      /* a drag race's scale, moving */
    PART(216, 148, 119, 0x5C, 7, 4, 0x00, 0x38, 7, 1),      /* a drag race's scale, moving */
    PART(208, 8, 126, 0x5E, 8, 2, 0x38, 0x38, 4, 1),        /* its figures */
    PART(176, 8, 122, 0x6E, 9, 2, 0xFC, 0x0A, 4, 1),        /* a panel: POS, TIME, BEST */
    PART(214, 150, 154, 0x7E, 10, 0, 0x38, 0x7C, 7, 0),     /* an arrow */
    PART(207, 20, 42, 0x7F, 11, 0, 0x7C, 0x7C, 5, 4),       /* a small digit: 0 */
    PART(214, 20, 42, 0x80, 12, 0, 0x7C, 0x7C, 5, 0),       /* a small digit: 0 */
    PART(224, 20, 42, 0x81, 13, 0, 0x7C, 0x7C, 5, 0),       /* a small digit: 0 */
    PART(230, 20, 42, 0x82, 14, 0, 0x7C, 0x7C, 5, 0),       /* a small digit: 0 */
    PART(207, 31, 42, 0x83, 15, 0, 0x7C, 0x7C, 5, 4),       /* a small digit: 0 */
    PART(214, 31, 42, 0x84, 16, 0, 0x7C, 0x7C, 5, 0),       /* a small digit: 0 */
    PART(224, 31, 42, 0x85, 17, 0, 0x7C, 0x7C, 5, 0),       /* a small digit: 0 */
    PART(230, 31, 42, 0x86, 18, 0, 0x7C, 0x7C, 5, 0),       /* a small digit: 0 */
    PART(204, 9, 42, 0x87, 19, 0, 0x7C, 0x7C, 5, 2),        /* a small digit: 0 */
    PART(217, 9, 42, 0x88, 20, 0, 0x7C, 0x7C, 5, 0),        /* a small digit: 0 */
    PART(168, 144, 97, 0x89, 21, 1, 0x7C, 0x7C, 7, 0),      /* a drag race's speed: its left */
    PART(184, 144, 98, 0x8D, 22, 6, 0xFC, 0x7C, 7, 0),      /* a drag race's speed: MPH */
    PART(232, 128, 121, 0x95, 23, 9, 0xFC, 0x7C, 7, 3),     /* N2O */
    PART(174, 146, 42, 0x99, 24, 0, 0x7C, 0x7C, 5, 3),      /* a small digit: 0 */
    PART(180, 146, 42, 0x9A, 25, 0, 0x7C, 0x7C, 5, 0),      /* a small digit: 0 */
    PART(186, 146, 42, 0x9B, 26, 0, 0x7C, 0x7C, 5, 0),      /* a small digit: 0 */
    PART(8, 148, 102, 0x9C, 27, 4, 0x7C, 0x7C, 7, 1),       /* a drag race's digit: 0 */
    PART(26, 4, 114, 0x9E, 28, 5, 0x7C, 0x7C, 7, 1),        /* a frame */
    PART(232, 104, 86, 0xA2, 29, 9, 0x38, 0x7C, 6, 0),      /* a gauge, 0 of 6 */
    PART(176, 40, 59, 0xA6, 30, 7, 0x38, 0x7C, 11, 0),      /* a car struck out */
    PART(96, 40, 61, 0xC6, 31, 7, 0x38, 0x38, 13, 0),       /* the wrong way */
    PART(19, 128, 68, 0xE6, 32, 7, 0x38, 0x7C, 12, 0),      /* a lever and its gauge, step 1 */
    PART(153, 72, 62, 0x106, 33, 7, 0x7C, 0x7C, 11, 0),     /* the engine too hot */
    PART(96, 72, 74, 0x126, 34, 7, 0x7C, 0x7C, 11, 0),      /* the car wrecked */
    /* animation 5 */
    PART(170, 92, 26, 0x0, 0, 3, 0x38, 0x38, 0, 0),         /* the dial, MPH */
    PART(170, 123, 26, 0x40, 1, 3, 0xFC, 0x38, 0, 0),       /* the dial, MPH */
    PART(202, 123, 26, 0x80, 2, 3, 0xFC, 0x38, 0, 0),       /* the dial, MPH */
    PART(202, 92, 52, 0xC0, 3, 3, 0xFC, 0x38, 5, 0),        /* the needle */
    PART(170, 92, 52, 0x100, 4, 3, 0x38, 0x38, 5, 0),       /* the needle */
    PART(21, 4, 51, 0x140, 5, 0, 0x00, 0x38, 5, 0),         /* a small digit: 9 */
    PART(49, 4, 51, 0x141, 6, 0, 0x00, 0x38, 5, 0),         /* a small digit: 9 */
    PART(2, 4, 30, 0x142, 7, 1, 0x00, 0x38, 6, 0),          /* a digit: 0 */
    PART(12, 4, 30, 0x146, 8, 1, 0x00, 0x38, 6, 0),         /* a digit: 0 */
    PART(28, 4, 30, 0x14A, 9, 1, 0x00, 0x38, 6, 0),         /* a digit: 0 */
    PART(38, 4, 30, 0x14E, 10, 1, 0x38, 0x38, 6, 0),        /* a digit: 0 */
    PART(58, 14, 42, 0x152, 11, 0, 0x38, 0x38, 5, 0),       /* a small digit: 0 */
    PART(62, 14, 42, 0x153, 12, 0, 0x00, 0x38, 5, 0),       /* a small digit: 0 */
    PART(202, 130, 51, 0x154, 13, 0, 0x00, 0x38, 5, 0),     /* a small digit: 9 */
    PART(200, 138, 30, 0x155, 14, 1, 0x38, 0x38, 6, 0),     /* a digit: 0 */
    PART(210, 138, 30, 0x159, 15, 1, 0x38, 0x38, 6, 0),     /* a digit: 0 */
    PART(220, 138, 30, 0x15D, 16, 1, 0x00, 0x38, 6, 0),     /* a digit: 0 */
    PART(221, 115, 30, 0x161, 17, 1, 0x38, 0x38, 6, 0),     /* a digit: 0 */
    PART(16, 24, 51, 0x165, 18, 0, 0x38, 0x38, 5, 0),       /* a small digit: 9 */
    PART(10, 24, 30, 0x166, 19, 1, 0x38, 0x38, 6, 0),       /* a digit: 0 */
    PART(28, 32, 42, 0x16A, 20, 0, 0x38, 0x38, 5, 0),       /* a small digit: 0 */
    PART(100, 16, 30, 0x16B, 21, 1, 0x38, 0x38, 6, 0),      /* a digit: 0 */
    PART(112, 16, 30, 0x16F, 22, 1, 0x38, 0x38, 6, 0),      /* a digit: 0 */
    PART(124, 16, 30, 0x173, 23, 1, 0x38, 0x38, 6, 0),      /* a digit: 0 */
    PART(136, 16, 30, 0x177, 24, 1, 0x38, 0x38, 6, 0),      /* a digit: 0 */
    PART(258, 0, 51, 0x17B, 25, 0, 0x38, 0x38, 5, 0),       /* a small digit: 9 */
    PART(221, 11, 30, 0x17C, 26, 1, 0x38, 0x38, 6, 0),      /* a digit: 0 */
    PART(193, 4, 42, 0x180, 27, 0, 0x38, 0x38, 5, 0),       /* a small digit: 0 */
    PART(200, 4, 42, 0x181, 28, 0, 0x38, 0x38, 5, 0),       /* a small digit: 0 */
    PART(207, 4, 42, 0x182, 29, 0, 0x38, 0x38, 5, 0),       /* a small digit: 0 */
    PART(214, 4, 42, 0x183, 30, 0, 0x38, 0x38, 5, 0),       /* a small digit: 0 */
    PART(222, 4, 42, 0x184, 31, 0, 0x38, 0x38, 5, 0),       /* a small digit: 0 */
    PART(229, 4, 42, 0x185, 32, 0, 0x38, 0x38, 5, 0),       /* a small digit: 0 */
    PART(103, 4, 42, 0x186, 33, 0, 0x38, 0x10, 5, 0),       /* a small digit: 0 */
    PART(111, 4, 42, 0x187, 34, 0, 0x10, 0x10, 5, 0),       /* a small digit: 0 */
    PART(118, 4, 42, 0x188, 35, 0, 0x10, 0x10, 5, 0),       /* a small digit: 0 */
    PART(126, 4, 42, 0x189, 36, 0, 0x10, 0x10, 5, 0),       /* a small digit: 0 */
    PART(133, 4, 42, 0x18A, 37, 0, 0x10, 0x10, 5, 0),       /* a small digit: 0 */
    PART(140, 4, 42, 0x18B, 38, 0, 0x10, 0x10, 5, 0),       /* a small digit: 0 */
    PART(160, 24, 42, 0x18C, 39, 0, 0x10, 0x10, 5, 0),      /* a small digit: 0 */
    PART(88, 32, 61, 0x18D, 40, 7, 0x38, 0x38, 13, 0),      /* the wrong way */
    PART(24, 32, 59, 0x1AD, 41, 7, 0x38, 0x74, 11, 0),      /* a car struck out */
    PART(152, 32, 64, 0x1CD, 42, 7, 0x38, 0x38, 12, 0),     /* the tyres, step 1 */
    PART(152, 24, 75, 0x1ED, 43, 0, 0x38, 0xD0, 8, 0),      /* a green block */
    /* animation 6 */
    PART(174, 126, 51, 0x0, 0, 0, 0xFC, 0x38, 5, 0),        /* a small digit: 9 */
    PART(206, 126, 51, 0x1, 1, 0, 0x38, 0x38, 5, 0),        /* a small digit: 9 */
    PART(201, 119, 42, 0x2, 2, 0, 0x38, 0x38, 5, 0),        /* a small digit: 0 */
    PART(172, 119, 51, 0x3, 3, 0, 0x38, 0x38, 5, 0),        /* a small digit: 9 */
    PART(216, 8, 51, 0x4, 4, 0, 0x38, 0x38, 5, 0),          /* a small digit: 9 */
    PART(210, 4, 30, 0x5, 5, 1, 0x38, 0x38, 6, 0),          /* a digit: 0 */
    PART(229, 13, 42, 0x9, 6, 0, 0x38, 0x38, 5, 0),         /* a small digit: 0 */
    PART(208, 46, 51, 0xA, 7, 0, 0x38, 0x38, 5, 0),         /* a small digit: 9 */
    PART(191, 38, 30, 0xB, 8, 1, 0xFF, 0x38, 6, 0),         /* a digit: 0 */
    PART(201, 38, 30, 0xF, 9, 1, 0xFF, 0x38, 6, 0),         /* a digit: 0 */
    PART(211, 38, 30, 0x13, 10, 1, 0xFF, 0x38, 6, 0),       /* a digit: 0 */
    PART(24, 8, 51, 0x17, 11, 0, 0x38, 0x38, 5, 0),         /* a small digit: 9 */
    PART(24, 48, 52, 0x18, 12, 3, 0x38, 0x38, 5, 0),        /* the needle */
    PART(24, 16, 52, 0x58, 13, 3, 0x38, 0x38, 5, 0),        /* the needle */
    PART(32, 14, 51, 0x98, 14, 0, 0x38, 0x38, 5, 0),        /* a small digit: 9 */
    PART(8, 128, 51, 0x99, 15, 0, 0x38, 0x38, 5, 0),        /* a small digit: 9 */
    PART(8, 96, 51, 0x9A, 16, 0, 0x38, 0x38, 5, 0),         /* a small digit: 9 */
    PART(8, 80, 51, 0x9B, 17, 0, 0x38, 0x38, 5, 0),         /* a small digit: 9 */
    PART(8, 48, 51, 0x9C, 18, 0, 0x38, 0x38, 5, 0),         /* a small digit: 9 */
    PART(8, 16, 51, 0x9D, 19, 0, 0x38, 0x38, 5, 0),         /* a small digit: 9 */
    PART(8, 8, 51, 0x9E, 20, 0, 0x38, 0x38, 5, 0),          /* a small digit: 9 */
    PART(44, 9, 30, 0x9F, 21, 1, 0x38, 0x38, 6, 0),         /* a digit: 0 */
    PART(188, 20, 51, 0xA3, 22, 0, 0x38, 0x38, 5, 0),       /* a small digit: 9 */
    PART(212, 20, 51, 0xA4, 23, 0, 0x38, 0x38, 5, 0),       /* a small digit: 9 */
    PART(168, 20, 30, 0xA5, 24, 1, 0x38, 0x38, 6, 0),       /* a digit: 0 */
    PART(180, 20, 30, 0xA9, 25, 1, 0x38, 0x38, 6, 0),       /* a digit: 0 */
    PART(196, 20, 30, 0xAD, 26, 1, 0x38, 0x38, 6, 0),       /* a digit: 0 */
    PART(204, 20, 30, 0xB1, 27, 1, 0x38, 0x38, 6, 0),       /* a digit: 0 */
    PART(220, 32, 42, 0xB5, 28, 0, 0x38, 0x38, 5, 0),       /* a small digit: 0 */
    PART(224, 32, 42, 0xB6, 29, 0, 0x38, 0x38, 5, 0),       /* a small digit: 0 */
    PART(64, 8, 51, 0xB7, 30, 0, 0x38, 0x38, 5, 0),         /* a small digit: 9 */
    PART(96, 8, 51, 0xB8, 31, 0, 0x38, 0x38, 5, 0),         /* a small digit: 9 */
    PART(88, 32, 61, 0xB9, 32, 7, 0xB4, 0xB7, 13, 0),       /* the wrong way */
    PART(40, 96, 68, 0xD9, 33, 7, 0xFC, 0x38, 12, 0),       /* a lever and its gauge, step 1 */
    PART(40, 128, 62, 0xF9, 34, 7, 0xFC, 0x38, 11, 0),      /* the engine too hot */
    PART(88, 64, 74, 0x119, 35, 7, 0x38, 0x50, 11, 0),      /* the car wrecked */
};
