#!/usr/bin/env python3
"""Decode NFSU2's screen layouts: the 20-byte items a scene draws its 2D with.

A scene descriptor's ``+0x2C`` and ``+0x30`` are a pair: group headers over an
array of 20-byte **items**. Each item places one picture on the screen, and a
group is one screen's worth of them -- the race HUD, the garage's panels.

What an item is, and how much of it is proven:

===========  =====================================================  ==========
offset       meaning                                                evidence
===========  =====================================================  ==========
``+0x00``    x on screen, u16                                       runtime
``+0x02``    y on screen, s16                                       runtime
``+0x04``    the **first** picture of a run, indexing the scene's    runtime
             ``+0x24`` directory; the runtime adds the value the
             widget displays, so this is a base and not the
             picture drawn (see the model spec, section 8x)
``+0x06``    the first tile this item draws from, counted in        284/284
             32-byte tiles from the group's own start
``+0x08``    four bytes, zero in the cartridge: a runtime slot      284/284
``+0x0C``    the item's index within its group                      284/284
``+0x0D``    the GBA's own OBJ shape-and-size code for the          251/251
             picture's width and height
``+0x0E``    zero                                                   284/284
``+0x0F``    a byte, nine values in scene 0; unread                 --
``+0x10``    a byte, eight values; unread                           --
``+0x11``    the **colour depth**: ``0xFF`` means eight bits per     251/251
             pixel, anything else four. The consumer at
             ``0x08145DF4`` reads it, and it agrees with the
             picture's own ``+0x22`` on every item this path draws
``+0x12``    a byte, 0 to 6; unread                                 --
``+0x13``    zero                                                   284/284
===========  =====================================================  ==========

The consumer is **ROM 0x08145DF4**, fifteen callers. Over its whole extent it
loads ``+0x00``, ``+0x02``, ``+0x04``, ``+0x06``, ``+0x0D`` and ``+0x11`` and
**never** ``+0x0F``, ``+0x10`` or ``+0x12`` -- which bounds those three to
this path absolutely, where patching could only bound them to a screen. It
writes through a sprite library at ``0x08144C00``-``0x08145800`` into an OAM
shadow whose slot 0 is ``0x03006730``.

The object's **palette bank** is not in the item at all: the consumer sets it
from ``+0x11``, then overwrites it from the **picture record's ``+0x20``**,
and the second write wins.

``+0x06`` is literally the object's character name: at the garage the six
live objects' OAM tile numbers are this field plus **512**, one single base,
and 512 is the first object tile the hardware fetches in a bitmap mode.

``+0x0F`` and ``+0x12`` change nothing on two garage screens under a zero
fill *or* a ``0xFF`` one. The ``+0x10``/``+0x11`` pair, swept over eighteen
values, moves the object's palette bank only when ``+0x11`` is ``0xFF`` --
a sentinel, not a bank.

The counts are over scenes 0 and 4 together, the only two the cartridge gives
different pointers; scenes 1 to 3 repeat scene 0's.

**The hardware is visible in the data.** ``+0x0D`` is not an invented size
code: it is shape * 4 + size as the GBA's OAM defines it, and the picture's
own width and height in the directory determine it with nothing left over.
Where a picture is *not* a legal sprite size -- scene 4 carries 240x160 and
96x8 ones -- the rule does not apply and this tool says so rather than
forcing it.

The picture directory is the same 36-byte record this project already decoded
for walls: ``+0x00`` its own index, ``+0x08`` an offset into the scene's
``+0x10`` pixel blob, ``+0x0C`` width, ``+0x0E`` height, ``+0x1E``/``+0x1F``
their logarithms. Its record count is not assumed: it is the distance from
``+0x24`` to ``+0x2C`` divided by 36, which is 155 for scene 0 and **226** for
scene 4.

``+0x22`` of that record is **40 divided by the picture's bits per pixel**:
10 for a four-bit picture, 5 for an eight-bit one. It was not guessed from
the byte's look but *derived*: the step of ``+0x06`` over each item divided
by the picture's tile count gives 1 or 2, and ``+0x22`` times that is 10 on
all 48 pictures where the step is unambiguous. With the depth in hand the
running total is exact on every item of both scenes, where counting plain
tiles had failed on 35 of scene 4's.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/extract_screen_layout.py `
        --rom "baserom.gba" `
        --output out/screen_layout.json

Add ``--scene 4`` for the garage, ``--check`` to re-prove the shares above and
exit non-zero if any of them has moved.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path


from gba3dkit.png import write_rgba_png  # noqa: E402

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

SCENE_TABLE = 0x786A58
SCENE_STRIDE = 0x68
SCENE_COUNT = 5

# the descriptor fields this tool uses
AT_PALETTE = 0x04
AT_BLOB = 0x10
AT_DIRECTORY = 0x24
AT_GROUPS = 0x2C
AT_ITEMS = 0x30

DIR_RECORD = 36
ITEM_RECORD = 20
GROUP_RECORD = 8

# The GBA's OBJ shape-and-size table: shape * 4 + size -> (width, height).
OBJ_SIZE = {
    0: (8, 8), 1: (16, 16), 2: (32, 32), 3: (64, 64),
    4: (16, 8), 5: (32, 8), 6: (32, 16), 7: (64, 32),
    8: (8, 16), 9: (8, 32), 10: (16, 32), 11: (32, 64),
}
OBJ_CODE = {wh: code for code, wh in OBJ_SIZE.items()}

SCREEN_W, SCREEN_H = 240, 160


def rom_offset(pointer: int) -> int:
    """A cartridge pointer as an offset into the file."""
    return pointer & 0x1FFFFFF


def descriptor(rom: bytes, scene: int) -> dict[str, int]:
    if not 0 <= scene < SCENE_COUNT:
        raise SystemExit(f"scene must be 0..{SCENE_COUNT - 1}")
    at = SCENE_TABLE + scene * SCENE_STRIDE
    return {name: rom_offset(struct.unpack_from("<I", rom, at + off)[0])
            for name, off in (("blob", AT_BLOB), ("directory", AT_DIRECTORY),
                              ("groups", AT_GROUPS), ("items", AT_ITEMS),
                              ("palette", AT_PALETTE))}


def pictures(rom: bytes, desc: dict[str, int]) -> list[dict[str, int]]:
    """The scene's picture directory, its length taken from its extent."""
    span = desc["groups"] - desc["directory"]
    if span <= 0 or span % DIR_RECORD:
        raise SystemExit(f"the directory's extent, {span} bytes, is not a "
                         f"whole number of {DIR_RECORD}-byte records")
    out = []
    for k in range(span // DIR_RECORD):
        at = desc["directory"] + k * DIR_RECORD
        out.append({
            "index": struct.unpack_from("<H", rom, at)[0],
            "data_at": desc["blob"] + struct.unpack_from("<I", rom, at + 8)[0],
            "width": struct.unpack_from("<H", rom, at + 0x0C)[0],
            "height": struct.unpack_from("<H", rom, at + 0x0E)[0],
            "log2_width": rom[at + 0x1E],
            "log2_height": rom[at + 0x1F],
            # 40 / bits per pixel: 10 for four-bit, 5 for eight-bit
            "palette_bank": struct.unpack_from("<H", rom, at + 0x20)[0],
            "depth_divisor": rom[at + 0x22],
            "bits_per_pixel": (40 // rom[at + 0x22]) if rom[at + 0x22] else None,
        })
    return out


def groups(rom: bytes, desc: dict[str, int], limit: int = 64
           ) -> list[dict[str, int]]:
    """Group headers, read until their running total stops growing.

    A header is {s16 x; s16 y; u16 first; u16 count}: the first two are the
    group's **origin**, which the consumer at 0x08145DF4 adds to every item's
    own position, and they are (0, 0) in both scenes -- which is why an
    earlier reading of this project called that word padding.

    ``first + count`` of one header is ``first`` of the next. Some groups are
    empty, so an empty one is not the end: the end is where ``first`` stops
    agreeing with the running total.

    A group holds at most 48 items: the prelude at 0x08146070 allocates for
    exactly that many. The largest in the cartridge has 44.
    """
    out, total = [], 0
    for k in range(limit):
        at = desc["groups"] + k * GROUP_RECORD
        ox, oy, first, count = struct.unpack_from("<hhHH", rom, at)
        if first != total:
            break
        out.append({"index": k, "origin_x": ox, "origin_y": oy,
                    "first": first, "count": count})
        total = first + count
    while out and out[-1]["count"] == 0:
        out.pop()
    return out


def items(rom: bytes, desc: dict[str, int], count: int
          ) -> list[dict[str, int]]:
    out = []
    for i in range(count):
        at = desc["items"] + i * ITEM_RECORD
        x, y, picture, tile = struct.unpack_from("<HhHH", rom, at)
        runtime_slot = struct.unpack_from("<I", rom, at + 8)[0]
        out.append({
            "index": i, "x": x, "y": y, "picture_base": picture,
            "first_tile": tile, "runtime_slot": runtime_slot,
            "index_in_group": rom[at + 0x0C], "obj_size_code": rom[at + 0x0D],
            # the tail, by byte: reading +0x0E and +0x10 as halfwords hid it
            "pad_0x0E": rom[at + 0x0E], "byte_0x0F": rom[at + 0x0F],
            "byte_0x10": rom[at + 0x10],
            # 0xFF means eight bits per pixel, anything else four
            "eight_bit": rom[at + 0x11] == 0xFF, "byte_0x11": rom[at + 0x11],
            "byte_0x12": rom[at + 0x12], "pad_0x13": rom[at + 0x13],
        })
    return out


def layout(rom: bytes, scene: int) -> dict:
    desc = descriptor(rom, scene)
    pics = pictures(rom, desc)
    gs = groups(rom, desc)
    if not gs:
        raise SystemExit(f"scene {scene} has no group headers at "
                         f"{desc['groups']:#09x}")
    total = gs[-1]["first"] + gs[-1]["count"]
    its = items(rom, desc, total)

    for it in its:
        k = it["picture_base"]
        p = pics[k] if k < len(pics) else None
        it["width"] = p["width"] if p else None
        it["height"] = p["height"] if p else None
        it["tiles"] = ((p["width"] // 8) * (p["height"] // 8)) if p else None
        # what the picture costs in 32-byte tiles at its own depth
        it["tiles_32"] = (it["tiles"] * 10 // p["depth_divisor"]
                          if p and p["depth_divisor"] else None)
        it["bits_per_pixel"] = p["bits_per_pixel"] if p else None
        it["palette_bank"] = p["palette_bank"] if p else None
        # the item and the picture each carry the depth; they must agree
        it["depth_agrees"] = bool(
            p and (p["depth_divisor"] == 5) == it["eight_bit"])
        it["legal_sprite"] = bool(p and (p["width"], p["height"]) in OBJ_CODE)
        it["obj_size_agrees"] = bool(
            it["legal_sprite"]
            and OBJ_CODE[(p["width"], p["height"])] == it["obj_size_code"])
        it["on_screen"] = bool(
            p and 0 <= it["x"] and it["x"] + p["width"] <= SCREEN_W + 32
            and -32 <= it["y"] and it["y"] + p["height"] <= SCREEN_H + 32)
        # the slot its object takes: the consumer counts DOWN from 48
        it["oam_slot"] = None

    for g in gs:
        g["items"] = [it["index"]
                      for it in its[g["first"]:g["first"] + g["count"]]]
        g["fits_48_slots"] = g["count"] <= 48
        for n, i in enumerate(g["items"]):
            its[i]["oam_slot"] = 48 - n
    return {"scene": scene,
            "descriptor": {k: f"{v:#09x}" for k, v in desc.items()},
            "pictures": len(pics), "groups": gs, "items": its}


def check(rom: bytes) -> int:
    """Re-prove every share this module's docstring quotes."""
    bad = 0
    obj_hit = obj_tot = slot = idx = pad = 0
    for scene in (0, 4):
        out = layout(rom, scene)
        its = out["items"]
        for g in out["groups"]:
            run = 0
            for i in g["items"]:
                it = its[i]
                if it["first_tile"] != run:
                    bad += 1
                    print(f"  scene {scene} item {i}: +0x06 is "
                          f"{it['first_tile']}, the running tile count is "
                          f"{run}")
                run += it["tiles_32"] or 0
                if it["index_in_group"] != i - g["first"]:
                    bad += 1
            idx += g["count"]
        for it in its:
            slot += it["runtime_slot"] == 0
            pad += it["pad_0x0E"] == 0 and it["pad_0x13"] == 0
            if it["legal_sprite"]:
                obj_tot += 1
                obj_hit += it["obj_size_agrees"]
        big = max(g["count"] for g in out["groups"])
        origins = {(g["origin_x"], g["origin_y"]) for g in out["groups"]}
        print(f"  scene {scene}: {len(its)} items in "
              f"{len(out['groups'])} groups, {out['pictures']} pictures; "
              f"largest group {big} of 48; origins {sorted(origins)}")
        if big > 48:
            bad += 1
    total = idx
    print(f"  +0x0D is the OBJ shape/size code: {obj_hit}/{obj_tot}")
    print(f"  +0x08 is a zero runtime slot: {slot}/{total}")
    print(f"  +0x0E and +0x13 are both zero: {pad}/{total}")
    depth = dtot = 0
    for scene in (0, 4):
        for it in layout(rom, scene)["items"]:
            if it["legal_sprite"]:
                dtot += 1
                depth += it["depth_agrees"]
    print(f"  the item's +0x11 and the picture's +0x22 agree on the depth: "
          f"{depth}/{dtot}")
    if depth != dtot:
        bad += 1
    if obj_hit != obj_tot:
        bad += 1
    if slot != total or pad != total:
        bad += 1
    print("  the running tile count holds in every group"
          if not bad else f"  {bad} disagreements")
    return 1 if bad else 0


def scene_palette(rom: bytes, desc: dict[str, int]) -> list[tuple]:
    """The 256 colours an object can use, from the scene's ``+0x04``.

    Proved at run time: forced to seven different values, an item's palette
    fields never changed object palette memory, which always held the first
    256 entries of this table, bank *b* at entry 16*b*.
    """
    out = []
    for i in range(256):
        c = struct.unpack_from("<H", rom, desc["palette"] + 2 * i)[0]
        out.append((((c & 31) * 255) // 31, (((c >> 5) & 31) * 255) // 31,
                    (((c >> 10) & 31) * 255) // 31))
    return out


def decode_tiles(rom: bytes, pic: dict, cols: int, rows: int) -> list[list]:
    """A picture's GBA tiles, one-dimensionally mapped."""
    step = 32 if pic["bits_per_pixel"] == 4 else 64
    px = [[0] * (cols * 8) for _ in range(rows * 8)]
    for t in range(cols * rows):
        base = pic["data_at"] + t * step
        tx, ty = (t % cols) * 8, (t // cols) * 8
        for y in range(8):
            for x in range(8):
                if pic["bits_per_pixel"] == 4:
                    b = rom[base + y * 4 + x // 2]
                    v = (b & 0xF) if x % 2 == 0 else (b >> 4)
                else:
                    v = rom[base + y * 8 + x]
                px[ty + y][tx + x] = v
    return px


def render(rom: bytes, scene: int, out_dir: Path, scale: int = 2) -> int:
    """Draw every group of a scene as a 240x160 image, from the ROM alone.

    What the pictures are is runtime state the cartridge cannot tell us --
    ``+0x04`` names the first of a run and the engine adds the value a widget
    displays -- so a meter renders at its lowest setting. Everything else
    comes out of the cartridge: position, size, depth, palette bank.
    """
    out = layout(rom, scene)
    desc = descriptor(rom, scene)
    pal = scene_palette(rom, desc)
    pics = pictures(rom, desc)
    out_dir.mkdir(parents=True, exist_ok=True)
    made = 0
    for g in out["groups"]:
        if not g["count"]:
            continue
        px = [(28, 28, 34)] * (SCREEN_W * SCREEN_H)
        odd = []
        for i in g["items"]:
            it = out["items"][i]
            p = pics[it["picture_base"]]
            ow, oh = OBJ_SIZE.get(it["obj_size_code"], (p["width"], p["height"]))
            if (p["width"], p["height"]) != (ow, oh):
                odd.append(i)
            data = decode_tiles(rom, p, ow // 8, oh // 8)
            bank = p["palette_bank"] if p["palette_bank"] < 16 else 0
            x0, y0 = it["x"] + g["origin_x"], it["y"] + g["origin_y"]
            for ry in range(oh):
                for rx in range(ow):
                    v = data[ry][rx]
                    if not v:                   # colour 0 is transparent
                        continue
                    sx, sy = x0 + rx, y0 + ry
                    if 0 <= sx < SCREEN_W and 0 <= sy < SCREEN_H:
                        px[sy * SCREEN_W + sx] = pal[v if p["bits_per_pixel"] == 8
                                                     else bank * 16 + v]
        name = f"scene{scene}_group{g['index']}.png"
        rows = [b"".join(bytes((*px[y * SCREEN_W + x], 255)) * scale for x in range(SCREEN_W))
                for y in range(SCREEN_H) for _ in range(scale)]
        write_rgba_png(out_dir / name, SCREEN_W * scale, SCREEN_H * scale, b"".join(rows))
        made += 1
        note = (f"   {len(odd)} items whose picture is not a sprite size"
                if odd else "")
        print(f"  {name}: {g['count']:2d} items{note}")
    print(f"wrote {made} screens to {out_dir}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", required=True)
    ap.add_argument("--scene", type=int, default=0,
                    help="0 for the race's screens, 4 for the garage's")
    ap.add_argument("--output", help="write the layout as JSON")
    ap.add_argument("--check", action="store_true",
                    help="re-prove the shares and exit non-zero on a change")
    ap.add_argument("--render", metavar="DIR",
                    help="draw this scene's screens as PNGs")
    args = ap.parse_args(argv)

    rom = Path(args.rom).read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        print(f"this is not the ROM this tool was written against\n"
              f"  wanted {ROM_SHA256}\n  got    {digest}", file=sys.stderr)
        return 2

    if args.check:
        return check(rom)
    if args.render:
        return render(rom, args.scene, Path(args.render))

    out = layout(rom, args.scene)
    print(f"scene {args.scene}: {len(out['items'])} items in "
          f"{len(out['groups'])} groups over {out['pictures']} pictures")
    for g in out["groups"]:
        on = sum(1 for i in g["items"] if out["items"][i]["on_screen"])
        print(f"  group {g['index']}: {g['count']:3d} items, "
              f"{on} of them landing on a 240x160 screen")
    if args.output:
        p = Path(args.output)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
