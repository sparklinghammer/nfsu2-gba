/* The renderer's routines that the game calls in IWRAM (docs/NFSU2_IWRAM_CODE.md).
 * The block is copied there from the cartridge, where these names stand; a
 * routine is called by its index, its distance from the block's start in
 * words (engine_calls.h's Iwram_Call routines). render.h declares the same
 * routines it has prototypes for as functions (Render_PointInPolygon). */
#ifndef GUARD_IWRAM_ROUTINES_H
#define GUARD_IWRAM_ROUTINES_H

extern const u8 Render_EmitWall[];          /* the first: the block's start */
extern const u8 Render_ArcTangent[];        /* an angle from its two sides */
extern const u8 Render_FindSector[];        /* the sector that holds the search place */
extern const u8 Render_CopyRect[];          /* a rectangle of texels copied */
extern const u8 Render_DrawBoxes[];         /* a frame: every box of the view drawn */

/* The index a routine is called by. */
#define IWRAM_ROUTINE(address)  (((u32)(address) - (u32)Render_EmitWall) >> 2)

#define ANGLE_ROUTINE   IWRAM_ROUTINE(Render_ArcTangent)
#define SECTOR_ROUTINE  IWRAM_ROUTINE(Render_FindSector)
#define BLIT_ROUTINE    IWRAM_ROUTINE(Render_CopyRect)
#define FRAME_ROUTINE   IWRAM_ROUTINE(Render_DrawBoxes)

#endif /* GUARD_IWRAM_ROUTINES_H */
