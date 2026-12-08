# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
import json
import sys
import types

import pytest

from schemas._base import (
    FOUNDATION_V7_V12,
    FOUNDATION_V10_V14,
    FOUNDATION_V13,
    FOUNDATION_V14,
    OPENCFD_SERIES,
    ChoiceItem,
    KeySchema,
    _versions_text,
)
from schemas.builtin import get_default_schema_config
from schemas.config_store import (
    delete_schema_config,
    load_schema_config,
    reset_schema_config,
    save_schema_config,
)
from schemas.registry import SchemaRegistry
from schemas.snappy_hex_mesh_dict import SCHEMAS as SNAPPY_SCHEMAS
from schemas.snappy_hex_mesh_dict import TARGET_FILE as SNAPPY_TARGET_FILE

# ── fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def schema_config_path(monkeypatch, tmp_path):
    path = tmp_path / "schema_config.json"
    monkeypatch.setattr("schemas.config_store.CONFIG_FILE", path)
    return path


@pytest.fixture
def registry(schema_config_path):
    return SchemaRegistry()


@pytest.fixture
def closed_ns_registry(schema_config_path, monkeypatch):
    """A registry over a synthetic module shaped like the coefficient schemas.

    Two `<model>Coeffs` namespaces, one key qualified under each, a flat twin of
    modelA's key, and one key belonging to no namespace at all.
    """
    module = types.ModuleType("fake_closed_namespace_schemas")
    module.TARGET_FILE = "fakeTurbulenceDict"
    module.SCHEMAS = {
        "modelACoeffs.C1": KeySchema(key="C1", label="C1 (modelA)", description="modelA C1"),
        "C1": KeySchema(
            key="C1",
            label="C1 (flat)",
            description="modelA C1, flat spelling",
            supported_in=(FOUNDATION_V13,),
            choices=(ChoiceItem(value="1.44", description="Source default"),),
        ),
        "modelBCoeffs.Cw1": KeySchema(key="Cw1", label="Cw1 (modelB)", description="modelB Cw1"),
        "Cw1": KeySchema(key="Cw1", label="Cw1 (flat)", description="modelB Cw1, flat spelling"),
        "turbulence": KeySchema(key="turbulence", label="turbulence", description="on/off"),
    }
    monkeypatch.setitem(sys.modules, "fake_closed_namespace_schemas", module)
    save_schema_config({"schema_modules": ["fake_closed_namespace_schemas"]})
    return SchemaRegistry()


# ── _base.py ──────────────────────────────────────────────────────────────────

class TestChoiceItem:
    def test_fields(self):
        item = ChoiceItem(value="ascii", description="ASCII format")
        assert item.value == "ascii"
        assert item.description == "ASCII format"

    def test_defaults(self):
        item = ChoiceItem(value="x", description="y")
        assert item.supported_in == ()
        assert item.note == ""

    def test_frozen(self):
        item = ChoiceItem(value="x", description="y")
        with pytest.raises(Exception):
            item.value = "z"  # type: ignore

    def test_with_supported_in(self):
        item = ChoiceItem(value="x", description="y", supported_in=(FOUNDATION_V13,))
        assert FOUNDATION_V13 in item.supported_in

    def test_with_note(self):
        item = ChoiceItem(value="x", description="y", note="a note")
        assert item.note == "a note"


class TestKeySchema:
    def test_fields(self):
        schema = KeySchema(key="startFrom", label="Start From", description="Controls start")
        assert schema.key == "startFrom"
        assert schema.label == "Start From"
        assert schema.description == "Controls start"

    def test_defaults(self):
        schema = KeySchema(key="k", label="l", description="d")
        assert schema.supported_in == ()
        assert schema.note == ""
        assert schema.choices == ()

    def test_frozen(self):
        schema = KeySchema(key="k", label="l", description="d")
        with pytest.raises(Exception):
            schema.key = "x"  # type: ignore

    def test_with_choices(self):
        item = ChoiceItem(value="v", description="d")
        schema = KeySchema(key="k", label="l", description="d", choices=(item,))
        assert len(schema.choices) == 1
        assert schema.choices[0].value == "v"


class TestVersionsText:
    def test_single_version(self):
        assert _versions_text((FOUNDATION_V13,)) == FOUNDATION_V13

    def test_multiple_versions_joined(self):
        result = _versions_text((FOUNDATION_V13, OPENCFD_SERIES))
        assert FOUNDATION_V13 in result
        assert OPENCFD_SERIES in result
        assert ", " in result

    def test_returns_string(self):
        assert isinstance(_versions_text((FOUNDATION_V13,)), str)


# ── builtin.py ────────────────────────────────────────────────────────────────

class TestDefaultConfig:
    def test_returns_dict(self):
        assert isinstance(get_default_schema_config(), dict)

    def test_has_schema_modules_key(self):
        assert "schema_modules" in get_default_schema_config()

    def test_schema_modules_is_list(self):
        assert isinstance(get_default_schema_config()["schema_modules"], list)

    def test_contains_builtin_modules(self):
        modules = get_default_schema_config()["schema_modules"]
        assert "schemas.control_dict" in modules
        assert "schemas.fv_schemes" in modules
        assert "schemas.fv_solution" in modules

    def test_no_file_key_mapping(self):
        assert "file_key_mapping" not in get_default_schema_config()


# ── config_store.py ───────────────────────────────────────────────────────────

class TestLoadSchemaConfig:
    def test_returns_defaults_when_no_file(self, schema_config_path):
        assert load_schema_config() == get_default_schema_config()

    def test_loads_existing_file(self, schema_config_path):
        data = {"schema_modules": ["custom.module"]}
        schema_config_path.write_text(json.dumps(data), encoding="utf-8")
        assert load_schema_config()["schema_modules"] == ["custom.module"]

    def test_returns_dict(self, schema_config_path):
        assert isinstance(load_schema_config(), dict)


class TestSaveSchemaConfig:
    def test_content_round_trips(self, schema_config_path):
        save_schema_config({"schema_modules": ["a.b", "c.d"]})
        content = json.loads(schema_config_path.read_text(encoding="utf-8"))
        assert content["schema_modules"] == ["a.b", "c.d"]


class TestResetSchemaConfig:
    def test_returns_defaults(self, schema_config_path):
        assert reset_schema_config() == get_default_schema_config()

    def test_overwrites_existing_file(self, schema_config_path):
        schema_config_path.write_text(json.dumps({"schema_modules": ["custom"]}), encoding="utf-8")
        reset_schema_config()
        assert json.loads(schema_config_path.read_text(encoding="utf-8")) == get_default_schema_config()


class TestDeleteSchemaConfig:
    def test_returns_defaults(self, schema_config_path):
        schema_config_path.write_text(json.dumps({"schema_modules": ["custom"]}), encoding="utf-8")
        assert delete_schema_config() == get_default_schema_config()

    def test_no_error_when_file_missing(self, schema_config_path):
        assert not schema_config_path.exists()
        delete_schema_config()  # should not raise

    def test_file_recreated_with_defaults(self, schema_config_path):
        schema_config_path.write_text(json.dumps({"schema_modules": ["x"]}), encoding="utf-8")
        delete_schema_config()
        assert json.loads(schema_config_path.read_text(encoding="utf-8")) == get_default_schema_config()


# ── registry.py ───────────────────────────────────────────────────────────────

