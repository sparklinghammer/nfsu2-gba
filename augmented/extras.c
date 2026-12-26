/* EXTRAS, the main menu's seventh row (augmented build only; scripts/build_augmented.py):
 * a switch for each content that this build brings back, the makers' juke box and sound
 * test, everything opened at once, and the way to the makers' event editor.
 *
 * The main menu can show a seventh row, which opens the event editor, but its flag is
 * always 0: features.json sets it, names the row, and puts Extras_Run in the editor's place
 * in the table of screens. The editor goes to SCREEN_CREDITS, which nothing opens (editor.h).
 *
 * The switches are kept in six bytes of the save that the game neither writes nor reads
 * (struct SaveImage's unknown_152): a mark, then four bits each. The cartridge itself
 * accepts such a save and clears them. The song is the cartridge's own setting, raceMusic,
 * which it saves and never lets the player choose. */
#include "global.h"
#include "career.h"
#include "front_end.h"
#include "game_state.h"
#include "link_exchange.h"
#include "menu_common.h"
#include "pictures.h"
#include "race.h"
#include "save.h"
#include "screens.h"
#include "sound.h"
#include "text.h"
#include "text_ids.h"
#include "extras.h"
#include "editor.h"
#include "options.h"                    /* build_augmented.py's: RAIN_FIRST */

#define SAVE_MARK_AT        0x152
#define SAVE_MARK           0xA7
#define SAVE_SUM_AT         0x1F4
#define SAVE_SUM_SALT       0xBADDC0DE

#define EVENT_POINTS        8           /* sModeWinPoints, the same for every mode */
#define MOST_POINTS         1023        /* the save's ten bits */

#define LABEL_WIDE          0x100       /* a label of this file's, not a TEXT_ number */

#define MENU_ROWS_SHOWN     6
#define ARROW_X             (MENU_X - 16)
#define ARROW_UP_Y          0x1C
#define ARROW_DOWN_Y        0x76
#define VALUE_X             144

#define SONGS               8           /* RANDOM, then the seven */
#define LAST_SOUND          29
#define FIRST_EMPTY_SOUND   17          /* 17 to 19 hold nothing */
#define LAST_EMPTY_SOUND    19

void UnlockAll_Run(void);
void Sound_SilenceEffects(void);
extern const u32 sUnusedSongTexts[SONGS];

/* What a row does. */
enum
{
    ROW_SWITCH,                         /* place: EXTRA_* */
    ROW_SONG,
    ROW_SOUND,
    ROW_UNLOCK,
    ROW_SCREEN                          /* place: the screen that A opens */
};

struct ExtraRow
{
    u16 label;                          /* a TEXT_ number, as the game's menus, or LABEL_WIDE */
    u8 kind;
    u8 place;
    u8 values;                          /* a switch's, how many */
    const u16 *texts;                   /* and their names */
    const char *const *own;             /* the label, by language, when the game has no word */
};

static const u16 sRainTexts[] =
{
    TEXT_HUD_OFF, TEXT_TRAFFIC_LIGHT, TEXT_TRAFFIC_HEAVY, TEXT_RANDOM
};
static const u16 sSwitchTexts[] = { TEXT_HUD_OFF, TEXT_HUD_ON };
static const u16 sDifficultyTexts[] =
{
    TEXT_DIFFICULTY_OPTION2,
    TEXT_DIFFICULTY_OPTION1,
    TEXT_DIFFICULTY_OPTION3,
};
static const u16 sTrafficTexts2[] = { TEXT_DIFFICULTY_NORMAL, TEXT_TRAFFIC_OPTION3 };

