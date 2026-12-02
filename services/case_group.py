# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Cases that belong together: an overset background case and its mesh donors.

An overset set-up is rarely one case. The *main* case holds the fields, the
solver settings and the run; one or more *donor* cases only build a mesh, which
the main case takes in with a line of its own script::

    runApplication mergeMeshes . ../floatingBody -overwrite

That line is the relation, and :func:`find_case_group` reads it rather than
asking anyone to declare it: the ``All*`` scripts of the case, of the cases
beside it (so a donor finds the case that merges it) and of the folder holding
them (whose ``( cd X && ./Allrun.pre )`` lines name members no ``mergeMeshes``
does -- a case whose mesh another one extrudes). Nothing is written and
nothing is configured.

Qt-free and without user-visible prose: the roles are codes the UI words.
See DEVELOPER.md's "Case groups".
"""
from __future__ import annotations

import os
import re
import shlex
from collections.abc import Callable
from dataclasses import dataclass

from services.case_loader import ROOT_SCRIPT_GLOB, is_openfoam_case

ReadText = Callable[[str], "str | None"]

ROLE_MAIN = "main"      # merges another case's mesh into its own
ROLE_DONOR = "donor"    # its mesh is merged into another case
ROLE_MEMBER = "member"  # named by the group folder's script only

# A script longer than this is not an Allrun anyone wrote by hand.
MAX_SCRIPT_BYTES = 64 * 1024
# Cases beside the open one whose scripts are read. A folder holding more is a
# run directory, not a group; the open case's own scripts are read regardless.
MAX_SIBLINGS = 200

# mergeMeshes options that take a value (both forks; `mergeMeshes -help-full`).
_VALUE_OPTIONS = frozenset({
    "-addRegion", "-masterRegion", "-case", "-resultTime", "-decomposeParDict",
    "-fileHandler", "-hostRoots", "-roots", "-world", "-lib",
    "-debug-switch", "-info-switch", "-opt-switch", "-region",
})
_SPLIT_RE = re.compile(r"&&|\|\||;")
_COMMENT_RE = re.compile(r"(^|\s)#.*$")


@dataclass(frozen=True)
class GroupMember:
    path: str
    role: str

    @property
    def name(self) -> str:
        return os.path.basename(self.path)


@dataclass(frozen=True)
class CaseGroup:
    """The cases of one group, main cases first.

    ``root`` is the folder directly holding every member (None when they are
    spread over several), and ``scripts`` the ``All*`` scripts in it that drive
    the members -- what a copy of the whole group has to carry as well.
    """

    members: tuple[GroupMember, ...]
    root: str | None = None
    scripts: tuple[str, ...] = ()

    def others(self, case_dir: str) -> tuple[GroupMember, ...]:
        here = os.path.realpath(case_dir)
        return tuple(m for m in self.members if m.path != here)

    def role_of(self, case_dir: str) -> str | None:
        here = os.path.realpath(case_dir)
        return next((m.role for m in self.members if m.path == here), None)


@dataclass(frozen=True)
class MergeLine:
    """One ``mergeMeshes <master> <added>`` a script runs, where it stands."""

    script: str   # the script's name, in the directory scanned
    line: int     # 1-based
    master: str   # absolute, as the script spells it from where it runs
    added: str


@dataclass
class _Scan:
    """What a directory's scripts do elsewhere."""

    merges: list[MergeLine]
    visited: list[str]             # every literal `cd` target, absolute
    scripts: list[str]             # the script names that named one of either


def _read(path: str, read_text: ReadText | None) -> str | None:
    if read_text is not None:
        text = read_text(path)
        if text is not None:
            return text
    try:
        if os.path.getsize(path) > MAX_SCRIPT_BYTES:
            return None
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def _logical_lines(text: str) -> list[tuple[int, str]]:
    """(first line number, line) with backslash continuations joined."""
    out: list[tuple[int, str]] = []
    buf = ""
    start = 0
    for number, raw in enumerate(text.splitlines(), 1):
        if not buf:
            start = number
        if raw.rstrip().endswith("\\"):
            buf += raw.rstrip()[:-1] + " "
            continue
        out.append((start, buf + raw))
        buf = ""
    if buf:
        out.append((start, buf))
    return out


def _literal(word: str) -> bool:
    return "$" not in word and "`" not in word


def _merge_arguments(words: list[str]) -> tuple[str, str] | None:
    """``(master, added)`` of a command line that runs mergeMeshes, else None."""
    at = next((i for i, w in enumerate(words) if os.path.basename(w) == "mergeMeshes"), None)
    if at is None:
        return None
    positional: list[str] = []
    i = at + 1
    while i < len(words):
        w = words[i]
        if w in _VALUE_OPTIONS:
            i += 1
        elif not w.startswith("-"):
            positional.append(w)
        i += 1
    if len(positional) != 2 or not all(_literal(p) for p in positional):
        return None
    return positional[0], positional[1]


