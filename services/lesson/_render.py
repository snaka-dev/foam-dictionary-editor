# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Steps to Markdown. Every sentence comes from the injected :class:`LessonWording`."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from ._paths import PathMasker
from ._steps import (
    ActionStep,
    BlockChange,
    CaseSwitchStep,
    Change,
    CommandStep,
    FileCreated,
    FileDeleted,
    FileEditStep,
    NoteStep,
    Step,
    TextDiff,
    ValueChange,
    ViewStep,
)


class LessonWording(Protocol):
    """The sentences of a guide. Each returns plain text (inline Markdown allowed).

    Arguments are raw: the renderer masks directory names in whatever comes
    back, so an implementation need not (and cannot) hide them itself.
    """

    def title(self, case_name: str) -> str:
        """Document title (the renderer adds ``# ``)."""
    def variable_line(self, variable: str) -> str:
        """Tells the student that ``$variable`` stands for the folder holding their cases."""
    def step_heading(self, n: int, step: Step) -> str:
        """Heading text of step *n* (the renderer adds ``## ``); *step* says what kind it is."""
    def custom_heading(self, n: int, title: str) -> str:
        """Heading of step *n* with the teacher's own *title* (Review Steps), in any style."""
    def file_edit_intro(self, file: str) -> str:
        """Opens a file-edit step: edit *file* (case-relative)."""
    def value_change(self, file: str, key_path: str, old: str | None, new: str | None) -> str:
        """Set *key_path* in *file* to *new*; *old* None: add the key; *new* None: remove it."""
    def block_change_intro(self, file: str, key_path: str, kind: str) -> str:
        """Introduce a block shown below; *kind* is ``"added"``, ``"removed"`` or ``"changed"``."""
    def block_label(self, which: str) -> str:
        """Caption for a ``"before"`` or ``"after"`` snippet of a changed block."""
    def key_explanation(self, description: str, default: str) -> str:
        """What the key means (schema *description*) and its *default* ('' when unknown)."""
    def file_created(self, file: str) -> str:
        """*file* is new; its content follows."""
    def file_deleted(self, file: str) -> str:
        """*file* was removed."""
    def text_diff_intro(self, file: str) -> str:
        """The change to *file* follows as a diff."""
    def truncated_note(self) -> str:
        """Appended after a snippet, diff or file that was cut short."""
    def run_command(self, command: str, log_name: str | None, menu: str | None) -> str:
        """Run *command* in the terminal (the renderer shows it as a code block).

        *menu* is the opaque key of the FoDE menu action that sent it (e.g.
        ``"run_tool:blockMesh"``) in the ``"fode"`` style, so the sentence can
        name the menu; always None in the ``"openfoam"`` style or when unknown."""
    def command_result(self, code: str) -> str:
        """What happened: *code* is ``done``, ``failed``, ``incomplete``, ``running`` or ``unknown``."""
    def wrote_files(self, files: list[str]) -> str:
        """The command changed these case-relative *files*."""
    def outside_edit_warning(self, file: str, prev_step: int, next_step: int) -> str:
        """*file* changed outside FoDE somewhere between step *prev_step* (0: the start) and *next_step*."""
    def action_heading(self, n: int, kind: str, params: dict[str, Any]) -> str:
        """Heading text of FoDE-style step *n*, a FoDE operation (``"fode"`` style)."""
    def action_lines(self, kind: str, params: dict[str, Any]) -> list[str]:
        """What was done and chosen in the operation's dialog, in FoDE terms (``"fode"``
        style). Each item is one paragraph and may hold a Markdown list or table.
        Must not fail on missing keys in *params*."""
    def action_heading_plain(self, n: int, kind: str, params: dict[str, Any]) -> str:
        """Heading text of step *n* in the ``"openfoam"`` style (no FoDE menus)."""
    def action_lines_plain(self, kind: str, params: dict[str, Any]) -> list[str]:
        """What the operation produced described without FoDE menus (``"openfoam"``
        style), e.g. a plot's settings. May be empty."""
    def artifact_alt(self, n: int, kind: str, params: dict[str, Any]) -> str:
        """Alt text of a saved image of step *n*."""
    def artifact_file(self, name: str) -> str:
        """A non-image file the operation saved, by base name (``"fode"`` style only)."""
    def action_files(self, files: list[str]) -> str:
        """A short note that the operation changed these case-relative *files*
        (``"fode"`` style; no diffs)."""
    def screenshot_alt(self, n: int, kind: str) -> str:
        """Alt text of the picture (*kind* ``"tree"`` or ``"view"``) of step *n*."""
    def case_switch_heading(self, n: int, via: str, from_name: str, to_name: str, style: str) -> str:
        """Heading of step *n*: the teacher goes on in another case. *via* is ``"duplicate"``,
        ``"save_as"``, ``"open"`` or ``"moved"`` (the folder was renamed or moved); the names
        are the two folders' base names; *style* is ``"fode"`` or ``"openfoam"``."""
    def case_switch_lines(self, via: str, from_dir: str, to_dir: str, style: str) -> list[str]:
        """Paragraphs of that step. The directories are absolute (the renderer masks them);
        the ``"openfoam"`` style may give a plain ``cp -r`` / ``mv`` instead of a FoDE menu."""
    def view_heading(self, n: int, kind: str, params: dict[str, Any], style: str) -> str:
        """Heading of step *n*: FoDE showed something (*kind* ``"log_summary"`` or
        ``"check_case"``, *params* the UI's). Must not fail on missing keys."""
    def view_lines(self, kind: str, params: dict[str, Any], style: str) -> list[str]:
        """Paragraphs of a view step, without the block of :meth:`view_block`."""
    def view_block(self, kind: str, params: dict[str, Any]) -> str | None:
        """Raw text the renderer puts in a fenced block after the paragraphs (the summary
        of a log), or None. The wording never builds the fence."""


