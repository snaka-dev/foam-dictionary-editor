# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Which OpenFOAM an installation is: its fork and version -- Qt-free.

Read from the installation's own ``etc/bashrc``. Check Case, Create Allrun
from Logs and Add Function Object each need it; it lived in Check Case, and
Add Function Object read the file a second time.
"""
from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass

FORK_OPENCFD = "opencfd"
FORK_FOUNDATION = "foundation"

_VERSION_RE = re.compile(r"^\s*(?:export\s+)?WM_PROJECT_VERSION=['\"]?([^'\"\s]+)", re.M)


@dataclass(frozen=True)
class Installation:
    """Fork and version of the OpenFOAM in use."""

    fork: str  # FORK_OPENCFD | FORK_FOUNDATION
    version: float  # 2606 for v2606; 12 for Foundation 12; inf for dev


def installation_info(installation: str | None) -> Installation | None:
    """Fork and version from an installation's ``etc/bashrc``; None if unknown."""
    if not installation:
        return None
    try:
        with open(os.path.join(installation, "etc", "bashrc"), encoding="utf-8", errors="replace") as f:
            text = f.read(20_000)
    except OSError:
        return None
    m = _VERSION_RE.search(text)
    if not m:
        return None
    version = m.group(1)
    if re.fullmatch(r"v\d+", version):
        return Installation(FORK_OPENCFD, float(version[1:]))
    if re.fullmatch(r"\d+(\.\d+)?", version):
        return Installation(FORK_FOUNDATION, float(version))
    if version == "dev":
        return Installation(FORK_FOUNDATION, math.inf)
    return None
