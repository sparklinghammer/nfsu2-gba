/* The underground mode's way in and out, the career kept apart from it, and its save
 * (augmented build only; scripts/build_augmented.py).
 *
 * The cartridge has the mode's dialogs, races, draws and prizes (underground_screens.c and
 * its neighbours, new_game.c, event_prizes.c), but nothing that leads to them. EXTRAS opens
 * them here; the player's name is the profile's, and the car the career's own.
 *
 * The mode writes over what the career keeps: the points, the difficulty, the player's
 * statistics and the records. All of it is put away when the mode opens, and put back when
 * it is left, when its player goes to the garage, and around every save.
 *
 * Its own game is written on the save chip after the career's 64 blocks, which the 4 Kbit
 * chip of the cartridge does not have. Chip_Choose therefore looks for a 64 Kbit one, and
 * without it leaves the save as it was: the mode is then kept while the console is on. */
#include "global.h"
#include "career.h"
#include "cars.h"
#include "front_end.h"
#include "game_state.h"
#include "gba_registers.h"
#include "fixed_math.h"
#include "message_box.h"
#include "menu_common.h"
#include "pictures.h"
#include "race.h"
#include "race_data.h"
#include "routine_tables.h"
#include "screens.h"
#include "sound.h"
#include "sound_driver.h"
#include "text.h"
#include "text_ids.h"
#include "link_serial.h"
#include "underground.h"

#define RECORD_WORDS        108         /* behind gRecords */

#define NEW_GAME_POINTS     10000       /* as NewGame_Start's */
#define CHALLENGE_ODDS      3
#define NAME_LETTERS        9
#define TRACK_REVERSED      1           /* added to a track's record */

#define SAVE_BLOCKS         63          /* the career's, of eight bytes */
#define EEPROM_64KBIT       64
#define IE_DURING_SAVE      0xFF5A      /* as save_io.c's */
#define SETTLE_FRAMES       30
#define LAST_BLOCK          1023        /* the 64 Kbit chip's */

#define GAME_AT             0x110       /* in the context: the mode's state as last kept */
#define GAME_BLOCKS         25
#define SLOT_AT(slot)       (64 + 32 * (slot))      /* two, written in turn */
#define SLOT_MARK           0x5547
#define READ_TRIES          3

struct SlotHead
{
    u16 mark;
    u16 sequence;                       /* the higher one is the last */
    u32 sum;
};

void VBlankIntrWait(void);
void Draws_Pack(void);
void Draws_Unpack(void);
void Draws_MakeRow(void);
void Random2_Seed(u32 seed);
void Ug_DrawStart(struct World *world, bool32 kept, s32 row);
extern s32 gSaving;
extern const char *const sOpponentNames[];

/* ---- the career put away */

/* Goes over what the mode and the career both write. */
static void Career_Go(void (*step)(u16 *live, u16 *kept))
{
    u16 *kept = UNDERGROUND->kept;
    s32 i;

    for (i = 0; i < 2; i++)
        step((u16 *)&gContext->points + i, kept++);
    for (i = 0; i < 2; i++)
        step((u16 *)&gDifficulty + i, kept++);
    step(&gContext->distanceAtRace, kept++);
    for (i = 0; i < STAT_COUNT; i++)
        step(&gContext->stats[i], kept++);
    for (i = 0; i < 2 * RECORD_WORDS; i++)
        step((u16 *)gRecords + i, kept++);
}

static void Step_Keep(u16 *live, u16 *kept)
{
    *kept = *live;
}

static void Step_PutBack(u16 *live, u16 *kept)
{
    *live = *kept;
}

static void Step_Exchange(u16 *live, u16 *kept)
{
    u16 value = *live;

    *live = *kept;
    *kept = value;
}

/* ---- the chip */

