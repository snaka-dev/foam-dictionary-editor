# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""What a run log on disk says about its run -- Qt-free.

One place for the facts several features read from a ``log.*`` file: the
header OpenFOAM prints first (which command, when, on how many processes),
whether the run failed, and whether it ended. Allrun Steps, Create Allrun from
Logs, background runs, Lesson Recording and View Log Summary each used to
spell these out, and the spellings disagreed.

This reads a few kilobytes from either end and never the whole file: a solver
log can be very large. ``services/log_summary`` parses a log's *text* into a
report and ``services/log_advice`` explains an error; neither is replaced.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime

# ── did it fail, did it end ──────────────────────────────────────────────────

# Both kinds: a utility that cannot read a dictionary dies of the IO one.
FATAL_ERROR = r"FOAM FATAL (?:IO )?ERROR"
# A fatal error, or a crash that printed a signal handler's trace instead.
_FAILED_RE = re.compile(FATAL_ERROR + r"|Foam::sigFpe::sigHandler|Foam::sigSegv")
# The last line of a run that finished; a parallel run prefixes it "[0] ".
_END_RE = re.compile(r"^(?:\[\d+\]\s*)?End\s*$", re.M)

# "End" or the error that stopped a run is in its last lines.
STATE_TAIL_BYTES = 16 * 1024

NOT_RUN = "not_run"
DONE = "done"
FAILED = "failed"
INCOMPLETE = "incomplete"   # a log without "End" or an error: stopped (or, unwatched, running)


def read_tail(path: str, max_bytes: int) -> str:
    """The last *max_bytes* of a log as text. Raises OSError."""
    with open(path, "rb") as f:
        size = f.seek(0, os.SEEK_END)
        f.seek(max(0, size - max_bytes))
        return f.read().decode("utf-8", "replace")


def has_failed(tail: str) -> bool:
    return _FAILED_RE.search(tail) is not None


def ends_cleanly(tail: str) -> bool:
    return _END_RE.search(tail) is not None


def log_state(case_dir: str, log_name: str) -> str:
    """``NOT_RUN``, ``DONE``, ``FAILED`` or ``INCOMPLETE`` for ``case_dir/log_name``."""
    if not log_name:
        return NOT_RUN
    try:
        tail = read_tail(os.path.join(case_dir, log_name), STATE_TAIL_BYTES)
    except OSError:
        return NOT_RUN
    if has_failed(tail):
        return FAILED
    if ends_cleanly(tail):
        return DONE
    return INCOMPLETE


# ── which logs ───────────────────────────────────────────────────────────────

def log_names(case_dir: str) -> list[str]:
    """The ``log.*`` files directly in *case_dir*, sorted."""
    try:
        names = os.listdir(case_dir)
    except OSError:
        return []
    return sorted(
        n for n in names
        if n.startswith("log.") and os.path.isfile(os.path.join(case_dir, n))
    )


# ── the header ───────────────────────────────────────────────────────────────

# Options OpenFOAM prints in Exec that the script must not repeat.
_DROP_FLAGS = frozenset({"-parallel"})
_DROP_VALUED = frozenset({"-case"})

_HEADER_BYTES = 8 * 1024
_MONTHS = {m: i for i, m in enumerate(
    ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1
)}


@dataclass(frozen=True)
class LogHeader:
    """What a log's header says about the run that wrote it."""

    log: str                     # case-relative name, "log.topoSet.1"
    app: str
    args: tuple[str, ...]        # without -parallel and -case
    nprocs: int
    started: datetime | None



def _words(exec_line: str) -> list[str]:
    """Exec's words. OpenFOAM joins argv with spaces and no quoting, so a
    parenthesised value (``-fields (U p)``) is rejoined until it balances."""
    out: list[str] = []
    depth = 0
    for token in exec_line.split():
        if depth > 0:
            out[-1] += " " + token
        else:
            out.append(token)
        depth += token.count("(") - token.count(")")
        depth = max(depth, 0)
    return out


def _started(date: str, time: str) -> datetime | None:
    # "Nov 06 2026" / "10:59:14", the same in both forks (clock::date/clockTime).
    m = re.fullmatch(r"([A-Z][a-z]{2})\s+(\d{1,2})\s+(\d{4})", date.strip())
    t = re.fullmatch(r"(\d{1,2}):(\d{2}):(\d{2})", time.strip())
    if not m or not t or m.group(1) not in _MONTHS:
        return None
    try:
        return datetime(
            int(m.group(3)), _MONTHS[m.group(1)], int(m.group(2)),
            int(t.group(1)), int(t.group(2)), int(t.group(3)),
        )
    except ValueError:
        return None


def read_log_header(case_dir: str, name: str) -> LogHeader | None:
    """The header of ``case_dir/name``; None for a log without one."""
    try:
        with open(os.path.join(case_dir, name), "rb") as f:
            head = f.read(_HEADER_BYTES).decode("utf-8", "replace")
    except OSError:
        return None
    fields: dict[str, str] = {}
    for line in head.splitlines():
        m = re.match(r"^(Exec|Date|Time|nProcs)\s*:\s?(.*)$", line)
        if m and m.group(1) not in fields:
            fields[m.group(1)] = m.group(2).strip()
    words = _words(fields.get("Exec", ""))
    if not words:
        return None
    args: list[str] = []
    rest = words[1:]
    i = 0
    while i < len(rest):
        word = rest[i]
        if word in _DROP_FLAGS:
            pass
        elif word in _DROP_VALUED:
            i += 1
        else:
            args.append(word)
        i += 1
    try:
        nprocs = int(fields.get("nProcs", "1"))
    except ValueError:
        nprocs = 1
    return LogHeader(
        log=name,
        app=os.path.basename(words[0]),
        args=tuple(args),
        nprocs=nprocs,
        started=_started(fields.get("Date", ""), fields.get("Time", "")),
    )
