/* rom:0x73C7E8..0x745D28 -- the film of the title screen: nine frames painted one after the
 * other over the sheet of pictures of car 2 (title_effects.c, title_script.c). The frames are
 * the game's and are not published: scripts/title_film.py reads them from the cartridge as
 * PNG files and says how they are written.
 *
 * Behind it, four instructions the authors' linker made so that Thumb code could call
 * gIwramDivide (0x030066F4). The distance was too long for it and was cut: this jump, and the
 * one call that should reach it, go nowhere (engine_wide.c; specs/NFSU2_MODEL_FORMAT.md,
 * sections 8ey and 8fa). */

	.text
	.balign	4, 0
	.global	sTitleFilm
	.type	sTitleFilm, %object
sTitleFilm:
	.incbin	"film/film.bin"
	.org	sTitleFilm + 38199, 0		/* the film's room */
	.size	sTitleFilm, . - sTitleFilm

	.balign	4, 0
	.hword	0x4778				/* bx pc: to ARM, two instructions on */
	.hword	0x46C0				/* nop */
	.word	0xEAA30272			/* b gIwramDivide, its distance cut to 26 bits */
