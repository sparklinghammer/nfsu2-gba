/* rom:0x1F51A4..0x367858 -- the pictures of the cars and of what is on the road, and their
 * directory: 1,009 of them, in the order of the cartridge. A picture is called by its
 * number: a car's atlas in car_models.c, its parts in part_places.c, the rest by the
 * entities that show it.
 *
 * The rows are explained in include/picture_rows.inc; here the fourth number is a class, not
 * a palette.
 *
 * The class of a part is read by nothing known. A car's kits are five pictures each, the
 * front bumper's face and side, the rear one's and the skirt, then four each from the
 * seventh kit on, which has no skirt. A car without them keeps the numbers: its pictures
 * are 2 x 2 and are not drawn.
 *
 * The store may hold less than it does, not more: the directory's place is fixed. */

#define FOLDER world
#define STORE  sWorldAssetStore
#include "picture_rows.inc"

	.equ	STORE_BYTES, 0x1698D0

	.text	0
	.balign	4, 0
	.global	sWorldAssetStore
	.type	sWorldAssetStore, %object
sWorldAssetStore:
	.text	1
	.global	sWorldAssetDirectory
	.type	sWorldAssetDirectory, %object
sWorldAssetDirectory:
	plain	0000, 2, 2, 6, spare=0x1E20258 @ not drawn
	plain	0001, 2, 2, 6               @ not drawn

@ The cars: each one's atlas, and what stands for it when it is far.
	packed	0002, 256, 200, 0, spare=0x626D4107 @ car 0, Nissan Skyline
	packed	0003, 16, 16, 0, spare=0x1 @ the same, far
	packed	0004, 256, 200, 0, spare=0x6D410700 @ car 1, Mazda RX-7
	packed	0005, 16, 16, 0, spare=0x140 @ the same, far
	packed	0006, 256, 200, 0, spare=0x41070000 @ car 2, Mazda RX-8
	packed	0007, 16, 16, 0, spare=0x14010 @ the same, far
	packed	0008, 256, 200, 0, spare=0x7000000 @ car 3, Nissan Skyline
	packed	0009, 16, 16, 0, spare=0x1401000 @ the same, far
	packed	0010, 256, 200, 0, spare=0x1, spareEnd=0x3F @ car 4, Nissan Skyline
	packed	0011, 16, 16, 0, spare=0x40100000 @ the same, far
	packed	0012, 256, 200, 0, spare=0x81005 @ car 5, Nissan 350Z
	packed	0013, 16, 16, 0, spare=0x7FE36F @ the same, far
	packed	0014, 256, 200, 0          @ car 6, Nissan 240SX
	packed	0015, 16, 16, 0, spare=0xDEDD63 @ the same, far
	packed	0016, 256, 200, 1, spare=0xFF00FF @ car 7, Nissan 350Z
	packed	0017, 16, 16, 0, spare=0xFF00FF @ the same, far
	packed	0018, 256, 200, 0, spare=0xFF00FF @ car 8, Toyota Supra
	packed	0019, 16, 16, 0, spare=0xFF00FF @ the same, far
	packed	0020, 256, 200, 0, spare=0xFF00FF @ car 9, Mazda RX-8
	packed	0021, 16, 16, 0, spare=0xFF00FF @ the same, far

@ What most cars share.
	packed	0022, 56, 30, 0, spare=0xFF00FF @ hood scoop 1
	packed	0023, 50, 47, 0, spare=0xFF00FF @ hood scoop 2
	plain	0024, 37, 61, 0, spare=0xFF00FF @ hood scoop 3
	packed	0025, 48, 29, 0, spare=0xFF00FF @ hood scoop 4
	packed	0026, 50, 43, 0, spare=0xFF00FF @ hood scoop 5
	packed	0027, 31, 68, 0, spare=0xFF00FF @ hood scoop 6
	plain	0028, 23, 30, 0, spare=0xFF00FF @ roof scoop 1
	plain	0029, 24, 27, 0, spare=0xFF00FF @ roof scoop 2
	plain	0030, 26, 21, 0, spare=0xFF00FF @ roof scoop 3
	plain	0031, 22, 20, 0, spare=0xFF00FF @ roof scoop 4
	plain	0032, 21, 17, 0, spare=0xFF00FF @ roof scoop 5
	plain	0033, 14, 37, 0, spare=0xFF00FF @ roof scoop 6

@ Car 0, Nissan Skyline: its parts.
	packed	0034, 60, 67, 15, spare=0xFF00FF @ the livery of car 0
	packed	0035, 24, 34, 15, spare=0xFF00FF @ the livery of car 0
	plain	0036, 2, 2, 1, spare=0xFF00FF @ not drawn
	plain	0037, 2, 2, 0, spare=0xFF00FF @ not drawn
	plain	0038, 2, 2, 0, spare=0xFF00FF @ not drawn
	plain	0039, 2, 2, 0, spare=0xFF00FF @ not drawn
	plain	0040, 2, 2, 0, spare=0xFF00FF, spareEnd=0x2 @ not drawn
	plain	0041, 2, 2, 1               @ not drawn
	plain	0042, 2, 2, 0               @ not drawn
	plain	0043, 2, 2, 0               @ not drawn
	plain	0044, 2, 2, 0               @ not drawn
	plain	0045, 2, 2, 0               @ not drawn
	plain	0046, 2, 2, 1               @ not drawn
	plain	0047, 2, 2, 0               @ not drawn
	plain	0048, 2, 2, 0               @ not drawn
	plain	0049, 2, 2, 0               @ not drawn
	plain	0050, 2, 2, 0               @ not drawn
	plain	0051, 2, 2, 0               @ not drawn
	plain	0052, 2, 2, 0               @ not drawn
	plain	0053, 2, 2, 0               @ not drawn
	plain	0054, 2, 2, 0               @ not drawn
	plain	0055, 2, 2, 0               @ not drawn
	plain	0056, 2, 2, 0               @ not drawn
	plain	0057, 2, 2, 1               @ not drawn
	plain	0058, 2, 2, 0, spare=0x80105 @ not drawn
	plain	0059, 2, 2, 1, spare=0x10, spareEnd=0x44 @ not drawn
	plain	0060, 2, 2, 0               @ not drawn
	plain	0061, 2, 2, 1               @ not drawn
	plain	0062, 2, 2, 0               @ not drawn
	plain	0063, 2, 2, 0               @ not drawn

@ Car 1, Mazda RX-7: its parts.
	packed	0064, 55, 51, 0, spare=0x98 @ front bumper 1, its face
	packed	0065, 31, 40, 1            @ front bumper 1, its side
	packed	0066, 89, 54, 0            @ rear bumper 1, its face
	packed	0067, 49, 46, 0            @ rear bumper 1, its side
	packed	0068, 131, 40, 0           @ side skirt 1
	packed	0069, 55, 51, 0            @ front bumper 2, its face
	packed	0070, 31, 40, 1            @ front bumper 2, its side
	packed	0071, 89, 54, 0            @ rear bumper 2, its face
	packed	0072, 49, 46, 0            @ rear bumper 2, its side
	packed	0073, 131, 40, 0           @ side skirt 2
	packed	0074, 55, 51, 0            @ front bumper 3, its face
	packed	0075, 31, 40, 1, spare=0xE8 @ front bumper 3, its side
	packed	0076, 89, 54, 0, spare=0x83 @ rear bumper 3, its face
	packed	0077, 49, 46, 0, spareEnd=0xFF @ rear bumper 3, its side
	packed	0078, 131, 40, 0, spare=0xFFFFFFEB @ side skirt 3
	packed	0079, 55, 51, 0, spareEnd=0xFF @ front bumper 4, its face
	packed	0080, 31, 40, 1, spare=0xFFFFFFEB @ front bumper 4, its side
	packed	0081, 89, 54, 0, spareEnd=0xFF @ rear bumper 4, its face
	packed	0082, 49, 46, 0, spare=0xFFFFFFEB @ rear bumper 4, its side
	packed	0083, 131, 40, 0, spareEnd=0xFF @ side skirt 4
	packed	0084, 55, 51, 0, spare=0xFFFFFFEB @ front bumper 5, its face
	packed	0085, 31, 40, 1            @ front bumper 5, its side
	packed	0086, 89, 54, 0            @ rear bumper 5, its face
	packed	0087, 49, 46, 0            @ rear bumper 5, its side
	packed	0088, 131, 40, 0           @ side skirt 5
	packed	0089, 55, 51, 0            @ front bumper 6, its face
	packed	0090, 31, 40, 1, spare=0x1005 @ front bumper 6, its side
	packed	0091, 89, 54, 0            @ rear bumper 6, its face
	packed	0092, 49, 46, 0            @ rear bumper 6, its side
	packed	0093, 131, 40, 0           @ side skirt 6

