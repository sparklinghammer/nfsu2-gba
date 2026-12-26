/* rom:0x136C2C..0x136D3C -- the sound driver's rows: a row of the
 * current player's module decoded and applied, and the loop flag
 * (specs/NFSU2_AUDIO.md). The channel row decoder before it, at
 * Player_DecodeChannelRow (0x08136B68), ends src/game/sound_tick.c. */
#include "global.h"
#include "sound_driver.h"

void Effect_ApplyRow(const u8 *cell, struct SoundChannel *channel);

/* rom:0x136C2C -- a row of the current player's module: each music
 * channel's cell decoded and applied to its channel (Effect_ApplyRow); at
 * the pattern's last row the order list moves on, and past its end the
 * module loops, or stops when the engine's loop flag (loop) is clear.
 * Nothing while the clamps' gate is clear. */
void Player_DecodeRow(void)
{
    struct SoundChannel *channels;
    const u8 *block;
    u32 row;
    s32 i;

    if (gSoundEngine->musicPlaying == 0)
        return;
    channels = gSoundPlayer->channels;
    gSoundPlayer->volumeTick = 0;
    gSoundPlayer->arpeggioTick = 0;
    gSoundPlayer->patternBroken = 0;
    block = NULL;
    row = gSoundPlayer->row;
    for (i = 0; i < gSoundPlayer->musicChannels; i++)
        block = Player_DecodeChannelRow(&gSoundPlayer->decoders[i], (const u32 *)block, row);
    gSoundPlayer->row++;
    for (i = 0; i < gSoundPlayer->musicChannels; i++)
        Effect_ApplyRow(gSoundPlayer->decoders[i].cell, &channels[i]);
    if (gSoundPlayer->row == gSoundPlayer->patternRows)
    {
        if (++gSoundPlayer->orderIndex >= (u32)gSoundPlayer->module->orderCount)
        {
            gSoundPlayer->orderIndex = 0;
            gSoundPlayer->loopCount++;
            if (gSoundEngine->loop == 0)
                gSoundEngine->musicPlaying = 0;
        }
        gSoundPlayer->row = 0;
    }
}

/* rom:0x136D28 -- whether the music loops at the end of its order list
 * (Sound_Start passes 1). */
void Music_SetLoop(s32 loop)
{
    gSoundEngine->loop = loop;
}
