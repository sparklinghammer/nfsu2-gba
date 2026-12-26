/* rom:0x78D164..0x78D35C -- the eighteen fields of the race-event editor, a tool
 * of the developers that the cartridge still holds (setting_screens.c;
 * specs/NFSU2_TEXT_AND_EVENTS.md, sections 3 and 4). */
#include "global.h"
#include "screens.h"
#include "text_ids.h"

#define FIXED           FALSE           /* left and right leave it as it is */
#define CHANGEABLE      TRUE

/* A field shown as a number, and one shown as a text: the value's, counted from
 * the first. The ids have moved since: "Tuning" reads TEXT_YES and the next. */
#define NUMBER(name, minimum, maximum, changeable) \
    { name, 0, minimum, maximum, FALSE, 0, 0, changeable, 0 }
#define WORDS(name, maximum, firstWord, changeable) \
    { name, 0, 0, maximum, TRUE, 0, firstWord, changeable, 0 }

const struct EventField sEventFields[18] =
{
    WORDS("Tuning", 1, TEXT_YES, CHANGEABLE),
    NUMBER("Event Number", 0, 64, FIXED),
    NUMBER("Unlock Flag", 0, 64, FIXED),
    NUMBER("Reward Type", 0, 64, FIXED),
    WORDS("Event Type", 3, TEXT_CIRCUIT, FIXED),
    NUMBER("Race Type", 0, 1, FIXED),
    NUMBER("Track Number", 0, 64, FIXED),
    WORDS("Catchup AI Type", 1, TEXT_CATCHUP_OPTION1, CHANGEABLE),
    NUMBER("Time Estimate", 0, 100, FIXED),
    NUMBER("Opponent 1", 0, 3, FIXED),
    NUMBER("Opponent 2", 0, 3, FIXED),
    NUMBER("Opponent 3", 0, 3, FIXED),
    WORDS("Traffic", 2, TEXT_TRAFFIC_OPTION1, CHANGEABLE),
    NUMBER("Start pos", 0, 3, CHANGEABLE),
    WORDS("Difficulty", 2, TEXT_DIFFICULTY_OPTION1, CHANGEABLE),
    NUMBER("Drift Multi Easy", 1, 10, CHANGEABLE),
    NUMBER("Drift Multi Med", 1, 10, CHANGEABLE),
    NUMBER("Drift Multi Hard", 1, 10, CHANGEABLE),
};
