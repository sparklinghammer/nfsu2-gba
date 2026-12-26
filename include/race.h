/* A race: opened, run a frame at a time, its kinds, its times and its results. */
#ifndef GUARD_RACE_H
#define GUARD_RACE_H

/* How the results are put in order. */
#define SORT_FIRST      0x02
#define SORT_SECOND     0x04
#define SORT_POINTS     0x08
#define SORT_MIXED      0x10            /* the points largest first, else the first time */
#define SORT_SECOND_TOO 0x20
#define SORT_ORDER      0x40

#define LONGEST_TIME    359999          /* 59:59:99, in hundredths */
#define SCORE_MAX       999999
#define BIG_SLIDE       1500            /* a slide of this score gets a message */
#define SPEED_UNIT      0x163C          /* a speed (CarState) to kilometres an hour */

struct Entity;
struct SceneDescription;
struct World;

/* gRacePhase's values. After FAILED come the ways a race is lost; the context
 * keeps the value as racePhase for the results. */
enum
{
    RACE_OPENING,
    RACE_COUNTDOWN,
    RACE_RUNNING,
    RACE_FINISHED = 4,
    RACE_FROZEN = 6,            /* the effects stop; no routine in C sets it */
    RACE_QUIT,
    RACE_FAILED,                /* the car wrecked */
    RACE_TIMED_OUT,
    RACE_DISQUALIFIED,          /* ten minutes on the road, or a drift the wrong way too long */
    RACE_HELD                   /* the cars on show: no path followed, no gear changed */
};

/* gRaceEnd's values: what stands over the race (race_state_hooks.c). */
enum
{
    RACE_END_NONE,
    RACE_END_PAUSED,            /* the pause menu */
    RACE_END_OPTIONS,           /* the options, opened from it */
    RACE_END_FIRST_OPTION       /* + the option's row: that option's own screen */
};

/* gViewMode's values. */
enum
{
    VIEW_NONE,                  /* from the car: it is not drawn */
    VIEW_INSIDE,                /* tested like VIEW_NONE; no code sets it */
    VIEW_BEHIND,
    VIEW_START = 4,             /* on a circle round the car: the title film's */
    VIEW_ON_CAR,
    VIEW_ENTITY = 7             /* fixed on an entity */
};

/* ---- the variables */

/* The mode: 0 circuit, 2 drag, 3 drift, 4 knock-out, 5 time trial, and so on. */
extern s32 gRaceMode;
extern u32 gRacePhase;                      /* the race's phase */
extern u32 gRaceEnd;                        /* how the race ended; 2 the options, from the pause */
extern s32 gEndingCar;                      /* the car that ended it */
extern s32 gScene;                          /* the scene: the track's place */
extern s32 gTrackGroup;                     /* the track's group */
/* The way round the track (the context's raceDirection). */
extern s32 gRaceDirection;
extern s32 gCircuitRecord;                  /* the circuit's record: two a circuit, one each way */
extern s32 gRaceLaps;                       /* the laps */
extern s32 gLapsChosen;                     /* the laps chosen in the menus */
extern s32 gOpponentCount;                  /* the cars racing, less one */
/* The opponents asked for (the context's raceOpponents). */
extern s32 gRaceOpponents;
extern s32 gDifficulty;                     /* the difficulty, from 0 */
extern s32 gTrafficLevel;                   /* the traffic chosen, 0 to 3 */
extern u8 gRaceTraffic;                     /* the traffic as the race reads it */
extern s32 gRaceControls;                   /* the race's controls (the context's +0x772) */
extern s32 gDragControls;                   /* the drag's controls, 0 or 1 */
/* The race's settings; word 0 set once they are taken. */
extern s32 gSettings[];
/* The player's place among the cars; the console's in a link race. */
extern s32 gPlayerIndex;
extern volatile s32 gRaceFrames;            /* the race's frames, counted by the interrupt */
extern s32 gFramesSinceRaceStart;           /* the frames since the start */
extern s32 gTimeLimit;                      /* the race's time limit */
extern s32 gCountdownTime;                  /* the countdown's time, then the end's */
#define RACE_END_TIME   0xC000              /* from a race ended early to its exit */
extern s32 gShownDigits;                    /* the countdown's digits shown */
extern s32 gRaceScore;                      /* the score of the race just run */
extern s32 gUnbankedPoints;                 /* a drift's points not yet banked */
extern u8 gDriftMultiplier;                 /* a drift's multiplier */
extern s32 gWrongWay;                       /* set, the player goes the wrong way */
extern s32 gWrongWayCount;                  /* the frames spent so */
extern s32 gShakeTime;                      /* a shake, back to 0 by one a frame */
extern s8 gResultsCursor;                   /* the results menu's cursor */
extern s8 gResultsFirstFrame;               /* 1 on the results screen's first frame */
extern s32 gRaceScreenPicture;              /* the race screen's picture */

