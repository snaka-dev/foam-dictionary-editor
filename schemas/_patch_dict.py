# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""The keys of a patch's own dictionary, as constant/polyMesh/boundary holds it.

createPatchDict's ``patchInfo`` and each patch createBafflesDict makes
(``owner``/``neighbour``, ``master``/``slave``, or any entry of ``patches``)
are copied into the mesh's boundary file as they stand, so they take the keys a
patch there takes: its ``type``, its groups and, for a coupled patch, how its
two sides line up.

Read from ``polyPatch.C``, ``coupledPolyPatch.C`` and (Foundation 8 on)
``cyclicTransform.C`` in each complete tree. Foundation 8 replaced the
``transform`` word with ``transformType`` and spelled out the rotation and
separation it implies; it still reads ``transform`` and ``separationVector``
when the new names are absent.
"""
from __future__ import annotations

from schemas._base import (
    BOTH,
    FOUNDATION_SERIES,
    FOUNDATION_V7,
    FOUNDATION_V7_V9,
    FOUNDATION_V7_V10,
    FOUNDATION_V8_V14,
    FOUNDATION_V11_V14,
    OPENCFD_SERIES,
    OPENCFD_V2206_V2606,
    ChoiceItem,
    KeySchema,
)

_TRANSFORM_V8 = (FOUNDATION_V8_V14,)
_OLD_TRANSFORM = (FOUNDATION_V7, OPENCFD_SERIES)

_PATCH_TYPES = (
    ChoiceItem("patch", "A plain boundary with no special treatment.", BOTH),
    ChoiceItem("wall", "A wall: wall functions and wall distance treat it as "
               "one.", BOTH),
    ChoiceItem("empty", "The front and back of a 2-D or 1-D case.", BOTH),
    ChoiceItem("symmetryPlane", "A flat plane of symmetry.", BOTH),
    ChoiceItem("symmetry", "Symmetry on a boundary that need not be flat.",
               BOTH),
    ChoiceItem("wedge", "The front or back of an axisymmetric wedge case.",
               BOTH),
    ChoiceItem("cyclic", "Coupled face for face to neighbourPatch: what leaves "
               "through one side enters through the other.", BOTH),
    ChoiceItem("cyclicAMI", "Coupled to neighbourPatch where the two sides' "
               "faces do not match one to one.", (FOUNDATION_V7_V10,
                                                    OPENCFD_SERIES),
               deprecated_since="Foundation v11",
               note="Foundation replaced it with nonConformalCyclic, which "
                    "createNonConformalCouples makes, not this dictionary."),
    ChoiceItem("cyclicACMI", "Like cyclicAMI, for sides that overlap only in "
               "part; the rest of each face goes to nonOverlapPatch.",
               (FOUNDATION_V7_V9, OPENCFD_SERIES),
               deprecated_since="Foundation v10"),
    # regionCoupledPolyPatch.C / regionCoupledWallPolyPatch.C, meshTools,
    # removed with the subtree in Foundation 10.
    ChoiceItem("regionCoupled", "Coupled to neighbourPatch in the region "
               "neighbourRegion.", (FOUNDATION_V7_V9,),
               deprecated_since="Foundation v10"),
    ChoiceItem("regionCoupledWall", "regionCoupled, also treated as a wall.",
               (FOUNDATION_V7_V9,), deprecated_since="Foundation v10"),
)

_TRANSFORM_WORDS = (
    ChoiceItem("unknown", "Let OpenFOAM work out how the two sides line up.",
               _OLD_TRANSFORM),
    ChoiceItem("rotational", "One side is the other turned about an axis: "
               "rotationAxis, rotationCentre.", _OLD_TRANSFORM),
    ChoiceItem("translational", "One side is the other moved by "
               "separationVector.", _OLD_TRANSFORM),
    ChoiceItem("coincidentFullMatch", "The two sides lie on top of each "
               "other.", _OLD_TRANSFORM),
    ChoiceItem("noOrdering", "Match the faces without reordering them.",
               _OLD_TRANSFORM),
)

_TRANSFORM_TYPES = (
    ChoiceItem("unspecified", "Let OpenFOAM work out how the two sides line "
               "up.", _TRANSFORM_V8),
    ChoiceItem("none", "The two sides lie on top of each other.",
               _TRANSFORM_V8),
    ChoiceItem("rotational", "One side is the other turned about rotationAxis "
               "through rotationCentre, by rotationAngle.", _TRANSFORM_V8),
    ChoiceItem("translational", "One side is the other moved by separation.",
               _TRANSFORM_V8),
)

_KEYS: dict[str, KeySchema] = {
    "type": KeySchema(
        key="type", label="Patch type",
        description="What kind of boundary the patch is. Its fields get "
                    "constraint conditions to match (empty, symmetryPlane, "
                    "cyclic, …); a plain patch or wall takes whatever 0/ says.",
        supported_in=BOTH, choices=_PATCH_TYPES, required=True,
    ),
    "inGroups": KeySchema(
        key="inGroups", label="Groups",
        description="Patch groups this patch belongs to, as a list of names. A "
                    "boundary condition written for a group in 0/ applies to "
                    "every patch in it.",
        supported_in=BOTH,
    ),
    "neighbourPatch": KeySchema(
        key="neighbourPatch", label="Neighbour patch",
        description="The patch on the other side, for a coupled type (cyclic, "
                    "cyclicAMI, …). Each side names the other.",
        supported_in=BOTH,
    ),
    "matchTolerance": KeySchema(
        key="matchTolerance", label="Match tolerance",
        description="How far apart, relative to the face size, two faces of a "
                    "coupled pair may be and still count as matching.",
        supported_in=BOTH, default="0.0001",
    ),
    "transform": KeySchema(
        key="transform", label="Transform",
        description="How the two sides of a coupled patch line up.",
        supported_in=_OLD_TRANSFORM, choices=_TRANSFORM_WORDS,
        note="Foundation 8 on reads transformType, and falls back to this "
             "key only with the newer words (unspecified, none, rotational, "
             "translational).",
    ),
    "transformType": KeySchema(
        key="transformType", label="Transform type",
        description="How the two sides of a coupled patch line up.",
        supported_in=_TRANSFORM_V8, choices=_TRANSFORM_TYPES,
        default="unspecified", renamed_from=("transform",),
    ),
    "rotationAxis": KeySchema(
        key="rotationAxis", label="Rotation axis",
        description="For a rotational transform: the axis one side is turned "
                    "about to give the other.",
        supported_in=BOTH,
    ),
    "rotationCentre": KeySchema(
        key="rotationCentre", label="Rotation centre",
        description="For a rotational transform: a point on the rotation axis.",
        supported_in=BOTH,
    ),
    "rotationAngle": KeySchema(
        key="rotationAngle", label="Rotation angle",
        description="For a rotational transform: the angle between the two "
                    "sides, in degrees. Worked out from the geometry when left "
                    "out.",
        supported_in=BOTH,
        note="In OpenCFD and Foundation 7 only cyclicAMI reads it.",
    ),
    "separation": KeySchema(
        key="separation", label="Separation",
        description="For a translational transform: the vector from one side "
                    "to the other.",
        supported_in=_TRANSFORM_V8, renamed_from=("separationVector",),
    ),
    "separationVector": KeySchema(
        key="separationVector", label="Separation vector",
        description="For a translational transform: the vector from one side "
                    "to the other.",
        supported_in=_OLD_TRANSFORM,
        note="Foundation 8 on reads separation, and this key when that is "
             "absent.",
    ),
    "nonOverlapPatch": KeySchema(
        key="nonOverlapPatch", label="Non-overlap patch",
        description="cyclicACMI: the patch that takes the part of each face "
                    "the other side does not cover.",
        supported_in=(FOUNDATION_V7_V9, OPENCFD_SERIES),
        deprecated_since="Foundation v10",
    ),
    # ── cyclicAMI (OpenCFD; Foundation until 10) ──
    "AMIMethod": KeySchema(
        key="AMIMethod", label="AMI method",
        description="cyclicAMI: how the overlap between the two sides' faces "
                    "is worked out — faceAreaWeightAMI (the default), "
                    "partialFaceAreaWeightAMI, nearestFaceAMI, ….",
        # cyclicAMIPolyPatch.C: getOrDefault<word>("AMIMethod", …) (v2606
        # :749). Foundation's AMIMethod is only the class's TypeName; its
        # cyclicAMI reads `method` (F7 :540, F10 :287).
        supported_in=(OPENCFD_SERIES,),
        note="Foundation (7-10) spells it method.",
    ),
    "lowWeightCorrection": KeySchema(
        key="lowWeightCorrection", label="Low weight correction",
        description="cyclicAMI: faces whose overlap with the other side is "
                    "less than this fraction of their area take their own "
                    "cell's value instead.",
        supported_in=(FOUNDATION_V7_V10, OPENCFD_SERIES),
        deprecated_since="Foundation v11",
    ),
    "maxDistance2": KeySchema(
        key="maxDistance2", label="Maximum distance squared",
        description="cyclicAMI: the largest squared distance at which a face "
                    "on one side is matched to the other.",
        supported_in=(OPENCFD_SERIES,),
    ),
    "minCosAngle": KeySchema(
        key="minCosAngle", label="Minimum cosine of angle",
        description="cyclicAMI: faces on the two sides whose normals differ "
                    "by more than this (as a cosine) are not matched.",
        supported_in=(OPENCFD_V2206_V2606,),
    ),
    # ── mapped patches ──
    "sampleMode": KeySchema(
        key="sampleMode", label="Sample mode",
        description="Mapped patch: what each face takes its value from — "
                    "nearestCell, nearestPatchFace, nearestPatchFaceAMI, ….",
        supported_in=(FOUNDATION_V7_V10, OPENCFD_SERIES),
        deprecated_since="Foundation v11",
        note="Foundation 11 on reads method, and this key when method is "
             "absent, but then only with method's words (nearest, matching, "
             "intersection, inverseDistance): an old mode such as "
             "nearestCell stops with an error.",
    ),
    # Two uses of one word, both Foundation. cyclicAMIPolyPatch.C reads the
    # AMI method from it in 7-10 (F7 :540, F10 :287; OpenCFD spells that
    # AMIMethod). From 11, mappedPatchBase.C (F11 :390, F14 :457) reads
    # lookupBackwardsCompatible<word>({"method", "sampleMode"}) and hands it
    # to patchToPatch::New, whose table holds the last four words.
    "method": KeySchema(
        key="method", label="Method",
        description="How faces on the two sides of a coupled patch are "
                    "connected: for cyclicAMI (Foundation 7-10) the AMI "
                    "method, for a mapped patch (Foundation 11 on) the "
                    "mapping method. A mapped patch without it is taken to "
                    "match face for face and is connected by a tree search.",
        supported_in=(FOUNDATION_SERIES,), renamed_from=("sampleMode",),
        choices=tuple(
            ChoiceItem(w, d, (FOUNDATION_V7_V10,)) for w, d in (
                ("faceAreaWeightAMI", "cyclicAMI: weighted by overlap area "
                                      "(the default)."),
                ("partialFaceAreaWeightAMI", "cyclicAMI: as "
                 "faceAreaWeightAMI, for sides that only partly overlap."),
                ("sweptFaceAreaWeightAMI", "cyclicAMI: overlap of faces "
                 "swept onto the other side, for curved patches."),
                ("directAMI", "cyclicAMI: faces matched one for one."),
                ("mapNearestAMI", "cyclicAMI: each face takes the nearest "
                                  "face on the other side."),
            )
        ) + tuple(
            ChoiceItem(w, d, (FOUNDATION_V11_V14,)) for w, d in (
                ("matching", "Mapped patch: the two sides' faces match one "
                             "for one."),
                ("nearest", "Mapped patch: each face takes the nearest face "
                            "on the other side."),
                ("intersection", "Mapped patch: faces weighted by how much "
                                 "they overlap, for patches meshed "
                                 "differently."),
                ("inverseDistance", "Mapped patch: faces weighted by inverse "
                                    "distance to nearby faces on the other "
                                    "side."),
            )
        ),
    ),
    "sampleRegion": KeySchema(
        key="sampleRegion", label="Sample region",
        description="Mapped patch: the region the values come from; empty for "
                    "this one.",
        supported_in=BOTH,
        note="Foundation 11 on reads neighbourRegion, and this name when that "
             "is absent.",
    ),
    "samplePatch": KeySchema(
        key="samplePatch", label="Sample patch",
        description="Mapped patch: the patch the values come from.",
        supported_in=BOTH,
        note="Foundation 11 on reads neighbourPatch, and this name when that "
             "is absent.",
    ),
    # regionCoupledBase.C:151 lookup("neighbourRegion") in Foundation 7-9;
    # mappedPatchBase's new name for sampleRegion from 11. Foundation 10 has
    # neither.
    "neighbourRegion": KeySchema(
        key="neighbourRegion", label="Neighbour region",
        description="The region on the other side, for a patch coupling two "
                    "regions: a regionCoupled patch (Foundation 7-9) or a "
                    "mapped one (Foundation 11 on).",
        supported_in=(FOUNDATION_V7_V9, FOUNDATION_V11_V14),
        renamed_from=("sampleRegion",),
    ),
}


def patch_keys_under(prefix: str) -> dict[str, KeySchema]:
    """The patch dictionary's keys as ``<prefix>.<key>`` entries."""
    return {f"{prefix}.{k}": schema for k, schema in _KEYS.items()}


