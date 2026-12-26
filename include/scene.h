/* The description of a scene as the cartridge holds it: where its tables,
 * its pictures, its sprites and its models are. World_Load (track_tables.c)
 * copies most of it into the world; gSceneDescription keeps it at hand. */
#ifndef GUARD_SCENE_H
#define GUARD_SCENE_H

#include "world.h"

struct SceneDescription
{
    const u16 *palette;                         /* +0x00 */
    const u16 *palette2;                        /* +0x04: the second palettes */
    const u8 *store;                            /* +0x08: the walls' and floors' texels */
    const u8 *bank;                             /* +0x0C: the assets' bytes */
    const u8 *spriteTiles;                      /* +0x10: the sprites' tiles */
    struct TrackPoint *points;                  /* +0x14 */
    struct TrackNode *nodes;                    /* +0x18 */
    const struct PictureEntry *directory;       /* +0x1C: the textures' directory */
    const struct PictureEntry *assetDirectory;  /* +0x20 */
    const struct AnimatorFrame *spriteFrames;   /* +0x24: the sprites' directory */
    const void *shading;                        /* +0x28: 256 colours at 16 light levels, 4,096
                                                   bytes */
    const struct Animation *spriteAnimations;   /* +0x2C */
    const struct AnimatorPart *spriteParts;     /* +0x30 */
    const struct Model *models;                 /* +0x34: copied to the world's, and so on */
    const s16 *modelPoints;                     /* +0x38 */
    const u16 *modelIndices;                    /* +0x3C */
    const u16 *modelTexIndices;                 /* +0x40 */
    const struct TexPoint *modelTexPointsCopy;  /* +0x44: the same as modelTexPoints in the five
                                                   scenes */
    const struct TexPoint *modelTexPoints;      /* +0x48 */
    const u8 *modelSizesCopy;                   /* +0x4C: the same as modelSizes */
    const u8 *garageFloor;                      /* +0x50: the garage's ground, 512 columns of 128
                                                   texels */
    const u8 *modelSizes;                       /* +0x54 */
    u16 otherBank;                              /* +0x58: the second palettes', in banks */
    u16 paletteBank;                            /* +0x5A: the palette's */
    u8 unknown_5C[0x5E - 0x5C];
    u16 picture;                                /* +0x5E: the picture shown, whose colours fade */
    u16 skyPicture;                             /* +0x60 */
    s16 skyOffset;                              /* +0x62: the sky's height against the horizon */
    s16 gradientLine;                           /* +0x64: the line the sky's gradient starts on */
    u16 startSegment;                           /* +0x66: the stretch of the racing line the
                                                   camera starts on */
};

extern const struct SceneDescription *gSceneDescription;  /* the scene's */

/* ---- the variables */

extern const struct SceneDescription sTrackScenes[];  /* one scene a track */
extern const struct SceneDescription sScreenTemplate;  /* the front end's screens */
extern const u8 sRaceAssetStore[];          /* the race's pictures: their bytes */
extern const struct PictureEntry sRacePictures[];  /* and their directory */

/* Some of its pictures (src/data/race_pictures.s), the first of a run when it has several. */
#define RACE_PICTURE_PARTICLE   5       /* smoke: the sparks, the rain and the pieces */
#define RACE_PICTURE_COUNTDOWN  23      /* 3, 2, 1 */
#define RACE_PICTURE_FLAME      53      /* an exhaust's */
extern const u8 sSceneAssetStore[];         /* scenes 0 to 3's pictures: their bytes */
extern const struct PictureEntry sScenePictures[];  /* and their directory */

#endif /* GUARD_SCENE_H */
