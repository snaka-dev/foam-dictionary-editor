# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Which column a data set is plotted against when nobody chose one."""
from __future__ import annotations

import math

from services.plot_data._reader import Table

# A sampled set written with `axis xyz` starts with the sample points'
# coordinates (OpenCFD writes them headerless; the reader names them so).
_POINT_COLUMNS = ("x", "y", "z")


def default_x_column(table: Table) -> str:
    """The column a line of *table* is drawn against by default.

    The first column, except for a set sampled with ``axis xyz``: its first
    three columns are the points' coordinates, and on a line along y the x
    column is the same number in every row -- every value would be drawn at
    one x. The coordinate that varies most along the line is used instead
    (the first of equals; the first column when none varies).
    """
    if not table.names:
        return ""
    if tuple(table.names[:3]) != _POINT_COLUMNS or len(table.columns) < 3:
        return table.names[0]
    best, best_span = 0, 0.0
    for j in range(3):
        values = [v for v in table.columns[j] if not math.isnan(v)]
        span = max(values) - min(values) if values else 0.0
        if span > best_span:
            best, best_span = j, span
    return table.names[best]