@dataclass(frozen=True)
class RenderedStep:
    """One step's part of the guide, for a preview of that step alone."""

    event_id: str
    n: int
    heading: str                       # masked, without the ``## ``
    markdown: str                      # masked, heading included
    images: list[tuple[str, str]]      # as RenderResult.images, this step's only


@dataclass(frozen=True)
class RenderResult:
    markdown: str
    images: list[tuple[str, str]]      # (source absolute path, destination relative to the guide)
    leaks: list[int]                   # 1-based steps with a screenshot and a path in their text
    sections: list[RenderedStep] = field(default_factory=list)
    # Pictures the steps name that are not on disk: left out, never a broken link.
    missing_images: int = 0


def _fence(text: str, lang: str = "") -> str:
    ticks = max((len(m) for m in re.findall(r"`+", text)), default=0)
    bar = "`" * max(3, ticks + 1)
    return f"{bar}{lang}\n{text}\n{bar}"


STYLES = ("fode", "openfoam")
_IMAGE_KIND = "image"


def _file_edit(
    step: FileEditStep, n: int, earlier: list[Step], first_number: int, w: LessonWording
) -> list[str]:
    """*earlier*: the steps before this one, numbered from *first_number*."""
    out: list[str] = []
    if step.outside:
        prev = max(
            (first_number + i for i, s in enumerate(earlier) if s.time <= (step.since or 0.0)),
            default=first_number - 1,
        )
        out.append(w.outside_edit_warning(step.rel_path, prev, n))
    return out + _file_changes(step.rel_path, step.changes, w)


def _file_changes(f: str, changes: tuple[Change, ...], w: LessonWording) -> list[str]:
    # "Open the file and make this change" does not go before "create it" or "delete it".
    opens = any(not isinstance(c, FileCreated | FileDeleted) for c in changes)
    out: list[str] = [w.file_edit_intro(f)] if opens else []
    for c in changes:
        if isinstance(c, ValueChange):
            out.append(w.value_change(f, c.key_path, c.old, c.new))
            if c.description:
                out.append(w.key_explanation(c.description, c.default))
        elif isinstance(c, BlockChange):
            kind = "added" if c.before is None else "removed" if c.after is None else "changed"
            out.append(w.block_change_intro(f, c.key_path, kind))
            if c.description:
                out.append(w.key_explanation(c.description, c.default))
            if c.before is not None and c.after is not None:
                out += [w.block_label("before"), _fence(c.before), w.block_label("after")]
            out.append(_fence(c.after if c.after is not None else c.before or ""))
            if c.truncated:
                out.append(w.truncated_note())
        elif isinstance(c, TextDiff):
            out += [w.text_diff_intro(f), _fence("\n".join(c.lines), "diff")]
            if c.truncated:
                out.append(w.truncated_note())
        elif isinstance(c, FileCreated):
            out += [w.file_created(f), _fence(c.text)]
            if c.truncated:
                out.append(w.truncated_note())
        elif isinstance(c, FileDeleted):
            out.append(w.file_deleted(f))
    return out


def _command(step: CommandStep, w: LessonWording, style: str) -> list[str]:
    menu = step.menu if style == "fode" else None
    out = [w.run_command(step.command, step.log_name, menu), _fence(step.command, "bash")]
    out.append(w.command_result(step.result))
    if step.wrote_files:
        out.append(w.wrote_files(list(step.wrote_files)))
    return out


def _is_image(ref: object) -> bool:
    return getattr(ref, "kind", "") == _IMAGE_KIND


