/* rom:0x10D5E4..0x10E844 -- the garage's state (opened by Garage_Open,
 * run by Garage_Run; specs/NFSU2_MODEL_FORMAT.md, section 8dw): its car
 * panel, the arrows beside the car's name, the garage opened, a frame of
 * its cars' list and the garage's frame. The garage's set-up and the
 * decoration of its frames are before them, at the end of legal_screen.c;
 * race_hooks.c follows. Readings by the code. */
#include "global.h"
#include "world.h"
#include "pages.h"
#include "engine_text.h"
#include "career.h"
#include "cars.h"
#include "front_end.h"
#include "game_state.h"
#include "hud.h"
#include "link.h"
#include "memory.h"
#include "palette.h"
#include "race.h"
#include "save.h"
#include "screens.h"
#include "sound.h"
#include "text.h"
#include "track.h"
#include "link_exchange.h"
#include "text_ids.h"
#include "menu_common.h"
#include "model_numbers.h"

extern const char sUnknownText[];           /* "????" */
extern const u8 sCarRowNamedWhenLocked[18]; /* a second byte a row of the cars' list */
extern const char sGarageSpaceText[];       /* " " */
extern u8 gSaveLoaderFlag;

#define CAR_COUNT_LIST  18
#define PANEL_WAIT      6       /* frames the panel waits after a car changes */
#define BUTTON_SELECT_START 0x0030
#define BUTTONS_BLOCKING_A  0x0330
#define SOUND_CHOOSE    14
#define EXIT_BACK       10      /* gExitCode */
#define EXIT_LEAVE      11

/* The rows of a car's menu (PANEL_MENU). */
enum
{
    GARAGE_ROW_LOOKS,
    GARAGE_ROW_PERFORMANCE,
    GARAGE_ROW_LEAVE
};

/* The row of the cars' list that holds car, or -1: RaceCars_FindRow
 * (race_hooks.c), inlined here. */
static inline s32 RowOfCar(s32 car)
{
    s32 i;

    for (i = 0; i < CAR_COUNT_LIST; i++)
    {
        if (sGarageListCars[i] == car)
            return i;
    }
    return -1;
}

/* The car at a row of the cars' list.
 * matching: through a parameter, the row is read before the list's
 * address, as the cartridge reads them. */
static inline s32 CarOfRow(s32 row)
{
    return sGarageListCars[row];
}

/* The rows the cars' list shows: all 18 in a link game or for a player who
 * owns a car while gFirstCarBought (0x03006214) is clear, 2 otherwise:
 * CarList_GetRowCount (race_hooks.c), inlined here. */
static inline s32 RowCount(void)
{
    if (gLinkMode != LINK_NONE)
        return 0x12;
    if (Car_GetOwned() && gFirstCarBought == 0)
        return 0x12;
    return 2;
}

/* The car at a row of the cars' list, or the row itself in a link game:
 * RaceCars_GetRow (race_hooks.c), inlined here. */
static inline s32 CarAtRow(s32 row)
{
    if (gLinkMode != LINK_NONE)
        return row;
    return sGarageListCars[row];
}

/* The cars' list's row is not one of its last two, 16 and 17: CarList_IsOrdinaryRow
 * (race_hooks.c), inlined here. */
static inline bool32 RowIsNotSpecial(void)
{
    if ((u32)(gCarListRow - 16) <= 1)
        return FALSE;
    return TRUE;
}

/* The garage scene's frame: GarageScene_RunShown (race_state_hooks.c),
 * inlined here. */
static inline void RunScene(void)
{
    if (gContext->garageMode == PANEL_LIST)
        GarageScene_RunFrame(&gShownScreen, 1);
    else
        GarageScene_RunFrame(&gShownScreen, 0);
}

/* A row's colour in the car's menu: blinking while the cursor is on it. */
#define ROW_COLOUR(row)     (gContext->garageCursor == (row) \
                             ? (MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW) : COLOUR_ROW)
#define TITLE_BLINK         (((gRaceFrames >> 3) & 1) << 4)

