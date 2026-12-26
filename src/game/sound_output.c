/* rom:0x136090..0x136234 -- the sound driver's output stage: the sound
 * off and on, the gains and volumes, the rate asked for, the frame's
 * buffer handed to the DMA, and the rate applied at the tick
 * (specs/NFSU2_AUDIO.md, whose section numbers are cited).
 * Driver_ChangeRate was matched in the three-hundred-and-ninety-second
 * batch (docs/NFSU2_DECOMPILATION.md). */
#include "global.h"
#include "sound_driver.h"
#include "gba_registers.h"

void Driver_StartBothDma(s8 *buffer);
s32 Div(s32 numerator, s32 denominator);
void *memset();                         /* matching: declared without a prototype, as the driver
                                           did */

#define SOUND_MASTER_ON     0x80
#define FADE_FULL           64          /* the fade at +0x50, once in */
#define FADE_STEP           3           /* what it climbs by a frame */

/* rom:0x136090 -- the sound off: SOUNDCNT_X cleared and both mixing
 * buffers zeroed. */
void Driver_Stop(void)
{
    REG_SOUNDCNT_X = 0;
    memset(gSoundEngine->buffers[0], 0, gSoundEngine->bufferLength);
    memset(gSoundEngine->buffers[1], 0, gSoundEngine->bufferLength);
}

/* rom:0x1360CC -- the sound on: SOUNDCNT_X's master enable. */
void Driver_EnableMaster(void)
{
    REG_SOUNDCNT_X = SOUND_MASTER_ON;
}

/* rom:0x1360D8 -- the master gain, 64 for unity (section 38). */
void Sound_SetMasterGain(s32 gain)
{
    gSoundEngine->masterGain = gain;
}

/* rom:0x1360EC -- the music's volume, min(8 * setting, 63) (section 38). */
void Driver_SetMusicVolume(s32 volume)
{
    gSoundEngine->musicVolume = volume;
}

/* rom:0x136100 -- the effects' volume. */
void Driver_SetEffectsVolume(s32 volume)
{
    gSoundEngine->effectsVolume = volume;
}

/* rom:0x136114 -- asks for a rate index, which the tick applies
 * (Driver_ChangeRate); one above the engine's highest is ignored. */
void Sound_RequestRate(u32 rate)
{
    if (rate <= gSoundEngine->maxRate)
        gSoundEngine->requestedRate = rate;
}

/* rom:0x136130 -- the frame's buffer handed to both DMAs; when it is the
 * buffer +0x0C names, +0x10 is set. Answers the buffer. */
s8 *Driver_HandOverFrame(void)
{
    struct SoundEngine *engine = gSoundEngine;
    u32 current = engine->currentBuffer;
    s8 *buffer = engine->buffers[current];

    if (engine->mixedBuffer == current)
        engine->frameHandedOver = 1;
    Driver_StartBothDma(buffer);
    return buffer;
}

/* The engine set to a rate: the rate itself and its three values from the
 * tables.
 * matching: the statements stand inside do { } while (0). agbcc counts a
 * register's references twice there, which puts the engine's pointer
 * (11 references over 23 instructions) before the rate (7 over 12) when
 * registers are handed out: the pointer takes r3 and the rate r4, as in
 * the cartridge. Written out in the function, the pointer has 7
 * references against the rate's 5 over half the length, and the two
 * registers are exchanged. */
#define SET_ENGINE_RATE(engine, rate)                           \
    do                                                          \
    {                                                           \
        (engine)->appliedRate = (rate);                         \
        (engine)->mixRate = sMixingRates[rate];                 \
        (engine)->noteTable = sNoteTables[rate];                \
        (engine)->bufferLength = sDmaBufferLengths[rate];       \
    } while (0)

/* rom:0x13615C -- the tick's first act: a rate asked for is applied, the
 * timer, the mixing rate, the note table and the buffer's length from
 * their tables; the current player's row timing is computed again for it
 * (section 39: the row divisor (tempo * 50) / 125, then speed * rate over
 * it), its twelve channels' steps too, and both buffers are cleared. Then
 * the fade at +0x50 climbs by 3 a frame to 64.
 * matching: the fade reads the engine through a pointer of its own (the
 * cartridge loads it again, into r1). */
void Driver_ChangeRate(void)
{
    struct SoundEngine *engine = gSoundEngine;
    s32 rate;
    u16 reload;
    s32 i;

    if (engine->appliedRate != engine->requestedRate)
    {
        rate = engine->requestedRate;
        reload = sTimerReloads[rate];
        REG_TM0CNT_L = reload;
        SET_ENGINE_RATE(engine, rate);
        gSoundPlayer->rowDivisor = Div((gSoundPlayer->tempo * 50) << 16, 125) >> 16;
        gSoundPlayer->rowLength = Div(gSoundPlayer->speed * gSoundEngine->mixRate,
                                      gSoundPlayer->rowDivisor);
        for (i = 0; i < PLAYER_CHANNELS; i++)
            Driver_RecomputeStep(&gSoundPlayer->channels[i]);
        memset(gSoundEngine->buffers[0], 0, gSoundEngine->bufferSize);
        memset(gSoundEngine->buffers[1], 0, gSoundEngine->bufferSize);
    }
    {
        struct SoundEngine *fading = gSoundEngine;

        if (fading->fade != FADE_FULL)
        {
            fading->fade += FADE_STEP;
            if (fading->fade > FADE_FULL)
                fading->fade = FADE_FULL;
        }
    }
}
