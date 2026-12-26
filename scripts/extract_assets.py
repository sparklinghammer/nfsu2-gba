r"""Export EVERY asset the cartridge's asset directory declares.

The directory at ROM ``0x35EA74`` -- 1,009 self-numbered records of 36 bytes,
offsets relative to ``0x1F51A4`` -- has so far been read for the pieces a
question needed: the 18 car atlases, the 66 vinyls, the 9 rims. This reads
all of it, because the storage rule turns out to CLOSE over the whole table:

* flag ``0x40`` at ``+0x02``: an LZSS stream, and all 824 of them decode to
  exactly ``width * height`` bytes;
* flag ``0x00`` or ``0x10``: raw, and all 185 are exactly ``width * height``
  bytes up to the next record's offset (eight carry one to three bytes of
  padding to a four-byte boundary; the last has no successor to measure).

So every record is one 8bpp image of the size it declares, and nothing in
the table is left undecoded.

Record layout, as rebased by model spec section 8 (the table starts sixteen
bytes before where it was first read):

    +0x00  u16  the record's own index
    +0x02  u8   storage flag: 0x40 LZSS, 0x10 or 0x00 raw
    +0x08  u32  offset of the data, relative to ROM 0x1F51A4
    +0x0C  u16  width in pixels
    +0x0E  u16  height in pixels
    +0x1E  u8   log2 of the width when the image is a power-of-two page
    +0x1F  u8   log2 of the height, likewise
    +0x20  u8   a small class number, undecoded

What an asset is FOR is a separate question from what it is, and this names
only the referrers that are established: the cartridge's car table names 18
atlases, and each of the 876 race placements names one asset at ``+0x48``.

Colour is NOT resolved here. The palette a given image is drawn through is
assembled at run time (model spec section 8cq shows it rebuilt inside each
frame), so every PNG is written as its INDICES: red = green = blue = the
stored byte, opaque. That is lossless about the data and makes no claim
about how it looks in the game.

Write policy: the ROM is read-only and nothing is written beside it.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/extract_assets.py `
        --rom "baserom.gba" `
        --output assets/native/asset_directory
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: none of these is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import nfs_lzss  # noqa: E402
from gba3dkit.png import write_rgba_png  # noqa: E402

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"
DIRECTORY = 0x35EA74
RECORD_SIZE = 36
RECORD_COUNT = 1009
DATA_BASE = 0x1F51A4
FLAG_LZSS = 0x40
RAW_FLAGS = (0x00, 0x10)
# A raw image may be followed by padding to the next four-byte boundary.
RAW_PADDING_MAX = 3

CAR_TABLE = 0x784888
CAR_RECORD = 0x4C
CAR_COUNT = 18
CAR_ASSET_AT = 0x20

GATE_DIRECTORY = 0x7867C4
GATE_GROUP = 5
TRACKS = 32
PLACEMENT_SIZE = 164
PLACEMENT_ASSET_AT = 0x48


def parse_record(raw: bytes, index: int) -> dict:
    """One directory record, refusing one that is not what the table holds."""
    if len(raw) != RECORD_SIZE:
        raise ValueError(f"a record is {RECORD_SIZE} bytes, got {len(raw)}")
    own = struct.unpack_from("<H", raw, 0)[0]
    if own != index:
        raise ValueError(f"record {index} numbers itself {own}")
    flag = raw[2]
    if flag != FLAG_LZSS and flag not in RAW_FLAGS:
        raise ValueError(f"record {index}: unknown storage flag 0x{flag:02X}")
    offset, width, height = struct.unpack_from("<IHH", raw, 8)
    if width == 0 or height == 0:
        raise ValueError(f"record {index}: empty image {width}x{height}")
    return {
        "id": index,
        "flag": flag,
        "storage": "lzss" if flag == FLAG_LZSS else "raw",
        "offset": DATA_BASE + offset,
        "width": width,
        "height": height,
        "log2_width": raw[0x1E],
        "log2_height": raw[0x1F],
        "class_byte": raw[0x20],
    }


def read_directory(rom: bytes) -> list[dict]:
    end = DIRECTORY + RECORD_COUNT * RECORD_SIZE
    if end > len(rom):
        raise ValueError("the directory runs past the end of the ROM")
    return [parse_record(rom[DIRECTORY + i * RECORD_SIZE:
                             DIRECTORY + (i + 1) * RECORD_SIZE], i)
            for i in range(RECORD_COUNT)]


def read_pixels(rom: bytes, record: dict) -> bytes:
    """The image's width * height bytes, by whichever storage it declares."""
    size = record["width"] * record["height"]
    if record["storage"] == "lzss":
        payload, _used = nfs_lzss.decode(rom, record["offset"])
        if len(payload) != size:
            raise ValueError(f"asset {record['id']}: stream decodes to "
                             f"{len(payload)} bytes, declared {size}")
        return bytes(payload)
    end = record["offset"] + size
    if end > len(rom):
        raise ValueError(f"asset {record['id']} runs past the end of the ROM")
    return rom[record["offset"]:end]


