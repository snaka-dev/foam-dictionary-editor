# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
# ── Status bar message durations (ms) ───────────────────────────────────────
STATUS_NORMAL = 4000
STATUS_WARNING = 8000
STATUS_SHORT = 3000

# ── Initial splitter sizes ──────────────────────────────────────────────────
SPLITTER_FILE_LIST_WIDTH = 220
SPLITTER_TREE_WIDTH = 530
SPLITTER_DETAIL_WIDTH = 530

# Right-side vertical splitter (tree+detail above, editor/terminal below)
SPLITTER_UPPER_HEIGHT = 400
SPLITTER_LOWER_HEIGHT = 400

SPLITTER_HANDLE_WIDTH = 7
SPLITTER_COMPARISON_WIDTH = 400

# ── Well-known file names ───────────────────────────────────────────────────
BLOCKMESH_DICT_NAME = "blockMeshDict"
TOPOSET_DICT_NAME = "topoSetDict"
SNAPPY_HEX_MESH_DICT_NAME = "snappyHexMeshDict"
SETFIELDS_DICT_NAME = "setFieldsDict"
EXTRUDEMESH_DICT_NAME = "extrudeMeshDict"
# Files whose sampling definitions (probes / sample lines / sample planes) feed
# the BlockMesh viewer's `sample ▾` overlay: controlDict's functions {} block
# plus the standalone function-object dicts.
SAMPLING_DICT_NAMES = (
    "controlDict",
    "sample",
    "probes",
    "surfaces",
    "singleGraph",
)

# ── Tree view ────────────────────────────────────────────────────────────────
TREE_EXPAND_DEPTH = 2
