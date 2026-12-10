# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Mixin: Tools > Add Function Object… (see ui/dialogs/function_object_dialog.py)."""
from __future__ import annotations

import os
import re
from functools import partial
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QDialog, QMessageBox, QWidget

from foam.nodes import FoamNode
from foam.parser import OpenFoamParser
from foam.sampling_extractor import extract_sampling_data
from foam.utils import read_foam_file, write_foam_file
from i18n import tr
from services.case_loader import detect_time_dirs
from services.case_paths import creatable, editable
from services.domain_bounds import domain_bounds
from services.function_templates import (
    add_include_func,
    case_field_names,
    case_patch_names,
    function_names,
    legacy_plane_keywords,
    list_templates,
    suggest_values,
    template_root,
)
from services.include_scan import foam_etc_dirs
from services.post_process import (
    ALL_FUNCTIONS,
    COMMON_FUNCTIONS,
    is_openfoam_solver,
    post_process_command,
    post_process_tool,
)
from services.solver_run import decomposition_status, read_solver_info
from services.tool_options import POST_PROCESS_SPEC
from ui import viewer_dicts
from ui.dialogs.function_object_dialog import FunctionObjectDialog, existing_names
from ui.dialogs.run_post_process_dialog import RunPostProcessDialog
from ui.layout_constants import STATUS_NORMAL

# The 3-D view's key for the dialog's live preview: not a path, so it can
# never be mistaken for, or overwrite, a file's own shapes.
_PREVIEW_KEY = "<function object preview>"


if TYPE_CHECKING:
    from ui.mixins._protocol import MainWindowProtocol as _Base
else:
    _Base = object


def _include_func_names(control_text: str) -> list[str]:
    """controlDict's ``#includeFunc`` names, in order, each once."""
    names = re.findall(r"^\s*#includeFunc\s+([A-Za-z][A-Za-z0-9_]*)", control_text, re.MULTILINE)
    return list(dict.fromkeys(names))


def _installation() -> str | None:
    root = template_root(str(d) for d in foam_etc_dirs())
    return os.path.dirname(os.path.dirname(os.path.dirname(root))) if root else None


