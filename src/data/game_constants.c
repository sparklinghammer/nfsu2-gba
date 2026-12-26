/* rom:0x756CE0..0x756D64 -- the strings and the small records that routines of the game
 * keep beside them, in the order of those routines. */
#include "global.h"
#include "fixed_math.h"

/* Where the map of the circuit is put (circuit_map.c). */
const struct Vec3 sMapPosition = { 0, 0, 200 };

const char sPercentText[] = "%";
const char sSpaceText[] = " ";
const char sPlaceholderText[] = "Placeholder";  /* front_end_menus.c: of a row without its text */
const char sSlashText[] = "/";                  /* profile_screens.c: "3/10" */
const char sDoubleSpaceText[] = "  ";
const char sKmText[] = "KM";                    /* player_stats.c */
const char sMilesText[] = "M";

/* The axis after each of x, y and z. Quat_FromMatrix (body_math.c) copies it and does not
 * read its copy. */
const s32 sQuatNextAxes[3] = { 1, 2, 0 };

const char sMessageSeparator[] = " ";           /* career_progress.c */
const char sMessageSeparator2[] = " ";          /* profile_flags.c */

/* Five scales in thousandths that a car's handling starts from: all whole (car_entity.c). */
const s32 sCarEntityScales[5] = { 1000, 1000, 1000, 1000, 1000 };

/* Where a glow stands on its entity (track_routines.c). */
const struct Vec3 sGlowPlace = { 120, -380, 0 };

/* As sCarEntityScales, for the player's car (player_car.c). */
const s32 sPlayerCarScales[5] = { 1000, 1000, 1000, 1000, 1000 };

/* How often out of 256 a car keeps to the road where a branch leaves it, by the career's
 * level (Car_FollowPath, track_walls.c). */
const s32 sBranchChances[3] = { 255, 192, 100 };
