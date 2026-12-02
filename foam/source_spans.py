# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Which lines of a text each node of a tree occupies.

``FoamNode.source_line`` is the line a node had in the text it was *parsed*
from. A tree edit regenerates that text, entries move, and the numbers on the
nodes no longer describe what the editor shows. They cannot simply be
rewritten: the writer reads ``source_line`` to tell a parsed node from one
added in the tree. So the lines of the text on screen are kept beside the
tree, keyed by node identity, and rebuilt whenever that text changes.
"""
from __future__ import annotations

from foam.nodes import FoamNode
from foam.parser import OpenFoamParser, ParseError

# First and last line of a node, 1-based, keyed by ``id(node)``.
Spans = dict[int, tuple[int, int]]

# Locating the entries of a written text costs a parse of it (about a second
# per megabyte). Past this size the caller goes without the locations rather
# than pay that after every tree edit.
MAX_TEXT_CHARS = 512 * 1024


def parsed_spans(root: FoamNode) -> Spans:
    """The spans of a tree against the text it has just been parsed from."""
    spans: Spans = {}
    _collect(root, root, spans)
    return spans


def written_spans(root: FoamNode, text: str) -> Spans | None:
    """The spans of *root*'s nodes in *text*, the tree as the writer wrote it.

    The text is parsed again and the two trees walked side by side. A node
    with no counterpart -- an entry commented out in the tree is a comment
    once written -- gets no span. None when the text is too long to parse
    after every edit, or does not parse at all.
    """
    if len(text) > MAX_TEXT_CHARS:
        return None
    try:
        reparsed = OpenFoamParser(text).parse()
    except ParseError:
        return None
    spans: Spans = {}
    _collect(root, reparsed, spans)
    return spans


def _same_entry(node: FoamNode, located: FoamNode) -> bool:
    # An edit can change a value's type without the tree's own type following
    # (a word edited to "10" reads back as an int), so the name decides. Only
    # a nameless entry -- a directive, a block, a commented-out line -- has
    # nothing but its type to go by.
    if node.name != located.name:
        return False
    return bool(node.name) or node.node_type == located.node_type


def _collect(node: FoamNode, located: FoamNode, spans: Spans) -> None:
    """Give each entry under *node* the lines of its counterpart under *located*."""
    candidates = iter(located.entries)
    candidate = next(candidates, None)
    for child in node.entries:
        if candidate is None:
            return
        if not _same_entry(child, candidate):
            continue
        if candidate.source_line > 0:
            spans[id(child)] = (candidate.source_line, candidate.source_end_line)
        _collect(child, candidate, spans)
        candidate = next(candidates, None)


def deepest_at(node: FoamNode, line: int, spans: Spans) -> FoamNode | None:
    """The innermost entry under *node* whose lines include *line*, or None."""
    for child in node.children:
        first, last = spans.get(id(child), (0, 0))
        if first <= line <= last:
            deeper = deepest_at(child, line, spans)
            return deeper if deeper is not None else child
    return None
