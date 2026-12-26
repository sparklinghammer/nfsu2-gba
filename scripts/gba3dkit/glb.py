"""Dependency-free glTF 2.0 binary (GLB) exporter."""

from __future__ import annotations

import json
import math
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from .ir import AnimationTrack, SceneAsset
from .png import build_rgba_png
from .util import align_up

GL_ARRAY_BUFFER = 34962
GL_ELEMENT_ARRAY_BUFFER = 34963
COMPONENT_UNSIGNED_BYTE = 5121
COMPONENT_UNSIGNED_SHORT = 5123
COMPONENT_UNSIGNED_INT = 5125
COMPONENT_FLOAT = 5126


@dataclass
class _BufferBuilder:
    data: bytearray
    views: list[dict[str, object]]
    accessors: list[dict[str, object]]

    @classmethod
    def create(cls) -> "_BufferBuilder":
        return cls(bytearray(), [], [])

    def add_view(self, payload: bytes, *, target: int | None = None, alignment: int = 4, name: str | None = None) -> int:
        aligned = align_up(len(self.data), alignment)
        if aligned > len(self.data):
            self.data.extend(b"\x00" * (aligned - len(self.data)))
        offset = len(self.data)
        self.data.extend(payload)
        view: dict[str, object] = {"buffer": 0, "byteOffset": offset, "byteLength": len(payload)}
        if target is not None:
            view["target"] = target
        if name:
            view["name"] = name
        self.views.append(view)
        return len(self.views) - 1

    def add_accessor(
        self,
        payload: bytes,
        *,
        component_type: int,
        accessor_type: str,
        count: int,
        target: int | None = None,
        minimum: Sequence[float | int] | None = None,
        maximum: Sequence[float | int] | None = None,
        normalized: bool = False,
        name: str | None = None,
    ) -> int:
        view_index = self.add_view(payload, target=target, name=name)
        accessor: dict[str, object] = {
            "bufferView": view_index,
            "byteOffset": 0,
            "componentType": component_type,
            "count": count,
            "type": accessor_type,
        }
        if minimum is not None:
            accessor["min"] = list(minimum)
        if maximum is not None:
            accessor["max"] = list(maximum)
        if normalized:
            accessor["normalized"] = True
        if name:
            accessor["name"] = name
        self.accessors.append(accessor)
        return len(self.accessors) - 1


def _flatten(values: Iterable[Sequence[float | int]]) -> list[float | int]:
    return [component for value in values for component in value]


def _pack_floats(values: Iterable[float]) -> bytes:
    flattened = [float(value) for value in values]
    return struct.pack(f"<{len(flattened)}f", *flattened) if flattened else b""


def _pack_u16(values: Iterable[int]) -> bytes:
    flattened = [int(value) for value in values]
    return struct.pack(f"<{len(flattened)}H", *flattened) if flattened else b""


def _pack_u32(values: Iterable[int]) -> bytes:
    flattened = [int(value) for value in values]
    return struct.pack(f"<{len(flattened)}I", *flattened) if flattened else b""


def _component_min_max(values: Sequence[Sequence[float]]) -> tuple[list[float], list[float]]:
    width = len(values[0])
    minimum = [math.inf] * width
    maximum = [-math.inf] * width
    for value in values:
        for index, component in enumerate(value):
            component = float(component)
            minimum[index] = min(minimum[index], component)
            maximum[index] = max(maximum[index], component)
    return minimum, maximum


def _add_float_vectors(
    builder: _BufferBuilder,
    values: Sequence[Sequence[float]],
    *,
    accessor_type: str,
    target: int | None,
    include_bounds: bool = False,
    name: str | None = None,
) -> int:
    minimum = maximum = None
    if include_bounds:
        minimum, maximum = _component_min_max(values)
    return builder.add_accessor(
        _pack_floats(float(component) for value in values for component in value),
        component_type=COMPONENT_FLOAT,
        accessor_type=accessor_type,
        count=len(values),
        target=target,
        minimum=minimum,
        maximum=maximum,
        name=name,
    )


def _track_output_type(track: AnimationTrack) -> str:
    return "VEC4" if track.path == "rotation" else "VEC3"


