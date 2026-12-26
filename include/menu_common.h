/* What the front end's menus share: the sounds they play, the screen
 * fade's two directions and the chosen row's blinking colour. */
#ifndef GUARD_MENU_COMMON_H
#define GUARD_MENU_COMMON_H

/* The sound events a menu plays (Sound_PlayEvent). */
#define SOUND_MOVE          13          /* the cursor moved */
#define SOUND_ACCEPT        14          /* a row chosen */
#define SOUND_BACK          15          /* back to the screen before */
#define SOUND_CANCEL        15          /* the same sound, for a choice cancelled */

/* The values put in gScreenFade, the screen fade's counter, to start a
 * fade in (16) or a fade out (-16). */
#define FADE_IN             16
#define FADE_OUT            (-16)

/* A text's colour (Text_DrawStyled's last argument): where its eight shades
 * start in the menus' palette (sPaletteBanks, 2 and 5). */
#define COLOUR_WHITE        0
#define COLOUR_GOLD         8
#define COLOUR_GREEN        16
#define COLOUR_RED          24
#define COLOUR_GREY         48

/* A menu's rows: the chosen one lit, the others plain. */
#define COLOUR_LIT          COLOUR_WHITE
#define COLOUR_ROW          COLOUR_GOLD

/* The chosen row blinks: lit for five of every eight steps of eight
 * frames (gFrameCount), plain for the other three. Every menu tests it
 * the same way; the file using it declares gFrameCount. */
#define MENU_BLINK_LIT()    (((gFrameCount >> 3) & 7) > 2)

#endif /* GUARD_MENU_COMMON_H */
