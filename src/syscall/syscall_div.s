/* rom:0x141300..0x141320 -- the BIOS divisions, as the SDK's system call
 * library writes them: Div (swi 0x06, the quotient), DivArm (swi 0x07,
 * the operands the other way round) and their remainder forms, which
 * return r1. The sound driver's ARM routines that follow start on a
 * 16-byte boundary, hence the zeros. Kept in assembly. */

	.syntax unified
	.text
	.thumb

/* The BIOS's signed division: r0 divided by r1, the quotient answered. */
	.global Div
	.thumb_func
Div:
	swi	0x06
	bx	lr
	.size	Div, .-Div

/* The same with the operands the other way round: r1 divided by r0. */
	.global DivArm
	.thumb_func
DivArm:
	swi	0x07
	bx	lr
	.size	DivArm, .-DivArm

/* The remainder of r0 divided by r1. */
	.global DivRem
	.thumb_func
DivRem:
	swi	0x06
	adds	r0, r1, #0		/* the remainder */
	bx	lr
	.size	DivRem, .-DivRem

/* The remainder of r1 divided by r0. */
	.global DivArmRem
	.thumb_func
DivArmRem:
	swi	0x07
	adds	r0, r1, #0
	bx	lr
	.size	DivArmRem, .-DivArmRem
	.align	4, 0
