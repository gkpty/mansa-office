from mansa_agents.claude.schemas import (
    Carton,
    Charge,
    OrderHeader,
    OrderLine,
    PurchaseOrderExtraction,
)
from mansa_agents.odoo.lookups import OdooProduct
from mansa_agents.purchasing.plan import (
    LineKind,
    MatchedBy,
    Matches,
    SheetProduct,
    build_plan,
    packing_of,
    split_vendor_code,
)


def line(
    sku: str | None, name: str, qty: float, cost: float, total: float | None = None, **extra: object
) -> OrderLine:
    fields: dict[str, object] = {
        "source_row": None,
        "sku": sku,
        "vendor_code": None,
        "name": name,
        "description": None,
        "quantity": qty,
        "unit_cost": cost,
        "list_unit_cost": None,
        "line_total": total,
        "barcode": None,
        "size": None,
        "size_unit": None,
        "cartons": [],
    }
    fields.update(extra)
    return OrderLine.model_validate(fields)


def header(total: float | None, **extra: object) -> OrderHeader:
    fields: dict[str, object] = {
        "document_kind": "proforma_invoice",
        "supplier_name": "PMA",
        "order_reference": "PO-3",
        "order_date": None,
        "currency": "USD",
        "subtotal": None,
        "total": total,
        "deposit_percent": None,
        "deposit_amount": None,
        "balance_amount": None,
        "incoterm": None,
        "delivery": None,
    }
    fields.update(extra)
    return OrderHeader.model_validate(fields)


def extraction(
    lines: list[OrderLine], total: float | None, charges: list[Charge] | None = None, **head: object
) -> PurchaseOrderExtraction:
    return PurchaseOrderExtraction(
        header=header(total, **head),
        column_mappings=["ITEM CODE → vendor_code", "Remarks → none"],
        lines=lines,
        charges=charges or [],
        notes=[],
    )


def carton(boxes: int, l: float, w: float, h: float) -> Carton:  # noqa: E741
    return Carton(
        box_count=boxes,
        size=f"{l:g}x{w:g}x{h:g}",
        cbm=None,
        gross_weight_kg=None,
    )


EXISTING = OdooProduct(
    id=10, name="Flow Nightstand", internal_reference="FN-01", barcode="777", category="Muebles"
)


def test_sorts_lines_into_existing_new_and_multibox() -> None:
    plan = build_plan(
        extraction(
            [
                line("FN-01", "Flow nightstand", 2, 100, 200),
                line("CB-01", "Ciso bed", 1, 300, 300),
                line("AS-02", "Anna counter stool", 4, 50, 200),
            ],
            700,
        ),
        Matches(by_reference={"FN-01": EXISTING}),
        {
            "CB-01": SheetProduct("CB-01", cartons_per_item=3),
            "AS-02": SheetProduct("AS-02", items_per_carton=2),
        },
    )
    kinds = [(pl.sku, pl.kind) for pl in plan.lines]
    assert kinds == [
        ("FN-01", LineKind.EXISTING),
        ("CB-01", LineKind.NEW_MULTIBOX),
        ("AS-02", LineKind.NEW),
    ]
    assert plan.lines[0].matched_by == MatchedBy.INTERNAL_REFERENCE
    assert [pl.sku for pl in plan.packagings] == ["AS-02"]
    assert plan.arithmetic.total_matches is True
    assert plan.questions == []
    assert plan.unmapped_columns == ["Remarks"]


def test_matches_by_barcode_from_the_purchasing_sheet() -> None:
    plan = build_plan(
        extraction([line("NEW-SKU", "Flow nightstand", 1, 100, 100)], 100),
        Matches(by_barcode={"777": EXISTING}),
        {"NEW-SKU": SheetProduct("NEW-SKU", barcode="777")},
    )
    assert plan.lines[0].kind == LineKind.EXISTING
    assert plan.lines[0].matched_by == MatchedBy.BARCODE


def test_a_name_match_is_a_question_never_a_match() -> None:
    plan = build_plan(
        extraction([line("FN-99", "Flow nightstand walnut", 1, 100, 100)], 100),
        Matches(name_candidates={0: [EXISTING]}),
        {"FN-99": SheetProduct("FN-99")},
    )
    assert plan.lines[0].kind == LineKind.UNRESOLVED
    assert plan.lines[0].odoo_product is None
    assert "similar name" in plan.questions[0].text
    assert plan.questions[0].options[-1] == "New product"


