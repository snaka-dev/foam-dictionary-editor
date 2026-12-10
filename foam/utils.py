# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

import bisect
import codecs
import gzip
import os
import re
import stat
import tempfile
import zlib
from pathlib import Path

try:  # the parser behind re.compile: re._parser since 3.11, sre_parse before
    from re import _parser as _regex_parser  # type: ignore[attr-defined]
except ImportError:  # pragma: no cover
    import sre_parse as _regex_parser

from foam.nodes import FoamNode, NodeType

SCALAR_FORMAT_PRECISION = 12
_WHOLE_NUMBER_LIMIT = 1e15

_LARGE_FILE_BYTES = 100 * 1024  # 100 KB
_FOAM_SNIFF_BYTES = 512

# blockMeshDict `blocks ( … );` shape keywords the parser explodes into a
# block_list/block_entry tree (foam/parser.py's _scan_block_segments). Only
# "hex" is included: foam/block_mesh_extractor.py's _parse_hex_blocks only
# understands hex blocks, so any other shape word would desynchronise a
# tree-row index from the 3-D viewer's block index. Shared with
# foam/value_parse.py's block_entry validation.
BLOCK_SHAPE_WORDS = frozenset({"hex"})

# blockMesh accepts an optional `name <blockName>` prefix before the shape
# word (`name sideBlock hex ( … ) …`), used by the projected-geometry cases.
BLOCK_NAME_KEYWORD = "name"


def is_large_non_foam_file(path: str | Path) -> tuple[bool, int]:
    """Return (True, size_bytes) when a file is too large to be a custom dict
    without a FoamFile header — i.e. it is probably a log or output file.

    Small files (< 100 KB) always return (False, size) so that custom solver
    dictionaries without a FoamFile block are still parsed normally.
    Large files without a 'FoamFile' token in the first 512 bytes are skipped.
    """
    p = Path(path)
    try:
        size = p.stat().st_size
    except OSError:
        return False, 0
    if size < _LARGE_FILE_BYTES:
        return False, size
    try:
        if is_gzip_file(p):
            # The compressed bytes say nothing; sniff the decompressed head.
            with gzip.open(p, "rb") as f:
                header = f.read(_FOAM_SNIFF_BYTES)
        else:
            with open(p, "rb") as f:
                header = f.read(_FOAM_SNIFF_BYTES)
        return b"FoamFile" not in header, size
    except (EOFError, zlib.error):
        return False, size
    except OSError:
        return False, size


def is_script_text(text: str) -> bool:
    """Return True when text is a shell/interpreter script (shebang line)."""
    return text.startswith("#!")


def is_log_filename(name: str) -> bool:
    """Return True for solver/utility run logs by the ``log.<app>`` convention."""
    return name.startswith("log.")


def is_text_only(text: str, path: str | None) -> bool:
    """Return True when a loaded buffer should be treated as text-only.

    Covers both cases that get no dictionary tree: a shell script (sniffed
    from ``text``'s shebang) or a ``log.*`` run log (sniffed from ``path``'s
    filename). ``path`` may be None (e.g. no file is current yet), in which
    case only the script check applies.
    """
    return is_script_text(text) or (path is not None and is_log_filename(Path(path).name))


def is_script_path(path: str | Path) -> bool:
    """Return True when the file at path starts with a shebang (``#!``)."""
    try:
        with open(path, "rb") as f:
            return f.read(2) == b"#!"
    except OSError:
        return False


_GZIP_MAGIC = b"\x1f\x8b"


def is_gzip_file(path: str | Path) -> bool:
    """True when the file starts with the gzip magic bytes, whatever its name."""
    try:
        with open(path, "rb") as f:
            return f.read(2) == _GZIP_MAGIC
    except OSError:
        return False


# The most a compressed file may decompress to. gzip packs repeated bytes
# about a thousand to one, so a file of a few hundred kilobytes can ask for
# gigabytes of memory; nothing FoDE can usefully show as text is this large.
MAX_DECOMPRESSED_BYTES = 256 * 1024 * 1024


def read_gzip_capped(path: str | Path, limit: int = MAX_DECOMPRESSED_BYTES) -> bytes:
    """The decompressed content of gzip file *path*; ``OSError`` past *limit*."""
    with gzip.open(path, "rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise OSError(
            f"{path}: decompresses to more than {limit // (1024 * 1024)} MB; not read"
        )
    return data


