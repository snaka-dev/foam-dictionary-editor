# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Foundation 13-14's zone generators, shared by the dictionaries that take one.

Foundation 13 replaced topoSet's sources with zone generators (the createZones
machinery), and every dictionary that selects part of the mesh moved to them: a
setFieldsDict ``zones`` entry, a createPatchDict ``zone``, an fvConstraint's
``cellZone``. Each is a dictionary with a ``type`` naming the generator and the
generator's own parameters beside it.

Read from ``src/meshTools/zoneGenerators`` in the Foundation 13 and 14 trees.
Not covered: the set operations in any depth (``union``, ``intersection``, …
and the nested ``zone``/``zones`` they hold), which belong to a createZonesDict
schema.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Literal

from schemas._base import FOUNDATION_V13_V14, FOUNDATION_V14, ChoiceItem, KeySchema
from schemas._topo_set_sources import PARAMS

ZONES = (FOUNDATION_V13_V14,)

_Kind = Literal["cell", "face", "any"]

# (value, description, what it selects)
_GENERATORS: tuple[tuple[str, str, _Kind], ...] = (
    ("box", "Inside a box: box, min/max, or boxes.", "any"),
    ("sphere", "Inside a sphere: centre, radius.", "any"),
    ("cylinder", "Inside a cylinder: point1, point2, radius.", "any"),
    ("annulus", "Inside a hollow cylinder: point1, point2, innerRadius, "
                "outerRadius.", "any"),
    ("hemisphere", "Inside a hemisphere: centre, radius, axis.", "any"),
    ("truncatedCone", "Inside a truncated cone: point1, point2, radius1, "
                      "radius2.", "any"),
    ("insideSurface", "Inside a closed surface: surface (a searchable surface "
                      "type) and surfaceName.", "any"),
    ("containsPoints", "The cells containing the given points.", "cell"),
    ("set", "An existing set, read from constant/polyMesh/sets.", "any"),
    ("patch", "The faces of one or more patches.", "face"),
    ("patchCells", "The cells next to one or more patches.", "cell"),
    ("nearPatchCells", "The cells within distance of one or more patches.",
     "cell"),
    ("plane", "The faces cut by a plane.", "face"),
    ("surface", "The faces cut by a surface.", "face"),
    ("union", "Everything any of the listed zones selects.", "any"),
    ("intersection", "What all of the listed zones select.", "any"),
    ("difference", "The first zone minus the others.", "any"),
    ("invert", "Everything the listed zone does not select.", "any"),
)


#: Generators added after Foundation 13.
_LATER: dict[str, tuple[str, ...]] = {
    "patchCells": (FOUNDATION_V14,),
    "nearPatchCells": (FOUNDATION_V14,),
}


def generator_choices(kind: _Kind = "any") -> tuple[ChoiceItem, ...]:
    """The generators as choices; *kind* leaves out those selecting the other kind."""
    return tuple(
        ChoiceItem(value, description, _LATER.get(value, ZONES))
        for value, description, selects in _GENERATORS
        if kind == "any" or selects in ("any", kind)
    )


#: The volume generators' geometry words: topoSet's, read by the zone
#: generators with the zone layout's span.
_GEOMETRY_KEYS = (
    "box", "boxes", "min", "max", "centre", "radius", "innerRadius",
    "outerRadius", "point1", "point2", "radius1", "radius2", "axis",
)


#: The other generators' own parameters, described here rather than borrowed
#: from topoSet, whose descriptions name its sources. Read from each
#: generator's constructor in Foundation 13 and 14; `patch`/`patches` through
#: polyBoundaryMesh::patchSet(dict), which the patch generator calls, and
#: Foundation 14's patchCells and nearPatchCells.
_GENERATOR_PARAMS: dict[str, KeySchema] = {
    "points": KeySchema(
        key="points", label="Points",
        description="containsPoints: the cells containing these points, "
                    "((x y z) …).",
        supported_in=ZONES),
    "patch": KeySchema(
        key="patch", label="Patch",
        description="patch, patchCells, nearPatchCells: the patch to select "
                    "from; a regular expression in quotes selects several.",
        supported_in=ZONES),
    "patches": KeySchema(
        key="patches", label="Patches",
        description="patch, patchCells, nearPatchCells: several patches at "
                    "once, as a list. Read only when patch is absent.",
        supported_in=ZONES),
    "point": KeySchema(
        key="point", label="Point",
        description="plane: a point on the plane.", supported_in=ZONES),
    "normal": KeySchema(
        key="normal", label="Normal",
        description="plane: the plane's normal.", supported_in=ZONES),
    "include": KeySchema(
        key="include", label="Include",
        description="plane: all faces cut by the plane, or only the connected "
                    "patch of them closest to point.",
        supported_in=ZONES, default="all",
        choices=(ChoiceItem("all", "Every face the plane cuts.", ZONES),
                 ChoiceItem("closest", "Only the connected faces nearest "
                            "point.", ZONES))),
    "distance": KeySchema(
        key="distance", label="Distance",
        description="nearPatchCells: select the cells within this distance "
                    "of the patches.",
        supported_in=(FOUNDATION_V14,), required=True),
    "tol": KeySchema(
        key="tol", label="Tolerance",
        description="surface: tolerance of the intersection test.",
        supported_in=ZONES),
}


def geometry_under(prefix: str, *, generator_params: bool = False,
                   ) -> dict[str, KeySchema]:
    """The volume generators' geometry words as ``<prefix>.<key>`` entries.

    *generator_params* adds the other generators' parameters. Only
    setFieldsDict asks for them so far: each word was checked against what
    else reads it there, and in createPatchDict, fvConstraints and
    refineMeshDict `normal`, `patch` and `patches` are also read by other
    code in releases without zone generators, which needs its own reading
    before those dictionaries claim the words.
    """
    out = {
        f"{prefix}.{k}": replace(PARAMS[k], supported_in=ZONES,
                                 deprecated_since="", note="", renamed_from=())
        for k in _GEOMETRY_KEYS
    }
    if generator_params:
        out.update({f"{prefix}.{k}": v for k, v in _GENERATOR_PARAMS.items()})
    return out