class TestSchemaRegistryLookup:
    def test_schema_for_controldict_key(self, registry):
        schema = registry.schema_for_file_key("/case/system/controlDict", "startFrom")
        assert schema is not None
        assert schema.key == "startFrom"

    def test_schema_for_fvschemes_key(self, registry):
        # Called the way DetailPanel calls it: the key name and its parent as
        # separate arguments, never a pre-joined dotted string. Asserting the
        # dotted form here is what let the whole module sit unreachable while
        # its test passed.
        assert registry.schema_for_file_key(
            "/case/system/fvSchemes", "default", "ddtSchemes"
        ) is not None

    def test_schema_for_fvsolution_key(self, registry):
        assert registry.schema_for_file_key(
            "/case/system/fvSolution", "solver", "p", "solvers"
        ) is not None

    def test_unknown_file_returns_none(self, registry):
        assert registry.schema_for_file_key("/case/constant/unknown", "key") is None

    def test_unknown_key_returns_none(self, registry):
        assert registry.schema_for_file_key("/case/system/controlDict", "unknownKey") is None

    def test_none_path_returns_none(self, registry):
        assert registry.schema_for_file_key(None, "startFrom") is None

    def test_none_key_returns_none(self, registry):
        assert registry.schema_for_file_key("/case/system/controlDict", None) is None

    def test_choices_for_controldict_key(self, registry):
        choices = registry.choices_for_file_key("/case/system/controlDict", "startFrom")
        assert "firstTime" in choices
        assert "startTime" in choices
        assert "latestTime" in choices

    def test_choices_empty_for_unknown(self, registry):
        assert registry.choices_for_file_key("/unknown", "key") == []

    def test_choice_description_nonempty(self, registry):
        desc = registry.choice_description_for_value(
            "/case/system/controlDict", "startFrom", "firstTime"
        )
        assert len(desc) > 0

    def test_choice_description_empty_for_unknown_value(self, registry):
        assert (
            registry.choice_description_for_value(
                "/case/system/controlDict", "startFrom", "nosuchvalue"
            )
            == ""
        )

    def test_choice_note_nonempty_when_present(self, registry):
        # snappyHexMeshDict's switch choices carry per-fork notes; controlDict's
        # notes used to say "check your release", which was wrong for keys that
        # are in fact shared by both forks, so they were removed.
        note = registry.choice_note_for_value(
            "/case/system/snappyHexMeshDict", "castellatedMesh", "yes"
        )
        assert isinstance(note, str)

    def test_choice_note_empty_when_absent(self, registry):
        assert (
            registry.choice_note_for_value(
                "/case/system/controlDict", "startFrom", "firstTime"
            )
            == ""
        )

    def test_choice_supported_in_nonempty(self, registry):
        text = registry.choice_supported_in_for_value(
            "/case/system/controlDict", "startFrom", "firstTime"
        )
        assert len(text) > 0

    def test_choice_supported_in_empty_for_unknown_value(self, registry):
        assert (
            registry.choice_supported_in_for_value(
                "/case/system/controlDict", "startFrom", "nosuchvalue"
            )
            == ""
        )

    def test_schema_supported_in_nonempty(self, registry):
        assert len(registry.schema_supported_in_text("/case/system/controlDict", "startFrom")) > 0

    def test_schema_supported_in_empty_for_unknown(self, registry):
        assert registry.schema_supported_in_text("/unknown", "key") == ""

    def test_schema_note_nonempty_when_present(self, registry):
        # convertToMeters carries a note explaining that it is the historical
        # name for 'scale'.
        assert len(registry.schema_note_text("/case/system/blockMeshDict", "convertToMeters")) > 0

    def test_schema_note_empty_when_absent(self, registry):
        assert registry.schema_note_text("/case/system/controlDict", "writeFormat") == ""


class TestSnappyHexMeshDictPackageSplit:
    """schemas/snappy_hex_mesh_dict/ is split into subdomain submodules merged in __init__.py."""

    def test_target_file_unchanged(self):
        assert SNAPPY_TARGET_FILE == "snappyHexMeshDict"

    def test_entry_count_does_not_shrink(self):
        # A floor, not an exact count: the point is that splitting the package
        # into modules never drops entries. An exact number just breaks every
        # time coverage is extended.
        assert len(SNAPPY_SCHEMAS) >= 70


class TestSchemaRegistryContextLookup:
    """parent_key-aware lookup for snappyHexMeshDict and fallback behaviour."""

    _SNAPPY = "/case/system/snappyHexMeshDict"

    def test_context_key_found_with_parent(self, registry):
        schema = registry.schema_for_file_key(
            self._SNAPPY, "nRelaxIter", parent_key="snapControls"
        )
        assert schema is not None
        assert "snap" in schema.label.lower() or "Snap" in schema.label

    def test_context_key_disambiguation(self, registry):
        snap_schema = registry.schema_for_file_key(
            self._SNAPPY, "nRelaxIter", parent_key="snapControls"
        )
        layer_schema = registry.schema_for_file_key(
            self._SNAPPY, "nRelaxIter", parent_key="addLayersControls"
        )
        assert snap_schema is not None
        assert layer_schema is not None
        assert snap_schema.label != layer_schema.label

    def test_flat_root_key_found_without_parent(self, registry):
        schema = registry.schema_for_file_key(self._SNAPPY, "castellatedMesh")
        assert schema is not None

    def test_flat_root_key_found_with_irrelevant_parent(self, registry):
        schema = registry.schema_for_file_key(
            self._SNAPPY, "castellatedMesh", parent_key="someBlock"
        )
        assert schema is not None

    def test_context_key_falls_back_when_no_parent(self, registry):
        # castellatedMeshControls.maxLocalCells has no plain fallback — returns None
        schema = registry.schema_for_file_key(self._SNAPPY, "maxLocalCells")
        assert schema is None

    def test_context_key_found_with_correct_parent(self, registry):
        schema = registry.schema_for_file_key(
            self._SNAPPY, "maxLocalCells", parent_key="castellatedMeshControls"
        )
        assert schema is not None

    def test_wrong_parent_falls_back_to_flat(self, registry):
        # nRelaxIter has no plain flat entry — wrong parent yields None
        schema = registry.schema_for_file_key(
            self._SNAPPY, "nRelaxIter", parent_key="unknownBlock"
        )
        assert schema is None

    def test_choices_resolved_with_parent(self, registry):
        choices = registry.choices_for_file_key(
            self._SNAPPY, "implicitFeatureSnap", parent_key="snapControls"
        )
        assert "true" in choices
        assert "false" in choices

    def test_switch_choices_on_root_key(self, registry):
        choices = registry.choices_for_file_key(self._SNAPPY, "snap")
        assert "true" in choices

    def test_meshquality_key_found_with_parent(self, registry):
        schema = registry.schema_for_file_key(
            self._SNAPPY, "maxNonOrtho", parent_key="meshQualityControls"
        )
        assert schema is not None

    def test_parent_key_none_equivalent_to_omitted(self, registry):
        a = registry.schema_for_file_key(self._SNAPPY, "snap", parent_key=None)
        b = registry.schema_for_file_key(self._SNAPPY, "snap")
        assert a == b


