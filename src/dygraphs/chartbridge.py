"""A chartbridge client: chartir, the format chartbridge reads matplotlib into, to a Dygraph.

Needs the ``matplotlib`` extra (``pip install dygraphs[matplotlib]``).
"""

from __future__ import annotations

import datetime
import math
import re
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from chartbridge import ir
from chartbridge.client import ChartClient, Unsupported

if TYPE_CHECKING:
    from collections.abc import Sequence

    from typing_extensions import Self

    from dygraphs.dygraph import Dygraph

__all__ = ["DygraphClient"]

#: chartir dash name -> dygraphs stroke pattern.
PATTERNS = {
    "solid": "solid",
    "dashed": "dashed",
    "dotted": "dotted",
    "dashdot": "dotdash",
}
#: chartir shape (Vega-Lite, else Plotly names) -> dygraphs point shape.
SHAPES = {
    "circle": "dot",
    "square": "square",
    "diamond": "diamond",
    "diamond-tall": "diamond",
    "triangle-up": "triangle",
    "cross": "plus",
    "cross-thin": "plus",
    "x": "ex",
    "x-thin": "ex",
    "pentagon": "pentagon",
    "hexagon": "hexagon",
    "star": "star",
}
#: `ir.Axis.time_unit` -> dygraphs periodicity.
PERIODICITIES = {
    "year": "yearly",
    "quarter": "quarterly",
    "month": "monthly",
    "week": "weekly",
    "day": "daily",
}
#: Points to CSS pixels.
PX_PER_PT = 96 / 72


