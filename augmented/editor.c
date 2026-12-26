/* The makers' event editor, TUNING MENU, made to start the race that its fields describe
 * (augmented build only; scripts/build_augmented.py).
 *
 * The cartridge keeps the editor's screen (EventEditor_Run, setting_screens.c) with its
 * eighteen fields, whose values are gSettings' words, but only three of them do something
 * (Tuning, Traffic, Difficulty) and no race starts from there. This one takes its place,
 * with the same look, the same names and the same buttons, and START runs the race.
 *
 * An event's values fill the fields. Tuning is the makers' switch: OFF, the fields are the
 * event's, as the career runs it; ON, they are the player's. Changing one puts it ON, and
 * putting it OFF gives the event's back. ON, a drift's multiplier no longer falls: that is
 * the cartridge's own use of the word (drift_score.c).
 *
 * The race is one outside the career: it records no event, pays and opens nothing. It counts
 * in the player's statistics and best laps as a custom race does. Only the race started here
 * obeys the fields; it is known by the screen it was started from (editor.h). The settings that
 * it shares with the custom races are given to it in races.c. */
#include "global.h"
#include "career.h"
#include "front_end.h"
#include "game_state.h"
#include "hud.h"
#include "link_exchange.h"
#include "menu_common.h"
#include "race.h"
#include "race_data.h"
#include "race_messages.h"
#include "screens.h"
#include "sound.h"
#include "text.h"
#include "text_ids.h"
#include "track.h"
#include "world.h"
#include "extras.h"
#include "editor.h"

/* FIELD_TYPE's values, in the order of the race menu's names (sRaceModeRows). */
enum
{
    KIND_CIRCUIT,
    KIND_DRAG,
    KIND_DRIFT,
    KIND_LAP_KNOCKOUT,
    KIND_TIME_TRIAL,
    KIND_COUNT
};

static const u8 sTypeModes[KIND_COUNT] =
{
    MODE_CIRCUIT, MODE_DRAG, MODE_DRIFT, MODE_LAP_KNOCKOUT, MODE_TIME_TRIAL,
};

/* START's hint: English, French, Italian, German (gLanguage). */
static const char *const sStartHints[] =
{
    "START: RACE", "START: COURSE", "START: GARA", "START: RENNEN"
};

#define MODE                sTypeModes[FIELD(FIELD_TYPE)]
#define TRACKS              sTrackMenus[MODE]
#define IS_TUNED            (FIELD(FIELD_TUNING) == 0)

#define OPPONENT_USUAL      2
#define DIFFICULTY_USUAL    1           /* the career's, and the custom race's */
#define DRIFT_LAP_TIME      90
#define TIME_STEP           5
#define TIME_MOST           900         /* the clock has two digits for the minutes */
#define EVENT_LEAP          10          /* L and R's */
#define DRIFT_MOST          10
#define POINTS_MOST         9999        /* a slide's points are banked past it */
#define LAPS_MOST           4           /* the custom race's: past ten minutes a race is stopped */
#define GRID_PLACES         4
#define CARS                4

#define EDITOR_ROWS         9           /* as the makers', EventEditor_Draw */
#define FIELD_X             106         /* the makers' is 130: the events' names need room */
#define FIELD_Y             28
#define FIELD_HEIGHT        12
#define COLOUR_FIXED        COLOUR_GOLD
#define COLOUR_CHANGEABLE   COLOUR_GREEN
#define RIGHT_EDGE          234
#define HINT_X              10
#define HINT_Y              146

/* The screens under the editor: the main menu, then EXTRAS. */
#define EDITOR_DEPTH        2

#define FRAMES_TO_HUNDREDTHS(frames) ((frames) * 100 / 60)

extern const struct TextStyle sSmallStyle;

s32 Car_SetUpEntity(struct World *world, struct Entity *entity);

/* ---- the fields */

