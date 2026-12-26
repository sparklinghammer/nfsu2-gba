/* Types and globals shared by every source file of the NFSU2 decompilation.
 *
 * Each global is named in ghidra/symbols.csv, which gives its address; the
 * linker script of scripts/match_functions.py places it there. */
#ifndef GUARD_GLOBAL_H
#define GUARD_GLOBAL_H

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef signed char s8;
typedef signed short s16;
typedef signed int s32;
typedef signed long long s64;
typedef unsigned long long u64;
typedef volatile u16 vu16;
typedef volatile u32 vu32;

#include "gba_buttons.h"
#include "menu_common.h"

/* The absolute value, written as the sources write it everywhere. */
#define ABS(x)              ((x) < 0 ? -(x) : (x))

/* A division by the IWRAM routine (gIwramDivide), which leaves the
 * remainder in gDivisionRemainder; the file using it declares both. */
#define DIVIDE(n, d)        gIwramDivide((n), (d), &gDivisionRemainder)

#define PROFILE_NIBBLE_COUNT 38

/* The career's modes, one a list of events (gCareerMode, sCareerEventLists,
 * eventsDone). The context's gameMode holds one of these in the career's menus,
 * and a MODE_ once the race is chosen (Career_TranslateMode). */
enum
{
    CAREER_DRAG,
    CAREER_DRIFT,
    CAREER_LEVEL_1,             /* the circuit races, in three levels */
    CAREER_LEVEL_2,
    CAREER_LEVEL_3,
    CAREER_MODE_COUNT
};
#define PACKED_NIBBLE_WORDS  5       /* 38 nibbles, eight a word */
#define EVENT_COUNT          80

/* The game's context, a block in EWRAM whose address is kept in IWRAM at
 * gContext (0x030058AC). Its fields are read in specs/NFSU2_SAVE_FORMAT.md;
 * only the ones matched code touches are declared, the gaps kept as padding,
 * until the whole structure is laid out. */
/* The profile header: 64 bytes at context +0x4AC, copied whole into the
 * save and back (specs/NFSU2_SAVE_FORMAT.md, the profile header and its
 * byte table). Save_PackHeader fills it from the context before a save;
 * Save_UnpackHeader does the reverse.
 *
 * agbcc lets a bit field straddle the words of its type, and reads or
 * writes each field with the narrowest access that holds it, whatever its
 * type. The type still shows: it is the width the value is converted to
 * before it is masked and shifted, which moves the load of the value and
 * decides which mask constants are shared. The types below are the ones
 * that give the cartridge's code; that is the only evidence for them. */
struct ProfileHeader
{
    /* matching: u16, u32 and u8 fields mixed, as above */
    u16 loaderFlag:1;                          /* byte 0 bit 0: the loader's own flag, not packed
                                                  here */
    u16 flag74D:1;                             /* context +0x74D */
    u16 partsProgress:7;                       /* context +0x274 */
    u16 carProgress:7;                         /* context +0x275 */
    u32 points:10;                             /* bytes 2-3: context +0x0FC */
    u32 ownedCars:18;                          /* bytes 3-5: context +0x1F4; it straddles two words,
                                                  so it is written in two parts */
    u32 miniGamesUnlocked:4;                   /* context +0x278 */
    u16 flags260:5;                            /* byte 6: the low five bits of context +0x260 */
    u16 miniGamesSpent:10;                     /* context +0x276 */
    u16 flag74E:1;                             /* context +0x74E */
    u8 name[8];                 /* +0x08: bytes 8-15 */
    u32 nibbles[PACKED_NIBBLE_WORDS]; /* +0x10: bytes 16-35: profileNibbles,
                                                  eight a word, the first on top */
    u32 unlock0:3;                             /* bytes 36-41: the sixteen three-bit
                                                  fields of context +0x264 */
    u32 unlock1:3;
    u32 unlock2:3;
    u32 unlock3:3;
    u32 unlock4:3;
    u32 unlock5:3;
    u32 unlock6:3;
    u32 unlock7:3;
    u32 unlock8:3;
    u32 unlock9:3;
    u32 unused_4D3:2;                          /* bits 30-31: nothing packed here;
                                                  the next field starts a word */
    u16 unlock10:3;                            /* bytes 40-41: the last five but one, in a
                                                  halfword */
    u16 unlock11:3;
    u16 unlock12:3;
    u16 unlock13:3;
    u16 unlock14:3;
    u16 stats[8];               /* +0x2A: bytes 42-57: the player's statistics,
                                                  as PLAYER STATS lists them */
    u8 unlock15:3;                             /* byte 58 */
    u8 currentCar:5;
    u8 eventsDone[CAREER_MODE_COUNT]; /* +0x3B: bytes 59-63: context +0x499 */
};

/* A row of the front end's generic menu, 16 bytes (specs/NFSU2_TEXT_AND_EVENTS.md,
 * section 7b; screen 4 writes them, Settings_Snapshot reads their values). */
struct MenuRow
{
    u32 label;                  /* +0x00: a string id, or a char * */
    u16 value;                  /* +0x04: the lowest value (screen 4); the
                                   settings menu keeps its value here */
    u16 maximum;                /* +0x06 */
    u16 shown;                  /* +0x08: the value drawn: a number, or an index into options */
    u8 kind;                    /* +0x0A: what the row sets (screen 4: 0 the difficulty,
                                   1 the opponents, 2 the laps, 3 the traffic, 4 the
                                   direction, 5 gCatchUpOption (0x030059B0)) */
    u8 isList;                  /* +0x0B: set, options holds the texts of the values */
    const u32 *options;         /* +0x0C: string ids, one a value (MenuRows_Draw) */
};

/* Dyno Run's state, kept in the context where the menu's rows are (a
 * mini-game and a menu are never open together): the offsets in the names
 * are the context's. */
struct DynoRunState
{
    u8 unknown_4F4[0x594 - 0x4F4];
    s32 score;                  /* +0x594: the score, drawn centred at the top */
    s32 redraw;                 /* +0x598: parts to draw again, a count of pages each (bit 0 the
                                   background taken, bits 1-2 the score, 3-4 the message, 5-6 its
                                   blank) */
    s32 bar;                    /* +0x59C: the bar's height shown, 256 a pixel; 0 ends the game */
    s32 barTarget;              /* +0x5A0: the height it moves to, 0x200 a frame, at most 0x7F00 */
    s32 drain;                  /* +0x5A4: taken from the target each frame, 20 rising to 128 */
    s32 missPenalty;            /* +0x5A8: taken when a lamp leaves unpressed, 0x500 rising */
    s32 state;                  /* +0x5AC: a DYNO_RUN_ stage */
    s32 timer;                  /* +0x5B0: frames to the next state, or to the next lamp */
    s32 lastBar;                /* +0x5B4: the bar's height on the last frame, to be erased */
    s32 elapsed;                /* +0x5B8: frames played, at most 0x3000 */
    s32 best;                   /* +0x5BC: the best score, shown by its results screen; a new
                                   profile clears it with the other mini-games' (Profile_Reset) */
    s32 lamp;                   /* +0x5C0: the slot FrontEnd_SetLamp filled last */
    u32 message;                /* +0x5C4: a string shown under the lamps, 0 for none */
    s32 messageColour;          /* +0x5C8 */
    s32 messageTimer;           /* +0x5CC: frames left; the message goes when it runs out */
    s32 slots[8];               /* +0x5D0: the button a lamp shows (0 to 3: A, B, L, R), -1 when
                                   empty (FrontEnd_SetLamp fills them, spec 8dv) */
    s32 steps[8];               /* +0x5F0: how far along its route a lamp is */
    const u8 *routeX[8];        /* +0x610: the route's x, a byte a step */
    const u8 *routeY[8];        /* +0x630: and its y */
    u8 x[8];                    /* +0x650: where each lamp is drawn on this page */
    u8 y[8];                    /* +0x658 */
    u8 lastX[8];                /* +0x660: where it was, to be erased */
    u8 lastY[8];                /* +0x668 */
    s32 hit[8];                 /* +0x670: 1 once the lamp's button was pressed in time */
};