@ Car 2, Mazda RX-8: its parts.
	packed	0094, 82, 45, 0            @ front bumper 1, its face
	packed	0095, 35, 41, 0            @ front bumper 1, its side
	packed	0096, 71, 58, 0            @ rear bumper 1, its face
	packed	0097, 43, 56, 1            @ rear bumper 1, its side
	packed	0098, 148, 46, 0           @ side skirt 1
	packed	0099, 82, 45, 0            @ front bumper 2, its face
	packed	0100, 35, 41, 0            @ front bumper 2, its side
	packed	0101, 71, 58, 0            @ rear bumper 2, its face
	packed	0102, 43, 56, 1            @ rear bumper 2, its side
	packed	0103, 148, 46, 0           @ side skirt 2
	packed	0104, 82, 45, 0            @ front bumper 3, its face
	packed	0105, 35, 41, 0            @ front bumper 3, its side
	packed	0106, 71, 58, 0            @ rear bumper 3, its face
	packed	0107, 43, 56, 1            @ rear bumper 3, its side
	packed	0108, 148, 46, 0           @ side skirt 3
	packed	0109, 82, 45, 0            @ front bumper 4, its face
	packed	0110, 35, 41, 0, spareEnd=0x1 @ front bumper 4, its side
	packed	0111, 71, 58, 0            @ rear bumper 4, its face
	packed	0112, 43, 56, 1            @ rear bumper 4, its side
	packed	0113, 148, 46, 0           @ side skirt 4
	packed	0114, 82, 45, 0            @ front bumper 5, its face
	packed	0115, 35, 41, 0            @ front bumper 5, its side
	packed	0116, 71, 58, 0            @ rear bumper 5, its face
	packed	0117, 43, 56, 1            @ rear bumper 5, its side
	packed	0118, 148, 46, 0           @ side skirt 5
	packed	0119, 82, 45, 0            @ front bumper 6, its face
	packed	0120, 35, 41, 0            @ front bumper 6, its side
	packed	0121, 71, 58, 0            @ rear bumper 6, its face
	packed	0122, 43, 56, 1            @ rear bumper 6, its side
	packed	0123, 148, 46, 0           @ side skirt 6

@ Car 3, Nissan Skyline: its parts.
	packed	0124, 51, 50, 0            @ front bumper 1, its face
	packed	0125, 43, 48, 0            @ front bumper 1, its side
	packed	0126, 96, 56, 0            @ rear bumper 1, its face
	packed	0127, 44, 57, 0            @ rear bumper 1, its side
	packed	0128, 141, 47, 0           @ side skirt 1
	packed	0129, 51, 50, 0            @ front bumper 2, its face
	packed	0130, 43, 48, 0            @ front bumper 2, its side
	packed	0131, 96, 56, 0            @ rear bumper 2, its face
	packed	0132, 44, 57, 0            @ rear bumper 2, its side
	packed	0133, 141, 47, 0           @ side skirt 2
	packed	0134, 51, 50, 0            @ front bumper 3, its face
	packed	0135, 43, 48, 0            @ front bumper 3, its side
	packed	0136, 96, 56, 0            @ rear bumper 3, its face
	packed	0137, 44, 57, 0            @ rear bumper 3, its side
	packed	0138, 141, 47, 0           @ side skirt 3
	packed	0139, 51, 50, 0            @ front bumper 4, its face
	packed	0140, 43, 48, 0            @ front bumper 4, its side
	packed	0141, 96, 56, 0            @ rear bumper 4, its face
	packed	0142, 44, 57, 0            @ rear bumper 4, its side
	packed	0143, 141, 47, 0           @ side skirt 4
	packed	0144, 51, 50, 0            @ front bumper 5, its face
	packed	0145, 43, 48, 0            @ front bumper 5, its side
	packed	0146, 96, 56, 0            @ rear bumper 5, its face
	packed	0147, 44, 57, 0            @ rear bumper 5, its side
	packed	0148, 141, 47, 0           @ side skirt 5
	packed	0149, 51, 50, 0            @ front bumper 6, its face
	packed	0150, 43, 48, 0            @ front bumper 6, its side
	packed	0151, 96, 56, 0            @ rear bumper 6, its face
	packed	0152, 44, 57, 0            @ rear bumper 6, its side
	packed	0153, 141, 47, 0           @ side skirt 6

@ The rims.
	packed	0154, 40, 40, 1            @ rim 1
	packed	0155, 40, 40, 1            @ rim 2
	packed	0156, 40, 40, 1            @ rim 3
	packed	0157, 40, 40, 1            @ rim 4
	packed	0158, 40, 40, 1            @ rim 5
	packed	0159, 40, 40, 1            @ rim 6
	packed	0160, 40, 40, 1            @ rim 7
	packed	0161, 40, 40, 1            @ rim 8
	packed	0162, 40, 40, 1            @ rim 9
	packed	0163, 40, 40, 1            @ rim 10
	packed	0164, 40, 40, 1            @ rim 11
	packed	0165, 40, 40, 1            @ rim 12
	packed	0166, 40, 40, 1            @ rim 13
	packed	0167, 40, 40, 1            @ rim 14
	packed	0168, 40, 40, 1            @ rim 15
	packed	0169, 40, 40, 1            @ rim 16
	packed	0170, 40, 40, 1            @ rim 17
	packed	0171, 40, 40, 1            @ rim 18
	packed	0172, 40, 40, 1            @ rim 19

@ The vinyls.
	plain	0173, 66, 59, 14            @ vinyl 1
	packed	0174, 208, 48, 14          @ vinyl 1
	packed	0175, 20, 58, 14           @ vinyl 1
	packed	0176, 68, 65, 14           @ vinyl 2
	packed	0177, 170, 40, 14          @ vinyl 2
	packed	0178, 13, 56, 14           @ vinyl 2
	plain	0179, 38, 30, 14            @ vinyl 3
	plain	0180, 92, 26, 14            @ vinyl 3
	packed	0181, 13, 41, 14           @ vinyl 3
	packed	0182, 42, 61, 15           @ vinyl 4
	packed	0183, 208, 43, 15          @ vinyl 4
	packed	0184, 14, 52, 15           @ vinyl 4
	packed	0185, 46, 55, 14           @ vinyl 5
	packed	0186, 206, 39, 14          @ vinyl 5
	packed	0187, 213, 31, 15          @ vinyl 6
	packed	0188, 129, 40, 15          @ vinyl 7
	packed	0189, 144, 41, 14          @ vinyl 8
	packed	0190, 78, 59, 15           @ vinyl 9
	packed	0191, 180, 27, 15          @ vinyl 9
	packed	0192, 54, 61, 14           @ vinyl 10
	packed	0193, 164, 45, 14          @ vinyl 10
	packed	0194, 157, 32, 14          @ vinyl 11
	packed	0195, 109, 40, 14          @ vinyl 12
	packed	0196, 61, 69, 14           @ vinyl 12
	packed	0197, 183, 38, 14          @ vinyl 13
	packed	0198, 204, 38, 14          @ vinyl 14
	packed	0199, 217, 37, 15          @ vinyl 15
	packed	0200, 155, 41, 15          @ vinyl 15
	packed	0201, 160, 39, 14          @ vinyl 16

@ The cars: each one's atlas, and what stands for it when it is far.
	packed	0202, 256, 200, 0          @ car 10, Subaru Impreza WRX STi
	packed	0203, 16, 16, 0            @ the same, far
	packed	0204, 256, 200, 0          @ car 11, Lexus IS300
	packed	0205, 16, 16, 0            @ the same, far
	packed	0206, 256, 200, 0          @ car 12, Mitsubishi Eclipse GSX
	packed	0207, 16, 16, 0            @ the same, far
	packed	0208, 256, 200, 0          @ car 13, Toyota Supra
	packed	0209, 16, 16, 0            @ the same, far

@ Car 8, Toyota Supra: its parts.
	packed	0210, 83, 31, 0            @ front bumper 1, its face
	packed	0211, 32, 44, 0            @ front bumper 1, its side
	packed	0212, 85, 53, 0            @ rear bumper 1, its face
	packed	0213, 38, 48, 0            @ rear bumper 1, its side
	packed	0214, 148, 44, 0           @ side skirt 1
	packed	0215, 83, 31, 0            @ front bumper 2, its face
	packed	0216, 32, 44, 0            @ front bumper 2, its side
	packed	0217, 85, 53, 0            @ rear bumper 2, its face
	packed	0218, 38, 48, 0            @ rear bumper 2, its side
	packed	0219, 148, 44, 0           @ side skirt 2
	packed	0220, 83, 31, 0            @ front bumper 3, its face
	packed	0221, 32, 44, 0            @ front bumper 3, its side
	packed	0222, 85, 53, 0            @ rear bumper 3, its face
	packed	0223, 38, 48, 0            @ rear bumper 3, its side
	packed	0224, 148, 44, 0           @ side skirt 3
	packed	0225, 83, 31, 0            @ front bumper 4, its face
	packed	0226, 32, 44, 0            @ front bumper 4, its side
	packed	0227, 85, 53, 0            @ rear bumper 4, its face
	packed	0228, 38, 48, 0            @ rear bumper 4, its side
	packed	0229, 148, 44, 0           @ side skirt 4
	packed	0230, 83, 31, 0            @ front bumper 5, its face
	packed	0231, 32, 44, 0            @ front bumper 5, its side
	packed	0232, 85, 53, 0            @ rear bumper 5, its face
	packed	0233, 38, 48, 0            @ rear bumper 5, its side
	packed	0234, 148, 44, 0           @ side skirt 5
	packed	0235, 83, 31, 0            @ front bumper 6, its face
	packed	0236, 32, 44, 0            @ front bumper 6, its side
	packed	0237, 85, 53, 0            @ rear bumper 6, its face
	packed	0238, 38, 48, 0            @ rear bumper 6, its side
	packed	0239, 148, 44, 0           @ side skirt 6