def patch_field_keys(supported_in: tuple[str, ...]) -> dict[str, KeySchema]:
    """``patchFields { p { type …; value …; } }``: the field and its condition.

    A key inside one field's dictionary has the field's name as its parent and
    ``patchFields`` as its grandparent, which is how these entries reach it.
    Only the words any condition takes are described; the rest belong
    to the condition named by ``type``.
    """
    return {
        "patchFields.*": KeySchema(
            key="*", label="Field",
            description="The boundary condition this field gets on the patch, "
                        "written as it would be in 0/.",
            supported_in=supported_in,
        ),
        "patchFields.type": KeySchema(
            key="type", label="Boundary condition",
            description="The boundary condition's type, as in the field's "
                        "boundaryField in 0/: zeroGradient, fixedValue, "
                        "porousBafflePressure, …",
            supported_in=supported_in,
        ),
        "patchFields.patchType": KeySchema(
            key="patchType", label="Patch type",
            description="The patch type this condition is written for, when "
                        "it differs from the condition's own: fan or "
                        "porousBafflePressure on a cyclic patch take patchType "
                        "cyclic.",
            supported_in=supported_in,
        ),
        "patchFields.value": KeySchema(
            key="value", label="Value",
            description="The value on the patch, as in 0/: uniform 0, or a "
                        "macro such as $internalField.",
            supported_in=supported_in,
        ),
    }