def _scan_script(text: str, directory: str, scan: _Scan, name: str = "") -> bool:
    """Add what one script does elsewhere to *scan*; True if it did anything."""
    found = False
    # The directory later lines run in (None: somewhere a variable names), and
    # what it was before each open multi-line `(`.
    base: str | None = directory
    saved: list[str | None] = []
    for number, line in _logical_lines(text):
        stripped = _COMMENT_RE.sub("", line).strip()
        if not stripped:
            continue
        if stripped == "(":
            saved.append(base)
            continue
        if stripped.startswith(")") and saved:
            base = saved.pop()
            continue
        subshell = stripped.startswith("(")
        here = base
        for command in _SPLIT_RE.split(stripped):
            try:
                words = shlex.split(command.strip().lstrip("(").rstrip(")"))
            except ValueError:
                continue
            if not words:
                continue
            if words[0] == "cd":
                target = words[1] if len(words) > 1 else ""
                if target.startswith("${0") or target in ("", "."):
                    continue  # the script's own directory
                if here is None or not _literal(target):
                    here = None
                    continue
                here = os.path.normpath(os.path.join(here, target))
                scan.visited.append(here)
                found = True
                continue
            merge = _merge_arguments(words)
            if merge is not None and here is not None:
                master, added = (os.path.normpath(os.path.join(here, p)) for p in merge)
                scan.merges.append(MergeLine(name, number, master, added))
                found = True
        if not subshell:
            base = here
    return found


def _scan_directory(directory: str, read_text: ReadText | None) -> _Scan:
    scan = _Scan([], [], [])
    try:
        names = sorted(
            e.name for e in os.scandir(directory)
            if e.name.startswith(ROOT_SCRIPT_GLOB.rstrip("*")) and e.is_file()
        )
    except OSError:
        return scan
    for name in names:
        text = _read(os.path.join(directory, name), read_text)
        if text is not None and _scan_script(text, directory, scan, name):
            scan.scripts.append(name)
    return scan


def _sibling_cases(case_dir: str) -> list[str]:
    parent = os.path.dirname(case_dir)
    try:
        with os.scandir(parent) as it:
            names = sorted(e.name for e in it if not e.name.startswith(".") and e.is_dir())
    except OSError:
        return []
    if len(names) > MAX_SIBLINGS:
        return []
    out = []
    for name in names:
        path = os.path.realpath(os.path.join(parent, name))
        if path != case_dir and is_openfoam_case(path):
            out.append(path)
    return out


def merge_lines(case_dir: str, read_text: ReadText | None = None) -> list[MergeLine]:
    """The ``mergeMeshes`` lines of *case_dir*'s own scripts that merge *into* it.

    Unlike :func:`find_case_group` this keeps a line whose added case does not
    exist: Check Case reports exactly that.
    """
    here = os.path.realpath(case_dir)
    return [
        merge for merge in _scan_directory(here, read_text).merges
        if os.path.realpath(merge.master) == here and os.path.realpath(merge.added) != here
    ]


def find_case_group(case_dir: str, read_text: ReadText | None = None) -> CaseGroup | None:
    """The group *case_dir* belongs to, or None when it stands alone.

    ``read_text(abs_path)`` serves an unsaved editor buffer (None: the disk).
    A path a script spells with a variable is not guessed at: that line says
    nothing, and a group nobody can read off the scripts is not reported.
    """
    here = os.path.realpath(case_dir)
    if not os.path.isdir(here):
        return None
    parent = os.path.dirname(here)

    # (main, donor) pairs in the order the scripts give them, following a
    # donor that is outside the folder (`../../meshes/rotor`) from the case
    # that merges it.
    edges: list[tuple[str, str]] = []
    queue = [here, *_sibling_cases(here)]
    seen: set[str] = set()
    while queue:
        directory = queue.pop(0)
        if directory in seen:
            continue
        seen.add(directory)
        for merge in _scan_directory(directory, read_text).merges:
            master, added = os.path.realpath(merge.master), os.path.realpath(merge.added)
            if master == added or not (os.path.isdir(master) and os.path.isdir(added)):
                continue
            if (master, added) not in edges:
                edges.append((master, added))
            queue.extend((master, added))

    # Cases the folder's own script walks into.
    parent_scan = _scan_directory(parent, None) if parent != here else _Scan([], [], [])
    named: list[str] = []
    for visited in parent_scan.visited:
        path = os.path.realpath(visited)
        if (
            path not in named and os.path.dirname(path) == parent
            and is_openfoam_case(path)
        ):
            named.append(path)

    group = {here}
    grew = True
    while grew:
        grew = False
        for pair in edges:
            if group.intersection(pair) and not group.issuperset(pair):
                group.update(pair)
                grew = True
        if group.intersection(named) and not group.issuperset(named):
            group.update(named)
            grew = True
    if len(group) == 1:
        return None

    donors = [d for _, d in edges if d in group]
    mains = [m for m, _ in edges if m in group and m not in donors]
    ordered: list[GroupMember] = []
    for paths, role in (
        (mains, ROLE_MAIN),
        (donors, ROLE_DONOR),
        (named, ROLE_MEMBER),
        (sorted(group), ROLE_MEMBER),
    ):
        for path in paths:
            if path in group and all(m.path != path for m in ordered):
                ordered.append(GroupMember(path, role))

    in_one_folder = all(os.path.dirname(m.path) == parent for m in ordered)
    return CaseGroup(
        members=tuple(ordered),
        root=parent if in_one_folder else None,
        scripts=tuple(parent_scan.scripts) if in_one_folder and group.intersection(named) else (),
    )