/* rom:0x10D5E4 -- the garage's car panel, by the context's garageMode. In the
 * car list (0): the car's name blinking at the top (its number in a link
 * game; "????" for a car still locked whose second table entry is clear),
 * the mark NFS (string 0x11F) blinking for an NFS car, then its
 * state: string 64 when locked, 0x35A when owned, its price in points
 * otherwise; and the three lines of buttons. In the car's menu (1): its
 * name, then three rows (0x34B, 0x13A, 0x16A) coloured by the cursor at
 * garageCursor; row 0 is greyed for the two special rows of the list (16 and 17)
 * and row 2 when careerRace is clear. The screen it is called with is not read.
 *
 * matching: the menu's name goes through CarAtRow although no link game
 * reaches it. The inline's test of gLinkMode is folded, but its labels
 * are still in the code when cse.c first runs and end its block before
 * that call, so the call's zero is a register of its own (r5) as on the
 * cartridge; with the table read directly cse.c stores gLinkMode's
 * register there, and one register fewer is saved. The three button
 * lines are written out in each branch: the cartridge loads 0x1A0 before
 * the stack arguments, where calls.c computes a costly constant, and a
 * call copied from an inline has it in the argument's own move
 * (integrate.c). The second lock state is a variable of its own, and x
 * the menu block's (docs/NFSU2_DECOMPILATION.md, the
 * three-hundred-and-eighty-sixth batch). */
void Garage_DrawCarPanel(struct World *world)
{
    char text[32];
    char price[32];
    char number[32];
    s32 y = 28;
    u8 mode = gContext->garageMode;
    s32 state;
    s32 lock;

    if (mode == 0)
    {
        if (gLinkMode == LINK_NONE)
        {
            if (gContext->garageWait <= 2)
            {
                state = Car_GetLockState(CarAtRow(gCarListRow));
                if (state == CAR_LOCKED && sCarRowNamedWhenLocked[gCarListRow] == 0)
                    Text_DrawStyled(STYLE_SMALL, (u32)sUnknownText, 120, y - 4, ALIGN_CENTRE,
                                    TITLE_BLINK);
                else
                {
                    Text_DrawStyled(STYLE_SMALL, sCarMenuNames[CarAtRow(gCarListRow)].name, 120,
                                    y - 4, ALIGN_CENTRE, TITLE_BLINK);
                    if (sCarMenuNames[CarAtRow(gCarListRow)].isNfsCar != 0 && MENU_BLINK_LIT())
                        Text_DrawStyled(STYLE_LARGE, TEXT_NFS, 190, 112, ALIGN_CENTRE,
                                        COLOUR_GREEN);
                }
            }
            lock = Car_GetLockState(CarAtRow(gCarListRow));
            if (lock == CAR_LOCKED)
                Text_DrawStyled(STYLE_SMALL, TEXT_CAR_IS_LOCKED, 120, y + 12, ALIGN_CENTRE,
                                COLOUR_RED);
            else if (lock == CAR_OWNED)
                Text_DrawStyled(STYLE_SMALL, TEXT_YOU_OWN_THIS_CAR, 120, y + 12, ALIGN_CENTRE,
                                COLOUR_RED);
            else
            {
                Text_Copy(text, Text_ResolveString(gLanguage, TEXT_COST));
                strcat(text, sGarageSpaceText);
                Text_FormatDecimal(price, sCarMenuNames[CarAtRow(gCarListRow)].price);
                strcat(text, price);
                strcat(text, sGarageSpaceText);
                strcat(text, Text_ResolveString(gLanguage, TEXT_PTS));
                Text_DrawStyled(STYLE_SMALL, (u32)text, 120, y + 12, ALIGN_CENTRE, COLOUR_RED);
            }
            Text_DrawStyled(STYLE_SMALL, TEXT_TOPSPEED, 60, 102, ALIGN_LEFT, 0);
            Text_DrawStyled(STYLE_SMALL, TEXT_ACCELERATION, 60, 114, ALIGN_LEFT, 0);
            Text_DrawStyled(STYLE_SMALL, TEXT_HANDLING, 60, 126, ALIGN_LEFT, 0);
        }
        else
        {
            Text_FormatDecimal(number, gCarListRow);
            Text_DrawStyled(STYLE_SMALL, (u32)number, 120, y, ALIGN_CENTRE, TITLE_BLINK);
            Text_DrawStyled(STYLE_SMALL, TEXT_TOPSPEED, 60, 102, ALIGN_LEFT, 0);
            Text_DrawStyled(STYLE_SMALL, TEXT_ACCELERATION, 60, 114, ALIGN_LEFT, 0);
            Text_DrawStyled(STYLE_SMALL, TEXT_HANDLING, 60, 126, ALIGN_LEFT, 0);
        }
    }
    else if (mode == 1 && gLinkMode == LINK_NONE)
    {
        s32 x = 8;

        Text_DrawStyled(STYLE_SMALL, sCarMenuNames[CarAtRow(gCarListRow)].name, x, y, ALIGN_LEFT,
                        COLOUR_RED);
        y += 18;
        if (!RowIsNotSpecial())
            Text_DrawStyled(STYLE_SMALL, TEXT_VISUAL, x, y, ALIGN_LEFT,
                            gContext->garageCursor != 0 ? COLOUR_GREY : COLOUR_LIT);
        else
            Text_DrawStyled(STYLE_SMALL, TEXT_VISUAL, x, y, ALIGN_LEFT, ROW_COLOUR(0));
        y += 12;
        Text_DrawStyled(STYLE_SMALL, TEXT_PERFORMANCE, x, y, ALIGN_LEFT, ROW_COLOUR(1));
        y += 12;
        if (gContext->careerRace == 0)
            Text_DrawStyled(STYLE_SMALL, TEXT_RETURNTOEVENTGRID, x, y, ALIGN_LEFT, COLOUR_GREY);
        else
            Text_DrawStyled(STYLE_SMALL, TEXT_RETURNTOEVENTGRID, x, y, ALIGN_LEFT, ROW_COLOUR(2));
    }
}

