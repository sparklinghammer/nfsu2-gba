/* The front end's screens, each drawn or run by one call. */
#ifndef GUARD_SCREENS_H
#define GUARD_SCREENS_H

struct World;

/* ---- the underground mode's dialogs (STATE_DIALOGS) */

/* The dialogs, in the order of sDialogRunners (rom:0x78C0D8), whose routines
 * are named at the right. */
enum
{
    DIALOG_NONE = -1,
    DIALOG_START,               /* UndergroundStart_Run: a new game, or the kept one */
    DIALOG_INTRO,               /* UndergroundIntro_Run: a text scrolled, then a new game */
    DIALOG_EXIT,                /* FrontEndExit_Run: straight to the garage */
    DIALOG_MENU,                /* UndergroundMenu_Run */
    DIALOG_RIVALS,              /* RivalChoice_Run: a mode's row of rivals */
    DIALOG_STUB_LIST,           /* StubList_Run: sixteen rows nothing draws */
    DIALOG_RIVAL_MESSAGE,       /* RivalMessage_Run */
    DIALOG_CHALLENGE_NOTICE,    /* StringWindow_Run: before the message of a rival who
                                   challenges */
    DIALOG_EVENTS,              /* EventBoard_Run: the event's drivers, then its result */
    DIALOG_MESSAGE,             /* TextWindow_Run: one text, then another dialog */
    DIALOG_CUSTOMIZE,           /* CustomizeCar_Run */
    DIALOG_REWARD,              /* Reward_Run */
    DIALOG_CAR_TRADE,           /* CarTrade_Run */
    DIALOG_CAR_TRADED,          /* CarTradeDone_Run */
    DIALOG_FEE,                 /* FeeScreen_Run: the fee before the race, the purse after */
    DIALOG_CHALLENGE,           /* RivalChallenge_Run: the free race against one rival */
    DIALOG_RACE_SETTINGS,       /* RaceSettings_Run: opponents and laps */
    DIALOG_TRACKS,              /* TrackList_Run */
    DIALOG_RACE_OPTIONS,        /* RaceOptions_Run: CONTINUE and the race's controls */
    DIALOG_DRIFT_CHALLENGE,     /* DriftChallenge_Run: the score to beat */
    DIALOG_DRIFT_LAPS,          /* DriftLaps_Run */
    DIALOG_COUNT
};

extern s8 gDialogToOpen;                    /* the dialog STATE_DIALOGS opens on; after a race,
                                               it also tells the race came from there */
extern s8 gDialog;                          /* the dialog shown */
extern s8 gDialogBack;                      /* the dialog to go back to */
extern s8 gDialogEntered;                   /* set once its first frame is past */
extern s8 gDialogFirstRow;                  /* its first row */
extern s8 gDialogLastRow;                   /* its last row */
extern s8 gDialogListLength;                /* its list's length, or a reward's second kind */
extern u32 gDialogScratchA;                 /* a dialog's text, as a rule */
extern u32 gDialogScratchB;                 /* the row gone to next, as a rule */
extern s8 gDialogRow;                       /* the lit row of a dialog's window */
extern s32 gMessageText;                    /* the text of the message shown */
extern u8 gUnusedDialogPair[2];             /* cleared, never read */

/* The rows of the menus that more than one file knows: the options, the pause
 * (of a race and of a mini-game), the challenge's menu and the results' lines. */
enum
{
    OPTIONS_ROW_AUDIO,
    OPTIONS_ROW_SETTINGS,
    OPTIONS_ROW_LANGUAGE,
    OPTIONS_ROW_CREDITS,
    OPTIONS_ROW_DELETE
};

enum
{
    PAUSE_ROW_CONTINUE,
    PAUSE_ROW_QUIT,
    PAUSE_ROW_OPTIONS
};

enum
{
    CHALLENGE_ROW_CIRCUIT,
    CHALLENGE_ROW_DRAG,
    CHALLENGE_ROW_DRIFT,
    CHALLENGE_ROW_BONUS,
    CHALLENGE_ROW_GARAGE
};