def test_arithmetic_problems_become_questions() -> None:
    plan = build_plan(
        extraction([line("A", "A", 2, 10, 25), line("B", "B", 1, 5, 5)], 100),
        Matches(),
        {"A": SheetProduct("A"), "B": SheetProduct("B")},
    )
    assert plan.arithmetic.lines_with_wrong_total == [0]
    assert plan.arithmetic.total_matches is False
    texts = " ".join(q.text for q in plan.questions)
    assert "Line 1" in texts and "add up to 30.00" in texts


def test_missing_sku_and_missing_sheet_row_are_asked() -> None:
    plan = build_plan(
        extraction([line(None, "Mystery chair", 1, 10, 10), line("Z-1", "Z", 1, 1, 1)], 11),
        Matches(),
        {},
    )
    assert plan.lines[0].kind == LineKind.UNRESOLVED
    texts = [q.text for q in plan.questions]
    assert any("has no SKU" in t for t in texts)
    assert any("Z-1 is not in the purchasing sheet" in t for t in texts)


def test_packing_comes_from_the_carton_rows() -> None:
    bed = line(
        None,
        "Ciso King Bedframe",
        12,
        420,
        cartons=[
            carton(12, 2295, 995, 205),
            carton(12, 2115, 395, 200),
            carton(12, 2095, 365, 170),
        ],
    )
    chair = line(None, "Heritage Dining chair", 12, 109, cartons=[carton(6, 600, 550, 955)])
    stool = line(None, "Heritage Counter Stool", 12, 119, cartons=[carton(12, 550, 550, 1010)])
    assert packing_of(bed).cartons_per_item == 3
    assert packing_of(chair).items_per_carton == 2
    assert (packing_of(stool).cartons_per_item, packing_of(stool).items_per_carton) == (1, 1)


def test_multibox_and_packaging_detected_from_the_file() -> None:
    plan = build_plan(
        extraction(
            [
                line(
                    "BED-K",
                    "Ciso King",
                    12,
                    420,
                    5040,
                    cartons=[carton(12, 1, 1, 1), carton(12, 1, 1, 1), carton(12, 1, 1, 1)],
                ),
                line("DCHR-H", "Heritage chair", 12, 109, 1308, cartons=[carton(6, 1, 1, 1)]),
            ],
            6348,
        ),
        Matches(),
        {"BED-K": SheetProduct("BED-K"), "DCHR-H": SheetProduct("DCHR-H")},
    )
    assert [pl.kind for pl in plan.lines] == [LineKind.NEW_MULTIBOX, LineKind.NEW]
    assert [pl.sku for pl in plan.packagings] == ["DCHR-H"]


def test_split_vendor_code() -> None:
    assert split_vendor_code("PMA420125 F3") == ("PMA420125", "F3")
    assert split_vendor_code("PMA420125") == ("PMA420125", None)
    assert split_vendor_code(" pma510070 f1 ") == ("pma510070", "F1")
    assert split_vendor_code(None) == (None, None)


def test_charges_count_toward_the_total_and_a_stale_deposit_is_caught() -> None:
    # PI 002433: lines 34,725.40 + two import-duty charges = 35,848.40, but the
    # 30% deposit printed is 9,945.18, which is 30% of 33,150.60.
    plan = build_plan(
        extraction(
            [line("A", "A", 1, 34725.40, 34725.40)],
            35848.40,
            charges=[
                Charge(description="Leather duty", amount=291),
                Charge(description="Fabric duty", amount=832),
            ],
            subtotal=34725.40,
            deposit_percent=30,
            deposit_amount=9945.18,
            balance_amount=25903.22,
        ),
        Matches(),
        {"A": SheetProduct("A")},
    )
    check = plan.arithmetic
    assert check.subtotal_matches is True
    assert check.total_matches is True
    assert check.payments_add_up is True
    assert check.expected_deposit == 10754.52
    assert check.deposit_matches is False
    deposit_q = [q.text for q in plan.questions if "deposit" in q.text]
    assert deposit_q and "30% of 33,150.60" in deposit_q[0]