/* rom:0x10DA48 -- the two arrows beside the car's name, once the panel's
 * garageWait is below 0 and outside a car's menu: the name ("????" when the
 * context's trackAnimation3On is set; in a link game the link's car's string) is
 * measured and the arrows drawn at 100 less and 124 plus half its width. */
void Garage_DrawArrows(struct World *world)
{
    s32 width;

    if (gContext->garageWait < 0 && gContext->garageMode != PANEL_MENU)
    {
        if (gLinkMode == LINK_NONE)
        {
            if (gContext->trackAnimation3On != 0)
                width = Text_Width(&sSmallStyle, sUnknownText);
            else
                width = Text_Width(&sSmallStyle,
                                   Text_ResolveString(gLanguage,
                                                      sCarMenuNames[CarOfRow(gCarListRow)].name));
        }
        else
            width = Text_Width(&sSmallStyle, Text_ResolveString(gLanguage,
                                                           gLinkCarChoice + TEXT_AICARNAME1));
        FrontEnd_DrawLeftArrow(world, (-width >> 1) + 100, 24, TRUE, TRUE);
        FrontEnd_DrawRightArrow(world, (width >> 1) + 124, 24, TRUE, TRUE);
    }
}

/* rom:0x10DB24 -- the garage opened: the car is the save's (car 6 in a
 * link game), its row found in the cars' list, the panel reset. */
s32 Garage_Open(struct World *world)
{
    s32 row;

    gUnusedLeaveFlag = 0;
    gPaletteFade.step = gPaletteFade.steps + 1;
    gFirstCarBought = 0;
    gContext->frameWait = 0;
    if (gLinkMode != LINK_NONE)
    {
        gCurrentCar = FIRST_CAR;
        gLinkCarChoice = 0;
    }
    else
        gGarageCar = gCurrentCar = gContext->savedCurrentCar;
    Garage_SetUp(world);
    gContext->garageWait = -1;
    row = RowOfCar(gCurrentCar);
    gCarListRow = row;
    gContext->keptCarListRow = row;
    gContext->trackAnimation3On = 0;
    Garage_DrawFrame(world);
    return 1;
}

