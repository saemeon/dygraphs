# Memory

Gotchas, quirks and "deliberate, not a bug". Curated: rewrite entries as things change. Under about 100 lines.

## Deliberate, not a bug: storage differs from R
- Plotters: R stores the plotter name in `x$plotter` (top level, e.g. `"BarChart"`). Python stores `JS("Dygraph.Plotters.X")` in the attrs, resolved at render time. Same runtime function, different JSON. `TestPlotterFamily` and `TestSeriesPlotterFamily` in `test_r_parity.py` therefore check only that a plotter is set.
- Data handler: R's `dyDataHandler(name, path)` stores the name in `dg$x$dataHandler`; Python's `.data_handler(js)` stores the JS source as `JS()` in `attrs.dataHandler`. `TestDyDataHandler` is structural for the same reason.
- `dySeriesData`: R keeps the extra column in the R-only attribute `attr(dg$x, "data")` and leaves `attrs$labels` alone. Python adds the name to `attrs.labels` and the values to `data`. `TestDySeriesData` checks only that the new column is reachable. Byte parity would need a separate aux-data store.
- `fillplotter.js` names its function `fillplotter`; R's copy says `filledlineplotter`. The rename fixes a collision (below). `test_js_asset_parity.py` lists it in `_INTENTIONAL_DIVERGENCES`.

## Renderer JS
- Plotter JS files define globals. Two files with the same function name overwrite each other when both are injected; the last one wins silently. This hit `.shadow()` and `.filled_line()`. Give every plotter function a unique name (match the file name). R avoids this because it inlines the plotter source into each series.
- `evalExtraJs` must run before `processJsMarkers`. `.bar_chart()` and the other plotters emit `plotter: JS("Dygraph.Plotters.BarChart")` and an `extraJs` IIFE that defines that namespace. In the wrong order the marker resolves to `undefined` and the chart silently falls back to the line plotter. Pinned by `TestExtraJsEvalOrder`.
- `processJsMarkers` runs once per render, on the parsed `opts` (`TestJsMarkerSinglePass`). Keep one eval site.
- `opts.dateWindow` arrives as ISO strings from Python; dygraphs needs `[ms, ms]`. Strings give a silent NaN and the initial window is ignored. `render_core.js` converts with `new Date(v).getTime()`.
- Some dygraphs builds expose only `Dygraph.defaultInteractionModel`. `range_selector(keep_mouse_zoom=True)` references `Dygraph.Interaction.defaultModel`, so `render_core.js` fills that name when it is missing.
- The `__JS__:code:__JS__` markers: watch the slice offsets; an off-by-one once broke both adapters.
- React does not run `<script>` tags rendered through its virtual DOM. Putting the renderer in `html.Script(...)` in the layout never initialises it. The renderer is inlined in the per-chart callback body, IIFE-guarded.
- Variables in generated JS must be declared before group registration uses them: `StackedBarChart` once referenced `container` too early, threw `ReferenceError` whenever `group=` was set, and the callback died silently.

## Dates
- Never format tz-aware timestamps with `strftime("...Z")`: for non-UTC zones it writes local wall-clock time with a false `Z`, off by the UTC offset. Use `dygraphs.utils.ts_to_utc_iso()`, which converts to UTC first. Tests: `tests/dygraphs/test_timezone.py`.

- `to_html(cdn=True)` loads dygraph.js 2.2.1; `cdn=False` and plotters inline the bundled 1.1.1. 2.x has no `Dygraph.pickDateTickGranularity`, `Dygraph.TICK_PLACEMENT` or `Dygraph.DAILY`; the constants live in `Dygraph.Granularity` with other numbers. JS that touches dygraphs internals must work on both (`TestFixedTimezone`, `TestFixedTzTickerApi`).

## Tests
- Prefer static assertions on the generated JS over Selenium. DPR math, IIFE wrapping, slice off-by-ones and drift between shared sources are cheap to catch as string checks (under a millisecond) and expensive in a browser (about 55 s per test plus Chrome). `tests/dash/test_render_js_correctness.py` holds one assertion per bug class; `tests/integration/` keeps only end-to-end sanity checks.
- In `test_r_parity.py`, R puts the plotter name at `dg$x$plotter`, not `dg$x$attrs$plotter`. Keys skipped in strict diffs (such as `scale`) must be removed from both sides.

## API
- `Dygraph.group()` (`dyGroup`, series groups) and the constructor's `group=` (`dygraph(group=)`, chart sync) are both R names and cannot change. `.sync_group(name)` is a Python-only alias for the constructor argument; the docstrings warn about the difference.
- `.css()` treats a string with `{` as raw CSS and any other string as a path (as R does); `Path` objects are always read from disk.
- `.series(["lwr", "fit", "upr"])` is R's error-band form (`columns=`); a plain string is still a series name.
