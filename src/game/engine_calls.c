/* rom:0x142A90..0x142D64 -- the engine layer's code in IWRAM: installed (228
 * bytes of ARM from Iwram_Divide (0x08148F7C)), an entry replaced, and the
 * calls into it: the base at [gIwramCode (0x030066F0)] holds, from +0xE4, a
 * table with an ARM entry every four bytes (a branch, by the spacing), and
 * each veneer here jumps into its entry with up to eight arguments and
 * answers its value; then the display's mode and the keys. The first C of the
 * engine module (0x081418DC..0x08149060). */
#include "global.h"
#include "engine_calls.h"
#include "memory.h"
#include "game_state.h"
#include "gba_registers.h"

extern u8 *gIwramCode;                      /* the engine's code in IWRAM */
extern u32 gIwramRoom;                     /* its room in bytes */
extern const u32 Iwram_Divide[];           /* the ARM block copied */
extern const u32 Iwram_Copy32[];           /* a routine inside it */
extern const u32 Iwram_Fill32[];           /* the fill routine inside it */

#define IWRAM_TABLE         0xE4
#define IWRAM_CODE_BYTES    0xE4
#define INSTALL_FAILED      (-1)

typedef s32 (*IwramCall0)(void);
typedef s32 (*IwramCall1)(s32);
typedef s32 (*IwramCall2)(s32, s32);
typedef s32 (*IwramCall3)(s32, s32, s32);
typedef s32 (*IwramCall4)(s32, s32, s32, s32);
typedef s32 (*IwramCall5)(s32, s32, s32, s32, s32);
typedef s32 (*IwramCall6)(s32, s32, s32, s32, s32, s32);
typedef s32 (*IwramCall7)(s32, s32, s32, s32, s32, s32, s32);
typedef s32 (*IwramCall8)(s32, s32, s32, s32, s32, s32, s32, s32);

/* The entry of routine `index` in the IWRAM branch table. */
#define IWRAM_ENTRY(index) (gIwramCode + (index) * 4 + IWRAM_TABLE)

/* rom:0x142A90 -- the engine's ARM code copied to IWRAM, into a room of
 * more than 227 bytes; the addresses of two of its routines kept. Answers
 * 0, or -1 for no room. */
s32 Iwram_InstallCode(u8 *room, u32 bytes)
{
    if (room == NULL || bytes <= IWRAM_CODE_BYTES - 1)
        return INSTALL_FAILED;
    gIwramCode = room;
    gIwramRoom = bytes;
    Memory_Copy(room, Iwram_Divide, IWRAM_CODE_BYTES, BY_WORDS);
    gIwramDivide = (void *)gIwramCode;
    gIwramCopy = (void *)((u32 *)gIwramDivide + ((u32)Iwram_Copy32 - (u32)Iwram_Divide) / 4);
    gIwramFill = (void *)((u32 *)gIwramDivide + ((u32)Iwram_Fill32 - (u32)Iwram_Divide) / 4);
    return 0;
}

/* rom:0x142B04 -- words copied over routine `index`'s entry; answers the
 * entry's address, or 0 without a source. */
u8 *Iwram_PatchRoutine(s32 index, s32 words, const void *source)
{
    if (source == NULL)
        return NULL;
    Memory_Copy(IWRAM_ENTRY(index), source, words * 4, BY_WORDS);
    return IWRAM_ENTRY(index);
}

/* rom:0x142B34 -- routine `index`, no argument. */
s32 Iwram_Call0(s32 index)
{
    return ((IwramCall0)IWRAM_ENTRY(index))();
}

/* rom:0x142B4C -- routine `index` with one argument. */
s32 Render_CallIwram(s32 index, void *argument)
{
    return ((IwramCall1)IWRAM_ENTRY(index))((s32)argument);
}

/* rom:0x142B68 -- with two arguments. */
s32 Iwram_Call2(s32 index, s32 a, s32 b)
{
    return ((IwramCall2)IWRAM_ENTRY(index))(a, b);
}

/* rom:0x142B84 -- the same, a second time. */
s32 Iwram_Call2Again(s32 index, s32 a, s32 b)
{
    return ((IwramCall2)IWRAM_ENTRY(index))(a, b);
}

/* rom:0x142BA0 -- with three arguments. */
s32 Iwram_Call3(s32 index, s32 a, s32 b, s32 c)
{
    return ((IwramCall3)IWRAM_ENTRY(index))(a, b, c);
}

/* rom:0x142BC0 -- with four arguments. */
s32 Iwram_Call4(s32 index, s32 a, s32 b, s32 c, s32 d)
{
    return ((IwramCall4)IWRAM_ENTRY(index))(a, b, c, d);
}

/* rom:0x142BE4 -- with five arguments. */
s32 Iwram_Call5(s32 index, s32 a, s32 b, s32 c, s32 d, s32 e)
{
    return ((IwramCall5)IWRAM_ENTRY(index))(a, b, c, d, e);
}

/* rom:0x142C10 -- with six arguments. */
s32 Iwram_Call6(s32 index, s32 a, s32 b, s32 c, s32 d, s32 e, s32 f)
{
    return ((IwramCall6)IWRAM_ENTRY(index))(a, b, c, d, e, f);
}

/* rom:0x142C48 -- with seven arguments (the rims' blitter calls it). */
s32 Render_CallBlitter(s32 index, u8 *dest, const s32 *square, s32 destWidth, const u8 *centre,
                       const s32 *origin, s32 srcWidth, s32 second)
{
    return ((IwramCall7)IWRAM_ENTRY(index))((s32)dest, (s32)square, destWidth, (s32)centre,
            (s32)origin, srcWidth, second);
}

/* rom:0x142C84 -- with eight arguments. */
s32 Iwram_Call8(s32 index, s32 a, s32 b, s32 c, s32 d, s32 e, s32 f, s32 g, s32 h)
{
    return ((IwramCall8)IWRAM_ENTRY(index))(a, b, c, d, e, f, g, h);
}

/* rom:0x142CC4 -- the display's video mode (DISPCNT, the rest cleared),
 * 0 to 5; answers 0, or -2 for another. */
s32 Display_SetMode(u32 mode)
{
    switch (mode)
    {
    case 0:
        REG_DISPCNT = 0;
        break;
    case 1:
        REG_DISPCNT = 1;
        break;
    case 2:
        REG_DISPCNT = 2;
        break;
    case 3:
        REG_DISPCNT = 3;
        break;
    case 4:
        REG_DISPCNT = 4;
        break;
    case 5:
        REG_DISPCNT = 5;
        break;
    default:
        return -2;
    }
    return 0;
}

/* rom:0x142D38 -- the keys read once a frame: those held, and those newly
 * pressed since the last read. */
void Keys_Read(void)
{
    u16 held = ~REG_KEYINPUT;

    gKeysPressed = held & ~gKeysHeld;
    gKeysHeld = held;
}