/* rom:0x10DC08 -- a frame of the cars' list: left and right (without L or
 * R, and once the panel's garageWait is below 2) move through the rows, which
 * wrap, and make the panel wait. In a link game the row is the link's car.
 * Otherwise, once the panel's wait is over, the row's car is shown: a car
 * still locked whose second table byte is clear is shown dark and still
 * (trackAnimation3On set); any other becomes the current car, its profile kept aside.
 * The car bobs while trackAnimation3On is set; the panel is drawn again when its wait
 * reaches 1.
 *
 * matching: the wait's decrement is written at the end of each arm, the
 * link game's and the other's; the compiler makes one of the two after
 * reload, and the cartridge shows that it did (the context's address
 * loaded into r8 again at the end of the shown-car branch, and afresh
 * for trackAnimation3On). The link's car goes through CarAtRow in the test and in
 * the store, though it is the row there: the inline's test of gLinkMode
 * is folded, but its labels are still in the code when cse.c runs and
 * keep it from joining the two loads of gLinkCarChoice's address, which
 * is what gives the cartridge's registers. The globals read directly are
 * six lines away (docs/NFSU2_DECOMPILATION.md, the
 * three-hundred-and-eighty-fifth batch). */
void Garage_RunCarList(struct World *world)
{
    struct Entity *entity = &world->entities[gPlayerIndex];
    s32 rows = RowCount();
    s32 car;
    s32 state;

    if (!(gKeysHeld & (BUTTON_L | BUTTON_R)) && gContext->garageWait <= 1)
    {
        if (gKeysHeld & BUTTON_LEFT)
        {
            if (--gCarListRow < 0)
            {
                Sound_PlayEvent(SOUND_MOVE, 1);
                gCarListRow = rows - 1;
            }
            else
                Sound_PlayEvent(SOUND_MOVE, 1);
            gContext->garageWait = PANEL_WAIT;
        }
        else if (gKeysHeld & BUTTON_RIGHT)
        {
            if (++gCarListRow >= rows)
            {
                Sound_PlayEvent(SOUND_MOVE, 1);
                gCarListRow = 0;
            }
            else
                Sound_PlayEvent(SOUND_MOVE, 1);
            gContext->garageWait = PANEL_WAIT;
        }
    }
    if (gLinkMode != LINK_NONE)
    {
        if (gContext->garageWait == 0 && gLinkCarChoice != CarAtRow(gCarListRow))
        {
            gLinkCarChoice = CarAtRow(gCarListRow);
            gGaragePreviewWait = 1;
        }
        if (gContext->garageWait >= 0)
            gContext->garageWait--;
    }
    else
    {
        if (gContext->garageWait == 0)
        {
            state = Car_GetLockState(CarOfRow(gCarListRow));
            if (state != CAR_LOCKED || sCarRowNamedWhenLocked[gCarListRow] != 0)
            {
                gPlayerCars[gPlayerIndex] = (CarAtRow(gCarListRow) + 1) % CAR_COUNT_LIST;
                car = CarAtRow(gCarListRow);
                gCurrentCar = car;
                gGarageCar = car;
                gGaragePreviewWait = 1;
                Memory_Copy(&gKeptProfile, &gCarProfiles[car], sizeof(struct CarProfile), BY_BYTES);
                entity->spoiler = 0;
                gContext->trackAnimation3On = 0;
            }
            else
            {
                entity->atlas = NULL;
                entity->flags &= 0xFFFF & ~FLAG_OWN_ATLAS;
                entity->mesh = MODEL_QUESTION_MARK;
                entity->picture = 0x3F0;
                entity->spoiler = 0;
                gContext->trackAnimation3On = state;
                gRaceView.focal = 70;
            }
            entity->carModel = CarAtRow(gCarListRow);
        }
        if (gContext->garageWait >= 0)
            gContext->garageWait--;
    }
    if (gContext->trackAnimation3On != 0)
        entity->y = (Math_Sin((gFrameCount << 8) & 0x3FFF) >> 3) - 32;
    else
        entity->y = 0;
    if (gContext->garageWait == 1)
        Garage_DrawFrame(world);
}

