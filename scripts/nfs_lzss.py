r"""The Pocketeers Need for Speed (GBA) LZSS decoder.

Transcribed from the native routine at ROM `0x14752C` in NFS Underground 2
(BNFE), which was located by executing candidate routines in isolation under
Unicorn and then read with capstone. Every constant below is the literal the
native code loads, with its pool address noted.

The token format is the same as the GBA BIOS LZ77 one, but decoding runs
through a 4096-byte LZSS ring window pre-filled with `0xFF` and starting at
position `N - F`. That window is the whole difference: a plain BIOS LZ77
decoder dies on the first back-reference that reaches past the start of the
output, which is exactly what happens on this data after 459 bytes.

No byte of the input is executed, and the decoder is bounded on both the input
and the output.

Scope: established on BNFE. The other three Pocketeers Need for Speed
cartridges are separately relinked builds, so the routine address and the
stream offsets must be re-derived there; whether they share this codec is
untested.
"""

from __future__ import annotations

import struct

# Literal-pool constants, read from the native routine.
RING_SIZE = 4096          # malloc 0x1011 at ROM 0x147580 covers this plus slack
RING_MASK = RING_SIZE - 1  # 0xFFF, ROM 0x1475A0 and 0x14764C
RING_FILL = 0xFF          # the byte stored by the fill loop at ROM 0x147566
RING_FILL_LAST = 0xFED    # inclusive loop bound, ROM 0x147584
RING_START = 0xFEE        # initial window position, ROM 0x147588 (= N - F, F = 18)

MIN_MATCH = 3             # length = (b0 >> 4) + 3, from `adds r3, r0, #2` plus the inclusive loop
HEADER_SIZE = 4


class DecodeError(ValueError):
    """Malformed or truncated stream."""


def read_header(data: bytes, offset: int = 0) -> tuple[int, int]:
    """Return (type_byte, uncompressed_size) from the 4-byte header."""
    if offset < 0 or offset + HEADER_SIZE > len(data):
        raise DecodeError("truncated header")
    word = struct.unpack_from("<I", data, offset)[0]
    return word & 0xFF, word >> 8


def decode(data: bytes, offset: int = 0, max_output: int = 1 << 22) -> tuple[bytes, int]:
    """Decode one stream. Returns (payload, bytes consumed from `offset`)."""
    _type, size = read_header(data, offset)
    if size > max_output:
        raise DecodeError(f"declared size {size} exceeds max_output {max_output}")

    window = bytearray([RING_FILL] * RING_SIZE)
    for i in range(RING_FILL_LAST + 1):
        window[i] = RING_FILL
    pos = RING_START

    src = offset + HEADER_SIZE
    out = bytearray()
    flags = 0
    bits = 8

    while len(out) < size:
        if bits == 8:
            if src >= len(data):
                raise DecodeError(f"stream truncated at output {len(out)}/{size}")
            flags = data[src]
            src += 1
            bits = 0
        is_match = bool(flags & 0x80)
        flags = (flags << 1) & 0xFF
        bits += 1

        if is_match:
            if src + 1 >= len(data):
                raise DecodeError(f"stream truncated in a match at output {len(out)}/{size}")
            b0 = data[src]
            b1 = data[src + 1]
            src += 2
            length = (b0 >> 4) + MIN_MATCH
            offs = ((b0 & 0x0F) << 8) | b1
            for _ in range(length):
                byte = window[(pos - offs - 1) & RING_MASK]
                out.append(byte)
                window[pos] = byte
                pos = (pos + 1) & RING_MASK
                if len(out) >= size:
                    break
        else:
            if src >= len(data):
                raise DecodeError(f"stream truncated at a literal, output {len(out)}/{size}")
            byte = data[src]
            src += 1
            out.append(byte)
            window[pos] = byte
            pos = (pos + 1) & RING_MASK

    return bytes(out[:size]), src - offset


__all__ = [
    "DecodeError",
    "HEADER_SIZE",
    "MIN_MATCH",
    "RING_FILL",
    "RING_MASK",
    "RING_SIZE",
    "RING_START",
    "decode",
    "read_header",
]
