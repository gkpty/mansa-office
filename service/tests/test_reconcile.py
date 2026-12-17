"""Cases taken from PMA order 3: the PI against the order sheet."""

from mansa_agents.purchasing.plan import SheetProduct
from mansa_agents.purchasing.reconcile import FindingKind, reconcile

from .test_plan import extraction, line


def pi_line(
    code: str | None,
    name: str,
    qty: float,
    price: float,
    desc: str,
    dims: tuple[float, float, float],
):  # noqa: E501
    return line(
        None,
        name,
        qty,
        price,
        round(qty * price, 2),
        vendor_code=code,
        description=desc,
        size=f"{dims[0]:g}x{dims[1]:g}x{dims[2]:g}",
        size_unit="mm",
    )


def row(
    sku: str, name: str, ref: str, cm: tuple[float, float, float], cost: float | None = None
) -> SheetProduct:  # noqa: E501
    return SheetProduct(
        sku,
        name=name,
        supplier_ref=ref,
        dimensions_mm=(cm[0] * 10, cm[1] * 10, cm[2] * 10),
        cost=cost,
    )


SHEET = [
    row(
        "dchr-jogel-oak-lthr-bruno-brwn",
        "Jogel Dining Chair",
        "PMA420171 F1",
        (55.8, 53, 75.7),
        164.35,
    ),
    row("nstd-flow-walnut-mrbl-ros-45", "Flow Bedside 2 Drawer", "PMA532220", (45, 40, 48)),
    row(
        "lchr-shibuya-stl-brwn-lthr-nbbia-tan",
        "Shibuya lounge chair, Nebbia tan",
        "PMA420125",
        (73.8, 90.3, 80),
    ),
    row(
        "lchr-shibuya-stl-brwn-lthr-nord-pink",
        "Shibuya lounge chair, Nordic pink",
        "PMA420125",
        (73.8, 90.3, 80),
    ),
    row(
        "lchr-abbe-crvr-oak-sbbia-nat", "Abbe Carver Lounge Chair", "PMA420183 F1", (86.8, 86.8, 35)
    ),
    row("stbl-curvy-oak-teal", "Curvy side table", "PMA510070 F1", (41, 41, 47.8), 80.00),
    row("bed-ciso-oak-queen", "Ciso Bedframe Queen", "PMA940061", (180, 221.5, 88)),
]

PI = extraction(
    [
        pi_line(
            "PMA420171 F1",
            "Jogel Dining Chair",
            12,
            164.35,
            "Natural Oak/ GENUS #4350",
            (558, 530, 757),
        ),
        pi_line(
            "PMA532220",
            "Flow Bedside 2 Drawer",
            12,
            169.55,
            "Walnut/ Rosa Light Marble",
            (450, 400, 480),
        ),
        pi_line(
            "PMA420125 F3",
            "Shibuya lounge chair",
            8,
            319.30,
            "Painted steel/ GENUS #4271",
            (738, 903, 800),
        ),
        pi_line(
            "PMA420125 F4",
            "Shibuya lounge chair",
            2,
            215.30,
            "Painted steel/ Elmonordic pink",
            (738, 903, 800),
        ),
        pi_line(
            "PMA420125 F5",
            "Shibuya lounge chair",
            2,
            215.30,
            "Painted steel/ Elmonordic yellow",
            (738, 903, 800),
        ),
        pi_line(
            "PMA420183 F1",
            "Caver Lounge chair",
            6,
            248.60,
            "Natural Oak/ Sabbia linen",
            (868, 868, 750),
        ),
        pi_line("PMA510070 F1", "Curvy side table", 12, 87.40, "RAL 5021", (410, 410, 478)),
        pi_line("PMA940099", "Ciso Day Bed", 4, 300.00, "Natural Oak", (2000, 900, 400)),
        pi_line(None, "Caver stool", 6, 127.95, "Natural Oak", (670, 510, 350)),
    ],
    None,
)


def test_exact_codes_match_and_agree() -> None:
    result = reconcile(PI, SHEET)
    matched = {m.sku: m.line for m in result.matches}
    assert matched["dchr-jogel-oak-lthr-bruno-brwn"] == 0
    assert matched["nstd-flow-walnut-mrbl-ros-45"] == 1  # 480 mm == 48 cm
    jogel = [f for f in result.findings if "dchr-jogel-oak-lthr-bruno-brwn" in f.skus]
    assert jogel == []


def test_finishes_the_codes_cannot_tell_apart_are_asked() -> None:
    [shibuya] = reconcile(PI, SHEET).of_kind(FindingKind.AMBIGUOUS)
    assert shibuya.lines == [2, 3, 4]
    assert len(shibuya.skus) == 2
    assert shibuya.options[-1] == "New product"
    assert "PMA420125 comes in 3 line(s) here and 2 SKU(s)" in shibuya.text


def test_wrong_height_in_the_sheet_is_reported() -> None:
    dims = reconcile(PI, SHEET).of_kind(FindingKind.DIMENSIONS_DIFFER)
    assert [f.skus for f in dims] == [["lchr-abbe-crvr-oak-sbbia-nat"]]
    assert "868 × 868 × 750 mm" in dims[0].text and "868 × 868 × 350 mm" in dims[0].text


def test_price_differences_are_reported() -> None:
    prices = reconcile(PI, SHEET).of_kind(FindingKind.PRICE_DIFFERS)
    assert [f.skus for f in prices] == [["stbl-curvy-oak-teal"]]


def test_new_lines_missing_rows_and_uncoded_lines() -> None:
    result = reconcile(PI, SHEET)
    [new] = result.of_kind(FindingKind.NOT_IN_SHEET)
    assert new.lines == [7]
    [missing] = result.of_kind(FindingKind.MISSING_FROM_DOCUMENT)
    assert missing.skus == ["bed-ciso-oak-queen"]
    [uncoded] = result.of_kind(FindingKind.NO_SUPPLIER_CODE)
    assert uncoded.lines == [8]


def test_finish_suffix_missing_from_the_sheet_is_flagged() -> None:
    container = extraction(
        [pi_line("PMA532220 F4", "Flow Bedside with marble", 12, 0, "Walnut", (450, 400, 480))],
        None,
    )
    result = reconcile(container, [SHEET[1]])
    assert [m.sku for m in result.matches] == ["nstd-flow-walnut-mrbl-ros-45"]
    [finish] = result.of_kind(FindingKind.FINISH_DIFFERS)
    assert "PMA532220" in finish.text
