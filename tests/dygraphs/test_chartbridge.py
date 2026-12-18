"""Dygraph.from_matplotlib and the chartbridge client: matplotlib → chartir → Dygraph.

Expected configs are written by hand from the figures, not taken from the code.
Line widths: matplotlib points * 96/72 = dygraphs pixels (1.5 pt → 2.0 px).
"""

import datetime
import warnings

import pytest

pytest.importorskip("chartbridge", reason="needs the matplotlib extra (chartbridge)")
matplotlib = pytest.importorskip("matplotlib")
matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from chartbridge import ir  # noqa: E402
from chartbridge.client import Unsupported  # noqa: E402
from chartbridge.read import read_axes  # noqa: E402
from chartbridge.write import write  # noqa: E402

from dygraphs import Dygraph  # noqa: E402
from dygraphs.chartbridge import DygraphClient  # noqa: E402

DAYS = [datetime.datetime(2024, 1, day) for day in (1, 2, 3)]


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    plt.close("all")


def test_date_line_with_pandas_converters():
    """pandas registers its own date converter on ``df.plot()``; the axis is still a date axis."""
    import pandas as pd

    pd.plotting.register_matplotlib_converters()
    try:
        fig, ax = plt.subplots()
        ax.plot(DAYS, [1, 2, 3], label="a")
        config = Dygraph.from_matplotlib(fig, strict=True).to_dict()
    finally:
        pd.plotting.deregister_matplotlib_converters()
    assert config["format"] == "date"
    assert config["data"][0][0] == "2024-01-01T00:00:00Z"


def convert(fig):
    """Return the config of the figure's Dygraph; fail on any problem."""
    return Dygraph.from_matplotlib(fig, strict=True).to_dict()


def test_date_line():
    fig, ax = plt.subplots()
    ax.plot(DAYS, [1, 2, 3], label="a", color="#ff0000", linewidth=3, linestyle="--")
    ax.set_title("Title")
    ax.set_xlabel("day")
    ax.set_ylabel("value")
    ax.set_xlim(DAYS[0], DAYS[2])
    ax.set_ylim(0, 4)
    config = convert(fig)
    attrs = config["attrs"]
    assert config["format"] == "date"
    assert config["data"] == [
        ["2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z", "2024-01-03T00:00:00Z"],
        [1.0, 2.0, 3.0],
    ]
    assert attrs["labels"] == ["Date", "a"]
    assert (attrs["title"], attrs["xlabel"], attrs["ylabel"]) == (
        "Title",
        "day",
        "value",
    )
    assert attrs["colors"] == ["#ff0000"]
    assert attrs["series"]["a"] == {
        "axis": "y",
        "strokeWidth": 4.0,
        "strokePattern": [7, 3],
    }
    assert attrs["axes"]["y"]["valueRange"] == [0, 4]
    assert attrs["dateWindow"] == [
        "2024-01-01T00:00:00.000Z",
        "2024-01-03T00:00:00.000Z",
    ]
    assert "customBars" not in attrs
    assert attrs["legend"] == "auto"  # the figure has no legend


def test_twin_axis_and_different_x():
    fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [1, 2, 3], label="left", color="#0000ff")
    twin = ax.twinx()
    twin.plot([1, 2, 3], [10, 20, 30], label="right", color="#008000")
    twin.set_ylabel("R")
    twin.set_ylim(0, 40)
    config = convert(fig)
    attrs = config["attrs"]
    assert config["format"] == "numeric"
    assert config["data"] == [
        [0.0, 1.0, 2.0, 3.0],
        [1.0, 2.0, 3.0, None],
        [None, 10.0, 20.0, 30.0],
    ]
    assert attrs["labels"][1:] == ["left", "right"]
    assert attrs["series"]["left"]["axis"] == "y"
    assert attrs["series"]["right"]["axis"] == "y2"
    assert attrs["y2label"] == "R"
    assert attrs["axes"]["y2"]["valueRange"] == [0, 40]
    assert attrs["connectSeparatedPoints"] is True


