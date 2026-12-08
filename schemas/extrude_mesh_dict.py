# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Schema for `system/extrudeMeshDict`.

``extrudeMesh`` builds a mesh by sweeping a patch or a surface through layers
of cells -- a 2-D case made one cell thick (``plane``), an axisymmetric wedge,
a sector, a shell. Read from ``extrudeMesh.C`` and the extrude models
(``src/mesh/extrudeModel`` in Foundation, ``src/mesh/extrudeModel`` in
OpenCFD) in each complete tree.

Where a model's settings live has changed, and the change is what makes old
dictionaries fail on new releases:

- OpenCFD and Foundation 7-12 read them from ``<model>Coeffs`` (or the top
  level when that is absent), with the C++ class's own name: ``plane`` reads
  ``linearNormalCoeffs``, ``wedge`` and ``cyclicSector`` read
  ``sectorCoeffs``. ``nLayers`` and ``expansionRatio`` are top-level,
  defaulting to 1.
- Foundation 13 takes the model from an ``extrudeModel { type …; … }``
  dictionary as well as the old word, and reads coefficients under the
  selected name: ``planeCoeffs``, ``wedgeCoeffs``, ``cyclicSectorCoeffs``.
- Foundation 14 reads everything -- ``nLayers`` and ``expansionRatio``
  included, now required except by the single-layer ``plane`` and ``wedge``
  -- from the model's dictionary: ``extrudeModel { … }``, or ``<model>`` /
  ``<model>Coeffs``, or the top level.

