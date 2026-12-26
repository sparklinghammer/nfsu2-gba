"""Dependency-free structural checks for generated or third-party GLB 2.0 files."""

from __future__ import annotations

import json
import struct
from dataclasses import dataclass, field
from typing import Any

JSON_CHUNK = 0x4E4F534A
BIN_CHUNK = 0x004E4942
_COMPONENT_SIZE = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
_TYPE_COMPONENTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


@dataclass
class ValidationReport:
    valid: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)

    def error(self, message: str) -> None:
        self.valid = False
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "errors": self.errors,
            "warnings": self.warnings,
            "summary": self.summary,
        }


def _index_ok(value: Any, count: int) -> bool:
    return isinstance(value, int) and 0 <= value < count


def _read_glb(blob: bytes, report: ValidationReport) -> tuple[dict[str, Any] | None, bytes]:
    if len(blob) < 12:
        report.error("file is shorter than the 12-byte GLB header")
        return None, b""
    magic, version, declared_length = struct.unpack_from("<4sII", blob, 0)
    if magic != b"glTF":
        report.error("invalid GLB magic")
    if version != 2:
        report.error(f"unsupported GLB version {version}; expected 2")
    if declared_length != len(blob):
        report.error(f"declared GLB length {declared_length} does not match file length {len(blob)}")

    cursor = 12
    json_payload: bytes | None = None
    bin_payload = b""
    chunk_types: list[int] = []
    while cursor < len(blob):
        if cursor + 8 > len(blob):
            report.error("truncated GLB chunk header")
            break
        length, chunk_type = struct.unpack_from("<II", blob, cursor)
        cursor += 8
        if cursor + length > len(blob):
            report.error("GLB chunk extends beyond file length")
            break
        payload = blob[cursor : cursor + length]
        cursor += length
        chunk_types.append(chunk_type)
        if chunk_type == JSON_CHUNK:
            if json_payload is not None:
                report.error("GLB contains more than one JSON chunk")
            json_payload = payload
        elif chunk_type == BIN_CHUNK:
            if bin_payload:
                report.error("GLB contains more than one BIN chunk")
            bin_payload = payload
        else:
            report.warn(f"unknown GLB chunk type 0x{chunk_type:08X}")
    if not chunk_types or chunk_types[0] != JSON_CHUNK:
        report.error("first GLB chunk must be JSON")
    if json_payload is None:
        report.error("GLB has no JSON chunk")
        return None, bin_payload
    try:
        document = json.loads(json_payload.rstrip(b" \t\r\n\x00").decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        report.error(f"invalid JSON chunk: {exc}")
        return None, bin_payload
    if not isinstance(document, dict):
        report.error("glTF document root must be an object")
        return None, bin_payload
    return document, bin_payload


def validate_glb(blob: bytes) -> ValidationReport:
    report = ValidationReport()
    document, bin_payload = _read_glb(blob, report)
    if document is None:
        return report

    asset = document.get("asset")
    if not isinstance(asset, dict) or str(asset.get("version", "")) != "2.0":
        report.error("asset.version must be '2.0'")

    buffers = document.get("buffers", [])
    if not isinstance(buffers, list):
        report.error("buffers must be an array")
        buffers = []
    if len(buffers) > 1:
        report.warn("validator only performs byte-range checks against the first embedded buffer")
    if buffers:
        declared = buffers[0].get("byteLength") if isinstance(buffers[0], dict) else None
        if not isinstance(declared, int) or declared < 0:
            report.error("buffers[0].byteLength must be a non-negative integer")
        elif declared > len(bin_payload):
            report.error("embedded BIN chunk is shorter than buffers[0].byteLength")
    elif bin_payload:
        report.warn("BIN chunk exists but the glTF document declares no buffers")

    views = document.get("bufferViews", [])
    if not isinstance(views, list):
        report.error("bufferViews must be an array")
        views = []
    for index, view in enumerate(views):
        if not isinstance(view, dict):
            report.error(f"bufferViews[{index}] must be an object")
            continue
        if view.get("buffer", 0) != 0:
            report.warn(f"bufferViews[{index}] references a non-embedded buffer; range not checked")
            continue
        offset = view.get("byteOffset", 0)
        length = view.get("byteLength")
        if not isinstance(offset, int) or not isinstance(length, int) or offset < 0 or length < 0:
            report.error(f"bufferViews[{index}] has invalid byteOffset/byteLength")
        elif offset + length > len(bin_payload):
            report.error(f"bufferViews[{index}] extends beyond the BIN chunk")

    accessors = document.get("accessors", [])
    if not isinstance(accessors, list):
        report.error("accessors must be an array")
        accessors = []
    for index, accessor in enumerate(accessors):
        if not isinstance(accessor, dict):
            report.error(f"accessors[{index}] must be an object")
            continue
        view_index = accessor.get("bufferView")
        if not _index_ok(view_index, len(views)):
            report.error(f"accessors[{index}] references an invalid bufferView")
            continue
        component_size = _COMPONENT_SIZE.get(accessor.get("componentType"))
        components = _TYPE_COMPONENTS.get(accessor.get("type"))
        count = accessor.get("count")
        byte_offset = accessor.get("byteOffset", 0)
        if component_size is None or components is None or not isinstance(count, int) or count < 0:
            report.error(f"accessors[{index}] has an invalid componentType/type/count")
            continue
        if not isinstance(byte_offset, int) or byte_offset < 0:
            report.error(f"accessors[{index}] has an invalid byteOffset")
            continue
        view = views[view_index]
        if isinstance(view, dict):
            stride = view.get("byteStride", component_size * components)
            if not isinstance(stride, int) or stride < component_size * components:
                report.error(f"accessors[{index}] has an invalid effective stride")
            elif count:
                required = byte_offset + (count - 1) * stride + component_size * components
                length = view.get("byteLength", -1)
                if isinstance(length, int) and required > length:
                    report.error(f"accessors[{index}] extends beyond its bufferView")

    images = document.get("images", [])
    textures = document.get("textures", [])
    materials = document.get("materials", [])
    meshes = document.get("meshes", [])
    nodes = document.get("nodes", [])
    skins = document.get("skins", [])
    animations = document.get("animations", [])
    scenes = document.get("scenes", [])
    for name, value in (("images", images), ("textures", textures), ("materials", materials), ("meshes", meshes), ("nodes", nodes), ("skins", skins), ("animations", animations), ("scenes", scenes)):
        if not isinstance(value, list):
            report.error(f"{name} must be an array")
    images = images if isinstance(images, list) else []
    textures = textures if isinstance(textures, list) else []
    materials = materials if isinstance(materials, list) else []
    meshes = meshes if isinstance(meshes, list) else []
    nodes = nodes if isinstance(nodes, list) else []
    skins = skins if isinstance(skins, list) else []
    animations = animations if isinstance(animations, list) else []
    scenes = scenes if isinstance(scenes, list) else []

    for i, image in enumerate(images):
        if isinstance(image, dict) and "bufferView" in image and not _index_ok(image["bufferView"], len(views)):
            report.error(f"images[{i}] references an invalid bufferView")
    for i, texture in enumerate(textures):
        if isinstance(texture, dict) and "source" in texture and not _index_ok(texture["source"], len(images)):
            report.error(f"textures[{i}] references an invalid image")
    for i, material in enumerate(materials):
        if not isinstance(material, dict):
            report.error(f"materials[{i}] must be an object")
            continue
        pbr = material.get("pbrMetallicRoughness", {})
        if isinstance(pbr, dict):
            info = pbr.get("baseColorTexture")
            if isinstance(info, dict) and not _index_ok(info.get("index"), len(textures)):
                report.error(f"materials[{i}] references an invalid base color texture")
    for i, mesh in enumerate(meshes):
        if not isinstance(mesh, dict) or not isinstance(mesh.get("primitives"), list):
            report.error(f"meshes[{i}] has no valid primitives array")
            continue
        for j, primitive in enumerate(mesh["primitives"]):
            if not isinstance(primitive, dict):
                report.error(f"meshes[{i}].primitives[{j}] must be an object")
                continue
            attributes = primitive.get("attributes")
            if not isinstance(attributes, dict) or "POSITION" not in attributes:
                report.error(f"meshes[{i}].primitives[{j}] has no POSITION accessor")
            elif any(not _index_ok(value, len(accessors)) for value in attributes.values()):
                report.error(f"meshes[{i}].primitives[{j}] references an invalid attribute accessor")
            if "indices" in primitive and not _index_ok(primitive["indices"], len(accessors)):
                report.error(f"meshes[{i}].primitives[{j}] references an invalid index accessor")
            if "material" in primitive and not _index_ok(primitive["material"], len(materials)):
                report.error(f"meshes[{i}].primitives[{j}] references an invalid material")
    for i, node in enumerate(nodes):
        if not isinstance(node, dict):
            report.error(f"nodes[{i}] must be an object")
            continue
        if "mesh" in node and not _index_ok(node["mesh"], len(meshes)):
            report.error(f"nodes[{i}] references an invalid mesh")
        if "skin" in node and not _index_ok(node["skin"], len(skins)):
            report.error(f"nodes[{i}] references an invalid skin")
        children = node.get("children", [])
        if not isinstance(children, list) or any(not _index_ok(child, len(nodes)) for child in children):
            report.error(f"nodes[{i}] has invalid children")
    for i, scene in enumerate(scenes):
        roots = scene.get("nodes", []) if isinstance(scene, dict) else None
        if not isinstance(roots, list) or any(not _index_ok(node, len(nodes)) for node in roots):
            report.error(f"scenes[{i}] has invalid root nodes")
    if "scene" in document and not _index_ok(document["scene"], len(scenes)):
        report.error("default scene index is invalid")

    report.summary = {
        "file_size": len(blob),
        "bin_chunk_size": len(bin_payload),
        "buffers": len(buffers),
        "buffer_views": len(views),
        "accessors": len(accessors),
        "images": len(images),
        "textures": len(textures),
        "materials": len(materials),
        "meshes": len(meshes),
        "nodes": len(nodes),
        "skins": len(skins),
        "animations": len(animations),
        "scenes": len(scenes),
    }
    return report
