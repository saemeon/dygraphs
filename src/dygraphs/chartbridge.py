"""A chartbridge client: chartir, the format chartbridge reads matplotlib into, to a Dygraph.

Needs the ``matplotlib`` extra (``pip install dygraphs[matplotlib]``).
"""

from __future__ import annotations

import datetime
import math
from typing import TYPE_CHECKING, Any

from chartbridge.client import ChartClient, Unsupported

if TYPE_CHECKING:
    from collections.abc import Sequence

    from typing_extensions import Self

    from dygraphs.dygraph import Dygraph

__all__ = ["DygraphClient"]

#: matplotlib line style -> dygraphs stroke pattern.
PATTERNS = {"-": "solid", "--": "dashed", ":": "dotted", "-.": "dotdash"}
#: matplotlib marker -> dygraphs point shape.
SHAPES = {
    "o": "dot",
    ".": "dot",
    "s": "square",
    "D": "diamond",
    "d": "diamond",
    "^": "triangle",
    "p": "pentagon",
    "h": "hexagon",
    "*": "star",
    "+": "plus",
    "x": "ex",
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
    ``[low, value, high]``: the value of an area is its top edge. As soon as one
    series has custom bars, all series get them, as dygraphs requires.

    `to_dygraph()` returns the chart. `to_config()` is its `Dygraph.to_dict()`,
    with the changes from `update_config`; the data is inside the config, so
    `to_data()` is None.
    """

    def __init__(self) -> None:
        super().__init__()
        self._series: list[dict[str, Any]] = []
        self._shadings: list[dict[str, Any]] = []
        self._events: list[dict[str, Any]] = []
        self._limits: list[dict[str, Any]] = []
        self._labels: dict[str, str] = {}
        self._ranges: dict[str, tuple[float, float]] = {}
        self._window: tuple[Any, Any] | None = None
        self._periodicity: str | None = None
        self._legend: list[str] | None = None
        self._fill_alpha: float | None = None
        self._dates: bool | None = None

    # marks ------------------------------------------------------------------------

    def line(self, x: Any, y: Any, **style: Any) -> Self:
        """Add a series drawn as a line; see `Target.line`."""
        options: dict[str, Any] = {}
        linestyle = style.get("linestyle", "-")
        if linestyle in ("None", "", " "):
            options["stroke_width"] = 0
        elif linestyle in PATTERNS:
            options["stroke_width"] = _px(style.get("linewidth", 1.5))
            if linestyle != "-":
                options["stroke_pattern"] = PATTERNS[linestyle]
        else:
            raise Unsupported(f"DygraphClient cannot show line style {linestyle!r}")
        step = style.get("step")
        if step not in (None, "post"):
            raise Unsupported(f"DygraphClient cannot show steps {step!r}")
        if step == "post":
            options["step_plot"] = True
        marker = style.get("marker")
        if marker is not None:
            options.update(_marker(marker, None))
        self._add("line", x, list(y), style, options)
        return self

    def point(self, x: Any, y: Any, **style: Any) -> Self:
        """Add a series drawn as points only; see `Target.point`."""
        if style.get("sizes") or style.get("colors"):
            raise Unsupported("DygraphClient cannot show points of different sizes")
        if style.get("alpha") not in (None, 1.0):
            raise Unsupported("DygraphClient cannot show see-through points")
        options = {"stroke_width": 0, **_marker(style.get("marker", "o"), style)}
        self._add("point", x, list(y), style, options)
        return self

    def area(self, x: Any, height: Any, **style: Any) -> Self:
        """Add a filled area between its two edges.

        An area with one edge on zero is a filled line (`fill_graph`) through
        the other edge, if no series has custom bars. Otherwise the area is a
        band ``[low, high, high]`` with no line.
        """
        if style.get("step") is not None:
            raise Unsupported("DygraphClient cannot show a stepped area")
        bottom = list(style.get("bottom") or [0.0] * len(height))
        top = [b + h for b, h in zip(bottom, height, strict=True)]
        low = [min(pair) for pair in zip(bottom, top, strict=True)]
        high = [max(pair) for pair in zip(bottom, top, strict=True)]
        self._set_fill_alpha(style.get("alpha"))
        edge = style.get("edgecolor")
        width = _px(style.get("linewidth", 1.0)) if edge else 0
        options = {"stroke_width": width}
        # The value is the edge away from zero: the low one for an area below zero.
        value = low if not any(high) else high
        self._add("area", x, value, style, options, low=low, high=high)
        self._series[-1]["on_zero"] = not any(low) or not any(high)
        return self

    def bar(self, x: Any, height: Any, **style: Any) -> Self:
        """Add a series drawn with the bar plotter (`Dygraph.bar_series`)."""
        if style.get("orient", "vertical") != "vertical":
            raise Unsupported("DygraphClient cannot show horizontal bars")
        if any(b != 0 for b in style.get("bottom") or ()):
            raise Unsupported("DygraphClient cannot show bars that start off zero")
        self._add("bar", x, list(height), style, {})
        return self

    def errorbar(self, x: Any, y: Any, **style: Any) -> Self:
        """Add error bars without a mark, as a band with no line."""
        low, high = _yerrors(style)
        middle = [(lo + hi) / 2 for lo, hi in zip(low, high, strict=True)]
        options = {"stroke_width": 0}
        self._add("errorbar", x, middle, style, options, low=low, high=high)
        return self

    def with_errors(self, parts: list[tuple[str, Any]]) -> Self:
        """Add a line or points with their error bars as custom bars."""
        (host, call), (_, errors) = parts
        if host not in ("line", "point"):
            raise Unsupported(f"DygraphClient cannot attach error bars to a {host}")
        low, high = _yerrors(errors)
        getattr(self, host)(**call)
        self._series[-1].update(low=low, high=high)
        return self

    def rule(self, x: Any, x2: Any, y: Any, y2: Any, **style: Any) -> Self:
        """Add a vertical line across the plot as an event, a horizontal one as a limit."""
        xref, yref = style.get("xref", "data"), style.get("yref", "data")
        across_y = yref == "axes" and (y, y2) == (0, 1)
        across_x = xref == "axes" and (x, x2) == (0, 1)
        line = {
            "label": style.get("label"),
            "color": _css(style.get("color", "#000000"), style.get("alpha")),
            "stroke_pattern": PATTERNS.get(style.get("linestyle", "-"), "solid"),
        }
        if xref == "data" and x == x2 and across_y:
            self._check_x([x])
            self._events.append({"x": x, **line})
        elif yref == "data" and y == y2 and across_x:
            if style.get("yaxis", "y") != "y":
                raise Unsupported("DygraphClient cannot show a limit on the y2 axis")
            self._limits.append({"value": y, **line})
        else:
            raise Unsupported(
                "DygraphClient shows only lines across the whole plot (axvline, axhline)"
            )
        return self

    def rect(self, x: Any, x2: Any, y: Any, y2: Any, **style: Any) -> Self:
        """Add a band across the plot (axvspan, axhspan) as a shading."""
        color = style.get("color")
        if color is None:
            raise Unsupported("DygraphClient cannot show a rectangle without fill")
        edge = style.get("edgecolor")
        if edge is not None and edge[:7] != color:
            raise Unsupported("DygraphClient cannot show the edge of a shading")
        xref, yref = style.get("xref", "data"), style.get("yref", "data")
        fill = _css(color, style.get("alpha"))
        if xref == "data" and yref == "axes" and (y, y2) == (0, 1):
            self._check_x([x, x2])
            self._shadings.append({"from_": x, "to": x2, "color": fill, "axis": "x"})
        elif yref == "data" and xref == "axes" and (x, x2) == (0, 1):
            if style.get("yaxis", "y") != "y":
                raise Unsupported("DygraphClient cannot shade on the y2 axis")
            self._shadings.append({"from_": y, "to": y2, "color": fill, "axis": "y"})
        else:
            raise Unsupported(
                "DygraphClient shows only rectangles across the whole plot "
                "(axvspan, axhspan)"
            )
        return self

    # axes and texts ---------------------------------------------------------------

    def set_title(self, title: str) -> Self:
        """Set the chart title."""
        self._labels["title"] = title
        return self

    def set_xlabel(self, label: str) -> Self:
        """Set the x-axis label."""
        self._labels["x"] = label
        return self

    def set_ylabel(self, label: str, yaxis: str = "y") -> Self:
        """Set the label of the y axis or, with ``yaxis="y2"``, of the twin axis."""
        self._labels[yaxis] = label
        return self

    def set_xlim(self, left: Any, right: Any) -> Self:
        """Set the shown x range, dygraphs' ``dateWindow``."""
        self._check_x([left, right])
        if left > right:
            raise Unsupported("DygraphClient cannot show an inverted x axis")
        self._window = (left, right)
        return self

    def set_ylim(self, bottom: Any, top: Any, yaxis: str = "y") -> Self:
        """Set the value range of the y axis or the twin axis."""
        if bottom > top:
            raise Unsupported("DygraphClient cannot show an inverted y axis")
        self._ranges[yaxis] = (bottom, top)
        return self

    def set_xtimeunit(self, unit: str) -> Self:
        """Set the periodicity of the date axis."""
        if unit not in PERIODICITIES:
            raise Unsupported(f"DygraphClient cannot show {unit!r} periods")
        self._periodicity = PERIODICITIES[unit]
        return self

    def legend(self, labels: Sequence[str] = ()) -> Self:
        """Show the legend always; with labels, their series come first, in that order.

        dygraphs lists every series in its legend, so series that are not in
        `labels` follow them.
        """
        self._legend = list(labels)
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
        bars = any(
            s["low"] is not None and not s.get("on_zero") for s in series
        )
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
            else:
                dg.series(s["name"], **kwargs)
        if "y2" in self._labels:
            dg.axis("y2", label=self._labels["y2"])
        for axis in ("y", "y2"):
            if axis in self._ranges:
                dg.axis(axis, value_range=self._ranges[axis])
        if self._window is not None:
            # dygraphs' x range; R sets it only through dyRangeSelector, which
            # would also add the range selector.
            dg._attrs["dateWindow"] = _window(self._window, self._dates)
        for shading in self._shadings:
            dg.shading(**shading)
        for event in self._events:
            dg.event(**event)
        for limit in self._limits:
            dg.limit(**limit)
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

    def _add(
        self,
        kind: str,
        x: Any,
        y: list[Any],
        style: dict[str, Any],
        options: dict[str, Any],
        low: list[Any] | None = None,
        high: list[Any] | None = None,
    ) -> None:
        x = list(x)
        self._check_x(x)
        if len(set(x)) != len(x):
            raise Unsupported(f"DygraphClient cannot show a {kind} with repeated x")
        names = {s["name"] for s in self._series}
        name = style.get("label") or f"series {len(self._series) + 1}"
        while name in names:
            name += "'"
        self._series.append(
            {
                "kind": kind,
                "name": name,
                "x": x,
                "y": y,
                "low": low,
                "high": high,
                "color": style.get("color", "#000000")[:7],
                "yaxis": style.get("yaxis", "y"),
                "options": options,
            }
        )

    def _check_x(self, values: list[Any]) -> None:
        """Raise `Unsupported` unless the x values are all numbers or all dates."""
        for value in values:
            if isinstance(value, str):
                raise Unsupported("DygraphClient cannot show a category x axis")
            dates = isinstance(value, datetime.datetime)
            if self._dates is None:
                self._dates = dates
            elif self._dates != dates:
                raise Unsupported("DygraphClient cannot mix dates and numbers on x")

    def _set_fill_alpha(self, alpha: float | None) -> None:
        """Keep the opacity of the fills: dygraphs has one for the whole chart."""
        alpha = 1.0 if alpha is None else alpha
        if self._fill_alpha is not None and self._fill_alpha != alpha:
            raise Unsupported("DygraphClient cannot show fills of different opacity")
        self._fill_alpha = alpha

    def _ordered(self) -> list[dict[str, Any]]:
        """Return the series, those in the legend first, in the legend's order."""
        if not self._legend:
            return list(self._series)
        rank = {name: i for i, name in reversed(list(enumerate(self._legend)))}
        ordered = sorted(
            self._series, key=lambda s: rank.get(s["name"], len(self._legend or ()))
        )
        return ordered


def _marker(marker: str, style: dict[str, Any] | None) -> dict[str, Any]:
    """Return the `Dygraph.series` options of a matplotlib marker."""
    if marker not in SHAPES:
        raise Unsupported(f"DygraphClient cannot show marker {marker!r}")
    options: dict[str, Any] = {"draw_points": True}
    if SHAPES[marker] != "dot":
        options["point_shape"] = SHAPES[marker]
    if style is not None:
        # matplotlib's size is the marker area in pt^2; dygraphs' the radius in px.
        options["point_size"] = round(math.sqrt(style.get("size", 36.0)) / 2 * PX_PER_PT, 3)
    return options


def _yerrors(errors: dict[str, Any]) -> tuple[list[Any], list[Any]]:
    """Return the low and high ends of vertical error bars."""
    if errors.get("xlow") or errors.get("xhigh"):
        raise Unsupported("DygraphClient cannot show horizontal error bars")
    low, high = errors.get("ylow"), errors.get("yhigh")
    if not low or not high:
        raise Unsupported("DygraphClient cannot show error bars without y ends")
    return list(low), list(high)


def _column(series: dict[str, Any], index: list[Any], bars: bool) -> list[Any]:
    """Return the series' values at each x of the index; None where it has none."""
    rows = dict(zip(series["x"], range(len(series["x"])), strict=True))
    column: list[Any] = []
    for x in index:
        row = rows.get(x)
        value = None if row is None else _number(series["y"][row])
        if value is None or not bars:
            column.append(value)
        elif series["low"] is None:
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


def _css(color: str, alpha: float | None) -> str:
    """Return "#rrggbb" (with an optional alpha) as a CSS colour."""
    if alpha is None and len(color) == 7:
        return color
    if alpha is None:
        alpha = int(color[7:9], 16) / 255
    red, green, blue = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return f"rgba({red}, {green}, {blue}, {alpha:g})"