@ Car 5, Nissan 350Z: its parts.
	packed	0240, 92, 47, 0            @ front bumper 1, its face
	packed	0241, 33, 43, 0            @ front bumper 1, its side
	packed	0242, 81, 54, 0            @ rear bumper 1, its face
	packed	0243, 34, 52, 0            @ rear bumper 1, its side
	packed	0244, 141, 43, 0           @ side skirt 1
	packed	0245, 92, 47, 0            @ front bumper 2, its face
	packed	0246, 33, 43, 0            @ front bumper 2, its side
	packed	0247, 81, 54, 0            @ rear bumper 2, its face
	packed	0248, 34, 52, 0            @ rear bumper 2, its side
	packed	0249, 141, 43, 0           @ side skirt 2
	packed	0250, 92, 47, 0            @ front bumper 3, its face
	packed	0251, 33, 43, 0            @ front bumper 3, its side
	packed	0252, 81, 54, 0            @ rear bumper 3, its face
	packed	0253, 34, 52, 0            @ rear bumper 3, its side
	packed	0254, 141, 43, 0           @ side skirt 3
	packed	0255, 92, 47, 0            @ front bumper 4, its face
	packed	0256, 33, 43, 0            @ front bumper 4, its side
	packed	0257, 81, 54, 0            @ rear bumper 4, its face
	packed	0258, 34, 52, 0            @ rear bumper 4, its side
	packed	0259, 141, 43, 0           @ side skirt 4
	packed	0260, 92, 47, 0            @ front bumper 5, its face
	packed	0261, 33, 43, 0            @ front bumper 5, its side
	packed	0262, 81, 54, 0            @ rear bumper 5, its face
	packed	0263, 34, 52, 0            @ rear bumper 5, its side
	packed	0264, 141, 43, 0           @ side skirt 5
	packed	0265, 92, 47, 0            @ front bumper 6, its face
	packed	0266, 33, 43, 0            @ front bumper 6, its side
	packed	0267, 81, 54, 0            @ rear bumper 6, its face
	packed	0268, 34, 52, 0            @ rear bumper 6, its side
	packed	0269, 141, 43, 0           @ side skirt 6
	packed	0270, 92, 47, 0            @ front bumper 7, its face
	packed	0271, 33, 43, 0            @ front bumper 7, its side
	packed	0272, 81, 54, 0            @ rear bumper 7, its face
	packed	0273, 34, 52, 0            @ rear bumper 7, its side
	packed	0274, 92, 47, 0            @ front bumper 8, its face
	packed	0275, 33, 43, 0            @ front bumper 8, its side
	packed	0276, 81, 54, 0            @ rear bumper 8, its face
	packed	0277, 34, 52, 0            @ rear bumper 8, its side
	packed	0278, 92, 47, 0            @ front bumper 9, its face
	packed	0279, 33, 43, 0            @ front bumper 9, its side
	packed	0280, 81, 54, 0            @ rear bumper 9, its face
	packed	0281, 34, 52, 0            @ rear bumper 9, its side
	packed	0282, 92, 47, 0            @ front bumper 10, its face
	packed	0283, 33, 43, 0            @ front bumper 10, its side
	packed	0284, 81, 54, 0            @ rear bumper 10, its face
	packed	0285, 34, 52, 0            @ rear bumper 10, its side
	packed	0286, 92, 47, 0            @ front bumper 11, its face
	packed	0287, 33, 43, 0            @ front bumper 11, its side
	packed	0288, 81, 54, 0            @ rear bumper 11, its face
	packed	0289, 34, 52, 0            @ rear bumper 11, its side
	packed	0290, 92, 47, 0            @ front bumper 12, its face
	packed	0291, 33, 43, 0            @ front bumper 12, its side
	packed	0292, 81, 54, 0            @ rear bumper 12, its face
	packed	0293, 34, 52, 0            @ rear bumper 12, its side

@ Car 14, Volkswagen Golf GTI: its parts.
	packed	0294, 49, 45, 0            @ front bumper 1, its face
	packed	0295, 33, 46, 0            @ front bumper 1, its side
	packed	0296, 84, 55, 0            @ rear bumper 1, its face
	packed	0297, 25, 54, 0            @ rear bumper 1, its side
	packed	0298, 125, 44, 0           @ side skirt 1
	packed	0299, 49, 45, 0            @ front bumper 2, its face
	packed	0300, 33, 46, 0            @ front bumper 2, its side
	packed	0301, 84, 55, 0            @ rear bumper 2, its face
	packed	0302, 25, 54, 0            @ rear bumper 2, its side
	packed	0303, 125, 44, 0           @ side skirt 2
	packed	0304, 49, 45, 0            @ front bumper 3, its face
	packed	0305, 33, 46, 0            @ front bumper 3, its side
	packed	0306, 84, 55, 0            @ rear bumper 3, its face
	packed	0307, 25, 54, 0            @ rear bumper 3, its side
	packed	0308, 125, 44, 0           @ side skirt 3
	packed	0309, 49, 45, 0            @ front bumper 4, its face
	packed	0310, 33, 46, 0            @ front bumper 4, its side
	packed	0311, 84, 55, 0            @ rear bumper 4, its face
	packed	0312, 25, 54, 0            @ rear bumper 4, its side
	packed	0313, 125, 44, 0           @ side skirt 4
	packed	0314, 49, 45, 0            @ front bumper 5, its face
	packed	0315, 33, 46, 0            @ front bumper 5, its side
	packed	0316, 84, 55, 0            @ rear bumper 5, its face
	packed	0317, 25, 54, 0            @ rear bumper 5, its side
	packed	0318, 125, 44, 0           @ side skirt 5
	packed	0319, 49, 45, 0            @ front bumper 6, its face
	packed	0320, 33, 46, 0            @ front bumper 6, its side
	packed	0321, 84, 55, 0            @ rear bumper 6, its face
	packed	0322, 25, 54, 0            @ rear bumper 6, its side
	packed	0323, 125, 44, 0           @ side skirt 6
	packed	0324, 49, 45, 0            @ front bumper 7, its face
	packed	0325, 33, 46, 0            @ front bumper 7, its side
	packed	0326, 84, 55, 0            @ rear bumper 7, its face
	packed	0327, 25, 54, 0            @ rear bumper 7, its side
	packed	0328, 49, 45, 0            @ front bumper 8, its face
	packed	0329, 33, 46, 0            @ front bumper 8, its side
	packed	0330, 84, 55, 0            @ rear bumper 8, its face
	packed	0331, 25, 54, 0            @ rear bumper 8, its side
	packed	0332, 49, 45, 0            @ front bumper 9, its face
	packed	0333, 33, 46, 0            @ front bumper 9, its side
	packed	0334, 84, 55, 0            @ rear bumper 9, its face
	packed	0335, 25, 54, 0            @ rear bumper 9, its side
	packed	0336, 49, 45, 0            @ front bumper 10, its face
	packed	0337, 33, 46, 0            @ front bumper 10, its side
	packed	0338, 84, 55, 0            @ rear bumper 10, its face
	packed	0339, 25, 54, 0            @ rear bumper 10, its side
	packed	0340, 49, 45, 0            @ front bumper 11, its face
	packed	0341, 33, 46, 0            @ front bumper 11, its side
	packed	0342, 84, 55, 0            @ rear bumper 11, its face
	packed	0343, 25, 54, 0            @ rear bumper 11, its side
	packed	0344, 49, 45, 0            @ front bumper 12, its face
	packed	0345, 33, 46, 0            @ front bumper 12, its side
	packed	0346, 84, 55, 0            @ rear bumper 12, its face
	packed	0347, 25, 54, 0            @ rear bumper 12, its side
	plain	0348, 2, 2, 15              @ not drawn
	plain	0349, 2, 2, 15              @ not drawn
	plain	0350, 2, 2, 15              @ not drawn
	plain	0351, 2, 2, 0               @ not drawn
	plain	0352, 2, 2, 0               @ not drawn
	plain	0353, 2, 2, 0               @ not drawn

