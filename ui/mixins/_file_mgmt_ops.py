# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

import os
import re
import shutil
import stat
import tempfile
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QDialog,
    QInputDialog,
    QMessageBox,
)

from foam.include_resolver import ResolvedInclude
from foam.utils import read_foam_file, write_foam_file
from i18n import tr
from services.backup_files import find_backup_files
from services.case_files_config import CaseFilesConfig
from services.case_loader import TARGET_FILES, list_case_files
from services.case_paths import (
    case_root_changed,
    creatable,
    removable,
    removable_tree,
    writable,
)
from services.include_scan import copy_destination_for, resolve_directive_text
from ui.dialogs.add_files_dialog import AddFilesDialog
from ui.dialogs.clean_backups_dialog import CleanBackupsDialog
from ui.dialogs.manage_extra_files_dialog import ManageExtraFilesDialog
from ui.layout_constants import STATUS_NORMAL, STATUS_SHORT, STATUS_WARNING
from ui.mixins._ui_ops import CHOICE_CANCEL
from ui.panels.file_list_panel import display_file_name, group_display_name
from ui.plain_text import escape

if TYPE_CHECKING:
    from ui.mixins._protocol import MainWindowProtocol as _Base
else:
    _Base = object


class _FileManagementOpsMixin(_Base):
    """File-management operations: create, add, backup, delete, duplicate, clean."""

    def _prompt_new_filename(
        self, title: str, prompt: str, dest_dir: str | Path, default: str = ""
    ) -> Path | None:
        """Ask for a new file name in *dest_dir*; None if cancelled or rejected.

        The three refusals -- empty, contains a path separator, already exists -- are
        reported on the status bar rather than in a dialog, and each returns None, so a
        caller only has to check for that. Deliberately not shared with
        `_on_copy_into_case_requested`, which *accepts* separators because it takes a
        case-relative path and does its own containment check.
        """
        name, ok = QInputDialog.getText(self, title, prompt, text=default)
        if not ok:
            return None
        name = name.strip()
        if not name:
            self.statusBar().showMessage(tr("File name must not be empty."), STATUS_WARNING)
            return None
        if "/" in name or "\\" in name:
            self.statusBar().showMessage(
                tr("File name must not contain path separators."), STATUS_WARNING
            )
            return None
        dest = Path(dest_dir) / name
        if dest.exists():
            self.statusBar().showMessage(
                tr("File already exists: {name}").format(name=dest.name), STATUS_WARNING
            )
            return None
        return dest

    def _on_create_file_requested(self, case_dir: str, group: str) -> None:
        target = self._prompt_new_filename(
            tr("New File"),
            tr("File name (will be created in {group}/):").format(
                group=group_display_name(group)
            ),
            Path(case_dir) / group,
        )
        if target is None or self._create_refused(target):
            return

        try:
            with self._lesson_action(
                "file_op", {"op": "create", "files": [str(Path(group) / target.name)]}
            ):
                target.parent.mkdir(parents=True, exist_ok=True)
                write_foam_file(target, _foamfile_template(group, target.name), exclusive=True)
        except OSError as e:
            self._error(tr("Create File Error"), tr("Could not create file:\n{e}").format(e=e))
            return

        self._list_new_file(target)
        self._reload_file_list()
        created_rel = str(Path(group) / target.name)  # normalizes './x' to 'x' for case root
        self.statusBar().showMessage(tr("Created: {name}").format(name=created_rel), STATUS_SHORT)
        self.file_list_panel.select_file(str(target))

    def _on_add_file_requested(self, case_dir: str, group: str) -> None:
        if self._case_folder_replaced():
            return
        cfg = CaseFilesConfig(case_dir)
        extra = cfg.get_extra_files() or None
        extra_dirs = cfg.get_extra_dirs() or None
        loaded_set = set(list_case_files(case_dir, extra, extra_dirs or None))

        dialog = AddFilesDialog(case_dir, group, loaded_set, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        selected = dialog.selected_paths
        if not selected:
            return

        if self._case_folder_replaced():  # again, after the dialog
            return
        base = Path(case_dir)
        config = CaseFilesConfig(case_dir)
        for abs_path in selected:
            try:
                rel = str(Path(abs_path).relative_to(base))
                config.add_file(rel)
            except ValueError:
                pass
        config.save()
        if case_dir == self.state.current_case_dir:
            # Only the list changes. Loading the case again would clear every
            # buffer, and with them the unsaved edits, without a question.
            self.state.case_files_config = CaseFilesConfig(case_dir)
            self._reload_file_list()
        else:
            self._load_case_dir(case_dir)
        self.statusBar().showMessage(
            tr("Added {n} file(s) to the file list.").format(n=len(selected)), STATUS_SHORT
        )

    def _case_folder_replaced(self) -> bool:
        """Report and return True when the open case's folder is no longer the one opened.

        For actions that end by reloading the case: the reload would pin the
        new folder and clear the buffers, which only Open and Reload Case --
        the user's own decision -- may do.
        """
        case_dir = self.state.current_case_dir
        if not case_dir or not case_root_changed(case_dir):
            return False
        self.statusBar().showMessage(_not_written_message(case_dir, ""), STATUS_WARNING)
        return True

    def _read_only_refused(self, path: str) -> bool:
        """Report and return True when ``path`` is an out-of-case include.

        Every operation these guards protect writes to the file or beside it,
        which for such a path means inside the OpenFOAM installation.
        """
        if not self._is_read_only(path):
            return False
        if path in self.state.binary_files:
            self.statusBar().showMessage(
                tr("Read-only file — binary data cannot be edited as text: {name}").format(
                    name=Path(path).name
                ),
                STATUS_WARNING,
            )
            return True
        self.statusBar().showMessage(
            tr("Read-only file — outside the case directory: {name}").format(
                name=Path(path).name
            ),
            STATUS_WARNING,
        )
        return True

    def _edit_refused(self, path: str) -> bool:
        """Report and return True unless Save may write ``path`` right now.

        The read-only set is worked out when the file list loads; this checks
        the disk again just before writing, so a link changed since cannot
        lead a save outside the case. See services/case_paths.py.
        """
        if self._read_only_refused(path):
            return True
        case_dir = self.state.current_case_dir
        if case_dir and writable(path, case_dir):
            return False
        self.statusBar().showMessage(
            _not_written_message(case_dir, display_file_name(path)), STATUS_WARNING
        )
        return True

    def _create_refused(self, path: str | Path) -> bool:
        """Report and return True unless a new file may be made at ``path``.

        Nothing may already have the name (a dangling link included) and the
        directory it goes in must be inside the case. The caller then
        creates it exclusively, so the name cannot be taken in between.
        """
        case_dir = self.state.current_case_dir
        if case_dir and creatable(path, case_dir):
            return False
        name = display_file_name(str(path))
        if os.path.lexists(path):
            msg = tr("File already exists: {name}").format(name=name)
        else:
            msg = _not_written_message(case_dir, name)
        self.statusBar().showMessage(msg, STATUS_WARNING)
        return True

    def _create_backup(self, path: str) -> bool:
        """Write a .bak_<timestamp> copy. Returns True on success."""
        if self._read_only_refused(path):
            return False
        p = Path(path)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = p.parent / f"{p.name}.bak_{timestamp}"
        if self._create_refused(backup_path):
            return False

        # The open file's buffer is as old as its last switch or save: what
        # the editor holds now is what "includes unsaved edits" promises.
        self._save_current_buffer()
        if path in self.state.file_buffers:
            content = self.state.file_buffers[path]
            has_unsaved = self._is_dirty(path)
        else:
            try:
                content = read_foam_file(p)
            except Exception as e:
                self._error(tr("Backup Error"), tr("Could not read file:\n{e}").format(e=e))
                return False
            has_unsaved = False

        try:
            with self._lesson_action(
                "file_op", {"op": "backup", "files": [self._lesson_rel(backup_path)]}
            ):
                # Same format as the source, so renaming the backup back restores it.
                write_foam_file(
                    backup_path, content, compress=p.name.endswith(".gz"), exclusive=True, like=p
                )
        except Exception as e:
            self._error(tr("Backup Error"), tr("Could not write backup:\n{e}").format(e=e))
            return False

        rel = display_file_name(str(backup_path))
        suffix = tr(" (includes unsaved edits)") if has_unsaved else ""
        self.statusBar().showMessage(
            tr("Backup created: {rel}{suffix}").format(rel=rel, suffix=suffix), STATUS_NORMAL
        )
        return True

    def _on_backup_file_requested(self, path: str) -> None:
        self._create_backup(path)

    def _on_manage_extra_files(self) -> None:
        if not self.state.case_files_config:
            return

        old_dirs = self.state.case_files_config.get_extra_dirs()
        dlg = ManageExtraFilesDialog(
            self.state.case_files_config.get_extra_files(),
            extra_dirs=old_dirs,
            case_dir=self.state.current_case_dir,
            parent=self,
        )
        dlg.exec()

        changed = False
        for rel_path in dlg.removed_files:
            self.state.case_files_config.remove_file(rel_path)
            changed = True

        new_dirs = dlg.result_dirs
        old_dir_map = dict(old_dirs)
        old_paths = set(old_dir_map)
        new_paths = {p for p, _ in new_dirs}
        for p in old_paths - new_paths:
            self.state.case_files_config.remove_dir(p)
            changed = True
        for p, r in new_dirs:
            if p not in old_paths or old_dir_map.get(p) != r:
                self.state.case_files_config.add_dir(p, r)
                changed = True

        if changed:
            self.state.case_files_config.save()
            self._reload_file_list()
            parts = []
            if dlg.removed_files:
                parts.append(f"{len(dlg.removed_files)} file(s) removed")
            removed_n = len(old_paths - new_paths)
            added_n = len(new_paths - old_paths)
            toggled_n = sum(
                1 for p, r in new_dirs
                if p in old_paths and old_dir_map.get(p) != r
            )
            if removed_n:
                parts.append(f"{removed_n} directory(s) removed")
            if added_n:
                parts.append(f"{added_n} directory(s) added")
            if toggled_n:
                parts.append(f"{toggled_n} directory(s) updated")
            self.statusBar().showMessage(", ".join(parts) + ".", STATUS_SHORT)

    def _on_viewer_kind_requested(self, abs_path: str, kind: str) -> None:
        """Pin *abs_path* to a 3-D overlay, or return it to automatic when *kind* is "".

        Stored per case rather than per session: the choice is a fact about the case's
        files (this `sample-extra` is a sampling dict), so it belongs beside the extra-file
        list in .foam-editor-files.json and travels with the case directory.
        """
        config = self.state.case_files_config
        case_dir = self.state.current_case_dir
        if config is None or not case_dir:
            return
        try:
            rel = str(Path(abs_path).relative_to(case_dir))
        except ValueError:
            # An out-of-case include: nothing to write it to, and the file is read-only.
            return
        if config.get_viewer_kind(rel) == kind:
            return
        config.set_viewer_kind(rel, kind)
        config.save()

        # Drop the file's old contribution before re-dispatching. Re-rendering alone
        # cannot remove it: the overlay it used to feed is not the one being written now,
        # and when the override is cleared to "automatic" there may be no dispatch at all.
        if self.block_mesh_panel is not None:
            self.block_mesh_panel.forget_file(abs_path)
        root = self.state.parsed_roots.get(abs_path) or self._cache_parsed_root(abs_path)
        if root is not None:
            self._update_block_mesh_viewer(abs_path, root)
        self._update_bm_side_by_side_btn()
        self._reload_file_list()
        self.statusBar().showMessage(
            tr("3-D view: {name} is now shown as {kind}.").format(
                name=Path(abs_path).name, kind=kind or tr("automatic")
            ),
            STATUS_NORMAL,
        )

    def _list_new_file(self, path: str | Path) -> None:
        """Keep a file FoDE has just made in the file list.

        Recorded as an extra file of the case, unless a listing rule finds it
        anyway: a name the list always shows, or a folder that is listed whole.
        """
        config = self.state.case_files_config
        rel = self._case_relative(path)
        if config is None or rel is None or rel in TARGET_FILES:
            return
        parent = Path(rel).parent
        if self._is_auto_scan_group(str(parent) if parent.parts else ""):
            return
        config.add_file(rel)
        config.save()

    def _unlist_file(self, path: str, *, save: bool = True) -> None:
        """Take *path* out of the case's extra files, if it is one."""
        config = self.state.case_files_config
        rel = self._case_relative(path)
        if config is None or rel is None:
            return
        config.remove_file(rel)
        if save:
            config.save()

    def _on_remove_extra_file(self, abs_path: str) -> None:
        if not self.state.case_files_config or self._case_relative(abs_path) is None:
            return
        self._unlist_file(abs_path)
        self._reload_file_list()
        self.statusBar().showMessage(
            tr("Removed from extra files: {name}").format(name=display_file_name(abs_path)),
            STATUS_SHORT,
        )

    def _on_delete_file_requested(self, path: str) -> None:
        if self._read_only_refused(path):
            return
        is_dirty = self._is_dirty(path)

        info = tr("This action cannot be undone.")
        if is_dirty:
            info = tr("This file has unsaved changes.\nThis action cannot be undone.")
        choice = self._choose(
            tr("Delete File"),
            tr("Delete <b>{name}</b> from disk?").format(name=escape(display_file_name(path))),
            [
                ("backup", tr("Backup && Delete"), QMessageBox.ButtonRole.ActionRole),
                ("delete", tr("Delete"), QMessageBox.ButtonRole.DestructiveRole),
            ],
            icon=QMessageBox.Icon.Warning, informative=info, default=CHOICE_CANCEL,
            rich=True,
        )
        if choice is None:
            return

        if choice == "backup":
            if not self._create_backup(path):
                return

        case_dir = self.state.current_case_dir
        if not case_dir or not removable(path, case_dir):
            self.statusBar().showMessage(
                tr("Not deleted — {name} is not inside the case directory.").format(
                    name=display_file_name(path)
                ),
                STATUS_WARNING,
            )
            return
        try:
            with self._lesson_action("file_op", {"op": "delete", "files": [self._lesson_rel(path)]}):
                os.unlink(path)  # the entry itself: a symlink goes, never its target
        except OSError as e:
            self._error(tr("Delete Error"), tr("Could not delete file:\n{e}").format(e=e))
            return

        self._unlist_file(path)
        self._forget_file(path)
        self._reload_file_list()
        self._reload_boundary_panel()
        self.statusBar().showMessage(
            tr("Deleted: {name}").format(name=display_file_name(path)), STATUS_SHORT
        )

    def _on_duplicate_file_requested(self, path: str) -> None:
        if self._read_only_refused(path):
            return  # the copy would land beside the source, outside the case
        p = Path(path)
        dest = self._prompt_new_filename(
            tr("Duplicate File"),
            tr("New file name (in {dir}/):").format(dir=p.parent.name),
            p.parent,
            default=p.name,
        )
        if dest is None:
            return

        self._save_current_buffer()  # the open file's buffer may be behind the editor
        if self._is_dirty(path):
            choice = self._choose(
                tr("Unsaved Changes"),
                tr("{name} has unsaved changes.").format(name=display_file_name(path)),
                [
                    ("save", tr("Save and Duplicate"), QMessageBox.ButtonRole.AcceptRole),
                    (
                        "unsaved", tr("Duplicate with Unsaved Changes"),
                        QMessageBox.ButtonRole.ActionRole,
                    ),
                ],
                icon=QMessageBox.Icon.NoIcon,
                informative=tr("How would you like to duplicate this file?"),
            )
            if choice is None:
                return
            if choice == "save":
                # save_file saves the file on screen, which need not be this one.
                if path == self.state.current_file:
                    self.save_file()
                else:
                    self._save_buffered_file(path)
                if self._is_dirty(path):
                    return  # refused or failed, and said so: nothing is duplicated

        content = self.state.file_buffers.get(path)
        if content is None:
            try:
                content = read_foam_file(p)
            except Exception as e:
                self._error(tr("Duplicate Error"), tr("Could not read file:\n{e}").format(e=e))
                return

        content = re.sub(r'(object\s+)\S+;', rf'\g<1>{dest.name};', content, count=1)

        if self._create_refused(dest):
            return
        try:
            with self._lesson_action(
                "file_op", {"op": "duplicate", "files": [self._lesson_rel(dest)]}
            ):
                write_foam_file(dest, content, exclusive=True, like=p)
        except OSError as e:
            self._error(tr("Duplicate Error"), tr("Could not write file:\n{e}").format(e=e))
            return

        self._list_new_file(dest)
        self._reload_file_list()
        self.statusBar().showMessage(
            tr("Duplicated: {src} → {dst}").format(src=p.name, dst=dest.name), STATUS_SHORT
        )
        self.file_list_panel.select_file(str(dest))

    def _on_copy_into_case_requested(self, src_path: str) -> None:
        """Copy a read-only file into the case so it can be edited.

        Offered for every read-only row: an `#include` target outside the case,
        or a case file whose real location is outside (a symlink, or a file
        under a linked directory). For an include the destination follows
        `include_scan.copy_destination_for`, which puts the copy where OpenFOAM
        will pick it up in preference to the original. A row that is itself a
        symlink is offered its own name: the link is replaced by a copy of the
        file it points to, which is left unchanged.
        """
        case_dir = self.state.current_case_dir
        if not case_dir:
            return
        src = Path(src_path)
        ref = None
        if self.state.current_case_dir:
            resolved = self._resolved_include_for(src_path)
            ref = resolved.ref if resolved is not None else None
        own_link = ref is None and src.is_symlink() and self._case_relative(src) is not None
        default_dest = src if own_link else copy_destination_for(src, Path(case_dir), ref)
        rel_default = default_dest.relative_to(Path(case_dir))

        new_rel, ok = QInputDialog.getText(
            self,
            tr("Copy into Case"),
            tr("Copy {name} into the case as:").format(name=src.name),
            text=str(rel_default),
        )
        if not ok:
            return
        new_rel = new_rel.strip()
        if not new_rel:
            self.statusBar().showMessage(tr("File name must not be empty."), STATUS_WARNING)
            return

        # Normalise before the containment check: Path.relative_to is purely
        # lexical, so "<case>/../escaped" would otherwise pass it.
        dest = Path(os.path.normpath(Path(case_dir) / new_rel))
        try:
            dest.relative_to(Path(case_dir))
        except ValueError:
            self.statusBar().showMessage(
                tr("Destination must be inside the case directory."), STATUS_WARNING
            )
            return
        replace_link = own_link and dest == Path(os.path.normpath(src))
        target = os.path.realpath(src)  # what the question below shows
        if replace_link:
            if not removable(dest, case_dir):
                self._create_refused(dest)
                return
            if not self._confirm(
                tr("Copy into Case"),
                tr(
                    "Replace the link {rel} with a copy of the file it points to?\n\n"
                    "{target}\n\nThat file is not changed."
                ).format(rel=new_rel, target=target),
            ):
                return
        elif self._create_refused(dest):
            return

        try:
            if replace_link:
                if not removable(dest, case_dir):  # again, after the prompt
                    self._create_refused(dest)
                    return
                if not dest.is_symlink() or os.path.realpath(dest) != target:
                    # The copy must be of the file the question named.
                    self.statusBar().showMessage(
                        tr("Not copied — the link {rel} changed while the question was open.")
                        .format(rel=new_rel),
                        STATUS_WARNING,
                    )
                    return
                with self._lesson_action(
                    "file_op", {"op": "copy_into_case", "files": [self._lesson_rel(dest)]}
                ):
                    _replace_link_with_copy(dest, Path(target))
            else:
                with self._lesson_action(
                    "file_op", {"op": "copy_into_case", "files": [self._lesson_rel(dest)]}
                ):
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    _copy_exclusive(src, dest)
        except OSError as e:
            self._error(tr("Copy Error"), tr("Could not copy file:\n{e}").format(e=e))
            return

        # Register explicitly: the include scan would re-surface the copy, but
        # only for as long as the directive still points at it.
        self._list_new_file(dest)
        self._reload_file_list()
        self.statusBar().showMessage(
            tr("Copied into case: {name}").format(name=str(dest.relative_to(Path(case_dir)))),
            STATUS_NORMAL,
        )
        self.file_list_panel.select_file(str(dest))

    def _resolved_include_for(self, target_path: str) -> ResolvedInclude | None:
        """Find the directive in the open file that pulled in ``target_path``.

        Used only to pick a copy destination, so a miss is harmless: the
        fallback destination is `system/<name>`.
        """
        case_dir = self.state.current_case_dir
        source = self.state.current_file
        if not case_dir or not source:
            return None
        text = self._current_text(source, fallback=False)
        if text is None:
            return None
        for line in text.splitlines():
            resolved = resolve_directive_text(line, source, case_dir)
            if resolved is not None and resolved.path == Path(target_path):
                return resolved
        return None

    def _on_duplicate_dir_requested(self, case_dir: str, src: str, dst: str) -> None:
        src_path = Path(case_dir) / src
        dst_path = Path(case_dir) / dst
        if not removable_tree(src_path, case_dir) or not creatable(dst_path, case_dir):
            # removable_tree: a real directory inside the case, not a link to one.
            self.statusBar().showMessage(
                tr("Not duplicated — '{src}/' or '{dst}/' is not inside the case directory, "
                   "or '{dst}/' already exists.").format(src=src, dst=dst),
                STATUS_WARNING,
            )
            return
        if not self._confirm(
            tr("Duplicate Directory"),
            tr(
                "Duplicate '{src}/' to '{dst}/'?\n\nSource:      {src_path}\nDestination: {dst_path}"
            ).format(src=src, dst=dst, src_path=src_path, dst_path=dst_path),
        ):
            return
        # Again after the prompt: the copy must go where the check looked.
        if not removable_tree(src_path, case_dir) or not creatable(dst_path, case_dir):
            self.statusBar().showMessage(
                tr("Not duplicated — '{src}/' or '{dst}/' is not inside the case directory, "
                   "or '{dst}/' already exists.").format(src=src, dst=dst),
                STATUS_WARNING,
            )
            return
        try:
            with self._lesson_action(
                "file_op", {"op": "duplicate_dir", "files": [dst.rstrip("/") + "/"]}
            ):
                # Links stay links: their targets' contents are not copied in.
                shutil.copytree(str(src_path), str(dst_path), symlinks=True)
        except Exception as e:
            self._error(
                tr("Duplicate Error"),
                tr("Failed to duplicate directory:\n{e}").format(e=e)
            )
            return
        self._reload_file_list()
        self.statusBar().showMessage(
            tr("Duplicated: {src} → {dst}").format(src=src + "/", dst=dst + "/"), STATUS_SHORT
        )

    def _on_delete_dir_requested(self, case_dir: str, group: str) -> None:
        dir_path = Path(case_dir) / group
        orig_path = Path(case_dir) / "0.orig"

        if not orig_path.exists():
            QMessageBox.warning(
                self,
                tr("Cannot Delete"),
                tr("The '0.orig' directory does not exist.\n\nDeletion aborted to prevent data loss."),
            )
            return

        question = tr(
            "Delete the '{group}/' directory and all its contents?\n\n{path}\n\nThis cannot be undone."
        ).format(group=group, path=dir_path)
        unsaved = sorted(
            os.path.relpath(p, case_dir)
            for p in self._dirty_paths(include_read_only=True)
            if Path(p).is_relative_to(dir_path)
        )
        if unsaved:
            # Their buffers are dropped with the directory; say so before, not never.
            shown = ", ".join(unsaved[:5]) + (", …" if len(unsaved) > 5 else "")
            question += "\n\n" + tr(
                "Unsaved changes in {n} file(s) there will be lost too: {files}"
            ).format(n=len(unsaved), files=shown)
        reply = QMessageBox.warning(
            self,
            tr("Delete Directory"),
            question,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        if not removable_tree(dir_path, case_dir):
            self.statusBar().showMessage(
                tr("Not deleted — '{group}/' is not a directory inside the case.").format(
                    group=group
                ),
                STATUS_WARNING,
            )
            return

        affected = [p for p in list(self.state.file_buffers) if Path(p).is_relative_to(dir_path)]
        for path in affected:
            self._forget_file(path)

        try:
            with self._lesson_action(
                "file_op", {"op": "delete_dir", "files": [group.rstrip("/") + "/"]}
            ):
                shutil.rmtree(str(dir_path))
        except OSError as e:
            self._error(tr("Delete Error"), tr("Could not delete directory:\n{e}").format(e=e))
            return

        self._reload_file_list()
        self._reload_boundary_panel()
        self.statusBar().showMessage(tr("Deleted: {name}").format(name=group+"/"), STATUS_SHORT)

    def _on_clean_backups(self) -> None:
        if not self.state.current_case_dir:
            return

        backups = find_backup_files(self.state.current_case_dir)
        dlg = CleanBackupsDialog(backups, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        paths = dlg.paths_to_delete
        if not paths:
            return

        errors: list[str] = []
        deleted_count = 0
        case_dir = self.state.current_case_dir
        with self._lesson_action(
            "file_op", {"op": "clean_backups", "files": [self._lesson_rel(p) for p in paths]}
        ):
            for path in paths:
                if not removable(path, case_dir):
                    errors.append(f"{Path(path).name}: " + tr("not inside the case directory"))
                    continue
                try:
                    os.unlink(path)
                    deleted_count += 1
                except OSError as e:
                    errors.append(f"{Path(path).name}: {e}")

        for path in paths:
            self._unlist_file(path, save=False)
            self._forget_file(path)

        if self.state.case_files_config:
            self.state.case_files_config.save()

        self._reload_file_list()
        self._reload_boundary_panel()

        if errors:
            QMessageBox.warning(
                self,
                tr("Delete Errors"),
                tr("Some files could not be deleted:\n{errors}").format(errors="\n".join(errors)),
            )

        self.statusBar().showMessage(tr("Deleted {n} backup file(s).").format(n=deleted_count), STATUS_SHORT)


def _not_written_message(case_dir: str | None, name: str) -> str:
    """Why a write was refused: the case folder itself changed, or the file leads out."""
    if case_dir and case_root_changed(case_dir):
        return tr(
            "Not written — the case folder was replaced on disk since it was opened. "
            "Reload the case (Case > Reload Case)."
        )
    return tr("Not written — {name} leads outside the case directory.").format(name=name)


def _copy_exclusive(src: Path, dest: Path) -> None:
    """Copy *src*'s bytes to a new file *dest*, failing if any entry has the name.

    ``shutil.copy2`` would follow a symlink planted at *dest*. The bytes are
    copied as they are, so a ``.gz`` include stays compressed.
    """
    with open(src, "rb") as fin, open(dest, "xb") as fout:
        shutil.copyfileobj(fin, fout)
    try:
        shutil.copystat(src, dest)
    except OSError:
        pass  # the timestamps are a courtesy; the copy is what matters


def _replace_link_with_copy(link: Path, target: Path) -> None:
    """Put a copy of *target*, the file *link* points to, in the link's place.

    The copy is written beside the link under a random, exclusively created
    name and renamed over it only when complete (``os.replace`` replaces the
    link itself, never its target). A failed read or write therefore leaves
    the link as it was, and no partial file under its name.
    """
    fd, tmp = tempfile.mkstemp(dir=link.parent, prefix=f".{link.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fout, open(target, "rb") as fin:
            shutil.copyfileobj(fin, fout)
        # The point of the copy is to edit it: keep the mode, but owner-writable.
        os.chmod(tmp, stat.S_IMODE(os.stat(target).st_mode) | stat.S_IWUSR)
        os.replace(tmp, link)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _foamfile_template(group: str, filename: str) -> str:
    """Return a minimal FoamFile dictionary header for a newly created file."""
    return (
        "FoamFile\n"
        "{\n"
        "    version     2.0;\n"
        "    format      ascii;\n"
        "    class       dictionary;\n"
        f'    location    "{group}";\n'
        f"    object      {filename};\n"
        "}\n"
        "// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //\n"
    )
