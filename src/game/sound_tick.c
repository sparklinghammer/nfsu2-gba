/* rom:0x13629C..0x136C2C -- the sound driver's frame and set-up: the tick
 * and its second pass, the bump allocator, the mixer's code unpacked into
 * RAM, the module's run-length streams, a module checked and its channels
 * reserved, the instruments and the effects' directory, the initialiser,
 * a module started and the second player's requests
 * (specs/NFSU2_AUDIO.md, whose section numbers are cited), then one music
 * channel's cell decoded from its block's streams (Player_DecodeChannelRow,
 * at 0x08136B68, which sound_row.c's row decoder calls). */
#include "global.h"
#include "sound_driver.h"
#include "sound.h"

extern const u8 sMixer0Code[];              /* mixer 0, an LZ77 stream of 160 bytes of ARM */
extern const u8 sMixer1Code[];              /* mixer 1, 1,004 bytes of ARM */

void Mixer_MixMusic(s8 *buffer, u32 firstChannel, u32 endChannel);
void Mixer_Install(struct SoundConfig *config);
void LZ77UnCompWram(const void *source, void *destination);
s32 Div(s32 numerator, s32 denominator);
u32 Stream_ReadPairs(struct SoundStream *stream, const u8 *data);
u32 Stream_ReadTriples(struct SoundStream *stream, const u8 *data);
void Effect_ApplyRow(const u8 *cell, struct SoundChannel *channel);
void Effects_LoadDirectory(const u32 *bank);
void Driver_LoadInstruments(const struct SoundInstrument *instruments);
void Driver_SetUpMemory(struct SoundConfig *config, s32 extraBlock);
void *memset();                         /* matching: declared without a prototype, as the driver
                                           did */

#define MIXER_0_BYTES       0xA0
#define MIXER_1_BYTES       0x3EC
#define EXTRA_BLOCK_BYTES   740
#define ENGINE_BYTES        0x1E4C
#define MODULE_MAGIC_0      0x4D414247  /* 'GBAM' */
#define MODULE_MAGIC_1      0x3033444F  /* 'OD30' */
#define INSTRUMENTS         256
#define MAX_RATE            4
#define FADE_FULL           64
#define BLOCK_HEADER_BYTES  20          /* a channel's block: five words, then its streams */
#define INIT_WORK_TOO_SMALL (-1)
#define INIT_BLOCK_TOO_SMALL (-2)
#define INIT_NO_INSTRUMENTS (-3)

/* The half being filled this frame, the one the DMA is not reading. */
#define NEXT_BUFFER(engine) ((engine)->buffers[(engine)->currentBuffer ^ 1])

/* rom:0x13629C -- the tick, called once a frame by the game's frame
 * routine (section 58): the rate and the two module-open paths, then the
 * next half cleared and, unless the test tone fills it, the music mixed
 * into it; with mixer 0, the echo over it when it is set. */
void Driver_Tick(void)
{
    Driver_ChangeRate();
    Player_OpenModule();
    Player_OpenModuleAgain();
    if (gSoundEngine->mixerKind == 0)
        memset(NEXT_BUFFER(gSoundEngine), 0, gSoundEngine->bufferLength);
    else if (gSoundEngine->musicPlaying == 0)
        memset(NEXT_BUFFER(gSoundEngine), 0, gSoundEngine->bufferLength);
    if (gSoundEngine->mixingPaused == 0 && gSoundEngine->mixRate != 0
        && !Driver_PlayTestTone(NEXT_BUFFER(gSoundEngine), gSoundEngine->bufferLength))
    {
            if (gSoundEngine->mixerKind == 0)
        {
            Mixer_MixMusic(NEXT_BUFFER(gSoundEngine), 0, gSoundPlayer->musicChannels);
                    if (gSoundEngine->echoLevel != 0 && gSoundEngine->echoBuffer != NULL)
                Echo_Mix(NEXT_BUFFER(gSoundEngine), gSoundEngine->echoLevel,
                         gSoundEngine->bufferLength);
        }
        else
            Mixer_MixMusic(NEXT_BUFFER(gSoundEngine), 0, gSoundPlayer->channelCount);
    }
}

/* rom:0x1363C4 -- the frame's second pass: with mixer 0 the effects are
 * mixed into the next half; then the halves are swapped. */
void Driver_FlipBuffers(void)
{
    if (gSoundEngine->mixerKind == 0)
        Mixer_MixEffects(NEXT_BUFFER(gSoundEngine));
    gSoundEngine->mixedBuffer = gSoundEngine->currentBuffer;
    gSoundEngine->currentBuffer ^= 1;
}

