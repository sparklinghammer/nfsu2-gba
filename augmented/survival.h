/* The survival race (augmented build only; scripts/build_augmented.py). */
#ifndef GUARD_SURVIVAL_H
#define GUARD_SURVIVAL_H

#include "underground.h"

/* The race's memory, after the underground mode's: Main_Start's room (features.json) has 28
 * bytes left there. */
struct Survival
{
    s16 wait;                           /* until the next throw, as Thrower_Run's timer */
    s8 laps;                            /* the player's laps left, as last seen */
    u8 unused;
    u16 thrown;                         /* since the start: objects thrown, */
    u16 refused;                        /* throws given up as no entity was free, */
    u16 hits;                           /* and objects that reached the player */
};

#define SURVIVAL            ((struct Survival *)(UNDERGROUND + 1))

#endif /* GUARD_SURVIVAL_H */
