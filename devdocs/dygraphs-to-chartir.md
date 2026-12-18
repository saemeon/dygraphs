# Reading a Dygraph into chartir

Not planned; written on 2026-12-18 to think the direction through. The question: if a `Dygraph` could be read into chartir (and so be written to matplotlib, plotly or other chartbridge clients), what would carry over and what would be lost?

A reader would take `Dygraph.to_dict()`: the data, `attrs` (the dygraphs options, global, per axis and per series), `annotations`, `shadings`, `events`, plugins, plotters and extra JS. It would live here, next to `DygraphClient` (for example `dygraphs.chartbridge.read_dygraph(dg) -> ir.Chart`), as chartbridge keeps no dygraphs code.

## What chartir already covers
Series over one x column map to chartir marks with no loss: lines (`strokeWidth`, `strokePattern`, `stepPlot`), points (`drawPoints`, `pointSize`, `pointShape`), filled lines (`fillGraph`), bars (`bar_series`, `multi_column_group`, `stacked_bar_group`), stacks (`stackedGraph`), stems, custom bars and error bars (chartir `with_errors` or an area band), the y2 axis, log scales, axis labels, title, `valueRange` and `dateWindow` (limits), `periodicity` (time unit), shadings (`Rect`), events and limits (`Rule` with label), annotations (`Text` on a point), resolved colours and `fillAlpha`.

The formatters, tickers and plotters that `DygraphClient` writes are known code: a reader can recognise them and read them back (format string, named ticks, plotter kind). Other JS functions are opaque.

## (a) Static look that matplotlib has, but chartir lacks
| dygraphs option or feature | matplotlib equivalent | What a reader keeps | What it loses |
|---|---|---|---|
| `drawGrid`, `gridLineColor`, `gridLineWidth` (per axis) | `ax.grid(...)` | nothing | grid on or off and its style |
| `axisLineColor`, `axisLineWidth`, `axisLabelColor`, `axisLabelFontSize`, `axisTickSize`, `drawXAxis`, `drawYAxis` | spines and tick params | nothing | axis style; hidden axes |
| `drawAxesAtZero` | spines at zero | nothing | axis position |
| `includeZero` | margins, sticky edges | the limits, if the reader resolves the range | the rule "always include zero" |
| `labelsKMB`, `labelsKMG2` | `EngFormatter` | nothing; a Python format string cannot give SI suffixes | the suffix formatting |
| `digitsAfterDecimal`, `sigFigs`, `maxNumberWidth` | `FormatStrFormatter` | a format string (`{x:.2f}`, `{x:.3g}`) | the switch to scientific above `maxNumberWidth` |
| `strokeBorderWidth`, `strokeBorderColor` | path effects (stroke) | the line | the border |
| `candlestick`, `candlestick_group` | mplfinance | bars and rules, if built as a group | the OHLC meaning; chartir has no candle mark |
| `shadow`, `filled_line`, `error_fill`, `ribbon` | `fill_between`, `axvspan` | areas and rectangles | that they are one feature |
| `errorBars` with `sigma`, `fractions`, `wilsonInterval` | computed error bars | the computed low and high ends | the model behind them (sd × sigma, binomial ratio) |
| `visibility` | `set_visible(False)` | the visible series | the hidden series; chartir has no visible flag |
| `legendFormatter`, `legend(show=...)` | legend handler | the entry labels | the custom HTML legend and when it shows |
| `titleHeight`, `axisLabelWidth`, `rightGap`, `pixelsPerLabel` | figure layout | nothing | pixel layout |
| `drawGapEdgePoints` | markers at gaps | nothing | markers at the ends of gaps |
| `labelsUTC` | tz of the date locator | the dates | the time zone of the labels, unless chartir dates keep tz |

## (b) Interactive features with no static equivalent
| Feature | What a reader keeps | What it loses |
|---|---|---|
| Zoom window (`dateWindow`, drag to zoom, `unzoom`) | the window now as axis limits | zoom, pan, `animatedZooms`, `panEdgeFraction`, `disableZoom`, `retain_date_window` |
| Range selector (`range_selector`) | nothing; perhaps the window as limits | the overview plot and its handles |
| Rolling average (`roller`, `rollPeriod`) | the rolled values, if the reader applies the roll | the raw data and the roll control |
| Series highlight (`highlight`), hover legend, `crosshair` | nothing | hover behaviour |
| Synchronised charts (`sync_group`, `group`) | each chart alone; a figure of several charts if the reader gets the group | the shared zoom and hover |
| Callbacks (`callbacks`: click, draw, zoom, point click) | nothing | all of them |
| Annotation tooltips, icons, click handlers | the text at the point | tooltip, icon, `attachAtBottom`, handlers |
| `connectSeparatedPoints` | lines with the missing points dropped, which draws them joined | the difference between "no value" and "joined" |
| Custom bars, error bars | the band or error bars | the hover legend that shows low and high |
| Modebar, PNG capture, Dash and Shiny bindings | nothing | all of them; they are adapters, not the chart |

## (c) Features that only make sense for dygraphs
| Feature | What a reader keeps | What it loses |
|---|---|---|
| Custom plotters (`custom_plotter`, plotters not written by `DygraphClient`) | the data as lines | the drawing |
| Plugins (`plugin`, `rebase`, `unzoom`, `crosshair`) | for `rebase`, the rebased values, if the reader applies it | the plugin |
| Data handlers (`data_handler`), `series_data` | the data after the handler, only if the reader runs the JS | the handler |
| `css`, `dependency`, extra JS | nothing | all of it |
| Opaque JS formatters and tickers | nothing | tick labels and hover values |

## Options for a round trip
- A reader that keeps only what chartir has. Simple; everything in (a) to (c) is lost.
- A reader that also keeps the static state of (b): window as limits, roll and rebase applied, hidden series dropped. The output looks as the chart looks now.
- An extension field: chartir has `Figure.meta`; a reader could put the dygraphs options that chartir lacks under `meta["dygraphs"]`, and `DygraphClient` could read them back. That gives dygraphs → chartir → dygraphs with no loss, while other clients ignore the field. It needs a chartbridge decision, as `meta` is per figure, not per chart or series.
- For (a), the gap is in chartir. Grid, axis style and SI suffixes are common in matplotlib too, so fields for them would help the matplotlib reader as well.