#define MENU_ROW_COUNT       18

/* The PLAYER STATS counters, context +0x75E (player_stats.c draws them; texts
 * from sStatTexts (0x0878D51C), reports/strings_keyed.json); the save header
 * keeps all but 7 and 9 (save_header.c). */
#define STAT_DISTANCE       0       /* DISTANCE DRIVEN, in miles */
#define STAT_FASTEST        1       /* FASTEST SPEED, in miles an hour */
#define STAT_COLLISIONS     2       /* NUMBER OF COLLISIONS (car_wall_hit.c) */
#define STAT_NITROUS        3       /* NITROUS USED */
#define STAT_RUBBER         4       /* RUBBER BURNT */
#define STAT_WINS           5       /* TOTAL WINS (profile_flags.c) */
#define STAT_LOSSES         6       /* TOTAL LOSSES */
#define STAT_UNKNOWN_7      7       /* unused: cleared in a new profile, never counted, drawn
                                       or saved */
#define STAT_BEST_JUMP      8       /* BEST JUMP */
#define STAT_RIDE_STYLE     9       /* RIDE STYLE, 0 to 4, set when drawn */
#define STAT_COUNT          10
#define SCREEN_STACK         20

/* A rival, by its draw (context +0x234; new_game.c). */
struct RivalRecord
{
    u8 races:3;                 /* bits 0-2: counted up to 4 */
    u8 beaten:1;                /* bit 3: Event_IsWon's answer after the last race against it */
    u8 met:1;                   /* bit 4: set once, while +0x040 is set */
    u8 unknown_5:3;
} __attribute__((packed));     /* one byte: agbcc rounds a structure up to four */

/* An event slot of the context: eight of 8 bytes from +0x048, the first
 * being the current event that struct Context declares field by field
 * (drawLast, drawNext, won..., eventIndex, gameMode, raceLaps);
 * struct Context reaches them all through eventSlots, an array of no size
 * at +0x048 (new_game.c). */
struct EventSlot
{
    u16 drawLast:5;             /* +0x00, bits 0-4: as drawLast */
    u16 drawNext:5;             /* bits 5-9: as drawNext */
    u16 won:1;                  /* bit 10: as struct Context's won */
    u16 easier:1;               /* bit 11: as struct Context's easier */
    u16 keepWon:1;              /* bit 12: set, won is set after a race */
    u16 unknown_13:2;
    u16 direction:1;            /* bit 15: as raceDirection */
    u8 index;                   /* +0x02: as eventIndex */
    u8 unknown_03;
    u16 mode;                   /* +0x04: as gameMode */
    u8 laps:4;                  /* +0x06: as raceLaps, raceOpponents, raceTraffic */
    u8 opponents:2;
    u8 traffic:2;
    u8 unknown_07;
};

/* The four rows of draws at one place, packed in three bytes for the
 * kept state (context +0x15D; event_prizes.c): five bits a row, row 1
 * across the first two bytes, row 3 a byte. matching: the first two bytes
 * are one u16 unit, so that row 1 is one field split over two bytes, as
 * the cartridge stores and reads it (draws[1] read once for both bytes;
 * as two u8 fields, the packer reads it twice and the unpacker needs a
 * byte read of its own). */
struct PackedDraws
{
    u16 row0:5;                 /* draws[0]: byte 0, bits 0-4 */
    u16 row1:5;                 /* draws[1]: byte 0 bits 5-7, byte 1 bits 0-1 */
    u16 row2:5;                 /* draws[2]: byte 1, bits 2-6 */
    u16 unknown_1_7:1;
    u8 row3;                    /* draws[3] */
} __attribute__((packed));      /* three bytes: agbcc rounds a structure up to four */

/* The underground mode's car, points and race counts: context +0x0F0 to
 * +0x110, kept and restored whole (event_prizes.c). */
struct UndergroundCounts
{
    u8 unknown_00[9];
    u8 car;                     /* +0x09: context +0x0F9 */
    u8 unknown_0A[2];
    u32 points;                 /* +0x0C: context +0x0FC */
    u16 raceCounts[4][2];       /* +0x10: context +0x100 */
};

