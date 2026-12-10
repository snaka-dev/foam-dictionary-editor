# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

import os
import secrets
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QInputDialog,
    QMessageBox,
)

from app_config import get_app_config
from app_config.defaults import DEFAULT_WINDOW_HEIGHT, DEFAULT_WINDOW_WIDTH
from foam.utils import write_foam_file
from i18n import tr
from services.case_copier import CopyReport, copy_visible_files
from services.case_files_config import is_inside_case
from services.case_group import ROLE_DONOR, ROLE_MAIN, CaseGroup, find_case_group
from services.case_loader import is_openfoam_case
from services.case_paths import (
    DEST_CONTAINS_SOURCE,
    DEST_INSIDE_SOURCE,
    DEST_IS_LINK,
    DEST_IS_SOURCE,
    DEST_NOT_A_CASE,
    DEST_NOT_A_DIRECTORY,
    DEST_PARENT_MISSING,
    DEST_PROTECTED,
    SOURCE_UNRESOLVABLE,
    conflicting_writes,
    copy_destination_problem,
    creatable,
    editable,
    replace_destination_problem,
    writable,
)
from services.lesson import LESSON_DIR
from ui.dialogs.case_library_dialog import CaseLibraryDialog
from ui.dialogs.duplicate_case_dialog import DuplicateCaseDialog
from ui.dialogs.reset_settings_dialog import ResetSettingsDialog
from ui.dialogs.save_as_new_case_dialog import SaveAsNewCaseDialog
from ui.layout_constants import STATUS_NORMAL, STATUS_WARNING

if TYPE_CHECKING:
    from ui.mixins._protocol import MainWindowProtocol as _Base
else:
    _Base = object


