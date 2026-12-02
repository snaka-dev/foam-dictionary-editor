# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Qt-free case inspection behind Tools > Run Solver… and Run decomposePar….

Reads the solver a case is set up for from ``system/controlDict``, the
subdomain count from ``system/decomposeParDict``, and whether the case has
already been decomposed. Every reader takes dictionary *text* rather than a
path, so the caller can hand over an unsaved editor buffer; a dictionary that
fails to parse is an ordinary "unknown", never an exception.
"""
from __future__ import annotations

import dataclasses
import os
import re
import shlex
from collections.abc import Iterable

from foam.nodes import FoamNode
from foam.parser import parse_or_none
from foam.tree_utils import find_child
from services.case_loader import detect_time_dirs
from services.time_dirs import list_time_dirs

# Foundation v11+ runs every solver module through one of these two
# executables; the module itself is named by controlDict's ``solver`` entry
# (``foamRun``) or by ``regionSolvers`` (``foamMultiRun``). Both executables
# read those entries themselves, so the command line stays the bare name.
MODULE_RUNNERS = ("foamRun", "foamMultiRun")

# Suggestions for the editable solver field. The field is free text, so this
# only has to cover what people reach for most often in either fork.
COMMON_SOLVERS: tuple[str, ...] = (
    "foamRun",
    "foamMultiRun",
    "icoFoam",
    "simpleFoam",
    "pisoFoam",
    "pimpleFoam",
    "potentialFoam",
    "interFoam",
    "interIsoFoam",
    "multiphaseEulerFoam",
    "rhoSimpleFoam",
    "rhoPimpleFoam",
    "buoyantSimpleFoam",
    "buoyantPimpleFoam",
    "chtMultiRegionFoam",
    "reactingFoam",
    "sonicFoam",
    "scalarTransportFoam",
    "laplacianFoam",
)

# An executable name: no path, no whitespace, nothing the shell would read.
_SOLVER_NAME_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*")
# A suffix for a kept log: one path component, never hidden, never empty.
_LOG_SUFFIX_RE = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*")
_PART_SUFFIX_RE = re.compile(r"part(\d+)")
# ``processorN`` (uncollated) and ``processorsN`` / ``processorsN_A-B``
# (collated, written with ``-fileHandler collated``).
_PROCESSOR_DIR_RE = re.compile(r"processors?(\d+)(?:_\d+-\d+)?")


@dataclasses.dataclass(frozen=True)
class SolverInfo:
    """What ``system/controlDict`` says about how the case is run."""

    # The ``application`` entry, or None when absent/unreadable.
    application: str | None = None
    # foamRun's ``solver`` module, when application is foamRun.
    module: str | None = None
    # foamMultiRun's ``regionSolvers`` as (region, module) pairs.
    region_modules: tuple[tuple[str, str], ...] = ()
    # ``startFrom`` / ``startTime``, for the "existing results" note.
    start_from: str | None = None
    start_time: str | None = None


def is_valid_solver_name(name: str) -> bool:
    """True when ``name`` is safe to put on the command line as an executable."""
    return _SOLVER_NAME_RE.fullmatch(name) is not None


def is_valid_log_suffix(suffix: str) -> bool:
    """True when ``log.<app>.<suffix>`` is a plain file name in the case dir."""
    return _LOG_SUFFIX_RE.fullmatch(suffix) is not None


def next_part_suffix(case_dir: str, log_name: str) -> str:
    """``partN`` for the next kept copy of ``log_name``, one past the highest.

    One past the highest rather than the first gap, so the numbers stay in
    the order the runs happened even after a part has been deleted.
    """
    try:
        names = os.listdir(case_dir)
    except OSError:
        names = []
    highest = 0
    prefix = log_name + "."
    for name in names:
        if not name.startswith(prefix):
            continue
        match = _PART_SUFFIX_RE.fullmatch(name[len(prefix):])
        if match:
            highest = max(highest, int(match.group(1)))
    return f"part{highest + 1}"


def keep_log_prefix(log_name: str, kept_name: str) -> str:
    """Shell prefix that moves the previous log aside before the run."""
    return f"mv {shlex.quote(log_name)} {shlex.quote(kept_name)} && "


def _word(root: FoamNode, key: str) -> str | None:
    node = find_child(root, key)
    if node is None or node.value is None or node.children:
        return None
    text = str(node.value).strip().strip('"').strip()
    return text or None


def read_solver_info(control_dict_text: str) -> SolverInfo:
    """Read the run-related entries of a controlDict."""
    root = parse_or_none(control_dict_text)
    if root is None:
        return SolverInfo()
    application = _word(root, "application")
    module = _word(root, "solver") if application == "foamRun" else None
    region_modules: tuple[tuple[str, str], ...] = ()
    if application == "foamMultiRun":
        regions = find_child(root, "regionSolvers")
        if regions is not None:
            region_modules = tuple(
                (child.name, str(child.value).strip('"'))
                for child in regions.children
                if child.name and child.value is not None
            )
    return SolverInfo(
        application=application,
        module=module,
        region_modules=region_modules,
        start_from=_word(root, "startFrom"),
        start_time=_word(root, "startTime"),
    )


def read_subdomain_count(decompose_par_dict_text: str) -> int | None:
    """``numberOfSubdomains`` of a decomposeParDict, or None if not a positive int."""
    root = parse_or_none(decompose_par_dict_text)
    if root is None:
        return None
    text = _word(root, "numberOfSubdomains")
    try:
        count = int(text) if text is not None else 0
    except ValueError:
        return None
    return count if count > 0 else None


def processor_dirs(case_dir: str) -> list[str]:
    """The case's decomposed-data directories, sorted by processor number."""
    try:
        names = os.listdir(case_dir)
    except OSError:
        return []
    found = [
        n
        for n in names
        if _PROCESSOR_DIR_RE.fullmatch(n) and os.path.isdir(os.path.join(case_dir, n))
    ]
    return sorted(found, key=_processor_sort_key)