struct Context
{
    char raceNames[4][14];                     /* +0x000: the drivers' names in a race that opens
                                                  DIALOG_EVENTS, car n at row n - 1
                                                  (results_table.c) */
    u8 backFromRace;                           /* +0x038: set when the race or the underground
                                                  title's state hands back to the dialogs' state,
                                                  whose screens then show the result and keep the
                                                  win; cleared once it is kept (new_game.c) */
    u8 lastPlaceLosses;                        /* +0x039: losses at a row's last place; above 5
                                                  they open DIALOG_MESSAGE; cleared when
                                                  the draws are made */
    u8 challengeOdds;                          /* +0x03A: a rival challenges after one event in
                                                  this many; 3 in a new game (new_game.c) */
    u8 freeRace;                               /* +0x03B: set when no event can be paid for: the
                                                  dialogs' state offers a free race against one
                                                  rival (DIALOG_CHALLENGE) */
    u8 raceDone;                               /* +0x03C: set once the event's race is run
                                                  (the fee screen's second path); clear, a
                                                  dialog of the dialogs' state shows picture 44 */
    u8 level;                                  /* +0x03D: the career level a car of the list
                                                  needs; cleared in a new game, 67 once every row
                                                  has ended (Level_SetFinal) */
    u8 highestLevel;                           /* +0x03E: the highest level reached (new_game.c) */
    u8 previousLevel;                          /* +0x03F: the level before it last rose */
    u8 rivalChallenge;                         /* +0x040: a rival challenges the player (one time
                                                  in challengeOdds after a race): fee, prize and
                                                  difficulty one level higher; cleared when the
                                                  draws are made */
    u8 eventSlotCount;                         /* +0x041: the event slots in use from eventSlots
                                                  (new_game.c) */
    u8 unknown_042[0x44 - 0x42];
    u32 randomSeed;                            /* +0x044: a new game's seed (the frame counter times
                                                  1234); cleared by Context_UnusedClearRandomSeed */
    struct EventSlot eventSlots[0];            /* +0x048: the eight event slots (struct
                                                  EventSlot), slot 0 being the fields below; a
                                                  view of no size (GNU C) */
    u16 eventSlotHalfwords[0][4];              /* +0x048: the same slots as four halfwords each,
                                                  [2] being the mode; another view of no size,
                                                  through which EventSlots_SetUp writes the modes
                                                  (draw_pair.c) */
    u16 drawLast:5;                            /* +0x048, bits 0-4: a place in the
                                                  row of draws (new_game.c) */
    u16 drawNext:5;                            /* +0x048, bits 5-9: the place of the next rival
                                                  in the row */
    u16 won:1;                                 /* +0x048, bit 10: the race against the event's
                                                  rival won, kept with the row's end
                                                  (Event_StoreWin, Event_IsWon) */
    u16 easier:1;                              /* +0x048, bit 11: the rival chosen two places
                                                  back: fee, prize and difficulty one level lower */
    u16 keepWon:1;                             /* +0x048, bit 12: set, won is kept set after a
                                                  race */
    u16 unknown_048_13:2;
    u16 raceDirection:1;                       /* +0x048, bit 15 (bit 7 of +0x049): the event's
                                                  direction */
    u8 eventIndex;                             /* +0x04A: the event's index in its mode */
    u8 unknown_04B;
    u16 gameMode;                              /* +0x04C: one block a mode (text spec) */
    u8 raceLaps:4;                             /* +0x04E, bits 0-3 */
    u8 raceOpponents:2;                        /* +0x04E, bits 4-5 */
    u8 raceTraffic:2;                          /* +0x04E, bits 6-7 */
    u8 unknown_04F[0x88 - 0x4F];
    u8 drawKind;                               /* +0x088: 0, ten draws in row 0; 1, four rows of
                                                  twenty (new_game.c) */
    u8 drawCount;                              /* +0x089: a list's length
                                                  (DrawsRow_FindWindow keeps a window of 4):
                                                  11 or 21, a row of draws and its end */
    u8 draws[4][21];                           /* +0x08A: numbers 0-19 drawn without repeats by
                                                  the second twister, each row ended by 22
                                                  (new_game.c) */
    u8 unknown_0DE[0xF0 - 0xDE];
    struct UndergroundCounts underground[0];   /* +0x0F0: a view of no size of the 32 bytes below
                                                  (struct UndergroundCounts), copied whole from the
                                                  saved copy (event_prizes.c) */
    u8 unknown_0F0[0xF9 - 0xF0];
    u8 tradedCar;                              /* +0x0F9: the car whose value a trade adds
                                                  (event_prizes.c) */
    u8 unknown_0FA[0xFC - 0xFA];
    u32 points;                              /* +0x0FC: the points the shop takes; 10 in a new
                                                profile */
    u16 raceCounts[4][2];                      /* +0x100: by mode, the races won ([0]) and lost
                                                  ([1]), each up to 4,096; cleared in a new game */
    u8 savedValid;                             /* +0x110: 1 once the state below is kept
                                                  (event_prizes.c) */
    u8 unknown_111[0x114 - 0x111];
    /* +0x114 to +0x1D1: the underground mode's state as last kept, a copy of
       the fields named alike (event_prizes.c) */
    u32 savedSeed;                             /* +0x114: randomSeed kept while the draws are
                                                  made */
    u8 saved03C;                               /* +0x118: raceDone */
    u8 savedLevel;                             /* +0x119: level */
    u8 savedChallenge;                         /* +0x11A: rivalChallenge */
    u8 savedEventSlotCount;                    /* +0x11B */
    struct EventSlot savedEventSlots[8];       /* +0x11C */
    u8 savedDrawKind:1;                        /* +0x15C, bit 0: drawKind */
    u8 savedDrawCount:7;                       /* +0x15C, bits 1-7: drawCount */
    struct PackedDraws savedDraws[21];         /* +0x15D: draws, a place a record */
    struct UndergroundCounts savedCounts;      /* +0x19C: underground[0] */
    u8 saved039;                               /* +0x1BC: lastPlaceLosses */
    struct RivalRecord savedRivals[20];        /* +0x1BD */
    u8 unknown_1D1[0x1D4 - 0x1D1];
    u32 recordedBits[8];                       /* +0x1D4: 256 bits written and read one at a time
                                                  (underground_hooks.c) */
    u32 ownedCars;                             /* +0x1F4: one bit a car the player owns */
    u8 unknown_1F8[0x20E - 0x1F8];
    u8 profileNibbles[PROFILE_NIBBLE_COUNT];   /* +0x20E: the profile's unpacked settings */
    struct RivalRecord rivals[20];             /* +0x234: one a rival name, by the draw
                                                  (new_game.c) */
    u8 careerRace;                             /* +0x248: 1 in a race started from the
                                                  career: the per-event time limits and
                                                  the fixed records (save spec 5ae) */
    u8 forcedLoss;                             /* +0x249: set, the race is counted as lost
                                                  (Event_StoreWin) */
    u8 keptName[9];                            /* +0x24A: the profile's name while the name
                                                  entry's state types a new one, put back when it
                                                  is left (name_entry.c) */
    u8 unknown_253[0x25C - 0x253];
    u8 age;                                    /* +0x25C: the licence's age, 1 to 120, 21 in a new
                                                  profile (the age screen, profile_screens.c) */
    u8 unknown_25D[0x260 - 0x25D];
    u32 rewardFlags;                           /* +0x260: flags that events' rewards and the shop
                                                  raise, tested by Career_TestFlags; five bits of
                                                  it are saved */
    u8 progressGates[16];                      /* +0x264: sixteen small fields, three bits each
                                                  in the save, that gate the track menus
                                                  (progress_gates.c) */
    u8 partsProgress;                          /* +0x274: how far the parts and looks are
                                                  unlocked */
    u8 carProgress;                            /* +0x275: how far the cars are unlocked */
    u16 miniGamesSpent;                        /* +0x276: one bit a mini-game already played */
    u16 miniGamesUnlocked;                     /* +0x278: one bit a mini-game unlocked */
    u8 unlockedLook;                           /* +0x27A: the look the last parts
                                                  step opened, 0xFF for none */
    u8 partsStepUnlocked;                      /* +0x27B: the parts step just opened, 2 or 3 at
                                                  steps 30 and 60, else 0xFF */
    u8 unlockedCar;                            /* +0x27C: the car the last car step opened, 0xFF
                                                  for none */
    u8 unlockedMode;                           /* +0x27D: the mode of the event
                                                  just unlocked, 0xFF for none */
    s8 unlockedEvent;                          /* +0x27E: that event's index in its mode, -1 for
                                                  none */
    u8 unknown_27F;
    u8 lastRewardFlags;                        /* +0x280: the flags the last won event gave */
    u8 unknown_281;
    u8 groupPoints[0x28C - 0x282];             /* +0x282: the current car's points in
                                                  each performance group, 0 to 119
                                                  (Performance_KeepGroupSum sums
                                                  them, PackageGroup_DrawGauges draws
                                                  one as gauges; performance.c) */
    u32 speedTableCount;                       /* +0x28C: 21, the count of the table below
                                                  (Race_BracketPhase) */
    u32 speedTableStart;                       /* +0x290: 0, the speed of the table's first
                                                  sample; the four words from speedTableCount are
                                                  laid out as a struct Curve (curve.c) */
    s32 speedTableRange;                       /* +0x294: the table's whole speed range, in
                                                  256ths */
    s32 *speedTable;                           /* +0x298: the table's address */
    s32 driveForces[21];                       /* +0x29C: the car's drive force at twenty speeds,
                                                  0xFFF60000 last (Race_BracketPhase, catch_up.c) */
    s32 raceDistance;                          /* +0x2F0: stats[STAT_DISTANCE] << 16 when the
                                                  player's car is set up (player_car.c), counted
                                                  on in the race */
    s32 raceNitrous;                           /* +0x2F4: stats[STAT_NITROUS] << 16 (nitrous.c
                                                  counts it) */
    s32 raceRubber;                            /* +0x2F8: stats[STAT_RUBBER] << 6 */
    s32 raceFastest;                           /* +0x2FC: stats[STAT_FASTEST] *
                                                  0x163C, the HUD's speed unit */
    u8 unknown_300[0x364 - 0x300];
    u32 playerShifted;                         /* +0x364: set (with playerChangedGear by
                                                  Car_SetState and the gearbox) when the player's
                                                  car changes gear; cleared each race frame,
                                                  which plays the nitrous sound */
    u32 playerChangedGear;                     /* +0x368: set with playerShifted when the
                                                  player's car changes gear (Car_SetState, the
                                                  gearbox); the race frame then plays the nitrous
                                                  sound and clears it */
    s32 playerAccelerating;                    /* +0x36C: set while the player holds the
                                                  accelerator; let go, it sets playerShifted;
                                                  cleared when a race opens */
    u8 playerHitting;                          /* +0x370: the player's car is against a wall, so
                                                  the hit sounds once a contact (car_wall_hit.c);
                                                  cleared when a race opens */
    u8 unknown_371;
    s8 exitMusic;                              /* +0x372: the music asked for when a race is left
                                                  (RaceEnd_Run) */
    s8 engineSound;                            /* +0x373: the car's engine sound id, 20 for every
                                                  car (specs/NFSU2_AUDIO.md section 99) */
    s32 keptCar;                               /* +0x374: the current car, kept by Title_Open */
    s32 keptPaint;                             /* +0x378: gPlayerPaint (0x030000B4), kept by
                                                  Title_Open */
    s32 keptWindowTint;                        /* +0x37C: gWindowTint (0x03005590), kept by
                                                  Title_Open */
    s32 keptMusicVolume;                       /* +0x380: the music volume, kept by Title_Open */
    s32 legalWait;                             /* +0x384: frames the legal screen counts down
                                                  before it runs (legal_screen.c) */
    s32 wreckCleared;                          /* +0x388: cleared when a car's wreck or overheat
                                                  ends the race (nitrous.c, world_helpers.c);
                                                  read by nothing */
    u8 restoreBumperCamera;                    /* +0x38C: set when a car's wreck or overheat ends
                                                  the race with no view and turns the CAMERA
                                                  option (gCameraOption, 0x03005594) to the
                                                  chase; the race's phase 8 puts the bumper back
                                                  and clears it (nitrous.c, race_frame.c) */
    u8 actionCam;                              /* +0x38D: ACTION CAM, OFF or ON; 1 in a new profile
                                                  (the SETTINGS screen, profile_screens.c) */
    u8 unknown_38E[0x390 - 0x38E];
    s64 playerProgress;                        /* +0x390: the player's place in the race, its lap
                                                  in the high word and its lap distance in the
                                                  low one, taken once in the cars' count of
                                                  frames (Race_RunFrame) */
    s64 lastPlayerProgress;                    /* +0x398: the one taken before; above it, the player
                                                  goes the wrong way */
    s32 lastPathPoint;                         /* +0x3A0: the last path point not at the first one
                                                  (finish_line.c) */
    s32 finishDistance;                        /* +0x3A4: a distance in the lap the finish line
                                                  compares (car_checkpoint.c) */
    s32 wrongWayTime;                          /* +0x3A8: the frames' steps gone the wrong way in
                                                  a drift race; past 0xFFFF the race ends (phase
                                                  10) */
    u32 burningRubber[4];                      /* +0x3AC: a word a car, set while its wheels
                                                  burn rubber (Car_IsBurningRubber) */
    u8 saveLoaded;                             /* +0x3BC: set once the save is read with a good sum
                                                  (save_io.c), cleared when a new profile is made */
    u8 linkResults;                            /* +0x3BD: set after a link race (main_loop.c);
                                                  clear, the player's time is kept apart
                                                  from the others' (race_results.c) */
    u8 unknown_3BE[0x3C0 - 0x3BE];
    s32 resultsCar;                           /* +0x3C0: a car's index into the results and
                                                 knockOutFinish (race_results.c) */
    u32 linkFailed;                            /* +0x3C4: the failure the link was left with
                                                  (Lobby_Exit and link_play.c's exits); cleared
                                                  when the link lobby opens */
    s32 confirmLinkStatus;                     /* +0x3C8: the link status that closed a confirmation
                                                  (MessageBox_Confirm, 0 or less) */
    s32 knockOutFinish[4];                     /* +0x3CC: one count of frames a car, turned into
                                                  a time for the records (race_results.c) */
    u8 unknown_3DC[0x3F8 - 0x3DC];
    s8 menuCursor;                             /* +0x3F8: the front end's menu cursor, the row a
                                                  screen shows chosen (front_end_menus.c); state
                                                  2 sets it from the game's language
                                                  (Language_Open) and Language_Run moves it;
                                                  signed, as both read it */
    u8 pendingCursor;                          /* +0x3F9: the cursor a screen is entered with;
                                                  +0x3F9 to +0x3FD and the stack below are the
                                                  front end's navigation (front_end_navigation.c;
                                                  specs/NFSU2_MODEL_FORMAT.md, "The forced tour") */
    u8 menuScroll;                             /* +0x3FA: the list's window, the screen table's
                                                  byte 6 */
    u8 menuEnd;                                /* +0x3FB: the window's end, the first row not shown
                                                  (the screen table's byte 7) */
    u8 pendingScroll;                          /* +0x3FC: copied to +0x3FA on entry */
    u8 pendingEnd;                             /* +0x3FD: copied to +0x3FB on entry */
    u8 menuRowCount;                           /* +0x3FE: the generic menu's rows in use (screen
                                                  4); the race-event editor's first field on
                                                  screen (setting_screens.c) */
    u8 editorBottom;                           /* +0x3FF: the race-event editor's end, the field
                                                  after its last on screen */
    s8 packageGroup;                           /* +0x400: a row of groupPoints
                                                  (PackageGroup_DrawGauges) */
    u8 unknown_401[0x410 - 0x401];
    u8 menuCursorReset;                        /* +0x410: set by the events list, the
                                                  challenge and circuit menus put their cursor
                                                  on row 0; cleared when state 4 opens */
    s8 screenStarted;                          /* +0x411: set by a front-end screen on its first
                                                  frame (front_end_menus.c) */
    s8 currentScreen;                          /* +0x412: the screen asked for, then shown */
    s8 garageMenu;                             /* +0x413: the garage menu shown (sGarageMenus,
                                                  0x0878D35C), read signed (garage_menu.c) */
    u8 requestedScreen;                        /* +0x414: the front-end screen to open next; 0xFF
                                                  none */
    s8 leftScreen;                             /* +0x415: the screen left, drawn while the fade
                                                  runs */
    s8 changePending;                          /* +0x416: a change of screen is pending;
                                                  FrontEnd_Run reads both signed */
    u8 unknown_417[0x41C - 0x417];
    s8 titleAsLine;                            /* +0x41C: set, a screen's title is drawn with
                                                  Text_DrawLine rather than Text_DrawStyled
                                                  (FrontEnd_DrawString) */
    u8 screenStack[SCREEN_STACK];              /* +0x41D: the screens to go back to */
    u8 cursorStack[SCREEN_STACK];              /* +0x431: their cursors */
    u8 scrollStack[SCREEN_STACK];              /* +0x445: their windows */
    u8 endStack[SCREEN_STACK];                 /* +0x459: their windows' ends */
    u8 stackDepth;                             /* +0x46D */
    u16 groupFirstPart;                        /* +0x46E: the package group's first part
                                                  (package_screen.c) */
    u16 garageMenuFirstRow;                    /* +0x470: the shown garage menu's first
                                                  row in the rows table (garage_menu.c) */
    u16 packageField;                          /* +0x472: the profile field of the package under
                                                  the cursor (package_screen.c); 6 or 7, the
                                                  garage car is drawn by GaragePreview_Update
                                                  (GaragePreview_Draw) */
    u8 levelBefore;                            /* +0x474: the package's level before it is bought */
    u8 levelBought;                            /* +0x475 */
    u16 miniGamePrizePart;                     /* +0x476: the part a mini-game's
                                                  record wins (MiniGame_AwardPart) */
    u8 levelChanged;                           /* +0x478: cleared when the cursor moves; set, B
                                                  puts the package's level back */
    u8 levelsShown;                            /* +0x479: set, the garage menu shows the row
                                                  chosen's levels rather than its rows
                                                  (garage_menu.c) */
    u8 unknown_47A[0x47C - 0x47A];
    s32 garageRowTurn;                         /* +0x47C: the turn the garage's car is shown at
                                                  for the row chosen (garage_menu.c) */
    u16 miniGame;                              /* +0x480: the mini-game the event just run leads
                                                  to */
    u8 garageMode;                             /* +0x482: the garage's panel, a PANEL_ value */
    s8 garageCursor;                           /* +0x483: the row chosen in a car's menu */
    u8 garageStack[0x498 - 0x484];             /* +0x484: the car menu's rows chosen, one a panel
                                                  opened (Garage_Run) */
    u8 garageDepth;                            /* +0x498: the rows kept at garageStack */
    u8 eventsDone[CAREER_MODE_COUNT];            /* +0x499: events finished in each mode, 0xFF for
                                                  none */
    u8 unknown_49E[0x4A0 - 0x49E];
    s32 percentDone;                           /* +0x4A0: the last progress gauge's percentage,
                                                  drawn after it (challenge_menu.c) */
    s32 garageWait;                            /* +0x4A4: the garage's wait between two repeats
                                                  of a held button, -1 when none; above 2, the
                                                  car panel draws no name (Garage_DrawCarPanel) */
    s16 garageDrawnLevel;                      /* +0x4A8: the level the garage's car was last
                                                  drawn with (garage_menu.c) */
    u8 cursorOnNextEvent;                      /* +0x4AA: set, the events list puts its cursor on
                                                  the next event to run; set when the results
                                                  screen goes back to a career event's menu
                                                  (Results_Leave) */
    u8 unknown_4AB;
    struct ProfileHeader header;               /* +0x4AC: the profile header, 64 bytes */
    u32 nibbleShifted;                         /* +0x4EC: a value Profile_PackNibbles
                                                  and its pair leave behind */
    u32 nibbleWork;                            /* +0x4F0: the same, the value before its shift */
    union
    {
        struct MenuRow rows[MENU_ROW_COUNT];   /* the generic menu's rows */
        struct DynoRunState dynoRun;
        struct
        {
            u8 unknown_4F4[0x534 - 0x4F4];
            struct MenuRow rows[5];            /* +0x534: indexed by the cursor; the age screen
                                                  has one, AUDIO two (music, effects) */
        } settings;                            /* the setting screens' rows (setting_screens.c,
                                                  audio_screen.c) */
    } menu;                                    /* +0x4F4 */
    s32 pressureTuningScore;                   /* +0x690 to +0x6A8: Pressure Tuning's numbers,
                                                  set by PressureTuning_Open */
    s32 pressureTuningNeedle;                  /* +0x694 */
    s32 pressureTuningStep;                    /* +0x698: a PRESSURE_TUNING_ stage */
    s32 pressureTuningWait;                    /* +0x69C */
    s32 pressureTuningTime;                    /* +0x6A0 */
    s32 pressureTuningRound;                   /* +0x6A4 */
    s32 pressureTuningTarget;                  /* +0x6A8 */
    s32 pressureTuningBest;                    /* +0x6AC: Pressure Tuning's best +0x690 */
    s32 engineTuningDamage;                    /* +0x6B0: the damage gauge drawn, which follows
                                                  engineTuningDamageTarget by 127 a frame; at
                                                  0x7200 the run ends. Pressure Tuning keeps its
                                                  last shift's score here */
    s32 engineTuningDamageTarget;              /* +0x6B4: 100 more a frame off the road, 0xA00 less
                                                  at each new stretch */
    s32 engineTuningScore;                     /* +0x6B8: the score, in 256ths */
    s32 engineTuningOpening;                   /* +0x6BC: 1 when Engine Tuning opens */
    s32 engineTuningHitFlash;                  /* +0x6C0: 60 frames of red after a hit */
    u32 rulesStarted;                          /* +0x6C4: cleared when a mini-game screen is
                                                  requested */
    s32 engineTuningBest;                      /* +0x6C8: Engine Tuning's best score, compared
                                                  signed (EngineTuning_Run) */
    s32 engineTuningScroll;                /* +0x6CC: 0x5000 when Engine Tuning opens
                                              (EngineTuning_Open) */
    s32 engineTuningStage;                     /* +0x6D0: an ENGINE_TUNING_ stage */
    s32 engineTuningStageWait;                 /* +0x6D4: the frames left in the stage; 80 when
                                                  Engine Tuning opens */
    s32 engineTuningPalette;                   /* +0x6D8 */
    s32 engineTuningSpeed;                     /* +0x6DC: added to +0x6E0 each frame; 0x100 when
                                                  Engine Tuning opens, 32 more a stretch up to
                                                  0x380 */
    s32 engineTuningDistance;                  /* +0x6E0 */
    s32 engineTuningScrollSpeed;               /* +0x6E4: added to +0x6CC each frame; A takes 30,
                                                  B adds 30 */
    s32 engineTuningStretchBanner;             /* +0x6E8: the frames left to show a new stretch's
                                                  banner (20) */
    u8 unknown_6EC[0x6F0 - 0x6EC];
    s32 miniGameResumed;                       /* +0x6F0: set while the two-row pause screen runs;
                                                  a mini-game finding it set redraws itself */
    u32 rulesGame;                             /* +0x6F4: whose rules screen 32 shows, a RULES_
                                                  value */
    s32 nitrousTuningStep;                     /* +0x6F8 to +0x720: Nitrous Tuning's numbers, set
                                                  by NitrousTuning_Open; the first is a
                                                  NITROUS_TUNING_ stage */
    s32 nitrousTuningWait;                     /* +0x6FC */
    s32 nitrousTuningValue;                    /* +0x700 */
    s32 nitrousTuningButton;                   /* +0x704: Nitrous Tuning's button, 1 or 2 */
    s32 nitrousTuningGauge;                    /* +0x708: raised by the buttons pressed
                                                  in turn, falling 2 a frame */
    s32 nitrousTuningRound;                    /* +0x70C: the round, 0 to 7 */
    s32 nitrousTuningCount;                    /* +0x710 */
    s32 nitrousTuningTicks;                    /* +0x714: counted at each draw */
    s32 nitrousTuningFrame;                    /* +0x718 */
    s32 nitrousTuningBest;                     /* +0x71C: Nitrous Tuning's best +0x710 */
    s32 nitrousTuningProgress;                 /* +0x720: the round's progress, full at 0x6F0 */
    u32 keyboardMode;                          /* +0x724: what the keyboard types:
                                                  0 the name, else the town */
    u8 *nameBackup;                            /* +0x728: points at keptName (NameEntry_Open) */
    u8 *nameTyped;                             /* +0x72C: points at the profile's name,
                                                  gProfileName (0x03005530), which state
                                                  3's keyboard types into (name_entry.c) */
    u8 raceMusic;                              /* +0x730: the race's music: 0 one of seven at
                                                  random, else the module less one (race_open.c);
                                                  save byte 0x150 */
    u8 unknown_731[0x734 - 0x731];
    s32 keptMusic;                             /* +0x734: gMusicVolume when AUDIO opened, put
                                                  back by B (audio_screen.c) */
    s32 keptEffects;                           /* +0x738: gEffectsVolume, the same */
    u8 unknown_73C[0x740 - 0x73C];
    u16 keptHud;                               /* +0x740 to +0x74B: the settings when SETTINGS
                                                  opened, put back by B (the SETTINGS frame) */
    u16 keptUnits;                             /* +0x742 */
    u16 unknown_744;
    u16 keptCamera;                            /* +0x746 */
    u16 keptActionCam;                         /* +0x748 */
    u16 keptTransmission;                      /* +0x74A */
    u8 ageBackup;                              /* +0x74C: the age when its screen opened, put
                                                  back by B */
    u8 careerDone;                             /* +0x74D: every event of every mode finished
                                                  ("career done" shown once); bit 1 of a save
                                                  byte lands here */
    u8 careerStarted;                          /* +0x74E: set once the first career's message is
                                                  shown; saved (save_header.c) */
    u8 messageLines;                           /* +0x74F: the lines of a message box's text, its
                                                  width / 182 + 1 (message_box.c) */
    u8 frameWait;                              /* +0x750: set, a frame is waited for when no link
                                                  session is open (link_play.c); set by the
                                                  scene's set-up */
    u8 altEventSounds;                         /* +0x751: the camera is under a roof: eight game
                                                  events take other sounds (Sound_PlayEvent) */
    u8 lastAltEventSounds;                     /* +0x752: altEventSounds as it was the frame
                                                  before; a change plays the covered or
                                                  open sounds and restarts the engine's */
    volatile u8 trackAnimation3On;             /* +0x753: set, a track's animation 3 is switched
                                                  on (TrackPictures_SetThirdFrame); the garage
                                                  shows "????" for the car's name while it is
                                                  set. Volatile: Garage_Open reads it before it
                                                  clears it, as agbcc does for a volatile byte */
    s8 keptCarListRow;                         /* +0x754: the cars' list's row kept (garage.c), read
                                                  signed by Garage_Run */
    u8 racePhase;                              /* +0x755: the race's phase (save spec) */
    u16 distanceAtRace;                        /* +0x756: stats's first counter,
                                                  taken when a race is set up */
    u16 challengeEvent;                        /* +0x758: 1 when the challenge's event list
                                                  starts an event */
    u16 quickRace;                             /* +0x75A: 1, the race was drawn at random (screen
                                                  1) */
    u16 rulesFromEvent;                        /* +0x75C */
    u16 stats[STAT_COUNT];                     /* +0x75E: the PLAYER STATS counters
                                                  (player_stats.c), by the STAT_ indices; the
                                                  distance is compared with 499 to open gate 99 */
    u8 transmission;                           /* +0x772: TRANSMISSION, 0 automatic, 1 manual;
                                                  copied to gRaceControls (0x03005568) */
    u8 unknown_773[0x780 - 0x773];
    s32 firstRecordBefore;                     /* +0x780: the first record before the race
                                                  (Results_Open) */
    u8 raceWon;                                /* +0x784: whether the race just run was won */
    u8 miniGameSaving;                         /* +0x785: set while a mini-game's screen saves */
    u16 savedCurrentCar;                       /* +0x786: the current car as the save keeps it */
};

