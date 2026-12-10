# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QMessageBox,
)

from foam.include_expand import clear_expand_cache
from foam.include_resolver import ResolvedInclude
from foam.nodes import FoamNode
from foam.parser import OpenFoamParser, ParseError, parse_or_none
from foam.utils import (
    holds_raw_bytes,
    is_large_non_foam_file,
    is_script_text,
    is_text_only,
    read_foam_file,
    write_foam_file,
)
from foam.variants import clear_variant_cache
from i18n import tr
from services.case_files_config import CaseFilesConfig
from services.case_loader import FIELD_DIRS, list_case_files
from services.case_paths import (
    case_root_changed,
    conflicting_writes,
    editable,
    pin_case_root,
    writable,
)
from services.disk_stamp import DELETED, changed_since, take_stamp
from services.include_scan import (
    clear_scan_cache,
    included_files,
    resolve_directive_text,
    scan_includes,
)
from services.solver_run import processor_dirs
from ui.layout_constants import STATUS_NORMAL, STATUS_SHORT, STATUS_WARNING
from ui.panels.file_list_panel import display_file_name

if TYPE_CHECKING:
    from ui.mixins._protocol import MainWindowProtocol as _Base
else:
    _Base = object


def _include_failure_message(resolved: ResolvedInclude) -> tuple[str, int]:
    """Return (status text, timeout) for an include that did not resolve.

    An optional include that is simply absent is legal OpenFOAM, so it reports
    plainly rather than as a warning.
    """
    if resolved.status == "missing_optional":
        return (
            tr("Optional include not present: {target}").format(target=resolved.ref.arg),
            STATUS_SHORT,
        )
    if resolved.status == "no_installation":
        return (
            tr("No OpenFOAM installation found — #includeEtc/#includeFunc cannot be resolved."),
            STATUS_WARNING,
        )
    return (
        tr("Include not found: {target}").format(target=resolved.ref.arg),
        STATUS_WARNING,
    )


