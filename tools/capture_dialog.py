#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Capture the gallery's dialog shots, reproducibly.

`capture_screenshots.py` applies a `WindowState` to a `MainWindow` and captures
that one window. A dialog is a top-level X window of its own rather than part of
the main window's frame, so it is out of that tool's reach — which is why the
gallery's dialog images were hand-taken, and why they drifted: the hand-taken
`find_foam_example.png` this replaced carried the desktop theme, window
decorations and taskbar of the machine it was captured on, none of which matched
the rest of the gallery, and it predated two of the buttons it was showing off.

The shots live in `DIALOG_SHOTS` below rather than in a JSON spec: a dialog is
constructed from typed Python arguments, and inventing a schema to express those
buys nothing while there are so few of them. Everything else follows
`capture_screenshots.py`'s rules, for the same reasons documented there — the
theme comes from `--theme` and the language is forced to English so neither is
inherited from the saved settings, capture goes through ImageMagick's
`import -frame` rather than `QWidget.grab()`, and nothing is ever written back to
`app_config.json`.

Usage:
    DISPLAY=:1 python3 tools/capture_dialog.py --all
    DISPLAY=:1 python3 tools/capture_dialog.py log-summary --out /tmp/shots
    python3 tools/capture_dialog.py --list

A real X display is required and DISPLAY must point at it; `import` reads the
screen, so the window is moved to (0, 0) and raised, and anything overlapping it
would be captured instead.

Some shots need a case, or an OpenFOAM installation, that a plain checkout does
not have. See DEVELOPER.md's "Screenshot capture" for how to produce them;
`--case-dir` and `--installation` override the defaults.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Same reason as main.py: must be set before QApplication exists.
os.environ.setdefault(
    "QTWEBENGINE_CHROMIUM_FLAGS",
    "--disable-gpu --disable-vulkan --log-level=2",
)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from capture_screenshots import (  # noqa: E402
    THEMES,
    _process_events,
    _wait_for_active,
    capture_window,
)

from ui.theme import ThemeMode  # noqa: E402

DEFAULT_OUT = ROOT / "docs" / "images"
# Deliberately not a path under $HOME: the log's own "Case:" line is reproduced
# in the summary, so a case run from a home directory would print the capturing
# user's name into the gallery. See DEVELOPER.md's "Screenshot capture".
DEFAULT_CASE = Path("/tmp/OpenFOAM/run/pitzDaily")
# Pinned rather than left to whichever installation discovery happens to put
# first, so the shot does not change version between two machines.
# /lib is a symlink to usr/lib on Debian-family systems, and the shorter form
# is what the case-browser shot prints into its path bar.
DEFAULT_INSTALLATION = Path("/lib/openfoam/openfoam2606")

# What the Find Examples shot searches for and settles on. Both are pinned here
# because the caption quotes them.
_EXAMPLE_QUERY = "topoSetDict"
_EXAMPLE_SELECTION = ("multiphase", "interFoam", "RAS", "floatingObject",
                      "system", "topoSetDict")

# The case browser prints the directory it is showing into its path bar *and*
# renders the sibling directories of every level above it, so the shot needs a
# location whose whole ancestry is free of the capturing user's name -- see
# DEVELOPER.md. An installation's tutorials tree is ideal: outside $HOME,
# identical on any machine with the same OpenFOAM, and this particular level
# holds fifteen cases beside two plain folders, so the ◆ marker and the
# not-a-case rows are both visible in one picture.
_CASE_BROWSER_SUBPATH = Path("tutorials/incompressible/simpleFoam")
# The row the action buttons are enabled for. Pinned because the caption says
# which case is selected.
_CASE_BROWSER_SELECTION = "motorBike"
_CASE_BROWSER_RECIPE = (
    "missing {what}\n"
    f"The case browser shot reads {_CASE_BROWSER_SUBPATH} of an OpenFOAM "
    "installation. Pass --installation to point at one this machine has."
)

