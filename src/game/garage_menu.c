/* rom:0x120284..0x12111C -- the garage's car menu (Garage_Run's panel 1,
 * src/game/garage.c): its frame and its draw.
 *
 * The menus are records of 13 bytes at sGarageMenus (0x0878D35C) (the count
 * of rows, the first row's index in sGarageRows (0x0878D384), the menu to go
 * back to or -1), the context's garageMenu the menu shown and garageMenuFirstRow its first
 * row; the rows are records of 16 bytes at 0x0878D384 (a name, the car
 * profile's field the row sets or -1 for a row that opens another menu, the
 * menu it opens, the turn the car is shown at, the list of the options'
 * names). The cursor is garageCursor, the rows chosen on the way kept at garageStack
 * (garageDepth of them).
 *
 * The frame (CarMenu_Run): on entry the garage's car (gGarageCar, 0x03005880)
 * is the car being driven and its profile is kept aside (gKeptProfile,
 * 0x030058C0) to be tried on. A on a row that opens a menu goes into it; on a
 * look's row it shows that look (levelsShown set, the car turned to the row's
 * angle by gGarageTurnSpeed (0x030060AC)); on a shown look it buys the level
 * tried (Shop_BuyLook, through the step Steps_FindStep finds) or says the
 * part is already installed. B leaves the look, puts the kept level back and
 * draws the car again, or goes back a menu, or leaves the garage menu (the
 * save written; the frame then answers 1). Up and down move the cursor over
 * the rows, putting back any level tried; left and right try the levels down
 * to 0 and up to the field's highest (47 for the paint and the vinyl, fields
 * 6 and 7), one every six frames (garageWait), the car drawn again
 * (GaragePreview_Draw) once the level settles (garageDrawnLevel the last drawn). With a
 * shoulder button held, nothing moves and the draw shows only the hints.
 *
 * The draw (CarMenu_Draw): the car's name, then either the menu's rows or the
 * look shown: its option's name centred with its number before it, a picture
 * before it (locked, fitted or not), the arrows left and right (dark at
 * either end) and a line under it, PART IS LOCKED when the step's look
 * (sLooksForSale, 0x0878DEC4, eleven a step) is not yet in the catalogue,
 * PART INSTALLED when the garage's car already has that level. For the cars
 * Car_HasNoBodyKit accepts (4, 9 and 13) a row whose fitsAnyCar is clear
 * cannot be changed: it is drawn in colour 48 and A and the arrows leave it
 * alone. Readings by the code, the texts' names from
 * reports/strings_keyed.json; the draw takes the look's step back by one at
 * its end, as the cartridge does. */
#include "global.h"
#include "message_box.h"
#include "world.h"
#include "engine_text.h"
#include "career.h"
#include "cars.h"
#include "front_end.h"
#include "memory.h"
#include "pictures.h"
#include "save.h"
#include "screens.h"
#include "text.h"
#include "sound.h"
#include "game_state.h"
#include "text_ids.h"
#include "menu_common.h"

s32 CarMenu_Draw(struct World *world, u8 skip);

#define SHOULDERS           (BUTTON_L | BUTTON_R)
#define SOUND_BOUGHT        0
#define TURN_SPEED          0x200
#define REPEAT_DELAY        6
/* The menu's row under the cursor. */
#define CURSOR_ROW          sGarageRows[gContext->garageMenuFirstRow + gContext->garageCursor]

/* The level of the part being changed: shown on the car, fitted to it, and the
 * highest there is. */
#define SHOWN_LEVEL         gKeptProfile.partLevels[(s16)gContext->packageField]
#define FITTED_LEVEL        gCarProfiles[gGarageCar].partLevels[(s16)gContext->packageField]
#define HIGHEST_LEVEL       sGarageFieldMaxLevels[(s16)gContext->packageField]

#define COLOUR_FIXED        COLOUR_GREY              /* a row the car cannot change */
#define COLOUR_TITLE        COLOUR_RED
#define LOOK_Y              116
#define CENTRE_X            120
#define LOOKS_A_STEP        11
#define FIELD_PAINT         6               /* fields 6 and 7 count their options from 1 */
#define FIELD_LAST_OPTION   47

/* Whether a profile field is the paint's or the vinyl's (6 or 7). */
#define IS_PAINT(field)     ((u16)((field) - FIELD_PAINT) <= 1)

