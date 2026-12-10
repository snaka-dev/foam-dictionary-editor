# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Tests for foam/var_resolver: build_var_map, substitute_vars, eval_foam_expr."""
from __future__ import annotations

import pytest

from foam.parser import OpenFoamParser
from foam.var_resolver import build_var_map, eval_foam_expr, substitute_vars


def _root(body: str):
    header = "FoamFile { version 2.0; format ascii; class dictionary; object d; }\n"
    return OpenFoamParser(header + body).parse()


# ── eval_foam_expr ────────────────────────────────────────────────────────────

def test_eval_simple_addition():
    assert eval_foam_expr("1 + 2") == "3.0"


def test_eval_float_division():
    result = eval_foam_expr("1.0 / 4")
    assert pytest.approx(float(result)) == 0.25


def test_eval_negative():
    assert pytest.approx(float(eval_foam_expr("-0.01"))) == -0.01


def test_eval_unresolved_var_returns_none():
    assert eval_foam_expr("$x + 1") is None


def test_eval_empty_returns_none():
    assert eval_foam_expr("") is None


# ── substitute_vars ───────────────────────────────────────────────────────────

def test_substitute_simple():
    assert substitute_vars("$x", {"x": "1.0"}) == "1.0"


def test_substitute_braced():
    assert substitute_vars("${x}", {"x": "2.0"}) == "2.0"


def test_substitute_longest_first():
    result = substitute_vars("$xMin $x", {"x": "1", "xMin": "-0.5"})
    assert result == "-0.5 1"


def test_substitute_no_partial_match():
    result = substitute_vars("$xMin", {"x": "1"})
    assert result == "$xMin"


def test_substitute_empty_map():
    assert substitute_vars("$x", {}) == "$x"


# ── build_var_map ─────────────────────────────────────────────────────────────

def test_scalar_int_collected():
    root = _root("a 1.5;\nb 3;\n")
    vm = build_var_map(root)
    assert vm["a"] == "1.5"
    assert vm["b"] == "3"


def test_macro_reference_resolved():
    root = _root("x 0.1;\ny $x;\n")
    vm = build_var_map(root)
    assert vm["y"] == "0.1"


def test_eval_expression_resolved():
    root = _root("r 0.1;\nrHalf #eval{ $r / 2 };\n")
    vm = build_var_map(root)
    assert pytest.approx(float(vm["rHalf"])) == 0.05


def test_chained_resolution():
    root = _root("a 1.0;\nb #eval{ $a * 2 };\nc $b;\n")
    vm = build_var_map(root)
    assert pytest.approx(float(vm["b"])) == 2.0
    assert pytest.approx(float(vm["c"])) == 2.0


def test_negated_macro_word():
    root = _root("xMax 0.01;\nxMin -$xMax;\n")
    vm = build_var_map(root)
    assert pytest.approx(float(vm["xMin"])) == -0.01


def test_unresolvable_absent():
    root = _root("y $undeclared;\n")
    vm = build_var_map(root)
    assert "y" not in vm


def test_skip_keys_excluded():
    root = _root("vertices ( (0 0 0) );\na 1.0;\n")
    vm = build_var_map(root, skip_keys=frozenset({"vertices"}))
    assert "a" in vm
    assert "vertices" not in vm


def test_dictionary_nodes_not_collected():
    root = _root("subDict { x 1; }\na 2.0;\n")
    vm = build_var_map(root)
    assert "a" in vm
    assert "subDict" not in vm


# ── eval_foam_expr: functions and constants ───────────────────────────────────

@pytest.mark.parametrize("expr,expected", [
    ("round(6.0/0.175)", 34.0),
    ("floor(3.7)", 3.0),
    ("ceil(3.2)", 4.0),
    ("sqrt(2)", 2 ** 0.5),
    ("min(1, 2)", 1.0),
    ("max(1, 2)", 2.0),
    ("mag(-3)", 3.0),
    ("abs(-3)", 3.0),
    ("pow(2, 3)", 8.0),
    ("pi", 3.141592653589793),
    ("degToRad(180)", 3.141592653589793),
    ("radToDeg(0)", 0.0),
    ("2**10", 1024.0),
    ("1e-3 * 5", 0.005),
])
def test_eval_allows_openfoam_functions(expr, expected):
    assert pytest.approx(float(eval_foam_expr(expr))) == expected


