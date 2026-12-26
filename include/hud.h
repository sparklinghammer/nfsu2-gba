/* The display over a race: its gauges, numbers and messages. */
#ifndef GUARD_HUD_H
#define GUARD_HUD_H

struct Animator;
struct AnimatorState;
struct CarState;
struct PartTrial;
struct World;

/* ---- the variables */

extern s32 gHudShown;                       /* the display over the race, off or on */
extern s32 gMetricUnits;                    /* 1 for kilometres, 0 for miles */

/* ---- hud_gauges.c */

/* Frames in hundredths of a second. */
s32 Time_ToHundredths(s32 frames);
/* The shown display reset with its items (show 1) or all hidden, and the messages cleared. */
void Hud_Reset(s32 show);
void Hud_SetGear(s32 unused, struct AnimatorState *item, struct CarState *car);
/* A gauge's offset from the engine's turn against its range. */
void Hud_SetEngineGauge(s32 unused, struct AnimatorState *item, struct CarState *car);
/* A bar's frame from the nitrous left, shown. */
void Hud_SetBar(s32 unused, struct AnimatorState *item, struct CarState *car);
/* A drag's item moved by the engine's heat. */
void Hud_SetHeatOffset(s32 unused, struct AnimatorState *item, struct CarState *car);
/* The lap being run and, beside it, the race's laps. */
void Hud_SetLap(s32 unused, struct AnimatorState *item, struct CarState *car);
/* A number in four digits. */
void Hud_SetNumber(s32 unused, struct AnimatorState *item, void *car);
/* The drift multiplier's item shows the current multiplier. */
void Hud_SetMultiplier(s32 unused, struct AnimatorState *item, void *car);
/* The units' sign. */
void Hud_SetUnits(s32 unused, struct AnimatorState *item, void *car);
/* A message started into a free slot, for the player. */
void RaceMessage_StartForPlayer(void *unused, u32 index, s32 time, s32 player);
/* A message started over its slot, for the player. */
void RaceMessage_ReplaceForPlayer(void *unused, s32 index, s32 time, s32 player);
/* Message 2 started, for the player. */
void RaceMessage_ShowWrongWay(void *unused, s32 time, s32 player);
/* Hud_SetUnits, then the next item shown. */
void Hud_SetUnitsAndShowNext(s32 unused, struct AnimatorState *item, void *car);

/* ---- hud_items.c */

/* The speed in three digits, in miles or kilometres. */
void Hud_SetSpeed(s32 unused, struct AnimatorState *item, struct CarState *car);
/* The car's place, and beside it the number of cars still in the race (kind 1 or 0x100). */
void Hud_SetPlace(s32 unused, struct AnimatorState *item, struct CarState *car);
/* A number in six digits. */
void Hud_SetNumber6(s32 unused, struct AnimatorState *item, void *car);
/* The time left, from the event's or the laps' limit. */
void Hud_SetTimeLeft(s32 unused, struct AnimatorState *item, void *car);
/* The time spent. */
void Hud_SetTimeSpent(s32 unused, struct AnimatorState *item, void *car);
/* The record to beat, as m:ss. */
void Hud_SetRecord(s32 unused, struct AnimatorState *item, void *car);
/* The tachometer. */
void Hud_SetTachometer(s32 unused, struct AnimatorState *item, struct CarState *car);

/* ---- hud_modes.c */

/* The item's frame set to the language. */
void Hud_SetLanguage(s32 unused, struct AnimatorState *item, void *car);

/* ---- race_hud.c */

/* Every item of the group shown and cleared, then the one the race mode has no use for hidden. */
void Hud_ResetItems(struct Animator *sprites);
/* The race mode's items set up, unless the display is off. */
void Hud_SetUpMode(struct Animator *sprites);

/* ---- race_messages.c */

/* Every slot stopped, and every message item of the race kind hidden and cleared. */
void RaceMessages_StopAll(struct Animator *sprites);
/* Each running slot's item blinked with its frame, and its time counted down. */
void RaceMessages_Step(struct Animator *sprites);
/* Message `index` stopped, and its item hidden. */
void RaceMessage_Stop(u32 index);
/* Message `index` started for `time` frames (at most 0xF4). */
void RaceMessage_Launch(u32 index, s32 time, bool32 force);

/* ---- race_state_hooks.c */

/* Three gauges of the car's HUD from Car_GetRatings's three numbers. */
void Hud_SetCarGauges(struct World *world, const struct PartTrial *trial);

#endif /* GUARD_HUD_H */