# The bundled damBreak has a 0.orig/, which is what makes the run dialog offer
# its "restore 0/ first" prefix — the thing this shot is for.
_RUN_TOOL_CASE = ROOT / "tutorials" / "damBreak"
# Copied from ui/mixins/_tools_ops.py's _on_run_setfields_clicked rather than
# imported: they are inline literals there, and reaching into a mixin to build
# a dialog would mean standing up a MainWindow. tests/tools/test_capture_dialog.py
# asserts these still match that file, so the shot cannot quietly go fictional.
_SETFIELDS_WARNING = (
    "setFields modifies the field files in 0/ in place, so re-running "
    "it on already-set fields compounds the values."
)
_SETFIELDS_PREFIX = (
    "Restore 0/ from 0.orig/ first (start from clean initial fields)",
    "rm -rf 0 && cp -r 0.orig 0 && ",
    True,
)


# The Plot Results shots read the two pitzDaily runs tools/stage_plot_cases.sh
# makes. Under /tmp rather than $HOME because the data-file window prints the
# file's full path.
_PLOT_CASES = Path("/tmp/OpenFOAM/run/plot")
_PLOT_CASE_NAMES = ("pitzDaily-kEpsilon", "pitzDaily-kOmegaSST")
_PLOT_LINE = "postProcessing/lineSample/x0.1_k_p_U.xy"
_PLOT_PROBE_FILE = "postProcessing/probes/0/U"
_PLOT_RECIPE = (
    "missing {what}\n"
    "The Plot Results shots read two staged pitzDaily runs: "
    "run tools/stage_plot_cases.sh first."
)


# The Lesson Recording shots work in a fresh copy of the bundled damBreak, made
# outside $HOME: the Start dialog prints the folder it will write as $CASES, and
# Review Steps masks the path but the shot should not depend on that.
_LESSON_DIR = Path("/tmp/fode-shots/lesson")
_LESSON_SOURCE = ROOT / "tutorials" / "damBreak"


@dataclass(frozen=True)
class ShotContext:
    """What a shot may need from the capture machine."""

    case_dir: Path
    installation: Path
    # Where tools/stage_plot_cases.sh put the two runs Plot Results compares.
    plot_cases: Path = _PLOT_CASES


@dataclass(frozen=True)
class DialogShot:
    """One gallery dialog image: how to build it, how big, and where it goes.

    ``requires`` checks the machine has what the shot reads, and raises
    ``SystemExit`` naming what is missing. It is separate from ``build`` so the
    answer to "can this shot run here?" does not need a ``QApplication`` — which
    is what lets the tests exercise it.

    ``prepare`` runs after ``show()``, for a dialog whose content is not ready
    at construction — one that searches in a background thread, say. It is
    handed the dialog and a ``pump(ms)`` that runs the event loop, since
    waiting is the whole reason it exists.
    """

    name: str
    output: str
    size: tuple[int, int] | None  # None keeps the dialog's own default
    requires: Callable[[ShotContext], None]
    build: Callable[[ShotContext], Any]
    prepare: Callable[[Any, Callable[[int], None]], None] | None = None
    note: str = ""


def _requires_log_summary(ctx: ShotContext) -> None:
    log = ctx.case_dir / "log.simpleFoam"
    if not log.is_file():
        raise SystemExit(
            f"missing {log}\n"
            "See DEVELOPER.md's \"Screenshot capture\" for how to produce this case."
        )


def _build_log_summary(ctx: ShotContext):
    from ui.dialogs.log_summary_dialog import LogSummaryDialog

    log = ctx.case_dir / "log.simpleFoam"
    return LogSummaryDialog(str(ctx.case_dir), initial_file=str(log))


def _requires_find_examples(ctx: ShotContext) -> None:
    if not ctx.installation.is_dir():
        raise SystemExit(
            f"missing OpenFOAM installation {ctx.installation}\n"
            "Pass --installation to point at one this machine has."
        )


