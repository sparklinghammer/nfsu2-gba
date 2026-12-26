/* The sound driver's state, as its routines read it (specs/NFSU2_AUDIO.md,
 * whose section numbers are cited). Fields are declared by offset; no
 * routine reads the gaps by a name, and they keep unknown_ and their place. */
#ifndef GUARD_SOUND_DRIVER_H
#define GUARD_SOUND_DRIVER_H

#define PLAYER_CHANNELS     12

/* The configuration the driver's initialiser reads (specs/NFSU2_AUDIO.md,
 * "The configuration struct, read in the open"). */
struct SoundConfig
{
    void *work;                 /* +0x00: a work buffer */
    u32 workSize;               /* +0x04 */
    void *block;                /* +0x08: a block from the allocator */
    u32 blockSize;              /* +0x0C */
    const void *instruments;    /* +0x10: the music's instrument table */
    const void *effectBank;     /* +0x14: the sound effects' bank */
    u32 mixerKind;              /* +0x18: 0 or 1, how much buffer the mixer needs */
};

/* A run-length stream of the module (Stream_ReadPairs, Stream_ReadTriples). */
struct SoundStream
{
    const u8 *cursor;           /* +0x00 */
    s32 count;                  /* +0x04: the value's repeats left */
    s32 value;                  /* +0x08 */
};

/* A module, magic GBAMOD30 (spec section 9, "Inside a module"). */
struct SoundModule
{
    u32 magic[2];               /* +0x00: 'GBAM', 'OD30' */
    u8 unknown_08[0x28 - 0x08];
    s32 channels;               /* +0x28: its music channels */
    u8 unknown_2C[0x34 - 0x2C];
    s32 orderCount;             /* +0x34: entries of the order list */
    u8 unknown_38[0x13C - 0x38];
    u32 patternRows;            /* +0x13C */
    u32 mode;                   /* +0x140 */
    s32 tempo;                  /* +0x144 */
    s32 speed;                  /* +0x148 */
    u8 orders[0x24C - 0x14C];   /* +0x14C: the order list, closed by 0xFF */
    u32 patternOffsets[(0x650 - 0x24C) / 4];  /* +0x24C: each pattern's offset in the pattern
                                                 area */
    u8 patterns[1];             /* +0x650: the pattern area */
};

/* An instrument, 12 bytes; its sample follows the 256 records (spec
 * section 73: every field is spent by Effect_ApplyRow). */
struct SoundInstrument
{
    u16 sampleBytes;            /* +0x00: 0 for none */
    s16 fineTune;               /* +0x02: the channel's +0x44 */
    u16 startGain;              /* +0x04: the channel's gain at the note */
    u16 loopStart;              /* +0x06: in bytes */
    u16 loopLength;             /* +0x08: 0 for no loop */
    s16 semitones;              /* +0x0A: the channel's +0x3C */
};

/* An effect's record in the directory, 24 bytes. */
struct SoundEffect
{
    u32 offset;                 /* +0x00: its sample, from the directory's data */
    u32 length;                 /* +0x04: samples */
    u16 fineTune;               /* +0x08 */
    u8 unknown_0A[0x0C - 0x0A];
    u16 loopStart;              /* +0x0C */
    u16 loopEnd;                /* +0x0E: counted from loopStart, so the loop's length; 0
                                   for no loop */
    s32 rate;                   /* +0x10: Hz, when the caller gives none */
    u8 looping;                 /* +0x14 */
    u8 unknown_15[24 - 0x15];
};

