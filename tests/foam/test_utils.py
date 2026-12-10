# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
import pytest

from foam.utils import (
    format_embedded_value,
    format_scalar,
    is_int,
    is_large_non_foam_file,
    is_log_filename,
    is_number,
    is_script_path,
    is_script_text,
    parse_box_pair,
    resolve_optionally_gzipped,
)


class TestIsLogFilename:
    def test_run_log_detected(self):
        assert is_log_filename("log.blockMesh")
        assert is_log_filename("log.snappyHexMesh")

    def test_dictionary_not_flagged(self):
        assert not is_log_filename("blockMeshDict")

    def test_other_log_spellings_not_flagged(self):
        assert not is_log_filename("mylog.txt")
        assert not is_log_filename("blockMesh.log")


class TestIsScriptText:
    def test_shebang_detected(self):
        assert is_script_text("#!/bin/sh\ncd ${0%/*} || exit 1\n")

    def test_foam_dictionary_not_flagged(self):
        assert not is_script_text("FoamFile\n{\n    version 2.0;\n}\n")

    def test_comment_not_flagged(self):
        assert not is_script_text("// comment\napplication interFoam;\n")

    def test_empty_text_not_flagged(self):
        assert not is_script_text("")


class TestIsScriptPath:
    def test_script_file_detected(self, tmp_path):
        p = tmp_path / "Allrun"
        p.write_text("#!/bin/sh\n", encoding="utf-8")
        assert is_script_path(p)

    def test_dictionary_file_not_flagged(self, tmp_path):
        p = tmp_path / "controlDict"
        p.write_text("application interFoam;\n", encoding="utf-8")
        assert not is_script_path(p)

    def test_missing_file_returns_false(self, tmp_path):
        assert not is_script_path(tmp_path / "nope")


class TestIsLargeNonFoamFile:
    def test_small_file_no_header_not_flagged(self, tmp_path):
        f = tmp_path / "custom_dict"
        f.write_bytes(b"someKey 1;\n")
        flag, size = is_large_non_foam_file(f)
        assert flag is False
        assert size == f.stat().st_size

    def test_large_file_with_foam_header_not_flagged(self, tmp_path):
        f = tmp_path / "U"
        content = b"FoamFile\n{\n    version 2.0;\n}\n" + b"x " * 60_000
        f.write_bytes(content)
        flag, size = is_large_non_foam_file(f)
        assert flag is False
        assert size == len(content)

    def test_large_file_without_foam_header_flagged(self, tmp_path):
        f = tmp_path / "log.simpleFoam"
        content = b"Starting simpleFoam\n" + b"residual 0.001\n" * 8_000
        f.write_bytes(content)
        assert len(content) > 100 * 1024
        flag, size = is_large_non_foam_file(f)
        assert flag is True
        assert size == len(content)

    def test_missing_file_returns_false_zero(self, tmp_path):
        flag, size = is_large_non_foam_file(tmp_path / "nonexistent")
        assert flag is False
        assert size == 0

    def test_foam_header_anywhere_in_sniff_window_not_flagged(self, tmp_path):
        f = tmp_path / "dict_with_comment"
        content = b"// comment\nFoamFile\n{\n}\n" + b"y " * 60_000
        f.write_bytes(content)
        flag, _ = is_large_non_foam_file(f)
        assert flag is False


class TestIsInt:
    def test_positive(self):
        assert is_int("1") is True

    def test_zero(self):
        assert is_int("0") is True

    def test_negative(self):
        assert is_int("-5") is True

    def test_float_rejected(self):
        assert is_int("1.0") is False

    def test_scientific_lower_rejected(self):
        assert is_int("1e3") is False

    def test_scientific_upper_rejected(self):
        assert is_int("1E3") is False

    def test_word_rejected(self):
        assert is_int("abc") is False

    def test_empty_rejected(self):
        assert is_int("") is False


class TestIsNumber:
    def test_integer_string(self):
        assert is_number("1") is True

    def test_float_string(self):
        assert is_number("1.0") is True

    def test_negative_float(self):
        assert is_number("-2.5") is True

    def test_scientific_notation(self):
        assert is_number("1e-3") is True

    def test_word_rejected(self):
        assert is_number("abc") is False

    def test_empty_rejected(self):
        assert is_number("") is False


class TestFormatScalar:
    def test_int_value(self):
        assert format_scalar(1) == "1"

    def test_negative_int(self):
        assert format_scalar(-3) == "-3"

    def test_float_that_is_integer(self):
        assert format_scalar(2.0) == "2"

    def test_large_whole_float_keeps_exponent(self):
        # minVol -1e30 in meshQualityDict used to show and save as a 31-digit number.
        assert format_scalar(-1e30) == "-1e+30"
        assert format_scalar(1e300) == "1e+300"
        assert format_scalar(1e14) == "100000000000000"

    def test_float_non_integer(self):
        result = format_scalar(1.5)
        assert float(result) == pytest.approx(1.5)

    def test_string_passthrough(self):
        assert format_scalar("word") == "word"

    def test_high_precision_roundtrip(self):
        val = 1.23456789012345
        assert float(format_scalar(val)) == pytest.approx(val, rel=1e-10)