struct Window;

/* ---- the cars and the view */

extern struct Entity *gPlayerEntity;        /* the player's entity */
extern u32 gViewMode;                       /* the view: 7 while it follows an entity */
extern s32 gCameraOption;                   /* the view to go back to: 0 none, 1 behind the car */
extern s32 gViewTarget;                     /* the car it follows */
extern s32 gViewOffsetY;                    /* its offset y, from sViewOffsetsY */
extern s32 gViewHeight;                     /* its height above the ground */
extern s32 gViewTilt;                       /* its tilt */
extern s16 gViewShake[2];                   /* its shake: x, then y */
extern u8 gViewWindow[];                    /* what the view's routine is handed */
extern struct Window gRaceWindow;           /* the race's window on the screen */
extern s32 gHorizonLine;                    /* the horizon's line */
extern s32 gHorizonShift;                   /* two thirds of the camera's height above 0x1800 */
extern s32 gCameraX;                        /* the camera's place */
extern s32 gCameraHeight;
extern s32 gCameraZ;
extern u16 gCameraSector;                   /* and its sector */
extern s32 gFollowedEntity;                 /* the entity followed, -1 for none */
extern s32 gFollowedX;                      /* its place */
extern s32 gFollowedZ;
extern s32 gFollowedSector;                 /* and its sector */
extern const s32 sViewOffsetsX[];           /* each view's offset, in whole units */
/* matching: not const, it is read again after the stores. */
extern s32 sViewOffsetsY[];
extern const s32 sViewOffsetsZ[];
extern const s32 sTimeLimits[];             /* one time limit an event */
extern const s32 sFixedRecords[];           /* the records to beat that never change */

/* ---- car_curves.c */

/* The cars' places made distinct. */
void Results_SeparatePlaces(void);

/* ---- catch_up.c */

/* The car's drive force at twenty speeds, one step of the top gear's speed range apart. */
void Race_BracketPhase(struct World *world, struct Entity *entity);

/* ---- circuit_map.c */

/* The map of the track under the cursor. */
void Map_DrawCircuit(void);

/* ---- countdown.c */

/* The start's countdown. */
void Countdown_Run(struct World *world);

/* ---- drift_bank.c */

/* The points banked. */
void Drift_BankPoints(struct World *world);
/* The multiplier back to 1, the points dropped. */
void Drift_DropPoints(struct World *world, struct Entity *entity);

/* ---- drift_score.c */

/* The time limit. */
void Race_SetTimeLimit(struct World *world);
/* A frame of the car's points. */
void Drift_ScoreFrame(struct World *world, struct Entity *entity);

/* ---- finish_line.c */

/* The finish line's distance along the path. */
void FinishLine_PlaceInLap(struct World *world);

/* ---- game_frame.c */

/* One frame of the game. */
s32 Game_RunFrame(void);

/* ---- nitrous.c */

void Race_EndOnContact(struct World *world, struct Entity *entity, s32 unused);

/* ---- race_camera.c */

/* The frame's camera. */
void Camera_RunFrame(struct World *world);
/* The camera fixed on an entity. */
void Camera_FollowEntity(struct Entity *entity, s32 value);

