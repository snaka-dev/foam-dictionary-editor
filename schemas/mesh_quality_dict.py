# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""`system/meshQualityDict`: the mesh-quality limits kept in a file of their own.

snappyHexMeshDict usually pulls them in with
``meshQualityControls { #include "meshQualityDict" }``, and foamyHexMesh and
some moving-mesh cases read the file directly. The keys are the very ones
`schemas/snappy_hex_mesh_dict/` already describes under
``meshQualityControls``; here they stand at the top level, so this module
re-keys that table rather than repeating it -- the two cannot drift apart.

Not simply ``TARGET_FILES = ("snappyHexMeshDict", "meshQualityDict")`` on the
snappy package: that would have this file answer for ``castellatedMeshControls``
and every other snappy key too.
"""
from __future__ import annotations

from schemas._base import KeySchema
from schemas.snappy_hex_mesh_dict import SCHEMAS as _SNAPPY

TARGET_FILE = "meshQualityDict"

_PREFIX = "meshQualityControls."

# ``meshQualityControls.maxNonOrtho`` -> ``maxNonOrtho``,
# ``meshQualityControls.relaxed`` -> ``relaxed``; the ``relaxed.*`` keys are
# already qualified by their parent alone and keep their names.
SCHEMAS: dict[str, KeySchema] = {
    **{k.removeprefix(_PREFIX): v for k, v in _SNAPPY.items() if k.startswith(_PREFIX)},
    **{k: v for k, v in _SNAPPY.items() if k.startswith("relaxed.")},
}
