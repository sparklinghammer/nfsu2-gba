r"""Which page can a bare object wear? An inventory, a coverage and a score.

Section 8cr named the bank's 23 non-car objects by drawing them and paired
19 with a page. Four stayed bare -- 28, a large wedge-nosed vehicle; 63, a
skyscraper with a spire; 66, a fountain monument; 76, a flat square plate
(since found to be the menus' map of a track: section 8ff) --
and sections 8cz to 8dl showed that the game as shipped draws none of them.
This asks the remaining question from the other side: is there a page in
the cartridge they could wear at all? (Model spec section 8dn.)

Three things are computed, none of them by eye.

``the inventory``
    Every asset of the directory at least 60 texels each way, and what names
    it: the car table, the opponent table, the traffic table, a scenery
    placement, the part table's placements, the storage flag of a sprite,
    one instruction of a car menu, or -- for the prop sheet only --
    inspection. A page nothing names would be a candidate. There is none.

``the coverage``
    The share of a page that lies inside an object's UV faces. An object
    that covers nearly all of a page needs a page of its own; a page whose
    owner covers nearly all of it has no art left over for another object.

``the seam score``
    Where an object's UV faces end, the right page tends to change colour.
    The score is how often the palette index changes across a face's edge,
    over how often it changes anywhere on the page at that distance. It has
    a control and the control limits it: the eight traffic vehicles each
    rank their own page first of fourteen, and the four landmarks and the
    question mark do not -- their pages are photographs, with detail
    everywhere. So the score speaks for object 28, a vehicle, and for
    nothing else here.

``--sheets DIR`` draws each bare object wearing each of the fourteen mesh
pages, with its UV faces outlined on the page: a presentation, for looking.

Everything is a static reading of one ROM.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/probe_object_pages.py `
        --rom "baserom.gba" `
        --output output/object_pages.json --sheets output/object_pages
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: neither directory is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import build_car_texture as bct  # noqa: E402
import export_world_objects as world_objects  # noqa: E402
import extract_assets as assets  # noqa: E402
import extract_models as models  # noqa: E402
import read_mesh_namers as namers  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256
LARGE = 60                         # texels each way: the smallest page looked at
UV_ONE = 32768                     # a UV of one page, in the bank's units
BARE = (28, 63, 66, 76)            # named by shape, paired with no page
VEHICLES = range(29, 37)           # the eight traffic vehicles: the score's control
SEAM_REACH = 1.5                   # texels each side of an edge


def is_power_of_two(value: int) -> bool:
    return value > 0 and value & (value - 1) == 0


def large_assets(directory: list[dict], least: int = LARGE) -> list[dict]:
    """The directory's records at least ``least`` texels each way."""
    if least < 1:
        raise ValueError(f"a page is at least one texel each way, not {least}")
    return [r for r in directory if r["width"] >= least and r["height"] >= least]


def part_assets(rom: bytes) -> set[int]:
    """Every asset the part table's placements paste (section 8dg)."""
    table = bct.PLACEMENTS
    end = table["start"] + table["count"] * table["record_size"]
    if end > len(rom):
        raise ValueError("the part placements are outside the image")
    return {struct.unpack_from("<h", rom, table["start"] + k * table["record_size"] + 4)[0]
            for k in range(table["count"])}


def page_owners(rom: bytes) -> dict:
    """What names each large asset of the directory, and which nothing names."""
    directory = assets.read_directory(rom)
    placements = world_objects.read_placements(rom)
    owners: dict[int, dict] = {}

    def own(asset: int, owner: str, basis: str) -> None:
        owners.setdefault(asset, {"owner": owner, "basis": basis})

    for car in models.read_cars(rom):
        own(car["asset_id"], f"car {car['index']}'s atlas", "the car table")
    for row in namers.opponent_table(rom):
        own(row["asset"], f"an opponent's atlas, object {row['object']}",
            "the opponent table")
    for obj, pair in sorted(world_objects.texture_pairs(rom, placements).items()):
        own(pair["asset"], f"object {obj}: {world_objects.SHAPES.get(obj, 'unnamed')}",
            pair["basis"])
    pasted = part_assets(rom)
    placed = {p["asset"] for p in placements}
    for record in directory:
        if record["flag"] == world_objects.SPRITE_FLAG:
            own(record["id"], "a sprite",
                "stored with flag 0x10; " + ("named by a scenery placement"
                                             if record["id"] in placed
                                             else "named by no placement"))
        elif record["id"] in pasted:
            own(record["id"], "a part pasted into a car's atlas",
                "the part table's placements")
    large = large_assets(directory)
    rows = {}
    for record in large:
        found = owners.get(record["id"])
        rows[record["id"]] = {
            "size": [record["width"], record["height"]], "storage": record["storage"],
            "owner": found["owner"] if found else None,
            "basis": found["basis"] if found else None}
    return {"least_texels_each_way": LARGE, "assets": rows,
            "unowned": [asset for asset, row in rows.items() if row["owner"] is None],
            "owned_by_inspection_only": [
                asset for asset, row in rows.items()
                if row["basis"] and row["basis"].startswith("inspection")]}


