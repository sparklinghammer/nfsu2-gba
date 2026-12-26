/* rom:0x150138..0x1E1FE0 -- the pictures of the menus, their sixteen palettes and their
 * directory: 226 pictures, called by their number (the PICTURE_ names of front_end.h). The
 * words beside a row say what is seen.
 *
 * A picture does not say which palette it wants: a screen loads one of the sixteen (256
 * colours each) and its pictures are drawn for it. Those made of tiles use sixteen colours
 * of palette 0, the group their fourth number says. The rows are explained in
 * include/picture_rows.inc.
 *
 * The store may hold less than it does, not more: what follows it has fixed places. */

#define FOLDER menus
#define STORE  sAssetStore
#include "picture_rows.inc"

	.equ	STORE_BYTES, 0x8DEE0

	.text	0
	.balign	4, 0
	.global	sAssetStore
	.type	sAssetStore, %object
sAssetStore:

	.text	1
	.global	sPaletteBanks
	.type	sPaletteBanks, %object
sPaletteBanks:
	.irp	bank, 00, 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12, 13, 14, 15
	.incbin	"menus/palette_\bank\().bin"
	.endr
	.size	sPaletteBanks, . - sPaletteBanks

	.global	sPictureDirectory
	.type	sPictureDirectory, %object
sPictureDirectory:

	plain	0000, 8, 8, 12, spare=0x1101E68   @ noise
	packed	0001, 240, 160, 2                @ PICTURE_BACKGROUND: the logo over a grid
	plain	0002, 13, 3808, 0                 @ STYLE_LARGE: the large font, 224 glyphs of 17 rows
	packed	0003, 240, 160, 4                @ a background with lines for a list
	plain	0004, 96, 8, 0, frames=10         @ a bar, 0 tenths full
	plain	0005, 96, 8, 0                    @ a bar, 1 tenths full
	plain	0006, 96, 8, 0                    @ a bar, 2 tenths full
	plain	0007, 96, 8, 0                    @ a bar, 3 tenths full
	plain	0008, 96, 8, 0                    @ a bar, 4 tenths full
	plain	0009, 96, 8, 0                    @ a bar, 5 tenths full
	plain	0010, 96, 8, 0                    @ a bar, 6 tenths full
	plain	0011, 96, 8, 0                    @ a bar, 7 tenths full
	plain	0012, 96, 8, 0                    @ a bar, 8 tenths full
	plain	0013, 96, 8, 0                    @ a bar, 9 tenths full
	plain	0014, 96, 8, 1                    @ a bar, 10 tenths full
	plain	0015, 2, 2, 10                    @ a dot
	plain	0016, 2, 2, 10                    @ a dot
	packed	0017, 240, 160, 14               @ the background of the notice about driving
	packed	0018, 240, 160, 5                @ the publisher's logo
	packed	0019, 240, 160, 15               @ the title
	packed	0020, 240, 160, 15               @ a background: a car at night
	plain	0021, 2, 2, 0xFFFF                @ a dot
	packed	0022, 240, 160, 2                @ the keyboard of ENTER NAME
	plain	0023, 64, 16, 0                   @ the frame of a wide key
	plain	0024, 16, 16, 0                   @ the frame of a key
	plain	0025, 80, 5, 2                    @ a line
	plain	0026, 16, 8, 2                    @ a mark
	unread	0027, 2, 2, 15
	unread	0028, 2, 2, 14
	unread	0029, 2, 2, 14
	tiles	0030, 8, 8, 1                     @ a small frame
	tiles	0031, 32, 32, 4                   @ a padlock
	plain	0032, 32, 16, 0                   @ PICTURE_CAR
	plain	0033, 2, 2, 15                    @ a dot
	plain	0034, 40, 22, 7                   @ shown after a drag race
	tiles	0035, 64, 32, 0                   @ the title's logo, its left
	tiles	0036, 64, 64, 0                   @ its middle
	tiles	0037, 64, 32, 0                   @ its right
	plain	0038, 64, 16, 0                   @ PICTURE_SELECT
	plain	0039, 12, 12, 1                   @ PICTURE_PREVIOUS
	plain	0040, 12, 12, 7                   @ PICTURE_NEXT
	plain	0041, 228, 14, 4                  @ the publisher's notice in French
	plain	0042, 228, 14, 5                  @ in German
	plain	0043, 228, 14, 4                  @ in Italian
	plain	0044, 64, 16, 0                   @ PICTURE_BACK
	plain	0045, 240, 16, 9                  @ the title's rights, in French
	plain	0046, 240, 16, 9                  @ in German
	plain	0047, 240, 16, 9                  @ in Italian
	plain	0048, 13, 2912, 0                 @ STYLE_SMALL: the small font, 224 glyphs of 13 rows
	tiles	0049, 16, 16, 2                   @ an arrow lit: left
	tiles	0050, 16, 16, 2                   @ right
	plain	0051, 16, 16, 2                   @ PICTURE_UP_LIT
	plain	0052, 16, 16, 3                   @ PICTURE_DOWN_LIT
	tiles	0053, 16, 16, 0                   @ the same, not lit: left
	tiles	0054, 16, 16, 0                   @ right
	plain	0055, 16, 16, 2                   @ PICTURE_UP
	plain	0056, 16, 16, 2                   @ PICTURE_DOWN
	tiles	0057, 32, 8, 1, frames=5          @ four lamps, 0 lit
	tiles	0058, 32, 8, 1, frames=7          @ four lamps, 1 lit
	tiles	0059, 32, 8, 1, frames=7          @ four lamps, 2 lit
	tiles	0060, 32, 8, 1, frames=7          @ four lamps, 3 lit
	tiles	0061, 32, 8, 1, frames=7          @ four lamps, 4 lit
	tiles	0062, 16, 8, 1, frames=3          @ two lamps, 0 lit
	tiles	0063, 16, 8, 1, frames=7          @ two lamps, 1 lit
	tiles	0064, 16, 8, 1, frames=7          @ two lamps, 2 lit
	packed	0065, 240, 160, 5                @ the background while a race opens
	plain	0066, 12, 1392, 12                @ a third font, 116 glyphs of 12 rows; nothing shows it
	plain	0067, 16, 16, 1                   @ PICTURE_FITTED
	plain	0068, 16, 16, 1                   @ PICTURE_NOT_FITTED
	plain	0069, 16, 16, 1                   @ crossed out, lit
	plain	0070, 16, 16, 2                   @ PICTURE_LOCKED
	plain	0071, 2, 2, 4                     @ a dot
	packed	0072, 240, 160, 1                @ Nitrous Tuning's background
	plain	0073, 32, 112, 1                  @ its bar
	plain	0074, 8, 8, 10                    @ a piece of it
	plain	0075, 8, 8, 10                    @ a spot, step 1
	plain	0076, 8, 8, 10                    @ a spot, step 2
	plain	0077, 8, 8, 10                    @ a spot, step 3
	plain	0078, 8, 8, 10                    @ a spot, step 4
	plain	0079, 8, 8, 10                    @ a spot, step 5
	packed	0080, 240, 160, 1                @ a grid
	plain	0081, 32, 112, 1                  @ a bottle
	plain	0082, 16, 16, 8                   @ oxygen
	plain	0083, 16, 16, 8                   @ fuel
	plain	0084, 16, 16, 8                   @ a lever
	plain	0085, 16, 16, 8                   @ an arrow
	plain	0086, 32, 8, 10                   @ a strip
	plain	0087, 32, 8, 10                   @ a strip
	plain	0088, 32, 8, 10                   @ a strip
	plain	0089, 32, 8, 10                   @ a strip
	plain	0090, 32, 8, 10                   @ a strip
	plain	0091, 32, 8, 10                   @ a strip
	plain	0092, 32, 8, 10                   @ a strip
	plain	0093, 32, 8, 10                   @ a strip
	plain	0094, 32, 8, 10                   @ a strip
	plain	0095, 32, 8, 10                   @ a strip
	plain	0096, 16, 16, 1                   @ a digit: 0
	plain	0097, 16, 16, 1                   @ a digit: 1
	plain	0098, 16, 16, 1                   @ a digit: 2
	plain	0099, 16, 16, 1                   @ a digit: 3
	plain	0100, 16, 16, 1                   @ a digit: 4
	plain	0101, 16, 16, 1                   @ a digit: 5
	plain	0102, 16, 16, 1                   @ a digit: 6
	plain	0103, 16, 16, 1                   @ a digit: 7
	plain	0104, 16, 16, 1                   @ a digit: 8
	plain	0105, 16, 16, 1                   @ a digit: 9
	plain	0106, 8, 8, 15                    @ a lamp
	plain	0107, 32, 128, 2                  @ Engine Tuning's course: above the way
	plain	0108, 32, 128, 9                  @ below it
	plain	0109, 32, 16, 2                   @ a slope of its upper part
	plain	0110, 32, 16, 2                   @ a slope of its upper part
	plain	0111, 32, 32, 10                  @ a slope of its upper part
	plain	0112, 32, 32, 2                   @ a slope of its upper part
	plain	0113, 32, 64, 10                  @ a slope of its upper part
	plain	0114, 32, 64, 2                   @ a slope of its upper part
	plain	0115, 32, 48, 2                   @ a slope of its upper part
	plain	0116, 32, 48, 10                  @ a slope of its upper part
	plain	0117, 32, 64, 1                   @ a slope of its lower part
	plain	0118, 32, 48, 1                   @ a slope of its lower part
	plain	0119, 32, 32, 1                   @ a slope of its lower part
	plain	0120, 32, 16, 1                   @ a slope of its lower part
	plain	0121, 32, 16, 8                   @ a slope of its lower part
	plain	0122, 32, 32, 8                   @ a slope of its lower part
	plain	0123, 32, 48, 8                   @ a slope of its lower part
	plain	0124, 32, 64, 8                   @ a slope of its lower part
	plain	0125, 32, 16, 1                   @ the way, between them
	plain	0126, 32, 32, 1                   @ the same, higher
	plain	0127, 64, 16, 6                   @ a screen, dark
	plain	0128, 64, 16, 5                   @ a screen with a light, step by step
	plain	0129, 64, 16, 4                   @ a screen with a light, step by step
	plain	0130, 64, 16, 4                   @ a screen with a light, step by step
	plain	0131, 64, 16, 4                   @ a screen with a light, step by step
	plain	0132, 64, 16, 4                   @ a screen with a light, step by step
	plain	0133, 64, 16, 4                   @ a screen with a light, step by step
	plain	0134, 64, 16, 4                   @ a screen with a light, step by step
	plain	0135, 64, 16, 4                   @ a screen with a light, step by step
	plain	0136, 64, 16, 4                   @ a screen with a light, step by step
	plain	0137, 64, 16, 4                   @ a screen with a light, step by step
	plain	0138, 64, 16, 4                   @ a screen with a light, step by step
	plain	0139, 64, 16, 4                   @ a screen with a light, step by step
	plain	0140, 64, 16, 4                   @ a screen with a light, step by step
	plain	0141, 64, 16, 3                   @ a screen with a light, step by step
	plain	0142, 64, 16, 3                   @ a screen with a light, step by step
	plain	0143, 64, 16, 3                   @ a screen with a light, step by step
	plain	0144, 64, 16, 3                   @ a screen with a light, step by step
	plain	0145, 64, 16, 3                   @ a screen with a light, step by step
	plain	0146, 64, 16, 3                   @ a screen with a light, step by step
	plain	0147, 32, 16, 10                  @ its upper edge
	plain	0148, 32, 16, 1                   @ its lower edge
	plain	0149, 8, 8, 10                    @ a ball
	packed	0150, 240, 160, 0                @ the frame around the course
	plain	0151, 16, 16, 2                   @ PICTURE_DONE: a star
	plain	0152, 64, 8, 3                    @ a green bar
	packed	0153, 240, 160, 1                @ a dial, the background of a mini-game
	plain	0154, 180, 60, 7                  @ the dial with a narrower part left, step 1
	plain	0155, 180, 60, 7                  @ the dial with a narrower part left, step 2
	plain	0156, 180, 60, 7                  @ the dial with a narrower part left, step 3
	plain	0157, 180, 60, 7                  @ the dial with a narrower part left, step 4
	plain	0158, 96, 64, 1                   @ a closer dial
	plain	0159, 64, 64, 1                   @ a closer dial
	plain	0160, 64, 64, 1                   @ a closer dial
	plain	0161, 64, 64, 1                   @ a closer dial
	plain	0162, 32, 64, 1                   @ a closer dial
	plain	0163, 32, 64, 1                   @ a closer dial
	plain	0164, 16, 16, 7                   @ the needle's axis
	plain	0165, 144, 64, 4                  @ the dial, cut from 153
	plain	0166, 64, 16, 4                   @ a wave
	plain	0167, 64, 16, 4                   @ a wave
	plain	0168, 16, 16, 9                   @ a lamp: red
	plain	0169, 16, 16, 9                   @ a lamp: green
	plain	0170, 16, 16, 1                   @ a lamp: red, out
	plain	0171, 16, 16, 1                   @ a lamp: green, out
	plain	0172, 16, 16, 1                   @ a square lamp: red
	plain	0173, 16, 16, 1                   @ a square lamp: red, lit
	plain	0174, 16, 16, 1                   @ a square lamp: orange
	plain	0175, 16, 16, 1                   @ a square lamp: orange, lit
	plain	0176, 16, 16, 1                   @ a square lamp: yellow
	plain	0177, 16, 16, 1                   @ a square lamp: yellow, lit
	plain	0178, 16, 16, 1                   @ a square lamp: green
	plain	0179, 16, 16, 1                   @ a square lamp: green, lit
	plain	0180, 24, 128, 3                  @ a graph
	plain	0181, 64, 16, 3                   @ a bell curve
	plain	0182, 64, 16, 3                   @ a bell curve
	plain	0183, 64, 16, 3                   @ a bell curve
	packed	0184, 240, 160, 14               @ a graph, the background of a mini-game
	plain	0185, 16, 16, 2                   @ a mark
	plain	0186, 8, 16, 12                   @ a ruler
	plain	0187, 13, 13, 0                   @ a button: A
	plain	0188, 13, 13, 0                   @ a button: B
	plain	0189, 14, 12, 0                   @ a button: L
	plain	0190, 14, 12, 0                   @ a button: R
	plain	0191, 13, 13, 0                   @ a button: A, lit
	plain	0192, 13, 13, 0                   @ a button: B, lit
	plain	0193, 14, 12, 0                   @ a button: L, lit
	plain	0194, 14, 12, 0                   @ a button: R, lit
	packed	0195, 240, 160, 10               @ the background of the choice of a language
	plain	0196, 16, 16, 2                   @ PICTURE_LEFT_LIT
	plain	0197, 16, 16, 2                   @ PICTURE_RIGHT_LIT
	plain	0198, 16, 16, 0                   @ PICTURE_LEFT
	plain	0199, 16, 16, 0                   @ PICTURE_RIGHT
	plain	0200, 72, 56, 10                  @ a flag: English
	plain	0201, 72, 56, 15                  @ Italian
	plain	0202, 72, 56, 15                  @ French
	plain	0203, 72, 56, 15                  @ German
	plain	0204, 64, 68, 6                   @ a circuit's map
	plain	0205, 64, 68, 0                   @ a circuit's map
	plain	0206, 64, 68, 0                   @ a circuit's map
	plain	0207, 64, 68, 0                   @ a circuit's map
	plain	0208, 64, 68, 0                   @ a circuit's map
	plain	0209, 64, 68, 0                   @ a circuit's map
	plain	0210, 64, 68, 0                   @ a circuit's map
	plain	0211, 64, 68, 0                   @ a circuit's map
	plain	0212, 64, 68, 0                   @ a circuit's map
	plain	0213, 64, 68, 0                   @ a circuit's map
	plain	0214, 64, 68, 0                   @ a circuit's map
	plain	0215, 64, 68, 0                   @ a circuit's map
	plain	0216, 64, 68, 0                   @ a circuit's map
	plain	0217, 64, 68, 0                   @ a circuit's map
	plain	0218, 64, 68, 0                   @ a circuit's map
	plain	0219, 64, 68, 0                   @ a circuit's map
	plain	0220, 16, 16, 2                   @ PICTURE_SMALL_LEFT_LIT
	plain	0221, 16, 16, 2                   @ PICTURE_SMALL_RIGHT_LIT
	plain	0222, 16, 16, 0                   @ PICTURE_SMALL_LEFT
	plain	0223, 16, 16, 0                   @ PICTURE_SMALL_RIGHT
	plain	0224, 166, 30, 6                  @ the publisher's motto with its French; nothing shows it
	plain	0225, 14, 14, 2                   @ PICTURE_TICK

	.text	0
	.org	sAssetStore + STORE_BYTES, 0
	.size	sAssetStore, . - sAssetStore
	.text	1
	.size	sPictureDirectory, . - sPictureDirectory
	.text	0
