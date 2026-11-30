# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""``LessonRecorder``: the append-only record of a lesson, under ``<case>/.fode-lesson/``."""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import time
from collections.abc import Callable, Iterator
from typing import Any

from foam.utils import is_log_filename, read_foam_file
from services import case_paths
from services.allrun_create import read_log_header
from services.case_loader import list_case_files

from ._events import (
    SCHEMA_VERSION,
    ActionEndEvent,
    ActionEvent,
    ActionOutputEvent,
    ArtifactEvent,
    CaseSwitchEvent,
    CommandEvent,
    CommandOutputEvent,
    CommandResultEvent,
    Event,
    NoteEvent,
    OutsideEditEvent,
    SaveEvent,
    ShotEvent,
    ViewEvent,
    encode,
    parse_log,
)
from ._layout import (
    ARTIFACTS_DIR,
    BASELINE_FILES,
    BASELINE_UNTRACKED,
    EVENTS_FILE,
    LESSON_DIR,
    SHOTS_DIR,
    START_DIR,
    baseline_dir,
)
from ._layout import lesson_dir as layout_dir
from ._steps import RESULT_DONE, RESULT_FAILED, RESULT_UNKNOWN, default_step_state, log_command

SWITCH_VIAS = ("duplicate", "save_as", "open", "moved")
_MOVING = LESSON_DIR + ".moving"
MAX_ARTIFACT_BYTES = 50 * 1024 * 1024
MAX_TRACKED_BYTES = 1024 * 1024

# What each event does to the recorder's state, in one place: _observe applies
# them both while recording (_append) and while replaying a log on resume, so
# the two cannot drift apart.
# Events that are a step at the time they happen; an outside edit's `since`
# is the latest of these. (A detected change is no step of its own.)
_TIMED_EVENTS = (SaveEvent, CommandEvent, NoteEvent, ActionEndEvent, CaseSwitchEvent)
# Events after which record_view's dedupe starts afresh.
_VIEW_RESET_EVENTS = (
    SaveEvent, CommandEvent, NoteEvent, OutsideEditEvent, ActionEvent, CaseSwitchEvent,
)
# Events that carry a file's new text (`rel_path`, `after`).
_FILE_TEXT_EVENTS = (SaveEvent, OutsideEditEvent, CommandOutputEvent, ActionOutputEvent)

# A log header's clock has whole seconds, and a run starts a moment after the
# command is sent: start times this close are the same moment.
_CLOCK_SLACK = 2.0

# `| tee [-a] log.X`, `> log.X`, `>> log.X`, with optional quotes and "./".
_LOG_RE = re.compile(r"""(?:\btee\s+(?:-a\s+)?|>>?\s*)['"]?(?:\./)?(log\.[^\s'"|;&<>]+)""")


class LessonWriteRefused(OSError):
    """A write the lesson would make lies outside the case (symlink, ``..``)."""


def command_log_name(command: str) -> str | None:
    """The ``log.*`` file *command* writes (``| tee``, ``>``, the background form), or None."""
    m = _LOG_RE.search(command)
    return m.group(1) if m else None


def _read(path: str) -> str | None:
    try:
        return read_foam_file(path)
    except OSError:
        return None


def _mtime(path: str) -> float | None:
    try:
        return os.stat(path).st_mtime
    except OSError:
        return None


