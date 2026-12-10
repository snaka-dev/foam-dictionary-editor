# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""The files FoDE keeps in a case are read with care: the case may be someone else's.

Opening a case reads ``.foam-editor-files.json``, ``.fode-background-run`` and
``.fode-stopAt-restore``. A link to ``/dev/zero`` at one of the names used to be
read for ever, a JSON value of the wrong type stopped the case opening, and an
unreadable file list was silently replaced by the next save.
"""
from __future__ import annotations

import os

import pytest

from app_config.json_io import MAX_JSON_BYTES, load_json
from services import background_run as br
from services.case_files_config import CaseFilesConfig
from services.case_paths import pin_case_root

NAME = ".foam-editor-files.json"


@pytest.fixture
def case(tmp_path):
    c = tmp_path / "case"
    (c / "system").mkdir(parents=True)
    pin_case_root(str(c))
    return c


@pytest.mark.parametrize("target", ["/dev/zero", "/dev/urandom"])
def test_link_to_an_endless_device_is_not_read(case, target):
    for name in (NAME, br.PID_FILE, br.STOP_FILE):
        os.symlink(target, case / name)
    assert load_json(case / NAME) is None
    assert CaseFilesConfig(str(case)).get_extra_files() == []
    assert br.active_run(str(case)) is None
    assert os.path.islink(case / br.PID_FILE)  # left for the run guard to report
    assert br._read_record(str(case)) == {"stopAt": "endTime"}


def test_fifo_at_the_name_does_not_block(case):
    for name in (NAME, br.PID_FILE, br.STOP_FILE):
        os.mkfifo(case / name)
    assert load_json(case / NAME) is None
    assert br.active_run(str(case)) is None
    assert br._read_record(str(case)) == {"stopAt": "endTime"}


def test_oversized_json_is_not_read(case):
    with open(case / NAME, "wb") as f:
        f.truncate(MAX_JSON_BYTES + 1)
    assert load_json(case / NAME) is None


@pytest.mark.parametrize(
    "text",
    ["[]", "5", '"x"', "null", "[" * 100000, '{"extra_files": 5}', '{"viewer_kinds": [1]}',
     '{"extra_dirs": {"a": 1}}', '{"extra_files": [1, null, {"a": 2}], "extra_dirs": [[1], 2]}'],
)
def test_wrongly_typed_json_opens_as_an_empty_list(case, text):
    (case / NAME).write_text(text)
    config = CaseFilesConfig(str(case))
    assert config.get_extra_files() == [] and config.get_extra_dirs() == []
    assert config.get_viewer_kinds() == {}


def test_non_utf8_json_is_unreadable_not_an_error(case):
    (case / NAME).write_bytes(b'{"extra_files": ["\x82\xa0"]}')
    assert load_json(case / NAME) is None
    assert CaseFilesConfig(str(case)).unreadable


def test_well_formed_entries_still_load(case):
    (case / NAME).write_text(
        '{"extra_files": ["system/a", "../out", 3], "viewer_kinds": {"system/a": "topoSet", "b": ""},'
        ' "extra_dirs": ["old", {"path": "new", "recursive": true}]}'
    )
    config = CaseFilesConfig(str(case))
    assert not config.unreadable
    assert config.get_extra_files() == ["system/a"]
    assert config.get_viewer_kinds() == {"system/a": "topoSet"}
    assert config.get_extra_dirs() == [("old", False), ("new", True)]


def test_unreadable_list_is_kept_aside_by_the_save_that_replaces_it(case):
    damaged = '{"extra_files": ["system/a", "system/b"'  # truncated
    (case / NAME).write_text(damaged)
    config = CaseFilesConfig(str(case))
    assert config.unreadable
    assert (case / NAME).read_text() == damaged  # opening touched nothing

    config.add_file("system/c")
    assert config.save()

    assert (case / (NAME + ".bad")).read_text() == damaged
    assert config.kept_as == case / (NAME + ".bad") and not config.unreadable
    assert CaseFilesConfig(str(case)).get_extra_files() == ["system/c"]


def test_an_earlier_bad_copy_is_never_overwritten(case):
    (case / (NAME + ".bad")).write_text("first")
    (case / NAME).write_text("{second")
    config = CaseFilesConfig(str(case))
    assert config.save()
    assert (case / (NAME + ".bad")).read_text() == "first"
    assert (case / (NAME + ".bad2")).read_text() == "{second"


def test_missing_file_is_not_unreadable(case):
    config = CaseFilesConfig(str(case))
    assert not config.unreadable
    assert config.save() and not (case / (NAME + ".bad")).exists()


def test_ordinary_record_files_still_work(case):
    (case / br.PID_FILE).write_text("")
    assert br.active_run(str(case)) is None
    (case / br.STOP_FILE).write_text('{"stopAt": "endTime", "written": true}')
    assert br._read_record(str(case)) == {"stopAt": "endTime", "written": True}
