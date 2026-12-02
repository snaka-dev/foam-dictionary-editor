# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Related cases: the toolbar switcher, the Cases-tab mark and Duplicate Case Group.

The group itself is found by services/case_group.py (tests/services/test_case_group.py);
these cover what the window does with one.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog

from model.case_tree_model import CASE_MARKER, RELATED_MARKER

CONTROL_DICT = (
    "FoamFile { version 2.0; format ascii; class dictionary; object controlDict; }\n"
    "application overInterDyMFoam;\nendTime 1;\n"
)
MERGE = "runApplication blockMesh\nrunApplication mergeMeshes . ../floatingBody -overwrite\n"


def _case(parent: Path, name: str) -> Path:
    case = parent / name
    (case / "system").mkdir(parents=True)
    (case / "system" / "controlDict").write_text(CONTROL_DICT, encoding="utf-8")
    return case


@pytest.fixture
def group(tmp_path):
    """An overset pair in a folder of its own, beside an unrelated case."""
    root = tmp_path / "study"
    background = _case(root, "background")
    (background / "Allrun.pre").write_text(MERGE, encoding="utf-8")
    (background / "notes.txt").write_text("scratch\n", encoding="utf-8")
    _case(root, "floatingBody")
    _case(root, "bystander")
    (root / "Allrun").write_text(
        "(cd floatingBody && ./Allrun.pre)\n(cd background && ./Allrun.pre)\n", encoding="utf-8"
    )
    (root / "README.txt").write_text("about\n", encoding="utf-8")
    (root / "results.csv").write_text("1\n", encoding="utf-8")
    return root


@pytest.fixture
def win(main_window, monkeypatch):
    monkeypatch.setattr(type(main_window), "_confirm", lambda self, *a, **k: True)
    monkeypatch.setattr(type(main_window), "_error", lambda self, *a, **k: None)
    return main_window


def _entries(win) -> list[str]:
    return [a.text() for a in win.related_cases_btn.menu().actions() if not a.isSeparator()]


class TestSwitcher:
    def test_hidden_for_a_case_that_stands_alone(self, win, group):
        win._load_case_dir(str(group / "bystander"))
        assert not win._related_cases_action.isVisible()
        assert win._case_group is None

    def test_lists_the_other_cases_with_their_roles(self, win, group):
        win._load_case_dir(str(group / "background"))
        assert win._related_cases_action.isVisible()
        assert _entries(win) == ["floatingBody  (mesh donor)", "Duplicate Case Group…"]
        assert "(1)" in win.related_cases_btn.text()

    def test_the_strip_above_the_tabs_names_them_without_a_click(self, win, group):
        bar = win.related_cases_bar
        win._load_case_dir(str(group / "bystander"))
        assert bar.isHidden() and bar.rows() == []
        win._load_case_dir(str(group / "background"))
        assert not bar.isHidden()
        assert bar.rows() == [("⇄ floatingBody  (mesh donor)", str(group / "floatingBody"))]
        assert "main case" in bar._header.text()
        bar.click_row(0)
        assert Path(win.state.current_case_dir) == group / "floatingBody"
        assert bar.rows() == [("⇄ background  (main case)", str(group / "background"))]
        win._close_case()
        assert bar.isHidden() and bar.rows() == []

    def test_the_strip_does_not_keep_the_column_from_closing(self, win, group):
        win._load_case_dir(str(group / "background"))
        assert win.main_splitter.widget(0).minimumSizeHint().width() <= (
            win.left_tabs.minimumSizeHint().width()
        )

    def test_the_donor_lists_the_main_case(self, win, group):
        win._load_case_dir(str(group / "floatingBody"))
        assert _entries(win)[0] == "background  (main case)"

    def test_an_entry_opens_that_case(self, win, group):
        win._load_case_dir(str(group / "background"))
        win.related_cases_btn.menu().actions()[0].trigger()
        assert Path(win.state.current_case_dir) == group / "floatingBody"
        assert _entries(win)[0] == "background  (main case)"

    def test_switching_asks_about_unsaved_edits(self, win, group, monkeypatch):
        win._load_case_dir(str(group / "background"))
        monkeypatch.setattr(type(win), "_confirm_discard_if_needed", lambda self: False)
        win.related_cases_btn.menu().actions()[0].trigger()
        assert Path(win.state.current_case_dir) == group / "background"

    def test_follows_the_script_as_it_changes(self, win, group):
        win._load_case_dir(str(group / "background"))
        (group / "Allrun").unlink()
        (group / "background" / "Allrun.pre").write_text("runApplication blockMesh\n")
        win._reload_file_list()
        assert not win._related_cases_action.isVisible()

    def test_hidden_again_when_the_case_is_closed(self, win, group):
        win._load_case_dir(str(group / "background"))
        win._close_case()
        assert not win._related_cases_action.isVisible()
        assert _entries(win) == []

    def test_cases_tab_marks_the_related_case(self, win, group):
        win._load_case_dir(str(group / "background"))
        model = win._case_navigator.model

        def shown(name: str) -> str:
            return model.data(model.index_for_path(group / name), Qt.ItemDataRole.DisplayRole)

        assert shown("floatingBody") == f"{CASE_MARKER}floatingBody{RELATED_MARKER}"
        assert shown("background") == f"{CASE_MARKER}background"
        assert shown("bystander") == f"{CASE_MARKER}bystander"
        win._close_case()
        assert shown("floatingBody") == f"{CASE_MARKER}floatingBody"


