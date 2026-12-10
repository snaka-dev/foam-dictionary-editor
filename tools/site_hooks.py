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
leaving a dead link. It also rebases the ``src`` of a raw ``<img>`` onto
the served page, which MkDocs does for Markdown images only. And it opens
a list written directly under a line of text, as GitHub reads it
(``_open_lists``). ``on_post_page`` marks the ``_ja`` pages ``lang="ja"``.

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
_RAW_SRC = re.compile(r"""(<img\b[^>]*?\bsrc=["'])([^"']+)(["'])""", re.I)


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

    markdown = _open_lists(_LINK.sub(fix, markdown))

    # Markdown inside raw HTML is left as written, so MkDocs never rebases a
    # raw <img src="docs/images/x.png">. The path is relative to the source
    # file; the page is served one directory down (README_ja/index.html), and
    # there it pointed at nothing. Rebase it onto the served page here.
    served_dir = posixpath.dirname(page.file.dest_uri) or "."

    def rebase(m: re.Match[str]) -> str:
        target = m.group(2)
        if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith(("#", "/")):
            return m.group(0)
        resolved = posixpath.normpath(posixpath.join(base, target))
        if files.get_file_from_path(resolved) is None:
            return m.group(0)
        return m.group(1) + posixpath.relpath(resolved, served_dir) + m.group(3)

    return _RAW_SRC.sub(rebase, markdown)


_LIST_ITEM = re.compile(r"(?:[-*+]|\d+[.)]) ")
_FENCE = re.compile(r"\s*(```|~~~)")


def _open_lists(markdown: str) -> str:
    """Put the blank line Python-Markdown needs before a list that follows text.

    GitHub starts a list at a ``- `` line wherever it stands; Python-Markdown
    only after a blank line, and otherwise runs the items into the paragraph
    above -- the README's feature lists, each under a bold heading line, came
    out as one block of text with hyphens in it. Only a list at the left
    margin under an unindented line of text is opened: fenced code, tables,
    headings, HTML and anything indented are left as written.
    """
    out: list[str] = []
    fence: str | None = None
    previous = ""
    for line in markdown.split("\n"):
        mark = _FENCE.match(line)
        if mark and (fence is None or mark.group(1) == fence):
            fence = None if fence else mark.group(1)
        elif (
            fence is None
            and _LIST_ITEM.match(line)
            and previous.strip()
            and not previous[0].isspace()
            and not _LIST_ITEM.match(previous)
            and not previous.startswith(("#", "|", "<", ">"))
        ):
            out.append("")
        out.append(line)
        previous = line
    return "\n".join(out)


def on_post_page(output: str, page: Any, config: Any) -> str:
    """Say that a Japanese page is Japanese: the theme writes one language for the site."""
    if page.file.src_uri.endswith("_ja.md"):
        return output.replace('<html lang="en"', '<html lang="ja"', 1)
    return output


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