def test_band_becomes_custom_bars_and_legend_orders_series():
    fig, ax = plt.subplots()
    ax.fill_between([0, 1, 2], [0, 1, 0], [2, 3, 1], alpha=0.4, label="band")
    ax.plot([0, 1, 2], [1, 2, 0.5], label="mid")
    ax.legend(handles=[ax.lines[0], ax.collections[0]], labels=["mid", "band"])
    config = convert(fig)
    attrs = config["attrs"]
    assert attrs["customBars"] is True
    assert attrs["fillAlpha"] == 0.4
    assert attrs["labels"][1:] == ["mid", "band"]
    assert config["data"][1:] == [
        [[1.0, 1.0, 1.0], [2.0, 2.0, 2.0], [0.5, 0.5, 0.5]],
        [[0.0, 2.0, 2.0], [1.0, 3.0, 3.0], [0.0, 1.0, 1.0]],
    ]
    assert attrs["series"]["band"]["strokeWidth"] == 0
    assert attrs["legend"] == "always"


def test_area_on_zero_is_filled_line():
    fig, ax = plt.subplots()
    ax.fill_between([0, 1, 2], [1, 2, 1], label="area")
    config = convert(fig)
    attrs = config["attrs"]
    assert config["data"][1] == [1.0, 2.0, 1.0]
    assert attrs["series"]["area"] == {"axis": "y", "strokeWidth": 0, "fillGraph": True}
    assert attrs["fillAlpha"] == 1.0
    assert "customBars" not in attrs


def test_error_bars_on_line():
    fig, ax = plt.subplots()
    ax.errorbar([0, 1, 2], [1, 2, 3], yerr=[0.5, 0.5, 1], label="e")
    config = convert(fig)
    assert config["attrs"]["customBars"] is True
    assert config["data"][1] == [[0.5, 1.0, 1.5], [1.5, 2.0, 2.5], [2.0, 3.0, 4.0]]
    assert config["attrs"]["series"]["e"]["strokeWidth"] == 2.0


def test_spans_and_lines_on_dates():
    fig, ax = plt.subplots()
    ax.plot(DAYS, [1, 2, 3], label="a")
    ax.axvspan(DAYS[0], DAYS[1], color="#808080", alpha=0.5)
    ax.axvline(DAYS[2], color="#ff0000", linestyle="--")
    ax.axhline(2.5, color="#000000")
    config = convert(fig)
    assert config["shadings"] == [
        {
            "from": "2024-01-01T00:00:00.000Z",
            "to": "2024-01-02T00:00:00.000Z",
            "color": "rgba(128, 128, 128, 0.5)",
            "axis": "x",
        }
    ]
    event, limit = config["events"]
    assert (event["pos"], event["color"], event["strokePattern"], event["axis"]) == (
        "2024-01-03T00:00:00.000Z",
        "#ff0000",
        [7, 3],
        "x",
    )
    assert (limit["pos"], limit["color"], limit["axis"]) == (2.5, "#000000", "y")


def test_points_steps_and_bars():
    fig, ax = plt.subplots()
    ax.scatter([1, 2, 3], [3, 1, 2], s=36, marker="s", label="pts")
    ax.step([1, 2, 3], [1, 2, 1.5], where="post", label="st")
    ax.bar([1, 2, 3], [0.5, 1, 0.7], label="bars")
    config = convert(fig)
    series = config["attrs"]["series"]
    # s=36 pt² is a marker 6 pt wide: radius 3 pt = 4 px.
    assert series["pts"] == {
        "axis": "y",
        "strokeWidth": 0,
        "drawPoints": True,
        "pointSize": 4.0,
    }
    assert config["pointShape"] == {"pts": "square"}
    assert series["st"]["stepPlot"] is True
    assert "barSeriesPlotter" in series["bars"]["plotter"].code


def test_unsupported_marks_are_problems():
    _fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [1, 2, 3], label="a")
    ax.barh([0, 1], [1, 2])
    ax.text(0.5, 0.5, "note")
    client = DygraphClient.from_chart(read_axes(ax))
    assert client.problems == [
        "DygraphClient cannot show horizontal bars",
        "DygraphClient shows only texts on a data point of a series: 'note'",
    ]
    assert write(read_axes(ax), DygraphClient()) == client.problems
    assert client.to_dygraph().to_dict()["attrs"]["labels"][1:] == ["a"]