class _Dialog:
    """Stands in for DuplicateCaseDialog: accepts, with a fixed destination."""

    destination: Path
    copy_all = True
    sources: list[str] = []

    def __init__(self, source, default_dest_parent=None, parent=None):
        type(self).sources.append(source)
        self.destination_path = type(self).destination
        self.copy_all_files = type(self).copy_all

    def setWindowTitle(self, _title):
        pass

    def exec(self):
        return QDialog.DialogCode.Accepted


@pytest.fixture
def dialog(monkeypatch, tmp_path):
    from ui.mixins import _case_ops

    _Dialog.destination = tmp_path / "copy"
    _Dialog.copy_all = True
    _Dialog.sources = []
    monkeypatch.setattr(_case_ops, "DuplicateCaseDialog", _Dialog)
    return _Dialog


def _answer(win, monkeypatch, key):
    asked: list[dict] = []

    def choose(self, title, text, choices, **kwargs):
        asked.append({"text": text, "keys": [c[0] for c in choices], **kwargs})
        return key

    monkeypatch.setattr(type(win), "_choose", choose)
    return asked


class TestDuplicateGroup:
    def test_whole_group_copies_the_members_and_the_folder_scripts(
        self, win, group, dialog, monkeypatch, tmp_path
    ):
        asked = _answer(win, monkeypatch, "group")
        win._duplicate_case_from(str(group / "background"))
        copy = tmp_path / "copy"
        assert asked[0]["default"] == "group"
        assert "• floatingBody" in asked[0]["text"]
        assert dialog.sources == [str(group)]
        assert (copy / "background" / "Allrun.pre").read_text() == MERGE
        assert (copy / "background" / "notes.txt").exists()
        assert (copy / "floatingBody" / "system" / "controlDict").exists()
        assert (copy / "Allrun").exists() and (copy / "README.txt").exists()
        # Not of the group: another case in the folder, and the folder's other files.
        assert not (copy / "bystander").exists()
        assert not (copy / "results.csv").exists()
        # The copy of the case that was asked for is opened, and finds its donor.
        assert Path(win.state.current_case_dir) == copy / "background"
        assert _entries(win)[0] == "floatingBody  (mesh donor)"

    def test_visible_files_mode_applies_to_each_member(
        self, win, group, dialog, monkeypatch, tmp_path
    ):
        dialog.copy_all = False
        _answer(win, monkeypatch, "group")
        win._duplicate_case_from(str(group / "background"))
        copy = tmp_path / "copy"
        assert (copy / "background" / "Allrun.pre").exists()
        assert not (copy / "background" / "notes.txt").exists()
        assert (copy / "floatingBody" / "system" / "controlDict").exists()

    def test_this_case_only_copies_one_case(self, win, group, dialog, monkeypatch, tmp_path):
        _answer(win, monkeypatch, "case")
        win._duplicate_case_from(str(group / "background"))
        assert dialog.sources == [str(group / "background")]
        assert (tmp_path / "copy" / "system" / "controlDict").exists()
        assert not (tmp_path / "copy" / "floatingBody").exists()

    def test_cancel_copies_nothing(self, win, group, dialog, monkeypatch, tmp_path):
        _answer(win, monkeypatch, None)
        win._duplicate_case_from(str(group / "background"))
        assert dialog.sources == []
        assert not (tmp_path / "copy").exists()

    def test_a_lone_case_is_not_asked_about(self, win, group, dialog, monkeypatch, tmp_path):
        asked = _answer(win, monkeypatch, "group")
        win._duplicate_case_from(str(group / "bystander"))
        assert asked == []
        assert (tmp_path / "copy" / "system" / "controlDict").exists()

    def test_a_script_only_member_defaults_to_the_one_case(
        self, win, tmp_path, dialog, monkeypatch
    ):
        root = tmp_path / "tutorials"
        _case(root, "a")
        _case(root, "b")
        (root / "Allrun").write_text("(cd a && ./Allrun)\n(cd b && ./Allrun)\n")
        asked = _answer(win, monkeypatch, None)
        win._duplicate_case_from(str(root / "a"))
        assert asked[0]["default"] == "case"

    def test_menu_entry_takes_the_group_without_asking(
        self, win, group, dialog, monkeypatch, tmp_path
    ):
        win._load_case_dir(str(group / "floatingBody"))
        asked = _answer(win, monkeypatch, None)
        win.related_cases_btn.menu().actions()[-1].trigger()
        assert asked == []
        assert Path(win.state.current_case_dir) == tmp_path / "copy" / "floatingBody"

    def test_an_existing_folder_that_is_not_a_case_is_not_replaced(
        self, win, group, dialog, monkeypatch, tmp_path
    ):
        (tmp_path / "copy").mkdir()
        (tmp_path / "copy" / "mine.txt").write_text("keep\n")
        _answer(win, monkeypatch, "group")
        win._duplicate_case_from(str(group / "background"))
        assert (tmp_path / "copy" / "mine.txt").read_text() == "keep\n"
        assert not (tmp_path / "copy" / "background").exists()

    def test_the_group_folder_itself_is_refused_as_destination(
        self, win, group, dialog, monkeypatch
    ):
        dialog.destination = group / "background" / "inside"
        _answer(win, monkeypatch, "group")
        win._duplicate_case_from(str(group / "background"))
        assert not (group / "background" / "inside").exists()
