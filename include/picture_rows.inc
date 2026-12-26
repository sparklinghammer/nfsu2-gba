/* The rows of the stores of pictures (src/data/*_pictures.s). Each adds a picture to its
 * store and its entry (struct PictureEntry, world.h) to the store's directory:
 *
 *   packed  number, width, height, palette   LZSS (scripts/pack_lzss.py)
 *   plain   number, width, height, palette   a byte a pixel
 *   sprite  number, width, height, palette   the same, a sprite of the road
 *   tiles   number, width, height, palette   tiles of 8 x 8, four bits a pixel
 *   effect  number, width, height, palette   the same, drawn at a place of the world
 *   unread  number, width, height, palette   64 bytes in a format no code seen reads
 *   page    number, width, height, palette   a byte a pixel, for a floor: by columns
 *   wall    number, width, height, palette   which column stands at each place, a byte each,
 *                                            then each different column once
 *   band    number, width, height, palette   colours, two bytes each, for a sky
 *
 * The pictures are the game's and are not published: scripts/game_pictures.py takes them
 * from the cartridge as PNG files and makes their bytes, and scripts/build_modified.py
 * takes the ones edited.
 *
 * A texture may move: speed is its frames' and scrollX its slide's, per frame of the game.
 * other is a flag, 0x10, six walls have: no code read so far looks at it.
 *
 * frames is how many pictures in a row make one animation. spare and spareEnd are what an
 * entry holds in places the game does not read: the memory of the tool that wrote it.
 *
 * Before including this, a source defines FOLDER, where its pictures are, and STORE, its
 * store's name; and ONLY_STORE or ONLY_DIRECTORY when the two are not side by side. */

#if !defined(ONLY_STORE) && !defined(ONLY_DIRECTORY)
#define BOTH
#endif

@ The shift of a size that is a power of two, 0 for another.
	.macro	shift_of size
	.if	\size == 2
	.byte	1
	.elseif	\size == 4
	.byte	2
	.elseif	\size == 8
	.byte	3
	.elseif	\size == 16
	.byte	4
	.elseif	\size == 32
	.byte	5
	.elseif	\size == 64
	.byte	6
	.elseif	\size == 128
	.byte	7
	.elseif	\size == 256
	.byte	8
	.elseif	\size == 512
	.byte	9
	.else
	.byte	0
	.endif
	.endm

#ifdef ONLY_DIRECTORY
	.equ	nextOffset, 0                   @ each picture's place, from the sizes before it
#endif

	.macro	picture folder, number, width, height, palette, flags, format, size, \
		frames, spare, spareEnd, speed=0x100, scrollX=0
#ifndef ONLY_DIRECTORY
	.text	0
picture_\number:
	.incbin	"\folder/\number\().bin"
	.balign	4, 0
#endif
#ifndef ONLY_STORE
	.text	1
	.hword	1\number - 10000, \flags
	.ifc	\spare, places
	.word	picture_\number - STORE
	.else
	.word	\spare
	.endif
#ifdef ONLY_DIRECTORY
	.word	nextOffset
	.equ	nextOffset, nextOffset + (\size + 3) / 4 * 4
#else
	.ifc	\spare, places
	.word	picture_\number - STORE + \width
	.else
	.word	picture_\number - STORE
	.endif
#endif
	.hword	\width, \height, \frames
	.hword	\speed, 1, \scrollX, 0, 0, 0
	shift_of \width
	shift_of \height
	.hword	\palette
	.byte	\format, \spareEnd
#endif
	.endm

	.macro	packed number, width, height, palette, frames=0, spare=0, spareEnd=0
	picture	FOLDER, \number, \width, \height, \palette, 0x40, 5, 0, \frames, \spare, \spareEnd
	.endm

	.macro	plain number, width, height, palette, frames=0, spare=0, spareEnd=0
	picture	FOLDER, \number, \width, \height, \palette, \
		0, 5, \width * \height, \frames, \spare, \spareEnd
	.endm

	.macro	sprite number, width, height, palette, frames=0, spare=0, spareEnd=0
	picture	FOLDER, \number, \width, \height, \palette, \
		0x10, 5, \width * \height, \frames, \spare, \spareEnd
	.endm

	.macro	tiles number, width, height, palette, frames=0, spare=0, spareEnd=0
	picture	FOLDER, \number, \width, \height, \palette, \
		0x04, 10, \width * \height / 2, \frames, \spare, \spareEnd
	.endm

	.macro	effect number, width, height, palette, frames=0, spare=0, spareEnd=0
	picture	FOLDER, \number, \width, \height, \palette, \
		0x14, 10, \width * \height / 2, \frames, \spare, \spareEnd
	.endm

	.macro	unread number, width, height, palette, frames=0, spare=0, spareEnd=0
	picture	FOLDER, \number, \width, \height, \palette, \
		0x04, 11, 64, \frames, \spare, \spareEnd
	.endm

	.macro	page number, width, height, palette, flags=0, frames=0, spare=0, spareEnd=0, scrollX=0
	picture	FOLDER, \number, \width, \height, \palette, \
		\flags, 5, \width * \height, \frames, \spare, \spareEnd, scrollX=\scrollX
	.endm

	.macro	wall number, width, height, palette, other=0, frames=0, speed=0x100, scrollX=0
	picture	FOLDER, \number, \width, \height, \palette, \
		0x02 + \other, 5, 0, \frames, places, 0, \speed, \scrollX
	.endm

	.macro	band number, width, height, palette, spare=0
	picture	FOLDER, \number, \width, \height, \palette, \
		0x01, 6, \width * \height * 2, 0, \spare, 0
	.endm
