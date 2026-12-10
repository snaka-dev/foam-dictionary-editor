# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QDialog, QMessageBox

from foam.boundary_patch import (
    append_new_patch,
    find_boundary_field,
    find_patch,
    find_rename_targets,
    parse_patch_content,
    patch_inner_text,
    remove_patch,
    set_patch_children,
)
from foam.nodes import FoamNode
from foam.utils import read_foam_file
from i18n import tr
from model.boundary_model import extract_boundary
from services.case_loader import FIELD_DIRS
from ui.dialogs.boundary_edit_dialog import BoundaryEditDialog
from ui.dialogs.rename_boundary_dialog import RenameBoundaryDialog
from ui.layout_constants import STATUS_NORMAL, STATUS_SHORT, STATUS_WARNING

# A patch list is a few kilobytes; anything far larger is not read for a note.
_MESH_BOUNDARY_MAX_BYTES = 8 * 1024 * 1024

if TYPE_CHECKING:
    from ui.mixins._protocol import MainWindowProtocol as _Base
else:
    _Base = object


class _BoundaryOpsMixin(_Base):
    """Boundary view population and patch-level edit operations."""

    # ── panel population ──────────────────────────────────────────────────────

    def _available_field_dirs(self) -> list[str]:
        if not self.state.current_case_dir:
            return []
        result: list[str] = []
        for base in FIELD_DIRS:
            d = Path(self.state.current_case_dir) / base
            if not d.is_dir():
                continue
            result.append(base)
            for sub in sorted(d.iterdir(), key=lambda x: x.name.lower()):
                if sub.is_dir() and any(f.is_file() for f in sub.iterdir()):
                    result.append(f"{base}/{sub.name}")
        return result

    def _reload_boundary_panel(self) -> None:
        if not self.state.current_case_dir:
            self.boundary_panel.clear()
            return
        available = self._available_field_dirs()
        if not available:
            self.boundary_panel.clear()
            return
        field_roots: dict[str, FoamNode] = {}
        for dir_name in available:
            d = Path(self.state.current_case_dir) / dir_name
            if not d.is_dir():
                continue
            for p in sorted(d.iterdir(), key=lambda x: x.name.lower()):
                if p.is_file():
                    path = str(p)
                    if path not in self.state.parsed_roots:
                        self._cache_parsed_root(path)
                    root = self.state.parsed_roots.get(path)
                    if root is not None:
                        field_roots[path] = root

        case_base = Path(self.state.current_case_dir)
        dirs_with_fields = [
            d for d in available
            if any(Path(p).parent == case_base / d for p in field_roots)
        ]
        if not dirs_with_fields:
            self.boundary_panel.clear()
            return
        self.boundary_panel.load_case(field_roots, self.state.current_case_dir, dirs_with_fields)

    # ── patch edit signals ────────────────────────────────────────────────────

    def _on_patch_edit_requested(self, path: str, patch_name: str, patch_node: object) -> None:
        if self._read_only_refused(path):
            return  # outside the case: the edit could never be saved
        root = self.state.parsed_roots.get(path)
        if root is None:
            return

        live_patch = extract_boundary(root).get(patch_name)
        if live_patch is None:
            QMessageBox.warning(
                self, tr("Boundary Not Found"),
                tr("Patch '{name}' not found in {file}.").format(name=patch_name, file=Path(path).name),
            )
            return

        field_name = Path(path).name
        original_text = patch_inner_text(live_patch)
        dlg = BoundaryEditDialog(field_name, patch_name, live_patch, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        new_type = dlg.new_type

        if dlg.is_complex_mode:
            type_node = next((c for c in live_patch.children if c.name == "type"), None)
            current_type = str(type_node.value) if type_node and type_node.value is not None else ""
            if not new_type or new_type == current_type:
                return
            self._checkpoint_for_undo([path])
            if type_node is not None:
                type_node.value = new_type
                type_node.modified = True
            live_patch.modified = True
        else:
            if dlg.new_dict_text.strip() == original_text.strip():
                return
            try:
                new_children = parse_patch_content(dlg.new_dict_text)
            except Exception as e:
                QMessageBox.warning(
                    self, tr("Parse Error"), tr("Could not parse patch content:\n{e}").format(e=e)
                )
                return
            self._checkpoint_for_undo([path])
            set_patch_children(live_patch, new_children)

        self._apply_boundary_root_change(path, root)
        self.statusBar().showMessage(
            tr("Boundary updated: {file} / {patch}").format(file=Path(path).name, patch=patch_name),
            STATUS_SHORT,
        )

    def _on_patch_create_requested(self, path: str, patch_name: str) -> None:
        if self._read_only_refused(path):
            return  # outside the case: the edit could never be saved
        root = self.state.parsed_roots.get(path)
        if root is None:
            return

        field_name = Path(path).name
        empty_patch = FoamNode(name=patch_name, node_type="dictionary")
        dlg = BoundaryEditDialog(field_name, patch_name, empty_patch, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        content = dlg.new_dict_text.strip()
        if not content:
            return
        try:
            new_children = parse_patch_content(content)
        except Exception as e:
            QMessageBox.warning(
                self, tr("Parse Error"), tr("Could not parse patch content:\n{e}").format(e=e)
            )
            return

        boundary_field = find_boundary_field(root)
        if boundary_field is None:
            QMessageBox.warning(
                self, tr("Error"), tr("No boundaryField found in {field}.").format(field=field_name)
            )
            return

        self._checkpoint_for_undo([path])
        new_patch = append_new_patch(boundary_field, patch_name)
        set_patch_children(new_patch, new_children)

        self._apply_boundary_root_change(path, root)
        self.statusBar().showMessage(
            tr("Created boundary: {field} / {patch}").format(field=field_name, patch=patch_name),
            STATUS_SHORT,
        )

    def _on_patch_paste_requested(self, path: str, patch_name: str, content: str) -> None:
        if self._read_only_refused(path):
            return  # outside the case: the edit could never be saved
        root = self.state.parsed_roots.get(path)
        if root is None:
            return
        try:
            new_children = parse_patch_content(content)
        except Exception as e:
            QMessageBox.warning(
                self, tr("Paste Error"), tr("Could not parse copied content:\n{e}").format(e=e)
            )
            return

        live_patch = extract_boundary(root).get(patch_name)
        if live_patch is None:
            boundary_field = find_boundary_field(root)
            if boundary_field is None:
                QMessageBox.warning(
                    self, tr("Paste Error"), tr("No boundaryField in {file}.").format(file=Path(path).name)
                )
                return
            self._checkpoint_for_undo([path])
            live_patch = append_new_patch(boundary_field, patch_name)
        else:
            self._checkpoint_for_undo([path])

        set_patch_children(live_patch, new_children)

        self._apply_boundary_root_change(path, root)
        self.statusBar().showMessage(
            tr("Pasted to {file} / {patch}").format(file=Path(path).name, patch=patch_name),
            STATUS_SHORT,
        )

    def _on_patch_delete_requested(self, path: str, patch_name: str) -> None:
        if self._read_only_refused(path):
            return  # outside the case: the edit could never be saved
        root = self.state.parsed_roots.get(path)
        if root is None:
            return
        if find_patch(root, patch_name) is None:
            return

        self._checkpoint_for_undo([path])
        remove_patch(root, patch_name)

        self._apply_boundary_root_change(path, root)
        self.boundary_panel.refresh()
        self.statusBar().showMessage(
            tr("Deleted boundary: {file} / {patch}").format(file=Path(path).name, patch=patch_name),
            STATUS_SHORT,
        )

    def _on_rename_boundary_by_name(self, old_name: str) -> None:
        # Every file the case lists, opened yet or not: a rename that reached
        # only the files already looked at left the old name in the others,
        # and the solver then rejects the case.
        listed = [*self.state.file_buffers, *self.file_list_panel.file_paths()]
        for path in dict.fromkeys(listed):
            if path not in self.state.parsed_roots:
                self._cache_parsed_root(path)

        # Use the live current_root for the open file
        roots: dict[str, FoamNode] = dict(self.state.parsed_roots)
        if self.state.current_file and self.state.current_root is not None:
            roots[self.state.current_file] = self.state.current_root

        found = find_rename_targets(old_name, roots)
        targets = {p: nodes for p, nodes in found.items() if not self._is_read_only(p)}
        # A binary file's patches cannot be relied on to parse at all (its raw
        # bytes can swallow the boundaryField), so every binary file loaded
        # counts as left behind, found or not.
        left = sorted(
            {p for p in found if p not in targets}
            | {p for p in roots if p in self.state.binary_files}
        )
        left_note = ""
        if left:
            left_note = tr(
                "Not renamed, because they are read-only: {files}. A binary "
                "field file cannot be rewritten as text; convert the case to "
                "ASCII first (writeFormat ascii, then foamFormatConvert), or "
                "the patch keeps its old name there."
            ).format(files=", ".join(sorted(Path(p).name for p in left)))

        if self._mesh_names_patch(old_name):
            # The mesh's own patch list is not a dictionary FoDE edits entry
            # by entry, so it is said rather than left to be found by the solver.
            left_note = (left_note + "\n\n" if left_note else "") + tr(
                "The mesh (constant/polyMesh/boundary) also names this patch and "
                "is not changed here. Rename it there too, or rebuild the mesh "
                "(blockMesh) after renaming it in blockMeshDict."
            )

        # Names the new one must not be: a second patch of the same name in
        # one file makes it unreadable, and nothing can tell the two apart.
        taken = {
            sibling.name
            for nodes in targets.values()
            for node in nodes
            if node.parent is not None
            for sibling in node.parent.children
            if sibling is not node and sibling.name
        }
        dlg = RenameBoundaryDialog(
            old_name, targets, self.state.current_case_dir or "", self,
            left_note=left_note, taken=taken,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        new_name = dlg.new_name
        selected = set(dlg.selected_paths)

        self._checkpoint_for_undo(sorted(selected))
        for path in selected:
            root = roots.get(path)
            if root is None:
                continue
            for n in targets.get(path, []):
                n.name = new_name
                n.modified = True
            self._apply_boundary_root_change(path, root)

        self.boundary_panel.refresh()
        self.statusBar().showMessage(
            tr("Renamed '{old}' → '{new}' in {n} file(s).").format(
                old=old_name, new=new_name, n=len(selected)
            ) + self._left_read_only_note(left),
            STATUS_WARNING if left else STATUS_NORMAL,
        )

    def _mesh_names_patch(self, name: str) -> bool:
        """Whether constant/polyMesh/boundary has a patch called *name*."""
        if not self.state.current_case_dir:
            return False
        path = Path(self.state.current_case_dir) / "constant" / "polyMesh" / "boundary"
        try:
            if not path.is_file() or path.stat().st_size > _MESH_BOUNDARY_MAX_BYTES:
                return False
            text = read_foam_file(path)
        except OSError:
            return False
        return re.search(r"^\s*" + re.escape(name) + r"\s*(?:\{|$)", text, re.MULTILINE) is not None

    def _on_patch_selected(self, path: str, patch_name: str) -> None:
        if path != self.state.current_file:
            self.load_selected_file(path)
            self.file_list_panel.select_file(path)
        self.editor_panel.jump_to_text(patch_name)

    def _left_read_only_note(self, paths: list[str]) -> str:
        """A status-line suffix naming the read-only files an operation left alone.

        A file whose real location is outside the case (a link, an out-of-case
        include) is never written, so a boundary operation must not change
        its buffer either: the edit would show in the panel and go nowhere.
        """
        if not paths:
            return ""
        names = ", ".join(sorted(Path(p).name for p in paths))
        return " " + tr("Read-only, left unchanged: {files}.").format(files=names)

    def _apply_boundary_root_change(self, path: str, root: FoamNode) -> None:
        text = self._write_root_to_buffer(path, root)
        if path == self.state.current_file:
            self._warn_if_text_replaced()
            self.editor_panel.set_text(text)
            self._load_tree(root)
            self._locate_tree_entries(text)
        self.boundary_panel.update_field(path, root)

    def _on_patch_delete_all_requested(self, patch_name: str) -> None:
        holding = [
            path for path, root in self.state.parsed_roots.items()
            if patch_name in extract_boundary(root)
        ]
        affected = [p for p in holding if not self._is_read_only(p)]
        left = [p for p in holding if p not in affected]
        if not affected:
            if left:
                self.statusBar().showMessage(
                    self._left_read_only_note(left).strip(), STATUS_WARNING
                )
            return

        file_list = "\n".join(f"  • {Path(p).name}" for p in sorted(affected, key=lambda p: Path(p).name))
        if not self._confirm(
            tr("Delete BoundaryField"),
            tr("Delete '{patch}' from {n} file(s)?\n\n{files}").format(
                patch=patch_name, n=len(affected), files=file_list
            ),
        ):
            return

        self._checkpoint_for_undo(sorted(affected))
        for path in affected:
            root = self.state.parsed_roots[path]
            if remove_patch(root, patch_name):
                self._apply_boundary_root_change(path, root)

        self.boundary_panel.refresh()
        self.statusBar().showMessage(
            tr("Deleted BoundaryField '{patch}' from {n} file(s).").format(
                patch=patch_name, n=len(affected)
            ) + self._left_read_only_note(left),
            STATUS_WARNING if left else STATUS_SHORT,
        )

    def _on_patch_add_all_requested(self, patch_name: str) -> None:
        targets = [
            path for path, root in self.state.parsed_roots.items()
            if patch_name not in extract_boundary(root)
            and find_boundary_field(root) is not None
            and not self._is_read_only(path)
        ]
        if not targets:
            return

        if not self._confirm(
            tr("Add BoundaryField"),
            tr(
                "An empty entry will be added to {n} field file(s).\n"
                "Edit each cell to add boundary condition content.\n\n"
                "Proceed?"
            ).format(n=len(targets)),
        ):
            return

        self._checkpoint_for_undo(sorted(targets))
        added: list[str] = []
        for path in targets:
            root = self.state.parsed_roots[path]
            boundary_field = find_boundary_field(root)
            if boundary_field is None:
                continue

            append_new_patch(boundary_field, patch_name)
            self._apply_boundary_root_change(path, root)
            added.append(path)

        if added:
            self.boundary_panel.refresh()
            self.statusBar().showMessage(
                tr(
                    "Added BoundaryField '{patch}' to {n} file(s). "
                    "Edit each cell to add boundary condition content."
                ).format(patch=patch_name, n=len(added)),
                STATUS_NORMAL,
            )