/* The career's events by game mode: ten bytes at sModeEvents (rom:0x77C2E4),
 * the first event of each mode and how many it has -- 15, 15, 15, 20 and 15,
 * eighty in all (specs/NFSU2_TEXT_AND_EVENTS.md; extract_track.EVENT_INDEX).
 * Two bytes a mode and not a structure: the compiler would round a structure
 * of two bytes up to four, and the code steps by two. */
#define MODE_FIRST_EVENT 0
#define MODE_EVENT_COUNT 1

extern const u8 sModeEvents[CAREER_MODE_COUNT][2];

/* The career's eighty events: fourteen bytes each at sEventRecords
 * (rom:0x78D9D4) (specs/NFSU2_TEXT_AND_EVENTS.md, "The parameters"). Bytes
 * and not a structure: a structure of fourteen bytes would be rounded up to
 * sixteen. */
#define EVENT_RECORD_BYTES 14
#define EVENT_UNLOCK_ENTRY 0
#define EVENT_DIRECTION    1
#define EVENT_LAPS         2
#define EVENT_TRAFFIC      3
#define EVENT_OPPONENTS    4
#define EVENT_TYPE         5    /* one of the EVENT_TYPE_ below */
#define EVENT_HAS_FLAG     6    /* non-zero when the event gives a flag (Event_PickFlag) */
#define EVENT_REWARD_FIELD_A  7 /* a small field of context +0x264 the event raises, 0xFF for
                                   none */
