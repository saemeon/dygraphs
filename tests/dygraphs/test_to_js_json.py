"""``to_js()`` output must be strict JSON, since Shiny sends it with ``json.dumps``."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from dygraphs import Dygraph


def test_missing_and_infinite_values_become_null() -> None:
    idx = pd.date_range("2024-01-01", periods=4, freq="D")
    df = pd.DataFrame({"y": [1.0, np.nan, np.inf, -np.inf]}, index=idx)
    out = Dygraph(df).to_js()
    json.dumps(out, allow_nan=False)
    assert out["data"][1] == [1.0, None, None, None]