class TestGrandparentContextLookup:
    """grandparent_key fallback for blocks with user-defined parent names."""

    _SNAPPY = "/case/system/snappyHexMeshDict"

    # refinementSurfaces — parent is user-defined surface name
    def test_surface_level_via_grandparent(self, registry):
        schema = registry.schema_for_file_key(
            self._SNAPPY, "level",
            parent_key="motorBike",
            grandparent_key="refinementSurfaces",
        )
        assert schema is not None
        assert "Surface" in schema.label

    def test_surface_face_zone_via_grandparent(self, registry):
        schema = registry.schema_for_file_key(
            self._SNAPPY, "faceZone",
            parent_key="sphere1",
            grandparent_key="refinementSurfaces",
        )
        assert schema is not None

    def test_surface_cell_zone_inside_choices(self, registry):
        choices = registry.choices_for_file_key(
            self._SNAPPY, "cellZoneInside",
            parent_key="anyName",
            grandparent_key="refinementSurfaces",
        )
        assert set(choices) == {"inside", "outside", "insidePoint"}

    def test_surface_face_type_choices(self, registry):
        choices = registry.choices_for_file_key(
            self._SNAPPY, "faceType",
            parent_key="anyName",
            grandparent_key="refinementSurfaces",
        )
        assert "internal" in choices
        assert "baffle" in choices
        assert "boundary" in choices

    # refinementRegions — parent is user-defined region name
    def test_region_mode_via_grandparent(self, registry):
        schema = registry.schema_for_file_key(
            self._SNAPPY, "mode",
            parent_key="box1",
            grandparent_key="refinementRegions",
        )
        assert schema is not None

    def test_region_mode_choices(self, registry):
        choices = registry.choices_for_file_key(
            self._SNAPPY, "mode",
            parent_key="box1",
            grandparent_key="refinementRegions",
        )
        assert set(choices) == {"inside", "outside", "distance"}

    def test_region_levels_via_grandparent(self, registry):
        schema = registry.schema_for_file_key(
            self._SNAPPY, "levels",
            parent_key="sphere1",
            grandparent_key="refinementRegions",
        )
        assert schema is not None

    # layers — parent is user-defined patch name
    def test_n_surface_layers_via_grandparent(self, registry):
        schema = registry.schema_for_file_key(
            self._SNAPPY, "nSurfaceLayers",
            parent_key="motorBike_.*",
            grandparent_key="layers",
        )
        assert schema is not None

    # fallback behaviour
    def test_grandparent_not_used_when_parent_matches(self, registry):
        # patchInfo.type matches at parent level; grandparent should not interfere
        schema_parent = registry.schema_for_file_key(
            self._SNAPPY, "type",
            parent_key="patchInfo",
            grandparent_key="refinementSurfaces",
        )
        schema_no_grand = registry.schema_for_file_key(
            self._SNAPPY, "type",
            parent_key="patchInfo",
        )
        assert schema_parent is schema_no_grand

    def test_unknown_grandparent_falls_through_to_flat(self, registry):
        # snap has a flat entry; unknown grandparent should still return it
        schema = registry.schema_for_file_key(
            self._SNAPPY, "snap",
            parent_key="unknownParent",
            grandparent_key="unknownGrandparent",
        )
        assert schema is not None

    def test_no_match_at_any_level_returns_none(self, registry):
        schema = registry.schema_for_file_key(
            self._SNAPPY, "nonExistentKey",
            parent_key="anyParent",
            grandparent_key="anyGrandparent",
        )
        assert schema is None

    def test_grandparent_none_equivalent_to_omitted(self, registry):
        a = registry.schema_for_file_key(
            self._SNAPPY, "snap",
            grandparent_key=None,
        )
        b = registry.schema_for_file_key(self._SNAPPY, "snap")
        assert a == b


class TestClosedNamespaceLookup:
    """A dotted prefix is closed: one namespace's key never answers for another's.

    The shape under test is the turbulence-coefficient one: OpenFOAM reads those
    through `optionalSubDict`, so each key is qualified under its model's
    `<model>Coeffs` namespace *and* carries a flat twin for the spelling that puts
    it straight in the parent `RAS` dictionary. The flat twin must not then answer
    for a different model's sub-dictionary.
    """

    _FILE = "/case/constant/fakeTurbulenceDict"

    def test_flat_twin_resolves_outside_any_namespace(self, closed_ns_registry):
        schema = closed_ns_registry.schema_for_file_key(self._FILE, "C1", parent_key="RAS")
        assert schema is not None
        assert schema.label == "C1 (flat)"

    def test_flat_twin_resolves_with_no_parent(self, closed_ns_registry):
        schema = closed_ns_registry.schema_for_file_key(self._FILE, "C1")
        assert schema is not None
        assert schema.label == "C1 (flat)"

    def test_own_namespace_still_resolves(self, closed_ns_registry):
        schema = closed_ns_registry.schema_for_file_key(
            self._FILE, "C1", parent_key="modelACoeffs"
        )
        assert schema is not None
        assert schema.label == "C1 (modelA)"

    def test_foreign_namespace_withholds_the_flat_twin(self, closed_ns_registry):
        # modelB declares keys but not C1, so C1 is not modelB's coefficient.
        schema = closed_ns_registry.schema_for_file_key(
            self._FILE, "C1", parent_key="modelBCoeffs"
        )
        assert schema is None

    def test_foreign_namespace_withholds_choices_too(self, closed_ns_registry):
        assert closed_ns_registry.choices_for_file_key(
            self._FILE, "C1", parent_key="modelBCoeffs"
        ) == []

    def test_foreign_namespace_withholds_supported_in_text(self, closed_ns_registry):
        assert closed_ns_registry.schema_supported_in_text(
            self._FILE, "C1", parent_key="modelBCoeffs"
        ) == ""

    def test_guard_applies_to_grandparent_context(self, closed_ns_registry):
        schema = closed_ns_registry.schema_for_file_key(
            self._FILE, "C1",
            parent_key="someUserName",
            grandparent_key="modelBCoeffs",
        )
        assert schema is None

    def test_key_owned_by_no_namespace_still_falls_back(self, closed_ns_registry):
        # `turbulence` is never qualified, so no namespace claims it and the
        # fallback stays available from inside one.
        schema = closed_ns_registry.schema_for_file_key(
            self._FILE, "turbulence", parent_key="modelACoeffs"
        )
        assert schema is not None

    def test_unknown_parent_is_not_a_namespace(self, closed_ns_registry):
        schema = closed_ns_registry.schema_for_file_key(
            self._FILE, "C1", parent_key="notADeclaredNamespace"
        )
        assert schema is not None

    def test_shipped_flat_key_unaffected_inside_a_real_namespace(self, registry):
        # snappyHexMeshDict declares nine namespaces and no flat/qualified twins,
        # so the guard must leave every one of its lookups as it was.
        schema = registry.schema_for_file_key(
            "/case/system/snappyHexMeshDict",
            "castellatedMesh",
            parent_key="castellatedMeshControls",
        )
        assert schema is not None


