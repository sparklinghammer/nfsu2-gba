/* rom:0x78714C..0x78B4D8 and rom:0x745D44..0x755000 -- the game's texts: the names its
 * own sources gave them, the same texts in its four languages, and the opponents' names.
 * The lists are the game's texts and are not published: scripts/game_text.py reads them
 * from the cartridge, and scripts/build_modified.py takes them from files one can edit.
 *
 * The tables are not const here, though nothing writes to them and text_draw.c declares
 * them so: the compiler then puts them apart from the strings, where the cartridge has
 * them. It also puts the strings in the cartridge's order and stores once those that are
 * the same, which is why one file has all of them. */
#include "global.h"
#include "text_ids.h"

/* What Text_ResolveString gives for a language that is none of the four. */
const char *sStringsOther[TEXT_COUNT] =
{
#include "text_names.inc"
};

const char *sStringsEnglish[TEXT_COUNT] =
{
#include "english.inc"
};

const char *sStringsFrench[TEXT_COUNT] =
{
#include "french.inc"
};

const char *sStringsGerman[TEXT_COUNT] =
{
#include "german.inc"
};

const char *sStringsItalian[TEXT_COUNT] =
{
#include "italian.inc"
};

/* Text_ResolveString's answer in German, French and Italian for a text out of the list. */
char sMissingText[20] = "need translation";

/* The opponents in the results of a race outside the career (results_table.c), by car but
 * the player's. */
const char *sOpponentNames[12] =
{
#include "opponents.inc"
};

/* Read by nothing. */
const char *sUnusedLanguageError = "INVALID LANGUAGE";
