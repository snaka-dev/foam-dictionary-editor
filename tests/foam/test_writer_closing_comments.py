# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""A block the writer regenerates keeps the comments no entry owns: those
between its last entry and its closing brace (usually commented-out entries),
and one between a list entry's name and its opening brace. Editing any value
in the block, or in a block inside it, used to delete them."""
from __future__ import annotations

import pytest

from foam.nodes import FoamNode
from foam.parser import OpenFoamParser
from foam.value_parse import set_node_value
from foam.writer import write_root


def _find(node: FoamNode, name: str) -> FoamNode:
    for child in node.children:
        if child.name == name:
            return child
        try:
            return _find(child, name)
        except LookupError:
            continue
    raise LookupError(name)


def _edit(text: str, key: str = "tol", value: str = "2") -> str:
    root = OpenFoamParser(text).parse()
    assert write_root(root) == text
    assert set_node_value(_find(root, key), value)
    return write_root(root)


def test_comments_before_the_closing_brace_survive_an_edit():
    text = "solver\n{\n    tol 1; // keep\n    // relTol 0.1;\n    /* note */\n}\n"
    assert _edit(text) == text.replace("tol 1;", "tol 2;")


def test_every_enclosing_dictionary_keeps_its_own():
    text = "a\n{\n    b\n    {\n        tol 1;\n        // inner\n    }\n    // outer\n}\n"
    assert _edit(text) == text.replace("tol 1;", "tol 2;")


def test_a_parenthesised_list_of_dictionaries_keeps_them():
    text = "boundary\n(\n    inlet\n    {\n        tol 1;\n    }\n    // outlet { }\n);\n"
    assert _edit(text) == text.replace("tol 1;", "tol 2;")


def test_a_comment_between_a_patch_name_and_its_brace_survives():
    text = "boundary\n(\n    bottom      // face 2\n    {\n        tol 1;\n    }\n);\n"
    assert _edit(text) == text.replace("tol 1;", "tol 2;")


def test_a_comment_in_an_empty_dictionary_survives_an_added_entry():
    text = "a\n{\n    // nothing yet\n}\n"
    root = OpenFoamParser(text).parse()
    block = _find(root, "a")
    block.add_child(FoamNode(name="n", node_type="int", value=1, modified=True))
    block.modified = True
    out = write_root(root)
    assert "// nothing yet" in out and "n 1;" in out
    assert write_root(OpenFoamParser(out).parse()) == out


@pytest.mark.parametrize("blank", ["\n", "\n\n\n", "\n    \n"])
def test_whitespace_alone_before_the_brace_is_not_kept(blank):
    """The closer goes on its own line either way; nothing to preserve."""
    text = "a\n{\n    tol 1;" + blank + "}\n"
    assert _edit(text) == "a\n{\n    tol 2;\n}\n"