/* Whether the car may not change a row (an index into 0x0878D384): for
 * the cars 4, 9 and 13, a row whose second flag is clear. */
#define ROW_FIXED(row)      (Car_HasNoBodyKit(gCurrentCar) && sGarageRows[row].fitsAnyCar == 0)

/* rom:0x120284 -- the car menu's frame; 1 once the player leaves it. */
s32 CarMenu_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gGarageCar = gCurrentCar;
        Memory_Copy(&gKeptProfile, &gCarProfiles[gCurrentCar], sizeof(struct CarProfile), BY_BYTES);
        gContext->garageMenuFirstRow = sGarageMenus[gContext->garageMenu].rows[0];
        gContext->packageField = CURSOR_ROW.field;
        gContext->garageDrawnLevel = SHOWN_LEVEL;
        gContext->garageWait = -1;
        gContext->levelsShown = 0;
    }
    if (gKeysHeld & SHOULDERS)
        CarMenu_Draw(world, 1);
    else
        CarMenu_Draw(world, 0);
    if ((gKeysPressed & BUTTON_A) && !(gKeysHeld & SHOULDERS) && gContext->garageWait == -1)
    {
        if ((s16)gContext->packageField == NO_FIELD)
        {
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            gContext->screenStarted = 0;
            gContext->garageMenu = CURSOR_ROW.submenu;
            gContext->garageStack[gContext->garageDepth] = gContext->garageCursor;
            gContext->garageDepth++;
            gContext->garageCursor = 0;
        }
        else if (gContext->levelsShown)
        {
            if (!ROW_FIXED(gContext->garageMenuFirstRow + gContext->garageCursor))
            {
                if (FITTED_LEVEL
                    == SHOWN_LEVEL)
                    MessageBox_Show(TEXT_UPGRADE_ALREADY_INSTALLED, MESSAGE_NO_LINE, NULL, BOX_FILL,
                                    BOX_COLOUR, BOX_COLOUR);
                else
                {
                    gContext->levelBefore = SHOWN_LEVEL;
                    gContext->levelBought = Steps_FindStep(gContext->packageField,
                                                           gContext->levelBefore);
                    if (!Shop_BuyLook(gContext->packageField, gContext->levelBefore,
                                      gContext->levelBought))
                    {
                        Sound_PlayEvent(SOUND_BOUGHT, 1);
                        FITTED_LEVEL = gContext->levelBefore;
                    }
                }
            }
        }
        else if (!ROW_FIXED(gContext->garageMenuFirstRow + gContext->garageCursor))
        {
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            gContext->levelsShown = 1;
            gContext->garageRowTurn = CURSOR_ROW.angle;
            gGarageTurnSpeed = TURN_SPEED;
        }
    }
    if (gContext->levelsShown && gViewHeading.y == gContext->garageRowTurn)
        gGarageTurnSpeed = 0;
    if ((gKeysPressed & BUTTON_B) && !(gKeysHeld & SHOULDERS))
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        if (gContext->levelsShown)
        {
            gContext->levelsShown = 0;
            SHOWN_LEVEL
                = FITTED_LEVEL;
            GaragePreview_Draw();
        }
        else
        {
            gContext->garageDepth--;
            gContext->garageCursor = gContext->garageStack[gContext->garageDepth];
            if (sGarageMenus[gContext->garageMenu].parent == NO_MENU)
            {
                Save_Write();
                return 1;
            }
            gContext->screenStarted = 0;
            gContext->garageMenu = sGarageMenus[gContext->garageMenu].parent;
        }
    }
    if (!gContext->levelsShown)
    {
        if ((gKeysPressed & BUTTON_UP) && !(gKeysHeld & SHOULDERS))
        {
            gContext->garageCursor--;
            if (gContext->garageCursor < 0)
                gContext->garageCursor = 0;
            else
            {
                if (SHOWN_LEVEL
                    != FITTED_LEVEL)
                {
                    SHOWN_LEVEL
                        = FITTED_LEVEL;
                    GaragePreview_Draw();
                }
                Sound_PlayEvent(SOUND_MOVE, 1);
                gContext->packageField = CURSOR_ROW.field;
                gContext->garageDrawnLevel = SHOWN_LEVEL;
            }
        }
        if ((gKeysPressed & BUTTON_DOWN) && !(gKeysHeld & SHOULDERS))
        {
            gContext->garageCursor++;
            if (gContext->garageCursor > sGarageMenus[gContext->garageMenu].count - 1)
                gContext->garageCursor = sGarageMenus[gContext->garageMenu].count - 1;
            else
            {
                if (SHOWN_LEVEL
                    != FITTED_LEVEL)
                {
                    SHOWN_LEVEL
                        = FITTED_LEVEL;
                    GaragePreview_Draw();
                }
                Sound_PlayEvent(SOUND_MOVE, 1);
                gContext->packageField = CURSOR_ROW.field;
                gContext->garageDrawnLevel = SHOWN_LEVEL;
            }
        }
    }
    if (gContext->levelsShown && gContext->garageWait < 2
        && !ROW_FIXED(gContext->garageMenuFirstRow + gContext->garageCursor))
    {
        if ((gKeysHeld & (SHOULDERS | BUTTON_LEFT)) == BUTTON_LEFT)
        {
            SHOWN_LEVEL--;
            if (SHOWN_LEVEL < 0)
                SHOWN_LEVEL = 0;
            else
            {
                Sound_PlayEvent(SOUND_MOVE, 1);
                gContext->garageWait = REPEAT_DELAY;
            }
        }
        if ((gKeysHeld & (SHOULDERS | BUTTON_RIGHT)) == BUTTON_RIGHT)
        {
            if (IS_PAINT(gContext->packageField))
            {
                SHOWN_LEVEL++;
                if (SHOWN_LEVEL > FIELD_LAST_OPTION)
                    SHOWN_LEVEL = FIELD_LAST_OPTION;
                else
                {
                    Sound_PlayEvent(SOUND_MOVE, 1);
                    gContext->garageWait = REPEAT_DELAY;
                }
            }
            else
            {
                SHOWN_LEVEL++;
                if (SHOWN_LEVEL > HIGHEST_LEVEL)
                    SHOWN_LEVEL = HIGHEST_LEVEL;
                else
                {
                    Sound_PlayEvent(SOUND_MOVE, 1);
                    gContext->garageWait = REPEAT_DELAY;
                }
            }
        }
    }
    if (gContext->garageWait < 0)
    {
        if (gContext->garageDrawnLevel != SHOWN_LEVEL)
        {
            GaragePreview_Draw();
            gContext->garageDrawnLevel = SHOWN_LEVEL;
        }
    }
    else
        gContext->garageWait--;
    return 0;
}

