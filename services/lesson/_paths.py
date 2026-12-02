# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Keeping the teacher's own directories out of the guide."""
from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path

DEFAULT_VARIABLE = "CASES"


def default_variable(case_dir: str, env: Mapping[str, str]) -> tuple[str, str]:
    """``(name, root)`` the guide should call the folder holding the case.

    ``FOAM_RUN`` when the case lies under ``$FOAM_RUN``, otherwise ``CASES``
    standing for the case's parent folder.
    """
    case = os.path.realpath(case_dir)
    run = env.get("FOAM_RUN", "")
    if run:
        run_real = os.path.realpath(run)
        if Path(case).is_relative_to(run_real) and case != run_real:
            return "FOAM_RUN", run
    return DEFAULT_VARIABLE, os.path.dirname(os.path.abspath(case_dir))


class PathMasker:
    """Replace *root* by ``$VARIABLE`` and what remains of *home* by ``~``.

    Both the path as given and its realpath are masked, with or without a
    trailing slash. Longest match first, and only whole path components:
    ``/home/a/lessons2`` is not under ``/home/a/lessons``.
    """

    def __init__(self, variable: str, root: str, home: str) -> None:
        self.variable = variable
        pairs: dict[str, str] = {}
        for base, repl in ((root, f"${variable}"), (home, "~")):
            for form in {base, os.path.realpath(base) if base else base}:
                form = form.rstrip("/")
                if form:
                    pairs.setdefault(form, repl)
        self._pairs = pairs
        self._regex = re.compile(
            r"(?<![\w.\-])(?:"
            + "|".join(re.escape(p) for p in sorted(pairs, key=len, reverse=True))
            + r")(?![\w\-+@%]|\.\w)"
        ) if pairs else None

    def mask(self, text: str) -> str:
        if self._regex is None:
            return text
        return self._regex.sub(lambda m: self._pairs[m.group(0)], text)

    def leaks(self, text: str) -> bool:
        """True when *text* names the root or the home directory."""
        return self._regex is not None and self._regex.search(text) is not None