def mesh_pages(directory: list[dict]) -> list[int]:
    """The pages a world mesh wears: raw, unflagged, a power of two each way."""
    return [r["id"] for r in large_assets(directory)
            if r["storage"] == "raw" and r["flag"] == 0
            and is_power_of_two(r["width"]) and is_power_of_two(r["height"])]


def uv_faces(rom: bytes, obj: dict) -> list[list[tuple[int, int]]]:
    """An object's faces as UV corners, in the bank's units; bad indices dropped."""
    base = models.BANK["uv_data"] + obj["uv_start"] * models.UV_STRIDE
    corners = [struct.unpack_from("<2H", rom, base + k * models.UV_STRIDE)
               for k in range(obj["uv_count"])]
    cursor = models.BANK["uv_indices"] + obj["face_start"] * models.FACE_STRIDE
    faces = []
    for count in models.face_lengths(rom, obj):
        indices = struct.unpack_from(f"<{count}H", rom, cursor)
        cursor += 2 * count
        if all(i < len(corners) for i in indices):
            faces.append([corners[i] for i in indices])
    return faces


def uv_mask(faces: list, width: int, height: int) -> bytearray:
    """One byte a texel: 1 where the texel's centre lies inside a face."""
    if width < 1 or height < 1:
        raise ValueError(f"a page of {width} x {height} texels")
    covered = bytearray(width * height)
    for face in faces:
        if len(face) < 3:
            raise ValueError(f"a face of {len(face)} corners")
        points = [(u / UV_ONE * width, v / UV_ONE * height) for u, v in face]
        rows = [p[1] for p in points]
        for y in range(max(0, int(min(rows))), min(height, int(max(rows)) + 1)):
            centre = y + 0.5
            crossings = []
            for k, (x0, y0) in enumerate(points):
                x1, y1 = points[(k + 1) % len(points)]
                if (y0 <= centre < y1) or (y1 <= centre < y0):
                    crossings.append(x0 + (centre - y0) * (x1 - x0) / (y1 - y0))
            crossings.sort()
            for k in range(0, len(crossings) - 1, 2):
                first = max(0, int(crossings[k] + 0.5))
                last = min(width, int(crossings[k + 1] + 0.5))
                covered[y * width + first:y * width + last] = b"\x01" * max(0, last - first)
    return covered


def shares(mask: bytearray, width: int, height: int) -> dict:
    """The covered share of a page and of its four quarters, in per cent."""
    if len(mask) != width * height or not mask:
        raise ValueError("the mask is not the page's")

    def of(x0, x1, y0, y1):
        cells = [mask[y * width + x] for y in range(y0, y1) for x in range(x0, x1)]
        return round(100 * sum(cells) / len(cells)) if cells else 0

    half_w, half_h = width // 2, height // 2
    return {"page": of(0, width, 0, height),
            "quarters": [of(0, half_w, 0, half_h), of(half_w, width, 0, half_h),
                         of(0, half_w, half_h, height), of(half_w, width, half_h, height)]}


def uv_edges(faces: list) -> set:
    """The distinct edges of an object's UV faces, each once."""
    edges = set()
    for face in faces:
        for k, a in enumerate(face):
            b = face[(k + 1) % len(face)]
            if a != b:
                edges.add((min(a, b), max(a, b)))
    return edges


def seam_score(pixels: bytes, width: int, height: int, edges: set,
               reach: float = SEAM_REACH) -> float | None:
    """How often the index changes across the edges, over the page's own rate.

    Above one, the page changes more under the edges than elsewhere. None
    when no edge has a sample inside the page, or the page never changes.
    """
    if len(pixels) != width * height:
        raise ValueError(f"{len(pixels)} texels for a page of {width} x {height}")

    def at(x: float, y: float) -> int:
        return pixels[min(max(int(y), 0), height - 1) * width
                      + min(max(int(x), 0), width - 1)]

    def changes(x: float, y: float, nx: float, ny: float) -> int:
        return at(x + nx * reach, y + ny * reach) != at(x - nx * reach, y - ny * reach)

    total = count = 0
    for (u0, v0), (u1, v1) in sorted(edges):
        x0, y0 = u0 / UV_ONE * width, v0 / UV_ONE * height
        x1, y1 = u1 / UV_ONE * width, v1 / UV_ONE * height
        length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        if length < 2:
            continue
        nx, ny = -(y1 - y0) / length, (x1 - x0) / length
        for k in range(1, int(length)):
            x, y = x0 + (x1 - x0) * k / length, y0 + (y1 - y0) * k / length
            # the page's own border is no seam
            if reach < x < width - reach and reach < y < height - reach:
                total += changes(x, y, nx, ny)
                count += 1
    base = samples = 0
    for y in range(2, height - 2, 3):
        for x in range(2, width - 2, 3):
            base += changes(x, y, 1, 0) + changes(x, y, 0, 1)
            samples += 2
    if not count or not base:
        return None
    return (total / count) / (base / samples)