@ Car 10, Subaru Impreza WRX STi: its parts.
	packed	0354, 44, 42, 0            @ front bumper 1, its face
	packed	0355, 31, 41, 0            @ front bumper 1, its side
	packed	0356, 83, 54, 0            @ rear bumper 1, its face
	packed	0357, 38, 53, 0            @ rear bumper 1, its side
	packed	0358, 130, 42, 0           @ side skirt 1
	packed	0359, 44, 42, 0            @ front bumper 2, its face
	packed	0360, 31, 41, 0            @ front bumper 2, its side
	packed	0361, 83, 54, 0            @ rear bumper 2, its face
	packed	0362, 38, 53, 0            @ rear bumper 2, its side
	packed	0363, 130, 42, 0           @ side skirt 2
	packed	0364, 44, 42, 0            @ front bumper 3, its face
	packed	0365, 31, 41, 0            @ front bumper 3, its side
	packed	0366, 83, 54, 0            @ rear bumper 3, its face
	packed	0367, 38, 53, 0            @ rear bumper 3, its side
	packed	0368, 130, 42, 0           @ side skirt 3
	packed	0369, 44, 42, 0            @ front bumper 4, its face
	packed	0370, 31, 41, 0            @ front bumper 4, its side
	packed	0371, 83, 54, 0            @ rear bumper 4, its face
	packed	0372, 38, 53, 0            @ rear bumper 4, its side
	packed	0373, 130, 42, 0           @ side skirt 4
	packed	0374, 44, 42, 0            @ front bumper 5, its face
	packed	0375, 31, 41, 0            @ front bumper 5, its side
	packed	0376, 83, 54, 0            @ rear bumper 5, its face
	packed	0377, 38, 53, 0            @ rear bumper 5, its side
	packed	0378, 130, 42, 0           @ side skirt 5
	packed	0379, 44, 42, 0            @ front bumper 6, its face
	packed	0380, 31, 41, 0            @ front bumper 6, its side
	packed	0381, 83, 54, 0            @ rear bumper 6, its face
	packed	0382, 38, 53, 0            @ rear bumper 6, its side
	packed	0383, 130, 42, 0           @ side skirt 6
	packed	0384, 44, 42, 0            @ front bumper 7, its face
	packed	0385, 31, 41, 0            @ front bumper 7, its side
	packed	0386, 83, 54, 0            @ rear bumper 7, its face
	packed	0387, 38, 53, 0            @ rear bumper 7, its side
	packed	0388, 44, 42, 0            @ front bumper 8, its face
	packed	0389, 31, 41, 0            @ front bumper 8, its side
	packed	0390, 83, 54, 0            @ rear bumper 8, its face
	packed	0391, 38, 53, 0            @ rear bumper 8, its side
	packed	0392, 44, 42, 0            @ front bumper 9, its face
	packed	0393, 31, 41, 0            @ front bumper 9, its side
	packed	0394, 83, 54, 0            @ rear bumper 9, its face
	packed	0395, 38, 53, 0            @ rear bumper 9, its side
	packed	0396, 44, 42, 0            @ front bumper 10, its face
	packed	0397, 31, 41, 0            @ front bumper 10, its side
	packed	0398, 83, 54, 0            @ rear bumper 10, its face
	packed	0399, 38, 53, 0            @ rear bumper 10, its side
	packed	0400, 44, 42, 0            @ front bumper 11, its face
	packed	0401, 31, 41, 0            @ front bumper 11, its side
	packed	0402, 83, 54, 0            @ rear bumper 11, its face
	packed	0403, 38, 53, 0            @ rear bumper 11, its side
	packed	0404, 44, 42, 0            @ front bumper 12, its face
	packed	0405, 31, 41, 0            @ front bumper 12, its side
	packed	0406, 83, 54, 0            @ rear bumper 12, its face
	packed	0407, 38, 53, 0            @ rear bumper 12, its side

@ Car 6, Nissan 240SX: its parts.
	packed	0408, 79, 35, 0            @ front bumper 1, its face
	packed	0409, 43, 44, 0            @ front bumper 1, its side
	packed	0410, 90, 57, 0            @ rear bumper 1, its face
	packed	0411, 45, 54, 1            @ rear bumper 1, its side
	packed	0412, 127, 44, 0           @ side skirt 1
	packed	0413, 79, 35, 0            @ front bumper 2, its face
	packed	0414, 43, 44, 0            @ front bumper 2, its side
	packed	0415, 90, 57, 0            @ rear bumper 2, its face
	packed	0416, 45, 54, 1            @ rear bumper 2, its side
	packed	0417, 127, 44, 0           @ side skirt 2
	packed	0418, 79, 35, 0            @ front bumper 3, its face
	packed	0419, 43, 44, 0            @ front bumper 3, its side
	packed	0420, 90, 57, 0            @ rear bumper 3, its face
	packed	0421, 45, 54, 1            @ rear bumper 3, its side
	packed	0422, 127, 44, 0           @ side skirt 3
	packed	0423, 79, 35, 0            @ front bumper 4, its face
	packed	0424, 43, 44, 0            @ front bumper 4, its side
	packed	0425, 90, 57, 0            @ rear bumper 4, its face
	packed	0426, 45, 54, 1            @ rear bumper 4, its side
	packed	0427, 127, 44, 0           @ side skirt 4
	packed	0428, 79, 35, 0            @ front bumper 5, its face
	packed	0429, 43, 44, 0            @ front bumper 5, its side
	packed	0430, 90, 57, 0            @ rear bumper 5, its face
	packed	0431, 45, 54, 1            @ rear bumper 5, its side
	packed	0432, 127, 44, 0           @ side skirt 5
	packed	0433, 79, 35, 0            @ front bumper 6, its face
	packed	0434, 43, 44, 0            @ front bumper 6, its side
	packed	0435, 90, 57, 0            @ rear bumper 6, its face
	packed	0436, 45, 54, 1            @ rear bumper 6, its side
	packed	0437, 127, 44, 0           @ side skirt 6
	packed	0438, 79, 35, 0            @ front bumper 7, its face
	packed	0439, 43, 44, 0            @ front bumper 7, its side
	packed	0440, 90, 57, 0            @ rear bumper 7, its face
	packed	0441, 45, 54, 1            @ rear bumper 7, its side
	packed	0442, 79, 35, 0            @ front bumper 8, its face
	packed	0443, 43, 44, 0            @ front bumper 8, its side
	packed	0444, 90, 57, 0            @ rear bumper 8, its face
	packed	0445, 45, 54, 1            @ rear bumper 8, its side
	packed	0446, 79, 35, 0            @ front bumper 9, its face
	packed	0447, 43, 44, 0            @ front bumper 9, its side
	packed	0448, 90, 57, 0            @ rear bumper 9, its face
	packed	0449, 45, 54, 1            @ rear bumper 9, its side
	packed	0450, 79, 35, 0            @ front bumper 10, its face
	packed	0451, 43, 44, 0            @ front bumper 10, its side
	packed	0452, 90, 57, 0            @ rear bumper 10, its face
	packed	0453, 45, 54, 1            @ rear bumper 10, its side
	packed	0454, 79, 35, 0            @ front bumper 11, its face
	packed	0455, 43, 44, 0            @ front bumper 11, its side
	packed	0456, 90, 57, 0            @ rear bumper 11, its face
	packed	0457, 45, 54, 1            @ rear bumper 11, its side
	packed	0458, 79, 35, 0            @ front bumper 12, its face
	packed	0459, 43, 44, 0            @ front bumper 12, its side
	packed	0460, 90, 57, 0            @ rear bumper 12, its face
	packed	0461, 45, 54, 1            @ rear bumper 12, its side

