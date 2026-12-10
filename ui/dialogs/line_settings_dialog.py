# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
"""Plot Results' Line Settings…: one line's legend text, x column, style and
transform -- ``(value - shift) / scale``, to normalise or shift a line.

Modal and small: it edits one :class:`services.plot_spec.Series` and holds
no plotting logic. Every field has a default state -- an empty label is the
automatic legend text, the default colour is matplotlib's colour cycle --
and the dialog writes the empty value for it, so a saved plot keeps
following the defaults rather than freezing them.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QIcon, QPixmap, QShowEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from i18n import tr
from services.plot_spec import LINESTYLES, MARKERS, Series, valid_scale, valid_shift
from ui.label_fit import fit_dialog, fit_dialog_once
from ui.plain_text import PlainDialog
from ui.theme import colors


def _linestyle_names() -> dict[str, str]:
    names = {
        "": tr("Default (solid)"),
        "-": tr("Solid"),
        "--": tr("Dashed"),
        ":": tr("Dotted"),
        "-.": tr("Dash-dot"),
        "none": tr("None (markers only)"),
    }
    assert tuple(names) == LINESTYLES
    return names


def _marker_names() -> dict[str, str]:
    names = {
        "": tr("None"),
        "o": tr("Circle"),
        "s": tr("Square"),
        "^": tr("Triangle up"),
        "v": tr("Triangle down"),
        "D": tr("Diamond"),
        "x": tr("Cross"),
        "+": tr("Plus"),
        ".": tr("Point"),
    }
    assert tuple(names) == MARKERS
    return names


class LineSettingsDialog(PlainDialog):
    """Edit one plotted line; :meth:`apply_to` writes the result back."""

    def __init__(
        self,
        series: Series,
        x_choices: list[str],
        automatic_label: str,
        parent: QWidget | None = None,
        times: list[str] | None = None,
        *,
        default_x: str | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Line Settings"))
        self.setMinimumWidth(420)
        self._color = series.color
        form = QFormLayout()

        self.label_edit = QLineEdit(series.label)
        self.label_edit.setPlaceholderText(automatic_label)
        self.label_edit.setToolTip(tr("Leave empty for the automatic legend text"))
        form.addRow(tr("Legend label:"), self.label_edit)

        self.x_combo = QComboBox()
        # The data set's default: its first column, or the coordinate a line
        # sampled with `axis xyz` runs along (plot_data.default_x_column).
        first = default_x if default_x is not None else (x_choices[0] if x_choices else "")
        self.x_combo.addItem(tr("{name} (default)").format(name=first), "")
        for name in x_choices:
            if name not in (series.column, first):
                self.x_combo.addItem(name, name)
        index = self.x_combo.findData(series.x_column if series.x_column != first else "")
        self.x_combo.setCurrentIndex(max(index, 0))
        form.addRow(tr("X column:"), self.x_combo)

        # A sampled line's written times, latest first; empty data is
        # "Latest", which follows the run as it writes more.
        self.time_combo: QComboBox | None = None
        if times:
            self.time_combo = QComboBox()
            self.time_combo.addItem(tr("Latest ({time})").format(time=times[-1]), "")
            for t in reversed(times):
                self.time_combo.addItem(t, t)
            index = self.time_combo.findData(series.time or "")
            self.time_combo.setCurrentIndex(max(index, 0))
            self.time_combo.setToolTip(
                tr("Which written time of this sampled line to plot. The Time slider "
                   "below the plot moves every sampled line together instead.")
            )
            form.addRow(tr("Sample time:"), self.time_combo)

        color_row = QHBoxLayout()
        self.color_btn = QPushButton()
        self.color_btn.clicked.connect(self._choose_color)
        self.auto_color_btn = QPushButton(tr("Default"))
        self.auto_color_btn.clicked.connect(lambda: self._set_color(""))
        color_row.addWidget(self.color_btn, 1)
        color_row.addWidget(self.auto_color_btn)
        form.addRow(tr("Colour:"), color_row)
        self._set_color(series.color)

        self.style_combo = QComboBox()
        for key, name in _linestyle_names().items():
            self.style_combo.addItem(name, key)
        self.style_combo.setCurrentIndex(max(self.style_combo.findData(series.linestyle), 0))
        form.addRow(tr("Line style:"), self.style_combo)

        self.marker_combo = QComboBox()
        for key, name in _marker_names().items():
            self.marker_combo.addItem(name, key)
        self.marker_combo.setCurrentIndex(max(self.marker_combo.findData(series.marker), 0))
        form.addRow(tr("Marker:"), self.marker_combo)

        self.width_spin = QDoubleSpinBox()
        self.width_spin.setRange(0.0, 10.0)
        self.width_spin.setSingleStep(0.5)
        self.width_spin.setDecimals(1)
        # 0 reads "Default": matplotlib's default width.
        self.width_spin.setSpecialValueText(tr("Default"))
        self.width_spin.setValue(series.linewidth or 0.0)
        form.addRow(tr("Line width:"), self.width_spin)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._build_transform(series))

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self._check_transform()

    def _build_transform(self, series: Series) -> QGroupBox:
        box = QGroupBox(tr("Transform"))
        grid = QFormLayout(box)
        hint = QLabel(tr("Each value is drawn as (value \u2212 shift) \u00f7 scale. "
                         "Empty leaves it unchanged. Arithmetic is allowed, "
                         "e.g. 0.5*1.2*10^2."))
        hint.setWordWrap(True)
        grid.addRow(hint)
        self.transform_hint = hint

        def edit(text: str) -> QLineEdit:
            e = QLineEdit(text)
            e.textChanged.connect(self._check_transform)
            return e

        self.shift_edit = edit(series.shift)
        self.shift_edit.setPlaceholderText("0")
        self.scale_edit = edit(series.scale)
        self.scale_edit.setPlaceholderText("1")
        self.x_shift_edit = edit(series.x_shift)
        self.x_shift_edit.setPlaceholderText("0")
        self.x_scale_edit = edit(series.x_scale)
        self.x_scale_edit.setPlaceholderText("1")
        for label, shift, scale in (
            (tr("Values:"), self.shift_edit, self.scale_edit),
            (tr("X column:"), self.x_shift_edit, self.x_scale_edit),
        ):
            row = QHBoxLayout()
            row.addWidget(QLabel(tr("shift")))
            row.addWidget(shift, 1)
            row.addWidget(QLabel(tr("scale")))
            row.addWidget(scale, 1)
            grid.addRow(label, row)

        self.transform_all_check = QCheckBox(tr("Use this transform for every plotted line"))
        grid.addRow(self.transform_all_check)
        self.transform_error = QLabel()
        self.transform_error.setWordWrap(True)
        self.transform_error.setStyleSheet(f"color: {colors().warning_text};")
        self.transform_error.hide()
        grid.addRow(self.transform_error)
        return box

    def _check_transform(self) -> None:
        bad = [e for e in (self.shift_edit, self.x_shift_edit) if not valid_shift(e.text())]
        bad += [e for e in (self.scale_edit, self.x_scale_edit) if not valid_scale(e.text())]
        for e in (self.shift_edit, self.scale_edit, self.x_shift_edit, self.x_scale_edit):
            e.setStyleSheet(f"color: {colors().warning_text};" if e in bad else "")
        self.transform_error.setText(
            tr("Not a number: use digits, + \u2212 * / ^, brackets and pi. "
               "A scale cannot be 0.") if bad else ""
        )
        if self.transform_error.isHidden() == bool(bad):
            self.transform_error.setVisible(bool(bad))
            if self.isVisible():
                self._refit()
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok is not None:
            ok.setEnabled(not bad)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        fit_dialog_once(self)

    def _refit(self) -> None:
        # A wrapped label measures its height at a width Qt guesses, so the
        # message appearing in a shown dialog squeezed both texts in the box
        # and clipped them. Lay out first, so the label has its real width.
        layout = self.layout()
        if layout is not None:
            layout.activate()
        for label in (self.transform_hint, self.transform_error):
            label.setMinimumHeight(0)
        fit_dialog(self)

    def _set_color(self, color: str) -> None:
        # A swatch icon rather than a stylesheet background: a style paints
        # its own gradient over a button's background, and #d62728 came out
        # a washed-out pink.
        self._color = color
        if color:
            swatch = QPixmap(28, 14)
            swatch.fill(QColor(color))
            self.color_btn.setIcon(QIcon(swatch))
            self.color_btn.setText(color)
        else:
            self.color_btn.setIcon(QIcon())
            self.color_btn.setText(tr("Default (the colour cycle)"))

    def _choose_color(self) -> None:
        chosen = QColorDialog.getColor(QColor(self._color or "#1f77b4"), self, tr("Line Colour"))
        if chosen.isValid():
            self._set_color(chosen.name())

    def apply_to(self, series: Series) -> None:
        """Write the dialog's values into *series*."""
        series.label = self.label_edit.text().strip()
        series.x_column = self.x_combo.currentData() or ""
        if self.time_combo is not None:
            series.time = self.time_combo.currentData() or None
        series.color = self._color
        series.linestyle = self.style_combo.currentData() or ""
        series.marker = self.marker_combo.currentData() or ""
        # A line with no line and no marker would draw nothing at all.
        if series.linestyle == "none" and not series.marker:
            series.marker = "o"
        series.linewidth = self.width_spin.value() or None
        self.apply_transform_to(series)

    @property
    def transform_all(self) -> bool:
        """Whether the transform is meant for every plotted line."""
        return self.transform_all_check.isChecked()

    def apply_transform_to(self, series: Series) -> None:
        """Write only the dialog's transform into *series*."""
        series.shift = self.shift_edit.text().strip()
        series.scale = self.scale_edit.text().strip()
        series.x_shift = self.x_shift_edit.text().strip()
        series.x_scale = self.x_scale_edit.text().strip()
