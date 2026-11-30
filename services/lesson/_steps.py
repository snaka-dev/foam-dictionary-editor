# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Turn the recorded events into steps: what changed, in terms a guide can word.

No prose is produced here. A step carries data (key paths, values, snippets,
codes); ``_render`` words it through the injected wording object.
"""
from __future__ import annotations

import difflib
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from foam.diff import _RECURSE_TYPES, diff_trees
from foam.nodes import FoamNode
from foam.parser import OpenFoamParser, ParseError
from foam.utils import is_log_filename, is_script_text
from foam.writer import write_node
from schemas import schema_for_file_key
from services import allrun
from services.allrun_create import LogHeader, read_log_header

from ._events import (
    ActionEvent,
    ActionOutputEvent,
    ArtifactEvent,
    CaseSwitchEvent,
    CommandEvent,
    CommandOutputEvent,
    CommandResultEvent,
    LessonLog,
    NoteEvent,
    OutsideEditEvent,
    SaveEvent,
    ShotEvent,
    ViewEvent,
    parse_log,
)
from ._layout import artifact_path, events_path, shot_path

MAX_SNIPPET_LINES = 30
MAX_DIFF_LINES = 200
MAX_FILE_LINES = 80

# Command result codes.
RESULT_DONE = "done"
RESULT_FAILED = "failed"
RESULT_INCOMPLETE = "incomplete"
RESULT_RUNNING = "running"
RESULT_UNKNOWN = "unknown"


# ── changes inside a file edit ───────────────────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class ValueChange:
    """A single entry's value: *old* None means the key was added, *new* None removed."""

    key_path: str                  # "PISO.nCorrectors"
    old: str | None
    new: str | None
    node_type: str
    description: str = ""          # the schema's, when it has one
    default: str = ""
    code: str = field(default="value", init=False)


@dataclass(frozen=True, kw_only=True)
class BlockChange:
    """A dictionary, list, patch or block added (*before* None), removed (*after* None) or changed."""

    key_path: str
    before: str | None
    after: str | None
    truncated: bool = False        # a snippet was cut to MAX_SNIPPET_LINES
    description: str = ""
    default: str = ""
    code: str = field(default="block", init=False)


@dataclass(frozen=True, kw_only=True)
class TextDiff:
    """Whole-file unified diff, when a side does not parse or is a script."""

    lines: tuple[str, ...]
    truncated: bool = False
    code: str = field(default="text_diff", init=False)


@dataclass(frozen=True, kw_only=True)
class FileCreated:
    text: str                      # capped at MAX_FILE_LINES lines
    truncated: bool = False
    code: str = field(default="created", init=False)


@dataclass(frozen=True, kw_only=True)
class FileDeleted:
    code: str = field(default="deleted", init=False)


Change = ValueChange | BlockChange | TextDiff | FileCreated | FileDeleted


# ── steps ────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class ShotRef:
    kind: str                      # "tree" | "view"
    path: str                      # absolute


@dataclass(frozen=True, kw_only=True)
class FileEditStep:
    """A file saved in FoDE (``outside=False``) or changed behind its back (``outside=True``).

    For an outside edit *since* is the time of the event before it, so the
    guide can say it happened between two steps; such steps carry no shots.
    """

    event_id: str
    time: float
    rel_path: str
    changes: tuple[Change, ...]
    outside: bool = False
    since: float | None = None
    # The file's text before and after, so Review Steps can merge two edits
    # of one file into a single before -> after.
    before_text: str | None = field(default=None, repr=False, compare=False)
    after_text: str | None = field(default=None, repr=False, compare=False)
    title: str = ""                # the teacher's own heading (Review Steps), else worded
    comment: str = ""              # the teacher's paragraph after the step (Review Steps)
    shots: tuple[ShotRef, ...] = ()
    code: str = field(default="file_edit", init=False)


