r"""Decode the world's texture directory and palette banks, and export the pages.

The scene resource table at `0x786A58` carries, besides the two geometry
pointers section 8 of ``specs/NFSU2_MODEL_FORMAT.md`` describes, two more that
turn out to be the whole picture side of the world:

  ``+0x00``  the **palette banks**: 256 BGR555 colours each, bit 15 clear on
             every one of the 1,280 of scenes 0-3, entry 0 always `0x7C1F`
  ``+0x08``  the **wall** pages' base, `0x38BDF8`
  ``+0x1C``  the **texture directory**: 36-byte records, self-numbered

A directory record is:

  ``+0x00`` u16  the record's own index, 0..193 in order
  ``+0x02`` u16  a kind: 0, 1, 2, 16 or 18
  ``+0x04`` u32  ~~a second offset: ``+0x08`` minus the height~~ -- the
                 **line table**, `1 << +0x1E` bytes of line numbers, which is
                 why it measures exactly ``+0x0C`` back; zero on kind-0
  ``+0x08`` u32  the page's **byte offset** inside the texture blob
  ``+0x0C`` u16  the page's height in pixels -- for a **wall** page this is
                 the count of horizontal **positions**, not a height
  ``+0x0E`` u16  the page's width in pixels -- for a **wall** page this is
                 the line's length, which is the **texel** axis
  ``+0x1E`` u8   log2 of ``+0x0C`` -- ~~a self-check, not a second field~~
                 the renderer reads it: the position mask and the shift the
                 horizontal coordinate takes
  ``+0x1F`` u8   log2 of ``+0x0E`` -- likewise the line stride and the mask
                 the texel loop applies
  ``+0x20`` u8   a small code, 0..14 and 255

A wall page's lookup is **two-level**, which model spec section 8bb reads
instruction by instruction: `line = table[position & ((1 << +0x1E) - 1)]`,
then `pixel = pixels[(line << +0x1F) + (texel & ((1 << +0x1F) - 1))]`. So the
stored art is `max(table) + 1` lines, not ``width * height`` -- page 150's
table is a triangle wave putting 512 positions onto 64 lines, so its art is
16 KiB where the record declares 131,072 bytes -- while the **surface** the
renderer addresses is the full `positions x texels`. `wall_table`,
`wall_surface` and `page_surface` are the readers for this; ``width`` and
``height`` alone will transpose a wall page.

8 bits per pixel, one byte per palette index, no container and no
compression. ``+0x02`` splits the directory in two and the split is what the
geometry uses:

  **kind 0** -- a **floor** page. Rows, row-major, counted from `0x390AF0`.
  A sector's floor names one of these through the sector record's ``+0x08``.
  Within a run of kind-0 records the offsets are cumulative to the byte:
  ``off[k] + width*height == off[k+1]``.

  **kind 2 and 18** -- a **wall** page. **Lines through a table**, counted
  from a different base, `0x38BDF8`, which the scene record carries at
  ``+0x08``. A boundary edge names one through its own ``+0x2C``, and 0 means
  no wall. ~~Columns, column-major, which is what a wall rasteriser that
  draws vertical spans wants, and it is why ``+0x04`` is exactly one *height*
  back: one column.~~ The ``+0x04`` is a height back because it is the line
  table, `1 << +0x1E` bytes long; a line is what the texel loop walks, and
  the table says which line each horizontal position takes.

Reading a wall page as rows gives vertical-striped noise, and as plain columns
it is a facade with its axes swapped and its repeated lines unresolved.
Reading it from the floors' base gives a different page altogether -- the two
bases differ by 0x3D08, so nothing lines up by accident.

The split is strong, not exact: 97.8% of the 4,180 wall edges of scenes 0-3
name a kind-2 or kind-18 page and 99.1% of the sectors that name a floor page
other than 0 name a kind-0 one, but twelve indices are named by both somewhere.

**The blob base is 0x390AF0**, found by sweeping one record's offset field
against a marked ROM region in the running game and then confirmed by replacing
one page with a checkerboard (EXP-0003 parts eight-h and eight-i), not by
pattern matching. It puts the big pages on round addresses -- the street at
`0x3A0000`, the roundabout at `0x3B0000`, the page after them at `0x3F0000` --
and the pages render as the street surfaces the sectors name.

A sector's floor picks its page through the sector record's ``+0x08``, which is
an index into this directory on 100% of the sectors of all five scenes; see
``extract_track.py``.

What this tool does NOT claim:
  * The row stride is the page's own width, which the corrected base settled:
    at the wrong base the small pages read as interlaced noise, and at this one
    a 64x64 page is a slab of pavement and a 128x128 one is a lit facade.
  * ~~The last records' offsets run past the blob into the scene tables.~~
    The pages run to `0x659B84`, where the race's colours begin, and every
    record of the directory is a page (batch 703). The default export writes
    the pages of kind 0 and the walls' pages; `--all-pages` writes every
    record; the manifest always lists the whole directory either way.
  * A page's colours are those of the first city that shows it (``race_bank``).
    Another city shows it in its own, and a race writes the cars' paints, their
    glass and the player's neon over some entries. Pages that no city shows
    have the first city's.

The source ROM is opened read-only; all output goes under --output.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/extract_world_textures.py `
        --rom "baserom.gba" `
        --output assets/native/world_textures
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

SCENE_TABLE = {"start": 0x786A58, "record_size": 0x68, "count": 5,
               "palette_at": 0x00, "blob_at": 0x08, "directory_at": 0x1C}
DIRECTORY_STRIDE = 0x24
PALETTE_BANK = 512          # 256 colours of BGR555
# ~~Found at runtime, not by eye: see the module docstring and EXP-0003 §8h.
# BLOB_BASE = 0x390AF0~~ -- WRONG, and model spec section 8bo has the
# measurement. EXP-0003 §8h pinned the page's address to one 64 KB STEP, and
# the 0x4CF8 between these two bases is well inside one step, so that sweep
# never chose between them; what chose was the observation that 0x390AF0 puts
# the street on 0x3A0000, a round address. Roundness is not evidence. Planting
# page 50 on every sector's floor and filling it at each base colours the road
# at the WALL base (15,650 pixels) and not at this one (nothing), the same
# page read at the wall base is a clean centred carriageway where this base
# gives a spliced one, and the renderer itself uses a single base -- the wall
# drawer's `ldr r3, [r4]` of section 8bb, with no second one anywhere.
BLOB_BASE = 0x38BDF8
# And the walls count from the scene record's +0x08. Bracketed to the byte by
# checkerboards in EXP-0003 §8j: for page 43 the bytes in [0x42A800, 0x42AE0C)
# change nothing, those in [0x42AE0C, 0x42EE8C) re-clad every building, and
# those in [0x42EE8C, 0x42F000) change nothing again -- one guard column and
# then 128x128 bytes, exactly where this base puts them.
WALL_BLOB_BASE = 0x38BDF8
# The kinds that are wall pages: stored as columns, from the wall base.
WALL_KINDS = (2, 18)
# The index the pages leave untouched where there is no art.
BACKGROUND_INDEX = 0x9A
# Where the pages end and the race's colours begin (sRaceColours,
# src/data/city_pictures.s): the last page, 193, ends exactly there. ~~The
# scene tables begin at 0x640000 and the records from 190 upward run past
# it.~~ That bound left out fourteen pages, 170 to 173 and 184 to 193, which the
# four cities name for 131 walls and 66 floors and ceilings (batch 703).
BLOB_END = 0x659B84


def scene_blocks(rom: bytes) -> list[dict]:
    """Each scene's palette block and texture directory, with their lengths.

    The blocks lie back to back, so a block ends where the next address any
    scene points at begins -- the same bound the geometry blocks use.
    """
    t = SCENE_TABLE
    out = []
    marks = set()
    for i in range(t["count"]):
        base = t["start"] + i * t["record_size"]
        for o in range(0, t["record_size"], 4):
            w = struct.unpack_from("<I", rom, base + o)[0]
            if 0x08000000 <= w < 0x08000000 + len(rom):
                marks.add(w - 0x08000000)
        pal = struct.unpack_from("<I", rom, base + t["palette_at"])[0] - 0x08000000
        dir_at = struct.unpack_from("<I", rom, base + t["directory_at"])[0] - 0x08000000
        # The scene declares its own texture base at +0x08. Scenes 0 to 3 all
        # name 0x38BDF8; scene 4 names 0x37A93C, which is why its offsets
        # "start again from zero" -- they count from a base of its own, and
        # the record has carried it all along (model spec section 8bo).
        blob = struct.unpack_from("<I", rom, base + t["blob_at"])[0] - 0x08000000
        out.append({"scene": i, "palette_at": pal, "directory_at": dir_at,
                    "blob_base": blob})
    marks = sorted(marks)
    for e in out:
        after = [x for x in marks if x > e["directory_at"]]
        e["directory_count"] = ((after[0] - e["directory_at"]) // DIRECTORY_STRIDE
                                if after else 0)
        after = [x for x in marks if x > e["palette_at"]]
        e["palette_banks"] = ((after[0] - e["palette_at"]) // PALETTE_BANK
                              if after else 0)
    return out


def palette(rom: bytes, at: int, bank: int = 0) -> list[tuple[int, int, int, int]]:
    """One 256-colour bank, BGR555 to RGBA."""
    out = []
    for i in range(256):
        v = struct.unpack_from("<H", rom, at + bank * PALETTE_BANK + 2 * i)[0]
        r, g, b = (v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3
        out.append((r | r >> 5, g | g >> 5, b | b >> 5, 255))
    return out


def race_bank(scene: int) -> int:
    """The bank a scene is drawn with: a city's is its number + 1 (``paletteBank`` in src/data/tracks.c), and the
    garage has one bank only. Bank 0 is no race's."""
    return scene + 1 if scene < 4 else 0


