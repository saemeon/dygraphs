# Log

Append-only. Format: `## [YYYY-MM-DD] decision|done|finding|revisit | title`.

## [2026-04-09] decision | R feature parity is the goal
The Python API stays as close to R dygraphs as Python idioms allow: every exported `dy*` function becomes a `Dygraph` method without the `dy` prefix, in snake_case. Python-only additions are documented as such. Mapping: `devdocs/architecture.md` "R parity".

## [2026-04-09] done | R parity complete at function level
`.dependency()` ports `dyDependency` (37 of 37 functions). The constructor gained `periodicity=` with the nine `xts::periodicity$scale` values; `main` → `title` is confirmed as the only constructor rename. `test_r_parity.py` grew from 18 to 27 of 37 methods with explicit R-vs-Python comparisons; the rest are covered through wrapper tests. Fixed the global name collision between `fillplotter.js` and `filledline.js` (gotcha in `devdocs/memory.md`), with two regression tests in `test_plotters.py`.

## [2026-04-09] done | Pythonic UX polish
`.series([...])` accepts R's error-band list; `_repr_html_` and `.show()` display charts in Jupyter; `.css()` accepts raw CSS strings; `examples/gallery.py` split into the five-chapter package `examples/gallery_pkg/` (byte-identical output); `.sync_group(name)` alias and docstring warnings for `.group()` versus `group=`.

## [2026-04-09] done | Dash renderer cleanup
Renderer JS moved from a Python f-string to `assets/dash_render.js`. Always destroy and recreate on update, like R; `retain_date_window=True` keeps the zoom (default `False`, as in R). Fixed the `__JS__:` marker slice off-by-one (Dash and Shiny), DPR cropping in multi-canvas capture, and an IIFE-versus-statement bug in `dygraph_strategy()`. Modebar and dash-capture wizard share one capture JS.

## [2026-04-09] decision | Static JS assertions over Selenium for renderer regressions
`tests/dash/test_render_js_correctness.py` holds one static assertion per bug class; browser tests stay minimal. Static checks run in under a millisecond, a Selenium test takes about 55 s and needs Chrome. Reasons in `devdocs/memory.md` "Tests".

## [2026-04-09] finding | Renderer in `html.Script` does not run
Moving the renderer into `html.Script(...)` in the layout failed: React does not execute `<script>` tags from its virtual DOM. Reverted to inlining in the per-chart callback body.

## [2026-04-20] decision | `DygraphChart` on dash-wrap, hard cut from `DyGraph`
The Dash component is `DygraphChart(figure, id=...)`, built on `dash_wrap.ComponentWrapper` (dash-wrap from PyPI, `dygraphs[dash]` dependency). Not named `Graph`: the `dcc.Graph` analogy breaks at the callback, where users write `Output(chart, "data")`, not `"figure"`. No alias for `DyGraph`. The store takes the user's id, so no output helpers are needed; the hidden `dcc.Graph` sink became `Output(store, "data", allow_duplicate=True)`.

## [2026-04-20] decision | Single write channel; opts store removed for 1.0
Every change goes through `Output(chart, "data")`, as in R. The second store for cosmetic overrides is removed: R has no equivalent, and choosing between two stores added more load than it saved. Revisit if users hit performance walls with large data and slider-driven style changes. Sketch: `devdocs/architecture.md` "Deferred: opts store".

## [2026-04-20] decision | `Dygraph` has no framework methods
`.to_dash()`, `.to_shiny()` and `dygraph_to_dash()` are dropped, like `plotly.graph_objects.Figure` and R's htmlwidget. Dash uses `DygraphChart(figure=dg, id=...)`; Shiny uses `dygraph_ui(id)` and `render_dygraph(session, id, dg)`. `.to_html()` stays: it renders a standalone page, not a framework wrapper.

## [2026-04-20] decision | `chart_id`, not `id`; private `_to_json`; classmethods for bar data
`chart.cid` became `chart.chart_id`; `.id` raises an `AttributeError` that points to it, because proxying `id` trips Dash's duplicate-id walk. Public `to_json()` became private `_to_json()` (only `to_html()` uses it). `make_error_bar_data` and `make_custom_bar_data` became the classmethods `Dygraph.error_bar_data` and `Dygraph.custom_bar_data`; the top-level functions are removed. `stacked_bar()` became the class `StackedBarChart` with the `DygraphChart` shape.

