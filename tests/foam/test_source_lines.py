# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Tests that parser sets source_line / source_end_line on FoamNode."""
from __future__ import annotations

from foam.parser import OpenFoamParser


def parse(text: str):
    return OpenFoamParser(text).parse()


def test_simple_scalar_source_line():
    root = parse("nu 1e-5;\n")
    node = root.children[0]
    assert node.name == "nu"
    assert node.source_line == 1
    assert node.source_end_line == 1


def test_multiline_dictionary_source_lines():
    text = "solver\n{\n    nIter 100;\n}\n"
    root = parse(text)
    node = root.children[0]
    assert node.name == "solver"
    assert node.source_line == 1
    assert node.source_end_line == 4


def test_entries_on_separate_lines():
    text = "a 1;\nb 2;\nc 3;\n"
    root = parse(text)
    assert root.children[0].source_line == 1
    assert root.children[1].source_line == 2
    assert root.children[2].source_line == 3


def test_directive_entry_source_line():
    text = "#include \"someFile\"\na 1;\n"
    root = parse(text)
    directive = root.children[0]
    assert directive.node_type == "directive_entry"
    assert directive.source_line == 1


def test_macro_entry_source_line():
    text = "a 1;\n$macro;\nb 2;\n"
    root = parse(text)
    macro_node = next(n for n in root.children if n.node_type == "macro_entry")
    assert macro_node.source_line == 2


def test_nested_dict_child_source_lines():
    text = "outer\n{\n    inner\n    {\n        x 5;\n    }\n}\n"
    root = parse(text)
    outer = root.children[0]
    inner = outer.children[0]
    assert outer.source_line == 1
    assert inner.source_line == 3
    assert inner.source_end_line == 6


def test_source_end_line_equals_source_line_for_single_line():
    text = "key (1 2 3);\n"
    root = parse(text)
    node = root.children[0]
    assert node.source_line == node.source_end_line == 1


def test_vector_on_one_line():
    text = "U (0 0 1);\n"
    root = parse(text)
    node = root.children[0]
    assert node.source_line == 1
    assert node.source_end_line == 1


def test_source_line_zero_never_negative():
    # Even for empty-ish input, source_line must be >= 0.
    root = parse("")
    assert all(n.source_line >= 0 for n in root.children)


# ── boundary_block / region_block source lines ────────────────────────────────

_BOUNDARY_TEXT = "boundary\n(\n    inlet\n    {\n        type patch;\n    }\n);\n"


def test_boundary_block_source_lines_set():
    root = parse(_BOUNDARY_TEXT)
    boundary = root.children[0]
    assert boundary.node_type == "boundary_block"
    assert boundary.source_line == 1
    assert boundary.source_end_line == 7


def test_boundary_entry_source_lines_set():
    root = parse(_BOUNDARY_TEXT)
    boundary = root.children[0]
    patch = boundary.children[0]
    assert patch.node_type == "boundary_entry"
    # The entry's span starts at its name line (so raw_text keeps the name
    # and tree→editor highlighting covers it), not at the "{" line.
    assert patch.source_line == 3
    assert patch.source_end_line == 6


def test_region_block_source_lines_set():
    text = (
        "regions\n(\n    boxToCell\n    {\n        box (0 0 0) (1 1 1);\n"
        "        fieldValues ( volScalarFieldValue alpha 1 );\n    }\n);\n"
    )
    root = parse(text)
    regions = root.children[0]
    assert regions.node_type == "region_block"
    assert regions.source_line == 1
    assert regions.source_end_line == 8


# ── block_list / block_entry source lines ──────────────────────────────────

def test_block_entry_source_lines_single_line_each():
    text = (
        "blocks\n(\n"
        "    hex (0 1 2 3 4 5 6 7) (1 1 1) simpleGrading (1 1 1)\n"
        "    hex (1 8 9 2 5 10 11 6) (1 1 1) simpleGrading (1 1 1)\n"
        ");\n"
    )
    root = parse(text)
    blocks = root.children[0]
    assert blocks.node_type == "block_list"
    assert blocks.children[0].source_line == blocks.children[0].source_end_line == 3
    assert blocks.children[1].source_line == blocks.children[1].source_end_line == 4


def test_block_entry_source_lines_multiline_block():
    text = (
        "blocks\n(\n"
        "    hex (0 3 4 1 11 14 15 12)\n"
        "    (18 30 1)\n"
        "    simpleGrading (0.5 1 1)\n"
        ");\n"
    )
    root = parse(text)
    blocks = root.children[0]
    entry = blocks.children[0]
    assert entry.source_line == 3
    assert entry.source_end_line == 5


def test_block_entry_source_end_line_lands_on_last_content_line_not_blank_separator():
    text = (
        "blocks\n(\n"
        "    hex (0 3 4 1 11 14 15 12)\n"
        "    (18 30 1)\n"
        "    simpleGrading (0.5 1 1)\n"
        "\n"
        "    hex (3 2 5 4 14 13 16 15) (18 8 1) simpleGrading (0.5 1 1)\n"
        ");\n"
    )
    root = parse(text)
    blocks = root.children[0]
    first, second = blocks.children
    # First entry's span ends at its own last content line (5), not the
    # blank separator line (6) -- the blank line belongs to the next
    # entry's leading_trivia instead.
    assert first.source_end_line == 5
    assert second.source_line == 7
