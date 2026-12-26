/* rom:0x144CC8..0x14508C -- the engine layer's memory: a block and a
 * cleared block from the heap, the heap's reset, the copies and fills by bytes,
 * halfwords and words, Memory_Fill and Memory_Copy by width, the heap set
 * up, its free record and gap found, a block given back, and the bytes
 * used and free. The heap is a list of 256 records of four halfwords
 * (this record's index, the next record's, and the first and last word
 * of its block) over a region of words. */
#include "global.h"
#include "memory.h"

/* A block of the heap, by word offsets into the region. */
struct HeapBlock
{
    u16 index;                  /* +0: this record's own index */
    u16 next;                   /* +2: the next record in address order, 0xFFFF at the end */
    u16 start;                  /* +4: its first word */
    u16 end;                    /* +6: past its last word; 0 for a free record */
};

extern struct HeapBlock *gHeapRecords;          /* the 256 records */
extern u32 *gHeapRegion;                        /* the region */
extern u32 gHeapWords;                          /* the region's words */

void Heap_Clear(void);
void Memory_FillBytes(u8 *destination, u8 value, u32 count);
void Memory_FillHalfwords(u16 *destination, u16 value, u32 count);
void Memory_FillWords(u32 *destination, u32 value, u32 count);

#define HEAP_RECORDS        256
#define LAST_RECORD         0xFFFF
#define FILL_FAILED         (-1)

/* Heap_FindFreeRecord's search (rom:0x144F54), written again in line for
 * Memory_Allocate with an index: the first free record, -1 when none. */
static inline s32 FirstFreeRecord(void)
{
    u32 i;

    for (i = 0; i < HEAP_RECORDS; i++)
    {
        if (gHeapRecords[i].end == 0)
            return i;
    }
    return -1;
}

/* rom:0x144CC8 -- a block of `bytes` (rounded up to whole words, two at
 * least) from the heap: a free record linked after the first gap wide
 * enough, walking the records in address order (Heap_FindGap's walk,
 * written in line); NULL when no record or no gap is left.
 *
 * matching: the free record is found by index (gHeapRecords[i]); the
 * pointer spelling of Heap_FindFreeRecord leaves the records' address to
 * gcse.c, which copies it after the first load instead of before. The
 * gap's walk is a while (1) whose step ends in continue: jump.c then
 * leaves the loop two entries, loop.c ignores it ("multiple entry
 * points") and the cartridge reloads the records' base, 0xFFFF and the
 * region's address on every turn, while flow.c still weights the walk's
 * references by the loop's depth, which gives the walk's pointers r2 to
 * r4 and the words r6. As a do/while, loop.c takes all three out of the
 * loop; as a goto loop, the words take r3. The owner's test below 0 is
 * the cartridge's, although a record's index is never negative; its
 * branch also keeps the linking code inside the loop, as on the
 * cartridge (loop.c only moves out a block without a jump of its own). */
void *Memory_Allocate(u32 bytes)
{
    u32 words = bytes;
    s32 index;
    s32 owner;
    struct HeapBlock *block;
    struct HeapBlock *gap;
    struct HeapBlock *next;
    struct HeapBlock *previous;

    words += 3;
    words >>= 2;
    if (words <= 1)
        words = 2;
    index = FirstFreeRecord();
    if (index < 0)
        return NULL;
    block = &gHeapRecords[index];
    gap = gHeapRecords;
    while (1)
    {
        next = &gHeapRecords[gap->next];
        if (words > next->start - gap->end)
        {
            gap = next;
            if (gap->next != LAST_RECORD)
                continue;
            return NULL;
        }
        owner = gap->index;
        if (owner < 0)
            return NULL;
        previous = &gHeapRecords[owner];
        block->index = index;
        block->next = previous->next;
        block->start = previous->end + 1;
        block->end = block->start + words;
        previous->next = index;
        return gHeapRegion + block->start;
    }
}

/* The fill by width (32, 16 or 8) of Memory_Fill, written once: Memory_Fill
 * below is this body, and the cleared block's two fills are copies of it
 * in line. */
static inline s32 FillByWidth(void *destination, u32 value, u32 bytes, s32 width)
{
    if (destination == NULL)
        return FILL_FAILED;
    if (width == 32)
    {
        bytes >>= 2;
        if (bytes == 0)
            return FILL_FAILED;
        Memory_FillWords(destination, value, bytes);
    }
    else if (width == 16)
    {
        bytes >>= 1;
        if (bytes == 0)
            return FILL_FAILED;
        Memory_FillHalfwords(destination, value, bytes);
    }
    else if (width == 8)
    {
        if (bytes == 0)
            return FILL_FAILED;
        Memory_FillBytes(destination, value, bytes);
    }
    return 0;
}

/* rom:0x144D64 -- a block of `bytes` from the heap, cleared: its whole
 * words, then its odd bytes (from the block's start, as on the
 * cartridge); NULL when the heap is full.
 *
 * matching: the words are filled through the width fill with their count
 * turned back into bytes. cse.c cannot prove that (count * 4) >> 2 is the
 * count again, so the fill's own test of the count stays after this
 * one, and its test of the block, known non-zero on that path, goes; the
 * bytes' fill keeps its block test, after the join where cse.c starts
 * again. */
void *Memory_AllocateBlock(u32 bytes)
{
    u8 *block = Memory_Allocate(bytes);
    u32 count;

    if (block == NULL)
        return NULL;
    count = bytes >> 2;
    if (count != 0)
        FillByWidth(block, 0, count * 4, 32);
    count = bytes & 3;
    if (count != 0)
        FillByWidth(block, 0, count, 8);
    return block;
}