## [2026-04-20] done | Dash adapter and dates
`DygraphChart(None, id=...)` is a valid empty placeholder. Examples and docs use `dash.callback`. `docs/index.md` explains updates from Dash callbacks. Fixed tz-aware date serialisation in annotations, shadings, events and `range_selector(date_window=...)` with `utils.ts_to_utc_iso()`; twelve tests in `tests/dygraphs/test_timezone.py`.

## [2026-04-23] decision | `to_js()` for callbacks; no top-level lazy re-exports
`Dygraph.to_js()` is the JSON-safe sibling of `to_dict()`: it turns `JS(code)` into `__JS__:code:__JS__` markers that Dash accepts and the renderer resolves, so a callback returns `Dygraph(df).to_js()`. The `*args, **kwargs` lazy re-exports in `dygraphs/__init__.py` are removed because they hid signatures from the IDE; users import from `dygraphs.dash` directly.

## [2026-04-23] done | Shared renderer `render_core.js` (Shiny parity phase 0)
Rendering logic that Dash and Shiny had each implemented (about 250 lines, already drifting) moved to `assets/render_core.js` with `window.dygraphs.render(container, config, options)`. Dash adds its modebar through a scaffold builder. Fixed three renderer bugs found in an outside merge request: dateWindow ISO → ms, the `Dygraph.Interaction.defaultModel` shim, and `evalExtraJs` before `processJsMarkers` (gotchas in `devdocs/memory.md`). Fixed four integration test groups: the `fillplotter.js` allowlist, the R plotter path in `TestPlotterFamily`, `scale` skipped on both sides in `TestStrictJsonDiff`, and a `ReferenceError` with `group=` in the stacked-bar JS. Full `Dygraph` class docstring for the declarative parameters; mental-model diagram and eight recipes in `docs/index.md`.

## [2026-11-16] decision | Migrated to the toolkit conventions
Done with `/project-setup migrate` (toolkit spec §7, §8, §12). Labels: `hub: toolkit`, `kind: library`, `stage: alpha`, `naming reference: R dygraphs (builder API), plotly/Dash (adapters)`. New: ROADMAP.md, `devdocs/log.md`, `devdocs/memory.md`, `devdocs/architecture.md`, `.claude/settings.json` with `autoMemoryEnabled: false`, `.python-version`, `MANIFEST.in`. The repo is public; `devdocs/` and ROADMAP.md are committed (owner decision 2026-11-15).
CLAUDE.md rewritten from 791 lines. Moved: project goal, design, R mapping table, constructor and behaviour parity, Dash and Shiny adapter internals, Dash rationale and the opts-store sketch → `devdocs/architecture.md`. "Open TODOs" done history → the condensed entries above (dates by the commits that added them). Known divergences and gotchas → `devdocs/memory.md`. Shiny parity phases 1–5 → ROADMAP items; "Decisions deferred" → ROADMAP Ideas. Pointers to CLAUDE.md in `docs/index.md`, `examples/empty_placeholder_demo.py`, `src/dygraphs/dash/component.py` and `tests/integration/test_js_asset_parity.py` now point to `devdocs/`.
Fixed: CLAUDE.md said the reference clones `dygraphs-r/` and `dygraphs-js/` are checked in; they are gitignored since 2026-04-30. CLAUDE.md now says how to clone them.
Dropped: package file tree, test counts, the ✅ status column and "37/37" line (dated status); "Dependencies" (in `pyproject.toml` and README); lazy imports and "Code style" (imports, type hints, docstrings, naming, line length, toolchain, testing: covered by ruff, pytemplate and `rules/python.md`; its docstring example stated defaults, against the rule); "no `__init__.py` in test dirs" (none exist and nothing depends on it); the `brand-toolkit` workspace line, the dash-wrap vendoring history and the STYLEGUIDE reference (stale); the TODO lifecycle policy (replaced by ROADMAP.md and this log); the `PyDyGraphs/` note (the `.gitignore` comment now explains it).
`.gitignore`: `!.claude/settings.json` after `.claude/*`. Python: `requires-python >=3.10` stays; `.python-version` 3.13 for development. `MANIFEST.in` keeps the dev files out of the sdist. Kept: CONTRIBUTING.md and CHANGELOG.md (pytemplate). No auto-memory folder existed.
Not part of this migration: tooling to spec §9 (one toolkit item for all repos).