def storage_census(rom: bytes, records: list[dict]) -> dict:
    """Does the storage rule close over the whole table? Counted, not assumed."""
    lzss_exact = raw_exact = raw_padded = 0
    failures = []
    for k, record in enumerate(records):
        size = record["width"] * record["height"]
        if record["storage"] == "lzss":
            try:
                read_pixels(rom, record)
                lzss_exact += 1
            except ValueError as exc:
                failures.append(str(exc))
            continue
        if k + 1 == len(records):
            raw_exact += 1            # no successor to measure against
            continue
        gap = records[k + 1]["offset"] - record["offset"]
        if gap == size:
            raw_exact += 1
        elif 0 < gap - size <= RAW_PADDING_MAX:
            raw_padded += 1
        else:
            failures.append(f"asset {record['id']}: {gap} bytes to the next "
                            f"record, declared {size}")
    return {"lzss_decoding_to_declared_size": lzss_exact,
            "raw_exactly_declared_size": raw_exact,
            "raw_with_alignment_padding": raw_padded,
            "failures": failures}


def car_atlas_ids(rom: bytes) -> dict[int, int]:
    """asset id -> car index, from the cartridge's own car table."""
    out = {}
    for car in range(CAR_COUNT):
        asset = struct.unpack_from(
            "<H", rom, CAR_TABLE + car * CAR_RECORD + CAR_ASSET_AT)[0]
        out[asset] = car
    return out


FAR_CAR_PICTURE = (16, 16)


def far_car_pictures(rom: bytes) -> dict[int, int]:
    """16 x 16 picture -> the car-table atlas it follows.

    The entity walker draws a car further than ``0x1000`` from the record
    AFTER its atlas (sections 8cz and 8da). For these atlases that record is
    a 16 x 16 picture of a car from behind; a car-table atlas followed by
    anything else is left out.
    """
    records = read_directory(rom)
    out = {}
    for atlas in sorted(car_atlas_ids(rom)):
        if atlas + 1 >= len(records):
            continue
        after = records[atlas + 1]
        if (after["width"], after["height"]) == FAR_CAR_PICTURE:
            out[after["id"]] = atlas
    return out


def slot_ends(records: list[dict]) -> dict[int, int]:
    """Asset id -> the ROM offset where the next asset's data begins.

    The bank stores its images one after another, so that offset is the end
    of an asset's own bytes, alignment padding included. The last asset has
    no such bound and is left out.
    """
    order = sorted(records, key=lambda record: record["offset"])
    return {here["id"]: after["offset"] for here, after in zip(order, order[1:])
            if after["offset"] > here["offset"]}