def _processor_sort_key(name: str) -> tuple[int, str]:
    match = _PROCESSOR_DIR_RE.fullmatch(name)
    assert match is not None
    return int(match.group(1)), name


def decomposed_count(case_dir: str) -> int | None:
    """How many pieces the case is decomposed into, or None if it is not.

    Collated data (``processorsN``) states N in its name; uncollated data is
    one ``processorN`` directory per piece.
    """
    dirs = processor_dirs(case_dir)
    if not dirs:
        return None
    collated = [d for d in dirs if d.startswith("processors")]
    if collated:
        return _processor_sort_key(collated[0])[0]
    return len(dirs)


def unreconstructed_times(case_dir: str) -> list[str]:
    """Time directories in the decomposed data that the case root lacks.

    Those are parallel-run results that have not been through reconstructPar
    yet, and ``decomposePar -force`` deletes them along with the processor
    directories. A time present at the case root too (the decomposed start
    time, or anything already reconstructed) is not counted.
    """
    at_root = set(detect_time_dirs(case_dir))
    found: dict[str, float] = {}
    for name in processor_dirs(case_dir):
        for t in detect_time_dirs(os.path.join(case_dir, name)):
            if t not in at_root:
                found[t] = float(t)
    return sorted(found, key=found.__getitem__)


def _newest_file_mtime(directory: str) -> float | None:
    """Newest mtime among the regular files directly inside ``directory``."""
    try:
        entries = list(os.scandir(directory))
    except OSError:
        return None
    times = [e.stat().st_mtime for e in entries if e.is_file()]
    return max(times) if times else None


def stale_decomposition(
    case_dir: str, pending: Iterable[str] = ()
) -> list[str]:
    """Case-root inputs changed since decomposePar, as case-relative dirs.

    A parallel run reads ``processor*/``, never the case root, so a field
    edited in ``0/`` or a mesh regenerated after decomposing is silently
    ignored. Compares ``0/`` and ``constant/polyMesh`` against the first
    processor directory. Later time directories are deliberately left out:
    reconstructPar writes them at the root *after* the processor copies, so
    every reconstructed time would read as "changed". ``pending``
    names files about to be written (unsaved buffers the dialog will save),
    which count as changed now.
    """
    dirs = processor_dirs(case_dir)
    if not dirs:
        return []
    proc = os.path.join(case_dir, dirs[0])
    pending_dirs = {os.path.dirname(os.path.abspath(p)) for p in pending}
    stale: list[str] = []
    for rel in ("0", os.path.join("constant", "polyMesh")):
        root_dir = os.path.join(case_dir, rel)
        proc_dir = os.path.join(proc, rel)
        if not (os.path.isdir(root_dir) and os.path.isdir(proc_dir)):
            continue
        if os.path.abspath(root_dir) in pending_dirs:
            stale.append(rel)
            continue
        root_t = _newest_file_mtime(root_dir)
        proc_t = _newest_file_mtime(proc_dir)
        if root_t is not None and proc_t is not None and root_t > proc_t:
            stale.append(rel)
    return stale


def _times_of(directory: str) -> set[str]:
    return set(list_time_dirs(directory))


def _latest(times: set[str]) -> str | None:
    return max(times, key=float) if times else None


@dataclasses.dataclass(frozen=True)
class DecompositionStatus:
    """What the file list's "Decomposed" line says about processor*."""

    count: int  # processor directories, or the collated count
    collated: bool
    times: tuple[str, ...]  # in processor0 (or the collated dir), ascending
    unreconstructed: tuple[str, ...]  # of those, not at the case root


def decomposition_status(case_dir: str) -> DecompositionStatus | None:
    """None when the case is not decomposed. Directory listings only."""
    dirs = processor_dirs(case_dir)
    if not dirs:
        return None
    collated = any(d.startswith("processors") for d in dirs)
    count = decomposed_count(case_dir) or len(dirs)
    times = tuple(sorted(_times_of(os.path.join(case_dir, dirs[0])), key=float))
    return DecompositionStatus(count, collated, times, tuple(unreconstructed_times(case_dir)))


def has_mesh(case_dir: str) -> bool:
    """True when the case has a polyMesh anywhere a solver could read one.

    Covers the single-region ``constant/polyMesh``, a multi-region
    ``constant/<region>/polyMesh``, and a decomposed ``processorN/constant/…``.
    """
    candidates = [os.path.join(case_dir, "constant")]
    candidates += [
        os.path.join(case_dir, d, "constant") for d in processor_dirs(case_dir)
    ]
    for constant in candidates:
        if os.path.isdir(os.path.join(constant, "polyMesh")):
            return True
        try:
            regions = os.listdir(constant)
        except OSError:
            continue
        if any(os.path.isdir(os.path.join(constant, r, "polyMesh")) for r in regions):
            return True
    return False
