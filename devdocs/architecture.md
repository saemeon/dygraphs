# Architecture

## Design
- Port of the R dygraphs API. The builder `Dygraph(data).series(...).options(...)` is the equivalent of R's `dygraph(data) %>% dySeries(...) %>% dyOptions(...)`.
- Declarative alternative: `Dygraph(data, options=Options(...), series=[Series(...)])`. The dataclasses in `declarative.py` mirror the builder methods. Users can mix both styles. No R analogue.
- Framework-agnostic core: `Dygraph` produces a config (`to_dict`, `to_js`) or a standalone page (`to_html`). It has no framework methods, like `plotly.graph_objects.Figure`. The Dash and Shiny adapters are separate subpackages.
- One shared renderer: `src/dygraphs/assets/render_core.js` defines `window.dygraphs.render(container, config, options)`. Both adapters call it, so a renderer fix applies to both.

## R parity
Mapping rule: drop `dy`, snake_case the rest. The table follows `dygraphs-r/NAMESPACE` (37 exported `dy*` functions and the `dygraph` constructor) and groups by source file in `dygraphs-r/R/`.

| R function | Python | R source |
|---|---|---|
| `dygraph(data, ...)` | `Dygraph(data, ...)` | `dygraph.R` |
| `dyOptions` | `.options()` | `options.R` |
| `dyAxis` | `.axis()` | `axis.R` |
| `dySeries` | `.series()` | `series.R` |
| `dyGroup` | `.group()` | `group.R` |
| `dyLegend` | `.legend()` | `legend.R` |
| `dyHighlight` | `.highlight()` | `highlight.R` |
| `dyAnnotation` | `.annotation()` | `annotation.R` |
| `dyShading` | `.shading()` | `shading.R` |
| `dyEvent` | `.event()` | `event.R` |
| `dyLimit` | `.limit()` | `event.R` |
| `dyRangeSelector` | `.range_selector()` | `range-selector.R` |
| `dyRoller` | `.roller()` | `roller.R` |
| `dyCallbacks` | `.callbacks()` | `callbacks.R` |
| `dyCSS` | `.css()` | `css.R` |
| `dyBarChart` | `.bar_chart()` | `candlestick.R` |
| `dyStackedBarChart` | `.stacked_bar_chart()` | `candlestick.R` |
| `dyMultiColumn` | `.multi_column()` | `candlestick.R` |
| `dyBarSeries` | `.bar_series()` | `candlestick.R` |
| `dyStemSeries` | `.stem_series()` | `candlestick.R` |
| `dyShadow` | `.shadow()` | `candlestick.R` |
| `dyFilledLine` | `.filled_line()` | `candlestick.R` |
| `dyErrorFill` | `.error_fill()` | `candlestick.R` |
| `dyCandlestick` | `.candlestick()` | `candlestick.R` |
| `dyMultiColumnGroup` | `.multi_column_group()` | `candlestick.R` |
| `dyCandlestickGroup` | `.candlestick_group()` | `candlestick.R` |
| `dyStackedBarGroup` | `.stacked_bar_group()` | `candlestick.R` |
| `dyStackedLineGroup` | `.stacked_line_group()` | `candlestick.R` |
| `dyStackedRibbonGroup` | `.stacked_ribbon_group()` | `candlestick.R` |
| `dyUnzoom` | `.unzoom()` | `plugins.R` |
| `dyCrosshair` | `.crosshair()` | `plugins.R` |
| `dyRibbon` | `.ribbon()` | `plugins.R` |
| `dyRebase` | `.rebase()` | `rebase.R` |
| `dyPlugin` | `.plugin()` | `plugins.R` |
| `dyPlotter` | `.custom_plotter()` (avoids a clash with the constructor's `plotter=`) | `plotters.R` |
| `dyDataHandler` | `.data_handler()` | `plotters.R` |
| `dySeriesData` | `.series_data()` | `series.R` |
| `dyDependency` | `.dependency()` | `dependency.R` |

`.dependency()` takes the parts of R's `htmltools::htmlDependency` (`name`, `version`, `src`, `script`, `stylesheet`), reads the files eagerly and inlines them as `<script>` and `<style>` tags in `to_html()`.

### Constructor
R: `dygraph(data, main, xlab, ylab, periodicity, group, elementId, width, height)`. Python: `Dygraph(data, title, xlab, ylab, periodicity, group, width, height, ...)`.
- `main` → `title` is the only rename.
- `periodicity` accepts the nine values of `xts::periodicity$scale` (`"yearly"` … `"milliseconds"`); `None` auto-detects from the pandas index. With numeric data it raises `ValueError`.
- `elementId` has no equivalent: the Dash adapter uses the chart id, Shiny the output id.

### Behaviour
- The table shows only that the methods exist. `tests/integration/test_r_parity.py` checks per-parameter behaviour: it runs `Rscript` and diffs the JSON of both sides.
- `tests/dygraphs/test_coverage_gaps.py` holds an older parameter-level audit (point shapes, axis branches, group options, annotation fields, range selector edges, CSS, `to_html` variants, JSON edge cases, ribbon plugin).
- Some storage differs from R on purpose: see `devdocs/memory.md`.

## matplotlib (Python-only)
`Dygraph.from_matplotlib(fig)` reads a figure with chartbridge (`chartbridge.read`) into chartir, its neutral chart format, and writes that with `chartbridge.write` to `dygraphs.chartbridge.DygraphClient`. The client follows chartbridge's `Target` protocol (chartir 0.3): each mark method takes the typed mark (`line(mark: ir.Line)`), each group method the `ir.Group`, and the axis setters take the axis ID (`set_ylim(bottom, top, yaxis="y2")`). Every method it does not override raises `Unsupported`, which `write` returns as a problem; a method that raises changes nothing. Colours come as `#rrggbbaa`, dashes and shapes with neutral names (`dashed`, `triangle-up`), which the client maps to dygraphs' stroke patterns and point shapes. chartbridge keeps the protocol; the dygraphs client lives here.
- The client collects series and builds the `Dygraph` through public methods in `to_dygraph()`. The x values of all series form one column; a series has `None` where it has no value.
- Areas, bands and error bars become custom bars `[low, value, high]`; once one series has them, all series do (a plain series is `[y, y, y]`). An area with one edge on zero is a filled line (`fill_graph`) when no other series needs custom bars. dygraphs has one `fillAlpha` per chart, so fills of different opacity are a problem. dygraphs has one x axis and the y axes `y` and `y2`; marks on other axes are problems.
- Bars side by side (chartir `dodge`, parts on shared x) use `Dygraph.multi_column_group`. Per-bar colours and fill patterns are problems; hollow markers are drawn filled. With `errorevery`, points without error bars get `[y, y, y]`, so the band narrows to the line between error points.
- Legends (chartir `ir.Legend`, once per legend): the entry labels order the series and the legend shows always; a colour bar is a problem. A figure legend belongs to the figure's one chart.
- Categories on x take their positions 0, 1, 2, ... from `set_xunit`, which `write` calls before the marks; without it, in the order they first appear. A ticker names them, a value formatter names the hovered one.
- Stacks: stacked areas alone use dygraphs' `stackedGraph` with `fillGraph`; stacked areas beside other series use `Dygraph.stacked_ribbon_group`, stacked bars `Dygraph.stacked_bar_group`. dygraphs stacks the first column on top, so the client puts the parts in reverse. Charts with bars, stacks or areas on zero keep matplotlib's y range, since dygraphs' autoscale leaves out zero.
- Stems (chartir group `stem`) use `Dygraph.stem_series`; stems must start at zero, and the base line becomes a limit at zero across the whole plot. dygraphs draws the heads as small hollow circles in the colour of the stems.
- Log scales (`set_xscale`/`set_yscale` "log") set `logscale` on the axis; `symlog` and `logit` are problems.
- A text on a data point of a series (the arrow tip, else the anchor) becomes an annotation on that series; other texts are problems.
- Named ticks (`set_xticks`/`set_yticks`) become an axis `ticker` function. Tick formats (`set_xformat`/`set_yformat`, a Python format string with `factor` and `auto`) become `axisLabelFormatter` and `valueFormatter` functions; a small JS port of Python's format spec (types f, e, g, %, grouping, sign) runs in the page. Names and affixes are HTML-escaped, then written as JS escapes, because dygraphs puts tick labels into the page as HTML and JS code goes in unescaped. Date axes refuse named ticks. A date format (strftime, from `DateFormatter`) becomes an `axisLabelFormatter` only, so the hover keeps the full date; it knows %Y %y %m %d %H %I %M %S %p %b %B %a %A %j %% in English, and reads `labelsUTC`.
- Grid lines: chartir draws none unless `Axis.grid`, so `drawGrid` is false on x and y unless `set_xgrid`/`set_ygrid` asks. Hidden tick labels (`set_yticklabels_visible(False)`) are an `axisLabelFormatter` that gives empty text, so ticks, grid and hover values stay; `drawAxis` would hide the axis line too. A tick step (`MultipleLocator`) is a ticker at the multiples of the step, labelled by the axis's label formatter; with more than 1000 ticks it falls back to dygraphs' `numericTicks`. Date and log axes refuse a tick step.
- `axvline`/`axhline` become events and limits, `axvspan`/`axhspan` shadings. Only lines and rectangles across the whole plot map.
- Limits that followed the data (`auto=True` in `set_xlim`/`set_ylim`, chartbridge's `Axis.autoscale`) are left to dygraphs' own autoscaling; limits set in matplotlib carry over. `from_matplotlib` reports `Figure.unread` (e.g. a figure legend) as problems.
- x limits set `attrs.dateWindow` directly: R sets it only through `dyRangeSelector`, which would add the range selector.
- chartbridge is the optional `matplotlib` extra, imported inside the functions that need it.
- What the client still refuses or ignores, with effort: `devdocs/matplotlib-coverage.md`. The design note for the reverse direction, a reader of a `Dygraph` into chartir (ROADMAP Ideas): `devdocs/dygraphs-to-chartir.md`.

## Dash adapter
The adapter (`src/dygraphs/dash/`) follows the R htmlwidgets model. Every mechanism is documented in dash-wrap's README or in Dash's docs; nothing is hidden.
- `DygraphChart(figure, id=...)` inherits from `dash_wrap.ComponentWrapper`. The outer `html.Div` has no id (dash-wrap convention, avoids `DuplicateIdError`). It holds two siblings: `dcc.Store(id=id)` with the config (the chart's identity), and `html.Div(id=f"{id}-container")`, where the JS renders.
- dash-wrap gives two mechanisms: `_set_random_id` returns the store id, so `Output(chart, "data")` resolves; `__class__` is spoofed, so `isinstance(chart, dcc.Store)` is true. `register_proxy_defaults(dcc.Store, ("data",))` runs once at import.
- `chart.chart_id` gives the store id. `chart.id` raises an `AttributeError` that points to `.chart_id`, while `hasattr(chart, "id")` stays false, so Dash's duplicate-id walk skips the wrapper.
- One write channel: every change (data, attrs, styling) goes through `Output(chart, "data")` with a `Dygraph.to_js()` dict. `DygraphChart(None, id=...)` is an empty placeholder until a callback pushes a config.
- `dash_render.js` is the Dash shim: it inlines `render_core.js`, loads `dygraph.css` and `dygraph.min.js` from the CDN, builds the modebar scaffold and installs the PNG capture and reset-zoom buttons.
- `render_core.js`: `processJsMarkers`, `evalExtraJs`, group sync, plugins, point shapes, overlays (annotations, shadings, events), dateWindow ISO → ms, the `Dygraph.Interaction.defaultModel` shim, destroy and recreate, resize observer. It returns early on an empty config. A caller-provided scaffold builder lets Dash add the modebar; Shiny uses a plain div.
- Destroy and recreate on every update, like R's `renderValue`. `retain_date_window=True` keeps the zoom; the default `False` matches R.
- A clientside callback per chart (needs `dash>=2.9.0`) targets the store with `allow_duplicate=True` and returns `no_update`, so there is no feedback loop.
- Capture: `capture.py` re-exports `dash_capture.MULTI_CANVAS_CAPTURE_JS` (DPR-aware multi-canvas PNG). The modebar camera button and `dygraph_strategy()` for dash-capture use it.
- `StackedBarChart` has the same wrapper shape and `.chart_id`, but its own small canvas renderer (not dygraphs.js).

### Why this shape
R dygraphs uses htmlwidgets: one `.js` asset per page via `<script src>`, one `renderValue(x)` per chart, destroy and recreate on update, and a closure that holds the live instance. The Dash adapter matches this as far as Dash allows: a store and a clientside callback instead of htmlwidgets, an IIFE-guarded inline script instead of `<script src>`, and `container._dygraphInstance` on the DOM instead of a closure, because a clientside callback cannot keep state between calls.

## Shiny adapter
A thin shim over `render_core.js`; Shiny already does most of what Dash forces the adapter to rebuild. Target: `@render_dygraph` feels like `@render.plot` and `output_dygraph(id)` like `ui.output_plot(id)` (ROADMAP Shiny parity items).
- `dygraph_ui(element_id, ...)` returns a `TagList`: CDN links, `render_core.js`, the target div and a custom-message handler keyed `dygraphs_{element_id}` that calls `window.dygraphs.render(el, config)`.
- `render_dygraph(session, element_id, dg)` is async. It sends `dg.to_js()` (or `None` to clear) with `session.send_custom_message()`.
- No `StackedBarChart`, modebar or capture in Shiny yet.

## Deferred: opts store
A second store for cheap cosmetic updates: a dict of option overrides merged on top of the config without destroy and recreate. Removed before 1.0 (log 2026-04-20); R has no equivalent, and two write channels cost more thought than they saved for typical chart sizes. Bring it back if users hit performance walls with large data and frequent, slider-driven style changes. About 25 lines of Python, 5 of JS and a doc block:
1. In `DygraphChart.__init__`, add `dcc.Store(id=f"{chart_id}-opts", data=None)` to the children and keep a reference.
2. Add a `chart.opts` property that returns that store (not proxied). Users write `Output(chart.opts, "data")` or the string id.
3. Add `Input(opts_store.id, "data")` to the per-chart clientside callback, next to the main store.
4. Pass `optsOverride` through the render shim built by `_build_render_js`.
5. In the renderer, after copying `config.attrs` into `opts`, `Object.assign(opts, optsOverride)` before `processJsMarkers(opts)`, so markers in the override resolve too. Restore the static assertion that `processJsMarkers` follows `Object.assign`.
6. Docs: a "two write channels" table in `docs/index.md` that says when the second channel is worth it.
