# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""foam/extrude_model.py: where each release reads an extrude model's settings.

The expectations for Foundation 12, 13 and 14 were confirmed by running
extrudeMesh on each installed release with these layouts (2026-12-05):
F12's sectorCoeffs fails on 13 and 14 ("keyword axisPt is undefined"), F13's
wedgeCoeffs fails on 12, top-level nLayers beside linearNormalCoeffs fails on
13 and 14, and extrudeModel { … } aborts on 12.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from foam import extrude_model as em
from foam.parser import OpenFoamParser

F, OC = em.FORK_FOUNDATION, em.FORK_OPENCFD

# Foundation 7-12's wedge (OpenCFD's too, but with axisPt).
F12_WEDGE = """
extrudeModel wedge;
sectorCoeffs { axisPt (0 0 0); axis (0 -1 0); angle 1; }
"""
# OpenCFD's spelling of the same.
V2606_WEDGE = """
extrudeModel wedge;
sectorCoeffs { point (0 0 0); axis (0 -1 0); angle 1; }
"""
# Foundation 13's word form.
F13_WEDGE = """
extrudeModel wedge;
wedgeCoeffs { axisPt (0 0 0); axis (0 -1 0); angle 1; }
"""
# Foundation 13/14's dictionary form.
F14_WEDGE = """
extrudeModel { type wedge; axisPt (0 0 0); axis (0 -1 0); angle 1; }
"""
# The classic layered extrusion: layers at the top level.
LAYERED = """
extrudeModel linearNormal;
nLayers 4;
expansionRatio 1.5;
linearNormalCoeffs { thickness 0.1; }
"""
# Foundation 14's: layers in the model's dictionary.
F14_LAYERED = """
extrudeModel linearNormal;
linearNormalCoeffs { thickness 0.1; nLayers 4; expansionRatio 1.5; }
"""


def resolve(text: str, fork: str, version: float) -> em.ExtrudeModel:
    model = em.resolve(OpenFoamParser(text).parse(), fork, version)
    assert model is not None
    return model


def codes(model: em.ExtrudeModel) -> list[tuple[str, str]]:
    return [(p.code, p.args.get("key", p.args.get("have", ""))) for p in model.problems]


@pytest.mark.parametrize("text, fork, version", [
    (F12_WEDGE, F, 7), (F12_WEDGE, F, 12), (F12_WEDGE, OC, 2606),
    (V2606_WEDGE, OC, 2212), (V2606_WEDGE, OC, 2606),
    (F13_WEDGE, F, 13), (F13_WEDGE, F, 14), (F13_WEDGE, F, float("inf")),
    (F14_WEDGE, F, 13), (F14_WEDGE, F, 14),
    (LAYERED, F, 12), (LAYERED, OC, 2606),
    (F14_LAYERED, F, 13), (F14_LAYERED, F, 14),
])
def test_read_as_written(text: str, fork: str, version: float):
    assert resolve(text, fork, version).problems == []


def test_f12_wedge_on_f13_is_a_rename():
    model = resolve(F12_WEDGE, F, 13)
    assert codes(model) == [(em.COEFFS_MISNAMED, "sectorCoeffs")]
    assert model.problems[0].args["want"] == "wedgeCoeffs"


def test_f13_wedge_on_f12_is_a_rename_back():
    model = resolve(F13_WEDGE, F, 12)
    assert codes(model) == [(em.COEFFS_MISNAMED, "wedgeCoeffs")]
    assert model.problems[0].args["want"] == "sectorCoeffs"


def test_opencfd_point_on_foundation():
    model = resolve(V2606_WEDGE, F, 13)
    assert codes(model) == [(em.COEFFS_MISNAMED, "sectorCoeffs"), (em.KEY_MISSING, "axisPt")]
    assert model.problems[1].args["written_as"] == "point"
    assert model.problems[1].node is not None and model.problems[1].node.name == "point"


def test_dictionary_form_before_13():
    for fork, version in ((F, 12), (OC, 2606)):
        model = resolve(F14_WEDGE, fork, version)
        assert codes(model) == [(em.MODEL_DICT_UNREAD, "")]
        assert model.problems[0].args["coeffs"] == "sectorCoeffs"


def test_f14_wants_layers_in_the_model_dictionary():
    model = resolve(LAYERED, F, 14)
    assert codes(model) == [(em.KEY_MISPLACED, "nLayers"), (em.KEY_MISPLACED, "expansionRatio")]
    assert model.problems[0].args["read_from"] == "linearNormalCoeffs"
    assert model.problems[0].args["found_in"] == ""


def test_f14_requires_layers():
    model = resolve("extrudeModel linearNormal; thickness 0.1;", F, 14)
    assert codes(model) == [(em.KEY_MISSING, "nLayers"), (em.KEY_MISSING, "expansionRatio")]


