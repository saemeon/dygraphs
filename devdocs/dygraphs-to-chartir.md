# Reader: a Dygraph into chartir

Design note for a reader that is not built yet (ROADMAP Ideas; owner likes the idea, 2026-12-18). Purpose: a dashboard chart exports to a static PDF through matplotlib, or to other chartbridge clients. It is the reverse of `DygraphClient`. Checked against `Dygraph` and chartir 0.3 (chartbridge 1222230) on 2026-12-18.

## Shape
- Entry point: `dygraphs.chartbridge.read_dygraph(dg) -> ir.Figure`, in the `matplotlib` extra next to `DygraphClient`. chartbridge keeps no dygraphs code.
- Input: `dg.to_dict()`, so a chart built in Python and one restored from a config read the same. The data is in the config: the x column, then one column per series; a cell is a number, None, or `[low, mid, high]` with custom bars.
- Output: one `ir.Figure` with one `ir.Chart`. A `sync_group` of several `Dygraph` objects could become one figure of several charts later.
- Every option that has no chartir field goes to `Chart.unread`, one note per option, in the form `"dygraphs <option>: <why>"`, for example `"dygraphs range_selector: interactive"`. chartbridge's `write` turns these into problems, so the user sees what the export leaves out. Options at their default values are not reported.
- The reader writes what the chart shows on load: the current window as limits, hidden series left out. Notes say what was lost.
- Groups of unread options: (a) static look that matplotlib has but chartir lacks; (b) interactive, with no static equivalent; (c) only for dygraphs. Groups (a) are candidates for new chartir fields, which would help the matplotlib reader too.

## Data and constructor
| dygraphs | chartir | Note |
|---|---|---|
| x column | each mark's `x`; `Axis("x").unit` "number" or "date" | `format: "date"` gives `datetime.datetime` |
| series columns | one mark per series, `label` = column name | kind from the series' plotter, see below |
| None in a column | missing value in `y` | see `connectSeparatedPoints` |
| `[low, mid, high]` cells (`customBars`) | `Group("with_errors", (Line, ErrorBar))` with `ylow`, `yhigh` | an `Area` band if the series has `strokeWidth` 0 |
| `title` | `Chart.title` | |
| `xlab`, `ylab` | `Axis.label` of "x", "y" | |
| `periodicity` | `Axis("x").time_unit` | "yearly" → "year", as `PERIODICITIES` in reverse |
| `group` (sync group) | unread (b) | |
| `width`, `height` | `Figure.size` in inches, pixels / 96 | none set: chartir's default size |

## Global options (`Dygraph.options`)
| dygraphs | chartir | Note |
|---|---|---|
| `colors` | each mark's `color` | `#rrggbb` or `rgba()` → `#rrggbbaa` |
| `color_value`, `color_saturation` | each mark's `color` | the reader computes dygraphs' default palette from them |
| `stacked_graph` | `Group("stack", ...)` of the series | dygraphs stacks the first column on top; the reader reverses |
| `stacked_graph_nan_fill` | unread (c) | |
| `fill_graph` | `Area` with `bottom` 0 | |
| `fill_alpha` | alpha of each `Area.color` | |
| `step_plot` | `interpolate="step-after"` | |
| `stem_plot`, `stem_series` | `Group("stem", (Point, Rule, ...))` | |
| `draw_points`, `point_size`, `point_shape` | `Line.shape`, `size` (area in pt², from the radius in px) | dygraphs shape names → chartir shape names |
| `stroke_width` | `Line.linewidth` (px × 0.75); 0 → `dash=None` | |
| `stroke_pattern` | `Line.dash` | "dashed" etc. or on/off lengths |
| `stroke_border_width`, `stroke_border_color` | unread (a) | |
| `draw_gap_edge_points` | unread (a) | |
| `connect_separated_points` | the series' missing values left out of `x` and `y` | the line is then drawn joined |
| `plotter` | see Plotters | |
| `logscale` | `Axis("y").scale` "log" | |
| `include_zero` | `Axis.limits` from the range dygraphs would show | the rule itself unread (a) |
| `draw_x_axis`, `draw_y_axis`, `draw_axes_at_zero` | unread (a) | |
| `axis_tick_size`, `axis_line_color`, `axis_line_width`, `axis_label_color`, `axis_label_font_size`, `axis_label_width` | unread (a) | |
| `draw_grid`, `grid_line_color`, `grid_line_width`, `grid_line_pattern` | unread (a) | |
| `title_height`, `x_label_height`, `y_label_width`, `right_gap`, `pixel_ratio`, `resizable` | unread (c) | pixel layout |
| `digits_after_decimal`, `sig_figs` | `Axis.format` "{x:.Nf}", "{x:.Ng}" | |
| `max_number_width` | unread (a) | the switch to scientific notation |
| `labels_kmb`, `labels_kmg2` | unread (a) | SI suffixes; a Python format string cannot give them |
| `labels_utc`, `use_data_timezone` | unread (a) | chartir dates carry no display time zone |
| `error_bars`, `sigma` | `ErrorBar` with ends at value ± sigma × sd | the model unread (a) |
| `fractions`, `wilson_interval` | the ratio as `y`, the interval as error bars | the model unread (a) |
| `custom_bars` | see Data | |
| `visibility` | hidden series left out | unread (b) |
| `legend_formatter` | unread (c) | |
| `pan_edge_fraction`, `animated_zooms`, `disable_zoom`, `retain_date_window`, `mobile_disable_y_touch`, `animate_background_fade` | unread (b) | |
| `display_annotations` | annotations read only if true | |
| `delimiter`, `x_value_parser`, `data_handler` | unread (c) | the reader reads the data in the config, not the handler's output |
| `range_selector_*` options | unread (b) | |
| `legend_follow_offset_x`, `legend_follow_offset_y` | unread (b) | |

