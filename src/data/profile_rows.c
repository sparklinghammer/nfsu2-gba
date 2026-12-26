/* rom:0x78D94C..0x78D9CC -- two screens of the profile: EDIT LICENSE's rows, and
 * which lines of HIGH SCORES' long page each section takes (high_scores.c). */
#include "global.h"
#include "text_ids.h"

const u32 sEditLicenseRows[3] =
{
    TEXT_EDIT_NAME,
    TEXT_EDIT_AGE,
    TEXT_EDIT_HOMETOWN,
};

/* Each section's first line and its last; its heading is on the line before. */
const s32 sHighScoreSections[8][2] =
{
    { 1, 4 },                   /* the mini-games' records */
    { 7, 10 },                  /* the drag tracks' times */
    { 13, 24 },                 /* the other tracks' times and drift scores */
    { 27, 41 },                 /* the career's drags */
    { 44, 58 },                 /* its drifts */
    { 61, 75 },                 /* its circuits of level 1 */
    { 78, 97 },                 /* of level 2 */
    { 100, 114 },               /* of level 3 */
};

/* Nothing holds its address. */
const u8 sUnusedRamp[52] =
{
    0, 1, 2, 3, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4,
    4, 4, 4, 4, 4, 4, 3, 2, 1, 0,
};