class DygraphClient(ChartClient):
    """Build a `Dygraph` from chartir, through chartbridge's target protocol.

    dygraphs draws series on one shared x column. The client puts the x values
    of all series together; a series has no value (null) at the x values of the
    others. Areas, bands and error bars become dygraphs custom bars
    ``[low, value, high]``: the value of an area is its edge away from zero. As
    soon as one series has custom bars, all series get them, as dygraphs
    requires. Categories on x take the positions 0, 1, 2, ... in the order they
    first appear, as in matplotlib, and their names show on the ticks and in the
    legend. dygraphs has one x axis and the y axes "y" and "y2". Hollow
    markers (`ir.Line.filled`, `markerfill`) are drawn filled. Error bars at
    some points only (``errorevery``) give a band that narrows to the line
    between them, as dygraphs joins the ends of neighbouring points.

    `to_dygraph()` returns the chart. `to_config()` is its `Dygraph.to_dict()`,
    with the changes from `update_config`; the data is inside the config, so
    `to_data()` is None. A method that raises `Unsupported` changes nothing.
    """

    def __init__(self) -> None:
        super().__init__()
        self._series: list[dict[str, Any]] = []
        self._shadings: list[dict[str, Any]] = []
        self._events: list[dict[str, Any]] = []
        self._limits: list[dict[str, Any]] = []
        self._annotations: list[dict[str, Any]] = []
        self._labels: dict[str, str] = {}
        self._ranges: dict[str, tuple[float, float]] = {}
        self._auto_ranges: dict[str, tuple[float, float]] = {}
        self._window: tuple[Any, Any] | None = None
        self._window_auto = False
        self._periodicity: str | None = None
        self._legend: list[str] | None = None
        self._fill_alpha: float | None = None
        self._dates: bool | None = None
        self._logscale: set[str] = set()
        self._tickers: dict[str, str] = {}
        self._formatters: dict[str, str] = {}
        self._categories: dict[str, int] = {}
        self._date_formats: dict[str, str] = {}
        self._grid: set[str] = set()
        self._hidden_labels: set[str] = set()

    # marks ------------------------------------------------------------------------

    def line(self, mark: ir.Line) -> Self:
        """Add a series drawn as a line, with markers if it has a shape."""
        options = self._line_options(mark)
        self._add("line", mark, list(mark.y), options)
        return self

    def point(self, mark: ir.Point) -> Self:
        """Add a series drawn as markers only."""
        if mark.sizes or mark.colors:
            raise Unsupported("DygraphClient cannot show points of different sizes")
        options = {"stroke_width": 0, **_marker(mark.shape, mark.size)}
        self._add("point", mark, list(mark.y), options)
        return self

    def area(self, mark: ir.Area) -> Self:
        """Add a filled area between its two edges.

        An area with one edge on zero is a filled line (`fill_graph`) through
        the other edge, if no series has custom bars. Otherwise the area is a
        band ``[low, high, high]`` with no line.
        """
        if mark.orient != "vertical":
            raise Unsupported("DygraphClient cannot show a horizontal area")
        if mark.interpolate not in ("linear", "step-after"):
            raise Unsupported(f"DygraphClient cannot show steps {mark.interpolate!r}")
        _check_pattern(mark)
        alpha = _alpha(mark.color)
        if self._fill_alpha not in (None, alpha):
            raise Unsupported("DygraphClient cannot show fills of different opacity")
        top = [b + h for b, h in zip(mark.bottom, mark.height, strict=True)]
        low = [min(pair) for pair in zip(mark.bottom, top, strict=True)]
        high = [max(pair) for pair in zip(mark.bottom, top, strict=True)]
        width = _px(mark.linewidth) if mark.edgecolor else 0
        on_zero = not any(low) or not any(high)
        if not on_zero:
            self._check_no_stack()
        # The value is the edge away from zero: the low one for an area below zero.
        value = low if not any(high) else high
        options: dict[str, Any] = {"stroke_width": width}
        if mark.interpolate == "step-after":
            options["step_plot"] = True
        self._add("area", mark, value, options, low=low, high=high)
        self._series[-1]["on_zero"] = on_zero
        self._fill_alpha = alpha
        return self

    def bar(self, mark: ir.Bar) -> Self:
        """Add a series drawn with the bar plotter (`Dygraph.bar_series`)."""
        _check_bar(mark)
        self._add("bar", mark, list(mark.height), {})
        return self

    def dodge(self, group: ir.Group) -> Self:
        """Add bar series side by side, with dygraphs' multi-column plotter.

        The parts share their x positions; dygraphs sets them side by side in
        their order (`Dygraph.multi_column_group`).
        """
        parts = [part for part in group.marks if isinstance(part, ir.Bar)]
        if len(parts) != len(group.marks):
            raise Unsupported("DygraphClient dodges plain bars only")
        for part in parts:
            _check_bar(part)
            _check_axes(part)
            self._check_x(list(part.x))
        if len({part.yaxis for part in parts}) > 1:
            raise Unsupported("DygraphClient cannot dodge bars on two y axes")
        before, categories = len(self._series), dict(self._categories)
        try:
            for part in parts:
                self._add("dodge", part, list(part.height), {})
        except Unsupported:
            del self._series[before:]  # a method that raises changes nothing
            self._categories = categories
            raise
        names = [s["name"] for s in self._series[before:]]
        for s in self._series[before:]:
            s["group"] = names
        return self

    def stack(self, group: ir.Group) -> Self:
        """Add areas or bars stacked on each other, from the lowest up.

        A chart whose only series are one stack of areas uses dygraphs'
        ``stackedGraph``; otherwise the stack is a group with a stacking plotter
        (`Dygraph.stacked_ribbon_group`, `Dygraph.stacked_bar_group`). dygraphs
        draws the first column on top, so the parts take their columns from the
        top part down; the legend lists them in that order.
        dygraphs stacks no series with custom bars, so a stack cannot share a
        chart with bands or error bars.
        """
        parts = [p for p in group.marks if isinstance(p, ir.Area | ir.Bar)]
        kinds = {type(p) for p in parts}
        if len(parts) != len(group.marks) or len(kinds) != 1:
            raise Unsupported("DygraphClient stacks plain areas or plain bars only")
        kind = "stack-bar" if kinds == {ir.Bar} else "stack-area"
        if any(s["low"] is not None and not s.get("on_zero") for s in self._series):
            raise Unsupported(
                "DygraphClient cannot stack series next to bands or error bars"
            )
        alphas = set()
        for part in parts:
            _check_axes(part)
            self._check_x(list(part.x))
            _check_pattern(part)
            if isinstance(part, ir.Bar):
                if part.orient != "vertical" or part.colors:
                    raise Unsupported("DygraphClient stacks plain vertical bars only")
            elif part.orient != "vertical":
                raise Unsupported("DygraphClient cannot stack horizontal areas")
            elif part.interpolate != "linear":
                raise Unsupported("DygraphClient cannot stack stepped areas")
            else:
                alphas.add(_alpha(part.color))
        if any(b != 0 for b in parts[0].bottom):
            raise Unsupported("DygraphClient stacks from zero only")
        if len({p.yaxis for p in parts}) > 1:
            raise Unsupported("DygraphClient cannot stack across two y axes")
        if len(alphas | ({self._fill_alpha} - {None})) > 1:
            raise Unsupported("DygraphClient cannot show fills of different opacity")
        before, categories = len(self._series), dict(self._categories)
        try:
            for part in parts:
                width = 0
                if isinstance(part, ir.Area) and part.edgecolor:
                    width = _px(part.linewidth)
                options = {} if kind == "stack-bar" else {"stroke_width": width}
                self._add(kind, part, list(part.height), options)
        except Unsupported:
            del self._series[before:]  # a method that raises changes nothing
            self._categories = categories
            raise
        names = [s["name"] for s in self._series[before:]]
        for s in self._series[before:]:
            s["group"] = names
        if alphas:
            self._fill_alpha = alphas.pop()
        return self

    def stem(self, group: ir.Group) -> Self:
        """Add a stem plot with dygraphs' stem plotter (`Dygraph.stem_series`).

        The stems start at zero; the base line becomes a limit at zero, across
        the whole plot. dygraphs draws the heads as small hollow circles in the
        colour of the stems.
        """
        heads = [m for m in group.marks if isinstance(m, ir.Point)]
        rules = [m for m in group.marks if isinstance(m, ir.Rule)]
        stems = [r for r in rules if r.x == r.x2]
        bases = [r for r in rules if r.x != r.x2]
        if len(heads) != 1 or len(heads) + len(rules) != len(group.marks):
            raise Unsupported("DygraphClient shows stems with heads only")
        head = heads[0]
        tops = {(r.x, r.y2) for r in stems}
        if any(r.y != 0 for r in stems) or tops != set(
            zip(head.x, head.y, strict=True)
        ):
            raise Unsupported("DygraphClient shows stems from zero to their heads only")
        if any(b.y != 0 or b.yaxis != "y" for b in bases):
            raise Unsupported("DygraphClient shows the base of stems at zero only")
        color = stems[0].color if stems else head.color
        self._add("stem", replace(head, color=color), list(head.y), {})
        for base in bases:
            line = {"color": _css(base.color), "stroke_pattern": _pattern(base.dash)}
            self._limits.append({"value": 0, **line})
        return self

    def errorbar(self, mark: ir.ErrorBar) -> Self:
        """Add error bars without a mark, as a band with no line."""
        low, high = _yerrors(mark)
        self._check_no_stack()
        middle = [(lo + hi) / 2 for lo, hi in zip(low, high, strict=True)]
        self._add("errorbar", mark, middle, {"stroke_width": 0}, low=low, high=high)
        return self

    def with_errors(self, group: ir.Group) -> Self:
        """Add a line or points with their error bars as custom bars."""
        host, errors = group.marks
        if not isinstance(host, ir.Line | ir.Point) or not isinstance(
            errors, ir.ErrorBar
        ):
            raise Unsupported("DygraphClient attaches error bars to a line or points")
        low, high = _yerrors(errors)
        self._check_no_stack()
        # With errorevery, the error bars stand at some of the host's x only.
        ends = dict(zip(errors.x, zip(low, high, strict=True), strict=True))
        if not set(ends) <= set(host.x):
            raise Unsupported("DygraphClient cannot show error bars off their mark")
        self.line(host) if isinstance(host, ir.Line) else self.point(host)
        self._series[-1].update(
            low=[ends.get(x, (None, None))[0] for x in host.x],
            high=[ends.get(x, (None, None))[1] for x in host.x],
        )
        return self

    def rule(self, mark: ir.Rule) -> Self:
        """Add a vertical line across the plot as an event, a horizontal one as a limit."""
        _check_axes(mark)
        across_y = mark.yref == "axes" and (mark.y, mark.y2) == (0, 1)
        across_x = mark.xref == "axes" and (mark.x, mark.x2) == (0, 1)
        line = {
            "label": mark.label,
            "color": _css(mark.color),
            "stroke_pattern": _pattern(mark.dash or "solid"),
        }
        if mark.xref == "data" and mark.x == mark.x2 and across_y:
            self._check_x([mark.x])
            self._events.append({"x": self._position(mark.x), **line})
        elif mark.yref == "data" and mark.y == mark.y2 and across_x:
            if mark.yaxis != "y":
                raise Unsupported("DygraphClient cannot show a limit on the y2 axis")
            self._limits.append({"value": mark.y, **line})
        else:
            raise Unsupported(
                "DygraphClient shows only lines across the whole plot (axvline, axhline)"
            )
        return self

    def rect(self, mark: ir.Rect) -> Self:
        """Add a band across the plot (axvspan, axhspan) as a shading."""
        _check_axes(mark)
        if mark.color is None:
            raise Unsupported("DygraphClient cannot show a rectangle without fill")
        _check_pattern(mark)
        if mark.edgecolor is not None and mark.edgecolor[:7] != mark.color[:7]:
            raise Unsupported("DygraphClient cannot show the edge of a shading")
        fill = _css(mark.color)
        if mark.xref == "data" and mark.yref == "axes" and (mark.y, mark.y2) == (0, 1):
            self._check_x([mark.x, mark.x2])
            shading = {
                "from_": self._position(mark.x),
                "to": self._position(mark.x2),
                "color": fill,
                "axis": "x",
            }
        elif (
            mark.yref == "data" and mark.xref == "axes" and (mark.x, mark.x2) == (0, 1)
        ):
            if mark.yaxis != "y":
                raise Unsupported("DygraphClient cannot shade on the y2 axis")
            shading = {"from_": mark.y, "to": mark.y2, "color": fill, "axis": "y"}
        else:
            raise Unsupported(
                "DygraphClient shows only rectangles across the whole plot "
                "(axvspan, axhspan)"
            )
        self._shadings.append(shading)
        return self

    def text(self, mark: ir.Text) -> Self:
        """Add a text that sits on a data point of a series as an annotation.

        The point is the arrow's tip if the text has an arrow, else the text's
        anchor. dygraphs draws an annotation as a small box on the point, with
        the text as its tooltip too; other texts are problems.
        """
        _check_axes(mark)
        if mark.xref != "data" or mark.yref != "data":
            raise Unsupported("DygraphClient shows only texts on a data point")
        x, y = mark.x, mark.y
        if mark.arrow_x is not None and mark.arrow_y is not None:
            x, y = mark.arrow_x, mark.arrow_y
        x = self._position(x)
        series = self._series_at(x, y, mark.yaxis)
        if series is None:
            raise Unsupported(
                f"DygraphClient shows only texts on a data point of a series: {mark.text!r}"
            )
        self._annotations.append(
            {
                "x": x,
                "text": mark.text,
                "tooltip": mark.text,
                "series": series,
                # dygraphs' box is 16 px wide unless told: about 7 px a letter.
                "width": 7 * len(mark.text) + 8,
            }
        )
        return self

    # axes and texts ---------------------------------------------------------------

    def set_title(self, title: str) -> Self:
        """Set the chart title."""
        self._labels["title"] = title
        return self

    def set_xlabel(self, label: str, xaxis: str = "x") -> Self:
        """Set the x-axis label."""
        _check_xaxis(xaxis)
        self._labels["x"] = label
        return self

    def set_ylabel(self, label: str, yaxis: str = "y") -> Self:
        """Set the label of the y axis or, with ``yaxis="y2"``, of the twin axis."""
        _check_yaxis(yaxis)
        self._labels[yaxis] = label
        return self

    def set_xlim(
        self, left: Any, right: Any, xaxis: str = "x", auto: bool = False
    ) -> Self:
        """Set the shown x range, dygraphs' ``dateWindow``.

        With `auto`, the range followed the data: dygraphs then fits the range
        to the data itself, unless the chart has bars, which dygraphs' fit would
        cut in half at both ends.
        """
        _check_xaxis(xaxis)
        self._check_x([left, right])
        if left > right:
            raise Unsupported("DygraphClient cannot show an inverted x axis")
        self._window = (left, right)
        self._window_auto = auto
        return self

    def set_ylim(
        self, bottom: Any, top: Any, yaxis: str = "y", auto: bool = False
    ) -> Self:
        """Set the value range of the y axis or the twin axis.

        With `auto`, the range is left to dygraphs, as in `set_xlim`.
        """
        _check_yaxis(yaxis)
        if bottom > top:
            raise Unsupported("DygraphClient cannot show an inverted y axis")
        if auto:
            self._ranges.pop(yaxis, None)
            self._auto_ranges[yaxis] = (bottom, top)
        else:
            self._ranges[yaxis] = (bottom, top)
        return self

    def set_xscale(self, value: str, xaxis: str = "x") -> Self:
        """Show the x axis on a log scale; dygraphs has no other scale."""
        _check_xaxis(xaxis)
        if value != "log":
            raise Unsupported(f"DygraphClient cannot show an x scale {value!r}")
        if self._dates:
            raise Unsupported("DygraphClient cannot show dates on a log scale")
        self._logscale.add("x")
        return self

    def set_yscale(self, value: str, yaxis: str = "y") -> Self:
        """Show a y axis on a log scale; dygraphs has no other scale."""
        _check_yaxis(yaxis)
        if value != "log":
            raise Unsupported(f"DygraphClient cannot show a y scale {value!r}")
        self._logscale.add(yaxis)
        return self

    def set_xformat(
        self,
        template: str,
        xaxis: str = "x",
        *,
        factor: float = 1.0,
        auto: bool = False,
    ) -> Self:
        """Format the x tick labels and hover values; see `set_yformat`."""
        _check_xaxis(xaxis)
        if self._dates:
            # A strftime format (DateFormatter): tick labels only, so that the
            # hover value keeps dygraphs' full date.
            self._date_formats["x"] = _strftime(template)
            return self
        self._formatters["x"] = _formatter(template, factor, auto, "x")
        return self

    def set_yformat(
        self,
        template: str,
        yaxis: str = "y",
        *,
        factor: float = 1.0,
        auto: bool = False,
    ) -> Self:
        """Format the tick labels and hover values of a y axis.

        The Python format string becomes one JS function, used as dygraphs'
        ``axisLabelFormatter`` and ``valueFormatter``. It knows the format
        types f, %, e, d and g (or none), a sign, and "," or "_" grouping.
        With `factor`, it shows the value times the factor; with `auto`, the
        decimals follow the shown range, as matplotlib's do.
        """
        _check_yaxis(yaxis)
        self._formatters[yaxis] = _formatter(template, factor, auto, yaxis)
        return self

    def set_xticks(
        self, ticks: Sequence[float], labels: Sequence[str], xaxis: str = "x"
    ) -> Self:
        """Show names at fixed x ticks, through a dygraphs ticker function."""
        _check_xaxis(xaxis)
        if self._dates:
            raise Unsupported("DygraphClient cannot name ticks on a date axis")
        self._tickers["x"] = _ticker(ticks, labels)
        return self

    def set_yticks(
        self, ticks: Sequence[float], labels: Sequence[str], yaxis: str = "y"
    ) -> Self:
        """Show names at fixed ticks of a y axis, through a dygraphs ticker function."""
        _check_yaxis(yaxis)
        self._tickers[yaxis] = _ticker(ticks, labels)
        return self

    def set_xtickstep(self, step: float, xaxis: str = "x") -> Self:
        """Set x ticks at the multiples of a step, through a ticker function."""
        _check_xaxis(xaxis)
        if self._dates:
            raise Unsupported("DygraphClient cannot set a tick step on a date axis")
        self._set_tickstep("x", step)
        return self

    def set_ytickstep(self, step: float, yaxis: str = "y") -> Self:
        """Set ticks at the multiples of a step on a y axis, through a ticker function."""
        _check_yaxis(yaxis)
        self._set_tickstep(yaxis, step)
        return self

    def set_xgrid(self, visible: bool, xaxis: str = "x") -> Self:
        """Show or hide grid lines at the x ticks (dygraphs' ``drawGrid``)."""
        _check_xaxis(xaxis)
        (self._grid.add if visible else self._grid.discard)("x")
        return self

    def set_ygrid(self, visible: bool, yaxis: str = "y") -> Self:
        """Show or hide grid lines at the ticks of a y axis (dygraphs' ``drawGrid``)."""
        _check_yaxis(yaxis)
        (self._grid.add if visible else self._grid.discard)(yaxis)
        return self

    def set_xticklabels_visible(self, visible: bool, xaxis: str = "x") -> Self:
        """Show or hide the x tick labels; see `set_yticklabels_visible`."""
        _check_xaxis(xaxis)
        (self._hidden_labels.discard if visible else self._hidden_labels.add)("x")
        return self

    def set_yticklabels_visible(self, visible: bool, yaxis: str = "y") -> Self:
        """Show or hide the tick labels of a y axis.

        Hidden labels come from an ``axisLabelFormatter`` that gives empty
        text: the ticks, grid lines and hover values stay. dygraphs'
        ``drawAxis`` would hide the axis line too.
        """
        _check_yaxis(yaxis)
        (self._hidden_labels.discard if visible else self._hidden_labels.add)(yaxis)
        return self

    def set_xunit(
        self,
        unit: str,
        categories: Sequence[str] = (),
        *,
        orient: str = "bottom",
        xaxis: str = "x",
    ) -> Self:
        """Take the order of the categories of the x axis before the marks.

        Without this call, categories take positions in the order they first
        appear. The side of the axis is left to dygraphs (bottom).
        """
        _check_xaxis(xaxis)
        if unit == "category":
            self._categories = {name: i for i, name in enumerate(categories)}
        return self

    def _set_tickstep(self, axis: str, step: float) -> None:
        if not step > 0:
            raise Unsupported(f"DygraphClient cannot set the tick step {step!r}")
        if axis in self._logscale:
            raise Unsupported("DygraphClient cannot set a tick step on a log axis")
        if axis in self._tickers:
            raise Unsupported("DygraphClient cannot set a tick step with named ticks")
        self._tickers[axis] = STEP_TICKER.replace("__STEP__", repr(float(step)))

    def set_xtimeunit(self, unit: str, xaxis: str = "x") -> Self:
        """Set the periodicity of the date axis."""
        _check_xaxis(xaxis)
        if unit not in PERIODICITIES:
            raise Unsupported(f"DygraphClient cannot show {unit!r} periods")
        self._periodicity = PERIODICITIES[unit]
        return self

    def legend(self, legend: ir.Legend) -> Self:
        """Show the legend always; its labels order the series, in entry order.

        Called once per legend; the labels of later legends (e.g. the twin
        axis's) follow. dygraphs lists every series in its legend, so series
        whose label no legend has come last, and an entry no series carries is
        not shown. Title, place, columns and frame are left to dygraphs.
        """
        if legend.scale is not None:
            raise Unsupported("DygraphClient cannot show a colour bar")
        self._legend = [*(self._legend or []), *(e.label for e in legend.entries)]
        return self

    # output -----------------------------------------------------------------------

    def to_dygraph(self) -> Dygraph:
        """Return the chart as a `Dygraph`, built through its public methods."""
        import pandas as pd

        from dygraphs.dygraph import Dygraph

        if not self._series:
            msg = "DygraphClient has no series: dygraphs needs at least one"
            raise ValueError(msg)
        series = self._ordered()
        bars = any(s["low"] is not None and not s.get("on_zero") for s in series)
        index = sorted({value for s in series for value in s["x"]})
        frame = pd.DataFrame(
            {s["name"]: _column(s, index, bars) for s in series},
            index=pd.DatetimeIndex(index) if self._dates else pd.Index(index),
            dtype=object,  # keeps None for a missing value, where float gives NaN
        )
        dg = Dygraph(
            frame,
            title=self._labels.get("title"),
            xlab=self._labels.get("x"),
            ylab=self._labels.get("y"),
            periodicity=self._periodicity if self._dates else None,
        )
        options: dict[str, Any] = {}
        if bars:
            options["custom_bars"] = True
        if self._fill_alpha is not None:
            options["fill_alpha"] = self._fill_alpha
        if any(len(s["x"]) < len(index) for s in series):
            options["connect_separated_points"] = True
        if options:
            dg.options(**options)
        for s in series:
            kwargs = {"color": s["color"], "axis": s["yaxis"], **s["options"]}
            if s["kind"] == "area" and not bars:
                kwargs["fill_graph"] = True
            if s["kind"] == "bar":
                dg.bar_series(s["name"], **kwargs)
            elif s["kind"] == "stem":
                dg.stem_series(s["name"], **kwargs)
            else:
                dg.series(s["name"], **kwargs)
        groups = {
            tuple(s["group"]): (s["kind"], s["yaxis"]) for s in series if "group" in s
        }
        for names, (kind, axis) in groups.items():
            if kind == "dodge":
                dg.multi_column_group(list(names), axis=axis)
            elif kind == "stack-bar":
                dg.stacked_bar_group(list(names), axis=axis)
            elif len(names) == len(series):  # the chart is this one stack
                dg.options(stacked_graph=True, fill_graph=True, **options)
            else:
                dg.stacked_ribbon_group(list(names), axis=axis)
        if self._categories:
            names = list(self._categories)
            if "x" not in self._tickers:
                dg.axis("x", ticker=_ticker(range(len(names)), names))
            if "x" not in self._formatters:
                dg.axis("x", value_formatter=_naming(names))
        for axis in ("x", "y", "y2"):
            if axis in self._logscale:
                dg.axis(axis, logscale=True)
            if axis in self._tickers:
                dg.axis(axis, ticker=self._tickers[axis])
            if axis in self._formatters:
                code = self._formatters[axis]
                dg.axis(axis, axis_label_formatter=code, value_formatter=code)
            if axis in self._date_formats:
                dg.axis(axis, axis_label_formatter=self._date_formats[axis])
            if axis in self._hidden_labels:
                dg.axis(axis, axis_label_formatter="function() { return ''; }")
        # chartir draws no grid unless asked; dygraphs draws one on x and y.
        for axis in ("x", "y"):
            dg.axis(axis, draw_grid=axis in self._grid)
        if "y2" in self._grid:
            dg.axis("y2", draw_grid=True)
        if "y2" in self._labels:
            dg.axis("y2", label=self._labels["y2"])
        # Bars and stems at the ends of the data would sit on the plot's edge.
        has_bars = any(
            s["kind"] in ("bar", "dodge", "stack-bar", "stem") for s in series
        )
        on_zero = has_bars or any(
            s["kind"] in ("stack-area", "stem") or s.get("on_zero") for s in series
        )
        for axis in ("y", "y2"):
            # dygraphs' own fit leaves out zero, the foot of bars and areas.
            ranges = {**self._auto_ranges, **self._ranges} if on_zero else self._ranges
            if axis in ranges:
                dg.axis(axis, value_range=ranges[axis])
        if self._window is not None and (has_bars or not self._window_auto):
            # dygraphs' x range; R sets it only through dyRangeSelector, which
            # would also add the range selector.
            dg._attrs["dateWindow"] = _window(self._window, self._dates)
        for shading in self._shadings:
            dg.shading(**shading)
        for event in self._events:
            dg.event(**event)
        for limit in self._limits:
            dg.limit(**limit)
        for annotation in self._annotations:
            dg.annotation(**annotation)
        if self._legend is not None:
            dg.legend(show="always")
        return dg

    def show(self) -> None:
        """Show the chart as `Dygraph.show` does."""
        self.to_dygraph().show()

    def _config(self) -> dict[str, Any]:
        return self.to_dygraph().to_dict()

    def _data(self) -> None:
        return None

    # helpers ----------------------------------------------------------------------

    def _line_options(self, mark: ir.Line) -> dict[str, Any]:
        """Return the `Dygraph.series` options of a line; raise before any change."""
        if mark.interpolate not in ("linear", "step-after"):
            raise Unsupported(f"DygraphClient cannot show steps {mark.interpolate!r}")
        options: dict[str, Any] = {}
        if mark.dash is None:
            options["stroke_width"] = 0
        else:
            options["stroke_width"] = _px(mark.linewidth)
            if mark.dash != "solid":
                options["stroke_pattern"] = _pattern(mark.dash)
        if mark.interpolate == "step-after":
            options["step_plot"] = True
        if mark.shape is not None:
            options.update(_marker(mark.shape, mark.size))
        return options

    def _add(
        self,
        kind: str,
        mark: Any,
        y: list[Any],
        options: dict[str, Any],
        low: list[Any] | None = None,
        high: list[Any] | None = None,
    ) -> None:
        """Keep a series; raise `Unsupported` before any change."""
        _check_axes(mark)
        self._check_x(list(mark.x))
        categories = dict(self._categories)
        for value in mark.x:
            if isinstance(value, str):
                categories.setdefault(value, len(categories))
        x = [categories.get(value, value) for value in mark.x]
        if len(set(x)) != len(x):
            raise Unsupported(f"DygraphClient cannot show a {kind} with repeated x")
        if x:
            self._dates = isinstance(x[0], datetime.datetime)
        names = {s["name"] for s in self._series}
        name = mark.label or f"series {len(self._series) + 1}"
        while name in names:
            name += "'"
        color = mark.color[:7] if kind == "area" else _css(mark.color)
        self._series.append(
            {
                "kind": kind,
                "name": name,
                "x": x,
                "y": y,
                "low": low,
                "high": high,
                "color": color,
                "yaxis": mark.yaxis,
                "options": options,
            }
        )
        self._categories = categories

    def _check_x(self, values: list[Any]) -> None:
        """Raise `Unsupported` unless the x values are all numbers or all dates.

        A category counts as a number: its position.
        """
        kinds = {isinstance(value, datetime.datetime) for value in values}
        if self._dates is not None:
            kinds.add(self._dates)
        if len(kinds) > 1:
            raise Unsupported("DygraphClient cannot mix dates and numbers on x")

    def _position(self, x: Any) -> Any:
        """Return the position of a category, or x itself if it is no category."""
        return self._categories.get(x, x) if isinstance(x, str) else x

    def _series_at(self, x: Any, y: Any, yaxis: str) -> str | None:
        """Return the name of the first series with the value y at x, if any."""
        for s in self._series:
            if s["yaxis"] != yaxis or x not in s["x"]:
                continue
            value = _number(s["y"][s["x"].index(x)])
            if value is not None and math.isclose(
                value, float(y), rel_tol=1e-9, abs_tol=1e-12
            ):
                return s["name"]
        return None

    def _check_no_stack(self) -> None:
        if any(s["kind"].startswith("stack") for s in self._series):
            raise Unsupported(
                "DygraphClient cannot show bands or error bars next to a stack"
            )

    def _ordered(self) -> list[dict[str, Any]]:
        """Return the series in column order.

        Those in the legend come first, in the legend's order. dygraphs stacks
        the first column on top, so the parts of a stack take their slots from
        the top part down, whatever the legend says.
        """
        ordered = list(self._series)
        if self._legend:
            rank = {name: i for i, name in reversed(list(enumerate(self._legend)))}
            last = len(self._legend)
            ordered.sort(key=lambda s: rank.get(s["name"], last))
        stacked = [s for s in self._series if s["kind"].startswith("stack")][::-1]
        slots = [i for i, s in enumerate(ordered) if s["kind"].startswith("stack")]
        for slot, part in zip(slots, stacked, strict=True):
            ordered[slot] = part
        return ordered