#define EVENT_REWARD_LEVEL_A  8 /* the level it raises it to */
#define EVENT_REWARD_FIELD_B  9
#define EVENT_REWARD_LEVEL_B 10
#define EVENT_REWARD_FLAGS   11 /* flags ORed into context +0x260 (Event_GiveFlagRewards) */

#define EVENT_DRIVE_SCALE    12 /* gDriveScale in the race, less 16 */
#define EVENT_PART_LEVEL     13 /* the level of every part of the opponents' cars
                                   (gForcedPartLevel) */

#define EVENT_TYPE_DRAG        1
#define EVENT_TYPE_DRIFT       2
#define EVENT_TYPE_CIRCUIT     4
#define EVENT_TYPE_TIME_TRIAL  8
#define EVENT_TYPE_LAP_KO      16

extern const u8 sEventRecords[EVENT_COUNT][EVENT_RECORD_BYTES];

/* The race menus' track lists, one a game mode: seven rows of 82 bytes at
 * sTrackMenus (rom:0x77C4EC) (specs/NFSU2_TEXT_AND_EVENTS.md;
 * extract_track.TRACK_MENUS), a count and then that many pairs of a name's
 * string id and a track index. agbcc rounds every structure up to 4 bytes, so
 * the row is packed, and aligned on 2 so that its fields are still read as
 * halfwords; the career's event lists just before it are built the same way
 * (profile_flags.c, struct ModeTexts). */
