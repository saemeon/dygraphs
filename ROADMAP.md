# Roadmap
Python port of R dygraphs, with Dash and Shiny adapters.

## In progress
## Todo
## Review
## Ideas
- Flask blueprint that serves `dash_render.js` as `<script src>` (as htmlwidgets does); worth it only when many charts per page make the duplicated callback bodies a payload problem
- Real React component (`dash-dygraph`) for `Output("chart", "figure")` and interaction props (`hoverData`, `zoomData`, `clickData`); needs an npm build, so only if adoption justifies it
- Selenium capture tests (DPR, edge probes); the static checks already cover these regressions
- Group sync stress tests (multi-chart zoom); add when a regression happens
- Opts store for cheap cosmetic updates; revisit on performance walls (sketch in `devdocs/architecture.md`)

## Topics

### Shiny parity
Goal: Shiny users get what Dash users get, in Shiny's idiom (`@render_dygraph` like `@render.plot`). Phase 0, the shared renderer, is done (log 2026-04-23). Adapter: `devdocs/architecture.md` "Shiny adapter".

#### Shiny correctness and integration tests
done when: a static test asserts that the Shiny handler calls `window.dygraphs.render` (no own renderer), and a shinytest2 or Playwright test shows that a chart renders, a config update reaches it, and `render_dygraph(session, id, None)` clears it
- Shiny tests now sit in `tests/dygraphs/test_shiny_adapter.py`; a `tests/shiny/` folder is the plan.

#### Shiny render decorator
done when: `@render_dygraph` on a function that returns a `Dygraph` renders in Shiny Core and Shiny Express, returning `None` clears the chart, and the functional `render_dygraph(session, id, dg)` still works
- Subclass `shiny.render.renderer.Renderer[Dygraph | None]`.
- Q: Rename `dygraph_ui` → `output_dygraph`?
  - why: public API change; the decorator makes the pair read like Shiny's `ui.output_plot` and `@render.plot`, but existing apps break
  - options: hard cut (stage alpha) | rename with a deprecated `dygraph_ui` alias | keep `dygraph_ui`
  - proposed: hard cut together with the decorator, with a CHANGELOG "Breaking" line

#### Shiny stacked bar and modebar
done when: `StackedBarChart` and the modebar (camera, reset zoom) work in Shiny through framework-neutral assets, and the Dash tests still pass
- Move the stacked-bar canvas JS into its own asset.
- Move the modebar overlay into `render_core.js` as an opt-in config, for both adapters.

#### Shiny docs
done when: `docs/index.md` shows the Shiny decorator path in the mental-model diagram and has Shiny recipes, `examples/shiny_reactive_demo.py` (decorator, reactive input, group sync) runs, and README has a "Render in Shiny" section

#### Shiny capture
done when: a `dygraph_strategy()` equivalent for shinycapture exports a dygraphs chart as PNG in a Shiny app
- Optional phase.

### Docs

#### Docstring defaults
done when: `grep -n "By default" src/dygraphs` finds nothing and `uv run mkdocs build --strict` passes
- About 215 lines in `src/dygraphs/dygraph.py`; also check `declarative.py` and the adapters.
- Rule: parameters state meaning, options or unit, never the default (`rules/python.md`).

### Tests

#### Test dependencies in the dev group
done when: after `uv sync --group dev`, `uv run pytest -q` has 0 failures and 0 errors on a machine without Rscript and Chrome (those tests skip)
- Found in the migration (2026-11-16): on main, `uv run pytest -q` gives 32 failed, 519 passed, 114 skipped, 18 errors (Python 3.13.15, dash 4.5.0). 50 of them are `ModuleNotFoundError: No module named 'dash_capture'`; the `test` group lacks dash-capture (and likely dash-wrap and shiny). No code changed in the migration.
