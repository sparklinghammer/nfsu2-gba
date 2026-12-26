/* rom:0x122894..0x122C98 -- the AUDIO screen: its frame and its drawing.
 *
 * AudioMenu_Run keeps the two volumes on entry, sets the two rows up and
 * steps the lit one; AudioMenu_Draw draws them. The rows are the
 * context's setting rows (menu.settings), as for SETTINGS
 * (profile_screens.c). Readings by the code; the screen's name is its
 * title's text. */
#include "global.h"
#include "front_end.h"
#include "world.h"
#include "pictures.h"
#include "save.h"
#include "screens.h"
#include "sound.h"
#include "text.h"
#include "game_state.h"
#include "link_exchange.h"
#include "race.h"
#include "text_ids.h"

s32 AudioMenu_Draw(struct World *world);

#define AUDIO_ROWS          2
#define LABEL_OFFSET        72          /* the label's x from the menu's */
#define BAR_OFFSET          80          /* the bar's x from the menu's */
#define BAR_DROP            5           /* the bar's y under the label's */
#define KNOB_STEP           8           /* the knob's pixels for a step of the value */
#define PICTURE_BAR         25
#define PICTURE_KNOB        26
#define VOLUME_TOP          8
#define VOLUME_STEP         4
#define ROW_MUSIC           0
#define ROW_EFFECTS         1

/* Whether the effects' volume is to be saved: yes, changed or not, as the
 * age is (setting_screens.c's AgeScreen_HasChanged has the reading). The
 * cartridge loads the two volumes, then tests a register set to 1.
 * matching: an inline function with two returns and a bool8 result, for
 * the effects alone. The music's own test, in the frame, is a real one
 * that jumps straight to the save; with both volumes in this function
 * that jump goes to the register's set (one instruction differs). */
static inline bool8 AudioMenu_HasEffectsChanged(void)
{
    if (gEffectsVolume != gContext->keptEffects)
        return TRUE;
    return TRUE;
}

/* rom:0x122894 -- AUDIO's frame: on entry the two volumes are
 * kept (keptMusic, keptEffects) and the two rows set up (MUSIC VOLUME 0x117 and
 * EFFECTS VOLUME 0x17E, 0 to 8, kinds 0 and 1); the draw (AudioMenu_Draw)
 * runs. A accepts and writes the save outside a link game (the
 * test of a changed volume is always true); B puts the kept volumes back,
 * sounds them and plays the sound of going back; both go back, to the pause's options when
 * the race's end is set (gRaceEnd then RACE_END_OPTIONS, the cursor 0). Up and
 * down move between the two rows; left and right step the lit
 * row's volume by 4, wrapping at its ends, and sound the new volumes. Returns 0. */
s32 AudioMenu_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gContext->menuCursor = 0;
        gContext->keptMusic = gMusicVolume;
        gContext->keptEffects = gEffectsVolume;
        gContext->menu.settings.rows[ROW_MUSIC].label = TEXT_MUSIC;
        gContext->menu.settings.rows[ROW_MUSIC].value = 0;
        gContext->menu.settings.rows[ROW_MUSIC].maximum = VOLUME_TOP;
        gContext->menu.settings.rows[ROW_MUSIC].shown = gMusicVolume;
        gContext->menu.settings.rows[ROW_MUSIC].isList = FALSE;
        gContext->menu.settings.rows[ROW_MUSIC].kind = ROW_MUSIC;
        gContext->menu.settings.rows[ROW_EFFECTS].label = TEXT_SFX;
        gContext->menu.settings.rows[ROW_EFFECTS].value = 0;
        gContext->menu.settings.rows[ROW_EFFECTS].maximum = VOLUME_TOP;
        gContext->menu.settings.rows[ROW_EFFECTS].shown = gEffectsVolume;
        gContext->menu.settings.rows[ROW_EFFECTS].isList = FALSE;
        gContext->menu.settings.rows[ROW_EFFECTS].kind = ROW_EFFECTS;
    }
    AudioMenu_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        if (gMusicVolume != gContext->keptMusic || AudioMenu_HasEffectsChanged())
            if (gLinkMode == LINK_NONE)
                Save_Write();
        if (gRaceEnd != RACE_END_NONE)
        {
            gContext->menuCursor = 0;
            gRaceEnd = RACE_END_OPTIONS;
        }
        else
            FrontEnd_GoBack();
    }
    if (gKeysPressed & BUTTON_B)
    {
        gMusicVolume = gContext->keptMusic;
        gEffectsVolume = gContext->keptEffects;
        if (gRaceEnd != RACE_END_NONE)
        {
            gContext->menuCursor = 0;
            gRaceEnd = RACE_END_OPTIONS;
        }
        else
            FrontEnd_GoBack();
        Effects_RefreshVolume();
        Music_RefreshVolume();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    if (gKeysPressed & BUTTON_UP)
    {
        if (gContext->menuCursor > 0)
        {
            gContext->menuCursor--;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        if (gContext->menuCursor <= 0)
        {
            gContext->menuCursor++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if (gKeysPressed & BUTTON_LEFT)
    {
        if (gContext->menu.settings.rows[gContext->menuCursor].shown
            == gContext->menu.settings.rows[gContext->menuCursor].value)
            gContext->menu.settings.rows[gContext->menuCursor].shown
                = gContext->menu.settings.rows[gContext->menuCursor].maximum;
        else
            gContext->menu.settings.rows[gContext->menuCursor].shown -= VOLUME_STEP;
        gMusicVolume = gContext->menu.settings.rows[ROW_MUSIC].shown;
        gEffectsVolume = gContext->menu.settings.rows[ROW_EFFECTS].shown;
        Effects_RefreshVolume();
        Music_RefreshVolume();
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if (gKeysPressed & BUTTON_RIGHT)
    {
        if (gContext->menu.settings.rows[gContext->menuCursor].shown
            == gContext->menu.settings.rows[gContext->menuCursor].maximum)
            gContext->menu.settings.rows[gContext->menuCursor].shown
                = gContext->menu.settings.rows[gContext->menuCursor].value;
        else
            gContext->menu.settings.rows[gContext->menuCursor].shown += VOLUME_STEP;
        gMusicVolume = gContext->menu.settings.rows[ROW_MUSIC].shown;
        gEffectsVolume = gContext->menu.settings.rows[ROW_EFFECTS].shown;
        Effects_RefreshVolume();
        Music_RefreshVolume();
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    return 0;
}

/* rom:0x122BB0 -- AUDIO drawn: each of its two rows (the music's and the
 * effects' volumes) its label, a bar and the bar's knob at eight pixels a
 * step of the value; the row under the cursor blinks, written as
 * options_screen.c's OPTIONS rows write it. */
s32 AudioMenu_Draw(struct World *world)
{
    char text[52];              /* matching: never written; the cartridge's frame keeps its room */
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_AUDIO);
    for (i = 0; i < AUDIO_ROWS; i++)
    {
        Text_DrawStyled(STYLE_LARGE, gContext->menu.settings.rows[i].label, x + LABEL_OFFSET, y,
                        ALIGN_RIGHT,
                        gContext->menuCursor == i ? (MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW)
                        : COLOUR_ROW);
        Picture_DrawWithFlags(world, PICTURE_BAR, x + BAR_OFFSET, y + BAR_DROP);
        Picture_DrawWithFlags(world, PICTURE_KNOB,
                              x + BAR_OFFSET + gContext->menu.settings.rows[i].shown * KNOB_STEP,
                              y + BAR_DROP);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_CHANGES);
    Menu_EndDraw(AUDIO_ROWS, 0);
    return 0;
}
