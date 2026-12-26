/* rom:0x102CF8..0x102E60 -- the race's start countdown (find_sound_effects.py
 * reads it: a glowing 3, then 2, then 1, twelve frames apart, over a
 * stationary car).
 *
 * Countdown_Run runs each frame. While the race's phase (gRacePhase,
 * 0x03000058) is 1 or 11 and no screen fade runs, it shows the digit as an
 * effect (picture 23 of the race's directory, grown with the time, at 56, 6),
 * the first beep at the very start; the time (gCountdownTime, 0x030000A8)
 * grows by 50000 over the frame step (gFrameRate, 0x03005814) and, past 16 in
 * its bits 10 up, starts again with the next digit loaded at tile 446 and a
 * beep, or, after the third, a last beep and RACE_RUNNING. Once the count is 3
 * outside those phases, the scene's three last steps run (race_scene.c) and
 * the count goes on. Countdown_IsLast is hidden in the listing. Readings by
 * the code. */
#include "global.h"
#include "effects.h"
#include "engine_oam.h"
#include "race.h"
#include "scene.h"
#include "sound.h"
#include "game_state.h"

#define DIGIT_X             56
#define DIGIT_Y             6
#define DIGIT_LENGTH        15          /* the time's bits 10 up a digit lasts */
#define EVENT_BEEP          0

/* One digit's tiles loaded: the picture holds the three, one after the
 * other. */
static inline void LoadDigit(const struct PictureEntry *entry, const u8 *store, s32 digit)
{
    Oam_CopyTiles(DIGIT_TILE, 0,
                  entry->offset + store + ((entry->width * entry->height * digit) >> 1),
                  (entry->width * entry->height) >> 6);
}

/* rom:0x102CF8 -- the start's countdown: while it runs, the digit shown as
 * an effect growing with the time, a beep at each digit and the race begun
 * after the third; once over, the particle and picture 53 tiles loaded once. */
void Countdown_Run(struct World *world)
{
    if ((gRacePhase == RACE_COUNTDOWN || gRacePhase == RACE_HELD)
        && gScreenFade == 0)
    {
        s32 count = gCountdownTime >> 10;
        const struct PictureEntry *entry = &sRacePictures[RACE_PICTURE_COUNTDOWN];
        struct Effect *effect = Effects_SpawnRefused(&gEffectGroup);

        if (effect != NULL)
        {
            effect->flags = EFFECT_ONCE | EFFECT_BLENDED;
            effect->angle = 0;
            effect->frame = DIGIT_TILE;
            effect->scaleX = (count << 4) + 64;
            effect->scaleY = (count << 4) + 64;
            effect->kind = 3;
            effect->x = DIGIT_X;
            effect->y = DIGIT_Y;
            effect->palette = entry->palette;
        }
        if (gCountdownTime == 0 && gShownDigits == 0)
            Sound_PlayEvent(EVENT_BEEP, 1);
        gCountdownTime += 50000 / gFrameRate;
        count = gCountdownTime >> 10;
        if (count > DIGIT_LENGTH)
        {
            const u8 *store = sRaceAssetStore;

            gCountdownTime = 0;
            count = ++gShownDigits;
            if (count == 3)
            {
                Sound_PlayEvent(EVENT_BEEP, 1);
                gRacePhase = RACE_RUNNING;
                effect->active = 0;         /* the cartridge's: not tested for NULL here */
            }
            else
            {
                LoadDigit(entry, store, count);
                /* matching: two tests, not one; written `== 1 || == 2`,
                 * agbcc folds them into a range check. */
                if (gShownDigits == 1)
                    Sound_PlayEvent(EVENT_BEEP, 1);
                else if (gShownDigits == 2)
                    Sound_PlayEvent(EVENT_BEEP, 1);
            }
        }
    }
    else if (gShownDigits == 3)
    {
        RaceScene_LoadParticleTiles(world, &sTrackScenes[gScene]);
        RaceScene_LoadPicture53Tiles(world, &sTrackScenes[gScene]);
        RaceScene_CountdownOverHook(world, &sTrackScenes[gScene]);
        gShownDigits++;
    }
}

/* rom:0x102E54 (hidden in the listing) -- the third digit reached; no
 * caller in the code. */
bool32 Countdown_IsLast(s32 digits)
{
    if (digits == 3)
        return TRUE;
    return FALSE;
}
