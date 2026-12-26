/* The game's states and what starts them. */
#ifndef GUARD_GAME_STATE_H
#define GUARD_GAME_STATE_H

struct World;

/* gExitCode's values: 0 while a state goes on. A state reads them its own way,
 * 1 for most being the plain way out; these mean the same in several. */
enum
{
    EXIT_QUIT = 2,              /* a race left before its end */
    EXIT_TO_MENU,               /* from the results, the menu the race came from */
    EXIT_DIALOGS_TO_GARAGE,     /* from the underground mode's dialogs */
    EXIT_TO_EMPTY,              /* to STATE_EMPTY, whose routines do nothing */
    EXIT_TO_NAME_ENTRY,         /* from the dialogs, before a new game */
    EXIT_TO_RACE,
    EXIT_TO_GARAGE,
    EXIT_BACK_TO_GARAGE,        /* without keeping the screen to come back to */
    EXIT_TO_CREDITS = 13
};

/* The front end's screens, by their place in sScreenRunners and sScreenTable. */
enum
{
    SCREEN_MAIN_MENU,
    SCREEN_RACE_NOW,                /* the quick race, or the custom race */
    SCREEN_RACE_TYPE,
    SCREEN_TRACK_CHOICE,
    SCREEN_CUSTOM_RACE,             /* the custom race's settings */
    SCREEN_EVENT_EDITOR,            /* the makers' race-event editor */
    SCREEN_OPTIONS,
    SCREEN_AUDIO,
    SCREEN_SETTINGS,
    SCREEN_LANGUAGE,
    SCREEN_CREDITS,
    SCREEN_MINI_GAMES,
    SCREEN_CAR_MENU,
    SCREEN_PERFORMANCE,
    SCREEN_PACKAGE_GROUP,
    SCREEN_CHALLENGE,               /* UNDERGROUND CHALLENGE, the career's menu */
    SCREEN_CIRCUIT,
    SCREEN_EVENTS,                  /* a mode's events */
    SCREEN_EVENT_INFO,
    SCREEN_AFTER_EVENT,             /* restart, the next event or quit */
    SCREEN_NAME_ENTRY,
    SCREEN_RACE_PAUSE,              /* four rows with nothing drawn */
    SCREEN_ENGINE_TUNING,
    SCREEN_NITROUS_TUNING,
    SCREEN_PROFILE,
    SCREEN_VIEW_PROFILE,
    SCREEN_EDIT_LICENSE,
    SCREEN_AGE,
    SCREEN_PRESSURE_TUNING,
    SCREEN_DYNO_RUN,
    SCREEN_PLAYER_STATS,
    SCREEN_ENGINE_TUNING_RESULTS,   /* a mini-game's record, then what it wins */
    SCREEN_MINI_GAME_RULES,         /* its title and its rules, before it starts */
    SCREEN_LINK_SETUP,
    SCREEN_LOBBY,                   /* the link's players, before a race */
    SCREEN_HIGH_SCORES,
    SCREEN_PRESSURE_TUNING_RESULTS,
    SCREEN_DYNO_RUN_RESULTS,
    SCREEN_LINK_ERROR,
    SCREEN_CHALLENGE_LIST,          /* the challenge's events by kind */
    SCREEN_MINI_GAME_PAUSE,
    SCREEN_RANDOM_RACE,             /* the race drawn at random */
    SCREEN_COUNT
};

/* What a screen of the front end is opened with, 8 bytes: a row of sScreenTable
 * (src/data/screen_table.c).
 * matching: the table is declared by the two files that read it, not here.
 * front_end_navigation.c reads fields and front_end_states.c halfwords, and no one
 * declaration gives the code of both. */
struct ScreenInfo
{
    u16 background;             /* +0x00: its picture, in the menus' directory */
    u16 bank;                   /* +0x02: and that picture's palette bank */
    u16 group;                  /* +0x04: its group of sprites (Animator_Start) */
    u8 scroll;                  /* +0x06: the first row shown of its list */
    u8 end;                     /* +0x07: the first row not shown, 0 without a list */
};

/* ---- the variables */

extern u16 gKeysPressed;                    /* the buttons pressed this frame (gba_buttons.h) */
extern u16 gKeysHeld;                       /* the buttons held */
extern s32 gFrameCount;                     /* the frame counter */
extern s32 gFramePhase;                     /* another, the race's and the menus' rhythm */
/* The frame's length: what moves in a race moves by it. */
extern s32 gFrameStep;
extern s32 gFrameRate;                      /* the frames in a second, as the cars' physics takes
                                               it: 1.56 times those really drawn */
extern u16 gFrameFlags;                     /* bit 0 set by the interrupt handler */
extern s32 gAudioTick;                      /* the sound's tick, advanced once a frame */
extern s32 gScreenFade;                     /* the screen's fade; -16 starts one to black */
extern s32 gExitCode;                       /* what the state leaves the front end with */
/* The number RaceScene_OpenWithPlayer takes: 23 sets the cars up for a link
 * race, and no other value changes anything. The four words below are kept up
 * to date by the menus, but only KeptKind_Open, which nothing calls, opens a
 * scene with them. */
extern s32 gSceneKind;
extern s8 gSceneKinds[];                    /* the numbers to go back to, the last one first used */
extern s32 gSceneKindCount;                 /* how many gSceneKinds holds */
extern s32 gKeptSceneKind;                  /* gSceneKind as the scene opened with it; the lobby
                                               sets 29 */
extern u8 *gUnusedBlock;                    /* four bytes allocated and freed; nothing reads them */

/* ---- frame_tick.c */

/* The frame's interrupt routine. */
void Main_TickFrame(void);

/* ---- main_loop.c */

/* The main loop's frame, by phase. */
s32 Main_Loop(void);

/* ---- name_entry.c */

/* The name entry's state's opener. */
s32 NameEntry_Open(struct World *world);

/* ---- new_game.c */

/* Whether the save holds a profile. */
bool32 Profile_Exists(void);
/* The save's flag cleared, the profile reset and the save written. */
void Profile_Delete(void);
/* A new game started. */
s32 NewGame_Start(void);
/* A race set up from the event chosen. */
void Event_SetUpRace(void);
/* The race just run kept as won or lost. */
void Event_StoreWin(void);
/* Whether the last race kept was won. */
bool32 Event_IsWon(void);
/* An event's race recorded. */
s32 Event_RecordResult(void);
/* The events prepared after a race. */
void Events_PrepareAfterRace(void);

/* ---- state.c */

/* The program sent to another state. */
void State_Set(s32 state);
s32 State_GetNext(void);
/* The current state's opener run, if it has one. */
s32 State_Open(struct World *world);
/* The current state's runner run, if it has one. */
s32 State_Run(struct World *world);

/* ---- system_setup.c */

/* This console's input for the frame. */
void Input_ReadFrame(void);
/* A routine copied from the cartridge to IWRAM and the interrupt handlers' table filled. */
void Interrupts_SetUp(void);

/* ---- text_draw.c */

s32 UndergroundTitle_Hook(struct World *world, s32 unused);
/* The frame's link exchange (LinkRace_ExchangeFrame). */
s32 State_ExchangeLinkFrame(void);

#endif /* GUARD_GAME_STATE_H */
