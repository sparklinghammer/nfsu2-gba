"""Small dependency-free helpers shared by the command-line tools."""

from __future__ import annotations

import hashlib
import json
import os
import zlib
from pathlib import Path
from typing import Any

from .errors import BoundsError


def parse_int(value: int | str) -> int:
    """Parse an integer or a decimal/hex/octal string accepted by ``int(..., 0)``."""
    if isinstance(value, bool):
        raise ValueError("a boolean is not a valid integer")
    if isinstance(value, int):
        return value
    text = str(value).strip().replace("_", "")
    return int(text, 0)


def align_up(value: int, alignment: int = 4) -> int:
    if alignment <= 0 or alignment & (alignment - 1):
        raise ValueError("alignment must be a positive power of two")
    return (value + alignment - 1) & ~(alignment - 1)


def require_range(data: bytes | bytearray | memoryview, offset: int, length: int, label: str = "data") -> None:
    if offset < 0 or length < 0 or offset + length > len(data):
        raise BoundsError(
            f"{label}: range 0x{offset:X}..0x{offset + length:X} is outside "
            f"input size 0x{len(data):X}"
        )


def file_hashes(path: str | os.PathLike[str]) -> dict[str, str | int]:
    sha256 = hashlib.sha256()
    sha1 = hashlib.sha1()
    crc = 0
    size = 0
    with open(path, "rb") as handle:
        while chunk := handle.read(1024 * 1024):
            size += len(chunk)
            sha256.update(chunk)
            sha1.update(chunk)
            crc = zlib.crc32(chunk, crc)
    return {
        "size": size,
        "sha256": sha256.hexdigest(),
        "sha1": sha1.hexdigest(),
        "crc32": f"{crc & 0xFFFFFFFF:08x}",
    }


def bytes_hashes(data: bytes) -> dict[str, str | int]:
    return {
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "sha1": hashlib.sha1(data).hexdigest(),
        "crc32": f"{zlib.crc32(data) & 0xFFFFFFFF:08x}",
    }


def load_json(path: str | os.PathLike[str]) -> Any:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: str | os.PathLike[str], value: Any) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=False)
        handle.write("\n")
