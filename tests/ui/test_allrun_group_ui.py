# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Allrun Steps' group view: the folder's script across the cases it runs."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox, QWidget

from services import allrun as ar
from ui.dialogs.allrun_steps_dialog import GROUP_PREFIX, AllrunStepsDialog

ROOT = Path(__file__).resolve().parents[2]
GROUP_KEY = GROUP_PREFIX + "Allrun"


@pytest.fixture
def group(tmp_path):
    root = tmp_path / "floatingBody"
    shutil.copytree(ROOT / "tutorials" / "floatingBody", root)
    for app in ("blockMesh", "topoSet", "subsetMesh"):
        (root / "floatingBody" / f"log.{app}").write_text("Starting\nEnd\n")
    (root / "background" / "log.blockMesh").write_text("Starting\nEnd\n")
    return root


def _show_group(qtbot, group: Path, case: str) -> AllrunStepsDialog:
    dialog = AllrunStepsDialog()
    qtbot.addWidget(dialog)
    dialog.set_plan(
        str(group / case), None, scripts=ar.available_scripts(str(group / case)),
        group=ar.read_group_allrun(str(group)), group_scripts=("Allrun",),
    )
    return dialog


def _column(dialog: AllrunStepsDialog, column: int) -> list[str]:
    return [dialog._list.topLevelItem(i).text(column) for i in range(dialog._list.topLevelItemCount())]


class TestDialog:
    def test_rows_carry_their_case_and_their_own_state(self, qtbot, group):
        dialog = _show_group(qtbot, group, "background")
        assert not dialog._list.isColumnHidden(3)
        assert _column(dialog, 3) == ["floatingBody"] * 3 + ["background"] * 6
        assert dialog.row_states() == ["Done"] * 4 + ["Not run"] * 2 + [""] + ["Not run"] * 2
        assert "floatingBody/Allrun, 2 cases: 4 of 8 steps done." == dialog._summary.text()
        assert dialog.chosen_script() == GROUP_KEY and dialog.plan is None
        # The first unfinished step is selected: the merge, in the open case.
        assert dialog._current_index() == 4

    def test_only_the_open_cases_steps_can_be_run_from_here(self, qtbot, group):
        dialog = _show_group(qtbot, group, "background")
        dialog.select_row(3)  # background: blockMesh, done
        assert dialog._run_btn.isEnabled() and dialog._log_btn.isEnabled()
        assert not dialog._open_case_btn.isEnabled()
        dialog.select_row(0)  # floatingBody: blockMesh, done
        assert not dialog._run_btn.isEnabled() and not dialog._log_btn.isEnabled()
        assert dialog._open_case_btn.isEnabled()
        assert not dialog._run_from_btn.isVisibleTo(dialog)

    def test_open_this_case_names_the_rows_case(self, qtbot, group):
        dialog = _show_group(qtbot, group, "background")
        asked: list[str] = []
        logs: list[str] = []
        dialog.open_case_requested.connect(asked.append)
        dialog.log_requested.connect(logs.append)
        dialog.select_row(1)
        dialog._open_case_btn.click()
        dialog._on_activated(dialog._list.currentItem(), 0)  # another case's log is not opened here
        assert asked == [str(group / "floatingBody")] and logs == []

    def test_the_picker_offers_both_and_reports_the_choice(self, qtbot, group):
        case = group / "background"
        dialog = AllrunStepsDialog()
        qtbot.addWidget(dialog)
        dialog.set_plan(str(case), ar.read_allrun(str(case)), scripts=("Allrun",), group_scripts=("Allrun",))
        assert dialog._list.isColumnHidden(3) and dialog._script_row.isVisibleTo(dialog)
        assert [dialog._script_combo.itemData(i) for i in range(2)] == ["Allrun", GROUP_KEY]
        chosen: list[str] = []
        dialog.script_changed.connect(chosen.append)
        dialog._script_combo.setCurrentIndex(1)
        assert chosen == [GROUP_KEY]

    def test_selection_survives_a_refresh_of_the_same_view(self, qtbot, group):
        dialog = _show_group(qtbot, group, "background")
        dialog.select_row(7)
        dialog.set_plan(
            str(group / "background"), None, scripts=("Allrun",),
            group=ar.read_group_allrun(str(group)), group_scripts=("Allrun",),
        )
        assert dialog._current_index() == 7


