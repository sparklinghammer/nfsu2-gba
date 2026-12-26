/* What the tracks' and the scenes' tables point at (src/data/tracks.c): data that
 * the cartridge holds and the sources only name. */
#ifndef GUARD_TRACK_DATA_H
#define GUARD_TRACK_DATA_H

#include "race_data.h"
#include "scene.h"

/* A track's five lists: what stands on it, its path's segments and points, how
 * many nodes, points, entities and animations its world has, and its gates. */
#define DECLARE_TRACK_LISTS(name) \
    extern const struct Entity s##name##Placements[]; \
    extern const struct PathSegment s##name##Segments[]; \
    extern const struct PathPoint s##name##Path[]; \
    extern const u16 s##name##Counts[COUNT_COUNT]; \
    extern const struct PathLine s##name##Gates[]

extern const struct Entity sMenuWorldPlacements[];
extern const u16 sMenuWorldCounts[COUNT_COUNT];
DECLARE_TRACK_LISTS(MainStreetDrag);
DECLARE_TRACK_LISTS(MainStreetDragReversed);
DECLARE_TRACK_LISTS(WarehouseDrag);
DECLARE_TRACK_LISTS(WarehouseDragReversed);
DECLARE_TRACK_LISTS(FairgroundDrag);
DECLARE_TRACK_LISTS(FairgroundDragReversed);
DECLARE_TRACK_LISTS(FreewayDrag);
DECLARE_TRACK_LISTS(FreewayDragReversed);
DECLARE_TRACK_LISTS(OldCity);
DECLARE_TRACK_LISTS(OldCityReversed);
DECLARE_TRACK_LISTS(Financial);
DECLARE_TRACK_LISTS(FinancialReversed);
DECLARE_TRACK_LISTS(CityHall);
DECLARE_TRACK_LISTS(CityHallReversed);
DECLARE_TRACK_LISTS(IndustrialTour);
DECLARE_TRACK_LISTS(IndustrialTourReversed);
DECLARE_TRACK_LISTS(Docks);
DECLARE_TRACK_LISTS(DocksReversed);
DECLARE_TRACK_LISTS(Fairground);
DECLARE_TRACK_LISTS(FairgroundReversed);
DECLARE_TRACK_LISTS(Stadium);
DECLARE_TRACK_LISTS(StadiumReversed);
DECLARE_TRACK_LISTS(Archway);
DECLARE_TRACK_LISTS(ArchwayReversed);
DECLARE_TRACK_LISTS(Airport);
DECLARE_TRACK_LISTS(AirportReversed);
DECLARE_TRACK_LISTS(Freeway);
DECLARE_TRACK_LISTS(FreewayReversed);
DECLARE_TRACK_LISTS(CitysEdge);
DECLARE_TRACK_LISTS(CitysEdgeReversed);
DECLARE_TRACK_LISTS(DocksDrift);
DECLARE_TRACK_LISTS(DocksDriftReversed);

/* ---- the scenes: four cities, and the menus' world */

extern const struct TrackPoint sScene0Points[];
extern const struct TrackNode sScene0Nodes[];
extern const struct TrackPoint sScene1Points[];
extern const struct TrackNode sScene1Nodes[];
extern const struct TrackPoint sScene2Points[];
extern const struct TrackNode sScene2Nodes[];
extern const struct TrackPoint sScene3Points[];
extern const struct TrackNode sScene3Nodes[];
extern const struct TrackPoint sMenuWorldPoints[];
extern const struct TrackNode sMenuWorldNodes[];
extern const struct PictureEntry sMenuWorldPictures[];  /* its textures' directory */

extern const u16 sRaceColours[][256];       /* the cities' palettes: one unused, then one each */
extern const u16 sMenuColours[];
extern const u8 sSceneShading[];            /* 256 colours at 16 light levels */
extern const u8 sMenuShading[];
extern const u8 sWorldAssetStore[];         /* the cars' and parts' pictures: their bytes */
extern const struct PictureEntry sWorldAssetDirectory[];  /* and their directory */
extern const struct Animation sRaceSpriteAnimations[];
extern const struct AnimatorPart sRaceSpriteParts[];
extern const struct Animation sMenuSpriteAnimations[];
extern const struct AnimatorPart sMenuSpriteParts[];

/* ---- the models, the same in every scene */

extern const struct Model sModels[];
extern const s16 sModelPoints[];
extern const u16 sModelIndices[];
extern const u16 sModelTexIndices[];
extern const struct TexPoint sModelTexPoints[];
extern const u8 sModelSizes[];
extern const u8 sGarageFloor[];             /* 512 columns of 128 texels */

#endif /* GUARD_TRACK_DATA_H */
