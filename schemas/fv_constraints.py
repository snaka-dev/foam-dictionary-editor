# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Schema for `system/fvConstraints` (Foundation 9 on).

Foundation 9 split OpenCFD's ``fvOptions`` into ``fvModels`` (sources) and
``fvConstraints`` (limits and fixed values applied after each equation is
solved); OpenCFD has no fvConstraints file, so every span here is Foundation's.

The file is a list of constraints, each a top-level dictionary named by the
user (``limitp { type limitPressure; … }``), so the constraint itself answers
from the top-level wildcard and its keys from the plain table. A constraint's
parameters may also sit in a ``<type>Coeffs`` sub-dictionary
(``optionalSubDict``); keys there reach the plain table the same way.

Read from ``src/fvConstraints`` and the cell selection behind it --
``fvCellSet`` (9-10), ``polyCellSet`` (11-12) and ``generatedCellZone``
(13-14) -- in each complete tree. Foundation 13 replaced the selection keys:
a ``cellZone`` holding a zone's name, ``all``, or a zone generator.
"""
from __future__ import annotations

from schemas._base import (
    FOUNDATION_V9,
    FOUNDATION_V9_V12,
    FOUNDATION_V9_V14,
    FOUNDATION_V10_V14,
    FOUNDATION_V11_V14,
    FOUNDATION_V12_V14,
    FOUNDATION_V13_V14,
    ChoiceItem,
    KeySchema,
)
from schemas._zone_generators import generator_choices, geometry_under

TARGET_FILE = "fvConstraints"

_ALL = (FOUNDATION_V9_V14,)
_V10 = (FOUNDATION_V10_V14,)
_V11 = (FOUNDATION_V11_V14,)
_V12 = (FOUNDATION_V12_V14,)
_V13 = (FOUNDATION_V13_V14,)


def _k(key: str, label: str, description: str, **kw: object) -> KeySchema:
    kw.setdefault("supported_in", _ALL)
    return KeySchema(key=key, label=label, description=description,
                     **kw)  # type: ignore[arg-type]


_TYPES = (
    ChoiceItem("limitPressure", "Keep the pressure between min and max (or "
               "minFactor and maxFactor times the boundary values).", _ALL),
    ChoiceItem("limitTemperature", "Keep the temperature between min and max.",
               _ALL),
    ChoiceItem("limitMag", "Cap the magnitude of a field (field) at max.",
               _V10),
    ChoiceItem("limitVelocity", "Cap the velocity's magnitude at max.",
               (FOUNDATION_V9,), deprecated_since="Foundation v10",
               note="Foundation 10 replaced it with limitMag (field U)."),
    ChoiceItem("bound", "Keep a field (field) above min.", _V11),
    ChoiceItem("fixedValue", "Hold fields at the values in fieldValues in the "
               "selected cells.", _V12),
    ChoiceItem("fixedValueConstraint", "Hold fields at the values in "
               "fieldValues in the selected cells.", _ALL, status="renamed",
               use_instead="fixedValue", deprecated_since="Foundation v12"),
    ChoiceItem("fixedTemperature", "Hold the temperature in the selected "
               "cells: a given value (mode uniform) or another field's (mode "
               "lookup).", _V12),
    ChoiceItem("fixedTemperatureConstraint", "Hold the temperature in the "
               "selected cells.", _ALL, status="renamed",
               use_instead="fixedTemperature",
               deprecated_since="Foundation v12"),
    ChoiceItem("meanVelocityForce", "Drive the flow with the pressure "
               "gradient that keeps the mean velocity at Ubar — the usual "
               "way to run a periodic channel.", _ALL),
    ChoiceItem("patchMeanVelocityForce", "As meanVelocityForce, with the mean "
               "velocity taken over one patch (patch).", _ALL),
    ChoiceItem("zeroDimensionalFixedPressure", "Hold the pressure of a "
               "zero-dimensional (one-cell) case at pressure.", _V11),
)

_SELECT = (
    ChoiceItem("all", "Every cell.", (FOUNDATION_V9_V14,)),
    ChoiceItem("cellZone", "The cells of the cellZone named in cellZone.",
               (FOUNDATION_V9_V12,), deprecated_since="Foundation v13"),
    ChoiceItem("cellSet", "The cells of the cellSet named in cellSet.",
               (FOUNDATION_V9_V12,), deprecated_since="Foundation v13"),
    ChoiceItem("points", "The cells containing the points in points.",
               (FOUNDATION_V9_V12,), deprecated_since="Foundation v13"),
)

_FUNCTION1 = (
    "A number, or a function of time: a dictionary with its type (constant, "
    "table, …) and that type's entries, or table ((0 300) (10 400))."
)

SCHEMAS: dict[str, KeySchema] = {
    "*": _k(
        "*", "Constraint",
        "One constraint, applied after the equations it affects are solved. "
        "The name is yours; type says what it does.",
    ),
    "type": _k(
        "type", "Constraint type",
        "What the constraint does.",
        choices=_TYPES, required=True,
    ),
    "libs": _k(
        "libs", "Libraries",
        "Extra libraries to load for this constraint type, as a list of file "
        "names (\"libmyConstraints.so\").",
    ),
    # ── which cells ──
    "cellZone": _k(
        "cellZone", "Cell zone",
        "Which cells the constraint acts on: the name of a cellZone. From "
        "Foundation 13, also all, or a dictionary with a zone generator "
        "(type) selecting the cells.",
    ),
    "cellSet": _k(
        "cellSet", "Cell set",
        "Which cells the constraint acts on: the name of a cellSet, from "
        "constant/polyMesh/sets.",
        supported_in=(FOUNDATION_V9_V12,), deprecated_since="Foundation v13",
        note="Foundation 13 dropped it; make a cellZone (createZones) and use "
             "cellZone.",
    ),
    "points": _k(
        "points", "Points",
        "Which cells the constraint acts on: those containing these points.",
        note="Foundation 13 on still reads it, with a warning, as a cellZone "
             "made by the containsPoints generator.",
    ),
    "selectionMode": _k(
        "selectionMode", "Selection mode",
        "Which cells the constraint acts on: every cell, or those of the "
        "cellZone, cellSet or points entry.",
        supported_in=(FOUNDATION_V9_V12,), status="renamed",
        use_instead="select", deprecated_since="Foundation v11",
        choices=_SELECT,
        note="Required in Foundation 9 and 10. Foundation 11 and 12 read it "
             "when select is absent, and need neither when cellZone, cellSet "
             "or points is given; Foundation 13 reads neither (use cellZone).",
    ),
    "select": _k(
        "select", "Select",
        "Which cells the constraint acts on: every cell, or those of the "
        "cellZone, cellSet or points entry. Usually left out: the entry that "
        "is present says which.",
        supported_in=_V11, renamed_from=("selectionMode",),
        choices=_SELECT,
        note="Foundation 13 on reads only select all, with a warning; write "
             "cellZone all instead.",
    ),
    "cellZone.type": _k(
        "type", "Zone generator",
        "How the cells are selected.",
        supported_in=_V13, choices=generator_choices("cell"),
    ),
    "cellZone.zoneType": _k(
        "zoneType", "Zone type",
        "What the generator selects; cell here.",
        supported_in=_V13,
    ),
    **geometry_under("cellZone"),
    # ── limits ──
    "min": _k(
        "min", "Minimum",
        "The lowest value allowed: the pressure (limitPressure), the "
        "temperature (limitTemperature) or the field (bound).",
    ),
    "max": _k(
        "max", "Maximum",
        "The highest value allowed: the pressure (limitPressure), the "
        "temperature (limitTemperature), or the magnitude of the field "
        "(limitMag, limitVelocity).",
    ),
    "minFactor": _k(
        "minFactor", "Minimum factor",
        "limitPressure: the lowest pressure allowed, as a fraction of the "
        "lowest fixed pressure on the boundary. Used when min is absent; needs "
        "a boundary that fixes the pressure.",
    ),
    "maxFactor": _k(
        "maxFactor", "Maximum factor",
        "limitPressure: the highest pressure allowed, as a multiple of the "
        "highest fixed pressure on the boundary. Used when max is absent; "
        "needs a boundary that fixes the pressure.",
    ),
    "field": _k(
        "field", "Field",
        "The field the constraint acts on. Required by limitMag and bound; "
        "limitTemperature takes the thermophysical model's temperature when "
        "it is left out.",
        supported_in=_V10,
    ),
    "p": _k(
        "p", "Pressure field",
        "Name of the pressure field (limitPressure, "
        "zeroDimensionalFixedPressure).",
        supported_in=_V10, default="p",
    ),
    "phase": _k(
        "phase", "Phase",
        "In a multiphase case, the phase whose temperature is limited or "
        "fixed (limitTemperature, fixedTemperature).",
    ),
    # ── fixed values ──
    "fieldValues": _k(
        "fieldValues", "Field values",
        "fixedValue: the values to hold, one entry per field: k 1; epsilon "
        "10;.",
    ),
    "fieldValues.*": _k(
        "*", "Field value",
        "The value this field is held at in the selected cells.",
    ),
    "mode": _k(
        "mode", "Mode",
        "fixedTemperature: where the temperature comes from.",
        choices=(
            ChoiceItem("uniform", "A given value: temperature.", _ALL),
            ChoiceItem("lookup", "Another field's values: T names it.", _ALL),
        ),
    ),
    "temperature": _k(
        "temperature", "Temperature",
        "fixedTemperature, mode uniform: the temperature to hold. "
        + _FUNCTION1,
    ),
    "T": _k(
        "T", "Temperature field",
        "fixedTemperature, mode lookup: the field whose values are held.",
        default="T",
    ),
    "fraction": _k(
        "fraction", "Fraction",
        "How far towards the fixed value each step goes, from 0 (not at all) "
        "to 1 (all the way). " + _FUNCTION1,
        supported_in=_V10,
    ),
    # ── forcing ──
    "U": _k(
        "U", "Velocity field",
        "Name of the velocity field (meanVelocityForce, limitVelocity).",
        default="U",
    ),
    "Ubar": _k(
        "Ubar", "Mean velocity",
        "meanVelocityForce: the mean velocity to keep, as a vector.",
    ),
    "relaxation": _k(
        "relaxation", "Relaxation",
        "meanVelocityForce: how much of the pressure gradient correction is "
        "applied each step.",
        default="1",
    ),
    "patch": _k(
        "patch", "Patch",
        "patchMeanVelocityForce: the patch the mean velocity is taken over.",
    ),
    "pressure": _k(
        "pressure", "Pressure",
        "zeroDimensionalFixedPressure: the pressure to hold. " + _FUNCTION1,
        supported_in=_V11,
    ),
    "rho": _k(
        "rho", "Density field",
        "zeroDimensionalFixedPressure: name of the density field.",
        supported_in=_V11, default="rho",
    ),
    # ── copied from fvModels, read by nothing here ──
    "timeStart": _k(
        "timeStart", "Start time",
        "fvConstraints have no time window: no constraint reads timeStart. "
        "To change a fixed value with time, make it a function of time.",
        supported_in=(), status="ineffective",
    ),
    "active": _k(
        "active", "Active",
        "No constraint reads active: an fvConstraint cannot be switched off "
        "this way. Comment it out, or remove it.",
        supported_in=(), status="ineffective",
    ),
    "duration": _k(
        "duration", "Duration",
        "fvConstraints have no time window: no constraint reads duration. To "
        "change a fixed value with time, make it a function of time.",
        supported_in=(), status="ineffective",
    ),
}

# A Function1 dictionary's own keys, so `fraction { type table; … }` does not
# answer from the constraint's `type`.
for _prefix in ("temperature", "fraction", "pressure"):
    SCHEMAS[f"{_prefix}.type"] = _k(
        "type", "Function type",
        "How the value varies with time: constant, table, linearRamp, "
        "square, …",
    )
    SCHEMAS[f"{_prefix}.values"] = _k(
        "values", "Values",
        "type table: (time value) pairs.",
    )