enum
{
    RESULTS_LINE_RESTART,
    RESULTS_LINE_NEW_EVENT,
    RESULTS_LINE_QUIT,
    RESULTS_LINE_GARAGE,
    RESULTS_LINE_LEAVE          /* not drawn: the only one after a link game */
};

/* ---- the other screens */

extern s32 gCarListRow;                     /* the cars' list's row */
extern u8 gFirstCarBought;                  /* set when a car is bought before any profile */
/* The custom race's catch-up, 0 on and 1 off. The menus write it; nothing
 * reads it, and the game's own name for the row is TEXT_CATCH_UP_UNUSED. */
extern u32 gCatchUpOption;
extern u8 gOnGroupPrize;                    /* set, the cursor is on a group's prize */
extern s32 gGearLever;                      /* the gear lever's place, 0 to 9 */
extern s32 gGearLeverRising;                /* set, it moves up */
extern s32 gGearPartsPerPage;               /* the parts drawn on each page */
/* Pressure Tuning's screen is drawn part by part, once on each of the two
 * pages. A part has two bits of gGearPartsPerPage, one a page; clearing them
 * has it drawn again. Bit 0 is the page. */
#define GEAR_DIAL       2
#define GEAR_SCORE      4
#define GEAR_LAMPS      6
#define GEAR_SCREEN     8               /* the picture and the titles */
#define GEAR_LEVER      10
#define GEAR_BLANKS     12
#define GEAR_PART(part) (3 << (part))
extern s32 gMiniGameRevs;                   /* the engine's revs the screen starts from */
extern s32 gEngineTuningFrames;             /* Engine Tuning's frames */
extern const u8 sRedProfileHeights[400];    /* two curves of the mini-games: the red */
extern const u8 sBlueProfileHeights[400];   /* and the blue */
extern const u8 sEngineTuningPalettes[10 * 24 * 3];  /* 24 colours a stretch: blue, green, red */
extern const u8 sRoute1[225];               /* Dyno Run's route 1: x, then y, by step */
extern const u8 sRoute1Y[223];
extern const u8 sRoute0[225];               /* route 0 */
extern const u8 sRoute0Y[232];
extern const u8 sLampRoute[141];            /* the route of a lamp pressed in time */
extern const u8 sLampRouteY[140];
extern const s32 sNitrousTuningRecord[];    /* Nitrous Tuning's records */
extern const s32 sPressureTuningRecord[];   /* and Pressure Tuning's */
extern const u8 sGarageListCars[18];          /* the car of each row of the garage's list */
extern const u8 sFieldMaxLevels[];          /* the highest level of each profile field */
extern const u8 sTrackGates[][12];          /* the gate that opens each track of a menu */

/* ---- audio_screen.c */

/* The AUDIO screen's frame. */
s32 AudioMenu_Run(struct World *world);

/* ---- career_screens.c */

/* The UNDERGROUND MODE screen drawn. */
s32 UndergroundStart_Draw(struct World *world);
s32 StubList_Draw(struct World *world, s32 first, s32 last);
s32 StringWindow_Draw(struct World *world);
s32 EventBoard_Draw(struct World *world, s32 first, s32 last);
/* The CUSTOMIZE CAR screen drawn. */
s32 CustomizeCar_Draw(struct World *world);

/* ---- career_strings.c */

s32 RivalChallenge_Draw(struct World *world, s32 first, s32 last);

/* ---- challenge_menu.c */

/* A progress gauge at (x, y), a picture of 0 to 10 steps. */
void ChallengeMenu_DrawGauge(struct World *world, u16 x, u16 y, u8 which);

/* ---- garage_menu.c */

/* The car menu's frame. */
s32 CarMenu_Run(struct World *world);

/* ---- engine_tuning_draw.c */

/* Engine Tuning opened. */
s32 EngineTuning_Open(struct World *world);
/* Engine Tuning drawn. */
s32 EngineTuning_Draw(struct World *world);

