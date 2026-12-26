r"""Export each scene as two maps: the circuit alone, and the circuit dressed.

``circuit``
    What the track itself is made of, and nothing else: the floor of every
    sector, the ceiling where a sector has one, and a wall on every edge
    that names a page -- the buildings. Textured from the world pages.

``complete``
    The same, with the scenery standing in it: the landmark meshes and the
    sprite cards, where the race placements put them.

Both are in ONE frame -- raw world units over 256, (x, -y, -z) -- so either
can be laid over the other or over ``assets/native/track/``'s files.

How a circuit is built, since the two files only make sense with it in mind
(model spec section 8ct collects the evidence):

* There is no track MODEL. A scene is a set of ground SECTORS, each a
  polygon with a floor height per corner, joined by PORTAL edges that name
  the sector across them. It is the sector-and-portal world of a 1990s
  corridor engine, laid out as a city.
* The ROAD is the sectors' floor: one texture page per sector, drawn span by
  span by a software loop. It is not a tilted background layer -- the
  display is in bitmap mode 4, read off DISPCNT, and in that mode BG2 is
  the only background and it is the bitmap itself, so there is no affine
  layer to tilt.
* A BUILDING is not a mesh either. It is a WALL: an edge of a sector that
  names a texture page, with a top and a bottom at each of its two corners.
  Rows of them along the streets are the city.
* Only the scenery is otherwise: a handful of real meshes (the landmarks,
  like the cars and traffic) and flat sprites that turn to the camera
  (lamps, pylons, poles, trees).

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/export_maps.py `
        --rom "baserom.gba" `
        --output assets/native/maps
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: neither directory is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import export_scene_scenery as scenery  # noqa: E402
import extract_assets as assets  # noqa: E402
import extract_models as models  # noqa: E402
import extract_track as track  # noqa: E402
import extract_world_textures as world  # noqa: E402
import render_model_sheet as sheet  # noqa: E402
from gba3dkit.glb import write_glb  # noqa: E402
from gba3dkit.png import write_rgba_png  # noqa: E402
from gba3dkit.glb_validate import validate_glb  # noqa: E402
from gba3dkit.ir import SceneAsset  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256


def merge(base: SceneAsset, extra: SceneAsset, name: str) -> SceneAsset:
    """``extra`` appended to ``base``, with every index moved to match.

    A glTF asset refers to its parts by position: a material to a texture, a
    primitive to a material, a node to a mesh and to its children. Appending
    one asset to another means shifting each of those by how many of that
    part the first asset already holds.
    """
    if base.skins or extra.skins or base.animations or extra.animations:
        raise ValueError("merge handles static scenes only")
    textures = len(base.textures)
    materials = len(base.materials)
    meshes = len(base.meshes)
    nodes = len(base.nodes)
    out = copy.deepcopy(base)
    out.name = name
    add = copy.deepcopy(extra)
    for material in add.materials:
        if material.base_color_texture is not None:
            material.base_color_texture += textures
    for mesh in add.meshes:
        for primitive in mesh.primitives:
            if primitive.material is not None:
                primitive.material += materials
    for node in add.nodes:
        if node.mesh is not None:
            node.mesh += meshes
        node.children = [child + nodes for child in node.children]
    out.textures += add.textures
    out.materials += add.materials
    out.meshes += add.meshes
    out.nodes += add.nodes
    out.roots = list(base.roots) + [root + nodes for root in extra.roots]
    out.extras = dict(base.extras)
    out.extras["scenery"] = dict(extra.extras)
    return out


def write_checked(path: Path, asset: SceneAsset) -> dict:
    asset.validate()
    write_glb(path, asset)
    blob = path.read_bytes()
    report = validate_glb(blob)
    return {"file": path.name, "bytes": len(blob),
            "sha256": hashlib.sha256(blob).hexdigest(),
            "structural_validation_ok": report.valid,
            "structural_errors": report.errors}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--preview", type=Path, default=None,
                        help="also draw each complete map into this folder")
    parser.add_argument("--preview-size", type=int, default=760)
    parser.add_argument("--preview-reach", type=float, default=70.0)
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch: {digest}")

    directory = assets.read_directory(rom)
    objects = models.read_objects(rom)
    scenes = track.scene_pointers(rom)
    placements = scenery.read_scenery(rom)
    blocks = world.scene_blocks(rom)
    args.output.mkdir(parents=True, exist_ok=True)

    report = []
    for scene in scenes:
        n = scene["scene"]
        polys = track.read_scene(rom, scene)
        good = [p for p in polys if "points" in p]
        pages = track.page_table(rom, n)
        circuit, info = track.textured_scene_asset(
            good, pages, f"nfsu2_scene{n}_circuit", digest, track.sectors_of_tracks(rom, n))
        if circuit is None:
            print(f"scene {n}: no textured geometry; skipped")
            continue
        entry = {"scene": n, "sectors": len(good),
                 "pages": len(info["pages"]), "walls": info["walls"],
                 "walls_on_floor_pages": info["walls_on_floor_pages"], "openings": info["openings"],
                 "chains": info["chains"], "arrows": info["arrows"],
                 "faces_without_a_page": info["faces_without_a_page"],
                 "triangles": info["triangles"]}
        entry["circuit"] = write_checked(
            args.output / f"scene{n}_circuit.glb", circuit)

        palette = world.palette(rom, blocks[n]["palette_at"], world.race_bank(n))
        dressing, placed = scenery.build_scene(
            rom, n, polys, placements, directory, objects, palette, digest,
            floor_context=False)
        kinds: dict[str, int] = {}
        for item in placed:
            kinds[item["kind"]] = kinds.get(item["kind"], 0) + 1
        complete = merge(circuit, dressing, f"nfsu2_scene{n}_complete")
        entry["complete"] = write_checked(
            args.output / f"scene{n}_complete.glb", complete)
        entry["scenery"] = kinds
        if args.preview:
            # A picture of each map, because a valid file is not a looked-at
            # one. The view and the light are presentation choices.
            args.preview.mkdir(parents=True, exist_ok=True)
            shots = [("overview", None, None)]
            first = next((i for i in placed if i["kind"] == "landmark"),
                         placed[0] if placed else None)
            if first is not None:
                shots.append(("detail", tuple(first["position"]),
                              args.preview_reach))
            entry["previews"] = []
            for label, centre, reach in shots:
                pixels = sheet.render_asset(
                    complete, args.preview_size, math.radians(35.0),
                    math.radians(38.0), centre=centre, reach=reach)
                rgba = bytearray()
                for r, g, b in pixels:
                    rgba += bytes((r, g, b, 255))
                png = args.preview / f"scene{n}_complete_{label}.png"
                write_rgba_png(str(png), args.preview_size, args.preview_size,
                               bytes(rgba))
                entry["previews"].append(png.name)
        report.append(entry)
        print(f"scene {n}: {len(good)} sectors, {info['walls']} walls, "
              f"{info['triangles']} triangles; scenery {kinds or 'none'}; "
              f"valid {entry['circuit']['structural_validation_ok']} / "
              f"{entry['complete']['structural_validation_ok']}", flush=True)

    manifest = {
        "rom": {"path": str(args.rom), "sha256": digest},
        "frame": "raw world units / 256, (x, -y, -z); the same as "
                 "assets/native/track/nfsu2_sceneN.glb",
        "circuit": "floors, ceilings and walls of the sectors, textured from "
                   "the world pages; no scenery",
        "complete": "the circuit, plus landmark meshes and sprite cards "
                    "where the race placements put them",
        "how_a_circuit_is_built": [
            "No track model: ground sectors joined by portal edges.",
            "The road is the sectors' floor, one page a sector, drawn by a "
            "software span loop; the display is bitmap mode 4, where BG2 is "
            "the only background and is the bitmap.",
            "A building is a wall: a sector edge naming a page, with a top "
            "and a bottom at each corner.",
            "Scenery is the exception: a few meshes and camera-facing sprites.",
        ],
        "scenes": report,
        "limits": [
            "The landmarks' scale is measured in the running game on two of "
            "them, one raw unit per model unit (section 8cv); a sprite's is "
            "its placement's +0x70 over 256 raw units a texel, measured on "
            "three sprites (section 8cx). Sprite cards face +Z, where the game "
            "turns them to the camera.",
            "The colours are those of the scene's own bank, which its races load (texture spec, "
            "section 7); a race then writes the cars' paints and glass over entries 0xA0 to "
            "0xC0 and 0xD0 to 0xDF, and the player's neon over 0x9B to 0x9F.",
        ],
    }
    path = args.output / "maps_manifest.json"
    path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print("wrote", path)
    bad = [e for e in report
           if not e["circuit"]["structural_validation_ok"]
           or not e["complete"]["structural_validation_ok"]]
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