def page_banks(rom: bytes, scene: int, count: int) -> list[int]:
    """The bank of each page: that of the first city that shows it."""
    import game_pictures

    if scene > 3:
        return [0] * count
    cities = game_pictures.cities_of(rom)
    return [race_bank(cities.get(page, 0)) for page in range(count)]


def palette_is_bgr555(rom: bytes, at: int, banks: int) -> tuple[int, int]:
    """How many halfwords have bit 15 clear. A colour table has all of them."""
    clear = total = 0
    for i in range(banks * 256):
        total += 1
        if not struct.unpack_from("<H", rom, at + 2 * i)[0] & 0x8000:
            clear += 1
    return clear, total


def texture(rom: bytes, at: int, i: int) -> dict:
    """One directory record, with every field this project has named."""
    o = at + i * DIRECTORY_STRIDE
    r = rom[o:o + DIRECTORY_STRIDE]
    h = struct.unpack_from("<H", r, 0x0C)[0]
    w = struct.unpack_from("<H", r, 0x0E)[0]
    return {
        "index": i,
        "self_index": struct.unpack_from("<H", r, 0x00)[0],
        "kind": struct.unpack_from("<H", r, 0x02)[0],
        "offset_again": struct.unpack_from("<I", r, 0x04)[0],
        "offset": struct.unpack_from("<I", r, 0x08)[0],
        "width": w,
        "height": h,
        "log2_height": r[0x1E],
        "log2_width": r[0x1F],
        "code": r[0x20],
        "undecoded": {f"+0x{k:02X}": f"0x{struct.unpack_from('<H', r, k)[0]:04X}"
                      for k in (0x10, 0x12, 0x14, 0x16, 0x22)},
    }