/* This build's own words: English, French, Italian, German (gLanguage). */
static const char *const sNewSounds[] =
{
    "NEW SOUNDS", "NOUVEAUX SONS", "NUOVI SUONI", "NEUE SOUNDS"
};
static const char *const sStreetMap[] =
{
    "STREET MAP", "PLAN DES RUES", "MAPPA STRADE", "STRASSENPLAN"
};
static const char *const sTunnelEcho[] =
{
    "TUNNEL ECHO", "ECHO TUNNELS", "ECO TUNNEL", "TUNNEL-ECHO"
};
static const char *const sSurvival[] =
{
    "SURVIVAL", "SURVIE", "SOPRAVVIVENZA", "\xDC""BERLEBEN"
};
static const char *const sCarGrade[] =
{
    "CAR GRADE", "NOTE VOITURE", "VOTO AUTO", "AUTO-NOTE"
};
static const char *const sStreetProps[] =
{
    "STREET PROPS", "DECOR DES RUES", "ARREDO STRADE", "STRASSENDEKO"
};
static const char *const sUnlockAll[] =
{
    "UNLOCK ALL", "TOUT DEBLOQUER", "SBLOCCA TUTTO", "ALLES \xD6""FFNEN"
};

static const struct ExtraRow sRows[] =
{
    { TEXT_WEATHER_RAIN, ROW_SWITCH, EXTRA_RAIN, 4, sRainTexts, NULL },
    { TEXT_TRAFFIC, ROW_SWITCH, EXTRA_TRAFFIC, 2, sTrafficTexts2, NULL },
    { TEXT_DIFFICULTY, ROW_SWITCH, EXTRA_DIFFICULTY, 3, sDifficultyTexts, NULL },
    { LABEL_WIDE, ROW_SWITCH, EXTRA_SOUNDS, 2, sSwitchTexts, sNewSounds },
    { LABEL_WIDE, ROW_SWITCH, EXTRA_MAP, 2, sSwitchTexts, sStreetMap },
    { LABEL_WIDE, ROW_SWITCH, EXTRA_ECHO, 2, sSwitchTexts, sTunnelEcho },
    { LABEL_WIDE, ROW_SWITCH, EXTRA_SURVIVAL, 2, sSwitchTexts, sSurvival },
    { LABEL_WIDE, ROW_SWITCH, EXTRA_GRADE, 2, sSwitchTexts, sCarGrade },
    { LABEL_WIDE, ROW_SWITCH, EXTRA_PROPS, 2, sSwitchTexts, sStreetProps },
    { TEXT_JUKEBOX, ROW_SONG, 0, 0, NULL, NULL },
    { TEXT_SFX_TEST, ROW_SOUND, 0, 0, NULL, NULL },
    { LABEL_WIDE, ROW_UNLOCK, 0, 0, NULL, sUnlockAll },
    { TEXT_UNDERGROUND_MODE, ROW_SCREEN, SCREEN_UNDERGROUND, 0, NULL, NULL },
    { TEXT_TUNINGMENU, ROW_SCREEN, SCREEN_EDITOR, 0, NULL, NULL },
};

#define ROWS                ((s32)(sizeof(sRows) / sizeof(sRows[0])))

const char sExtrasTitle[] = "EXTRAS";   /* the same word in the four languages */

static void Switch_Set(s32 place, s32 value)
{
    s32 shift = (place & 1) * 4;
    u8 *pair = &EXTRAS->switches[place >> 1];

    *pair = (*pair & ~(15 << shift)) | (value << shift);
}

/* The switches of a console whose save has none. */
static void Extras_Reset(void)
{
    s32 i;

    for (i = 0; i < EXTRA_BYTES; i++)
        EXTRAS->switches[i] = 0;
    Switch_Set(EXTRA_RAIN, RAIN_FIRST);
    EXTRAS->changed = FALSE;
}

/* In place of Save_Load's Profile_Reset: no save could be read. */
void Extras_NewSave(void)
{
    Extras_Reset();
    Profile_Reset();
}

/* In place of Save_Load's Save_Parse: the switches too, when the save has them. A value
 * that a row does not have reads as 0. */
