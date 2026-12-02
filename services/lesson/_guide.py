# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""``generate_guide``: steps to ``guide.md`` plus ``images/`` in a chosen folder."""
from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from services.plot_output import refusal, write_atomically

from ._edits import apply_edits, load_edits
from ._layout import ARTIFACTS_DIR, LESSON_DIR, SHOTS_DIR
from ._paths import PathMasker, default_variable
from ._render import STYLES, LessonWording, render_markdown
from ._steps import build_steps, read_lesson_log

GUIDE_NAME = "guide.md"
# Each style has its own guide and picture folder, so the two can sit in one
# folder: step numbers differ between them and would otherwise share names.
_OUTPUT_NAMES = {
    "fode": (GUIDE_NAME, "images"),
    "openfoam": ("guide-openfoam.md", "images-openfoam"),
}


def guide_file_name(style: str) -> str:
    """The guide's file name for *style* (``guide.md``, ``guide-openfoam.md``)."""
    return _OUTPUT_NAMES[style][0]


class GuideRefused(Exception):
    """*out_dir* is no place for the guide. ``code`` is ``"lesson_dir"`` (inside
    ``.fode-lesson``) or one of ``services.plot_output.refusal``'s codes
    (``"case_dir"``, ``"case_file"``)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class GuideReport:
    steps: int
    leak_steps: tuple[int, ...]
    files: tuple[str, ...]           # absolute paths written, guide first
    guide_path: str
    missing_images: int = 0          # pictures left out: gone from the recording or unreadable


def _check_out_dir(out_dir: str, case_dir: str, guide_name: str, image_dir: str) -> None:
    real_case = os.path.realpath(case_dir)
    for probe in (os.path.join(out_dir, guide_name), os.path.join(out_dir, image_dir, "x.png")):
        real = os.path.realpath(probe)
        if Path(real).is_relative_to(os.path.join(real_case, LESSON_DIR)):
            raise GuideRefused("lesson_dir")
        code = refusal(probe, cases=(case_dir,))
        if code is not None:
            raise GuideRefused(code)


def lesson_masker(
    case_dir: str, *, home: str | None = None, env: Mapping[str, str] | None = None
) -> PathMasker | None:
    """The masker the guide of *case_dir*'s recording uses (None: no recording).

    The variable and folder chosen at Start, else the default for the case.
    """
    log = read_lesson_log(case_dir)
    if log is None:
        return None
    env = os.environ if env is None else env
    variable = str(log.meta.get("variable") or "")
    root = str(log.meta.get("root") or "")
    if not variable or not root:
        variable, root = default_variable(case_dir, env)
    return PathMasker(variable, root, home if home is not None else str(Path.home()))


def _is_recording_picture(path: str, case_dir: str) -> bool:
    """Whether *path* really is a file in the recording's shots/ or artifacts/."""
    real = os.path.realpath(path)
    if not os.path.isfile(real):
        return False
    for sub in (SHOTS_DIR, ARTIFACTS_DIR):
        # Joined to the resolved case, so a linked shots/ folder does not pass.
        root = os.path.join(os.path.realpath(case_dir), LESSON_DIR, sub)
        if os.path.dirname(real) == root:
            return True
    return False


def _is_plain_image(dest: str, image_dir: str) -> bool:
    """Whether *dest* is ``<image_dir>/<a file name>`` and nothing else."""
    folder, _, name = dest.rpartition("/")
    return folder == image_dir and name not in ("", ".", "..") and os.sep not in name


def generate_guide(
    case_dir: str,
    out_dir: str,
    wording: LessonWording,
    *,
    home: str | None = None,
    env: Mapping[str, str] | None = None,
    image_dir: str | None = None,
    allow_leaks: bool = True,
    style: str = "fode",
) -> GuideReport:
    """Write the guide and its pictures into *out_dir*.

    ``guide.md`` + ``images/`` for the ``"fode"`` style, ``guide-openfoam.md``
    + ``images-openfoam/`` for ``"openfoam"`` (see :func:`guide_file_name`);
    *image_dir* overrides the folder.

    Raises :class:`GuideRefused` for an *out_dir* inside the case's own
    directories (the rule Plot Results follows) and ``ValueError`` when there
    is no recording or *style* is not ``"fode"``/``"openfoam"``. The report
    lists the steps whose screenshots may show the teacher's paths; with
    ``allow_leaks=False`` nothing is written when there are any, and the report says so (``files`` empty).
    """
    if style not in STYLES:
        raise ValueError(f"unknown guide style: {style!r}")
    guide_name, default_images = _OUTPUT_NAMES[style]
    image_dir = image_dir or default_images
    _check_out_dir(out_dir, case_dir, guide_name, image_dir)
    masker = lesson_masker(case_dir, home=home, env=env)
    if masker is None:
        raise ValueError("no lesson recording in this case")
    # The teacher's Review Steps edits, if any (an unreadable file is none).
    steps = apply_edits(build_steps(case_dir), load_edits(case_dir), case_dir)
    result = render_markdown(
        steps, wording, masker, image_dir=image_dir,
        case_name=os.path.basename(os.path.abspath(case_dir)), style=style,
    )
    leak_steps = tuple(result.leaks)
    if leak_steps and not allow_leaks:
        return GuideReport(len(steps), leak_steps, (), "")
    os.makedirs(os.path.join(out_dir, image_dir), exist_ok=True)
    written: list[str] = []
    markdown = result.markdown
    missing = result.missing_images
    for src, dest in result.images:
        try:
            # The picture's file name and kind come from events.jsonl, a file
            # in the case: neither may name anything but a recording picture,
            # nor a place outside the image folder.
            if not (_is_recording_picture(src, case_dir) and _is_plain_image(dest, image_dir)):
                raise OSError("not a picture of this recording")
            with open(src, "rb") as fh:
                data = fh.read()
        except OSError:
            # Read just now and gone, or unreadable: leave its line out rather
            # than give the student a broken picture.
            markdown = re.sub(r"\n\n!\[[^\]\n]*\]\(" + re.escape(dest) + r"\)", "", markdown)
            missing += 1
            continue
        target = os.path.join(out_dir, dest)
        write_atomically(target, data)
        written.append(target)
    guide = os.path.join(out_dir, guide_name)
    write_atomically(guide, markdown)
    return GuideReport(len(steps), leak_steps, (guide, *written), guide, missing)