def read_directory(rom: bytes, block: dict) -> list[dict]:
    """Every record of one scene's directory."""
    return [texture(rom, block["directory_at"], i)
            for i in range(block["directory_count"])]


def self_numbered(entries: list[dict]) -> tuple[int, int]:
    """How many records carry their own position at +0x00."""
    return sum(1 for e in entries if e["self_index"] == e["index"]), len(entries)


def log2_agreement(entries: list[dict]) -> tuple[int, int]:
    """How many records' log2 bytes match their own width and height.

    A page whose side is not a power of two carries 0 there, so it is counted
    as agreeing only when the side really is a power of two.
    """
    hit = tested = 0
    for e in entries:
        for side, claimed in ((e["height"], e["log2_height"]),
                              (e["width"], e["log2_width"])):
            if side and side & (side - 1) == 0:
                tested += 1
                hit += claimed == side.bit_length() - 1
    return hit, tested


def cumulative_runs(entries: list[dict]) -> tuple[int, int]:
    """off[k] + width*height == off[k+1], over consecutive kind-0 records.

    The kind-2 records are not contiguous with each other, so they are left
    out rather than counted as failures of a law they do not claim.
    """
    hit = tested = 0
    for k in range(len(entries) - 1):
        a, b = entries[k], entries[k + 1]
        if a["kind"] != 0 or b["kind"] != 0:
            continue
        tested += 1
        hit += a["offset"] + a["width"] * a["height"] == b["offset"]
    return hit, tested


