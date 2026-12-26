"""Minimal RGBA PNG encoder using only the Python standard library."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path


def _chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)


def build_rgba_png(width: int, height: int, rgba: bytes, *, compression_level: int = 9) -> bytes:
    if width <= 0 or height <= 0:
        raise ValueError("PNG dimensions must be positive")
    expected = width * height * 4
    if len(rgba) != expected:
        raise ValueError(f"expected {expected} RGBA bytes, received {len(rgba)}")
    rows = bytearray()
    stride = width * 4
    for y in range(height):
        rows.append(0)  # PNG filter type: None
        start = y * stride
        rows.extend(rgba[start : start + stride])
    signature = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return signature + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(rows), compression_level)) + _chunk(b"IEND", b"")


def write_rgba_png(path: str | Path, width: int, height: int, rgba: bytes) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(build_rgba_png(width, height, rgba))