class _FakeTerminal(QWidget):
    def __init__(self):
        super().__init__()
        self.commands: list[str] = []

    def running_commands(self) -> list[str]:
        return []

    def ensure_directory(self, path) -> bool:
        return True

    def set_working_directory(self, path) -> bool:
        return True

    def run_command(self, cmd: str) -> None:
        self.commands.append(cmd)

    def cleanup(self) -> None:
        pass


@pytest.fixture
def win(main_window, monkeypatch):
    main_window.terminal_panel = _FakeTerminal()

    def fake_exec(box):
        box._clicked = next(b for b in box.buttons() if b.text() == "Run")
        return 0

    monkeypatch.setattr(QMessageBox, "exec", fake_exec)
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda box: box._clicked)
    yield main_window
    main_window.terminal_panel = None


class TestWindow:
    def test_a_case_with_its_own_allrun_opens_on_it_and_offers_the_group(self, win, group):
        win._load_case_dir(str(group / "background"))
        win._on_allrun_steps_clicked()
        dialog = win._allrun_steps_dialog
        assert dialog.group is None and dialog.plan.script == "Allrun"
        assert dialog._script_combo.count() == 2
        dialog._script_combo.setCurrentIndex(1)
        assert dialog.group is not None and len(dialog.group.rows) == 9
        win._refresh_allrun_steps()  # the choice is kept
        assert dialog.group is not None

    def test_a_mesh_case_without_an_allrun_opens_on_the_group(self, win, group):
        win._load_case_dir(str(group / "floatingBody"))
        win._on_allrun_steps_clicked()
        dialog = win._allrun_steps_dialog
        assert dialog.group is not None
        assert not dialog._create_btn.isVisibleTo(dialog)

    def test_a_lone_case_is_offered_no_group(self, win, tmp_path):
        shutil.copytree(ROOT / "tutorials" / "damBreak", tmp_path / "damBreak")
        win._load_case_dir(str(tmp_path / "damBreak"))
        win._on_allrun_steps_clicked()
        dialog = win._allrun_steps_dialog
        assert dialog.group is None and dialog._script_combo.count() == 1

    def test_running_a_step_of_the_open_case_from_the_group_view(self, win, group):
        win._load_case_dir(str(group / "background"))
        win._on_allrun_steps_clicked()
        win._refresh_allrun_steps(GROUP_KEY)
        win._on_allrun_run_requested(3, False)   # background: blockMesh, has a log
        assert win.terminal_panel.commands == [ar.RUN_FUNCTIONS + " && runApplication -o blockMesh"]

    def test_another_cases_step_is_never_sent_to_this_terminal(self, win, group):
        win._load_case_dir(str(group / "background"))
        win._on_allrun_steps_clicked()
        win._refresh_allrun_steps(GROUP_KEY)
        win._on_allrun_run_requested(0, False)   # floatingBody: blockMesh
        win._on_allrun_run_requested(3, True)    # Run From Here has no meaning across cases
        assert win.terminal_panel.commands == []

    def test_open_this_case_switches_and_the_window_follows(self, win, group):
        win._load_case_dir(str(group / "background"))
        win._on_allrun_steps_clicked()
        win._refresh_allrun_steps(GROUP_KEY)
        dialog = win._allrun_steps_dialog
        dialog.show()
        dialog.select_row(0)
        dialog._open_case_btn.click()
        assert Path(win.state.current_case_dir) == group / "floatingBody"
        # Still the group view, now with floatingBody's rows the ones to run.
        assert dialog.group is not None and dialog.case_dir == str(group / "floatingBody")
        dialog.select_row(0)
        assert dialog._run_btn.isEnabled()
        dialog.hide()
