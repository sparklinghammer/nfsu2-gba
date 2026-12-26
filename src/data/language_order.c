/* rom:0x745D28..0x745D44 -- two small constants that stand before the texts. */
#include "global.h"
#include "fixed_math.h"

/* The language of each flag of the first screen, the upper two then the lower two
 * (language.c): English, Italian, French, German, by gLanguage's numbers. */
const s32 sLanguageOrder[4] = { 0, 2, 1, 3 };

/* Where the camera looks its sector up: 72 ahead of it (asm/camera_place_view.s). */
const struct Vec3 sCameraSearchAhead = { 0, 0, 72 };
