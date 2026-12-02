# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""
Regression tests for save_file()/save_all_files() refreshing the File List
panel (ui/mixins/_file_ops.py).

QFileSystemWatcher.directoryChanged only fires on directory-entry add/remove,
not on in-place content rewrites, so the app's own writes (which rewrite an
existing file in place) are invisible to the case-dir watcher. save_file()
and save_all_files() must call _reload_file_list() themselves so disk-derived
indicators (e.g. the constant/polyMesh mesh indicator and its staleness
flag) update immediately, without requiring "Reload Case".

MainWindow is instantiated directly here (the first behavior-level test to
do so, as opposed to test_main_window_split.py's structural-only checks).
The shared `main_window` fixture (tests/conftest.py) disables the terminal
and blockmesh features for the duration of each test to keep instantiation
light and independent of VTK/QtWebEngine availability -- neither feature is
touched by the code path under test.
"""
from __future__ import annotations

import os
import time


def _mesh_indicator_text(win) -> str | None:
    for i in range(win.file_list_panel._list.count()):
        text = win.file_list_panel._list.item(i).text()
        if "constant/polyMesh" in text:
            return text
    return None


def _make_case_with_fresh_mesh(tmp_path):
    """A case with blockMeshDict and an already-generated, not-yet-stale mesh."""
    (tmp_path / "system").mkdir()
    (tmp_path / "constant").mkdir()
    dict_path = tmp_path / "system" / "blockMeshDict"
    dict_path.write_text("dummy v1", encoding="utf-8")

    poly_mesh = tmp_path / "constant" / "polyMesh"
    poly_mesh.mkdir()
    owner_path = poly_mesh / "owner"
    owner_path.write_text(
        'FoamFile\n{\n    note        "nPoints:1  nCells:1  nFaces:1  nInternalFaces:0";\n}\n',
        encoding="utf-8",
    )

    now = time.time()
    os.utime(dict_path, (now - 100, now - 100))
    os.utime(owner_path, (now, now))  # mesh newer than dict -> starts fresh

    return str(dict_path)


def _push_owner_mtime_into_past(tmp_path) -> None:
    """Stamp constant/polyMesh/owner's mtime safely into the past.

    The staleness check (services/case_loader.py) is a plain
    dict.mtime > owner.mtime comparison, read from disk at refresh time.
    A subsequent blockMeshDict write picks up whatever mtime the OS clock
    reports at that instant -- not something the test can dictate -- so the
    only deterministic way to guarantee "later" is to move the *reference*
    file's mtime comfortably backward, by more than any plausible
    filesystem mtime granularity/rounding (previously done by sleeping
    briefly before saving and hoping the wall clock had advanced far enough).
    """
    owner_path = tmp_path / "constant" / "polyMesh" / "owner"
    reference = os.stat(owner_path).st_mtime
    stamp = reference - 10
    os.utime(owner_path, (stamp, stamp))


class TestSaveTriggersFileListRefresh:
    def test_edit_without_save_does_not_flip_stale(self, main_window, tmp_path):
        """Editing in memory only must not change the on-disk-derived indicator."""
        win = main_window
        dict_path = _make_case_with_fresh_mesh(tmp_path)
        win._load_case_dir(str(tmp_path))

        assert "stale" not in _mesh_indicator_text(win)

        win.load_selected_file(dict_path)
        win.editor_panel.set_text("dummy v2 edited")
        win._on_user_text_changed()

        assert "stale" not in _mesh_indicator_text(win)

    def test_save_file_flips_indicator_to_stale_without_reload_case(self, main_window, tmp_path):
        """save_file() must refresh the file list so disk-derived indicators
        update immediately, without the user needing to Reload Case."""
        win = main_window
        dict_path = _make_case_with_fresh_mesh(tmp_path)
        win._load_case_dir(str(tmp_path))

        win.load_selected_file(dict_path)
        win.editor_panel.set_text("dummy v2 edited")
        win._on_user_text_changed()
        _push_owner_mtime_into_past(tmp_path)  # dict's imminent write must land later

        win.save_file()

        text = _mesh_indicator_text(win)
        assert text is not None
        assert "stale" in text

    def test_save_all_files_also_refreshes_file_list(self, main_window, tmp_path):
        """save_all_files() must likewise refresh the file list after writing."""
        win = main_window
        dict_path = _make_case_with_fresh_mesh(tmp_path)
        win._load_case_dir(str(tmp_path))

        win.load_selected_file(dict_path)
        win.editor_panel.set_text("dummy v2 edited")
        win._on_user_text_changed()
        _push_owner_mtime_into_past(tmp_path)

        win.save_all_files()

        text = _mesh_indicator_text(win)
        assert text is not None
        assert "stale" in text


class TestVanishedCaseDirectory:
    """A reload must not blank the file list when the case dir is gone.

    ``list_case_files`` returns ``[]`` for a directory that is not there --
    every branch of it is guarded by ``is_file()``/``is_dir()``/``glob`` -- so
    a reload against a stale ``current_case_dir`` used to empty the file list
    with no error, no exception and no warning, making the case look as though
    it had lost every file it had. The case directory can go away without the
    app doing it: something renames or deletes it outside FoDE, and
    ``QFileSystemWatcher`` then fires ``directoryChanged`` (reporting a renamed
    directory by its *old* path, while silently following the inode), which the
    400 ms debounce turns into exactly this reload.
    """

    def test_reload_leaves_the_file_list_alone(self, main_window, tmp_path, monkeypatch):
        win = main_window
        case_dir = tmp_path / "case"
        (case_dir / "system").mkdir(parents=True)
        (case_dir / "system" / "controlDict").write_text("dummy v2;\n", encoding="utf-8")
        win._load_case_dir(str(case_dir))
        before = win.file_list_panel.file_paths()
        assert before, "fixture should have listed at least one file"

        os.rename(case_dir, tmp_path / "renamed_elsewhere")
        win._reload_file_list()

        assert win.file_list_panel.file_paths() == before

    def test_reload_warns_rather_than_failing_silently(self, main_window, tmp_path):
        win = main_window
        case_dir = tmp_path / "case"
        (case_dir / "system").mkdir(parents=True)
        win._load_case_dir(str(case_dir))

        os.rename(case_dir, tmp_path / "gone")
        win._reload_file_list()

        assert "no longer on disk" in win.statusBar().currentMessage()

    def test_buffers_survive_so_unsaved_work_is_recoverable(self, main_window, tmp_path):
        win = main_window
        case_dir = tmp_path / "case"
        (case_dir / "system").mkdir(parents=True)
        dict_path = case_dir / "system" / "controlDict"
        dict_path.write_text("dummy v2;\n", encoding="utf-8")
        win._load_case_dir(str(case_dir))
        win.load_selected_file(str(dict_path))
        win.editor_panel.set_text("edited but never saved")
        win._on_user_text_changed()

        os.rename(case_dir, tmp_path / "gone")
        win._reload_file_list()

        assert win.state.file_dirty.get(str(dict_path)) is True
        assert "edited but never saved" in win.editor_panel.editor.toPlainText()


# ── closing while a command runs in the Terminal tab ─────────────────────────


class _BusyTerminal:
    def __init__(self, answer):
        self.answer = answer
        self.asked = []
        self.cleaned = False

    def confirm_stop_running(self, parent, action):
        self.asked.append(action)
        return self.answer

    def cleanup(self):
        self.cleaned = True


def test_close_is_refused_when_the_user_keeps_the_run(main_window):
    from PySide6.QtGui import QCloseEvent

    term = _BusyTerminal(answer=False)
    main_window.terminal_panel = term
    event = QCloseEvent()
    main_window.closeEvent(event)
    assert not event.isAccepted()
    assert term.asked == ["Closing FoDE"]
    assert not term.cleaned
    main_window.terminal_panel = None


def test_close_proceeds_when_the_user_agrees(main_window, monkeypatch):
    from PySide6.QtGui import QCloseEvent

    term = _BusyTerminal(answer=True)
    main_window.terminal_panel = term
    monkeypatch.setattr(main_window, "_confirm_discard_if_needed", lambda: True)
    event = QCloseEvent()
    main_window.closeEvent(event)
    assert event.isAccepted()
    assert term.cleaned
    main_window.terminal_panel = None


# ── the unsaved-changes question counts every dirty file ─────────────────────

def _case_with_two_dicts(tmp_path):
    (tmp_path / "system").mkdir()
    (tmp_path / "constant").mkdir()
    a = tmp_path / "system" / "controlDict"
    b = tmp_path / "system" / "fvSchemes"
    a.write_text("endTime 1;\n", encoding="utf-8")
    b.write_text("default none;\n", encoding="utf-8")
    return str(a), str(b)


def test_discard_question_covers_a_dirty_file_that_is_not_open(
    main_window, tmp_path, monkeypatch
):
    """Editing one file and moving to another left text_dirty False, and a
    close or case switch then dropped the first file's edits unasked."""
    a, b = _case_with_two_dicts(tmp_path)
    main_window._load_case_dir(str(tmp_path))
    main_window.state.file_dirty[a] = True
    main_window.state.current_file = b
    main_window.state.text_dirty = False

    asked = []
    monkeypatch.setattr(
        main_window, "_confirm", lambda title, text: asked.append(text) or False
    )
    assert main_window._confirm_discard_if_needed() is False
    # Named: "the text editor" would mean the clean file on screen.
    assert len(asked) == 1 and "controlDict has unsaved changes" in asked[0]


def test_discard_question_names_each_dirty_file(main_window, tmp_path, monkeypatch):
    a, b = _case_with_two_dicts(tmp_path)
    main_window._load_case_dir(str(tmp_path))
    main_window.state.file_dirty[a] = True
    main_window.state.file_dirty[b] = True

    asked = []
    monkeypatch.setattr(
        main_window, "_confirm", lambda title, text: asked.append(text) or True
    )
    assert main_window._confirm_discard_if_needed() is True
    assert os.path.join("system", "controlDict") in asked[0]
    assert os.path.join("system", "fvSchemes") in asked[0]


def test_no_discard_question_without_unsaved_changes(main_window, tmp_path, monkeypatch):
    _case_with_two_dicts(tmp_path)
    main_window._load_case_dir(str(tmp_path))
    monkeypatch.setattr(
        main_window, "_confirm", lambda *a: (_ for _ in ()).throw(AssertionError("asked"))
    )
    assert main_window._confirm_discard_if_needed() is True


# ── a binary field file is never written from a text buffer ──────────────────

def test_a_binary_field_file_opens_read_only_and_is_not_saved(main_window, tmp_path):
    (tmp_path / "system").mkdir()
    (tmp_path / "constant").mkdir()
    (tmp_path / "0").mkdir()
    (tmp_path / "system" / "controlDict").write_text("endTime 1;\n", encoding="utf-8")
    field = tmp_path / "0" / "U"
    raw = (
        b"FoamFile\n{\n    format binary;\n    class volVectorField;\n    object U;\n}\n"
        b"internalField nonuniform List<vector> 2\n(" + bytes([0, 200, 13, 10, 255, 128]) + b");\n"
    )
    field.write_bytes(raw)

    main_window._load_case_dir(str(tmp_path))
    path = str(field)
    assert path in main_window.state.binary_files
    assert main_window._is_read_only(path)

    main_window.load_selected_file(path)
    main_window.state.file_buffers[path] = "damaged"
    main_window.state.file_dirty[path] = True
    main_window.state.text_dirty = True
    main_window.save_file()
    main_window.save_all_files()
    assert field.read_bytes() == raw


# ── a tree edit over unapplied editor text says so ───────────────────────────

def _edit_first_value_in_tree(win) -> None:
    model = win.state.current_model
    index = model.index(0, model.COL_VALUE)
    assert model.setData(index, "2")


def test_a_tree_edit_over_unapplied_editor_text_warns(main_window, tmp_path, qtbot):
    """Text typed in the editor and never applied was replaced by the next
    tree edit with nothing said; the status bar now says it, and how to get
    the text back."""
    a, _ = _case_with_two_dicts(tmp_path)
    main_window._load_case_dir(str(tmp_path))
    main_window.load_selected_file(a)
    main_window.editor_panel.editor.insertPlainText("deltaT 0.1;\n")
    assert main_window.state.unapplied_text

    _edit_first_value_in_tree(main_window)
    qtbot.wait(10)

    assert "not applied" in main_window.statusBar().currentMessage()
    assert not main_window.state.unapplied_text
    main_window.state.file_dirty.clear()
    main_window.state.text_dirty = False


def test_a_tree_edit_with_the_editor_in_sync_does_not_warn(
    main_window, tmp_path, qtbot
):
    a, _ = _case_with_two_dicts(tmp_path)
    main_window._load_case_dir(str(tmp_path))
    main_window.load_selected_file(a)

    _edit_first_value_in_tree(main_window)
    qtbot.wait(10)

    assert "not applied" not in main_window.statusBar().currentMessage()
    main_window.state.file_dirty.clear()
    main_window.state.text_dirty = False


# ── the entries of a tree stay located in the text written from it ───────────

def _open_control_dict(main_window, tmp_path) -> None:
    (tmp_path / "system").mkdir()
    path = tmp_path / "system" / "controlDict"
    path.write_text(
        "application     icoFoam;\nstartTime       0;\nendTime         0.5;\n", encoding="utf-8"
    )
    main_window._load_case_dir(str(tmp_path))
    main_window.load_selected_file(str(path))


def test_a_tree_edit_keeps_entries_located_in_the_new_text(main_window, tmp_path):
    """An added entry moved the rest down; selecting one highlighted its old lines."""
    _open_control_dict(main_window, tmp_path)
    root = main_window.state.current_root
    first, last = root.children[0], root.children[-1]
    old_line = last.source_line

    main_window._tree_duplicate(first)

    span = main_window.state.source_spans[id(last)]
    assert span[0] == old_line + 1
    assert last.source_line == old_line
    lines = main_window.editor_panel.get_text().splitlines()
    assert lines[span[0] - 1].startswith(last.name)
    assert "stale" not in main_window.editor_autoscroll_checkbox.text()
    main_window.state.file_dirty.clear()
    main_window.state.text_dirty = False


def test_the_stale_mark_goes_once_the_tree_is_written_into_the_editor(main_window, tmp_path):
    """It stayed after a tree edit or Reload from Tree, though the text was the tree's again."""
    _open_control_dict(main_window, tmp_path)

    main_window._on_user_text_changed()
    assert "stale" in main_window.editor_autoscroll_checkbox.text()
    main_window.reload_text_from_tree()
    assert "stale" not in main_window.editor_autoscroll_checkbox.text()

    main_window._on_user_text_changed()
    assert main_window.state.source_spans is None
    main_window._after_model_edit()
    assert main_window.state.source_spans is not None
    assert "stale" not in main_window.editor_autoscroll_checkbox.text()
    main_window.state.file_dirty.clear()
    main_window.state.text_dirty = False


def test_a_duplicate_of_the_first_entry_goes_on_its_own_line(main_window, tmp_path):
    """With nothing before it in the file, the copy was written on the original's line."""
    _open_control_dict(main_window, tmp_path)
    main_window._tree_duplicate(main_window.state.current_root.children[0])
    assert main_window.editor_panel.get_text().startswith(
        "application     icoFoam;\napplication     icoFoam;\nstartTime"
    )
    main_window.state.file_dirty.clear()
    main_window.state.text_dirty = False


def test_comment_out_and_restore_leave_the_spacing_as_it_was(main_window, tmp_path):
    """A blank line appeared above the comment; restoring must give the text back exactly."""
    (tmp_path / "system").mkdir()
    path = tmp_path / "system" / "controlDict"
    text = "application     icoFoam;\n\nstartTime       0;\n\nPISO\n{\n    nCorr 2;\n    pRef 0;\n}\n"
    path.write_text(text, encoding="utf-8")
    main_window._load_case_dir(str(tmp_path))
    main_window.load_selected_file(str(path))
    root = main_window.state.current_root

    main_window._tree_comment_out(root.children[1])
    assert main_window.editor_panel.get_text() == text.replace("startTime ", "// startTime ")
    main_window._tree_restore_comment(root.children[1])
    assert main_window.editor_panel.get_text() == text

    piso = main_window.state.current_root.children[2]
    main_window._tree_comment_out(piso.children[1])
    assert "    nCorr 2;\n//     pRef 0;\n}" in main_window.editor_panel.get_text()
    main_window._tree_restore_comment(piso.children[1])
    assert main_window.editor_panel.get_text() == text
    main_window.state.file_dirty.clear()
    main_window.state.text_dirty = False
