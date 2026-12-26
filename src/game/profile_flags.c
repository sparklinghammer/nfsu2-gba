/* rom:0x12B6EC..0x12BF64 -- two sets of flags kept in the context, and a
 * new profile.
 *
 * The cars the player owns are one word at context + 0x1F4, a bit a car:
 * Car_GetLockState answers "owned" from it (read_mesh_namers.LOCK_STATE_ROUTINE).
 *
 * The profile's unpacked settings are 38 bytes at context + 0x20E, one byte
 * a field, each bit a flag: Save_Parse unpacks them from five words of the
 * save (Profile_UnpackNibbles), and the routines here clear, set and test
 * them (specs/NFSU2_SAVE_FORMAT.md; decode_save.NIBBLE_CLEAR, NIBBLE_SET,
 * NIBBLE_GET).
 *
 * Between them sit three functions that do nothing, stubs the build left
 * in, and after them three small routines: the level to buy, the step a
 * value falls in, and the cars that take no body kit. The file ends with
 * Profile_Reset, which clears both sets among the rest. */
#include "global.h"
#include "sound.h"
#include "message_box.h"
#include "career.h"
#include "memory.h"
#include "save.h"
#include "text.h"
#include "cars.h"
#include "hud.h"
#include "race.h"
#include "race_data.h"
#include "screens.h"
#include "text_ids.h"

/* What Career_TranslateMode leaves for the race and the results. */

extern const char sMessageSeparator2[];         /* what separates the two parts of a message */
/* String ids for the events of each mode: a halfword, then a pair an event.
 * A row is 82 bytes. The compiler rounds every structure up to 4 bytes, so
 * the row is packed, and aligned on 2 so that its fields are still read as
 * halfwords and not byte by byte. */
struct EventText
{
    u16 name;
    u16 track;
};

#define MESSAGE(text)   SHOW((u32)(text), MESSAGE_NO_LINE)

/* rom:0x12B6EC -- the whole set. */
u32 Car_GetOwned(void)
{
    return gContext->ownedCars;
}

/* rom:0x12B700 -- how many cars the player owns. */
s32 Car_CountOwned(void)
{
    s32 count = 0;
    s32 car = 0;
    u32 owned = gContext->ownedCars;

    for (; car < CAR_COUNT; car++)
    {
        if (owned >> car & 1)
            count++;
    }
    return count;
}

/* rom:0x12B734 -- locked until the career reaches the car's gate, then
 * available, then owned. */
u32 Car_GetLockState(u8 car)
{
    if (!Car_TestLadderLock(sCarMenuNames[car].ladderGate))
        return CAR_LOCKED;
    if (Car_TestOwned(car))
        return CAR_OWNED;
    return CAR_AVAILABLE;
}

/* rom:0x12B76C -- the player owns nothing. */
void Car_ClearOwned(void)
{
    gContext->ownedCars = 0;
}

/* rom:0x12B780 -- every field to zero. */
void Profile_ClearNibbles(void)
{
    int i;

    for (i = 0; i < PROFILE_NIBBLE_COUNT; i++)
        gContext->profileNibbles[i] = 0;
}

/* rom:0x12B7A8 -- an empty function. */
void Profile_UnusedEmpty1(void)
{
}

/* rom:0x12B7AC -- the player now owns this car. */
void Car_SetOwned(u8 car)
{
    gContext->ownedCars |= 1 << car;
}

/* rom:0x12B7CC -- set one flag of one field. */
void Profile_SetNibble(u8 field, u8 bit)
{
    gContext->profileNibbles[field] |= 1 << bit;
}

/* rom:0x12B7F4 -- an empty function. */
void Profile_UnusedEmpty2(void)
{
}

/* rom:0x12B7F8 -- whether the player owns this car: 1 or 0. */
bool32 Car_TestOwned(u8 car)
{
    if (gContext->ownedCars >> car & 1)
        return TRUE;
    return FALSE;
}

/* rom:0x12B820 -- whether one flag of one field is set: 1 or 0. */
bool32 Profile_GetNibble(u8 field, u8 bit)
{
    if ((u32)gContext->profileNibbles[field] >> bit & 1)
        return TRUE;
    return FALSE;
}

/* rom:0x12B850 -- always 0. */
bool32 Profile_UnusedZero(void)
{
    return FALSE;
}

/* rom:0x12B854 -- its third argument, as a byte. */
u8 Package_GetLevelToBuy(u8 unused1, u16 unused2, u8 value)
{
    return value;
}

/* rom:0x12B85C -- walk one row of the step table, taking each step off
 * the value: the 1-based step the value falls in, or 0 past the fourth
 * (and for a value of 0). */
