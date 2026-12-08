# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Schema for `system/createBafflesDict`.

``createBaffles`` turns internal faces into pairs of boundary faces -- a thin
wall, or a cyclic pair that a jump condition sits on. ``baffles`` holds one
dictionary per selection, named by the user: how its faces are chosen
(``type``, a faceZone or a searchable surface) and the two patches its faces
go into. Read from ``createBaffles.C`` and ``faceSelection/`` in each complete
tree.

The two patches have been spelled three ways:

- ``patches { master { … } slave { … } }`` -- every release of both forks.
  OpenCFD and Foundation 7-9 take any entry names there; Foundation 10 on
  reads ``owner`` and ``neighbour``, still accepting ``master`` and ``slave``.
- ``owner { … } neighbour { … }`` directly in the selection, without
  ``patches`` -- Foundation 10 on.
- ``patchPairs { type …; }`` -- one dictionary for both sides, named
  ``<selection>_master`` and ``<selection>_slave``; OpenCFD and Foundation 7-9.

Each patch dictionary takes a patch's own keys (`schemas/_patch_dict.py`) plus
its ``name`` and the ``patchFields`` to give it.
"""
from __future__ import annotations

from schemas._base import (
    BOTH,
    FOUNDATION_SERIES,
    FOUNDATION_V7_V9,
    FOUNDATION_V7_V12,
    FOUNDATION_V10_V14,
    FOUNDATION_V13_V14,
    OPENCFD_SERIES,
    ChoiceItem,
    KeySchema,
)
from schemas._patch_dict import patch_field_keys, patch_keys_under

TARGET_FILE = "createBafflesDict"

_V10 = (FOUNDATION_V10_V14,)
_PAIRS = (FOUNDATION_V7_V9, OPENCFD_SERIES)

_SELECTION_TYPES = (
    ChoiceItem("faceZone", "The faces of a faceZone, named in zoneName.", BOTH),
    ChoiceItem("searchableSurface", "The faces a surface cuts: surface names "
               "its type, and its parameters go beside it.",
               (FOUNDATION_V7_V12, OPENCFD_SERIES),
               deprecated_since="Foundation v13",
               note="Foundation 13 renamed it surface, and does not accept "
                    "this name."),
    ChoiceItem("surface", "The faces a surface cuts: surface names its type, "
               "and its parameters go beside it.", (FOUNDATION_V13_V14,)),
)

_PATCH_NAME = (
    "Name of the patch these faces go into. An existing patch of this name "
    "is reused."
)


def _side(key: str, label: str, description: str, **kw: object) -> KeySchema:
    return KeySchema(key=key, label=label, description=description,
                     **kw)  # type: ignore[arg-type]


def _patch_entries(prefix: str, supported_in: tuple[str, ...]) -> dict[str, KeySchema]:
    """A patch dictionary's keys under *prefix*: its own, plus name and patchFields."""
    return {
        f"{prefix}.name": _side("name", "Patch name", _PATCH_NAME,
                                supported_in=supported_in, required=True),
        f"{prefix}.patchFields": _side(
            "patchFields", "Patch fields",
            "Boundary conditions to give the patch, one dictionary per field: "
            "p { type fan; patchType cyclic; … }.",
            supported_in=supported_in,
        ),
        **patch_keys_under(prefix),
    }


_SIDES: dict[str, KeySchema] = {}
for _name, _what, _span in (
    ("owner", "the side the faces' normals point away from", _V10),
    ("neighbour", "the side the faces' normals point into", _V10),
    ("master", "one side (Foundation 10 on: the owner side)", BOTH),
    ("slave", "the other side (Foundation 10 on: the neighbour side)", BOTH),
):
    _SIDES.update(_patch_entries(_name, _span))
    _SIDES[f"patches.{_name}"] = _side(
        _name, f"{_name.capitalize()} patch",
        f"The patch for {_what} of the baffle.",
        supported_in=_span,
        note=("Foundation 10 on reads owner and neighbour, and these names "
              "when those are absent; OpenCFD and Foundation 7-9 take any "
              "entry name." if _span == BOTH else ""),
    )