def test_from_matplotlib_warns_or_raises_on_problems():
    fig, ax = plt.subplots()
    ax.plot([0, 1], [1, 2])
    ax.text(0.5, 0.5, "note")
    with pytest.warns(UserWarning, match="texts on a data point"):
        Dygraph.from_matplotlib(fig)
    with pytest.raises(ValueError, match="texts on a data point"):
        Dygraph.from_matplotlib(fig, strict=True)


def test_from_matplotlib_takes_one_axes_only():
    fig, (left, right) = plt.subplots(1, 2)
    left.plot([0, 1], [1, 2], label="l")
    right.plot([0, 1], [3, 4], label="r")
    with pytest.raises(ValueError, match="2 charts"):
        Dygraph.from_matplotlib(fig)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        config = Dygraph.from_matplotlib(right).to_dict()
    assert config["attrs"]["labels"][1:] == ["r"]
    assert config["data"][1] == [3.0, 4.0]


def test_client_config_is_dygraph_dict():
    client = DygraphClient().line(
        ir.Line(x=(0, 1), y=(1, 2), label="a", color="#123456ff")
    )
    built = client.to_dygraph().to_dict()
    config = client.to_config()
    assert (config["attrs"], config["data"]) == (built["attrs"], built["data"])
    assert client.to_data() is None


def test_area_below_zero_is_filled_line():
    fig, ax = plt.subplots()
    ax.fill_between([0, 1, 2], [-1, -2, -1], label="area")
    config = convert(fig)
    assert config["data"][1] == [-1.0, -2.0, -1.0]
    assert config["attrs"]["series"]["area"]["fillGraph"] is True


def test_unsupported_mark_changes_nothing():
    client = DygraphClient().line(ir.Line(x=(0, 1), y=(1, 2), label="a"))
    with pytest.raises(Unsupported):
        client.line(ir.Line(x=tuple(DAYS[:2]), y=(1, 2), label="b"))
    with pytest.raises(Unsupported):
        client.area(ir.Area(x=(0, 0), height=(1, 2), bottom=(0, 0), color="#00000080"))
    assert [s["name"] for s in client._series] == ["a"]
    assert client._fill_alpha is None


def test_dash_tuple_and_shape_names():
    client = DygraphClient().line(
        ir.Line(x=(0, 1), y=(1, 2), label="a", dash=(3.0, 1.5), shape="triangle-up")
    )
    attrs = client.to_dygraph().to_dict()
    # 3 pt and 1.5 pt are 4 px and 2 px.
    assert attrs["attrs"]["series"]["a"]["strokePattern"] == [4, 2]
    assert attrs["pointShape"] == {"a": "triangle"}


def test_autoscaled_limits_are_left_to_dygraphs():
    fig, ax = plt.subplots()
    ax.plot(DAYS, [1, 2, 3], label="a")
    ax.set_ylim(0, 5)
    attrs = convert(fig)["attrs"]
    assert "dateWindow" not in attrs
    assert attrs["axes"]["y"]["valueRange"] == [0, 5]


def test_figure_legend_orders_series():
    fig, ax = plt.subplots()
    ax.plot([0, 1], [1, 2], label="a")
    ax.plot([0, 1], [2, 3], label="b")
    fig.legend(handles=[ax.lines[1], ax.lines[0]], labels=["b", "a"])
    attrs = convert(fig)["attrs"]
    assert attrs["labels"][1:] == ["b", "a"]
    assert attrs["legend"] == "always"


def test_colour_bar_legend_is_a_problem():
    client = DygraphClient()
    scale = ir.Scale(type="linear", domain=(0.0, 1.0), range=("#000000ff", "#ffffffff"))
    with pytest.raises(Unsupported, match="colour bar"):
        client.legend(ir.Legend(scale=scale))
    assert client._legend is None


def test_bars_side_by_side_share_x_and_multi_column_plotter():
    fig, ax = plt.subplots()
    ax.bar([0 - 0.2, 1 - 0.2], [1, 2], width=0.4, label="a")
    ax.bar([0 + 0.2, 1 + 0.2], [3, 4], width=0.4, label="b")
    config = convert(fig)
    series = config["attrs"]["series"]
    # Both bar series stand on the shared positions 0 and 1.
    assert config["data"] == [[0.0, 1.0], [1.0, 2.0], [3.0, 4.0]]
    assert series["a"]["group"] == series["b"]["group"]
    assert "multiColumnGroupPlotter" in series["a"]["plotter"].code


