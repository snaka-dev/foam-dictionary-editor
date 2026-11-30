# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Case > Lesson Recording: record what a teacher does, write a student guide.

The recording and the guide are Qt-free (``services/lesson``) and the guide's
sentences live in ``ui/lesson_text.py``; this mixin is the glue: the menu
actions, the ``REC`` badge, the hooks in the save and command paths, and the
screenshots (the tree widget alone, never the window; the 3-D scene through
VTK, never ``QWidget.grab()``).

Every hook is a no-op unless ``self._lesson`` is set, and swallows what the
recorder raises into the status bar: a lesson must never break a save.
"""
from __future__ import annotations

import contextlib
import os
import re
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeVar

from PySide6.QtCore import QModelIndex, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from foam.parser import OpenFoamParser
from foam.utils import is_text_only, read_foam_file
from i18n import tr
from model.tree_model import FoamTreeModel
from services.lesson import (
    BlockChange,
    GuideRefused,
    LessonRecorder,
    LessonWriteRefused,
    ValueChange,
    build_steps,
    default_variable,
    diff_changes,
    generate_guide,
    guide_file_name,
    lesson_masker,
    load_edits,
    read_lesson_log,
)
from ui.app_state import LessonSwitch
from ui.dialogs.lesson_note_dialog import PICTURE_TREE, PICTURE_VIEW, LessonNoteDialog
from ui.dialogs.lesson_start_dialog import LessonStartDialog
from ui.layout_constants import STATUS_NORMAL, STATUS_WARNING
from ui.lesson_text import LessonText
from ui.viewer_dicts import drawn_data

if TYPE_CHECKING:
    from ui.dialogs.lesson_review_dialog import LessonReviewDialog
    from ui.mixins._protocol import MainWindowProtocol as _Base
else:
    _Base = object

# Pause before a picture is taken: the tree and the 3-D viewer refresh on the
# event-loop turns that follow a save.
_TREE_SHOT_DELAY_MS = 0
_VIEW_SHOT_DELAY_MS = 400

# Saved pictures a guide can embed; anything else is only named.
_IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".svg")

# What _lesson_before_write hands back: the path and the text the file had.
LessonPending = tuple[str, str | None]

_T = TypeVar("_T")


def _disk_text(path: str) -> str | None:
    try:
        return read_foam_file(path)
    except OSError:
        return None


def _index_for_key_path(model: FoamTreeModel, key_path: str) -> QModelIndex:
    """The deepest tree row named by a guide key path (``PISO.nCorrectors``, ``blocks.[0]``).

    Keys may themselves hold dots (``alpha.water``), so each step takes the
    longest row key that starts what is left. A path that cannot be followed
    to the end returns the deepest row it did reach (invalid when none).
    """
    rest = re.sub(r"\[\d+\]$", "", key_path)      # a list item: show the entry holding it
    index = QModelIndex()
    while rest:
        anon = re.match(r"\[(\d+)\](?:\.|$)", rest)
        best: tuple[int, QModelIndex] | None = None
        if anon:
            row = int(anon.group(1))
            if row < model.rowCount(index):
                best = (anon.end(), model.index(row, FoamTreeModel.COL_KEY, index))
        else:
            for row in range(model.rowCount(index)):
                child = model.index(row, FoamTreeModel.COL_KEY, index)
                key = str(model.data(child) or "")
                if key and (rest == key or rest.startswith(key + ".")) and (
                    best is None or len(key) + 1 > best[0]
                ):
                    best = (len(key) + 1, child)
        if best is None:
            break
        index = best[1]
        rest = rest[best[0]:]
    return index


class _LessonOpsMixin(_Base):
    # ── state shown in the UI ─────────────────────────────────────────────────

    def _lesson_update_actions(self) -> None:
        """Enable the menu items and show the badge for the current state."""
        recording = self._lesson is not None
        case_dir = self.state.current_case_dir
        enabled = {
            "start": bool(case_dir) and not recording,
            "note": recording,
            "stop": recording,
            "generate": case_dir is not None
            and not recording
            and LessonRecorder.exists(case_dir),
        }
        enabled["review"] = enabled["generate"]
        for name, action in self._lesson_actions.items():
            action.setEnabled(enabled[name])
        self._lesson_badge_action.setVisible(recording)
        title = tr("recording") if recording else ""
        if title != self._lesson_title:
            self._lesson_title = title
            self._update_window_title()

    def _lesson_report(self, error: BaseException) -> None:
        """Say on the status bar that the recorder failed; never raises."""
        try:
            self.statusBar().showMessage(
                tr("Lesson Recording: {e}").format(e=error), STATUS_WARNING
            )
        except Exception:
            pass

    def _lesson_try(self, call: Callable[[LessonRecorder], _T]) -> _T | None:
        """``call(recorder)`` while one runs; None when none does or it raised (reported)."""
        rec = self._lesson
        if rec is None:
            return None
        try:
            return call(rec)
        except Exception as e:
            self._lesson_report(e)
            return None

    # ── start / note / stop ───────────────────────────────────────────────────

    def _lesson_ask_existing(self) -> str | None:
        """``"continue"``, ``"restart"`` or None (cancel) for a case already holding a recording."""
        return self._choose(
            tr("Lesson Recording"),
            tr(
                "This case already has a lesson recording. Continue it, or start over? "
                "Starting over deletes the recorded steps and pictures (the .fode-lesson folder)."
            ),
            [
                ("continue", tr("Continue"), QMessageBox.ButtonRole.AcceptRole),
                ("restart", tr("Start Over"), QMessageBox.ButtonRole.DestructiveRole),
            ],
        )

    def _on_lesson_start(self) -> None:
        case_dir = self.state.current_case_dir
        if not case_dir or self._lesson is not None:
            return
        # Start Over would wipe the recording the window's edits belong to.
        if not self._lesson_close_review(cancellable=True):
            return
        resume = False
        variable, root = default_variable(case_dir, os.environ)
        if LessonRecorder.exists(case_dir):
            choice = self._lesson_ask_existing()
            if choice is None:
                return
            resume = choice == "continue"
        if not resume:
            dialog = LessonStartDialog(case_dir, variable, root, self)
            try:
                if not dialog.exec():
                    return
                variable, root = dialog.variable(), dialog.root()
            finally:
                dialog.deleteLater()
        try:
            self._lesson = LessonRecorder.start(case_dir, variable, root, resume=resume)
        except (LessonWriteRefused, OSError) as e:
            self._lesson = None
            self._error(tr("Lesson Recording"), tr("Could not start the recording.\n\n{e}").format(e=e))
            return
        self._lesson_update_actions()
        self.statusBar().showMessage(tr("Lesson recording started."), STATUS_NORMAL)

    def _on_lesson_add_note(self) -> None:
        if self._lesson is None:
            return
        dialog = LessonNoteDialog(
            self,
            view_enabled=self._lesson_view_available(),
            tree_enabled=self._lesson_tree_available(),
        )
        try:
            if not dialog.exec():
                return
            text, picture = dialog.note_text(), dialog.picture()
        finally:
            dialog.deleteLater()
        if not text:
            return
        event_id = self._lesson_try(lambda rec: rec.record_note(text))
        if event_id is None:
            return
        if picture == PICTURE_VIEW:
            self._lesson_take_view_shot(event_id)
        elif picture == PICTURE_TREE:
            self._lesson_take_tree_picture(event_id)
        self.statusBar().showMessage(tr("Note recorded."), STATUS_NORMAL)

    def _on_lesson_stop(self) -> None:
        self._lesson_stop()

    def _lesson_stop(self, *, announce: bool = True) -> None:
        """End the recording (a no-op when none is running)."""
        rec = self._lesson
        if rec is None:
            return
        self._lesson = None
        try:
            rec.stop()
        except Exception as e:
            self._lesson_report(e)
        self._lesson_update_actions()
        if announce:
            self.statusBar().showMessage(tr("Lesson recording stopped."), STATUS_NORMAL)

    # ── hooks ─────────────────────────────────────────────────────────────────

    def _lesson_before_write(self, path: str) -> LessonPending | None:
        """Call right before writing *path*: reads the text the file has now.

        Nothing is recorded yet -- a write that then fails must leave no step.
        The recorder compares this text with what it last knew, which is how an
        edit made outside FoDE just before the save is still told apart.
        """
        if self._lesson is None:
            return None
        try:
            return (path, _disk_text(path))
        except Exception as e:
            self._lesson_report(e)
            return None

    def _lesson_after_write(self, pending: LessonPending | None, path: str, text: str) -> None:
        """Call once the write succeeded: records the save, then its pictures."""
        if pending is None:
            return
        before = pending[1]
        event_id = self._lesson_try(lambda rec: rec.record_save(path, before, text))
        if event_id is None or path != self.state.current_file:
            return      # only the open file has a tree and a viewer to show
        try:
            QTimer.singleShot(
                _TREE_SHOT_DELAY_MS, lambda: self._lesson_take_tree_shot(event_id, path, before, text)
            )
            if self._lesson_view_changed(path, before, text):
                QTimer.singleShot(
                    _VIEW_SHOT_DELAY_MS, lambda: self._lesson_take_view_shot(event_id, path)
                )
        except Exception as e:
            self._lesson_report(e)

    def _lesson_record_command(self, command: str, menu: str | None = None) -> None:
        """Call where FoDE sends *command* to the terminal.

        No picture: the 3-D view shows dictionaries, not results, so one taken
        when the command is sent (or after it ends) would show nothing the
        file-edit steps' pictures do not.
        """
        self._lesson_try(lambda rec: rec.record_command(command, menu=menu))

    # ── actions: FoDE operations that write files themselves ──────────────────

    @contextlib.contextmanager
    def _lesson_action(self, kind: str, params: dict[str, Any]) -> Iterator[str | None]:
        """Wrap FoDE's *own writes* in a lesson action; yields its id, None when not recording.

        Open it only around the writes, never around a dialog the user sits
        in: while an action is open the recorder attributes every file change
        to it, so a hand edit made meanwhile would be hidden inside it. The
        body always runs; a recorder error goes to the status bar, and an
        exception of the body propagates after the action is closed.
        """
        rec = self._lesson
        cm = None
        action_id: str | None = None
        if rec is not None:
            try:
                cm = rec.action(kind, params)
                action_id = cm.__enter__()
            except Exception as e:
                cm, action_id = None, None
                self._lesson_report(e)
        try:
            yield action_id
        except BaseException:
            self._lesson_close_action(cm, sys.exc_info())
            raise
        else:
            self._lesson_close_action(cm, (None, None, None))

    def _lesson_close_action(self, cm: Any, exc_info: Any) -> None:
        if cm is None:
            return
        try:
            cm.__exit__(*exc_info)
        except Exception as e:
            if e is not exc_info[1]:
                self._lesson_report(e)

    def _lesson_rel(self, path: str | Path) -> str:
        """*path* relative to the open case (the path itself when it lies outside)."""
        rel = self._case_relative(path)
        return str(rel) if rel is not None else str(path)

    def _lesson_attach_artifact(self, action_id: str | None, path: str, kind: str) -> None:
        if action_id is not None:
            self._lesson_try(lambda rec: rec.attach_artifact(action_id, path, kind))

    def _lesson_record_file_saved(self, kind: str, path: str, params: dict[str, Any]) -> None:
        """A saved image/script/data file that is not in the case (Plot Results, the 3-D view).

        One action holding the settings and a copy of the file; an image
        (png, jpeg, gif, svg) is embedded in the guide, anything else is
        named. A saved folder of PNG frames contributes its first frame.
        """
        if self._lesson is None:
            return
        if os.path.isdir(path):
            try:
                frames = sorted(f for f in os.listdir(path) if f.lower().endswith(".png"))
            except OSError as e:
                # Reached from Plot Results' and the 3-D panel's signals: never raise there.
                self._lesson_report(e)
                frames = []
            path = os.path.join(path, frames[0]) if frames else ""
        art = "image" if os.path.splitext(path)[1].lower() in _IMAGE_SUFFIXES else "file"
        with self._lesson_action(kind, params) as action_id:
            if path:
                self._lesson_attach_artifact(action_id, path, art)

    def _on_lesson_plot_file_saved(self, kind: str, path: str, settings: dict) -> None:
        """Plot Results' ``file_saved`` signal."""
        self._lesson_record_file_saved(kind, path, settings)

    def _lesson_view_image_saved(self, path: str) -> None:
        """The BlockMesh panel's ``image_saved`` signal: Save Image of the 3-D view."""
        if self._lesson is None:
            return
        overlays: list[str] = []
        panel = self.block_mesh_panel
        if panel is not None:
            try:
                overlays = panel.visible_overlay_names()
            except Exception as e:
                self._lesson_report(e)
        self._lesson_record_file_saved("view_save_image", path, {"overlays": overlays})

    # ── pictures ──────────────────────────────────────────────────────────────

    def _lesson_take_tree_shot(
        self, event_id: str, path: str, before: str | None, after: str
    ) -> None:
        """A save's tree picture, the first changed entry selected (when that is asked for)."""
        if path != self.state.current_file or is_text_only(after, path):
            return
        if self._lesson_tree_available() and self._lesson_select_changed_action.isChecked():
            try:
                self._lesson_select_first_change(path, before, after)
            except Exception as e:
                self._lesson_report(e)
        self._lesson_take_tree_picture(event_id)

    def _lesson_select_first_change(self, path: str, before: str | None, after: str) -> None:
        """Select and scroll to the first changed entry so the picture shows it."""
        for change in diff_changes(path, before, after):
            if not isinstance(change, ValueChange | BlockChange):
                continue
            source = self.state.current_model
            index = _index_for_key_path(source, change.key_path)
            if not index.isValid():
                return
            proxy_index = self.proxy_model.mapFromSource(index)
            if not proxy_index.isValid():
                return
            parent = proxy_index.parent()
            while parent.isValid():
                self.tree.expand(parent)
                parent = parent.parent()
            self.tree.setCurrentIndex(proxy_index)
            self.tree.scrollTo(proxy_index, self.tree.ScrollHint.PositionAtCenter)
            return

    def _lesson_view_changed(self, path: str, before: str | None, after: str) -> bool:
        """Whether saving *path* from *before* to *after* changed what the 3-D view draws.

        Only then does the save get a 3-D picture: a controlDict that pulls in
        sampling lines feeds the view, and a picture of the unchanged scene for
        an endTime change is noise in a guide. Anything that cannot be compared
        -- a new file, a text that does not parse -- counts as changed.
        """
        if is_text_only(after, path):
            return False        # a script or a log: never drawn
        if before is None:
            return True
        try:
            # The new text alone settles whether the file is drawn at all; the
            # old one is parsed only for a file that is.
            after_root = OpenFoamParser(after).parse()
            kind = self._viewer_kind_for(path, after_root)
            if kind is None:
                return False
            roots = [OpenFoamParser(before).parse(), after_root]
            name = os.path.basename(path)
            drawn = [
                repr(drawn_data(kind, self._expand_includes_for_viewer(path, root).root, name))
                for root in roots
            ]
        except Exception:
            return True
        return drawn[0] != drawn[1]

    def _lesson_view_available(self, path: str | None = None) -> bool:
        """Whether the 3-D scene can be photographed for *path* (default: the open file)."""
        panel = self.block_mesh_panel
        if panel is None or not panel.can_screenshot():
            return False
        file = path or self.state.current_file
        if not file or file != self.state.current_file:
            return False
        return self._viewer_kind_for(file, self.state.current_root) is not None

    def _lesson_tree_available(self) -> bool:
        return self.state.current_model is not None and self.state.current_file is not None

    def _lesson_take_tree_picture(self, event_id: str) -> None:
        """The tree as it is on screen (no selection change), attached to *event_id*."""
        if not self._lesson_tree_available():
            return

        def take(rec: LessonRecorder) -> None:
            shot = rec.new_shot_path(event_id, "tree")
            if self.tree.viewport().grab().save(shot, "PNG"):
                rec.attach_shot(event_id, "tree", shot)

        self._lesson_try(take)

    def _lesson_take_view_shot(self, event_id: str, path: str | None = None) -> None:
        """A picture of the 3-D scene, if the saved file (or, for a note, the open one) feeds it."""
        panel = self.block_mesh_panel
        if panel is None or not self._lesson_view_available(path):
            return

        def take(rec: LessonRecorder) -> None:
            shot = rec.new_shot_path(event_id, "view")
            if panel.screenshot(shot):
                rec.attach_shot(event_id, "view", shot)

        self._lesson_try(take)

    # ── viewed steps: what FoDE showed the teacher ────────────────────────────

    def _lesson_record_view(self, kind: str, params: dict[str, Any]) -> None:
        self._lesson_try(lambda rec: rec.record_view(kind, params))

    def _on_lesson_log_viewed(self, path: str, summary: str, advice: list) -> None:
        """LogSummaryDialog's ``log_viewed`` signal (emitted only while it is visible)."""
        self._lesson_record_view(
            "log_summary",
            {"log": self._lesson_rel(path), "summary": summary, "advice": [str(a) for a in advice]},
        )

    # ── leaving the recorded case ─────────────────────────────────────────────

    def _lesson_confirm_leave(self, target_dir: str, via: str, *, cancellable: bool) -> str | None:
        """``"continue"``, ``"stop"`` or None (cancel): what becomes of the recording.

        Asked before the case changes. No question when nothing is recording or
        *target_dir* is the case already open (a reload).
        """
        rec = self._lesson
        if rec is None:
            return "continue"
        if os.path.realpath(rec.case_dir) == os.path.realpath(target_dir):
            return "continue"
        target = os.path.basename(os.path.normpath(target_dir))
        choice = self._choose(
            tr("Lesson Recording"),
            tr(
                "The lesson recording is running in {case}. Continue it in {target}? "
                "The steps recorded so far move with it, and the guide will say that "
                "you went on in the other case."
            ).format(case=os.path.basename(os.path.normpath(rec.case_dir)), target=target),
            [
                (
                    "continue",
                    tr("Continue recording in {target}").format(target=target),
                    QMessageBox.ButtonRole.AcceptRole,
                ),
                ("stop", tr("Stop recording"), QMessageBox.ButtonRole.DestructiveRole),
            ],
            cancel=QMessageBox.StandardButton.Cancel if cancellable else None,
            default="continue" if via in ("duplicate", "save_as") else "stop",
        )
        if choice is None and not cancellable:
            return "stop"
        return choice

    def _lesson_begin_switch(
        self, target_dir: str, via: str, *, source_dir: str | None = None, cancellable: bool = True
    ) -> bool:
        """Decide the recording's fate before a case is opened; False when the user cancelled.

        The choice waits in ``_lesson_switch`` for :meth:`_lesson_case_changing`,
        which ``_load_case_dir`` calls.
        """
        self._lesson_switch = None
        if self._lesson is None:
            return True
        choice = self._lesson_confirm_leave(target_dir, via, cancellable=cancellable)
        if choice is None:
            return False
        self._lesson_switch = LessonSwitch(choice, via, source_dir)
        return True

    def _lesson_follow_move(self, source_dir: str) -> None:
        """The open case is being moved: the recording's folder goes with it, nothing to ask."""
        self._lesson_switch = (
            LessonSwitch("continue", "moved", source_dir) if self._lesson is not None else None
        )

    def _lesson_case_changing(self, previous_dir: str | None, directory: str) -> None:
        """``_load_case_dir``'s hook, before anything of *directory* is read.

        A reload of the same case changes nothing. Another case closes the
        Review Steps window (its edits belong to the case being left; no
        Cancel, the switch is under way) and takes the recording along or
        ends it, as decided before the switch.
        """
        switch, self._lesson_switch = self._lesson_switch, None
        if previous_dir is not None and os.path.realpath(previous_dir) == os.path.realpath(
            directory
        ):
            return
        self._lesson_close_review(cancellable=False)
        rec = self._lesson
        if rec is None:
            return
        if switch is None:      # a path that did not ask first: never carry on silently
            choice = self._lesson_confirm_leave(directory, "open", cancellable=False)
            switch = LessonSwitch(choice or "stop", "open")
        if switch.choice != "continue":
            self._lesson_stop()
            return
        try:
            self._lesson = rec.move_to(
                directory, via=switch.via, source_dir=switch.source_dir or previous_dir
            )
        except (LessonWriteRefused, OSError) as e:
            self._lesson_stop()
            self._error(
                tr("Lesson Recording"),
                tr(
                    "The recording could not follow you into {target}, so it was stopped. "
                    "It stays in the previous case.\n\n{e}"
                ).format(target=os.path.basename(os.path.normpath(directory)), e=e),
            )
            return
        self._lesson_update_actions()

    def _lesson_close_notice(self) -> None:
        """On close: stop a running recording and say how to continue it (OK-only)."""
        if self._lesson is None:
            return
        self._lesson_stop(announce=False)
        box = QMessageBox(
            QMessageBox.Icon.Information,
            tr("Lesson Recording"),
            tr(
                "The lesson recording was stopped. Case > Lesson Recording > Start… on the "
                "same case offers to continue it."
            ),
            QMessageBox.StandardButton.Ok,
            self,
        )
        try:
            box.exec()
        finally:
            box.deleteLater()

    # ── guide ─────────────────────────────────────────────────────────────────

    def _lesson_ask_style(self, parent: QWidget | None = None) -> str | None:
        """``"fode"``, ``"openfoam"``, ``"both"`` or None (cancel): how the guide words what was done."""
        # ActionRole for all three: the style orders buttons by role, and three
        # AcceptRole buttons were split around Cancel (Both | Plain | Cancel | FoDE).
        action = QMessageBox.ButtonRole.ActionRole
        return self._choose(
            tr("Generate Guide"),
            tr(
                "Which kind of guide? The FoDE guide names FoDE's menus and dialog choices; "
                "the plain OpenFOAM guide shows only the file changes and the commands, for "
                "a student who does not use FoDE."
            ),
            [
                ("fode", tr("FoDE guide (menus and dialogs)"), action),
                ("openfoam", tr("Plain OpenFOAM guide (files and commands)"), action),
                ("both", tr("Both"), action),
            ],
            default="fode",
            parent=parent,
        )

    def _on_lesson_review_steps(self) -> None:
        """Case > Lesson Recording > Review Steps…: tidy the steps before the guide."""
        case_dir = self.state.current_case_dir
        if not case_dir or self._lesson is not None:
            return
        masker = lesson_masker(case_dir)
        if masker is None:
            return
        open_dialog = self._lesson_review_dialog
        if open_dialog is not None:
            # Always this case's: a case switch or close closes the window first.
            open_dialog.raise_()
            open_dialog.activateWindow()
            return
        # Imported here: the dialog is only needed when asked for.
        from ui.dialogs.lesson_review_dialog import LessonReviewDialog

        # Non-modal, like Plot Results: a working window beside the guide. (A modal
        # one is attached to the main window by GNOME and cannot be moved.)
        dialog = LessonReviewDialog(
            case_dir, build_steps(case_dir), load_edits(case_dir), LessonText(), masker, self
        )
        # The dialog saves before it asks, so the guide is written from what it shows.
        dialog.generate_requested.connect(lambda: self._lesson_generate_guide(dialog))
        dialog.finished.connect(lambda _result: self._lesson_review_closed(dialog))
        self._lesson_review_dialog = dialog
        dialog.show()

    def _lesson_review_closed(self, dialog: LessonReviewDialog) -> None:
        # Not over another case: a switch closes the window on its way.
        current = self.state.current_case_dir
        if dialog.saved_any and current and os.path.realpath(current) == os.path.realpath(
            dialog.case_dir
        ):
            self.statusBar().showMessage(
                tr("Lesson steps saved; Generate Guide… uses them."), STATUS_NORMAL
            )
        if self._lesson_review_dialog is dialog:
            self._lesson_review_dialog = None
        dialog.deleteLater()

    def _lesson_close_review(self, *, cancellable: bool, ask: bool = True) -> bool:
        """Close the Review Steps window, asking over unsaved edits; False if cancelled.

        Without *ask* the edits are dropped unasked: the case is going to the trash.
        """
        dialog = self._lesson_review_dialog
        if dialog is None:
            return True
        if not ask:
            dialog.close_discarding()
            return True
        return dialog.close_asking(cancellable=cancellable)

    def _on_lesson_generate_guide(self) -> None:
        dialog = self._lesson_review_dialog
        if dialog is not None:
            # As the window's own button: its edits saved first, questions over it.
            dialog.request_generate()
            return
        self._lesson_generate_guide(self)

    def _lesson_generate_guide(self, parent: QWidget) -> None:
        """Generate Guide…'s questions and writing; every dialog over *parent* (the main
        window, or the Review Steps window it was started from)."""
        case_dir = self.state.current_case_dir
        if not case_dir or self._lesson is not None or read_lesson_log(case_dir) is None:
            return

        def confirm(message: str) -> bool:
            return self._confirm(tr("Generate Guide"), message, parent)

        def error(message: str) -> None:
            self._error(tr("Generate Guide"), message, parent)

        style = self._lesson_ask_style(parent)
        if style is None:
            return
        out_dir = QFileDialog.getExistingDirectory(
            parent, tr("Folder for the guide"), os.path.dirname(os.path.abspath(case_dir))
        )
        if not out_dir:
            return
        styles = ["fode", "openfoam"] if style == "both" else [style]
        existing = [
            guide_file_name(s) for s in styles if os.path.exists(os.path.join(out_dir, guide_file_name(s)))
        ]
        if existing and not confirm(
            tr("{folder} already holds {name}. Replace it (and its images)?").format(
                folder=out_dir, name=", ".join(existing)
            ),
        ):
            return
        wording = LessonText()
        written: list[str] = []
        missing = 0
        try:
            for s in styles:
                report = generate_guide(case_dir, out_dir, wording, allow_leaks=False, style=s)
                if not report.files and report.leak_steps:
                    steps = ", ".join(str(n) for n in report.leak_steps)
                    if not confirm(
                        tr(
                            "{guide}: steps {steps} have screenshots taken while your real folder "
                            "path was in the step text; the picture may show it. Write it anyway?"
                        ).format(guide=guide_file_name(s), steps=steps),
                    ):
                        continue
                    report = generate_guide(case_dir, out_dir, wording, allow_leaks=True, style=s)
                written.append(report.guide_path)
                missing = max(missing, report.missing_images)     # the same pictures in each style
        except GuideRefused as e:
            error(self._lesson_refusal_text(e.code))
            return
        except ValueError:
            error(tr("This case has no lesson recording."))
            return
        except OSError as e:
            error(tr("Could not write the guide.\n\n{e}").format(e=e))
            return
        if written:
            self._lesson_show_result(written, out_dir, parent, missing=missing)

    @staticmethod
    def _lesson_refusal_text(code: str) -> str:
        if code == "lesson_dir":
            return tr("Choose another folder: the guide cannot be written into the recording itself.")
        if code in ("case_dir", "case_file"):
            return tr(
                "Choose another folder: the guide cannot be written into the case's own "
                "system, constant, time or processor folders, or over its files."
            )
        return tr("Choose another folder: this one is protected.")

    def _lesson_show_result(
        self, guide_paths: list[str], out_dir: str, parent: QWidget | None = None,
        *, missing: int = 0,
    ) -> None:
        text = tr("Written:\n{paths}").format(paths="\n".join(guide_paths))
        if missing:
            text += "\n\n" + tr(
                "{n} picture(s) could not be read from the recording and were left out."
            ).format(n=missing)
        choice = self._choose(
            tr("Generate Guide"),
            text,
            [("open", tr("Open Folder"), QMessageBox.ButtonRole.ActionRole)],
            icon=QMessageBox.Icon.Information,
            cancel=QMessageBox.StandardButton.Close,
            parent=parent,
        )
        if choice == "open":
            QDesktopServices.openUrl(QUrl.fromLocalFile(out_dir))
