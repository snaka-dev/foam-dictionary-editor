# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""foam/comment_toggle.py: commenting an entry out and back."""
from __future__ import annotations

from foam.comment_toggle import comment_out, commented_entry, is_commented_out, uncomment
from foam.nodes import FoamNode
from foam.parser import OpenFoamParser
from foam.writer import write_root

_ENTRY = "    PISO\n    {\n        nCorrectors 2;\n\n        pRefCell 0;\n    }"


def test_every_line_with_something_on_it_is_commented_and_blank_ones_are_not():
    out = comment_out(_ENTRY + "\n")
    assert out.split("\n") == [
        "//     PISO", "//     {", "//         nCorrectors 2;", "", "//         pRefCell 0;", "//     }",
    ]


def test_uncomment_is_the_inverse_and_keeps_indentation_before_the_slashes():
    assert uncomment(comment_out(_ENTRY)) == _ENTRY
    assert uncomment("    //a 1;\n    // b 2;\nplain") == "    a 1;\n    b 2;\nplain"


def test_the_node_is_a_comment_the_parser_reads_as_nothing():
    node = commented_entry("endTime 1;\n")
    assert node.node_type == "unknown_raw_entry" and node.raw_text == "// endTime 1;"
    assert is_commented_out(node)
    root = OpenFoamParser("a 1;\n").parse()
    node.leading_trivia = ["\n"]
    root.add_child(node)
    assert [c.name for c in OpenFoamParser(write_root(root)).parse().children] == ["a"]


def test_only_a_comment_only_raw_entry_counts_as_commented_out():
    assert not is_commented_out(FoamNode(name="a", node_type="int", value=1))
    garbage = FoamNode(name="", node_type="unknown_raw_entry", value="( ;")
    assert not is_commented_out(garbage)
    mixed = FoamNode(name="", node_type="unknown_raw_entry", value="// a\nb 1;")
    assert not is_commented_out(mixed)
    assert not is_commented_out(FoamNode(name="", node_type="unknown_raw_entry", value=""))


def test_the_blank_lines_before_an_entry_become_the_comments_own_space():
    """Left at the head of raw_text, they gained one more line break from the writer."""
    text = "a 1;\n\nb 2;\n\nc 3;\n"
    root = OpenFoamParser(text).parse()
    b = root.children[1]
    node = commented_entry("".join(b.leading_trivia) + b.raw_text)
    assert node.leading_trivia == ["\n\n"] and node.raw_text == "// b 2;"
    root.children[1] = node
    node.parent = root
    assert write_root(root) == "a 1;\n\n// b 2;\n\nc 3;\n"
