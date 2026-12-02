# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Where a recording lives inside a case: the one place the folder layout is spelled.

::

    <case>/.fode-lesson/
        events.jsonl    the append-only log (_record.py writes, _steps.py reads)
        edits.json      Review Steps' edits (_edits.py)
        start/          the case's text files at Start
        shots/          the pictures the UI takes
        artifacts/      copies of files a FoDE action saved outside the case
        baselines/<id>/ the new case's text files when the recording followed
                        the teacher into it (case-switch event <id>)

Every module of the package joins these names through here, so the writer
and the readers cannot disagree about where a file is.
"""
from __future__ import annotations

import os

LESSON_DIR = ".fode-lesson"
EVENTS_FILE = "events.jsonl"
EDITS_FILE = "edits.json"
START_DIR = "start"
SHOTS_DIR = "shots"
ARTIFACTS_DIR = "artifacts"
BASELINES_DIR = "baselines"
# Inside a baseline: the files, and the listed files left untracked (too big).
BASELINE_FILES = "files"
BASELINE_UNTRACKED = "untracked.json"


def lesson_dir(case_dir: str) -> str:
    return os.path.join(case_dir, LESSON_DIR)


def events_path(case_dir: str) -> str:
    return os.path.join(case_dir, LESSON_DIR, EVENTS_FILE)


def edits_path(case_dir: str) -> str:
    return os.path.join(case_dir, LESSON_DIR, EDITS_FILE)


def shot_path(case_dir: str, file: str) -> str:
    return os.path.join(case_dir, LESSON_DIR, SHOTS_DIR, file)


def artifact_path(case_dir: str, file: str) -> str:
    return os.path.join(case_dir, LESSON_DIR, ARTIFACTS_DIR, file)


def baseline_dir(case_dir: str, event_id: str) -> str:
    return os.path.join(case_dir, LESSON_DIR, BASELINES_DIR, event_id)