@ Car 7, Nissan 350Z: its parts.
	plain	0462, 2, 2, 0               @ not drawn
	plain	0463, 2, 2, 0               @ not drawn
	plain	0464, 2, 2, 0               @ not drawn
	plain	0465, 2, 2, 0               @ not drawn
	packed	0466, 80, 24, 15           @ the livery of car 7
	plain	0467, 2, 2, 0               @ not drawn
	plain	0468, 2, 2, 0               @ not drawn
	plain	0469, 2, 2, 1               @ not drawn
	plain	0470, 2, 2, 0               @ not drawn
	plain	0471, 2, 2, 0               @ not drawn
	plain	0472, 2, 2, 0               @ not drawn
	plain	0473, 2, 2, 0               @ not drawn
	plain	0474, 2, 2, 0               @ not drawn
	plain	0475, 2, 2, 0               @ not drawn
	plain	0476, 2, 2, 0               @ not drawn
	plain	0477, 2, 2, 0               @ not drawn
	plain	0478, 2, 2, 0               @ not drawn
	plain	0479, 2, 2, 0               @ not drawn
	plain	0480, 2, 2, 0               @ not drawn
	plain	0481, 2, 2, 0               @ not drawn
	plain	0482, 2, 2, 0               @ not drawn
	plain	0483, 2, 2, 0               @ not drawn
	plain	0484, 2, 2, 0               @ not drawn
	plain	0485, 2, 2, 0               @ not drawn
	plain	0486, 2, 2, 0               @ not drawn
	plain	0487, 2, 2, 1               @ not drawn
	plain	0488, 2, 2, 0               @ not drawn
	plain	0489, 2, 2, 1               @ not drawn
	plain	0490, 2, 2, 0               @ not drawn
	plain	0491, 2, 2, 0               @ not drawn
	plain	0492, 2, 2, 0               @ not drawn
	plain	0493, 2, 2, 0               @ not drawn
	plain	0494, 2, 2, 0               @ not drawn
	plain	0495, 2, 2, 0               @ not drawn
	plain	0496, 2, 2, 0               @ not drawn
	plain	0497, 2, 2, 0               @ not drawn
	plain	0498, 2, 2, 0               @ not drawn
	plain	0499, 2, 2, 0               @ not drawn
	plain	0500, 2, 2, 1               @ not drawn
	plain	0501, 2, 2, 0               @ not drawn
	plain	0502, 2, 2, 0               @ not drawn
	plain	0503, 2, 2, 0               @ not drawn
	plain	0504, 2, 2, 1               @ not drawn
	plain	0505, 2, 2, 0               @ not drawn
	plain	0506, 2, 2, 0               @ not drawn
	plain	0507, 2, 2, 0               @ not drawn
	plain	0508, 2, 2, 0               @ not drawn
	plain	0509, 2, 2, 0               @ not drawn
	plain	0510, 2, 2, 1               @ not drawn
	plain	0511, 2, 2, 0               @ not drawn
	plain	0512, 2, 2, 0               @ not drawn
	plain	0513, 2, 2, 0               @ not drawn
	plain	0514, 2, 2, 0               @ not drawn
	plain	0515, 2, 2, 0               @ not drawn

@ Car 12, Mitsubishi Eclipse GSX: its parts.
	packed	0516, 76, 36, 0            @ front bumper 1, its face
	packed	0517, 35, 40, 0            @ front bumper 1, its side
	packed	0518, 71, 52, 0            @ rear bumper 1, its face
	packed	0519, 30, 49, 0            @ rear bumper 1, its side
	packed	0520, 125, 38, 0           @ side skirt 1
	packed	0521, 76, 36, 0            @ front bumper 2, its face
	packed	0522, 35, 40, 0            @ front bumper 2, its side
	packed	0523, 71, 52, 0            @ rear bumper 2, its face
	packed	0524, 30, 49, 0            @ rear bumper 2, its side
	packed	0525, 125, 38, 0           @ side skirt 2
	packed	0526, 76, 36, 0            @ front bumper 3, its face
	packed	0527, 35, 40, 0            @ front bumper 3, its side
	packed	0528, 71, 52, 0            @ rear bumper 3, its face
	packed	0529, 30, 49, 0            @ rear bumper 3, its side
	packed	0530, 125, 38, 0           @ side skirt 3
	packed	0531, 76, 36, 0            @ front bumper 4, its face
	packed	0532, 35, 40, 0            @ front bumper 4, its side
	packed	0533, 71, 52, 0            @ rear bumper 4, its face
	packed	0534, 30, 49, 0            @ rear bumper 4, its side
	packed	0535, 125, 38, 0           @ side skirt 4
	packed	0536, 76, 36, 0            @ front bumper 5, its face
	packed	0537, 35, 40, 0            @ front bumper 5, its side
	packed	0538, 71, 52, 0            @ rear bumper 5, its face
	packed	0539, 30, 49, 0            @ rear bumper 5, its side
	packed	0540, 125, 38, 0           @ side skirt 5
	packed	0541, 76, 36, 0            @ front bumper 6, its face
	packed	0542, 35, 40, 0            @ front bumper 6, its side
	packed	0543, 71, 52, 0            @ rear bumper 6, its face
	packed	0544, 30, 49, 0            @ rear bumper 6, its side
	packed	0545, 125, 38, 0           @ side skirt 6
	packed	0546, 76, 36, 0            @ front bumper 7, its face
	packed	0547, 35, 40, 0            @ front bumper 7, its side
	packed	0548, 71, 52, 0            @ rear bumper 7, its face
	packed	0549, 30, 49, 0            @ rear bumper 7, its side
	packed	0550, 76, 36, 0            @ front bumper 8, its face
	packed	0551, 35, 40, 0            @ front bumper 8, its side
	packed	0552, 71, 52, 0            @ rear bumper 8, its face
	packed	0553, 30, 49, 0            @ rear bumper 8, its side
	packed	0554, 76, 36, 0            @ front bumper 9, its face
	packed	0555, 35, 40, 0            @ front bumper 9, its side
	packed	0556, 71, 52, 0            @ rear bumper 9, its face
	packed	0557, 30, 49, 0            @ rear bumper 9, its side
	packed	0558, 76, 36, 0            @ front bumper 10, its face
	packed	0559, 35, 40, 0            @ front bumper 10, its side
	packed	0560, 71, 52, 0            @ rear bumper 10, its face
	packed	0561, 30, 49, 0            @ rear bumper 10, its side
	packed	0562, 76, 36, 0            @ front bumper 11, its face
	packed	0563, 35, 40, 0            @ front bumper 11, its side
	packed	0564, 71, 52, 0            @ rear bumper 11, its face
	packed	0565, 30, 49, 0            @ rear bumper 11, its side
	packed	0566, 76, 36, 0            @ front bumper 12, its face
	packed	0567, 35, 40, 0            @ front bumper 12, its side
	packed	0568, 71, 52, 0            @ rear bumper 12, its face
	packed	0569, 30, 49, 0            @ rear bumper 12, its side

@ Car 15, Audi TT: its parts.
	packed	0570, 90, 44, 0            @ front bumper 1, its face
	packed	0571, 41, 49, 0            @ front bumper 1, its side
	packed	0572, 88, 57, 0            @ rear bumper 1, its face
	packed	0573, 35, 47, 0            @ rear bumper 1, its side
	packed	0574, 127, 42, 0           @ side skirt 1
	packed	0575, 90, 44, 0            @ front bumper 2, its face
	packed	0576, 41, 49, 0            @ front bumper 2, its side
	packed	0577, 88, 57, 0            @ rear bumper 2, its face
	packed	0578, 35, 47, 0            @ rear bumper 2, its side
	packed	0579, 127, 42, 0           @ side skirt 2
	packed	0580, 90, 44, 0            @ front bumper 3, its face
	packed	0581, 41, 49, 0            @ front bumper 3, its side
	packed	0582, 88, 57, 0            @ rear bumper 3, its face
	packed	0583, 35, 47, 0            @ rear bumper 3, its side
	packed	0584, 127, 42, 0           @ side skirt 3
	packed	0585, 90, 44, 0            @ front bumper 4, its face
	packed	0586, 41, 49, 0            @ front bumper 4, its side
	packed	0587, 88, 57, 0            @ rear bumper 4, its face
	packed	0588, 35, 47, 0            @ rear bumper 4, its side
	packed	0589, 127, 42, 0           @ side skirt 4
	packed	0590, 90, 44, 0            @ front bumper 5, its face
	packed	0591, 41, 49, 0            @ front bumper 5, its side
	packed	0592, 88, 57, 0            @ rear bumper 5, its face
	packed	0593, 35, 47, 0            @ rear bumper 5, its side
	packed	0594, 127, 42, 0           @ side skirt 5
	packed	0595, 90, 44, 0            @ front bumper 6, its face
	packed	0596, 41, 49, 0            @ front bumper 6, its side
	packed	0597, 88, 57, 0            @ rear bumper 6, its face
	packed	0598, 35, 47, 0            @ rear bumper 6, its side
	packed	0599, 127, 42, 0           @ side skirt 6
	packed	0600, 90, 44, 0            @ front bumper 7, its face
	packed	0601, 41, 49, 0            @ front bumper 7, its side
	packed	0602, 88, 57, 0            @ rear bumper 7, its face
	packed	0603, 35, 47, 0            @ rear bumper 7, its side
	packed	0604, 90, 44, 0            @ front bumper 8, its face
	packed	0605, 41, 49, 0            @ front bumper 8, its side
	packed	0606, 88, 57, 0            @ rear bumper 8, its face
	packed	0607, 35, 47, 0            @ rear bumper 8, its side
	packed	0608, 90, 44, 0            @ front bumper 9, its face
	packed	0609, 41, 49, 0            @ front bumper 9, its side
	packed	0610, 88, 57, 0            @ rear bumper 9, its face
	packed	0611, 35, 47, 0            @ rear bumper 9, its side
	packed	0612, 90, 44, 0            @ front bumper 10, its face
	packed	0613, 41, 49, 0            @ front bumper 10, its side
	packed	0614, 88, 57, 0            @ rear bumper 10, its face
	packed	0615, 35, 47, 0            @ rear bumper 10, its side
	packed	0616, 90, 44, 0            @ front bumper 11, its face
	packed	0617, 41, 49, 0            @ front bumper 11, its side
	packed	0618, 88, 57, 0            @ rear bumper 11, its face
	packed	0619, 35, 47, 0            @ rear bumper 11, its side
	packed	0620, 90, 44, 0            @ front bumper 12, its face
	packed	0621, 41, 49, 0            @ front bumper 12, its side
	packed	0622, 88, 57, 0            @ rear bumper 12, its face
	packed	0623, 35, 47, 0            @ rear bumper 12, its side
	plain	0624, 2, 2, 0               @ not drawn
	plain	0625, 2, 2, 0               @ not drawn
	plain	0626, 2, 2, 0               @ not drawn
	plain	0627, 2, 2, 0               @ not drawn
	plain	0628, 2, 2, 0               @ not drawn
	plain	0629, 2, 2, 0               @ not drawn