def _action(step: ActionStep, n: int, w: LessonWording, style: str) -> tuple[str, list[str]]:
    """Heading and body of an action step in *style*."""
    if style == "fode":
        body = list(w.action_lines(step.kind, step.params))
        body += [
            w.artifact_file(os.path.basename(a.original))
            for a in step.artifacts if not _is_image(a)
        ]
        if step.file_changes:
            files = list(dict.fromkeys(f for f, _ in step.file_changes))
            body.append(w.action_files(files))
        return w.action_heading(n, step.kind, step.params), body
    body = []
    for f, changes in step.file_changes:
        body += _file_changes(f, changes, w)
    body += w.action_lines_plain(step.kind, step.params)
    return w.action_heading_plain(n, step.kind, step.params), body


def render_markdown(
    steps: list[Step],
    wording: LessonWording,
    masker: PathMasker,
    *,
    image_dir: str = "images",
    case_name: str,
    style: str = "fode",
    first_number: int = 1,
) -> RenderResult:
    """The guide as Markdown, with the pictures it refers to.

    Everything that reaches the text -- sentences, code blocks, commands, key
    paths -- goes through ``masker.mask``. A step with a picture whose raw
    text names the teacher's directories is listed in ``leaks``: the picture
    cannot be masked, so the UI asks before the guide is written.

    *style* ``"fode"`` words each step as a FoDE operation; ``"openfoam"`` as
    plain OpenFOAM: file changes and commands, FoDE operations reduced to what
    they wrote (an operation with no file change and no image is left out, and
    omitted steps take no number). *first_number* numbers the first step (a
    preview of one step at its place in the guide).
    """
    if style not in STYLES:
        raise ValueError(f"unknown guide style: {style!r}")
    if style == "openfoam":
        steps = [
            s for s in steps
            if not isinstance(s, ActionStep) or s.file_changes or any(_is_image(a) for a in s.artifacts)
        ]
    parts = [
        f"# {masker.mask(wording.title(case_name))}",
        masker.mask(wording.variable_line(masker.variable)),
    ]
    images: list[tuple[str, str]] = []
    missing = 0
    leaks: list[int] = []
    sections: list[RenderedStep] = []
    for k, step in enumerate(steps):
        n = first_number + k
        first_image = len(images)
        body: list[str] = []
        heading = ""
        if isinstance(step, ActionStep):
            heading, body = _action(step, n, wording, style)
        elif isinstance(step, CaseSwitchStep):
            heading = wording.case_switch_heading(
                n, step.via, os.path.basename(step.from_dir.rstrip("/")),
                os.path.basename(step.to_dir.rstrip("/")), style,
            )
            body = list(wording.case_switch_lines(step.via, step.from_dir, step.to_dir, style))
        elif isinstance(step, ViewStep):
            heading = wording.view_heading(n, step.kind, step.params, style)
            body = list(wording.view_lines(step.kind, step.params, style))
            block = (wording.view_block(step.kind, step.params) or "").strip("\n")
            if block:
                body.append(_fence(block))
        else:
            heading = wording.step_heading(n, step)
            if isinstance(step, FileEditStep):
                body = _file_edit(step, n, steps[:k], first_number, wording)
            elif isinstance(step, CommandStep):
                body = _command(step, wording, style)
            elif isinstance(step, NoteStep):
                body = [step.text]
        if step.title:
            heading = wording.custom_heading(n, step.title)
        if step.comment:
            body.append(step.comment)
        pictures = [a for a in step.artifacts if _is_image(a)] if isinstance(step, ActionStep) else []
        shots = [s for s in step.shots if os.path.isfile(s.path)]
        missing += len(step.shots) - len(shots)
        missing += sum(1 for a in pictures if not os.path.isfile(a.path))
        pictures = [a for a in pictures if os.path.isfile(a.path)]
        raw = "\n\n".join([heading, *body])
        if (shots or pictures) and masker.leaks(raw):
            leaks.append(n)
        blocks = [f"## {heading}", *body]
        if isinstance(step, ActionStep):
            for k, art in enumerate(pictures, 1):
                dest = f"{image_dir}/step-{n:02d}-{k}{os.path.splitext(art.path)[1].lower() or '.png'}"
                images.append((art.path, dest))
                alt = wording.artifact_alt(n, step.kind, step.params)
                blocks.append(f"![{alt}]({dest})")
        for shot in shots:
            dest = f"{image_dir}/step-{n:02d}-{shot.kind}.png"
            images.append((shot.path, dest))
            blocks.append(f"![{wording.screenshot_alt(n, shot.kind)}]({dest})")
        section = masker.mask("\n\n".join(blocks))
        parts.append(section)
        sections.append(RenderedStep(
            step.event_id, n, masker.mask(heading), section, images[first_image:]
        ))
    return RenderResult("\n\n".join(parts) + "\n", images, leaks, sections, missing)
