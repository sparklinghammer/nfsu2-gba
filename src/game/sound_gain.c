/* rom:0x13773C..0x137C8C -- the sound driver: the tone portamento, the
 * vibrato, the two pitch slides (the tracker's effects 2 and 1), a
 * channel's gain restored, and the effects tick that runs them all. */
#include "global.h"
#include "sound_driver.h"

s32 Div(s32 numerator, s32 denominator);

/* rom:0x13773C -- a tone portamento's step. Mode B moves a period offset
 * toward the target note's period and snaps to the note once it gets
 * there; mode A (this game's) moves the slide by four times the speed
 * toward the target index, snaps onto it when there is no distance left
 * or the step would cover it, and the step is computed again.
 *
 * matching: each direction has its own snap, as a tracker player is
 * usually written. agbcc keeps the values the direction's test loaded
 * (cse.c) and cross-jumps the two identical tails after reload, which
 * gives the cartridge's "test, then b to the other direction's snap";
 * one snap shared through a goto loads the note or the pitch again. */
void Effect_TonePortamento(struct SoundChannel *channel)
{
    s32 target = channel->portamentoTarget;
    s32 difference;
    s32 step;

    if (target == 0)
        return;
    if (gSoundPlayer->mode != 0)
    {
        channel->portamentoOffset += channel->portamentoStep;
        if (channel->portamentoStep > 0)
        {
            if (gSoundEngine->noteTable[channel->pitch] + channel->portamentoOffset
                >= gSoundEngine->noteTable[channel->portamentoNote])
            {
                channel->pitch = channel->portamentoNote;
                channel->portamentoStep = 0;
                channel->portamentoOffset = 0;
            }
        }
        else
        {
            if (gSoundEngine->noteTable[channel->pitch] + channel->portamentoOffset
                <= gSoundEngine->noteTable[channel->portamentoNote])
            {
                channel->pitch = channel->portamentoNote;
                channel->portamentoStep = 0;
                channel->portamentoOffset = 0;
            }
        }
        return;
    }
    difference = channel->pitch + channel->slide - target;
    if (difference == 0 || (channel->portamentoSpeed << 2) > ABS(difference))
    {
        channel->slide = channel->portamentoTarget - channel->pitch;
        channel->portamentoTarget = 0;
    }
    else
    {
        step = channel->portamentoSpeed << 2;
        if (difference > 0)
        {
            channel->slide -= step;
            if (channel->pitch + channel->slide <= channel->portamentoTarget)
            {
                channel->slide = channel->portamentoTarget - channel->pitch;
                channel->portamentoTarget = 0;
            }
        }
        else
        {
            channel->slide += step;
            if (channel->pitch + channel->slide >= channel->portamentoTarget)
            {
                channel->slide = channel->portamentoTarget - channel->pitch;
                channel->portamentoTarget = 0;
            }
        }
    }
    Driver_RecomputeStep(channel);
}

/* rom:0x137868 -- a vibrato's step, from the 32-entry sine. Mode B keeps
 * an offset in periods; mode A (this game's) sets the vibrato's
 * excursion, negative in the wave's second half, and computes the step
 * again.
 *
 * matching: mode A reads the position from the channel at each use. agbcc
 * then zero-extends the halfword once for the index and the test
 * (lsls/lsrs after the ldrh, as on the cartridge); kept in a local, the
 * halfword is used as loaded. The excursion is built in three statements,
 * so that the product lands in the sample's register (muls r4, r0); as
 * one expression the product takes the depth's. */
void Effect_Vibrato(struct SoundChannel *channel)
{
    u32 index;
    s32 value;

    if (gSoundPlayer->mode != 0)
    {
        channel->vibratoOffset = (channel->vibratoDepth * sVibratoSine[channel->vibratoPosition])
                                 >> 7;
        channel->vibratoPosition = (channel->vibratoPosition + channel->vibratoSpeed) & 63;
        return;
    }
    index = (channel->vibratoPosition >> 2) & 31;
    value = sVibratoSine[index];
    value *= channel->vibratoDepth;
    value >>= 5;
    if (channel->vibratoPosition > 31)
        channel->vibrato = -value;
    else
        channel->vibrato = value;
    channel->vibratoPosition = (((channel->vibratoSpeed + 4) >> 1) + channel->vibratoPosition) & 63;
    Driver_RecomputeStep(channel);
}

/* rom:0x137908 -- a pitch slide down (the slide grows, the index runs
 * below the top). A parameter of 0 repeats the last; 0xFx slides by 4x
 * and 0xEx by x on the row's first tick only; otherwise four times the
 * parameter on every later tick.
 *
 * matching: `amount`, the low nibble, is a u8. The and is worked out in a
 * word register and copied into the byte's own: the 0xFx case's shift
 * reads the word, the 0xEx case's sum the byte (the cartridge's two
 * registers for the nibble), and the channel, one value more beside
 * them, goes to ip as on the cartridge. As a u32 the nibble has one
 * register and the channel a low one (41 halfwords off). */
void Effect_SlidePitchDown(s32 tick, struct SoundChannel *channel, u32 parameter)
{
    u8 kind;
    u8 amount;

    if (parameter != 0)
        channel->slideMemory = parameter;
    else
        parameter = channel->slideMemory;
    kind = parameter >> 4;
    amount = parameter & 15;
    if (kind == 15)
    {
        if (tick == 0)
            channel->slide += amount << 2;
    }
    else if (kind == 14)
    {
        if (tick == 0)
            channel->slide += amount;
    }
    else if (tick != 0)
        channel->slide += (u16)parameter << 2;
}

