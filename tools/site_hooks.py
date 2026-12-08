"""MkDocs hooks for the documentation site (GitHub Pages).

The manuals live at the repository root and in ``docs/``, where GitHub shows
them, but MkDocs wants one directory holding every page. ``on_config``
therefore copies the pages named in ``nav`` (plus ``docs/images/``) into
``docs_dir`` (``.site-src/``) before each build, keeping their
repository-relative paths so every relative link between them still resolves.
Only that directory's own ``.gitignore`` is tracked: MkDocs checks that
``docs_dir`` exists before any hook runs. ``README.md`` becomes the home page.

``on_page_markdown`` points a relative link at the GitHub copy when its
target is not part of the site (``LICENSE``, a source file), instead of
leaving a dead link.

Nothing here imports MkDocs, so mypy can check this file in the dev venv.
Build with ``pip install -r requirements-docs.txt && mkdocs build``.
"""

from __future__ import annotations

import posixpath
import re
import shutil
from pathlib import Path
from typing import Any

_LINK = re.compile(r"(\]\()([^)\s]+)(\))")


def _nav_pages(nav: Any) -> list[str]:
    """Every page path named in ``nav``: the site holds those and no others."""
    if isinstance(nav, str):
        return [nav] if nav.endswith(".md") else []
    if isinstance(nav, dict):
        nav = list(nav.values())
    if isinstance(nav, list):
        return [p for item in nav for p in _nav_pages(item)]
    return []


def on_config(config: Any) -> Any:
    root = Path(config["config_file_path"]).resolve().parent
    staged = Path(config["docs_dir"])
    for old in staged.iterdir():
        if old.name != ".gitignore":
            shutil.rmtree(old) if old.is_dir() else old.unlink()
    for rel in _nav_pages(config["nav"]):
        dest = staged / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / rel, dest)
    shutil.copytree(root / "docs" / "images", staged / "docs" / "images")
    return config


def on_page_markdown(markdown: str, page: Any, config: Any, files: Any) -> str:
    blob = config["repo_url"].rstrip("/") + "/blob/main/"
    base = posixpath.dirname(page.file.src_uri)

    def fix(m: re.Match[str]) -> str:
        target = m.group(2)
        if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith(("#", "/")):
            return m.group(0)
        path, _, anchor = target.partition("#")
        resolved = posixpath.normpath(posixpath.join(base, path))
        if files.get_file_from_path(resolved) is not None:
            return m.group(0)
        url = blob + resolved + ("#" + anchor if anchor else "")
        return m.group(1) + url + m.group(3)

    return _LINK.sub(fix, markdown)


_ID = re.compile(r'\bid="([^"]+)"')
_SAME_PAGE_HREF = re.compile(r'href="#([^"]+)"')


def on_page_content(html: str, page: Any, config: Any, files: Any) -> str:
    """Point GitHub's ``#heading-1`` duplicate-heading links at MkDocs' ``#heading_1``."""
    ids = set(_ID.findall(html))

    def fix(m: re.Match[str]) -> str:
        anchor = m.group(1)
        if anchor not in ids:
            alt = re.sub(r"-(\d+)$", r"_\1", anchor)
            if alt in ids:
                return f'href="#{alt}"'
        return m.group(0)

    return _SAME_PAGE_HREF.sub(fix, html)
