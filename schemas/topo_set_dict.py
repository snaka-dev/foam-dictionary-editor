# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Schema for `system/topoSetDict`.

One key, ``actions``, holding a list of anonymous dictionaries that ``topoSet``
runs in order. Each action names a set (``name``, ``type``), what to do to it
(``action``) and, for the actions that select something, a ``source`` whose
parameters sit either beside it or in a ``sourceInfo`` sub-dictionary -- both
forks read them through ``optionalSubDict("sourceInfo")``.

The parser gives an action an empty name, so a key in an action is looked up as
``actions.<key>`` (its grandparent) and a key in ``sourceInfo`` as
``sourceInfo.<key>``. The sources and their parameters live in
`schemas/_topo_set_sources.py`, shared with setFieldsDict.

Foundation 13 deprecated ``topoSet`` in favour of ``createZones`` but did not
remove it: Foundation 14 still builds it from
``applications/utilities/deprecated/topoSet`` and runs the actions after a
deprecation message. The shared source table closes its Foundation spans at 13
for setFieldsDict's sake, so every entry here passes through
`through_v14` on the way out.
"""
from __future__ import annotations

from schemas._base import ChoiceItem, KeySchema
from schemas._topo_set_sources import (
    _OPENCFD,
    TOPO_SET,
    TOPO_SET_REMOVED,
    params_under,
    source_choices,
    through_v14,
)

TARGET_FILE = "topoSetDict"


def _k(key: str, label: str, description: str, **kw: object) -> KeySchema:
    kw.setdefault("supported_in", TOPO_SET)
    kw.setdefault("deprecated_since", TOPO_SET_REMOVED)
    return KeySchema(key=key, label=label, description=description,
                     **kw)  # type: ignore[arg-type]


_SET_TYPES = (
    ChoiceItem("cellSet", "A set of cells.", TOPO_SET),
    ChoiceItem("faceSet", "A set of faces.", TOPO_SET),
    ChoiceItem("pointSet", "A set of points.", TOPO_SET),
    ChoiceItem("cellZoneSet", "A cellZone, written into the mesh.", TOPO_SET),
    ChoiceItem("faceZoneSet",
               "A faceZone, written into the mesh, with an orientation per "
               "face.", TOPO_SET),
    ChoiceItem("pointZoneSet", "A pointZone, written into the mesh.", TOPO_SET),
)

_ACTIONS = (
    ChoiceItem("new", "Create the set from the source, replacing any set of "
               "that name.", TOPO_SET),
    ChoiceItem("add", "Add what the source selects to the existing set.",
               TOPO_SET),
    ChoiceItem("subtract", "Remove what the source selects from the set.",
               _OPENCFD),
    ChoiceItem("delete", "Remove what the source selects from the set.",
               TOPO_SET,
               note="OpenCFD's old name for subtract, still accepted."),
    ChoiceItem("subset", "Keep only the part of the set the source also "
               "selects.", TOPO_SET),
    ChoiceItem("invert", "Replace the set by everything not in it; no source.",
               TOPO_SET),
    ChoiceItem("clear", "Empty the set; no source.", TOPO_SET),
    ChoiceItem("remove", "Delete the set itself; no source.", TOPO_SET),
    ChoiceItem("list", "Print the set's contents; no source.", TOPO_SET),
    ChoiceItem("ignore", "Skip this action.", _OPENCFD),
)

SCHEMAS: dict[str, KeySchema] = {
    "actions": _k(
        "actions", "Actions",
        "The list of operations topoSet runs, in order. Each is a dictionary "
        "naming a set, what to do to it and, usually, a source that selects "
        "cells, faces or points.",
        required=True,
    ),
    "actions.name": _k(
        "name", "Set name",
        "Name of the set or zone this action works on. Later actions, and "
        "other dictionaries (fvModels, createBafflesDict, …), refer to it by "
        "this name.",
        required=True,
    ),
    "actions.type": _k(
        "type", "Set type",
        "What kind of set this is. A *Set is written to constant/polyMesh/sets; "
        "a *ZoneSet becomes a zone in the mesh itself.",
        choices=_SET_TYPES, required=True,
    ),
    "actions.action": _k(
        "action", "Action",
        "What to do to the set.",
        choices=_ACTIONS, required=True,
    ),
    "actions.source": _k(
        "source", "Source",
        "How the cells, faces or points are selected. Its parameters go beside "
        "it in the action, or in a sourceInfo sub-dictionary. Needed by new, "
        "add, subtract/delete and subset; the other actions take none. A "
        "*ToCell source fills a cellSet, *ToFace a faceSet, *ToPoint a "
        "pointSet; a zone set takes a *Zone source (setToCellZone, …) or one "
        "of its element type (a cellZoneSet from boxToCell).",
        choices=source_choices(),
    ),
    "actions.sourceInfo": _k(
        "sourceInfo", "Source parameters",
        "The source's parameters, in a sub-dictionary. The older layout; "
        "writing them directly beside source works the same in both forks.",
    ),
    **params_under("actions"),
    **params_under("sourceInfo", with_name=True),
}
SCHEMAS = {k: through_v14(v) for k, v in SCHEMAS.items()}  # type: ignore[misc]