def _ticker(ticks: Sequence[float], labels: Sequence[str]) -> str:
    """Return a dygraphs ticker function that names the given ticks in view."""
    import html

    if len(ticks) != len(labels):
        raise Unsupported("DygraphClient needs one name per tick")
    # dygraphs puts a tick label into the page as HTML.
    pairs = _js(
        [
            {"v": float(v), "label": html.escape(str(t))}
            for v, t in zip(ticks, labels, strict=True)
        ]
    )
    return (
        "function(min, max, pixels, opts, dygraph, vals) {"
        f" return {pairs}.filter(function(t) {{ return t.v >= min && t.v <= max; }});"
        " }"
    )


def _naming(names: Sequence[str]) -> str:
    """Return a dygraphs value formatter that names category positions."""
    import html

    escaped = _js([html.escape(name) for name in names])
    return f"function(v) {{ var n = {escaped}[v]; return n === undefined ? v : n; }}"


def _js(value: Any) -> str:
    """Return a JS literal of a JSON value that is safe inside a <script> block.

    JS code goes into the page as it is, so `<`, `>` and `&` are written as
    escapes, which mean the same in a JS string.
    """
    import json

    literal = json.dumps(value)
    for char, escape in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026")):
        literal = literal.replace(char, escape)
    return literal


