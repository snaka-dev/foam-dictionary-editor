# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Tests for ui/mixins/_case_ops.py -- duplicating and saving-as a whole case.

These are the operations that copy, overwrite and delete whole directories of the user's
work: `_confirm_and_remove_existing_dir` runs `shutil.rmtree` on a directory the user
named, and `save_as_new_case` writes every dirty editor buffer into the copy. The mixin
sat at 16% covered, which is the wrong way round for the code that can destroy a case.
"""
from __future__ import annotations

from pathlib import Path

import pytest

CONTROL_DICT = (
    "FoamFile { version 2.0; format ascii; class dictionary; object controlDict; }\n"
    "application icoFoam;\nendTime 1;\n"
)


@pytest.fixture
def case(tmp_path):
    src = tmp_path / "src"
    (src / "system").mkdir(parents=True)
    (src / "system" / "controlDict").write_text(CONTROL_DICT, encoding="utf-8")
    (src / "system" / "fvSchemes").write_text(
        "FoamFile { version 2.0; format ascii; class dictionary; object fvSchemes; }\n"
        "ddtSchemes { default Euler; }\n", encoding="utf-8")
    # Not in TARGET_FILES and not registered as an extra: only a full copy takes it.
    (src / "notes.txt").write_text("scratch\n", encoding="utf-8")
    return src


@pytest.fixture
def win(main_window, case, monkeypatch):
    main_window._load_case_dir(str(case))
    # Default: say yes to everything. Individual tests narrow this.
    monkeypatch.setattr(type(main_window), "_confirm", lambda self, *a, **k: True)
    monkeypatch.setattr(type(main_window), "_error", lambda self, *a, **k: None)
    return main_window


class TestOverwriteGuard:
    """_confirm_and_set_aside_existing_dir -- what stands behind every copy destination.

    An existing destination is deleted whole, so it is replaced only when it is
    recognisably a case, only after a question that says so, and only once the
    copy that replaces it has succeeded.
    """

    def _go(self, win, dest):
        return win._confirm_and_set_aside_existing_dir(dest, "T", win.state.current_case_dir)

    def test_a_free_destination_needs_no_confirmation(self, win, tmp_path, monkeypatch):
        asked: list[str] = []
        monkeypatch.setattr(
            type(win), "_confirm", lambda self, t, m: asked.append(t) or True
        )
        assert self._go(win, tmp_path / "new") == (True, None)
        assert asked == []

    def test_an_existing_case_is_set_aside_only_after_a_yes(self, win, tmp_path):
        dest = tmp_path / "existing"
        (dest / "system").mkdir(parents=True)
        ok, aside = self._go(win, dest)
        assert ok and not dest.exists()
        assert aside is not None and (aside / "system").is_dir()

    def test_declining_leaves_the_directory_alone(self, win, tmp_path, monkeypatch):
        dest = tmp_path / "existing"
        (dest / "system").mkdir(parents=True)
        monkeypatch.setattr(type(win), "_confirm", lambda self, *a, **k: False)
        assert self._go(win, dest) == (False, None)
        assert (dest / "system").is_dir(), "the directory was removed despite a No"

    def test_the_prompt_names_the_directory_and_what_is_lost(self, win, tmp_path, monkeypatch):
        dest = tmp_path / "existing"
        (dest / "system").mkdir(parents=True)
        (dest / "system" / "controlDict").write_text("x", encoding="utf-8")
        seen: list[str] = []
        monkeypatch.setattr(
            type(win), "_confirm", lambda self, t, m: seen.append(m) or False
        )
        self._go(win, dest)
        assert str(dest) in seen[0]
        assert "2 items" in seen[0]

    def test_a_failed_rename_refuses_rather_than_continuing(self, win, tmp_path, monkeypatch):
        import os

        dest = tmp_path / "existing"
        dest.mkdir()
        monkeypatch.setattr(
            os, "rename", lambda *a, **k: (_ for _ in ()).throw(OSError("busy"))
        )
        reported: list[str] = []
        monkeypatch.setattr(type(win), "_error", lambda self, t, m: reported.append(m))
        assert self._go(win, dest) == (False, None)
        assert reported, "a failed rename was not reported"

    def test_a_folder_that_is_not_a_case_is_never_replaced(self, win, tmp_path, monkeypatch):
        dest = tmp_path / "thesis"
        dest.mkdir()
        (dest / "chapter1.tex").write_text("x", encoding="utf-8")
        asked: list[str] = []
        monkeypatch.setattr(type(win), "_confirm", lambda self, t, m: asked.append(m) or True)
        assert self._go(win, dest) == (False, None)
        assert asked == [] and (dest / "chapter1.tex").is_file()

    def test_the_parent_folder_spelled_as_a_dot_is_never_replaced(self, win, tmp_path):
        """`<parent>/.` is the parent; here it holds the open case."""
        assert self._go(win, tmp_path / ".") == (False, None)
        assert (tmp_path / "src" / "system").is_dir()

    def test_a_failed_copy_puts_the_old_case_back(self, win, tmp_path, monkeypatch):
        dest = tmp_path / "existing"
        (dest / "system").mkdir(parents=True)
        (dest / "system" / "controlDict").write_text("old", encoding="utf-8")

        def half_copy(self, source, dest, copy_all):
            (dest / "system").mkdir(parents=True)
            raise OSError(28, "No space left on device")

        monkeypatch.setattr(type(win), "_copy_case", half_copy)
        win._run_duplicate(str(win.state.current_case_dir), dest, copy_all=False)
        assert (dest / "system" / "controlDict").read_text(encoding="utf-8") == "old"
        assert [p.name for p in tmp_path.iterdir() if "fode-replaced" in p.name] == []

    def test_a_successful_copy_leaves_nothing_set_aside(self, win, tmp_path, monkeypatch):
        dest = tmp_path / "existing"
        (dest / "system").mkdir(parents=True)
        (dest / "stale.txt").write_text("old", encoding="utf-8")
        monkeypatch.setattr(type(win), "_confirm", lambda self, t, m: "Open" not in m)
        win._run_duplicate(str(win.state.current_case_dir), dest, copy_all=False)
        assert (dest / "system" / "controlDict").is_file()
        assert not (dest / "stale.txt").exists()
        assert [p.name for p in tmp_path.iterdir() if "fode-replaced" in p.name] == []


class TestReplaceDestinationProblem:
    def test_what_may_and_may_not_be_replaced(self, tmp_path, monkeypatch):
        from services.case_paths import (
            DEST_NOT_A_CASE,
            DEST_NOT_A_DIRECTORY,
            DEST_PROTECTED,
            replace_destination_problem,
        )

        home = tmp_path / "home"
        (home / "run" / "cavity" / "system").mkdir(parents=True)
        (home / "run" / "empty").mkdir()
        (home / "run" / "notes").mkdir()
        (home / "run" / "notes" / "a.txt").write_text("x", encoding="utf-8")
        (home / "run" / "file").write_text("x", encoding="utf-8")
        library = tmp_path / "library"
        (library / "system").mkdir(parents=True)  # looks like a case; still protected
        monkeypatch.setattr("pathlib.Path.home", classmethod(lambda cls: home))

        check = replace_destination_problem
        assert check(home / "run" / "absent") is None
        assert check(home / "run" / "cavity") is None
        assert check(home / "run" / "empty") is None
        assert check(home / "run" / "notes") == DEST_NOT_A_CASE
        assert check(home / "run" / "file") == DEST_NOT_A_DIRECTORY
        assert check(home) == DEST_PROTECTED
        assert check(home / "run" / "..") == DEST_PROTECTED
        assert check(tmp_path) == DEST_PROTECTED  # holds home
        assert check(library, [library]) == DEST_PROTECTED
        assert check(home / "run" / "cavity", [home / "run" / "cavity"]) == DEST_PROTECTED


class TestDuplicate:
    def test_visible_only_leaves_untracked_files_behind(self, win, tmp_path):
        dest = tmp_path / "copy"
        win._run_duplicate(str(win.state.current_case_dir), dest, copy_all=False)
        assert (dest / "system" / "controlDict").is_file()
        assert not (dest / "notes.txt").exists()

    def test_copy_all_takes_everything(self, win, tmp_path):
        dest = tmp_path / "copy"
        win._run_duplicate(str(win.state.current_case_dir), dest, copy_all=True)
        assert (dest / "notes.txt").is_file()

    def test_copy_all_leaves_the_lesson_recording_behind(self, win, tmp_path):
        """A recording left behind must not turn up in the copy; one carried along
        is copied by its own move_to."""
        source = Path(str(win.state.current_case_dir))
        (source / ".fode-lesson").mkdir()
        (source / ".fode-lesson" / "events.jsonl").write_text("{}\n")
        dest = tmp_path / "copy"
        win._run_duplicate(str(source), dest, copy_all=True)
        assert (dest / "notes.txt").is_file() and not (dest / ".fode-lesson").exists()

    def test_a_declined_overwrite_copies_nothing(self, win, tmp_path, monkeypatch):
        dest = tmp_path / "copy"
        dest.mkdir()
        (dest / "marker").write_text("keep me\n", encoding="utf-8")
        monkeypatch.setattr(type(win), "_confirm", lambda self, *a, **k: False)
        win._run_duplicate(str(win.state.current_case_dir), dest, copy_all=True)
        assert (dest / "marker").read_text(encoding="utf-8") == "keep me\n"
        assert not (dest / "system").exists()

    def test_a_copy_failure_is_reported_and_does_not_open_the_case(
        self, win, tmp_path, monkeypatch
    ):
        import shutil

        before = win.state.current_case_dir
        monkeypatch.setattr(
            shutil, "copytree", lambda *a, **k: (_ for _ in ()).throw(OSError("no space"))
        )
        reported: list[str] = []
        monkeypatch.setattr(type(win), "_error", lambda self, t, m: reported.append(m))
        win._run_duplicate(str(before), tmp_path / "copy", copy_all=True)
        assert reported
        assert win.state.current_case_dir == before

    def test_saying_no_to_opening_it_leaves_the_current_case(self, win, tmp_path, monkeypatch):
        before = win.state.current_case_dir
        # A destination that does not exist skips the overwrite guard entirely, so the
        # only prompt reached is "open the duplicated case now?".
        monkeypatch.setattr(type(win), "_confirm", lambda self, *a, **k: False)
        win._run_duplicate(str(before), tmp_path / "copy", copy_all=False)
        assert (tmp_path / "copy" / "system" / "controlDict").is_file()
        assert win.state.current_case_dir == before

    def test_the_cases_tab_is_told_about_the_copy(self, win, tmp_path, monkeypatch):
        # Found by hand: the copy did not appear in the Cases tab until a manual refresh.
        added = []
        monkeypatch.setattr(win._case_navigator, "notify_added", added.append)
        monkeypatch.setattr(type(win), "_confirm", lambda self, *a, **k: False)
        win._run_duplicate(str(win.state.current_case_dir), tmp_path / "copy", copy_all=False)
        assert added == [tmp_path / "copy"]


class TestSaveAsNewCase:
    """The half that is easy to get wrong: unsaved edits must reach the copy."""

    def test_an_unsaved_edit_is_written_into_the_copy(self, win, tmp_path, monkeypatch, stub_dialog):
        dest = tmp_path / "saved"
        path = str(Path(win.state.current_case_dir) / "system" / "controlDict")
        win.state.file_buffers[path] = CONTROL_DICT.replace("endTime 1;", "endTime 999;")
        win.state.file_dirty[path] = True
        stub_dialog("ui.mixins._case_ops.SaveAsNewCaseDialog", destination_path=dest, copy_all_files=False)

        win.save_as_new_case()

        assert "endTime 999;" in (dest / "system" / "controlDict").read_text(encoding="utf-8")

    def test_the_original_case_keeps_its_file_on_disk(self, win, tmp_path, monkeypatch, stub_dialog):
        dest = tmp_path / "saved"
        src_file = Path(win.state.current_case_dir) / "system" / "controlDict"
        path = str(src_file)
        win.state.file_buffers[path] = CONTROL_DICT.replace("endTime 1;", "endTime 999;")
        win.state.file_dirty[path] = True
        stub_dialog("ui.mixins._case_ops.SaveAsNewCaseDialog", destination_path=dest, copy_all_files=False)

        win.save_as_new_case()

        assert "endTime 1;" in src_file.read_text(encoding="utf-8")

    def test_a_clean_file_is_copied_not_rewritten(self, win, tmp_path, monkeypatch, stub_dialog):
        dest = tmp_path / "saved"
        stub_dialog("ui.mixins._case_ops.SaveAsNewCaseDialog", destination_path=dest, copy_all_files=False)
        win.save_as_new_case()
        assert (dest / "system" / "fvSchemes").read_text(encoding="utf-8").startswith("FoamFile")




class TestOpenCase:
    def test_a_valid_case_is_opened_and_remembered(
        self, win, case, tmp_path, monkeypatch, choose_directory, answer_message_box
    ):
        from PySide6.QtWidgets import QMessageBox as QMB

        from app_config import get_app_config

        other = tmp_path / "other"
        (other / "system").mkdir(parents=True)
        choose_directory(other)
        answer_message_box(QMB.StandardButton.Open)

        win.open_case()

        assert win.state.current_case_dir == str(other)
        # The *parent* is remembered, so the chooser reopens beside the case next time.
        assert get_app_config().get_default_case_dir() == str(tmp_path)

    def test_a_cancelled_chooser_changes_nothing(self, win, monkeypatch):
        import ui.mixins._case_ops as co

        before = win.state.current_case_dir
        monkeypatch.setattr(
            co.QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: "")
        )
        win.open_case()
        assert win.state.current_case_dir == before

    def test_a_directory_that_is_not_a_case_needs_confirming(
        self, win, tmp_path, monkeypatch, choose_directory, answer_message_box
    ):
        from PySide6.QtWidgets import QMessageBox as QMB

        plain = tmp_path / "not-a-case"
        plain.mkdir()
        before = win.state.current_case_dir
        choose_directory(plain)
        answer_message_box(QMB.StandardButton.Cancel)

        win.open_case()

        assert win.state.current_case_dir == before

    def test_confirming_opens_it_anyway(
        self, win, tmp_path, monkeypatch, choose_directory, answer_message_box
    ):
        from PySide6.QtWidgets import QMessageBox as QMB

        plain = tmp_path / "not-a-case"
        plain.mkdir()
        choose_directory(plain)
        answer_message_box(QMB.StandardButton.Open)

        win.open_case()

        assert win.state.current_case_dir == str(plain)


class TestDetailPaneOnCaseSwitch:
    def test_detail_pane_is_cleared_when_another_case_opens(self, win, case, tmp_path, qapp):
        """The pane used to keep the old case's entry beside the new case's empty tree."""
        from ui.panels.detail_panel import _PAGE_EMPTY

        win.load_selected_file(str(case / "system" / "controlDict"))
        model = win.state.current_model
        row = next(r for r in range(model.rowCount()) if model.data(model.index(r, 0)) == "endTime")
        win.tree.setCurrentIndex(win.proxy_model.mapFromSource(model.index(row, 0)))
        qapp.processEvents()
        assert win.detail_panel._stack.currentIndex() != _PAGE_EMPTY

        other = tmp_path / "other"
        (other / "system").mkdir(parents=True)
        win._load_case_dir(str(other))
        assert win.detail_panel._stack.currentIndex() == _PAGE_EMPTY


class TestConfirmOpenDir:
    def test_a_real_case_needs_no_question(self, win, case, monkeypatch):
        import ui.mixins._case_ops as co

        asked: list[int] = []
        monkeypatch.setattr(
            co.QMessageBox, "warning", staticmethod(lambda *a, **k: asked.append(1)))
        assert win._confirm_open_dir(str(case)) is True
        assert asked == []

    def test_a_bare_directory_is_questioned(self, win, tmp_path, monkeypatch, answer_message_box):
        from PySide6.QtWidgets import QMessageBox as QMB

        plain = tmp_path / "plain"
        plain.mkdir()
        answer_message_box(QMB.StandardButton.Cancel)
        assert win._confirm_open_dir(str(plain)) is False


class TestReloadCase:
    def test_a_clean_case_reloads_without_asking(self, win, case, monkeypatch):
        import ui.mixins._case_ops as co

        asked: list[int] = []
        monkeypatch.setattr(
            co.QMessageBox, "question", staticmethod(lambda *a, **k: asked.append(1)))
        win.reload_case()
        assert asked == []
        assert win.state.current_case_dir == str(case)

    def test_unsaved_changes_are_confirmed_before_discarding(
        self, win, case, monkeypatch, answer_message_box
    ):
        from PySide6.QtWidgets import QMessageBox as QMB

        target = str(Path(case) / "system" / "controlDict")
        win.state.file_buffers[target] = "edited\n"
        win.state.file_dirty[target] = True
        answer_message_box(QMB.StandardButton.No)

        win.reload_case()

        assert win.state.file_buffers[target] == "edited\n", "the edit was discarded after a No"

    def test_saying_yes_discards_them(self, win, case, monkeypatch, answer_message_box):
        from PySide6.QtWidgets import QMessageBox as QMB

        target = str(Path(case) / "system" / "controlDict")
        win.state.file_buffers[target] = "edited\n"
        win.state.file_dirty[target] = True
        answer_message_box(QMB.StandardButton.Yes)

        win.reload_case()

        assert win.state.file_buffers.get(target, CONTROL_DICT) != "edited\n"

    def test_with_no_case_open_it_says_so(self, main_window, monkeypatch):
        import ui.mixins._case_ops as co

        told: list[int] = []
        monkeypatch.setattr(
            co.QMessageBox, "information", staticmethod(lambda *a, **k: told.append(1)))
        main_window.state.current_case_dir = None
        main_window.reload_case()
        assert told, "reload with no case open reported nothing"


class TestCaseLibraryPicker:
    def test_an_empty_library_tells_the_user_instead_of_opening_a_chooser(
        self, win, monkeypatch
    ):
        import ui.mixins._case_ops as co
        from app_config import get_app_config

        for d in get_app_config().get_case_library_dirs():
            get_app_config().remove_case_library_dir(d)
        told: list[int] = []
        monkeypatch.setattr(
            co.QMessageBox, "information", staticmethod(lambda *a, **k: told.append(1)))
        opened: list[int] = []
        monkeypatch.setattr(
            co.QFileDialog, "getExistingDirectory",
            staticmethod(lambda *a, **k: opened.append(1) or ""))

        assert win._pick_case_from_library("t") is None
        assert told and not opened

    def test_a_single_library_is_browsed_without_asking_which(
        self, win, case, tmp_path, monkeypatch
    , choose_directory):
        import ui.mixins._case_ops as co
        from app_config import get_app_config

        get_app_config().add_case_library_dir(str(tmp_path))
        asked: list[int] = []
        monkeypatch.setattr(
            co.QInputDialog, "getItem", staticmethod(lambda *a, **k: asked.append(1) or ("", False)))
        choose_directory(case)

        assert win._pick_case_from_library("t") == str(case)
        assert asked == [], "asked which library when there is only one"

    def test_several_libraries_ask_which_one(self, win, case, tmp_path, monkeypatch, choose_directory):
        import ui.mixins._case_ops as co
        from app_config import get_app_config

        cfg = get_app_config()
        cfg.add_case_library_dir(str(tmp_path))
        cfg.add_case_library_dir(str(tmp_path / "second"))
        seen: list[list[str]] = []
        monkeypatch.setattr(
            co.QInputDialog, "getItem",
            staticmethod(lambda *a, **k: seen.append(list(a[3])) or (a[3][0], True)))
        choose_directory(case)

        assert win._pick_case_from_library("t") == str(case)
        assert seen and len(seen[0]) == 2

    def test_cancelling_the_library_choice_returns_nothing(self, win, tmp_path, monkeypatch):
        import ui.mixins._case_ops as co
        from app_config import get_app_config

        cfg = get_app_config()
        cfg.add_case_library_dir(str(tmp_path))
        cfg.add_case_library_dir(str(tmp_path / "second"))
        monkeypatch.setattr(
            co.QInputDialog, "getItem", staticmethod(lambda *a, **k: ("", False)))

        assert win._pick_case_from_library("t") is None


class TestSettingsActions:
    def test_setting_the_default_case_directory_persists_it(
        self, win, tmp_path, monkeypatch, choose_directory, answer_message_box
    ):
        from app_config import get_app_config

        choose_directory(tmp_path)
        answer_message_box(None)
        win.set_default_case_directory()
        assert get_app_config().get_default_case_dir() == str(tmp_path)

    def test_cancelling_leaves_it_alone(self, win, monkeypatch):
        import ui.mixins._case_ops as co
        from app_config import get_app_config

        before = get_app_config().get_default_case_dir()
        monkeypatch.setattr(
            co.QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: ""))
        win.set_default_case_directory()
        assert get_app_config().get_default_case_dir() == before

    def test_reset_window_size_restores_the_default(self, win, monkeypatch, answer_message_box):
        from app_config import get_app_config
        from app_config.defaults import DEFAULT_WINDOW_HEIGHT, DEFAULT_WINDOW_WIDTH

        win.resize(900, 640)
        monkeypatch.setattr(type(win), "_confirm", lambda self, *a, **k: True)
        answer_message_box(None)   # the Yes path ends in a modal "Size Reset" box
        win.reset_window_size()
        assert get_app_config().get_window_size() == [DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT]

    def test_reset_window_size_also_drops_the_saved_geometry(self, win, monkeypatch, answer_message_box):
        """Without this the reset does not survive a restart.

        `restore_session` reapplies the stored geometry blob, which wins over
        `window_size` -- so a reset that only rewrote `window_size` would be undone by
        the next launch and the window would come back the size just reset away from.
        The first version of this test asserted only the window_size half and passed
        happily with `clear_session_geometry()` deleted.
        """
        from app_config import get_app_config

        cfg = get_app_config()
        cfg.set_session_state({"geometry": "blob", "window_size": [900, 640], "upper_tab": "Tree"})
        monkeypatch.setattr(type(win), "_confirm", lambda self, *a, **k: True)
        answer_message_box(None)

        win.reset_window_size()

        state = cfg.get_session_state() or {}
        assert "geometry" not in state
        assert "window_size" not in state
        assert state.get("upper_tab") == "Tree", "unrelated layout was discarded too"

    def test_declining_the_reset_keeps_the_current_size(self, win, monkeypatch):
        from app_config import get_app_config

        get_app_config().set_window_size(900, 640)
        monkeypatch.setattr(type(win), "_confirm", lambda self, *a, **k: False)
        win.reset_window_size()
        assert get_app_config().get_window_size() == [900, 640]