def offset_again_is_a_height_back(entries: list[dict]) -> tuple[int, int]:
    """+0x04 == +0x08 - height, on the kind-2 records that fill it.

    Not minus the width: measured over scene 2's directory the height is what
    the difference equals, on every record that has a second offset at all.
    """
    hit = tested = 0
    for e in entries:
        if e["kind"] != 2 or not e["offset_again"]:
            continue
        tested += 1
        hit += e["offset_again"] == e["offset"] - e["height"]
    return hit, tested


def is_wall_page(entry: dict) -> bool:
    return entry["kind"] in WALL_KINDS


def page_address(entry: dict, base: int | None = None) -> int:
    """Where a page's pixels are.

    ~~A wall page counts from the other base.~~ There is only one base. The
    two constants are now the same value, kept apart only so that older
    callers and reports still resolve; the renderer reads every page from the
    single pointer at the renderer context's `+0x00`, which is what the wall
    drawer's `ldr r3, [r4]` loads (model spec section 8bb), and section 8bo
    measures that a floor and a ceiling obey it too.
    """
    if base is None:
        base = WALL_BLOB_BASE if is_wall_page(entry) else BLOB_BASE
    return base + entry["offset"]


def wall_table(rom: bytes, entry: dict, base: int | None = None) -> bytes | None:
    """A wall page's first level: the line table that sits before its pixels.

    The drawer at ROM `0x0814B0F8` copies `+0x1E` and `+0x1F` into the span
    descriptor and adds `+0x08` to the blob's base; the emitter then reads ONE
    byte per horizontal position from `+0x04`, masks the position by
    `(1 << +0x1E) - 1`, and builds the line's address as
    `pixels + (byte << +0x1F)`. So the table is `1 << +0x1E` bytes long, which
    is why `+0x04` measures exactly `+0x0C` back, and its values are line
    numbers, not pixels.
    """
    if not is_wall_page(entry):
        return None
    # A zero at +0x04 is an offset, not an absence: scene 2's record 0 puts
    # its table at the blob's very first byte and still obeys the law that
    # +0x04 is +0x0C back. Only a zero log2 leaves nothing to read.
    bits = entry["log2_height"]
    if not bits:
        return None
    if base is None:
        base = WALL_BLOB_BASE
    start = base + entry["offset_again"]
    table = rom[start: start + (1 << bits)]
    return bytes(table) if len(table) == 1 << bits else None


def wall_surface(rom: bytes, entry: dict,
                 base: int | None = None) -> tuple[bytes, int, int] | None:
    """A wall page as the renderer addresses it: positions across, texels down.

    `1 << +0x1E` horizontal positions, each taking the line the table names,
    and `1 << +0x1F` texels down a line -- the axis the texel loop at ROM
    `0x0814DB5C` masks with `(1 << +0x1F) - 1` while it steps down the screen.
    A table that repeats or mirrors its lines makes the surface wider than the
    pixels, so the stored art is `max(table) + 1` lines and nothing more; EXP-
    0002 part two confirmed it in the game, where filling those 16 KiB alone
    colours the whole of edge 707's wall.
    """
    table = wall_table(rom, entry, base)
    return None if table is None else through_table(rom, table, page_address(entry, base), 1 << entry["log2_width"])