Model keys are kept plain, so they answer in any of those places; the
coefficient dictionaries themselves are listed with the releases that read
them.
"""
from __future__ import annotations

from schemas._base import (
    BOTH,
    FOUNDATION_V7_V11,
    FOUNDATION_V12_V14,
    FOUNDATION_V13_V14,
    OPENCFD_SERIES,
    OPENCFD_V2206_V2606,
    ChoiceItem,
    KeySchema,
)

TARGET_FILE = "extrudeMeshDict"

_V12 = (FOUNDATION_V12_V14,)
_V13 = (FOUNDATION_V13_V14,)
_OPENCFD = (OPENCFD_SERIES,)
_RADIAL = (FOUNDATION_V7_V11, OPENCFD_SERIES)


def _k(key: str, label: str, description: str, **kw: object) -> KeySchema:
    kw.setdefault("supported_in", BOTH)
    return KeySchema(key=key, label=label, description=description,
                     **kw)  # type: ignore[arg-type]


_MODELS = (
    ChoiceItem("linearNormal", "Layers along each point's normal, to a total "
               "thickness.", BOTH),
    ChoiceItem("plane", "One layer along the normal, with empty patches front "
               "and back — a 2-D mesh from a patch.", BOTH),
    ChoiceItem("linearDirection", "Layers in one fixed direction, to a total "
               "thickness.", BOTH),
    ChoiceItem("sector", "Layers rotated about an axis, through an angle.",
               BOTH),
    ChoiceItem("wedge", "One layer rotated about an axis, with wedge patches "
               "front and back — an axisymmetric mesh.", BOTH),
    ChoiceItem("cyclicSector", "Layers rotated about an axis, with cyclic "
               "patches front and back.", BOTH),
    ChoiceItem("linearRadial", "Layers outward from the origin to radius R.",
               BOTH),
    ChoiceItem("radial", "Layers outward from the origin to the radii R gives "
               "per layer.", _RADIAL, deprecated_since="Foundation v12",
               note="Foundation 12 renamed it sphericalRadial and does not "
                    "accept this name."),
    ChoiceItem("sphericalRadial", "Layers outward from the origin to the radii "
               "R gives per layer.", _V12),
    ChoiceItem("cylindricalRadial", "Layers outward from an axis to the radii "
               "R gives per layer.", _V12),
    ChoiceItem("sigmaRadial", "Layers outward from the origin, spaced by "
               "pressure levels of a stratified atmosphere.", BOTH),
    ChoiceItem("path", "The patch swept along a path read from an edge-mesh "
               "file.", _V13),
    ChoiceItem("polyline", "Layers along a polyline of vertices and edges, "
               "written as in blockMeshDict.", _OPENCFD),
    ChoiceItem("offsetSurface", "Layers filling the space between a surface "
               "and an offset copy of it with the same topology.", _OPENCFD),
)

_F14_LAYERS = (
    "Foundation 14 reads it from the model's dictionary — extrudeModel { … } "
    "or <model>Coeffs when there is one, so a top-level value beside such a "
    "dictionary is then not read — and requires it, except for plane and "
    "wedge."
)

_COEFFS: tuple[tuple[str, str, tuple[str, ...], str], ...] = (
    ("linearNormalCoeffs", "linearNormal", BOTH,
     "OpenCFD and Foundation 7-12 read it for plane as well."),
    ("linearDirectionCoeffs", "linearDirection", BOTH, ""),
    ("linearRadialCoeffs", "linearRadial", BOTH, ""),
    ("radialCoeffs", "radial", _RADIAL, ""),
    ("sphericalRadialCoeffs", "sphericalRadial", _V12, ""),
    ("cylindricalRadialCoeffs", "cylindricalRadial", _V12, ""),
    ("sigmaRadialCoeffs", "sigmaRadial", BOTH, ""),
    ("sectorCoeffs", "sector", BOTH,
     "OpenCFD and Foundation 7-12 read it for wedge and cyclicSector as well; "
     "Foundation 13 on reads wedgeCoeffs and cyclicSectorCoeffs for those."),
    ("wedgeCoeffs", "wedge", _V13,
     "OpenCFD and Foundation 7-12 do not read it: wedge takes sectorCoeffs "
     "there."),
    ("cyclicSectorCoeffs", "cyclicSector", _V13,
     "OpenCFD and Foundation 7-12 do not read it: cyclicSector takes "
     "sectorCoeffs there."),
    ("planeCoeffs", "plane", _V13,
     "OpenCFD and Foundation 7-12 do not read it: plane takes "
     "linearNormalCoeffs there."),
    ("pathCoeffs", "path", _V13, ""),
    ("polylineCoeffs", "polyline", _OPENCFD, ""),
    ("offsetSurfaceCoeffs", "offsetSurface", _OPENCFD, ""),
)

SCHEMAS: dict[str, KeySchema] = {
    # ── what to extrude ──
    "constructFrom": _k(
        "constructFrom", "Construct from",
        "What is extruded.",
        required=True,
        choices=(
            ChoiceItem("patch", "Patches (or face zones) of the mesh in "
                       "sourceCase, into a new mesh of the layers alone.",
                       BOTH),
            ChoiceItem("mesh", "As patch, but the new layers are added to "
                       "the original mesh.", BOTH),
            ChoiceItem("surface", "A surface read from the file named in "
                       "surface.", BOTH),
        ),
    ),
    "sourceCase": _k(
        "sourceCase", "Source case",
        "patch, mesh: the case whose mesh holds the patches to extrude — "
        "often \"$FOAM_CASE\" or a neighbouring case.",
    ),
    "sourcePatches": _k(
        "sourcePatches", "Source patches",
        "patch, mesh: the patches to extrude, as a list. With a single patch, "
        "the extruded front keeps that patch's name.",
        note="OpenCFD accepts patterns and, from v2206, sourceFaceZones "
             "instead.",
    ),
    "sourceFaceZones": _k(
        "sourceFaceZones", "Source face zones",
        "patch, mesh: face zones to extrude instead of patches, as a list. "
        "Read only when sourcePatches is absent.",
        supported_in=(OPENCFD_V2206_V2606,),
    ),
    "zoneNames": _k(
        "zoneNames", "Cell zones",
        "Put the extruded cells in cell zones: one name per source patch, a "
        "single name for them all, or patchNames to name each zone after "
        "its patch.",
        supported_in=_V12,
    ),
    "exposedPatchName": _k(
        "exposedPatchName", "Exposed patch",
        "patch: the patch the back of the extrusion goes into; it may be the "
        "source patch itself.",
    ),
    "surface": _k(
        "surface", "Surface",
        "surface: the surface file to extrude.",
    ),
    "flipNormals": _k(
        "flipNormals", "Flip normals",
        "Whether to extrude against the faces' normals rather than along "
        "them (patch and surface).",
        required=True,
    ),
    # ── the model ──
    "extrudeModel": _k(
        "extrudeModel", "Extrude model",
        "How the layers are placed. Its settings go in <model>Coeffs or at "
        "the top level; from Foundation 13 the model may instead be a "
        "dictionary holding type and the settings.",
        required=True, choices=_MODELS,
    ),
    # Plain, not `extrudeModel.type`: qualifying it would declare an
    # `extrudeModel` namespace and so hide the plain `nLayers` inside it.
    "type": _k(
        "type", "Extrude model",
        "How the layers are placed.",
        supported_in=_V13, choices=tuple(
            ChoiceItem(c.value, c.description, _V13)
            for c in _MODELS if any("Foundation" in s for s in c.supported_in)
            and c.value != "radial"),
    ),
    "nLayers": _k(
        "nLayers", "Number of layers",
        "How many layers of cells to make. plane and wedge always make one.",
        default="1", note=_F14_LAYERS,
    ),
    "expansionRatio": _k(
        "expansionRatio", "Expansion ratio",
        "Each layer's thickness over the one before it; 1 makes them even. "
        "sigmaRadial ignores it.",
        default="1", note=_F14_LAYERS,
    ),
    # ── model settings ──
    "thickness": _k(
        "thickness", "Thickness",
        "linearNormal, plane, linearDirection: the total thickness of the "
        "layers.",
    ),
    "firstCellThickness": _k(
        "firstCellThickness", "First cell thickness",
        "linearNormal, plane: the first layer's thickness, the rest sharing "
        "what is left of thickness evenly; 0 leaves the layers to "
        "expansionRatio.",
        default="0",
    ),
    "direction": _k(
        "direction", "Direction",
        "linearDirection: the direction to extrude in, as a vector.",
    ),
    "axis": _k(
        "axis", "Axis",
        "sector, wedge, cyclicSector: the axis to rotate about. "
        "cylindricalRadial: the axis to extrude away from.",
    ),
    "axisPt": _k(
        "axisPt", "Point on axis",
        "sector, wedge, cyclicSector, cylindricalRadial: a point the axis "
        "passes through.",
        note="OpenCFD's name is point; it still reads axisPt.",
    ),
    "point": _k(
        "point", "Point on axis",
        "sector, wedge, cyclicSector: a point the axis passes through.",
        supported_in=_OPENCFD,
        note="Foundation reads only axisPt.",
    ),
    "angle": _k(
        "angle", "Angle",
        "sector, wedge, cyclicSector: the angle swept, in degrees. With one "
        "layer the sweep is split evenly either side of the patch.",
    ),
    "R": _k(
        "R", "Radius",
        "linearRadial: the outer radius. radial, sphericalRadial, "
        "cylindricalRadial: the radius of each layer, as a function of the "
        "layer number — table ((0 0.01) (10 0.1)), for example.",
    ),
    "Rsurface": _k(
        "Rsurface", "Surface radius",
        "linearRadial: the radius to start from, instead of each point's own "
        "distance from the origin; negative means the latter.",
        default="-1",
    ),
    "RTbyg": _k(
        "RTbyg", "RT/g",
        "sigmaRadial: the scale height R T / g of the atmosphere.",
    ),
    "pRef": _k(
        "pRef", "Reference pressure",
        "sigmaRadial: the pressure at the surface.",
    ),
    "pStrat": _k(
        "pStrat", "Top pressure",
        "sigmaRadial: the pressure at the top of the layers.",
    ),
    "path": _k(
        "path", "Path",
        "path: the edge-mesh file (.eMesh, .obj, …) the patch is swept "
        "along.",
        supported_in=_V13,
    ),
    "vertices": _k(
        "vertices", "Vertices",
        "polyline: the points of the line, as a list.",
        supported_in=_OPENCFD,
    ),
    "edges": _k(
        "edges", "Edges",
        "polyline: the line's segments between vertices, written as "
        "blockMeshDict edges (line 0 1, arc 1 2 (…), …); it must be "
        "continuous and smooth.",
        supported_in=_OPENCFD,
    ),
    "toleranceCheck": _k(
        "toleranceCheck", "Tolerance",
        "polyline: how far the segments may miss each other's ends and "
        "tangents before the line counts as broken.",
        supported_in=_OPENCFD,
    ),
    "baseSurface": _k(
        "baseSurface", "Base surface",
        "offsetSurface: the surface the patch was meshed to.",
        supported_in=_OPENCFD,
    ),
    "offsetSurface": _k(
        "offsetSurface", "Offset surface",
        "offsetSurface: the surface to extrude to — the same topology as "
        "baseSurface, moved.",
        supported_in=_OPENCFD,
    ),
    "project": _k(
        "project", "Project",
        "offsetSurface: whether to project the patch's points onto the base "
        "surface first.",
        supported_in=_OPENCFD, default="false",
    ),
    # ── afterwards ──
    "mergeFaces": _k(
        "mergeFaces", "Merge faces",
        "Whether to merge the front and back of the extrusion into one — "
        "only sensible for a full 360° sector or wedge.",
        required=True,
    ),
    "mergeTol": _k(
        "mergeTol", "Merge tolerance",
        "Collapse edges shorter than this fraction of the mesh's smallest "
        "bounding-box size; 0 turns it off.",
        default="1e-4",
    ),
    # A single layer is always one: nothing reads nLayers here.
    "planeCoeffs.nLayers": _k(
        "nLayers", "Number of layers",
        "plane always makes one layer: its nLayers is not read.",
        supported_in=(), status="ineffective",
    ),
}

for _name, _model, _span, _note in _COEFFS:
    SCHEMAS[_name] = _k(
        _name, f"{_model} coefficients",
        f"The settings of the {_model} model. They may also sit at the top "
        "level.",
        supported_in=_span, note=_note,
    )