@ Car 16, Mitsubishi Lancer EVO VIII: its parts.
	packed	0630, 50, 53, 0            @ front bumper 1, its face
	packed	0631, 29, 43, 0            @ front bumper 1, its side
	packed	0632, 94, 56, 0            @ rear bumper 1, its face
	packed	0633, 40, 56, 0            @ rear bumper 1, its side
	packed	0634, 135, 40, 0           @ side skirt 1
	packed	0635, 50, 53, 0            @ front bumper 2, its face
	packed	0636, 29, 43, 0            @ front bumper 2, its side
	packed	0637, 94, 56, 0            @ rear bumper 2, its face
	packed	0638, 40, 56, 0            @ rear bumper 2, its side
	packed	0639, 135, 40, 0           @ side skirt 2
	packed	0640, 50, 53, 0            @ front bumper 3, its face
	packed	0641, 29, 43, 0            @ front bumper 3, its side
	packed	0642, 94, 56, 0            @ rear bumper 3, its face
	packed	0643, 40, 56, 0            @ rear bumper 3, its side
	packed	0644, 135, 40, 0           @ side skirt 3
	packed	0645, 50, 53, 0            @ front bumper 4, its face
	packed	0646, 29, 43, 0            @ front bumper 4, its side
	packed	0647, 94, 56, 0            @ rear bumper 4, its face
	packed	0648, 40, 56, 0            @ rear bumper 4, its side
	packed	0649, 135, 40, 0           @ side skirt 4
	packed	0650, 50, 53, 0            @ front bumper 5, its face
	packed	0651, 29, 43, 0            @ front bumper 5, its side
	packed	0652, 94, 56, 0            @ rear bumper 5, its face
	packed	0653, 40, 56, 0            @ rear bumper 5, its side
	packed	0654, 135, 40, 0           @ side skirt 5
	packed	0655, 50, 53, 0            @ front bumper 6, its face
	packed	0656, 29, 43, 0            @ front bumper 6, its side
	packed	0657, 94, 56, 0            @ rear bumper 6, its face
	packed	0658, 40, 56, 0            @ rear bumper 6, its side
	packed	0659, 135, 40, 0           @ side skirt 6
	packed	0660, 50, 53, 0            @ front bumper 7, its face
	packed	0661, 29, 43, 0            @ front bumper 7, its side
	packed	0662, 94, 56, 0            @ rear bumper 7, its face
	packed	0663, 40, 56, 0            @ rear bumper 7, its side
	packed	0664, 50, 53, 0            @ front bumper 8, its face
	packed	0665, 29, 43, 0            @ front bumper 8, its side
	packed	0666, 94, 56, 0            @ rear bumper 8, its face
	packed	0667, 40, 56, 0            @ rear bumper 8, its side
	packed	0668, 50, 53, 0            @ front bumper 9, its face
	packed	0669, 29, 43, 0            @ front bumper 9, its side
	packed	0670, 94, 56, 0            @ rear bumper 9, its face
	packed	0671, 40, 56, 0            @ rear bumper 9, its side
	packed	0672, 50, 53, 0            @ front bumper 10, its face
	packed	0673, 29, 43, 0            @ front bumper 10, its side
	packed	0674, 94, 56, 0            @ rear bumper 10, its face
	packed	0675, 40, 56, 0            @ rear bumper 10, its side
	packed	0676, 50, 53, 0            @ front bumper 11, its face
	packed	0677, 29, 43, 0            @ front bumper 11, its side
	packed	0678, 94, 56, 0            @ rear bumper 11, its face
	packed	0679, 40, 56, 0            @ rear bumper 11, its side
	packed	0680, 50, 53, 0            @ front bumper 12, its face
	packed	0681, 29, 43, 0            @ front bumper 12, its side
	packed	0682, 94, 56, 0            @ rear bumper 12, its face
	packed	0683, 40, 56, 0            @ rear bumper 12, its side
	plain	0684, 2, 2, 0               @ not drawn
	plain	0685, 2, 2, 0               @ not drawn
	plain	0686, 2, 2, 0               @ not drawn
	plain	0687, 2, 2, 0               @ not drawn
	plain	0688, 2, 2, 0               @ not drawn
	plain	0689, 2, 2, 0               @ not drawn

@ Car 11, Lexus IS300: its parts.
	packed	0690, 79, 47, 0            @ front bumper 1, its face
	packed	0691, 29, 41, 0            @ front bumper 1, its side
	packed	0692, 83, 57, 0            @ rear bumper 1, its face
	packed	0693, 45, 57, 0            @ rear bumper 1, its side
	packed	0694, 145, 42, 0           @ side skirt 1
	packed	0695, 79, 47, 0            @ front bumper 2, its face
	packed	0696, 29, 41, 0            @ front bumper 2, its side
	packed	0697, 83, 57, 0            @ rear bumper 2, its face
	packed	0698, 45, 57, 0            @ rear bumper 2, its side
	packed	0699, 145, 42, 0           @ side skirt 2
	packed	0700, 79, 47, 0            @ front bumper 3, its face
	packed	0701, 29, 41, 0            @ front bumper 3, its side
	packed	0702, 83, 57, 0            @ rear bumper 3, its face
	packed	0703, 45, 57, 0            @ rear bumper 3, its side
	packed	0704, 145, 42, 0           @ side skirt 3
	packed	0705, 79, 47, 0            @ front bumper 4, its face
	packed	0706, 29, 41, 0            @ front bumper 4, its side
	packed	0707, 83, 57, 0            @ rear bumper 4, its face
	packed	0708, 45, 57, 0            @ rear bumper 4, its side
	packed	0709, 145, 42, 0           @ side skirt 4
	packed	0710, 79, 47, 0            @ front bumper 5, its face
	packed	0711, 29, 41, 0            @ front bumper 5, its side
	packed	0712, 83, 57, 0            @ rear bumper 5, its face
	packed	0713, 45, 57, 0            @ rear bumper 5, its side
	packed	0714, 145, 42, 0           @ side skirt 5
	packed	0715, 79, 47, 0            @ front bumper 6, its face
	packed	0716, 29, 41, 0            @ front bumper 6, its side
	packed	0717, 83, 57, 0            @ rear bumper 6, its face
	packed	0718, 45, 57, 0            @ rear bumper 6, its side
	packed	0719, 145, 42, 0           @ side skirt 6
	packed	0720, 79, 47, 0            @ front bumper 7, its face
	packed	0721, 29, 41, 0            @ front bumper 7, its side
	packed	0722, 83, 57, 0            @ rear bumper 7, its face
	packed	0723, 45, 57, 0            @ rear bumper 7, its side
	packed	0724, 79, 47, 0            @ front bumper 8, its face
	packed	0725, 29, 41, 0            @ front bumper 8, its side
	packed	0726, 83, 57, 0            @ rear bumper 8, its face
	packed	0727, 45, 57, 0            @ rear bumper 8, its side
	packed	0728, 79, 47, 0            @ front bumper 9, its face
	packed	0729, 29, 41, 0            @ front bumper 9, its side
	packed	0730, 83, 57, 0            @ rear bumper 9, its face
	packed	0731, 45, 57, 0            @ rear bumper 9, its side
	packed	0732, 79, 47, 0            @ front bumper 10, its face
	packed	0733, 29, 41, 0            @ front bumper 10, its side
	packed	0734, 83, 57, 0            @ rear bumper 10, its face
	packed	0735, 45, 57, 0            @ rear bumper 10, its side
	packed	0736, 79, 47, 0            @ front bumper 11, its face
	packed	0737, 29, 41, 0            @ front bumper 11, its side
	packed	0738, 83, 57, 0            @ rear bumper 11, its face
	packed	0739, 45, 57, 0            @ rear bumper 11, its side
	packed	0740, 79, 47, 0            @ front bumper 12, its face
	packed	0741, 29, 41, 0            @ front bumper 12, its side
	packed	0742, 83, 57, 0            @ rear bumper 12, its face
	packed	0743, 45, 57, 0            @ rear bumper 12, its side

@ The traffic.
	plain	0744, 128, 128, 12          @ mesh 29
	plain	0745, 128, 128, 10          @ mesh 30
	plain	0746, 128, 128, 10          @ mesh 31
	plain	0747, 128, 128, 12          @ mesh 32
	plain	0748, 128, 128, 10          @ mesh 33
	plain	0749, 128, 128, 11          @ mesh 34
	plain	0750, 128, 128, 11          @ mesh 35
	plain	0751, 128, 128, 10          @ mesh 36