/* Whether the career's save reads well on the chip as it is configured. */
static bool32 Chip_HasSave(void)
{
    u8 data[8];
    u32 sum = SUM_KEY;
    s32 block;
    s32 i;

    for (block = 0; block < SAVE_BLOCKS; block++)
    {
        if (Eeprom_ReadBlock(block, (u16 *)data) != 0)
            return FALSE;
        if (block < SAVE_BLOCKS - 1)
            for (i = 0; i < 8; i++)
                sum += data[i];
    }
    /* the last block: four bytes more, then the sum */
    for (i = 0; i < 4; i++)
        sum += data[i];
    return sum == *(u32 *)(data + 4);
}

/* In place of Save_Load's Eeprom_Configure, with the interrupts already off. The chip of 64
 * Kbit is asked for with fourteen bits of address, the one of 4 Kbit with six: the career's
 * save reads well with the right one alone. A chip without a save is tried by writing its
 * last block; Eeprom_WriteBlock reads it back. */
u16 Chip_Choose(u16 size)
{
    static const u16 sTrial[4] = { 0x5547, 0x1D2C, 0x93B1, 0x6E08 };
    u16 last[4];
    s32 try;

    UNDERGROUND->open = FALSE;
    UNDERGROUND->atGarage = FALSE;
    UNDERGROUND->sequence = 0;
    UNDERGROUND->slot = 1;
    UNDERGROUND->smallChip = FALSE;
    gContext->savedValid = 0;
    for (try = 0; try < READ_TRIES; try++)
    {
        Eeprom_Configure(EEPROM_64KBIT);
        if (Chip_HasSave())
        {
            /* mGBA takes the chip for a small one, and may keep 512 bytes of it, until a
             * block past those is asked for */
            Eeprom_ReadBlock(LAST_BLOCK, last);
            return 0;
        }
        Eeprom_Configure(size);
        if (Chip_HasSave())
        {
            UNDERGROUND->smallChip = TRUE;
            return 0;
        }
    }
    Eeprom_Configure(EEPROM_64KBIT);
    if (Eeprom_WriteBlock(LAST_BLOCK, (u16 *)sTrial) != 0)
    {
        Eeprom_Configure(size);
        UNDERGROUND->smallChip = TRUE;
    }
    return 0;
}

/* In place of Save_Write's Eeprom_Configure: the chip chosen at the start is kept. */
u16 Chip_Keep(u16 size)
{
    return 0;
}

/* In place of Save_Write's Save_Pack: the career as it was when the mode opened. */
void Ug_PackCareer(u8 *image)
{
    if (IN_UNDERGROUND)
    {
        Career_Go(Step_Exchange);
        Save_Pack(image);
        Career_Go(Step_Exchange);
    }
    else
        Save_Pack(image);
}

/* ---- the mode's game on the chip */

static u32 Game_Sum(u32 sequence)
{
    const u8 *data = (u8 *)gContext + GAME_AT;
    u32 sum = SUM_KEY + sequence;
    s32 i;

    for (i = 0; i < GAME_BLOCKS * 8; i++)
        sum = sum * 3 + data[i];
    return sum;
}

/* The kept game written in the slot that does not hold the last one, its head at the end: a
 * console switched off meanwhile still has the game before. */
static bool32 Game_WriteSlot(void)
{
    struct SlotHead head;
    s32 slot = UNDERGROUND->slot ^ 1;
    u16 *data = (u16 *)((u8 *)gContext + GAME_AT);
    s32 i;

    for (i = 0; i < GAME_BLOCKS; i++)
        if (Eeprom_WriteBlock(SLOT_AT(slot) + 1 + i, data + 4 * i) != 0)
            return FALSE;
    head.mark = SLOT_MARK;
    head.sequence = UNDERGROUND->sequence + 1;
    head.sum = Game_Sum(head.sequence);
    if (Eeprom_WriteBlock(SLOT_AT(slot), (u16 *)&head) != 0)
        return FALSE;
    UNDERGROUND->slot = slot;
    UNDERGROUND->sequence = head.sequence;
    return TRUE;
}

