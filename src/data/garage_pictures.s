/* rom:0x37A93C..0x38BDF8 -- the same for the menus' world, where the garage stands: five
 * pictures, one palette, their directory and its table of light (city_pictures.s). */

#define FOLDER garage
#define STORE  sGarageFloor
#include "picture_rows.inc"

	.text	0
	.balign	4, 0
	.global	sGarageFloor
	.type	sGarageFloor, %object
sGarageFloor:

	.text	1
	.global	sMenuColours
	.type	sMenuColours, %object
sMenuColours:
	.incbin	"garage/palette_00.bin"
	.size	sMenuColours, . - sMenuColours

	.global	sMenuWorldPictures
	.type	sMenuWorldPictures, %object
sMenuWorldPictures:

	page	0000, 2, 2, 5, spare=0x8016        @ a dot
	page	0001, 2, 2, 5, spare=0x2           @ a dot
	band	0002, 1, 256, 255, spare=0xFFFFFFFF @ the sky
	page	0003, 128, 256, 8, flags=0x10, frames=2 @ the garage's ground, light on
	page	0004, 128, 256, 8, spare=0x620, spareEnd=255 @ the same, light off

	.text	0
	.org	sGarageFloor + 0x10208, 0
	.size	sGarageFloor, . - sGarageFloor
	.text	1
	.size	sMenuWorldPictures, . - sMenuWorldPictures

@ For each colour of palette 00, the number of the nearest to it at sixteen levels of light.
	.global	sMenuShading
	.type	sMenuShading, %object
sMenuShading:
	.incbin	"garage/shading.bin"
	.size	sMenuShading, . - sMenuShading
	.text	0