/* One channel, 0x98 bytes. */
struct SoundChannel
{
    const s8 *sample;                       /* +0x00: the sample's current block */
    u32 position;                           /* +0x04: 20.12 within it */
    u32 step;                               /* +0x08: the mixer's step, 20.12 */
    u32 end;                                /* +0x0C: the position's limit */
    u32 loopStart;                          /* +0x10: added to the sample at the limit, once */
    u32 loopEnd;                            /* +0x14: the limit after a loop, from its start */
    s32 gain;                               /* +0x18: the gain mixed, 0 to 64 */
    s32 baseGain;                           /* +0x1C: the gain the channel was started with */
    u32 unusedZeroA;                        /* +0x20: 0 for a looping effect; read by nothing
                                               (specs/NFSU2_AUDIO.md section 47) */
    u32 unusedZeroB;                        /* +0x24: 0 for a looping effect; read by nothing
                                               (ibid.) */
    const s8 *loopSample;                   /* +0x28: a looping effect's sample; read by nothing
                                               (ibid.) */
    s32 unusedMinusOne;                     /* +0x2C: -1 for a looping effect; read by nothing
                                               (ibid.) */
    u8 unknown_30[0x3C - 0x30];
    s16 semitones;                          /* +0x3C: the instrument's +0x0A */
    u8 unknown_3E[0x40 - 0x3E];
    u16 effect;                             /* +0x40: the effect playing on it;
                                               a music channel's instrument */
    u8 unknown_42[0x44 - 0x42];
    s16 fineTune;                           /* +0x44: the instrument's +0x02 */
    u16 pitch;                              /* +0x46: the note, then its index (section 32) */
    u32 tickEffect;                         /* +0x48: the effect stepped each tick, 0 to 10 */
    u16 volumeUp;                           /* +0x4C: the volume slide's step up */
    u16 volumeDown;                         /* +0x4E: and down */
    u16 arpeggio1;                          /* +0x50: the arpeggio's two offsets */
    u16 arpeggio2;                          /* +0x52 */
    s16 vibratoOffset;                      /* +0x54: mode B's vibrato, in periods, signed
                                               (Player_TickEffects reads it with ldrsh,
                                               0x08137AC4 and 0x08137BE4) */
    u16 vibratoDepth;                       /* +0x56 */
    u16 vibratoSpeed;                       /* +0x58 */
    u16 vibratoPosition;                    /* +0x5A: 0 to 63 */
    u8 unknown_5C[0x5E - 0x5C];
    s16 portamentoOffset;                   /* +0x5E: mode B's slide so far */
    s16 portamentoSpeed;                    /* +0x60 */
    s16 portamentoStep;                     /* +0x62: mode B's step, its sign the direction */
    s16 portamentoNote;                     /* +0x64: mode B's target note */
    u8 unknown_66[0x78 - 0x66];
    u16 loopRow;                            /* +0x78: the pattern loop's first row (effect E6) */
    u16 loopCount;                          /* +0x7A: its repeats left */
    u16 looping;                            /* +0x7C: an effect that loops */
    u8 unknown_7E[0x80 - 0x7E];
    s32 slide;                              /* +0x80 */
    s32 vibrato;                            /* +0x84 */
    u32 slideMemory;                        /* +0x88: the last pitch slide's value */
    s32 gainMemory;                         /* +0x8C: a gain to restore, plus one */
    s16 priority;                           /* +0x90: an effect's, for Effects_PlayUnused;
                                               -1 free, 0x7FFF kept */
    u8 unknown_92[0x94 - 0x92];
    s32 portamentoTarget;                  /* +0x94: mode A's target index, 0 for none */
};

/* A music channel's row decoder, 0x58 bytes: three run-length streams
 * and the cell they give for the row. */
struct SoundRowDecoder
{
    struct SoundStream notes;   /* +0x00: triples; note and instrument */
    u8 unknown_0C[0x20 - 0x0C];
    struct SoundStream volumes; /* +0x20: pairs */
    u8 unknown_2C[0x30 - 0x2C];
    struct SoundStream effects; /* +0x30: triples; effect and its value */
    u8 unknown_3C[0x50 - 0x3C];
    u8 cell[6];                 /* +0x50: the row's cell */
    u8 unknown_56[0x58 - 0x56];
};

/* A player, 0xBA0 bytes: a module's music channels, then its effect
 * channels, as Sound_Reserve (0x08136578) counts them. */
