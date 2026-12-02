# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Lesson Recording: record what a teacher does on a case, write a student guide.

Qt-free. This package holds data and codes only: every sentence of a guide
comes from the :class:`LessonWording` object the UI passes in
(``ui/lesson_text.py``, with ``tr()``), as with ``services/case_check.py``.

Storage -- ``<case>/.fode-lesson/`` (hidden, so the file list and the case
copier skip it):

* ``start/<rel path>`` -- the case's listed text files at Start (no ``log.*``,
  none over 1 MB; those are listed as ``untracked`` in the meta line).
* ``events.jsonl`` -- append-only, one JSON object per line, flushed per
  event. First line ``{"type": "meta", "version", "variable", "root",
  "started", "fork", "untracked"}``; ``resume``/``stop`` lines bracket the
  recording windows; then the events of ``_events.py``.
* ``shots/`` -- PNGs written by the UI.
* ``artifacts/`` -- copies of the images and files actions saved (``attach_artifact``).
* ``edits.json`` -- the Review Steps edits (``_edits.py``); the one file there that
  is rewritten, and never needed to read the log.

Every write goes through ``services/case_paths`` and raises
:class:`LessonWriteRefused` when refused.

Recording (``LessonRecorder``)
------------------------------
* ``LessonRecorder.exists(case_dir) -> bool``
* ``LessonRecorder.start(case_dir, variable, root, *, resume, fork=None,
  now=time.time, read_text=..., mtime_of=...) -> LessonRecorder`` -- not
  *resume* wipes ``.fode-lesson/`` and starts over; *resume* replays the log.
* ``rec.record_save(abs_path, before_on_disk, after) -> str | None`` -- call
  **after** the write succeeded, passing the text the file had on disk just
  *before* it (None if it did not exist), so a failed write leaves no step. Returns the
  event id, None for a file outside the case, a log, one over 1 MB, or an unchanged text.
* ``rec.record_command(command, *, origin="menu", log_name=None, menu=None)
  -> str`` -- the log is read from ``| tee [-a] log.X`` / ``> log.X`` (also
  the background form). *menu* is an opaque key of the FoDE menu action
  (``"run_tool:blockMesh"``, ``"run_solver"``, ``"post_process"``,
  ``"allrun"``, ``"restore_0"``); the UI decides the keys.
* ``rec.record_note(text) -> str``
* ``rec.new_shot_path(target_id, kind) -> str`` (kind ``"tree"``/``"view"``;
  the UI writes a PNG there) and ``rec.attach_shot(target_id, kind, path)``;
  *target_id* is the id ``record_*`` returned.
* Actions -- FoDE operations that write files themselves (not through Save):
  ``rec.begin_action(kind, params) -> id`` (records earlier outside edits
  first), ``rec.end_action(id) -> list[ActionOutputEvent]`` (every file that
  now differs from its last-known text becomes an output of the action; no
  outside/command attribution happens while an action is open),
  ``with rec.action(kind, params) as id:`` (ends even if the body raises) and
  ``rec.attach_artifact(id, src_path, kind) -> str | None`` (``kind``
  ``"image"``/``"file"``; copies *src_path*, from anywhere, into
  ``.fode-lesson/artifacts/<id>-<basename>``; None when missing or over 50 MB).
  *params* is opaque JSON; the expected shapes are
  ``add_function_object`` {template, name, values: {key: text} (only what
  the user changed), include_func}; ``plot_save_image`` / ``plot_export_script``
  / ``plot_export_data`` / ``plot_save_animation`` {cases, series: [{data_set,
  column, x_column, time, label}], title, x_label, y_label, x_log, y_log, size:
  [w, h], format}; ``plot_save_data_set`` {case, data_set, time, format};
  ``view_save_image`` {overlays}; ``create_allrun`` {scripts,
  steps}; ``file_op`` {op, files}; ``stop_background_run`` {}. Missing keys must
  not fail a wording.