## [2026-11-16] done | Tooling baseline
Toolkit item "Tooling baseline".
- prek config from pytemplate (builtin hooks, ruff-pre-commit v0.17.5 with `ruff-check --fix` and `ruff-format`, ty).
- `uv.lock` committed (no longer ignored).
- `dygraphs[all]` in the `test` group (closes "Test dependencies in the dev group").
- ruff: `ANN401` ignored (owner), `D417`; 21 → 0 errors (raw docstrings keep the same `__doc__`).
- Tests run in copies outside the repo, before (main) and after (branch): 32 failed, 519 passed, 114 skipped, 18 errors → 585 passed, 98 skipped.

## [2026-11-23] decision | Keep dygraph_ui
The owner chose to keep the name `dygraph_ui` for the Shiny output; no rename to `output_dygraph`, so existing apps do not break.

## [2026-12-17] done | fixedtz ticker works with dygraph.js 2.x
`to_html()` with a tz-aware index threw `Dygraph.pickDateTickGranularity is not a function` on the CDN build (2.2.1) and drew nothing; the bundled 1.1.1 build worked. 2.x also drops `Dygraph.TICK_PLACEMENT` and the `Dygraph.DAILY`-style constants, and renumbers the granularities. The ticker now carries its own tick table, reads constants from `Dygraph.Granularity || Dygraph`, and steps in the index time zone with moment-timezone. Tests: `TestFixedTimezone` in `tests/integration/test_cdn_parity.py` (CDN and inline, hourly/daily/monthly, UTC and Asia/Kolkata), `TestFixedTzTickerApi` in `tests/dash/test_render_js_correctness.py`. The Dash and Shiny renderer (`render_core.js`) ignores `fixedtz`: tz-aware charts there draw with browser-local labels.

## [2026-12-17] done | Code-checked review findings fixed
A four-model package review (archived session "dygraphs: fixedtz ticker fails on dygraph.js 2.2.1") listed eight findings that it checked in the code. All eight are fixed, each with a test seen failing on the old code:
- `to_html()` escapes user text: `html.escape` on the page title and container style, and `<`, `>` and `&` as JSON unicode escapes in the inlined config. The code of `JS` objects stays unescaped (`tests/dygraphs/test_html_escaping.py`).
- A user string shaped like `__JS__:code:__JS__` no longer runs as code. `to_html()` uses a random marker per call; `to_js()` raises `ValueError`, because the Dash and Shiny renderer cannot tell such a string from a marker. The out-of-band marker format (`{"__js__": code}`) changes the `to_js()` output and waits for the owner.
- `to_js()` writes NaN and infinite values as `null`, so Shiny can send charts with gaps (`test_to_js_json.py`).
- `_detect_scale` maps calendar offsets by type; minute and millisecond data without `.freq` were detected as monthly (`test_detect_scale.py`).
- `render_core.js` calls the user's `zoomCallback` before the group-sync one (`TestUserZoomCallbackChained`; checked in Chrome with a Dash app).
- CI runs `tests/dash/` as well as `tests/dygraphs/`.
- README and docs named `to_json`, `to_dash` and `to_shiny`, which do not exist (`test_docs_methods.py`).
- `Dygraph(width=, height=)` sizes the `to_html()` container when `to_html()` gets no size; the adapters keep their own size.
Not fixed: the findings the reviewers checked only in Chrome (plotters in Dash and Shiny, options that `render_core.js` drops, the error-bar recipe) and the smaller items. Most share one root cause, the two renderers; the owner has not decided yet whether they go to ROADMAP.md.