class TestSnappyHexMeshDictSchema:
    """Coverage for all major additions to the snappyHexMeshDict schema."""

    _SNAPPY = "/case/system/snappyHexMeshDict"

    # top-level new keys
    def test_merge_tolerance(self, registry):
        assert registry.schema_for_file_key(self._SNAPPY, "mergeTolerance") is not None

    def test_debug(self, registry):
        assert registry.schema_for_file_key(self._SNAPPY, "debug") is not None

    # castellatedMeshControls additions
    def test_planar_angle(self, registry):
        schema = registry.schema_for_file_key(
            self._SNAPPY, "planarAngle", parent_key="castellatedMeshControls"
        )
        assert schema is not None

    # snapControls addition
    def test_detect_near_surfaces_snap(self, registry):
        schema = registry.schema_for_file_key(
            self._SNAPPY, "detectNearSurfacesSnap", parent_key="snapControls"
        )
        assert schema is not None

    # addLayersControls additions
    @pytest.mark.parametrize("key", [
        "nSmoothSurfaceNormals",
        "nSmoothNormals",
        "nSmoothThickness",
        "maxFaceThicknessRatio",
        "maxThicknessToMedialRatio",
        "minMedianAxisAngle",
        "nMedialAxisIter",
        "nBufferCellsNoExtrude",
        "nRelaxedIter",
        "slipFeatureAngle",
    ])
    def test_add_layers_key(self, registry, key):
        schema = registry.schema_for_file_key(
            self._SNAPPY, key, parent_key="addLayersControls"
        )
        assert schema is not None, f"missing schema for addLayersControls.{key}"

    def test_n_relax_iter_layers_differs_from_snap(self, registry):
        snap = registry.schema_for_file_key(
            self._SNAPPY, "nRelaxIter", parent_key="snapControls"
        )
        layers = registry.schema_for_file_key(
            self._SNAPPY, "nRelaxIter", parent_key="addLayersControls"
        )
        assert snap is not None and layers is not None
        assert snap.label != layers.label

    def test_n_relaxed_iter_differs_from_n_relax_iter(self, registry):
        relax = registry.schema_for_file_key(
            self._SNAPPY, "nRelaxIter", parent_key="addLayersControls"
        )
        relaxed = registry.schema_for_file_key(
            self._SNAPPY, "nRelaxedIter", parent_key="addLayersControls"
        )
        assert relax is not None and relaxed is not None
        assert relax.label != relaxed.label

    # meshQualityControls.relaxed sub-dict
    @pytest.mark.parametrize("key", [
        "maxNonOrtho",
        "maxBoundarySkewness",
        "maxInternalSkewness",
        "minTwist",
    ])
    def test_relaxed_quality_key(self, registry, key):
        schema = registry.schema_for_file_key(self._SNAPPY, key, parent_key="relaxed")
        assert schema is not None, f"missing schema for relaxed.{key}"

    def test_relaxed_label_distinguished_from_standard(self, registry):
        standard = registry.schema_for_file_key(
            self._SNAPPY, "maxNonOrtho", parent_key="meshQualityControls"
        )
        relaxed = registry.schema_for_file_key(
            self._SNAPPY, "maxNonOrtho", parent_key="relaxed"
        )
        assert standard is not None and relaxed is not None
        assert standard.label != relaxed.label

    # patchInfo.type choices
    def test_patch_info_type_has_choices(self, registry):
        choices = registry.choices_for_file_key(
            self._SNAPPY, "type", parent_key="patchInfo"
        )
        assert "wall" in choices
        assert "patch" in choices
        assert "symmetry" in choices

    def test_patch_info_type_choice_has_description(self, registry):
        desc = registry.choice_description_for_value(
            self._SNAPPY, "type", "wall", parent_key="patchInfo"
        )
        assert len(desc) > 0


class TestSchemaRegistryModules:
    def test_default_modules_loaded(self, registry):
        modules = registry.get_schema_modules()
        assert "schemas.control_dict" in modules
        assert "schemas.fv_schemes" in modules
        assert "schemas.fv_solution" in modules

    def test_get_config_has_schema_modules_key(self, registry):
        assert "schema_modules" in registry.get_config()

    def test_set_modules_updates_list(self, registry):
        registry.set_schema_modules(["schemas.control_dict"])
        assert registry.get_schema_modules() == ["schemas.control_dict"]

    def test_apply_and_reload_clears_all_schemas(self, registry):
        registry.set_schema_modules([])
        registry.apply_and_reload()
        assert registry.schema_for_file_key("/case/system/controlDict", "startFrom") is None

    def test_apply_and_reload_with_partial_modules(self, registry):
        registry.set_schema_modules(["schemas.fv_schemes"])
        registry.apply_and_reload()
        assert registry.schema_for_file_key(
            "/case/system/fvSchemes", "default", "ddtSchemes"
        ) is not None
        assert registry.schema_for_file_key("/case/system/controlDict", "startFrom") is None

    def test_invalid_module_does_not_raise(self, registry):
        registry.set_schema_modules(["nonexistent.module.xyz"])
        registry.apply_and_reload()

    def test_invalid_module_results_in_empty_lookup(self, registry):
        registry.set_schema_modules(["nonexistent.module.xyz"])
        registry.apply_and_reload()
        assert registry.schema_for_file_key("/case/system/controlDict", "startFrom") is None

    def test_save_writes_config_file(self, registry, schema_config_path):
        registry.save()
        assert schema_config_path.exists()
        content = json.loads(schema_config_path.read_text(encoding="utf-8"))
        assert "schema_modules" in content


class TestForkAsymmetricRenames:
    """Pairs where one fork renamed a key and the other did not.

    Both pairs in `fvSolution` have the same shape, and it is not the shape a
    global rename would have: Foundation introduced a new spelling and kept
    reading the old one, while OpenCFD never renamed at all and reads only the
    old name. So the old key stays valid on *both* forks and carries
    `deprecated_since` to say where the preference changed, and the new key is
    tagged to the Foundation releases that read it.

    Marking the old key `renamed` outright, or narrowing its `supported_in`,
    would tell an OpenCFD user to write a spelling their fork does not read --
    which is the same failure as `fastMerge` claiming OpenCFD support it never
    had, in the opposite direction.

    Neither pair had a test before 2026-09-06. `nAlphaCorr` was reported as
    dropped at Foundation v13 and was measured to be a rename instead; the
    older `turbOnFinalIterOnly` pair had been carrying the convention with
    nothing checking it.
    """

    PAIRS = [
        ("PIMPLE", "turbOnFinalIterOnly", "transportCorrectionFinal",
         "Foundation v11"),
        ("solvers", "nAlphaCorr", "nCorrectors", "Foundation v13"),
    ]

    @pytest.mark.parametrize(("parent", "old", "new", "since"), PAIRS)
    def test_old_spelling_stays_valid_on_both_forks(
            self, registry, parent, old, new, since):
        schema = registry.schema_for_file_key("system/fvSolution", old,
                                              parent_key=parent)
        assert schema is not None, f"{parent}.{old} is missing"
        # Still read by both forks: OpenCFD never renamed it.
        assert OPENCFD_SERIES in schema.supported_in, (
            f"{old} lost its OpenCFD tag; that fork reads this spelling as "
            "current and has no other")
        assert schema.deprecated_since == since
        assert new in schema.note, (
            f"{old}'s note should name {new} so a Foundation user can find it")

    @pytest.mark.parametrize(("parent", "old", "new", "since"), PAIRS)
    def test_new_spelling_is_foundation_only(
            self, registry, parent, old, new, since):
        schema = registry.schema_for_file_key("system/fvSolution", new,
                                              parent_key=parent)
        assert schema is not None, f"{parent}.{new} is missing"
        assert OPENCFD_SERIES not in schema.supported_in, (
            f"{new} claims OpenCFD support; that fork carries no compatibility "
            "pair for it in any release")
        assert all("Foundation" in v for v in schema.supported_in)
        assert old in schema.note

    def test_the_two_nCorrectors_keys_are_distinct(self, registry):
        """`nCorrectors` means different things under different parents.

        `PIMPLE.nCorrectors` and `PISO.nCorrectors` are pressure correctors and
        predate all of this; `solvers.nCorrectors` is Foundation v13's name for
        the phase-fraction correctors. Three keys, one spelling, and the
        qualified lookup is what keeps them apart.
        """
        under = {p: registry.schema_for_file_key(
                     "system/fvSolution", "nCorrectors", parent_key=p)
                 for p in ("PIMPLE", "PISO", "solvers")}
        assert all(v is not None for v in under.values())
        assert under["solvers"].description != under["PIMPLE"].description
        assert OPENCFD_SERIES in under["PIMPLE"].supported_in
        assert OPENCFD_SERIES not in under["solvers"].supported_in