/* The career's mode that an event belongs to, and its place in it. */
static s32 Event_GetMode(s32 event)
{
    s32 mode = 0;

    while (event >= sModeEvents[mode][MODE_FIRST_EVENT] + sModeEvents[mode][MODE_EVENT_COUNT])
        mode++;
    return mode;
}

static const struct TrackMenuEntry *Event_GetEntry(s32 event)
{
    s32 mode = Event_GetMode(event);

    return &sCareerEventLists[mode].tracks[event - sModeEvents[mode][MODE_FIRST_EVENT]];
}

static s32 Event_GetType(void)
{
    switch (EVENT[EVENT_TYPE])
    {
    case EVENT_TYPE_DRAG:
        return KIND_DRAG;
    case EVENT_TYPE_DRIFT:
        return KIND_DRIFT;
    case EVENT_TYPE_LAP_KO:
        return KIND_LAP_KNOCKOUT;
    case EVENT_TYPE_TIME_TRIAL:
        return KIND_TIME_TRIAL;
    }
    return KIND_CIRCUIT;
}

static bool32 Type_HasOpponents(void)
{
    return FIELD(FIELD_TYPE) != KIND_DRIFT && FIELD(FIELD_TYPE) != KIND_TIME_TRIAL;
}

static bool32 Type_HasLimit(void)
{
    return !Type_HasOpponents();
}

/* The laps: the editor has no field for them, so they are the event's. A drag has one, a
 * lap knock-out as many as opponents, and an event made into another type four at most: a
 * drift has up to eight, and a circuit is stopped after ten minutes (Hud_SetTimeSpent). */
static s32 Race_CountLaps(s32 opponents)
{
    if (FIELD(FIELD_TYPE) == KIND_DRAG)
        return 1;
    if (FIELD(FIELD_TYPE) == KIND_LAP_KNOCKOUT)
        return opponents;
    if (EVENT[EVENT_LAPS] > LAPS_MOST && Event_GetType() != FIELD(FIELD_TYPE))
        return LAPS_MOST;
    return EVENT[EVENT_LAPS];
}

static s32 Race_CountOpponents(void)
{
    s32 count = 0;
    s32 i;

    for (i = FIELD_OPPONENT_1; i <= FIELD_OPPONENT_3; i++)
        if (FIELD(i) != 0)
            count++;
    return count;
}

static s32 Race_GetRecord(void)
{
    return TRACKS.tracks[FIELD(FIELD_TRACK)].track + FIELD(FIELD_WAY);
}

/* ---- the starting line: the four cars are side by side */

/* How far to the right of the track's middle a placement is, whatever the way it looks: the
 * lines are all along x or z. */
static s32 Placement_GetSide(const struct Entity *car)
{
    switch (((car->heading >> 8) & 0x3FFF) >> 12)
    {
    case 0:
        return car->x;
    case 1:
        return -car->z;
    case 2:
        return -car->x;
    }
    return car->z;
}

/* The place of a track's car on its line, from the left. */
static s32 Grid_GetPlace(s32 record, s32 car)
{
    const struct Entity *cars = sGroupRecordLists[sTracks[record].group][0];
    s32 place = 0;
    s32 i;

    for (i = 0; i < GRID_PLACES; i++)
        if (Placement_GetSide(&cars[i]) < Placement_GetSide(&cars[car]))
            place++;
    return place;
}

/* The car whose place the player takes in the race that runs, 0 for his own. */
static s32 Grid_GetExchanged(void)
{
    s32 i;

    for (i = GRID_PLACES - 1; i > 0; i--)
        if (Grid_GetPlace(gCircuitRecord, i) == FIELD(FIELD_START))
            break;
    return i;
}

/* ---- the fields filled */

/* What depends on the track: the time limit, the event's when it is its own track, and the
 * player's place, the one that the track gives him. */
