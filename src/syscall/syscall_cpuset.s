/* rom:0x135C60..0x135C84 -- three BIOS call stubs, as the SDK's system
 * call library writes them: CpuSet (swi 0x0B), SoftReset (interrupts off,
 * the stack put back at 0x03007F00, then swi 0x01 and swi 0x00) and
 * VBlankIntrWait (swi 0x05 with r2 cleared). Kept in assembly; the
 * literal pool and the halfword after the last stub are the zeros the
 * cartridge has. */

	.syntax unified
	.text
	.thumb

/* The BIOS's copy or fill: r0 the source, r1 the destination, r2 the count and the mode. */
	.global CpuSet
	.thumb_func
CpuSet:
	swi	0x0B
	bx	lr
	.size	CpuSet, .-CpuSet

/* The game started over: r0 the RAM to clear (RegisterRamReset's bits). Does not return. */
	.global SoftReset
	.thumb_func
SoftReset:
	ldr	r3, .LRegIme
	movs	r2, #0
	strb	r2, [r3]
	ldr	r1, .LUserStack
	mov	sp, r1
	swi	0x01			/* RegisterRamReset */
	swi	0x00			/* SoftReset */
	.align	2, 0
.LRegIme:
	.word	0x04000208		/* REG_IME */
.LUserStack:
	.word	0x03007F00		/* the user stack's top */
	.size	SoftReset, .-SoftReset

/* The processor halted until the next VBlank interrupt. */
	.global VBlankIntrWait
	.thumb_func
VBlankIntrWait:
	movs	r2, #0
	swi	0x05
	bx	lr
	.size	VBlankIntrWait, .-VBlankIntrWait
	.align	2, 0