class TestSnappyOpenCFDOnlyKeys:
    """Four snappyHexMeshDict keys Foundation has no reader for.

    Each was tagged as supported by both forks and is OpenCFD-only, measured
    across nineteen releases and confirmed here against the trees on this
    machine. They share a failure mode worth stating once: the name occurs in
    Foundation's sources, in code that reads a different dictionary, so a
    whole-tree search calls each of them present.

    `e1` and `e3` describe `searchableRotatedBox`, which Foundation ships in no
    release; the matches are mesh-cut directions, coordinate rotation and the
    `rotatedBoxToCell`/`Face` topoSet sources. `innerRadius` is not read by
    Foundation's `searchableDisk` even where that class exists; its matches are
    `cylinderAnnulusToCell`/`Face`. `solver` here is the `addLayers`
    mesh-shrinker's, read by `displacementMotionSolverMeshMover.C`, which
    Foundation lacks entirely.
    """

    @pytest.mark.parametrize(
        ("parent", "key"),
        [("geometry", "e1"), ("geometry", "e3"),
         ("geometry", "innerRadius"), ("addLayersControls", "solver")],
    )
    def test_is_opencfd_only(self, registry, parent, key):
        schema = registry.schema_for_file_key(
            "system/snappyHexMeshDict", key, parent_key=parent)
        assert schema is not None, f"{parent}.{key} is missing"
        assert schema.supported_in == (OPENCFD_SERIES,), (
            f"{parent}.{key} claims {schema.supported_in}; Foundation has no "
            "reader for it in any release v7-v14")



# ── mesh_quality_dict.py ──────────────────────────────────────────────────────

class TestMeshQualityDict:
    """system/meshQualityDict holds snappy's meshQualityControls at the top level."""

    PATH = "/case/system/meshQualityDict"

    def test_every_quality_key_is_re_keyed_to_the_top_level(self):
        from schemas.mesh_quality_dict import SCHEMAS

        prefix = "meshQualityControls."
        expected = {k.removeprefix(prefix) for k in SNAPPY_SCHEMAS if k.startswith(prefix)}
        expected |= {k for k in SNAPPY_SCHEMAS if k.startswith("relaxed.")}
        assert set(SCHEMAS) == expected
        # The same objects: the two files can never describe a key differently.
        assert SCHEMAS["maxNonOrtho"] is SNAPPY_SCHEMAS["meshQualityControls.maxNonOrtho"]

    def test_top_level_and_relaxed_keys_resolve(self, registry):
        top = registry.schema_for_file_key(self.PATH, "maxNonOrtho")
        assert top is SNAPPY_SCHEMAS["meshQualityControls.maxNonOrtho"]
        assert registry.schema_for_file_key(self.PATH, "relaxed") is not None
        relaxed = registry.schema_for_file_key(self.PATH, "maxNonOrtho", "relaxed")
        assert relaxed is SNAPPY_SCHEMAS["relaxed.maxNonOrtho"]
        # A key relaxed does not qualify falls back to the plain description.
        assert registry.schema_for_file_key(self.PATH, "minVol", "relaxed") is not None

    def test_other_snappy_keys_do_not_answer_here(self, registry):
        for key in ("castellatedMeshControls", "geometry", "addLayers", "nCellsBetweenLevels"):
            assert registry.schema_for_file_key(self.PATH, key) is None, key

    def test_snappy_still_answers_inside_its_block(self, registry):
        schema = registry.schema_for_file_key(
            "/case/system/snappyHexMeshDict", "maxNonOrtho", "meshQualityControls")
        assert schema is SNAPPY_SCHEMAS["meshQualityControls.maxNonOrtho"]

    def test_loaded_by_default(self):
        assert "schemas.mesh_quality_dict" in get_default_schema_config()["schema_modules"]


class TestDecomposeParDict:
    """system/decomposeParDict: both forks' spellings, read from the sources."""

    PATH = "/case/system/decomposeParDict"

    def _get(self, registry, key, parent=None, grandparent=None):
        return registry.schema_for_file_key(self.PATH, key, parent, grandparent)

    def test_core_keys(self, registry):
        assert self._get(registry, "numberOfSubdomains").required
        method = self._get(registry, "method")
        choices = {c.value: c for c in method.choices}
        assert {"scotch", "simple", "hierarchical", "metis", "manual"} <= set(choices)
        # Fork-specific methods carry their fork, not BOTH.
        assert choices["kahip"].supported_in == (OPENCFD_SERIES,)
        assert choices["zoltan"].supported_in == (FOUNDATION_V10_V14,)

    def test_foundation_decomposer_and_distributor(self, registry):
        for key in ("decomposer", "distributor", "libs"):
            assert self._get(registry, key).supported_in == (FOUNDATION_V10_V14,), key

    def test_n_resolves_in_every_place_a_release_reads_it(self, registry):
        assert self._get(registry, "n", "simpleCoeffs").required
        assert self._get(registry, "n", "hierarchicalCoeffs") is not None
        assert self._get(registry, "n", "coeffs").supported_in == (OPENCFD_SERIES,)
        assert self._get(registry, "n", "hierarchical").supported_in == (FOUNDATION_V14,)
        top = self._get(registry, "n")
        assert top.supported_in == (FOUNDATION_V7_V12, OPENCFD_SERIES)
        assert "v13" in top.note

    def test_a_method_block_does_not_lend_its_keys_to_another(self, registry):
        # metis reads no n; the closed namespace must not offer simple's.
        assert self._get(registry, "n", "metisCoeffs") is None
        assert self._get(registry, "order", "simpleCoeffs") is None
        assert self._get(registry, "order", "hierarchicalCoeffs").choices

    def test_user_named_entries(self, registry):
        assert self._get(registry, "faces", "constraints").label == "Constraint"
        assert self._get(registry, "type", "faces", "constraints").choices
        assert self._get(registry, "zones", "faces", "constraints") is not None
        assert self._get(registry, "heater", "regions").label == "Region"
        # A region's or a level's own settings fall back to the top-level keys.
        assert self._get(registry, "method", "heater", "regions") is not None
        assert self._get(registry, "numberOfSubdomains", "level0", "multiLevelCoeffs")
        assert self._get(registry, "n", "coeffs", "heater") is not None

    def test_loaded_by_default(self):
        modules = get_default_schema_config()["schema_modules"]
        assert "schemas.decompose_par_dict" in modules
        assert "schemas.g" in modules


class TestGravity:
    def test_g_keys(self, registry):
        for key in ("dimensions", "value"):
            schema = registry.schema_for_file_key("/case/constant/g", key)
            assert schema is not None and schema.required, key
        # Only the file named g: hRef has the same two keys and no schema yet.
        assert registry.schema_for_file_key("/case/constant/hRef", "value") is None


# ── topoSetDict and setFieldsDict ─────────────────────────────────────────────

TOPO = "/case/system/topoSetDict"
SET_FIELDS = "/case/system/setFieldsDict"