class _CaseOpsMixin(_Base):
    """Case-level operations: open, duplicate, save-as, settings."""

    # ── open ──────────────────────────────────────────────────────────────────

    def open_case(self) -> None:
        if not self._confirm_discard_if_needed():
            return

        app_config = get_app_config()
        directory = QFileDialog.getExistingDirectory(
            self,
            tr("Open OpenFOAM Case"),
            app_config.get_default_case_dir() or "",
        )
        if not directory:
            return

        if self._open_case_dir(directory, confirm_discard=False):
            app_config.set_default_case_dir(str(Path(directory).parent))
            app_config.save()

    def _open_case_dir(self, directory: str, *, confirm_discard: bool = True) -> bool:
        """Open *directory* as the case, after everything that may stop it. True if opened.

        The one gate for every way of opening a case -- the menu, the Case
        Library, the Cases tab, a dropped folder: unsaved edits confirmed
        (unless the caller did, before a dialog of its own), a folder that
        does not look like a case asked about, and a running lesson recording
        asked whether it follows. A dropped folder used to skip the second: the
        parent of the case, dropped by mistake, closed the case and opened as
        an empty one.
        """
        if confirm_discard and not self._confirm_discard_if_needed():
            return False
        if not self._confirm_open_dir(directory):
            return False
        if not self._lesson_begin_switch(directory, "open"):
            return False
        self._load_case_dir(directory)
        return True

    def reload_case(self) -> None:
        if not self.state.current_case_dir:
            QMessageBox.information(self, tr("No Case Open"), tr("Please open a case first."))
            return

        dirty_count = len(self._dirty_paths(include_read_only=True))
        if dirty_count > 0:
            reply = QMessageBox.question(
                self,
                tr("Reload Case"),
                tr("Reloading will discard unsaved changes in {count} file(s).\n\nReload from disk?").format(
                    count=dirty_count
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self._load_case_dir(self.state.current_case_dir)
        self.statusBar().showMessage(
            tr("Case reloaded: {path}").format(path=self.state.current_case_dir), STATUS_NORMAL
        )

    def open_from_library(self) -> None:
        if not self._confirm_discard_if_needed():
            return
        directory = self._pick_case_from_library(tr("Open OpenFOAM Case from Library"))
        if directory:
            self._open_case_dir(directory, confirm_discard=False)

    # ── duplicate ─────────────────────────────────────────────────────────────

    def duplicate_case(self) -> None:
        self._duplicate_open_case(None)

    def _duplicate_open_case(self, whole_group: bool | None) -> None:
        """Duplicate Case for the open case; *whole_group* as in ``_duplicate_with_dialog``."""
        if not self.state.current_case_dir:
            QMessageBox.information(self, tr("No Case Open"), tr("Please open a case first."))
            return

        if self._dirty_paths(include_read_only=True):
            reply = QMessageBox.question(
                self,
                tr("Unsaved Changes"),
                tr("There are unsaved changes. Save all files before duplicating?"),
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Yes,
            )
            if reply == QMessageBox.StandardButton.Cancel:
                return
            if reply == QMessageBox.StandardButton.Yes:
                self.save_all_files()

        self._duplicate_with_dialog(self.state.current_case_dir, None, whole_group)

    def duplicate_from_library(self) -> None:
        source = self._pick_case_from_library(tr("Select Source Case from Library"))
        if not source:
            return
        self._duplicate_case_from(source)

    def _duplicate_case_from(
        self, source: str, fallback_dest_parent: str | None = None
    ) -> None:
        """Show DuplicateCaseDialog for *source* and run the copy on accept.

        The destination defaults to the configured default case directory;
        when unset, *fallback_dest_parent* is offered instead (callers whose
        source sits in a read-only location, e.g. an OpenFOAM installation's
        tutorials, should pass a writable one), else the source's parent.
        """
        cfg = get_app_config()
        default_dest = (
            cfg.get_default_case_dir() or fallback_dest_parent or str(Path(source).parent)
        )
        self._duplicate_with_dialog(source, default_dest, None)

    def _duplicate_with_dialog(
        self, source: str, default_dest_parent: str | None, whole_group: bool | None
    ) -> None:
        """Ask where the copy of *source* goes, then make it.

        A case that belongs to a group (services/case_group.py) can be copied
        with the others: alone, the copy still names them by relative paths
        that lead nowhere from where it lands -- an overset background case
        whose ``mergeMeshes . ../donor`` then fails. *whole_group* None asks,
        True takes the group without asking, False the one case.
        """
        group = find_case_group(source) if whole_group is not False else None
        if group is not None and group.root is None:
            group = None  # spread over several folders: no one folder to copy
        if group is not None and whole_group is None:
            role = group.role_of(source)
            choice = self._choose(
                tr("Duplicate Case"),
                tr("'{name}' belongs to a group of cases that work together:").format(
                    name=os.path.basename(os.path.normpath(source))
                )
                + "\n\n"
                + "\n".join("• " + m.name for m in group.members),
                [
                    ("group", tr("Duplicate the Whole Group"), QMessageBox.ButtonRole.AcceptRole),
                    ("case", tr("This Case Only"), QMessageBox.ButtonRole.AcceptRole),
                ],
                informative=tr(
                    "The cases name each other by relative paths in their scripts. "
                    "A copy of one case alone no longer finds the others."
                ),
                # A script-only member may well be wanted alone (a folder of
                # independent tutorials run by one Allrun); a case that takes
                # in or gives a mesh is broken alone.
                default="group" if role in (ROLE_MAIN, ROLE_DONOR) else "case",
            )
            if choice is None:
                return
            if choice == "case":
                group = None

        copy_from = group.root if group is not None and group.root else source
        dialog = DuplicateCaseDialog(copy_from, default_dest_parent=default_dest_parent, parent=self)
        if group is not None:
            dialog.setWindowTitle(tr("Duplicate Case Group"))
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        dest = dialog.destination_path
        if dest is None:
            return
        if group is not None:
            self._run_duplicate_group(group, source, dest, dialog.copy_all_files)
        else:
            self._run_duplicate(source, dest, dialog.copy_all_files)

    def _pick_case_from_library(self, title: str) -> str | None:
        dirs = get_app_config().get_case_library_dirs()
        if not dirs:
            QMessageBox.information(
                self,
                tr("Case Library Empty"),
                tr(
                    "No directories are registered in the Case Library.\n\n"
                    "Add directories via Settings > Manage Case Library..."
                ),
            )
            return None
        if len(dirs) == 1:
            start_dir = dirs[0]
        else:
            item, ok = QInputDialog.getItem(
                self, tr("Select Library"), tr("Choose a library to browse:"), dirs, 0, False
            )
            if not ok:
                return None
            start_dir = item
        directory = QFileDialog.getExistingDirectory(self, title, start_dir)
        return directory or None

    def _destination_refused(self, source: str, dest: Path, error_title: str) -> bool:
        """Report and return True when *dest* cannot receive a copy of *source*.

        Checked before anything is removed: overwriting means ``rmtree``, so a
        destination that is the source, lies inside it or contains it -- by any
        spelling, ``..`` and symlinks included -- would delete the case being
        copied, or the folder holding it.
        """
        problem = copy_destination_problem(source, dest)
        if problem is None:
            return False
        messages = {
            DEST_IS_SOURCE: tr("The destination is the case being copied."),
            DEST_INSIDE_SOURCE: tr("The destination is inside the case being copied."),
            DEST_CONTAINS_SOURCE: tr("The destination contains the case being copied."),
            DEST_IS_LINK: tr("The destination is a symbolic link."),
            DEST_PARENT_MISSING: tr("The destination's parent folder does not exist."),
            SOURCE_UNRESOLVABLE: tr("The case being copied cannot be read."),
        }
        self._error(
            error_title,
            tr("Cannot copy the case to:\n{dest}\n\n{reason}").format(
                dest=dest, reason=messages.get(problem, problem)
            ),
        )
        return True

    def _replacement_refused(self, dest: Path, error_title: str) -> bool:
        """Report and return True when the existing *dest* must not be deleted.

        What the destination *is*, where ``_destination_refused`` is about how
        it relates to the source: see ``replace_destination_problem``.
        """
        protected: list[str] = list(get_app_config().get_case_library_dirs())
        if self.state.current_case_dir:
            protected.append(self.state.current_case_dir)
        problem = replace_destination_problem(dest, protected)
        if problem is None:
            return False
        messages = {
            DEST_PROTECTED: tr(
                "It is, or contains, your home folder, a Case Library folder or the "
                "open case, and replacing it would delete that."
            ),
            DEST_NOT_A_CASE: tr(
                "It is not an OpenFOAM case, and replacing it would delete "
                "everything in it. Choose another name, or remove the folder yourself."
            ),
            DEST_NOT_A_DIRECTORY: tr("It is not a folder."),
        }
        self._error(
            error_title,
            tr("This already exists and will not be replaced:\n{dest}\n\n{reason}").format(
                dest=dest, reason=messages.get(problem, problem)
            ),
        )
        return True

    def _confirm_and_set_aside_existing_dir(
        self, dest: Path, error_title: str, source: str
    ) -> tuple[bool, Path | None]:
        """Make room at *dest* for a copy: ``(go ahead, where the old one went)``.

        An existing destination is not deleted here but renamed beside itself,
        so a copy that then fails (a full disk, half-way through a case with
        results) can be undone by ``_finish_replacement``; it is deleted only
        once the copy has succeeded.
        """
        if self._destination_refused(source, dest, error_title):
            return False, None
        if not os.path.lexists(dest):
            return True, None
        if self._replacement_refused(dest, error_title):
            return False, None
        if not self._confirm(
            tr("Destination Already Exists"),
            tr(
                "This case folder already exists:\n{dest}\n\n"
                "Replacing it deletes everything in it ({count} items), permanently. "
                "Nothing of it is merged or kept.\n\nDelete it and replace it with the copy?"
            ).format(dest=dest, count=_count_entries(dest)),
        ):
            return False, None
        # Again, now that the prompt has returned: it can stay open for any
        # length of time, and what is removed must be what was checked.
        if self._destination_refused(source, dest, error_title):
            return False, None
        if not os.path.lexists(dest):
            return True, None
        if self._replacement_refused(dest, error_title):
            return False, None
        aside = dest.with_name(f".{dest.name}.fode-replaced-{secrets.token_hex(4)}")
        try:
            os.rename(dest, aside)
        except OSError as e:
            self._error(error_title, tr("Could not remove existing directory:\n{e}").format(e=e))
            return False, None
        return True, aside

    def _finish_replacement(
        self, aside: Path | None, dest: Path, error_title: str, *, copied: bool
    ) -> None:
        """Delete the folder set aside once its replacement exists, or put it back."""
        if aside is None:
            return
        if copied:
            try:
                shutil.rmtree(aside)
            except OSError as e:
                self._error(
                    error_title,
                    tr(
                        "The copy was made, but the folder it replaced could not be "
                        "removed. It is at:\n{path}\n\n{e}"
                    ).format(path=aside, e=e),
                )
            return
        try:
            if os.path.lexists(dest):
                shutil.rmtree(dest)  # what the failed copy left
            os.rename(aside, dest)
        except OSError as e:
            self._error(
                error_title,
                tr(
                    "The folder that was to be replaced could not be put back. "
                    "It is at:\n{path}\n\n{e}"
                ).format(path=aside, e=e),
            )

    def _copy_case(self, source_dir: str, dest: Path, copy_all: bool) -> list[str]:
        """Copy the case; return the case-relative files left out.

        Copy-all keeps symlinks as symlinks, so a link's outside target is never
        copied in (the new case lists it read-only, like the source did). The
        visible-files copy skips anything whose real location is outside.
        """
        if copy_all:
            # Not the Lesson Recording: a recording carried along is copied by
            # its own move_to, and one left behind must not turn up in the copy.
            shutil.copytree(
                source_dir, str(dest), symlinks=True,
                ignore=shutil.ignore_patterns(LESSON_DIR),
            )
            skipped: list[str] = []
        else:
            skipped = self._copy_visible_files(source_dir, dest).skipped
        # The Cases tab and the Case Browser list the new folder without a refresh,
        # also when the copy is not opened.
        self._case_navigator.notify_added(dest)
        return skipped

    def _run_duplicate(self, source_dir: str, dest: Path, copy_all: bool) -> None:
        go_ahead, aside = self._confirm_and_set_aside_existing_dir(
            dest, tr("Duplicate Error"), source_dir
        )
        if not go_ahead:
            return

        try:
            skipped = self._copy_case(source_dir, dest, copy_all)
        except Exception as e:
            self._finish_replacement(aside, dest, tr("Duplicate Error"), copied=False)
            self._error(tr("Duplicate Error"), tr("Failed to duplicate case:\n{e}").format(e=e))
            return
        self._finish_replacement(aside, dest, tr("Duplicate Error"), copied=True)

        message = tr("Case duplicated to:\n{dest}\n\nOpen the duplicated case now?").format(
            dest=dest
        )
        if skipped:
            message += "\n\n" + _skipped_note(skipped)
        # Opening the copy closes the open case: its unsaved edits are asked
        # about like any other case switch.
        if self._confirm(tr("Duplicate Complete"), message) and self._confirm_discard_if_needed():
            cfg = get_app_config()
            cfg.set_default_case_dir(str(dest.parent))
            cfg.save()
            self._lesson_begin_switch(
                # Any source, the open case or a tutorial: "copy X as Y" is the
                # step a student repeats, and the source path is recorded.
                str(dest), "duplicate",
                source_dir=source_dir, cancellable=False,
            )
            self._load_case_dir(str(dest))
        else:
            self.statusBar().showMessage(
                tr("Duplicated to: {dest}").format(dest=dest), STATUS_NORMAL
            )

    def _run_duplicate_group(
        self, group: CaseGroup, source_dir: str, dest: Path, copy_all: bool
    ) -> None:
        """Copy every case of *group* into the new folder *dest*, then offer to open
        the copy of *source_dir*.

        Only the members are copied, each as Duplicate Case copies one case,
        plus the group folder's own ``All*`` scripts and README when those
        scripts drive the members: the folder may hold cases that have nothing
        to do with the group, and a run directory is not copied for two of them.
        """
        root = group.root
        if root is None:
            return
        title = tr("Duplicate Error")
        go_ahead, aside = self._confirm_and_set_aside_existing_dir(dest, title, root)
        if not go_ahead:
            return
        skipped: list[str] = []
        try:
            dest.mkdir()
            for member in group.members:
                skipped += [
                    f"{member.name}/{rel}"
                    for rel in self._copy_case(member.path, dest / member.name, copy_all)
                ]
            if group.scripts:
                for entry in sorted(os.scandir(root), key=lambda e: e.name):
                    if entry.name.startswith(("All", "README")) and entry.is_file(
                        follow_symlinks=False
                    ):
                        shutil.copy2(entry.path, dest / entry.name)
        except Exception as e:
            self._finish_replacement(aside, dest, title, copied=False)
            self._error(title, tr("Failed to duplicate the case group:\n{e}").format(e=e))
            return
        self._finish_replacement(aside, dest, title, copied=True)
        self._case_navigator.notify_added(dest)

        opened = dest / os.path.basename(os.path.realpath(source_dir))
        message = tr(
            "{count} cases duplicated to:\n{dest}\n\nOpen the copy of '{name}' now?"
        ).format(count=len(group.members), dest=dest, name=opened.name)
        if skipped:
            message += "\n\n" + _skipped_note(skipped)
        # Opening the copy closes the open case: its unsaved edits are asked
        # about like any other case switch.
        if self._confirm(tr("Duplicate Complete"), message) and self._confirm_discard_if_needed():
            cfg = get_app_config()
            cfg.set_default_case_dir(str(dest))
            cfg.save()
            self._lesson_begin_switch(
                str(opened), "duplicate", source_dir=source_dir, cancellable=False,
            )
            self._load_case_dir(str(opened))
        else:
            self.statusBar().showMessage(
                tr("Duplicated to: {dest}").format(dest=dest), STATUS_NORMAL
            )

    # ── save as new case ──────────────────────────────────────────────────────

    def save_as_new_case(self) -> None:
        if not self.state.current_case_dir:
            QMessageBox.information(self, tr("No Case Open"), tr("Please open a case first."))
            return

        self._save_current_buffer()

        dlg = SaveAsNewCaseDialog(self.state.current_case_dir, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        dest = dlg.destination_path
        if dest is None:
            return

        source_dir = self.state.current_case_dir
        go_ahead, aside = self._confirm_and_set_aside_existing_dir(
            dest, tr("Save As Error"), source_dir
        )
        if not go_ahead:
            return

        try:
            skipped = self._copy_case(source_dir, dest, dlg.copy_all_files)
        except Exception as e:
            self._finish_replacement(aside, dest, tr("Save As Error"), copied=False)
            self._error(tr("Save As Error"), tr("Could not copy case files:\n{e}").format(e=e))
            return
        self._finish_replacement(aside, dest, tr("Save As Error"), copied=True)

        errors = self._write_dirty_buffers_to(source_dir, dest, set(skipped))
        if errors:
            # Opening the new case clears every buffer, and these edits are in
            # neither case on disk. The case they belong to stays open.
            parts = [
                tr(
                    "The new case was created, but these unsaved edits could not be "
                    "written to it:\n{errors}"
                ).format(errors="\n".join(errors)),
                tr(
                    "The original case stays open, with the edits still unsaved. "
                    "The new case is at:\n{dest}"
                ).format(dest=dest),
            ]
            if skipped:
                parts.append(_skipped_note(skipped))
            QMessageBox.warning(self, tr("Save As — Partial Failure"), "\n\n".join(parts))
            self.statusBar().showMessage(
                tr("New case created without some unsaved edits: {dest}").format(dest=dest),
                STATUS_WARNING,
            )
            return
        if skipped:
            QMessageBox.warning(self, tr("Save As — Partial Failure"), _skipped_note(skipped))

        cfg = get_app_config()
        cfg.set_default_case_dir(str(dest.parent))
        cfg.save()
        self._lesson_begin_switch(
            str(dest), "save_as", source_dir=source_dir, cancellable=False
        )
        self._load_case_dir(str(dest))
        if skipped:
            done = tr("Saved as new case, with omissions: {dest}").format(dest=dest)
        else:
            done = tr("Saved as new case: {dest}").format(dest=dest)
        self.statusBar().showMessage(done, STATUS_WARNING if skipped else STATUS_NORMAL)

    def _write_dirty_buffers_to(self, source_dir: str, dest: Path, skipped: set[str]) -> list[str]:
        """Write each unsaved buffer of *source_dir* to its place in *dest*.

        Returns one line per buffer not written. Both ends are checked on disk:
        the buffer must belong to a file inside the source case, and in the new
        case the file must be a regular file inside it or a name that can be
        created there. A copy-all keeps links, so a copied link -- or a linked
        directory above the file -- must never take a buffer write.
        """
        source = Path(source_dir)
        errors: list[str] = []
        dirty_texts = {
            p: text
            for p, dirty in self.state.file_dirty.items()
            if dirty and (text := self.state.file_buffers.get(p)) is not None
        }
        conflicts = conflicting_writes(dirty_texts)
        planned: dict[str, tuple[Path, str, bool]] = {}
        for path_str, text in dirty_texts.items():
            if path_str in conflicts:
                errors.append(
                    f"{self._case_relative(path_str) or Path(path_str).name}: "
                    + tr("another unsaved file is the same file on disk")
                )
                continue
            name = Path(path_str).name
            rel = _case_relative_name(path_str, source)
            if rel is None:
                errors.append(f"{name}: " + tr("not part of the case"))
                continue
            if (str(rel) in skipped or not is_inside_case(str(rel))
                    or not writable(path_str, source)
                    or not _names_same_file(path_str, source / rel)):
                errors.append(f"{rel}: " + tr("leads outside the case directory"))
                continue
            dest_file = dest / rel
            exists = os.path.lexists(dest_file)
            if not (editable(dest_file, dest) if exists else creatable(dest_file, dest)):
                errors.append(f"{rel}: " + tr("leads outside the new case directory"))
                continue
            planned[str(dest_file)] = (rel, text, exists)
        # Two source files can be one file in the new case (names differing
        # only in letter case, copied to a filesystem that ignores it).
        collisions = conflicting_writes({d: text for d, (_, text, _) in planned.items()})
        for dest_name, (rel, text, exists) in planned.items():
            if dest_name in collisions:
                errors.append(f"{rel}: " + tr("another unsaved file is the same file on disk"))
                continue
            try:
                Path(dest_name).parent.mkdir(parents=True, exist_ok=True)
                write_foam_file(dest_name, text, exclusive=not exists)
            except Exception as e:
                errors.append(f"{rel}: {e}")
        return errors

    # ── helpers ───────────────────────────────────────────────────────────────

    def _confirm_open_dir(self, directory: str) -> bool:
        """Return True if the directory should be opened (valid or user confirmed)."""
        if is_openfoam_case(directory):
            return True
        reply = QMessageBox.warning(
            self,
            tr("Possibly Not an OpenFOAM Case"),
            tr(
                "The selected directory does not contain 'system' or 'constant':\n\n"
                "{directory}\n\n"
                "This may not be a valid OpenFOAM case.\nOpen anyway?"
            ).format(directory=directory),
            QMessageBox.StandardButton.Open | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return reply == QMessageBox.StandardButton.Open

    def _copy_visible_files(self, source_dir: str, dest: Path) -> CopyReport:
        return copy_visible_files(source_dir, dest)

    # ── settings ──────────────────────────────────────────────────────────────

    def set_default_case_directory(self) -> None:
        app_config = get_app_config()
        directory = QFileDialog.getExistingDirectory(
            self,
            tr("Select Default Case Directory"),
            app_config.get_default_case_dir() or "",
        )
        if directory:
            app_config.set_default_case_dir(directory)
            app_config.save()
            QMessageBox.information(
                self,
                tr("Directory Saved"),
                tr(
                    "Default case directory set to:\n{directory}\n\n"
                    "This directory will be used as the initial location when opening cases."
                ).format(directory=directory),
            )

    def manage_case_library(self) -> None:
        cfg = get_app_config()
        dialog = CaseLibraryDialog(cfg.get_user_library_dirs(), self)
        dialog.exec()
        new_dirs = dialog.library_dirs
        if new_dirs != cfg.get_user_library_dirs():
            for d in cfg.get_user_library_dirs():
                cfg.remove_case_library_dir(d)
            for d in new_dirs:
                cfg.add_case_library_dir(d)
            cfg.save()

    def reset_window_size(self) -> None:
        if self._confirm(
            tr("Reset Window Size"),
            tr("Reset window size to default ({w}x{h})?").format(
                w=DEFAULT_WINDOW_WIDTH, h=DEFAULT_WINDOW_HEIGHT
            ),
        ):
            self.resize(DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT)
            cfg = get_app_config()
            cfg.set_window_size(DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT)
            # Otherwise the next session restore reapplies the saved geometry
            # and the window comes back the size just reset away from.
            cfg.clear_session_geometry()
            cfg.save()
            QMessageBox.information(
                self,
                tr("Size Reset"),
                tr("Window size has been reset to default ({w}x{h}).").format(
                    w=DEFAULT_WINDOW_WIDTH, h=DEFAULT_WINDOW_HEIGHT
                ),
            )

    def reset_all_settings(self) -> None:
        dialog = ResetSettingsDialog(self)
        dialog.exec()
        if dialog.app_settings_reset:
            self.resize(DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT)


    # ── foamMonitor launcher ──────────────────────────────────────────────────


def _case_relative_name(path: str, case: Path) -> Path | None:
    """*path* as a name under *case* with ``.`` and ``..`` folded away, or None.

    An ``#include "../constant/x"`` is listed as ``system/../constant/x``; Save
    writes it, so Save As must carry it too, as ``constant/x``. Folding is
    textual, which is only right when no link sits before the ``..`` --
    :func:`_names_same_file` is the check that it was.
    """
    try:
        return Path(os.path.normpath(path)).relative_to(Path(os.path.normpath(case)))
    except ValueError:
        return None


def _names_same_file(path: str, folded: Path) -> bool:
    """True when the folded name is the file *path* names (or *path* had nothing to fold)."""
    if Path(path) == folded:
        return True
    try:
        return os.path.samefile(path, folded)
    except OSError:
        return False


def _count_entries(directory: Path, limit: int = 100_000) -> str:
    """How many files and folders *directory* holds, as text for a question.

    The number is what makes "everything in it" concrete. Counting stops at
    *limit* (shown as "more than …") so a huge tree cannot stall the prompt.
    """
    count = 0
    for _root, dirs, files in os.walk(directory):
        count += len(dirs) + len(files)
        if count > limit:
            return tr("more than {count}").format(count=limit)
    return str(count)


def _skipped_note(skipped: list[str]) -> str:
    """The files a copy left out because they lead outside the case."""
    shown = skipped[:10]
    more = len(skipped) - len(shown)
    lines = "\n".join(shown) + (f"\n… (+{more})" if more else "")
    return tr("Not copied — these lead outside the case directory:\n{files}").format(files=lines)
