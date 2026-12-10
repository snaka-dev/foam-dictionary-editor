# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

import re
from dataclasses import dataclass, field

from foam.nodes import FoamNode
from foam.tree_utils import expand_evals, resolve_scalar
from foam.var_resolver import build_var_map, substitute_vars


@dataclass
class BlockMeshData:
    vertices: list[list[float]]
    hex_blocks: list[list[int]]
    # patch_name → (patch_type, list_of_face_vertex_lists)
    boundary_faces: dict[str, tuple[str, list[list[int]]]] = field(default_factory=dict)
    # Exterior block faces not claimed by any boundary patch — blockMesh's
    # implicit defaultFaces patch (type "empty" unless defaultPatch overrides).
    default_faces: list[list[int]] = field(default_factory=list)
    scale: float = 1.0


# ── variable resolution ───────────────────────────────────────────────────────

_BLOCKMESH_STRUCTURAL = frozenset({
    "scale", "convertToMeters", "vertices", "blocks",
    "edges", "boundary", "mergePatchPairs", "defaultPatch",
})


def _build_var_map(root: FoamNode) -> dict[str, str]:
    return build_var_map(root, skip_keys=_BLOCKMESH_STRUCTURAL)


def _substitute_vars(text: str, var_map: dict[str, str]) -> str:
    """Resolve $var references and then any inline #eval{...} left in the text.

    Both halves are needed: `expand_evals` alone cannot evaluate an expression
    still holding a `$name`, and `substitute_vars` alone leaves an `#eval{}`
    written *inside* a vertex coordinate as literal text, which then fails to
    parse as a number and silently drops the whole triple.
    """
    return expand_evals(substitute_vars(text, var_map))


# ── hex face index table ─────────────────────────────────────────────────────
# Local vertex indices (0-7 within a hex block) for each of the 6 block faces.
# Matches OpenFOAM's blockMesh convention: face 0 = -x, 1 = +x, 2 = -y,
# 3 = +y, 4 = -z, 5 = +z.
_HEX_FACE_VERTICES: list[list[int]] = [
    [0, 4, 7, 3],  # 0: -x
    [1, 2, 6, 5],  # 1: +x
    [0, 1, 5, 4],  # 2: -y
    [2, 3, 7, 6],  # 3: +y
    [0, 3, 2, 1],  # 4: -z
    [4, 5, 6, 7],  # 5: +z
]


# ── raw-string parsers ────────────────────────────────────────────────────────

def parse_vertices(raw: str) -> list[list[float]]:
    """Parse '(x y z) (x y z) ...' into [[x,y,z], ...]."""
    result: list[list[float]] = []
    for m in re.finditer(r'\(\s*([^)]+)\)', raw):
        nums = m.group(1).split()
        if len(nums) == 3:
            try:
                result.append([float(n) for n in nums])
            except ValueError:
                pass
    return result


def _leaf_groups(text: str) -> list[tuple[int, int]]:
    """(start, end) of what each innermost ``( ... )`` holds, in source order.

    Comments and quoted strings are skipped, so a parenthesis in one opens
    nothing.
    """
    groups: list[tuple[int, int]] = []
    stack: list[list[int]] = []  # [position after "(", nested groups seen]
    i, n = 0, len(text)
    while i < n:
        two = text[i:i + 2]
        if two == "//":
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif two == "/*":
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
        elif text[i] == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
            i += 1
        elif text[i] == "(":
            if stack:
                stack[-1][1] += 1
            stack.append([i + 1, 0])
            i += 1
        elif text[i] == ")":
            if stack:
                start, nested = stack.pop()
                if not nested:
                    groups.append((start, i))
            i += 1
        else:
            i += 1
    return groups


def replace_vertex_component(
    text: str, index: int, axis: int, token: str, count: int
) -> str | None:
    """text with one coordinate of its index-th vertex replaced, or None.

    Only that coordinate's characters change: the other vertices keep their
    spelling, their ``$variables`` and the comments between them. text is a
    ``vertices`` list as the source wrote it or as its node holds it.

    None when the edit cannot be placed safely: the list must hold exactly
    count innermost groups -- the number of vertices the viewer numbered --
    so a list with something else in it (``project (0 0 0) (geometry)``, a
    vertex the viewer could not read and skipped) is refused rather than
    changed at the wrong index.
    """
    groups = _leaf_groups(text)
    if len(groups) != count or not 0 <= index < count or axis not in (0, 1, 2):
        return None
    start, end = groups[index]
    words = list(re.finditer(r"\S+", text[start:end]))
    if len(words) != 3:
        return None
    a, b = words[axis].span()
    return text[:start + a] + token + text[start + b:]


def _parse_hex_blocks(raw: str) -> list[list[int]]:
    """Extract hex (v0 .. v7) vertex-index lists from blocks raw text."""
    result: list[list[int]] = []
    for m in re.finditer(r'\bhex\s*\(\s*([^)]+)\)', raw):
        nums = m.group(1).split()
        if len(nums) == 8:
            try:
                result.append([int(n) for n in nums])
            except ValueError:
                pass
    return result


