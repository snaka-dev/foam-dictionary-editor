# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Schema for `system/setFieldsDict`.

Two layouts, read from each release's ``setFields.C``:

- **regions** -- ``defaultFieldValues ( volScalarFieldValue alpha.water 0 );``
  and ``regions ( boxToCell { box …; fieldValues ( … ); } );``, every OpenCFD
  release and Foundation 7-13. A region entry is named by a topoSet source and
  holds that source's parameters, so its keys come from
  `schemas/_topo_set_sources.py`; only cell and face sources apply, since
  setFields asks for a cellSet or faceSet and skips anything else.
- **zones** -- ``defaultValues { alpha.water 0; }`` and ``zones { water { type
  box; zoneType cell; box …; values { alpha.water 1; } } }``, Foundation 13
  and 14, built on its zone generators (the createZones machinery). Foundation
  13 reads both layouts; 14 reads only this one, and adds
  ``extrapolatePatches``.

The zone generators are shared with createPatchDict and fvConstraints
(`schemas/_zone_generators.py`), which says what they leave out.
"""
from __future__ import annotations

from schemas._base import FOUNDATION_V7_V11, FOUNDATION_V14, ChoiceItem, KeySchema
from schemas._topo_set_sources import (
    SOURCES,
    TOPO_SET,
    TOPO_SET_REMOVED,
    params_under,
    source_kind,
)
from schemas._zone_generators import ZONES as _ZONES
from schemas._zone_generators import generator_choices, geometry_under

TARGET_FILE = "setFieldsDict"

_VALUE_TYPES = (
    "Each entry is a type, a field name and a value: volScalarFieldValue "
    "alpha.water 1, volVectorFieldValue U (0 0 0); also "
    "volSymmTensorFieldValue, volTensorFieldValue and "
    "volSphericalTensorFieldValue."
)


def _classic(key: str, label: str, description: str, **kw: object) -> KeySchema:
    kw.setdefault("supported_in", TOPO_SET)
    kw.setdefault("deprecated_since", TOPO_SET_REMOVED)
    return KeySchema(key=key, label=label, description=description,
                     **kw)  # type: ignore[arg-type]


def _zones(key: str, label: str, description: str, **kw: object) -> KeySchema:
    kw.setdefault("supported_in", _ZONES)
    return KeySchema(key=key, label=label, description=description,
                     **kw)  # type: ignore[arg-type]


# A region entry's key *is* its source, so each cell or face source gets an
# entry of its own under `regions`.
_REGION_SOURCES: dict[str, KeySchema] = {
    f"regions.{name}": _classic(
        name, name,
        f"{src.description} The fields in fieldValues are set there."
        + (" A face source sets the boundary values on those faces."
           if source_kind(name) == "face" else ""),
        supported_in=src.supported_in,
    )
    for name, src in SOURCES.items()
    if source_kind(name) in ("cell", "face")
}

SCHEMAS: dict[str, KeySchema] = {
    # ── the regions layout ──
    "defaultFieldValues": _classic(
        "defaultFieldValues", "Default field values",
        "Values set everywhere first, before the regions. " + _VALUE_TYPES,
    ),
    "regions": _classic(
        "regions", "Regions",
        "The parts of the mesh to set, each named by the topoSet source that "
        "selects it (boxToCell, sphereToCell, …) and holding that source's "
        "parameters plus fieldValues. Applied in order, so a later region "
        "overwrites an earlier one where they overlap.",
    ),
    "regions.fieldValues": _classic(
        "fieldValues", "Field values",
        "Values set in this region. " + _VALUE_TYPES,
        required=True,
    ),
    **_REGION_SOURCES,
    **params_under("regions", with_name=True),
    # shapeToCell's shape, under the name it had until Foundation 12 renamed
    # it `shape`: type_(dict.lookup("type")) in Foundation 7-11. OpenCFD reads
    # getCompat<word>("shape", {{"type", 1806}}). Only here, not in
    # topoSetDict, where a source's `type` would be the action's own.
    "regions.type": _classic(
        "type", "Cell shape",
        "shapeToCell: the cell shape to select (hex, prism, tet, …). "
        "Foundation 12 renamed it shape.",
        supported_in=(FOUNDATION_V7_V11,), deprecated_since="",
        status="renamed", use_instead="shape",
        note="OpenCFD reads shape, and this key when shape is absent.",
    ),
    # ── the zones layout ──
    "defaultValues": _zones(
        "defaultValues", "Default values",
        "Values set everywhere first, before the zones: one entry per field, "
        "alpha.water 0;. The field's type comes from its file.",
    ),
    "defaultValues.*": _zones(
        "*", "Field value",
        "The value this field is set to everywhere: a number, or a vector "
        "such as (0 0 0).",
    ),
    "zones": _zones(
        "zones", "Zones",
        "The parts of the mesh to set, each a named dictionary with a zone "
        "generator (type) and the values to set there.",
    ),
    "zones.*": _zones(
        "*", "Zone",
        "One part of the mesh: a zone generator (type), its parameters and "
        "the values to set there. The name is yours.",
    ),
    "zones.type": _zones(
        "type", "Zone generator",
        "How the zone is selected.",
        choices=generator_choices(), required=True,
    ),
    "zones.zoneType": _zones(
        "zoneType", "Zone type",
        "Whether the generator selects cells or faces (or points). Foundation "
        "13 requires it for the volume generators; 14 takes cells when it is "
        "left out.",
        choices=(
            ChoiceItem("cell", "Cells: the internal field is set.", _ZONES),
            ChoiceItem("face", "Faces: the boundary values on them are set.",
                       _ZONES),
            ChoiceItem("point", "Points.", _ZONES),
        ),
    ),
    # zoneGenerator.C: zoneName_(dict.lookupOrDefault("name", name)), the
    # same line in Foundation 13 and 14.
    "zones.name": _zones(
        "name", "Zone name",
        "The name the selected zone is given. Left out, the entry's own name.",
    ),
    "zones.select": _zones(
        "select", "Select",
        "Take what lies inside the shape or outside it.",
        default="inside",
        choices=(
            ChoiceItem("inside", "Inside the shape.", _ZONES),
            ChoiceItem("outside", "Outside the shape.", _ZONES),
        ),
    ),
    "zones.surface": _zones(
        "surface", "Surface type",
        "insideSurface: the searchable surface type, e.g. triSurfaceMesh.",
    ),
    "zones.surfaceName": _zones(
        "surfaceName", "Surface name",
        "insideSurface: the surface's name, e.g. its file in "
        "constant/geometry.",
    ),
    "zones.values": _zones(
        "values", "Values",
        "Values set in this zone: one entry per field, alpha.water 1;.",
        required=True,
    ),
    "values.*": _zones(
        "*", "Field value",
        "The value this field is set to in the zone: a number, or a vector "
        "such as (0 0 0).",
    ),
    **geometry_under("zones", generator_params=True),
    "extrapolatePatches": _zones(
        "extrapolatePatches", "Extrapolate patches",
        "Patches whose boundary values follow the cells next to them after "
        "the fields are set, given as <patch> (<fields>);.",
        supported_in=(FOUNDATION_V14,),
    ),
    "extrapolatePatches.*": _zones(
        "*", "Patch",
        "A patch, followed by the fields whose values on it are extrapolated "
        "from the cells next to it.",
        supported_in=(FOUNDATION_V14,),
    ),
}
