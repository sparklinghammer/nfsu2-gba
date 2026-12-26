/* rom:0x137260..0x1372F4 -- the sound driver's effects mixer: the effect
 * channels, after the music's, mixed into a half (specs/NFSU2_AUDIO.md).
 * The echo before it ends src/game/sound_effects.c;
 * Effects_PlayUnused after it is the head of src/game/sound_play.c. */
#include "global.h"
#include "sound_driver.h"

/* The sound driver was linked with its own copy of libgcc's call through
 * r3 (rom:0x141360, src/game/sound_arm.s): agbcc's call through a pointer
 * names _call_via_r3, which here is that copy, not the runtime's at
 * rom:0x14E14C. */
asm(".set _call_via_r3, Driver_CallViaR3");

/* rom:0x137260 -- the effect channels (after the music's) mixed into a
 * half, once each, their gain scaled by the effects volume and the master
 * gain for the call. Channels whose limit is 2 or less are skipped. The
 * half is passed on through a local set after the first channel is read:
 * the cartridge copies the argument there, not at the entry. */
void Mixer_MixEffects(s8 *buffer)
{
    struct SoundChannel *channel;
    s32 saved;
    s32 gain;
    s32 first = gSoundPlayer->musicChannels;
    s8 *out = buffer;
    s32 i;

    channel = &gSoundPlayer->channels[first];
    for (i = first; i < gSoundPlayer->channelCount; channel++, i++)
    {
        if (channel->end <= 2)
            continue;
        saved = channel->gain;
        gain = (gSoundEngine->effectsVolume * saved) >> 6;
        gain = (gSoundEngine->masterGain * gain) >> 6;
        channel->gain = gain;
        if (gain < 0)
            channel->gain = 0;
        ((MixChannelFunc)gSoundEngine->mixer)(channel, out, gSoundEngine->bufferLength);
        channel->gain = saved;
    }
}