#define TRACK_MENU_COUNT 7

struct TrackMenuEntry
{
    u16 name;                   /* +0x00: a string id */
    u16 track;                  /* +0x02: an index into the track table, the direction's bit
                                   clear */
};

struct TrackMenu
{
    u16 count;                  /* +0x00 */
    struct TrackMenuEntry tracks[20]; /* +0x02 */
} __attribute__((packed, aligned(2)));

extern const struct TrackMenu sTrackMenus[TRACK_MENU_COUNT];

/* The race modes: the context's gameMode, 0 to 6, and gRaceMode, where a link
 * race has its own (not all of them the mode plus eight). */
enum
{
    MODE_CIRCUIT,
    MODE_SPRINT,                /* in no menu: its results page still reads SPRINT */
    MODE_DRAG,
    MODE_DRIFT,
    MODE_LAP_KNOCKOUT,
    MODE_TIME_TRIAL,
    MODE_FREE_RUN,
    MODE_COUNT,
    MODE_LINK_CIRCUIT = 8,
    MODE_LINK_SPRINT,
    MODE_LINK_DRAG,
    MODE_LINK_LAP_KNOCKOUT,
    MODE_MENU_WORLD = 13        /* the cars shown in the garage */
};

/* gLanguage's values. */
enum
{
    LANGUAGE_ENGLISH,
    LANGUAGE_FRENCH,
    LANGUAGE_ITALIAN,
    LANGUAGE_GERMAN
};

