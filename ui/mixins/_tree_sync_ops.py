# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtWidgets import QMessageBox

from foam.block_mesh_extractor import replace_vertex_component
from foam.nodes import FoamNode
from foam.parser import OpenFoamParser, ParseError
from foam.source_spans import deepest_at
from foam.utils import block_number, format_scalar, is_script_text, is_text_only
from i18n import tr
from ui.layout_constants import STATUS_NORMAL, STATUS_SHORT, STATUS_WARNING

if TYPE_CHECKING:
    from ui.mixins._protocol import MainWindowProtocol as _Base
else:
    _Base = object


class _TreeSyncOpsMixin(_Base):
    """Tree ↔ editor synchronisation, selection handling, and detail panel updates."""

    # ── editor → tree sync ────────────────────────────────────────────────────

    def _sync_tree_to_editor_line(self) -> None:
        spans = self.state.source_spans
        if spans is None:
            self.statusBar().showMessage(
                tr("Apply Text to Tree to enable editor-to-tree sync"), STATUS_SHORT
            )
            return

        line = self.editor_panel.current_line_number()
        node = deepest_at(self.state.current_root, line, spans)

        if node is None:
            self.statusBar().showMessage(
                tr("No tree entry found for line {line}").format(line=line), STATUS_SHORT
            )
            return

        # Walk up to the nearest ancestor visible in the proxy (not filtered out).
        proxy_index = QModelIndex()
        current: FoamNode | None = node
        while current is not None and current is not self.state.current_root:
            src_index = self.state.current_model.index_of_node(current)
            proxy_index = self._to_proxy(src_index)
            if proxy_index.isValid():
                break
            current = current.parent

        if not proxy_index.isValid():
            self.statusBar().showMessage(tr("Entry is hidden by the current filter"), STATUS_SHORT)
            return

        self.state.syncing = True
        self.tree.setCurrentIndex(proxy_index)
        self.tree.scrollTo(proxy_index)
        self.state.syncing = False

    # ── tree selection + detail panel ─────────────────────────────────────────

    def on_tree_selection(self) -> None:
        index = self._current_primary_index()
        if not index.isValid():
            self.detail_panel.show_empty()
            return

        node = index.internalPointer()
        if node is None:
            self.detail_panel.show_empty()
            return

        if node.node_type == "field_value":
            self.detail_panel.show_field_value_for_node(node, self.state.current_model)
        else:
            self.detail_panel.show_for_node(node, self.state.current_model, self.state.current_file)

        self._highlight_selected_block(node, index.row())

        if self.state.syncing:
            return

        spans = self.state.source_spans
        if spans is None:
            self.statusBar().showMessage(
                tr("Apply Text to Tree to re-enable jump-to-line"), STATUS_SHORT
            )
        elif id(node) in spans:
            first, last = spans[id(node)]
            self.editor_panel.jump_to_node(
                first, last, scroll=self.editor_autoscroll_checkbox.isChecked(),
            )
        else:
            self.statusBar().showMessage(tr("This entry has no place in the text"), STATUS_SHORT)

    def _highlight_selected_block(self, node: FoamNode, row: int) -> None:
        """Mirror a `block N` row selection into the 3-D viewer, and only that.

        The tree key and the viewer's centroid labels are both numbered off
        the parsed order, so the number the row shows is the one the viewer
        wants -- which is the row itself unless the list also holds an
        `#include` (see foam.utils.block_number). Selecting anything else
        clears the highlight, so it always reflects what is selected now
        rather than what was last clicked.
        """
        if self.block_mesh_panel is None:
            return
        self.block_mesh_panel.set_selected_block(
            block_number(node.parent, row) if node.node_type == "block_entry" else None
        )

    def _on_value_apply(self, new_value: str) -> None:
        index = self._current_primary_index()
        if not index.isValid():
            return

        value_index = self.state.current_model.index(index.row(), 2, index.parent())
        ok = self.state.current_model.setData(value_index, new_value, Qt.ItemDataRole.EditRole)
        if not ok:
            QMessageBox.warning(self, tr("Edit Error"), tr("Could not apply the value to the selected node."))
            return
        self._after_model_edit()

    def _on_field_value_apply(self, field_type: str, raw_value: str) -> None:
        index = self._current_primary_index()
        if not index.isValid():
            return

        node = index.internalPointer()
        if node is None or node.node_type != "field_value":
            return

        if not field_type:
            QMessageBox.warning(self, tr("Edit Error"), tr("Field Type must not be empty."))
            return

        self._checkpoint_for_undo()
        node.value["field_type"] = field_type
        node.modified = True

        value_index = self.state.current_model.index(index.row(), 2, index.parent())
        ok = self.state.current_model.setData(value_index, raw_value, Qt.ItemDataRole.EditRole)
        if not ok:
            QMessageBox.warning(self, tr("Edit Error"), tr("Could not apply the field value."))
            return

        type_index = self.state.current_model.index(index.row(), 1, index.parent())
        self.state.current_model.dataChanged.emit(
            type_index, value_index, [Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole]
        )
        self._after_model_edit()

    # ── editor ↔ tree sync ────────────────────────────────────────────────────

    def apply_text_to_tree(self) -> None:
        if self._is_read_only(self.state.current_file):
            self.statusBar().showMessage(
                tr("Read-only file — tree editing unavailable"), STATUS_SHORT
            )
            return
        text = self.editor_panel.get_text()
        if is_text_only(text, self.state.current_file):
            self.statusBar().showMessage(
                tr("Script file — tree editing unavailable")
                if is_script_text(text)
                else tr("Text file — tree editing unavailable"),
                STATUS_SHORT,
            )
            return
        try:
            _parser = OpenFoamParser(text)
            root = _parser.parse()
            self._checkpoint_for_undo()
            if self.state.current_file:
                self.state.parsed_roots[self.state.current_file] = root
                self._update_viewer_panels(self.state.current_file, root)
            self._load_tree(root)
            self._mark_dirty()
            if _parser.errors:
                n = len(_parser.errors)
                # Separate singular/plural keys -- see the note in
                # _file_ops.py: an interpolated noun never reaches tr(), so it
                # would stay English inside an otherwise translated sentence.
                self.statusBar().showMessage(
                    tr("Parsed and tree updated — 1 unrecognized entry")
                    if n == 1
                    else tr("Parsed and tree updated — {n} unrecognized entries").format(n=n),
                    STATUS_WARNING,
                )
            else:
                self.statusBar().showMessage(tr("Parsed successfully and tree updated"), STATUS_NORMAL)
        except ParseError as e:
            self.statusBar().showMessage(tr("Parse failed: {e}").format(e=e), STATUS_WARNING)
            QMessageBox.warning(
                self,
                tr("Parse Error"),
                tr(
                    "Tree update failed.\n\n{e}\n\n"
                    "Text editor contents are kept as-is. "
                    "You can continue editing and try again."
                ).format(e=e),
            )

    def reload_text_from_tree(self) -> None:
        # Asked for by name: replacing the typed text is the point. It is
        # still one click on a button beside Apply Text to Tree, so the text
        # goes on the tree's undo stack first, as it does before a tree edit.
        replaced = self.state.unapplied_text and bool(self.state.current_file)
        if replaced:
            self._checkpoint_for_undo()
        self.state.unapplied_text = False
        self._show_tree_in_editor()
        self.on_tree_selection()
        self._update_window_title()
        self._update_file_label()
        if self.state.current_file:
            self.file_list_panel.mark_dirty(self.state.current_file, self.state.text_dirty)
        if replaced:
            self.statusBar().showMessage(
                tr(
                    "Reloaded text from current tree. Undo in the tree (Ctrl+Z) "
                    "brings the typed text back."
                ),
                STATUS_WARNING,
            )
        else:
            self.statusBar().showMessage(tr("Reloaded text from current tree"), STATUS_SHORT)

    def _on_blockmesh_vertices_changed(self, idx: int, axis: int, value: float) -> None:
        """Write one coordinate edited in the 3-D view's vertex table.

        Only that coordinate's characters change. The list used to be written
        out again whole, from the coordinates the table shows: those are in
        metres, so under ``scale 0.1`` the edited vertex came out ten times too
        small, and every comment and ``$variable`` in the list was lost.
        """
        root = self.state.current_root
        if root is None or self.block_mesh_panel is None:
            return
        vtx_node = next(
            (c for c in root.children
             if c.name == "vertices" and c.node_type == "raw_list"),
            None,
        )
        count = self.block_mesh_panel.vertex_count()
        token = format_scalar(float(value), computed=True)
        new_value = new_raw = None
        if vtx_node is not None:
            new_value = replace_vertex_component(str(vtx_node.value), idx, axis, token, count)
            if not vtx_node.modified and vtx_node.raw_text:
                new_raw = replace_vertex_component(vtx_node.raw_text, idx, axis, token, count)
        if vtx_node is None or new_value is None:
            # Vertices from an #include, or a list holding more than plain
            # (x y z) groups: the table's row cannot be placed in the text.
            self.statusBar().showMessage(
                tr(
                    "This vertex cannot be changed from the table. "
                    "Edit the vertices list in the tree or the editor."
                ),
                STATUS_WARNING,
            )
            if self.state.current_file:
                self._update_block_mesh_viewer(self.state.current_file, root)  # the old value back
            return
        self._checkpoint_for_undo()
        vtx_node.value = new_value
        if new_raw is not None:
            vtx_node.raw_text = new_raw  # still the source's spelling: written as it stands
        else:
            vtx_node.modified = True
        self._show_tree_in_editor()
        self._mark_dirty()
        self._resize_tree_columns()
        self.on_tree_selection()
        self.statusBar().showMessage(tr("Vertex coordinates updated"), STATUS_SHORT)

    def _on_blockmesh_image_saved(self, path: str) -> None:
        # The Save Image dialog already asked where to write; a second modal
        # confirming success would be redundant, so this is a status message.
        self.statusBar().showMessage(
            tr("Saved 3-D view to {path}").format(path=path), STATUS_NORMAL
        )

    def _on_user_text_changed(self) -> None:
        if not self.state.current_file:
            return
        self._mark_dirty()
        self.state.source_spans = None
        self.state.unapplied_text = True
        self._update_sync_checkbox()
        self.editor_panel.clear_node_highlight()
