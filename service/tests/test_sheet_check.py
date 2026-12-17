"""Pablo's sheet check on PMA order 3, as the rows were before they were corrected."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from mansa_agents.claude.schemas import PurchaseOrderExtraction
from mansa_agents.claude.typos import TypoFix, TypoReport, typo_fixes
from mansa_agents.purchasing.catalog import parts_from_rows
from mansa_agents.purchasing.sheet_check import (
    Vocabulary,
    check_rows,
    document_lines,
    merge_fixes,
    rows_from_values,
)

F = Path(__file__).parent / "fixtures" / "pma_order_3"


def before() -> list:  # type: ignore[type-arg]
    d = json.loads((F / "sheet_rows_before_fixes.json").read_text())
    return rows_from_values(d["header"], d["rows"], first_row=d["first_row"])


def after() -> list:  # type: ignore[type-arg]
    d = json.loads((F / "sheet_rows.json").read_text())
    return rows_from_values(d["products"]["header"], d["products"]["rows"], first_row=696)


def vocabulary(rows: list) -> Vocabulary:  # type: ignore[type-arg]
    """Like the whole sheet: the usual spellings are used many times elsewhere."""
    vocab = Vocabulary.from_rows(rows)
    for category, sub in [
        ("seating", "dchr"), ("seating", "stool"), ("soft-seating", "lchr"),
        ("soft-seating", "otto"), ("storage", "nstd"), ("tables", "stbl"), ("bed", "bed"),
    ]:  # fmt: skip
        vocab.categories[category] += 20
        vocab.category_of_subcategory[sub][category] += 20
    return vocab


def parts() -> list:  # type: ignore[type-arg]
    d = json.loads((F / "sheet_rows.json").read_text())
    return parts_from_rows(d["multibox"]["header"], d["multibox"]["rows"])


def pi() -> PurchaseOrderExtraction:
    return PurchaseOrderExtraction.model_validate_json((F / "proforma_invoice.json").read_text())


def fixes_for(rows: list, with_pi: bool = True) -> dict[tuple[str, str], str | None]:  # type: ignore[type-arg]
    doc = document_lines(pi(), rows) if with_pi else None
    found = check_rows(rows, vocabulary=vocabulary(rows), parts=parts(), document=doc)
    return {(f.sku, f.rule): f.proposed for f in found}


def test_pi_lines_pair_with_rows_even_without_finish_codes() -> None:
    doc = document_lines(pi(), before())
    assert len(doc) == 19
    assert doc["lchr-shibuya-stl-brwn-lthr-nord-ylw"].code == "PMA420125 F5"
    assert doc["lchr-shibuya-stl-brwn-lthr-nbbia-tan"].code == "PMA420125 F3"
    assert doc["lchr-cabo-walnut-tccia-wh-brwn"].code == "PMA420050 F1"
    assert doc["otto-abbe-crvr-oak-hrnn-crml"].code == "PMA432057 F2"


def test_finds_what_was_fixed_by_hand() -> None:
    fixes = fixes_for(before())
    ylw = "lchr-shibuya-stl-brwn-lthr-nord-ylw"
    assert fixes[(ylw, "duplicate_barcode")] == "LCSHSTBRLTNRYL"
    assert fixes[(ylw, "name_material")] == (
        "Shibuya lounge chair in brown steel with Elmo Nordic Yellow Leather"
    )
    assert fixes[(ylw, "supplier_ref")] == "PMA420125 F5"
    assert fixes[("lchr-abbe-crvr-oak-hrnn-crml", "name_noun")] == (
        "Abbe Carver Lounge Chair in oak with Hreinn caramel jacquard fabric"
    )
    assert fixes[("lchr-abbe-crvr-oak-sbbia-nat", "size")] == "86.8 x 86.8 x 75"
    assert fixes[("otto-abbe-crvr-oak-hrnn-crml", "size")] == "67 x 51 x 35"
    assert fixes[("dchr-jogel-oak-lthr-bruno-brwn", "category_spelling")] == "seating"
    assert fixes[("lchr-cabo-walnut-lthr-nbbia-tan", "category_spelling")] == "soft-seating"
    # The PI's Cabo prices are proposed but flagged for a check with PMA.
    assert fixes[("lchr-cabo-walnut-lthr-nbbia-tan", "price")] == "$244.40"
    assert sum(rule == "supplier_ref" for _, rule in fixes) == 9


def test_corrected_rows_leave_only_the_cabo_question() -> None:
    assert set(fixes_for(after())) == {
        ("lchr-cabo-walnut-lthr-nbbia-tan", "price"),
        ("lchr-cabo-walnut-tccia-wh-brwn", "price"),
    }


def test_without_a_document_shared_codes_and_sizes_become_questions() -> None:
    fixes = fixes_for(before(), with_pi=False)
    assert fixes[("lchr-shibuya-stl-brwn-lthr-nbbia-tan", "shared_supplier_ref")] is None
    assert fixes[("lchr-abbe-crvr-oak-sbbia-nat", "sibling_size")] is None


def test_external_fabric_flag_must_match_the_fabric_cost() -> None:
    rows = after()
    d = json.loads((F / "sheet_rows.json").read_text())
    header = d["products"]["header"]
    raw = [list(r) for r in d["products"]["rows"]]
    flag, amount = header.index("External fabric"), header.index("fabric amount")
    raw[0][flag] = "TRUE"  # Jogel: flagged, but no fabric amount or cost
    raw[3][flag] = ""  # Anna: fabric amount and cost, flag blank
    rows = rows_from_values(header, raw, first_row=696)
    found = {(f.sku, f.rule): f for f in check_rows(rows, vocabulary=vocabulary(rows))}
    assert found[("dchr-jogel-oak-lthr-bruno-brwn", "external_fabric_incomplete")].is_question
    assert found[("stool-anna-counter-walnut-tllro-rst", "external_fabric_flag")].proposed == "TRUE"
    assert raw[3][amount] == "1.1"


def test_typo_fixes_are_checked_against_the_rows() -> None:
    rows = before()
    report = TypoReport(
        fixes=[
            TypoFix(
                sku="lchr-cabo-walnut-tccia-wh-brwn",
                column="name",
                current="Cabo lounge chair in walnut with Treccia whit and brown fabric",
                proposed="Cabo lounge chair in walnut with Treccia white and brown fabric",
                reason="'whit' should be 'white'.",
            ),
            TypoFix(sku="no-such-sku", column="name", current="x", proposed="y", reason=""),
            TypoFix(  # quotes a value the cell does not hold
                sku="nstd-solana-oak-58", column="name", current="Solana", proposed="S", reason=""
            ),
            TypoFix(  # the same cell a rule already fixes
                sku="lchr-shibuya-stl-brwn-lthr-nord-ylw",
                column="name",
                current="Shibuya lounge chair in brown steel with Elmo Nordic pink leather",
                proposed="Shibuya lounge chair in brown steel with Elmo Nordic yellow leather",
                reason="copied from the pink row",
            ),
        ]
    )
    typos = typo_fixes(report, rows)
    assert len(typos) == 2
    rules = check_rows(rows, vocabulary=vocabulary(rows))
    merged = merge_fixes(rules, typos)
    assert [f.sku for f in merged if f.rule == "typo"] == ["lchr-cabo-walnut-tccia-wh-brwn"]


def test_an_older_product_with_the_same_code_does_not_take_the_line() -> None:
    rows = after()
    old = replace(
        rows[5],
        number=338,
        cells={
            **rows[5].cells,
            "sku": "nstd-ciso-vnroak-trvrtn",
            "name": "Ciso Bedside Table with Natural oak veneer frame, Natural Travertine top",
            "parent product": "nstd-ciso",
        },
    )
    doc = document_lines(pi(), [old, *rows])
    assert "nstd-ciso-vnroak-trvrtn" not in doc
    assert doc["nstd-ciso-oak-mrbl-diana-45"].code == "PMA532122"
