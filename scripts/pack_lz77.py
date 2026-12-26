"""Pack bytes as the cartridge's two packed routines were: the BIOS's LZ77, by the authors' choices.

A stream is read by the BIOS (``LZ77UnCompWram``): the byte 0x10, the length
on three bytes, then groups of eight items behind a byte of flags, the first
item in the top bit. An item is a byte, or a copy of 3 to 18 bytes from 1 to
4,096 bytes back. Many streams give the same bytes. The cartridge's follow
these rules, found by packing both mixers again (batch 588):

- at each place, the longest copy, and the nearest of the longest;
- no copy from less than ``NEAREST`` bytes back. Both streams fit any value
  from 5 to 8; 8 is kept;
- no look ahead: a copy is taken as soon as there is one;
- zeros up to a word at the end.

``scripts/match_functions.py`` uses it for the sources of ``src/packed.csv``.
The other LZ77 streams of the cartridge, if any, were not tried.
"""

from __future__ import annotations

LONGEST = 18
SHORTEST = 3
FARTHEST = 4096
NEAREST = 8
LENGTH_LIMIT = 1 << 24


def longest_copy(data: bytes, at: int) -> tuple[int, int]:
    """The longest copy for a place and how far back it starts: ``(length, distance)``."""
    best = (0, 0)
    room = min(LONGEST, len(data) - at)
    for distance in range(NEAREST, min(at, FARTHEST) + 1):
        length = 0
        while length < room and data[at + length] == data[at + length - distance]:
            length += 1
        if length > best[0]:
            best = (length, distance)
    return best


def pack(data: bytes) -> bytes:
    """The stream that holds ``data``, zeros to a word at its end."""
    if not 0 < len(data) < LENGTH_LIMIT:
        raise ValueError(f"{len(data)} bytes do not fit a stream's length, 1 to {LENGTH_LIMIT - 1}")
    out = bytearray((len(data) << 8 | 0x10).to_bytes(4, "little"))
    at, item, flags_at = 0, 0, 0
    while at < len(data):
        if item % 8 == 0:
            flags_at = len(out)
            out.append(0)
        length, distance = longest_copy(data, at)
        if length >= SHORTEST:
            out[flags_at] |= 0x80 >> item % 8
            out += ((length - SHORTEST) << 12 | distance - 1).to_bytes(2, "big")
            at += length
        else:
            out.append(data[at])
            at += 1
        item += 1
    return bytes(out) + bytes(-len(out) % 4)