class _FunctionObjectOpsMixin(_Base):
    def _on_run_post_process_clicked(self, preset: str = ALL_FUNCTIONS) -> None:
        """Tools > Run postProcess…, or a function file's right-click (*preset*)."""
        case_dir = self.state.current_case_dir
        if not case_dir or self.terminal_panel is None:
            return
        if self._refuse_while_running(tr("running postProcess")):
            return
        tool = post_process_tool(_installation())
        control_text = self._current_text(os.path.join(case_dir, "system", "controlDict")) or ""
        info = read_solver_info(control_text)

        warnings = []
        decomposed = decomposition_status(case_dir)
        results_at_root = bool(detect_time_dirs(case_dir))
        if not results_at_root and not (decomposed and decomposed.unreconstructed):
            warnings.append(
                tr(
                    "This case has no results yet: postProcess works on time "
                    "directories a run has written. Function objects in "
                    "controlDict run with the solver anyway."
                )
            )
        if self._dirty_paths():
            warnings.append(
                tr(
                    "Some files have unsaved edits. postProcess reads them from "
                    "disk — save first for a changed function object to count."
                )
            )
        parallel_np = None
        parallel_default = False
        if decomposed is not None and not decomposed.collated:
            parallel_np = decomposed.count
            # The latest results live only in processor*: process them there.
            parallel_default = bool(decomposed.unreconstructed)

        dlg = RunPostProcessDialog(
            case_dir,
            tool,
            _include_func_names(control_text),
            COMMON_FUNCTIONS,
            # Only a solver FoDE can vouch for is offered as the way to run it:
            # controlDict's word for it comes from whoever wrote the case.
            info.application if is_openfoam_solver(info.application, _installation()) else None,
            info.module if is_openfoam_solver(info.module, _installation()) else None,
            self.state.run_tool_options.get(POST_PROCESS_SPEC.name),
            "\n".join(warnings),
            self,
            preset=preset,
            parallel_np=parallel_np,
            parallel_default=parallel_default,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        # Options only, like Run Solver: the function is chosen afresh each time.
        self.state.run_tool_options[POST_PROCESS_SPEC.name] = dlg.get_values()
        self._run_in_terminal(dlg.get_command(), menu="post_process")

    def _function_file_paths(self) -> set[str]:
        """``system/<name>`` files controlDict runs with ``#includeFunc <name>``."""
        case_dir = self.state.current_case_dir
        if not case_dir:
            return set()
        text = self._current_text(os.path.join(case_dir, "system", "controlDict")) or ""
        paths = {os.path.join(case_dir, "system", n) for n in _include_func_names(text)}
        return {p for p in paths if os.path.isfile(p)}

    def _on_run_post_process_for_file(self, path: str) -> None:
        """A function file's right-click: Run postProcess with it pre-filled."""
        self._on_run_post_process_clicked(os.path.basename(path))

    def _on_add_function_object_clicked(self) -> None:
        """Open Add Function Object, non-modal, or bring the open one forward.

        Non-modal so the window can be moved off the 3-D view it previews
        in (a window manager may pin a modal dialog to its parent) and the
        view turned while filling the form. The price is that the case can
        change beneath it: :meth:`_function_object_can_add` re-checks when
        Add is pressed, and a case switch closes the dialog.
        """
        if self._function_object_dialog is not None:
            self._function_object_dialog.raise_()
            self._function_object_dialog.activateWindow()
            return
        case_dir = self.state.current_case_dir
        if not case_dir:
            return
        root = template_root(str(d) for d in foam_etc_dirs())
        if root is None:
            QMessageBox.warning(
                self,
                tr("No OpenFOAM installation found"),
                tr(
                    "The function-object templates come from an OpenFOAM "
                    "installation, and none was found. Source OpenFOAM's "
                    "bashrc before starting FoDE, or choose an installation "
                    "in Tools > Find OpenFOAM Examples…."
                ),
            )
            return
        control_dict = os.path.join(case_dir, "system", "controlDict")
        if self._control_dict_unsaved(self, control_dict):
            return
        try:
            control_text = read_foam_file(control_dict)
        except OSError:
            QMessageBox.warning(
                self,
                tr("Add Function Object"),
                tr("This case has no system/controlDict to add a function object to."),
            )
            return

        times = detect_time_dirs(case_dir)
        installation = os.path.dirname(os.path.dirname(os.path.dirname(root)))
        # The domain, for starting places inside it: blockMeshDict as FoDE has
        # it, unsaved edits included, as the 3-D view reads it.
        bounds = domain_bounds(
            case_dir, foam_etc_dirs(),
            lambda p: self._current_text(str(p), fallback=False),
        )
        dlg = FunctionObjectDialog(
            list_templates(root),
            installation,
            case_field_names(case_dir, times[-1] if times else None),
            case_patch_names(case_dir),
            existing_names(case_dir, function_names(control_text)),
            self,
            post_process=(
                post_process_command(installation, case_dir)
                if self.terminal_panel is not None else ""
            ),
            legacy_plane_keys=legacy_plane_keywords(installation),
            suggest=partial(suggest_values, bounds=bounds) if bounds else None,
            background=bool(bounds and bounds.background),
        )
        self._preview_shown = False
        if self.block_mesh_panel is not None:
            dlg.preview_changed.connect(self._preview_function_object)
        dlg.set_accept_guard(partial(self._function_object_can_add, dlg, case_dir))
        dlg.finished.connect(
            partial(self._on_function_object_finished, dlg, case_dir, installation)
        )
        self._function_object_dialog = dlg
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _control_dict_unsaved(self, parent: QWidget, control_dict: str) -> bool:
        """Say that controlDict has unsaved edits; True when it has."""
        if not self._is_dirty(control_dict):
            return False
        QMessageBox.warning(
            parent,
            tr("Add Function Object"),
            tr(
                "system/controlDict has unsaved edits. Save or reload it "
                "first: adding a function object writes to it."
            ),
        )
        return True

    def _function_object_can_add(self, dlg: FunctionObjectDialog, case_dir: str) -> bool:
        """Add was pressed: is what the dialog was opened on still true?

        Asked before the dialog closes, so a refusal keeps the filled-in
        form: controlDict edited since, or the name taken since.
        """
        if self.state.current_case_dir != case_dir:
            return False
        if self._control_dict_unsaved(dlg, os.path.join(case_dir, "system", "controlDict")):
            return False
        name = dlg.result_name()
        if os.path.lexists(os.path.join(case_dir, "system", name)):
            QMessageBox.warning(
                dlg,
                tr("Add Function Object"),
                tr("system/{name} already exists; nothing was written.").format(name=name),
            )
            dlg.add_taken(name)  # the name field now refuses it by itself
            return False
        return True

    def _close_function_object_dialog(self) -> None:
        """The case is going: the open dialog was about it."""
        if self._function_object_dialog is not None:
            self._function_object_dialog.reject()

    def _on_function_object_finished(
        self, dlg: FunctionObjectDialog, case_dir: str, installation: str, result: int
    ) -> None:
        self._function_object_dialog = None
        self._clear_function_object_preview()
        dlg.deleteLater()
        if result != QDialog.DialogCode.Accepted or self.state.current_case_dir != case_dir:
            return
        control_dict = os.path.join(case_dir, "system", "controlDict")
        try:
            control_text = read_foam_file(control_dict)
        except OSError as e:
            self._error(tr("Add Function Object"), str(e))
            return
        name, content = dlg.result_name(), dlg.result_text()
        tool = post_process_tool(installation)
        template, changed = dlg.lesson_info()
        lesson_params = {
            "template": template, "name": name, "values": changed, "include_func": True,
        }
        if self._write_function_object(
            case_dir, control_dict, control_text, name, content, tool, lesson_params
        ):
            if dlg.run_post_process() and not self._refuse_while_running(
                tr("running postProcess")
            ):
                info = read_solver_info(control_text)
                command = post_process_command(
                    installation, case_dir, name, info.application, info.module
                )
                self._run_in_terminal(f"{command} 2>&1 | tee log.{tool}", menu="add_function_object_run")

    def _preview_function_object(self, name: str, text: str) -> None:
        """Draw the dialog's file in the 3-D view as it is being filled in."""
        if self.block_mesh_panel is None or not self.state.current_case_dir:
            return
        try:
            root = OpenFoamParser(text).parse()
        except Exception:
            return  # half-typed: keep the last good preview
        path = os.path.join(self.state.current_case_dir, "system", name or "preview")
        expanded = self._expand_includes_for_viewer(path, root).root
        self.block_mesh_panel.update_sampling(_PREVIEW_KEY, expanded, name=name or "preview")
        if not self._preview_shown and extract_sampling_data(expanded, name).shapes:
            # Bring the 3-D view forward once, the first time there is
            # something to see, without fighting the user afterwards.
            self._preview_shown = True
            if self.upper_tabs.indexOf(self.block_mesh_panel) != -1:
                self.upper_tabs.setCurrentWidget(self.block_mesh_panel)

    def _clear_function_object_preview(self) -> None:
        if self.block_mesh_panel is not None:
            self.block_mesh_panel.update_sampling(
                _PREVIEW_KEY, FoamNode(name="root", node_type="dictionary")
            )

    def _write_function_object(
        self,
        case_dir: str,
        control_dict: str,
        control_text: str,
        name: str,
        content: str,
        tool: str = "postProcess",
        lesson_params: dict | None = None,
    ) -> bool:
        """Write ``system/<name>`` and its ``#includeFunc`` line, then show both.

        True when both were written.
        """
        target = os.path.join(case_dir, "system", name)
        # *control_text* was read before the dialog opened. Read it again: a
        # change made meanwhile (another program, or FoDE putting stopAt back
        # after a background run ended) must not be written over with it.
        try:
            control_text = read_foam_file(control_dict)
        except OSError:
            pass  # gone or unreadable now: the write below reports it
        new_control = add_include_func(control_text, name)
        if new_control is None:
            QMessageBox.warning(
                self,
                tr("Add Function Object"),
                tr(
                    "controlDict's functions entry is not a dictionary FoDE "
                    "can add to. Nothing was written; add #includeFunc {name} "
                    "to it by hand after creating system/{name}."
                ).format(name=name),
            )
            return False
        if os.path.lexists(target):
            self._error(
                tr("Add Function Object"),
                tr("system/{name} already exists; nothing was written.").format(name=name),
            )
            return False
        if not creatable(target, case_dir) or not editable(control_dict, case_dir):
            self._error(
                tr("Add Function Object"),
                tr("system/ or its controlDict leads outside the case directory; "
                   "nothing was written."),
            )
            return False
        try:
            # The lesson action covers only these two writes, never the dialog
            # before them (a hand edit made meanwhile must not be hidden in it).
            with self._lesson_action(
                "add_function_object",
                lesson_params or {"template": "", "name": name, "values": {}, "include_func": True},
            ):
                write_foam_file(
                    target, content if content.endswith("\n") else content + "\n", exclusive=True
                )
                # Through the shared writer, like every other controlDict
                # write: in place (a running solver may be watching the file),
                # in the file's own encoding and line endings, and never
                # leaving a truncated controlDict behind a failed write.
                write_foam_file(control_dict, new_control)
        except OSError as e:
            self._error(tr("Add Function Object"), str(e))
            return False
        config = self.state.case_files_config
        rel = os.path.join("system", name)
        if config is not None and name not in viewer_dicts.SAMPLING_DICT_NAMES:
            try:
                data = extract_sampling_data(OpenFoamParser(content).parse(), name)
            except Exception:
                data = None
            if data is not None and (data.shapes or data.non_geometric):
                # Recognised by name only for the default names; a sampling
                # function saved as probes1 is drawn because FoDE says so.
                config.set_viewer_kind(rel, viewer_dicts.SAMPLING)
                config.save()
        self._reload_clean_file_from_disk(control_dict)
        self._reload_file_list()
        if not self.file_list_panel.has_file(target) and self.state.case_files_config is not None:
            # Not one of the names the file list shows by itself: add it.
            self.state.case_files_config.add_file(os.path.join("system", name))
            self.state.case_files_config.save()
            self._reload_file_list()
        self.load_selected_file(target)
        self.file_list_panel.select_file(target)    # the list follows what the editor shows
        self.statusBar().showMessage(
            tr(
                "Added function object {name}: system/{name}, and "
                "#includeFunc {name} in controlDict. It runs with the solver; "
                "for existing results, run {tool} -func {name}."
            ).format(name=name, tool=tool),
            STATUS_NORMAL,
        )
        return True
