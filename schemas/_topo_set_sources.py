# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""The topoSet sources and their parameters, shared by two dictionaries.

`topoSetDict` names a source in each action (``source boxToCell;``) and
`setFieldsDict` names one as each ``regions`` entry (``boxToCell { … }``); both
construct it through the same ``topoSetSource::New``, so the source list and the
keys a source reads are one table here rather than two that could drift apart.

Measured, not recalled:

- **Which sources exist where** -- every ``addToRunTimeSelectionTable(
  topoSetSource, …, word)`` (and its ``addNamed`` form) in the complete trees of
  Foundation 7-12, foamlore's Foundation 13 checkout and OpenCFD v2106-v2606.
  Foundation 13 moved the sources to ``src/topoSetSources`` and deprecated the
  ``topoSet`` utility in favour of ``createZones``, and Foundation 14's
  setFields stopped reading the ``regions`` layout -- so the spans in this
  table close at 13, which is right for setFieldsDict. topoSet itself was
  *not* deleted: Foundation 14 still builds it, with every source, from
  ``applications/utilities/deprecated/topoSet``. All 54 source files read the
  same keys there as in 13, so `through_v14` reopens the spans for
  topoSetDict alone.
- **Which keys a source reads** -- every ``lookup``/``get``/``readEntry``/
  ``getCompat``/``lookupBackwardsCompatible``/… call in each source's ``.C``,
  plus OpenCFD's ``topoSetSource::readNames`` (``sets`` → ``zones`` → ``set`` →
  ``zone``), which reads its names out of sight of the source files.

One parameter table serves every source, because a key means the same thing
wherever it appears (``radius`` is a radius, ``set`` a set name) and the parsed
tree does not say which source a key belongs to: in a topoSet action the keys
sit beside ``source``, not under it. So a description names the sources that
read the key and its ``supported_in`` is the union over them.

``name`` and ``type`` are kept out of `PARAMS`: Foundation 7-9 read a zone or
patch name as ``name`` (10 on still accept it) and 7-11 read shapeToCell's
shape as ``type``, but beside ``source`` in a topoSet action those keys are the
action's own ``name`` and ``type``, so a parameter entry there would answer for
the wrong thing. `NAME_PARAM` is offered only where a source's keys sit apart,
in ``sourceInfo`` and in a setFields region.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from schemas._base import (
    FOUNDATION_SERIES,
    FOUNDATION_V7_V13,
    FOUNDATION_V8_V13,
    FOUNDATION_V8_V14,
    FOUNDATION_V9_V13,
    FOUNDATION_V9_V14,
    FOUNDATION_V10_V13,
    FOUNDATION_V10_V14,
    FOUNDATION_V12_V13,
    FOUNDATION_V12_V14,
    FOUNDATION_V13,
    FOUNDATION_V13_V14,
    OPENCFD_SERIES,
    OPENCFD_V2112_V2606,
    OPENCFD_V2206_V2606,
    OPENCFD_V2212_V2606,
    OPENCFD_V2412_V2606,
    OPENCFD_V2606,
    ChoiceItem,
    KeySchema,
)

#: Both forks, for as long as Foundation had topoSet.
TOPO_SET = (FOUNDATION_V7_V13, OPENCFD_SERIES)
#: Where Foundation's span ends in setFieldsDict: 14 ignores `regions`.
TOPO_SET_REMOVED = "Foundation v14"

#: A Foundation span closed at 13, reopened to 14.
_THROUGH_14 = {
    FOUNDATION_V7_V13: FOUNDATION_SERIES,
    FOUNDATION_V8_V13: FOUNDATION_V8_V14,
    FOUNDATION_V9_V13: FOUNDATION_V9_V14,
    FOUNDATION_V10_V13: FOUNDATION_V10_V14,
    FOUNDATION_V12_V13: FOUNDATION_V12_V14,
    FOUNDATION_V13: FOUNDATION_V13_V14,
}


