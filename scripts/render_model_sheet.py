r"""Render objects of the model bank into a contact sheet, to be LOOKED at.

Twenty-three of the bank's 78 objects had no decoded role. Their bounding
boxes suggest what they are, and a bounding box is exactly the kind of
criterion this project has been burned by: the way to know what a mesh is,
is to draw it. This draws them, with nothing but the standard library and
the kit's PNG writer -- PIL is not installed on this machine, and Blender is
too heavy an instrument for "what shape is object 37".

Each object gets one tile: an orthographic three-quarter view, flat-shaded
per triangle from its own normal, z-buffered, two-sided so that a reversed
winding still shows. With ``--textured`` the tile is drawn with the texture
the manifest pairs with the object, sampled nearest-neighbour, which is what
tells a traffic van from a box.

This is a PRESENTATION preview. The view, the light and the scale per tile
are choices made here, not recovered data; every tile is scaled to fit, so
sizes are NOT comparable between tiles -- the label carries the native
bounding box for that.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/render_model_sheet.py `
        --rom "baserom.gba" `
        --objects 28-42,62-67,76,77 --output output/model_sheet.png
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: neither directory is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import extract_models as models  # noqa: E402
from gba3dkit.png import write_rgba_png  # noqa: E402

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"
BACKGROUND = (236, 236, 232)
BASE = (120, 150, 196)
LIGHT = (0.45, 0.80, 0.40)

# A 3x5 digit font, so a tile can carry its object number without a font
# library. Each glyph is five rows of three bits.
DIGITS = {
    "0": (7, 5, 5, 5, 7), "1": (2, 6, 2, 2, 7), "2": (7, 1, 7, 4, 7),
    "3": (7, 1, 7, 1, 7), "4": (5, 5, 7, 1, 1), "5": (7, 4, 7, 1, 7),
    "6": (7, 4, 7, 5, 7), "7": (7, 1, 1, 1, 1), "8": (7, 5, 7, 5, 7),
    "9": (7, 5, 7, 1, 7),
}


def parse_objects(spec: str, count: int) -> list[int]:
    """``28-42,62-67,76`` as a sorted list, refusing anything out of range."""
    picked: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo_text, hi_text = part.split("-", 1)
            lo, hi = int(lo_text), int(hi_text)
        else:
            lo = hi = int(part)
        if lo > hi or lo < 0 or hi >= count:
            raise ValueError(f"object range {part!r} is outside 0..{count - 1}")
        picked.update(range(lo, hi + 1))
    if not picked:
        raise ValueError("no object selected")
    return sorted(picked)


def rotate(point, yaw: float, pitch: float):
    """Yaw about the vertical, then pitch toward the viewer."""
    x, y, z = point
    cy, sy = math.cos(yaw), math.sin(yaw)
    x, z = x * cy + z * sy, -x * sy + z * cy
    cp, sp = math.cos(pitch), math.sin(pitch)
    y, z = y * cp - z * sp, y * sp + z * cp
    return x, y, z


def draw_triangle(pixels, depth, size, a, b, c, colour) -> int:
    """Fill one screen triangle through the z-buffer; returns pixels written.

    ``a``, ``b`` and ``c`` are (x, y, z) with z growing TOWARD the viewer. A
    triangle of zero area writes nothing.
    """
    area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
    if abs(area) < 1e-9:
        return 0
    x0 = max(0, int(math.floor(min(a[0], b[0], c[0]))))
    x1 = min(size - 1, int(math.ceil(max(a[0], b[0], c[0]))))
    y0 = max(0, int(math.floor(min(a[1], b[1], c[1]))))
    y1 = min(size - 1, int(math.ceil(max(a[1], b[1], c[1]))))
    written = 0
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            px, py = x + 0.5, y + 0.5
            w0 = ((b[0] - px) * (c[1] - py) - (c[0] - px) * (b[1] - py)) / area
            w1 = ((c[0] - px) * (a[1] - py) - (a[0] - px) * (c[1] - py)) / area
            w2 = 1.0 - w0 - w1
            if w0 < 0 or w1 < 0 or w2 < 0:
                continue
            z = w0 * a[2] + w1 * b[2] + w2 * c[2]
            slot = y * size + x
            if z > depth[slot]:
                value = colour(w0, w1, w2) if callable(colour) else colour
                if value is None:
                    continue          # a transparent texel leaves no mark
                depth[slot] = z
                pixels[slot] = value
                written += 1
    return written


def render_tile(built: dict, size: int, yaw: float, pitch: float,
                texture=None) -> list:
    """One object, fitted to a ``size`` x ``size`` tile."""
    pixels = [BACKGROUND] * (size * size)
    depth = [-1e30] * (size * size)
    positions = [rotate(p, yaw, pitch) for p in built["positions"]]
    if not positions:
        return pixels
    xs = [p[0] for p in positions]
    ys = [p[1] for p in positions]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
    scale = (size - 24) / span
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    screen = [((p[0] - cx) * scale + size / 2,
               size / 2 - (p[1] - cy) * scale, p[2]) for p in positions]
    norm = math.sqrt(sum(v * v for v in LIGHT))
    light = tuple(v / norm for v in LIGHT)
    tris = built["triangles"]
    uvs = built.get("uvs") or []
    for i in range(0, len(tris) - 2, 3):
        ia, ib, ic = tris[i], tris[i + 1], tris[i + 2]
        pa, pb, pc = positions[ia], positions[ib], positions[ic]
        ux, uy, uz = (pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2])
        vx, vy, vz = (pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2])
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        length = math.sqrt(nx * nx + ny * ny + nz * nz)
        if length < 1e-9:
            continue
        # Two-sided: a mesh whose winding is reversed must still be visible.
        lambert = abs((nx * light[0] + ny * light[1] + nz * light[2]) / length)
        shade = 0.35 + 0.65 * lambert
        if texture is not None and uvs:
            width, height, rgba = texture
            ta, tb, tc = uvs[ia], uvs[ib], uvs[ic]

            def colour(w0, w1, w2, ta=ta, tb=tb, tc=tc, shade=shade):
                u = w0 * ta[0] + w1 * tb[0] + w2 * tc[0]
                v = w0 * ta[1] + w1 * tb[1] + w2 * tc[1]
                tx = min(width - 1, max(0, int(u * width)))
                ty = min(height - 1, max(0, int(v * height)))
                at = (ty * width + tx) * 4
                return tuple(min(255, int(rgba[at + k] * (0.55 + 0.45 * shade)))
                             for k in range(3))
        else:
            colour = tuple(int(c * shade) for c in BASE)
        draw_triangle(pixels, depth, size, screen[ia], screen[ib], screen[ic],
                      colour)
    return pixels


def quaternion_rotate(q, point):
    """Rotate a point by a unit quaternion (x, y, z, w)."""
    qx, qy, qz, qw = q
    x, y, z = point
    # t = 2 * cross(q.xyz, p); p' = p + w * t + cross(q.xyz, t)
    tx = 2 * (qy * z - qz * y)
    ty = 2 * (qz * x - qx * z)
    tz = 2 * (qx * y - qy * x)
    return (x + qw * tx + (qy * tz - qz * ty),
            y + qw * ty + (qz * tx - qx * tz),
            z + qw * tz + (qx * ty - qy * tx))


def render_asset(asset, size: int, yaw: float, pitch: float,
                 centre=None, reach: float | None = None) -> list:
    """Draw a whole SceneAsset -- every node, mesh and textured primitive.

    The same orthographic three-quarter view as a tile, over a scene: node
    translations and rotations are applied, a tiling texture wraps, and a
    texel whose alpha is below one half leaves no mark. A face is seen from
    its front only, unless its material shows both. With ``centre`` and
    ``reach`` only the triangles near that point are drawn, at that zoom.
    """
    pixels = [BACKGROUND] * (size * size)
    depth = [-1e30] * (size * size)
    pieces = []
    lo = [1e30, 1e30, 1e30]
    hi = [-1e30, -1e30, -1e30]
    for node in asset.nodes:
        if node.mesh is None:
            continue
        for primitive in asset.meshes[node.mesh].primitives:
            points = []
            for p in primitive.positions:
                if node.rotation is not None:
                    p = quaternion_rotate(node.rotation, p)
                if node.translation is not None:
                    p = (p[0] + node.translation[0], p[1] + node.translation[1],
                         p[2] + node.translation[2])
                points.append(p)
                for k in range(3):
                    lo[k] = min(lo[k], p[k])
                    hi[k] = max(hi[k], p[k])
            pieces.append((primitive, points))
    if not pieces:
        return pixels
    if centre is None:
        centre = tuple((lo[k] + hi[k]) / 2 for k in range(3))
    if reach is None:
        reach = max(hi[0] - lo[0], hi[2] - lo[2]) / 2 or 1.0
    scale = size / (2.3 * reach)

    def project(p):
        x, y, z = rotate((p[0] - centre[0], p[1] - centre[1],
                          p[2] - centre[2]), yaw, pitch)
        return (x * scale + size / 2, size / 2 - y * scale, z)

    norm = math.sqrt(sum(v * v for v in LIGHT))
    light = tuple(v / norm for v in LIGHT)
    for primitive, points in pieces:
        material = (asset.materials[primitive.material]
                    if primitive.material is not None else None)
        texture = None
        if material is not None and material.base_color_texture is not None:
            texture = asset.textures[material.base_color_texture]
        uvs = primitive.texcoords0 or []
        idx = primitive.indices
        for i in range(0, len(idx) - 2, 3):
            a, b, c = idx[i], idx[i + 1], idx[i + 2]
            pa, pb, pc = points[a], points[b], points[c]
            if all(abs(p[0] - centre[0]) > reach or abs(p[2] - centre[2]) > reach
                   for p in (pa, pb, pc)):
                continue
            ux, uy, uz = pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]
            vx, vy, vz = pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2]
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            length = math.sqrt(nx * nx + ny * ny + nz * nz)
            if length < 1e-12:
                continue
            if material is not None and not material.double_sided and \
                    rotate((nx, ny, nz), yaw, pitch)[2] <= 0:
                continue
            lambert = abs((nx * light[0] + ny * light[1] + nz * light[2]) / length)
            shade = 0.55 + 0.45 * lambert
            if texture is not None and uvs:
                ta, tb, tc = uvs[a], uvs[b], uvs[c]
                width, height, rgba = texture.width, texture.height, texture.rgba
                wrap = texture.repeat

                def colour(w0, w1, w2, ta=ta, tb=tb, tc=tc, shade=shade,
                           width=width, height=height, rgba=rgba, wrap=wrap):
                    u = w0 * ta[0] + w1 * tb[0] + w2 * tc[0]
                    v = w0 * ta[1] + w1 * tb[1] + w2 * tc[1]
                    if wrap:
                        u, v = u % 1.0, v % 1.0
                    tx = min(width - 1, max(0, int(u * width)))
                    ty = min(height - 1, max(0, int(v * height)))
                    at = (ty * width + tx) * 4
                    if rgba[at + 3] < 128:
                        return None
                    return (int(rgba[at] * shade), int(rgba[at + 1] * shade),
                            int(rgba[at + 2] * shade))
            else:
                colour = tuple(int(c * shade) for c in BASE)
            draw_triangle(pixels, depth, size, project(pa), project(pb),
                          project(pc), colour)
    return pixels


def stamp_number(pixels: list, size: int, number: int) -> None:
    """The object's index in the tile's top-left corner, 2x scaled."""
    x0 = 4
    for char in str(number):
        glyph = DIGITS[char]
        for row, bits in enumerate(glyph):
            for col in range(3):
                if bits & (4 >> col):
                    for dy in range(2):
                        for dx in range(2):
                            px, py = x0 + col * 2 + dx, 4 + row * 2 + dy
                            pixels[py * size + px] = (20, 20, 20)
        x0 += 8


def build_sheet(tiles: list[list], size: int, columns: int):
    """Tiles laid out row-major into one RGBA buffer."""
    rows = (len(tiles) + columns - 1) // columns
    width, height = columns * size, rows * size
    sheet = bytearray(bytes(BACKGROUND + (255,)) * (width * height))
    for index, tile in enumerate(tiles):
        ox, oy = (index % columns) * size, (index // columns) * size
        for y in range(size):
            row = bytearray()
            for x in range(size):
                row += bytes(tile[y * size + x]) + b"\xff"
            at = ((oy + y) * width + ox) * 4
            sheet[at:at + size * 4] = row
    return width, height, bytes(sheet)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--objects", required=True,
                        help="e.g. 28-42,62-67,76,77")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--tile", type=int, default=220)
    parser.add_argument("--columns", type=int, default=6)
    parser.add_argument("--yaw", type=float, default=35.0)
    parser.add_argument("--pitch", type=float, default=20.0)
    parser.add_argument("--textured", action="store_true",
                        help="wear the page export_world_objects pairs with "
                             "each object, where it pairs one")
    args = parser.parse_args(argv)

    import hashlib
    rom = args.rom.read_bytes()
    if hashlib.sha256(rom).hexdigest() != ROM_SHA256:
        raise SystemExit("ROM hash mismatch")
    objects = models.read_objects(rom)
    wanted = parse_objects(args.objects, len(objects))

    textures: dict[int, tuple] = {}
    if args.textured:
        import extract_assets
        import extract_world_textures
        import export_world_objects as world_objects
        import game_pictures
        directory = extract_assets.read_directory(rom)
        places = game_pictures.world_palettes(rom)
        pairs = world_objects.texture_pairs(
            rom, world_objects.read_placements(rom))
        for index, pair in pairs.items():
            record = directory[pair["asset"]]
            pixels = extract_assets.read_pixels(rom, record)
            palette = extract_world_textures.palette(rom, places[pair["asset"]])
            textures[index] = (record["width"], record["height"],
                               world_objects.rgba_of(pixels, palette, False))

    tiles = []
    for index in wanted:
        built = models.build_object(rom, objects[index], flip=True)
        tile = render_tile(built, args.tile, math.radians(args.yaw),
                           math.radians(args.pitch),
                           texture=textures.get(index))
        stamp_number(tile, args.tile, index)
        tiles.append(tile)
        native = objects[index]
        print(f"object {index:2d}: {native['vertex_count']:3d} vertices, "
              f"{native['face_count']:3d} faces")
    width, height, rgba = build_sheet(tiles, args.tile, args.columns)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_rgba_png(str(args.output), width, height, rgba)
    print(f"wrote {args.output}, {width} x {height}, {len(tiles)} tiles")
    return 0


if __name__ == "__main__":
    sys.exit(main())
