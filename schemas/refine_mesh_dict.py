# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Schema for `system/refineMeshDict`.

``refineMesh`` splits the selected cells in the chosen directions. Read from
``refineMesh.C`` and, for the directions and the cutting, ``directions.C`` and
``multiDirRefinement.C`` (``src/dynamicMesh/meshCut``, ``src/polyTopoChange``
from Foundation 12) in each complete tree.

Foundation changed the dictionary three times, OpenCFD not at all:

- The direction words: ``tan1``/``tan2``/``normal`` in OpenCFD and Foundation
  7-8; ``e1``/``e2``/``e3`` from Foundation 9, which reads only those -- the
  ``globalCoeffs``/``patchLocalCoeffs`` vectors were renamed with them.
- Foundation 13 moved the coordinate system into a ``coordinates``
  dictionary (``type global; e1 …; e2 …; directions (e1);``), which it
  requires, and no longer reads ``coordinateSystem``, ``directions`` or the
  coefficient dictionaries at the top level. It also added cell selection by
  zone generator (``zone``, ``zones``), each zone with optional coordinates of
  its own, made ``set`` optional and gave the three switches a default.
- Foundation 14 reads the coefficients from ``global``/``patchLocal`` as well
  as ``globalCoeffs``/``patchLocalCoeffs``, both optional inside
  ``coordinates``.