def _tags_through_v14(tags: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(_THROUGH_14.get(t, t) for t in tags)


def through_v14(item: KeySchema | ChoiceItem) -> KeySchema | ChoiceItem:
    """*item* as topoSetDict reads it: Foundation spans closed at 13 run to 14.

    Foundation 14 still builds topoSet from
    ``applications/utilities/deprecated/topoSet``, printing that createZones
    supersedes it and then running the actions -- the same 54 sources, each
    reading the same keys as in 13 (compared literal by literal, 2026-12-05).
    So a span that closed only because the utility was thought gone is
    reopened, and the ``Foundation v14`` end it carried goes with it. A span
    that closed for a reason of its own (a renamed key) is left alone.
    """
    widened = _tags_through_v14(item.supported_in)
    since = "" if (item.deprecated_since == TOPO_SET_REMOVED
                   and widened != item.supported_in) else item.deprecated_since
    if isinstance(item, KeySchema):
        return replace(item, supported_in=widened, deprecated_since=since,
                       choices=tuple(through_v14(c) for c in item.choices))  # type: ignore[misc]
    return replace(item, supported_in=widened, deprecated_since=since)

_OPENCFD = (OPENCFD_SERIES,)


@dataclass(frozen=True)
class Source:
    description: str
    supported_in: tuple[str, ...] = TOPO_SET


def source_kind(name: str) -> str:
    """``cell``, ``face`` or ``point`` for a set source; ``zone`` otherwise.

    The name says it: every source ends in ``ToCell``/``ToFace``/``ToPoint``
    or in ``ToCellZone``/``ToFaceZone``/``ToPointZone``.
    """
    if name.endswith("Zone"):
        return "zone"
    for suffix, kind in (("ToCell", "cell"), ("ToFace", "face"), ("ToPoint", "point")):
        if name.endswith(suffix):
            return kind
    return "zone"


SOURCES: dict[str, Source] = {
    # ── cells ──
    "badQualityToCell": Source(
        "Cells that fail the mesh-quality checks of meshQualityDict."),
    "boundaryToCell": Source(
        "Cells with at least one face on the boundary.", _OPENCFD),
    "boxToCell": Source(
        "Cells whose centre lies inside a box (box, boxes, or "
        "min/max)."),
    "cellToCell": Source(
        "Cells of another cellSet (set), copied."),
    "clipPlaneToCell": Source(
        "Cells whose centre lies on the side of a plane (point, normal) "
        "that the normal points to.", (OPENCFD_V2212_V2606,)),
    "cylinderAnnulusToCell": Source(
        "Cells whose centre lies inside a hollow cylinder (point1, point2, "
        "innerRadius, and outerRadius or radius)."),
    "cylinderToCell": Source(
        "Cells whose centre lies inside a cylinder (point1, point2, "
        "radius)."),
    "faceToCell": Source(
        "Cells next to the faces of a faceSet (set), chosen by option: "
        "owner, neighbour, any or all."),
    "faceZoneToCell": Source(
        "Cells on one side of a faceZone (zone), chosen by option."),
    "fieldToCell": Source(
        "Cells whose value of a field (field, read from the time directory) "
        "lies between min and max."),
    "haloToCell": Source(
        "Cells surrounding the current set, steps layers deep.", _OPENCFD),
    "hemisphereToCell": Source(
        "Cells whose centre lies inside a hemisphere (centre, radius, "
        "axis).", (FOUNDATION_V12_V13,)),
    "labelToCell": Source(
        "Cells listed by index (value)."),
    "nbrToCell": Source(
        "Cells with no more than neighbours neighbouring cells."),
    "nearestToCell": Source(
        "The cell nearest to each of points."),
    "patchDistanceToCell": Source(
        "Cells within distance of the patches named in patch/patches.",
        (FOUNDATION_V9_V13, OPENCFD_V2606)),
    "patchToCell": Source(
        "Cells next to the faces of the patches named in patch/patches.",
        _OPENCFD),
    "pointToCell": Source(
        "Cells using the points of a pointSet (set), chosen by option: any "
        "or edge."),
    "regionToCell": Source(
        "The connected region of cells, bounded by a cellSet (set), that "
        "contains insidePoints; nErode shrinks the set first."),
    "regionsToCell": Source(
        "Like regionToCell, but each of insidePoints may select its own "
        "region.", _OPENCFD),
    "rotatedBoxToCell": Source(
        "Cells whose centre lies inside a box of any orientation: a corner "
        "origin and the edge vectors i, j, k."),
    "searchableSurfaceToCell": Source(
        "Cells inside a searchable surface (surfaceType, surfaceName).",
        _OPENCFD),
    "shapeToCell": Source(
        "Cells of one shape (shape): hex, wedge, prism, pyr, tet, tetWedge, "
        "splitHex."),
    "sphereToCell": Source(
        "Cells whose centre lies inside a sphere (centre or origin, "
        "radius, optional innerRadius)."),
    "surfaceToCell": Source(
        "Cells inside, outside or cut by a triangulated surface (file)."),
    "targetVolumeToCell": Source(
        "Cells swept by a plane moving along normal until they add up to "
        "volume."),
    "truncatedConeToCell": Source(
        "Cells whose centre lies inside a truncated cone (point1, point2, "
        "radius1, radius2).", (FOUNDATION_V12_V13,)),
    "zoneToCell": Source(
        "Cells of a cellZone (zone, or several in zones)."),
    # ── faces ──
    "badQualityToFace": Source(
        "Faces that fail the mesh-quality checks of meshQualityDict."),
    "boundaryToFace": Source(
        "Every boundary face."),
    "boxToFace": Source(
        "Faces whose centre lies inside a box (box, boxes, or "
        "min/max)."),
    "cellToFace": Source(
        "Faces of the cells of a cellSet (set), chosen by option: all, "
        "both (faces between two cells of the set), or outside (OpenCFD)."),
    "clipPlaneToFace": Source(
        "Faces whose centre lies on the side of a plane (point, normal) "
        "that the normal points to.", (OPENCFD_V2212_V2606,)),
    "cylinderAnnulusToFace": Source(
        "Faces whose centre lies inside a hollow cylinder."),
    "cylinderToFace": Source(
        "Faces whose centre lies inside a cylinder (point1, point2, "
        "radius)."),
    "faceToFace": Source(
        "Faces of another faceSet (set), copied."),
    "holeToFace": Source(
        "Faces that close the holes separating points from each other.",
        (OPENCFD_V2206_V2606,)),
    "labelToFace": Source(
        "Faces listed by index (value)."),
    "normalToFace": Source(
        "Faces whose normal lies within cos of normal."),
    "patchFluxToFace": Source(
        "Boundary faces of a patch through which a flux field (field) "
        "flows in, or out (inflow).", (FOUNDATION_V10_V13,)),
    "patchToFace": Source(
        "Faces of the patches named in patch (a regular expression "
        "allowed) or patches."),
    "pointToFace": Source(
        "Faces using the points of a pointSet (set), chosen by option: "
        "any, all or edge."),
    "regionToFace": Source(
        "The connected region of a faceSet (set) that contains "
        "nearPoint."),
    "rotatedBoxToFace": Source(
        "Faces whose centre lies inside a box of any orientation.",
        (FOUNDATION_V10_V13,)),
    "searchableSurfaceToFace": Source(
        "Faces cut by a searchable surface (surfaceType, surfaceName).",
        _OPENCFD),
    "sphereToFace": Source(
        "Faces whose centre lies inside a sphere.", _OPENCFD),
    "zoneToFace": Source(
        "Faces of a faceZone (zone, or several in zones)."),
    # ── points ──
    "boxToPoint": Source(
        "Points inside a box (box, boxes, or min/max)."),
    "cellToPoint": Source(
        "Points of the cells of a cellSet (set)."),
    "clipPlaneToPoint": Source(
        "Points on the side of a plane (point, normal) that the normal "
        "points to.", (OPENCFD_V2212_V2606,)),
    "cylinderToPoint": Source(
        "Points inside a cylinder.", _OPENCFD),
    "faceToPoint": Source(
        "Points of the faces of a faceSet (set)."),
    "labelToPoint": Source(
        "Points listed by index (value)."),
    "nearestToPoint": Source(
        "The mesh point nearest to each of points."),
    "patchToPoint": Source(
        "Points on the patches named in patch/patches.",
        (OPENCFD_V2412_V2606,)),
    "pointToPoint": Source(
        "Points of another pointSet (set), copied."),
    "searchableSurfaceToPoint": Source(
        "Points inside a searchable surface.", _OPENCFD),
    "sphereToPoint": Source(
        "Points inside a sphere.", _OPENCFD),
    "surfaceToPoint": Source(
        "Points inside, outside or near a triangulated surface (file)."),
    "zoneToPoint": Source(
        "Points of a pointZone (zone, or several in zones)."),
    # ── zones ──
    "cellToFaceZone": Source(
        "The boundary faces of a cellSet (set), oriented out of it.",
        (OPENCFD_V2212_V2606,)),
    "faceZoneToFaceZone": Source(
        "The faces of another faceZone (zone), with their orientation."),
    "planeToFaceZone": Source(
        "Faces cut by a plane (point, normal), oriented along the normal.",
        (FOUNDATION_V8_V13, OPENCFD_SERIES)),
    "searchableSurfaceToFaceZone": Source(
        "Faces cut by a searchable surface, oriented by it."),
    "setAndNormalToFaceZone": Source(
        "The faces of a faceSet, oriented along normal."),
    "setAndPointToFaceZone": Source(
        "The faces of a faceSet, oriented relative to point.",
        (FOUNDATION_V13,)),
    "setToCellZone": Source(
        "The cells of a cellSet (set), as a cellZone."),
    "setToFaceZone": Source(
        "The faces of a faceSet (set, faceSet in older spellings), "
        "oriented by their owner cell."),
    "setToPointZone": Source(
        "The points of a pointSet (set), as a pointZone."),
    "setsToFaceZone": Source(
        "The faces of a faceSet (faceSet), oriented out of a cellSet "
        "(cellSet); flip reverses them."),
}


def source_choices(kinds: tuple[str, ...] | None = None) -> tuple[ChoiceItem, ...]:
    """`ChoiceItem`s for the sources of the given kinds (all when None)."""
    return tuple(
        ChoiceItem(name, src.description, src.supported_in)
        for name, src in SOURCES.items()
        if kinds is None or source_kind(name) in kinds
    )


def _p(key: str, label: str, description: str,
       supported_in: tuple[str, ...] = TOPO_SET, **kw: object) -> KeySchema:
    # Every span carrying FOUNDATION_V*_V13 closed because topoSet went, which
    # `deprecated_since` records -- the convention for a measured end
    # (schemas/_base.py, OPEN_ENDED_SERIES).
    closed = any(v.startswith("Foundation") and v.endswith("v13") for v in supported_in)
    kw.setdefault("deprecated_since", TOPO_SET_REMOVED if closed else "")
    return KeySchema(key=key, label=label, description=description,
                     supported_in=supported_in, **kw)  # type: ignore[arg-type]


_OPTION_NOTE = (
    "The words depend on the source: faceToCell owner/neighbour/any/all, "
    "cellToFace all/both (OpenCFD also outside), pointToCell any/edge, "
    "pointToFace any/all/edge, cellToPoint and faceToPoint all, faceZoneToCell "
    "master/slave (OpenCFD also front/back/both), planeToFaceZone all/closest "
    "(OpenCFD; Foundation calls it include)."
)

#: Every parameter a source reads, keyed by the bare key name.
PARAMS: dict[str, KeySchema] = {
    # ── boxes ──
    "box": _p("box", "Box",
              "Two opposite corners, (xmin ymin zmin) (xmax ymax zmax). "
              "boxTo* select what lies inside; Foundation's rotatedBoxTo* "
              "start from it and rotate it."),
    "boxes": _p("boxes", "Boxes",
                "Several boxes at once, each written as its two corners: "
                "((x0 y0 z0) (x1 y1 z1) (x2 y2 z2) (x3 y3 z3))."),
    "min": _p("min", "Minimum",
              "Lower corner of the box (boxTo* in OpenCFD, with max or "
              "span); for fieldToCell, the lowest field value selected."),
    "max": _p("max", "Maximum",
              "Upper corner of the box (boxTo* in OpenCFD); for fieldToCell, "
              "the highest field value selected."),
    "span": _p("span", "Span",
               "Box size from min: the box is min to min + span.",
               (OPENCFD_V2112_V2606,)),
    # ── spheres, cylinders, cones ──
    "centre": _p("centre", "Centre",
                 "Centre of the sphere or hemisphere; for Foundation's "
                 "rotatedBoxTo*, the point the box rotates about.",
                 note="OpenCFD's sphere sources read origin and accept "
                      "centre as its old name."),
    "origin": _p("origin", "Origin",
                 "OpenCFD: centre of the sphere. rotatedBoxTo* (both forks): "
                 "the corner the edge vectors i, j, k start from.",
                 note="Foundation's sphereToCell reads centre, not origin."),
    "radius": _p("radius", "Radius",
                 "Radius of the sphere, cylinder or hemisphere; for OpenCFD's "
                 "cylinderAnnulusTo*, the outer radius."),
    "innerRadius": _p("innerRadius", "Inner radius",
                      "Radius of the hole: cells inside it are left out. "
                      "Required by cylinderAnnulusTo*, optional for OpenCFD's "
                      "sphere and cylinder sources."),
    "outerRadius": _p("outerRadius", "Outer radius",
                      "Outer radius of cylinderAnnulusTo*.",
                      note="OpenCFD renamed it radius in v2206 and still "
                           "accepts this spelling; Foundation reads only "
                           "this one.",
                      deprecated_since="OpenCFD v2206"),
    "point1": _p("point1", "Axis start",
                 "Centre of one end of the cylinder or cone.",
                 (FOUNDATION_V9_V13, OPENCFD_V2206_V2606), renamed_from=("p1",)),
    "point2": _p("point2", "Axis end",
                 "Centre of the other end of the cylinder or cone.",
                 (FOUNDATION_V9_V13, OPENCFD_V2206_V2606), renamed_from=("p2",)),
    "p1": _p("p1", "Axis start (old name)",
             "Centre of one end of the cylinder.",
             status="renamed", use_instead="point1",
             note="The only spelling before Foundation v9 and OpenCFD v2206; "
                  "both forks still accept it.",
             deprecated_since="Foundation v9, OpenCFD v2206"),
    "p2": _p("p2", "Axis end (old name)",
             "Centre of the other end of the cylinder.",
             status="renamed", use_instead="point2",
             note="The only spelling before Foundation v9 and OpenCFD v2206; "
                  "both forks still accept it.",
             deprecated_since="Foundation v9, OpenCFD v2206"),
    "radius1": _p("radius1", "Radius at point1",
                  "Radius of the truncated cone at point1.",
                  (FOUNDATION_V12_V13,)),
    "radius2": _p("radius2", "Radius at point2",
                  "Radius of the truncated cone at point2.",
                  (FOUNDATION_V12_V13,)),
    "axis": _p("axis", "Axis",
               "Direction from the centre to the pole of the hemisphere.",
               (FOUNDATION_V12_V13,)),
    # ── rotated boxes ──
    "i": _p("i", "Edge i", "First edge vector of the rotated box, from origin."),
    "j": _p("j", "Edge j", "Second edge vector of the rotated box."),
    "k": _p("k", "Edge k", "Third edge vector of the rotated box."),
    "hex": _p("hex", "Hex", "The rotated box's eight corners, written out.",
              (FOUNDATION_V7_V13,)),
    "n1": _p("n1", "Rotate from",
             "With n2 and box: rotate the box so that this direction "
             "turns into n2.", (FOUNDATION_V10_V13,)),
    "n2": _p("n2", "Rotate to", "The direction n1 is turned into.",
             (FOUNDATION_V10_V13,)),
    # ── planes and directions ──
    "point": _p("point", "Point on plane",
                "A point on the plane (clipPlaneTo*, planeToFaceZone); for "
                "setAndPointToFaceZone, the point the faces are oriented "
                "relative to.", (FOUNDATION_V8_V13, OPENCFD_SERIES)),
    "normal": _p("normal", "Normal",
                 "Normal of the plane, or the direction the faces are compared "
                 "with (normalToFace) or oriented along (setAndNormalToFaceZone, "
                 "targetVolumeToCell)."),
    "cos": _p("cos", "Cosine tolerance",
              "normalToFace: a face is selected when 1 minus the cosine of the "
              "angle between its normal and normal is below this (0.01 is "
              "about 8°)."),
    "include": _p("include", "Include",
                  "planeToFaceZone: all faces cut by the plane, or only the "
                  "connected patch of them closest to point.",
                  (FOUNDATION_V8_V13,),
                  note="OpenCFD reads the same words as option."),
    "option": _p("option", "Option", "Which neighbouring entities to select.",
                 note=_OPTION_NOTE),
    "flip": _p("flip", "Flip", "Reverse the orientation of the faces."),
    # ── other sets, zones, patches ──
    "set": _p("set", "Set name",
              "The set the source starts from (cellToCell, faceToCell, "
              "setToCellZone, …), or the set bounding the region (regionTo*)."),
    "sets": _p("sets", "Set names", "Several sets at once, as a list.",
               _OPENCFD, note="Read before set when both are present."),
    "zone": _p("zone", "Zone name", "The zone the source starts from.",
               note="Foundation 7-9's zoneTo* read it as name."),
    "zones": _p("zones", "Zone names", "Several zones at once, as a list.",
                _OPENCFD),
    "cellSet": _p("cellSet", "Cell set",
                  "setsToFaceZone: the cellSet the faces are oriented out of. "
                  "Also an older spelling of set for setToCellZone."),
    "faceSet": _p("faceSet", "Face set",
                  "setsToFaceZone: the faceSet to turn into a zone. Also an "
                  "older spelling of set for setToFaceZone and "
                  "setAndNormalToFaceZone."),
    "cellSets": _p("cellSets", "Cell sets", "holeToFace: cellSets to work in.",
                   (OPENCFD_V2206_V2606,)),
    "faceSets": _p("faceSets", "Face sets",
                   "holeToFace: faceSets to work in.", (OPENCFD_V2206_V2606,)),
    "patch": _p("patch", "Patch",
                "The patch to select from; a regular expression in quotes "
                "selects several.",
                (FOUNDATION_V9_V13, OPENCFD_SERIES),
                note="Foundation 7-9's patchToFace read it as name."),
    "patches": _p("patches", "Patches", "Several patches at once, as a list.",
                  (FOUNDATION_V9_V13, OPENCFD_SERIES)),
    # ── regions and points ──
    "insidePoints": _p("insidePoints", "Inside points",
                       "Points inside the region to keep, as a list."),
    "insidePoint": _p("insidePoint", "Inside point",
                      "A single point inside the region to keep."),
    "nErode": _p("nErode", "Erosion layers",
                 "regionToCell: shrink the bounding set by this many cell "
                 "layers before the region is found, to close small gaps."),
    "nearPoint": _p("nearPoint", "Near point",
                    "regionToFace: a point near the region of faces to keep."),
    "points": _p("points", "Points",
                 "The points whose nearest cells or mesh points are selected "
                 "(nearestTo*); for holeToFace, the points to separate."),
    "neighbours": _p("neighbours", "Neighbours",
                     "nbrToCell: select cells with at most this many "
                     "neighbours."),
    "steps": _p("steps", "Steps", "haloToCell: how many layers to add.",
                _OPENCFD),
    "erode": _p("erode", "Erode", "holeToFace: erode the face set first.",
                (OPENCFD_V2206_V2606,)),
    "distance": _p("distance", "Distance",
                   "patchDistanceToCell: select cells within this distance of "
                   "the patches.", (FOUNDATION_V9_V13, OPENCFD_V2606)),
    "minDistance": _p("minDistance", "Minimum distance",
                      "patchDistanceToCell: leave out cells nearer than this.",
                      (OPENCFD_V2606,)),
    # ── values ──
    "field": _p("field", "Field",
                "fieldToCell: the field compared against min/max; "
                "patchFluxToFace: the flux field."),
    "value": _p("value", "Labels", "labelTo*: the indices to select."),
    "volume": _p("volume", "Target volume",
                 "targetVolumeToCell: the total cell volume to reach."),
    "shape": _p("shape", "Shape", "shapeToCell: the cell shape to select.",
                (FOUNDATION_V12_V13, OPENCFD_SERIES),
                note="Foundation 7-11 read it as type."),
    "inflow": _p("inflow", "Inflow",
                 "patchFluxToFace: select the inflow faces (true) or the "
                 "outflow faces (false).", (FOUNDATION_V10_V13,)),
    # ── surfaces ──
    "file": _p("file", "Surface file",
               "The triangulated surface (STL, OBJ, …), relative to "
               "constant/triSurface."),
    "fileType": _p("fileType", "File type",
                   "The surface file's format, when its extension does not "
                   "say.", _OPENCFD),
    "scale": _p("scale", "Scale", "Factor applied to the surface's points.",
                _OPENCFD),
    "outsidePoints": _p("outsidePoints", "Outside points",
                        "surfaceToCell: points outside the surface, which "
                        "decide which side is inside."),
    "includeCut": _p("includeCut", "Include cut cells",
                     "surfaceToCell: select cells the surface passes through."),
    "includeInside": _p("includeInside", "Include inside",
                        "Select what lies inside the surface."),
    "includeOutside": _p("includeOutside", "Include outside",
                         "Select what lies outside the surface."),
    "nearDistance": _p("nearDistance", "Near distance",
                       "Select what lies within this distance of the surface "
                       "(-1 to switch off)."),
    "curvature": _p("curvature", "Curvature",
                    "surfaceToCell: select cut cells only where the surface "
                    "curves more than this (-100 to switch off)."),
    "useSurfaceOrientation": _p(
        "useSurfaceOrientation", "Use surface orientation",
        "surfaceToCell: decide inside from the surface normals instead of "
        "outsidePoints; the surface must be closed."),
    "surface": _p("surface", "Surface",
                  "searchableSurfaceToFaceZone: the searchable surface type.",
                  (FOUNDATION_V7_V13,),
                  note="OpenCFD reads surfaceType, and this key when "
                       "surfaceType is absent: an old spelling it still "
                       "accepts."),
    "surfaceType": _p("surfaceType", "Surface type",
                      "The searchable surface type (e.g. triSurfaceMesh, box, "
                      "sphere).", _OPENCFD),
    "surfaceName": _p("surfaceName", "Surface name",
                      "The surface's name, e.g. its file name for a "
                      "triSurfaceMesh.", _OPENCFD),
    "tol": _p("tol", "Tolerance",
              "searchableSurfaceToFaceZone: tolerance of the intersection "
              "test.", (FOUNDATION_V9_V13,)),
}


#: Foundation's first spelling of a zone or patch name; see the module note.
NAME_PARAM = _p(
    "name", "Zone or patch name",
    "zoneTo*, faceZoneToCell and patchToFace: the zone or patch to select "
    "from.", (FOUNDATION_V7_V13,),
    note="The only spelling in Foundation 7-9; 10 on read zone or patch "
         "and still accept this one. OpenCFD reads zone or patch, and this "
         "one when they are absent.",
)


def params_under(prefix: str, *, with_name: bool = False) -> dict[str, KeySchema]:
    """`PARAMS` keyed ``<prefix>.<key>``, for one place they may appear.

    *with_name* adds `NAME_PARAM`, for a place where it cannot be mistaken
    for the action's own ``name``.
    """
    out = {f"{prefix}.{k}": v for k, v in PARAMS.items()}
    if with_name:
        out[f"{prefix}.name"] = NAME_PARAM
    return out
