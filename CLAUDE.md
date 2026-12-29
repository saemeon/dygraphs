# dygraphs

hub: toolkit
kind: library
stage: alpha
naming reference: R dygraphs (builder API), plotly/Dash (adapters)

Python port of the R dygraphs package, which wraps the dygraphs JavaScript library. Adapters for Dash and Shiny. Public on GitHub (`saemeon/dygraphs`) and PyPI.

## Commands
- Setup: `uv sync --group dev`
- Tests: `uv run pytest -q`
- Lint: `uv run prek run --all-files`
- Docs: `uv run mkdocs build --strict` (preview: `uv run mkdocs serve`)
- Dash demo: `uv run python examples/full_demo.py` (http://127.0.0.1:8050)
- Shiny demo: `uv run shiny run examples/shiny_demo.py` (http://127.0.0.1:8000)
- Gallery: `uv run python -m examples.gallery_pkg`

## Goal: R parity
- Every exported R `dy*` function has a method on `Dygraph`: drop `dy`, snake_case the rest (`dyRangeSelector` → `.range_selector()`). Exception: `dyPlotter` → `.custom_plotter()`, because the constructor has a `plotter=` argument.
- The only constructor rename is R's `main` → `title`. R's `elementId` has no equivalent; the adapters set component ids.
- Anything else that differs from R is a documented Python-only addition (declarative dataclasses, adapters, `to_dict`/`to_js`/`to_html`).
- Mapping table, design and adapter internals: `devdocs/architecture.md`.

## Facts
- Read `devdocs/memory.md` before larger tasks.
- Develop directly on `main`; there is no `dev` branch. Creating a GitHub release publishes to PyPI.
- `dygraph.py` is one large module on purpose, to mirror the R API one to one. Do not split it without a parity reason.
- `tests/integration/test_r_parity.py` is the canonical parity test. It needs `Rscript` and the R `dygraphs` package and skips without them. Run it before any change to the JSON that `Dygraph` emits.
- Browser tests in `tests/integration/` need Chrome and Selenium and skip without them.
- For renderer regressions, add a static assertion to `tests/dash/test_render_js_correctness.py`, not a new Selenium test.
- Reference clones for parity work are gitignored and not in a fresh checkout or worktree. Fetch them into the repo root:
  - `git clone https://github.com/rstudio/dygraphs dygraphs-r`
  - `git clone https://github.com/danvk/dygraphs dygraphs-js`
  - `tests/integration/test_js_asset_parity.py` reads `dygraphs-r/inst/` (also in other worktrees) and skips without it.
- `src/dygraphs/assets/` holds the vendored dygraphs JS, plugins, plotters and the renderers `render_core.js` and `dash_render.js`.
- Python floor `>=3.10` for users; development runs on 3.13 (`.python-version`).
- `MANIFEST.in` keeps CLAUDE.md, ROADMAP.md, `devdocs/` and `.claude/` out of the sdist.
- Adapters, `to_html()` and the examples are UI: check UI changes in a real browser.
