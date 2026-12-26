/* The game's side of the sound: music, events and effects (sound_control.c). */
#ifndef GUARD_SOUND_H
#define GUARD_SOUND_H

#define MUSIC_TITLE     7               /* the menus' music, after the seven of the races */
#define DEFAULT_MUSIC   4               /* the volumes of a new profile */
#define DEFAULT_EFFECTS 8

/* ---- the tables (src/data/sound_choices.c) */

extern const void *const sMusicModules[];   /* the nine modules of music */
extern const u8 sEffectChannels[];          /* the channel of each effect id */

/* ---- sound_control.c */

/* The driver's block given back if there is one. */
void Sound_RestartDriver(void);
/* The sound effect for a game event (1 to 63), at a gain from the effects setting. */
s32 Sound_PlayEvent(s32 id, s32 unused);
/* Music module `module` started, unless it is playing. */
s32 Music_Request(s32 module);
/* The sound started again. */
void Sound_Start(void);
/* The four effect channels silenced and the music stopped. */
void Sound_StopAll(void);
/* The sound muted. */
void Sound_Mute(void);
/* The music volume from its setting, nine steps a unit. */
void Music_RefreshVolume(void);
/* The sound effects' volume handed to the sound driver (the setting times 8). */
void Effects_RefreshVolume(void);
/* One sound effect stopped on its channel. */
void Sound_StopEffect(s32 id);
/* One sound effect's channel given a value and the effects volume. */
void Sound_SetEffectRate(s32 id, s32 rate);
/* TRUE while the effects' channel plays. */
s32 Sound_IsEffectPlaying(s32 unused);

/* ---- sound_tick.c */

/* The music silenced. */
void Music_Silence(void);

#endif /* GUARD_SOUND_H */