s32 Steps_FindStep(u16 row, u8 value)
{
    s32 i;
    const u8 *step;

    if (value == 0)
        return 0;
    for (i = 0, step = sPartLevelSteps[row]; i < 4; step++, i++)
    {
        if (value < *step + 1)
            return i + 1;
        value -= *step;
    }
    return 0;
}

/* rom:0x12B89C -- whether an id is 4, 9 or 13. */
bool32 Car_HasNoBodyKit(u16 id)
{
    if (id == 4 || id == 9 || id == 13)
        return TRUE;
    return FALSE;
}

/* rom:0x12B8B4 -- set a career event up as a race. The event is found from the career's
 * mode and the event's index in it; its record gives the direction, laps, opponents and
 * traffic; and the career's mode becomes a race mode: a drag, a drift, and for the
 * circuit's three levels a circuit, a time trial or a lap knock-out by the event's
 * type. */
void Career_TranslateMode(void)
{
    gCareerMode = gContext->gameMode;
    gEventIndex = gContext->eventIndex;
    gEventNumber = gEventIndex + sModeEvents[gCareerMode][MODE_FIRST_EVENT];
    gContext->raceDirection = sEventRecords[gEventNumber][EVENT_DIRECTION];
    gDifficulty = 1;
    gContext->raceOpponents = sEventRecords[gEventNumber][EVENT_OPPONENTS];
    gContext->raceLaps = sEventRecords[gEventNumber][EVENT_LAPS];
    gContext->raceTraffic = sEventRecords[gEventNumber][EVENT_TRAFFIC];
    gDriveScale = sEventRecords[gEventNumber][EVENT_DRIVE_SCALE] + 0x10;
    gForcedPartLevel = sEventRecords[gEventNumber][EVENT_PART_LEVEL];
    gCatchUpOption = 0;
    switch (gCareerMode)
    {
    case CAREER_DRAG:
        gContext->gameMode = MODE_DRAG;
        break;
    case CAREER_DRIFT:
        gContext->gameMode = MODE_DRIFT;
        break;
    case CAREER_LEVEL_1:
    case CAREER_LEVEL_2:
    case CAREER_LEVEL_3:
        switch (sEventRecords[gEventNumber][EVENT_TYPE])
        {
        case EVENT_TYPE_TIME_TRIAL:
            gContext->gameMode = MODE_TIME_TRIAL;
            break;
        case EVENT_TYPE_CIRCUIT:
            gContext->gameMode = MODE_CIRCUIT;
            break;
        case EVENT_TYPE_LAP_KO:
            gContext->gameMode = MODE_LAP_KNOCKOUT;
            break;
        }
        break;
    }
}

/* rom:0x12BA34 -- after a career race: say whether it was won, and when
 * the event was the next one to do and was won, pay it, count it, announce
 * a finished mode and the event it unlocks, and save. The win is added to the
 * statistics after the save, which therefore lacks it until the next one. An
 * event already done counts neither a win nor a loss. Compared with mGBA
 * (scripts/career_model.py, scripts/save_model.py). */