@ The opponents, a whole car each.
	plain	0752, 128, 100, 10          @ opponent 0
	plain	0753, 128, 100, 11          @ opponent 1
	plain	0754, 128, 100, 13          @ opponent 2
	plain	0755, 128, 100, 10          @ opponent 3
	plain	0756, 128, 100, 11          @ opponent 4
	plain	0757, 128, 100, 13          @ opponent 5
	plain	0758, 128, 100, 10          @ opponent 6
	plain	0759, 128, 100, 11          @ opponent 7
	plain	0760, 128, 100, 13          @ opponent 8
	plain	0761, 128, 100, 10          @ opponent 9
	plain	0762, 128, 100, 11          @ opponent 10
	plain	0763, 128, 100, 13          @ opponent 11
	plain	0764, 128, 100, 10          @ opponent 12
	plain	0765, 128, 100, 11          @ opponent 13
	plain	0766, 128, 100, 12          @ opponent 14
	plain	0767, 128, 100, 10          @ opponent 15
	plain	0768, 128, 100, 11          @ opponent 16
	plain	0769, 128, 100, 13          @ opponent 17
	plain	0770, 2, 2, 10              @ not drawn
	plain	0771, 2, 2, 11              @ not drawn

@ Car 0, Nissan Skyline: its parts.
	plain	0772, 2, 2, 0               @ not drawn
	plain	0773, 2, 2, 0               @ not drawn
	plain	0774, 2, 2, 1               @ not drawn
	plain	0775, 2, 2, 1               @ not drawn
	plain	0776, 2, 2, 0               @ not drawn
	plain	0777, 2, 2, 1               @ not drawn
	plain	0778, 2, 2, 0               @ not drawn
	plain	0779, 2, 2, 1               @ not drawn
	plain	0780, 2, 2, 0               @ not drawn
	plain	0781, 2, 2, 0               @ not drawn
	plain	0782, 2, 2, 0               @ not drawn
	plain	0783, 2, 2, 0               @ not drawn
	plain	0784, 2, 2, 0               @ not drawn
	plain	0785, 2, 2, 0               @ not drawn
	plain	0786, 2, 2, 0               @ not drawn
	plain	0787, 2, 2, 0               @ not drawn
	plain	0788, 2, 2, 0               @ not drawn
	plain	0789, 2, 2, 0               @ not drawn
	plain	0790, 2, 2, 1               @ not drawn
	plain	0791, 2, 2, 0               @ not drawn
	plain	0792, 2, 2, 0               @ not drawn
	plain	0793, 2, 2, 0               @ not drawn
	plain	0794, 2, 2, 1               @ not drawn
	plain	0795, 2, 2, 0               @ not drawn

@ Car 1, Mazda RX-7: its parts.
	packed	0796, 55, 51, 0            @ front bumper 7, its face
	packed	0797, 31, 40, 1            @ front bumper 7, its side
	packed	0798, 89, 54, 0            @ rear bumper 7, its face
	packed	0799, 49, 46, 0            @ rear bumper 7, its side
	packed	0800, 55, 51, 0            @ front bumper 8, its face
	packed	0801, 31, 40, 1            @ front bumper 8, its side
	packed	0802, 89, 54, 0            @ rear bumper 8, its face
	packed	0803, 49, 46, 0            @ rear bumper 8, its side
	packed	0804, 55, 51, 0            @ front bumper 9, its face
	packed	0805, 31, 40, 1            @ front bumper 9, its side
	packed	0806, 89, 54, 0            @ rear bumper 9, its face
	packed	0807, 49, 46, 0            @ rear bumper 9, its side
	packed	0808, 55, 51, 0            @ front bumper 10, its face
	packed	0809, 31, 40, 1            @ front bumper 10, its side
	packed	0810, 89, 54, 0            @ rear bumper 10, its face
	packed	0811, 49, 46, 0            @ rear bumper 10, its side
	packed	0812, 55, 51, 0            @ front bumper 11, its face
	packed	0813, 31, 40, 1            @ front bumper 11, its side
	packed	0814, 89, 54, 0            @ rear bumper 11, its face
	packed	0815, 49, 46, 0            @ rear bumper 11, its side
	packed	0816, 55, 51, 0            @ front bumper 12, its face
	packed	0817, 31, 40, 1            @ front bumper 12, its side
	packed	0818, 89, 54, 0            @ rear bumper 12, its face
	packed	0819, 49, 46, 0            @ rear bumper 12, its side

@ Car 3, Nissan Skyline: its parts.
	packed	0820, 51, 50, 0            @ front bumper 7, its face
	packed	0821, 43, 48, 0            @ front bumper 7, its side
	packed	0822, 96, 56, 0            @ rear bumper 7, its face
	packed	0823, 44, 57, 0            @ rear bumper 7, its side
	packed	0824, 51, 50, 0            @ front bumper 8, its face
	packed	0825, 43, 48, 0            @ front bumper 8, its side
	packed	0826, 96, 56, 0            @ rear bumper 8, its face
	packed	0827, 44, 57, 0            @ rear bumper 8, its side
	packed	0828, 51, 50, 0            @ front bumper 9, its face
	packed	0829, 43, 48, 0            @ front bumper 9, its side
	packed	0830, 96, 56, 0            @ rear bumper 9, its face
	packed	0831, 44, 57, 0            @ rear bumper 9, its side
	packed	0832, 51, 50, 0            @ front bumper 10, its face
	packed	0833, 43, 48, 0            @ front bumper 10, its side
	packed	0834, 96, 56, 0            @ rear bumper 10, its face
	packed	0835, 44, 57, 0            @ rear bumper 10, its side
	packed	0836, 51, 50, 0            @ front bumper 11, its face
	packed	0837, 43, 48, 0            @ front bumper 11, its side
	packed	0838, 96, 56, 0            @ rear bumper 11, its face
	packed	0839, 44, 57, 0            @ rear bumper 11, its side
	packed	0840, 51, 50, 0            @ front bumper 12, its face
	packed	0841, 43, 48, 0            @ front bumper 12, its side
	packed	0842, 96, 56, 0            @ rear bumper 12, its face
	packed	0843, 44, 57, 0            @ rear bumper 12, its side

@ Car 8, Toyota Supra: its parts.
	packed	0844, 83, 31, 0            @ front bumper 7, its face
	packed	0845, 32, 44, 0            @ front bumper 7, its side
	packed	0846, 85, 53, 0            @ rear bumper 7, its face
	packed	0847, 38, 48, 0            @ rear bumper 7, its side
	packed	0848, 83, 31, 0            @ front bumper 8, its face
	packed	0849, 32, 44, 0            @ front bumper 8, its side
	packed	0850, 85, 53, 0            @ rear bumper 8, its face
	packed	0851, 38, 48, 0            @ rear bumper 8, its side
	packed	0852, 83, 31, 0            @ front bumper 9, its face
	packed	0853, 32, 44, 0            @ front bumper 9, its side
	packed	0854, 85, 53, 0            @ rear bumper 9, its face
	packed	0855, 38, 48, 0            @ rear bumper 9, its side
	packed	0856, 83, 31, 0            @ front bumper 10, its face
	packed	0857, 32, 44, 0            @ front bumper 10, its side
	packed	0858, 85, 53, 0            @ rear bumper 10, its face
	packed	0859, 38, 48, 0            @ rear bumper 10, its side
	packed	0860, 83, 31, 0            @ front bumper 11, its face
	packed	0861, 32, 44, 0            @ front bumper 11, its side
	packed	0862, 85, 53, 0            @ rear bumper 11, its face
	packed	0863, 38, 48, 0            @ rear bumper 11, its side
	packed	0864, 83, 31, 0            @ front bumper 12, its face
	packed	0865, 32, 44, 0            @ front bumper 12, its side
	packed	0866, 85, 53, 0            @ rear bumper 12, its face
	packed	0867, 38, 48, 0            @ rear bumper 12, its side

