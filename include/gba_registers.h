/* The GBA's registers and memories that the game's C reaches by address, by
 * their usual names. The parts of a register that are read by fields have their
 * structure with the routines that use it: engine_layers.h, engine_oam.h,
 * link_serial.h, mosaic.h. Included after global.h. */
#ifndef GUARD_GBA_REGISTERS_H
#define GUARD_GBA_REGISTERS_H

#define SCREEN_W        240
#define SCREEN_H        160
#define WAITCNT_GAME    0x4014          /* ROM 3,1 wait states, prefetch on */

/* ---- the memories */
#define EWRAM               ((void *)0x02000000)
#define PLTT                ((void *)0x05000000)    /* the palettes: 256 colours, then the
                                                       sprites' */
#define BG_PALETTE          ((u16 *)0x05000000)
#define OBJ_PALETTE         ((u16 *)0x05000200)
#define VRAM                ((void *)0x06000000)
#define OAM                 ((void *)0x07000000)

/* ---- the display */
#define REG_DISPCNT         (*(vu16 *)0x04000000)
#define REG_DISPSTAT        (*(vu16 *)0x04000004)
#define REG_VCOUNT          (*(vu16 *)0x04000006)
#define REG_WIN0H           (*(vu16 *)0x04000040)
#define REG_WIN0V           (*(vu16 *)0x04000044)
#define REG_WININ           (*(vu16 *)0x04000048)
#define REG_MOSAIC          (*(vu16 *)0x0400004C)
#define REG_BLDCNT          (*(vu16 *)0x04000050)
#define REG_BLDALPHA        (*(vu16 *)0x04000052)

/* ---- the sound */
#define REG_SOUNDCNT_H      (*(vu16 *)0x04000082)
#define REG_SOUNDCNT_X      (*(vu16 *)0x04000084)
#define REG_FIFO_A          0x040000A0              /* where direct sound's DMA write */
#define REG_FIFO_B          0x040000A4

/* ---- the DMA */
#define REG_ADDR_DMA0       0x040000B0
#define REG_DMA1SAD         (*(vu32 *)0x040000BC)
#define REG_DMA1DAD         (*(vu32 *)0x040000C0)
#define REG_DMA1CNT_L       (*(vu16 *)0x040000C4)
#define REG_DMA1CNT_H       (*(vu16 *)0x040000C6)
#define REG_DMA2SAD         (*(vu32 *)0x040000C8)
#define REG_DMA2DAD         (*(vu32 *)0x040000CC)
#define REG_DMA2CNT_L       (*(vu16 *)0x040000D0)
#define REG_DMA2CNT_H       (*(vu16 *)0x040000D2)
#define REG_ADDR_DMA3       0x040000D4
#define REG_DMA3SAD         (*(vu32 *)0x040000D4)
#define REG_DMA3DAD         (*(vu32 *)0x040000D8)
#define REG_DMA3CNT         (*(vu32 *)0x040000DC)
#define REG_DMA3CNT_H       (*(vu16 *)0x040000DE)

/* ---- the timers */
#define REG_TMCNT_L(timer)  (*(vu16 *)(0x04000100 + (timer) * 4))
#define REG_TMCNT_H(timer)  (*(vu16 *)(0x04000102 + (timer) * 4))
#define REG_TM0CNT_L        (*(vu16 *)0x04000100)
#define REG_TM0CNT_H        (*(vu16 *)0x04000102)
#define REG_TM2CNT          (*(vu32 *)0x04000108)
#define REG_TM2CNT_H        (*(vu16 *)0x0400010A)

/* ---- the link, the buttons, the interrupts */
#define REG_SIOMULTI        (*(vu16 *)0x04000120)
#define REG_SIOCNT          (*(vu16 *)0x04000128)
#define REG_KEYINPUT        (*(vu16 *)0x04000130)
#define REG_RCNT            (*(vu16 *)0x04000134)
#define REG_IE              (*(vu16 *)0x04000200)
#define REG_IF              (*(vu16 *)0x04000202)
#define REG_WAITCNT         (*(vu16 *)0x04000204)
#define REG_IME             (*(vu16 *)0x04000208)

#endif /* GUARD_GBA_REGISTERS_H */
