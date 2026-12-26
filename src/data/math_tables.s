/* rom:0x757528..0x77B734 -- the tables of the engine's arithmetic, all worked out here:
 * a division or a sine costs the game one load (fixed_math.h). */

	.text
	.balign	4, 0

/* The squares of the half sizes of a car's box, 128 by 64, one an edge
 * (engine_circle_box.c). */
	.global	sEdgeLimits
	.type	sEdgeLimits, %object
sEdgeLimits:
	.word	128 * 128, 64 * 64, 128 * 128, 64 * 64
	.size	sEdgeLimits, . - sEdgeLimits

/* 256 random numbers from 0 to 32,767, read in turn (engine_random.c). They are 256 calls
 * in a row of Visual C++'s rand(), on the authors' PC. Its state before the first is written
 * here; no small seed leads to it. */
	.global	sRandomTable
	.type	sRandomTable, %object
sRandomTable:
	.set	state, 0x3D57BCAF
	.rept	256
	.set	state, (state * 214013 + 2531011) & 0xFFFFFFFF
	.hword	(state >> 16) & 0x7FFF
	.endr
	.size	sRandomTable, . - sRandomTable

/* The sine over half a turn, in 16,384ths: 16384 * sin(pi * i / 8192), cut to a whole, for i
 * from 0 to 8,191. The assembler has no sine: scripts/fixed_tables.py writes them. */
	.global	sSineTable
	.type	sSineTable, %object
sSineTable:
	.include "tables/sines.inc"
	.size	sSineTable, . - sSineTable

/* 2^24 / n, cut to a whole, for n from 1 to 32,767. */
	.global	sReciprocals
	.type	sReciprocals, %object
sReciprocals:
	.set	n, 1
	.rept	32767
	.word	(1 << 24) / n
	.set	n, n + 1
	.endr
	.size	sReciprocals, . - sReciprocals
