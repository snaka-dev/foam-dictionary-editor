# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Where the nodes of a tree stand in the text written from it."""
from __future__ import annotations

from foam import source_spans
from foam.nodes import FoamNode
from foam.parser import OpenFoamParser, ParseError
from foam.source_spans import deepest_at, parsed_spans, written_spans
from foam.writer import write_root

_TEXT = (
    "application     icoFoam;\n"
    "\n"
    "PISO\n"
    "{\n"
    "    nCorrectors     2;\n"
    "    pRefCell        0;\n"
    "}\n"
    "endTime         0.5;\n"
)


def _root():
    return OpenFoamParser(_TEXT).parse()


def _named(root, *names):
    node = root
    for name in names:
        node = next(c for c in node.children if c.name == name)
    return node


def test_parsed_spans_are_the_lines_of_the_parsed_text():
    root = _root()
    spans = parsed_spans(root)
    assert spans[id(_named(root, "PISO"))] == (3, 7)
    assert spans[id(_named(root, "PISO", "pRefCell"))] == (6, 6)
    assert id(root) not in spans


def test_entries_after_a_deleted_one_move_up():
    """The lines on the nodes are the old text's: endTime still says line 8."""
    root = _root()
    piso = _named(root, "PISO")
    piso.children.pop(0)
    piso.modified = True
    text = write_root(root)
    spans = written_spans(root, text)
    end_time = _named(root, "endTime")
    assert end_time.source_line == 8
    assert spans[id(end_time)] == (7, 7)
    assert text.splitlines()[6].startswith("endTime")


def test_an_added_entry_is_located_and_keeps_no_line_of_its_own():
    """The writer reads source_line to tell an added node, so it must stay 0."""
    root = _root()
    added = FoamNode(name="newKey", node_type="word", value="newValue", modified=True)
    piso = _named(root, "PISO")
    piso.add_child(added)
    piso.modified = True
    text = write_root(root)
    spans = written_spans(root, text)
    line = spans[id(added)][0]
    assert text.splitlines()[line - 1].strip() == "newKey newValue;"
    assert added.source_line == 0


def test_a_commented_out_entry_has_no_span_and_does_not_shift_the_rest():
    root = _root()
    gone = _named(root, "application")
    comment = FoamNode(name="", node_type="unknown_raw_entry", value="// application icoFoam;")
    comment.raw_text = "// application     icoFoam;"
    root.children[0] = comment
    comment.parent = root
    assert gone is not comment
    spans = written_spans(root, write_root(root))
    assert id(comment) not in spans
    assert spans[id(_named(root, "PISO"))] == (3, 7)


def test_a_changed_value_type_does_not_lose_the_entry():
    """A word edited to digits stays a word in the tree and reads back as an int."""
    root = _root()
    node = _named(root, "application")
    node.value, node.modified = "10", True
    assert node.node_type == "word"
    assert written_spans(root, write_root(root))[id(node)] == (1, 1)


def test_no_spans_for_a_text_too_long_or_unparseable(monkeypatch):
    root = _root()
    monkeypatch.setattr(source_spans, "MAX_TEXT_CHARS", 10)
    assert written_spans(root, _TEXT) is None

    def fail(self):
        raise ParseError("no")

    monkeypatch.setattr(source_spans, "MAX_TEXT_CHARS", 10_000)
    monkeypatch.setattr(OpenFoamParser, "parse", fail)
    assert written_spans(root, _TEXT) is None


# ── deepest_at: the entry a line of the text belongs to ──────────────────────

def test_deepest_at_prefers_the_innermost_entry():
    root = _root()
    spans = parsed_spans(root)
    assert deepest_at(root, 6, spans) is _named(root, "PISO", "pRefCell")
    assert deepest_at(root, 1, spans) is _named(root, "application")


def test_deepest_at_falls_back_to_the_enclosing_entry():
    """Line 4 is the opening brace: inside PISO, on none of its entries."""
    root = _root()
    assert deepest_at(root, 4, parsed_spans(root)) is _named(root, "PISO")


def test_deepest_at_is_none_off_every_entry_and_skips_unlocated_ones():
    root = _root()
    spans = parsed_spans(root)
    assert deepest_at(root, 2, spans) is None
    assert deepest_at(root, 99, spans) is None
    del spans[id(_named(root, "application"))]
    assert deepest_at(root, 1, spans) is None


def test_deepest_at_descends_into_a_boundary_list():
    """A list node left without lines hid its patches from Find in Tree."""
    root = OpenFoamParser("boundary\n(\n    inlet\n    {\n        type patch;\n    }\n);\n").parse()
    assert deepest_at(root, 5, parsed_spans(root)).name == "type"