/* rom:0x10DEDC -- the garage's frame. The cars' list's frame runs on the list; a link
 * game whose session failed leaves at once. Once the front end has an exit code and the
 * fade is over, the garage closes: in a link game it goes to the lobby's link step or,
 * for EXIT_LEAVE and no screen asked, back with the title's music; otherwise the car
 * shown, unless owned, gives back the car kept (the context's keptCarListRow) with its
 * profile, paint and tint; then STATE_FRONT_END (EXIT_BACK) or STATE_FRONT_END_BACK
 * (EXIT_LEAVE).
 *
 * While no fade runs: a link game whose wait (gLinkFrames, 0x03005904) passed
 * LINK_TIMEOUT leaves with EXIT_LEAVE; the panels by the context's garageMode:
 * PANEL_LOOKS runs the scene and, once CarMenu_Run is done, goes back to the menu; the
 * menu moves its cursor (garageCursor) up and down (two rows, three in a career race)
 * with a sound; A buys or chooses the list's car, or opens the menu's row (the looks
 * open their panel and keep the row in garageStack, the performance asks for
 * SCREEN_PERFORMANCE, the last row leaves), or goes back from the other panels; B goes
 * back a panel or leaves the garage. The frame's common end draws the scene, the car's
 * panel and the arrows. Returns 1. agbcc makes two of its jumps `bl` long branches, to
 * the frame's common end and to the return.
 *
 * matching: the list's lock test reads the car through CarAtRow, as the purchase below
 * it does. Its test of gLinkMode is folded, but the labels it leaves end cse.c's block
 * before the menu panel's 1 is stored, and the store keeps a register of its own (r1,
 * which the row test's flag then shares, with no load of its own); with the table read
 * directly the store takes the low part of the register that holds 1 since the A
 * button's test (r9), as every other store of 1 here does (docs/NFSU2_DECOMPILATION.md,
 * the three-hundred-and-eighty-seventh batch). */
