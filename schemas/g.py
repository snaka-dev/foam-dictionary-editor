# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Schema for `constant/g`, the gravitational acceleration.

Not a dictionary of settings but a `uniformDimensionedVectorField`: one
vector with its units, read the same way by both forks
(`UniformDimensionedField`'s `dimensions` and `value`).
"""
from __future__ import annotations

from schemas._base import BOTH, KeySchema

TARGET_FILE = "g"

SCHEMAS: dict[str, KeySchema] = {
    "dimensions": KeySchema(
        key="dimensions", label="Dimensions",
        description="The units of g, as exponents of [kg m s K mol A cd]: "
                    "[0 1 -2 0 0 0 0] is m/s². Leave it as it is.",
        supported_in=BOTH,
        required=True,
    ),
    "value": KeySchema(
        key="value", label="Gravity vector",
        description="Gravitational acceleration in m/s², pointing down in the "
                    "case's coordinates: (0 -9.81 0) when y is up, (0 0 -9.81) "
                    "when z is up. Must match the orientation of the mesh.",
        supported_in=BOTH,
        required=True,
    ),
}