/* rom:0x136400 -- the engine's bump allocator: a block of bytes rounded
 * up to four, cleared, the top moved past it and the bytes added to the
 * caller's count. */
void *Mixer_Allocate(u32 bytes, u32 *used)
{
    u8 *block = gSoundEngine->heapTop;

    bytes += 3;
    bytes &= ~3;
    gSoundEngine->heapTop = block + bytes;
    memset(block, 0, bytes);
    *used += bytes;
    return block;
}

/* rom:0x136434 -- the heap set at the configuration's work buffer, the
 * mixer's room taken (160 bytes for mixer 0, 1,004 for mixer 1), a
 * 740-byte block when asked for (never: section 52), the two mixing
 * buffers, and the mixer unpacked into its room. */
void Driver_SetUpMemory(struct SoundConfig *config, s32 extraBlock)
{
    gSoundEngine->heapTop = config->work;
    gSoundEngine->heapUsed = 0;
    gSoundEngine->objectSize = ENGINE_BYTES;
    if (config->mixerKind == 0)
        gSoundEngine->mixer = Mixer_Allocate(MIXER_0_BYTES, &gSoundEngine->heapUsed);
    else if (config->mixerKind == 1)
        gSoundEngine->mixer = Mixer_Allocate(MIXER_1_BYTES, &gSoundEngine->heapUsed);
    if (extraBlock)
        gSoundEngine->extraBlock = Mixer_Allocate(EXTRA_BLOCK_BYTES, &gSoundEngine->heapUsed);
    gSoundEngine->buffers[0] = Mixer_Allocate(gSoundEngine->bufferSize, &gSoundEngine->heapUsed);
    gSoundEngine->buffers[1] = Mixer_Allocate(gSoundEngine->bufferSize, &gSoundEngine->heapUsed);
    Mixer_Install(config);
}

/* rom:0x1364D4 -- the next value of a stream of pairs (repeats, value),
 * from data when it is given, else where the stream left off. */
u32 Stream_ReadPairs(struct SoundStream *stream, const u8 *data)
{
    s32 count;
    s32 value;

    if (data != NULL)
    {
        count = *data++;
        value = *data++;
    }
    else
    {
        data = stream->cursor;
        count = stream->count;
        value = stream->value;
    }
    if (count <= 0)
    {
        count = *data++;
        value = *data++;
    }
    count--;
    stream->cursor = data;
    stream->count = count;
    stream->value = value;
    return value;
}

/* rom:0x136500 -- the same with triples: repeats, then a big-endian
 * 16-bit value. */
u32 Stream_ReadTriples(struct SoundStream *stream, const u8 *data)
{
    s32 count;
    s32 value;

    if (data != NULL)
    {
        count = *data++;
        value = *data++ << 8;
        value |= *data++;
    }
    else
    {
        data = stream->cursor;
        count = stream->count;
        value = stream->value;
    }
    if (count <= 0)
    {
        count = *data++;
        value = *data++ << 8;
        value |= *data++;
    }
    count--;
    stream->cursor = data;
    stream->count = count;
    stream->value = value;
    return value;
}

/* rom:0x136544 -- the mixer's ARM code unpacked from its LZ77 stream into
 * the room the allocator gave it (section 37). */
void Mixer_Install(struct SoundConfig *config)
{
    void *mixer = gSoundEngine->mixer;

    if (config->mixerKind == 0)
        LZ77UnCompWram(sMixer0Code, mixer);
    else if (config->mixerKind == 1)
        LZ77UnCompWram(sMixer1Code, mixer);
}

/* rom:0x136578 -- a module checked and its channels reserved on a
 * player: the speed and tempo copied whatever the module, then nothing
 * more unless its magic is GBAMOD30. The module's music channels (at most
 * twelve) come first, the effects take the rest of twelve up to the
 * engine's cap (section 43). Answers 1 for a module. */
s32 Sound_Reserve(struct SoundPlayer *player, const struct SoundModule *module)
{
    u32 magic0;
    u32 magic1;

    player->speed = module->speed;
    player->tempo = module->tempo;
    magic0 = module->magic[0];
    magic1 = module->magic[1];
    if (magic0 != MODULE_MAGIC_0 || magic1 != MODULE_MAGIC_1)
        return FALSE;
    if ((gSoundPlayer->musicChannels = module->channels) > PLAYER_CHANNELS)
        gSoundPlayer->musicChannels = PLAYER_CHANNELS;
    gSoundPlayer->effectChannels = PLAYER_CHANNELS - module->channels;
    if (gSoundPlayer->effectChannels > gSoundEngine->effectChannelCap)
        gSoundPlayer->effectChannels = gSoundEngine->effectChannelCap;
    gSoundPlayer->channelCount = gSoundPlayer->musicChannels + gSoundPlayer->effectChannels;
    player->patternRows = module->patternRows;
    player->mode = module->mode;
    player->module = module;
    player->patterns = module->patterns;
    return TRUE;
}

