# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""A save does not change bytes the user did not edit.

A file that is not UTF-8 is held as latin-1, one character per byte. Three
things used to break that: the editor widget returned U+00A0 as a space (so
the byte 0xA0 was saved as 0x20 -- half of Shift-JIS ``あ``), a character
latin-1 cannot hold made the whole text be written as UTF-8 (every old byte
encoded a second time), and a binary file without a FoamFile header was
editable at all.
"""
from __future__ import annotations

import struct

import pytest

from foam.utils import holds_raw_bytes, read_foam_file, write_foam_file

_CONTROL_DICT = (
    "FoamFile\n{\n    version 2.0;\n    format ascii;\n    class dictionary;\n"
    "    object controlDict;\n}\nendTime 1;\n"
)
_SJIS_COMMENT = "// あいう 設定\n".encode("cp932")  # あ is 82 A0


@pytest.fixture
def case(tmp_path):
    c = tmp_path / "case"
    (c / "system").mkdir(parents=True)
    (c / "constant").mkdir()
    return c


def test_unedited_save_of_a_shift_jis_file_is_byte_identical(main_window, case):
    path = case / "system" / "controlDict"
    raw = _CONTROL_DICT.encode() + _SJIS_COMMENT
    path.write_bytes(raw)
    win = main_window
    win._load_case_dir(str(case))
    win.load_selected_file(str(path))

    win.save_file()

    assert path.read_bytes() == raw


def test_edit_of_a_shift_jis_file_keeps_its_other_bytes(main_window, case):
    path = case / "system" / "controlDict"
    path.write_bytes(_CONTROL_DICT.encode() + _SJIS_COMMENT)
    win = main_window
    win._load_case_dir(str(case))
    win.load_selected_file(str(path))
    cursor = win.editor_panel.editor.document().find("endTime 1")
    cursor.insertText("endTime 99")

    win.save_file()

    assert path.read_bytes() == _CONTROL_DICT.replace("1;", "99;").encode() + _SJIS_COMMENT


def test_editor_returns_a_no_break_space_as_itself(main_window):
    main_window.editor_panel.set_text("a b\n\tc\n")
    assert main_window.editor_panel.get_text() == "a b\n\tc\n"


def test_typed_character_outside_latin1_leaves_the_old_bytes_alone(tmp_path):
    path = tmp_path / "controlDict"
    raw = _CONTROL_DICT.encode() + _SJIS_COMMENT
    path.write_bytes(raw)

    write_foam_file(path, read_foam_file(path) + "// 追加\n")

    assert path.read_bytes() == raw + "// 追加\n".encode()


def test_binary_file_without_a_foam_header_is_read_only(main_window, case):
    tri = case / "constant" / "triSurface"
    tri.mkdir()
    stl = tri / "part.stl"
    raw = b"binary stl".ljust(80, b" ") + struct.pack("<I", 2) + bytes(range(256))[:100]
    stl.write_bytes(raw)
    (case / "system" / "controlDict").write_text(_CONTROL_DICT)
    (case / ".foam-editor-files.json").write_text(
        '{"extra_files": ["constant/triSurface/part.stl"]}'
    )
    assert holds_raw_bytes(stl)
    win = main_window
    win._load_case_dir(str(case))
    win.load_selected_file(str(stl))

    assert win._is_read_only(str(stl))
    win.save_file()
    assert stl.read_bytes() == raw


def test_text_files_are_not_taken_for_binary(tmp_path):
    for name, data in [("utf8", _CONTROL_DICT.encode()), ("sjis", _SJIS_COMMENT), ("empty", b"")]:
        p = tmp_path / name
        p.write_bytes(data)
        assert not holds_raw_bytes(p)
    assert not holds_raw_bytes(tmp_path / "missing")