struct SoundPlayer
{
    const struct SoundModule *module;       /* +0x00 */
    u32 mode;                               /* +0x04: the module's +0x140; 0, mode A, here */
    u32 patternRows;                        /* +0x08: the module's +0x13C, 64 */
    u32 leaveLoop;                          /* +0x0C: set, the next position jump ends
                                               the pattern instead and is cleared (set
                                               at Player_LeaveLoop (0x08136A98)) */
    u32 unusedRequest;                      /* +0x10: set by a routine nothing calls
                                               (SoundPlayer_SetUnusedRequest, 0x08136AC0), beside
                                               the one that sets leaveLoop; read by nothing */
    s32 speed;                              /* +0x14: ticks a row */
    s16 tempoFixed;                         /* +0x18: set when the game sets the
                                               tempo; the module's then ignored */
    u8 unknown_1A[0x1C - 0x1A];
    s32 rowDivisor;                         /* +0x1C: (tempo * 50) / 125 (section 39) */
    s32 rowCountdown;                       /* +0x20 */
    s32 rowLength;                          /* +0x24: speed * rate / rowDivisor samples */
    u8 unknown_28[0x2C - 0x28];
    s32 tickCountdown;                      /* +0x2C: samples to the next effects tick */
    s32 tickLength;                         /* +0x30: rate / rowDivisor samples */
    u8 unknown_34[0x38 - 0x34];
    s16 volumeTick;                         /* +0x38: the row's tick; the volume slides run after
                                               the first */
    s16 arpeggioTick;                       /* +0x3A: the arpeggio's step, 1 to 3 */
    s32 tempo;                              /* +0x3C */
    u32 row;                                /* +0x40: the row in the pattern */
    s32 orderIndex;                         /* +0x44: the order list's entry playing */
    u32 loopCount;                          /* +0x48: the times the order list wrapped */
    u8 patternBroken;                       /* +0x4C: set by a pattern break, cleared each row
                                               (one break a row, Effect_ApplyRow and
                                               Player_DecodeRow) */
    u8 unknown_4D[0x50 - 0x4D];
    const u8 *patterns;                     /* +0x50: the module's +0x650 */
    struct SoundChannel channels[PLAYER_CHANNELS];  /* +0x54 */
    struct SoundRowDecoder decoders[PLAYER_CHANNELS];  /* +0x774 */
    s32 musicChannels;                      /* +0xB94: the module's +0x28, at most 12 */
    s32 effectChannels;                     /* +0xB98: the rest of twelve, at most the engine's
                                               cap */
    s32 channelCount;                       /* +0xB9C */
};

