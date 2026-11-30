# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Recorded events and their one-line JSON form (``events.jsonl``).

Every event is a frozen dataclass with a ``type`` discriminator on the wire.
Unknown types and malformed lines are skipped on read, so a log written by a
newer FoDE (or damaged by a crash mid-line) still yields what can be read.
Times are epoch seconds (``time.time()``).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any

SCHEMA_VERSION = 1


@dataclass(frozen=True)
class SaveEvent:
    """A file saved from FoDE. *before* is the disk text just before (None: new file)."""

    id: str
    time: float
    rel_path: str
    before: str | None
    after: str


@dataclass(frozen=True)
class CommandEvent:
    """A command sent to the terminal; *log_name* is the case-relative log it writes."""

    id: str
    time: float
    command: str
    log_name: str | None = None
    origin: str = "menu"          # "menu" | "log" (reconstructed from a log header)
    menu: str | None = None       # opaque key of the FoDE menu action that sent it


@dataclass(frozen=True)
class NoteEvent:
    """A teacher's note."""

    id: str
    time: float
    text: str


@dataclass(frozen=True)
class OutsideEditEvent:
    """A change to a tracked file that neither FoDE nor a recorded command made.

    *after* None means the file was deleted. *since* is the time of the event
    before it: the change happened somewhere between *since* and *time*.
    """

    id: str
    time: float
    rel_path: str
    before: str | None
    after: str | None
    mtime: float | None
    since: float


@dataclass(frozen=True)
class CommandOutputEvent:
    """A file change attributed to the recorded command *command_id*.

    *after* (None: deleted) is kept only so a resumed recording knows the
    file's last-known text.
    """

    id: str
    time: float
    rel_path: str
    command_id: str
    after: str | None = None


@dataclass(frozen=True)
class ShotEvent:
    """A picture (*kind* ``"tree"`` or ``"view"``) of the step made by event *target_id*.

    *file* is the name inside ``shots/``. A later shot of the same target and
    kind replaces an earlier one.
    """

    id: str
    time: float
    target_id: str
    kind: str
    file: str


@dataclass(frozen=True)
class ActionEvent:
    """A FoDE operation that writes files itself (not through Save) begins.

    *kind* and *params* are opaque to this layer (the UI decides them); *params*
    must be JSON-able.
    """

    id: str
    time: float
    kind: str
    params: dict[str, Any]


@dataclass(frozen=True)
class ActionEndEvent:
    """The action *action_id* is over; its file changes were recorded before this."""

    id: str
    time: float
    action_id: str


@dataclass(frozen=True)
class ActionOutputEvent:
    """A case file the action *action_id* changed (None: absent before / after)."""

    id: str
    time: float
    action_id: str
    rel_path: str
    before: str | None
    after: str | None


@dataclass(frozen=True)
class ArtifactEvent:
    """A file an action saved outside the case, copied to ``artifacts/``.

    *kind* is ``"image"`` or ``"file"``; *file* the name inside ``artifacts/``;
    *original* the path the user saved to.
    """

    id: str
    time: float
    action_id: str
    kind: str
    file: str
    original: str


@dataclass(frozen=True)
class CaseSwitchEvent:
    """The recording followed the teacher into another case.

    *via* is ``"duplicate"``, ``"save_as"``, ``"open"`` or ``"moved"``;
    *from_dir* and *to_dir* are absolute. The event is written to the log
    that now lives in *to_dir*.
    """

    id: str
    time: float
    via: str
    from_dir: str
    to_dir: str
    # The new case's files as they were at the switch are kept in
    # ``baselines/<id>/`` (see _layout.py): a resumed recording compares with
    # them, not with the old case. False in logs written before that existed.
    baseline: bool = False


@dataclass(frozen=True)
class ViewEvent:
    """A FoDE operation that only shows something (*kind*, e.g. ``"log_summary"``).

    *params* is opaque JSON, the UI's.
    """

    id: str
    time: float
    kind: str
    params: dict[str, Any]


@dataclass(frozen=True)
class CommandResultEvent:
    """How command *command_id* ended, read from its log before the log could change.

    Written when the same log is about to be overwritten by a later command,
    or before the recording moves to another case (whose logs are others);
    otherwise the guide reads the log itself when it is generated.
    """

    id: str
    time: float
    command_id: str
    result: str
    # The start time in the log's header (epoch seconds) of the run this result
    # is for: a later start time in the same log is a run typed by hand.
    started: float | None = None


Event = (
    SaveEvent | CommandEvent | NoteEvent | OutsideEditEvent | CommandOutputEvent | ShotEvent
    | ActionEvent | ActionEndEvent | ActionOutputEvent | ArtifactEvent | CaseSwitchEvent
    | ViewEvent | CommandResultEvent
)

_TYPES: dict[str, type] = {
    "save": SaveEvent,
    "command": CommandEvent,
    "note": NoteEvent,
    "outside": OutsideEditEvent,
    "output": CommandOutputEvent,
    "shot": ShotEvent,
    "action": ActionEvent,
    "action_end": ActionEndEvent,
    "action_output": ActionOutputEvent,
    "artifact": ArtifactEvent,
    "case_switch": CaseSwitchEvent,
    "view": ViewEvent,
    "result": CommandResultEvent,
}
_NAMES = {cls: name for name, cls in _TYPES.items()}


def encode(event: Event) -> str:
    """The event as one JSON line (no newline)."""
    data: dict[str, Any] = {"type": _NAMES[type(event)], **asdict(event)}
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def decode(obj: object) -> Event | None:
    """The event a parsed JSON object describes, or None when it is not one."""
    if not isinstance(obj, dict):
        return None
    cls = _TYPES.get(obj.get("type", ""))
    if cls is None:
        return None
    fields = {k: v for k, v in obj.items() if k != "type"}
    try:
        return cls(**fields)
    except TypeError:
        return None


@dataclass(frozen=True)
class LessonLog:
    """What ``events.jsonl`` holds: the meta line, the events, the recording windows."""

    meta: dict[str, Any]
    events: tuple[Event, ...]
    # (start, end) spans during which FoDE was recording; end None = still open.
    windows: tuple[tuple[float, float | None], ...]


def parse_log(text: str) -> LessonLog:
    """Parse the text of ``events.jsonl``."""
    meta: dict[str, Any] = {}
    events: list[Event] = []
    windows: list[tuple[float, float | None]] = []
    for line in text.splitlines():
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        kind = obj.get("type")
        when = obj.get("time")
        if kind == "meta":
            meta = obj
            if isinstance(obj.get("started"), (int, float)):
                windows.append((float(obj["started"]), None))
        elif kind == "resume" and isinstance(when, (int, float)):
            windows.append((float(when), None))
        elif kind == "stop" and isinstance(when, (int, float)):
            if windows and windows[-1][1] is None:
                windows[-1] = (windows[-1][0], float(when))
        else:
            event = decode(obj)
            if event is not None:
                events.append(event)
    return LessonLog(meta, tuple(events), tuple(windows))