@dataclass(frozen=True, kw_only=True)
class CommandStep:
    """A command run in the terminal: *origin* ``"menu"`` (sent by FoDE) or ``"log"`` (found from a log)."""

    event_id: str
    time: float
    command: str
    log_name: str | None
    result: str                    # RESULT_*
    origin: str = "menu"
    menu: str | None = None        # opaque key of the FoDE menu action that sent it
    wrote_files: tuple[str, ...] = ()
    title: str = ""                # the teacher's own heading (Review Steps), else worded
    comment: str = ""              # the teacher's paragraph after the step (Review Steps)
    shots: tuple[ShotRef, ...] = ()
    code: str = field(default="command", init=False)


@dataclass(frozen=True, kw_only=True)
class NoteStep:
    """A teacher's note, verbatim."""

    event_id: str
    time: float
    text: str
    title: str = ""                # the teacher's own heading (Review Steps), else worded
    comment: str = ""              # the teacher's paragraph after the step (Review Steps)
    shots: tuple[ShotRef, ...] = ()
    code: str = field(default="note", init=False)


@dataclass(frozen=True, kw_only=True)
class ArtifactRef:
    """A file an action saved: *kind* ``"image"``/``"file"``, *path* the stored copy (absolute),
    *original* where the user saved it."""

    kind: str
    path: str
    original: str


@dataclass(frozen=True, kw_only=True)
class ActionStep:
    """A FoDE operation that wrote files itself, with what was chosen in its dialog.

    *kind* and *params* are the UI's, passed through untouched. *file_changes*
    holds ``(case-relative path, changes)`` per file the action changed, in
    order; an action with neither changes nor artifacts is not a step.
    """

    event_id: str
    time: float
    kind: str
    params: dict[str, Any]
    file_changes: tuple[tuple[str, tuple[Change, ...]], ...] = ()
    artifacts: tuple[ArtifactRef, ...] = ()
    title: str = ""                # the teacher's own heading (Review Steps), else worded
    comment: str = ""              # the teacher's paragraph after the step (Review Steps)
    shots: tuple[ShotRef, ...] = ()
    code: str = field(default="action", init=False)


@dataclass(frozen=True, kw_only=True)
class CaseSwitchStep:
    """The teacher went on in another case: *via* ``"duplicate"``/``"save_as"``/``"open"``/``"moved"``."""

    event_id: str
    time: float
    via: str
    from_dir: str                  # absolute
    to_dir: str                    # absolute
    title: str = ""                # the teacher's own heading (Review Steps), else worded
    comment: str = ""              # the teacher's paragraph after the step (Review Steps)
    shots: tuple[ShotRef, ...] = ()
    code: str = field(default="case_switch", init=False)


@dataclass(frozen=True, kw_only=True)
class ViewStep:
    """A FoDE operation that only showed something; *kind* and *params* are the UI's."""

    event_id: str
    time: float
    kind: str
    params: dict[str, Any]
    title: str = ""                # the teacher's own heading (Review Steps), else worded
    comment: str = ""              # the teacher's paragraph after the step (Review Steps)
    shots: tuple[ShotRef, ...] = ()
    code: str = field(default="view", init=False)


Step = FileEditStep | CommandStep | NoteStep | ActionStep | CaseSwitchStep | ViewStep


# ── diffing ──────────────────────────────────────────────────────────────────

def _is_block(node: FoamNode) -> bool:
    return bool(node.children) or node.node_type in _RECURSE_TYPES


def _key_path(node: FoamNode) -> str:
    parts: list[str] = []
    cur: FoamNode | None = node
    while cur is not None and cur.parent is not None:
        if cur.name:
            parts.append(cur.name)
        else:
            parts.append(f"[{cur.parent.children.index(cur)}]")
        cur = cur.parent
    return ".".join(reversed(parts)) or node.name


