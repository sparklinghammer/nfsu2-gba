/* SPRINT, a seventh race type (augmented build only; scripts/build_augmented.py): from one
 * place to another, once.
 *
 * The cartridge has the mode (MODE_SPRINT) without a row in RACE TYPE. What it has of it: the
 * race ends the first time that a car reaches the finish line (FinishLine_Run), whatever it
 * has driven before; on a circuit, a sprint here asks for the way to it (KeepStage). What it
 * lacks: a display, settings, the results' summary, opponents at full throttle, and tracks:
 * its menu names Main Street alone.
 *
 * The tracks here are the four drag roads, driven from one end to the other as in a drag,
 * and eight circuits, where the grid is moved to about half a lap before the line.
 * features.json has their list, and the gates that open them: each track's own.
 *
 * A sprint keeps no record. The save has no bytes left for one, and a circuit's or a drag's
 * would be written over: the display has neither BEST nor LAP. A race over the link never
 * is a sprint of this file's: RACE TYPE is then the cartridge's. */
#include "global.h"
#include "animator.h"
#include "car_state.h"
#include "cars.h"
#include "engine_oam.h"
#include "fixed_math.h"
#include "front_end.h"
#include "game_state.h"
#include "hud.h"
#include "link_exchange.h"
#include "menu_common.h"
#include "pictures.h"
#include "race.h"
#include "race_data.h"
#include "routine_tables.h"
#include "screens.h"
#include "sound.h"
#include "text.h"
#include "text_ids.h"
#include "track.h"
#include "world.h"

s32 Traffic_SpawnByPlayer(struct World *world);

/* ---- The menus */

#define MODE_ROWS           6           /* the cartridge's, sRaceModeRows */
#define ROWS                (MODE_ROWS + 1)
#define ROW_SPRINT          MODE_ROWS   /* the last */
#define ROWS_SHOWN          6
#define ARROW_X             (MENU_X - 16)
#define ARROW_UP_Y          0x1C
#define ARROW_DOWN_Y        0x76

static void RaceTypes_Draw(struct World *world)
{
    s32 y = MENU_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_RACENOW);
    for (i = 0; i < ROWS_SHOWN; i++)
    {
        s32 row = gContext->menuScroll + i;

        Text_DrawStyled(STYLE_LARGE, row == ROW_SPRINT ? TEXT_SPRINT : sRaceModeRows[row],
                        MENU_X, y, ALIGN_LEFT,
                        i == gContext->menuCursor && MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawUpArrow(world, ARROW_X, ARROW_UP_Y, 1, gContext->menuScroll > 0);
    FrontEnd_DrawDownArrow(world, ARROW_X, ARROW_DOWN_Y, 1,
                           gContext->menuScroll + ROWS_SHOWN < ROWS);
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(ROWS_SHOWN, 0);
}

/* The cursor one row up or down, the list scrolled at the window's ends. */
static void RaceTypes_Move(s32 step)
{
    s32 cursor = gContext->menuCursor + step;
    s32 scroll = gContext->menuScroll;

    if (cursor < 0 || cursor >= ROWS_SHOWN)
    {
        scroll += step;
        cursor -= step;
    }
    if (scroll < 0 || scroll + ROWS_SHOWN > ROWS)
        return;
    gContext->menuCursor = cursor;
    gContext->menuScroll = scroll;
    Sound_PlayEvent(SOUND_MOVE, 1);
}

/* In place of RaceType_Run in the table of screens: the same screen with a seventh row, and
 * six in sight. Over the link, the cartridge's. */
s32 Sprint_RunRaceType(struct World *world)
{
    if (gLinkMode != LINK_NONE)
        return RaceType_Run(world);
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        if (gContext->menuScroll > ROWS - ROWS_SHOWN)
            gContext->menuScroll = 0;
    }
    RaceTypes_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        s32 row = gContext->menuScroll + gContext->menuCursor;

        /* the modes are in the rows' order, but for the sprint, which is the second */
        if (row == ROW_SPRINT)
            gContext->gameMode = MODE_SPRINT;
        else
            gContext->gameMode = row == 0 ? MODE_CIRCUIT : row + 1;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        FrontEnd_GoToScreen(SCREEN_TRACK_CHOICE);
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_CANCEL, 1);
        if (gContext->stackDepth == 0)
        {
            FrontEnd_GoToScreen(SCREEN_MAIN_MENU);
            Context_ResetStack();
        }
        else
            FrontEnd_GoBack();
    }
    if (gKeysPressed & BUTTON_UP)
        RaceTypes_Move(-1);
    if (gKeysPressed & BUTTON_DOWN)
        RaceTypes_Move(1);
    return 0;
}

