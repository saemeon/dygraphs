"""User text in ``to_html()`` stays text: no script breakout, no injected markup."""

from __future__ import annotations

import json
import re

import pandas as pd
import pytest

from dygraphs import Dygraph
from dygraphs.utils import JS

PAYLOAD = "</script><script>alert(1)</script>"


@pytest.fixture
def df() -> pd.DataFrame:
    idx = pd.date_range("2024-01-01", periods=3, freq="D")
    return pd.DataFrame({"y": [1.0, 2.0, 3.0]}, index=idx)


def _config(html: str) -> dict:
    """Return the inlined config, parsed as JSON."""
    m = re.search(r"var config = (.*?);\n", html)
    assert m is not None
    return json.loads(m.group(1))


def _script_tags_balanced(html: str) -> bool:
    return html.count("<script") == html.count("</script>")


class TestToHtmlEscaping:
    def test_chart_title_does_not_end_the_script(self, df: pd.DataFrame) -> None:
        html = Dygraph(df, title=PAYLOAD).to_html()
        assert "<script>alert(1)" not in html
        assert _script_tags_balanced(html)
        assert _config(html)["attrs"]["title"] == PAYLOAD

    def test_page_title_is_escaped(self, df: pd.DataFrame) -> None:
        html = Dygraph(df).to_html(title=PAYLOAD)
        assert "<title>&lt;/script&gt;&lt;script&gt;alert(1)" in html
        assert "<script>alert(1)" not in html

    def test_series_label_and_annotation_text(self, df: pd.DataFrame) -> None:
        dg = (
            Dygraph(df.rename(columns={"y": PAYLOAD}))
            .annotation("2024-01-02", PAYLOAD, tooltip=PAYLOAD, series=PAYLOAD)
            .event("2024-01-02", label="<b onmouseover=alert(1)>e</b>")
        )
        html = dg.to_html()
        assert "<script>alert(1)" not in html
        assert "<b onmouseover" not in html
        assert _script_tags_balanced(html)
        config = _config(html)
        assert config["attrs"]["labels"][1] == PAYLOAD
        assert PAYLOAD in config["annotations"][0].values()

    def test_width_and_height_cannot_add_markup(self, df: pd.DataFrame) -> None:
        bad = '100%"><script>alert(1)</script><div x="'
        html = Dygraph(df).to_html(width=bad, height=bad)
        assert "<script>alert(1)" not in html
        assert _script_tags_balanced(html)

    def test_js_code_is_not_escaped(self, df: pd.DataFrame) -> None:
        cb = "function(a, b) { return a < b && b > 0; }"
        html = Dygraph(df).callbacks(draw=JS(cb)).to_html()
        assert cb in html