def _leaf_text(node: FoamNode) -> str:
    text = write_node(node).strip()
    if node.name and text.startswith(node.name):
        text = text[len(node.name):].strip()
    return text.removesuffix(";").rstrip()


def _snippet(node: FoamNode) -> tuple[str, bool]:
    lines = write_node(node).rstrip().splitlines()
    if len(lines) > MAX_SNIPPET_LINES:
        return "\n".join(lines[:MAX_SNIPPET_LINES]), True
    return "\n".join(lines), False


def _schema_info(file_path: str, node: FoamNode) -> tuple[str, str]:
    def name(n: FoamNode | None) -> str | None:
        return n.name if n is not None and n.parent is not None else None
    parent = node.parent
    schema = schema_for_file_key(
        file_path, node.name or None, name(parent), name(parent.parent if parent else None)
    )
    return (schema.description, schema.default) if schema else ("", "")


MAX_INLINE_VALUE = 60       # a longer (or multi-line) value is shown as a block
MAX_ITEM_CHANGES = 3        # a list changed in at most this many items is reported per item


def _items(node: FoamNode) -> list[str] | None:
    """The items of a list-shaped leaf (``(1 2 3)``, ``((0 0 0) (1 0 0))``), else None."""
    if isinstance(node.value, list):
        return [str(x) for x in node.value]
    if node.node_type != "raw_list" or not isinstance(node.value, str):
        return None
    items: list[str] = []
    depth = 0
    cur = ""
    for ch in node.value:
        if ch in "()":
            depth += 1 if ch == "(" else -1
        if ch.isspace() and depth == 0:
            if cur:
                items.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        items.append(cur)
    return items if depth == 0 else None


def _change(
    file_path: str, node: FoamNode, before: FoamNode | None, after: FoamNode | None
) -> list[Change]:
    """The change(s) at *node*; *before*/*after* are its two sides (None: absent)."""
    description, default = _schema_info(file_path, node)
    path = _key_path(node)
    sides = [n for n in (before, after) if n is not None]
    if all(not _is_block(n) for n in sides):
        if before is not None and after is not None:
            bi, ai = _items(before), _items(after)
            if bi is not None and ai is not None and len(bi) == len(ai):
                diff = [i for i, (x, y) in enumerate(zip(bi, ai, strict=True)) if x != y]
                if 0 < len(diff) <= MAX_ITEM_CHANGES:
                    return [
                        ValueChange(
                            key_path=f"{path}[{i}]", old=bi[i], new=ai[i],
                            node_type=node.node_type, description=description, default=default,
                        )
                        for i in diff
                    ]
        old = _leaf_text(before) if before is not None else None
        new = _leaf_text(after) if after is not None else None
        if all(t is None or ("\n" not in t and len(t) <= MAX_INLINE_VALUE) for t in (old, new)):
            return [ValueChange(
                key_path=path, old=old, new=new, node_type=node.node_type,
                description=description, default=default,
            )]
    b, bt = _snippet(before) if before is not None else (None, False)
    a, at = _snippet(after) if after is not None else (None, False)
    return [BlockChange(
        key_path=path, before=b, after=a, truncated=bt or at,
        description=description, default=default,
    )]


def _parse(text: str) -> FoamNode | None:
    if is_script_text(text):
        return None
    try:
        return OpenFoamParser(text).parse()
    except (ParseError, ValueError, RecursionError):
        return None


def _text_diff(before: str, after: str) -> TextDiff:
    lines = list(difflib.unified_diff(
        before.splitlines(), after.splitlines(), "before", "after", lineterm="", n=2
    ))
    if len(lines) > MAX_DIFF_LINES:
        return TextDiff(lines=tuple(lines[:MAX_DIFF_LINES]), truncated=True)
    return TextDiff(lines=tuple(lines))