/* The engine object at [gSoundEngine (0x030065D0)] (sections 26, 32, 42). */
struct SoundEngine
{
    s8 *buffers[2];                         /* +0x00: the two mixing buffers */
    u32 currentBuffer;                      /* +0x08: the one handed to the DMA next */
    u32 mixedBuffer;                        /* +0x0C: the half mixed last (Driver_FlipBuffers) */
    u32 frameHandedOver;                    /* +0x10: set when that half goes to the DMAs */
    u32 testTone;                           /* +0x14: never set in this cartridge (section 58) */
    s32 tonePhase;                          /* +0x18: its top five bits are the sample */
    s32 toneFrame;                          /* +0x1C: 0 to 59 */
    s32 appliedRate;                        /* +0x20: the rate index in use */
    s32 requestedRate;                      /* +0x24 */
    const u32 *noteTable;                   /* +0x28: mode B's steps by note for the
                                               rate (sNoteTables, 0x0878E7AC) */
    const u16 *periodTable;                 /* +0x2C: mode B's periods, sPeriodTable (0x08138220) */
    u8 *heapTop;                            /* +0x30: the bump allocator's top */
    u32 dmaSetUp;                           /* +0x34: set once the DMAs are set up */
    void *mixer;                            /* +0x38: the mixer's ARM code, unpacked into RAM */
    void *extraBlock;                       /* +0x3C: a 740-byte block never asked for (section
                                               52) */
    u32 waitForBeat;                        /* +0x40: the second module waits for a row that is a
                                               multiple of four (Player_OpenModuleAgain) */
    u32 mixingPaused;                       /* +0x44: no mixing while set (Mixer_Pause) */
    s32 mixRate;                            /* +0x48: Hz */
    s16 priority;                           /* +0x4C: the second player's module's */
    u8 unknown_4E[0x50 - 0x4E];
    s32 fade;                               /* +0x50: climbs by 3 a frame to 64 (section 37) */
    u8 secondPlaying;                       /* +0x54: a module asked for on the second player */
    u8 unknown_55[0x5C - 0x55];
    struct SoundPlayer players[2];          /* +0x5C, +0xBFC */
    const struct SoundInstrument *instruments;  /* +0x179C: 256 records of 12 bytes */
    const u8 *samples[256];                 /* +0x17A0: each instrument's sample, or NULL */
    const struct SoundEffect *effects;      /* +0x1BA0: the effects' directory, 24 bytes a record */
    const u8 *effectData;                   /* +0x1BA4: what follows the directory */
    s32 masterGain;                         /* +0x1BA8: 64 is unity */
    s32 musicVolume;                        /* +0x1BAC: min(8 * setting, 63) (section 38) */
    s32 effectsVolume;                      /* +0x1BB0 */
    u8 unknown_1BB4[0x1BB8 - 0x1BB4];
    u32 effectCount;                        /* +0x1BB8: the directory's records */
    s16 musicPlaying;                       /* +0x1BBC: set when a module starts, cleared when
                                               the music is silenced or ends without looping; the
                                               clamps' gate of the audio spec's section 51 */
    u8 unknown_1BBE[0x1BC0 - 0x1BBE];
    s32 loop;                               /* +0x1BC0: the music loops at the end of its orders */
    s32 effectChannelCap;                   /* +0x1BC4: 4 in this game (section 34) */
    u32 maxRate;                            /* +0x1BC8: the highest rate index allowed */
    u32 bufferSize;                         /* +0x1BCC: each mixing buffer's allocated bytes */
    s32 bufferLength;                       /* +0x1BD0 */
    u32 heapUsed;                           /* +0x1BD4: the bytes the allocator handed out */
    u32 objectSize;                         /* +0x1BD8: 0x1E4C, this object's size */
    s32 echoLengthA;                        /* +0x1BDC: 704 samples */
    s32 echoLengthB;                        /* +0x1BE0: 940 samples */
    s8 *echoBuffer;                         /* +0x1BE4 */
    s32 echoPositionA;                      /* +0x1BE8 */
    s32 echoPositionB;                      /* +0x1BEC */
    s32 echoLevel;                          /* +0x1BF0: 0 for no echo */
    u32 mixerKind;                          /* +0x1BF4: the configuration's +0x18 */
    const void *pendingModules[2];          /* +0x1BF8: the next module of each player */
    u8 restorePlayer;                       /* +0x1C00 */
    s8 *mixBuffer;                          /* +0x1C04: mixer 1's output this run */
    s32 mixSamples;                         /* +0x1C08 */
};

/* The mixer's ARM code, called through the engine's +0x38: once a channel
 * (mixer 0) or once a run with a list of channel records (mixer 1). */
typedef void (*MixChannelFunc)(struct SoundChannel *channel, s8 *buffer, s32 samples);
typedef void (*MixListFunc)(u32 *records, s8 *buffer, s32 samples);

/* A player's channel by index. matching: where the cartridge adds the
 * channels' offset (0x54) after the player, the driver built the address
 * as an integer, the index's bytes first; &player->channels[index] folds
 * the offset into the index's product. */
#define CHANNEL_AT(player, index) \
    ((struct SoundChannel *)((index) * sizeof(struct SoundChannel) + (u32)(player) + 0x54))

extern struct SoundEngine *gSoundEngine;
extern struct SoundPlayer *gSoundPlayer;        /* the player being worked on */

/* ---- the variables */