def read_foam_file(path: str | Path) -> str:
    """Read a file as text, trying UTF-8 then falling back to latin-1.

    OpenFOAM files are nominally ASCII/UTF-8, but some Windows-generated
    cases contain non-UTF-8 bytes in comments or string values.  latin-1
    can decode any byte sequence without data loss.

    A gzip-compressed file (``0/U.gz`` under ``writeCompression on``) is
    decompressed transparently, recognised by its magic bytes rather than its
    name; ``write_foam_file`` compresses it again on the way out. Reading one
    as plain text used to show the compressed bytes, and saving them destroyed
    the file. A damaged archive raises ``OSError``, like an unreadable file.
    """
    p = Path(path)
    if is_gzip_file(p):
        try:
            data = read_gzip_capped(p)
        except (EOFError, zlib.error, gzip.BadGzipFile) as e:
            raise OSError(f"{p}: not a readable gzip file ({e})") from e
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
        # The same newline translation read_text applies to a plain file.
        return text.replace("\r\n", "\n").replace("\r", "\n")
    try:
        return p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return p.read_text(encoding="latin-1")


def _read_bytes(path: Path, limit: int | None = None) -> bytes:
    """The file's content, decompressed when it is gzip; at most *limit* bytes."""
    if is_gzip_file(path):
        if limit is None:
            return read_gzip_capped(path)
        with gzip.open(path, "rb") as f:
            return f.read(limit)
    with open(path, "rb") as f:
        return f.read() if limit is None else f.read(limit)


def _is_clean_text(data: bytes) -> bool:
    """True when *data* survives being read as text, edited and written back.

    UTF-8, and no control character other than tab, newline and a carriage
    return that belongs to a CRLF pair: the editor widget and the newline
    translation of a text read both change anything else.
    """
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    stripped = data.replace(b"\r\n", b"\n")
    return not any(b < 0x20 and b not in (0x09, 0x0A) for b in stripped) and 0x7F not in stripped


_BINARY_FORMAT_RE = re.compile(rb"\bformat\s+binary\s*;")
_BINARY_HEADER_BYTES = 2048
_BINARY_SCAN_BYTES = 1024 * 1024


def is_binary_foam_file(path: str | Path) -> bool:
    """True for a field or mesh file whose data are raw bytes, not text.

    ``FoamFile { format binary; }`` declares it; the data decide. A case run
    with ``writeFormat binary`` also writes files whose content is all text (a
    ``uniform`` field), and those edit safely, so the header alone is not
    enough. A file that does hold raw bytes must never be saved from a text
    buffer: read as text its bytes are translated (newlines, the fallback
    encoding, the editor widget's own substitutions) and one save destroys the
    numbers. The first megabyte is examined, which a binary list fills with
    raw bytes long before; an unreadable file is not binary.
    """
    try:
        data = _read_bytes(Path(path), _BINARY_SCAN_BYTES)
    except (OSError, EOFError, zlib.error):
        return False
    return _is_binary_foam_data(data)


def _is_binary_foam_data(data: bytes) -> bool:
    if not _BINARY_FORMAT_RE.search(data[:_BINARY_HEADER_BYTES]):
        return False
    if len(data) == _BINARY_SCAN_BYTES:
        # The cut can fall inside a multi-byte character; drop the ragged end.
        data = data[: data.rfind(b"\n") + 1]
    return not _is_clean_text(data)


def _encode_as_utf8(error: UnicodeError) -> tuple[bytes, int]:
    if not isinstance(error, UnicodeEncodeError):
        raise error
    return error.object[error.start:error.end].encode("utf-8"), error.end


# For str.encode(errors=...): a character the encoding cannot hold is written
# as UTF-8 instead of failing the whole text.
_KEEP_BYTES = "fode-keep-bytes"
codecs.register_error(_KEEP_BYTES, _encode_as_utf8)


def holds_raw_bytes(path: str | Path) -> bool:
    """True for a file a text buffer cannot carry: binary data of any kind.

    A binary field file (``is_binary_foam_file``), or any other file with a
    NUL byte in its first megabyte -- a binary STL listed as an extra file.
    Read as text, such a file is changed by the read itself (newline
    translation, the editor widget), so even an unedited save rewrites it.
    """
    try:
        data = _read_bytes(Path(path), _BINARY_SCAN_BYTES)
    except (OSError, EOFError, zlib.error):
        return False
    return b"\0" in data or _is_binary_foam_data(data)