def _build_find_examples(ctx: ShotContext):
    from ui.dialogs.find_examples_dialog import FindExamplesDialog

    dialog = FindExamplesDialog()
    # The dialog offers whatever discovery found; pick the pinned one rather
    # than whichever sorted first here.
    combo = dialog._install_combo
    for index in range(combo.count()):
        data = combo.itemData(index)
        if data is not None and Path(data.root) == ctx.installation:
            combo.setCurrentIndex(index)
            break
    else:
        raise SystemExit(
            f"{ctx.installation} is not among the installations the dialog found"
        )
    dialog._query_edit.setText(_EXAMPLE_QUERY)
    return dialog


def _prepare_find_examples(dialog, pump: Callable[[int], None]) -> None:
    """Run the search, wait for it, and settle on one result.

    Reaches past the dialog's private widgets, which is the trade for not
    adding capture-only accessors to a production dialog. Names drifting is
    the risk, and tests/tools/test_capture_dialog.py pins them so a rename
    fails in the suite rather than here.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QAbstractItemView

    results = dialog._results
    dialog._on_search()
    # The search runs in a QThread; the tree filling is the public sign it is
    # done. A cap rather than a wait forever: a capture must not hang.
    for _ in range(60):
        pump(250)
        if results.topLevelItemCount():
            break
    else:
        raise SystemExit(f"search for {_EXAMPLE_QUERY!r} returned nothing in time")

    wanted = os.path.join(*_EXAMPLE_SELECTION)
    stack = [results.topLevelItem(i) for i in range(results.topLevelItemCount())]
    while stack:
        item = stack.pop()
        hit = item.data(0, Qt.ItemDataRole.UserRole)
        if hit is not None and str(hit.file).endswith(wanted):
            results.setCurrentItem(item)
            # Centred, not merely made visible: the default hint scrolls just
            # far enough, which leaves the selected row on the bottom edge
            # with its neighbour clipped under it.
            results.scrollToItem(item, QAbstractItemView.ScrollHint.PositionAtCenter)
            pump(400)
            return
        stack.extend(item.child(i) for i in range(item.childCount()))
    raise SystemExit(f"no result matching {wanted} to select")


def _requires_run_tool(ctx: ShotContext) -> None:
    # Pinned to the bundled case rather than ctx.case_dir: the shot is about the
    # restore-0/ prefix, which only appears when the case has a 0.orig/.
    if not (_RUN_TOOL_CASE / "0.orig").is_dir():
        raise SystemExit(
            f"missing {_RUN_TOOL_CASE / '0.orig'}\n"
            "The run dialog only offers its restore prefix when 0.orig/ exists."
        )


def _build_run_tool(ctx: ShotContext):
    from services.tool_options import TOOL_SPECS
    from ui.dialogs.run_tool_dialog import RunToolDialog

    return RunToolDialog(
        TOOL_SPECS["setFields"],
        str(_RUN_TOOL_CASE),
        warning_text=_SETFIELDS_WARNING,
        prefix_option=_SETFIELDS_PREFIX,
    )


_FUNCTION_OBJECT_CASE = ROOT / "tutorials" / "damBreak"
_POST_PROCESS_CASE = ROOT / "tutorials" / "pitzDaily"


def _template_root(ctx: ShotContext) -> Path:
    return ctx.installation / "etc" / "caseDicts" / "postProcessing"


def _requires_function_object(ctx: ShotContext) -> None:
    if not (_template_root(ctx) / "probes" / "probes").is_file():
        raise SystemExit(
            f"missing {_template_root(ctx) / 'probes' / 'probes'}\n"
            "Add Function Object lists an installation's own templates."
        )


def _build_function_object(ctx: ShotContext):
    """Add Function Object on the bundled damBreak, a probe set chosen.

    Its location is FoDE's own suggestion -- the centre of the blockMesh --
    which is the point of the shot: a template's example is (0 0 0).
    """
    from services.domain_bounds import domain_bounds
    from services.function_templates import (
        case_field_names,
        case_patch_names,
        list_templates,
        suggest_values,
    )
    from ui.dialogs.function_object_dialog import FunctionObjectDialog, _NamesInput

    case = str(_FUNCTION_OBJECT_CASE)
    bounds = domain_bounds(case)
    dialog = FunctionObjectDialog(
        list_templates(str(_template_root(ctx))),
        str(ctx.installation),
        case_field_names(case),
        case_patch_names(case),
        {"controlDict", "sampling"},
        suggest=(lambda parsed: suggest_values(parsed, bounds)) if bounds else None,
    )
    dialog.select_template("probes", "probes")
    fields = dialog._inputs["fields"]
    assert isinstance(fields, _NamesInput)
    fields.edit.setText("alpha.water p_rgh")
    return dialog


def _requires_post_process(ctx: ShotContext) -> None:
    if not (_POST_PROCESS_CASE / "system" / "controlDict").is_file():
        raise SystemExit(f"missing {_POST_PROCESS_CASE / 'system' / 'controlDict'}")


def _build_post_process(ctx: ShotContext):
    """Run postProcess on the bundled pitzDaily, yPlus chosen.

    yPlus needs the solver's turbulence model, so the box goes through
    simpleFoam by itself -- what the shot is there to show.
    """
    from services.post_process import COMMON_FUNCTIONS, post_process_tool
    from ui.dialogs.run_post_process_dialog import RunPostProcessDialog

    return RunPostProcessDialog(
        str(_POST_PROCESS_CASE),
        post_process_tool(str(ctx.installation)),
        ["streamlines"],
        COMMON_FUNCTIONS,
        "simpleFoam",
        None,
        preset="yPlus",
    )


# Copied from ui/mixins/_tools_ops.py's _solver_dialog_notes, for the same
# reason as _SETFIELDS_WARNING; tests/tools/test_capture_dialog.py pins it.
_SOLVER_NOTE = "From system/controlDict: application {app}."
_SOLVER_CASE = ROOT / "tutorials" / "damBreak"


def _requires_run_solver(ctx: ShotContext) -> None:
    if not (_SOLVER_CASE / "system" / "decomposeParDict").is_file():
        raise SystemExit(f"missing {_SOLVER_CASE / 'system' / 'decomposeParDict'}")


def _build_run_solver(ctx: ShotContext):
    """Run Solver on the bundled damBreak: interFoam, 4 subdomains offered.

    background_available is forced on, as on any Linux with setsid, so the
    shot shows the option whatever machine takes it. No pre-flight warnings:
    the dialog as it looks once the case has a mesh.
    """
    from services.solver_run import COMMON_SOLVERS, read_subdomain_count
    from ui.dialogs.run_solver_dialog import ExecutableChoice, RunSolverDialog

    return RunSolverDialog(
        str(_SOLVER_CASE),
        ExecutableChoice(
            "Solver:", "interFoam", COMMON_SOLVERS, _SOLVER_NOTE.format(app="interFoam")
        ),
        parallel_np=read_subdomain_count(
            (_SOLVER_CASE / "system" / "decomposeParDict").read_text("utf-8")
        ),
        background_available=True,
    )


def _prepare_run_solver(dialog, pump: Callable[[int], None]) -> None:
    """Tick "Run in parallel", so the preview shows the mpirun command.

    Not the background box: ticked, the preview becomes the detaching
    wrapper script, which reads as noise in a picture. Unticked, the option
    is still there to be seen.
    """
    assert dialog._parallel_chk is not None
    dialog._parallel_chk.setChecked(True)
    pump(200)


def _requires_plot_cases(ctx: ShotContext) -> None:
    for name in _PLOT_CASE_NAMES:
        case = ctx.plot_cases / name
        if not (case / "log.simpleFoam").is_file() or not (case / "postProcessing").is_dir():
            raise SystemExit(_PLOT_RECIPE.format(what=case))


def _build_plot_results(ctx: ShotContext):
    """Two turbulence models' velocity profiles at x = 0.1 m, compared.

    Built through the dialog's own entry points -- add a case, tick a column
    in every case -- so the tree shows what a user who did that would see.
    """
    from ui.dialogs.plot_results_dialog import PlotResultsDialog

    first, second = (str(ctx.plot_cases / n) for n in _PLOT_CASE_NAMES)
    dialog = PlotResultsDialog(first)
    dialog.set_case_dir(second)
    dialog.tick_in_all_cases(_PLOT_LINE, "U_x", True)
    dialog.title_edit.setText("Velocity profile at x = 0.1 m")
    dialog.x_fields.label.setText("y [m]")
    dialog.y_fields.label.setText("U_x [m/s]")
    dialog.legend_combo.setCurrentIndex(dialog.legend_combo.findData("upper left"))
    # The first case's data set selected: the row a user would be looking at.
    item = dialog._source_item(first, _PLOT_LINE)
    if item is None:
        raise SystemExit(f"no {_PLOT_LINE} in {first}: re-run tools/stage_plot_cases.sh")
    dialog.tree.setCurrentItem(item)
    dialog.replot()
    return dialog


def _prepare_plot_results(dialog, pump: Callable[[int], None]) -> None:
    """Select the sampled line's data set and clear the toolbar's pointer readout.

    The capture reads a live screen, and when the desktop's pointer happens
    to rest over the plot, matplotlib's toolbar prints its coordinates --
    "(x, y) = (-0.02293, 1.91)" -- into the gallery image.
    """
    pump(200)
    # Selected again here, not only at build: the window's first focus lands
    # on the tree and makes its top row current.
    first = str(dialog.cases[0])
    item = dialog._source_item(first, _PLOT_LINE)
    if item is not None:
        dialog.tree.setCurrentItem(item)
    dialog.toolbar.set_message("")
    pump(100)


def _build_data_file_viewer(ctx: ShotContext):
    from ui.dialogs.data_file_viewer import DataFileViewer

    return DataFileViewer(str(ctx.plot_cases / _PLOT_CASE_NAMES[0] / _PLOT_PROBE_FILE))


def _requires_lesson(ctx: ShotContext) -> None:
    if not (_LESSON_SOURCE / "system" / "controlDict").is_file():
        raise SystemExit(f"missing {_LESSON_SOURCE}: the bundled tutorials are not checked out")


def _lesson_case() -> Path:
    """A fresh copy of the bundled damBreak (a recording left by a previous run is gone)."""
    import shutil

    case = _LESSON_DIR / "damBreak"
    if case.exists():
        shutil.rmtree(case)
    shutil.copytree(_LESSON_SOURCE, case)
    return case


def _build_lesson_start(ctx: ShotContext):
    from ui.dialogs.lesson_start_dialog import LessonStartDialog

    case = _lesson_case()
    return LessonStartDialog(str(case), "CASES", str(case.parent))


def _tree_picture(path: Path, text: str, key: str, out: str) -> None:
    """The tree's picture of *text* with *key* selected, as a save would take it."""
    from PySide6.QtWidgets import QTreeView

    from foam.parser import OpenFoamParser
    from model.tree_model import FoamTreeModel
    from ui.window_state import index_for_key_path

    model = FoamTreeModel(OpenFoamParser(text).parse())
    view = QTreeView()
    view.setModel(model)
    view.resize(560, 420)
    view.setColumnWidth(0, 180)
    view.setColumnWidth(1, 90)
    index = index_for_key_path(model, [key])
    view.setCurrentIndex(index)
    view.show()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    view.viewport().grab().save(out, "PNG")
    view.close()


