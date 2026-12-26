/* rom:0x38BDF8..0x65D0CC -- the four cities' walls, floors and skies: 194 pictures, the five
 * palettes, the pictures' directory and the table of light.
 *
 * The walls and floors are named by their number in a track's plan (texture, floor and
 * ceiling in world.h), the skies in tracks.c. The words beside a row say what is seen.
 * Palette 00 is the one the table of light is made from; a city takes the one after its
 * number. The fourth number is copied as it is: what it says is not known. The rows are
 * explained in include/picture_rows.inc, and what is made of them in
 * scripts/game_pictures.py.
 *
 * The store may hold less than it does, not more: what follows it has fixed places. */

#define FOLDER city
#define STORE  sSceneAssetStore
#include "picture_rows.inc"

	.text	0
	.balign	4, 0
	.global	sSceneAssetStore
	.type	sSceneAssetStore, %object
sSceneAssetStore:

	.text	1
	.global	sRaceColours
	.type	sRaceColours, %object
sRaceColours:
	.irp	bank, 00, 01, 02, 03, 04
	.incbin	"city/palette_\bank\().bin"
	.endr
	.size	sRaceColours, . - sRaceColours

	.global	sScenePictures
	.type	sScenePictures, %object
sScenePictures:

	wall	0000, 8, 8, 0xFFFF                 @ nothing
	wall	0001, 32, 32, 0                    @ a tile: U, the editor's own
	band	0002, 1, 128, 255                  @ the sky of city 0
	band	0003, 1, 128, 255                  @ the sky of city 1
	band	0004, 1, 128, 255                  @ the sky of city 2
	band	0005, 1, 128, 255                  @ the sky of city 3
	page	0006, 240, 64, 15                  @ the far view of city 0
	page	0007, 240, 64, 7                   @ the far view of city 1
	page	0008, 240, 64, 6                   @ the far view of city 2
	page	0009, 240, 64, 0                   @ the far view of city 3
	page	0010, 128, 512, 6                  @ a road
	page	0011, 512, 512, 6                  @ a crossroads
	page	0012, 2, 2, 5                      @ a dot
	page	0013, 128, 256, 4                  @ a road with yellow edges
	page	0014, 64, 64, 8, scrollX=0x200     @ water, moving
	page	0015, 64, 64, 5                    @ grass
	page	0016, 64, 64, 12                   @ gravel
	page	0017, 64, 64, 3                    @ paving
	page	0018, 64, 64, 9                    @ earth
	page	0019, 64, 64, 7, scrollX=0x200     @ earth
	page	0020, 64, 64, 4                    @ slabs
	page	0021, 64, 64, 7                    @ wood
	page	0022, 64, 64, 4                    @ stones
	page	0023, 64, 64, 5                    @ tiles
	page	0024, 64, 64, 3                    @ stones
	page	0025, 64, 64, 4                    @ slabs
	wall	0026, 512, 128, 7                  @ trees
	wall	0027, 512, 128, 7                  @ trees over a rail
	wall	0028, 128, 32, 3                   @ a low wall
	wall	0029, 128, 32, 3                   @ a rail
	wall	0030, 128, 32, 2                   @ a rail
	wall	0031, 128, 32, 4                   @ a low wall, striped
	wall	0032, 128, 32, 3                   @ a low wall, striped
	wall	0033, 128, 32, 7                   @ a low wall, striped
	wall	0034, 128, 64, 6                   @ a low wall, striped
	wall	0035, 128, 64, 3                   @ a low wall, striped
	wall	0036, 128, 64, 5, other=0x10       @ bushes with flowers
	wall	0037, 128, 64, 4                   @ a hedge
	wall	0038, 128, 64, 6                   @ bushes
	wall	0039, 128, 64, 6                   @ corrugated iron
	wall	0040, 128, 64, 3                   @ bricks
	wall	0041, 512, 128, 3                  @ a brick wall: PRIVATE PROPERTY
	wall	0042, 128, 128, 5                  @ a tunnel
	wall	0043, 128, 128, 5                  @ a metal fence
	wall	0044, 64, 128, 7                   @ a tower, far
	wall	0045, 64, 128, 6                   @ a tower, far
	wall	0046, 64, 128, 6                   @ a block of flats, far
	wall	0047, 64, 128, 5                   @ a tower, far
	wall	0048, 64, 128, 6                   @ a car park, far
	page	0049, 128, 128, 5                  @ a tunnel's road
	page	0050, 64, 64, 6                    @ dark tiles
	page	0051, 64, 64, 6                    @ dark tiles, a lamp
	wall	0052, 512, 128, 12                 @ windows
	wall	0053, 512, 128, 3                  @ windows
	wall	0054, 128, 128, 4                  @ windows
	wall	0055, 256, 128, 6                  @ a board: the game's
	wall	0056, 128, 128, 4                  @ the city hall
	wall	0057, 512, 128, 6, other=0x10      @ the stock exchange
	wall	0058, 512, 256, 4                  @ a front
	wall	0059, 512, 256, 3                  @ a front
	wall	0060, 512, 256, 5                  @ a front
	wall	0061, 512, 128, 5                  @ a front
	wall	0062, 512, 128, 5                  @ a front
	wall	0063, 512, 128, 3                  @ a front
	wall	0064, 512, 128, 6                  @ a front
	wall	0065, 512, 128, 12                 @ a front
	wall	0066, 512, 128, 3                  @ a front
	wall	0067, 512, 128, 12                 @ a front
	wall	0068, 512, 128, 6                  @ a front
	wall	0069, 512, 128, 3                  @ a front
	wall	0070, 512, 128, 6                  @ a front
	wall	0071, 512, 128, 3                  @ a front
	wall	0072, 512, 128, 12                 @ a front
	wall	0073, 128, 64, 4                   @ a board: NFS
	wall	0074, 128, 32, 9                   @ a sign: PHARMACY
	wall	0075, 128, 32, 9                   @ a sign: SUSHI
	wall	0076, 128, 64, 9                   @ a sign: BUFFET
	wall	0077, 128, 64, 14                  @ a board: OPENNING SOON
	wall	0078, 64, 64, 9                    @ a sign: chicken
	wall	0079, 64, 64, 9                    @ a sign: PAY PARKING
	wall	0080, 512, 128, 6                  @ a front
	wall	0081, 512, 128, 6, other=0x10      @ a front
	wall	0082, 512, 256, 6                  @ a front
	wall	0083, 512, 256, 6                  @ a front
	wall	0084, 64, 64, 6, other=0x10, frames=2, speed=0x40 @ a sign that turns, frame 1
	wall	0085, 64, 64, 6, other=0x10        @ frame 2
	wall	0086, 64, 64, 12, other=0x10, speed=0x80, scrollX=-0x400 @ the arrows of a bend, moving
	page	0087, 4, 4, 2, flags=0x10          @ a dot
	page	0088, 4, 4, 2, flags=0x10          @ a dot
	page	0089, 2, 2, 4                      @ a dot
	wall	0090, 512, 256, 5                  @ a front
	wall	0091, 32, 32, 0                    @ a tile: DT, the editor's own
	wall	0092, 32, 32, 0                    @ a tile: DT, the editor's own
	wall	0093, 32, 32, 0                    @ a tile: DT, the editor's own
	wall	0094, 32, 32, 0, scrollX=0x200     @ a tile: DT, the editor's own
	wall	0095, 32, 32, 0                    @ a tile: DT, the editor's own
	wall	0096, 512, 256, 9                  @ a front
	wall	0097, 512, 256, 6                  @ a warehouse
	wall	0098, 512, 256, 4                  @ a warehouse
	wall	0099, 512, 256, 4                  @ a ship's side
	wall	0100, 512, 128, 5                  @ a front
	wall	0101, 512, 128, 12                 @ a front
	wall	0102, 512, 128, 6                  @ a front
	wall	0103, 512, 128, 6                  @ a front
	wall	0104, 512, 128, 8                  @ red beams
	wall	0105, 512, 128, 3                  @ a front
	wall	0106, 512, 128, 5                  @ a store of crates
	wall	0107, 512, 128, 5                  @ a front
	wall	0108, 512, 128, 6                  @ a front
	wall	0109, 512, 128, 2                  @ a ship's side
	wall	0110, 512, 128, 5                  @ a front
	wall	0111, 512, 256, 4                  @ a hangar
	wall	0112, 256, 64, 6, scrollX=0x200    @ a train, moving
	wall	0113, 128, 64, 12                  @ a container
	wall	0114, 128, 64, 9                   @ a container
	wall	0115, 128, 64, 6                   @ a container
	wall	0116, 128, 64, 3                   @ a container
	wall	0117, 128, 64, 9                   @ a board: SHIPYARD
	wall	0118, 128, 64, 7                   @ a board: DOCK NO 3
	wall	0119, 64, 64, 5                    @ a sign: NO PARKING
	wall	0120, 64, 64, 5                    @ a sign: DO NOT PASS
	wall	0121, 128, 64, 3                   @ a sign: DELIVERY ENTRANCE
	wall	0122, 64, 128, 1                   @ beams
	wall	0123, 32, 32, 0                    @ a tile: IN, the editor's own
	wall	0124, 8, 8, 0xFFFF                 @ nothing
	wall	0125, 512, 256, 3                  @ a front
	wall	0126, 512, 256, 12                 @ a front
	wall	0127, 512, 128, 9                  @ trees
	wall	0128, 512, 128, 15                 @ a front
	wall	0129, 512, 128, 9                  @ a front
	wall	0130, 512, 128, 6                  @ a front
	wall	0131, 512, 128, 6                  @ a rock face
	wall	0132, 512, 128, 3                  @ a front
	wall	0133, 512, 128, 3                  @ a front
	wall	0134, 512, 256, 14                 @ a hall
	wall	0135, 512, 128, 7                  @ a front: FAST FOOD
	wall	0136, 128, 32, 9                   @ a sign: SUSHI
	wall	0137, 128, 32, 9                   @ a sign: CHINESE FOOD
	wall	0138, 128, 32, 9                   @ a sign: NFS
	wall	0139, 128, 32, 9                   @ a sign: FOOD
	wall	0140, 128, 32, 9                   @ a sign: RESTAURANT
	wall	0141, 128, 32, 9                   @ a sign: OPEN
	wall	0142, 128, 64, 14                  @ a board: a smile
	wall	0143, 64, 64, 12                   @ a board: THURSTON
	wall	0144, 64, 64, 6                    @ a board, torn
	wall	0145, 64, 32, 9                    @ a road sign: CITY ARENA
	wall	0146, 64, 32, 9                    @ a road sign: Hopwood Ave
	wall	0147, 512, 128, 12                 @ a front
	wall	0148, 512, 128, 3                  @ a front
	wall	0149, 512, 256, 14                 @ a front
	wall	0150, 512, 256, 6                  @ a front
	wall	0151, 512, 256, 6                  @ a front
	wall	0152, 32, 32, 0                    @ a tile: CO, the editor's own
	wall	0153, 512, 256, 3                  @ a church
	wall	0154, 512, 256, 0                  @ a front, abandoned
	wall	0155, 512, 128, 6                  @ rocks
	wall	0156, 512, 128, 6                  @ rocks
	wall	0157, 512, 128, 8                  @ a hangar
	wall	0158, 512, 128, 9                  @ a motel
	wall	0159, 512, 128, 3                  @ a front
	wall	0160, 512, 128, 9                  @ a front
	wall	0161, 512, 128, 12                 @ a front
	wall	0162, 512, 128, 1                  @ a building site
	wall	0163, 512, 128, 5                  @ a wall with lamps
	wall	0164, 128, 64, 3                   @ a board, torn
	wall	0165, 128, 64, 5                   @ a board: CURCURBITA
	wall	0166, 64, 64, 4                    @ a sign: KEEP OUT
	wall	0167, 64, 64, 14                   @ a sign: KEEP OUT
	wall	0168, 512, 128, 5                  @ a front
	wall	0169, 512, 128, 5                  @ a front
	wall	0170, 512, 256, 1                  @ a front
	wall	0171, 512, 256, 3                  @ a front
	wall	0172, 512, 256, 14                 @ a front
	wall	0173, 512, 128, 3                  @ a fence with holes
	wall	0174, 32, 32, 0                    @ a tile: CO, the editor's own
	wall	0175, 32, 32, 0                    @ a tile: CO, the editor's own
	wall	0176, 32, 32, 0                    @ a tile: CO, the editor's own
	wall	0177, 32, 32, 0                    @ a tile: CO, the editor's own
	wall	0178, 32, 32, 0                    @ a tile: CO, the editor's own
	wall	0179, 32, 32, 0                    @ a tile: CO, the editor's own
	wall	0180, 128, 64, 6                   @ planks
	wall	0181, 64, 128, 6                   @ concrete
	wall	0182, 64, 128, 5                   @ concrete
	wall	0183, 64, 64, 6                    @ a wall
	wall	0184, 128, 64, 7                   @ a wall
	wall	0185, 64, 64, 4                    @ a wall
	wall	0186, 64, 64, 3                    @ a wall
	wall	0187, 64, 64, 6                    @ a wall
	page	0188, 2, 2, 9                      @ a dot
	wall	0189, 512, 128, 6                  @ a hedge
	page	0190, 8, 8, 2                      @ a white square
	page	0191, 64, 64, 4                    @ a ceiling with lamps
	page	0192, 64, 64, 5                    @ a ceiling with lamps
	page	0193, 256, 256, 5                  @ a yellow grid on the road

	.text	0
	.org	sSceneAssetStore + 0x2CDD8C, 0
	.size	sSceneAssetStore, . - sSceneAssetStore
	.text	1
	.size	sScenePictures, . - sScenePictures

@ For each colour of palette 00, the number of the nearest to it at sixteen levels of light.
	.global	sSceneShading
	.type	sSceneShading, %object
sSceneShading:
	.incbin	"city/shading.bin"
	.size	sSceneShading, . - sSceneShading
	.text	0