/* rom:0x144DA4 -- the heap emptied: the records cleared, then two
 * sentinels, a first block of one word at 0 and a last one at the
 * region's end. */
void Heap_Clear(void)
{
    struct HeapBlock *block = gHeapRecords;
    u32 first = 0;              /* matching: the 0 kept in a register across the clear */

    if (block != NULL)
        Memory_FillWords((u32 *)block, 0, HEAP_RECORDS * sizeof(struct HeapBlock) / 4);
    block[0].start = first;
    block[0].end = 1;
    block[0].index = first;
    block[0].next = 1;
    block++;
    block->start = gHeapWords - 1;
    block->end = gHeapWords - 1;
    block->index = 1;
    block->next = LAST_RECORD;
}

/* rom:0x144DEC -- bytes copied. */
void Memory_CopyBytes(u8 *destination, const u8 *source, u32 count)
{
    while (count-- != 0)
        *destination++ = *source++;
}

/* rom:0x144E10 -- halfwords copied. */
void Memory_CopyHalfwords(u16 *destination, const u16 *source, u32 count)
{
    while (count-- != 0)
        *destination++ = *source++;
}

/* rom:0x144E34 -- words copied. */
void Memory_CopyWords(u32 *destination, const u32 *source, u32 count)
{
    while (count-- != 0)
        *destination++ = *source++;
}

/* rom:0x144E54 -- bytes filled. */
void Memory_FillBytes(u8 *destination, u8 value, u32 count)
{
    while (count-- != 0)
        *destination++ = value;
}

/* rom:0x144E70 -- halfwords filled. */
void Memory_FillHalfwords(u16 *destination, u16 value, u32 count)
{
    while (count-- != 0)
        *destination++ = value;
}

/* rom:0x144E8C -- words filled. */
void Memory_FillWords(u32 *destination, u32 value, u32 count)
{
    while (count-- != 0)
        *destination++ = value;
}

/* rom:0x144EA0 -- a buffer filled with a value by words, halfwords or
 * bytes (width 32, 16 or 8); answers 0, or -1 for no buffer or nothing to
 * fill. */
s32 Memory_Fill(void *destination, u32 value, u32 bytes, s32 width)
{
    return FillByWidth(destination, value, bytes, width);
}

/* rom:0x144EE8 -- a buffer copied by words, halfwords or bytes (width
 * 32, 16 or 8); answers 0, or -1 for a missing buffer or nothing to copy. */
s32 Memory_Copy(void *destination, const void *source, u32 bytes, s32 width)
{
    if (destination == NULL || source == NULL)
        return FILL_FAILED;
    if (width == 32)
    {
        bytes >>= 2;
        if (bytes == 0)
            return FILL_FAILED;
        Memory_CopyWords(destination, source, bytes);
    }
    else if (width == 16)
    {
        bytes >>= 1;
        if (bytes == 0)
            return FILL_FAILED;
        Memory_CopyHalfwords(destination, source, bytes);
    }
    else if (width == 8)
    {
        if (bytes == 0)
            return FILL_FAILED;
        Memory_CopyBytes(destination, source, bytes);
    }
    return 0;
}

/* rom:0x144F2C -- the heap set up: its records, its region and the
 * region's size in bytes (rounded up to words), then emptied. */
void Heap_SetUp(struct HeapBlock *records, u32 *region, u32 bytes)
{
    gHeapRecords = records;
    gHeapRegion = region;
    gHeapWords = (bytes + 3) >> 2;
    Heap_Clear();
}

/* rom:0x144F54 -- the first free record, or -1 when all 256 are used. */
s32 Heap_FindFreeRecord(void)
{
    u32 i = 0;
    struct HeapBlock *block = gHeapRecords;

    for (; i < HEAP_RECORDS; block++, i++)
    {
        if (block->end == 0)
            return i;
    }
    return -1;
}

/* rom:0x144F78 -- the record after whose block a gap of `words` begins,
 * walking the list in address order; -1 when none. */
s32 Heap_FindGap(u32 words)
{
    struct HeapBlock *block = gHeapRecords;
    struct HeapBlock *next;

    do
    {
        next = &gHeapRecords[block->next];
        if (words > next->start - block->end)
            block = next;
        else
            return block->index;
    } while (block->next != LAST_RECORD);
    return -1;
}

/* rom:0x144FB4 -- a block given back: the record whose block starts at
 * the address is taken out of the list and freed (at most 1,024 records
 * are walked). */
void Memory_Free(void *memory)
{
    u32 start = ((u32)memory - (u32)gHeapRegion) >> 2;
    struct HeapBlock *previous = gHeapRecords;
    struct HeapBlock *block = &previous[previous->next];
    u32 count = 1024;

    if (start == 0)
        return;
    do
    {
        if (block->start == start)
        {
            previous->next = block->next;
            gHeapRecords[block->index].end = 0;
            return;
        }
        previous = block;
        block = &gHeapRecords[previous->next];
    } while (--count != 0);
}

/* rom:0x145008 -- the bytes the heap's blocks hold. */
u32 Heap_CountUsedBytes(void)
{
    struct HeapBlock *block = gHeapRecords;
    u32 words = block->end - block->start;

    while (block->next != LAST_RECORD)
    {
        block = &gHeapRecords[block->next];
        words += block->end - block->start;
    }
    return words << 2;
}

/* rom:0x145044 -- the bytes still free in the region. */
u32 Heap_CountFreeBytes(void)
{
    struct HeapBlock *block = gHeapRecords;
    u32 words = block->end - block->start;

    while (block->next != LAST_RECORD)
    {
        block = &gHeapRecords[block->next];
        words += block->end - block->start;
    }
    return (gHeapWords - words) << 2;
}