#: A Python format string with one field x: prefix, spec, suffix.
TEMPLATE = re.compile(
    r"((?:[^{}]|\{\{|\}\})*)\{x(?::([^{}]*))?\}((?:[^{}]|\{\{|\}\})*)"
)
#: The parts of a format spec that the JS formatter knows: sign, grouping,
#: precision, type.
SPEC = re.compile(r"([+\- ]?)([,_]?)(?:\.(\d+))?([fFeEdg%]?)")
#: The JS formatter: x is the shown value, DECIMALS its precision.
FORMATTER = """function(v, a, b, g) {
  var x = v * __FACTOR__, d = __DECIMALS__, type = __TYPE__;
  if (__AUTO__ && g) {
    var r = __AXIS__ === "x" ? g.xAxisRange() : g.yAxisRange(__AXIS__ === "y2" ? 1 : 0);
    var span = Math.abs(r[1] - r[0]) * __FACTOR__ * (type === "%" ? 100 : 1);
    d = span > 0 ? Math.max(0, Math.ceil(-Math.log10(span / 5))) : d;
  }
  // Python rounds an exact tie to even, JS's toFixed away from zero.
  function fixed(y, n) {
    var m = Math.abs(y) * Math.pow(10, n), t = Math.abs(y).toFixed(n);
    if (Number.isInteger(2 * m) && !Number.isInteger(m)) {
      var lo = Math.floor(m);
      t = ((lo % 2 === 0 ? lo : lo + 1) / Math.pow(10, n)).toFixed(n);
    }
    return (y < 0 || Object.is(y, -0) ? "-" : "") + t;
  }
  function exponent(t) { return t.replace(/e([+-])(\\d)$/, "e$1" + "0" + "$2"); }
  var s;
  if (type === "%") { s = fixed(x * 100, d); }
  else if (type === "e") { s = exponent(x.toExponential(d)); }
  else if (type === "d") { s = Math.trunc(x).toFixed(0); }
  else if (type === "g") {
    var p = Math.max(d, 1);
    if (x === 0) { s = "0"; }
    else {
      var e = Number(x.toExponential(p - 1).split("e")[1]);
      if (e < -4 || e >= p) {
        var parts = x.toExponential(p - 1).split("e");
        s = exponent(parts[0].replace(/\\.?0+$/, "") + "e" + parts[1]);
      } else {
        s = fixed(x, p - 1 - e);
        if (s.indexOf(".") >= 0) { s = s.replace(/\\.?0+$/, ""); }
      }
    }
  }
  else { s = fixed(x, d); }
  if (__GROUP__) {
    var neg = s.charAt(0) === "-", body = neg ? s.slice(1) : s;
    var pieces = body.split(".");
    pieces[0] = pieces[0].replace(/\\B(?=(\\d{3})+(?!\\d))/g, __GROUP__);
    s = (neg ? "-" : "") + pieces.join(".");
  }
  if (__SIGN__ && x >= 0) { s = __SIGN__ + s; }
  return __PREFIX__ + s + (type === "%" ? "%" : "") + __SUFFIX__;
}"""


