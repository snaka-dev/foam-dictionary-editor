# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
from __future__ import annotations

import os
from pathlib import Path

from app_config.defaults import (
    DEFAULT_REMIND_BACKGROUND_RUNS,
    DEFAULT_RESTORE_SESSION,
    DEFAULT_THEME,
    DEFAULT_UI_SCALE,
    MAX_UI_SCALE,
    MIN_UI_SCALE,
)
from app_config.foam_env import foam_env_dirs
from app_config.json_io import load_json, save_json

# Feature flags that change which panels and tabs a window has, and so which
# saved layouts can be applied to each other. A layout captured with a terminal
# in it means nothing to a --variant that has no terminal, so each combination
# keeps its own. Flags that do not move anything (syntax_highlighting) are not
# here: they would only fragment the stored layouts for no benefit.
_LAYOUT_FEATURES = ("terminal", "blockmesh")
# Unreadable config files kept aside (.bad, .bad2, …) before the last is reused.
_MAX_BAD_COPIES = 20

# Redirects the config file for one process. Named like FODE_CASES_DIR, which
# tools/capture_screenshots.py already reads for the same sort of reason.
CONFIG_PATH_ENV = "FODE_CONFIG"


def _clamp_ui_scale(value: object) -> int:
    """Coerce *value* to a usable scale percentage.

    Anything unreadable falls back to the default rather than raising: this runs
    while the config file is being loaded, and a bad number in one key is no
    reason for the application not to open.
    """
    try:
        percent = int(value)  # type: ignore[call-overload]
    except (TypeError, ValueError):
        return DEFAULT_UI_SCALE
    return max(MIN_UI_SCALE, min(MAX_UI_SCALE, percent))


def default_config_path() -> str:
    """Where the config lives when nobody names a path.

    ``$FODE_CONFIG`` wins over the repository's own ``app_config.json``, which
    is what makes it safe to run a throwaway script against a real checkout.
    Anything that builds a MainWindow can end up saving — ``closeEvent`` does,
    and so does any code path that calls ``save()`` — and a scratch script that
    flips a feature flag to keep a test light should not be able to leave the
    developer's own settings flipped. ``tests/conftest.py`` belts this with
    braces by pointing the singleton at a ``tmp_path`` file for every test.

    Read on each call rather than at import, so a test may set the variable and
    build a manager in the same process.
    """
    override = os.environ.get(CONFIG_PATH_ENV)
    if override:
        return override
    return str(Path(__file__).parent.parent / "app_config.json")