class LessonRecorder:
    """Records a lesson on one case.

    Create with :meth:`start`. The UI reads a file's disk text before
    writing it and calls :meth:`record_save` once the write succeeded,
    :meth:`record_command` when it sends a command, :meth:`record_note`, and
    :meth:`stop`. Every write into the case is checked with ``services/
    case_paths``; a refused one raises :class:`LessonWriteRefused`.
    """

    def __init__(
        self,
        case_dir: str,
        *,
        now: Callable[[], float] = time.time,
        read_text: Callable[[str], str | None] = _read,
        mtime_of: Callable[[str], float | None] = _mtime,
    ) -> None:
        self.case_dir = os.path.abspath(case_dir)
        self._now = now
        self._read = read_text
        self._mtime = mtime_of
        self._last: dict[str, str | None] = {}      # rel path -> last-known text
        self._commands: list[CommandEvent] = []
        self._cmd_checked = 0       # commands before this index were seen by a check
        self._last_time = 0.0       # time of the latest event
        self._counter = 0
        self._untracked: set[str] = set()
        self._open_action: str | None = None
        self._last_view: tuple[str, dict[str, Any]] | None = None
        self._captured: set[str] = set()   # commands whose result is already recorded
        # command id -> start time of its run as its log's header gives it,
        # how a later run of the same log (typed by hand) is told apart
        self._run_started: dict[str, float] = {}
        self._step_state: Callable[[str, str | None], str] = default_step_state

    # ── lifecycle ────────────────────────────────────────────────────────────

    @staticmethod
    def lesson_dir(case_dir: str) -> str:
        return layout_dir(os.path.abspath(case_dir))

    @staticmethod
    def exists(case_dir: str) -> bool:
        return os.path.isfile(os.path.join(LessonRecorder.lesson_dir(case_dir), EVENTS_FILE))

    @classmethod
    def start(
        cls,
        case_dir: str,
        variable: str,
        root: str,
        *,
        resume: bool,
        fork: str | None = None,
        now: Callable[[], float] = time.time,
        read_text: Callable[[str], str | None] = _read,
        mtime_of: Callable[[str], float | None] = _mtime,
    ) -> LessonRecorder:
        """Begin recording; *resume* continues the earlier recording, else it is wiped."""
        rec = cls(case_dir, now=now, read_text=read_text, mtime_of=mtime_of)
        if resume and cls.exists(case_dir):
            rec._replay()
            rec._append_raw({"type": "resume", "time": now()})
            rec._cmd_checked = len(rec._commands)
            rec.check_outside()
        else:
            rec._begin(variable, root, fork)
        return rec

    def _guard(self, path: str) -> None:
        if not case_paths.writable(path, self.case_dir):
            raise LessonWriteRefused(f"outside the case: {path}")

    def _begin(self, variable: str, root: str, fork: str | None) -> None:
        d = self.lesson_dir(self.case_dir)
        if os.path.lexists(d):
            if not case_paths.removable_tree(d, self.case_dir):
                raise LessonWriteRefused(f"cannot clear {d}")
            shutil.rmtree(d)
        copies, untracked = self._scan()
        self._write_texts(os.path.join(d, START_DIR), copies)
        self._last, self._untracked = copies, untracked
        started = self._now()
        self._last_time = started
        self._append_raw({
            "type": "meta", "version": SCHEMA_VERSION, "variable": variable, "root": root,
            "started": started, "fork": fork, "untracked": sorted(untracked),
        })

    def _write_texts(self, directory: str, texts: dict[str, str | None]) -> None:
        """Write each case-relative file of *texts* under *directory* (new files only)."""
        for rel, text in texts.items():
            if text is None:
                continue            # (a scan never yields one; _last's type allows it)
            target = os.path.join(directory, rel)
            self._guard(target)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "x", encoding="utf-8") as fh:
                fh.write(text)

    def _read_texts(self, directory: str) -> dict[str, str | None]:
        """The files under *directory*, by path relative to it (what _write_texts wrote)."""
        texts: dict[str, str | None] = {}
        for dirpath, _dirs, files in os.walk(directory):
            for name in files:
                full = os.path.join(dirpath, name)
                text = self._read(full)
                if text is not None:
                    texts[os.path.relpath(full, directory)] = text
        return texts

    def _write_baseline(
        self, event_id: str, texts: dict[str, str | None], untracked: set[str]
    ) -> None:
        d = baseline_dir(self.case_dir, event_id)
        if os.path.lexists(d):          # left by an attempt that failed
            if not case_paths.removable_tree(d, self.case_dir):
                raise LessonWriteRefused(f"cannot clear {d}")
            shutil.rmtree(d)
        self._write_texts(os.path.join(d, BASELINE_FILES), texts)
        target = os.path.join(d, BASELINE_UNTRACKED)
        self._guard(target)
        os.makedirs(d, exist_ok=True)
        with open(target, "x", encoding="utf-8") as fh:
            json.dump(sorted(untracked), fh)

    def _load_baseline(self, event_id: str) -> None:
        """Take the files kept at case switch *event_id* as the last-known texts."""
        d = baseline_dir(self.case_dir, event_id)
        files = os.path.join(d, BASELINE_FILES)
        if not os.path.isdir(files):
            return      # removed by hand: the old case's texts are all there is
        self._last = self._read_texts(files)
        try:
            untracked = json.loads(self._read(os.path.join(d, BASELINE_UNTRACKED)) or "[]")
        except ValueError:
            untracked = []
        self._untracked = {str(u) for u in untracked} if isinstance(untracked, list) else set()

    def _replay(self) -> None:
        d = self.lesson_dir(self.case_dir)
        self._last = self._read_texts(os.path.join(d, START_DIR))
        text = self._read(os.path.join(d, EVENTS_FILE)) or ""
        log = parse_log(text)
        self._untracked = set(log.meta.get("untracked", []))
        for ev in log.events:
            self._observe(ev)

    def _capture_results(self, log_name: str | None = None) -> None:
        """Record how earlier commands ended while their logs still say so.

        With *log_name*, only the commands that wrote that log (a new command
        is about to overwrite it); without, every command not yet captured
        (the recording is leaving this case and its logs).
        """
        for cmd in self._commands:
            if cmd.id in self._captured or not cmd.log_name:
                continue
            if log_name is not None and os.path.normpath(cmd.log_name) != os.path.normpath(log_name):
                continue
            result = self._step_state(self.case_dir, cmd.log_name)
            self._append(CommandResultEvent(
                self._next_id(), self._now(), cmd.id, result, self._log_started(cmd.log_name),
            ))

    def _log_started(self, log_name: str) -> float | None:
        """The start time in *log_name*'s header, as epoch seconds; None when unreadable."""
        header = read_log_header(self.case_dir, log_name)
        if header is None or header.started is None:
            return None
        return header.started.timestamp()

    def _check_reruns(self) -> None:
        """Record runs of a recorded command's log that FoDE did not send (typed by hand).

        For the latest command writing each log: a run whose start time is
        later than the one first seen for it is a new run, recorded as a
        command of origin ``"log"`` at that start time; the result of the run
        it replaced is kept first if it was already over (else unknown).
        Seen only at the next check -- a log holds its last run only, so two
        runs typed between checks are one step.
        """
        latest: dict[str, CommandEvent] = {}
        for cmd in self._commands:
            if cmd.log_name:
                latest[os.path.normpath(cmd.log_name)] = cmd
        for log_name, cmd in latest.items():
            header = read_log_header(self.case_dir, log_name)
            if header is None or header.started is None:
                continue
            started = header.started.timestamp()
            if started < cmd.time - _CLOCK_SLACK:
                continue        # the log is still an earlier run's: this one has not begun
            known = self._run_started.setdefault(cmd.id, started)
            if started > known + _CLOCK_SLACK:
                if cmd.id not in self._captured:
                    self._append(CommandResultEvent(
                        self._next_id(), self._now(), cmd.id, RESULT_UNKNOWN, known,
                    ))
                rerun = CommandEvent(
                    self._next_id(), started, log_command(header), log_name, "log",
                )
                self._append(rerun)
                self._run_started[rerun.id] = started
            elif cmd.id not in self._captured:
                # Kept as soon as the run is over, so a later run cannot overwrite it.
                result = self._step_state(self.case_dir, log_name)
                if result in (RESULT_DONE, RESULT_FAILED):
                    self._append(CommandResultEvent(
                        self._next_id(), self._now(), cmd.id, result, started,
                    ))

    def stop(self) -> list[Event]:
        """Attribute any last change, then close the recording window."""
        found = self.check_outside()
        self._append_raw({"type": "stop", "time": self._now()})
        return found

    # ── writing ──────────────────────────────────────────────────────────────

    def _append_raw(self, obj: dict[str, object]) -> None:
        path = os.path.join(self.lesson_dir(self.case_dir), EVENTS_FILE)
        self._guard(path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
            fh.flush()

    def _append(self, event: Event) -> None:
        path = os.path.join(self.lesson_dir(self.case_dir), EVENTS_FILE)
        self._guard(path)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(encode(event) + "\n")
            fh.flush()
        self._observe(event)

    def _observe(self, event: Event) -> None:
        """Bring the recorder's state up to *event*: the one place it changes.

        Called for each event written and each event replayed on resume, so a
        resumed recorder is in the state the live one was.
        """
        self._counter = max(self._counter, _number(event.id))
        if isinstance(event, _TIMED_EVENTS):
            # max: a run found typed by hand is dated back to when it started
            self._last_time = max(self._last_time, event.time)
        if isinstance(event, ViewEvent):
            self._last_view = (event.kind, event.params)      # record_view's dedupe
        elif isinstance(event, _VIEW_RESET_EVENTS):
            self._last_view = None
        if isinstance(event, _FILE_TEXT_EVENTS):
            self._last[event.rel_path] = event.after
        elif isinstance(event, CommandEvent):
            self._commands.append(event)
        elif isinstance(event, CommandResultEvent):
            self._captured.add(event.command_id)
            if event.started is not None:
                self._run_started.setdefault(event.command_id, event.started)
        elif isinstance(event, CaseSwitchEvent) and event.baseline:
            self._load_baseline(event.id)

    def _next_id(self) -> str:
        self._counter += 1
        return f"e{self._counter}"

    def _rel(self, abs_path: str) -> str | None:
        """Case-relative path of *abs_path*, or None when it lies outside the case."""
        rel = os.path.relpath(os.path.abspath(abs_path), self.case_dir)
        if rel == "." or rel.startswith(".."):
            return None
        first = rel.split(os.sep, 1)[0]
        if first == LESSON_DIR:
            return None
        return rel

    # ── recording ────────────────────────────────────────────────────────────

    def record_save(self, abs_path: str, before_on_disk: str | None, after: str) -> str | None:
        """Record a save of *abs_path*, written with *after*. Returns the event id.

        Call it after the write succeeded; *before_on_disk* is the text the
        file had just before it, read by the caller -- the disk no longer
        holds it.

        None when the file is outside the case, too large to track, or the
        text does not change. A change made outside FoDE since the last event
        is recorded first (see :meth:`check_outside`).
        """
        rel = self._rel(abs_path)
        if rel is None or rel in self._untracked or is_log_filename(os.path.basename(rel)):
            return None
        if len(after.encode("utf-8", errors="replace")) > MAX_TRACKED_BYTES:
            return None     # as for a file that is over the cap at Start
        self.check_outside(override={rel: before_on_disk})
        if before_on_disk == after:
            self._last[rel] = after
            return None
        event = SaveEvent(self._next_id(), self._now(), rel, before_on_disk, after)
        self._append(event)
        return event.id

    def record_command(
        self,
        command: str,
        *,
        origin: str = "menu",
        log_name: str | None = None,
        menu: str | None = None,
    ) -> str:
        """Record a command sent to the terminal; its log is read from the text.

        *menu* is an opaque key naming the FoDE menu action that sent it.
        """
        self.check_outside()
        log_name = log_name or command_log_name(command)
        if log_name:
            self._capture_results(log_name)     # this command is about to overwrite it
        event = CommandEvent(
            self._next_id(), self._now(), command, log_name, origin, menu,
        )
        self._append(event)
        self._cmd_checked = len(self._commands) - 1   # this one is yet to be checked
        return event.id

    def record_note(self, text: str) -> str:
        self.check_outside()
        event = NoteEvent(self._next_id(), self._now(), text)
        self._append(event)
        return event.id

    def record_view(self, kind: str, params: dict[str, Any]) -> str | None:
        """Record that FoDE showed something (*kind*, e.g. ``"log_summary"``); the event id.

        None, recording nothing, when the latest step-making event is already
        a view of the same *kind* and *params* (a dialog refreshing itself).
        """
        self.check_outside()
        if self._last_view == (kind, params):
            return None
        event = ViewEvent(self._next_id(), self._now(), kind, params)
        self._append(event)
        return event.id

    def new_shot_path(self, target_id: str, kind: str) -> str:
        """Where the UI should write the PNG of *kind* for the step *target_id*."""
        directory = os.path.join(self.lesson_dir(self.case_dir), SHOTS_DIR)
        path = os.path.join(directory, f"{target_id}-{kind}.png")
        self._guard(path)
        os.makedirs(directory, exist_ok=True)
        return path

    def attach_shot(self, target_id: str, kind: str, path: str) -> None:
        """Record that *path* (from :meth:`new_shot_path`) shows step *target_id*."""
        name = os.path.basename(path)
        self._append(ShotEvent(self._next_id(), self._now(), target_id, kind, name))

    # ── actions: FoDE operations that write files themselves ─────────────────

    def begin_action(self, kind: str, params: dict[str, Any]) -> str:
        """Open an action; earlier outside edits are recorded first, as their own steps.

        Actions do not nest: one open while another is would split the outer
        one's changes, so it raises instead (the UI reports it and carries on).
        """
        if self._open_action is not None:
            raise RuntimeError("a lesson action is already open")
        self.check_outside()
        event = ActionEvent(self._next_id(), self._now(), kind, params)
        self._append(event)
        self._open_action = event.id
        return event.id

    def end_action(self, action_id: str) -> list[Event]:
        """Record every file that now differs from its last-known text as this action's output."""
        if self._open_action == action_id:
            self._open_action = None
        found: list[Event] = []
        for rel in self._candidates():
            disk = self._read(os.path.join(self.case_dir, rel))
            known = self._last.get(rel)
            if disk == known:
                continue
            event = ActionOutputEvent(self._next_id(), self._now(), action_id, rel, known, disk)
            self._append(event)
            found.append(event)
        self._append(ActionEndEvent(self._next_id(), self._now(), action_id))
        return found

    @contextlib.contextmanager
    def action(self, kind: str, params: dict[str, Any]) -> Iterator[str]:
        """``begin_action`` / ``end_action`` around a block, ending even when it raises."""
        action_id = self.begin_action(kind, params)
        try:
            yield action_id
        finally:
            self.end_action(action_id)

    def attach_artifact(self, action_id: str, src_path: str, kind: str) -> str | None:
        """Copy *src_path* (anywhere) into ``artifacts/``; the stored name, or None.

        None when the source is missing or larger than ``MAX_ARTIFACT_BYTES``.
        *kind* is ``"image"`` or ``"file"``.
        """
        try:
            if os.path.getsize(src_path) > MAX_ARTIFACT_BYTES:
                return None
            fh = open(src_path, "rb")
        except OSError:
            return None
        with fh:
            directory = os.path.join(self.lesson_dir(self.case_dir), ARTIFACTS_DIR)
            base = os.path.basename(src_path).replace(os.sep, "_") or "file"
            stem, ext = os.path.splitext(f"{action_id}-{base}")
            name, k = stem + ext, 1
            while os.path.lexists(os.path.join(directory, name)):
                k += 1
                name = f"{stem}-{k}{ext}"
            target = os.path.join(directory, name)
            self._guard(target)
            os.makedirs(directory, exist_ok=True)
            with open(target, "xb") as out:
                shutil.copyfileobj(fh, out)
        self._append(ArtifactEvent(
            self._next_id(), self._now(), action_id, kind, name, os.path.abspath(src_path)
        ))
        return name

    # ── following the teacher into another case ──────────────────────────────

    def move_to(
        self, new_case_dir: str, *, via: str, source_dir: str | None = None
    ) -> LessonRecorder:
        """Carry the recording into *new_case_dir*; the recorder bound to it.

        *via* is ``"duplicate"``, ``"save_as"``, ``"open"`` (an unrelated case)
        or ``"moved"`` (this case's folder was moved or renamed, ``.fode-lesson``
        with it, so nothing is copied and the old folder is not read). A
        ``CaseSwitchEvent`` (*from_dir*: *source_dir*, default this case) is
        appended to the copy, and the old directory is removed last -- so a
        refusal (:class:`LessonWriteRefused`) at any step before leaves the old
        recording as it was.
        A ``.fode-lesson`` already in the new case is replaced when it is a
        stale copy of this recording (same ``started``), else refused. The
        files of the new case become the baseline: none of their differences
        from the old case is an outside edit. They are kept in
        ``baselines/<event id>/`` (except for ``"moved"``: the same files), so a
        recording resumed later compares with them too.
        """
        if via not in SWITCH_VIAS:
            raise ValueError(f"unknown via: {via!r}")
        new = os.path.abspath(new_case_dir)
        if via != "moved":
            if self._open_action is not None:
                self.end_action(self._open_action)
            self.check_outside()
            self._capture_results()     # the new case's logs are not these commands'
            self._transplant(new)
        dest = LessonRecorder(new, now=self._now, read_text=self._read, mtime_of=self._mtime)
        dest._step_state = self._step_state
        dest._replay()
        baseline = via != "moved"
        event_id = dest._next_id()
        try:
            if baseline:
                texts, untracked = dest._scan()
                dest._write_baseline(event_id, texts, untracked)
            # Its _observe takes the baseline as the last-known texts.
            dest._append(CaseSwitchEvent(
                event_id, dest._now(), via, os.path.abspath(source_dir or self.case_dir), new,
                baseline,
            ))
        except OSError as exc:
            if baseline:        # the copy is incomplete; the old recording is intact
                shutil.rmtree(dest.lesson_dir(new), ignore_errors=True)
            if isinstance(exc, LessonWriteRefused):
                raise
            raise LessonWriteRefused(str(exc)) from exc
        if not baseline:
            dest._rebase()
        if via != "moved":
            # Last, once the new case holds the whole recording and its switch.
            shutil.rmtree(self.lesson_dir(self.case_dir), ignore_errors=True)
        return dest

    def _transplant(self, new: str) -> None:
        """Copy this recording's directory into the case *new* (the original stays)."""
        old = self.lesson_dir(self.case_dir)
        final = self.lesson_dir(new)
        tmp = os.path.join(new, _MOVING)
        if new == self.case_dir:
            raise LessonWriteRefused("the recording is already in this case")
        if not case_paths.removable_tree(old, self.case_dir):
            raise LessonWriteRefused(f"cannot remove {old}")
        if not case_paths.creatable(tmp, new):
            raise LessonWriteRefused(f"cannot write into {new}")
        stale = os.path.lexists(final)
        if stale:
            theirs = parse_log(self._read(os.path.join(final, EVENTS_FILE)) or "").meta
            ours = parse_log(self._read(os.path.join(old, EVENTS_FILE)) or "").meta
            if theirs.get("started") is None or theirs.get("started") != ours.get("started"):
                raise LessonWriteRefused("another recording is in that case")
            if not case_paths.removable_tree(final, new):
                raise LessonWriteRefused(f"cannot replace {final}")
        try:
            shutil.copytree(old, tmp, symlinks=True)
            if stale:
                shutil.rmtree(final)
            os.rename(tmp, final)
        except OSError as exc:
            if os.path.lexists(tmp) and case_paths.removable_tree(tmp, new):
                shutil.rmtree(tmp, ignore_errors=True)
            raise LessonWriteRefused(str(exc)) from exc

    def _rebase(self) -> None:
        """Take the case's files as they are now as the baseline, recording nothing."""
        self._last, self._untracked = self._scan()

    # ── which files are tracked ──────────────────────────────────────────────

    def _listed(self) -> list[str]:
        """Case-relative paths of the listed files a recording may track (no logs)."""
        rels = []
        for path in list_case_files(self.case_dir):
            rel = self._rel(path)
            if rel is not None and not is_log_filename(os.path.basename(rel)):
                rels.append(rel)
        return rels

    def _too_big(self, rel: str) -> bool | None:
        """Over the size cap; None when the file is not there to measure."""
        try:
            return os.path.getsize(os.path.join(self.case_dir, rel)) > MAX_TRACKED_BYTES
        except OSError:
            return None

    def _scan(self) -> tuple[dict[str, str | None], set[str]]:
        """The listed files' texts as they are now, and the ones over the cap."""
        texts: dict[str, str | None] = {}
        big: set[str] = set()
        for rel in self._listed():
            size = self._too_big(rel)
            if size:
                big.add(rel)
            elif size is not None:
                text = self._read(os.path.join(self.case_dir, rel))
                if text is not None:
                    texts[rel] = text
        return texts, big

    # ── changes nobody told us about ─────────────────────────────────────────

    def _candidates(self) -> list[str]:
        """Case-relative paths worth comparing: everything tracked plus new listed files."""
        rels = set(self._last) | {r for r in self._listed() if r not in self._untracked}
        # The size cap applies to tracked files too: a 0/ field small at Start
        # that setFields rewrites as a million-cell list would otherwise go into
        # events.jsonl whole, and be read and compared on every check. A file
        # that is gone (None) is still compared, so its deletion is seen.
        return sorted(r for r in rels if not self._too_big(r))

    def _command_for(self, rel: str, mtime: float | None, fresh: list[CommandEvent]) -> CommandEvent | None:
        """The command that wrote *rel*: by a log's run window, else a log-less fresh one.

        Only files under a numeric time directory are ever attributed: a hand
        edit of ``system/`` or ``constant/`` during a long run would otherwise
        vanish into the solver's window. Over-flagging is the safer error.
        """
        if not _is_time_path(rel):
            return None
        if mtime is not None:
            best: CommandEvent | None = None
            for cmd in self._commands:
                if not cmd.log_name:
                    continue
                end = self._mtime(os.path.join(self.case_dir, cmd.log_name))
                if end is None:
                    end = float("inf")      # log not there (yet): treat the run as open
                if cmd.time <= mtime <= end and (best is None or cmd.time >= best.time):
                    best = cmd
            if best is not None:
                return best
        for cmd in reversed(fresh):
            if not cmd.log_name and (mtime is None or mtime >= cmd.time):
                return cmd
        return None

    def check_outside(self, override: dict[str, str | None] | None = None) -> list[Event]:
        """Compare disk with what is last known; record and return the differences.

        A difference in a file under a numeric time directory is a
        :class:`CommandOutputEvent` when it lies in a
        recorded command's run window (its log's lifetime) or a command
        without a log was sent since the last check; anything else (system/,
        constant/, scripts, or outside every window) is an
        :class:`OutsideEditEvent`. *override* gives the disk text of files
        whose file the caller has already read (a save about to overwrite it).
        """
        if self._open_action is not None:
            return []       # FoDE itself is writing; end_action attributes the files
        self._check_reruns()
        override = override or {}
        fresh = self._commands[self._cmd_checked:]
        found: list[Event] = []
        for rel in self._candidates():
            path = os.path.join(self.case_dir, rel)
            disk = override[rel] if rel in override else self._read(path)
            known = self._last.get(rel)
            if disk == known:
                continue
            mtime = self._mtime(path)
            cmd = self._command_for(rel, mtime, fresh)
            event: Event
            if cmd is not None:
                event = CommandOutputEvent(self._next_id(), self._now(), rel, cmd.id, disk)
            else:
                event = OutsideEditEvent(
                    self._next_id(), self._now(), rel, known, disk, mtime, self._last_time
                )
            self._append(event)
            found.append(event)
        self._cmd_checked = len(self._commands)
        return found


def _is_time_path(rel: str) -> bool:
    try:
        float(rel.split("/", 1)[0])
    except ValueError:
        return False
    return "/" in rel


def _number(event_id: str) -> int:
    try:
        return int(event_id.lstrip("e"))
    except ValueError:
        return 0

