# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

import dataclasses
import subprocess

from foam.nodes import FoamNode
from foam.source_spans import Spans
from model.tree_model import FoamTreeModel
from services.case_files_config import CaseFilesConfig
from services.disk_stamp import DiskStamp


@dataclasses.dataclass
class DiffState:
    case_dir: str | None = None
    parsed_roots: dict[str, FoamNode] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass
class FoamMonitorState:
    proc: subprocess.Popen | None = None
    script_tmp: str | None = None
    last_file: str = ""
    last_options: dict = dataclasses.field(default_factory=dict)


@dataclasses.dataclass(frozen=True)
class LessonSwitch:
    """What becomes of a running lesson recording when the case changes.

    Decided before the switch (``_lesson_begin_switch``, or a move of the open
    case) and carried out by ``_load_case_dir``; one object so the three parts
    are always set and cleared together.
    """

    choice: str                 # "continue" or "stop"
    via: str                    # services.lesson SWITCH_VIAS: duplicate, save_as, open, moved
    source_dir: str | None = None


@dataclasses.dataclass
class UndoSnapshot:
    """Pre-mutation state of every file a tree operation touches."""

    texts: dict[str, str]     # path → serialized text before the mutation
    dirty: dict[str, bool]    # path → file_dirty flag before the mutation


@dataclasses.dataclass
class UndoState:
    """Snapshot-based undo/redo for tree edits.

    A single global timeline (not per file): each snapshot records every file
    the operation touched, so multi-file boundary operations undo as one step
    and a redo branch is invalidated by *any* subsequent edit.
    """

    undo_stack: list[UndoSnapshot] = dataclasses.field(default_factory=list)
    redo_stack: list[UndoSnapshot] = dataclasses.field(default_factory=list)
    # Pre-mutation snapshot stashed by the model's about_to_change signal (which
    # fires before the edit is validated). It is committed onto undo_stack only
    # once the edit is confirmed to have changed something (see
    # _commit_pending_undo); a rejected or value-unchanged inline edit therefore
    # leaves the undo/redo stacks untouched.
    pending: UndoSnapshot | None = None
    # True while an operation that already took its explicit checkpoint runs,
    # so the model's about_to_change signal does not stash a second (mid-state)
    # snapshot. Reset on the next event-loop tick.
    op_active: bool = False
    # True while an undo/redo restore runs, so nothing re-checkpoints.
    restoring: bool = False


@dataclasses.dataclass
class AppState:
    """Centralised shared state for a MainWindow session.

    All cross-mixin data lives here so every shared dependency shows up as
    ``self.state.<field>`` rather than a bare ``self.<attr>`` that could
    belong anywhere.
    """

    # ── current file / tree ───────────────────────────────────────────────────
    current_case_dir: str | None = None
    current_file: str | None = None
    current_root: FoamNode = dataclasses.field(
        default_factory=lambda: FoamNode(name="root", node_type="dictionary")
    )
    # Always (re)built in __post_init__ from current_root, so it is never None
    # after construction; excluded from __init__'s signature since no caller
    # ever passes it explicitly (it would need the same root instance anyway).
    current_model: FoamTreeModel = dataclasses.field(init=False)

    # ── file buffers & dirty tracking ─────────────────────────────────────────
    file_buffers: dict[str, str] = dataclasses.field(default_factory=dict)
    file_dirty: dict[str, bool] = dataclasses.field(default_factory=dict)
    text_dirty: bool = False
    # path -> the file as FoDE last read or wrote it, so a save can tell an
    # outside change from its own (services/disk_stamp.py). Absent for a
    # buffer FoDE never read from disk; such a file is saved unasked.
    disk_stamps: dict[str, DiskStamp] = dataclasses.field(default_factory=dict)
    # Absolute paths of `#include` targets outside the case directory. Rebuilt
    # by _case_file_paths on every file-list load; the single source of truth
    # for _is_read_only, which gates every write path.
    read_only_files: set[str] = dataclasses.field(default_factory=set)
    # Listed files whose data are raw bytes (``format binary`` with binary
    # content, or any file with a NUL byte such as a binary STL --
    # foam.utils.holds_raw_bytes). Rebuilt with read_only_files
    # and read through the same _is_read_only: a text buffer cannot hold them,
    # so saving one would destroy it.
    binary_files: set[str] = dataclasses.field(default_factory=set)

    # ── internal flags ────────────────────────────────────────────────────────
    # Where each node of the open file's tree stands in the editor text
    # (foam/source_spans.py), or None while that text is not the tree's: the
    # user has typed in it, or it is too long to locate entries in.
    source_spans: Spans | None = None
    # The user has typed in the editor since the tree was last built from it,
    # so the tree does not hold that text and a tree edit would write over it.
    unapplied_text: bool = False
    syncing: bool = False

    # ── case config & parse cache ─────────────────────────────────────────────
    case_files_config: CaseFilesConfig | None = None
    parsed_roots: dict[str, FoamNode] = dataclasses.field(default_factory=dict)

    # Viewer dict path -> the files its last `#include` expansion consumed.
    # A splitter file such as `settings-region` is not a viewer dict itself, so
    # editing it matches nothing in _update_viewer_panels' name table; this is
    # what lets that edit refresh the dictionaries that depend on it.
    viewer_include_sources: dict[str, frozenset[str]] = dataclasses.field(
        default_factory=dict
    )

    # ── diff / comparison state ───────────────────────────────────────────────
    diff: DiffState = dataclasses.field(default_factory=DiffState)

    # ── foamMonitor state ─────────────────────────────────────────────────────
    foam_monitor: FoamMonitorState = dataclasses.field(default_factory=FoamMonitorState)

    # ── Tools-menu "Run *" dialogs: last-used option values per tool ──────────
    run_tool_options: dict[str, dict] = dataclasses.field(default_factory=dict)

    # ── tree-edit undo/redo ───────────────────────────────────────────────────
    undo: UndoState = dataclasses.field(default_factory=UndoState)

    # ── panel state ───────────────────────────────────────────────────────────
    bm_side_by_side: bool = False

    def __post_init__(self) -> None:
        self.current_model = FoamTreeModel(self.current_root)