class AppConfigManager:
    MIN_WIDTH, MIN_HEIGHT = 400, 300

    def __init__(self, config_path: str | None = None):
        if config_path is None:
            config_path = default_config_path()
        self._config_path = Path(config_path)
        self._window_size: list[int] | None = None
        self._default_case_dir: str | None = None
        self._case_browser_dir: str | None = None
        self._case_library_dirs: list[str] = []
        self._user_links: list[dict] = []
        self._features: dict[str, bool] = {}
        self._language: str = "en"
        self._openfoam_dir: str | None = None
        self._theme: str = DEFAULT_THEME
        self._ui_scale: int = DEFAULT_UI_SCALE
        self._restore_session: bool = DEFAULT_RESTORE_SESSION
        self._remind_background_runs: bool = DEFAULT_REMIND_BACKGROUND_RUNS
        self._sessions: dict[str, dict] = {}
        self._settings_were_reset = False
        # What went wrong, in words the UI can show. Recorded rather than printed:
        # app_config/ is below ui/ and cannot raise a dialog, and a print() from a GUI
        # launched off a desktop icon goes nowhere at all. MainWindow drains this onto
        # the status bar at startup, the way session_restore reports what it skipped.
        self._warnings: list[str] = []
        self._load()

    def _load(self) -> None:
        data = load_json(self._config_path)
        if data is None:
            if self._config_path.exists():
                self._preserve_unreadable_config()
            self.reset()
            return
        self._window_size = data.get("window_size", None)
        self._default_case_dir = data.get("default_case_dir", None)
        self._case_browser_dir = data.get("case_browser_dir", None)
        self._case_library_dirs = data.get("case_library_dirs", [])
        self._user_links = data.get("user_links", [])
        self._features = data.get("features", {})
        self._language = data.get("language", "en")
        self._openfoam_dir = data.get("openfoam_dir", None)
        self._theme = data.get("theme", DEFAULT_THEME)
        self._ui_scale = _clamp_ui_scale(data.get("ui_scale", DEFAULT_UI_SCALE))
        self._restore_session = bool(data.get("restore_session", DEFAULT_RESTORE_SESSION))
        self._remind_background_runs = bool(
            data.get("remind_background_runs", DEFAULT_REMIND_BACKGROUND_RUNS)
        )
        sessions = data.get("sessions")
        # Kept as raw dicts: this layer has no business knowing what a window
        # state looks like, and ui/window_state.py is where a bad one is
        # forgiven (see load_saved_state).
        self._sessions = sessions if isinstance(sessions, dict) else {}

    def _preserve_unreadable_config(self) -> None:
        """Move a config file that will not parse aside, and say where it went.

        Without this the file is quietly replaced: loading fails, `reset()` puts the
        defaults in memory, and the next `save()` -- `closeEvent` always calls one --
        writes those defaults straight over it. Whatever was in there, a half-written
        file from a crash or a hand-edit with a trailing comma, is then gone for good,
        and the user is left with settings that reverted for no visible reason.

        Renaming rather than deleting: it is the user's file, the JSON around the damage
        is usually still readable by eye, and a case library or a default case directory
        is tedious to reconstruct from memory.
        """
        spare = self._config_path.with_suffix(self._config_path.suffix + ".bad")
        # Never over an earlier one: that is the copy most likely to hold the
        # user's real settings, the later file being defaults gone wrong.
        for n in range(2, _MAX_BAD_COPIES + 1):
            if not os.path.lexists(spare):
                break
            spare = self._config_path.with_suffix(f"{self._config_path.suffix}.bad{n}")
        try:
            self._config_path.replace(spare)
        except OSError as e:
            self._warnings.append(
                f"Settings file could not be read and could not be moved aside: {e}. "
                f"Default settings are in use and {self._config_path} may be overwritten."
            )
            return
        self._warnings.append(
            f"Settings file could not be read, so default settings are in use. "
            f"The previous file was kept as {spare}."
        )

    def take_warnings(self) -> list[str]:
        """Warnings recorded since the last call, and clear them.

        Draining rather than reading keeps a warning from being reported twice when the
        UI checks more than once, and means a manager that is never asked simply carries
        them harmlessly -- which is what happens in tests.
        """
        held, self._warnings = self._warnings, []
        return held

    def save(self) -> None:
        try:
            data: dict[str, object] = {
                "window_size": self._window_size,
                "default_case_dir": self._default_case_dir,
                "case_library_dirs": self._case_library_dirs,
                "user_links": self._user_links,
            }
            if self._features:
                data["features"] = self._features
            if self._language != "en":
                data["language"] = self._language
            if self._openfoam_dir:
                data["openfoam_dir"] = self._openfoam_dir
            if self._case_browser_dir:
                data["case_browser_dir"] = self._case_browser_dir
            if self._theme != DEFAULT_THEME:
                data["theme"] = self._theme
            if self._ui_scale != DEFAULT_UI_SCALE:
                data["ui_scale"] = self._ui_scale
            if self._restore_session != DEFAULT_RESTORE_SESSION:
                data["restore_session"] = self._restore_session
            if self._remind_background_runs != DEFAULT_REMIND_BACKGROUND_RUNS:
                data["remind_background_runs"] = self._remind_background_runs
            if self._sessions:
                data["sessions"] = self._sessions
            # Private: it records the cases opened and the windows' layout.
            save_json(self._config_path, data, new_mode=0o600)
        except OSError as e:
            self._warnings.append(f"Settings could not be saved: {e}")

    def reset(self) -> None:
        self._window_size = None
        self._default_case_dir = None
        self._case_browser_dir = None
        self._case_library_dirs = []
        self._user_links = []
        self._features = {}
        self._language = "en"
        self._openfoam_dir = None
        self._theme = DEFAULT_THEME
        self._ui_scale = DEFAULT_UI_SCALE
        self._restore_session = DEFAULT_RESTORE_SESSION
        self._remind_background_runs = DEFAULT_REMIND_BACKGROUND_RUNS
        self._sessions = {}

    def delete_config_file(self) -> bool:
        """Delete the settings file. False when it is still there.

        The return value exists because the caller promises the user the file will be
        deleted, and used to report success whether or not it was.
        """
        ok = True
        try:
            if self._config_path.exists():
                self._config_path.unlink()
        except OSError as e:
            self._warnings.append(f"Settings file could not be deleted: {e}")
            ok = False
        self.reset()
        self._settings_were_reset = True
        return ok

    @property
    def settings_were_reset(self) -> bool:
        """Whether **Reset All Settings** deleted the config file during this run.

        The flag exists because deleting the file is not by itself a reset: the
        application goes on running, and anything that captures state at shut-down
        would write the file straight back. ``MainWindow.closeEvent`` checks this
        and persists nothing, so the reset survives to the restart the dialog asks
        for. An explicit ``save()`` afterwards — the user picking a theme, say — is
        deliberately still honoured; only the implicit end-of-run capture is not.
        """
        return self._settings_were_reset

    # ── window size ───────────────────────────────────────────────────────────

    def get_window_size(self) -> list[int] | None:
        return self._window_size

    def get_window_size_or_default(self, default_w: int, default_h: int) -> tuple[int, int]:
        if self._window_size is not None:
            return (self._window_size[0], self._window_size[1])
        return (default_w, default_h)

    def set_window_size(self, width: int, height: int) -> None:
        if width < self.MIN_WIDTH or height < self.MIN_HEIGHT:
            raise ValueError(
                f"Window size must be at least ({self.MIN_WIDTH}, {self.MIN_HEIGHT}): "
                f"({width}, {height})"
            )
        self._window_size = [width, height]

    # ── default case directory ────────────────────────────────────────────────

    def get_default_case_dir(self) -> str | None:
        return self._default_case_dir

    def get_default_case_dir_or_default(self, default: str) -> str:
        return self._default_case_dir if self._default_case_dir is not None else default

    def set_default_case_dir(self, path: str | None) -> None:
        self._default_case_dir = path

    # ── case browser directory ────────────────────────────────────────────────

    def get_case_browser_dir(self) -> str | None:
        """Return the last-visited Case Browser directory, if any."""
        return self._case_browser_dir

    def set_case_browser_dir(self, path: str | None) -> None:
        """Set the last-visited Case Browser directory. Does not auto-save."""
        self._case_browser_dir = path

    # ── case library ──────────────────────────────────────────────────────────

    @staticmethod
    def foam_tutorials_dir() -> str | None:
        """Return the tutorials dir of the sourced OpenFOAM environment, if any.

        Resolved via $FOAM_TUTORIALS with a $WM_PROJECT_DIR/tutorials fallback.
        """
        tutorials = foam_env_dirs().tutorials_dir
        return str(tutorials) if tutorials is not None else None

    def get_case_library_dirs(self) -> list[str]:
        """Return all library dirs: $FOAM_TUTORIALS (auto, if valid) then user-added."""
        result: list[str] = []
        foam = self.foam_tutorials_dir()
        if foam and foam not in self._case_library_dirs:
            result.append(foam)
        result.extend(self._case_library_dirs)
        return result

    def get_user_library_dirs(self) -> list[str]:
        """Return only user-added library dirs (persisted to config)."""
        return list(self._case_library_dirs)

    def add_case_library_dir(self, path: str) -> None:
        if path not in self._case_library_dirs:
            self._case_library_dirs.append(path)

    def remove_case_library_dir(self, path: str) -> None:
        if path in self._case_library_dirs:
            self._case_library_dirs.remove(path)

    # ── user links ────────────────────────────────────────────────────────────

    def get_user_links(self) -> list[dict]:
        """Return user-defined links as [{label, url}, ...]."""
        return list(self._user_links)

    def set_user_links(self, links: list[dict]) -> None:
        self._user_links = list(links)

    # ── feature flags ─────────────────────────────────────────────────────────

    def get_feature(self, name: str, default: bool = True) -> bool:
        """Return the value of a feature flag; defaults to True when absent."""
        return bool(self._features.get(name, default))

    def has_feature(self, name: str) -> bool:
        """True when the flag has been set, by a --variant preset or set_feature."""
        return name in self._features

    def set_feature(self, name: str, value: bool) -> None:
        self._features[name] = value

    def set_features(self, features: dict[str, bool]) -> None:
        """Replace the whole feature-flag mapping.

        Used by the --variant presets at startup; like any other setting the
        mapping is persisted on the next save().
        """
        self._features = dict(features)

    # ── language ──────────────────────────────────────────────────────────────

    def get_language(self) -> str:
        return self._language

    def set_language(self, lang: str) -> None:
        self._language = lang

    def get_openfoam_dir(self) -> str | None:
        """Return the user-chosen OpenFOAM installation directory, if any."""
        return self._openfoam_dir

    def set_openfoam_dir(self, path: str | None) -> None:
        """Set the OpenFOAM installation directory. Does not auto-save."""
        self._openfoam_dir = path

    # ── appearance ────────────────────────────────────────────────────────────

    def get_theme(self) -> str:
        """Return the theme mode: "system", "light", or "dark"."""
        return self._theme

    def set_theme(self, mode: str) -> None:
        """Set the theme mode. Does not auto-save."""
        self._theme = mode

    def get_ui_scale(self) -> int:
        """Return the interface scale in percent (100 = Qt's own DPI handling)."""
        return self._ui_scale

    def set_ui_scale(self, percent: int) -> None:
        """Set the interface scale in percent. Does not auto-save.

        Applied by ``main.py`` before the QApplication exists, so a change only
        shows after a restart — the same contract as the theme and language.
        """
        self._ui_scale = _clamp_ui_scale(percent)

    # ── session restore ───────────────────────────────────────────────────────

    def get_restore_session(self) -> bool:
        """Whether the last session's layout is reapplied at startup."""
        return self._restore_session

    def set_restore_session(self, enabled: bool) -> None:
        """Turn session restore on or off. Does not auto-save.

        A behaviour switch and nothing more: the stored layouts are left where
        they are, so switching off and back on returns to the layout that was
        stored when it was last on. Throwing one away is ``clear_sessions``'s
        job — deleting data is what an item that says so should do, not a side
        effect of a checkbox that says something else.
        """
        self._restore_session = enabled

    def get_remind_background_runs(self) -> bool:
        """Whether closing FoDE reminds of background runs still going."""
        return self._remind_background_runs

    def set_remind_background_runs(self, enabled: bool) -> None:
        """Turn the close-time reminder on or off. Does not auto-save."""
        self._remind_background_runs = enabled

    def has_stored_sessions(self) -> bool:
        """Whether any feature set has a layout stored."""
        return bool(self._sessions)

    def clear_sessions(self) -> None:
        """Forget every feature set's stored layout. Does not auto-save.

        Every one of them, not just this run's: which layout a window would
        restore depends on the ``--variant`` it was launched with, which is
        nowhere on screen, and an action whose reach depends on invisible state
        is worse than one that is broad and predictable. It is also the answer
        for someone clearing the case paths a layout records.
        """
        self._sessions = {}

    def session_key(self) -> str:
        """Return the key this run's layout is stored under.

        Derived from the layout-affecting feature flags rather than from the
        ``--variant`` name, because the name is not persisted anywhere and a
        plain ``python3 main.py`` run has none — it inherits whatever features
        were last saved. The flags are what actually decide which panels exist,
        which is the thing a layout has to agree with.
        """
        enabled = [name for name in _LAYOUT_FEATURES if self.get_feature(name)]
        return "+".join(enabled) or "minimal"

    def get_session_state(self) -> dict | None:
        """Return the raw saved window state for this run's feature set, if any."""
        state = self._sessions.get(self.session_key())
        return state if isinstance(state, dict) else None

    def set_session_state(self, state: dict | None) -> None:
        """Store the window state for this run's feature set. Does not auto-save.

        Other feature sets' layouts are left alone: switching to ``--variant
        no-terminal`` for one run must not cost the standard variant its layout.
        """
        if state is None:
            self._sessions.pop(self.session_key(), None)
        else:
            self._sessions[self.session_key()] = state

    def clear_session_geometry(self) -> None:
        """Drop the saved size and position from every stored layout.

        What makes **Reset Window Size** stick: without this the reset would be
        undone by the next restore, and the window would come back the size the
        user just asked it not to be.
        """
        for state in self._sessions.values():
            if isinstance(state, dict):
                state.pop("geometry", None)
                state.pop("window_size", None)
