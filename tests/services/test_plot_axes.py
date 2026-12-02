"""The column a data set is plotted against by default (plot_data.default_x_column)."""
from __future__ import annotations

import math
from pathlib import Path

from services.plot_data import Table, default_x_column, find_sources, load_source
from services.plot_spec import PlotSpec, Series, resolve

NAN = float("nan")


def _table(names, *columns):
    return Table(names=list(names), columns=[list(c) for c in columns])


class TestDefaultXColumn:
    def test_a_line_along_y_is_plotted_against_y(self):
        t = _table("x y z p".split(), [0.5, 0.5, 0.5], [0, 0.5, 1], [0.05] * 3, [1, 2, 3])
        assert default_x_column(t) == "y"

    def test_a_line_along_x_keeps_x(self):
        t = _table("x y z p".split(), [0, 0.5, 1], [0.5] * 3, [0.05] * 3, [1, 2, 3])
        assert default_x_column(t) == "x"

    def test_a_diagonal_line_takes_the_coordinate_that_varies_most(self):
        t = _table("x y z p".split(), [0, 0.1, 0.2], [0, 0.5, 1], [0, 0, 0], [1, 2, 3])
        assert default_x_column(t) == "y"

    def test_a_single_point_keeps_the_first_column(self):
        t = _table("x y z p".split(), [1.0], [2.0], [3.0], [4.0])
        assert default_x_column(t) == "x"

    def test_missing_values_are_ignored(self):
        t = _table("x y z p".split(), [0.5, NAN], [0, 1], [0, NAN], [1, 2])
        assert default_x_column(t) == "y"

    def test_anything_else_keeps_its_first_column(self):
        assert default_x_column(_table(["Time", "p"], [0, 1], [2, 3])) == "Time"
        assert default_x_column(_table(["position", "y", "z"], [0, 1], [0, 5], [0, 9])) == "position"
        assert default_x_column(_table([])) == ""


def _xyz_case(root: Path) -> Path:
    """A cavity-style vertical line written with `axis xyz` (OpenCFD, no header)."""
    case = root / "cavity"
    d = case / "postProcessing" / "singleGraph" / "0.5"
    d.mkdir(parents=True)
    rows = [(0.5, y / 4, 0.05, 0.0, y / 4 - 0.5, 0.0, 0.0) for y in range(5)]
    (d / "YprofileX05_p_U.xy").write_text("".join(" ".join(map(str, r)) + "\n" for r in rows))
    return case


def test_the_reader_names_xyz_and_a_vertical_line_resolves_against_y(tmp_path):
    case = _xyz_case(tmp_path)
    src = next(s for s in find_sources(str(case)) if "Yprofile" in s.key)
    assert load_source(src).names[:3] == ["x", "y", "z"]
    spec = PlotSpec(series=[Series(case_dir=str(case), key=src.key, column="U_x")])
    (line,) = resolve(spec).series
    assert line.x_name == "y"
    assert list(line.x) == [0.0, 0.25, 0.5, 0.75, 1.0]
    assert not all(math.isclose(v, line.x[0]) for v in line.x)


def test_a_chosen_x_column_still_wins(tmp_path):
    case = _xyz_case(tmp_path)
    src = next(s for s in find_sources(str(case)) if "Yprofile" in s.key)
    spec = PlotSpec(series=[Series(case_dir=str(case), key=src.key, column="U_x", x_column="x")])
    (line,) = resolve(spec).series
    assert line.x_name == "x"