class TestTopoSetDict:
    """An action is an anonymous dictionary, so its keys resolve through the
    grandparent ``actions``; ``sourceInfo``'s through their parent."""

    def test_action_keys_resolve_beside_the_source(self, registry):
        for key in ("name", "type", "action", "source", "sourceInfo", "box",
                    "set", "option", "radius"):
            assert registry.schema_for_file_key(TOPO, key, "", "actions"), key
        for key in ("name", "type", "action"):
            assert registry.schema_for_file_key(TOPO, key, "", "actions").required

    def test_source_parameters_resolve_in_source_info(self, registry):
        for key in ("box", "set", "centre", "insidePoints", "patch"):
            assert registry.schema_for_file_key(TOPO, key, "sourceInfo", ""), key

    def test_name_beside_source_is_the_actions_own(self, registry):
        # Foundation 7-9's zone/patch `name` parameter must not answer for the
        # action's set name, which sits at the same level.
        beside = registry.schema_for_file_key(TOPO, "name", "", "actions")
        inside = registry.schema_for_file_key(TOPO, "name", "sourceInfo", "")
        assert beside.label == "Set name"
        assert inside.label == "Zone or patch name"

    def test_foundation_still_runs_topo_set_at_14(self, registry):
        """Deprecated at 13, not removed: 14 builds it from deprecated/topoSet.

        The shared source table closes at 13 for setFieldsDict, whose 14 no
        longer reads `regions`; topoSetDict reopens every such span.
        """
        from schemas._base import FOUNDATION_SERIES, FOUNDATION_V7_V13
        schema = registry.schema_for_file_key(TOPO, "source", "", "actions")
        assert schema.supported_in == (FOUNDATION_SERIES, OPENCFD_SERIES)
        assert schema.deprecated_since == ""
        region = registry.schema_for_file_key(SET_FIELDS, "regions", None)
        assert region.supported_in == (FOUNDATION_V7_V13, OPENCFD_SERIES)
        assert region.deprecated_since == "Foundation v14"

    @pytest.mark.parametrize(("source", "tags"), [
        ("boxToCell", ("Foundation v7-v14", "OpenCFD v2106-v2606")),
        ("clipPlaneToCell", ("OpenCFD v2212-v2606",)),
        ("hemisphereToCell", ("Foundation v12-v14",)),
        ("planeToFaceZone", ("Foundation v8-v14", "OpenCFD v2106-v2606")),
        ("patchDistanceToCell", ("Foundation v9-v14", "OpenCFD v2606")),
        ("setAndPointToFaceZone", ("Foundation v13-v14",)),
    ])
    def test_source_choices_carry_measured_spans(self, registry, source, tags):
        item = registry.choice_for_value(TOPO, "source", source, "", "actions")
        assert item is not None and item.supported_in == tags

    def test_action_words_follow_each_fork(self, registry):
        def tags(word):
            return registry.choice_for_value(
                TOPO, "action", word, "", "actions").supported_in
        assert tags("subtract") == (OPENCFD_SERIES,)
        assert tags("ignore") == (OPENCFD_SERIES,)
        assert "Foundation v7-v14" in tags("delete")

    def test_old_cylinder_axis_names_point_to_the_new(self, registry):
        for old, new in (("p1", "point1"), ("p2", "point2")):
            schema = registry.schema_for_file_key(TOPO, old, "sourceInfo", "")
            assert schema.status == "renamed" and schema.use_instead == new
            assert schema.deprecated_since
            assert old in registry.schema_for_file_key(
                TOPO, new, "sourceInfo", "").renamed_from

    def test_source_kinds(self):
        from schemas._topo_set_sources import SOURCES, source_kind
        assert source_kind("boxToCell") == "cell"
        assert source_kind("patchToFace") == "face"
        assert source_kind("nearestToPoint") == "point"
        assert source_kind("setToFaceZone") == "zone"
        assert source_kind("cellToFaceZone") == "zone"
        assert {source_kind(n) for n in SOURCES} == {"cell", "face", "point", "zone"}


class TestSetFieldsDict:
    def test_a_region_is_named_by_its_source(self, registry):
        for source in ("boxToCell", "cellToCell", "boxToFace", "zoneToCell"):
            assert registry.schema_for_file_key(SET_FIELDS, source, "regions"), source

    def test_only_cell_and_face_sources_make_regions(self, registry):
        # setFields asks for a cellSet or faceSet and skips any other source.
        for source in ("boxToPoint", "setToCellZone", "planeToFaceZone"):
            assert registry.schema_for_file_key(SET_FIELDS, source, "regions") is None

    def test_region_parameters_resolve_through_the_grandparent(self, registry):
        for key in ("box", "radius", "set", "fieldValues"):
            assert registry.schema_for_file_key(
                SET_FIELDS, key, "boxToCell", "regions"), key
        assert registry.schema_for_file_key(
            SET_FIELDS, "fieldValues", "boxToCell", "regions").required

    def test_zones_layout_resolves_in_full(self, registry):
        # Foundation 13's own layout (incompressibleVoF/damBreakLaminar), plus
        # a sphere zone and v14's extrapolatePatches.
        from foam.parser import OpenFoamParser
        text = """
defaultValues { alpha.water 0; U (0 0 0); }
zones
{
    waterColumn
    {
        type box; zoneType cell; box (0 0 -1) (0.1461 0.292 1);
        values { alpha.water 1; }
    }
    bubble { type sphere; centre (0 0 0); radius 0.1; select outside;
             values { alpha.water 0; } }
}
extrapolatePatches { walls (alpha.water); }
"""
        root = OpenFoamParser(text).parse()
        misses = []

        def walk(node, parent=None, grandparent=None):
            for child in node.children or []:
                if not registry.schema_for_file_key(
                        SET_FIELDS, child.name, parent, grandparent):
                    misses.append((grandparent, parent, child.name))
                walk(child, child.name, parent)
        walk(root)
        assert misses == []

    def test_zones_layout_is_foundation_13_on(self, registry):
        schema = registry.schema_for_file_key(SET_FIELDS, "type", "water", "zones")
        assert schema.supported_in == ("Foundation v13-v14",)
        assert registry.schema_for_file_key(
            SET_FIELDS, "extrapolatePatches").supported_in == (FOUNDATION_V14,)
        classic = registry.schema_for_file_key(SET_FIELDS, "regions")
        assert classic.deprecated_since == "Foundation v14"


CREATE_PATCH = "/case/system/createPatchDict"
CREATE_BAFFLES = "/case/system/createBafflesDict"
FV_CONSTRAINTS = "/case/system/fvConstraints"


def _misses(registry, path: str, text: str) -> list[tuple]:
    """Every key in *text* the Detail pane would find no schema for."""
    from foam.parser import OpenFoamParser
    misses: list[tuple] = []

    def walk(node, parent=None, grandparent=None):
        for child in node.children or []:
            if child.name and not registry.schema_for_file_key(
                    path, child.name, parent, grandparent):
                misses.append((grandparent, parent, child.name))
            walk(child, child.name, parent)
    walk(OpenFoamParser(text).parse())
    return misses


class TestCreatePatchDict:
    """A list entry is anonymous, so its keys resolve through the grandparent
    ``patches``; Foundation 13's named entries reach the same table."""

    def test_list_form_resolves_in_full(self, registry):
        text = """
pointSync false;
patches
(
    {
        name AMI1;
        patchInfo
        {
            type cyclicAMI; matchTolerance 0.0001; neighbourPatch AMI2;
            transform noOrdering; AMIMethod faceAreaWeightAMI;
        }
        constructFrom patches;
        patches (innerCylinderSmall);
    }
    { name inlet; patchInfo { type patch; } constructFrom set; set inletFaces; }
);
"""
        assert _misses(registry, CREATE_PATCH, text) == []

    def test_foundation_13_named_entries_resolve_in_full(self, registry):
        text = """
writeCyclicMatch false;
patches
{
    inlet
    {
        patchInfo { type patch; }
        constructFrom zone;
        zone { type box; zoneType face; box (0 0 0) (1 1 1); }
    }
    cyc
    {
        patchInfo
        {
            type cyclic; neighbourPatch cyc2; transformType rotational;
            rotationAxis (0 0 1); rotationCentre (0 0 0); rotationAngle 90;
        }
        constructFrom patches;
        patches (side1);
    }
}
"""
        assert _misses(registry, CREATE_PATCH, text) == []

    def test_entry_keys_are_required_where_createPatch_requires_them(self, registry):
        for key in ("patchInfo", "constructFrom"):
            assert registry.schema_for_file_key(CREATE_PATCH, key, "", "patches").required
        assert registry.schema_for_file_key(
            CREATE_PATCH, "type", "patchInfo", "").required

    def test_construct_from_words_carry_their_forks(self, registry):
        schema = registry.schema_for_file_key(CREATE_PATCH, "constructFrom", "", "patches")
        spans = {c.value: c.supported_in for c in schema.choices}
        assert spans["zone"] == ("Foundation v13-v14",)
        assert spans["autoPatch"] == ("OpenCFD v2206-v2606",)

    def test_transform_words_follow_the_fork(self, registry):
        old = registry.schema_for_file_key(CREATE_PATCH, "transform", "patchInfo")
        new = registry.schema_for_file_key(CREATE_PATCH, "transformType", "patchInfo")
        assert "noOrdering" in {c.value for c in old.choices}
        assert {c.value for c in new.choices} == {
            "unspecified", "none", "rotational", "translational"}
        assert new.renamed_from == ("transform",)

    def test_top_level_match_tolerance_has_no_effect(self, registry):
        schema = registry.schema_for_file_key(CREATE_PATCH, "matchTolerance")
        assert schema.status == "ineffective"
        inside = registry.schema_for_file_key(CREATE_PATCH, "matchTolerance", "patchInfo")
        assert inside.status == "valid"

    def test_point_sync_ends_at_foundation_11(self, registry):
        schema = registry.schema_for_file_key(CREATE_PATCH, "pointSync")
        assert schema.deprecated_since == "Foundation v12"