def _build_lesson_review(ctx: ShotContext):
    """A short recording on damBreak, tidied: a slip merged away, a heading and a comment.

    Recorded through the recorder's own API -- the same events the menus
    produce -- so the window shows what a teacher who did that would see.
    """
    from services.lesson import (
        LessonEdits,
        LessonRecorder,
        build_steps,
        lesson_masker,
        load_edits,
        save_edits,
    )
    from ui.dialogs.lesson_review_dialog import LessonReviewDialog
    from ui.lesson_text import LessonText

    case = _lesson_case()
    clock = iter(range(1_000_000, 2_000_000, 10))
    rec = LessonRecorder.start(
        str(case), "CASES", str(case.parent), resume=False, now=lambda: float(next(clock))
    )
    control = case / "system" / "controlDict"
    ids: list[str] = []

    def save(old: str, new: str, key: str | None = None) -> None:
        control.write_text(new)
        sid = rec.record_save(str(control), old, new) or ""
        ids.append(sid)
        if key is not None:
            out = rec.new_shot_path(sid, "tree")
            _tree_picture(control, new, key, out)
            rec.attach_shot(sid, "tree", out)

    text = control.read_text()
    shorter = text.replace("endTime         1;", "endTime         0.5;")
    slip = shorter.replace("deltaT          0.001;", "deltaT          0.1;")
    fixed = shorter.replace("deltaT          0.001;", "deltaT          0.0005;")
    save(text, shorter, "endTime")
    save(shorter, slip)
    save(slip, fixed, "deltaT")
    (case / "log.blockMesh").write_text("Create time\n\nEnd\n")
    rec.record_command("blockMesh 2>&1 | tee log.blockMesh", menu="run_tool:blockMesh")
    rec.record_note("The water column sits in the left corner of the tank.")
    rec.stop()

    edits = LessonEdits(merges={ids[1]: [ids[2]]})
    edits.edit(ids[0]).title = "Run for half a second"
    edits.edit(ids[0]).comment = "Half a second is enough to see the column collapse."
    save_edits(str(case), edits)
    masker = lesson_masker(str(case))
    assert masker is not None
    return LessonReviewDialog(
        str(case), build_steps(str(case)), load_edits(str(case)), LessonText(), masker
    )


