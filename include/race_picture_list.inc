/* The pictures of the race's display, in the order of their store and of their directory,
 * which are apart (race_pictures.s, race_picture_directory.s). Called by their number. The
 * words beside a row say what is seen; the rows are explained in picture_rows.inc. All are
 * made of tiles of sixteen colours, but four; the fourth number is the palette's, one of the
 * sixteen of sPaintColours (car_colours.c). */

	tiles	0000, 32, 32, 14, spare=0x11A4708 @ a white light
	tiles	0001, 16, 16, 15                  @ a red light
	plain	0002, 16, 16, 15                  @ stripes
	plain	0003, 16, 16, 2                   @ stripes
	plain	0004, 16, 16, 15                  @ stripes
	effect	0005, 16, 16, 1, frames=6        @ dark smoke, step 1
	effect	0006, 16, 16, 1                  @ dark smoke, step 2
	effect	0007, 16, 16, 1                  @ dark smoke, step 3
	tiles	0008, 16, 16, 1                   @ dark smoke, step 4
	effect	0009, 16, 16, 1                  @ dark smoke, step 5
	effect	0010, 16, 16, 1                  @ dark smoke, step 6
	effect	0011, 16, 16, 1, frames=6        @ grey smoke, step 1
	effect	0012, 16, 16, 1                  @ grey smoke, step 2
	effect	0013, 16, 16, 1                  @ grey smoke, step 3
	effect	0014, 16, 16, 1                  @ grey smoke, step 4
	effect	0015, 16, 16, 1                  @ grey smoke, step 5
	effect	0016, 16, 16, 1                  @ grey smoke, step 6
	effect	0017, 16, 16, 1, frames=6        @ white smoke, step 1
	effect	0018, 16, 16, 1                  @ white smoke, step 2
	effect	0019, 16, 16, 1                  @ white smoke, step 3
	effect	0020, 16, 16, 1                  @ white smoke, step 4
	effect	0021, 16, 16, 1                  @ white smoke, step 5
	effect	0022, 16, 16, 1                  @ white smoke, step 6
	tiles	0023, 64, 64, 1, frames=3         @ the countdown: 3
	tiles	0024, 64, 64, 1                   @ the countdown: 2
	tiles	0025, 64, 64, 1                   @ the countdown: 1
	tiles	0026, 64, 64, 0                   @ the dial, MPH
	tiles	0027, 64, 64, 0                   @ the dial, KMH
	tiles	0028, 64, 64, 0                   @ the dial, KM/H
	tiles	0029, 64, 64, 0                   @ the dial, km/h
	tiles	0030, 16, 16, 6, frames=10        @ a digit: 0
	tiles	0031, 16, 16, 6                   @ a digit: 1
	tiles	0032, 16, 16, 6                   @ a digit: 2
	tiles	0033, 16, 16, 6                   @ a digit: 3
	tiles	0034, 16, 16, 6                   @ a digit: 4
	tiles	0035, 16, 16, 6                   @ a digit: 5
	tiles	0036, 16, 16, 6                   @ a digit: 6
	tiles	0037, 16, 16, 6                   @ a digit: 7
	tiles	0038, 16, 16, 6                   @ a digit: 8
	tiles	0039, 16, 16, 6                   @ a digit: 9
	tiles	0040, 16, 16, 6                   @ R
	tiles	0041, 16, 16, 6                   @ N
	tiles	0042, 8, 8, 5, frames=10          @ a small digit: 0
	tiles	0043, 8, 8, 5, frames=10          @ a small digit: 1
	tiles	0044, 8, 8, 5, frames=10          @ a small digit: 2
	tiles	0045, 8, 8, 5, frames=10          @ a small digit: 3
	tiles	0046, 8, 8, 5, frames=10          @ a small digit: 4
	tiles	0047, 8, 8, 5, frames=10          @ a small digit: 5
	tiles	0048, 8, 8, 5, frames=10          @ a small digit: 6
	tiles	0049, 8, 8, 5, frames=10          @ a small digit: 7
	tiles	0050, 8, 8, 5, frames=10          @ a small digit: 8
	tiles	0051, 8, 8, 5, frames=10          @ a small digit: 9
	tiles	0052, 64, 64, 5                   @ the needle
	tiles	0053, 16, 16, 9, frames=6         @ a flame, step 1
	tiles	0054, 16, 16, 9                   @ a flame, step 2
	tiles	0055, 16, 16, 9                   @ a flame, step 3
	tiles	0056, 16, 16, 9                   @ a flame, step 4
	tiles	0057, 16, 16, 9                   @ a flame, step 5
	tiles	0058, 16, 16, 9                   @ a flame, step 6
	tiles	0059, 64, 32, 11                  @ a car struck out
	tiles	0060, 64, 32, 11                  @ out of time
	tiles	0061, 64, 32, 13                  @ the wrong way
	tiles	0062, 64, 32, 11                  @ the engine too hot
	tiles	0063, 64, 32, 11                  @ the engine broken
	tiles	0064, 64, 32, 12                  @ the tyres, step 1
	tiles	0065, 64, 32, 12                  @ the tyres, step 2
	tiles	0066, 64, 32, 12                  @ the tyres, step 3
	tiles	0067, 64, 32, 12                  @ the tyres, step 4
	tiles	0068, 64, 32, 12                  @ a lever and its gauge, step 1
	tiles	0069, 64, 32, 12                  @ a lever and its gauge, step 2
	tiles	0070, 64, 32, 12                  @ a lever and its gauge, step 3
	tiles	0071, 64, 32, 12                  @ a lever and its gauge, step 4
	tiles	0072, 64, 32, 12                  @ a lever and its gauge, step 5
	tiles	0073, 64, 32, 11                  @ too many revolutions
	tiles	0074, 64, 32, 11                  @ the car wrecked
	tiles	0075, 8, 8, 8                     @ a green block
	tiles	0076, 16, 16, 8                   @ a green block
	tiles	0077, 32, 8, 8                    @ a green block
	tiles	0078, 32, 8, 8                    @ a green block
	tiles	0079, 32, 8, 8                    @ a green block
	tiles	0080, 32, 8, 3                    @ a green block
	tiles	0081, 64, 32, 4                   @ a panel: POS, COMBO, P2
	tiles	0082, 64, 32, 4                   @ a panel: LAP, TIME, BEST
	tiles	0083, 32, 8, 4                    @ a panel without words: left
	tiles	0084, 32, 8, 4                    @ middle
	tiles	0085, 16, 8, 4                    @ right
	tiles	0086, 8, 32, 6, frames=7          @ a gauge, 0 of 6
	tiles	0087, 8, 32, 6                    @ a gauge, 1 of 6
	tiles	0088, 8, 32, 6                    @ a gauge, 2 of 6
	tiles	0089, 8, 32, 6                    @ a gauge, 3 of 6
	tiles	0090, 8, 32, 6                    @ a gauge, 4 of 6
	tiles	0091, 8, 32, 6                    @ a gauge, 5 of 6
	tiles	0092, 8, 32, 6                    @ a gauge, 6 of 6
	tiles	0093, 32, 64, 7                   @ a drag race's scale
	tiles	0094, 16, 32, 7                   @ a drag race's scale
	tiles	0095, 32, 32, 7                   @ a drag race's scale
	tiles	0096, 32, 32, 7                   @ a drag race's scale
	tiles	0097, 16, 16, 7                   @ a drag race's speed: its left
	tiles	0098, 32, 16, 7                   @ a drag race's speed: MPH
	tiles	0099, 32, 16, 7                   @ a drag race's speed: KMH
	tiles	0100, 32, 16, 7                   @ a drag race's speed: KM/H
	tiles	0101, 32, 16, 7                   @ a drag race's speed: km/h
	tiles	0102, 16, 8, 7, frames=10         @ a drag race's digit: 0
	tiles	0103, 16, 8, 7                    @ a drag race's digit: 1
	tiles	0104, 16, 8, 7                    @ a drag race's digit: 2
	tiles	0105, 16, 8, 7                    @ a drag race's digit: 3
	tiles	0106, 16, 8, 7                    @ a drag race's digit: 4
	tiles	0107, 16, 8, 7                    @ a drag race's digit: 5
	tiles	0108, 16, 8, 7                    @ a drag race's digit: 6
	tiles	0109, 16, 8, 7                    @ a drag race's digit: 7
	tiles	0110, 16, 8, 7                    @ a drag race's digit: 8
	tiles	0111, 16, 8, 7                    @ a drag race's digit: 9
	tiles	0112, 16, 8, 7                    @ R
	tiles	0113, 16, 8, 7                    @ N
	tiles	0114, 32, 8, 7                    @ a frame
	plain	0115, 8, 8, 0xFFFF                @ nothing
	tiles	0116, 16, 32, 7                   @ a drag race's scale, moving
	tiles	0117, 16, 32, 7                   @ a drag race's scale, moving
	tiles	0118, 16, 16, 7                   @ a drag race's scale, moving
	tiles	0119, 16, 8, 7                    @ a drag race's scale, moving
	tiles	0120, 8, 32, 7                    @ a black strip
	tiles	0121, 8, 32, 7                    @ N2O
	tiles	0122, 32, 32, 4, frames=2         @ a panel: POS, TIME, BEST
	tiles	0123, 32, 32, 4, frames=2         @ in French
	tiles	0124, 32, 32, 4, frames=2         @ in Italian
	tiles	0125, 32, 32, 4, frames=2         @ in German
	tiles	0126, 32, 32, 4, frames=2         @ its figures
	tiles	0127, 32, 32, 4, frames=2         @ a panel: LAP, TIME, COMBO
	tiles	0128, 32, 32, 4, frames=2         @ in French
	tiles	0129, 32, 32, 4, frames=2         @ in Italian
	tiles	0130, 32, 32, 4, frames=2         @ in German
	tiles	0131, 32, 32, 4, frames=2         @ its figures
	tiles	0132, 32, 32, 4, frames=2         @ a panel: POS, LAP
	tiles	0133, 32, 32, 4, frames=2         @ in French
	tiles	0134, 32, 32, 4, frames=2         @ in Italian
	tiles	0135, 32, 32, 4, frames=2         @ in German
	tiles	0136, 32, 32, 4, frames=2         @ its figures
	tiles	0137, 32, 32, 4, frames=2         @ a panel: TIME, BEST
	tiles	0138, 32, 32, 4, frames=2         @ in French
	tiles	0139, 32, 32, 4, frames=2         @ in Italian
	tiles	0140, 32, 32, 4, frames=2         @ in German
	tiles	0141, 32, 32, 4, frames=2         @ its figures
	tiles	0142, 32, 32, 4, frames=2         @ a panel: LAP, TIME, BEST
	tiles	0143, 32, 32, 4, frames=2         @ in French
	tiles	0144, 32, 32, 4, frames=2         @ in Italian
	tiles	0145, 32, 32, 4, frames=2         @ in German
	tiles	0146, 32, 32, 4, frames=2         @ its figures
	tiles	0147, 32, 32, 4, frames=2         @ a panel: LAP, TIME
	tiles	0148, 32, 32, 4, frames=2         @ in French
	tiles	0149, 32, 32, 4, frames=2         @ in Italian
	tiles	0150, 32, 32, 4, frames=2         @ in German
	tiles	0151, 32, 32, 4, frames=2         @ its figures
	tiles	0152, 32, 16, 4, frames=2         @ TARGET
	tiles	0153, 32, 16, 4, frames=2         @ its figures
	tiles	0154, 8, 8, 7                     @ an arrow