def disk_text_format(path: str | Path) -> tuple[str, str]:
    """``(encoding, newline)`` of the text file at *path* as it is on disk.

    ``("utf-8", "\n")`` for a file that does not exist or cannot be read.
    ``latin-1`` is ``read_foam_file``'s fallback for bytes that are not UTF-8
    (a Shift-JIS comment, say); it maps every byte to one character, so
    encoding with it again writes the same bytes back. CRLF only when every
    line ends that way -- a file of mixed endings was already read as LF.
    """
    try:
        data = _read_bytes(Path(path))
    except (OSError, EOFError, zlib.error):
        return "utf-8", "\n"
    try:
        data.decode("utf-8")
        encoding = "utf-8"
    except UnicodeDecodeError:
        encoding = "latin-1"
    crlf = data.count(b"\r\n")
    newline = "\r\n" if crlf and crlf == data.count(b"\n") else "\n"
    return encoding, newline


def write_foam_file(
    path: str | Path,
    text: str,
    *,
    compress: bool | None = None,
    exclusive: bool = False,
    like: str | Path | None = None,
) -> None:
    """Write *text* to *path*, gzip-compressed when the name ends in ``.gz``.

    Every path that writes a buffer back goes through here, so a compressed
    file stays compressed. The name decides by default, as it does for
    OpenFOAM, which picks the gzip stream by the ``.gz`` suffix; *compress*
    overrides it for a name that does not say (a backup ``U.gz.bak_…`` keeps
    its source's format, so renaming it back restores a real ``U.gz``).

    The encoding and line endings are those of the file being replaced (see
    ``disk_text_format``), or of *like* for a new file made from another (a
    backup, a duplicate): a save used to turn every non-UTF-8 byte into two
    and every CRLF into LF. Characters the old encoding cannot hold -- typed
    into a file read as latin-1 -- are written as UTF-8, each on its own: the
    bytes the file already had stay as they are. (Writing the whole text as
    UTF-8 instead encoded every one of those bytes a second time.)

    *exclusive* creates the file and fails with ``FileExistsError`` if any
    entry already has the name -- a dangling symlink included, which a plain
    write would follow and create wherever it points. Every path that makes
    a new file in a case passes it (see ``services/case_paths.py``).

    A replacing write cannot leave a truncated file and nothing else: see
    ``_replace_bytes``. A symlinked target is written through to where it
    points, as before.
    """
    p = Path(path)
    if compress is None:
        # The name, as OpenFOAM decides -- or what the file already is: a
        # compressed file under a name without .gz is read by its magic
        # bytes, and was then saved back as plain text.
        compress = p.name.endswith(".gz") or (not exclusive and is_gzip_file(p))
    encoding, newline = disk_text_format(like if like is not None else p)
    if newline != "\n":
        text = text.replace("\r\n", "\n").replace("\n", newline)
    raw = text.encode(encoding, errors=_KEEP_BYTES)
    data = gzip.compress(raw) if compress else raw
    if exclusive:
        with open(p, "xb") as f:
            f.write(data)
    else:
        _replace_bytes(p, data)


def _replace_bytes(path: Path, data: bytes) -> None:
    """Replace *path*'s content with *data* without ever holding neither.

    The new bytes are first written, whole, to a temporary file beside the
    target; only then is the target rewritten **in place**, and the temporary
    file removed. In place, not renamed over, because a running solver with
    ``fileModificationChecking inotify`` watches the inode and would never see
    a renamed-in file -- editing a dictionary under a running solver is
    ordinary use. What the temporary file buys: a full disk fails before the
    target is touched, a failed rewrite is completed by renaming the copy in
    (the inode is then the lesser loss), and a kill part-way leaves the whole
    new content beside the truncated file.
    """
    target = Path(os.path.realpath(path))
    try:
        mode: int | None = stat.S_IMODE(os.stat(target).st_mode)
    except OSError:
        mode = None
    try:
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    except OSError:
        # No file can be made beside it (a read-only directory holding a
        # writable file): there is only the plain write.
        with open(target, "wb") as f:
            f.write(data)
        return
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    except BaseException:
        _unlink_quietly(tmp)
        raise
    try:
        with open(target, "wb") as f:
            f.write(data)
    except PermissionError:
        # Not ours to write: renaming the copy in would get round the file's
        # own permissions.
        _unlink_quietly(tmp)
        raise
    except OSError:
        os.chmod(tmp, mode if mode is not None else 0o666 & ~_umask())
        os.replace(tmp, target)
        return
    _unlink_quietly(tmp)


def _unlink_quietly(path: str) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


def _umask() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return mask