/* rom:0x136638 -- the instruments: 256 records of 12 bytes, then their
 * samples one after the other; each instrument's sample pointer is set,
 * or NULL for an instrument without one. */
void Driver_LoadInstruments(const struct SoundInstrument *instruments)
{
    const struct SoundInstrument *instrument;
    const u8 *data;
    u32 offset;
    s32 i;

    instrument = instruments;
    data = (const u8 *)&instruments[INSTRUMENTS];
    offset = 0;
    for (i = 0; i < INSTRUMENTS; i++)
    {
        if (instrument->sampleBytes == 0)
            gSoundEngine->samples[i] = NULL;
        else
        {
            gSoundEngine->samples[i] = data + offset;
            offset += instrument->sampleBytes;
        }
        instrument++;
    }
    gSoundEngine->instruments = instruments;
}

/* rom:0x1366B0 -- the effects' bank: a count, the directory of 24-byte
 * records, then their data. */
void Effects_LoadDirectory(const u32 *bank)
{
    struct SoundEngine *engine = gSoundEngine;

    engine->effectCount = *bank++;
    engine->effects = (const struct SoundEffect *)bank;
    engine->effectData = (const u8 *)bank + engine->effectCount * sizeof(struct SoundEffect);
}

/* rom:0x1366E8 -- the driver's initialiser (Sound_Start calls it with
 * rate 0, four effect channels and DMA mode 2). The engine object is the
 * configuration's block, cleared; the rate index is capped at 4 and its
 * buffer length taken; the work buffer must hold both mixing buffers and
 * the mixer's room. The instruments and the effects' directory are read,
 * the heap is set up, direct sound is started once, and the first player
 * is made current with its channels cleared. Answers the effects' count,
 * or -2 (block too small), -1 (work buffer too small), -3 (no
 * instruments). */
s32 Driver_InitRate(struct SoundConfig *config, u32 rate, s32 effectChannels, s32 dmaMode)
{
    s32 extraBlock = FALSE;             /* section 52: the 740-byte block is never asked for */
    u32 size;
    u32 i;

    gSoundEngine = config->block;
    if (rate > MAX_RATE)
        rate = MAX_RATE;
    ((struct SoundEngine *)config->block)->pendingModules[0] = NULL;
    ((struct SoundEngine *)config->block)->pendingModules[1] = NULL;
    ((struct SoundEngine *)config->block)->restorePlayer = 0;
    size = ENGINE_BYTES;
    if (size > config->blockSize)
        return INIT_BLOCK_TOO_SMALL;
    memset(gSoundEngine, 0, size);
    gSoundEngine->echoBuffer = NULL;
    gSoundEngine->maxRate = rate;
    gSoundEngine->bufferSize = sDmaBufferLengths[rate];
    gSoundEngine->bufferLength = sDmaBufferLengths[rate];
    gSoundEngine->mixerKind = config->mixerKind;
    if (gSoundEngine->mixerKind == 0)
        size = gSoundEngine->bufferSize * 2 + MIXER_0_BYTES;
    else if (gSoundEngine->mixerKind == 1)
        size = gSoundEngine->bufferSize * 2 + MIXER_1_BYTES;
    if (size > config->workSize)
        return INIT_WORK_TOO_SMALL;
    if (config->instruments == NULL)
        return INIT_NO_INSTRUMENTS;
    if (config->effectBank != NULL)
        Effects_LoadDirectory(config->effectBank);
    Driver_LoadInstruments(config->instruments);
    Driver_SetUpMemory(config, extraBlock);
    if (gSoundEngine->dmaSetUp == 0)
    {
        Driver_SetUpDma(gSoundEngine->buffers[gSoundEngine->currentBuffer], rate, dmaMode);
        gSoundEngine->dmaSetUp = 1;
    }
    gSoundEngine->effectChannelCap = effectChannels;
    gSoundPlayer = &gSoundEngine->players[0];
    gSoundEngine->players[0].channelCount = effectChannels;
    for (i = 0; i < PLAYER_CHANNELS; i++)
        memset(CHANNEL_AT(gSoundPlayer, i), 0, sizeof(struct SoundChannel));
    gSoundPlayer = &gSoundEngine->players[0];
    gSoundEngine->currentBuffer = 0;
    gSoundEngine->mixedBuffer = 1;
    gSoundEngine->frameHandedOver = 0;
    gSoundEngine->toneFrame = 0;
    gSoundEngine->testTone = 0;
    return gSoundEngine->effectCount;
}

