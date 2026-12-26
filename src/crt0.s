/* rom:0x0000C0..0x000210 -- the start-up code and the interrupt handler,
 * in ARM, right after the cartridge header (whose first word branches
 * here).
 *
 * Crt0_Start puts the IRQ stack at 0x03007FA0 and the system stack at
 * 0x03007F00, writes Crt0_IrqHandler's address into the BIOS's interrupt
 * vector (0x03007FFC) and calls the game's start, Main_Start (Thumb);
 * should it return, everything starts again.
 *
 * Crt0_IrqHandler runs in IRQ mode for every interrupt. It keeps SPSR,
 * IME, IE and IF on the IRQ stack and sets IME again, so that the handler
 * it calls can be interrupted. It then serves one interrupt:
 * - timer 2 or the serial port (IF & 0xA0): the handler table's first
 *   word (0x03005890);
 * - VBlank (IF & 1): its second word (+4);
 * - VCount (IF & 4): its third word (+8);
 * - a game pak interrupt (the cartridge pulled out): sound is cut
 *   (SOUNDCNT_X, 0x04000084, cleared) and the handler stops there for
 *   good.
 * The interrupt served is acknowledged in IF and taken out of IE, IE
 * keeping only the five the game uses (0x20A5: VBlank, VCount, timer 2,
 * serial, game pak); the handler runs in system mode with interrupts on,
 * and on its return IRQ mode, IE, IME and SPSR are put back. The two
 * branches differ only in how they call (mov pc or bx) and in which copy
 * of the table's address they load.
 *
 * At 0x080001F0 a routine of two instructions waits in the BIOS's Halt
 * (swi 2); nothing in the cartridge calls it.
 *
 * Kept in assembly: hand-written code. The pc-relative loads name their
 * words, since the cartridge keeps the table's address twice (an
 * assembler's literal pool would share one word). */

	.syntax unified
	.text
	.arm

/* The program's first instructions: the stacks set, the interrupt handler given to the BIOS, the
 * game's start called. */
	.global	Crt0_Start
	.type	Crt0_Start, %function
Crt0_Start:
	mov	r0, #0x12			/* IRQ mode */
	msr	CPSR_fc, r0
	ldr	sp, .LIrqStack
	mov	r0, #0x1F			/* system mode */
	msr	CPSR_fc, r0
	ldr	sp, .LSystemStack
	ldr	r1, .LInterruptVector
	ldr	r0, .LIrqHandler
	str	r0, [r1]
	ldr	r1, .LGameStart
	mov	lr, pc
	bx	r1
	b	Crt0_Start
	.size	Crt0_Start, .-Crt0_Start

.LSystemStack:
	.word	0x03007F00
.LIrqStack:
	.word	0x03007FA0

/* Every interrupt: the one raised acknowledged, then its routine of gInterruptHandlers called with
 * interrupts on. */
	.global	Crt0_IrqHandler
	.type	Crt0_IrqHandler, %function
Crt0_IrqHandler:
	mov	r3, #0x04000000
	add	r3, r3, #0x200			/* IE, IF at +2, IME at +8 */
	ldr	r2, [r3]			/* IE, and IF in the high half */
	ldrh	r1, [r3, #8]			/* IME */
	mrs	r0, SPSR
	stmfd	sp!, {r0-r3, lr}
	mov	r0, #1
	strh	r0, [r3, #8]			/* IME on again: interrupts may nest */
	and	r1, r2, r2, lsr #16		/* enabled and raised */
	mov	ip, #0				/* the handler's offset in the table */
	ands	r0, r1, #0xA0			/* timer 2 or serial */
	bne	.LCallByBx
	add	ip, ip, #4
	ands	r0, r1, #1			/* VBlank */
	bne	.LCallByBx
	add	ip, ip, #4
	ands	r0, r1, #4			/* VCount */
	bne	.LCallByMovPc
	ands	r0, r1, #0x2000			/* game pak: the cartridge pulled out */
	strbne	r0, [r3, #-0x17C]		/* SOUNDCNT_X (0x04000084) cleared */
.LCartridgeGone:
	bne	.LCartridgeGone
.LCallByMovPc:
	strh	r0, [r3, #2]			/* acknowledged in IF */
	ldr	r1, .LGameInterrupts
	bic	r2, r2, r0
	and	r1, r1, r2
	strh	r1, [r3]			/* and taken out of IE */
	mrs	r3, CPSR
	bic	r3, r3, #0xDF
	orr	r3, r3, #0x1F			/* system mode, interrupts on */
	msr	CPSR_fc, r3
	ldr	r1, .LHandlerTable
	add	r1, r1, ip
	ldr	r0, [r1]
	stmfd	sp!, {lr}
	add	lr, pc, #.LHandlerReturn - (. + 8)
	mov	pc, r0
.LCallByBx:
	strh	r0, [r3, #2]
	ldr	r1, .LGameInterrupts
	bic	r2, r2, r0
	and	r1, r1, r2
	strh	r1, [r3]
	mrs	r3, CPSR
	bic	r3, r3, #0xDF
	orr	r3, r3, #0x1F
	msr	CPSR_fc, r3
	ldr	r1, .LHandlerTableAgain
	add	r1, r1, ip
	ldr	r0, [r1]
	stmfd	sp!, {lr}
	add	lr, pc, #.LHandlerReturn - (. + 8)
	bx	r0
.LHandlerReturn:
	ldmfd	sp!, {lr}
	mrs	r3, CPSR
	bic	r3, r3, #0xDF
	orr	r3, r3, #0x92			/* IRQ mode, interrupts off */
	msr	CPSR_fc, r3
	ldmfd	sp!, {r0-r3, lr}
	strh	r2, [r3]			/* IE */
	strh	r1, [r3, #8]			/* IME */
	msr	SPSR_fc, r0
	bx	lr
	.size	Crt0_IrqHandler, .-Crt0_IrqHandler

/* Never called: the BIOS's Halt. */
.LHalt:
	svc	0x20000
	bx	lr

.LInterruptVector:
	.word	0x03007FFC			/* the BIOS's interrupt vector */
.LIrqHandler:
	.word	Crt0_IrqHandler
.LGameStart:
	.word	Main_Start			/* the game's start (Thumb) */
.LGameInterrupts:
	.word	0x20A5				/* VBlank, VCount, timer 2, serial, game pak */
.LHandlerTable:
	.word	gInterruptHandlers		/* the handlers: serial or timer 2, VBlank, VCount */
.LHandlerTableAgain:
	.word	gInterruptHandlers
