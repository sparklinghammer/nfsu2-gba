/* rom:0x0FCD2C..0x0FD24C -- the game's side of the sound driver.
 *
 * The game starts the driver from a configuration it fills at gSoundConfig
 * (0x03006060), sets its three volumes from the two settings the options
 * screen keeps (music at gMusicVolume (0x0300595C), effects at gEffectsVolume
 * (0x0300554C)), mutes it, plays a sound effect for a game event, asks for a
 * music module by its index, and stops or places one sound effect on the
 * channel the table at sEffectChannels (0x0877B858) gives for it.
 * specs/NFSU2_AUDIO.md reads each piece: the configuration in section 34, the
 * volumes and their nine call sites in section 38, the mixer-rate index and
 * the module switch in section 42, the channel table in section 20, the
 * module table in "A module is chosen by index", the event dispatcher with
 * scripts/find_sound_effects.py. */
#include "global.h"
#include "sound_driver.h"
#include "link_exchange.h"
#include "memory.h"
#include "sound.h"

extern struct SoundConfig gSoundConfig;     /* 0x03006060 */
extern void *gDriverBlock;                  /* the block handed to the driver */

extern const u8 sInstruments[], sSoundEffects[];        /* src/data/sounds.s */

#define SOUND_WORK_BUFFER       ((void *)0x03005B10)
#define SOUND_BLOCK_SIZE        0x2000
#define RATE_10512_HZ           0       /* indexes of sMixingRates (section 42) */
#define RATE_21024_HZ           4
#define EFFECT_CHANNELS         4       /* the cap of four effect channels, section 34 */
#define DMA_MODE                2       /* the direct sound mode of section 26 */
#define VOLUME_MAX              63
#define VOLUME_1BA8             0x40
#define EFFECT_ID_COUNT         63      /* ids 1 to 63 */
#define NO_MUSIC                (-1)
#define SOUND_BLOCK_BYTES       0x26AC
#define EFFECT_REFUSED          0x7F
#define MODULE_FAST             7       /* the module played with the mixer at 21,024 Hz */
#define MODULE_SAME_AS_7        9       /* plays module 7's data */

/* The three bodies below are written out in their own functions further
 * down and inlined again into the functions that come first: the
 * cartridge has each of them both ways. */

/* The three volumes set to zero and the sound DMA stopped after four
 * frames: the mute path of section 38. */
static inline void MuteSound(void)
{
    Sound_SetMasterGain(0);
    Driver_SetMusicVolume(0);
    Driver_SetEffectsVolume(0);
    Main_LimitFrameRate(4);
    Driver_StopDma();
}

/* The driver started at 10,512 Hz, its volumes set from the settings, and
 * the master sound enabled. */
static inline void StartSound(void)
{
    s32 music;

    gSoundConfig.work = SOUND_WORK_BUFFER;
    gSoundConfig.workSize = 0x54C;
    gSoundConfig.block = gDriverBlock;
    gSoundConfig.blockSize = SOUND_BLOCK_SIZE;
    gSoundConfig.instruments = sInstruments;
    gSoundConfig.effectBank = sSoundEffects;
    gSoundConfig.mixerKind = 0;
    Driver_InitRate(&gSoundConfig, RATE_10512_HZ, EFFECT_CHANNELS, DMA_MODE);
    Sound_SetMasterGain(VOLUME_1BA8);
    music = gMusicVolume * 8;
    if (music > VOLUME_MAX)
        music = VOLUME_MAX;
    Driver_SetMusicVolume(music);
    Driver_SetEffectsVolume(gEffectsVolume * 8);
    Music_SetLoop(1);
    gMusicPlaying = NO_MUSIC;
    Driver_EnableMaster();
}

/* StartSound at 21,024 Hz with a larger work buffer whose address is left
 * as it was: Music_Request's copy. Sound_StartFast, further down, writes
 * the same steps with one more local. */
