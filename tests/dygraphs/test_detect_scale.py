"""Scale detection for date indexes, with and without ``.freq``."""

from __future__ import annotations

import pandas as pd
import pytest

from dygraphs.dygraph import _detect_scale

CASES = [
    ("ms", "seconds"),
    ("s", "seconds"),
    ("min", "minute"),
    ("15min", "minute"),
    ("h", "hourly"),
    ("D", "daily"),
    ("B", "daily"),
    ("W", "weekly"),
    ("MS", "monthly"),
    ("ME", "monthly"),
    ("QS", "quarterly"),
    ("YS", "yearly"),
]


@pytest.mark.parametrize(("freq", "expected"), CASES)
@pytest.mark.parametrize("keep_freq", [True, False])
def test_detect_scale(freq: str, expected: str, keep_freq: bool) -> None:
    idx = pd.date_range("2024-01-01", periods=10, freq=freq)
    if not keep_freq:
        # Without .freq, _detect_scale has to infer the frequency.
        idx = pd.DatetimeIndex(list(idx))
    assert _detect_scale(idx) == expected
