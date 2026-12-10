# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QMessageBox, QWidget

from app_config import get_app_config
from app_config.defaults import UI_SCALE_CHOICES
from i18n import available_languages, get_language, tr
from model.tree_model import FoamTreeModel
from ui.dialogs.about_dialog import AboutDialog
from ui.dialogs.generate_keywords_dialog import GenerateKeywordsDialog
from ui.dialogs.keyboard_shortcuts_dialog import KeyboardShortcutsDialog
from ui.dialogs.openfoam_resources_dialog import OpenFOAMResourcesDialog
from ui.dialogs.schema_manager_dialog import SchemaManagerDialog
from ui.panels.file_list_panel import display_file_name
from ui.plain_text import plain_tip, rich_lines
from ui.theme import colors

if TYPE_CHECKING:
    from ui.mixins._protocol import MainWindowProtocol as _Base
else:
    _Base = object

# ``_choose``'s *default* naming the Cancel (or Close) button rather than a choice.
CHOICE_CANCEL = "\0cancel"


class _UiOpsMixin(_Base):
    """Tree view helpers, label/title updates, and auxiliary dialog launchers."""

    # ── shared dialogs ────────────────────────────────────────────────────────

    def _error(self, title: str, message: str, parent: QWidget | None = None) -> None:
        """Show a modal error dialog.

        A thin wrapper, like :meth:`_confirm` beside it: the caller still builds the
        message, so each site keeps its own ``tr()`` literal where the i18n scans can see
        it. What it buys is that error reporting has one place to change -- and that
        errors do not go raw while confirmations go through a helper, which was the state
        of it across four mixins and eighteen call sites.
        """
        QMessageBox.critical(parent or self, title, message)

    def _confirm(self, title: str, message: str, parent: QWidget | None = None) -> bool:
        """Show a Yes/No confirmation dialog defaulting to No (over *parent*, else the window)."""
        reply = QMessageBox.question(
            parent or self, title, message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return reply == QMessageBox.StandardButton.Yes

    def _choose(
        self,
        title: str,
        text: str,
        choices: Sequence[tuple[str, str, QMessageBox.ButtonRole]],
        *,
        icon: QMessageBox.Icon = QMessageBox.Icon.Question,
        informative: str = "",
        cancel: QMessageBox.StandardButton | None = QMessageBox.StandardButton.Cancel,
        default: str | None = None,
        parent: QWidget | None = None,
        rich: bool = False,
    ) -> str | None:
        """Ask with named buttons; the key of the one clicked, None for Cancel/Escape.

        *text* is shown as plain text unless *rich*: then it is markup the
        caller wrote, with every name in it passed through
        ``ui.plain_text.escape``. *informative* is plain either way.

        *choices* are ``(key, label, role)`` in the order they are added (the
        style still orders them by role); *cancel* is the standard button added
        after them (None for none -- then Escape, if it closes the box at all,
        also gives None); *default* is a key or :data:`CHOICE_CANCEL`. Like
        :meth:`_confirm`, the caller builds every label, so its ``tr()`` literals
        stay where the i18n scans see them.
        """
        box = QMessageBox(parent or self)
        box.setIcon(icon)
        box.setWindowTitle(title)
        # One format for both texts, so the plain one is converted when the
        # box is rich; left to Qt's guess, a name that looks like a tag was
        # rendered as one.
        box.setTextFormat(Qt.TextFormat.RichText if rich else Qt.TextFormat.PlainText)
        box.setText(text)
        if informative:
            box.setInformativeText(rich_lines(informative) if rich else informative)
        buttons = [(key, box.addButton(label, role)) for key, label, role in choices]
        cancel_button = box.addButton(cancel) if cancel is not None else None
        if cancel_button is not None:
            box.setEscapeButton(cancel_button)
        if default == CHOICE_CANCEL:
            if cancel_button is not None:
                box.setDefaultButton(cancel_button)
        elif default is not None:
            box.setDefaultButton(next(b for key, b in buttons if key == default))
        try:
            box.exec()
            clicked = box.clickedButton()
        finally:
            box.deleteLater()
        return next((key for key, b in buttons if b is clicked), None)

    # ── help dialogs ──────────────────────────────────────────────────────────

    def _build_radio_menu(self, parent_menu, title, options, current, slot) -> None:
        """Build a checkable QActionGroup radio-menu under *parent_menu*.

        *options* is an iterable of (value, label) pairs; the action whose
        value equals *current* starts checked. Shared by the Language and
        Appearance settings submenus.
        """
        menu = parent_menu.addMenu(title)
        group = QActionGroup(self)
        group.setExclusive(True)
        for value, label in options:
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(value == current)
            action.setData(value)
            group.addAction(action)
        group.triggered.connect(slot)

    def _build_language_menu(self, parent_menu) -> None:
        self._build_radio_menu(
            parent_menu, tr("Language"), available_languages(), get_language(),
            self._on_language_changed,
        )

    def _on_language_changed(self, action: QAction) -> None:
        code = action.data()
        cfg = get_app_config()
        cfg.set_language(code)
        cfg.save()
        QMessageBox.information(
            self,
            tr("Language Changed"),
            tr("The language will change after restarting the application."),
        )

    def _build_appearance_menu(self, parent_menu) -> None:
        self._build_radio_menu(
            parent_menu,
            tr("Appearance"),
            (
                ("system", tr("Follow System")),
                ("light", tr("Light")),
                ("dark", tr("Dark")),
            ),
            get_app_config().get_theme(),
            self._on_theme_changed,
        )

    def _on_theme_changed(self, action: QAction) -> None:
        mode = action.data()
        cfg = get_app_config()
        if mode == cfg.get_theme():
            return
        cfg.set_theme(mode)
        cfg.save()
        # Panel stylesheets and item colours are baked in at widget construction,
        # so a live switch would leave the window half-themed. Restart instead —
        # same contract as the language setting.
        QMessageBox.information(
            self,
            tr("Appearance Changed"),
            tr("The theme will change after restarting the application."),
        )

    def _build_ui_scale_menu(self, parent_menu) -> None:
        self._build_radio_menu(
            parent_menu,
            tr("UI Scale"),
            [(percent, f"{percent}%") for percent in UI_SCALE_CHOICES],
            get_app_config().get_ui_scale(),
            self._on_ui_scale_changed,
        )

    def _on_ui_scale_changed(self, action: QAction) -> None:
        percent = action.data()
        cfg = get_app_config()
        if percent == cfg.get_ui_scale():
            return
        cfg.set_ui_scale(percent)
        cfg.save()
        # Qt fixes its scale factor when the QApplication is built, so this one
        # cannot be applied live at all — not a widget-construction limitation
        # like the theme's, but the same restart for the user either way.
        QMessageBox.information(
            self,
            tr("UI Scale Changed"),
            tr("The interface scale will change after restarting the application."),
        )

    def _on_restore_session_toggled(self, enabled: bool) -> None:
        cfg = get_app_config()
        if enabled == cfg.get_restore_session():
            return
        cfg.set_restore_session(enabled)
        cfg.save()

    def _refresh_forget_session_action(self) -> None:
        """Grey out Forget Saved Session when there is no layout to forget.

        Connected to the Settings menu's ``aboutToShow`` rather than settled once
        at build time: the menu is built at startup and a layout is stored at
        close, so the answer changes underneath it. Unticking the restore setting
        no longer discards anything either, which is exactly when this action has
        to stay reachable.
        """
        self._forget_session_action.setEnabled(get_app_config().has_stored_sessions())

    def _forget_saved_session(self) -> None:
        """Discard the stored layouts, for every feature set.

        Reported in the status bar rather than confirmed in a dialog: an item
        that says "Forget Saved Session" doing exactly that is not a surprise,
        and a modal is the wrong weight for a window layout.
        """
        cfg = get_app_config()
        cfg.clear_sessions()
        cfg.save()
        self._forget_session_action.setEnabled(False)
        self.statusBar().showMessage(tr("Saved session discarded."), 5000)

    def open_schema_manager(self) -> None:
        SchemaManagerDialog(self).exec()

    def generate_foam_keywords(self) -> None:
        dlg = GenerateKeywordsDialog(self)
        dlg.exec()
        self.editor_panel.reload_highlighting()

    def show_about(self) -> None:
        AboutDialog(self).exec()

    def show_keyboard_shortcuts(self) -> None:
        KeyboardShortcutsDialog(self).exec()

    def show_openfoam_resources(self) -> None:
        OpenFOAMResourcesDialog(self).exec()

    # ── tree view helpers ─────────────────────────────────────────────────────

    def _connect_tree_selection(self) -> None:
        if self.tree.selectionModel() is not None:
            self.tree.selectionModel().selectionChanged.connect(self.on_tree_selection)

    def _current_primary_index(self) -> QModelIndex:
        indexes = self.tree.selectedIndexes()
        proxy_idx = (
            self.proxy_model.index(indexes[0].row(), 0, indexes[0].parent())
            if indexes
            else self.tree.currentIndex()
        )
        return self.proxy_model.mapToSource(proxy_idx)

    def _to_source(self, proxy_index: QModelIndex) -> QModelIndex:
        return self.proxy_model.mapToSource(proxy_index)

    def _to_proxy(self, source_index: QModelIndex) -> QModelIndex:
        return self.proxy_model.mapFromSource(source_index)

    def _on_toggle_type_column(self, checked: bool) -> None:
        self.tree.setColumnHidden(FoamTreeModel.COL_TYPE, not checked)
        if checked:
            self.tree.resizeColumnToContents(FoamTreeModel.COL_TYPE)
        self.comparison_panel.set_type_column_visible(checked)

    def _resize_tree_columns(self) -> None:
        for col in range(3):
            if not self.tree.isColumnHidden(col):
                self.tree.resizeColumnToContents(col)

    def _collapse_foam_file(self) -> None:
        for row in range(self.state.current_model.rowCount()):
            src_index = self.state.current_model.index(row, 0)
            node = src_index.internalPointer()
            if node is not None and node.name == "FoamFile":
                self.tree.setExpanded(self._to_proxy(src_index), False)
                break

    # ── label / title updates ─────────────────────────────────────────────────

    def _update_case_label(self) -> None:
        if self.state.current_case_dir:
            name = Path(self.state.current_case_dir).name or self.state.current_case_dir
            self.current_case_label.setText(name)
            self.current_case_label.setToolTip(plain_tip(self.state.current_case_dir))
        else:
            self.current_case_label.setText("-")
            self.current_case_label.setToolTip(tr("No case opened"))
        self._update_foam_monitor_btn()
        self._update_tools_actions()
        self._lesson_update_actions()

    def _update_file_label(self) -> None:
        if self.state.current_file:
            dirty_mark = "*" if self._is_dirty(self.state.current_file) else ""
            self.current_file_label.setText(f"{display_file_name(self.state.current_file)}{dirty_mark}")
            self.current_file_label.setToolTip(plain_tip(self.state.current_file))
        else:
            self.current_file_label.setText("-")
            self.current_file_label.setToolTip(tr("No file loaded"))

    def _update_window_title(self) -> None:
        mark = "*" if self.state.text_dirty else ""
        title = f"{tr('foam dictionary editor')}{mark}"
        if self._background_title:
            title += f" — {self._background_title}"
        if self._lesson_title:
            title += f" — {self._lesson_title}"
        self.setWindowTitle(title)

    def _update_sync_checkbox(self) -> None:
        stale = self.state.current_file is not None and self.state.source_spans is None
        if stale:
            self.editor_autoscroll_checkbox.setText(tr("Auto-scroll editor (stale)"))
            self.editor_autoscroll_checkbox.setStyleSheet(f"color: {colors().hint_text};")
            self.editor_autoscroll_checkbox.setToolTip(
                tr(
                    "Source lines are stale — the editor text has changed since the last parse.\n"
                    "Apply Text to Tree to re-enable jump-to-line and span highlight."
                )
            )
        else:
            self.editor_autoscroll_checkbox.setText(tr("Auto-scroll editor"))
            self.editor_autoscroll_checkbox.setStyleSheet("")
            self.editor_autoscroll_checkbox.setToolTip(
                tr(
                    "When checked, the editor scrolls to the selected tree entry.\n"
                    "The span highlight is always shown regardless of this setting."
                )
            )
