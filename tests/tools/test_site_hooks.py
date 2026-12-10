# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""tools/site_hooks.py: links and images resolve on the documentation site."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import site_hooks  # noqa: E402

_CONFIG = {"repo_url": "https://example.org/repo"}


class _Files:
    def __init__(self, *paths: str) -> None:
        self._paths = set(paths)

    def get_file_from_path(self, path: str):
        return object() if path in self._paths else None


def _page(src_uri: str, dest_uri: str):
    return SimpleNamespace(file=SimpleNamespace(src_uri=src_uri, dest_uri=dest_uri))


_IMG = '<p>\n<img src="docs/images/a.png" width="32%" alt="x">\n</p>\n'
_FILES = _Files("docs/images/a.png", "USER_GUIDE.md")


def test_raw_img_is_rebased_for_a_page_served_in_its_own_directory():
    out = site_hooks.on_page_markdown(
        _IMG, _page("README_ja.md", "README_ja/index.html"), _CONFIG, _FILES
    )
    assert 'src="../docs/images/a.png" width="32%"' in out


def test_raw_img_on_the_home_page_is_unchanged():
    out = site_hooks.on_page_markdown(_IMG, _page("README.md", "index.html"), _CONFIG, _FILES)
    assert out == _IMG


def test_raw_img_in_a_subdirectory_page():
    markdown = '<img src="images/a.png">'
    out = site_hooks.on_page_markdown(
        markdown, _page("docs/SCREENSHOTS.md", "docs/SCREENSHOTS/index.html"), _CONFIG, _FILES
    )
    assert out == '<img src="../images/a.png">'


def test_raw_img_elsewhere_is_left_alone():
    for src in ("https://example.org/a.png", "/abs/a.png", "docs/images/missing.png"):
        markdown = f'<img src="{src}">'
        out = site_hooks.on_page_markdown(
            markdown, _page("README_ja.md", "README_ja/index.html"), _CONFIG, _FILES
        )
        assert out == markdown


def test_markdown_links_behave_as_before():
    markdown = "[guide](USER_GUIDE.md#x) [licence](LICENSE) ![shot](docs/images/a.png)"
    out = site_hooks.on_page_markdown(
        markdown, _page("README_ja.md", "README_ja/index.html"), _CONFIG, _FILES
    )
    assert out == (
        "[guide](USER_GUIDE.md#x) [licence](https://example.org/repo/blob/main/LICENSE) "
        "![shot](docs/images/a.png)"
    )


def test_list_directly_under_text_is_opened():
    markdown = "**Files**\n- one\n- two\n\nNext.\n"
    assert site_hooks._open_lists(markdown) == "**Files**\n\n- one\n- two\n\nNext.\n"


def test_lists_that_need_nothing_are_left_alone():
    for markdown in (
        "Text.\n\n- one\n- two\n",
        "- one\n  - nested\n- two\n1. first\n2. second\n",
        "```bash\necho x\n- not a list\n```\n",
        "    indented code\n- item\n",
        "| a |\n- item\n",
        "# Heading\n- item\n",
        "a - b\nc -d\n",
    ):
        assert site_hooks._open_lists(markdown) == markdown


def test_japanese_pages_are_marked_japanese():
    html = '<!doctype html>\n<html lang="en" class="no-js">'
    ja = SimpleNamespace(file=SimpleNamespace(src_uri="docs/SCREENSHOTS_ja.md"))
    en = SimpleNamespace(file=SimpleNamespace(src_uri="README.md"))
    assert '<html lang="ja"' in site_hooks.on_post_page(html, ja, _CONFIG)
    assert site_hooks.on_post_page(html, en, _CONFIG) == html