extern const u32 sMixingRates[];            /* the mixing rate in Hz, one a rate */
extern const u16 sTimerReloads[];           /* the timer's reload for it */
extern const u16 sDmaBufferLengths[];       /* the buffer's length for it */
extern const u32 *const sNoteTables[];      /* mode B's steps for it, by note */
extern const u32 sNoteSteps10512[];         /* those tables (src/data/sound_steps.c) */
extern const u32 sNoteSteps13379[];
extern const u32 sNoteSteps15282[];
extern const u32 sNoteSteps18157[];
extern const u32 sNoteSteps21024[];
extern const u32 sNoteSteps26758[];
extern const u32 sNoteSteps31536[];
extern const u32 sNoteSteps36314[];
extern const u32 sNoteSteps44100[];
extern const u16 sPeriodTable[];            /* mode B's periods, by note (section 47) */
extern const u16 sOctaveRates[];            /* one octave of rates, in 64ths of a semitone */
extern const u8 sVibratoSine[];             /* the vibrato's half sine, 32 entries */
extern s32 gMusicPlaying;                   /* the music playing (sound_control.c) */

/* ---- sound_dma.c */

/* The step again from the index as it stands, with the slide and the vibrato (section 79). */
void Driver_RecomputeStep(struct SoundChannel *channel);
/* Direct sound fed by DMA from the mixing buffer at the rate given. */
void Driver_SetUpDma(const void *buffer, s32 rate, s32 mode);
/* Direct sound stopped. */
void Driver_StopDma(void);

/* ---- sound_effects.c */

/* The echo over a mixed half. */
void Echo_Mix(s8 *buffer, s32 level, s32 samples);

/* ---- sound_mix_effects.c */

/* The effect channels (after the music's) mixed into a half, once each. */
void Mixer_MixEffects(s8 *buffer);

/* ---- sound_output.c */

/* The sound off. */
void Driver_Stop(void);
/* The sound on. */
void Driver_EnableMaster(void);
/* The master gain, 64 for unity (section 38). */
void Sound_SetMasterGain(s32 gain);
/* The music's volume, min(8 * setting, 63) (section 38). */
void Driver_SetMusicVolume(s32 volume);
/* The effects' volume. */
void Driver_SetEffectsVolume(s32 volume);
/* The frame's buffer handed to both DMAs. */
s8 *Driver_HandOverFrame(void);
/* The driver's rate changed, when asked. */
void Driver_ChangeRate(void);

/* ---- sound_play.c */

/* An effect started on one of the effect channels (they follow the music's). */
s32 Effects_Play(u32 id, s32 rate, s32 channel, s32 gain);
/* An effect channel's gain set and, given a rate, its step. */
void EffectChannel_SetGain(u32 channel, s32 rate, s32 gain);
/* An effect channel silenced. */
void Channel_ZeroGain(u32 channel);
/* Whether an effect channel is still playing (its limit above 2). */
s32 EffectChannel_IsPlaying(u32 channel);
/* A channel's volume slide, while the player's slides run. */
void Effect_SlideVolume(struct SoundChannel *channel);

/* ---- sound_player.c */

/* A module asked for on the first player. */
void Player_Start(const void *module);
/* The tick's first module-open path. */
void Player_OpenModule(void);
/* The tick's second module-open path, on the second player. */
void Player_OpenModuleAgain(void);

/* ---- sound_row.c */

/* Whether the music loops at the end of its order list (Sound_Start passes 1). */
void Music_SetLoop(s32 loop);

/* ---- sound_step.c */

/* A pitch index (64ths of a semitone below the top) to a rate. */
u32 Driver_ComputeStep(s32 index);

/* ---- sound_tick.c */

/* The tick, called once a frame by the game's frame routine (section 58). */
void Driver_Tick(void);
/* The frame's second pass. */
void Driver_FlipBuffers(void);
/* A module checked and its channels reserved on a player. */
s32 Sound_Reserve(struct SoundPlayer *player, const struct SoundModule *module);
s32 Driver_InitRate(struct SoundConfig *config, u32 rate, s32 effectChannels, s32 dmaMode);
/* The current player's module started at an entry of its order list. */
void Player_StartAtOrder(s32 order);
/* One music channel's cell for the row. */
const u8 *Player_DecodeChannelRow(struct SoundRowDecoder *decoder, const u32 *block, u32 row);

/* ---- sound_tone.c */

/* A 440 Hz tone. */
s32 Driver_PlayTestTone(s8 *buffer, s32 samples);

#endif /* GUARD_SOUND_DRIVER_H */
