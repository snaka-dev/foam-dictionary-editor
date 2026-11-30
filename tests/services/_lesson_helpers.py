"""Shared fixtures for the lesson-recording tests."""
from __future__ import annotations

import os
from pathlib import Path

HEADER = "FoamFile { version 2.0; format ascii; class dictionary; object %s; }\n"

CONTROL = HEADER % "controlDict" + "application icoFoam;\nstartTime 0;\nendTime 0.5;\ndeltaT 0.005;\n"
ALPHA = HEADER % "alpha.water" + (
    "internalField uniform 0;\nboundaryField { inlet { type fixedValue; value uniform 1; } }\n"
)


class Clock:
    """A settable clock for ``now``."""

    def __init__(self, t: float = 1000.0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t

    def tick(self, dt: float = 10.0) -> float:
        self.t += dt
        return self.t


def make_case(root: Path, name: str = "damBreak") -> Path:
    case = root / name
    (case / "system").mkdir(parents=True)
    (case / "constant").mkdir()
    (case / "0").mkdir()
    (case / "system" / "controlDict").write_text(CONTROL)
    (case / "0" / "alpha.water").write_text(ALPHA)
    return case


def write(path: Path, text: str, mtime: float | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if mtime is not None:
        os.utime(path, (mtime, mtime))


class Wording:
    """A plain English test wording."""

    def title(self, case_name: str) -> str:
        return f"Guide to {case_name}"

    def variable_line(self, variable: str) -> str:
        return f"${variable} is where your cases live."

    def step_heading(self, n: int, step: object) -> str:
        return f"Step {n} ({getattr(step, 'code', '?')})"

    def custom_heading(self, n: int, title: str) -> str:
        return f"Step {n}: {title}"

    def file_edit_intro(self, file: str) -> str:
        return f"Edit {file}."

    def value_change(self, file: str, key_path: str, old: str | None, new: str | None) -> str:
        return f"Set `{key_path}` from {old} to {new}."

    def block_change_intro(self, file: str, key_path: str, kind: str) -> str:
        return f"Block `{key_path}` {kind}:"

    def block_label(self, which: str) -> str:
        return f"{which}:"

    def key_explanation(self, description: str, default: str) -> str:
        return f"> {description}" + (f" (default {default})" if default else "")

    def file_created(self, file: str) -> str:
        return f"Create {file}:"

    def file_deleted(self, file: str) -> str:
        return f"Delete {file}."

    def text_diff_intro(self, file: str) -> str:
        return f"Changes to {file}:"

    def truncated_note(self) -> str:
        return "(cut)"

    def run_command(self, command: str, log_name: str | None, menu: str | None) -> str:
        return f"Run ({menu}):" if menu else "Run:"

    def command_result(self, code: str) -> str:
        return f"Result: {code}."

    def wrote_files(self, files: list[str]) -> str:
        return "Wrote " + ", ".join(files) + "."

    def outside_edit_warning(self, file: str, prev_step: int, next_step: int) -> str:
        return f"WARNING {file} changed between step {prev_step} and {next_step}."

    def screenshot_alt(self, n: int, kind: str) -> str:
        return f"step {n} {kind}"

    def action_heading(self, n: int, kind: str, params: dict) -> str:
        return f"Action {n}: {kind}"

    def action_lines(self, kind: str, params: dict) -> list[str]:
        return [f"FoDE {kind} with {params.get('template', '?')}."]

    def action_heading_plain(self, n: int, kind: str, params: dict) -> str:
        return f"Plain {n}: {kind}"

    def action_lines_plain(self, kind: str, params: dict) -> list[str]:
        return [f"Plain {kind} title={params.get('title', '?')}."] if "title" in params else []

    def artifact_alt(self, n: int, kind: str, params: dict) -> str:
        return f"image of step {n} {kind}"

    def artifact_file(self, name: str) -> str:
        return f"Saved file {name}."

    def action_files(self, files: list[str]) -> str:
        return "Changed " + ", ".join(files) + "."

    def case_switch_heading(self, n: int, via: str, from_name: str, to_name: str, style: str) -> str:
        return f"Switch {n}: {via} {from_name} -> {to_name} ({style})"

    def case_switch_lines(self, via: str, from_dir: str, to_dir: str, style: str) -> list[str]:
        return [f"cp -r {from_dir} {to_dir}" if style == "openfoam" else f"Go to {to_dir}."]

    def view_heading(self, n: int, kind: str, params: dict, style: str) -> str:
        return f"View {n}: {kind} ({style})"

    def view_lines(self, kind: str, params: dict, style: str) -> list[str]:
        return [f"Showed {params.get('log', kind)}."]

    def view_block(self, kind: str, params: dict) -> str | None:
        return params.get("summary")
