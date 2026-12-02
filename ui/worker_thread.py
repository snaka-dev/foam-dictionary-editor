# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Shared QThread base for work that runs in the background and can be stopped.

Three users: Find OpenFOAM Examples' search, Generate OpenFOAM Keywords'
scan, and Delete processor* Directories' worker (ui/processor_deletion.py).
Each runs one cancellable callable and reports progress through a signal.
See DEVELOPER.md.
"""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal


class CancellableWorkerThread(QThread):
    """Base for a QThread running a single cancellable unit of work.

    Subclasses declare their own ``finished_ok`` signal (its payload differs
    per user) and implement ``run()``, handing ``lambda: self.cancelled`` to
    the work as its "stop now?" test. The flag and the ``progress`` /
    ``finished_err`` signals live here so every user shares one definition.
    """

    progress = Signal(str)
    finished_err = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._cancelled = False

    @property
    def cancelled(self) -> bool:
        """Whether a stop was asked for; read from inside and outside the thread."""
        return self._cancelled

    def cancel(self) -> None:
        self._cancelled = True

    def stop_and_wait(self, timeout_ms: int = 2000) -> None:
        """Ask a running thread to stop and give it *timeout_ms* to do so.

        For a window that is closing: the thread's signals would otherwise
        arrive at widgets that are gone.
        """
        if self.isRunning():
            self.cancel()
            self.wait(timeout_ms)
