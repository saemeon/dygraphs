# Roadmap
Python port of R dygraphs, with Dash and Shiny adapters.

## In progress
## Todo
- Dash and Shiny: honour `fixedtz` in `render_core.js` (tz-aware index); today the labels are in browser-local time, while `to_html()` uses the index time zone (log 2026-12-17)
- [ ] [mplbridge on PyPI](#mplbridge-on-pypi) (owner)
## Review
## Ideas
- Flask blueprint that serves `dash_render.js` as `<script src>` (as htmlwidgets does); worth it only when many charts per page make the duplicated callback bodies a payload problem
- Real React component (`dash-dygraph`) for `Output("chart", "figure")` and interaction props (`hoverData`, `zoomData`, `clickData`); needs an npm build, so only if adoption justifies it
- Selenium capture tests (DPR, edge probes); the static checks already cover these regressions
- Group sync stress tests (multi-chart zoom); add when a regression happens
- Opts store for cheap cosmetic updates; revisit on performance walls (sketch in `devdocs/architecture.md`)
- Reader: a Dygraph into chartir, so a dashboard chart exports to a static PDF through matplotlib or to other mplbridge clients; interactive options are reported as unread (owner likes the idea, 2026-12-18). Design note: `devdocs/dygraphs-to-chartir.md`

## Topics

### Shiny parity
Goal: Shiny users get what Dash users get, in Shiny's idiom (`@render_dygraph` like `@render.plot`). Phase 0, the shared renderer, is done (log 2026-04-23). Adapter: `devdocs/architecture.md` "Shiny adapter".

#### Shiny correctness and integration tests
done when: a static test asserts that the Shiny handler calls `window.dygraphs.render` (no own renderer), and a shinytest2 or Playwright test shows that a chart renders, a config update reaches it, and `render_dygraph(session, id, None)` clears it
- Shiny tests now sit in `tests/dygraphs/test_shiny_adapter.py`; a `tests/shiny/` folder is the plan.

#### Shiny render decorator
done when: `@render_dygraph` on a function that returns a `Dygraph` renders in Shiny Core and Shiny Express, returning `None` clears the chart, and the functional `render_dygraph(session, id, dg)` still works
- Subclass `shiny.render.renderer.Renderer[Dygraph | None]`.
- Keep `dygraph_ui`; no rename to `output_dygraph` (owner, 2026-11-23).

#### Shiny stacked bar and modebar
done when: `StackedBarChart` and the modebar (camera, reset zoom) work in Shiny through framework-neutral assets, and the Dash tests still pass
- Move the stacked-bar canvas JS into its own asset.
- Move the modebar overlay into `render_core.js` as an opt-in config, for both adapters.

#### Shiny docs
done when: `docs/index.md` shows the Shiny decorator path in the mental-model diagram and has Shiny recipes, `examples/shiny_reactive_demo.py` (decorator, reactive input, group sync) runs, and README has a "Render in Shiny" section

#### Shiny capture
done when: a `dygraph_strategy()` equivalent for shinycapture exports a dygraphs chart as PNG in a Shiny app
- Optional phase.

### matplotlib
`Dygraph.from_matplotlib` through mplbridge (log 2026-12-18).

#### mplbridge on PyPI
done when: mplbridge is on PyPI, the `[tool.uv.sources]` path source in `pyproject.toml` is gone, and `uv sync --group test` passes in CI (owner)
- Until then the `matplotlib` extra and the test group need an mplbridge checkout at `../mplbridge`. CI cannot resolve that path source, so the CI install fails until mplbridge is on PyPI; the owner accepted this by merging the branch on 2026-12-18.
- Q: Publish mplbridge to PyPI before the next dygraphs release?
  - why: `dygraphs[matplotlib]` installs nothing without it, and CI fails while the path source is in `pyproject.toml`
  - options: done | later | drop
  - proposed: publish mplbridge (the renamed chartbridge, commit 818fff0 or later; chartir 0.3), the extra pins `mplbridge>=0.1.0a1`, the first release (prepared; 0.1.0a1 sorts before 0.1, so `>=0.1` would reject it); the client needs chartir 0.3 (legends, `set_xunit`, grid, hidden labels, tick step)

### Docs

#### Docstring defaults
done when: `grep -n "By default" src/dygraphs` finds nothing and `uv run mkdocs build --strict` passes
- About 215 lines in `src/dygraphs/dygraph.py`; also check `declarative.py` and the adapters.
- Rule: parameters state meaning, options or unit, never the default (`rules/python.md`).

### Tests