class TestParseBoxPair:
    def test_unit_box(self):
        assert parse_box_pair("(0 0 0) (1 1 1)") == [[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]]

    def test_negative_values(self):
        assert parse_box_pair("(-1.0 -2.0 -3.0) (1.0 2.0 3.0)") == [
            [-1.0, -2.0, -3.0],
            [1.0, 2.0, 3.0],
        ]

    def test_extra_whitespace(self):
        assert parse_box_pair("  ( 0 0 0 )  ( 1 1 1 )  ") == [
            [0.0, 0.0, 0.0],
            [1.0, 1.0, 1.0],
        ]

    def test_single_vector_returns_none(self):
        assert parse_box_pair("(0 0 0)") is None

    def test_missing_closing_paren_returns_none(self):
        assert parse_box_pair("(0 0 0) (1 1 1") is None

    def test_wrong_vector_length_returns_none(self):
        assert parse_box_pair("(0 0) (1 1 1)") is None

    def test_non_numeric_returns_none(self):
        assert parse_box_pair("(a b c) (1 1 1)") is None

    def test_empty_string_returns_none(self):
        assert parse_box_pair("") is None

    def test_no_parens_returns_none(self):
        assert parse_box_pair("0 0 0 1 1 1") is None


class TestResolveOptionallyGzipped:
    def test_resolve_optionally_gzipped_exact(self, tmp_path):
        p = tmp_path / "motorBike.obj"
        p.write_bytes(b"data")
        assert resolve_optionally_gzipped(p) == p

    def test_resolve_optionally_gzipped_gz_sibling(self, tmp_path):
        p = tmp_path / "motorBike.obj"
        gz = tmp_path / "motorBike.obj.gz"
        gz.write_bytes(b"data")
        assert resolve_optionally_gzipped(p) == gz

    def test_resolve_optionally_gzipped_gz_query_exact(self, tmp_path):
        gz = tmp_path / "motorBike.obj.gz"
        gz.write_bytes(b"data")
        assert resolve_optionally_gzipped(gz) == gz

    def test_resolve_optionally_gzipped_gz_falls_back_to_plain(self, tmp_path):
        p = tmp_path / "motorBike.obj"
        p.write_bytes(b"data")
        gz = tmp_path / "motorBike.obj.gz"
        assert resolve_optionally_gzipped(gz) == p

    def test_resolve_optionally_gzipped_missing(self, tmp_path):
        assert resolve_optionally_gzipped(tmp_path / "nope.obj") is None


class TestFormatEmbeddedValue:
    def test_vector(self):
        assert format_embedded_value("vector", [1.0, 2.0, 3.0], None) == "(1 2 3)"

    def test_int_list(self):
        assert format_embedded_value("int_list", [1, 2, 3], None) == "(1 2 3)"

    def test_scalar_list(self):
        result = format_embedded_value("scalar_list", [1.5, 2.0], None)
        assert result.startswith("(") and result.endswith(")")
        assert "1.5" in result and "2" in result

    def test_raw_list_with_parens(self):
        assert format_embedded_value("raw_list", None, "(a b c)") == "(a b c)"

    def test_raw_list_without_parens_adds_them(self):
        assert format_embedded_value("raw_list", None, "a b c") == "(a b c)"

    def test_raw_list_falls_back_to_value_when_no_raw(self):
        result = format_embedded_value("raw_list", "x y", None)
        assert "x y" in result

    def test_int_type(self):
        assert format_embedded_value("int", 5, None) == "5"

    def test_scalar_type(self):
        assert float(format_embedded_value("scalar", 1.5, None)) == pytest.approx(1.5)

    def test_unknown_type_uses_raw_value(self):
        assert format_embedded_value("word", "parsed", "raw") == "raw"

    def test_unknown_type_falls_back_to_value_when_no_raw(self):
        assert format_embedded_value("word", "parsed", None) == "parsed"


# ── format_scalar: a number the file gave reads back as itself ──

def test_format_scalar_keeps_digits_past_the_short_form():
    from foam.utils import format_scalar

    for text in ("0.3333333333333333", "1.2345678901234567e-05", "123456789.12345678"):
        value = float(text)
        assert float(format_scalar(value)) == value


def test_format_scalar_stays_short_when_short_is_exact():
    from foam.utils import format_scalar

    assert format_scalar(0.1) == "0.1"
    assert format_scalar(1e-05) == "1e-05"
    assert format_scalar(2.0) == "2"
    assert format_scalar(float("nan")) == "nan"


def test_format_scalar_drops_arithmetic_noise_from_a_computed_value():
    from foam.utils import format_scalar

    assert format_scalar(0.1 + 0.2, computed=True) == "0.3"
    assert format_scalar(0.1 + 0.2) == "0.30000000000000004"


# ── compile_case_pattern: a pattern from a case file must not hang the matcher ──

@pytest.mark.parametrize("text", [
    ".*", "wall.*", "(inlet|outlet)", "(left|right)Wall.*", "patch[0-9]+", "proc.*_[0-9]{1,3}",
    "(inlet|outlet)(Upper|Lower)?",
])
def test_compile_case_pattern_accepts_what_cases_write(text):
    from foam.utils import compile_case_pattern

    assert compile_case_pattern(text) is not None


@pytest.mark.parametrize("text", [
    "(a+)+b", "(a*)*b", "(a|aa)+b", "((a+)x?)+b", "(?:a+){2,}b", "(", "a" * 2000,
])
def test_compile_case_pattern_refuses_what_backtracks_without_end(text):
    from foam.utils import compile_case_pattern

    assert compile_case_pattern(text) is None


def test_case_pattern_sites_return_at_once_on_a_hostile_key():
    import time

    from foam.extrude_preview import _name_matcher
    from foam.snappy_hex_mesh_extractor import _match_name

    name = "a" * 40
    start = time.monotonic()
    assert _match_name('"(a+)+b"', [name]) is None
    assert _name_matcher("(a+)+b")(name) is False
    assert time.monotonic() - start < 1.0