def own_pixels(rom: bytes, offset: int, end: int) -> int:
    """How many bytes an LZSS stream yields from ``rom[offset:end]`` alone.

    The decoder has no length but the size the header declares, and every
    stream of this bank stops a little short of it: the last bytes of an
    image are decoded from whatever follows. This walks the tokens that lie
    wholly before ``end`` and counts what they produce, capped at the
    declared size. A token that needs a byte at or past ``end`` ends the
    count.
    """
    _type, size = nfs_lzss.read_header(rom, offset)
    if not offset + nfs_lzss.HEADER_SIZE <= end <= len(rom):
        raise ValueError(f"no stream between 0x{offset:X} and 0x{end:X}")
    at, made = offset + nfs_lzss.HEADER_SIZE, 0
    while made < size and at < end:
        flags = rom[at]
        at += 1
        for bit in range(8):
            if made >= size:
                break
            if flags & 0x80 >> bit:
                if at + 2 > end:
                    return made
                made += (rom[at] >> 4) + nfs_lzss.MIN_MATCH
                at += 2
            else:
                if at + 1 > end:
                    return made
                made += 1
                at += 1
    return min(made, size)


def stream_extent(rom: bytes, record: dict, end: int) -> dict:
    """An LZSS asset's own bytes against what decoding it reads."""
    if record["storage"] != "lzss":
        raise ValueError(f"asset {record['id']} is not an LZSS stream")
    payload, read = nfs_lzss.decode(rom, record["offset"])
    own = own_pixels(rom, record["offset"], end)
    return {"slot_bytes": end - record["offset"], "bytes_read": read,
            "bytes_read_past_the_slot": max(0, read - (end - record["offset"])),
            "own_pixels": own, "pixels_from_what_follows": len(payload) - own}


def far_car_picture(rom: bytes) -> dict:
    """The far pictures as one image: their streams are the same bytes.

    Returns the picture as the first of them decodes, how many of its pixels
    its own stream holds, and the assets that share it. Refuses if the
    streams differ: then there is no single picture to speak of.
    """
    records = read_directory(rom)
    ends = slot_ends(records)
    far = sorted(far_car_pictures(rom))
    if not far:
        raise ValueError("no far picture follows a car atlas")
    slots = {rom[records[k]["offset"]:ends[k]] for k in far}
    if len(slots) != 1:
        raise ValueError(f"the {len(far)} far pictures are {len(slots)} streams")
    first = records[far[0]]
    extent = stream_extent(rom, first, ends[far[0]])
    pixels = read_pixels(rom, first)
    own = extent["own_pixels"]
    return {"assets": far, "width": first["width"], "height": first["height"],
            "slot_bytes": extent["slot_bytes"], "own_pixels": own,
            "pixels": pixels,
            "indices": sorted(set(pixels[:own])),
            "rows_with_ink": [y for y in range(first["height"])
                              if any(pixels[y * first["width"] + x]
                                     for x in range(first["width"])
                                     if y * first["width"] + x < own)]}


def placement_counts(rom: bytes) -> dict[int, int]:
    """asset id -> how many of the race placements name it at +0x48."""
    counts: dict[int, int] = {}
    for group in range(TRACKS):
        table = struct.unpack_from(
            "<I", rom, GATE_DIRECTORY + 4 * (group * GATE_GROUP))[0] - 0x08000000
        header = struct.unpack_from(
            "<I", rom, GATE_DIRECTORY + 4 * (group * GATE_GROUP + 3))[0] - 0x08000000
        count = struct.unpack_from("<8H", rom, header)[2]
        for k in range(count):
            asset = struct.unpack_from(
                "<H", rom, table + k * PLACEMENT_SIZE + PLACEMENT_ASSET_AT)[0]
            counts[asset] = counts.get(asset, 0) + 1
    return counts