@pytest.mark.parametrize("expr", [
    "$x + 1",            # an unresolved macro must still be rejected
    "__import__('os')",
    "open('x')",
    "().__class__",
    "[1, 2][0]",
    "nonsense(",
    "undefinedName",
    "'text'",
    "",
])
def test_eval_rejects_non_numeric_expressions(expr):
    assert eval_foam_expr(expr) is None


def test_build_var_map_resolves_a_function_call():
    """`nX #eval{round($xMax/$CS)}` is the real-world shape this unlocks."""
    root = _root("xMax 0.006;\nCS 0.000175;\nnX #eval{round($xMax/$CS)};\n")
    assert pytest.approx(float(build_var_map(root)["nX"])) == 34.0


# ── a power cannot stall the evaluator ───────────────────────────────────────

class TestPowerIsBounded:
    """Python's integer power is exact and unbounded; `9**9**9` in a dictionary
    froze the application as soon as the case was opened."""

    @pytest.mark.parametrize("expr", ["9**9**9**9", "9**9**9", "pow(9, pow(9, 9))"])
    def test_an_enormous_power_is_given_up_at_once(self, expr):
        import time

        start = time.monotonic()
        assert eval_foam_expr(expr) is None
        assert time.monotonic() - start < 1.0

    @pytest.mark.parametrize(
        "expr, value",
        [("2**3", 8.0), ("pow(2, 10)", 1024.0), ("2**-1", 0.5), ("-2**2", -4.0),
         ("(-8)**2", 64.0), ("10**3 + 1", 1001.0), ("2**0.5", 2 ** 0.5)],
    )
    def test_ordinary_powers_are_unchanged(self, expr, value):
        assert float(eval_foam_expr(expr)) == pytest.approx(value)


def test_build_var_map_eval_verbatim_spelling():
    # The OpenCFD angledDuct tutorials write `x #eval #{ … #};`.
    root = _root("a 6;\nb #eval #{ $a / 2 #};\nc #eval{ $b + 1 };\n")
    var_map = build_var_map(root)
    assert float(var_map["b"]) == 3.0
    assert float(var_map["c"]) == 4.0


def test_scoped_number_entries():
    from foam.parser import OpenFoamParser
    from foam.var_resolver import build_var_map, substitute_vars

    root = OpenFoamParser(
        "domain { xMin -4; inner { n 3; } } x 1; aerofoil { x $x; }"
    ).parse()
    var_map = build_var_map(root)
    assert var_map["!domain/xMin"] == var_map["/domain/xMin"] == var_map["domain/xMin"] == "-4"
    assert var_map["!domain/inner/n"] == "3"
    assert "aerofoil/x" not in var_map  # a macro inside a dictionary is not guessed at
    assert substitute_vars("($!domain/xMin $x)", var_map) == "(-4 1)"


# ── substitute_vars / build_var_map: cost ──

def test_substitute_vars_longest_name_and_braces():
    from foam.var_resolver import substitute_vars

    names = {"dz": "1", "dz0": "2", "a.b": "3"}
    assert substitute_vars("$dz0+$dz+${dz}+$dzx+${a.b}+$a.b+$q $", names) == "2+1+1+$dzx+3+3+$q $"
    assert substitute_vars("no references", names) == "no references"


def test_a_reverse_ordered_eval_chain_resolves_without_stalling():
    """400 of these took minutes: two compiled patterns per name, per entry, per pass."""
    import time

    from foam.parser import OpenFoamParser
    from foam.var_resolver import build_var_map

    n = 300
    text = "".join(f"v{i} #eval{{ $v{i + 1} + 1 }};\n" for i in range(n)) + f"v{n} 1;\n"
    root = OpenFoamParser(text).parse()
    start = time.monotonic()
    resolved = build_var_map(root)
    assert time.monotonic() - start < 10.0
    assert float(resolved["v0"]) == n + 1