## Axes (`Dygraph.axis`)
| dygraphs | chartir | Note |
|---|---|---|
| `label` (y2) | `Axis("y2").label` | |
| `value_range` | `Axis.limits`, `autoscale=False` | |
| `dateWindow` (x) | `Axis("x").limits`, `autoscale=False` | the window shown now |
| `logscale` | `Axis.scale` "log" | |
| `ticker` written by `DygraphClient` | `Axis.ticks`, `tick_labels`; on x with names at 0, 1, ...: `Axis.unit` "category" and `categories` | recognised by its code |
| other `ticker` | unread (c) | opaque JS |
| `axis_label_formatter`, `value_formatter` written by `DygraphClient` | `Axis.format`, `format_factor`, `format_auto` | the template is in the code |
| other formatters | unread (c) | opaque JS |
| `range_pad` | unread (a) | |
| `pixels_per_label`, `label_width`, `label_height`, `axis_height` | unread (c) | |
| `independent_ticks` | unread (c) | |
| style options (line, label, grid) | unread (a) | as the global options |

## Series (`Dygraph.series`, `Dygraph.group`)
| dygraphs | chartir | Note |
|---|---|---|
| `label` | mark `label` | |
| `color` | mark `color` | |
| `axis` "y2" | mark `yaxis="y2"`, `Axis("y2")` | |
| `step_plot`, `stem_plot`, `fill_graph`, `draw_points`, `point_size`, `point_shape`, `stroke_width`, `stroke_pattern` | as the global options, per mark | |
| `stroke_border_width`, `stroke_border_color` | unread (a) | |
| `plotter` | see Plotters | |
| `highlight_circle_size` | unread (b) | |
| `show_in_range_selector` | unread (b) | |
| `series_data` | a series like the others | |

## Plotters and groups
| dygraphs | chartir | Note |
|---|---|---|
| `bar_series`, `bar_chart` | `Bar` with `bottom` 0 | `Bar.width` from dygraphs' bar spacing (0.8 of the x step) |
| `multi_column`, `multi_column_group` | `Group("dodge", (Bar, ...))` | |
| `stacked_bar_chart`, `stacked_bar_group` | `Group("stack", (Bar, ...))` | |
| `stacked_line_group` | `Group("stack", (Line, ...))` | |
| `stacked_ribbon_group` | `Group("stack", (Area, ...))` | |
| `stem_series` | `Group("stem", ...)` | |
| `shadow` | `Area` from zero, no line | |
| `filled_line` | `Area` from zero with an edge line | |
| `error_fill` | `Area` band | |
| `candlestick`, `candlestick_group` | a `Bar` (open to close) and a `Rule` (low to high) per x, in a `Group("group", ...)` | the OHLC meaning unread (a); chartir has no candle mark |
| `custom_plotter` | the series as a `Line` | the drawing unread (c) |

## Overlays
| dygraphs | chartir | Note |
|---|---|---|
| `shading` (x) | `Rect` with `xref="data"`, `yref="axes"`, y from 0 to 1 | |
| `shading` (y) | `Rect` with `yref="data"`, `xref="axes"` | |
| `event` | `Rule` with `x == x2`, `yref="axes"`, `label` | `label_loc` unread (a) |
| `limit` | `Rule` with `y == y2`, `xref="axes"`, `label` | `label_loc` unread (a) |
| `annotation` | `Text` at the series point, `text` = `shortText` | |
| annotation `tooltip`, `icon`, handlers | unread (b) | |
| annotation `width`, `height`, `css_class`, `tick_height`, `tick_color`, `tick_width`, `attach_at_bottom` | unread (a) | |
| `ribbon` | one `Rect` per run of equal values, coloured from `palette` | |

## Legend (`Dygraph.legend`)
| dygraphs | chartir | Note |
|---|---|---|
| `show` "always" | `ir.Legend` with one `LegendEntry` per visible series, in column order | |
| `show` "never" | no legend | |
| `show` "auto", "onmouseover", "follow" | a legend, and a note unread (b) | it shows only on hover |
| `labels_separate_lines` | `Legend.columns` 1 | otherwise one row |
| `width`, `labels_div`, `show_zero_values`, `hide_on_mouse_out` | unread (c) | |

## Interaction and the rest
| dygraphs | chartir | Note |
|---|---|---|
| `range_selector` | unread (b) | its `date_window` is read as x limits |
| `roller` | unread (b) | proposal: write the rolled values when `roll_period` > 1, as the chart shows them on load |
| `highlight` | unread (b) | |
| `crosshair`, `unzoom` | unread (b) | |
| `callbacks` | unread (b) | |
| `sync_group` | unread (b) | |
| `rebase` | unread (c) | proposal: write the rebased values, as the chart shows them |
| `plugin`, `dependency`, `css` | unread (c) | |

## Open questions
- Lossless round trip: chartir has `Figure.meta` (free metadata). The reader could put all unread options under `meta["dygraphs"]`, and `DygraphClient` could read them back, so dygraphs → chartir → dygraphs loses nothing while other clients ignore the field. `meta` is per figure, not per chart or series; that needs a chartbridge decision.
- Roller and rebase: write the values as shown (proposed above) or the raw data with a note?
- New chartir fields for group (a): grid, axis style, SI suffixes and a display time zone are the ones that matplotlib charts use most.