* ``rec.check_outside() -> list[event]`` -- compares disk with the last known
  text of every tracked or newly listed file. A difference is a
  ``CommandOutputEvent`` only for a file under a numeric time directory
  (``0/``, ``0.5/``) that lies in a recorded command's run window
  (command time to its log's mtime) or a log-less command was sent since the
  last check, else an ``OutsideEditEvent``. Called by every ``record_*`` and
  ``stop``; the UI may also call it on a timer.
* ``rec.record_view(kind, params) -> str | None`` -- FoDE showed something
  (``ViewEvent``). None, recording nothing, when it repeats the latest
  step-making event's view (same kind and params). *params* is opaque JSON;
  expected shapes: ``log_summary`` {log: case-relative path, summary: str
  (already capped by the UI), advice: [str]}; ``check_case`` {findings:
  [{severity, location, text}], skipped: [str]}.
* ``rec.move_to(new_case_dir, *, via, source_dir=None) -> LessonRecorder`` --
  follow the teacher into another case; *via* ``"duplicate"``/``"save_as"``/
  ``"open"`` (an unrelated case)/``"moved"`` (this case's folder was moved
  or renamed, ``.fode-lesson`` with it: nothing is copied and the old
  folder is not read). Records outside edits in the old case, copies
  ``.fode-lesson`` into the new case (``.fode-lesson.moving``, then renamed),
  appends ``CaseSwitchEvent(id, time, via, from_dir, to_dir)`` (absolute
  dirs; *from_dir* is *source_dir* or the old case) and removes the old
  directory last. Any failure raises :class:`LessonWriteRefused` and leaves
  the old recording intact: an unwritable target (``case_paths``), or a
  *different* recording (other ``started``) already in the new case; a stale
  copy of this one (Save As copying hidden dirs) is replaced. The returned
  recorder is bound to the new case, replayed from the log, and **rebased**:
  the new case's files are the baseline and nothing in them is an outside
  edit. Commands and windows continue. The old recorder must be dropped.
* ``rec.stop() -> list[event]``
* ``command_log_name(command) -> str | None``

Guide
-----
* ``build_steps(case_dir, *, read_log_header=..., step_state=...) -> list[Step]``
  -- ``FileEditStep`` (``code "file_edit"``; changes ``ValueChange`` /
  ``BlockChange`` / ``TextDiff`` / ``FileCreated`` / ``FileDeleted``;
  ``outside``/``since`` for edits made outside FoDE), ``CommandStep``
  (``"command"``; ``result`` one of the ``RESULT_*`` codes, ``origin``
  ``"menu"``/``"log"``, ``menu``, ``wrote_files``), ``NoteStep`` (``"note"``),
  ``CaseSwitchStep`` (``"case_switch"``; ``via``, ``from_dir``, ``to_dir``),
  ``ViewStep`` (``"view"``; ``kind``, ``params``; shots attach to the view
  event id), ``ActionStep`` (``"action"``; ``kind``, ``params``, ``file_changes`` as
  ``(rel path, changes)`` pairs, ``artifacts`` as ``ArtifactRef``; an action
  with neither is dropped). Each
  carries ``event_id``, ``time`` and ``shots``.
* ``PathMasker(variable, root, home)``: ``mask``, ``leaks``;
  ``default_variable(case_dir, env) -> (name, root)``.
* ``render_markdown(steps, wording, masker, *, image_dir, case_name,
  style="fode", first_number=1) -> RenderResult(markdown, images, leaks, sections)``. Style ``"fode"``
  words an action as a FoDE operation (``action_lines``, pictures, a short
  file list, ``menu`` passed to ``run_command``); ``"openfoam"`` shows the
  file changes and commands in plain OpenFOAM terms, keeps image artifacts,
  and omits an action with neither; omitted steps take no number.
* ``lesson_masker(case_dir, *, home, env) -> PathMasker | None`` -- the
  masker the guide uses (the variable chosen at Start); None without a recording.
* ``generate_guide(case_dir, out_dir, wording, *, home, env, image_dir,
  allow_leaks, style="fode") -> GuideReport(steps, leak_steps, files, guide_path)``; raises
  :class:`GuideRefused` (``.code``) for an out_dir inside the case's own
  directories or inside ``.fode-lesson``.

Review Steps (``_edits.py``)
----------------------------
The teacher's edits live in ``.fode-lesson/edits.json``; the log is never
rewritten, so removing the file gives back the recording as made.

* ``LessonEdits`` -- ``order`` (step ids, None: time order), ``steps``
  (id -> ``StepEdit(hidden, title, comment, text, no_shots)``), ``merges``
  (first id -> later edits of the same file folded into it: one diff from
  the first's before to the last's after; edits that cancel out leave the
  guide), ``notes`` (``AddedNote(id, text, time)``, written in review).
* ``load_edits(case_dir)`` (lenient; empty when missing or unreadable),
  ``save_edits(case_dir, edits)`` (removes the file when empty; raises
  :class:`LessonWriteRefused`).
* ``review(steps, edits, case_dir) -> list[ReviewedStep(step, hidden,
  merged, empty, added)]`` -- every step, hidden ones included, in the
  edited order; a step the saved order does not know (recorded later) goes
  after its nearest earlier step in time. ``apply_edits`` keeps the ones
  ``in_guide``; ``next_same_file(reviewed, i)`` finds a merge partner.
* Every ``Step`` carries ``title`` (worded through ``custom_heading``) and
  ``comment`` (a paragraph after the body); ``generate_guide`` applies the
  saved edits. ``RenderResult.sections`` holds each step's masked Markdown
  and pictures, for a preview.

``LessonWording`` (in ``_render.py``) lists every sentence the guide needs.
A case switch is worded by ``case_switch_heading(n, via, from_name, to_name,
style)`` and ``case_switch_lines(via, from_dir, to_dir, style)``; a view by
``view_heading(n, kind, params, style)``, ``view_lines(kind, params, style)``
(paragraphs) and ``view_block(kind, params) -> str | None`` (raw text the
renderer puts in a fence, so the wording never builds one). Both kinds of step
are rendered in both styles.
"""
from __future__ import annotations

from ._edits import (
    AddedNote,
    LessonEdits,
    ReviewedStep,
    StepEdit,
    apply_edits,
    load_edits,
    next_same_file,
    review,
    save_edits,
)
from ._events import (
    ActionEndEvent,
    ActionEvent,
    ActionOutputEvent,
    ArtifactEvent,
    CaseSwitchEvent,
    CommandEvent,
    CommandOutputEvent,
    CommandResultEvent,
    Event,
    LessonLog,
    NoteEvent,
    OutsideEditEvent,
    SaveEvent,
    ShotEvent,
    ViewEvent,
    parse_log,
)
from ._guide import GuideRefused, GuideReport, generate_guide, guide_file_name, lesson_masker
from ._layout import LESSON_DIR
from ._paths import PathMasker, default_variable
from ._record import LessonRecorder, LessonWriteRefused, command_log_name
from ._render import LessonWording, RenderedStep, RenderResult, render_markdown
from ._steps import (
    RESULT_DONE,
    RESULT_FAILED,
    RESULT_INCOMPLETE,
    RESULT_RUNNING,
    RESULT_UNKNOWN,
    ActionStep,
    ArtifactRef,
    BlockChange,
    CaseSwitchStep,
    Change,
    CommandStep,
    FileCreated,
    FileDeleted,
    FileEditStep,
    NoteStep,
    ShotRef,
    Step,
    TextDiff,
    ValueChange,
    ViewStep,
    build_steps,
    diff_changes,
    read_lesson_log,
)

__all__ = [
    "LESSON_DIR", "AddedNote", "LessonEdits", "RenderedStep", "ReviewedStep", "StepEdit", "apply_edits",
    "lesson_masker", "load_edits", "next_same_file", "review", "save_edits",
    "ActionEndEvent", "ActionEvent", "ActionOutputEvent", "ActionStep", "ArtifactEvent",
    "ArtifactRef",
    "CaseSwitchEvent", "CaseSwitchStep", "ViewEvent", "ViewStep",
    "RESULT_DONE", "RESULT_FAILED", "RESULT_INCOMPLETE", "RESULT_RUNNING", "RESULT_UNKNOWN",
    "BlockChange", "Change", "CommandEvent", "CommandOutputEvent", "CommandResultEvent",
    "CommandStep", "Event",
    "FileCreated", "FileDeleted", "FileEditStep", "GuideRefused", "GuideReport", "LessonLog",
    "LessonRecorder", "LessonWording", "LessonWriteRefused", "NoteEvent", "NoteStep",
    "OutsideEditEvent", "PathMasker", "RenderResult", "SaveEvent", "ShotEvent", "ShotRef",
    "Step", "TextDiff", "ValueChange", "build_steps", "command_log_name", "default_variable",
    "diff_changes", "generate_guide",
    "guide_file_name", "parse_log", "read_lesson_log", "render_markdown",
]
