# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Commenting an entry out, and bringing one back -- the text half, Qt-free.

A commented-out entry is no entry to the parser: it is kept in the tree as an
``unknown_raw_entry`` whose text is the ``//`` lines, so the row stays where
the entry was and can be restored.
"""
from __future__ import annotations

from foam.nodes import FoamNode


def comment_out(text: str) -> str:
    """*text* with ``// `` before every line that holds something."""
    return "\n".join(
        ("// " + line) if line.strip() else line
        for line in text.rstrip("\n").split("\n")
    )


def uncomment(text: str) -> str:
    """*text* with one leading ``//`` (and the space after it) off every line."""
    lines = []
    for line in text.split("\n"):
        stripped = line.lstrip()
        prefix = line[:len(line) - len(stripped)]
        if stripped.startswith("// "):
            lines.append(prefix + stripped[3:])
        elif stripped.startswith("//"):
            lines.append(prefix + stripped[2:])
        else:
            lines.append(line)
    return "\n".join(lines)


def commented_entry(text: str) -> FoamNode:
    """The node that stands for an entry whose written form is *text*, commented out."""
    commented = comment_out(text)
    # The line breaks that stood before the entry stay what they were, the
    # space before it: left at the head of raw_text, the writer added one more
    # break in front of them and a blank line appeared above every comment.
    body = commented.lstrip("\n")
    node = FoamNode(
        name="", node_type="unknown_raw_entry", value=commented.strip(), modified=False,
    )
    if len(body) < len(commented):
        node.leading_trivia = [commented[:len(commented) - len(body)]]
    # raw_text must end at its last content character -- the writer treats
    # the following newline as the next node's leading_trivia.
    node.raw_text = body
    return node


def keep_off_comment_line(parent: FoamNode, position: int, indent: str) -> None:
    """Start a new line after ``parent.children[position]``, about to become a comment.

    A ``//`` comment runs to the end of its line, so whatever shares the line
    with the entry would become part of the comment: the next entry of
    ``x1 14; x2 6;``, or the closing brace of ``p { solver PCG; }``. The next
    entry -- or, after the last one, the block's closing brace -- is moved to
    a line of its own first. *indent* is the whitespace the next entry gets.
    """
    following = parent.children[position + 1:]
    if following:
        if "\n" not in "".join(following[0].leading_trivia):
            following[0].leading_trivia = ["\n", indent]
    elif parent.closing_trivia and "\n" not in "".join(parent.closing_trivia):
        parent.closing_trivia = ["\n"]


def is_commented_out(node: FoamNode) -> bool:
    """Whether *node* is a comment that Restore from Comment can turn back."""
    if node.node_type != "unknown_raw_entry":
        return False
    raw = node.raw_text or str(node.value or "")
    lines = [line.strip() for line in raw.split("\n") if line.strip()]
    return bool(lines) and all(line.startswith("//") for line in lines)