/* In place of CustomRace_Run. The cartridge gives a sprint no row and leaves their number to
 * chance; its first frame, which fills the rows, is run as a drag's: DIRECTION, TRAFFIC and
 * CATCH UP, three opponents, one lap. No button is read during that frame, or A would open
 * the drag's rules. */
s32 Sprint_RunSettings(struct World *world)
{
    if (gContext->gameMode == MODE_SPRINT && gContext->screenStarted == 0)
    {
        gKeysPressed = 0;
        gContext->gameMode = MODE_DRAG;
        CustomRace_Run(world);
        gContext->gameMode = MODE_SPRINT;
        return 0;
    }
    return CustomRace_Run(world);
}

/* ---- The start */

/* Where a circuit's sprint starts: a point of the path, and how far past it the front row
 * stands, in whole units (80 are a metre). scripts/probe_augmented_sprint.py (--check starts)
 * worked the places out from the cartridge's tracks, and checks them: as near as can be to
 * half a lap, on a straight, with 6 m of road on both sides from 6 m behind the grid to 12 m
 * ahead, nothing on the road, no way that parts at the next point, and rather where both
 * sets of lines are on the same road. */
struct SprintStart
{
    u8 record;                          /* gCircuitRecord's */
    u8 point;
    u16 along;
};

static const struct SprintStart sStarts[] =
{
    { TRACK_CITY_HALL, 16, 5600 },
    { TRACK_CITY_HALL + 1, 13, 8000 },
    { TRACK_FINANCIAL, 17, 1800 },
    { TRACK_FINANCIAL + 1, 20, 1400 },
    { TRACK_INDUSTRIAL_TOUR, 14, 5000 },
    { TRACK_INDUSTRIAL_TOUR + 1, 13, 4400 },
    { TRACK_DOCKS, 14, 2800 },
    { TRACK_DOCKS + 1, 17, 1400 },
    { TRACK_STADIUM, 14, 5400 },
    { TRACK_STADIUM + 1, 16, 4400 },
    { TRACK_ARCHWAY, 9, 5600 },
    { TRACK_ARCHWAY + 1, 14, 4800 },
    { TRACK_FREEWAY, 14, 6400 },
    { TRACK_FREEWAY + 1, 11, 4600 },
    { TRACK_AIRPORT, 14, 1400 },
    { TRACK_AIRPORT + 1, 15, 2200 },
};

#define STARTS              ((s32)(sizeof(sStarts) / sizeof(sStarts[0])))
#define CARS                4
#define COLUMN              240         /* from the middle of the road: 6 m between the two */
#define ROW_GAP             640         /* 8 m */

/* Whether the race is a sprint of this file's. */
static bool32 IsSprint(void)
{
    return gRaceMode == MODE_SPRINT;
}

/* The records of the drag roads come first. */
static bool32 IsOnDragRoad(void)
{
    return gCircuitRecord < TRACK_OLD_CITY;
}

/* The start of the race, or NULL where the track's own grid is kept. */
static const struct SprintStart *GetStart(void)
{
    s32 i;

    if (IsSprint())
        for (i = 0; i < STARTS; i++)
            if (sStarts[i].record == gCircuitRecord)
                return &sStarts[i];
    return NULL;
}

/* In place of World_SetUpEntities as a race opens: the four cars are then moved to the
 * sprint's grid, two by two, the player behind on the left. */
void Sprint_SetUpEntities(struct World *world, const struct Entity *placements)
{
    const struct SprintStart *start = GetStart();
    struct PathPoint *point;
    struct Entity *entity = world->entities;
    s32 heading;
    s32 sine;
    s32 cosine;
    s32 i;

    World_SetUpEntities(world, placements);
    if (start == NULL)
        return;
    point = &world->path[world->segments->firstPoint] + start->point;
    heading = (QUARTER_TURN - point->direction) & ANGLE_MASK;
    sine = Math_Sin(heading);
    cosine = Math_Cos(heading);
    for (i = 0; i < CARS; i++, entity++)
    {
        s32 along = i < 2 ? start->along - ROW_GAP : start->along;
        s32 across = i & 1 ? COLUMN : -COLUMN;

        entity->x = (point->x << 8) + ((along * sine + across * cosine) >> 6);
        entity->z = (point->z << 8) + ((along * cosine - across * sine) >> 6);
        entity->y = Ground_GetHeight(world, point->node, entity->x >> 8, entity->z >> 8);
        entity->heading = heading << 8;
        entity->sector = World_FindSectorFrom(world, point->node, entity->x, entity->y,
                                              entity->z);
    }
}

/* The lines of the path that a car has behind it. The main set has one at each point; in the
 * second set, of the other ways round, the car is past the last line that both sets share. */
