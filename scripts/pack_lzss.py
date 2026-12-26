r"""Pack a picture into the engine's LZSS stream, byte for byte as its authors did.

The engine unpacks with a window of 4,096 bytes and copies of 3 to 18
(``specs/NFSU2_LZSS_CODEC.md``). The packer behind the 838 streams of the
cartridge is Haruhiko Okumura's public LZSS.C of 1989 with its window filled
with ``0xFF``: always the longest copy, and of two equally long the one its
search tree meets first. That tree is kept here as he built it, since the
choice between equal copies depends on its shape.

The authors' tool then lost the end, twice: it packed every pixel but the last,
and it kept a multiple of four bytes of the result, so up to three more bytes
are gone. The game unpacks the picture's last pixels (1 to 37) from whatever
follows the stream. ``pack_as_stored`` does the same. ``lost_pixels`` finds
pixels that give a stored stream back, trying the row above first: what the
authors' picture held there is gone, so they are a guess, right for the bytes.
"""

from __future__ import annotations

import struct
from typing import Iterator

WINDOW = 4096
LONGEST = 18
SHORTEST = 3
FILL = 0xFF
NONE = WINDOW                          # no node
HEADER = 4
TYPE = 0x10


class Packer:
    """LZSS.C: the window, its search tree, and what is packed so far."""

    def __init__(self) -> None:
        self.window = bytearray([FILL]) * (WINDOW + LONGEST - 1)
        self.smaller = [NONE] * (WINDOW + 1)
        self.larger = [NONE] * (WINDOW + 257)        # the last 256 are the trees' roots
        self.parent = [NONE] * (WINDOW + 1)
        self.at = WINDOW - LONGEST                   # the next byte to pack
        self.oldest = 0
        self.ahead = 0                               # bytes read and not packed yet
        self.copy_at = self.copy_length = 0
        self.out = bytearray()
        self.group = bytearray(1)                    # the flags of eight pieces, and the pieces
        self.flag = 0x80
        self.started = False

    def copy(self) -> "Packer":
        other = object.__new__(Packer)
        other.__dict__.update({name: value[:] if isinstance(value, (list, bytearray)) else value
                               for name, value in self.__dict__.items()})
        return other

    def insert(self, node: int) -> None:
        """Put a place of the window in its tree, and note the longest copy met on the way."""
        window, smaller, larger, parent = self.window, self.smaller, self.larger, self.parent
        key = bytes(window[node:node + LONGEST])
        larger[node] = smaller[node] = NONE
        length, best = 0, 0
        here, order = WINDOW + 1 + key[0], 1
        while True:
            side = larger if order >= 0 else smaller
            if side[here] == NONE:
                side[here], parent[node] = node, here
                self.copy_length = length
                if length:
                    self.copy_at = best
                return
            here = side[here]
            same, order = 1, 0
            while same < LONGEST:
                order = key[same] - window[here + same]
                if order:
                    break
                same += 1
            if same > length:
                length, best = same, here
                if same == LONGEST:
                    break
        self.copy_length, self.copy_at = length, best
        # the same eighteen bytes: the new place takes the old one's
        parent[node], smaller[node], larger[node] = parent[here], smaller[here], larger[here]
        if smaller[here] != NONE:
            parent[smaller[here]] = node
        if larger[here] != NONE:
            parent[larger[here]] = node
        side = larger if larger[parent[here]] == here else smaller
        side[parent[here]] = node
        parent[here] = NONE

    def delete(self, node: int) -> None:
        smaller, larger, parent = self.smaller, self.larger, self.parent
        if parent[node] == NONE:
            return
        if larger[node] == NONE:
            heir = smaller[node]
        elif smaller[node] == NONE:
            heir = larger[node]
        else:
            heir = smaller[node]
            if larger[heir] != NONE:
                while larger[heir] != NONE:
                    heir = larger[heir]
                larger[parent[heir]] = smaller[heir]
                if smaller[heir] != NONE:
                    parent[smaller[heir]] = parent[heir]
                smaller[heir] = smaller[node]
                parent[smaller[node]] = heir
            larger[heir] = larger[node]
            parent[larger[node]] = heir
        if heir != NONE:
            parent[heir] = parent[node]
        side = larger if larger[parent[node]] == node else smaller
        side[parent[node]] = heir
        parent[node] = NONE

    def start(self, first: bytes) -> None:
        self.window[self.at:self.at + len(first)] = first
        self.ahead = len(first)
        for back in range(1, LONGEST + 1):
            self.insert(self.at - back)
        self.insert(self.at)
        self.started = True

    def step(self, data: bytes, read: int) -> int:
        """Pack one byte or one copy; take as many bytes of ``data`` from ``read``, and say where it is."""
        length = min(self.copy_length, self.ahead)
        if length < SHORTEST:
            length = 1
            self.group.append(self.window[self.at])
        else:
            back = (self.at - self.copy_at - 1) % WINDOW
            self.group[0] |= self.flag
            self.group += bytes([(length - SHORTEST) << 4 | back >> 8, back & 0xFF])
        self.flag >>= 1
        if not self.flag:
            self.out += self.group
            self.group, self.flag = bytearray(1), 0x80
        for _ in range(length):
            self.delete(self.oldest)
            if read < len(data):
                self.window[self.oldest] = data[read]
                if self.oldest < LONGEST - 1:        # the window's start again after its end
                    self.window[self.oldest + WINDOW] = data[read]
                read += 1
            else:
                self.ahead -= 1
            self.oldest = (self.oldest + 1) % WINDOW
            self.at = (self.at + 1) % WINDOW
            if self.ahead:
                self.insert(self.at)
        return read

    def packed(self) -> bytes:
        return bytes(self.out + self.group) if len(self.group) > 1 else bytes(self.out)