def test_single_layer_models_need_no_layers():
    assert resolve("extrudeModel plane; thickness 0.1;", F, 14).problems == []


def test_f13_reads_layers_beside_the_coefficients():
    # 13 takes nLayers from the model dictionary -- the top level here.
    model = resolve(LAYERED, F, 13)
    assert model.problems == [] and model.n_layers == 4 and model.expansion_ratio == 1.5


def test_layers_read_where_the_release_reads_them():
    assert resolve(LAYERED, F, 12).n_layers == 4
    assert resolve(F14_LAYERED, F, 14).n_layers == 4
    assert resolve(F14_LAYERED, F, 12).n_layers == 1  # default: not read there
    assert resolve(F12_WEDGE, F, 12).n_layers == 1


def test_renamed_radial():
    model = resolve("extrudeModel radial; R 1;", F, 12)
    assert codes(model) == [(em.MODEL_UNKNOWN, "")]
    assert model.problems[0].args["instead"] == "sphericalRadial"
    model = resolve("extrudeModel sphericalRadial; R 1;", OC, 2606)
    assert model.problems[0].args["instead"] == "radial"


def test_unknown_model():
    model = resolve("extrudeModel path; path p;", F, 12)
    assert codes(model) == [(em.MODEL_UNKNOWN, "")]
    assert "instead" not in model.problems[0].args
    assert "linearNormal" in model.problems[0].args["models"].split()
    assert resolve("extrudeModel path; path p; nLayers 2; expansionRatio 1;", F, 13).problems == []


def test_missing_key():
    model = resolve("extrudeModel linearDirection; linearDirectionCoeffs { thickness 1; }", OC, 2606)
    assert codes(model) == [(em.KEY_MISSING, "direction")]
    assert model.problems[0].args["read_from"] == "linearDirectionCoeffs"


def test_settings_at_top_level_beside_stale_coeffs():
    # Tutorials keep other models' Coeffs around; the keys at the top level
    # are read, and the leftovers are no rename.
    text = "extrudeModel wedge; axisPt (0 0 0); axis (0 1 0); angle 1;\n" \
           "sectorCoeffs { axisPt (0 0 0); axis (0 1 0); angle 2; }"
    assert resolve(text, F, 14).problems == []


def test_no_model():
    assert em.resolve(OpenFoamParser("nLayers 1;").parse(), F, 12) is None


def test_unreadable():
    assert em.unreadable(OpenFoamParser('#include "x"\nextrudeModel wedge;').parse())
    assert not em.unreadable(OpenFoamParser(F12_WEDGE).parse())


def test_models_per_release():
    assert "radial" in em.models(OC, 2606) and "polyline" in em.models(OC, 2606)
    assert "radial" in em.models(F, 11) and "sphericalRadial" not in em.models(F, 11)
    assert "sphericalRadial" in em.models(F, 12) and "path" not in em.models(F, 12)
    assert "path" in em.models(F, 13) and "path" in em.models(F, float("inf"))


# ── corpus ───────────────────────────────────────────────────────────────────

_SOURCES = Path(__file__).resolve().parents[3] / "openfoam-sources"
CORPUS = {
    "v2212": (Path("/usr/lib/openfoam/openfoam2212"), OC, 2212),
    "v2606": (Path("/usr/lib/openfoam/openfoam2606"), OC, 2606),
    "foundation-7": (_SOURCES / "OpenFOAM-7", F, 7),
    "foundation-12": (_SOURCES / "OpenFOAM-12", F, 12),
    "foundation-13": (Path("/opt/openfoam13"), F, 13),
    "foundation-14": (Path("/opt/openfoam14"), F, 14),
    "foundation-dev": (_SOURCES / "OpenFOAM-dev", F, float("inf")),
}


@pytest.mark.parametrize("name", sorted(CORPUS))
def test_every_tutorial_reads_as_written(name: str):
    """No tutorial is flagged under its own release (the false-alarm guard).

    Measured 2026-12-05 over all 19 local trees: 6-17 extrudeMeshDict files
    each, none flagged; the trees here span the layouts.
    """
    tree, fork, version = CORPUS[name]
    if not (tree / "tutorials").is_dir():
        pytest.skip(f"{tree} is not installed")
    seen, flagged = 0, []
    for path in sorted((tree / "tutorials").rglob("extrudeMeshDict")):
        root = OpenFoamParser(path.read_text(errors="replace")).parse()
        if em.unreadable(root):
            continue
        model = em.resolve(root, fork, version)
        seen += 1
        if model is not None and model.problems:
            flagged.append(f"{path.relative_to(tree)}: {codes(model)}")
    assert seen > 0
    assert flagged == []