def plain_name(name: str) -> str:
    """*name* without a ``.gz`` suffix: the name a file is known by.

    With ``writeCompression on`` OpenFOAM writes ``U.gz`` where another copy
    of the same file is a plain ``U``, so the two are compared under this.
    """
    return name.removesuffix(".gz")


def resolve_optionally_gzipped(path: Path) -> Path | None:
    """Return the on-disk file for a surface reference, transparent to gzip.

    OpenFOAM resolves a referenced file to a ``.gz`` sibling when the plain
    name is absent (and vice versa for a name that already ends in ``.gz``).
    Returns the actual existing path, or None when neither form exists.
    """
    if path.is_file():
        return path
    gz = path.parent / (path.name + ".gz")
    if gz.is_file():
        return gz
    if path.suffix == ".gz":
        stripped = path.parent / path.name[:-3]
        if stripped.is_file():
            return stripped
    return None


def is_int(text: str) -> bool:
    # "1.0" and "1e3" are intentionally treated as non-integer
    try:
        int(text)
        return "." not in text and "e" not in text.lower()
    except ValueError:
        return False


def is_number(text: str) -> bool:
    try:
        float(text)
        return True
    except ValueError:
        return False


_MAX_CASE_PATTERN_CHARS = 1000


def _repeats_inside(items, inside_repeat: bool) -> bool:
    """Whether a parsed pattern nests an open-ended repeat in another, or
    puts alternatives inside one -- the two shapes that backtrack without end."""
    for op, arg in items:
        name = str(op)
        if name in {"MAX_REPEAT", "MIN_REPEAT", "POSSESSIVE_REPEAT"}:
            low, high, body = arg
            open_ended = int(high) > 100  # MAXREPEAT, or a count that acts like it
            if open_ended and inside_repeat:
                return True
            if _repeats_inside(body, inside_repeat or open_ended):
                return True
        elif name == "BRANCH":
            if inside_repeat:
                return True
            if any(_repeats_inside(branch, inside_repeat) for branch in arg[1]):
                return True
        elif name in {"SUBPATTERN", "ATOMIC_GROUP"}:
            if _repeats_inside(arg[-1], inside_repeat):
                return True
        elif name in {"ASSERT", "ASSERT_NOT"}:
            if _repeats_inside(arg[1], inside_repeat):
                return True
        elif name == "GROUPREF_EXISTS":
            if any(part is not None and _repeats_inside(part, inside_repeat) for part in arg[1:]):
                return True
    return False


def compile_case_pattern(text: str) -> re.Pattern[str] | None:
    """Compile a regular expression a case file wrote (a quoted key, a
    ``"wall.*"`` patch name), or None when it cannot be used.

    Python's matcher has no time limit, and a dictionary from someone else
    can hold ``"(a+)+b"``: matched against one long name it never returns,
    and FoDE with it. So a pattern that repeats a repeat, or repeats a choice,
    is not run -- it is treated as one FoDE cannot read, the same as a pattern
    with a syntax error. The patterns cases really use (``".*"``,
    ``"(inlet|outlet)"``, ``"wall.*"``) have neither shape.
    """
    if len(text) > _MAX_CASE_PATTERN_CHARS:
        return None
    try:
        parsed = _regex_parser.parse(text)
        if _repeats_inside(parsed, False):
            return None
        return re.compile(text)
    except (re.error, RecursionError, OverflowError):
        return None


def format_scalar(value, *, computed: bool = False) -> str:
    """Write a number as text.

    A float the file gave is written so that it reads back as the same
    number: in ``SCALAR_FORMAT_PRECISION`` digits when those are enough, in
    full otherwise. Everything used to be cut to those digits, so editing one
    component of ``(0.3333333333333333 0 0)`` shortened the others too, and a
    coordinate pasted from a script lost its last digits to an unrelated edit.

    *computed* is for a value FoDE worked out itself (a table cell divided by
    ``scale``): there the digits past the precision are arithmetic noise --
    ``0.30000000000000004`` -- and are dropped.
    """
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        # A whole number prints without its ".0", but only while it is short:
        # past 1e15 the float is no longer the integer its digits would claim,
        # and ``str(int(-1e30))`` is a 31-digit number nobody typed.
        if value.is_integer() and abs(value) < _WHOLE_NUMBER_LIMIT:
            return str(int(value))
        short = f"{value:.{SCALAR_FORMAT_PRECISION}g}"
        if computed or float(short) == value or value != value:
            return short
        return repr(value)
    return str(value)