def test_error_bars_on_every_other_point():
    fig, ax = plt.subplots()
    ax.errorbar([0, 1, 2, 3], [1, 2, 3, 4], yerr=0.5, errorevery=2, label="e")
    config = convert(fig)
    assert config["data"][1] == [
        [0.5, 1.0, 1.5],
        [2.0, 2.0, 2.0],
        [2.5, 3.0, 3.5],
        [4.0, 4.0, 4.0],
    ]


def test_patterns_and_bar_colours_are_problems():
    _fig, ax = plt.subplots()
    ax.plot([0, 1], [1, 2], label="a")
    ax.bar([0, 1], [1, 2], hatch="/", label="hatched")
    ax.bar([2, 3], [1, 2], color=["#ff0000", "#0000ff"], label="coloured")
    client = DygraphClient.from_chart(read_axes(ax))
    assert client.problems == [
        "DygraphClient cannot show the fill pattern '/'",
        "DygraphClient cannot show bars of different colours",
    ]


def test_bars_keep_the_autoscaled_x_range():
    fig, ax = plt.subplots()
    ax.bar([0, 1], [1, 2], label="a")
    left, right = ax.get_xlim()
    attrs = convert(fig)["attrs"]
    assert attrs["dateWindow"] == [left, right]
    assert left < -0.4  # half a bar width beyond the first bar centre


def test_dodged_bars_with_error_bars_are_a_problem():
    fig, ax = plt.subplots()
    ax.bar([-0.2, 0.8], [1, 2], width=0.4, yerr=0.1, label="a")
    ax.bar([0.2, 1.2], [3, 4], width=0.4, yerr=0.1, label="b")
    with pytest.raises(ValueError, match="on top of each other"):
        Dygraph.from_matplotlib(fig, strict=True)


def test_stackplot_alone_uses_stacked_graph():
    fig, ax = plt.subplots()
    ax.stackplot(DAYS, [1, 2, 1.5], [0.5, 0.5, 1.0], labels=["coal", "gas"], alpha=0.5)
    ax.legend(loc="upper left", reverse=True)  # legend lists gas first
    attrs = convert(fig)["attrs"]
    config = convert(fig)
    # The values are the heights. dygraphs stacks the first column on top, so
    # gas, the upper part, comes first and coal stays at the bottom.
    assert attrs["labels"][1:] == ["gas", "coal"]
    assert config["data"][1:] == [[0.5, 0.5, 1.0], [1.0, 2.0, 1.5]]
    assert (attrs["stackedGraph"], attrs["fillGraph"], attrs["fillAlpha"]) == (
        True,
        True,
        0.5,
    )
    assert attrs["axes"]["y"]["valueRange"][0] == 0  # matplotlib's range, from zero


def test_stacked_bars_next_to_a_line_use_stacked_bar_group():
    fig, ax = plt.subplots()
    ax.bar([0, 1], [1, 2], label="low")
    ax.bar([0, 1], [3, 1], bottom=[1, 2], label="high")
    ax.plot([0, 1], [5, 5], label="target")
    config = convert(fig)
    series = config["attrs"]["series"]
    assert config["attrs"]["labels"][1:] == ["high", "low", "target"]
    assert config["data"][1:] == [[3.0, 1.0], [1.0, 2.0], [5.0, 5.0]]
    left, right = fig.axes[0].get_ylim()
    assert config["attrs"]["axes"]["y"]["valueRange"] == [left, right]
    assert series["low"]["group"] == series["high"]["group"]
    assert "group" not in series["target"]
    assert "stackedGraph" not in config["attrs"]


def test_stack_next_to_a_band_is_a_problem():
    def area(label, bottom, height):
        return ir.Area(x=(0, 1), height=height, bottom=bottom, label=label)

    stack = ir.Group("stack", (area("a", (0, 0), (1, 2)), area("b", (1, 2), (1, 1))))
    band = area("band", (1, 1), (1, 2))
    client = DygraphClient().stack(stack)
    with pytest.raises(Unsupported, match="next to a stack"):
        client.area(band)
    client = DygraphClient().area(band)
    with pytest.raises(Unsupported, match="next to bands"):
        client.stack(stack)
    assert [s["name"] for s in client._series] == ["band"]


