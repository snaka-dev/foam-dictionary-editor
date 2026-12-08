# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Shinji NAKAGAWA
"""The public copy of this repository publishes nothing it should not.

`tools/public_check.py` reads its rules from a fenced block in a notes file
at the repository root that the copy itself leaves out. The file is found by
that block rather than named here, so this test carries none of the text the
rules forbid and can be published with the rest. Where no root file holds the
block -- the public copy -- there is nothing to check against, and the test
skips rather than passing as if it had looked.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FENCE = "```public-copy"

sys.path.insert(0, str(ROOT / "tools"))
import public_check  # noqa: E402


def _rules_files() -> list[Path]:
    return sorted(
        p for p in ROOT.glob("*.md")
        if any(ln.strip() == FENCE
               for ln in p.read_text(encoding="utf-8").splitlines()))


def _in_git() -> bool:
    return subprocess.run(["git", "rev-parse", "--git-dir"], cwd=ROOT,
                          capture_output=True).returncode == 0


def test_the_published_files_pass_the_rules(capsys):
    rules = _rules_files()
    if not rules:
        pytest.skip("no public-copy rules here (this is the public copy)")
    if not _in_git():
        pytest.skip("not a git checkout")
    assert len(rules) == 1, f"more than one root file holds the rules: {rules}"
    rc = public_check.main([str(ROOT), "--rules", rules[0].name])
    out = capsys.readouterr()
    assert rc == public_check.EXIT_CLEAN, (
        "the public copy would publish forbidden text, or an exception entry "
        "no longer matches:\n" + out.out + out.err)


def test_the_rules_exclude_their_own_file():
    """The rules name what is forbidden, so their file must stay home."""
    rules = _rules_files()
    if not rules:
        pytest.skip("no public-copy rules here (this is the public copy)")
    parsed = public_check.parse_rules(rules[0].read_text(encoding="utf-8"))
    assert public_check.excluded(rules[0].name, parsed.exclude)