/* ---- nitrous_tuning.c */

/* Nitrous Tuning opened. */
s32 NitrousTuning_Open(struct World *world);

/* ---- pressure_tuning_draw.c */

/* Pressure Tuning drawn, each part once on each page. */
s32 PressureTuning_Draw(struct World *world);

/* ---- options_screen.c */

/* The OPTIONS screen's frame (OptionsMenu_Draw draws it). */
s32 OptionsMenu_Run(struct World *world);

/* ---- package_screen.c */

/* The package group drawn. */
s32 PackageGroup_Draw(struct World *world);

/* ---- profile_screens.c */

/* The SETTINGS screen's frame (Settings_Draw draws it). */
s32 Settings_Run(struct World *world);
/* The SELECT LANGUAGE screen's frame. */
s32 SelectLanguage_Run(struct World *world);
/* The CREDITS screen's frame. */
s32 CreditsMenu_Run(struct World *world);
/* The VIEW PROFILE screen drawn. */
s32 ViewProfile_Draw(struct World *world);

/* ---- stat_gauges.c */

/* The package group's three gauges drawn. */
void PackageGroup_DrawGauges(struct World *world);

/* ---- track_choice.c */

/* The race set up from the context. */
void Race_SetUpFromContext(void);

/* ---- underground_lists.c */

/* A mode's row of draws. */
s32 DrawsRow_Draw(struct World *world, s8 first, s8 last, s8 row);

/* ---- the mini-games' settings (src/data/minigame_tuning.c, minigame_screens.c,
 * drift_traffic.c), then the garage's (part_groups.c) */

extern const s32 sMiniGameTargetScores[];   /* Engine Tuning's score to reach, by
                                               MiniGame_GetRecordRow */
extern const s32 sDynoRunRecord[];          /* and Dyno Run's */
extern const s32 sEngineTuningSlopeEdges[9]; /* a slope's height of the red curve's edge */
extern const s32 sEngineTuningStretchEnds[10]; /* the stretches' ends, in 2048ths of a place */
extern const s32 sRedSlopePictures[9];      /* the red slope pictures, from 0x6B */
extern const s32 sBlueSlopePictures[9];     /* the blue slope pictures, from 0x75 */
extern const s32 sNitrousTuningValues[];    /* what nitrousTuningValue starts from */
extern const s32 sPressureTuningNeedleTargets[]; /* the needle's target, by pressureTuningTarget */
extern const u32 sGearLeverTexts[];         /* a text by half the lever's position */
extern const s32 sLampPictures[5];          /* the three lamps' pictures, from 0xA8 */
extern const u32 sLampButtons[4];           /* the button of each lamp: A, B, L, R */
extern const u32 sMiniGameTitles[];         /* the rules screen's title, by RULES_ */
extern const u32 sMiniGameRules[][16];      /* its rules: a paragraph's y, then its text */
extern const u8 sMiniGameScreens[][4];      /* the screen it opens */
extern const u8 sGarageFieldMaxLevels[];    /* the highest level of each profile field */

/* ---- the race-event editor (setting_screens.c) */

/* A field of the race-event schema, 28 bytes from sEventFields (0x0878D164)
 * (specs/NFSU2_TEXT_AND_EVENTS.md section 3). */
struct EventField
{
    char name[16];              /* +0x00: drawn as it is */
    u32 unknown_10;             /* +0x10: 0 */
    u8 minimum;                 /* +0x14 */
    u8 maximum;                 /* +0x15 */
    u8 hasWords;                /* +0x16: set, the value names a text from firstWord on */
    u8 unknown_17;              /* +0x17: 0 */
    u16 firstWord;              /* +0x18: the text of the value 0 */
    u8 changeable;              /* +0x1A: set, left and right change the value */
    u8 unknown_1B;              /* +0x1B: 0 */
};

extern const struct EventField sEventFields[];       /* the eighteen fields */

/* ---- the texts of the menus' rows (src/data/menu_texts.c, profile_rows.c) */