def _prepare_lesson_review(dialog, pump: Callable[[int], None]) -> None:
    """The first step selected: the teacher's heading and comment, and its picture."""
    pump(200)
    dialog.list.setCurrentRow(0)
    pump(300)


def _case_browser_dir(ctx: ShotContext) -> Path:
    """The directory the browser shows: a tutorials level of the installation.

    Derived from ``ctx`` rather than pinned so ``--installation`` moves this
    shot with the find-examples one, and so ``requires`` can answer "not on
    this machine" for a context that has nothing -- which the tests check.
    """
    return ctx.installation / _CASE_BROWSER_SUBPATH


def _requires_case_browser(ctx: ShotContext) -> None:
    from services.case_loader import is_openfoam_case

    browse_dir = _case_browser_dir(ctx)
    if not browse_dir.is_dir():
        raise SystemExit(_CASE_BROWSER_RECIPE.format(what=browse_dir))
    cases = [d for d in browse_dir.iterdir() if d.is_dir() and is_openfoam_case(str(d))]
    if len(cases) < 2:
        raise SystemExit(
            _CASE_BROWSER_RECIPE.format(what=f"at least two cases under {browse_dir}")
        )
    if not (browse_dir / _CASE_BROWSER_SELECTION).is_dir():
        raise SystemExit(
            _CASE_BROWSER_RECIPE.format(what=browse_dir / _CASE_BROWSER_SELECTION)
        )