static bool32 Game_ReadSlot(s32 slot, struct SlotHead *head)
{
    s32 try;
    s32 i;

    for (try = 0; try < READ_TRIES; try++)
    {
        for (i = 0; i < GAME_BLOCKS; i++)
            Eeprom_ReadBlock(SLOT_AT(slot) + 1 + i, (u16 *)((u8 *)gContext + GAME_AT) + 4 * i);
        if (head->sum == Game_Sum(head->sequence))
        {
            UNDERGROUND->slot = slot;
            UNDERGROUND->sequence = head->sequence;
            return TRUE;
        }
    }
    return FALSE;
}

/* The last game kept read from the chip, or the one before when that one is damaged. */
static bool32 Game_ReadLast(void)
{
    struct SlotHead heads[2];
    s32 last;
    s32 i;

    for (i = 0; i < 2; i++)
        Eeprom_ReadBlock(SLOT_AT(i), (u16 *)&heads[i]);
    last = heads[1].mark == SLOT_MARK
           && (heads[0].mark != SLOT_MARK || (s16)(heads[1].sequence - heads[0].sequence) > 0);
    for (i = 0; i < 2; i++)
    {
        if (heads[last].mark == SLOT_MARK && Game_ReadSlot(last, &heads[last]))
            return TRUE;
        last ^= 1;
    }
    gContext->savedValid = 0;
    return FALSE;
}

/* One of the two, with what Save_Write does around it for the chip's timing. */
static bool32 Chip_Do(bool32 (*work)(void))
{
    void (*serial)(void) = gInterruptHandlers.serial;
    s32 music = gMusicPlaying;
    u32 enabled;
    bool32 done;
    s32 i;

    if (UNDERGROUND->smallChip)
        return FALSE;
    for (i = 0; i < SETTLE_FRAMES; i++)
        VBlankIntrWait();
    gSaving = 1;
    Sound_Mute();
    enabled = REG_IE;
    REG_IME = 0;
    REG_IE = enabled & IE_DURING_SAVE;
    REG_IME = 1;
    done = work();
    REG_IME = 0;
    REG_IE = enabled;
    REG_WAITCNT = WAITCNT_GAME;
    gInterruptHandlers.serial = serial;
    REG_IME = 1;
    gSaving = 0;
    Sound_RestartDriver();
    Music_Request(music);
    Effects_RefreshVolume();
    Music_RefreshVolume();
    return done;
}

/* ---- the game kept and taken back */

/* The game has just ended: Events_PrepareAfterRace opens its last message, then keeps it. */
static bool32 Game_IsOver(void)
{
    return gDialog == DIALOG_MESSAGE && gMessageText == 1;
}

/* In place of Underground_KeepState: the career's save is left alone, and a game that has
 * ended is not kept, where the cartridge sets savedValid again. */
void Ug_KeepState(void)
{
    struct Context *context = gContext;
    s32 i;

    context->savedValid = !Game_IsOver();
    context->savedSeed = context->randomSeed;
    context->saved03C = context->raceDone;
    context->savedLevel = context->level;
    context->savedChallenge = context->rivalChallenge;
    context->savedEventSlotCount = context->eventSlotCount;
    context->savedCounts = context->underground[0];
    context->saved039 = context->lastPlaceLosses;
    for (i = 0; i < 8; i++)
        context->savedEventSlots[i] = context->eventSlots[i];
    for (i = 0; i < 20; i++)
        context->savedRivals[i] = context->rivals[i];
    Draws_Pack();
    RecordedBits_Clear();
    Chip_Do(Game_WriteSlot);
}

/* In place of Save_DeleteCurrentGame, which also cleans the garage's car. */
void Ug_DeleteGame(void)
{
    gContext->savedValid = 0;
    Chip_Do(Game_WriteSlot);
}