/* rom:0x13686C -- the current player's row in its pattern. */
u32 Player_GetRow(void)
{
    return gSoundPlayer->row;
}

/* rom:0x136878 -- the current player's order index. */
s32 Player_GetOrder(void)
{
    return gSoundPlayer->orderIndex;
}

/* rom:0x136884 -- the times the current player's order list wrapped. */
u32 Player_GetLoopCount(void)
{
    return gSoundPlayer->loopCount;
}

/* rom:0x136890 -- the current player's module started at an entry of its
 * order list: the fade full, the row timing from the tempo and speed
 * (section 39), mode B's period table, the twelve channels silenced, both
 * buffers cleared, and the clamps' gate set for the frame the module
 * starts in (section 51). Nothing while the engine has no rate or for an
 * entry past the list. */
void Player_StartAtOrder(s32 order)
{
    s32 i;

    if (gSoundEngine->mixRate == 0 || order >= gSoundPlayer->module->orderCount)
        return;
    gSoundEngine->fade = FADE_FULL;
    gSoundPlayer->rowDivisor = 50;
    gSoundPlayer->rowDivisor = Div((gSoundPlayer->tempo * 50) << 16, 125) >> 16;
    gSoundPlayer->rowLength = Div(gSoundPlayer->speed * gSoundEngine->mixRate,
                                       gSoundPlayer->rowDivisor);
    gSoundEngine->periodTable = sPeriodTable;
    gSoundPlayer->orderIndex = order;
    gSoundPlayer->row = 0;
    gSoundPlayer->rowCountdown = 0;
    gSoundPlayer->tickLength = Div(gSoundEngine->mixRate, gSoundPlayer->rowDivisor);
    gSoundPlayer->tickCountdown = 0;
    for (i = 0; i < PLAYER_CHANNELS; i++)
    {
        gSoundPlayer->channels[i].gain = 0;
        gSoundPlayer->channels[i].end = 0;
        gSoundPlayer->channels[i].loopEnd = 0;
    }
    gSoundPlayer->patternBroken = 0;
    gSoundPlayer->volumeTick = 0;
    memset(gSoundEngine->buffers[0], 0, gSoundEngine->bufferLength);
    memset(gSoundEngine->buffers[1], 0, gSoundEngine->bufferLength);
    gSoundEngine->priority = 0;
    gSoundPlayer->leaveLoop = 0;
    gSoundEngine->waitForBeat = 0;
    gSoundPlayer->tempoFixed = 0;
    gSoundEngine->musicPlaying = 1;
    gSoundPlayer->channelCount = gSoundPlayer->musicChannels + gSoundPlayer->effectChannels;
}

/* rom:0x136994 -- a module asked for on the second player at an entry of
 * its order list, with a priority: refused below or at the priority of a
 * module already there. The request is kept unless one is already
 * pending and this one has a priority. */
void Player2_RequestModule(const struct SoundModule *module, s32 order, s32 priority)
{
    if (order < 0 || order >= module->orderCount)
        return;
    if (priority != 0 && priority <= gSoundEngine->priority)
        return;
    if (gSoundEngine->secondPlaying == 0 || priority == 0)
    {
        gSoundEngine->pendingModules[1] = module;
        gSoundEngine->restorePlayer = 0;
        gSoundEngine->waitForBeat = 0;
    }
    gSoundEngine->secondPlaying = 1;
}

/* rom:0x1369EC -- the same, with the engine's +0x40 set, which stops the
 * second module-open path until the current player's row is a multiple
 * of four. */
void Player2_RequestModuleHeld(const struct SoundModule *module, s32 order, s32 priority)
{
    if (order < 0 || order >= module->orderCount)
        return;
    if (priority != 0 && priority <= gSoundEngine->priority)
        return;
    if (gSoundEngine->secondPlaying == 0 || priority == 0)
    {
        gSoundEngine->pendingModules[1] = module;
        gSoundEngine->restorePlayer = 0;
        gSoundEngine->waitForBeat = 1;
    }
    gSoundEngine->secondPlaying = 1;
}

