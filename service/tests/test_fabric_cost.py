"""External fabric cost per product, from the fabric order, its shipping and duties."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mansa_agents.purchasing.fabric_cost import (
    Consumption,
    FabricLine,
    FabricShipment,
    cost_fabrics,
    landed_fabrics,
)
from mansa_agents.purchasing.sheet_check import fabric_fixes, rows_from_values

# The Texstyle order on the sheet's "external fabrics" tab: 231.203 m in all,
# $370 transport, which the tab spreads at $1.60 a metre ($7.15 → $8.75).
TEXSTYLE = FabricShipment(
    vendor="Texstyle",
    lines=[
        FabricLine("dgo-crm", "m", 7.15, {"S4": 16, "S3": 33.4, "S1": 35.3}),
        FabricLine("dgo-mnrl", "m", 7.15, {"S4": 16, "S1": 32.5}),
        FabricLine("dgo-nat", "m", 7.15, {"S4": 15.5, "S1": 9.6}),
        FabricLine("olana-wh", "m", 6.55, {"S4": 72.903}),
    ],
    shipping=370.0,
)


def test_shipping_is_spread_per_unit_like_the_sheet() -> None:
    landed = landed_fabrics(TEXSTYLE)
    assert round(landed["dgo-crm"].landed_per_unit, 2) == 8.75
    assert round(landed["olana-wh"].landed_per_unit, 2) == 8.15


def test_duties_are_spread_by_value() -> None:
    shipment = FabricShipment(
        vendor="Texstyle",
        lines=[FabricLine("a", "m", 10.0, {"S4": 100}), FabricLine("b", "m", 30.0, {"S4": 100})],
        shipping=200.0,
        duties=400.0,  # 10% of the 4,000 value
    )
    landed = landed_fabrics(shipment)
    assert landed["a"].landed_per_unit == pytest.approx(10 + 1 + 1)
    assert landed["b"].landed_per_unit == pytest.approx(30 + 1 + 3)


def test_product_cost_uses_consumption_and_reports_leftover() -> None:
    costing = cost_fabrics(
        [TEXSTYLE],
        [Consumption("sofa-a", "dgo-crm", 2.5, "m")],
        {"sofa-a": 6},
        factory="S4",
    )
    assert costing.problems == []
    assert costing.cost_of("sofa-a") == round(2.5 * (7.15 + 370 / 231.203), 2)
    assert costing.leftover == {"dgo-crm": 1.0}
    [question] = costing.leftover_questions()
    assert question.startswith("dgo-crm: 1 m left over at the factory, worth 8.75")
    assert "sofa-a" in question


def test_leftover_can_be_charged_to_the_products() -> None:
    costing = cost_fabrics(
        [TEXSTYLE],
        [Consumption("sofa-a", "dgo-crm", 2.5, "m")],
        {"sofa-a": 6},
        factory="S4",
        absorb_leftover={"dgo-crm"},
    )
    # All 16 m sent to S4 are charged to the 6 sofas.
    assert costing.cost_of("sofa-a") == round(16 / 6 * (7.15 + 370 / 231.203), 2)


def test_shortage_unknown_fabric_and_unit_mismatch_are_problems() -> None:
    costing = cost_fabrics(
        [TEXSTYLE],
        [
            Consumption("sofa-a", "dgo-crm", 3, "m"),
            Consumption("chair-b", "lthr-ox-spice", 20, "sqf"),
            Consumption("chair-c", "olana-wh", 20, "sqf"),
        ],
        {"sofa-a": 6, "chair-b": 2, "chair-c": 2},
        factory="S4",
    )
    text = " ".join(costing.problems)
    assert "needs 18 m but only 16 were sent to S4" in text
    assert "no fabric order found for lthr-ox-spice" in text
    assert "consumption is in sqf but olana-wh was bought in m" in text


def test_sheet_fabric_columns_are_checked_against_the_costing() -> None:
    d = json.loads((Path(__file__).parent / "fixtures/pma_order_3/sheet_rows.json").read_text())
    rows = rows_from_values(d["products"]["header"], d["products"]["rows"], first_row=696)
    anna = "stool-anna-counter-walnut-tllro-rst"  # sheet: 1.1 m at $22.00, cost $148.00
    shipment = FabricShipment(
        vendor="Fabric vendor",
        lines=[FabricLine("tllro-rst", "m", 18.0, {"S4": 15})],
        shipping=30.0,
        duties=27.0,
    )
    costing = cost_fabrics(
        [shipment], [Consumption(anna, "tllro-rst", 1.2, "m")], {anna: 12}, factory="S4"
    )
    found = {f.column: f.proposed for f in fabric_fixes(rows, costing)}
    # 18 + 30/15 + 18 × 27/270 = 21.80 a metre; 1.2 m → 26.16; 123.80 + 26.16
    assert found == {
        "fabric amount": "1.2",
        "fabric cost": "$21.80",
        "Product Cost": "$149.96",
    }


def test_leftover_is_spread_only_for_the_fabrics_named() -> None:
    costing = cost_fabrics(
        [TEXSTYLE],
        [Consumption("sofa-a", "dgo-crm", 2.5, "m"), Consumption("sofa-b", "dgo-nat", 2.5, "m")],
        {"sofa-a": 6, "sofa-b": 6},
        factory="S4",
        absorb_leftover={"dgo-nat"},
    )
    landed = 7.15 + 370 / 231.203
    assert costing.cost_of("sofa-a") == round(2.5 * landed, 2)
    assert costing.cost_of("sofa-b") == round(15.5 / 6 * landed, 2)


def test_a_rounded_amount_written_before_is_not_proposed_again() -> None:
    d = json.loads((Path(__file__).parent / "fixtures/pma_order_3/sheet_rows.json").read_text())
    rows = rows_from_values(d["products"]["header"], d["products"]["rows"], first_row=696)
    anna = "stool-anna-counter-walnut-tllro-rst"
    shipment = FabricShipment("Fabric vendor", [FabricLine("tllro-rst", "m", 18.0, {"S4": 15})])
    costing = cost_fabrics(
        [shipment], [Consumption(anna, "tllro-rst", 3.8966667, "m")], {anna: 3}, factory="S4"
    )
    [amount] = [f for f in fabric_fixes(rows, costing) if f.column == "fabric amount"]
    assert amount.proposed == "3.897"
    row = next(r for r in rows if r.sku == anna)
    row.cells["fabric amount"] = "3.89667"  # as written before
    assert not [f for f in fabric_fixes(rows, costing) if f.column == "fabric amount"]