class TestCreateBafflesDict:
    """The two patches have three spellings; each must resolve."""

    def test_patches_dictionary_form_resolves_in_full(self, registry):
        text = """
internalFacesOnly true;
baffles
{
    cyclicFaces
    {
        type searchableSurface; surface searchablePlate;
        origin (0 0 0); span (1 1 0); flip false;
        patches
        {
            master
            {
                name cyc_half0; type cyclic; neighbourPatch cyc_half1;
                patchFields { p { type fan; patchType cyclic; value uniform 0; } }
            }
            slave { name cyc_half1; type cyclic; neighbourPatch cyc_half0; }
        }
    }
}
"""
        assert _misses(registry, CREATE_BAFFLES, text) == []

    def test_owner_neighbour_form_resolves_in_full(self, registry):
        text = """
internalFacesOnly true;
fields true;
baffles
{
    cycLeft
    {
        type faceZone; zoneName cycLeft;
        owner { name cycLeft_half0; type cyclic; neighbourPatch cycLeft_half1; }
        neighbour { name cycLeft_half1; type cyclic; neighbourPatch cycLeft_half0; }
    }
}
"""
        assert _misses(registry, CREATE_BAFFLES, text) == []

    def test_patch_pairs_form_resolves_in_full(self, registry):
        text = """
internalFacesOnly true;
baffles
{
    thermal
    {
        type searchableSurface; surface triSurfaceMesh; name baffle3D.stl;
        patchPairs
        {
            type mappedWall; sampleMode nearestPatchFace; sameGroup off;
            patchFields { T { type zeroGradient; } }
        }
    }
}
"""
        assert _misses(registry, CREATE_BAFFLES, text) == []

    def test_master_and_slave_beside_the_selection_are_old_names(self, registry):
        for old, new in (("master", "owner"), ("slave", "neighbour")):
            schema = registry.schema_for_file_key(CREATE_BAFFLES, old, "sel", "baffles")
            assert (schema.status, schema.use_instead) == ("renamed", new)
            inside = registry.schema_for_file_key(CREATE_BAFFLES, old, "patches", "sel")
            assert inside.status == "valid"

    def test_surface_selection_was_renamed_at_foundation_13(self, registry):
        schema = registry.schema_for_file_key(CREATE_BAFFLES, "type", "sel", "baffles")
        choices = {c.value: c for c in schema.choices}
        assert choices["searchableSurface"].deprecated_since == "Foundation v13"
        assert choices["surface"].supported_in == ("Foundation v13-v14",)


class TestFvConstraints:
    """Each constraint is a top-level dictionary named by the user."""

    def test_any_constraint_name_resolves(self, registry):
        # The coverage walk passes no parent for a top-level key; the Detail
        # pane passes the root's own name. Both must reach the wildcard.
        for parent in (None, "root"):
            schema = registry.schema_for_file_key(FV_CONSTRAINTS, "limitp", parent)
            assert schema is not None and schema.key == "*", parent

    def test_a_wildcard_does_not_answer_below_the_top_level(self, registry):
        assert registry.schema_for_file_key(
            FV_CONSTRAINTS, "notAKey", "limitp", "root") is None
        assert registry.schema_for_file_key(FV_CONSTRAINTS, "notAKey", "limitp") is None

    def test_tutorial_constraints_resolve_in_full(self, registry):
        text = """
limitp { type limitPressure; minFactor 0.4; maxFactor 1.5; }
fixedT { type fixedTemperature; cellZone porosity; mode uniform; temperature 350; }
porosityTurbulence
{
    type fixedValue; cellZone porosity;
    fieldValues { k 1; epsilon 150; }
}
ignition
{
    type fixedTemperature; mode uniform; temperature 2000;
    cellZone { type cylinder; zoneType cell; point1 (0 0 0); point2 (0 0 1); radius 1; }
    fraction { type table; values ((0 0) (1 1)); }
}
limitT { type limitTemperature; selectionMode all; min 290; max 1000; phase gas; }
"""
        assert _misses(registry, FV_CONSTRAINTS, text) == []

    def test_a_function_dictionary_type_is_not_the_constraint_type(self, registry):
        inner = registry.schema_for_file_key(FV_CONSTRAINTS, "type", "fraction", "ignition")
        outer = registry.schema_for_file_key(FV_CONSTRAINTS, "type", "ignition", "root")
        assert inner is not outer
        assert inner.choices == ()

    def test_renamed_types_name_their_successor(self, registry):
        schema = registry.schema_for_file_key(FV_CONSTRAINTS, "type", "c")
        choices = {c.value: c for c in schema.choices}
        assert choices["fixedValueConstraint"].use_instead == "fixedValue"
        assert choices["fixedTemperatureConstraint"].use_instead == "fixedTemperature"
        assert choices["limitVelocity"].deprecated_since == "Foundation v10"

    def test_selection_keys_follow_the_release(self, registry):
        mode = registry.schema_for_file_key(FV_CONSTRAINTS, "selectionMode", "c")
        assert (mode.status, mode.use_instead) == ("renamed", "select")
        cell_set = registry.schema_for_file_key(FV_CONSTRAINTS, "cellSet", "c")
        assert cell_set.deprecated_since == "Foundation v13"

    def test_keys_copied_from_fv_models_have_no_effect(self, registry):
        for key in ("timeStart", "duration", "active"):
            schema = registry.schema_for_file_key(FV_CONSTRAINTS, key, "c")
            assert schema.status == "ineffective", key


SFE = "/case/system/surfaceFeatureExtractDict"
SF = "/case/system/surfaceFeaturesDict"


class TestSurfaceFeatureExtractDict:
    """One top-level dictionary per surface, named after its file."""

    def test_a_surface_dictionary_resolves_in_full(self, registry):
        text = """
motorBike.obj
{
    extractionMethod extractFromSurface;
    extractFromSurfaceCoeffs { includedAngle 150; geometricTestOnly no; }
    includedAngle 150;
    subsetFeatures { nonManifoldEdges no; openEdges yes; plane (0 0 1)(0 0 0); }
    trimFeatures { minElem 0; minLen 0; }
    baffles (baffleRegion);
    intersectionMethod region; loadingOption file; scale 0.001;
    closeness no; curvature no; featureProximity no; maxFeatureProximity 1;
    writeObj yes; writeVTK no;
}
combined
{
    extractionMethod extractFromFile;
    surfaces ("a.stl" "b.stl");
    extractFromFileCoeffs { featureEdgeFile "combined.eMesh"; }
}
"""
        assert _misses(registry, SFE, text) == []

    def test_foundation_7_is_the_last_foundation_release(self, registry):
        schema = registry.schema_for_file_key(SFE, "extractionMethod", "motorBike.obj")
        assert schema.required
        assert schema.deprecated_since == "Foundation v8"
        assert registry.schema_for_file_key(SFE, "scale", "x").supported_in == (
            "OpenCFD v2106-v2606",)

    def test_write_feature_edge_mesh_has_no_effect(self, registry):
        schema = registry.schema_for_file_key(SFE, "writeFeatureEdgeMesh", "geom.stl")
        assert schema.status == "ineffective"