extern const u32 sMainMenuRows[7];          /* the main menu's rows */
extern const u32 sRaceNowRows[2];           /* RACE NOW's rows */
extern const u32 sRaceModeRows[6];          /* the race modes */
extern const u32 sOptionsRows[4];           /* AUDIO, SETTINGS, LANGUAGE, CREDITS */
extern const u32 sLanguageRows[4];          /* the four languages */
extern const u32 sMiniGameRows[4];          /* the mini-games' names */
extern const u32 sProfileRows[4];           /* PROFILE's rows */
extern const u32 sLevelTexts[3];            /* LEVEL 1, LEVEL 2, LEVEL 3 */
extern const u32 sDirectionTexts[2];        /* the two directions' names */
extern const u32 sTrafficTexts[3];          /* the traffic's names */
extern const u32 sPauseTexts[3];            /* CONTINUE, QUIT, OPTIONS */
extern const u32 sMenuRowTexts[4];          /* the results menu's first two lines */
extern const u32 sStatTexts[9];             /* DISTANCE DRIVEN ... RIDE STYLE */
extern const u32 sCatchUpTexts[2];          /* the catch-up's two texts, ON and OFF */
extern const u32 sCameraTexts[2];           /* CHASE, BUMPER */
extern const u32 sSpeedUnitTexts[2];        /* MPH, KPH */
extern const u32 sHudTexts[2];              /* OFF, ON (the HUD) */
extern const u32 sActionCamTexts[2];        /* OFF, ON (the action camera) */
extern const u32 sTransmissionTexts[2];     /* AUTOMATIC, MANUAL */
/* a look's choices in the garage, by level */
extern const u32 sFrontBumperTexts[12];
extern const u32 sRearBumperTexts[12];
extern const u32 sSideSkirtTexts[6];
extern const u32 sSpoilerTexts[19];
extern const u32 sRimTexts[20];
extern const u32 sVinylTexts[55];
extern const u32 sPaintTexts[48];
extern const u32 sHoodScoopTexts[6];
extern const u32 sRoofScoopTexts[9];
extern const u32 sNeonTexts[6];
extern const u32 sEventKindTexts[4];        /* the four event kinds' string ids */
extern const u32 sEditLicenseRows[3];       /* EDIT LICENSE's rows */

/* ---- the garage's menu (garage_menu.c, src/data/garage_menus.c) */

/* A garage menu, 13 bytes from sGarageMenus (0x0878D35C). */
struct GarageMenu
{
    u8 count;                   /* +0x00: its rows */
    u8 rows[11];                /* +0x01: its first row's index in sGarageRows (0x0878D384) is
                                   rows[0] */
    s8 parent;                  /* +0x0C: the menu to go back to, -1 for none */
} __attribute__((packed));

/* A garage menu's row, 16 bytes from sGarageRows (0x0878D384). */
struct GarageRow
{
    u32 name;                   /* +0x00: a string id */
    s8 field;                   /* +0x04: the car profile's field it sets, -1 for a menu */
    u8 fitsAnyCar;              /* +0x05: clear on the body kit's rows (the bumpers, the skirt)
                                   and the two top menus; such a row is fixed for the cars with
                                   no kit (4, 9, 13) */
    u8 submenu;                 /* +0x06: the menu it opens, 0xFF for none */
    u8 unknown_7;               /* +0x07: set on the paint and window tint rows, which share
                                   their options */
    s32 angle;                  /* +0x08: the turn the car is shown at */
    const u32 *options;         /* +0x0C: its options' names, one a level */
};

#define NO_FIELD            (-1)
#define NO_MENU             (-1)

enum
{
    GARAGE_MENU_TOP,
    GARAGE_MENU_AERODYNAMICS,
    GARAGE_MENU_ACCESSORIES,
    GARAGE_MENU_COUNT
};

extern const struct GarageMenu sGarageMenus[GARAGE_MENU_COUNT];
extern const struct GarageRow sGarageRows[13];

#endif /* GUARD_SCREENS_H */