def _expand_compact_faces(
    boundary_faces: dict[str, tuple[str, list[list[int]]]],
    hex_blocks: list[list[int]],
) -> dict[str, tuple[str, list[list[int]]]]:
    """Convert (blockIndex, faceIndex) compact entries to 4-vertex lists.

    Old-style 4-vertex entries are passed through unchanged.
    """
    expanded: dict[str, tuple[str, list[list[int]]]] = {}
    for patch_name, (patch_type, faces) in boundary_faces.items():
        new_faces: list[list[int]] = []
        for f in faces:
            if len(f) == 4:
                new_faces.append(f)
            elif len(f) == 2:
                block_idx, face_idx = f
                if 0 <= block_idx < len(hex_blocks) and 0 <= face_idx < 6:
                    block = hex_blocks[block_idx]
                    new_faces.append([block[i] for i in _HEX_FACE_VERTICES[face_idx]])
        expanded[patch_name] = (patch_type, new_faces)
    return expanded


def _compute_default_faces(
    hex_blocks: list[list[int]],
    boundary_faces: dict[str, tuple[str, list[list[int]]]],
) -> list[list[int]]:
    """Return exterior block faces not claimed by any boundary patch.

    blockMesh collects these into its implicit defaultFaces patch. Quasi-2-D
    cases (e.g. damBreak) leave their large front/back faces unlisted in
    boundary, so without this the 3-D viewer draws no visible boundary at all.
    Expects boundary_faces already expanded to 4-vertex form. A face shared by
    two blocks is interior; fully collapsed faces (degenerate blocks) are
    skipped.
    """
    seen: dict[frozenset[int], tuple[list[int], int]] = {}
    for block in hex_blocks:
        for local in _HEX_FACE_VERTICES:
            face = [block[i] for i in local]
            key = frozenset(face)
            if len(key) < 3:
                continue
            prev = seen.get(key)
            seen[key] = (face, (prev[1] + 1) if prev else 1)
    claimed = {
        frozenset(f)
        for _patch_type, faces in boundary_faces.values()
        for f in faces
    }
    return [face for key, (face, n) in seen.items() if n == 1 and key not in claimed]


def _extract_boundary_from_tree(boundary_node: FoamNode) -> dict[str, tuple[str, list[list[int]]]]:
    """Walk a parsed boundary_block FoamNode and extract patch data."""
    result: dict[str, tuple[str, list[list[int]]]] = {}
    for patch in boundary_node.children:
        if patch.node_type != "boundary_entry":
            continue
        patch_type = ""
        faces: list[list[int]] = []
        for item in patch.children:
            if item.name == "type":
                patch_type = str(item.value)
            elif item.name == "faces" and item.node_type == "raw_list":
                for fm in re.finditer(r"\(([^)]+)\)", str(item.value)):
                    nums = fm.group(1).split()
                    if len(nums) in (2, 4):
                        try:
                            faces.append([int(x) for x in nums])
                        except ValueError:
                            pass
        result[patch.name] = (patch_type, faces)
    return result


# ── public entry point ────────────────────────────────────────────────────────

def extract_block_mesh_data(root: FoamNode) -> BlockMeshData:
    """Walk a parsed blockMeshDict FoamNode tree and extract geometry data."""
    scale = 1.0
    vertices: list[list[float]] = []
    hex_blocks: list[list[int]] = []
    boundary_faces: dict[str, tuple[str, list[list[int]]]] = {}

    var_map = _build_var_map(root)

    for child in root.children:
        name = child.name

        if name in ("scale", "convertToMeters"):
            # Through resolve_scalar rather than an isinstance check on the
            # value: `scale $s;` parses as a macro and `scale #eval{...}` as a
            # word, both of which would otherwise fall back to 1.0 in silence
            # and render the mesh at the wrong size.
            resolved_scale = resolve_scalar(child, var_map)
            if resolved_scale is not None:
                scale = resolved_scale

        elif name == "vertices" and child.node_type == "raw_list":
            vertices = parse_vertices(_substitute_vars(str(child.value), var_map))

        elif name == "blocks" and child.node_type == "raw_list":
            hex_blocks = _parse_hex_blocks(_substitute_vars(str(child.value), var_map))

        elif name == "blocks" and child.node_type == "block_list":
            for entry in child.children:
                hex_blocks.extend(
                    _parse_hex_blocks(_substitute_vars(str(entry.value), var_map))
                )

        elif name == "boundary" and child.node_type == "boundary_block":
            # The only path. A raw-text fallback for a boundary the parser
            # could not structure was removed once its last trigger -- a list
            # with no closing `;` -- parsed: it had read a leading `#include`
            # as a patch name, and a boundary the view visibly drops is better
            # than one it silently gets wrong.
            boundary_faces = _extract_boundary_from_tree(child)

    # Expand compact (blockIndex, faceIndex) notation to 4-vertex lists
    boundary_faces = _expand_compact_faces(boundary_faces, hex_blocks)

    default_faces = _compute_default_faces(hex_blocks, boundary_faces)

    # Apply scale factor to vertex coordinates
    if scale != 1.0:
        vertices = [[coord * scale for coord in v] for v in vertices]

    return BlockMeshData(
        vertices=vertices,
        hex_blocks=hex_blocks,
        boundary_faces=boundary_faces,
        default_faces=default_faces,
        scale=scale,
    )