def rank_pages(rom: bytes, directory: list[dict], obj: dict, pages: list[int]) -> list:
    """Candidate pages for one object, best seam score first."""
    edges = uv_edges(uv_faces(rom, obj))
    scored = []
    for asset in pages:
        record = directory[asset]
        score = seam_score(assets.read_pixels(rom, record), record["width"],
                           record["height"], edges)
        if score is not None:
            scored.append((asset, round(score, 3)))
    return sorted(scored, key=lambda row: (-row[1], row[0]))


def seam_control(rom: bytes, directory: list[dict], objects: list[dict],
                 pairs: dict[int, dict], pages: list[int]) -> dict:
    """The score against every pairing already known: where it can be trusted."""
    rows = {}
    for index, pair in sorted(pairs.items()):
        if pair["asset"] not in pages or pair["basis"].startswith("inspection"):
            continue
        ranked = rank_pages(rom, directory, objects[index], pages)
        order = [asset for asset, _ in ranked]
        scores = dict(ranked)
        rows[index] = {
            "page": pair["asset"],
            "rank": order.index(pair["asset"]) + 1 if pair["asset"] in order else None,
            "score": scores.get(pair["asset"]),
            "best_other": next(((a, s) for a, s in ranked if a != pair["asset"]), None)}
    vehicles = [rows[k] for k in rows if k in VEHICLES]
    others = [rows[k] for k in rows if k not in VEHICLES]
    return {"pairs": rows,
            "vehicles_ranked_first": sum(1 for r in vehicles if r["rank"] == 1),
            "vehicles": len(vehicles),
            "others_ranked_first": sum(1 for r in others if r["rank"] == 1),
            "others": len(others),
            "lowest_score_of_a_vehicle_on_its_page": min(
                (r["score"] for r in vehicles), default=None),
            "highest_score_of_a_vehicle_on_another_page": max(
                (r["best_other"][1] for r in vehicles if r["best_other"]), default=None)}


def report(rom: bytes) -> dict:
    """The inventory, the coverage and the score, for the four bare objects."""
    directory = assets.read_directory(rom)
    objects = models.read_objects(rom)
    placements = world_objects.read_placements(rom)
    pairs = world_objects.texture_pairs(rom, placements)
    pages = mesh_pages(directory)
    owners = page_owners(rom)

    covered = {}
    by_page: dict[int, list[int]] = {}
    for index, pair in pairs.items():
        by_page.setdefault(pair["asset"], []).append(index)
    for asset, indices in sorted(by_page.items()):
        record = directory[asset]
        width, height = record["width"], record["height"]
        total = bytearray(width * height)
        for index in indices:
            mask = uv_mask(uv_faces(rom, objects[index]), width, height)
            total = bytearray(a | b for a, b in zip(total, mask))
        covered[asset] = {"objects": sorted(indices), **shares(total, width, height)}

    control = seam_control(rom, directory, objects, pairs, pages)
    bare = {}
    for index in BARE:
        faces = uv_faces(rom, objects[index])
        ranked = rank_pages(rom, directory, objects[index], pages)
        bare[index] = {
            "shape": world_objects.SHAPES[index],
            "faces": len(faces),
            "covers_of_a_square_page": shares(uv_mask(faces, 128, 128), 128, 128),
            "best_pages_by_seam_score": ranked[:4],
            "best_score": ranked[0][1] if ranked else None,
        }
    floor = control["lowest_score_of_a_vehicle_on_its_page"]
    return {
        "inventory": owners,
        "mesh_pages": pages,
        "coverage_of_each_paired_page": covered,
        "seam_control": control,
        "bare_objects": bare,
        "verdict": {
            "large_assets": len(owners["assets"]),
            "large_assets_nothing_names": owners["unowned"],
            "vehicle_28_reaches_a_true_pair_s_score":
                bool(floor is not None and bare[28]["best_score"] is not None
                     and bare[28]["best_score"] >= floor),
        },
        "limits": [
            "A static reading of one ROM; the inventory is the asset directory "
            "only -- a page stored outside it would not be seen.",
            "An owned page could be worn by a second object; the coverage says "
            "how much room that leaves, not that it does not happen.",
            "The seam score ranks a vehicle's own page first for 8 of 8 and a "
            "photographic page first for none: it speaks for object 28 alone.",
            "The prop sheet's owners are an inspection (section 8cr).",
        ],
    }