void Extras_Parse(u8 *image)
{
    s32 i;

    Save_Parse(image);
    if (gContext->raceMusic >= SONGS)
        gContext->raceMusic = 0;
    Extras_Reset();
    if (image[SAVE_MARK_AT] != SAVE_MARK)
        return;
    for (i = 0; i < ROWS; i++)
    {
        s32 place = sRows[i].place;
        s32 value = (image[SAVE_MARK_AT + 1 + (place >> 1)] >> ((place & 1) * 4)) & 15;

        if (sRows[i].kind == ROW_SWITCH)
            Switch_Set(place, value < sRows[i].values ? value : 0);
    }
}

/* In place of Save_Write's Save_Pack: the switches added, and the sum made again. */
void Extras_Pack(u8 *image)
{
    u32 sum = SAVE_SUM_SALT;
    s32 i;

    Save_Pack(image);
    image[SAVE_MARK_AT] = SAVE_MARK;
    for (i = 0; i < EXTRA_BYTES; i++)
        image[SAVE_MARK_AT + 1 + i] = EXTRAS->switches[i];
    for (i = 0; i < SAVE_SUM_AT; i++)
        sum += image[i];
    *(u32 *)(image + SAVE_SUM_AT) = sum;
}

/* Whether nothing is left to open. */
static bool32 IsAllOpen(void)
{
    return gContext->careerDone != 0 && gContext->partsProgress == 100;
}

/* Everything opened, and nothing taken from the player: UnlockAll_Run puts the distance
 * driven at 500 miles, whatever it was, and an event marked as finished no longer pays,
 * so the points that the events opened would have paid are given. */
static void Extras_UnlockAll(void)
{
    u32 miles = gContext->stats[STAT_DISTANCE];
    u32 points = gContext->points + EVENT_POINTS * (EVENT_COUNT - Career_CountEventsDone());

    UnlockAll_Run();
    if (gContext->stats[STAT_DISTANCE] < miles)
        gContext->stats[STAT_DISTANCE] = miles;
    gContext->points = points > MOST_POINTS ? MOST_POINTS : points;
}

static void Row_Draw(const struct ExtraRow *row, s32 y, s32 colour)
{
    char number[12];
    u32 value = 0;

    Text_DrawStyled(STYLE_LARGE, row->own != NULL ? (u32)row->own[gLanguage] : row->label,
                    MENU_X, y, ALIGN_LEFT, colour);
    switch (row->kind)
    {
    case ROW_SWITCH:
        value = row->texts[EXTRA(row->place)];
        break;
    case ROW_SONG:
        value = sUnusedSongTexts[gContext->raceMusic];
        break;
    case ROW_SOUND:
        Text_FormatNumber(EXTRAS->testedSound, number);
        value = (u32)number;
        break;
    case ROW_UNLOCK:
        value = EXTRAS->sure || IsAllOpen() ? TEXT_YES : TEXT_NO;
        if (IsAllOpen())
            colour = COLOUR_GREY;
        break;
    }
    if (value != 0)
        Text_DrawStyled(STYLE_LARGE, value, VALUE_X, y, ALIGN_LEFT, colour);
}