def _build_case_browser(ctx: ShotContext):
    from ui.case_navigation import CaseNavigator
    from ui.dialogs.case_browser_dialog import CaseBrowserDialog

    browse_dir = _case_browser_dir(ctx)
    navigator = CaseNavigator()
    navigator.go_to(browse_dir)
    dialog = CaseBrowserDialog(navigator)
    # Keep the navigator alive for as long as the dialog: it is parentless
    # here, where the app would own it through MainWindow.
    dialog._shot_navigator = navigator  # type: ignore[attr-defined]
    # Select a case so the case-only buttons draw enabled rather than all
    # greyed, which is the more informative half of the action row.
    index = navigator.model.index_for_path(browse_dir / _CASE_BROWSER_SELECTION)
    dialog._list.setCurrentIndex(index)
    dialog._update_actions()
    return dialog


DIALOG_SHOTS: dict[str, DialogShot] = {
    "log-summary": DialogShot(
        name="log-summary",
        output="log-summary-dialog.png",
        # Tall enough for the whole summary; the dialog's own default cuts the
        # last two lines off, and a scrolled-away verdict is the one line of a
        # run report a reader most wants to see.
        size=(660, 515),
        requires=_requires_log_summary,
        build=_build_log_summary,
        note="View Log Summary over a pitzDaily simpleFoam run.",
    ),
    "run-tool": DialogShot(
        name="run-tool",
        output="run-tool-dialog.png",
        # Wider than the dialog's own minimum, which wraps the composed command
        # onto a second line mid-pipeline and elides the -dict placeholder.
        size=(700, 295),
        requires=_requires_run_tool,
        build=_build_run_tool,
        note="Run setFields options dialog, with its pre-flight and command preview.",
    ),
    "add-function-object": DialogShot(
        name="add-function-object",
        output="add-function-object-dialog.png",
        size=(980, 640),
        requires=_requires_function_object,
        build=_build_function_object,
        note="Add Function Object on damBreak: a probe set placed at the mesh centre.",
    ),
    "run-post-process": DialogShot(
        name="run-post-process",
        output="run-post-process-dialog.png",
        # Wide enough that the composed command stays on one line at a desktop
        # font size; at 700 it wrapped after "tee".
        size=(760, 440),
        requires=_requires_post_process,
        build=_build_post_process,
        note="Run postProcess on pitzDaily: yPlus, run through simpleFoam by itself.",
    ),
    "run-solver": DialogShot(
        name="run-solver",
        output="run-solver-dialog.png",
        size=(700, 330),
        requires=_requires_run_solver,
        build=_build_run_solver,
        prepare=_prepare_run_solver,
        note="Run Solver on damBreak: interFoam on 4 processors, the background option offered.",
    ),
    "case-browser": DialogShot(
        name="case-browser",
        output="case-browser-dialog.png",
        # Wide enough that the folder tree and the listing both read, and the
        # action row fits on one line rather than eliding its last buttons.
        size=(940, 520),
        requires=_requires_case_browser,
        build=_build_case_browser,
        note=(
            "Case Browser over a directory of cases, with "
            f"{_CASE_BROWSER_SELECTION} selected."
        ),
    ),
    "plot-results": DialogShot(
        name="plot-results",
        output="plot-results-dialog.png",
        size=(1200, 760),
        requires=_requires_plot_cases,
        build=_build_plot_results,
        prepare=_prepare_plot_results,
        note="Plot Results comparing two pitzDaily runs' velocity profiles (kEpsilon, kOmegaSST).",
    ),
    "data-file-viewer": DialogShot(
        name="data-file-viewer",
        output="data-file-viewer.png",
        size=(760, 420),
        requires=_requires_plot_cases,
        build=_build_data_file_viewer,
        note="A probes file opened read-only from Plot Results.",
    ),
    "lesson-start": DialogShot(
        name="lesson-start",
        output="lesson-start-dialog.png",
        size=None,
        requires=_requires_lesson,
        build=_build_lesson_start,
        note="Start Lesson Recording on damBreak: the folder written as $CASES in the guide.",
    ),
    "lesson-review": DialogShot(
        name="lesson-review",
        output="lesson-review-dialog.png",
        size=(1100, 700),
        requires=_requires_lesson,
        build=_build_lesson_review,
        prepare=_prepare_lesson_review,
        note="Review Steps on a damBreak recording: a slip merged away, a heading and a comment.",
    ),
    "find-examples": DialogShot(
        name="find-examples",
        output="find_foam_example.png",
        size=None,
        requires=_requires_find_examples,
        build=_build_find_examples,
        prepare=_prepare_find_examples,
        note=f"Find OpenFOAM Examples, searched for {_EXAMPLE_QUERY!r}.",
    ),
}