def diff_changes(file_path: str, before: str | None, after: str | None) -> tuple[Change, ...]:
    """What changed between two texts of *file_path* (None: the file did not exist / is gone)."""
    if before is None and after is None:
        return ()
    if before is None:
        assert after is not None
        lines = after.splitlines()
        return (FileCreated(
            text="\n".join(lines[:MAX_FILE_LINES]), truncated=len(lines) > MAX_FILE_LINES
        ),)
    if after is None:
        return (FileDeleted(),)
    if before == after:
        return ()
    b_root, a_root = _parse(before), _parse(after)
    if b_root is None or a_root is None:
        return (_text_diff(before, after),)
    keyed: list[tuple[int, Change]] = []
    for node, (status, ref) in diff_trees(a_root, b_root).items():
        for c in _change(file_path, node, ref if status == "changed" else None, node):
            keyed.append((node.source_line, c))
    for node, (status, _ref) in diff_trees(b_root, a_root).items():
        if status == "only_here":
            for c in _change(file_path, node, node, None):
                keyed.append((node.source_line, c))
    if not keyed:
        return (_text_diff(before, after),)     # comments, spacing or something the tree diff skips
    keyed.sort(key=lambda kc: kc[0])
    return tuple(c for _, c in keyed)


# ── building ─────────────────────────────────────────────────────────────────

ReadLogHeader = Callable[[str, str], "LogHeader | None"]
StepState = Callable[[str, str | None], str]


def default_step_state(case_dir: str, log_name: str | None) -> str:
    if not log_name:
        return RESULT_UNKNOWN
    state = allrun.step_state(
        case_dir, allrun.Step(kind=allrun.RUN, text="", script="", line=0, log=log_name)
    )
    return {
        allrun.DONE: RESULT_DONE, allrun.FAILED: RESULT_FAILED,
        allrun.INCOMPLETE: RESULT_INCOMPLETE, allrun.RUNNING: RESULT_RUNNING,
    }.get(state, RESULT_UNKNOWN)


def _norm_log(name: str | None) -> str | None:
    return os.path.normpath(name) if name else None


def log_command(header: LogHeader) -> str:
    line = " ".join([header.app, *header.args])
    if header.nprocs > 1:
        line = f"mpirun -np {header.nprocs} {line} -parallel"
    return line


def _in_window(when: float, windows: tuple[tuple[float, float | None], ...]) -> bool:
    return any(start - 1 <= when and (end is None or when <= end + 1) for start, end in windows)


def read_lesson_log(case_dir: str) -> LessonLog | None:
    """The parsed ``events.jsonl`` of *case_dir*, or None when there is none."""
    path = events_path(case_dir)
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return parse_log(fh.read())
    except OSError:
        return None