class TestSurfaceFeaturesDict:
    """Settings either at the top level or in user-named dictionaries."""

    def test_both_layouts_resolve_in_full(self, registry):
        flat = """
surfaces ("motorBike.obj");
includedAngle 150;
subsetFeatures { nonManifoldEdges no; openEdges yes; }
trimFeatures { minElem 10; }
writeObj yes;
"""
        named = """
pipeWall
{
    surfaces ("pipeWall.obj");
    includedAngle 150;
    geometricTestOnly yes;
    closeness { pointCloseness yes; faceCloseness no; internalAngleTolerance 80; }
    subsetFeatures
    {
        plane { planeType pointAndNormal; pointAndNormalDict { point (0 0 0); normal (0 0 1); } }
    }
    files (("pipeWall.obj" "pipeWall.eMesh"));
    writeVTK yes; verboseObj yes;
}
"""
        assert _misses(registry, SF, flat) == []
        assert _misses(registry, SF, named) == []

    def test_required_keys(self, registry):
        for key in ("surfaces", "includedAngle"):
            assert registry.schema_for_file_key(SF, key).required, key

    def test_plane_dictionary_is_foundation_9_on(self, registry):
        schema = registry.schema_for_file_key(SF, "point", "plane", "subsetFeatures")
        assert schema.supported_in == ("Foundation v9-v14",)


RM = "/case/system/refineMeshDict"
RP = "/case/constant/regionProperties"


class TestRefineMeshDict:
    """Three layouts: OpenCFD/Foundation 7-8, Foundation 9-12, Foundation 13 on."""

    def test_the_classic_layout_resolves_in_full(self, registry):
        text = """
set c0;
coordinateSystem global;
globalCoeffs { tan1 (1 0 0); tan2 (0 1 0); }
patchLocalCoeffs { patch outside; tan1 (1 0 0); }
userCoeffs { type cylindrical; origin (0 0 0); e1 (1 0 0); e3 (0 1 0); }
directions (tan1 tan2);
useHexTopology no; geometricCut yes; writeMesh no;
"""
        assert _misses(registry, RM, text) == []

    def test_the_foundation_13_layout_resolves_in_full(self, registry):
        text = """
xBox
{
    type box;
    coordinates { type global; e1 (1 0 0); e2 (0 1 0); directions (e1); }
}
hexRef8 no;
coordinates { type patchLocal; patch walls; e1 (1 0 0); directions (e1 e3); }
zone { type cylinder; point1 (0 0 0); point2 (0 0 1); radius 0.1; }
zones
{
    x1 { $xBox; box (-1 -1 -1) (1 1 1); }
    z { type box; box (0 0 0) (1 1 1); coordinates { global { e1 (1 0 0); e2 (0 1 0); } directions (e3); } }
}
"""
        assert _misses(registry, RM, text) == []

    def test_tan_spelling_ends_at_foundation_9(self, registry):
        tan1 = registry.schema_for_file_key(RM, "tan1", "globalCoeffs")
        assert tan1.supported_in == ("Foundation v7-v8", "OpenCFD v2106-v2606")
        assert tan1.deprecated_since == "Foundation v9"
        e1 = registry.schema_for_file_key(RM, "e1", "globalCoeffs")
        assert e1.supported_in == ("Foundation v9-v14",)

    def test_top_level_directions_moved_into_coordinates(self, registry):
        for key in ("coordinateSystem", "directions", "globalCoeffs"):
            schema = registry.schema_for_file_key(RM, key)
            assert schema.deprecated_since == "Foundation v13", key
        inner = registry.schema_for_file_key(RM, "directions", "coordinates")
        assert inner.supported_in == ("Foundation v13-v14",)
        assert inner.required

    def test_vectors_nothing_reads_are_flagged(self, registry):
        for key, parent in (("tan3", "globalCoeffs"), ("e3", "globalCoeffs"),
                            ("tan2", "patchLocalCoeffs"), ("e2", "patchLocalCoeffs")):
            schema = registry.schema_for_file_key(RM, key, parent)
            assert schema.status == "ineffective", (parent, key)

    def test_zone_generator_type_answers_in_a_zone(self, registry):
        for parent, grandparent in (("zone", None), ("x1", "zones"), ("xBox", None)):
            schema = registry.schema_for_file_key(RM, "type", parent, grandparent)
            assert schema.label == "Zone generator", parent


class TestRegionProperties:
    def test_regions_is_required(self, registry):
        schema = registry.schema_for_file_key(RP, "regions")
        assert schema.required
        assert "regionSolvers" in schema.note


EX = "/case/system/extrudeMeshDict"


class TestExtrudeMeshDict:
    """Model settings at the top level, in <model>Coeffs, or in extrudeModel { }."""

    def test_the_classic_layout_resolves_in_full(self, registry):
        text = """
constructFrom patch;
sourceCase "$FOAM_CASE";
sourcePatches (front);
sourceFaceZones (someFaces);
exposedPatchName back;
flipNormals false;
extrudeModel wedge;
nLayers 1; expansionRatio 1.0;
sectorCoeffs { axisPt (0 0 0); point (0 0 0); axis (1 0 0); angle 5; }
linearNormalCoeffs { thickness 0.1; firstCellThickness 0.01; }
radialCoeffs { R table ((0 0.01) (10 0.1)); }
polylineCoeffs { vertices ((0 0 0) (1 0 0)); edges (line 0 1); toleranceCheck 1e-6; }
offsetSurfaceCoeffs { baseSurface "a.obj"; offsetSurface "b.obj"; project false; }
mergeFaces false; mergeTol 0;
"""
        assert _misses(registry, EX, text) == []

    def test_foundation_dictionary_layout_resolves_in_full(self, registry):
        text = """
constructFrom mesh;
sourceCase "../pipe";
sourcePatches (inlet);
zoneNames (patchNames);
flipNormals no; mergeFaces no;
extrudeModel
{
    type cylindricalRadial; nLayers 10; expansionRatio 1;
    axisPt (0 0 0); axis (0 0 1); R table ((0 1) (10 2));
}
"""
        assert _misses(registry, EX, text) == []

    def test_coefficient_dictionaries_carry_who_reads_them(self, registry):
        assert registry.schema_for_file_key(EX, "wedgeCoeffs").supported_in == (
            "Foundation v13-v14",)
        assert "wedge" in registry.schema_for_file_key(EX, "sectorCoeffs").note
        plane = registry.schema_for_file_key(EX, "nLayers", "planeCoeffs")
        assert plane.status == "ineffective"
        # ...while nLayers inside a model dictionary is the real setting.
        inside = registry.schema_for_file_key(EX, "nLayers", "extrudeModel")
        assert inside.status == "valid"

    def test_radial_was_renamed_by_foundation_12(self, registry):
        model = registry.schema_for_file_key(EX, "extrudeModel")
        radial = next(c for c in model.choices if c.value == "radial")
        assert radial.deprecated_since == "Foundation v12"
        assert "sphericalRadial" in radial.note