def test_log_scales():
    fig, ax = plt.subplots()
    ax.plot([1, 10, 100], [1, 10, 100], label="a")
    ax.set_xscale("log")
    ax.set_yscale("log")
    attrs = convert(fig)["attrs"]
    assert attrs["axes"]["x"]["logscale"] is True
    assert attrs["logscale"] is True


def test_symlog_is_a_problem():
    _fig, ax = plt.subplots()
    ax.plot([0, 1], [1, 2], label="a")
    ax.set_yscale("symlog")
    client = DygraphClient.from_chart(read_axes(ax))
    assert client.problems == ["DygraphClient cannot show a y scale 'symlog'"]


def test_texts_on_data_points_are_annotations():
    fig, ax = plt.subplots()
    ax.plot(DAYS, [1, 2, 3], label="a")
    ax.text(DAYS[1], 2, "peak")
    ax.annotate(
        "start", xy=(DAYS[0], 1), xytext=(DAYS[1], 0.5), arrowprops={"arrowstyle": "->"}
    )
    annotations = convert(fig)["annotations"]
    assert [(a["x"], a["shortText"], a["series"]) for a in annotations] == [
        ("2024-01-02T00:00:00.000Z", "peak", "a"),
        ("2024-01-01T00:00:00.000Z", "start", "a"),
    ]
    assert annotations[0]["width"] == 7 * 4 + 8


def test_text_off_the_series_is_a_problem():
    _fig, ax = plt.subplots()
    ax.plot([0, 1], [1, 2], label="a")
    ax.text(0.5, 1.5, "between")
    ax.text(0.1, 0.9, "corner", transform=ax.transAxes)
    client = DygraphClient.from_chart(read_axes(ax))
    assert client.problems == [
        "DygraphClient shows only texts on a data point of a series: 'between'",
        "DygraphClient shows only texts on a data point",
    ]


def test_named_ticks_become_ticker_functions():
    fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [1, 2, 3], label="a")
    ax.set_xticks([0, 2], ["low", "</script>high"])
    ax.set_yticks([1, 3], ["one", "three"])
    attrs = convert(fig)["attrs"]
    x_ticker = attrs["axes"]["x"]["ticker"].code
    assert '{"v": 0.0, "label": "low"}' in x_ticker
    # HTML-escaped for dygraphs, then the & escaped for the <script> block.
    assert "\\u0026lt;/script\\u0026gt;high" in x_ticker
    assert "</script>" not in x_ticker
    assert '{"v": 3.0, "label": "three"}' in attrs["axes"]["y"]["ticker"].code


def _run_js(code, values, *, axis_range=None):
    """Return what the JS function gives for each value, run in node."""
    import json
    import shutil
    import subprocess

    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node to run the generated JS")
    graph = "null"
    if axis_range is not None:
        graph = f"{{xAxisRange: () => {axis_range}, yAxisRange: () => {axis_range}}}"
    script = (
        f"const f = {code};\n"
        f"console.log(JSON.stringify({json.dumps(values)}.map(v => f(v, null, null, {graph}))));"
    )
    out = subprocess.run(
        [node, "-e", script], capture_output=True, text=True, check=True
    )
    return json.loads(out.stdout)


@pytest.mark.parametrize(
    "template",
    [
        "{x:,.2f}",
        "{x:.0%}",
        "{x:.1f}%",
        "{x:d}",
        "{x:.2e}",
        "{x:+.1f}",
        "{x:_.0f}",
        "$ {x:.3g} M",
    ],
)
def test_tick_format_matches_python(template):
    from dygraphs.chartbridge import _formatter

    values = [0.0, 0.5, 2.5, 0.125, -0.4, -1234.567, 98765.4321, 0.012345, 1e-07]
    expected = [
        template.format(x=v) if "d}" not in template else template.format(x=int(v))
        for v in values
    ]
    assert _run_js(_formatter(template, 1.0, False, "y"), values) == expected


def test_tick_format_with_factor_and_auto_decimals():
    from dygraphs.chartbridge import _formatter

    # Fractions shown as percent numbers: the value times 100, "{x:.0f}".
    assert _run_js(_formatter("{x:.0f}", 100.0, False, "y"), [0.25]) == ["25"]
    # auto: a view 0.05 wide in percent points (5 % wide) / 5 → 1 decimal... in %:
    # span = 0.05 * 100 = 5, 5 / 5 = 1, so 0 decimals; a view 0.005 wide → 1 decimal.
    code = _formatter("{x:.0%}", 1.0, True, "y")
    assert _run_js(code, [0.123], axis_range="[0, 0.05]") == ["12%"]
    assert _run_js(code, [0.123], axis_range="[0, 0.005]") == ["12.3%"]


