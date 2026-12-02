# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Review Steps: the teacher's edits to a recorded lesson, kept beside the log.

The log (``events.jsonl``) is never rewritten. What the teacher changes in
Review Steps -- hidden steps, a new order, their own headings and comments,
a note reworded, screenshots left out, edits of one file merged, notes
added -- is stored in ``.fode-lesson/edits.json`` and applied to the steps
``build_steps`` makes, so throwing the edits away always gives back the
recording as made, and a recording continued later keeps them.

Everything is keyed by a step's ``event_id``. An id that no longer names a
step is ignored rather than refused: the file must never stop a guide being
written.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, replace
from typing import Any

from services import case_paths
from services.plot_output import write_atomically

from ._layout import edits_path, lesson_dir
from ._record import LessonWriteRefused
from ._steps import FileEditStep, NoteStep, Step, diff_changes

_VERSION = 1
ADDED_NOTE_PREFIX = "added-note-"


@dataclass
class StepEdit:
    """The teacher's changes to one step. The defaults change nothing."""

    hidden: bool = False
    title: str = ""                 # their own heading; "" keeps the worded one
    comment: str = ""               # a paragraph of theirs after the step
    text: str | None = None         # a note's text, replacing the recorded one
    no_shots: bool = False          # leave the screenshots out

    def is_default(self) -> bool:
        return self == StepEdit()


@dataclass
class AddedNote:
    """A note written in Review Steps rather than while recording."""

    id: str
    text: str
    time: float                     # sorts it among the steps when no order is saved


@dataclass
class LessonEdits:
    order: list[str] | None = None                       # step ids, None: time order
    steps: dict[str, StepEdit] = field(default_factory=dict)
    merges: dict[str, list[str]] = field(default_factory=dict)  # first id -> later ids
    notes: list[AddedNote] = field(default_factory=list)

    def edit(self, step_id: str) -> StepEdit:
        """The edit of *step_id*, created when it has none."""
        return self.steps.setdefault(step_id, StepEdit())

    def is_empty(self) -> bool:
        return (
            self.order is None and not self.merges and not self.notes
            and all(e.is_default() for e in self.steps.values())
        )

    def new_note_id(self) -> str:
        used = {n.id for n in self.notes}
        k = 1
        while f"{ADDED_NOTE_PREFIX}{k}" in used:
            k += 1
        return f"{ADDED_NOTE_PREFIX}{k}"

    def to_json(self) -> dict[str, Any]:
        steps = {
            sid: {k: v for k, v in vars(e).items() if v != getattr(StepEdit(), k)}
            for sid, e in self.steps.items() if not e.is_default()
        }
        out: dict[str, Any] = {"version": _VERSION, "steps": steps}
        if self.order is not None:
            out["order"] = list(self.order)
        if self.merges:
            out["merges"] = {k: list(v) for k, v in self.merges.items() if v}
        if self.notes:
            out["notes"] = [vars(n) for n in self.notes]
        return out

    @classmethod
    def from_json(cls, data: object) -> LessonEdits:
        """Lenient: anything malformed is skipped, never raised."""
        edits = cls()
        if not isinstance(data, dict):
            return edits
        order = data.get("order")
        if isinstance(order, list):
            edits.order = [str(i) for i in order if isinstance(i, str)]
        steps = data.get("steps")
        if isinstance(steps, dict):
            for sid, raw in steps.items():
                if not isinstance(raw, dict):
                    continue
                text = raw.get("text")
                edits.steps[str(sid)] = StepEdit(
                    hidden=bool(raw.get("hidden", False)),
                    title=str(raw.get("title") or ""),
                    comment=str(raw.get("comment") or ""),
                    text=text if isinstance(text, str) else None,
                    no_shots=bool(raw.get("no_shots", False)),
                )
        merges = data.get("merges")
        if isinstance(merges, dict):
            for first, later in merges.items():
                if isinstance(later, list):
                    ids = [str(i) for i in later if isinstance(i, str)]
                    if ids:
                        edits.merges[str(first)] = ids
        notes = data.get("notes")
        if isinstance(notes, list):
            for raw in notes:
                if not isinstance(raw, dict) or not isinstance(raw.get("id"), str):
                    continue
                try:
                    when = float(raw.get("time", 0.0))
                except (TypeError, ValueError):
                    when = 0.0
                edits.notes.append(AddedNote(id=raw["id"], text=str(raw.get("text") or ""), time=when))
        return edits


def load_edits(case_dir: str) -> LessonEdits:
    """The saved edits of *case_dir*'s recording; empty when there are none or they do not read."""
    try:
        with open(edits_path(case_dir), encoding="utf-8") as fh:
            return LessonEdits.from_json(json.load(fh))
    except (OSError, ValueError):
        return LessonEdits()


