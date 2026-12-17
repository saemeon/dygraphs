"""Utility functions for dash-dygraphs, ported from R dygraphs/utils.R."""

from __future__ import annotations

import colorsys
import math
import re
from typing import Any

# ---------------------------------------------------------------------------
# Dygraphs JS library version & CDN URLs (single source of truth)
# ---------------------------------------------------------------------------

DYGRAPH_VERSION = "2.2.1"
DYGRAPH_JS_CDN = (
    f"https://cdnjs.cloudflare.com/ajax/libs/dygraph/{DYGRAPH_VERSION}/dygraph.min.js"
)
DYGRAPH_CSS_CDN = (
    f"https://cdnjs.cloudflare.com/ajax/libs/dygraph/{DYGRAPH_VERSION}/dygraph.min.css"
)


def ts_to_utc_iso(x: Any) -> str:
    """Serialise a timestamp-like value to ``"YYYY-MM-DDTHH:MM:SS.000Z"``.

    The ``Z`` suffix marks UTC — so tz-aware inputs are converted to
    UTC first, and naive inputs are assumed to be UTC. Without the
    conversion, ``strftime("%Y-%m-%dT%H:%M:%S.000Z")`` on a tz-aware
    non-UTC Timestamp would emit the local wall-clock time followed by
    ``Z``, which the browser then parses as UTC — silently shifting
    the value by the local offset.

    Used for annotations, shadings, events, and ``dateWindow`` where a
    single consistent UTC form is required (unlike the main x-axis
    data, which keeps its offset via ``isoformat()``).

    Parameters
    ----------
    x : Any
        Any pandas-parseable timestamp: ``str``, ``datetime``,
        ``pd.Timestamp``, ``np.datetime64``.

    Returns
    -------
    str
        ISO-8601 UTC string, ending in ``.000Z``.
    """
    import pandas as pd

    t = pd.Timestamp(x)
    t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def merge_dicts(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge *overlay* into *base*, returning a new dict.

    Mirrors R ``mergeLists``. Nested dicts are merged recursively;
    other values in *overlay* overwrite those in *base*.

    Parameters
    ----------
    base : dict[str, Any]
        Base dictionary.
    overlay : dict[str, Any]
        Dictionary whose values take precedence.

    Returns
    -------
    dict[str, Any]
        Merged dictionary (new object, does not mutate inputs).

    Examples
    --------
    >>> merge_dicts({"a": 1, "b": {"x": 1}}, {"b": {"y": 2}, "c": 3})
    {'a': 1, 'b': {'x': 1, 'y': 2}, 'c': 3}
    """
    if not base:
        return dict(overlay)
    if not overlay:
        return dict(base)
    merged = dict(base)
    for key, val in overlay.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(val, dict):
            merged[key] = merge_dicts(merged[key], val)
        else:
            merged[key] = val
    return merged


def resolve_stroke_pattern(
    pattern: str | list[int] | None,
) -> list[int] | None:
    """Convert named stroke patterns to numeric arrays.

    Mirrors R ``resolveStrokePattern``.

    Parameters
    ----------
    pattern : str | list[int] | None
        A predefined name (``"dotted"``, ``"dashed"``, ``"dotdash"``,
        ``"solid"``) or a custom array of draw/space lengths in
        pixels, or None for a solid line.

    Returns
    -------
    list[int] | None
        Numeric dash array, or None for a solid line.

    Raises
    ------
    ValueError
        If *pattern* is a string that does not match a predefined
        name.

    Examples
    --------
    >>> resolve_stroke_pattern("dashed")
    [7, 3]
    >>> resolve_stroke_pattern([5, 2, 1, 2])
    [5, 2, 1, 2]
    """
    if pattern is None:
        return None
    if isinstance(pattern, str):
        mapping = {
            "dotted": [2, 2],
            "dashed": [7, 3],
            "dotdash": [7, 2, 2, 2],
            "solid": [1, 0],
        }
        if pattern not in mapping:
            msg = (
                f"Invalid stroke pattern {pattern!r}: "
                f"valid values are {', '.join(mapping)}"
            )
            raise ValueError(msg)
        return mapping[pattern]
    return list(pattern)


def hsv_to_hex(hue: float, saturation: float, value: float) -> str:
    """Convert HSV colour to a ``#rrggbb`` hex string.

    Mirrors R ``hsvToRGB``.

    Parameters
    ----------
    hue : float
        Hue component (0.0--1.0).
    saturation : float
        Saturation component (0.0--1.0).
    value : float
        Value/brightness component (0.0--1.0).

    Returns
    -------
    str
        Hex colour string, e.g. ``"#ff8000"``.

    Examples
    --------
    >>> hsv_to_hex(0.0, 1.0, 1.0)
    '#ff0000'
    """
    r, g, b = colorsys.hsv_to_rgb(hue, saturation, value)
    return f"#{math.floor(255 * r + 0.5):02x}{math.floor(255 * g + 0.5):02x}{math.floor(255 * b + 0.5):02x}"


def auto_colors(
    n: int,
    saturation: float = 1.0,
    value: float = 0.5,
) -> list[str]:
    """Generate *n* equally-spaced colours on a colour wheel.

    Mirrors R ``dygraphColors``.

    Parameters
    ----------
    n : int
        Number of colours to generate.
    saturation : float, optional
        HSV saturation (0.0--1.0). By default 1.0.
    value : float, optional
        HSV value/brightness (0.0--1.0). By default 0.5.

    Returns
    -------
    list[str]
        List of ``#rrggbb`` hex colour strings.

    Examples
    --------
    >>> auto_colors(3)
    ['#808000', '#008080', '#800080']
    """
    half = math.ceil(n / 2)
    colors: list[str] = []
    for i in range(n):
        idx = (half + (i + 1) // 2) if i % 2 else math.ceil((i + 1) / 2)
        hue = 1.0 * idx / (1 + n)
        colors.append(hsv_to_hex(hue, saturation, value))
    return colors


class JS:
    """Wrapper to mark a string as raw JavaScript.

    Mirrors R ``htmlwidgets::JS``. When serialised to JSON the string
    is emitted verbatim (without quotes) so that the browser can
    evaluate it as code.

    Parameters
    ----------
    code : str
        Raw JavaScript source code.

    Examples
    --------
    >>> js = JS("function(x) { return x * 2; }")
    >>> repr(js)
    "JS('function(x) { return x * 2; }')"
    """

    __slots__ = ("code",)

    def __init__(self, code: str) -> None:
        self.code = code

    def __repr__(self) -> str:
        """Return ``JS(<code>)``."""
        return f"JS({self.code!r})"

    def __eq__(self, other: object) -> bool:
        """Compare by JavaScript code."""
        if isinstance(other, JS):
            return self.code == other.code
        return NotImplemented

    def __hash__(self) -> int:
        """Hash the JavaScript code."""
        return hash(self.code)


def _unescape_json_string(m: re.Match[str]) -> str:
    """Unwrap a ``__JS__`` marker and reverse JSON string escaping."""
    code = m.group(1)
    # json.dumps escapes these inside strings; reverse them so the JS is valid.
    # Process \\\\ first so that \\n (literal backslash-n in JS) is not
    # confused with \n (JSON newline escape).
    code = code.replace("\\\\", "\x00BACKSLASH\x00")
    code = code.replace("\\n", "\n")
    code = code.replace("\\t", "\t")
    code = code.replace('\\"', '"')
    code = code.replace("\x00BACKSLASH\x00", "\\")
    # Wrap bare `function` in parens so it's an expression, not a declaration.
    # `"plotter": function(e){...}` is invalid JS; `(function(e){...})` is valid.
    stripped = code.lstrip()
    if stripped.startswith("function") and stripped[8:9] in ("(", " "):
        code = f"({code})"
    return code


def unwrap_js_markers(json_str: str) -> str:
    """Remove ``__JS__:...:__JS__`` quote wrappers from serialised JSON.

    When ``JS`` objects are serialised via ``json.dumps`` they are
    encoded as ``"__JS__:<code>:__JS__"`` strings. This function
    strips the surrounding double-quotes and markers so the code
    appears as raw JS in the output, with JSON string escapes
    reversed.

    Parameters
    ----------
    json_str : str
        JSON string potentially containing JS markers.

    Returns
    -------
    str
        JSON string with JS markers unwrapped.

    Examples
    --------
    >>> unwrap_js_markers('{"plotter": "__JS__:myFunc:__JS__"}')
    '{"plotter": myFunc}'
    """
    return re.sub(
        r'"__JS__:(.*?):__JS__"', _unescape_json_string, json_str, flags=re.DOTALL
    )


_HTML_UNSAFE = {"<": "\\u003c", ">": "\\u003e", "&": "\\u0026"}


def _escape_json_for_html(json_str: str) -> str:
    """Escape ``<``, ``>`` and ``&`` as JSON unicode escapes.

    The result parses to the same value, but it cannot close a
    ``<script>`` element or open a new tag when inlined in HTML.
    """
    return re.sub(r"[<>&]", lambda m: _HTML_UNSAFE[m.group(0)], json_str)


def _script_safe_json(json_str: str, marker: str = "__JS__") -> str:
    """Unwrap ``JS`` markers and make the rest safe inside ``<script>``.

    Only the JSON data is escaped. The code of ``JS`` objects is
    written as it is, because it comes from the developer and must
    stay valid JavaScript. A caller that passes a random *marker*
    makes sure that no user string can be read as a marker.
    """
    m_ = re.escape(marker)
    pattern = re.compile(rf'"{m_}:(.*?):{m_}"', flags=re.DOTALL)
    parts = []
    pos = 0
    for m in pattern.finditer(json_str):
        parts.append(_escape_json_for_html(json_str[pos : m.start()]))
        parts.append(_unescape_json_string(m))
        pos = m.end()
    parts.append(_escape_json_for_html(json_str[pos:]))
    return "".join(parts)


def serialise_js(obj: Any) -> Any:
    """Recursively convert ``JS`` objects to ``__JS__`` marker strings.

    NaN and infinite floats become ``None``, so the result is strict
    JSON: Shiny sends it with ``json.dumps``, and the browser's
    ``JSON.parse`` rejects ``NaN``.

    Raises
    ------
    ValueError
        If a plain string starts with ``__JS__:``. The browser renderer
        would run such a string as code.
    """
    if isinstance(obj, JS):
        return f"__JS__:{obj.code}:__JS__"
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    if isinstance(obj, str) and obj.startswith("__JS__:"):
        msg = (
            f"String {obj[:40]!r} starts with '__JS__:', which the browser "
            "renderer would run as code; wrap code in JS(...) instead"
        )
        raise ValueError(msg)
    if isinstance(obj, dict):
        return {k: serialise_js(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [serialise_js(v) for v in obj]
    return obj