@ Car 2, Mazda RX-8: its parts.
	packed	0868, 82, 45, 0            @ front bumper 7, its face
	packed	0869, 35, 41, 0            @ front bumper 7, its side
	packed	0870, 71, 58, 0            @ rear bumper 7, its face
	packed	0871, 43, 56, 1            @ rear bumper 7, its side
	packed	0872, 82, 45, 0            @ front bumper 8, its face
	packed	0873, 35, 41, 0            @ front bumper 8, its side
	packed	0874, 71, 58, 0            @ rear bumper 8, its face
	packed	0875, 43, 56, 1            @ rear bumper 8, its side
	packed	0876, 82, 45, 0            @ front bumper 9, its face
	packed	0877, 35, 41, 0            @ front bumper 9, its side
	packed	0878, 71, 58, 0            @ rear bumper 9, its face
	packed	0879, 43, 56, 1            @ rear bumper 9, its side
	packed	0880, 82, 45, 0            @ front bumper 10, its face
	packed	0881, 35, 41, 0            @ front bumper 10, its side
	packed	0882, 71, 58, 0            @ rear bumper 10, its face
	packed	0883, 43, 56, 1            @ rear bumper 10, its side
	packed	0884, 82, 45, 0            @ front bumper 11, its face
	packed	0885, 35, 41, 0            @ front bumper 11, its side
	packed	0886, 71, 58, 0            @ rear bumper 11, its face
	packed	0887, 43, 56, 1            @ rear bumper 11, its side
	packed	0888, 82, 45, 0            @ front bumper 12, its face
	packed	0889, 35, 41, 0            @ front bumper 12, its side
	packed	0890, 71, 58, 0            @ rear bumper 12, its face
	packed	0891, 43, 56, 1            @ rear bumper 12, its side

@ The vinyls.
	packed	0892, 195, 37, 15          @ vinyl 17
	packed	0893, 206, 40, 14          @ vinyl 18
	packed	0894, 50, 47, 14           @ vinyl 18
	packed	0895, 152, 34, 15          @ vinyl 19
	packed	0896, 162, 42, 14          @ vinyl 20
	packed	0897, 47, 47, 14           @ vinyl 20
	packed	0898, 184, 24, 15          @ vinyl 21
	packed	0899, 181, 33, 14          @ vinyl 22
	packed	0900, 51, 35, 14           @ vinyl 22
	packed	0901, 228, 40, 15          @ vinyl 23
	packed	0902, 46, 44, 15           @ vinyl 23
	packed	0903, 155, 28, 14          @ vinyl 24
	plain	0904, 39, 56, 14            @ vinyl 24
	packed	0905, 219, 42, 14          @ vinyl 25
	packed	0906, 48, 56, 14           @ vinyl 26
	packed	0907, 143, 50, 14          @ vinyl 26
	packed	0908, 160, 36, 15          @ vinyl 27
	packed	0909, 142, 54, 14          @ vinyl 28
	packed	0910, 237, 38, 14          @ vinyl 29
	packed	0911, 190, 41, 15          @ vinyl 30
	packed	0912, 50, 50, 14           @ vinyl 31
	packed	0913, 135, 38, 14          @ vinyl 31
	packed	0914, 149, 49, 15          @ vinyl 32
	packed	0915, 55, 53, 15           @ vinyl 33
	packed	0916, 107, 30, 15          @ vinyl 33
	packed	0917, 31, 43, 15           @ vinyl 33
	packed	0918, 46, 48, 14           @ vinyl 34
	packed	0919, 211, 33, 14          @ vinyl 34
	packed	0920, 220, 41, 15          @ vinyl 35
	plain	0921, 51, 49, 15            @ vinyl 35
	packed	0922, 198, 33, 14          @ vinyl 36
	packed	0923, 42, 49, 14           @ vinyl 36
	packed	0924, 184, 39, 14          @ vinyl 37
	packed	0925, 51, 71, 14           @ vinyl 37
	packed	0926, 171, 33, 14          @ vinyl 38
	packed	0927, 148, 39, 15          @ vinyl 39
	packed	0928, 164, 35, 14          @ vinyl 40
	plain	0929, 48, 36, 14            @ vinyl 40
	packed	0930, 156, 38, 15          @ vinyl 41
	packed	0931, 211, 30, 14          @ vinyl 42

@ What is on the road.
	plain	0932, 128, 128, 15          @ meshes 37 to 42, small things
	plain	0933, 85, 8, 0              @ neon 1
	plain	0934, 119, 8, 0             @ neon 1
	plain	0935, 46, 8, 0              @ neon 1
	plain	0936, 128, 128, 4           @ mesh 62, a landmark
	plain	0937, 64, 128, 6            @ mesh 64, a landmark
	plain	0938, 64, 128, 7            @ mesh 67, a landmark
	plain	0939, 128, 128, 5           @ mesh 65, a landmark

@ The cars: each one's atlas, and what stands for it when it is far.
	packed	0940, 256, 200, 0          @ car 14, Volkswagen Golf GTI
	packed	0941, 256, 200, 0          @ car 15, Audi TT
	packed	0942, 256, 200, 0          @ car 16, Mitsubishi Lancer EVO VIII
	packed	0943, 256, 200, 1          @ car 17, Toyota Celica

@ Car 17, Toyota Celica: its parts.
	packed	0944, 85, 37, 0            @ front bumper 1, its face
	packed	0945, 32, 37, 0            @ front bumper 1, its side
	packed	0946, 73, 54, 0            @ rear bumper 1, its face
	packed	0947, 31, 52, 0            @ rear bumper 1, its side
	packed	0948, 127, 38, 0           @ side skirt 1
	packed	0949, 85, 37, 0            @ front bumper 2, its face
	packed	0950, 32, 37, 0            @ front bumper 2, its side
	packed	0951, 73, 54, 0            @ rear bumper 2, its face
	packed	0952, 31, 52, 0            @ rear bumper 2, its side
	packed	0953, 127, 38, 0           @ side skirt 2
	packed	0954, 85, 37, 0            @ front bumper 3, its face
	packed	0955, 32, 37, 0            @ front bumper 3, its side
	packed	0956, 73, 54, 0            @ rear bumper 3, its face
	packed	0957, 31, 52, 0            @ rear bumper 3, its side
	packed	0958, 127, 38, 0           @ side skirt 3
	packed	0959, 85, 37, 0            @ front bumper 4, its face
	packed	0960, 32, 37, 0            @ front bumper 4, its side
	packed	0961, 73, 54, 0            @ rear bumper 4, its face
	packed	0962, 31, 52, 0            @ rear bumper 4, its side
	packed	0963, 127, 38, 0           @ side skirt 4
	packed	0964, 85, 37, 0            @ front bumper 5, its face
	packed	0965, 32, 37, 0            @ front bumper 5, its side
	packed	0966, 73, 54, 0            @ rear bumper 5, its face
	packed	0967, 31, 52, 0            @ rear bumper 5, its side
	packed	0968, 127, 38, 0           @ side skirt 5
	packed	0969, 85, 37, 0            @ front bumper 6, its face
	packed	0970, 32, 37, 0            @ front bumper 6, its side
	packed	0971, 73, 54, 0            @ rear bumper 6, its face
	packed	0972, 31, 52, 0            @ rear bumper 6, its side
	packed	0973, 127, 38, 0           @ side skirt 6
	packed	0974, 85, 37, 0            @ front bumper 7, its face
	packed	0975, 32, 37, 0            @ front bumper 7, its side
	packed	0976, 73, 54, 0            @ rear bumper 7, its face
	packed	0977, 31, 52, 0            @ rear bumper 7, its side
	packed	0978, 85, 37, 0            @ front bumper 8, its face
	packed	0979, 32, 37, 0            @ front bumper 8, its side
	packed	0980, 73, 54, 0            @ rear bumper 8, its face
	packed	0981, 31, 52, 0            @ rear bumper 8, its side
	packed	0982, 85, 37, 0            @ front bumper 9, its face
	packed	0983, 32, 37, 0            @ front bumper 9, its side
	packed	0984, 73, 54, 0            @ rear bumper 9, its face
	packed	0985, 31, 52, 0            @ rear bumper 9, its side
	packed	0986, 85, 37, 0            @ front bumper 10, its face
	packed	0987, 32, 37, 0            @ front bumper 10, its side
	packed	0988, 73, 54, 0            @ rear bumper 10, its face
	packed	0989, 31, 52, 0            @ rear bumper 10, its side
	packed	0990, 85, 37, 0            @ front bumper 11, its face
	packed	0991, 32, 37, 0            @ front bumper 11, its side
	packed	0992, 73, 54, 0            @ rear bumper 11, its face
	packed	0993, 31, 52, 0            @ rear bumper 11, its side
	packed	0994, 85, 37, 0            @ front bumper 12, its face
	packed	0995, 32, 37, 0            @ front bumper 12, its side
	packed	0996, 73, 54, 0            @ rear bumper 12, its face
	packed	0997, 31, 52, 0            @ rear bumper 12, its side

@ The sprites of the road.
	sprite	0998, 64, 64, 12
	sprite	0999, 64, 128, 3
	sprite	1000, 64, 128, 9
	sprite	1001, 64, 128, 7
	sprite	1002, 64, 128, 12
	sprite	1003, 64, 128, 4
	sprite	1004, 64, 128, 3
	sprite	1005, 128, 128, 8
	sprite	1006, 64, 128, 5
	sprite	1007, 64, 128, 7

@ The question mark.
	plain	1008, 128, 128, 5           @ mesh 77, the question mark

	.text	0
	.org	sWorldAssetStore + STORE_BYTES, 0
	.size	sWorldAssetStore, . - sWorldAssetStore
	.text	1
	.size	sWorldAssetDirectory, . - sWorldAssetDirectory
	.text	0
