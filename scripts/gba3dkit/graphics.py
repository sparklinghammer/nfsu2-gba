"""GBA palette, tile and framebuffer decoders."""

from __future__ import annotations

from typing import Sequence

from .errors import FormatError
from .util import require_range

RGBA = tuple[int, int, int, int]


def _expand5(value: int) -> int:
    return (value << 3) | (value >> 2)


def bgr555_to_rgba(value: int, alpha: int = 255) -> RGBA:
    """Convert GBA BGR555 (R in bits 0..4) to 8-bit RGBA."""
    red = _expand5(value & 0x1F)
    green = _expand5((value >> 5) & 0x1F)
    blue = _expand5((value >> 10) & 0x1F)
    return red, green, blue, alpha


def rgba_to_bgr555(color: Sequence[int]) -> int:
    if len(color) < 3:
        raise ValueError("an RGB or RGBA color is required")
    red, green, blue = (max(0, min(255, int(channel))) for channel in color[:3])
    return ((blue >> 3) << 10) | ((green >> 3) << 5) | (red >> 3)


def decode_palette(
    data: bytes,
    *,
    offset: int = 0,
    count: int = 16,
    transparent_index: int | None = 0,
) -> list[RGBA]:
    if count <= 0:
        raise ValueError("palette count must be positive")
    require_range(data, offset, count * 2, "palette")
    colors: list[RGBA] = []
    for index in range(count):
        cursor = offset + index * 2
        value = data[cursor] | (data[cursor + 1] << 8)
        alpha = 0 if transparent_index is not None and index == transparent_index else 255
        colors.append(bgr555_to_rgba(value, alpha))
    return colors


def palette_to_json(colors: Sequence[RGBA]) -> list[dict[str, object]]:
    return [
        {
            "index": index,
            "rgba": list(color),
            "hex": "#{:02X}{:02X}{:02X}{:02X}".format(*color),
        }
        for index, color in enumerate(colors)
    ]


def decode_tiles(
    data: bytes,
    palette: Sequence[RGBA],
    *,
    offset: int = 0,
    bpp: int = 4,
    tile_count: int,
    tiles_per_row: int,
    palette_bank: int = 0,
) -> tuple[int, int, bytes]:
    """Decode sequential 8x8 GBA tiles into a row-major RGBA image."""
    if bpp not in (4, 8):
        raise ValueError("bpp must be 4 or 8")
    if tile_count <= 0 or tiles_per_row <= 0:
        raise ValueError("tile_count and tiles_per_row must be positive")
    bytes_per_tile = 32 if bpp == 4 else 64
    require_range(data, offset, tile_count * bytes_per_tile, "tile graphics")
    rows = (tile_count + tiles_per_row - 1) // tiles_per_row
    width = tiles_per_row * 8
    height = rows * 8
    image = bytearray(width * height * 4)
    palette_base = palette_bank * 16 if bpp == 4 else 0
    required_colors = palette_base + (16 if bpp == 4 else 256)
    if len(palette) < required_colors:
        raise FormatError(f"palette has {len(palette)} colors; {required_colors} are required")

    for tile_index in range(tile_count):
        tile_x = (tile_index % tiles_per_row) * 8
        tile_y = (tile_index // tiles_per_row) * 8
        tile_offset = offset + tile_index * bytes_per_tile
        for y in range(8):
            for x in range(8):
                if bpp == 4:
                    packed = data[tile_offset + y * 4 + x // 2]
                    color_index = (packed >> (4 * (x & 1))) & 0x0F
                    color_index += palette_base
                else:
                    color_index = data[tile_offset + y * 8 + x]
                color = palette[color_index]
                dst = ((tile_y + y) * width + tile_x + x) * 4
                image[dst : dst + 4] = bytes(color)
    return width, height, bytes(image)


def decode_mode3(data: bytes, *, offset: int = 0) -> tuple[int, int, bytes]:
    width, height = 240, 160
    require_range(data, offset, width * height * 2, "mode 3 framebuffer")
    image = bytearray(width * height * 4)
    for pixel in range(width * height):
        cursor = offset + pixel * 2
        value = data[cursor] | (data[cursor + 1] << 8)
        image[pixel * 4 : pixel * 4 + 4] = bytes(bgr555_to_rgba(value))
    return width, height, bytes(image)


def decode_mode4(
    data: bytes,
    palette: Sequence[RGBA],
    *,
    offset: int = 0,
    page: int = 0,
) -> tuple[int, int, bytes]:
    width, height = 240, 160
    page_offset = page * 0xA000
    require_range(data, offset + page_offset, width * height, "mode 4 framebuffer")
    if len(palette) < 256:
        raise FormatError("mode 4 requires a 256-color palette")
    source = data[offset + page_offset : offset + page_offset + width * height]
    image = bytearray(width * height * 4)
    for pixel, color_index in enumerate(source):
        image[pixel * 4 : pixel * 4 + 4] = bytes(palette[color_index])
    return width, height, bytes(image)


def decode_mode5(data: bytes, *, offset: int = 0, page: int = 0) -> tuple[int, int, bytes]:
    width, height = 160, 128
    page_offset = page * 0xA000
    require_range(data, offset + page_offset, width * height * 2, "mode 5 framebuffer")
    image = bytearray(width * height * 4)
    for pixel in range(width * height):
        cursor = offset + page_offset + pixel * 2
        value = data[cursor] | (data[cursor + 1] << 8)
        image[pixel * 4 : pixel * 4 + 4] = bytes(bgr555_to_rgba(value))
    return width, height, bytes(image)


def flip_rgba_vertical(width: int, height: int, rgba: bytes) -> bytes:
    expected = width * height * 4
    if len(rgba) != expected:
        raise ValueError("RGBA byte count does not match dimensions")
    stride = width * 4
    return b"".join(rgba[y * stride : (y + 1) * stride] for y in range(height - 1, -1, -1))
