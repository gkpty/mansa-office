import pytest

from mansa_agents.purchasing.sizes import size_mm


@pytest.mark.parametrize(
    ("text", "unit", "expected"),
    [
        ("558x530x757", "mm", (558.0, 530.0, 757.0)),
        ("55.8 x 53 x 75.7", "cm", (558.0, 530.0, 757.0)),
        ("222 x 224 x 89 cm", None, (2220.0, 2240.0, 890.0)),
        ("1800*2215*880", "mm", (1800.0, 2215.0, 880.0)),
        ("45,5 × 40 × 48", "cm", (455.0, 400.0, 480.0)),
        ("D45 H50", "cm", None),
        ("558x530x757", None, None),
        (None, "mm", None),
    ],
)
def test_size_mm(text, unit, expected) -> None:
    assert size_mm(text, unit) == expected