static inline void StartSoundFast(void)
{
    s32 music;
    /* matching: the block read before the first store, through a pointer */
    struct SoundConfig *config = &gSoundConfig;
    void *block = gDriverBlock;

    config->workSize = 0x6AC;
    config->block = block;
    config->blockSize = SOUND_BLOCK_SIZE;
    config->instruments = sInstruments;
    config->effectBank = sSoundEffects;
    config->mixerKind = 0;
    Driver_InitRate(config, RATE_21024_HZ, EFFECT_CHANNELS, DMA_MODE);
    Sound_SetMasterGain(VOLUME_1BA8);
    music = gMusicVolume * 8;
    if (music > VOLUME_MAX)
        music = VOLUME_MAX;
    Driver_SetMusicVolume(music);
    Driver_SetEffectsVolume(gEffectsVolume * 8);
    Music_SetLoop(1);
    gMusicPlaying = NO_MUSIC;
    Driver_EnableMaster();
}

/* rom:0x0FCD2C -- the driver's block given back if there is one, a new
 * one of 0x26AC bytes taken from the allocator (section 34), and the
 * driver started. */
void Sound_RestartDriver(void)
{
    if (gDriverBlock != NULL)
    {
        Memory_Free(gDriverBlock);
        gDriverBlock = NULL;
    }
    gDriverBlock = Memory_AllocateBlock(SOUND_BLOCK_BYTES);
    StartSound();
}

/* rom:0x0FCDD0 -- the sound effect for a game event (1 to 63), at a gain
 * from the effects setting: twice it for event 5, eleven and a quarter
 * times for 20, 21, 27 and 28, nine times for the others. While the
 * context's altEventSounds is set, the camera being under a roof (Camera_PlaceView),
 * eight events take other sounds. Returns what the
 * driver answers, or 0x7F for an event out of range. The second argument
 * is not read. */
s32 Sound_PlayEvent(s32 id, s32 unused)
{
    s32 volume;

    if ((u32)(id - 1) >= EFFECT_ID_COUNT)
        return EFFECT_REFUSED;

    if (id == 5)
        volume = gEffectsVolume * 2;
    else if (id == 20 || id == 21 || id == 27 || id == 28)
        volume = (gEffectsVolume + (gEffectsVolume >> 2)) * 9;
    else
        volume = gEffectsVolume * 9;

    if (gContext->altEventSounds)
    {
        if (id == 1)
            id = 22;
        else if (id == 2)
            id = 23;
        else if (id == 3)
            id = 24;
        else if (id == 4)
            id = 25;
        else if (id == 16)
            id = 26;
        else if (id == 20)
            id = 27;
        else if (id == 21)
            id = 28;
        else if (id == 10)
            id = 29;
    }
    return Effects_Play(id, 0, sEffectChannels[id], volume);
}

/* rom:0x0FCE90 -- music module `module` started, unless it is playing.
 * Module 7 is mixed at 21,024 Hz: the driver is restarted when the music
 * goes to it or leaves it (section 42). Module 9 plays module 7's data
 * at the usual rate. Returns 0 when nothing changed. */
s32 Music_Request(s32 module)
{
    if (gMusicPlaying == module)
        return 0;

    if (module == MODULE_FAST && gMusicPlaying != MODULE_FAST)
    {
        MuteSound();
        StartSoundFast();
    }
    else if (gMusicPlaying == MODULE_FAST)
    {
        MuteSound();
        StartSound();
    }

    if (module == MODULE_SAME_AS_7)
        Player_Start(sMusicModules[MODULE_FAST]);
    else
        Player_Start(sMusicModules[module]);
    gMusicPlaying = module;
    /* matching: no return here; the caller gets what Player_Start left in r0.
       A result variable merges the two calls, which the cartridge keeps apart */
}

/* rom:0x0FD014 -- StartSound on its own. */
void Sound_Start(void)
{
    StartSound();
}

/* rom:0x0FD09C -- the four effect channels silenced and the music stopped. */
void Sound_StopAll(void)
{
    Channel_ZeroGain(0);
    Channel_ZeroGain(1);
    Channel_ZeroGain(2);
    Channel_ZeroGain(3);
    Music_Silence();
    gMusicPlaying = NO_MUSIC;
}