static void Extras_Draw(struct World *world)
{
    s32 y = MENU_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, (u32)sExtrasTitle);
    for (i = 0; i < MENU_ROWS_SHOWN; i++)
    {
        Row_Draw(&sRows[gContext->menuScroll + i], y,
                 i == gContext->menuCursor && MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawUpArrow(world, ARROW_X, ARROW_UP_Y, 1, gContext->menuScroll > 0);
    FrontEnd_DrawDownArrow(world, ARROW_X, ARROW_DOWN_Y, 1,
                           gContext->menuScroll + MENU_ROWS_SHOWN < ROWS);
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(MENU_ROWS_SHOWN, 0);
}

/* A value one step on or back among `count`, round its ends. */
static s32 Value_Step(s32 value, s32 step, s32 count)
{
    value += step;
    if (value < 0)
        return count - 1;
    return value >= count ? 0 : value;
}

/* The next sound, or the one before, that holds something. */
static s32 Sound_Step(s32 sound, s32 step)
{
    do
        sound = Value_Step(sound - 1, step, LAST_SOUND) + 1;
    while (sound >= FIRST_EMPTY_SOUND && sound <= LAST_EMPTY_SOUND);
    return sound;
}

/* A, LEFT or RIGHT on a row. */
static void Row_Change(const struct ExtraRow *row)
{
    s32 step = gKeysPressed & BUTTON_LEFT ? -1 : 1;

    switch (row->kind)
    {
    case ROW_SWITCH:
        Switch_Set(row->place, Value_Step(EXTRA(row->place), step, row->values));
        EXTRAS->changed = TRUE;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        break;
    case ROW_SONG:
        gContext->raceMusic = Value_Step(gContext->raceMusic, step, SONGS);
        Music_Request(gContext->raceMusic != 0 ? gContext->raceMusic - 1 : MUSIC_TITLE);
        EXTRAS->changed = TRUE;
        break;
    case ROW_SOUND:
        if (!(gKeysPressed & BUTTON_A))
            EXTRAS->testedSound = Sound_Step(EXTRAS->testedSound, step);
        Sound_SilenceEffects();             /* some never end by themselves */
        Sound_PlayEvent(EXTRAS->testedSound, 1);
        break;
    case ROW_UNLOCK:
        if (IsAllOpen())
            break;
        if (!(gKeysPressed & BUTTON_A))
            EXTRAS->sure ^= 1;
        else if (EXTRAS->sure)
        {
            Extras_UnlockAll();
            EXTRAS->changed = TRUE;
        }
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        break;
    case ROW_SCREEN:
        if (!(gKeysPressed & BUTTON_A))
            break;
        Sound_SilenceEffects();
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        FrontEnd_GoToScreen(row->place);
        break;
    }
}

/* The cursor one row up or down, the list scrolled at the window's ends. */
static void Cursor_Move(s32 step)
{
    s32 cursor = gContext->menuCursor + step;
    s32 scroll = gContext->menuScroll;

    if (cursor < 0 || cursor >= MENU_ROWS_SHOWN)
    {
        scroll += step;
        cursor -= step;
    }
    if (scroll < 0 || scroll + MENU_ROWS_SHOWN > ROWS)
        return;
    gContext->menuCursor = cursor;
    gContext->menuScroll = scroll;
    EXTRAS->sure = FALSE;
    Sound_SilenceEffects();                 /* the sound tested, if it never ends */
    Sound_PlayEvent(SOUND_MOVE, 1);
}

/* The screen's frame. A or RIGHT takes a row's next value, LEFT the one before; A opens
 * the editor on its row, plays the sound tested, and opens everything once YES is chosen;
 * B goes back, and saves what was changed, but not in a link game, as the game's own
 * settings. */
s32 Extras_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        /* `changed` is kept: the screen starts again on the way back from the editor */
        gContext->screenStarted = 1;
        EXTRAS->sure = FALSE;
        gContext->altEventSounds = 0;       /* left set by a race that ended under a roof */
        if (EXTRAS->testedSound == 0)
            EXTRAS->testedSound = 1;
    }
    Extras_Draw(world);
    if (gKeysPressed & (BUTTON_A | BUTTON_LEFT | BUTTON_RIGHT))
        Row_Change(&sRows[gContext->menuScroll + gContext->menuCursor]);
    if (gKeysPressed & BUTTON_B)
    {
        Sound_SilenceEffects();
        Sound_PlayEvent(SOUND_BACK, 1);
        if (EXTRAS->changed && gLinkMode == LINK_NONE)
            Save_Write();
        EXTRAS->changed = FALSE;
        FrontEnd_GoBack();                  /* the title's music again, for the main menu */
    }
    else if (gKeysPressed & BUTTON_UP)
        Cursor_Move(-1);
    else if (gKeysPressed & BUTTON_DOWN)
        Cursor_Move(1);
    return 0;
}
