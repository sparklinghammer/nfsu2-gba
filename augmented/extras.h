/* The EXTRAS menu's switches (augmented build only; scripts/build_augmented.py). */
#ifndef GUARD_EXTRAS_H
#define GUARD_EXTRAS_H

#include "global.h"

/* A switch's place, four bits each, from 0 to 9; 0 is the cartridge's own behaviour, but
 * for the order that a new console starts with. The save keeps them in this order: add at
 * the end, take none away. */
#define EXTRA_RAIN          0           /* RAIN_OFF... */
#define EXTRA_SOUNDS        1           /* set, the new sounds */
#define EXTRA_DIFFICULTY    2           /* the default's, easy, hard */
#define EXTRA_TRAFFIC       3           /* set, eight vehicles, and one kind more */
#define EXTRA_MAP           4           /* set, the streets in a corner of the race */
#define EXTRA_ECHO          5           /* set, the echo under a roof */
#define EXTRA_SURVIVAL      6           /* set, a custom circuit is a survival race */
#define EXTRA_GRADE         7           /* set, stars in the garage for a car's grade */
#define EXTRA_PROPS         8           /* set, lamps and other things by the streets */
#define EXTRA_BYTES         5           /* what the save has room for */

#define CUSTOM_DRIVE_SCALE  0x70        /* the opponents of a custom race, CustomRace_Run's */
#define CUSTOM_PART_LEVEL   (-1)        /* they have the player's parts */

#define SCREEN_UNDERGROUND  SCREEN_RACE_PAUSE   /* opens the mode (underground.c): the race's
                                                   pause has a state of its own */

#define SETTING_TUNING      0           /* in gSettings, 0 = the makers' editor is in use */

#define RAIN_OFF            0
#define RAIN_LIGHT          1
#define RAIN_HEAVY          2
#define RAIN_RANDOM         3           /* dry, heavy or light, drawn for each race */

/* The augmented build's memory: the eight bytes that the game takes after its context
 * (Main_Start asks for 0x790, struct Context has 0x788) and never uses. */
struct Extras
{
    u8 switches[EXTRA_BYTES];           /* two a byte, the even place in the low bits */
    u8 changed;                         /* set, the menu has something to save */
    u8 testedSound;                     /* SFX TEST's */
    u8 sure;                            /* set, UNLOCK ALL says YES */
};

#define EXTRAS              ((struct Extras *)(gContext + 1))
#define EXTRA(place)        ((EXTRAS->switches[(place) >> 1] >> (((place) & 1) * 4)) & 15)

#endif /* GUARD_EXTRAS_H */
