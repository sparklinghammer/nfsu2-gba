/* rom:0x141584..0x14158C -- the BIOS's LZ77 decompression, as the SDK's
 * system call library writes it: to work RAM (swi 0x11) and to video RAM
 * (swi 0x12, halfword writes). The sound driver's two mixers follow,
 * packed this way (specs/NFSU2_AUDIO.md). Kept in assembly. */

	.syntax unified
	.text
	.thumb

/* An LZ77 stream unpacked to work RAM: r0 the stream, r1 the destination. */
	.global LZ77UnCompWram
	.thumb_func
LZ77UnCompWram:
	swi	0x11
	bx	lr
	.size	LZ77UnCompWram, .-LZ77UnCompWram

/* The same to video RAM, which takes no byte alone: written by halfwords. */
	.global LZ77UnCompVram
	.thumb_func
LZ77UnCompVram:
	swi	0x12
	bx	lr
	.size	LZ77UnCompVram, .-LZ77UnCompVram
