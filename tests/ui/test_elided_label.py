# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""ElidedLabel, and the comparison banner that widened the window without it."""
from __future__ import annotations

from ui.widgets.elided_label import ElidedLabel

LONG = "/a/very/deep/folder/" + "x" * 300 + "/caseRef"


def test_it_asks_for_next_to_no_width_and_keeps_the_whole_text_on_the_tooltip(qapp, qt_widget):
    label = qt_widget(ElidedLabel())
    label.set_full_text(LONG)
    assert label.minimumSizeHint().width() <= 40
    assert label.toolTip() == LONG and label.full_text() == LONG


def test_the_text_is_shortened_in_the_middle_to_the_width_given(qapp, qt_widget):
    label = qt_widget(ElidedLabel())
    label.set_full_text(LONG)
    label.resize(200, 20)
    label.show()
    qapp.processEvents()
    shown = label.text()
    assert shown != LONG and "…" in shown
    assert shown.startswith("/a/") and shown.endswith("caseRef")
    assert label.fontMetrics().horizontalAdvance(shown) <= 200


def test_comparing_with_a_case_in_a_deep_folder_does_not_widen_the_window(main_window, tmp_path):
    """The banner held the full path in a plain label: 1200 px became 1497 px."""
    case = tmp_path / "case"
    (case / "system").mkdir(parents=True)
    ref = tmp_path.joinpath(*["a_deep_folder_name"] * 16, "ref")
    (ref / "system").mkdir(parents=True)
    main_window._load_case_dir(str(case))
    before = main_window.minimumSizeHint().width()
    main_window._start_comparison_with(str(ref))
    assert main_window._diff_dir_label.full_text() == str(ref)
    assert "ref" in main_window._diff_path_label.text()
    assert main_window.minimumSizeHint().width() <= before + 200
    assert main_window.minimumSizeHint().width() < 1200
