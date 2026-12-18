# matplotlib coverage of DygraphClient

Audit of 2026-12-18, against chartbridge 1222230 (chartir 0.3). It lists each chartbridge `Target` method and chartir field that dygraphs could show, but `DygraphClient` refuses or ignores. "Refused" means the client raises `Unsupported` and the user sees a problem. "Ignored" means the client draws the mark without that field, with no problem.

Effort: S is less than half a day and needs no new JS. M needs a small JS function (a plotter, callback or formatter) and a browser check. L needs a new plotter or plugin of some size. "No" means dygraphs has no way to show it.

## Built in this audit
- Category x axes: positions 0, 1, 2, ... in order of first appearance, names through a ticker and a value formatter.
- See-through points (`rgba` colour).
- Stepped areas and bands (`step-after`, through `stepPlot`).
- Stems (group `stem`, through `Dygraph.stem_series`).
- Two silent wrong outputs are now problems: horizontal areas (`fill_betweenx`) and error bars that mark limits (`lolims`, `uplims`).

## Refused today
| Target method or field | What is refused | Effort | How |
|---|---|---|---|
| `area`, `stack`: fills of different opacity | `fillAlpha` is per chart for filled lines | S for bands only | dygraphs reads `fillAlpha` per series for custom bars, not for `fillGraph` |
| `stack`: stepped areas | `stackedGraph` with `stepPlot` | S | probably works; not checked in the browser |
| set_xformat on a date axis | `DateFormatter` strings (`%Y-%m`) | M | a small strftime port as `axisLabelFormatter`, as for numbers |
| set_xticks on a date axis | named date ticks | S | the ticker gets ms; convert the tick dates to ms |
| `rule`: partial lines | `vlines`, `hlines`, lines with `ymin`/`ymax`, limits on y2 | M | an `underlayCallback` that draws segments in data coordinates |
| `rect`: partial rectangles, edges, y2 | `axvspan(ymin=...)`, `Rectangle` patches | M | the same `underlayCallback` |
| `text`: texts not on a data point | free text, axes-fraction text, titles of parts | M | an `underlayCallback` that writes canvas text; annotations need a series point |
| `point`: per-point sizes or colours | `scatter(s=..., c=...)`, colour-mapped points | M | a `drawPointCallback` that reads per-point arrays |
| `point`, `line`: repeated x | scatter clouds with equal x | M | rows with repeated x; dygraphs accepts them, but legend and hover need a check |
| `bar`: per-bar colours | `bar(color=[...])` | M | a custom bar plotter with a colour array |
| `bar`: bars off zero | `bar(bottom=...)` alone | M | a custom plotter; or custom bars `[bottom, top, top]` in a bar plotter |
| `bar`, `area`, `rect`: fill patterns | hatches | L | canvas patterns in a plotter |
| `line`: `step-before`, `step-mid` | | M | a custom plotter; or shift x for `step-before` |
| `errorbar`: horizontal error bars | `xerr` | No | dygraphs has one value axis per series |
| `errorbar`: limits | `lolims`, `uplims` | M | a plotter that draws arrows |
| `dodge`: with error bars, on two y axes | | L | the multi-column plotter ignores custom bars |
| `bar`: horizontal | `barh` | No | dygraphs has no horizontal value axis |
| `area`: horizontal | `fill_betweenx` | No | as above |
| `set_xlim`/`set_ylim`: inverted | `invert_yaxis()` | No | dygraphs has no inverted axis |
| `set_xscale`/`set_yscale`: `symlog`, `logit` | | No | dygraphs has linear and log only |
| `xaxis="x2"` | `twiny` | No | dygraphs has one x axis |
| `legend`: colour bar | `colorbar` | No | no colour scale in dygraphs |
| `arc`, `pie` | | No | not a series over x |
| `box` | `boxplot` | L | a custom plotter for five-number boxes; R has none |
| `heatmap` | `imshow`, `pcolormesh` | No | not a series over x |

## Ignored today
| Field | Today | Effort | How |
|---|---|---|---|
| `Line.filled`, `Line.markerfill` | hollow markers drawn filled | M | a `drawPointCallback` that strokes the shape and fills it with `markerfill` |
| `Point.edgecolor`, `linewidth` | marker edge left out | M | the same callback |
| `Line.zorder`, `Area.zorder` and others | column order decides what is on top | S | sort columns by zorder; it conflicts with the legend order |
| `Area.edgecolor` | edge drawn in the fill colour | No | dygraphs draws the line in the series colour |
| `Bar.width`, `Bar.edgecolor`, `Bar.linewidth` | dygraphs' bar plotter sets the width | M | a bar plotter that reads a width fraction |
| `ErrorBar.capsize`, `capthick` | error bars drawn as bands | M | an error-bar plotter with whiskers |
| `Text.color`, `fontsize`, `rotation`, `align` | annotation box in dygraphs' style | S | `cssClass` and a small CSS block for colour and size; no rotation |
| `Text.arrowhead`, `arrowcolor` | arrow left out; the annotation sits on the tip | No | annotations have no arrow |
| `Legend.title`, `orient`, `x`, `y`, `columns`, `frame` | dygraphs' legend at the top right | S for `labelsSeparateLines` from `columns == 1`; else No | |
| `Rule.offset` | left out | S | it is (0, 0) for matplotlib's lines |
| `Figure.size` | dygraphs' default size | S | `Dygraph(width=, height=)` from size × dpi; owner decision: fixed pixels in a responsive Dash page |

## Gaps in chartbridge
- The `Target` protocol does not pass `Axis.categories`. The client takes the order of first appearance, which is matplotlib's order unless categories were added without data.
- chartbridge drops the arrow of `annotate(..., arrowprops={})` with no note.