def test_tick_formats_reach_the_axes():
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0.1, 0.2], label="a")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(xmax=1, decimals=1))
    attrs = convert(fig)["attrs"]
    y = attrs["axes"]["y"]
    assert y["axisLabelFormatter"].code == y["valueFormatter"].code
    assert _run_js(y["valueFormatter"].code, [0.123]) == ["12.3%"]


def test_unknown_tick_format_is_a_problem():
    client = DygraphClient()
    with pytest.raises(Unsupported, match="tick labels like"):
        client.set_yformat("{x:>10.2f}")


def test_categories_take_positions_and_names():
    """matplotlib puts categories at 0, 1, 2 in the order they first appear."""
    fig, ax = plt.subplots()
    ax.bar(["b", "a"], [1, 2], label="n")
    ax.plot(["a", "c"], [3, 4], label="m")
    ax.text("c", 4, "top")
    config = convert(fig)
    assert config["data"] == [[0, 1, 2], [1.0, 2.0, None], [None, 3.0, 4.0]]
    x = config["attrs"]["axes"]["x"]
    assert '{"v": 0.0, "label": "b"}, {"v": 1.0, "label": "a"}' in x["ticker"].code
    assert '{"v": 2.0, "label": "c"}' in x["ticker"].code
    assert _run_js(x["valueFormatter"].code, [1, 2, 0.5]) == ["a", "c", 0.5]
    assert config["annotations"][0]["x"] == 2


def test_category_mark_that_fails_adds_no_category():
    _fig, ax = plt.subplots()
    ax.plot(["a", "b"], [1, 2], label="m")
    client = DygraphClient()
    bar = ir.Bar(x=("c",), height=(1.0,), bottom=(1.0,))
    with pytest.raises(Unsupported):
        client.bar(bar)
    write(read_axes(ax), client)
    code = client.to_dygraph().to_dict()["attrs"]["axes"]["x"]["ticker"].code
    assert '"c"' not in code


def test_horizontal_areas_and_limit_error_bars_are_problems():
    _fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [1, 2, 3], label="a")
    ax.fill_betweenx([0, 1, 2], [0, 1, 0])
    ax.errorbar([1, 2], [1, 2], yerr=[0.1, 0.1], lolims=[True, False])
    client = DygraphClient.from_chart(read_axes(ax))
    assert client.problems == [
        "DygraphClient cannot show a horizontal area",
        "DygraphClient cannot show error bars that mark limits",
    ]


def test_see_through_points_and_stepped_areas():
    fig, ax = plt.subplots()
    ax.scatter([0, 1, 2], [1, 3, 2], color="#ff0000", alpha=0.5, label="p")
    ax.fill_between([0, 1, 2], [2, 1, 3], step="post", label="f")
    ax.fill_between([0, 1, 2], [3, 4, 5], [4, 6, 7], step="post", label="b")
    attrs = convert(fig)["attrs"]
    series = attrs["series"]
    assert attrs["colors"][attrs["labels"].index("p") - 1] == "rgba(255, 0, 0, 0.5)"
    assert series["f"]["stepPlot"] is True
    assert series["b"]["stepPlot"] is True


def test_stems_use_the_stem_plotter():
    fig, ax = plt.subplots()
    ax.stem([0, 1, 2], [1, -3, 2], label="s")
    attrs = convert(fig)["attrs"]
    assert attrs["series"]["s"]["plotter"].code == "stemPlotter"
    assert attrs["colors"] == ["#1f77b4"]
    # The base line is a limit at zero; matplotlib's base is red ("C3").
    events = convert(fig)["events"]
    assert [(e["pos"], e["color"], e["axis"]) for e in events] == [(0, "#d62728", "y")]


def test_stems_off_zero_are_a_problem():
    _fig, ax = plt.subplots()
    ax.stem([0, 1, 2], [1, 3, 2], bottom=1, label="s")
    with pytest.raises(Unsupported, match="stems from zero to their heads only"):
        DygraphClient().stem(read_axes(ax).marks[0])


