# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Schema for `constant/regionProperties`.

A multi-region case's list of its regions, grouped by kind:
``regions ( fluid (bottomAir topAir) solid (heater) );``. One entry, read by
``regionProperties`` (``src/regionModels`` in Foundation 7-10,
``src/meshTools`` in OpenCFD) for chtMultiRegionFoam and the multi-region
utilities.

Foundation 11 replaced the multi-region solvers with ``foamMultiRun``, which
takes its regions from controlDict's ``regionSolvers`` and reads this file
only when that is missing -- and then only its ``fluid`` and ``solid``
groups. No Foundation 11-14 tutorial has the file.
"""
from __future__ import annotations

from schemas._base import BOTH, KeySchema

TARGET_FILE = "regionProperties"

SCHEMAS: dict[str, KeySchema] = {
    "regions": KeySchema(
        key="regions", label="Regions",
        description="The case's regions, grouped by kind: each group a word "
                    "followed by its region names, fluid (bottomAir topAir) "
                    "solid (heater). Each region has its own mesh and "
                    "dictionaries under constant/<region> and system/<region>.",
        supported_in=BOTH, required=True,
        note="Foundation 11 on reads it only when controlDict has no "
             "regionSolvers, and only its fluid and solid groups.",
    ),
}