/* gMainPhase's values (main_loop.c). */
enum
{
    MAIN_OPEN_STATE,            /* the state opens once the fade is over */
    MAIN_RUN_STATE,
    MAIN_OPEN_RACE = 4,
    MAIN_RUN_RACE
};

/* The program's states, gState.current: the two tables of state.c open and
 * run them. The numbers left out have no routine. */
enum
{
    STATE_LOGOS,
    STATE_TITLE,
    STATE_LANGUAGE,
    STATE_NAME_ENTRY,
    STATE_FRONT_END_FIRST,      /* the front end at the start, or after the underground
                                   mode's dialogs */
    STATE_UNUSED_5,             /* nothing sets it */
    STATE_RESULTS,
    STATE_CREDITS = 8,
    STATE_GARAGE = 13,
    STATE_EMPTY,                /* its two routines do nothing */
    STATE_PAUSE,                /* the race's pause, and the options opened from it */
    STATE_DIALOGS_OPEN,         /* opens the next one on DIALOG_START */
    STATE_DIALOGS,              /* the underground mode's dialogs, gDialog telling which */
    STATE_LEGAL,
    STATE_FRONT_END,            /* the front end, opened on the context's requested screen */
    STATE_FRONT_END_BACK,       /* the same, with the cursor kept for that screen */
    STATE_UNDERGROUND_TITLE = 25,
    STATE_COUNT
};

/* The program's state machine (specs/NFSU2_MODEL_FORMAT.md, section 8dw). */
extern u32 gMainPhase;   /* 0x030059D0: the main loop's phase */
/* The program's state at gState (0x03006080) (specs/NFSU2_MODEL_FORMAT.md,
 * 8dw). */
struct ProgramState
{
    u8 current;         /* +0x00: the state, an index into the two routine tables */
    u8 next;            /* +0x01: the state Main_Loop sets when the current one's runner answers 0
                           (State_GetNext); 0xFF after State_Set */
    u8 stage;           /* +0x02: the logos' stage (logos.c); 0xFF after Logos_Open, so the
                           first frame steps to stage 0 */
    u8 unknown_03;
    s16 timer;          /* +0x04: the frames states 0 and 2 count (logos.c, language.c); cleared by
                           Language_Open, 480 after Logos_Open */
    u8 unknown_06[0x08 - 0x06];
    s32 drawnColumn;    /* +0x08: the cursor's column where it was last drawn (name_entry.c) */
    s32 drawnRow;       /* +0x0C: and its row; +0x08 to +0x12 cleared when a screen with a
                           cursor opens (the name entry, Engine Tuning, the mini-games) */
    s16 cursorColumn;   /* +0x10: the name entry's cursor, a key's column (0 to 9) */
    s16 cursorRow;      /* +0x12: and its row (0 to 4, the last the three wide keys) */
    s16 step;           /* +0x14: the screen handlers' own step: 0 to set up, 0 to 2 to run */
    s16 unusedAfterStep; /* +0x16: cleared with it by the four screens that clear it; read by
                            nothing */
};
extern struct ProgramState gState;

#define NO_STATE 0xFF           /* gState.next once the state is set, and no stage yet */


/* The mini-games, in the order of the MINI GAMES screen and of the career's
 * bonus events. */
enum
{
    MINI_GAME_ENGINE,
    MINI_GAME_NITROUS,
    MINI_GAME_DYNO,
    MINI_GAME_PRESSURE,
    MINI_GAME_COUNT
};

/* The stages of each mini-game (engineTuningStage, nitrousTuningStep,
 * dynoRun.state, pressureTuningStep). The screen that shows a game's rules and
 * best score uses the same word: it leaves AGAIN, or DONE, to start the game. */
