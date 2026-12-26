/* NOT MATCHED. Mixer_MixMusic, the sound driver's music mixer, kept so that the next try starts
 * from it, with what matched the other routines once here; not part of the build. Tried on
 * 2026-11-20 (hundred-and-thirty-ninth batch, docs/NFSU2_DECOMPILATION.md). The
 * structures are include/sound_driver.h's; the matched neighbours are
 * src/game/sound_step.c, sound_dma.c, sound_player.c, sound_output.c and
 * sound_tone.c.
 *
 * Driver_SetModeAPitch (rom:0x135CC8) was matched in the
 * three-hundred-and-ninety-third batch at the end of
 * src/game/sound_step.c: a test of the note with a dead body after the
 * row's shifts keeps the note alive in r0 until registers are handed
 * out, and the zero extension's temporary takes r1 (the two lines the
 * three-hundred-and-sixteenth batch had left).
 *
 * Driver_StopDma (rom:0x135EC4) was matched in the
 * three-hundred-and-ninety-fourth batch at the end of
 * src/game/sound_dma.c: the constant in a variable set after the
 * mask, and an empty do { } while (0) between the two count stores,
 * whose loop end stops the first CSE pass before it folds the second
 * store's value to 4.
 *
 * Driver_ChangeRate (rom:0x13615C) was matched in the
 * three-hundred-and-ninety-second batch at the end of
 * src/game/sound_output.c: the fade through a pointer of its own, and
 * the engine's four stores inside a do { } while (0) macro, whose
 * doubled references put the engine's pointer before the rate in
 * global.c's order (the hundred-and-ninety-seventh batch had read that
 * one more reference was missing).
 *
 * Player_DecodeChannelRow (rom:0x136B68) was matched in the
 * two-hundred-and-eighty-third batch at the end of src/game/sound_tick.c:
 * one pointer for both streams' data, set twice, is allocated globally,
 * so local-alloc.c no longer ties the word read from the block to it.
 *
 * Mixer_MixMusic (rom:0x136D3C, 992 bytes), written once on 2026-11-20
 * (hundred-and-forty-first batch), 378 halfwords off: the logic follows
 * the cartridge, but its many values live on the stack (first, count,
 * done, buffer, position, last, the list pointer, the saved gain at
 * sp+0x240..0x25C) and agbcc spills them in another order. Its record
 * list for mixer 1 (from word 7, closed by (n - 2) * 4, 0xFF and three
 * zeros) and the three gain scalings are read from the code.
 * Reworked in the four-hundred-and-forty-ninth batch: 139 lines at the
 * cartridge's 992 bytes (67 masked), from 184 lines and 984 bytes
 * (113); aligned by difflib, 27 instructions differ with the
 * registers masked and 99 without (58 and 131 before). The frame's
 * slots follow the pseudos' creation order: the cartridge has first
 * and count at sp+576 and +580, then done, a copy of buffer (the
 * parameter itself is never stored), position, last, a pointer to
 * the records set to sp (mov r1, sp; str r1, [sp, #600] at
 * 0x08136D56) and the saved gain at +604. The locals are declared in
 * that order, buffer is copied into out, and the list's end is
 * written through list; the mixer still takes the array itself
 * (mov r0, sp at 0x0813704E). The run's minimum is an if and an else
 * that read the row's countdown first (0x08136DAC). Left: the sums
 * of the run's end (position, out and done plus run) are made here
 * before the list's end and kept in sl and r8 across the mixer's call,
 * where the cartridge makes them at the end (0x081370A8); the record
 * pointer is set before the loop's guard, the cartridge's after it
 * (0x08136E2C); registers. Also tried (re449.py to re449c.py): the
 * other locals in any place (no change), the four first statements
 * in three other orders (71 to 84 masked), the minimum as a
 * ternary or with >=, the record pointer set in the for, with used
 * or before the channel.
 * Read in the five-hundred-and-fourth batch (scratch try504d.py,
 * try504e.py, flag504.py; 103 texts), nothing kept. The three sums of
 * the run's end (out, position and done plus run) are made by gcse's
 * PRE: the -da dump inserts them at the ends of the three blocks
 * before the end's join (the list test, the used test, after the
 * mixer's call) and deletes them at the end; the cartridge computes
 * them at the join (0x081370A8). Two of the three are computed
 * nowhere else in the routine, so what makes them partially available
 * is not found. The clips to the buffer written without
 * `position + run` (as `run > length - position` and two other ways)
 * and the six orders of the end's statements leave the three
 * insertions (96 texts, 67 to 76 masked). Built with -fno-gcse the
 * routine has 58 masked lines for 67 and 988 bytes: a probe, not
 * kept, since nothing shows the original's file had other options.
 * Reworked in the five-hundred-and-sixteenth batch (scratch mx516.py):
 * both channel loops step the channel before the counter
 * (channel++, i++), the order of the cartridge's loop tails
 * (adds r4, #152 before adds r7, #1 at 0x08136F92). 135 lines (139),
 * 63 masked (67), 992 bytes; aligned by difflib, 25 instructions
 * differ with the registers masked and 97 without (27 and 99). Each
 * loop alone gives 137 lines.
 *
 * Echo_Mix (rom:0x13719C) was matched in the three-hundred-and-second
 * batch at the end of src/game/sound_effects.c: a guard and a do-while,
 * the tap carried across the turns.
 *
 * Mixer_MixEffects (rom:0x137260) was matched in the
 * hundred-and-ninety-eighth batch in src/game/sound_mix_effects.c: the
 * buffer passed on through a local declared after the first channel's
 * index, which puts the argument's copy where the cartridge has it.
 *
 * Effect_TonePortamento (rom:0x13773C, 300 bytes) was matched in the
 * three-hundred-and-eighth batch at the head of src/game/sound_gain.c
 * (each direction with its own snap, cross-jumped by agbcc). The
 * vibrato after it (0x137868) was matched in the three-hundred-and-seventh
 * batch at the head of src/game/sound_gain.c (mode A's position read
 * from the channel at each use, its excursion in three statements), the
 * two pitch slides after that (0x137908 and 0x13796C, 100 bytes each) in
 * the three-hundred-and-first batch: the low nibble in a u8, which also
 * gave the channel ip. Channel_RestoreGain, the gain restored from +0x8C, matched alone
 * and is in src/game/sound_gain.c since the hundred-and-forty-second
 * batch; its copy below is kept for reference.
 *
 * Player_TickEffects (rom:0x1379E0, 684 bytes with its jump table) was
 * matched in the four-hundred-and-forty-eighth batch at the end of
 * src/game/sound_gain.c: the note read into a local before the code
 * after the switch (gcse then makes the three addresses where the
 * cartridge has them), the period summed from the table's entry first,
 * the vibrato's offset signed (include/sound_driver.h) and the channel
 * stepped before the counter. The reading below is the one that led
 * there; the routine's copy is removed from this file.
 * Before: 202 halfwords off: the switch on the channel's tick effect (eleven
 * cases) and the mode B step rebuilt from the period. The cartridge
 * keeps the player's address in ip and the addresses of the arpeggio
 * offsets and the note in r7, r6, r5, set again on every path into the
 * code after the switch; agbcc keeps one more value in r9.
 * Read in the three-hundred-and-thirteenth batch: 198 lines of 325.
 * The three addresses are made at the loop's top, again in the
 * arpeggio case, and in a block (rom:0x137BAA) that the cases with
 * calls jump to, while the arpeggio and the empty cases jump past it
 * (rom:0x137BB6). symbols.csv's Effect_Arpeggio (rom:0x137A64) was
 * the arpeggio case, not a function: the row is removed.
 */