def through_table(rom: bytes, table: bytes, start: int, stride: int) -> tuple[bytes, int, int] | None:
    """The lines from ``start``, ``stride`` texels each, that a table names one after the other: positions across."""
    lines = max(table) + 1
    if start < 0 or start + lines * stride > len(rom):
        return None
    width, height = len(table), stride
    out = bytearray(width * height)
    for position, line in enumerate(table):
        at = start + line * stride
        for texel in range(height):
            out[texel * width + position] = rom[at + texel]
    return bytes(out), width, height


def page_surface(rom: bytes, entry: dict,
                 base: int | None = None) -> tuple[bytes, int, int] | None:
    """One page's pixels in reading order with the dimensions they really have.

    A floor page is rows of `+0x0C` texels, `+0x0E` of them: the game steps
    `1 << +0x1E` bytes from a row to the next (src/game/render_floor.c). So
    `+0x0C` is the measure across for a floor as for a wall, although this
    module calls it the height. ~~Rows of `+0x0E`~~ read four pages wrong, the
    only floors that are not square: 10 and 13 of the cities, 3 and 4 of the
    garage (batch 702). A wall page is the surface above, whose sides come
    from the log2 bytes.
    """
    if is_wall_page(entry):
        return wall_surface(rom, entry, base)
    w, h = entry["height"], entry["width"]
    start = page_address(entry, base)
    if not w or not h or start < 0 or start + w * h > len(rom):
        return None
    return rom[start: start + w * h], w, h


def flat_surface(rom: bytes, entry: dict,
                 base: int | None = None) -> tuple[bytes, int, int] | None:
    """One page as a floor or a ceiling reads it: plain rows, whatever its kind.

    The game gives the floor's drawer the page's pixels at `+0x08` and its two
    shifts, and never asks what kind the page is (src/game/render_box.c): the
    rows are `1 << +0x1E` texels and there are `1 << +0x1F` of them
    (src/game/render_floor.c, render_flat.c). For a wall's page those are its
    lines read across, with no table of lines between: not the surface that
    its walls show. Fifteen floors and ceilings of the cities name such a page.
    """
    if not is_wall_page(entry):
        return page_surface(rom, entry, base)
    w, h = 1 << entry["log2_height"], 1 << entry["log2_width"]
    start = page_address(entry, base)
    if start < 0 or start + w * h > len(rom):
        return None
    return rom[start: start + w * h], w, h


def upright_surface(rom: bytes, entry: dict,
                    base: int | None = None) -> tuple[bytes, int, int] | None:
    """One page as a wall reads it: lines through a table, whatever its kind.

    The mirror of `flat_surface`. The wall's drawer takes the table at `+0x04`
    without asking what kind the page is (src/game/render_walls.c,
    render_emit_wall.s). A floor's page has 0 there, so the numbers of its
    lines are the store's first bytes: page 0's own table of 8, then its
    texels and what follows. 32 walls of the cities name such a page and show a
    few lines of it, stood on end and repeated, not the picture its floors show
    (batch 705, seen byte for byte on an emulator). Of page 49's 128 lines,
    twelve are past its end.
    """
    if is_wall_page(entry):
        return wall_surface(rom, entry, base)
    bits, first = entry["log2_height"], WALL_BLOB_BASE if base is None else base
    table = rom[first + entry["offset_again"]:][:1 << bits]
    if not bits or len(table) != 1 << bits:
        return None
    return through_table(rom, table, page_address(entry, base), 1 << entry["log2_width"])


