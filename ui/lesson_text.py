# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""The sentences of a Lesson Recording guide.

``services/lesson`` produces data and codes only (``LessonWording`` in
``services/lesson/_render.py`` lists what it needs); the words come from here,
through ``tr()``, because ``tests/test_i18n.py`` scans ``ui/`` only. The guide
is written in the current UI language.
"""
from __future__ import annotations

import os
import re
import shlex
from typing import Any

from i18n import tr
from services import lesson as ls

_POST_PROCESS_TOOLS = ("postProcess", "foamPostProcess")
_PLOT_KINDS = ("plot_save_image", "plot_export_script", "plot_export_data", "plot_save_animation")
# A data set's own Save as CSV…: the whole set, not the lines that are ticked.
_PLOT_DATA_SET = "plot_save_data_set"


def _menu_label(menu: str | None) -> str | None:
    """The Tools-menu label of a recorded menu key, as the student's UI shows it.

    Every label is the same ``tr()`` literal the menu itself uses, so a guide
    written in Japanese names the Japanese menu entry.
    """
    if not menu:
        return None
    if menu.startswith("run_tool:"):
        label = {
            "blockMesh": tr("Run blockMesh…"),
            "snappyHexMesh": tr("Run snappyHexMesh…"),
            "topoSet": tr("Run topoSet…"),
            "setFields": tr("Run setFields…"),
            "checkMesh": tr("Run checkMesh…"),
            "decomposePar": tr("Run decomposePar…"),
            "reconstructPar": tr("Run reconstructPar…"),
        }.get(menu.split(":", 1)[1])
    else:
        label = {
            "run_solver": tr("Run Solver…"),
            "restore_0": tr("Restore 0/ from 0.orig"),
            "allrun_step": tr("Allrun Steps…"),
            "run_allrun": tr("Run Allrun Script"),
            "run_allclean": tr("Run Allclean Script"),
            "clean_case": tr("Clean Case (foamCleanTutorials)"),
            "post_process": tr("Run postProcess…"),
            "add_function_object_run": tr("Add Function Object…"),
        }.get(menu)
    return label


def _tools(label: str) -> str:
    """``Tools > <label>`` with the menu's own (translated) names."""
    return f"{tr('Tools')} > {label}"


def post_process_function(command: str) -> str | None:
    """The function a postProcess command applies, ``""`` for all of them, None if it is no postProcess.

    Recognises ``postProcess …``, ``foamPostProcess …`` and
    ``<solver> -postProcess …`` (also behind ``mpirun -np N``).
    """
    try:
        words = shlex.split(command.split("|", 1)[0])
    except ValueError:
        words = command.split()
    if not words:
        return None
    names = [w.rsplit("/", 1)[-1] for w in words]
    if not any(n in _POST_PROCESS_TOOLS for n in names) and "-postProcess" not in words:
        return None
    if "-func" in words:
        i = words.index("-func")
        if i + 1 < len(words):
            return words[i + 1]
    return ""


def command_name(step: ls.CommandStep) -> str:
    """The program a command step is about, for its heading.

    Not simply the first word: setFields with "Restore 0/ first" sends
    ``rm -rf 0 && cp -r 0.orig 0 && setFields …``, which was headed *Run rm*.
    The menu that sent it knows the tool; failing that its log is named after
    the program; failing that, the last command of a ``&&``/``;`` chain.
    """
    if step.menu and step.menu.startswith("run_tool:"):
        return step.menu.split(":", 1)[1]
    if step.log_name and step.log_name.startswith("log.") and len(step.log_name) > 4:
        return step.log_name[4:].split(".", 1)[0]
    segments = [s for s in re.split(r"&&|;", step.command.split("|", 1)[0]) if s.strip()]
    if not segments:
        return ""
    words = [w for w in segments[-1].split() if "=" not in w or w.startswith("-")]
    return words[0].rsplit("/", 1)[-1] if words else ""


