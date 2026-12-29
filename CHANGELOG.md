# Changelog

All notable changes to **dygraphs** are documented here.

The format is loosely based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
(pre-1.0: minor and patch bumps may both contain new features).

## [0.2.0] - 2026-12-29

### Added

- `Dygraph.from_matplotlib(fig)` turns a matplotlib figure into a Dygraph,
  through mplbridge. Lines, steps, points, bars, areas and bands, error
  bars, stacks, stems, `axvline`, `axhline`, `axvspan`, `axhspan`, texts on
  data points, a twin y axis, categories, log scales, grid lines, tick
  positions, names and formats, titles, labels and limits carry over; what dygraphs cannot show is left out with
  a warning, or raises with `strict=True`. Limits that followed the data
  are left to dygraphs' own autoscaling. Needs the new `matplotlib` extra.
- `dygraphs.mplbridge.DygraphClient`, the mplbridge client behind it.

## [0.1.0] - 2026-12-17

### Security

- `to_html()` escapes user text. Before, a chart title, series label,
  annotation or event text containing `</script>` could run as a script
  in the page. The page title and the container style now go through
  `html.escape`, and `<`, `>` and `&` in the inlined config are written
  as JSON unicode escapes. The code of `JS(...)` objects is unchanged.
- A user string shaped like a JS marker (`"__JS__:code:__JS__"`) no
  longer runs as code. `to_html()` shows it as text; `to_js()` raises
  `ValueError`, because the Dash and Shiny renderer cannot tell it from
  a real marker. Wrap code in `JS(...)` instead.

### Fixed

- `to_html()` with a time-zone-aware index drew nothing with the
  default CDN build (dygraph.js 2.2.1): the x-axis ticker called
  `Dygraph.pickDateTickGranularity`, which 2.x does not expose. The
  ticker now keeps its own tick table and works with 1.x and 2.x;
  labels are in the index time zone.
- Shiny: charts with missing values did not render. `to_js()` now
  writes NaN and infinite values as `null`.
- Minute and millisecond data without `.freq` were detected as
  monthly, so the legend showed month names.
- Dash and Shiny: a `zoom` callback set with `.callbacks(zoom=...)`
  never ran. The renderer now calls it before the group zoom sync.
- `Dygraph(width=, height=)` had no effect. `to_html()` now uses these
  values when it gets no size of its own.
- README and docs named `to_json()`, `to_dash()` and `to_shiny()`,
  which do not exist; they now name `to_js()`.

### Changed

- `to_html(height=, width=)` default to `None`: the constructor size,
  else `"400px"` and `"100%"` as before. `width` also accepts an int
  (pixels).

### Development

- Tooling on the toolkit baseline: prek, full ruff rules, test
  dependencies in dependency groups, `uv.lock`.
- CI also runs the static renderer tests in `tests/dash/`.

## 0.0.x (up to 0.0.14, 2026-05-07)

The changelog was not versioned for these releases. The entries below
shipped in 0.0.14 or earlier.

### Added

- **New `DyModebarButton` class** in `dygraphs.dash` — injects a
  custom button into the chart's modebar overlay and exposes the
  bridge protocol expected by `dash_capture.capture_element(trigger=...)`.
  This gives the dygraphs modebar the same one-line UX that
  `dash_capture.ModebarButton` gives the plotly modebar: pass the
  button as `trigger=`, drop the returned wizard component into your
  layout, and the bridge is folded in automatically — no hidden
  `html.Button` in user code.
- **New `DYGRAPH_HIDE_SELECTORS` constant** — the CSS selectors hidden
  during capture (range-selector chrome). Single source of truth for
  both `dygraph_strategy` and the modebar's camera-icon download.

### Changed

- **`dygraph_strategy()` is now a thin wrapper** around
  `dash_capture.multi_canvas_strategy(...)`. The canvas-walking JS
  (`MULTI_CANVAS_CAPTURE_JS`), the html2canvas overlay, and the
  live-resize preprocess (`build_reflow_preprocess`) all live in
  dash-capture so other chart libraries can reuse them. `dygraphs`
  keeps the dygraphs-specific knowledge (which selectors to hide).
  Public behaviour and parameters are unchanged.
- `dygraphs.dash.capture.MULTI_CANVAS_CAPTURE_JS` is now a re-export
  of `dash_capture.MULTI_CANVAS_CAPTURE_JS`. Existing imports keep
  working (`from dygraphs.dash.capture import MULTI_CANVAS_CAPTURE_JS`).

### Breaking

- **JS contract change** for direct invokers of
  `MULTI_CANVAS_CAPTURE_JS`. The third positional argument went from
  `hideRangeSelector: boolean` to `hideSelectors: string[]`. Anyone
  calling the IIFE directly (outside `dygraph_strategy()`) needs to
  pass an array of CSS selectors instead of a boolean. The shipped
  modebar download path (in `dash_render.js`) was already updated to
  pass the new array. Most users will be unaffected — they go through
  `dygraph_strategy()` which builds the call site for them.

### Dependencies

- The `[dash]` extra now requires `dash-capture>=0.0.11` to
  pick up the `multi_canvas_strategy` / `MULTI_CANVAS_CAPTURE_JS` /
  `build_reflow_preprocess` APIs.

### Tests

- Added `TestDyModebarButton` (5 tests) covering: construction +
  attribute shape, the default download-glyph icon, custom icon
  passthrough, the bridge-protocol attributes (`bridge`, `open_input`),
  and an end-to-end check that `capture_element(trigger=DyModebarButton(...))`
  folds the bridge into the returned wizard component tree.