def index_png(path: Path, width: int, height: int, pixels: bytes) -> None:
    """The stored indices, as grey: lossless, and no claim about colour."""
    rgba = bytearray()
    for value in pixels:
        rgba += bytes((value, value, value, 255))
    write_rgba_png(str(path), width, height, bytes(rgba))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--manifest-only", action="store_true",
                        help="census and manifest, no images")
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch: {digest}")

    records = read_directory(rom)
    census = storage_census(rom, records)
    cars = car_atlas_ids(rom)
    placed = placement_counts(rom)
    far = far_car_pictures(rom)
    ends = slot_ends(records)
    shared = far_car_picture(rom)
    past = []

    args.output.mkdir(parents=True, exist_ok=True)
    entries = []
    for record in records:
        pixels = read_pixels(rom, record)
        extent = None
        if record["storage"] == "lzss" and record["id"] in ends:
            extent = stream_extent(rom, record, ends[record["id"]])
            past.append(extent)
        name = (f"asset{record['id']:04d}_{record['width']}x"
                f"{record['height']}_{record['offset']:07X}.png")
        if not args.manifest_only:
            index_png(args.output / name, record["width"], record["height"],
                      pixels)
        referrers = []
        if record["id"] in cars:
            referrers.append({"by": "car table 0x784888",
                              "car": cars[record["id"]]})
        if placed.get(record["id"]):
            referrers.append({"by": "race placements +0x48",
                              "placements": placed[record["id"]]})
        if record["id"] in far:
            referrers.append({"by": "the entity walker's far rule: the "
                                    "record after a car's atlas",
                              "after_car_atlas": far[record["id"]],
                              "same_stream_as": shared["assets"][0]})
        entries.append({
            "id": record["id"],
            "offset_hex": f"0x{record['offset']:07X}",
            "width": record["width"],
            "height": record["height"],
            "storage": record["storage"],
            "flag_hex": f"0x{record['flag']:02X}",
            "log2_width": record["log2_width"],
            "log2_height": record["log2_height"],
            "class_byte": record["class_byte"],
            "distinct_indices": len(set(pixels)),
            "sha256": hashlib.sha256(pixels).hexdigest(),
            "referrers": referrers,
            "stream": extent,
            "file": None if args.manifest_only else name,
        })

    manifest = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "directory": {"at_hex": f"0x{DIRECTORY:07X}",
                      "records": RECORD_COUNT, "record_size": RECORD_SIZE,
                      "data_base_hex": f"0x{DATA_BASE:07X}"},
        "storage_census": census,
        "colour": "unresolved: each PNG holds the stored INDICES as grey. "
                  "The palette is assembled at run time.",
        "lzss_streams": {
            "measured": len(past),
            "reading_past_their_slot": sum(
                1 for e in past if e["bytes_read_past_the_slot"]),
            "fewest_bytes_past": min(e["bytes_read_past_the_slot"] for e in past),
            "most_bytes_past": max(e["bytes_read_past_the_slot"] for e in past),
            "most_pixels_from_what_follows": max(
                e["pixels_from_what_follows"] for e in past),
            "note": "the decoder stops on the declared size only; the last "
                    "pixels of an image are decoded from the next asset's "
                    "first bytes",
        },
        "far_car_picture": {
            "assets": shared["assets"],
            "one_stream": True,
            "slot_bytes": shared["slot_bytes"],
            "own_pixels": shared["own_pixels"],
            "indices": shared["indices"],
            "rows_with_ink": shared["rows_with_ink"],
        },
        "referrers_known": {
            "car_atlases": len(cars),
            "far_car_pictures": len(far),
            "assets_named_by_placements": len(
                [a for a in placed if a < RECORD_COUNT]),
        },
        "assets": entries,
    }
    path = args.output / "asset_directory_manifest.json"
    path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"{len(entries)} assets; lzss {census['lzss_decoding_to_declared_size']}"
          f", raw {census['raw_exactly_declared_size']}"
          f" + {census['raw_with_alignment_padding']} padded, "
          f"{len(census['failures'])} failures")
    print("wrote", path)
    return 0 if not census["failures"] else 1


if __name__ == "__main__":
    sys.exit(main())
