/* rom:0x78B618..0x78BE48 and rom:0x755000..0x756B74 -- the credits (credits.c): each
 * language's lines, numbered across the pages, and how many lines each page has, a zero
 * after the last. A line begins with its style. German is given the English.
 * The lists are not published, and the tables are not const: see texts.c. */
#include "global.h"

const char *sCreditsLinesEnglish[] =
{
#include "credits_english.inc"
};

const char *sCreditsLinesFrench[] =
{
#include "credits_french.inc"
};

/* The arm for language 3, which Credits_Run never asks for: an empty line, then the
 * Italian ones, one place late. */
const char *sCreditsLinesLanguage3[1] = { "" };

const char *sCreditsLinesItalian[] =
{
#include "credits_italian.inc"
};

u8 sCreditsPagesEnglish[64] =
{
#include "credits_english_pages.inc"
};

u8 sCreditsPagesFrench[64] =
{
#include "credits_french_pages.inc"
};

u8 sCreditsPagesItalian[64] =
{
#include "credits_italian_pages.inc"
};