/* rom:0x136A48 -- the second player's module ended: the first player made
 * current again (the next tick), the fade restarted from zero. */
void Player2_End(void)
{
    if (gSoundEngine->secondPlaying)
    {
        gSoundEngine->restorePlayer = 1;
        gSoundEngine->fade = 0;
        gSoundEngine->secondPlaying = 0;
    }
}

/* rom:0x136A70 -- the same routine a second time. */
void Player2_EndAgain(void)
{
    if (gSoundEngine->secondPlaying)
    {
        gSoundEngine->restorePlayer = 1;
        gSoundEngine->fade = 0;
        gSoundEngine->secondPlaying = 0;
    }
}

/* rom:0x136A98 -- the current player's music leaves its loop: its next
 * position jump ends the pattern instead (Effect_ApplyRow). */
void Player_LeaveLoop(void)
{
    gSoundPlayer->leaveLoop = 1;
}

/* rom:0x136AA8 -- mixing paused and the sound off. */
void Mixer_Pause(void)
{
    gSoundEngine->mixingPaused = 1;
    Driver_Stop();
}

/* rom:0x136AC0 -- the current player's +0x10 set; nothing reads it. */
void SoundPlayer_SetUnusedRequest(void)
{
    gSoundPlayer->unusedRequest = 1;
}

/* rom:0x136AD0 -- mixing resumed and the sound on. */
void Mixer_Resume(void)
{
    gSoundEngine->mixingPaused = 0;
    Driver_EnableMaster();
}

/* rom:0x136AE8 -- the music silenced: the clamps' gate cleared and every
 * music channel's gain zeroed. */
void Music_Silence(void)
{
    u32 i;

    gSoundEngine->musicPlaying = 0;
    for (i = 0; i < gSoundPlayer->musicChannels; i++)
        gSoundPlayer->channels[i].gain = 0;
}

/* rom:0x136B38 -- a channel's gain. For an index past the player's
 * channels the source returns nothing; r0 still holds the index then. */
s32 Channel_GetGain(s32 channel)
{
    if (channel < gSoundPlayer->channelCount)
        return gSoundPlayer->channels[channel].gain;
}

/* rom:0x136B68 -- one music channel's cell for the row. On a pattern's
 * first row the channel's block is found (the first channel's from the
 * order list and the pattern offsets, the next ones following it) and
 * its three streams restart from their offsets; later rows continue
 * them. The cell: the note's two bytes and the instrument from a triple,
 * the volume from a pair, the effect and its value from a triple.
 * Answers the next channel's block on a first row, NULL otherwise.
 * matching: one pointer for both streams' data, set twice. A variable
 * set once in one block is local, and local-alloc.c ties the word read
 * from the block (it dies in the sum) to it, so both take r1, the
 * argument's register; set twice it is allocated globally, the tie is
 * not made and the word is read into r0, as on the cartridge. */
const u8 *Player_DecodeChannelRow(struct SoundRowDecoder *decoder, const u32 *block, u32 row)
{
    u8 *cell;
    struct SoundRowDecoder *streams;
    const u8 *data;
    const u8 *stream;
    u32 value;
    u16 note;

    if (row == 0)
    {
        cell = decoder->cell;
        streams = decoder;
        if (block == NULL)
        {
            const struct SoundModule *module = gSoundPlayer->module;

            block = (const u32 *)(
                gSoundPlayer->patterns
                + module->patternOffsets[module->orders[gSoundPlayer->orderIndex]]);
        }
        data = (const u8 *)block + BLOCK_HEADER_BYTES;
        value = Stream_ReadTriples(&streams->notes, data);
        note = value >> 7;
        cell[0] = note;
        cell[1] = note >> 8;
        cell[2] = value & 0x7F;
        stream = data + block[1];
        cell[3] = Stream_ReadPairs(&streams->volumes, stream);
        stream = data + block[2];
        value = Stream_ReadTriples(&streams->effects, stream);
        cell[4] = value >> 8;
        cell[5] = value;
        block = (const u32 *)(data + block[4]);
        return (const u8 *)block;
    }
    cell = decoder->cell;
    streams = decoder;
    value = Stream_ReadTriples(&streams->notes, NULL);
    note = value >> 7;
    cell[0] = note;
    cell[1] = note >> 8;
    cell[2] = value & 0x7F;
    cell[3] = Stream_ReadPairs(&streams->volumes, NULL);
    value = Stream_ReadTriples(&streams->effects, NULL);
    cell[4] = value >> 8;
    cell[5] = value;
    return NULL;
}