def _node(script):
    """Return the JSON that a node script prints."""
    import json
    import shutil
    import subprocess

    node = shutil.which("node")
    if node is None:
        pytest.skip("needs node to run the generated JS")
    out = subprocess.run(
        [node, "-e", script], capture_output=True, text=True, check=True
    )
    return json.loads(out.stdout)


def test_grid_only_where_matplotlib_draws_it():
    fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [1, 2, 3], label="a")
    axes = convert(fig)["attrs"]["axes"]
    assert (axes["x"]["drawGrid"], axes["y"]["drawGrid"]) == (False, False)
    ax.grid(True, axis="y")
    axes = convert(fig)["attrs"]["axes"]
    assert (axes["x"]["drawGrid"], axes["y"]["drawGrid"]) == (False, True)
    ax.grid(True)
    axes = convert(fig)["attrs"]["axes"]
    assert (axes["x"]["drawGrid"], axes["y"]["drawGrid"]) == (True, True)


def test_hidden_tick_labels_are_empty_text():
    fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [1, 2, 3], label="a")
    ax.tick_params(labelbottom=False)
    axes = convert(fig)["attrs"]["axes"]
    assert _run_js(axes["x"]["axisLabelFormatter"].code, [0, 1.5]) == ["", ""]
    assert "axisLabelFormatter" not in axes["y"]


def test_tick_step_places_ticks_at_its_multiples():
    from matplotlib.ticker import MultipleLocator

    fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [1, 2, 3], label="a")
    ax.yaxis.set_major_locator(MultipleLocator(0.5))
    code = convert(fig)["attrs"]["axes"]["y"]["ticker"].code
    ticks = _node(
        f"const f = {code};\n"
        "const opts = name => v => 'v' + v;\n"
        "console.log(JSON.stringify(f(0.2, 1.6, 300, opts, null, null)));"
    )
    assert ticks == [
        {"v": 0.5, "label": "v0.5"},
        {"v": 1, "label": "v1"},
        {"v": 1.5, "label": "v1.5"},
    ]


def test_tick_step_on_a_date_or_log_axis_is_a_problem():
    client = DygraphClient().line(ir.Line(x=tuple(DAYS), y=(1, 2, 3)))
    with pytest.raises(Unsupported, match="date axis"):
        client.set_xtickstep(1.0)
    client.set_yscale("log")
    with pytest.raises(Unsupported, match="log axis"):
        client.set_ytickstep(1.0)


@pytest.mark.parametrize(
    "template",
    ["%Y-%m-%d", "%b %y", "%A %d %B", "%H:%M:%S %I%p", "day %j, 100%%", "<%m>"],
)
def test_date_format_matches_strftime(template):
    from matplotlib.dates import DateFormatter

    fig, ax = plt.subplots()
    ax.plot(DAYS, [1, 2, 3], label="a")
    ax.xaxis.set_major_formatter(DateFormatter(template))
    axes = convert(fig)["attrs"]["axes"]
    code = axes["x"]["axisLabelFormatter"].code
    when = datetime.datetime(2024, 3, 5, 14, 7, 9)
    label = _node(
        f"const f = {code};\n"
        "const opts = name => name === 'labelsUTC';\n"
        "console.log(JSON.stringify(f(new Date(Date.UTC(2024, 2, 5, 14, 7, 9)), 0, opts, null)));"
    )
    import html

    assert label == html.escape(when.strftime(template))
    assert "valueFormatter" not in axes["x"]


def test_unknown_date_directive_is_a_problem():
    client = DygraphClient().line(ir.Line(x=tuple(DAYS), y=(1, 2, 3)))
    with pytest.raises(Unsupported, match="dates like '%Y %Z'"):
        client.set_xformat("%Y %Z")


def test_categories_take_the_axis_order():
    """Categories known to the axis before the data keep their positions."""
    fig, ax = plt.subplots()
    ax.xaxis.update_units(["a", "b", "c"])
    ax.plot(["c", "a"], [1, 2], label="m")
    config = convert(fig)
    assert config["data"][0] == [0, 2]
    assert '{"v": 1.0, "label": "b"}' in config["attrs"]["axes"]["x"]["ticker"].code