OpenCFD added ``coordinateSystem user`` (a ``userCoeffs`` coordinate system)
in v2506.
"""
from __future__ import annotations

from schemas._base import (
    BOTH,
    FOUNDATION_V7_V8,
    FOUNDATION_V7_V12,
    FOUNDATION_V9_V14,
    FOUNDATION_V13_V14,
    FOUNDATION_V14,
    OPENCFD_SERIES,
    OPENCFD_V2506_V2606,
    ChoiceItem,
    KeySchema,
)
from schemas._zone_generators import generator_choices, geometry_under

TARGET_FILE = "refineMeshDict"

#: Read at the top level until Foundation 13 moved it into coordinates.
_TOP = (FOUNDATION_V7_V12, OPENCFD_SERIES)
#: The tan1/tan2 spelling, renamed e1/e2 by Foundation 9.
_TAN = (FOUNDATION_V7_V8, OPENCFD_SERIES)
_E = (FOUNDATION_V9_V14,)
_V13 = (FOUNDATION_V13_V14,)
_V14 = (FOUNDATION_V14,)

_MOVED = "Foundation v13"
_MOVED_NOTE = ("Foundation 13 reads it only inside coordinates, and stops "
               "with an error when coordinates is missing.")
_TAN_NOTE = "Foundation 9 renamed it e{n} and reads only that name."
_SWITCH_NOTE = ("Required in OpenCFD and before Foundation 13; defaults to "
                "false from Foundation 13.")


def _k(key: str, label: str, description: str, **kw: object) -> KeySchema:
    kw.setdefault("supported_in", BOTH)
    return KeySchema(key=key, label=label, description=description,
                     **kw)  # type: ignore[arg-type]


_SYSTEMS = (
    ChoiceItem("global", "The same directions everywhere, from the vectors "
               "in the global coefficients.", _TOP),
    ChoiceItem("patchLocal", "Directions that follow a patch: its normal and a "
               "tangent, carried from the patch into the cells.", _TOP),
    ChoiceItem("fieldBased", "A direction per cell, read from the vector "
               "fields named in directions.", _TOP),
    ChoiceItem("user", "The axes of a coordinate system given in userCoeffs — "
               "a cylindrical one cuts cells radially and around an axis.",
               (OPENCFD_V2506_V2606,)),
)

_DIRECTIONS = (
    "Which directions to cut each cell in, as a list: tan1, tan2 and normal "
    "(OpenCFD, Foundation 7-8) or e1, e2 and e3 (Foundation 9 on); for "
    "fieldBased, the names of the vector fields instead."
)

_GLOBAL = (
    "The two directions of the global coordinate system; the third is their "
    "cross product."
)
_PATCH_LOCAL = (
    "The patch the directions follow, and a first tangent; the second "
    "direction is the patch normal, the third their cross product."
)


def _coeffs(prefix: str, span: tuple[str, ...], *, patch: bool,
            tan: bool = False) -> dict[str, KeySchema]:
    """The vectors (and patch) read from coefficient dictionary *prefix*.

    *tan* adds the tan1/tan2 spelling beside e1/e2 -- only the top-level
    coefficient dictionaries, which predate Foundation 9's rename, had it.
    """
    along = " Only its component along the patch is used." if patch else ""
    out: dict[str, KeySchema] = {}
    for n in ((1,) if patch else (1, 2)):
        out[f"{prefix}.e{n}"] = _k(
            f"e{n}", f"Direction {n}", f"Direction e{n}, as a vector.{along}",
            supported_in=span,
        )
        if tan:
            out[f"{prefix}.tan{n}"] = _k(
                f"tan{n}", f"Tangent {n}",
                f"Direction tan{n}, as a vector.{along}",
                supported_in=_TAN, deprecated_since="Foundation v9",
                note=_TAN_NOTE.format(n=n),
            )
    unused = ("tan2", "e2") if patch else ("tan3", "e3")
    for word in unused:
        why = ("patchLocal reads no {w}: the second direction is the patch "
               "normal, and the third the cross product of the two."
               if patch else
               "No coordinate system reads {w}: the third direction is "
               "always the cross product of the first two.")
        out[f"{prefix}.{word}"] = _k(
            word, f"Unused {word}", why.format(w=word),
            supported_in=(), status="ineffective",
        )
    if patch:
        out[f"{prefix}.patch"] = _k(
            "patch", "Patch",
            "The patch whose normal gives one direction; its first face is "
            "where the directions start.",
            supported_in=span if not tan else BOTH,
        )
    return out


SCHEMAS: dict[str, KeySchema] = {
    "*": _k(
        "*", "Template",
        "An entry refineMesh does not read itself — usually a block of "
        "settings the zones copy with $name (xBox { … } then $xBox; in a "
        "zone).",
    ),
    # ── which cells ──
    "set": _k(
        "set", "Cell set",
        "The cellSet whose cells are refined, made beforehand by topoSet.",
        note="Required in OpenCFD and before Foundation 13; from 13, give "
             "one of set, zone or zones.",
    ),
    "zone": _k(
        "zone", "Cell zone",
        "The cells to refine: the name of a cellZone, or a dictionary with a "
        "zone generator (type) selecting them. Coordinates inside it replace "
        "the top-level ones.",
        supported_in=_V13,
    ),
    "zones": _k(
        "zones", "Zones",
        "Several selections, refined one after another, each a dictionary "
        "you name holding a zone generator (type), its parameters, and "
        "optionally coordinates of its own.",
        supported_in=_V13,
    ),
    "zones.*": _k(
        "*", "Zone",
        "One selection: a zone generator (type) and its parameters. "
        "Coordinates inside it replace the top-level ones for these cells.",
        supported_in=_V13,
    ),
    "type": _k(
        "type", "Zone generator",
        "How the cells are selected.",
        supported_in=_V13, choices=generator_choices("cell"),
    ),
    "hexRef8": _k(
        "hexRef8", "Refine with hexRef8",
        "Whether to split each hexahedron into eight with snappyHexMesh's "
        "refinement engine, keeping the cell and point levels, instead of "
        "cutting it in the chosen directions.",
        supported_in=_V13, default="false",
    ),
    # ── how to cut ──
    "useHexTopology": _k(
        "useHexTopology", "Use hex topology",
        "Whether to cut hexahedra by their topology (opposite edges) rather "
        "than by geometry. With three directions listed, every hexahedron is "
        "simply split into eight — the direction words are then not even "
        "read — and only other cells are cut by direction.",
        note=_SWITCH_NOTE,
    ),
    "geometricCut": _k(
        "geometricCut", "Geometric cut",
        "Whether to cut cells purely by a plane through the centre, rather "
        "than snapping the cut to existing points where it can.",
        note=_SWITCH_NOTE,
    ),
    "writeMesh": _k(
        "writeMesh", "Write intermediate meshes",
        "Whether to write the mesh after each direction is cut, to inspect "
        "the stages.",
        note=_SWITCH_NOTE,
    ),
    # ── the directions, top level (OpenCFD, Foundation 7-12) ──
    "coordinateSystem": _k(
        "coordinateSystem", "Coordinate system",
        "Where the cutting directions come from.",
        supported_in=_TOP, choices=_SYSTEMS, required=True,
        deprecated_since=_MOVED, note=_MOVED_NOTE,
    ),
    "directions": _k(
        "directions", "Directions", _DIRECTIONS,
        supported_in=_TOP, required=True,
        deprecated_since=_MOVED, note=_MOVED_NOTE,
    ),
    "globalCoeffs": _k(
        "globalCoeffs", "Global coefficients", _GLOBAL,
        supported_in=_TOP, deprecated_since=_MOVED, note=_MOVED_NOTE,
    ),
    "patchLocalCoeffs": _k(
        "patchLocalCoeffs", "Patch-local coefficients", _PATCH_LOCAL,
        supported_in=_TOP, deprecated_since=_MOVED, note=_MOVED_NOTE,
    ),
    "userCoeffs": _k(
        "userCoeffs", "User coordinate system",
        "coordinateSystem user: the coordinate system whose axes are cut "
        "along — x as tan1, y as tan2, z as normal.",
        supported_in=(OPENCFD_V2506_V2606,),
    ),
    "userCoeffs.type": _k(
        "type", "Coordinate system type",
        "The kind of coordinate system: cartesian, or cylindrical to cut "
        "radially, around and along an axis.",
        supported_in=(OPENCFD_V2506_V2606,),
    ),
    "userCoeffs.origin": _k(
        "origin", "Origin",
        "The origin of the coordinate system.",
        supported_in=(OPENCFD_V2506_V2606,),
    ),
    "userCoeffs.e1": _k(
        "e1", "Axis 1",
        "The first axis (x; the radial reference of a cylindrical system).",
        supported_in=(OPENCFD_V2506_V2606,),
    ),
    "userCoeffs.e2": _k(
        "e2", "Axis 2",
        "The second axis (y). Give two of e1, e2 and e3.",
        supported_in=(OPENCFD_V2506_V2606,),
    ),
    "userCoeffs.e3": _k(
        "e3", "Axis 3",
        "The third axis (z; the axis of a cylindrical system).",
        supported_in=(OPENCFD_V2506_V2606,),
    ),
    # Foundation 13-14 read these two inside coordinates too, hence e1/e2's
    # span running on to 14.
    **_coeffs("globalCoeffs", _E, patch=False, tan=True),
    **_coeffs("patchLocalCoeffs", _E, patch=True, tan=True),
    # ── the directions, in coordinates (Foundation 13 on) ──
    "coordinates": _k(
        "coordinates", "Coordinates",
        "Where the cutting directions come from (type), which of them to cut "
        "in (directions), and that system's vectors. A zone may hold its own.",
        supported_in=_V13, required=True,
    ),
    "coordinates.type": _k(
        "type", "Coordinate system",
        "Where the cutting directions come from.",
        supported_in=_V13, choices=tuple(
            ChoiceItem(c.value, c.description, _V13)
            for c in _SYSTEMS if c.value != "user"),
    ),
    "coordinates.coordinateSystem": _k(
        "coordinateSystem", "Coordinate system",
        "Where the cutting directions come from. Read only when type is "
        "absent; type is the usual spelling.",
        supported_in=_V13,
    ),
    "coordinates.directions": _k(
        "directions", "Directions",
        "Which directions to cut each cell in, as a list of e1, e2 and e3; "
        "for fieldBased, the names of the vector fields instead.",
        supported_in=_V13, required=True,
    ),
    "coordinates.useHexTopology": _k(
        "useHexTopology", "Use hex topology",
        "patchLocal: whether to carry the directions from the patch into the "
        "cells through hexahedra's opposite faces rather than by geometry.",
        supported_in=_V13, default="false",
    ),
    "coordinates.globalCoeffs": _k(
        "globalCoeffs", "Global coefficients",
        _GLOBAL + " Optional: e1 and e2 may sit directly in coordinates.",
        supported_in=_V13,
        note=("Foundation 14 reads global, and this name when global is "
              "absent."),
    ),
    "coordinates.patchLocalCoeffs": _k(
        "patchLocalCoeffs", "Patch-local coefficients",
        _PATCH_LOCAL + " Optional: patch and e1 may sit directly in "
        "coordinates.",
        supported_in=_V13,
        note=("Foundation 14 reads patchLocal, and this name when patchLocal is "
              "absent."),
    ),
    "coordinates.global": _k(
        "global", "Global coefficients",
        _GLOBAL + " Optional: e1 and e2 may sit directly in coordinates.",
        supported_in=_V14,
    ),
    "coordinates.patchLocal": _k(
        "patchLocal", "Patch-local coefficients",
        _PATCH_LOCAL + " Optional: patch and e1 may sit directly in "
        "coordinates.",
        supported_in=_V14,
    ),
    **_coeffs("coordinates", _V13, patch=False),
    **_coeffs("global", _V14, patch=False),
    **_coeffs("patchLocal", _V14, patch=True),
    # A zone's own type: `zone`/`zones` carry geometry keys of their own, so
    # the plain `type` is withheld there (the closed-namespace rule).
    "zone.type": _k(
        "type", "Zone generator", "How the cells are selected.",
        supported_in=_V13, choices=generator_choices("cell"),
    ),
    "zones.type": _k(
        "type", "Zone generator", "How the cells are selected.",
        supported_in=_V13, choices=generator_choices("cell"),
    ),
    # The zone generators' geometry, in a zone, a named zone, or a template.
    **geometry_under("zone"),
    **geometry_under("zones"),
}

# `coordinates` holds either system's entries directly, so it takes the
# global vectors from the helper and patchLocal's patch by hand.
SCHEMAS["coordinates.patch"] = _k(
    "patch", "Patch",
    "patchLocal: the patch whose normal gives one direction; its first face "
    "is where the directions start.",
    supported_in=_V13,
)
for _gk in ("box", "boxes", "min", "max", "centre", "radius", "innerRadius",
            "outerRadius", "point1", "point2", "radius1", "radius2", "axis"):
    # A template (xBox { type box; … }) is a top-level dictionary of the
    # user's, so its geometry answers from the plain table.
    SCHEMAS.setdefault(_gk, SCHEMAS[f"zone.{_gk}"])
