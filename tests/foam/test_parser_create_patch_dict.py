# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Tests for createPatchDict's `patches ( { … } { … } );`.

A list of anonymous dictionaries, like topoSetDict's `actions`, so it parses to
the same `action_list` of `action_entry` rows -- each new patch a tree row whose
keys can be edited, rather than one opaque `raw_list` holding the whole body.

`patches` also means other things: a plain word list inside each of those
entries (`patches (inlet outlet);`), and a dictionary of named entries in
Foundation 13's createPatchDict and in createBafflesDict. So the list parse is
gated on its first item being a `{`, the same lookahead idea `regions` uses.
"""
from __future__ import annotations

from pathlib import Path

from foam.parser import OpenFoamParser
from foam.writer import write_root

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "schemas" / "createPatchDict"

_LIST_FORM = """\
patches
(
    {
        // master side
        name            AMI1;
        patchInfo
        {
            type            cyclicAMI;
            neighbourPatch  AMI2;
        }
        constructFrom patches;
        patches (innerCylinderSmall);
    }
    {
        name inlet;
        patchInfo { type patch; }
        constructFrom set;
        set inletFaces;
    }
);
"""


def _parse(text: str):
    return OpenFoamParser(text).parse()


def _entry(node, name: str):
    return next(c for c in node.children if c.name == name)


class TestListOfDictionaries:
    def test_each_new_patch_is_a_row(self):
        patches = _entry(_parse(_LIST_FORM), "patches")
        assert patches.node_type == "action_list"
        assert [c.node_type for c in patches.children] == ["action_entry"] * 2
        first = patches.children[0]
        assert [c.name for c in first.children] == [
            "name", "patchInfo", "constructFrom", "patches"]

    def test_word_list_inside_an_entry_stays_a_raw_list(self):
        first = _entry(_parse(_LIST_FORM), "patches").children[0]
        inner = _entry(first, "patches")
        assert inner.node_type == "raw_list"

    def test_top_level_word_list_stays_a_raw_list(self):
        node = _entry(_parse("patches (inlet outlet);\n"), "patches")
        assert node.node_type == "raw_list"

    def test_empty_list_stays_a_raw_list(self):
        node = _entry(_parse("patches ();\n"), "patches")
        assert node.node_type == "raw_list"

    def test_dictionary_of_named_entries_is_untouched(self):
        # Foundation 13's createPatchDict, and createBafflesDict's `patches`.
        root = _parse("patches { inlet { patchInfo { type patch; } } }\n")
        node = _entry(root, "patches")
        assert node.node_type == "dictionary"
        assert [c.name for c in node.children] == ["inlet"]


class TestRoundTrip:
    def test_list_form_writes_back_unchanged(self):
        assert write_root(_parse(_LIST_FORM)) == _LIST_FORM

    def test_real_tutorial_writes_back_unchanged(self):
        text = FIXTURE.read_text()
        assert write_root(_parse(text)) == text

    def test_an_edited_entry_keeps_its_neighbours(self):
        root = _parse(_LIST_FORM)
        second = _entry(root, "patches").children[1]
        name = _entry(second, "name")
        name.value = "inflow"
        name.modified = True
        out = write_root(root)
        assert "name inflow;" in out
        assert "// master side" in out
        assert "patches (innerCylinderSmall);" in out
        assert _entry(_parse(out), "patches").node_type == "action_list"