def page_pixels(rom: bytes, entry: dict, base: int | None = None) -> bytes | None:
    """The page's bytes in reading order, rows first, whichever way it is stored.

    ~~A wall page is columns of its declared height, so reading it column by
    column from `+0x08` gives the facade.~~ That reads the right bytes only
    where the line table happens to be the identity, which 55 of scene 2's 152
    kind-2 records are; on the other 97 it reads a stretch of blob that spans
    several pages. `page_surface` gives the sides to go with these bytes.
    """
    surface = page_surface(rom, entry, base)
    return None if surface is None else surface[0]


def export_page(rom: bytes, entry: dict, pal, path: Path, base: int | None = None) -> dict:
    """Write one page as a PNG, or say why it could not be written."""
    start = page_address(entry, base)
    if not entry["width"] or not entry["height"]:
        return {"written": False, "why": "zero-sized page"}
    surface = page_surface(rom, entry, base)
    if surface is None:
        return {"written": False, "why": "page runs past the end of the ROM"}
    pixels, w, h = surface
    buf = bytearray()
    for b in pixels:
        buf += bytes(pal[b])
    write_rgba_png(str(path), w, h, bytes(buf))
    opaque = sum(1 for b in pixels if b != BACKGROUND_INDEX)
    out = {"written": True, "file": path.name, "address": f"0x{start:07X}",
           "stored": "lines through a table" if is_wall_page(entry) else "rows",
           "surface": f"{w}x{h}",
           "opaque_fraction": round(opaque / (w * h), 4)}
    table = wall_table(rom, entry, base)
    if table is not None:
        out["lines_stored"] = max(table) + 1
        out["positions"] = len(table)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--scene", type=int, default=2,
                        help="which scene's directory and palette to export")
    parser.add_argument("--bank", type=int, default=None,
                        help="one palette bank for all the PNGs; by default each page has that of the "
                             "first city that shows it")
    parser.add_argument("--base", type=lambda s: int(s, 0), default=None,
                        help="texture blob base; the default is the one the "
                             "scene's own record declares at +0x08")
    parser.add_argument("--pages", default="",
                        help="comma separated indices; default is the kind-0 pages "
                             "that lie inside the blob, which are the ones that are art")
    parser.add_argument("--all-pages", action="store_true",
                        help="export every record, including the compressed kinds and "
                             "the ones that address bytes past the blob")
    args = parser.parse_args(argv)

    rom = Path(args.rom).read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM sha256 {digest} is not the cartridge this tool decodes")

    out_dir = Path(args.output)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    blocks = scene_blocks(rom)
    block = blocks[args.scene]
    entries = read_directory(rom, block)
    banks = [palette(rom, block["palette_at"], bank) for bank in range(block["palette_banks"])]
    page_bank = (page_banks(rom, args.scene, len(entries)) if args.bank is None else [args.bank] * len(entries))
    # ~~--base was reported in the manifest and passed to nothing.~~ The
    # scene declares its own at +0x08, so that is the default and it is
    # threaded through every read below; scene 4 needs it, since its base is
    # not the one scenes 0 to 3 share (model spec section 8bo).
    base = args.base if args.base is not None else block["blob_base"]

    if args.pages:
        wanted = [int(s, 0) for s in args.pages.split(",") if s.strip()]
    elif args.all_pages:
        wanted = list(range(len(entries)))
    else:
        # The floors' pages of kind 0 and the walls' pages, up to the pages' end.
        wanted = [i for i, e in enumerate(entries)
                  if page_address(e, base) + e["width"] * e["height"] <= BLOB_END
                  and (e["kind"] == 0 or is_wall_page(e))]
    exported = []
    for i in wanted:
        if not 0 <= i < len(entries):
            continue
        e = entries[i]
        kind_tag = "wall" if is_wall_page(e) else "floor"
        # The name carries the shape the PNG really has. For a wall page
        # those are not the declared `+0x0E` and `+0x0C`: the surface is
        # positions across by texels down, which for 124 of scene 2's 159
        # wall pages is the other way round. Naming a file after a shape it
        # does not have is how a transposed page goes unnoticed.
        surface = page_surface(rom, e, base)
        shape = (e["width"], e["height"]) if surface is None else surface[1:]
        name = (f"page{i:03d}_{kind_tag}_{shape[0]}x{shape[1]}"
                f"_{page_address(e, base):07X}.png")
        record = export_page(rom, e, banks[page_bank[i]], pages_dir / name, base)
        record["index"] = i
        record["palette_bank"] = page_bank[i]
        record["kind"] = e["kind"]
        exported.append(record)

    # A strip of each palette, so the banks themselves can be looked at rather than trusted.
    for bank, pal in enumerate(banks):
        strip = bytearray()
        for row in range(16):
            for _ in range(16):
                for col in range(16):
                    strip += bytes(pal[row * 16 + col]) * 16
        write_rgba_png(str(out_dir / f"palette_bank{bank}.png"), 256, 256, bytes(strip))

    clear, total = palette_is_bgr555(rom, block["palette_at"], block["palette_banks"])
    numbered = self_numbered(entries)
    log2 = log2_agreement(entries)
    runs = cumulative_runs(entries)
    again = offset_again_is_a_height_back(entries)

    manifest = {
        "rom": {"path": str(args.rom), "sha256": digest, "size": len(rom)},
        "scene": args.scene,
        "blob_base": f"0x{base:07X}",
        "blob_base_declared_by_the_scene": f"0x{block['blob_base']:07X}",
        "blob_base_overridden": args.base is not None,
        "wall_blob_base": f"0x{WALL_BLOB_BASE:07X}",
        "kinds": {"0": "floor page, stored as rows",
                  "2 and 18": "wall page, lines through the table at +0x04, "
                              "from the same base as every other page"},
        "pages_by_kind": {str(k): sum(1 for e in entries if e["kind"] == k)
                          for k in sorted({e["kind"] for e in entries})},
        "blocks": [{k: (f"0x{v:07X}" if k.endswith("_at") else v) for k, v in b.items()}
                   for b in blocks],
        "checks": {
            "palette_halfwords_with_bit15_clear": f"{clear}/{total}",
            "records_carrying_their_own_index": f"{numbered[0]}/{numbered[1]}",
            "log2_bytes_matching_width_and_height": f"{log2[0]}/{log2[1]}",
            "kind0_offsets_cumulative_to_the_byte": f"{runs[0]}/{runs[1]}",
            "kind2_second_offset_is_a_height_back": f"{again[0]}/{again[1]}",
        },
        "pages": exported,
        "directory": entries,
        "base_measured_for_this_directory": block["directory_at"] == 0x65A584,
        "limits": [
            "The blob base was measured for one page of scene 2. Scenes 0-3 "
            "share that directory, so the base carries over; scene 4 keeps its "
            "own directory at 0x38AD44 whose offsets restart from zero, and its "
            "base was never swept, so --scene 4 addresses are not evidence.",
            "The page's width is its row stride, which was in doubt until the "
            "base was corrected.",
            "The pages end at 0x659B84, where the race's colours begin: the last "
            "record, 193, ends exactly there, and none is left out.",
            "The wall base was bracketed for one page of one scene. Kind 18 is "
            "treated as a wall page because the edges name it and it is not "
            "contiguous with the floors, but only kind 2 was tested on screen.",
            "A page wears the bank of the first city that shows it (palette_bank); "
            "the others show it in their own. A race writes over entry 0 (the sky), "
            "0xA0 to 0xC0 and 0xD0 to 0xDF (the cars' paints and glass), and 0x9B to 0x9F "
            "when the player's car has neons. A page that no city shows has the first city's bank.",
        ],
    }
    path = out_dir / "world_texture_manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"scene {args.scene}: {len(entries)} directory records, "
          f"{block['palette_banks']} palette banks at 0x{block['palette_at']:07X}")
    print(f"  self-numbered {numbered[0]}/{numbered[1]}, "
          f"log2 {log2[0]}/{log2[1]}, kind-0 cumulative {runs[0]}/{runs[1]}, "
          f"kind-2 second offset {again[0]}/{again[1]}")
    print(f"  palette bit15 clear {clear}/{total}")
    print(f"  {sum(1 for e in exported if e['written'])} pages written to {pages_dir}")
    print("wrote", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
