/* rom:0x1F2B38..0x1F4104 -- the directory of the pictures of the race's display: an entry
 * each, worked out from include/race_picture_list.inc. The pictures are in race_pictures.s. */

#define FOLDER race
#define STORE  sRaceAssetStore
#define ONLY_DIRECTORY
#include "picture_rows.inc"

	.text	1
	.global	sRacePictures
	.type	sRacePictures, %object
sRacePictures:
#include "race_picture_list.inc"
	.size	sRacePictures, . - sRacePictures
	.text	0
