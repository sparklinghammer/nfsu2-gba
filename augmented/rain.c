/* The rain switched on (augmented build only; scripts/build_augmented.py).
 *
 * The cartridge keeps the rain's two routines (src/game/rain.c), which nothing calls,
 * and the memory of its drops. Three things stop it from falling:
 *
 * - no race sets gRaining, scatters the drops or moves them;
 * - the drops are the effects 12 to 43 of a list that now has 32: they would be written
 *   past its end;
 * - the drop's tile, 510, holds no drop, and the smoke's last frame (508 to 511) is
 *   loaded over it once the countdown ends. The drop's own picture is not known.
 *
 * So a race's list is made longer, and a new drop is drawn in a tile that no display of
 * a race uses (326 to 413 are free). The game's two routines are called where the race
 * opens and at each of its frames. The rest is the game's own: how the drops start, fall,
 * and hide under a roof. */
#include "global.h"
#include "effects.h"
#include "game_state.h"
#include "link_exchange.h"
#include "fixed_math.h"
#include "hud.h"
#include "race.h"
#include "scene.h"
#include "extras.h"

void Rain_Scatter(void);
void Rain_Move(struct World *world);
void Countdown_Run(struct World *world);
s32 Oam_CopyTiles(u16 tile, u32 colours256, const void *tiles, u32 count);

extern s32 gRaining;

#define DRY             0
#define HEAVY_RAIN      1               /* what Rain_Move tests */
#define LIGHT_RAIN      2

#define FIRST_DROP      12
#define DROPS           32
#define DROP_TILE       326
#define OUT_OF_SIGHT    (-40)           /* a line: above the screen */

/* The drop: a streak of the sprites' palette 14, white to pale blue. */
static const u32 sDropTile[8] =
{
    0x00010000,
    0x00010000,
    0x00013000,
    0x00001000,
    0x00001000,
    0x00001300,
    0x00000100,
    0x00000100,
};

/* The weather of the race that opens, by the EXTRAS menu's switch; off, no random number
 * is drawn. The link's two consoles draw theirs in step: a race over the link stays dry. */
static s32 ChooseWeather(void)
{
    if (gLinkMode != LINK_NONE)
        return DRY;
    switch (EXTRA(EXTRA_RAIN))
    {
    case RAIN_LIGHT:
        return LIGHT_RAIN;
    case RAIN_HEAVY:
        return HEAVY_RAIN;
    case RAIN_RANDOM:
        return Random_Next() % 3;
    default:
        return DRY;
    }
}

/* In place of the race's SpriteList_Create: a list long enough for the drops, and the
 * drops scattered when it rains. */
struct EffectGroup *Rain_CreateEffects(struct EffectGroup *list, s32 count, s32 last)
{
    struct EffectGroup *made;
    s32 i;

    gRaining = ChooseWeather();
    if (gRaining == DRY)
        return SpriteList_Create(list, count, last);
    made = SpriteList_Create(list, count + DROPS, last);
    if (made == NULL)
    {
        gRaining = DRY;
        return NULL;
    }
    Rain_Scatter();
    Oam_CopyTiles(DROP_TILE, 0, sDropTile, 1);
    for (i = FIRST_DROP; i < FIRST_DROP + DROPS; i++)
        list->entries[i].frame = DROP_TILE;
    return made;
}

/* The drops put above the screen, until Rain_Move places them again. They stay in use:
 * an entry set free would be taken by the smoke or the lamps, which leave their picture
 * in it. */
static void HideDrops(void)
{
    s32 i;

    for (i = FIRST_DROP; i < FIRST_DROP + DROPS; i++)
        gEffectGroup.entries[i].y = OUT_OF_SIGHT;
}

/* In place of the race frame's Countdown_Run: the drops moved, then the countdown.
 * On the race's last frame they go: the pages that follow would still show them. */
void Rain_RunFrame(struct World *world)
{
    if (gRaining != DRY)
    {
        Rain_Move(world);
        if (gExitCode != 0 && gScreenFade == 0)
            HideDrops();
    }
    Countdown_Run(world);
}

/* In place of the pause's Hud_Reset: the drops go with the race's display, and
 * Rain_RunFrame brings them back. */
void Rain_HideForPause(s32 shown)
{
    if (gRaining != DRY)
        HideDrops();
    Hud_Reset(shown);
}