/* rom:0x13796C -- the same slide upward. */
void Effect_SlidePitchUp(s32 tick, struct SoundChannel *channel, u32 parameter)
{
    u8 kind;
    u8 amount;

    if (parameter != 0)
        channel->slideMemory = parameter;
    else
        parameter = channel->slideMemory;
    kind = parameter >> 4;
    amount = parameter & 15;
    if (kind == 15)
    {
        if (tick == 0)
            channel->slide -= amount << 2;
    }
    else if (kind == 14)
    {
        if (tick == 0)
            channel->slide -= amount;
    }
    else if (tick != 0)
        channel->slide -= (u16)parameter << 2;
}

/* rom:0x1379D0 -- a gain kept plus one, restored when there is one. */
void Channel_RestoreGain(struct SoundChannel *channel)
{
    if (channel->gainMemory != 0)
        channel->gain = channel->gainMemory - 1;
}

#define AMIGA_CLOCK         0x006C3E1D  /* mode B: the clock over twice the period */

/* A channel's running effect, as Effect_ApplyRow sets it (its +0x48). */
enum
{
    TICK_ARPEGGIO,
    TICK_SLIDE_UP,
    TICK_SLIDE_DOWN,
    TICK_PORTAMENTO,
    TICK_VIBRATO,
    TICK_PORTAMENTO_VOLUME,
    TICK_VIBRATO_VOLUME,
    TICK_NONE_7,
    TICK_NONE_8,
    TICK_NONE_9,
    TICK_VOLUME_SLIDE
};

/* rom:0x1379E0 -- an effects tick: each music channel's running effect
 * (the arpeggio, the slides, portamento, vibrato and the volume slide
 * alone or with them) stepped; in mode B the step is then rebuilt from the
 * period when an arpeggio is not playing, in mode A from the note table.
 * The player's two tick counters move on. */
void Player_TickEffects(void)
{
    struct SoundChannel *channel;
    s32 i;
    s32 period;

    if (gSoundEngine->musicPlaying == 0)
        return;
    channel = gSoundPlayer->channels;
    /* matching: the channel steps before the counter (adds r4, #152 at
       0x08137C4E, then i's add) */
    for (i = 0; i < gSoundPlayer->musicChannels; channel++, i++)
    {
        u32 note;

        switch (channel->tickEffect)
        {
        case TICK_ARPEGGIO:
            if (gSoundPlayer->arpeggioTick == 0 || channel->arpeggio1 + channel->arpeggio2 == 0)
                break;
            if (gSoundPlayer->arpeggioTick == 4)
                gSoundPlayer->arpeggioTick = 1;
            if (gSoundPlayer->mode != 0)
            {
                /* matching: the table's entry first, the slide's offset
                   after it (its address made at 0x08137AB2, after the
                   table's) */
                period = (gSoundEngine->periodTable[channel->fineTune + channel->pitch]
                          + channel->portamentoOffset + channel->vibratoOffset) << 1;
                if (period == 0)
                    period = 1;
                channel->step = Div(AMIGA_CLOCK, period);
                channel->step = Div(channel->step << 12, gSoundEngine->mixRate);
            }
            else
                channel->step = gSoundEngine->noteTable[channel->pitch];
            break;
        case TICK_SLIDE_UP:
            if (gSoundPlayer->mode != 0)
                channel->portamentoOffset += channel->portamentoStep;
            else
            {
                Effect_SlidePitchUp(gSoundPlayer->volumeTick, channel, 0);
                Driver_RecomputeStep(channel);
            }
            break;
        case TICK_SLIDE_DOWN:
            if (gSoundPlayer->mode != 0)
                channel->portamentoOffset += channel->portamentoStep;
            else
            {
                Effect_SlidePitchDown(gSoundPlayer->volumeTick, channel, 0);
                Driver_RecomputeStep(channel);
            }
            break;
        case TICK_PORTAMENTO:
            Effect_TonePortamento(channel);
            break;
        case TICK_VIBRATO:
            Effect_Vibrato(channel);
            break;
        case TICK_PORTAMENTO_VOLUME:
            Effect_TonePortamento(channel);
            Effect_SlideVolume(channel);
            break;
        case TICK_VIBRATO_VOLUME:
            Effect_Vibrato(channel);
            Effect_SlideVolume(channel);
            break;
        case TICK_VOLUME_SLIDE:
            Effect_SlideVolume(channel);
            break;
        }

        /* the step rebuilt for the note as it now stands. matching: the
           note is read before the arpeggio's test (ldrh r5, [r5, #0] at
           0x08137BB6, kept in ip); gcse then makes the addresses of the
           note and the two offsets at the loop's head, in the arpeggio's
           case and after the cases that call (0x08137A16, 0x08137A6E,
           0x08137BAA) */
        note = channel->pitch;
        if (channel->arpeggio1 + channel->arpeggio2 == 0 && gSoundPlayer->mode != 0)
        {
            if (channel->portamentoOffset != 0 || channel->vibratoOffset != 0
                || channel->fineTune != 0)
            {
                period = (gSoundEngine->periodTable[channel->fineTune + note]
                          + channel->portamentoOffset + channel->vibratoOffset) << 1;
                if (period == 0)
                    period = 1;
                channel->step = Div(AMIGA_CLOCK, period);
                channel->step = Div(channel->step << 12, gSoundEngine->mixRate);
            }
            else
                channel->step = gSoundEngine->noteTable[note];
        }
        Channel_RestoreGain(channel);
    }
    gSoundPlayer->volumeTick++;
    gSoundPlayer->arpeggioTick++;
}