/* ---- race_frame.c */

/* One frame of a race. */
s32 Race_RunFrame(struct World *world);

/* ---- race_modes.c */

/* Whether it is a circuit race, alone or linked. */
bool32 Race_IsCircuit(void);
/* Whether it is a sprint, alone or linked. */
bool32 Race_IsSprint(void);
/* Whether the race is a drag, alone or linked. */
bool32 Race_IsDrag(void);
/* Whether it is a drift, alone or linked. */
bool32 Race_IsDrift(void);
/* Whether it is a lap knock-out. */
bool32 Race_IsLapKnockOut(void);
/* Whether it is a time trial. */
bool32 Race_IsTimeTrial(void);
/* Whether it is a free run. */
bool32 Race_IsFreeRun(void);
bool32 Race_IsMenuWorld(void);
/* Whether the race mode is 14. */
bool32 Race_IsModeFourteen(void);
/* Whether it is a link game, or a mode of 8 to 12. */
bool32 Race_IsLinked(void);

/* ---- race_open.c */

/* A career race's scene opened from its description. */
void RaceScene_OpenCareer(struct World *world, const struct SceneDescription *data);
/* The garage's scene opened from its description. */
void GarageScene_Open(struct World *world, const struct SceneDescription *data);
/* A race's scene opened from its description, with the player's car. */
void RaceScene_OpenWithPlayer(struct World *world, const struct SceneDescription *data, s32 kind,
                              s32 group);
/* The world's blocks given back, its entities among them. */
void World_FreeAll(struct World *world);
/* A race's scene opened from its description. */
void RaceScene_Open(struct World *world, const struct SceneDescription *data);

/* ---- race_pause.c */

/* The pause menu's frame. */
s32 PauseMenu_Run(struct World *world);

/* ---- race_phase.c */

/* The results screen's page for the race mode. */
void Results_DrawModePicture(struct World *world);
/* Each racing car in its own place in the results. */
void Results_PlaceCars(void);
/* Whether the player won, by the times. */
bool32 Results_IsPlayerFirstByTime(void);
/* Once the rows are sorted by place, the first row's first time is not above the second's. */
bool32 Results_IsFirstAhead(void);
/* The player's row once the rows are sorted by first time, the smallest first, or 0. */
s32 Results_FindPlayerRow(void);
/* TRUE in race phase 8. */
bool32 Race_TestStateEight(void);
/* TRUE in race phase 9. */
bool32 Race_TestStateNine(void);
/* TRUE in race phase 10. */
bool32 Race_TestStateTen(void);

/* ---- race_restart.c */

/* The race's view set up for a phase, on the car followed. */
void Race_RestartPhase(struct World *world, bool32 onCar);

/* ---- race_results.c */

/* The cars racing's results copied for the screens. */
void Results_CopyCars(void *unused);
/* The race against the records. */
void Results_CheckRecords(void);
/* The race's results from the cars. */
void Race_GatherResults(struct World *world);

/* ---- race_scene.c */

/* Race picture 5, six frames, copied into sprite tiles from 488. */
void RaceScene_LoadParticleTiles(struct World *world, const struct SceneDescription *scene);
/* Race picture 53, six frames, copied into sprite tiles from 464. */
void RaceScene_LoadPicture53Tiles(struct World *world, const struct SceneDescription *scene);
/* Does nothing. */
void RaceScene_CountdownOverHook(struct World *world, const struct SceneDescription *scene);
/* The car's engine sound started (context +0x373). */
void Sound_StartEngine(struct World *world);

/* ---- race_screen.c */

/* A race screen's drawing set up. */
void RaceScreen_SetUpDrawing(struct World *world, const struct SceneDescription *scene);

/* ---- race_time.c */

/* A car's race time forecast over the whole race. */
s32 RaceTime_ForecastWhole(struct World *world, struct Entity *entity, s32 time);
/* A car's race time forecast from its lap. */
s32 RaceTime_ForecastFromLap(struct World *world, struct Entity *entity, s32 time);

