/* The underground mode brought back (augmented build only; scripts/build_augmented.py). */
#ifndef GUARD_UNDERGROUND_H
#define GUARD_UNDERGROUND_H

#include "extras.h"
#include "save.h"

/* ---- underground_texts.c: the texts that the cartridge has lost, written anew */

enum
{
    UG_INTRO,                           /* how the mode goes, before a new game */
    UG_ACCEPTED,                        /* a rival takes the race: UG_ANSWERS of them */
    UG_ACCEPTED_2,
    UG_ACCEPTED_3,
    UG_TOO_FAR,                         /* one who does not race the player: two of them */
    UG_BEATEN,
    UG_DARE,                            /* a rival's own challenge */
    UG_FOUR_LISTS,                      /* the first list won */
    UG_GAME_OVER,                       /* six losses in the last place */
    UG_FREE_RACE,                       /* no points left for a fee */
    UG_CHALLENGES_YOU,                  /* labels, from here */
    UG_WON,
    UG_LOST,
    UG_PLACE,
    UG_LAST_LOSSES,
    UG_NOT_KEPT,                        /* the save chip is too small for the mode */
    UG_TEXTS
};

#define UG_ANSWERS          3

extern const char *const sUndergroundTexts[UG_TEXTS][4];        /* by gLanguage */

#define UG_TEXT(text)       (sUndergroundTexts[text][gLanguage])

/* ---- underground.c */

#define KEPT_HALFWORDS      231         /* what underground.c's Career_Go goes over */

/* The mode's memory, after the EXTRAS switches: Main_Start asks for room for it. */
struct Underground
{
    u8 open;                            /* set, from the entry to the way out */
    u8 atGarage;                        /* set, the career's values are back for the garage */
    u8 smallChip;                       /* set, the save chip has no room for the mode */
    u8 slot;                            /* the half of the room that holds the last game kept */
    u16 sequence;                       /* and its number */
    u16 kept[KEPT_HALFWORDS];           /* the career's values, or the mode's at the garage */
};

#define UNDERGROUND         ((struct Underground *)(EXTRAS + 1))

/* The race's values are the mode's own: the career's are put away. */
#define IN_UNDERGROUND      (UNDERGROUND->open && !UNDERGROUND->atGarage)

#define PLAYER_NAME         ((char *)gContext->underground)     /* nine letters, kept with it */

#endif /* GUARD_UNDERGROUND_H */