#include "global.h"
#include "sound_driver.h"

s32 Div(s32 numerator, s32 denominator);



void Driver_RecomputeStep(struct SoundChannel *channel);

void Player_DecodeRow(void);
void Player_TickEffects(void);

extern s32 gSoundMixedRuns;                /* the mixed runs' count */

#define MIX_LIST_WORDS      0x90
#define MIX_LIST_FIRST      7

/* rom:0x136D3C -- the music mixed into the next half, in runs that end at
 * the next row or the next effects tick: each run decodes a row or ticks
 * the effects when their countdown is out, then mixes the channels from
 * `first`. With mixer 0 the mixer is called once a channel, its gain
 * scaled by the music volume, the master gain and the fade; with mixer 1
 * each channel adds a record (sample, gain, position, step) to a list
 * the mixer reads once for the run, and the channels' positions move on
 * here (spec section 37). */
void Mixer_MixMusic(s8 *buffer, s32 first, s32 count)
{
    u32 records[MIX_LIST_WORDS];
    /* matching: the frame's slots follow these declarations: first and
       count at sp+576 and +580, then done, out, position, last, list and
       saved from +584 to +604; the parameter buffer itself is never
       stored, only its copy (str r0, [sp, #588] at 0x08136D5E) */
    s32 done;
    s8 *out;
    s32 position;
    s32 last;
    u32 *list;
    s32 saved;
    u32 *record;
    struct SoundChannel *channel;
    s32 run;
    s32 gain;
    s32 i;
    s32 used;
    u32 end;

    gSoundMixedRuns++;
    list = records;
    position = 0;
    out = buffer;
    done = 0;
    while (done < gSoundEngine->bufferLength)
    {
        if (gSoundEngine->musicPlaying != 0)
        {
            if (gSoundPlayer->rowCountdown == 0)
            {
                Player_DecodeRow();
                gSoundPlayer->rowCountdown = gSoundPlayer->rowLength;
            }
            if (gSoundPlayer->tickCountdown == 0)
            {
                Player_TickEffects();
                gSoundPlayer->tickCountdown = gSoundPlayer->tickLength;
            }
            if (gSoundPlayer->rowCountdown < gSoundPlayer->tickCountdown)
                run = gSoundPlayer->rowCountdown;
            else
                run = gSoundPlayer->tickCountdown;
            if (position + run > gSoundEngine->bufferLength)
                run = gSoundEngine->bufferLength - position;
        }
        else
            run = gSoundEngine->bufferLength;
        used = MIX_LIST_FIRST;
        if (first < gSoundPlayer->channelCount)
        {
            channel = &gSoundPlayer->channels[first];
            last = count;
            if (first + count > gSoundPlayer->channelCount)
                last = gSoundPlayer->musicChannels - first;
            record = &list[MIX_LIST_FIRST];
            /* matching: the channel is stepped before the counter, as the
             * cartridge's loop tail reads (adds r4, #152, then adds r7, #1)
             * here and in the loop below */
            for (i = first; i < last; channel++, i++)
            {
                if (channel->sample == NULL)
                    continue;
                if (gSoundEngine->mixerKind == 0)
                {
                    if (channel->end <= 2)
                        continue;
                    saved = channel->gain;
                    gain = (gSoundEngine->musicVolume * saved) >> 6;
                    gain = (gSoundEngine->masterGain * gain) >> 6;
                    gain = (gSoundEngine->fade * gain) >> 6;
                    channel->gain = gain;
                    if (gain < 0)
                        channel->gain = 0;
                    if (channel->gain != 0)
                        ((MixChannelFunc)gSoundEngine->mixer)(channel, out, run);
                    channel->gain = saved;
                }
                else if (gSoundEngine->mixerKind == 1)
                {
                    *record++ = (u32)(channel->sample + (channel->position >> 12));
                    used++;
                    if (channel->end <= 1)
                        channel->gain = 0;
                    if (channel->end == 0 || channel->gain == 0)
                    {
                        *record++ = 0;
                        *record++ = 0;
                        *record++ = 0;
                        *record++ = 0;
                        used += 4;
                    }
                    else
                    {
                        gain = channel->gain;
                        if (i < gSoundPlayer->musicChannels)
                        {
                            gain = (gSoundEngine->musicVolume * gain) >> 6;
                            gain = (gSoundEngine->masterGain * gain) >> 6;
                            gain = (gSoundEngine->fade * gain) >> 6;
                        }
                        else
                        {
                            gain = (gSoundEngine->effectsVolume * gain) >> 6;
                            gain = (gSoundEngine->masterGain * gain) >> 6;
                        }
                        *record++ = gain;
                        *record++ = channel->position << 20;
                        *record++ = channel->step << 20;
                        *record++ = channel->step >> 12;
                        used += 4;
                    }
                    if (channel->end != 0 && channel->gain != 0)
                    {
                        end = channel->position + channel->step * run;
                        if (end > channel->end - 0x1000)
                            run -= Div(end - channel->end, channel->step);
                    }
                }
            }
        }
        if (position + run > gSoundEngine->bufferLength)
            run = gSoundEngine->bufferLength - position;
        if (gSoundEngine->musicPlaying != 0)
        {
            if (run > gSoundPlayer->rowCountdown)
                run = gSoundPlayer->rowCountdown;
            if (run > gSoundPlayer->tickCountdown)
                run = gSoundPlayer->tickCountdown;
        }
        if (gSoundEngine->mixerKind == 1 && used != MIX_LIST_FIRST)
        {
            list[used] = (used - 2) * 4;
            used++;
            list[used] = 0xFF;
            used++;
            list[used] = 0;
            used++;
            list[used] = 0;
            used++;
            list[used] = 0;
            if (run > 0)
            {
                gSoundEngine->mixBuffer = out;
                gSoundEngine->mixSamples = run;
                ((MixListFunc)gSoundEngine->mixer)(records, out, run);
            }
            channel = &gSoundPlayer->channels[first];
            for (i = first; i < last; channel++, i++)
            {
                if (channel->end != 0 || channel->gain != 0)
                {
                    channel->position += channel->step * run;
                    if (channel->position >= channel->end)
                    {
                        channel->sample += channel->loopStart;
                        channel->position -= channel->end;
                        channel->end = channel->loopEnd;
                        channel->loopStart = 0;
                    }
                }
            }
        }
        out += run;
        position += run;
        done += run;
        gSoundPlayer->rowCountdown -= run;
        gSoundPlayer->tickCountdown -= run;
    }
}

/* rom:0x1379D0 -- a gain kept plus one, restored when there is one. */
void Channel_RestoreGain(struct SoundChannel *channel)
{
    if (channel->gainMemory != 0)
        channel->gain = channel->gainMemory - 1;
}