/* ---- race_view.c */

/* The sky band drawn above the horizon. */
void Sky_DrawBand(struct World *world);
/* The line interrupt switched on with its handler's block. */
void LineInterrupt_Enable(void *unused);
/* The line interrupt switched off. */
void LineInterrupt_Disable(void);
/* LineInterrupt_Enable again. */
void LineInterrupt_EnableAgain(struct World *unused, const struct SceneDescription *unusedScene);
/* A car's place among the cars racing, kept in its state. */
void Race_KeepCarPlace(struct World *world, s32 index);

/* ---- results_screen.c */

/* The copy's rows sorted on one column. */
void Results_SortColumn(s32 column, s32 largestFirst);
/* The results screen's menu, the cursor's line blinking. */
void ResultsMenu_Draw(struct World *world);

/* ---- results_table.c */

/* The results screen's summary, under the mode's name. */
void Results_DrawSummary(struct World *world, s32 modeName);
/* The finish table, unless the race was left. */
void Results_DrawFinishTable(struct World *world, s32 picture);
/* The drift's results beside its table. */
void Results_DrawDriftScore(struct World *world);

/* ---- scene_frame.c */

/* One frame of the garage's scene. */
s32 GarageScene_RunFrame(struct World *world, s32 unused);
/* One frame of the title's scene. */
s32 TitleScene_RunFrame(struct World *world);

/* ---- scene_setup.c */

/* The game's defaults. */
void Main_SetUpScene(void);

/* ---- view_routine.c */

/* The camera mode's routine run, when the mode has one. */
void View_RunModeRoutine(struct World *world, void *window, s32 flag);

/* ---- view_switch.c */

/* The view switched between none and behind the car. */
void View_Switch(struct World *world);

/* ---- the races' settings (src/data/race_limits.c, car_driving.c,
 * career_money.c, drift_traffic.c) */

/* A level's row at sTrafficLevels (rom:0x78C190). */
struct TrafficLevel
{
    s32 cap;                    /* the vehicles at once */
    u32 reach;                  /* the squared distance, in units of 256, a spawn point works
                                   within */
    s32 reload;                 /* the frames between two spawns */
    s32 aimReach;               /* the squared distance, in units of 256, per unit of speed
                                   within which a vehicle in its lane takes its next aim point */
    s32 unusedRange;            /* 200,000 in the three levels with traffic; its global is read
                                   by nothing */
    s32 speedUpFrames;          /* the frames between two steps of a driving vehicle's speed */
    s32 topSpeed;               /* the speed it steps up to */
    s32 distance;               /* the squared distance a test keeps within (gTrafficDistance) */
};

extern const s32 sLapTimeLimits[];          /* a time trial's limit for a lap, by track */
extern const s32 sTrackTimeLimits[12];      /* a drift's, by pair of track records */
extern const s32 sCatchUpSpeedGains[];      /* a gain by the speed's band */
extern const s32 sCatchUpScales[];          /* a scale a difficulty */
extern const s32 sCatchUpGains[];           /* a gain a difficulty */
extern const s32 sDragCatchUpScales[];      /* the same three for a drag race */
extern const s32 sDragCatchUpGains[];
extern const s32 sDragCatchUpSpeedGains[];
extern const s32 sDriftSlideSpeeds[];       /* the speed a slide needs, by kind */
extern const s32 sDriftReferenceSpeeds[];   /* the speed the points are measured against, by kind */
extern const s16 sDriftMultiplierPoints[][6]; /* the points each multiplier needs, by kind */
extern const u16 sDriftScoreRange[2][8];    /* the drift's lowest and highest score, by event */
extern const struct TrafficLevel sTrafficLevels[4];
extern const s32 sTrafficLaneOffsets[];     /* a lane's offset from the path */
extern const u16 sTrafficVehicleModels[][2];    /* a model's picture, then its mesh */
extern const u16 sBitTests[][8][4];         /* a row of eight tests: a mask and a value for
                                               each of two values */

#endif /* GUARD_RACE_H */
