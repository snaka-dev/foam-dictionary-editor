# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Feature-edge extraction keys shared by surfaceFeatureExtractDict and
surfaceFeaturesDict.

The two utilities are one lineage: ``surfaceFeatureExtract`` (every OpenCFD
release, Foundation 7) and ``surfaceFeatures``, which Foundation wrote in 7 and
kept alone from 8. Both read the same per-surface settings -- the feature
angle, trimming and subsetting the edges, the optional closeness, curvature
and proximity fields -- so the table is written once here and each module adds
the keys only its utility reads, under its own release spans.

Read from ``surfaceFeatureExtract.C`` (and its ``extractionMethod/``) and
``surfaceFeatures.C`` in each complete tree.
"""
from __future__ import annotations

from schemas._base import KeySchema


def feature_keys(span: tuple[str, ...], **kw: object) -> dict[str, KeySchema]:
    """The shared keys, each under *span*; *kw* (``deprecated_since``, …) goes
    on every entry."""

    def k(key: str, label: str, description: str, **extra: object) -> KeySchema:
        return KeySchema(key=key, label=label, description=description,
                         supported_in=span, **{**kw, **extra})  # type: ignore[arg-type]

    return {
        "includedAngle": k(
            "includedAngle", "Included angle",
            "An edge is a feature edge when the faces either side of it meet "
            "at less than this angle, in degrees: 180 keeps no edges, 0 "
            "keeps every edge. 150 is the usual choice.",
        ),
        "geometricTestOnly": k(
            "geometricTestOnly", "Geometric test only",
            "Whether to judge edges by angle alone, ignoring the surface's "
            "regions (patches): an edge between two regions is otherwise a "
            "feature whatever its angle.",
            default="false",
        ),
        "writeObj": k(
            "writeObj", "Write OBJ",
            "Whether to also write the feature edges as .obj files, to look "
            "at in ParaView or another viewer.",
            default="false",
        ),
        "writeVTK": k(
            "writeVTK", "Write VTK",
            "Whether to write the closeness, curvature and proximity fields "
            "as VTK files, when any of them is computed.",
            default="false",
        ),
        "curvature": k(
            "curvature", "Curvature",
            "Whether to compute the surface's curvature at each point.",
            default="false",
        ),
        "featureProximity": k(
            "featureProximity", "Feature proximity",
            "Whether to compute, for each face, the distance to the nearest "
            "feature edge, up to maxFeatureProximity.",
            default="false",
        ),
        "maxFeatureProximity": k(
            "maxFeatureProximity", "Maximum feature proximity",
            "featureProximity: how far to search for a feature edge.",
        ),
        "baffles": k(
            "baffles", "Baffles",
            "Regions of the surface that are baffles (zero-thickness walls), "
            "as a list of names; their edges are classified accordingly.",
        ),
        "addFeatures": k(
            "addFeatures", "Add features",
            "Add the edges of an existing extendedFeatureEdgeMesh, named in "
            "name, to the extracted ones.",
        ),
        "addFeatures.name": k(
            "name", "Feature file",
            "Name of the extendedFeatureEdgeMesh in "
            "constant/extendedFeatureEdgeMesh whose edges are added.",
        ),
        "trimFeatures": k(
            "trimFeatures", "Trim features",
            "Remove short feature lines: those shorter than minLen or with "
            "fewer edges than minElem.",
        ),
        "trimFeatures.minLen": k(
            "minLen", "Minimum length",
            "Feature lines shorter than this are removed.",
        ),
        "trimFeatures.minElem": k(
            "minElem", "Minimum edges",
            "Feature lines with fewer edges than this are removed.",
            default="0",
        ),
        "subsetFeatures": k(
            "subsetFeatures", "Subset features",
            "Keep only some of the feature edges: those inside or outside a "
            "box, cut by a plane, or of a kind (nonManifoldEdges, openEdges).",
        ),
        "subsetFeatures.insideBox": k(
            "insideBox", "Inside box",
            "Keep only the edges inside this box, (min) (max).",
        ),
        "subsetFeatures.outsideBox": k(
            "outsideBox", "Outside box",
            "Keep only the edges outside this box, (min) (max). Ignored when "
            "insideBox is given.",
        ),
        "subsetFeatures.nonManifoldEdges": k(
            "nonManifoldEdges", "Non-manifold edges",
            "Whether to keep edges shared by more than two faces — baffles "
            "joining the surface, for example.",
            default="true",
        ),
        "subsetFeatures.openEdges": k(
            "openEdges", "Open edges",
            "Whether to keep edges on the border of an open surface, which "
            "have a face on one side only.",
            default="true",
        ),
        "subsetFeatures.plane": k(
            "plane", "Plane",
            "Keep only the edges this plane cuts, written (normal) (point).",
            note="Foundation 9 on reads a plane dictionary instead: point …; "
                 "normal …;.",
        ),
    }
