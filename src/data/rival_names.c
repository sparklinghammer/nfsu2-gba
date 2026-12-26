/* rom:0x78BF00..0x78BFA0 and rom:0x756B84..0x756CE0 -- the names of the career's rivals.
 * The lists are not published, and the tables are not const: see texts.c. */
#include "global.h"

/* The rivals of the race drawn (drawKind), by the number drawn. */
const char *sRivalNamesKind0[20] =
{
#include "rivals_0.inc"
};

const char *sRivalNamesKind1[20] =
{
#include "rivals_1.inc"
};
