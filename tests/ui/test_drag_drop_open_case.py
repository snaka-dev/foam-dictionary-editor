# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Tests for drag-and-drop case opening in MainWindow."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from PySide6.QtCore import QEvent, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_window(qapp, tmp_path):
    """Stub MainWindow with just enough state for drag-drop methods."""
    from ui.app_state import AppState
    from ui.main_window import MainWindow
    with patch.object(MainWindow, "_build_ui", lambda self: None):
        win = MainWindow.__new__(MainWindow)
        win.state = AppState()
        win._lesson = None      # no Lesson Recording: nothing to ask on a drop
        # A case, so a drop of tmp_path is not asked about; _not_a_case() is the other kind.
        (tmp_path / "system").mkdir(exist_ok=True)
        return win


def _not_a_case(tmp_path) -> str:
    folder = tmp_path / "parent-of-cases"
    folder.mkdir()
    return str(folder)


def _mime(urls: list[QUrl]) -> MagicMock:
    m = MagicMock()
    m.urls.return_value = urls
    return m


def _drag_enter(mime) -> MagicMock:
    ev = MagicMock(spec=QDragEnterEvent)
    ev.type.return_value = QEvent.DragEnter
    ev.mimeData.return_value = mime
    return ev


def _drop(mime) -> MagicMock:
    ev = MagicMock(spec=QDropEvent)
    ev.type.return_value = QEvent.Drop
    ev.mimeData.return_value = mime
    return ev


# ---------------------------------------------------------------------------
# dragEnterEvent — window-level propagation path
# ---------------------------------------------------------------------------

class TestDragEnterEvent:
    def test_accepts_directory(self, qapp, tmp_path):
        win = _make_window(qapp, tmp_path)
        ev = _drag_enter(_mime([QUrl.fromLocalFile(str(tmp_path))]))
        win.dragEnterEvent(ev)
        ev.acceptProposedAction.assert_called_once()

    def test_ignores_file(self, qapp, tmp_path):
        f = tmp_path / "U"
        f.write_text("x")
        win = _make_window(qapp, tmp_path)
        ev = _drag_enter(_mime([QUrl.fromLocalFile(str(f))]))
        win.dragEnterEvent(ev)
        ev.ignore.assert_called_once()

    def test_ignores_multiple_urls(self, qapp, tmp_path):
        d1, d2 = tmp_path / "a", tmp_path / "b"
        d1.mkdir()
        d2.mkdir()
        win = _make_window(qapp, tmp_path)
        ev = _drag_enter(_mime([QUrl.fromLocalFile(str(d1)), QUrl.fromLocalFile(str(d2))]))
        win.dragEnterEvent(ev)
        ev.ignore.assert_called_once()


# ---------------------------------------------------------------------------
# dropEvent — window-level propagation path
# ---------------------------------------------------------------------------

class TestDropEvent:
    def test_loads_directory(self, qapp, tmp_path):
        win = _make_window(qapp, tmp_path)
        win._load_case_dir = MagicMock()
        win.dropEvent(_drop(_mime([QUrl.fromLocalFile(str(tmp_path))])))
        win._load_case_dir.assert_called_once_with(str(tmp_path))

    def test_ignores_file(self, qapp, tmp_path):
        f = tmp_path / "U"
        f.write_text("x")
        win = _make_window(qapp, tmp_path)
        win._load_case_dir = MagicMock()
        win.dropEvent(_drop(_mime([QUrl.fromLocalFile(str(f))])))
        win._load_case_dir.assert_not_called()

    def test_dirty_cancel_aborts_load(self, qapp, tmp_path):
        win = _make_window(qapp, tmp_path)
        win.state.text_dirty = True
        win._load_case_dir = MagicMock()
        with patch("PySide6.QtWidgets.QMessageBox.question", return_value=0x00400000):  # No
            win.dropEvent(_drop(_mime([QUrl.fromLocalFile(str(tmp_path))])))
        win._load_case_dir.assert_not_called()

    def test_dirty_confirm_proceeds(self, qapp, tmp_path):
        win = _make_window(qapp, tmp_path)
        win.state.text_dirty = True
        win._load_case_dir = MagicMock()
        with patch("PySide6.QtWidgets.QMessageBox.question", return_value=0x00004000):  # Yes
            win.dropEvent(_drop(_mime([QUrl.fromLocalFile(str(tmp_path))])))
        win._load_case_dir.assert_called_once_with(str(tmp_path))


