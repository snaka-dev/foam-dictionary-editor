# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Variable resolution for OpenFOAM dictionary files.

Provides build_var_map / substitute_vars / eval_foam_expr, shared by
block_mesh_extractor and topo_set_extractor.
"""
from __future__ import annotations

import ast
import math
import re
from collections.abc import Iterator

from foam.nodes import FoamNode

# An `#eval` and its expression, in either spelling: `#eval{ … }` or the
# verbatim `#eval #{ … #}` the OpenCFD tutorials use. The expression is group
# 1 or group 2; `eval_body` picks whichever matched.
EVAL_RE = re.compile(r'#eval\s*(?:#\{(.*?)#\}|\{([^}]+)\})', re.DOTALL)


def eval_body(m: re.Match) -> str:
    """The expression an EVAL_RE match holds, whichever spelling it used."""
    return m.group(1) if m.group(1) is not None else m.group(2)

# The functions and constants an #eval expression may name. OpenFOAM's own
# expression grammar is far larger, but these are the ones that appear in
# dictionaries defining geometry; anything else is rejected rather than
# guessed at, which keeps a typo a silent miss instead of a wrong number.
def _float_pow(base: float, exponent: float) -> float:
    """``base ** exponent`` in floating point, as OpenFOAM's own ``pow`` is.

    Python's integer power is exact and unbounded: ``9**9**9`` asks for a
    number of 370 million digits, and a dictionary holding one froze FoDE the
    moment the case was opened -- on every start, with the session restored. A
    float either has the answer at once or overflows, which the caller treats
    like any other expression it cannot evaluate.
    """
    return float(base) ** float(exponent)


class _PowAsCall(ast.NodeTransformer):
    """Rewrite ``a ** b`` as ``pow(a, b)`` so both spellings share one rule."""

    def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
        self.generic_visit(node)
        if isinstance(node.op, ast.Pow):
            return ast.Call(
                func=ast.Name(id="pow", ctx=ast.Load()), args=[node.left, node.right], keywords=[]
            )
        return node


_EVAL_NAMES: dict[str, object] = {
    "pi": math.pi,
    "round": round,
    "floor": math.floor,
    "ceil": math.ceil,
    "sqrt": math.sqrt,
    "min": min,
    "max": max,
    "mag": abs,
    "abs": abs,
    "pow": _float_pow,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "atan2": math.atan2,
    "exp": math.exp,
    "log": math.log,
    "log10": math.log10,
    "degToRad": math.radians,
    "radToDeg": math.degrees,
}

# The only AST shapes an expression may be built from. Whitelisting the grammar
# rather than the character set is what lets `round(...)` through while still
# refusing attribute access and subscripts structurally -- `().__class__` and
# `__import__("os")` are not patterns to be matched, they are node types that
# never appear here.
_EVAL_NODES: tuple[type[ast.AST], ...] = (
    ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Constant, ast.Load,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.USub, ast.UAdd,
)


def eval_foam_expr(expr: str) -> str | None:
    """Evaluate a numeric arithmetic expression from #eval{...}.

    Returns the float result as a string, or None if the expression is not a
    pure numeric expression over _EVAL_NAMES -- which is also how an unresolved
    $var reference is rejected, since `$x + 1` is a syntax error.
    """
    cleaned = expr.strip()
    if not cleaned:
        return None
    try:
        tree = ast.parse(cleaned, mode="eval")
    except (SyntaxError, ValueError):
        return None
    for node in ast.walk(tree):
        if not isinstance(node, _EVAL_NODES):
            return None
        if isinstance(node, ast.Name) and node.id not in _EVAL_NAMES:
            return None
        if isinstance(node, ast.Constant) and not isinstance(node.value, (int, float)):
            return None
        if isinstance(node, ast.Call) and not isinstance(node.func, ast.Name):
            return None
    tree = ast.fix_missing_locations(_PowAsCall().visit(tree))
    try:
        result = eval(  # noqa: S307
            compile(tree, "<foam-eval>", "eval"), {"__builtins__": {}}, dict(_EVAL_NAMES)
        )
        return str(float(result))
    except Exception:
        return None


_REFERENCE_RE = re.compile(r"\$\{([^{}]*)\}|\$")


def substitute_vars(text: str, var_map: dict[str, str]) -> str:
    """Replace $name and ${name} references with values from var_map.

    A bare ``$name`` takes the longest known name that is not followed by a
    word character, so ``$dz0`` is never read as ``$dz`` and a ``0``.

    One pass over *text*. This used to run two substitutions per known name,
    each a pattern compiled for it: resolving a file's variables asked for
    that once per entry per pass, and a few hundred ``#eval`` entries written
    in reverse order took minutes.
    """
    if not var_map or "$" not in text:
        return text
    lengths = sorted({len(name) for name in var_map}, reverse=True)
    out: list[str] = []
    pos = 0
    for m in _REFERENCE_RE.finditer(text):
        if m.start() < pos:
            continue  # inside a name already taken
        out.append(text[pos:m.start()])
        pos = m.end()
        braced = m.group(1)
        if braced is not None:
            out.append(var_map.get(braced, m.group(0)))
            continue
        for length in lengths:
            name = text[pos:pos + length]
            following = text[pos + length:pos + length + 1]
            if name in var_map and not (following.isalnum() or following == "_"):
                out.append(var_map[name])
                pos += length
                break
        else:
            out.append("$")
    out.append(text[pos:])
    return "".join(out)


def _candidates(
    root: FoamNode,
    skip_keys: frozenset[str],
    var_map: dict[str, str] | None = None,
) -> Iterator[FoamNode]:
    """Yield root's children eligible for variable-map resolution.

    Excludes unnamed children, structural keys (skip_keys), and childless
    (value is None) nodes. When var_map is given, also excludes names
    already resolved in it -- callers pass the same var_map they are
    mutating, so this reflects resolutions made earlier in the same pass.
    """
    for child in root.children:
        if not child.name or child.name in skip_keys or child.value is None:
            continue
        if var_map is not None and child.name in var_map:
            continue
        yield child


def _seed_scoped(
    root: FoamNode, skip_keys: frozenset[str], var_map: dict[str, str]
) -> None:
    """Add the number entries of top-level dictionaries under their scoped
    names, ``$!dict/key`` (Foundation), ``$/dict/key`` (OpenCFD) and
    ``$dict/key`` (``domain { xMin -4; }`` gives ``!domain/xMin``). Literal
    numbers only: a ``$x`` inside a dictionary is looked up from that
    dictionary outwards, which this flat map cannot do, and a wrong value is
    worse than none.
    """
    def walk(node: FoamNode, prefix: str, depth: int) -> None:
        for child in node.children or []:
            if not child.name:
                continue
            scoped = f"{prefix}/{child.name}" if prefix else child.name
            if child.node_type == "dictionary":
                if depth < 4:
                    walk(child, scoped, depth + 1)
            elif prefix and child.node_type in ("scalar", "int"):
                var_map.setdefault(scoped, str(child.value))
                var_map.setdefault("!" + scoped, str(child.value))
                var_map.setdefault("/" + scoped, str(child.value))

    for child in root.children:
        if child.node_type == "dictionary" and child.name and child.name not in skip_keys \
                and child.name != "FoamFile":
            walk(child, child.name, 1)


_RESOLVE_BUDGET = 400_000  # entry visits per kind, over all passes


def build_var_map(
    root: FoamNode,
    skip_keys: frozenset[str] = frozenset(),
) -> dict[str, str]:
    """Collect top-level variable definitions as a substitution map.

    Seeds from direct scalar/int values then iterates macro-resolution and
    #eval-expression passes until stable.  Multiple iterations handle chains
    like ``z1 #eval{$z0+$dz0}; z2 $z1;`` where the macro reference to z1
    cannot be resolved until #eval has run first.

    skip_keys: optional set of structural key names to ignore (e.g. the
    top-level block names in blockMeshDict such as "vertices", "blocks").
    """
    var_map: dict[str, str] = {}

    for child in _candidates(root, skip_keys):
        if child.node_type in ("scalar", "int"):
            var_map[child.name] = str(child.value)
    _seed_scoped(root, skip_keys, var_map)

    # A chain written backwards resolves one entry per pass, so the passes
    # needed can equal the entries -- but a pass visits every entry, and a
    # file of thousands must not cost their square: past the budget, what is
    # still unresolved stays so.
    entries = len(root.children)
    passes = min(entries + 1, max(8, _RESOLVE_BUDGET // max(entries, 1)))
    for _ in range(passes):
        prev_len = len(var_map)

        for child in _candidates(root, skip_keys, var_map):
            if child.node_type == "macro":
                ref = str(child.value).lstrip("$")
                if ref.startswith("{"):
                    ref = ref[1:].rstrip("}")
                if ref in var_map:
                    var_map[child.name] = var_map[ref]

        for child in _candidates(root, skip_keys, var_map):
            if child.node_type not in ("word", "compound", "code"):
                continue
            val_str = str(child.value).strip()
            m = EVAL_RE.match(val_str)
            if not m:
                continue
            result = eval_foam_expr(substitute_vars(eval_body(m), var_map))
            if result is not None:
                var_map[child.name] = result

        for child in _candidates(root, skip_keys, var_map):
            if child.node_type not in ("word", "compound"):
                continue
            val_str = str(child.value).strip()
            if EVAL_RE.match(val_str):
                continue
            substituted = substitute_vars(val_str, var_map)
            result = eval_foam_expr(substituted)
            if result is not None:
                var_map[child.name] = result

        if len(var_map) == prev_len:
            break

    return var_map
