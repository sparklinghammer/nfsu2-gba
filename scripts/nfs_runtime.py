"""Shared Need for Speed (Pocketeers/EA, GBA) runtime observation helpers.

The libretro binding itself is not reimplemented here: this module imports
``runtime_core.Core`` from the V-Rally 3 project, which documents it as an
adaptation of Initial D's ``capture_runtime.py`` and carries no game-specific
offsets. Only the observation protocol below is Need for Speed specific, and
nothing here writes to the source ROM.

Scope: the four Pocketeers-developed Game Boy Advance Need for Speed titles
sharing maker code 69. Every caller must pass the expected SHA-256 so that a
capture can never be silently attributed to the wrong cartridge.
"""

from __future__ import annotations

import hashlib
import importlib.util
import struct
import sys
from pathlib import Path

import tool_paths


VRALLY_RUNTIME_CORE = Path(__file__).resolve().parent / "runtime_core.py"
DEFAULT_CORE_DLL = tool_paths.place_of("mgba_core")

# GBA key bit order used by libretro's RETRO_DEVICE_ID_JOYPAD_* mapping as
# consumed by runtime_core.Core.keys.
KEYS = {
    "B": 0,
    "Y": 1,
    "SELECT": 2,
    "START": 3,
    "UP": 4,
    "DOWN": 5,
    "LEFT": 6,
    "RIGHT": 7,
    "A": 8,
    "X": 9,
    "L": 10,
    "R": 11,
}


def load_runtime_core():
    """Import the V-Rally 3 libretro binding without copying it."""
    if not VRALLY_RUNTIME_CORE.is_file():
        raise FileNotFoundError(f"runtime_core.py not found: {VRALLY_RUNTIME_CORE}")
    spec = importlib.util.spec_from_file_location("nfs_vrally_runtime_core", VRALLY_RUNTIME_CORE)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def verify_rom(rom_path: Path, expected_sha256: str) -> str:
    digest = hashlib.sha256(Path(rom_path).read_bytes()).hexdigest()
    if expected_sha256 and digest != expected_sha256.lower():
        raise SystemExit(
            f"ROM hash mismatch.\n  expected {expected_sha256.lower()}\n  actual   {digest}"
        )
    return digest


def open_core(rom_path: Path, expected_sha256: str, core_dll: Path | None = None):
    """Load the ROM in mGBA and return (core, sha256). The ROM file is read only."""
    digest = verify_rom(rom_path, expected_sha256)
    core_dll = Path(core_dll) if core_dll else DEFAULT_CORE_DLL
    if not core_dll.is_file():
        raise FileNotFoundError(f"mGBA libretro core not found: {core_dll}")
    runtime_core = load_runtime_core()
    core = runtime_core.Core(str(core_dll), str(rom_path))
    return core, digest


def run_frames(core, count: int, keys: int = 0) -> None:
    core.keys = keys
    for _ in range(count):
        core.lib.retro_run()
    core.keys = 0


def tap(core, key: str, hold: int = 6, release: int = 10) -> None:
    """Press one key for `hold` frames then idle for `release` frames."""
    run_frames(core, hold, 1 << KEYS[key])
    run_frames(core, release, 0)


def describe_maps(core) -> list[dict]:
    """Report the libretro memory descriptors actually exposed by this core."""
    report = []
    for start, (_ptr, length) in sorted(core.maps.items()):
        report.append({"start": start, "start_hex": f"0x{start:08X}", "length": length})
    return report


def try_read(core, address: int, length: int) -> bytes | None:
    try:
        return core.read(address, length)
    except ValueError:
        return None


def decode_dispcnt(value: int) -> dict:
    """Decode DISPCNT (0x04000000). Bits per GBATEK."""
    return {
        "raw": value,
        "raw_hex": f"0x{value:04X}",
        "bg_mode": value & 7,
        "cgb_mode": bool(value & 0x08),
        "display_frame": (value >> 4) & 1,
        "hblank_interval_free": bool(value & 0x20),
        "obj_char_1d_mapping": bool(value & 0x40),
        "forced_blank": bool(value & 0x80),
        "bg0": bool(value & 0x0100),
        "bg1": bool(value & 0x0200),
        "bg2": bool(value & 0x0400),
        "bg3": bool(value & 0x0800),
        "obj": bool(value & 0x1000),
        "win0": bool(value & 0x2000),
        "win1": bool(value & 0x4000),
        "objwin": bool(value & 0x8000),
    }


def read_dispcnt(core) -> dict | None:
    """DISPCNT if the core maps the I/O window, else None.

    mGBA's libretro memory map does not have to expose 0x04000000; callers must
    treat None as "not observable through this interface", not as "mode 0".
    """
    raw = try_read(core, 0x04000000, 2)
    if raw is None:
        return None
    return decode_dispcnt(struct.unpack_from("<H", raw, 0)[0])


__all__ = [
    "KEYS",
    "DEFAULT_CORE_DLL",
    "decode_dispcnt",
    "describe_maps",
    "load_runtime_core",
    "open_core",
    "read_dispcnt",
    "run_frames",
    "tap",
    "try_read",
    "verify_rom",
]
