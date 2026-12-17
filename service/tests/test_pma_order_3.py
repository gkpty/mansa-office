"""PMA order 3, as Claude read it on 2026-12-17. Saved so these checks run without the API."""

from pathlib import Path

import pytest

from mansa_agents.claude.schemas import PurchaseOrderExtraction
from mansa_agents.purchasing.plan import Matches, build_plan, packing_of
from mansa_agents.purchasing.sizes import size_mm

FIXTURES = Path(__file__).parent / "fixtures" / "pma_order_3"


def load(name: str) -> PurchaseOrderExtraction:
    return PurchaseOrderExtraction.model_validate_json((FIXTURES / f"{name}.json").read_text())


@pytest.mark.parametrize(
    ("name", "kind", "lines"),
    [
        ("container_loading", "container_loading", 14),
        ("order_sheet", "order_sheet", 18),
        ("proforma_invoice", "proforma_invoice", 19),
    ],
)
def test_document_kind_and_line_count(name: str, kind: str, lines: int) -> None:
    doc = load(name)
    assert doc.header.document_kind == kind
    assert len(doc.lines) == lines


def test_container_list_packing() -> None:
    by_name = {
        line.name.split("\n")[0].split("(")[0].strip(): line
        for line in load("container_loading").lines
    }
    assert packing_of(by_name["Heritage Dining chair"]).items_per_carton == 2
    assert packing_of(by_name["Ciso King Upholstery Bedframe"]).cartons_per_item == 3
    assert packing_of(by_name["Ciso Queen Bedframe"]).cartons_per_item == 3
    assert packing_of(by_name["Heritage Counter Stool"]).items_per_carton == 1


def test_proforma_totals_and_stale_deposit() -> None:
    pi = load("proforma_invoice")
    assert len(pi.charges) == 2
    plan = build_plan(pi, Matches(), {})
    check = plan.arithmetic
    assert check.lines_with_wrong_total == []
    assert (check.subtotal_matches, check.total_matches, check.payments_add_up) == (
        True,
        True,
        True,
    )
    assert check.deposit_matches is False
    assert any("30% of 33,150.60" in q.text for q in plan.questions)


def test_sizes_parse_in_both_units() -> None:
    sheet = load("order_sheet").lines[0]
    pi = load("proforma_invoice").lines[0]
    assert (
        size_mm(sheet.size, sheet.size_unit)
        == size_mm(pi.size, pi.size_unit)
        == (558.0, 530.0, 757.0)
    )