class _FileOpsMixin(_Base):
    """Per-file operations: load, save, parse; directory scan helpers."""

    # ── case directory load ───────────────────────────────────────────────────

    def _load_case_dir(self, directory: str) -> None:
        previous_dir = self.state.current_case_dir
        # Review Steps and a running lesson recording follow, or end, before the switch.
        self._lesson_case_changing(previous_dir, directory)
        self.state.current_case_dir = directory
        # Every buffer is cleared below, so from here the buffers and the pinned
        # directory are the same case. Before the listing, which classifies by it.
        pin_case_root(directory)
        self.state.case_files_config = CaseFilesConfig(directory)
        self._update_case_label()

        self._sync_case_watch()

        self._forget_case_state()
        self._push_file_list(directory)

        if self.block_mesh_panel is not None:
            self.block_mesh_panel.clear()
            self.block_mesh_panel.set_case_dir(directory)
        self._clear_current_file()
        terminal_moved = (
            self.terminal_panel is None
            or self.terminal_panel.set_working_directory(directory)
        )
        if self._log_summary_dialog is not None:
            self._log_summary_dialog.set_case_dir(directory)
        self._plot_results_case_changed(directory)
        self._close_function_object_dialog()
        if self._case_check_dialog is not None and self._case_check_dialog.isVisible():
            self._refresh_case_check(record=False)
        if self._allrun_steps_dialog is not None and self._allrun_steps_dialog.isVisible():
            self._refresh_allrun_steps()
        # Bolds the open case in the Cases tab and the Case Browser. It does
        # not move either view: yanking the user's browsing position around
        # because a case was opened would be the wrong kind of helpful.
        self._case_navigator.set_current_case(directory)
        self._update_case_group()
        self._stop_foam_monitor()
        self._reset_diff_for_case_dir(directory, previous_dir)
        # A background run still going, or one stopped while FoDE was closed.
        self._poll_background_run()
        # Every listed dictionary that feeds the 3-D view, without opening it.
        self._prime_viewer()
        QTimer.singleShot(0, self._reload_boundary_panel)
        if self.state.case_files_config.unreadable:
            self.statusBar().showMessage(
                tr(
                    "{name} in this case could not be read, so its extra files are not "
                    "listed. It will be kept as {name}.bad when the list is next changed."
                ).format(name=self.state.case_files_config.config_filename),
                STATUS_WARNING,
            )
        if not terminal_moved:
            self.statusBar().showMessage(
                tr(
                    "The terminal was not moved into this case folder: "
                    "its path contains control characters."
                ),
                STATUS_WARNING,
            )

    def _forget_case_state(self) -> None:
        """Drop everything FoDE holds about the files of the case it is leaving.

        Shared by opening a case and closing one, so a new per-case cache has
        one place to be cleared. The memos are per case; this also bounds them.
        """
        clear_scan_cache()
        clear_expand_cache()
        clear_variant_cache()
        self.state.file_buffers.clear()
        self.state.file_dirty.clear()
        self.state.disk_stamps.clear()
        self.state.parsed_roots.clear()
        self.state.viewer_include_sources.clear()
        self._viewer_primed.clear()
        self._clear_undo_stacks()

    def _push_file_list(self, case_dir: str) -> None:
        """Hand the file list the case's files and everything it marks them by.

        The one place, for a case just opened and for every reload after: the
        "Show in 3-D view as" tick was missing on a freshly opened case because
        only the reload passed the overrides.
        """
        paths, extra, extra_dir_paths, origins = self._case_file_paths(case_dir)
        self.file_list_panel.set_function_files(self._function_file_paths())
        if self.state.case_files_config is not None:
            # Absolute here, case-relative on disk: the panel works in the paths
            # its rows carry, the config in paths that survive the case
            # directory being moved.
            case_root = Path(case_dir)
            self.file_list_panel.set_viewer_kind_overrides({
                str(case_root / rel): kind
                for rel, kind in self.state.case_files_config.get_viewer_kinds().items()
            })
        self.file_list_panel.load_files(
            paths,
            case_dir=case_dir,
            extra_files=extra,
            extra_dirs=extra_dir_paths,
            included_files=origins,
            read_only=self.state.read_only_files,
        )

    def _case_file_paths(
        self, case_dir: str
    ) -> tuple[list[str], list[str] | None, list[str] | None, dict[str, str]]:
        """Return (paths, extra_files, extra_dir_paths, include origin labels).

        The case's own files come from ``list_case_files``; the targets of their
        ``#include`` directives are appended after it, so ``list_case_files``
        stays the pure case allow-list that ``services/case_copier`` and the
        Add-files dialog also rely on. Also refreshes
        ``state.read_only_files``, which gates every write path.
        """
        config = self.state.case_files_config
        extra = config.get_extra_files() or None if config else None
        extra_dirs = config.get_extra_dirs() or None if config else None
        paths = list_case_files(case_dir, extra, extra_dirs)
        extra_dir_paths = [p for p, _ in extra_dirs] if extra_dirs else None

        included, origins, read_only = included_files(case_dir, paths)
        # A listed file is read-only too when its real location is outside the
        # case: a symlink, or a file under a linked directory. The check runs on
        # disk -- see services/case_paths.py.
        read_only |= {p for p in paths if not editable(p, case_dir)}
        self.state.read_only_files = read_only
        self.state.binary_files = {p for p in paths if holds_raw_bytes(p)}
        return paths + included, extra, extra_dir_paths, origins

    def _case_relative(self, path: str | Path) -> str | None:
        """*path* as a case-relative string, or None when it is outside the open case.

        Six callers wrote this as a three-line try/except around `relative_to`, whose
        ValueError is how "outside the case" is reported. Out-of-case paths are ordinary
        here -- an `#include` resolved into the OpenFOAM installation is one -- so this is
        a routine answer rather than an error, and None says so without the ceremony.
        """
        case_dir = self.state.current_case_dir
        if not case_dir:
            return None
        try:
            return str(Path(path).relative_to(Path(case_dir)))
        except ValueError:
            return None

    def _reload_file_list(self) -> None:
        if not self.state.current_case_dir or not self.state.case_files_config:
            return
        if not Path(self.state.current_case_dir).is_dir():
            # list_case_files returns [] for a directory that is not there --
            # every branch of it is guarded by is_file()/is_dir()/glob -- so
            # reloading now would blank the file list with no error at all and
            # make the case look as though it had lost every file it had.
            # Leaving the list and the buffers untouched keeps unsaved work
            # recoverable through Save as New Case.
            self.statusBar().showMessage(
                tr("The open case directory is no longer on disk."), STATUS_WARNING
            )
            return
        self._push_file_list(self.state.current_case_dir)
        for path, dirty in self.state.file_dirty.items():
            if dirty:
                self.file_list_panel.mark_dirty(path, True)
        if self.state.current_file:
            self.file_list_panel.select_file(self.state.current_file)
        self._sync_case_watch()
        self._prime_viewer()
        # A saved or new Allrun may name another case, or stop naming one.
        self._update_case_group()

    def _sync_case_watch(self) -> None:
        """Point the watcher at the case, its constant/, and its first processor*.

        The first processor directory is watched so the file list's
        "Decomposed" row sees a parallel run write a new time (a time written
        inside it changes nothing in the case directory itself). It comes and
        goes with decomposePar and deletions, so this re-syncs on every reload
        rather than once per case.
        """
        case_dir = self.state.current_case_dir
        wanted = set()
        if case_dir:
            wanted.add(case_dir)
            for sub in ("constant", *processor_dirs(case_dir)[:1]):
                path = str(Path(case_dir) / sub)
                if Path(path).is_dir():
                    wanted.add(path)
        current = set(self._case_dir_watcher.directories())
        if current - wanted:
            self._case_dir_watcher.removePaths(sorted(current - wanted))
        if wanted - current:
            self._case_dir_watcher.addPaths(sorted(wanted - current))

    def _on_case_dir_changed_on_disk(self, path: str) -> None:
        """Debounce a burst of on-disk changes into one file-list reload.

        *path* is deliberately unused: the watcher is pointed at the case
        directory and its `constant/` subdirectory, and the reload re-reads
        `state.current_case_dir` rather than whichever of the two fired, so a
        `cp -r` touching both still costs one reload. Note Qt reports a renamed
        watched directory by its *old* path and keeps following the inode, so
        the path it hands over cannot be trusted to still exist anyway --
        `_reload_file_list` checks the case directory itself instead.
        """
        self._file_list_refresh_timer.start()

    def _open_included_target(self, directive_text: str) -> None:
        """Open the file a `#include` directive refers to, reporting failures.

        Goes through the normal load path, refreshing the file list first when
        the target has no row yet so the selection has something to land on.
        """
        case_dir = self.state.current_case_dir
        source = self.state.current_file
        if not case_dir or not source:
            return

        resolved = resolve_directive_text(directive_text, source, case_dir)
        if resolved is None:
            return  # not an include directive (#eval, #codeStream, ...)

        if resolved.path is None:
            self.statusBar().showMessage(*_include_failure_message(resolved))
            return

        target = str(resolved.path)
        if not self.file_list_panel.has_file(target):
            self._reload_file_list()
        self.load_selected_file(target)
        self.file_list_panel.select_file(target)

    def _open_file_at_line(self, path: str, line: int) -> None:
        """Open *path* in the editor at *line* (0: just open it).

        Used by Check Case's findings and View Log Summary's advice. A
        directory or a vanished file opens nothing.
        """
        if not os.path.isfile(path):
            return
        if not self.file_list_panel.has_file(path):
            self._reload_file_list()
        self.load_selected_file(path)
        self.file_list_panel.select_file(path)
        if line > 0 and self.state.current_file == path:
            self.editor_panel.jump_to_node(line, line)
        self.raise_()
        self.activateWindow()

    # ── load / save ───────────────────────────────────────────────────────────

    def _parse_and_update(self, path: str, text: str) -> OpenFoamParser:
        """Parse text, update the tree and side panels. Returns parser (check .errors). Raises ParseError."""
        _parser = OpenFoamParser(text)
        root = _parser.parse()
        self.state.parsed_roots[path] = root
        self._load_tree(root)
        self.state.current_model.set_include_notes(self._include_notes_for(path))
        self._update_viewer_panels(path, root)
        self._update_bm_side_by_side_btn()
        return _parser

    def _include_notes_for(self, path: str) -> dict[str, str]:
        """Tooltip notes for this file's `#include` rows, keyed by directive text.

        Reads the per-file scan memo rather than the disk, so showing a tooltip
        costs nothing.
        """
        case_dir = self.state.current_case_dir
        if not case_dir:
            return {}
        notes: dict[str, str] = {}
        for hit in scan_includes(case_dir, [path]):
            if hit.resolved.path is not None:
                notes[hit.text] = tr("resolves to {path}").format(path=hit.resolved.path)
            else:
                notes[hit.text] = _include_failure_message(hit.resolved)[0]
        return notes

    def _refresh_root_of_file_being_left(self) -> None:
        """Make the cached tree of the open file say what its buffer says.

        Text typed in the editor and not applied is in the buffer but not in
        the tree. While the file is open that is the tree's business
        (``_warn_if_text_replaced``); once another file is opened, the cached
        tree is what a boundary operation edits and writes back over the
        buffer, so a stale one silently undid the typing. Should the text not
        parse at all, no tree is kept, and such an operation leaves the file alone.
        """
        path = self.state.current_file
        if path is None or not self.state.unapplied_text:
            return
        text = self.state.file_buffers.get(path)
        if text is None or is_text_only(text, path):
            return
        root = parse_or_none(text)
        if root is None:
            self.state.parsed_roots.pop(path, None)
        else:
            self.state.parsed_roots[path] = root
            self.boundary_panel.update_field(path, root)

    def load_selected_file(self, path: str) -> None:
        if path == self.state.current_file:
            return

        self._save_current_buffer()

        if path in self.state.file_buffers:
            text = self.state.file_buffers[path]
        else:
            large_non_foam, size_bytes = is_large_non_foam_file(path)
            if large_non_foam:
                size_kb = size_bytes // 1024
                if not self._confirm(
                    tr("Large Non-Dictionary File"),
                    tr(
                        "'{name}' does not appear to be an OpenFOAM dictionary ({size} KB).\n"
                        "The tree view will not be available.\n"
                        "Loading may take a while — the application will not respond during this time.\n\n"
                        "Open anyway?"
                    ).format(name=Path(path).name, size=size_kb),
                ):
                    return
                self.statusBar().showMessage(
                    tr("Loading large file: {name} — please wait…").format(name=Path(path).name),
                    STATUS_SHORT,
                )
            try:
                text = read_foam_file(path)
            except Exception as e:
                self._error(tr("Error"), str(e))
                return
            self.state.file_buffers[path] = text
            self.state.file_dirty[path] = False
            self._record_disk_stamp(path, text)

        self._refresh_root_of_file_being_left()
        try:
            self.state.current_file = path
            self.editor_panel.set_text(text)
            self.editor_panel.set_read_only(self._is_read_only(path))
            self.state.text_dirty = self.state.file_dirty.get(path, False)
            self._update_window_title()
            self._update_file_label()
            self.file_list_panel.mark_dirty(path, self.state.text_dirty)
            self.statusBar().showMessage(tr("Loaded: {path}").format(path=path), STATUS_NORMAL)

            if is_text_only(text, path):
                # Shell script (Allrun, …) or run log: text editing only, no tree.
                self.state.parsed_roots.pop(path, None)
                self._load_tree(FoamNode(name="root", node_type="dictionary"))
                self._update_bm_side_by_side_btn()
                self.detail_panel.show_empty()
                message = (
                    tr("Script file — text editing only: {path}")
                    if is_script_text(text)
                    else tr("Text file — no dictionary tree: {path}")
                )
                self.statusBar().showMessage(message.format(path=path), STATUS_NORMAL)
                return
            try:
                _parser = self._parse_and_update(path, text)
                self.detail_panel.show_empty()
                if _parser.errors:
                    n = len(_parser.errors)
                    # Singular and plural are separate keys rather than one
                    # key with the noun interpolated: the interpolated word
                    # would not itself go through tr(), so a translation that
                    # renders the rest of the sentence would still splice the
                    # English "entry"/"entries" into it.
                    self.statusBar().showMessage(
                        tr("Parsed: {path} — 1 unrecognized entry").format(path=path)
                        if n == 1
                        else tr("Parsed: {path} — {n} unrecognized entries").format(
                            path=path, n=n
                        ),
                        STATUS_WARNING,
                    )
                else:
                    self.statusBar().showMessage(
                        tr("Parsed successfully: {path}").format(path=path), STATUS_NORMAL
                    )
                if path in self.state.binary_files:
                    # After the parse message: this is the one the user needs.
                    self.statusBar().showMessage(
                        tr(
                            "Binary file — read-only, its data cannot be edited as text: {path}"
                        ).format(path=path),
                        STATUS_WARNING,
                    )
            except ParseError as e:
                self.statusBar().showMessage(tr("Parse warning: {e}").format(e=e), STATUS_WARNING)
                QMessageBox.warning(
                    self,
                    tr("Parse Warning"),
                    tr(
                        "Text was loaded, but tree update failed.\n\n{e}\n\n"
                        "You can continue editing in the text editor."
                    ).format(e=e),
                )

        except Exception as e:
            self._error(tr("Error"), str(e))

    def _write_buffer(self, path: str, text: str) -> None:
        """Write *text* to *path* and record that FoDE's copy is now the file's.

        Everything a save owes once the write has succeeded, in one place:
        the lesson step, the disk stamp the outside-change check goes by, the
        buffer, the dirty flags and their marks. Raises when the write fails,
        leaving all of that as it was. What is checked before and said after
        is the caller's.
        """
        lesson = self._lesson_before_write(path)
        write_foam_file(path, text)
        self._lesson_after_write(lesson, path, text)
        self._record_disk_stamp(path, text)
        self.state.file_buffers[path] = text
        self.state.file_dirty[path] = False
        self.file_list_panel.mark_dirty(path, False)
        if path == self.state.current_file:
            self.state.text_dirty = False
            self._update_window_title()
            self._update_file_label()

    def save_file(self) -> None:
        if not self.state.current_file:
            return
        if self._edit_refused(self.state.current_file):
            return  # the buffer stays dirty

        text = self.editor_panel.get_text()
        if self._changed_outside([self.state.current_file]) and not self._confirm_overwrite(
            [self.state.current_file]
        ):
            return
        # Checked again once the prompt has returned, however long it was open.
        if self._edit_refused(self.state.current_file):
            return
        try:
            self._write_buffer(self.state.current_file, text)
            self._reload_file_list()
            self.statusBar().showMessage(
                tr("Saved: {path}").format(path=self.state.current_file), STATUS_NORMAL
            )

            if is_text_only(text, self.state.current_file):
                return  # shell script or run log: no tree to refresh

            try:
                _parser = self._parse_and_update(self.state.current_file, text)
                if _parser.errors:
                    n = len(_parser.errors)
                    self.statusBar().showMessage(
                        tr("Saved: {path} — 1 unrecognized entry").format(
                            path=self.state.current_file
                        )
                        if n == 1
                        else tr("Saved: {path} — {n} unrecognized entries").format(
                            path=self.state.current_file, n=n
                        ),
                        STATUS_WARNING,
                    )
                else:
                    self.statusBar().showMessage(
                        tr("Saved and parsed: {path}").format(path=self.state.current_file),
                        STATUS_NORMAL,
                    )
            except ParseError as e:
                self.statusBar().showMessage(tr("Saved, but parse failed: {e}").format(e=e), STATUS_WARNING)
                QMessageBox.warning(
                    self,
                    tr("Saved with Parse Warning"),
                    tr("File was saved as text, but tree refresh failed.\n\n{e}").format(e=e),
                )

        except Exception as e:
            self._error(tr("Save Error"), str(e))

    def _save_buffered_file(self, path: str) -> bool:
        """Save one file that is not on screen from its buffer. True when written."""
        text = self.state.file_buffers.get(path)
        if text is None or self._edit_refused(path):
            return False
        if self._changed_outside([path]) and not self._confirm_overwrite([path]):
            return False
        # Checked again once the prompt has returned, however long it was open.
        if self._edit_refused(path):
            return False
        try:
            self._write_buffer(path, text)
        except Exception as e:
            self._error(tr("Save Error"), str(e))
            return False
        self._reload_file_list()
        return True

    def save_all_files(self) -> None:
        self._save_current_buffer()

        dirty_paths = self._dirty_paths()
        if not dirty_paths:
            self.statusBar().showMessage(tr("No unsaved files."), STATUS_SHORT)
            return

        changed = self._changed_outside(dirty_paths)
        if changed:
            choice = self._ask_overwrite_many(changed)
            if choice is None:
                return
            if not choice:
                # "Save the others": the changed files keep their edits, unsaved.
                dirty_paths = [p for p in dirty_paths if p not in changed]
                if not dirty_paths:
                    return

        saved = []
        failed = []
        case_dir = self.state.current_case_dir
        conflicts = conflicting_writes(
            {p: self.state.file_buffers.get(p, "") for p in dirty_paths}
        )
        for path in dirty_paths:
            text = self.state.file_buffers.get(path, "")
            if path in conflicts:
                # Stays dirty, like any refused file.
                failed.append((path, tr("another unsaved file is the same file on disk")))
                continue
            # Checked again on disk just before writing; a refused file stays
            # dirty and is named in the partial-failure summary.
            if not case_dir or not writable(path, case_dir):
                if case_dir and case_root_changed(case_dir):
                    why = tr("the case folder was replaced on disk; reload the case")
                else:
                    why = tr("leads outside the case directory")
                failed.append((path, why))
                continue
            try:
                self._write_buffer(path, text)
                saved.append(path)
            except Exception as e:
                failed.append((path, str(e)))

        if saved:
            self._reload_file_list()

        if failed:
            failed_names = "\n".join(f"{display_file_name(p)}: {why}" for p, why in failed)
            QMessageBox.warning(
                self,
                tr("Save All - Partial Failure"),
                tr("Failed to save the following files:\n{files}").format(files=failed_names),
            )
        else:
            self.statusBar().showMessage(tr("Saved {n} file(s).").format(n=len(saved)), STATUS_NORMAL)

    # ── file list settings ────────────────────────────────────────────────────

    def reset_file_list(self) -> None:
        if not self.state.current_case_dir:
            QMessageBox.information(self, tr("No Case Open"), tr("Please open a case first."))
            return
        if self._case_folder_replaced():
            return
        config = CaseFilesConfig(self.state.current_case_dir)
        if not config.exists:
            self.statusBar().showMessage(tr("No extra files configured for this case."), STATUS_SHORT)
            return
        if not self._confirm(
            tr("Reset File List"),
            tr(
                "Remove all user-added files and directories from the file list for this case?\n"
                "The .foam-editor-files.json file will be deleted."
            ),
        ):
            return
        # The case is loaded again below, which clears every buffer.
        if not self._confirm_discard_if_needed():
            return
        if self._case_folder_replaced():  # again, after the questions
            return
        deleted = config.delete_config_file()
        self._load_case_dir(self.state.current_case_dir)
        if deleted:
            self.statusBar().showMessage(tr("File list reset to default."), STATUS_SHORT)
        else:
            # The reload above has already put the entries back, so saying it worked
            # would be contradicted on screen a moment later.
            self._error(
                tr("Reset File List"),
                tr("Could not delete {name}. The file list is unchanged.").format(
                    name=config.config_filename
                ),
            )

    # ── scan-group / cache helpers ────────────────────────────────────────────

    def _on_add_time_dir(self, dir_name: str) -> None:
        if not self.state.case_files_config or not self.state.current_case_dir:
            return
        self.state.case_files_config.add_dir(dir_name)
        self.state.case_files_config.save()
        self._reload_file_list()
        self.statusBar().showMessage(tr("Added directory: {dir}/").format(dir=dir_name), STATUS_SHORT)

    def _on_remove_extra_dir(self, rel_dir: str) -> None:
        if not self.state.case_files_config:
            return
        self.state.case_files_config.remove_dir(rel_dir)
        self.state.case_files_config.save()
        self._reload_file_list()
        self.statusBar().showMessage(
            tr("Removed directory from file list: {dir}/").format(dir=rel_dir), STATUS_SHORT
        )

    def _forget_file(self, path: str) -> None:
        """Drop FoDE's copy of *path*: it is gone, or about to be read afresh.

        The editor first when it shows that file -- an editor left holding a
        file with no buffer behind it would write it back on the next switch.
        """
        if path == self.state.current_file:
            self._clear_current_file()
        self._purge_file_caches(path)

    def _purge_file_caches(self, path: str) -> None:
        self.state.file_buffers.pop(path, None)
        self.state.file_dirty.pop(path, None)
        self.state.disk_stamps.pop(path, None)
        self.state.parsed_roots.pop(path, None)

    # ── changes made outside FoDE ─────────────────────────────────────────────

    def _record_disk_stamp(self, path: str, text: str) -> None:
        """Remember *path* as holding *text* now (just read or written)."""
        stamp = take_stamp(path, text)
        if stamp is None:
            self.state.disk_stamps.pop(path, None)
        else:
            self.state.disk_stamps[path] = stamp

    def _changed_outside(self, paths: list[str]) -> dict[str, str]:
        """Those of *paths* changed or deleted on disk since FoDE read them.

        Maps each to services/disk_stamp's ``CHANGED``/``DELETED``. A path
        with no stamp (a buffer FoDE never read from disk) is never listed.
        """
        found: dict[str, str] = {}
        for path in paths:
            stamp = self.state.disk_stamps.get(path)
            if stamp is None:
                continue
            status = changed_since(path, stamp)
            if status:
                found[path] = status
        return found

    def _outside_change_lines(self, changed: dict[str, str] | list[str]) -> str:
        statuses = changed if isinstance(changed, dict) else self._changed_outside(changed)
        lines = []
        for path, status in statuses.items():
            name = self._case_relative(path) or path
            lines.append(
                tr("{name} (deleted)").format(name=name) if status == DELETED else str(name)
            )
        return "\n".join(lines)

    def _confirm_overwrite(self, paths: list[str]) -> bool:
        """Ask before saving over one file changed outside FoDE."""
        return self._confirm(
            tr("File Changed on Disk"),
            tr(
                "This file was changed or deleted by another program after FoDE "
                "read it:\n\n{files}\n\nSaving replaces that version with "
                "yours. To see the other version first, cancel and use Reload "
                "File from Disk (F5), which discards your unsaved edits.\n\n"
                "Save anyway?"
            ).format(files=self._outside_change_lines(paths)),
        )

    def _ask_overwrite_many(self, changed: dict[str, str]) -> bool | None:
        """For Save Case: True overwrite them, False save only the others, None cancel."""
        choice = self._choose(
            tr("Files Changed on Disk"),
            tr(
                "These files were changed or deleted by another program after "
                "FoDE read them:\n\n{files}\n\nSaving them replaces those "
                "versions with yours."
            ).format(files=self._outside_change_lines(changed)),
            [
                ("overwrite", tr("Save Them Anyway"), QMessageBox.ButtonRole.AcceptRole),
                ("others", tr("Save the Others Only"), QMessageBox.ButtonRole.ActionRole),
            ],
            icon=QMessageBox.Icon.Warning,
        )
        return None if choice is None else choice == "overwrite"

    def reload_file_from_disk(self, path: str | None = None) -> None:
        """Re-read *path* (default: the open file) from disk, dropping FoDE's copy.

        Asks first when the copy has unsaved edits. Undoable with the tree's
        Ctrl+Z, which brings the previous text back as an unsaved edit.
        """
        path = path or self.state.current_file
        if not path:
            return
        name = self._case_relative(path) or path
        if not os.path.isfile(path):
            self._error(
                tr("Reload File from Disk"),
                tr("{name} no longer exists on disk.").format(name=name),
            )
            return
        was_current = path == self.state.current_file
        if was_current:
            self._save_current_buffer()
        if self._is_dirty(path) and not self._confirm(
            tr("Reload File from Disk"),
            tr(
                "{name} has unsaved changes. Reloading replaces them with the "
                "file on disk. Reload?"
            ).format(name=name),
        ):
            return
        if path in self.state.file_buffers:
            self._checkpoint_for_undo([path])
        self._forget_file(path)
        self.file_list_panel.mark_dirty(path, False)
        if was_current:
            self.load_selected_file(path)
        self._refresh_include_dependents(path)
        self._reload_file_list()
        self.statusBar().showMessage(
            tr("Reloaded from disk: {name}").format(name=name), STATUS_NORMAL
        )

    def _is_auto_scan_group(self, group: str) -> bool:
        """Return True if group is fully scanned (FIELD_DIRS or extra dirs)."""
        if group.split("/")[0] in FIELD_DIRS:
            return True
        if self.state.case_files_config:
            return group in {p for p, _ in self.state.case_files_config.get_extra_dirs()}
        return False