def _formatter(template: str, factor: float, auto: bool, axis: str) -> str:
    """Return a JS function that formats a value as the Python template does."""
    import html

    match = TEMPLATE.fullmatch(template)
    spec = SPEC.fullmatch(match.group(2) or "") if match else None
    if match is None or spec is None:
        raise Unsupported(f"DygraphClient cannot show tick labels like {template!r}")
    prefix, _, suffix = match.groups()
    sign, group, precision, kind = spec.groups()
    kind = {"F": "f", "E": "e", "": "g"}.get(kind, kind)
    default = 6 if kind in ("f", "e", "%", "g") else 0
    values = {
        "FACTOR": repr(float(factor)),
        "DECIMALS": str(int(precision) if precision else default),
        "TYPE": _js(kind),
        "AUTO": "true" if auto else "false",
        "AXIS": _js(axis),
        "GROUP": _js(group),
        "SIGN": _js(sign.strip() if sign != "-" else ""),
        # dygraphs puts labels into the page as HTML.
        "PREFIX": _js(html.escape(prefix.replace("{{", "{").replace("}}", "}"))),
        "SUFFIX": _js(html.escape(suffix.replace("{{", "{").replace("}}", "}"))),
    }
    # One pass, so that no text put in is read as a placeholder again.
    code = re.sub(r"__([A-Z]+)__", lambda m: values[m.group(1)], FORMATTER)
    return code


