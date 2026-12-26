/* rom:0x1E25F8..0x1F2138 -- the pictures of the race's display, listed in
 * include/race_picture_list.inc. Their directory is in race_picture_directory.s: the
 * colours of car_colours.c are between them. */

#define FOLDER race
#define STORE  sRaceAssetStore
#define ONLY_STORE
#include "picture_rows.inc"

	.text	0
	.balign	4, 0
	.global	sRaceAssetStore
	.type	sRaceAssetStore, %object
sRaceAssetStore:
#include "race_picture_list.inc"
	.size	sRaceAssetStore, . - sRaceAssetStore
