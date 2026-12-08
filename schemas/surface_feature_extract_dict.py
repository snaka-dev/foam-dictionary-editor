# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Schema for `system/surfaceFeatureExtractDict`.

``surfaceFeatureExtract`` finds the feature edges of the surfaces in
constant/triSurface (or constant/geometry) and writes them as .eMesh files for
snappyHexMesh's ``features`` list. Each top-level dictionary is one surface,
named after its file (``motorBike.obj { … }``), so it answers from the
top-level wildcard and its keys from the plain table. A dictionary without an
``extractionMethod`` is skipped.

Every OpenCFD release has it; Foundation shipped it in 7 alongside its
replacement, ``surfaceFeatures`` (`schemas/surface_features_dict.py`), and
dropped it at 8. The keys both utilities read are in
`schemas/_surface_features.py`; Foundation 7 read the method's parameters only
from the ``<method>Coeffs`` sub-dictionary, OpenCFD also beside it.
"""
from __future__ import annotations

from schemas._base import (
    FOUNDATION_V7,
    OPENCFD_SERIES,
    OPENCFD_V2412_V2606,
    ChoiceItem,
    KeySchema,
)
from schemas._surface_features import feature_keys

TARGET_FILE = "surfaceFeatureExtractDict"

_BOTH = (FOUNDATION_V7, OPENCFD_SERIES)
_OPENCFD = (OPENCFD_SERIES,)
_GONE = "Foundation v8"


def _k(key: str, label: str, description: str, **kw: object) -> KeySchema:
    kw.setdefault("supported_in", _BOTH)
    if kw["supported_in"] == _BOTH:
        kw.setdefault("deprecated_since", _GONE)
    return KeySchema(key=key, label=label, description=description,
                     **kw)  # type: ignore[arg-type]


_METHODS = (
    ChoiceItem("extractFromSurface", "Find the feature edges from the "
               "surface by angle: includedAngle.", _BOTH,
               deprecated_since=_GONE),
    ChoiceItem("extractFromFile", "Read the feature edges from a file: "
               "featureEdgeFile.", _BOTH, deprecated_since=_GONE),
    ChoiceItem("none", "Extract no feature edges; still computes the "
               "closeness, curvature and proximity fields asked for.",
               _OPENCFD),
)

SCHEMAS: dict[str, KeySchema] = {
    "*": _k(
        "*", "Surface",
        "One surface whose feature edges are extracted, named after its file "
        "in constant/triSurface. The output takes the same name without the "
        "extension (motorBike.eMesh).",
    ),
    **feature_keys(_BOTH, deprecated_since=_GONE),
    "extractionMethod": _k(
        "extractionMethod", "Extraction method",
        "How the feature edges are found. A surface dictionary without it "
        "is skipped.",
        choices=_METHODS, required=True,
    ),
    "extractFromSurfaceCoeffs": _k(
        "extractFromSurfaceCoeffs", "Surface extraction settings",
        "extractFromSurface's parameters: includedAngle, geometricTestOnly.",
        note="Foundation 7 requires this sub-dictionary; OpenCFD also takes "
             "the parameters directly in the surface's dictionary.",
    ),
    "extractFromFileCoeffs": _k(
        "extractFromFileCoeffs", "File extraction settings",
        "extractFromFile's parameters: featureEdgeFile, geometricTestOnly.",
        note="Foundation 7 requires this sub-dictionary; OpenCFD also takes "
             "the parameters directly in the surface's dictionary.",
    ),
    "featureEdgeFile": _k(
        "featureEdgeFile", "Feature edge file",
        "extractFromFile: the file holding the feature edges, e.g. an .eMesh "
        "written earlier.",
    ),
    "surfaces": _k(
        "surfaces", "Surfaces",
        "The surface files to read, as a list of names or patterns, combined "
        "into one. Without it the dictionary's own name is the file; with a "
        "name that has no extension it is required.",
        supported_in=_OPENCFD,
    ),
    "scale": _k(
        "scale", "Scale",
        "A factor applied to the surface's coordinates when it is read, e.g. "
        "0.001 for a surface in millimetres.",
        supported_in=_OPENCFD,
    ),
    "intersectionMethod": _k(
        "intersectionMethod", "Self-intersection",
        "Whether to look for edges where the surface intersects itself, and "
        "add them as features.",
        supported_in=_OPENCFD, default="none",
        choices=(
            ChoiceItem("none", "Do not look.", _OPENCFD),
            ChoiceItem("self", "Edges where the surface cuts itself.",
                       _OPENCFD),
            ChoiceItem("region", "Edges where one region of the surface cuts "
                       "another.", _OPENCFD),
        ),
    ),
    "loadingOption": _k(
        "loadingOption", "Loading option",
        "How the regions of several surface files are combined when they "
        "are read as one.",
        supported_in=_OPENCFD,
        choices=(
            ChoiceItem("single", "All in one region.", _OPENCFD),
            ChoiceItem("file", "One region per file.", _OPENCFD),
            ChoiceItem("offset", "Each file's own regions, numbered on from "
                       "the previous file's.", _OPENCFD),
            ChoiceItem("merge", "Regions of the same name merged.", _OPENCFD),
        ),
        note="The default is file when intersectionMethod is region, offset "
             "otherwise.",
    ),
    "closeness": _k(
        "closeness", "Closeness",
        "Whether to compute, for each face, how close the surface comes to "
        "itself across the inside and the outside — where the gaps are "
        "narrow.",
        default="false",
    ),
    "writeFeatureEdgeMesh": _k(
        "writeFeatureEdgeMesh", "Write feature edge mesh",
        "surfaceFeatureExtract reads no writeFeatureEdgeMesh: the .eMesh file "
        "is always written.",
        supported_in=(), status="ineffective",
    ),
    "subsetFeatures.strictNonManifoldEdges": _k(
        "strictNonManifoldEdges", "Strict non-manifold edges",
        "With nonManifoldEdges false, whether to remove also the edges that "
        "join exactly four faces.",
        supported_in=(OPENCFD_V2412_V2606,), default="true",
    ),
}

# The method's parameters may sit in its Coeffs sub-dictionary.
for _coeffs, _keys in (
    ("extractFromSurfaceCoeffs", ("includedAngle", "geometricTestOnly")),
    ("extractFromFileCoeffs", ("featureEdgeFile", "geometricTestOnly")),
):
    for _key in _keys:
        SCHEMAS[f"{_coeffs}.{_key}"] = SCHEMAS[_key]
