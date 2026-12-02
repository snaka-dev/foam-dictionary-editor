# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Tests for the rename-boundary scanner (find_rename_targets)."""
from __future__ import annotations

from foam.boundary_patch import find_rename_targets
from foam.parser import OpenFoamParser


def _parse(text: str):
    return OpenFoamParser(text).parse()


_BLOCKMESH = """
FoamFile { version 2.0; format ascii; class dictionary; object blockMeshDict; }
scale 1;
vertices ( (0 0 0) (1 0 0) (1 1 0) (0 1 0) (0 0 1) (1 0 1) (1 1 1) (0 1 1) );
blocks ( hex (0 1 2 3 4 5 6 7) (10 10 10) simpleGrading (1 1 1) );
boundary
(
    inlet  { type patch; faces ( (0 4 7 3) ); }
    outlet { type patch; faces ( (1 2 6 5) ); }
    walls  { type wall;  faces ( (0 1 5 4) (3 7 6 2) ); }
);
"""

_FIELD_U = """
FoamFile { version 2.0; format ascii; class volVectorField; object U; }
dimensions [0 1 -1 0 0 0 0];
internalField uniform (0 0 0);
boundaryField
{
    inlet  { type fixedValue; value uniform (1 0 0); }
    outlet { type zeroGradient; }
    walls  { type noSlip; }
}
"""

_FIELD_P = """
FoamFile { version 2.0; format ascii; class volScalarField; object p; }
dimensions [0 2 -2 0 0 0 0];
internalField uniform 0;
boundaryField
{
    inlet  { type zeroGradient; }
    outlet { type fixedValue; value uniform 0; }
    walls  { type zeroGradient; }
}
"""

_ROOTS = {
    "/case/system/blockMeshDict": _parse(_BLOCKMESH),
    "/case/0/U":                  _parse(_FIELD_U),
    "/case/0/p":                  _parse(_FIELD_P),
}


def test_finds_boundary_entry_in_blockmesh():
    targets = find_rename_targets("inlet", _ROOTS)
    assert "/case/system/blockMeshDict" in targets
    nodes = targets["/case/system/blockMeshDict"]
    assert len(nodes) == 1
    assert nodes[0].node_type == "boundary_entry"
    assert nodes[0].name == "inlet"


def test_finds_boundaryfiled_dict_in_field_files():
    targets = find_rename_targets("inlet", _ROOTS)
    assert "/case/0/U" in targets
    assert "/case/0/p" in targets
    u_nodes = targets["/case/0/U"]
    assert len(u_nodes) == 1
    assert u_nodes[0].node_type == "dictionary"
    assert u_nodes[0].name == "inlet"


def test_all_three_files_found_for_inlet():
    targets = find_rename_targets("inlet", _ROOTS)
    assert set(targets.keys()) == {
        "/case/system/blockMeshDict",
        "/case/0/U",
        "/case/0/p",
    }


def test_no_false_positives_for_unrelated_name():
    targets = find_rename_targets("nonexistent", _ROOTS)
    assert targets == {}


def test_only_matching_patch_returned():
    targets = find_rename_targets("outlet", _ROOTS)
    for path, nodes in targets.items():
        assert all(n.name == "outlet" for n in nodes)


def test_empty_roots_returns_empty():
    assert find_rename_targets("inlet", {}) == {}


def test_does_not_match_non_boundary_dict():
    """A dictionary named 'inlet' that is NOT inside boundaryField is ignored."""
    text = """
FoamFile { version 2.0; format ascii; }
inlet { type someType; }
"""
    root = _parse(text)
    targets = find_rename_targets("inlet", {"/case/system/fvSolution": root})
    assert targets == {}


# ── changing a field file's patches ─────────────────────────────────────────

def _field():
    from foam.parser import OpenFoamParser

    return OpenFoamParser(
        "boundaryField\n{\n    inlet { type fixedValue; value uniform 1; }\n"
        "    walls { type noSlip; }\n}\n"
    ).parse()


def test_a_patch_is_found_appended_filled_and_removed():
    from foam import boundary_patch as bp
    from foam.writer import write_root

    root = _field()
    field = bp.find_boundary_field(root)
    assert field is not None and bp.find_patch(root, "walls").name == "walls"
    assert bp.find_patch(root, "outlet") is None

    patch = bp.append_new_patch(field, "outlet")
    bp.set_patch_children(patch, bp.parse_patch_content("type zeroGradient;"))
    assert patch.parent is field and patch.children[0].parent is patch
    assert "outlet" in write_root(root) and "zeroGradient" in write_root(root)

    assert bp.remove_patch(root, "inlet") and not bp.remove_patch(root, "inlet")
    text = write_root(root)
    assert "inlet" not in text and "walls" in text and "outlet" in text


def test_a_file_without_boundary_field_has_no_patches():
    from foam import boundary_patch as bp
    from foam.parser import OpenFoamParser

    root = OpenFoamParser("application icoFoam;\n").parse()
    assert bp.find_boundary_field(root) is None
    assert bp.find_patch(root, "inlet") is None and not bp.remove_patch(root, "inlet")