def capture_shot(shot: DialogShot, theme: ThemeMode, ctx: ShotContext, out_path: Path) -> None:
    """Build the dialog, let it settle, and capture it with its decorations."""
    from PySide6.QtWidgets import QApplication

    from i18n import set_language
    from ui.theme import apply_theme

    app = QApplication([sys.argv[0]])
    apply_theme(app, theme)
    # Gallery images are English; the saved language setting must not leak in.
    set_language("en")

    shot.requires(ctx)
    dialog = shot.build(ctx)
    if shot.size is not None:
        dialog.resize(*shot.size)
    dialog.show()
    # A known corner, fully on screen, for the same reason as the main-window
    # capture: `import` reads the screen, not the widget.
    dialog.move(0, 0)
    _process_events(app, 400)
    if shot.prepare is not None:
        shot.prepare(dialog, lambda ms: _process_events(app, ms))
    dialog.raise_()
    dialog.activateWindow()
    _process_events(app, 300)
    if not _wait_for_active(app, dialog):
        # An unfocused title bar is drawn in a different shade, which is the one
        # part of a capture that can differ between two runs of the same shot.
        print(f"warning: {shot.name} never became the active window; "
              "its title bar may not match the rest of the gallery", file=sys.stderr)

    capture_window(int(dialog.winId()), out_path)
    print(f"→ {shot.name} [{theme}] → {out_path}")


