/* The driver's licence (augmented build only; scripts/build_augmented.py): name, age and
 * home town, opened by A on VIEW PROFILE, which shows the three.
 *
 * The cartridge has the screens, EDIT LICENSE and the age's, and nothing that opens them.
 * The age is in no save there, and the town is typed over the player's name. The town gets
 * back the bytes that seem to have been its own: Profile_Reset clears eight of them with the
 * profile's name, letter by letter, and nothing else uses them, nor the ninth, for the end.
 * The town before, kept while a new one is typed, goes to the nine free bytes behind the
 * name kept in the same way.
 *
 * In the save, each car's fifteenth byte has six bits that the game writes as 0 and never
 * reads. The first ten cars hold the licence there, under the save's own sum. A licence
 * that nobody has filled in is written as zeros: the save is then the cartridge's. */
#include "global.h"
#include "career.h"
#include "front_end.h"
#include "game_state.h"
#include "memory.h"
#include "menu_common.h"
#include "pictures.h"
#include "save.h"
#include "sound.h"
#include "text.h"
#include "text_ids.h"

#define TOWN_LETTERS        8
#define NEW_AGE             21          /* Profile_Reset's */
#define AGE_HIGHEST         120         /* AgeScreen_Run's */

extern u8 gUnusedProfileBytes[TOWN_LETTERS + 1];

#define HOME_TOWN           gUnusedProfileBytes
#define KEPT_TOWN           (gContext->unknown_253)

#define LABEL_X             148         /* as VIEW PROFILE's */
#define VALUE_X             156
#define HINT_X              230         /* as FrontEnd_DrawHints's */
#define HINT_Y              146

#define KEY_ROW_END         4           /* the keyboard's last row, and END's first column */
#define KEY_COLUMN_END      7

#define REPEAT_WAIT         24          /* the age's: frames before a button held repeats, */
#define REPEAT_EVERY        4           /* and from one step to the next */

#define CODES               10          /* the town's letters, then the age's two halves */
#define CODE_BITS           6
#define CODE_AT(car)        (0x40 + 15 * (car) + 14)    /* in the save's image, */
#define CODE_SHIFT          2                           /* above the byte's two flags */

extern const char sSlashText[];
s32 AgeScreen_Draw(struct World *world);
s32 NameEntry_Frame(struct World *world);

/* The licence's rows, in EditLicense_Run's order. */
enum
{
    ROW_NAME,
    ROW_AGE,
    ROW_TOWN,
    ROWS
};

static const u16 sRowTexts[ROWS] = { TEXT_NAMEC, TEXT_AGE, TEXT_HOMETOWN };
static const char sNoTown[] = "-";

/* What the keyboard types, in the order of its keys: a letter's place, from 1, is its code
 * in the save. */
static const char sLetters[] = "1234567890ABCDEFGHIJKLMNOPQRSTUVWXYZ.,!: ";

#define LETTERS             ((s32)sizeof(sLetters) - 1)

/* ---- the save */

static s32 Letter_GetCode(u8 letter)
{
    s32 i;

    for (i = 0; i < LETTERS; i++)
        if (sLetters[i] == letter)
            return i + 1;
    return 0;
}

/* In place of Save_Write's Save_Pack: the licence added, and what it adds to the sum. */
void License_Pack(u8 *image)
{
    s32 age = gContext->age == NEW_AGE ? 0 : gContext->age;
    u8 codes[CODES];
    s32 i;

    Save_Pack(image);
    for (i = 0; i < TOWN_LETTERS; i++)
        codes[i] = Letter_GetCode(HOME_TOWN[i]);
    codes[TOWN_LETTERS] = age & ((1 << CODE_BITS) - 1);
    codes[TOWN_LETTERS + 1] = age >> CODE_BITS;
    for (i = 0; i < CODES; i++)
    {
        image[CODE_AT(i)] |= codes[i] << CODE_SHIFT;
        *(u32 *)(image + SUM_BYTES) += codes[i] << CODE_SHIFT;
    }
}

