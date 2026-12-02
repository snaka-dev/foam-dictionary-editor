# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""A regenerated entry keeps its value in the column the source had it in."""
from __future__ import annotations

from foam.nodes import FoamNode
from foam.parser import OpenFoamParser
from foam.value_parse import set_node_value
from foam.writer import write_root

_TEXT = (
    "application     icoFoam;\n"
    "endTime         0.5; // when to stop\n"
    "div(phi,U)      Gauss linear;\n"
    '"(U|k) final"   1;\n'
    "tabbed\t\t2;\n"
    "vertices\n(\n    (0 0 0)\n);\n"
)


def _root():
    return OpenFoamParser(_TEXT).parse()


def _child(root, name):
    return next(c for c in root.children if c.name == name)


def test_an_edited_value_stays_in_its_column():
    """`endTime 0.7;` among aligned entries was the visible damage of any tree edit."""
    root = _root()
    assert set_node_value(_child(root, "endTime"), "0.7")
    assert "endTime         0.7; // when to stop\n" in write_root(root)


def test_a_renamed_key_keeps_the_value_column():
    root = _root()
    node = _child(root, "application")
    node.name, node.modified = "solver", True
    assert write_root(root).startswith("solver          icoFoam;\n")


def test_a_key_longer_than_the_column_still_gets_one_space():
    root = _root()
    node = _child(root, "application")
    node.name, node.modified = "a" * 30, True
    assert write_root(root).startswith("a" * 30 + " icoFoam;\n")


def test_keys_with_parentheses_or_spaces_are_read_whole():
    root = _root()
    for name in ("div(phi,U)", '"(U|k) final"'):
        _child(root, name).modified = True
    text = write_root(root)
    assert "div(phi,U)      Gauss linear;\n" in text
    assert '"(U|k) final"   1;\n' in text


def test_a_tab_or_a_line_break_is_kept_as_written():
    root = _root()
    tabbed = _child(root, "tabbed")
    tabbed.name, tabbed.modified = "renamed", True
    _child(root, "vertices").modified = True
    text = write_root(root)
    assert "renamed\t\t2;\n" in text
    assert "vertices\n(" in text


def test_an_entry_added_in_the_tree_gets_one_space():
    root = _root()
    added = FoamNode(name="newKey", node_type="word", value="newValue", modified=True)
    root.add_child(added)
    assert "newKey newValue;" in write_root(root)
