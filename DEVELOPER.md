# Foam Dictionary Editor (FoDE) — Developer Guide

For user documentation, see [USER_GUIDE.md](USER_GUIDE.md). For installation and basic usage, see [README.md](README.md).

## Overview

FoDE is a PySide6 desktop editor for OpenFOAM case dictionaries. It parses a dictionary into a tree that keeps comments and whitespace, so text you did not touch is written back byte for byte; shows that tree beside the raw text; describes keys from per-file schemas; and draws `blockMeshDict`, `topoSetDict`, `snappyHexMeshDict`, `setFieldsDict` and sampling geometry in a 3-D viewer. This guide is for contributors: it explains how the code is organised and why, and it is deliberately detailed where a decision is not obvious from the code. How to *use* the application is in [USER_GUIDE.md](USER_GUIDE.md).

The core data flow is:

```text
disk file
  → OpenFoamParser  → FoamNode tree
  → FoamTreeModel   → QTreeView (centre panel)
  → write_root()    → CodeEditor (bottom Editor tab)
```

Edits flow in both directions: a tree edit calls `write_root()` and pushes the text into the editor, and edited editor text is re-parsed with **Apply Text to Tree**.

The code is layered, lower layers never importing higher ones:

- `foam/` — the parser, writer, `FoamNode` tree and the 3-D geometry extractors. Pure Python, no Qt.
- `model/` — Qt item models over the parsed trees, the file list and the case navigator.
- `services/` — Qt-free logic behind the UI: listing case files, copying and moving cases, running tools, reading logs, checking processor deletion.
- `ui/` — widgets, split into `panels/`, `dialogs/`, `widgets/` and `mixins/` (the methods of `MainWindow`, divided by domain), plus theming, fonts and window-state helpers.
- `schemas/` — key descriptions, version tags and value choices per dictionary file; some modules are generated in the sibling foamlore repository.
- `app_config/` — persistent settings, the OpenFOAM environment reader and the keyword scanner. `i18n/` holds the Japanese translations and `tools/` the maintenance and documentation scripts.

**Contents**

- [Getting started](#getting-started): [Setup](#setup), [Run](#run), [Application configuration](#application-configuration)
- [Contributing](#contributing): [Commit messages](#commit-messages), [Documentation that moves together](#documentation-that-moves-together), [Release notes and cutting a release](#release-notes-and-cutting-a-release), [The public repository](#the-public-repository), [Building a package](#building-a-package), [Before you commit](#before-you-commit), [Maintenance scripts under tools/](#maintenance-scripts-under-tools), [Glossary](#glossary)
- [Testing](#testing): [The test run cannot write your settings](#the-test-run-cannot-write-your-settings), [Running it in parallel](#running-it-in-parallel), [Measuring coverage](#measuring-coverage), [Stubbing dialogs](#stubbing-dialogs), [Destroying widgets in tests](#destroying-widgets-in-tests)
- [Linting and type-checking](#linting-and-type-checking): [Typing the `ui/mixins/` split](#typing-the-uimixins-split)
- [Project structure](#project-structure): [Documentation map](#documentation-map)
- [Parser and data model](#parser-and-data-model): [Node types](#node-types), [Classification logic](#classification-logic), [Re-parse triggers](#re-parse-triggers), [Error recovery](#error-recovery), [FoamNode field semantics](#foamnode-field-semantics), [Writer raw_text passthrough](#writer-raw_text-passthrough), [Trivia ownership](#trivia-ownership), [`field_value_block` children in `value`](#field_value_block-children-in-value)
- [Schema system](#schema-system): [Writing a schema module](#writing-a-schema-module), [KeySchema and ChoiceItem](#keyschema-and-choiceitem), [Recording what a key *is*: the `status` field](#recording-what-a-key-is-the-status-field), [What happens when a key is omitted: `default` and `required`](#what-happens-when-a-key-is-omitted-default-and-required), [Generated modules (vendored from foamlore)](#generated-modules-vendored-from-foamlore), [SchemaRegistry](#schemaregistry), [Config: defaults are merged, not replaced](#config-defaults-are-merged-not-replaced)
- [Diff algorithm](#diff-algorithm): [API](#api), [Status values](#status-values), [Recursion and skipping](#recursion-and-skipping)
- [Include resolution](#include-resolution): [Include expansion for the 3-D viewer](#include-expansion-for-the-3-d-viewer)
- [Cases and files](#cases-and-files): [Writes stay inside the case](#writes-stay-inside-the-case), [Suffixed variants](#suffixed-variants), [Case navigation](#case-navigation), [Extra directories](#extra-directories), [Case-root scripts](#case-root-scripts), [Several copies of one dictionary](#several-copies-of-one-dictionary), [Tools menu](#tools-menu) (its [Run dialogs](#how-a-run-dialog-works), [postProcess](#postprocess-and-the-solver), [background runs](#background-runs), [processor\* deletion](#deleting-processor-directories), [Allrun Steps](#allrun-steps), [Create Allrun from Logs](#create-allrun-from-logs), [Log advice](#log-advice), [Check Case](#check-case), [Plot Results](#plot-results), [Lesson Recording](#lesson-recording) and [modules](#modules-behind-the-tools-menu))
- [Main-window behaviour](#main-window-behaviour): [Tree-to-editor sync](#tree-to-editor-sync), [Boundary-to-editor navigation](#boundary-to-editor-navigation), [Dirty-state tracking](#dirty-state-tracking), [Tree copy/paste shortcuts](#tree-copypaste-shortcuts), [Block selection and CRUD](#block-selection-and-crud), [Tree undo/redo](#tree-undoredo), [3-D viewer overlays](#3-d-viewer-overlays), [Layout and panels](#layout-and-panels), [Session restore](#session-restore)
- [UI conventions](#ui-conventions): [Internationalisation (i18n)](#internationalisation-i18n), [Theming and colours](#theming-and-colours), [Font sizes and display scaling](#font-sizes-and-display-scaling), [GPU / OpenGL notes](#gpu--opengl-notes), [Toolbar and menu structure](#toolbar-and-menu-structure), [Keyword scanner](#keyword-scanner), [Widgets and helpers](#widgets-and-helpers)
- [Documentation tooling](#documentation-tooling): [Screenshot capture](#screenshot-capture), [Demo recording](#demo-recording)
- [Test coverage notes](#test-coverage-notes) — one line per test file
- [Update candidates](#update-candidates): [Next](#next), [Worth doing, needs design](#worth-doing-needs-design), [Parked](#parked)
- [Acknowledgements](#acknowledgements)

## Getting started

Everything you need to run the application from a checkout and to find where its settings live.

### Setup

Python 3.10 or newer is required.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

### Run

`main.py` takes four flags, all optional; anything it does not recognise is passed on to Qt. `--variant`, `--theme`, `--ui-scale` and `--no-restore` each apply to one run unless stated otherwise.

```bash
python3 main.py                                   # standard (terminal + BlockMesh)
python3 main.py --variant no-terminal             # no terminal tab
python3 main.py --variant no-terminal-blockmesh   # no terminal + BlockMesh always visible
python3 main.py --no-restore                      # default layout for this run; the saved session is kept
python3 main.py --theme dark                      # this run only; the saved setting is untouched
python3 main.py --ui-scale 150                    # this run only; overrides QT_SCALE_FACTOR too
```

The `--theme` flag (`system`/`light`/`dark`) overrides the stored **Settings > Appearance** value for one process without writing it back, so two windows in different themes can run side by side and neither changes what the next launch uses. `tools/capture_screenshots.py` relies on this.

The `--ui-scale` flag (50-400, percent) overrides both the stored **Settings > UI Scale** value and any `QT_SCALE_FACTOR` in the environment, for one process, without writing anything back. See "Font sizes and display scaling" below for what it actually does.

The `--no-restore` flag starts with the default layout instead of the last session's. The stored session is kept, so the next normal launch restores it again (see `ui/session_restore.py`).

The `--variant` flag loads `presets/<name>.json`, overwrites the `features` dict in the config singleton, and saves the result to `app_config.json` on exit. Subsequent launches without `--variant` use the saved flags. Feature flags default to `true` when absent, so a developer's personal `app_config.json` (which is git-ignored and typically has no `features` key) always starts in standard mode.

The presets are `presets/standard.json` (terminal and BlockMesh), `presets/no-terminal.json` (neither) and `presets/no-terminal-blockmesh.json` (BlockMesh without a terminal). The `no-terminal` variants avoid the `QtWebEngineWidgets` dependency and are the recommended choice where the xterm.js terminal is not wanted, for example on Windows. The same flags can be set by hand in `app_config.json`:

```json
{ "features": { "terminal": false, "blockmesh": true } }
```

Layouts are remembered per feature set, not per variant name, so the variants never overwrite each other's saved session.

After startup, use **Case > Open Case…** to select an OpenFOAM case directory, or drag a directory from your file manager onto any part of the window. Then choose a file from the file list. `app_config.json` is created automatically the first time a case is opened. `schema_config.json` is created only when schema settings are explicitly changed via the Settings menu.

If the selected directory does not contain a `system/` or `constant/` subdirectory, a warning dialog is shown before the case is loaded. You can open the directory anyway or cancel and select a different one.

### Application configuration

`AppConfigManager` (`app_config/app_config_manager.py`) manages persistent application settings. A single instance is obtained via `get_app_config()` and reused throughout the session. Its load/save methods delegate the actual JSON I/O to `app_config/json_io.py` (`load_json`/`save_json`), the same helper used by `services/case_files_config.py`. `save_json` writes atomically (`atomic_write_text`: a randomly named sibling temp file, created exclusively, + `os.replace`, so a failed write never truncates the existing config and nothing planted at a predictable name can redirect it; an existing file keeps its mode and a new one gets `new_mode` less the umask, `0o600` for `app_config.json` — see [Writes stay inside the case](#writes-stay-inside-the-case)).

#### When settings cannot be read or written

`AppConfigManager` reports failures by appending to `_warnings`, which `take_warnings()` drains and `main.py` shows on the status bar after `restore_session`. It cannot do anything more direct: `app_config/` is below `ui/` in the layering and has no way to raise a dialog, and the four `print()` calls this replaced went to a stdout that does not exist when FoDE is started from a desktop entry.

The load path does one thing beyond reporting. A file that will not parse is **renamed to `app_config.json.bad`** before the defaults are loaded. Without that the file is quietly destroyed: parsing fails, `reset()` puts defaults in memory, and `closeEvent` — which always saves — writes those defaults straight over it. The user sees every setting revert for no visible reason and has nothing left to recover from. Renaming rather than deleting, because the JSON around the damage is usually still readable by eye and a case library is tedious to rebuild from memory.

`delete_config_file()` returns a bool for the same reason its per-case twin in `services/case_files_config.py` does: both are called by code that has just promised the user the file will be deleted. `reset_file_list` used to report success either way, and since it reloads the case straight afterwards, a failed delete put every entry back in the list a moment after the user was told they were gone.

#### save() semantics

`set_window_size()`, `set_default_case_dir()`, `set_language()`, and the other setters only update in-memory state. They do **not** write to disk. The caller must explicitly call `cfg.save()` afterwards.

Two callers in `main_window.py` do this:

- `closeEvent` — calls `cfg.set_window_size(w, h)` then `cfg.save()` to persist the final window geometry.
- `reset_window_size` — resets the stored size and saves immediately.

Any other caller that modifies config (e.g. updating the default case dir on open) must also call `cfg.save()` explicitly. An unsaved `set_*` call is silently discarded if `save()` is never called before exit.

#### app_config.json location

`app_config.json` is written to the project root (the directory containing `main.py`). It is git-ignored. If the file does not exist, `_load()` returns without error and all properties return their defaults.

**Modules in this area.**

- `app_config/foam_env.py` — `foam_env_dirs(env)` → `FoamEnvDirs`: single source of truth for reading `$WM_PROJECT_DIR/$FOAM_TUTORIALS/$FOAM_ETC/$FOAM_SRC/$FOAM_APP` (fields None unless the dir exists; project-dir fallbacks); pure stdlib, no `services/` dependency, so it lives here rather than in `services/` despite being consumed by `services/example_search.py` too; shared by `example_search`, `keyword_generator`, and `AppConfigManager.foam_tutorials_dir`.
- `app_config/json_io.py` — `load_json`, `save_json` and `atomic_write_text`, shared by `app_config.json`, `.foam-editor-files.json` and the keyword generator.

## Contributing

What to know before sending a change: how commits are written, which documents move together, how a release is cut, and the vocabulary the rest of this guide assumes.

### Commit messages

Commits follow the conventional form `type(scope): summary` in the imperative, for example `feat(tools): start probes, lines and planes inside the domain` or `fix(schemas): density aborted the run`. The types in use are `feat`, `fix`, `docs`, `refactor`, `test` and `release`; the scope names the area (`tools`, `viewer`, `schemas`, `ui`, `demo`, `readme`, …). Feature work happens on a `feat/…` branch and is merged with a merge commit. A change that touches the code and its documentation goes in as one commit where it can.

### Documentation that moves together

Every English document has a Japanese mirror named `*_ja.md`, and an edit to one is made to the other in the same change; the few English-only documents are named in the [Documentation map](#documentation-map). The Japanese documents keep English identifiers and menu labels and translate only the prose. This guide and its mirror must also keep the same heading sequence, so a heading added in one is added in the other.

Paragraphs are written as one long line each, never hard-wrapped; a wrapped paragraph makes the diff of a one-word edit unreadable and breaks the Japanese reflow. Comments and docstrings in code are written in English; where they need to cite an explanation they name a section of this guide.

A user-visible feature is documented where readers look for it, not only in its own section: its commit also adds it to the README's feature lists, the User Guide's **Where to Find Things** table and **Features** list, and, when it answers a common problem, **Troubleshooting** — in both languages. `tests/test_docs.py` checks the mechanical half of this guide's rules: every section in the contents, every `#anchor` link resolving, the `_ja` mirrors keeping the same headings, every test file named in [Test coverage notes](#test-coverage-notes), the README's movie count, and no runs of blank lines.

### Release notes and cutting a release

`RELEASE_NOTES.md` and `RELEASE_NOTES_ja.md` accumulate new entries under a `## Unreleased` heading. Entries are only ever appended there, one long line per paragraph, and are not consolidated until the release. Before trusting that the section is complete, compare it with `git log` since the last tag.

Cutting a release touches exactly three files: `_version.py` (`__version__`), and the `## Unreleased` heading in `RELEASE_NOTES.md` and `RELEASE_NOTES_ja.md`, renamed to the version number. The commit is `release: vX.Y.Z` and is tagged `vX.Y.Z`. `get_version()` always reports `__version__` and, when running from a checkout, appends a dev suffix (commits past the tag, short hash, `*` when dirty), so a bug report from a development build can be pinned down. The number never comes from the tag: a clone that does not fetch tags showed `1.15.1 (dev+117, …)` for 1.21.1 code. The commit count is shown only when `git describe` found this version's own tag; otherwise the hash alone identifies the build.

**Before cutting a release**, read for what `tests/test_docs.py` cannot judge:

- **Release notes.** Compare `## Unreleased` with `git log` since the last tag, and merge entries that narrate steps of one feature that has not been released yet into one entry.
- **Can a reader find each new feature?** Check the README (feature lists, quick start), the User Guide's **First steps**, **Where to Find Things**, **Features**, **Troubleshooting** and **Glossary**, and the Developer Guide's module lists — for every new feature in the release notes.
- **Stale facts.** Counts and comparisons that a feature changed ("the only non-modal dialog", "N demo movies"), and wording that called something new.
- **Screenshots.** Retake those whose dialogs or menus changed (`tools/capture_screenshots.py`, `tools/capture_dialog.py`; see [Screenshot capture](#screenshot-capture)).
- **Demo movies.** Retake the scenes whose steps changed, and fill in Vimeo links for new ones.

### The public repository

The repository on GitHub has two branches:

- **`main`** — one commit per release (`Release vX.Y.Z`), with a lightweight `vX.Y.Z` tag and a GitHub Release. It is the default branch. Between releases it may also take a documentation-only commit (`Docs update YYYY-MM-DD`) — Markdown and `mkdocs.yml`, no code — with no tag and no Release, so that a documentation fix reaches the website without waiting for a release. Such a commit is merged into `dev` like a release.
- **`dev`** — one commit each time a feature is finished (`Dev snapshot YYYY-MM-DD`). No tags and no Release. After a release, merge `main` into `dev`, so that anyone following `dev` never meets a force-push.

The documentation site at <https://snaka-dev.github.io/foam-dictionary-editor/> is these same Markdown files. `.github/workflows/pages.yml` builds it with MkDocs Material (`mkdocs.yml`, `tools/site_hooks.py`) on every push to `main` and publishes it to GitHub Pages, so a release updates the site and a `dev` snapshot does not. A new page must be added to `nav` in `mkdocs.yml`; only the pages listed there are staged. Preview locally with `pip install -r requirements-docs.txt && mkdocs serve`. The build prints two anchor warnings for `#variants-1` / `#バリアント-1`; they are expected (the hook fixes those links after MkDocs checks them), which is why the workflow does not use `--strict`. The repository's Settings > Pages > Source must be **GitHub Actions**.

### Building a package

`build_linux.sh` installs `requirements-packaging.txt`, cleans `build/` and `dist/`, and runs PyInstaller on `foam-dictionary-editor.spec` in onedir mode, then adds the READMEs and a runtime note to `dist/foam-dictionary-editor/`. `foam_dict_editor.spec` and `main.spec` are earlier specs kept for reference. The xterm.js terminal assets are never bundled: `package.json` (and `package-lock.json`) records, at exact versions, the packages that the terminal downloads at run time; the URLs and SHA-256 checksums it actually uses are `_XTERM_FILES` in `ui/widgets/_xterm_widget.py`, and `tests/ui/test_xterm_download.py` fails if the two name different versions.

### Before you commit

Run the tests and the linters (see [Testing](#testing) and [Linting and type-checking](#linting-and-type-checking)). Every user-visible string in `ui/` must go through `tr()` with a matching entry in `i18n/ja.py`; the rule and its guard tests are in [Internationalisation (i18n)](#internationalisation-i18n).

### Maintenance scripts under tools/

The scripts in `tools/` are run by hand, not by the application. The ones that need a display or external programs say so in their own sections ([Screenshot capture](#screenshot-capture), [Demo recording](#demo-recording)).

- `tools/capture_screenshots.py` — Rebuild the `docs/SCREENSHOTS.md` gallery from `tools/screenshot_specs.json`: applies a saved window state to a real `MainWindow` and captures it with ImageMagick's `import -frame`; one process per shot per theme, so a `light/dark` pair differs only in theme (see "Screenshot capture").
- `tools/screenshot_specs.json` — The gallery's shot list: one `ui/window_state.py` `WindowState` per image, plus the output filename per theme.
- `tools/capture_dialog.py` — The other half of the gallery: dialogs, which are top-level X windows of their own and so out of `capture_screenshots.py`'s reach. Shots live in a `DIALOG_SHOTS` dict rather than a JSON spec (a dialog is built from typed Python arguments); same `theme/language/import` rules (see "Screenshot capture").
- `tools/demo_driver.py` — Drive and record the `docs/DEMO_SCRIPTS.md` movies from `tools/demo_specs.json`: the same `WindowState` start state as a screenshot spec, then steps driven with real X input (xdotool) on a nested display of the take's own, recorded with ffmpeg (see "Demo recording").
- `tools/demo_paraview_profile/` — ParaView settings the takes run under, generated by `make_paraview_demo_profile.sh` rather than hand-written (Qt restores this state all-or-nothing); suppresses the Getting Started splash a first-run ParaView would put across the window.
- `tools/make_ja_srt.py` — Write `docs/demo/<scene>.ja.srt`: the English cue timings, each line from the matching row of `docs/DEMO_SCRIPTS_ja.md`. `--check` reports stale tracks; the demo-spec tests run it.
- `tools/narrate.py` — Give a movie a spoken sound track from its caption file: each caption is said by a speech engine (Piper for English, a running VOICEVOX Nemo for Japanese — neither is in this repository) and laid where the caption appears, into `docs/demo/narrated/`. `--durations` writes how long each caption takes to say, which `demo_driver.py --narration` uses to hold every scene that long. The Japanese voice's terms require the credit "VOICEVOX Nemo", which the tool puts on a closing card (see "Narration" in `docs/DEMO_SCRIPTS.md`).
- `tools/narration_readings_ja.tsv` — How the Japanese narration reads each English word in the captions, word and katakana per line; `tests/tools/test_narrate.py` fails on a caption word it does not list.
- `tools/make_paraview_demo_profile.sh` — Regenerate that profile by driving a throwaway ParaView. Needed when the ParaView version changes: its settings file is named for the version, so another build ignores one written by a different one.
- `tools/demo_specs.json` — The movies' scene list: a start state per scene, plus the steps, narration and dwell times that drive it.
- `tools/generate_foam_keywords.py` — CLI wrapper around `app_config/keyword_generator.py`; `--dir` picks an installation root (default: sourced environment).
- `tools/gen_reader_paths.py` — Emit `tools/fode-reader-paths.json`, FoDE's half of the version-tag oracle: where each schema dictionary's keys are read, for foamlore to measure `supported_in`.
- `tools/scan_foundation14_keys.py` — Differential scan of the collectively tagged Foundation keys against a newer checkout — the measurement behind extending `FOUNDATION_SERIES`.
- `tools/roundtrip_corpus.py` — parse+write every dictionary of an installation's tutorials and count the byte-identical ones; the measurement behind the release-note round-trip figure.
- `tools/site_hooks.py` — MkDocs hooks behind the documentation site (see [The public repository](#the-public-repository)): copies the pages `mkdocs.yml` names into `.site-src/`, sends links to files outside the site (`LICENSE`) to GitHub, and maps GitHub's `#heading-1` duplicate-heading anchors to MkDocs' `#heading_1`.

### Glossary

- **Fork** — OpenFOAM is developed as two lines: the OpenFOAM Foundation's (openfoam.org, numbered releases such as 7 to 14) and OpenCFD's (openfoam.com, date-numbered releases such as v2606). They differ in dictionary names, keys and tutorials, and FoDE supports both: schema entries carry per-release `supported_in` tags, and `services/case_loader.py` lists both spellings of a renamed dictionary.
- **Case** — an OpenFOAM case directory, with `system/`, `constant/` and time directories such as `0/`. A directory counts as a case by the loose test in `services/case_loader.py`'s `is_openfoam_case`.
- **Viewer dictionary** — a dictionary that feeds a 3-D overlay: `blockMeshDict`, `topoSetDict`, `snappyHexMeshDict`, `setFieldsDict`, or a file that defines sampling. See [3-D viewer overlays](#3-d-viewer-overlays).
- **Trivia** — the comments and whitespace that a `FoamNode` keeps so an unedited file round-trips byte for byte. See [Trivia ownership](#trivia-ownership).
- **Schema module** — a Python module under `schemas/` that declares `TARGET_FILE` (or `TARGET_FILES`) and a `SCHEMAS` table of `KeySchema` entries. See [Schema system](#schema-system).
- **Vendored module** — a schema module generated in the sibling foamlore repository and copied here byte for byte; it is never edited in this repository. See [Generated modules (vendored from foamlore)](#generated-modules-vendored-from-foamlore).
- **foamlore** — the sibling repository that measures OpenFOAM source trees and generates part of the schemas.

## Testing

The suite runs under pytest, with pytest-qt for the widget tests; this section covers how to run it and what it must not touch. What each test file pins down is catalogued in [Test coverage notes](#test-coverage-notes), near the end of this guide, for looking up when you change a module.

```bash
python3 -m pytest -q
```

Prefer `python3 -m pytest -q` to bare `pytest -q`, which can hit import problems because the project root is then handled less reliably. Lint and type checks also run as part of the suite; see [Linting and type-checking](#linting-and-type-checking).

### The test run cannot write your settings

`tests/conftest.py`'s autouse `temp_config` fixture points the config singleton — and `$FODE_CONFIG` — at a `tmp_path` file for **every** test. It is unconditional because the ways a test can write `app_config.json` are not visible from the test itself: closing a window saves, anything calling `save()` saves, and a test that turns a feature flag off to stay light leaves it off for the developer whose checkout it ran in. That last one happened, which is why this is no longer left to individual tests to remember. `tests/test_config_isolation.py` fails if the fixture stops being applied.

`AppConfigManager` reads **`$FODE_CONFIG`** when no path is passed, which is the same protection for anything outside pytest — a scratch script that builds a `MainWindow` against a real checkout should set it:

```bash
FODE_CONFIG=/tmp/throwaway.json python3 some_scratch_script.py
```

An explicit `config_path=` still wins over the variable, and the variable is read per call rather than at import, so a test may set it and build a manager in the same process.

Two things to know if you touch that fixture. It is written with plain save/restore rather than `monkeypatch`: an autouse fixture that requests `monkeypatch` makes it the earliest-created fixture in every test, which moves its undo to the very end of teardown — and `tests/ui/test_included_files.py` patches `include_scan.foam_etc_dirs` (an `lru_cache`) and clears that cache in its own teardown, so it needs its patches undone first. And `main_window` requests `temp_config` explicitly rather than trusting autouse ordering, because the window it builds is one of the things that saves.

### Running it in parallel

`pytest-xdist` is installed (requirements-dev.txt) but **not** switched on by default, and the invocation matters more than it looks:

```bash
python3 -m pytest -q -n 16          # ~10 s   <- the one to use on a many-core machine
python3 -m pytest -q -n auto        # ~17 s   on a 64-core box: worse, see below
python3 -m pytest -q                # ~96 s   serial
```

**`-n auto` is not the fastest setting here.** It takes one worker per core, and each worker pays the import cost of PySide6 plus pyvista and pyvistaqt (~1 s) before running anything. At 64 workers that startup dominates; measured on this machine, `-n auto` (17.1 s) is slower than `-n 16` (10.9 s) and barely faster than `-n 8` (12.2 s). Pick a middle number rather than the core count.

Both distribution modes work. `--dist load` (xdist's default, round-robin per test) passes, which says the suite is independent test by test and not merely file by file; `--dist loadfile` keeps a file's tests on one worker and is the safer default if any order-dependence ever creeps in. The difference is about a second.

It is left off by default deliberately. The only machine-independent setting, `-n auto`, is the wrong one here; a fixed number is wrong on a smaller machine; and parallel runs interleave output and make `-s` and breakpoints awkward for every run, to save a minute and a half that is no longer painful. Add `addopts = -n 16` to `pytest.ini` if you want it always on -- `-n0` turns it off again for a debugging run.

The `real_config_untouched` guard still works under xdist: each worker is its own session, so each one snapshots and checks `app_config.json` independently (verified by making a test write it and watching every worker fail).

### Measuring coverage

`coverage` is in requirements-dev.txt. Nothing in the suite uses it and no threshold is enforced — it is here to answer "what is not tested?", which guesswork answers badly:

```bash
python3 -m coverage run --source=foam,model,services,ui,app_config -m pytest -q
python3 -m coverage report --sort=cover | head -20      # least-covered first
python3 -m coverage report --skip-covered               # only what has gaps
python3 -m coverage html && xdg-open htmlcov/index.html # line by line
```

Two things to know before reading the numbers. `ui/mixins/_protocol.py` reports 0% and always will: it is mypy-only stubs that never execute, so exclude it rather than chasing it. And `-n` from the parallel section above needs `coverage`'s own combine step to give a correct total, so measure serially unless you want to deal with that.

The number is not a target. When this was first measured the total was 75%, and the useful part was not the total at all — it was that `ui/mixins/_boundary_ops.py` sat at 17% while its panel's copy helpers were well covered, i.e. the tests were on the part that was easy to test rather than the part that writes several field files at once.

### Stubbing dialogs

`tests/conftest.py`'s autouse `no_unstubbed_modals` replaces every blocking dialog call -- `QDialog.exec`, `QMessageBox.exec`/`question`/`warning`/`information`/`critical`, `QFileDialog.get*` and `QInputDialog.getText`/`getItem` -- with one that raises. A handler that reaches a dialog the test forgot to stub therefore *fails*, naming the class and method, instead of hanging the run with nothing to point at. Five hangs in one afternoon were all that same mistake, and a hang names no test at all: finding it means bisecting by hand, and in CI it is just a timeout. The whole suite passes with these raising, which is the same statement as "no test legitimately opens a dialog".

`tests/ui/conftest.py` has the other half -- the fixtures for answering one:

| fixture | answers |
|---|---|
| `stub_dialog("pkg.mod.DialogClass", accepted=…, **attrs)` | a whole dialog class, by name as the handler sees it |
| `answer_message_box(button)` | every `QMessageBox` static at once; returns the list of prompt texts |
| `choose_directory(path)` | `QFileDialog.getExistingDirectory` |
| `answer_input(value, ok=…)` | `QInputDialog.getText`/`getItem` |

`answer_message_box` patches all four statics together on purpose: a handler often reaches more than one, and stubbing only the one you were thinking of hangs on the other.

A dialog with hand-built buttons still needs a local stub, because the handler compares `clickedButton()` against its own objects by identity -- `tests/ui/test_file_mgmt_ops.py`'s `_answer_delete_dialog` is the one such case.

### Destroying widgets in tests

A fixture that builds a Qt widget must destroy it. The suite has no event loop, and without one nothing reclaims a widget on its own:

- `deleteLater()` does nothing. At loop level 0 `processEvents()` never delivers `DeferredDelete`, so a widget is still in `QApplication.allWidgets()` afterwards.
- `del` plus `gc.collect()` does nothing either — the Python wrapper goes, the C++ object stays. One `MainWindow` is 237 live `QWidget`s.
- `shiboken6.delete()` is what actually frees it. `tests/conftest.py`'s `_destroy_widget` wraps that; take the `destroy_widget` fixture in a widget-owning fixture's signature, or `qt_widget` for a widget a test body builds. `tests/test_lint.py` has a guard that fails if a widget fixture forgets.

This is not tidiness. `apply_theme()` → `setStyle`/`setPalette`/`setStyleSheet` are
*broadcasts*: Qt walks every live widget in the process and re-polishes it, at roughly half a
millisecond each. With one leaked window per test the suite reached tens of thousands of live widgets, and `tests/ui/test_theme.py` plus `tests/ui/test_icons.py` — **0.31 s when run on their own** — cost about 1300 s of a 1700 s run, entirely in teardowns of tests that never touched a palette. Fixing the leak took the suite from **28 minutes to under two**.

Two rules that are not optional, both learned by doing the other thing:

**Never `close()` a `MainWindow` in a test.** `closeEvent` calls `_confirm_discard_if_needed()`, which raises a modal `QMessageBox` when the editor is dirty — and tests leave it dirty. Nothing is there to answer it, so the run *hangs* rather than fails. It also writes the session layout and window size back to the config. `hide()` is enough; each fixture already does the panel-specific shutdown `closeEvent` would have done.

**Never blind-delete from `QApplication.topLevelWidgets()`.** That list is *windows by flag*, not ownership roots: `Qt::Popup` carries the `Qt::Window` bit, so one `MainWindow` contributes about ten live `QMenu`s whose parents hold raw back-pointers to them. Deleting a child while its owner lives dangles that pointer, and the process segfaults. The same applies to `QComboBox` popup containers, `QToolTip`'s statics, QtWebEngine's delegate widget, and pyvistaqt's `QtInteractor` (whose VTK render window must close while its QWidget still exists — hence `BlockMeshPanel.shutdown()` running *before* the destroy).

Both follow from one principle: **destroy only what the fixture itself constructed, from the fixture that constructed it** — which is also why this is per-fixture rather than a global `pytest_runtest_teardown` hook. A hook would additionally run *before* fixture finalizers unless marked `trylast`, putting the destroy ahead of those `shutdown()` calls.

## Linting and type-checking

Configuration lives in `pyproject.toml`. `ruff` covers the whole repository (no `include`/`exclude` restriction beyond its own default excludes, e.g. `.venv/`) and the whole tree is clean, so it runs unscoped:

```bash
ruff check
```

`i18n/ja.py`'s translation string literals (the English `tr()` keys and their Japanese values) are exempted from `E501` (line-too-long) via `[tool.ruff.lint.per-file-ignores]` in `pyproject.toml` — wrapping either one risks silently breaking the key lookup or corrupting the translated text.

`mypy`'s `[tool.mypy] files` in `pyproject.toml` lists `foam/`, `model/`, `app_config/`, `schemas/`, `services/`, `ui/` (all of it), plus `main.py`, `i18n/` and `tools/` — every top-level source package. `tools/` is included because those scripts run by hand on a real display, so a type error there would surface halfway through a capture run rather than at the keyboard. Every PySide6 attribute access in `ui/` uses the fully-qualified enum form the stubs require (e.g. `Qt.Orientation.Horizontal`, not the flattened `Qt.Horizontal`); mixing the two styles is the single largest source of `mypy` noise in a PySide6 codebase.

```bash
mypy
```

A `[[tool.mypy.overrides]]` entry relaxes `numpy.*`/`numpy` to `follow_imports = "skip"` (plus `follow_imports_for_stubs = true`): numpy's bundled stubs use PEP 695 `type` statements that only parse under `python_version >= 3.12`, which conflicts with this project's `python_version = "3.10"` target (the minimum supported runtime). `ui/panels/block_mesh_*.py`'s and `ui/panels/shape_mesh.py`'s `vtk`/`pyvista`/`pyvistaqt` imports have no stubs at all and fall back to `ignore_missing_imports = true`, so those objects type as `Any`.

**In the test suite.** `tests/test_lint.py` runs `ruff check` and `mypy` as tests (skipped when either is not installed), so a plain `python3 -m pytest -q` catches lint and type regressions; there is no CI workflow, so this is the only automated check. The same file guards two test-hygiene rules: no test module defines its own `QApplication` fixture, and every fixture that builds a widget destroys it (see [Destroying widgets in tests](#destroying-widgets-in-tests)).

### Typing the `ui/mixins/` split

`ui/main_window.py`'s `MainWindow` is built from twenty-two mixins plus `QMainWindow` (see the `ui/mixins/` entries in "Project structure" below); each mixin is a plain class with no common base at runtime; the composition only happens once `MainWindow` inherits from all of them. That is a problem for `mypy`, which type-checks each mixin module on its own — a bare `class _FileOpsMixin:` has no way to know that `self` will ever have a `.tree`, a `.state`, or a `._load_tree()`.

`ui/mixins/_protocol.py`'s `MainWindowProtocol` (a plain class inheriting `QMainWindow`, not `typing.Protocol` — mypy rejects a protocol with a non-protocol base) declares that whole combined surface: every widget/state attribute `MainWindow.__init__`/`_build_ui()` sets, and every method any mixin defines, with a signature matching the real one. Each mixin does:

```python
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ui.mixins._protocol import MainWindowProtocol as _Base
else:
    _Base = object

class _FileOpsMixin(_Base):
    ...
```

so `_Base` is `MainWindowProtocol` while mypy is looking (giving every method in the file the full attribute/method surface) and plain `object` at runtime — an inert base that leaves the mixin's real MRO, and therefore `MainWindow`'s own MRO, unchanged. `ui/mixins/_protocol.py` must never import `ui.main_window` or any `ui.mixins.*` module: that would make the mixins' `TYPE_CHECKING` base inherit from a class that, at runtime, inherits from the mixins themselves — a genuine inheritance cycle, not just a circular *import*, which mypy rejects outright. When adding a method to a mixin that other mixins will call, add its signature to `MainWindowProtocol` too (a mismatched stub signature there surfaces as a spurious "incompatible with supertype" error on the mixin's real method).

**Modules in this area.**

- `ui/mixins/_protocol.py` — mypy-only `MainWindowProtocol` every mixin's `TYPE_CHECKING` base points at, so `self.tree`/`self.state`/cross-mixin calls type-check.

## Project structure

A typical project layout is as follows.

```text
foam-dictionary-editor/
├── docs/
│   ├── DEMO_SCRIPTS.md, DEMO_SCRIPTS_ja.md  # shot-by-shot scripts of the demo movies
│   ├── SCREENSHOTS.md, SCREENSHOTS_ja.md  # annotated screenshot gallery
│   ├── OPENFOAM_VERSIONS.md, OPENFOAM_VERSIONS_ja.md  # dictionary renames between releases and forks
│   ├── SCHEMA_CANDIDATES.md, SCHEMA_CANDIDATES_ja.md  # which dictionary to write a schema for next
│   ├── foamlore-schema-spec.md, foamlore-schema-spec_ja.md  # settled requests to the foamlore generator
│   ├── demo/                         # subtitle files (*.srt) of the demo movies; the .mp4 files are not tracked
│   └── images/                       # screenshots used by the user guide and the gallery
├── tools/
│   ├── capture_screenshots.py        # rebuild the docs/SCREENSHOTS.md gallery from screenshot_specs.json
│   ├── screenshot_specs.json         # the gallery's shot list (one WindowState per image)
│   ├── capture_dialog.py             # capture the dialog shots (top-level X windows) of the gallery
│   ├── demo_driver.py                # drive and record the DEMO_SCRIPTS.md movies from demo_specs.json
│   ├── demo_paraview_profile/        # ParaView settings the takes run under (generated)
│   ├── make_paraview_demo_profile.sh  # regenerate that profile by driving a throwaway ParaView
│   ├── make_ja_srt.py                 # the Japanese caption tracks, from the English cues and DEMO_SCRIPTS_ja
│   ├── narrate.py                     # a spoken sound track for a movie, from its caption file
│   ├── narration_readings_ja.tsv      # how the Japanese narration reads each English word
│   ├── demo_specs.json               # the movies' scene list: start states, steps, narration
│   ├── generate_foam_keywords.py     # CLI wrapper around app_config/keyword_generator.py
│   ├── gen_reader_paths.py           # emit fode-reader-paths.json, FoDE's half of the version-tag oracle
│   ├── fode-reader-paths.json        # that map (generated; kept in step with the registry by a test)
│   ├── scan_foundation14_keys.py     # differential scan of collectively tagged Foundation keys
│   ├── roundtrip_corpus.py           # parse+write an installation's tutorials; count byte-identical files
│   └── site_hooks.py                 # MkDocs hooks: stage the manuals into .site-src/ for the documentation site
├── tutorials/                        # bundled example cases (GPL-3.0, see tutorials/README.md)
├── main.py
├── pyproject.toml                    # ruff and mypy configuration
├── pytest.ini                        # pytest settings (pythonpath = .)
├── _version.py                       # single source of truth for the app version
├── requirements.txt
├── requirements-dev.txt
├── requirements-packaging.txt
├── requirements-docs.txt             # MkDocs Material, for the documentation site
├── mkdocs.yml                        # documentation site: page list, theme (built by .github/workflows/pages.yml)
├── .site-src/                        # pages staged by tools/site_hooks.py at build time (only its .gitignore is tracked)
├── .github/workflows/pages.yml       # builds the site and publishes it to GitHub Pages on every push to main
├── build_linux.sh                    # PyInstaller build of foam-dictionary-editor.spec
├── foam-dictionary-editor.spec, foam_dict_editor.spec, main.spec  # PyInstaller specs
├── package.json, package-lock.json   # pins the xterm.js packages the terminal downloads at runtime (never bundled)
├── README.md
├── README_ja.md
├── USER_GUIDE.md
├── USER_GUIDE_ja.md
├── DEVELOPER.md
├── DEVELOPER_ja.md
├── RELEASE_NOTES.md
├── RELEASE_NOTES_ja.md
├── LICENSE                           # AGPL-3.0-or-later licence text
├── COPYRIGHT.txt                     # copyright and licensing notice
├── THIRD-PARTY.md                    # credits for OpenFOAM text quoted by the generated schemas (copied from foamlore)
├── .gitignore                        # ignores app_config.json, schema_config.json, .venv/, build output
├── serena_hooks_activate_project_fix.patch  # local patch for the Serena MCP session-start hook (developer tooling)
├── app_config.json                   # application settings (created when a case is first opened; git-ignored)
├── schema_config.json                # schema module list (created when schema settings are changed)
├── presets/
│   ├── standard.json                 # features: terminal + blockmesh
│   ├── no-terminal.json              # features: terminal=false, blockmesh=false
│   └── no-terminal-blockmesh.json    # features: terminal=false, blockmesh=true
├── app_config/
│   ├── __init__.py
│   ├── app_config_manager.py
│   ├── constants.py
│   ├── defaults.py
│   ├── foam_env.py                   # foam_env_dirs(env): the sourced OpenFOAM environment, read once
│   ├── json_io.py                    # load_json/save_json (atomic) and atomic_write_text
│   ├── keyword_generator.py          # scan an installation to rebuild foam_keywords.json for the highlighter
│   └── foam_keywords.default.json    # shipped highlighter keyword baseline (a generated file overrides it)
├── foam/
│   ├── __init__.py
│   ├── block_mesh_extractor.py       # vertices, hex blocks and boundary faces from a blockMeshDict
│   ├── var_resolver.py               # shared $var and #eval{} resolution: build_var_map()
│   ├── shapes.py                     # SourceShape: base dataclass of every extractor shape class
│   ├── related_mesh.py               # another case's blockMeshDict as an outline for the 3-D view (overset donors)
│   ├── extrude_model.py              # the extrude model and where each release reads its settings (Check Case, 3-D view)
│   ├── extrude_preview.py            # what an extrudeMeshDict builds: swept source patch and glyphs for the 3-D view
│   ├── topo_set_extractor.py         # renderable geometry from topoSetDict action entries
│   ├── set_fields_extractor.py       # region geometry from setFieldsDict's regions ( … ) list
│   ├── sampling_extractor.py         # probes, sample lines and planes from controlDict or a sampling dict
│   ├── snappy_hex_mesh_extractor.py  # snappyHexMeshDict geometry {} primitives and keep-points
│   ├── include_resolver.py           # Qt-free #include-family parsing and resolution
│   ├── include_expand.py             # expand_includes(): splice includes into a read-only tree copy
│   ├── tree_utils.py                 # FoamNode lookup helpers and shared box/sphere/cylinder/cone resolvers
│   ├── diff.py                       # diff_trees(a, b) / diff_trees_reverse(b, a): compare trees by key name
│   ├── boundary_patch.py             # Qt-free FoamNode operations for boundary patches
│   ├── lexer.py                      # OpenFoamLexer; '#eval{...}' braces become LBRACE/RBRACE tokens
│   ├── nodes.py
│   ├── parser.py
│   ├── utils.py
│   ├── value_parse.py                # Qt-free text to typed-value validation behind FoamTreeModel.setData
│   ├── variants.py                   # variant_base(): a suffixed variant of a known dictionary (decomposeParDict.4)
│   ├── source_spans.py               # which lines of the editor text each node occupies, after a tree edit too
│   ├── adopt.py                      # where an entry from another tree goes in this one (plan only)
│   ├── comment_toggle.py             # commenting an entry out and back: the text half
│   └── writer.py
├── model/
│   ├── __init__.py
│   ├── boundary_model.py             # BoundaryModel (QAbstractTableModel) + extract_boundary()
│   ├── case_tree_model.py            # CaseTreeModel: case navigator tree (cases marked, not descended into)
│   ├── file_list_model.py            # FileListModel (QAbstractListModel)
│   └── tree_model.py                 # FoamTreeModel(QAbstractItemModel); setData validates via value_parse
├── schemas/
│   ├── __init__.py
│   ├── _base.py
│   ├── builtin.py
│   ├── config_store.py
│   ├── block_mesh_dict.py
│   ├── control_dict.py
│   ├── fv_schemes.py
│   ├── fv_solution.py
│   ├── _turbulence_coeffs.py         # generated, vendored from foamlore: coefficients of 29 models
│   ├── _transport.py                 # generated, vendored: viscosity-model facts for transportProperties
│   ├── _generalised_newtonian.py     # generated, vendored: generalised-Newtonian coefficients
│   ├── _laminar_models.py            # generated, vendored: laminar stress-model prose (MODEL_DOCS)
│   ├── _delta_models.py              # generated, vendored: LES delta-model prose (MODEL_DOCS)
│   ├── transport_properties.py       # generated, vendored: thin, constant/transportProperties
│   ├── physical_properties.py        # generated, vendored: thin, constant/physicalProperties
│   ├── turbulence_properties_viscosity.py  # generated, vendored: viscosityModel coefficients, turbulenceProperties
│   ├── momentum_transport_viscosity.py  # generated, vendored: viscosityModel coefficients, momentumTransport
│   ├── momentum_transport.py         # generated, vendored: thin, constant/momentumTransport (Foundation v8+)
│   ├── mesh_quality_dict.py          # system/meshQualityDict: the snappy meshQualityControls table, re-keyed to the top level
│   ├── decompose_par_dict.py         # system/decomposeParDict: method/decomposer, coefficient blocks in every fork's spelling, constraints
│   ├── g.py                          # constant/g: dimensions and value
│   ├── _topo_set_sources.py          # the topoSet sources and their parameters, shared by the next two
│   ├── topo_set_dict.py              # system/topoSetDict: actions, set types, sources (Foundation 7-13, OpenCFD)
│   ├── set_fields_dict.py            # system/setFieldsDict: the regions layout and Foundation 13-14's zones layout
│   ├── _zone_generators.py           # Foundation 13-14's zone generators, shared by setFieldsDict, createPatchDict, fvConstraints
│   ├── _patch_dict.py                # a patch's own boundary-file keys, shared by the next two
│   ├── create_patch_dict.py          # system/createPatchDict: patches to make, patchInfo, constructFrom (both forks)
│   ├── create_baffles_dict.py        # system/createBafflesDict: selections and their patches, in all three spellings
│   ├── fv_constraints.py             # system/fvConstraints: constraint types and cell selection (Foundation 9-14)
│   ├── _surface_features.py          # feature-edge keys shared by the next two
│   ├── surface_feature_extract_dict.py  # system/surfaceFeatureExtractDict: OpenCFD, Foundation 7
│   ├── surface_features_dict.py      # system/surfaceFeaturesDict: Foundation's replacement, 7-14
│   ├── refine_mesh_dict.py           # system/refineMeshDict: cell selection and cutting directions, all three layouts
│   ├── region_properties.py          # constant/regionProperties: a multi-region case's regions
│   ├── extrude_mesh_dict.py          # system/extrudeMeshDict: what to extrude, the extrude models and where each release reads their settings
│   ├── snappy_hex_mesh_dict/         # package split by subdomain, one submodule each
│   │   ├── __init__.py               # merges submodule SCHEMAS dicts, re-exports TARGET_FILE
│   │   ├── _common.py                # shared SWITCH_CHOICES
│   │   ├── _structure.py             # the four control dictionaries and the sub-dicts inside them
│   │   ├── _geometry.py
│   │   ├── _castellated_mesh.py
│   │   ├── _snap_controls.py
│   │   ├── _add_layers.py
│   │   └── _mesh_quality.py
│   ├── turbulence_properties.py      # generated, vendored: thin, constant/turbulenceProperties
│   ├── turbulence_structure.py       # hand-written: simulationType, model selectors, LES deltas
│   └── registry.py
├── services/
│   ├── __init__.py
│   ├── background_run.py             # runs that outlive FoDE: detached start, pid record, stop protocol
│   ├── allrun.py                     # Allrun Steps: the case's Allrun as steps, each step's state from its log
│   ├── allrun_create.py              # Create Allrun from Logs: propose steps from log headers, render the scripts
│   ├── case_check.py                 # Check Case: a static pre-flight returning Finding/Skip codes
│   ├── case_paths.py                 # the containment test for every write into a case, per operation
│   ├── disk_stamp.py                 # DiskStamp/changed_since: has a file changed on disk since FoDE read it
│   ├── installation.py               # Installation/installation_info: fork and version from etc/bashrc
│   ├── log_advice.py                 # advise(): what a FATAL ERROR block in a log means and which file to open
│   ├── processor_deletion.py         # Delete processor* Directories: the safety checks and the deletion
│   ├── run_log.py                    # what a log on disk says: header, failed, ended, log_state()
│   ├── time_dirs.py                  # time_value()/list_time_dirs(): which names are time directories
│   ├── case_copier.py
│   ├── domain_bounds.py              # the case's extent from blockMeshDict (never polyMesh/points)
│   ├── field_integrity.py            # is one OpenFOAM output file whole? Reads the two ends of a file
│   ├── function_templates.py         # function-object templates from the user's installation, read and filled
│   ├── foam_monitor.py               # patched_foam_monitor(): foamMonitor with the gnuplot reread fix
│   ├── backup_files.py               # find_backup_files(case_dir): the <name>.bak_YYYYMMDD_HHMMSS files
│   ├── case_files_config.py
│   ├── case_fs_ops.py                # move/rename/copy/delete/new-folder for cases, with safety rules
│   ├── case_group.py                 # cases that belong together (overset main case + mesh donors), read from the scripts
│   ├── case_loader.py                # list_case_files(): fixed target lists, 0/ files, variants, root scripts
│   ├── case_scan.py                  # directory listing for the case navigator: list_subdirectories()
│   ├── include_scan.py               # the disk half of include support: etc search path, one-level scan
│   ├── example_search.py             # discover_installations()/search_examples() over tutorials/
│   ├── log_summary/                  # package: parse_log()/format_summary() for run logs
│   │   ├── __init__.py               # re-exports the dataclasses; dispatch and rendering
│   │   ├── _types.py                 # LogSummary/LogWarning/PhaseSummary + shared header/warning parsing
│   │   ├── _block_mesh.py            # blockMesh grammar: Mesh Information block
│   │   ├── _snappy_hex_mesh.py       # snappyHexMesh grammar: phases split on "Wrote mesh in"
│   │   ├── _topo_set.py              # topoSet grammar: per-set source/size collapsing
│   │   ├── _solver.py                # solver grammar: time-loop steps, residuals, Courant number, timing
│   │   └── _generic.py               # fallback grammar: tail of an unrecognised log
│   ├── plot_data/                    # package: Plot Results' data -- find_sources()/load_source()
│   │   ├── __init__.py               # re-exports
│   │   ├── _reader.py                # self-contained table/log reader; embedded in exported scripts
│   │   ├── _axes.py                  # default_x_column(): the column a data set is plotted against by default
│   │   └── _discover.py              # postProcessing/ walk, restart segments, solver logs, cache
│   ├── plot_animation.py             # Plot Results' animation: frames, fixed ranges, GIF/MP4/PNG writers
│   ├── plot_export.py                # a data set as CSV with headings + .source.txt
│   ├── plot_output.py                # where Plot Results may write; atomic writes
│   ├── lesson/                       # package: Lesson Recording -- record events, build steps, write the guide (Qt-free)
│   │   ├── __init__.py               # the package's public names and its contract
│   │   ├── _layout.py                # where a recording lives inside a case: the one place the layout is spelled
│   │   ├── _events.py                # the recorded events and their one-line JSON form (events.jsonl)
│   │   ├── _record.py                # LessonRecorder: appends events, tracks saves and commands, check_outside()
│   │   ├── _steps.py                 # build_steps(): events into FileEditStep/CommandStep/… data
│   │   ├── _edits.py                 # LessonEdits: Review Steps' edits, kept in edits.json beside the log
│   │   ├── _paths.py                 # PathMasker: the teacher's folders written as $VARIABLE and ~
│   │   ├── _render.py                # render_markdown(): the steps worded through LessonWording
│   │   └── _guide.py                 # generate_guide(): guide.md plus images/, edits applied
│   ├── plot_render.py                # draw(): a PlotSpec on a matplotlib Figure
│   ├── plot_script.py                # python_script()/gnuplot_script(): the plot as a script
│   ├── plot_spec.py                  # PlotSpec/Series/Axis + resolve(): what a plot shows
│   ├── post_process.py               # running function objects on existing results (postProcess)
│   ├── process_tree.py               # Linux /proc: what the Terminal tab's shell is still running
│   ├── solver_run.py                 # reads behind Run Solver/decomposePar and the processor* deletion check
│   └── tool_options.py               # ToolSpec option specs + build_args()/build_command() for Run * dialogs
├── i18n/
│   ├── __init__.py                   # tr(), set_language(), get_language(), available_languages()
│   └── ja.py                         # Japanese translations (LANGUAGE_NAME + TRANSLATIONS dict)
├── ui/
│   ├── __init__.py
│   ├── fonts.py                      # every font size the UI draws, derived from QApplication.font()
│   ├── icons.py                      # icon(name) → QIcon: SVGs tinted through an alpha mask
│   ├── label_fit.py                  # fit_wrapped_labels(root): give wrapped QLabels the height their width needs
│   ├── assets/icons/                 # the nine hand-authored, black-only toolbar/menu SVGs
│   ├── xterm_terminal.html           # the xterm.js page the terminal loads (font size injected)
│   ├── app_state.py                  # AppState: every shared mutable field (with DiffState/UndoState)
│   ├── case_navigation.py            # CaseNavigator: shared controller of the Cases tab and Case Browser
│   ├── viewer_dicts.py               # viewer_dict_kind(path, root): which 3-D overlay a file feeds
│   ├── theme.py                      # theme modes, every UI colour, the only module touching QPalette
│   ├── pane_minimize.py              # PaneMinimizer: one-click collapse/restore of one QSplitter pane
│   ├── plain_text.py                 # Names from a case shown as characters, never as markup (message boxes, tooltips)
│   ├── menu_builder.py               # MenuBuilder/exec_menu: context menus as (QMenu, {QAction: handler})
│   ├── allrun_text.py                # words for services/allrun's codes (states, suspicions, notes)
│   ├── allrun_create_text.py         # words for services/allrun_create's marks, skips and notes
│   ├── case_check_text.py            # sentences for services/case_check's Finding/Skip codes
│   ├── lesson_text.py                # LessonText: every tr() sentence of a Lesson Recording guide
│   ├── log_advice_text.py            # sentences for services/log_advice's Advice codes
│   ├── processor_deletion.py         # processor* deletion on a worker thread behind a progress dialog
│   ├── window_state.py               # WindowState and capture/apply of the layout choices
│   ├── worker_thread.py              # CancellableWorkerThread: progress/finished signals, cancel(), stop_and_wait()
│   ├── session_restore.py            # save/restore the layout between runs, over window_state.py
│   ├── mixins/
│   │   ├── __init__.py
│   │   ├── _background_run_ops.py    # mixin: background runs, Stop Background Run, polling, toolbar badge
│   │   ├── _allrun_ops.py            # mixin: Tools > Allrun Steps… and Create Allrun from Logs…
│   │   ├── _case_check_ops.py        # mixin: Tools > Check Case…
│   │   ├── _boundary_ops.py          # mixin: boundary view patch operations
│   │   ├── _case_ops.py              # mixin: open/reload/duplicate/save-as case, settings
│   │   ├── _case_nav_ops.py          # mixin: Case Browser / Cases-tab handlers, _close_case()
│   │   ├── _diff_ops.py              # mixin: side-by-side comparison, diff compute/clear
│   │   ├── _file_mgmt_ops.py         # mixin: create/add/backup/delete/duplicate/clean file operations
│   │   ├── _file_ops.py              # mixin: per-file load/save, directory scan helpers
│   │   ├── _foam_monitor_ops.py      # mixin: foamMonitor launch/stop/poll, gnuplot reread patch
│   │   ├── _function_object_ops.py   # mixin: Tools > Add Function Object…
│   │   ├── _menu_bar_ops.py          # mixin: builds the Case/Settings/View/Tools/Help menus
│   │   ├── _model_ops.py             # mixin: buffer/tree state, dirty tracking, parse cache
│   │   ├── _panel_ops.py             # mixin: BlockMesh panel and terminal mode toggle handlers
│   │   ├── _plot_ops.py              # mixin: Tools > Plot Results…
│   │   ├── _lesson_ops.py            # mixin: Case > Lesson Recording
│   │   ├── _processor_ops.py         # mixin: Tools > Delete processor* Directories…
│   │   ├── _tools_ops.py             # mixin: Tools-menu actions (run tools, solver, Allrun, ParaView, …)
│   │   ├── _tree_crud_ops.py         # mixin: tree entry CRUD (copy/paste, add, duplicate, comment out, delete)
│   │   ├── _tree_sync_ops.py         # mixin: editor↔tree sync (apply text to tree, reload from tree)
│   │   ├── _undo_ops.py              # mixin: snapshot-based tree undo/redo
│   │   ├── _ui_ops.py                # mixin: label updates, schema manager, help dialogs, language menu
│   │   └── _protocol.py              # mypy-only MainWindowProtocol that every mixin inherits while type-checking
│   ├── layout_constants.py
│   ├── main_window.py                # core: __init__, _build_ui and sub-builders, drag-and-drop
│   ├── dialogs/
│   │   ├── __init__.py
│   │   ├── about_dialog.py
│   │   ├── add_files_dialog.py
│   │   ├── allrun_steps_dialog.py    # AllrunStepsDialog: non-modal list of the Allrun's steps and their states
│   │   ├── boundary_edit_dialog.py
│   │   ├── _case_dest_dialog.py      # _CaseDestDialogBase: shared UI of Duplicate Case and Save As New Case
│   │   ├── case_browser_dialog.py    # CaseBrowserDialog: non-modal two-pane case browser
│   │   ├── case_check_dialog.py      # CaseCheckDialog: non-modal list of Check Case's findings
│   │   ├── case_library_dialog.py
│   │   ├── clean_backups_dialog.py
│   │   ├── create_allrun_dialog.py   # CreateAllrunDialog: the proposed steps as a checklist beside script previews
│   │   ├── data_file_viewer.py       # DataFileViewer: read-only view of a Plot Results data file
│   │   ├── duplicate_case_dialog.py  # DuplicateCaseDialog: "_copy" suffix, copies all files by default
│   │   ├── export_stl_dialog.py      # ExportStlDialog: write checked viewer shapes to .stl files
│   │   ├── find_examples_dialog.py   # FindExamplesDialog: non-modal tutorial search in a QThread
│   │   ├── foam_monitor_dialog.py    # FoamMonitorDialog: file picker + foamMonitor options
│   │   ├── function_object_dialog.py  # FunctionObjectDialog: template tree, generated form, live preview
│   │   ├── generate_keywords_dialog.py  # GenerateKeywordsDialog: runs keyword_generator in a QThread
│   │   ├── keyboard_shortcuts_dialog.py
│   │   ├── lesson_note_dialog.py     # LessonNoteDialog: Lesson Recording > Add Note…
│   │   ├── lesson_review_dialog.py   # LessonReviewDialog: non-modal Review Steps (hide, move, merge, comment)
│   │   ├── lesson_start_dialog.py    # LessonStartDialog: variable name and folder, with a live path preview
│   │   ├── line_settings_dialog.py   # LineSettingsDialog: one plotted line's label, x column, style
│   │   ├── log_summary_dialog.py     # LogSummaryDialog: non-modal Summary / Raw Log viewer
│   │   ├── manage_extra_files_dialog.py
│   │   ├── openfoam_resources_dialog.py
│   │   ├── plot_results_dialog.py    # PlotResultsDialog: non-modal plot window (matplotlib)
│   │   ├── processor_delete_dialog.py  # ProcessorDeleteDialog: the Delete processor* confirmation
│   │   ├── rename_boundary_dialog.py  # Rename Boundary dialog + find_rename_targets() scanner
│   │   ├── reset_settings_dialog.py
│   │   ├── run_tool_dialog.py        # RunToolDialog: generic options dialog for the Run * actions
│   │   ├── run_post_process_dialog.py  # RunPostProcessDialog(RunToolDialog): function list, through-the-solver
│   │   ├── run_solver_dialog.py      # RunSolverDialog(RunToolDialog) + ExecutableChoice
│   │   ├── save_as_new_case_dialog.py  # SaveAsNewCaseDialog: "_new" suffix, app-visible files by default
│   │   └── schema_manager_dialog.py
│   ├── panels/
│   │   ├── __init__.py
│   │   ├── _shape_overlay_menu.py    # _ShapeOverlayMenu: the checkable per-shape overlay menu
│   │   ├── _view_image_export.py     # Save Image dialog and the screenshot write
│   │   ├── block_mesh_panel.py       # 3-D viewer panel (pyVista/VTK) for blockMesh and the overlays
│   │   ├── block_mesh_renderer.py    # BlockMeshRenderer: the VTK render pipeline (RenderSettings)
│   │   ├── boundary_view_panel.py
│   │   ├── case_nav_panel.py         # CaseNavPanel: the Cases tab beside the file list
│   │   ├── comparison_tree_panel.py  # read-only reference-case tree; emits use_value_requested(FoamNode)
│   │   ├── detail_panel.py
│   │   ├── editor_panel.py
│   │   ├── file_list_panel.py
│   │   ├── shape_mesh.py             # Qt-free shape geometry: make_shape_mesh() and clipping
│   │   └── terminal_panel.py         # TerminalPanel wrapper: mode_changed signal, xterm/simple toggle logic
│   └── widgets/
│       ├── __init__.py
│       ├── elided_label.py           # ElidedLabel: a one-line label shortened to its width, so a long path cannot widen the window
│       ├── code_editor.py
│       ├── _checkable_list.py        # checked_items()/set_all_check_states() for checkable lists
│       ├── flow_layout.py            # FlowLayout: wrapping toolbar layout
│       ├── installation_selector.py  # InstallationSelector: installation combo + Browse…
│       ├── related_cases_bar.py      # RelatedCasesBar: the strip naming the cases that belong with the open one
│       ├── _foam_highlighter.py      # FoamHighlighter: OpenFOAM token colouring
│       ├── _simple_terminal_widget.py  # SimpleTerminalWidget: QProcess-based terminal (no WebEngine)
│       └── _xterm_widget.py          # PtyBackend, TerminalBridge, XtermTerminalWidget (Unix + WebEngine)
└── tests/                            # mirrors the package layout; see "Test coverage notes"
```

Each file carries a one-line summary. The detail that used to sit in these comments now lives in the topic sections: [Tools menu](#tools-menu), [3-D viewer overlays](#3-d-viewer-overlays), [Schema system](#schema-system), [UI conventions](#ui-conventions) and [Documentation tooling](#documentation-tooling). `tests/` mirrors the package layout; the per-file list is [Test coverage notes](#test-coverage-notes).

### Documentation map

| File | Role |
|---|---|
| `README.md` | Short introduction: installation, quick-start workflow, and a condensed feature overview whose group headings deep-link into the user guide. |
| `USER_GUIDE.md` | Full feature reference. **When adding a user-visible feature, also add it to the "Where to Find Things" table and the Contents list** — these navigation aids drift silently otherwise. |
| `DEVELOPER.md` | This file: project structure, internals, dev setup, and testing. |
| `RELEASE_NOTES.md` | User-facing change log; new entries accumulate under `## Unreleased` and the heading is renamed to a version number on release. |
| `docs/SCREENSHOTS.md` | Annotated screenshot gallery of the main window, BlockMesh 3-D overlays, and key dialogs/menus. |
| `docs/DEMO_SCRIPTS.md` | Shot-by-shot scripts for the demo movies, and how to record them. Each is a runnable scene in `tools/demo_specs.json`, so a script and the take it produces cannot drift apart. |
| `docs/OPENFOAM_VERSIONS.md` | User-facing: the dictionary-file renames between OpenFOAM releases and between the forks, measured from the tutorial trees. The source of the both-spellings rule in `services/case_loader.py`. |
| `docs/SCHEMA_CANDIDATES.md` | Which dictionary to write a schema for next, ranked by measured frequency and key count, and whether each should be hand-written here or generated by foamlore. |
| `docs/foamlore-schema-spec.md` | The settled half of the exchange with foamlore: every request FoDE made of the generator, numbered, with what was measured and decided. New requests go in foamlore's `HANDOFF.md`, not here. |
| `THIRD-PARTY.md` | Credits for the OpenFOAM documentation the generated schema modules quote. Copied from foamlore by `revendor.sh`; do not edit here. |
| `tutorials/README.md` | Where each bundled example case comes from and what it exercises. |

Every English document has a Japanese counterpart (`*_ja.md`) except `THIRD-PARTY.md` and `tutorials/README.md`, which are English only. Japanese docs keep menu labels and other UI strings in English.

## Parser and data model

This section describes how a dictionary file becomes a `FoamNode` tree and back: which node types the parser produces, how it classifies values and recovers from errors, and how the writer reproduces untouched text exactly.

**Modules in this area.**

- `foam/boundary_patch.py` — Qt-free `FoamNode` operations for boundary patches: `value_complexity`/`get_patch_type`/`patch_inner_text`/`parse_patch_content` (patch content read and parse for the edit dialog) and `find_rename_targets` (scans a set of parsed roots for `boundary_entry` and `boundaryField` dictionary nodes matching a name).
  - Moved out of `ui/dialogs/boundary_edit_dialog.py` and `ui/dialogs/rename_boundary_dialog.py` — they were Qt-free logic living in `QDialog` modules, imported across packages as underscore-privates; shared by `ui/panels/boundary_view_panel.py` and `ui/mixins/_boundary_ops.py` too.
- `foam/lexer.py` — `OpenFoamLexer`; `_read_directive` stops at '{' so `#eval{...}` braces become `LBRACE/RBRACE` tokens for correct depth tracking.
- `foam/value_parse.py` — Qt-free text -> typed-value validation backing `FoamTreeModel.setData`: `parse_text_for_node_type(node_type, text)` re-parses a string against a `node_type` (int promoting to scalar on a float-looking string, `vector`/`int_list`/`scalar_list` via `parse_parenthesized_numbers`, `box_pair` via `foam/utils.parse_box_pair`, bool word matching, string types passing through); `set_node_value(node, value)` is the full contract — mutates `node.value`/`node_type`/`modified` in place and returns whether the edit was accepted, which `model/tree_model.py`'s `setData` uses verbatim to decide `dataChanged` vs. `edit_rejected`.
- `foam/source_spans.py` — Qt-free: where each node stands in the text the editor holds. `parsed_spans(root)` reads the nodes' parse lines; `written_spans(root, text)` re-parses the text the writer made and pairs the two trees (None past `MAX_TEXT_CHARS`); `deepest_at(root, line, spans)` is Find in Tree's lookup. See [Tree-to-editor sync](#tree-to-editor-sync).
- `model/tree_model.py` — `FoamTreeModel(QAbstractItemModel)`; `setData`'s Value-column validation is delegated to `foam/value_parse.set_node_value`, keeping `node_type/text` parsing Qt-free.

### Node types

`foam/nodes.py`'s `NodeType` `Literal` is the definitive list of valid `node_type` values; `mypy` flags any assignment or comparison against a value outside that set. The table below says what each value means.

**Leaf value types** — set by `_classify_value` in `foam/parser.py` and `classify_parenthesized_value` in `foam/utils.py`:

| `node_type` | `value` Python type | Condition |
|---|---|---|
| `int` | `int` | bare integer token (`"."` and `"e"` absent) |
| `scalar` | `float` | bare float token |
| `bool` | `str` | single token in `BOOL_WORDS`: `true` / `false` / `on` / `off` / `yes` / `no` |
| `word` | `str` | any other single token (fallback) |
| `string` | `str` | double-quoted token (`"…"`) |
| `macro` | `str` | token starting with `$` |
| `compound` | `str` | multiple space-separated tokens (no parens) |
| `nonuniform_list` | `str` | `nonuniform List<T> N (…)` — a special case detected before `compound` |
| `vector` | `list[float]` (len 3) | `(x y z)` — exactly 3 numeric tokens in parens |
| `int_list` | `list[int]` | `(a b …)` — all integer tokens in parens |
| `scalar_list` | `list[float]` | `(a b …)` — all numeric tokens in parens, not exactly 3 |
| `raw_list` | `str` (inner text) | `(…)` with mixed or nested content |
| `box_pair` | `list[list[float]]` (2×3) | `(x y z) (x y z)` — only for the `box` key |
| `valueless` | `None` | a key followed directly by `;` — `fluxRequired { p; pcorr; }`, `cache { grad(U); }` — where OpenFOAM reads the names as a set and the key carries the whole meaning. Decided in `_parse_entry` before `_classify_value` runs; written back as `key;` |
| `code` | `str` | a value holding a `#{ … #}` block — the C++ of `code #{ … #};`, an `#eval #{ … #}` expression — kept exactly as written, line breaks included, so a `//` in the code cannot swallow the rest once joined. Decided in `_parse_entry` from the lexer's `VERBATIM` token, before `_classify_value` runs, so parentheses in it never make a vector or list. Shown on one line in the tree and not editable there (edited as text); `build_var_map`/`resolve_scalar` evaluate an `#eval #{ … #}` like `#eval{ … }` |

**Structural types** — set by `_parse_entry` / `_parse_dictionary_entry` / `_parse_named_dict_block`:

| `node_type` | Description |
|---|---|
| `dictionary` | `key { … }` block; `value=None`, children populated |
| `field_value_block` | `defaultFieldValues / fieldValues ( … );` |
| `field_value` | item inside a `field_value_block` |
| `region_block` | `regions ( … );` whose content is named dicts — decided by a lookahead, since `constant/regionProperties` uses the same key for a plain list and falls through to `raw_list` |
| `region_entry` | named `{ … }` entry inside a `region_block` |
| `boundary_block` | `boundary ( … );` in `blockMeshDict` |
| `boundary_entry` | named `{ … }` entry inside a `boundary_block`. A `boundary_block` may also hold `directive_entry` children: a `#include` standing in for patches (`boundary ( #include "…caseBoundary" outlet { … } );`) is parsed as its own child rather than failing the block, so the patches around it keep their structured parse |
| `action_list` | `actions ( … );` in `topoSetDict`, and `patches ( { … } … );` in `createPatchDict` (the latter only when a lookahead sees `{` after the `(`, so a word list `patches (inlet outlet);` stays `raw_list`); `value=None`, children are `action_entry` nodes |
| `named_dict_list` | optional parenthesised list of named dicts — `sets ( y0.1 { … } … );` / `surfaces ( … );` (classic sampleDict style); produced only when a lookahead sees `name {` after the `(`, so plain word lists (`sets (setA setB);`) keep parsing as `raw_list` |
| `named_dict_entry` | named `{ … }` entry inside a `named_dict_list` |
| `action_entry` | anonymous `{ … }` block inside an `action_list`; `name=""`, children are the dict entries |
| `block_list` | `blocks ( … );` in `blockMeshDict`; `value=None`, children are `block_entry` nodes. Produced only when a lookahead sees a list whose entries all start with a word in `BLOCK_SHAPE_WORDS` (currently just `hex`, optionally behind a `name <blockName>` prefix); anything else — an empty list, a plain word list, a non-`hex` shape — keeps parsing as `raw_list`. May also hold `directive_entry` children: an `#include` contributing blocks from another file is kept as its own child so the blocks around it still get rows (a list of nothing but directives has no blocks to explode and stays `raw_list`) |
| `block_entry` | one block inside a `block_list`; `name=""`, `value` is the whole normalised block text (`hex (…) (…) simpleGrading (…)`). Cell counts and grading stay in the value string rather than becoming children — nothing consumes them yet and the grading grammar varies too much to model. Row order matches the 3-D viewer's block index, which is why only `hex` explodes; where a `directive_entry` shares the list, `foam/utils.py`'s `block_number` subtracts it so both sides still agree (see "Block numbering with an `#include`" below) |
| `directive_entry` | `#include`, `#inputMode`, etc.; `name=""` |
| `macro_entry` | a macro reference standing alone as a statement; `name=""`, `value` is the reference without its terminator. Four spellings, all one node type: `$p;`, a bare `$p` (OpenFOAM accepts a macro as a complete statement inside a dictionary, as in `maxX { $minX }`), and either of those braced with an optional scope path (`${../_bladeForces}`). The trailing `;` is optional at parse time and is *not* stored in `value`, so the writer reads it back off `raw_text` (`_macro_suffix`) rather than always appending one — otherwise editing a bare `$p` would silently add a `;` the file never had |
| `unknown_raw_entry` | fallback when a parse attempt fails; raw text stored verbatim in `value` |

### Classification logic

`_classify_value(key, text)` (`foam/parser.py`) is called for every non-brace, non-special-paren entry. Priority order:

1. **`box_pair`** — only when `key == "box"` and `parse_box_pair(text)` in `foam/utils.py` succeeds.
2. **Parenthesised** — delegates to `classify_parenthesized_value` (`foam/utils.py`): returns `vector` (exactly 3 floats), `int_list` (all integers), `scalar_list` (all floats, not 3), or `raw_list` (anything else).
3. **`string`** — starts and ends with `"`.
4. **`macro`** — starts with `$`.
5. **Space-containing** — `nonuniform_list` if it begins `nonuniform List…`, otherwise `compound`.
6. Single token: `int` → `scalar` → `bool` (token in `BOOL_WORDS`) → `word` (fallback).

Before `_classify_value` runs, `_try_parse_special_parenthesized_entry` gets first refusal on any `key ( … );` entry. It consults five tables in order, each with its own entry shape:

| Table | Entry shape | Lookahead? |
|---|---|---|
| `_NAMED_BLOCK_PARAMS` | `name { … }` | no — the key alone decides |
| `_ANONYMOUS_BLOCK_PARAMS` | `{ … }` | no |
| `_OPTIONAL_ANONYMOUS_BLOCK_PARAMS` | `{ … }` | yes — `_looks_like_anonymous_dict_list` |
| `_OPTIONAL_NAMED_BLOCK_PARAMS` | `name { … }` | yes — `_looks_like_named_dict_list` |
| `_POSITIONAL_BLOCK_PARAMS` | `hex ( … ) ( … ) simpleGrading ( … )` | yes — `_looks_like_block_list` |

The three lookaheads are non-consuming (they restore `self.index` in a `finally`), so a rejected entry falls through to the ordinary value path having consumed nothing — which is what lets `sets`/`blocks`/`patches` be a structured block in one file and a plain `raw_list` in another. `patches` needs it twice over: createPatchDict's top-level list of dictionaries holds, inside each entry, a `patches (inlet outlet);` word list of its own.

### Re-parse triggers

The parser runs (and the tree is rebuilt) at exactly two moments:

- **File open** — when a file is selected in the file list or loaded programmatically.
- **Apply Text to Tree** — the manual button in the bottom tab bar's top-right corner.

There is no automatic re-parse on keystroke or on file save. After a manual edit in the text editor the tree no longer describes the text; this is indicated by the "Auto-scroll editor (stale)" label until the tree is parsed from the text or written into it again.

### Error recovery

**What is not an error.** Three forms OpenFOAM accepts are parsed rather than recovered from: a stray `;` closing a dictionary (`divSchemes { … };`), a bare `$macro` with no `;`, and a `boundary`/named-dict, anonymous-dict or `fieldValues` list with no `;` after its `)` (`_expect_closing_semicolon` — Foundation 7–9's dsmcFoam `freeSpaceStream` and `supersonicCorner` close `boundary ( … )` that way, and v2606's blockMesh meshes them with every patch). A `blocks` list keeps its `;`: `_scan_block_segments` admits only a list followed by one, so `blocks ( hex … ) tail;` stays a value. Measured over 15 local tutorial trees, the optional `;` changes the parse of exactly those six files and nothing else, and every file still writes back byte for byte. Its last trigger gone, `block_mesh_extractor.py`'s raw-text boundary fallback was deleted (2026-12-04).

When `_parse_entry` raises a `ParseError`, the parser backtracks to `start_index`, records the error in `self.errors`, and calls `_parse_unknown_raw_entry`. That method consumes tokens up to the next `;` or line boundary, wraps the raw text in an `unknown_raw_entry` node, and continues parsing. The file remains usable; the verbatim text is written back on save. After parsing, `OpenFoamParser.errors` contains all recovery events; the caller reports the count in the status bar as "N unrecognized entries."

### FoamNode field semantics

`FoamNode` (`foam/nodes.py`) carries several fields beyond `name`, `node_type`, and `value` that the parser and writer use together:

| Field | Type | Purpose |
|---|---|---|
| `modified` | `bool` | Set to `True` by `FoamTreeModel.setData` when a key or value changes. Drives the writer's regeneration decision. |
| `raw_text` | `str` | The original source text for the node, captured by `_finalize_node` and `_parse_dictionary_entry`. Used verbatim by the writer for unmodified nodes. |
| `leading_trivia` | `list[str]` | Whitespace and comments that appear before the node in the source, including the newline that ended the *previous* entry's line. Restored by `_with_leading_trivia` in the writer to preserve blank lines between entries. See "Trivia ownership" below. |
| `trailing_trivia` | `list[str]` | Root node only: the trivia after the last entry, i.e. the closing `// ****` footer banner and the blank lines before it. Re-emitted by `write_root`. |
| `closing_trivia` | `list[str]` | On a block (a dictionary, or a parenthesised list of entries): the trivia between its last entry and its closing brace. No child owns it — a child's `leading_trivia` is what stands *before* it — so a block the writer regenerates re-emits it through `_closing_comments`, when it holds a comment. Empty on leaves. |
| `inline_comment` | `str` | The `// …` or `/* … */` comment immediately following the value on the same line. Collected by `_collect_inline_comment` and reproduced by the writer. |
| `source_line` / `source_end_line` | `int` | 1-based line numbers in the text the node was parsed from, set by `_token_line`. `0` means the node was added in the tree — the writer reads it that way (`_continues_previous_line`), so nothing may rewrite it after a tree edit. The lines of the text now in the editor are kept beside the tree instead: see [Tree-to-editor sync](#tree-to-editor-sync). |

### Writer raw_text passthrough

`_write_node` (`foam/writer.py`) skips regeneration entirely when three conditions hold:

```python
if not node.modified and node.raw_text and not _has_modified_descendant(node):
    return _with_leading_trivia(node, node.raw_text)
```

When all three are true the original source text is emitted verbatim, preserving formatting, inline comments, and exact whitespace. Only nodes where `modified=True` (or containing a modified descendant) are regenerated. A "Reload from Tree" on an unedited file therefore produces byte-identical output for every entry captured with `raw_text`.

`_has_modified_descendant` recurses through `node.children` for most types. For `field_value_block` it also checks `node.value` directly (see below).

### Trivia ownership

The passthrough above only reproduces the source verbatim because parser and writer agree on who owns the whitespace *between* entries:

> **A node's text ends at its last content character.** The newline that terminates that line is not part of the node — it belongs to whatever comes next: the following sibling's `leading_trivia`, or the enclosing block's closing brace.

So `raw_text` for `scale 0.001;` ends at the `;`, and the `\n\n` separating it from the next entry is that next entry's `leading_trivia`. The consequence is that `"".join(node.leading_trivia) + node.raw_text`, concatenated over `root.children`, reconstructs the source byte for byte.

Two pieces follow from this:

- **`root.trailing_trivia`** (`foam/nodes.py`) holds the trivia left after the last entry — for a normal OpenFOAM dictionary, the blank lines and the closing `// ****` footer banner. It attaches to no node, so `parse()` parks it on the root and `write_root` re-emits it last. It is the only place this field is used; every other node's trailing whitespace is the next node's `leading_trivia`.
- **`closing_trivia`** (`foam/nodes.py`) is the same idea one level down: what stands between a block's last entry and its closing brace. An unmodified block never needs it (`raw_text` spans the braces), but a block regenerated because something inside it changed used to come back without the comments there — typically a run of commented-out entries, lost from the edited dictionary and from every dictionary enclosing it. `_write_block` now emits it verbatim, less the indentation of the closer's own line, which it generates; whitespace alone is not kept. A comment between a list entry's name and its `{` (`bottom  // face 2`) is that entry's `inline_comment`, as for a plain dictionary. `tests/foam/test_writer_closing_comments.py` pins both.
- **`_join`** (`foam/writer.py`) concatenates rendered parts and inserts a line break only for parts that cannot space themselves — nodes added in the tree, and the writer's own synthetic braces and headers. It must not decide this by inspecting the string: the separator between two entries can legitimately be a single space (`x1 14; x2 6;`), which is indistinguishable from generated indentation. Hence `_part` passes the flag explicitly.

  A node with no `leading_trivia` is *not* automatically one that needs a break. It can equally be a parsed node that abutted its predecessor with nothing between them at all — the stray `;` some dictionaries close with (`divSchemes { … };`) is its own entry and has to stay on the `}` line. `_continues_previous_line` tells the two apart by `source_line`, which only a parsed node has, and `_write_inline_entry` consults it again to suppress the indent it would otherwise prepend (`}    ;`).

- **`_own_indent`** (`foam/writer.py`) decides the indentation of a node's *own first line*, and is the counterpart to the rule above. `_with_leading_trivia` already re-emits the source's indentation verbatim, so a renderer that also prepends `_indent(indent)` indents the line twice — which is exactly what regenerating a nested entry used to do: editing `nCorrectors` inside `PIMPLE { … }` moved it from four spaces to eight. Every helper that starts a line goes through `_own_indent` now (`_write_block`'s name/opener, `_write_field_value_block`, `_write_simple_entry`, `_write_inline_entry`, `_write_block_entry`); the openers and closers the writer generates *below* that first line keep the plain `_indent(indent)`, because they have no trivia of their own.

  The rule is: no indent when the trivia already ends in a space or tab, or when the node continues the previous line; otherwise the generated indent — which is what a node added in the tree needs, and what an entry the source wrote at column 0 gets.

- **`_key_gap`** (`foam/writer.py`) is the whitespace between a simple entry's key and its value. A regenerated entry used to get one space, so editing `endTime` in a dictionary with its values in one column wrote `endTime 0.7;` out of line with the rest. It now keeps the gap its `raw_text` had; after a rename the gap changes by what the key gained or lost (never below one space), and a gap holding a tab or a line break is kept as written. `tests/foam/test_writer_key_gap.py` pins it.

`write_root` appends nothing of its own — a source file that ends without a final newline round-trips without one. **The writer has no "tidy the file on save" policy, and must not acquire one:** saving an unedited tutorial case has to leave the file byte-identical, and saving an edited one has to rewrite only the edited entries.

Until this was fixed, it did neither. `write_root` force-appended `\n` to every chunk, double-counting the newline the next node's trivia already carried; two `re.sub` band-aids (`MAX_CONSECUTIVE_NEWLINES` and `re.sub(r'\n{2,}$', '\n', leading)`) papered over the doubling but were lossy — they collapsed real blank-line runs, shifted the blank line around the `// * * *` banner, and, together with `parse()` discarding the EOF trivia, dropped the footer banner outright. Every one of the 439 parseable `system/blockMeshDict` files in the OpenFOAM v2512 tutorials was rewritten on save. `tests/foam/test_writer_roundtrip.py`'s `_CORPUS_SHAPED_DICT` pins the shape the older fixtures lacked (banner, multi-blank gaps, footer), which is why the tests passed throughout.

`tools/roundtrip_corpus.py` measures this over a whole OpenFOAM installation, so the figure in the release notes can be re-derived rather than taken on trust:

```bash
python3 tools/roundtrip_corpus.py --dir /usr/lib/openfoam/openfoam2512
```

It walks every file under a tutorial case's `system/`, `constant/`, `0/` and `0.orig/` and reports how many parse and how many write back identical; `--list-differing` names the ones that do not. On v2512 it reads 9620 files, parses all 9620, and round-trips all 9620. Before the trivia-ownership fix the same corpus round-tripped 286; the parseable count was 9501 until the macro-entry fix (braced `${…}` references and the optional `;`) closed the last 119.

### `field_value_block` children in `value`

`field_value_block` is the only structural type that stores its child nodes in `node.value` (a `list[FoamNode]`) rather than `node.children`. `FoamTreeModel._child_list` (`model/tree_model.py`) handles this special case:

```python
if node.node_type == "field_value_block":
    return node.value if isinstance(node.value, list) else []
return node.children
```

`node.children` is always an empty list for `field_value_block` nodes. Code that recurses over a tree generically must iterate `node.value` for this type. The writer (`foam/writer.py`) and `_has_modified_descendant` both do this explicitly.

## Schema system

Schema modules supply the Detail pane with key descriptions, supported-version text, and value choices. The runtime registry and the base dataclasses live in `schemas/`.

### Writing a schema module

A schema module defines two module-level names. `TARGET_FILE` is the dictionary file name the module applies to (`"controlDict"`); use the tuple `TARGET_FILES` when the same entries apply to several names, as for a dictionary OpenFOAM renamed between releases (`("turbulenceProperties", "momentumTransport")`), remembering that every named file receives the same table. `SCHEMAS` is a `dict[str, KeySchema]`. Several modules may target one file: their tables are merged, and a module loaded later wins on a key both define, which is how the turbulence schemas put structural keys in one module and coefficients in another. The registry imports each configured module and reads these two names, so any module that follows the convention can be added through **Settings > Manage Schema Modules…** (**Add Module from File**) with no other configuration.

The fields of `KeySchema` and `ChoiceItem` are the reference in [KeySchema and ChoiceItem](#keyschema-and-choiceitem). A minimal module:

```python
from schemas._base import ChoiceItem, KeySchema, FOUNDATION_SERIES, OPENCFD_SERIES

TARGET_FILE = "myDict"

SCHEMAS = {
    "myKey": KeySchema(
        key="myKey",
        label="My Key",
        description="Controls what myKey does.",
        supported_in=(FOUNDATION_SERIES, OPENCFD_SERIES),
        choices=(
            ChoiceItem("optionA", "Use option A."),
            ChoiceItem("optionB", "Use option B."),
        ),
    ),
}
```

Keys in `SCHEMAS` are plain (`"startFrom"`) or context-qualified with a dotted prefix, so identically named keys in different sub-dictionaries do not collide: `"snapControls.nRelaxIter"` matches when the node's direct parent is `snapControls`. Where the parent's name is user-defined (an entry inside `refinementSurfaces`, `refinementRegions` or `layers`) the prefix is the grandparent instead: `"refinementSurfaces.level"`, `"layers.nSurfaceLayers"`. The full lookup order, including wildcards and the closed-namespace rule, is under [SchemaRegistry](#schemaregistry).

**Built-in modules.** `schemas/builtin.py`'s `get_default_schema_config()` lists the modules loaded by default: `control_dict`, `fv_schemes`, `fv_solution`, `block_mesh_dict`, the `snappy_hex_mesh_dict/` package, `mesh_quality_dict`, `decompose_par_dict`, `g`, `topo_set_dict`, `set_fields_dict`, `create_patch_dict`, `create_baffles_dict`, `fv_constraints`, `surface_feature_extract_dict`, `surface_features_dict`, `refine_mesh_dict`, `region_properties`, `extrude_mesh_dict`, `turbulence_structure`, and the generated `turbulence_properties`, `momentum_transport`, `transport_properties`, `physical_properties` and the two `*_viscosity` modules, in that order. `schema_config.json` records the list the user has chosen; it is created the first time schema settings change (or settings are reset), and until then the defaults are served from memory without writing to disk. It looks like this:

```json
{
  "schema_modules": [
    "schemas.control_dict",
    "schemas.fv_schemes"
  ]
}
```

Defaults are merged into a saved list rather than replaced; see [Config: defaults are merged, not replaced](#config-defaults-are-merged-not-replaced).

### KeySchema and ChoiceItem

`schemas/_base.py` defines two frozen dataclasses that schema modules import:

```python
@dataclass(frozen=True)
class ChoiceItem:
    value: str
    description: str
    supported_in: tuple[str, ...] = ()
    note: str = ""
    status: KeyStatus = "valid"
    use_instead: str = ""
    deprecated_since: str = ""

@dataclass(frozen=True)
class KeySchema:
    key: str
    label: str
    description: str
    supported_in: tuple[str, ...] = ()
    note: str = ""
    choices: tuple[ChoiceItem, ...] = ()
    status: KeyStatus = "valid"
    use_instead: str = ""
    renamed_from: tuple[str, ...] = ()
    deprecated_since: str = ""
    default: str = ""
    required: bool = False
    only_in_files: tuple[str, ...] = ()
```

The display fields of a `KeySchema` map onto the Detail pane as follows.

| Field | Type | Shown as |
|---|---|---|
| `key` | `str` | the dictionary key described (equal to the `SCHEMAS` key for plain entries) |
| `label` | `str` | short label in the Detail pane header |
| `description` | `str` | the **Key Help** field |
| `supported_in` | `tuple[str, ...]` | the **Key Supported In** field |
| `note` | `str` | the **Key Note** field |
| `choices` | `tuple[ChoiceItem, ...]` | the **Choices** drop-down |

`ChoiceItem` has `value`, `description`, `supported_in`, `note`, `status`, `use_instead` and `deprecated_since`. The `KeySchema` fields beyond the display ones: `use_instead` is the current key name for `renamed` and the key OpenFOAM actually reads for `ineffective`; `renamed_from` lists historical spellings so a schema can be found from an old name; `default` is what OpenFOAM uses when the key is absent, where empty means "not recorded here" rather than "no default"; `required` says the reader has no fallback, and is mutually exclusive with `default`; `only_in_files` restricts a key to some of the module's `TARGET_FILES` (empty means all of them) and is derived from `supported_in`, with a test asserting the two agree. The fields are documented in `schemas/_base.py`.

`_base.py` exports pre-built version strings: `FOUNDATION_V7` … `FOUNDATION_V14`, `OPENCFD_V2106` … `OPENCFD_V2606`, a handful of ranges (`FOUNDATION_V8_V14` … `FOUNDATION_V12_V14`, `FOUNDATION_V7_V13`, `FOUNDATION_V7_V8`) and the collective labels `FOUNDATION_SERIES`, `OPENCFD_SERIES` and `BOTH`. Choosing between them:

- **A collective label** for anything in the shared `finiteVolume`/`lduMatrix` libraries. Tagging such a key with one release reads in the Detail pane as "only available there"; 61 entries once told OpenCFD users that core keys were Foundation-only.
- **Not for free.** A collective label exempts a key from naming one release, not from being measured: its span is a verification record, earned by auditing the entries across Foundation 7-13 and OpenCFD v2106-v2606, so a new release does not extend it. `FOUNDATION_SERIES` reaches v14 because `tools/scan_foundation14_keys.py` measured it there.
- **A closed span plus `deprecated_since`** for a key measured and found absent, which says we looked. `FOUNDATION_V7_V13` on `processorAgglomerator` is the one case today. `OPEN_ENDED_SERIES` names labels that stop where the measuring stopped rather than where the fork did, so the Detail pane qualifies them; it is empty, and `tests/ui/test_supported_in_caveat.py` enforces the rule for putting one back (`docs/foamlore-schema-spec.md` item 9).
- **A range on a choice value** for a value one fork renamed: `FOUNDATION_V7_V8` on `generalizedNewtonian`, which Foundation renamed at v9 while OpenCFD still registers the old spelling as its only one. The choice keeps `status="valid"` beside `OPENCFD_SERIES`, since `renamed` would tell an OpenCFD user to write a spelling that does not work for them; `deprecated_since` records the measured Foundation end, which keeps the label out of `OPEN_ENDED_SERIES`.

### Recording what a key *is*: the `status` field

Real dictionaries are full of names that are no longer current, or that never worked. `KeyStatus` is one of three values, and the Detail pane words its provenance line from it (`DetailPanel._apply_provenance`):

| status | meaning | example |
|---|---|---|
| `valid` | a current key | `scale` |
| `renamed` | a historical spelling; `use_instead` names the successor and `deprecated_since` the version | `convertToMeters` → `scale` (v1012) |
| `ineffective` | appears in official tutorials but no reader consumes it, so writing it does nothing | `minFlatness` → `minFaceFlatness` |

A renamed or ineffective key is **kept**, not deleted — a user whose case contains the old name needs to be told what it is. `renamed_from` goes on the *current* key and lists its historical spellings.

### What happens when a key is omitted: `default` and `required`

Two more fields, answering one question, so the Detail pane gives them a single **If Omitted** row (`_if_omitted_text`). `default` is what OpenFOAM falls back to, spelled as the source spells it. `required` says there is no fallback at all: omitting the key is an error. They are **mutually exclusive**, and `tests/schemas/test_default_and_required.py` fails if any schema sets both.

The rule that keeps them honest: **a fact goes in `default`/`required` or in `description`, never both.** `description` says what the key *means*; these say what happens if you leave it out. An empty `default` is therefore *silence*, not a claim — the generated turbulence modules carry their defaults in prose and leave the field empty, so reading `""` as "no default exists" would mark every one of them required. Only `required=True` asserts absence.

`required` is the field that earns its place, and `CrossPowerLaw.C:71-78` is why: it reads `nu0`, `nuInf`, `m` and `n` with no fallback, and before this the only way to say so was a sentence no code could act on. Being machine-readable, `required` can back a future "your case omits a key OpenFOAM needs" check; a prose default cannot. `default` is the weaker of the two — it mainly lets the generated prose stop duplicating a fact the schema already holds. Neither field goes on `ChoiceItem`: a default belongs to a key, not to one of its values.

Where the rename data comes from: OpenCFD declares renames machine-readably as `getCompat("newName", {{"oldName", apiVersion}})`, and Foundation as `lookupBackwardsCompatible<T>({"newName", "oldName"})`. The extraction is **generated, not hand-transcribed**: foamlore's `facts/tools/scan_renames.py` scans both call families across all nineteen checkouts into `facts/derived/renames.json`, and `render_renames.py` turns that into the table spliced into [docs/OPENFOAM_VERSIONS.md](docs/OPENFOAM_VERSIONS.md)'s generated `renames-table` region. Measured over the current scope it finds **21 distinct pairs with none unresolved**. Some survive only in older trees because the compatibility entry was later dropped: `minMedianAxisAngle` is accepted by OpenCFD up to v2206 and by Foundation to this day.

The scan reads `sources/*/`, i.e. **whatever is checked out**, so its reach grows with the checkouts: it found a three-release-old defect in `turbOnFinalIterOnly` the moment `controlDict` came into scope (`docs/foamlore-schema-spec.md` item 10). What is *not* generated is the per-key consequence: `renamed_from`, `use_instead`, `deprecated_since` and `status` on an individual `KeySchema` are still set by hand from the derived table, because whether a pair is a global rename or a fork disagreement is a judgement the table does not make. `turbOnFinalIterOnly` is the type case — Foundation renamed it, OpenCFD reads it as current, so marking it `renamed` outright would tell OpenCFD users to write a key their fork ignores.

### Generated modules (vendored from foamlore)

Eleven modules under `schemas/` carry a `GENERATED by foamlore` banner. They are **generated files**, vendored from the sibling foamlore repository (`facts/tools/generate_fode_schemas.py` and `generate_transport_schemas.py`) from a quote-verified fact store, and their descriptions quote the OpenFOAM source (credits in `THIRD-PARTY.md`). Never edit them here: regenerate in foamlore and re-copy (a test asserts the banner is intact). They form five families.

- **Turbulence coefficients** — `_turbulence_coeffs.py` plus the thin per-file modules `turbulence_properties.py` (`constant/turbulenceProperties`: OpenCFD v2106-v2606 and Foundation v7) and `momentum_transport.py` (`constant/momentumTransport`: Foundation v8 onward). `_turbulence_coeffs.py` holds the coefficients of **29 models**, 16 RAS and 13 LES/DES, every model either fork ships, extracted mechanically from the `.C` constructors of all nineteen releases (Foundation 7-14, OpenCFD v2106-v2606), with `supported_in` tags measured across those releases and source defaults as `ChoiceItem`s. Coefficient keys are emitted parent-qualified (`kOmegaSSTCoeffs.beta1`) plus a flat fallback matching OpenFOAM's `optionalSubDict` read idiom; where several models read the same name, the flat entry names every owner and offers each model's default. It exposes `build_schemas(target_file)`, which each thin module calls.
- **Laminar stress-model prose** — `_laminar_models.py`: `MODEL_DOCS` only.
- **LES delta-model prose** — `_delta_models.py`: `MODEL_DOCS` only, for the LES `delta` selector.
- **Viscosity models of `transportProperties`** — `_transport.py` with `transport_properties.py` and `physical_properties.py`. Foundation renamed `constant/transportProperties` to `constant/physicalProperties` at v10 and moved the non-Newtonian models into the momentum-transport tree, so `physicalProperties` reads `nu` and nothing else; the two files are not the same table.
- **Nested generalised-Newtonian viscosity models** — `_generalised_newtonian.py` with `turbulence_properties_viscosity.py` and `momentum_transport_viscosity.py`: the `viscosityModel` selector inside a laminar `generalizedNewtonian` dictionary, for the same two files the turbulence modules target.

**One thin module per file name.** Foundation renamed `constant/turbulenceProperties` to `constant/momentumTransport` in OpenFOAM 8, so the facts live once in a shared `_*.py` module and each file name gets a ~25-line module that declares its `TARGET_FILE` and calls `build_schemas`. The shared modules are imported, never registered: they declare no `TARGET_FILE`, so `SchemaRegistry` skips them. **Do not collapse a pair into one module declaring `TARGET_FILES`.** `_build_file_key_schemas` merges a multi-file module's table into every file it names *identically*, so OpenCFD-only keys (`decayControl`, all of `GEKOCoeffs`) would resolve inside `constant/momentumTransport`, a file no OpenCFD release reads. Only the facts are shared; every version tag, note and default list is target-dependent. Making the literal merge safe would need a per-key target filter in the registry (see `docs/foamlore-schema-spec.md`).

**Prose crossing the boundary.** `_turbulence_coeffs` also exports `MODEL_DOCS` (`model → (description, note)`: the summary from the model's own header and the paper it cites), which `turbulence_structure.py` imports to build the choices of the `RAS`/`LES` model selectors. That crosses the hand-written/generated boundary on purpose, and the direction matters: the choice *list* and its `supported_in` tags are structural facts about the dictionary, owned by the hand-written module, while the prose for each name is extracted.

The laminar selector is fed the same way from `_laminar_models.MODEL_DOCS` (`docs/foamlore-schema-spec.md` item 12) and the LES delta selector from `_delta_models.MODEL_DOCS`. The laminar table is a module of its own because it carries prose and nothing else (no `SCHEMAS`, no `TARGET_FILE`): foamlore emits no coefficient key for that family. A test requires every laminar name to be present in it and the prose tables to stay disjoint, so the merged lookup in `_model()` cannot depend on which module was written second.

What stays hand-written is what no header states: each name's `supported_in` span, and that `generalizedNewtonian`/`generalisedNewtonian` are a fork rename with no compatible spelling either way, a caveat `_model()` appends to the extracted note rather than replacing it. The same boundary extends one level down, to each laminar model's own coefficient dictionary (`MaxwellCoeffs`, `GiesekusCoeffs`, `PTTCoeffs`, `lambdaThixotropicCoeffs`): hand-written because that is the half foamlore deliberately does not emit, and resolvable under all three spellings real cases use (OpenCFD's `<Model>Coeffs`, Foundation's bare `<Model>`, and the flat form both fall back to).

**Where the choice lists come from.** The list is the **run-time selection table**, every name passed to `makeRASModel`, `makeLESModel` or `makeLaminarModel` swept across all nineteen checkouts, deliberately not a directory listing. Reading `.../turbulenceModels/LES/` once marked four DES models Foundation-only, because OpenCFD registers them from a sibling `DES/` directory. A name absent from the selection table cannot be constructed whatever the source tree contains, which is the question a choice list answers. Without it a model's description would only be reachable through `<Model>Coeffs`, a key that exists only in a case that overrides a default. The prose import is a plain import of a module that declares no `TARGET_FILE`, so the load order in `schemas/builtin.py` does not come into it, unlike the selector keys themselves, which the generator deliberately does not emit (generated modules load *after* `turbulence_structure` and would silently override rather than collide).

**The nested `viscosityModel` selector.** It uses the same choice *values* as `constant/transportProperties`' identically named selector (`_transport.py`), but the two are independently implemented C++ classes under different source directories, a fact checked against source because it first looked like the safe kind of reuse `MODEL_DOCS` is. It is not. OpenCFD's nested `BirdCarreau` reads `nuInf`/`k`/`n`/`a` (no `nu0`, unlike `transportProperties`' `BirdCarreau`); Foundation's nested `BirdCarreau` reads `nuInf`/`k`/`tauStar`/`n`/`a`. `HerschelBulkley` and `powerLaw` diverge the same way, Foundation's nested class adding a `k` the OpenCFD one lacks; `Casson` and `CrossPowerLaw` are identical between the forks. So the six shared choice *names* are correct (verified against both forks' run-time registration), and each choice's own coefficients resolve too, split per class by `turbulence_properties_viscosity.py` and `momentum_transport_viscosity.py` over `_generalised_newtonian.py`, generated with the same measured, quote-verified rigour as `_turbulence_coeffs.py` (`docs/foamlore-schema-spec.md` item 13). Reusing `transport_properties.py`'s schema would report a wrong coefficient set for three of the six classes.

**The vendoring is guarded from both sides, and the two guards ask different questions.** foamlore's `facts/tests` (with a sibling FoDE checkout, which it defaults to) compares its `fode-schemas/` against this working tree; `tests/schemas/test_vendored_modules.py` compares this tree against `../foamlore/fode-schemas/` and additionally asserts each vendored module is **in git**, the check neither side could make before: `schemas/_laminar_models.py` once sat vendored, byte-correct and untracked while `turbulence_structure.py` imported it, so every check passed against a tree that would `ImportError` on clone. Vendoring is a copy and a copy leaves an untracked file, which `revendor.sh`'s `git diff --stat` report does not list, so `git add` a newly arrived module. The module list is derived from the `GENERATED by foamlore` banner rather than named, so a new generated family is covered the moment it lands. Only the git check runs unconditionally; the comparisons skip without a foamlore checkout, and `FOAMLORE_ROOT` overrides where it looks, mirroring `FODE_ROOT` on the other side.

### SchemaRegistry

`SchemaRegistry` (`schemas/registry.py`) is a singleton loaded at import time via `schemas/__init__.py`. It builds a two-level dict `_file_key_schemas[filename][dotted_key] → KeySchema` from the list of module names in `schema_config.json` (or the built-in default when the file does not exist).

A module declares its target as `TARGET_FILES` (a tuple) or the original single `TARGET_FILE`. Tables are **merged** per file rather than replaced, so several modules can contribute to one dictionary and later modules win on a collision. That is what lets the hand-written `turbulence_structure` module sit alongside the generated coefficient modules for the same file, and what lets one module serve both `turbulenceProperties` and `momentumTransport`.

`schema_for_file_key(file_path, key_name, parent_key, grandparent_key)` implements the lookup:

1. `f"{parent_key}.{key_name}"` — direct parent context.
2. `f"{grandparent_key}.{key_name}"` — grandparent context (for blocks whose immediate parent is user-defined, such as a named `refinementSurfaces` entry).
3. `f"{parent_key}.*"` — wildcard, for dictionaries whose children are named after the case and so cannot be enumerated: `divSchemes { div(phi,U) … }`, `relaxationFactors { equations { U 0.7; } }`, `residualControl { p 1e-3; }`. Deliberately the **direct parent only** — matching a wildcard from the grandparent would reach a level too far, making `functions.*` (which describes one function object) answer for every key *inside* that object. A `*` suffix registers its prefix as a namespace but is excluded from the owned-key set, or it would arm the guard in step 5 against the whole file.
4. Plain `key_name` — flat fallback, unless step 5 withholds it.
5. A dotted prefix is a **closed namespace**: once a module qualifies any key under `kOmegaSSTCoeffs`, a key it does *not* qualify there is not that dictionary's key, and step 3 must not answer for it. The flat fallback is therefore withheld when the parent (or grandparent) is a declared prefix for that file *and* the key is qualified under some other prefix. Keys that no prefix claims are unaffected and still fall back from any context, which is why the nine namespaces in `snappyHexMeshDict` — none of whose keys has a flat twin — resolve exactly as before. The rule exists because coefficients are read through OpenFOAM's `optionalSubDict`, so each one is registered twice, qualified and flat (`kOmegaSSTCoeffs.beta1` and `beta1`, for the `RAS { beta1 …; }` spelling); without it a stray `kOmegaSSTCoeffs { C1 1.44; }` — a coefficient that model never reads — resolved through the flat `C1` and reported kEpsilon's coefficient inside a kOmegaSST dictionary.

6. `"*"` — for a **top-level** key only, after everything above: the catch-all for files whose top-level entries are named by the user, `fvConstraints` (`limitp { type limitPressure; … }`), `surfaceFeatureExtractDict` (one dictionary per surface file, `motorBike.obj { … }`), `surfaceFeaturesDict`'s named layout, and `refineMeshDict`'s templates (`xBox { … }`, copied into a zone with `$xBox`). Top level is recognised in both spellings callers use — the Detail pane passes the root's own name (`"root"`, `node.parent.name`) as the parent, the coverage walk and Lesson Recording pass `None` — rather than keying a table entry on the parser's root name.

`_build_qualified_index` derives both sets (the prefixes a file declares, and the suffixes qualified under any of them) from the key table itself, so a module opts into the rule simply by using dotted keys.

Some dictionaries are namespaces and still legitimately hold arbitrary keys. `RAS` has structural entries of its own (`model`, `turbulence`) while OpenFOAM's `optionalSubDict` idiom also allows a model's coefficients to be written straight into it — `RAS { Cmu 0.09; }`. Structure alone cannot tell that apart from `kOmegaSSTCoeffs`, so a module lists such prefixes in **`OPEN_NAMESPACES`** and they keep the flat fallback. `schemas/turbulence_structure.py` declares `RAS`, `LES` and `laminar`; the `<model>Coeffs` dictionaries stay closed.

### Config: defaults are merged, not replaced

`load_schema_config()` returns the saved file as-is; `SchemaRegistry._effective_config` then computes `union(builtin_defaults, saved) - disabled_modules`. A saved list used to be authoritative, which meant a module added to `schemas/builtin.py` in a later release never reached anyone who had opened **Manage Schema Modules…** even once — their config pinned the old list forever. Only modules the user explicitly removed (recorded in `disabled_modules` by `set_schema_modules`) stay out. A config written before `disabled_modules` existed carries no record of intent, so a module removed back then reappears once; that is the conservative direction, since a schema too many is visible and one click to remove, while a missing schema is invisible.

`reload()` re-reads `schema_config.json` from disk and rebuilds the tables. `apply_and_reload()` rebuilds from the current in-memory config without touching disk (used after **Settings > Manage Schema Modules…** applies changes within the same session).

## Diff algorithm

`foam/diff.py` compares two `FoamNode` trees and produces an annotation map used to colour the comparison panel.

**Modules in this area.**

- `foam/diff.py` — `diff_trees(a, b)` and `diff_trees_reverse(b, a)` — compare two `FoamNode` trees by key name; return `dict[FoamNode, DiffEntry]`.
- `ui/mixins/_diff_ops.py` — Mixin: side-by-side comparison, diff compute and clear; `_reset_diff_for_case_dir` reconciles an active comparison after `_load_case_dir` (clear on a case switch, re-arm on a same-dir reload); reference-file parse failures are reported in the status bar (per-file in `_recompute_diff`, a skipped-count summary at the end of the precompute scan).

### API

```python
DiffEntry = tuple[str, FoamNode | None]

def diff_trees(a: FoamNode, b: FoamNode) -> dict[FoamNode, DiffEntry]: ...
def diff_trees_reverse(b: FoamNode, a: FoamNode) -> dict[FoamNode, DiffEntry]: ...
```

Both functions return a `dict` mapping nodes in the **first argument** to a `(status, ref_node)` pair. `diff_trees_reverse` is a thin alias that calls `diff_trees(b, a)` so the annotation map is keyed on `b`-tree nodes; the UI uses this when rendering the reference-case pane.

### Status values

| Status | Meaning |
|---|---|
| `"changed"` | Key exists in both trees; `node_type` or `value` differs. `ref_node` is the matching node from `b`. |
| `"only_here"` | Key exists in `a` but not in `b`. `ref_node` is `None`. |

Nodes absent from `a` but present in `b` are not annotated in the `diff_trees` result. `FoamTreeModel.set_diff(diff, reverse=True)` remaps `"only_here"` to `"only_in_ref"` when attaching the map to the reference-case model.

### Recursion and skipping

`_diff_node` recurses into structural types listed in `_RECURSE_TYPES`:

```python
_RECURSE_TYPES = frozenset({
    "dictionary",
    "boundary_block", "boundary_entry",
    "region_block", "region_entry",
    "named_dict_list", "named_dict_entry",
    "field_value_block",
    "action_list",
    "block_list",
})
```

Children are matched by `node.name`; anonymous nodes (empty `name`) are skipped. For `field_value_block`, `_diff_field_value_block` matches items by `field_name` from `node.value` (the same `value`-as-list layout described in [`field_value_block` children in `value`](#field_value_block-children-in-value)). For `action_list`, `_diff_action_list` matches `action_entry` children **positionally** (by index), then compares their named sub-entries by key; `action_entry` nodes themselves are anonymous (`name=""`) so they cannot be matched by name. `block_list` is the one structural type matched **by position** rather than by name: its `block_entry` children are anonymous, so `_diff_block_list` compares block 0 with block 0 and so on, which means a `blockMeshDict` where two of five blocks differ is marked `≠2`, not `≠1`. Other positional list items (such as `vertices`) and anonymous nodes (`#include`, `$macro`) are not annotated.

Equality is tested by `_equal(a, b)`: `True` when `a.node_type == b.node_type and a.value == b.value`.

## Include resolution

A dictionary can pull in another file with an `#include`-family directive, and roughly half of those in the OpenFOAM tutorials point *outside* the case, into the installation's `etc/caseDicts/`. `foam/parser.py` still stores every directive as an opaque `directive_entry` (`name=""`, `value` = the raw source line) — the included content is never inlined into the including file's tree. Instead the target is resolved to a real file and listed as a **separate file**, the same way a symlinked file is.

**Two layers.** `foam/include_resolver.py` is pure text→path logic, Qt-free and stdlib-only; it takes `etc_dirs` as a *parameter* so `foam/` keeps its no-dependency rule. `services/include_scan.py` is the disk half: it supplies the `etc` search path, runs the resolver over a case, and caches.

`parse_include_directive(text) -> IncludeRef | None` strips a trailing comment, `;`, whitespace and one layer of quotes, then rejects anything that is not a followable include. `resolve_include(ref, source_file=…, case_dir=…, etc_dirs=…) -> ResolvedInclude` always returns a value; `path is None` means unresolved and `status` says why:

| status | meaning |
|---|---|
| `resolved` | `path` is the on-disk file |
| `missing_optional` | `#sinclude`/`#includeIfPresent` target absent — legal OpenFOAM, never a warning, never listed |
| `no_installation` | an `etc`-based kind with no `etc_dirs` at all, so the UI can point at the installation picker instead of claiming the file is missing |
| `missing` | everything else |

**Resolution order** — first existing candidate wins, each passed through `foam/utils.py`'s `resolve_optionally_gzipped`:

| kind | candidates, in order |
|---|---|
| `include` / `sinclude` / `includeIfPresent` | leading-token expansion → `<including file's dir>/target` → `<case>/target` |
| `includeEtc` | `<root>/target` for each etc root |
| `includeFunc` | `<case>/system/<name>` → a recursive name→path index of `<root>/caseDicts/postProcessing` per etc root |

"Including file's directory first, then the case" is one rule covering every real form: `0/U` + `"include/initialConditions"` finds `0/include/…`, and `system/snappyHexMeshDict` + `"meshQualityDict"` finds `system/meshQualityDict`. Case-local `system/<name>` winning for `includeFunc` is what makes **Copy into case…** an override that needs no edit to the directive.

Before that, `os.path.expandvars` runs (`$FOAM_CASE`, `${WM_PROJECT_DIR}`; an unset variable stays literal and simply misses — running without a sourced environment is not an error), then a *leading* path token is expanded, matching OpenFOAM's `fileName::expand`: `<case>`, `<system>`, `<constant>`, and `<etc>` (which yields one candidate per etc root).

**The etc search path** comes from `include_scan.foam_etc_dirs()`, cached and deduped, keeping only directories that exist: `~/.OpenFOAM/<version>/` (OpenFOAM's own first location) → the user's `openfoam_dir` config key + `/etc` (set by the shared `InstallationSelector`) → `foam_env_dirs().etc_dir` → each `discover_installations()` root + `/etc`. With no installation at all it returns `()` and the two etc-based kinds report `no_installation`. Note it cannot know which OpenFOAM *version* a case targets, so a case from an older release resolves against the newest installed `etc` unless the user picks one explicitly.

**Why a regex line scan, not a parse.** `scan_includes` runs on every file-list refresh, and refresh is driven by a 400 ms-debounced `QFileSystemWatcher`, so it never walks directories (it only reads the paths `list_case_files` already returned), rejects most files with a substring test (`"#include"`/`"#sinclude"`) before any regex, skips files over 512 KB plus scripts and `log.*`, and memoises per file on `(mtime, size)`. `_dedupe_key`'s `Path.resolve()` is memoised too — it walks every path component for symlinks and dominated the refresh cost before that (a 54-file case measured 4.4 ms warm, 1.5 ms after). Resolution is deduped within a scan, since a reference like `setConstraintTypes` recurs in every field file.

**C++ header rejection.** A `#codeStream` body contains real `#include` lines for C++ sources, which must never reach the file list. Two rules, applied at both entry points: a whole-token angle bracket (`^<.*>$`, which `<constant>/caseSettings` escapes because it does not *end* in `>`), and a suffix in `.H/.h/.C/.cc/.cpp/.hpp/.hxx`. Measured against the v2512 tutorials this is exactly effective: every false positive there (`createTime.H`, `argList.H`, `fvCFD.H`, `setRootCase.H`, …) ends in `.H`, and no dictionary include does. It remains a heuristic rather than a proof; a `#{ … #}` depth tracker would be exact but needs real lexing inside what has to stay a cheap line scan, and since an unrecognised target simply never resolves, the review of 2026-11-14 dropped it from "Update candidates".

Across the whole v2512 tutorial corpus, 1072 of 1081 directives resolve; the nine that do not are files `Allrun` generates (`blockMeshDict.caseBlocks`, `constant/ignitionPoint`) or ones under a `0/` that only exists after `0.orig/` is copied — correctly reported missing in a pristine case.

**The scan is one level deep and not transitive**: an included file is not itself scanned for includes of its own. That limit belongs to the *file listing* — the expansion described next is transitive within a depth cap.

**Modules in this area.**

- `foam/include_resolver.py` — `parse_include_directive()` and `resolve_include()`: the Qt-free text-to-path half of include support, described above.
- `foam/include_expand.py` — `expand_includes()` builds the read-only merged copy of a tree for the 3-D viewer; `clear_expand_cache()` drops its parse memo. See [Include expansion for the 3-D viewer](#include-expansion-for-the-3-d-viewer).
- `services/include_scan.py` — the disk half of include support: `foam_etc_dirs()`, `scan_includes()`/`included_files()` and `copy_destination_for()`, described above.

### Include expansion for the 3-D viewer

Listing an included file is enough to open and edit it, but not enough to *draw* the dictionary that includes it. A case that keeps every dimension in one shared file — `#include "settings-region"` at the top of `blockMeshDict` and `topoSetDict`, with `scale`, `x0`, `xMax` and the rest defined only there — renders as nothing at all, because `var_resolver.build_var_map` iterates `root.children` and every extractor entry point takes that single root. There is nowhere for another file's definitions to enter, so `parse_vertices` drops every coordinate triple it cannot resolve and `scale` silently falls back to 1.0.

`foam/include_expand.py` closes that with `expand_includes(root, source_file=…, case_dir=…, etc_dirs=…, read_text=…) -> ExpandedTree`, which replaces each resolvable include `directive_entry` with the entries of the file it names, **in document order** — OpenFOAM inserts them textually, so a later definition shadows an earlier one and order is load-bearing. The included file's own `FoamFile` header is dropped; one spliced into `boundary ( … )` would otherwise read as a bogus patch.

**The merged tree is for reading only, and that is a structural property rather than a rule to remember.** `ui/mixins/_model_ops.py` splits `_update_viewer_panels` into the boundary half, which keeps the original root, and `_update_block_mesh_viewer`, which is the only caller of the expansion. The tree view, editor, writer, Detail pane and every save path therefore never see a merged tree, so no amount of editing can write one file's entries into another. Two smaller properties fall out of that and are worth knowing:

- **The original tree is never mutated** — expansion is copy-on-write, rebuilding only the path from the root down to a splice and sharing every subtree with no include below it. A file with no includes gets its *own root object* back, so the common case allocates nothing.
- **Parent pointers inside a merged tree are not meaningful.** Each spliced entry is shallow-copied (the parse memo hands out the same node objects on every call and must not be re-parented), but its grandchildren still point into the cached tree. Nothing reads them: no extractor walks upward. That is what makes the sharing safe, so check it before adding one that does.

Safe by inspection too: `BlockMeshPanel` stores the merged root as `self._root` but only ever reads it — vertex-table edits leave through `vertices_changed(row, xyz)` and are applied by `MainWindow` to `state.current_root`. And because the merged tree *shares* the original `vertices` node, `_vertices_have_variables()` still sees a `$`, so the existing read-only / **⚙ Variable-based** mode stays on exactly as before.

**`#includeFunc` is deliberately not expanded.** Its targets are already resolved into the file list and rendered standalone — a case whose `controlDict` has `#includeFunc sample` gets its sample lines from `system/sample` — so splicing them in as well would draw the same geometry twice.

**Failures are non-events.** An unresolvable, unreadable, unparseable, cyclic or too-deep include leaves its `directive_entry` exactly where it was and records the text in `ExpandedTree.unresolved`; the viewer degrades to the unexpanded tree rather than erroring. A `#sinclude` whose target is absent is legal OpenFOAM and is not reported at all. The cycle guard is a per-branch visited set of *real* paths, so a symlink alias matches.

**Editing the included file refreshes the view.** `settings-region` is not a viewer dictionary, so it matches no name in `_update_block_mesh_viewer`'s table; without help, changing a dimension there would leave the 3-D view showing the values it was built with. `AppState.viewer_include_sources` maps each viewer dict path to the files its last expansion consumed, and `_refresh_include_dependents` re-renders any dictionary whose set contains the path just edited. Only the 3-D half is re-run — the boundary table is keyed on the file the user is actually looking at. Unsaved editor buffers are served ahead of the file on disk (`read_text`), so the view follows an edit before it is saved.

**Caching.** Extraction re-runs on every tree edit, so an included file is parsed once and memoised on `(mtime, size)`, the same style as the scan's memo; `clear_expand_cache()` is called beside `clear_scan_cache()` on a case switch and on close. Buffer-served text bypasses the memo — it is one small file, and only while it is dirty.

**Listing.** `services/case_loader.list_case_files` is deliberately untouched — it is the case allow-list, and `services/case_copier.copy_visible_files` relies on it (duplicating a case must not copy `/usr/lib/openfoam/…` into it), as does the Add-files dialog's `loaded_set`. Includes are appended after it by `_case_file_paths` (`ui/mixins/_file_ops.py`), which both `_load_case_dir` and `_reload_file_list` call. A target already in the list keeps its normal appearance: only rows the scan *added* get `_INCLUDED_ROLE` and the `↳` marker. Dedupe is on the resolved real path (so a symlink alias matches), while the *displayed* path stays the include's own spelling. A `.gz` resolution is reported `resolved` but excluded from the list, because `foam/utils.py`'s `read_foam_file` cannot decompress it.

`model/file_list_model.py`'s `_group_name` needed one change: its `except ValueError` branch (a path not under the case dir) now returns the new `INCLUDED_GROUP` sentinel (`"<included>"`, ordered 2000 so it sorts below even `ROOT_GROUP`). An include *inside* the case succeeds at `relative_to` and lands in its natural `constant`/`system`/`0/heater` group for free — that is the whole of the grouping rule. The old `p.parent.name` fallback is kept for the `case_dir is None` path.

**Read-only contract.** An out-of-case include is shown but never written to: editing one would change a file shared by every case. The same set also holds every listed file whose real location is outside the case (a link, a file under a linked directory), and the write handlers check on disk again; see [Writes stay inside the case](#writes-stay-inside-the-case). One predicate, `_is_read_only(path)` (`ui/mixins/_model_ops.py`), reads `state.read_only_files`, which `_case_file_paths` rebuilds on every list load. It gates ten places: `_mark_dirty`/`_mark_path_dirty` (**the real lock** — with dirty never set, the `*` marker, Save All and the unsaved-changes prompts are all dead by construction), `save_file`, `save_all_files`, `EditorPanel.set_read_only`, `FoamTreeModel.flags` (withholding `ItemIsEditable` disables inline edit *and* Paste Value), `DetailPanel._populate_normal`, the tree context menu's mutating entries, `apply_text_to_tree`, and `_create_backup`/`_on_delete_file_requested`/`_on_duplicate_file_requested` (each writes to the file or beside it), and the boundary handlers in `ui/mixins/_boundary_ops.py` (which change a buffer that could never be saved). `ui/mixins/_diff_ops.py` needs no change — `_recompute_diff` and `_precompute_diff_step` already wrap `relative_to(case_path)` in `try/except ValueError`, so out-of-case files are skipped for free; that pre-existing guard is now load-bearing.

**Copy into case…** (`_on_copy_into_case_requested`, `ui/mixins/_file_mgmt_ops.py`) is the escape hatch, offered only on a read-only row. `include_scan.copy_destination_for` picks the destination: `includeFunc`/`includeEtc` flatten to `system/<name>`; a plain `#include` with a relative target keeps that relative path, so it re-resolves to the copy with no edit at all. The containment check normalises the path first — `Path.relative_to` is purely lexical, so `<case>/../escaped` would otherwise pass it. Afterwards it calls `_reload_file_list()`, **not** `_load_case_dir`, which would discard every unsaved buffer.

**Tree affordance.** A `directive_entry` row offers **Open Included File** in its context menu and responds to double-click on the Key/Type columns (the Value column keeps starting an inline edit, since a directive *is* value-editable). Both route to `_open_included_target`. Resolution notes reach the tooltip and the Detail panel's note line via `FoamTreeModel.set_include_notes`, populated after `_load_tree` from the already-cached scan — the model never touches the disk to paint a tooltip. Notes are keyed on the directive's exact source text, which is why `IncludeHit` carries the raw matched line rather than reconstructing it.

## Cases and files

How FoDE finds, lists, opens and organises cases and the files inside them. `services/case_loader.py` decides which files a case lists; its docstrings and `tests/services/test_case_loader.py` carry the default target lists (`TARGET_FILES`, `REGION_SYSTEM_FILES`, `REGION_CONSTANT_FILES`, `PHASE_FILE_BASES`, `VARIANT_FILE_BASES`) and the rule that both spellings of every renamed dictionary are listed, so they are not repeated here.

**Modules in this area.**

- `model/case_tree_model.py` — `CaseTreeModel` (`QAbstractItemModel`): directories under a root, cases marked with a ◆ glyph and *not* descended into. Deliberately not `QFileSystemModel` -- see "Case navigation" below. Holds no translatable prose; the tooltip formatter is injected.
- `services/backup_files.py` — `find_backup_files(case_dir)`: [(`abs_path`, `rel_path`, `size_bytes`)] for every `<name>.bak_YYYYMMDD_HHMMSS` file under a case; `ui/dialogs/clean_backups_dialog.py`'s delete-checklist, invoked from `ui/mixins/_file_mgmt_ops.py`.
- `services/case_fs_ops.py` — Qt-free `move`, `rename`, `copy`, `delete` and `new-folder` for case directories, with the safety rules in front of them: `check_*()` return a Refusal *code*, `perform_*()` do the work; `perform_delete` takes an injected remover because the real one is Qt's `QFile.moveToTrash()`.
- `services/case_group.py` — Qt-free `find_case_group(case_dir, read_text)` -> `CaseGroup(members, root, scripts)`: the cases that belong with one — an overset main case and its mesh donors — read from `mergeMeshes` lines and the group folder's `cd` lines, never configured. Roles are codes (`ROLE_MAIN`/`ROLE_DONOR`/`ROLE_MEMBER`) the UI words. See "Case groups" below.
- `services/case_paths.py` — the one containment test for every write FoDE makes into a case: `editable`/`writable`/`creatable`/`removable`/`removable_tree` per operation, and `copy_destination_problem` for Duplicate Case / Save As. Resolves on disk; see [Writes stay inside the case](#writes-stay-inside-the-case).
- `services/case_loader.py` — `VARIANT_FILE_BASES` and `_list_variant_files` list `system/<viewerDict>*` automatically, so a case holding `topoSetDict-slices` and `topoSetDict-background` needs no manual Add files. `_list_suffixed_variants` does the same for every other listed dictionary in `system/` and `constant/`, gated harder; see [Suffixed variants](#suffixed-variants). Also `detect_poly_mesh()` -- `PolyMeshInfo(n_points, n_cells, n_faces, stale)` from `constant/polyMesh/owner`'s `FoamFile` note field.
- `services/case_scan.py` — Qt-free directory listing for the case navigator: `list_subdirectories()` -> `DirEntry(path, name, is_case, is_symlink, readable, has_subdirs)`, directories only, hidden excluded, OSError-safe; `case_summary()` wraps `case_loader`'s time-dir and `polyMesh` probes for the row tooltip.
- `ui/case_navigation.py` — `CaseNavigator(QObject)`: the shared controller behind the Cases tab and the Case Browser window -- one `CaseTreeModel`, one current location, and every signal the two views raise. Also the layer that uses `tr()` over the lower ones: `refusal_message()` turns a `services/case_fs_ops` Refusal code into a sentence, `describe_entry()` builds the row tooltip.
- `ui/mixins/_case_nav_ops.py` — Mixin: Case Browser / Cases-tab handlers — every `CaseNavigator` signal lands here, plus `_close_case()`. Split out of `_case_ops.py`; see "Case navigation" below.
- `ui/dialogs/_case_dest_dialog.py` — `_CaseDestDialogBase(QDialog)`: shared `source/destination(parent+name)/preview/copy-mode` UI for `DuplicateCaseDialog` and `SaveAsNewCaseDialog`; subclasses build their own copy-mode radio group and call `_finish_layout`.
- `ui/dialogs/case_browser_dialog.py` — `CaseBrowserDialog`: **non-modal** (like `log_summary_dialog`, `find_examples_dialog`, `case_check_dialog` and `allrun_steps_dialog`) two-pane case browser — folder tree beside a directory listing, over the *same* `CaseNavigator` and `CaseTreeModel` the Cases tab uses, so the two cannot drift. Holds no state and no operation logic; every button calls `navigator.request_*()`.
- `ui/dialogs/save_as_new_case_dialog.py` — `SaveAsNewCaseDialog(_CaseDestDialogBase)`: "`_new`" name suffix, "Copy app-visible files only" checked by default, extra italic note about unsaved edits.
- `ui/panels/case_nav_panel.py` — `CaseNavPanel`: the "Cases" tab beside the file list at `main_splitter` index 0 (both live in `MainWindow.left_tabs`). A one-level-at-a-time browser over case directories; double-clicking a case *opens* it rather than descending, since what is inside a case is the file list's job.

### Writes stay inside the case

A case can come from someone else, and it can hold a symlink (`system/fvSolution` pointing at a file elsewhere, a linked directory) or an `#include "../../x"` that climbs out of it. A text check such as `Path.relative_to` sees neither: `<case>/system/../../x` starts with `<case>/`. So every write FoDE makes into a case goes through `services/case_paths.py`, which resolves the path on disk (`os.path.realpath(strict=True)`) and compares it, component by component, with the resolved case directory. A path that cannot be resolved is refused. FoDE still *reads* outside files: showing users their own data is not the risk.

**One rule per operation**, because "inside" means something different for each:

| Operation | Check | Then |
|---|---|---|
| Save, Save Case, a background stop's `controlDict` rewrite | `editable` (a regular file whose real location is inside); `writable` also allows re-creating a file deleted on disk | write |
| New File, Backup, Duplicate File, Copy into Case, Add Function Object | `creatable`: nothing at the name (not even a dangling link), nearest existing ancestor a directory inside, no `..` | `write_foam_file(..., exclusive=True)` / mode `"x"` |
| Delete File, Clean Backups | `removable`: the *containing* directory is inside | `os.unlink`, which removes a link, never its target |
| Delete Directory, Duplicate Directory's source | `removable_tree`: a real directory (not a link) below the root | `rmtree` / `copytree(symlinks=True)` |
| Delete processor\* Directories | `removable_tree` on every `processor*` in the check (problem `outside`, naming the real path) and again on each target just before it goes | `rmtree` — which refuses a path that is itself a link but follows one in a *parent*, so `processor0/<time>` under a linked `processor0` needs the check |
| Duplicate Case, Save As New Case | `copy_destination_problem`, **before** the overwrite prompt and again after it: not the source, not inside it, not containing it, not a link — by resolved path and, for spellings resolving cannot unify, by device and inode | copy; then the unsaved-buffer pass checks both ends again |

**Boundary operations** change buffers, not files, and a read-only file is never marked dirty — so without a guard an edit to a linked `0/U` showed in the panel and was silently never saved. The single-file handlers in `ui/mixins/_boundary_ops.py` refuse through `_read_only_refused`; rename, delete-from-all and add-to-all leave read-only files out and name them on the status line. **Export Shapes as STL** writes into a folder the user picks, under names taken from the case's dictionaries, so it skips a name that is already a symlink.

**Two layers.** `_case_file_paths` puts every listed path that fails `editable` (and every outside include target) in `state.read_only_files`, which the UI reads: italic row, locked editor, **Copy into case...** only. That set is worked out when the list loads, so each write handler checks again just before it writes (`_edit_refused`, `_create_refused` in `ui/mixins/_file_mgmt_ops.py`, `writable` in `save_all_files`). The second check is the enforcement; the first is what the user sees. A new write path needs the check for its operation, not just a look at the read-only set.

**Copies.** The visible-files copy skips anything whose real location is outside, the case config file included, and returns a `CopyReport` the dialogs list. A full copy uses `copytree(symlinks=True)`: links stay links, their targets' contents never enter the new case, and the new case classifies them again when opened. `_write_dirty_buffers_to` checks a buffer against the source *and* against the destination as it exists after the copy, because a copied link must never take a buffer write. A listed `#include` path can hold `..` (`system/../constant/x`); it is folded as text to find its place in the new case, and accepted only when the folded name is the same file on disk, which it is not when a link sits before the `..`. **Save As opens the new case only when every unsaved edit reached it.** Opening a case clears every buffer, so an edit that was refused or failed would be in neither case; the original stays open, still dirty, and the message names the new case's location.

**Identity, not only text.** `realpath` keeps the spelling it is given, so on a case-insensitive filesystem (macOS, Windows) two destinations differing in letter case resolve to different text and name one directory. `_identity_overlap` compares the destination and its ancestors with the source and its ancestors through `os.path.samefile`. The test stands in for such a filesystem with an alias and a `real_path` that leaves it unresolved; it has not been run on a case-insensitive filesystem.

**After a prompt, check again.** A modal prompt can stay open for any length of time. Save (the changed-on-disk question), the case overwrite, Duplicate Directory and Copy into Case's link replacement each repeat their check when the prompt returns. What remains is the instant between check and write, below.

**The root is pinned.** FoDE keeps the path a case was opened by and resolves it at every write, so a path that comes to name another directory (the folder renamed and a new one put at its name, a link retargeted) would pass every check against the new one while the buffers still held the old one's files. `_load_case_dir` calls `pin_case_root`, which records where the path resolved and that directory's device and inode; every check in `case_paths.py` gets its root through `_root`, which returns None once `case_root_changed`. `_load_case_dir` clears every buffer, so pinning there keeps buffers and pin the same case; Reload Case is how the user accepts the new folder. One case is open at a time, so the pin is one module-level value, and checks against any other directory (Save As's destination) are not held to it. A root that cannot be identified when the case is opened is pinned as such and refuses too, so a path that appears later is not written unpinned. `CaseFilesConfig.save`/`delete_config_file` ask `case_root_changed` themselves and return False. Actions that end by reloading the case (Add files, Reset File List) stop first through `_case_folder_replaced`: an internal reload would pin the new folder and clear the buffers, which only Open and Reload Case may do. A new handler that calls `_load_case_dir` on the open case needs that guard.

**One file, one write.** Two listed names can be one file on disk: a link inside the case to another case file, or one include spelled differently by two including files. The include scan lists one row per real file (the first spelling met), and `conflicting_writes` is the backstop, grouping by `file_identity` (device and inode, so letter case on a case-insensitive filesystem and hard links count as one file; the include scan's dedupe key is the same): Save Case and Save As write neither of two unsaved buffers that share a real file and differ, and report both. Written in turn, the last would have won without a word. Save As runs it twice, on the sources and on the planned destinations before any buffer is written, since two source files can be one file in the new case.

**Replacing a link** (Copy into Case on a row that is itself a link) copies the target the question named, and stops if the link no longer points there when the question returns. It writes the copy beside the link under a random exclusive name and `os.replace`s it over the link, so a failed read or write leaves the link in place. It used to unlink first.

**The config file write** (`app_config/json_io.atomic_write_text`) creates its temp file exclusively under a random name. It used a fixed `<name>.tmp`, and a case could ship a symlink there: the next config save overwrote whatever it pointed at. `os.replace` swaps the directory entry, so a link at the final name is replaced, not written through. An existing file keeps its mode (read with `lstat`); a new one gets `new_mode` less the umask, `0o600` for the per-user `app_config.json`.

**The guarantee, stated once.** As paths stand when FoDE checks them, a write, creation or deletion FoDE makes for a case lands inside the folder that was opened, in the file the user was shown, and never replaces one unsaved buffer with another. **Outside the guarantee**, and documented as such: an entry changed in the instant between a check and its write (checks are repeated after every prompt, not held across the write), a hard link from a case file to a file outside, and commands run in the terminal (Tools > Run …, Allrun, the background-run wrapper and their `log.*` files), which follow links like any shell. Plot Results keeps its own output rule (`services/plot_output.py`). Tests: `tests/services/test_case_paths.py` and `tests/ui/test_case_containment.py`.

### Suffixed variants

Tutorials keep alternatives of a dictionary beside it under a suffix: `decomposeParDict.4/.8/.16` (one per processor count), `refineMeshDict.tier6` and `extrudeMeshDict.1` (run with `-dict`), `controlDict.orig` and `fvSchemes.template` (copied into place by a script), `dynamicMeshDict.sixDoF` (an alternative setup). OpenFOAM reads one only when a command names it or a script copies it over the real file, but each is a complete dictionary of the same kind, so FoDE lists it dimmed, with a tooltip saying exactly that, and gives it the base dictionary's schema.

Two rules list them. The four viewer dictionaries keep their prefix match (`VARIANT_FILE_BASES`, `_list_variant_files`), header or not, because `blockMeshDict.m4` and `topoSetDict-slices` are what the viewer exists for. Every other name in `system/` and `constant/` goes through `foam/variants.variant_base` (`_list_suffixed_variants`), which needs two things:

- **A separator after the listed name** — `.`, `-`, `_` or a digit. A plain prefix match takes `gravitationalProperties` for a variant of `g` and `sampleDict` for one of `sample`; an early prefix-only attempt listed 398 extra rows, most of them such false matches.
- **A header that agrees** — the file's `FoamFile` `object` is the base name (`decomposeParDict.4` → `object decomposeParDict`) or the file's own name (`topoSetDict.2`, `createBafflesDict.baffles`). A copy-pasted header that claims another dictionary stays out (`setAlphaFieldDict.liquid` declares `setFieldsDict` and would otherwise be routed to the setFields overlay), and so does a file with no header, which is an `#include` fragment. A self-named file that a sibling `#include`s is a fragment too: foamyHexMesh's `meshDict.geometry` is spliced into `foamyHexMeshDict`, and listing it as a variant of cfMesh's `meshDict` would also strip the `↳ included from` marker the include scan gives it, since that scan skips paths already listed.

Measured over all thirteen local tutorial trees (v2212–v2606, Foundation 7–12 and dev, 4,855 cases): 595 extra rows in 309 cases, 93% of cases unchanged, about 0.4 ms per case on a cold listing. What stays hidden is the intended exclusions — 45 copy-pasted headers (`extrudeMeshDict.1` still declaring the old `extrudeProperties`, the `setAlphaFieldDict.*` pair) and the headerless and included fragments. `chemistryProperties` and `combustionProperties` joined `PHASE_FILE_BASES` in the same change: their per-phase `.gas`/`.vapour` files are phase files, not variants.

The header and sibling-include reads are memoised in `foam/variants.py` on the files' own `(mtime_ns, size)` — the sibling memo on every sibling's stat rather than the directory's mtime, which an in-place edit does not move — and `clear_variant_cache()` runs beside `clear_scan_cache()` on a case switch. `schemas/registry.SchemaRegistry._schema_file_name` uses the same `variant_base` with its own schema file names as the bases, so `controlDict.orig` answers from controlDict's table while the `meshDict.geometry` fragment answers from none. `services/case_loader.listed_variant_base` is what the file list asks to dim a row (`_VARIANT_ROLE`).

### Case navigation

Everything about *one* case is the file list's job. Everything about the set of cases on disk — finding one to open, finding one to compare against, moving a finished run into an archive folder, renaming, copying or deleting one — is the case navigator's, so that work does not have to leave FoDE for a file manager.

Two views, one controller. `CaseNavigator` (`ui/case_navigation.py`) owns a single `CaseTreeModel`, the current location, and every signal; `CaseNavPanel` (the **Cases** tab, `main_splitter` index 0 alongside the file list inside `MainWindow.left_tabs`) and `CaseBrowserDialog` (the non-modal two-pane window) are both views over it, and neither knows the other exists. Widgets call `navigator.request_*()`; `MainWindow._connect_signals` connects each signal once to a handler in `ui/mixins/_case_nav_ops.py`. That is what keeps the tab and the browser from drifting: they are the same model at the same location, and a refresh after an operation happens once, on the model.

**Between cases, not into them.** A directory that `is_openfoam_case` accepts is marked and is a *leaf*: `hasChildren()` returns `False` for it, double-clicking it opens the case rather than expanding, and loose files are never listed at all. `is_openfoam_case` is loose (any directory holding `system/` or `constant/`), so a false positive would hide a subtree — the escape hatch is a per-path **Show Subfolders** context action (`set_descend_override`), rather than a stricter rule that would stop marking cases the app is perfectly willing to open.

**Why not `QFileSystemModel`.** Three of the four things this view needs contradict that class's contract rather than extending it: cases must not be descended into (it populates them anyway, and a proxy cannot report fewer rows than its source without contradicting the forwarded `rowsInserted`), rows need a case badge, and the ordering is ours. What it would buy is a faithful mirror of the filesystem — but this is a *case* browser whose node set is deliberately not the filesystem's. A small honest `QAbstractItemModel` is less code than adapting a model whose job is to be faithful into one that must lie in three specific ways, and it is synchronous, so it tests with no view and no event loop.

**The case marker is a glyph, not an icon.** `DisplayRole` returns `◆ <name>`. `ui/icons.py`'s `ICON_NAMES` is asserted both ways against the files on disk, so a new icon is a real cost; the file list already marks rows this way (`⇢` for symlinks, `↳` for includes); and a glyph survives selection, which a `ForegroundRole` colour does not. The open case is marked with `FontRole` bold for the same reason — `FontRole` does apply to a selected row.

**No translatable prose below `ui/`.** `tests/test_i18n.py` scans `ui/` only, so a `tr()` literal in `model/` or `services/` would never be checked against `i18n/ja.py` and would ship untranslated in silence. Hence `services/case_fs_ops.py` returns a `Refusal` *code* and `ui/case_navigation.py`'s `refusal_message()` turns it into a sentence, and `CaseTreeModel` takes an injected `describe` callable instead of building its own tooltips.

#### The rule for the currently-open case

> Path-keyed application state is never rewritten in place. It is discarded and rebuilt through `_load_case_dir()`.

An operation whose source contains or equals `state.current_case_dir` is allowed only after the user settles the open case in the same dialog (`_settle_open_case_for`), and then runs: settle unsaved edits → release → filesystem operation → re-enter via `_load_case_dir(new)`, or `_close_case()` for a delete. An operation on an **ancestor** of the open case is refused outright — the user almost certainly did not mean it, and silently closing a case they did not name is a surprise with data loss attached.

Following a move instead would mean correctly rewriting `current_case_dir`, `current_file`, `file_buffers`, `file_dirty`, `read_only_files`, `parsed_roots`, `case_files_config`, both halves of the diff state and every `UndoSnapshot`'s two path-keyed dicts, plus the watcher paths, the terminal's cwd, the BlockMesh panel and the cached log dialog. `_load_case_dir` already does all of that and is the single funnel every case-open path goes through. A miss would also be *silent*: `list_case_files` returns `[]` for a directory that does not exist, so a stale case dir empties the file list with no error, which is the worst available outcome and the default one for a partial key rewrite.

`_close_case()` is the inverse of `_load_case_dir`, and the only path that leaves the window with no case open.

Two ordering details that matter: `_stop_foam_monitor()` runs *before* a delete, or gnuplot keeps writing into a deleted inode while the temp-script cleanup races teardown; and `.foam-editor-files.json` needs no handling at all on a move, because its paths are stored case-relative and it travels inside the directory.

#### The vanished-case-directory guard

`_reload_file_list` (`ui/mixins/_file_ops.py`) checks that `state.current_case_dir` is still a directory before it re-lists, and reports it in the status bar rather than reloading if it is not.

The reason it has to is that `list_case_files` returns `[]` for a directory that does not exist — every branch of it is guarded by `is_file()`/`is_dir()`/`glob`, so there is nothing to raise — and `load_files([])` then blanks the panel. The failure is completely silent, and it looks to the user like a case that lost every file it had. Leaving the list and the buffers untouched instead keeps unsaved work rescuable through **Save as New Case…**.

This is also why `_on_case_dir_changed_on_disk` ignores its `path` argument rather than reloading whatever fired. Two watcher behaviours make that argument untrustworthy: Qt reports a *renamed* watched directory by its **old** path while silently following the inode (so `watcher.directories()` keeps returning a string that no longer exists), and the watcher is pointed at both the case directory and its `constant/` subdirectory, so a single `cp -r` fires for both. Re-reading `current_case_dir` and checking it exists answers both cases with one test.

Predates the case browser, which is what made it reachable in one click — deleting a case from inside FoDE goes through `_close_case()` and is fine, but the same directory change arriving from a terminal is not.

#### Deleting goes to the desktop trash

`QFile.moveToTrash()` (`ui/mixins/_case_nav_ops.py::_trash_directory`), not `shutil.rmtree` and not `send2trash`. Verified on PySide6 6.11.1: it handles a non-empty directory tree, creates a freedesktop-spec `.Trash-<uid>/` on a mount that has none, trashes a symlink while leaving its target intact, and returns `False` with a readable `errorString()` on a permission failure. `requirements.txt` is the single line `PySide6>=6.6`, and a new runtime dependency would have doubled that to buy what `QtCore` already does.

When it returns `False` the fallback is a *second*, explicitly worded confirmation offering **Delete Permanently**; nothing silently hard-deletes. Note the floor is `>=6.6` and only 6.11.1 was measured — directory support is the part Qt's own docs are vague about, so `tests/ui/test_case_browser_state.py` pins the behaviour rather than the requirement being raised.

#### Refusals do not get a dialog

A refused operation reports to the status bar at `STATUS_WARNING` (`_refuse_case_nav`). A refusal is not a decision the user is being asked to make, so it does not earn a modal; the modal budget is kept for operations that can actually proceed. The tests assert this directly — they patch `QMessageBox` with a mock and assert it was never called.

#### Persistence

The last browsed location is the `case_browser_dir` key in `app_config.json`, not a `WindowState` field. It is a preference, sibling to `default_case_dir` — not layout. `WindowState` would also have been wrong twice over: it is keyed per *feature set* via `session_key()`, so `--variant no-terminal` would remember a different directory, and it is only written when session restore is on, whereas the browser should remember where it was regardless. The start-location chain is `case_browser_dir` → `default_case_dir` → the open case's parent → `Path.home()` (`CaseNavigator.initial_location`).

#### Case groups

An overset set-up is usually two or more cases: a *main* case with the fields, the solver settings and the run, and *donor* cases that only build a mesh. FoDE opens one case at a time and that stays so — `AppState`, the pinned case root, the watcher, undo and the lesson recorder are all one case's — so the feature is navigation between the cases, not a second open case.

**Discovered, never configured.** The relation already exists as a line of the main case's script, `mergeMeshes . ../floatingBody -overwrite`, and `services/case_group.find_case_group` reads it: the `All*` scripts of the case, of the cases beside it (so a donor finds the case that merges it), and of the folder holding them, whose `( cd X && ./Allrun.pre )` lines name members no `mergeMeshes` does (aeroFoil's `aeroFoil_snappyHexMesh`, whose mesh another case extrudes). There is no group file to write, go stale or travel badly.

**When in doubt it says nothing.** A path spelled with a variable is not guessed at; a `mergeMeshes` whose folders do not exist is not an edge; a folder with more than `MAX_SIBLINGS` entries is a run directory and is not searched for who merges the open case. The folder-script rule does over-reach in one known place: a tutorial *category* whose `Allrun` walks into independent cases (v2606 `mesh/snappyHexMesh`, 15 cases) reads as a group. The cost is a menu of neighbours, and it is why Duplicate's suggested answer depends on the role — the whole group for a main case or donor, this case only for a `ROLE_MEMBER`. Over the 599 v2606 tutorial cases the sweep finds 20 groups in 1.7 s: every `mergeMeshes` overset tutorial, the precursor/main and steady/transient chains, and those two categories.

**Where it shows.** `_case_nav_ops._update_case_group` runs at the tail of `_load_case_dir`, in `_close_case` and in `_reload_file_list` (a saved or new Allrun changes the answer; the open case's unsaved scripts are read through `_current_text`). It fills `related_cases_bar` — the strip above the Files/Cases tabs that names each related case as a link, so they are seen without a click; the column it heads is still `main_splitter` index 0 and has no minimum width — and the toolbar's `related_cases_btn` menu — hidden through `_related_cases_action`, as every toolbar widget is — and hands the paths to `CaseTreeModel.set_related_cases`, which appends `RELATED_MARKER` in `DisplayRole`: a glyph for the reason the case marker is one. A menu entry opens the case through `_on_case_nav_open_requested`, so the unsaved-changes question and the lesson-recording switch are the ones every other open goes through.

**Duplicating a group.** `_case_ops._duplicate_with_dialog` is the one path behind Duplicate Case, the Case Library, the Cases tab and Find Examples; for a case in a group with a common `root` it asks whole group or this case. `_run_duplicate_group` copies **members only**, each through `_copy_case` (so both copy modes and the outside-the-case rules apply per member), plus the root's `All*` and `README*` files when its scripts drive the members — never the root as a tree, which may be a run directory holding fifty other cases. The destination goes through `_confirm_and_set_aside_existing_dir` with the root as the source, so the group folder, anything inside it and a non-case folder are refused as for one case. Save as New Case is left alone: it writes one case's buffers.

**In the 3-D view.** `_case_nav_ops._draw_related_meshes` hands `BlockMeshPanel.set_related_meshes` one `foam/related_mesh.RelatedMesh` per other case — its `system/blockMeshDict` read by `read_related_mesh`, never a buffer — and `BlockMeshRenderer._render_related_mesh` draws the blocks as an outline and fills the faces of `overset` patches. Three choices worth knowing. Only across a *mesh* relation (`ROLE_MAIN`/`ROLE_DONOR` on both sides): the fourteen neighbours of a tutorial category's Allrun are a group too, and their background meshes over the open case would be noise. Never clipped, unlike every dictionary overlay: the main case seen from a donor is larger than the donor by design. And not cached: each call re-reads the small dictionaries, so an edit made in the other case shows at the next file-list reload, while the panel compares the list with what it has and redraws only on a change — `_update_case_group` runs on every reload. The cases ▾ menu is a sixth `_ShapeOverlayMenu`, outside the per-file stores and `forget_file` (no file of *this* case feeds it), cleared by `clear()`, in `VIEW_OVERLAYS` as `related_cases`, and absent from STL export.

**Not done yet.** A donor with no `blockMeshDict` (built by `extrudeMesh` or from a surface) draws nothing — the bounding box of its built `polyMesh/points` would cover it, at the price of reading mesh files, which FoDE has so far not done. (The group folder's `Allrun` is shown in Allrun Steps and Check Case has overset rules: see those sections.)

### Extra directories

`case_files_config.py` stores the per-case list of extra directories as `list[DirEntry]`, where `DirEntry = tuple[str, bool]` is `(rel_path, recursive)`. The flag controls whether the directory is scanned flat (`Path.iterdir()`) or recursively (`Path.rglob("*")`).

- `add_dir(rel_path, recursive=False)` appends a new entry or updates the recursive flag in-place if the path already exists.
- `remove_dir(rel_path)` filters the entry out by path.
- JSON is saved as `[{"path": "...", "recursive": true/false}]`. Old files that stored plain strings are loaded as non-recursive for backward compatibility.

`case_loader.py`'s `list_case_files` accepts `extra_dirs: list[tuple[str, bool]] | None`. Each entry is iterated independently — flat entries use `sorted(d.iterdir(), key=...)`, recursive entries use `sorted(d.rglob("*"), key=lambda p: (str(p.parent), p.name.lower()))` so files appear in directory-then-name order. The deduplication set shared with the fixed `TARGET_FILES` prevents any path from appearing twice.

The `FIELD_DIRS` scan (`0/`, `0.orig/`) collects direct files first and then descends one level into any subdirectory that exists — this picks up per-region field files such as `0/heater/T` and `0/bottomWater/p` that are common in `chtMultiRegionFoam` cases. `_group_name` already returns `"0/heater"` for these paths, so they automatically appear under their own group header in the file list. The boundary panel's `_available_field_dirs` mirrors this detection and populates the Directory selector with `"0/heater"` etc.; `_is_in_dir` uses `Path.is_relative_to` to match multi-level dir names correctly.

`manage_extra_files_dialog.py` exposes a **Toggle Recursive** button that flips the recursive flag on all selected directory items. The raw path is stored in `Qt.UserRole` on each item; the display text appends `[recursive]` when the flag is set. The `result_dirs` property returns the full `list[DirEntry]` final state, which `_file_mgmt_ops.py` uses to compute the status-bar summary (added, removed, toggled counts).

### Case-root scripts

`list_case_files` also globs `ROOT_SCRIPT_GLOB` (`All*`) at the case root, so `Allrun`, `Allrun.pre`, `Allclean`, etc. are auto-listed — these are the scripts the Tools menu executes, and listing them also makes `copy_visible_files` carry them into duplicated cases (`shutil.copy2` preserves the exec bit). Other root files (logs, `*.foam`, results) remain hidden. `model/file_list_model.py` groups root files under the `ROOT_GROUP` (`"."`) key, sorted last; `file_list_panel.py` displays that header as "case root" (via `group_display_name`, also used in header context-menu and Add-files-dialog labels) and never adds a `[+]` marker to it (unlisted logs almost always exist at the root, so the marker would be permanently on). The header offers the same New file / Add files context-menu actions as other groups — both handlers work with `"."` because pathlib normalizes it — and `list_directory_files` filters dotfiles, so the Add dialog never offers `.foam-editor-files.json`.

Because scripts are shell files, not dictionaries, they get a text-only path: `is_script_text` / `is_script_path` (`foam/utils.py`) detect the `#!` shebang, and `is_log_filename` extends the same path to `log.*` run logs (which can enter the list via a user extra directory). `load_selected_file` and `save_file` skip parsing for both (the tree is loaded with an empty root, mirroring `_clear_current_file`), `apply_text_to_tree` refuses with a status message, and both diff code paths (`_recompute_diff`, `_precompute_diff_step`) skip them so no junk tree diff is shown. `log.*` rows are additionally rendered dimmed grey via `_TEXT_ONLY_ROLE` in `file_list_panel.py` (colour priority: dirty > diff > text-only > extra). Saving uses the ordinary `Path.write_text`, which rewrites an existing file in place and therefore preserves its executable permission.

The editor highlights scripts as shell code: `EditorPanel.set_text` sniffs the shebang and calls `CodeEditor.set_shell_mode`, which switches `FoamHighlighter` (`ui/widgets/_foam_highlighter.py`) into its `"shell"` mode — `#` comments, quoted strings, `$variables`, OpenFOAM RunFunctions (`_SHELL_KEYWORD_RE`), plus the regular `_build_value_kw_rules()` keyword chunks so utility/solver names colour too. The `/* */` block-comment state machine is bypassed in shell mode.

Extra-directory scans in `list_case_files` always skip hidden entries (any path component starting with `.`), so the app's own `.foam-editor-files.json` never becomes editable in-app even when the case root (`"."`) is added as an extra directory.

### Several copies of one dictionary

A case can hold the same dictionary more than once under a non-default name — `topoSetDict-slices` beside `topoSetDict-background`, or the `topoSetDict.1` / `.2` / `.3` form the tutorials use — and `topoSet -dict <name>` runs each in turn. Supporting that in the 3-D view takes two separate things, and the second is easy to miss.

**Recognising the file.** `ui/viewer_dicts.py`'s `viewer_dict_kind(path, root)` tries the file name first, then the `object` entry of the file's `FoamFile` header — OpenFOAM's own statement of what a dictionary *is*, regardless of what it is called. Measured over both forks' tutorial trees, of 138 files named like a viewer dictionary but not exactly so, 118 carry an `object` naming the base dictionary and 12 more name the variant (`object topoSetDict.1`), which a separator-guarded prefix test covers.

The remaining 4 are why this is not a filename-prefix match. `blockMeshDict.resolvedBlocks` and its siblings are `#include` *fragments* — a bare list of `hex (…)` entries with no enclosing dictionary — and routing one to the block-mesh extractor would replace the real scene with an empty one. They carry no `FoamFile` header precisely because they are not dictionaries, so reading the header finds the files that should render and skips the ones that should not, in one test.

Sampling cannot be told by name or header: function-object files go by any name (the OpenCFD v2606 tutorials alone use `sampling`, `cuttingPlane`, `sampleLines`, `samplingDebug`, `sampleU`…, and Foundation's `functions`), and most carry no `FoamFile` header. So it is tried last, by content — `_defines_sampling`: a `type` of `sets`, `surfaces` or a probes type at the top level, in a top-level dictionary, or in `functions`. Only those levels and only sampling types count, so a snappyHexMeshDict's `type searchableBox` inside `geometry` cannot pass. Across the 5,102 `system/` files of the v2606 and Foundation-12 tutorials this adds 66 files beyond the old name list, every one holding a sampling function object (damBreak's `system/sampling` among them), and changes no file the name or header already settled.

**Merging what it finds.** Recognition alone is not enough: an overlay rebuilt from whichever file was handed to it last would let a second `topoSetDict` erase the first. So each overlay keeps a `dict[path, Data]` (`_topo_by_file` and friends, mirroring the older `_sampling_by_file`) and rebuilds the union, via `BlockMeshPanel._merge_by_file`. Keyed by full path rather than basename, so an extra directory holding a second `topoSetDict` works. A file that yields nothing is dropped from the store rather than kept as an empty entry, so emptying one dictionary removes its rows and leaves the others alone.

Rows carry a `[filename]` suffix **only when more than one file feeds that overlay** — `_ShapeOverlayMenu._attribution`, which is the only place that knows how many contributed. Almost every case has a single `topoSetDict`, and stamping its name onto every row there would be noise.

**When detection cannot help.** A file's right-click menu carries a **Show in 3-D view as** submenu — Automatic, or one of the four dictionaries, or Sampling. It exists for the case the header cannot settle: a renamed sampling dict is a single function-object entry with no `FoamFile` header at all, so there is nothing to read. It also covers a file whose header is simply wrong, where the user can see what the file is and the program cannot.

The override wins outright over both tests. An unrecognised key is ignored rather than dispatched, so a hand-edited `.foam-editor-files.json` cannot name an overlay that does not exist. It is stored per case in that file's `viewer_kinds` map, case-relative like the extra-file list, so it travels with a case directory the Case Browser moves — the choice is a fact about the case's files, not about this session.

Changing or clearing one goes through `BlockMeshPanel.forget_file(path)` first. Re-rendering alone cannot clean up after it: the overlay a file used to feed is not the one being written now, and clearing back to Automatic dispatches nothing at all, so the old rows would sit there with nothing to remove them.

One thing the merged view does *not* claim: `topoSet` actions are sequential, and a dictionary can end with `action invert`. The overlay draws the source geometry of every action from every loaded file at once; it is not a picture of the cell set you end up with after running them. That is true of a single `topoSetDict` too; two files side by side just make it easier to over-read.

### Tools menu

The Tools menu is built by `ui/mixins/_menu_bar_ops.py`; its handlers live in `_tools_ops.py` (run a mesh tool, the solver, `decomposePar`/`reconstructPar`, the Allrun scripts, ParaView, the log summary), `_processor_ops.py` (delete `processor*`), `_background_run_ops.py` (runs that outlive FoDE), `_function_object_ops.py` (add a function object), `_case_check_ops.py` (Check Case), `_allrun_ops.py` (Allrun Steps, Create Allrun from Logs), `_plot_ops.py` (Plot Results) and `_foam_monitor_ops.py`. The logic that does not need Qt is in `services/`. One rule runs through all of it: an action that sends a command to the terminal first calls `_refuse_while_running`, because while the terminal is busy the command would queue, or in the xterm terminal be swallowed by `mpirun` as input.

#### How a Run dialog works

Every "Run *" action opens a `RunToolDialog` built from a `ToolSpec` in `services/tool_options.TOOL_SPECS`. The dialog has curated options (the flags both OpenFOAM forks share, as checkboxes and fields; file options get a Browse button that inserts a case-relative path), a free-text field for any other flags, and a live preview of the exact command line. `build_command` shell-quotes with `shlex` and appends `2>&1 | tee log.<tool>`; the log-summary feature and the Allrun pre-flight depend on those file names. Option values are remembered per tool for the session in `state.run_tool_options`. The mesh tools add a pre-flight warning when numeric result directories exist, and the action is available only when a case is open and a terminal panel is present. `RunSolverDialog` and `RunPostProcessDialog` extend the dialog through the `_build_extra_sections`, `_resolved_spec`, `_run_prefix` and `_parallel_np` hooks.

#### postProcess and the solver

`services/post_process.py` decides how a function is run. `needs_solver` judges by the function's **type** (the `system/<name>` file's own, its `#includeEtc` template's, else the name; prefix-matched, so `forcesIncompressible` counts). A function that uses the solver's turbulence and transport models (`yPlus`, `wallShearStress`, `forces`, `forceCoeffs`) must run through the solver: run plainly it exits 0 and calculates nothing, logging only "Unable to find turbulence model in the database" (verified on v2606 pitzDaily). Running with no `-func` (every function in `controlDict`) needs the solver too, because plain `postProcess` then loads no fields and each sampling function logs "Cannot find registered field" and writes nothing. Naming one function (`-func probes`) loads its own fields either way. `invocation` gives plain, `<application> -postProcess` (OpenCFD, Foundation up to 10) or `foamPostProcess -solver <module>` (Foundation 11 and later). Logs go to `log.<tool>` through `build_command`'s `log_name`, never into the solver's log. Add Function Object's run-now option uses the same rule.

#### Background runs

A run in the terminal ends when FoDE closes, so Run Solver and Run Allrun Script can start one detached. `services/background_run.py` composes it as follows.

- `background_command()` starts the run with `setsid -f`, a new session so no hangup reaches it and not a child of the terminal shell, so closing FoDE does not ask. The log is written directly with `< /dev/null`; `nohup` alone fails because closing the terminal kills `tee` and the solver then dies of SIGPIPE.
- A small `sh` writes its own `$$` (not `$!`, which would name the already-exited `setsid`) to the hidden `.fode-background-run` file and empties it at the end; nothing is deleted. The terminal follows the log with `tail -F --pid`, and `services/process_tree.FOLLOWERS` stops a lone `tail` counting as a running job. `TerminalPanel.run_command` SIGTERMs it before typing, since the shell reads the buffered command once it has gone.
- `active_run()` checks the recorded pid's `/proc` cwd against the case, so a stale or reused pid is no run. The recorded pid is the wrapper `sh` and leads a process group holding the whole run (wrapper, `mpirun`, every solver), so any group member still in the case also counts: a plain `kill <pid>` ends only the wrapper and orphans the solver, which must still be refused as a second run. Killing the run is `kill -- -<pid>`, the form every message and the user guide give. After a kill nothing needs cleaning up: a leftover `.fode-background-run` is treated as stale.
- **Stop Background Run** is OpenFOAM's own `stopAt writeNow`. `request_stop` rewrites `controlDict` in place, to keep the inode an inotify-watching solver holds, and records the original value plus the run and request time in `.fode-stopAt-restore`; `finish_stop` puts it back once the run has gone and returns a `StopReport`. The last time written comes from the solver log's last `Time =` line (`s`-suffixed in Foundation), not from the newest time directory, which a restarted run's predecessor may have left later; `clean` is whether the log ends in `End`. A stop is refused while `controlDict` has unsaved edits or `runTimeModifiable` is off, since the solver would never see it.
- `MainWindow._poll_background_run` follows the run on `_background_run_timer` and on case load, and `_update_background_badge` sets the toolbar badge and the window-title suffix. `closeEvent` calls `_remind_background_runs` after the two questions that can cancel the close: an OK-only reminder (never a question, since closing does not affect the run) with a "Don't remind me again" checkbox stored as the `remind_background_runs` config key.

Background runs need Linux (`setsid` from util-linux). Logging out can still end them on a system configured to kill a user's processes at logout (systemd's `KillUserProcesses`; Ubuntu's default does not).

#### Deleting processor* directories

**Delete processor\* Directories…** deletes only after `services/processor_deletion.check_processor_deletion` has shown that everything in `processor*/` also exists at the case root, and that nothing else is working in the case. It is deliberately strict because a clean `reconstructPar` exit proves little: `-latestTime` and `-fields` runs succeed and still leave data nowhere else.

- **Presence.** Every time directory and every file in it (fields, `uniform/`, `lagrangian/`), the sets in `constant/polyMesh/sets/` (skipped by `reconstructPar`'s no-sets option), and the mesh: the case root needs a mesh with the same total cell count, which catches a `snappyHexMesh -parallel` mesh not yet through `reconstructParMesh`.
- **Soundness.** A root file must also be whole, not merely present, and `services/field_integrity.py` reads each file's two ends rather than trusting its size, since a reconstructed file is never the sum of its processor parts. A `reconstructPar` killed mid-write leaves no closing `// *** //` line (OpenFOAM writes it last, so a file cut off anywhere lacks it); the `FoamFile` header must name the file; and the `internalField` count must match the mesh (cells for a vol field, internal faces for a surface field, points for a point field, following `<t>/polyMesh` and region meshes), which catches a complete but stale file that `reconstructPar -newTimes` skipped. A root file is held only to what its processor copy meets, so a file OpenFOAM writes without a closing line is never flagged, and `.gz` and plain names compare as one (with `writeCompression on`, `decomposePar` writes `processor*/0/U.gz` from `0/U`).
- **Compressed files.** A closing line in a `.gz` file is only reached by decompressing it all, so a large `.gz` is read at its head only unless the confirmation's ticked-by-default "read compressed files to the end" option runs `verify_compressed` in the worker.
- **Activity.** `case_activity_problem` refuses while another process works in the case (cwd or `-case`; FoDE's own tree excluded; idle shells, pagers, editors and ParaView do not count) and is run again in the worker just before deleting. Collated data (`processorsN`) is refused because FoDE cannot read inside it.

The confirmation is `ui/dialogs/processor_delete_dialog.py`'s `ProcessorDeleteDialog`, a `QDialog` because a `QMessageBox` has room for one checkbox. It was a `QMessageBox` whose checkbox, handed to `setCheckBox` without a parent, was double-freed by the GC (a reproduced SIGBUS): PySide6's `setCheckBox` does not transfer ownership, and any setter that adopts a widget deserves the same `Shiboken.ownedByPython` check. Its keep-latest mode (default on) leaves each processor's latest time and `constant/` so the run can continue in parallel without a serial `decomposePar`. It is a `keep_latest` field of its own, so "nothing to keep" can never mean "delete everything", and it is forced on in the handler when whole deletion would lose data (the mesh exists only in `processor*/`) and starts off when the case root already has a later time. Only what will actually be deleted is checked. The deletion itself is permanent and runs in `ui/processor_deletion.py`'s worker thread behind a modal progress dialog with **Stop** (it froze the window on a 10 GB case); stopping after the current time directory is always safe, since everything was verified before the first deletion.

#### Allrun Steps

**Tools > Allrun Steps…** shows the case's own `Allrun` as steps, each marked from its log, and runs them one at a time. It replaced a generic mesh → solve → post-process "workflow view" (most cases are not that pipeline, and "done" cannot be read from disk for several of its steps): the case's script *is* its workflow, and OpenFOAM already defines when a step is done.

`services/allrun.py` (Qt-free) reads the script into `Step` rows. Every `runApplication`/`runParallel` call is a step; every other command (`restore0Dir`, `cp`, `foamDictionary`, …) a row with no state; shell plumbing (`echo`, `printf`, `[ … ]`, case labels, function definitions) is not listed. The call's leading options are read the way both forks' `RunFunctions` read them: `-s` (suffix, a leading dot stripped as OpenCFD does), `-o`/`-a` (never skipped), OpenCFD's `-p`/`-d` (log prefix and directory) and `-decomposeParDict`, `-n`/`-np`. The log is `<dir><prefix|log.><app><suffix>`.

`$(getApplication)` resolves from `controlDict`'s `application` (the editor buffer if unsaved), and so does a variable assigned from it; a literal assignment is remembered, anything else forgets the name, and a variable holding an option (`decompDict="-decomposeParDict …"`) is skipped as one. An environment prefix (`USE_ARC=true runApplication …`) is stripped, backslash continuations joined, and a line split at top-level `;`/`&&`/`||`. `./Allrun.pre`, `./Allmesh` and similar are followed (not `./Allrun` itself), to a depth of 3.

Steps run in another directory — after `cd sub` (until `cd ..`), or inside a `( … )` subshell, one line or several — belong to another case and are not listed (`NOTE_SUBDIRECTORY`). Loops and conditionals set `NOTE_BRANCHES`, and the steps inside a block are `conditional`.

`step_state` reads only the last 16 KB of a log: an error (`FOAM FATAL (IO) ERROR`, `sigFpe`, `sigSegv`) is `FAILED`, a line `End` (rank-prefixed or not) `DONE`, neither `INCOMPLETE`, no log `NOT_RUN`. `step_states` turns an `INCOMPLETE` step into `RUNNING` when its log is among the files a process still has open for writing — `services/process_tree.files_written_in`, read from `/proc/<pid>/fd` and the access mode in `fdinfo`, for processes whose cwd is the case: the solver itself under `runApplication` and a background run, `tee` under the Tools-menu commands; a `tail -f` reads, so it does not count. Where there is no `/proc` it passes `None`, and `StepStatus.watched` stays false, so the tooltip keeps "running, or stopped" instead of claiming the step was stopped.

`step_states` adds the suspicion a beginner most needs: a `DONE` step is *suspect* when an earlier step failed or did not finish — an Allrun carries on past a failure, so damBreak's interFoam reports done on fields a broken setFields never wrote, seen on a real run — or when an earlier step's log is newer than its own (that step was re-run afterwards). Conditional steps are left out of both tests.

`step_command` sends the step's own line with `RunFunctions` sourced, adding `-o` when its log exists so it is not skipped; `run_from_command` sends every command from the selected row to the end joined with `&&` (so a failure stops it), `-o` on each step that has a log, and is withheld (`None`) for a script with branches, whose lines no longer run in a straight line. `ui/mixins/_allrun_ops.py` confirms before sending — the exact command, the logs it overwrites, the Check Case errors when the range includes the solver step, and Save All and Run when files are unsaved — and refuses while the terminal is busy. `ui/dialogs/allrun_steps_dialog.py` is non-modal, re-reads the states every 2 s while visible (a running step rewrites its log in place, which nothing else notices), shows the selected row's explanation under the list (`ui/allrun_text.py`), and opens a step's log in View Log Summary (`LogSummaryDialog.show_log`), where log advice explains a failure.

**Allrun and Allrun-parallel.** `SCRIPT_NAMES` is `("Allrun", "Allrun-parallel")`: the tutorials' parallel twin of an Allrun (61 v2606 cases, 57 of them beside a serial Allrun, 33 sharing an `./Allrun.pre`). `read_allrun(…, script=)` reads either; neither is followed into from the other, while `./Allrun.pre` still is. The step window shows a Script picker when the case has both (`set_plan(scripts=…)`, `script_changed`), and `_refresh_allrun_steps` keeps the shown script across the 2 s refresh while the case has it. Run Allrun Script asks which to run (`_tools_ops._choose_allrun_script`) only when both exist, and a background run logs to `log.<script>`.

Measured: every tutorial Allrun of v2606 (494, 359 linear, 2001 steps, 5 whose application cannot be told) and Foundation 12 (213, 178, 893, 8) reads, pinned in `tests/services/test_allrun_corpus.py`. Real v2606 Allruns of damBreak, `extrudeMesh/polyline` (`-s` suffixes, an environment prefix) and `IO/systemCall` (`runParallel`) wrote exactly the logs predicted, every step read as done; a damBreak with a broken `setFieldsDict` read setFields `FAILED`, and `run_from_command`'s string, run through bash after the fix, brought setFields and interFoam back to done.

**The group view.** `read_group_allrun(root)` reads a *folder's* Allrun into a `GroupPlan` of `GroupRow(case_dir, step)`: `( cd X && ./Allrun.pre )` expands to X's script through the same `_walk` a case's own view uses (`_read_script`), a `runApplication` after `cd X` is a step of X parsed with X's own controlDict, a script of the folder itself is followed, and a `cd` spelled with a variable is not (NOTE_SUBDIRECTORY). `group_states` is `step_states` over rows of several cases — both now run through `_statuses` — and the two suspicions cross case boundaries on purpose: a donor's blockMesh re-run after the main case's mergeMeshes marks the merge outdated, which no single case's list can show. The dialog shows it through the same picker (`GROUP_PREFIX` + script name as the key, a Case column that is last by index and moved second, so the other columns keep theirs) and `_allrun_ops._refresh_allrun_steps` chooses: the case's own script when it has one, the group's when it has none. **Only the open case's rows run**, and only one at a time (the handler wraps the row's step in a one-step plan); another case's row offers Open This Case instead. That is the invariant every command rests on — the terminal is in the open case, Check Case and the log checks are about it — and a group view is no reason to break it. Its logs are not opened across cases either: View Log Summary's advice opens files of the case it is pointed at.

#### Create Allrun from Logs

**Tools > Create Allrun from Logs…** writes an `Allrun` and `Allclean` for a case that has neither — the companion to [Allrun Steps](#allrun-steps), which then works on a user's own case too. The Allrun Steps window offers the same action as a button when the case has no `Allrun`. An existing `Allrun` is never replaced, and an existing `Allclean` is kept (`write_script` opens with mode `x`).

`services/allrun_create.py` (Qt-free) proposes the steps. **From the logs first**: OpenFOAM writes the same header in every log in both forks (`argList.C`, checked in the v2606 and Foundation-12 sources) — `Exec` (argv joined with spaces, no quoting, so a parenthesised value such as `-fields (U p)` is rejoined until it balances and re-quoted), `Date`/`Time` (`Nov 06 2026` / `10:59:14`, `clock::date`/`clockTime` in both) and `nProcs`. `-parallel` and `-case <dir>` are dropped; `nProcs > 1` makes a `runParallel`, with `-np N` only when N differs from `system/decomposeParDict`'s `numberOfSubdomains` (both forks' `runParallel` accept `-np`); a `log.<app>.<suffix>` gives `-s <suffix>`.

Order is start time, ties (whole seconds — surfaceFeatureExtract and snappyHexMesh often start in the same one) broken by the log's mtime, i.e. when it ended. FoDE's own Run Solver keeps an earlier log as `log.<app>.partN`: a part log whose command another log repeats is that step's earlier run (`SKIP_EARLIER_RUN`); several with no other become one, without the suffix. A log without a header is not an application's (`SKIP_NO_HEADER`). A failed log is unticked (`MARK_FAILED`), and so are read-only tools (`checkMesh`, `foamListTimes`, …: `MARK_READ_ONLY`). So is a log whose `Exec` names a program that is neither the case's `application`, nor a known application, nor in `$FOAM_APPBIN`/`$FOAM_USER_APPBIN`, nor named like a solver (`…Foam`): `MARK_NOT_OPENFOAM` — a log is a text file that can come with a case from someone else. A `reconstructPar` older than a later parallel run moves after the last one (`MARK_MOVED`) — the real `mixerVesselAMI` copy this was built on had been reconstructed mid-run, decomposed again and run on.

**Then the dictionaries**, for a step the case clearly needs that left no log (`MARK_NO_LOG`, with the dictionary named): `blockMeshDict` → blockMesh; `snappyHexMeshDict` → surfaceFeatureExtract (or Foundation's surfaceFeatures, whichever dictionary exists) and `snappyHexMesh -overwrite`; `topoSetDict` → topoSet (`MARK_GUESSED`: before or after snappyHexMesh cannot be told); `setFieldsDict` → setFields; controlDict's `application` → the solver, in parallel (after `decomposePar -force`) only when `decomposeParDict` asks for more than one subdomain *and* `processor*` directories exist — a decomposeParDict alone is in most tutorials and proves nothing. A parallel run also gets `reconstructPar` after it (41 of v2606's 61 `Allrun-parallel` scripts end with one), merged only when the list has a parallel run. A suggested step goes after the last step ranked before it in the tutorials' order; a parallel run with no `decomposePar` log gets one. With no logs at all the whole list is such a suggestion (`NOTE_FROM_DICTIONARIES`) and the script says so once at the top instead of on every line.

**0.orig**: when it exists, a restore row is added before the first step that is not a mesh tool — after meshing, as the tutorials do, so snappyHexMesh and createBaffles do not write their patches into `0/` — as `restore0Dir` on OpenCFD and `rm -rf 0 && cp -r 0.orig 0` otherwise (Foundation 12 has neither `restore0Dir` nor `cleanCase0`; the fork is `installation.installation_info`'s). `NOTE_RESTORES_ZERO` warns that edits belong in `0.orig/`; without a `0.orig/`, a `0/` and a step that rewrites it raise `NOTE_NO_ZERO_ORIG`.

**The Allclean is where a careless script loses data.** `cleanCase` deletes `constant/polyMesh` in both forks, so when no ticked step makes the mesh (`makes_mesh`: blockMesh, extrudeMesh, foamyHexMesh, cfMesh's tools …) the Allclean keeps it: `foamListTimes -rm` and `rm -rf processor* postProcessing dynamicCode log.*` instead. Otherwise `cleanCase0` (OpenCFD with `0.orig/`), `cleanCase` + `rm -rf 0` (otherwise with `0.orig/`) or `cleanCase`. Foundation's `cleanCase` also deletes the twin of every `*.orig` file in the case (a hand-made `controlDict.orig` takes `controlDict` with it), so on Foundation those twins are listed (`NOTE_ORIG_FILES`).

**The parallel split.** "Also create Allrun-parallel" writes the workflow the way the tutorials do (see the measurement above): `render_split` cuts the ticked rows at the first ticked solver row (`solver_row`, controlDict's `application`, stored as `Proposal.solver`). The rows before it are `Allrun.pre`; `Allrun` is `./Allrun.pre` plus the solver and what follows, a `runParallel` row made serial (`_serial`); `Allrun-parallel` is `./Allrun.pre`, every decomposePar row (first, wherever it is listed), the solver as `runParallel` (nprocs from the log or `numberOfSubdomains`), and what follows. decomposePar and reconstructPar rows (`_PARALLEL_ONLY`) never reach `Allrun` or `Allrun.pre`. With nothing before the solver there is no `Allrun.pre` and no `./Allrun.pre` line. `can_split` offers it with a solver row and more than one subdomain (or a parallel row); `ran_in_parallel` ticks it from the start. Ticking it inserts `parallel_rows` (`SOURCE_ADDED`, `MARK_PARALLEL_ONLY`) around the solver row for whatever the list lacks; unticking removes only those. Without a ticked solver row the dialog says so and Create is off. The split replaced a "run in parallel" box that would have swapped the solver to `runParallel` inside the one Allrun: the serial script keeps working for a beginner whatever the choice. Verified on v2606 cavity (9 processes) and damBreak (4) copies with their scripts deleted: the generated `Allrun`, `Allclean` and `Allrun-parallel` ran in that order, every log ending in `End`, `reconstructPar` writing the last time back.

**Typed commands.** Add Command… passes the line to `user_row` (`SOURCE_USER`, `MARK_USER`): an OpenFOAM application — the case's solver, a fixed `_KNOWN_APPS` set, or a file in `$FOAM_APPBIN`/`$FOAM_USER_APPBIN` when FoDE has a sourced environment — becomes `runApplication <app> <args>` (or `runParallel` when typed so), so it writes a log Allrun Steps can follow; anything else, and a `runApplication` with its own options, is kept as typed (an `OTHER` row). Remove takes out only such rows.

`ui/dialogs/create_allrun_dialog.py` is modal: the rows as a checklist (drag, or Up/Down, to reorder; each item holds its `Proposed` in `UserRole`, so rows can be added and removed), the selected row's origin and marks beneath (`ui/allrun_create_text.py`), the scripts as a live preview (Allrun.pre, Allrun, Allrun-parallel, Allclean tabs, the split ones hidden while unsplit), the notes, and the "Also create Allclean" and "Also create Allrun-parallel" boxes — the latter off when the case already has an `Allrun.pre` or `Allrun-parallel` (`existing=`). `scripts()` lists the files in write order; `_allrun_ops._write_new_scripts` writes them executable, Allrun.pre first so an Allrun is never left calling a missing script, stopping at the first that cannot be written, then reloads the file list, opens the Allrun and refreshes the step view.

Verified on real v2606 runs: the Allruns of damBreak, `extrudeMesh/polyline`, `IO/systemCall` (parallel) and `snappyHexMesh/flange` were run, deleted and proposed again from their logs, giving the same `runApplication`/`runParallel` steps (only `cp`/`mkdir`, which leave no log, missing); cavity and pitzDaily, which ship without an Allrun, got the dictionary skeleton. The generated Allclean followed by the generated Allrun ran cleanly for all six, every log ending in `End`. `tests/services/test_allrun_create.py` checks the written Allrun reads back through `allrun.read_allrun` as the same logs, and `sh -n` on both scripts.

#### Log advice

**View Log Summary** opens with a "What went wrong" pane above its tabs whenever the log holds an error it recognises. `services/log_advice.py` (Qt-free) finds each `--> FOAM FATAL (IO) ERROR` block (up to `FOAM exiting`/`aborting`, after stripping a parallel run's `[N] ` rank prefixes, one advice per distinct error since every rank repeats it) and a floating-point exception's `Foam::sigFpe::sigHandler` stack line, and matches them against a table. It returns `Advice` codes with their values and the file and line to open; `ui/log_advice_text.py` words a title and an explanation for each, and `LogSummaryDialog` shows them in a `QTextBrowser` whose `open:N` links raise `open_requested(path, line)`, which `MainWindow._open_file_at_line` (`_file_ops.py`, shared with Check Case) handles.

The table, each pattern from a log the installed v2606 wrote for a deliberately broken tutorial copy and checked against the Foundation-12 source for that fork's wording:

| Code | OpenCFD v2606 | Foundation 12 |
|---|---|---|
| `missing_patch_entry` | `Cannot find patchField entry for P` | same |
| `unknown_name` | `Unknown patchField type X` / `Unknown RAS model type X` / `Unknown symmetric matrix solver type X` / `Unknown discretisation type X` | `Unknown patchField type X for patch …` / `Unknown RASModel type X` / `Unknown discretisation scheme X` |
| `constraint_mismatch` | `inconsistent patch and patchField types for patch type A and patchField type B`; `patch type 'A' not constraint type 'B'` | same |
| `missing_entry` | `Entry 'K' not found in dictionary "D"` | `keyword K is undefined in dictionary D` |
| `no_reference_cell` | `Unable to set reference cell for field p` | same |
| `missing_file` | `cannot find file "PATH"` | same |
| `no_mesh` | `Cannot find file "points" in directory "polyMesh"` | same |
| `decomposition_divisions` | `Wrong number of domain divisions in geomDecomp` | `Wrong number of processor divisions in geometric` |
| `processor_count` | `specifies N processors but job was started with M ranks` | `… with M processors.`; `number of processor directories = N is not equal to the number of processors = M` |
| `syntax_error` | `Unexpected EOF while reading dictionary entry`, `Found { but expected }`, … | — |
| `max_iterations` | `Maximum number of iterations exceeded` (thermo's T from energy) | same |
| `floating_point` | `Foam::sigFpe::sigHandler` in the stack trace | same |

Details that matter:

- **The file reference.** OpenCFD prints `file: 0/U/boundaryField at line 25 to 36.` (case-relative), Foundation `file: /abs/0/U/boundaryField from line 25 to line 36.`; both append the dictionary scope to the file name, so `_resolve` drops components from the end until an existing file remains, relative to the log's own directory. A reference outside the case is not offered.
- **A misspelt name** gets the closest name from the "Valid … types" list the log itself prints (`difflib`, cutoff 0.75, a case-insensitive match first), so the suggestion is always a name this installation accepts: `noSlp`→`noSlip`, `lineer`→`linear`, `PCGG`→`PCG`, `kEpsilonn`→`kEpsilon`.
- **A missing entry that is in the file after all** is the classic missing `;`: `endTime 0.5` without its semicolon swallows the next line, and OpenFOAM then reports `deltaT` as not found. The advice checks the file; if the key is written there it says so and opens that line, else it opens OpenFOAM's own line.
- **A floating-point exception** quotes the last Courant number before the crash; above 1 the advice is about `deltaT`/`adjustTimeStep` and opens `controlDict` at `deltaT`, otherwise it lists the usual causes.
- **An unrecognised error gets no advice.** Its text is in the summary anyway; a wrong guess would stand in front of the real message.

`tests/fixtures/logs/v2606/` keeps the real logs (case path replaced by `{CASE}`, host and date lines dropped); `tests/services/test_log_advice.py` runs each and composes the Foundation forms from its source. Adding a pattern: provoke it on a tutorial copy, save the log there, add the code, its sentences in `log_advice_text.py` with the `i18n/ja.py` entries, and find the other fork's wording in its source.

#### Check Case

**Tools > Check Case…** finds statically the handful of mismatches behind most first-run failures. The checks are Qt-free in `services/case_check.py` and return `Finding` codes, never sentences; `ui/case_check_text.py` words them (the i18n scans cover `ui/` only). `ui/dialogs/case_check_dialog.py` lists them non-modally, and `ui/mixins/_case_check_ops.py` supplies what the service cannot know — the unsaved buffers (`_current_text(path, fallback=False)`, so a file without one is read from disk by the service, `.gz` included), the `#includeEtc` search path and the installation (`installation_info` reads fork and version from its `etc/bashrc`) — opens a finding's file at its line, and adds up to four findings to Run Solver's warnings (not `stop_at_left` or `processor_count`, which Run Solver already words itself).

The boundary check mirrors `GeometricBoundaryField::readField` in both forks (OpenCFD v2606 and Foundation 12 read alike): a literal entry naming the patch, then a literal entry naming one of its groups (in reverse dictionary order), then an `empty` patch with no entry (filled in automatically — both forks), then a regex key (quoted, full match). Groups are those the boundary file lists plus the patch's own type: polyPatch.C adds a constraint type, wallPolyPatch.C adds `wall`, and the check adds *any* type but plain `patch`, because an extra group can only make coverage pass and a fork's own constraint (Foundation 8/9's `cyclicRepeatAMI`) is unknown here. That is also how `#includeEtc "caseDicts/setConstraintTypes"` covers constraint patches — its keys are group names; when no installation is found to resolve it, the union of both forks' keys stands in. The type-agreement check is narrower: `empty`/`symmetryPlane`/`symmetry`/`wedge` patches against a known non-constraint field type, or one of those field types on a `wall`/`patch`; an unlisted type is not judged, nor is a `patchType` override, nor a point field (`pointPatchFieldNew` substitutes the constraint type quietly).

**When in doubt, say nothing.** Every rule below was earned by a false alarm on a real tutorial:

- Before meshing, patches come from `blockMeshDict` only when nothing else will reshape the mesh — no `snappyHexMeshDict`, `createPatchDict`, `extrudeToRegionMeshDict`, `changeDictionaryDict`… in `system/`, none of those utilities (nor `polyMesh`, `foamDictionary`, `m4`) in an uncommented line of `Allrun`/`Allrun.pre`/`Allmesh`, no old `patches` syntax, no non-empty `mergePatchPairs` (Foundation's condenser loses a merged patch), every name a plain word. blockMesh's `defaultFaces` patch is added only when exterior faces are left over and no patch is declared under that name (TJunction declares `defaultFaces { type wall; faces (); }`).
- A field with an `#include`/`#includeEtc` that does not resolve, a `$macro` splice, or a regex that does not compile, is skipped and reported as such; so is a binary-format field. `cellDisplacement`/`cellMotionU` are skipped: motion solvers construct them `READ_IF_PRESENT` with their own patch types, and the overset heatTransferFluxConservation1D tutorial ships an incomplete one and runs.
- Entries that match no patch are reported only beside a missing patch, as a likely misspelling; on their own OpenFOAM ignores them and so does the check.
- `no_start_dir` only when `0.orig/` exists (chemFoam reads no `0/`; mesh demos have none). `already_at_end` only when continuing from results (start > 0): an `endTime 0` case starting at 0 is a utility demo. `stopAt nextWrite` still runs to its first write, so only `writeNow`/`noWriteNow` count. A `writeInterval` more than ten times the run is a deliberate "do not write" (IO/systemCall, pitzDaily_fused), and `deltaT` equal to the run is one ordinary step.
- The dictionary check covers only the solvers in `SOLVER_DICTIONARIES`, and stays quiet when `constant/` is missing or holds no file (a meshing demo), or when a `<name>.template`-style sibling shows a script writes the file (NACA4412). Foundation reads the old names as a fallback (`physicalProperties.C`, `momentumTransportModel.C`) and OpenCFD reads neither new one, so a new name is an error on OpenCFD and on Foundation before the version that introduced it (8 for `momentumTransport`, 10 for `physicalProperties`).
- The overset rules (`_check_overset`) are the ones a tutorial sweep and the source left standing. `oversetInterpolation` is a mandatory `subDict` of fvSchemes (`cellCellStencilObject.H`) and `zoneID` a `MUST_READ` volScalarField found by `findInstance` (`cellCellStencil::zoneID`: a time directory or `constant/`; `0.orig/` counts, being what `restore0Dir` puts in place) — but only for a case *set up to solve*, since a mesh-only donor's controlDict names the solver too (aeroFoil_overset). Three candidates were dropped: `libs (overset)` in controlDict (three of twenty tutorials run without it), a `*OversetFvMesh` in dynamicMeshDict and an `overset` patch (neither shown to be required). A `mergeMeshes` line whose case folder is missing is reported unless the scripts name that folder on another line as well (a `cp -r` that makes it). The box rules compare the two `blockMeshDict` extents through `foam/related_mesh.py` and report only what cannot be meant: no overlap at all, or a donor `_ENCLOSING_RATIO` times the background that contains it. A donor merely *reaching outside* is legal (`overInterDyMFoam/twoSquaresOutDomain`), and a script that runs `transformPoints` and friends makes the boxes say nothing. Twenty overset cases in each OpenCFD tree from v2212 to v2606 (sixteen in v2106/v2206): no finding. The corpus test's view now links a case's neighbours beside it, so `../cylinderMesh` leads somewhere.

Verification, the method of the function-object work: each finding was provoked on a copy of the v2606 cavity and the real `icoFoam`/`decomposePar` run for its error text (writeInterval and deltaT past the end exit 0 having written nothing; `endTime` already reached prints `End` at once), and `tests/services/test_case_check.py` holds a case for each. The false-alarm guard is `tests/services/test_case_check_corpus.py`: every tutorial of the v2606 and Foundation-12 trees, viewed as after `restore0Dir`, must produce nothing beyond five reviewed findings — four deliberate `stopAt writeNow` setups and one real latent bug (v2606's interIsoFoam/standingWave asks for 1 subdomain with `n (2 1 2)`; `decomposePar` on it stops). Measured once over all thirteen local trees (v2212–v2606, Foundation 7–12 and dev) with the same result, and by running the real `blockMesh` on the 199 v2606 tutorials whose mesh is blockMeshDict alone: no further finding, and the inferred patches matched the written `boundary` in 198 (the other missed an `empty` patch, which cannot raise a finding).

- The extrudeMeshDict rule (`_check_extrude`, over `foam/extrude_model.py`) reads `system/extrudeMeshDict` the way the installation in use does, so it needs a known installation and says nothing about a file with an `#include`, a `$dict;` splice or a code block. The releases disagree about where a model's settings go, and a dictionary copied from another release's tutorial is how a beginner meets it: OpenCFD and Foundation 7–12 read `extrudeModel <word>` and the settings from `<class>Coeffs` (`plane` → `linearNormalCoeffs`, `wedge`/`cyclicSector` → `sectorCoeffs`) or the top level; Foundation 13 also takes `extrudeModel { type …; }` and reads the coefficients under the *selected* name (`wedgeCoeffs`); Foundation 14 reads the model's own dictionary (`extrudeModel {}`, else `<model> {}`, else `<model>Coeffs`, else the top level) and requires `nLayers`/`expansionRatio` there, except for the single-layer `plane` and `wedge`. Reported: an unknown model (with the rename `radial`/`sphericalRadial` named), a dictionary-form model on a release that reads a word, the settings under another release's Coeffs name (one finding, *rename it*, not one per key), OpenCFD's `point` where Foundation reads `axisPt`, and a required key missing or written where the release does not look. Each layout was confirmed by running `extrudeMesh` on Foundation 12, 13 and 14 (F12's `sectorCoeffs` fails on 13 and 14 with "keyword axisPt is undefined", F13's `wedgeCoeffs` on 12, top-level `nLayers` beside `linearNormalCoeffs` on 13 and 14, `extrudeModel {}` aborts on 12). No tutorial of the 19 local trees is flagged under its own release (`tests/foam/test_extrude_model.py`'s corpus test). These findings are about the meshing step, so Run Solver's pre-flight leaves them out (`EXTRUDE_CODES`).

To add a check: a code in `case_check.py` (and `FINDING_CODES`), its sentence in `case_check_text.py` with the `i18n/ja.py` entry, a provoking case in the service tests, and a corpus run — a new finding on an unbroken tutorial is a false alarm until a reviewer can verify why it is right.

#### Plot Results

**Tools > Plot Results…** plots the text output of a case: what function objects write under `postProcessing/`, and the residuals in solver logs. The layers are kept apart so that the window, a saved image and an exported script cannot disagree:

- `services/plot_data/` (Qt-free) finds and reads the data. `_discover.find_sources()` walks `postProcessing/` up to four levels for directories holding time directories (so region subdirectories work), and groups files into `Source`s: a **series** a function object appends to, whose restart segments — a new `<startTime>/` directory, or OpenCFD's `force_<time>.dat` beside an existing file (`writeFile::newFileAtTime`; Foundation 7's `logFiles` does the same) — are stitched in start-time order, a later segment replacing the overlap; a **profile**, a sampled set (`.xy`/`.csv`/`.raw`) with one file per time; and **residuals**, a `log.*` judged by content (`Initial residual` plus `Time =` steps in its first 256 KB), not by name, since `log.fluentMeshToFoam` is no solver and `log.foamRun` is one. `Source.key` is the case-relative path minus the time directories, which is what "Plot This Column in Every Case" matches across cases. Geometry output (`.vtp`, `.vtk`, …) is skipped by suffix, other files by a 4 KB sniff. Tables are cached on `(mtime_ns, size)`.
- `services/plot_data/_reader.py` parses one file and is **self-contained** (stdlib only, no project imports), because the exported Python script embeds its source verbatim; `tests/services/test_plot_data.py` imports a copy of it with `-I` to keep it so. A frozen build ships it as data for the same reason (`foam-dictionary-editor.spec`).
- `services/plot_spec.py` is what a plot shows: `PlotSpec` (series — each with its sample time, x column, label and style —, axes, title, grid, legend and its place, font sizes, image size, frame rate) as JSON-able data, and `resolve()`, which loads every series, drops NaN points (a residual not solved in a step, a column a restart segment lacks — a NaN would break the line) and fixes the legend labels and axis titles both outputs then read.
- `services/plot_render.draw()` draws a resolved spec on a `matplotlib.figure.Figure` — no pyplot, so no global state — and `services/plot_script.py` writes the same spec out: a matplotlib script whose plotting calls mirror `draw()` one for one, and a gnuplot script with a `.dat` snapshot. `tests/services/test_plot_script.py` runs the exported script and compares its figure with `draw()`'s artist by artist (lines, labels, scales, limits, ticks, legend text and placement, size); a change to one side fails until the other follows. The legend's placement goes through `plot_spec.legend_kwargs()`, which both sides call. A legend dragged in the window is stored as `legend_loc = "custom"` plus `legend_at`, its lower-left corner in axes fractions (the dialog reads the legend's extent on mouse release), which is exactly what matplotlib's tuple `loc` means; gnuplot gets `set key at graph x, graph y left bottom`.
- `services/plot_animation.py` steps the sampled lines through their output times (frames, fixed ranges, the stamp) and writes GIF/MP4/PNG frames; `services/plot_export.py` writes a data set or the plotted lines as a CSV with headings and a `.source.txt`; `services/plot_output.py` is the rule for where any of it may be written, and writes atomically.
- `ui/dialogs/plot_results_dialog.py` builds the spec from its widgets and owns no plotting logic, beside `line_settings_dialog.py` (one line's settings) and `data_file_viewer.py` (a data file read-only); `ui/mixins/_plot_ops.py` checks matplotlib is installed before importing it, since the dialog imports matplotlib at module level.

**The file formats** were surveyed from real OpenCFD v2512/v2606 output and, with no Foundation build available, from Foundation 7/dev source. Every function object that writes a table uses `writeFile`'s convention (`writeCommented`/`writeTabbed`: `#` comment lines, the last before the data naming the columns), and the reader keys off the *first data row's shape* rather than the header: each top-level cell is a number, a word or a parenthesised group, flattened one column per number. The header is used when its token count matches the cells (each cell expanded: a 3-vector to `_x/_y/_z`, 6 and 9 to tensor components, Foundation's nested `forces(pressure viscous)` over `((p) (v))` to `forces_pressure_x`…) or the flat width; OpenCFD's per-bin blade files name one header over ten columns, numbered `Cd(per bin) [i]`; probe columns become `probe<N>`. Words never plot (solverInfo's solver names, `N/A`), but a word column that varies while x repeats — `wallShearStress` one row per patch, `fieldMinMax` one per field — pivots into a column set per word; booleans never pivot. A header repeated mid-file (a mesh topology change rewrites it, seen in `surfaceFieldValue`) is skipped like any comment, and rows of another width are counted, not misread. Sampled sets: Foundation 10+'s raw writer prints a `#` header (`setWriter::writeTableHeader`) and separates segments with blank lines; OpenCFD and older Foundation print none and name the fields in the file name (`<set>_<f1>_<f2>.xy`, scalars before vectors), decoded against the column count by trying every way to rejoin `_`-parts (`p_rgh`) and both axis widths (one column, named `position` because it is x, y, z or the distance along the line as the set's `axis` says and the file does not, or `x y z`), preferring a split that does not take a known scalar (`p`, `k`, `alpha.*`) for a vector. Names that cannot be decoded become `col N`. Residuals keep the first `Initial residual` per field per step: PIMPLE's outer correctors and PISO's pressure correctors repeat the line.

**The view previews the saved image.** `_PreviewArea` owns the canvas and sizes it to **Image size**'s aspect ratio, as large as fits, centred over a `Dark` margin (`Mid` is near-white under the desktop theme), and sets the figure's dpi to the resulting pixels per inch first — matplotlib's Qt `resizeEvent` sets the figure's inches to the widget's pixels over the figure's dpi, so the inches survive the resize, and text in points then takes the same share of the figure as in the file. `_original_dpi` is set alongside (logical; `figure.dpi` is that times the device pixel ratio), because matplotlib rescales from it when the window moves to a screen with another ratio. **Fit to window** puts the canvas back to filling the space at 100 dpi. The agreement is close, not exact: text is measured at the resolution drawn, glyph widths round to whole pixels, and `tight_layout` follows — `test_the_view_previews_the_saved_image` holds axes and legend to within 0.015 of the figure (Fit to window misses by ~0.09) and the ticks and inches exactly.

**Font sizes** are `PlotSpec.title_size`/`label_size`/`tick_size`/`legend_size` (points; None is matplotlib's default), shown in `_FontSizeSpin`s whose Default (0) states and steps from `plot_render.default_font_sizes()` — read from rcParams, since they are relative to `font.size` — rather than from 1 pt; applied as explicit `fontsize=` arguments and `tick_params(labelsize=)` rather than through rcParams, so the exported script shows them in the calls a reader edits; `legend_kwargs` carries the legend's; gnuplot gets `font ',<size>'` on the title, labels, `set tics` and `set key`.

**Per-line settings and saved plots.** A `Series` also carries its `x_column` (empty: the data set's default, `plot_data.default_x_column` — the first column, except a line sampled with `axis xyz`, whose leading `x y z` columns hold the points: it is drawn against the coordinate that varies most, because on a line along y the first column is one number and every value would stack at it. `resolve` and `PlottedLine.x_name` both use it, and the column list leaves that column out. The dialog's **Plot Against** (`set_plot_against`, `_plot_against`) sets `x_column` for every line of a data set, unticked ones and those ticked later included, but never makes a column its own x) and a style (`color`, `linestyle`, `marker`, `linewidth`, each empty for matplotlib's default). `style_kwargs()` turns it into `Axes.plot` arguments for both `draw()` and the exported script, whose `SERIES` entries carry `x_column` and `style`; gnuplot gets the nearest `lc`/`dt`/`lw`/`pt` and `lines`/`points`/`linespoints`. Save Settings… writes `spec_to_json(spec)` — `{"format": "fode-plot", "version": 1, "plot": …}`, case paths absolute — and Load Settings… reads it through `spec_from_json`, lenient past the envelope like `from_dict` (a malformed colour or style falls back to the default). `PlotResultsDialog.apply_spec` replaces what is ticked, adds cases the window lacks and returns, rather than raising on, the lines it could not find.

**Time and animation.** A sampled line's time is `Series.time`, chosen per line in Line Settings (empty: the latest); there is no per-data-set time. The Time slider moves every sampled line together: position 0 is the ordinary plot, the others frames from `plot_animation` (see its module entry below). `PlotResultsDialog.shown_spec()` is the plot as shown — on a frame, that frame, with fixed axes, pinned colours and the stamp — and every output is made from it: Save/Copy Image, both scripts (which take the stamp) and Export Data; Save Settings keeps `spec()`, the plot as set up. `data_set_time()` (the frame's, else a line's chosen time, else the latest) is what Open File, Save as CSV and the tooltips name.

**Auto-refresh** is a 2 s `QTimer` calling `auto_refresh()`: it rescans the cases with ticked columns with `find_sources` (a new output time or restart segment changes a source's paths), every fifth check all cases (a new data set → `reload(keep_view=True)` rebuilds the tree), and stats the ticked columns' files; it redraws (`replot(keep_view=True)`) only on a change. `keep_view` compares the axes' limits with `_drawn_limits`, those of FoDE's last draw, and puts a user's zoom or pan back after redrawing. It does nothing while the window is hidden or minimized, or while a mouse button is held (a legend drag or a zoom box in progress), and slows to 10 s once the plotted files exceed 50 MB, because `load_source` re-reads a changed file whole — reading only what was appended is the step after this, if real cases need it. The reader's `_read_text` drops an unterminated last line, but only for a file modified in the last 10 s: a solver appends a row at a time, and a read can land mid-row (`1.2` of `1.2345`), while a finished hand-saved CSV may lack a final newline and keep that row. Verified against a running simpleFoam: 40–100 ms a redraw, a few ms a check with nothing new, and one probe row per time step throughout.

**Clear Plot, Reset Plot Settings, a narrow window.** Clear Plot unticks every series and `_set_ticked` stashes each unticked `Series` in `_unticked` by `(case, data set, column)`, so ticking it again restores its label, colour, style and x column; a line whose data set vanished on a reload is dropped the same way, and Remove Case forgets that case's stash. Reset Plot Settings is `apply_spec`'s settings half (`_apply_settings(PlotSpec())`) with the series left alone, and puts the automatic log axis back for residuals. The button and settings rows are `_FlowRow`s: a `FlowLayout` subclass that asks for one line's width and wraps only when squeezed, in a widget that sets its own minimum height from `heightForWidth` on resize — height-for-width does not pass through the `QSplitter` the window is built on, and without it a wrapped row's lower lines were drawn under the next row.

What it does not do yet: read only the appended part of a large file, or read binary or VTK output, which is ParaView's.

#### Lesson Recording

**Case > Lesson Recording** records a teacher's work on a case and later writes a Markdown guide for students. The engine is Qt-free, `services/lesson/` (`LessonRecorder`, `build_steps`, `render_markdown`, `generate_guide`); `ui/mixins/_lesson_ops.py` is the glue and `ui/lesson_text.py` the words. The package docstring has the API.

**The log is append-only.** `<case>/.fode-lesson/events.jsonl` gets one JSON object per line, flushed per event: a `meta` line (variable, root, start time, untracked files), `resume`/`stop` lines bracketing each recording window, then events by their `type`: `save`, `command`, `note`, `output` (a file a command changed), `result` (a command's result, captured before its log was overwritten), `outside` (an edit made outside FoDE) and `shot`, and the `action`/`action_output`/`action_end`/`artifact`, `case_switch` and `view` events described below. Nothing is rewritten, so a crash loses at most the line being written, and a guide can be regenerated from the log alone. `start/` holds the case's text files as they were at Start (the baseline for what is later "before"); `shots/` holds the pictures the UI writes, `artifacts/` the copies of files actions saved, `baselines/<id>/` the files of each case the recording was continued into (see below), and `edits.json` the Review Steps edits (below) — the one file there that is rewritten, and never needed to read the log. Every write goes through `services/case_paths` (`LessonWriteRefused`), because a case can plant a link at `.fode-lesson`.

**One place for the recorder's state.** Every event written (`_append`) and every event replayed on resume goes through `_observe`, which alone updates the last-known texts, the commands, the captured results, the time an outside edit is dated from and the view dedupe; which events do what is three tuples at the top of `_record.py`. A resumed recorder is therefore in the live one's state by construction, which a test checks field by field. Which files are tracked is likewise one rule (`_listed`, `_too_big`, `_scan`) used by Start, the rebase after a case switch and every change check. The folder layout (`events.jsonl`, `edits.json`, `start/`, `shots/`, `artifacts/`, `baselines/`) is spelled once, in `services/lesson/_layout.py`, which the recorder, `build_steps` and the edits all join paths through. On the UI side, every recorder call that must not break the operation around it goes through `_lesson_try(lambda rec: …)` — nothing while no recording runs, an error reported to the status bar — and the 3-D picture through `BlockMeshPanel.can_screenshot()`/`screenshot(path)` rather than the panel's private plotter. `_lesson_view_changed` parses the new text first and the old one only for a file the view draws; a script or log is never parsed. Actions do not nest: `begin_action` raises while one is open (the UI's `_lesson_action` reports it and runs its body unrecorded), because an inner one would end the outer one early and split its files. A picture a step names that is not on disk is left out by `render_markdown` (`missing_images`) and one `generate_guide` cannot read is cut from the Markdown, so a guide never carries a broken image link; `GuideReport.missing_images` is what the Written box reports.

**Read before, record after the write.** `_lesson_before_write` reads the file's disk text just before `write_foam_file`; `_lesson_after_write` calls `record_save(path, disk_before, after)` only once the write succeeded, so a failed write leaves no step. The old text is what the recorder compares with the last text it knows: a difference there is an edit made outside FoDE just before the save, recorded first as its own step. The two hooks in `_file_ops.py` (`_lesson_before_write`, `_lesson_after_write` in the mixin) wrap each `write_foam_file` in `save_file` and `save_all_files`; `_run_in_terminal` calls `_lesson_record_command`, the one place FoDE sends a command. Every hook is a no-op without `self._lesson` and reports a recorder error to the status bar instead of raising — a lesson must never break a save.

**Attribution: a hidden step is worse than an over-flagged one.** On every `record_*` and on `stop`, `check_outside()` diffs the disk against the last known text of every tracked or newly listed file. A difference is credited to a command (`CommandOutputEvent`) only for a file under a numeric time directory (`0/`, `0.5/`) that lies in a recorded command's run window (command time to its log's `mtime`), or when a log-less command was sent since the last check. Everything else — `system/`, `constant/`, a hand edit during a run — becomes an `OutsideEditEvent`, which the guide shows as a warning step without a screenshot. A command typed by hand leaves no event, but `build_steps` merges every `log.*` whose header start time falls inside a recording window and that no recorded command named, as a command of origin `log`. A log a recorded command names is skipped there, so a run typed by hand into the same log is found by the recorder instead: `_check_reruns`, at the start of every check, reads the header of the latest command's log for each log name. A start time earlier than the command is a log not yet rewritten; the first one at or after it is that command's run (`_run_started`, kept on its `result` event as `started`, so a resumed recorder remembers it); a later one is a new run, appended as a `command` of origin `log` dated by its header. A finished run's result is captured as soon as a check sees it, so the next run cannot overwrite it; a run replaced before it was seen to finish gets `unknown`. A log holds its last run only, so two runs between checks are one step.

**Steps and wording.** `build_steps` turns events into `FileEditStep`/`CommandStep`/`NoteStep` data (and the `ActionStep`/`CaseSwitchStep`/`ViewStep` below) — key paths, values, snippets and result codes, no prose. `diff_changes` uses `foam/diff.py`'s tree diff (a list changed in few items is reported per item; a long value or a block becomes a before/after snippet capped at `MAX_SNIPPET_LINES`; a side that does not parse, or a script, falls back to a unified diff) and fills the schema description and default from `schemas`. `render_markdown` words the steps through an injected `LessonWording` protocol (`services/lesson/_render.py`), implemented by `ui/lesson_text.py` with `tr()`: `tests/test_i18n.py` and `tests/ui/test_translatable_strings.py` scan `ui/` only, so a sentence written in `services/` would ship untranslated in silence (the same rule as `case_check_text.py`). The guide is in the UI language.

**Masking.** `PathMasker` replaces the chosen root by `$VARIABLE` and the home directory by `~` in the *whole* rendered text, as whole path components only, for both the path as given and its realpath. A picture cannot be masked, so `render_markdown` lists in `RenderResult.leaks` the steps that have a picture and whose unmasked text names the root or home; `generate_guide(..., allow_leaks=False)` then writes nothing and reports them, and `_lesson_generate_guide(parent)` asks before calling it again with `allow_leaks=True`. `generate_guide` also refuses (`GuideRefused`) an output folder inside `.fode-lesson` or the case's own directories, by the rule `plot_output.refusal` gives Plot Results.

**Screenshots** are taken by the mixin after the write, deferred with `QTimer.singleShot` so the tree and viewer have refreshed. The tree picture is `self.tree.viewport().grab()` — the widget alone, never the window, so the status bar and the terminal cannot appear. With **Select Changed Entry for Screenshots** on, `_index_for_key_path` resolves the first change's guide key path (`PISO.nCorrectors`, `blocks.[0]`; keys may hold dots, so it matches the longest row key at each level) and selects and scrolls to it. The 3-D picture is `plotter.screenshot(path)`, never `QWidget.grab()` (black for VTK), and only when `_viewer_kind_for` says the file feeds the viewer, the panel has a live plotter, and `_lesson_view_changed` finds the drawing changed: it parses the text before and after, expands includes as the viewer does, and compares `repr(viewer_dicts.drawn_data(kind, root, name))` — the same extractor the panel runs, all plain Python data, so `repr` is a full comparison. A new file or a text that does not parse counts as changed. Without it a `controlDict` that pulls in sampling lines got a picture of an unchanged scene for every `endTime` edit. Only the open file is pictured.

**Actions, artifacts, menu keys, styles.** A FoDE operation that writes files itself (not through Save) is an *action*: `rec.begin_action(kind, params)` … `end_action(id)` (or `with rec.action(...)`), after which every file that differs from its last known text is an `ActionOutputEvent` of it, and `attach_artifact(id, path, "image"|"file")` copies a saved picture or file into `.fode-lesson/artifacts/`. While an action is open the recorder attributes *every* change to it and does no outside/command attribution, so **open it only around FoDE's own writes, never around a dialog the user sits in** — a hand edit made while a dialog is open would be hidden in the action. The pattern is therefore: the dialog returns, then `with self._lesson_action(kind, params): <the writes>`; `_lesson_action` yields the id (None when not recording), runs the body regardless of any recorder error, and closes the action even if the body raises. Instrumented: `_write_function_object` (`add_function_object`, params from `FunctionObjectDialog.lesson_info()`: template as `category/name` and only the entries changed from the template), `_write_new_scripts` (`create_allrun`), Stop Background Run's `request_stop` and `finish_stop` (`stop_background_run`, the latter with `restore`), and the file-list handlers in `_file_mgmt_ops.py` (`file_op` with `op` = create/backup/delete/duplicate/copy_into_case/duplicate_dir/delete_dir/clean_backups; Add Files only edits `.foam-editor-files.json`, so it is not an action). Files FoDE saves *outside* the case reach the recorder as signals, so the dialog stays lesson-agnostic: `PlotResultsDialog.file_saved(kind, path, settings)` (after each successful Save Image, Export Script, Export Data, Save Animation — never Save Settings or a clipboard copy; connected in `_plot_ops.py`) and `BlockMeshPanel.image_saved` (`view_save_image`, with `visible_overlay_names()`) both land in `_lesson_record_file_saved`: one action holding the settings plus the artifact (an image for png/jpeg/gif/svg, otherwise a file; a PNG-frames folder attaches its first frame). Commands carry a *menu key* — `_run_in_terminal(cmd, menu=…)` passes it to `record_command(menu=…)`: `run_tool:<tool>`, `run_solver`, `restore_0`, `run_allrun`, `run_allclean`, `clean_case`, `post_process`, `allrun_step`, `add_function_object_run` — and `ui/lesson_text.py` turns a key into the Tools-menu label with the menu's own `tr()` literals, so a Japanese guide names the Japanese menu entry. No command gets a 3-D picture (it would show the dictionaries, not the result). `render_markdown(style=…)` has two styles, chosen in `_lesson_ask_style` before the folder dialog: `"fode"` (`action_heading`/`action_lines`, pictures, `action_files`) and `"openfoam"` (`action_heading_plain`/`action_lines_plain`, file changes shown as for a save, image artifacts kept, an action with neither dropped and unnumbered). Each style has its own output names (`guide_file_name(style)`: `guide.md` + `images/`, `guide-openfoam.md` + `images-openfoam/`), because the step numbers differ between the two and the picture names would collide in one folder. A `postProcess`/`foamPostProcess`/`<solver> -postProcess` command (or menu `post_process`) is headed *Post-process (function)*.

**Leaving the case: decided before, applied in `_load_case_dir`.** A recording belongs to one case, but a teacher may duplicate it and go on in the copy, so a case switch is a question with three answers rather than a silent stop. The decision is taken *before* anything changes, by `_lesson_begin_switch(target, via, source_dir=, cancellable=)` — `_lesson_confirm_leave` (no question when nothing records or the target is the open case) puts up **Continue recording in <target>** / **Stop recording** / (Cancel) with the default Continue after a duplicate or Save As and Stop for a plain open — and left in `_lesson_switch`, one frozen `LessonSwitch(choice, via, source_dir)` (`ui/app_state.py`) so the three parts are set and cleared together. Callers that open a case on the user's initiative (`open_case`, `open_from_library`, the Cases tab/Case Browser, drag-and-drop) ask cancellably and open nothing on Cancel; `_run_duplicate` and Save As ask only when the copy is about to be opened, so there is no Cancel. Every Duplicate Case is `"duplicate"`, also of a case other than the open one (a tutorial from Find Examples or the Case Library): *copy X as Y* is the step a student repeats, and the source path is recorded. `_load_case_dir` then calls `_lesson_case_changing`, which on a real change (not a reload) closes Review Steps and applies the decision: the pending choice (or, for a path that did not ask, a non-cancellable question defaulting to Stop) either rebinds `self._lesson = rec.move_to(dir, via=, source_dir=)` or stops it, and the pending state is cleared on every path. A refused move (`LessonWriteRefused`/`OSError`) stops the recording and says so; `move_to` leaves the old recording intact. The new case's files become the baseline — none of their differences from the old case is an outside edit — and, except for `"moved"` (the same files), they are kept in `baselines/<event id>/` with the `case_switch` event marked `baseline`: replaying that event loads them, so a recording resumed later compares with the case it is in, not with `start/`. (Before, a resume after continuing into an unrelated case reported every difference between the two cases as an outside edit.) A folder moved or renamed in the Case Browser calls `_lesson_follow_move(source)`, which sets `"continue"`/`"moved"`: `.fode-lesson` travelled with the folder, so `move_to(via="moved")` copies nothing and the old folder is not read. Deleting the open case adds an info line to the delete question and stops the recording before the trashing, and `closeEvent` calls `_lesson_close_notice` (after the questions that can cancel the close), an OK-only notice shown only if a recording was running. In the log the switch is a `case_switch` event; `build_steps` makes a `CaseSwitchStep`, worded by `LessonWording.case_switch_heading`/`case_switch_lines` in both styles.

**Viewed steps.** What FoDE *showed* the teacher is a step too (`ViewEvent`/`ViewStep`, kinds `log_summary` and `check_case`). `LogSummaryDialog` emits `log_viewed(path, summary, advice)` from `_reload` and from its `showEvent` — **only while visible**, since it also reloads on case changes while hidden (`set_case_dir` reloads quietly even when visible: another case's default log is not something the user looked at) — with the summary capped at 60 lines and each advice as one `title: text` string; `_show_log_summary(path)` is the one entry (Tools menu and Allrun Steps' Open Log), so the first show records once. `_refresh_case_check` records Check Case's findings and skipped checks with the dialog's own worded strings when the dialog is visible. `LessonRecorder.record_view` drops a view identical to the latest step-making event's. Add Note's picture is the teacher's choice (`ui/dialogs/lesson_note_dialog.py`: None, 3-D view, Tree); only a chosen picture is taken; a note gets no automatic 3-D picture.

**Review Steps: edits beside the log.** `services/lesson/_edits.py` keeps the teacher's tidying in `.fode-lesson/edits.json` — `LessonEdits` with an `order` of step ids, per-step `StepEdit` (hidden, title, comment, a note's text, no screenshots), `merges` and `notes` added in review — and never touches `events.jsonl`, so the recording stays the source of truth and an empty file (removed on save) is the recording as made. Everything is keyed by `event_id`, which is why a recording continued later keeps its edits: `review()` puts a step the saved order does not know after its nearest earlier step in time. A merge needs the texts, not the diffs, so `FileEditStep` carries `before_text`/`after_text` (excluded from `repr`/`==`), and `_merge` diffs the earliest edit's before against the latest's after *at the anchor's place and id*; changes that cancel out make the step `empty`, which leaves the guide. Every step class has `title` and `comment`; `render_markdown` words a title through `custom_heading` and appends the comment after the body, both masked and counted in the leak check. `generate_guide` applies the saved edits (`apply_edits(build_steps(…), load_edits(…))`); `load_edits` is lenient by design — a malformed file is no edits, never a guide that cannot be written. `RenderResult.sections` gives each step's masked Markdown and pictures, which is how `ui/dialogs/lesson_review_dialog.py` previews one step in a `QTextBrowser` (pictures by file URL, scaled to the preview's width); a step not in the guide is rendered alone so it can still be read. The dialog is **non-modal**, cached on `_lesson_review_dialog` like Plot Results: GNOME's `attach-modal-dialogs` (on by default in Ubuntu) glues a modal dialog to its parent — no title bar, not movable, resized symmetrically about its centre — which suits a quick question, not a window kept open beside the guide. Being non-modal it must not outlive what its edits belong to, so `_lesson_close_review(cancellable=)` closes it through `close_asking()` before Start (cancellable: Start Over would wipe the recording), a case switch in `_load_case_dir` and `_close_case` (not cancellable: the switch is under way), and `closeEvent` (cancellable); the menu's Generate Guide… goes through the open window (`request_generate`) so its unsaved edits are saved first. The dialog holds a copy of the edits and writes them only on Save, which leaves it open; Close/Esc/the window's close button reach `close_asking`, which asks Save / Close without Saving / Cancel over unsaved edits. Undo and Redo are two stacks of `LessonEdits` copies (20 deep): `_checkpoint()` pushes before each change and clears Redo, typing is coalesced per `(step id, field)` until the selection or the kind of change moves on, and a text field keeps its own Ctrl+Z while it has focus. The window's Generate Guide… saves, then emits `generate_requested`, which the mixin connects to `_lesson_generate_guide(dialog)` — the menu item's flow with every question parented to the dialog (hence `_confirm`/`_error`'s optional `parent`), so none opens behind a modal window. `lesson_masker()` gives it the guide's own masker.

**Lifecycle.** `_load_case_dir` applies the leave decision when the directory changes (a reload of the same case keeps the recording), `_close_case` stops it, and `closeEvent` stops it with a notice (after the questions that can cancel the close). Generate Guide is enabled only when not recording.

#### Modules behind the Tools menu

- `services/background_run.py` — Qt-free: `background_command()`, `active_run()`, `request_stop()` and `finish_stop()` behind background runs and Stop Background Run; see [Background runs](#background-runs).
- `services/allrun.py` — Qt-free: `read_allrun()`, `step_state()`/`step_states()`, `step_command()`/`run_from_command()` — the Allrun as steps marked from their logs; see [Allrun Steps](#allrun-steps).
- `services/allrun_create.py` — Qt-free: `read_log_header()`, `propose()`, `render_allrun()`/`render_split()`/`render_allclean()`, `user_row()`, `write_script()` — an Allrun (optionally with Allrun.pre and Allrun-parallel) and Allclean from a case's logs; see [Create Allrun from Logs](#create-allrun-from-logs).
- `services/case_check.py` — Qt-free: `check_case()` — Tools > Check Case…'s pre-flight, returning `Finding`/`Skip` codes worded by `ui/case_check_text.py`; see [Check Case](#check-case).
- `services/domain_bounds.py` — Qt-free: `domain_bounds()` — the case's extent from `blockMeshDict` (includes, `$vars`, `#eval` and scale resolved, an unsaved buffer winning; never `polyMesh/points`), flagged as a `snappyHexMesh` background box when `snappyHexMeshDict` exists; feeds `function_templates.suggest_values()`.
- `services/field_integrity.py` — Qt-free: is one OpenFOAM output file whole? `inspect_file()` reads its two ends — the closing `// *** //` line, the `FoamFile` header's `object`/`class`, the `internalField` count — and `read_mesh_sizes()` the owner note; a `.gz` is read past its head only with full=True.
- `services/function_templates.py` — Qt-free: OpenFOAM's function-object templates (`etc/caseDicts/postProcessing` of the user's installation), read and filled — `list_templates()`, `parse_template()` (each entry's kind from Foundation's `<placeholder>` or from the key and example value; `type/libs` hidden; a template with C++ code not formable), `render()` (only edited entries rewritten, comments and `#includeEtc` kept byte for byte), `add_include_func()/function_names()` for `controlDict`'s functions, `case_field_names()/case_patch_names()` for the pickers.
- `services/foam_monitor.py` — `patched_foam_monitor()`: copies the installed `foamMonitor` script to a chmod-755 tempfile with the gnuplot reread-deprecation fix applied (`reread` becomes `load ARG0`, and gnuplot is started with `-e "load '$GPFILE'"` so that `ARG0` is set; the same fix exists as a local, untracked `foamMonitor_gnuplot_reread_fix.patch`, which `.gitignore` excludes with `*.patch`); `ui/mixins/_foam_monitor_ops.py` launches that tempfile.
- `services/example_search.py` — `discover_installations()/search_examples()`: find OpenFOAM installs (`app_config/foam_env` env reading → well-known paths) and scan their `tutorials/` + `etc/caseDicts/` for a keyword, returning `SearchHits` (matched lines, enclosing tutorial case root).
- `services/log_advice.py` — Qt-free: `advise()` — View Log Summary's advice: FATAL ERROR blocks and `sigFpe` traces matched to `Advice` codes with the file and line to open, worded by `ui/log_advice_text.py`; see [Log advice](#log-advice).
- `services/log_summary/` — Package: `parse_log()/format_summary()` condense `blockMesh/snappyHexMesh/topoSet` and solver run logs (`log.*` stdout, not `FoamNode` dict trees; solvers detected by time-loop shape, not name) into a short `LogSummary` report.
- `services/log_summary/__init__.py` — re-exports `LogSummary/LogWarning/PhaseSummary`; `parse_log()` dispatches on utility `name/shape`, `format_summary()` renders the report.
- `services/log_summary/_types.py` — `LogSummary/LogWarning/PhaseSummary` dataclasses + generic header and FOAM `Warning/FATAL` ERROR parsing shared by every grammar.
- `services/plot_data/` — Qt-free: Plot Results' data sets — `find_sources()`, `load_source()`, the self-contained reader `_reader.py` (`read_table()`, `stitch()`, `read_log_residuals()`); see [Plot Results](#plot-results).
- `services/plot_spec.py` — Qt-free: `PlotSpec`/`Series`/`Axis` and `resolve()` — what a plot shows, loaded and labelled.
- `services/plot_render.py` — `draw()` — a resolved spec on a matplotlib `Figure` (no pyplot), with a CJK font fallback for non-ASCII labels.
- `services/plot_script.py` — Qt-free: `python_script()` (embeds the reader, mirrors `draw()`), `gnuplot_script()`/`gnuplot_data()`.
- `services/post_process.py` — Qt-free: running function objects on existing results — `post_process_tool()` (`postProcess`, or Foundation 11+'s `foamPostProcess`, from the installation's `applications/` tree), `needs_solver()` (by the function's type: the `system/<name>` file's own, its included template's, or the name), `invocation()` (plain, `<application>` `-postProcess`, or `foamPostProcess` `-solver` `<module>`).
- `services/process_tree.py` — Qt-free, Linux `/proc`: `child_processes(pid)` and `running_command_names(shell_pid, job_control=…)` — what the Terminal tab's shell is still running, for the close / mode-switch warning; `processes_in_directory(dir, exclude_tree_of=…)` — anything other than FoDE working in a case (its cwd, or an OpenFOAM `-case` argument), for Delete `processor*`; `files_written_in(dir)` — the case's files a process working there has open for writing (`fdinfo` access mode), which turns an incomplete Allrun step into Running; FOLLOWERS (tail) never count as running, and `follower_pids()` names them so the Terminal tab can stop one before sending a command.
- `services/solver_run.py` — Qt-free reads behind Run Solver and Run decomposePar (`controlDict`, `decomposeParDict`, `processor*` state, name and suffix validation).
- `services/processor_deletion.py` — Qt-free engine of Delete processor* Directories: the safety checks `check_processor_deletion`, `verify_compressed()` and `case_activity_problem()`, and `delete_processor_data`; see [Deleting processor* directories](#deleting-processor-directories). Split out of `solver_run.py`.
- `services/tool_options.py` — `ToolSpec/ToolOption` specs (`TOOL_SPECS`, `SOLVER_SPEC`) + `build_args()/build_command()` for the Tools-menu "Run *" options dialogs; always tees to `log.<tool>`, optionally wrapped as mpirun `-np` N … `-parallel`; background=True composes the detached form from `services/background_run.py` instead of `| tee`.
- `ui/processor_deletion.py` — `run_deletion_with_progress()`: a verified `processor*` deletion on a worker thread behind an application-modal `QProgressDialog` with Stop; on the same thread it first re-checks for processes in the case and, if asked, reads every compressed root file to its end, deleting nothing when either finds a problem.
- `ui/mixins/_background_run_ops.py` — Mixin: runs that outlive FoDE — the background checkbox on Run `Solver/Allrun`, Stop Background Run, polling, the toolbar badge, the stop report and the close reminder (`services/background_run.py` holds the Qt-free half). Split out of `_tools_ops.py`.
- `ui/mixins/_allrun_ops.py` — Mixin: Tools > Allrun Steps… — reads the plan with the unsaved buffers, confirms and sends a step or run-from-here to the terminal (Check Case before a solver step), opens a log in View Log Summary; `_allrun_steps_dialog` is cached like the other non-modal windows. Also Tools > Create Allrun from Logs…: proposes, shows `CreateAllrunDialog`, and writes the scripts (`_write_new_scripts`), refusing when an `Allrun` exists.
- `ui/mixins/_case_check_ops.py` — Mixin: Tools > Check Case… — runs `services/case_check` with the unsaved buffers and the installation, shows `CaseCheckDialog` (kept alive as `self._case_check_dialog`, re-run on a case switch while visible, hidden on close), opens a finding's file at its line through `_file_ops._open_file_at_line` (shared with View Log Summary's advice), and words up to four findings for Run Solver's warnings; see [Check Case](#check-case).
- `ui/mixins/_function_object_ops.py` — Mixin: Tools > Add Function Object… — finds the installation's templates, shows `FunctionObjectDialog` **non-modal** (held on `_function_object_dialog`; a second click raises it), writes `system/<name>` and `#includeFunc` `<name>` from its `finished` signal, lists and opens the new file. Non-modal because GNOME attaches a modal dialog to its parent (`attach-modal-dialogs`), which pinned it over the 3-D view its preview draws in. The case can therefore change while it is open: `_function_object_can_add`, the dialog's accept guard, re-checks when Add is pressed (`controlDict` unsaved, the name taken since) and a refusal keeps the dialog and its form; `_load_case_dir` and `_close_case` reject it through `_close_function_object_dialog`.
- `ui/mixins/_processor_ops.py` — Mixin: Tools > Delete `processor*` Directories… — the confirmation dialog, the problem descriptions and the not-deleted report; the soundness checks are Qt-free (`services/processor_deletion.py`, `services/field_integrity.py`) and the deletion runs in `ui/processor_deletion.py`'s worker. Split out of `_tools_ops.py`.
- `ui/mixins/_tools_ops.py` — Mixin: the Tools-menu actions that run something in the terminal; see [How a Run dialog works](#how-a-run-dialog-works) and [postProcess and the solver](#postprocess-and-the-solver).
  - `blockMesh`, `snappyHexMesh`, `topoSet`, `setFields` and `checkMesh` run via `_run_tool_with_options`, one `RunToolDialog` per tool. Pre-flight warnings sit in the dialog: `_rerun_over_results_warning` for time-directory results, and a default-checked "Restore `0/` from `0.orig/` first" prefix checkbox for `setFields`, which rewrites `0/` in place so re-runs compound. `checkMesh` is read-only and gets no warning. Last-used option values are kept in `state.run_tool_options`.
  - `decomposePar` pre-ticks `-force` when `processor*` directories exist. The solver (`_on_run_solver_clicked`) opens `RunSolverDialog` with an editable `ExecutableChoice` pre-filled from `controlDict` through `services/solver_run.read_solver_info`, which reads the in-memory text so unsaved edits count; it also offers a parallel checkbox (from `numberOfSubdomains`) and a save-all-first checkbox when anything is dirty. The solver name is never remembered, only the options.
  - `Allrun` and `Allclean` run the case scripts, and the clean action runs `foamCleanTutorials`; Allrun offers "clean, then run" when `log.*` files exist, since `runApplication` skips already-logged steps.
  - ParaView, the log summary (a non-modal `LogSummaryDialog`, kept alive as `self._log_summary_dialog`) and Find OpenFOAM Examples (a non-modal `FindExamplesDialog`, kept alive as `self._find_examples_dialog`) also start here. The examples dialog's `compare_requested` feeds `_diff_ops._start_comparison_with`, and its `duplicate_requested` feeds `_case_ops._duplicate_case_from` with the home directory as the fallback destination.
- `ui/dialogs/find_examples_dialog.py` — `FindExamplesDialog`: non-modal keyword search over an installation's `tutorials/` + `etc/caseDicts/` (`services/example_search.py` in a background `QThread`, `_SearchThread(ui.worker_thread.CancellableWorkerThread)`), syntax-highlighted preview, Copy, "Compare with this case" (emits `compare_requested`), and "Duplicate this case…" (emits `duplicate_requested`); installation picker is the shared `widgets/installation_selector.InstallationSelector`.
- `ui/dialogs/foam_monitor_dialog.py` — `FoamMonitorDialog`: file picker + `foamMonitor` option controls (log scale, grid, refresh, idle, extra flags).
- `ui/dialogs/function_object_dialog.py` — `FunctionObjectDialog`: template tree with search, a form generated from the chosen template (name pickers, points, numbers, control choices), the file to be written as a live preview, blocking problems and an unknown-patch warning.
- `ui/dialogs/allrun_steps_dialog.py` — `AllrunStepsDialog`: non-modal list of the steps (state, step, log), the selected row's explanation beneath, Run This Step / Run From Here / Open Log; states re-read every 2 s while visible; `run_requested(index, onwards)`, `log_requested(path)`; with no Allrun, a Create Allrun from Logs… button (`create_requested`); with Allrun and Allrun-parallel, a Script picker (`script_changed`).
- `ui/dialogs/create_allrun_dialog.py` — `CreateAllrunDialog`: modal checklist of the proposed steps (tick, drag or Up/Down), the selected row's origin beneath, live Allrun/Allclean previews, the notes, "Also create Allclean"; `allrun_text()`/`allclean_text()`.
- `ui/dialogs/case_check_dialog.py` — `CaseCheckDialog`: non-modal list of Check Case's findings (severity, file:line, problem), the selected one's full sentence beneath, the skipped checks as a note; raises `recheck_requested` and `open_requested(path, line)` and holds no check logic.
- `ui/allrun_text.py` — words for `services/allrun`'s states, suspicions and notes (`state_label`, `state_tooltip`, `note_text`).
- `ui/allrun_create_text.py` — words for `services/allrun_create`'s row marks, skipped logs and notes (`mark_label`, `row_detail`, `skip_text`, `note_text`).
- `ui/case_check_text.py` — the sentences for `services/case_check`'s codes (`finding_message`, `skip_message`, `severity_label`, `finding_location`); every code has one, which `tests/ui/test_case_check_ui.py` asserts.
- `ui/log_advice_text.py` — titles and explanations for `services/log_advice`'s codes (`advice_title`, `advice_text`).
- `ui/dialogs/log_summary_dialog.py` — `LogSummaryDialog` (with a "What went wrong" advice pane whose links raise `open_requested(path, line)`): non-modal (like `find_examples_dialog`, unlike the other dialogs here) file picker + `Summary/Raw` Log tabs over `services/log_summary/`.
- `ui/mixins/_plot_ops.py` — Mixin: Tools > Plot Results… — checks matplotlib, shows `PlotResultsDialog` (kept alive as `self._plot_results_dialog`; `_load_case_dir` adds each newly opened case to it).
- `ui/dialogs/plot_results_dialog.py` — `PlotResultsDialog`: non-modal; cases, data sets and columns to tick, plot settings, Copy Image / Save Image / Export Script / Export Data; builds a `PlotSpec` and owns no plotting logic. A data set's right-click menu opens the files it was read from (`source_files()`: every restart segment, or the chosen sample time's file).
- `services/plot_animation.py` — Plot Results' animation. `frame_times` is the union of the sampled (profile) lines' output times in numeric order — two runs rarely share times, and the intersection often leaves nothing; `frame_spec` holds each sampled line at its latest time at or before the frame's (left out before its first), pins every line's colour to `C<n>` of its place with all present so a missing line does not shift the cycle, and applies `fixed_ranges` — every frame's data with matplotlib's 5 % margin for each Min/Max the user left empty — so the axes hold still. `draw(…, stamp=)` writes the frame's time above the axes' top-right corner. The window's `shown_spec()` is the plot as shown — on a frame, that frame — and every output is made from it (Save/Copy Image, `python_script(…, stamp)` and `gnuplot_script(…, stamp)` — `set label`, and `C<n>` colours translated to tab10 hex, which gnuplot does not know — and Export Data), while Save Settings keeps `spec()`; `data_set_time()` (the frame's, else the time a line chose in Line Settings, else the latest) is what Open File, Save as CSV and the tooltips use. There is no per-data-set time any more: a sampled line's time is `Series.time`, set in Line Settings. `AnimationWriter` collects RGBA frames into a temporary file or folder beside the target and renames it into place on `finish` (GIF through Pillow as palette images, MP4 through an `ffmpeg` pipe padded to even dimensions, PNGs into `<name>_frames/`, never over an existing folder), giving the result ordinary permissions rather than the temporary entry's private ones; `abort` removes everything.
- `services/plot_export.py` — a data set as a table with headings: `table_csv` (one heading row, no `#` lines — a comment line is a junk first row in a spreadsheet — gaps empty, numbers by `repr` so they read back exactly, integral values without `.0`), `table_tsv` for the clipboard (a spreadsheet does not parse CSV quoting on a paste), `source_note` for `<name>.source.txt` (files in stitching order, sample time, and `Table.naming` — whether the headings were the file's own, deduced from its name, a log's fields or numbered), `free_csv_path` (the offered name skips one whose CSV *or* note exists) `plotted_table`/`plotted_note` for Export Data… (lines of one data set share its x column; otherwise each line keeps its own x/y pair, headed `<legend label>: <column>`, the shorter padded — never interpolated), and `is_our_note` (the note's first line is `NOTE_MARKER`: an existing note FoDE wrote for the CSV being replaced goes with it; any other is asked about, since the save dialog only checked the CSV name).
- `services/plot_output.py` — where Plot Results may write: `refusal(path, protected)` returns a code for a path inside a case directory OpenFOAM owns (`system`, `constant`, `postProcessing`, time, `processor*`, …), an existing log/`All*`/hidden/`.foam` file at a case root, or a file being plotted — symlinks judged by both ends. A refusal, not a question: the dialog's "Overwrite?" is the box users click through, and a gnuplot export names its `.dat` after the script, so `force.gp` beside a forces file would have replaced `force.dat`. `write_atomically` writes through a sibling temp file and `os.replace`, keeping the replaced file's mode.
- `ui/dialogs/line_settings_dialog.py` — `LineSettingsDialog`: Line Settings… on a ticked column — legend label, x column, colour, line style, marker, width, and the **Transform** — `Series.shift`/`scale`/`x_shift`/`x_scale`, kept as the text typed and read by `plot_spec.parse_number` (an AST walk over numbers, `+ - * / ** ^`, brackets and `pi`; never `eval`), applied in `resolve()` after `finite_pairs` and before `swap_axes`, so every output made from `Resolved` gets it for free; the exported Python script carries the evaluated `(shift, scale)` pair per series, Export Data transforms in `PlottedLine.values()`/`x_values()` and names it through `transformed_name`, and Save as CSV/Copy as Table stay the untransformed data set. Every field's default writes the empty value, so a saved plot keeps following the automatic label and matplotlib's colour cycle rather than freezing them; a line set to "none" with no marker gets one, or it would draw nothing.
- `ui/dialogs/data_file_viewer.py` — `DataFileViewer`: non-modal, read-only view of one of those files, with Reload and Show in Folder. Not the main editor, which belongs to the open case and would parse the file as a dictionary; Plot Results holds several cases. `read_for_view()` shows a file over 16 MB as its first 200 lines (the column names) and its last 4 MB (the latest values), and reads gzip through.
- `ui/dialogs/processor_delete_dialog.py` — `ProcessorDeleteDialog`: the Delete `processor*` confirmation — a `QDialog` because it carries two options (keep the latest time, read compressed files to the end) and a `QMessageBox` has room for one.
- `ui/dialogs/run_tool_dialog.py` — `RunToolDialog`: generic Tools-menu "Run *" options dialog built from `services/tool_options.TOOL_SPECS` — curated flag widgets, free-text extra options, live command preview, optional pre-flight warning and shell-prefix checkbox; subclass hooks `_build_extra_sections/_resolved_spec/_run_prefix/_parallel_np`.
- `ui/dialogs/run_post_process_dialog.py` — `RunPostProcessDialog(RunToolDialog)`: editable function list (`controlDict`'s `#includeFunc` names, then template one-offs), a through-the-solver checkbox that follows the function until set by hand, parallel; logs to `log.<tool>`, never the solver's log.
- `ui/dialogs/run_solver_dialog.py` — `RunSolverDialog(RunToolDialog)` + `ExecutableChoice`: editable solver field, save-all-first and mpirun `-parallel` checkboxes, keep-or-overwrite choice for an existing `log.<solver>` (`invalid/colliding` suffix disables Run).
- `ui/worker_thread.py` — `CancellableWorkerThread(QThread)`: shared `progress/finished_err` signals, the `cancel()` flag (read as `cancelled`) and `stop_and_wait()` for a closing window, for `_SearchThread` (`find_examples_dialog`), `_GeneratorThread` (`generate_keywords_dialog`) and `_DeletionThread` (`ui/processor_deletion.py`); each subclass adds its own `finished_ok` signal and `run()`.

## Main-window behaviour

How the panels of the main window stay consistent with each other and with the text on disk: syncing the tree and the editor, tracking dirty state, undo and redo, and the 3-D viewer that reads the same trees.

### Tree-to-editor sync

Selecting a tree node highlights its source span in the text editor (amber background) and optionally scrolls the editor to that line. The mechanism works as follows.

**Parser side** — `FoamNode` carries two 1-based line fields: `source_line` (first line of the entry in the original source) and `source_end_line` (last line). The parser populates these in `_finalize_node` and in `_parse_dictionary_entry` using `_token_line(token_index)`, which bisects a list of line-start offsets (`_line_starts`) computed once when the parser is built. Counting newlines from the start of the file for every node made parsing quadratic in file size.

**UI side** — `CodeEditor` holds `_span_start_line` / `_span_end_line`. `set_span_highlight(start, end)` stores the range and triggers `highlight_current_line`, which renders the amber span first (behind) and the blue current-line highlight on top via `setExtraSelections`. `EditorPanel` exposes `jump_to_node(start, end, scroll=True)` (highlight + optional scroll) and `clear_node_highlight()`.

**Which lines** — `state.source_spans` maps `id(node)` to the node's first and last line *in the text the editor holds*, or is `None` while that text is not the tree's (`foam/source_spans.py`, Qt-free). `_load_tree` fills it from the nodes' own parse lines (`parsed_spans`): the tree has just been parsed from that text. Every path that serialises the tree into the editor goes through `_show_tree_in_editor` (tree edits, vertex drags, Reload from Tree) or calls `_locate_tree_entries` itself (boundary edits), which parses the written text once more and walks the two trees side by side (`written_spans`) — an edit moves the entries below it, and the lines on the nodes cannot be rewritten, the writer reading `source_line` to tell a parsed node from an added one. Entries are paired by name (by type only when nameless); one with no counterpart, such as an entry commented out in the tree, gets no span. `_on_user_text_changed` sets `None`, as does a written text past `MAX_TEXT_CHARS`, whose parse would cost too much after every edit. `on_tree_selection` skips jump and highlight on `None`; `_update_sync_checkbox` shows it in the checkbox label, style and tooltip.

**Editor → tree** — `_sync_tree_to_editor_line` reads the current editor cursor line and calls `source_spans.deepest_at(root, line, spans)` to find the innermost node whose span includes the line. The tree is scrolled to the result. If the matched node is filtered out by the proxy model, the code walks up to the nearest visible ancestor. This method is triggered by the **Find in Tree** button in the Editor toolbar and by the `Ctrl+Shift+T` shortcut.

### Boundary-to-editor navigation

Clicking a cell in the Boundary panel selects that patch in the text editor, and the panel can also copy its table to the clipboard. The click emits `patch_selected(path, patch_name)`, handled by `_on_patch_selected` in `_BoundaryOpsMixin`. Unlike tree navigation (which uses line spans), boundary navigation uses text search: the panel also shows patches of files that are not open, which have no spans.

`EditorPanel.jump_to_text(text)` calls `QTextDocument.find(text, 0, FindWholeWords)` from the top of the document. When a match is found it calls `set_span_highlight(line, line)` and `goto_line(line)` on the matched block number. Patch names in `boundaryField` are unique per file, so the first hit is always the correct one.

If the clicked cell's file differs from `state.current_file`, `_on_patch_selected` calls `load_selected_file(path)` first (which sets `state.current_file`), then `file_list_panel.select_file(path)` to sync the file-list highlight. The re-entrant `load_selected_file` triggered by the resulting `file_selected` signal is a no-op because `state.current_file` is already set.

The **Auto-scroll editor** checkbox in the Boundary panel toolbar gates the `patch_selected` emission in `_on_cell_clicked`; when unchecked, single-click has no editor effect.

**Copy as Markdown / CSV.** `BoundaryViewPanel._table_data()` extracts `(col_headers, row_headers, rows)` from the current `QTableWidget` state, so all three copy actions respect the current transposed orientation. There are three formats:

- **Markdown** (`_copy_as_markdown()`): a GitHub-Flavored Markdown pipe table; `\n` in cell text becomes `<br>`.
- **CSV, one record per row** (`_copy_as_csv()`): `_csv_text(flatten=True)` writes RFC 4180 CSV and joins a multi-line cell's lines with `_CSV_LINE_JOIN` (`"; "`), so one table row is always one record. It is the default because the binding constraint is the receiving application's *paste* path, not RFC 4180 validity: applications split pasted text into rows on line breaks before parsing quotes at all (Excel does no quote parsing on paste), so a newline inside a field becomes a phantom row however it is written.
- **CSV, multi-line** (`_copy_as_csv_multiline()`): `_csv_text(flatten=False)` keeps the newline inside the quoted field. It stays because importers that do parse quoted fields, such as LibreOffice Calc's paste dialog, render it as a real in-cell line break; no single payload serves both.

Both CSV paths end records with `_CSV_LINE_TERMINATOR` (`"\n"`) rather than `csv.writer`'s CRLF default: the clipboard carries text, not a file, so the platform owns the record separator, and a virtual machine's clipboard bridge translating LF on the way to Windows turns a CRLF we wrote into `\r\r\n`, a blank row between every row in Excel.

### Dirty-state tracking

`MainWindow` maintains two parallel dirty-state variables:

- `state.text_dirty: bool` — whether the currently open file's in-memory editor content differs from what is on disk. Set by `_mark_dirty()` and cleared by `save_file()`, Apply Text to Tree, and Reload from Disk.
- `state.file_dirty: dict[str, bool]` — per-file dirty state for every file that has been loaded in the current session. Persists across file switches so unsaved edits are not lost when the user selects a different file.

`_mark_dirty()` (`ui/mixins/_model_ops.py`) sets both values to `True`, adds the `*` suffix to the window title, and calls `file_list_panel.mark_dirty()` to show the indicator in the file list. It is called from `_after_model_edit()` (after any tree edit that regenerates text via `write_root()`) and from `_on_user_text_changed()` (on any human keystroke in the editor).

`_after_model_edit()` itself is reached two ways: explicitly, by the Detail-panel "Apply" handlers and the tree CRUD operations (`_tree_crud_ops.py`) right after they call `FoamTreeModel.setData()` / `insert_node()` / `remove_node()`; and via `_load_tree()`, which connects `FoamTreeModel.dataChanged` to `_on_tree_data_changed()` (`ui/mixins/_model_ops.py`), filtered to emissions carrying `Qt.EditRole`. The signal connection is what catches edits made directly in the Tree panel's inline cell editor — Qt's item delegate calls `setData()` straight from the view, with no explicit `_after_model_edit()` call anywhere in that path. Without the `dataChanged` hook, inline tree edits change the node but never regenerate the editor text or mark the file dirty. The `Qt.EditRole` filter excludes the diff-highlight refresh (`set_diff()` / `clear_diff()`), which emits `dataChanged` with `BackgroundRole` only.

`_save_current_buffer()` (`ui/mixins/_model_ops.py`) flushes `editor_panel.get_text()` to `state.file_buffers[state.current_file]` and writes `state.text_dirty` back into `state.file_dirty[state.current_file]` before a file switch. This preserves unsaved edits in memory across switches.

`_mark_path_dirty(path)` marks a specific path dirty regardless of which file is currently open. Used by operations that modify non-current files (e.g. renaming a boundary patch across multiple field files).

**Compressed files.** `foam/utils.read_foam_file` decompresses a gzip file transparently, recognised by its magic bytes rather than its name (so a mislabelled file still reads right), applying the same newline translation `read_text` gives a plain file; a damaged archive raises `OSError`, which every caller already handles. `write_foam_file` is the matching writer: gzip when the name ends in `.gz` — OpenFOAM's own rule — or when `compress=` says so, plain `write_text` otherwise, so nothing changes for plain files. Every path that writes a buffer goes through it: `save_file`, `save_all_files`, Save as New Case, and in `_file_mgmt_ops.py` New File, Duplicate (by the destination's name) and Create Backup, which passes `compress=` from the *source* so `U.gz.bak_…` renamed back is a real `U.gz`. Before this, `0/U.gz` (`writeCompression on`) opened as latin-1-decoded compressed bytes, and one habitual Ctrl+S — `save_file` writes whether or not the text was edited — re-encoded them as UTF-8, destroying the file. `is_large_non_foam_file` sniffs a compressed file's decompressed head, and `services/include_scan.included_files` now lists a `.gz` include target it used to skip as unreadable. Verified end to end: cavity's `0/U` and `0/p` written as `.gz` by `write_foam_file`, with an edit, run by v2606 `icoFoam` to `End` with the edit in the results.

**What a save must not change.** `write_foam_file` writes a file back the way it is on disk: `disk_text_format` reads the target (or `like=`, for a backup or duplicate made from another file) and returns its encoding — UTF-8, or `latin-1`, `read_foam_file`'s fallback, which maps each byte to one character so encoding with it again restores the bytes — and whether every line ends in CRLF. Text the old encoding cannot hold is written as UTF-8. The write itself (`_replace_bytes`) first puts the new bytes, whole, in a temporary file beside the target, then rewrites the target **in place** and removes the copy: in place because a solver running with `fileModificationChecking inotify` watches the inode and would never see a file renamed over it, the copy so that a full disk fails before the target is touched and a failed rewrite can be completed by renaming the copy in. **Binary files are not text.** `is_binary_foam_file` is true for a file whose `FoamFile` header says `format binary` *and* whose data are not clean text (the header alone is not enough: a `uniform` field under `writeFormat binary` is all text). Read as text, raw bytes are translated three times over — newline translation, the latin-1 fallback, the editor widget's own substitutions — so `_case_file_paths` collects such files in `state.binary_files` and `_is_read_only` answers True for them, which gates every write path; `_read_only_refused` words the refusal. `tests/foam/test_utils_file_format.py` covers all of it.

**Files changed outside FoDE.** `_case_dir_watcher` sees directory entries come and go, never a file rewritten in place, so a buffer can go stale. FoDE does not watch files; it guards the write instead. `state.disk_stamps` holds a `services/disk_stamp.DiskStamp` — `(st_mtime_ns, st_size)` plus a SHA-1 of the text — recorded by `_record_disk_stamp` whenever a buffer is read from disk (`load_selected_file`, and `_cache_parsed_root`, which boundary edits and the diff read unopened files through before writing a buffer from the parse) or written (`save_file`, `save_all_files`); dropped by `_purge_file_caches` and on a case switch or close. Before writing, `_changed_outside` asks `changed_since`: the stat pair first, the text only when it differs, so a `touch` or an identical rewrite is no change, and a vanished file is `DELETED`. `save_file` then confirms (`_confirm_overwrite`); `save_all_files` asks once for all of them (`_ask_overwrite_many`: save them anyway / save the others only / cancel). A buffer FoDE never read from disk has no stamp and is saved unasked. **Reload File from Disk** (`reload_file_from_disk`, Case menu `F5` and the file-list row menu) confirms over unsaved edits, takes an undo checkpoint, then purges the caches and re-opens the file through `load_selected_file` — the same path as a first open, so editor, tree and 3-D view refresh together — plus `_refresh_include_dependents` and a file-list reload so files that `#include` it redraw. FoDE's own direct writes (`stopAt` for Stop Background Run, `#includeFunc` for Add Function Object) already go through `_reload_clean_file_from_disk`, which refreshes a clean buffer and so its stamp; over a *dirty* buffer they are now caught by the guard instead of being silently overwritten by the next save. Automatic reload — a `QFileSystemWatcher.fileChanged` per buffer plus a check on window activation — stays deferred: several times the code (re-adding a path an atomic write-and-rename drops, undo interaction) for a reload that resets tree expansion and can raise a dialog just as the user switches back.

**Modules in this area.**

- `services/disk_stamp.py` — Qt-free: `take_stamp()`/`changed_since()` behind the save guard; see above.
- `ui/app_state.py` — `AppState` dataclass: every shared mutable field (diff is a nested `DiffState`, undo a nested `UndoState` holding the global `UndoSnapshot` undo and redo stacks); `MainWindow` sets `self.state` = `AppState()`.

### Tree copy/paste shortcuts

`_setup_tree_copy_paste()` (`ui/mixins/_tree_crud_ops.py`) attaches Ctrl+C and Ctrl+V `QShortcut` instances directly to the `tree` widget using `Qt.WidgetShortcut` scope:

```python
copy_sc = QShortcut(QKeySequence.Copy, self.tree)
copy_sc.setContext(Qt.WidgetShortcut)

paste_sc = QShortcut(QKeySequence.Paste, self.tree)
paste_sc.setContext(Qt.WidgetShortcut)
```

`Qt.WidgetShortcut` fires only when `self.tree` has keyboard focus, so Ctrl+C in the text editor is unaffected. It also does not fire while a tree cell is in inline-edit mode: Qt routes Ctrl+C to the cell editor's own selection-copy mechanism in that state.

The same two actions appear in the context menu (**Copy Value** / **Paste Value**). Paste is disabled in the menu and silently rejected when the selected node type does not support value editing.

### Block selection and CRUD

`blocks ( … )` in a `blockMeshDict` reaches the tree as a `block_list` of anonymous `block_entry` rows. Two things follow from those rows being *positional*, and both are load-bearing:

- The row's `block N` key is synthesised from `index.row()` (`model/tree_model.py`'s `_display_key`), not stored. Insert or delete a row and every key after it renumbers itself.
- That same number is what `BlockMeshRenderer._render_blocks` draws at each block's centroid, because both come from the parsed order of `data.hex_blocks`. **A tree row index is a viewer block index**, with no lookup in between.

#### Block numbering with an `#include`

The one thing that breaks "row index *is* block index" is a `block_list` that also holds a `directive_entry` — `boundary`-style, an `#include` pulling in blocks defined in another file:

```
blocks
(
    #include "blockMeshDict.caseBlocks"
    hex ( 48  52  53  49  64  68  69  65) ($yc $zc $x4) simpleGrading (1 1 1)
    …
);
```

The directive takes a row without being a block, while `block_mesh_extractor` counts `hex` entries only — so the raw row would label the first real block `block 1` where the viewer draws a `0`. `foam/utils.py`'s `block_number(parent, row, skipped=None)` is the single correction, used by all three consumers: the model's key column and tooltip (via `_block_number`, which memoises `non_block_rows` per list and clears the cache in `insert_node`/`remove_node`, keeping the common directive-free case O(1) rather than reintroducing the O(N²) sweep the key column has to avoid), `_delete_label`, and `_highlight_selected_block`.

Both sides are then numbering the blocks written *in this file* only. What the `#include` pulls in is invisible to FoDE — in `compressible/rhoPimpleFoam/laminar/helmholtzResonance`, the only tutorial written this way, `blockMeshDict.caseBlocks` is a symlink `Allrun` creates at run time, pointing at either `blockMeshDict.resolvedBlocks` (23 blocks) or `blockMeshDict.modelledBlocks` (0), and it does not exist in a pristine case. So these indices can differ from blockMesh's own once it resolves the include; what they cannot do is differ from each other, which is the invariant the tree/viewer pairing rests on.

**CRUD.** Add Entry After, Duplicate and Delete are enabled on `block_entry` rows even though their parent is not a `dictionary` (`ui/mixins/_tree_crud_ops.py`'s `parent_is_block_list`). Two details are specific to blocks:

- `_new_sibling_for` supplies a real `hex ( … ) ( … ) simpleGrading ( … )` rather than the `newKey / newValue` placeholder used everywhere else — a placeholder would not reparse as a block, so the row would disappear on the next Apply Text to Tree.
- `_delete_label` names the node by position for the confirmation dialog, since `node.name` is `""`.

**Comment Out stays disabled.** A `// hex …` line inside the parentheses is valid OpenFOAM but reparses as *trivia*, so the row would vanish rather than become a commented-out row the user can restore.

**Highlight.** `on_tree_selection` (`ui/mixins/_tree_sync_ops.py`) forwards the selected row to `BlockMeshPanel.set_selected_block`, which stores it and re-renders; `RenderSettings.selected_block` carries it to `BlockMeshRenderer._render_selected_block`. The highlight is its own actor (a thick wireframe plus a translucent surface in `viewport_selected_block`) rather than a scalar on the shared block grid, because the blocks are drawn as a single `UnstructuredGrid` and the highlight has to show even when both **Block edges** and **Solid blocks** are off. Selecting any other row clears it, and loading another mesh drops it — the index would otherwise point into a different file's blocks. The renderer bounds-checks regardless, since the panel can be holding a different file's mesh than the tree is showing.

**Modules in this area.**

- `ui/mixins/_tree_crud_ops.py` — Mixin: tree entry CRUD (copy, paste, add, duplicate, comment out, delete, restore) and `_apply_comparison_value`.

### Tree undo/redo

`ui/mixins/_undo_ops.py` implements snapshot-based undo/redo for tree edits. Every tree mutation already ends in a full `write_root()` re-serialization, so the pre-mutation state is checkpointed as serialized *text*: one `UndoSnapshot` (`ui/app_state.py`) holding `{path: text}` and the dirty flags of every file the operation touches. Undo re-parses the snapshot and reloads the tree through `_load_tree()`; tree expansion and selection are not preserved. The history is a **single global timeline** (`UndoState.undo_stack` / `redo_stack`), not per file: Ctrl+Z reverses the most recent tree operation whichever file is on screen (`_restore_undo_snapshot` switches to an affected file when the current one is not in the snapshot), and any new edit clears the redo branch. A boundary operation spanning several field files stores them all in one snapshot, so one undo restores every file it touched. The stack is capped by count (`_UNDO_DEPTH` = 50) and by total bytes (`_UNDO_MAX_BYTES`), and cleared on a case change.

Checkpoints reach the stack two ways, mirroring how `_after_model_edit()` is reached:

- **`FoamTreeModel.about_to_change`** — emitted at the top of `setData()` *before* the edit is validated, so it only *stashes* a `pending` snapshot rather than committing it. `_on_tree_data_changed` (which fires only on a successful `setData`) then calls `_commit_pending_undo`, which pushes the pending snapshot and clears redo — or discards it when the resulting state is identical (a value-unchanged edit). A rejected edit never emits `dataChanged`, so its stashed snapshot is silently dropped and the stacks are untouched. This covers the inline delegate, Paste Value, and the Detail-panel Apply handlers.
- **Explicit `_checkpoint_for_undo(paths)` calls** — first line of every operation that mutates nodes directly (CRUD in `_tree_crud_ops.py`, `apply_text_to_tree` / `_on_blockmesh_vertices_changed` in `_tree_sync_ops.py`, all boundary operations in `_boundary_ops.py`). These commit immediately because the caller guarantees a real mutation follows; `UndoState.op_active` (reset on the next event-loop tick) then suppresses the redundant `about_to_change` stash from any `setData` the operation performs internally.

For the current file the snapshot text is always the editor text: in sync it is byte-faithful to the loaded file (so a fully-undone file compares clean against disk), and when the user has typed unapplied free-text it is what is on screen — either way the state undo must be able to restore. A restored file whose snapshot claims "clean" is verified against disk before the dirty flag is cleared (the file may have been saved between the mutation and the undo).

Like copy/paste, the Ctrl+Z / Ctrl+Shift+Z shortcuts are `Qt.WidgetShortcut`-scoped to the tree, so the bottom text editor keeps its native undo, and both actions appear in the tree context menu (**Undo Tree Edit** / **Redo Tree Edit**).

**Modules in this area.**

- `ui/mixins/_undo_ops.py` — Mixin: snapshot-based tree undo and redo (Ctrl+Z / Ctrl+Shift+Z scoped to the tree; one global timeline of serialized-text snapshots).

### 3-D viewer overlays

The BlockMesh 3-D panel draws a `blockMeshDict` and overlays the geometry of the other *viewer dictionaries*: `topoSetDict`, `snappyHexMeshDict`, `setFieldsDict`, and any file that defines sampling (probes, sample lines, planes), whether in `controlDict`'s `functions {}` or in a standalone dictionary. The pipeline has four steps.

1. **Dispatch.** `ui/viewer_dicts.py`'s `viewer_dict_kind(path, root)` says which overlay a file feeds, by name, then by the `FoamFile` `object` entry, then (for sampling) by content; see [Several copies of one dictionary](#several-copies-of-one-dictionary). `_model_ops._prime_viewer` pushes every listed `system/` and `constant/` file that feeds an overlay on case load and on every file-list reload, without opening it.
2. **Extraction.** `foam/block_mesh_extractor.py`, `topo_set_extractor.py`, `set_fields_extractor.py`, `snappy_hex_mesh_extractor.py` and `sampling_extractor.py` turn a `FoamNode` tree into plain dataclasses; each shape class derives from `foam/shapes.SourceShape`. The geometry resolvers (box, sphere, cylinder, cone, planes) are shared through `foam/tree_utils.py`, and `$var`/`#eval{}` values through `foam/var_resolver.py`. For `blockMeshDict`, `_update_block_mesh_viewer` first runs `foam/include_expand.expand_includes` so variables defined in an included file resolve; see [Include expansion for the 3-D viewer](#include-expansion-for-the-3-d-viewer).
3. **Rendering.** `ui/panels/block_mesh_panel.py` is the Qt layer and delegates all VTK actor setup to `block_mesh_renderer.BlockMeshRenderer` through a `RenderSettings` dataclass. Shape geometry is built by the Qt-free `shape_mesh.make_shape_mesh`, always from the full unclipped shape; the renderer then clips display-only to the block mesh's bounding box expanded 10% per axis (`_clip_capped` seals each cut, since a shape mesh is a hollow surface, and `clip_box` handles a shape with no volume, such as a plane disc) and marks labels "(clipped)" or "(outside block mesh)" in ASCII only (see [Text drawn by VTK, not Qt](#text-drawn-by-vtk-not-qt)).
4. **Menus.** Each source has a toggleable menu (`topoSet ▾`, `snappyHexMesh ▾`, `setFields ▾`, `sample ▾`, `extrude ▾`, `STL ▾`), all built from `_ShapeOverlayMenu`, with per-shape checkboxes, Show all / Hide all, and a "Non-geometric sources (N)" submenu for entries that cannot be drawn. The `STL ▾` menu lists STL/OBJ reference overlays (`block_mesh_renderer.LoadedSurface`) and offers **Export Shapes as STL…**, which opens `ExportStlDialog`; sampling shapes are excluded from export.

**Save Image.** `ui/panels/_view_image_export.py` writes the rendered scene through `plotter.screenshot(path)`, never `QWidget.grab()`, which returns black for the plotter's native child window. `writable_image_path` corrects an extension pyvista would reject (its own `SUPPORTED_FORMATS` check is case-sensitive, so `.JPG` is lowered while `.txt` gains `.png`); either correction changes the name the file dialog checked for a clash, hence the extra overwrite prompt. The dialog offers one combined filter, derived from `_IMAGE_SUFFIXES`, not one per format: on GNOME Qt delegates to the native GTK chooser, which treats a name filter as a view filter and never rewrites the name, so per-format entries would let a user pick JPEG, keep a `.png` name and get a PNG. The accepted formats are spelled out in the filter's name, ahead of the `(`, because Qt's gtk3 helper labels a native filter with the text before the `(` and drops the pattern. `save_image_action` is public because the View menu adds the same `QAction`, and it is `None` when pyvista is missing.

**When the viewer cannot start.** `BlockMeshPanel.init_plotter` can be re-entered while `QtInteractor(self)` is still being built. pyvistaqt 0.13 builds the interactor on `QOpenGLWidget`, and the first such widget added to a window already on screen makes Qt recreate the window's native surface (raster → OpenGL; the window id changes). The window is hidden and shown again, so `showEvent` runs inside the constructor, finds `_plotter` still `None`, and calls `init_plotter` again. The nested `QtInteractor` failed with `SystemError: … QOpenGLWidget.__init__ … returned NULL without setting an exception`. It only showed when the 3-D view was first shown *synchronously* on a visible window: session restore selecting a saved BlockMesh tab before the event loop starts, which escaped through `QTabWidget.setCurrentIndex`, so FoDE never opened. The startup `QTimer.singleShot(0, init_plotter)` builds it while the tab is hidden, so no `showEvent` arrives. Reproduced on Linux (xcb) and Windows; pyvistaqt 0.11 is a plain `QWidget` and never triggers the recreation. `_plotter_starting` makes the nested call return. Any other exception from `QtInteractor` is caught and its reason put in the panel (`_plotter_failed` stops retries), because the viewer is optional and must not cost the app.

#### Modules behind the viewer

- `foam/block_mesh_extractor.py` — Extracts `vertices/blocks/boundary` from `blockMeshDict` `FoamNode` tree; `_HEX_FACE_VERTICES` + `_expand_compact_faces` convert compact (`blockIdx`, `faceIdx`) boundary entries to 4-vertex lists; `_compute_default_faces` collects exterior block faces unclaimed by any patch (`blockMesh`'s implicit `defaultFaces` — what quasi-2-D cases leave unlisted) into `BlockMeshData.default_faces`; `parse_vertices()` is public; delegates variable resolution to `var_resolver`.
- `foam/var_resolver.py` — Shared variable resolution: `build_var_map(root, skip_keys)` iteratively resolves `$vars` (including negated-macro word nodes like `-$xMax`) and `#eval{}` chains of arbitrary depth; `substitute_vars()` and `eval_foam_expr()` are public helpers used by both extractors. The number entries of top-level dictionaries are also seeded under their scoped names — `$!dict/key` (Foundation), `$/dict/key` (OpenCFD), `$dict/key` — literal numbers only, since a `$x` inside a dictionary is looked up from that dictionary outwards and a flat map would guess; of the tutorial blockMeshDicts that use them (6 in v2606, 11 in Foundation 14), 5 and 10 now draw — aerofoilNACA0012, rotorDisk, the multiphaseEuler wall-boiling family among them — where each drew nothing or a broken block before (measured 2026-12-05).
  - `eval_foam_expr()` whitelists the `#eval` *grammar* with an AST walk (`_EVAL_NODES`) over a fixed name table (`_EVAL_NAMES`: `round/floor/ceil/sqrt/min/max/mag/pow/abs`, the trig family, `exp/log/log10`, `degToRad/radToDeg`, pi) rather than a character-class regex — which is what lets `round($x/$y)` through while refusing attribute access and subscripts structurally.
- `foam/shapes.py` — `SourceShape`: the `label/kind/geometry` base dataclass shared by every extractor shape class (`TopoShape`, `SnappyShape`, `SetFieldsShape`, `SamplingShape`) — display name + `geometry/source` keyword + parsed geometry dict; each subclass adds only its own extra fields (action, `category/level/mode`, `source_file`). This is what the `BlockMesh` `panel/renderer` and Export-STL code consume.
- `foam/extrude_model.py` — `resolve(root, fork, version)` -> `ExtrudeModel | None`: the model an `extrudeMeshDict` selects and the dictionaries a release reads its settings (`settings`) and `nLayers`/`expansionRatio` (`model_dict`) from, plus the `Problem` codes Check Case words; `models(fork, version)` is each release's model list, `unreadable(root)` whether an include or splice could supply entries unseen. See "Check Case".
- `foam/extrude_preview.py` — the `extrude ▾` overlay's Qt-free half. `plan_extrusion(root, case_dir, fork=, version=, etc_dirs=, read_text=)` resolves the model (as the installation reads it, else the first release layout that reads the file cleanly) and its numbers (`Params`), and the faces to extrude: the `sourcePatches` of the blockMeshDict of this case or of the case `sourceCase` names (`<case>`/`$FOAM_CASE`/relative; another variable is not guessed), each face turned to face out of its block, as a mesh's boundary faces do; for `constructFrom surface` only the file (`.gz` sibling accepted), which the panel reads with pyvista and hands back through `surface_patch`. `build_shape` moves the faces by each model's own `operator()` (identical in both forks for the drawn ones — `linearNormal`/`plane`, `linearDirection`, `linearRadial`, and the sectors, which run `-angle/2…+angle/2` with a single layer), and returns the swept outline (source faces, far faces, side quads along the open edges, one ring per 5° of a sector) plus glyphs: the sector axis sized by the patch and an arc through its centroid, or the linear arrow, dropped when the normals disagree (a ring). Not swept, with a `reason` code: a source case with a `snappyHexMeshDict`, a script running `transformPoints`/`rotateMesh`/`mirrorMesh` before `extrudeMesh` (the aerofoil tutorials flatten their mesh that way), an unfound source, the `Function1`-radius models, `sigmaRadial`, `polyline`, `offsetSurface` and `path`. Checked against real `extrudeMesh` runs (v2606 climbingRod, waterChannel, cylinderMesh from `.vtk`; Foundation 14 wallBoiling, wave): the swept outline's bounds are the built mesh's. Drawn from the blocks as written: curved edges straight, and Foundation 12+'s `units [mm];` not applied (the block mesh drawing ignores it too).
- `foam/related_mesh.py` — `read_related_mesh(case_dir, label, kind, etc_dirs)` -> `RelatedMesh | None`: another case's `system/blockMeshDict` (includes resolved, 1 MB cap) as blocks plus the faces of its `overset` patches, for the viewer's cases ▾ overlay. Mirrors `SourceShape`'s `label`/`kind`/`source_file` without subclassing it, as `LoadedSurface` does; `source_file` stays empty so the overlay menu never prints a path. Any failure is None. See "Case groups".
- `foam/topo_set_extractor.py` — Extracts renderable geometry (box incl. `min/max` and multi-box `boxes` forms, rotated box, sphere incl. origin alias + `innerRadius`, cylinder, cone, point sets: `nearestTo*/insidePoints/nearPoint`, `planeToFaceZone` plane) from `topoSetDict` `action_entry` nodes; resolves `$var` and `#eval` inside `raw_list` / macro geometry values via `var_resolver`; returns `TopoSetData(shapes=[TopoShape(...)])`, `TopoShape` subclassing `shapes.SourceShape`.
  - The per-source geometry dispatch is exposed as `resolve_source_geometry()` / `is_non_geometric_source()`, shared with `set_fields_extractor.py`.
- `foam/set_fields_extractor.py` — Extracts renderable region geometry from `setFieldsDict`'s regions ( … ) list (`region_block` → `region_entry` nodes; the entry NAME is the source type — `boxToCell`, `sphereToCell`, … — there is no `source` child); reuses `topo_set_extractor.resolve_source_geometry()`; labels each shape with a `fieldValues` summary (e.g. "`alpha.water=1`"); returns `SetFieldsData(shapes=[SetFieldsShape(...)])`, `SetFieldsShape` subclassing `shapes.SourceShape` with no extra fields.
- `foam/sampling_extractor.py` — Extracts renderable sampling geometry — probes `probeLocations` (point markers), sets-type sample lines (`start/end`), surfaces-type `plane/cuttingPlane` discs — from `controlDict`'s functions {} block or a standalone sampling dict (`system/sample`, probes, surfaces, `singleGraph` incl. the `.org` root-level `start/end` style); both nested member-list syntaxes are structural parser nodes: the dictionary form sets {`}/surfaces` {} and the classic parenthesised list form sets ( name {…} ) as a `named_dict_list`; reuses `tree_utils.resolve_plane_geometry`; returns `SamplingData(shapes=[SamplingShape(...)])`, `SamplingShape` subclassing `shapes.SourceShape` (extra field: `source_file`).
- `foam/snappy_hex_mesh_extractor.py` — Extracts geometry {} primitives (box, sphere incl. ellipsoid via vector radius, cylinder, cone, `triSurfaceMesh/distributedTriSurfaceMesh/closedTriSurfaceMesh` (the last subclasses `triSurfaceMesh` in both forks and reads the same entries) resolved against `constant/triSurface/` incl. transparent `.gz` sibling resolution, and box-based collection members) from `snappyHexMeshDict` -- each type accepted under BOTH forks' spellings (`searchableBox/box`, `searchableSphere/sphere`, `searchableCylinder/cylinder`, `searchableCone/cone`, `searchableSurfaceCollection/collection`) via `_GEOMETRY_TYPE_ALIASES`, while the shape's kind keeps whichever the dict used; cross-references `castellatedMeshControls.refinementSurfaces/refinementRegions` (incl. regex-pattern surface names) to classify each shape `surface/region/geometry`; extracts keep-points at the `castellatedMeshControls` level only -- `insidePoints` (list) then `insidePoint` then `locationInMesh`, mirroring Foundation's own precedence, plus OpenCFD's `locationsInMesh` pair list; the level is what keeps them apart from the per-surface `cellZone` selector OpenCFD also spells `insidePoint(s)`; returns `SnappyHexMeshData(shapes=[SnappyShape(...)])`, `SnappyShape` subclassing `shapes.SourceShape` (extra fields: `category/level/mode`).
- `foam/tree_utils.py` — Generic `FoamNode` helpers shared by the `topo_set` / `snappy_hex_mesh` / `set_fields` extractors: `find_child`, `find_child_any`, `child_vector/child_scalar` (first present key wins, never retried past an unresolvable one), `resolve_scalar`, `resolve_vector`, `resolve_point_list`, `expand_evals`, and the shared `box/sphere/cylinder/cone` geometry resolvers (`resolve_box_geometry` covers the `min/max`, `box (min) (max)` pair, and multi-box `boxes` forms behind opt-in flags).
- `ui/viewer_dicts.py` — `viewer_dict_kind(path, root)`: which 3-D overlay a file feeds, or None. Name first, then the `FoamFile` `object` header, so a non-default `topoSetDict-slices` / `topoSetDict.1` still reaches the viewer; NOT a filename-prefix match, because `blockMeshDict.resolvedBlocks` and friends are `#include` fragments that must not be routed. Shared by `_model_ops` (dispatch) and `_panel_ops` (side-by-side button).
- `ui/dialogs/export_stl_dialog.py` — `ExportStlDialog`: modal checklist of the loaded `topoSetDict`, `snappyHexMeshDict` and `setFieldsDict` shapes; writes each checked one to its own `.stl` via `shape_mesh.make_shape_mesh`.
- `ui/panels/_shape_overlay_menu.py` — The checkable per-shape overlay menu (`_ShapeOverlayMenu`, `_StaysOpenMenu` and the helpers they share), split out of `block_mesh_panel.py`; refers to no panel, only to the shapes it is handed.
- `ui/panels/_view_image_export.py` — The Save Image dialog and the screenshot write, split out of `block_mesh_panel.py`; needs only a parent, the plotter and a starting path, so it is a function rather than a controller (unlike the STL-overlay code, which is stateful panel machinery and stays put).
- `ui/panels/block_mesh_panel.py` — 3-D viewer for `blockMeshDict` (`pyVista/VTK`, lazy init); also overlays `topoSetDict` (`topoSet` ▾ menu), `snappyHexMeshDict` (`snappyHexMesh` ▾ menu), `setFieldsDict` regions (`setFields` ▾ menu), and sampling definitions (sample ▾ menu; union of `controlDict` functions {} plus standalone `system/sample-style` dicts, kept per source basename in `_sampling_by_file`) geometry, and extrudeMesh previews (extrude ▾ menu; `_extrude_by_file`, plus `_extrude_inputs` so `refresh_extrude` can redraw them when the source blockMeshDict changes, and `_extrude_surfaces`, surfaces read once per modification), each with per-shape visibility toggles, Show `all/Hide` all actions, and a "Non-geometric sources (N)" submenu for entries with no drawable geometry; delegates actor setup to `block_mesh_renderer.BlockMeshRenderer`; STL ▾ menu holds the same per-file rows for loaded `STL/OBJ` surfaces (`block_mesh_renderer.LoadedSurface`, one palette colour each, with an Unload submenu) plus "Export Shapes as STL…", which opens `dialogs/export_stl_dialog.ExportStlDialog`; the Save Image… button writes the rendered scene itself via `plotter.screenshot()` (`QWidget.grab()` returns black for this native child window), on a `QAction` `MainWindow` also adds to the View menu.
- `ui/panels/block_mesh_renderer.py` — `BlockMeshRenderer`: VTK render pipeline for `blockMeshDict/topoSetDict/snappyHexMeshDict/setFieldsDict` geometry via `RenderSettings` dataclass; colour tables (`_PATCH_COLORS`, `_ACTION_COLORS`, `_SNAPPY_CATEGORY_COLORS`, `_SET_FIELDS_REGION_COLOR`, `_SURFACE_COLORS`) and `_opacity()` (theme-scaled alpha) stay here — they depend on `ui.theme`; per-shape render methods call `shape_mesh.make_shape_mesh()/_clip_to_bounds()/_mark_label()` for the Qt-free `geometry/clipping/labelling` half; `_render_boundary_faces` also draws `BlockMeshData.default_faces` in fainter "empty" grey; only imported after the pyvista guard passes.
- `ui/panels/shape_mesh.py` — Qt-free geometry construction split out of `block_mesh_renderer.py` (no Qt import, no self): `make_shape_mesh()` dispatches on geometry dict keys (box, boxes, centre+radius incl. list-radius ellipsoid and hollow `innerRadius`, p1+p2+radius, origin+i+j+k, `stl_path`, `planePoint+planeNormal` disc sized via `plane_size`; points returns None — drawn as markers instead) shared by all overlay sources and by `dialogs/export_stl_dialog.py`; overlay shapes are clipped (display-only) to the block-mesh AABB expanded `10%/axis` via `_clip_to_bounds` — labels gain "(clipped)" / "(outside block mesh)" marks via `_mark_label` (ASCII: VTK's label font draws no glyph at all for a pictograph), an enclosing shape falls back to its AABB overlap box; `read_surface_mesh()` transparently decompresses a gzipped `.stl/.obj`; imports pyvista unconditionally, same as `block_mesh_renderer.py` — only pyvistaqt is guarded.

### Layout and panels

How the main window's panels fit together: the two terminal modes and what each does to the BlockMesh tab, the View menu action, the orientation axes, and the side-by-side and preview modes.

**Terminal modes.** `TerminalPanel` defaults to `XtermTerminalWidget` (a PTY with xterm.js v6 in a `QWebEngineView`: full VT100/xterm emulation, interactive programs) when QtWebEngine is available, and otherwise to `SimpleTerminalWidget` (a `QProcess` running a persistent shell, `bash` on Linux/macOS and `cmd.exe` on Windows, with ANSI escape codes stripped). While xterm is active the BlockMesh tab is hidden and **View > BlockMesh 3-D Panel** is disabled, for the GPU reason above; switching to Simple mode shows it and re-enables the item. The check that asks before closing a terminal with a running job reads the shell's children from `/proc`, so it works on Linux and elsewhere stays silent.

**View menu action** — `_blockmesh_action` (`QAction`, checkable) in `_build_menu_bar` provides a second way to show/hide the BlockMesh tab independently of the terminal mode. When xterm is active the action is disabled and its text changes to `"BlockMesh 3-D Panel  (unavailable: xterm active)"` so the reason is visible without hovering. `_on_terminal_mode_changed` keeps the action's enabled state and label in sync with the terminal mode. `_on_toggle_blockmesh_panel` handles the actual tab add/remove when the user clicks the action.

**Axes widget** — `add_axes()` creates a `vtkOrientationMarkerWidget` that persists across `plotter.clear()` calls (it is a widget, not an actor). It is therefore called once in `init_plotter()`. `_render()` calls `show_axes()` / `hide_axes()` to toggle it, rather than re-adding it each frame.

#### Side-by-side mode

A `⊞` toggle button (`_bm_side_by_side_btn`) is added as a `QTabWidget` corner widget. When enabled, `_on_toggle_bm_side_by_side` reparents `block_mesh_panel` from the `upper_tabs` `QTabWidget` into `_tree_bm_splitter` (a `QSplitter(Qt.Horizontal)` that wraps `right_upper_splitter` and is itself the content of the Tree tab). The Tree tab is switched to first so the splitter is visible before reparenting; `setSizes([1,1])` and `init_plotter()` are deferred to the next event-loop tick via `QTimer.singleShot(0, ...)`. When side-by-side mode is turned off, `block_mesh_panel` is moved back into `upper_tabs` as a normal tab. `_update_bm_side_by_side_btn` (`ui/mixins/_panel_ops.py`) enables the button when the current file's name is `blockMeshDict`, `topoSetDict`, `snappyHexMeshDict`, `setFieldsDict`, or one of the sampling names (`SAMPLING_DICT_NAMES`: `controlDict`, `sample`, `probes`, `surfaces`, `singleGraph`) — all render into the same 3-D view (see `block_mesh_extractor.py`, `topo_set_extractor.py`, `snappy_hex_mesh_extractor.py`, `set_fields_extractor.py`, `sampling_extractor.py`), the BlockMesh tab itself is on, and xterm is not active; it is disabled (and side-by-side mode force-exited) otherwise.

#### Comparison panel visibility

`comparison_panel` is added to `right_upper_splitter` at startup but immediately hidden (`comparison_panel.hide()`). Qt `QSplitter` ignores hidden children, so no handle or gap appears. `_on_side_by_side_toggled(True)` calls `comparison_panel.show()` before `setSizes`; `_on_side_by_side_toggled(False)` and `_clear_diff` call `comparison_panel.hide()` after.

#### Preview mode

`BlockMeshPanel` carries two extra flags set on every `update_block_mesh()` call: `_has_variables` (True when the `vertices` raw_list value contains a `$` character) and `_preview_mode` (False by default, toggled by the **Preview** button). When `_has_variables` is True a `_vtx_info_bar` widget (amber **⚙ Variable-based** chip + **Preview** toggle) appears inside the Vertices group box above the table, and the X/Y/Z cells are made read-only (`rw_flags = ro_flags`). When `_preview_mode` is True the cells are editable and `_on_cell_changed` calls `_render()` directly instead of emitting `vertices_changed` — keeping the tree and file untouched. `_on_refresh()` re-extracts from `self._root` before calling `_render()` when in preview mode, which both resets the vertex data and exits preview.

### Session restore

FoDE reopens where you left off: window geometry, splitters, tabs, the open case and files, the tree selection, the 3-D toggles and camera, and which panes are minimized. What the user sees is described in the user guide's "Session restore". Two modules do it, deliberately split.

`ui/window_state.py` is the model: the `WindowState` and `BlockMeshViewState` dataclasses, with `capture_window_state(window)` and `apply_window_state(window, state, settle=…)`. They hold the parts of the layout that are a choice rather than a consequence, and leave out anything the window re-derives (tree expansion beyond the selection's ancestors, scroll offsets, editor cursor and fold state). The state is JSON-serialisable so it survives between processes; sizes travel as `saveState()` and `saveGeometry()` blobs (base64), with `splitter_sizes` as the hand-writable alternative. `minimized_panes` maps a `PANE_*` name from `ui/pane_minimize.py` to the size that pane should be restored to, because a splitter blob records the collapsed geometry and nothing about what it collapsed from; `_apply_minimized_panes` runs after the splitter blobs and writes the remembered size after minimizing, since minimizing records the size it collapsed from. `apply_block_mesh_view` is separate because every render ends in `reset_camera()`, so a pinned camera has to be re-applied after the scene settles; `settle` is the caller's hook for the steps Qt only finishes on a later event-loop turn. `BlockMeshPanel.view_state()` and `apply_view_state()` own the 3-D half.

`ui/session_restore.py` is the between-runs wire and owns no model. `save_session(window)` is called from `MainWindow.closeEvent` before the panels are torn down (a shut-down BlockMesh panel has no camera to read) and follows `AppConfigManager`'s no-auto-save rule, so `closeEvent`'s own `cfg.save()` writes it. `restore_session(app, window)` is called from `main.py` after `window.show()` and before the eager-VTK block, whose xterm check must see the mode the restore chose. Layouts are stored per feature set under `AppConfigManager.session_key()`, derived from the `terminal` and `blockmesh` flags rather than the `--variant` name (which is not persisted and is absent on a bare launch), so variants never overwrite each other. The camera is applied twice, once inline and once on a timer, because the renders triggered by loading the case land after the call returns and each ends in `reset_camera()`. `--no-restore` skips the restore for one run and leaves the stored session alone.

**Strict and lenient reading.** The two consumers of `WindowState` have opposite error handling, which is what the `strict` flag on `from_dict` and on `apply_window_state` is for. A screenshot spec (see [Screenshot capture](#screenshot-capture)) wants strict: an unknown field, a missing tab or a stale tree row is a bug that should say so. A saved session wants lenient: a stored layout must degrade to today's defaults rather than stop the app opening. Lenient reading goes through `load_saved_state()`, and lenient applying skips and returns what it skipped as notes rather than raising; `session_restore` puts those notes on the status bar, never in a dialog, since a modal is no way to greet someone at startup. Do not reuse the strict path for anything read off disk: the leniency lives in seven places (unknown fields, malformed values, a missing case directory or file, a large non-dictionary file whose open would prompt, an unknown tab or splitter, an unknown pane, an unresolvable tree row), not just in `from_dict`.

## UI conventions

Rules that apply across the UI: where strings, colours and font sizes come from, and the hardware and platform constraints (GPU, display scaling) behind several of them.

### Internationalisation (i18n)

All user-visible strings in `ui/` are wrapped with `tr()` from `i18n/__init__.py`, with two deliberate exceptions (below). English strings serve as their own keys; translations fall back to the key when a mapping is absent. `tests/ui/test_translatable_strings.py` is the regression guard that keeps this true — an AST walk over `ui/**/*.py` that fails on a string literal (or an f-string with fixed, non-interpolated text) reaching a Qt display sink without going through `tr()`. See that test's module docstring for its sink list, its `_LOCAL_SINKS`/`_ALLOWED` exemption tables, and the `# i18n: skip` comment escape hatch for one-off cases.

**Runtime flow**
1. `main.py` calls `set_language(get_app_config().get_language())` before the window is created.
2. Every widget constructor calls `tr("some string")` at instantiation time, so the selected language is applied to the whole UI on startup.
3. Language changes take effect after a restart (no live retranslation).

Step 1 runs *after* `ui.main_window` (and everything it imports) is already loaded — `from ui.main_window import MainWindow` sits above `set_language(...)` in `main.py`. A module-level string constant wrapped in `tr()` at *definition* time would therefore freeze to English forever, regardless of the language the user picks. `ui/panels/block_mesh_panel.py`'s `_MOUSE_HINT`/`_MOUSE_HINT_TOOLTIP` are plain English constants for exactly this reason — `tr()` is applied where they are *used* (inside `__init__`, which only runs once a window is actually being built), not where they are defined.

**Two exclusions: text VTK draws**

`ui/panels/block_mesh_renderer.py` and `ui/panels/shape_mesh.py` are permanently excluded from `tr()` coverage. Their strings end up drawn by VTK's own built-in label font (see "Text drawn by VTK, not Qt" below), which silently draws **nothing** for a character it lacks a glyph for — a Japanese label there would not show mistranslated, it would not show at all. `tests/ui/test_shape_mesh.py` and `tests/ui/test_block_mesh_renderer_colors.py` already AST-assert both modules are ASCII-only, so translating them is not just unhelpful but actively forbidden by an existing test; `test_translatable_strings.py` excludes both files from its own scan for the same reason.

**Interpolation: `.format()`, never an f-string**

`tr()` looks a string up in `TRANSLATIONS` by its exact English text, so the text passed to `tr()` must be the same for every call — an f-string bakes the *rendered* value into what would be the lookup key, so `tr(f"Line: {n}")` can never match a `i18n/ja.py` entry. Interpolate after translating instead: `tr("Line: {n}").format(n=n)`, with `"Line: {n}"` as the literal key in both `tr()` calls and `i18n/ja.py`. `ui/panels/file_list_panel.py`'s `tr("included from {origin}").format(origin=origin)` is the original precedent for this.

**The `▾` menu-button marker stays outside the key**

`ui/panels/block_mesh_panel.py`'s dropdown buttons (`topoSet ▾`, `STL ▾`, ...) append `" ▾"` to an already-translated label inside `_menu_button()` itself, rather than folding the glyph into the translation key (`tr("topoSet ▾")`). The marker is chrome, not prose — translating `"topoSet ▾"` and `"snappyHexMesh ▾"` as two unrelated strings would be seven near-duplicate keys differing only by a trailing symbol that never changes between languages. Call sites pass the caller `tr("topoSet")`; `_menu_button` appends the glyph after.

**Adding a new language**

Create `i18n/<code>.py` — no other files need changing:

```python
LANGUAGE_NAME = "Italiano"          # shown in Settings > Language menu

TRANSLATIONS: dict[str, str] = {
    "Open Case": "Apri caso",
    "Save File": "Salva file",
    # ... add as many as needed; missing keys fall back to English
}
```

`available_languages()` in `i18n/__init__.py` auto-discovers all `.py` files in the `i18n/` directory, so the new language appears in the Settings menu without any further changes.

**Storage** — the selected language code is stored in `app_config.json` under the key `"language"`. The key is omitted entirely when the language is `"en"` (the default), keeping the config file clean.

### Theming and colours

`ui/theme.py` is the single source of every colour the UI draws, and the only module that touches `QPalette`. It is applied once in `main.py` before `MainWindow` is constructed:

```python
apply_theme(app, get_app_config().get_theme())   # "system" | "light" | "dark"
```

**Modes.** `system` keeps the platform style and the desktop palette (so a Windows accent colour or a Linux desktop theme still shows through) and only normalises the selection pair. `light`/`dark` call `app.setStyle("Fusion")` and install FoDE's own palette, so the result does not depend on the platform style. The mode is persisted as the `theme` key in `app_config.json` (`AppConfigManager.get_theme`/`set_theme`, same no-auto-save contract as the other setters) and, like the language setting, takes effect on restart — panel stylesheets are baked in at widget construction, so a live switch would leave the window half-themed.

**Why the selection pair is recomputed.** Qt reads `QPalette.Highlight` and `QPalette.HighlightedText` from the desktop independently and never checks them against each other. On Windows the fill follows the user's accent colour while the text does not, giving dark text on a saturated fill.

Note that the naive repair — pick whichever of black/white has the higher WCAG contrast — *reproduces* the bug: the default Windows 11 accent `#0078d4` scores 4.64:1 against black and only 4.53:1 against white, so black wins on the numbers. Around mid luminance the numeric winner flips on noise. `readable_selection_pair` therefore encodes the desktop convention instead:

1. white text whenever it clears `_MIN_CONTRAST` (4.5:1) on the fill;
2. black text on a fill whose relative luminance exceeds `_LIGHT_FILL_LUMINANCE` (0.45) — a yellow or pastel accent, where dark text is the natural read;
3. otherwise keep white text and darken the fill in HSV value steps, preserving hue and saturation, until it clears.

`_normalise_selection` applies this to the Active, Inactive, and Disabled colour groups *unconditionally* — not only when a threshold fails — precisely because the Windows default passes the naive threshold while still being the reported problem.

Because styles differ in how they paint `CE_ItemViewItem` (the Windows 11 style does not simply fill with `Highlight`), setting the palette alone does not guarantee the pair actually gets used. `item_view_qss` additionally pins both the fill and the text in an application stylesheet covering `QTreeView`/`QListWidget`/`QListView`/`QTableView`, in both the `:active` and `:!active` states.

**Semantic colours.** `ThemeColors` is a frozen dataclass whose field names describe the *role* (`file_dirty_fg`, `diff_changed`, `syntax_keyword`, `banner_bg`, …), with a `_LIGHT` and a `_DARK` instance. Consumers call `colors()` at paint or populate time rather than caching at import time, which is what allows the table to be swapped. Two consequences worth knowing:

- The diff legend swatches in `_build_diff_bar` and `FoamTreeModel`'s diff row backgrounds read the *same* fields, so they cannot drift apart.
- `model/tree_model.py` and `ui/widgets/_foam_highlighter.py` both import `ui.theme`. That is a deliberate exception to the layering (`ui/theme.py` depends on nothing but PySide6, so there is no cycle) rather than duplicating the table.

**Why the legend bar has its own fill.** The diff legend is styled with `legend_bg`/`legend_fg`/`legend_border`, not the `banner_*` notice colours it looks like it should share. The bar *carries* the three diff swatches, so its fill has to stay clear of every `diff_*` value: while it used `banner_bg`, the dark table had `banner_bg == diff_changed == #4A4526` and the "changed" swatch was invisible against the bar it sat on. Anything drawn behind a swatch is subject to the same constraint, which `test_diff_swatches_are_visible_on_the_legend_bar` now enforces in both tables.

**The 3-D viewer.** VTK has no palette and draws its own text, so every colour it needs is named explicitly (`viewport_bg`, `viewport_text`, `viewport_grid`, `viewport_label_fg`/`_bg`, `viewport_vertex_label_fg`, `viewport_block_label_fg`) and read through `colors()` in `block_mesh_panel.init_plotter` and `block_mesh_renderer`. The dark `viewport_bg` is a mid-dark blue-grey (`#2E3238`) rather than the panel's near-black: the mesh and its overlays are drawn in saturated mid-tones that lose their hue against a very dark scene. `viewport_geometry_opacity` is a *scale factor*, not a colour — translucent faces blend toward the background, so an alpha tuned against white goes muddy on dark; `_opacity()` applies it and clamps to 1.0. Patch and overlay hues themselves (`_PATCH_COLORS`, `_ACTION_COLORS`, …) are deliberately theme-independent, since they encode meaning rather than styling.

A `ForegroundRole` returned by a model is *not* a way to colour a selected row: `QStyledItemDelegate.initStyleOption` copies it into `palette.Text`, but `QCommonStyle` paints selected rows with `HighlightedText` and the override never reaches the screen.

`tests/ui/test_theme.py` covers the contrast maths, the convention rule (including a regression test naming `#0078d4` explicitly), a sweep asserting no accent can produce an illegible pair, a floor of 3:1 for every foreground in both tables against that theme's `Base`, the swatch-versus-legend-fill separation described above, and a 3:1 floor for the viewport's text colours against `viewport_bg`. Note these are table-level checks: they catch a colour that cannot work, not one that merely looks wrong in place, so a change to the 3-D viewer still wants a look at the real scene (see below).

Rendering the VTK panel for a visual check needs a real X display — `QT_QPA_PLATFORM=offscreen` makes `QtInteractor` abort with `BadWindow`, and `QWidget.grab()` returns black for it because it is a native child window. Use `plotter.screenshot(path)` to capture the scene itself.

**Icon tinting.** `ui/icons.py`'s `icon(name) -> QIcon` loads the hand-authored SVGs under `ui/assets/icons/` and tints them for the active theme. Every SVG is authored black (`fill="#000"`/`stroke="#000"`) with no `currentColor` anywhere in it — Qt's SVG Tiny 1.2 renderer has no CSS cascade, so `currentColor` simply would not resolve, unlike in a browser. Tinting therefore does not touch the SVG source at all: the glyph is rendered to a transparent `QImage`, then `QPainter.CompositionMode_SourceIn` fills the whole image with the tint colour and erases everything outside the glyph's own alpha. That is an alpha mask, not a colour substitution — there is no hex string inside the icon to get wrong, so "black icon invisible in dark mode" is structurally impossible rather than a rule someone has to remember while adding the tenth icon.

The tint colour itself is `theme.icon_tint()` — `QApplication.palette().color(QPalette.ColorRole.ButtonText)`, read live, every call. It is deliberately *not* a `ThemeColors` field: in `system` mode `apply_theme` leaves the desktop's own palette in place, so a hardcoded `_LIGHT`/`_DARK` hex would be correct only by accident against a desktop theme whose button text is not near-black or near-white. Reading the palette is the only source that is right in all three modes, and it keeps `ui/theme.py` the sole module touching `QPalette` — `ui/icons.py` never imports it.

`icon()`'s `size`/`tint` parameters default to `fonts.icon_pixel_size()`/`theme.icon_tint()` and are resolved at call time, not at import — the same rule `ui/theme.py` and `ui/fonts.py` already follow, since the desktop font and the active theme both settle after this module is first imported. The module-level `(name, size, tint)` cache underneath is not the import-time caching that rule warns against: the font and theme are *inputs to the cache key*, so a theme switch or a font change simply misses the cache and renders again — a stale entry is unreachable, not stale. Every failure mode — the SVG file is missing, `PySide6.QtSvg` fails to import, `QSvgRenderer.isValid()` is false — returns a null `QIcon` rather than raising, because a broken icon asset must never be able to stop the app from starting; a null icon just draws nothing.

`tests/ui/test_icons.py` checks `ICON_NAMES` against the asset directory in both directions (a name with no file, and a file with no name, both fail), that every icon renders non-null with non-empty pixels, and — the one that actually catches a regression to the string-substitution version of this bug — that an icon's mean luminance over its *opaque* pixels (alpha masked, so the transparent background cannot dilute the average) is high under `apply_theme(app, "dark")` and low under `apply_theme(app, "light")`.

**Selected-row readability.** Qt takes the selection fill from the desktop (on Windows 11, the accent colour) but takes the selected-row text colour from the system palette independently, and nothing checks that the two read together; that produced near-black text on a saturated blue selection in the tree and file list. FoDE therefore recomputes the pair itself in all three theme modes, in `readable_selection_pair`: white text whenever it reads adequately on the fill; dark text on a genuinely light fill (a yellow or pastel accent); otherwise the fill is darkened slightly, keeping its hue, so white text clears. It applies to the tree, the file list, the boundary table and the comparison panel.

**Modules in this area.**

- `ui/icons.py` — `icon(name)` → `QIcon`: the `ui/assets/icons/` SVGs, tinted through an alpha mask with the live `ButtonText` colour.
- `ui/theme.py` — Theme mode (`system/light/dark`), the `readable_selection_pair()` contrast rule that repairs Qt's desktop-inherited `Highlight/HighlightedText` pair, and the `ThemeColors` table every semantic UI colour resolves through via `colors()`.

### Font sizes and display scaling

Two separate mechanisms, often confused because both surface as "the text is too small".

#### Sizes come from the application font

`ui/fonts.py` derives every monospace size from `QApplication.font()`; nothing in the UI names a point size of its own. Before it existed, three places did — the editor at 10 pt, the simple terminal at 10 pt, and the xterm.js page at 13 CSS px — which on a desktop whose font is 11 pt made the two panels holding the actual text the smallest thing in the window, and left them unmoved when the user raised the desktop font size.

- `ui_point_size()` reads the size as *set* on the application font, falling back to `QFontInfo` only for a font specified in pixels (some platform themes do that, and such a font reports `-1` for its point size). The order matters: `QFontInfo` reports the size of the font fontconfig actually *matched*, quantised to whole pixels — 13 pt at 96 dpi comes back as 12.75 — and rounding a size the user chose, on every widget that asks, is not this layer's job.
- `monospace_font()` is the family list plus that size; `css_pixel_size()` converts to CSS pixels (a fixed 96/72) for the xterm.js page, which is fed through the `<!--XTERM_FONT_SIZE-->` placeholder in `ui/xterm_terminal.html` alongside the existing CSS/JS ones. Under Qt 6 the logical DPI is pinned at 96 and scaling rides on the device pixel ratio, which WebEngine applies to CSS pixels too, so the ratio between the two sides is constant.

- `icon_pixel_size()` sizes `ui/icons.py`'s toolbar/menu icons the same way: `ICON_TO_TEXT_RATIO` (1.30) of `css_pixel_size()`, floored at `ICON_MIN_PIXEL_SIZE` (12). At the 9 pt default that comes to 16 px — the conventional small-icon size — without pinning 16 outright, so an icon grows the same way the text beside it does when the desktop font is raised. Going through `css_pixel_size()` rather than `ui_point_size()` directly is deliberate: an icon is measured in pixels the way xterm.js's font is, not in points.
- `small_point_size()` / `small_font()` cover secondary text — the BlockMesh panel's mouse-hint line and "⚙ Variable-based" badge, the About dialog's version, licence and acknowledgements lines — as a ratio of the application font (`SMALL_TEXT_RATIO`, with `SMALL_TEXT_MIN_POINT_SIZE` as a floor so an already-small desktop font does not take the hints with it).
- `heading_point_size()` / `heading_font()` are the step up (`HEADING_TEXT_RATIO`), used by the About dialog's app-name line. The bold that goes with it stays in the stylesheet — a weight is a style, not a size.
- `button_pixel_width(text)` answers in *width* rather than point size, for the handful of buttons that pin their minimum width instead — the BlockMesh panel's `+X`…`Iso` camera-view buttons, the diff bar's `Clear`, the file list's `⟳` refresh button, and the two pane-corner glyphs (`▁`/`▔`, `⊞`). The Label size spin box beside them needs no helper: `QSpinBox.sizeHint()` already asks the style via `CT_SpinBox`, whose metrics include the up/down buttons, so it floors against its own hint. It measures the text's own advance in the application font and adds `_button_chrome_pixels()` — `PM_ButtonMargin`/`PM_DefaultFrameWidth` read from the *active* style at call time, not assumed — rather than reusing `QPushButton.sizeHint()`, which is dominated by the style's global minimum button width (80 px under Fusion, 75 px under Qt's Windows style, at any font) and so would defeat the point of these deliberately compact rows. `BUTTON_CHROME_MIN_PIXELS` (14, Fusion's own figure) is both the floor under whatever a style reports and the whole answer when there is no `QApplication` to ask.

Between them those replaced eight pinned pixel sizes (11, 11, 16, 12, 12, 12, 13, 13). The two disclaimer boxes got no helper at all: their `font-size: 13px` was simply dropped, because a disclaimer should read as easily as the body text around it, which is what the application font already is.

Note the rule that follows: **size through the font, style through the stylesheet.** A `font-size` in a stylesheet overrides the widget's own font, so a `setFont` above it has no effect; a stylesheet that names only colour, padding and italics leaves the size alone. `tests/ui/test_block_mesh_panel_fonts.py` and `tests/ui/test_dialog_fonts.py` pin both halves, the second including a sweep asserting no label in either dialog pins a size again.

A companion rule for width: **`setFixedWidth` is a cap, not a starting width.** It pins the maximum as well as the minimum, so a figure measured against one font and one platform style becomes a hard ceiling everywhere else — the BlockMesh panel's Label size spin box could show no digits at all under Windows 11's native style for exactly this reason, at a width (52 px) that Qt's own `minimumSizeHint()` already exceeds under Fusion by 16 pt. Every pinned width above is `setFixedWidth(max(<original figure>, <what the style and font need>))` now — `button_pixel_width(<its own text>)` for the buttons, `sizeHint().width()` for the spin box — the original number kept as a floor for the compact case, never as a cap for a wider one.

Nothing is cached at import: the platform theme settles the application font before the first widget is built, the same reason `ui/theme.py` reads `colors()` at construction time.

**The editor's zoom** (`CodeEditor.set_zoom_steps`) is stored as an offset in points from the application font, not an absolute size, so a saved zoom keeps its meaning on a machine whose desktop font differs — which is what makes it safe to persist as `WindowState.editor_zoom`. Clamping happens in the setter rather than at the call sites, so holding the key down cannot bank steps the editor never showed. `Ctrl+wheel` needs an explicit `wheelEvent`: `QPlainTextEdit` implements it, but only while read-only.

#### Wrapped labels and the height they claim to need

A related trap, and the reason the About and Resources dialogs used to cut their text off: `QLabel.sizeHint()` for a word-wrapped label is measured at a width Qt guesses, not the width the label is given. In a fixed-width dialog that guess is always optimistic — the About dialog's acknowledgements label reported 102 px while needing 176 px at its real 458 px width — so the layout allocated the smaller number and the remaining lines were never drawn. It bit at a desktop font as ordinary as 11 pt, and got worse as the font grew.

`ui/label_fit.py`'s `fit_wrapped_labels(root)` raises each wrapped label's *minimum* height to `heightForWidth(width())`. Three things about how it is called matter, and `fit_dialog_once(dialog)` in the same module does all three, so a dialog's `showEvent` is one line — seven dialogs call it (`ProcessorDeleteDialog`, whose text changes while it is open, calls `fit_dialog` each time):

- **After the first layout pass**, from `showEvent` — a label does not know its width before then, and a minimum pinned from a default width is pinned wrong for good.
- **`layout().activate()` before resizing**, so the new minimums have travelled back up before the dialog's own size hint is read.
- **`resize(width(), sizeHint().height())`, not `adjustSize()`** — the latter clamps a window to two thirds of the screen height, which on a small display is exactly where the text would be cut off again.

Note what is *not* the fix: turning on `QSizePolicy.setHeightForWidth`. `hasHeightForWidth()` is already true for these labels. The layout is not ignoring height-for-width; it is being handed a `sizeHint` that disagrees with it.

`tests/ui/test_dialog_label_fit.py` builds both dialogs at 9, 11 and 16 pt and asserts no wrapped label is allocated less than its text needs.

##### Repeated fitting: the Detail pane

`ui/panels/detail_panel.py` hit the same clipped-last-line bug (the `_choice_hint_label` under a key with schema choices), but it is not another `showEvent`-once dialog: it repopulates on every tree selection, and its width changes on every drag of the `right_upper` splitter, independent of any repopulation. A one-shot fit would leave a stale minimum from whatever width happened to be current the last time it ran.

`ui/label_fit.py` itself is untouched — deliberately. `fit_wrapped_labels` only ever *raises* a minimum, which is exactly right for a dialog fitted once: a label that was already given room keeps it. Lowering minimums back down would be wrong for the About and Resources dialogs, which never need to shrink once shown. The Detail pane needs the opposite habit — a minimum raised for a wide splitter position must *not* survive a later narrow one, or a label that no longer needs the room leaves a gap below it — so that behaviour lives in the pane's own `_refit_labels()`, not in the shared helper: it zeroes every wrapped label's minimum height before calling `fit_wrapped_labels`, so each call starts clean rather than compounding against whatever the previous width left behind.

`_refit_labels()` runs from three places: the tail of `_populate_normal`/`_populate_field_value` (after `_stack.setCurrentIndex`, not before — a `QStackedWidget` only gives a page real geometry once it is current, so fitting first would measure the previous page's stale width, 0 on the very first selection), and from a `resizeEvent` override the panel adds for the splitter-drag case `showEvent` alone cannot cover.

Two `layout().activate()` calls bracket the `fit_wrapped_labels` call for reasons parallel to the dialogs' own two-step (`activate()`, then measure) but doubled: the first activate is needed *before* measuring, because a label made visible for the first time by this populate (a schema note that was previously hidden) still carries whatever stale width it last had — 0 for one that has never been shown, and `fit_wrapped_labels` silently skips a label whose `width()` is `<= 0`. The second activate applies the minimums `fit_wrapped_labels` just set, the same as the dialogs' single post-fit activate.

A final `self._stack.resize(...)` to the stack's own `sizeHint().height()` is the one step the dialogs do not need: `activate()` only redistributes space inside the page's *current* rect, so a page that now needs more room would otherwise leave that extra height outside the scroll area's tracked range until some later, unrelated resize happened to pick it up.

`tests/ui/test_detail_panel_fit.py` builds the panel at three font sizes, narrow enough that the normal page's wrapped labels need several lines, and checks the scroll area's scrollbar range reaches the bottom of `_choice_hint_label` (not `sizeHint()` — see the repo's "measuring Qt pane overflow" lesson, which reports the same wrong number regardless of what was actually clipped on screen); a separate case populates at a wide width and then narrows, to exercise `resizeEvent`'s own re-fit rather than the populate-time one.

#### Qt's scale factor, and why the setting needs a restart

Qt fixes its scale factor when the `QApplication` is constructed and offers no way to change it afterwards, so **Settings > UI Scale** is a `QT_SCALE_FACTOR` written into the environment from inside the process — `main._apply_ui_scale`, called between `parse_known_args` and the `QApplication`, the same before-Qt-starts trick as the `QTWEBENGINE_CHROMIUM_FLAGS` block at the top of the module. The value persists as the `ui_scale` key (percent; `AppConfigManager.get_ui_scale`/`set_ui_scale`, no-auto-save like the rest, clamped to `MIN_UI_SCALE`/`MAX_UI_SCALE` on the way in *and* on load, since a hand-edited 5000 would open a window with no way to reach the setting that did it).

A value from the config file uses `setdefault`, so an existing `QT_SCALE_FACTOR` wins — the environment was chosen for the machine the user is sitting at. `--ui-scale` assigns instead, because overriding is what passing it means.

The setting exists because Qt's own high-DPI handling is only as good as what the session tells it. On X11 the scale factor comes from `Xft.dpi` alone, so a desktop that scales through `GDK_SCALE`, or a fractionally scaled XWayland session, leaves Qt at 1× while GTK applications beside it look right. USER_GUIDE.md's "Text size and display scaling" is the user-facing version of this, including the `QT_FONT_DPI` and `QT_SCALE_FACTOR_ROUNDING_POLICY` escape hatches.

**Modules in this area.**

- `ui/fonts.py` — Every font size the UI draws, derived from `QApplication.font()`.

### GPU / OpenGL notes

The application uses two subsystems that both access the GPU on Linux:

- **VTK / pyVista** (`block_mesh_panel.py`) — uses OpenGL for 3-D rendering via `QtInteractor`. Present only when `features.blockmesh=true`.
- **Qt WebEngine** (`_xterm_widget.py`, `XtermTerminalWidget`) — uses its own GPU process. Present only when `features.terminal=true`.

These two cannot safely coexist on the same GPU context. The workarounds applied in `main.py` are:

1. `QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu --disable-vulkan --log-level=2` forces WebEngine to use SwiftShader (CPU software rendering), leaving the GPU free for VTK. `--log-level=2` suppresses the "GPUInfo not initialized on GpuInfoUpdate" Chromium warning that appears as a side-effect of `--disable-gpu`.
2. At startup, if `block_mesh_panel` is not `None` and the terminal is absent or in Simple mode, `QTimer.singleShot(0, block_mesh_panel.init_plotter)` eagerly initialises VTK so it claims the OpenGL context before any user interaction.

The terminal mode toggle (`TerminalPanel.mode_changed` signal) shuts down VTK before xterm starts, and re-initialises it (after a 300 ms delay) when switching back to Simple mode. This signal is connected only when both `terminal` and `blockmesh` features are enabled.

#### Text drawn by VTK, not Qt

The 3-D scene's own text (shape name badges, vertex and block numbers, the bounds readout, the orientation triad's letters, the grid's tick labels) goes through VTK's built-in label font, which is not the desktop font stack Qt draws with. That font silently draws **nothing** for a character it has no glyph for — no placeholder box — so a symbol that looks right in a Qt menu can vanish inside a 3-D label while still taking up its width. Two shipped that way until 2026-07-30: `✂`/`⚠` in `_CLIP_MARK_SUFFIX` (now `ui/panels/shape_mesh.py`), and the `→` separating the two numbers of each axis in the **Dimensions** bounds readout (`block_mesh_renderer.py`), which reached the screen as `X  0   3  (3 m)`. Square brackets are no better — they render as parentheses. Keep every string in `shape_mesh.py` and `block_mesh_renderer.py` to ASCII; `tests/ui/test_shape_mesh.py` and `tests/ui/test_block_mesh_renderer_colors.py` each walk their module's AST and assert exactly that, docstrings excepted, because the bounds readout was an inline f-string that a per-constant check walked straight past. The test catches a character that *cannot* be drawn, not one that merely looks wrong, so new scene text still wants a look on screen — a missing glyph is invisible to `assert`. `block_mesh_panel.py`'s `▾`, `·`, `📍` and `…` are unaffected: those are Qt widget text.

### Toolbar and menu structure

The top action bar is a real `QToolBar` added with `addToolBar`, not a layout inside the central widget, so its `QToolButton`s draw flat until hovered instead of each painting as its own bordered rectangle (the earlier flat-button row read as a second tab bar above **Tree** / **Boundary** / **BlockMesh**). The Editor tab's Find row is a real toolbar too, with the same treatment. `createPopupMenu()` is overridden to return `None`: Qt's built-in toolbar right-click menu would offer only "hide `action_toolbar`" and no way back.

`MainWindow._build_shared_actions()` creates the `QAction`s that both the toolbar and the **Case** menu add (**Open Case…**, **Save File**, **Save Case**, **Reload Case**), one object per command, so label, tooltip, shortcut and enabled state cannot drift between them. That is the fix for the toolbar once saying **Save All Files** where the menu said **Save Case** for the same command.

Menu placement follows what an action acts on. **Manage Extra Files & Directories…** and **Reset File List** are in the **Case** menu, and **Reset Window Size** is in **View** beside the pane toggles, because each acts on one open case or one window and not on an application-wide setting; **Settings** keeps the application-wide ones. In the **Tools** menu separators group the mesh and field utilities, the parallel-run entries (**Run decomposePar…** through **Delete processor\* Directories…**), then **Run Allrun Script** (a whole workflow rather than one more per-utility action) and **Open Mesh in ParaView…** (a viewer, not a run). The Help-menu entries that only display information carry no ellipsis.

### Keyword scanner

`app_config/keyword_generator.py` rebuilds `app_config/foam_keywords.json`, the list the syntax highlighter colours (gitignored; it overrides the tracked baseline `foam_keywords.default.json`). `generate(project_dir=…)` takes the installation root from its argument or, when omitted, from the sourced environment via `foam_env.foam_env_dirs`. It reads the installation's `etc/caseDicts/` templates; the `TypeName(...)`/`ClassName(...)` macros, `addNamedTo*` registrations and run-time-selection-table names in `src/` headers; and the dictionary-read calls (`lookup("…")`, `get<…>("…")`, `readEntry("…")`, …) in `src/` and `applications/` sources, which is what picks up free-form keys such as `application` or `writePrecision`. The JSON records its provenance (`source`, `version`, `generated`, `note`) and is written atomically through `json_io.atomic_write_text`. It is driven by `tools/generate_foam_keywords.py` (`--dir`) and by **Settings > Generate OpenFOAM Keywords…** (`ui/dialogs/generate_keywords_dialog.py`, which runs it in a background `QThread` with progress and Cancel, and shares `InstallationSelector` with the Find Examples dialog).

### Widgets and helpers

Small reusable pieces that several panels and dialogs share.

- `ui/pane_minimize.py` — `PaneMinimizer`: one-click collapse and restore of one `QSplitter` pane, plus the handle double-click filter.
- `ui/plain_text.py` — keeps text that comes from a case from being rendered as markup: `escape`/`rich_lines` for messages that are rich text on purpose, `plain_tip` for tooltips, `install_plain_message_boxes`, which replaces the four static `QMessageBox` functions with ones that show plain text, and `PlainDialog` — the base class of every dialog in `ui/dialogs/` instead of `QDialog` — which with `make_labels_plain` makes each `QLabel` plain text unless it called `setTextFormat(RichText)` itself. A new dialog derives from `PlainDialog`; a label that means its markup says so.
  - Two styles: `sizes` (collapse to 0 — file list, Detail pane) and `strip` (pin the widget's maximum, leaving a sliver — the `Editor/Terminal` row, whose splitter sets `setCollapsible(False)`, under which `setSizes` clamps to `QTabWidget`'s `minimumSizeHint` instead of collapsing; the sliver is its tab bar, so the tabs and the sync buttons stay reachable).
  - The whole size row is remembered so a collapse-and-restore cycle does not lose a pixel per cycle; a size set from outside (a restored session) drops it.
- `ui/menu_builder.py` — `MenuBuilder` and `exec_menu`: a context menu as (`QMenu`, {`QAction`: handler}), so the blocking `QMenu.exec()` is one line and which row raises which signal is testable without it — used by the file list, Cases tab and tree menus.
- `ui/widgets/_checkable_list.py` — `checked_items()` and `set_all_check_states()`: shared Select All / Deselect All and "N selected" helpers for the checkable `QListWidget` pattern used by `clean_backups_dialog.py` and `manage_extra_files_dialog.py`.
- `ui/widgets/flow_layout.py` — `FlowLayout(QLayout)`: wrapping toolbar layout — min width is the widest single item; used by the `BlockMesh` panel toolbar, and subclassed by Plot Results' wrapping rows (`_OneLineFlowLayout`).
- `ui/widgets/installation_selector.py` — `InstallationSelector(QWidget)`: combo + Browse… row over `services/example_search.discover_installations()` and the persisted `openfoam_dir` key; `installations_available/error` signals; shared by `find_examples_dialog` and `generate_keywords_dialog`.
- `ui/widgets/related_cases_bar.py` — `RelatedCasesBar(QFrame)`: the strip above the Files/Cases tabs with one link per related case (`set_cases(header, rows)`, `case_requested(path)`); hidden without rows, and without a minimum width so the column still closes. See "Case groups".
- `ui/widgets/_foam_highlighter.py` — `FoamHighlighter(QSyntaxHighlighter)`: OpenFOAM token colouring; loads `app_config/foam_keywords.json` (user-generated) or, when absent, `app_config/foam_keywords.default.json` (shipped baseline) in 1,000-keyword `QRegularExpression` chunks; the number rule (`_NUMBER_RE`) and all keyword rules are lookaround-guarded so digits glued to identifiers ("wall0") and keyword prefixes of dotted names ("y0" in "`y0.1`") are not partially coloured.

## Documentation tooling

The screenshots and demo movies in `docs/` are produced by scripts rather than by hand, so they can be regenerated when the interface changes. Both start from a saved `WindowState` and both take care never to touch the developer's settings.

### Screenshot capture

`docs/SCREENSHOTS.md`'s gallery is captured by `tools/capture_screenshots.py` from the shot list in `tools/screenshot_specs.json`. It exists because hand-captured images go stale: the main-window shot sat un-retaken from May 2026 until 2026-07-30, by which point it predated the Tools menu, the key filter box and the case-root and included-files groups. Running the tool twice with different `--theme` values on one spec yields a light/dark pair that differs in nothing but colour.

```bash
DISPLAY=:1 python3 tools/capture_screenshots.py --all                    # whole gallery, both themes
DISPLAY=:1 python3 tools/capture_screenshots.py main-window-tree-editor --theme dark --out /tmp/shots
python3 tools/capture_screenshots.py --list                              # what the spec defines
DISPLAY=:1 python3 tools/capture_screenshots.py <shot> --interactive     # adjust by hand, print the resulting state
```

**A real X display is required, and so is ImageMagick's `import` command** (`apt install imagemagick` / `brew install imagemagick` — a system package, not something `requirements-dev.txt` can pin). Offscreen Qt aborts VTK, so there is no headless mode. `--out` defaults to `docs/images/`, so aim a first run somewhere else.

**A capture cannot change your settings.** `_sandbox_app_config()` copies `app_config.json` to a throwaway file and points the config singleton at the copy before `MainWindow` is built. The copy rather than an empty file is deliberate: the capture *reads* the real config — the `terminal`/`blockmesh` feature flags decide which panels exist at all — so starting empty would change what gets photographed. Not closing the window (see below) already blocks `closeEvent`, which is the only writer of `window_size`; the sandbox covers the save paths that do not go through it — duplicating a case, editing the case library, and changing the theme, language, UI scale or syntax highlighting each call `cfg.save()` on their own, and `--interactive` leaves the window open for you to reach any of them. `tools/demo_driver.py`'s `seed_app_config` does the same thing for a take.

**Capture goes through ImageMagick, not Qt.** `QWidget.grab()` returns black for the BlockMesh panel's native child window (same root cause as the GPU notes above), so the window is captured with `import -frame -window <winId()>`. `-frame` also keeps the title bar and borders that every existing gallery image has. On GNOME it brings Mutter's invisible shadow/resize margin too (14 px at the sides, 12 at the top), and `import` has no alpha, so that margin arrives as solid black; `strip_shadow_margin` crops it, flood-filling it transparent from a one-pixel black border and trimming, which also clears the corners outside the window's rounded top edge. A 1200×800 window therefore comes out at 1200×837 — its frame, title bar included, and nothing else. `capture_dialog.py` goes through the same `capture_window`, so dialogs get the same treatment. The window id comes from `QWidget.winId()`, so no window-manager query or title matching is involved — but `import` reads the *screen*, so the window is moved to (0, 0) and raised, and anything overlapping it would be captured instead.

**Nothing is written back to `app_config.json`.** The theme comes from `--theme` rather than the saved setting (`main.py`'s `--theme` flag does the same for a normal run), the language is forced to English, and the window is never closed — `MainWindow.closeEvent` is what saves the window size, so not calling it is what keeps a capture from changing the user's settings.

**One process per shot per theme.** The script re-executes itself (`--_worker`), so no shot can inherit state from the one before it. Each worker ends in `os._exit` because VTK's teardown at interpreter exit can abort even after a clean `shutdown()`, which would report a good capture as a failure.

#### What a spec pins, and what it does not

A shot's `state` is a `WindowState` (`ui/window_state.py`) — see that module's docstring for the field list. Specs read and apply through the **strict** path, and should keep doing so: an unknown field, a tab label that does not exist or a tree row that has been renamed out from under a spec is a broken spec, and a shot that quietly captures the wrong window is worse than one that fails. The lenient path next to it belongs to session restore and is easy to reach for by accident; see [Session restore](#session-restore). `defaults` in the spec is laid under every shot. `case_dir` may use `{repo}` for the repository root and `{cases}` for the capture machine's OpenFOAM run directory (`--cases-dir`, or `$FODE_CASES_DIR`), since the tutorial cases the gallery uses live outside the repository.

Only choices are pinned. Tree expansion beyond the selected row's ancestors, scroll offsets, the editor's cursor and fold state and the detail panel's contents all follow from the file that is open and the row that is selected, so the specs pin the selection and let the rest follow — the shots were chosen so that this is enough. `tree_expand` is the one escape hatch, for rows that must be open without being selected.

Two things about a spec are easy to get wrong and worth knowing:

- **`preload_files`** — the 3-D viewer accumulates geometry across the dicts it has seen, so a `snappyHexMeshDict` overlay is drawn inside the block mesh only if `blockMeshDict` was opened too. Every 3-D shot preloads it.
- **`block_mesh_visible`** — switching the terminal out of xterm mode re-enables the **View > BlockMesh 3-D Panel** menu item but leaves it unchecked, so the tab does not come back on its own. A shot wanting the 3-D panel says so explicitly.

#### Compare mode

A shot may carry a `compare_with` key beside its `state`, naming the reference case for compare mode. It is deliberately **not** a `WindowState` field: that dataclass is shared with `ui/session_restore.py`, so a field there would change what a saved session restores — a product decision rather than a screenshot one — and compare mode is a consequence rather than the sort of choice `WindowState` holds, since starting one forces side-by-side on. The tool instead calls `MainWindow._start_comparison_with`, the same entry point **Case > Compare with Case…** and the Find Examples dialog use, so the shot shows the real thing.

Two things follow from doing it after `apply_window_state` rather than inside it. The per-file diff counts are precomputed on a zero-timer, so the file-list marks need an event-loop turn before they appear; and starting a comparison un-hides the reference pane, which makes Qt share the splitter space out afresh — so pinned sizes are applied again afterwards, splitter-only.

**A compare shot needs both cases outside `$HOME`**, and so names absolute paths rather than `{repo}`: the diff bar prints the reference case's full path into the image, and this repository lives under a home directory. Same rule and same reason as `capture_dialog.py`'s log-summary case:

```bash
mkdir -p /tmp/OpenFOAM/run && cp -r tutorials/cavity/cavity tutorials/cavity/cavityGrade /tmp/OpenFOAM/run/
```

Sizes travel as `QSplitter.saveState()` / `QWidget.saveGeometry()` blobs (base64 in JSON), which round-trip exactly and stay valid across Qt versions, unlike a list of pixel sizes. Those blobs are not writable by hand, so `splitter_sizes` (plain pixel widths, applied via `setSizes`) is the authoring form; it is only as exact as the `window_size` it was chosen for, which is why both are pinned together.

The camera is `plotter.camera_position` — `(position, focal point, view up)`, which round-trips as three 3-tuples. It has to be applied *after* the last render, because `BlockMeshRenderer.render` ends in `reset_camera()`; hence `apply_block_mesh_view` being callable on its own, and the tool calling it again after the settle delay (the deferred VTK re-initialisation after a terminal-mode switch lands inside that window).

#### Dialogs

A dialog is a top-level X window of its own rather than part of the main window's frame, so `capture_screenshots.py` — which applies a `WindowState` to one `MainWindow` and captures that — cannot reach one. `tools/capture_dialog.py` is the other half:

```bash
DISPLAY=:1 python3 tools/capture_dialog.py --all
DISPLAY=:1 python3 tools/capture_dialog.py log-summary --out /tmp/shots
python3 tools/capture_dialog.py --list
```

Its shots live in a `DIALOG_SHOTS` dict in the module rather than in a JSON spec, because a dialog is built from typed Python arguments and a schema to express those buys nothing at this scale. Everything else follows the rules above and for the same reasons: `--theme` and a forced English language rather than the saved settings, `import -frame` rather than `QWidget.grab()`, and nothing written back to `app_config.json`.

**A shot must not put the capturing user's name in the gallery.** The log summary reproduces the `Case:` line out of the log file itself, so a case run from a home directory prints that path into the image. Hence `DEFAULT_CASE` of `/tmp/OpenFOAM/run/pitzDaily`, and this recipe to produce it — the tutorial is deterministic, so any machine gets the same numbers:

```bash
mkdir -p /tmp/OpenFOAM/run && cp -r "$FOAM_TUTORIALS/incompressible/simpleFoam/pitzDaily" /tmp/OpenFOAM/run/ && cd /tmp/OpenFOAM/run/pitzDaily && blockMesh > log.blockMesh 2>&1 && simpleFoam > log.simpleFoam 2>&1
```

The Plot Results shots (`plot-results`, `data-file-viewer`) and Movie 16 read two runs of pitzDaily, k-epsilon and k-omega SST, with a probe and a sampled line added. `tools/stage_plot_cases.sh` makes them in `/tmp/OpenFOAM/run/plot` in about ten seconds (`--plot-cases` points the capture elsewhere); the data-file window prints its file's full path, which is why they are not under `$HOME` either.

```bash
tools/stage_plot_cases.sh            # [OPENFOAM_DIR] [DEST]; default v2606, /tmp/OpenFOAM/run/plot
```

The same rule applies to any shot added later: check the image for `/home/<name>` before committing it. `find_foam_example.png` predates the rule and happens to satisfy it, having been taken on a machine whose user was called `user`, and showing only the installation path `/usr/lib/openfoam/openfoam2606/...`.

**The case-browser shot cannot be captured over an arbitrary `/tmp`.** Its left pane is a filesystem tree, so it renders the *sibling* directories of every level on the way down — and a busy `/tmp` accumulates directories carrying the user's name (`pytest-of-<user>` among them), any of which lands in the image if the window height happens to reach it. So the shot derives its location from `--case-dir`'s parent rather than pinning one, and `_requires_case_browser` refuses with the recipe when that directory does not hold at least two cases. Check the tree, not just the path bar, before committing a regenerated one. Note also that the Cases *tab* deliberately has no `screenshot_specs.json` entry: where the navigator is pointing lives in `app_config.json` rather than in `WindowState` (see "Case navigation"), so a spec has no way to pin it and the shot would vary with the capturing machine's settings.

Each shot pairs a `requires` with its `build`. `requires` answers "does this machine have what the shot reads?" and raises naming what is missing; keeping it out of `build` means the question can be asked without a `QApplication`, which is what lets the tests cover it. Two shots read something the capture machine has to supply (a run case, an installation); `run-tool` reads the bundled `tutorials/damBreak`, since the restore-`0/` prefix it exists to show only appears for a case with a `0.orig/` — so its inputs travel with a checkout.

The `run-tool` shot hands `RunToolDialog` the warning and prefix text that `ui/mixins/_tools_ops.py` would hand it, copied rather than imported because they are inline literals in a mixin and reaching for them would mean standing up a `MainWindow`. The test suite asserts those strings still appear in that file, so the gallery cannot end up showing a dialog the app never produces.

A shot whose content is not ready when the dialog is constructed gets a `prepare` hook, run after `show()` and handed a `pump(ms)` to turn the event loop with. `find-examples` is the case that needed it: its search runs in a `QThread`, so the shot types the query, starts the search, waits for the results tree to fill (capped — a capture must not hang), then selects one result to populate the preview. That hook drives `FindExamplesDialog` through its private widgets, which is the trade for not adding capture-only accessors to a production dialog; `tests/tools/test_capture_dialog.py` pins the names it reaches for, so a rename fails in the suite rather than halfway through a capture run that needs an X display.

Like `capture_screenshots.py`, this one re-executes itself once per shot (`--_worker`). The reason there is that no shot should inherit stray state from the one before it; here there is a harder one too, since `QApplication` is a singleton and a second shot in the same process cannot have one.

#### Not covered

`tools-menu.png` is a `capture_screenshots.py` shot too, through the spec's `open_menu` field. An open menu is a popup — an override-redirect window of its own, outside the main window's frame — so `import -frame -window` would miss it. A menu shot therefore opens the menu the way a click does (`QMenuBar.setActiveAction`, no input involved) and grabs the *screen*, cropped to the window's frame as Qt's `frameGeometry()` gives it — the window manager's frame extents — which is the same outline every other shot has once its shadow margin is cropped. Not `xwininfo -frame`, which on GNOME reported the client area alone and lost the title bar. It was hand-taken until v1.19.0; the method had been used once before, in a script that was never kept, which is why it is in the tool now.

The specs capture in `light`, never `system`: a system-themed window inherits the capture machine's desktop palette, which is the one thing about a shot that cannot be reproduced elsewhere. The gallery's light images were hand-captured in `system` mode until 2026-07-30, which is why the current ones show FoDE's own blue selected-row fill rather than the desktop accent, and Fusion widgets rather than the desktop style.

**Modules in this area.**

- `ui/window_state.py` — `WindowState/BlockMeshViewState` dataclasses plus `capture_window_state()/apply_window_state()`: the parts of the layout that are a choice rather than a consequence (geometry, splitters, tabs, open file, tree selection, 3-D toggles and camera, plus `minimized_panes` — which panes are minimized and the size each should come back to, the half a splitter blob cannot carry), JSON-serialisable so a state survives between processes; the `strict/lenient` split (`from_dict` + `apply_window_state`'s `strict` flag, `load_saved_state`) exists because its two consumers disagree: a screenshot spec must fail loudly, a restored session must degrade quietly.
- `ui/session_restore.py` — The between-runs wire over `window_state.py`: `save_session()` from `MainWindow.closeEvent` (before the panels are torn down, no auto-save), `restore_session()` from `main.py` after `show()`; layouts stored per feature set via `AppConfigManager.session_key()`, the 3-D camera re-applied on a timer because the case-load renders end in `reset_camera()`, skipped parts reported in the status bar.

### Demo recording

`docs/DEMO_SCRIPTS.md`'s movies are driven and recorded by `tools/demo_driver.py` from the scenes in `tools/demo_specs.json`. It is `capture_screenshots.py`'s sibling and starts where that one does — a scene's `state` is the same `WindowState`, laid over the same kind of `defaults` — and then adds a list of `steps` that drive the window while `ffmpeg` records it.

```bash
python3 tools/demo_driver.py --list                                            # what the spec defines
DISPLAY=:1 python3 tools/demo_driver.py damBreak-end-to-end                    # rehearse: drive it, record nothing
DISPLAY=:1 python3 tools/demo_driver.py damBreak-end-to-end --record out.mp4   # a take
DISPLAY=:1 python3 tools/demo_driver.py damBreak-end-to-end --record --narration need.json  # a take paced to its narration
DISPLAY=:1 python3 tools/demo_driver.py damBreak-end-to-end --stage            # start state, then hand it over
```

`ffmpeg`, `xdotool` and `Xephyr` (`xserver-xephyr`) are required, alongside the X display the screenshot tools need.

**The steps are real X input.** `xdotool` moves the pointer and clicks it, so the app sees ordinary mouse and keyboard events and the recording shows a real cursor moving over real hover states — nothing reaches into the app to fake a click, and the cursor glides between targets on an ease-in-out curve rather than teleporting. A step names a target semantically (a menu item, a tree row by key path, a file row, a button by its label) and it is resolved to a screen point *when the step runs*: a menu item does not exist until the click before it has opened the menu.

**A take runs on a nested display of its own.** Real input goes to whichever window the window manager put on top and wherever focus drifted to; on a desktop in use that is someone's editor, and the take is both unreliable and rude — the failure mode found in testing was a chat window raising itself into the click, and the next step then typing a dictionary value into it. So the driver starts an Xephyr server, runs there, and stops it afterwards. `--on-this-display` opts out for a machine nobody is sitting at. `--stage` never nests, because its whole purpose is to hand the window to a person. A bonus: a nested display has no window manager, so there are no decorations and the recording is the application and nothing else.

**Steps run on a `QTimer` chain, not a nested event loop.** A modal dialog runs an event loop of its own, so a driver that waited by spinning `QEventLoop` would block on the dialog it had just opened, waiting for the step that closes it. Timers fire inside the dialog's loop, so the chain keeps stepping. The same fact bites once more on the way out: `app.quit()` only ends the outermost loop, so a take that stopped with a dialog still up closes it before quitting, or it would hang.

The chain is a queue of *atoms* — resolve, glide, click — and `push` puts them at the **front**, which is what lets an atom schedule work before whatever follows it. That ordering is worth stating because getting it backwards is silent: a click step that pushes its glide and then its click runs the click *first*, at wherever the pointer happened to be, and the take proceeds looking almost right.

**Every take starts from a fresh copy of its case.** A scene names `case_source` and a `workdir`, and the case is copied there unconditionally before the window opens. A take that began from the leftovers of the one before it — a mesh already built, `0/` already set — records something other than what the script says, and a scene that runs `blockMesh` would otherwise litter the repository's `tutorials/`. `terminal_prelude` sources the OpenFOAM environment into the Terminal tab during staging, before recording starts: watching someone set up their shell is not the demo. `clean` is the counterpart for what a *step* creates rather than what the staging copies — a scene that duplicates a case writes a directory neither `case_source` nor `copy_also` names, and finding it there from the last take turns the next step into an "Overwrite?" box. `prepare_case` refuses to clean a path inside the repository. `case_prepare` is for a starting state no bundled case ships in: shell commands run with `bash` in the copied case, after copying and before the window opens, stopping the take at the first that fails — Movie 13 deletes the bundled `Allrun` and runs four tools into their logs this way. Unlike `terminal_prelude` they finish before anything is on screen, so no step depends on their timing.

**And from a fresh `app_config.json`.** `seed_app_config` writes a scratch config into the workdir and points the singleton at it before `MainWindow` is built. Two reasons, and the second is why it runs for every scene. A take must not *write* the recording user's settings: answering "open the duplicated case now?" with Yes saves a new default case directory on the way through, and never closing the window is not enough to prevent it. And a take must not *read* them either — the feature flags, the default case directory and the case library all come from that file, so a movie recorded on one machine would otherwise open somewhere else on the next.

`case_library` builds on it: the named directory becomes the one entry the Case Library offers. It is also assigned to `$FOAM_TUTORIALS`, because `get_case_library_dirs` prepends that variable to the registered list and two entries make the app ask *which* library to browse before it opens the chooser — a dialog whose contents would depend on the recording shell. Pointing the variable at the same directory collapses the pair into one, which is the reason for doing it that way round rather than unsetting the variable: `paraFoam` needs the rest of the OpenFOAM environment intact.

**The nested display costs two things, both handled in the driver.** A dismissed menu leaves its pixels on screen, over anything that does not redraw itself — the 3-D view is immune because VTK repaints it, so what is left is a menu-shaped hole over the editor for as long as it takes something else to draw there. Neither `repaint()` nor `xrefresh` shifts it; a one-pixel resize does, because it invalidates every widget's geometry rather than just its contents, so that is what runs after a step that closed a popup. Separately, takes force Qt's own file dialog (`AA_DontUseNativeDialogs`): the desktop's portal chooser is another process, so none of its widgets are reachable and its keyboard shortcuts vary by desktop — and it opens on the home directory with the user's account name across the top, which a published movie must not show.

**Switching off the native dialog was only half of that.** Qt's own chooser still offers a **Home** shortcut in its sidebar, so a take that opened one printed the recording user's account name into the frame anyway — the same rule broken by a different widget. How much of the name showed depended on the recorder's stored `sidebarWidth`, so one take truncated it to five characters and two others showed it in full: a defect whose severity came from a local config value. `_isolate_qt_settings` points `XDG_CONFIG_HOME` at `<workdir>/config` and `_seed_file_dialog_sidebar` then builds one throwaway `QFileDialog`, sets its sidebar to the take's scratch root, and destroys it. Qt restores that widget state all-or-nothing and ignores a hand-written conf, so the blob has to come from a real dialog — after which *every* later dialog in the process picks it up, the static `getExistingDirectory`/`getOpenFileName` calls included. That is what makes it a rig fix rather than a change to each of the twelve call sites, none of which should lose the native chooser for a real user.

The redirect fixes a second thing it was not aimed at: a take used to read *and write* the recorder's real `~/.config/QtProject.conf`, leaving its own `history`/`lastVisited` behind. `seed_app_config` sandboxes `app_config.json`, but Qt keeps its settings somewhere else entirely, so "a take must not write the recording user's settings" was only half true.

**ParaView gets a profile of its own, and that is the point of keeping the redirect.** It is launched as a child process, so it inherits `XDG_CONFIG_HOME` and reads its settings from the take's scratch directory rather than the recorder's. Left to the recorder's, two things go wrong: the window opens at whatever geometry that profile saved — 1390×749 here, wider than the nested display, so the colour legend is clipped off the right edge of every take — and the `Apply` button moves with the Pipeline Browser's height, which is stored there too. `Apply` moved 80px between two takes on this machine alone. A `point` step cannot miss, so the take runs to completion and records an empty render view under narration claiming the cavity is there. `_seed_paraview_profile` copies `tools/demo_paraview_profile/` in instead; `tools/make_paraview_demo_profile.sh` regenerates it, which is needed when the ParaView version changes, since the settings file is named for the version and another build ignores it. A missing profile is not fatal — the take records ParaView's Getting Started splash, which is a thing to notice in review.

**`$HOME` is still left alone**: redirecting it would drop `Path.home()` from `services/case_fs_ops.py`'s protected paths, on the code path the case browser exercises.

**Geometry is forced at take time rather than stored in that profile**, by the `fit_window` step. ParaView does not write its geometry on the way out under a bare X server — verified while building the profile — and a value that does not survive regeneration is worse than none. The step waits for the window, resizes it, then *checks the size stuck and retries*, because ParaView creates its window before applying its own geometry and a resize landing in that gap is silently undone.

**Dialogs in front of what the movie is about.** A take's nested display has no window manager, so a dialog opens centred over the main window and nothing can drag it aside — which hid the 3-D view Add Function Object's live preview draws into. The `place` step sets the open dialog's geometry from Qt (`"rect": [x, y, w, h]`) and then asks every visible widget to repaint: a window-level repaint alone left the dialog's old buttons as a ghost in the editor's viewport. The `item` target selects a row of the open dialog's tree or list by its text (exact, else a unique substring; a childless row wins when a category shares its entry's name, as Add Function Object's `probes`/`probes` do), because those rows are data read from an installation. And `type` sends a newline as Return: `xdotool type` dropped it, and a list of probe points ran together onto one line — which FoDE's form then refused, so the take ended with the dialog still open. The spec test holds only colon-ending `field` labels to the UI-literal check, since Add Function Object labels its rows with a template's keys.

**Measure ParaView's coordinates from a recorded frame, never from a ParaView you started by hand.** A hand-started one here carried an extra toolbar item and sat 32px to the right, which was enough to turn the Last Frame click into Loop — and the take still finished, still looked plausible, and simply never advanced the time. Two of the three wrong coordinates in this scene came from trusting a standalone probe.

**A take cannot hang.** Anything a step raises ends it — with the message, and a screenshot of what was on screen, which is what a target lost to a renamed menu item looks like from the outside. A watchdog ends one that has stopped for any other reason, because a stuck take holds the display and reports nothing.

Two smaller things, both found the hard way. `xdotool mousemove --sync` waits for a motion event that a move to the pointer's *current* position never generates, and blocks for seconds — easing rounds several ticks of a slow stretch to the same pixel, so a glide must skip the moves that would not move anything. And a step's mouse button is `with`, not `button`, because `button` is already a target: the name of the push button to click.

Everything the screenshot tools do to stay out of the user's way applies here unchanged — the theme comes from the spec rather than the saved setting, the language is forced to English, the window is never closed so `closeEvent` never writes `app_config.json`, and the process ends in `os._exit` because VTK's teardown can abort after a clean `shutdown()`.

**A closed window leaves its pixels behind on a bare X server**, and `_clear_closed_popup` scrubs them with a one-pixel resize after any step that closed a menu, a modal dialog or a visible non-modal dialog — the last was missing until Movie 17, whose closed Review Steps window stayed painted over the Terminal tab.

**A non-modal window is never the active one on the nested display**, there being no window manager to activate it, so `button`/`field`/`item` (which search the modal dialog or the active window) would look in the main window behind Plot Results. A step names its window with `"in"` instead — an attribute path from `MainWindow`, as `widget` takes, where a number indexes a list (`_plot_results_dialog._viewers.0`, the first data-file window). Three more target forms came with Movie 16: `"check": true` on an `item` clicks the row's checkbox rather than its text, which only selects it; an `item` given as a list (`["pitzDaily-kEpsilon", "probes/U"]`) names a tree row through its ancestors, for a row whose text repeats under every case; and `"legend"` (the plot window's path) is the centre of the matplotlib legend, converted from matplotlib's bottom-left device pixels, for a `drag` to grab. The same missing activation hid Qt's tooltips, which Qt shows only in the active window — `PlotResultsDialog` sets `WA_AlwaysShowToolTips`, which is right for a user too, since the window usually sits beside an active main window.

**Takes can run on a private Xvfb** instead of the recorder's desktop: `Xvfb :91 -screen 0 1280x800x24 &`, then `DISPLAY=:91 … --on-this-display`. Nothing else is on that display, so there is nothing for real input to land in by mistake, and nothing appears on the desktop at all. Movie 16 was recorded that way.

**One scene drives an application that is not ours.** `cavity-full-workflow` ends in ParaView, which resolves nothing semantically, so its clicks are `point` steps — pixel coordinates read off a rehearsal screenshot. They hold only because a take runs on a display of a known size with no window manager, so ParaView opens at the origin at 1280×800 every time.

**Not all of them are pinned by the display, though, which is the trap.** The `Apply` button's *y* follows the height of ParaView's Pipeline Browser, and that is stored in the recording user's own ParaView profile — so it drifts whenever that profile changes, independently of the window size. The symptom is silent: a `point` step cannot miss, it just clicks whatever is at those coordinates, so the take runs to completion and records an empty render view with the narration still claiming the cavity is there. Re-measure Apply from a rehearsal frame before trusting a retake, and *look at the ParaView frames* rather than the exit code.

Relatedly, ParaView on this nested display sometimes dies with a `SIGSEGV` in `QOpenGLContext::makeCurrent` during teardown, after the last frame is captured — noisy in the terminal, harmless to the recording, and worth recognising rather than re-recording over. That scene also needs an OpenFOAM-sourced shell (`_on_open_paraview_clicked` falls back to a bare `paraview` with no case loaded when `paraFoam` is not on `PATH`) and `LIBGL_ALWAYS_SOFTWARE=1`; both are covered in the Recording section of [docs/DEMO_SCRIPTS.md](docs/DEMO_SCRIPTS.md).

## Test coverage notes

One line per test file, grouped by directory. Keep this in sync when adding or removing a test file — it's the thing that drifted silently before. Each bullet stays at one or two sentences; a test's docstring carries the rationale, so it is not repeated here.

**`tests/` (top level)**
- `test_config_isolation.py` — the autouse `temp_config` fixture keeps every test away from the repository's `app_config.json`: the config singleton and `$FODE_CONFIG` point at a throwaway file, and saving lands there.
- `test_docs.py` — the manuals' mechanical consistency: every section in the contents, every `#anchor` link resolving, the `_ja` mirrors keeping the same headings, every test file named in these notes, every source module named in the Project structure tree (and none that is gone), the README's movie count matching `docs/DEMO_SCRIPTS.md`, and no runs of blank lines; the release notes are held to the mirror and blank-line checks too.
- `test_i18n.py` — `i18n/ja.py`'s `TRANSLATIONS` has no duplicate keys, every `tr()` call under `ui/` has a `ja.py` entry or is in a measured, shrink-only untranslated allowlist, and the allowlist has no stale entries.
- `test_lint.py` — runs ruff and mypy as tests, plus the two test-hygiene guards; see [Linting and type-checking](#linting-and-type-checking).
- `test_main_ui_scale.py` — `main._apply_ui_scale`: the UI Scale setting is written as `QT_SCALE_FACTOR` before the `QApplication` exists; a config value yields to the environment, `--ui-scale` overrides it, and 100% sets nothing.
- `test_main_windows_terminal.py` — `main._default_windows_to_no_terminal`: a plain launch on Windows leaves the terminal out (cmd.exe used to be sent `cd` with Unix quoting on every case open), a feature mapping from an explicit `--variant` is respected, and other platforms are untouched.
- `test_version.py` — `_version.get_version()` formatting: on the release commit, ahead of the tag, dirty tree, bare hash, the no-git fallback, and another version's tag (an older one in a clone that skipped tags, or one on the same commit) showing `__version__` with the hash only.

**`tests/foam/`**
- `test_block_mesh_extractor.py` — `extract_block_mesh_data` output: boundary face extraction (including the regression where a `#include` among the patches cost `outlet` its name and faces, and a boundary with no closing `;` reaching the viewer through the one path), hex extraction from a `blocks` list holding an `#include` and from a list the lookahead rejects into `raw_list`, `default_faces` (fully-claimed boundary → empty, unassigned exterior faces collected, claim matching in any vertex rotation, shared inter-block faces excluded), and more.
- `test_boundary_patch.py` — `find_rename_targets()`: detection of `boundary_entry` nodes in `blockMeshDict`, `dictionary` patch nodes in `boundaryField` blocks, absence of false positives for unrelated dictionaries, empty-input edge cases.
- `test_diff.py` — `diff_trees`/`diff_trees_reverse`: identical trees, changed values, keys only in one tree, nested dictionaries, anonymous node skipping, `field_value_block` entries, symmetry between the two functions.
- `test_gzip_files.py` — `read_foam_file`/`write_foam_file` with gzip: decompressed by content, not name; CRLF read like a plain file; a damaged archive raises `OSError`; written compressed by name or by `compress=`; a large compressed dictionary is not taken for a log.
- `test_lexer.py` — `foam.lexer.OpenFoamLexer`'s `//` handling: a double-slash inside a quoted string is not a comment, one after whitespace starts `LINE_COMMENT` without swallowing the preceding word, and a standalone `//` line is a comment from its first token. Also `${…}` braced macro references: the whole reference is one WORD (with a scope path, and with nested braces balanced), the tokens after it are unaffected, and more. Also `#{ … #}` as one `VERBATIM` token (C++ braces, `;`, quotes and `//` inside), ending at the first `#}`, unterminated running to the end, and not read inside a string or comment.
- `test_parser_block_mesh_dict.py` — `boundary_block`/`boundary_entry` structured parsing (patch count/names/types/faces), round-trip writing; inline `//` and `/* */` comments between a patch name and its brace and inside `vertices` not corrupting node types; a `#include` standing among the patches becoming a `directive_entry` child instead of failing the whole block (no parse errors, patch names intact, byte-identical round-trip); a list with no `;` after its `)` still structured, written back unchanged, and gaining its `;` when edited; and more.
- `test_parser_control_dict.py` — `controlDict` parsing: FoamFile header, int/scalar/word values, `#directives`, `functions` sub-dicts, and parser-failure fallback to an empty root.
- `test_parser_fv_schemes.py` — `fvSchemes` parsing: compound values, `ddtSchemes`/`divSchemes`/`interpolationSchemes`/`snGradSchemes` blocks, presence of all top-level blocks, round-trip writing, and a stray `;` closing a dictionary (`divSchemes { … };`) becoming its own node without being counted as a parse error.
- `test_parser_fv_solution.py` — `fvSolution` parsing: macro and regex-pattern solver keys, the `PIMPLE` block, solver `tolerance`/`smoother` entries, round-trip writing.
- `test_parser_block_list.py` — `blockMeshDict`'s `blocks ( … );` explosion: a pure `hex` list parses to `block_list`/`block_entry` with anonymous, one-line entries; the lookahead keeps an empty list, a plain macro word list, a directive-only list, and a non-`hex` leading shape (`hex2D`, `prism`) on the ordinary `raw_list` path, and more.
- `test_parser_named_dict_list.py` — the optional named-dict-list syntax: `sets`/`surfaces` parenthesised lists of named dicts parse to `named_dict_list`/`named_dict_entry` (top-level and nested in a function-object dict), the lookahead keeps plain word/string lists (`sets (setA setB);`) and empty lists on the ordinary value path, unmodified round-trip is byte-identical, and a modified entry's siblings keep their names.
- `test_parser_region_properties.py` — the `regions` key, which two unrelated dictionaries both claim: `setFieldsDict`'s named dicts still parse to `region_block`/`region_entry`, while `constant/regionProperties`'s list of name/word-list pairs falls through to `raw_list` instead of the two nameless `unknown_raw_entry` nodes it used to produce, with no parse errors and a byte-identical round trip both ways. Both bundled tutorial files are checked directly, and more.
- `test_parser_create_patch_dict.py` — createPatchDict's `patches ( { … } … )` parsing to `action_list`/`action_entry`, while a word list (top level or inside an entry), an empty list and a dictionary of named entries keep their old shapes; byte-identical round trip of the list form and of the real propeller tutorial, and an edit to one entry leaving its neighbours and comments alone.
- `test_parser_set_fields_dict.py` — `setFieldsDict` parsing: `defaultFieldValues`/`regions` field-value entries (including vector values), `box_pair` parsing, round-trip writing after an edit.
- `test_parser_topo_set_dict.py` — `action_list`/`action_entry` structured parsing: node type, entry count, named child values, `box_pair` coordinates, source-less entries, round-trip writing, positional diff detection via `_diff_action_list`.
- `test_parser_verbatim.py` — `#{ … #}` blocks: a `coded` function object's `codeExecute` becomes one `code` node with its lines and `//` comment intact and the entries after it still parsed, the untouched file writes back unchanged, a sibling edit and a regenerated `code` node keep the text, `#eval #{ … #}` and a `#codeStream { code #{ … #}; }` value, and the tree showing it on one line, not editable.
- `test_snappy_hex_mesh_extractor.py` — `extract_snappy_hex_mesh_data`: `geometry` box/sphere (scalar and vector/ellipsoid radius)/cylinder/cone extraction; `name` override resolution (`geom.stl { name geom; }`); `triSurfaceMesh`/`distributedTriSurfaceMesh` file resolution against `constant/triSurface/` (explicit `file` child, implicit filename-as-key, missing file), and more.
- `test_source_lines.py` — `source_line`/`source_end_line` population for all node types.
- `test_source_spans.py` — `foam/source_spans.py`: parse lines as spans; after a deletion or an addition the spans follow the written text while the nodes' own lines stay untouched; a commented-out entry gets none and does not shift the rest; a changed value type still pairs; None for a text too long or unparseable; `deepest_at` (innermost entry, the enclosing one between entries, none off every entry, into a boundary list).
- `test_adopt.py` — `foam/adopt.plan_adoption`: an existing entry to overwrite, missing enclosing dictionaries named outermost first, a non-dictionary on the path refused, a nameless entry matched by content, and the plan changing nothing.
- `test_comment_toggle.py` — `foam/comment_toggle.py`: every non-blank line commented, `uncomment` its inverse with indentation kept, the commented node read by the parser as nothing, and only a comment-only raw entry counting as commented out.
- `test_topo_set_extractor.py` — `extract_topo_set_data`: plain typed values for all three geometry types (box, sphere, cylinder), `$var` resolution in vectors and scalars, `#eval{...}` inside `raw_list`, chained var/eval resolution, unresolvable-variable skipping, all face/point source variants.
- `test_include_resolver.py` — `parse_include_directive`/`resolve_include`: the five directive kinds, optional (`#sinclude`/`#includeIfPresent`) marking, trailing `;`/comment/quote stripping, `#includeFunc mag(U)` reducing to the base name, C++-header rejection by suffix and by whole-token angle bracket (with `<constant>/…` deliberately surviving), `<case>`/`<system>`/`<constant>`/`<etc>` and `$VAR` expansion, including-file-dir-before-case-dir ordering, and more.
- `test_sampling_extractor.py` — `extract_sampling_data`: probes in a `functions {}` block, dict-form `sets {}` line/cloud members and the parenthesised list form (in a functions {} block and at file root, sampleDict-style), `plane`/`cuttingPlane`/`patch` surface members, root-level `singleGraph`-style `start`/`end`, standalone `sample`/`probes` files, `$var` resolution, and more.
- `test_extrude_model.py` — `foam/extrude_model.py`: each layout read as written by its releases (F12/OpenCFD wedge, OpenCFD `point`, F13 word and dictionary forms, F14 layered), the cross-release breaks (F12 `sectorCoeffs` on 13 as one rename, F13 `wedgeCoeffs` on 12, OpenCFD `point` on Foundation, a dictionary form before 13, F14's layers misplaced or missing), single-layer models, `radial`/`sphericalRadial`, an unknown model, stale Coeffs beside top-level settings, and the corpus test: every tutorial `extrudeMeshDict` of seven trees read cleanly under its own release.
- `test_extrude_preview.py` — `foam/extrude_preview.py`: linearNormal outward from the block (front and back), `flipNormals`, `linearDirection`, regex `sourcePatches`, a missing patch; the wedge symmetric about the patch, a layered sector starting at it, OpenCFD `point`, the axis without a patch; a sibling `sourceCase`, a variable path not guessed, a snappy source, a mesh moved before extrusion (and after, which does not count), an unsaved blockMeshDict, a surface through its `.gz` sibling; models not drawn, settings unread, a release that cannot read it, the layout guessed without an installation, `linearRadial`, no arrow from a ring; and three tutorials against the bounds of the real `extrudeMesh` result.
- `test_related_mesh.py` — `foam/related_mesh.py`: blocks and only the `overset` patches' faces, scaled vertices, a block naming a missing vertex left out, nothing to draw, the empty `source_file`; reading a case's `blockMeshDict` with variables and an `#include` resolved, a case without one, an unparseable or oversized file, and the bundled floatingBody pair.
- `test_set_fields_extractor.py` — `extract_set_fields_data`: box/sphere/cylinder region extraction (entry name as source type), the `fieldValues` label summary (scalar and vector values), non-geometric source classification (`zoneToCell`), `$var` resolution, and the unresolvable-geometric-source case.
- `test_topo_set_shapes_tutorial.py` — `extract_topo_set_data` against the bundled `tutorials/topoSetShapes` case: every geometry source is extracted and all shapes lie within the domain.
- `test_sampling_shapes_tutorial.py` — the same for `tutorials/samplingShapes` and `extract_sampling_data`: probes read out of a `controlDict` `functions {}` block with a non-sampling function object beside them ignored entirely, both member-list syntaxes (`sets { … }` and `surfaces ( … );`), a cloud carrying points rather than a span, both plane spellings, a `patch` surface listed as non-geometric, and more.
- `test_tree_utils.py` — direct `tree_utils` resolver contracts (the extractor tests only exercise them indirectly): `find_child`/`find_child_any` alias precedence, `expand_evals`, `resolve_scalar` (scalar/int/macro/`${…}`/`#eval`), `resolve_vector` arity/numeric guards, `resolve_point_list`, the sphere/cylinder/cone resolvers with their opt-in flags, and `resolve_box_geometry` (min/max vs `box` pair vs multi-`boxes` precedence and flag gating).
- `test_utils.py` — `is_large_non_foam_file`: small files never flagged regardless of header, large files with a `FoamFile` token in the first 512 bytes not flagged, large files without it flagged, missing files return `(False, 0)`, a header preceded by a comment is still detected.
- `test_utils_file_format.py` — `write_foam_file`/`disk_text_format`/`is_binary_foam_file`: an unedited Shift-JIS, Latin-1, CRLF or UTF-8 file is written back byte for byte (also inside gzip), an edit to a CRLF file keeps CRLF, text the old encoding cannot hold falls back to UTF-8, a new file takes the format of `like=`; a save keeps the inode and mode and leaves no temporary file, a write that cannot start leaves the file untouched, a failed rewrite is completed from the temporary copy, a symlink is written through; binary detection needs raw bytes under a `format binary` header (also in gzip) and not the header alone.
- `test_value_parse.py` — `parse_parenthesized_numbers`/`parse_text_for_node_type`/`set_node_value` directly (no Qt): int accept/reject and its promotion to scalar on a float-looking string, scalar accept/reject, vector/int_list/scalar_list/box_pair accept/reject, raw_list paren-stripping, bool case-insensitive accept/reject, word/string/macro/compound pass-through, an unsupported node_type rejected, and more.
- `test_include_expand.py` — `expand_includes`: the top-level splice and its document order (a later definition shadowing an earlier one), the included `FoamFile` header being dropped, the original tree left unmutated, a file with no includes getting its *own root object* back, an include inside a dictionary, transitive expansion and the depth cap, a missing include left in place and reported while a missing `#sinclude` is not, and more.
- `test_var_resolver.py` — `build_var_map`, `substitute_vars`, `eval_foam_expr`: scalar/int seeding, macro chains, `#eval` expressions, negated-macro word nodes, unresolvable vars staying absent, `skip_keys` exclusion, dictionary node non-collection. Also `eval_foam_expr`'s function table — `round`/`floor`/`ceil`/`sqrt`/`min`/`max`/`mag`/`pow`/`abs`/`degToRad`/`radToDeg`/`pi` and `**` — against the rejection set that keeps the AST walk honest: an unresolved `$var`, `__import__`, `open`, `().__class__`, a subscript, an undefined name and a string literal. Also the verbatim `#eval #{ … #}` spelling beside `#eval{ … }`, and the scoped names (`$!dict/key`, `$/dict/key`, `$dict/key`) seeded from literal numbers only.
- `test_variants.py` — `foam/variants.py`: `variant_base` needs a separator and an agreeing `FoamFile` `object` (the longest base wins, a sibling-included fragment is refused), and the header memo follows the file's own stat.
- `test_writer_roundtrip.py` — `write_root`/`write_node` broadly: unmodified nodes reproduced via `raw_text`, modified word/int/scalar/vector nodes regenerated, directive/unknown-raw/macro entries preserved, nested dictionaries, blank-line runs preserved verbatim, `field_value_block`/`region_block` round-tripping (including a field value edited inside a region), and more.
- `test_writer_closing_comments.py` — a regenerated block keeps the comments no entry owns: those before its closing brace (in the edited dictionary and each enclosing one, and in a parenthesised list of dictionaries), a comment between a patch name and its brace, a comment in an empty dictionary that gains an entry; whitespace alone before the brace is not kept.
- `test_writer_key_gap.py` — a regenerated simple entry keeps its value column: an edited value, a renamed key (shorter, and longer than the column), keys holding parentheses or spaces, a tab or line break kept as written, one space for an entry added in the tree.
- `_parser_helpers.py` — not a test: the `find_child` the `test_parser_*.py` grammar tests share, a module rather than a fixture because it is called 65 times and a fixture would add a parameter to every one of those tests.

**`tests/model/`**
- `test_bool_nonuniform.py` — `bool`/`nonuniform_list` parsing and round-tripping, `FoamTreeModel` bool editing (case-insensitive, rejection signal), `nonuniform_list` display/non-editability, parser error collection for bad entries.
- `test_boundary_model.py` — `extract_boundary()` and `BoundaryModel`: loading, field updates, per-directory boundary sets, `_is_in_dir` multi-level matching, model clearing.
- `test_case_tree_model.py` — `CaseTreeModel`: lazy population through `canFetchMore`/`fetchMore`, directories only, case-insensitive order; the do-not-descend-into-a-case rule and the `set_descend_override` escape hatch both ways; the `CASE_MARKER` display prefix, `ENTRY_ROLE`, `FontRole` bold tracking the open case, and the injected-vs-default tooltip; `index_for_path`/`path_for_index`/`parent` round trips including the root and an outside-root path, and more.
- `test_file_list_model.py` — `FileListModel`: loading, sorted groups, dirty-state and diff-state per item, extra-files handling, clearing.
- `test_tree_model.py` — `set_diff(reverse=True)`: remaps `"only_here"` to `"only_in_ref"`, leaves `"changed"` unchanged, returns the light-green `BackgroundRole` colour, includes `"only in reference case"` in the tooltip. `FoamNode` carries `__hash__ = object.__hash__` so instances can be used as dict keys in the diff map.

**`tests/ui/`**
- `test_app_state.py` — `ui/app_state.py`'s `AppState` defaults: `diff` is a `DiffState`, the scalar fields start empty, the mutable fields are writable, and two instances do not share a `parsed_roots` — the mistake a plain class attribute would make.
- `test_apply_comparison_value.py` — `_apply_comparison_value` ("Use this value"): creating missing parent dictionaries when adopting a nested entry (e.g. `functions/forces1/rhoInf` into a case without `functions {}`), appending unnamed `#includeFunc` directives by content into an existing block without overwriting it, skipping an identical directive instead of duplicating it, the plain named-value overwrite path, and more.
- `test_block_mesh_panel_fonts.py` — the panel's two secondary labels (the hint line and the `⚙ Variable-based` badge) sizing from the desktop font at 9, 11 and 16 pt. Both used to pin `font-size: 11px` in their stylesheet, which stayed 11 px however large the desktop font was set — see "Font sizes and display scaling" below.
- `test_block_mesh_panel_load_stl.py` — the `STL ▾` menu's loaded surfaces: multi-file selection in one `getOpenFileNames` invocation, an unreadable file leaving the readable ones loaded (one warning naming the failures), a cancelled dialog as a no-op; then the per-file rows — one row and one palette colour per file (first is `lightgray`), individual hide vs. unload, and more.
- `test_block_mesh_panel_sampling_select.py` — the `sample ▾` per-shape visibility menu: population from a controlDict `functions {}` block (rows tagged with the source basename), individual/master toggling, greyed-out non-geometric entries, the multi-file union (controlDict + system/sample) with per-file replacement on reload, two dicts sharing a basename in different directories staying separate (`_sampling_by_file` is keyed by full path, labelled by basename), and more.
- `test_block_mesh_panel_save_image.py` — the **Save Image…** action: it starts disabled (the plotter is built lazily on the first `showEvent`, so there is nothing to capture yet) and `shutdown()` disables it again; the toolbar button and the View-menu item are one `QAction`, not two; the chosen path reaches `screenshot()` verbatim, and `_view_image_export.writable_image_path` corrects one pyvista would reject — `.JPG` lowered, and more.
- `test_block_mesh_panel_set_fields_select.py` — the `setFields ▾` per-shape visibility menu: population from the bundled damBreak tutorial's `setFieldsDict` (rows labelled with the `fieldValues` summary), individual/master toggling, greyed-out non-geometric sources, inclusion in STL export, and clearing on reload.
- `test_block_mesh_panel_snappy_select.py` — the `snappyHexMesh ▾` per-shape visibility menu: population, individual/master toggling, the surface/region/geometry category-colour legend, greyed-out non-geometric sources, `locationInMesh`/`locationsInMesh` keep-point toggles.
- `test_block_mesh_panel_start_failure.py` — a stand-in `QtInteractor` that re-enters `init_plotter` from its constructor (pyvistaqt 0.13's window recreation) yields one interactor, not a nested second; one that raises leaves the reason in the panel, Save Image off, and no retry.
- `test_block_mesh_panel_topo_select.py` — the `topoSet ▾` per-shape visibility menu: population, individual/master toggling, Show all/Hide all, the action-colour legend, the "Non-geometric sources (N)" submenu of greyed-out entries, and the exclusion of point/plane shapes from STL export.
- `test_boundary_view_cell_label.py` — the boundary table's cell text: a `nonuniform List` is summarised by its count, any other long value cut with `…`.
- `test_file_list_variants.py` — a suffixed variant row is listed dimmed, with the read-only-when-named tooltip.
- `test_gzip_files_ui.py` — a compressed field in the app: opens as text and parses, and Ctrl+S, Save Case and Create Backup keep it gzip; an unchanged compressed file is not reported as changed on disk.
- `test_outside_changes.py` — files changed outside FoDE: Save File and Save Case ask before overwriting a changed or deleted file, a buffer built from a parse is guarded too, Reload File from Disk (`F5`, Case menu) brings the outside version in, and a case switch drops the stamps.
- `test_shape_mesh.py` — `ui/panels/shape_mesh.py`'s Qt-free geometry: `make_shape_mesh` generation for cones (true and frustum), hollow annuli, `rotatedBoxToCell`, sphere (scalar radius and vector-radius ellipsoid), and `stl_path` mesh loading (present and missing file, plus a gzip-compressed `.stl.gz` file via `read_surface_mesh`); `read_surface_mesh` plain-file passthrough, and more.
- `test_block_mesh_renderer_colors.py` — what stayed behind in `block_mesh_renderer.py` when its Qt-free geometry moved to `shape_mesh.py`: `_ACTION_COLORS`'s `subtract`/`delete` alias and `remove`'s deliberate absence, plus the same AST-walk ASCII check applied to `block_mesh_renderer.py` itself, since that font drew the Dimensions bounds readout's `→` as nothing at all.
- `test_translatable_strings.py` — an AST walk over `ui/**/*.py` (excluding `block_mesh_renderer.py`/`shape_mesh.py`, see "Internationalisation (i18n)" below) asserting every string literal reaching a fixed set of Qt display sinks (`QLabel`/`QPushButton`/.../`setText`/`setToolTip`/.../`QMessageBox.warning`/`QInputDialog.getText`, ...) goes through `tr()`; an f-string counts too, and more.
- `test_block_mesh_selected_block.py` — the tree → 3-D block highlight: no block highlighted initially, `set_selected_block` reaching `RenderSettings.selected_block`, clearing it, a new mesh dropping it; `_highlight_selected_block` forwarding a `block_entry` row index and clearing on any other row; and `_render_selected_block` drawing nothing for `None` or an out-of-range index (proved by passing a `None` plotter, which any `add_mesh` call would blow up on).
- `test_bm_side_by_side_multi_dict.py` — the `⊞` side-by-side corner button (`_update_bm_side_by_side_btn`): enabled for `blockMeshDict`, `topoSetDict`, `snappyHexMeshDict`, and `controlDict` (sampling overlay); disabled for an unrelated dict (e.g. `fvSchemes`). Also asserts the tree/BlockMesh splitter panes are non-collapsible and the panel keeps its 150-px minimum width.
- `test_flow_layout.py` — `FlowLayout` (ui/widgets/flow_layout.py): minimum width equals the widest single item, `heightForWidth` wrapping when narrowed, item order/positions after a wrap, and `takeAt` bookkeeping.
- `test_case_containment.py` — writes stay inside the case, through the real window: linked files, files under a linked directory and climbing includes are read-only; Save and Save Case refuse them at write time too (a link changed after the list loaded included) and keep them dirty; New File, Backup, Delete, Clean Backups, Delete/Duplicate Directory and Copy into Case leave `outside/` untouched; Duplicate Case and Save As in both copy modes never copy outside contents or write a buffer through a link; an overlapping destination is refused before anything is removed; Save As keeps the original case open when an edit was not carried over, carries an include spelled with `..`, and does not fold `..` after a link; the checks repeated after a prompt (Save, case overwrite, Duplicate Directory); a failed link replacement leaves the link and no temp file, and one retargeted during the question is not replaced; two unsaved buffers that are one file are written by neither Save Case nor Save As; with the case folder replaced on disk, Save, Save Case and New File write nothing and say why, until the case is reloaded, and Reset File List and Add files neither touch the new folder nor reload; Save As stops two buffers that are one file in the new case.
- `test_case_ops.py` — opening, reloading, duplicating and saving-as a whole case (16% covered to 66%). The destructive half first: `_confirm_and_remove_existing_dir` runs `shutil.rmtree` on a directory the user named, and `save_as_new_case` writes every dirty editor buffer into the copy.
- `test_file_mgmt_ops.py` — the whole of `ui/mixins/_file_mgmt_ops.py` (28% covered to 80%), starting with backup, delete-file and delete-directory: the operations that remove things from disk. Pins two rules that are invisible at the call site and easy to lose in a refactor: `_on_delete_dir_requested` refuses `0/` unless `0.orig/` exists (a solver run's only copy of the initial conditions), and **Backup & Delete** aborts the delete when the backup fails, and more.
- `test_boundary_ops.py` — `ui/mixins/_boundary_ops.py`'s cross-file operations, which write several field files from one click: delete-from-all, add-to-all, and the single-file edit/create/paste/delete behind the table's context menu. Two assertions here were written twice: counting patches through `extract_boundary` cannot see a duplicate (it returns a dict keyed by patch name), and the "affected files" set is observable *only* in the confirmation text, and more.
- `test_boundary_view_copy.py` — `BoundaryViewPanel._table_data()` and Copy Table: Markdown export, and both CSV actions (flattened and multi-line).
- `test_case_switch_clears_block_mesh_panel.py` — `_load_case_dir()` fully resets `BlockMeshPanel` state via `clear()` (not just the `_topo_shapes`/`_snappy_shapes` lists) when switching to a different case: per-shape menu actions, `non_geometric` lists, `locationInMesh`/`locationsInMesh` markers, and the `Export Shapes as STL…` action's enabled state all clear.
- `test_code_editor.py` — `CodeEditor` fold-map computation, collapse/expand toggling, automatic folding of the `FoamFile { … }` header and the top-of-file comment banner on load.
- `test_code_editor_zoom.py` — the editor's zoom half of `ui/widgets/code_editor.py`: `Ctrl` `+`/`-`/`0` and `Ctrl+wheel`, the offset-in-points model (so a persisted zoom keeps its meaning on a machine with a different application font), and the `ZOOM_MAX_POINT_SIZE` clamp.
- `test_comparison_tree_panel.py` — `ComparisonTreePanel`: `load` sets the header label, populates the proxy, collapses the FoamFile node, re-applies Type column visibility; `clear` resets model and header; `set_type_column_visible` hides/shows the Type column and persists across `load` calls; `use_value_requested` signal is connectable.
- `test_detail_panel_fit.py` — the Detail pane's own wrapped-label clipping fix (see "Repeated fitting: the Detail pane" under "Font sizes and display scaling" below): `_choice_hint_label` reaching the bottom of the scroll area's reachable range at three font sizes, every wrapped label on the normal page getting the height it needs, and narrowing after populate (exercising `resizeEvent`'s own re-fit, not just the populate-time one).
- `test_dialog_fonts.py` — the About and Resources dialogs' labels sizing from the desktop font at 9, 11 and 16 pt. Six of them used to pin a `font-size` in pixels (16, 12, 12, 12, 13, 13), which ignored the desktop font entirely — the same fault as `test_block_mesh_panel_fonts.py` above.
- `test_current_text.py` — `_current_text`'s precedence (editor for the open file, then buffer, parse cache, disk; `fallback=False` stopping after the buffer; a differently spelled path to the open file still matching) and `_dirty_paths` (read-only excluded, the open file counted through `text_dirty`).
- `test_dialog_label_fit.py` — `ui/label_fit.py`: both dialogs built at 9, 11 and 16 pt, asserting no wrapped label is allocated less than its text needs. Both are a fixed width full of wrapped labels, and a wrapped `QLabel`'s `sizeHint` is measured at a width Qt guesses rather than the one it gets — optimistically enough to cut the last lines off the About dialog's acknowledgements and the second paragraph off both disclaimer boxes, and more.
- `test_diff_state_reset_on_case_change.py` — `_reset_diff_for_case_dir` regression: opening a different case clears the active comparison (diff state, bar, panel, parse cache); reloading the same case keeps it armed; no-op without an active comparison.
- `test_drag_drop_open_case.py` — `MainWindow` drag-and-drop case opening: `dragEnterEvent`, `dropEvent`, and the `eventFilter` that makes every child widget a valid drop target.
- `test_duplicate_case.py` — case duplication: what gets copied in "all files" vs. "app-visible files only" mode, destination creation, extra files configured for the case are copied too.
- `test_editor_panel.py` — `EditorPanel`'s `user_text_changed` gating: not emitted by the programmatic paths (`set_text()`, `reload_highlighting()` — `QSyntaxHighlighter.rehighlight()` fires `textChanged` even though only formatting changed, which used to mark the file dirty after Generate OpenFOAM Keywords), emitted by direct document edits.
- `test_export_stl_action_state.py` — the `STL ▾` menu's "Export Shapes as STL…" action (`_export_stl_act`): disabled by default, enabled after `update_topo_set`/`update_snappy_hex_mesh` loads geometric shapes, disabled again after `clear()` or reloading an empty dict.
- `test_elided_label.py` — `ui/widgets/elided_label.py`: next to no minimum width with the whole text on the tooltip, the text shortened in the middle to the width given, and the comparison banner not widening the window for a reference case in a deep folder.
- `test_export_stl_dialog.py` — `ExportStlDialog`: row count and labelling for combined topoSet+snappyHexMesh shapes, default checked state mirrors the passed-in visibility sets, Select All/Deselect All, writing one `.stl` per checked shape (round-tripped via `pyvista.read()`), filename de-duplication on label collision, skipping (not raising on) degenerate geometry, and `_safe_filename` sanitization.
- `test_file_list_panel.py` — the context menus built through `_build_context_menu` (each file-row action emitting its signal, extra-file-only Remove, the Show-in-3-D-view-as checks, a read-only row offering only Copy into case, header New/Add, the 0/ ↔ 0.orig duplicate/delete rules, no menu without a case); the diff filter: `set_diff_filter_enabled` shows/hides and unchecks the checkbox; the filter hides zero-diff file items while always showing headers, and more.
- `test_case_browser_dialog.py` — `CaseBrowserDialog`: non-modal window modality, the two panes sharing one model, tree-click navigation and list double-click (a case opens, a folder descends), action-row enablement per selection kind, and a second view over the same navigator moving with it.
- `test_case_browser_state.py` — the integration rules: an operation on an *ancestor* of the open case refused with no modal shown at all, renaming the open case reloading it at the new path with the watcher repointed, deleting it closing the case and clearing the path-keyed state, foamMonitor stopped *before* the removal, `.foam-editor-files.json` surviving a move because its paths are case-relative, and `_close_case()` clearing each field it owns.
- `test_allrun_ui.py` — Allrun Steps: words for every state, suspicion and note; the window's rows, selection, buttons and signals; the main window sending a step (with `-o`), Check Case errors in a solver step's confirmation, Open Log, and the action following the case.
- `test_allrun_group_ui.py` — Allrun Steps' group view: rows with their case and their own state, the summary, only the open case's steps runnable and their logs openable, Open This Case naming the row's case, the picker offering both scripts and reporting the choice, the selection kept over a refresh; in a window, a case with its own Allrun opening on it and offering the group, a mesh case without one opening on the group, a lone case offered none, a step of the open case sent to the terminal, another case's never, and Open This Case switching with the window following.
- `test_allrun_create_ui.py` — Create Allrun from Logs: words for every mark, skip and note; the dialog's preview following ticks and order (and the kept-mesh Allclean), an existing Allclean respected, Create off with nothing ticked, the step view's button, the main window writing and opening the scripts, never replacing an Allrun, and the action following the case; the Allrun-parallel box (rows added and removed, the tabs, ticked after a parallel run, off when a script exists, Create off without a ticked solver), Add Command… and Remove, the main window writing all four scripts, the step window's Script picker surviving a refresh, and Run Allrun Script asking only with both scripts.
- `test_case_check_ui.py` — Check Case: every finding and skip code has a sentence, the dialog's list, detail line and `open_requested`, the menu action following the case, an unsaved edit counting, a finding opening its file at the line, and Run Solver listing (and capping) the findings.
- `test_case_nav_panel.py` — `CaseNavPanel`: re-rooting and the path label, double-click opening a case rather than descending, one test per navigator signal and its payload, the remembered location and its fallback chain, and long names eliding instead of growing a horizontal scrollbar.
- `test_case_group_ops.py` — related cases in the window: the toolbar button hidden for a lone case and listing the others with their roles, the strip above the tabs naming them and opening one on a click without widening the column, an entry opening that case (and not when unsaved edits are kept), following the script as it changes, hidden again on close, the Cases-tab mark; Duplicate Case Group copying the members and the folder's scripts but not a bystander case or the folder's other files, the visible-files mode per member, this-case-only, cancel, a lone case not asked about, the default answer by role, the menu entry taking the group unasked, and the two refused destinations.
- `test_find_examples_dialog.py` — `FindExamplesDialog`: non-modal window modality, installation-combo population (with `discover_installations` monkeypatched to a fake install), grouped Tutorials/caseDicts results after a threaded search, preview + Compare/Duplicate-button enablement for tutorial hits vs. caseDicts hits, Copy-to-clipboard, `compare_requested`/`duplicate_requested` emitting the tutorial case root, the no-match/blank-query/no-source status messages, and more.
- `test_function_object_dialog.py` — `FunctionObjectDialog` over a fake installation: nothing to add before a choice; examples pre-filled and a taken name replaced by a free one, the untouched preview equal to the template; placeholders blocking Add until filled, with the problem named; name checks; the ▾ picker ticking names in and out; search by name and description; a code template edited as text; the action's dialog non-modal and opened once, Add held (form kept) over an unsaved `controlDict` or a name taken meanwhile, a case switch or close closing it, and more.
- `test_run_post_process.py` — Tools > Run postProcess…: every function by default; the case's functions listed first; a preset; a solver-needing function going through the solver and back; Foundation 11's `-solver` module; a choice made by hand sticking; no solver named refusing; an invalid function disabling Run; parallel. And the action: the command sent, refused while the terminal is busy, warnings for no results and unsaved edits, and more.
- `test_include_expansion_viewer.py` — the MainWindow wiring that feeds the 3-D viewer an expanded tree, with a recording stand-in for `BlockMeshPanel` (the `main_window` fixture disables blockmesh, and the seam under test is which tree the panel is handed, not what VTK does with it): the panel receiving eight correctly scaled vertices where the file alone yields none, the tree/editor/parse cache keeping the *unexpanded* root, `viewer_include_sources` tracking the dependency, and more.
- `test_included_files.py` — `#include` support end to end in `MainWindow`, against a fake OpenFOAM `etc` tree on `tmp_path` (so it never depends on a real installation): out-of-case includes landing in the `<included>` group while in-case ones join their natural group, an already-listed target staying unmarked, and more.
- `test_foam_highlighter.py` — `FoamHighlighter`: comments, strings, `#directives`, `$macro` references, reserved keywords, numbers (including the lookaround guards keeping digits inside identifiers like `wall0`/`inlet-1` uncoloured), keyword rules sharing the same guards so dotted identifiers like `y0.1` (or `off.1`, shell `config.fi`) are not split, and more.
- `test_keyboard_shortcuts_dialog.py` — **Help > Keyboard Shortcuts** stays honest and stays on screen. The list is a hand-written table, so nothing stopped it drifting from the shortcuts the window actually installs — `Ctrl+S` was bound with no menu item and no entry here for several releases.
- `test_log_advice_ui.py` — every advice code has a title and a text, the variants, the dialog's pane and its `open:N` links, and the main window opening a linked file at its line.
- `test_plot_results_ui.py` — Plot Results: the data sets listed, a tick plotting a column, residuals switching to a log axis, comparing cases ("every case", removing one), a line's sample time chosen in Line Settings (and Open File following it), settings reaching the plot, Use Current View, copy at the image size, save/export writing files, a corrected name asking before overwriting, Reload, auto-refresh (redrawing only on a change, not while off or hidden, keeping a zoom, picking up new times and data sets), the legend's position (chosen, and dragged then redrawn in place), a data set's tooltip and Open File / Show in Folder (one window per file, a menu entry per restart segment), the Time row previewing frames (fixed axes, the stamp) and every output — images, scripts, Export Data, Open File — following the frame shown and Play stopping at the end, Save Animation writing one frame per time, the view laid out like the saved image (and Fit to window), font sizes reaching the plot and stepping from their real default, Line Settings… (offered only for a ticked column; label, colour, markers-only, width reaching the line; a transform reaching the line, its axis label and Export Data, an invalid one disabling OK, and one transform for every line), settings saved and loaded into a fresh window whole, a vanished case reported, the menu wiring and missing-matplotlib message, Clear Plot (line settings kept, a vanished data set's line dropped), Reset Plot Settings (what is plotted kept, residuals' log axis kept), and the window narrowing with rows that wrap and are never drawn under each other.
- `test_lesson_ops.py` — Lesson Recording in the main window (including continue/stop/cancel on a case switch, a moved folder, a refused move, deleting the open case, the close notice, the note's picture choice and the log-summary and Check Case view steps): the menu items and badge following the recording, a save, a command through `_run_in_terminal` and a note producing the expected events and a tree picture, `save_all_files` recording too, a case switch asking before the recording stops or moves, and a close stopping it (but not a reload), a failing recorder leaving the save intact, Continue / Start Over, Generate Guide writing a masked `guide.md` and refusing a folder inside the case, the guide key path resolving to a tree row, `LessonText` implementing every `LessonWording` method and every action kind (and an unknown one) in both styles, `_write_function_object` recording one action with no outside edit, the Plot Results `file_saved` signal and the 3-D `image_saved` signal producing artifacts, commands carrying their menu key and no view picture, the file-list operations, and Generate Guide in both styles, and Review Steps: one non-modal window (raised when asked again), closed first by Start (whose Cancel keeps both as they were) and by closing the case, and the menu's Generate Guide… saving through it and asking over it.
- `test_lesson_review_dialog.py` — the Review Steps window: the list and the selected step's preview, Hide renumbering and marking the row, Move/Merge/Split, heading (placeholder without the step number), comment and note text (the recorded text typed back is no edit), adding and removing a note, Save writing edits the guide uses and keeping the window open, Undo one change at a time (typing in one field as one step, Reset All Edits included) and Redo until a new change, Close asking Save / Close without Saving / Cancel only over unsaved edits, Generate Guide… saving first, and the plain style marking an action it leaves out. The step list's right-click menu (`_build_step_context_menu`): only what applies to the row, so a recorded note has Hide and no Remove Note.
- `test_data_file_viewer.py` — Plot Results' data-file window: a small file shown whole, a large one as head plus whole-line tail, gzip read through, the note saying when only part is shown, Reload, an unreadable file.
- `test_log_summary_dialog.py` — `LogSummaryDialog`: non-modal window modality, defaulting to the most-recently-modified `log.*` file in the case directory and showing its summary, re-parsing when the file field changes, and the empty-case-directory fallback message.
- `test_main_window_save_refresh.py` — first behavior-level `MainWindow` test (vs. `test_main_window_split.py`'s structural checks only): editing without saving leaves the `constant/polyMesh` mesh indicator unchanged; `save_file()`/`save_all_files()` both refresh the file list immediately so the staleness indicator updates without a full "Reload Case". Also `TestVanishedCaseDirectory`: a reload whose case directory has been renamed or deleted outside the app leaves the file…
- `test_main_window_split.py` — the mixin structure: each mixin owns the right methods (including `_on_patch_selected` in `_BoundaryOpsMixin`, `_apply_comparison_value` in `_TreeCrudOpsMixin`, and the foamMonitor methods in `_FoamMonitorOpsMixin`), no cross-mixin duplicates, `MainWindow` inherits from all mixins.
- `test_manage_extra_files_dialog.py` — `ManageExtraFilesDialog`: display of registered extra files/directories and removal actions.
- `test_reset_all_settings.py` — what `app_config.json` looks like after **Reset All Settings**, where deleting the file is only half the job: the application keeps running, and `closeEvent` used to capture the session layout and window size on the way out, recreating the file and handing back the settings the user had just asked to be rid of. Pins the close writing nothing once the config has been deleted, and writing as before when it has not.
- `test_run_tool_dialog.py` — `RunToolDialog`: the live preview matching `get_command()` from a pristine dialog, checkbox/value edits updating the command, `last_values` restoration and `get_values()` round-tripping into a new dialog, the Run button disabling on unparseable extra text, the prefix checkbox prepending its shell prefix, and Browse inserting case-relative paths (absolute when outside the case).
- `test_stays_open_menu.py` — the toolbar dropdown menus (`Vertices ▾`, `Blocks ▾`, `Scale ▾`, `topoSet ▾`, `snappyHexMesh ▾`) staying open on checkable-item clicks while still closing for non-checkable actions.
- `test_terminal_panel.py` — `SimpleTerminalWidget` and `TerminalPanel`: initial state, working-directory switching, cleanup, command history, the tab label, `run_command()` (including queuing before the shell is ready). Plus the running-command guard: a real `sleep` sent through the Simple terminal, and through the xterm PTY backend, is reported; the prompt is skipped when idle, names the command and defaults to No, and more. On Windows the case path is never typed into the shell — it is restarted in the directory — and a shell that died restarts in the case with nothing typed.
- `test_xterm_download.py` — `download_xterm_files`/`xterm_files_valid`: a download is installed only when every file has its pinned SHA-256; a tampered or failed one installs nothing and leaves a good install alone, and a file changed after download no longer counts as valid. No network: the fetch is replaced.
- `test_theme.py` — `ui/theme.py`'s colour tables as data: the contrast maths, the convention rule for the selected-row pair (with a regression test naming the Windows accent `#0078d4` explicitly, since picking the higher-contrast of black/white reproduces the bug), a sweep asserting no accent can produce an illegible pair, a 3:1 floor for every foreground in both tables against that theme's `Base`, the diff-swatch versus legend-fill separation, disabled text differing from enabled in both forced themes, and more.
- `test_fonts.py` — `ui/fonts.py`: the monospace sizes the editor and both terminals derive from the application font, including `ui_point_size`'s fall back to `QFontInfo` only for a pixel-specified platform font (`QFontInfo` quantises to whole pixels, so 13 pt at 96 dpi comes back as 12.75) and `css_pixel_size`'s fixed 96/72 conversion for the xterm page. `TestButtonPixelWidth` covers `button_pixel_width`: it leaves room for chrome beyond the text's own a…
- `test_icons.py` — `ui/icons.py`: `ICON_NAMES` matches the asset directory both directions, every declared name loads a non-null icon with non-empty pixels, an unknown name degrades to a null icon rather than raising, every SVG asset parses and carries the SPDX header, `icon_pixel_size()` growing with the application font, and more.
- `test_tools_ops_mesh_actions.py` — the Tools-menu "Run *" actions and Run Allrun/Run Allclean/Clean Case: the exact command string sent to a fake terminal panel after accepting the (real, exec-patched) `RunToolDialog` for blockMesh/snappyHexMesh/topoSet/setFields/checkMesh, nothing sent on cancel, the rerun warning text passed to the dialog when time dirs exist, last-used options restored from `state.run_tool_options`, and more.
- `test_tree_block_crud.py` — Add/Duplicate/Delete on `block_entry` rows: `_new_sibling_for` producing a `block_entry` whose default value reparses as a real block (and a `word` entry for a dictionary parent), `_delete_label` naming a block by position, the written file after a block is deleted or added (siblings verbatim, list still closing on its own line, remaining blocks renumbered by position), and more.
- `test_tree_context_menu.py` — the tree's right-click menu through `_build_tree_context_menu`: sibling operations on a plain entry, CRUD but no Comment Out on a `block_entry`, Rename Boundary on a boundary entry, a disabled Open Included File for an unresolvable `#include`, everything but Copy Value disabled for a read-only file, and each row calling its operation.
- `test_tree_color_lexer_dispatch.py` — `unknown_raw_entry` amber colouring, the parser's parenthesized-block dispatch tables (`_FIELD_VALUE_KEYS`, `_NAMED_BLOCK_PARAMS`, `_OPTIONAL_NAMED_BLOCK_PARAMS`) and which keys share a handler.
- `test_tree_copy_paste.py` — tree Copy/Paste Value: round-tripping a copied value, pasting across differently-typed nodes, guards that reject unsupported node types.
- `test_tree_undo_redo.py` — snapshot-based tree undo/redo: an inline edit undone restores the value, editor text, and clean dirty flag (and redo re-applies it); multi-step undo; a new edit clearing the redo branch; rejected edits' stray snapshots being skipped; delete/add-entry round-trips; one CRUD operation producing exactly one snapshot (no signal double-checkpoint); a multi-file snapshot restoring every file; stacks cleared on case reload; and the depth cap.
- `test_update_viewer_panels.py` — `MainWindow._update_viewer_panels`: the file-name → 3-D viewer dispatch, parametrised over each dictionary that drives an overlay, an unrelated dictionary dispatching to nothing, and Apply Text to Tree refreshing the snappyHexMesh overlay. That last one is why the helper exists: the dispatch was copy-pasted into the load, save and tree-edit paths, and the apply copy had no snappyHexMeshDict case, and more. Also that a blockMeshDict update redraws the extrude previews after it.
- `test_tree_inline_edit_dirty.py` — inline Tree-panel cell edits marking the file dirty and regenerating the editor text; confirms a rejected edit leaves the file clean.
- `test_unsaved_edits_kept.py` — actions that are not a case switch keep unsaved edits, and those that are one ask: **Add files** reloads the list only; **Reset File List** and "Open the duplicated case now?" go through the unsaved-changes question; a boundary operation on a file that is not on screen keeps the text typed there and not yet applied; **Reload from Tree** over typed text can be undone from the tree; Run setFields ticks **Restore 0/ from 0.orig/ first** only when the case has no `0/`; deleting a directory names the unsaved files it would drop; a case folder is not moved, renamed or deleted while the Terminal tab runs a command in the open case; Rename Boundary covers unopened files, refuses a name already in use and says when the mesh names the patch too.
- `test_plain_text.py` — `ui/plain_text.py`: a name from a case is shown as its characters, never as markup. `escape` and `rich_lines` for the few messages that are rich text on purpose, `plain_tip` for tooltips built from a path, a name or file content, and the plain-text replacements for `QMessageBox.warning`/`information`/`critical`/`question` (a box built by hand, as `_choose(..., rich=True)` does, keeps its own format), and labels: the main window's and every dialog's are plain text unless they set RichText themselves. New code that puts a file-derived string into a tooltip or a `<b>…</b>` message goes through these.
- `test_terminal_write_guard.py` — a command is not sent to the terminal when the shell would write through a link in the case, for the two writes its text does not name: the record file of a background run, and the log `runApplication` derives from the program's name in an Allrun step.
- `test_vertex_table_edit.py` — a coordinate edited in the 3-D view's vertex table: written before `scale`, only that coordinate's characters change (comments and the other vertices' digits stay), one undo step, a second edit of the same list, and a list holding a `project` vertex left alone.
- `test_save_keeps_bytes.py` — a save does not change bytes the user did not edit: an unedited and an edited save of a Shift-JIS file, the editor returning U+00A0 as itself, a character outside latin-1 written without re-encoding the old bytes, and a binary file with no FoamFile header (`holds_raw_bytes`) opened read-only.
- `test_view_log_summary_action.py` — `_on_view_log_summary_clicked`: reopening after the dialog was closed (it's only hidden, not destroyed, so the cached instance must be re-shown, not just raised), the no-case-dir no-op, and following a case switch (`_load_case_dir` pushes the new directory into the already-open dialog immediately via `set_case_dir()`, not just on the next menu click).
- `test_pane_minimize.py` — `ui/pane_minimize.py` and the three panes it is wired to: the collapse/restore round trip, minimizing twice not forgetting the size to go back to, the `strip` style pinning *and releasing* the widget maximum, freed space going to the other panes proportionally, the View-menu items tracking the panes without the two toggling each other in a loop, the bottom row stopping at its tab bar (with the tabs and corner widget still there), and more.
- `test_tree_text_sync_bar.py` — where **Apply Text to Tree** / **Reload from Tree** live: on the bottom tab bar's corner rather than inside a tab page (which would hide them on a tab switch, and `apply_text_to_tree` is what refreshes the 3-D overlays), gone from the top action bar, wired to the real methods (patched on the class *before* the window is built, so the click tests the wiring and not a re-connection made by the test), and more.
- `test_action_toolbar.py` — the main action toolbar: it is a real `QToolBar` docked via `addToolBar` (not a child of `centralWidget()`), its icon size follows `icon_pixel_size()`, `createPopupMenu()` returns `None` (Qt's built-in hide-this-toolbar menu would have no way back), the current-case/current-file labels still update after moving onto the toolbar, and more.
- `test_window_state.py` — `ui/window_state.py` and the screenshot spec it feeds: JSON round-trip of every field, unknown keys and malformed cameras rejected, the defaults merge (including `False` overriding a `True` default, which is what `side_by_side` needs), key-path addressing by name and by row number for anonymous entries, capture from a live `MainWindow`, and more.
- `test_session_restore.py` — `ui/session_restore.py`: that a close stores a layout under the right key and stores nothing when the setting is off, that restore reports honestly when there is nothing to apply, that a damaged blob (a renamed field, a changed field shape, a truncated camera, a moved case, a tab label from another language) never raises, and a full round-trip of the case, and more.
- `test_multi_dict_overlays.py` — several files feeding one overlay (`topoSetDict-slices` beside `topoSetDict-background`): both are drawn rather than the last one loaded replacing the first, rows carry their file name only when more than one file contributes, and a per-shape toggle survives an edit to a different file.
- `test_extrude_overlay.py` — the extrude ▾ overlay: a row per dictionary with its source file, an undrawable one under Non-geometric sources, `refresh_extrude` following an edited blockMeshDict, `forget_file` and `clear()`, no STL export, the previews reaching the renderer and the master switch; a surface read once per modification; the renderer's outline, source face, arrow and label, and a wedge's axis and arc, through a recording plotter.
- `test_related_mesh_overlay.py` — the cases ▾ overlay: one row and colour per case, an unchanged list leaving the menu alone, a hidden row staying hidden when its mesh changes, the master switch and `VIEW_OVERLAYS`, `clear()`, no STL export; the renderer's outline, overset faces and label through a recording plotter, and that a related mesh larger than the open case's is not clipped; in a window, a main case showing its donor and the donor its main case, a lone case none, a script-only group none, and a donor edited on disk showing at the next reload.
- `test_supported_in_caveat.py` — the Detail pane's qualifier for a `supported_in` span that stops where the measurement stopped. `OPEN_ENDED_SERIES` is empty now that every span is measured, so no label earns the caveat today; the tests keep the mechanism working for the next unmeasured release.
- `test_legacy_fallback.py` — `constant/turbulenceProperties` as a legacy fallback that still works: `schemas.legacy_fallback` knows it by file name (a phase suffix carries over), the Detail pane adds the fallback line under a Foundation-tagged key's span but not an OpenCFD-only key's or `momentumTransport`'s, the keys keep their `Foundation v7` tags, and the file list's tooltip says it.
- `test_viewer_dicts.py` — `ui/viewer_dicts.viewer_dict_kind`: the default name first, then the `FoamFile` `object` header for a hand-named variant (`topoSetDict-slices`, `topoSetDict.1`), and no overlay for a headerless `#include` fragment such as `blockMeshDict.resolvedBlocks`. `TestSamplingByContent` (added with Tools > Add Function Object…): damBreak's `system/sampling`, a top-level `type sets;`, a `surfaces` file named `cuttingPlane`, and more.
- `test_viewer_priming.py` — `MainWindow._prime_viewer`, with a recording stand-in for the 3-D panel: opening a case draws its blockMeshDict, topoSetDict, a sampling file and controlDict without opening any (no buffers, nothing dirty, no current file); a file pulled in by controlDict's `#sinclude` is never drawn on its own, and is once the include is dropped; an unchanged file is not read again on refresh; a file changed on disk is redrawn alone, and more.
- `test_viewer_kind_override.py` — the **Show in 3-D view as** override: it wins over detection, an unknown key in a hand-edited config is ignored, the choice persists case-relative in `.foam-editor-files.json`, setting a file back to Automatic removes its rows at once, and a file outside the case is refused.
- `test_tools_busy_terminal.py` — every terminal action (the Run tools, Run Solver, Allrun, Allclean, Clean Case, Restore 0/) refusing while the terminal is busy and sending nothing; Run reconstructPar… (refused without `processor*`, the pending times in its warning, `-newTimes` by default, refused while running), and more.

**`tests/services/`**
- `test_backup.py` — backup-file naming (`.bak_<timestamp>`) and content (captures the in-memory buffer when the file is open, the on-disk version otherwise).
- `test_case_scan.py` — `case_scan`: case classification (`system/` or `constant/`, and what is not a case), directories only with hidden entries excluded by default, case-insensitive order, `has_subdirs`, a symlinked directory, an unreadable child still listed with `readable=False`, a missing directory returning `[]` rather than raising, `case_summary` against a real case, and `ancestors_to`'s chain.
- `test_allrun.py` — `allrun`: the tutorial shape, every option and variable form, continuations, plumbing, branches, other directories (cd and subshells), Allrun.pre, unsaved buffers; each state, long and rank-prefixed logs, both suspicions; the commands with `-o` and run-from-here.
- `test_allrun_group.py` — `read_group_allrun`/`group_states`: the bundled floatingBody pair in the folder script's order, each step with its case's script and log; plain `cd` lines and a multi-line subshell; a loop over a variable not followed; other commands as rows without a log; no script or no case reached; Allrun-parallel; each row reading its own case's log; a donor remeshed after the merge marking the merge outdated (and nothing wrong within the one case); a failed donor step tainting the other case's; Running told per case; and three v2606 overset groups.
- `test_allrun_corpus.py` — every v2606 and Foundation-12 tutorial Allrun reads, with the measured counts pinned; damBreak's steps and logs.
- `test_allrun_create.py` — `allrun_create`: the header (dropped options, rejoined parentheses, full paths), order by start then end time, `runParallel` and `-np`, suffixes and FoDE's part logs, failed and read-only rows unticked, reconstructPar moved, dictionary suggestions merged into a log list and as a skeleton (parallel only with processor dirs), the restore row per fork, the Allclean forms including keeping the mesh, quoting, `sh -n`, never replacing a file, and the written Allrun reading back as the same logs; reconstructPar only after a parallel run, the split for a cavity-like and a logged parallel case (`sh -n` on each script), no split without a ticked solver or subdomains, no Allrun.pre with nothing before the solver, and typed commands.
- `test_case_check.py` — `case_check`: one case provoking each finding, and the cases that must not — regex, group and `setConstraintTypes` coverage, an `empty` patch with no entry, includes followed or skipped, a point field, `patchType`, the pre-mesh `blockMeshDict` inference and what turns it off, multi-region, the controlDict and decomposeParDict thresholds, the fork-aware dictionary rules, and the extrudeMeshDict findings (as written for its release, another release, release names, silent without an installation or past an include, an unsaved buffer counting).
- `test_case_check_corpus.py` — the false-alarm guard: every v2606 and Foundation-12 tutorial, after `restore0Dir`, yields only the reviewed findings; skipped when the trees are absent.
- `test_case_check_overset.py` — the overset rules on copies of the bundled floatingBody pair, one thing broken per test: no `oversetInterpolation` (also from unsaved text; silent behind an include that cannot be followed), no `zoneID` (found in `0.orig/` or `constant/`), another solver not an overset case, a mesh-only case asked nothing; the merged case's folder missing, and not missing when a script makes it; a donor nowhere near the background, one swallowing it, and the three that stay silent — reaching outside, a little larger, a script that moves a mesh — plus the unsaved background `blockMeshDict` and a donor without one.
- `test_case_paths.py` — `services/case_paths.py`'s per-operation checks over symlinked files and directories, `..`, a case opened through a link, loops and missing paths; copy-destination overlap by any spelling, and by identity where the text differs; `conflicting_writes`; one include row per real file; the pinned root (a replaced folder and a retargeted link refuse every check, opening again re-pins, other directories unaffected, an unidentifiable folder refuses, the case config is neither written nor deleted); `file_identity` over two names of one file; the include scan's read-only set; `copy_visible_files` skipping and reporting outside entries (the case config included); the config temp-file write (a planted `.tmp` link, a link at the final name, kept and new modes, cleanup); exclusive create over a dangling link; the background stop refusing a linked `controlDict`.
- `test_case_dotfiles.py` — the dot files FoDE keeps in a case are read as untrusted input: a link to an endless device, a FIFO and an oversized file are not read; wrongly typed or non-UTF-8 JSON opens as an empty list instead of raising; an unreadable `.foam-editor-files.json` is kept as `.bad` (never overwriting an earlier copy) by the save that replaces it; ordinary files still load.
- `test_case_copier.py` — `copy_visible_files`: visible files copied with layout preserved, hidden entries (root `log.*`, time dirs, unlisted files) skipped, registered extra files and `.foam-editor-files.json` itself carried over, no-config tolerance, nested destination creation, and a `../` or absolute entry in a crafted config writes nothing outside the destination.
- `test_disk_stamp.py` — `services/disk_stamp.py`: a rewrite by another program is a change, even at the same size; a touch or identical rewrite is not; a deleted file is; a missing file gets no stamp.
- `test_foam_monitor.py` — `unsafe_monitor_input`: a file whose path or last `#` line holds a quote, a backquote, a backslash or a control character is refused, because foamMonitor copies both into a gnuplot script unescaped; an ordinary header, a CRLF header, a file with no header and a missing file are let through, and only the last `#` line counts.
- `test_include_scan.py` — `scan_includes`/`included_files`/`copy_destination_for`/`foam_etc_dirs`: hits carrying the raw directive text that the parser also stores (the tooltip lookup key), `#codeStream` C++ headers skipped, non-transitivity, the size/log/script guards, the mtime memo re-reading nothing on an unchanged file and re-reading on change, in-case vs out-of-case splitting, symlink-aware dedupe against already-listed files, the `+N more` origin label, and more.
- `test_case_files_config.py` — `TestCaseFilesConfigDirs`: `DirEntry` add/remove/update-in-place, backward-compatible loading of plain-string JSON, config reset. `TestEntriesOutsideTheCase`: absolute, `..` and Windows-drive entries are dropped on load (and from the next save) and refused by `add_file`/`add_dir`, while names merely containing dots pass.
- `test_case_fs_ops.py` — the safety kernel, mostly through its refusals: move or copy into the source's own subtree (direct and via a symlink, which is what proves `resolve()` rather than `normpath` is used), a destination that exists not being moved *inside* it, path traversal and separators in a new name, protected paths, a symlink deleted as a link with its target intact, copy not following symlinks, the case-only rename exemption, and more.
- `test_case_group.py` — `find_case_group`: a main case finds its donor and the donor the case that merges it, script order kept for two donors, option values not taken for cases, a donor outside the folder (no common root), the lines that say nothing (a variable, a missing folder, a comment, the case itself), a merge read where its `cd` runs it, unsaved script text, the crowded-folder cap; the folder script's members, with and without a merge group, plain `cd` lines, a loop variable naming nothing; and, when v2606 is installed, four overset tutorials' groups and three cases that stand alone.
- `test_case_loader.py` — `detect_time_dirs` and `TestExtraDirs`: flat and recursive extra-directory scanning, missing-directory tolerance, duplicate suppression.
- `test_example_search.py` — `example_search`: `installation_from_dir` on an install root / bare tutorials dir / non-install dir; `discover_installations` env-mapping injection, `extra_roots` precedence, and de-duplication; `case_root_for` ancestor walking with the `stop` boundary; `search_examples` hits in both sources (source/case_root/line_numbers/snippet fields), case-insensitivity, `file_name` and `sources` filters, `max_hits` cap, `cancelled` early exit, and more.
- `test_log_advice.py` — `log_advice`: every real v2606 fixture log (`tests/fixtures/logs/v2606/`) matched to its code, values, file and line; the semicolon-swallowed entry, restore-from-0.orig, the Courant variants, parallel rank prefixes and de-duplication, unrecognised errors left alone, and the Foundation wording composed from its source.
- `test_log_summary.py` — `parse_log`/`format_summary`: `blockMesh` Mesh Information/Patches extraction and fatal-error detection; `snappyHexMesh` phase splitting on `Wrote mesh in` markers, per-category refinement iteration counts, the final per-patch layer table, and warning de-duplication with a repeat count; `topoSet` multi-source set collapsing (a `Read set` checkpoint continuing the same set rather than starting a new one), and more.
- `test_time_dirs.py` — `services/time_dirs.py`: the names OpenFOAM writes are times, what only `float()` accepts (`nan`, `inf`, `1_0`, padded) is not; the listing ascending and directories only, with and without `0`; `detect_time_dirs` never returning `0`.
- `test_tool_options.py` — `tool_options`: the expected `TOOL_SPECS` set and default commands (snappyHexMesh's default-on `-overwrite`), `build_args` bool/value/file handling in spec order, empty-value omission, shlex splitting of the extra text (unbalanced quote → `ValueError`), stale unknown flags ignored, and `build_command`'s quoting, raw prefix, `mpirun -np N … -parallel` wrapping, and `tee log.<tool>` suffix.
- `test_run_log.py` — `services/run_log.py`: a log's state from its tail (`End`, a parallel `[0] End`, either fatal error, a crash trace, an error winning over a later `End`, incomplete, not run), only the tail read, `log_names`, the header.
- `test_solver_run.py` — a linked `processor*` (or a linked time directory in one) refused and left untouched by both the check and the deletion itself; `solver_run`: controlDict `application` (plain, quoted, missing, unparseable), foamRun's `solver` module (only under foamRun), foamMultiRun's `regionSolvers`, `numberOfSubdomains` (non-positive and `$var` → unknown), solver-name validation (shell metacharacters, paths and a leading `-` refused), `processor*` dirs incl. collated `processorsN` sorted numerically, mesh presence for single-region, multi-region and decomposed-only cases, and more.
- `test_plot_animation.py` — frames as the numeric union of output times; a frame holding each line at its latest time and leaving out one with none yet; colours pinned; fixed ranges covering every frame and keeping a set Min; GIF, PNG and (with ffmpeg) MP4 writers putting every frame in place with ordinary permissions; an aborted save leaving nothing and an existing frames folder never replaced.
- `test_plot_data.py` — `plot_data`: every surveyed format (OpenCFD and Foundation forces, probes, solverInfo, a header repeated mid-file, per-patch pivoting, per-bin columns, headerless and headered sampled sets, CSV, gzip), restart stitching, log residuals, discovery and the cache, a half-written last row dropped only from a file being written, and the reader importing nothing of FoDE's.
- `test_plot_script.py` — `plot_spec`/`plot_render`/`plot_script`: the exported Python script run and its figure compared with `draw()`'s artist by artist, run standalone to save a PNG, the reader embedded verbatim, labels, missing series, CJK fonts, a lenient spec round trip, styles, font sizes and a chosen x column (in the figure comparison too), the settings file's envelope, and the gnuplot export (with its line styles) run through gnuplot when installed.
- `test_plot_axes.py` — `default_x_column`: a line sampled with `axis xyz` drawn against the coordinate that varies most (along y, along x, diagonal, a single point, missing values), anything else against its first column; `resolve` using it, and an explicit `x_column` still winning.
- `test_plot_export.py` — Save as CSV's table: one heading row, exact numbers, empty gaps, a quoted heading, the tab-separated copy; free names skipping a taken CSV or note; a headerless set exported with its decoded headings and a note saying they were deduced; a restart's files listed in order; our own note recognised; Export Data…'s table sharing x within a data set and keeping per-line pairs across cases.
- `test_plot_output.py` — Plot Results' write rule: nothing into a case's own directories (time, `0.orig`, processor, `postProcessing` included), the root's logs/scripts/`.foam` not replaced, a plotted file protected anywhere, a symlink judged by its target, the atomic write keeping the old file on failure, and an exported script's `savefig` refusing a `.dat` name before touching it.
- `test_lesson_actions.py` — actions: `begin_action`/`end_action`/`action()` attributing every changed file to the action (no outside edit, even for two files), an action that raises still ending, artifacts copied with a clash-free name and refused when missing, an action with neither files nor artifacts dropped from the steps, and both guide styles (`"fode"` with the action wording, pictures and short file list; `"openfoam"` with plain file changes, kept images and omitted unnumbered actions).
- `test_lesson_edits.py` — Review Steps' engine: no edits changing nothing; hide, heading, comment and note text; a saved order with a step recorded later; merging two edits of one file (one before → after), edits that cancel out leaving the guide, another file or an unknown id not merged, a merge anchored on the later edit keeping its place; added notes and left-out screenshots; `next_same_file`; `edits.json` round trip, removal when empty, lenient reading, refusal without a recording or through a linked `.fode-lesson`; headings, comments and `sections` rendered; `generate_guide` applying saved edits.
- `test_lesson_record.py` — `LessonRecorder`: the start copy and meta line, untracked big files, wiping and resuming (including an edit made while stopped), before/after on save, outside edits and deletions, a link out of the case refused, the attribution rule (a log's run window credits only time-directory files; everything else, and a hand edit during a run, is an outside edit), and the state update that stops a change repeating.
- `test_lesson_render.py` — `PathMasker` (whole components, trailing slashes, the realpath, quotes), `default_variable`, `render_markdown` (a small session, the leak list needing a picture, fences around backticks, the outside-edit warning) and `generate_guide` (files written, refusal inside the case's own directories, no recording, leaks blocking the write, a linked `.fode-lesson`).
- `test_lesson_steps.py` — `diff_changes` (values, schema text, added/removed keys and blocks, per-item list changes, long values as blocks, truncation, text-diff fallbacks) and `build_steps` (a session, logs of hand-typed commands merged in, outside edits and command output, the default step state read from a log).
- `test_lesson_limits.py` — the four limitations closed after the review pass: a recording continued into an unrelated case and resumed (no outside edits, a real change still seen, a second switch, no copy for a moved folder), missing and unreadable pictures left out of the guide, a run typed by hand into a recorded command's log (its own step, FoDE's own re-run not one, remembered across a resume), and actions refusing to nest.
- `test_lesson_switch.py` — `move_to` (duplicate, save-as, open, moved folder, refused moves that leave the old recording intact, a stale copy replaced, rebasing so the new case's files are no outside edits) and view steps (`record_view` and its dedupe, `CaseSwitchStep`/`ViewStep` rendered in both styles).
- `test_post_process.py` — `post_process`: the tool from the installation; `post_process_command`, the command Add Function Object offers (OpenCFD vs Foundation 11+, nothing without results, `mpirun … -parallel` when the latest time is only in the processors); valid `-func` text (names with arguments; shell metacharacters refused); needs-solver by template name and flavour prefix, by a file's own `type`, and by the template a file includes, and more.
- `test_process_tree.py` — `child_processes`/`running_command_names` over a fake `/proc` (a `comm` containing spaces and parentheses, a grandchild not reported, `tee` left out of the names but still counting as busy, the interactive shell's own helpers ignored under `job_control` while a job in its own process group is reported, no `/proc` → nothing) and against a real `bash` running `sleep`. `files_written_in` against real processes: a log held open for writing counts, one held open for reading does not, and no `/proc` gives None. Plus `processes_in_directory`: a process whose cwd is the case or under…
- `test_background_run.py` — `background_run`: the command's shape (prefix first, no `tee`, `< /dev/null`, arguments quoted once); `build_command(background=True)`; a real detached run followed to its end with no run left behind, and one that survives its terminal's whole process group being hung up and killed; `active_run` with no file, an empty or stale file (cleared), a pid alive elsewhere, and a live process in the case, and more.
- `_processor_cases.py` — not a test: builders for a decomposed case whose layout mirrors what decomposePar, a parallel run and reconstructPar leave on disk (checked against a real v2606 cavity run); shared by `test_solver_run.py` and `tests/ui/test_tools_busy_terminal.py`. Also `_sound_case`/`_field_text`/`_write`: a case whose files are real OpenFOAM files (header, counted `internalField`, `boundaryField`, closing line), optionally compressed the way `writeCompression on` leaves them.
- `test_field_integrity.py` — `field_integrity`: a whole ASCII field and a binary one whose payload holds braces and semicolons; a file cut off at 30/60/95% and inside `boundaryField` lacks the closing line; trailing whitespace is fine, trailing zero bytes are not; a 50 000-value file read from its two ends; a uniform field has no count; a header naming another file; small `.gz` read whole, a cut-off `.gz` unreadable, and more.
- `test_domain_bounds.py` — `domain_bounds`: scaled bounds with an `#include`d variable resolved, a snappy background box flagged, the editor's text winning, and no guess without a blockMesh. `suggest_values`: a probe at the centre, a line along the longest direction inset from the walls, a plane across the thinnest direction, OpenCFD's cutting-plane rows moved keeping their normals, forces left alone, and nothing without a domain.
- `test_function_templates.py` — `function_templates`: OpenCFD-style examples (a one-point list read as points, not a point) and Foundation-style placeholders (kinds, required, comment as hint, a placeholder whose name says nothing taking the key's meaning), plumbing hidden, entries sharing a line left alone, a code template not formable; render untouched byte for byte, an edited point list rewriting only its entry, and more.
- `test_variant_corpus.py` — suffixed variants against the local v2606 tutorials (skipped without them): mixerVessel's and a decomposition series' variants listed, and the false matches kept out.

**`tests/app_config/`**
- `test_app_config.py` — `AppConfigManager`: window size, default case dir, Case Library dirs (incl. the `$WM_PROJECT_DIR/tutorials` fallback), `save()`/`reset()` semantics, fallbacks when `app_config.json` is absent, combined settings, JSON structure, feature-flag handling (`set_feature`/`set_features`).
- `test_foam_env.py` — `foam_env_dirs`: explicit `FOAM_*` variables winning over `WM_PROJECT_DIR` fallbacks, per-subdirectory fallback only when the dir exists, invalid/blank variables treated as unset, version resolution.
- `test_json_io.py` — `load_json` missing/corrupt/valid handling; `save_json` round-trips and parent creation; `atomic_write_text` leaves no temp sibling on success and keeps the original file intact (temp cleaned up) when the final rename or serialization fails.
- `test_keyword_generator.py` — `keyword_generator`: `scan_src_lookup_keywords()` collecting dictionary-read calls (`lookup`/`get<…>`/`readEntry`/`found`/…) from `*.C`/`*.H` with non-keyword forms rejected; `generate(project_dir=…)` over a fixture install tree — environment ignored, `version` from the dir name, provenance metadata in the payload, `RuntimeError` when nothing is collected.
- `test_config_failure_reporting.py` — what the user is told when the settings file cannot be read, written or deleted: failures are recorded and drained by `take_warnings()` rather than printed, and an unparseable file is moved aside to `.json.bad` instead of being overwritten with defaults on close.

**`tests/schemas/`**
- `test_schemas.py` — `ChoiceItem`/`KeySchema`, `schema_config.json` load/save/reset/delete, `SchemaRegistry` plain/parent-qualified/grandparent-qualified lookup, the closed-namespace rule that withholds the flat fallback inside a foreign namespace (over a synthetic two-model module, plus the check that a real `snappyHexMeshDict` namespace does not over-suppress), the `snappyHexMeshDict` schema module, the `meshQualityDict`, `decomposeParDict` (every place a release reads `n` — `<method>Coeffs`, `coeffs`, the top level, Foundation 14's method-named block — a method block not lending its keys to another, user-named constraints, regions and levels), `g`, `topoSetDict` (action keys through the anonymous action's grandparent, the action's own `name` not answered by a source's, each source's measured span), `setFieldsDict` (a region named by its source, cell and face sources only, Foundation 13's `zones` layout resolving in full), `createPatchDict` (the list form and Foundation 13's named entries resolving in full, `transform` vs `transformType`, a top-level `matchTolerance` flagged as having no effect), `createBafflesDict` (all three patch spellings resolving in full, `master`/`slave` beside a selection as old names) and `fvConstraints` (any constraint name answering from the top-level wildcard under both parent spellings, a Function1 dictionary's `type` not answered by the constraint's, renamed types and selection keys, keys copied from fvModels flagged), `surfaceFeatureExtractDict` (a surface dictionary and a `surfaces` one resolving in full, Foundation 7 as the last Foundation release, `writeFeatureEdgeMesh` flagged) `surfaceFeaturesDict` (the flat and the named layouts resolving in full, Foundation 9's plane dictionary), `refineMeshDict` (the classic and Foundation 13's layouts resolving in full, `tan1` ending at Foundation 9, the top-level directions moved into `coordinates`, vectors nothing reads flagged, a zone generator's `type` in a zone, a named zone and a template), `regionProperties` and `extrudeMeshDict` (the classic and Foundation's dictionary layouts resolving in full, each coefficient dictionary carrying the releases that read it, `nLayers` in `planeCoeffs` flagged while the one in `extrudeModel { }` is not, `radial` renamed by Foundation 12) modules, the configured module list.
- `test_schema_coverage.py` — the test that would have caught a whole module going dark. Parses the real dictionaries in `tests/fixtures/schemas/` (copied unmodified from the v2606 tutorials, so they are not curated to fit the schema) and walks them exactly as `DetailPanel` does — `node.name`, `node.parent.name`, `node.parent.parent.name` — asserting a per-dictionary coverage floor.
- `test_turbulence_schemas.py` — the foamlore-generated `turbulence_properties`/`momentum_transport` modules: `TARGET_FILE` and `SCHEMAS` shape (every value a `KeySchema`, every choice a `ChoiceItem`), both registered by default in `schemas/builtin.py`'s module list, `SchemaRegistry` lookup through the parent-qualified form (`kOmegaSSTCoeffs.beta1`) and the plain `RAS`-dict fallback, and more.
- `test_default_and_required.py` — `KeySchema.default` / `.required`, the two answers to "what happens when this key is omitted": no schema may claim both a default and that there is none, since the Detail pane shows them as one row; plus how that row renders each case (a default wins over `required`; neither renders nothing).
- `test_variant_schema.py` — a suffixed variant answers from its base dictionary's schema; a disagreeing header or an included fragment gets none.
- `test_vendored_modules.py` — every module carrying the `GENERATED by foamlore` banner is present, **tracked in git** and byte-identical to `../foamlore/fode-schemas/`, and so is `tools/public_check.py` against foamlore's copy (the comparisons skip without a foamlore checkout). The git check exists because `_laminar_models.py` once sat vendored, correct and untracked.

**`tests/tools/`**
- `test_capture_dialog.py` — `tools/capture_dialog.py`'s shot list as plain data, the counterpart of `test_window_state.py`'s screenshot-spec checks: names matching their keys, no two shots writing the same file, every shot referenced by both gallery pages and its image present, and `requires()` naming what is missing rather than raising a traceback. Shots are split by where their inputs come from — the capture machine, and more.
- `test_demo_driver_isolation.py` — that a take keeps to itself: `XDG_CONFIG_HOME` redirected into the take's scratch directory and `$HOME` left alone, the shipped ParaView profile present and suppressing the Getting Started splash and copied in where ParaView will find it, and — in a subprocess, because QSettings caches its path the first time one is built — a file dialog coming up with no Home shortcut and the recorder's own `QtProject.conf` left unwritten.
- `test_demo_specs.py` — `tools/demo_specs.json`'s scenes as plain data, and the check that earns its keep most: a take needs a real X display, an OpenFOAM installation and about a minute of wall clock, so a scene naming a renamed menu item would otherwise fail halfway through a recording. Covers the spec loading through the strict `WindowState` path, every step's kind and required payload, and more.
- `test_narrate.py` — `tools/narrate.py` and `demo_driver.py --narration` without a speech engine or a take: the text each voice is given, where a caption's speech lands and how far its scene is stretched, the credit card, the speech cache, and how long a paced take holds a caption. The check that earns its keep: every English word in the Japanese captions has a reading in `tools/narration_readings_ja.tsv`, because the engine spells out a word it does not know and nothing else fails when it does.
- `test_reader_paths.py` — `tools/fode-reader-paths.json`, FoDE's half of the version-tag oracle: it is current against the live registry (its `keys` go stale the moment a tag changes), it has the shape agreed with foamlore, its reader paths exist in a real OpenFOAM tree (`lnInclude` excluded), runtime-assembled and structural keys are flagged rather than silently dropped, and — when foamlore's pinned checkouts are beside this repository — every bound holds in all nineteen releases: a bounded reader exists inside its `first`/`last`, a `read_by` witness exists in exactly the releases it bounds, and outside a `read_by` span the file's own name appears nowhere in `src/` or `applications/`. `shared` (v3.1) marks a library path whose literals alone need a hand dismissal; only the thirteen dictionaries added in v3 carry it, never the first seven, whose spans were published without it. A library that is handed the dictionary and reads *its* keys is a plain reader narrowed to the classes that do so (the patch classes for createPatchDict and createBafflesDict, not all of `OpenFOAM/meshes`), and a dictionary may carry its own `runtime_assembled` list for words that are plain keys elsewhere (decomposeParDict's Foundation 14 method dictionaries).
- `test_public_check.py` — the public repository would publish nothing its rules forbid: runs `tools/public_check.py` (vendored from foamlore) over this tree, with the rules found by their fenced block in a repository-root file the public copy leaves out, and checks that file excludes itself. Skips where no root file holds the block, which is the public repository itself.
- `test_site_hooks.py` — `tools/site_hooks.py`: a raw `<img src>` is rebased onto the served page (the Japanese home page is served from `README_ja/`), left alone on the home page and for absolute, external or unknown targets; Markdown links behave as before.

## Update candidates

Ideas noted for a later release, not currently scheduled. Ordered by importance and effort as reviewed on 2026-11-14, in three tiers; within a tier, roughly in the order to take them.

### Next

Nothing at present: the last two (a `meshQualityDict` schema, and deleting the blockMesh raw-text boundary fallback) were done on 2026-12-04.

### Worth doing, needs design

- **Detect the case's fork and release, and act on it** (merges the former "Version-aware `etc` selection for includes"). Two inputs now exist: the banner at the top of every dictionary (`Version: v2606` / `www.openfoam.com`) and, from Check Case, `services/installation.installation_info`, which reads an installation's fork and version from its `etc/bashrc`; `docs/OPENFOAM_VERSIONS.md` records what changes between releases. Uses, in order of payoff: resolve `#includeEtc` against the installation matching the case rather than the newest (`include_scan.foam_etc_dirs()` cannot know the target today, so a case written for an older release silently gets the newest `etc` unless the user picks an installation); grey out a `supported_in` in the Detail pane that excludes the case's own release instead of leaving the user to compare strings; and give Check Case's fork-aware dictionary check a guess when FoDE was started without OpenFOAM sourced. A remembered per-case choice is the fallback where the banner is missing or stale.

- **Beginner notes on the keys beginners must touch** (`nNonOrthogonalCorrectors`, relaxation factors, `nOuterCorrectors`, `maxCo`): typical values and when to change them, in the schema descriptions. Gradual, and only from sources that can be cited: wrong advice is worse than none. Best treated as a standing activity — a few keys per release, each with its source — rather than a project.

- **Consolidate `foam/parser.py`'s five parenthesized-block dispatch tables** — `_NAMED_BLOCK_PARAMS`, `_ANONYMOUS_BLOCK_PARAMS`, `_OPTIONAL_ANONYMOUS_BLOCK_PARAMS`, `_OPTIONAL_NAMED_BLOCK_PARAMS`, and `_POSITIONAL_BLOCK_PARAMS` each drive a different lookahead/dispatch path for `(...)`-delimited blocks; they could become one table keyed by entry name with a lookahead flag distinguishing the behaviors, instead of five separately-consulted dicts. (`_OPTIONAL_ANONYMOUS_BLOCK_PARAMS` arrived 2026-12-05 for createPatchDict's `patches`, which has to stay a `raw_list` when it is a word list; it reuses the anonymous-block parse and adds only the gate.) Do it together with named `actions ( heater {{ … }} )` (10 errors in 6 files, see the failure-mode table below), which is the same optional-name lookahead and would otherwise add a sixth path.

- **Transitive include resolution in the *file list*** — the viewer half of this is **done**: `foam/include_expand.py` follows includes transitively within a depth cap when building the merged tree the 3-D extractors read (see "Include expansion for the 3-D viewer"). What remains is the listing: `services/include_scan.py` still follows includes exactly one level, from the files `list_case_files` already returns. Bounded-depth recursion with a visited set is the additive shape, and this is not hypothetical: in `compressible/rhoPimpleFoam/RAS/annularThermalMixer`, `constant/caseSettings` is itself an include target and its own `#include "<constant>/boundaryConditions"` is therefore not followed, so `constant/boundaryConditions` stays unlisted (the `constant` header shows `[+]` instead). The `etc/caseDicts/*.cfg` files also include each other.

- **Schema modules for the remaining uncovered dictionaries** — twenty-two of the 105 listed names have one (counting each fork's spelling of a renamed dictionary separately). `docs/SCHEMA_CANDIDATES.md` ranks the rest by measured tutorial frequency and key count and splits them into hand-write-here and generate-with-foamlore, with the reasoning. (`meshQualityDict` was added on 2026-12-04, re-keyed from snappyHexMeshDict's `meshQualityControls`; `decomposeParDict`, `g`, `topoSetDict`, `setFieldsDict`, `createPatchDict`, `createBafflesDict`, `fvConstraints`, `surfaceFeatureExtractDict`, `surfaceFeaturesDict`, `refineMeshDict`, `regionProperties` and `extrudeMeshDict` on 2026-12-05.)

- **Verify log advice against real Foundation logs** — `services/log_advice.py`'s Foundation patterns are checked against the Foundation-12 source only, because no Foundation binaries were installed. Building OpenFOAM-12 once and provoking the same breaks of a cavity copy would turn the composed test strings in `tests/services/test_log_advice.py` into fixtures beside `tests/fixtures/logs/v2606/`. Mostly machine time.

- **Grow Check Case's solver → dictionary table** — `services/case_check.SOLVER_DICTIONARIES` covers the incompressible family only. Extend it the way it was built: measure which dictionaries each solver's tutorials always carry, confirm a missing one fails on the real solver, and keep the corpus guard (`tests/services/test_case_check_corpus.py`) silent.

- **Region subdirectories** — suffixed variants (`_list_suffixed_variants`) and Check Case's pre-mesh boundary check look in `system/` and `constant/` only, not `system/<region>/` and `constant/<region>/`. Low priority: multi-region cases are rarely a beginner's first.

### Parked

Revisit when something needs them.

- **Column arithmetic in Plot Results** — the per-line transform (`(value - shift) / scale`, `Series.shift`/`scale`/`x_shift`/`x_scale`) covers normalising and shifting; arithmetic *between* columns — Cp from `p` and `U`, `mag(U)` from `U_x`/`U_y`/`U_z`, the difference of two probes — was left out on purpose (2026-12-04). Revisit when a real plot needs what the transform cannot express. Two halves of very different size. *Within one data set* is contained: the rows already line up, so a derived column is an expression over the table's column names — `plot_spec.parse_number`'s AST walker extended with column names as variables and a few whitelisted functions (`sqrt`, `abs`, `mag`), keeping its rules (never `eval`, one printable line, the length and power guards). *Across data sets* — two probes' files, two cases — is the hard half: their x values are not shared, so combining them means interpolating, which changes the data, and `plot_export.plotted_table` refuses exactly that today; it needs its own design, if ever. Either way the exported Python script must compute the same column, held by `test_plot_script.py`'s figure comparison.

- **3-D picking → tree** — the tree → 3-D direction is done (see "Block selection and CRUD" above); the reverse, clicking a block in the viewer to select its tree row, would be the first use of VTK picking in the codebase. Hard to test offscreen; wait for users to ask.

- **CRUD on the other positional lists** — Add/Duplicate/Delete are now enabled for `block_entry` rows, but `region_entry`, `boundary_entry`, and `action_entry` are still gated on a `dictionary` parent (`ui/mixins/_tree_crud_ops.py`). Those three are *named*, so each needs a way to supply the name of a newly added entry — a prompt, or an inline edit on a placeholder — which is why they were not swept in with blocks. The boundary edit dialog already covers the most common need.

- **Side-by-side reference *text* editor in compare mode** — compare mode currently shows the reference case as a read-only *tree*; a read-only text editor of the reference file beside the main Editor tab would allow free-form copy/paste of keys and values (today the non-modal Find OpenFOAM Examples preview + "Copy Selection" covers this for example cases, but not for an arbitrary reference case). Revisit as part of a compare-mode update.

- **Give `schemas/turbulence_structure.py` per-file version tags** (parked: it bites only a Foundation 8+ user holding a stale `turbulenceProperties`, and the fix is real work). The wrong-file half is *done*: `KeySchema.only_in_files` and the derivation in that module keep a key out of a dictionary no release supporting it can read. What remains is the tag itself.
  - *The problem.* The module declares `TARGET_FILES = ("turbulenceProperties", "momentumTransport")`, so `_build_file_key_schemas` merges one identical table into both. That is the hazard `docs/foamlore-schema-spec.md` item 2 records, and the reason the *generated* turbulence modules are split into thin per-file bodies over a shared `_turbulence_coeffs.py`; the hand-written module never got the same treatment.
  - *The consequence, measured.* The version-tag oracle's per-file spans say `Foundation v7` + OpenCFD for `constant/turbulenceProperties` and `Foundation v8-v14` for `constant/momentumTransport`, while every key here carries `BOTH`: 108 keys, per the completed oracle measurement (`docs/foamlore-schema-spec.md` item 11). A Foundation v12 user opening a legacy `constant/turbulenceProperties` is told a key is supported on v12, when v12 reads `momentumTransport` instead and does not read that file at all.
  - *The fix.* Not a module split and not 108 hand retags: the labels would have to become release *sets*, derived per file the way `_turbulence_coeffs.build_schemas` already does it from `_TARGET_CHECKOUTS`. A hand-written label-to-label map was considered and rejected, since it encodes the intersection by hand across 275 tag sites and goes stale on the next release.

- **A general directive registry** — `foam/lexer.py` still collapses every `#word` into one `DIRECTIVE` token, and `foam/include_resolver.py` is the codebase's *first* per-directive knowledge. `#remove`, `#calc`, `#codeStream`, `#eval` and the include family could grow into one table instead of the current split between the lexer's blanket token and one module that re-reads the text.

- **The remaining parser failure modes** — three parser defects were fixed by walking the v2606 tutorials rather than reasoning about the grammar (a dictionary inside an entry's value, an entry with no value, a comment between a key and its opening brace), taking the corpus from 288 failing files to 38. The 217 errors left in those 38 files are not a long tail: they are four causes, each with a clear shape, and each deliberately left alone because the fix involves a real trade-off rather than a missing case. Measured over the 4435 dictionary files in `/usr/lib/openfoam/openfoam2606/tutorials`:

  | root cause | errors | files | mainly in |
  |---|---|---|---|
  | `#{ … #}` verbatim code blocks — **fixed 2026-12-05** | 153 | 27 | blockMeshDict, controlDict |
  | a comment inside a multi-line value | 49 | 11 | fvSchemes |
  | `actions ( name { … } )` with *named* entries | 10 | 6 | setFieldsDict, topoSetDict |
  | a comment or bare word in a field-value list | 5 | 3 | setFieldsDict |

  **`#{ … #}`** was the big one, and it was a *lexer* gap rather than a parser one: the C++ inside a `codeExecute #{ … #};` was tokenised as ordinary dictionary text — its braces closed dictionaries, its `;` ended entries, and the damage cascaded to the end of the file (110 of the 153 surfaced as "unexpected EOF"). Fixed on 2026-12-05 without waiting for the directive registry: `foam/lexer.py` reads `#{ … #}` as one `VERBATIM` token, ending at the first `#}` as OpenFOAM's `readVerbatim` does, and the entry becomes a `code` node. Over 61,755 dictionary files in the 15 local tutorial trees no file gained an error and none stopped writing back byte for byte; the v2606 tutorials lost 152 errors in 33 files, and the 3-D view now resolves all 16 vertices of the six angledDuct cases (8 before), whose coordinates are `#eval #{ … #}`. What still fails with a `#{` in it is a different shape: a top-level `#codeStream` written as a directive with its `{ … }` on the next lines (wallMountedHump's `blockMeshDict`, Foundation's trayedPipe), which `_parse_directive_entry` ends at the line break.

  **A comment inside a multi-line value** is the one with a genuine trade-off. `_read_value_text_until_semicolon` ends the value at a depth-0 comment, which is right when the entry ends there and wrong when the value continues on the next line — as in fvSchemes' DEShybrid entry, where every line of a ten-line value carries a trailing comment. Making comments non-terminating would fix those 49, but a file genuinely missing a `;` would then be consumed to EOF instead of failing locally, so the change trades a precise error for a broad one and needs lookahead to do properly. Note 30 of the 49 are *cascade*: six real sites, each resyncing badly and mis-parsing the following lines as entries.

  **Named `actions ( … )`** is a dispatch-table question, not a parsing one: `actions` is registered in `_ANONYMOUS_BLOCK_PARAMS` and so expects `( { … } { … } )`, but `topoSetDict` also permits `( heater { … } )` with a name before each block — the same optional-name lookahead `_OPTIONAL_NAMED_BLOCK_PARAMS` already performs for `sets`/`surfaces`. It is listed here rather than fixed because it lands squarely on the "consolidate the five parenthesized-block dispatch tables" item above, and doing it separately would add a sixth path to the five that item wants to remove.

  Round-trip fidelity is unaffected by any of this: all 4435 files write back byte-identical, before and after the three fixes, because an entry that fails to parse is preserved verbatim as `unknown_raw_entry`. The cost is in the tree view and schema help, which are wrong or absent for the affected entries, not in the file on disk.

- **Retype `shape_mesh.make_shape_mesh`'s geometry dispatch** (moved from `block_mesh_renderer._make_shape_mesh` when the Qt-free geometry split into `ui/panels/shape_mesh.py`) — it currently dispatches on dict keys (`box`, `boxes`, `centre`+`radius`, `p1`+`p2`+`radius`, `origin`+`i`+`j`+`k`, `stl_path`, `planePoint`+`planeNormal`, ...) duck-typed at the call site; this was deliberately left as-is in both refactors. A typed geometry union (e.g. per-kind dataclasses) would let mypy check the dispatch instead of relying on key presence at runtime.

- **Undo hardening**, from a code review of the undo/redo and sampling work (each judged *plausible* rather than confirmed). Fold into the next change that touches undo:
  - **`UndoState.op_active` reset timing is fragile** (`ui/mixins/_undo_ops.py`) — the double-checkpoint guard is cleared by `QTimer.singleShot(0, ...)`, which fires inside a nested event loop (`QMessageBox`/`QDialog.exec`). No current call site opens a dialog between its `_checkpoint_for_undo` and the mutation, so this is latent; a future op that does would let the model's `about_to_change` push a second, mid-mutation snapshot (one edit then needing two undos). Bounding the guard to the synchronous op scope (e.g. a context manager) would remove the timing coupling.
  - **No enforcement that a mutation path checkpoints for undo** (`ui/mixins/_tree_crud_ops.py`, `_tree_sync_ops.py`, `_boundary_ops.py`) — undo coverage rests on ~18 hand-placed `_checkpoint_for_undo` calls plus the `about_to_change` signal for `setData`-driven edits. A future direct-mutation path that forgets its explicit call is silently non-undoable (a later Ctrl+Z jumps past it). A single post-mutation choke point that diffs the prior serialized text, or a coverage test, would make this robust.

Removed on 2026-11-14 after review, so they are not re-added without a new reason: *cells/grading as `block_entry` children* (nothing would consume them; return if the 3-D panel ever shows cells per block), *`#codeStream` body awareness in the include scan* (the C++-header heuristic is exact on the corpus and its failure is benign), and *`_restored_dirty` re-reads disk* (already downgraded to a design note with no known failing input).

## Acknowledgements

- [PyInstaller](https://pyinstaller.org/) — Used to build standalone executables.
- [pyVista](https://pyvista.org/) / [pyvistaqt](https://qtdocs.pyvista.org/) / [VTK](https://vtk.org/) — 3-D viewer for `blockMeshDict` (BSD-3-Clause; pyvistaqt MIT; optional).
- [pytest](https://pytest.org/) / [pytest-qt](https://pytest-qt.readthedocs.io/) — Test framework.
- [ruff](https://docs.astral.sh/ruff/) / [mypy](https://mypy-lang.org/) — Lint and type check.
- [xdotool](https://github.com/jordansissel/xdotool) / [Xephyr](https://www.freedesktop.org/wiki/Software/Xephyr/) — Driving and recording the demo movies in a nested display.
- [Piper](https://github.com/OHF-Voice/piper1-gpl) (voice `en_US-norman-medium`) / [VOICEVOX Nemo](https://voicevox.hiroshiba.jp/nemo/) / [FFmpeg](https://ffmpeg.org/) — The narration of the demo movies, English and Japanese, and their assembly (movie production only; not part of FoDE). See [docs/DEMO_SCRIPTS.md](docs/DEMO_SCRIPTS.md#narration)

Special thanks to the [OpenFOAM Foundation](https://openfoam.org/) and [OpenCFD / ESI Group](https://www.openfoam.com/) and all contributors for developing and maintaining OpenFOAM as free, open-source CFD software.
