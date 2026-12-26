r"""Carve and export the uncompressed 8bpp texture pages of NFS Underground 2 (BNFE).

Evidence for this layout is recorded in ``specs/NFSU2_TEXTURE_FORMAT.md``:
the engine renders into a double-buffered GBA mode 4 framebuffer, and its
textures are stored in the cartridge as raw 8-bit palette indices with no
container header and no compression (BIOS LZ77/Huffman/RLE were tested and
ruled out). Page width 128 was established by rendering non-repeating wall art
at several widths; only width 128 produced coherent images.

What this tool does NOT claim:
  * It does not read a resource directory. The ranges below are observed
    extents, not a parsed table, so the page grid can straddle two textures
    whose real height is 64 or 32.
  * The palette is a captured runtime palette, not a per-texture palette
    resolved from the ROM. The engine composes its 256-colour scene palette at
    run time from several ROM blocks (see the spec), so colours outside the
    captured scene's ramps are indicative only.

The source ROM is opened read-only; all output goes under --output.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/extract_textures.py `
        --rom "baserom.gba" `
        --palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin `
        --output assets/native/textures
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

from gba3dkit.png import write_rgba_png  # noqa: E402

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

PAGE_WIDTH = 128
PAGE_HEIGHT = 128
PAGE_BYTES = PAGE_WIDTH * PAGE_HEIGHT

# Observed texture extents, from the entropy map plus rendered verification.
# "end" is exclusive. These bounds are evidence-derived, not table-derived.
BANKS = [
    {
        "name": "vehicles",
        "start": 0x2B0000,
        "end": 0x300000,
        "note": "traffic and player vehicle sheets; verified visually at 0x2B0000",
    },
    {
        "name": "world",
        "start": 0x440000,
        "end": 0x640000,
        "note": "city facades, walls, signage, street furniture; verified at several offsets",
    },
]


def load_palette(path: Path) -> list[tuple[int, int, int, int]]:
    raw = Path(path).read_bytes()
    if len(raw) < 512:
        raise SystemExit(f"palette file shorter than 512 bytes: {path}")
    palette = []
    for i in range(256):
        value = struct.unpack_from("<H", raw, i * 2)[0]
        palette.append(
            (
                (value & 31) * 255 // 31,
                ((value >> 5) & 31) * 255 // 31,
                ((value >> 10) & 31) * 255 // 31,
                255,
            )
        )
    return palette


def page_is_flat(page: bytes, distinct_minimum: int) -> bool:
    """Reject pages that cannot be an image (padding, single fill value)."""
    return len(set(page)) < distinct_minimum


def export_page(page: bytes, palette, out_path: Path) -> None:
    buf = bytearray()
    for index in page:
        buf.extend(palette[index])
    write_rgba_png(str(out_path), PAGE_WIDTH, PAGE_HEIGHT, bytes(buf))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--palette", required=True, type=Path, help="512-byte BGR555 BG palette dump")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--min-distinct",
        type=int,
        default=16,
        help="skip pages with fewer than this many distinct index values (default 16)",
    )
    parser.add_argument("--limit", type=int, default=0, help="stop after N exported pages (0 = all)")
    parser.add_argument("--no-png", action="store_true", help="write the manifest only")
    args = parser.parse_args(argv)

    rom = Path(args.rom).read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch.\n  expected {ROM_SHA256}\n  actual   {digest}")

    palette = load_palette(args.palette)
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "palette_source": str(args.palette),
        "page": {"width": PAGE_WIDTH, "height": PAGE_HEIGHT, "bpp": 8, "format": "linear 8bpp palette indices"},
        "limits": [
            "Page height 128 is a carving grid, not a value read from a resource table.",
            "Bank bounds are observed extents, not parsed directory entries.",
            "Colours come from one captured runtime scene palette.",
        ],
        "banks": [],
    }

    exported = 0
    for bank in BANKS:
        pages = []
        start, end = bank["start"], bank["end"]
        bank_dir = out_dir / bank["name"]
        if not args.no_png:
            bank_dir.mkdir(parents=True, exist_ok=True)
        for offset in range(start, end - PAGE_BYTES + 1, PAGE_BYTES):
            page = rom[offset : offset + PAGE_BYTES]
            if page_is_flat(page, args.min_distinct):
                continue
            name = f"{bank['name']}_{offset:07X}.png"
            if not args.no_png:
                export_page(page, palette, bank_dir / name)
            pages.append(
                {
                    "offset": offset,
                    "offset_hex": f"0x{offset:07X}",
                    "length": PAGE_BYTES,
                    "distinct_indices": len(set(page)),
                    "sha256": hashlib.sha256(page).hexdigest(),
                    "png": f"{bank['name']}/{name}" if not args.no_png else None,
                }
            )
            exported += 1
            if args.limit and exported >= args.limit:
                break
        manifest["banks"].append(
            {
                "name": bank["name"],
                "start_hex": f"0x{start:07X}",
                "end_hex": f"0x{end:07X}",
                "note": bank["note"],
                "page_count": len(pages),
                "pages": pages,
            }
        )
        print(f"{bank['name']:10s} 0x{start:07X}-0x{end:07X}: {len(pages)} pages kept", flush=True)
        if args.limit and exported >= args.limit:
            break

    manifest_path = out_dir / "textures_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("total pages:", exported)
    print("wrote", manifest_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