def _cell(text: object) -> str:
    """One Markdown table cell: pipes escaped, line breaks flattened."""
    value = " ; ".join(line.strip() for line in str(text).splitlines() if line.strip())
    return value.replace("|", "\\|")


def _table(headers: list[str], rows: list[list[object]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    lines += ["| " + " | ".join(_cell(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def _code_list(items: list[str]) -> str:
    return ", ".join(f"`{i}`" for i in items)


def _range(lo: Any, hi: Any) -> str:
    """``0 to 1``, ``from 0``, ``up to 1`` -- or '' when neither end is set."""
    if lo is not None and hi is not None:
        return tr("{lo} to {hi}").format(lo=lo, hi=hi)
    if lo is not None:
        return tr("from {lo}").format(lo=lo)
    if hi is not None:
        return tr("up to {hi}").format(hi=hi)
    return ""


def _data_set_time(params: dict[str, Any]) -> list[str]:
    """The sample time a saved data set was taken at, when it has one."""
    time = params.get("time")
    return [tr("Sample time: {time}.").format(time=time)] if time else []


def _plot_settings(params: dict[str, Any], *, fode: bool) -> list[str]:
    """The series table and a line of the other plot settings (``params`` may lack any key).

    *fode* names the dialog's own controls (``Swap X and Y``); otherwise the
    setting is said in plain terms for a student plotting with another tool.
    """
    out: list[str] = []
    series = [s for s in (params.get("series") or []) if isinstance(s, dict)]
    if series:
        out.append(
            _table(
                [tr("Data set"), tr("Column"), tr("X"), tr("Time"), tr("Label")],
                [
                    [
                        f"`{s.get('data_set', '')}`",
                        s.get("column", ""),
                        s.get("x_column") or "–",
                        s.get("time") or "–",
                        s.get("label") or "–",
                    ]
                    for s in series
                ],
            )
        )
    bits: list[str] = []
    if params.get("title"):
        bits.append(tr("title \"{title}\"").format(title=params["title"]))
    for axis, label_key, log_key in (("x", "x_label", "x_log"), ("y", "y_label", "y_log")):
        label, log = params.get(label_key), params.get(log_key)
        if label and log:
            bits.append(tr("{axis} axis \"{label}\" (logarithmic)").format(axis=axis, label=label))
        elif label:
            bits.append(tr("{axis} axis \"{label}\"").format(axis=axis, label=label))
        elif log:
            bits.append(tr("{axis} axis logarithmic").format(axis=axis))
        span = _range(params.get(f"{axis}_min"), params.get(f"{axis}_max"))
        if span:
            bits.append(tr("{axis} range {span}").format(axis=axis, span=span))
    if params.get("swap_axes"):
        bits.append(
            tr("\"{option}\" ticked").format(option=tr("Swap X and Y"))
            if fode
            else tr("the X column on the vertical axis, the plotted column on the horizontal one")
        )
    if params.get("grid") is False:
        bits.append(tr("no grid"))
    if params.get("legend") is False:
        bits.append(tr("no legend"))
    size = params.get("size")
    if isinstance(size, list | tuple) and len(size) == 2:
        bits.append(tr("image size {w} × {h} in").format(w=size[0], h=size[1]))
    if bits:
        out.append(tr("Plot settings: {settings}.").format(settings="; ".join(bits)))
    return out


class LessonText:
    """Implements :class:`services.lesson.LessonWording`."""

    def title(self, case_name: str) -> str:
        return tr("Guide: {case}").format(case=case_name)

    def variable_line(self, variable: str) -> str:
        return tr(
            "In this guide, `${variable}` stands for the folder that holds your cases. "
            "Replace it with the folder you use, or define it in your shell with "
            "`export {variable}=<your folder>`."
        ).format(variable=variable)

    def custom_heading(self, n: int, title: str) -> str:
        return tr("Step {n}: {title}").format(n=n, title=title)

    def step_heading(self, n: int, step: ls.Step) -> str:
        if isinstance(step, ls.FileEditStep):
            return tr("Step {n}: Edit {file}").format(n=n, file=step.rel_path)
        if isinstance(step, ls.ActionStep):
            return self.action_heading(n, step.kind, step.params)
        if isinstance(step, ls.CommandStep):
            function = post_process_function(step.command)
            if function is not None or step.menu == "post_process":
                return tr("Step {n}: Post-process ({what})").format(
                    n=n, what=function or tr("all functions")
                )
            titled = {
                "restore_0": tr("Step {n}: Restore 0/ from 0.orig"),
                "run_allclean": tr("Step {n}: Clean the case (Allclean)"),
                "clean_case": tr("Step {n}: Clean the case"),
                "run_allrun": tr("Step {n}: Run Allrun"),
            }.get(step.menu or "")
            if titled:
                return titled.format(n=n)
            return tr("Step {n}: Run {command}").format(n=n, command=command_name(step))
        if isinstance(step, ls.CaseSwitchStep):
            return self.case_switch_heading(
                n, step.via, os.path.basename(step.from_dir.rstrip("/")),
                os.path.basename(step.to_dir.rstrip("/")), "fode",
            )
        if isinstance(step, ls.ViewStep):
            return self.view_heading(n, step.kind, step.params, "fode")
        return tr("Step {n}: Note").format(n=n)

    def file_edit_intro(self, file: str) -> str:
        return tr("Open `{file}` and make the following change.").format(file=file)

    def value_change(self, file: str, key_path: str, old: str | None, new: str | None) -> str:
        if old is None:
            return tr("Add `{key}` with the value `{new}`.").format(key=key_path, new=new)
        if new is None:
            return tr("Remove `{key}` (it was `{old}`).").format(key=key_path, old=old)
        return tr("Change `{key}` from `{old}` to `{new}`.").format(key=key_path, old=old, new=new)

    def block_change_intro(self, file: str, key_path: str, kind: str) -> str:
        if kind == "added":
            return tr("Add the entry `{key}`:").format(key=key_path)
        if kind == "removed":
            return tr("Remove the entry `{key}`:").format(key=key_path)
        return tr("Change the entry `{key}`:").format(key=key_path)

    def block_label(self, which: str) -> str:
        return tr("Before:") if which == "before" else tr("After:")

    def key_explanation(self, description: str, default: str) -> str:
        if default:
            return tr("> {description} (default: `{default}`)").format(
                description=description, default=default
            )
        return tr("> {description}").format(description=description)

    def file_created(self, file: str) -> str:
        return tr("Create the file `{file}` with this content:").format(file=file)

    def file_deleted(self, file: str) -> str:
        return tr("Delete the file `{file}`.").format(file=file)

    def text_diff_intro(self, file: str) -> str:
        return tr("The changes to `{file}` are shown as a diff:").format(file=file)

    def truncated_note(self) -> str:
        return tr("(Shortened: the rest is not shown.)")

    def run_command(self, command: str, log_name: str | None, menu: str | None = None) -> str:
        label = _menu_label(menu)
        if label:
            path = _tools(label)
            if log_name:
                return tr(
                    "Choose {menu} (or type the command below in the terminal, in the case "
                    "folder); the output is saved in `{log}`:"
                ).format(menu=path, log=log_name)
            return tr(
                "Choose {menu} (or type the command below in the terminal, in the case folder):"
            ).format(menu=path)
        if log_name:
            return tr("Run this command in the case folder; the output is saved in `{log}`:").format(
                log=log_name
            )
        return tr("Run this command in the case folder:")

    def command_result(self, code: str) -> str:
        if code == ls.RESULT_DONE:
            return tr("It finished without errors.")
        if code == ls.RESULT_FAILED:
            return tr("It stopped with an error.")
        if code == ls.RESULT_INCOMPLETE:
            return tr("It did not run to the end.")
        if code == ls.RESULT_RUNNING:
            return tr("It was still running when the lesson was recorded.")
        return tr("The result was not recorded.")

    def wrote_files(self, files: list[str]) -> str:
        return tr("This command created or changed: {files}.").format(
            files=", ".join(f"`{f}`" for f in files)
        )

    def outside_edit_warning(self, file: str, prev_step: int, next_step: int) -> str:
        if prev_step <= 0:
            return tr(
                "> ⚠ `{file}` was edited outside FoDE, before step {next} — no screenshot."
            ).format(file=file, next=next_step)
        return tr(
            "> ⚠ `{file}` was edited outside FoDE, between step {prev} and step {next} — no screenshot."
        ).format(file=file, prev=prev_step, next=next_step)

    def screenshot_alt(self, n: int, kind: str) -> str:
        if kind == "view":
            return tr("Step {n}: 3-D view").format(n=n)
        return tr("Step {n}: tree view").format(n=n)

    # ── FoDE operations (actions) ─────────────────────────────────────────────

    def action_heading(self, n: int, kind: str, params: dict[str, Any]) -> str:
        name = str(params.get("name") or "")
        if kind == "add_function_object":
            return tr("Step {n}: Add the function object {name}").format(n=n, name=name)
        if kind == _PLOT_DATA_SET:
            return tr("Step {n}: Save a data set as a table").format(n=n)
        if kind in _PLOT_KINDS:
            return {
                "plot_save_image": tr("Step {n}: Plot the results"),
                "plot_export_script": tr("Step {n}: Export the plot script"),
                "plot_export_data": tr("Step {n}: Export the plotted data"),
                "plot_save_animation": tr("Step {n}: Save a plot animation"),
            }[kind].format(n=n)
        if kind == "view_save_image":
            return tr("Step {n}: Save an image of the 3-D view").format(n=n)
        if kind == "create_allrun":
            return tr("Step {n}: Create the Allrun scripts").format(n=n)
        if kind == "stop_background_run":
            if params.get("restore"):
                return tr("Step {n}: Put stopAt back").format(n=n)
            return tr("Step {n}: Stop the background run").format(n=n)
        if kind == "file_op":
            return tr("Step {n}: Change files").format(n=n)
        return tr("Step {n}: {kind}").format(n=n, kind=kind)

    def action_lines(self, kind: str, params: dict[str, Any]) -> list[str]:
        files = [str(f) for f in (params.get("files") or [])]
        if kind == "add_function_object":
            name = str(params.get("name") or "")
            template = str(params.get("template") or "")
            out = [
                tr("Choose {menu}, select the template `{template}` and name it `{name}`.").format(
                    menu=_tools(tr("Add Function Object…")), template=template, name=name
                )
            ]
            values = params.get("values") or {}
            if isinstance(values, dict) and values:
                out.append(tr("Set:"))
                out.append(
                    _table(
                        [tr("Entry"), tr("Value")],
                        [[f"`{k}`", f"`{_cell(v)}`"] for k, v in values.items()],
                    )
                )
            if params.get("include_func", True):
                out.append(
                    tr(
                        "Click Add. FoDE writes `system/{name}` and adds `#includeFunc {name}` "
                        "to `system/controlDict`."
                    ).format(name=name)
                )
            return out
        if kind == _PLOT_DATA_SET:
            return [
                tr(
                    "Choose {menu}, right-click the data set {name} and choose {item}."
                ).format(
                    menu=_tools(tr("Plot Results…")),
                    name=f"`{params.get('data_set', '')}`", item=tr("Save as CSV…"),
                ),
                *_data_set_time(params),
            ]
        if kind in _PLOT_KINDS:
            button = {
                "plot_save_image": tr("Save Image…"),
                "plot_export_script": tr("Export Script"),
                "plot_export_data": tr("Export Data…"),
                "plot_save_animation": tr("Save Animation…"),
            }[kind]
            return [
                tr("Choose {menu}, tick the columns below, then click {button}.").format(
                    menu=_tools(tr("Plot Results…")), button=button
                ),
                *_plot_settings(params, fode=True),
            ]
        if kind == "view_save_image":
            out = [tr("Click {button} in the 3-D view.").format(button=tr("Save Image…"))]
            overlays = [str(o) for o in (params.get("overlays") or [])]
            if overlays:
                out.append(tr("Overlays shown: {names}.").format(names=_code_list(overlays)))
            return out
        if kind == "create_allrun":
            scripts = [str(f) for f in (params.get("scripts") or [])]
            return [
                tr("Choose {menu} and write {scripts}.").format(
                    menu=_tools(tr("Create Allrun from Logs…")), scripts=_code_list(scripts) or "Allrun"
                )
            ]
        if kind == "stop_background_run":
            if params.get("restore"):
                return [
                    tr(
                        "Once the run has stopped, FoDE puts the original `stopAt` back in "
                        "`system/controlDict`."
                    )
                ]
            return [
                tr(
                    "Choose {menu}. FoDE sets `stopAt writeNow` in `system/controlDict`, so the "
                    "solver writes the current time and stops."
                ).format(menu=_tools(tr("Stop Background Run")))
            ]
        if kind == "file_op":
            return self._file_op_lines(str(params.get("op") or ""), files)
        return [tr("FoDE operation: {kind}.").format(kind=kind)]

    @staticmethod
    def _file_op_lines(op: str, files: list[str]) -> list[str]:
        names = _code_list(files)
        if op == "create":
            return [
                tr("Create the file {names} from the file list's right-click menu.")
                .format(names=names)
            ]
        if op == "backup":
            return [tr("Back up a file: FoDE writes the copy {names}.").format(names=names)]
        if op == "delete":
            return [
                tr("Delete {names}: right-click it in the file list and choose {label}.").format(
                    names=names, label=tr("Delete file...")
                )
            ]
        if op == "duplicate":
            return [
                tr("Duplicate a file as {names}: right-click it in the file list and choose {label}.")
                .format(names=names, label=tr("Duplicate..."))
            ]
        if op == "copy_into_case":
            return [
                tr("Copy a file into the case as {names}: in the file list, choose {label}.")
                .format(names=names, label=tr("Copy into case..."))
            ]
        if op == "duplicate_dir":
            return [
                tr("Duplicate the directory as {names} from the file list's right-click menu.")
                .format(names=names)
            ]
        if op == "delete_dir":
            return [
                tr("Delete the directory {names} from the file list's right-click menu.")
                .format(names=names)
            ]
        if op == "clean_backups":
            return [
                tr("Delete the backup files {names} with {menu}.").format(
                    names=names, menu=f"{tr('Case')} > {tr('Clean Backup Files…')}"
                )
            ]
        return [tr("Change the files {names}.").format(names=names)]

    def action_heading_plain(self, n: int, kind: str, params: dict[str, Any]) -> str:
        name = str(params.get("name") or "")
        files = [str(f) for f in (params.get("files") or [])]
        if kind == "add_function_object":
            return tr("Step {n}: Add the function object {name}").format(n=n, name=name)
        if kind == _PLOT_DATA_SET:
            return tr("Step {n}: Data as a table").format(n=n)
        if kind in _PLOT_KINDS:
            return {
                "plot_save_image": tr("Step {n}: Result plot"),
                "plot_export_script": tr("Step {n}: Plot script"),
                "plot_export_data": tr("Step {n}: Plotted data"),
                "plot_save_animation": tr("Step {n}: Plot animation"),
            }[kind].format(n=n)
        if kind == "view_save_image":
            return tr("Step {n}: Picture of the geometry").format(n=n)
        if kind == "create_allrun":
            return tr("Step {n}: Create Allrun").format(n=n)
        if kind == "stop_background_run":
            if params.get("restore"):
                return tr("Step {n}: Restore stopAt").format(n=n)
            return tr("Step {n}: Stop the running solver").format(n=n)
        if kind == "file_op":
            what = {
                "create": tr("Step {n}: Create {file}"),
                "delete": tr("Step {n}: Delete {file}"),
                "backup": tr("Step {n}: Back up a file"),
                "duplicate": tr("Step {n}: Copy {file}"),
                "copy_into_case": tr("Step {n}: Copy {file} into the case"),
                "duplicate_dir": tr("Step {n}: Copy a directory"),
                "delete_dir": tr("Step {n}: Delete a directory"),
                "clean_backups": tr("Step {n}: Delete backup files"),
            }.get(str(params.get("op") or ""))
            if what:
                return what.format(n=n, file=files[0] if files else "")
            return tr("Step {n}: Change files").format(n=n)
        return tr("Step {n}: {kind}").format(n=n, kind=kind)

    def action_lines_plain(self, kind: str, params: dict[str, Any]) -> list[str]:
        if kind == _PLOT_DATA_SET:
            return [
                tr("The table holds the data set {name}.").format(
                    name=f"`{params.get('data_set', '')}`"
                ),
                *_data_set_time(params),
            ]
        if kind in _PLOT_KINDS:
            lead = (
                tr("Plot these data; the result should look like this:")
                if kind in ("plot_save_image", "plot_save_animation")
                else tr("The plot is made from these data:")
            )
            return [lead, *_plot_settings(params, fode=False)]
        if kind == "view_save_image":
            return [tr("The geometry looks like this:")]
        return []

    def artifact_alt(self, n: int, kind: str, params: dict[str, Any]) -> str:
        if kind in _PLOT_KINDS:
            return tr("Step {n}: plot").format(n=n)
        if kind == "view_save_image":
            return tr("Step {n}: 3-D view").format(n=n)
        return tr("Step {n}: picture").format(n=n)

    def artifact_file(self, name: str) -> str:
        return tr("This saved the file `{name}`.").format(name=name)

    def action_files(self, files: list[str]) -> str:
        return tr("This changed: {files}.").format(files=_code_list(files))

    # ── leaving the case, looking at FoDE's reports ───────────────────────────

    def case_switch_heading(self, n: int, via: str, from_name: str, to_name: str, style: str) -> str:
        if style == "fode":
            heading = {
                "duplicate": tr("Step {n}: Duplicate the case as {to}"),
                "save_as": tr("Step {n}: Save the case as {to}"),
                "open": tr("Step {n}: Open the case {to}"),
                "moved": tr("Step {n}: Rename the case folder to {to}"),
            }.get(via)
        else:
            heading = {
                "duplicate": tr("Step {n}: Copy the case as {to}"),
                "save_as": tr("Step {n}: Copy the case as {to}"),
                "open": tr("Step {n}: Go to the case {to}"),
                "moved": tr("Step {n}: Rename the case folder to {to}"),
            }.get(via)
        return (heading or tr("Step {n}: Go to the case {to}")).format(n=n, to=to_name)

    def case_switch_lines(self, via: str, from_dir: str, to_dir: str, style: str) -> list[str]:
        src, dst = os.path.basename(from_dir.rstrip("/")), os.path.basename(to_dir.rstrip("/"))
        here = tr("The following steps are done in `{to}`.").format(to=dst)
        if style == "fode":
            case = tr("Case")
            if via == "duplicate":
                return [
                    tr("Choose {menu}, copy `{src}` as `{dst}`, and open the copy.").format(
                        menu=f"{case} > {tr('Duplicate Case…')}", src=src, dst=dst
                    )
                    + " " + here
                ]
            if via == "save_as":
                return [
                    tr("Choose {menu}, save the case as `{dst}`, and open the new case.").format(
                        menu=f"{case} > {tr('Save as New Case…')}", dst=dst
                    )
                    + " " + here
                ]
            if via == "moved":
                return [
                    tr("Rename or move the case folder `{src}` to `{to_dir}`, and open it again.").format(
                        src=src, to_dir=to_dir
                    )
                    + " " + here
                ]
            return [
                tr("Open the case `{dst}` ({menu}).").format(
                    dst=dst, menu=f"{case} > {tr('Open Case…')}"
                )
                + " " + here
            ]
        cd = f"`cd {shlex.quote(to_dir)}`"
        if via in ("duplicate", "save_as"):
            return [
                tr("Copy the case folder and work in the copy:"),
                f"`cp -r {shlex.quote(from_dir)} {shlex.quote(to_dir)}`",
                cd,
                here,
            ]
        if via == "moved":
            return [
                tr("Rename or move the case folder:"),
                f"`mv {shlex.quote(from_dir)} {shlex.quote(to_dir)}`",
                cd,
                here,
            ]
        return [tr("Go to the case folder:"), cd, here]

    def view_heading(self, n: int, kind: str, params: dict[str, Any], style: str) -> str:
        if kind == "log_summary":
            if style == "fode":
                return tr("Step {n}: Look at the log summary").format(n=n)
            return tr("Step {n}: Look at the log {log}").format(n=n, log=params.get("log", ""))
        if kind == "check_case":
            if style == "fode":
                return tr("Step {n}: Check the case").format(n=n)
            return tr("Step {n}: Check the case for problems").format(n=n)
        return tr("Step {n}: {kind}").format(n=n, kind=kind)

    def view_lines(self, kind: str, params: dict[str, Any], style: str) -> list[str]:
        if kind == "log_summary":
            log = str(params.get("log") or "")
            advice = [str(a) for a in (params.get("advice") or [])]
            has_summary = bool(params.get("summary"))
            if style == "fode":
                lead = tr("Choose {menu} and open `{log}`.").format(
                    menu=_tools(tr("View Log Summary…")), log=log
                )
            else:
                lead = tr("Look at the end of `{log}`.").format(log=log)
            out: list[str] = []
            if advice:
                out.append(lead + " " + tr("It points out what went wrong:"))
                out.append("\n".join(f"- {_cell(a)}" for a in advice))
                if has_summary:
                    out.append(tr("The summary reads:"))
            elif has_summary:
                out.append(
                    lead + " " + (
                        tr("It should report:") if style == "fode" else tr("A summary of it:")
                    )
                )
            else:
                out.append(lead)
            return out
        if kind == "check_case":
            findings = [f for f in (params.get("findings") or []) if isinstance(f, dict)]
            skipped = [str(s) for s in (params.get("skipped") or [])]
            out = []
            if style == "fode":
                lead = tr("Choose {menu}.").format(menu=_tools(tr("Check Case…")))
            else:
                lead = tr("Check the case for these problems:")
            if findings:
                if style == "fode":
                    lead += " " + tr("It lists:")
                out.append(lead)
                out.append(
                    _table(
                        [tr("Severity"), tr("Where"), tr("Problem")],
                        [
                            [f.get("severity", ""), f"`{f['location']}`" if f.get("location") else "–",
                             f.get("text", "")]
                            for f in findings
                        ],
                    )
                )
            else:
                if style == "fode":
                    out.append(lead + " " + tr("No problems found."))
                else:
                    out.append(tr("The case passes the usual checks."))
            if skipped:
                out.append(tr("Not checked:"))
                out.append("\n".join(f"- {_cell(s)}" for s in skipped))
            return out
        return [tr("FoDE showed: {kind}.").format(kind=kind)]

    def view_block(self, kind: str, params: dict[str, Any]) -> str | None:
        if kind == "log_summary":
            return str(params.get("summary") or "") or None
        return None
