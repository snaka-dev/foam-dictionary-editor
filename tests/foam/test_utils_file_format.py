# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""write_foam_file keeps what a save must not change: the file's encoding and
line endings, its inode, and -- when the write fails -- its content; and
is_binary_foam_file tells a file whose data are raw bytes, which a text buffer
cannot hold at all."""
from __future__ import annotations

import gzip
import os

import pytest

import foam.utils as utils
from foam.utils import (
    disk_text_format,
    is_binary_foam_file,
    read_foam_file,
    write_foam_file,
)

_BINARY_HEADER = b"FoamFile\n{\n    format binary;\n    class volVectorField;\n}\n"
_RAW = bytes([0, 200, 13, 10, 255, 128])


def _round_trip(path) -> bytes:
    write_foam_file(path, read_foam_file(path))
    return path.read_bytes()


@pytest.mark.parametrize(
    "raw",
    [
        "// 入口\na 1;\n".encode("shift_jis"),
        "// caf\xe9\na 1;\n".encode("latin-1"),
        b"a 1;\r\nb 2;\r\n",
        "// 入口\na 1;\n".encode(),
        b"a 1;",
    ],
    ids=["shift-jis", "latin-1", "crlf", "utf-8", "no-final-newline"],
)
def test_save_keeps_the_bytes_of_an_unedited_file(tmp_path, raw):
    path = tmp_path / "dict"
    path.write_bytes(raw)
    assert _round_trip(path) == raw


def test_save_keeps_encoding_and_line_endings_inside_gzip(tmp_path):
    raw = "// 入口\r\na 1;\r\n".encode("shift_jis")
    path = tmp_path / "U.gz"
    path.write_bytes(gzip.compress(raw))
    assert gzip.decompress(_round_trip(path)) == raw


def test_an_edit_to_a_crlf_file_is_written_with_crlf(tmp_path):
    path = tmp_path / "dict"
    path.write_bytes(b"a 1;\r\n")
    write_foam_file(path, read_foam_file(path) + "b 2;\n")
    assert path.read_bytes() == b"a 1;\r\nb 2;\r\n"


def test_text_the_old_encoding_cannot_hold_is_written_as_utf8(tmp_path):
    path = tmp_path / "dict"
    path.write_bytes(b"// caf\xe9\n")
    write_foam_file(path, "// 入口\n")
    assert path.read_bytes() == "// 入口\n".encode()


def test_a_new_file_takes_the_format_of_the_file_it_is_made_from(tmp_path):
    source = tmp_path / "dict"
    source.write_bytes(b"a 1;\r\n")
    backup = tmp_path / "dict.bak"
    write_foam_file(backup, read_foam_file(source), exclusive=True, like=source)
    assert backup.read_bytes() == b"a 1;\r\n"
    assert disk_text_format(tmp_path / "absent") == ("utf-8", "\n")


def test_save_keeps_the_inode_mode_and_leaves_no_temporary_file(tmp_path):
    """A solver watching the file by inotify holds the inode."""
    path = tmp_path / "controlDict"
    path.write_text("endTime 1;\n", encoding="utf-8")
    os.chmod(path, 0o750)
    inode = path.stat().st_ino
    write_foam_file(path, "endTime 2;\n")
    assert path.stat().st_ino == inode
    assert path.stat().st_mode & 0o777 == 0o750
    assert os.listdir(tmp_path) == ["controlDict"]


def test_a_write_that_cannot_start_leaves_the_file_untouched(tmp_path, monkeypatch):
    """A full disk fails on the temporary copy, before the file is opened."""
    path = tmp_path / "dict"
    path.write_text("a 1;\n", encoding="utf-8")

    def full(fd, mode):
        os.close(fd)
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(utils.os, "fdopen", full)
    with pytest.raises(OSError):
        write_foam_file(path, "a 2;\n")
    assert path.read_text(encoding="utf-8") == "a 1;\n"
    assert os.listdir(tmp_path) == ["dict"]


def test_a_failed_rewrite_is_completed_from_the_temporary_copy(tmp_path, monkeypatch):
    path = tmp_path / "dict"
    path.write_text("a 1;\n", encoding="utf-8")
    real_open = open

    def failing_open(file, mode="r", *args, **kwargs):
        if mode == "wb" and os.fspath(file) == os.path.realpath(path):
            raise OSError(5, "Input/output error")
        return real_open(file, mode, *args, **kwargs)

    monkeypatch.setattr("builtins.open", failing_open)
    write_foam_file(path, "a 2;\n")
    monkeypatch.undo()
    assert path.read_text(encoding="utf-8") == "a 2;\n"
    assert os.listdir(tmp_path) == ["dict"]


def test_save_writes_through_a_symlink(tmp_path):
    target = tmp_path / "real"
    target.write_text("a 1;\n", encoding="utf-8")
    link = tmp_path / "link"
    link.symlink_to(target)
    write_foam_file(link, "a 2;\n")
    assert link.is_symlink()
    assert target.read_text(encoding="utf-8") == "a 2;\n"


class TestIsBinaryFoamFile:
    def test_raw_bytes_under_a_binary_header(self, tmp_path):
        path = tmp_path / "U"
        path.write_bytes(_BINARY_HEADER + b"internalField nonuniform List<vector> 2\n(" + _RAW + b");\n")
        assert is_binary_foam_file(path)

    def test_inside_gzip(self, tmp_path):
        path = tmp_path / "U.gz"
        path.write_bytes(gzip.compress(_BINARY_HEADER + b"(" + _RAW + b");\n"))
        assert is_binary_foam_file(path)

    def test_a_binary_header_over_plain_text_is_editable(self, tmp_path):
        """writeFormat binary still writes a uniform field as text."""
        path = tmp_path / "p"
        path.write_bytes(_BINARY_HEADER + b"internalField uniform 0;\r\n")
        assert not is_binary_foam_file(path)

    def test_an_ascii_file_with_odd_bytes_is_not_binary(self, tmp_path):
        path = tmp_path / "dict"
        path.write_bytes(b"FoamFile\n{\n    format ascii;\n}\n// caf\xe9\n")
        assert not is_binary_foam_file(path)

    def test_a_missing_file_is_not_binary(self, tmp_path):
        assert not is_binary_foam_file(tmp_path / "absent")


def test_a_compressed_file_without_the_gz_name_stays_compressed(tmp_path):
    """It is read by its magic bytes, and was then saved back as plain text."""
    p = tmp_path / "U"
    p.write_bytes(gzip.compress(b"a 1;\n"))
    utils.write_foam_file(p, utils.read_foam_file(p).replace("1", "2"))
    assert gzip.decompress(p.read_bytes()) == b"a 2;\n"


def test_a_file_that_decompresses_past_the_cap_is_refused(tmp_path):
    """A few kilobytes of gzip can ask for gigabytes of memory."""
    p = tmp_path / "U.gz"
    p.write_bytes(gzip.compress(b"0" * 5000))
    with pytest.raises(OSError, match="decompresses to more than"):
        utils.read_gzip_capped(p, 1000)
    p.write_bytes(gzip.compress(b"a 1;\n"))
    assert utils.read_foam_file(p) == "a 1;\n"
