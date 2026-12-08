# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

# The definitive list of node_type values the parser/writer/model recognise.
# This Literal is the single source of truth — mypy flags any code that
# assigns or compares against a value not listed here. See DEVELOPER.md's
# "Node types" section for what each value means and when it's produced.
NodeType = Literal[
    # Leaf value types
    "int", "scalar", "bool", "word", "string", "macro", "compound",
    "vector", "int_list", "scalar_list", "raw_list", "box_pair", "nonuniform_list",
    # A key with no value at all -- `fluxRequired { p; pcorr; }`, `cache { grad(U); }`.
    # The name carries the whole meaning, so there is nothing to edit in the
    # Value column and `_is_value_editable`'s allowlist deliberately omits it.
    "valueless",
    # A value holding a `#{ … #}` block -- the C++ of `code #{ … #};` or an
    # `#eval #{ … #}` expression -- kept exactly as written, line breaks and
    # all. Edited as text in the Editor, so it is not in the Value column's
    # allowlist either.
    "code",
    # Structural types
    "dictionary", "field_value_block", "field_value", "region_block", "region_entry",
    "boundary_block", "boundary_entry", "action_list", "action_entry",
    "named_dict_list", "named_dict_entry",
    "block_list", "block_entry",
    "directive_entry", "macro_entry", "unknown_raw_entry",
]

# Node types where the key column is not editable.
NON_KEY_EDITABLE = frozenset({
    "field_value", "macro_entry", "directive_entry", "unknown_raw_entry", "block_entry",
})

# Node types whose value is a plain string (word/macro/compound/string).
STRING_TYPES = frozenset({"compound", "macro", "string", "word"})

# Lowercase token strings that classify as bool node_type.
BOOL_WORDS = frozenset({"true", "false", "on", "off", "yes", "no"})


@dataclass(eq=False)
class FoamNode:
    name: str
    node_type: NodeType
    # Runtime type depends on node_type (str/int/float/list/dict/None).
    # Dispatch is on node_type, not on value's Python type, so a
    # discriminated union isn't modeled here.
    value: Any = None
    children: list[FoamNode] = field(default_factory=list)
    parent: FoamNode | None = field(default=None, repr=False)

    modified: bool = False

    leading_trivia: list[str] = field(default_factory=list)
    # Only ever set on the root node: the whitespace and comments left over
    # after the last entry (typically OpenFOAM's "// ****" footer banner).
    # Every other node's trailing whitespace is the *next* node's
    # leading_trivia -- see DEVELOPER.md's "Trivia ownership" section.
    trailing_trivia: list[str] = field(default_factory=list)
    # On a block (a dictionary or a parenthesised list of entries): what stood
    # between its last entry and its closing brace. No child owns it, and a
    # block the writer regenerates used to come back without the comments
    # there -- typically a run of commented-out entries at the end.
    closing_trivia: list[str] = field(default_factory=list)
    inline_comment: str = ""
    raw_text: str = ""

    # 1-based line numbers in the original source (0 = unknown / not yet set).
    source_line: int = 0
    source_end_line: int = 0

    # Identity, not content: ``eq=False`` above keeps ``==`` from comparing
    # field by field, and this keeps a node usable as a dict key. A generated
    # ``__eq__`` walked ``parent`` too, so two look-alike siblings -- topoSet
    # actions naming the same set -- compared each other's parents forever,
    # and ``siblings.index(node)`` in the tree model crashed FoDE on opening
    # such a file. "Is this the same node?" is the only question asked of it.
    __hash__ = object.__hash__

    # ── parsed, or made in the tree? Two questions, not one ──────────────────
    #
    # ``source_line`` says where a node stood in the text it was parsed from;
    # ``raw_text`` is how the source spelled it. They part company when a node
    # is copied: a duplicate or a pasted entry no longer stands where it was
    # parsed (the tree model drops its lines on insert), but it keeps its
    # spelling, so it keeps its terminator and its value column.

    @property
    def stands_where_parsed(self) -> bool:
        """Whether this node is still at the place in the text it was parsed at."""
        return self.source_line > 0

    @property
    def has_source_text(self) -> bool:
        """Whether the source's own spelling of this node is known."""
        return bool(self.raw_text)

    def forget_position(self) -> None:
        """This node is being put somewhere it was not parsed."""
        self.source_line = self.source_end_line = 0

    def forget_source_text(self) -> None:
        """Have the writer regenerate this node whole, whatever it held before."""
        self.raw_text = ""

    @property
    def entries(self) -> list[FoamNode]:
        """The nodes the tree shows under this one.

        ``children``, except for a ``field_value_block``, whose items live in
        ``value``. A tree walker that reads ``children`` alone silently skips
        setFields' values; this is the one place that knows.
        """
        if self.node_type == "field_value_block":
            items = self.value if isinstance(self.value, list) else []
            return [item for item in items if isinstance(item, FoamNode)]
        return self.children

    def add_child(self, child: FoamNode) -> None:
        child.parent = self
        self.children.append(child)