def finish(packer: Packer, data: bytes, read: int) -> bytes:
    while packer.ahead:
        read = packer.step(data, read)
    return packer.packed()


def header(size: int) -> bytes:
    if not 0 < size < 1 << 24:
        raise ValueError(f"{size} bytes cannot be packed: 1 to 16,777,215 can")
    return struct.pack("<I", size << 8 | TYPE)


def pack(data: bytes) -> bytes:
    """A whole stream: its header, then every byte."""
    packer = Packer()
    start = header(len(data))
    packer.start(data[:LONGEST])
    return start + finish(packer, data, min(LONGEST, len(data)))


def pack_as_stored(data: bytes) -> bytes:
    """A stream as the authors' tool left it: the last pixel not read, a multiple of four bytes kept."""
    if len(data) < 2:
        raise ValueError("a picture has two pixels at least")
    stream = header(len(data)) + pack(data[:-1])[HEADER:]
    return stream[:len(stream) // 4 * 4]


def longest_copies(data: bytes) -> list[tuple[int, int]]:
    """At each byte, the longest copy there (its length, how far back); (0, 0) for none."""
    packer, read, found = Packer(), min(LONGEST, len(data)), []
    packer.start(data[:LONGEST])
    while packer.ahead:
        length, back = min(packer.copy_length, packer.ahead), (packer.at - packer.copy_at - 1) % WINDOW
        found.append((length, back) if length >= SHORTEST else (0, 0))
        packer.copy_length = 1                   # one byte forward, whatever could be copied
        read = packer.step(data, read)
    return found


def pack_tight(data: bytes) -> bytes:
    """A whole stream as short as the format allows: the cheapest way to cut it into bytes and copies."""
    start, copies = header(len(data)), longest_copies(data)
    cost = [0] * (len(data) + 1)                 # in bits: nine for a byte, seventeen for a copy
    take = [1] * len(data)
    for at in range(len(data) - 1, -1, -1):
        cost[at] = 9 + cost[at + 1]
        for length in range(SHORTEST, copies[at][0] + 1):
            if 17 + cost[at + length] <= cost[at]:
                cost[at], take[at] = 17 + cost[at + length], length
    out, at = bytearray(start), 0
    while at < len(data):
        group = bytearray(1)
        for bit in range(8):
            if at >= len(data):
                break
            if take[at] == 1:
                group.append(data[at])
            else:
                back = copies[at][1]
                group[0] |= 0x80 >> bit
                group += bytes([(take[at] - SHORTEST) << 4 | back >> 8, back & 0xFF])
            at += take[at]
        out += group
    return bytes(out)


def endings(data: bytes, missing: int, width: int) -> Iterator[bytes]:
    """Guesses for the last pixels: the row above, then every other distance back."""
    distances = [width, 1, *(d for d in range(2, min(WINDOW, len(data)) + 1) if d != width)]
    for back in distances:
        if back <= len(data):
            tail = bytearray(data[-back:])
            while len(tail) < back + missing:
                tail += tail[-back:][:back + missing - len(tail)]
            yield bytes(tail[back:])


def lost_pixels(known: bytes, size: int, stream: bytes, width: int) -> bytes:
    """The last pixels of a picture whose cut stream gives ``known`` only.

    Any that make the packer write ``stream`` again are right for the build;
    the first found is returned."""
    missing = size - len(known) - 1              # the last one was never packed
    if missing < 0 or len(known) < 2 * LONGEST:
        raise ValueError(f"{missing + 1} pixels missing after {len(known)}: nothing to look for")
    packer = Packer()
    packer.start(known[:LONGEST])
    read = LONGEST
    while read + LONGEST <= len(known):
        read = packer.step(known, read)
    start = header(size)

    def fits(tail: bytes) -> bool:
        found = start + finish(packer.copy(), known + tail, read)
        return found[:len(found) // 4 * 4] == stream

    for tail in endings(known, missing, width):
        if fits(tail):
            return tail + (known + tail)[-width:][:1]
    # two copies, or a copy and other pixels; the stream's last byte is often half of the first
    half = (stream[-1] >> 4) + SHORTEST
    for first in sorted(range(1, missing), key=lambda length: length != half):
        starts = {tail[:first] for tail in endings(known, missing, width)}
        for begin in starts:
            for back in (width, 1, 2, 3, 4):
                rest = next(endings(known + begin, missing - first, back))
                if fits(begin + rest):
                    return (begin + rest) + (known + begin + rest)[-width:][:1]
    raise ValueError("no ending found that gives the stream back")