void Career_RecordResults(void)
{
    char text[100];

    if (Career_TestWin())
    {
        MESSAGE(TEXT_EVENT_WON);
        gContext->raceWon = TRUE;
    }
    else
    {
        MESSAGE(TEXT_EVENT_FAILED);
        gContext->raceWon = FALSE;
    }
    if (gEventIndex == gContext->eventsDone[gCareerMode])
    {
        if (Career_TestWin())
        {
            gContext->points += sModeWinPoints[gCareerMode];
            gContext->eventsDone[gCareerMode]++;
            if (Career_TestModeDone(gCareerMode))
            {
                text[0] = 0;
                strcat(text, Text_ResolveString(gLanguage, TEXT_COMPLETED));
                strcat(text, sMessageSeparator2);
                if (gCareerMode == CAREER_DRAG)
                    strcat(text, Text_ResolveString(gLanguage, TEXT_DRAG_EVENTS));
                else if (gCareerMode == CAREER_DRIFT)
                    strcat(text, Text_ResolveString(gLanguage, TEXT_DRIFT_EVENTS));
                else if (gCareerMode == CAREER_LEVEL_1)
                    strcat(text, Text_ResolveString(gLanguage, TEXT_CIRCUIT_LEVEL1));
                else if (gCareerMode == CAREER_LEVEL_2)
                    strcat(text, Text_ResolveString(gLanguage, TEXT_CIRCUIT_LEVEL2));
                else if (gCareerMode == CAREER_LEVEL_3)
                    strcat(text, Text_ResolveString(gLanguage, TEXT_CIRCUIT_LEVEL3));
                MESSAGE(text);
            }
            Career_AdvanceProgressA();
            Career_AdvanceProgressB();
            Event_GiveFlagRewards(gEventNumber);
            gContext->unlockedMode = 0xFF;
            gContext->unlockedEvent = -1;
            /* the fifth mode opens when the third or the fourth is finished */
            if (gContext->eventsDone[4] == 0xFF
                && (gContext->eventsDone[2] == sModeEvents[2][MODE_EVENT_COUNT]
                    || gContext->eventsDone[3] == sModeEvents[3][MODE_EVENT_COUNT]))
            {
                gContext->eventsDone[4] = 0;
                gContext->unlockedMode = 4;
                gContext->unlockedEvent = 0;
                text[0] = 0;
                strcat(text, Text_ResolveString(gLanguage, TEXT_UNLOCKED));
                strcat(text, sMessageSeparator2);
                strcat(text, Text_ResolveString(gLanguage, sCareerEventLists[4].tracks[0].name));
                MESSAGE(text);
            }
            if (gContext->eventsDone[gCareerMode] < sModeEvents[gCareerMode][MODE_EVENT_COUNT])
            {
                gContext->unlockedMode = gCareerMode;
                gContext->unlockedEvent = gEventIndex + 1;
                text[0] = 0;
                strcat(text, Text_ResolveString(gLanguage, TEXT_UNLOCKED));
                strcat(text, sMessageSeparator2);
                strcat(text, Text_ResolveString(
                    gLanguage, sCareerEventLists[gCareerMode].tracks[gEventIndex + 1].name));
                MESSAGE(text);
            }
            if (gContext->careerDone == 0)
            {
                if (Career_TestAllModesDone())
                {
                    gContext->careerDone = 1;
                    Save_Write();
                    MESSAGE(TEXT_UCHALLENGE_COMPLETE);
                }
                else
                {
                    Save_Write();
                }
            }
            gContext->stats[STAT_WINS]++;
        }
        else
        {
            gContext->stats[STAT_LOSSES]++;
        }
    }
}

extern u8 gUnusedProfileBytes[8];

/* rom:0x12BD50 -- a new profile: nothing finished, nothing owned, the
 * first car, the default volumes, and the records to beat copied from the
 * cartridge. */
void Profile_Reset(void)
{
    s32 i;

    Career_ResetProgress();
    Career_ClearEvents();
    gCurrentCar = FIRST_CAR;
    gContext->savedCurrentCar = FIRST_CAR;
    gContext->points = 10;
    Car_ClearOwned();
    Profile_ClearNibbles();
    Memory_Fill(gCarProfiles, 0, CAR_COUNT * sizeof(struct CarProfile), BY_BYTES);
    for (i = 0; i < CAR_COUNT; i++)
        gCarProfiles[i].partLevels[LOOK_PAINT] = sNewProfileCarBytes[i];
    gMusicVolume = DEFAULT_MUSIC;
    gEffectsVolume = DEFAULT_EFFECTS;
    gHudShown = 1;
    gCameraOption = 0;
    gContext->actionCam = 1;
    gContext->transmission = 0;
    gRaceControls = gContext->transmission;
    gCarTransmissions[gPlayerIndex] = gRaceControls;
    if (gLanguage == LANGUAGE_ENGLISH)
        gMetricUnits = 0;
    else
        gMetricUnits = 1;
    for (i = 0; i < 8; i++)
    {
        gProfileName[i] = 0;
        gUnusedProfileBytes[i] = 0;
    }
    gContext->keyboardMode = 0;
    gContext->age = 21;
    gContext->stats[STAT_DISTANCE] = 0;
    gContext->stats[STAT_FASTEST] = 0;
    gContext->stats[STAT_COLLISIONS] = 0;
    gContext->stats[STAT_NITROUS] = 0;
    gContext->stats[STAT_RUBBER] = 0;
    gContext->stats[STAT_WINS] = 0;
    gContext->stats[STAT_LOSSES] = 0;
    gContext->stats[STAT_UNKNOWN_7] = 0;
    gContext->stats[STAT_BEST_JUMP] = 0;
    gContext->stats[STAT_RIDE_STYLE] = 0;
    gContext->engineTuningBest = 0;
    gContext->nitrousTuningBest = 0;
    gContext->menu.dynoRun.best = 0;
    gContext->pressureTuningBest = 0;
    gContext->careerStarted = 0;
    for (i = 0; i < 12; i++)
        gRecords[RECORDS_FIRST + i] = sNewRecordsFirst[i];
    for (i = 0; i < 16; i++)
        gRecords[RECORDS_SECOND + i] = sNewRecordsNext[i];
    for (i = 0; i < EVENT_COUNT; i++)
        gRecords[RECORDS_EVENTS + i] = sNewRecordsByEvent[i];
}
