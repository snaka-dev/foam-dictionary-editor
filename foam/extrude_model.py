# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Which extrude model an ``extrudeMeshDict`` selects, and where a release
reads its settings -- Qt-free, and shared by Check Case and the 3-D view.

The answer depends on the release, and the differences are what make an old
dictionary fail on a new one (read from ``extrudeModel.C``/``extrudeModelNew.C``
and every model's constructor in each complete tree):

- OpenCFD and Foundation 7-12 take the model from the ``extrudeModel`` word
  and its settings from ``<class>Coeffs`` -- or the top level when that is
  absent -- where ``<class>`` is the C++ class the settings belong to:
  ``plane`` reads ``linearNormalCoeffs``, ``wedge`` and ``cyclicSector`` read
  ``sectorCoeffs``. ``nLayers``/``expansionRatio`` are top-level, default 1.
- Foundation 13 also takes ``extrudeModel { type …; … }``; the settings then
  sit in that dictionary, and the coefficients in ``<model>Coeffs`` under the
  *selected* name (``planeCoeffs``, ``wedgeCoeffs``) or beside them.
- Foundation 14 reads everything from the model's dictionary --
  ``extrudeModel { … }``, else ``<model> { … }``, else ``<model>Coeffs``,
  else the top level -- and requires ``nLayers`` and ``expansionRatio``
  there, except for the single-layer ``plane`` and ``wedge``.

The fork and version are passed in as plain values, so this module needs
nothing from ``services/``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from foam.nodes import FoamNode

FORK_OPENCFD = "opencfd"
FORK_FOUNDATION = "foundation"

# Problem codes; the sentences live in ui/.
MODEL_UNKNOWN = "model_unknown"            # not a model of this release
MODEL_DICT_UNREAD = "model_dict_unread"    # extrudeModel { … } on a release that reads a word
KEY_MISSING = "key_missing"                # required, and nowhere in the file
KEY_MISPLACED = "key_misplaced"            # required, written where this release does not look
COEFFS_MISNAMED = "coeffs_misnamed"        # the settings under another release's dictionary name

_COMMON = (
    "linearNormal", "plane", "linearDirection", "sector", "wedge", "cyclicSector",
    "linearRadial", "sigmaRadial",
)
_SINGLE_LAYER = frozenset({"plane", "wedge"})
# The C++ class whose Coeffs dictionary OpenCFD and Foundation 7-12 read.
_SETTINGS_CLASS = {"plane": "linearNormal", "wedge": "sector", "cyclicSector": "sector"}
_SECTOR_KEYS = ("axis", "angle")
REQUIRED: dict[str, tuple[str, ...]] = {
    "linearNormal": ("thickness",),
    "plane": ("thickness",),
    "linearDirection": ("direction", "thickness"),
    "linearRadial": ("R",),
    "radial": ("R",),
    "sphericalRadial": ("R",),
    "cylindricalRadial": ("axisPt", "axis", "R"),
    "sigmaRadial": ("RTbyg", "pRef", "pStrat"),
    "sector": _SECTOR_KEYS,
    "wedge": _SECTOR_KEYS,
    "cyclicSector": _SECTOR_KEYS,
    "polyline": ("vertices", "edges"),
    "offsetSurface": ("baseSurface", "offsetSurface"),
    "path": ("path",),
}
_SECTORS = frozenset({"sector", "wedge", "cyclicSector"})
# One model under two names: Foundation 12 renamed radial to sphericalRadial
# (the same code); OpenCFD kept radial.
_RENAMED = {"radial": "sphericalRadial", "sphericalRadial": "radial"}


def models(fork: str, version: float) -> tuple[str, ...]:
    """The model names *fork*/*version* can construct."""
    if fork == FORK_OPENCFD:
        return (*_COMMON, "radial", "polyline", "offsetSurface")
    if version < 12:
        return (*_COMMON, "radial")
    extra = ("sphericalRadial", "cylindricalRadial")
    return (*_COMMON, *extra, "path") if version >= 13 else (*_COMMON, *extra)


@dataclass(frozen=True)
class Problem:
    code: str
    node: FoamNode | None          # the entry to open the editor at
    args: dict[str, str] = field(default_factory=dict, hash=False)


@dataclass
class ExtrudeModel:
    """The model as the release reads it.

    ``settings`` is the dictionary the model-specific keys are read from;
    ``model_dict`` the one ``nLayers``/``expansionRatio`` are read from. Both
    may be the root itself. ``problems`` is empty when the release will
    construct the model as written.
    """

    type: str
    model_dict: FoamNode
    settings: FoamNode
    n_layers: int = 1
    expansion_ratio: float = 1.0
    problems: list[Problem] = field(default_factory=list)

    def value(self, key: str) -> FoamNode | None:
        return _child(self.settings, key)


def _child(node: FoamNode, key: str) -> FoamNode | None:
    for c in node.children or []:
        if c.name == key:
            return c
    return None


def _subdict(node: FoamNode, key: str) -> FoamNode | None:
    c = _child(node, key)
    return c if c is not None and c.node_type == "dictionary" else None


def _word(node: FoamNode | None) -> str | None:
    if node is None or node.node_type == "dictionary":
        return None
    text = str(node.value if node.value is not None else "").strip().strip('"')
    return text if text and text.replace("_", "").isalnum() else None


def _number(node: FoamNode | None) -> float | None:
    if node is None:
        return None
    try:
        return float(str(node.value).strip())
    except (TypeError, ValueError):
        return None


def unreadable(root: FoamNode) -> bool:
    """Whether the file holds anything that could supply entries unseen.

    An ``#include``, a ``$dict;`` splice or a code block may define any key,
    so a key "missing" from such a file proves nothing.
    """
    stack = list(root.children or [])
    while stack:
        n = stack.pop()
        if n.node_type in ("directive_entry", "macro_entry", "unknown_raw_entry"):
            return True
        stack.extend(n.children or [])
    return False


def _where(root: FoamNode, node: FoamNode) -> str:
    return "" if node is root else node.name


def _find_elsewhere(root: FoamNode, key: str, not_in: FoamNode) -> FoamNode | None:
    """The first dictionary of *root* (itself or one level down) holding *key*."""
    for d in (root, *(c for c in root.children or [] if c.node_type == "dictionary")):
        if d is not not_in and _child(d, key) is not None:
            return d
    return None


def resolve(root: FoamNode, fork: str, version: float) -> ExtrudeModel | None:
    """The model *root* selects, as *fork*/*version* reads it.

    None when there is no model to speak of (no ``extrudeModel`` entry, or a
    name that is not a plain word).
    """
    entry = _child(root, "extrudeModel")
    if entry is None:
        return None
    problems: list[Problem] = []
    as_dict = entry.node_type == "dictionary"
    new_layout = fork == FORK_FOUNDATION and version >= 13
    if as_dict and not new_layout:
        mtype = _word(_child(entry, "type"))
        if mtype is None:
            return None
        coeffs = _SETTINGS_CLASS.get(mtype, mtype) + "Coeffs"
        problems.append(Problem(MODEL_DICT_UNREAD, entry, {"model": mtype, "coeffs": coeffs}))
        return ExtrudeModel(mtype, root, root, problems=problems)

    if as_dict:
        model_dict = entry
        mtype = _word(_child(entry, "type"))
        if mtype is None and version < 14:
            mtype = _word(_child(entry, "extrudeModel"))
    else:
        model_dict = root
        mtype = _word(entry)
    if mtype is None:
        return None
    available = models(fork, version)
    if mtype not in available:
        args = {"model": mtype, "models": " ".join(sorted(available))}
        if _RENAMED.get(mtype) in available:
            args["instead"] = _RENAMED[mtype]
        problems.append(Problem(MODEL_UNKNOWN, entry, args))
        return ExtrudeModel(mtype, model_dict, model_dict, problems=problems)

    single = mtype in _SINGLE_LAYER
    if fork == FORK_FOUNDATION and version >= 14:
        if not as_dict:
            model_dict = (
                _subdict(root, mtype) or _subdict(root, mtype + "Coeffs") or root
            )
        settings = model_dict
    elif new_layout:
        settings = _subdict(model_dict, mtype + "Coeffs") or model_dict
    else:
        cls = _SETTINGS_CLASS.get(mtype, mtype)
        settings = _subdict(root, cls + "Coeffs") or root

    required = list(REQUIRED.get(mtype, ()))
    if mtype in _SECTORS:
        # OpenCFD's name is point, still reading axisPt; Foundation reads axisPt.
        point_key = "axisPt"
        if fork == FORK_OPENCFD and _child(settings, "axisPt") is None:
            point_key = "point"
        required.insert(0, point_key)
    layered = fork == FORK_FOUNDATION and version >= 14 and not single
    if layered:
        required += ["nLayers", "expansionRatio"]
    # The settings written under another release's dictionary name -- F12's
    # sectorCoeffs for a wedge on F13, F13's wedgeCoeffs on F12 -- make one
    # problem: rename it. Only when nothing was found under the right name.
    want = (mtype if new_layout else _SETTINGS_CLASS.get(mtype, mtype)) + "Coeffs"
    misnamed: FoamNode | None = None
    if settings is model_dict:
        misnamed = next((
            c for c in model_dict.children or []
            if c.node_type == "dictionary" and c.name.endswith("Coeffs")
            and c.name != want
            and any(_child(c, k) is not None and _child(settings, k) is None for k in required)
        ), None)
    if misnamed is not None:
        problems.append(Problem(COEFFS_MISNAMED, misnamed, {
            "model": mtype, "have": misnamed.name, "want": want,
        }))
    for key in required:
        if _child(settings, key) is not None:
            continue
        if misnamed is not None and _child(misnamed, key) is not None:
            continue
        other = _find_elsewhere(root, key, settings)
        spelt = None
        if key == "axisPt":
            spelt = _child(settings, "point")
            if spelt is None and misnamed is not None:
                spelt = _child(misnamed, "point")
        if spelt is not None:
            # OpenCFD's name for it, which Foundation does not read.
            problems.append(Problem(KEY_MISSING, spelt, {
                "key": key, "model": mtype, "read_from": _where(root, settings),
                "written_as": "point",
            }))
        elif other is not None:
            problems.append(Problem(KEY_MISPLACED, _child(other, key), {
                "key": key, "model": mtype,
                "read_from": _where(root, settings), "found_in": _where(root, other),
            }))
        else:
            problems.append(Problem(KEY_MISSING, entry, {
                "key": key, "model": mtype, "read_from": _where(root, settings),
            }))

    n_layers, ratio = 1, 1.0
    if not single:
        n = _number(_child(model_dict if layered or new_layout else root, "nLayers"))
        r = _number(_child(model_dict if layered or new_layout else root, "expansionRatio"))
        if n is not None and n >= 1 and n == int(n):
            n_layers = int(n)
        if r is not None and r > 0 and math.isfinite(r):
            ratio = r
    return ExtrudeModel(mtype, model_dict, settings, n_layers, ratio, problems)
