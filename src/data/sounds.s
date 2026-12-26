/* rom:0x210..0xFBE74 -- the sounds: the effects' bank, the nine pieces of music
 * (sMusicModules, sound_choices.c) and the music's 90 instruments. struct SoundEffect,
 * struct SoundModule and struct SoundInstrument (sound_driver.h) say what is in them.
 *
 * The effects are heard in the menus, the mini-games and the races (specs/NFSU2_AUDIO.md,
 * section 102); 9, 12, 21 and 28 are never asked for.
 *
 * The sounds are the game's and are not published: scripts/game_sounds.py reads them from
 * the cartridge, the pieces as text and the samples as WAV files, and
 * scripts/build_modified.py takes them from files one can edit. */

/* An effect: where its samples start in what follows the records, how many there are, how
 * many a second, the loop's start and its length, 0 for none. 64 is the full volume, which
 * nothing reads. */
	.macro	effect offset, length, rate, loop_start, loop_length
	.word	\offset, \length
	.hword	0, 64, \loop_start, \loop_length
	.word	\rate, 0
	.endm

/* An instrument: its samples follow those of the one before it. A note starts at the
 * volume, 0 to 64, and is raised by semitones and 128ths of one. */
	.macro	instrument length, volume, semitones, fine, loop_start, loop_length
	.hword	\length, \fine, \volume, \loop_start, \loop_length, \semitones
	.endm

	.macro	music number
	.balign	4, 0
	.global	sMusicModule\number
	.type	sMusicModule\number, %object
sMusicModule\number:
	.incbin	"sounds/music_\number\().bin"
	.size	sMusicModule\number, . - sMusicModule\number
	.endm

	.text
	.balign	4, 0
	.global	sSoundEffects
	.type	sSoundEffects, %object
sSoundEffects:
	.word	30
	.include "sounds/effects.inc"
	.incbin	"sounds/effects.bin"
	.size	sSoundEffects, . - sSoundEffects

	music	0
	music	1
	music	2
	music	3
	music	4
	music	5
	music	6
	music	7
	music	8

	.global	sInstruments
	.type	sInstruments, %object
sInstruments:
	.include "sounds/instruments.inc"
	.org	sInstruments + 256 * 12, 0		/* room for 256 */
	.incbin	"sounds/instruments.bin"
	.size	sInstruments, . - sInstruments