def _run_workers(names: list[str], args) -> int:
    """Re-execute this script once per shot; returns non-zero if any failed."""
    failures = 0
    for name in names:
        command = [
            sys.executable, str(Path(__file__).resolve()), name,
            "--theme", args.theme,
            "--case-dir", str(args.case_dir),
            "--installation", str(args.installation),
            "--plot-cases", str(args.plot_cases),
            "--out", str(args.out),
            "--_worker",
        ]
        result = subprocess.run(command)
        if result.returncode != 0:
            failures += 1
            print(f"✗ {name} failed (exit {result.returncode})", file=sys.stderr)
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("shots", nargs="*", metavar="SHOT",
                        help="shot names to capture (default: none; use --all)")
    parser.add_argument("--all", action="store_true", help="capture every shot")
    parser.add_argument("--list", action="store_true", help="list the shots and exit")
    parser.add_argument("--theme", choices=THEMES, default="light",
                        help="theme to capture in (default: light, as the gallery uses)")
    parser.add_argument("--case-dir", type=Path, default=DEFAULT_CASE, metavar="DIR",
                        help=f"case the shots read from (default: {DEFAULT_CASE})")
    parser.add_argument("--installation", type=Path, default=DEFAULT_INSTALLATION,
                        metavar="DIR",
                        help="OpenFOAM installation the shots search "
                             f"(default: {DEFAULT_INSTALLATION})")
    parser.add_argument("--plot-cases", type=Path, default=_PLOT_CASES, metavar="DIR",
                        help="the two runs the Plot Results shots compare, as "
                             f"tools/stage_plot_cases.sh makes them (default: {_PLOT_CASES})")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, metavar="DIR",
                        help=f"where the images go (default: {DEFAULT_OUT})")
    parser.add_argument("--_worker", action="store_true",
                        help=argparse.SUPPRESS)  # internal: capture one shot in-process
    args = parser.parse_args(argv)

    if args.list:
        for shot in DIALOG_SHOTS.values():
            print(f"{shot.name}\n    {shot.output}\n    {shot.note}")
        return 0

    names = list(DIALOG_SHOTS) if args.all else args.shots
    if not names:
        parser.error("name a shot, or pass --all (--list shows what there is)")
    unknown = [n for n in names if n not in DIALOG_SHOTS]
    if unknown:
        parser.error(f"unknown shot(s): {', '.join(unknown)}")

    ctx = ShotContext(case_dir=args.case_dir, installation=args.installation,
                      plot_cases=args.plot_cases)
    if not args._worker:
        # One process per shot, for the reason capture_screenshots.py gives:
        # no shot should inherit stray state from the one before it. Here there
        # is a harder reason too — a QApplication is a singleton, so a second
        # shot in this process cannot have one.
        return _run_workers(names, args)
    for name in names:
        shot = DIALOG_SHOTS[name]
        capture_shot(shot, args.theme, ctx, args.out / shot.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