static void Fields_SetForTrack(void)
{
    s32 event = FIELD(FIELD_EVENT);
    s32 time = 0;

    if (FIELD(FIELD_TYPE) == KIND_DRIFT)
        time = DRIFT_LAP_TIME * Race_CountLaps(0);
    else if (FIELD(FIELD_TYPE) == KIND_TIME_TRIAL)
    {
        if (Event_GetType() == KIND_TIME_TRIAL
            && Event_GetEntry(event)->track == TRACKS.tracks[FIELD(FIELD_TRACK)].track)
            time = sTimeLimits[event] / 100;
        else
            time = sLapTimeLimits[FIELD(FIELD_TRACK)] * Race_CountLaps(0) / 100;
    }
    FIELD(FIELD_TIME) = time;
    FIELD(FIELD_START) = Grid_GetPlace(Race_GetRecord(), 0);
}

/* What depends on the type: the opponents and the traffic, the event's when it is its own
 * type, else the custom race's. */
static void Fields_SetForType(void)
{
    bool32 own = Event_GetType() == FIELD(FIELD_TYPE);
    s32 opponents = 0;
    s32 i;

    if (Type_HasOpponents())
        opponents = own ? EVENT[EVENT_OPPONENTS] : CARS - 1;
    for (i = 0; i < CARS - 1; i++)
        FIELD(FIELD_OPPONENT_1 + i) = i < opponents ? OPPONENT_USUAL : 0;
    if (FIELD(FIELD_TYPE) == KIND_DRIFT)
        FIELD(FIELD_TRAFFIC) = 0;
    else
        FIELD(FIELD_TRAFFIC) = own ? EVENT[EVENT_TRAFFIC] : 1;
    FIELD(FIELD_CATCH_UP) = 0;
    if (FIELD(FIELD_TRACK) >= TRACKS.count)
        FIELD(FIELD_TRACK) = 0;
    Fields_SetForTrack();
}

/* An event's values in all the fields but Tuning. */
static void Fields_SetForEvent(void)
{
    s32 track = Event_GetEntry(FIELD(FIELD_EVENT))->track;
    s32 i;

    FIELD(FIELD_UNLOCK) = EVENT[EVENT_UNLOCK_ENTRY];
    FIELD(FIELD_REWARD) = EVENT[EVENT_REWARD_FLAGS];
    FIELD(FIELD_TYPE) = Event_GetType();
    FIELD(FIELD_WAY) = EVENT[EVENT_DIRECTION];
    for (i = TRACKS.count - 1; i > 0; i--)
        if (TRACKS.tracks[i].track == track)
            break;
    FIELD(FIELD_TRACK) = i;
    FIELD(FIELD_DIFFICULTY) = DIFFICULTY_USUAL;
    for (i = FIELD_DRIFT_EASY; i <= FIELD_DRIFT_HARD; i++)
        FIELD(i) = 1;
    Fields_SetForType();
}

/* Whether a field means something for the type of race chosen. The others are drawn as the
 * makers drew those that could not be changed. */
static bool32 Field_CanChange(s32 field)
{
    switch (field)
    {
    case FIELD_UNLOCK:
    case FIELD_REWARD:
        return FALSE;
    case FIELD_CATCH_UP:
        return FIELD(FIELD_TYPE) == KIND_CIRCUIT || FIELD(FIELD_TYPE) == KIND_DRAG;
    case FIELD_TIME:
        return Type_HasLimit();
    case FIELD_OPPONENT_1:
    case FIELD_OPPONENT_2:
    case FIELD_OPPONENT_3:
        return Type_HasOpponents();
    case FIELD_TRAFFIC:
        return FIELD(FIELD_TYPE) != KIND_DRIFT;
    case FIELD_DRIFT_EASY:
    case FIELD_DRIFT_MEDIUM:
    case FIELD_DRIFT_HARD:
        return FIELD(FIELD_TYPE) == KIND_DRIFT;
    }
    return TRUE;
}

static s32 Field_GetLowest(s32 field)
{
    if (field == FIELD_TIME)
        return TIME_STEP;
    /* these types need one opponent at least */
    return field == FIELD_OPPONENT_1 || field >= FIELD_DRIFT_EASY;
}