/* The last game kept is looked for first: its number is only known once the mode has been
 * opened, and a lower one would leave that game the last. */
static bool32 Game_Erase(void)
{
    Game_ReadLast();
    gContext->savedValid = 0;
    return Game_WriteSlot();
}

/* In place of Profile_Delete's Profile_Reset: DELETE ALL GAME DATA takes this one too. */
void Ug_ResetProfile(void)
{
    gContext->savedValid = 0;           /* a small chip does no work */
    Chip_Do(Game_Erase);
    Profile_Reset();
}

static void Player_SetName(void)
{
    static const char sNoName[] = "PLAYER";
    const char *name = gProfileName[0] != 0 ? (const char *)gProfileName : sNoName;
    s32 i;

    for (i = 0; i < NAME_LETTERS - 1 && name[i] != 0; i++)
        PLAYER_NAME[i] = name[i];
    for (; i < NAME_LETTERS; i++)
        PLAYER_NAME[i] = 0;
}

/* What Underground_RestoreState gives back, but the career's save, car and garage. */
static void Game_Restore(void)
{
    struct Context *context = gContext;
    s32 i;

    context->randomSeed = context->savedSeed;
    Random2_Seed(gFramePhase * 1234);       /* not the seed kept: the nights would come again */
    context->raceDone = context->saved03C;
    context->level = context->savedLevel;
    context->previousLevel = context->level;
    context->highestLevel = context->level;
    context->rivalChallenge = context->savedChallenge;
    context->eventSlotCount = context->savedEventSlotCount;
    context->underground[0] = context->savedCounts;
    context->lastPlaceLosses = context->saved039;
    for (i = 0; i < 8; i++)
        context->eventSlots[i] = context->savedEventSlots[i];
    for (i = 0; i < 20; i++)
        context->rivals[i] = context->savedRivals[i];
    Draws_Unpack();
    RecordedBits_Rewind();
    Player_SetName();
}

/* What a game starts or goes on with, whatever the races before it left. */
static void Game_Prepare(void)
{
    gContext->challengeOdds = CHALLENGE_ODDS;
    gContext->backFromRace = 0;
    gContext->freeRace = 0;
    gContext->forcedLoss = 0;
    gRivalChallengesInARow = 0;
}

/* In place of UndergroundIntro_Run's NewGame_Start: the same game, without the garage's
 * car wiped, nor the visit to the garage that would follow. */
s32 Ug_StartGame(void)
{
    s32 i;

    gContext->randomSeed = gFramePhase * 1234;
    Random2_Seed(gContext->randomSeed);
    gContext->points = NEW_GAME_POINTS;
    for (i = 0; i < 4; i++)
    {
        gContext->raceCounts[i][0] = 0;
        gContext->raceCounts[i][1] = 0;
    }
    Draws_MakeRow();
    gContext->level = 0;
    gContext->previousLevel = 0;
    gContext->highestLevel = 0;
    gContext->eventSlotCount = 0;
    Game_Prepare();
    Player_SetName();
    gExitCode = 0;
    gScreenFade = 0;
    gDialog = DIALOG_MENU;
    gDialogEntered = 0;
    Ug_KeepState();
    return 0;
}

/* ---- the dialogs */

/* In place of UndergroundStart_Run: CREATE NEW goes to the introduction, not to the name's
 * entry, which would start the console afresh. */