#: A dygraphs ticker with ticks at the multiples of a step, labelled by the
#: axis's label formatter. Too many ticks fall back to dygraphs' own.
STEP_TICKER = """function(min, max, pixels, opts, dygraph, vals) {
  var step = __STEP__, first = Math.ceil(min / step - 1e-9), last = Math.floor(max / step + 1e-9);
  if (last - first > 1000) { return Dygraph.numericTicks(min, max, pixels, opts, dygraph, vals); }
  var format = opts('axisLabelFormatter'), ticks = [];
  for (var k = first; k <= last; k++) {
    var v = parseFloat((k * step).toPrecision(12));
    ticks.push({v: v, label: format.call(dygraph, v, 0, opts, dygraph)});
  }
  return ticks;
}"""

#: strftime directives -> JS expressions over d (a Date) and u (UTC or not).
STRFTIME = {
    "Y": "String(Y)",
    "y": "pad(Y % 100, 2)",
    "m": "pad(M + 1, 2)",
    "d": "pad(D, 2)",
    "H": "pad(h, 2)",
    "I": "pad(h % 12 || 12, 2)",
    "M": "pad(mi, 2)",
    "S": "pad(s, 2)",
    "p": "(h < 12 ? 'AM' : 'PM')",
    "b": "MONTHS[M].slice(0, 3)",
    "B": "MONTHS[M]",
    "a": "DAYS[w].slice(0, 3)",
    "A": "DAYS[w]",
    "j": "pad(Math.round((Date.UTC(Y, M, D) - Date.UTC(Y, 0, 1)) / 864e5) + 1, 3)",
    "%": "'%'",
}