## [2026-12-18] done | Dygraph.from_matplotlib through chartbridge
`src/dygraphs/chartbridge.py` holds `DygraphClient`, a `chartbridge.client.ChartClient` subclass; `Dygraph.from_matplotlib(fig, strict=False)` reads the figure with chartbridge and writes it to the client. Mapping in `devdocs/architecture.md` "matplotlib". `tests/dygraphs/test_chartbridge.py`: 12 tests with hand-written expected configs (date line, twin axis with different x, band, area on and below zero, error bars, spans and lines on dates, points, steps and bars, problems). Checked in a browser: bands, twin axis, shading, events, bars, steps and points render.

## [2026-12-18] decision | chartbridge client lives in dygraphs, as an optional extra
The owner decided that chartbridge keeps the `Target` protocol and each library keeps its own client. The extra is `matplotlib` (`chartbridge`, `pandas`), named after what users convert from. The entry point is the classmethod `Dygraph.from_matplotlib`, as `Dygraph.from_csv`; R has no equivalent. Problems become one `UserWarning`, as the conversion is lossy by design; `strict=True` raises. chartbridge is not on PyPI yet, so `pyproject.toml` has a uv path source `../chartbridge`; ROADMAP.md "chartbridge on PyPI" tracks the removal.

## [2026-12-18] done | DygraphClient on chartbridge's chartir 0.2 protocol
chartbridge 3f1579b changed the protocol: typed marks and groups instead of data plus style keywords, `#rrggbbaa` colours without `alpha`, neutral dash, shape and interpolate names, axes by ID. `DygraphClient` follows it; a method that raises `Unsupported` now checks everything before it keeps anything. `write` no longer fills `client.problems`; `DygraphClient.from_chart` does. 15 client tests pass (two new: a failing mark changes nothing; dash tuples and shape names), 584 in `tests/dygraphs` and `tests/dash`; prek and `mkdocs build --strict` pass; the two probe charts render as before in a browser.

## [2026-12-18] done | DygraphClient leaves autoscaled limits to dygraphs
chartbridge 938bc7c passes `auto` to `set_xlim` and `set_ylim`. With `auto=True` the client sets no `dateWindow` or `valueRange`, so dygraphs fits the range to the data instead of copying matplotlib's padded range. `Dygraph.from_matplotlib` reports `Figure.unread` as problems. 17 client tests pass (the autoscale test fails when `auto` is ignored), 586 in `tests/dygraphs` and `tests/dash`; prek passes.

## [2026-12-18] done | DygraphClient on chartbridge 2f28d52: dodge, errorevery, patterns
chartbridge now gives the parts of a `dodge` group the shared x. Without a `dodge` method the client drew the parts as plain bar series on the same x, which overlap; `DygraphClient.dodge` now draws them with `multi_column_group`. Error bars with `errorevery` were matched to the line by position and misaligned; they now go by x. Fill patterns and per-bar colours are problems; hollow markers are drawn filled. Charts with bars keep matplotlib's x range even when it was autoscaled, because dygraphs' own fit cuts the first and last bar in half (seen in the browser). 21 client tests pass (dodge and errorevery tests fail on the old client), 590 in `tests/dygraphs` and `tests/dash`; prek passes.

## [2026-12-18] done | Client checked on chartbridge 0c9ffcd
chartbridge now reports a dodge group that a target draws as overlapping parts. A test pins that dodged bars with error bars raise with `strict=True`. 22 client tests pass, 591 in `tests/dygraphs` and `tests/dash`; prek passes. The client needs no code change for 0c9ffcd.