def parse_box_pair(text: str) -> list[list[float]] | None:
    """Parse '(x y z) (x y z)' into two float vectors, or return None on failure.

    The splitting is `split_block_entry_tokens`, which was already doing the same
    depth-counting scan a few functions down. It is more permissive than this needs --
    it also yields bare words as tokens -- but the `startswith("(")` test below rejects
    those anyway, so the two agree on every input (checked differentially over a fuzzed
    corpus when the hand-rolled scanner here was removed).
    """
    parts = split_block_entry_tokens(text)
    if len(parts) != 2:
        return None
    vectors = []
    for part in parts:
        if not (part.startswith("(") and part.endswith(")")):
            return None
        items = part[1:-1].strip().split()
        if len(items) != 3 or not all(is_number(x) for x in items):
            return None
        vectors.append([float(x) for x in items])
    return vectors


def classify_parenthesized_value(text: str) -> tuple[NodeType, object]:
    """Classify '(...)' text into (node_type, value). text must already be stripped."""
    inner = text[1:-1].strip()
    if not inner:
        return "raw_list", ""
    items = inner.split()
    if len(items) == 3 and all(is_number(x) for x in items):
        return "vector", [float(x) for x in items]
    if all(is_int(x) for x in items):
        return "int_list", [int(x) for x in items]
    if all(is_number(x) for x in items):
        return "scalar_list", [float(x) for x in items]
    return "raw_list", inner


def classify_simple_value(text: str) -> tuple[NodeType, object]:
    """Classify a normalised scalar/vector/list value text into (node_type, value)."""
    text = text.strip()
    if text.startswith("(") and text.endswith(")"):
        return classify_parenthesized_value(text)
    if is_int(text):
        return "int", int(text)
    if is_number(text):
        return "scalar", float(text)
    return "word", text


def summarize_nonuniform_list(value: object) -> str:
    """Summarise a ``nonuniform_list`` value as ``nonuniform List<T> (N values)``.

    The parser keeps the whole list (thousands of numbers for a field written by
    a solver or postProcess) as one string; every display site shows this
    summary instead. Shared by model/tree_model.py and the boundary table.
    """
    parts = str(value).split(None, 3)
    list_type = parts[1] if len(parts) > 1 else "List"
    count_str = parts[2] if len(parts) > 2 and parts[2] != "(" else "?"
    return f"nonuniform {list_type} ({count_str} values)"


def format_leaf_value(node_type: NodeType, value) -> str:
    """Format a leaf node's value as it appears in the dictionary source.

    Shared by foam/writer.py (serialisation) and model/tree_model.py (Value
    column display) so the two cannot drift for the common leaf types.
    Structural and display-only types (dictionary, field_value, the
    nonuniform_list summary, …) are handled by the callers.
    """
    if node_type in {"vector", "scalar_list"}:
        return "(" + " ".join(format_scalar(x) for x in value) + ")"
    if node_type == "box_pair":
        p1, p2 = value
        return (
            "(" + " ".join(format_scalar(x) for x in p1) + ") "
            "(" + " ".join(format_scalar(x) for x in p2) + ")"
        )
    if node_type == "int_list":
        return "(" + " ".join(str(x) for x in value) + ")"
    if node_type == "raw_list":
        return "(" + str(value) + ")"
    if node_type == "scalar":
        return format_scalar(value)
    return "" if value is None else str(value)


def split_block_entry_tokens(text: str) -> list[str]:
    """Split a normalised block_entry value into top-level tokens.

    Each bare word (e.g. ``hex``, a zone name, a grading keyword, a ``$macro``
    tail) is one token; each parenthesised group (e.g. ``(0 1 2 3 4 5 6 7)``)
    is one token including its own parentheses, with nested parens kept
    intact. Shared by foam/value_parse.py's block_entry validation and
    model/tree_model.py's block_entry tooltip, so both read the same
    shape/vertices/zone/cells/grading positions off the same split.
    """
    tokens: list[str] = []
    i, n = 0, len(text)
    while i < n:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            break
        if text[i] == "(":
            start, depth = i, 0
            while i < n:
                if text[i] == "(":
                    depth += 1
                elif text[i] == ")":
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                i += 1
            tokens.append(text[start:i])
        else:
            start = i
            while i < n and not text[i].isspace() and text[i] != "(":
                i += 1
            tokens.append(text[start:i])
    return tokens


