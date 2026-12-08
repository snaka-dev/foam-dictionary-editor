# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Token:
    kind: str
    text: str
    pos: int


_SINGLE_CHAR_TOKENS = {
    "{": "LBRACE",
    "}": "RBRACE",
    "(": "LPAREN",
    ")": "RPAREN",
    ";": "SEMICOLON",
}


class OpenFoamLexer:
    def __init__(self, text: str):
        self.text = text
        self.pos = 0
        self.length = len(text)

    def tokenize(self) -> list[Token]:
        tokens = []
        while self.pos < self.length:
            ch = self.text[self.pos]

            if ch in " \t":
                tokens.append(self._read_whitespace())
                continue

            if ch == "\n":
                tokens.append(Token("NEWLINE", "\n", self.pos))
                self.pos += 1
                continue

            if ch == "/" and self._peek(1) == "/":
                tokens.append(self._read_line_comment())
                continue

            if ch == "/" and self._peek(1) == "*":
                tokens.append(self._read_block_comment())
                continue

            if ch in _SINGLE_CHAR_TOKENS:
                tokens.append(Token(_SINGLE_CHAR_TOKENS[ch], ch, self.pos))
                self.pos += 1
                continue

            if ch == "#" and self._peek(1) == "{":
                tokens.append(self._read_verbatim())
                continue

            if ch == "#":
                tokens.append(self._read_directive())
                continue

            if ch == '"':
                tokens.append(self._read_string())
                continue

            tokens.append(self._read_word())

        tokens.append(Token("EOF", "", self.pos))
        return tokens

    def _peek(self, offset: int) -> str:
        idx = self.pos + offset
        if idx >= self.length:
            return ""
        return self.text[idx]

    def _read_whitespace(self) -> Token:
        start = self.pos
        while self.pos < self.length and self.text[self.pos] in " \t":
            self.pos += 1
        return Token("WHITESPACE", self.text[start:self.pos], start)

    def _read_line_comment(self) -> Token:
        start = self.pos
        self.pos += 2
        end = self.text.find("\n", self.pos)
        self.pos = end if end != -1 else self.length
        return Token("LINE_COMMENT", self.text[start:self.pos], start)

    def _read_block_comment(self) -> Token:
        start = self.pos
        self.pos += 2
        end = self.text.find("*/", self.pos)
        self.pos = end + 2 if end != -1 else self.length
        return Token("BLOCK_COMMENT", self.text[start:self.pos], start)

    def _read_verbatim(self) -> Token:
        """Read a ``#{ … #}`` block as one VERBATIM token, delimiters included.

        What sits between the delimiters is C++ (``code``, ``codeInclude``, …)
        or an ``#eval`` expression, not dictionary text: its braces, ``;`` and
        quotes mean nothing here. Tokenised as dictionary text, the first ``}``
        closed the enclosing dictionary and the damage ran to the end of the
        file. OpenFOAM ends the block at the first ``#}``, whatever comes
        before it, so a ``#}`` inside a C++ string or comment ends it too.
        Unterminated, the block runs to the end of the text and the parser
        reports the entry it cannot finish.
        """
        start = self.pos
        end = self.text.find("#}", self.pos + 2)
        self.pos = end + 2 if end != -1 else self.length
        return Token("VERBATIM", self.text[start:self.pos], start)

    def _read_directive(self) -> Token:
        start = self.pos
        self.pos += 1
        # Stop at whitespace OR '{' so that '#eval{...}' is split into
        # DIRECTIVE '#eval' + LBRACE + body + RBRACE, letting the parser's
        # depth counter find the correct closing semicolon.
        while self.pos < self.length and not self.text[self.pos].isspace() and self.text[self.pos] != "{":
            self.pos += 1
        return Token("DIRECTIVE", self.text[start:self.pos], start)

    def _read_string(self) -> Token:
        start = self.pos
        self.pos += 1
        end = self.text.find('"', self.pos)
        self.pos = end + 1 if end != -1 else self.length
        return Token("STRING", self.text[start:self.pos], start)

    def _read_word(self) -> Token:
        # Per OpenFOAM syntax, // and /* always start a comment — even mid-word.
        # Quoted strings (handled by _read_string) are the only context where
        # // does not start a comment.
        start = self.pos
        while self.pos < self.length:
            ch = self.text[self.pos]
            # `${...}` is a single token: a braced macro reference, optionally
            # carrying a scope path (`${../_bladeForces}`). Letting the `{` end
            # the word here would leave a bare `$` that the parser reads as an
            # entry key, then fails demanding a `;`. `#eval{...}` is unaffected:
            # a `#` word goes to _read_directive, which splits on `{` on purpose.
            if ch == "{" and self.pos > start and self.text[self.pos - 1] == "$":
                self.pos = self._skip_braced_group(self.pos)
                continue
            if ch in " \t\n{}();" or (ch == "/" and self._peek(1) in "/*"):
                break
            self.pos += 1
        return Token("WORD", self.text[start:self.pos], start)

    def _skip_braced_group(self, pos: int) -> int:
        """Return the index just past the balanced ``{...}`` group at pos.

        An unterminated group runs to the end of the text rather than looping,
        leaving the parser to report the truncated entry.
        """
        depth = 0
        while pos < self.length:
            ch = self.text[pos]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return pos + 1
            pos += 1
        return pos