def build_glb(asset: SceneAsset) -> bytes:
    asset.validate()
    builder = _BufferBuilder.create()
    gltf: dict[str, object] = {
        "asset": {"version": "2.0", "generator": "gba3dkit 0.1.0"},
    }
    if asset.extras:
        gltf["extras"] = asset.extras

    # Images and textures are embedded in the GLB BIN chunk.
    image_docs: list[dict[str, object]] = []
    texture_docs: list[dict[str, object]] = []
    if asset.textures:
        sampler_docs = [
            {
                "magFilter": 9728,  # NEAREST
                "minFilter": 9728,
                "wrapS": 33071,  # CLAMP_TO_EDGE
                "wrapT": 33071,
                "name": "GBA nearest",
            }
        ]
        if any(getattr(t, "repeat", False) for t in asset.textures):
            sampler_docs.append(
                {
                    "magFilter": 9728,  # NEAREST
                    "minFilter": 9728,
                    "wrapS": 10497,  # REPEAT
                    "wrapT": 10497,
                    "name": "GBA nearest, tiling",
                }
            )
        for texture in asset.textures:
            png = build_rgba_png(texture.width, texture.height, texture.rgba)
            view = builder.add_view(png, name=f"{texture.name} PNG")
            image: dict[str, object] = {
                "name": texture.name,
                "bufferView": view,
                "mimeType": "image/png",
            }
            if texture.extras:
                image["extras"] = texture.extras
            image_docs.append(image)
            sampler = 1 if getattr(texture, "repeat", False) else 0
            texture_docs.append({"name": texture.name, "sampler": sampler,
                                 "source": len(image_docs) - 1})
        gltf["samplers"] = sampler_docs
        gltf["images"] = image_docs
        gltf["textures"] = texture_docs

    material_docs: list[dict[str, object]] = []
    uses_unlit = False
    for material in asset.materials:
        pbr: dict[str, object] = {
            "baseColorFactor": list(material.base_color_factor),
            "metallicFactor": 0.0,
            "roughnessFactor": 1.0,
        }
        if material.base_color_texture is not None:
            pbr["baseColorTexture"] = {"index": material.base_color_texture, "texCoord": 0}
        document: dict[str, object] = {
            "name": material.name,
            "pbrMetallicRoughness": pbr,
            "alphaMode": material.alpha_mode,
            "doubleSided": material.double_sided,
        }
        if material.alpha_mode == "MASK":
            document["alphaCutoff"] = material.alpha_cutoff
        if material.unlit:
            document["extensions"] = {"KHR_materials_unlit": {}}
            uses_unlit = True
        if material.extras:
            document["extras"] = material.extras
        material_docs.append(document)
    if material_docs:
        gltf["materials"] = material_docs
    if uses_unlit:
        gltf["extensionsUsed"] = ["KHR_materials_unlit"]

    mesh_docs: list[dict[str, object]] = []
    for mesh_index, mesh in enumerate(asset.meshes):
        primitive_docs: list[dict[str, object]] = []
        for primitive_index, primitive in enumerate(mesh.primitives):
            label = f"mesh{mesh_index}_primitive{primitive_index}"
            attributes: dict[str, int] = {}
            attributes["POSITION"] = _add_float_vectors(
                builder,
                primitive.positions,
                accessor_type="VEC3",
                target=GL_ARRAY_BUFFER,
                include_bounds=True,
                name=f"{label}_POSITION",
            )
            if primitive.normals is not None:
                attributes["NORMAL"] = _add_float_vectors(
                    builder,
                    primitive.normals,
                    accessor_type="VEC3",
                    target=GL_ARRAY_BUFFER,
                    name=f"{label}_NORMAL",
                )
            if primitive.texcoords0 is not None:
                attributes["TEXCOORD_0"] = _add_float_vectors(
                    builder,
                    primitive.texcoords0,
                    accessor_type="VEC2",
                    target=GL_ARRAY_BUFFER,
                    name=f"{label}_TEXCOORD_0",
                )
            if primitive.colors0 is not None:
                attributes["COLOR_0"] = _add_float_vectors(
                    builder,
                    primitive.colors0,
                    accessor_type="VEC4",
                    target=GL_ARRAY_BUFFER,
                    name=f"{label}_COLOR_0",
                )
            if primitive.joints0 is not None:
                attributes["JOINTS_0"] = builder.add_accessor(
                    _pack_u16(_flatten(primitive.joints0)),
                    component_type=COMPONENT_UNSIGNED_SHORT,
                    accessor_type="VEC4",
                    count=len(primitive.joints0),
                    target=GL_ARRAY_BUFFER,
                    name=f"{label}_JOINTS_0",
                )
            if primitive.weights0 is not None:
                attributes["WEIGHTS_0"] = _add_float_vectors(
                    builder,
                    primitive.weights0,
                    accessor_type="VEC4",
                    target=GL_ARRAY_BUFFER,
                    name=f"{label}_WEIGHTS_0",
                )
            maximum_index = max(primitive.indices)
            if maximum_index <= 0xFFFF:
                index_payload = _pack_u16(primitive.indices)
                index_component = COMPONENT_UNSIGNED_SHORT
            else:
                index_payload = _pack_u32(primitive.indices)
                index_component = COMPONENT_UNSIGNED_INT
            index_accessor = builder.add_accessor(
                index_payload,
                component_type=index_component,
                accessor_type="SCALAR",
                count=len(primitive.indices),
                target=GL_ELEMENT_ARRAY_BUFFER,
                minimum=[min(primitive.indices)],
                maximum=[maximum_index],
                name=f"{label}_indices",
            )
            document: dict[str, object] = {
                "attributes": attributes,
                "indices": index_accessor,
                "mode": primitive.mode,
            }
            if primitive.material is not None:
                document["material"] = primitive.material
            if primitive.extras:
                document["extras"] = primitive.extras
            primitive_docs.append(document)
        mesh_doc: dict[str, object] = {"name": mesh.name, "primitives": primitive_docs}
        if mesh.extras:
            mesh_doc["extras"] = mesh.extras
        mesh_docs.append(mesh_doc)
    if mesh_docs:
        gltf["meshes"] = mesh_docs

    node_docs: list[dict[str, object]] = []
    roots = list(asset.roots)
    if asset.nodes:
        source_nodes = asset.nodes
    else:
        # Convenience fallback for simple profile outputs.
        from .ir import Node

        source_nodes = [Node(name=mesh.name, mesh=index) for index, mesh in enumerate(asset.meshes)]
        roots = list(range(len(source_nodes)))
    for node in source_nodes:
        document: dict[str, object] = {"name": node.name}
        if node.mesh is not None:
            document["mesh"] = node.mesh
        if node.skin is not None:
            document["skin"] = node.skin
        if node.children:
            document["children"] = node.children
        if node.matrix is not None:
            document["matrix"] = list(node.matrix)
        else:
            if node.translation is not None:
                document["translation"] = list(node.translation)
            if node.rotation is not None:
                document["rotation"] = list(node.rotation)
            if node.scale is not None:
                document["scale"] = list(node.scale)
        if node.extras:
            document["extras"] = node.extras
        node_docs.append(document)
    if node_docs:
        gltf["nodes"] = node_docs
        if not roots:
            children = {child for node in source_nodes for child in node.children}
            roots = [index for index in range(len(source_nodes)) if index not in children]
        gltf["scenes"] = [{"name": asset.name, "nodes": roots}]
        gltf["scene"] = 0

    skin_docs: list[dict[str, object]] = []
    for skin in asset.skins:
        document: dict[str, object] = {"name": skin.name, "joints": skin.joints}
        if skin.skeleton is not None:
            document["skeleton"] = skin.skeleton
        if skin.inverse_bind_matrices is not None:
            document["inverseBindMatrices"] = _add_float_vectors(
                builder,
                skin.inverse_bind_matrices,
                accessor_type="MAT4",
                target=None,
                name=f"{skin.name}_inverse_bind_matrices",
            )
        if skin.extras:
            document["extras"] = skin.extras
        skin_docs.append(document)
    if skin_docs:
        gltf["skins"] = skin_docs

    animation_docs: list[dict[str, object]] = []
    for animation in asset.animations:
        samplers: list[dict[str, object]] = []
        channels: list[dict[str, object]] = []
        for track_index, track in enumerate(animation.tracks):
            times = [float(value) for value in track.times]
            input_accessor = builder.add_accessor(
                _pack_floats(times),
                component_type=COMPONENT_FLOAT,
                accessor_type="SCALAR",
                count=len(times),
                minimum=[min(times)],
                maximum=[max(times)],
                name=f"{animation.name}_{track_index}_time",
            )
            output_accessor = _add_float_vectors(
                builder,
                track.values,
                accessor_type=_track_output_type(track),
                target=None,
                name=f"{animation.name}_{track_index}_{track.path}",
            )
            sampler_index = len(samplers)
            samplers.append(
                {
                    "input": input_accessor,
                    "output": output_accessor,
                    "interpolation": track.interpolation,
                }
            )
            channel: dict[str, object] = {
                "sampler": sampler_index,
                "target": {"node": track.node, "path": track.path},
            }
            if track.extras:
                channel["extras"] = track.extras
            channels.append(channel)
        document: dict[str, object] = {
            "name": animation.name,
            "samplers": samplers,
            "channels": channels,
        }
        if animation.extras:
            document["extras"] = animation.extras
        animation_docs.append(document)
    if animation_docs:
        gltf["animations"] = animation_docs

    gltf["bufferViews"] = builder.views
    gltf["accessors"] = builder.accessors
    gltf["buffers"] = [{"byteLength": len(builder.data)}]

    json_payload = json.dumps(gltf, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    json_payload += b" " * (align_up(len(json_payload), 4) - len(json_payload))
    bin_payload = bytes(builder.data)
    bin_payload += b"\x00" * (align_up(len(bin_payload), 4) - len(bin_payload))

    json_chunk = struct.pack("<II", len(json_payload), 0x4E4F534A) + json_payload
    bin_chunk = struct.pack("<II", len(bin_payload), 0x004E4942) + bin_payload
    total_length = 12 + len(json_chunk) + len(bin_chunk)
    return struct.pack("<4sII", b"glTF", 2, total_length) + json_chunk + bin_chunk


def write_glb(path: str | Path, asset: SceneAsset) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(build_glb(asset))