def strip_block_name_prefix(tokens: list[str]) -> tuple[str, list[str]]:
    """Split blockMesh's optional ``name <blockName>`` prefix off a block entry.

    Returns (block_name, remaining_tokens) with the shape word first in
    *remaining_tokens*; block_name is "" when there is no prefix. Shared by
    block_entry validation and the tooltip so both agree on where an entry's
    shape word starts. The parser's segment scanner applies the same rule at
    the token level (it has no split text to work from) -- keep the two in
    step when changing what counts as a prefix.
    """
    if (
        len(tokens) >= 3
        and tokens[0] == BLOCK_NAME_KEYWORD
        and not tokens[1].startswith("(")
        and tokens[2] in BLOCK_SHAPE_WORDS
    ):
        return tokens[1], tokens[2:]
    return "", tokens


def non_block_rows(parent: FoamNode) -> list[int]:
    """Ascending rows of *parent*'s children that are not ``block_entry``.

    Precomputed input for :func:`block_number` when the same list is consulted
    for many rows (the Tree view's key column).
    """
    return [
        i for i, child in enumerate(parent.children)
        if child.node_type != "block_entry"
    ]


def block_number(
    parent: FoamNode | None, row: int, skipped: list[int] | None = None
) -> int:
    """The 3-D viewer's block index for the ``block_entry`` at *row*.

    Normally *row* itself. A ``blocks ( … )`` list may also hold
    ``directive_entry`` children -- an ``#include`` contributing blocks
    defined in another file -- which take a row without being a block, while
    the viewer numbers hex entries only. Without this correction the first
    real block below an ``#include`` would be labelled "block 1" where the
    viewer draws a 0.

    Note both sides are then numbering only the blocks written *in this file*:
    what the ``#include`` pulls in is invisible to FoDE (in the tutorial case
    that motivated this, it is a symlink Allrun creates at run time), so these
    indices can differ from blockMesh's own once it resolves the include.
    """
    if parent is None:
        return row
    if skipped is None:
        skipped = non_block_rows(parent)
    return row - bisect.bisect_left(skipped, row)


def describe_block_entry(text: str) -> tuple[str, str, str, str, str]:
    """Decompose a block_entry value into (name, vertices, zone, cells, grading).

    Reads positionally off split_block_entry_tokens: an optional
    ``name <blockName>`` prefix, the shape word, the vertices group, an
    optional zone name, an optional cells group, and an optional
    "gradingKeyword (…)" pair. Pieces that are absent (a bare macro tail, a
    missing group) come back as "". Used by the Tree view's block_entry
    tooltip.
    """
    block_name, tokens = strip_block_name_prefix(split_block_entry_tokens(text))
    vertices = zone = cells = grading = ""
    i = 1  # tokens[0] is the shape word

    if i < len(tokens) and tokens[i].startswith("("):
        vertices = tokens[i][1:-1].strip()
        i += 1

    if i < len(tokens) and not tokens[i].startswith("("):
        # A bare word here is either a zone name (followed by a cells group)
        # or a standalone macro tail (nothing meaningful follows).
        if i + 1 < len(tokens) and tokens[i + 1].startswith("("):
            zone = tokens[i]
            i += 1
        else:
            return block_name, vertices, zone, cells, grading

    if i < len(tokens) and tokens[i].startswith("("):
        cells = tokens[i][1:-1].strip()
        i += 1

    if (
        i + 1 < len(tokens)
        and not tokens[i].startswith("(")
        and tokens[i + 1].startswith("(")
    ):
        grading = f"{tokens[i]} {tokens[i + 1]}"

    return block_name, vertices, zone, cells, grading


def format_embedded_value(value_type: NodeType, value, raw_value) -> str:
    if value_type in {"vector", "scalar_list"}:
        return "(" + " ".join(format_scalar(x) for x in value) + ")"
    if value_type == "int_list":
        return "(" + " ".join(str(x) for x in value) + ")"
    if value_type == "raw_list":
        raw = raw_value if raw_value is not None else value
        raw_str = str(raw)
        if raw_str.startswith("(") and raw_str.endswith(")"):
            return raw_str
        return "(" + raw_str + ")"
    if value_type in {"int", "scalar"}:
        return format_scalar(value)
    return str(raw_value if raw_value is not None else value)


def format_size(n: int) -> str:
    """A byte count for display: ``512 B``, ``3.4 KB``, ``12.0 MB``, ``2.31 GB``."""
    if n < 1024:
        return f"{n} B"
    if n < 1024 ** 2:
        return f"{n / 1024:.1f} KB"
    if n < 1024 ** 3:
        return f"{n / 1024 ** 2:.1f} MB"
    return f"{n / 1024 ** 3:.2f} GB"
