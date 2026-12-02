# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Planning where an entry from another tree goes (foam/adopt.py)."""
from __future__ import annotations

from foam.adopt import ALREADY_PRESENT, NOT_A_DICTIONARY, plan_adoption
from foam.parser import OpenFoamParser
from foam.writer import write_root

_REF = 'functions\n{\n    #includeFunc probes\n    forces1 { rhoInf 1; }\n}\nendTime 2;\n'


def _parse(text):
    return OpenFoamParser(text).parse()


def _find(root, *names):
    node = root
    for name in names:
        node = next(c for c in node.children if c.name == name)
    return node


def test_an_existing_entry_is_to_be_overwritten():
    root = _parse("endTime 1;\n")
    plan = plan_adoption(root, _find(_parse(_REF), "endTime"))
    assert plan.existing is _find(root, "endTime")
    assert plan.parent is root and not plan.missing and not plan.refusal
    assert plan.leaf_key == "endTime"


def test_missing_enclosing_dictionaries_are_named_outermost_first():
    root = _parse("endTime 1;\n")
    plan = plan_adoption(root, _find(_parse(_REF), "functions", "forces1", "rhoInf"))
    assert plan.parent is root
    assert plan.missing == ["functions", "forces1"]
    assert plan.existing is None and not plan.refusal


def test_only_the_missing_part_of_the_path_is_named():
    root = _parse("functions { }\n")
    plan = plan_adoption(root, _find(_parse(_REF), "functions", "forces1", "rhoInf"))
    assert plan.parent is _find(root, "functions")
    assert plan.missing == ["forces1"]


def test_a_non_dictionary_on_the_path_refuses():
    root = _parse("functions 1;\n")
    plan = plan_adoption(root, _find(_parse(_REF), "functions", "forces1", "rhoInf"))
    assert plan.refusal == NOT_A_DICTIONARY
    assert plan.path == ["functions", "forces1"]


def test_a_nameless_entry_is_matched_by_content():
    ref = _parse(_REF)
    directive = next(c for c in _find(ref, "functions").children if not c.name)
    same = _parse("functions\n{\n    #includeFunc probes\n}\n")
    assert plan_adoption(same, directive).refusal == ALREADY_PRESENT
    other = _parse("functions\n{\n    #includeFunc other\n}\n")
    plan = plan_adoption(other, directive)
    assert not plan.refusal and plan.existing is None
    assert "probes" in plan.leaf_key


def test_planning_changes_nothing():
    text = "endTime 1;\n"
    root = _parse(text)
    plan_adoption(root, _find(_parse(_REF), "functions", "forces1", "rhoInf"))
    assert write_root(root) == text and len(root.children) == 1
