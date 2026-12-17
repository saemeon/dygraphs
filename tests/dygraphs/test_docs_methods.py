"""Every ``Dygraph`` method that the README and docs name must exist."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from dygraphs import Dygraph

ROOT = Path(__file__).parent.parent.parent


def _api_members() -> list[str]:
    text = (ROOT / "docs" / "api.md").read_text()
    block = text.split("::: dygraphs.Dygraph", 1)[1].split("\n\n", 1)[0]
    return re.findall(r"^\s+- (\w+)$", block, flags=re.MULTILINE)


def _named_methods(path: Path) -> set[str]:
    text = path.read_text()
    table = re.findall(r"^\| `\.(\w+)\(", text, flags=re.MULTILINE)
    calls = re.findall(r"\bchart\.(\w+)\(", text)
    return set(table) | set(calls)


@pytest.mark.parametrize("name", _api_members())
def test_api_page_member_exists(name: str) -> None:
    assert hasattr(Dygraph, name)


@pytest.mark.parametrize("doc", ["README.md", "docs/index.md"])
def test_methods_named_in_docs_exist(doc: str) -> None:
    missing = sorted(n for n in _named_methods(ROOT / doc) if not hasattr(Dygraph, n))
    assert missing == []
