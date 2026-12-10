# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Qt-free support for launching foamMonitor.

unsafe_monitor_input() vets the file before launch: foamMonitor writes the
file's path and its column headings into a gnuplot script unescaped.

patched_foam_monitor() applies the same fix as foamMonitor_gnuplot_reread_fix.patch
(repository root) to a temp copy of the installed foamMonitor script, since newer
gnuplot versions deprecate `reread`. Used by ui/mixins/_foam_monitor_ops.py.
"""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

# What ends or escapes a double-quoted gnuplot string: the quote itself, the
# backslash, and the backquote (gnuplot runs `...` inside double quotes).
_UNSAFE_CHARS = frozenset('"`\\')


def _unsafe(text: str) -> bool:
    return any(c in _UNSAFE_CHARS or ord(c) < 0x20 and c != "\t" for c in text)


def unsafe_monitor_input(file_path: str) -> str | None:
    """Why foamMonitor must not be given file_path: "path", "header", or None.

    foamMonitor builds its gnuplot script with ``"$FILE" ... title "$field"``
    and ``set xlabel "$XLABEL"``, where the field names are the words of the
    file's last ``#`` line. Nothing is escaped, so a quote in either one ends
    the string and the rest is read as gnuplot commands -- ``system("...")``
    among them. The file comes from the case, which may be someone else's, so
    such a path or heading is refused rather than plotted.
    """
    if _unsafe(file_path):
        return "path"
    header = b""
    try:
        with open(file_path, "rb") as f:
            for line in f:
                if line.startswith(b"#"):
                    header = line
    except OSError:
        return None  # foamMonitor reports an unreadable file itself
    if _unsafe(header.decode("utf-8", errors="replace").rstrip("\r\n")):
        return "header"
    return None


def patched_foam_monitor() -> str | None:
    """Return path to a temp copy of foamMonitor with the gnuplot reread fix.

    Newer gnuplot versions deprecate `reread`.  The fix replaces it with
    `load ARG0` and changes the invocation to `gnuplot -e "load '$GPFILE'"`
    so that ARG0 is set to the script path before the loop starts.
    """
    original = shutil.which("foamMonitor")
    if original is None:
        return None
    try:
        src = Path(original).read_text(encoding="utf-8")
    except OSError:
        return None

    src = src.replace(
        '$GNUPLOT "$GPFILE" &',
        '$GNUPLOT -e "load \'$GPFILE\'" &',
    )
    src = src.replace("\nreread\n", "\nload ARG0\n")

    tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".sh", delete=False, encoding="utf-8"
    )
    tmp.write(src)
    tmp.close()
    os.chmod(tmp.name, 0o755)
    return tmp.name