SCHEMAS: dict[str, KeySchema] = {
    "internalFacesOnly": KeySchema(
        key="internalFacesOnly", label="Internal faces only",
        description="Whether to leave out faces of the selection that are "
                    "already on the boundary. Usually true; false also moves "
                    "boundary faces into the new patches.",
        supported_in=BOTH, required=True,
    ),
    "fields": KeySchema(
        key="fields", label="Update fields",
        description="Whether to add the new patches to the fields in the time "
                    "directory as well as to the mesh.",
        supported_in=(FOUNDATION_SERIES,), default="false",
        note="OpenCFD updates the fields unless createBaffles is run with "
             "-noFields.",
    ),
    "baffles": KeySchema(
        key="baffles", label="Baffles",
        description="The selections to make baffles from, each a dictionary "
                    "you name: how its faces are chosen and the two patches "
                    "they go into.",
        supported_in=BOTH, required=True,
    ),
    "baffles.*": KeySchema(
        key="*", label="Selection",
        description="One set of baffles: how the faces are chosen (type) and "
                    "the patches they go into. The name is yours.",
        supported_in=BOTH,
    ),
    "baffles.type": KeySchema(
        key="type", label="Selection type",
        description="How the faces are chosen.",
        supported_in=BOTH, choices=_SELECTION_TYPES, required=True,
    ),
    "baffles.zoneName": KeySchema(
        key="zoneName", label="Face zone",
        description="faceZone selection: the faceZone whose faces become "
                    "baffles, made beforehand by topoSet or createZones.",
        supported_in=BOTH,
    ),
    "baffles.flip": KeySchema(
        key="flip", label="Flip",
        description="Whether to swap which side of the faces counts as the "
                    "owner, so the two patches swap places.",
        supported_in=BOTH, default="false",
    ),
    "baffles.surface": KeySchema(
        key="surface", label="Surface type",
        description="Surface selection: the searchable surface type — "
                    "searchablePlate, searchableCylinder, searchableBox, "
                    "triSurfaceMesh, … Its parameters go beside it.",
        note="Foundation 13 shortened the names (plate, cylinder, box, "
             "triSurface, …) and still accepts the long ones.",
        supported_in=BOTH,
    ),
    "baffles.name": KeySchema(
        key="name", label="Surface name",
        description="Surface selection: the surface's name; for a "
                    "triSurfaceMesh, its file in constant/triSurface (or "
                    "constant/geometry).",
        supported_in=BOTH,
    ),
    "baffles.point1": KeySchema(
        key="point1", label="Point 1",
        description="Cylinder: the centre of one end.",
        supported_in=BOTH,
    ),
    "baffles.point2": KeySchema(
        key="point2", label="Point 2",
        description="Cylinder: the centre of the other end.",
        supported_in=BOTH,
    ),
    "baffles.radius": KeySchema(
        key="radius", label="Radius",
        description="Cylinder, sphere or disk: the radius.",
        supported_in=BOTH,
    ),
    "baffles.origin": KeySchema(
        key="origin", label="Origin",
        description="Plate: one corner of the plate. Disk: its centre.",
        supported_in=BOTH,
    ),
    "baffles.span": KeySchema(
        key="span", label="Span",
        description="Plate: its size along each axis, one of them zero (the "
                    "plate's normal).",
        supported_in=BOTH,
    ),
    "baffles.min": KeySchema(
        key="min", label="Minimum corner",
        description="Box: the corner with the smallest coordinates.",
        supported_in=BOTH,
    ),
    "baffles.max": KeySchema(
        key="max", label="Maximum corner",
        description="Box: the corner with the largest coordinates.",
        supported_in=BOTH,
    ),
    "baffles.centre": KeySchema(
        key="centre", label="Centre",
        description="Sphere: the centre.",
        supported_in=BOTH,
    ),
    "baffles.patches": KeySchema(
        key="patches", label="Patches",
        description="The two patches the faces go into, one dictionary each: "
                    "master and slave, or (Foundation 10 on) owner and "
                    "neighbour.",
        supported_in=BOTH,
        note="Foundation 10 on also takes owner and neighbour directly in the "
             "selection, without this dictionary.",
    ),
    "baffles.owner": _side(
        "owner", "Owner patch",
        "The patch for the side the faces' normals point away from.",
        supported_in=_V10,
    ),
    "baffles.neighbour": _side(
        "neighbour", "Neighbour patch",
        "The patch for the side the faces' normals point into.",
        supported_in=_V10,
    ),
    "baffles.master": _side(
        "master", "Master patch",
        "The patch for the owner side of the baffle.",
        supported_in=_V10, status="renamed", use_instead="owner",
    ),
    "baffles.slave": _side(
        "slave", "Slave patch",
        "The patch for the neighbour side of the baffle.",
        supported_in=_V10, status="renamed", use_instead="neighbour",
    ),
    "baffles.patchPairs": _side(
        "patchPairs", "Patch pair",
        "One patch dictionary for both sides: the patches are named "
        "<selection>_master and <selection>_slave and coupled to each other.",
        supported_in=_PAIRS, deprecated_since="Foundation v10",
    ),
    "patches.*": _side(
        "*", "Patch",
        "One of the two patches the faces go into.",
        supported_in=_PAIRS,
    ),
    **_SIDES,
    **_patch_entries("patches", BOTH),
    **patch_keys_under("patchPairs"),
    "patchPairs.patchFields": _side(
        "patchFields", "Patch fields",
        "Boundary conditions to give both patches, one dictionary per field.",
        supported_in=_PAIRS,
    ),
    "patchPairs.sameGroup": _side(
        "sameGroup", "Same group",
        "Whether both patches go into one group named after the selection. "
        "false gives each side a group of its own, as a thermal baffle "
        "between two regions needs.",
        supported_in=_PAIRS, default="true",
    ),
    **patch_field_keys(BOTH),
}