/* Whether a save holds a town that can be typed, without a gap, and an age that can be
 * chosen. */
static bool32 Codes_AreGood(const u8 *codes, s32 age)
{
    s32 i;

    for (i = 0; i < TOWN_LETTERS; i++)
        if (codes[i] > LETTERS || (i > 0 && codes[i] != 0 && codes[i - 1] == 0))
            return FALSE;
    return age <= AGE_HIGHEST;
}

/* In place of Save_Load's Save_Parse: the licence too. Without one, or with one that this
 * build did not write, it is a new profile's. */
void License_Parse(u8 *image)
{
    u8 codes[CODES];
    s32 age;
    bool32 good;
    s32 i;

    Save_Parse(image);
    for (i = 0; i < CODES; i++)
        codes[i] = image[CODE_AT(i)] >> CODE_SHIFT;
    age = codes[TOWN_LETTERS] | codes[TOWN_LETTERS + 1] << CODE_BITS;
    good = Codes_AreGood(codes, age);
    for (i = 0; i <= TOWN_LETTERS; i++)
        HOME_TOWN[i] = good && i < TOWN_LETTERS && codes[i] != 0 ? sLetters[codes[i] - 1] : 0;
    gContext->age = good && age != 0 ? age : NEW_AGE;
}

/* ---- the screens */

static void Row_Draw(u32 label, u32 value, s32 y, s32 colour)
{
    Text_DrawStyled(STYLE_LARGE, label, LABEL_X, y, ALIGN_RIGHT, colour);
    Text_DrawStyled(STYLE_LARGE, value, VALUE_X, y, ALIGN_LEFT, COLOUR_GOLD);
}

/* One of the licence's rows, its label in a colour. */
static void License_DrawRow(s32 row, s32 colour)
{
    char age[12];
    u32 value = (u32)gProfileName;

    if (row == ROW_AGE)
    {
        Text_FormatNumber(gContext->age, age);
        value = (u32)age;
    }
    else if (row == ROW_TOWN)
        value = HOME_TOWN[0] != 0 ? (u32)HOME_TOWN : (u32)sNoTown;
    Row_Draw(sRowTexts[row], value, MENU_Y + row * MENU_ROW_HEIGHT, colour);
}

/* A count out of its total. */
static void Count_Draw(u32 label, s32 count, s32 total, s32 y)
{
    char text[20];
    char number[12];

    Text_FormatNumber(count, text);
    strcat(text, sSlashText);
    Text_FormatNumber(total, number);
    strcat(text, number);
    Row_Draw(label, (u32)text, y, COLOUR_WHITE);
}

/* VIEW PROFILE as ViewProfile_Draw has it, with the licence's rows above the others and
 * EDIT LICENSE in place of EDIT NAME. */
static void Profile_Draw(struct World *world)
{
    char text[52];
    s32 y = MENU_Y + ROWS * MENU_ROW_HEIGHT;
    s32 row;

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_VIEW_PROFILE);
    for (row = 0; row < ROWS; row++)
        License_DrawRow(row, COLOUR_WHITE);
    Count_Draw(TEXT_CARS_OWNED, Car_CountOwned(), CAR_COUNT, y);
    Count_Draw(TEXT_EVENTS_COMPLETE, Career_CountEventsDone(), EVENT_COUNT,
               y + MENU_ROW_HEIGHT);
    Text_FormatNumber(Career_GetPercentDone(), text);
    strcat(text, sPercentText);
    Row_Draw(TEXT_PER_GAME_COMPLETE, (u32)text, y + 2 * MENU_ROW_HEIGHT, COLOUR_WHITE);

    /* '|' and '{' are the pictures of B and A */
    Text_Copy(text, "| ");
    strcat(text, Text_ResolveString(gLanguage, TEXT_BACK));
    strcat(text, "  { ");
    strcat(text, Text_ResolveString(gLanguage, TEXT_EDIT_LICENSE));
    Text_DrawStyled(STYLE_SMALL, (u32)text, HINT_X, HINT_Y, ALIGN_RIGHT, COLOUR_WHITE);
}