static s32 Field_GetHighest(s32 field)
{
    switch (field)
    {
    case FIELD_EVENT:
        return EVENT_COUNT - 1;
    case FIELD_TYPE:
        return KIND_COUNT - 1;
    case FIELD_TRACK:
        return TRACKS.count - 1;
    case FIELD_TIME:
        return TIME_MOST;
    case FIELD_OPPONENT_1:
    case FIELD_OPPONENT_2:
    case FIELD_OPPONENT_3:
    case FIELD_TRAFFIC:
    case FIELD_START:
        return 3;
    case FIELD_DIFFICULTY:
        return 2;
    }
    return field >= FIELD_DRIFT_EASY ? DRIFT_MOST : 1;
}

/* A field `step` further, round its ends, and those that depend on it. */
static void Field_Change(s32 field, s32 step)
{
    s32 count = Field_GetHighest(field) - Field_GetLowest(field) + 1;
    s32 value = FIELD(field) - Field_GetLowest(field);

    if (!Field_CanChange(field))
        return;
    if (field == FIELD_TIME)
    {
        step *= TIME_STEP;
        count += TIME_STEP - 1;
        if (step < 0)
            value += TIME_STEP - 1;
        value -= value % TIME_STEP;     /* some events' limits are not whole steps */
    }
    value += step;
    if (value < 0)
        value += count;
    else if (value >= count)
        value -= count;
    FIELD(field) = value + Field_GetLowest(field);
    Sound_PlayEvent(SOUND_ACCEPT, 1);
    switch (field)
    {
    case FIELD_TUNING:
        if (!IS_TUNED)
            Fields_SetForEvent();
        return;
    case FIELD_EVENT:
        Fields_SetForEvent();
        return;
    case FIELD_TYPE:
        Fields_SetForType();
        break;
    case FIELD_WAY:
    case FIELD_TRACK:
        Fields_SetForTrack();
        break;
    }
    FIELD(FIELD_TUNING) = 0;
}

/* ---- the screen */

/* A field's value: a text of the game's, or a number written in `text`. */
static u32 Field_GetText(s32 field, char *text)
{
    s32 value = FIELD(field);

    switch (field)
    {
    case FIELD_TUNING:
    case FIELD_CATCH_UP:
        return sCatchUpTexts[value];                /* ON, OFF */
    case FIELD_TYPE:
        return sRaceModeRows[value];
    case FIELD_WAY:
        return sDirectionTexts[value];
    case FIELD_TRACK:
        return TRACKS.tracks[value].name;
    case FIELD_TRAFFIC:
        return TEXT_TRAFFIC_OPTION_REMOVED + value; /* NONE, then the makers' three */
    case FIELD_DIFFICULTY:
        return TEXT_DIFFICULTY_OPTION1 + value;
    case FIELD_EVENT:
        /* its number, and its name when there is room for both */
        Text_FormatNumber(value + 1, text);
        strcat(text, sSpaceText);
        strcat(text, Text_ResolveString(gLanguage, Event_GetEntry(value)->name));
        if (FIELD_X + 4 + Text_Width(&sSmallStyle, (const u8 *)text) <= RIGHT_EDGE)
            return (u32)text;
        value++;
        break;
    case FIELD_START:
        value++;
        break;
    }
    Text_FormatNumber(value, text);
    return (u32)text;
}

/* The makers' page (EventEditor_Draw), with START's hint. */
static void Editor_Draw(struct World *world, s32 top)
{
    char text[52];
    s32 y = FIELD_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_TUNINGMENU);
    for (i = top; i < top + EDITOR_ROWS; i++)
    {
        bool32 lit = gContext->menuCursor + top == i && MENU_BLINK_LIT();

        Text_DrawStyled(STYLE_SMALL, (u32)sEventFields[i].name, FIELD_X, y, ALIGN_RIGHT,
                        lit ? COLOUR_LIT : COLOUR_ROW);
        Text_DrawStyled(STYLE_SMALL, Field_GetText(i, text), FIELD_X + 4, y, ALIGN_LEFT,
                        Field_CanChange(i) ? COLOUR_CHANGEABLE : COLOUR_FIXED);
        y += FIELD_HEIGHT;
    }
    Text_DrawStyled(STYLE_SMALL, (u32)sStartHints[gLanguage], HINT_X, HINT_Y, ALIGN_LEFT, 0);
    FrontEnd_DrawHints(world, HINT_ONLY_BACK);
}

