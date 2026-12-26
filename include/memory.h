/* The heap and the copies and fills of memory (engine_memory.c). */
#ifndef GUARD_MEMORY_H
#define GUARD_MEMORY_H

struct HeapBlock;

/* ---- engine_memory.c */

/* A block of `bytes` (rounded up to whole words, two at least) from the heap. */
void *Memory_Allocate(u32 bytes);
/* A block of `bytes` from the heap, cleared. */
void *Memory_AllocateBlock(u32 bytes);
/* The width a buffer is filled or copied by, in bits. */
#define BY_WORDS        32
#define BY_HALFWORDS    16
#define BY_BYTES        8

/* A buffer filled with a value by words, halfwords or bytes (a BY_ width). */
s32 Memory_Fill(void *destination, u32 value, u32 bytes, s32 width);
/* A buffer copied by words, halfwords or bytes (a BY_ width). */
s32 Memory_Copy(void *destination, const void *source, u32 bytes, s32 width);
/* The heap set up. */
void Heap_SetUp(struct HeapBlock *records, u32 *region, u32 bytes);
/* A block given back. */
void Memory_Free(void *memory);

#endif /* GUARD_MEMORY_H */