s32 Ug_RunStart(struct World *world)
{
    if (gDialogEntered == 0)
    {
        gDialogEntered = 1;
        /* the game in memory is the last one kept, if the console has had one */
        gDialogFirstRow = gContext->savedValid == 1
                          || (Chip_Do(Game_ReadLast) && gContext->savedValid == 1);
        gDialogRow = gDialogFirstRow;
    }
    if (gScreenFade != 0)
        gKeysPressed = 0;
    Ug_DrawStart(world, gDialogFirstRow, gDialogRow);
    if (gKeysPressed & BUTTON_A)
    {
        if (gDialogRow == 0 && gDialogFirstRow
            && MessageBox_Confirm(TEXT_DELETE_CURRENT_GAME, TEXT_DELETE_CURRENT_GAME1, NULL,
                                  BOX_FILL, BOX_COLOUR, BOX_COLOUR, 0) == 0)
            return 0;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        if (gDialogRow == 0)
            gDialog = DIALOG_INTRO;
        else
        {
            Game_Restore();
            Game_Prepare();
            gDialog = DIALOG_MENU;
        }
        gDialogEntered = 0;
        gDialogRow = 0;
    }
    else if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        return 1;
    }
    else if ((gKeysPressed & BUTTON_UP) && gDialogRow == 1)
    {
        gDialogRow = 0;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    else if ((gKeysPressed & BUTTON_DOWN) && gDialogRow == 0 && gDialogFirstRow)
    {
        gDialogRow = 1;
        Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}

/* In place of UndergroundMenu_Run's Event_CanAffordAny: a rival's challenge that the player
 * cannot pay gives a free race. The cartridge takes the fee all the same, and the points
 * then go below nothing, which is four thousand million. */
bool32 Ug_CanAfford(void)
{
    if (gContext->rivalChallenge && gContext->points < Event_GetFee(gContext->gameMode))
        return FALSE;
    return Event_CanAffordAny();
}

/* In place of UndergroundMenu_Run's Events_PrepareAfterRace: the first list won leads back
 * to the menu, not to the start. */
void Ug_GoToNextNight(void)
{
    Events_PrepareAfterRace();
    if (gDialog == DIALOG_MESSAGE && gMessageText == 0)
        gDialogScratchB = DIALOG_MENU;
}

/* In place of FeeScreen_Run's Reward_CountUnlocked, which is empty: after a drift the score
 * to beat stood for a reward. */
void Ug_CountRewards(s32 lead, s8 *first, s8 *last, s8 *count, u32 *text, u32 *shown,
                     s32 *message)
{
    *shown = 0;
}

/* In place of Results_Run's Results_TurnPage: no second page, whose RESTART, NEW EVENT and
 * QUIT would all lead to the night's board. */
s32 Ug_TurnPage(struct World *world, s32 step)
{
    if (IN_UNDERGROUND && step > 0)
    {
        gResultsCursor = RESULTS_LINE_LEAVE;
        return 0;
    }
    return Results_TurnPage(world, step);
}

/* In place of Event_SetUpRace's CarList_GetTradedCarRow: the career's car. The way and the
 * traffic that were drawn for the night are set too: the cartridge draws them, and then
 * races with what the race before left. The distance is the career's again after the mode:
 * the results page must not promise the car of the 500 miles.
 *
 * What every other race sets and the mode's do not is set as for a custom race: the
 * opponents' strength, CATCH UP, the makers' editor out of use, and the way that the race
 * before ended, which the results page reads. A rival's challenge asks for three laps in a
 * sprint, which has no row for them. */
s32 Ug_SetUpRace(void)
{
    gDriveScale = CUSTOM_DRIVE_SCALE;
    gForcedPartLevel = CUSTOM_PART_LEVEL;
    gCatchUpOption = 0;
    gSettings[SETTING_TUNING] = 1;
    gContext->racePhase = 0;
    if (gContext->gameMode == MODE_SPRINT)
        gContext->raceLaps = 1;
    gContext->distanceAtRace = GATE_DISTANCE + 1;
    gCircuitRecord += gContext->raceDirection ? TRACK_REVERSED : 0;
    gScene = sTracks[gCircuitRecord].scene;
    gTrackGroup = sTracks[gCircuitRecord].group;
    gTrafficLevel = gContext->raceTraffic;
    return gContext->savedCurrentCar;
}

/* In place of Results_DrawFinishTable's Text_DrawLine for an opponent: the rivals' names. */
void Ug_DrawOpponent(s32 style, u32 text, s32 x, s32 y, s32 align, s32 colour)
{
    s32 i;

    if (IN_UNDERGROUND)
        for (i = 0; i < 3; i++)
            if (text == (u32)sOpponentNames[i])
            {
                text = (u32)gContext->raceNames[i];
                break;
            }
    Text_DrawLine(style, text, x, y, align, colour);
}

/* ---- in and out */

/* SCREEN_UNDERGROUND's routine: the front end closed, and the mode's dialogs opened. */
s32 Ug_OpenMode(struct World *world)
{
    if (gContext->changePending || gScreenFade != 0)
        return 0;
    Career_Go(Step_Keep);
    UNDERGROUND->open = TRUE;
    UNDERGROUND->atGarage = FALSE;
    gContext->careerRace = 0;
    gContext->quickRace = 0;
    gContext->challengeEvent = 0;
    gDialogToOpen = DIALOG_START;
    Screen_Close(world);
    Context_ResetStack();
    gContext->currentScreen = SCREEN_MAIN_MENU;
    gContext->requestedScreen = SCREEN_MAIN_MENU;
    gContext->screenStarted = 0;
    State_Set(STATE_DIALOGS);
    return 0;
}

/* STATE_FRONT_END_FIRST's opener, which the dialogs leave for: the career put back. */
s32 Ug_OpenFirst(struct World *world)
{
    if (UNDERGROUND->open)
    {
        Career_Go(Step_PutBack);
        UNDERGROUND->open = FALSE;
        gGarageCar = gCurrentCar = gContext->savedCurrentCar;
        gDragControls = 0;                  /* no other screen shows or changes them */
        gDialogToOpen = DIALOG_NONE;        /* else a race would come back to the dialogs */
        gContext->currentScreen = SCREEN_MAIN_MENU;
        gContext->menuCursor = 0;
        gContext->menuScroll = 0;
        gContext->menuEnd = 6;
        gContext->screenStarted = 0;
    }
    return FrontEnd_OpenFirst(world);
}

/* DIALOG_CUSTOMIZE's routine: the career's garage, with its points. The cartridge's two rows
 * lead to a shop that sells nothing and to a state that does nothing. */
s32 Ug_RunCustomize(struct World *world)
{
    if (gScreenFade == 0 && gExitCode == 0)
    {
        Career_Go(Step_Exchange);
        UNDERGROUND->atGarage = TRUE;
        gContext->requestedScreen = SCREEN_MAIN_MENU;
        gContext->garageMode = PANEL_LIST;
        gExitCode = EXIT_DIALOGS_TO_GARAGE;
        gScreenFade = FADE_OUT;
    }
    Ug_DrawBackground(world, 1);
    return 0;
}

/* Whether the front end opens because the mode's player leaves the garage. */
static bool32 IsBackFromGarage(void)
{
    return UNDERGROUND->open && UNDERGROUND->atGarage
           && gContext->requestedScreen == SCREEN_MAIN_MENU;
}

static s32 Dialogs_ComeBack(struct World *world)
{
    UNDERGROUND->atGarage = FALSE;
    Career_Go(Step_Exchange);
    Context_ResetStack();
    gDialogToOpen = DIALOG_MENU;
    gState.current = STATE_DIALOGS;
    Music_Request(MUSIC_TITLE);
    return Dialogs_Open(world);
}

/* STATE_FRONT_END's and STATE_FRONT_END_BACK's openers. */
s32 Ug_OpenScreen(struct World *world)
{
    if (IsBackFromGarage())
        return Dialogs_ComeBack(world);
    return FrontEnd_OpenScreen(world);
}

s32 Ug_OpenBack(struct World *world)
{
    if (IsBackFromGarage())
        return Dialogs_ComeBack(world);
    return FrontEnd_OpenBack(world);
}