/* The race that the fields describe, outside the career. */
static void Editor_StartRace(void)
{
    s32 opponents = Race_CountOpponents();

    gContext->gameMode = MODE;
    gContext->eventIndex = FIELD(FIELD_TRACK);
    gContext->raceDirection = FIELD(FIELD_WAY);
    gContext->raceOpponents = opponents;
    gContext->raceLaps = Race_CountLaps(opponents);
    gContext->raceTraffic = FIELD(FIELD_TRAFFIC);
    Race_SetUpFromContext();
    gExitCode = EXIT_TO_RACE;
    gContext->requestedScreen = SCREEN_MAIN_MENU;
    Sound_PlayEvent(SOUND_ACCEPT, 1);
}

/* In place of EventEditor_Run in the table of screens: the editor's frame. START runs the
 * race; up and down, left and right, A and B do what they did; L and R go ten events back
 * or on. */
s32 Editor_Run(struct World *world)
{
    s32 top = gContext->menuRowCount;
    s32 field;

    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gContext->altEventSounds = 0;   /* left set by a race that ended under a roof */
        gRaceEnd = RACE_END_NONE;       /* as the main menu does, where a race left goes */
        top = 0;
        if (FIELD(FIELD_EVENT) < 0 || FIELD(FIELD_EVENT) >= EVENT_COUNT)
        {
            FIELD(FIELD_EVENT) = 0;     /* the menus' rows were written there at the start */
            FIELD(FIELD_TUNING) = 1;
        }
        if (!IS_TUNED)
            Fields_SetForEvent();
    }
    Editor_Draw(world, top);
    field = top + gContext->menuCursor;
    if (gKeysPressed & BUTTON_START)
    {
        Editor_StartRace();
        return 1;
    }
    if (gKeysPressed & (BUTTON_A | BUTTON_B))
    {
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    if ((gKeysPressed & BUTTON_UP) && field > 0)
    {
        if (gContext->menuCursor == 0)
            top--;
        else
            gContext->menuCursor--;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if ((gKeysPressed & BUTTON_DOWN) && field < FIELD_COUNT - 1)
    {
        if (gContext->menuCursor == EDITOR_ROWS - 1)
            top++;
        else
            gContext->menuCursor++;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if (gKeysPressed & BUTTON_LEFT)
        Field_Change(field, -1);
    if (gKeysPressed & BUTTON_RIGHT)
        Field_Change(field, 1);
    if (gKeysPressed & BUTTON_L)
        Field_Change(FIELD_EVENT, -EVENT_LEAP);
    if (gKeysPressed & BUTTON_R)
        Field_Change(FIELD_EVENT, EVENT_LEAP);
    gContext->menuRowCount = top;
    return 0;
}

/* In place of FrontEnd_OpenScreen's FrontEnd_GoToScreenNow: the editor's race, however it is
 * left, goes back to the editor, and from there to EXTRAS and the main menu. Starting a race
 * empties the stack of screens, but only by its count: both are still there. */
void Editor_GoToScreenNow(u8 screen)
{
    bool32 back = EDITOR_IS_RACE();

    FrontEnd_GoToScreenNow(back ? SCREEN_EDITOR : screen);
    if (back)
        gContext->stackDepth = EDITOR_DEPTH;
}

/* ---- the race */

/* In place of RaceScene_OpenCareer's World_SetUpEntities: the player's car takes the place
 * asked for on the line. */
void Editor_SetUpEntities(struct World *world, const struct Entity *placements)
{
    struct Entity *player = world->entities;
    s32 car;

    World_SetUpEntities(world, placements);
    if (!EDITOR_IS_RACE())
        return;
    car = Grid_GetExchanged();
    player[0].x = placements[car].x;
    player[0].y = placements[car].y;
    player[0].z = placements[car].z;
    player[0].sector = placements[car].sector;
    player[0].segment = placements[car].segment;
    player[car].x = placements[0].x;
    player[car].y = placements[0].y;
    player[car].z = placements[0].z;
    player[car].sector = placements[0].sector;
    player[car].segment = placements[0].segment;
}

/* In place of Car_RunOnPath's Car_SetUpEntity, which reads an opponent's place again, in the
 * track's list by the car's number: the car that gave its place is told the player's. */
s32 Editor_SetUpCar(struct World *world, struct Entity *entity)
{
    const void *placements = world->placements;
    s32 answer;

    if (EDITOR_IS_RACE() && entity->number != 0 && entity->number == Grid_GetExchanged())
        world->placements = (const struct Entity *)placements - entity->number;
    answer = Car_SetUpEntity(world, entity);
    world->placements = placements;
    return answer;
}

/* In place of Car_FollowPath's Career_GetCircuitLevel, how often an opponent leaves the main
 * path at a branch: never in LEVEL 1, one time in four in LEVEL 2, three in five in LEVEL 3.
 * The game takes the level of the last career race run; here it is the event's. */
s32 Editor_GetCircuitLevel(void)
{
    s32 mode;

    if (!EDITOR_IS_RACE())
        return Career_GetCircuitLevel();
    mode = Event_GetMode(FIELD(FIELD_EVENT));
    return mode > CAREER_LEVEL_1 ? mode - CAREER_LEVEL_1 : 0;
}

/* In place of Hud_SetUpMode's Hud_SetTimeLeft, a time trial's clock. The game works its limit
 * out from the track; a drift's is read from gTimeLimit, where the editor's is, so the clock
 * is drawn as a drift's. The time out itself is done here: its message is by the mode. */
void Editor_SetTimeLeft(s32 unused, struct AnimatorState *item, void *car)
{
    if (!EDITOR_IS_RACE())
    {
        Hud_SetTimeLeft(unused, item, car);
        return;
    }
    if (FRAMES_TO_HUNDREDTHS(gRaceFrames) > gTimeLimit && gRacePhase != RACE_TIMED_OUT)
    {
        gRacePhase = RACE_TIMED_OUT;
        gCountdownTime = RACE_END_TIME;
        RaceMessage_ReplaceForPlayer(&gShownScreen.sprites, RACE_MESSAGE_TIMED_OUT, 1000,
                                     gPlayerIndex);
    }
    gRaceMode = MODE_DRIFT;
    Hud_SetTimeLeft(unused, item, car);
    gRaceMode = MODE_TIME_TRIAL;
}

/* In place of Race_RunFrame's Drift_ScoreFrame: what the frame gives is multiplied by the
 * difficulty's Drift Multi. */
void Editor_ScoreFrame(struct World *world, struct Entity *entity)
{
    s32 before = gUnbankedPoints;
    s32 gain;

    Drift_ScoreFrame(world, entity);
    if (!EDITOR_IS_RACE())
        return;
    gain = gUnbankedPoints - before;
    if (gain > 0)
    {
        gain = before + gain * FIELD(FIELD_DRIFT_EASY + gDifficulty);
        gUnbankedPoints = gain > POINTS_MOST ? POINTS_MOST : gain;
    }
}

/* In place of Results_Open's Results_CheckRecords: a drift run with Tuning ON, whose points
 * are not those of the others, is no record, and no win: Main_Loop has just counted one when
 * the points beat the record. */
void Editor_CheckRecords(void)
{
    if (!EDITOR_IS_RACE() || !IS_TUNED || !Race_IsDrift())
        Results_CheckRecords();
    else if (Career_TestWin())
        gContext->stats[STAT_WINS]--;
}