static void SetPlaceOnPath(struct World *world, struct Entity *entity)
{
    const struct SprintStart *start = GetStart();
    s32 first = world->segments->points;
    s32 line;

    if (start == NULL)
    {
        if (IsSprint())
            entity->line = entity->altLine = 0;     /* a drag road, as a drag has it */
        return;
    }
    entity->step = start->point;
    entity->point = start->point;
    entity->line = start->point;
    entity->altLine = 0;
    for (line = 0; line < gGroupRecordCount - 2; line++)
        if (gGates[first + line].point <= start->point)
            entity->altLine = line;
    entity->forward = TRUE;
    entity->car->lapDistance = world->path[start->point].distance + start->along
                               - (entity->number < 2 ? ROW_GAP : 0);
}

/* In place of RacingCar_RunByState's PlayerCar_SetUp. */
void Sprint_SetUpPlayer(struct World *world, struct Entity *entity)
{
    PlayerCar_SetUp(world, entity);
    SetPlaceOnPath(world, entity);
}

/* In place of Car_RunOnPath's Car_SetUpEntity, which reads the car's place again in the
 * track's list: the entities stand for the list meanwhile, each with its own number. The
 * lane is worked out again from the sprint's start. */
void Sprint_SetUpOpponent(struct World *world, struct Entity *entity)
{
    const void *placements = world->placements;

    if (GetStart() == NULL)
    {
        Car_SetUpEntity(world, entity);
        SetPlaceOnPath(world, entity);
        return;
    }
    world->placements = world->entities;
    Car_SetUpEntity(world, entity);
    world->placements = placements;
    SetPlaceOnPath(world, entity);
    entity->car->lane = Path_GetLane(world, entity);
    entity->point = 0;                      /* as the cartridge leaves it for an opponent */
}

/* ---- The race */

/* A car's stage of the lap, as Car_UpdateLapProgress has it, but from wherever it stands: 1
 * between the first lines and the last, 2 once it has gone from there to the last ones. The
 * finish line, which a car driven the wrong way meets before them, puts 0 back. */
static void KeepStage(struct World *world, struct Entity *entity)
{
    struct CarState *car = entity->car;
    s32 last = world->segments->points - 2 - 4;

    if (car == NULL)
        return;
    if (LAP_FLAGS(car)->stage == 0 && entity->line > 2 && entity->line < last)
        LAP_FLAGS(car)->stage = 1;
    else if (LAP_FLAGS(car)->stage == 1 && entity->line >= last)
        LAP_FLAGS(car)->stage = 2;
}

/* In place of Race_RunFrame's Car_UpdateLapProgress. On a drag road the lines are a drag's,
 * two more than a circuit's. The distance that comes from them overflows on Main Street's
 * long straights, and only a drag does not mind; it is taken from the road, which runs
 * along z.
 *
 * The player's point of the path stays the first in the cartridge, and the traffic that the
 * player brings comes from there, wherever the car is. A sprint's follows the car. */
void Sprint_UpdateLapProgress(struct World *world, struct Entity *entity)
{
    if (!IsSprint())
    {
        Car_UpdateLapProgress(world, entity);
        return;
    }
    if (IsOnDragRoad())
    {
        s32 run;

        gRaceMode = MODE_DRAG;
        Car_UpdateLapProgress(world, entity);
        gRaceMode = MODE_SPRINT;
        run = (entity->z >> 8) - world->path->z;
        if (entity->car != NULL)
            entity->car->lapDistance = gCircuitRecord & 1 ? run : -run;
        return;
    }
    Car_UpdateLapProgress(world, entity);
    if (entity->number == gPlayerIndex)
        entity->point = entity->line;
    KeepStage(world, entity);
}

/* In place of FinishLine_Run's Race_IsSprint, which lets any arrival at the line end a sprint.
 * On a circuit a car could turn round at the start, and win from behind: there the line asks,
 * as in a circuit's race, for a lap's last stage, which KeepStage gives. */
bool32 Sprint_EndsAtAnyArrival(void)
{
    return Race_IsSprint() && (gLinkMode != LINK_NONE || IsOnDragRoad());
}

/* In place of Race_RunFrame's Race_KeepCarPlace. A car that has finished rolls on a little,
 * and those are placed by where they stop; a sprint's keep the order of their times, of two
 * equal ones the player's first, as in the results. */
void Sprint_KeepCarPlace(struct World *world, s32 index)
{
    struct Entity *entity = &world->entities[index];
    s32 own;
    s32 place = 1;
    s32 i;

    Race_KeepCarPlace(world, index);
    if (!IsSprint() || entity->state != ENTITY_FINISHED)
        return;
    own = entity->car->result;
    for (i = 0; i < gOpponentCount + 1; i++)
    {
        struct Entity *other = &world->entities[i];

        if (i == index || other->state != ENTITY_FINISHED)
            continue;
        if (other->car->result < own || (other->car->result == own && i < index))
            place++;
    }
    entity->car->place = place;
}

