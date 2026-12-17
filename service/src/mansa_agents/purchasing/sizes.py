"""Sizes as suppliers print them, turned into millimetres by code."""

from __future__ import annotations

import re

_NUMBER = r"(\d+(?:[.,]\d+)?)"
_SEP = r"\s*[x×X*]\s*"
_SIZE = re.compile(_NUMBER + _SEP + _NUMBER + _SEP + _NUMBER)
_FACTOR = {"mm": 1.0, "cm": 10.0, "in": 25.4}


def size_mm(text: str | None, unit: str | None) -> tuple[float, float, float] | None:
    """'558x530x757' in mm, or '55.8 x 53 x 75.7' in cm, as (L, W, H) millimetres.

    A unit written in the text itself ('… cm') wins over ``unit``. Returns None
    when the text has no three-part size or no unit is known.
    """
    if not text:
        return None
    m = _SIZE.search(text)
    if not m:
        return None
    written = re.search(r"\b(mm|cm|in)\b", text.lower())
    unit = written.group(1) if written else unit
    if unit not in _FACTOR:
        return None
    factor = _FACTOR[unit]
    return tuple(round(float(g.replace(",", ".")) * factor, 1) for g in m.groups())  # type: ignore[return-value]