## [2026-12-18] done | Client on chartbridge's chartir 0.3 legends
chartbridge 7b7ddd3 replaces `Chart.legend` and `legend_order` with `Chart.legends` and calls `Target.legend` once per `ir.Legend`. `DygraphClient.legend` orders the series by the entry labels, appending the labels of later legends (the twin axis's); a legend with a colour-bar `scale` is a problem. `Dygraph.from_matplotlib` gives a figure legend (`fig.legend`) to the figure's one chart. 23 client tests pass (the figure-legend test fails without that step), 592 in `tests/dygraphs` and `tests/dash`; prek passes. `uv.lock` picks up chartbridge's new dev dependency.

## [2026-12-18] done | Stacks and log scales in DygraphClient
Owner decision, relayed by the coordinating session: "dygraphs should really cover as much as somehow possible". `DygraphClient.stack` draws a stack of areas with `stackedGraph` when it is the chart's only series, else with `stacked_ribbon_group`; a stack of bars with `stacked_bar_group`. dygraphs stacks the first column on top, so the parts take their columns from the top part down (seen reversed in the browser before the fix). `stacked_line_group` draws only lines and gave invisible areas; not used. A stack and custom-bar bands cannot share a chart: the second one is a problem. `set_xscale`/`set_yscale` "log" set `logscale`; other scales are problems. Charts with bars or areas on zero keep matplotlib's autoscaled y range, because dygraphs' own fit leaves out zero. Tests: 5 new, 4 fail on the old client (the symlog refusal was already there); 597 pass in `tests/dygraphs` and `tests/dash`; prek passes; three stack layouts checked in the browser.

## [2026-12-18] done | Texts on data points as dygraphs annotations
`DygraphClient.text` turns a text that sits on a data point of a series (the arrow tip if it has an arrow, else its anchor) into `Dygraph.annotation` on that series, with the text as label and tooltip and a box about 7 px wide a letter. Other texts are problems. Found: chartbridge drops the arrow of `annotate(..., arrowprops={})` with no note; reported to the coordinating session. 2 new tests, both fail on the old client; 599 pass; checked in the browser.

## [2026-12-18] done | Named ticks as dygraphs ticker functions
`set_xticks`/`set_yticks` become an axis `ticker` function that returns the named ticks in view. The names are HTML-escaped (dygraphs puts tick labels into the page as HTML; `<mid>` vanished in the browser before), then `<`, `>` and `&` are written as JS escapes, because JS code goes into the page unescaped. Date axes refuse named ticks. dygraphs leaves out a tick label that would overflow the right edge. 1 new test, fails on the old client; 600 pass; checked in the browser.

## [2026-12-18] done | Tick formats from Python format strings
`set_xformat`/`set_yformat` become `axisLabelFormatter` and `valueFormatter` functions on the axis. A small JS port of Python's format spec handles the types f, e, g, % and the empty type (approximated as g), grouping with `,` or `_`, the `+` sign, prefix and suffix, `factor` (labels show value * factor) and `auto` (decimals follow the view: `max(0, ceil(-log10(span/5)))`). Ties round to even, as in Python. Date axes refuse formats. A node test compares the JS output with Python's `format` on 8 templates and 9 values each; it skips without node. 11 new tests, all fail on the old client (set_yformat raised); 611 pass; checked in the browser (`%` and `km` ticks).

## [2026-12-18] done | Category x axes; horizontal areas and limit error bars refused
Categories on x take the positions 0, 1, 2, ... in the order they first appear, with a ticker that names them and an x value formatter that names the hovered one; a mark that raises adds no category. Two silent wrong outputs found in the coverage audit now are problems: a horizontal area (`fill_betweenx`, `Area.orient`) was drawn as a vertical one, and error bars that mark limits (`lolims`, `uplims`) were drawn as plain bars. 3 new tests, all fail on the old client; one old test used string x to force an error and now uses mixed dates and numbers. Checked in the browser.

## [2026-12-18] done | See-through points and stepped areas
Points with an alpha below 1 take an `rgba(...)` colour, as lines already did. Areas and bands with `step-after` (`fill_between(step="post")`) set `stepPlot`; dygraphs fills steps and steps custom-bar bands. Stacked stepped areas stay a problem (not checked). 1 new test, fails on the old client; checked in the browser.

## [2026-12-18] done | Stems with dygraphs' stem plotter
`DygraphClient.stem` takes chartir's `stem` group (a `Point` for the heads, a `Rule` per stem, the base `Rule`) to `Dygraph.stem_series`. Stems must start at zero, as the vendored stem plotter draws from zero; other stems are problems. The base line is a limit at zero across the whole plot, where matplotlib draws it over the data range only. Charts with stems keep matplotlib's x and y ranges, so heads at the ends are not cut. 2 new tests, both fail on the old client; checked in the browser.

## [2026-12-18] finding | Coverage audit of DygraphClient
`devdocs/matplotlib-coverage.md` lists each Target method and chartir field that dygraphs could show but the client refuses or ignores, with effort. Cheap ones are built (category x axes, see-through points, stepped areas, stems); two silent wrong outputs are now problems. Most of the rest needs small JS callbacks (partial rules and rectangles, free text, per-point sizes and colours, hollow markers, date formats). Protocol gap: `Target` does not pass `Axis.categories`.

## [2026-12-18] finding | Reading a Dygraph into chartir
`devdocs/dygraphs-to-chartir.md` lists the dygraphs options chartir cannot express, in three groups: static look chartir lacks (grid and axis style, SI suffixes, candlesticks, stroke borders, hidden series), interactive features (zoom, range selector, roller, highlight, sync, callbacks), and dygraphs-only features (custom plotters, plugins, data handlers, CSS and JS). A reader would keep the series and the static state now; a `meta["dygraphs"]` extension field would allow a lossless round trip, but needs a chartbridge decision.

## [2026-12-18] decision | Reader of a Dygraph into chartir is an idea, not planned
The owner likes the idea: a dashboard chart exports to a static PDF through matplotlib or to other chartbridge clients. Not built now; ROADMAP Ideas. `devdocs/dygraphs-to-chartir.md` is now its design note: for each dygraphs option, the chartir field it maps to, or "unread" with its group (a static look chartir lacks, b interactive, c dygraphs-only). Unread options go to `Chart.unread`, so `write` reports them as problems.

## [2026-12-18] done | Grid, hidden tick labels, tick steps and date formats (chartir 0.3, chartbridge d5aae10)
- `set_xgrid`/`set_ygrid` set `drawGrid` per axis. chartir draws no grid unless asked, so `drawGrid` is now false on x and y by default, as PlotlyChart does. This changes the look of every converted chart.
- Hidden tick labels: an `axisLabelFormatter` that gives empty text. Chosen over `drawAxis: false`, which also hides the axis line.
- Tick step: a ticker at the multiples of the step, labelled by the axis's label formatter. It falls back to dygraphs' own ticks above 1000 ticks. Date and log axes refuse a step.
- Date formats: a strftime port in JS for the tick labels only; the hover keeps dygraphs' full date. Unknown directives (e.g. `%Z`) are problems.
- `set_xunit` gives the category order of the axis.
- 12 new tests (6 of them strftime templates, compared with Python's `strftime` in node); all fail on the old client. Checked in the browser.

## [2026-12-18] decision | chartbridge is renamed to mplbridge
Owner decision. The package and import are `mplbridge`; the format keeps the name chartir. Here: `dygraphs/chartbridge.py` → `dygraphs/mplbridge.py` (class `DygraphClient` unchanged), the `matplotlib` extra depends on `mplbridge`, the uv path source is `../mplbridge`, and the tests sit in `tests/dygraphs/test_mplbridge.py`. Older entries keep the old name; their commit hashes are mplbridge commits now.

## [2026-12-19] done | The matplotlib extra pins mplbridge>=0.1.0a1
mplbridge's first release is 0.1.0a1, which sorts before 0.1, so `mplbridge>=0.1` rejected it even with `--pre`. A smoke test reads the pin from `pyproject.toml` and checks it admits 0.1.0a1; it failed on the old pin.

## [2026-12-29] decision | mplbridge's first release is 0.0.1; the extra pins mplbridge>=0.0.1
Owner's decision; it replaces 0.1.0a1. mplbridge now requires matplotlib 3.10, as its reader never imported on older versions. The smoke test checks the pin against 0.0.1; it failed on the old pin.

## [2026-12-29] done | mplbridge comes from PyPI
mplbridge 0.0.1 is on PyPI, so the uv path source `../mplbridge` is gone and `uv.lock` holds the PyPI release. To work on both at once: `uv pip install -e ../mplbridge` after `uv sync`.

## [2026-12-29] done | 0.2.0 released, with mplbridge from PyPI
dygraphs 0.2.0 is on PyPI; `dygraphs[matplotlib]` installs mplbridge 0.0.1. CI is green on Python 3.10 to 3.14, which closes the ROADMAP item "mplbridge on PyPI".

## [2026-12-29] decision | Development happens on main
Owner's decision: work goes directly to `main`; `dev` is no longer used.
