/* rom:0x1372F4..0x13773C -- the sound driver's effects: one started on an
 * effect channel the driver chooses by priority (nothing calls it) or on
 * the one given, its rate and gain changed, silenced, tested, and the
 * volume slide of a channel (specs/NFSU2_AUDIO.md). The effects mixer
 * before them is src/game/sound_mix_effects.c; the effects after them
 * (portamento, vibrato, the two pitch slides) are src/game/sound_gain.c. */
#include "global.h"
#include "sound_driver.h"

s32 Div(s32 numerator, s32 denominator);

#define EFFECT_BAD_ID       (-2)
#define EFFECT_BAD_CHANNEL  (-3)
#define EFFECT_NO_CHANNEL   (-4)
#define GAIN_FULL           64
#define PLAY_REFUSED        (-1)    /* Effects_PlayUnused: no such effect, or no channel */
#define NO_CHANNEL          (-1)
#define PRIORITY_FREE       (-1)    /* a channel's priority when it is free */
#define PRIORITY_KEPT       0x7FFF  /* never taken from a channel playing */

/* rom:0x1372F4 -- an effect started on an effect channel the driver
 * chooses, given a priority where Effects_Play takes a channel: first a
 * free channel (finished, its limit at most 2, or silent; the free ones
 * are marked -1 on the way), else the first of a lower priority, else the
 * one furthest along among those neither kept (0x7FFF) nor looping. The
 * channel takes the priority. Answers the channel, counted from the first
 * effect channel, or -1 (no such effect, no channel). Nothing in the
 * cartridge calls it. The third pass never plays: it leaves the index at
 * the end of the channels, which the last test refuses, so only a free
 * channel or one of a lower priority is ever taken.
 * matching: furthest and found are set after the first channel's address,
 * furthest first (declared with their values, they are set the other way
 * round and the third pass's registers change); -1 into the 16-bit
 * priority is an "or" of 0xFFFF (a structure's 16-bit field is stored as
 * a bit field), kept because loop.c takes the constant out of the loop. */
s32 Effects_PlayUnused(u32 id, s32 rate, s32 priority, s32 gain)
{
    struct SoundChannel *target;
    const struct SoundEffect *effect;
    s32 i;

    if (id >= gSoundEngine->effectCount)
        return PLAY_REFUSED;

    /* a free channel */
    target = &gSoundPlayer->channels[gSoundPlayer->musicChannels];
    for (i = gSoundPlayer->musicChannels; i < gSoundPlayer->channelCount; target++, i++)
    {
        if (target->end <= 2)
            target->priority = PRIORITY_FREE;
        if (target->gain == 0)
            target->priority = PRIORITY_FREE;
        if (target->priority == PRIORITY_FREE)
        {
            target->priority = priority;
            break;
        }
    }

    /* else a channel of a lower priority */
    if (i == gSoundPlayer->channelCount)
    {
        target = &gSoundPlayer->channels[gSoundPlayer->musicChannels];
        for (i = gSoundPlayer->musicChannels; i < gSoundPlayer->channelCount; target++, i++)
        {
            if (target->priority < priority)
            {
                target->priority = priority;
                break;
            }
        }
    }

    /* else the one furthest along */
    if (i == gSoundPlayer->channelCount)
    {
        s32 found;
        u32 furthest;

        target = &gSoundPlayer->channels[gSoundPlayer->musicChannels];
        furthest = 0;
        found = NO_CHANNEL;
        for (i = gSoundPlayer->musicChannels; i < gSoundPlayer->channelCount; target++, i++)
        {
            if (target->priority != PRIORITY_KEPT && target->loopEnd == 0
                && target->position > furthest)
            {
                found = i;
                furthest = target->position;
            }
        }
        if (found == NO_CHANNEL)
            return PLAY_REFUSED;
        target = &gSoundPlayer->channels[found];
    }

    if (i == gSoundPlayer->channelCount)
        return PLAY_REFUSED;

    target->effect = id;
    effect = &gSoundEngine->effects[id];
    if (rate == 0)
        rate = effect->rate;
    target->sample = (const s8 *)gSoundEngine->effectData + effect->offset;
    target->end = effect->length << 12;
    target->loopStart = effect->loopStart;
    target->loopEnd = effect->loopEnd << 12;
    target->gain = gain;
    target->baseGain = gain;
    target->fineTune = effect->fineTune;
    target->pitch = 0xFFFF;
    target->position = 0;
    target->fineTune = 0;               /* the fine tune just copied is cleared */
    target->vibratoOffset = 0;
    target->step = Div(rate << 12, gSoundEngine->mixRate);
    target->looping = effect->looping;
    if (effect->looping)
    {
        target->end = effect->length * 2 - 0x40;
        target->unusedZeroA = 0;
        target->unusedZeroB = 0;
        target->loopSample = target->sample;
        target->unusedMinusOne = -1;
    }
    return i - gSoundPlayer->musicChannels;
}

