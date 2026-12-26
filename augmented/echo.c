/* The echo under a roof (augmented build only; scripts/build_augmented.py), behind EXTRAS's
 * switch.
 *
 * The sound driver has an echo that nothing switches on, and it is not used here, only the
 * words that it keeps in the engine. It would echo the music alone: the effects are mixed
 * after it. What it adds jumps every 704 samples, where its second place in the line goes
 * back to the start, and a sum too loud wraps round.
 *
 * So this is a line of the effects alone: what they played five frames ago comes back at
 * three eighths, again and again. The music is the player's, not the tunnel's: it stays as
 * it is. The echo takes no memory of the game's:
 *
 * - the line is in the end of the driver's block, 0x26AC bytes of which the engine has
 *   0x1E4C;
 * - the effects are first mixed apart, in what the driver leaves of its work buffer, in the
 *   console's fast memory.
 *
 * Every start of the driver clears the engine, so the echo ends with it. All this runs in
 * the frame's interrupt. */
#include "global.h"
#include "game_state.h"
#include "link_exchange.h"
#include "memory.h"
#include "sound_driver.h"
#include "extras.h"

#define RACE_RATE       10512           /* Hz: a race's. The menus' music has twice that */
#define HALF_SAMPLES    176             /* a frame's samples at this rate */
#define LINE_HALVES     5               /* the line's frames: 84 ms */
#define LEVEL_FULL      48              /* in 128ths; under 64, or the line would never empty */
#define LEVEL_STEP      4               /* a frame's: full, or gone, in a fifth of a second */
#define LOUDEST         127
#define LOWEST          (-128)

/* The driver's own words, for an echo that it never runs: with no echoBuffer it does not
 * look at them. */
#define ECHO_LEVEL(engine)  ((engine)->echoLevel)       /* what goes back into the line */
#define ECHO_PLACE(engine)  ((engine)->echoPositionA)   /* the line's half of this frame */
#define ECHO_LEFT(engine)   ((engine)->echoPositionB)   /* the halves that still hold a sound */

/* The effects and what the line gives back added to the music, and their sum, lowered, put
 * in the line. A sum too loud is cut. */
static void MixWithLine(s8 *buffer, const s8 *effects, s8 *line, s32 level)
{
    s32 i = 0;

    do
    {
        s32 sample = effects[i] + line[i];

        line[i] = (sample * level + 64) >> 7;
        sample += buffer[i];
        if ((u32)(sample - LOWEST) > LOUDEST - LOWEST)
            sample = sample < 0 ? LOWEST : LOUDEST;
        buffer[i] = sample;
    } while (++i < HALF_SAMPLES);
}

/* Whether the player hears a race from under a roof. The camera's flag stays set in the
 * pause and in the menus: only the main loop's phase tells them from the race. The rate is
 * the last thing that a start of the driver sets. */
static bool32 IsUnderRoof(struct SoundEngine *engine)
{
    return gMainPhase == MAIN_RUN_RACE && gContext->altEventSounds != 0
           && EXTRA(EXTRA_ECHO) != 0 && gLinkMode == LINK_NONE && engine->mixRate == RACE_RATE;
}

/* In place of Driver_FlipBuffers' Mixer_MixEffects. The line's level climbs under a roof and
 * falls out of it, a step a frame. At 0 the line fills with silence: once round, it is
 * clean, and the driver has its own call back. */
void Echo_MixEffects(s8 *buffer)
{
    struct SoundEngine *engine = gSoundEngine;
    s8 *effects;
    s8 *line;

    if (IsUnderRoof(engine))
    {
        if (ECHO_LEFT(engine) == 0)
            Memory_Fill((u8 *)engine + engine->objectSize, 0, LINE_HALVES * HALF_SAMPLES,
                        BY_WORDS);
        ECHO_LEFT(engine) = LINE_HALVES;
        if (ECHO_LEVEL(engine) < LEVEL_FULL)
            ECHO_LEVEL(engine) += LEVEL_STEP;
    }
    else if (ECHO_LEFT(engine) == 0)
    {
        Mixer_MixEffects(buffer);
        return;
    }
    else if (ECHO_LEVEL(engine) > 0)
        ECHO_LEVEL(engine) -= LEVEL_STEP;
    else
        ECHO_LEFT(engine)--;

    effects = (s8 *)engine->heapTop;
    Memory_Fill(effects, 0, HALF_SAMPLES, BY_WORDS);
    Mixer_MixEffects(effects);
    line = (s8 *)engine + engine->objectSize + ECHO_PLACE(engine) * HALF_SAMPLES;
    MixWithLine(buffer, effects, line, ECHO_LEVEL(engine));
    if (++ECHO_PLACE(engine) == LINE_HALVES)
        ECHO_PLACE(engine) = 0;
}