def save_edits(case_dir: str, edits: LessonEdits) -> None:
    """Write *edits* (or remove the file when they change nothing).

    Raises :class:`LessonWriteRefused` when the path is not the case's to
    write -- a case can plant a link at ``.fode-lesson``.
    """
    path = edits_path(case_dir)
    if not os.path.isdir(lesson_dir(case_dir)):
        raise LessonWriteRefused("no lesson recording in this case")
    if edits.is_empty():
        if os.path.lexists(path):
            if not case_paths.removable(path, case_dir):
                raise LessonWriteRefused(f"cannot remove {path}")
            os.remove(path)
        return
    if not case_paths.writable(path, case_dir):
        raise LessonWriteRefused(f"outside the case: {path}")
    write_atomically(path, json.dumps(edits.to_json(), ensure_ascii=False, indent=1) + "\n")


@dataclass(frozen=True)
class ReviewedStep:
    """A step as Review Steps shows it: edits applied, hidden ones included."""

    step: Step
    hidden: bool = False
    merged: tuple[str, ...] = ()     # ids of the later edits folded into this one
    empty: bool = False              # merged edits that cancel out: left out of the guide
    added: bool = False              # a note written in Review Steps

    @property
    def in_guide(self) -> bool:
        return not self.hidden and not self.empty


def _merge(anchor: FileEditStep, group: list[FileEditStep], case_dir: str) -> FileEditStep:
    """*group* (time order) as one edit, standing where *anchor* stands."""
    first, last = group[0], group[-1]
    changes = diff_changes(
        os.path.join(case_dir, first.rel_path), first.before_text, last.after_text
    )
    return replace(
        anchor, changes=changes, before_text=first.before_text, after_text=last.after_text,
        since=first.since,
        outside=all(s.outside for s in group),
        # The picture of the result, not of a half-way state.
        shots=next((s.shots for s in reversed(group) if s.shots), ()),
    )


def review(steps: list[Step], edits: LessonEdits, case_dir: str) -> list[ReviewedStep]:
    """*steps* (``build_steps``' order) with *edits* applied, hidden steps included."""
    notes = [
        NoteStep(event_id=n.id, time=n.time, text=n.text) for n in edits.notes
    ]
    timeline: list[Step] = sorted([*steps, *notes], key=lambda s: s.time)
    by_id: dict[str, Step] = {s.event_id: s for s in timeline}

    absorbed: set[str] = set()
    merged_into: dict[str, tuple[str, ...]] = {}
    for first_id, later in edits.merges.items():
        first = by_id.get(first_id)
        if not isinstance(first, FileEditStep) or first_id in absorbed:
            continue
        group = [first]
        for i in later:
            s = by_id.get(i)
            if isinstance(s, FileEditStep) and s.rel_path == first.rel_path and i not in absorbed:
                group.append(s)
        if len(group) > 1:
            ids = tuple(s.event_id for s in group[1:])
            group.sort(key=lambda s: s.time)
            by_id[first_id] = _merge(first, group, case_dir)
            absorbed.update(ids)
            merged_into[first_id] = ids

    sequence = [s.event_id for s in timeline if s.event_id not in absorbed]
    if edits.order is not None:
        placed = [i for i in dict.fromkeys(edits.order) if i in by_id and i not in absorbed]
        seen = set(placed)
        for k, sid in enumerate(sequence):
            if sid in seen:
                continue
            # A step the saved order does not know (recorded later): after its
            # nearest earlier step in time that is placed, else first.
            prev = next((p for p in reversed(sequence[:k]) if p in seen), None)
            placed.insert(placed.index(prev) + 1 if prev is not None else 0, sid)
            seen.add(sid)
        sequence = placed

    added_ids = {n.id for n in edits.notes}
    out: list[ReviewedStep] = []
    for sid in sequence:
        step = by_id[sid]
        e = edits.steps.get(sid, StepEdit())
        changes: dict[str, Any] = {"title": e.title.strip(), "comment": e.comment.strip()}
        if isinstance(step, NoteStep) and e.text is not None:
            changes["text"] = e.text
        if e.no_shots:
            changes["shots"] = ()
        step = replace(step, **changes)
        empty = isinstance(step, FileEditStep) and sid in merged_into and not step.changes
        out.append(ReviewedStep(
            step=step, hidden=e.hidden, merged=merged_into.get(sid, ()), empty=empty,
            added=sid in added_ids,
        ))
    return out


def apply_edits(steps: list[Step], edits: LessonEdits, case_dir: str) -> list[Step]:
    """The steps the guide shows: *edits* applied, hidden and cancelled-out steps left out."""
    return [r.step for r in review(steps, edits, case_dir) if r.in_guide]


def next_same_file(reviewed: list[ReviewedStep], index: int) -> int | None:
    """Index of the next edit of the same file after *reviewed[index]*, or None.

    Only a file edit can be merged, and only with a later edit of that file;
    steps in between stay where they are.
    """
    step = reviewed[index].step
    if not isinstance(step, FileEditStep):
        return None
    for k in range(index + 1, len(reviewed)):
        other = reviewed[k].step
        if isinstance(other, FileEditStep) and other.rel_path == step.rel_path:
            return k
    return None