/* rom:0x120A98 -- the car menu drawn; with skip set (a shoulder button held,
 * CarMenu_Run) only the hints. */
s32 CarMenu_Draw(struct World *world, u8 skip)
{
    char text[104];             /* its size from the frame */
    s32 x = 8;
    s32 y;
    s32 i;

    if (skip)
    {
        FrontEnd_DrawHints(world, HINTS_MENU);
        return 0;
    }
    Text_DrawStyled(STYLE_SMALL, sCarMenuNames[gCurrentCar].name, x, 28, ALIGN_LEFT, COLOUR_TITLE);
    y = 44;
    if (!gContext->levelsShown)
    {
        for (i = 0; i < sGarageMenus[gContext->garageMenu].count; i++)
        {
            s32 colour;

            if (i == gContext->garageCursor)
            {
                if (ROW_FIXED(gContext->garageMenuFirstRow + i)
                    && sGarageRows[gContext->garageMenuFirstRow + i].field > NO_FIELD)
                    colour = COLOUR_LIT;
                else
                    colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
            }
            else if (ROW_FIXED(gContext->garageMenuFirstRow + i)
                     && sGarageRows[gContext->garageMenuFirstRow + i].field > NO_FIELD)
                colour = COLOUR_FIXED;
            else
                colour = COLOUR_ROW;
            Text_DrawStyled(STYLE_SMALL, sGarageRows[gContext->garageMenuFirstRow + i].name, x, y,
                            ALIGN_LEFT, colour);
            y += LIST_ROW_HEIGHT;
        }
    }
    if (gContext->levelsShown)
    {
        s32 look;
        s32 width;
        bool32 paint;
        s32 right;
        s32 level;

        y = LOOK_Y;
        gContext->levelBefore = SHOWN_LEVEL;
        gContext->levelBought = Steps_FindStep(gContext->packageField, gContext->levelBefore);
        look = (gContext->levelBought - 1) * LOOKS_A_STEP + (s16)gContext->packageField;
        /* the option's name, centred */
        if (IS_PAINT(gContext->packageField))
            width = Text_Width(&sSmallStyle, Text_ResolveString(gLanguage,
                CURSOR_ROW.options[gContext->levelBefore]));
        else if (gContext->levelBefore == 0)
            width = Text_Width(&sSmallStyle, Text_ResolveString(gLanguage, TEXT_UNMODIFIED));
        else
            width = Text_Width(&sSmallStyle, Text_ResolveString(gLanguage,
                CURSOR_ROW.options[gContext->levelBefore - 1]));
        x = CENTRE_X - (width >> 1);
        if (!Catalogue_TestGate(sLooksForSale[look].gate) && gContext->levelBought)
            Picture_DrawWithFlags(world, PICTURE_LOCKED, x - 16, y - 2);
        else if (FITTED_LEVEL
                 == SHOWN_LEVEL)
            Picture_DrawWithFlags(world, PICTURE_FITTED, x - 16, y - 2);
        else
            Picture_DrawWithFlags(world, PICTURE_NOT_FITTED, x - 16, y - 2);
        if (IS_PAINT(gContext->packageField))
        {
            if (gContext->levelBought == 0)
                Text_FormatNumber(gContext->levelBought + 1, text);
            else
                Text_FormatNumber(gContext->levelBought, text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x - 12, y, ALIGN_LEFT, COLOUR_LIT);
            Text_DrawStyled(STYLE_SMALL,
                CURSOR_ROW.options[gContext->levelBefore],
                x, y, ALIGN_LEFT, COLOUR_LIT);
            paint = TRUE;
        }
        else
        {
            Text_FormatNumber(gContext->levelBought, text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x - 12, y, ALIGN_LEFT, COLOUR_LIT);
            paint = FALSE;
            if (gContext->levelBefore == 0)
                Text_DrawStyled(STYLE_SMALL, TEXT_UNMODIFIED, x, y, ALIGN_LEFT, COLOUR_LIT);
            else
                Text_DrawStyled(STYLE_SMALL,
                    CURSOR_ROW.options[gContext->levelBefore - 1],
                    x, y, ALIGN_LEFT, COLOUR_LIT);
        }
        /* the arrows, dark at either end */
        right = x + width + 2;
        if (SHOWN_LEVEL == 0)
            FrontEnd_DrawLeftArrow(world, x - 30, y - 1, TRUE, FALSE);
        else
            FrontEnd_DrawLeftArrow(world, x - 30, y - 1, TRUE, TRUE);
        level = SHOWN_LEVEL;
        if ((!paint && level == HIGHEST_LEVEL)
            || (paint && level == FIELD_LAST_OPTION))
            FrontEnd_DrawRightArrow(world, right, y - 1, TRUE, FALSE);
        else
            FrontEnd_DrawRightArrow(world, right, y - 1, TRUE, TRUE);
        /* the line under it */
        if (gContext->levelBought == 0)
        {
            if (FITTED_LEVEL
                == SHOWN_LEVEL
                && IS_PAINT(gContext->packageField))
                Text_DrawStyled(STYLE_SMALL, TEXT_UPGRADE_INSTALLED, CENTRE_X, y + 12, ALIGN_CENTRE,
                                COLOUR_TITLE);
        }
        else
        {
            gContext->levelBought--;
            look = gContext->levelBought * LOOKS_A_STEP + (s16)gContext->packageField;
            if (!Catalogue_TestGate(sLooksForSale[look].gate))
                Text_DrawStyled(STYLE_SMALL, TEXT_PART_IS_LOCKED, CENTRE_X, y + 12, ALIGN_CENTRE,
                                COLOUR_TITLE);
            else if (FITTED_LEVEL
                     == SHOWN_LEVEL)
                Text_DrawStyled(STYLE_SMALL, TEXT_UPGRADE_INSTALLED, CENTRE_X, y + 12, ALIGN_CENTRE,
                                COLOUR_TITLE);
        }
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    return 0;
}