# ---------------------------------------------------------------------------
# eventFilter — editor intercept path
# ---------------------------------------------------------------------------

class TestEventFilter:
    def test_accepts_directory_drag_enter(self, qapp, tmp_path):
        win = _make_window(qapp, tmp_path)
        ev = _drag_enter(_mime([QUrl.fromLocalFile(str(tmp_path))]))
        assert win.eventFilter(None, ev) is True
        ev.acceptProposedAction.assert_called_once()

    def test_passes_through_file_drag_enter(self, qapp, tmp_path):
        f = tmp_path / "U"
        f.write_text("x")
        win = _make_window(qapp, tmp_path)
        ev = _drag_enter(_mime([QUrl.fromLocalFile(str(f))]))
        assert win.eventFilter(None, ev) is False

    def test_loads_on_directory_drop(self, qapp, tmp_path):
        win = _make_window(qapp, tmp_path)
        win._load_case_dir = MagicMock()
        ev = _drop(_mime([QUrl.fromLocalFile(str(tmp_path))]))
        assert win.eventFilter(None, ev) is True
        win._load_case_dir.assert_called_once_with(str(tmp_path))

    def test_passes_through_file_drop(self, qapp, tmp_path):
        f = tmp_path / "U"
        f.write_text("x")
        win = _make_window(qapp, tmp_path)
        win._load_case_dir = MagicMock()
        ev = _drop(_mime([QUrl.fromLocalFile(str(f))]))
        assert win.eventFilter(None, ev) is False
        win._load_case_dir.assert_not_called()

    def test_dirty_cancel_aborts_load(self, qapp, tmp_path):
        win = _make_window(qapp, tmp_path)
        win.state.text_dirty = True
        win._load_case_dir = MagicMock()
        ev = _drop(_mime([QUrl.fromLocalFile(str(tmp_path))]))
        with patch("PySide6.QtWidgets.QMessageBox.question", return_value=0x00400000):  # No
            assert win.eventFilter(None, ev) is True
        win._load_case_dir.assert_not_called()

    def test_dirty_confirm_proceeds(self, qapp, tmp_path):
        win = _make_window(qapp, tmp_path)
        win.state.text_dirty = True
        win._load_case_dir = MagicMock()
        ev = _drop(_mime([QUrl.fromLocalFile(str(tmp_path))]))
        with patch("PySide6.QtWidgets.QMessageBox.question", return_value=0x00004000):  # Yes
            assert win.eventFilter(None, ev) is True
        win._load_case_dir.assert_called_once_with(str(tmp_path))


# ---------------------------------------------------------------------------
# a dropped folder that is not a case is asked about, as the menus ask
# ---------------------------------------------------------------------------

OPEN = 0x00002000      # QMessageBox.StandardButton.Open
CANCEL = 0x00400000    # QMessageBox.StandardButton.Cancel


class TestDroppedFolderThatIsNotACase:
    """It was opened unasked: the case closed and an empty file list in its place."""

    def test_cancel_keeps_the_open_case_on_both_drop_paths(self, qapp, tmp_path):
        win = _make_window(qapp, tmp_path)
        win._load_case_dir = MagicMock()
        mime = _mime([QUrl.fromLocalFile(_not_a_case(tmp_path))])
        with patch("PySide6.QtWidgets.QMessageBox.warning", return_value=CANCEL) as asked:
            win.dropEvent(_drop(mime))
            assert win.eventFilter(None, _drop(mime)) is True
        assert asked.call_count == 2
        assert "system" in asked.call_args[0][2]
        win._load_case_dir.assert_not_called()

    def test_open_anyway_opens_it(self, qapp, tmp_path):
        win = _make_window(qapp, tmp_path)
        win._load_case_dir = MagicMock()
        folder = _not_a_case(tmp_path)
        with patch("PySide6.QtWidgets.QMessageBox.warning", return_value=OPEN):
            win.dropEvent(_drop(_mime([QUrl.fromLocalFile(folder)])))
        win._load_case_dir.assert_called_once_with(folder)

    def test_a_case_is_opened_without_the_question(self, qapp, tmp_path):
        win = _make_window(qapp, tmp_path)
        win._load_case_dir = MagicMock()
        with patch("PySide6.QtWidgets.QMessageBox.warning") as asked:
            win.dropEvent(_drop(_mime([QUrl.fromLocalFile(str(tmp_path))])))
        asked.assert_not_called()
        win._load_case_dir.assert_called_once_with(str(tmp_path))