/* In place of PlayerCar_Drive's Traffic_SpawnByPlayer: as in a drag, only the drag roads'
 * own places bring traffic. The player's would follow a path that it takes for a lap. */
void Sprint_SpawnTraffic(struct World *world)
{
    if (!IsSprint() || !IsOnDragRoad())
        Traffic_SpawnByPlayer(world);
}

/* The panels of the display: 32 by 32 pixels with two lines of words, POS and LAP, TIME and
 * BEST; each has its words, then its figures. */
#define FIRST_PANEL_TILE    0x84
#define PANEL_TILES         16
#define PANELS              4
#define FIRST_RECORD_ITEM   13          /* BEST's four figures, then LAP's two */
#define LAST_LAP_ITEM       18

/* In place of Race_RunFrame's Hud_SetUpMode: a circuit's display, less the figures of a
 * record and of the laps. */
void Sprint_SetUpDisplay(struct Animator *sprites)
{
    s32 i;

    if (!IsSprint())
    {
        Hud_SetUpMode(sprites);
        return;
    }
    gRaceMode = MODE_CIRCUIT;
    Hud_SetUpMode(sprites);
    gRaceMode = MODE_SPRINT;
    for (i = FIRST_RECORD_ITEM; i <= LAST_LAP_ITEM; i++)
        sprites->states[i].flags &= ~STATE_SHOWN;
}

/* In place of Race_RunFrame's Animator_Draw: the panels' second line rubbed out, lines 10 to
 * 23 of the 32. The game loads a panel again when its language is set, so each frame looks
 * at one word of each. */
void Sprint_DrawDisplay(struct Animator *sprites, u32 setUp)
{
    u32 *tiles;
    s32 panel;
    s32 i;

    Animator_Draw(sprites, setUp);
    if (!IsSprint())
        return;
    tiles = ObjTileAddress(FIRST_PANEL_TILE);
    if (tiles == NULL)
        return;
    tiles += 4 * 8;                         /* the panel's second row of tiles */
    for (panel = 0; panel < PANELS; panel++)
    {
        if (tiles[8 + 4] != 0)
        {
            for (i = 0; i < 4 * 8; i++)
                if ((i & 7) >= 2)
                    tiles[i] = 0;
            for (; i < 8 * 8; i++)
                tiles[i] = 0;
        }
        tiles += PANEL_TILES * 8;
    }
}

/* ---- The results */

#define LONGEST_FORECAST    0x57E3F     /* just under 100 minutes, as race_time.c's */

/* In place of Race_GatherResults's RaceTime_ForecastWhole: the time of a car that is still
 * racing, at the pace that it has kept since the sprint's own start. */
s32 Sprint_ForecastTime(struct World *world, struct Entity *entity, s32 time)
{
    const struct SprintStart *start = GetStart();
    struct CarState *car = entity->car;
    s32 lap;
    s32 from;
    s32 to;
    s32 at;
    s32 run;
    s32 left;
    s64 forecast;

    if (!IsSprint())
        return RaceTime_ForecastWhole(world, entity, time);
    lap = world->path[world->segments->firstPoint + world->segments->points - 1].distance;
    to = gContext->finishDistance;
    at = car->lapDistance;
    if (start != NULL)
    {
        from = world->path[start->point].distance + start->along;
        if (to < from)
            to += lap;                      /* the line stands just past the path's start */
        if (car->lapsForPlace <= 0)
            at += lap;                      /* so does the car, the line still ahead of it */
    }
    else
    {
        from = (((const struct Entity *)world->placements)->z >> 8) - world->path->z;
        if (from < 0)
            from = -from;
    }
    run = at - from;
    left = to - at;
    if (run <= 0)
        run = 1;
    if (left <= 0)
        left = 1;
    forecast = time + (s64)left * time / run;
    if (forecast > LONGEST_FORECAST)
        forecast = LONGEST_FORECAST;
    car->result = forecast;
    car->bestLap = forecast;
    return forecast;
}

/* In place of Results_Open's Results_CheckRecords. */
void Sprint_CheckRecords(void)
{
    if (!IsSprint())
        Results_CheckRecords();
}

/* In place of the results screen's Results_DrawModePicture: the pages of a circuit, less the
 * fastest lap, which a drag's do not have either. */
void Sprint_DrawResults(struct World *world)
{
    if (!IsSprint())
    {
        Results_DrawModePicture(world);
        return;
    }
    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_EVENTRESULTS);
    if (gState.step == 0)
    {
        gRaceMode = MODE_DRAG;
        Results_DrawSummary(world, TEXT_SPRINT);
        gRaceMode = MODE_SPRINT;
    }
    else
        ResultsMenu_Draw(world);
    Results_DrawFinishTable(world, TEXT_SPRINT);
    FrontEnd_DrawHints(world, gState.step == 0 ? HINT_CONTINUE : HINT_BACK | HINT_CONTINUE);
}
