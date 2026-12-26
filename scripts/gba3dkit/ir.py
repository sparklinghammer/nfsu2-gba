"""Neutral 3D intermediate representation used by decoders and exporters."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any, Literal

Vec2 = tuple[float, float]
Vec3 = tuple[float, float, float]
Vec4 = tuple[float, float, float, float]
IVec4 = tuple[int, int, int, int]
Mat4 = tuple[
    float, float, float, float,
    float, float, float, float,
    float, float, float, float,
    float, float, float, float,
]


@dataclass
class Texture:
    name: str
    width: int
    height: int
    rgba: bytes
    extras: dict[str, Any] = field(default_factory=dict)
    # Last, so that callers may still give extras by position.
    # A page a surface tiles rather than stretches needs REPEAT wrapping, or
    # every texture coordinate past the first repeat clamps to the edge.
    repeat: bool = False

    def validate(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError(f"texture {self.name!r} has invalid dimensions")
        expected = self.width * self.height * 4
        if len(self.rgba) != expected:
            raise ValueError(f"texture {self.name!r}: expected {expected} RGBA bytes, got {len(self.rgba)}")


@dataclass
class Material:
    name: str
    base_color_factor: Vec4 = (1.0, 1.0, 1.0, 1.0)
    base_color_texture: int | None = None
    alpha_mode: Literal["OPAQUE", "MASK", "BLEND"] = "OPAQUE"
    alpha_cutoff: float = 0.5
    double_sided: bool = False
    unlit: bool = True
    extras: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if len(self.base_color_factor) != 4:
            raise ValueError(f"material {self.name!r} base color must have four components")
        if self.alpha_mode not in ("OPAQUE", "MASK", "BLEND"):
            raise ValueError(f"material {self.name!r} has an invalid alpha mode")
        if not all(math.isfinite(float(value)) for value in self.base_color_factor):
            raise ValueError(f"material {self.name!r} contains a non-finite base color")
        if not math.isfinite(float(self.alpha_cutoff)):
            raise ValueError(f"material {self.name!r} contains a non-finite alpha cutoff")


@dataclass
class Primitive:
    positions: list[Vec3]
    indices: list[int]
    material: int | None = None
    normals: list[Vec3] | None = None
    texcoords0: list[Vec2] | None = None
    colors0: list[Vec4] | None = None
    joints0: list[IVec4] | None = None
    weights0: list[Vec4] | None = None
    mode: int = 4  # glTF TRIANGLES
    extras: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if not self.positions:
            raise ValueError("a primitive requires at least one position")
        if not self.indices:
            raise ValueError("a primitive requires at least one index")
        if self.mode == 4 and len(self.indices) % 3:
            raise ValueError("triangle indices must be a multiple of three")
        vertex_count = len(self.positions)
        if min(self.indices) < 0 or max(self.indices) >= vertex_count:
            raise ValueError("primitive index is outside the vertex array")
        for label, values in (
            ("normals", self.normals),
            ("texcoords0", self.texcoords0),
            ("colors0", self.colors0),
            ("joints0", self.joints0),
            ("weights0", self.weights0),
        ):
            if values is not None and len(values) != vertex_count:
                raise ValueError(f"{label} count does not match position count")
        if (self.joints0 is None) != (self.weights0 is None):
            raise ValueError("JOINTS_0 and WEIGHTS_0 must be supplied together")


@dataclass
class Mesh:
    name: str
    primitives: list[Primitive]
    extras: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if not self.primitives:
            raise ValueError(f"mesh {self.name!r} has no primitives")
        for primitive in self.primitives:
            primitive.validate()


@dataclass
class Node:
    name: str
    mesh: int | None = None
    skin: int | None = None
    children: list[int] = field(default_factory=list)
    translation: Vec3 | None = None
    rotation: Vec4 | None = None
    scale: Vec3 | None = None
    matrix: Mat4 | None = None
    extras: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if self.matrix is not None and any(value is not None for value in (self.translation, self.rotation, self.scale)):
            raise ValueError(f"node {self.name!r} cannot combine matrix and TRS")
        expected_lengths = (("translation", self.translation, 3), ("rotation", self.rotation, 4), ("scale", self.scale, 3), ("matrix", self.matrix, 16))
        for label, values, expected in expected_lengths:
            if values is not None and len(values) != expected:
                raise ValueError(f"node {self.name!r} {label} must contain {expected} components")
            if values is not None and not all(math.isfinite(float(value)) for value in values):
                raise ValueError(f"node {self.name!r} {label} contains a non-finite value")


@dataclass
class Skin:
    name: str
    joints: list[int]
    inverse_bind_matrices: list[Mat4] | None = None
    skeleton: int | None = None
    extras: dict[str, Any] = field(default_factory=dict)


@dataclass
class AnimationTrack:
    node: int
    path: Literal["translation", "rotation", "scale"]
    times: list[float]
    values: list[Vec3] | list[Vec4]
    interpolation: Literal["LINEAR", "STEP"] = "LINEAR"
    extras: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if not self.times or len(self.times) != len(self.values):
            raise ValueError("animation times and values must be non-empty and have equal lengths")
        if any(right < left for left, right in zip(self.times, self.times[1:])):
            raise ValueError("animation times must be sorted")
        expected_components = 4 if self.path == "rotation" else 3
        if any(len(value) != expected_components for value in self.values):
            raise ValueError(f"animation path {self.path} expects VEC{expected_components} values")


@dataclass
class Animation:
    name: str
    tracks: list[AnimationTrack]
    extras: dict[str, Any] = field(default_factory=dict)


@dataclass
class SceneAsset:
    name: str
    textures: list[Texture] = field(default_factory=list)
    materials: list[Material] = field(default_factory=list)
    meshes: list[Mesh] = field(default_factory=list)
    nodes: list[Node] = field(default_factory=list)
    roots: list[int] = field(default_factory=list)
    skins: list[Skin] = field(default_factory=list)
    animations: list[Animation] = field(default_factory=list)
    extras: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        for texture in self.textures:
            texture.validate()
        for index, material in enumerate(self.materials):
            material.validate()
            if material.base_color_texture is not None and not 0 <= material.base_color_texture < len(self.textures):
                raise ValueError(f"material {index} references an invalid texture")
        for mesh in self.meshes:
            mesh.validate()
            for primitive in mesh.primitives:
                if primitive.material is not None and not 0 <= primitive.material < len(self.materials):
                    raise ValueError("primitive references an invalid material")
        for index, node in enumerate(self.nodes):
            node.validate()
            if node.mesh is not None and not 0 <= node.mesh < len(self.meshes):
                raise ValueError(f"node {index} references an invalid mesh")
            if node.skin is not None and not 0 <= node.skin < len(self.skins):
                raise ValueError(f"node {index} references an invalid skin")
            if any(child < 0 or child >= len(self.nodes) for child in node.children):
                raise ValueError(f"node {index} references an invalid child")
        if any(root < 0 or root >= len(self.nodes) for root in self.roots):
            raise ValueError("scene references an invalid root node")
        for skin in self.skins:
            if not skin.joints:
                raise ValueError(f"skin {skin.name!r} has no joints")
            if any(joint < 0 or joint >= len(self.nodes) for joint in skin.joints):
                raise ValueError(f"skin {skin.name!r} references an invalid joint")
            if skin.skeleton is not None and not 0 <= skin.skeleton < len(self.nodes):
                raise ValueError(f"skin {skin.name!r} references an invalid skeleton root")
            if skin.inverse_bind_matrices is not None and len(skin.inverse_bind_matrices) != len(skin.joints):
                raise ValueError(f"skin {skin.name!r} inverse bind matrix count does not match joints")
        for animation in self.animations:
            if not animation.tracks:
                raise ValueError(f"animation {animation.name!r} has no tracks")
            for track in animation.tracks:
                track.validate()
                if not 0 <= track.node < len(self.nodes):
                    raise ValueError(f"animation {animation.name!r} references an invalid node")

    def summary(self) -> dict[str, Any]:
        primitive_count = sum(len(mesh.primitives) for mesh in self.meshes)
        vertex_count = sum(len(primitive.positions) for mesh in self.meshes for primitive in mesh.primitives)
        triangle_count = sum(
            len(primitive.indices) // 3
            for mesh in self.meshes
            for primitive in mesh.primitives
            if primitive.mode == 4
        )
        return {
            "name": self.name,
            "textures": len(self.textures),
            "materials": len(self.materials),
            "meshes": len(self.meshes),
            "primitives": primitive_count,
            "vertices": vertex_count,
            "triangles": triangle_count,
            "nodes": len(self.nodes),
            "roots": len(self.roots),
            "skins": len(self.skins),
            "animations": len(self.animations),
            "extras": self.extras,
        }