def draw_sheets(rom: bytes, out_dir: Path, tile: int = 160) -> list[str]:
    """Each bare object on each mesh page: the page with its UV faces, then worn."""
    import extract_world_textures as world
    import render_model_sheet as sheet
    from gba3dkit.ir import Material, Mesh, Node, Primitive, SceneAsset, Texture
    from gba3dkit.png import write_rgba_png

    directory = assets.read_directory(rom)
    objects = models.read_objects(rom)
    pages = mesh_pages(directory)
    palette = world.palette(rom, world.scene_blocks(rom)[2]["palette_at"], world.race_bank(2))
    blank = [(40, 40, 48)] * (tile * tile)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []

    def line(pixels, a, b):
        steps = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1))
        for k in range(steps + 1):
            x = int(round(a[0] + (b[0] - a[0]) * k / steps))
            y = int(round(a[1] + (b[1] - a[1]) * k / steps))
            if 0 <= x < tile and 0 <= y < tile:
                pixels[y * tile + x] = (255, 0, 255)

    for index in BARE:
        obj = objects[index]
        faces = uv_faces(rom, obj)
        built = models.build_object(rom, obj, flip=True)
        lo = [min(p[k] for p in built["positions"]) for k in range(3)]
        hi = [max(p[k] for p in built["positions"]) for k in range(3)]
        centre = tuple((lo[k] + hi[k]) / 2 for k in range(3))
        reach = max(hi[k] - lo[k] for k in range(3)) / 2
        tiles = []
        for start in range(0, len(pages), 7):
            row = pages[start:start + 7]
            flat, worn = [], []
            for asset in row:
                record = directory[asset]
                width, height = record["width"], record["height"]
                pixels = assets.read_pixels(rom, record)
                scale = min(tile / width, tile / height)
                page = list(blank)
                for y in range(int(height * scale)):
                    for x in range(int(width * scale)):
                        page[y * tile + x] = tuple(
                            palette[pixels[int(y / scale) * width + int(x / scale)]][:3])
                for face in faces:
                    corners = [(u / UV_ONE * width * scale, v / UV_ONE * height * scale)
                               for u, v in face]
                    for k, corner in enumerate(corners):
                        line(page, corner, corners[(k + 1) % len(corners)])
                sheet.stamp_number(page, tile, asset)
                flat.append(page)
                scene = SceneAsset(
                    name="worn",
                    textures=[Texture(name="page", width=width, height=height,
                                      rgba=world_objects.rgba_of(pixels, palette, False),
                                      extras={})],
                    materials=[Material(name="page", base_color_texture=0,
                                        double_sided=True, unlit=True)],
                    meshes=[Mesh(name="worn", primitives=[Primitive(
                        positions=built["positions"], indices=built["triangles"],
                        texcoords0=built["uvs"], material=0)])],
                    nodes=[Node(name="worn", mesh=0)], roots=[0], extras={})
                worn.append(sheet.render_asset(scene, tile, 35.0, 20.0, centre, reach))
            tiles += flat + [blank] * (7 - len(row)) + worn + [blank] * (7 - len(row))
        width, height, rgba = sheet.build_sheet(tiles, tile, 7)
        path = out_dir / f"object{index:02d}_on_every_mesh_page.png"
        write_rgba_png(path, width, height, rgba)
        written.append(path.name)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--sheets", type=Path,
                        help="a directory for the looking sheets, one a bare object")
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch: {digest}")
    found = {"rom_sha256": digest, **report(rom)}
    if args.sheets:
        found["sheets"] = draw_sheets(rom, args.sheets)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
        print("wrote", args.output)
    verdict, control = found["verdict"], found["seam_control"]
    print(f"large assets: {verdict['large_assets']}; named by nothing: "
          f"{verdict['large_assets_nothing_names']}; by inspection only: "
          f"{found['inventory']['owned_by_inspection_only']}")
    print(f"seam control: vehicles {control['vehicles_ranked_first']} of "
          f"{control['vehicles']} first, others {control['others_ranked_first']} of "
          f"{control['others']}; a vehicle on its page scores at least "
          f"{control['lowest_score_of_a_vehicle_on_its_page']}")
    for index, row in found["bare_objects"].items():
        print(f"object {index}: covers {row['covers_of_a_square_page']['page']}% of a "
              f"page; best by seams {row['best_pages_by_seam_score'][:2]}")
    for asset, row in found["coverage_of_each_paired_page"].items():
        print(f"page {asset}: objects {row['objects']} cover {row['page']}%, "
              f"quarters {row['quarters']}")
    return 0 if not verdict["large_assets_nothing_names"] else 1


if __name__ == "__main__":
    sys.exit(main())
