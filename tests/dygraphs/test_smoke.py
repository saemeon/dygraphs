"""Smoke test: package imports and has a version."""

from __future__ import annotations

import pytest


def test_import() -> None:
    import dygraphs

    assert dygraphs.__version__


def test_matplotlib_extra_admits_the_first_mplbridge_release():
    """mplbridge's first release is 0.1.0a1, which sorts before 0.1."""
    import pathlib

    tomllib = pytest.importorskip("tomllib")
    requirements = pytest.importorskip("packaging.requirements")
    pyproject = pathlib.Path(__file__).parents[2] / "pyproject.toml"
    extra = tomllib.loads(pyproject.read_text())["project"]["optional-dependencies"]
    (pin,) = [r for r in extra["matplotlib"] if r.startswith("mplbridge")]
    assert requirements.Requirement(pin).specifier.contains("0.1.0a1", prereleases=True)
