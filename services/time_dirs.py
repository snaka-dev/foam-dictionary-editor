# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Is this name a time directory -- the one test, Qt-free and stdlib only.

It was written seven times, most as a bare ``float(name)``, which also takes
``nan``, ``inf``, ``1_0`` and a name with spaces round it for a time.
"""
from __future__ import annotations

import os
import re

# A number as OpenFOAM writes a time name: digits, an optional fraction and
# exponent, an optional sign. Nothing else float() would accept.
_TIME_NAME_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def time_value(name: str) -> float | None:
    """The time a directory name stands for, or None when it is not a time."""
    if _TIME_NAME_RE.fullmatch(name) is None:
        return None
    return float(name)


def is_time_name(name: str) -> bool:
    return time_value(name) is not None


def list_time_dirs(directory: str, *, include_zero: bool = True) -> list[str]:
    """The time directories directly in *directory*, ascending by time.

    ``0`` is the initial fields, not a result: a caller asking "has this case
    been run" passes ``include_zero=False``.
    """
    try:
        names = os.listdir(directory)
    except OSError:
        return []
    found: list[tuple[float, str]] = []
    for name in names:
        value = time_value(name)
        if value is None or (name == "0" and not include_zero):
            continue
        if os.path.isdir(os.path.join(directory, name)):
            found.append((value, name))
    return [name for _, name in sorted(found)]