s32 Garage_Run(struct World *world)
{
    if (!(gKeysHeld & (BUTTON_L | BUTTON_R)))
        Keys_PickOne();
    if (gContext->garageMode == PANEL_LIST)
        Garage_RunCarList(world);
    {
        s32 link = State_ExchangeLinkFrame();

        if (link <= 0 && gLinkMode != LINK_NONE)
        {
            LinkRace_Leave(link);
            World_FreeBlocks(world);
            return 1;
        }
    }

    if (gExitCode != 0)
    {
        if (gScreenFade != 0)
            goto frame;
        gFirstCarBought = 0;
        World_FreeBlocks(world);
        if (gLinkMode != LINK_NONE)
        {
            if ((s8)gContext->requestedScreen == SCREEN_LOBBY)
                LinkRace_ShareSettings(world);
            else if (gExitCode == EXIT_LEAVE && (s8)gContext->requestedScreen == SCREEN_MAIN_MENU)
            {
                /* matching: called with the world, which it does not take */
                ((void (*)(struct World *))Lobby_LeaveSession)(world);
                Context_ResetStack();
                gExitCode = EXIT_LEAVE;
                Music_Request(MUSIC_TITLE);
            }
        }
        else
        {
            if (Car_GetLockState(gCurrentCar) != CAR_OWNED)
            {
                gCurrentCar = gPlayerCars[gPlayerIndex] = CarAtRow(gContext->keptCarListRow);
                gGarageCar = gCurrentCar;
                Memory_Copy(&gKeptProfile, &gCarProfiles[gCurrentCar], sizeof(struct CarProfile),
                            BY_BYTES);
                gPlayerPaint = gCarProfiles[gGarageCar].partLevels[LOOK_PAINT];
                gWindowTint = gCarProfiles[gGarageCar].partLevels[LOOK_TINT];
            }
            gContext->savedCurrentCar = gCurrentCar;
        }
        if (gExitCode == EXIT_BACK)
        {
            State_Set(STATE_FRONT_END);
            return 1;
        }
        if (gExitCode == EXIT_LEAVE)
            State_Set(STATE_FRONT_END_BACK);
        return 1;
    }

    if (gScreenFade != 0)
        goto frame;
    if (gLinkMode == LINK_LOBBY && gLinkFrames > LINK_TIMEOUT)
    {
        gContext->requestedScreen = SCREEN_MAIN_MENU;
        gExitCode = EXIT_LEAVE;
        gScreenFade = FADE_OUT;
    }
    if (gContext->garageMode == PANEL_LOOKS)
    {
        GarageScene_RunFrame(&gShownScreen, 0);
        if (!CarMenu_Run(world))
            goto frame;
        gContext->garageMode = PANEL_MENU;
        if (!RowIsNotSpecial())
            gContext->garageCursor = GARAGE_ROW_PERFORMANCE;
        goto frame;
    }

    if (gContext->garageMode == PANEL_MENU)
    {
        if ((gKeysPressed & BUTTON_UP) && !(gKeysHeld & (BUTTON_L | BUTTON_R)))
        {
            if (RowIsNotSpecial() || gContext->garageCursor == GARAGE_ROW_LEAVE)
            {
                gContext->garageCursor--;
                if (gContext->garageCursor < 0)
                    gContext->garageCursor = 0;
                else
                    Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        if ((gKeysPressed & BUTTON_DOWN) && !(gKeysHeld & (BUTTON_L | BUTTON_R)))
        {
            s32 cursor;

            gContext->garageCursor++;
            cursor = gContext->garageCursor;
            /* matching: careerRace is tested before the cursor is compared, as the
             * cartridge does; a local for the last row compares first. */
            if (gContext->careerRace ? cursor > 2 : cursor > 1)
                gContext->garageCursor = gContext->careerRace ? 2 : 1;
            else
                Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }

    if (gLinkMode != LINK_NONE)
    {
        if ((gKeysPressed & BUTTON_A) && !(gKeysHeld & BUTTON_SELECT_START))
        {
            gScreenFade = FADE_OUT;
            gExitCode = EXIT_BACK;
            gContext->requestedScreen = SCREEN_LOBBY;
            Sound_PlayEvent(SOUND_CHOOSE, 1);
        }
    }
    else if ((gKeysPressed & BUTTON_A) && !(gKeysHeld & BUTTONS_BLOCKING_A)
             && gContext->garageWait == -1)
    {
        s32 panel = gContext->garageMode;

        if (panel == PANEL_LIST)
        {
            if (Car_GetLockState(CarAtRow(gCarListRow)) == CAR_OWNED)
            {
                Sound_PlayEvent(SOUND_CHOOSE, 1);
                gContext->garageMode = PANEL_MENU;
                if (!RowIsNotSpecial())
                    gContext->garageCursor = GARAGE_ROW_PERFORMANCE;
                else
                    gContext->garageCursor = 0;
                Garage_DrawFrame(world);
            }
            else if (Shop_BuyCar(CarAtRow(gCarListRow)) == 0)
            {
                if (Profile_Exists())
                {
                    Garage_DrawFrame(world);
                    Save_Write();
                }
                else
                {
                    Sound_PlayEvent(SOUND_CHOOSE, 1);
                    gExitCode = EXIT_LEAVE;
                    gContext->requestedScreen = SCREEN_MAIN_MENU;
                    gScreenFade = FADE_OUT;
                    Context_ResetStack();
                    gSaveLoaderFlag |= 1;
                    gFirstCarBought = 1;
                    Save_Write();
                }
            }
        }
        else if (panel == PANEL_MENU)
        {
            Sound_PlayEvent(SOUND_CHOOSE, 1);
            switch (gContext->garageCursor)
            {
            case GARAGE_ROW_LOOKS:
                if (RowIsNotSpecial())
                {
                    Sound_PlayEvent(SOUND_CHOOSE, 1);
                    gContext->screenStarted = 0;
                    gContext->garageMenu = 0;
                    gContext->garageMode = PANEL_LOOKS;
                    gContext->garageStack[gContext->garageDepth] = gContext->garageCursor;
                    gContext->garageDepth++;
                    gContext->garageCursor = 0;
                }
                break;
            case GARAGE_ROW_PERFORMANCE:
                Sound_PlayEvent(SOUND_CHOOSE, 1);
                gExitCode = EXIT_BACK;
                gContext->requestedScreen = SCREEN_PERFORMANCE;
                gScreenFade = FADE_OUT;
                break;
            case GARAGE_ROW_LEAVE:
                if (gContext->careerRace == 1)
                {
                    Sound_PlayEvent(SOUND_CHOOSE, 1);
                    if ((s8)gContext->requestedScreen == SCREEN_CHALLENGE)
                    {
                        gContext->menuCursor = CHALLENGE_ROW_GARAGE;
                        gExitCode = EXIT_LEAVE;
                    }
                    else
                        gExitCode = EXIT_BACK;
                    gScreenFade = FADE_OUT;
                }
                break;
            }
        }
        else if (panel == 2)
        {
            Sound_PlayEvent(SOUND_CHOOSE, 1);
            gContext->garageMode = PANEL_MENU;
            if (!RowIsNotSpecial())
                gContext->garageCursor = GARAGE_ROW_PERFORMANCE;
        }
        else if (panel == PANEL_LOOKS)
        {
            Sound_PlayEvent(SOUND_CHOOSE, 1);
            gContext->garageMode = PANEL_MENU;
            if (!RowIsNotSpecial())
                gContext->garageCursor = GARAGE_ROW_PERFORMANCE;
        }
    }

    if ((gKeysPressed & BUTTON_B) && !(gKeysHeld & (BUTTON_L | BUTTON_R)))
    {
        if (gLinkMode != LINK_NONE)
        {
            Sound_PlayEvent(SOUND_BACK, 1);
            gExitCode = EXIT_LEAVE;
            gScreenFade = FADE_OUT;
            if (Lobby_IsHost())
                gContext->requestedScreen = SCREEN_CUSTOM_RACE;
            else
                gContext->requestedScreen = SCREEN_MAIN_MENU;
        }
        else
        {
            s32 panel = gContext->garageMode;

            if (panel == PANEL_LIST)
            {
                if (!Car_GetOwned())
                    goto frame;
                if (gContext->careerRace == 0)
                {
                    Sound_PlayEvent(SOUND_BACK, 1);
                    gExitCode = EXIT_LEAVE;
                    gContext->requestedScreen = SCREEN_MAIN_MENU;
                }
                else
                {
                    Sound_PlayEvent(SOUND_BACK, 1);
                    if ((s8)gContext->requestedScreen == SCREEN_CHALLENGE)
                    {
                        gExitCode = EXIT_LEAVE;
                        gContext->menuCursor = CHALLENGE_ROW_GARAGE;
                    }
                    else
                        gExitCode = EXIT_BACK;
                }
                gScreenFade = FADE_OUT;
            }
            else if (panel == PANEL_MENU)
            {
                Sound_PlayEvent(SOUND_BACK, 1);
                gContext->garageMode = PANEL_LIST;
                Garage_DrawFrame(world);
            }
            else if (panel == 2)
            {
                Sound_PlayEvent(SOUND_BACK, 1);
                gContext->garageMode = PANEL_MENU;
                if (!RowIsNotSpecial())
                    gContext->garageCursor = GARAGE_ROW_PERFORMANCE;
            }
            else if (panel == PANEL_LOOKS)
            {
                Sound_PlayEvent(SOUND_BACK, 1);
                gContext->garageMode = PANEL_MENU;
                if (!RowIsNotSpecial())
                    gContext->garageCursor = GARAGE_ROW_PERFORMANCE;
            }
            else
            {
                Sound_PlayEvent(SOUND_BACK, 1);
                gExitCode = 1;
                gScreenFade = FADE_OUT;
                if (gLinkMode != LINK_NONE)
                {
                    s32 kind = -1;

                    if (gSceneKindCount > 0)
                        kind = gSceneKinds[--gSceneKindCount];
                    if (kind >= 0)
                    {
                        gUnusedLeaveFlag = 0;
                        gUnusedLeaveValue = kind;
                    }
                    else
                        gUnusedLeaveFlag = 1;
                }
                else
                    gUnusedLeaveFlag = 1;
            }
        }
    }

frame:
    gGarageCar = gCurrentCar;
    if (gContext->garageMode != PANEL_LOOKS)
        RunScene();
    if (gScreenFade == 0 && gLinkMode != LINK_NONE)
        Palette_LoadAll(gPaletteShadow);
    if (gKeysHeld & (BUTTON_L | BUTTON_R))
    {
        Hud_Reset(FALSE);
        return 1;
    }
    Garage_DrawCarPanel(world);
    if (gContext->garageMode == PANEL_LIST)
    {
        Hud_Reset(TRUE);
        Hud_SetCarGauges(world, 0);
        Garage_DrawArrows(world);
    }
    else
        Hud_Reset(FALSE);
    return 1;
}