/* VIEW PROFILE's frame, in ViewProfile_Run's place: A opens the licence, not the name. */
s32 License_RunProfile(struct World *world)
{
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    Profile_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        FrontEnd_GoToScreen(SCREEN_EDIT_LICENSE);
    }
    if (gKeysPressed & BUTTON_B)
    {
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    return 0;
}

/* In place of EditLicense_Run's EditLicense_Draw: each row with what it holds. The makers'
 * longer labels, EDIT NAME and so on, leave no room for it in German. */
s32 License_DrawEditor(struct World *world)
{
    s32 row;

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_EDIT_LICENSE);
    for (row = 0; row < ROWS; row++)
        License_DrawRow(row, row == gContext->menuCursor && MENU_BLINK_LIT() ? COLOUR_LIT
                                                                             : COLOUR_ROW);
    FrontEnd_DrawHints(world, HINTS_MENU);
    return 0;
}

/* In place of AgeScreen_Run's AgeScreen_Draw: LEFT or RIGHT held goes on, as there are 120
 * ages. A button just pressed goes first, alone: AgeScreen_Run would do A or B, then move the
 * age again. The count is in the settings' second row, which this screen does not have. */
s32 License_DrawAge(struct World *world)
{
    u16 *frames = &gContext->menu.settings.rows[1].shown;
    u16 held = gKeysHeld & (BUTTON_LEFT | BUTTON_RIGHT);

    AgeScreen_Draw(world);
    if (held == 0 || gScreenFade != 0 || gContext->changePending)
        *frames = 0;
    else if (++*frames >= REPEAT_WAIT)
    {
        *frames -= REPEAT_EVERY;
        if (gKeysPressed == 0)
            gKeysPressed = held;
    }
    return 0;
}

/* ---- the keyboard */

static void Town_Copy(u8 *to, const u8 *from)
{
    s32 i;

    for (i = 0; i <= TOWN_LETTERS; i++)
        to[i] = from[i];
}

/* In place of EditLicense_Run's NameEntry_Open: it opens the keyboard on the name,
 * which is then given back, and the town takes its place. */
s32 License_OpenKeyboard(struct World *world)
{
    NameEntry_Open(world);
    if (gContext->keyboardMode == TOWN_BY_KEYBOARD)
    {
        Town_Copy(gProfileName, gContext->keptName);
        Town_Copy(KEPT_TOWN, HOME_TOWN);
        Memory_Fill(HOME_TOWN, 0, TOWN_LETTERS + 1, BY_BYTES);
        gContext->nameTyped = HOME_TOWN;
    }
    return 1;
}

/* Whether END is pressed, as NameEntry_Frame reads it. */
static bool32 End_IsPressed(void)
{
    if (gState.cursorRow == KEY_ROW_END)
        return (gKeysPressed & (BUTTON_A | BUTTON_START)) && gState.cursorColumn >= KEY_COLUMN_END;
    return gKeysPressed & BUTTON_START;
}

/* In place of NameEntry_Run's NameEntry_Frame. A name cannot be empty, a town can: END with
 * nothing typed takes it away. B with nothing typed gives back the one before. */
s32 License_RunKeyboard(struct World *world)
{
    if (gContext->keyboardMode != TOWN_BY_KEYBOARD)
        return NameEntry_Frame(world);
    if (HOME_TOWN[0] == 0 && End_IsPressed())
        return 0;
    if (NameEntry_Frame(world) != 0)
        return 1;
    if (HOME_TOWN[0] == 0)
        Town_Copy(HOME_TOWN, KEPT_TOWN);
    return 0;
}
