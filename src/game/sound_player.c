/* rom:0x135F60..0x136090 -- the sound driver's two players: a module asked
 * for, then opened by the tick on the first or the second player
 * (specs/NFSU2_AUDIO.md; the engine object's two players are its +0x5C and
 * +0xBFC members). The sound's stop, Driver_Stop (0x08136090), begins
 * src/game/sound_output.c. */
#include "global.h"
#include "sound_driver.h"
#include "sound.h"

void *memcpy(void *destination, const void *source, u32 bytes);   /* newlib's (src/libc/memcpy.c) */

/* rom:0x135F60 -- asks for a module on the first player; the tick opens
 * it (find_music_map.START_ENTRY). */
void Player_Start(const void *module)
{
    gSoundEngine->pendingModules[0] = module;
}

/* rom:0x135F74 -- the tick's first module-open path: a module asked for
 * on the first player is reserved (Sound_Reserve checks its 'GBAMOD30'
 * magic) and started. */
void Player_OpenModule(void)
{
    struct SoundEngine *engine = gSoundEngine;
    const void *module = engine->pendingModules[0];

    if (module != NULL)
    {
        engine->pendingModules[0] = NULL;
        gSoundPlayer = &engine->players[0];
        gSoundPlayer->loopCount = 0;
        Music_Silence();
        if (Sound_Reserve(gSoundPlayer, module))
            Player_StartAtOrder(0);
    }
}

/* rom:0x135FB8 -- copies a player's effect channels, which follow its
 * music channels, over another player's. */
void Player_CopyEffectChannels(struct SoundPlayer *destination, struct SoundPlayer *source)
{
    memcpy(CHANNEL_AT(destination, destination->musicChannels),
                 CHANNEL_AT(source, source->musicChannels),
                 source->effectChannels * sizeof(struct SoundChannel));
}

/* rom:0x135FF0 -- the tick's second module-open path, on the second
 * player, which takes the first player's effects. Nothing is opened while
 * the engine's +0x40 is set and the current player's row is not a
 * multiple of four: the second module waits for a beat.
 * A request at restorePlayer makes the first player current again, with the
 * second's effects. */
void Player_OpenModuleAgain(void)
{
    struct SoundEngine *engine = gSoundEngine;
    const void *module;

    if (engine->waitForBeat != 0 && (gSoundPlayer->row & 3))
        return;
    module = engine->pendingModules[1];
    if (module != NULL)
    {
        engine->pendingModules[1] = NULL;
        engine->restorePlayer = 0;
        gSoundPlayer = &gSoundEngine->players[1];
        gSoundPlayer->loopCount = 0;
        Music_Silence();
        if (Sound_Reserve(gSoundPlayer, module))
        {
            Player_StartAtOrder(0);
            Player_CopyEffectChannels(&gSoundEngine->players[1], &gSoundEngine->players[0]);
        }
    }
    engine = gSoundEngine;
    if (engine->restorePlayer)
    {
        gSoundPlayer = &engine->players[0];
        engine->restorePlayer = 0;
        Player_CopyEffectChannels(&gSoundEngine->players[0], &gSoundEngine->players[1]);
    }
}
