# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Another case's block mesh, for drawing over the open case's 3-D view.

An overset set-up is a main case and the donor cases whose mesh it merges in
(services/case_group.py). What decides whether the set-up works is where the
donor mesh sits in the background mesh, so the viewer draws each related
case's ``system/blockMeshDict`` as an outline: its blocks, and the faces of
its ``overset`` patches, which is where the two meshes exchange values.

Read for drawing only. The dictionary is the *other* case's: it is never a
buffer, never edited, and what is drawn is the blocks as written -- before any
topoSet/subsetMesh or snappyHexMesh that case then runs, and at the position
the dictionary gives, not where mesh motion takes it.

The ``label``/``kind``/``source_file`` names mirror foam/shapes.py's
``SourceShape`` so the panel's overlay menu takes a ``RelatedMesh`` as it
takes any other row; it is not a subclass for the reason ``LoadedSurface``
is not one -- it carries a mesh, not a parsed geometry dict.
"""
from __future__ import annotations

import dataclasses
from collections.abc import Callable
from pathlib import Path

from foam.block_mesh_extractor import extract_block_mesh_data
from foam.include_expand import expand_includes
from foam.nodes import FoamNode
from foam.parser import OpenFoamParser
from foam.utils import is_text_only, read_foam_file

# Far above any blockMeshDict; a stray large file is not parsed on every
# file-list reload.
MAX_BYTES = 1_000_000
OVERSET_PATCH_TYPE = "overset"


@dataclasses.dataclass
class RelatedMesh:
    label: str        # the case's directory name
    kind: str         # what the case is to the open one, as the UI words it
    path: str         # the blockMeshDict read
    vertices: list[list[float]]
    hex_blocks: list[list[int]]
    overset_faces: list[list[int]] = dataclasses.field(default_factory=list)
    color: str = ""   # set by the panel, by position
    # Always empty: the overlay menu prints a row's source_file once several
    # differ, and here that would be a long path saying what the label says.
    source_file: str = ""


def related_mesh(root: FoamNode, label: str, kind: str, path: str = "") -> RelatedMesh | None:
    """The blocks *root* (a blockMeshDict tree) defines, or None when it draws nothing."""
    data = extract_block_mesh_data(root)
    if data is None or not data.vertices:
        return None
    count = len(data.vertices)

    def usable(indices: list[int]) -> bool:
        return bool(indices) and all(0 <= i < count for i in indices)

    blocks = [b for b in data.hex_blocks if len(b) == 8 and usable(b)]
    if not blocks:
        return None
    overset = [
        face
        for patch_type, faces in data.boundary_faces.values()
        if patch_type == OVERSET_PATCH_TYPE
        for face in faces
        if usable(face)
    ]
    return RelatedMesh(label, kind, path, data.vertices, blocks, overset)


def read_related_mesh(
    case_dir: str | Path,
    label: str,
    kind: str,
    etc_dirs: tuple[Path, ...] = (),
    read_text: Callable[[str], str | None] | None = None,
) -> RelatedMesh | None:
    """``related_mesh`` of *case_dir*'s ``system/blockMeshDict``, includes resolved.

    None for a case with no blockMeshDict (a donor built by extrudeMesh, say),
    or one that cannot be read, parsed or resolved: the view simply lacks it.
    ``read_text(abs_path)`` serves an unsaved editor buffer of the dictionary.
    """
    path = Path(case_dir) / "system" / "blockMeshDict"
    try:
        text = read_text(str(path)) if read_text is not None else None
        if text is None:
            if not path.is_file() or path.stat().st_size > MAX_BYTES:
                return None
            text = read_foam_file(str(path))
        if is_text_only(text, str(path)):
            return None
        root = OpenFoamParser(text).parse()
        root = expand_includes(
            root, source_file=path, case_dir=Path(case_dir), etc_dirs=etc_dirs
        ).root
        return related_mesh(root, label, kind, str(path))
    except Exception:
        return None