STRFTIME_JS = """function(v, gran, opts, g) {
  var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
    'August', 'September', 'October', 'November', 'December'];
  var DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  function pad(n, w) { n = String(n); while (n.length < w) { n = '0' + n; } return n; }
  var d = new Date(v), u = typeof opts === 'function' && opts('labelsUTC');
  var Y = u ? d.getUTCFullYear() : d.getFullYear(), M = u ? d.getUTCMonth() : d.getMonth();
  var D = u ? d.getUTCDate() : d.getDate(), w = u ? d.getUTCDay() : d.getDay();
  var h = u ? d.getUTCHours() : d.getHours(), mi = u ? d.getUTCMinutes() : d.getMinutes();
  var s = u ? d.getUTCSeconds() : d.getSeconds();
  return __PARTS__;
}"""


def _strftime(template: str) -> str:
    """Return a dygraphs date label formatter for a strftime format."""
    import html

    parts: list[str] = []
    for i, piece in enumerate(re.split(r"%(.)", template)):
        if i % 2 == 0:
            if piece:
                # dygraphs puts tick labels into the page as HTML.
                parts.append(_js(html.escape(piece)))
        elif piece in STRFTIME:
            parts.append(STRFTIME[piece])
        else:
            raise Unsupported(f"DygraphClient cannot show dates like {template!r}")
    return STRFTIME_JS.replace("__PARTS__", " + ".join(parts) or "''")


