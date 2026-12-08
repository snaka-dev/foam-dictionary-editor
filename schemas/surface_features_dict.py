# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Schema for `system/surfaceFeaturesDict` (Foundation).

``surfaceFeatures`` is Foundation's replacement for surfaceFeatureExtract
(`schemas/surface_feature_extract_dict.py`), shipped from 7 and alone from 8.
It writes each surface's feature edges as an .eMesh file for snappyHexMesh's
``features`` list. The settings are written either directly in the file, for
the ``surfaces`` listed there, or in top-level dictionaries named by the user,
each with its own ``surfaces`` -- so a named dictionary answers from the
top-level wildcard and every key, at either level, from the plain table.

The keys both utilities read are in `schemas/_surface_features.py`.
"""
from __future__ import annotations

from schemas._base import (
    FOUNDATION_SERIES,
    FOUNDATION_V8_V14,
    FOUNDATION_V9_V14,
    KeySchema,
)
from schemas._surface_features import feature_keys

TARGET_FILE = "surfaceFeaturesDict"

_ALL = (FOUNDATION_SERIES,)
_V8 = (FOUNDATION_V8_V14,)
_V9 = (FOUNDATION_V9_V14,)


def _k(key: str, label: str, description: str, **kw: object) -> KeySchema:
    kw.setdefault("supported_in", _ALL)
    return KeySchema(key=key, label=label, description=description,
                     **kw)  # type: ignore[arg-type]


SCHEMAS: dict[str, KeySchema] = {
    "*": _k(
        "*", "Surface set",
        "Settings for the surfaces it lists, so that different surfaces can "
        "use different settings. The name is yours.",
    ),
    **feature_keys(_ALL),
    "surfaces": _k(
        "surfaces", "Surfaces",
        "The surface files, in constant/triSurface (constant/geometry in "
        "later releases), whose feature edges are extracted with these "
        "settings: (\"motorBike.obj\"). Each gets an .eMesh of its own name.",
        required=True,
    ),
    "files": _k(
        "files", "Feature files",
        "Read the feature edges from a file instead of finding them: pairs "
        "of surface and file, ((\"surface.stl\" \"surface.eMesh\")). A "
        "surface not listed is extracted by angle as usual.",
    ),
    "verboseObj": _k(
        "verboseObj", "Verbose OBJ",
        "With writeObj, whether to write each kind of edge (convex, concave, "
        "open, …) to an .obj file of its own.",
        default="false",
    ),
    "closeness": _k(
        "closeness", "Closeness",
        "Compute, for each face (or point), how close the surface comes to "
        "itself across the inside and the outside — where the gaps are "
        "narrow. A dictionary choosing which: faceCloseness, pointCloseness.",
        note="Foundation 7 read an on/off switch here, for faces only.",
    ),
    "closeness.faceCloseness": _k(
        "faceCloseness", "Face closeness",
        "Whether to compute the closeness at each face.",
        supported_in=_V8, default="false",
    ),
    "closeness.pointCloseness": _k(
        "pointCloseness", "Point closeness",
        "Whether to compute the closeness at each point.",
        supported_in=_V8, default="false",
    ),
    "closeness.internalAngleTolerance": _k(
        "internalAngleTolerance", "Internal angle tolerance",
        "Across the inside, faces facing each other within this angle, in "
        "degrees, count as opposite.",
        supported_in=_V8, default="80",
    ),
    "closeness.externalAngleTolerance": _k(
        "externalAngleTolerance", "External angle tolerance",
        "Across the outside, faces facing each other within this angle, in "
        "degrees, count as opposite.",
        supported_in=_V8, default="80",
    ),
    "subsetFeatures.plane": _k(
        "plane", "Plane",
        "Keep only the edges this plane cuts: a plane dictionary, point …; "
        "normal …; (or planeType pointAndNormal; pointAndNormalDict { … }).",
        note="Foundation 7 and 8 read it inline, (normal) (point).",
    ),
    "plane.planeType": _k(
        "planeType", "Plane type",
        "How the plane is given; pointAndNormal is the usual one.",
        supported_in=_V9, default="pointAndNormal",
    ),
    "plane.pointAndNormalDict": _k(
        "pointAndNormalDict", "Point and normal",
        "pointAndNormal: a dictionary with the point and normal.",
        supported_in=_V9,
    ),
    "plane.point": _k(
        "point", "Point",
        "A point on the plane.",
        supported_in=_V9,
    ),
    "plane.normal": _k(
        "normal", "Normal",
        "The plane's normal.",
        supported_in=_V9,
    ),
    "pointAndNormalDict.point": _k(
        "point", "Point",
        "A point on the plane.",
        supported_in=_V9,
    ),
    "pointAndNormalDict.normal": _k(
        "normal", "Normal",
        "The plane's normal.",
        supported_in=_V9,
    ),
}

SCHEMAS["includedAngle"] = _k(
    SCHEMAS["includedAngle"].key, SCHEMAS["includedAngle"].label,
    SCHEMAS["includedAngle"].description, required=True,
)
