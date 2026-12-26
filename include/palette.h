/* The two palettes: loaded, scaled, faded and darkened, at once or by a run. */
#ifndef GUARD_PALETTE_H
#define GUARD_PALETTE_H

struct PaletteFade;

/* ---- the variables */

extern u16 *gPaletteShadow;                 /* the palette as the screen will have it */
extern u16 *gSkyGradient;                   /* the sky's colours, one a line */
extern u16 *gGradientNext;                  /* the next one (sky_interrupt.c) */
extern const u16 sPaletteBanks[][256];      /* the palettes, 512 bytes a bank */

/* ---- car_effects.c */

/* Each player's paint put in the palette's shadow from entry 0xD0. */
void Palette_LoadPlayerPaints(void);

/* ---- engine_fade.c */

/* A run of colours in any buffer darkened in place. */
void Palette_DarkenBuffer(u16 *colours, u32 first, u32 count, s32 amount);
/* A run of colours faded toward a run of targets. */
void Palette_FadeBufferUp(u16 *colours, const u16 *targets, u32 first, u32 count, s32 step);

/* ---- engine_layer_setup.c */

/* One step of a fade. */
void PaletteFade_Step(struct PaletteFade *fade);

/* ---- engine_obj_palette.c */

/* The whole sprite palette. */
s32 ObjPalette_LoadAll(const u16 *colours);
/* One of the sprites' entries. */
s32 ObjPalette_SetEntry(u16 index, u16 colour);
/* The sprites' Palette_LoadRunScaled. */
void ObjPalette_LoadRunScaled(const u16 *colours, u32 red, u32 green, u32 blue, u32 first,
                              u32 count);
/* The sprites' Palette_DarkenRun. */
void ObjPalette_DarkenRun(u32 first, u32 count, s32 amount);
/* The sprites' Palette_FadeRunUp. */
void ObjPalette_FadeRunUp(const u16 *targets, u32 first, u32 count, s32 step);

/* ---- engine_palette.c */

/* The whole background palette. */
s32 Palette_LoadAll(const u16 *colours);
/* One entry from a 15-bit colour. */
s32 Palette_SetEntry(u16 index, u16 colour);
/* One entry from its three 5-bit components (the neons are written so). */
s32 Palette_WriteEntry(u16 index, u16 red, u16 green, u16 blue);
/* A run of entries from `first`, inside the palette. */
s32 Palette_LoadRun(u16 first, const u16 *colours, u16 count);
/* A run of entries, each component scaled. */
void Palette_LoadRunScaled(const u16 *colours, u32 red, u32 green, u32 blue, u32 first, u32 count);
/* A run of entries darkened in place. */
void Palette_DarkenRun(u32 first, u32 count, s32 amount);
/* A run of entries faded up toward target colours. */
void Palette_FadeRunUp(const u16 *targets, u32 first, u32 count, s32 step);
/* The whole palette darkened in place. */
void Palette_Darken(s32 amount);
/* The whole palette faded up toward target colours. */
void Palette_FadeUp(const void *data, s32 step);
/* The whole palette, each component scaled. */
void Background_LoadFromBank(const void *data, u32 red, u32 green, u32 blue);

/* ---- system_setup.c */

/* Count colours copied into the palette's shadow from colour first on. */
void Palette_CopyToShadow(s32 first, const u16 *colours, s32 count);
/* A whole palette, 256 colours, copied into its shadow. */
void Palette_Load(const u16 *colours);

#endif /* GUARD_PALETTE_H */
