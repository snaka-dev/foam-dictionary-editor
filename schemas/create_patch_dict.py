# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Schema for `system/createPatchDict`.

``createPatch`` adds patches to the mesh, or merges existing ones into a new
one. ``patches`` lists what to make: each entry names the new patch, gives its
boundary-file dictionary (``patchInfo``) and says where its faces come from
(``constructFrom``). Read from ``createPatch.C`` in each complete tree.

``patches`` takes two spellings. The list ``patches ( { name …; … } );`` is
read by every release of both forks; the parser makes its entries anonymous
dictionaries, so a key in one is looked up as ``patches.<key>``. Foundation 13
and 14 also take a dictionary of named entries, ``patches { inlet { … } }``,
whose entry name is the patch name; its keys reach the same table through
their grandparent.

``patchInfo``'s keys are a patch's own (`schemas/_patch_dict.py`); Foundation's
``zone`` takes a zone generator (`schemas/_zone_generators.py`).
"""
from __future__ import annotations

from schemas._base import (
    BOTH,
    FOUNDATION_SERIES,
    FOUNDATION_V7_V11,
    FOUNDATION_V13_V14,
    OPENCFD_SERIES,
    OPENCFD_V2206_V2606,
    ChoiceItem,
    KeySchema,
)
from schemas._patch_dict import patch_field_keys, patch_keys_under
from schemas._zone_generators import generator_choices, geometry_under

TARGET_FILE = "createPatchDict"

_ZONE = (FOUNDATION_V13_V14,)

_CONSTRUCT_FROM = (
    ChoiceItem("patches", "Merge existing patches, listed in patches, into the "
               "new one.", BOTH),
    ChoiceItem("set", "Take the boundary faces of a faceSet, named in set.",
               BOTH),
    ChoiceItem("zone", "Take the faces a zone selects: zone names a faceZone "
               "or holds a zone generator.", _ZONE),
    ChoiceItem("autoPatch", "Make the coupling patches between regions "
               "automatically, for a multi-region case.",
               (OPENCFD_V2206_V2606,)),
)

SCHEMAS: dict[str, KeySchema] = {
    "pointSync": KeySchema(
        key="pointSync", label="Synchronise points",
        description="Whether to move the points of coupled patches so that the "
                    "two sides match exactly, after the patches are made. Only "
                    "needed when they almost match.",
        supported_in=(FOUNDATION_V7_V11, OPENCFD_SERIES),
        deprecated_since="Foundation v12",
        note="OpenCFD requires it; Foundation 7-11 take false when it is left "
             "out.",
    ),
    "writeCyclicMatch": KeySchema(
        key="writeCyclicMatch", label="Write cyclic match",
        description="Whether to write the faces of each cyclic patch pair as "
                    ".obj files, to check how they line up.",
        supported_in=(FOUNDATION_SERIES,), default="false",
    ),
    "matchTolerance": KeySchema(
        key="matchTolerance", label="Match tolerance",
        description="createPatch reads no matchTolerance here. To loosen the "
                    "matching of a coupled patch, put it in that patch's "
                    "patchInfo.",
        status="ineffective",
    ),
    "patches": KeySchema(
        key="patches", label="Patches",
        description="The patches to make, each a dictionary with the new "
                    "patch's name, its patchInfo and where its faces come from "
                    "(constructFrom). A face can be in only one patch, so faces "
                    "taken for a new patch leave the one they were in, and a "
                    "patch left with none is removed.",
        supported_in=BOTH, required=True,
        note="Foundation 13 and 14 also take a dictionary of named entries, "
             "patches { inlet { … } }, the entry name being the patch name.",
    ),
    "patches.*": KeySchema(
        key="*", label="Patch",
        description="One new patch, named by this entry: its patchInfo and "
                    "where its faces come from.",
        supported_in=_ZONE,
    ),
    "patches.name": KeySchema(
        key="name", label="Patch name",
        description="Name of the patch to make. An existing patch of this name "
                    "is replaced.",
        supported_in=BOTH,
        note="Required in the list form; in Foundation 13-14's dictionary "
             "form the entry name is used instead.",
    ),
    "patches.patchInfo": KeySchema(
        key="patchInfo", label="Patch dictionary",
        description="The new patch's entry for constant/polyMesh/boundary: its "
                    "type and, for a coupled patch, its neighbour and how the "
                    "two sides line up.",
        supported_in=BOTH, required=True,
    ),
    "patches.constructFrom": KeySchema(
        key="constructFrom", label="Construct from",
        description="Where the new patch's faces come from.",
        supported_in=BOTH, choices=_CONSTRUCT_FROM, required=True,
    ),
    "patches.patches": KeySchema(
        key="patches", label="Source patches",
        description="constructFrom patches: the existing patches whose faces "
                    "go into the new one, as a list of names. Regular "
                    "expressions in quotes are allowed (\"side.*\").",
        supported_in=BOTH,
    ),
    "patches.set": KeySchema(
        key="set", label="Face set",
        description="constructFrom set: the faceSet whose boundary faces go "
                    "into the new patch, from constant/polyMesh/sets.",
        supported_in=BOTH,
    ),
    "patches.zone": KeySchema(
        key="zone", label="Zone",
        description="constructFrom zone: the name of a faceZone, or a "
                    "dictionary with a zone generator (type) selecting the "
                    "faces.",
        supported_in=_ZONE,
    ),
    **patch_keys_under("patchInfo"),
    "patchInfo.patchFields": KeySchema(
        key="patchFields", label="Patch fields",
        description="Boundary conditions to give the new patch, one dictionary "
                    "per field: p { type zeroGradient; }. Without it the "
                    "fields get the patch type's default condition.",
        supported_in=(OPENCFD_V2206_V2606,),
    ),
    **patch_field_keys((OPENCFD_V2206_V2606,)),
    "zone.type": KeySchema(
        key="type", label="Zone generator",
        description="How the faces are selected.",
        supported_in=_ZONE, choices=generator_choices("face"),
    ),
    "zone.zoneType": KeySchema(
        key="zoneType", label="Zone type",
        description="What the generator selects; face here.",
        supported_in=_ZONE,
    ),
    **geometry_under("zone"),
}