/* rom:0x0FD0CC -- MuteSound on its own. */
void Sound_Mute(void)
{
    MuteSound();
}

/* rom:0x0FD0F0 -- does nothing. */
void Sound_UnusedEmpty1(void)
{
}

/* rom:0x0FD0F4 -- does nothing. */
void Sound_UnusedEmpty2(void)
{
}

/* rom:0x0FD0F8 -- the music volume from its setting, nine steps a unit:
 * the refresher the front end's fade uses (section 43). */
void Music_RefreshVolume(void)
{
    s32 music = gMusicVolume * 9;

    if (music > VOLUME_MAX)
        music = VOLUME_MAX;
    Driver_SetMusicVolume(music);
}

/* rom:0x0FD114 -- does nothing. */
void Sound_UnusedEmpty3(void)
{
}

/* rom:0x0FD118 -- the sound effects' volume handed to the sound driver (the
 * setting times 8). */
void Effects_RefreshVolume(void)
{
    Driver_SetEffectsVolume(gEffectsVolume * 8);
}

/* rom:0x0FD12C -- one sound effect stopped on its channel. */
void Sound_StopEffect(s32 id)
{
    u8 channel;

    if ((u32)(id - 1) < EFFECT_ID_COUNT)
    {
        channel = sEffectChannels[id];
        EffectChannel_SetGain(channel, 0, 0);
        Channel_ZeroGain(channel);
    }
}

/* rom:0x0FD158 -- the music stopped. */
void Music_Stop(void)
{
    gMusicPlaying = NO_MUSIC;
    Music_Silence();
}

/* rom:0x0FD170 -- one sound effect's channel given the rate it plays at, in
 * 8 Hz, and the effects volume. The engine's goes from 400 to 1100 with its
 * speed: 3200 to 8800 Hz. */
void Sound_SetEffectRate(s32 id, s32 rate)
{
    if ((u32)(id - 1) < EFFECT_ID_COUNT)
        EffectChannel_SetGain(sEffectChannels[id], rate * 8, gEffectsVolume * 8);
}

/* rom:0x0FD198 -- does nothing. */
void Sound_UnusedEmpty4(void)
{
}

/* rom:0x0FD19C -- does nothing. */
void Sound_UnusedEmpty5(void)
{
}

/* rom:0x0FD1A0 -- TRUE while the effects' channel plays. */
s32 Sound_IsEffectPlaying(s32 unused)
{
    /* matching: called without the channel, so on whatever r0 holds */
    return ((s32 (*)(void))EffectChannel_IsPlaying)();
}

/* rom:0x0FD1AC -- the driver started at 21,024 Hz on its own. Nothing calls
 * it (section 42). Not StartSoundFast: this copy also reads the block's
 * size into a local before the first store, which the cartridge shows, so
 * the two were written apart. */
void Sound_StartFast(void)
{
    s32 music;
    /* matching: the block and its size read before the first store, through
       a pointer */
    struct SoundConfig *config = &gSoundConfig;
    void *block = gDriverBlock;
    u32 blockSize = SOUND_BLOCK_SIZE;

    config->workSize = 0x6AC;
    config->block = block;
    config->blockSize = blockSize;
    config->instruments = sInstruments;
    config->effectBank = sSoundEffects;
    config->mixerKind = 0;
    Driver_InitRate(config, RATE_21024_HZ, EFFECT_CHANNELS, DMA_MODE);
    Sound_SetMasterGain(VOLUME_1BA8);
    music = gMusicVolume * 8;
    if (music > VOLUME_MAX)
        music = VOLUME_MAX;
    Driver_SetMusicVolume(music);
    Driver_SetEffectsVolume(gEffectsVolume * 8);
    Music_SetLoop(1);
    gMusicPlaying = NO_MUSIC;
    Driver_EnableMaster();
}

/* rom:0x0FD22C -- the four effect channels silenced. */
void Sound_SilenceEffects(void)
{
    Channel_ZeroGain(0);
    Channel_ZeroGain(1);
    Channel_ZeroGain(2);
    Channel_ZeroGain(3);
}