/* rom:0x137514 -- an effect started on one of the effect channels (they
 * follow the music's): its sample, length and loop from the directory,
 * the gain, and the step for the rate given or the effect's own. A
 * looping effect keeps its sample to restart from. Answers the channel,
 * or -2 (no such effect), -3 or -4 (no such channel). */
s32 Effects_Play(u32 id, s32 rate, s32 channel, s32 gain)
{
    struct SoundChannel *target;
    const struct SoundEffect *effect;

    if (id >= gSoundEngine->effectCount)
        return EFFECT_BAD_ID;
    if (channel < 0)
        return EFFECT_BAD_CHANNEL;
    if (channel >= gSoundPlayer->effectChannels)
        return EFFECT_NO_CHANNEL;
    target = &gSoundPlayer->channels[gSoundPlayer->musicChannels + channel];
    target->effect = id;
    effect = &gSoundEngine->effects[id];
    if (rate == 0)
        rate = effect->rate;
    target->sample = (const s8 *)gSoundEngine->effectData + effect->offset;
    target->end = effect->length << 12;
    target->loopStart = effect->loopStart;
    target->loopEnd = effect->loopEnd << 12;
    target->gain = gain;
    target->baseGain = gain;
    target->fineTune = effect->fineTune;
    target->pitch = 0xFFFF;
    target->position = 0;
    target->fineTune = 0;               /* the fine tune just copied is cleared */
    target->vibratoOffset = 0;
    target->step = Div(rate << 12, gSoundEngine->mixRate);
    target->looping = effect->looping;
    if (effect->looping)
    {
        target->end = effect->length * 2 - 0x40;
        target->unusedZeroA = 0;
        target->unusedZeroB = 0;
        target->loopSample = target->sample;
        target->unusedMinusOne = -1;
    }
    return channel;
}

/* rom:0x137620 -- an effect channel's gain set and, given a rate, its
 * step. */
void EffectChannel_SetGain(u32 channel, s32 rate, s32 gain)
{
    struct SoundChannel *target;

    channel += gSoundPlayer->musicChannels;
    if (channel > PLAYER_CHANNELS - 1)
        return;
    target = &gSoundPlayer->channels[channel];
    target->gain = gain;
    target->baseGain = gain;
    if (rate != 0)
        target->step = Div(rate << 12, gSoundEngine->mixRate);
}

/* rom:0x137664 -- an effect channel silenced. */
void Channel_ZeroGain(u32 channel)
{
    struct SoundChannel *target;

    channel += gSoundPlayer->musicChannels;
    if (channel < gSoundPlayer->channelCount)
    {
        target = &gSoundPlayer->channels[channel];
        target->gain = 0;
        target->baseGain = 0;
    }
}

/* rom:0x137694 -- an effect channel's starting gain cleared. */
void EffectChannel_ClearGain(u32 channel)
{
    channel += gSoundPlayer->musicChannels;
    if (channel < gSoundPlayer->channelCount)
        CHANNEL_AT(gSoundPlayer, channel)->baseGain = 0;
}

/* rom:0x1376C0 -- whether an effect channel is still playing (its limit
 * above 2). */
s32 EffectChannel_IsPlaying(u32 channel)
{
    channel += gSoundPlayer->musicChannels;
    if (channel > PLAYER_CHANNELS - 1 || gSoundPlayer->channels[channel].end <= 2)
        return FALSE;
    return TRUE;
}

/* rom:0x1376F4 -- a channel's volume slide, while the player's slides
 * run: up by its step up, else down by its step down; kept in 0..64. */
void Effect_SlideVolume(struct SoundChannel *channel)
{
    u32 up = channel->volumeUp;
    u32 down = channel->volumeDown;

    if (gSoundPlayer->volumeTick != 0)
    {
        if (up != 0)
            channel->gain += up;
        else
            channel->gain -= down;
    }
    if (channel->gain < 0)
        channel->gain = 0;
    if (channel->gain > GAIN_FULL)
        channel->gain = GAIN_FULL;
}
