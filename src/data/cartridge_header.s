/* rom:0x0..0xC0 -- the cartridge's header. The console reads it before it starts the game:
 * a logo or a check that is wrong stops it there. The logo is Nintendo's and is not
 * published: scripts/fixed_tables.py takes it from the cartridge. */

	.text
	.arm
	.global	sCartridgeHeader
	.type	sCartridgeHeader, %object
sCartridgeHeader:
	b	Crt0_Start			/* src/crt0.s */
	.incbin	"tables/logo.bin"
	.ascii	"NFSUG2\0\0\0\0\0\0"		/* the title */
	.ascii	"BNFE"				/* the game: the American release's code */
	.ascii	"69"				/* the maker: Electronic Arts */
	.byte	0x96				/* the same in every cartridge */
	.byte	0, 0				/* the console; the device */
	.space	7
	.byte	0				/* the version */
	.byte	0x12				/* the check: minus the sum of the bytes from
						 * the title to the version, less 0x19 */
	.space	2
	.size	sCartridgeHeader, . - sCartridgeHeader