enum
{
    ENGINE_TUNING_COUNTDOWN,
    ENGINE_TUNING_RUNNING,
    ENGINE_TUNING_OVER,         /* ENGINE BLOWN shown */
    ENGINE_TUNING_AGAIN
};

enum
{
    NITROUS_TUNING_WAITING,
    NITROUS_TUNING_PUMPING,
    NITROUS_TUNING_LEFT,        /* left from its rules; no stage of the game */
    NITROUS_TUNING_OVER_LIMIT,  /* OVER LIMIT shown, the game lost */
    NITROUS_TUNING_DONE,        /* the last round over */
    NITROUS_TUNING_TANK_EMPTY   /* TANK EMPTY shown, between two rounds */
};

enum
{
    DYNO_RUN_WAITING,
    DYNO_RUN_RUNNING,
    DYNO_RUN_OVER,              /* GAME OVER shown */
    DYNO_RUN_AGAIN
};

enum
{
    PRESSURE_TUNING_WAITING,
    PRESSURE_TUNING_COUNTDOWN,
    PRESSURE_TUNING_RISING,     /* the needle rises until A */
    PRESSURE_TUNING_HIT,
    PRESSURE_TUNING_FALLING,    /* the needle falls back, the next round begins */
    PRESSURE_TUNING_MISSED,     /* the game is lost */
    PRESSURE_TUNING_DONE        /* the last round over */
};

typedef u8 bool8;
typedef u32 bool32;   /* a truth value the code passes on without narrowing it */
#define TRUE 1
#define FALSE 0
#define NULL ((void *)0)

extern struct Context *gContext;

#define CAR_COUNT 18

/* One car of the table at sCarMenuNames (rom:0x78DE34)
 * (specs/NFSU2_SAVE_FORMAT.md: 18 records of 8 bytes;
 * read_mesh_namers.CAR_LOCKS). */
struct CarRecord
{
    u32 name;           /* +0: its name, a string id */
    u16 price;          /* +4: in points */
    u8 ladderGate;      /* +6: what the career must have reached to unlock the car */
    u8 isNfsCar;        /* +7: 1 for an NFS car (cars 0, 4, 7, 9, 13): the garage blinks
                           string 0x11F (NFS) by it, the career opens it with 0x120 */
};

extern const struct CarRecord sCarMenuNames[CAR_COUNT];

/* A car's looks: the first fields of its profile's partLevels. */
enum
{
    LOOK_FRONT_BUMPER,
    LOOK_REAR_BUMPER,
    LOOK_SIDE_SKIRT,
    LOOK_SPOILER,
    LOOK_RIMS,
    LOOK_VINYL,
    LOOK_PAINT,
    LOOK_TINT,
    LOOK_HOOD_SCOOP,
    LOOK_ROOF_SCOOP,
    LOOK_NEON,
    LOOK_COUNT
};

/* One part or one look on sale: 12 bytes (shop.c, career_progress.c). */
struct SaleRecord
{
    u32 name;           /* +0: its name, a string id */
    u16 unusedValue;    /* +4: 350, 250 or 100 by its place in its group; read by nothing */
    u8 points;          /* +6: what it adds to its performance group (Performance_SumGroup) */
    u8 gate;            /* +7: the level of the catalogue that opens it */
    u8 profileField;    /* +8: the field of the car's profile that keeps its levels */
    u8 kind;            /* +9: 1 to 4 for a look: which word follows its name when it opens */
    u8 unusedChoices;   /* +0xA: how many choices it opens; read by nothing */
    u8 unknown_B;       /* +0xB: 0 */
};

/* The groups of performance packages, in the PERFORMANCE screen's order. */
enum
{
    PACKAGES_EXHAUST,
    PACKAGES_ENGINE,
    PACKAGES_DRIVETRAIN,
    PACKAGES_CHASSIS,
    PACKAGES_TIRES,
    PACKAGES_TURBO,
    PACKAGES_SUSPENSION,
    PACKAGES_BRAKES,
    PACKAGES_CONTROLS,
    PACKAGES_NITROUS,
    PACKAGES_COUNT
};

/* A group of performance packages, 12 bytes. Its packages are the sale
 * records firstPart on, levels rows of count; the one after them is the prize
 * of the group's mini-game. */
struct PackageGroup
{
    u32 name;           /* +0: a string id */
    u16 firstPart;      /* +4: its first part in sPartsForSale */
    u8 count;           /* +6: the packages of a level */
    u8 levels;          /* +7 */
    u8 hasPrize;        /* +8: set, the row after the packages is the mini-game's prize */
    u8 unknown_9[3];
};

extern const struct PackageGroup sPackageGroups[];  /* a mini-game has its group's number */
extern const struct SaleRecord sPartsForSale[];     /* the parts; a level's names follow its name */

/* One car as the player has built it: 51 bytes, eighteen of them behind
 * gCarProfiles (specs/NFSU2_SAVE_FORMAT.md). Packed: the compiler rounds a
 * plain structure up to a word, and the code steps by 51. */
struct CarProfile
{
    u8 unknown_00;
    s8 partLevels[11];  /* +1: one a part slot, graded by Car_GradeParts but for slots 6 and 7;
                           slot 6 (+7) is set from a table of one byte a car in a new profile */
    u8 unknown_0C;
    s8 packageLevels[PROFILE_NIBBLE_COUNT]; /* +0xD: one a kind of package, 0 to 3 (Career_GradeCar
                                               reads the first nine), or 0 and 1 for the ten
                                               that are a mini-game's prize */
} __attribute__((packed));

extern struct CarProfile *gCarProfiles;
extern s32 gCurrentCar;         /* 0x030058F8 */
#define FIRST_CAR 6             /* the car a new profile starts with */
#define GARAGE_CAR 14           /* the underground mode's car, whatever its shape */
#define NO_EVENTS 0xFF          /* eventsDone of a mode with no event open */

/* The times and scores to beat, behind gRecords: 108 words in three
 * tables, the last one a record an event (specs/NFSU2_SAVE_FORMAT.md, the
 * records block). */
#define RECORDS_FIRST  0        /* twelve words */
#define RECORDS_SECOND 12       /* sixteen words */
#define RECORDS_EVENTS 28       /* one word an event */

extern s32 *gRecords;                   /* 0x03005960 */

extern s32 gLanguage;                   /* 0x030057B0: 0 English, 1 French, 2 Italian, 3 German
                                           (specs/NFSU2_MODEL_FORMAT.md §8eg and state 18's
                                           pictures); signed: Credits_Run's switch on it compares
                                           with ble */
extern s32 gMusicVolume;                /* 0x0300595C (specs/NFSU2_AUDIO.md); signed: its
                                           product is capped with a signed compare */
extern s32 gEffectsVolume;              /* 0x0300554C (specs/NFSU2_AUDIO.md) */

/* What Car_GetLockState answers. */
#define CAR_LOCKED    1
#define CAR_OWNED     2
#define CAR_AVAILABLE 3   /* unlocked and not bought */

#endif /* GUARD_GLOBAL_H */