def _check_bar(mark: ir.Bar) -> None:
    if mark.orient != "vertical":
        raise Unsupported("DygraphClient cannot show horizontal bars")
    if any(b != 0 for b in mark.bottom):
        raise Unsupported("DygraphClient cannot show bars that start off zero")
    if mark.colors:
        raise Unsupported("DygraphClient cannot show bars of different colours")
    _check_pattern(mark)


def _check_pattern(mark: ir.Bar | ir.Area | ir.Rect) -> None:
    if mark.pattern is not None:
        raise Unsupported(
            f"DygraphClient cannot show the fill pattern {mark.pattern!r}"
        )


def _check_axes(mark: Any) -> None:
    _check_xaxis(mark.xaxis)
    _check_yaxis(mark.yaxis)


def _check_xaxis(xaxis: str) -> None:
    if xaxis != "x":
        raise Unsupported(f"DygraphClient has one x axis, not {xaxis!r}")


def _check_yaxis(yaxis: str) -> None:
    if yaxis not in ("y", "y2"):
        raise Unsupported(f"DygraphClient has the y axes 'y' and 'y2', not {yaxis!r}")


def _marker(shape: str, size: float) -> dict[str, Any]:
    """Return the `Dygraph.series` options of a marker shape and its area."""
    if shape not in SHAPES:
        raise Unsupported(f"DygraphClient cannot show marker {shape!r}")
    options: dict[str, Any] = {"draw_points": True}
    if SHAPES[shape] != "dot":
        options["point_shape"] = SHAPES[shape]
    # chartir's size is the marker area in pt^2; dygraphs' the radius in px.
    options["point_size"] = round(math.sqrt(size) / 2 * PX_PER_PT, 3)
    return options


def _pattern(dash: ir.Dash) -> str | list[int]:
    """Return a dygraphs stroke pattern: a name, or on/off lengths in pixels."""
    if isinstance(dash, str):
        return PATTERNS[dash]
    return [max(1, round(length * PX_PER_PT)) for length in dash]


def _yerrors(errors: ir.ErrorBar) -> tuple[list[Any], list[Any]]:
    """Return the low and high ends of vertical error bars."""
    if errors.xlow or errors.xhigh:
        raise Unsupported("DygraphClient cannot show horizontal error bars")
    if not errors.ylow or not errors.yhigh:
        raise Unsupported("DygraphClient cannot show error bars without y ends")
    if any((*errors.lolims, *errors.uplims, *errors.xlolims, *errors.xuplims)):
        raise Unsupported("DygraphClient cannot show error bars that mark limits")
    return list(errors.ylow), list(errors.yhigh)


def _column(series: dict[str, Any], index: list[Any], bars: bool) -> list[Any]:
    """Return the series' values at each x of the index; None where it has none."""
    rows = dict(zip(series["x"], range(len(series["x"])), strict=True))
    column: list[Any] = []
    for x in index:
        row = rows.get(x)
        value = None if row is None else _number(series["y"][row])
        if value is None or not bars:
            column.append(value)
        elif series["low"] is None or series["low"][row] is None:
            column.append([value, value, value])
        else:
            low, high = series["low"][row], series["high"][row]
            column.append([_number(low), value, _number(high)])
    return column


def _number(value: Any) -> float | None:
    """Return a float, or None for a missing value (NaN)."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return float(value)


def _window(window: tuple[Any, Any], dates: bool | None) -> list[Any]:
    if dates:
        from dygraphs.utils import ts_to_utc_iso

        return [ts_to_utc_iso(end) for end in window]
    return list(window)


def _px(points: float) -> float:
    return round(points * PX_PER_PT, 3)


def _alpha(color: str) -> float:
    """Return the opacity of "#rrggbbaa", rounded as chartbridge's clients do."""
    return round(int(color[7:9] or "ff", 16) / 255, 2)


def _css(color: str) -> str:
    """Return "#rrggbbaa" as "#rrggbb" if opaque, else as CSS "rgba(...)"."""
    alpha = _alpha(color)
    if alpha == 1:
        return color[:7]
    red, green, blue = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return f"rgba({red}, {green}, {blue}, {alpha:g})"