def build_steps(
    case_dir: str,
    *,
    read_log_header: ReadLogHeader = read_log_header,
    step_state: StepState = default_step_state,
) -> list[Step]:
    """The recorded lesson as steps in time order (empty when nothing was recorded).

    Besides recorded commands, every ``log.*`` at the case root whose header
    start time lies inside a recording window and that no recorded command
    named becomes a command step of origin ``"log"``: a command typed by hand
    in the terminal still leaves its log.
    """
    log = read_lesson_log(case_dir)
    if log is None:
        return []
    shots: dict[str, dict[str, str]] = {}
    outputs: dict[str, list[str]] = {}
    action_outputs: dict[str, list[ActionOutputEvent]] = {}
    artifacts: dict[str, list[ArtifactEvent]] = {}
    results: dict[str, str] = {}        # command id -> result captured before its log changed
    for ev in log.events:
        if isinstance(ev, CommandResultEvent):
            results[ev.command_id] = ev.result
        elif isinstance(ev, ShotEvent):
            shots.setdefault(ev.target_id, {})[ev.kind] = shot_path(case_dir, ev.file)
        elif isinstance(ev, CommandOutputEvent):
            outputs.setdefault(ev.command_id, []).append(ev.rel_path)
        elif isinstance(ev, ActionOutputEvent):
            action_outputs.setdefault(ev.action_id, []).append(ev)
        elif isinstance(ev, ArtifactEvent):
            artifacts.setdefault(ev.action_id, []).append(ev)

    def shot_refs(event_id: str) -> tuple[ShotRef, ...]:
        return tuple(
            ShotRef(kind=k, path=p) for k, p in sorted(shots.get(event_id, {}).items())
        )

    steps: list[Step] = []
    recorded_logs: set[str | None] = set()
    for ev in log.events:
        if isinstance(ev, SaveEvent):
            steps.append(FileEditStep(
                event_id=ev.id, time=ev.time, rel_path=ev.rel_path,
                changes=diff_changes(os.path.join(case_dir, ev.rel_path), ev.before, ev.after),
                before_text=ev.before, after_text=ev.after,
                shots=shot_refs(ev.id),
            ))
        elif isinstance(ev, OutsideEditEvent):
            steps.append(FileEditStep(
                event_id=ev.id, time=ev.time, rel_path=ev.rel_path,
                changes=diff_changes(os.path.join(case_dir, ev.rel_path), ev.before, ev.after),
                outside=True, since=ev.since, before_text=ev.before, after_text=ev.after,
            ))
        elif isinstance(ev, CommandEvent):
            recorded_logs.add(_norm_log(ev.log_name))
            steps.append(CommandStep(
                event_id=ev.id, time=ev.time, command=ev.command, log_name=ev.log_name,
                result=results.get(ev.id) or step_state(case_dir, ev.log_name), origin=ev.origin,
                menu=ev.menu,
                wrote_files=tuple(sorted(set(outputs.get(ev.id, [])))),
                shots=shot_refs(ev.id),
            ))
        elif isinstance(ev, ActionEvent):
            file_changes = tuple(
                (o.rel_path, changes)
                for o in action_outputs.get(ev.id, [])
                if (changes := diff_changes(os.path.join(case_dir, o.rel_path), o.before, o.after))
            )
            refs = tuple(
                ArtifactRef(
                    kind=a.kind, original=a.original,
                    path=artifact_path(case_dir, a.file),
                )
                for a in artifacts.get(ev.id, [])
            )
            if file_changes or refs:
                steps.append(ActionStep(
                    event_id=ev.id, time=ev.time, kind=ev.kind, params=ev.params,
                    file_changes=file_changes, artifacts=refs, shots=shot_refs(ev.id),
                ))
        elif isinstance(ev, CaseSwitchEvent):
            steps.append(CaseSwitchStep(
                event_id=ev.id, time=ev.time, via=ev.via, from_dir=ev.from_dir, to_dir=ev.to_dir,
                shots=shot_refs(ev.id),
            ))
        elif isinstance(ev, ViewEvent):
            steps.append(ViewStep(
                event_id=ev.id, time=ev.time, kind=ev.kind, params=ev.params,
                shots=shot_refs(ev.id),
            ))
        elif isinstance(ev, NoteEvent):
            steps.append(NoteStep(
                event_id=ev.id, time=ev.time, text=ev.text, shots=shot_refs(ev.id)
            ))
    try:
        names = sorted(os.listdir(case_dir))
    except OSError:
        names = []
    for name in names:
        if not is_log_filename(name) or _norm_log(name) in recorded_logs:
            continue
        if not os.path.isfile(os.path.join(case_dir, name)):
            continue
        header = read_log_header(case_dir, name)
        if header is None or header.started is None:
            continue
        when = _epoch(header.started)
        if not _in_window(when, log.windows):
            continue
        steps.append(CommandStep(
            event_id=f"log:{name}", time=when, command=log_command(header), log_name=name,
            result=step_state(case_dir, name), origin="log",
        ))
    steps.sort(key=lambda s: s.time)
    return steps


def _epoch(started: datetime) -> float:
    """A log header's clock time (naive, local to the machine that ran it) as epoch seconds."""
    return started.timestamp()
